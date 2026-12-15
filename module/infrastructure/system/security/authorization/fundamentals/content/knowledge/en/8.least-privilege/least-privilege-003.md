# Vertical least privilege — Limiting privileges by authorization tier

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, the authorization decision model consists of **subject, action, resource, and context**. The principle of **least privilege** requires that each subject be granted only the permissions necessary to complete their job, within the required scope and duration. **Vertical least privilege** focuses on limiting **privilege levels** across role tiers and operations, especially administrative capabilities that can affect other users or resources.

For example, an employee allowed to view reports is not thereby allowed to edit reports; someone allowed to edit content is not automatically allowed to share it, grant permissions to colleagues, or administer the tenant; an administrator of tenant A does not automatically hold administrative rights over tenant B or the entire platform.

A system adhering to vertical least privilege does not merely "hide admin buttons"—it must **reject privilege-escalation requests on the server**, regardless of whether the caller connects through the UI, a direct API call, or an intermediary service.

## 1. What is vertical least privilege?

**Vertical least privilege** can be understood as **the principle of least privilege along the privilege-tier dimension**: each type of principal holds only the exact actions needed at its approved authority level, without automatically inheriting more sensitive capabilities merely by authenticating or holding a standard permission.

Example groups of actions with increasing impact:

```text
document:read
    └─ document:update
         └─ document:share
              └─ member:grant-role
                   └─ tenant:configure-security
```

This diagram illustrates **assumed impact levels**; it is **not** a default permission inheritance hierarchy. Someone with `document:share` might still **not** have `document:update` if business policy separates those duties. Roles also do not always form a strict linear order where "a higher role has every permission of a lower role."

The design rule is:

> **No access is granted simply for "being logged in," "having some role," "reaching a page," or "being allowed a similar action." Permit only when the subject holds exact permission for the requested action and resource under valid policy and context.**

### Distinguishing vertical, horizontal, and tenant scope

| Dimension | Verification question | Violation example |
| --- | --- | --- |
| **Vertical authorization / privilege** | Is the subject permitted to perform a **higher-privilege action type**? | A `viewer` calls `member:grant-role` to promote themselves to admin |
| **Horizontal authorization** | Is the subject permitted to act on a **peer's object at a similar privilege tier**? | Editor of document A edits editor B's private document |
| **Tenant/scoped authorization** | Is the permission valid for this **tenant, organization, or project**? | Admin of tenant A manages members of tenant B |

The three dimensions can intersect. An admin permitted to assign roles **in tenant A** who uses that API to elevate a role in tenant B is committing a **scope** error that can cause **privilege escalation**. A `viewer` editing a document within their own tenant is a **vertical** error even without crossing tenants.

## 2. Why limiting vertical privilege is critical

High-privilege actions typically have broad blast radius:

- **Modifying content or configuration:** `document:update`, `tenant:configure`.
- **Changing others' permissions:** `share:create`, `member:grant-role`, `group:add-member`.
- **Broad data extraction:** `report:export-all` or unbounded queries, even when a user needs only one report.
- **Security administration:** resetting MFA, managing keys/credentials, editing policies, or toggling auditing.
- **Hard-to-reverse operations:** bulk deletion, transferring ownership, approving disbursements, or changing a resource's owning tenant.

If an endpoint only checks "is logged in" before allowing actions in the list above, every valid account becomes a starting point for **vertical privilege escalation**. When an account or token is compromised, overly broad privileges also dramatically expand the damage.

Vertical least privilege is therefore not a UI rule; it is a requirement spanning **permission modeling, role assignment, runtime policy, authorization lifecycle, and auditing**.

## 3. Designing action-based permission matrices, not role-name intuition

Suppose a document-management SaaS uses roles within **each tenant**:

| Action / role | `viewer` | `editor` | `tenant_admin` |
| --- | :---: | :---: | :---: |
| `document:read` on permitted objects | Yes | Yes | Yes, per resource rules |
| `document:update` on permitted objects | No | Yes | Yes, per resource rules |
| `document:share` | No | Only when explicitly delegated | Per sharing policy |
| `member:invite` | No | No | Yes |
| `member:grant-basic-role` | No | No | Yes |
| `member:grant-tenant-admin` | No | No | Not via standard API |
| `tenant:configure-security` | No | No | Per additional policy |
| `platform:admin` | No | No | No |

This is an **illustrative business matrix**. Another product might forbid `editor` from sharing or forbid `tenant_admin` from reading members' private documents. Never adopt this table as default permissions without policy-owner approval.

Key points:

1. **Every action is explicitly identified**; `update` does not imply `share`, `delete`, or `grant-role`.
2. **Roles must be scoped**; `tenant_admin` in A does not mean `tenant_admin` in B.
3. **Role is only one input**; you must still check resource, ownership, relationships, classification, and context.
4. **Sensitive rights need separate workflows**; for example, granting `tenant_admin` must require independent approval rather than reusing the basic role-assignment API.

### Avoid numeric rank hierarchies for all decisions

The following design can be misleading:

```ts
// Do not assume every action depends on a linear rank.
const rank = { viewer: 1, editor: 2, tenant_admin: 3 };
if (rank[actor.role] >= rank[requiredRole]) {
  allowEverything();
}
```

Numeric ranking can help for an **explicitly defined** hierarchy rule, yet easily over-grants if applied to every action. For example, reading a confidential document may depend on `classification` and owner relationships, not solely on tenant role. Prefer **explicit permissions/actions** and policy constraints.

## 4. Applying the subject–action–resource–context model

An elevation request such as `PUT /tenants/org_a/members/usr_51/role` must be represented as a decision over:

```json
{
  "subject": {
    "id": "usr_42",
    "authenticated": true,
    "tenantRole": "tenant_admin"
  },
  "action": "member:grant-role",
  "resource": {
    "memberId": "usr_51",
    "tenantId": "org_a"
  },
  "context": {
    "requestedRole": "editor",
    "stepUpAuthentication": "verified",
    "requestSource": "tenant-management-api"
  }
}
```

These fields represent a **server-constructed and server-verified model**, not a JSON structure that the client may assert as fact. The client can only request a role change; the server must fetch actor, tenant, target membership, policy, and step-up authentication proof from trusted sources.

To permit a role grant, evaluate all of the following together:

- Who is the actor? Is the account active and the session valid?
- Does the actor hold `member:grant-role` **within the target's tenant**?
- Is the requested role in the **set of roles the actor is allowed to grant**?
- Is the actor attempting self-granting or targeting someone outside the tenant?
- Does policy require recent MFA/step-up, approval, or separation of duties?
- Are the target and role assignment still in a valid state to update right before writing?

A validly signed token only authenticates the subject at the protocol level; it **does not prove** that the authorization conditions above are met.

## 5. Enforcement structure: the PEP must never trust the UI

```mermaid
flowchart TD
    A[Client calls privileged action] --> B[Server PEP authenticates]
    B -->|Invalid| U[401: unauthenticated]
    B --> C[Load actor and active role assignments]
    C --> D[Load resource or target from server]
    D --> E[Load trusted policy, tenant, and context]
    E --> F{Does PDP permit this action?}
    F -->|Deny / error / missing data| G[Fail-closed deny]
    F -->|Permit| H[Verify mandatory conditions]
    H -->|Not met| G
    H -->|Met| I[Execute with consistency checks]
    I --> J[Write audit log]
    G --> K[Log appropriate deny event]
```

In this architecture:

| Component | Responsibility for vertical least privilege |
| --- | --- |
| **PEP — Policy Enforcement Point** | Blocks administrative APIs unless a valid `Permit` decision is obtained |
| **PDP — Policy Decision Point** | Evaluates action, role, scope, resource, context, and policy |
| **PIP — Policy Information Point** | Supplies membership, role assignments, ownership, and resource classification from trusted sources |
| **PAP — Policy Administration Point** | Manages the permission matrix, policy change workflow, and who can modify permissions |

