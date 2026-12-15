# Resource-Based Permissions — Authorization on Individual Resource Objects

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, authorization answers the question: which **subject** is allowed to perform which **action** on which **resource**, under which **context**? The **Resource-Based Permissions** lesson in the **Permission model** chapter focuses on modeling and enforcing permissions on **a specific object**, rather than merely asking whether a user has a role or general functional permission.

For example, Lan having `document:update` permission on `doc_17` does not mean Lan can edit `doc_18`; a `tenant_admin` of organization A does not inherently have permissions on resources of organization B. The system must verify the exact document, tenant, ownership/ACL relationship, and current state on the **server**.

> **Key takeaway:** Resource-based permissions bind access rights to **a clearly identified object or set of objects**. A successful authentication or a tenant-level role does not automatically permit all operations on all resources.

## 1. Permission, Grant, and Decision on a Resource

Three concepts must be distinguished:

| Concept | Example | Meaning |
| --- | --- | --- |
| **Permission (permission type)** | `document:read`, `document:update`, `document:share` | Standardized named action, bound to a resource type |
| **Grant / assignment** | Granting `user:lan` `document:read` on `document:17` | Record or relationship specifying **who** can do what **where** |
| **Authorization decision** | `Permit` for Lan to read `doc_17` at 10:00, after checking tenant, state, and policy | Evaluation result for an actual request; can change when data/policy changes |

A conceptual model:

```text
Request:
  subject = user:lan
  action  = document:read
  resource = document:doc_17
  context = { tenant: org_a, time: server_time, authn: verified }

Grant:
  grantee = user:lan
  permission = document:read
  object = document:doc_17

Decision:
  evaluate(subject, action, resource, context, policy)
  => Permit | Deny | NotApplicable | Indeterminate
```

**A grant is not synonymous with a decision.** Even if a grant record remains in the DB, access can still be blocked when the account is locked, the resource is deleted/archived, tenant membership expires, policy changes, or MFA conditions are not met.

### Resource-Type Permissions Differ from Per-Object Permissions

- `document:read` is the **action/permission** name for the document type.
- `document:read + resourceId=doc_17` is a **specific access request**.
- `tenant_admin@org_a` is a **scoped role assignment**, which policy may allow to operate on certain documents in org_a.
- `group:editors@folder_5 -> document:read` can produce **inherited** permissions down to child documents, if policy allows.

Do not collapse these concepts into an `isAdmin` flag or a frontend `canEdit` boolean.

## 2. Why Checking Only Roles Is Not Enough

Suppose a document application has two tenants and three resources:

| Resource | Actual tenant | Owner | Special permission |
| --- | --- | --- | --- |
| `doc_17` — team plan | `org_a` | Lan | Lan shares read access with Minh |
| `doc_18` — confidential report | `org_a` | Huy | No grant for Minh |
| `doc_19` — contract | `org_b` | Mai | Only org_b members may access |

Minh is an `editor` in org_a. If the API only checks `role === "editor"`, Minh can also edit `doc_18`, despite having no permission on that document. If the backend only checks `document.id` without verifying the actual tenant, an ID belonging to org_b could also be accessed.

These flaws are commonly known as **BOLA (Broken Object Level Authorization)** or **IDOR (Insecure Direct Object Reference)**: the caller swaps object IDs to access resources outside their authorized scope. When privileged administrative actions are abused, **BFLA (Broken Function Level Authorization)** can also occur.

One way to visualize this:

```mermaid
flowchart LR
    U[Minh - editor in org_a] --> P{Permission check}
    P -->|doc_17 has read grant| A[Permit read doc_17]
    P -->|doc_18 has no permission relation| B[Deny doc_18]
    P -->|doc_19 belongs to org_b| C[Deny doc_19]
```

A role should only be **one input** into the decision, alongside action, resource, tenant, relationships, and context. If a product genuinely has a broad permission like `document:read-all@tenant`, that permission must be **explicitly** modeled and controlled, never arising accidentally from a role name.

## 3. Ways to Represent Resource-Based Permissions

### 3.1. ACL — Access Control List

Each resource holds permission entries for users or groups:

```text
resource = doc_17 (tenant=org_a)
  owner: user:lan
  ACL:
    user:minh   -> document:read
    group:qa    -> document:read
    user:phuong -> document:update
```

ACLs are intuitive for documents, folders, and object sharing. However, the number of records can grow large; **revocation, validity, group membership, query indexing, and permission to edit the ACL itself** must all be managed.

### 3.2. Resource-Scoped RBAC

Roles define a set of permissions, while **role assignments** attach to a scope:

```text
role: project_editor
  permissions: document:read, document:update

assignments:
  user:minh -> project_editor @ project_7
  user:mai  -> viewer         @ project_8
```

If `doc_17` belongs to project_7, Minh may have access according to project policy. However, **do not** infer that a role in project_7 applies to project_8, or that an `editor` role applies to every document in the tenant.

### 3.3. ReBAC — Relationship-Based Access Control

Permissions derive from relationships in a graph:

```text
user:minh --member_of--> group:qa
group:qa --viewer_of--> folder:5
document:17 --child_of--> folder:5
```

Policy may state that folder viewers can read child documents. When group, folder, or parent relationships change, derived permissions on the document also change. Checking only the document's direct ACL is insufficient.

### 3.4. ABAC and Context Checks

An object-level rule may also depend on attributes:

```text
Permit document:read when:
  actor.accountStatus == active
  AND actor has active membership in resource.tenantId
  AND (actor is owner OR has matching grant)
  AND resource.state == active
  AND resource.classification <= actor.clearance
```

`classification` and `clearance` are examples whose meaning depends on policy; missing attributes must never be treated as a less restrictive level.

**In practice:** systems often combine RBAC, ACL/ReBAC, and ABAC. No single model handles all other requirements automatically without an overarching policy connecting them.

## 4. Designing Clear Action Names and Permission Scopes

A document system might use these actions:

| Action | Impact | Inferred from `read`? |
| --- | --- | --- |
| `document:read-summary` | View permitted metadata | Not by default |
| `document:read-content` | Read detailed content | No |
| `document:update` | Modify content | No |
| `document:delete` | Delete | No |
| `document:share` | Create grants/invitations | No |
| `document:revoke-share` | Revoke grants | No |
| `document:transfer-owner` | Change owner | No |
| `document:export` | Download or export content | No |

In a specific policy, `read-content` might include viewing the summary; or conversely, the two actions may be completely independent. **That relationship must be explicitly declared**, rather than letting code infer it via approximate string matching.

### Resource-Based Permissions Can Limit Depth

Grant example:

```json
{
  "grantee": { "kind": "user", "id": "usr_minh" },
  "action": "document:read-content",
  "scope": {
    "resourceType": "document",
    "resourceId": "doc_17",
    "tenantId": "org_a"
  },
  "validUntil": "2026-12-01T00:00:00Z"
}
```

Do not treat that grant as permission to read `doc_18`, read every document in org_a, or edit/share `doc_17`. The `tenantId` field is part of the scope identifier, but it must be **verified against the true tenant loaded by the server**, never trusting raw client-sent payloads.

## 5. Data Sources and Organizing Permission Relationships

A simplified schema:

```text
users
  id, account_status

tenant_memberships
  tenant_id, user_id, role, active, authz_version

documents
  id, tenant_id, owner_id, project_id, state,
  classification, authz_version

resource_grants
  id, tenant_id, resource_type, resource_id,
  principal_type, principal_id, action, effect,
  expires_at, revoked_at, grant_version
```

This is an **illustrative** structure, not a mandatory schema. For ReBAC with inheritance, the system needs relationship tables/graphs and effective query rules; large-scale products may use a dedicated authorization service.

**Minimum required constraints:**

1. Each grant references **exactly one resource and tenant scope** (or a clearly defined collection scope).
2. Grantees have a **principal type**; user and group IDs do not collide across namespaces.
3. `action` is drawn only from the valid set of actions for that resource type.
4. `revoked`, expired, or disabled statuses are interpreted consistently.
5. Writing a grant must verify the actor's `share/grant` permission and prevent privilege escalation.
6. Mechanisms exist to update `authz_version` or invalidate caches when grants/owners/tenants/relationships change.
7. Constraints and indexes prevent duplicate grants, write races, orphaned data, or invalid cross-tenant grants.

