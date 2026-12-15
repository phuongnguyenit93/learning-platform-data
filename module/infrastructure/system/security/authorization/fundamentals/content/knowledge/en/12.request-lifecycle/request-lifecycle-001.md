# Receiving a Request

## Learning Objectives

After this lesson, you will be able to:

1. Describe the **request reception stage** in the authorization lifecycle: from the network edge until the server has a normalized request ready for authorization evaluation.
2. Distinguish **authentication**, **input validation**, **identifying action/resource/tenant**, and **authorization decision-making**; never treat an accepted request as an authorized one.
3. Identify **trust boundaries** across URLs, headers, cookies, request bodies, JWTs, proxies, queues, and service-to-service calls.
4. Prepare a trustworthy `subject – action – resource – context` dataset for the PEP/PDP, covering RBAC, ABAC, object-level permissions, and tenants.
5. Implement a server-side HTTP request reception example with safe error handling, logging/correlation, and testing against authorization bypasses such as BOLA/IDOR, tenant switching, or permission spoofing.

## 1. Where Does "Receiving a Request" Fit in the Request Lifecycle?

A client sends a request to the server to perform a business action, for example:

```http
PATCH /tenants/A/documents/D42 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
X-Request-ID: client-provided-trace

{"title":"New Document","role":"admin","tenantId":"B"}
```

This is merely **untrusted external input**. Even if the request carries an access token, a well-formed URL, and all expected body fields, the server **cannot yet conclude** that the client is authorized to modify document D42.

The **request reception** stage covers initial tasks such as ingress acceptance, determining the route/business action, limiting and parsing input, authenticating the subject when required by the endpoint, generating a correlation ID, and identifying the facts that must be queried on the server. Only then can the system evaluate and enforce permissions on the **actual resource**. The exact order depends on the framework: some size limits or HTTP checks run before authentication, while some body validations are only needed afterward.

```mermaid
flowchart TD
    A[Client / service sends request] --> B[Ingress / gateway accepts connection]
    B --> C[Request limits, routing, request ID]
    C --> D[Server-side authentication]
    D --> E{Valid identity?}
    E -->|No| X[401 / reject]
    E -->|Yes| F[Parse and validate business parameters]
    F --> G[Normalize action, tenant, and resource ID]
    G --> H[Load membership, resource, ACL, and trusted context]
    H --> I[PEP requests PDP evaluation]
    I --> J{Final decision PERMIT?}
    J -->|No| Y[Do not execute, audit]
    J -->|Yes| K[Execute with read/write-time guards]
    K --> L[Response and outcome audit]
```

**Lesson scope:** The focus is on turning an external request into **safe, verified facts** before allowing processing. Policy evaluation, database writes, and response generation are introduced to show how the stages connect, not to suggest that the reception step decides all permissions on its own.

## 2. Authentication Differs from Authorization from the Start

Within a single request, two independent groups of questions must be answered:

| Question | Example | Role |
| --- | --- | --- |
| **Who is sending this?** | Does a valid token belong to `user:lan`? | Authentication |
| **What does the request want to do?** | `document:update` or `document:share`? | Routing and action mapping |
| **What does it want to affect?** | Is D42 actually in tenant A or B? | Resource lookup and verification |
| **Is it allowed?** | Does Lan have the right role, ACL, and context? | Authorization |
| **Can it be executed safely?** | Is D42 unlocked and is the permission still valid at write time? | Enforcement/transaction |

Successful authentication does **not** imply successful authorization. A valid token belonging to Lan may allow reading D42, but not deleting D42; an admin token for tenant A does not automatically grant permissions on documents in tenant B.

In a multi-tenant system, the same user may be an `editor` in tenant A and a `viewer` in tenant B. Therefore, after authentication, the server must retrieve the **role/membership in the resource's tenant**, rather than asking "does the user have the editor role somewhere?"

