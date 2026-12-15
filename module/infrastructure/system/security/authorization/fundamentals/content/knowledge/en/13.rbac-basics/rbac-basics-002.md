# Binding Permissions to Roles: Foundations of Role-Based Access Control (RBAC)

In a document management system, many people need the same operations. Employees view documents, editors modify drafts, and publishers can export approved documents. If administrators had to grant individual permissions to each account, the permission list would quickly become hard to manage, hard to audit, and prone to over-provisioning.

**Role-Based Access Control (RBAC)** solves this by **binding permissions to roles**, then assigning appropriate roles to users. For example, the `editor` role is bound to `document:read` and `document:update`; when Lan is assigned `editor` in tenant `T1`, Lan can be evaluated to perform these two actions **within T1**. However, a role does not automatically let Lan edit every document: the system must still check the owner, document state, and other conditions.

This lesson **Binding Permissions to Roles** belongs to the **RBAC Fundamentals** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. It uses the **subject – action – resource – context** model, distinguishes authentication from authorization, combines RBAC/ABAC, object-level and tenant permissions, server-side enforcement, policy management, auditing, and testing for access vulnerabilities.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **user/subject**, **role**, **permission**, **role assignment**, and **authorization decision**.
2. Explain the **user → role** and **role → permission** relationships, including cases with multiple users, multiple roles, and multiple permissions.
3. Design permission and role sets following **least privilege**, without bundling sensitive operations solely for configuration convenience.
4. Understand why roles and permissions must be bound to **tenant, resource object, state, and context** when evaluating requests.
5. Build SQL data examples, TypeScript server-side enforcement code, role-change workflows, and an RBAC test matrix.

## 2. Four Concepts to Distinguish

| Concept | Question Answered | Example |
| --- | --- | --- |
| **User/subject** | Who is requesting the operation? | Authenticated account `usr_lan` |
| **Role** | What function is the subject performing? | `viewer`, `editor`, `publisher` |
| **Permission** | What kind of operation can be granted? | `document:read`, `document:update`, `document:export` |
| **Role assignment** | Which role is assigned to the user and in what scope? | Lan holds role `editor` in tenant `T1` |

A **permission** is typically modeled as the capability to perform **one action on one resource type**, such as `document:update`. This is the **baseline permission** for evaluating a request; it does not determine whether a specific record may be modified.

A **role** is a collection of permissions tailored to a duty. A role is neither a special account type nor automatically a management rank. For example, `tenant_admin` may be permitted to manage members yet **not** automatically have permission to read every private contract.

A **role assignment** links a user to a role. In multi-tenant products, assignments must be scoped: the same person can be an `editor` in `T1` and a `viewer` in `T2`.

An **authorization decision** answers a concrete question at request time:

```text
Should user usr_lan be allowed to perform document:update
on document DOC-42 in tenant T1 right now?
```

To answer, the system uses role-permissions **together with** resource and context constraints.

### 2.1. Authentication Does Not Replace Authorization

Successful login proves who the user is. Only then can trusted role assignments be retrieved. Example:

```text
Valid login                      -> authentication succeeds
Role editor in T1                -> has permission document:update in T1
DOC-42 belongs to Bình & private -> object check fails
Final decision                   -> DENY
```

Do not use a `role=admin` claim in a request body or a client-set header to decide permissions. Roles must be verified from a trusted token/session **and** an active membership/entitlement source matching the system's revocation requirements.

## 3. Two Core Relationships: User–Role and Role–Permission

Basic RBAC models two mappings:

```text
UA (User Assignment)       : User <-> Role
PA (Permission Assignment) : Role <-> Permission
```

These are typically **many-to-many** relationships:

- One user can receive multiple roles, e.g., `viewer` and `auditor` in the same tenant when policy allows.
- One role can be assigned to multiple users, e.g., all editors on a project.
- One role can contain multiple permissions.
- One permission can belong to multiple roles, e.g., `document:read` belongs to both `viewer` and `editor`.

```mermaid
flowchart LR
    A[Lan] -->|assigned in T1| R1[Role editor]
    B[Bình] -->|assigned in T1| R1
    C[An] -->|assigned in T1| R2[Role viewer]
    R1 --> P1[document:read]
    R1 --> P2[document:update]
    R2 --> P1
    P1 --> E[PDP checks resource and context]
    P2 --> E
    E --> F{ALLOW / DENY}
```

