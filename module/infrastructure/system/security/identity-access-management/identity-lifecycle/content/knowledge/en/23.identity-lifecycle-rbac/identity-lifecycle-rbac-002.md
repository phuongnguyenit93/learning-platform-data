# Roles in RBAC and IAM Identity Lifecycle Management

A **role** in **Role-Based Access Control (RBAC)** is an access-governance unit representing the **set of permissions a role holder is allowed to perform** based on job, function, or responsibility. Rather than granting individual permissions to every employee, the system assigns **roles to subjects** while attaching **permissions to roles**. This enables the organization to manage, review, and revoke access more consistently.

For example, a customer support agent holds `support-reader` to read team tickets; a team lead additionally holds `support-supervisor` to assign tickets. However, **holding a role does not imply access to every object**: applications still need limits by **tenant, project, resource, and ABAC conditions**. Within **Identity and Access Management (IAM)**, roles must be managed throughout the **Joiner–Mover–Leaver (JML)** lifecycle to avoid under-provisioning, privilege accumulation, or retaining access for departed users.

## 1. Distinguishing Role, Permission, Entitlement, and Identity

| Concept | Meaning | Example |
| --- | --- | --- |
| **Identity** | Identity of a managed subject | Employee with ID `EMP-2084` |
| **Account** | Account in a specific system | User `crm-782` in CRM |
| **Permission** | Right to perform an action on a resource type/resource | `ticket.read`, `invoice.approve` |
| **Role** | Collection of permissions serving a specific responsibility | `support-reader` |
| **Role assignment** | Binding between an identity/account and a role | Lan assigned `support-reader` |
| **Entitlement** | Effective or assigned access unit in a target system | Application group, local role, ACL |
| **Group** | Collection of subjects/accounts; can be mapped to a role | IdP group `CRM-Support` |
| **Policy** | Rules deciding when access is permitted | Only read tickets in the same tenant |

**A role is not completely synonymous with a group.** A group may collect users for administration, configuration distribution, or permissions across multiple apps; a role represents a permission set in the RBAC model. A system may map an IdP group to an application role, but you should not assume every group is a role or every role is stored as a group.

**A role does not authenticate users.** IdP and SSO handle sign-in; RBAC uses the verified identity along with status and authorization data to decide which actions are permitted.

## 2. Core RBAC Model

Common relations used in RBAC:

- **Users/Subjects (U):** subjects assigned roles.
- **Roles (R):** business or technical roles.
- **Permissions (P):** defined action/resource pairs or rights.
- **User–Role Assignment (UA):** user-to-role assignment relation.
- **Permission–Role Assignment (PA):** permission-to-role assignment relation.
- **Session:** context in which a user may activate a permitted set of roles.

```mermaid
flowchart LR
    U[Identity: Lan] -->|User–Role Assignment| R[Role: support-reader]
    R -->|Permission–Role Assignment| P1[Permission: ticket.read]
    R -->|Permission–Role Assignment| P2[Permission: ticket.comment]
    P1 --> E[Policy enforcement at API]
    P2 --> E
    E --> C[Check tenant / team / JML status]
    C --> D[Ticket resource]
```

In basic RBAC, permissions are defined independently of individuals, avoiding manual assignment of identical permissions. However, **a role assigned in a database does not mean effective access is active in every application**; it also depends on synchronization, sessions, configuration, and enforcement points.

## 3. What Attributes Does a Good Role Need?

A role can be described by a governance contract:

| Attribute | Purpose | Illustrative Example |
| --- | --- | --- |
| `roleId` | Stable key, avoiding confusion upon renames | `crm.support.reader.v1` |
| `displayName` | Friendly name for approvers | Support Reader |
| `description` | Business need satisfied by the role | Read and comment on tickets |
| `permissions` | Set of permissions encompassed by the role | `ticket.read`, `ticket.comment` |
| `owner` | Person accountable for reviewing the role | CRM application owner |
| `riskLevel` | Sensitivity level and required controls | Standard / Privileged |
| `eligibilityRules` | Who is eligible to receive the role | Active Support employees |
| `approvalPolicy` | Who approves the role | Manager or data owner |
| `validity` | Start/expiration dates when applied | 90-day project access |
| `version` | Track permission changes within the role | `2026.11` |

