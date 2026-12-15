# Enforce at the Server: Enforcing Authorization Decisions at Trusted Boundaries

A document management application's UI hides the **Delete** button from `viewer` users. However, if a user manually sends `DELETE /tenants/T1/documents/D42` and the API only verifies that they are logged in, the document can be deleted without authorization. The UI works as intended, yet **authorization is not enforced on the server**.

**Enforcing at the server** means the server **identifies which action is being requested, verifies the subject, loads the object and context from trusted sources, evaluates the policy, and blocks or permits the operation before data is returned or side effects occur**. It is this **enforcement** step that turns an authorization decision into a real security boundary. Without it, beautifully defined RBAC/ABAC/ACL rules on paper still leave the API unprotected.

The **Enforce at the Server** lesson belongs to the **Server-side enforcement** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. It uses the **subject – action – resource – context** model, distinguishes authentication from authorization, applies RBAC, ABAC, object-level and tenant permissions, and covers policy management, auditing, and testing access-control vulnerabilities.

> **Principle:** The frontend can help users **know** which operations are allowed, but **the server must decide and enforce** permissions for every request. Without a valid `PERMIT`, or if mandatory conditions cannot be verified, **do not read sensitive data and do not cause side effects**.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **showing/hiding buttons on the client** from **enforcing permissions on the server**, and distinguish authentication from authorization.
2. Identify appropriate **Policy Enforcement Points (PEPs)** at the API, service, worker, and data-reading paths.
3. Evaluate permissions by **subject, action, resource, context** with roles, tenant membership, object relations, fields, and business state.
4. Implement TypeScript API patterns that do not trust client-supplied `role`, `userId`, `tenantId`, or `isAdmin` as authorization grounds.
5. Prevent bypasses via alternate routes, GraphQL, RPC, WebSockets, batches, background jobs, caches, or database queries.
6. Handle **deny by default, fail closed, permission revocation, TOCTOU, auditing**, and test both HTTP responses and actual data mutations.

## 2. How Does "Enforce" Differ from "Check" or "Hide Features"?

Consider four concepts:

| Concept | Question | Security Value |
| --- | --- | --- |
| **Authentication** | Who is sending the request? | Verifies principal/session/token |
| **Authorization decision** | Is the principal allowed to perform the action on the resource? | Produces `PERMIT`, `DENY`, or policy error outcome |
| **Enforcement** | Are denied requests actually blocked **before side effects**? | Ensures the decision is applied to execution |
| **Client-side permission UI** | Which buttons or screens should be displayed? | Supports UX, **not a security boundary** |

An application might call a PDP, receive `DENY`, and still proceed to run `repository.delete()` due to a missing `return`. In that case, it **checks but does not enforce**.

```ts
// WRONG: calls policy but fails to block side effect on DENY.
const decision = await authorize(actor, "document:delete", document);
if (decision.effect === "DENY") {
  res.status(403).json({ error: "FORBIDDEN" });
}
await documents.delete(document.id); // CAN STILL RUN!

// Right idea: DENY must terminate the execution flow.
if (decision.effect !== "PERMIT") {
  return res.status(403).json({ error: "FORBIDDEN" });
}
// Only after this may execution be considered, with consistency controls.
```

### 2.1. Hidden Buttons Do Not Make Endpoints Disappear

Users can use DevTools, cURL, scripts, GraphQL clients, an older mobile app version, or call the API directly even when the UI has no button. CORS is also not an authorization measure: non-browser HTTP tools can send requests directly, and an accepted origin does not prove the caller is allowed to perform the action.

```http
DELETE /tenants/T1/documents/D42 HTTP/1.1
Authorization: Bearer <session-token>
```

A token can prove the user is logged in. It **does not prove** the user is allowed to delete `D42` right now, especially if roles have changed or the document changed owner or tenant.

### 2.2. Function, Object, and Field Checks Are Three Complementary Layers

| Layer | Question | Risk When Omitted |
| --- | --- | --- |
| **Function-level** | Allowed to call `document:delete`? | Viewer invokes admin action — **BFLA** |
| **Object-level** | Allowed to delete `D42` specifically in tenant `T1`? | Choosing someone else's ID — **BOLA/IDOR** |
| **Field/property-level** | Allowed to edit `ownerId`, `classification`, `billingAmount`? | Mass assignment/BOPLA |

Server-side enforcement must combine the layers **appropriate to the operation**, rather than checking one broad role and skipping object or field checks.

### 2.3. Read Access Does Not Imply Edit Access

A user with `document:read` on `D42` does not automatically have `document:update`, `document:share`, or `document:delete`. A tenant admin with `member:invite` does not implicitly gain permission to view every member's private data. Roles are just one permission source; the **final decision** must consider the full scope and mandatory policies.

## 3. Placing the PEP at Trusted Server Boundaries

In the **PEP/PDP/PAP/PIP** model:

- **PEP (Policy Enforcement Point):** the enforcement point—must not execute the operation if a `PERMIT` is missing and related obligations are unmet.
- **PDP (Policy Decision Point):** evaluates subject/action/resource/context against policies and returns a decision with required metadata.
- **PIP (Policy Information Point):** supplies verified attributes: principal, roles/membership, ACL/owner, tenant, resource status, MFA, policy epoch.
- **PAP (Policy Administration Point):** manages policy versions, approval workflows, publishing, rollbacks, and permissions to modify policies.

```mermaid
flowchart TD
    C[Client: UI/mobile/script] --> A[API authenticates principal]
    A --> P[PEP: maps fixed action]
    P --> R[PIP: principal, tenant, resource, context]
    M[PAP: approved policy version] --> D[PDP: RBAC + ABAC + ACL]
    R --> D
    D --> G{Valid PERMIT?}
    G -->|No, error, or missing info| X[Block, audit, no side effect]
    G -->|Yes| O[PEP enforces obligations/conditions]
    O -->|Not met| X
    O -->|Met| DB[DB/service: scoped and conditional operation]
    DB --> L[Audit actual outcome]
```

