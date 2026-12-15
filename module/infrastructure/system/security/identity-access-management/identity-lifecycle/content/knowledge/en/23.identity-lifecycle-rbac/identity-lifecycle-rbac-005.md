# Role Hierarchy in RBAC: Role Inheritance and Access Control Across the Identity Lifecycle

**Role hierarchy** is a capability in **Role-Based Access Control (RBAC)** that allows a **senior role** to inherit permissions assigned to a **junior role**. This enables organizations to build layered shared permission sets rather than duplicating every permission on every role.

For example, a reporting application has `ReportReader` allowed to view reports, and `ReportEditor` allowed to edit reports while inheriting read permissions from `ReportReader`. If a user is assigned `ReportEditor`, they receive read permissions **indirectly** via the role hierarchy, even without a direct `ReportReader` assignment record.

This is a valuable design tool as well as a source of risk. **One bad inheritance edge can expand access for everyone holding a senior role**, including accounts with no business justification for the new permission. For sensitive privileges, hierarchies can also create **Segregation of Duties (SoD)** conflicts, undermine **least privilege**, and cause **Mover/Leaver** processes to appear to have revoked a role while permissions remain through another inheritance path.

This lesson belongs to the **RBAC** chapter of the **IAM Identity Lifecycle Management** module under the **Joiner–Mover–Leaver (JML)** model. Content connects **HRIS, IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reducing residual access**. Afterward, learners should distinguish **role assignment**, **permission inheritance**, **group membership**, and **effective access**; read/design role graphs; check SoD; and verify permission revocation on target applications.

> **Core point:** In RBAC, senior/junior refers to **a permission inheritance relationship**, **not necessarily** HR rank, direct management, or an org chart. To know what a user can actually do, evaluate **all grant paths and policy conditions**.

## 1. Foundational Components of RBAC

In the RBAC model, primary concepts include:

| Component | Meaning | Example |
| --- | --- | --- |
| **User / subject** | Identity or account assigned roles. | `person-2048`, `erp-user-9008`. |
| **Role** | Bundle of responsibilities/permissions organized as a governance unit. | `ReportReader`, `ReportEditor`. |
| **Permission** | Right to perform an operation on a resource per app model. | `report:read`, `report:update`. |
| **User–Role Assignment (UA)** | Relation assigning a user to a role. | Lan → `ReportEditor`. |
| **Permission–Role Assignment (PA)** | Relation assigning permissions directly to a role. | `report:update` → `ReportEditor`. |
| **Role hierarchy (RH)** | Inheritance relation between senior and junior roles. | `ReportEditor` ≥ `ReportReader`. |
| **Session / active roles** | Roles activated for a session per deployment model/policy. | A session activates only permitted roles. |
| **Effective permissions** | Actual permission set after evaluating direct roles, inheritance, and enforcement conditions. | Lan has `report:read` and `report:update`. |

**A role is not identical to an account, group, job title, or department.** `Finance Analyst` is a business role when governed operationally; `ERP_REPORT_READ` may be a technical role inside the ERP; `Finance Department` is typically an organizational attribute. IAM may link them, yet should not treat them as one identical data type.

### 1.1. Direct Roles and Inherited Permissions

Suppose:

~~~text
PA(ReportReader) = {report:read}
PA(ReportEditor) = {report:update}
ReportEditor >= ReportReader

UA(Lan) = {ReportEditor}
~~~

Effective permissions of `ReportEditor` under this hierarchy:

~~~text
Perm(ReportEditor) = PA(ReportEditor) ∪ PA(ReportReader)
                   = {report:update, report:read}
~~~

Lan does not need a direct UA to `ReportReader` to read reports through the hierarchy. Therefore, during audits, **"Which roles is Lan assigned?"** and **"Which permissions does Lan hold?"** can have different answers.

### 1.2. What Is a Permission in Real Implementations?

A permission may be an **operation–object** pair, an entitlement, a resource scope, an API operation, or a server-protected UI action. Examples:

- `report:read` — view reports within approved scope.
- `report:update` — edit reports.
- `payment:create` — create payment orders.
- `payment:approve` — approve payments.
- `user:manage` — administer users/roles in an app.

**A permission name is only a label** if unbound from real enforcement. A hidden UI button does not guarantee the backend API rejects the call. When hierarchies propagate permissions, apps must check access on the protected resource/action.

## 2. Semantics of Senior Roles and Junior Roles

In a role hierarchy, the notation:

~~~text
Senior >= Junior
~~~

means **Senior inherits Junior's permissions**. If:

~~~text
PlatformAdmin >= PlatformOperator
PlatformOperator >= PlatformViewer
~~~

then `PlatformAdmin` inherits permissions from both `PlatformOperator` and `PlatformViewer` via **transitivity**.

~~~mermaid
flowchart TD
    A["PlatformAdmin (senior)"] -->|inherits| O["PlatformOperator"]
    O -->|inherits| V["PlatformViewer (junior)"]
    V --> PR["read metrics / inspect status"]
    O --> PO["operate approved workloads"]
    A --> PA["manage platform settings"]
~~~

**How to read the arrows:** the upper role **receives permissions** from the lower role; this is **not** an HR reporting arrow.

### 2.1. Useful Mathematical Properties

An RBAC role hierarchy is typically modeled as a **partial order** over the set of roles:

| Property | Interpretation | Effect |
| --- | --- | --- |
| **Reflexive** | A role is considered to include itself. | `R ≥ R`. |
| **Antisymmetric** | If `A ≥ B` and `B ≥ A`, they are not two distinct roles in partial order. | Prevents cycles that collapse role distinctions. |
| **Transitive** | If `A ≥ B` and `B ≥ C`, then `A ≥ C`. | Permissions inherit across multiple tiers. |

A set of direct edges is typically represented as a **Directed Acyclic Graph (DAG)**. When building the data graph, **do not introduce cycles** like `A → B → C → A`. Cycles can merge multiple roles' permissions, break queries, or generate unintended privileges.

**Senior/junior roles concern permissions**, which does not mean a junior role is always "activatable" in a senior user's session across every product. Different implementations have distinct **role authorization** and **role activation** semantics; verify session policy and app specifications.

### 2.2. General Hierarchy and Limited Hierarchy

