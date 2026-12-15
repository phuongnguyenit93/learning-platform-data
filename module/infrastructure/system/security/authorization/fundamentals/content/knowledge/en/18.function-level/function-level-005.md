# HTTP methods and functions in Function-level Authorization

## 1. Why isn't the HTTP method enough to determine permission to execute a function?

In web applications and APIs, a client calls a **path** using an **HTTP method** such as `GET`, `POST`, `PATCH`, or `DELETE`. The backend routes that request to a **function** (a business capability). It is the function that determines the real effect: reading a document, posting a comment, approving an invoice, exporting data, deleting a resource, or granting a role.

For example, all using `POST`:

```http
POST /documents/D42/comments       # Create a comment
POST /documents/D42/publish        # Publish a document
POST /documents/D42/export         # Export data
POST /tenants/T1/roles/grants      # Grant permissions to someone else
```

These four requests carry **four different security meanings**. Someone allowed to post comments is not automatically allowed to publish documents; someone authorized to export data is not automatically allowed to grant administrative roles.

Conversely, `GET /documents/D42` and `HEAD /documents/D42` can both reveal the **existence or metadata of the same object**. Even though `HEAD` returns no response body, a `HEAD` handler lacking authorization checks can still leak information.

**Function-level authorization** is verifying whether a subject is permitted to invoke a **specific function**. The HTTP method is routing input and part of the protocol contract—**not a permission**, and certainly not a `PERMIT` decision.

Within the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, this lesson connects API functions to the **subject – action – resource – context** model, RBAC/ABAC, object-level and tenant-level permissions, server-side enforcement, policy management, auditing, and access vulnerability testing.

### Learning objectives

After this lesson, learners will be able to:

1. Distinguish **HTTP method**, **route**, **handler/function**, **business action**, and **permission**.
2. Design a route–method–action mapping table for APIs, including sensitive functions.
3. Recognize **Broken Function Level Authorization (BFLA)** and distinguish it from **Broken Object Level Authorization (BOLA/IDOR)**.
4. Properly protect `GET`, `POST`, `PUT`, `PATCH`, `DELETE`, `HEAD`, `OPTIONS`, RPC, and background job paths.
5. Implement server-side PEPs ensuring **function permissions**, **object-level permissions**, and **tenant/context constraints** are all checked.
6. Build a test matrix detecting bypasses via routes, HTTP methods, middleware, and secondary execution paths.

## 2. Conceptual layers that must not be conflated

A request passes through layers with distinct duties:

| Concept | Role | Example | Sufficient proof of authorization? |
| --- | --- | --- | --- |
| **HTTP method** | States protocol operation semantics | `POST` | **No** |
| **Route/path** | Selects resource and handler | `/documents/D42/publish` | **No** |
| **Handler/function** | Runs business logic | `publishDocument()` | **No** |
| **Business action** | Names the operation needing authorization | `document:publish` | **Not yet**; it is an action identifier |
| **Permission/entitlement** | Represents capability granted in some scope | `document:publish@T1` | Not yet; still needs resource/context |
| **Authorization policy** | Specifies conditions to invoke function on object | Reviewer role, same tenant, `in_review`, MFA | Input for evaluation |
| **Decision at PDP** | Evaluation result for a specific request | `PERMIT`/`DENY` | Only a valid final `PERMIT` authorizes execution |
| **PEP** | Enforces the decision on the execution path | Middleware/service guard | Blocks unauthorized requests |

General pattern:

```text
HTTP request
  -> authenticate subject
  -> router selects handler and server-defined business action
  -> PEP loads resource, scope, context from trusted sources
  -> PDP evaluate(subject, action, resource, context)
  -> PEP runs handler only when final decision = PERMIT
```

Never write rules like `method === "POST" && user.role === "editor"` to allow all `POST` calls. Such a rule cannot distinguish commenting, publishing, exporting, and granting roles.

## 3. HTTP method semantics are not authorization policies

HTTP methods carry semantics for how requests interact with resources. **Safe** and **idempotent** are protocol properties—they **do not indicate whether a user is allowed to perform the operation**.

| Method | Typical semantics | Safe? | Idempotent? | Authorization note |
| --- | --- | --- | --- | --- |
| `GET` | Retrieve a representation of a resource | Yes | Yes | Reading private data still requires authorization |
| `HEAD` | Retrieve response metadata like `GET`, without body | Yes | Yes | Must prevent leaking existence/metadata just like read |
| `OPTIONS` | Query communication options for a resource | Yes | Yes | CORS preflight never authorizes the actual request |
| `POST` | Process payload per endpoint semantics | No | Not guaranteed | May create, approve, export, search, RPC… |
| `PUT` | Create/replace target resource state per contract | No | Yes | Does not mean permission to overwrite **every field** |
| `PATCH` | Apply a set of changes to a resource | No | Not by default | Must check specific fields, action, and state |
| `DELETE` | Request deletion of association to resource | No | Yes | May be soft delete; still requires object checks |

*Safe* means the method is defined with essentially read-only semantics; side effects like logging or internal metrics may still occur. *Idempotent* means sending multiple identical requests has the same **intended effect on resource state** as sending one, not that every response or log is identical.

**Key example:** `GET /payroll/2026-11` is protocol-safe yet may contain confidential payroll sheets. It is **not a public endpoint**. `DELETE /documents/D42` may be protocol-idempotent yet remains a sensitive function requiring delete permission.

### Two common traps