### 3.1. What Roles Do API Gateway, Middleware, Business Service, and Database Play?

| Location | Good For Checking | Should Not Be Expected To |
| --- | --- | --- |
| **Gateway/edge** | Token verification, broad route protection, quotas, some global permissions | Know every object ownership and current DB state |
| **Route middleware** | Requiring authentication, coarse actions, request context | Rely solely on `isAuthenticated` for every action |
| **Business service/handler** | Business actions, tenant/object/field policies, obligations, and side effects | Rely on frontend having already checked |
| **Repository/DB** | Tenant-scoped queries, row-level security, conditional updates, transactions | Independently know full workflows, session MFA, or business purpose |
| **Worker/event consumer** | Verifying actor/service identity, grant/lease, action at execution time | Trust an `authorized=true` flag sent by the producer |

**Good strategy:** defense in depth while defining a single unified policy source. The gateway blocks unauthenticated requests; services check business/resource rules; the DB constrains scope and prevents races. A `PERMIT` at the gateway **does not** replace the business service decision when the resource is only known after querying.

### 3.2. Enforcement Must Occur Before Side Effects

Side effects are not only `INSERT/UPDATE/DELETE`: returning private data, streaming files, sending emails, triggering webhooks, exporting files, issuing tokens, enqueueing jobs, or leaking search snippets are all outcomes that must be protected. Never call a side-effecting service and check permissions afterward.

### 3.3. Never Make the PEP Optional

A system may have a `requirePermission()` wrapper, yet if developers can call `documents.delete()` directly from another route, there is no complete guarantee. Place policy checks at a **controlled service boundary** or internal API, restrict repository access, and test every execution path performing the same operation.

## 4. Standardizing Decision Inputs on the Server

A decision typically takes the form:

```text
authorize(
  subject = authenticated principal + current membership/roles,
  action = fixed operation per handler,
  resource = object loaded and verified in the right tenant,
  context = session assurance, MFA, state, time, policy version
) -> PERMIT | DENY | INDETERMINATE
```

**Do not turn client-sent input into trusted attributes.**

| Information | Trusted Source | Avoid |
| --- | --- | --- |
| `subjectId` | Session/token verified by authentication | `req.body.userId` |
| `role/permission` | Authoritative IAM, role assignment, ACL/PIP with policy freshness | `req.body.role="admin"` |
| `tenant membership` | Membership store, server-verified mapping | `X-Tenant-Id` header as sole proof |
| `action` | Fixed route/service mapping | Client sending `action="document:read"` to a delete route |
| `resource tenant/owner` | Repository record, integrity-checked data | `req.body.ownerId` |
| `MFA assurance` | Server-verified session/IdP evidence | `X-MFA-Verified:true` header |
| `policy version` | Authoritative policy store/PDP/PAP | Client claiming a more favorable older version |
| `time/risk` | Server/verified risk source | `req.body.now` or browser date/time |

The client may **select which object to act upon** via an ID in the URL. That ID is a **lookup input**, not proof of permission. The server must look up the resource in the authenticated tenant and read its current owner/status/classification itself.

### 4.1. Do Not Trust Only Roles Embedded in a JWT

A JWT valid in signature, issuer, audience, and expiry may carry roles from **the time the token was issued**. If the user's role is later removed, a `role=admin` claim inside an unexpired JWT may already be stale. Depending on sensitivity and the revocation contract, the server must look up current grants, session/permission epochs, or use very short-lived tokens with matching revocation mechanisms.

**Verifying a signature is not verifying business permissions at time of use.** Session authentication can still be valid after a specific permission has been revoked.

### 4.2. Action Is a Business Concept

Do not mechanically assume `GET=read, POST=create, DELETE=admin`. `GET /tenants/T1/audit-logs` may require the highly sensitive `audit:read`; `POST /invoices/search` is still a read query; `POST /members/:id/assign-role` is a distinct admin operation.

Establish a server-side **action allowlist**:

```text
GET    /tenants/:t/documents/:id       -> document:read
PATCH  /tenants/:t/documents/:id       -> document:update
DELETE /tenants/:t/documents/:id       -> document:delete
POST   /tenants/:t/documents/:id/share -> document:share
```

A new action without a policy must **DENY by default**, never automatically inheriting permissions from a similar route or an unreviewed legacy wildcard.

## 5. Sample Problem: Documents in a Multi-Tenant SaaS

Tenant `T1` has document `D42`, owned by Lan; Binh is an editor collaborator; An is a viewer. Tenant `T2` has document `D99`. Illustrative model:

- **Viewer:** can read documents with `visibility=tenant` or directly shared documents.
- **Editor:** can update content of `draft` documents when they are the owner or granted editor on that exact document.
- **Tenant admin:** can perform `document:delete` per tenant policy, but cannot by default view `restricted` data.
- **No role may cross tenants**, even if the document ID is known.

| Request | Subject/action/resource | Decision |
| --- | --- | --- |
| An reads D42 | Member of T1, shared as viewer, `document:read` | **PERMIT** if document/context valid |
| An updates D42 | Viewer, `document:update` | **DENY** |
| Binh updates D42 | Editor collaborator, draft, unlocked | **PERMIT** |
| Binh deletes D42 | Editor without `document:delete` | **DENY** |
| Tenant admin of T1 deletes D99 | Resource belongs to T2 | **DENY** |
| Lan updates archived D42 | Owner but status is locked | **DENY** |
| Account with revoked T1 membership | Valid token, calls read D42 | **DENY** per revocation mechanism |