**Key point:** the arrow from a role to a permission expresses **a permission granted through configuration**, not immediate access to every record. The actual decision still rests on policy evaluation.

### 3.1. Example Application Permission Set

| Permission | Meaning | Risks to Note |
| --- | --- | --- |
| `document:read` | Read documents the user is allowed to view | May expose private documents |
| `document:update` | Edit content of permitted documents | Data alteration or destruction |
| `document:export` | Generate/download data exports | Can create copies that are hard to revoke |
| `document:share` | Change who/what scope can view | Broadens audience accessing data |
| `member:invite` | Invite people into a tenant | Affects access within the tenant |
| `role:assign` | Assign roles to others | Can lead to privilege escalation |

Do not merge `document:read`, `document:export`, `document:share`, and `role:assign` into one generic `manage` permission merely because they appear on the same management screen. **The clearer each permission's action, the easier it is to assess risk and grant least privilege.**

### 3.2. Example Binding Permissions to Roles

| Role | Bound Permissions | Not Implicitly Included |
| --- | --- | --- |
| `viewer` | `document:read` | Edit, export, share |
| `editor` | `document:read`, `document:update` | Export, permanent delete, role assignment |
| `publisher` | `document:read`, `document:export` | Edit documents, assign roles |
| `membership_manager` | `member:invite` | Read private documents, grant admin roles |

These sets are **illustrative policies**, not mandatory role definitions for every system. For example, many products require separating `document:export` from `publisher` and granting it temporarily upon approved request.

## 4. How Does Binding Permissions to Roles Differ from Assigning Directly to Users?

Suppose there are 40 editors and 2 permissions: `document:read`, `document:update`.

**Direct per-user assignment** requires managing many user-permission records, and when `document:update` needs to be removed, the administrator must locate every account holding that permission.

**Role-based assignment** separates this into two steps:

```text
ROLE editor   -> document:read
ROLE editor   -> document:update

Lan  -> role editor in T1
Bình -> role editor in T1
...
```

When `document:update` is removed from the `editor` role definition, **all assignments using that same role definition** are affected once the new policy takes effect. This is both an administrative advantage and a risk: a small change to the **role–permission mapping** can simultaneously expand or narrow permissions for many users.

| Administrative Task | Via Role | Watch Out For |
| --- | --- | --- |
| Add an editor | Assign `editor` in the right tenant | Verify the assigner's authority and tenant scope |
| Editor changes teams | Remove old role, grant new role if needed | Avoid accumulating stale permissions |
| Add permission to `editor` | Update role definition | Evaluate all users/tenants using that role |
| Remove permission from `editor` | Update role definition, sync cache | Check whether users retain access via another role/grant |
| Delete role `editor` | Migrate/revoke assignments first | Avoid dangling bindings and default-allow fallbacks |

### 4.1. Multiple Roles: Permission Union Does Not Override Other Conditions

In an RBAC model with **allow grants only**, a user with multiple roles in the same tenant typically receives a permission set equal to the **union** of permissions across active roles:

```text
Permissions(user, T1) = Union(
    Permissions(role) for each valid role assigned to user in T1
)
```

For example, someone with `viewer` and `publisher` is evaluated with `document:read` and `document:export`. However, **permission union must never be interpreted as any ALLOW policy overriding all other constraints**. ABAC, object-level permissions, tenant boundaries, MFA conditions, and mandatory `DENY` rules must still apply according to the defined combining algorithm.

### 4.2. Role Hierarchy and Constraints Are Extensions, Not Automatic Defaults

Some RBAC models support **role inheritance** (role hierarchy), such as `senior_editor` inheriting permissions from `editor`. The system must govern inheritance relationships to avoid accidental privilege elevation or cycles.

Some models also support **separation of duties (SoD)**: the same person may not both create and approve their own transaction, or may not hold two conflicting roles simultaneously. These conditions must be checked when **assigning/activating roles** and/or **performing actions**; having `invoice:approve` in a role must not imply every invoice can be approved.