This is an **illustrative** data model, not a mandatory RBAC or SCIM schema. Actual design must fit the IGA/IAM tooling, target system entitlement types, and organizational policies.

**The role owner is not necessarily the direct manager of everyone assigned the role.** The role owner is responsible for the permission set and business meaning; the manager confirms employee need; the data owner approves sensitive data access; these duties may be separated.

## 4. Build Roles from Job Needs, Not Just Org Charts

A role should correspond to **permitted duties**, rather than solely relying on job titles or departments. Two people with the same job title may still be assigned different projects, data regions, and responsibilities.

Example:

| Role | Typical Permissions | Excluded |
| --- | --- | --- |
| `ticket-reader` | Read valid tickets | Delete tickets, export system-wide data |
| `ticket-operator` | Read, update, comment on tickets | Manage other users' roles |
| `ticket-supervisor` | Assign and evaluate tickets | Manage billing |
| `invoice-preparer` | Create vouchers awaiting approval | Self-approve vouchers |
| `invoice-approver` | Approve permitted vouchers | Modify authorization limits |
| `security-auditor` | Read appropriate logs and reports | Edit/delete logs |

**Least privilege** requires that a role contain only the minimum necessary permissions. If `ticket-reader` accidentally includes `user.admin`, everyone holding that role receives excess privilege.

When modifying permissions of a role already held by many users, assess the **blast radius**: a single update can affect thousands of accounts or services. Role management must include versioning, testing, and appropriate approval.

## 5. Business Roles and Technical Roles

Many systems distinguish two layers:

- **Business role:** describes a responsibility understandable to managers, such as "Tier 1 Support Agent."
- **Technical/application role:** represents concrete entitlements such as `CRM_TICKET_READ`, an AD group, or in-app permissions.
- **Composite role:** bundles multiple technical or business roles to simplify provisioning, if supported by tooling.

For instance, the business role `Support-Agent` might map to `CRM_TICKET_READ`, `KB_ARTICLE_VIEW`, and `SUPPORT_DASHBOARD`. **Mappings and dependencies must be managed:** if a permission in CRM is renamed, the business role may fail to grant full access.

**Do not cram all entitlements into one oversized role.** A role allowing operations, billing, administration, and data export is hard to review, creates Segregation of Duties risks, and violates least privilege.

## 6. Role Hierarchy and Permission Inheritance

Some RBAC models support **role hierarchy**: a higher-level role inherits permissions from lower-level roles. For example, `support-supervisor` may inherit `support-reader` permissions and add `ticket.assign`.

```mermaid
flowchart TB
    S[Role: support-supervisor] -->|Inherits permissions| O[Role: support-operator]
    O -->|Inherits permissions| R[Role: support-reader]
    R --> P1[ticket.read]
    O --> P2[ticket.update]
    S --> P3[ticket.assign]
```

Inheritance direction must be explicitly defined per tool; **do not assume every role containing "manager" or "senior" inherits all lower-level permissions**. Overly deep hierarchies or roles reused across multiple departments can produce unintended access.

When reviewing access, compute **effective permissions**, including direct roles, inherited roles, nested groups, local app permissions, and applicable policy conditions. Inspecting only direct roles can miss hidden privileges.

## 7. RBAC Does Not Replace ABAC or Resource Checks

An `order-reader` role generally describes **permission to read the order resource type**, without specifying **which partner's or tenant's orders**. When access scope depends on resources and context, combine with **Attribute-Based Access Control (ABAC)**.

```text
PERMIT read_order IF
    subject.lifecycle_status == "active"
    AND "order-reader" IN subject.effective_roles
    AND subject.partner_id == resource.partner_id
    AND resource.contract_id IN subject.active_contracts
    AND current_time < subject.access_expiry
ELSE DENY
```