1. **"GET is read-only so it needs no authorization."** Wrong: an object may be restricted to owners, tenant members, or ACL holders.
2. **"POST/PUT/PATCH/DELETE are all writes so they share one permission."** Wrong: `invoice:approve`, `user:grant-role`, `document:update-content`, and `report:export` carry different risks and preconditions.

Designing HTTP-compliant APIs also supports security: state-changing operations **should not** hide under `GET`, since prefetchers, crawlers, caches, or link previews can trigger them accidentally. Yet choosing the right method **does not replace** authorization and CSRF checks.

## 4. BFLA and BOLA: Two related flaws at different checkpoints

**Broken Function Level Authorization (BFLA)** occurs when an application fails to enforce **who may invoke a function**. **Broken Object Level Authorization (BOLA)** occurs when it allows access to an **object outside the caller's scope**, even if the function itself is valid for their role.

| Request | Function fits role? | Object in scope? | Issue if wrongly permitted |
| --- | --- | --- | --- |
| Viewer calls `POST /documents/D42/publish` | No | Possibly same tenant | **BFLA**: unauthorized publish function call |
| Editor calls `PATCH /documents/D99/content` of another user | May edit own docs | No | **BOLA/IDOR**: unauthorized object edit |
| `T1` admin calls `T2` role-admin API | Admin rights in own tenant | No | Crosses tenant scope; can involve both |
| Same-tenant reviewer publishes self-created doc | Conditional publish rights | Violates SoD/context | Business rule / object-context authorization flaw |
| User edits `ownerId` via update-content endpoint | Content edit rights | No admin field rights | **Field-level authorization / mass assignment** flaw |

These layers must be checked together:

```text
Allowed to invoke function?
  AND Authorized for specific resource/tenant?
  AND State/context/field conditions satisfied?
  AND No mandatory deny/guard blocking?
  => Only then can a final PERMIT be issued.
```

A route guarded by `requireRole("editor")` can still suffer from BOLA if the query filters only by `id` without checking `ownerId`/tenant. Conversely, a query filtered to the right tenant still suffers from BFLA if the API lets a `viewer` call `tenant:grant-admin`.

## 5. Designing a route–method–function–permission matrix

An API with multiple endpoints should maintain an **explicit mapping table**, owned by the backend/policy owner. Example document-management SaaS:

| Method and route | Business function | Action/permission to check | Illustrative authorization conditions |
| --- | --- | --- | --- |
| `GET /documents` | List documents | `document:list` | Only items visible to the caller |
| `GET /documents/:id` | Read a document | `document:read` | Matching tenant; owner/ACL/classification |
| `HEAD /documents/:id` | Check document read metadata | `document:read` or separate metadata permission | Must not leak unauthorized objects |
| `POST /documents` | Create a draft | `document:create` | Tenant member permitted to create |
| `PATCH /documents/:id/content` | Edit content | `document:update-content` | Editor is owner; `draft`; content fields only |
| `POST /documents/:id/comments` | Add comment | `document:comment:create` | Comment permission; allowed state |
| `POST /documents/:id/publish` | Publish | `document:publish` | Reviewer, `in_review`, MFA, distinct from creator |
| `POST /documents/:id/export` | Export data to file | `document:export` | Dedicated export permission; classification limits |
| `GET /documents/:id/download` | Download file/version | `document:download` | Dedicated download permission or defined policy |
| `POST /documents/:id/share` | Share with others | `document:share` | ACL management rights, eligible recipients |
| `DELETE /documents/:id` | Delete or soft delete | `document:delete` | Dedicated delete permission; state and legal hold |
| `POST /tenants/:tenantId/role-grants` | Assign role to user | `tenant:grant-role` | Authorized tenant admin, SoD, audit |
| `OPTIONS /documents/:id` | Preflight/communication options | Handle per protocol contract | Return no protected data; never bypass real request |

Action names are **defined consistently by the development team**, not a single mandatory standard across all APIs. You may choose a separate `document:read-metadata` for `HEAD`, but must analyze the risk of disclosing existence, classification, or access state.

### Why separate `read`, `download`, and `export`?

`document:read` might return a few JSON fields, `document:download` might pull raw attachments, and `document:export` might compile bulk records for external transfer. These functions differ in **exposure volume, audience, scope, and auditing**, even though all look "read-like."

If the business wants one permission to cover multiple endpoints, document clearly **which functions and extra conditions** it covers. Never deduce that merely because a handler does not write to the DB, a generic `read` permission suffices.

## 6. Method-level rules must not override function-level rules

Consider a simple set of roles:

| Tenant-scoped role | Read permitted docs | Comment | Edit own drafts | Publish | Export | Grant roles |
| --- | --- | --- | --- | --- | --- | --- |
| `viewer` | Yes | No | No | No | No | No |
| `editor` | Yes | Conditional | Conditional | No | No | No |
| `reviewer` | Yes | Conditional | No | Conditional | No | No |
| `data_exporter` | Yes | No | No | No | Conditional | No |
| `tenant_admin` | Per policy | Per policy | Not by default | Not by default | Not by default | Conditional |

In this example, `tenant_admin` **does not automatically hold every action**. Role administration and data administration serve two separate purposes; a tenant admin may manage memberships without implicitly exporting `restricted` data.

### Method matrix is not equivalent to role matrix

A rule like `POST → editor`, `GET → viewer` cannot enforce accurate security:

- `POST /documents/:id/comments`: an editor may comment.
- `POST /documents/:id/publish`: only an eligible reviewer.
- `POST /documents/:id/export`: only an eligible data exporter.
- `POST /tenants/:id/role-grants`: only someone with role-granting authority.
- `POST /search`: may only run a search, yet results must still be object-filtered.

**The business action must be determined by the server-registered route/handler**, never taken from a client-sent `action` string assuming the client is permitted.

## 7. Where does authorization sit in the request lifecycle?

A typical flow:

```mermaid
flowchart TD
    A["HTTP method + path + body from client"] --> B["Router selects valid handler"]
    B --> C["Authenticate session/token"]
    C --> D["Determine business action from server route"]
    D --> E["PEP loads subject, tenant, resource, context"]
    E --> F{"Required facts trustworthy?"}
    F -->|No / error| G["Do not execute; auth/evaluation error"]
    F -->|Yes| H["PDP evaluates role + action + object + tenant + context"]
    H --> I{"Valid final PERMIT?"}
    I -->|No| J["PEP denies; zero side effects"]
    I -->|Yes| K["Check preconditions at use/write time"]
    K --> L{"Preconditions still hold?"}
    L -->|No| M["Conflict/denial; no unauthorized change"]
    L -->|Yes| N["Handler runs exact business function"]
    G --> O["Audit failure appropriately"]
    J --> O
    M --> O
    N --> P["Audit decision and action outcome"]
```

The **PEP (Policy Enforcement Point)** must block actual execution at API/service/job. The **PDP (Policy Decision Point)** evaluates policy. The **PIP (Policy Information Point)** supplies memberships, ACLs, object state, and MFA. The **PAP (Policy Administration Point)** manages policies, role–permission mappings, versions, and publishing.

In distributed systems, authorization can live at both the API gateway and services. A gateway helps authenticate and apply coarse policies, yet **services must still guard conditions on real objects and tenants** that the gateway lacks data to know.

### Three questions when placing a PEP

1. **Are there other paths to the same handler/service?** Public APIs, admin, internal, GraphQL, jobs, message consumers, and file gateways must all be examined.
2. **Do side effects happen before the decision?** Never send emails, generate signed URLs, mutate the DB, or emit protected events before a valid `PERMIT`.
3. **Can the resource change after evaluation?** Enforce at-use conditions, versions, transactions, or appropriate consistency mechanisms.

## 8. Mapping actions from server-side route definitions

A controllable approach is **explicitly registering the action** alongside each endpoint. The TypeScript snippet below is an illustrative model, not mandatory syntax for a specific framework.

```ts
type DocumentAction =
  | "document:list"
  | "document:read"
  | "document:create"
  | "document:update-content"
  | "document:comment:create"
  | "document:publish"
  | "document:export"
  | "document:download"
  | "document:share"
  | "document:delete";

type TenantAction = "tenant:grant-role";
type BusinessAction = DocumentAction | TenantAction;
type HttpMethod = "GET" | "HEAD" | "POST" | "PATCH" | "DELETE";

type RouteDefinition = {
  method: HttpMethod;
  path: string;
  action: BusinessAction;
  resourceKind: "document" | "document-collection" | "tenant";
};

const protectedRoutes: readonly RouteDefinition[] = [
  { method: "GET", path: "/documents", action: "document:list",
    resourceKind: "document-collection" },
  { method: "GET", path: "/documents/:id", action: "document:read",
    resourceKind: "document" },
  { method: "HEAD", path: "/documents/:id", action: "document:read",
    resourceKind: "document" },
  { method: "POST", path: "/documents", action: "document:create",
    resourceKind: "document-collection" },
  { method: "PATCH", path: "/documents/:id/content",
    action: "document:update-content", resourceKind: "document" },
  { method: "POST", path: "/documents/:id/publish",
    action: "document:publish", resourceKind: "document" },
  { method: "POST", path: "/documents/:id/export",
    action: "document:export", resourceKind: "document" },
  { method: "DELETE", path: "/documents/:id",
    action: "document:delete", resourceKind: "document" },
  { method: "POST", path: "/tenants/:tenantId/role-grants",
    action: "tenant:grant-role", resourceKind: "tenant" },
];
```

This is a **condensed registry**, omitting several endpoints from the earlier table. In real implementations, ensure **every genuinely registered route has a matching action/handler**, rather than maintaining an unused config array.

### Checks during build and review

- No sensitive endpoint lacks authorization metadata.
- No route duplicates method + path and picks the wrong handler due to registration order.
- Adding a new route forces the developer to decide action, owner, and tests.
- Permissions exist in the catalog; unfamiliar names must never fall through to `default allow`.
- Genuinely public routes are **marked public intentionally**; "no action" never implies public.
- Framework behavior is tested for `HEAD`, `OPTIONS`, trailing slashes, casing, wildcard routes, and method override.

**Do not take raw `method + path` from the client to guess actions via fragile string rules.** Rely on the matched server route and reviewed configuration.

## 9. TypeScript example: policy for the publish function

Suppose the document workflow requires:

1. Subject is authenticated and holds an `active` membership in the current tenant.
2. `document:publish` is granted only to the `reviewer` role in that tenant.
3. The real document belongs to the same tenant and has `status=in_review`.
4. The publisher is **not the document creator** (dynamic separation of duties).
5. The session has verified MFA.
6. No body field is allowed to alter `tenantId`, `createdBy`, `ownerId`, or set `status`.

