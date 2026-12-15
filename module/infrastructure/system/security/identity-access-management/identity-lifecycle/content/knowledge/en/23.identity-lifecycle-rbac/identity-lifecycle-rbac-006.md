# Static Roles in RBAC: Predefined Roles Managed Across the Identity Lifecycle

A **static role** in **Role-Based Access Control (RBAC)** is a role with a **predefined name, purpose, and permission set** inside a governed directory (*role catalog*). Instead of assigning individual permissions to every person, the organization assigns one or more valid roles to an identity, and the system uses those roles to evaluate which actions are permitted.

For example, the `inventory-viewer` role may include `inventory.read` and `warehouse.list`, while `inventory-editor` adds `inventory.update`. If an employee is assigned `inventory-viewer`, they only have grounds to exercise that permission set, subject to additional limits on account status, resource scope, and security policies.

**Key takeaway:** *static* refers to the **predefinition of the role** or, in some contexts, an **explicit assignment**; it **does not mean the user must keep the role forever**. Memberships can be added or removed automatically based on verified HR events. Even a role's permission set can be updated through approved changes. State clearly how the term is used in each system to avoid confusion.

This lesson belongs to the **RBAC** chapter of the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` module, connecting static roles with **Joiner–Mover–Leaver (JML)**, Identity Provider (**IdP**), SSO, SCIM, RBAC/ABAC, service accounts, reconciliation, and auditing. The goal is to grant the right permissions upon joining, revoke old ones upon role changes, and reduce **residual access** when working relationships end.

After this lesson, you can distinguish roles and permissions, model user–role–permission relations, design a role catalog, control inheritance and separation of duties, compute expected permission sets, and explain how static roles are governed throughout JML.

## 1. Why Are Static Roles Needed?

Suppose an enterprise has hundreds of employees using an order management application. If an administrator assigns `order.read`, `order.create`, `order.approve`, and `refund.execute` individually to each person, it becomes difficult to know who holds what access, who approved it, and which permissions must be revoked when an employee changes jobs.

Static roles turn that into **approved, easily named permission bundles**:

| Static Role | Duty | Illustrative Permissions |
| --- | --- | --- |
| `order-viewer` | View orders | `order.read` |
| `order-creator` | Create and view orders | `order.create`, `order.read` |
| `order-approver` | Approve valid orders | `order.approve`, `order.read` |
| `refund-operator` | Execute approved refunds | `refund.execute`, `refund.read` |
| `audit-reader` | Read reports and audits | `audit.read`, `report.read` |

These are **illustrative conventions**, not default permissions of an IAM product. Every permission must map to the exact application, action, and resource in the real environment.

The benefits are consistency, auditability, testability, and reusability. However, if `order-creator` is misconfigured to include `refund.execute`, everyone holding that role risks being over-privileged. **Predefined roles do not automatically guarantee least privilege**; the role catalog requires owners and a review process.

## 2. Distinguishing RBAC Concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| **Identity / subject** | Person or workload requesting access | `iam-user-1042`, `report-sync-prod` |
| **Permission** | Capability to perform an action on a resource type/scope | `invoice.read`, `invoice.approve` |
| **Static role** | Predefined permission set with a name and purpose | `invoice-approver` |
| **User–role assignment (UA)** | Which identity is assigned which role | An → `invoice-approver` |
| **Permission–role assignment (PA)** | Which permissions a role contains | `invoice-approver` → `invoice.approve` |
| **Group** | Collection of members in a directory or IdP | `finance-approvers` |
| **Entitlement** | Actual right provisioned in a target system | Group membership, application role, API grant |
| **Session / activated role** | Roles activated in an access context if supported by the system | A session using only an auditor role |
| **Policy / constraint** | Conditional or conflict rules when assigning/using roles | SoD, validity window, HR status, MFA |

**A group is not synonymous with a role**. An IdP group may be mapped to one or more application roles. Conversely, an application may manage roles directly without directory groups. Check **approved mappings**, rather than inferring permissions solely from group names.

**A permission is not synonymous with a role**. A permission describes one action; a role represents a bundle of permissions and job responsibilities. If a separate role is created for every person to hold arbitrary permissions, the system falls into *role explosion* and loses governance value.

## 3. User–Role–Permission Model and Baseline Permissions

In basic RBAC, there are two many-to-many relations:

- **UA (User Assignment):** from identities to roles.
- **PA (Permission Assignment):** from roles to permissions.

A subject's baseline permission set can be described as:

\[
Roles(u)=\{r\mid (u,r)\in UA\}, \qquad
Permissions(u)=\bigcup_{r\in Roles(u)} PA(r).
\]

Example:

```text
PA(order-viewer)  = {order.read}
PA(order-creator) = {order.read, order.create}
PA(audit-reader)  = {audit.read, report.read}