**An empty grant list** only means "no additional ACL permissions" if it is the result of a **complete, trusted load**. A PIP timeout or partial read must not silently turn into an empty list and allow access via another branch.

## 6. Illustrative Policy: Roles Set the Ceiling, ACLs Determine the Object

To see the two layers of checks, consider a multi-tenant document app with **hypothetical** rules:

1. Actor is authenticated, account is `active`, and has an `active` membership in the document's **actual tenant**.
2. Document is in `active` state; ACL and membership data must be sufficiently fresh.
3. Tenant role sets the **action ceiling**: `viewer` gets `read`; `editor` gets `read/update`; `tenant_admin` gets `read/update/share`.
4. Roles **do not automatically grant access to every document**. To pass the resource gate, the actor must be the owner, have an applicable `allow` grant for the action, or (for `internal` documents) hold `tenant_admin` with action `read/update`.
5. An effective `deny` grant on the resource/action **overrides** allow grants and implicit owner/admin privileges in this policy.
6. `restricted` documents are not automatically opened by `tenant_admin`; they require ownership or a matching `allow` grant without a deny.
7. `document:share` is a separate action, only for `tenant_admin` **and** either owner or someone with a share grant; it does **not** yet allow arbitrary grant creation. Grant issuance must be checked by a separate policy for permission type and recipient.
8. If required attributes cannot be proven -> do not `Permit`. On PIP failure, `Indeterminate` can be used to distinguish from `Deny`.

Illustrative **role ceiling** matrix:

| Tenant role | `read` | `update` | `share` |
| --- | :---: | :---: | :---: |
| `viewer` | Possible | No | No |
| `editor` | Possible | Possible | No |
| `tenant_admin` | Possible | Possible | Possible |

Here "possible" means **it must also pass the resource gate and other conditions**. An editor cannot automatically edit all documents; a viewer who is the owner also does not automatically get update rights in this example policy. A different policy might grant owners additional rights regardless of role, but that must be explicitly specified prior to implementation.

### Evaluation Order Matters

```mermaid
flowchart TD
    A[Request: subject, action, document] --> B{Principal, tenant membership, and resource valid?}
    B -->|No / missing| X[Deny or Indeterminate]
    B -->|Yes| C{Role permits action?}
    C -->|No| X
    C -->|Yes| D{Effective ACL deny present?}
    D -->|Yes| X
    D -->|No| E{Owner / allow ACL / internal admin exception?}
    E -->|No| X
    E -->|Yes| F[Conditional Permit]
```

If the policy engine has a `deny-overrides` combining algorithm, verify its exact semantics, especially with `Indeterminate` or missing data. The diagram illustrates the sample application policy, **not an immutable rule of every RBAC/ABAC tool**.

## 7. TypeScript Example: Evaluating the Right Document and Tenant

To make the code easy to verify, we use TypeScript and a pure policy function that **never** trusts clients to supply roles, groups, ACLs, or tenants. Data is loaded and verified by the server before calling the function.

### Data Types and Action Boundaries

```ts
type Action = "document:read" | "document:update" | "document:share";
type TenantRole = "viewer" | "editor" | "tenant_admin";
type Effect = "Permit" | "Deny" | "Indeterminate";

type Actor = {
  id: string;
  accountStatus: "active" | "disabled";
};

type Membership = {
  tenantId: string;
  role: TenantRole;
  active: boolean;
  groupIds: readonly string[]; // Server-resolved group memberships
  authzVersion: number;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  state: "active" | "archived";
  classification: "internal" | "restricted";
  authzVersion: number;
};

type PrincipalRef =
  | { kind: "user"; id: string }
  | { kind: "group"; id: string };

type Grant = {
  resourceId: string;
  tenantId: string;
  principal: PrincipalRef;
  action: Action;
  effect: "allow" | "deny";
  revoked: boolean;
  expiresAtMs: number | null;
};

type AclSnapshot =
  | { kind: "complete"; entries: readonly Grant[] }
  | { kind: "unavailable" };

type Decision =
  | { effect: "Permit"; reason: "RESOURCE_ALLOWED" }
  | {
      effect: "Deny";
      reason: "INACTIVE" | "WRONG_TENANT" | "ROLE_CAP" |
              "EXPLICIT_DENY" | "NO_RESOURCE_PERMISSION";
    }
  | { effect: "Indeterminate"; reason: "ACL_UNAVAILABLE_OR_INVALID" };

const ROLE_ACTIONS: Record<TenantRole, ReadonlySet<Action>> = {
  viewer: new Set(["document:read"]),
  editor: new Set(["document:read", "document:update"]),
  tenant_admin: new Set([
    "document:read", "document:update", "document:share"
  ]),
};
```

