# Method Authorization — Method- and Action-Based Authorization on the Web

## Learning Objectives

After this lesson, learners will be able to:

1. Explain **method authorization** in web applications at two layers: authorization by **HTTP method + route/operation** and authorization at the **business/service method** actually executing the action.
2. Distinguish **GET, HEAD, OPTIONS, POST, PUT, PATCH, and DELETE** by HTTP semantics, never inferring `GET = public` or `POST = admin`; map every operation to a **canonical action/permission**.
3. Enforce at **server-side PEP/PDP/PIP**, combining role/RBAC, ABAC, tenant, ownership/ReBAC, object-level, field-level, state, and separation of duties (SoD).
4. Detect **Broken Function Level Authorization (BFLA)**, **Broken Object Level Authorization (BOLA/IDOR)**, method override/tunneling, route aliases, fallbacks, proxy rewrites, and bypasses of UI/router-only protections.
5. Write handlers, TypeScript policies, illustrative Spring method security, scoped/conditional SQL DML, and direct HTTP test suites following **deny by default / fail closed** and TOCTOU prevention.

## 1. What is Method Authorization?

When a client sends a web request, the server knows at least the **HTTP method**, the **path**, the **authenticated principal**, and related data. Method authorization determines **who is allowed to invoke which operation**, rather than merely permitting a URL.

For example:

~~~http
GET /api/documents/D-101 HTTP/1.1
Authorization: Bearer <access-token>
~~~

and:

~~~http
DELETE /api/documents/D-101 HTTP/1.1
Authorization: Bearer <access-token>
~~~

Both requests share the same path yet represent **completely different actions**. Someone permitted to view a document is not automatically permitted to delete it.

**Principle:** The server must map the request to a **business operation** and verify the exact action, resource, and context before reading data or producing side effects.

### Two Commonly Confused Layers

| Layer | What does "Method" mean? | Example |
| --- | --- | --- |
| **HTTP method authorization** | HTTP verb + route/endpoint the subject is permitted to call | `GET /documents/:id` requires `document.read`; `DELETE ...` requires `document.delete` |
| **Service/method-level authorization** | The real business function executing the command is also protected | `DocumentService.delete(id, actor)` must check permissions before deleting, even if called directly by a worker |

In Web authorization, these two layers **complement** each other. Checking only at the route when another call path reaches the service creates a bypass; placing annotations only on the service while the API serializes data before invoking the service also risks leaks.

### Interpreting Through the Authorization Model

~~~text
Subject:     Lan, tenant_editor at T-A
Action:      document.updateContent
Resource:    D-101 belonging to T-A, owner Lan, status=draft
Context:     authenticated request, active membership, current policy
HTTP method: PATCH
Route:       /api/documents/D-101/content

Final Permit only when:
  token/session and principal are valid;
  this PATCH operation maps to document.updateContent;
  role grants permission for the right tenant;
  Lan holds an authorized relationship on D-101;
  state and all other conditions pass;
  PEP actually enforces on the server.
~~~

The HTTP method is **an input for selecting the operation**, whereas Permit comes from **the policy for the specific action/resource**. There is no rule like "every PATCH is allowed for an editor" if a PATCH endpoint changes owner or workflow approval.

## 2. Understanding HTTP Method Semantics Correctly

| HTTP method | Common use | Core HTTP properties | Authorization risk |
| --- | --- | --- | --- |
| **GET** | Read a representation | *Safe*, *idempotent* per HTTP semantics | IDOR/BOLA reads, sensitive data leaks, non-standard GET with side effects |
| **HEAD** | Metadata of GET, no response body | *Safe*, *idempotent* | Leaking existence, ETag, size, resource status |
| **OPTIONS** | Query capabilities/communication options; CORS preflight | *Safe*, *idempotent* | Confusing CORS with permissions, exposing endpoint capabilities |
| **POST** | Process per resource semantics; typically create/command | Usually **not** idempotent by default | Can be approve, grant role, transfer, export, not just create |
| **PUT** | Create/replace target resource state per contract | *Idempotent* in intended effect | Overwriting sensitive fields, changing owner/tenant via replace |
| **PATCH** | Apply partial modification | Not idempotent by default; **can** be designed idempotently | Mass assignment, sensitive JSON Patch paths, workflow bypass |
| **DELETE** | Request deletion of target resource | *Idempotent* in intended effect | Unauthorized deletion, cross-tenant, retention/legal hold |

**Safe** means the client does not *request* a server state change via that method per HTTP semantics; it does not mean the response is non-sensitive. **Idempotent** means multiple identical requests have the same *intended effect* as a single request; it does not mean checking permissions once is enough.

A GET may still generate logs, metrics, or incidental side effects depending on infrastructure; **never design GET to actively transfer money, delete data, or approve** while relying on the assumption that "GET is safe."

### HTTP Methods Do Not Map One-to-One to Permissions

For example:

~~~text
GET  /documents/:id                 -> document.read
HEAD /documents/:id                 -> document.metadata.read
GET  /documents/:id/attachments/:f  -> attachment.download
POST /documents                     -> document.create
PUT  /documents/:id                 -> document.replace
PATCH /documents/:id/content        -> document.updateContent
POST /documents/:id/approve         -> document.approve
POST /documents/:id/export          -> document.export
DELETE /documents/:id               -> document.delete
~~~

A **GET download** can carry a different permission from GET metadata. A **POST approve** is not permitted merely via `document.create`. The server needs a reviewed **operation → canonical action catalog**.

## 3. Authentication Differs from Method Authorization

Authentication answers: **Who is calling?** Authorization answers: **Is that person allowed to execute this operation on this resource under these conditions?**

~~~text
Authentication:
  Valid token -> actor = Minh

Authorization:
  PATCH /documents/D-101/content
  -> action = document.updateContent
  -> Does Minh have permission?
  -> Which tenant does D-101 belong to?
  -> Does Minh have ownership/relationship?
  -> Is D-101 in an editable state?
~~~

A valid token whose role only holds `document.read` **does not grant** PATCH, DELETE, or POST approve. Conversely, an actor holding the editor role in tenant `T-A` cannot use that role to perform operations on objects in `T-B`.

### Sample Policy

~~~text
PERMIT document.updateContent IF
  actor authenticated
  AND activeMembership(actor, document.tenantId)
  AND verifiedTenant == document.tenantId
  AND roleGrants(actor, document.tenantId, document.updateContent)
  AND actor.id == document.ownerId
  AND document.status == draft
  AND noApplicableExplicitDeny
  AND mandatoryObligationsSatisfied

ELSE: do not execute.
~~~

This policy is for this lesson's example, not a universal policy: some systems let a project editor edit another user's document, or require step-up for restricted data. However, **every exception must be explicitly defined in server policy**, never turned into "has editor role so skip ownership."

## 4. BFLA, BOLA, and Method Authorization

### Broken Function Level Authorization (BFLA)

User Minh is only a viewer. The UI does not show a "Delete" button, yet the backend exposes:

~~~http
DELETE /api/documents/D-101 HTTP/1.1
Authorization: Bearer <valid-viewer-token>
~~~

If the server only checks that the token is valid, Minh can delete it. **The vulnerability is missing action/function authorization** for `document.delete`.

### Broken Object Level Authorization (BOLA/IDOR)

Lan is allowed to PATCH their own document `D-101` but changes the URL to someone else's `D-102`:

~~~http
PATCH /api/documents/D-102/content HTTP/1.1
Authorization: Bearer <valid-editor-token>
Content-Type: application/json

{"title":"Edit someone else's document"}
~~~

If the handler only checks the editor role, the server may modify an unauthorized document. **The vulnerability is missing object/resource authorization.**

### Both Controls Must Coexist

| Actor | Method/operation | Resource | Function permission | Object permission | Outcome |
| --- | --- | --- | --- | --- | --- |
| Minh viewer | GET/read | Shared D-101 | Yes | Yes | May Permit |
| Minh viewer | PATCH/update | D-101 | No | Maybe | Deny |
| Lan editor | PATCH/update | Own D-101 | Yes | Yes | May Permit |
| Lan editor | PATCH/update | Someone else's D-102 | Yes | No | Deny |
| Lan editor T-A | DELETE/delete | D-B9 tenant T-B | Depends on role | Different tenant | Deny |
| Admin | POST/approve | Document admin created | Maybe | SoD failed | Deny |

**Unacceptable:** checking action in the router in one place while checking object on the client; or checking object in the service without distinguishing methods/commands.

## 5. Designing a Route–Method–Action Matrix

An API needs an explicit operation catalog:

| HTTP method | Route | Canonical action | Typical domain conditions |
| --- | --- | --- | --- |
| `GET` | `/documents/:id` | `document.read` | Membership, owner/ACL, fields |
| `HEAD` | `/documents/:id` | `document.metadata.read` | Do not leak out-of-scope metadata |
| `POST` | `/documents` | `document.create` | Create permission in target tenant/project |
| `PUT` | `/documents/:id` | `document.replace` | Full representation replacement permission, field allowlist |
| `PATCH` | `/documents/:id/content` | `document.updateContent` | Editor/owner/draft |
| `POST` | `/documents/:id/approve` | `document.approve` | Approver, pending, SoD, step-up |
| `POST` | `/documents/:id/export` | `document.export` | Export scope, permission, classification, quota |
| `DELETE` | `/documents/:id` | `document.delete` | Delete role, retention/hold, owner/approval |
| `GET` | `/documents/:id/files/:f` | `attachment.download` | File belongs to document, tenant, ACL |
| `POST` | `/tenants/:tid/members/:uid/roles` | `membership.grantRole` | Grantable role, tenant, approval, SoD |

### Do Not Rely Only on the Method

Unsafe:

~~~ts
// WRONG: every GET is public read, every POST is simple create.
if (req.method === "GET") return next();
if (req.method === "POST" && user.role === "editor") return next();
~~~

If `POST /approve` uses the same "editor can POST" check, BFLA occurs. If `GET /audit` lets every authenticated user through, audit data can leak.

### Do Not Rely Only on the URL

Unsafe:

~~~ts
// WRONG: inspects path only, ignores operation.
if (req.path.startsWith("/documents/") && hasDocumentReadPermission) {
  next();
}
~~~

`DELETE /documents/:id` shares that prefix. Route matching must match **method, route pattern, and canonical business operation**.

### Do Not Infer Permissions from Router Handler Names

An `updateDocument` handler could simultaneously modify `status`, `ownerId`, and content if it uses the raw body. The method name "update" does not prove it only performs `document.updateContent`. Explicitly define the **business contract and field allowlist**.

## 6. Safe Request Processing Order

~~~mermaid
flowchart TD
    C["Browser / Mobile / API client"] --> G["Ingress/Gateway"]
    G --> M["Normalize method/path per routing policy"]
    M --> A["Authenticate caller + token/session"]
    A --> R["Match exact method + route -> canonical action"]
    R --> P["PEP: resolve target object, tenant, membership"]
    P --> D["PDP: action + RBAC + ABAC + ReBAC + SoD"]
    D --> Q{"Final Permit?"}
    Q -->|"No / error"| X["Deny/Fail closed; no side effect"]
    Q -->|"Yes"| O["Enforce obligations + field allowlist"]
    O --> W["Business service + conditional transaction"]
    W --> H["Authorized response + audit"]
~~~

In practice, a router may match before authentication to locate middleware; the diagram describes **logical dependencies**, not forcing every framework into one physical execution order. What matters is that **no sensitive resource data or side effects are served before the final policy passes**.

### PEP/PDP/PIP/PAP Responsibilities

| Component | Responsibility |
| --- | --- |
| **PEP (Policy Enforcement Point)** | Gates execution, blocks Deny/Indeterminate or policy errors |
| **PDP (Policy Decision Point)** | Evaluates canonical action over subject/resource/context |
| **PIP (Policy Information Point)** | Loads roles, memberships, owner, tenant, object relations, state |
| **PAP (Policy Administration Point)** | Defines policies, permission catalog, method mappings, versions |
| **Business layer** | Executes the exact intended operation without overreaching |
| **Data layer** | Scoped queries, concurrency/version/transaction, row/field defense |

**The PEP must never treat an `allowed=true` flag from the body/browser as a PDP decision.** Principal and permissions must come from trusted sources.

## 7. Client-Side Checks Only Support UX

The frontend may render:

~~~tsx
function DocumentActions(props: {
  canRead: boolean;
  canUpdate: boolean;
  canDelete: boolean;
}) {
  return (
    <div>
      {props.canRead && <a href="/documents/D-101">View</a>}
      {props.canUpdate && <button>Edit</button>}
      {props.canDelete && <button>Delete</button>}
    </div>
  );
}
~~~

This is a **UX guard**, not a security boundary. Users can still send POST, PATCH, or DELETE directly via an HTTP client or modify JavaScript. The backend must check method/action on every request.

### When the API Returns Capabilities

~~~json
{
  "documentId": "D-101",
  "capabilities": {
    "read": true,
    "updateContent": false,
    "approve": false,
    "delete": false
  }
}
~~~

Capabilities help the UI explain state, but they can become stale when roles, owners, policies, or document status change. When a user clicks a button, **the server re-evaluates permissions**; never treat client-returned capabilities as authority.

## 8. HTTP Method Override/Tunneling and Routing Mismatch

Some stacks allow the actual HTTP method to be **logically replaced** by a header, query parameter, or form field:

~~~http
POST /api/documents/D-101 HTTP/1.1
X-HTTP-Method-Override: DELETE
Content-Type: application/json

{"reason":"cleanup"}
~~~

Or:

~~~text
POST /documents/D-101?_method=DELETE
POST body: _method=DELETE
~~~

If the gateway checks only **POST** while the downstream framework interprets it as **DELETE**, method authorization can be bypassed.

### Two Safe Approaches

1. **Do not support method override:** explicitly reject/ignore override headers/forms/queries under a unified configuration, with no downstream middleware reinterpreting them.
2. **If supported for legacy needs:** specify exactly which methods may be overridden, normalize **before selecting action/authorization**, enforce the **effective method** at the PEP, and ensure gateway and service agree on one method.

**Stripping headers on the frontend is insufficient**, because other clients can send them directly. Never allow `POST` to enter a `DELETE` operation on POST permissions alone.

### Proxies and Frameworks Can Disagree

- Reverse proxy rewrites the path or method before reaching the app.
- Framework automatically handles HEAD using GET logic.
- Router accepts trailing slashes, path casing, URL encoding, or different aliases.
- An authz middleware runs **before** a layer that swaps the method, and the later layer runs a different command.

**Disagreement in normalization/matching between the authorizing component and the executing component** risks method confusion. Maintain a canonical method/route/action contract across ingress–router–service.

## 9. HEAD: Even Without a Body, Information Can Leak

Per HTTP, HEAD can return headers identical to GET without a response body. Fields such as:

~~~http
HTTP/1.1 200 OK
Content-Length: 93471
ETag: "doc-private-v14"
Last-Modified: Sat, 28 Nov 2026 10:00:00 GMT
~~~

can reveal that a document exists, its size, and when it was modified. Thus **HEAD is not public by default**.

### Two Valid Designs

- Bind HEAD to the **same read controls** as GET and return no body.
- Define a separate `document.metadata.read` if metadata has a different permission scope; ensure no data leaks via GET/HEAD aliases or fallbacks.

**Framework warning:** Many routers automatically satisfy HEAD using the GET handler. If only GET is guarded by a middleware that omits HEAD, behavior can depend on how the framework matches routes. Always test HEAD, especially `200/404`, ETag, Content-Length, and caching.

### HEAD Must Not Modify Resources

Never implement patterns like:

~~~text
HEAD /documents/:id/approve -> approve document
~~~

This introduces side effects violating HTTP semantics and risks accidental triggers from crawlers, proxies, or automated clients. Approval requires a POST command and a dedicated action/permission.

## 10. OPTIONS, CORS Preflight, and API Permissions

A browser may send a preflight:

~~~http
OPTIONS /api/documents/D-101 HTTP/1.1
Origin: https://app.example.test
Access-Control-Request-Method: DELETE
Access-Control-Request-Headers: authorization,content-type
~~~

**OPTIONS/preflight does not execute DELETE.** A CORS response allowing a browser from a configured origin to attempt DELETE **does not mean** the actor holds `document.delete` permission.

### Do Not Confuse the Two Decisions

| Check type | Question |
| --- | --- |
| **CORS policy** | Which origins/headers/methods is the browser permitted to send or read responses for? |
| **Method authorization** | Does the actor have permission to execute DELETE on this specific document? |

Even when preflight succeeds, the **actual DELETE request** still requires authentication and authorization. Conversely, CORS blocking a browser does not make the endpoint safe against CLIs, services, or scripts not bound by browser CORS.

### Preflight Does Not Necessarily Carry a Bearer Token/Cookie Like the Actual Request

A design may let preflight pass through CORS middleware **without requiring user authentication**, returning a minimal response, provided it ensures:

- Preflight **produces no business side effects**.
- No sensitive resource data is returned.
- Preflight is never treated as proof that the user is allowed the action.
- The actual request still passes authentication and scope/function/object authorization.

If the application has custom business OPTIONS endpoints beyond preflight, they still need threat modeling and access policies.

## 11. GET Must Not Perform Sensitive Business Mutations

The following URLs are anti-patterns:

~~~text
GET /orders/ORD-9/approve
GET /users/U-7/delete
GET /admin/grant-role?userId=U-7&role=admin
~~~

They can be triggered by crawlers, prefetchers, link previews, browser history, monitoring, or forged requests. Attaching side-effecting actions to GET not only violates HTTP semantics but also complicates CSRF and permission mapping.

### Better Pattern

~~~text
GET  /orders/ORD-9                 -> order.read
POST /orders/ORD-9/approve         -> order.approve
DELETE /users/U-7                  -> user.delete
POST /tenants/T-A/members/U-7/roles -> membership.grantRole
~~~

**Do not assume switching GET to POST is enough.** POST must still authenticate the actor, check permissions, object, tenant, workflow/SoD, CSRF where applicable, and protect the transaction.

### GET Downloads and GET Exports

A `GET /reports/export.csv` can return large volumes of sensitive data. Even as GET, it requires `report.export` (or `report.download`) per policy rather than defaulting to `report.read`. What counts as "read" vs. "export" must be defined based on data risk.

### Never Put Tokens/Secrets in URLs

Query strings easily end up in browser history, logs, or referrers. For sensitive operations, never use `GET /grant?secret=...` to accept credentials or authorize actions solely via URL.

## 12. PUT, PATCH, and Mass Assignment

**PUT** generally carries semantics of replacing the representation of the target resource; **PATCH** applies partial modifications. However, **which fields are editable is always decided by server policy**.

### Attack Payload

~~~http
PATCH /api/documents/D-101/content HTTP/1.1
Authorization: Bearer <editor-token>
Content-Type: application/json

{
  "title": "Valid content",
  "ownerId": "attacker",
  "tenantId": "T-B",
  "status": "approved",
  "accessLevel": "public"
}
~~~

If the handler uses `db.update(id, req.body)`, an editor can change ownership, tenant, approval status, or access level. This is **mass assignment** and a **function-level bypass** even if the PATCH route already requires `document.updateContent`.

### Checking Fields on the Server

~~~ts
type UpdateContentInput = { title: string };