UA(An) = {order-creator, audit-reader}

An's baseline permissions:
    {order.read, order.create, audit.read, report.read}
```

**This is only the baseline RBAC permission set.** Final Permit decisions also depend on account status, tenant, specific resources, session, SoD, deny rules, ABAC, and effective time.

If An loses `order-creator` while retaining `audit-reader`, audit permissions must not be revoked. If a permission comes from **two valid roles**, revoke it only when **no valid basis remains**, including remaining roles or approved exceptions.

### Static Roles Can Be Assigned Automatically

Policy may specify: if HR confirms `employmentStatus=ACTIVE` and `department=sales`, IAM assigns `sales-agent` under an approved workflow. `sales-agent` remains a static role because **its permission set is predefined**. Automatic assignment does not turn it into a dynamic ABAC permission bundle.

Distinguish:

1. **Role definition:** what does the role mean and which permissions does it include?
2. **Role eligibility:** which identities are eligible to hold the role?
3. **Role assignment:** which roles are actually assigned, and when do they take effect?
4. **Role activation:** which roles are used within a session, if supported by the system?
5. **Authorization decision:** is a specific request Permitted or Denied after all controls?

## 4. Designing a Static Role Catalog

A governed role catalog should include at least:

| Attribute | Purpose | Example |
| --- | --- | --- |
| `roleId` | Stable ID, independent of display name | `order-approver` |
| Name and description | Duties served by the role | "Approve orders within threshold" |
| Owner | Person or team accountable | `order-operations` |
| Entitlement mapping | Rights in each target application | `order.approve` in OrderHub |
| Eligibility conditions | Status, department, function, project | ACTIVE, assigned approval duty |
| Risk and approval | Sensitivity level, who may approve assignments | Owner approval |
| SoD | Conflicting role or action combinations | Cannot both create and approve orders |
| Duration and review | Start, end, review cadence | 7-day exception, quarterly review |
| Version | Trace changes to permission definitions | `catalogVersion=12` |

**Illustrative** configuration example:

```yaml
roleId: order-approver
displayName: Order Approver
ownerTeam: order-operations
risk: high
eligibility:
  employmentStatus: ACTIVE
  approvedFunction: order-approval
permissions:
  - target: order-api
    actions:
      - order.read
      - order.approve
constraints:
  cannotApproveOwnOrder: true
  scope: assignedOrganization
  requireStepUpAuthentication: true
approval:
  ownerApprovalRequired: true
reviewCadence: quarterly
catalogVersion: 12
```

This **is not a default IdP or policy engine schema**. An attribute like `cannotApproveOwnOrder: true` **only takes effect** if the API/PDP/PEP actually checks the transaction creator prior to approval.

### Least Privilege and Role Granularity

Roles should reflect **stable duties**, not the highest privilege any department member ever needed. `order-viewer` does not need order deletion; `order-approver` does not inherently need order creation. Privileged roles should be separated from baseline access and gated by approval and MFA/JIT where appropriate.

On the other hand, creating a new role for every branch, project, title, and status makes the catalog unmaintainable. Balance **roles for functions** with **ABAC or resource scopes** for dynamic conditions, when actually supported by applications.

## 5. Role Hierarchy and Inherited Permissions

Some RBAC models support **role hierarchy**: a higher role in a hierarchy inherits permissions from lower roles.

```text
          order-viewer
           /       \\
