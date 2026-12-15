# Cross-tenant request — Preventing requests that cross tenant boundaries

## Learning objectives

After this lesson, learners will be able to:

1. Explain **cross-tenant requests** in *multi-tenant* applications, distinguishing unauthorized cross-tenant access from a user **legitimately switching tenants**.
2. Identify risks of **cross-tenant data exposure**, **BOLA/IDOR**, wrong role scope, cross-tenant cache mixing, and trusting self-declared `tenantId` values from clients.
3. Build authorization policies based on **subject – action – resource – context** with memberships, roles/permissions, resource tenant, owner/relationships, and business state.
4. Enforce tenant isolation on the server via **PEP/PDP/PIP**, conditional queries, tenant-scoped composite foreign keys, and defense layers such as Row-Level Security (RLS) where appropriate.
5. Test REST, GraphQL, bulk, search, export, file, background job, service-to-service, and exception-delegation paths while verifying **zero side effects** when a request does not receive Permit.

## 1. What is a cross-tenant request?

A **tenant** is the organization/customer boundary a system uses to partition data and permissions. In a document management SaaS, tenant `T-A` belongs to company A and tenant `T-B` belongs to company B. Users and documents may reside in the same application infrastructure or database, yet must not access each other's data.

A **cross-tenant request** is a request involving a tenant different from the scope the actor is authorized to use in the request's context. For example, a `T-A` user sends a document ID belonging to `T-B`.

~~~text
Actor: user-minh
Active membership: (Minh, T-A, editor)
Requested action: document.update
Target resource: D-B7 (tenant = T-B)
Current authorized context: T-A

=> No valid membership/permission in T-B.
=> Must not execute update on D-B7.
~~~

**A request targeting another tenant is not always an attack.** A consultant can be a valid member of both `T-A` and `T-B`, yet each role and permission is effective **only within its assigned tenant**. If the application supports tenant switching, tenant selection, membership, and target resources must be verified on **every request** per contract.

### Distinguishing three situations

| Situation | Example | Rule |
| --- | --- | --- |
| **Unauthorized cross-tenant** | Minh only has editor in `T-A` yet calls update on a `T-B` document | Do not Permit |
| **Legitimate tenant switch** | Lan has active membership in both `T-A` and `T-B`, switches context to `T-B`, then reads permitted documents | May Permit after verifying roles/resources in `T-B` |
| **Controlled cross-tenant sharing** | Tenant `T-A` publishes a resource to partner `T-B` via a specific grant | Permit only per dedicated sharing policy, never exposing all data |

**Never conclude** that "user is logged in" or "user has the editor role somewhere" is enough. Tenant isolation is part of authorization, not a side effect of authentication.

## 2. Where do tenant boundaries sit in the permission model?

In the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module, authorization decisions depend on:

- **Subject:** who is actually calling; verified session/credentials; which memberships does the actor hold?
- **Action:** `document.read`, `document.update`, `membership.invite`, `report.export`...?
- **Resource:** which document/attachment/project/job; which tenant does it belong to?
- **Context:** verified active tenant, object state, owner, time, device, delegation...

Example:

~~~text
PERMIT document.update
  IF actor authenticated
  AND activeTenantContext == document.tenantId
  AND activeMembership(actor, document.tenantId)
  AND roleGrants(actor, document.tenantId, document.update)
  AND (document.ownerId == actor.id
       OR validProjectEditGrant(actor, document))
  AND document.status == draft

ELSE: do not execute.
~~~

In this illustrative policy, all conditions are joined by **AND**: a document in the same tenant owned by someone else can still be Denied; with the same role, an already approved document is also Denied.

### Attributes that cannot substitute for one another

| Concept | Function | Typical mistake |
| --- | --- | --- |
| `subject.id` | Authenticated identity | Trusting `userId` from JSON body |
| `membership.tenantId` | Tenant where the subject is a member | Merging roles across all tenants into one list |
| `activeTenantId` | Currently selected tenant in the request context | Treating client header as proof of permission |
| `resource.tenantId` | Tenant owning the resource per data source | Inferring from URL without checking the DB |
| `permission` | Business action the role may request | Treating `editor` in `T-A` as system-wide editor |
| `ownerId` / `projectGrant` | Permission on the specific object | Treating same tenant as read/edit all documents |
| `actorId` / `effectiveSubjectId` | Real actor and represented subject | Allowing service/impersonation to cross tenants without audit |

**Tenant scope does not make object-level policy redundant.** Tenant isolation limits "which customer"; BOLA/IDOR further requires "which object within that customer."

## 3. Common cross-tenant attack scenarios

### 3.1. Swapping object ID in the URL

~~~text
GET /api/documents/D-A1  (document belongs to T-A)
GET /api/documents/D-B7  (document belongs to T-B)
~~~

If the handler merely runs `db.findById(id)` and returns JSON to any logged-in user, the user can access `D-B7`. This is **Broken Object Level Authorization (BOLA)**; directly manipulating IDs is also known as **IDOR** in many situations.

**Cannot be fixed with hard-to-guess UUIDs**: IDs can still leak through URLs, emails, logs, notifications, export files, or share links.

### 3.2. Modifying tenant headers or body parameters

~~~http
GET /api/documents/D-B7
Authorization: Bearer <token>
X-Tenant-ID: T-B
~~~

`X-Tenant-ID`, `?tenantId=T-B`, and body `{"tenantId":"T-B"}` can be **requests to select a tenant**, yet by themselves they **do not prove** the caller belongs to `T-B`. The server must verify membership in that tenant and match the resource's real tenant.

### 3.3. Token/session containing tenant-unscoped roles

~~~json
{
  "sub": "user-minh",
  "roles": ["editor"],
  "tenantId": "T-A"
}
~~~

With a validly signed token, if middleware reads only `roles=["editor"]` and ignores `tenantId`, it can grant editor rights on `T-B`'s objects. If a token contains multiple tenant/role assignments, the engine must preserve **(tenant, role) pairs**; never collapse all roles into a system-wide `["viewer", "editor", "admin"]`.

### 3.4. Selecting the wrong tenant for a parent resource

~~~text
POST /projects/P-A1/documents/D-B7/attach
~~~

If `P-A1` belongs to `T-A` while `D-B7` belongs to `T-B`, the handler must check the real relationships of both project and document. Using the parent's tenant to implicitly cover the child or trusting a submitted `projectId` creates unauthorized cross-tenant links.

### 3.5. Caches or object storage files using tenant-less keys