This is **pseudocode**, not standard RBAC syntax. The application must obtain `partner_id`, contracts, roles, and account status from **trusted sources**, never trusting client-editable fields.

For example, B holds `order-reader` on a B2B portal, yet the API must still deny queries for partner C's orders. Checking only the role while ignoring resource ownership exposes the system to **Broken Object Level Authorization (BOLA/IDOR)**.

## 8. Role Assignment: Who Receives a Role?

Role assignments can originate from:

1. **Birthright access:** baseline access set based on engagement, position, or job group after Joiner.
2. **Request-based access:** requested by employee or sponsor and approved by owners per policy.
3. **Project/time-bound access:** access with defined effective and expiration dates.
4. **Privileged/JIT access:** elevated access granted briefly under strict controls.
5. **Policy-driven assignment:** IAM derives roles from authoritative attributes such as department and contract type.

Do not treat arbitrary IdP claims or client self-assertions as valid grounds to grant a role. **Successful authentication does not grant a role**; IAM/IGA must compute eligibility, enforce approvals, and reconcile.

A role assignment record should store at minimum **identity ID, role ID, grant source, reason, approver, start/end timestamps, system owner, and status**, aligned with privacy and audit policies.

## 9. Joiner: Timely Initial Role Assignment

An illustrative Joiner flow:

1. HRIS confirms identity, engagement status, and start date.
2. IAM creates a stable identity and performs appropriate identity proofing/enrollment.
3. RBAC policy determines business roles and maps them to technical entitlements.
4. Owners approve sensitive roles; baseline roles are granted per approved rules.
5. Connectors/SCIM create or update accounts, groups, and entitlements in target systems.
6. Ensure permissions take effect **only on the permitted start date/time**.
7. Read back target state and test allowed/forbidden operations.

For example, Lan joins Support. Lan receives `support-reader` on the effective date, whereas `customer-export-admin` requires separate approval. **Creating an account early does not mean activating permissions early.**

If a system does not support direct role assignment, mapping via IdP/AD groups and connectors can be used. Still, verify the group reached the application and maps to the right role, rather than merely trusting a "success" workflow status.

## 10. Mover: Not Just Adding New Roles

Mover carries the risk of **role accumulation**: users change positions, gain new roles, yet old roles are never removed.

| Scenario | Desired State After Mover | What to Verify |
| --- | --- | --- |
| Finance to Analytics | Has `analytics-reader`, loses `invoice-approver` | No longer able to approve invoices in ERP |
| Regular Support to Supervisor | Gains assignment permissions, retains necessary read access | Lacks out-of-policy full data export |
| Moving from Project A to B | Accesses only B resources, barring handover exception | Project A ACLs and ABAC conditions have expired |
| Leaving an admin position | Revoke privileged roles, credentials, and related sessions | No admin access via old tokens |

The proper process is to **recompute the desired role set**, compare against actual roles, and handle both **adding missing access** and **removing excess access**. During handover periods, temporary access requires a reason, owner, and **clear expiration**; never let exceptions become permanent roles.

If roles reside locally in target apps or ACLs are granted directly, removing an IdP group may **not revoke all access**. Reconcile directly at the resource system.

## 11. Leaver: Revoking Roles and Real Access Capability

When an employee or partner ends their relationship, IAM must remove or disable unjustified roles and associated access paths.

| Layer | Action | Reason |
| --- | --- | --- |
| **IdP/SSO** | Disable account and block new logins | Prevent new authentication |
| **SCIM/connector** | Deprovision user/group/role as supported | Revoke application entitlements |
| **Local role/ACL** | Remove directly granted access | Avoid residual access outside connectors |
| **Session/cookie** | Revoke or validate current permissions per policy | Sessions created before Leaver may still be active |
| **Access/refresh token** | Revoke where supported; control lifetimes and access checks | Self-contained JWTs can remain valid until expiry |
| **Technical credentials** | Revoke personal access to secrets/PAM and transfer workload owner | Prevent entry via service accounts |

