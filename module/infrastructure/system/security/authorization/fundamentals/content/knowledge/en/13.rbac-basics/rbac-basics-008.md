# Role Conflict in RBAC: When Multiple Roles Create Conflicting Permissions and Responsibilities

**Role-Based Access Control (RBAC)** grants permissions through roles: users with the `viewer` role can read documents, and users with the `editor` role can edit documents. Yet when one person simultaneously holds multiple roles, or when a role inherits permissions from other roles, the system must know **when that combination is allowed** and **when it violates control rules**.

**Role conflict** typically refers to situations where roles assigned or activated together violate business controls, especially **separation of duties (SoD)**. For example: the person who creates a payment request must not self-approve that request. Furthermore, when roles contribute permissions that clash with ABAC policies or tenant boundaries, the system must resolve **conflicts in authorization decisions**.

This lesson belongs to the **RBAC Fundamentals** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. We examine roles within the **subject – action – resource – context** model, combine object-level and tenant permissions, cover server-side enforcement, policy governance, auditing, and testing access vulnerabilities. Authenticating a user successfully **does not mean** they are permitted to perform every action a role might suggest.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **valid multi-role assignments** from **role conflicts under SoD constraints** and **Allow/Deny conflicts across policies**.
2. Explain the `user → role → permission` relationship, permissions inherited through role hierarchies, and roles activated in a session.
3. Design **Static Separation of Duties (SSD/SSoD)** and **Dynamic Separation of Duties (DSD/DSoD)**, and state the limits of each.
4. Check role constraints against the **right tenant, action, and business object**, including roles derived from groups or inheritance.
5. Write server-side logic preventing self-approval, missing permissions, cross-tenant access, and conflicting role configurations.
6. Build a testing matrix, write audit logs, and review role/role-hierarchy changes safely.

## 2. Basic RBAC: Holding Multiple Roles Is Not Necessarily a Conflict

In RBAC, a **role** is a defined set of business permissions. A user may be **assigned** multiple roles; a session may **activate** a subset of the roles the user is entitled to use. Key terms:

| Component | Example | Responsibility |
|---|---|---|
| Subject | User `u-17` | Authenticated identity |
| Role assignment | `u-17` is `editor` and `viewer` in tenant A | Indicates roles assigned to the subject in a scope |
| Permission | `report:read`, `report:update` | Business action a role is allowed to perform |
| Active roles | Activate only `viewer` in a working session | Determines the role set participating in decisions for that session |
| Resource | Report `R42` in tenant A | Actual object to protect |
| Context | Active tenant, session, MFA, timestamp | Conditions evaluated alongside roles |

For example, someone holding both `viewer` and `editor`, where `editor` allows reading and modifying reports, **does not inherently create a conflict**. If two roles carry compatible allow permissions, effective permissions can be the union of granted rights after applying constraints and protective policies.

Conversely, suppose a payment management application has two roles:

- `requester`: creates and submits payout requests.
- `approver`: approves payout requests.

If one person both creates and approves their own request, independent oversight becomes meaningless. **The conflict here lies in the business workflow**, even though both roles grant only valid permissions and core RBAC contains no explicit `Deny` rule.

### Three Distinct Issues Often Labeled "Role Conflict"

| Type | Example | Primary Mitigation |
|---|---|---|
| **Conflict at role assignment** | Organization forbids one account from holding both `requester` and `approver` | SSD: reject the conflicting role assignment |
| **Conflict at role activation** | Both roles may be assigned, but cannot be used simultaneously in one session | DSD: validate the active role set |
| **Conflict by action/object** | Someone who created an invoice switches to `approver` and tries to approve that invoice | Business rule checking `createdBy`, object, and history regardless of when roles were activated |

Beyond these three lies **policy conflict**: RBAC allows `report:update` while ABAC denies because the report is locked. This requires a policy combining algorithm (such as deny-overrides) and cannot be solved simply by removing one role.

## 3. Static Separation of Duties: Blocking Conflicts at Assignment Time