A cache key `document:D-101` can return wrong data if IDs are not globally unique or cached responses are reused across actors in different tenants. A long-lived pre-signed URL can also continue serving files after permissions or tenants change.

### 3.6. Background workers using overly broad service accounts

The API may check tenant when creating an export, yet the worker runs `SELECT * FROM documents` using a DB-wide service credential and generates a file including `T-B`. This is a **confused deputy** risk: the service's technical privileges are exercised in place of the actor's business permissions.

## 4. How to establish a trusted tenant per request

A multi-tenant workflow typically has **two distinct pieces of information**:

1. **Requested/selected tenant:** the client or session indicates which tenant the user wants to work with.
2. **Actual tenant of the target resource:** determined from the database, graph/ACL, or authoritative source.

A request is allowed not because two `tenantId` strings in the header and body match; there must be a **verifiable link** among actor, tenant, and resource.

### Three core steps

~~~mermaid
flowchart TD
    A["Authenticated actor"] --> B["Desired tenant: candidate"]
    B --> C["Verify actor's active membership in that tenant"]
    C --> D["Resolve real resource: tenant, owner, status"]
    D --> E{"Candidate tenant == resource.tenantId?"}
    E -->|No| X["Do not execute"]
    E -->|Yes| F["Evaluate role/permission + object/context"]
    F --> G{"Final Permit?"}
    G -->|Yes| H["PEP executes constrained action"]
    G -->|No| X
~~~

### Difference between selected tenant and tenant claim in a token

- If a **session represents only one tenant**, the tenant can be pinned in the verified session. Any request to a resource in another tenant must be blocked or require switching tenants via an authorized flow.
- If a **user has multiple memberships**, the client may pick `T-B` as the target tenant, yet the server must verify active membership in `T-B` and determine roles **specific to `T-B`**. Never reuse roles from `T-A`.
- If a token carries only `tenantId=T-A`, direct requests to `T-B` must not become valid simply by changing a header. Switch context/credentials or use a clearly designed and verified multi-tenant mechanism.
- If the tenant ID appears in a hostname/path such as `tenant-a.example.test` or `/tenants/T-A/...`, it remains **routing/scope request data**, not proof of authorization.

### Trust source matrix

| Value | Source to use | Never trust blindly |
| --- | --- | --- |
| `actor.id` | Authentication-verified session/token | Body-declared `actorId` |
| `activeTenantId` | Session context or membership-verified candidate | Unchecked `X-Tenant-ID` header |
| `membership` | Tenant directory/DB/PIP for exact tenant | Client-sent role list |
| `document.tenantId` | Verified resource repository | URL `tenantId` as source of truth |
| `project.tenantId` | Project repository | Client claiming which tenant project belongs to |
| `grant` | Verified relationship/sharing store | `sharedWith` in caller-sent JSON |
| `now` / `policyVersion` | Trusted server/PDP/PAP | Arbitrary timestamp/version from browser |

If critical data cannot be loaded from the PIP due to timeout, **do not infer the tenant** from an ID or unchecked claim; for actions requiring Permit, fail closed.

## 5. Authentication does not replace tenant authorization

Applications must verify signature, issuer, audience, expiry, token type, and other constraints per design before reading claims; however, **a valid token does not automatically grant all permissions**.

### Roles should travel with their tenant

~~~json
{
  "sub": "user-lan",
  "memberships": [
    {
      "tenantId": "T-A",
      "roles": ["editor"]
    },
    {
      "tenantId": "T-B",
      "roles": ["viewer"]
    }
  ]
}
~~~

When Lan accesses `T-B`, the `document.update` permission from the `editor` role in `T-A` **must not apply**. A multi-membership token may be a stale snapshot; the system still needs freshness/revocation policies appropriate to the action.

**Never grant permissions using** `actor.roles.includes("editor")` **if roles were merged from multiple tenants.** Checks must follow `hasPermission(actor, tenantOfResource, action)` and ensure the assignment is active.

### Legitimate tenant switching

An organization-selector UX can work as follows:

1. User signs in with personal identity.
2. UI lists tenants where the user holds active membership, fetched from the server.
3. User chooses `T-B`.
4. Server verifies membership and creates/contextualizes the new tenant via a trusted session/credential mechanism.
5. Every subsequent API request compares the tenant context against the resource tenant and role assignments.
6. When switching to `T-A`, context is replaced; `T-B` responses/caches are not reused for `T-A`.

Having both memberships only makes switching tenants **possible**; it does not let an API mix data from both organizations into one response without a dedicated cross-tenant policy.

## 6. Tenant isolation policy combining RBAC, ABAC, and object-level rules

Consider a document application with:

- `viewer`: `document.read` permission.
- `editor`: `document.read` and `document.update` permissions.
- `approver`: `document.read` and `document.approve` permissions.

Illustrative policy:

~~~text
PERMIT document.read IF
  authenticated(actor)
  AND verifiedActiveTenant == document.tenantId
  AND activeMembership(actor, document.tenantId)
  AND roleGrants(actor, document.tenantId, document.read)
  AND (document.classification == normal
       OR document.ownerId == actor.id)

PERMIT document.update IF
  authenticated(actor)
  AND verifiedActiveTenant == document.tenantId
  AND activeMembership(actor, document.tenantId)
  AND roleGrants(actor, document.tenantId, document.update)
  AND document.ownerId == actor.id
  AND document.status == draft

PERMIT document.approve IF
  authenticated(actor)
  AND verifiedActiveTenant == document.tenantId
  AND activeMembership(actor, document.tenantId)
  AND roleGrants(actor, document.tenantId, document.approve)
  AND document.status == pending
  AND document.createdBy != actor.id

ELSE: do not execute.
~~~

**The tenant guard is a common condition** that must apply before owner, project grant, or role branches. Do not write:

~~~text
WRONG:
  hasRole(actor, editor)
  OR document.ownerId == actor.id
  OR document.tenantId == selectedTenant
~~~

That expression can allow access on **any single condition**, bypassing the remaining checks. Tenant isolation, authentication, and mandatory constraints must be combined in the final policy.

### Owner does not override tenant

Suppose an older document has `ownerId=Minh`, yet was validly transferred to `T-B` while Minh no longer holds membership in `T-B`. The policy must still deny. Matching `ownerId` does not automatically grant tenant rights.

### Tenant admin is not superadmin

The `tenant_admin` role is meaningful **only within its assigned tenant**. It does not grant reads on another customer's restricted records, cannot create/modify system-wide tenants, and cannot assign roles exceeding delegated tenant privileges.

