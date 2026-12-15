# Authorization in the Request Lifecycle

In a multi-user system, **authentication** answers the question *"Who is sending the request?"*, while **authorization** answers *"Is that subject allowed to perform this action on this resource, in the current context?"* A successful login only establishes identity; it does not guarantee a user can view every document, change every setting, or access another tenant's data.

Authorization is not a single check at the beginning of a request. A single request may require checking permission to invoke the function, permission on the **specific object** being accessed, and the data scope the query is permitted to read or modify. This lesson follows an HTTP request lifecycle from the moment it reaches the server until a response is returned, illustrated using a document management API in a multi-tenant SaaS application.

## Learning Objectives

After this lesson, you will be able to:

- Identify the stages of authentication, building a trusted context, authorization, data querying, enforcement, and audit logging within a request.
- Model authorization decisions using **subject – action – resource – context** and distinguish function-level checks from object-level checks.
- Combine **RBAC** (roles), **ABAC** (attributes), ownership, and **tenant** boundaries on the server side.
- Choose appropriate denial responses, apply **deny by default**, reduce information disclosure, and avoid vulnerabilities like BOLA/IDOR.
- Design tests proving consistent authorization enforcement at both the API and data layers.

## 1. From Request to Authorization Decision

Consider the request:

```http
GET /api/tenants/t-42/documents/doc-900
Authorization: Bearer <access-token>
```

The server must verify **who the sender is**, whether they **belong to tenant `t-42`**, whether their role permits **reading documents**, and whether document `doc-900` belongs to that tenant and satisfies privacy policies. Checking only that the access token is valid is insufficient.

| Component | Meaning | Example |
| --- | --- | --- |
| **Subject** | The identity requesting the action; can be a user, service, or API client | User `u-17` |
| **Action** | Operation to perform, using permission names aligned with policy | `document:read`, `document:update` |
| **Resource** | The exact object or collection the action targets | Document `doc-900` |
| **Context** | Decision-relevant factors verified from appropriate sources | Active tenant, membership, document status |

A helpful mental model is:

```text
Decision = Policy(subject, action, resource, context)
Decision ∈ {ALLOW, DENY}
```

In practice, a policy engine may also return reasons, obligations to execute, or error states. However, **when there is insufficient information to prove access rights, the safe default outcome is deny**. Never treat a missing policy or an authorization service failure as `ALLOW`.

### Overall Processing Flow

```mermaid
flowchart TD
    A["Client sends HTTP request"] --> B["Router / gateway: identify endpoint"]
    B --> C{"Valid identity authenticated?"}
    C -- "No" --> U["401 Unauthorized"]
    C -- "Yes" --> D["Build subject and trusted context"]
    D --> E["Determine action and tenant"]
    E --> F{"Allowed to call function in tenant?"}
    F -- "No" --> V["403 Forbidden"]
    F -- "Yes" --> G["Query resource with tenant scope"]
    G --> H{"Resource exists in scope?"}
    H -- "No" --> N["404 Not Found"]
    H -- "Yes" --> I{"Object/attribute policy allows?"}
    I -- "No" --> V
    I -- "Yes" --> J["Read or modify data with permission guards"]
    J --> K["Return response with permitted data"]
    U --> L["Record appropriate event"]
    V --> L
    N --> L
    K --> L
```

The diagram shows a common implementation, not a rigid order for every API. For example, a list API can apply authorization policy to *filter directly inside the database query* rather than loading every object and checking them one by one. What matters is that **every path to data or sensitive operations passes through the proper policy enforcement point**.

## 2. Checkpoints in the Request Lifecycle

### Step 1: Receive Request and Identify the Operation

The router maps the method and path to a handler. The server should assign a business-meaningful action such as `document:read`, `document:publish`, or `member:invite` instead of inferring permissions purely from the HTTP verb: a `POST` request could create a document, approve a document, or invite a user, each governed by different policies.

At this step, a gateway may apply request size limits, format validation, and general protections. However, **gateway checks do not replace business-data authorization**: gateways typically do not know who owns a document or the state of a database record.

### Step 2: Authentication to Establish a Trusted Identity

The server verifies the session, JWT, API key, or configured authentication mechanism. For JWTs, verify the signature and required claims such as issuer, audience, and expiration; for sessions, look up state and validity. If authentication fails or a login-required request lacks credentials, return `401 Unauthorized` (typically with an appropriate challenge).

This step produces a **principal/subject** with a verified identity. Keep in mind:

- `userId` from a valid session/token can serve as the subject identifier.
- `tenantId` in the URL or header is **client-selected input**, not proof of membership in that tenant.
- Roles or scopes in a token are usable only if the system trusts the issuer, understands their exact scope, and accepts permission-update latency. Frequently changing or immediately revocable permissions may require checking current state.

### Step 3: Build the Authorization Context