function parseUpdateContentInput(body: unknown): UpdateContentInput {
  if (body === null || typeof body !== "object" ||
      Array.isArray(body)) {
    throw new Error("INVALID_BODY");
  }
  const obj = body as Record<string, unknown>;
  const keys = Object.keys(obj);
  if (keys.length !== 1 || keys[0] !== "title") {
    throw new Error("UNSUPPORTED_FIELDS");
  }
  if (typeof obj.title !== "string" ||
      obj.title.trim().length < 1 ||
      obj.title.length > 200) {
    throw new Error("INVALID_TITLE");
  }
  return { title: obj.title.trim() };
}
~~~

This function **only validates the payload**; it grants no authorization. Both **method/action permission** and **field allowlisting** are needed. `PUT /documents/:id` must likewise never change `ownerId` or `tenantId` simply because the body is a "full representation."

### JSON Patch Requires Per-Path Checks

With `Content-Type: application/json-patch+json`:

~~~json
[
  { "op": "replace", "path": "/title", "value": "Allowed" },
  { "op": "replace", "path": "/ownerId", "value": "attacker" }
]
~~~

Policy must inspect **every supported operation/path**, not merely valid JSON structure. Reject the entire patch if it contains an unauthorized path. Never trust a client-sent `allowedPaths` field. Variants like `merge-patch`, nested objects, and array indices also require schema-specific allowlists.

## 13. DELETE: Deleting with the Right Action, Object, and State

DELETE is typically used to remove a resource. An `editor` role with content-editing permission does not automatically hold `document.delete`.

~~~text
PERMIT document.delete IF
  actor authenticated
  AND active membership in right tenant
  AND hasPermission(document.delete)
  AND isDirectOwner(actor, document) or corresponding grant
  AND document.status != approved/locked (per example policy)
  AND document.legalHold == false
  AND deleteApprovalVerified if required
  AND mandatoryAuditReady
~~~

### Idempotent Does Not Mean Skip Re-Checking

Two identical DELETE requests may have the same **intended effect**, yet every request must still be evaluated against policy:

~~~text
T1: Lan has delete permission, deletes D-101.
T2: Admin revokes Lan's delete permission.
T3: Lan resends DELETE D-101.
~~~

Never treat "already deleted" as an excuse to skip authentication/authorization and leak object information; returning `204` or `404` depends on the contract and privacy policy. With soft delete, restore/purge are **separate actions** with different retention/approval rules from regular deletion.

### Deleting Files or Cascades

Deleting a document may delete attachments and emit events. The PEP must guard the **related set of side effects**, not just the primary row. If object storage/workers carry broad technical privileges, deletion messages must include provenance and trusted scope.

## 14. POST Commands Do Not Share Permissions with POST Create

An API may use POST for:

~~~text
POST /documents                     -> document.create
POST /documents/D-101/comments      -> comment.create
POST /documents/D-101/approve       -> document.approve
POST /documents/D-101/share         -> document.share
POST /documents/D-101/transfer      -> document.transferOwnership
POST /documents/D-101/export        -> document.export
POST /documents/D-101/restore       -> document.restore
~~~

**There is no safe `POST_ALLOWED` permission covering all of these actions.** Someone permitted to comment is not permitted to share, approve, restore, or transfer ownership.

### Method + Path Must Map to an Action *Before* Execution

~~~text
if POST /documents/:id/approve
  action = document.approve

if POST /documents/:id/transfer
  action = document.transferOwnership

if POST /documents/:id/export
  action = document.export
~~~

**If an operation is unrecognized**, there is no explicit allow; never fall back to `document.create` or `document.write`.

## 15. TypeScript: Unified Policy Across Web Methods

The example below is an **illustrative policy**: the actor is authenticated on the server; membership, resource, and context are loaded from a trusted PIP/database. Actions are separated explicitly instead of letting the HTTP method decide everything.

### Data Types

~~~ts
type DocumentAction =
  | "document.read"
  | "document.updateContent"
  | "document.approve"
  | "document.delete";

type Role = "viewer" | "editor" | "approver" | "owner_manager";

type Actor = {
  id: string;
  authenticated: boolean;
};

type Membership = {
  userId: string;
  tenantId: string;
  status: "active" | "suspended";
  roles: readonly Role[];
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  createdBy: string;
  // Share relations resolved on server/PIP, never taken from body.
  sharedReaderIds: readonly string[];
  title: string;
  status: "draft" | "pending" | "approved" | "archived";
  classification: "normal" | "restricted";
  legalHold: boolean;
  version: number;
};

type VerifiedContext = {
  tenantId: string;
  stepUpVerified: boolean;
  explicitDeny: boolean | null;
  mandatoryAuditReady: boolean;
};

type Decision =
  | { effect: "Permit"; ruleId: string }
  | { effect: "Deny"; reasonCode: string };

const ROLE_ACTIONS: Readonly<Record<Role, readonly DocumentAction[]>> = {
  viewer: ["document.read"],
  editor: ["document.read", "document.updateContent"],
  approver: ["document.read", "document.approve"],
  owner_manager: [
    "document.read",
    "document.updateContent",
    "document.delete"
  ]
};
~~~

### Object/Action/Tenant Policy, Default Deny

~~~ts
function decideDocumentAction(input: {
  actor: Actor;
  action: string;
  document: Document;
  membership: Membership | null;
  context: VerifiedContext;
}): Decision {
  const { actor, action, document, membership, context } = input;
  const deny = (reasonCode: string): Decision => ({
    effect: "Deny", reasonCode
  });

  if (!actor.authenticated) return deny("UNAUTHENTICATED");
  if (!membership ||
      membership.userId !== actor.id ||
      membership.tenantId !== document.tenantId ||
      membership.status !== "active" ||
      context.tenantId !== document.tenantId) {
    return deny("TENANT_OR_MEMBERSHIP_MISMATCH");
  }
  if (context.explicitDeny === null) {
    return deny("DENY_POLICY_UNVERIFIED");
  }
  if (context.explicitDeny) return deny("EXPLICIT_DENY");

  const supportedActions: readonly string[] = [
    "document.read", "document.updateContent",
    "document.approve", "document.delete"
  ];
  if (!supportedActions.includes(action)) return deny("ACTION_UNKNOWN");
  const canonicalAction = action as DocumentAction;

  const hasFunctionPermission = membership.roles.some(role =>
    ROLE_ACTIONS[role]?.includes(canonicalAction) === true
  );
  if (!hasFunctionPermission) return deny("FUNCTION_PERMISSION_MISSING");

  if (canonicalAction === "document.read") {
    const objectReadAllowed = document.ownerId === actor.id ||
      document.sharedReaderIds.includes(actor.id);
    if (!objectReadAllowed) return deny("READ_OBJECT_SCOPE_REQUIRED");
    // Simple policy: only direct owner can read restricted.
    if (document.classification === "restricted" &&
        (document.ownerId !== actor.id ||
         !context.stepUpVerified)) {
      return deny("RESTRICTED_READ_DENIED");
    }
    return { effect: "Permit", ruleId: "read-document.v1" };
  }

  if (canonicalAction === "document.updateContent") {
    if (document.ownerId !== actor.id) return deny("OWNER_REQUIRED");
    if (document.status !== "draft") return deny("DRAFT_REQUIRED");
    return { effect: "Permit", ruleId: "update-owned-draft.v1" };
  }

  if (canonicalAction === "document.approve") {
    if (document.status !== "pending") return deny("PENDING_REQUIRED");
    if (document.createdBy === actor.id) return deny("SELF_APPROVAL");
    if (!context.stepUpVerified) return deny("STEP_UP_REQUIRED");
    if (!context.mandatoryAuditReady) {
      return deny("AUDIT_OBLIGATION_UNAVAILABLE");
    }
    return { effect: "Permit", ruleId: "approve-independent.v1" };
  }

  if (canonicalAction === "document.delete") {
    if (document.ownerId !== actor.id) return deny("OWNER_REQUIRED");
    if (document.legalHold) return deny("LEGAL_HOLD");
    if (document.status !== "draft") return deny("DELETE_NOT_ALLOWED");
    if (!context.stepUpVerified) return deny("STEP_UP_REQUIRED");
    if (!context.mandatoryAuditReady) {
      return deny("AUDIT_OBLIGATION_UNAVAILABLE");
    }
    return { effect: "Permit", ruleId: "delete-owned-draft.v1" };
  }
  return deny("NO_EXPLICIT_ALLOW");
}
~~~

**Key definitions in the example:**

- `ROLE_ACTIONS` is an **illustrative** role–action catalog, not a system-wide default role set.
- `actor.id` and membership come from authentication/IAM; **never take `userId` or `role` from the request body**.
- `document` must resolve to the real tenant/object, never constructed from hidden fields.
- `explicitDeny` must be evaluated per applicable policy; `null` means unverified and therefore **never Permit**.
- `read` also requires a direct relationship or PIP-verified `sharedReaderIds`; products with project/folder graphs must verify relationships and inheritance per policy. Never take share arrays from client payloads.
- `mandatoryAuditReady` is only a policy precondition; **the PEP must actually fulfill the audit obligation**.
- `Permit` at PDP evaluation time does not skip commit-time transactions/data checks.

### Why Not Use `actor.role` Directly?

A person may hold multiple roles across multiple tenants, or have role hierarchies and temporary delegations. Role is an attribute of the **subject within a verified scope**, not a global flag sent from the UI.

## 16. Server-Side Route Mapping: Actions Are Not Client-Chosen

A reviewable approach is declaring routes explicitly, each bound to a canonical action:

~~~ts
type RouteOperation = {
  httpMethod: "GET" | "PATCH" | "POST" | "DELETE";
  routeTemplate: string;
  action: DocumentAction;
};