TypeScript types **do not** automatically validate runtime data. Data from DB/PIP must be checked for enums, IDs, states, versions, expirations, and provenance before constructing `Actor`, `Membership`, `Document`, or `AclSnapshot`. `kind: "complete"` must be set by a trusted ACL loader after completing the query; clients must never supply it.

### Resource-Based Policy Function

```ts
function decideDocumentAction(
  actor: Actor,
  membership: Membership | null,
  document: Document,
  action: Action,
  snapshot: AclSnapshot,
  nowMs: number
): Decision {
  if (actor.accountStatus !== "active" || document.state !== "active") {
    return { effect: "Deny", reason: "INACTIVE" };
  }

  // Scope must come from the document's true tenant and active membership.
  if (
    membership === null ||
    !membership.active ||
    membership.tenantId !== document.tenantId
  ) {
    return { effect: "Deny", reason: "WRONG_TENANT" };
  }

  // Role sets the action ceiling, but does NOT grant access to every object.
  if (!ROLE_ACTIONS[membership.role].has(action)) {
    return { effect: "Deny", reason: "ROLE_CAP" };
  }

  if (snapshot.kind !== "complete") {
    return { effect: "Indeterminate", reason: "ACL_UNAVAILABLE_OR_INVALID" };
  }

  // ACL query must return permissions for exactly one resource in one tenant.
  if (snapshot.entries.some(
    (g) => g.resourceId !== document.id || g.tenantId !== document.tenantId
  )) {
    return { effect: "Indeterminate", reason: "ACL_UNAVAILABLE_OR_INVALID" };
  }

  const matchesActor = (g: Grant): boolean =>
    (g.principal.kind === "user" && g.principal.id === actor.id) ||
    (g.principal.kind === "group" &&
      membership.groupIds.includes(g.principal.id));

  const applicable = snapshot.entries.filter((g) =>
    !g.revoked &&
    g.action === action &&
    (g.expiresAtMs === null || nowMs < g.expiresAtMs) &&
    matchesActor(g)
  );

  // Illustrative policy semantics: explicit deny applies first.
  if (applicable.some((g) => g.effect === "deny")) {
    return { effect: "Deny", reason: "EXPLICIT_DENY" };
  }

  const isOwner = document.ownerId === actor.id;
  const hasAllow = applicable.some((g) => g.effect === "allow");
  const adminInternalReadOrUpdate =
    document.classification === "internal" &&
    membership.role === "tenant_admin" &&
    action !== "document:share";

  if (isOwner || hasAllow || adminInternalReadOrUpdate) {
    return { effect: "Permit", reason: "RESOURCE_ALLOWED" };
  }
  return { effect: "Deny", reason: "NO_RESOURCE_PERMISSION" };
}
```

This function demonstrates **two layers of control**: `ROLE_ACTIONS` only decides whether the actor *can request that action type*; `isOwner/hasAllow/adminInternalReadOrUpdate` evaluates the *specific resource*. An effective ACL `Deny` beats every other `allow` in the sample policy. Without a matching grant -> **denied by default**.

Notes:

- `snapshot.entries` must include the **complete** set of user and group entries that could affect the decision, including denies. If the PIP returns only allow entries and omits denies, the code will produce the wrong result.
- `groupIds` must be computed from trusted group memberships/relationships, accounting for changes and revocations. Never accept `groupIds` from the client.
- `nowMs` is server time; once a grant expires, a stale `Permit` must not be reused past that expiration.
- If `classification` is missing or `ownerId`/`membership` is invalid, return an error/non-`Permit` **before calling the function**; never default to a permissive value.
- `share` permission is **not sufficient** to grant any action to any person. The grant-creation endpoint must still validate `requestedPermission`, `recipient`, scope, and anti-escalation policies.

