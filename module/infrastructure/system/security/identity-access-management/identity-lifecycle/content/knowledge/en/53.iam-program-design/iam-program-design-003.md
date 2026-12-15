# Defining the Role Model in IAM Program Design

In **Identity and Access Management (IAM)**, knowing that an employee is active and has an application account still does not answer the critical question: **what permissions does that person need to do their job, and why?** A *role model* helps the organization translate business requirements into permission sets that can be explained, approved, provisioned, reviewed, and revoked.

Without a clear role model, permissions are often granted by copying a colleague's account, manually adding groups one by one, or retaining old permissions after transferring departments. The result is residual access (*privilege creep*), difficult audits, and an inability to automate the **Joiner–Mover–Leaver (JML)** lifecycle.

This lesson belongs to the **IAM Program Design** chapter of module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`. Its focus is building a role model compatible with IdP, SSO, SCIM, **Role-Based Access Control (RBAC)**, **Attribute-Based Access Control (ABAC)**, service accounts, and audit requirements across the identity lifecycle.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **role, entitlement, permission, group, job title**, and identity attributes.
2. Design a role catalog with owners, resource scope, assignment rules, bundled permissions, durations, and review cadences.
3. Choose RBAC, ABAC, or a hybrid model based on job stability and access context.
4. Analyze business roles, application roles, privileged roles, baseline roles, and **Separation of Duties (SoD)** conflicts.
5. Apply the role model to Joiner, Mover, Leaver, temporary access, service accounts, and actual permission state reconciliation.
6. Define metrics for model quality and identify **role explosion**, out-of-policy direct grants, or ownerless roles.

## 2. What Is a Role Model?

A **role model** is the set of rules and structures describing which roles exist, what job need each role represents, what permissions it carries, who is eligible to receive it, who approves it, and when it must be reviewed or revoked.

The core of a role model is linking an access decision to a **verifiable business reason**. For example, "finance team members can view summary reports" is much clearer than "grant three directory groups because the predecessor also had those three groups."

| Concept | Meaning | Example |
|---|---|---|
| **Job title** | HR attribute describing job position; does not inherently equate to permissions. | `Finance Specialist`. |
| **Identity attribute** | Identity information used to evaluate policies. | `departmentId=FIN`, `employmentStatus=ACTIVE`, `tenantId=VN`. |
| **Permission** | Capability to perform an action on a resource. | `expense:approve` on an expense claim. |
| **Entitlement** | Unit of access that a system or IAM can assign, revoke, or review; may be a target role, group, policy, or resource scope. | Membership in `expense-approvers`, IAM role in cloud. |
| **Technical / application role** | Set of entitlements in a specific application or platform. | `EXPENSE_APP_APPROVER`. |
| **Business role** | Group of permissions representing business accountability, which may map across multiple systems. | `FINANCE_ANALYST`. |
| **Directory / IdP group** | Technical group object; can be used to transmit or enforce permissions, but is not necessarily a business role. | `grp-expense-approver-prod`. |
| **Role assignment** | An approved or eligible relationship between an identity and a role, typically with scope/expiration. | Employee A receives `FINANCE_ANALYST` for tenant VN until the review date. |

A **role does not necessarily match a job title**. Two employees with the same title may belong to different projects or tenants and require different data scopes. Conversely, multiple job titles may need a common permission set. A role model must represent access needs, not copy the org chart verbatim.

### Relationship Between Identity, Roles, and Permissions

~~~mermaid
flowchart LR
    S["Identity sources<br/>HRIS / VMS / service catalog"] --> I["Identity + attributes<br/>status, unit, tenant"]
    I --> P["Role assignment policy<br/>eligibility + approval + SoD"]
    P --> B["Business role<br/>job responsibility"]
    B --> T["Technical role<br/>application / environment"]
    T --> E["Entitlement<br/>group, target role, policy"]
    E --> A["Applications / APIs / data"]
    P --> G["ABAC decision<br/>by context and resource"]
    G --> A
    A --> R["Actual permission reconciliation"]
    R --> P
~~~

The diagram shows a **logical** organization. In actual implementations, technical roles can be assigned directly for small cases, or applications can enforce ABAC themselves without syncing every role through the IdP. Regardless of the structure chosen, final permissions in target systems still need to be reconciled against policy.

## 3. Decisions to Clarify Before Building a Role Model

### 3.1. Identify Subjects, Resources, and Actions

A role is meaningful when bound to a precisely described access scope:

- **Subject:** which employees, contractors, partners, service accounts, or workloads will use it?
- **Resource:** which applications, tenants, APIs, databases, projects, or datasets are protected?
- **Action:** read, create, edit, approve, export data, administer, or modify policies?
- **Context:** which tenant, production environment, time window, device, risk level, or ownership relationship restricts the permission?
- **Condition authority:** which system is trusted to confirm department, contract type, employment status, or service owner?

For example, `REPORT_VIEWER` should not implicitly grant permission to view all reports across all subsidiaries. A more precise decision is "read approved financial reports **within the tenant assigned to the identity**."

### 3.2. Align on Scope and Granularity

Roles can be defined organization-wide, per application, per tenant, per data region, or per environment. Choose the unit matching the accountability model:

| Scope | Example | Key Consideration |
|---|---|---|
| Organization-wide | `ALL_EMPLOYEES` receives baseline internal access | Must contain only minimal permissions, never default sensitive data access. |
| By business function | `FINANCE_ANALYST` | Business owner certifies entitlements across multiple applications. |
| By application | `CRM_READ_ONLY` | Application owner is responsible for mapping to native permissions. |
| By tenant / unit | `BILLING_APPROVER` with `tenantId=VN` | Prevent permissions from bleeding into other tenants. |
| By project | `PROJECT_EDITOR` for Project A | Handle joining/leaving projects; avoid static roles per person–project pair if ABAC works better. |
| By privilege / duration | `PROD_DB_ADMIN` valid for 1 hour | Requires appropriate approval, MFA/PAM/JIT, and usage logging. |

### 3.3. Separate Roles from Account Status

`employmentStatus=ACTIVE` may be a prerequisite for an employee to be eligible for access, but it **does not automatically grant privileged roles**. Similarly, an `ACTIVE` account in the IdP does not prove the user is permitted to keep entitlements in an application.

Three layers must be checked separately:

1. **Valid identity:** has an authoritative source and appropriate lifecycle status.
2. **Valid role assignment:** satisfies eligibility, approval, SoD, scope, and expiration.
3. **Active permissions at target:** the role/entitlement has actually been granted, remains valid, or has been revoked.

## 4. Common Role Categories

| Role Category | Purpose | Example | Key Controls |
|---|---|---|---|
| **Birthright / baseline** | Baseline permissions needed when belonging to a verified identity group | `EMPLOYEE_BASIC` | Minimal, granted only when status is valid, revoked on Leaver. |
| **Business role** | Represents business accountability | `FINANCE_ANALYST` | Business owner, entitlement catalog, job-based reviews. |
| **Application role** | Tied to permissions in a specific product | `EXPENSE_APP_APPROVER` | Accurate mapping to native groups/permissions in the app. |
| **Privileged role** | Grants admin rights or sensitive data modification | `PROD_DB_ADMIN` | Approval, MFA/PAM, JIT, expiration, logging, and SoD. |
| **Project / temporary role** | Access for a specific project, task, or timeframe | `PROJECT_A_REVIEWER` | Bounded scope and end date; renewal requires recertification. |
| **Machine / workload role** | Permissions for a service or process | `REPORT_JOB_READER` | Bound to workload ID, service owner, least privilege, and short-lived credentials where possible. |

**Birthright** does not mean "everyone gets every application." It typically includes only safe foundational access, such as internal portal access per identity group. Contractors, customers, or partners have different baselines than employees; avoid granting the same baseline to all created accounts.

**Privileged roles** should not persist forever simply because a user once needed admin rights. When conditions allow, use session-based or explicitly time-bound access; after expiration, entitlements must be removed in target systems.

**Machine/workload roles** are technical roles serving services, not business roles based on the creating engineer's department. When the engineer leaves, service ownership must be evaluated/transferred, while keeping or revoking the workload's role depends on the service lifecycle and risk assessment.

## 5. Choosing RBAC, ABAC, or a Hybrid Model

### 5.1. RBAC — Permissions Through Roles

**Role-Based Access Control (RBAC)** assigns permissions to roles and assigns roles to subjects. For example:

~~~text
FINANCE_ANALYST
  -> EXPENSE_REPORT_VIEW
  -> EXPORT_APPROVED_REPORTS

EMPLOYEE_BASIC
  -> VIEW_INTERNAL_PORTAL
~~~

When an employee is confirmed in the business role `FINANCE_ANALYST`, IAM can provision the entitlements approved in the catalog. RBAC fits well when job responsibilities are relatively stable and many people need identical permission bundles.

**Benefits:** reusable permissions, easy role-based approval, fewer individual permission grants, and easy answers to "why does this person have access?". **Limitation:** creating a separate role for every combination of department, tenant, project, and resource can cause uncontrolled role growth (*role explosion*).

### 5.2. ABAC — Permissions Dependent on Attributes and Context

**Attribute-Based Access Control (ABAC)** makes access decisions based on attributes of the subject, resource, action, and environment. For example, someone holding the role `EXPENSE_APPROVER` may approve an expense claim only when:

- the user has a valid status and is not under a security hold;
- the expense claim belongs to a tenant assigned to the user;
- the amount falls within their approval limit;
- the approver is different from the claim requester;
- the request satisfies any additional control conditions.

Thus, a single generic role `EXPENSE_APPROVER` can be combined with `tenantId`, `approvalLimit`, and `expense.requesterId` to avoid creating hundreds of roles differing only by data boundaries.

### 5.3. Combining RBAC + ABAC

In many IAM programs, the practical model is **hybrid**: RBAC describes *what kind of work is permitted*, while ABAC restricts *on which resources and in what context*.

| Aspect | RBAC Fits When | ABAC Fits When |
|---|---|---|
| Distinguishing job duties | Many people perform stable jobs | Access depends on continuously changing conditions. |
| Tenant / project partitioning | Few scopes, easily managed via scoped role assignments | Many tenants, projects, and resources with inspectable attributes. |
| Approval limits | A few clear permission tiers | Limits vary by rank, monetary amount, or transaction attributes. |
| Approval and review | Business-role assignments are easy to explain | Need to audit attributes and policies used at decision time. |
| Risk | Too many roles and inheritance chains | Incorrect, stale, ownerless attributes or hard-to-test policies. |

A hybrid model **does not mean** every check is enforced at the IdP. The application, API gateway, or policy engine where access occurs must understand the attributes and enforce the corresponding limits. Passing roles via SSO only supplies facts to the application; the application must still enforce authorization rules itself.

## 6. Role Model Design Example for Expense Operations

Suppose an enterprise uses the **ExpenseHub** application with four business responsibilities: employees creating expense claims, managers approving claims, payment staff executing payouts, and auditors viewing data. Policy requires that the person executing payment cannot simultaneously be the final approver for the same expense.

### 6.1. Permission Matrix

| Role | View Claims in Scope | Create Claim | Approve Claim | Execute Payment | View Audit Log |
|---|---:|---:|---:|---:|---:|
| `EXPENSE_REQUESTER` | Yes, own claims | Yes | No | No | No |
| `EXPENSE_APPROVER` | Yes, assigned scope | No | Yes, within limit | No | No |
| `PAYMENT_EXECUTOR` | Yes, items to process | No | No | Yes | No |
| `EXPENSE_AUDITOR` | Yes, audit scope | No | No | No | Yes, read-only |

In this table, "Yes" describes only the **operation type**. Restrictions by claim owner, tenant, amount limit, workflow state, and access window must still be checked by policy at the enforcement point.

**Two layers of SoD to distinguish:**

- **Static SoD:** prohibits one person from holding conflicting roles simultaneously, such as `EXPENSE_APPROVER` and `PAYMENT_EXECUTOR` if mandated by organizational rules.
- **Dynamic SoD:** a person may hold a valid role yet cannot perform two conflicting steps on the **same transaction**—for example, the claim creator cannot approve their own claim. This rule must be enforced by the application or workflow at operation time.

Checking only conflicts between role names is insufficient to guarantee SoD across business workflows.

### 6.2. Distinguishing Business Permissions and Technical Entitlements

Suppose `EXPENSE_APPROVER` is a business role. For implementation, IAM might map it to:

~~~text
Business role: EXPENSE_APPROVER
    -> Application role: EXPENSE_APP_APPROVER
        -> Native entitlement: grp-expense-approvers
            -> Permission: expense:approve
~~~

If the application renames its group, the business role can remain unchanged as long as the business meaning stays the same. The IAM team and application owner update the mapping, verify the result, and record the change history. HR should not have to know every technical group name just to approve business access.

### 6.3. Combining Roles and ABAC Conditions

An illustrative policy:

~~~text
ALLOW approve(expense) IF
    subject.authenticated == true
    AND subject.lifecycleStatus == ACTIVE
    AND subject.securityHold == false
    AND subject.hasEffectiveRole("EXPENSE_APPROVER", expense.tenantId)
    AND expense.tenantId == subject.approvalTenantId
    AND expense.amount <= subject.approvalLimit
    AND expense.requesterIdentityId != subject.identityId
    AND expense.status == PENDING_APPROVAL

DEFAULT DENY
~~~

This is **illustrative pseudocode**, not a policy ready to load directly into a product. Access decisions may also depend on MFA, delegation, session risk, currency, and multi-level approval rules. Data quality for `approvalLimit`, `approvalTenantId`, and `requesterIdentityId` must be controlled; if data is missing or untrusted, the policy must handle it safely for the protected resource.

## 7. How to Build a Role Catalog

A role catalog is the formal governance record for each role. Every entry should have at least:

| Role Attribute | Meaning |
|---|---|
| `roleId`, `displayName` | Stable identifier and readable name; do not use an existing group name as the business code if groups can change. |
| `purpose`, `businessProcess` | Which job requires the role and which rationale justifies granting it. |
| `ownerTeam`, `approver` | Who holds business accountability and who reviews requests. |
| `scope` | Applicable applications, tenants, resources, environments, and boundaries. |
| `eligibility` | Identity attributes and verification conditions to request/assign the role. |
| `entitlements` | Target permissions or technical roles to provision. |
| `conflictsWith`, `constraints` | SoD, mutual exclusion rules, and transaction-level limits. |
| `approvalPolicy`, `duration` | Auto-grant vs. approval required, grant duration, renewal conditions. |
| `reviewCadence`, `reviewer` | Review frequency and access certifier. |
| `riskTier`, `auditRequirements` | Risk level, evidence, logging, and MFA/PAM/JIT where required. |
| `lifecycleStatus`, `version` | Draft, active, deprecated, retired; change management. |

The YAML example below helps describe a role in the catalog. System names, durations, and enums are illustrative only; they do not represent any specific IAM tool's schema.

~~~yaml
roleId: EXPENSE_APPROVER
displayName: Expense Approver
purpose: Approve expense requests within assigned scope
ownerTeam: FinanceOperations
scope:
  application: ExpenseHub
  environment: production
  tenantBinding: assignmentTenantId
eligibility:
  identityTypes: [EMPLOYEE]
  employmentStatus: ACTIVE
  eligiblePositionCodes: [FIN_MANAGER, DEPT_HEAD]
assignment:
  mode: APPROVAL_REQUIRED
  approverRole: FINANCE_ACCESS_OWNER
  maxDuration: P90D
  requireReapprovalOnScopeChange: true
entitlements:
  - target: expensehub/corp-prod
    nativeRole: expense-approver
constraints:
  conflictsWith: [PAYMENT_EXECUTOR]
  denySelfApproval: true
  requireTenantMatch: true
review:
  cadence: P90D
  reviewer: FinanceOperations
riskTier: HIGH
lifecycleStatus: ACTIVE
version: 3
~~~

In this example, `eligiblePositionCodes` only indicates **who is eligible to request or be considered**. Because `assignment.mode=APPROVAL_REQUIRED`, holding an eligible HR position **does not automatically grant the role**. `maxDuration` is the assignment time limit; upon expiration, revocation at the target must be executed and verified.

## 8. Methods for Discovering and Designing Roles

### 8.1. Top-Down — Starting from the Business

Work with process owners, business managers, and application owners to list tasks to be performed, impacted resources, and approval boundaries. Then determine the minimal entitlement set for each task group.

For example, Finance separates the **request approver** from the **payment executor**. This separation originates from business controls before the IAM team even knows which technical permissions in ExpenseHub perform those two operations.

**Advantage:** roles are easy to explain and align with business accountability. **Limitation:** can miss existing technical permissions if actual privileges are not inventoried.

### 8.2. Bottom-Up — Analyzing Actual Permissions

Collect groups, permissions, application roles, access logs, assignments, and usage frequencies from systems in account scope. Find entitlement sets that commonly appear together to propose roles.

**Checkpoint:** common permission clusters are not necessarily correct permission sets. Permissions misgranted years ago or copied across accounts will show up in the data; never include them in standard roles blindly just because many people hold them.

### 8.3. Hybrid — Recommended for Multi-Application Programs

A practical approach:

1. Group subjects and business processes with owners.
2. Identify tasks that must be separated and sensitive resources.
3. Extract existing entitlements from applications, cloud, and directories.
4. Propose roles by accountability, using current data to check completeness.
5. Remove unnecessary entitlements; review special permissions and SoD.
6. Test roles on sample data before automating grants or migrating legacy permissions.
7. Finalize owners, approvals, mappings, lifecycle, and reconciliation mechanisms.

When a role includes multiple technical roles, inspect **effective permissions** across all inheritance relationships. Changing a child role can expand permissions for many business roles; change approval workflows must understand this blast radius.

## 9. Role Assignment Rules and Actual Permissions

Role model design does not end once the catalog has names. You must describe the path from **decision** to **provisioning action** and **evidence in target systems**:

~~~mermaid
flowchart TD
    A["Source event / access request"] --> B["Check identity, attributes, and account scope"]
    B --> C{"Eligible for role?"}
    C -- "No" --> D["Deny / record reason"]
    C -- "Yes" --> E{"Violates SoD or policy?"}
    E -- "Yes" --> D
    E -- "No" --> F{"Approval required?"}
    F -- "Yes" --> G["Authorized approver decides"]
    F -- "No" --> H["Create role assignment with scope / expiry"]
    G -- "Approved" --> H
    G -- "Rejected" --> D
    H --> I["Compute desired entitlements"]
    I --> J["Provision via SCIM / API / PAM / IaC / manual"]
    J --> K["Read back actual permissions at target"]
    K --> L{"State matches?"}
    L -- "Yes" --> M["Record audit and review schedule"]
    L -- "No" --> N["Retry / handle drift / exception"]
    N --> K
~~~

**SSO** enables federated sign-in via SAML/OIDC and can pass roles/claims; **SCIM** creates/updates/disables accounts and groups where supported by the target system. Neither automatically verifies whether the role model is valid in business terms or whether all user permissions have been revoked. When applications grant permissions directly outside the IdP, state must be reconciled at the application.

### Sample Role-to-Entitlement Mapping Table

| Business Role | Technical Entitlement | System / Tenant | Method | Confirming Owner |
|---|---|---|---|---|
| `EMPLOYEE_BASIC` | `internal-portal-user` | Portal / corp | SCIM/API | Workplace IT |
| `FINANCE_ANALYST` | `reporting-finance-read` | Reporting / corp-prod | API | Finance Data Owner |
| `EXPENSE_APPROVER` | `expense-approver` | ExpenseHub / corp-prod | SCIM/API | Finance Operations |
| `PROD_DB_ADMIN` | Session-based DB privileged role | DB / production | PAM/JIT | Infrastructure Security |

Role mappings must also cover permissions that are **not** granted. For example, `FINANCE_ANALYST` can only read approved reports and has no permission to modify payment details. For sensitive privileges, include negative tests to prove enforcement boundaries.

## 10. Role Model in Joiner–Mover–Leaver

### Joiner — Granting the Right Initial Access

When HRIS/VMS confirms a valid relationship and the effective time arrives, IAM retrieves identity attributes, determines baseline roles, identifies matching business roles, and submits requests requiring approval. Source evidence, role assignments, and executed actions must be recorded.

For example: a new Finance hire may receive `EMPLOYEE_BASIC` per policy, while `EXPENSE_APPROVER` is granted only after approval. Do not infer from `departmentId=FIN` that everyone needs payment approval rights.

### Mover — Recalculating Permissions When Job Role Changes

When department, job title, project, data region, or contract relationship changes, IAM compares the **desired** role set with the **existing** role set:

~~~text
previousRoles = validAssignmentsBeforeChange
desiredRoles  = evaluatePolicy(newIdentityAttributes, approvals, scope)

rolesToRevoke = previousRoles - desiredRoles
rolesToGrant  = desiredRoles - previousRoles

for each roleToRevoke:
    revokeMappedEntitlements(roleToRevoke)
    verifyRemovalAtTargets()

for each roleToGrant:
    validateEligibilityApprovalAndSoD()
    grantMappedEntitlements(roleToGrant)
    verifyGrantAtTargets()

reconcileEffectiveAccessAndRecordAudit()
~~~

This is pseudocode. In practice, handle multiple roles granting the same entitlement: **revoke an entitlement only when no other valid basis remains** to retain it. Diff calculation must account for scope (tenant, project, environment), effective dates, approvals, direct grants, and target state. For dangerous conflicts, policy may require **revoking old permissions and confirming removal before granting new ones** to avoid an overlap window holding both conflicting privileges.

For example, an employee moves from expense approver to payment executor. If SoD prohibits holding `EXPENSE_APPROVER` and `PAYMENT_EXECUTOR` simultaneously, you cannot simply add the new role and plan to delete the old one later. Control execution order and verify that approval permissions are gone at the target.

### Leaver — Revoking Roles Across All Provisioning Paths

When employment/contract ends or is terminated urgently, IAM must process all assignments and entitlements within account scope: automated roles, manually approved roles, temporary access, IdP groups, direct cloud permissions, and legacy application permissions.

**Disabling the IdP does not prove all roles have been revoked.** Local accounts, issued tokens, direct application permissions, or secondary accounts may still exist. After revocation actions, read back target state or obtain owner-confirmed evidence; failures must be tracked as incomplete exceptions.

### Note on Security Hold Status

HRIS may report the employee as still `ACTIVE`, while security sets `securityHold=true`. Role assignments may remain in the catalog for governance records, yet effective access must be blocked per policy. A new HR event must not arbitrarily lift a security hold; unlock commands must come from an authorized subject.

## 11. SoD, Least Privilege, and Privileged Roles

### Static and Dynamic Separation of Duties

**SoD** ensures a person or entity cannot independently execute an entire chain of conflicting operations:

| Control Type | Check Question | Example |
|---|---|---|
| **Static SoD** | Is simultaneous ownership of two roles permitted? | Prohibit the same person from both approving expenses and executing payments if prohibited by policy. |
| **Dynamic SoD** | On the current transaction, is this person allowed to act? | The claim creator cannot approve that same claim. |
| **Approval separation** | Is the role approver independent and authorized? | Access requesters cannot self-approve their own special privileges. |
| **Privileged elevation** | Is elevation time-bound and justified? | Grant production admin only during an approved maintenance window. |

Checks must cover **effective permissions**, including inherited roles, direct grants, and dynamic groups. If two roles have non-conflicting names yet both lead to conflicting permissions, checking role names alone will miss SoD.

### Least Privilege and Scope Restrictions

The **least privilege** principle requires granting only the minimum actions and resources needed to accomplish the task. In particular, do not create a `GLOBAL_ADMIN` role just so a user can view reports in one tenant. Whenever possible, combine functional roles with ABAC restrictions on tenant, project, ownership, or time.

For privileged roles, add MFA/strong authentication, session management, Just-in-Time (JIT) elevation, short expirations, and logging. Break-glass mechanisms for emergency recovery require separate governance and cannot simply copy standard admin roles.

### Exception Permissions

Situations may arise where a user needs permissions outside standard roles. Exceptions must have a **business justification, approver, resource scope, start/end timestamps, audit record, and review accountability**. Do not let temporary exceptions become permanent access simply due to a lack of automated revocation workflows.

For exceptions that violate SoD, explicitly approved compensating controls are required in accordance with organizational governance rules; not every SoD violation can be waived with a single signature.

## 12. Roles for Service Accounts and Workloads

For non-human identities, **service owner, workload ID, environment, resources, and purpose** are generally more important attributes than an individual's job title or department.

Suppose a nightly reporting service needs to read aggregated data in production. The role `REPORT_JOB_READER` might include only:

- read access to the exact approved dataset;
- write access for processing logs to a dedicated area;
- access to secrets required for the job;
- restrictions by workload identity and production environment.

Do not grant database administrator rights or full cloud project access simply because it is easier to provision. If the platform supports workload federation or short-lived credentials, that model reduces reliance on static keys.

When the engineer who previously owned the workload leaves, IAM must trigger **ownership review and transfer**; if credentials were tied to that person, disable or rotate them appropriately. Decisions to retire a workload role must be based on the service lifecycle or active risk, because automatically deleting a service's role just because an engineer left can cause production outages.

## 13. Version Governance and Lifecycle of Roles Themselves

Not only **users** have a lifecycle; **roles** must also be managed:

1. **Draft:** state purpose, owner, entitlements, eligibility, SoD, and impact assessment.
2. **Approved:** confirmed by process owner, application owner, and relevant control teams.
3. **Active:** role is eligible for policy-based assignment; every mapping is versioned.
4. **Deprecated:** stop new grants; plan migration of assignments to replacement roles.
5. **Retired:** verify no assignments or dependent entitlements remain; retain audit history per policy.

Changing permissions inside a role can affect **all members currently holding the role**, including those who did not submit a new request. Therefore, conduct impact analysis before adding permissions, test SoD, schedule rollout, prepare rollback, and reconcile actual permissions afterward.

A role without an owner or clear business purpose is a candidate for retirement review. Do not delete a role merely because no recent login appears if it serves periodic processes; cross-check business owners and relevant activity logs.

## 14. Practical Process for Designing a Role Model

An implementation project can follow these steps:

| Step | Activities | Output |
|---|---|---|
| **1. Define scope** | List identity groups, applications, tenants, privileged accounts, service accounts, and lifecycle sources. | Map of subjects, resources, owners, and account scope. |
| **2. Gather business needs** | Interview process owners; identify functions and conflicting operations. | List of tasks, actions/resources, and SoD rules. |
| **3. Inventory current permissions** | Extract user–group–permission mappings, direct grants, and unused permissions. | Entitlement inventory with provenance and owners. |
| **4. Propose roles** | Combine top-down and bottom-up; separate business/technical/privileged roles. | Draft role catalog. |
| **5. Design conditions** | Define eligibility, approvals, ABAC, scope, expiry, inheritance, and SoD. | Assignment and access-check policies. |
| **6. Test and pilot** | Dry-run Joiner/Mover/Leaver, allowed permissions, and denied permissions. | Test report, drift list, and risk assessment. |
| **7. Integrate and deploy** | Map roles into IdP, SCIM/API, PAM, cloud/apps; address manual legacy apps. | Provisioning flows with readback and audit. |
| **8. Operate and recertify** | Review roles, entitlements, assignments, SoD, drift, and ownerless roles. | Governance reports, improvements, and exception handling. |

### Test Scenarios Required

At minimum, include:

1. Joiner has eligible attributes but **lacks approval** for a sensitive role → role must not be granted.
2. Joiner is approved for report-reading role in tenant A → cannot view tenant B.
3. Mover from `EXPENSE_APPROVER` to `PAYMENT_EXECUTOR` → no overlap window holding both conflicting privileges.
4. Leaver → roles revoked at both IdP and applications; local accounts or direct grants are not missed.
5. Role assignment expires → permissions at target are revoked and verified.
6. Role entitlement mapping changes → existing members receive only owner-approved permissions.
7. HRIS reports `ACTIVE` while `securityHold=true` → no effective access.
8. Workload owner leaves → triggers owner transfer and credential review without losing control of the service account.
9. Late/duplicate events or SCIM/API errors → IAM does not silently mark permission changes as successful.

## 15. Metrics for Evaluating Role Model Quality

| Metric | Governance Meaning |
|---|---|
| **Role coverage** | Ratio of entitlements/assignments governed by approved roles vs. unexplained direct grants. |
| **Owner coverage** | Percentage of active roles with valid business and technical owners. |
| **Role assignment accuracy** | Percentage of existing assignments meeting eligibility, scope, approval, and expiry. |
| **Privilege creep / Mover drift** | Old permissions remaining after role changes; measure both count and residual duration. |
| **SoD violation rate** | Unresolved permission or transaction conflicts, categorized by risk. |
| **Role proliferation** | New roles, single-member roles, near-duplicate roles, or unused roles. |
| **Access review completion** | Percentage of reviews completed on time with revocations actually executed. |
| **Leaver deprovision latency** | Time from effective Leaver milestone until entitlements at targets are verified revoked. |
| **Provisioning/reconciliation drift** | Discrepancy between desired roles/entitlements and actual permissions in applications. |

Do not optimize for **as few roles as possible** at the expense of business meaning; nor optimize for **maximally granular roles**. The primary criterion is roles clear enough to audit, with minimal duplication, reflecting actual work, and enforceable reliably.

## 16. Common Pitfalls

- **Roles equal HR job titles:** automatically granting privileges to everyone with the same title even when actual duties differ.
- **Roles equal technical groups:** no visibility into what permissions the group grants, who is accountable, or why a role needs it.
- **Copying current entitlements to create standard roles:** legitimizing historical residual permissions.
- **Bundling all scopes into one broad role:** `ADMIN` granting access across multiple tenants or production when only one environment is needed.
- **Role explosion:** creating a dedicated role for every title–unit–project combination instead of using ABAC or scoped role assignments.
- **Role inheritance without checking effective permissions:** parent roles or nested groups may carry dangerous extra permissions.
- **Checking SoD only at role assignment time:** missing conflicts arising from inherited roles, direct grants, and actual transactions.
- **Only adding roles on Mover:** permissions from the old position are not revoked, accumulating into privilege creep.
- **Marking revocation successful upon sending SCIM:** the target app may fail, delay processing, or still hold local accounts.
- **Using human roles for service accounts:** personnel changes disrupt workloads or bypass service-specific lifecycles.
- **Ungoverned role changes:** adding one entitlement to a role can expand permissions for hundreds of people without approval.

## 17. Applied Exercise

A company has an expense claim system, a financial reporting tool, and a cloud environment. User groups include standard employees, department heads, payment staff, internal auditors, and operations engineers. Corporate policy dictates that claim creators cannot self-approve, and approvers cannot simultaneously execute payments. An operations engineer needs production cloud admin rights only during incident remediation.

Design a role model detailed enough to enter into a catalog:

1. Propose **5–7 roles** with clear `roleId`, purpose, owner, entitlements, and scope; separate at least one business role and one technical role.
2. Specify which roles are granted by birthright, which require approval, and which require short expiration.
3. Write at least **two SoD constraints**, including one static SoD and one per-transaction dynamic SoD.
4. Illustrate ABAC conditions for expense approval by tenant, monetary limit, and claim creator.
5. Present the Mover workflow when an employee moves from approval to payment execution, ensuring both conflicting permissions are never held simultaneously during transition.
6. Describe how IAM verifies Leaver has revoked permissions across the IdP, SCIM-enabled apps, and directly provisioned cloud permissions.
7. Propose three metrics to detect role drift, SoD violations, and residual access.

**Evaluation criteria:** every role has a business purpose, owner, scope, and minimal permission set; eligibility is not confused with approval; tenant/resource limits are enforced; separation of duties controls exist; Mover/Leaver result in actual permission changes and reconciliation evidence; privileged and non-human accounts have appropriate lifecycles.

A complete role model enables the IAM program to explain **who has what permissions, why they have them, who is accountable, and when those permissions must end**. When these rules are tightly coupled with identity sources, account scope, and JML flows, the organization gains a trustworthy foundation for automating provisioning, auditing, and reducing residual access.
