# Object Tenant Checks — Blocking Cross-Tenant Access on Every Object

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, an authorization decision must evaluate **subject, action, resource, and context**. After a user logs in, the system still has to determine **which tenant a specific resource belongs to** and verify whether the user is permitted to perform that exact action on that resource. That is the core of **Object tenant checks**, in the **Object-level** chapter.

A multi-tenant SaaS system typically stores the same kinds of objects — documents, invoices, orders, projects — for many **tenants**. If it only checks "logged in" or "has editor role" and then uses an object ID from the URL to read/write, a tenant A user can access tenant B data. This flaw typically falls under **Broken Object Level Authorization (BOLA)** and is commonly demonstrated via **IDOR (Insecure Direct Object Reference)**.

> **Central rule:** An object's tenant must be determined from **an authoritative server-side data source**. A client-selected tenant is merely request input, **not proof of authorization**. An operation is permitted only when **identity, tenant, action, object, and policy conditions** are all properly verified.

## 1. What is an object tenant?

An **object tenant** is the organization or subscription boundary authorized to own/manage an object under the application's data model. Examples:

| Object | ID | Actual tenant | Owner/relationship | Meaning |
| --- | --- | --- | --- | --- |
| Project document | `doc_17` | `org_a` | Project `p_1` in org_a | Document belongs to org_a scope |
| Invoice | `inv_27` | `org_a` | Order `ord_5` in org_a | Only authorized actors in org_a may act per policy |
| Contract | `contract_8` | `org_b` | Owner is `usr_90` of org_b | Actors from org_a are denied by default |
| Shared document | `doc_shared_4` | `org_b` | Valid grant for user from org_a | Exceptions must be explicitly granted and verified |

For private resources, the tenant is usually stored in a column such as `documents.tenant_id` or derived via a constrained relationship like `document.project.tenant_id`. If the application allows shared or platform-level objects, it **must explicitly define** what tenant/scope means — never treat `tenant_id = null` as "anyone can view."

### Three Tenants Commonly Confused

1. **UI-selected tenant:** e.g., a dropdown showing "Working in org_a." Users can alter or spoof this input.
2. **Tenants where the actor holds membership:** one user can belong to org_a **and** org_b, with different roles in each.
3. **True tenant of the object:** determined from a trusted server source. This is the basis for selecting the right membership and policy scope.

For example, Alice has `editor@org_a` and `viewer@org_b`. When updating a document that actually belongs to org_b, the system must not use `editor@org_a` just because the client sent `tenantId=org_a`. It must use Alice's membership **in org_b** and evaluate `document:update` on **that specific object**.

## 2. Successful Authentication Does Not Prove Object Permission

The following conditions **do not by themselves create permissions**:

- A valid access token/JWT: proves identity claims under a verified mechanism, not access to every resource.
- An `admin` or `editor` role: must inspect **role assignment scope**, not just role name.
- Hard-to-guess or UUID object IDs: IDs can still leak through URLs, logs, browser history, or sharing.
- CORS or hidden frontend buttons: users can still send direct requests to the API.
- Client selecting the matching tenant: users can modify paths, payloads, or headers.
- Resources of the same type as an authorized resource: `document:read` on `doc_17` does not imply permission to read `doc_18`.

Distinguish clearly:

```text
Authentication:
  Does this request come from verified principal usr_alice?

Authorization:
  Does principal usr_alice hold document:update on doc_17
  belonging to tenant org_a right now?

Enforcement:
  Does the server block every execution branch if the result is not Permit?
```

## 3. Decision Model: Subject – Action – Resource – Context

A document read request requires at minimum:

```json
{
  "subject": {
    "id": "usr_alice",
    "accountStatus": "active"
  },
  "action": "document:read",
  "resource": {
    "id": "doc_17",
    "tenantId": "org_a",
    "ownerId": "usr_bob",
    "state": "active"
  },
  "context": {
    "requestId": "req_501",
    "serverTime": "2026-11-28T08:00:00Z"
  }
}
```

This JSON example only illustrates **server-normalized input structure**; never send this entire object from the browser and trust fields like `resource.tenantId` or `ownerId`. Those attributes must come from an authoritative repository/PIP.

A baseline policy for a private object typically requires:

1. Authenticated actor with an active account.
2. Object exists and has a valid tenant/scope.
3. Actor has active membership in **the object's true tenant**, unless an explicitly approved cross-tenant sharing branch applies.
4. Membership/role permits the requested **action type**.
5. Permission on the **specific object** is established (e.g., owner, ACL, group, or inherited relation), or the policy genuinely grants tenant-wide permission.
6. ABAC conditions such as object state, data classification, assurance level, and context are satisfied.
7. No effective deny rule overrides under the policy-combining algorithm.

All checks must execute **on the server**. If the system cannot determine the tenant or load complete ACL/membership facts, it must never produce `Permit` from optimistic defaults.

## 4. Object Tenant Check Flow at the PEP