**Static Separation of Duties (SSD)** constrains **the roles assigned to a subject**, typically within an administrative domain such as a tenant or organization. If policy defines `requester` and `approver` as statically conflicting, the system must reject assigning the second role while the user holds the first.

Example:

| Subject | Tenant | Current Role | Requested Role | Under SSD |
|---|---|---|---|---|
| An | A | `requester` | `approver` | **Deny** |
| Bình | A | `auditor` | `approver` | May be accepted if no other constraint applies |
| An | B | `requester` | `approver` | **Deny** in tenant B |
| An | A | `requester` | `requester` | Introduces no new conflict |

In this example, each tenant enforces SSD independently. Some systems may require **organization-wide** SoD for certain duties; in that case, checking only per tenant is insufficient. **Constraint scope is a mandatory design decision that must be documented.**

### Checking Inherited Roles Too

Suppose `finance_manager` inherits both `requester` and `approver`:

```mermaid
flowchart TD
    M[finance_manager] --> R[requester]
    M --> A[approver]
    R --> C[request:create]
    A --> P[request:approve]
```

Even though the role assignment table lists only `finance_manager`, **effective roles** already contain both conflicting roles. A check looking solely at directly assigned roles misses the violation. Before granting a role, compute the **transitive closure** of inheritance and inspect all effective roles.

If SSD policy forbids holding `requester` and `approver` together, a `finance_manager` designed as above cannot actually be granted in that scope. Fix this by revising the role hierarchy, splitting roles, or using DSD and per-transaction controls if appropriate for the business; never silently exempt a role from SSD just because its name contains "manager."

### Enforcing Inside Role Management Operations

An API like `POST /tenants/A/users/u17/roles` must check that **the administrator has permission to assign roles**, **the recipient has membership in the right tenant**, and **the resulting role set does not violate SSD**. Checks and writes must remain consistent; if two concurrent requests assign `requester` and `approver`, both must not slip past by reading the initial state simultaneously.

Viable mechanisms include locked transactions, optimistic concurrency versioning, or data-source constraint enforcement, depending on how roles are stored. Frontend SSD checks help UX only and are never an enforcement boundary.

## 4. Dynamic Separation of Duties: Blocking Combinations at Use Time

**Dynamic Separation of Duties (DSD)** lets a subject be assigned potentially conflicting roles while **restricting which roles are active together in a session or working context**. For example, a specialist works as `requester` in the morning and as `approver` on independent items in the afternoon, yet cannot use both roles simultaneously in one session when policy forbids it.

| Assigned Roles | Active Roles in Session | Under DSD Banning Simultaneous requester + approver |
|---|---|---|
| `requester`, `approver` | Only `requester` | Valid |
| `requester`, `approver` | Only `approver` | Valid |
| `requester`, `approver` | Both | **Deny activation** |
| Only `requester` | `approver` | Deny because role is not assigned/authorized |

**DSD alone does not guarantee someone cannot self-approve a record they created.** A user can create a request in session one and activate `approver` in session two. A per-transaction **maker-checker** rule must also verify `request.createdById !== currentSubject.id`, and may need to check edit history or related parties depending on the workflow.

Thus, three points require protection:

1. **Role assignment:** SSD checks the granted role set.
2. **Role activation:** DSD checks the active role set.
3. **Action execution:** PDP evaluates roles, object, and business facts at request time.

A system may choose SSD or DSD based on business needs; both need not be enabled simultaneously. When both are enabled, **every applicable constraint must be satisfied**.

## 5. Role Hierarchy, Inherited Privileges, and Tenant Boundaries

Role hierarchy enables privilege reuse: `editor` may inherit `viewer`, and `team_lead` may inherit `editor`. However, inherited privileges also make **indirect conflicts** and misconfigurations harder to spot.

Key principles:

- **Define inheritance direction:** `editor → viewer` means editor has viewer's permissions. Never invert it so viewer receives editor's permissions.
- **Account for transitive relations:** `manager → editor → viewer` gives manager read permission even without direct viewer assignment.
- **Prevent invalid cycles:** `A → B → A` can loop traversal algorithms lacking a visited set; configurations should be validated before release.
- **Respect scope:** an `editor` role in tenant A does not become `editor` in tenant B because the names match.
- **Check SoD over effective roles:** senior roles inheriting conflicting roles must be caught before granting or activating.
- **Review hierarchy changes:** adding one inheritance edge can abruptly put many active accounts into conflicting role sets.