- **General role hierarchy:** a role may inherit multiple roles, and a role may be inherited by multiple roles—supporting **multiple inheritance**.
- **Limited role hierarchy:** restricts connections, often resembling a tree to simplify governance and avoid multiple inheritance paths.

**General hierarchies** are more flexible yet harder to analyze: a permission can arrive via several paths. **Limited hierarchies** are easier to read yet may duplicate roles or force rigid designs. Choose based on engine capability, transparency, scale, and SoD requirements.

### 2.3. A Role Hierarchy Is Not an Org Chart

An org chart might be:

~~~text
Finance Director
    |
Finance Manager
    |
Finance Analyst
~~~

You cannot automatically infer:

~~~text
FinanceDirector >= FinanceManager >= FinanceAnalyst
~~~

Why? The Director may need summary viewing or approval rights, and **should not inherit the Analyst's transaction-creation permissions** if that violates SoD. Role hierarchy edges must be added only after **business owners confirm valid permission inclusion**.

## 3. Single-Chain and Multi-Branch Inheritance Graphs

### 3.1. Chain Inheritance

Example in a knowledge management system:

| Role | Directly Assigned Permissions | Effective Permissions |
| --- | --- | --- |
| `KnowledgeViewer` | `article:read` | `article:read` |
| `KnowledgeContributor` | `article:create` | `article:create` + `article:read` |
| `KnowledgePublisher` | `article:publish` | `article:publish` + `article:create` + `article:read` |

Given:

~~~text
KnowledgePublisher >= KnowledgeContributor
KnowledgeContributor >= KnowledgeViewer
~~~

we avoid repeating `article:read` on `KnowledgePublisher`. Yet if policy forbids an approver from **drafting and publishing the same item**, that hierarchy may be **unsuitable** due to SoD; split the roles or add session/workflow constraints.

### 3.2. Multiple Inheritance

In engineering environments, one role may inherit from multiple roles:

~~~mermaid
flowchart TD
    L["ReleaseCoordinator"] --> D["DeployViewer"]
    L --> C["ChangeTicketReviewer"]
    D --> DP["deployment:read"]
    C --> CP["change-ticket:read"]
    L --> LP["release:coordinate"]
~~~

If:

~~~text
PA(DeployViewer)        = {deployment:read}
PA(ChangeTicketReviewer)= {change-ticket:read}
PA(ReleaseCoordinator)  = {release:coordinate}
~~~

then:

~~~text
Perm(ReleaseCoordinator)
  = {deployment:read, change-ticket:read, release:coordinate}
~~~

**Not every pair of roles is comparable.** `DeployViewer` and `ChangeTicketReviewer` are two roles **with no inheritance relation between them**; that is a normal property of a partial order.

### 3.3. A Permission Can Arrive via Multiple Paths

~~~mermaid
flowchart TD
    A["OpsLead"] --> B["ProductionViewer"]
    A --> C["IncidentResponder"]
    B --> P["logs:read"]
    C --> P
    C --> R["incident:acknowledge"]
~~~

A permission like `logs:read` can come from two branches. If you delete `OpsLead >= ProductionViewer`, `OpsLead` **still retains `logs:read` via `IncidentResponder`**. Therefore, **removing one inheritance edge does not prove a permission is gone**. Recompute all permission paths.

### 3.4. Avoiding Inverted Inheritance

Suppose viewer only reads reports, whereas editor needs modification rights. A sensible relation might be:

~~~text
ReportEditor >= ReportViewer
~~~

The inverted relation:

~~~text
ReportViewer >= ReportEditor
~~~

gives viewers edit permissions—a simple example of **privilege escalation from misdesigned hierarchy**, rather than anyone being directly granted an admin role.

## 4. Computing Effective Permissions

For a role `r`:
- `DirectPerm(r)` is the set of permissions directly assigned to the role.
- `JuniorClosure(r)` is the set consisting of `r` and all junior roles reachable via inheritance edges.
- `EffectivePerm(r)` is the **union** of permissions assigned to every role in the closure.

~~~text
EffectivePerm(r) = union(DirectPerm(j) for j in JuniorClosure(r))
~~~

For a user with direct role assignments:

~~~text
EffectivePerm(user) =
    union(EffectivePerm(r) for r in AssignedRoles(user))
~~~

This is the **basic RBAC permission model**. In real systems, **active roles**, SoD, resource/unit conditions, durations, account status, deny policies, or ABAC may further restrict enforced effective permissions. **Do not treat the permission union as the complete ALLOW decision for every application.**

### 4.1. Illustrative Policy Data Example

~~~yaml
roleDefinitions:
  ReportViewer:
    directPermissions:
      - report:read

  ReportEditor:
    inherits:
      - ReportViewer
    directPermissions:
      - report:update

  AuditViewer:
    directPermissions:
      - audit:read

  FinancePowerUser:
    inherits:
      - ReportEditor
      - AuditViewer
    directPermissions:
      - export:restricted

assignments:
  person-2048:
    roles:
      - FinancePowerUser

scopePolicy:
  department: Finance
  environment: production
~~~

This is an **organization-defined illustrative YAML schema**, not a standard format for SCIM, OIDC, or a specific IAM product. In this model:

~~~text
FinancePowerUser inherits:
  ReportEditor -> ReportViewer
  AuditViewer

Effective permissions:
  report:read
  report:update
  audit:read
  export:restricted
~~~

However, `department: Finance` or `environment: production` only takes effect **if the PDP/application actually enforces those conditions**. Do not assume a line of YAML metadata limits access automatically.

### 4.2. Pseudocode for Closure Calculation and Cycle Detection

~~~text
function effectivePermissions(role, roleGraph, directPermissions):
    visited = set()
    visiting = set()
    resultPermissions = set()

    function visit(current):
        if current in visiting:
            throw InvalidRoleHierarchyCycle(current)

        if current in visited:
            return

        visiting.add(current)
        for each junior in roleGraph.juniorsOf(current):
            visit(junior)

        visiting.remove(current)
        visited.add(current)

        for each permission in directPermissions[current]:
            resultPermissions.add(permission)

    visit(role)
    return resultPermissions
~~~