```mermaid
flowchart TD
    A[Client calls GET /documents/:id] --> B[PEP authenticates principal]
    B -->|Unauthenticated| C[401 and stop]
    B --> D[Parse ID and action]
    D --> E[Load object from authoritative repository]
    E -->|Not found| F[Safe 404]
    E -->|Error / unclear tenant| G[Do not grant access]
    E --> H[Read object's real tenant]
    H --> I[PIP loads membership, ACL, relations, and context]
    I --> J{Required facts complete and valid?}
    J -->|No| G
    J -->|Yes| K[PDP checks subject, action, object, tenant]
    K -->|Permit| L[PEP checks obligations and executes]
    K -->|Deny / NotApplicable / Indeterminate| G
    L --> M[Return allowed data, log outcome]
    G --> N[Error response leaks no unauthorized data]
```

Roles:

- **PEP (Policy Enforcement Point):** route/middleware/service that actually blocks access and proceeds only on `Permit`.
- **PDP (Policy Decision Point):** computes the decision from RBAC, ABAC, ACL, or ReBAC policies. Multi-valued engines may also return `Deny`, `NotApplicable`, or `Indeterminate`.
- **PIP (Policy Information Point):** supplies object tenant, membership, ACL, project/folder relationships, state, and context from trusted sources.
- **PAP (Policy Administration Point):** manages policies/versions and exceptions for sharing, platform resources, or administrative operations.

**Proper enforcement is impossible if object tenant checks exist only in the frontend.** Read, update, delete, share, file download, export APIs, and background jobs all need appropriate checkpoints.

## 5. Two Safe Patterns for Querying Object and Tenant

### Pattern A — Load Object by ID, Evaluate Using Real Tenant

Appropriate when the API has the form `GET /documents/{documentId}` and IDs are globally unique:

```text
1. Authenticate actor.
2. Repository loads document by documentId from trusted DB.
3. Do not return the object to the client yet.
4. Read document.tenantId from the verified record.
5. Load actor's membership/ACL in that exact document.tenantId.
6. PDP evaluates document:read on the specific object.
7. Only on Permit, return a DTO containing permitted fields.
```

Advantage: retrieves the **true tenant** directly from the object. What to protect: the internal load step may retrieve a document from another tenant, so logs, exceptions, responses, traces, and all pre-authorization branches **must never expose that data to the caller**.

### Pattern B — Query Constrained by Verified Tenant

Appropriate when the API explicitly specifies tenant, such as `GET /tenants/{tenantId}/documents/{documentId}`, **after** verifying the actor is authorized to use that tenant for the relevant action:

```sql
-- :authorized_tenant_id must be verified on the SERVER,
-- never pass raw request.params.tenantId as permission.
SELECT id, tenant_id, owner_id, state, authz_version
FROM documents
WHERE id = :document_id
  AND tenant_id = :authorized_tenant_id;
```

This query reduces the risk of mistakenly reading an out-of-tenant row. However, **a tenant filter alone is still insufficient**: you must still evaluate action permissions on the object, ACLs, state, and other policy conditions.

When `tenantId` appears in the URL, it is a **scope-selection parameter**. The server must verify authoritative membership/scope before using it as `authorized_tenant_id`. Never accept the argument "the user selected org_b so they must have permissions in org_b."

### Globally Unique IDs vs. Tenant-Scoped IDs

If IDs are globally unique, `documentId` identifies a single object, though tenant must still be checked. If IDs are unique **only within a tenant**, the logical key must be the pair `(tenant_id, document_id)`. Never run `WHERE id = :id LIMIT 1` and risk picking the first tenant's matching record.

```sql
-- Pattern suited for tenant-unique IDs:
SELECT id, tenant_id, title
FROM documents
WHERE tenant_id = :authorized_tenant_id
  AND id = :document_id;
```

Only after verifying tenant membership and policy can the tenant parameter be used here. Constraints like `UNIQUE (tenant_id, id)` and same-tenant foreign keys help preserve data integrity.

## 6. RBAC, ACL, and ABAC Must All Respect Object Tenant

An application using roles `viewer`, `editor`, `tenant_admin` can define illustrative rules:

| Condition | `document:read` | `document:update` | `document:share` |
| --- | --- | --- | --- |
| Active membership in real tenant | Mandatory for internal flow | Mandatory | Mandatory |
| Role allows action type | Viewer/editor/admin | Editor/admin | Admin |
| Permission on the specific object | Owner or ACL allow | Owner or ACL update | Owner or ACL share |
| Object in valid state | Mandatory | Mandatory | Mandatory |
| Explicit deny under policy | No Permit | No Permit | No Permit |

**This table is an illustrative policy.** A product may let `tenant_admin` view every document in the tenant, or have `restricted` objects requiring narrower permissions. However, broad permissions and exceptions must be explicitly declared, never arising from skipping object tenant checks.

### Object Permission Is Not Global Tenant Permission

A grant:

```json
{
  "granteeId": "usr_alice",
  "action": "document:read",
  "resourceType": "document",
  "resourceId": "doc_17",
  "resourceTenantId": "org_a",
  "expiresAt": "2026-12-01T00:00:00Z"
}
```