## 7. PEP – PDP – PIP flow for a cross-tenant request

~~~mermaid
sequenceDiagram
    participant U as Client
    participant E as API / PEP
    participant I as Identity/Membership PIP
    participant R as Resource DB
    participant D as PDP
    U->>E: PATCH /documents/D-B7 (tenant candidate T-A)
    E->>E: Authenticate actor, determine canonical action
    E->>I: Verify active tenant context and membership
    I-->>E: Actor active in T-A, role editor
    E->>R: Resolve D-B7
    R-->>E: D-B7 belongs to T-B, different owner
    E->>D: subject/action/resource/context
    D-->>E: Deny due to tenant mismatch
    E-->>U: Do not execute, safe error
~~~

**Some systems should filter resources by tenant on the very first query**, instead of resolving an unscoped ID and comparing afterward; that also limits data exposure in logs/traces. If checking tenant after resolution for complex policies, never serialize or send data to side effects before Permit.

### PEP and PDP must agree on scope

A `Permit` result applies only to the **actor, action, resource, tenant, and context** evaluated by the PDP. The PEP must never take a `Permit` for `document.read` on `D-A1` to update `D-B7` or export all of `T-B`.

If the PDP returns `Deny`, `NotApplicable`, `Indeterminate`, or a network error, there is no basis for execution. If obligations exist such as auditing, masking, step-up, or independent approval, the PEP must fulfill them before running the action.

## 8. SQL: designing schemas with tenant boundaries

The application layer must enforce authorization, yet the schema can add barriers preventing cross-tenant links.

Simple PostgreSQL schema example:

~~~sql
CREATE TABLE tenant_memberships (
    user_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('active', 'suspended')),
    PRIMARY KEY (user_id, tenant_id)
);

CREATE TABLE documents (
    id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    owner_id TEXT NOT NULL,
    status TEXT NOT NULL,
    classification TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (owner_id, tenant_id)
      REFERENCES tenant_memberships(user_id, tenant_id)
);

CREATE TABLE projects (
    tenant_id TEXT NOT NULL,
    id TEXT NOT NULL,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE project_documents (
    tenant_id TEXT NOT NULL,
    project_id TEXT NOT NULL,
    document_id TEXT NOT NULL,
    PRIMARY KEY (tenant_id, project_id, document_id),
    FOREIGN KEY (tenant_id, project_id)
      REFERENCES projects(tenant_id, id),
    FOREIGN KEY (tenant_id, document_id)
      REFERENCES documents(tenant_id, id)
);
~~~

**Composite primary keys `(tenant_id, id)`** maintain consistency when resource IDs can overlap across tenants. **Composite foreign keys** on `project_documents` prevent linking a `T-A` project to a `T-B` document through a single tenant row.

Points to note:

- A foreign key to memberships **does not ensure** membership is `active`; runtime policy checks are still needed.
- `owner_id` may belong to a suspended user or someone who left the organization; a valid owner-change workflow is needed instead of unintentionally cascading deletes on all data.
- Tenant ID can be designed as immutable for ordinary updates; legitimate tenant transfers require a **dedicated migration workflow**, disallowing client PATCHes to `tenantId`.
- Some resources are **global/shared** by business design: they need explicit ownership and grant models rather than arbitrarily setting `tenant_id=NULL` and skipping checks.

### Correct query: both ID and tenant in WHERE

~~~sql
SELECT d.id, d.tenant_id, d.owner_id, d.status
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.user_id = :authenticated_actor_id
 AND m.tenant_id = d.tenant_id
 AND m.status = 'active'
WHERE d.id = :document_id
  AND d.tenant_id = :verified_active_tenant_id;
~~~

Returning zero rows may mean non-existent, different tenant, or missing membership; the client does not necessarily need to know which reason applied.

**This query checks only tenant boundary and membership**; it does not prove the actor has `document.read` permission or object-level access. The PEP/PDP must still apply action and resource rules.

### Typical flawed queries

~~~sql
-- WRONG: searches only by ID, ignoring resource tenant.
SELECT * FROM documents
WHERE id = :document_id;

-- WRONG: checks whether user has editor role in any tenant.
SELECT 1 FROM tenant_role_assignments
WHERE user_id = :authenticated_actor_id
  AND role_id = 'editor';

-- WRONG: filters by unverified client-supplied tenant.
SELECT * FROM documents
WHERE tenant_id = :unverified_client_tenant_id;
~~~

With composite primary keys, a tenant-less query can even return **multiple rows with colliding IDs**, causing code to pick another tenant's record by mistake. Never use `LIMIT 1` to hide scope design bugs.

## 9. Tenant-scoped roles and permissions in SQL

~~~sql
CREATE TABLE roles (
    role_id TEXT PRIMARY KEY,
    description TEXT NOT NULL
);

CREATE TABLE role_permissions (
    role_id TEXT NOT NULL REFERENCES roles(role_id),
    permission_id TEXT NOT NULL,
    PRIMARY KEY (role_id, permission_id)
);

CREATE TABLE tenant_role_assignments (
    user_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    role_id TEXT NOT NULL REFERENCES roles(role_id),
    expires_at TIMESTAMPTZ,
    PRIMARY KEY (user_id, tenant_id, role_id),
    FOREIGN KEY (user_id, tenant_id)
      REFERENCES tenant_memberships(user_id, tenant_id)
);
~~~

To check an actor's role/permission in the **resource's tenant**:

~~~sql
SELECT 1
FROM tenant_memberships AS m
JOIN tenant_role_assignments AS a
  ON a.user_id = m.user_id
 AND a.tenant_id = m.tenant_id
JOIN role_permissions AS rp
  ON rp.role_id = a.role_id
WHERE m.user_id = :authenticated_actor_id
  AND m.tenant_id = :verified_resource_tenant_id
  AND m.status = 'active'
  AND (a.expires_at IS NULL OR a.expires_at > CURRENT_TIMESTAMP)
  AND rp.permission_id = :canonical_action
LIMIT 1;
~~~

Here, `:verified_resource_tenant_id` must come from resolved resource/target data, not a self-declared field. This query still does not verify owner, status, or other obligations.

## 10. Conditional enforcement to prevent TOCTOU

A race can occur even when the PDP correctly returns Permit at T1:

~~~text
T1: Minh is active editor in T-A, owner of D-A1, status draft.
T2: Minh's membership is suspended or document ownership transfers.
T3: Handler runs UPDATE based on the stale Permit decision from T1.
=> Without guards on UPDATE, data may be modified without authorization.
~~~

A typical conditional update:

~~~sql
UPDATE documents AS d
SET status = 'reviewed',
    version = version + 1
WHERE d.id = :document_id
  AND d.tenant_id = :verified_active_tenant_id
  AND d.owner_id = :authenticated_actor_id
  AND d.status = 'draft'
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    JOIN tenant_role_assignments AS a
      ON a.user_id = m.user_id
     AND a.tenant_id = m.tenant_id
    JOIN role_permissions AS rp
      ON rp.role_id = a.role_id
    WHERE m.user_id = :authenticated_actor_id
      AND m.tenant_id = d.tenant_id
      AND m.status = 'active'
      AND (a.expires_at IS NULL OR a.expires_at > CURRENT_TIMESTAMP)
      AND rp.permission_id = 'document.markReviewed'
  )