This traverses the graph **senior → junior**, using `visiting` to detect cycles along the recursion path and `visited` to avoid redundant work. Each permission merges into a set so multiple inheritance causes no duplicates.

**This is only pseudocode**, omitting production requirements: tenant isolation, policy versioning, role pagination, caching, concurrency, depth limits, role activation, SoD, deny policies, ABAC attributes, time checks, and auditing. Do not drop it directly into a sensitive app as an authorization engine.

### 4.3. Caching Effective Permissions

When role or user counts grow large, systems may cache closures or effective permission sets. Explicitly design:
- **Cache keys** including tenant, role-policy version, graph version, and applicable scope.
- Invalidation when adding/removing hierarchy edges or changing permissions/assignments.
- Minimizing lag between new policy and stale tokens/sessions/role caches.
- Handling cache errors or unavailable graph sources.
- Proving **readback actual access** after revocation.

Especially for Leavers or admin role revocations, **waiting for default cache expiry can leave unauthorized residual access**. Choose revocation/check policies aligned with risk and application design.

## 5. Role Hierarchy and the Least Privilege Principle

**Least privilege** requires a subject to receive only the access needed for their duties and valid timeframe. Hierarchies centralize shared permissions, yet can also over-broaden access.

### 5.1. Inheritance Can Cause Over-Privileging

Suppose `FinanceManager` receives:

~~~text
FinanceManager >= FinanceAnalyst
FinanceManager >= PaymentApprover
~~~

While:
- `FinanceAnalyst` holds `payment:create`.
- `PaymentApprover` holds `payment:approve`.

If SoD policy forbids one person from both creating and approving payments, this hierarchy **generates a conflicting permission combination**, even though the person holds only **one** direct role: `FinanceManager`.

**Do not resolve this by claiming "a Manager must obviously have every subordinate permission."** Redesign roles, inheritance edges, approval workflows, or segregation constraints per policy.

### 5.2. Separating Small Reusable Roles and Business Roles

One approach:

| Type | Function | Example |
| --- | --- | --- |
| **Technical permission role** | Groups stable technical permissions in an app. | `ERP_ReportReader`. |
| **Business role** | Expresses job responsibilities and maps to approved technical roles. | `FinanceAnalyst`. |
| **Privileged role** | Sensitive admin rights with extra controls. | `ERP_UserAdmin`. |
| **Temporary/project role** | Project-bound or expiring access. | `AuditProjectReader_2026Q4`. |

Not every role type belongs in a single hierarchy. **Business roles can use mapping/assignment policies** instead of always sitting as "seniors" over technical roles. Pick structures owners can understand, review, and verify for SoD.

### 5.3. Breadth and Depth of Hierarchies

- **Too deep:** hard to trace why a user holds a permission; changes ripple widely.
- **Too broad:** a senior role bundles unrelated permissions, undermining least privilege.
- **Too many similar roles:** causes **role explosion**, harder governance, and overlaps.
- **Ownerless edges:** small edits can unintentionally grant production access.

Add inheritance edges only when there is **a valid, relatively stable permission-inclusion relationship approved by owners**. If roles merely share a few permissions while having distinct lifecycles, use small reusable roles or direct permission assignments instead of forcing inheritance.

## 6. SoD with Role Hierarchies: Hidden Conflicts

**Segregation of Duties (SoD)** limits one subject from holding or simultaneously exercising conflicting rights per policy. Two commonly cited forms:

| Type | Objective | Example |
| --- | --- | --- |
| **Static SoD (SSD)** | Prevent a user from being authorized/assigned conflicting role combinations; must account for hierarchies and policy. | No individual may hold creation and approval rights for the same transaction type in a forbidden scope. |
| **Dynamic SoD (DSD)** | Prevent activating/using conflicting role combinations in the **same session/context** per deployment model. | Someone with multiple valid duties cannot activate two conflicting roles together. |

**Real-world SoD** may also require **two distinct people on the same transaction**, which role/session sets alone cannot solve. For example, "the approver cannot be the creator of this exact payment" requires checking the **transaction actor**, not merely role names.

### 6.1. Why Evaluate Inherited Permissions?

Suppose:

~~~text
PaymentCreator   -> payment:create
PaymentApprover  -> payment:approve
FinanceSuperUser >= PaymentCreator
FinanceSuperUser >= PaymentApprover
~~~

If the SoD engine inspects only **directly assigned** roles, a user holding `FinanceSuperUser` goes undetected because they have no direct UA to `PaymentCreator` and `PaymentApprover`. Yet effective permissions permit both actions.

SoD checks must analyze:
1. Directly assigned roles.
2. Role hierarchy closure.
3. Inherited actual permissions.
4. Conflicting scopes/resources/business states.
5. Dynamic activation and transaction-level checks if policy requires.

### 6.2. Hierarchy and DSD

DSD can let a user hold two roles without **activating them simultaneously**. However, if a **senior role inherits both permission sets**, restricting only activated role names may be **insufficient**: activating the senior role still grants both permissions. Clarify the system's **role activation/inheritance semantics** and determine whether to split the senior role or add enforcement.

**An SoD policy living only in an Excel sheet/IGA without backend enforcement at the application** is not a technical guarantee. Test effective permissions against realistic scenarios.

### 6.3. Sample SoD Matrix

| Permission A | Permission B | Risk | Control |
| --- | --- | --- | --- |
| `payment:create` | `payment:approve` | Self-creating and self-approving payments. | Separate roles/permissions; transaction checks and independent approval. |
| `user:create` | `audit-log:delete` | Can create accounts and erase tracks. | Restrict log permissions, separate management. |
| `source:merge` | `release:approve` | Can self-modify and self-approve releases. | Four-eyes workflow and branch/release policy. |
| `vendor:update-bank` | `payment:release` | Can alter banking details and disburse funds. | Business/resource-based SoD. |

This matrix is an **example**; application/data owners must define scope, transaction types, and exceptions. Never assume every pair conflicts in every organization.

## 7. Role Hierarchy and Group Nesting: Similar but Not Identical

Systems like directories/IdPs may support **nested groups**. One group can be a member of another, yet **RBAC permission-inheritance semantics** do not automatically equal **directory membership semantics**.