Place checks on the **server**, not just in the client. Layers like middleware can gate endpoint groups by permission, yet business-layer checks remain necessary when an action depends on **object ID, tenant, and current state**. If an endpoint can be invoked directly via HTTP, it must be protected even when the UI does not render the button.

## 6. TypeScript example: preventing out-of-authority role grants

Consider an API for changing the role of an **existing tenant member**. Example policy:

1. Only an `active` user holding an active `tenant_admin` role in the **exact target tenant** may call this API.
2. Do not grant roles to `disabled` accounts or users who are not active members of the tenant.
3. This API must not be used for **self role changes**.
4. The standard API may only assign `viewer` or `editor`. The `tenant_admin` role requires a separate grant workflow with additional controls.
5. Every change requires server-verified step-up MFA evidence valid within **5 minutes** on the server clock.
6. Deny by default if any mandatory condition is missing.

This is a **hypothetical policy for learning**, not a universal rule for all applications. In particular, blocking self role changes is only **one** control; if an actor can create a secondary account and grant permissions to it, the system still needs approval workflows, auditing, and other guardrails.

### Data model and policy function

```ts
type TenantRole = "viewer" | "editor" | "tenant_admin";
type BasicGrantRole = "viewer" | "editor";

type Membership = {
  tenantId: string;
  role: TenantRole;
  active: boolean;
};

type UserPrincipal = {
  id: string;
  accountStatus: "active" | "disabled";
  memberships: readonly Membership[]; // from server-side permission store
  mfaVerifiedAtMs: number | null; // server-verified evidence source
};

type Tenant = {
  id: string;
  status: "active" | "suspended";
};

type Decision =
  | { allow: true; reason: "TENANT_ADMIN_CAN_GRANT_BASIC_ROLE" }
  | {
      allow: false;
      reason:
        | "ACCOUNT_INACTIVE"
        | "TENANT_INACTIVE"
        | "NOT_TENANT_ADMIN"
        | "TARGET_OUTSIDE_TENANT"
        | "SELF_ROLE_CHANGE"
        | "ROLE_REQUIRES_SEPARATE_APPROVAL"
        | "MFA_STEP_UP_REQUIRED";
    };

const STEP_UP_MAX_AGE_MS = 5 * 60 * 1000;

function canGrantTenantRole(
  actor: UserPrincipal,
  target: UserPrincipal,
  tenant: Tenant,
  requestedRole: TenantRole,
  nowMs: number
): Decision {
  if (
    actor.accountStatus !== "active" ||
    target.accountStatus !== "active"
  ) {
    return { allow: false, reason: "ACCOUNT_INACTIVE" };
  }
  if (tenant.status !== "active") {
    return { allow: false, reason: "TENANT_INACTIVE" };
  }

  const actorIsAdmin = actor.memberships.some(
    (m) =>
      m.tenantId === tenant.id &&
      m.active &&
      m.role === "tenant_admin"
  );
  if (!actorIsAdmin) {
    return { allow: false, reason: "NOT_TENANT_ADMIN" };
  }

  const targetIsMember = target.memberships.some(
    (m) => m.tenantId === tenant.id && m.active
  );
  if (!targetIsMember) {
    return { allow: false, reason: "TARGET_OUTSIDE_TENANT" };
  }
  if (actor.id === target.id) {
    return { allow: false, reason: "SELF_ROLE_CHANGE" };
  }

  // Sensitive roles do not belong to this basic role-granting API.
  if (requestedRole === "tenant_admin") {
    return {
      allow: false,
      reason: "ROLE_REQUIRES_SEPARATE_APPROVAL",
    };
  }

  const mfaAt = actor.mfaVerifiedAtMs;
  if (
    mfaAt === null ||
    !Number.isFinite(mfaAt) ||
    mfaAt > nowMs ||
    nowMs - mfaAt >= STEP_UP_MAX_AGE_MS
  ) {
    return { allow: false, reason: "MFA_STEP_UP_REQUIRED" };
  }

  return {
    allow: true,
    reason: "TENANT_ADMIN_CAN_GRANT_BASIC_ROLE",
  };
}
```