A secure API **does not check just one role**; it needs the right action, scope, object state, and context. That is why enforcement should live close to the service that has full business data.

## 6. TypeScript: A Pure Authorization Decision Function

The example below illustrates a policy combining **RBAC, ABAC, and object-level permissions**. The decision function accepts only **server-verified** structures and returns `PERMIT` or `DENY`, without reading the DB or causing side effects.

### 6.1. Data Types and Attribute Sources

```ts
type Role = "viewer" | "editor" | "tenant_admin";
type Relation = "viewer" | "editor";
type Action = "document:read" | "document:update" | "document:delete";

type Actor = Readonly<{
  id: string;
  authenticated: boolean;
  active: boolean;
  verifiedMfaAtMs: number | null;
  restrictedClearance: boolean;
}>;

type Membership = Readonly<{
  userId: string;
  tenantId: string;
  active: boolean;
  roles: readonly Role[];
  membershipVersion: number;
}>;

type Document = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "private" | "tenant";
  classification: "standard" | "restricted";
  status: "draft" | "published" | "archived";
  locked: boolean;
  version: number;
}>;

type DocumentGrant = Readonly<{
  userId: string;
  documentId: string;
  tenantId: string;
  relation: Relation;
  active: boolean;
  grantVersion: number;
}>;

type Context = Readonly<{
  nowMs: number;
  policyVersion: string; // From verified policy registry.
}>;

type Decision =
  | { effect: "PERMIT"; policyVersion: string }
  | { effect: "DENY"; reason: string; policyVersion: string };

function freshMfa(mfaAtMs: number | null, nowMs: number): boolean {
  return mfaAtMs !== null &&
    Number.isFinite(mfaAtMs) && Number.isFinite(nowMs) &&
    mfaAtMs <= nowMs && nowMs - mfaAtMs <= 5 * 60_000;
}
```

`Actor` comes from authentication/IAM, `Membership` from the tenant PIP, `Document` from the repository, `DocumentGrant` from the ACL store, and `Context` from the server/PAP. Do not use TypeScript types as runtime proof; at input boundaries, validate enums, IDs, timestamps, and states from authoritative sources.

### 6.2. Evaluating Action, Tenant, Object, and Context

```ts
function authorizeDocument(
  actor: Actor | null,
  membership: Membership | null,
  document: Document,
  grant: DocumentGrant | null,
  action: Action,
  context: Context,
): Decision {
  const deny = (reason: string): Decision => ({
    effect: "DENY",
    reason,
    policyVersion: context.policyVersion,
  });
  const permit = (): Decision => ({
    effect: "PERMIT",
    policyVersion: context.policyVersion,
  });

  // 1. Authentication and policy/time data must be valid.
  if (!actor?.authenticated || !actor.active ||
      !Number.isFinite(context.nowMs) ||
      !context.policyVersion) {
    return deny("INVALID_PRINCIPAL_OR_CONTEXT");
  }

  // 2. Membership must belong to THIS actor and the resource's tenant.
  if (!membership?.active ||
      membership.userId !== actor.id ||
      membership.tenantId !== document.tenantId) {
    return deny("TENANT_MEMBERSHIP_MISMATCH");
  }

  // 3. Mandatory ABAC rules applied across all actions.
  if (document.status === "archived") return deny("DOCUMENT_ARCHIVED");
  if (document.classification === "restricted" &&
      !actor.restrictedClearance) {
    return deny("RESTRICTED_CLEARANCE_REQUIRED");
  }

  // 4. Relation is only valid when bound to exact subject + object + tenant.
  const relation = grant?.active &&
    grant.userId === actor.id &&
    grant.tenantId === document.tenantId &&
    grant.documentId === document.id
      ? grant.relation
      : null;

  const isOwner = document.ownerId === actor.id;
  const canRead = isOwner ||
    document.visibility === "tenant" ||
    relation === "viewer" || relation === "editor";

  if (action === "document:read") {
    return canRead ? permit() : deny("READ_SCOPE_MISSING");
  }

  if (action === "document:update") {
    if (!membership.roles.includes("editor")) {
      return deny("UPDATE_ROLE_MISSING");
    }
    if (!isOwner && relation !== "editor") {
      return deny("UPDATE_OBJECT_PERMISSION_MISSING");
    }
    if (document.status !== "draft" || document.locked) {
      return deny("DOCUMENT_NOT_EDITABLE");
    }
    return permit();
  }

  if (action === "document:delete") {
    if (!membership.roles.includes("tenant_admin")) {
      return deny("DELETE_ADMIN_PERMISSION_MISSING");
    }
    if (document.locked || document.status !== "draft") {
      return deny("DOCUMENT_NOT_DELETABLE");
    }
    if (!freshMfa(actor.verifiedMfaAtMs, context.nowMs)) {
      return deny("FRESH_MFA_REQUIRED");
    }
    return permit();
  }

  // Runtime defense if caller supplies an undeclared action.
  return deny("UNKNOWN_ACTION");
}
```

**Key point:** permission to read a `visibility=tenant` document does not imply permission to update it. Update access requires **the editor role plus object ownership/collaboration**, the right tenant, and draft status. Delete access requires **tenant admin**, an allowed document state, and fresh MFA. Even the owner cannot bypass `archived` status or classification.

This is an **example policy**, not the only standard. A product might choose to let owners edit without the editor role, or forbid tenant admins from deleting private documents. What matters is that **rules are explicit, consistent, and enforced on the server**, not arbitrarily inferred from role names.

### 6.3. Testing Different Decisions