### Tenant-Scoped Roles: Roles Do Not Exist Independently of Context

Instead of storing "Alice is editor" globally, model with scope:

```text
subject = alice
role = editor
tenant = alpha

subject = alice
role = viewer
tenant = beta
```

When Alice calls `PATCH /tenants/beta/reports/R42`, the PDP must verify the active tenant, membership, and `R42`'s tenant, then load only valid roles in **beta**. Editor rights in **alpha** must not be used. If the system includes cross-tenant platform roles, they require dedicated policies specifying exact permitted resources and actions—never inferred from a name like `admin`.

## 6. Resolving Role Conflicts in an API Flow

Suppose Lan holds `requester` and `approver` in tenant A under a DSD policy. Lan calls:

```http
POST /api/requests/REQ-72/approve
Authorization: Bearer <verified-token>
```

The server should execute:

1. **Authenticate session:** obtain subject ID and active tenant from the verified session/token; never trust arbitrary client-supplied `X-Role` or `tenantId`.
2. **Map action:** the route implies `request:approve`; never let the client downgrade it to `request:read`.
3. **Resolve resource:** load request `REQ-72`, `tenantId`, `createdById`, status, and version from database/PIP.
4. **Load assigned roles:** query active tenant-scoped memberships and assignments from an authoritative source.
5. **Check active roles:** allow activating only entitled roles (including inheritance if policy allows); block combinations violating DSD.
6. **Apply object-level SoD:** if `REQ-72.createdById === currentSubject.id`, deny even if the approver role is validly active.
7. **Evaluate remaining permissions and conditions:** role must carry `request:approve`, request must be `submitted`, subject must be active, and no other Deny rule applies.
8. **Enforce server-side:** PEP permits only after a valid PDP decision; perform conditional write matching tenant, status, and version, and record audit.

```mermaid
flowchart TD
    A[API approve request] --> B[Authenticate subject and active tenant]
    B --> C[Resolve request and load trusted roles]
    C --> D{Valid tenant and session?}
    D -- No --> X[Deny, no write]
    D -- Yes --> E{Active roles valid under DSD?}
    E -- No --> X
    E -- Yes --> F{Has approve permission?}
    F -- No --> X
    F -- Yes --> G{createdBy != subject and status == submitted?}
    G -- No --> X
    G -- Yes --> H[Permit, conditional write and audit]
```

**PEP** intercepts the request, **PDP** computes the authorization decision, **PIP** provides roles/memberships, subject details, and resource attributes, and **PAP** manages SoD, hierarchy, and business policy rules. Implementations may co-locate components in one service, yet verification responsibilities must remain clear.

## 7. TypeScript Example: Checking SSD, DSD, and Maker-Checker

The example below is an educational model where policy forbids simultaneously activating `requester` and `approver`. Role assignments and sessions must come from trusted server sources. Some organizations also enable SSD to forbid **assigning** both roles; the SSD check is shown separately so it is not confused with DSD.