| Criterion | RBAC Role Hierarchy | Directory/IdP Group Nesting |
| --- | --- | --- |
| **Object** | Roles and permission inheritance relations. | Groups and group/user membership relations. |
| **Semantic direction** | Senior receives junior permissions. | Subgroup members may count as parent group members in some systems. |
| **Standardization** | RBAC model defines permission inheritance semantics. | Depends on directory, app, and nested-membership support. |
| **Role in SSO** | Can map to claims/roles per integration. | IdP may emit group claims, often with size/config limits. |
| **SoD** | Must evaluate role and permission closures. | Group lists may serve only as policy inputs. |
| **Lifecycle changes** | Editing hierarchy/assignments affects effective rights. | Editing group membership takes effect per target sync mechanism. |

### 7.1. SCIM 2.0 Groups Are Not an RBAC Hierarchy Standard

**SCIM** standardizes **User/Group** resources and provisioning protocols, yet **defines no cross-application standard for senior/junior RBAC role hierarchies**. A SCIM Group may contain a `members` array of users or groups if supported by the provider; however, that **does not guarantee**:
- Nested groups are resolved into effective memberships.
- Application roles inherit permissions under an RBAC model.
- SCIM knows all permissions inside the app.
- Access disappears immediately when a connector removes membership.

If an app uses internal roles, IAM needs **clear mappings** from business/technical roles to appropriate Groups/entitlements/APIs.

### 7.2. Example: "In Group Yet Lacking Access"

An IdP sends group claim `finance-portal-users` to an RP via OIDC/SAML. The app authenticates the user and creates a session yet lacks the internal `REPORT_READER` role. Conversely, a user is removed from the IdP group while the app retains a direct role or stale session.

**SSO AuthN** verifies the user, **SCIM provisioning** syncs accounts/groups, and the **RBAC engine/app** applies role hierarchies and permissions. Never collapse these three layers into one "login succeeded" conclusion.

## 8. Combining RBAC Hierarchy with ABAC and Context Conditions

Role hierarchies describe **which permissions may be inherited**. Yet many apps must also evaluate **department, resource, location, transaction type, account status, and time**—the domain of **Attribute-Based Access Control (ABAC)** or contextual controls.

### 8.1. Same Permission, Different Data Scope Example

Suppose `FinanceEditor >= FinanceReader` and both allow operations on reports. Two users hold `FinanceEditor`, yet:
- Lan has `department=VN-Finance`.
- Mai has `department=SG-Finance`.

If policy permits access only to reports where `resource.department == subject.department`, Lan and Mai **cannot read the same set of reports**, despite identical role hierarchies.

~~~text
decision = (
    account.isActive
    AND roleEffectivePermissions.contains("report:read")
    AND resource.department == subject.department
    AND session.authAssurance >= policy.requiredAssurance
    AND noApplicableSoDConflict
)
~~~

This is **conceptual policy pseudocode**, not generic ABAC engine syntax. Rules must actually be checked by server-side enforcement points, never relying on arbitrary client claims.

### 8.2. Senior Roles Must Not Bypass Data Scope

When a senior role inherits `report:read`, that does not imply reading **every report in the enterprise**. Model clearly:
- Permissions define action types.
- Roles indicate responsibilities or eligible rights.
- Resource and subject attributes constrain data objects.
- Policy decides based on runtime context.

**Design trap:** creating `GlobalManager` inheriting `RegionalManager` and implicitly expanding resource conditions to "global." Access scopes must be explicitly represented and approved, never inferred from a role name.

### 8.3. Deny Policies and Evaluation Order

Basic RBAC commonly assumes permissions are **additive** across roles. Yet products may feature **explicit deny**, attribute conditions, policy precedence, or distinct conflict-resolution rules. When two grant paths and a deny meet:
- Do not assume "allow always wins."
- Do not assume "deny always wins" without checking the specific policy engine.
- Inspect the app's policy/enforcement logic and test edge cases.

Revocation under hierarchies requires observing **effective access**, not just theoretical permission unions.

## 9. Role Hierarchy in Joiner: Granting Foundational Roles Right

Joiner begins with an **authoritative HR or sponsor source**, accurate proofing/enrollment, and verified engagement dates. IAM then computes needed roles from business roles, assignments, project memberships, and policies.

~~~mermaid
flowchart TD
    H["HRIS / sponsor: Joiner"] --> I["Verify identity, employment, effective date"]
    I --> R["Compute business roles and technical roles"]
    R --> C["Compute hierarchy closure + effective permissions"]
    C --> S{"Least privilege, SSD/SoD, approvals met?"}
    S -->|No| Q["Await approval / fix role design"]
    S -->|Yes| P["Provision account + roles/groups in targets"]
    P --> V["Read back entitlements and test actual access"]
    V --> A["Record audit and enroll in access review/JML"]
~~~

### 9.1. Avoid Redundantly Assigning Junior Roles Alongside Senior Ones

If `ReportEditor >= ReportReader`, assigning both directly to a user may be unnecessary and muddy grant provenance. In some systems, direct junior assignment creates an **independent access path**: when `ReportEditor` is revoked on Mover, the user retains `ReportReader` via direct UA.

However, a valid business reason might exist for holding the junior role independently (e.g., another assignment needing read access). IAM must record **grant source, owner, and duration** for every path rather than blindly wiping overlapping roles.

### 9.2. Timely Activation

Accounts may be pre-staged before a worker's start date per policy; yet sensitive roles and AuthN/SSO sessions should activate only once effective conditions hold. Hierarchies do not alter JML milestones. If a senior role is active early, all inherited junior permissions can become usable immediately if the app enables the account.

**Example:** an account is created 3 days early for onboarding; if senior role `ProductionOperator` is already active, inherited `ProductionViewer` and direct production operations take effect at once. Solve this with staged/disabled account states, `effectiveAt`, and proper verification.

## 10. Role Hierarchy in Mover: Removing Old Access Beyond Job Titles

Movers normally retain the same identity/IdP account while **desired access** must be recomputed for the new role, concurrent assignments, time-bound projects, and approved exceptions.

### 10.1. Example Transferring Operations → Finance