```ts
const now = Date.parse("2026-11-28T03:00:00Z");
const binh: Actor = {
  id: "usr_binh", authenticated: true, active: true,
  verifiedMfaAtMs: null, restrictedClearance: false,
};
const membership: Membership = {
  userId: "usr_binh", tenantId: "T1", active: true,
  roles: ["editor"], membershipVersion: 8,
};
const document: Document = {
  id: "D42", tenantId: "T1", ownerId: "usr_lan",
  visibility: "private", classification: "standard",
  status: "draft", locked: false, version: 12,
};
const collaborator: DocumentGrant = {
  userId: "usr_binh", documentId: "D42", tenantId: "T1",
  relation: "editor", active: true, grantVersion: 5,
};
const context: Context = {
  nowMs: now, policyVersion: "document-authz-v4",
};

authorizeDocument(
  binh, membership, document, collaborator, "document:update", context
);
// PERMIT: editor in T1, editor collaborator on D42, draft.

authorizeDocument(
  binh, membership, document, collaborator, "document:delete", context
);
// DENY: DELETE_ADMIN_PERMISSION_MISSING.

authorizeDocument(
  binh, membership, { ...document, tenantId: "T2" },
  collaborator, "document:update", context
);
// DENY: TENANT_MEMBERSHIP_MISMATCH.

authorizeDocument(
  binh, membership, { ...document, status: "archived" },
  collaborator, "document:read", context
);
// DENY: DOCUMENT_ARCHIVED per illustrative policy.

authorizeDocument(
  binh, membership, document,
  { ...collaborator, active: false }, "document:update", context
);
// DENY: UPDATE_OBJECT_PERMISSION_MISSING.

authorizeDocument(
  binh, { ...membership, active: false }, document,
  collaborator, "document:read", context
);
// DENY: TENANT_MEMBERSHIP_MISMATCH.
```

A `PERMIT` from this function is only a **decision at a snapshot**. Critical state changes must continue to be verified **at the point of execution**, especially when documents, ACLs, memberships, or policies can change while the request is in flight.

## 7. Practical PEP in HTTP Handlers and Services

### 7.1. PATCH Endpoint Checking Before Writing

A `PATCH /tenants/:tenantId/documents/:id` endpoint must:

1. Authenticate the request to get the **actor from the server**.
2. Load the resource within the requested tenant, while **never treating the path tenant as a grant**.
3. Load the **current actor's** membership and ACL; verify source and freshness.
4. Choose the `document:update` action **fixed on the server**.
5. Validate payload fields/values and call the PDP. If not `PERMIT`, return before writing.
6. Write via repository with tenant/status/version conditions and revocation checks per consistency contract.
7. Audit the result, returning only permitted data in the response.

```ts
// Pseudocode: Express-like server, services must be implemented by the app.
app.patch("/tenants/:tenantId/documents/:id", requireAuthentication,
  async (req, res) => {
    try {
      // Verified by server from session, not taken from body.
      const actor = await identity.currentVerifiedActor(req.auth);

      // Look up object within tenant scope. Do not use global findById()
      // and then trust req.body.tenantId as the object's attribute.
      const document = await documents.findWithinTenant(
        req.params.tenantId, req.params.id
      );
      if (!document) return res.sendStatus(404);

      const membership = await memberships.currentFor(
        actor?.id, document.tenantId
      );
      const grant = await documentGrants.currentFor(
        actor?.id, document.tenantId, document.id
      );
      const context = await policyContext.currentFor(req.auth.sessionId);

      const decision = authorizeDocument(
        actor, membership, document, grant,
        "document:update", context
      );
      await audit.recordAuthorizationDecision({
        actorId: actor?.id, tenantId: document.tenantId,
        resourceId: document.id, action: "document:update",
        decision,
      });
      if (decision.effect !== "PERMIT") return res.sendStatus(403);

      // Which fields may be written is defined by the server schema;
      // do not pass req.body straight into the DB entity.
      const changes = validateEditableDocumentFields(req.body);
      const expectedVersion = parseExpectedVersion(req.headers["if-match"]);
      if (expectedVersion === null) return res.sendStatus(400);

      const result = await documents.updateIfAuthorizedAndCurrent({
        actorId: actor!.id,
        tenantId: document.tenantId,
        documentId: document.id,
        expectedVersion,
        expectedMembershipVersion: membership!.membershipVersion,
        expectedGrantVersion: grant?.grantVersion ?? null,
        policyVersion: decision.policyVersion,
        changes,
      });
      if (!result.updated) return res.sendStatus(409);

      // If audit commit is mandatory, durable transaction/outbox is required.
      return res.sendStatus(204);
    } catch (error) {
      reportAuthorizationOrWriteFailure(error);
      return res.sendStatus(503); // Never fail open when dependencies fail.
    }
  });
```

This is **integration pseudocode**, not a standalone runnable service. `validateEditableDocumentFields`, `parseExpectedVersion`, and `updateIfAuthorizedAndCurrent` must actually be implemented and tested. `updateIfAuthorizedAndCurrent` must enforce **tenant, document status, owner/collaboration, membership/policy/grant versions** at the required consistency level. Simply passing `expected*Version` parameters in the function signature **is not enough** if the repository does not enforce those constraints.

### 7.2. Do Not Trust Request Body to Modify System Attributes

```ts
// WRONG: every client-sent field is assigned onto the entity.
const document = await repo.findById(req.params.id);
Object.assign(document, req.body);
await repo.save(document);

// Body can contain:
// { "title": "OK", "tenantId": "T2", "ownerId": "attacker",
//   "classification": "standard", "acl": ["attacker"] }
```

A content-update API may allow only `title` and `body`. Changing owner, tenant, classification, ACL, roles, or policies must go through **separate operations with separate permissions and workflows**. For a patch containing both allowed and unauthorized fields, the illustrative policy should **reject the entire request** rather than applying the first part and failing on the rest.

### 7.3. Enforce at the Service Boundary to Prevent Bypass Paths