`BasicGrantRole` describes the set of roles this API may write once approved. The API must **validate the input schema** and restrict requested roles before invoking the policy; TypeScript types do not protect JSON received at runtime. The `tenant_admin` branch is explicitly denied to illustrate a **privilege ceiling**. The system should have a separate policy and workflow for granting admin, rather than adding `tenant_admin` to this endpoint's allowed role list.

### Wiring the policy into a server endpoint

```ts
// Integration pseudocode; data loaders/transactions are app-implemented.
const sessionPrincipal = await authenticateRequest(request);
if (!sessionPrincipal) {
  return reply.status(401).send({ error: "UNAUTHENTICATED" });
}

const input = parseRequestedRole(request.body); // accepts only defined roles
if (!input.ok) {
  return reply.status(400).send({ error: "INVALID_INPUT" });
}

return db.transaction(async (tx) => {
  const actor = await tx.loadCurrentPrincipal(sessionPrincipal.id);
  const tenant = await tx.loadTenant(request.params.tenantId);
  const target = await tx.loadCurrentPrincipal(request.params.memberId);
  if (!actor || !target || !tenant) {
    return reply.status(404).send({ error: "NOT_FOUND" });
  }

  const decision = canGrantTenantRole(
    actor,
    target,
    tenant,
    input.role,
    Date.now()
  );

  if (!decision.allow) {
    await tx.auditRoleGrantDenied({
      actorId: actor.id,
      targetId: target.id,
      tenantId: tenant.id,
      reason: decision.reason,
    });
    return reply.status(403).send({ error: "ACCESS_DENIED" });
  }

  // The write step must rely on currently valid assignment/version,
  // not blindly trust a snapshot that may have changed.
  await tx.changeBasicMemberRoleWithGuards({
    actorId: actor.id,
    targetId: target.id,
    tenantId: tenant.id,
    role: input.role,
  });
  await tx.auditRoleGranted({
    actorId: actor.id,
    targetId: target.id,
    tenantId: tenant.id,
    role: input.role,
  });
  return reply.status(200).send({ status: "UPDATED" });
});
```

Functions like `authenticateRequest`, `parseRequestedRole`, `loadCurrentPrincipal`, `changeBasicMemberRoleWithGuards`, and audit logging are **illustrative integration points**, not ready-made APIs. In real implementations, ensure transaction outcomes and HTTP responses match framework semantics, handle race conditions, rollbacks, and auditing properly. A permission change typically also requires updating **authz version/invalidation** so other decision caches do not keep using stale privileges.

### Privilege ceiling vs. scope boundaries

- **Privilege ceiling:** this API can only grant `viewer` or `editor`, with no branch allowing `tenant_admin`.
- **Scope boundary:** even for `editor`, the actor can only change roles of members **in the exact tenant** where the actor holds administrative authority.
- **Object boundary:** the target must be an active member, and not the actor themselves per the example policy.
- **Context boundary:** requires fresh step-up MFA and concurrency rules at write time.

A `Permit` decision requires satisfying **all** of these bounds, not any single one in isolation.

## 7. Techniques to prevent vertical privilege escalation

### 7.1. Function-level authorization and isolating sensitive actions

Replace a generic `isAdmin` check with specific permissions: `member:invite`, `member:change-role`, `member:grant-admin`, `tenant:delete`, `policy:edit`. Each action can have distinct approval conditions, scopes, and eligible actors. Avoid designing an API like `POST /admin/action` that takes an arbitrary operation name and executes it with broad privileges.