| Permission/Role | Before Mover | Desired After Mover | Action |
| --- | --- | --- | --- |
| `AllEmployees` | Yes. | Keep. | Do not remove still-needed baseline membership. |
| `ProductionOperator` (senior) | Yes. | No. | Revoke senior assignment and verify junior permissions. |
| `ProductionViewer` via hierarchy | Yes, indirectly. | No, if unjustified. | Check whether another path exists; do not check UA alone. |
| `FinanceReader` | No. | Yes, per baseline/approval. | Grant accurate role/tenant/data scope. |
| `PaymentApprover` | No. | Only with approval and SoD. | Do not auto-grant from "Manager" title. |
| `IncidentResponder` (exception) | Yes, time-bound. | May keep until expiry if valid. | Store owner, scope, and expiration. |

**Principle:** Mover is not "add new roles and forget old ones." Compute **KEEP / REMOVE / GRANT** over effective permissions, assess SoD, and verify target apps.

### 10.2. When Revoking a Senior Role Leaves Permissions Behind

Suppose Lan has:
- Direct UA `ProductionOperator`.
- Direct UA `IncidentResponder`.
- `ProductionOperator >= ProductionViewer`.
- `IncidentResponder >= ProductionViewer`.

Revoking `ProductionOperator` **does not strip `ProductionViewer` from Lan**, because another path exists via `IncidentResponder`. If Mover policy requires ending all production access, check whether `IncidentResponder` remains valid and handle exceptions plus all inheritance paths.

### 10.3. Checking Global Hierarchy Changes Affecting Unrelated Users

Another Mover-adjacent risk occurs when an admin **edits a global hierarchy edge**, for instance adding:

~~~text
FinancialAuditor >= PaymentApprover
~~~

This could grant payment approval rights to **every user holding `FinancialAuditor`**. Approval workflows must run **full impact analysis across all affected holders**, not just the requester's ticket.

## 11. Role Hierarchy in Leaver: Closing Every Access Path

When HRIS/sponsors emit an effective Leaver, IAM must identify **all accounts and entitlements** belonging to the subject—direct roles, inherited permissions, local/privileged accounts, and temporary rights.

Leaver typically combines:
1. **Blocking AuthN/accounts** at the IdP/apps per policy and effective time.
2. Revoking UAs or groups/entitlements at targets.
3. Inspecting role hierarchies and alternative grant paths if accounts are not deleted immediately.
4. Revoking/constraining sessions, tokens, API keys, and local credentials where appropriate.
5. Reconciling **effective access** across mandatory apps.
6. Recording evidence, lingering errors, and remediation owners.

**Removing one senior role does not prove a Leaver lost access.** Besides other roles, apps may maintain live sessions or previously issued tokens. Disabling the IdP also does not necessarily stop local logins or API tokens in legacy apps.

### 11.1. Rehire and Account Restoration

For rehires, reusing an old identity/account requires verifying **person linking**, new employment status, and policy. Never automatically restore old role hierarchy assignments just because employee numbers or emails match. Compute desired access from **current duties**, evaluate SoD and current policies, then provision and read back.

## 12. Service Accounts and Role Hierarchies

**Service accounts/workload identities** may use technical roles similar to users, yet their lifecycles do not follow HR JML. For example, job `billing-etl` holds `DataExporter` inheriting `DataReader` to read and export authorized datasets.

| Factor | Example | Control |
| --- | --- | --- |
| Workload identity | `billing-etl` | Clear ID, owner, and purpose. |
| Target account | `svc-billing-01` | Separated from personal accounts and HR employee IDs. |
| Senior role | `DataExporter` | Verify all junior permissions. |
| Inherited permission | `data:read` | Constrain resources/tenants per policy. |
| Direct permission | `data:export` | Approve scope and monitor data. |
| Credentials | Workload federation, certificates, or protected secrets. | Rotation/revocation and proper audit. |
| Lifecycle | Owner changes roles, workload retires. | Transfer owner, review access, deprovision when truly unused. |

**Do not remove a workload's roles merely because its owning engineer leaves**, if the service must keep running. However, revoke the leaver's admin permissions, assess credentials they knew or could access, transfer ownership, and review inherited service-account rights.

### 12.1. Avoiding Human Roles for Workloads

A `HumanPlatformAdmin` role may carry UI, user-management, or audit permissions unnecessary for a job. Assigning it to a service account creates **excess privilege**, especially when senior roles inherit many junior roles. Design workload-specific roles around **minimum resources and operations**, with environment scopes and credential limits.

## 13. IdP, SSO, SCIM, and Propagating Role Hierarchies

Role hierarchies may be managed in **IAM/IGA**, **directory/IdP**, **target applications**, or an **authorization service**. Each represents them differently.

~~~mermaid
flowchart TD
    H["HRIS/JML authoritative events"] --> IAM["IAM/IGA: desired roles + approvals"]
    IAM --> GRAPH["Role hierarchy + SoD policy + effective access"]
    GRAPH --> PROV["Provisioning mappings"]
    PROV --> IDP["IdP groups / app assignments"]
    PROV --> APP["App roles / entitlements / SCIM Group"]
    IDP --> SSO["SSO: AuthN, MFA, claims"]
    SSO --> APP
    APP --> PDP["RBAC/ABAC enforcement in application"]
    PDP --> AUDIT["Audit + reconciliation"]
    AUDIT --> IAM
~~~

### 13.1. Permissions Can Be "Expanded" at Multiple Layers

| Layer | What Can Happen | Risk to Check |
| --- | --- | --- |
| **IAM/IGA** | Computes inherited access and emits technical role grants. | Bad graph grants many unintended entitlements. |
| **IdP/directory** | Group nesting or app assignments produce effective access. | Unclear if app resolves nested groups like the IdP. |
| **SCIM connector** | Creates/updates Users/Groups at target. | SCIM does not standardize all hierarchy semantics. |
| **Application** | Internal roles inherit permissions per local policy. | Mapping diverges from IAM; direct grants missed. |
| **SSO token/claim** | Token reflects a role/group snapshot at issuance. | Stale claims can remain valid after Mover/Leaver. |
| **PDP/PEP** | Decides ALLOW/DENY per permissions and context attributes. | Caches or incomplete checks lead to residual access. |