```ts
type Role = "viewer" | "editor" | "reviewer" | "tenant_admin";

type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
};

type Document = {
  id: string;
  tenantId: string;
  createdBy: string;
  status: "draft" | "in_review" | "published" | "archived";
  version: number;
};

type PublishInput = {
  subjectId: string;
  activeTenantId: string;
  action: string;
  membership: Membership | null;
  document: Document | null;
  mfaVerified: boolean;
};

type Decision =
  | { effect: "PERMIT"; reasonCode: string }
  | { effect: "DENY"; reasonCode: string };

function authorizePublish(input: PublishInput): Decision {
  const deny = (reasonCode: string): Decision =>
    ({ effect: "DENY", reasonCode });
  if (input.action !== "document:publish") return deny("wrong-function");

  const { membership: m, document: d } = input;
  if (!m || m.active !== true) return deny("membership-not-active");
  if (!d) return deny("document-not-found");

  // Adapter must validate schemas of IDs/roles/status from data sources.
  if (m.userId !== input.subjectId ||
      m.tenantId !== input.activeTenantId ||
      d.tenantId !== input.activeTenantId) {
    return deny("scope-mismatch");
  }
  if (m.role !== "reviewer") return deny("function-permission-missing");
  if (d.status !== "in_review") return deny("state-not-publishable");
  if (d.createdBy === input.subjectId) return deny("sod-self-approval");
  if (input.mfaVerified !== true) return deny("mfa-required");

  return { effect: "PERMIT", reasonCode: "reviewer-publish-allowed" };
}
```

This is a **pure policy function**, illustrating only `PERMIT` conditions. It does not read the database or authenticate sessions. Real systems require runtime data validation, policy versioning, additional deny rules, and error handling. If the PIP fails while loading the document or membership, never call the evaluator with fabricated valid data.

### Why is `method === POST` still not enough?

`POST /documents/:id/comments` is also `POST`, yet an `editor` may be allowed to comment. Meanwhile `POST /documents/:id/publish` is only for eligible reviewers, and `POST /tenants/:id/role-grants` is even more sensitive. **Only the `document:publish` action** triggers the evaluator above.

## 10. Server handler: protecting from entry point to execution

An illustrative handler:

```ts
async function publishDocument(request: Request, documentId: string) {
  // Authentication is handled separately; invalid tokens typically return 401.
  const session = await requireAuthenticatedSession(request);
  const tenantId = await resolveVerifiedTenant(session, request);

  // Accept only payloads defined for the publish function.
  assertPublishPayload(await request.json());

  let document: Document | null;
  let decision: Decision;
  try {
    const [membership, loadedDocument, mfaVerified] = await Promise.all([
      loadCurrentMembership(session.userId, tenantId),
      loadDocumentByIdAndTenant(documentId, tenantId),
      readVerifiedMfaState(session),
    ]);

    document = loadedDocument;
    decision = authorizePublish({
      subjectId: session.userId,
      activeTenantId: tenantId,
      action: "document:publish", // From server handler, not request body.
      membership,
      document,
      mfaVerified,
    });
  } catch (error) {
    await recordEvaluationFailureBestEffort({
      action: "document:publish",
      resourceId: documentId,
      reasonCode: "authorization-dependency-failed",
    });
    throw new AuthorizationUnavailableError();
  }

  await recordDecisionBestEffort({
    actorId: session.userId,
    action: "document:publish",
    tenantId,
    resourceId: documentId,
    effect: decision.effect,
    reasonCode: decision.reasonCode,
  });

  if (decision.effect !== "PERMIT" || !document) {
    throw new ForbiddenError();
  }

  // Do not UPDATE by id alone: tenant, state, version, SoD,
  // and required permissions must be guarded at commit time.
  const updated = await publishWithAuthorizationPreconditions({
    actorId: session.userId,
    verifiedTenantId: tenantId,
    documentId: document.id,
    expectedVersion: document.version,
  });

  if (!updated) throw new ConflictOrPermissionChangedError();
  return toAuthorizedDocumentResponse(updated);
}
```

The adapters and exceptions above are **hypothetical interfaces**, not built-in library APIs. `assertPublishPayload` may require an empty body or a very narrow schema, rejecting disallowed `ownerId`, `tenantId`, `role`, or `status`. `loadDocumentByIdAndTenant` must fetch the **real in-scope resource**, never trusting a client-supplied `tenantId`.

### Separating the authorization decision from the commit outcome

A `PERMIT` means that at evaluation time, the permitting conditions held; it **does not guarantee the publish write will succeed**. The resource could change state or the membership could be revoked before the update. Handle transactions and consistency per business requirements, and audit the commit result **separately** from the authorization decision.

If the business requires durable auditing as a mandatory condition of publishing, write the audit/outbox within the same transaction; a best-effort log after commit does not satisfy that requirement.

## 11. SQL: function-level checks and object-level preconditions at write time

In PostgreSQL style, a publish function can use a **conditional update** statement:

```sql
-- Inputs :actor_id and :verified_tenant_id come from verified session/tenant.
-- This statement does not verify MFA or all application policies on its own.
UPDATE documents AS d
SET status = 'published',
    published_by = :actor_id,
    published_at = CURRENT_TIMESTAMP,
    version = d.version + 1
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.status = 'in_review'
  AND d.created_by <> :actor_id
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.user_id = :actor_id
      AND m.tenant_id = :verified_tenant_id
      AND m.role = 'reviewer'
      AND m.active = TRUE
  )
RETURNING d.id, d.tenant_id, d.status, d.version;
```

