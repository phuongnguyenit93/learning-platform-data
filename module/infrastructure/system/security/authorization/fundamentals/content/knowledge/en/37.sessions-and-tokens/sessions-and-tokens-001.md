# Session authorization context

In a multi-user application, a **session** maintains login state or session continuity, while a **token** is proof for the server to identify a request according to the designed mechanism. However, knowing who someone is **is not enough to decide** which data they can view, modify, delete, or export. To make the right decision, the server needs to build a **session authorization context**: a trusted set of information about the subject, session, tenant, current permissions, and constraints related to the request.

This topic belongs to the **Session and token** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. The lesson connects concepts of **subject – action – resource – context**, distinguishing authentication from authorization, RBAC/ABAC, object-level and tenant-level permissions, server-side policy enforcement, auditing, and testing access vulnerabilities.

Running example: An logs into a document management platform, acting as a `viewer` of tenant A and an `editor` of tenant B. A request to read a document belonging to tenant A and a request to edit a document belonging to tenant B may originate from the same login session, but must be evaluated with **different authorization contexts**.

## 1. What is a session authorization context?

In this lesson, a *session authorization context* is the server-side representation of verified facts and attributes required to evaluate permissions for **a specific request or operation**. Typically, the context includes:

| Data group | Examples | Trusted source |
| --- | --- | --- |
| Subject (`subject`) | `userId`, subject type, account status | Identity system after authentication |
| Session (`session`) | `sessionId`, active status, authentication timestamp, assurance level | Session store or verified token evidence, depending on architecture |
| Tenant scope | `activeTenantId`, active membership relationship | Server-side membership/tenant service |
| Role/scope permissions | `roles`, `permissions`, `scopes`, delegation constraints | Authoritative permission store and current policies |
| Resource (`resource`) | `documentId`, `ownerId`, `tenantId`, `classification` | Database/service owning the resource |
| Action (`action`) | `document:read`, `document:update`, `report:export` | Action determined by the server endpoint or service |
| Operation context | `requestId`, timestamp, business state, device or network when required by policy | Normalized data with a clear source and trust level |
| Policy metadata | `policyVersion`, `roleVersion`, evaluation result | Policy engine and permission management data |

**Distinguishing information layers:** A token may contain `sub` (subject) or `sid` (session), but these claims are only valid after the token is verified. Object-level permissions, tenant permissions, and ABAC conditions can change after token issuance, so effective permissions cannot be inferred solely from stale claims.

The decision can be modeled as follows:

```text
Decision = authorize(
  subject        = verified identity and attributes,
  action         = operation the server is processing,
  resource       = object loaded within the correct tenant scope,
  context        = session state, tenant, environment, timestamp,
  policyVersion  = effective policy version
)
```

Context is the **input for decision-making**; having a context does not imply that every action by the user is allowed.

## 2. Distinguishing authentication, session, token, and authorization

| Concept | Primary role | What cannot be concluded from it alone |
| --- | --- | --- |
| Authentication | Verifies identity or access credentials | Whether the user is allowed to edit a specific resource |
| Session | Links interactions to session state, supporting revocation and expiration management | That all permissions in the system remain intact |
| Access token | Carries access proof to an API according to a specific protocol | That a non-expired token means permissions on every resource are still valid |
| Authorization context | Aggregates verified attributes to evaluate permissions | Does not replace policy matching and object-level checks |
| Authorization decision | The `allow`/`deny` result for a specific action and resource | Does not mean the action has executed successfully |

A system may use a **stateful session** with a cookie containing a session ID, or an **access token** (such as a JWT) for APIs. Both models differ in how sessions are maintained and revoked, but both require validating information sources and enforcing permissions **on the server**.

### Stateful session

The browser holds a random cookie, and the server looks up the session store to determine the subject, session status, and expiration. When a session is deleted or marked revoked, the next check detects that the session is invalid. Roles and memberships must still have their own update policies; merely storing roles in a long-lived session without refreshing them can create *stale authorization*.

### Self-contained token