**There is no universal SCIM standard for "create a Senior ≥ Junior edge."** Providers may use proprietary APIs for role hierarchies or support flat groups only. Integrations must specify **the source of truth for the role graph**, mappings, and how actual access is verified.

### 13.2. SSO Does Not Evaluate Role Hierarchies by Itself

**IdP/SSO** verifies users via OIDC/SAML and can emit configured group/role claims. Applications must verify issuer, audience, signature, timestamps, and account mapping, then enforce authorization per authoritative policy.

A claim `roles=["ReportEditor"]` is an input; **it does not guarantee what `ReportEditor` inherits** unless the app shares the corresponding graph. Conversely, an RP can receive stale claims after hierarchy changes. Define **who computes effective permissions and when policies refresh**.

### 13.3. SCIM Groups Do Not Understand SoD

SCIM can sync user/group memberships, yet **SoD and least privilege must be enforced at the decision and/or enforcement layers**. If IAM grants two conflicting groups due to broken graph mappings, SCIM APIs may succeed while creating business risk. Thus, "provisioning success" does not equal "policy compliant."

## 14. Governance and Change Approval for Hierarchies

Role hierarchies must not be edited like casual configuration tables. They are **authorization policies** with broad impact. Every role and edge needs metadata, an owner, and change control.

| Attribute | Meaning |
| --- | --- |
| **Role ID / namespace / tenant** | Stable identifier avoiding name collisions. |
| **Role description / purpose** | Why the role exists and which duties it serves. |
| **Direct permission set** | Base permissions of the role, published source, and owner. |
| **Parent/child edges** | Senior/junior relations and inheritance rationale. |
| **Business/application owner** | Accountable party for validity and approval. |
| **Risk classification** | Whether role involves privileges, sensitive data, or SoD conflicts. |
| **Policy version/effectiveAt** | Graph version and activation timestamp. |
| **Approval and review refs** | Evidence of approver and review cycle. |
| **Provisioning mappings** | Links to IdP groups, SCIM Groups, app roles. |
| **Deprovisioning rules** | How to revoke the role and verify target permissions. |

### 14.1. Change Management Workflow for Inheritance Edges

1. Propose `Senior >= Junior` with **business justification** and owner.
2. Verify no **cycles** exist and hierarchy semantics remain valid.
3. Compute the **permission delta** for the senior role and all **ancestor roles** that may inherit from it post-change.
4. Compute all affected **users/service accounts**, including indirect assignments and active sessions if relevant.
5. Run checks for **least privilege, SSD/DSD/SoD, sensitive data, and privilege escalation**.
6. Assess impact on environments/tenants, APIs/mappings, IdP groups, and applications.
7. Approve per policy, especially for privileged or financial roles.
8. Deploy with **versioning, effective time, and a tested rollback plan**.
9. **Read back effective permissions/target entitlements**, rather than merely saving the graph.
10. Audit, monitor drift, and schedule access reviews.

### 14.2. Delta Analysis Detects Dangerous Changes

Suppose an edge is added:

~~~text
OpsSupervisor >= CloudAdmin
~~~

If `CloudAdmin` holds `iam:manage-users` and `cloud:full-access`, everyone holding `OpsSupervisor` (or more senior roles) can receive these rights. Before approving, answer:
- How many users/service accounts are impacted?
- Which new sensitive permissions are gained, and in which tenants?
- Are there SoD conflicts or data-scope breaches?
- Must sessions/tokens/role caches be refreshed or blocked?
- If the edge is rolled back, will apps actually remove independently provisioned permissions?

**Adding one edge affects more than the two endpoint roles**: permissions propagate through the **entire ancestor closure**.

### 14.3. Versioning and Rollback

Rolling back a hierarchy edge does not necessarily roll back **separately provisioned entitlements** or sessions/tokens across targets. After rollback, run reconciliation and check for residual permissions.

Sample change record:

~~~json
{
  "changeId": "RBAC-CHG-2026-041",
  "tenant": "workforce",
  "roleEdge": {
    "seniorRoleId": "finance-report-editor",
    "juniorRoleId": "finance-report-reader",
    "operation": "ADD"
  },
  "policyVersionBefore": "rbac-v20",
  "policyVersionAfter": "rbac-v21",
  "risk": "MEDIUM",
  "approvalRef": "APPROVAL-4881",
  "impactAnalysisRef": "RBAC-IMPACT-104",
  "effectiveAt": "2026-12-01T00:00:00+07:00",
  "implementationStatus": "PENDING_VERIFICATION"
}
~~~

This is **illustrative policy-governance JSON**, not a standard RBAC/SCIM/OIDC format. `PENDING_VERIFICATION` matters: saving a graph change does not guarantee target applications have finished syncing.

## 15. Reconciliation: From Role Assignment to Effective Access

**Desired state** is the set of roles/permissions/constraints IAM deems an identity **allowed to hold** as of an effective time. **Actual state** is the **real** accounts, groups, roles, permissions, and sessions/tokens across targets.

Distinct checks:

| Check | Question | If Skipped |
| --- | --- | --- |
| **Direct UA** | Which roles are directly assigned to the user? | Misses unjustified assignments. |
| **Hierarchy graph** | Which junior roles does a senior role inherit? | Misses indirect permissions. |
| **Direct PA** | Which specific permissions are assigned to each role? | Unknown where permissions propagate from. |
| **Effective permission** | Which actions can the user actually perform? | Closes tickets while access persists via another branch. |
| **SoD/ABAC** | Are there conflicts or resource/scope overruns? | Appears RBAC-compliant yet violates business rules. |
| **Target account/group** | Are SCIM/IdP/app synced accurately? | Drift between IAM and applications. |
| **Session/token/credential** | Can old access still be used via issued sessions/tokens? | Residual access after Mover/Leaver. |
| **Audit evidence** | Can you prove who decided and what resulted? | Difficult investigation and compliance proof. |

### 15.1. Do Not Equate "Role Removed" with "Permission Lost"

Suppose:

~~~text
AssignedRoles(Lan) = {RoleA, RoleB}
RoleA >= Viewer
RoleB >= Viewer
PA(Viewer) = {report:read}
~~~

Removing `RoleA` leaves Lan with `report:read` via `RoleB`. **If read access remains valid via `RoleB`**, nothing else needs removing. **If policy requires losing the permission completely**, verify whether `RoleB` remains justified and handle accordingly.