**Removing a role at the IdP does not immediately invalidate all application sessions and tokens.** Applications must enforce authorization against current permissions or keep session lifetimes appropriately bounded. Leaver is complete when **access no longer works at the resource** with readback/verification evidence.

## 12. SoD: Roles That Must Not Be Combined

**Segregation of Duties (SoD)** reduces the risk of one person performing conflicting steps in a business process.

Example:

- `payment-creator`: creates payment requests.
- `payment-approver`: approves payment requests.
- Under SoD policy, one person must not hold both roles within the conflicting scope.

There are two constraint types:

- **Static SoD (SSD):** forbids simultaneously assigning conflicting roles to the same subject.
- **Dynamic SoD (DSD):** restricts simultaneous activation or use of conflicting roles in a session/action per rules.

Beyond role-based SoD, applications may need **transaction-level checks**: even if a user validly holds roles over time, they must not self-approve a document they created when policy forbids it.

Do not disable SoD merely for an urgent request. If an exception is needed, require authorization, justification, time limits, independent review, and auditing.

## 13. Role Explosion and Redesign Techniques

**Role explosion** occurs when the number of roles grows rapidly because the organization creates distinct roles for every combination of department × project × branch × rank. This makes approvals, reviews, and audits hard to understand.

For instance, avoid creating hundreds of roles like `reader-projectA-north`, `reader-projectB-south`, `reader-projectC-east` when the only difference is **a resource scope attribute**.

Remediation:

1. Keep roles expressing **functions**: `report-reader`, `ticket-operator`.
2. Use ABAC to constrain **project/tenant/region** from trusted data.
3. Group business roles and technical entitlements with clear owners.
4. Retire unused roles or roles with duplicate permission sets.
5. Test inheritance effects, SoD, and change impact.
6. Do not turn roles into dumping grounds for personal exceptions.

Conversely, too few or overly broad roles cause **over-privileging**. Good design balances granularity, approver comprehension, and implementation complexity.

## 14. IdP, SSO, SCIM, and Application Roles

```mermaid
flowchart TD
    HR[HRIS / engagement source] --> IGA[IAM / IGA computes desired roles]
    IGA --> IDP[IdP / AD: groups and attributes]
    IGA --> SCIM[SCIM / connector provisions accounts/groups]
    IDP --> SSO[OIDC / SAML / SSO]
    SSO --> APP[Target application]
    SCIM --> APP
    APP --> AUTHZ[RBAC/ABAC at API and data]
    AUTHZ --> AUDIT[Audit / Reconciliation]
    AUDIT --> IGA
```

- **IdP** authenticates and can supply groups/claims to applications.
- **SSO/OIDC/SAML** federates login; **OIDC ID tokens are not API access tokens**.
- **SCIM** creates/updates users and groups if supported by the provider; it is not a universal runtime role-enforcement protocol for all SaaS.
- **Applications** map groups/claims or local roles to actual permissions.
- **IAM/IGA** governs eligibility, approvals, validity periods, and reviews.
- **Authorization** must run in the backend/API, not merely by hiding UI buttons.

For example, a user belongs to the `Finance` group in the IdP, yet the ERP has a manually assigned `invoice-approver` role. If the user moves and the IdP group is removed, the ERP role may still remain. **Entitlement readback in the ERP** is vital evidence.

## 15. Roles for Partners and Service Accounts

### Partner Identity

A B2B user authenticated by a partner IdP still needs roles approved by the **application owner/contract sponsor**. Roles typically bind to **partner ID, tenant, project, and expiration date**. Never grant permissions solely because the partner IdP authenticated the user.

When the contract expires, the providing system must proactively revoke roles and sessions rather than relying solely on the partner locking their account.

### Service/Workload Identity

Service account roles should describe the machine function required, such as `billing-report-reader`, instead of a convenient `admin`. Workloads may require separate API scopes, environment boundaries, and owners.

