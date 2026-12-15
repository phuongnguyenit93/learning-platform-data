# Enforce at the Gateway: Enforcing Authorization at the API Edge

A SaaS system has an API Gateway sitting in front of `report-service` and `billing-service`. Lan is a member of tenant A with permission to read reports in project P-10. When Lan calls:

```http
GET /api/tenants/A/projects/P-10/reports/R-17
Authorization: Bearer <access-token>
```

The Gateway verifies the token, identifies route `GET /reports/:id`, maps it to action `report.read`, checks tenant membership, and only then forwards the request to the backend service. However, if Lan replaces `R-17` with the ID of a restricted report belonging to P-20, the fact that the Gateway let the request through **does not prove Lan is permitted to read that resource**. Only the service that loads R-17 and its actual object-level permissions has enough facts to make the final decision.

Conversely, if the backend has sound policies but the gateway skips checks on `POST /admin/roles/grant`, attackers can flood invalid requests, exploit older backend branches missing checks, or reach poorly protected internal APIs. Therefore, **gateway enforcement** and **service enforcement** must complement each other.

**Enforcing at the gateway** means placing a **Policy Enforcement Point (PEP)** at the request ingress layer, verifying identity/connection and applying sufficiently trustworthy authorization decisions before forwarding traffic to the backend. The gateway can reject unauthenticated, wrong-tenant, wrong-action, or route-level condition-failing requests early. The gateway **must never assume an edge Permit is a Permit for every object and data field**.

This lesson belongs to the **Server-side enforcement** chapter in the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module: learn how to authorize by **subject–action–resource–context**, distinguish **authentication** from **authorization**, combine **RBAC, ABAC, object-level, and tenant isolation**, manage policies, audit, and test access-control vulnerabilities. The TypeScript, SQL, and YAML snippets here are **illustrative code**; production deployments require implementation with real frameworks, gateways, IAM, and policy engines.

## 1. What Can a Gateway Control and What Can It Not?

An **API Gateway** can be a reverse proxy, ingress controller, API management gateway, an edge component in a service mesh, or a middleware layer with a similar role. Deployment locations vary, yet the goal is the same: decide whether **a request is allowed to cross a boundary**.

| Control | What the Gateway Does Well | When the Backend Must Still Check |
| --- | --- | --- |
| **Authentication** | Verifies access tokens, sessions, or client identities | Services need to know how the principal is trusted |
| **Route/action** | Maps method + route into coarse permissions | Business actions still depend on resource/state |
| **Tenant context** | Checks whether user holds membership in selected tenant | Does the actual resource belong to that tenant/project? |
| **Route-level RBAC** | Blocks users lacking a role from calling admin endpoints | Is the role effective on that exact resource? |
| **Edge-available ABAC** | Time, client type, verified assurance/MFA | Document labels, owner, status, classification in DB |
| **Quota/rate limiting** | Throttles request frequency | Rate limiting is **not** an authorization decision |
| **Transport security** | TLS, mTLS, routing, restricting service ingress | Backend still must check actions/records and trust context |
| **Request validation** | Size limits, methods, content types, routes | Body field permissions, mass assignment, state machine |
| **Object-level** | Can check if Gateway has real, fresh, complete resource attributes | Usually the backend must read the resource, ACL, and real tenant |
| **Field-level** | Can block specialized, coarse endpoints | Mostly handled by the service selecting fields/DTOs and guarding sort/filter/export |
| **Workflow/SoD** | Can block broadly unauthorized actions | Maker-checker, approval revisions, limits, state in service |
| **Side effects** | Does not forward Denied requests | Services/workers check before commit and at each downstream step |

**Principle:** A Gateway Permit generally means "the request **is permitted to proceed for further checking and processing**," not "the backend **must execute** the action."

Think of it as:

```text
Final ALLOW =
  valid authentication
  AND gateway PEP permits passage
  AND service PEP permits exact subject–action–resource–context
  AND mandatory obligations are satisfied
  AND operation remains valid at commit time
```

Never use `gatewayPermit OR servicePermit` logic for sensitive actions. A service must never trust an `X-Authorized: true` header as grounds to skip all business checks.

## 2. Trust Boundary Diagram: Two Layers of PEP

```mermaid
flowchart TD
    C["Client / Browser / Mobile"] --> G["API Gateway: edge PEP"]
    G --> AUTH["AuthN: verify token, session, service identity"]
    AUTH --> ROUTE["Route registry: method + canonical path -> action"]
    ROUTE --> PDPG["Gateway PDP / external authz"]
    PDPG -->|DENY / INDETERMINATE| STOP["Reject, do not forward"]
    PDPG -->|PERMIT| IDCTX["Attach verified context; strip spoofed headers"]
    IDCTX -->|mTLS / internal channel| S["Report service: business PEP"]
    S --> DB["Load actual report, project, tenant, ACL"]
    DB --> PDPS["Resource-aware policy decision"]
    PDPS -->|DENY / error| NO["No data returned / no commit"]
    PDPS -->|PERMIT| ACT["Authorized projection or transaction"]
    ACT --> AUD["Audit / obligation outbox"]
    AUD --> RESP["Safe response"]
```

Components:

- **Authentication component** verifies identity/credentials. Successful authentication does not automatically grant resource permissions.
- **Gateway PEP** blocks requests lacking Permit at the edge boundary.
- **Gateway PDP** evaluates decisions from trusted action/route/membership/context. It can be internal middleware or an external authorization service.
- **Service PEP** checks permissions at the point where the real object is known and before reading/returning/writing.
- **Resource-aware PDP** handles RBAC, ABAC, ReBAC, object/field-level permissions, state, and actual tenant.
- **Audit** records who requested what, the Gateway outcome, and the service outcome without conflating "gateway allowed" with "business operation succeeded."

Both PDPs can call **the same policy engine**, while their inputs and certainty about the resource differ. The Gateway may only issue a Permit for the scope it can prove.

### Why Do Many Systems Still Enforce Authz Directly in the Backend?

The Gateway is a critical choke point, yet the backend can also be called by background jobs, event consumers, service-to-service calls, job schedulers, GraphQL resolvers, or admin tools. Any path **capable of performing a business action** needs an appropriate PEP. When a path bypasses the Gateway, never treat it as "internal so trust everything."

**The Gateway protects one entry point; the service protects resource invariants.**

## 3. Authentication at the Gateway: A Valid Token Is Still Not Enough Permission

For example:

```http
Authorization: Bearer eyJ...
```

The Gateway must not simply Base64-decode a JWT payload and trust `sub` and `roles`. For JWTs, use **trusted verification libraries and configurations**, never roll your own cryptography.

Required checks depend on the system contract:

1. Valid **signature**; allowlisted algorithms and keys matching issuer/kid.
2. **Issuer (`iss`)** belongs to accepted issuers for that specific API.
3. **Audience (`aud`)** targets this Gateway/API; reject tokens meant for another service.
4. **Validity times `exp`, `nbf`**, plus `iat` or freshness when policy requires.
5. **Token type/purpose**: access token, never use an ID token or refresh token as an access token.
6. **Principal (`sub`)**, identity namespace, and tenant claims interpreted accurately.
7. **Scopes, roles, assurance, client identity** derived from verified sources; do not automatically assume the token holds all current permissions.
8. **Revocation, disabled accounts, role changes** per the system's enforcement SLA.