Applies only to the action and object defined by the grant, within the verified scope. It does not grant read access to `doc_18` in the same tenant, update access to `doc_17`, or membership in `org_b`.

### ABAC Remains an Additional Condition

For `restricted` documents, the policy might require recent MFA or high enough clearance. An actor with matching tenant membership and an ACL allow will still be denied if mandatory conditions are unmet. Conversely, valid MFA or working on an internal network **does not replace** membership/object permissions.

## 7. TypeScript Example: Decision Function on Real Object Tenant

Sample policy below:

- Principal is pre-authenticated, account status is `active`.
- Object has a valid `tenantId` and `active` state.
- Actor must hold `active` membership in that exact tenant.
- Role caps **action types**: `viewer` reads only; `editor` reads/updates; `tenant_admin` reads/updates/shares.
- To act on an object, the actor must be owner or hold an ACL `allow` for that action.
- An effective ACL `deny` on the object/action overrides ACL allow and owner rights in this sample policy.
- Missing complete ACL or PIP error yields no `Permit`. Cross-tenant sharing is a **separate flow** outside this function.

### Illustrative Data Types

```ts
type Action =
  | "document:read"
  | "document:update"
  | "document:share";

type Role = "viewer" | "editor" | "tenant_admin";
type Effect = "Permit" | "Deny" | "Indeterminate";

type Principal = {
  id: string;
  status: "active" | "disabled";
};

type DocumentRecord = {
  id: string;
  tenantId: string;
  ownerId: string;
  state: "active" | "archived";
  authzVersion: number;
};

type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
  authzVersion: number;
};

type Grant = {
  granteeId: string;
  resourceId: string;
  tenantId: string;
  action: Action;
  effect: "allow" | "deny";
  revoked: boolean;
  expiresAtMs: number | null;
};

type Lookup<T> =
  | { kind: "found"; value: T }
  | { kind: "not_found" }
  | { kind: "unavailable" };

type AclSnapshot =
  | { kind: "complete"; entries: readonly Grant[] }
  | { kind: "unavailable" };

type Decision =
  | { effect: "Permit"; reason: "OBJECT_PERMISSION_GRANTED" }
  | { effect: "Deny"; reason: "INACTIVE" | "TENANT_MISMATCH" |
      "ROLE_NOT_ALLOWED" | "EXPLICIT_DENY" | "NO_OBJECT_PERMISSION" }
  | { effect: "Indeterminate"; reason: "TRUSTED_DATA_UNAVAILABLE" };

const ROLE_ACTIONS: Record<Role, ReadonlySet<Action>> = {
  viewer: new Set(["document:read"]),
  editor: new Set(["document:read", "document:update"]),
  tenant_admin: new Set([
    "document:read", "document:update", "document:share"
  ]),
};
```

This snippet **assumes the repository layer has validated runtime types**: rejecting empty `tenantId`, unknown roles, forged principals, invalid versions, or `kind:"complete"` when the ACL was only partially loaded. TypeScript type annotations do not turn raw JSON/DB payloads into trusted attributes. Unverified data must be rejected **before** calling the policy function.

### Evaluating Actor – Action – Document – Tenant

```ts
function decideObjectAction(
  actor: Principal,
  action: Action,
  document: DocumentRecord,
  membership: Lookup<Membership>,
  acl: AclSnapshot,
  nowMs: number
): Decision {
  if (actor.status !== "active" || document.state !== "active") {
    return { effect: "Deny", reason: "INACTIVE" };
  }

  if (membership.kind === "unavailable") {
    return { effect: "Indeterminate", reason: "TRUSTED_DATA_UNAVAILABLE" };
  }
  if (membership.kind === "not_found") {
    return { effect: "Deny", reason: "TENANT_MISMATCH" };
  }

  const assigned = membership.value;
  if (
    !assigned.active ||
    assigned.userId !== actor.id ||
    assigned.tenantId !== document.tenantId
  ) {
    return { effect: "Deny", reason: "TENANT_MISMATCH" };
  }

  // Role is an action ceiling; it does not grant access to every document.
  if (!ROLE_ACTIONS[assigned.role].has(action)) {
    return { effect: "Deny", reason: "ROLE_NOT_ALLOWED" };
  }

  // ACL must be a complete snapshot for the real resource and tenant.
  if (acl.kind !== "complete") {
    return { effect: "Indeterminate", reason: "TRUSTED_DATA_UNAVAILABLE" };
  }
  if (acl.entries.some(
    g => g.tenantId !== document.tenantId || g.resourceId !== document.id
  )) {
    return { effect: "Indeterminate", reason: "TRUSTED_DATA_UNAVAILABLE" };
  }

  const applicable = acl.entries.filter(g =>
    g.granteeId === actor.id &&
    g.action === action &&
    !g.revoked &&
    (g.expiresAtMs === null || nowMs < g.expiresAtMs)
  );

  if (applicable.some(g => g.effect === "deny")) {
    return { effect: "Deny", reason: "EXPLICIT_DENY" };
  }

  const isOwner = document.ownerId === actor.id;
  const hasAllow = applicable.some(g => g.effect === "allow");
  if (isOwner || hasAllow) {
    return { effect: "Permit", reason: "OBJECT_PERMISSION_GRANTED" };
  }
  return { effect: "Deny", reason: "NO_OBJECT_PERMISSION" };
}
```