In this foundational lesson, we use **non-inheriting roles** and explicit allow grants so the full permission set remains easy to see.

## 5. Binding Permissions to Roles in a Multi-Tenant System

In a multi-tenant application, clearly distinguish:

- **Role definition:** e.g., `editor` has two permissions: `document:read` and `document:update`.
- **Scoped role assignment:** Lan is granted `editor` in `T1`, but only `viewer` in `T2`.
- **Tenant-owned resource:** `DOC-42` belongs to `T1`; permissions must be evaluated in `T1`, not taken from `T2`.
- **Object-level permissions:** even within `T1`, a private document may allow only its owner to read or edit.

| Request | Lan's Role-Based Permission | Additional Rule | Outcome |
| --- | --- | --- | --- |
| Read internal tenant-public doc in `T1` | `editor` has `document:read` in `T1` | Document allows `T1` members to read | **ALLOW** |
| Edit draft owned by Lan in `T1` | `editor` has `document:update` in `T1` | Correct owner, unlocked | **ALLOW** |
| Edit Bình's private doc in `T1` | Has `document:update` in `T1` | No permission on the record | **DENY** |
| Edit doc owned by Lan in `T2` | `viewer` only has `document:read` in `T2` | No update permission in target tenant | **DENY** |
| Read contract in `T3` | No `T3` membership | Tenant boundary mismatch | **DENY** |
| Export document from `T1` | `editor` lacks `document:export` | Requires separate permission | **DENY** |

**Do not propagate a subject's global roles into every request** when permissions are tenant-scoped. A role is meaningful only within its **granted scope**, and holding a role in another tenant creates zero permissions on the target resource.

### 5.1. RBAC Provides Baseline Permissions; ABAC and ACLs Constrain Execution

A combined decision model can be written as:

```text
ALLOW document:update IF
    subject is authenticated and active
    AND subject is an active member of resource.tenantId
    AND a valid role assignment exists in that tenant
    AND that role contains permission document:update
    AND resource.ownerId = subject.id
    AND resource.status = draft
    AND resource.locked = false

OTHERWISE DENY
```

In this rule, **the permission bound to the role is necessary, but not sufficient**. If the system supports record-level sharing ACLs or direct permission grants, their combining semantics must be explicit; never assume an allow ACL can bypass tenant boundaries or deny policies.

## 6. Database Storage Model for Role–Permission

A common design separates **the role catalog**, **the permission catalog**, **the role_permission join table**, **memberships**, and **tenant-scoped role assignments**. The SQL example below is conceptual (foreign key syntax and data types can be adapted to your target database):

```sql
CREATE TABLE roles (
  id BIGINT PRIMARY KEY,
  code VARCHAR(64) NOT NULL UNIQUE
);

CREATE TABLE permissions (
  code VARCHAR(128) PRIMARY KEY
);

CREATE TABLE role_permissions (
  role_id BIGINT NOT NULL REFERENCES roles(id),
  permission_code VARCHAR(128) NOT NULL REFERENCES permissions(code),
  PRIMARY KEY (role_id, permission_code)
);

CREATE TABLE tenant_memberships (
  user_id VARCHAR(64) NOT NULL,
  tenant_id VARCHAR(64) NOT NULL,
  active BOOLEAN NOT NULL,
  PRIMARY KEY (user_id, tenant_id)
);

CREATE TABLE user_role_assignments (
  user_id VARCHAR(64) NOT NULL,
  tenant_id VARCHAR(64) NOT NULL,
  role_id BIGINT NOT NULL REFERENCES roles(id),
  active BOOLEAN NOT NULL,
  expires_at TIMESTAMP NULL,
  PRIMARY KEY (user_id, tenant_id, role_id),
  FOREIGN KEY (user_id, tenant_id)
    REFERENCES tenant_memberships(user_id, tenant_id)
);
```

**Important note on scope:** this example uses **system-wide shared role definitions**, while assignments are tenant-scoped. Consequently, **modifying `role_permissions` for `editor`** affects every tenant using the `editor` definition. If a product allows per-tenant custom roles, you need **tenant-scoped role definitions** and constraints so one tenant cannot modify another tenant's roles.