const DOCUMENT_OPERATIONS: readonly RouteOperation[] = [
  {
    httpMethod: "GET",
    routeTemplate: "/documents/:id",
    action: "document.read"
  },
  {
    httpMethod: "PATCH",
    routeTemplate: "/documents/:id/content",
    action: "document.updateContent"
  },
  {
    httpMethod: "POST",
    routeTemplate: "/documents/:id/approve",
    action: "document.approve"
  },
  {
    httpMethod: "DELETE",
    routeTemplate: "/documents/:id",
    action: "document.delete"
  }
];
~~~

**This catalog is illustrative**: the framework/router is responsible for matching route patterns and HTTP methods; do not take `req.path` and string-compare literally against `"/documents/:id"`. The handler receives the **action fixed by the route definition**, never using `req.body.action` to select a weaker permission.

### Middleware Can Help, but Is Insufficient for All Domain Policies

~~~ts
// Pseudocode: checkedOperation is produced on the server at route registration.
function requireMethodAuthorization(
  checkedOperation: RouteOperation
) {
  return async (req: Request, res: Response, next: NextFunction) => {
    try {
      const actor = await requireAuthenticatedActor(req);
      const tenantId = await resolveVerifiedTenant(req, actor);
      const document = await loadDocumentWithinTenant(
        req.params.id, tenantId
      );
      if (!document) return res.sendStatus(404);

      const membership = await loadTrustedMembership(actor.id, tenantId);
      const context = await buildTrustedContext(
        actor, checkedOperation.action, document
      );

      const decision = decideDocumentAction({
        actor: { id: actor.id, authenticated: true },
        action: checkedOperation.action,
        document,
        membership,
        context
      });

      if (decision.effect !== "Permit") {
        return res.sendStatus(403);
      }

      // Store context on server; never re-read from client payload.
      res.locals.authorizedOperation = {
        actorId: actor.id,
        tenantId,
        action: checkedOperation.action,
        documentId: document.id,
        expectedVersion: document.version,
        policyRule: decision.ruleId
      };
      return next();
    } catch {
      return res.sendStatus(503); // Never fail open.
    }
  };
}
~~~

`Request`, `Response`, and `NextFunction` here are hypothetical framework/adapter types, **not standalone runnable code**. Returning `403` vs. `404` depends on privacy policy, never leaking cross-tenant objects.

### Attaching Routes Properly to Avoid Missing Checks

~~~ts
// Express-style pseudocode. Real handlers must use transactions.
router.get(
  "/documents/:id",
  requireMethodAuthorization(DOCUMENT_OPERATIONS[0]),
  readDocumentHandler
);

router.patch(
  "/documents/:id/content",
  requireMethodAuthorization(DOCUMENT_OPERATIONS[1]),
  updateDocumentContentHandler
);

router.post(
  "/documents/:id/approve",
  requireMethodAuthorization(DOCUMENT_OPERATIONS[2]),
  approveDocumentHandler
);

router.delete(
  "/documents/:id",
  requireMethodAuthorization(DOCUMENT_OPERATIONS[3]),
  deleteDocumentHandler
);
~~~

In production, avoid using **error-prone array indices** to attach security: build a registration helper taking `{ method, path, action, handler }` that automatically checks every route has an action. Here indices merely illustrate the structure.

**Never place an unguarded admin route after a public catch-all route**, or use "except listed routes" logic that auto-Permits new routes. Every sensitive operation needs explicit action mapping.

## 17. Placing Authorization in Service Methods to Prevent Bypasses

If the controller has middleware but the service can be called from elsewhere:

~~~text
HTTP Controller PATCH -> middleware (protected) -> DocumentService.update
GraphQL Mutation -------------------------------> DocumentService.update
Worker Job -------------------------------------> DocumentService.update
Internal RPC -----------------------------------> DocumentService.update
~~~

then **GraphQL, workers, or RPC** can bypass HTTP router permission checks.

### Recommended Service Method Contract

~~~ts
type TrustedCommandContext = {
  actorId: string;
  tenantId: string;
  authenticated: true;
  // Server-created. Never let client choose permissions.
  principalType: "user" | "service";
};

async function updateDocumentContentCommand(input: {
  trustedContext: TrustedCommandContext;
  documentId: string;
  title: string;
  expectedVersion: number;
}) {
  const { trustedContext, documentId } = input;

  // Domain service rechecks current authority per policy.
  const facts = await domainPip.loadAuthorizationFacts({
    actorId: trustedContext.actorId,
    tenantId: trustedContext.tenantId,
    documentId
  });
  const decision = decideDocumentAction({
    actor: { id: trustedContext.actorId, authenticated: true },
    action: "document.updateContent",
    document: facts.document,
    membership: facts.membership,
    context: facts.verifiedContext
  });
  if (decision.effect !== "Permit") {
    throw new AccessDeniedError();
  }

  return await repository.updateOwnedDraftConditionally({
    actorId: trustedContext.actorId,
    tenantId: trustedContext.tenantId,
    documentId,
    expectedVersion: input.expectedVersion,
    title: input.title
  });
}
~~~

**Pseudocode:** `facts.document` must exist and match the tenant, and `title` must be validated. Service principals have their own policies; never accept `authenticated: true` supplied by the caller if the method is exposed directly across untrusted boundaries. Only adapters that have verified identity and constructed a trusted context may invoke domain commands.

### Avoiding Two Broken Organizational Patterns

1. **Controller check only:** the service exposes a public update-by-ID method that workers can invoke without permissions.
2. **Service check only:** the controller loads/serializes sensitive resources before calling the protected service.

Good design maps **data paths and side effects** at every layer, sharing one canonical policy with appropriate defense-in-depth.

## 18. Spring Method Security: Example in Java Systems

In Spring Security, **method security** can apply rules to service methods using annotations like `@PreAuthorize` when the corresponding mechanism is enabled.

~~~java
@Configuration
@EnableMethodSecurity
public class MethodSecurityConfig {
    // Configure appropriate security and authorization domain beans.
}
~~~

A service:

~~~java
@Service
public class DocumentService {
    private final DocumentRepository repository;

    public DocumentService(DocumentRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize(
      "@documentAuthz.canUpdateContent(authentication, #tenantId, #id)"
    )
    @Transactional
    public DocumentDto updateContent(
        String tenantId,
        String id,
        UpdateTitleRequest request
    ) {
        // Repository must run conditional UPDATE by tenant/owner/
        // status/version; never trust owner/role in request payload.
        return repository.updateTitleConditionally(
            tenantId, id, request.title(), request.expectedVersion()
        );
    }
}
~~~

**Illustrative, not standalone compilable code:** `DocumentRepository`, `DocumentDto`, `UpdateTitleRequest`, and the `documentAuthz` bean must be defined. `documentAuthz.canUpdateContent` must verify the authenticated principal, verified tenant, action permission, and object owner/status/context. **Never simply return true because the URL contains PATCH.**

### Important Limitations of Method Security

- `@PreAuthorize` evaluates **before the method**. If permissions/ownership change between the check and commit, transactions/versions/conditional DML are still required.
- Method interception depends on proxies/aspects and configuration; **self-invocation** (one method calling another on the same object via `this`) may **bypass the proxy**, so annotations must never be assumed to guard every code path absolutely.
- Unmanaged methods, or direct repository calls from elsewhere, can bypass it.
- `@PostAuthorize` after side effects **is unsuitable as the sole gate for write commands**: checking after changes already occurred can be too late.
- Bean names, parameter metadata, and security context need integration testing; never rely on unresolved expressions defaulting to Allow.
- Methods returning lists and nested resources still require item/field-level policies.

**No annotation technology replaces authorization design by subject, action, resource, and tenant.** Annotations help standardize enforcement, but must combine with domain policy and the database.

## 19. SQL Guarding at the Write Point: Tenant, Role, Object, and State

Even after HTTP middleware Permits, a database DELETE/UPDATE can still execute **after the resource or permissions changed**. The database should enforce corresponding conditions at commit time.

### Illustrative PostgreSQL Schema

~~~sql
CREATE TABLE tenant_memberships (
    tenant_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('active', 'suspended')),
    PRIMARY KEY (tenant_id, user_id)
);

CREATE TABLE role_permissions (
    role_id TEXT NOT NULL,
    permission_id TEXT NOT NULL,
    PRIMARY KEY (role_id, permission_id)
);

CREATE TABLE tenant_role_assignments (
    tenant_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    role_id TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('active', 'revoked')),
    PRIMARY KEY (tenant_id, user_id, role_id),
    FOREIGN KEY (tenant_id, user_id)
      REFERENCES tenant_memberships(tenant_id, user_id)
);

CREATE TABLE documents (
    tenant_id TEXT NOT NULL,
    id TEXT NOT NULL,
    owner_id TEXT NOT NULL,
    created_by TEXT NOT NULL,
    title TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('draft', 'pending', 'approved', 'archived')),
    classification TEXT NOT NULL DEFAULT 'normal'
      CHECK (classification IN ('normal', 'restricted')),
    legal_hold BOOLEAN NOT NULL DEFAULT FALSE,
    version BIGINT NOT NULL DEFAULT 1,
    deleted_at TIMESTAMPTZ,
    PRIMARY KEY (tenant_id, id)
);

CREATE INDEX idx_documents_owner
    ON documents (tenant_id, owner_id, status);
~~~

**Composite key `(tenant_id, id)`** helps confine documents within a tenant. Real designs may use globally unique IDs; even then, all business queries must include appropriate **tenant/permission predicates**.

### PATCH updateContent with Conditional DML

~~~sql
UPDATE documents AS d
SET title = :validated_title,
    version = version + 1