```ts
type Role = "requester" | "approver" | "auditor" | "finance_manager";

// Senior role inherits permissions of junior roles.
const inherited: Record<Role, readonly Role[]> = {
  requester: [],
  approver: [],
  auditor: [],
  finance_manager: ["requester", "approver"],
};

function effectiveRoles(input: readonly Role[]): Set<Role> {
  const result = new Set<Role>();
  function visit(role: Role): void {
    if (result.has(role)) return; // prevents looping if graph has cycles
    result.add(role);
    for (const parent of inherited[role]) visit(parent);
  }
  for (const role of input) visit(role);
  return result;
}

function violatesSoD(roles: ReadonlySet<Role>): boolean {
  return roles.has("requester") && roles.has("approver");
}

// Used at role management API if tenant enforces SSD.
function canAssignRole(
  currentAssignments: readonly Role[],
  requestedRole: Role
): boolean {
  return !violatesSoD(effectiveRoles([...currentAssignments, requestedRole]));
}

// Used at role activation step if tenant enforces DSD.
function canActivateRoles(
  assigned: readonly Role[],
  requestedActive: readonly Role[]
): boolean {
  const entitled = effectiveRoles(assigned);
  // Cannot activate a role not granted by assignment/hierarchy.
  if (!requestedActive.every(role => entitled.has(role))) return false;
  return !violatesSoD(effectiveRoles(requestedActive));
}

type UserContext = {
  subjectId: string;         // authenticated identity
  activeTenantId: string;    // verified session tenant
  accountActive: boolean;
  sessionValid: boolean;
  tenantMemberships: string[];
  assignedRolesByTenant: Record<string, Role[]>;
  activeRoles: Role[];       // server-verified selection in session
};

type PaymentRequest = {
  id: string;
  tenantId: string;
  createdById: string;
  status: "draft" | "submitted" | "approved";
  version: number;
};

type Decision = {
  effect: "Permit" | "Deny";
  reason: string;
};

function authorizeApproval(
  user: UserContext,
  resource: PaymentRequest
): Decision {
  const deny = (reason: string): Decision => ({ effect: "Deny", reason });

  if (!user.accountActive || !user.sessionValid)
    return deny("invalid_identity_or_session");

  const tenant = user.activeTenantId;
  if (!user.tenantMemberships.includes(tenant) || resource.tenantId !== tenant)
    return deny("tenant_boundary");

  const assigned = user.assignedRolesByTenant[tenant];
  if (!Array.isArray(assigned))
    return deny("role_attributes_unavailable"); // fail closed

  if (!canActivateRoles(assigned, user.activeRoles))
    return deny("invalid_active_role_combination");

  if (!effectiveRoles(user.activeRoles).has("approver"))
    return deny("missing_approver_permission");

  // Maker-checker: creator cannot self-approve, even across sessions.
  if (resource.createdById === user.subjectId)
    return deny("self_approval_prohibited");

  if (resource.status !== "submitted")
    return deny("invalid_resource_state");

  return { effect: "Permit", reason: "approval_allowed" };
}
```

### Analyzing Code Outcomes

| Input | Result | Reason |
|---|---|---|
| Holds `requester`, tries adding `approver` in SSD tenant | `canAssignRole = false` | Pair forbidden at assignment |
| Given `finance_manager` with SSD enabled | `canAssignRole(..., finance_manager) = false` | Senior role inherits both conflicting roles |
| Assigned both under DSD; activates only `approver` | `canActivateRoles = true` | Conflicting roles not active together |
| Assigned both; activates both `requester` and `approver` | `canActivateRoles = false` | Violates DSD |
| Validly activates `approver` yet tries to approve own request | `Deny` | Object-level SoD, which DSD cannot replace |
| Tenant A approver approves tenant B request | `Deny` | Tenant boundary |
| Approver != creator, `submitted` request, right tenant | `Permit` | Meets illustrative conditions |

In the code, `finance_manager` is intentionally an **example of a conflicting hierarchy configuration**. If a manager role should perform both duties at separate times, review SSD/DSD constraints and approval flows rather than making the role name an automatic exemption.

Implementation note: TypeScript checks types only at compile time. Role data from tokens, databases, or internal APIs requires **runtime validation** so an unexpected role string does not break `inherited[role]` or policies; evaluation failures must deny. The logic assumes `UserContext` is constructed server-side from trusted sources; never accept `activeRoles` or `assignedRolesByTenant` unverified from a client JSON body.

## 8. API Integration and Consistent Updates

SoD enforcement must happen at **two distinct points**: when changing roles and when executing business actions.

### 8.1. Role Assignment API

