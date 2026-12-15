# Binding Users to Roles: The User–Role Assignment Relationship in RBAC

A project management application has two users: Lan belongs to the editorial team, and Minh is responsible for reviewing documents. Lan needs to create and edit drafts; Minh needs to approve before publication. Instead of storing dozens of individual permissions on each account, the system defines `editor` and `approver` roles, binds them to the appropriate permissions, and **assigns roles to the right users**.

That is the central idea of **Role-Based Access Control (RBAC)**. One user can be assigned multiple roles; one role can be assigned to multiple users. Still, "user has role" is only **one part** of an authorization decision: in a multi-tenant system, you must also check which tenant the role belongs to, whether it is currently active, which actions are in the role, and whether the specific object permits the operation.

This lesson belongs to the **RBAC Fundamentals** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. We connect the **subject – action – resource – context** model, distinguish authentication from authorization, enforce checks on the server, scope roles by tenant, combine RBAC/ABAC and object-level authorization, and cover auditing and testing for access vulnerabilities.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain **user**, **role**, **permission**, **user–role assignment (UA)**, and **permission–role assignment (PA)**.
- Represent the many-to-many relationship between users and roles with a join table; distinguish **assigned**, **active/eligible**, **session-activated** roles, and **effective permissions**.
- Design role assignments around a **tenant principal**, without bleeding roles from tenant A into tenant B.
- Identify server-side checks required when assigning or revoking roles, preventing self-escalation and abuse of administrative APIs.
- Avoid treating RBAC as sufficient for every resource: combine owner conditions, ACLs, state, tenancy, and ABAC when needed.
- Build a SQL schema, TypeScript pseudocode, and a test matrix demonstrating proper role binding and permission enforcement.

## 2. Distinguishing User, Principal, Role, and Permission

An authorization decision needs to know **who is requesting**, **what they want to do**, **on which resource**, and **in what context**. RBAC organizes permissions into roles, reducing the number of relationships that must be managed.

| Concept | Question Answered | Example |
| --- | --- | --- |
| **User / account** | Which user account is it? | `user-17` representing Lan |
| **Principal** | Which security identity is making the request? | `tp-A-17` is Lan's principal in tenant A |
| **Role** | Which business responsibility/permission group is assigned? | `editor`, `approver`, `viewer` |
| **Permission** | Which action is allowed on which resource type/scope? | `document:read`, `document:update` |
| **Assignment** | Who is assigned which role, and in what scope? | `(tp-A-17, editor, tenant-A)` |
| **Session active roles** | Which roles does the subject activate in the current session? | `{editor}` as a subset of assigned roles |
| **Authorization decision** | Should this request execute? | Lan may edit `doc-A-1` when all conditions are valid |

**Authentication** verifies credentials and establishes identity; it does not grant roles by itself. For example, a valid token for `user-17` only proves the identity has been authenticated per contract. The system must still resolve the active tenant principal and the permissions attached to that principal.

**A role is not a principal.** A user is the target assigned a role; a role represents a responsibility or permission group. You should also avoid using an email address as a role or as a sole unique key identifying users across Identity Providers.

### A Quick Example

| User | Assigned Roles | Permissions from Roles |
| --- | --- | --- |
| Lan | `editor` | `document:read`, `document:create`, `document:update` |
| Minh | `approver` | `document:read`, `document:approve` |
| Hoa | `viewer`, `exporter` | `document:read`, `document:export` |

Hoa has **two roles**. Two roles both granting `document:read` does not give the user "double permissions"; effective permissions are generally computed as a deduplicated set. However, restrictive rules such as no self-approval or no exporting confidential data must still be checked independently.

## 3. Two Core Relationships: User–Role and Role–Permission

The foundational RBAC model uses two relationships:

- **UA (User Assignment):** the relation assigning users/principals to roles.
- **PA (Permission Assignment):** the relation assigning permissions to roles.

```mermaid
flowchart LR
    U1["Lan (user-17)"] -->|"UA"| E["editor"]
    U2["Hoa (user-31)"] -->|"UA"| V["viewer"]
    U2 -->|"UA"| X["exporter"]
    U3["Minh (user-24)"] -->|"UA"| A["approver"]
    E -->|"PA"| P1["document:read"]
    E -->|"PA"| P2["document:update"]
    V -->|"PA"| P1
    X -->|"PA"| P3["document:export"]
    A -->|"PA"| P1
    A -->|"PA"| P4["document:approve"]
```

The diagram illustrates **many-to-many relationships** on both sides:

1. One user can hold multiple roles, e.g., `viewer` and `exporter`.
2. One role can be bound to multiple users, e.g., every editor in a project.
3. One role can hold multiple permissions.
4. One permission can be bound to multiple roles, e.g., `document:read` is in both `viewer` and `editor`.

### Set Representation

Given:

```text
U = {Lan, Minh, Hoa}
R = {viewer, editor, approver, exporter}
P = {document:read, document:update,
     document:approve, document:export}

UA ⊆ U × R
PA ⊆ P × R
```