### Expected Outcome Table Under Sample Policy

| Actor / resource | Action | Result |
| --- | --- | --- |
| Editor org_a, owner of `doc_17`, no deny | `update` | `Permit` |
| Editor org_a, not owner/no grant on `doc_18` | `update` | `Deny` |
| Viewer org_a, has `update` grant on `doc_17` | `update` | `Deny` due to role ceiling |
| Admin org_a, `internal`, no ACL deny | `read` | `Permit` per internal admin rule |
| Admin org_a, `restricted`, not owner/no grant | `read` | `Deny` |
| Admin org_a, has ACL deny on `internal` | `read` | `Deny` due to explicit deny |
| Admin org_b, requests document belonging to org_a | `read` | `Deny` wrong tenant |
| Owner with editor role wants to `share` | `share` | `Deny` due to role ceiling in example |
| Admin org_a wants to share someone else's document, no share grant | `share` | `Deny` |
| ACL/PIP cannot be retrieved | Any | `Indeterminate` or safe error, no `Permit` |

## 8. PEP Integration: Server Must Load the Exact Object Before Deciding

A route cannot be safe merely because `requireRole("editor")` middleware was attached. It must load the real resource and evaluate permissions for the **requested ID**:

```ts
// Pseudocode: repo, authn, and reply functions are implemented by the app.
async function updateDocument(request: Request, reply: Reply) {
  const principal = await authenticateRequest(request);
  if (!principal) return reply.status(401).send({ error: "UNAUTHENTICATED" });

  const documentId = parseDocumentId(request.params.documentId);
  const input = parseAllowedDocumentUpdateFields(request.body);
  if (!documentId || !input.ok) {
    return reply.status(400).send({ error: "INVALID_REQUEST" });
  }

  // Do not use request.body.tenantId, request.body.role, or isOwner.
  const document = await documents.getById(documentId);
  if (!document) return reply.status(404).send({ error: "NOT_FOUND" });

  const membership = await memberships.getCurrent(
    principal.id, document.tenantId
  );
  const snapshot = await grants.loadCompleteSnapshot(
    document.tenantId, document.id
  );
  const decision = decideDocumentAction(
    principal, membership, document, "document:update",
    snapshot, Date.now()
  );
  await auditDecision(principal.id, document.id, decision);

  if (decision.effect !== "Permit") {
    // Choose status code/response per this API's resource-hiding policy.
    return reply.status(
      decision.effect === "Indeterminate" ? 503 : 404
    ).send({ error: "ACCESS_NOT_GRANTED" });
  }

  // Write step must guard against concurrent changes to resource/permissions.
  const result = await documents.updateWithAuthorizationGuards({
    actorId: principal.id,
    tenantId: document.tenantId,
    documentId: document.id,
    expectedAuthzVersion: document.authzVersion,
    patch: input.value
  });
  if (!result.committed) {
    return reply.status(409).send({ error: "STATE_CHANGED" });
  }
  return reply.status(200).send({
    data: { id: result.document.id, title: result.document.title }
  });
}
```

**This is pseudocode**, not a standalone runnable TypeScript endpoint. `updateWithAuthorizationGuards` must **recheck or consistently lock all mutable authorization factors** (membership, ACL, owner, project, tenant, policy) as required by the system. Comparing only `document.authzVersion` is insufficient if access was revoked via membership or group without changing the document's version.

### Controls Needed in the Route

1. **Authenticate first:** principal information is derived from a verified session/token, not from a user ID in the URL or body.
2. **Tenant from resource:** the server loads the true tenant; client-supplied info is merely a requested input.
3. **Deny by default:** `Deny`, `NotApplicable`, `Indeterminate`, or PIP errors never result in writing data.
4. **BOLA/IDOR:** changing `documentId` to someone else's ID must force re-evaluation on the new resource.
5. **Minimal responses:** even on a successful update, the response body includes only fields permitted for disclosure.
6. **Audit by action/resource:** record the decision and commit/rollback outcome with an appropriate reason code; do not log tokens or full document contents.

## 9. Collection Permissions, List APIs, and Multi-Resource Queries