**Why compare both `assigned.tenantId` and `document.tenantId`?** Because Alice can hold memberships in multiple tenants with different roles. Using `editor@org_a` by mistake to evaluate an `org_b` object opens out-of-scope access. Never check only `user_id` on a membership while ignoring tenant.

**Why validate both ACL tenant and object ID?** A grant for `doc_17` in org_a does not apply to `doc_17` in org_b if IDs are only unique per tenant. Validating the snapshot catches cross-scope relational data rather than continuing with mixed tenant entries.

**Limitations of the example:** The ACL above only handles **direct user grants** — not groups, ReBAC, inherited permissions, clearance, or sharing exceptions. If the product policy uses those relationships, they must be **fully** loaded and evaluated rather than pretending this model is complete. An ACL snapshot marked `complete` is meaningful only when the PIP guarantees all relationships relevant to the active policy were covered.

### Expected Scenarios

| Principal – object | Action | Outcome under sample policy |
| --- | --- | --- |
| Alice owns `doc_17` in org_a, role editor | `update` | `Permit` if no deny |
| Bob is editor in org_a, not owner/grantee of `doc_17` | `update` | `Deny` |
| Alice is viewer in org_b, doc in org_b, ACL allow update | `update` | `Deny` due to role ceiling |
| Admin of org_a requests document belonging to org_b | `read` | `Deny` tenant mismatch |
| Owner in org_a but document is `archived` | `read` | `Deny` due to state condition |
| Owner has explicit ACL deny for same action | `read` | `Deny` per sample deny-overrides |
| Membership PIP unreachable | `read` | `Indeterminate`; PEP does not execute |
| Tenant A user has cross-tenant read grant for tenant B doc | `read` | Does not use internal function; only via explicit sharing flow |

## 8. Server Integration: Routes Must Resolve the Document's True Tenant

The `GET /documents/:documentId` endpoint example below assumes **globally unique document IDs**. If IDs are unique only within a tenant, use the `(tenant_id, document_id)` pair and enforce tenant scope per Pattern B in Section 5 instead of calling an unscoped `loadById`. The repository/PDP/audit calls are **pseudocode integration points**; actual implementation depends on the framework and persistence layer.

```ts
async function getDocument(request: Request, reply: Reply) {
  const requestId = createServerRequestId();
  const actor = await authenticateRequest(request);
  if (!actor) {
    return reply.status(401).send({ error: "UNAUTHENTICATED", requestId });
  }

  const documentId = parseDocumentId(request.params.documentId);
  if (!documentId) {
    return reply.status(404).send({ error: "NOT_FOUND", requestId });
  }

  // Never take document.tenantId from the client.
  let document: DocumentRecord | null;
  try {
    document = await documents.loadByIdFromTrustedStore(documentId);
  } catch {
    return reply.status(503).send({ error: "ACCESS_UNAVAILABLE", requestId });
  }

  if (!document) {
    return reply.status(404).send({ error: "NOT_FOUND", requestId });
  }

  let membership: Lookup<Membership>;
  let acl: AclSnapshot;
  try {
    membership = await memberships.loadForUserAndTenant(
      actor.id, document.tenantId
    ); // Lookup<Membership>: distinguishes not_found vs. unavailable.
    acl = await grants.loadCompleteUserAcl(
      document.tenantId, document.id
    ); // AclSnapshot: complete only when fully queried.
  } catch {
    // PIP failure: never infer membership or ACL allow.
    return reply.status(503).send({ error: "ACCESS_UNAVAILABLE", requestId });
  }

  const decision = decideObjectAction(
    actor, "document:read", document, membership, acl, Date.now()
  );

  await auditAuthorization({
    requestId, actorId: actor.id, action: "document:read",
    resourceId: document.id, tenantId: document.tenantId,
    effect: decision.effect, reasonCode: decision.reason
  });

  if (decision.effect === "Indeterminate") {
    return reply.status(503).send({ error: "ACCESS_UNAVAILABLE", requestId });
  }
  if (decision.effect !== "Permit") {
    // For this private API, hide the existence of denied documents.
    return reply.status(404).send({ error: "NOT_FOUND", requestId });
  }

  reply.header("Cache-Control", "no-store");
  return reply.status(200).send({
    data: { id: document.id, tenantId: document.tenantId },
    requestId
  });
}
```

In real applications, `memberships.loadForUserAndTenant` and `grants.loadCompleteUserAcl` must **distinguish missing records from broken queries**; whenever a source throws or reports `unavailable`, the handler must not execute. Avoid turning a PIP outage into an empty permission list or accidentally triggering a `Permit` branch. Infrastructure error audits must also comply with security policy and avoid leaking tenant details through responses.