```ts
// Pseudocode; helpers depend on specific database and identity mechanisms.
async function assignRole(req: HttpRequest) {
  const admin = await requireVerifiedAdministrator(req);
  const tenant = await requireManagedTenant(admin, req.params.tenantId);
  const targetUser = await loadVerifiedTenantMember(req.params.userId, tenant.id);
  const requestedRole = parseKnownRole(req.body.role); // validate allowlist

  // Transaction/conditional update prevents two concurrent requests bypassing SSD.
  return withRoleAssignmentTransaction(async tx => {
    const assigned = await tx.lockAndReadAssignedRoles(targetUser.id, tenant.id);
    if (!canAssignRole(assigned, requestedRole))
      return conflictResponse("role_conflict");
    await tx.addRole(targetUser.id, tenant.id, requestedRole);
    await tx.auditRoleAssignment(admin.id, targetUser.id, tenant.id, requestedRole);
    return okResponse();
  });
}
```

This operation illustrates only a tenant enforcing **SSD**. If a tenant intentionally uses **DSD instead of SSD**, assigning both may be permitted while role activation remains controlled at work time. When roles are assigned via groups or when the role hierarchy changes, re-apply the corresponding constraints; checking only manual single-role assignments is insufficient.

### 8.2. Request Approval API

```ts
// Pseudocode; not a complete standalone application.
async function approvePayment(req: HttpRequest) {
  const user = await loadTrustedUserContext(req);
  const payment = await loadPaymentRequest(req.params.requestId);
  if (!payment) return notFoundResponse();

  const decision = authorizeApproval(user, payment);
  await auditAuthorization({
    subjectId: user.subjectId, resourceId: payment.id,
    tenantId: payment.tenantId, action: "request:approve", decision,
  });
  if (decision.effect !== "Permit") return forbiddenResponse();

  // Preserve tenant, state, and version at write time.
  const updated = await approveIfStillSubmitted({
    requestId: payment.id, tenantId: user.activeTenantId,
    expectedVersion: payment.version, approverId: user.subjectId,
  });
  return updated ? okResponse() : conflictResponse("request_changed");
}
```

At the data layer, a conditional write curbs **TOCTOU** when the request's state or creator changes before commit. Example:

```sql
UPDATE payment_requests
SET status = 'approved', approved_by = :verifiedApproverId,
    version = version + 1
WHERE id = :requestId
  AND tenant_id = :verifiedTenantId
  AND created_by_id <> :verifiedApproverId
  AND status = 'submitted'
  AND version = :expectedVersion;
```

Treat the operation as successful only if exactly one row was updated. When roles/memberships are managed by another service, a transaction on `payment_requests` does not automatically guarantee entitlement freshness; the system needs synchronization or re-checks matching revocation SLAs. Maker-checker rules should be enforced at the data write layer too, not solely in the UI.

## 9. Role Conflicts and Allow/Deny Decision Conflicts

**Core RBAC** models access using roles and permissions and does not necessarily include "deny roles" or `Deny`-precedence algorithms. When an application adds ABAC, ACLs, tenant boundaries, or contextual freshness policies, a request may satisfy a role yet still be blocked by another rule.

Examples:

| RBAC Result | Supplemental Condition | Enforcement Outcome |
|---|---|---|
| Role `editor` gives `report:update` | Report is `locked` | **Deny** |
| Role `approver` gives `request:approve` | `createdById === subjectId` | **Deny** |
| Role `tenant_admin` in A | Resource belongs to tenant B | **Deny** |
| Role `viewer` gives `report:read` | `restricted` classification, insufficient clearance | **Deny** |
| No role grants permission | No other allow rule | **Default deny** |
| RBAC grants permission yet PIP cannot verify tenant/resource | `Indeterminate`, insufficient facts | **Fail closed** |

Under **deny-overrides**, an explicit `Deny` beats an `Allow` from RBAC; however, exact algorithm names and `Indeterminate` handling must match the policy engine in use. If business needs emergency exceptions (break-glass), create a dedicated exception policy with strict scope and auditing. Never treat a `superadmin` role as an automatic bypass for every tenant boundary or SoD rule.

Do not try to resolve every conflict via "whichever role is stronger wins." **Role hierarchy** models permission inheritance; **SSD/DSD** constrains role combinations; **policy combining** resolves decisions across multiple policies. They are distinct mechanisms.