After authentication, the server assembles verified data: user ID, tenant membership, role in the **specific tenant**, client scopes, organization policies, and other needed attributes. Never take user roles from the request body, and never trust a client-supplied header like `X-User-Role: admin`.

For example, the same user `u-17` can be `admin` in tenant `t-42` yet only `viewer` in tenant `t-99`. Roles must always bind to a **scope**; a global role accidentally applied across all tenants is a dangerous flaw.

### Step 4: Check Function-Level Authorization

In the controller, middleware, or service, the **Policy Enforcement Point (PEP)** requests an authorization check for the identified action. The **Policy Decision Point (PDP)** returns a decision by applying configured policies to subject, action, resource, and context.

For instance, `document:publish` requires role `editor` or `admin` in the tenant, whereas `document:read` may allow `viewer`. If the subject lacks permission to invoke the function, abort before running business work. This layer helps prevent **BFLA** (Broken Function Level Authorization), where callers invoke endpoints directly that their role is not permitted to use.

### Step 5: Verify the Exact Resource and Tenant Boundary

Permission to invoke a function does not mean permission to act on **every** record. The server must load the resource with tenant constraints and evaluate the resource's own attributes: owner, shared recipients, data classification, workflow status, parent-object relationships, and so on.

For example, an `editor` may update documents they created but not locked documents, or a `viewer` may read only tenant-public documents. For nested paths such as `/projects/{projectId}/documents/{documentId}`, prove that the document **actually belongs to that project**; both project and document existing independently is not enough.

This is where **BOLA** (Broken Object Level Authorization), commonly called **IDOR**, is prevented: tampering with an ID in the URL to read or modify an unauthorized object.

### Step 6: Enforce Permission Limits at the Query and Mutation Layer

For list APIs, authorization must shape the **result set**: query only records the subject is allowed to view, combining tenant, ownership, sharing, and other attributes. Never load all system documents and rely on the frontend to hide unauthorized rows.

For write operations, repeat critical constraints in the update statement or within a transaction. Checking the owner and then updating by ID alone later can suffer from **TOCTOU** (time-of-check to time-of-use): owner, state, or permissions may change between check and write. Use transactions, record locks, `WHERE` predicates, and/or optimistic locking as appropriate for the business flow.

### Step 7: Return Response and Record Audit Logs

Responses should contain only permitted fields. Permission to view a document does not automatically permit seeing sensitive fields such as internal notes, secrets, or administrative permission lists. For failed operations, responses should be consistent to minimize leaking resource existence.

Audit logs can record `actorId`, `tenantId`, `action`, resource type and ID, `ALLOW/DENY` outcome, timestamp, request/correlation ID, policy version, and an appropriate reason. Do not log access tokens, passwords, sensitive content, or unnecessary personal data. **Auditing provides decision traceability, not an authorization mechanism**; logging does not fix an endpoint missing checks.

## 3. Combining RBAC, ABAC, and Object-Level Permissions

Models often work together within the same request:

| Control layer | Question | Example |
| --- | --- | --- |
| **RBAC** | Does the subject's role permit the action? | `viewer` has `document:read`, not `document:publish` |
| **Tenant boundary** | Does the subject have access in the tenant, and does the resource belong to that tenant? | User in `t-42` cannot read data in `t-99` |
| **Object-level / ownership** | Does the subject have an allowed relationship to the exact resource? | Only the owner or shared users can view private drafts |
| **ABAC** | Do attributes of subject, resource, and context satisfy policy? | Editable only when `document.status = draft` and edit permission holds |

For example, the decision to update a document can be expressed as:

```text
ALLOW document:update when simultaneously:
  subject is an active member of resource.tenantId
  subject has role editor or admin in that tenant
  resource.status is draft
  and (subject is owner or granted edit permission on resource)
If any mandatory condition fails: DENY.
```

Real policies may differ from this example, but conditions must be **explicit, testable, and consistently applied across every entry point**: REST endpoints, GraphQL resolvers, background jobs, admin APIs, and message consumers. A background worker using a service identity must also be granted only the right permissions and scope; it should not run by default with privileges spanning all tenants.

## 4. Server-Side Implementation Example

The following example uses TypeScript-like illustrative code to clarify each layer's responsibility without tying to a specific framework or ORM. API: `GET /api/tenants/:tenantId/documents/:documentId`. Assume authentication middleware has already verified the token and loaded the subject and memberships from a trusted source.