In a multi-tenant application, we extend membership identifiers:

```text
UA_tenant ⊆ TenantPrincipals × Roles

An assignment:
  tenant = tenant-A
  principal = tp-A-17
  role = editor-A
```

A general formula for a principal's **candidate permissions**:

```text
AssignedRoles(principal, tenant) =
  { role | active role assignment for principal in tenant }

RolePermissions(role) =
  { permission | role defines that permission }

CandidatePermissions(principal, tenant) =
  UNION(RolePermissions(role))
  for each role in AssignedRoles(principal, tenant)
```

**Candidate permissions are not yet the final decision.** On every request, the PEP/PDP must still verify the exact action, tenant, object, state, ABAC conditions, active permissions, restrictive rules, and required obligations.

## 4. Why Not Bind Every Permission Directly to Users?

Suppose a system has 300 editors and each editor needs 15 permissions. If granted directly, administrators would have to maintain thousands of user–permission relationships. RBAC creates one place to define the `editor` role and only needs to associate eligible principals with that role.

| Direct Permission Binding | Role Binding with Role-Bound Permissions |
| --- | --- |
| Easily creates inconsistent permission lists across users doing the same job | Shared permission set is defined on the role |
| Hard to handle joiners/movers/leavers when permissions are scattered | Roles can be assigned, swapped, or revoked by function |
| Easy to leave stale permissions when duties change | Role assignments can be reviewed by function |
| Sometimes fits very specific object exceptions | Fits recurring business responsibilities |

RBAC still carries administrative overhead:

- Overly broad roles inflate privileges; e.g., `analyst` accidentally receives `billing:delete`.
- Too many narrow roles can cause **role explosion**, making the system hard to understand and review.
- Some permissions depend on owner, state, classification, or tenant; RBAC alone cannot express them all.
- Changing permissions on a role can affect **all users bound to that role**.

Therefore, design roles around **meaningful responsibilities**, apply least privilege, and combine with ABAC/object-level policies when needed rather than creating a new role for every individual document.

## 5. Assigning a Role Does Not Mean the Role Is Currently Effective

Four easily confused states should be separated:

| Layer | Meaning | Example |
| --- | --- | --- |
| **Assigned** | A role assignment relationship is recorded | Lan was assigned `editor` |
| **Eligible/current** | The assignment is currently valid in status, time window, tenant, and account | `ACTIVE` assignment, unexpired, active membership |
| **Activated** | If the app supports session role activation, the role chosen for use in the session | Lan activates `editor` without activating `billing_admin` |
| **Effective permission** | Permission allowed by policy for the specific time/action/resource | Lan may edit a `DRAFT` document she owns |

In session-based RBAC models, users can **activate a subset** of their assigned roles. Not every framework implements explicit role activation; some systems use all currently valid roles in the session. When activation is supported, enforce:

```text
ActiveRoles(session) ⊆ AssignedRoles(principal)
```

The client may request activating a role, but the server must verify the role was granted and is eligible; never accept `activeRole=admin` and treat the user as admin.

### Account and Membership Standing

An `ACTIVE` assignment has no effect if:

- The user/account is `DISABLED`.
- The tenant principal is `SUSPENDED` or `REVOKED`.
- The role itself has been disabled.
- A time-bound assignment has expired.
- The context requires stronger conditions (e.g., step-up authentication for sensitive actions).

Expiration and dynamic conditions are typically **extensions outside core RBAC** or ABAC combinations. Clearly state which conditions belong to the basic RBAC model and which are supplemental policy.

## 6. Tenant-Scoped Role Assignment: Same User, Multiple Scopes

One account may participate in multiple organizations. Example:

```text
Account: user-17 (Lan)

Tenant A:
  tenant principal: tp-A-17
  role assignments: [editor, project_member]

Tenant B:
  tenant principal: tp-B-17
  role assignments: [viewer]
```

When Lan calls:

```http
PATCH /api/tenants/tenant-B/documents/doc-B-9
Authorization: Bearer <valid-access-token>
```

The server must use **tenant B's principal and roles**, not `editor` from A. The tenant in the URL is the **requested scope**, not proof of membership. Having the same role name in two tenants does not bridge role assignments across them.

### Boundaries to Protect

1. **Authentication:** verify identity from token/session; do not infer roles from a `userId` in the body.
2. **Tenant principal lookup:** verify the account/principal has active membership in the target tenant.
3. **Role assignment lookup:** fetch only assignments belonging to the exact `tenantId` and principal.
4. **Resource lookup:** the document must belong to the right tenant with matching ACL/owner.
5. **Authorization:** the action must be in effective permissions and satisfy constraints.
6. **Enforcement:** check on the server, not merely hiding buttons on the frontend.

**Never use "the highest role the user holds in any tenant."** That is a very dangerous cross-tenant privilege escalation bug.

## 7. Business Example: What Roles Solve vs. What Policy Solves

Suppose the application has these roles:

| Role in Tenant A | Granted Permissions | Additional Restrictions |
| --- | --- | --- |
| `viewer` | `document:read` | Cannot view private objects outside ACL |
| `editor` | `document:read`, `document:create`, `document:update` | May edit only owned drafts or drafts shared with edit permission |
| `approver` | `document:read`, `document:approve` | Cannot self-approve documents they created |
| `exporter` | `document:export` | May export only permitted projects and fields |
| `tenant_admin` | `member:invite`, `role:assign_limited` | Cannot self-assign system roles or exceed grantable scope |

Lan is an `editor` and also participates in project A1. Lan wants to edit `doc-A1-5`:

```text
subject:
  tenantPrincipal = tp-A-17
  assigned roles = [editor]

action:
  document:update

resource:
  doc-A1-5, tenant A, project A1
  owner = user-17, state = DRAFT

context:
  active membership, policy version, request authentication

Decision = PERMIT only when:
  the role permits action document:update;
  principal and resource tenants match;
  project/object ACL or owner permits it;
  document is in an editable state;
  no explicit deny/obligation blocks it.
```

With the same role, if the document is `PUBLISHED` or belongs to tenant B, the outcome may be **DENY**. Never write a policy saying "editors can edit every document" unless that is genuinely a vetted business requirement.

### RBAC Does Not Replace Object-Level Authorization

```ts
// WRONG: relies only on role without checking the right document and tenant.
if (principal.roles.includes("editor")) {
  await documents.update(req.params.documentId, req.body);
}

// RIGHT DIRECTION: role is only one condition of the full check.
const permit =
  principal.tenantId === document.tenantId &&
  effectivePermissions.has("document:update") &&
  await policy.canEditSpecificDocument(principal, document);

if (!permit) throw new ForbiddenError();
```

`policy.canEditSpecificDocument` is an illustrative contract that must actually verify owner, ACL, state, classification, and related constraints. Using roles merely as a UI signal or route gate is insufficient to prevent IDOR/BOLA.

## 8. Designing a SQL Schema for User–Role Assignment

A schema may use a `tenant_principals` table to represent a user inside a tenant and a `role_assignments` join table. PostgreSQL example:

```sql
-- Assumes accounts and tenants already exist in the system.
CREATE TABLE tenant_principals (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    account_id UUID NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('ACTIVE', 'SUSPENDED', 'REVOKED')),
    entitlement_version BIGINT NOT NULL DEFAULT 1,
    UNIQUE (tenant_id, id),
    UNIQUE (tenant_id, account_id)
);

CREATE TABLE roles (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    code TEXT NOT NULL,
    display_name TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('ACTIVE', 'DISABLED')),
    UNIQUE (tenant_id, id),
    UNIQUE (tenant_id, code)
);

CREATE TABLE role_permissions (
    tenant_id UUID NOT NULL,
    role_id UUID NOT NULL,
    permission_code TEXT NOT NULL,
    PRIMARY KEY (tenant_id, role_id, permission_code),
    FOREIGN KEY (tenant_id, role_id)
      REFERENCES roles (tenant_id, id)
);

CREATE TABLE role_assignments (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    principal_id UUID NOT NULL,
    role_id UUID NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('ACTIVE', 'REVOKED')),
    granted_by_principal_id UUID NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    valid_until TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (tenant_id, principal_id, role_id),
    CHECK (valid_until IS NULL OR valid_until > valid_from),
    FOREIGN KEY (tenant_id, principal_id)
      REFERENCES tenant_principals (tenant_id, id),
    FOREIGN KEY (tenant_id, role_id)
      REFERENCES roles (tenant_id, id),
    FOREIGN KEY (tenant_id, granted_by_principal_id)
      REFERENCES tenant_principals (tenant_id, id)
);
```

**This is an illustrative model:** `FOREIGN KEY` and `UNIQUE` constraints help prevent assignments from pointing across tenants, but do not replace PEP/PDP. A real application also needs foreign keys to `accounts`/`tenants`, appropriate indexes, history/audit, account status data, and role modification rules.

In this design, `UNIQUE (tenant_id, principal_id, role_id)` maintains **one current-state record** per principal–role pair; grant/revocation history should be stored in an **immutable audit table**. If multiple distinct assignment cycles are needed, model history/intervals rather than arbitrarily dropping the constraint.

### Why Should a Role Have Both an ID and a Code?

A display name like "Editor" can change by locale. `code="editor"` is a logical identifier used in policy; `id` distinguishes the role inside a specific tenant. The name `editor` in A is not automatically equivalent to `editor` in B if their permission definitions differ. When supporting system-wide role templates, maintain explicit mapping/versioning rather than bypassing tenant binding.

## 9. Querying Roles and Permissions in the Right Scope

First, find the **currently valid roles** of the tenant principal:

```sql
SELECT DISTINCT
    r.id AS role_id,
    r.code AS role_code
FROM tenant_principals AS tp
JOIN role_assignments AS ra
  ON ra.tenant_id = tp.tenant_id
 AND ra.principal_id = tp.id
JOIN roles AS r
  ON r.tenant_id = ra.tenant_id
 AND r.id = ra.role_id
WHERE tp.tenant_id = :tenant_id
  AND tp.id = :tenant_principal_id
  AND tp.status = 'ACTIVE'
  AND ra.status = 'ACTIVE'
  AND ra.valid_from <= CURRENT_TIMESTAMP
  AND (ra.valid_until IS NULL OR ra.valid_until > CURRENT_TIMESTAMP)
  AND r.status = 'ACTIVE';
```

Note: this query assumes `tenant_principal_id` was **resolved from an authenticated identity**. Never allow a client to send an arbitrary principal ID and trust the returned roles as theirs.

### Querying Candidate Permissions

```sql
SELECT DISTINCT
    rp.permission_code
FROM tenant_principals AS tp
JOIN role_assignments AS ra
  ON ra.tenant_id = tp.tenant_id
 AND ra.principal_id = tp.id
JOIN roles AS r
  ON r.tenant_id = ra.tenant_id
 AND r.id = ra.role_id
JOIN role_permissions AS rp
  ON rp.tenant_id = r.tenant_id
 AND rp.role_id = r.id
WHERE tp.tenant_id = :tenant_id
  AND tp.id = :tenant_principal_id
  AND tp.status = 'ACTIVE'
  AND ra.status = 'ACTIVE'
  AND ra.valid_from <= CURRENT_TIMESTAMP
  AND (ra.valid_until IS NULL OR ra.valid_until > CURRENT_TIMESTAMP)
  AND r.status = 'ACTIVE';
```

The result is the set of RBAC candidate permissions at query time. **Do not treat this as a list of all objects the user can access.** For example, having `document:read` in candidate permissions does not mean `doc-private-9` is readable; the PEP must still evaluate ACL/object scope.