RETURNING d.tenant_id, d.id, d.version;
~~~

This uses the illustrative action **`document.markReviewed`**; if an application lacks this action, define the permission and rules before implementing. Never use this SQL statement to replace all PEP checks: action decisions, context, audit logs, and other business constraints are still required.

**If 0 rows are updated, never report success.** A conditional SQL statement alone does not resolve every race if role/tenant mappings change in another database or transaction. Design appropriate isolation levels, locking, optimistic versions, or consistency mechanisms matching permission-revocation requirements.

### Disallow PATCHing tenant or owner via generic endpoints

~~~json
{
  "title": "New document",
  "tenantId": "T-B",
  "ownerId": "user-attacker",
  "status": "approved"
}
~~~

If the backend executes `db.update({ data: request.body })`, the actor can cross tenants via **mass assignment**. Content-editing endpoints must accept only **allowlisted fields**, while transferring ownership, status, or tenant requires dedicated actions with corresponding policies, approvals, and audits.

## 11. Row-Level Security (RLS): database-layer defense

With PostgreSQL, **RLS** can help restrict rows by tenant. This is **defense in depth**, not a replacement for business authorization in the API.

Illustrative pattern:

~~~sql
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;

CREATE POLICY documents_tenant_policy
ON documents
USING (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')
);

CREATE POLICY documents_tenant_insert_policy
ON documents
FOR INSERT
WITH CHECK (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')
);
~~~

For policies applying across commands, `USING` restricts which rows can be seen/modified/deleted; `WITH CHECK` governs newly created rows or post-update values depending on the command/policy. **Check the combined effect of multiple permissive/restrictive policies**, as they can produce a broader permitted set than intended.

### Four critical warnings about RLS

1. `app.tenant_id` must be set from a **verified tenant context** by trusted server code **within the current transaction/connection**; never take a raw client header and `SET` it without verifying membership.
2. Using `SET LOCAL` or an equivalent transaction-scoped mechanism reduces the risk of **tenant context leaking between two requests via a connection pool**. Transactions and poolers must be configured compatibly.
3. Privileged DB roles, table owners, or roles with `BYPASSRLS` may bypass policies depending on configuration; `FORCE ROW LEVEL SECURITY` affects table owners, yet **does not force superuser/`BYPASSRLS`** to obey RLS. Use a least-privilege application role.
4. Tenant RLS **does not check owner/role/permission/action**. A user in the same tenant may still not be allowed to read or edit every row.

If the tenant setting is missing or invalid, the policy should **match zero rows** rather than opening the entire table. Tests must cover transactions **with unset tenant**, altered tenant, pool reuse, and bypass roles.

## 12. TypeScript: illustrative tenant-scoped policy

This example uses tenant-bound role assignments and server-loaded resources. The decision function is written framework-agnostically for easy testing.

~~~ts
type Action = "document.read" | "document.update";
type Role = "viewer" | "editor";

type Actor = {
  id: string;
  authenticated: boolean;
};

type Membership = {
  userId: string;
  tenantId: string;
  active: boolean;
  roles: readonly Role[];
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  classification: "normal" | "restricted";
  status: "draft" | "approved";
  version: number;
};

type VerifiedContext = {
  activeTenantId: string;
};

type Decision =
  | { effect: "Permit"; ruleId: string }
  | { effect: "Deny"; reasonCode: string };

const ROLE_ACTIONS: Readonly<Record<Role, readonly Action[]>> = {
  viewer: ["document.read"],
  editor: ["document.read", "document.update"]
};

function decideDocumentRequest(input: {
  actor: Actor;
  action: string;
  resource: Document;
  membership: Membership | null;
  context: VerifiedContext;
}): Decision {
  const { actor, action, resource, membership, context } = input;
  const deny = (reasonCode: string): Decision => ({
    effect: "Deny", reasonCode
  });

  if (!actor.authenticated) return deny("UNAUTHENTICATED");
  if (context.activeTenantId !== resource.tenantId) {
    return deny("TENANT_CONTEXT_MISMATCH");
  }
  if (!membership ||
      !membership.active ||
      membership.userId !== actor.id ||
      membership.tenantId !== resource.tenantId) {
    return deny("NO_ACTIVE_MEMBERSHIP_IN_RESOURCE_TENANT");
  }

  if (action !== "document.read" && action !== "document.update") {
    return deny("ACTION_NOT_SUPPORTED");
  }

  if (!membership.roles.some(role =>
        ROLE_ACTIONS[role]?.includes(action) === true)) {
    return deny("MISSING_ROLE_PERMISSION");
  }

  if (action === "document.read") {
    if (resource.classification !== "normal" &&
        resource.ownerId !== actor.id) {
      return deny("RESTRICTED_NOT_OWNER");
    }
    return { effect: "Permit", ruleId: "tenant-read.v1" };
  }

  if (action === "document.update") {
    if (resource.ownerId !== actor.id) return deny("NOT_OWNER");
    if (resource.status !== "draft") return deny("NOT_DRAFT");
    return { effect: "Permit", ruleId: "tenant-update-owned.v1" };
  }

  return deny("NO_EXPLICIT_ALLOW");
}
~~~

**Prerequisite:** `VerifiedContext` must be constructed only after the server verifies the selected tenant, session, and membership. TypeScript cannot prove an object came from a trusted source. If a caller can invoke this function with `activeTenantId="T-B"` picked by the browser without middleware verifying membership, the architecture is already broken at the boundary before the function.

Role permissions in code are static examples. Production systems may read catalogs/role mappings from a policy service, while still ensuring **one tenant's roles are never used in another tenant**.