A JWT can have its signature and claims such as issuer, audience, expiry, or not-before verified without a session lookup per request. The advantage is easier distributed verification, but **a cryptographically valid JWT does not guarantee that roles/tenants/permissions have not changed**. The system needs an appropriate strategy: short-lived access tokens, session or revocation list checks, permission versioning, or querying current permissions for high-risk operations. Relying solely on `exp` is insufficient if immediate permission revocation is required.

A **refresh token** is used to obtain a new access token in supported flows. Refresh tokens must be strictly managed and protected; they are not credentials for business APIs to directly authorize `document:delete`.

## 3. Where is the context constructed in the request flow?

```mermaid
flowchart TD
    A[Request with cookie / access token] --> B[Verify access credentials]
    B -->|Invalid| X[401 Unauthenticated]
    B -->|Valid| C[Identify subject and session status]
    C -->|Expired or revoked| X
    C -->|Active| D[Select requested tenant]
    D --> E{Tenant membership active?}
    E -->|No| Y[403 / 404 per policy]
    E -->|Yes| F[Load current roles / grants / policies]
    F --> G[Load resource within tenant scope]
    G -->|Not found| Z[404 Not Found]
    G -->|Found| H{Evaluate subject + action + resource + context}
    H -->|Deny| K[403 / 404 and audit denial]
    H -->|Allow| L[Execute protected action]
    L --> M[Result + audit]
```

The actual sequence may vary depending on the policy engine design. The core point is that **every attribute must have a clear source**, and an allow path must never be chosen simply because permissions failed to load.

- **Authentication middleware** verifies identity credentials. It may construct a minimal *principal*, such as `userId` and `sessionId`.
- **Context resolver** retrieves session state, the selected tenant, and current permissions from trusted sources; if a required fact is missing, it halts or rejects the request depending on the error type.
- **Policy enforcement point (PEP)** sits at the API/service owning the resource, receiving the actual action and resource to request an `allow`/`deny` decision.
- **Policy decision point (PDP)** computes the result based on RBAC, ABAC, per-object permissions, and context conditions. Policy version should be tracked for operations or auditing.
- **Audit** records the decision and action at the appropriate place, along with the request ID, tenant, action, and categorized internal reason.

If the authorization service or permission source times out, the server must **fail closed**: never turn an "unknown" state into `allow`. Infrastructure errors should be categorized separately from cases where the user genuinely lacks permission.

## 4. Tenant context: selecting a tenant does not mean having permission

Suppose An has the following memberships:

| Tenant | Status | Role |
| --- | --- | --- |
| A | `active` | `viewer` |
| B | `active` | `editor` |
| C | Not a member | None |

The client may send `X-Tenant-Id: B` or a route like `/tenants/B/documents/42` to indicate **the tenant it wants to operate on**. This value is a *scope selection proposal*, not proof that An belongs to tenant B. The server must check membership from a trusted source and retrieve grants for that exact tenant.

All of An's roles must not be merged into `["viewer", "editor"]` and applied across every tenant. Doing so would allow the `editor` permission in tenant B to be mistakenly used to edit tenant A's documents: this is a cross-tenant authorization bug.

When loading an object, apply the tenant constraint in the query or the data-owning service:

```sql
SELECT id, tenant_id, owner_id, classification, title
FROM documents
WHERE id = :document_id
  AND tenant_id = :authorized_tenant_id;
```

The value `:authorized_tenant_id` must come from the verified context. If a request uses a document ID belonging to another tenant, `404` can be returned according to a policy that hides resource existence. Never use a document retrieved by querying only by `id` and return metadata to the client before checking the tenant.

**Switching tenants mid-session** is an authorization context change. Every operation must be bound to the tenant verified for that exact operation. If the system stores an "active tenant" in the session, the server must re-verify membership when switching tenants and ensure concurrent requests do not mix up each other's tenants. The context should remain immutable throughout the processing of a single request.

## 5. RBAC, ABAC, and per-object permissions

The context brings the relevant attributes together into a single decision:

**RBAC:** An has the `editor` role in tenant B; the policy may allow `document:update` for documents in tenant B. This role is fetched from An's current permissions in tenant B.