```ts
// Idea: every endpoint modifying documents goes through a service
// that checks permissions by action and resource; repository is not
// directly exposed to arbitrary handlers.
await documentService.updateDraft({
  authenticatedActor: req.auth.subjectId,
  tenantId: req.params.tenantId,
  documentId: req.params.id,
  requestedChanges: req.body,
});

// Service is responsible for: loading principal/resource/current policy,
// authorize + validation + transactional write + audit.
```

If REST v1, REST v2, and GraphQL all call the same PEP-protected service, the risk of forgetting a check in one handler drops. Still, **test every path directly** because a new controller could call another repository or worker and bypass the service.

### 7.4. A `DENY` Must Actually Block Side Effects

Common traps:

- Returning HTTP `403` while forgetting `return` or continuing after `DENY`.
- Checking after `await repository.update()` or after enqueueing a job.
- Using `catch { return {effect:"PERMIT"} }` when the PDP times out.
- Writing part of a batch before realizing an object is unauthorized when the contract requires atomicity.
- Having an `adminOverride=true` path without dedicated authorization.
- Using `UPDATE ... WHERE id=:id` while forgetting tenant/object constraints.

Enforcement must be verified by **final outcomes**, not just by the presence of a line calling the PDP.

## 8. Database and Transactions: Defense at the Point of Use

### 8.1. Conditional Queries with Tenant, Status, and Version

Example updating only the title of a matching tenant and owner draft document:

```sql
UPDATE documents
SET title = :new_title,
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :document_id
  AND owner_id = :authenticated_actor_id
  AND status = 'draft'
  AND locked = FALSE
  AND version = :expected_version;
```

This example illustrates **the owner update branch** rather than covering the editor-collaborator branch. The server must still verify **current action permission and membership** before running SQL. Updating `0` rows can mean the version changed, ownership changed, the document was locked, or it no longer exists; **never report update success**.

If owners/ACLs live in another table, an `UPDATE` checking only `owner_id` does not prove membership or ACL constraints; design the transaction/query accordingly.

### 8.2. TOCTOU: Check at t1, Use at t2

```text
t1: Binh has editor role and ACL on D42; PDP -> PERMIT.
t2: Lan revokes Binh's ACL or changes D42 to archived.
t3: API/worker still executes UPDATE based on the decision at t1.

If the revocation contract requires blocking at t3, this is broken.
```

**Time-of-check to time-of-use (TOCTOU)** occurs when decision data becomes stale before the side effect. Several defenses can be combined:

1. **Optimistic concurrency:** `document.version`/`If-Match` detects resource changes.
2. **Conditional update:** constrains tenant, status, and other conditions directly in the database.
3. **Transaction/snapshot consistency:** checks policy and writes within an appropriate consistency boundary, or locks permission-deciding records.
4. **Grant/role/policy epoch:** detects membership/ACL/policy modification or revocation between check and commit.
5. **Idempotency and outbox:** limits duplicate side effects when clients retry or events are reprocessed.

**An `expectedDocumentVersion` alone does not protect against a revoked role**, because roles may live in another table and do not increment the document's version. Define the consistency contract based on operation type and sensitivity.

### 8.3. Row-Level Security (RLS) as Defense in Depth

In PostgreSQL, RLS can be added to multi-tenant tables:

```sql
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_documents_policy ON documents
  FOR ALL TO app_tenant_api
  USING (tenant_id = current_setting('app.tenant_id', true))
  WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
```

The application must set `app.tenant_id` from the **verified tenant** inside a clearly scoped transaction/connection, rather than trusting a client header. Connection pooling must be handled so settings never leak to other requests.

**RLS does not replace full business authorization**: the policy above only filters tenant; it does not check owner, ACL, role, MFA, or fields. Database superusers and roles with `BYPASSRLS` can still bypass RLS; `FORCE ROW LEVEL SECURITY` does not remove those bypass privileges. Separate migration/maintenance credentials from normal API accounts.

### 8.4. Audit and Side Effects Must Align with Transactions

If a request writes to the database but mandatory auditing fails, returning `503` **does not mean the change was rolled back**. Design a transactional outbox or equivalent durable mechanism when auditing is a mandatory obligation. Persist final states for investigation and handle retries/idempotency; never claim "DENY, no side effect" when data was actually altered.

## 9. Enforce on Every Entry Point, Not Just One REST Endpoint

A system may protect `PATCH /documents/:id` while still having a GraphQL mutation `updateDocument`, a legacy admin console, a webhook, or a worker updating the `documents` table directly. **The weakest path determines overall protection**, because an attacker only needs to find one entry point without a PEP.

| Entry Point | Common Bypass | Proper Enforcement |
| --- | --- | --- |
| **REST v1/v2** | Older version only uses `requireAuthenticated` | Bind proper action, call shared authorization service |
| **GraphQL** | Nested queries/resolvers read out-of-scope objects | Check object and field at resolver/service, not just query root |
| **gRPC/RPC** | Internal method trusts caller is already authorized | Authenticate service/caller and check business action + object |
| **WebSocket** | Handshake succeeded so all messages/subscriptions are permitted | Check action/topic/resource on every sensitive operation |
| **Batch/list/search** | Checks permission on one object then returns full list | Filter by tenant and per-item permission, protect counts/snippets |
| **Background worker** | Queue carries `authorized=true` from enqueue time | Re-evaluate at execution or use scoped/expiring/revocable lease |
| **Scheduled job** | Service account has broad SQL privileges | Explicit action granted to job and clear resource scope |
| **Webhook/integration** | Payload contains forged `isAdmin` or `tenantId` | Verify source and permission semantics on server |
| **File/object storage** | Private files have guessable URLs or overly long signed URLs | Dedicated download authorization, TTL, and artifact revocation |
| **Analytics/log/export** | Tenant data aggregated into unfiltered reports | Authorization for reports/exports and derived data |