### 15.2. Audit Proving the Grant Path

A record explaining a permission should include its **provenance path**:

~~~text
identity: person-2048
target: finance-portal / tenant-vn
targetAccount: finance-user-882

effectivePermission: report:read
sourceAssignment: FinancePowerUser
inheritancePath:
  - FinancePowerUser
  - ReportEditor
  - ReportViewer
permissionOrigin: ReportViewer
policyVersion: rbac-v21
sourceEvent: HR-MOVER-2026-088
verifiedAt: 2026-12-01T08:05:00+07:00
~~~

This is an **access-path explanation model**, not a standard SCIM payload. It answers "why does the user have this permission?"; protect personal data during audits and omit credentials/tokens from evidence.

### 15.3. Latency and Eventual Consistency

In distributed systems, IAM may update the hierarchy first, the SCIM connector updates Groups next, and the app refreshes caches/tokens later. Workflows may need states:
- `PLANNED` — decision approved.
- `EXECUTING` — updating graph/assignments.
- `PENDING_RECONCILIATION` — target match not yet proven.
- `VERIFIED` — verification passed.
- `REMEDIATION_REQUIRED` — residual access or sync failure exists.

Never mark `VERIFIED` merely because an API returned HTTP 200. For privileged access, monitor revocation timelines per policy; sync failures require owners and risk mitigations.

## 16. Practical Scenario: Role Hierarchy Causing SoD Conflict

**Context:** An internal payment application has roles:

~~~text
PaymentViewer       -> payment:read
PaymentCreator      -> payment:create
PaymentApprover     -> payment:approve
FinanceTeamLead     -> finance:manage-workflow
~~~

A proposed role hierarchy:

~~~text
FinanceTeamLead >= PaymentViewer
FinanceTeamLead >= PaymentCreator
FinanceTeamLead >= PaymentApprover
~~~

### 16.1. Pre-Deployment Analysis

If policy requires separating payment creators from payment approvers, `FinanceTeamLead` inheriting both permissions poses an **SoD risk**. Do not accept the proposal merely because "TeamLead" implies overseeing the team.

Adjustments may include:
1. `FinanceTeamLead` inherits only `PaymentViewer` plus orchestration permissions, **without** automatically receiving create/approve.
2. Assign `PaymentCreator` and `PaymentApprover` by separate duty, with SSD/DSD or appropriate transaction-level controls.
3. If the lead temporarily needs approval rights, use a **time-bound role / JIT privileged access** per policy with audit and conflict checks.
4. The application checks **creator != approver** per transaction, if required by business rules.
5. Read back permissions and run test cases before production.

### 16.2. Mover Scenario

Lan holds `PaymentCreator` and transitions to approval duties. IAM must:
- Verify the HR/sponsor event and `effectiveAt`.
- Revoke invalid creator rights and creator inheritance paths.
- Check open transactions/cases, role grants, and sessions.
- Grant approver only if policy/SoD permits.
- Verify the app account no longer allows Lan to both create and approve transactions in the same scope.

Role transitions cannot be solved by **bundling both roles into `FinanceTeamLead`** if SoD policy forbids it.

### 16.3. Leaver Scenario

After Lan leaves, the IdP account is disabled yet Finance Portal retains a live session or local account. IAM must block that path and revoke target roles/groups. **Role hierarchy analysis is only one part** of deprovisioning controls; accounts, sessions, and credentials still require evaluation.

## 17. Metrics and Alerts for Role Hierarchies

| Metric | Reference Measurement | Risk of Misinterpretation |
| --- | --- | --- |
| **Unreviewed hierarchy edges** | Senior–junior edges lacking owner/approval or overdue for review. | Assuming app-defined edges all comply with policy. |
| **Role hierarchy depth** | Edges along the longest inheritance path per tenant/app. | Greater depth is not always bad; assess explainability. |
| **Role fan-out** | Number of junior roles or permissions a senior role can inherit. | Counting only direct edges while ignoring transitive closure. |
| **Permission overgrant count** | Effective permissions beyond desired state found in reconciliation. | Ignoring direct grants or tokens/sessions. |
| **SoD violations via inheritance** | Cases where role closure creates conflicting permission/role pairs. | Scanning only directly assigned roles. |
| **Role change impact size** | Identities/service accounts and entitlements affected by modifying one edge. | Ignoring ancestor roles and multiple inheritance. |
| **Mover revocation latency** | From when old access should end to when target effective access is verified gone. | Using ticket closure time as the milestone. |
| **Leaver closure coverage** | Proportion of accounts/access paths required to be blocked that are verified per policy. | Treating IdP disable as sufficient across all targets. |
| **Hierarchy drift rate** | Divergence between desired role graph/mappings and actual target permissions. | Checking only role names, not permissions. |
| **Orphaned privileged roles** | Sensitive roles/edges/assignments lacking owners or justification. | Overlooking service accounts and temporary exceptions. |

No single universal fan-out or depth threshold fits every system. A small role carrying `iam:assign-admin` can be riskier than a large read-only role. Prioritize **permission sensitivity and actual exploit paths** in evaluations.

### 17.1. Alerts to Have

- A new edge causes a standard role to inherit admin or sensitive data permissions.
- The role graph contains a cycle, an ownerless role, or a reference to a deleted role.
- A sensitive permission propagates to accounts outside approved scope.
- Mover completed in HR/IGA yet the target retains old permissions.
- A user holds conflicting permissions solely through a senior role.
- A role was removed yet permissions persist via another edge or direct grant.
- A service account inherits broad admin access due to a role-graph edit.
- Policy change lacks versioning, approval, or readback verification.