**ABAC:** The document has `classification=restricted`. The policy may require a stronger authentication level, compliant device posture, or a valid work attribute. If an essential attribute is not confirmed, the result must be `deny` or a safely handled indeterminate error, never assuming a favorable attribute.

**Object-level authorization:** An may be an `editor`, but document `doc-42` is locked or only the owner can modify it. The server must load the object's state and check the policy against the specific resource; checking roles only at the route level is insufficient.

**Action-specific policy:** `document:read` differs from `document:export`, even though both involve receiving data. The context may be identical, yet different actions lead to different decisions.

**Context can change:** Time-based conditions, project status, or document version may change between check and commit. For critical operations, use transactions, conditional update constraints, version checks, or re-checks within a consistent boundary to mitigate *time-of-check/time-of-use* (TOCTOU) flaws.

## 6. TypeScript example: building an authorization context from verified sources

The following example illustrates a service that uses an authenticated Bearer token, verifies that the session is still active, checks membership in the selected tenant, and loads current permissions. Data access and token verification functions are **ports**. In real integration, `verifyAccessToken` must perform cryptographic and claim verification using a library with trusted issuer/audience/algorithm configuration; never just decode a JWT and trust its payload.

```ts
type VerifiedIdentity = {
  userId: string;
  sessionId: string;
  authenticatedAt: string;
};

type SessionRecord = {
  id: string;
  userId: string;
  expiresAt: string;
  revokedAt: string | null;
};

type Membership = {
  userId: string;
  tenantId: string;
  status: "active" | "suspended";
  roles: readonly string[];
  grantsVersion: string;
};

type AuthorizationContext = Readonly<{
  subject: Readonly<{ id: string; type: "user" }>;
  session: Readonly<{ id: string; authenticatedAt: string }>;
  tenantId: string;
  roles: readonly string[];
  grantsVersion: string;
  requestId: string;
  policyVersion: string;
}>;

type RequestEvidence = {
  authorizationHeader?: string;
  requestedTenantId?: string;
  requestId: string; // Generated/controlled by the server
};

type Ports = {
  // Verifies signature, iss, aud, exp, nbf, token type, and allowed algorithms.
  // null means the token is invalid or absent.
  verifyAccessToken(header?: string): Promise<VerifiedIdentity | null>;

  // Returns null when not found; connection errors must be thrown, not faked as null.
  getSession(sessionId: string): Promise<SessionRecord | null>;
  getMembership(userId: string, tenantId: string): Promise<Membership | null>;
  getCurrentPolicyVersion(): Promise<string>;
};

class AuthenticationRequired extends Error {}
class AccessDenied extends Error {}
class InvalidRequest extends Error {}

async function resolveAuthorizationContext(
  request: RequestEvidence,
  ports: Ports
): Promise<AuthorizationContext> {
  // requestId must be generated by the server or received from a trusted proxy.
  const identity = await ports.verifyAccessToken(
    request.authorizationHeader
  );
  if (!identity) throw new AuthenticationRequired();

  const session = await ports.getSession(identity.sessionId);
  const sessionExpiry = session ? Date.parse(session.expiresAt) : Number.NaN;
  if (
    !session ||
    session.userId !== identity.userId ||
    session.revokedAt !== null ||
    !Number.isFinite(sessionExpiry) ||
    sessionExpiry <= Date.now()
  ) {
    throw new AuthenticationRequired();
  }

  // Tenant is a selection from the request; permission to use the tenant must
  // be verified separately via server-side membership.
  const tenantId = request.requestedTenantId;
  if (!tenantId) throw new InvalidRequest();

  const membership = await ports.getMembership(identity.userId, tenantId);
  if (
    !membership ||
    membership.userId !== identity.userId ||
    membership.tenantId !== tenantId ||
    membership.status !== "active"
  ) {
    throw new AccessDenied();
  }

  const policyVersion = await ports.getCurrentPolicyVersion();

  return Object.freeze({
    subject: Object.freeze({ id: identity.userId, type: "user" as const }),
    session: Object.freeze({
      id: session.id,
      authenticatedAt: identity.authenticatedAt
    }),
    tenantId,
    roles: Object.freeze([...membership.roles]),
    grantsVersion: membership.grantsVersion,
    requestId: request.requestId,
    policyVersion
  });
}
```