### 9.1. GraphQL: Check Both Objects and Fields

A GraphQL query might request:

```graphql
query {
  document(id: "D42") {
    title
    owner {
      email
    }
    auditEvents {
      actorId
      reason
    }
  }
}
```

Even if permitted to read `title`, the user **is not automatically allowed to view the owner's private email or `auditEvents`**. Resolvers/services must enforce **read-field authorization**, check permissions on related objects, and avoid overfetching and returning data through an unsafe serializer. For GraphQL lists, nodes must also be filtered/authorized; DataLoader/caches must have appropriate keys and isolation so data from one tenant is never reused for another.

### 9.2. Batch: Every Item Is a Separate Decision

Suppose a user is allowed to update `D42` in `T1` but not `D99` in `T2`:

```json
{
  "items": [
    { "tenantId": "T1", "documentId": "D42", "title": "A" },
    { "tenantId": "T2", "documentId": "D99", "title": "B" }
  ]
}
```

Do not check permissions on only the first item and call `updateMany` on the whole batch. Two valid contracts exist when designed explicitly:

- **Atomic batch:** commit only if **all** items are authorized; one unauthorized item fails the entire batch.
- **Per-item result:** each item has its own decision and transaction, and the response clearly reports per-item success/failure without disclosing metadata of unauthorized items.

For high-risk operations, atomic batches are usually easier to reason about. Regardless of contract, every item needs action/object/field/tenant checks and individual audit obligations.

### 9.3. WebSockets and Subscriptions

Authenticating once at the WebSocket handshake does not mean every topic is permitted for the lifetime of the connection. When the client sends `subscribe: tenant/T2/private-documents`, the server must check **subject + tenant + action + resource** at subscribe time and handle permission revocation while the connection remains open.

For long-lived streams, the server needs policies for periodic re-checks, revoking subscriptions when roles/ACLs change, and stopping new event delivery after permissions expire per consistency contract. If policy cannot be verified when processing a sensitive message, do not emit data.

### 9.4. Workers and Jobs: Permissions at Enqueue Time Differ from Permissions at Run Time

```text
t1: User has export permission and enqueues job.
t2: Admin revokes export permission or document becomes restricted.
t3: Worker begins exporting data.

Never assume "job was enqueued => always allowed to export."
```

A controllable default is for the worker to reload actor/service identity, grants, target, and policy and evaluate permissions at **execution time**. Another design issues a **dedicated execution lease** with action, tenant, resource, expiry, usage limits, and revocation; a lease never automatically equals unlimited privileges of the job producer.

### 9.5. Service-to-Service Does Not Equal Trusted Business Permission

mTLS or a service token verifies **which service is calling**, not that **the end user** has permission to perform the operation. An internal service with multi-tenant credentials can become a **confused deputy** if it trusts unverified `X-User-Id`/`X-Tenant-Id` headers or authorizes based on service identity rather than the original action.

Preserve the **provenance** of the real actor, inter-service delegation mechanisms, and job/call scope. A rule saying "service A may call service B" is not a default permit for every business operation B exposes.

## 10. Deny by Default, Fail Closed, and Clear Error Codes

### 10.1. Only PERMIT Is Allowed

A PDP may return `PERMIT`, `DENY`, `NOT_APPLICABLE`, or `INDETERMINATE` depending on the architecture. The PEP must treat **every result other than a valid PERMIT** as **do not execute**.

```ts
// Enforcement pattern for an action:
const decision = await policyDecisionPoint.evaluate(query);
if (decision.effect !== "PERMIT") {
  // Zero side effects on this path.
  return denyRequest(decision);
}
await performAuthorizedOperation();
```

Never ship the following to production:

```ts
// WRONG: PDP timeout falls back to allow "not to hurt UX."
try {
  return await policy.evaluate(query);
} catch {
  return { effect: "PERMIT" };
}

// WRONG: unmatched policy defaults to allowed.
return policyMatch ?? { effect: "PERMIT" };

// WRONG: if permission was forgotten on a new route, skip check.
if (!route.requiredPermission) return next();
```

**Fail closed does not mean always returning the same HTTP status.** It means not executing the operation when permission cannot be proven. Users may receive `403`, `404`, or `503` depending on the cause and security contract, but **with zero unauthorized data or side effects**.

### 10.2. HTTP Status Codes and Information Disclosure

| HTTP Code | Common Scenario | Notes |
| --- | --- | --- |
| `401 Unauthorized` | Unauthenticated or invalid credentials | Status name does not mean authorization was evaluated |
| `403 Forbidden` | Authenticated principal lacks permission | Do not leak full roles/ACLs of private objects |
| `404 Not Found` | Resource does not exist **or** existence outside scope must be hidden | Consistent with anti-ID-enumeration policy |
| `409 Conflict` | Version/ownership/state changed at commit | Never report success when conditional update affects 0 rows |
| `503 Service Unavailable` | PDP/PIP dependency failed and permission cannot be verified | Must fail closed; never self-permit |

All responses must be consistent so differences in response time, status, message, or body do not reveal the existence of out-of-tenant data. Internal logs may record more detailed reasons for investigation, provided log access is controlled.

### 10.3. Auditing Decisions and Execution Outcomes

An audit event can look like:

```json
{
  "event": "authorization.enforced",
  "requestId": "req_8302",
  "actorId": "usr_binh",
  "action": "document:update",
  "tenantId": "T1",
  "resourceId": "D42",
  "policyVersion": "document-authz-v4",
  "membershipVersion": 8,
  "grantVersion": 5,
  "decision": "DENY",
  "reason": "DOCUMENT_NOT_EDITABLE",
  "enforcement": "NO_WRITE"
}
```