**Important:** The example returns only ID and `tenantId` to illustrate projection; a real API must check **field-level** read permissions before returning data. If disclosing `tenantId` is sensitive, omit it from the `document:read` response. Error responses should be neutral and must not contain the blocked object's owner, ACL, role, or tenant.

### Should You Return 403 or 404?

`403 Forbidden` is appropriate when the caller is allowed to know the object exists but lacks permission for the action. For private objects, returning `404 Not Found` for both nonexistent IDs and unauthorized IDs helps mitigate **object enumeration**. Keep status, body, and headers consistent and consider timing/cache differences; changing status alone does not guarantee complete anti-enumeration protection.

## 9. Tenant Constraints in the Database: Defense in Depth

Policy enforcement at the PEP is the primary layer. The database can add guardrails so a buggy query cannot easily read/write across tenants.

### Tenant-Filtered Queries

```sql
SELECT id, tenant_id, title
FROM documents
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id;
```

`verified_tenant_id` must be verified via membership/scope and object relationships, never from a self-asserted header. A tenant filter **does not replace** ACL/role checks. An actor in the same org_a might still be forbidden from reading every document in org_a.

### Composite Foreign Keys for Parent–Child Resources

Suppose a document references a project. If only `documents.project_id -> projects.id` is constrained without checking tenant, a document in org_a could reference an org_b project due to a write bug.

```sql
-- PostgreSQL example illustrating constraint structure.
CREATE TABLE projects (
  tenant_id uuid NOT NULL,
  id uuid NOT NULL,
  PRIMARY KEY (tenant_id, id)
);

CREATE TABLE documents (
  tenant_id uuid NOT NULL,
  id uuid NOT NULL,
  project_id uuid NOT NULL,
  title text NOT NULL,
  PRIMARY KEY (tenant_id, id),
  FOREIGN KEY (tenant_id, project_id)
    REFERENCES projects (tenant_id, id)
);
```

A composite foreign key makes it **impossible** in this model to create a document in tenant A pointing to a project in tenant B, provided data and constraints are properly maintained. Design corresponding invariants for owner/group/ACL relationships as well. Never disable constraints in production to "work around" authorization bugs without evaluating the consequences.

### Row-Level Security (RLS) as an Extra Layer

In PostgreSQL, RLS can filter rows by a tenant set on the DB session **by the trusted application**:

```sql
-- Conceptual example; requires careful role/transaction/connection-pool design.
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;

CREATE POLICY documents_tenant_policy ON documents
  USING (
    tenant_id = NULLIF(
      current_setting('app.tenant_id', true), ''
    )::uuid
  )
  WITH CHECK (
    tenant_id = NULLIF(
      current_setting('app.tenant_id', true), ''
    )::uuid
  );
```

In deployment, the service must verify membership/scope before setting `app.tenant_id`; use `SET LOCAL`/controlled transaction-scoped settings so **tenant context never leaks across requests** in a connection pool. Missing settings will match no valid tenant; malformed values can fail safely.

**Do not mistake RLS for full authorization**: the policy above protects only tenant isolation, **not** owner/ACL, action, or ABAC conditions. Table owners, `BYPASSRLS` roles, or privileged accounts may bypass RLS in certain setups; control DB roles carefully, consider `FORCE ROW LEVEL SECURITY` per architecture, and test using the exact application runtime role.

## 10. Update/Delete and Concurrent Changes (TOCTOU)

For writes, the "tenant/object check" and "DB write" steps can be separated by milliseconds. During that interval, the object might move tenants, change owners, lose roles, or have its ACL edited.

**Do not** do:

```ts
const document = await documents.findById(request.params.id);
if (document && canEdit(currentUser, document)) {
  await documents.updateById(document.id, request.body);
}
```

If `updateById` updates solely by ID without checking that tenant/version/permission remain valid, **time-of-check to time-of-use (TOCTOU)** vulnerabilities can arise. Especially when IDs are not globally unique, `UPDATE ... WHERE id = ?` misses the tenant key.

A safer direction:

```sql
-- Illustrates conditional update. Does not cover full ACL/ReBAC.
UPDATE documents AS d
SET title = :validated_title,
    version = d.version + 1
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.version = :expected_version
  AND d.state = 'active'
  AND EXISTS (
    SELECT 1 FROM tenant_memberships AS m
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = :authenticated_user_id
      AND m.active = true
      AND m.role IN ('editor', 'tenant_admin')
  )
RETURNING d.id, d.version;
```

**Important:** This query only demonstrates binding tenant, membership, and version; it **does not yet** check object ownership/ACL, explicit deny, grant expiration, MFA, or consistency with concurrent membership changes. For sensitive actions, use transactions/locking or version/consistency guards covering **all authorization-affecting data**, not merely the document's version.