For **opaque access tokens**, use introspection at the authorization server or equivalent verification. Whether JWT or opaque, the Gateway still must determine **whether the token may be used for this request**.

### Example of Three Different Conclusions

| Scenario | Authentication | Authorization |
| --- | --- | --- |
| No valid token | Fails | Do not evaluate Permit; return auth error |
| Lan's token is valid, Lan does not belong to tenant B | Succeeds | DENY tenant B |
| Lan's token is valid, belongs to A with viewer role | Succeeds | Gateway may pass read route; backend still checks specific R-17 |

**A valid token does not prove current permissions**. The user may have been removed from the tenant or had a role revoked since issuance. For sensitive actions, check membership/entitlement freshness, epochs, introspection, or re-verify per revocation policy.

### Do Not Mix End-User Tokens and Service Tokens

A client-credentials token for `report-worker` represents a **service actor**, not Lan automatically. If a service acts on a user's behalf, there must be a verified **delegation/on-behalf-of** mechanism preserving both the service actor and the end-user subject. Never let a service token with broad roles swap in `X-User-Id: lan` and act as Lan.

## 4. Route Mapping: Method and Path Must Bind Explicitly to an Action

Gateways commonly use a registry binding **HTTP method + route template** to an action:

| Method + Route | Illustrative Action | Gateway-Level Check | Mandatory Backend Check |
| --- | --- | --- | --- |
| `GET /tenants/:t/reports/:r` | `report.read` | AuthN, active tenant, read scope | Report/owner/field/classification |
| `POST /tenants/:t/reports` | `report.create` | AuthN, membership, create scope | Target project, quotas, field allowlist |
| `POST /tenants/:t/reports/:r/export` | `report.export` | AuthN, export scope, MFA if needed | Specific report, purpose, fields, job/download |
| `PATCH /tenants/:t/reports/:r` | `report.update` | AuthN, update scope | Ownership, state, field-level, version |
| `DELETE /tenants/:t/reports/:r` | `report.delete` | AuthN, delete scope | Delete policy, retention, nested impact |
| `POST /tenants/:t/admin/roles/grant` | `role.grant` | Admin scope and MFA | Target, grant scope, SoD/maker-checker |
| `GET /health/live` | `health.live` | Explicitly designated public exception | Minimal status only, no internal leaks |
| Unregistered route | No action | **Default DENY** | Do not forward |

Actions must be determined by **system-registered routes**, never accepted from `?action=report.read` or JSON bodies.

### Common Bypasses from Alternate Routes

A system might protect:

```http
POST /tenants/A/reports/R-17/export
```

while missing:

```http
GET /tenants/A/reports/R-17/download
POST /internal/reports/R-17/export
POST /graphql
GET /legacy/reports/export?id=R-17
```

If other routes perform the **same export operation**, they must enforce equivalent permission checks. A new alias or API version must never silently become a public route.

### Path and Method Normalization Must Be Consistent

Proxy/framework components may interpret paths differently:

```text
/tenants/A/reports/R-17
/tenants/A//reports/R-17
/tenants/A/reports/%52-17
/tenants/A/reports/../admin/roles
/tenants/A/reports/R-17%2Fdownload
```

Never apply a regex policy on the **raw URL** and let the backend decode/normalize it into a **different** route. Enforce consistent canonicalization; reject invalid encodings, decoded separators, path traversals, and unsupported method overrides; guarantee the Gateway and backend agree on the exact route and action.

`HEAD`, `OPTIONS`, CORS preflight, method overrides, case sensitivity, query/path parsing, and trailing slashes need explicit contracts. **CORS is not authorization**: browser CORS policies do not protect APIs from non-browser HTTP clients. `OPTIONS` exceptions should serve only appropriate preflight requests, never grant access to real actions.

## 5. Tenant Context at the Gateway: A Selector Is Not Proof

The URL `/tenants/A/...` states that the client **wants to work with A**, not that the user belongs to A.

A workflow:

```text
Verified JWT/session: principal = user-lan
URL: selectedTenantId = "A" (untrusted selector)
Membership service: is user-lan active in A?
  NO -> DENY, do not create trusted tenant context
  YES -> trustedContext.tenantId = A
          + role/scope in A, not yet covering all resources
```

If Lan belongs to both A and B, the Gateway can verify the selected tenant per request. Do not use "the first tenant in the token" as a universal rule, and never merge the user's highest roles across multiple tenants.

| Information | Trusted Source | Never Use as Sole Grounds |
| --- | --- | --- |
| Actor ID | Verified session/token | Client-sent `X-User-Id` |
| Permitted tenant | Active membership/entitlement | `tenantId` in URL, body, or header |
| Route/action | Server registry after route canonicalization | Client-declared `action` |
| MFA state | Session assurance or IAM verification | `X-MFA-Verified=true` |
| Project role | Membership store scoped to exact tenant/project | Unscoped global role |
| Resource owner | Database/relationship service | `ownerId` in body |
| Classification | Verified resource store/metadata | Caller-sent `classification=public` |

When the Gateway issues context containing `tenantId=A`, the service **must verify that the actual resource belongs to tenant A**. If a report belongs to B while the URL claims A, the service must never use the verified A header to "re-assign" report B's tenant.

## 6. Policies Enforceable at the Edge vs. Policies Needing Deep Data

A well-designed Gateway policy **explicitly states the limits of the data it holds**:

```text
gatewayPermit(subject, route, selectedTenant):
  verified principal
  AND active membership in selectedTenant
  AND route is registered
  AND action is in permitted coarse-grained scope
  AND context requirements at gateway satisfied

servicePermit(subject, action, actualResource):
  actualResource.tenantId == trustedTenant
  AND subject has action on that exact resource
  AND object/field/classification/workflow conditions hold
  AND required obligations are satisfied
```

For example, Lan has the `report_viewer` role in tenant A:

- The Gateway may Permit `GET /tenants/A/reports/R-17` to proceed.
- The service loads R-17 in A/P-10 and verifies Lan can read it: Permit.
- If R-18 belongs to A/P-20 and Lan only has P-10 access, the service must Deny.
- If R-99 belongs to B, the service must Deny even if the URL says A.
- If R-17 has a restricted `salary` field, the service must omit/deny that field per policy.

**Never treat "the `report.read` route passed the Gateway" as a bearer permission valid for every report ID.**

### Can a Gateway Perform Object-Level Authorization?

**Yes**, when the Gateway has **trusted, authoritative resource attributes**, identity, object-level permissions, validity timestamps, and the ability to evaluate the exact action. However, this introduces latency, data dependencies, cache staleness, and **TOCTOU** against the service's commit step.

In most applications, **coarse-grained blocking at the Gateway + fine-grained blocking at the service** is recommended. If the Gateway calls a central PDP returning an object-level Permit, the backend still needs to protect data invariants and commit consistency, or use carefully designed and verified scoped/versioned evidence. Never skip the service PEP by default.