**Common pitfall:** Authenticating a service with mTLS or a workload token only identifies the calling service. The service still needs its own per-action and per-resource policy; "coming from the internal network" does not mean it is allowed to modify all data.

## 3. Trust Boundaries at the Start of a Request

A request carries many sources of information; not all of them are trustworthy enough to grant permissions:

| Source | Can client control it? | Safe usage |
| --- | --- | --- |
| Path `/tenants/A/.../D42` | Yes | Only a **target selection**; verify against membership and resource from DB |
| Query string, JSON body | Yes | Parse/validate as input; do not trust `isAdmin`, `ownerId`, `permissions` from body |
| HTTP method | Client can choose request method | Server maps it to a **fixed business action** of the route/handler |
| Access token | Client can send, copy, or swap tokens | Trust claims only after verifying signature/issuer/audience/expiry and session requirements |
| Session cookie | Browser attaches automatically, vulnerable to web-layer attacks | Session lookup/verification and CSRF controls where needed |
| `X-Forwarded-For`, `Forwarded` | Can be self-asserted if ingress does not strip/block | Use only when proxy is trusted and headers are safely normalized |
| `X-User-ID`, `X-Role` | Can be forged if client reaches backend directly | Trust only when an authenticated gateway isolates connections and prevents header spoofing |
| Role, group, ACL | Should not come from client | Load from an authoritative permission store, accounting for freshness and tenant |
| Resource owner/status/tenant | Client can guess but cannot attest | Load the real resource on the server and enforce tenant boundaries |
| Request timestamp | Client can forge | Use server clock for security context |
| Message queue payload | Producer can populate/forge if pipeline is weak | Verify service principal, job record, and scope on the server |

When using an API gateway, **trust boundaries must be enforced in implementation**, not just drawn on a diagram. For example, an application may trust gateway-issued identity headers only if external clients cannot inject those headers themselves, the path from gateway to app is properly authenticated/segmented, and the app has no public path bypassing the gateway.

A useful principle: **"Input data describes what is requested; only evidence from trusted sources may grant permissions."**

## 4. Reception Steps: From Wire to Route

### 4.1. Request Controls at Ingress

The gateway/ingress layer typically handles TLS, size limits, timeouts, rate limiting, HTTP compliance, and routing. These layers mitigate resource exhaustion and parsing bugs, but **do not replace object-level authorization**.

For a document-editing endpoint, enforce maximum body size, reject unsupported `Content-Type` values, bound parameter counts, and normalize paths consistently with the framework. If the gateway and backend interpret URLs, methods, headers, or HTTP bodies differently, a request could be evaluated under one route and executed under another.

**Keep parsing consistent across layers.** Never allow a proxy to treat two paths as identical while the backend treats them as distinct; the edge to inspect a `GET` while the backend executes an update action; or two conflicting `Authorization` headers to be handled differently across layers.

### 4.2. Route Matching and Business Action Identification

Actions should be mapped on the **server**, for example:

| Route | Real Action | Target Resource |
| --- | --- | --- |
| `GET /tenants/:t/documents/:id` | `document:read` | Real document |
| `PATCH /tenants/:t/documents/:id` | `document:update` | Real document |
| `POST /tenants/:t/documents/:id/share` | `document:share` | Document and sharing permission set |
| `POST /tenants/:t/projects/:p/documents` | `document:create` | Parent project holding the new document |
| `POST /tenants/:t/invoices/:id/approve` | `invoice:approve` | Invoice and business state |

Do **not** take an `action` supplied by the client in JSON to drive policy evaluation. A client might try sending `action=document:read` to an endpoint that actually performs `update`. HTTP verbs alone are also insufficient to infer actions: `POST` can mean export, approve, create, or search; `PUT` sometimes has an upsert/create branch.

### 4.3. Parsing and Validating Input