WHERE d.tenant_id = :verified_tenant_id
  AND d.id = :document_id
  AND d.owner_id = :authenticated_actor_id
  AND d.status = 'draft'
  AND d.deleted_at IS NULL
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    JOIN tenant_role_assignments AS ra
      ON ra.tenant_id = m.tenant_id
     AND ra.user_id = m.user_id
    JOIN role_permissions AS rp
      ON rp.role_id = ra.role_id
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = :authenticated_actor_id
      AND m.status = 'active'
      AND ra.status = 'active'
      AND rp.permission_id = 'document.updateContent'
  )
RETURNING d.tenant_id, d.id, d.version;
~~~

Here `:verified_tenant_id` is the verified tenant context, not a self-declared header; `:authenticated_actor_id` comes from authentication; `:validated_title` has passed schema allowlisting. The driver must use **parameterized queries** rather than SQL string concatenation.

**If UPDATE returns 0 rows, never report success.** Causes may include revoked permission, different owner, status no longer draft, version conflict, or cross-tenant resource. The API must pick `403`/`404`/`409` per its non-disclosure contract.

### DELETE Must Also Have Its Own Preconditions

~~~sql
UPDATE documents AS d
SET deleted_at = CURRENT_TIMESTAMP,
    version = version + 1
WHERE d.tenant_id = :verified_tenant_id
  AND d.id = :document_id
  AND d.owner_id = :authenticated_actor_id
  AND d.status = 'draft'
  AND d.legal_hold = FALSE
  AND d.deleted_at IS NULL
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    JOIN tenant_role_assignments AS ra
      ON ra.tenant_id = m.tenant_id
     AND ra.user_id = m.user_id
    JOIN role_permissions AS rp
      ON rp.role_id = ra.role_id
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = :authenticated_actor_id
      AND m.status = 'active'
      AND ra.status = 'active'
      AND rp.permission_id = 'document.delete'
  )
RETURNING d.id, d.deleted_at, d.version;
~~~

This is **soft delete** in the example. Permanent deletion, cascading attachments, legal retention, and restore/purge workflows require distinct actions/policies. This SQL statement also does not enforce step-up/audit obligations or external permissions; the server must fully evaluate those before entering the transaction.

### Approve Is a Separate Transaction

~~~sql
UPDATE documents AS d
SET status = 'approved',
    version = version + 1
WHERE d.tenant_id = :verified_tenant_id
  AND d.id = :document_id
  AND d.status = 'pending'
  AND d.created_by <> :authenticated_actor_id
  AND d.deleted_at IS NULL
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    JOIN tenant_role_assignments AS ra
      ON ra.tenant_id = m.tenant_id
     AND ra.user_id = m.user_id
    JOIN role_permissions AS rp
      ON rp.role_id = ra.role_id
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = :authenticated_actor_id
      AND m.status = 'active'
      AND ra.status = 'active'
      AND rp.permission_id = 'document.approve'
  )
RETURNING d.id, d.status, d.version;
~~~

**Never use a title UPDATE under `document.updateContent` permission to set `status='approved'`.** That bypasses the dedicated permission of the approve method/command. For two-person approval workflows or hash/version checks, include those constraints in the transaction or an equivalent mechanism.

## 20. TOCTOU and Consistency Between Route Check and Execution Method

**Time-of-check/time-of-use** is the window between when the PDP returns Permit and when the side effect commits.

~~~text
T1: Lan has editor role, owns D-101, status=draft.
T2: PATCH /documents/D-101/content -> PDP Permit.
T3: Admin revokes editor role or changes D-101's owner.
T4: Handler runs UPDATE documents WHERE id='D-101'.

=> Risk of unauthorized write when pre-checked conditions have changed.
~~~

### Supporting Mechanisms

| Mechanism | What it protects | Note |
| --- | --- | --- |
| **Conditional DML** | Owner/tenant/status/version still match | May also need role/approval checks in the same transaction |
| **Optimistic locking** | Detects changed resource version | Does not replace object/tenant checks |
| **Row lock/transaction** | Serializes operations on relevant rows | Lock auth facts as policy requires |
| **Permission version** | Detects changed roles/grants | Requires PIP/IAM to expose trusted versions |
| **Idempotency key** | Retries do not duplicate side effects | Not authorization |
| **Transactional outbox** | Audit/events tied to DB commit | Needs retries, dedupe, and reliable delivery |

No single SQL statement prevents every race if roles live in an external IAM and resources in a separate DB. Define the **consistency model, revocation effective point, and re-evaluation points** commensurate with risk.

### Method-Level Annotations Do Not Automatically Solve TOCTOU

`@PreAuthorize` runs before the service method. If permissions/ownership change after the annotation executes, the repository must still bind conditions at the write point or the transaction must ensure suitable snapshots/locking.

### Reads Also Have Consistency Concerns

A GET document might check ownership at T1 while the document transfers tenants at T2. For sensitive data, define snapshot/freshness guarantees and never cache Permits indefinitely; not every read requires serializable isolation, yet **the risk must be explicitly managed**.

## 21. CSRF Differs from Method Authorization

A browser can automatically send cookies/sessions along with requests from an untrusted site. **Cross-Site Request Forgery (CSRF)** is a distinct problem from an actor lacking permissions.

### Example

~~~html
<!-- Third-party controlled page; illustrative risk example. -->
<form method="POST" action="https://app.example.test/documents/D-101/share">
  <input name="recipient" value="attacker">
</form>
~~~

If the browser automatically attaches the session cookie and the server lacks CSRF controls, the request can execute using the **user's existing permissions** without their intent.

### Both Layers Must Coexist

- **CSRF protection:** SameSite, anti-CSRF tokens, appropriate Origin/Referer validation, method contracts, and session handling.
- **Method/object authorization:** `document.share` action, role/grant/tenant, target document, recipient, policy.

CSRF defenses do not stop a viewer from calling share directly when the endpoint lacks authorization. Conversely, an actor permitted to share can still be exploited via CSRF if session-cookie workflows are unprotected.

### Safe Methods Must Truly Be Safe

If an app implements `GET /approve`, a link, crawler, or prefetcher can trigger the action regardless of CSRF tokens designed for POST. Never use GET/HEAD for commands causing business side effects.

### CORS Is Not Authorization

CORS only regulates part of **browser behavior during cross-origin access**. CLIs or services can still send requests even when Origin is disallowed. A CORS-allowed DELETE request still requires `document.delete` on the exact resource.

## 22. Method Override, Method Mapping, and Path Normalization

### Table of Discrepancies That Create Bypasses

| Layer | Differing behavior | Risk |
| --- | --- | --- |
| Reverse proxy | Rewrites `/v1/documents/:id` to `/documents/:id` | Rule exists on only one alias |
| Gateway | Sees only physical method POST | Downstream applies DELETE override |
| Framework router | HEAD auto-falls back to GET | HEAD lacks explicit policy |
| Router | Trailing slash, casing, encoded path | Route matches differently from policy |
| API versioning | `/v1` and `/v2` call same service | v2 lacks guard |
| Content type | JSON vs. form vs. multipart vs. JSON Patch | Different parsers for same command |
| RPC/GraphQL | Does not use HTTP verbs as domain actions | Routes bypass REST middleware |

### Consistent Normalization Policy

~~~text
1. Accept only supported methods; reject unknown methods.
2. Decide whether method override is enabled; align gateway and app.
3. Decode/normalize paths once per the routing contract.
4. Match exact method + route -> canonical action.
5. Never fall back to broad permissions when route is unrecognized.
6. Attach PEP to the executing operation and domain service.
7. Integration-test all aliases, trailing slashes, HEAD/OPTIONS,
   method overrides, and supported content types.
~~~

Not every system must **outright reject** encoded paths or trailing slashes; what matters is that policy and execution **interpret them identically** and no privileged unguarded route emerges.

### `X-HTTP-Method-Override` Can Be Legitimate

Some legacy clients lack PUT/PATCH/DELETE support and tunnel through POST. If the system allows that mechanism, **authorization must evaluate the effective business action**. Do not break legitimate clients arbitrarily without a migration path, but define and test it strictly.

## 23. HTTP Statuses: 401, 403, 404, 405, and 409

| Case | Typical HTTP status | Behavior to uphold |
| --- | --- | --- |
| Unauthenticated | `401 Unauthorized` | Do not execute operation; challenge if appropriate |
| Authenticated, lacks permission | `403 Forbidden` | Do not disclose unauthorized data |
| Resource non-existent / hidden per privacy policy | `404 Not Found` | Do not distinguish out-of-scope existence if contract requires |
| Unsupported HTTP method for target | `405 Method Not Allowed` | May send `Allow` header per HTTP contract |
| Bad payload / forbidden fields | `400/422` per API | Do not write fields outside allowlist |
| Resource version changed | `409 Conflict` or `412 Precondition Failed` | Do not commit stale UPDATE |
| PDP/PIP/DB unable to evaluate reliably | `503` or matching error code | **Never fail open** |

**405 vs. 403:** `405` generally indicates that the method is unsupported for the resource/route, whereas `403` indicates a valid method for which the subject lacks permission. However, **the ordering of 404/403/405 and header contents can reveal resources/routes**; design a consistent privacy policy.

### The `Allow` Header and Information Disclosure

For example:

~~~http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, PATCH, DELETE
~~~

The `Allow` header lists methods supported by the resource. It **does not mean the caller is granted permission** for all those methods. For sensitive endpoints, consider how non-existent routes or cross-tenant resources respond so method discovery cannot act as an oracle.

### Do Not Treat Response Status as Proof No Side Effect Occurred

A handler might run UPDATE and only then discover missing permissions and return 403. Tests must inspect DB, files, events/queues, external APIs, and caches—not just HTTP status.

## 24. GraphQL, gRPC, WebSockets, and Service Calls Not Using HTTP Verbs Directly

GraphQL typically sends multiple operations over a single POST endpoint:

~~~graphql
mutation {
  approveDocument(id: "D-101") {
    id
    status
  }
}
~~~

At the HTTP layer, this is POST `/graphql`. **Never use a "permitted to POST /graphql" permission to approve arbitrary documents.** Resolvers/domain commands must map to `document.approve` and enforce SoD/status/tenant.

### Same Business Operation Across Multiple Transports

| Transport | Operation | Canonical action |
| --- | --- | --- |
| REST | `POST /documents/:id/approve` | `document.approve` |
| GraphQL | `approveDocument(id)` | `document.approve` |
| gRPC | `DocumentService.Approve` | `document.approve` |
| WebSocket | `{"type":"document.approve"}` message | `document.approve` |
| Worker | `processApprovalJob` | `document.approve` per job identity/context |

Transports may have different authentication/protocols, yet the same action must enforce the **same domain policy** or an equally strict dedicated policy. Do not let WebSocket messages bypass checks just because the handshake was authenticated.

### Nested Field Resolvers

A root `GET document` or GraphQL `document(id)` may Permit while a `riskNote` field requires a separate permission. Root-level method authorization does not grant reading every field. Response DTOs/masking must be enforced on the server.

### Long-Lived WebSocket Connections

A user may open a connection while still an editor, and then get revoked. The server needs per-command/TTL/subscription revalidation policies when permissions change; `authorizedAtConnect=true` is not valid for the socket's entire lifetime.

## 25. List, Search, Bulk, and Export

A token/user with `document.read` does not mean the list API may fetch all documents and filter on the client.

~~~sql
-- WRONG: client-side filtering does not protect data.
SELECT * FROM documents;
~~~

A query must at minimum scope to the tenant:

~~~sql
SELECT d.id, d.title, d.status
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.tenant_id = d.tenant_id
 AND m.user_id = :authenticated_actor_id
 AND m.status = 'active'
WHERE d.tenant_id = :verified_tenant_id
  AND d.deleted_at IS NULL
ORDER BY d.id
LIMIT :page_size OFFSET :offset;
~~~

**This is not yet full object-level authorization**: you must add ACLs, ownership, project/folder relationships, restricted classifications, and explicit denies per policy. Apply filters before **counts, pagination, facets, snippets, and autocomplete** to avoid leaking hidden records.

### Bulk Actions

~~~http
PATCH /api/documents/bulk HTTP/1.1
Content-Type: application/json

{"documentIds":["D-101","D-102","D-B9"],"title":"Edited"}
~~~

Never Permit an entire batch because one document is valid. Two models:

1. **All-or-nothing:** check every item; roll back everything if any item is unauthorized.
2. **Partial:** check each item independently and commit only valid items; response must not leak metadata of unauthorized items.

**Method-level and object-level permissions must be applied per item** with appropriate transactions/freshness.

### Exports

`GET /documents` is a read while `POST /documents/export` is a sensitive export action. Regardless of HTTP method, exports must restrict:

- Row counts and allowed fields.
- Tenant/project/object scope.
- Actor/client permissions and API scopes.
- Job TTL and subsequent file downloads.
- Auditing, retention, and data exfiltration risk.

Never let a worker run with broad DB privileges and skip API-level conditions.

## 26. Files, Uploads, and Signed URLs Must Also Follow Operations

Endpoints:

~~~text
GET    /documents/D-101/files/F-7       -> attachment.download
POST   /documents/D-101/files           -> attachment.upload
DELETE /documents/D-101/files/F-7       -> attachment.delete
~~~

All touch `D-101` yet require different permissions. Someone allowed to download files must not automatically upload or delete files.

### Parent Relations Must Be Verified

For the request:

~~~http
DELETE /documents/D-101/files/F-B9 HTTP/1.1
Authorization: Bearer <valid-token>
~~~

The server must check:

1. `F-B9` actually belongs to `D-101` in the DB, not merely because the URL contains both IDs.
2. Both document and attachment belong to the right tenant.
3. Actor has `attachment.delete` permission and matching object-level ACL.
4. File is not under legal hold/retention restriction.
5. Operation mutates only the target file; audit actor/resource/tenant/outcome.

A signed URL issued for GET may remain valid until its TTL if storage does not support instant revocation. Select TTLs/bindings per risk; **never issue signed URLs merely because the UI displays a Download button**.

### Upload Does Not Equal Update Document

`POST /documents/:id/files` can be abused to write files into unauthorized projects, overwrite object keys, or attach restricted files. The server must generate keys/names and scope from trusted sources, enforce upload permission on the right parent, and cap types/sizes/quotas per policy.

## 27. Caching, ETags, and Conditional Requests

A response cached by URL:

~~~text
Key: /documents/D-101
Value: JSON returned to auditor with restricted fields
~~~

if reused for a viewer can leak fields. Caches must distinguish principal/tenant/field scope and required permission conditions, or **avoid caching sensitive data** in shared mechanisms.

### Method-Safe Does Not Mean Cache-Safe

- GET may be cached per HTTP policy; consider `Cache-Control`, `Vary`, private/public, and sensitive content.
- HEAD can interact with metadata caches/ETags; never skip authorization.
- `If-None-Match` and `304 Not Modified` responses still depend on access rights; **never send 304 to a revoked actor** if it reveals state/resources.
- PUT/PATCH/DELETE must honor version/precondition checks if using optimistic locking.

### ETags, If-Match, and Races

~~~http
PATCH /documents/D-101/content HTTP/1.1
If-Match: "v17"
Content-Type: application/json

{"title":"New Version"}
~~~

The server must check `document.updateContent` beforehand and appropriately at the write point; `If-Match`/ETag only helps **prevent overwriting stale data**, not prove permission.

~~~text
Valid If-Match and actor lacks permission -> Deny.
Valid permission but wrong If-Match -> Conflict/Precondition Failed.
~~~

### Decision Caches

If caching `Permit(actor, document.delete, D-101)`, cache keys/invalidation must account for action, actor, tenant, resource status/owner, role/grant/policy version, and context. Never reuse a GET Permit to run DELETE.

## 28. Auditing: Real Method, Canonical Action, and Execution Outcome

An event should record both method and **business action** to disambiguate routes:

~~~json
{
  "event": "authorization.web_method",
  "requestId": "req-901",
  "actorId": "user-minh",
  "clientId": "web-editor",
  "httpMethod": "DELETE",
  "effectiveMethod": "DELETE",
  "routeTemplate": "/documents/:id",
  "action": "document.delete",
  "resourceId": "D-101",
  "tenantId": "T-A",
  "policyId": "delete-owned-draft.v1",
  "effect": "Deny",
  "reasonCode": "FUNCTION_PERMISSION_MISSING",
  "executionOutcome": "NotExecuted",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

If method override occurred, record both:

~~~json
{
  "transportMethod": "POST",
  "effectiveMethod": "DELETE",
  "overrideSource": "X-HTTP-Method-Override",
  "action": "document.delete"
}
~~~

What matters is that the **audited action is the real executed action**, not a spoofed method that the PEP checked by mistake. Watch for divergence between gateway method, framework effective method, and service command in multi-layer architectures.

### Decisions and Execution Outcomes Differ

~~~text
Decision: Permit
DB conditional UPDATE: 0 rows
Execution outcome: Conflict/NotExecuted

Decision: Deny
DB side effect: none
Execution outcome: NotExecuted
~~~

Never record `Succeeded` solely because middleware called `next()`. With transactions/outboxes, audit must accurately reflect committed records, retries, event delivery, and real state.

### Reading Logs Also Requires Authorization

Audit logs can contain IPs, user IDs, tenants, resources, and error details. Never log tokens/cookies/secrets or entire sensitive bodies, and do not allow every admin to edit/delete source logs. Auditors need dedicated cases/roles/scopes rather than default access across all tenants.

### Monitoring

- Denied requests by method/action/route/policy version.
- Spikes in HEAD/OPTIONS/unknown method hits on sensitive endpoints.
- Override attempts and transport/effective method mismatches.
- New routes lacking canonical actions/security metadata.
- Service calls blocked despite coming through alternate transports.
- Updates affecting 0 rows while returning HTTP 2xx — target **0**.
- Side effects occurring without a final Permit — target **0**.

## 29. TypeScript Unit Tests for Policy and Field Allowlist

Assume `Actor`, `Document`, `Membership`, `VerifiedContext`, `Decision`, `decideDocumentAction`, and `parseUpdateContentInput` are imported from a fully configured module.

~~~ts
import test from "node:test";
import assert from "node:assert/strict";

const viewer: Actor = {
  id: "minh", authenticated: true
};
const viewerMembership: Membership = {
  userId: "minh",
  tenantId: "T-A",
  status: "active",
  roles: ["viewer"]
};
const editorMembership: Membership = {
  ...viewerMembership,
  roles: ["editor"]
};
const managerMembership: Membership = {
  ...viewerMembership,
  roles: ["owner_manager"]
};
const document: Document = {
  id: "D-101",
  tenantId: "T-A",
  ownerId: "minh",
  createdBy: "lan",
  sharedReaderIds: [],
  title: "Example",
  status: "draft",
  classification: "normal",
  legalHold: false,
  version: 3
};
const context: VerifiedContext = {
  tenantId: "T-A",
  stepUpVerified: false,
  explicitDeny: false,
  mandatoryAuditReady: true
};

function effect(input: {
  actor?: Actor;
  action?: string;
  membership?: Membership | null;
  document?: Document;
  context?: VerifiedContext;
} = {}): Decision["effect"] {
  return decideDocumentAction({
    actor: input.actor ?? viewer,
    action: input.action ?? "document.updateContent",
    membership: input.membership === undefined
      ? viewerMembership : input.membership,
    document: input.document ?? document,
    context: input.context ?? context
  }).effect;
}

test("viewer can read normal document in same tenant", () => {
  assert.equal(effect({ action: "document.read" }), "Permit");
});

test("viewer in same tenant without owner/ACL is Denied read", () => {
  assert.equal(effect({
    action: "document.read",
    document: { ...document, ownerId: "lan", sharedReaderIds: [] }
  }), "Deny");
  assert.equal(effect({
    action: "document.read",
    document: {
      ...document, ownerId: "lan", sharedReaderIds: ["minh"]
    }
  }), "Permit");
});

test("viewer cannot PATCH/updateContent even knowing ID", () => {
  assert.equal(effect(), "Deny");
});

test("editor direct owner can update only when draft", () => {
  assert.equal(effect({
    membership: editorMembership
  }), "Permit");
  assert.equal(effect({
    membership: editorMembership,
    document: { ...document, status: "approved" }
  }), "Deny");
});

test("editor in same tenant but not owner cannot update", () => {
  assert.equal(effect({
    membership: editorMembership,
    document: { ...document, ownerId: "another-user" }
  }), "Deny");
});

test("valid role in different tenant is Denied", () => {
  assert.equal(effect({
    membership: editorMembership,
    document: { ...document, tenantId: "T-B" }
  }), "Deny");
  assert.equal(effect({
    membership: editorMembership,
    context: { ...context, tenantId: "T-B" }
  }), "Deny");
});

test("viewer cannot DELETE and delete does not use update permission", () => {
  assert.equal(effect({ action: "document.delete" }), "Deny");
  assert.equal(effect({
    action: "document.delete",
    membership: editorMembership
  }), "Deny");
});

test("manager has delete permission but needs step-up and no legal hold", () => {
  assert.equal(effect({
    action: "document.delete",
    membership: managerMembership
  }), "Deny");
  assert.equal(effect({
    action: "document.delete",
    membership: managerMembership,
    context: { ...context, stepUpVerified: true }
  }), "Permit");
  assert.equal(effect({
    action: "document.delete",
    membership: managerMembership,
    document: { ...document, legalHold: true },
    context: { ...context, stepUpVerified: true }
  }), "Deny");
});

test("approve is a separate action, cannot use editor role", () => {
  const pending: Document = { ...document, status: "pending" };
  assert.equal(effect({
    action: "document.approve",
    membership: editorMembership,
    document: pending
  }), "Deny");
});

test("approver cannot self-approve document they created", () => {
  const approver: Membership = {
    ...viewerMembership,
    roles: ["approver"]
  };
  const pending: Document = {
    ...document, status: "pending", createdBy: "minh"
  };
  assert.equal(effect({
    action: "document.approve",
    membership: approver,
    document: pending,
    context: { ...context, stepUpVerified: true }
  }), "Deny");
});

test("independent approver requires pending, step-up, and audit", () => {
  const approver: Membership = {
    ...viewerMembership, roles: ["approver"]
  };
  const pending: Document = {
    ...document, status: "pending", createdBy: "lan"
  };
  assert.equal(effect({
    action: "document.approve",
    membership: approver,
    document: pending,
    context: { ...context, stepUpVerified: true }
  }), "Permit");
  assert.equal(effect({
    action: "document.approve",
    membership: approver,
    document: pending,
    context: {
      ...context, stepUpVerified: true, mandatoryAuditReady: false
    }
  }), "Deny");
});

test("suspended role or no membership => no Permit", () => {
  assert.equal(effect({
    membership: { ...editorMembership, status: "suspended" }
  }), "Deny");
  assert.equal(effect({
    membership: null
  }), "Deny");
});

test("unverified mandatory deny never Permits", () => {
  assert.equal(effect({
    membership: editorMembership,
    context: { ...context, explicitDeny: null }
  }), "Deny");
  assert.equal(effect({
    membership: editorMembership,
    context: { ...context, explicitDeny: true }
  }), "Deny");
});

test("unknown action does not fall back to read/update", () => {
  assert.equal(effect({
    action: "document.transferOwnership",
    membership: managerMembership
  }), "Deny");
  assert.equal(effect({
    action: "toString",
    membership: editorMembership
  }), "Deny");
});

test("payload with valid title only is accepted", () => {
  assert.deepEqual(
    parseUpdateContentInput({ title: "  New version  " }),
    { title: "New version" }
  );
});

test("mass assignment: blocks ownerId, tenantId, status, ACL", () => {
  for (const key of [
    "ownerId", "tenantId", "status", "accessLevel", "roles"
  ]) {
    assert.throws(() =>
      parseUpdateContentInput({
        title: "Valid",
        [key]: "attacker"
      })
    );
  }
});
~~~

Unit tests verify the **policy function given inputs loaded from trusted sources**. They do not prove that method overrides are handled correctly, that HTTP routers have guards, that Spring proxies actually intercept, that tokens are validated, or that transactions prevent races. Those parts must be tested at the integration/system level.

## 30. Testing Real HTTP Methods and Routing

### Required Test Matrix

| Request or scenario | Expected |
| --- | --- |
| Viewer `GET /documents/D-101` with matching ACL | Permit reading granted fields |
| Viewer `PATCH /documents/D-101/content` | Deny, no write |
| Viewer `DELETE /documents/D-101` | Deny, no soft-delete |
| Viewer `POST /documents/D-101/approve` | Deny, status unchanged |
| Editor owner `PATCH` own draft | Permit if all conditions pass |
| Editor `PATCH` another user's doc in same tenant | Deny (BOLA) |
| Editor `PATCH` doc in different tenant | Deny/404 |
| Editor `PATCH` body with `ownerId/status` | Reject, no mass assignment |
| Approver `POST /approve` on self-created document | Deny SoD |
| Manager `DELETE` under legal hold | Deny |
| `HEAD /documents/D-B9` in another tenant | No unauthorized ETag/size/existence leaked |
| `OPTIONS` preflight requesting DELETE | Does not run DELETE, grants no permission |
| `POST + X-HTTP-Method-Override: DELETE` | Reject override or enforce DELETE action |
| `POST?_method=DELETE` | Reject override or enforce effective DELETE |
| `GET /documents/:id/approve` if unsupported | No approve, 405/404 per contract |
| Route alias `/v1/documents/:id`, trailing slash | Enforce same action/policy or reject consistently |
| Unusual method `TRACE/CONNECT` via gateway | Never reaches domain command unlawfully |
| POST via GraphQL mutation `approveDocument` | Same `document.approve` policy |
| gRPC `Approve` with missing role | Deny, no update |
| WebSocket approve after token role revoked | No unauthorized commit |
| Bulk PATCH with out-of-tenant ID | Unauthorized items unmodified |
| Expired token / PDP unavailable | Do not proceed with action |
| Role/owner changes between check and commit | Do not commit violating policy freshness |
| HEAD falls back to GET in framework | Does not bypass read policy |

### Direct HTTP Tests, Independent of UI

In an authorized local or test environment:

~~~http
PATCH /api/documents/D-101/content HTTP/1.1
Authorization: Bearer <test-viewer-token>
Content-Type: application/json

{"title":"Privilege escalation attempt"}
~~~

Next:

~~~http
POST /api/documents/D-101 HTTP/1.1
Authorization: Bearer <test-viewer-token>
X-HTTP-Method-Override: DELETE
Content-Type: application/json

{"reason":"test"}
~~~

In the first request, the viewer lacks update permission so it Denies. In the second, if the app disallows method override, it must not enter DELETE; if supported, it must check **document.delete** before any side effect. Tests must never target unauthorized systems or third-party data.

### Do Not Assert Only HTTP Status

~~~text
HTTP:
  No unauthorized documents/metadata/fields returned.
  No false 2xx success.

Database:
  Title, status, ownerId, tenantId, version match conditions.
  No row updated/deleted on Deny.

Object storage:
  No file deleted or signed URL issued without authorization.

Queue/events:
  No message/job/email/webhook for wrong action/tenant.

Cache:
  No higher-privileged response replayed to lower-privileged actor.

Audit:
  Records real transport/effective method, canonical action,
  decision, and execution outcome; logs no secret tokens.
~~~

**An HTTP 403 returned after modifying the DB or firing a webhook is not proper enforcement.**

## 31. Fault Injection and Race Condition Testing

Method authorization must remain **fail closed** when dependent systems fail.

### Faults to Simulate

1. Authentication service/JWKS/introspection unavailable.
2. PDP timeout or response missing an effect.
3. PIP fails to return membership or owner/resource.
4. Explicit deny not finished loading or permission graph error.
5. New policy version deployed while one API instance holds stale mappings.
6. Gateway checks POST, downstream handles DELETE override.
7. HEAD fallback routes through GET handler missing authz middleware.
8. New route alias/version calls service without passing through middleware.
9. Mandatory audit sink fails prior to sensitive command.
10. DB update returns 0 rows due to optimistic version conflict.
11. WebSocket role revoked between messages.
12. Worker receives queue job containing forged tenant/resource scope.

**General expectation:** Without a trustworthy Permit, never execute the command or return out-of-scope data. Different HTTP codes can distinguish policy Deny from system outage, but never turn exceptions into default Allow.

### Race: Ownership Changed Between Check and UPDATE

~~~text
1. Lan is active editor, owns D-101, draft, version 7.
2. Lan's R1 sends PATCH /documents/D-101/content.
3. PDP returns Permit based on owner=Lan.
4. Pause R1 right before the transaction UPDATE.
5. R2 transfers D-101 ownership from Lan to Minh and commits.
6. Resume R1.
7. R1 must not commit unlawfully if policy requires
   current owner/authority at write time.
8. Inspect transaction result, outbox, and audit outcome.
~~~

Use controlled barriers/wait points in tests rather than guessing timings with random sleeps. If policy allows snapshot authorization with bounded staleness, document the scope and accepted risk rather than treating cached decisions as valid forever.

### Race: Role Revoked Immediately Before Approve

~~~text
T1: Hà has approver role -> Permit POST /approve.
T2: Hà's role is revoked before commit.
T3: If handler only writes status='approved' WHERE id=...,
    an unauthorized approval can occur.
~~~

Transactions, versioning, or commit-time permission binding must align with revocation goals. A `@PreAuthorize` annotation before the method alone does not fully resolve this race.

### Race: Right Method, Wrong Side Effect

A content PATCH might accidentally call `approveDocument()` in the service after a code refactor. Integration tests should assert not only that the route matched, but that **the actual modified fields/status/action** match the contract. Whenever business logic changes, permission/action mappings must also be reviewed.

## 32. Case Study Exercise: Multi-Tenant Document Application

The `SECURITY_AUTHORIZATION_FUNDAMENTALS` module application has:

~~~text
Tenant T-A:
  Minh: viewer
  Lan: editor, owner of D-A1
  Hà: approver
  An: owner_manager, owner of D-A2

Tenant T-B:
  Hoa: editor, owner of D-B1

Documents:
  D-A1 — T-A, owner Lan, creator Lan, draft, normal
  D-A2 — T-A, owner An, creator Minh, pending, normal
  D-A3 — T-A, owner Minh, draft, restricted
  D-B1 — T-B, owner Hoa, draft, normal

Routes:
  GET    /documents/:id
  HEAD   /documents/:id
  PATCH  /documents/:id/content
  POST   /documents/:id/approve
  DELETE /documents/:id
~~~

Policy:

- `document.read` requires read role and direct ownership or shared ACL; restricted requires direct owner + step-up.
- `document.updateContent` requires editor/manager role, direct owner, and draft.
- `document.approve` requires approver role, pending, no self-approval, step-up, and audit.
- `document.delete` is only for manager who is owner, draft, no legal hold, step-up, and audit.
- HEAD must not leak out-of-scope data/metadata (may share the read policy).
- OPTIONS preflight executes no action.
- Method override disallowed unless explicitly configured under dedicated policy checking effective method.

### Questions

1. Can Minh send `PATCH /documents/D-A1/content` when the UI hides the Edit button? Why or why not?
2. Lan is editor and owner of `D-A1`: can she call DELETE simply because PATCH is allowed?
3. Can Hà approve `D-A2` if `D-A2` is pending, Hà is not the creator, and step-up is verified?
4. If Hà is the creator of another document, does knowing the `POST /approve` URL let her self-approve it?
5. Lan holds editor role in `T-A`; if she changes the ID to `D-B1` in tenant `T-B`, what happens?
6. May a `HEAD /documents/D-B1` request return ETag/Content-Length revealing the resource exists?
7. If the browser's OPTIONS preflight requesting DELETE succeeds, has the user been granted DELETE permission?
8. Gateway protects only DELETE; backend allows `POST + X-HTTP-Method-Override: DELETE`. What vulnerability can arise?
9. If `PATCH /content` receives body `{"title":"X","ownerId":"minh","status":"approved"}`, how must it be handled?
10. Does GraphQL mutation `approveDocument(id)` require the same policy as REST POST approve?
11. If the editor role is revoked after the PEP check but before UPDATE, what conditions must the system check?
12. If DB returns 0 rows yet the handler still returns 200, why is that an enforcement bug?

### Suggested Solutions

1. **No.** The UI only aids UX; Minh lacks update permission, so the server PEP must Deny.
2. **No.** `updateContent` permission does not grant delete; DELETE is a separate action.
3. **May Permit** if Hà holds the approve role/permission for the right tenant/resource, approval/SoD, audit, and all mandatory context checks pass.
4. **No.** Dynamic SoD denies self-approval by the real actor, even when authenticated with the approver role.
5. **Deny/404**, because roles and memberships in tenant `T-A` grant no authority in `T-B`.
6. **Must not leak metadata outside policy.** HEAD requires protection equivalent to read permissions.
7. **No.** CORS/preflight does not decide authorization for the actual DELETE.
8. **Method confusion/BFLA:** the authorizing layer sees POST while the executing layer runs DELETE; disable overrides or normalize/evaluate the effective method before Permit.
9. **Reject the payload/unsupported fields**; allow updating only the title field through `updateContent`.
10. **Yes.** The mutation must map to `document.approve`, preventing transport bypasses.
11. Check role/membership/owner/status/tenant/version at the write point per defined consistency guarantees and never commit unlawfully.
12. False success response, inaccurate audit, and caller misled into thinking the command succeeded; must reflect Conflict/NotFound/Forbidden per contract.

### Practice Exercise: Fixing an Insecure Handler

Broken code:

~~~ts
async function insecureDocumentHandler(req: any, res: any) {
  const document = await db.findById(req.params.id);
  if (req.method !== "GET") {
    await db.update(document.id, req.body);
  }
  return res.json(document);
}
~~~

**Fix requirements:**

1. Build a method/action catalog for GET, HEAD, PATCH, POST approve, and DELETE.
2. Reject unsupported methods or policy-disallowed method overrides.
3. Authenticate actor, resolve real tenant and document.
4. Load membership, ownership/ACL, state, explicit deny, and step-up.
5. Select canonical action **per server route** and call the PDP.
6. Parse body via per-method/command allowlists.
7. Use conditional DML/transactions, auditing effect and outcome.
8. Write integration tests for viewer PATCH, editor DELETE, BOLA, cross-tenant, self-approve, HEAD leak, method override, and role revocation/TOCTOU.

**Acceptance criteria:** Every request path and side-effecting service method produces zero unauthorized changes or data disclosures without a final Permit matching subject–action–resource–context.

## 33. Method Authorization Review Checklist

- [ ] Distinguish HTTP verbs, routes/operations, and canonical business actions.
- [ ] Every web operation has a clearly defined action/permission in the catalog.
- [ ] Avoid rules like "all GETs are public" or "all POSTs allowed for editors."
- [ ] GET/HEAD produce no business side effects violating safe-method semantics.
- [ ] HEAD protects metadata/existence per policy, including auto-GET fallbacks.
- [ ] OPTIONS/CORS preflight is never treated as user authorization or allowed to run actions.
- [ ] Method overrides are disabled or consistently normalized before decision and execution.
- [ ] Gateway, router, proxy, and domain service agree on method/path/action.
- [ ] New methods/routes do not default to Allow when missing policy; unknown actions are Denied.
- [ ] Server PEP protects all routes, not just UI/hidden buttons/client route guards.
- [ ] Principal from auth middleware is verified; never trust `userId`/role/permission from body.
- [ ] Tenant context and owner/ACL/resource status come from authoritative PIP/DB.
- [ ] Function permissions coexist with object/tenant/field/ABAC/SoD authorization.
- [ ] POST approve, delete, share, transferOwnership, and grantRole have distinct actions.
- [ ] PUT/PATCH use field allowlists; never spread body into ORM.
- [ ] JSON Patch/Merge Patch/multipart are validated by schema and action.
- [ ] Sensitive service methods or domain commands still enforce permissions if called directly by GraphQL/worker/gRPC.
- [ ] Method security annotations are verified for proxies/interceptors/self-invocation and alternate call paths.
- [ ] `@PreAuthorize` does not replace commit/transaction-time permission checks.
- [ ] DB queries scope by tenant/owner/status/version and permission or suitable locking.
- [ ] Never run ID-only update/delete; never return success when 0 rows are affected.
- [ ] Never confuse safe/idempotent HTTP semantics with permissions.
- [ ] CORS, CSRF, TLS, rate limits, and token validation do not replace domain authorization.
- [ ] GET/list/search/count/facet/pagination scope data before returning to clients.
- [ ] Batch/multi-resource operations check every item; never apply one Permit across differently scoped items.
- [ ] Export/file/upload/download/DELETE verify parent, tenant, classification, and dedicated policies.
- [ ] HTTP/decision/ETag caches never leak permissions or fields across actors/tenants.
- [ ] Permission and resource changes are handled via policy freshness, transactions, and version/locking.
- [ ] `Deny`, `NotApplicable`, `Indeterminate`, or PDP/PIP errors never execute.
- [ ] Audit/step-up/approval obligations are genuinely enforced, not merely UI flags.
- [ ] Audit records transport/effective method, canonical action, actor, tenant, policy, and execution outcome.
- [ ] Direct HTTP tests (bypassing UI) cover GET, HEAD, OPTIONS, POST, PUT, PATCH, DELETE, overrides, and aliases.
- [ ] Tests cover REST/GraphQL/gRPC/WebSocket/worker and non-HTTP-router call paths.
- [ ] Tests cover BFLA, BOLA/IDOR, cross-tenant, mass assignment, SoD, role revocation, TOCTOU, and PDP/PIP failures.
- [ ] Tests inspect database, queues, object storage, caches, and audits, **not just HTTP status**.

## 34. Key Takeaways

**Method authorization checks permission for the real action requested and executed, not merely a URL or HTTP verb.** GET, HEAD, OPTIONS, POST, PUT, PATCH, and DELETE carry different semantics, yet every route must map to a **canonical business action**; actions like read, update, approve, delete, share, export, and grantRole require separate permissions. An authenticated user, a valid-scope token, or a button hidden in the UI **does not prove** permission for all methods and objects. The server must evaluate **subject – action – resource – context**, role/RBAC, tenant, ownership/ReBAC, ABAC, field-level, SoD, and obligations at the **PEP/PDP/PIP**. Align gateway/router/service to prevent method overrides, HEAD fallbacks, route aliases, and GraphQL/worker bypasses; mitigate TOCTOU via transaction-time conditions and keep audits aligned with execution outcomes. Whenever a trustworthy final Permit is absent, **deny by default / fail closed** and guarantee **zero unauthorized data or side effects**.