## 7. External Authorization: Gateway PEP Calling PDP

Many gateways support calling an **external authorization service**. General model:

```mermaid
sequenceDiagram
    actor U as Client
    participant G as API Gateway / PEP
    participant I as IAM / Session
    participant P as PDP
    participant S as Backend service / PEP
    U->>G: Request + token
    G->>G: Canonical route + validate transport
    G->>I: Verify token + resolve tenant/membership
    I-->>G: Principal + verified scope
    G->>P: Subject, action, tenant, coarse context
    alt DENY / timeout / error
        P-->>G: Deny / unavailable
        G-->>U: Do not forward
    else PERMIT
        P-->>G: Permit + obligations
        G->>G: Enforce obligations; create signed context
        G->>S: Request over authenticated channel
        S->>S: Load actual resource + service PDP
        S-->>U: Valid response or Deny
    end
```

Examples of technologies usable as a Gateway or external PDP/PEP include Envoy with an external authorization filter, an API management gateway with an authorization plugin, or a policy service like OPA. **A technology name does not guarantee safe configuration**: verify filter ordering, error handling, timeouts, route matching, and context propagation in the actual deployment.

### Decision Contract Must Be Explicit

```json
{
  "decision": "PERMIT",
  "policyVersion": "gateway-routes-v5",
  "reasonCode": "TENANT_ACTION_MATCHED",
  "obligations": {
    "requireRecentMfa": false,
    "auditRequest": true
  }
}
```

Designs typically distinguish:

- **PERMIT**: all conditions known to the gateway and gateway-handled obligations are satisfied.
- **DENY**: sufficient facts exist and policy rejects.
- **INDETERMINATE**: unable to decide due to error, missing info, or timeout.
- **NOT_APPLICABLE**: no policy matches; for protected routes, **must not default to passing**.
- **STEP_UP_REQUIRED**: may trigger an appropriate MFA challenge; must not forward sensitive actions until evidence is verified and re-evaluated.

Only a **valid PERMIT** with processed obligations may be forwarded upstream. When the PDP errors or returns unexpected values, **fail closed**. Never configure `on_error_allow=true` for protected actions merely for uptime.

## 8. TypeScript: Framework-Agnostic Gateway Policy Model

Multi-tenant reporting application example:

- `GET /tenants/:t/reports/:r` requires `report.read`.
- `POST /tenants/:t/reports/:r/export` requires `report.export` and fresh MFA.
- `POST /tenants/:t/admin/roles/grant` requires `role.grant`, tenant-scoped admin role, and fresh MFA.
- User must be an active member in the **selected tenant**.
- The Gateway does not issue object-level Permits; the backend continues checking report/project/owner/classification.
- When token, route/action, or permission data is missing, the Gateway does not forward.

### 8.1. Trusted Data Types and Route Registry

```ts
type GatewayAction =
  | "report.read" | "report.export" | "role.grant";

type VerifiedPrincipal = {
  id: string;
  tokenIssuer: string;
  tokenAudience: string;
  sessionId: string;
};

type VerifiedTenantMembership = {
  userId: string;
  tenantId: string;
  active: boolean;
  roles: readonly ("viewer" | "report_exporter" | "tenant_security_admin")[];
};

type MatchedRoute = {
  action: GatewayAction;
  tenantSelector: string; // Selector from URL, not yet verified.
  resourceSelector: string | null; // Report ID, if present.
  upstream: "report-service" | "admin-service";
};

type GatewayDecision =
  | { effect: "PERMIT"; reason: "COARSE_POLICY_MATCHED" }
  | { effect: "DENY"; reason: string }
  | { effect: "STEP_UP_REQUIRED"; reason: string }
  | { effect: "INDETERMINATE"; reason: string };

const ACTION_ROLES: Record<GatewayAction, ReadonlySet<string>> = {
  "report.read": new Set(["viewer", "report_exporter", "tenant_security_admin"]),
  "report.export": new Set(["report_exporter", "tenant_security_admin"]),
  "role.grant": new Set(["tenant_security_admin"]),
};

const SENSITIVE_ACTIONS: ReadonlySet<GatewayAction> = new Set([
  "report.export", "role.grant",
]);

const MAX_MFA_AGE_MS = 5 * 60 * 1000;

const deny = (reason: string): GatewayDecision => ({
  effect: "DENY", reason,
});
```

In this example, `ACTION_ROLES` is only a **coarse-grained Gateway policy**. Even if a tenant admin is allowed to call `role.grant`, the backend must still check **target user/role, approvals, Separation of Duties, and privilege ceilings**. Never implicitly grant `tenant_security_admin` permission to view every secret field just because their Gateway role is high.

### 8.2. PDP: Gateway Decision

```ts
function authorizeAtGateway(input: {
  principal: VerifiedPrincipal | null;
  membership: VerifiedTenantMembership | null;
  route: MatchedRoute | null;
  nowMs: number;
  sessionMfaVerifiedAtMs: number | null;
}): GatewayDecision {
  const {
    principal, membership, route, nowMs, sessionMfaVerifiedAtMs,
  } = input;

  if (!principal) return deny("UNAUTHENTICATED");
  if (!route) return deny("UNREGISTERED_ROUTE");
  if (!membership || !membership.active ||
      membership.userId !== principal.id ||
      membership.tenantId !== route.tenantSelector) {
    return deny("TENANT_MEMBERSHIP_INVALID");
  }
  const allowedRoles = ACTION_ROLES[route.action];
  if (!allowedRoles ||
      !membership.roles.some((role) => allowedRoles.has(role))) {
    return deny("ROUTE_ACTION_NOT_GRANTED");
  }
  if (!Number.isSafeInteger(nowMs) || nowMs <= 0) {
    return { effect: "INDETERMINATE", reason: "TRUSTED_TIME_UNAVAILABLE" };
  }

  if (SENSITIVE_ACTIONS.has(route.action)) {
    const mfaAt = sessionMfaVerifiedAtMs;
    if (mfaAt === null || !Number.isSafeInteger(mfaAt) ||
        mfaAt > nowMs || nowMs - mfaAt > MAX_MFA_AGE_MS) {
      return { effect: "STEP_UP_REQUIRED", reason: "RECENT_MFA_REQUIRED" };
    }
  }
  return { effect: "PERMIT", reason: "COARSE_POLICY_MATCHED" };
}
```

**Evaluation order matters:** `STEP_UP_REQUIRED` should only be returned once the actor already has **baseline permissions and a matching tenant**. Do not issue MFA challenges for unauthorized requests, which creates a resource oracle or wastes resources.

`sessionMfaVerifiedAtMs` must come from a **trusted session assurance service**, bound to the exact principal/session, method, and freshness required by policy. Never accept `X-MFA-Verified: true` from the client.

### 8.3. PEP: Gateway Request Flow