```ts
type Role = "viewer" | "editor" | "admin";
type Membership = {
  tenantId: string;
  role: Role;
  active: boolean;
};
type Subject = {
  userId: string;
  memberships: Membership[];
};
type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "tenant" | "private";
  title: string;
  body: string;
};

function hasPermission(role: Role, action: "document:read"): boolean {
  const allowedRoles = {
    "document:read": ["viewer", "editor", "admin"],
  } as const;
  return allowedRoles[action].some(allowed => allowed === role);
}

async function getDocument(req: Request, res: Response) {
  // requireSubject returns only an authenticated subject; otherwise raises 401.
  const subject: Subject = requireSubject(req);
  const tenantId = req.params.tenantId;          // untrusted input
  const documentId = req.params.documentId;      // untrusted input

  // Role is valid only within a tenant the user actually belongs to.
  const membership = subject.memberships.find(
    m => m.tenantId === tenantId && m.active
  );
  if (!membership || !hasPermission(membership.role, "document:read")) {
    throw new ForbiddenError();                   // 403
  }

  // Queries always scope by tenant; select only fields that need to be returned.
  const document: Document | null = await documentRepository.findOne({
    id: documentId,
    tenantId,
  });
  if (!document) throw new NotFoundError();       // 404

  // Object-specific policy: private only for owner or tenant admin.
  const canReadPrivate =
    document.ownerId === subject.userId || membership.role === "admin";
  if (document.visibility === "private" && !canReadPrivate) {
    throw new NotFoundError();                    // hide existence if policy requires
  }

  audit.record({
    actorId: subject.userId,
    tenantId,
    action: "document:read",
    resourceId: document.id,
    decision: "ALLOW",
  });
  return res.json({
    id: document.id,
    title: document.title,
    body: document.body,
  });
}
```

Here `documentRepository.findOne({ id, tenantId })` represents querying with **both conditions simultaneously** in the database. Repository methods, exceptions, audit recording, and `Request/Response` types are purely illustrative. In a real app, a shared error handler should return consistent status codes and log denied cases too without leaking sensitive data.

To avoid mixing resource loading with authorization, you can separate code into `loadResourceWithinTenant`, `authorize(subject, action, resource, context)`, and `execute`. The core point is that **business services must enforce permission invariants**, even when new endpoints are added that bypass old middleware.

### Why Must Queries Scope by Tenant?

A tenant-safe query:

```sql
SELECT id, tenant_id, owner_id, visibility, title, body
FROM documents
WHERE id = :document_id
  AND tenant_id = :tenant_id;
```

If you query only `WHERE id = :document_id` and assume the document belongs to the tenant in the URL, a user authorized in `t-42` could accidentally retrieve a `t-99` document by swapping the ID. For search, count, export, analytics, pagination, and related-table queries, the same permission-scoping principle must be applied consistently. **Never filter only the visible list while forgetting aggregates or exports.**

For updates, bind both business permissions and state at write time:

```sql
UPDATE documents
SET title = :new_title,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :tenant_id
  AND owner_id = :actor_id
  AND status = 'draft'
  AND version = :expected_version;
```

This example illustrates an "owner may edit drafts" policy and optimistic locking. If the affected row count is `0`, the server must choose an appropriate business response (`404`, `403`, or `409`) without revealing unauthorized resources. The SQL statement is only **part** of the defense: prior steps must still prove action/role permission, tenant membership, and validate which fields are allowed to change.

## 5. Status Codes and Limiting Returned Information

| Scenario | Common HTTP code | Notes |
| --- | --- | --- |
| Missing or invalid authentication for a login-required resource | **401 Unauthorized** | This is an **authentication** error despite the confusing HTTP status name |
| Authenticated, but lacks permission to perform the action | **403 Forbidden** | Re-authenticating is not the default resolution |
| Object does not exist within the scope the caller is allowed to see | **404 Not Found** | Can be used to avoid disclosing forbidden objects |
| Write operation encounters a version/state conflict | **409 Conflict** (or suitable code) | Only when exposing conflict info is warranted |
| Allowed and processed successfully | **200 / 201 / 204** depending on operation | Return only permitted data and fields |

There is no rule requiring every authorization failure to return `404`. Establish a consistent policy across APIs and resource types. Avoid returning messages like "Document doc-900 exists but belongs to another tenant" to subjects not allowed to know that fact.

## 6. Vulnerabilities That Appear When a Checkpoint Is Skipped

| Mistake | Exploitation scenario | Prevention |
| --- | --- | --- |
| **Checking only login** | Any logged-in user can call admin APIs | Check action/permission on the server |
| **BOLA / IDOR** | Swap `documentId` to read someone else's document | Object-level authorization; query by tenant, owner, and sharing |
| **BFLA** | `viewer` calls `publish` directly despite hidden UI button | Check business permissions at endpoint/service |
| **Cross-tenant access** | Tenant A user sends tenant B path or header | Check membership per tenant; DB scoping and related relations |
| **Trusting client role/owner** | Send fake `role=admin` or `ownerId` in body | Fetch permissions from trusted sources; allow editing only granted fields |
| **Mass assignment** | Update request includes `isAdmin`, `tenantId`, or `ownerId` | Whitelist editable fields and authorize sensitive fields separately |
| **UI-only filtering** | UI hides rows, but API returns full list | Filter on the server and database |
| **Skipping checks with caches/jobs** | Shared cache keys; background worker processes all tenants | Include identity/tenant and policy in cache keys; authorize background flows |
| **Using stale permissions** | Role revoked while token/cache still permits | Define validity TTLs, invalidation, and re-lookups as needed |