If the update returns zero rows, classify the business failure per response policy (e.g., `404` to hide existence, `409`/`412` when the actor is allowed to know about a conflict). Never treat "failed to update" as a reason to retry without the tenant filter.

## 11. Parent–Child Relationships and Objects with Derived Tenants

Not every object carries `tenantId` directly. A hierarchy might look like:

```text
org_a (tenant)
  project p_1
    folder f_5
      document doc_17
        comment comment_9
        attachment attachment_3
```

When a caller requests `GET /comments/comment_9`, the service must determine **which document** the comment belongs to, which project/tenant owns that document, and then evaluate comment read access per policy. Never assume a comment belongs to the "currently selected tenant" simply because it lacks a `tenantId` column.

### Nested Routes with Two Client-Supplied IDs

For example, `GET /projects/p_1/documents/doc_17`. You must verify that **the document actually belongs to project p_1**, rather than:

1. Checking that Alice has access to `p_1`.
2. Loading `doc_17` separately by ID.
3. Returning the document without checking `document.projectId === p_1`.

An attacker can pick an authorized project and pair it with a document from another project/tenant.

```sql
-- Matches both object-parent relationship and tenant.
SELECT d.id, d.tenant_id, d.title
FROM documents AS d
JOIN projects AS p
  ON p.id = d.project_id
 AND p.tenant_id = d.tenant_id
WHERE p.id = :project_id
  AND d.id = :document_id
  AND d.tenant_id = :authorized_tenant_id;
```

For multi-level hierarchies, apply equivalent constraints across folders, attachments, comments, or invoice lines. If parent–child data has conflicting tenants, that is an **integrity violation**; never pick whichever tenant conveniently permits access.

### Multi-Tenant or Shared-Scope Resources

Some products genuinely support shared objects. In those designs, the model may use an **owner tenant** plus grant relationships or a list of permitted scopes. Define clearly:

- Which tenant owns/operates the object?
- Which actors can read, edit, share, or revoke?
- Which attributes/fields are exposed to receiving tenants?
- How do owner-tenant transfers, share expirations, or revocations take effect?

**Never** just set `tenant_id = null` and skip tenant checks; nor infer "being linked by a share" grants update or delete rights.

## 12. Cross-Tenant Sharing and Service Accounts

### Cross-Tenant Exceptions Need Dedicated Policies

For example, an org_a employee is granted **read access** to an org_b contract:

```text
resource.ownerTenant = org_b
grantee = user:alice (org_a)
permission = contract:read
scope = contract_8
validUntil = time-limited
issuer = actor with share permission in org_b
```

The read path must verify **grant validity, issuer's authority when granted, exact resource scope, exact action, exact grantee, and other ABAC constraints**. Never treat a sharing grant as full membership in tenant B. Sharing itself needs anti-escalation policies against actors attempting to grant `contract:update` or grant to groups/entire tenants.

### Service-to-Service Must Not Have "Superuser" Privileges by Default

A background worker or service account is also a **scoped principal**. For instance, an export worker should only read objects belonging to verified tenants/jobs; a caller-supplied `X-Tenant-Id` header does not grant the service permission to read that tenant.

When a service runs on a user's behalf (**delegation/on-behalf-of**), represent both workload identity and the represented actor/subject. Workload permissions and user permissions must be combined under a clear policy — never use broad service privileges to bypass object checks.

## 13. List Queries, Search, Caching, and Responses

### List/Search/Count Must Filter by Object Tenant

For `GET /documents`:

- Identify the tenants the actor is authorized to use and their corresponding policies.
- Filter documents by tenant and per-object permission predicates **before pagination/aggregation**.
- Never return `total`, facets, search suggestions, metadata, or sort keys for out-of-scope objects.
- Enforce field-level permissions: `document:read-summary` does not imply `document:read-content`, `export`, or viewing ACLs.

A query with `WHERE tenant_id = :trustedTenant` narrows only the **tenant** scope, and can still leak private colleague documents within the same organization if policy requires ACLs. Combine authorization-aware filtering matching application rules.

### Caches Must Include Tenant/Object Keys and Expiry

A cache keyed by `canRead(user, docId)` is insufficient if IDs repeat across tenants or permissions change. Factors that usually must be reflected:

```text
principal + action + resourceType + resourceId
+ objectTenant + policyVersion
+ membership/ACL/relationshipRevision
+ mandatory context + expiry/TTL
```

You do not necessarily have to pack every sensitive attribute into the cache key; appropriate digests/versions work. When a role is revoked, a document moves tenants, a parent changes, or a share link expires, invalidate/revalidate within the committed revocation latency. A `Permit` once valid in org_a can never be reused in org_b.

### Non-Disclosing Responses

For private resources, when the actor must not know an object exists, the API can return the same `404 NOT_FOUND` for both nonexistent IDs and cross-tenant IDs. Avoid leaking owner, tenant name, ACLs, classification, or detailed reasons in responses. Headers, validators like `ETag`, file sizes, `HEAD`, `Range`, and pagination errors can also leak existence.