`0 rows` does not definitively mean missing permission: version or state may also have changed. Choosing `403`, `404`, or `409` depends on your API contract and must avoid leaking the existence of unauthorized resources.

The SQL statement is **one protective layer** for the function, not a replacement for the PEP/PDP. In particular, if memberships live in another service or revocation must take immediate effect at commit, a single database `EXISTS` does not guarantee cross-source consistency. Apply appropriate transaction, locking, version/fencing, or consistency strategies.

### A common mistake

```sql
-- WRONG: filters only by id, with no tenant, state, permission, or version.
UPDATE documents
SET status = 'published'
WHERE id = :document_id;
```

If an API checks only `isLoggedIn=true` and executes this statement, any logged-in user who knows an ID can attempt to publish. That is a combined function-level and object-level vulnerability.

## 12. GET, HEAD, OPTIONS, and easily overlooked paths

### GET: read data still requires policy

A `GET` endpoint normally does not mutate state, yet can disclose **content, metadata, ID lists, and record counts**. Protect it on the server, filtering by tenant/object **before pagination, `totalCount`, search, or returning fields**.

Never apply a rule that "all `GET`s are public." Truly public APIs can be designed differently, yet must be **intentionally public** with explicit definitions of what data may appear.

### HEAD: no body can still leak existence

Some frameworks map `HEAD` automatically to the `GET` handler or handle `HEAD` separately. Test actual behavior:

- If `GET /documents/D42` requires `document:read`, `HEAD /documents/D42` must not return private metadata by default.
- If a separate `document:read-metadata` permission is used, define and test it with object/tenant scope.
- `Content-Length`, `ETag`, `Last-Modified`, status codes, or response timing can disclose information when policies are missing.

### OPTIONS and CORS preflight

Browsers can send `OPTIONS` prior to a cross-origin request. Returning CORS headers **does not authorize** the subsequent request.

```text
Browser:
  OPTIONS /documents/D42/publish    (preflight)
  POST    /documents/D42/publish    (actual request)

Server:
  OPTIONS -> handle CORS per contract, do not publish, leak no data
  POST    -> authenticate + authorize(document:publish) + execute
```

Do not confuse **CORS** with **authorization**. CORS governs whether a browser may read cross-origin responses under browser security policy; it does not prevent any other HTTP client from calling the API directly. Nor does a successful preflight prove the user has publish permission.

### Rarely used methods

`TRACE`, `CONNECT`, or extension methods must be explicitly managed at the gateway/router per service purpose. If unsupported by the API, block them via proper configuration. However, rejecting unsupported methods is only **protocol hygiene**, not a substitute for authorizing valid methods.

## 13. PUT, PATCH, DELETE: all write operations, yet different permissions

| Request | API semantics | Required checks |
| --- | --- | --- |
| `PUT /documents/D42` | Replace representation per contract | Only updatable fields; state/tenant/version |
| `PATCH /documents/D42/content` | Edit content | `document:update-content`, owner, and `draft` |
| `PATCH /documents/D42/metadata` | Edit metadata | Separate permission if touching classification/owner |
| `DELETE /documents/D42` | Delete or soft delete | `document:delete`, retention, legal hold |
| `POST /documents/D42/restore` | Restore | `document:restore`, state, and separate approver |

**Idempotent PUT does not mean a role may replace the whole object.** If JSON allows changing `ownerId`, `tenantId`, `classification`, or `status` while the API checks only `document:update-content`, attackers can exploit **mass assignment**.

With `PATCH`, inspect the **actual fields present in the payload and intended changes**, not merely the method. Editing a document's content may be allowed while transitioning directly from `draft` to `published` is forbidden.

`DELETE` may be implemented as a soft delete; soft deletion does not relax permission requirements. Endpoints for viewing deleted items, restoring, purging/retention, or accessing attachments also need separate checks.

## 14. Method override, proxies, and routing: avoiding guard bypasses

Some stacks support headers or form parameters like `X-HTTP-Method-Override`, `_method=DELETE`, or proxy method rewrites. This is a compatibility feature, **not an authorization mechanism**.

A vulnerability can arise when:

1. Authorization middleware checks the **original method `POST`** and permits `document:comment:create`.
2. A downstream layer rewrites it to **`DELETE`**.
3. The router/service executes deletion while permissions were checked for commenting.

**Security requirement:** the entire pipeline must agree on one **final canonical method/route/action** selected to run the handler. If method override is enabled, configure trust and ordering so authorization runs on the **post-dispatch function**, not just the initial method. If unnecessary, disable override.

### Route variations to test

| Case | Test question |
| --- | --- |
| `GET /documents/D42` vs. `HEAD /documents/D42` | Do both enforce the same data guards? |
| `/admin/users` vs. `/api/admin/users` | Is any admin endpoint on an unguarded secondary path? |
| Trailing slash, uppercase/lowercase, URL encoding | Do router and middleware match differently? |
| Wildcard `/:id` route vs. specific `/export` route | Are parameters misparsed or routed to a weaker handler? |
| Gateway URL/method rewrite | Does the service evaluate the action of the real handler? |
| Method override | Does the guard check the method before or after override? |
| Legacy API version | Does v1 still expose endpoints guarded more weakly than v2? |

Never assume that because `/api/v2/...` is protected, `/api/v1/...`, internal APIs, or route aliases share equivalent policies.