**Defense in depth:** middleware rejects invalid requests early; services understand business actions; repositories or databases ensure queries never cross data boundaries. Some systems also use Row Level Security (RLS) as an extra defense layer, though database session/tenant context must still be configured properly and all access paths tested.

## 7. Policy Governance and Layer Responsibilities

Authorization policies should have a clear, reviewable source of truth. Avoid scattering hard-to-follow checks like `if (role === "admin")` across controllers with differing meanings. A centralized permission table or policy engine helps keep action, role, resource, tenant, and ABAC condition definitions uniform.

Common separation of responsibilities:

1. **Authentication component:** verifies identity and session/token, providing a trusted subject.
2. **PEP at API/service:** identifies the action, requests a permission check, and **actually blocks** denied requests.
3. **PDP / policy layer:** returns decisions based on active policy and relevant attributes.
4. **Repository / database:** applies scoping, enforces query/write predicates, and upholds data invariants.
5. **Audit / observability:** records decisions, applied policy versions, and appropriate diagnostics.

Policy changes need owners, reviews, versioning, rollout/rollback plans, and testing on both allowed and denied cases. Caching `ALLOW` decisions must account for **subject, tenant, action, resource, policy version, and expiration**, especially when permissions can be revoked. When the PDP or an attribute source fails, the system must fail safely; never silently grant access.

## 8. Testing Authorization Along the Request Path

Test APIs directly using identities and data from at least two tenants. Testing only that "the Edit button is hidden" will miss endpoints lacking a PEP. Example fixture data:

- Tenant A: user `alice` is an `editor`; document `A-1` is owned by Alice; `A-2` is `bob`'s private draft.
- Tenant B: user `charlie` is an `admin`; document `B-1` belongs to tenant B.
- `alice` is **not** a member of tenant B; `bob` has not granted Alice read access to `A-2`.

| Test case | Request / condition | Expectation |
| --- | --- | --- |
| Unauthenticated | GET auth-required document without session/token | `401` |
| Right tenant, permitted read | Alice GETs `A-1` | Allowed; returns only valid fields |
| Wrong tenant in URL | Alice GETs `/tenants/B/documents/B-1` | Denied; no B content returned |
| Swapped cross-tenant ID | Alice GETs `/tenants/A/documents/B-1` | Not found within A scope; no B data returned |
| Wrong object permission | Alice GETs `A-2` | Denied / existence hidden per policy |
| Wrong function permission | `viewer` calls publish endpoint | `403`; document state unchanged |
| Revoked permission | Remove membership then send new request | Denied per system freshness requirements |
| Concurrent write | Object changes state/version before UPDATE | No write bypasses predicates; conflict handled cleanly |
| Collection filtering | Alice calls list/search/export/count | No records or metrics outside permitted scope |
| Self-escalation | Body contains `role=admin` or `tenantId=B` | Does not alter permissions or tenant boundary |

For every denied case, inspect **both the HTTP response and data state**: no records modified, no background jobs dispatched, and no sensitive info appearing in responses or logs. Also test all API versions, internal call paths, batch APIs, and mismatched parent/child resources.

You can run matrix testing across **subject × action × resource × tenant × state** to uncover missing control layers. From policy conditions, derive at least one `ALLOW` test and one `DENY` test per constraint; always include missing-permission and non-existent-data cases to verify deny-by-default behavior.

## 9. Checklist When Designing a New Endpoint

- Which **business action** does the endpoint perform, and where is that action defined?
- Has the subject passed authentication? From which trusted source are tenant and role verified?
- Which role, object permissions, owner relationships, status, and attributes must the policy check?
- Do all queries (read, update, search, analytics, export) enforce tenant and data scoping?
- Are permission checks and writes exposed to TOCTOU risks? Which transactions or write predicates are needed?
- On denial, does the API return consistent errors without disclosing unauthorized resources?
- Are cross-tenant access, ID tampering, direct API calls, revoked permissions, and background paths tested?
- Can allow/deny decisions be traced without logging secrets?

## Summary

In the request lifecycle, authentication establishes identity; authorization continuously binds **subject – action – resource – context** into an enforceable, testable decision. A secure design enforces permissions **on the server**, checks the **exact object**, restricts to the **right tenant**, and protects both **reads and writes**. RBAC helps decide who may call a function; ABAC, owner relationships, and tenant scope complete the decision for each specific resource. Whenever access cannot be proven, deny it and record an appropriate event.