```ts
// Pseudocode: interfaces and helpers provided by the Gateway platform.
async function gatewayHandle(request: GatewayRequest) {
  // Accept only URLs/methods interpreted identically by Gateway and backend.
  const normalized = canonicalizeOrRejectRequestTarget({
    method: request.method,
    rawPath: request.rawPath,
    query: request.query,
  });
  if (!normalized) return badRequest();

  // Public health exception must match exact method + canonical path,
  // separated from the action registry for resource APIs.
  if (isExactPublicHealthEndpoint(normalized.method, normalized.path)) {
    return respondMinimalHealthStatus();
  }

  // Never forward an API route lacking a registered action.
  const route = matchRegisteredRoute(
    normalized.method, normalized.path,
  );
  if (!route) return notFound();

  try {
    // verifyAccessTokenStrict must check signature/issuer/audience/
    // token-type/expiry and system session constraints.
    const principal = await verifyAccessTokenStrict(request);
    if (!principal) return unauthorized();

    // Tenant from route is only a selector, not trusted context yet.
    const membership = await membershipStore.findActive({
      userId: principal.id,
      tenantId: route.tenantSelector,
    });

    const mfaAt = await assuranceStore.lastVerifiedMfaAt({
      principalId: principal.id,
      sessionId: principal.sessionId,
    });

    const decision = authorizeAtGateway({
      principal,
      membership,
      route,
      nowMs: Date.now(),
      sessionMfaVerifiedAtMs: mfaAt,
    });

    if (decision.effect === "DENY") return forbidden();
    if (decision.effect === "INDETERMINATE") {
      return serviceUnavailable();
    }
    if (decision.effect === "STEP_UP_REQUIRED") {
      // Only issue a challenge bound to principal/session/action.
      return createStepUpChallenge({
        principalId: principal.id,
        sessionId: principal.sessionId,
        action: route.action,
        tenantId: membership!.tenantId,
      });
    }
    if (decision.effect !== "PERMIT") return forbidden();

    // Strip spoofed headers before forwarding upstream.
    const sanitized = stripUntrustedIdentityHeaders(request);
    const gatewayContext = await issueShortLivedGatewayContext({
      audience: route.upstream,
      principalId: principal.id,
      tenantId: membership!.tenantId,
      action: route.action,
      routeResourceSelector: route.resourceSelector,
      policyVersion: "gateway-routes-v5",
      requestId: request.id,
    });

    // If edge auditing is a mandatory obligation, audit failure => fail closed.
    await recordRequiredGatewayDecision({
      actorId: principal.id,
      tenantId: membership!.tenantId,
      action: route.action,
      decision: "PERMIT_TO_FORWARD",
      requestId: request.id,
    });

    return await forwardOverAuthenticatedChannel({
      upstream: route.upstream,
      request: sanitized,
      signedContext: gatewayContext,
      canonicalPath: normalized.path,
    });
  } catch (error) {
    await recordOperationalErrorSafely(error);
    return serviceUnavailable(); // Do not forward due to verification error.
  }
}
```

**This is pseudocode, not copy-paste production middleware.** `matchRegisteredRoute` must return the exact action/tenant selector from the registry; public health endpoints must be defined **separately and strictly**. `issueShortLivedGatewayContext` must produce tamper-resistant evidence (such as a signature or context mechanism over a trusted channel) bound to **audience, tenant, actor, action, lifetime, and appropriate request binding**.

For `mfaAt`, code can optimize by calling `assuranceStore` only for sensitive actions, provided the check is never skipped when policy requires it. Without membership, never issue a Permit based on `roles` in an old token.

**Important:** `membership!` in the example is a TypeScript non-null assertion after policy has already verified membership; never treat this assertion as a standalone runtime security check. Production code should use type guards or verified result types to avoid unsafe casts across trust boundaries.

## 9. Preventing Spoofed Identity Headers and Protecting the Path to Services

An attacker might try:

```http
GET /tenants/A/reports/R-17
X-Authenticated-User: admin
X-Authenticated-Tenant: B
X-User-Roles: tenant_security_admin
X-Gateway-Authorized: true
```

If the backend trusts those headers, JWT verification at the Gateway becomes pointless. You must:

1. Have the Gateway **strip all identity/role/context headers that a client could send**.
2. Have the Gateway reconstruct identity context solely from verified tokens/sessions/memberships.
3. Have the backend **accept context only from a trusted Gateway**, via mTLS/upstream peer identity, signed envelopes with audience/expiry, or equivalent.
4. Have the backend reject context that is missing, badly signed, wrong audience, expired, replayed against policy, or inconsistent.
5. Prevent clients from reaching services directly over the Internet/VPC or unprotected debug ports.
6. Never trust client-supplied `X-Forwarded-For`, `Forwarded`, or `X-Real-IP` when policy depends on IP; maintain a strict trusted proxy chain.

**Block direct-to-service access** using network policy, private ingress, firewalls, mTLS, and service authorization. Even so, services still need their own PEP because legitimate internal callers can also invoke out-of-scope actions.

### What Does the Context Prove?

A Gateway-issued context should only assert:

```json
{
  "principalId": "user-lan",
  "tenantId": "tenant-A",
  "action": "report.read",
  "routeResourceSelector": "R-17",
  "audience": "report-service",
  "issuedAt": 1795850000,
  "expiresAt": 1795850030,
  "policyVersion": "gateway-routes-v5",
  "requestId": "req-901"
}
```

The timestamps in JSON only illustrate format. The context must be **signed or protected over an authenticated channel** and replay-protected per contract. It **does not prove R-17 actually belongs to tenant A**, because `routeResourceSelector` came from the URL. The backend must load the real resource and check.

**Do not forward original bearer tokens to every service by default.** If downstream services need tokens for their own audiences, use token exchange or verified delegation; minimize exposure and privileges rather than reusing overly broad tokens.

## 10. Service PEP: Gateway Permitted, Yet Object-Level May Still Deny

The backend should read the exact resource scoped to the tenant:

```sql
SELECT r.id, r.tenant_id, r.project_id,
       r.owner_user_id, r.classification, r.state
FROM reports AS r
WHERE r.id = :reportId
  AND r.tenant_id = :trustedGatewayTenantId
  AND r.deleted_at IS NULL;
```

If a report belongs to tenant B, querying with tenant A returns zero rows. Yet **finding a matching row is still not enough**: the caller may lack permission on the report's project or classification.

### TypeScript: Service Receives Context and Checks Real Permissions

```ts
async function readReportServiceHandler(request: InternalRequest) {
  // Verify gateway context with audience/service identity/mTLS.
  const ctx = await verifyIncomingGatewayContext(request, {
    expectedAudience: "report-service",
    expectedAction: "report.read",
  });
  if (!ctx) return unauthorized();

  try {
    const report = await db.reports.findScoped({
      tenantId: ctx.tenantId,
      id: request.params.reportId,
    });
    if (!report) return notFound();

    // URL ID and signed context must match, not just tenant.
    if (ctx.routeResourceSelector !== report.id) return forbidden();

    const projectGrant = await accessStore.loadVerifiedProjectAccess({
      tenantId: report.tenantId,
      projectId: report.projectId,
      subjectId: ctx.principalId,
    });

    const decision = await servicePdp.decide({
      subjectId: ctx.principalId,
      action: "report.read",
      resource: report,
      projectGrant,
      tenantId: ctx.tenantId,
    });
    if (decision.effect !== "PERMIT") return forbidden();

    // Project/owner/field-level/classification have been decided.
    const safeDto = await projectAuthorizedReportFields({
      report,
      subjectId: ctx.principalId,
      decision,
    });
    await writeRequiredReadAudit({
      actorId: ctx.principalId,
      tenantId: report.tenantId,
      reportId: report.id,
      action: "report.read",
    });
    return ok(safeDto);
  } catch (error) {
    await recordOperationalErrorSafely(error);
    return serviceUnavailable();
  }
}
```