A query checking the **baseline permission** (not yet replacing active subject, owner, state, and ABAC checks) might look like:

```sql
SELECT EXISTS (
  SELECT 1
  FROM tenant_memberships AS m
  JOIN user_role_assignments AS a
    ON a.user_id = m.user_id AND a.tenant_id = m.tenant_id
  JOIN role_permissions AS rp ON rp.role_id = a.role_id
  WHERE m.user_id = :user_id
    AND m.tenant_id = :tenant_id
    AND m.active = TRUE
    AND a.active = TRUE
    AND (a.expires_at IS NULL OR a.expires_at > CURRENT_TIMESTAMP)
    AND rp.permission_code = :permission_code
) AS has_role_permission;
```

The `:user_id` parameter must come from the **server-authenticated** principal, `:tenant_id` from the verified resource/tenant being accessed, and `:permission_code` from the action defined by the endpoint. Never use client-supplied parameters as proof of privilege. The SQL above is a **baseline** check and must be combined with active policies at enforcement time.

In production, add role validity constraints, controls on who may assign roles, history management, trusted tenant validation, and query indexes. The composite primary key in the example stores only the **current assignment state**; change history requires a dedicated audit system or an appropriately versioned table.

## 7. TypeScript Example: Resolving Roles to Permissions and Deciding by Resource

The snippet below simulates the `role_permissions` table with server-side configuration. In a real system, this configuration may come from a policy registry or trusted database controlled by policy administrators. `principal`, memberships, and documents must also come from trusted sources rather than being constructed directly from unverified request JSON.

```ts
type Permission =
  | "document:read"
  | "document:update"
  | "document:export"
  | "member:invite";

type Role = "viewer" | "editor" | "publisher" | "membership_manager";

const ROLE_PERMISSIONS: Readonly<Record<Role, readonly Permission[]>> = {
  viewer: ["document:read"],
  editor: ["document:read", "document:update"],
  publisher: ["document:read", "document:export"],
  membership_manager: ["member:invite"],
};

type TenantMembership = Readonly<{
  tenantId: string;
  active: boolean;
  roles: readonly Role[];
  validUntilMs: number | null;
}>;

type Principal = Readonly<{
  id: string;
  active: boolean;
  memberships: readonly TenantMembership[];
}>;

type Document = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "tenant" | "private";
  classification: "standard" | "restricted";
  status: "draft" | "published" | "archived";
  locked: boolean;
}>;

type Environment = Readonly<{
  nowMs: number;
  verifiedMfaAtMs: number | null;
}>;

type Decision =
  | { effect: "ALLOW" }
  | { effect: "DENY"; reason: string };

function hasRolePermission(
  subject: Principal,
  tenantId: string,
  permission: Permission,
  nowMs: number,
): boolean {
  if (!subject.active || !Number.isFinite(nowMs)) return false;
  return subject.memberships.some(m =>
    m.active &&
    m.tenantId === tenantId &&
    (m.validUntilMs === null ||
      (Number.isFinite(m.validUntilMs) && nowMs < m.validUntilMs)) &&
    m.roles.some(role => ROLE_PERMISSIONS[role]?.includes(permission) === true)
  );
}

function authorizeDocument(
  subject: Principal | null,
  action: "document:read" | "document:update" | "document:export",
  resource: Document,
  context: Environment,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  if (!subject || !subject.active) return deny("INVALID_SUBJECT");
  if (!Number.isFinite(context.nowMs)) return deny("UNTRUSTED_CLOCK");

  if (!hasRolePermission(subject, resource.tenantId, action, context.nowMs)) {
    return deny("ACTION_NOT_GRANTED_FOR_TENANT");
  }
  if (resource.status === "archived") return deny("DOCUMENT_ARCHIVED");

  const canReadObject = resource.visibility === "tenant" ||
    resource.ownerId === subject.id;
  if (!canReadObject) return deny("OBJECT_ACCESS_DENIED");

  if (action === "document:read") return { effect: "ALLOW" };

  if (action === "document:update") {
    if (resource.ownerId !== subject.id) return deny("NOT_OWNER");
    if (resource.status !== "draft" || resource.locked) {
      return deny("NOT_EDITABLE");
    }
    return { effect: "ALLOW" };
  }

  if (action === "document:export") {
    if (resource.classification !== "standard") {
      return deny("RESTRICTED_EXPORT");
    }
    // Export permission is only usable while the user still has read permission.
    if (!hasRolePermission(subject, resource.tenantId,
        "document:read", context.nowMs)) {
      return deny("READ_PERMISSION_REQUIRED");
    }
    const ageMs = context.verifiedMfaAtMs === null
      ? NaN : context.nowMs - context.verifiedMfaAtMs;
    if (!Number.isFinite(ageMs) || ageMs < 0 || ageMs > 10 * 60_000) {
      return deny("FRESH_MFA_REQUIRED");
    }
    return { effect: "ALLOW" };
  }

  return deny("UNKNOWN_ACTION");
}
```