## 18. Common Design Mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Treating role hierarchy as an HR org chart. | Managers inherit unneeded transaction-creation/admin rights. | Design by permission inclusion and SoD. |
| Inverting senior/junior direction. | Viewers accidentally receive editor/admin permissions. | Clear directional diagrams and effective-permission tests. |
| Inspecting only direct role permissions. | Misses inherited permissions. | Compute transitive closure, validate DAG. |
| Allowing role cycles. | Permissions balloon or model loses clarity. | Reject cycles during change validation. |
| Ignoring multiple inheritance. | Revoking one branch leaves access via another. | Trace all grant paths. |
| Running SSD only on directly assigned roles. | Misses conflicts inherited by senior roles. | Evaluate SoD over role closures/effective permissions per policy. |
| Assuming DSD suffices when a senior role holds both conflicting permissions. | One active role still allows forbidden actions. | Redesign roles and enforce at transaction level. |
| Using group nesting as a default substitute for role hierarchy. | IdP and app evaluate membership differently. | Define mappings, target capabilities, and readback. |
| Assuming SCIM User/Group standardizes all role graphs. | Group sync succeeds while internal roles are wrong. | Inspect target APIs/schemas and policy ownership. |
| Treating stale token claims as permanent authority. | Old access lingers after Mover/Leaver. | Session/token policies, refresh/revocation, and app checks. |
| Assigning a terminated employee's account to a new role to "fix login." | Bypasses lifecycle controls. | Verify HR status; never reactivate Leavers out of band. |
| Arbitrarily deleting workload roles when the service owner leaves. | System outage or lingering secrets. | Transfer ownership; manage personal access and workload lifecycle separately. |
| Modifying hierarchy edges without impact analysis. | Masses of users gain new permissions. | Compute ancestor closure, review/approve, and test. |
| Closing tickets once the graph saves without checking targets. | Residual access or provisioning drift. | Read back permissions/groups/roles and effective access. |

## 19. Design/Operations Checklist and Exercises

### 19.1. Pre-Production Checklist for Role Hierarchies

- [ ] Every role has a recognized **role ID, description, owner, and permission set**.
- [ ] Direction `Senior >= Junior` is clear: **senior inherits junior's permissions**.
- [ ] Graph is a valid DAG/partial order; no cycles or ambiguous relations.
- [ ] Both **transitive closure** and **multiple inheritance** are evaluated when computing effective permissions.
- [ ] Role hierarchy derives from **valid permission inclusion**, not copied org charts.
- [ ] Every edge has business justification, approval, version, and `effectiveAt`.
- [ ] Impacted identities/accounts/permissions are analyzed before adding/removing edges.
- [ ] **Least privilege, SSD/DSD/SoD** are verified across both inherited rights and business actions.
- [ ] Senior roles are not used to bypass transaction-level SoD where required.
- [ ] Role activation/session behavior and real-system allow/deny algorithms are understood.
- [ ] When combined with ABAC, data-scope and context policies are enforced server-side.
- [ ] Clear mapping exists among IAM role ↔ IdP group ↔ SCIM Group ↔ app role/entitlement.
- [ ] SSO AuthN, SCIM provisioning, and RBAC authorization are never conflated.
- [ ] Joiner grants accurate roles per identity/effective date; avoid redundant junior grants.
- [ ] Mover computes KEEP/REMOVE/GRANT and checks whether permissions persist via other paths.
- [ ] Leaver blocks accounts and required session/token/local-credential paths.
- [ ] Service/workload identities have dedicated roles, owners, secrets, and lifecycles.
- [ ] Reconciliation compares **desired vs. actual effective access**, not just role names.
- [ ] Audits log role paths, policy versions, actors/approvals, targets, and verification.
- [ ] Alerts exist for privilege escalation, SoD violations, orphaned roles, and sync failures.

### 19.2. Exercise A — Multi-Tier Inheritance

Given `Admin >= Editor >= Viewer`. `Viewer` has `document:read`, `Editor` has `document:update`, `Admin` has `user:manage`. List effective permissions for each role and explain why assigning `Admin` suffices to grant the junior permissions without assigning each role separately.

### 19.3. Exercise B — Revoking One Branch Without Losing Access

Given `OpsLead >= ReportViewer` and `IncidentResponder >= ReportViewer`. Lan is directly assigned both `OpsLead` and `IncidentResponder`. When Mover removes `OpsLead`, does Lan still have `report:read`? Show the **remaining inheritance path** and explain when `IncidentResponder` should or should not be revoked.

### 19.4. Exercise C — SoD Conflict via Senior Role

`FinanceSuperUser` inherits `PaymentCreator` and `PaymentApprover`. Policy forbids one person from creating and approving the same payment. Why is checking only direct UAs insufficient? Propose appropriate **role redesign, SSD/DSD, and transaction-level checks**.

### 19.5. Exercise D — Mismatched Group Nesting

IdP has group `finance-users`, ERP app has role `FINANCE_REPORT_READ`. A user belongs to the group yet the ERP returns 403. Distinguish **SSO/AuthN, SCIM/group provisioning, RBAC hierarchy mapping, and resource-level AuthZ**, and identify the readback steps required.

### 19.6. Exercise E — Adding a New Edge Causing Overgrant

An admin proposes `SupportLead >= UserAdmin` to simplify operations. Identify the **ancestor roles, impacted user/service accounts, permission delta, SoD, and rollback plan** that must be evaluated before approving the change.

### 19.7. Exercise F — Mover, ABAC, and Data Scope

Mai transfers from `Finance-VN` to `Finance-SG`, retaining `ReportEditor`. The hierarchy grants `report:read` and `report:update`, yet ABAC policy requires `subject.department == resource.department`. Explain why keeping the role does not let Mai continue reading VN reports, and how to check stale sessions/claims.

### 19.8. Exercise G — Service Account and Departing Owner

Workload `billing-etl` holds `DataExporter >= DataReader`. The owning engineer leaves, yet the business still needs the job. Should `DataExporter` be removed immediately? Distinguish **departing user's personal permissions**, **ownership**, **credential rotation**, and **workload effective permissions**, then propose a reconciliation checklist.

**Key Takeaways:** **Role hierarchy in RBAC** lets senior roles inherit junior permissions through **transitive and potentially multi-branch relations**, reducing configuration duplication yet increasing risk if a faulty edge spreads permissions to many identities. Designs must be grounded in **permission inclusion, least privilege, and SoD**, not HR ranks. In IAM **Joiner–Mover–Leaver**, compute **effective permissions across all inheritance paths**, coordinate **IdP/SSO, SCIM provisioning, RBAC/ABAC, and session/token controls**, and perform **readback/reconciliation on target systems** to prove unjustified permissions are genuinely revoked.