## 15. RPC, GraphQL, gRPC, WebSocket, and jobs do not fit simple REST tables

Many systems use `POST` for **every function**:

```http
POST /rpc
Content-Type: application/json

{"method":"invoice.approve","params":{"invoiceId":"INV-42"}}
```

Here the HTTP method is merely `POST`; the real function is `invoice.approve`. The backend must map the **server-recognized operation** to action `invoice:approve`, then verify permissions and object. Never trust a client-supplied `isAdmin=true` field.

### Interface types

| Interface | Where is the real function? | Where to enforce permissions? |
| --- | --- | --- |
| REST | Route + method selects handler | Route guard and action-owning service |
| GraphQL | Query/mutation and each resolver/field | Resolver or shared service; field/object policy |
| JSON-RPC | Operation name in request | Dispatcher allowlist + handler + business service |
| gRPC | RPC service/method | Appropriate interceptor and domain service |
| WebSocket | Message type and resource ID | Every message/action, not just at connection open |
| Message queue | Job type, actor, tenant, resource | Worker/consumer before side effects |
| CLI/admin task | Command/operation | Command handler/service with identity and scope |

Authenticating a WebSocket or service-to-service connection once **does not authorize every subsequent message/operation**. When a backend service function can be called across multiple transports, place core authorization logic at the **domain/service boundary** rather than relying solely on HTTP controllers.

### GraphQL specifics

`query` does not imply "public read"; resolvers can return private data. `mutation` is no substitute for specific permissions. One GraphQL request can request multiple fields and objects, and each data path needs its own policy—never check only the top-level operation and expose all nested resources.

## 16. Function-level and object-level are both required for list, bulk, and export

### Listing and searching

`document:list` permits invoking the list query function, not returning **every** document. Queries must filter by tenant, ACL, ownership/classification, and state, applying filters before pagination and totals:

```sql
-- Example applies only to a policy where viewers read internal published docs.
-- Server must first authenticate user and tenant membership.
SELECT d.id, d.title, d.status
FROM documents AS d
WHERE d.tenant_id = :verified_tenant_id
  AND d.status = 'published'
  AND d.classification = 'internal'
ORDER BY d.id
LIMIT :page_size;
```

This query **does not apply ACLs/ownership for other policies**, so it cannot substitute for all rules. If `restricted` documents must be returned per ACLs, add predicates matching the real policy and preserve proper projections.

### Bulk operations

With `POST /documents/bulk-publish`, a role holding `document:publish` cannot necessarily **publish every document in the list**. Each object must be checked: tenant, `in_review` state, distinct creator, version, and MFA. The API must define **all-or-nothing** vs. **partial success** and ensure valid items never pull cross-tenant items through.

### Exports and signed download URLs

`POST /documents/D42/export` may be allowed to enqueue a job, yet **publishing the file** must obey execution-time/revocation policies. Issuing overly broad signed URLs without object limits or expirations renders URL-creation endpoint protection insufficient. File download gateways, object storage, and background jobs must all enforce the designed scope.

**A function permission grants invoking an operation; it does not grant access to every object the operation touches.**

## 17. CSRF, idempotency, and authorization are distinct controls

Never infer one control from another:

| Concept | What does it protect against? | Replaces authorization? |
| --- | --- | --- |
| **Authentication** | Who the caller/session is | No |
| **Function-level authorization** | Whether subject may call this action | Necessary layer; insufficient for objects |
| **Object-level authorization** | Whether subject may act on specific object | Necessary layer; insufficient for all conditions |
| **CSRF protection** | Browser tricked into sending actions with automatic cookies/credentials | No |
| **Idempotency key** | Retries causing unintended duplicate effects | No |
| **Input validation** | Data has valid types/structure/bounds | No |
| **Rate limiting** | Restricting operation frequency | No |
| **CORS** | Cross-origin response reading in browsers | No |

For example, `POST /invoices/approve` with a valid CSRF token must still verify the user holds `invoice:approve`, the invoice belongs to the right tenant, and it is not already approved. A request with a valid idempotency key is likewise not automatically permitted to execute.

In apps using session cookies, protect state-changing functions against CSRF with appropriate mechanisms; never design a `GET` that performs business mutations assuming only browser buttons invoke it.

## 18. Distinguishing HTTP responses when a function is blocked

Returning accurate status codes helps operations and avoids masking vulnerabilities:

| Scenario | Common code | What to preserve |
| --- | --- | --- |
| Invalid session/token | `401 Unauthorized` | Do not invoke protected function |
| Authenticated subject lacking function permission | `403 Forbidden` | Zero side effects |
| Not allowed to see object or object absent | `404 Not Found` (per API) | Do not confirm existence of sensitive objects |
| Unsupported method for route | `405 Method Not Allowed` | Do not fall through to another handler; `Allow` per contract |
| State/version changed before commit | `409 Conflict` | Do not write against stale precondition |
| Payload fails schema | `400 Bad Request` or `422` per contract | Do not execute unauthorized fields/actions |
| PIP/PDP or policy config failure | `500`/`503` depending on cause | Do not grant permission by default |

**Not every authorization failure returns `403`.** If a request cannot be evaluated due to a PIP timeout, it is an operational failure; even if `503` is returned, the PEP must block the function. Nor should an invalid method (`405`) ever be auto-rerouted to a "similar" `GET`/`POST` for convenience.