The backend must reject requests **not arriving through the authenticated path**, even if they carry an `X-Gateway-Authorized` header. At the service, `ctx.tenantId` is the tenant the Gateway verified for the actor; it does not mean every requested resource ID belongs to that tenant.

In practice, update/approve/export commands also require **transactions**, versions, maker-checker history, ACLs, obligations, and commit-time permission checks. The read code above does not cover all other actions.

## 11. Gateway Policy Configuration: Default Deny Is Mandatory

An **illustrative** registry example—not the exact syntax of Envoy, OPA, Kong, NGINX, or a specific framework:

```yaml
defaultDecision: DENY
authentication:
  tokenType: access_token
  issuer: configured-issuer
  audience: report-api
  rejectMissingOrInvalidToken: true
routes:
  - method: GET
    pattern: /tenants/{tenantId}/reports/{reportId}
    action: report.read
    requireActiveTenantMembership: true
    upstream: report-service
    downstreamResourceCheck: required

  - method: POST
    pattern: /tenants/{tenantId}/reports/{reportId}/export
    action: report.export
    requireActiveTenantMembership: true
    requireRecentMfa: true
    upstream: report-service
    downstreamResourceCheck: required

  - method: POST
    pattern: /tenants/{tenantId}/admin/roles/grant
    action: role.grant
    requireActiveTenantMembership: true
    requireRecentMfa: true
    upstream: admin-service
    downstreamBusinessPolicy: required

errors:
  pdpTimeout: DENY
  policyUnavailable: DENY
  unknownRoute: DENY
```

Policy files must be **version-controlled**, reviewed before merge, tested with real methods/paths, and rolled out safely. A trailing wildcard `/api/** -> ALLOW` rule can defeat the entire deny-by-default design.

### Policy Ordering and Conflicts

A route might match multiple patterns:

```text
GET /tenants/A/reports/R-17
GET /tenants/A/reports/export
```

If `export` matches as `reportId=export`, Gateway and backend can resolve different actions. Define route specificity/priority, avoid ambiguous patterns, test path variants, and never rely on accidental ordering.

When multiple policies apply, define combining rules explicitly: does **explicit deny** win, which rules are exceptions, and which require all conditions? If a policy returns `NOT_APPLICABLE`, never fall back to a default role with Permit.

## 12. Fail Closed, Timeouts, and Availability

Some systems require the Gateway to stay up continuously, yet **availability never justifies dropping authorization during an outage**.

| Failure | Safe Behavior |
| --- | --- |
| Access token verifier error | Do not authenticate, do not forward |
| Membership store timeout | Cannot verify tenant, do not forward |
| PDP returns `INDETERMINATE` | No Permit |
| Policy config missing action/route | Default deny |
| External authz service unresponsive | Bounded timeout, fail closed |
| MFA service unavailable | Do not treat MFA as fresh |
| Signed context service fails | Do not forge headers, do not forward |
| Upstream service returns 403/404 | Never override to 200 |
| Mandatory audit cannot be written | Deny execution per contract |
| Decision cache corrupted | Never fall back to allow-all |
| Gateway just rolled out new policy | Have safe versioning/rollback mechanism |

**Do not do this**:

```ts
// Dangerous: policy error turns into Permit.
try {
  return await pdp.decide(input);
} catch {
  return { effect: "PERMIT" };
}
```

Instead, use circuit breakers, bounded retries, health checks, PDP scaling, bounded caching, and local read-only policy bundles **only if approved for semantics, freshness, and risk**. Never use unbounded Permit caching to survive downtime.

### Public Exceptions Must Be Extremely Narrow

Health probes, public API docs, or callbacks with their own verification mechanisms may omit user bearer tokens. These routes still require an **explicit protection contract**, such as webhook signature and anti-replay checks.

Never infer that because `/health/live` is public, all `/internal/**`, `/metrics`, or `/admin/health` routes can be public too.

## 13. Policy Caching: Grant and Tenant Membership Freshness

Gateways often cache membership or policy results to cut latency. Yet once a user's role is revoked, a stale cache can keep letting them through `role.grant`.

Cache keys and values may depend on:

```text
principal + tenant + action + route
+ session/assurance + policyVersion
+ membershipVersion/authorizationEpoch
+ context attributes affecting the decision
```

Necessary mechanisms depending on risk:

- **Bounded TTL** matching revocation-latency commitments.
- **Invalidation** when membership/role/tenant state changes.
- **Version/epoch** for policies and entitlements.
- **Revalidation** on sensitive actions such as role grants, approvals, exports.
- **Tenant- and actor-isolated caches** to prevent cross-tenant response/data leakage.
- **Never cache ERROR as PERMIT** or reuse another principal's result.
- **Reconcile** gateway caches, service caches, and graph/authorization services across tiers.

An unexpired JWT does not mean current membership is still valid. For high-risk scenarios, design live re-checks instead of waiting for token expiry.

### Response Cache Differs from Authorization Decision Cache

A Gateway may cache the response of `GET /reports/R-17`. If that response includes restricted fields for Mai, never serve the same payload to Lan solely because the URL matches.

Response caches must partition by principal/tenant/field projection or serve only truly public content; forbid shared caching for sensitive data. **A Cache Hit must never skip authorization checks** if the response depends on caller permissions.

## 14. REST, GraphQL, gRPC, WebSockets, and Streams

A Gateway cannot protect only simple REST GET/POST calls and assume the entire system is authorized.

### GraphQL

```graphql
mutation {
  exportReport(reportId: "R-17") {
    jobId
  }
}
```

The Gateway sees `POST /graphql`, whereas **the real action lies inside the operation/fields**, with potentially multiple operations per request. If the Gateway treats every `POST /graphql` as `graphql.call` for all users, it cannot govern `exportReport` or `grantRole`.

Options:

- The Gateway uses a schema/operation-aware GraphQL parser and passes the real action to the PDP.
- Or the Gateway checks authentication and coarse route access, while GraphQL resolvers/services **strictly** enforce field/mutation and object authorization.
- Control aliases, batching, persisted queries, introspection/schema exposure, and caches properly.
- Never equate introspection access with permission to read business data.

### gRPC / RPC

Authorization must bind to the exact **service/method**:

```text
/report.ReportService/ReadReport   -> report.read
/report.ReportService/ExportReport -> report.export
/admin.RoleService/GrantRole      -> role.grant
```