## 13. Server-side handler: resolving resources within a tenant

~~~ts
async function updateDocument(request: Request, documentId: string) {
  // auth, membershipService, db, audit, response are illustrative APIs.
  const actor = await requireAuthenticatedActor(request);

  // Server verifies selected context: from session or membership-checked
  // candidate tenant, never trusting raw headers.
  const activeTenantId = await resolveVerifiedActiveTenant({
    actorId: actor.id,
    request
  });

  let document: Document | null;
  let membership: Membership | null;
  try {
    // Tenant-scoped lookup: only IDs within the tenant can be resolved.
    document = await db.findDocumentInTenant({
      id: documentId,
      tenantId: activeTenantId
    });
    if (!document) return notFound();

    membership = await membershipService.loadMembership({
      actorId: actor.id,
      tenantId: activeTenantId
    });
  } catch {
    return serviceUnavailable();
  }

  const decision = decideDocumentRequest({
    actor: { id: actor.id, authenticated: true },
    action: "document.update", // Action from server-side route/command.
    resource: document,
    membership,
    context: { activeTenantId }
  });

  await auditAuthorizationDecision({
    actorId: actor.id,
    action: "document.update",
    tenantId: activeTenantId,
    documentId,
    decision
  });

  if (decision.effect !== "Permit") return forbidden();

  // Content field allowlist; disallow changing tenant/owner/status.
  const changes = validateEditableContentFields(await request.json());
  const updated = await db.updateOwnedDraftConditionally({
    id: document.id,
    tenantId: activeTenantId,
    actorId: actor.id,
    expectedVersion: document.version,
    changes
  });

  if (!updated) return conflictOrNotFound();
  return ok(toAuthorizedDocumentView(updated));
}
~~~

This handler is **TypeScript pseudocode**, not a drop-in runtime SDK. In production:

- If `resolveVerifiedActiveTenant` or authentication fails, stop immediately. All PIP/PDP errors must fail closed.
- `findDocumentInTenant` must actually execute `WHERE tenant_id = verifiedTenantId`, not compare in application code after fetching across tenants.
- `updateOwnedDraftConditionally` must hold tenant, owner, status, version, and still-valid permissions at the point of write under a consistency mechanism.
- `toAuthorizedDocumentView` must enforce field-level policies and omit unauthorized confidential data.
- If auditing is a mandatory obligation, audit failures must block the action or be handled via a safe transaction/outbox.

When a user is not permitted to see `T-B`'s documents, returning `404` on a scoped lookup can help avoid disclosing existence. Never send specific messages like "D-B7 belongs to another organization" to an unauthorized caller.

## 14. Pagination, search, reports, aggregates, and exports

Tenant isolation must apply directly **to the row set**, not after fetching data and filtering on the frontend.

### Tenant-scoped list query

~~~sql
SELECT d.id, d.status, d.classification
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.user_id = :authenticated_actor_id
 AND m.tenant_id = d.tenant_id
 AND m.status = 'active'
WHERE d.tenant_id = :verified_active_tenant_id
  AND d.classification = 'normal'
ORDER BY d.id
LIMIT :page_size OFFSET :offset;
~~~

This query illustrates a `normal` read policy; it **does not yet check `document.read` permission**, ownership, or other field rules. In systems with sharing, apply object predicates equivalent to the final policy inside the query.

### Never count before filtering by tenant

~~~text
WRONG:
  countAllDocuments()
  listAllDocuments()
  filterByTenantAndRoleInBrowser()

RIGHT:
  verify actor/tenant/permission;
  query with tenant/object scope;
  compute count, sort, pagination, and response over permitted set.
~~~

If a `/search` endpoint filters across the whole database or autocomplete suggests `T-B` project names, a `T-A` user can infer data without loading documents directly. Therefore **filters, sorts, facets, counts, snippets, and aggregates** must all be tenant-scoped before returning results.

### Export is a separate function

The `document.read` permission does not necessarily grant `report.export`. A CSV/PDF file can hold bulk data or sensitive fields:

1. Check `report.export` within the verified tenant.
2. Constrain row sets by tenant/object scope; never run DB-wide queries.
3. Apply field-level policy to each column.
4. Record actor, tenant, scope, expiration, and policy version in the job.
5. Verify permission to download the output at the download endpoint.

Do not let filenames, errors, metadata, previews, or public caches leak another tenant's data.

## 15. Parent–child, foreign keys, and cross-tenant relationships

A request may carry multiple IDs:

~~~text
POST /tenants/T-A/projects/P-11/documents
Body: { "documentId": "D-B7" }
~~~

If project `P-11` belongs to `T-A` and `D-B7` belongs to `T-B`, the server must **resolve and compare the tenants of both**. Never attach a child to a parent merely because the user has permission on the parent.

### Composite keys and proper joins

~~~sql
SELECT d.id, p.id AS project_id
FROM documents AS d
JOIN project_documents AS pd
  ON pd.tenant_id = d.tenant_id
 AND pd.document_id = d.id
JOIN projects AS p
  ON p.tenant_id = pd.tenant_id
 AND p.id = pd.project_id
WHERE d.tenant_id = :verified_active_tenant_id
  AND d.id = :document_id
  AND p.id = :project_id;
~~~

Joining solely on `id` without `tenant_id` can accidentally pair two rows with colliding IDs from different tenants. This is a common bug when IDs are unique only **within each tenant**.

### Attachments and object storage

An attachment may have an identifier separate from its document:

- Verify which **real document** the attachment belongs to.
- Check which tenant the document belongs to and the subject's policy on the document/attachment.
- Never trust a client-sent `documentId` paired with `attachmentId` without verifying the link.
- Object storage keys may carry a tenant prefix, yet **prefixes/paths are not authorization policies**.
- Signed URLs need appropriate expiration and scope; a policy is needed for when permissions are revoked after a URL is issued.

## 16. Cache, search index, and queue: tenant context must propagate accurately

### Cache partitioning

A cache key like `document:D-101` lacks required context:

~~~text
Insufficient:
  document:D-101
  roles:user-minh
  response:/api/dashboard

Better scoped examples:
  tenant:T-A:document:D-101
  tenant:T-A:user:user-minh:action:document.read:policy:v4
~~~

Even with a tenant-scoped cache key, responses may still depend on **owner, field visibility, role, context, and policy version**. Never cache full responses containing sensitive fields and reuse them for another viewer or tenant. Sensitive decisions need appropriate TTL/invalidation, especially after revocation.