Logs must separate **the decision** from **the actual side-effect outcome**. The PDP may return `PERMIT` while the DB update fails because the resource version changed; audit must not falsely record that data was updated. Conversely, if the DB committed, you cannot log only `DENY` simply because a later logging step failed.

Do not log access tokens, cookies, MFA secrets, credentials, full document contents, or unnecessary private data. Audit storage needs integrity, retention, and read access controls, especially when platform admins access multiple tenants.

### 10.4. Obligations Are Part of Enforcement

Some `PERMIT` decisions do not mean "return all data": a policy may attach **field masking**, **mandatory audit**, **MFA step-up**, **watermarking**, **row limits**, or **notifications**. The PEP may execute the operation only when mandatory obligations are satisfied; for example, if required auditing before disclosing sensitive data cannot be written, block rather than returning data and logging the error afterward.

## 11. Permission Revocation, Policy Versions, and Caching

### 11.1. Permissions Change After Login

A user may log in at 08:00, receive editor at 09:00, and have it revoked at 09:30. The authorization system must reflect **permission freshness** rules instead of assuming permissions stay immutable for the entire session.

```text
08:00 login -> valid authentication session
09:00 granted editor in T1/D42
09:30 role or collaborator grant revoked
09:31 calls PATCH D42 with unexpired token

If revocation is already in effect per policy: DENY.
```

### 11.2. Decision Caches Must Be Properly Scoped

A cached permit may depend on:

```text
actorId + action + tenantId + resourceId
+ membership/ACL/roleVersion + policyVersion
+ resource state/version + MFA assurance + expiry
```

Not every raw attribute must sit in the cache key, but factors affecting the decision must have **versioning, invalidation, TTL, or re-check mechanisms**. Never reuse a `canEdit=true` cache from `D42` for `D99`; never reuse tenant `T1` cache for `T2`; never infer `document:delete` from `document:read`.

For sensitive actions, if the cache cannot verify whether a role/ACL has been revoked, choose a consistency mechanism that meets requirements; **never extend a PERMIT indefinitely just because the PIP is down**.

### 11.3. PAP and Rolling Out New Policies

When an organization changes `viewer`, `editor`, or `tenant_admin` permissions, the PAP needs versioning, review, and consistent policy rollout. If a new policy **narrows permissions**, do not fall back to an older, broader version during slow propagation. PEPs must know the policy version/epoch and handle transition windows per the agreed contract.

For new actions or endpoints, default policy **grants no permissions** until explicitly declared. Automated tests should fail if a route lacks an action mapping or a code path bypasses the PEP.

## 12. Server-Side Enforcement Test Matrix

To prove real enforcement, check **HTTP responses, returned data, database, jobs/events, and audit**. An API returning `403` after updating the DB **is still a vulnerability**.

| Test Case | Condition | Expected |
| --- | --- | --- |
| No token | Unauthenticated call to `PATCH D42` | `401`; no side effect |
| Forged token/bad signature | Send invalid bearer token | No principal accepted; no side effect |
| Viewer updates | `T1` viewer member calls `document:update` | **DENY**, DB unchanged |
| Valid editor updates | `T1` editor, collaborator on D42, draft | **PERMIT** if all conditions hold |
| Editor deletes | Editor lacks `document:delete` | **DENY** |
| Valid tenant admin deletes | `T1` admin, draft, fresh MFA | May **PERMIT** |
| Tenant admin deletes without MFA | Has role but stale MFA | **DENY/step-up**, not deleted |
| Cross-tenant | `T1` admin acts on `T2` resource | **DENY** |
| Same-tenant IDOR | Editor on D42 updates unshared D43 | **DENY** |
| Forged owner in body | Client sends `ownerId=actorId` | Owner unchanged; no permission gained |
| Forged role/admin in body | Payload `role=tenant_admin` or `isAdmin=true` | No effect on decision |
| Forged tenant in body | `T2` resource with body/header claiming `T1` | Does not cross tenant scope |
| Edit system fields | PATCH includes `tenantId`, `acl`, `classification` | Rejected/unwritten per field policy |
| Mixed-field payload | One allowed field, one unauthorized field | No partial write under atomic contract |
| Archived document | Owner requests restricted update/read | **DENY** per illustrative policy |
| Locked document | Permitted editor but object is locked | **DENY** update |
| Restricted document | Actor lacks clearance | **DENY** despite role |
| Inactive membership | User left tenant, token still valid | **DENY** |
| Revoked ACL | Collaboration inactive, editor role remains | **DENY** update if not owner |
| Stale token claim | Old role in JWT already revoked in store | Does not keep granting against policy |
| Resource changed after check | D42 changes state before DB update | Blocked by conditional update/transaction |
| Role changed after check | Role removed before commit | Version/fence meets revocation contract |
| Missing `return` after DENY | Handler still calls repository in test | Integration test catches side effect |
| PDP error/timeout | No trustworthy result | **Fail closed**, do not execute |
| Policy not found | Undefined new action | **DENY by default** |
| 404/403 response | Out-of-scope private ID | No data or metadata leaked |
| Multi-tenant GET list | List/search query lacks scope filter | No unauthorized items/counts/snippets |
| GraphQL nested field | Object readable but `auditEvents` unauthorized | Proper field-level denial/filtering |
| GraphQL mutation bypass | Another resolver calls ORM directly | Detected/blocked by integration test |
| Legacy REST API v1 | Old route missing PEP | No bypass path exists |
| Batch mixing two tenants | One valid item, one out of scope | Out-of-scope item not executed |
| WebSocket private subscribe | Valid handshake but lacks topic permission | No unauthorized events emitted |
| WebSocket mid-session revoke | Role removed while subscribed | Stops stream per revocation contract |
| Internal RPC/service | Caller has mTLS but lacks business grant | **DENY** unauthorized action |
| Queue with `authorized=true` | Producer forges permit flag | Worker ignores forged flag |
| Worker runs after revoke | Job enqueued before role removal | Does not run unauthorized after revoke |
| Signed URL/export | Grant expired while URL still exists | Artifact policy/TTL/revocation enforced |
| Cache key missing tenant | T1 cache used for T2 | No cross-tenant cache leak |
| Cache key missing action | Read PERMIT reused for delete | **DENY** |
| DB role BYPASSRLS | Regular API has overly broad credentials | Caught by config/tests; never used for API |
| Mandatory audit failure | Unable to log before sensitive data | Blocked or durable audit ensured |
| Concurrent write | Two PATCHes with same version | No overwrite violating concurrency contract |
| Arbitrary admin override | Header `X-Superuser=true` | No bypass; only dedicated break-glass policy |