Do not treat all methods of the same service as a single action. In gRPC metadata, never trust client-supplied identity unless verified.

### WebSockets and SSE

The Gateway may authenticate at the **handshake**, yet connections persist while subscriptions, channels, and data evolve over time.

- Check **subscribe** permission for the exact tenant/resource.
- Check the action of every sensitive message or command.
- Define **reauthorization** mechanics when sessions/roles are revoked.
- Never allow users to change `channelId` inside a message to receive another tenant's stream.
- When pushing data, services must still apply field/object-level policies.
- For SSE or long-lived streams, specify re-check intervals and stream-termination rules.

### Uploads, Downloads, Files, and Signed URLs

A Gateway Permit on `GET /downloads/:id` does not prove the file belongs to the caller's tenant or may be downloaded. The file service must load real metadata, check classification/resource/scope, and issue a signed URL only after Permit. Issued links need their own TTL/revocation; the Gateway cannot recall copies a user already downloaded.

## 15. Batches, Asynchronous Jobs, and Side Effects

A request:

```http
POST /tenants/A/reports/export-batch

{ "reportIds": ["R-17", "R-18", "R-99"] }
```

The Gateway checking `report.export` and tenant A membership is only the first step. The backend/worker must evaluate **every report ID**, check tenant/project/owner/fields/purpose, and enforce the contract on whether the entire batch fails or only authorized items export.

**Never treat a Gateway Permit on a bulk request as a Permit for every element.**

### Worker Running After Permissions Were Revoked

```text
10:00 Gateway Permits report.export, creates job.
10:03 User's export permission is revoked.
10:05 Worker starts exporting the file.
```

Under an execution-time authorization policy, the worker must **Deny or stop the job**; if the product permits an independent task grant after enqueueing, that grant needs explicit scope/expiry/action and auditing.

Queue payloads holding `tenantId`, `userId`, or `gatewayPermit=true` **are not proof of permission**. Workers must verify job provenance, actor/delegation, and authorization per contract before reading/returning data.

### Writes Must Check at Commit

The Gateway may Permit `role.grant` at 10:00, yet the admin's role is revoked before the backend commits. The backend must re-evaluate permissions consistently within the transaction or use appropriate versioning/locking/authorization epochs.

**Gateway checks do not replace TOCTOU protection** for update/delete/approve/move/transfer-owner operations.

## 16. Observability and Auditing Decisions Across Both Tiers

A Gateway audit event may look like:

```json
{
  "eventType": "GATEWAY_AUTHZ_DECIDED",
  "actorId": "user-lan",
  "selectedTenantId": "tenant-A",
  "action": "report.export",
  "routeTemplate": "POST /tenants/:t/reports/:r/export",
  "routeResourceSelector": "R-17",
  "decision": "PERMIT_TO_FORWARD",
  "reasonCode": "ROUTE_ACTION_MATCHED",
  "policyVersion": "gateway-routes-v5",
  "requestId": "req-901"
}
```

**Do not log `selectedTenantId` as `verifiedTenantId` before membership is verified.** Also, `PERMIT_TO_FORWARD` is an edge outcome, not proof that the export completed.

At the service:

```json
{
  "eventType": "RESOURCE_AUTHZ_DECIDED",
  "actorId": "user-lan",
  "verifiedTenantId": "tenant-A",
  "resourceType": "report",
  "resourceId": "R-17",
  "action": "report.export",
  "decision": "DENY",
  "reasonCode": "PROJECT_SCOPE_DENIED",
  "policyVersion": "reports-policy-v12",
  "requestId": "req-901"
}
```

Sharing `requestId` across both events clarifies why the Gateway forwarded while the backend denied. For write actions, emit separate events for **BUSINESS_ACTION_COMMITTED** or **ROLLED_BACK**.

Audit logs should capture minimal metadata:

- Actor/service actor, tenant selector, and verified tenant per authoritative source.
- Action, route template, resource ID when allowed and verified.
- Secret-free decision and reason code; policy version; correlation/request ID.
- PDP latency, timeouts, cache hit/miss when needed for investigation.
- Whether business outcome committed or rolled back, and mandatory obligations.

Never log raw bearer tokens, cookies, MFA codes, signed contexts, restricted documents, or full bodies containing PII. Audit/trace stores also need tenant/function access policies, retention, and integrity protection.

### Metrics and Detection

Key signals to monitor:

- Requests Denied due to unregistered routes.
- PDP timeout/Indeterminate rate and fail-closed responses.
- Attempts to call services directly outside authenticated channels.
- Frequent appearance of spoofed identity headers.
- Unusual spikes in Gateway Permit followed by backend Deny (could indicate scope bugs, policy bugs, or ID probing).
- Requests with suspicious URL/path encodings, method overrides, or route ambiguity.
- Cache Permits surviving revocation; incompatible Gateway/backend policy versions.
- Role-grant/export/approve executions lacking corresponding outcome audits.

Metrics are detection and operational tools; **they never replace request-time authorization checks**.

## 17. Common Configuration and Implementation Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Gateway only checks that a token exists | Forged, wrong-audience, or expired tokens accepted | Full access token verification |
| Old JWT roles trusted indefinitely | Revoked user keeps invoking sensitive actions | Membership freshness/epoch/introspection |
| Using client-sent `tenantId` as trusted context | Cross-tenant access | Verify membership before binding tenant |
| Unpolicied route gets forwarded | Authorization bypass | Default deny, route registry |
| Regex path differs from backend normalization | Bypass via URL variants | Canonical routes and unified contract |
| `POST /graphql` broadly allowed | Sensitive mutations go unchecked | Resolver/operation-level enforcement |
| Gateway Permit => backend skips checks | BOLA/IDOR, field leaks, wrong state | Service PEP for real resources |
| Client sends `X-User-Id: admin` | Identity spoofing | Strip headers, signed context/mTLS |
| Public service ingress reachable directly | Gateway bypass | Network isolation and service authz |
| Gateway PDP error => allow | Fail-open | Bounded timeout and fail closed |
| Public wildcard route | Accidentally exposes APIs | Narrow explicit public exceptions, testing |
| `report.read` scope reused for export | Action escalation | Exact route/action mapping |
| Gateway trusts global roles only | Role in A applied to B | Tenant/project-scoped membership |
| `X-MFA-Verified` from client | Step-up bypass | Verified session assurance |
| Rate limiting in place of authorization | Throttled yet still unauthorized | Independent PDP/PEP |
| Decision cache ignores tenant/user | Tenant A permissions reused for B | Proper cache keys & invalidation |
| Shared Gateway response cache | Leaks high-privilege payload | Private/no-store or per-actor projection |
| Worker trusts `gatewayPermit=true` | Expired permissions still used at runtime | Execution-time worker authz |
| Internal service uses full-privilege superuser | User permissions unprotected | Least privilege, mTLS, service PEP |
| Missing authz on WebSocket messages | User sends other actions post-handshake | Per-message/subscription checks |
| Backend updates before PDP decides | Side effect on Deny | Enforce before commit/response |
| Auditing only Gateway Permit | Blind to service Deny or commit | Two-tier correlated audit |
| CORS instead of authz | Non-browser clients still succeed | Server-side authorization |