Key takeaways:

1. `verifyAccessToken` is treated as a complete verification port. Parsing `Authorization`, checking the Bearer scheme, issuer, audience, expiration, algorithm, token type, and signature must be strictly handled there. Never write `JSON.parse(atob(tokenPart))` and treat claims as trusted.
2. The `sessionId` claim only identifies which session to inspect; revocation status, expiration, and relationship to the subject come from the current session store. If the system genuinely lacks a session store, it must replace this with an appropriate token revocation/issuance strategy rather than assuming this function always exists.
3. Membership is loaded **per user–tenant pair**. Roles and `grantsVersion` are fetched at context construction time, never from an `X-Role` header or client-sent JSON.
4. If the database or permission service fails, the port must throw an operational error. Never catch all exceptions and return a default privileged membership.
5. `Object.freeze` helps prevent accidental context mutation in upper layers, but it is not a standalone security control; the primary guarantees remain trusted sources, server-side authorization checks, and data boundaries.

To use the context, **permissions must still be evaluated against the actual resource**. Example:

```ts
type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  classification: "public" | "internal" | "restricted";
  title: string;
};

type DocumentPorts = Ports & {
  // Enforce both id AND tenantId constraints at the data source.
  findDocumentInTenant(id: string, tenantId: string): Promise<Document | null>;
  decide(input: {
    subjectId: string;
    tenantId: string;
    roles: readonly string[];
    grantsVersion: string;
    policyVersion: string;
    action: "document:read";
    resource: Document;
    sessionAuthenticatedAt: string;
  }): Promise<"allow" | "deny">;
};

class NotFound extends Error {}

async function readDocument(
  request: RequestEvidence,
  documentId: string,
  ports: DocumentPorts
): Promise<{ id: string; title: string }> {
  const ctx = await resolveAuthorizationContext(request, ports);
  const document = await ports.findDocumentInTenant(
    documentId,
    ctx.tenantId
  );
  if (!document) throw new NotFound();

  const decision = await ports.decide({
    subjectId: ctx.subject.id,
    tenantId: ctx.tenantId,
    roles: ctx.roles,
    grantsVersion: ctx.grantsVersion,
    policyVersion: ctx.policyVersion,
    action: "document:read",
    resource: document,
    sessionAuthenticatedAt: ctx.session.authenticatedAt
  });

  if (decision !== "allow") throw new AccessDenied();

  // Only expose fields allowed to be returned.
  return { id: document.id, title: document.title };
}
```

The example above uses `"allow" | "deny"` to clarify the decision. If the PDP returns an `indeterminate` state or times out, the service must refuse execution and return a standardized operational error; `indeterminate` must never be interpreted as allow.

In HTTP APIs, authentication errors are typically mapped to **401**, insufficient permissions to **403**, and resources outside the visible scope to **404**. When hiding object existence is needed, policy may require returning **404** for certain denials; this must be consistent across endpoints. Dependency failures or inability to construct context are system/availability errors and should not all be conflated with "user lacks permission."

## 7. Freshness: permissions changing while a session remains active

A common flaw is issuing a token containing `role=admin` with a long expiration, then removing the user's role while the server still trusts the stale role until the token expires. The token may remain valid while permissions have already been revoked.

Consider the timeline:

| Time | Event | Desired outcome |
| --- | --- | --- |
| 09:00 | An logs in and receives an access token | Authentication succeeds |
| 09:10 | An is assigned the `editor` role in tenant B | New permission takes effect according to the update policy |
| 09:20 | Administrator revokes the `editor` role | Subsequent edit requests must be denied within the revocation latency target |
| 09:25 | An's old token has not expired yet | The API must not blindly read the stale `editor` claim and allow editing |

Techniques that can be combined:

- **Per-request current permission lookup:** load membership, grants, or policies for each operation requiring authorization. High freshness, but incurs latency and service dependency costs.
- **Time-bounded cache with complete keys:** the key must minimally include subject, tenant, permission scope, and relevant versions; set TTL according to the revocation latency requirement, and invalidate the cache on permission changes when a reliable mechanism exists.
- **Permission version/epoch:** store `grantsVersion` or `authzEpoch` on the server and compare it with the version used for the decision; on mismatch, reload permissions or deny.
- **Short-lived access tokens and valid refresh:** reduces the stale-claims window, but does not guarantee immediate revocation without additional checks.
- **Session/token revocation:** mark the session invalid or check `jti`/revocation lists if business requirements and architecture support it.

There is no single default cache duration right for every system. Data export, role changes, or administrative operations typically require tighter freshness than low-sensitivity reads. In the design, specify the **revocation latency target** and test to prove that target is met.

A cached `allow` decision is also meaningful only within its **defined key scope**. Never reuse a result for `document:read/doc-1` to allow `document:delete/doc-2`, or apply a result from tenant A to tenant B. If policy depends on object state, include the resource version/attributes in the decision scope or re-evaluate.

## 8. Step-up authentication and special contexts

A valid session may not qualify for every action. For example, policy may require recent strong authentication before changing policies or exporting sensitive data.

- **Step-up authentication:** check `auth_time`, authentication method, and assurance level verified by the identity system. When insufficient, require the appropriate step-up authentication flow; then update the context based on the new evidence.
- **Impersonation/delegation:** if a support agent acts on behalf of a user, distinguish the **actual actor** from the **impersonated subject**, recording delegation proof, scope, and expiration. Never log as if the account owner directly performed the action.
- **Service-to-service:** service accounts may not have an interactive session. The context must represent workload identity, audience, scopes, and delegated permissions, rather than fabricating a fake `userId` or treating a service account as an admin.
- **Locked/inactive accounts:** the context must check account status at the identity source. An unexpired session does not mean the account can still access resources.
- **Background jobs:** jobs must retain or re-verify permissions according to the policy defined for execution time, especially when there is a long gap between receiving the request and accessing data. Never borrow an expired user token and assume permissions still hold.

Each case requires an explicit model of subject, evidence, and authorization timing. A generic shared "session context" without distinguishing actor, tenant, and credential type easily leads to overly broad permissions.

## 9. Protecting sessions, tokens, and authorization context

Protecting the context starts with protecting the channel that creates it:

**For browser session cookies:** use HTTPS and appropriate `Secure`, `HttpOnly`, and `SameSite` attributes; consider cookie prefixes and restricting `Domain`/`Path`. Defend against **CSRF** for state-changing requests according to the cookie model and actual risk; `SameSite` reduces risk but is not a sole defense in all cases. Regenerate the session ID after login or privilege escalation to mitigate *session fixation*.

**For Bearer tokens:** store and transmit according to client security design; avoid putting tokens in URLs, logs, analytics, or error responses. Leaked access tokens typically allow anyone holding them to use them while valid, so limit lifetime, audience, permissions, and apply appropriate revocation mechanisms. Never use a refresh token as an access token to call business APIs.

**For server-side context:** do not trust `X-User-Id`, `X-Role`, or `X-Tenant-Id` headers as standalone evidence from the internet. A gateway may forward identity information to internal services if there is a trusted channel, mutual authentication, and rules stripping/overwriting client-spoofed headers; the resource-owning service must still enforce permissions within the proper scope.

**For auditing:** log the action, tenant, `allow/deny` result, policy version, and `requestId` when needed; protect logs by tenant and access permissions. Never write raw tokens, cookies, secrets, or full personal data into events. If session correlation is needed for investigations, use a controlled internal session identifier with a clear retention policy.

## 10. Common mistakes and how to detect them