Suppose an actor has `document:list` on org_a but only has permission to view a subset of documents. If SQL fetches everything and sends a `total` count of all records before ACL filtering, the system can **leak metadata**. If the application filters after `LIMIT/OFFSET`, pagination will also be wrong and reveal gaps.

### Separate Three Questions

- Is the actor allowed to use the **search/list capability**?
- Which individual items are **visible** based on resource permissions?
- Which **fields and aggregates** are permitted for disclosure?

For large datasets, push tenant scope and permission predicates into the query or a sufficiently trusted authorization-aware filtering mechanism, and only then compute `count`, sort, cursor, and pagination. Conceptual SQL form:

```sql
-- Illustrative idea, not a full ACL/deny policy.
SELECT d.id, d.title
FROM documents AS d
WHERE d.tenant_id = :trusted_tenant_id
  AND d.state = 'active'
  AND (
    d.owner_id = :authenticated_user_id
    OR EXISTS (
      SELECT 1 FROM resource_grants g
      WHERE g.resource_id = d.id
        AND g.tenant_id = d.tenant_id
        AND g.principal_id = :authenticated_user_id
        AND g.action = 'document:read'
        AND g.effect = 'allow'
        AND g.revoked_at IS NULL
    )
  );
```

**Do not use the query above verbatim for production authorization:** it does not yet account for deny-overrides, group grants, expiration, role ceilings, resource classification, policy versions, or membership status. Apply the **entire exact policy** to the result set, or use query rewriting/filtering verified against those constraints.

For `batch update/delete`, define a clear policy: **all-or-nothing** or **per-item**. If returning per-item details, do not disclose IDs or states of resources the actor is not authorized to know about.

## 10. Sharing, Delegation, and Revoking Resource Permissions

A resource permission typically has a **lifecycle**:

```mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Active: Granted and policy checked
    Proposed --> Rejected: Insufficient permission or wrong scope
    Active --> Revoked: Revoked
    Active --> Expired: Expired
    Active --> Suspended: Principal/resource suspended
    Suspended --> Active: Restored after re-evaluation
    Revoked --> [*]
    Expired --> [*]
    Rejected --> [*]
```

These states and transitions are an illustrative model; not every application must store these exact names.

### Creating Grants Must Not Escalate Privileges

When Lan grants `document:update` to Minh on `doc_17`, the endpoint must verify:

1. Does Lan have `document:share` or `permission:grant` **on `doc_17` itself**?
2. Is Lan allowed to **grant the `update` action**, or only `read`?
3. Is Minh a valid user/group, within an allowed tenant scope, and meeting cross-tenant sharing conditions if supported?
4. Does the document carry a sensitive classification prohibiting sharing or requiring approval?
5. Does the grant have an appropriate expiration, scope, and revocability?
6. Does the write operation prevent **race conditions** and trigger necessary version increments/invalidations?

**Share permission does not implicitly grant the ability to transfer ownership, assign admin, or produce broader permissions than one's own.** Delegation policies must specify the grantable permission level, recipients, and scope.

### Revocation and Effective Latency

When an ACL is removed or a user leaves a group, a cached `Permit` may no longer be valid. Define **revocation latency** requirements, use TTL/versioning/invalidation, and enforce consistency on sensitive operations. For ACLs inherited through folders/projects, moving a document or changing group relationships must also invalidate old decisions.

Failing safely when unable to load ACL/PIP does not mean HTTP must always return `403`: an application may return `503` for dependency failures, while **not executing the action**.

## 11. Owner, Group, Folder, and Inherited Permissions

### Owner Is a Relationship, Not a "Superuser"

An owner may have special rights under policy, but **not necessarily** the right to edit ACLs, delete resources, or change tenants. If a system has a project-level `owner` role, that is a scoped role, distinct from `document.ownerId`. Each relationship must be defined separately.

### Group Membership

A grant to `group:qa` can allow all active members of the group to read a document. Never use a group list sent by the client. If a user is removed from a group, all permissions derived via that group must cease within the defined time window.

### Folder/Project Inheritance

```text
tenant org_a
  project p_7
    folder f_5 -- group:qa can view
      doc_17
      doc_18 -- explicit deny user:minh
```