### 7.2. Never rely on UI or route names

Hiding the "Grant admin access" button in the UI does not protect `/api/admin/grant-role`. A manual HTTP request bypasses the UI. Enforce permissions across **all** invocation paths: HTTP APIs, GraphQL mutations, RPCs, jobs, admin CLIs, and internal flows.

### 7.3. Precisely determine granted vs. delegated authority

An `editor` shared on a document can edit its content, yet cannot grant the editor role to someone else unless policy explicitly includes a separate `share` permission. For acting on a user's behalf, effective privilege should be bounded by the **actor/service permissions**, the **delegated scope**, and the **represented subject's permissions** according to the defined policy model.

### 7.4. Separation of duties

Do not allow one person to both create an expense request and approve that same request when business rules require independent oversight. Similarly, someone requesting admin access may require another person's approval. Separation of duties applies at the **per-object and per-transaction** level, not just by role name.

### 7.5. Step-up, JIT, and time-bound privileges

- **Step-up authentication:** require stronger or fresh MFA before sensitive actions.
- **Just-in-time (JIT) privilege:** grant administrative access only when genuinely needed, time-bounded and automatically revoked by design.
- **Time-bound permission:** role/grant records carry `validUntil`, checked against server time and unusable once expired.
- **Break-glass:** emergency accounts/permissions with strict scope, justification, expiration, audit logging, and post-incident review; never a routine way to bypass policy.

These measures **supplement** action/resource checks. MFA does not turn a `viewer` into an admin; an approved ticket does not grant access if the principal or tenant is no longer valid.

## 8. Privileges of service accounts and infrastructure

Vertical least privilege also applies to **workload identities, service accounts, API keys, and machine-to-machine tokens**. A service that only generates reports should not hold permissions to manage users or edit all resources.

Examples:

| Component | Legitimate need | Privileges NOT to grant merely for convenience |
| --- | --- | --- |
| `svc_report_reader` | `report:read` on approved datasets | `report:delete`, `tenant:grant-role` |
| `svc_notification` | Send notifications for permitted events | Reading all documents, changing user roles |
| `svc_membership_admin` | Execute verified membership changes | Self-issuing `platform_admin` grants |
| Build/deploy worker | Deploy to designated environment/resources | Production secrets or permissions outside its task |

Tokens should have **audience and scope** matching the target service/resource, appropriate lifetimes, revocation support, and issuance controls. Never share one organization-wide privileged token across every service simply because it is "easy to configure."

### The confused deputy risk

Suppose `svc_membership_admin` holds credentials powerful enough to update the roles table. If the service accepts `targetUserId` and `newRole` from a client and executes immediately without checking **whether the caller is authorized to command that role grant**, the service becomes a *confused deputy* (a privileged intermediary abused by a caller). Authenticate the actor, evaluate authorization for the exact action/target, and use the service credential solely to **execute an already-authorized decision**, never to replace the decision.

## 9. Tenant boundaries, objects, and ABAC conditions

"Admin" privilege must never exist independently of the question **admin of where?**:

```text
principal usr_42:
    tenant A → tenant_admin
    tenant B → viewer

request:
    action   = member:grant-role
    resource = membership of usr_51 in tenant B

decision = Deny
```

A subject with an admin role in A requesting a resource in B has no authority derived from A. A client-sent tenant ID must be checked against the **actual tenant of the object**. Notably, a `platform_operator` role for infrastructure operations does **not necessarily** grant permission to read customer data; data access permissions should be gated by separate policies, approvals, and audits where applicable.

With **ABAC**, users sharing the same role may only act when:

- The resource classification aligns (`classification` and `clearance`).
- The workflow is still open (`invoice.status === "submitted"`).
- The amount is within a server-verified limit.
- MFA or contextual checks are sufficiently fresh.
- Owner, project, or tenant relationships match policy.