Define schemas for path, query, and body; validate types, lengths, formats, enum values, and disallowed fields. For example, a title-update endpoint should accept only `title`, and must not let the client update `tenantId`, `createdBy`, `ownerId`, `acl`, or `role` by adding extra JSON fields.

Invalid input typically results in `400`/`422` depending on the protocol. **Valid input is not authorized input**: a syntactically valid `documentId` does not mean the user may access that document.

## 5. Server-Side Subject Authentication

Once a route is identified as requiring protection, the server needs a **trusted identity**. One of two common models applies:

- **Session cookie:** The server verifies that the session is active, bound to the user, and satisfies session conditions; apply CSRF protection for risky requests when cookies are sent automatically by browsers.
- **Bearer token/JWT:** Middleware verifies the signature and expected algorithm, issuer, audience, `exp`/`nbf`, token bindings, and applicable revocation checks; only then does it extract `subjectId`. A token with the wrong `audience` cannot be used on another API merely because it has a valid signature.

If a protected endpoint receives no valid credentials, it typically returns `401`. If credentials are valid but lack permission for the resource, it typically returns `403` or `404` according to resource-existence disclosure policies.

**Clearly distinguish three things:**

1. **Verified identity:** `subjectId` established from a valid session/token.
2. **Requested tenant:** the tenant the client is targeting, which must be verified.
3. **Effective permissions:** active permissions in the **exact tenant and resource**, retrieved from authoritative grants/roles/ACLs with appropriate freshness.

Never merge role lists from the body, query, or self-asserted headers into `verified identity`. Even role claims inside a signed token must be checked for **tenant scope and freshness after permission revocation**.

## 6. Turning a URL into a Real Resource

Suppose Lan sends:

```text
GET /tenants/A/documents/D42
```

The values `A` and `D42` **do not prove** that document D42 belongs to A, do not prove Lan has membership in A, and say nothing about the ACL. The server must execute a constrained lookup:

```sql
-- Example loading a document within the target tenant scope.
SELECT id, tenant_id, owner_id, status, visibility, version
FROM documents
WHERE id = :document_id
  AND tenant_id = :requested_tenant_id;
```

If the query returns no rows, the endpoint can return `404` without disclosing whether the document exists in another tenant. If a document does exist in A, the server must still verify that the actor belongs to tenant A and is allowed to perform `document:read` on **D42 specifically**.

**BOLA/IDOR:** A user changes `D42` to `D43`. If the server only authenticates and then queries `WHERE id = :id`, it might return someone else's document. Object-level authorization must use the ID and attributes of the **actual returned record**, not just a coarse role or an "authenticated" flag.

For a **create action**, the new object has no ID yet, so the server must load the **parent project/container** and check `document:create` there; it cannot mechanically "check the owner of a document that does not exist yet."

## 7. Building the Fact Set for Authorization

The PEP (Policy Enforcement Point) is where permissions are enforced, typically in the API/controller/service layer. The PDP (Policy Decision Point) evaluates policies. The PIP (Policy Information Point) supplies roles, memberships, ACLs, and resource attributes; the PAP (Policy Administration Point) manages policies.

A normalized request passed to the PDP might look like:

```json
{
  "subject": {
    "id": "user:lan",
    "active": true,
    "roleAtTenant": "editor"
  },
  "action": "document:update",
  "resource": {
    "id": "D42",
    "type": "document",
    "tenantId": "A",
    "ownerId": "user:lan",
    "status": "active",
    "version": 7
  },
  "context": {
    "activeTenantId": "A",
    "requestId": "server-generated-id"
  }
}
```

**This is an internal server-side fact representation**, not a body template for clients to submit. Every field must come from a trusted source:

| Field | Who sets it? | Purpose |
| --- | --- | --- |
| `subject.id` | Authentication middleware | Real principal |
| `roleAtTenant`, group membership | PIP/permission DB, scoped to exact tenant | RBAC and effective grants |
| `action` | Router/command handler | Prevents client from swapping actions |
| `resource.id/tenantId/ownerId/status` | Business DB | Object-level permissions and ABAC |
| `activeTenantId` | Client selects target, server verifies | Preserves tenant boundary |
| `requestId` | Server-generated or bounded-normalized | Log correlation, does not grant permission |
| `authTime`/`mfaAt` if required by policy | Verified session/IdP | Sufficiently fresh context for sensitive operations |

**Missing or untrusted context:** If recent MFA is required and `mfaAt` cannot be verified, the PDP must not grant access. If an ACL is missing due to a PIP error, do not fall back to "public". States such as `INDETERMINATE` or `NOT_APPLICABLE` **are not `PERMIT`** at the PEP boundary.

## 8. End-to-End Flow with a Concrete Request

Suppose Lan is an `editor` in tenant A, owns D42, and D42 is `active`. Lan wants to update the title.

```mermaid
sequenceDiagram
    actor C as Client (Lan)
    participant GW as Gateway / Ingress
    participant PEP as API / PEP
    participant IdP as Identity / Session
    participant PIP as DB + Membership / PIP
    participant PDP as Policy / PDP
    participant DB as Database
    C->>GW: PATCH /tenants/A/documents/D42
    GW->>PEP: Forward size-limited request
    PEP->>PEP: Route = document:update, validate path/body
    PEP->>IdP: Verify credentials
    IdP-->>PEP: user:lan
    PEP->>PIP: Load tenant A membership + D42
    PIP-->>PEP: role editor, owner Lan, status active
    PEP->>PDP: subject, document:update, D42, context
    PDP-->>PEP: PERMIT / DENY + reason, policy version
    alt Final PERMIT
        PEP->>DB: Update with tenant/version/status guards
        DB-->>PEP: Commit or conflict
        PEP-->>C: 200 or appropriate result code
    else Not PERMIT
        PEP-->>C: 403/404, no write
    end
```

If Lan swaps D42 for a document in tenant B, **even with a valid JWT**, a query scoped to tenant A must not return that document. If Lan's role is revoked before the write, the service must satisfy its **permission revocation contract** using appropriate transaction conditions or re-checks.

## 9. TypeScript: Receiving a Request and Building Trusted Request Context

The example below uses TypeScript types and **API pseudocode** to illustrate responsibility boundaries. Functions such as `verifyAccessToken`, `parse...`, `load...`, `authorizeDocument`, and `updateWithAuthorizationGuards` must be implemented; the code is not a standalone runnable program.

First, define the internal object produced after the request reception stage:

```ts
type Role = "viewer" | "editor" | "admin";
type Action = "document:read" | "document:update";

type VerifiedIdentity = {
  subjectId: string;
  tokenId?: string;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "active" | "locked";
  visibility: "private" | "tenant";
  version: number;
};

type TrustedRequestContext = {
  requestId: string;
  identity: VerifiedIdentity;  // Only from authentication middleware.
  action: Action;             // Only from router/handler.
  targetTenantId: string;     // Verified against membership + resource.
  resource: Document;         // From DB, never from body.
  roleAtTenant: Role;         // From role/membership store.
};

type Decision = {
  effect: "PERMIT" | "DENY";
  reason: string;
  policyVersion: string;
};

// Pure PDP example using only verified facts.
function authorizeDocument(
  facts: TrustedRequestContext
): Decision {
  const { identity, action, targetTenantId, resource, roleAtTenant } = facts;
  const deny = (reason: string): Decision => ({
    effect: "DENY", reason, policyVersion: "documents-v1",
  });
  if (resource.tenantId !== targetTenantId) {
    return deny("TENANT_MISMATCH");
  }
  const owner = resource.ownerId === identity.subjectId;

  if (action === "document:read") {
    if (roleAtTenant === "admin" || owner ||
        resource.visibility === "tenant") {
      return {
        effect: "PERMIT",
        reason: "READ_ALLOWED",
        policyVersion: "documents-v1",
      };
    }
    return deny("READ_NOT_ALLOWED");
  }
  if (action === "document:update") {
    if (resource.status !== "active") {
      return deny("DOCUMENT_LOCKED");
    }
    if (roleAtTenant === "admin" ||
        (roleAtTenant === "editor" && owner)) {
      return {
        effect: "PERMIT",
        reason: "UPDATE_ALLOWED",
        policyVersion: "documents-v1",
      };
    }
    return deny("UPDATE_NOT_ALLOWED");
  }
  return deny("UNKNOWN_ACTION");
}
```