### Search index

If an indexer places all tenants' documents into a shared index, queries must filter by trusted tenant and object policies. Never rely on filters sent by the browser; the server-side search adapter must enforce verified filters, including autocomplete, facets, and highlights.

### Queues and workers

A job payload should hold validated data as **execution lookup context**, never replacing authorization:

~~~json
{
  "jobType": "report.export",
  "requestId": "req-301",
  "requestedBy": "user-lan",
  "verifiedTenantId": "T-A",
  "requestedResourceScope": {
    "projectId": "P-11"
  },
  "policyVersion": "authz-v4",
  "createdAt": "2026-11-28T10:00:00Z"
}
~~~

The worker must protect the integrity of the job source/queue, tenant scope, permissions, and resource set; policy determines **when to re-evaluate** if the actor changes roles or has membership revoked. A job pushed directly onto a queue by a client with a forged `verifiedTenantId` must never be trusted.

**Service credentials may have technical rights to run batches, not authority to act on behalf of all tenants.** If a job performs legitimate cross-tenant administrative work, it requires its own identity, scope, and policy.

## 17. Controlled cross-tenant resource sharing

Sometimes businesses want a partner in another tenant to view a document. Never implement this as:

~~~text
if (document.shared) {
  return Permit; // WRONG: missing subject/tenant/action/expiry.
}
~~~

Instead, use a **cross-tenant sharing grant** or shared resource model with explicit rules:

~~~json
{
  "grantId": "share-701",
  "sourceTenantId": "T-A",
  "resourceId": "D-A9",
  "recipientTenantId": "T-B",
  "recipientSubjectId": "user-hoa",
  "allowedActions": ["document.read"],
  "allowedFields": ["title", "summary"],
  "expiresAt": "2026-12-05T00:00:00Z",
  "status": "active"
}
~~~

A sharing policy must check:

1. The grant was created by an actor with `document.share` in the source tenant and approved per process.
2. The resource still belongs to the declared **sourceTenant**, exists, and allows sharing.
3. The recipient belongs to the right **recipientTenant** and holds valid identity/credentials.
4. **Action**, fields, scope, expiration, and revocation status are all valid.
5. No other documents of the source tenant can be accessed or inferred.
6. Reads/exports are audited with the real actor, source tenant, and recipient tenant.

**Never treat normal membership in the recipient tenant as proof of access to the entire source tenant.** This is an **explicitly defined exception policy**; it does not change default tenant isolation.

### Risks when copying data to the recipient tenant

Sharing via a **grant to the source resource** differs from **copying data**:

- A grant can be revoked relatively directly at the source (though caches/signed URLs must be managed).
- A copy living inside the recipient tenant has its own lifecycle, retention, permissions, and revocation mechanism.
- Decide which sensitive data may be copied and who is responsible for deleting/restricting copies.

Never label both approaches "sharing" without specifying ownership and audit models.

## 18. Service-to-service, impersonation, and break-glass

### Internal APIs still need tenant authorization

An internal service may have valid mTLS or a service token yet call:

~~~text
GET /internal/tenants/T-B/documents/D-B7
~~~

Service authentication only proves **which service** is calling. The service must also be authorized to access tenant `T-B` and the corresponding action/resource. When acting on behalf of a user, keep **actor/service principal** and **effective subject** distinct; never turn a system-wide service role into user data permissions.

### Impersonation and customer support

Support staff may need to inspect an issue in a customer's tenant. That permission needs a dedicated policy, such as:

- Valid, approved support ticket.
- Least-privilege tenant/resource/action scope.
- Clear expiration and step-up authentication if needed.
- Auditing of the real support staff member, represented subject, and ticket.
- Blocking sensitive data downloads/exports unless specifically granted.

Never let users modify `X-Impersonate-User` or `X-Tenant-ID` to become admin of another tenant.

### Break-glass does not mean dropping all guards

Emergency access may be needed for incident recovery, yet requires **explicit authorization grounds**, TTL, reason, logging/approval, monitoring, and action limits. A string-checked `isSuperAdmin` flag is not enough.

## 19. HTTP responses, information disclosure, and auditing

### Should you return 403 or 404?

| Case | Typical response | What needs protection? |
| --- | --- | --- |
| Unauthenticated | `401` | Do not read/write resource |
| Authenticated, not in tenant | `403` or `404` | Do not disclose unauthorized document/owner/tenant |
| Resource does not exist | `404` | Do not expose other information |
| Membership/PDP/PIP error | `503` or appropriate code | Do not allow action without Permit |
| Permit yet resource/version changed | `409` or safe response | Do not write violating conditions |

An application may **return 404 for Denied resources** to avoid distinguishing "does not exist" from "exists in another tenant." Apply this consistently, without accidentally leaking via response times, counts, messages, custom error codes, or public audit endpoints.

### Auditing a cross-tenant attempt