### Recommended audit content

```json
{
  "event": "authorization.function_decision",
  "requestId": "req-1042",
  "subjectId": "u17",
  "tenantId": "T1",
  "httpMethod": "POST",
  "routeTemplate": "/documents/:id/publish",
  "action": "document:publish",
  "resourceType": "document",
  "resourceId": "D42",
  "effect": "DENY",
  "reasonCode": "function-permission-missing",
  "policyVersion": "document-access-v4"
}
```

Audits should record the **matched route template/operation**, not only raw URLs containing user data. Never log access tokens, passwords, document contents, sensitive request bodies, or cross-tenant data to unauthorized log readers.

For write operations, record the **authorization decision** and **commit outcome** separately. `PERMIT` does not prove the database changed; an error response after commit does not automatically roll back side effects.

## 19. Common anti-patterns

| Anti-pattern | Consequence | Safe approach |
| --- | --- | --- |
| `if (method === "GET") allow()` | Data leaks via GET/HEAD | Read policy per function/object |
| `if (method === "POST") requireEditor()` | Viewers invoke admin/export functions | Explicit action mapping per route |
| Hiding publish button only in frontend | Direct API calls still publish | PEP in server/service |
| `requireLogin()` for all endpoints | Regular users call admin operations | Separate authorization per business action |
| Checking role without checking tenant/id | BOLA/IDOR or cross-tenant access | Server-side object/tenant authorization |
| Broad admin role across all endpoints | Excessive privileges | Business-scoped permissions and actions |
| Allowing `PATCH` to update all fields | Mass assignment, changing role/owner/status | Field allowlists and dedicated actions |
| Guarded v2 API, unguarded v1 | Bypass via legacy version | Inventory and test all exposed routes |
| `HEAD`/`OPTIONS` returning extra metadata | Discloses existence or details | Classify response content and limit data |
| Method override after authorization | Guard checks one action, handler runs another | Canonical dispatch/action prior to enforcement |
| Guarding controllers only, skipping workers/RPC | Secondary paths bypass checks | Domain service/worker enforcement |
| Shared `PERMIT` cache across methods/paths | Read permission reused for publish | Key by action, subject, tenant, resource, context |
| PDP/PIP exceptions returning `true` | System error becomes permission | Fail-closed, audit failure |
| Treating CORS/CSRF/rate limits as RBAC | Non-browser clients call unauthorized actions | Design each control independently |

## 20. HTTP method and function test matrix

Do not unit-test only the policy function: run **integration tests through the real router**, verifying responses, returned data, DB state, and side effects on denied requests.

| ID | Test case | Expected result |
| --- | --- | --- |
| F01 | Viewer `GET /documents/D42` with read access | `PERMIT` if object/context valid |
| F02 | Viewer `POST /documents/D42/publish` | `DENY`, not published |
| F03 | Editor `POST /documents/D42/comments` in valid state | May `PERMIT` |
| F04 | Editor uses same `POST` to publish | `DENY` |
| F05 | Reviewer publishes `in_review` document, distinct creator, MFA | `PERMIT` with data guards |
| F06 | Reviewer publishes own document | `DENY` per SoD |
| F07 | Reviewer publishes `draft` document | Transition not executed |
| F08 | Reviewer lacks MFA | Not published |
| F09 | User has role in T1, document in T2 | No cross-tenant access |
| F10 | Editor calls `PATCH /documents/D42/content` on another owner's doc | No unauthorized write |
| F11 | Editor sends content payload with `ownerId` | Invalid field rejected |
| F12 | Viewer `DELETE /documents/D42` | `DENY`, document not deleted |
| F13 | Valid tenant admin `POST /tenants/T1/role-grants` | Grants only within scope/SoD |
| F14 | T1 tenant admin grants role to T2 user against policy | `DENY`, no grant created |
| F15 | `GET` on sensitive admin endpoint | Not public merely for being GET |
| F16 | `HEAD` on unreadable document | No sensitive metadata leaked |
| F17 | `OPTIONS` preflight succeeds then unauthorized `POST` | `POST` still blocked |
| F18 | Unsupported method on endpoint | `405`/standard handling; no wrong dispatch |
| F19 | Method override tries turning POST into DELETE | Does not bypass DELETE action guard |
| F20 | v1 and v2 APIs for same publish function | Both enforce equivalent policy |
| F21 | Wildcard route or altered URL encoding | Selects right handler/guard, no bypass |
| F22 | JSON-RPC `method=invoice.approve` by viewer | Not approved despite HTTP POST |
| F23 | GraphQL publish mutation by insufficient role | Denied by resolver/service |
| F24 | Valid WebSocket connection sends sensitive message | Each action still checked |
| F25 | Worker receives publish job after role revocation | Not executed against contract |
| F26 | GET list with another tenant's filter | Results/count leak no data |
| F27 | Bulk publish includes cross-tenant object | That item is not published |
| F28 | PDF/download URL generated from export API | Right action, scope, TTL, and download check |
| F29 | PIP timeout loading membership | No `PERMIT`; zero side effects |
| F30 | PDP returns `INDETERMINATE` | PEP skips handler |
| F31 | Document changes state/version after `PERMIT` | Conditional update matches nothing |
| F32 | Expired token with valid action in request | Authentication blocks before function |
| F33 | Decision cache of `document:read` reused for `document:publish` | Does not reuse wrong permission |
| F34 | Action absent from permission catalog | Default deny |
| F35 | Direct call to service function via internal path | Does not bypass authorization boundary |