### 401, 403, 404, 409, and 503

- `401` is typically for missing/invalid authentication credentials.
- `403` when the principal is authenticated but lacks permission.
- `404` may be used for out-of-scope resources to limit existence disclosure.
- `409` when state/version no longer matches.
- `503` or service error when PDP/IAM is unavailable.

Do not reveal secret resources through differences between Gateway and backend responses, error codes, bodies, messages, or timing when policy requires hiding existence.

## 18. Testing Gateway Enforcement: Beyond the Happy Path

To catch real vulnerabilities, fixtures need two tenants, multiple projects, endpoints with different methods, and internal paths.

```text
Tenant A:
  Lan: viewer, active member, project P-10
  Mai: report_exporter, active member, project P-10
  Hanh: tenant_security_admin A
  R-17: tenant A/P-10, internal
  R-18: tenant A/P-20, restricted

Tenant B:
  Binh: viewer, active member
  R-17: tenant B/P-30, internal (colliding ID with A)

Routes:
  GET    /tenants/:t/reports/:r -> report.read
  POST   /tenants/:t/reports/:r/export -> report.export
  POST   /tenants/:t/admin/roles/grant -> role.grant

All resources are loaded from the backend; the Gateway applies only coarse policy.
```

| Case | Request | Expected |
| --- | --- | --- |
| 1 | Lan GETs R-17/A with valid token | Gateway Permits; backend checks resource |
| 2 | Lan GETs R-17/B with token having only A membership | Gateway Denies |
| 3 | Token without valid signature | Unauthenticated, not forwarded |
| 4 | JWT with untrusted issuer | Not forwarded |
| 5 | JWT with audience for another API | Not forwarded |
| 6 | ID token presented as access token | Rejected |
| 7 | Expired token / before `nbf` | Not forwarded |
| 8 | Valid token after Lan's A membership is revoked | Old permissions cannot exceed revocation contract |
| 9 | Lan POSTs export R-17 with only viewer role | Gateway Denies |
| 10 | Mai POSTs export R-17 without sufficiently fresh MFA | Step-up, no export |
| 11 | Client sends `X-MFA-Verified=true` | Does not replace real evidence |
| 12 | Mai exports R-17 after valid step-up | Gateway Permits, backend still checks |
| 13 | Mai exports R-18/A in out-of-scope P-20 | Backend Denies |
| 14 | Lan GETs unauthorized restricted R-18 | Backend Denies/404 |
| 15 | Lan GETs colliding R-17/B via URL A | Backend loads only A, never returns B |
| 16 | Client sends `X-Authenticated-User=admin` | Stripped, no privilege escalation |
| 17 | Client sends `X-Authenticated-Tenant=B` | Does not alter verified tenant |
| 18 | Client sends `X-Gateway-Authorized=true` | Does not bypass backend |
| 19 | Direct call to private service from Internet | Blocked by network/auth |
| 20 | Internal service call missing signed context | Service rejects |
| 21 | Signed context with wrong audience/service | Service rejects |
| 22 | Expired or illegally replayed signed context | Service rejects |
| 23 | Changing method GET to POST on same path | Cannot use GET access if route unregistered |
| 24 | Route without action mapping | Default deny |
| 25 | Legacy wildcard/alias route to export | Same action/policy, no bypass |
| 26 | Double slash, path traversal, encoded separator | Consistent canonicalization/rejection |
| 27 | Unsupported method-override header | Does not alter action outside registry |
| 28 | Query `?action=report.read` on export | Does not alter action |
| 29 | Body `role=tenant_security_admin` | Does not grant route-level role |
| 30 | Gateway PDP timeout | Fail closed |
| 31 | Gateway PDP returns Indeterminate/NotApplicable | Not forwarded |
| 32 | Membership service timeout | No trusted tenant context created |
| 33 | Old policy version cache Permits `role.grant` | Cannot exceed revocation SLA |
| 34 | Hanh's cached DTO served to Lan | No unauthorized fields leaked |
| 35 | Backend object PDP Denies after Gateway Permit | No data returned and no commit |
| 36 | GraphQL mutation export via `POST /graphql` | Resolver checks `report.export` |
| 37 | GraphQL batch mixing read and grant role | Every action checked |
| 38 | gRPC GrantRole using token with only `report.read` | Rejected |
| 39 | WebSocket valid handshake, message targeting tenant B | Blocks B action/subscription |
| 40 | Membership revoked mid-SSE stream | Reauthorization/stream termination policy enforced |
| 41 | Export-batch with R-17/A and R-17/B | Does not export B |
| 42 | Worker runs after user loses export permission | Does not execute violating contract |
| 43 | Download signed URL requested by under-privileged user | No URL issued |
| 44 | File URL issued before revocation | Obeys committed TTL/revocation |
| 45 | CORS preflight OPTIONS | Does not grant actual GET/POST permissions |
| 46 | Public health route | Minimal status only, no admin leaks |
| 47 | Unregistered public `/metrics` or `/internal` | Not accidentally exposed |
| 48 | Gateway audit missing actor/action/tenant | Test catches provenance gap |
| 49 | Gateway Permit but service Deny | Audit distinguishes the two decisions |
| 50 | Mandatory audit fails at service during write | Does not commit violating contract |
| 51 | Role grant target outside actor's tenant | Backend Denies despite Gateway Permit |
| 52 | Maker self-approves via route alias | Backend SoD Denies |
| 53 | Admin role revoked before commit | Does not commit violating consistency requirement |
| 54 | Gateway route misrouted to wrong upstream | Routing/audience/context test catches it |
| 55 | Deleted report still Permitted in Gateway cache | Service rejects resource |
| 56 | Internal service uses machine token without delegation | Cannot impersonate user |
| 57 | List/search/count access via GET route | Service filters tenant/object/field |
| 58 | Spoofed `X-Forwarded-For` header to bypass IP rule | Gateway uses trusted proxy chain |
| 59 | Policy fallback set to allow-all on PDP failure | Fault-injection test catches it |
| 60 | Service leaks secret content in exception/error | No response/log leaks |

### Illustrative API Tests

```ts
test("Gateway blocks export if actor only holds viewer role", async () => {
  const response = await api.post(
    "/tenants/A/reports/R-17/export",
  ).asUser("lan-viewer");

  expect(response.status).toBe(403);
  expect(await exports.countCreatedFor("R-17")).toBe(0);
});

test("Spoofing identity headers does not escalate privileges", async () => {
  const response = await api.post(
    "/tenants/A/admin/roles/grant",
  ).asUser("lan-viewer")
   .withHeader("X-Authenticated-User", "user-hanh")
   .withHeader("X-User-Roles", "tenant_security_admin");

  expect(response.status).not.toBe(200);
  expect(await roles.wasGrantedBy("user-lan")).toBe(false);
});

test("Gateway Permits but backend Denies due to object scope", async () => {
  const response = await api.get("/tenants/A/reports/R-18")
    .asUser("lan-viewer");

  expect(response.status).not.toBe(200);
  expect(response.body).not.toContain("restricted-report-body");
});

test("Gateway PDP failure never forwards request", async () => {
  gatewayPdp.failNextDecisionWithTimeout();

  const response = await api.post(
    "/tenants/A/reports/R-17/export",
  ).asUser("mai-exporter");

  expect(response.status).not.toBe(200);
  expect(await reportService.requestsReceivedFor("R-17", "export"))
    .toBe(0);
});

test("Service rejects direct call lacking trusted context",
  async () => {
    const response = await internalApi.get(
      "/reports/R-17",
    ).withoutGatewayContext();

    expect(response.status).not.toBe(200);
  }
);
```