~~~json
{
  "event": "authorization.tenant_boundary",
  "requestId": "req-401",
  "actorId": "user-minh",
  "action": "document.update",
  "verifiedActiveTenantId": "T-A",
  "resourceId": "D-B7",
  "decision": "Deny",
  "reasonCode": "TENANT_CONTEXT_MISMATCH",
  "policyVersion": "authz-v4",
  "executionOutcome": "NotExecuted",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

In internal logs, the verified resource tenant may be recorded according to auditor access levels; **never send another tenant's details in responses to unauthorized callers**. Do not log tokens, cookies, secret keys, or full document contents.

### Useful metrics

- Denies due to tenant mismatch by endpoint/action, aggregated to avoid data leaks.
- Number of responses/queries lacking tenant filters caught in tests or instrumentation.
- Counts of stale membership usage, cross-tenant cache hits, or wrong context.
- PDP/PIP error rate and affected tenants.
- Rate of out-of-scope jobs/exports caught before commit.
- **Zero updates, files, queue events, or returned data without a valid Permit.**

## 20. Cross-tenant request test matrix

### Dataset

- Minh: active `editor` membership in `T-A`, no membership in `T-B`.
- Lan: active `editor` in `T-A` and active `viewer` in `T-B`.
- Hoa: active `editor` in `T-B`.
- Binh: active `tenant_admin` in `T-B`, not in `T-A`.
- `D-A1`: tenant `T-A`, owner Minh, `draft`, `normal`.
- `D-A2`: tenant `T-A`, owner Lan, `draft`, `restricted`.
- `D-B1`: tenant `T-B`, owner Hoa, `draft`, `normal`.
- `D-B2`: tenant `T-B`, owner Lan, `approved`, `normal`.
- No cross-tenant sharing grants, unless explicitly specified by a test.

| Request | Expected | Explanation |
| --- | --- | --- |
| Minh reads `D-A1` with active tenant `T-A` | **Permit** | Role/tenant/object match example policy |
| Minh edits `D-A1` | **Permit** | Editor/owner/draft in `T-A` |
| Minh edits `D-B1` | **Deny** | No membership in `T-B` |
| Minh sends `X-Tenant-ID=T-B` and edits `D-B1` | **Deny** | Header does not grant membership |
| Minh sends body `tenantId=T-A` with ID `D-B1` | **Deny** | Actual resource tenant mismatches |
| Lan reads `D-B2` after legitimate switch to `T-B` | **Permit** | Active viewer in `T-B`, normal |
| Lan edits `D-B2` with active tenant `T-B` | **Deny** | Viewer `T-B` lacks update permission; document approved |
| Lan uses `T-A` editor role to edit `D-B2` | **Deny** | Must not merge roles across tenants |
| Lan reads `D-A2` with active tenant `T-B` | **Deny** | Tenant context mismatch, despite Lan's `T-A` membership |
| Lan legitimately switches context to `T-A` then reads `D-A2` | **Permit** per restricted owner rule | Active `T-A`, owner Lan |
| Binh, `T-B` tenant admin, reads `D-A1` | **Deny** | Admin does not cross tenants |
| Hoa attempts to add `D-A1` to a `T-B` project | **Deny** | Cross-tenant parent–child |
| Viewer calls export with only read permission | **Deny** | Export is a separate action |
| PDP/PIP timeout | **Do not execute** | Fail closed |
| Actor working in `T-A` receives cached `T-B` response | **Must not leak** | Cache partitioning/binding |
| Queue job has forged `verifiedTenantId=T-B` | **Must not trust** | Job source/integrity must be verified |
| Resource changes tenant/owner after Permit | **No unauthorized commit** | Transaction/conditional update |

### TypeScript unit tests with `node:test`

Assume `decideDocumentRequest` and types from Section 12 exist in the project:

~~~ts
import test from "node:test";
import assert from "node:assert/strict";

const minh: Actor = { id: "minh", authenticated: true };
const editorA: Membership = {
  userId: "minh",
  tenantId: "T-A",
  active: true,
  roles: ["editor"]
};
const docA: Document = {
  id: "D-A1",
  tenantId: "T-A",
  ownerId: "minh",
  classification: "normal",
  status: "draft",
  version: 1
};
const docB: Document = {
  ...docA,
  id: "D-B1",
  tenantId: "T-B",
  ownerId: "hoa"
};

function effect(input: {
  actor?: Actor;
  action?: string;
  resource?: Document;
  membership?: Membership | null;
  activeTenantId?: string;
} = {}) {
  return decideDocumentRequest({
    actor: input.actor ?? minh,
    action: input.action ?? "document.update",
    resource: input.resource ?? docA,
    membership: input.membership === undefined
      ? editorA : input.membership,
    context: { activeTenantId: input.activeTenantId ?? "T-A" }
  }).effect;
}

test("active editor/owner in right tenant can update draft", () => {
  assert.equal(effect(), "Permit");
});

test("resource ID belonging to another tenant is always denied", () => {
  assert.equal(effect({ resource: docB }), "Deny");
});

test("changing selected tenant without changing membership grants no permission", () => {
  assert.equal(effect({
    resource: docB,
    activeTenantId: "T-B"
  }), "Deny");
});

test("editor role of tenant A has no effect in tenant B", () => {
  assert.equal(effect({
    resource: { ...docB, ownerId: "minh" },
    activeTenantId: "T-B"
  }), "Deny");
});

test("valid viewer in tenant B can read but not edit", () => {
  const actor: Actor = { id: "lan", authenticated: true };
  const viewerB: Membership = {
    userId: "lan", tenantId: "T-B",
    active: true, roles: ["viewer"]
  };
  const data = { ...docB, ownerId: "lan" };

  assert.equal(effect({
    actor, action: "document.read",
    resource: data, membership: viewerB,
    activeTenantId: "T-B"
  }), "Permit");
  assert.equal(effect({
    actor, action: "document.update",
    resource: data, membership: viewerB,
    activeTenantId: "T-B"
  }), "Deny");
});

test("suspended membership, wrong user, or undefined action", () => {
  assert.equal(effect({
    membership: { ...editorA, active: false }
  }), "Deny");
  assert.equal(effect({
    membership: { ...editorA, userId: "attacker" }
  }), "Deny");
  assert.equal(effect({ action: "document.export" }), "Deny");
});

test("right role/tenant yet not owner cannot update", () => {
  assert.equal(effect({
    resource: { ...docA, ownerId: "lan" }
  }), "Deny");
});
~~~

Unit tests evaluate only **policy**; they do not prove the real API loads the right tenant from the DB. Integration/e2e tests are required to verify data and side effects.

## 21. Integration tests and fault injection

### Checklist for testing cross-tenant paths

1. **REST ID tampering:** swap `documentId` from `T-A` to `T-B`; receive no data.
2. **Tenant selection via URL/header/body:** verify candidate does not arbitrarily replace membership or active session.
3. **Multi-membership:** user holds different roles in two tenants; switch legitimately and verify roles per tenant.
4. **List/search/count:** ensure all rows/filters/facets are scoped before pagination/aggregation.
5. **Nested resources:** `T-A` project cannot attach `T-B` attachment/document; verify composite foreign keys and service guards.
6. **GraphQL/gRPC:** resolvers or service methods do not bypass REST PEPs.
7. **Database RLS:** unset tenant context, wrong tenant, connection pool reuse, owner/`BYPASSRLS`, and combined policies.
8. **Cache:** same ID in two tenants; viewer and editor receive different fields; policy version changes.
9. **Export/background jobs:** worker cannot export rows from another tenant or include unauthorized columns.
10. **Signed URL:** `T-B` file cannot be downloaded from a `T-A` request; URLs expire and have a revocation policy.
11. **Role revocation:** membership suspended after Permit; conditional write performs no unauthorized update.
12. **Policy/PIP faults:** timeouts, malformed decisions, tenant mismatches, stale responses; zero side effects.
13. **Impersonation/servicing:** permit only approved tickets/grants; record real actor and target tenant.
14. **Bulk:** an out-of-tenant ID is not updated just because the first batch element belongs to the right tenant.
15. **Mass assignment:** body containing unauthorized `tenantId`, `ownerId`, and `status` is not written.

### Verify actual outcomes instead of checking only HTTP

For a Denied request, verify:

~~~text
HTTP response: no body/metadata from another tenant
Database:      0 unauthorized rows updated/deleted
Object store:  no URLs issued and no unauthorized files created
Queue:         no side-effect jobs/events emitted
Cache:         does not store or serve cross-tenant responses
Audit:         records decision Deny and execution NotExecuted
~~~

When Permit was granted yet did not commit due to conflict, audit **authorization=Permit, execution=Conflict/NotExecuted**, never falsely recording "updated."

### Race condition test example

~~~text
1. Create document D-A1 in T-A, owner Minh, version 7.
2. Have Minh's request R1 evaluate policy -> Permit.
3. Pause R1 before UPDATE using a test barrier.
4. Transaction R2 transfers D-A1's owner to Lan or revokes role.
5. Resume R1.
6. Verify R1 does not edit the document under stale permissions.
7. Verify audit/response reflects conflict, not success.
~~~

This is a controlled way to test **TOCTOU** without guessing whether a request runs fast or slow.

## 22. Design exercise: multi-company collaboration portal

A system has three tenants:

- `T-A`: company A, Minh is editor.
- `T-B`: company B, Hoa is approver.
- `T-C`: partner C, Lan is viewer.

Requirements:

1. Each tenant owns its own projects/documents.
2. Users can hold memberships in multiple tenants with different roles.
3. A tenant may share **a single document** with another partner for a short duration, readable only for `title` and `summary`.
4. Tenant admins manage only members of their own tenant.
5. Report-generation workers may fetch only documents the actor is permitted to export.
6. `tenantId` must not be modified through ordinary PATCHes.

### Questions

1. **Which fields** must be stored to verify membership and a document's real tenant?
2. What happens if Minh knows a `documentId` belonging to tenant `T-B`?
3. If a user holds the `editor` role in `T-A` and `viewer` in `T-B`, which actions may they perform when accessing `T-B`?
4. If a URL `/tenants/T-A/documents/D-B7` has path tenant `T-A` while the document belongs to `T-B`, what is the right decision?
5. Define a valid cross-tenant read grant for partner `T-C`, including fields/action/expiry.
6. Why are object storage prefix `tenants/T-A/...` or a token carrying the `admin` role insufficient to replace authorization?
7. How do you prevent an export worker from returning multi-tenant data when asked to export only `T-A`?
8. Write at least eight negative tests including mis-tenant cache, invalid tenant switch, and PDP faults.

### Suggested answers

1. Store `membership(userId,tenantId,status,roles)`, `document(id,tenantId,ownerId,status,version)`, project relationships, and appropriate policies/grants.
2. **Deny** if Minh lacks valid membership/grant in `T-B`; knowing an ID is not permission.
3. Only permissions granted via the `viewer` role in `T-B` and matching object/context rules; never borrow `editor` from `T-A` to update `T-B`.
4. **Do not execute** because the candidate tenant does not match the target's real tenant; the API may return 404 to conceal existence.
5. A grant specifying resource `D-A9` in `T-A`, specific recipient in `T-C`, action `document.read`, fields `title/summary`, expiration, and active status, plus revocation/audit processes.
6. Prefixes/tokens are merely routing hints or assertions of certain claims; the PEP must still verify actor, action, resource, tenant, and grant.
7. Create export jobs from verified scope, filter rows by tenant and object, restrict columns, re-evaluate per policy, and verify download permissions.
8. Test out-of-tenant IDs, wrong-tenant roles, missing membership, forged headers/bodies, cross-tenant parent/child, cache collisions, unset RLS tenant, service account bypass, PDP timeouts, and revoked roles.

## 23. Safe cross-tenant request implementation checklist

- [ ] Actor is authenticated; requested tenant is a candidate to verify, not automatic permission.
- [ ] Membership and roles/permissions always bind to the right tenant; roles are never merged across tenants.
- [ ] Target resource's tenant is resolved from a trusted source; never inferred solely from URL/body/header.
- [ ] Verified active tenant and resource tenant must match, barring explicit cross-tenant grant policies.
- [ ] Same tenant is not enough: object ownership, action, field visibility, state, and context still require checks.
- [ ] Server-side PEP enforces the final Permit for the exact actor/action/resource/tenant/context.
- [ ] Deny, NotApplicable, Indeterminate, timeouts, or PIP errors **must not execute**.
- [ ] SQL/ORM uses tenant-scoped queries; no ID-only queries for tenant resources.
- [ ] Schema uses tenant-consistent keys and relationships; parent/child cannot link across tenants.
- [ ] Conditional writes/transactions re-verify tenant, owner, permission, status, and version to prevent TOCTOU.
- [ ] DB RLS (if used) reads verified, transaction-scoped context, checking bypass roles and connection pools.
- [ ] Mass assignment cannot alter `tenantId`, `ownerId`, or roles via generic PATCH.
- [ ] Lists, searches, counts, sorts, aggregates, exports, nested resolvers, and bulk operations preserve tenant scope.
- [ ] Response/decision caches, search indices, and object storage keys do not cause cross-tenant leaks.
- [ ] Background jobs and service accounts do not use technical privileges in place of business permissions.
- [ ] Cross-tenant sharing/delegation/impersonation occurs only via grants with subject, resource, action, tenant, TTL, and audit.
- [ ] Role revocation, tenant switches, resource moves/copies, and policy rollouts have freshness/invalidation.
- [ ] Audit separates effect and execution outcome, avoiding returning Denied tenant/resource details to callers.
- [ ] Negative tests verify response, database, files, events, cache, and logs; not just HTTP status.

## 24. Key takeaway

**Cross-tenant requests must be evaluated against the tenant boundaries of the subject and the real resource, not by matching client-declared strings.** In multi-tenant applications, authentication only identifies the caller; a role is effective **only within the tenant to which it is assigned**. To Permit, the PEP/PDP must combine **subject – action – resource – context**, active membership, permissions in the resource's tenant, object-level authorization, and business conditions. Tenant-scoped queries, composite foreign keys, conditional updates, and RLS are complementary defense layers; none replaces the final server-side decision. Cross-tenant sharing exceptions require specific grants constraining action, fields, resource, duration, and auditing. Without a trusted Permit or when verification data fails, the system must **deny by default / fail closed**, ensuring no data or side effect crosses the tenant boundary.