In an illustrative `deny-overrides` policy, Minh in QA can view `doc_17`, but cannot view `doc_18` due to the explicit deny on the child resource. A product may choose different rules (such as not supporting explicit denies); **inheritance rules, precedence order, relationship paths, and conflict cases** must be explicitly defined.

Do not assume that just because `doc_17.parentId` has not changed, permissions have not changed: group memberships, folder ACLs, or tenant/project states can also change.

## 12. Multi-Tenancy and Data Boundary Protection

Each private resource in SaaS typically belongs to a defined tenant. `tenant_admin` in org_a does not confer permissions in org_b. When a document is **transferred across tenants**, re-examine:

- Are the owner, ACLs, granted groups, and grants still valid in the new tenant?
- Must old grants be revoked, converted, or re-approved?
- Do decision caches and attribute caches hold results for the old tenant?
- Can background jobs, share links, or old exports still access the data?
- Does the audit log record actor, resource, and before/after tenants without leaking unauthorized info?

**Intentional** cross-tenant sharing must rely on a dedicated policy (e.g., invitation, recipient, and approved permission level). Never assume that because `resource.tenantId` is absent, tenant checks are unnecessary.

**Important boundary:** Hard-to-guess IDs do not replace authorization. Even if document IDs are random UUIDs, the backend must still check object-level permissions; leaked URLs, logs, or share links can expose IDs.

## 13. Common Pitfalls When Implementing Resource-Based Permissions

| Pitfall | Example | Consequence / remediation |
| --- | --- | --- |
| Checking only `isAuthenticated` | Logged-in user reads someone else's document | Check action + resource + scope |
| Checking only global role | `editor` edits all documents | Bind roles to tenant/project and ACL/object relationships |
| Trusting client `tenantId` | Accessing org_b using an org_a token | Load the resource's real tenant on the server |
| Using `ownerId ?? principal.id` | Document missing owner defaults to caller | Missing attribute -> do not Permit |
| Ignoring deny when merging grants | Group allow exists alongside direct deny | Apply defined combining policy and load all grants |
| Using `document:read` for `delete` | View permission leads to deletion | Separate actions, do not broaden implicitly |
| Expired ACL still grants access | `expiresAt` is not checked | Compare server time and version/cache |
| Blocking only on frontend | Share button hidden, but API unchecked | Server-side PEP check on every call path |
| Race between check and update | Permission revoked, yet request still writes | Consistent guards/transactions/versioning |
| Cache key missing resource/tenant | `Permit` for doc A used for doc B | Complete cache keys; invalidation on permission changes |
| List query lacks per-item filtering | Leaks totals/metadata of other tenants | Authorization-aware filtering before pagination |
| Returning raw ORM entities | Leaks ACL, owner email, security labels | DTO allowlist and field-level authorization |
| Mis-scoped group ACL | Colliding group ID across two tenants | Clear namespacing and group tenant validation |

## 14. Resource-Based Permission Test Matrix

Testing must include both **positive** and **negative** cases, especially ID and scope tampering:

| Scenario | Expected outcome |
| --- | --- |
| Lan owner of `doc_17`, role editor, calls `read/update` | `Permit` if no deny and context is valid |
| Minh editor org_a but no relation/grant to `doc_18` | `Deny update` |
| Minh viewer with `update` grant on `doc_17` | `Deny update` due to sample policy role cap |
| Admin org_a reads `internal` document in org_a | May `Permit` per admin rule if not denied |
| Same admin reads `restricted` document without owner/grant | `Deny` |
| Direct deny and group allow exist for same action | `Deny` per sample deny-overrides |
| User's membership is revoked | No longer `Permit` after specified revocation window |
| Document moves org_a -> org_b | Old tenant ACLs/Permits not used against policy |
| User changes `doc_17` to `doc_18` in URL | Server independently evaluates the new resource |
| Actor changes `action=read` to `action=delete` | Read permission not used for delete |
| ACL snapshot partially loaded or PIP timeout | `Indeterminate`/access not granted |
| Grant expired at exact `expiresAtMs` | No longer allowed past expiration timestamp |
| Grant revoked while cache holds `Permit` | Cache does not extend access past revocation limit |
| Group membership removed | Loses group-based access within committed latency |
| Folder/project ACL or parent relation changes | Inherited permissions recalculated |
| Client sends `isAdmin=true`, spoofed role/group/tenant | Does not affect decisions from server data |
| Tenant A user accesses tenant B resource | `Deny`, no cross-tenant data leaked |
| `GET /documents` API with list/count/facet | Reflects only permitted resource set |
| Valid `share` but requests granting `delete` beyond authority | No over-privileged grant created |
| Write request concurrent with owner/ACL change | Guard blocks write when permission is no longer valid |
| Stream/download with insufficient resource permission | No unauthorized bytes sent |
| Same object via REST, GraphQL, job, and RPC | All enforcement points apply equivalent policy |