**Unit tests** check policy across actions/roles/objects/contexts. **Integration tests** run against the real server/router/GraphQL/gRPC with a database and controlled dependency mocks; assert **zero side effects** on DENY. For asynchronous workers, inspect queues, job statuses, and generated artifacts as well.

### 12.1. Negative Tests Are Especially Critical

Do not write only "admin has access" and "viewer has no access" tests. Mismatched `tenantId`, guessable IDs, invalid fields, expired roles, policy timeouts, concurrent requests, and legacy routes are far more valuable for catching real bypasses. Run tests using distinct identities, distinct tenants, and varied data so tests do not accidentally share the same owner.

## 13. Case Study

Tenant `T1` has private draft document `D42`, owned by Lan. Binh is an `editor` of T1 and an `editor` collaborator on D42. An is a `viewer` in T1. Document `D99` belongs to tenant `T2`. The backend exposes:

```text
PATCH  /tenants/:tenantId/documents/:id
DELETE /tenants/:tenantId/documents/:id
GET    /tenants/:tenantId/documents/:id
```

Every route runs `requireAuthenticated`, but the PATCH handler contains:

```ts
// Intentionally flawed for learner analysis:
if (req.user.isEditor || req.body.ownerId === req.user.id) {
  await documents.updateById(req.params.id, req.body);
}
return res.sendStatus(204);
```

**Questions:**

1. Why is this not a proper PEP, even though it checks `isEditor`?
2. How can An abuse `ownerId` in the body?
3. Can Binh edit document `D99` in tenant `T2` if the client sends `tenantId=T2`?
4. Why are `documents.updateById()` and `req.body` risky?
5. If the PDP returns `DENY` but the DB still updates before HTTP returns `403`, has the system enforced properly?
6. How would you fix this flow at the design level?

**Answers:**

1. `isEditor` is just a role flag without **tenant, object, action, or status**; meanwhile `req.body.ownerId` is entirely client-supplied. Always returning `204` also misreports outcomes when no update happened.
2. An can send `ownerId=An` so the `OR` branch evaluates true, even though the DB record never listed An as owner.
3. **No**. Membership in `T1` and a grant on `D42` do not apply to `T2/D99`; the server must verify the resource and scope.
4. `updateById()` lacks tenant/resource constraints, and passing the raw body can cause **mass assignment** of `ownerId`, `tenantId`, ACL, or classification. Use a field allowlist and conditional update.
5. **No**. An error response does not erase a side effect that already happened. Enforcement must block **before** the operation and guard state at commit.
6. Authenticate the actor; load membership and document within the tenant; fetch ACL/status from the server; map the fixed action `document:update`; call the PDP; **return immediately if not PERMIT**; validate fields; execute an atomic update constrained by tenant/version/conditions; audit and return the accurate outcome.

## 14. Implementation Checklist and Takeaways

Before shipping a new endpoint to production, check:

1. **Is there a specific action?** Never use `authenticated=true` or a generic `admin` role for all operations.
2. **Is there a server-side enforcement point?** Client-side guards only help UX; services/workers must block direct requests.
3. **Are subject and attributes trustworthy?** Actor/session, roles, tenant, resource owner, MFA, and policy come from verified sources.
4. **Are required function + object + field checks performed?** Never infer write permissions from a read permission.
5. **Are data paths and side effects protected?** Do not leak data before the PEP or enqueue jobs before checking.
6. **Is deny by default / fail closed accurate?** PDP/PIP failures, undeclared actions, missing grants, or expired ones must never grant access.
7. **Are concurrency and revocation protected?** Resources, memberships, ACLs, or policies can change between check and commit.
8. **Have alternate entry points been tested?** Legacy REST, GraphQL, gRPC, WebSockets, exports, workers, and caches.
9. **Does audit reflect true state?** Distinguish decision from DB commit, never log secrets, handle durable obligations.
10. **Do negative tests verify zero side effects?** Use different actors/tenants/objects, revoked roles, and simulated timeouts/races.

**Key takeaways:**

- **Authorization protects a system only when PERMIT/DENY is enforced on the server** where data is read or operations execute.
- **Authentication does not replace authorization**; RBAC supplies baseline permissions while ABAC/ACL/tenant/field policies constrain each action and resource.
- **Never trust the client on permissions**, including `isAdmin`, owner, tenant, MFA, or action; obtain subject, object, and context from authoritative sources.
- **Without a valid PERMIT, do not execute**, including on policy timeouts, corrupted PIP data, or unmapped actions. Protect every bypass path.
- **Checking before an operation is necessary but not always sufficient**: transactions, conditional updates, version fences, auditing, and revocation protect the moment the side effect actually occurs.
- **Protection must span REST, GraphQL, RPC, streams, jobs, caches, and derived data**; verify both returned responses and database state after denied requests.