### Invariants to prove

```text
No valid final PERMIT for the matched action
  => Do not execute protected function.

Same HTTP method, different business actions
  => Do not implicitly share permissions.

Subject has function permission but lacks resource permission
  => Do not execute on that resource.

Subject has membership only in T1 and resource belongs to T2
  => Cannot cross tenant boundary via another route/method.

PIP/PDP failure, method override, or router alias
  => Never creates an authorization bypass branch.
```

For write actions, tests must re-read the DB after denied requests to confirm **zero changes**; for export/list/download, verify **no unauthorized data or signed URLs** are released.

## 21. Applied exercise: multi-tenant invoice API

A system has two tenants `A`, `B`, and roles `employee`, `finance_reviewer`, `finance_approver`, `tenant_admin`. Invoices have `id`, `tenantId`, `createdBy`, `status`, `amountMinorUnits`, `version`.

Existing endpoints:

```text
GET    /invoices
GET    /invoices/{id}
POST   /invoices
PATCH  /invoices/{id}
POST   /invoices/{id}/submit
POST   /invoices/{id}/approve
POST   /invoices/{id}/export
DELETE /invoices/{id}
POST   /rpc
```

Business requirements:

- Employees create invoices and edit `draft` invoices they created, within the right tenant.
- Reviewers read `submitted` invoices in their own tenant.
- Approvers approve `submitted` invoices within limits, not created by themselves, with valid MFA.
- `invoice:export` is only for a separately granted group; never inferred from read rights.
- Tenant admins manage memberships in their own tenant only; do not automatically gain `invoice:approve` or full data export.
- RPC `POST /rpc` with `invoice.approve` and `invoice.export` must enforce the same policies as REST.

**Tasks:**

1. Build a table of **method + path → function → business action → role/conditions** for all endpoints.
2. Explain why a single `if (method === "POST") allowFinance()` rule fails for submit, approve, export, and RPC.
3. Identify where PEP, PDP, and PIP enforce function, tenant, object state, and SoD checks.
4. Design the `invoice:approve` policy: active membership, matching tenant, `submitted`, distinct creator, within limit, valid MFA.
5. Propose the `PATCH /invoices/{id}` payload schema to prevent creators from setting `status=approved`, `createdBy`, or `tenantId`.
6. Design a conditional update statement checking `tenant_id`, `status`, `version`, and current permissions as required.
7. List at least 12 test cases covering wrong role, cross-tenant object, swapped URL ID, HEAD/OPTIONS, RPC, API alias, method override, stale cache, PDP timeout, batch/export, and races.
8. Propose an audit event with route template, method, action, resource, policy version, decision, and commit outcome.

**Reference check:** `POST /invoices/{id}/approve` must bind to `invoice:approve`, distinct from `POST /invoices/{id}/export`. A tenant A approver must not approve a tenant B invoice; a request with the right role where the caller created the invoice must still be denied. Hiding the approve button in the frontend is not enforcement, and a pre-commit `PERMIT` does not guarantee the invoice remains `submitted` at write time.

## 22. Function-level authorization design checklist

- [ ] Every route/operation has an explicit **business action** and accountable owner.
- [ ] Permissions are never inferred solely from HTTP methods or unreviewed endpoint names.
- [ ] Permission catalog, role–permission mappings, tenant/project scopes, and object/context rules exist.
- [ ] Sensitive functions like approve, export, share, grant-role, and delete are separated from general permissions.
- [ ] Subject authentication runs before authorization.
- [ ] Server/service PEPs require a `PERMIT` decision prior to side effects.
- [ ] Roles/memberships are verified in the **exact tenant**, and real objects are loaded from trusted sources.
- [ ] Guards for object state, ownership, ACL, classification, MFA, and field-level access are applied where needed.
- [ ] `GET`, `HEAD`, `OPTIONS`, `PUT`, `PATCH`, `DELETE`, and unsupported methods are explicitly handled.
- [ ] CORS, CSRF, input validation, and idempotency are handled **additionally**, never instead of authorization.
- [ ] Method override, proxy rewrites, route aliases, legacy API versions, and wildcards create no bypass paths.
- [ ] GraphQL/RPC/gRPC/WebSocket/jobs enforce equivalent business-function policies.
- [ ] List, bulk, export, and download cannot exceed per-object or dataset permissions.
- [ ] Write operations enforce timely transactions/versions/preconditions; TOCTOU is addressed.
- [ ] PIP/PDP failures or missing policies never turn into an implicit `PERMIT`.
- [ ] Audits log method, matched route, business action, object, tenant, policy version, and outcome.
- [ ] Test matrix covers happy path, DENY, cross-tenant, method spoofing, secondary API paths, and side effects.

## 23. Key takeaways

**HTTP methods describe protocol semantics, whereas function-level authorization decides who may invoke a business function.** `GET` is not automatically public; `POST` does not mean all writes share one permission; `PUT`, `PATCH`, `DELETE`, `HEAD`, and `OPTIONS` all need handling matching their contracts and disclosure risks. **Map routes/operations to server-defined actions**, verify roles/permissions alongside **resource, tenant, object state, and context** at the PEP/PDP, run handlers only on a valid final `PERMIT`, and protect secondary API paths and commit time. This prevents both **Broken Function Level Authorization** and related vulnerabilities such as **BOLA/IDOR, mass assignment, and method/route bypasses**.