| Mistake | Illustrative scenario | Remediation |
| --- | --- | --- |
| Using authentication instead of authorization | "The token is valid, so allow deletion" | Separate authentication from authorization by action/resource |
| Trusting roles in a token for too long | Role was removed, yet token still contains `admin` | Check current permissions or enforce freshness/revocation limits |
| Using merged roles across all tenants | `editor` in B is used to edit document A | Fetch roles strictly for the verified tenant |
| Trusting tenant from request body | Client sends `tenantId=B` and gains B's permissions | Verify membership on the server and scope resource queries |
| Checking roles only at the gateway | Internal routes or workers bypass authorization | Enforce PEP in the executing service and every critical access path |
| Loading the resource before detecting wrong tenant | Cross-tenant metadata appears in caches/logs | Scope tenant in the query or data access layer |
| Caching decisions without resource/action | Stale `allow` applied to a different object | Use complete cache keys; invalidate and re-evaluate at the right time |
| Ignoring session state | Validly signed token from a revoked session | Check session/denylist/version according to revocation requirements |
| Allowing access when policy service fails | PDP times out yet API returns data | Fail closed; log the error and return a system response |
| Resource mutates after check | Authorized on old version, updated on new version | Use transactions, optimistic locking, or re-check conditions |
| Sharing the same context across requests | Request for tenant B affects request for tenant A | Immutable context bound to each request/operation |
| Writing access tokens in audit logs | Secret ends up in centralized logs | Allowlist log fields and apply redaction |

## 11. Session authorization context testing matrix

Testing must not stop at HTTP status codes; it must also verify policy decisions and data/side effects:

| Test case | Expected outcome |
| --- | --- |
| Missing token or invalid signature | Principal cannot be constructed; request rejected |
| Expired token, wrong issuer/audience | No valid context created |
| Unexpired token but session revoked | Operation disallowed |
| `session.userId` differs from `token.sub` | Session rejected |
| User is `editor` in B, `viewer` in A | Only allowed to edit B's documents per policy |
| User selects tenant C without membership | Denied before accessing tenant C's data |
| Document belongs to tenant B but request scoped to A | B's data invisible, no metadata leaked |
| Role revoked while token is unexpired | Decision changes within stated revocation latency target |
| Policy engine timeout | No default allow; no side effects |
| ABAC blocks due to classification or state | `deny` decision despite broad role |
| Session lacks assurance level for sensitive action | Step-up authentication required per policy |
| Membership changes while cache is warm | Cache invalidated or expires within allowed window |
| Two concurrent requests select two tenants | No tenant or role bleed between contexts |
| Resource changes version between check and update | No update violating checked conditions |
| User A views logs of user/tenant B | Blocked by audit's own authorization |

Test data should include two tenants, multiple roles, resources with similar IDs, and an account with different permissions in each tenant. Beyond unit tests, test the full flow from authentication through query and commit to catch **BOLA/IDOR** vulnerabilities (unauthorized object access via direct identifiers).

## 12. Practical exercise

A sales system allows users to manage orders across multiple companies. Lan has the `manager` role in tenant X and `viewer` in tenant Y. Lan's access token has 30 minutes remaining; immediately after login, an administrator removes the `manager` role in X. Lan concurrently sends two requests:

1. `PATCH /tenants/X/orders/120` to change the order status.
2. `GET /tenants/Y/orders/840` to view order details.

Describe how the server extracts the principal from the token, verifies the session, determines the tenant for each request, loads current membership/roles, retrieves the resource within the correct tenant, and evaluates the appropriate action. What decision is made if the role in X has been revoked? Why is the stale `manager` role in the JWT insufficient to allow `PATCH`? If the membership service times out, how must the API respond?

**Answer check hints:** For request X, edit permissions must reflect the current role state according to the system's revocation target; the server must not rely on the stale `manager` claim as sole proof. For request Y, the server evaluates the `viewer` role with the `order:read` policy and Y's resource. The two requests have separate tenant contexts; a failure to load membership must never become a default permission.

**Key takeaway:** Sessions and tokens provide evidence to identify the sender, while the **authorization context** gathers the verified information required for a permission decision at operation time. Thoroughly evaluating **subject, action, resource, context** on the server, keeping tenant permissions isolated, controlling permission data freshness, and testing revocation scenarios form the foundation for preventing unauthorized access in multi-session and multi-tenant applications.