**Explanation:** `hasRolePermission()` checks only whether a permission is granted via a role **in the right tenant and still valid**; `authorizeDocument()` goes on to inspect the specific document. An `editor` user has `document:update` yet still cannot edit someone else's private document. A `publisher` user can export an eligible document when they hold read permission, the data classification permits it, and MFA is fresh.

Usage example:

```ts
const lan: Principal = {
  id: "usr_lan",
  active: true,
  memberships: [
    { tenantId: "T1", active: true, roles: ["editor"], validUntilMs: null },
    { tenantId: "T2", active: true, roles: ["viewer"], validUntilMs: null },
  ],
};

const doc: Document = {
  id: "DOC-42", tenantId: "T1", ownerId: "usr_lan",
  visibility: "private", classification: "standard",
  status: "draft", locked: false,
};

const env: Environment = { nowMs: Date.now(), verifiedMfaAtMs: null };

authorizeDocument(lan, "document:update", doc, env);
// { effect: "ALLOW" }: editor in T1, owner, unlocked draft.

authorizeDocument(lan, "document:export", doc, env);
// { effect: "DENY", reason: "ACTION_NOT_GRANTED_FOR_TENANT" }.

authorizeDocument(lan, "document:update", { ...doc, tenantId: "T2" }, env);
// { effect: "DENY", reason: "ACTION_NOT_GRANTED_FOR_TENANT" }.

authorizeDocument(lan, "document:update", { ...doc, ownerId: "usr_binh" }, env);
// { effect: "DENY", reason: "OBJECT_ACCESS_DENIED" }.
```

**Illustrative limitations:** `roles` represents server-verified state, not a client-sent role list. If role assignments carry **per-role** expiration, each assignment's expiry must be checked rather than only a shared membership `validUntilMs` as in the example. Runtime schema validation is mandatory when data comes from the network, database, or cache; **TypeScript types do not by themselves guarantee** valid roles, tenants, or states.

### 7.1. Enforcing on the API Server, Not Only in the UI

Hiding the **Edit** button for a `viewer` user helps UX but **does not protect the API**. The PEP (Policy Enforcement Point) must determine the action for each endpoint, load the resource from a trusted source, and invoke the policy decision before reading or writing:

```ts
// Pseudocode: repository, authentication, and audit are application components.
app.patch("/tenants/:tenantId/documents/:id", requireAuthentication,
  async (req, res) => {
    const principal = await userDirectory.loadVerifiedPrincipal(req.auth.userId);
    const document = await documents.findWithinTenant(
      req.params.tenantId, req.params.id,
    );
    if (!document) return res.sendStatus(404);

    const decision = authorizeDocument(
      principal,
      "document:update", // The route determines the action; never trust req.body.action.
      document,
      { nowMs: Date.now(), verifiedMfaAtMs: req.auth.verifiedMfaAtMs },
    );
    auditAuthorization(req.auth.userId, document.id, decision);
    if (decision.effect !== "ALLOW") return res.sendStatus(403);

    // Conditional update prevents owner/status changes between check and commit.
    return documents.updateDraftConditionally(document, req.body, res);
  });
```

This is **architectural pseudocode**, not a standalone runnable application. `findWithinTenant()` is only one layer of defense: roles must still be selected according to the **actual, server-verified tenant of the document**. When updating data, the repository needs an allowlist of editable fields and concurrency guards to prevent users from altering `tenantId`, `ownerId`, security states, or exploiting **time-of-check to time-of-use (TOCTOU)**. If the PDP/PIP errors or no valid rule matches, **fail closed**.