Authorized data responses should use an **allowlist DTO/serializer**, never returning raw DB entities containing `tenantInternalSettings`, `shares`, `ownerEmail`, or other sensitive fields unless the action permits them.

## 14. Auditing and Monitoring Cross-Tenant Attempts

Audits help distinguish bugs, misconfigurations, and ID enumeration attempts:

| Internal audit field | Purpose |
| --- | --- |
| `requestId`, `actorId`, `principalType` | Correlate access by actor |
| `action`, `resourceType`, `resourceId` | Identify operation and object |
| `resourceTenantId`, `tenantScopeUsed` (if safe to log) | Detect tenant mismatches |
| `decisionEffect`, `reasonCode` | Distinguish `Deny`, `Indeterminate`, wrong tenant, or missing ACL |
| `policyVersion`, `membershipVersion`, `aclVersion` | Explain decision and freshness |
| `enforcement`, `businessOutcome` | Know whether action was blocked or DB committed |

Never expose internal audit details in responses to unauthorized actors. Never log access tokens, cookies, secrets, full documents, contract text, or unnecessary personal data.

Track the rate of requests blocked for `TENANT_MISMATCH`, distinct IDs probed by a single actor, sudden spikes after deploys, query bugs missing tenant filters, and service accounts reading out of scope. These metrics assist detection; **they do not replace enforcement**.

## 15. Common Mistakes and Fixes

| Mistake | Example | Consequence / fix |
| --- | --- | --- |
| Trusting tenant in URL/body | Using `request.body.tenantId` directly as permission | Verify membership and true tenant from DB |
| Checking role only | `editor` updates any document | Bind role to tenant and object ACL |
| Using role from another tenant | `admin@org_a` views org_b object | Load membership for the **object's tenant** |
| Omitting tenant in query | `SELECT * FROM documents WHERE id=?` | Use tenant filter where appropriate, enforce policy before egress |
| Colliding IDs across tenants | `id=17` returns first tenant's row | Use composite key `(tenant_id,id)` and index/constraints |
| Wrong nested route relation | Allowed Project A + Document B | Verify parent ID, tenant, and object permission |
| Object tenant `null` → public | Unscoped data treated as public | Explicit scope rules; missing → no `Permit` |
| Share grant opens entire tenant | Read-only link becomes editor access | Verify grantee/action/resource/expiry |
| Broad service account | Worker exports every tenant's data | Explicit workload scope, delegation, and job scope |
| Caching `Permit` without tenant | Doc A decision reused for Doc B | Key/version/TTL bound to exact tenant and resource |
| Tenant moves after check | Object changes tenant before update | Transaction/guard covering state and permissions |
| RLS context set from client | `SET app.tenant_id` from untrusted header | Set only from server-verified sources, transaction-local |
| Protecting only GET | Export/download/batch unguarded | Enforce across every action and execution point |
| Error response leaks owner/tenant | `403: belongs to org_secret` | Minimal external message, separate audit |

## 16. Object Tenant Test Matrix

Prepare at least two tenants and distinct objects: `org_a` with `doc_a1`/`doc_a2`; `org_b` with `doc_b1`; Alice with `editor@org_a`, `viewer@org_b`; Bob with `editor@org_b`. Some ACL permissions are assigned per document.

| Scenario | Expected outcome |
| --- | --- |
| Alice reads `doc_a1` with valid grant/owner | `Permit` per policy |
| Alice updates `doc_a1`, editor role and object permission | `Permit` if all other conditions hold |
| Alice updates `doc_a2` in same tenant without grant/owner | `Deny` |
| Alice uses `editor@org_a` to update `doc_b1` | `Deny` — object tenant is org_b |
| Alice has `viewer@org_b` and an update grant on `doc_b1` | `Deny` if role caps update |
| Bob in org_b sends `tenantId=org_a` to read `doc_a1` | Do not grant from client value |
| Client sends `isAdmin=true` or modifies role | No effect on trusted server attributes |
| Actor iterates `documentId` repeatedly to probe docs | No data leak; consistent non-disclosing response |
| ID 17 exists in both tenants under composite schema | Query returns exact `(tenant_id,17)`; no object mix-up |
| Document has `tenant_id=null` from corrupted data | No `Permit`; treat as invalid data |
| Confirmed absent membership in org_b from DB | `Deny`, distinct from query failure |
| DB/PIP timeout loading membership/ACL | `Indeterminate`/safe error, no `Permit` |
| Role/ACL revoked after `Permit` cached | Do not use stale decision past revocation SLA |
| Document moves from org_a to org_b | Permissions/ACL/cache recomputed per policy |
| org_a document references org_b project | Data constraint blocks or system denies access |
| Nested route has valid project but doc from another tenant | Do not return doc; verify real relationship |
| Comment/attachment lacks direct tenant column | Verify tenant via trusted parent chain |
| `GET /documents` has 100 docs across tenants | `items`, `total`, facets reflect authorized scope only |
| `HEAD` or `Range` on another tenant's file | Leak no unauthorized metadata/bytes |
| User granted cross-tenant read on one document | Only `read` per grant; not full tenant membership |
| Share grant expires/is revoked | No longer `Permit` within defined revocation latency |
| Background worker gets tenant A job with tenant B ID | Never reads/writes B, audits mismatch |
| Object ACL changes between `Permit` and commit | Guard/recheck blocks unauthorized side effect |
| REST API protected while GraphQL/export unchecked | Tests detect the bypass path |
| RLS has no app tenant context in DB session | Returns no out-of-scope rows; fails closed |
| Connection pool reuses connection from tenant A to B | Never leaks A's RLS context to request B |
| Cross-tenant audit read by org_a admin | Never returns org_b logs without special privilege |