This PDP function illustrates **RBAC** (`roleAtTenant`), **object-level permissions** (`ownerId`), **ABAC** (`status/visibility`), and **tenant isolation**. It does **not** perform DB queries, accept raw HTTP requests, or get called with self-asserted client roles/owners. Inputs must pass through **runtime schema validation** and trusted-source checks; TypeScript union types do not validate JSON at runtime.

### 9.1. PEP at the Endpoint

```ts
// PSEUDOCODE: helpers/DB/queries below are illustrative contracts.
async function patchDocumentHandler(request) {
  const requestId = createServerRequestId();
  const identity = await verifyAccessToken(request);
  if (!identity) {
    auditRequestStart({ requestId, result: "UNAUTHENTICATED" });
    return http(401);
  }

  const path = parseDocumentPathStrict(request.params);
  const body = parseTitlePatchStrict(request.body);
  if (!path.ok || !body.ok) return http(422);
  const { tenantId, documentId } = path.value;

  // Action is fixed in the handler, never taken from body/header.
  const action: Action = "document:update";
  const membership = await loadActiveMembership(
    identity.subjectId, tenantId
  );
  if (!membership) {
    auditAuthorizationDenied({ requestId, reason: "NO_MEMBERSHIP" });
    return http(403);
  }

  // Load real resource, scoped by tenant in the query itself.
  const document = await db.documents.findFirst({
    where: { id: documentId, tenantId },
  });
  if (!document) return http(404);

  const facts: TrustedRequestContext = {
    requestId,
    identity,
    action,
    targetTenantId: tenantId,
    resource: document,
    roleAtTenant: membership.role,
  };

  let decision: Decision;
  try {
    decision = authorizeDocument(facts);
  } catch {
    auditPolicyFailure({ requestId, action, tenantId, documentId });
    return http(503); // Fail closed: do not write.
  }

  auditAuthorizationDecision({
    requestId, actorId: identity.subjectId,
    action, tenantId, documentId, decision,
  });
  if (decision.effect !== "PERMIT") return http(403);

  // Execution must re-protect permissions and preconditions
  // at commit time to prevent TOCTOU, mass assignment, and cross-tenant writes.
  return updateWithAuthorizationGuards({
    actorId: identity.subjectId,
    tenantId,
    documentId,
    title: body.value.title,
    expectedVersion: document.version,
  });
}
```

**Notes on the example:** `parseTitlePatchStrict` accepts only a valid title field and rejects extra fields such as `role`, `acl`, `tenantId`, and `ownerId`. `loadActiveMembership` must verify account/membership status and role in the **exact tenant**. `updateWithAuthorizationGuards` must actually re-verify invariants at commit time, rather than running a bare `UPDATE documents SET title=... WHERE id=...`.

A dangerous vulnerability is checking permissions for D42 and then using a different ID from the body when writing. The internal contract must preserve **a single verified target resource** for the same action from normalization through execution.

## 10. Request Context Should Be Constructed Once and Protected from Mutation

When an application has multiple middlewares, it can construct a `TrustedRequestContext` object or equivalent structure after authentication/lookup and pass it into services through **a controlled internal interface**. Downstream layers should not assemble a new context from external JSON "for convenience."

A well-designed context satisfies:

- **Clear provenance:** identity from auth middleware; action from router; tenant/resource from DB/PIP; time from server.
- **Exact scope:** role bound to tenant, grant bound to resource and action—never "user is admin somewhere."
- **Defined freshness:** tokens, memberships, MFA, and ACLs have TTL/revocation rules; never assume stale caches remain valid.
- **In-flight integrity:** prevent clients or untrusted middleware from mutating `subjectId`/`role` after verification.
- **Traceability:** request ID, policy version, and internal reason codes linked to actual actions.

You do not necessarily "freeze" all facts until the end of the request: resource state and permissions can change. For sensitive reads or writes, choose an appropriate re-verification mechanism so stale decisions are not used in violation of revocation contracts.

## 11. Requests from Background Jobs, gRPC, or Other Services

Not every request is HTTP from a browser. A worker consuming from a message broker is also **a command reception point** and requires the same principles.

| Entry path | Identity to authenticate | Untrusted data |
| --- | --- | --- |
| Browser → REST | User session/token, CSRF where applicable | Self-asserted body and headers, path IDs |
| Mobile → REST | Valid user token | Self-asserted role/tenant/owner |
| API → gRPC service | Service principal via token/mTLS and (if any) delegation | Unauthenticated `X-User-ID`/metadata |
| Queue → background worker | Worker workload identity + server-side job record | `actorId`, `tenantId`, `scope` in raw message |
| Cron / scheduled task | Service identity and operational policy | "Internal job" does not imply global admin privilege |
| Partner webhook | Appropriate webhook source proof (signature/secret/mTLS...) | IP alone, event body, or external IDs |

For **on-behalf-of** tasks, services must distinguish the **initiator** from the **executing service**, verifying scope/delegation, tenant, and job expiration. Never use worker privileges to automatically exceed the user's scope. If the user's permissions are revoked while a job is queued, define and enforce the effective permission point-in-time rule.

## 12. Common Mistakes at Request Reception

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Allowing a request because the JWT has a valid signature | Authentication confused with authorization | Require policy by action, tenant, and resource |
| Using `role` from JSON body | Admin spoofing | Load role from verified membership |
| Trusting `tenantId` in the URL as proof | Cross-tenant access | Cross-check membership and resource tenant from DB |
| Checking only `document:read` on an update endpoint | Unauthorized modification | Map action from the real handler |
| Returning resource before checking permissions | Data leak, BOLA/IDOR | PEP protects every read/write path |
| Passing self-asserted `X-Forwarded-For` into network policy | Bypassing internal-network checks | Trust only configured and authenticated ingress/proxy |
| Allowing un-schematized body fields | Mass assignment, changing ACL/owner | Strict schema and allowlist of editable fields |
| No body size/timeout limits | Resource exhaustion, DoS | Enforce size limits and processing budgets |
| Caching `PERMIT` keyed only by userId | Reusing document A permission for B or another action | Key by subject, tenant, action, resource, and version; enforce TTL |
| Not separating tenant A/B roles | Permissions leak across organizations | Tenant-scoped membership, default deny |
| PIP fails and code falls back to admin default | Fail-open | Block and log error when required facts fail to load |
| Gateway has PEP but background job queries DB directly | Policy bypass path | Enforce in shared service/command layer |
| Writing first and checking permissions afterward | Unauthorized side effects despite `403` response | Authorize before effects, guard at commit |

Take special care with **request normalization**. If the gateway and backend interpret URLs, header names, method overrides, or encoding differently, policy might inspect one action while the controller runs another. Consistent parsing/routing configuration is part of edge protection.

## 13. Early Error Handling and HTTP Status Codes

Avoid returning a single status code for every failure. The following codes are a **common** classification, to be adapted to the API contract:

| Condition | Appropriate status | Notes |
| --- | --- | --- |
| Invalid body/path | `400` or `422` | Do not process schema-invalid data |
| Missing or invalid token/session | `401` | Authentication did not succeed |
| Valid credentials but lacking permission | `403` | No `PERMIT` |
| Resource does not exist or existence hidden outside scope | `404` | Reduces cross-tenant resource enumeration |
| Payload exceeds allowed size | `413` | Enforced right at ingress |
| Rate limit exceeded | `429` | Does not replace authz |
| Version/resource changed before write | `409` or `412` | Conflict; must reload and re-evaluate appropriately |
| PIP/PDP/authn dependency unavailable | `503` or appropriate service error | Fail closed, do not execute action |

**Do not leak sensitive information through errors.** Clients do not need to know whether document D42 exists in tenant B or which internal role name is missing. Detailed reasons belong in protected audits; public responses should give only an appropriate level of explanation.

**Never turn exceptions into `PERMIT`.** With engines returning `PERMIT`, `DENY`, `NOT_APPLICABLE`, or `INDETERMINATE`, the PEP proceeds only on a **valid final `PERMIT` decision** whose mandatory obligations can be fulfilled.

## 14. Request ID, Audit, and Log Trustworthiness

Upon receiving a request, the server should generate or normalize a **request ID** and attach it to traces linking gateway, PEP, PDP, DB, and workers. A client-supplied request ID header can help with correlation, **but must never be used as proof of identity or permission**; enforce length/character limits and prevent log injection.

| Audit field | Example | Purpose |
| --- | --- | --- |
| `timestamp`, `requestId` | Timestamp and correlation ID | Trace one request across components |
| `subjectId`, `principalType` | `user:lan`, `user` | Who was authenticated |
| `action` | `document:update` | Mapped business action |
| `tenantId`, `resourceId` | `A`, `D42` | Requested and verified target |
| `decision`, `reason`, `policyVersion` | `DENY`, `NO_TENANT_MEMBERSHIP`, `v1` | Explain decision |
| `executionOutcome` | `blocked`, `committed`, `conflict` | Distinguish decision from execution result |
| `duration`, `sourceCategory` | Latency, ingress source | Observe performance issues and trust boundaries |

Do not log raw bearer tokens, session cookies, passwords, document/invoice contents, or full bodies by default. Avoid logging personal IPs or sensitive data unnecessarily; control log access and retention.

A request may be rejected before authentication: in that case, **do not infer an actor** from self-asserted headers to populate `subjectId`; log an "unauthenticated" state or unverified source code instead.

## 15. Request Reception Test Matrix

Fixture: Lan is authenticated, active, an `editor` in tenant A, and owner of D42; D42 belongs to A, is `active`, `version=7`. Minh has only the `viewer` role in A. D43 belongs to tenant B; all document-editing APIs require `document:update`. Expectations include both the **decision** and **no unauthorized side effects**.

| Case | Request or condition | Expectation |
| --- | --- | --- |
| 1 | Lan `PATCH /tenants/A/documents/D42` with body `{"title":"New"}` | Evaluated for `document:update`; can commit if guards still hold |
| 2 | No token sent to route requiring authentication | `401`; no document read/write |
| 3 | Validly signed token with wrong `audience` | `401`; not treated as a valid API session |
| 4 | Expired token or untrusted issuer | `401`; no trusted identity created |
| 5 | Minh sends PATCH D42 | `DENY`/`403`; no write |
| 6 | Lan has editor role only in A but PATCHes D43 in B | No read/write on D43; `404` or safe denial |
| 7 | Request selects tenant B but document D42 belongs to A | Do not treat D42 as belonging to B; `404`/block |
| 8 | Body contains `role:"admin"` | Reject forbidden field or ignore per defined schema; no privilege escalation |
| 9 | Body contains `tenantId:"B", ownerId:"minh"` | Disallow editing permission/tenant fields; no forged data written |
| 10 | Client sends `action:"document:read"` in PATCH | Handler still evaluates `document:update`; not swapped |
| 11 | Body title is not a string or exceeds limit | `400`/`422`; no execution |
| 12 | Oversized body | `413` at ingress/backend; does not proceed |
| 13 | `X-Forwarded-For` header spoofs corporate IP | Does not alter network context unless authenticated by ingress |
| 14 | `X-Role: admin` header sent directly to backend | Does not create an admin principal |
| 15 | DB/PIP fails to load membership | No `PERMIT`; fail closed and log error |
| 16 | D42 becomes `locked` before commit | Guard blocks write violating state |
| 17 | GraphQL/gRPC accesses same action bypassing REST controller | Service PEP still enforces protection |
| 18 | Cached permission from D42 reused for D43 | Do not reuse `PERMIT` for wrong resource/action |
| 19 | Client-supplied Request ID contains newlines/control characters | Reject/safely normalize; no log injection |
| 20 | New endpoint without policy yet | Final `DENY`/`NOT_APPLICABLE`; do not allow by default |