order-creator     order-approver
```

In this illustrative diagram, both `order-creator` and `order-approver` inherit read permissions from `order-viewer`; they **do not inherently inherit each other's permissions**. Inheritance direction conventions must be explicitly defined in each specific system.

| Relationship | Expected Effect | Risk to Check |
| --- | --- | --- |
| Creator inherits Viewer | Can read orders before editing | Data scope is not broadened |
| Approver inherits Viewer | Can read before approving | Does not receive creation or deletion rights |
| Admin inherits multiple roles | Reduces duplicate permissions | Can cause broad privileges or SoD conflicts |
| Nested groups in IdP | Can grant indirect memberships | Does not necessarily share RBAC hierarchy semantics |

**Nested groups and RBAC role hierarchies are not always synonymous.** Nested groups are a directory mechanism; inherited permissions in an app depend on how the app reads and maps those groups.

When reconciling entitlements, account for rights from hierarchies, nested groups, and direct grants—not just roles visible immediately in the UI.

## 6. Static Separation of Duties and Dynamic Separation of Duties

**Separation of Duties (SoD)** prevents one subject from executing a risky sequence of tasks alone, such as creating and approving an expense.

| Constraint | Control | Example |
| --- | --- | --- |
| **Static SoD (SSD)** | Restricts **simultaneous assignment** of conflicting roles | Cannot assign both `payment-maker` and `payment-checker` |
| **Dynamic SoD (DSD)** | Restricts **simultaneous activation** of roles in the same session/context when supported | User is assigned two roles yet activates only one |
| **Object-level SoD** | Checks operations on a **specific transaction** | Cannot approve a payment created by oneself |

**Static roles do not imply Static SoD.** Roles can be static without any SSD constraints. Fixed role assignment also **does not guarantee** a user has no usage conflicts.

SSD pseudocode:

```text
assignRole(user, candidateRole):
    proposedRoles = activeAssignedRoles(user) UNION {candidateRole}
    if violatesStaticSoD(proposedRoles):
        DENY assignment
    else:
        requireApprovalsAndAssign(candidateRole)
```

If role hierarchies or nested groups can convey conflicting rights, SSD must evaluate **inherited permissions**, not just compare two direct role names.

### Why Is DSD Insufficient Against Cross-Session Self-Approval?

Someone could create a transaction while activating Maker, log out, and later activate Checker in another session to approve that exact transaction. Session-scoped DSD cannot prevent this if the app does not check `createdBy`. Therefore, **business-data-based SoD** still requires a PEP at the API.

## 7. Combining Static RBAC with ABAC

**RBAC** answers "what kind of job does this person perform?" reasonably well. **ABAC** adds conditions that vary by subject, resource, and environment.

| Question | Static RBAC | ABAC / Additional Conditions |
| --- | --- | --- |
| Who may use the view-customers feature? | `sales-agent` grants `customer.read` | Only within assigned regions |
| Who may approve transactions? | `payment-approver` grants `payment.approve` | Threshold, creator, organization |
| Allowed to access production APIs? | `prod-operator` | JIT session, device, strong MFA |
| Do terminated workers still have access? | Old role might still be stored | Leaver status, account state, and timestamp |
| Which tenant does the permission apply to? | Business role | `resource.tenantId == subject.tenantId` |

Example API check logic:

```text
PERMIT customer.read when all conditions hold:
    subject.accountEnabled == true
    AND subject.employmentStatus == ACTIVE
    AND subject.hasRole("sales-agent")
    AND resource.type == "customer"
    AND resource.region IN subject.allowedRegions
    AND resource.tenantId == subject.tenantId
    AND no applicable deny/SoD applies