## 8. Managing Role–Permission Bindings Safely

Adding a permission to a role usually affects **all users holding that role** across relevant scopes. Therefore, editing the role-permission table is a security policy change, not an arbitrary configuration tweak.

### 8.1. Process for Adding a Permission to a Role

1. **Identify the need:** which specific task requires the new action? Can it be granted to a smaller group, tenant, or resource rather than every editor?
2. **Assess impact:** how many people and tenants currently hold this role? Could it expose sensitive data or enable self-escalation?
3. **Approve:** is the person changing the mapping authorized? Sensitive changes should separate requester and approver when appropriate.
4. **Update policy with versioning:** record `policyVersion`, owner, change ticket, and combining rules with ABAC/deny.
5. **Test:** confirm recipients can complete the task, yet cannot cross tenant boundaries, read private objects, or bypass context limits.
6. **Roll out and monitor:** distribute policy to PDP/PEP, invalidate caches as needed, monitor new `ALLOW` decisions, and ensure safe rollback capability.

If `role:assign` is added to `editor`, every editor could gain the ability to assign roles to others. That is a high-risk change; never "bundle for convenience," and always constrain assignable targets, maximum grantable roles, self-escalation, and tenant scope.

### 8.2. Removing Permissions and Revoking Access

When `document:update` is removed from the `editor` role, holders no longer have that permission **via the editor role** once the change takes effect. However, they may still retain `document:update` through **another role or direct grant** if the system supports them. Therefore, verify **all remaining grant paths** rather than only deleting one row in `role_permissions`.

If tokens or decision caches still hold old permissions, TTLs, invalidation, policy version/epoch, and/or live state checks must satisfy revocation requirements. A cached `PERMIT` must never be honored unconditionally after the underlying permission has been revoked.

### 8.3. Avoiding Privilege Creep and Role Explosion

- **Privilege creep:** a user changes duties while old roles linger. The joiner–mover–leaver lifecycle must assign the right new roles, revoke unneeded roles, and conduct periodic reviews.
- **Role explosion:** creating a new role for every user or every resource combination leads to unmanageable numbers of roles. Keep roles aligned to common functions; handle per-document rules in ABAC/ACLs rather than proliferating roles like `editor_DOC_42`.
- **Overprivileged role:** one role packs too many unrelated actions, creating risky "catch-all permissions." Separate sensitive actions such as export, share, delete, and grant-role.
- **Self-escalation:** a membership manager assigns `tenant_admin` to themselves or adds `role:assign` to the role they already hold. Enforce dedicated grant policies, separation of duties, and auditing.

## 9. Auditing and Explainability of Role-Based Permissions

When auditing an operation, logging only `user.role = editor` is insufficient if the user holds multiple roles or the role changed. An internal audit event should record **the specific action, tenant/resource, role/mapping providing the baseline grant, policy version, final decision, and reason**.

```json
{
  "requestId": "req_722",
  "subjectId": "usr_lan",
  "tenantId": "T1",
  "action": "document:update",
  "resourceId": "DOC-42",
  "matchedRole": "editor",
  "grantedPermission": "document:update",
  "decision": "DENY",
  "reason": "NOT_OWNER",
  "policyVersion": "rbac-documents-v3"
}
```

**Distinguish the baseline grant from the final outcome:** `matchedRole=editor` explains why the user had the action permission, while `decision=DENY` shows that **object-level policy** blocked the operation. Do not log a fake `matchedRole` when no role actually matched; auditing must also record who performed role assignments, role-permission edits, and revocations.

Never log tokens, cookies, passwords, confidential document contents, or unnecessary personal data. Protect log integrity and restrict lookup access; use correlation IDs to link PEP, PDP, PIP, and database operations.

## 10. Testing Matrix for Binding Permissions to Roles

Tests should cover **both assignments** (role-permission, user-role), **tenant scope**, **object-level policy**, and **execution paths**.