With **per-object permissions** and **ReBAC**, access on document A does not automatically spill over to document B even in the same tenant; conversely, access via a folder/group applies only if policy allows inheritance. Designs missing these conditions can introduce horizontal or cross-tenant flaws even when the role matrix looks sound.

## 10. Common vulnerabilities to prevent

| Flaw | Scenario | Prevention |
| --- | --- | --- |
| **Broken Function Level Authorization (BFLA)** | `viewer` calls unprotected `/admin/export-all` API | Check permission/action on every server endpoint |
| **Vertical privilege escalation** | User calls `role:grant` to become `tenant_admin` | Ceiling on grantable roles, actor checks, and approval workflow |
| **Mass assignment** | Client sends `isAdmin=true`, `role="owner"` in profile update payload | DTO/schema allowlist; server-managed privileged fields |
| **Role confusion** | API treats `editor` as equivalent to `admin` | Explicit per-action permission matrix |
| **Cross-tenant escalation** | Using `tenant_admin` from A on B's resources | Scope roles to the actual resource's tenant |
| **IDOR/BOLA** | User with `update` edits another user's document ID | Check permissions on exact resource, owner, and relationships |
| **Confused deputy** | Over-privileged service executes commands from unauthorized caller | Verify caller, actor, delegated scope, and target before executing |
| **Stale privilege** | Role revoked while cached `Permit` persists | Versioning/invalidation and appropriate freshness checks |
| **TOCTOU** | Membership/role changes between check and write | Transactions/locking or conditional updates and re-checks |
| **Audit bypass** | Privileged action executes via job without logging | Enforce and audit across all execution paths, including internal ones |

In particular, an endpoint like `PATCH /users/me` must never update fields such as `role`, `permissions`, `tenantId`, or `ownerId` simply because they appear in JSON. Privileged fields require **dedicated administrative endpoints** with dedicated policies; enforce a field allowlist and prevent ORMs from auto-binding arbitrary client properties.

## 11. Privilege lifecycle management and auditing

Least privilege remains sustainable only with an operational process:

1. **Granting:** permission owners define the need, scope, approver, and expiration; never grant broad roles for convenience.
2. **Usage:** PEPs enforce policy on the server; sensitive operations may require step-up or two-person approval.
3. **Monitoring:** audit who performed which action, on which tenant/resource, under which policy version, and why `Permit`/`Deny` occurred.
4. **Periodic review:** identify inactive accounts, unused admin permissions, overlapping group memberships, and overly broad service tokens.
5. **Revocation:** when duties change, a member leaves, a grant expires, or an incident occurs, revoke roles, related sessions/credentials, and invalidate cached decisions.

Audit records should include `actorId`, `subjectId` (if delegated), `action`, `resourceId`, `tenantId`, before/after roles, decision outcome, timestamp, and policy version when useful. Never log raw access tokens, secrets, or sensitive data unrelated to audit goals.

To prevent policy edits from becoming an escalation path, the **PAP** needs separate policy-editing permissions, change approval, and traceability. Anyone holding routine role-granting privileges should not automatically be allowed to edit the entire permission matrix.

## 12. Vertical least privilege test matrix

Tests must **actively attempt privilege escalation**, not merely verify that a high role succeeds:

| Test case | Expected |
| --- | --- |
| Unauthenticated call to admin API | No valid principal built; return `401` or equivalent |
| `viewer` accesses valid `document:read` | May `Permit` if resource/context match |
| `viewer` calls `document:update` | `Deny` |
| `editor` calls `member:grant-role` | `Deny` |
| `tenant_admin` in A grants `editor` to member in A with valid MFA | `Permit` per example policy |
| Same admin A grants role to member in B | `Deny` |
| Admin A requests granting `tenant_admin` via basic role API | `Deny`, routed to separate workflow |
| Admin edits their own role via non-self-change API | `Deny` |
| Admin has expired MFA | `Deny` and require step-up through authentication mechanism |
| Actor or target disabled / tenant suspended | `Deny` |
| Client sends `isAdmin` or `role` in profile payload | Server permissions unchanged; sensitive fields not updated |
| Bypass UI, call admin URL directly | Server still denies if lacking authority |
| Service acts on user's behalf without delegation rights | `Deny`, do not use service privileges to elevate caller |
| Role revoked right before write | Do not commit based on stale membership |
| Actor holds multiple roles in the same tenant | Apply deterministic role-combination rules independent of record order |
| Policy changes or role revoked after cache holds `Permit` | Cache does not continue granting beyond committed revocation window |
| Endpoint invoked via REST, RPC, and background job | All paths enforce the same or equivalent policy |

A crucial testing technique: **keep the request body identical while swapping the subject from `tenant_admin` to `editor`/`viewer`**, then **keep the subject identical while swapping the target tenant**. If any variant succeeds against policy, the system lacks vertical privilege or scope checks.

### Scenario exercises

**Scenario A.** Minh is an `editor` in tenant A, allowed to edit documents but lacking `member:grant-role`. Minh uses the browser to send `PUT /tenants/A/members/B/role` directly. Can the role be granted?

**Answer:** No. Permission to edit documents does not automatically include member management; the PEP must check the administrative action on the server.

**Scenario B.** Lan is `tenant_admin` in tenant A and `viewer` in B. Lan tries to grant the editor role to someone in B via a shared admin API. Is admin authority in A sufficient?

**Answer:** No. Roles are scoped; appropriate admin authority in **tenant B** is required, never role A.

**Scenario C.** A system allows admin A to self-grant `platform_admin` due to a flawed `rank(actor.role) >= rank(requestedRole)` check. What flaw is this?

**Answer:** Vertical privilege escalation caused by failing to restrict grantable roles and scope. Explicitly check `requestedRole`, administrative actions, approval policies, and separated permissions.

**Scenario D.** A service runs with a `super_admin` token to send notification emails and accepts `newRole` directly from the client. If the endpoint skips checking caller permissions, what happens?

**Answer:** The service can be exploited as a *confused deputy* to change roles. Grant the service only its needed scope and authenticate/authorize the caller on every admin request.

## 13. Practical checklist

- [ ] Is there an inventory of sensitive actions: granting roles, editing policies, bulk exports, changing owners, bulk deletions?
- [ ] Does each action have an independent permission **enforced on the server**?
- [ ] Are roles/assignments scoped to tenant/project/resource rather than inferring global power from a role name?
- [ ] Does the role-granting API restrict **which roles can be granted**, who may grant them, and separate admin elevation workflows?
- [ ] Is the client prevented from updating privileged fields via mass assignment?
- [ ] Are sensitive actions protected with MFA/step-up, separation of duties, expiration, and auditing where needed?
- [ ] Are decisions based on **sufficiently fresh** membership, owner, resource, and context data?
- [ ] Do service accounts, delegation, and infrastructure credentials follow least privilege?
- [ ] Have vertical escalation, cross-tenant access, object swapping, stale caches, and race conditions been tested?
- [ ] Are permissions reviewed, revoked, and policies updated through an auditable process?

## 14. Conclusion

**Vertical least privilege ensures a principal cannot perform actions of a higher privilege tier than required and approved.** This boundary applies to users, roles, service accounts, APIs, and permission-management operations themselves. It does not mean building a linear "role ladder" where higher roles do everything; it requires **explicit rules by action, resource, scope, and context**.

To prevent vertical privilege escalation, separate routine permissions from administrative privileges, protect APIs at server-side PEPs, check trusted permission sources, constrain role grants and delegation, add safeguards for sensitive actions, audit privilege changes, and test `Deny` cases thoroughly. Combined with horizontal authorization and tenant isolation, these practices uphold **least privilege** across the entire system.