### Scenario Exercises

**Scenario A.** Huy is an editor in org_a. The `PATCH /documents/doc_18` API only checks the editor role. Huy swaps the ID to someone else's document in the same tenant and edits it successfully. What is the bug?

**Answer:** **BOLA/IDOR** because the API failed to check `update` permission on the **specific resource**. The editor role does not implicitly grant edit rights to all documents.

**Scenario B.** Minh has a `document:read` grant on `doc_17`. When calling `POST /documents/doc_17/shares`, the API reuses `canRead=true`. Is this safe?

**Answer:** No. `read` and `share` are different actions. It is necessary to separately check share permissions, grantable permission level, recipient, tenant, classification, and additional conditions.

**Scenario C.** An org_a admin wants to view `doc_19` belonging to org_b. The admin has very high privileges in org_a—should they get `Permit`?

**Answer:** No, unless an explicitly specified cross-tenant sharing policy or special platform permission applies. Privileges in org_a do not automatically extend to org_b.

**Scenario D.** A user has read access to a folder through membership in the QA group. Upon removal from QA, the system still allows reading child documents for 15 minutes due to caching. What must be reviewed?

**Answer:** Review the revocation latency policy, group membership/inheritance relationship versioning, cache keys, invalidation, and TTL. If faster revocation is required, this is a violation even if the prior permission was valid.

**Scenario E.** A document has no direct ACL, but belongs to a folder to which a group has read permission. Can we conclude read is not allowed?

**Answer:** Not yet. If policy permits inherited permissions, valid relationships up to the folder and group membership must be evaluated. Conversely, if there is no inheritance rule, an empty direct ACL may lead to denying access.

## 15. Design Checklist

- [ ] Are distinct **actions** identified for read/update/share/delete/export/transfer-owner?
- [ ] Are permissions bound to resource type, resource ID, and trusted tenant/project scope?
- [ ] Are roles used within their proper scope, not assumed to apply to all objects?
- [ ] Do ACLs, ownership, and ReBAC inheritance have rules for validity, conflicts, expiration, and revocation?
- [ ] Is the combination of allow/deny, handling of missing data, and `Indeterminate` clearly defined?
- [ ] Does the PEP check each real resource on the server, including directly invoked APIs?
- [ ] Do grant-issuing endpoints verify who can grant what to whom and prevent over-granting?
- [ ] Do list/search/count/pagination and DTOs avoid exposing unauthorized data?
- [ ] Are resource permissions re-checked when owner/tenant/ACL/group changes?
- [ ] Are decision cache keys properly keyed by subject, action, resource, tenant, policy/version, and context?
- [ ] Are BOLA/IDOR, cross-tenant, stale ACL, inheritance, and race conditions tested?
- [ ] Do audits log actor, action, resource, tenant, policy version, and outcome appropriately without leaking tokens/sensitive data?

## 16. Conclusion

**Resource-based permissions answer the question "what can be done on which object?"** They turn abstract permissions like `document:update` into scoped decisions based on **principal, role, owner/ACL, relationships, tenant, state, and context**. Resource-based permissions do not replace RBAC/ABAC; rather, they coordinate with those models to protect individual objects.

A secure implementation requires distinguishing permissions from grants and decisions, using explicit actions, loading resources and tenants from trusted server sources, denying by default when evidence is insufficient, performing write checks consistently, safeguarding revocation and caching, and testing ID/tenant tampering to catch **BOLA/IDOR**. Only then can the system truly ensure users access **only the exact resources they are permitted to access**, rather than all resources of the same type or behind the same endpoint.