Do not tie workload role lifecycles directly to the employment dates of the job creator. When an engineer leaves, transfer ownership, revoke personal access to secrets/CI-CD, and review technical permissions rather than immediately deleting an active workload without checking dependencies.

## 16. Access Review and Account Reconciliation

To ensure roles remain accurate under JML, organizations need periodic and event-driven reconciliation:

1. **Desired state:** valid role set per HR, policy, approvals, and unexpired exceptions.
2. **Observed state:** actual roles, groups, ACLs, and entitlements in IdP/AD/applications.
3. **Correlation:** accurately link target accounts to canonical identities using stable IDs.
4. **Difference:** identify missing roles, excess roles, conflicting roles, and orphan accounts.
5. **Remediation:** provision, deprovision, or investigate exceptions by sensitivity.
6. **Verification:** read back at target, testing **positive** and **negative authorization**.
7. **Audit:** record event source, policy version, owner, outcome, and completion time.

**Do not automatically delete every role differing from baseline** if valid approved temporary access exists. Yet never allow an exception with no owner, no expiration, and no review to become standing privilege.

## 17. Risks and Metrics to Track

| Risk | Symptom | Mitigation |
| --- | --- | --- |
| **Role accumulation** | Mover only adds new roles | Recompute desired roles, revoke old ones |
| **Role explosion** | Hundreds of roles differing only by project | Separate functional roles and ABAC |
| **Over-privileged role** | Basic role includes admin/export permissions | Least privilege and role owner review |
| **SoD violation** | Both creating and approving payments | SSD/DSD and transaction checks |
| **Stale group/token** | Role removed yet session keeps old claims | Control TTLs, revoke, runtime policy |
| **Orphan assignment** | Role has no valid identity/owner | Controlled reconciliation and cleanup |
| **Cross-tenant access** | Valid role reads another tenant's data | Backend ABAC/tenant enforcement |
| **Privilege drift** | Role permissions expanded without approval | Versioning, change review, and audit |

Metrics to track include **percentage of assignments with owners**, **number of privileged roles**, **excess permissions after Mover**, **time to revoke after Leaver**, **number of SoD violations**, **percentage of unused roles**, **count of overdue exceptions**, and **reconciliation coverage at target applications**. One lingering admin role can pose higher risk than thousands of accurately synced basic roles.

## 18. Self-Check Scenarios

**Scenario A:** An employee has the `order-reader` role. Can they read orders for every partner? **Not by default.** Tenant, contract, and ABAC policies must be checked.

**Scenario B:** An employee moves from Finance to Analytics, receives `analytics-reader`, yet retains `invoice-approver`. Is Mover complete? **No.** The old role must be revoked and verified in the ERP.

**Scenario C:** Someone is removed from the `Finance` IdP group, yet the app still holds a directly assigned role. Can you conclude the role is revoked? **No.** Actual entitlements must be reconciled at the application.

**Scenario D:** A single role contains both `payment-create` and `payment-approve`. What must be examined? **SoD conflict** and self-approval risk.

**Scenario E:** Someone signs in using strong MFA. Should they automatically receive an admin role? **No.** MFA verifies/reduces sign-in risk, whereas roles require policy approval.

**Scenario F:** A job's service account holds `system-admin` while only needing to read reports. How to handle? **Reduce to the minimum read role/permissions**, verify dependencies, and maintain clear ownership.

## Key Takeaways

**A role in RBAC** is a bundle of permissions grouped by responsibility and **assigned to subjects**, enabling governance rather than ad-hoc per-person permission grants. Roles need **owners, permission definitions, eligibility conditions, approvals, validity periods, and auditing**, and must pair with **ABAC/resource checks** to enforce tenant and data boundaries. Within **IAM Joiner–Mover–Leaver**, coordinating **IdP/SSO, SCIM/connectors, RBAC/ABAC, service identity management, and reconciliation** ensures the right roles are granted, old roles are removed, and no residual access remains.