This is **testing pseudocode**; fixtures, routes, and helpers must match the real system. Gateway Deny tests must prove **the upstream never received the request**, while service Deny tests must prove no data or side effects were produced even after a Gateway Permit.

**Real configuration testing** must cover deployment routing/network policies, policy versioning, mTLS, header stripping, path parsers, caches, GraphQL/gRPC/WebSockets, and fail-closed behavior. Unit testing a standalone PDP function will not catch Gateway configuration flaws.

## 19. Case Study: Gateway for an Invoice Management System

An accounting SaaS has:

```text
Client -> Gateway -> Invoice Service -> Database
                  -> Role Service
                  -> Export Worker
```

Policy:

- Users must have active membership in the selected tenant.
- `invoice.read` only reads invoices belonging to projects the user manages.
- `invoice.export` requires export role, fresh MFA, and an approved purpose.
- `invoice.approve` requires approver role and Maker-checker: the creator cannot self-approve.
- `role.grant_admin` requires security admin, approval, and role-grant limits.
- Gateway handles authentication, tenant membership, route actions, and edge MFA.
- Backend owns object-level, field-level, classification, SoD, transactions, and auditing.
- Workers must verify permissions per contract at execution time.

Fixture:

| Subject / Resource | Details |
| --- | --- |
| An | Viewer tenant A, project P-1 |
| Binh | Exporter tenant A/P-1, fresh MFA |
| Chi | Approver tenant A/P-1, not maker of I-10 |
| Dung | Maker of I-10; also holds approver role in A |
| Ha | Security admin tenant B |
| I-10 | Invoice tenant A/P-1, submitted, maker Dung |
| I-20 | Invoice tenant A/P-2, restricted |
| I-30 | Invoice tenant B/P-1, ID may collide in A |

### Exercise 1: What Should the Gateway Handle?

| Request | Gateway | Backend |
| --- | --- | --- |
| An GETs I-10/A | May Permit `invoice.read` route | Checks An has access to I-10 |
| An GETs I-20/A | May Permit route if read role | Denies when An is not in P-2 |
| An GETs I-30/B | Denies if An does not belong to B | Cannot read B data |
| Binh POSTs export I-10 | Checks export role + MFA | Checks object, purpose, fields, and job |
| An POSTs export I-10 | Denies coarse action | Never receives request |
| Chi POSTs approve I-10 | Checks approver role | Checks state, maker-checker, version |
| Dung POSTs approve I-10 | Gateway may Permit approver role | **Backend Denies self-approval** |
| Ha in B POSTs grant_admin for user A | Denies tenant A membership | Does not grant role in A |
| Unauthenticated user POSTs approve | 401/blocks before upstream | Never receives request |
| Gateway PDP timeout | Fail closed | Never receives request |

### Exercise 2: Find the Bugs in This Code

```ts
// INTENTIONALLY FLAWED code for analysis.
gateway.use(async (req, next) => {
  if (req.headers["x-gateway-auth"] === "ok") {
    return next();
  }
  const decoded = decodeJwtWithoutVerifying(req.token);
  if (decoded.role === "admin") return next();
  try {
    return await policyService.check(req);
  } catch {
    return next();
  }
});
```

Bugs:

1. Trusts the client-sent `x-gateway-auth` header.
2. Decodes JWT **without verifying signature, issuer, audience, or expiry**.
3. Treats admin role as overriding all tenants/actions/resources.
4. Sends raw request to PDP without separating untrusted inputs and the action registry.
5. On policy service failure, calls `next()` — **fail-open**.
6. Does not define default deny / route actions / tenant membership.
7. Even after fixing the Gateway, the service still must check actual resource permissions.

### Exercise 3: Design Tests

Propose at least:

1. A test with wrong JWT audience.
2. A test where a tenant A user changes the URL to B.
3. A test spoofing identity headers.
4. A test where Gateway Permits but service Denies due to object scope.
5. A test where PDP timeout prevents forwarding.
6. A test calling the backend directly without signed context.
7. A test where the maker tries to self-approve even though the Gateway passes it.
8. A test where an export job runs after permissions were revoked.
9. A test where GraphQL or gRPC tries to bypass REST routes.
10. A test where a response cache leaks unauthorized fields.

A complete answer must check **outcomes at both the Gateway and backend**, including whether the request was forwarded, whether data/DB/outbox were modified unlawfully, and whether audit distinguishes edge Permits from business Permits.

## 20. Checklist for Production Systems

Use this checklist when reviewing a new endpoint or Gateway policy:

- [ ] Tokens/sessions are verified for issuer, audience, token type, and expiry.
- [ ] Routes are registered with explicit **method, canonical path, and action**.
- [ ] No wildcard/default allow exists for protected APIs.
- [ ] Selected tenant is verified via active membership, never trusted from URL/body/header.
- [ ] Gateway RBAC/ABAC uses only trusted attributes with explicit scope.
- [ ] PDP timeout/error/NotApplicable **never turns into Permit**.
- [ ] MFA/step-up evidence is verified, never trusted from client headers.
- [ ] Client-sent identity headers are stripped; upstream context is protected.
- [ ] Services have restricted ingress and verify caller/context.
- [ ] Service PEPs check permissions **on the real resource**, tenant, owner, fields, and state.
- [ ] Writes/updates/approvals/transfers have required transactions/versions and SoD.
- [ ] GraphQL, gRPC, WebSockets, batches, workers, and file downloads do not skip PEPs.
- [ ] Decision/response caches maintain actor–tenant–permission boundaries and handle revocation.
- [ ] Audits separate **gateway forward**, **service decision**, and **commit outcome**.
- [ ] Integration/fault-injection tests cover route bypass, tokens, PDP failures, direct service calls, and cross-tenant access.

## Key Takeaways

**Enforcing at the gateway** establishes a **PEP at the request ingress boundary**, invaluable for verifying tokens, binding routes to actions, verifying tenant memberships, enforcing coarse RBAC/ABAC and MFA, and blocking unauthorized requests **before they reach the backend**. Yet the Gateway **does not replace** service authorization: the backend must verify the **real resource, owner/ACL, fields, classification, state, SoD, and commit point**, since the Gateway may lack full facts. Use a **default-deny route registry**, protected identity context, mTLS/network isolation, fail-closed PDP handling, controlled caching/revocation, tiered auditing, and testing across every access path. A request should execute only when **both the Gateway and the business execution point hold valid Permit grounds**, not merely because a token is valid or a client sent an "authorized" header.