DENY if any necessary basis is missing.
```

This is **pseudocode**. If the client can supply its own `allowedRegions` or `tenantId` without API verification, the policy can still be bypassed. Decision data must come from **trusted sources** and bind to the real resource object.

**Checking roles only in the UI is insufficient.** Users can call endpoints directly or alter resource IDs in URLs. The PEP/API must verify action, resource, and scope to prevent object-level authorization flaws (BOLA/IDOR).

## 8. How Static Roles Flow Through IdP, SSO, and SCIM

Business roles in IAM do not necessarily match application roles in SaaS. Maintain **mappings with owners and versions**:

| Business Role | Target | Synced Entitlement/Role | Additional Condition |
| --- | --- | --- | --- |
| `employee-basic` | Portal | `portal-user` | Active HR relationship |
| `sales-agent` | CRM | `crm-sales-read` | Region limit |
| `order-approver` | OrderHub | `order-approval` | SoD and threshold |
| `audit-reader` | Reporting | `report-readonly` | Report scope |

```mermaid
flowchart TD
    HR[HRIS or authoritative workforce source] --> IAM[IAM / role management]
    CATALOG[Role catalog + approvals + SoD] --> IAM
    IAM --> DECIDE[Compute expected roles and entitlements]
    DECIDE --> IDP[IdP / Directory Groups]
    DECIDE --> CONN[SCIM / API / connectors]
    IDP --> SSO[SSO / authentication]
    CONN --> APP[Target application]
    SSO --> APP
    APP --> PEP[API / PEP enforcing RBAC-ABAC]
    IDP --> REC[Reconciliation and audit]
    APP --> REC
    REC --> IAM
```

**IdP/SSO solves authentication**, not business permission accuracy. **SCIM** can sync users, groups, and some attributes/roles depending on target capabilities; not every app supports full application-role provisioning via SCIM.

When an IdP group maps to an app role, verify the mapping **inside the application**. An app may still carry local roles or direct entitlements provisioned outside IAM.

### Role Claims and Tokens Can Go Stale

An OIDC/SAML session may carry claims containing roles/groups from token issuance time. After Mover, an old token may still hold invalid roles. For sensitive APIs, bound lifetimes or verify current permissions, refresh caches/sessions, and handle revocation according to risk.

**An OIDC ID token is not an access token for calling APIs.** Resource servers must validate access tokens with the right audience, issuer, and permissions for the specific resource.

## 9. Joiner: Granting Roles to the Right Person at the Right Time

**Scenario:** HRIS confirms a new employee starts in Sales at 09:00 on December 1. The role catalog defines `employee-basic` and `sales-agent`.

1. **Verify source:** obtain person ID, status, department, and `effectiveAt` from HRIS/trusted source.
2. **Correlate identity:** link HR person ID with a stable `identityId` and accounts. Do not rely solely on name or email.
3. **Compute eligibility:** which roles fit the job and current conditions? Is owner approval needed?
4. **Check SoD:** avoid assigning conflicting roles; sensitive roles may need additional approval.
5. **Provisioning:** grant groups/application roles via IdP, SCIM, or target API.
6. **Exact timing:** accounts may be staged early, yet data-access permissions take effect only when allowed.
7. **Verify:** read back accounts/entitlements at the target and check for neither excess nor missing access.

Do not assign an admin role "just to be safe" when an employee lacks needed permissions. If access is missing, fix the mapping, source data, or approval flow rather than broadening baseline roles for the whole department.

## 10. Mover: Roles Stay Stable While Assignments Change

When An transfers from Sales to Audit, **the static role definitions do not necessarily change**, yet **assignments must change to match the new duties**.

| Component | Before Mover | After Mover | Action |
| --- | --- | --- | --- |
| `employee-basic` | Yes | Yes | Retain |
| `sales-agent` | Yes | No | Remove unjustified role and entitlements |
| `audit-reader` | No | Yes | Grant after satisfying approval |
| `portal.read` required by multiple roles | Yes | Yes | Do not erroneously revoke |
| Directly granted CRM rights | Possible | Must review | Address grant source and exceptions |
| SoD, tenant, thresholds | Per old job | Per new job | Recompute and check |

### Recomputing Desired State Instead of "Removing Everything from the Old Role"

Suppose both `sales-agent` and `audit-reader` require `portal.read`. Removing the old role by deleting every entitlement it ever granted could mistakenly revoke `portal.read`. Instead, compute the **expected entitlement set across all remaining valid roles/exceptions**, then compare against actual permissions.

When moving from payment creation to payment approval, resolve SoD and **verify old rights are revoked before activating new ones** if holding both is forbidden. Temporary handover rights need an owner, scope, and expiration date.

### Privilege Creep

**Privilege creep** happens as users accumulate permissions across multiple Moves. It can come from old groups, direct grants, inherited roles, or expired exceptions. Mover reconciliation must check both **assigned roles and actual access capability**, not merely IAM role lists.

## 11. Leaver: Revoking Assignments, Not Shared Role Definitions

When someone leaves, roles tied to that employment relationship are no longer valid. The workflow should:

1. Receive an authoritative Leaver event, verify identity and `effectiveAt`.
2. Block new logins at IdP/directory per policy, handling emergencies promptly.
3. Terminate **role assignments** that are no longer justified.
4. Remove application roles, groups, and direct permissions at each target via SCIM/API or controlled manual workflows.
5. Address sessions, refresh tokens, access tokens, and other credentials per platform capability.
6. Reconcile target state, handle errors, and record audit evidence.

**Do not delete the `sales-agent` catalog role just because An left**: the role still serves many other employees. What must end is **An's role-assignment relationship** and associated active access.

### Why Is Disabling the IdP Insufficient?

After the IdP locks a user, an application may retain a local session or an API may still accept unexpired self-contained access tokens. SSO logout, SCIM deactivation, and group removal **do not replace one another**. To declare Leaver complete, verify each relevant access path per policy.

## 12. Computing Expected Access and Reconciling Per Target

Reconciliation should distinguish three layers:

- **Desired state:** roles and entitlements the identity **is permitted to hold** from HR, catalog, approvals, timing, SoD.
- **Observed state:** accounts, groups, and application roles **recorded at the target**.
- **Effective access:** actions the subject **can actually perform**, accounting for tokens/sessions, denies, ABAC, and inherited groups.

**Illustrative** YAML example after a Mover:

```yaml
identityId: iam-user-1042
asOf: "2026-12-01T09:00:00Z"
employmentStatus: ACTIVE
desiredRoles:
  - employee-basic
  - audit-reader