| Test Case | Condition | Expected Result |
| --- | --- | --- |
| Correctly assigned role | `viewer` in `T1` reads internal `T1` doc | **ALLOW** when object permissions are met |
| Role lacks permission | `viewer` edits draft they own | **DENY** |
| Permission granted via role | `editor` in `T1` edits unlocked draft they own | **ALLOW** |
| User holds multiple roles | Both `viewer` and `publisher` in same tenant | Valid union of both roles' permissions, policy still evaluated |
| Role assigned in another tenant | `editor` in `T1`, `viewer` in `T2`, edits doc in `T2` | **DENY** |
| No membership | User does not belong to tenant `T3` | **DENY** |
| Not the owner | `editor` in `T1` edits someone else's private doc | **DENY** |
| Document state | `editor` edits locked or published doc | **DENY** |
| Export without role | `editor` calls `document:export` | **DENY** |
| Export restricted data | `publisher` has `export`, restricted doc | **DENY** |
| Missing valid MFA | `publisher` exports without fresh MFA | **DENY** |
| Expired role assignment | `validUntilMs <= nowMs` | **DENY** |
| Revoked membership | Old assignment still in token, membership inactive | **DENY** per applicable revocation window |
| Role modified | Remove `update` permission from `editor` | No longer allowed via that role; check other grant paths |
| New role or new action | Add `document:delete` action not yet bound to any role | **DENY** by default |
| Role spoofing | Body/header contains `role=publisher` | Server ignores untrusted data |
| Unauthorized role modification | User self-assigns `membership_manager`/`tenant_admin` | **DENY**, audit logged |
| Route missing middleware | Client calls edit endpoint directly | Integration test catches it, no bypass allowed |
| Bulk operation | List contains docs across multiple owners/tenants | No unauthorized records modified or returned |
| Stale permission cache | Permission removed while PDP caches old permit | Revoked permit must not be used contrary to policy |
| PIP/PDP failure | Unable to fetch membership or role-permissions | **Fail closed**, no execution |

**Unit tests** confirm roles contain exact defined permissions and decision functions enforce all conditions. **Integration tests** must traverse authentication middleware, membership/role-permission stores, repositories, read/edit/export routes, background jobs, and caches to uncover omitted authorization paths. For write operations, assert beyond HTTP codes that **no record was modified without authorization**.

### Scenario Exercise

An application has `viewer = {document:read}`, `editor = {document:read, document:update}`, and `publisher = {document:read, document:export}`. Lan is `editor` in `T1` and `viewer` in `T2`. Document `A` belongs to `T1`, is owned by Lan, is in `draft` state, and is unlocked. Document `B` belongs to `T1` and is Bình's private document. Document `C` belongs to `T2` and is owned by Lan.

**Question:** Can Lan (1) edit `A`, (2) read `B`, (3) export `A`, or (4) edit `C`? If an administrator removes `document:update` from the `editor` role definition, what changes?

**Answer:** (1) **ALLOW** because Lan has `document:update` via `editor` in `T1` and the document satisfies owner and state conditions. (2) **DENY** because even with `document:read` in `T1`, `B` is another user's private document. (3) **DENY** because `editor` lacks export permission. (4) **DENY** because Lan is only a `viewer` in `T2`. After removing `document:update` from `editor` and the change taking effect, (1) must also become **DENY** if no other valid grant exists; tests must verify no stale permit remains in caches or tokens.

## 11. Key Takeaways

- **RBAC binds permissions to roles**, then **assigns roles to users** within a defined scope. Both user–role and role–permission are usually many-to-many relationships.
- **A role does not automatically grant access to every object**: baseline permissions must be combined with resource/tenant, owner, state, and context conditions in server-side policy.
- **A user can hold multiple roles**; allow grants are typically unioned, but never bypass `DENY` rules, ABAC, ACLs, SoD, or tenant boundaries.
- **Design granular action permissions** and small task-focused roles; separate export, share, delete, and role management to maintain least privilege.
- **Adding or removing a permission on a role affects many users**; review impact, version policies, sync PDP/PEP, handle caches/tokens, and inspect residual grants.
- **Test and audit both grant provenance and final decisions** to catch IDOR/BOLA, cross-tenant access, role spoofing, self-escalation, and endpoints missing authorization checks.