If role inheritance is used (senior roles inherit junior roles' permissions), the query must expand the role hierarchy with proper semantics, check for cycles/misconfigurations, and review new effective permissions. This lesson focuses on **direct user-to-role binding** and does not assume every system has a role hierarchy.

## 10. Role Assignment Must Be a Separately Authorized Action

An administrative API might look like:

```http
POST /api/tenants/tenant-A/members/tp-A-17/role-assignments
Authorization: Bearer <admin-access-token>
Content-Type: application/json

{
  "roleCode": "editor",
  "reason": "Joined project A1 editorial team"
}
```

**Having an admin role does not grant authority to assign every role.** At a minimum, verify:

1. The actor is authenticated and has an active principal in tenant A.
2. The actor is permitted to perform **`role:assign`** or an equivalent management action on the tenant/target.
3. The role to be assigned belongs to the **actor's grantable roles**; never assign higher-privileged roles via a restricted API.
4. The target principal belongs to the **exact tenant A** and is in an assignable status.
5. No self-assignment of dangerous roles or **separation of duties** violations under policy.
6. The role exists, is active, and fits the business scope.
7. If approval, a ticket, or an expiration is required, do not skip the workflow.
8. Writing the assignment, audit log, and entitlement-change event must remain consistent.

### Privilege Escalation via API Example

```http
POST /api/tenants/A/members/me/role-assignments

{"roleCode": "tenant_admin"}
```

If the backend checks only "is the caller logged in?" and inserts the assignment, any user can make themselves an admin. **This is an authorization vulnerability in the role assignment feature**, even if `tenant_admin` checks on all other endpoints are accurate.

Never let users specify `grantedBy` or `tenantId` in the request body to impersonate an administrator. Those values must come from the authenticated request principal and server-verified data.

## 11. TypeScript: Handling Role Assignments Safely

The example uses mocked services/repositories; permission checks and transactions must be implemented in a real application:

```ts
type AssignRoleInput = {
  roleCode: string;
  reason: string;
};

async function assignTenantRole(req: Request, res: Response) {
  const actor = requireAuthenticatedActor(req);
  const tenantId = parseTenantId(req.params.tenantId);
  const targetPrincipalId = parsePrincipalId(req.params.principalId);
  const input: AssignRoleInput = validateAssignRoleInput(req.body);

  const result = await db.transaction(async tx => {
    // From verified session/token, never take actor's principal from body.
    const grantingPrincipal = await tx.principals.findActiveByActor({
      tenantId,
      actorId: actor.id
    });
    if (!grantingPrincipal) throw new ForbiddenError();

    const target = await tx.principals.findOneForUpdate({
      tenantId,
      id: targetPrincipalId
    });
    const role = await tx.roles.findActiveByCode({
      tenantId,
      code: input.roleCode
    });
    if (!target || !role) throw new NotFoundError();
    if (target.status !== "ACTIVE") throw new ForbiddenError();

    // Two independent checks: authority for the admin action, and eligibility to grant this role.
    const canAssign = await policy.can(grantingPrincipal, "role:assign", {
      tenantId,
      targetPrincipalId: target.id,
      roleId: role.id
    });
    const grantable = await roleGrants.canGrant({
      grantingPrincipal,
      target,
      role,
      tenantId
    });
    if (!canAssign || !grantable) throw new ForbiddenError();

    // SoD: prohibit self-escalation and conflicting role combinations.
    await separationOfDuties.assertAssignmentAllowed({
      grantingPrincipal,
      target,
      newRole: role,
      tenantId,
      tx
    });

    const assignment = await tx.roleAssignments.activateIdempotently({
      tenantId,
      targetPrincipalId: target.id,
      roleId: role.id,
      grantedByPrincipalId: grantingPrincipal.id
    });

    await tx.principals.incrementEntitlementVersion({
      tenantId, principalId: target.id
    });

    // Audit/outbox inside the transaction; avoid fire-and-forget events.
    await tx.auditEvents.insert({
      eventType: "role_assigned",
      actorId: actor.id,
      grantedByPrincipalId: grantingPrincipal.id,
      targetPrincipalId: target.id,
      roleId: role.id,
      tenantId,
      reason: input.reason
    });
    await tx.outbox.insert({
      eventType: "entitlements_changed",
      tenantId,
      principalId: target.id
    });
    return { roleCode: role.code, status: assignment.status };
  });

  return res.status(200).json(result);
}
```

**Points requiring careful implementation:**

- `policy.can` and `roleGrants.canGrant` must be evaluated against the actor's **current entitlements**, not self-declared roles; `role:assign` alone does not grant authority to assign every role.
- `assertAssignmentAllowed` must enforce SoD against existing roles and concurrent role assignment requests. Simply reading roles and then writing without appropriate locking/serializable isolation can create a violation.
- `activateIdempotently` should handle already-active or previously revoked assignments per policy; a unique constraint avoids duplicates but does not resolve every race condition.
- Incrementing entitlement version in the example occurs even if the assignment did not change. An optimized implementation increments the version and logs a change audit only when entitlement state **actually** changes, or logs idempotent no-op attempts separately.
- Roles with sensitive permissions may require multi-party approval or MFA; the PEP must not skip required obligations.
- Events in the outbox require a durable retrying dispatcher to invalidate caches and sync external systems; do not assume a database transaction includes the message queue.

The code above is a **conceptual template**, not a complete library. In particular, add CSRF protection if the endpoint uses cookie sessions, replay protection, and appropriate rate limiting.

## 12. Revoking Roles and Updating Effective Permissions

Assigning a role is the first step; the lifecycle also requires **revocation**, **expiration**, **role definition updates**, and **periodic review**.

Example:

```http
DELETE /api/tenants/tenant-A/members/tp-A-17/role-assignments/editor
Authorization: Bearer <authorized-manager-token>
```

Revocation workflow:

1. Authenticate the actor; resolve the principal within the tenant.
2. Check the `role:revoke` action on the target and specific role.
3. Check constraints: do not self-revoke the last operational role if policy requires a special procedure, and do not delete system roles without authority.
4. Conditionally update the assignment in a transaction; record revoker, reason, and timestamp.
5. Increment the entitlement version, emit invalidation events, and handle sessions/tokens/caches per contract.
6. Verify the effective permission is no longer granted via **another role or source** if the goal is to revoke a specific action.

### Revoking One Role Does Not Always Revoke a Permission

Hoa holds both `viewer` and `editor`, and both roles contain `document:read`. If `viewer` is removed, Hoa can still read via `editor`. If the goal is "Hoa must no longer view project A1 documents," removing one role may be insufficient: review all related assignments, ACLs, groups, ABAC rules, and resource scopes.

**Never modify a shared role definition to revoke one user's permissions** if that change would affect hundreds of other users. Choose between revoking the assignment, changing the object scope/grant, or adjusting the targeted policy.

### Roles and Tokens/Caching

A token containing `roles=["editor"]` issued at 09:00 may still be valid after an administrator revokes the role at 09:02. If the PEP trusts stale claims until token expiry, revocation enforcement is delayed. Mitigations include:

- Looking up current roles/memberships in a trusted store.
- Using entitlement version/epoch with verification and cache invalidation.
- Short-lived tokens and appropriate revocation/session invalidation strategies.
- Re-evaluating permissions when background jobs execute or sensitive artifacts are downloaded.

No single technique fits every system. Define a **revocation effectiveness SLA** and test with real requests after removing a role.

## 13. Users with Multiple Roles: Union, Conflicts, and SoD

In pure RBAC without extra restrictions, candidate permissions for a multi-role user are typically obtained via the **union** of each role's permissions. Example:

```text
Roles(Hoa) = {viewer, exporter}
Permissions(viewer) = {document:read}
Permissions(exporter) = {document:export}

CandidatePermissions(Hoa) =
  {document:read, document:export}
```

However, simple union can be dangerous when two roles carry conflicting permissions. For example, someone who **creates a payment order** must not **approve that payment order** themselves:

| SoD Constraint | Example | Enforcement |
| --- | --- | --- |
| **Static SoD** | Cannot simultaneously hold `payment_creator` and `payment_approver` | Checked when assigning roles |
| **Dynamic SoD** | User may hold both roles but cannot activate both in the same session/activity | Checked at activation or at action time |
| **Object-level SoD** | Approver cannot approve a document they created | Checked via `resource.createdBy != subject.id` on every request |

In standard RBAC, static/dynamic separation of duty are advanced RBAC constraints; the document-author rule is a business constraint on the object/context requiring separate enforcement.

### Two Concurrent Requests

Suppose two administrators simultaneously assign `payment_creator` and `payment_approver` to Lan. Each request reads that the conflicting role does not yet exist and both insert successfully. The result violates static SoD even though each handler "checked."

To prevent race conditions, use transaction serialization, per-principal locking, specialized constraints, or an atomic role-granting service. **SoD is unsafe if implemented as a `SELECT` followed by an `INSERT` without proper concurrency control.**

## 14. Role Administration Also Needs RBAC/ABAC Policies

Some teams create a `tenant_admin` role and let it modify every assignment in the tenant. That may exceed operational need:

- Support admins may only be permitted to assign `viewer` and `editor`.
- Security admins may handle `approver` but require independent review to self-assign roles.
- Project A1 owners may only manage members/permissions within A1, not edit tenant-wide roles.
- Nobody in tenant A may modify roles belonging to tenant B.

You can build a **grantable role matrix**:

| Assigner Role | Grantable Roles in Same Tenant | Conditions |
| --- | --- | --- |
| `team_lead` | `viewer`, `editor` | Only projects they manage |
| `tenant_admin` | `viewer`, `editor`, `exporter` | Approval workflow for exporter if needed |
| `security_admin` | Sensitive roles per policy | Audit log, MFA/approval/SoD |
| `viewer` | None | No administrative privileges |

This table is an **illustrative policy**, not a default permission set for every application. Specify `actor–action–targetPrincipal–targetRole–tenant–resourceScope–context` in role-assignment decisions.

### Do Not Leave a Bulk Bypass Path

If the system exposes `POST /members/bulk-assign-roles`, CSV import, or HR sync, those paths must also verify scope and grantable roles; never protect only the single-role assignment endpoint. Sync services must have their own least-privileged identity, and data from external systems must be validated.

## 15. Roles in Sessions and Server-Side Enforcement

After resolving the principal and roles, requests must still be verified in the execution path:

```mermaid
flowchart TD
    A["HTTP request"] --> B["Authentication: valid identity"]
    B --> C["Resolve active tenant principal"]
    C --> D["Load current role assignments and role activation if any"]
    D --> E["Compute candidate permissions"]
    E --> F["Load resource in right tenant + object/context attributes"]
    F --> G{"PDP/PEP: sufficient permission & policy?"}
    G -- "No" --> X["DENY; no side effects"]
    G -- "Yes" --> H{"Obligations + version/state still valid?"}
    H -- "No" --> X
    H -- "Yes" --> I["Conditional server-side execution"]
    I --> J["Audit and response"]
```

An example permission-checking service:

```ts
async function updateDocument(req: Request, res: Response) {
  const actor = requireAuthenticatedActor(req);
  const tenantId = parseTenantId(req.params.tenantId);
  const documentId = parseDocumentId(req.params.documentId);
  const input = validateDocumentUpdate(req.body);

  const principal = await tenantPrincipals.resolveActive({
    tenantId,
    actorId: actor.id
  });
  if (!principal) throw new ForbiddenError();

  const permissions = await rbac.getCurrentPermissions({
    tenantId,
    principalId: principal.id
  });
  if (!permissions.has("document:update")) {
    throw new ForbiddenError();
  }

  const document = await documents.findOne({ tenantId, documentId });
  if (!document) throw new NotFoundError();

  // Object/ABAC policy is checked separately, alongside RBAC.
  const allowed = await policy.can(principal, "document:update", document);
  if (!allowed) throw new ForbiddenError();

  const updated = await documents.updateIfCurrent({
    tenantId,
    documentId,
    expectedVersion: document.version,
    expectedState: "DRAFT",
    fields: input
  });
  if (!updated) throw new ConflictError();

  await audit.recordDocumentUpdate({
    actorId: actor.id,
    tenantPrincipalId: principal.id,
    tenantId,
    documentId
  });
  return res.status(200).json({ id: updated.id, version: updated.version });
}
```

This snippet is illustrative. A real implementation must:

- Ensure `policy.can` covers owner/ACL and business conditions; **do not rely solely on action permission**.
- When state, owner, role, or grants can change during processing, use transactions/conditional updates and a re-check strategy against **TOCTOU**. `expectedVersion`/`expectedState` alone does not guarantee membership is still valid.
- Enforce mandatory obligations before returning data or committing per contract.
- Handle PDP timeouts, corrupted role store data, or invalid responses by **failing closed**, never defaulting to Allow.
- Apply the same rules to list, search, export, download, GraphQL, workers, and background tasks.

## 16. Reviewing and Auditing Role Assignments

Security teams need to know **who granted which role, to whom, in which tenant, why, when, which permissions the role held, and when it was revoked**. Illustrative event:

```json
{
  "eventType": "role_assignment_activated",
  "tenantId": "tenant-A",
  "actorPrincipalId": "tp-A-admin-1",
  "targetPrincipalId": "tp-A-17",
  "roleId": "role-A-editor",
  "roleCode": "editor",
  "reasonCode": "PROJECT_MEMBERSHIP_APPROVED",
  "assignmentVersion": 4,
  "policyVersion": "rbac-a-v12",
  "requestId": "req-e94"
}
```

Audit logs should include these event types:

| Event | Purpose |
| --- | --- |
| `role_assignment_requested` | Track grant requests and initiators |
| `role_assignment_approved` | Prove approval workflow completion |
| `role_assignment_activated` | Record when access was actually granted |
| `role_assignment_revoked` | Record who revoked and why |
| `role_permissions_changed` | Detect permission edits affecting all role holders |
| `role_assignment_denied` | Detect self-escalation or cross-tenant attempts |
| `entitlements_reconciled` | Track sync/invalidation and verify effective privileges |

Never log raw access tokens, cookies, passwords, private data, or full document contents in events. Audit logs must have restricted read access, integrity protection, and proper retention. If audit logging is a mandatory obligation, design an outbox/transaction so failures are not silently dropped when storage errors occur.

### Reviewing Roles Across the User Lifecycle

Key milestones:

1. **Joiner:** create principal/membership and assign least-privileged roles for approved duties.
2. **Mover:** when changing teams, remove old roles before or simultaneously with granting new ones per policy.
3. **Leaver:** disable principal/membership and revoke credentials/grants as required.
4. **Periodic review:** reviewers confirm roles are still needed, properly scoped, and create no SoD conflicts.
5. **Role definition change:** when adding `document:export` to `editor`, review **all existing editors** because their effective privileges expand.

**A role assignment is not a permanent certificate.** Privileges must be reviewed, updated, and revoked as business needs change.

## 17. Common Vulnerabilities When Binding Users to Roles

| Vulnerability | Scenario | Prevention |
| --- | --- | --- |
| **Mass assignment** | Client sends `roles=["admin"]` when updating profile | Exclude role fields from self-service profile endpoints; dedicated role API |
| **BFLA / missing admin authorization** | Viewer calls the role assignment API directly | Server verifies `role:assign` and grantable roles |
| **Self privilege escalation** | User assigns `tenant_admin` to themselves | SoD/self-grant policy, independent approval |
| **Cross-tenant assignment** | Admin A assigns a role to principal B | Tenant-bound lookup, composite FK, PEP |
| **Stale JWT roles** | Role is revoked yet token still carries old role | Entitlement freshness, invalidation, expiry |
| **Role name confusion** | `admin` in tenant A used in tenant B | Tenant-scoped role IDs, no global role lookup |
| **Object-level bypass** | Holding `editor` allows editing someone else's private doc | ACL/owner/state checks alongside RBAC |
| **SoD violation** | Same user assigned both creator and approver | Static/dynamic SoD, concurrency control |
| **Overprivileged template** | `viewer` accidentally contains `role:assign` after policy update | PA review and role definition testing |
| **Role explosion** | One role created per document, hard to audit | Function-based roles, ACL/ABAC for exceptions |
| **Implicit admin fallback** | Missing role defaults to `admin` so request succeeds | Deny by default; handle configuration errors properly |
| **Inherited permission leak** | Removing one role leaves permission active via another role | Verify effective permissions and provenance |
| **Confused deputy** | High-privilege worker acts on behalf of low-privilege user | Separate initiator/executor, delegated scope |
| **Unprotected bulk sync** | CSV/role import skips validation | Consistent policy across all write paths |
| **TOCTOU** | Role changes between decision and commit | Transaction/conditional enforcement as required |
| **Unauthorized role disclosure** | User reads another user's role list | Protect list/audit/role-assignment endpoints |

**Key point:** many RBAC flaws do not lie in the UA/PA formula, but in **assignment management APIs**, **identity sources**, **tenant scope**, **object checks**, or **entitlement freshness**.

## 18. User–Role Assignment Testing Matrix

Setup:

- Tenant A: Lan has `editor`, Minh has `viewer`, Hoa has `viewer` and `exporter`, administrator An has `role:assign_limited`.
- Tenant B: Lan has only `viewer`; another user B does not belong to A.
- In A there is `doc-A-draft` owned by Lan and `doc-A-private` owned by Minh; B has `doc-B-1`.
- Role `tenant_admin` is not in An's grantable list if policy allows assigning only `viewer/editor`.

| Test Case | Condition | Expected |
| --- | --- | --- |
| Valid role assignment | An assigns `editor` to member A within grantable roles | Active assignment; accurate audit, version, and invalidation |
| Single user, multiple roles | Hoa has `viewer + exporter` | Candidate permissions are unioned; no duplicate/multiplied rights |
| Single role, multiple users | Lan and another user both have `editor` | Two independent assignments, shared PA |
| Duplicate assignment | Re-assign same role to same principal | Idempotent or controlled error; no duplicate privilege |
| Unauthenticated user | Calls role assignment API without credentials | `401`, no assignment written |
| Viewer assigns role | Minh calls `role:assign` directly | Denied, no assignment created |
| Admin self-escalation | An assigns `tenant_admin` to themselves | Denied per self-grant/grantable policy |
| Assign non-grantable role | An assigns `security_admin` | Denied even though An has `role:assign_limited` |
| Non-existent role | Assigns fake role code | Does not auto-create admin role; appropriate error response |
| Target outside tenant | An replaces principal ID with tenant B user | Not assigned, no tenant B metadata leaked |
| Role outside tenant | An uses role ID belonging to tenant B | No cross-tenant role granted |
| Suspended membership | Assign role to suspended principal | Must not activate unauthorized privileges |
| Disabled account | User token still valid, account disabled | Principal receives no privileges |
| Disabled role | Assignment active yet role disabled | Produces no effective permissions |
| Expired assignment | `valid_until` has passed | Role excluded from current permissions |
| Spoofed role activation | Client picks unassigned `activeRole=admin` | Admin not activated |
| Object wrong owner | Lan edits Minh's private doc | Denied despite holding `editor` |
| Invalid state | Lan edits `PUBLISHED` doc | Denied despite `document:update` in role |
| Tenant switching | Lan calls update in tenant B | Uses only B roles, not `editor` from A |
| Role revocation | Remove `editor` from Lan | New requests lose edit rights within revocation SLA |
| Permission retained via another role | Remove Hoa's `viewer` while keeping hypothetical `editor` | Read remains; provenance report reflects source |
| Concurrent SoD | Two requests assign conflicting roles simultaneously | No state violating SoD exists |
| Role PA modification | Add `document:export` to `viewer` | Tests catch bulk permission change; requires review |
| Cross-tenant cache | Cached admin in A, request in tenant B | Must not reuse tenant A role |
| PDP/role store failure | Unable to verify assignments | Fail closed; never default to Permit |
| Bulk assignment | CSV import contains out-of-scope role/admin | Rejects unauthorized entries, never bypasses policy |
| Audit | Assign, revoke, deny, edit role definition | Accurate actor/target/tenant/role/event and no tokens |

### Automated Test Invariants

```text
Invariant 1:
  AssignedRole(user, role, tenant-A)
  does not imply AssignedRole(user, role, tenant-B).

Invariant 2:
  Inactive user/tenantPrincipal
  => zero effective roles in that tenant.

Invariant 3:
  Permission not in active roles
  => cannot ALLOW solely via RBAC.

Invariant 4:
  Role has permission, yet object/tenant/context violates policy
  => request still DENYs.

Invariant 5:
  Actor lacks authority to grant requested role
  => active assignment count does not increase from that request.
```

Do not check only HTTP `200`/`403`: assert against **assignment tables, effective permission sets, resource records, outbox events, caches, and audit logs**. An API returning `403` after inserting an assignment is still vulnerable. Also test workers, GraphQL resolvers, bulk/import endpoints, and external sync paths.

## 19. User–Role Binding Design Checklist

- [ ] Are user/account, principal, tenant principal, role, and permission clearly distinguished?
- [ ] Are **UA** and **PA** modeled as many-to-many with clear key constraints?
- [ ] Do assignment, role, and principal share the same tenant, valid status, and valid time window?
- [ ] When a user holds multiple roles, are permissions properly unioned, and is role activation strictly a subset of assignments?
- [ ] Are roles named by business responsibility, not overly broad, and free of role explosion?
- [ ] Do role assign/revoke APIs enforce a server-side PEP checking **grantable roles**, self-grant, SoD, and target scope?
- [ ] Are role IDs and tenant IDs sourced from trusted data rather than unverified request bodies?
- [ ] Are role permission edits reviewed because they affect multiple users simultaneously?
- [ ] Are RBAC permissions combined with owner/ACL, tenant, and ABAC/state checks on every protected request?
- [ ] Does role revocation handle tokens/sessions/caches/workers within the required effectiveness window?
- [ ] Do DB writes and audit/outbox updates use transactions or durable mechanisms resistant to race conditions?
- [ ] Have IDOR, cross-tenant, privilege escalation, SoD, stale roles, and bulk admin paths been tested?

## Summary

**Binding users to roles** is the first link in RBAC: the **User–Role Assignment (UA)** relation identifies which principal holds which role, while **Permission–Role Assignment (PA)** defines which permissions each role contains. One user can hold multiple roles; one role can be used by multiple users. In real systems, assignments must bind to the right **tenant principal**, remain valid, and be governed by controlled grant/revocation workflows. Finally, holding a role does not replace authorization over **subject – action – resource – context**: the PEP must still enforce **tenant, object, ABAC, and policy** checks on the server. Combining proper UA/PA, least privilege, SoD, lifecycle management, auditing, and testing establishes an RBAC foundation that stays manageable without inadvertently expanding privileges.