observedRoles:
  - employee-basic
  - audit-reader
  - sales-agent
findings:
  - type: EXCESS_ROLE
    roleId: sales-agent
    target: crm
    grantSource: stale-group
```

An received the new role, yet the old role persists at the target. This discrepancy must be verified and resolved. Do not consider Mover complete merely because the new role was granted.

### Reconciliation Pseudocode

```text
reconcileStaticRoles(identityId, asOf):
    identity = loadTrustedIdentity(identityId, asOf)
    assignments = loadApprovedRoleAssignments(identityId, asOf)

    validRoles = filterByEligibilityAndEffectiveTime(
        assignments, identity, roleCatalog
    )
    enforceSoDConstraints(validRoles)

    desired = expandRoleHierarchyAndMapEntitlements(validRoles)
    desired = applyValidExceptionsAndPolicyRestrictions(desired)

    for each target in relevantSystems(identityId):
        observed = readAllTargetEntitlements(target, identityId)
        if observed.isIncompleteOrStale:
            recordUnknownAndEscalate(target)
            continue

        excess = observed.entitlements - desired[target]
        missing = desired[target] - observed.entitlements
        assessGrantOwnershipAndRisk(excess, missing)
        applyApprovedChangesSafely(target, excess, missing)
        verifyTargetStateAfterChange(target)

    auditAndTrackRemainingFindings()