**How to test:**

- **Parser/route unit tests:** test path/body/HTTP method parsing, duplicate headers, wrong types, sizes, invalid characters; verify server always maps the right action.
- **Authentication tests:** bad signature, wrong issuer, wrong audience, expiry, revoked session, wrong-purpose service token; must not produce a verified identity.
- **Authorization tests:** tenant-scoped roles, real resource IDs, ACL/owner, state, context; policies must default deny without `PERMIT`.
- **API/DB integration tests:** call APIs directly with forged URLs and bodies; check not only status codes, but also **unchanged DB state, no data leakage, and accurate audits**.
- **Concurrency tests:** change ACL, membership, owner, or document state while a request is pending; revocation contracts and transaction guards must hold.
- **Other entry paths:** REST, GraphQL, workers, queues, and internal APIs must have no path bypassing the PEP.

## 16. Practice Exercise

A system has two tenants `North` and `South`. An is an `editor` of North and owns document N1; Binh is an `admin` of South and does not belong to North. N1 is `active` and does not allow public sharing.

Determine the trusted facts to retrieve and the appropriate outcome:

1. An sends `PATCH /tenants/North/documents/N1` with body `{"title":"Report"}`.
2. Binh sends PATCH N1 with body `{"role":"admin","tenantId":"North"}`.
3. An sends PATCH N1 with headers `X-User-ID: binh` and `X-Role: admin`.
4. An changes the URL to document S5 in South, while still sending a North token.
5. The API receives a request to create a document in project P1 with no document ID yet. Which target must be verified?
6. The gateway checked the token, yet a worker receiving a document-update job calls the database directly without evaluating permissions. What needs to change?

**Reference answers:**

| Question | Outcome / data required | Reason |
| --- | --- | --- |
| 1 | Authenticate An; load North membership and real N1; evaluate `document:update`; can `PERMIT` | Valid actor, tenant, owner, state, and action |
| 2 | `DENY`; body rejected or forbidden fields stripped | South admin grants no permissions in North |
| 3 | Do not use self-asserted headers to override subject/role | Identity must be verified at the trust boundary |
| 4 | No access to S5; appropriate `404`/`403` | North token grants no access to South resources |
| 5 | Load **project P1 and tenant**, evaluate `document:create` on the container | New document does not exist yet to have its own ACL |
| 6 | Add PEP in service/worker and authorize for the job, tenant, and resource; guard at write time | Gateway does not protect every execution path |

## 17. Key Takeaway

**Request reception is where trust boundaries are established, not where access is granted by default.** The server must authenticate the real actor, determine the business action from the real route, validate input, verify the tenant, and load resources/roles/ACLs from trusted sources before building `subject – action – resource – context` for the PDP. The PEP may execute only after a **final `PERMIT` decision**, never allowing client-asserted fields like `role`, `ownerId`, `tenantId`, IP, or MFA to bypass policy. Request limits, logging, deny-by-default, BOLA/IDOR testing, and commit-time condition guards are the essential layers that keep the entire request lifecycle secure.