## 10. Common Implementation Mistakes

### 10.1. Checking Only a "Representative" Role

```ts
// Wrong when the system supports multiple roles:
const currentRole = user.roles[0];
if (currentRole === "approver") return allow();
```

Array order is not priority. Evaluate the full valid role set, hierarchy, SoD constraints, and object attributes. Short-circuiting on one `Allow` can bypass an ABAC `Deny` or maker-checker rule.

### 10.2. Checking SSD Only on Direct Roles

`finance_manager` is assigned without the literal string `requester` in the assignment table, yet it **inherits** `requester` and `approver`. Checking only stored role names misses the conflict. Compute effective roles and re-check after every hierarchy edit.

### 10.3. Trusting Self-Declared Client Roles

A header `X-Role: approver` or body `{"activeRoles":["approver"]}` is not proof of privilege. Sessions/tokens must be verified, role assignments must come from trusted sources, and selected roles must be eligible for activation. Signed JWTs can still hold stale roles after revocation; entitlement freshness must be designed and tested.

### 10.4. Relying Solely on DSD While Ignoring Transaction History

One person can switch sessions to use `requester` and `approver` sequentially. Without checking each record's `createdById`, they can still self-approve. Complex workflows may also need to check the last editor, beneficiary, or related groups.

### 10.5. Mixing Roles Across Tenants

A user holding `approver` in tenant A and `requester` in tenant B may be valid under *per-tenant* constraints. Merging roles from both tenants into one global array creates both **false conflicts** and the risk of wrongly applying tenant A permissions to tenant B resources.

### 10.6. Lacking Concurrency Control and Cache Management

Two simultaneous role grants can bypass SSD if implemented as read-then-write without locking/versioning. When a role is revoked, stale cached `Permit`s can extend privileges past the committed window. Design transactions/locks, cache keys scoped by subject–tenant–action–resource, and proper invalidation.

## 11. Role Conflict Testing Matrix

Suppose organization A uses SSD to ban assigning `requester` and `approver` together, while organization B uses DSD and maker-checker for flexible delegation. A test suite should cover:

| ID | Scenario | Expected Result |
|---|---|---|
| C01 | Tenant A: user holds `requester`, admin assigns `approver` | Reject role assignment |
| C02 | Tenant A: user receives `finance_manager` inheriting both roles | Reject due to SSD on effective roles |
| C03 | Tenant B: user assigned both, activates only `requester` | Allowed if role is authorized |
| C04 | Tenant B: user simultaneously activates `requester` and `approver` | Reject activation under DSD |
| C05 | Tenant B: user activates only `approver` yet tries to approve own request | **Deny** via maker-checker |
| C06 | Tenant B: approver != creator, right tenant, submitted request | `Permit` if remaining checks pass |
| C07 | User is approver in A and tries to approve tenant B request | `Deny` due to tenant mismatch |
| C08 | Role unassigned, yet client sends `activeRoles=approver` | Reject |
| C09 | PIP role/membership fails, missing required attributes | No `Permit`; fail closed |
| C10 | RBAC permits approve, request is `draft` or `approved` | Reject due to state |
| C11 | Two admins concurrently assign two conflicting roles in A | Post-commit state never violates SSD |
| C12 | Hierarchy updated so existing role inherits conflicting role | Policy/config validation catches it before deployment |
| C13 | Revoke role then use old token/cache | Revocation takes effect within SLA |
| C14 | Request state/creator changes between check and update | Conditional write prevents unauthorized approval |

Example unit tests using the illustrative code in Section 7:

```ts
const user: UserContext = {
  subjectId: "alice", activeTenantId: "B",
  accountActive: true, sessionValid: true,
  tenantMemberships: ["B"],
  assignedRolesByTenant: { B: ["requester", "approver"] },
  activeRoles: ["approver"],
};
const payment: PaymentRequest = {
  id: "REQ-72", tenantId: "B",
  createdById: "bob", status: "submitted", version: 5,
};

expect(canAssignRole(["requester"], "approver")).toBe(false);
expect(canAssignRole([], "finance_manager")).toBe(false);
expect(canActivateRoles(["requester", "approver"], ["approver"])).toBe(true);
expect(canActivateRoles(["requester", "approver"],
  ["requester", "approver"])).toBe(false);
expect(authorizeApproval(user, payment).effect).toBe("Permit");
expect(authorizeApproval(user, { ...payment, createdById: "alice" }).effect)
  .toBe("Deny");
expect(authorizeApproval(user, { ...payment, tenantId: "A" }).effect)
  .toBe("Deny");
expect(authorizeApproval({ ...user, activeRoles: ["requester", "approver"] },
  payment).effect).toBe("Deny");
```

The `expect` assertions assume a framework such as Jest/Vitest. These are **illustrative tests**; integration tests must prove the API loads roles and resources from trusted sources, assigns roles atomically, validates real hierarchies, and writes to the database conditionally. Testing only `authorizeApproval` cannot prove the live endpoint has no bypasses.

## 12. Auditing, Review, and Policy Changes

Because SoD is a business risk control, audits must capture both **role changes** and **role usage**:

- Who requested and who approved role assignments/revocations, timestamps, tenant, and before/after roles.
- Role provenance: direct grant, group, temporary delegation, or hierarchy inheritance.
- Session/active role set during sensitive actions.
- Subject, action, canonical resource ID, tenant, Permit/Deny outcome, and reason code (`ssd_violation`, `dsd_violation`, `self_approval_prohibited`, etc.).
- Role hierarchy configuration version, SoD policy version, and actual execution outcome.

Do not log access tokens, sensitive transaction payloads, or entire user profiles. Use correlation IDs and minimal facts to reconstruct decisions during investigations.

When adding roles or modifying hierarchies, administrators should review **conflicting role pairs**, inheritance edges, tenant scope, impacted accounts, and active privileges. Automated checks can detect conflicts before deployment; prepare remediation plans for accounts left with invalid roles. For temporary exceptions, specify the approver, expiration, exempted action/object, and clear audit trail—never grant unbounded wildcards.

## 13. Scenario Exercise

A payment system has tenants `north` and `south`. In `north`, the organization enforces DSD: users may be assigned `requester` and `approver`, yet cannot activate both simultaneously. User Minh created request `REQ-103` in `north`; later, Minh switches to a session activating only `approver` and tries to approve the request. Meanwhile, the organization's `finance_manager` role is modified to inherit both `requester` and `approver`. In `south`, Minh holds only the `auditor` role.

**Questions:**

1. Under DSD, is Minh's session activating only `approver` valid? Is that sufficient to allow approving `REQ-103`?
2. If `north` switches to SSD banning simultaneous assignment of both roles, how must the system handle assigning `finance_manager`?
3. May Minh use the approver role from `north` to approve a request in `south`? Which attributes must come from the PIP?
4. When two admins assign two conflicting roles nearly simultaneously, what mechanism guarantees SSD holds post-commit?
5. If a role is revoked after the PDP decides yet before the write commits, what controls are needed and how should they be tested?

**Hints:** Minh's session may be valid under DSD, yet self-approval is still denied due to `createdById`. Under SSD, `finance_manager` produces conflicting effective roles and cannot be granted under that policy. Tenant and membership must be verified from trusted sources, and `north` roles never apply to `south`. Role assignments require transactions/concurrency control; approvals require checking state/version and entitlement freshness per system SLA.

## 14. Key Takeaways

**Role conflict in RBAC** arises when **assigning**, **activating**, or **combining roles** violates control rules, especially separation of duties. **SSD** blocks conflicting pairs at assignment time, **DSD** blocks conflicting active role combinations, and **maker-checker** checks the actor and provenance of each individual object. Role hierarchies, multi-tenancy, and permission caches can create indirect conflicts unless properly evaluated. The server must source roles and resources from trusted stores, enforce policies over exact subject, action, resource, and context, and default to deny when a safe permit decision cannot be reached. Testing role combinations, session switches, tenant switches, concurrent updates, and revocations proves SoD controls work in practice.