```

This is **conceptual pseudocode**, not a full production algorithm. Implementations must handle pagination, multi-source access, role hierarchies, retries/idempotency, SoD, sessions/tokens, timestamps, and differently scoped resource permissions. Set difference is accurate only once permissions are normalized to identical semantics.

### Late-Arriving Events

If an old Mover arrives after an executed Leaver, the system must not re-grant roles and reopen the account. Check the **latest version/snapshot from authoritative sources**, not just event arrival order. Operations must be **idempotent**: reruns must not duplicate assignments or undo revocations.

## 13. Static Roles for Service Accounts and JIT Privileges

RBAC also applies to **workload identities, service principals, and service accounts**. Example:

| Machine Identity | Appropriate Role | Control |
| --- | --- | --- |
| `report-sync-prod` | `report-writer` | Write only to approved API and environment |
| `backup-job` | `backup-executor` | Only assigned storage repositories |
| `deployment-worker` | `deploy-stage` | No default production access |
| Emergency admin account | Dedicated privileged role | Protected credentials, monitoring, and approval |

Each technical identity needs an **owner, purpose, environment, scope, credentials, and review date**. When the owning employee leaves, transfer ownership and assess secrets they knew; do not delete critical running workloads.

**Roles can be static while access is not permanent.** A `prod-deployer` role may be predefined, then assigned/activated only via **Privileged Access Management (PAM)** or **Just-in-Time (JIT)** per task, approval, and duration. Upon expiry, privileged entitlements or sessions must be revoked and verified.

## 14. Common Static RBAC Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating static roles as never removed | Residual access after Mover/Leaver | Time-bound assignments reflecting JML |
| Packing all department permissions into one role | Over-provisioning | Split by duty; approve privileges separately |
| Wrong role hierarchy direction | Both create and approve transactions | Test hierarchy and SoD |
| Checking only role, ignoring resource | Wrong tenant/record access | ABAC/PEP at API |
| Assuming IdP group removal is enough | Direct app roles remain | Reconcile per system |
| Removing all permissions of old role | Accidentally strips access needed by remaining role | Compute desired from all roles |
| Missing SSD/DSD | Users hold conflicting roles | Controls at assignment, activation, object level |
| Non-expiring exceptions | Temporary access becomes permanent | Owner, approval, `validUntil` |
| Long-lived cached claims/tokens | Old roles stay valid | TTL/invalidation, current permission checks |
| Missing role owners | Stale catalog | Versioning, owners, periodic reviews |
| Creating roles per person/small branch | Role explosion | Duty-based roles + ABAC for scope |
| Trusting connector success as applied access | Drift goes undetected | Readback and effective-access verification |

### Role Drift vs. Policy Drift

**Role drift** is when actual role assignments or entitlements no longer match approved state. **Policy drift** is when app/API policy permits actions differing from design. A user holding exactly `order-viewer` while the API accepts `order.delete` is an authorization bug even with zero group drift.

Therefore, test **actual operations on resources**, not merely lists of role names.

## 15. Auditing, Access Reviews, and Operational Metrics

Static roles aid **access certification**: owners can review both who holds a role and which permissions that role confers.

A minimal role-change trail should capture stable identity ID, target account ID, role ID, mapping version, HR or approval basis, effective/expiration timestamps, SoD result, connector status, operator, and target verification outcome.

**Do not log passwords, access tokens, refresh tokens, client secrets, or unnecessary HR data.** Restrict audit viewing and retain per policy.

| Metric | Purpose |
| --- | --- |
| Roles lacking owner/approval | Detect unjustified assignments |
| Excess entitlements post-Mover | Measure privilege creep |
| Leaver active roles or accounts | Measure residual access |
| SSD/DSD/SoD conflicts | Control fraud and privilege |
| Direct grants outside catalog | Find unmanaged grants |
| Roles overdue for review | Detect stale designs |
| Rarely used roles or sudden role growth | Control role explosion |
| Provision/revoke SLA attainment | Measure JML execution efficiency |
| Desired/observed/effective discrepancies | Evaluate reconciliation quality |

Do not measure only **role count**: too few roles can over-grant, while too many impose governance overhead. Combine **least privilege, SoD, coverage, and real revocation latency**.

## 16. Synthesis Scenario: An Employee Across Three Stages

Suppose An uses the IdP, OrderHub, and Reporting. Roles are managed in IAM and partially mapped via SCIM/APIs.

| Stage | Event | Expected Roles | Outcome |
| --- | --- | --- | --- |
| Pre-Joiner | HR record created, before Start date | No active business permissions | No early data access |
| Joiner | An joins Sales | `employee-basic`, `sales-agent` | Read/create orders in assigned region, no admin |
| Mover | An moves to Audit | `employee-basic`, `audit-reader` | Sales rights removed; justified access kept |
| Temp need | Read sensitive report for 7 days | Approved time-bound exception or role | Revoked on expiry |
| Leaver | Contract terminates | No contract-based roles left | Block IdP, targets, rights, and sessions |
| Rehire | Returns in another role | Recomputed from current policy | No auto-restore of old roles |

**Error 1:** An moved, yet tokens still hold `sales-agent` so the API lets them create orders. Block old access via proper authorization and session controls.

**Error 2:** `portal.read` is required by two roles, yet the connector deletes it when removing the Sales role. Compute final entitlement sets rather than revoking per role in isolation.

**Error 3:** An admin assigns `order-creator` and `order-approver` to one person "for convenience." If SSD forbids it, IAM must block the assignment. Even if policy allows both across sessions, verify no cross-session self-approval occurs.

**Error 4:** Leaver had their IdP group removed yet retained direct app permissions. Deprovision and reconcile at the target, including unexpired sessions and tokens.

## 17. Implementation Checklist

1. Are roles defined by **stable duties**, rather than per individual?
2. Does every role have a stable ID, owner, permission mapping, version, and review schedule?
3. Have you separated **definition, eligibility, assignment, activation, and authorization decision**?
4. Do role hierarchies have clear inheritance direction and tests?
5. Are SSD, DSD, and transaction-level SoD present where required?
6. Do static roles obey **least privilege**, scope limits, and time-bound exceptions?
7. Do APIs check tenant, resource, and ABAC alongside roles?
8. Do HR, IAM, IdP, and apps correlate using **stable identity IDs**?
9. Does Joiner receive access at the exact `effectiveAt` and get verified at the target?
10. Does Mover remove old roles, retain justified ones, and handle caches/tokens?
11. Does Leaver disable accounts, revoke entitlements, and handle sessions/tokens?
12. Do service accounts have owners, scopes, and credential rotation workflows?
13. Are audits, tests, and reconciliation in place to catch role drift, SoD, and role explosion?

## 18. Self-Check Questions

**Question 1.** Must static roles always be manually assigned and remain with a user forever?

**Answer:** No. Roles are generally **predefined**, whereas assignments can be automated and must change with JML. Permission sets can also be updated through change governance.

**Question 2.** Does holding `order-approver` mean someone can approve any order?

**Answer:** No. Tenant, threshold, creator, order status, and SoD/ABAC must be verified in the API.

**Question 3.** How does SSD differ from DSD?

**Answer:** SSD restricts **simultaneous assignment** of conflicting roles; DSD restricts **simultaneous activation** per session/context. Preventing cross-session self-approval requires checking transaction data.

**Question 4.** An entitlement comes from two static roles. When removing one role, should that entitlement be removed immediately?

**Answer:** Not if the remaining role or a valid exception still requires it. Recompute the expected permission set from all valid bases.

**Question 5.** Why, after Mover, might an application still allow old operations even though the IdP removed the group?

**Answer:** The app may hold directly assigned roles, session/cache entries, or access tokens containing old claims. Verify effective permissions at the application.

**Question 6.** A service account owner leaves. Should all roles and the technical account for that app be deleted immediately?

**Answer:** Not by default. Block personal access, transfer ownership, assess dependencies, rotate credentials, and revoke workload access according to risk and operational plans.

## Conclusion

**Static roles** organize predefined permission sets in RBAC, enabling consistent, approvable, and auditable access provisioning. **Stable role definitions do not mean permanent assignments**: Joiner needs exact initial grants, Mover must remove unjustified roles, and Leaver must block relevant access paths. **Role hierarchy**, **SSD/DSD**, **ABAC** conditions, **PEP/API** enforcement, and **IdP/SSO/SCIM** integration protect systems against over-provisioning and scope violations. Reconciling **desired–observed–effective access**, managing service identities, and auditing are essential complements to keep static RBAC accurate throughout the identity lifecycle.