### Case Study Exercises

**Scenario A — Changing ID within the same tenant.** Lan has `editor@org_a` and can update `doc_a1`. The API checks only `editor`, and Lan changes the URL to a colleague's `doc_a2`. Why is this still a vulnerability even though the tenant did not change?

**Answer:** Tenant verification only enforces the **organizational boundary**; it does not prove access to the **specific object**. You must check owner/ACL/relationship or explicit policy-granted broad permissions.

**Scenario B — Borrowing a role from another tenant.** Lan is `admin@org_a` and `viewer@org_b`. When editing `doc_b1`, the server sees Lan "has an admin role" somewhere. Should it return `Permit`?

**Answer:** No. Load the role assignment **in `doc_b1`'s tenant**, i.e., org_b; then check the action and object permission.

**Scenario C — Pairing a valid parent with the wrong child.** A user can view project `p_a` in org_a but requests `GET /projects/p_a/documents/doc_b`, where `doc_b` belongs to org_b. If code only checks project `p_a`, is it safe?

**Answer:** No. Verify that the document actually belongs to the checked project/tenant and that the actor has permission on the document itself.

**Scenario D — Does RLS replace the entire policy?** The database filters `tenant_id` via RLS. An org_a user uses their token to view a colleague's private org_a document. Is RLS enough?

**Answer:** Not yet. RLS only enforces the tenant condition of the example policy; per-object, action, ACL/relationship, and contextual conditions are still needed.

**Scenario E — Cross-tenant sharing link.** Alice in org_a is granted `contract:read` on `contract_8` in org_b. Should Alice get `contract:update` or read all org_b contracts?

**Answer:** No. The grant must be bound to the exact actor/action/resource/expiry. Sharing one object creates neither tenant-wide access nor broader actions.

**Scenario F — Dropping the tenant filter on failure.** When `WHERE id=? AND tenant_id=?` returns no results, code falls back to `WHERE id=?` to "find the document." What is the risk?

**Answer:** An essential authorization constraint was removed; an out-of-tenant object could be returned. If internal diagnostics are needed, use a separately authorized operational channel — never fall back to return data to the caller.

## 17. Pre-Deployment Checklist

- [ ] Is the object's true tenant resolved from an authoritative repository/PIP rather than UI/body/headers?
- [ ] Are memberships/roles loaded **for the object's tenant**, never using global or cross-tenant roles?
- [ ] Are actions explicitly named and checked per individual object?
- [ ] Are owner, ACL, ReBAC, ABAC, and explicit deny fully evaluated per policy?
- [ ] Are tenant-unique IDs queried with the composite key `(tenant_id,id)`?
- [ ] Do nested routes verify parent–child relationships and tenant across the entire chain?
- [ ] Do shared-scope or cross-tenant objects have dedicated policies rather than treating null as public?
- [ ] Do read/write queries include tenant filters where appropriate; do DB constraints/RLS exist as defense in depth and pass tests?
- [ ] Do all PIP/membership/ACL errors fail closed instead of defaulting open?
- [ ] Do transactions/guards protect against changes to object tenant, role, or ACL between check and commit?
- [ ] Do decision/response caches reflect principal, action, object, tenant, policy, and permission versions?
- [ ] Do list/search/count, download, export, GraphQL, jobs, and service-to-service paths enforce equivalently?
- [ ] Do error responses avoid leaking unauthorized existence/tenant/owner while audits remain actionable without logging secrets?
- [ ] Do negative tests vary object ID, tenant, parent ID, role, concurrency, revocation, and caches?

## 18. Conclusion

**Object tenant checks** are an indispensable step of **object-level** authorization in multi-tenant systems. A resource may be accessed only when the server determines its **real tenant**, matches the principal against membership and permissions **within that exact tenant**, verifies the action and permissions **on the exact object**, and enforces according to the defined RBAC/ABAC/ACL/ReBAC policy.

Never confuse the UI-selected tenant, a tenant claim in a token, or an "admin" role in another organization with **permission on the object**. Use scoped queries/constraints/RLS as extra defensive layers, verify parent–child relationships, guard transactions against TOCTOU, manage caches and revocations, and test BOLA/IDOR both **intra-tenant** and **cross-tenant**. When trusted evidence is missing, **do not grant access**; when sharing exceptions exist, define them explicitly and make them auditable.
