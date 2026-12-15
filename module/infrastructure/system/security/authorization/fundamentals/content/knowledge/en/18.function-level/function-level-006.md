# Hidden endpoint — Why hidden APIs still require function-level authorization

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, authorization must decide whether a **subject** is permitted to perform an **action** on a specific **resource** in the current **context**. The **Hidden endpoint** lesson in the **Function-level** chapter focuses on a dangerous mistake: assuming an API function is secure simply because it is **not shown in the UI**, **omitted from public documentation**, or **intended only for internal use**.

A route such as `POST /internal/tenants/{id}/reindex` may be used by operations tooling. If the API is deployed and accepts requests without server-side authorization checks, any caller able to reach the route can trigger the function outside their authority—even without seeing a "Reindex" button in the application.

**Core principle:** *Hiding a path is not authorization*. Access permissions must be enforced at a **Policy Enforcement Point (PEP)** for each function/action, using server-verified identity and scope. Reducing endpoint discoverability can support defense in depth, yet must never replace authentication, authorization, and network controls.

## 1. What is a hidden endpoint?

A **hidden endpoint** is an active API endpoint or execution path that is **not publicly exposed in the UI or regular-user documentation**. Examples:

| Endpoint type | Illustrative example | Why easily missed |
| --- | --- | --- |
| **Admin route hidden from UI** | `POST /admin/users/{id}/suspend` | UI hides the button from normal users, yet the server keeps the route |
| **Internal API** | `POST /internal/tenants/{id}/reindex` | Developers assume only the internal network can reach it |
| **Unreleased route** | `POST /beta/invoices/{id}/approve` | Feature flags gate only the UI, not the API |
| **Legacy API version** | `POST /v1/members/{id}/roles` | `v2` has authz, while `v1` remains live |
| **Alias or alternate HTTP method** | `DELETE /items/{id}` or `POST /items/{id}/delete` | Only one call path is guarded |
| **Debug/maintenance function** | `POST /ops/cache/flush` | Created during testing/ops and forgotten |
| **GraphQL mutation/RPC** | `grantRole`, `AdminService.GrantRole` | Not visible as a distinct REST URL |
| **Background job trigger** | `POST /jobs/export-all` | High-privilege worker/job rarely audited |

A "hidden" endpoint is not inherently a vulnerability. It becomes a flaw when **the function's permissions are undefined or enforcement is missing**, allowing unauthorized callers to execute the action.

### Unlisted endpoints can still be called

Never rely on these assumptions:

- "There is no link or button, so users cannot reach it."
- "It is absent from OpenAPI/Swagger, so nobody knows the path."
- "The route name is hard to guess, long, or contains `internal`."
- "The frontend checks `isAdmin` before sending requests."
- "Only the test build has this feature."
- "The gateway blocks a few familiar URLs, so other URLs are safe."

The client is not a trust boundary. Callers can use HTTP tools, SDKs, custom scripts, older mobile apps, modified clients, or internal integrations. Therefore **the server must check permissions itself**, never inferring permission from UI visibility.

## 2. Hidden endpoints and Broken Function Level Authorization (BFLA)

**Broken Function Level Authorization (BFLA)** occurs when a function or endpoint fails to control **who may invoke that action**. For example, a `viewer` user directly calls an administrative function to grant roles, delete records, run a tenant-wide export, or edit policy configurations.

Distinguishing BFLA from BOLA:

| Error type | Question the system forgot | Example |
| --- | --- | --- |
| **BFLA — function level** | May the subject invoke **this action**? | Viewer calls `member:grant-admin` via a hidden route |
| **BOLA — object level** | Does the subject have rights on the **target object**? | Editor modifies another user's document by swapping IDs |
| **Sensitive attribute exposure** | After `Permit`, does the response return unauthorized fields? | Summary API returns ACL and `ownerEmail` too |

A single request can exhibit **both BFLA and BOLA**. For instance, a caller authorized to manage members in tenant A performs `grant-role` in tenant B via an `/internal` route lacking action and target-tenant checks.

**Authentication differs from authorization:** A valid access token/JWT identifies the principal after verification; it does not prove the principal may invoke a privileged function. Nor does `document:read` imply `document:delete` or `document:share`.

## 3. Threat: a hidden function that still operates

Suppose an application exposes three routes:

```text
GET  /documents/{id}                 -> document:read
POST /documents/{id}/share           -> document:share
POST /internal/documents/{id}/purge  -> document:purge
```

The UI displays the "Purge" button only for operations staff. However:

```ts
// WRONG: hidden in UI, yet no server-side authorization.
router.post("/internal/documents/:id/purge", async (req, res) => {
  await purgeDocumentPermanently(req.params.id);
  res.status(204).send();
});
```

Once this endpoint is exposed via ingress or reachable from an untrusted network segment, any caller meeting network reachability can attempt to call it directly. The word `internal` does not create a permission filter.

Even when reachable only from the internal network, the system must evaluate **workload identity**, function permission, tenant scope, and side-effect controls. Internal networks can be misconfigured, traversed via an intermediary service, or harbor over-privileged internal accounts.

### Overlooked control layers

```mermaid
flowchart TD
    A[Caller sends request directly] --> B[Gateway / ingress]
    B --> C[Deployed API route]
    C --> D{Principal authenticated?}
    D -->|No| E[401 / stop]
    D -->|Yes| F{Allowed to call this action?}
    F -->|No| G[403 or safe 404 / stop]
    F -->|Yes| H{Allowed on resource and tenant?}
    H -->|No| G
    H -->|Yes| I{Context, obligations, and guards valid?}
    I -->|No| G
    I -->|Yes| J[Execute business logic]
    J --> K[Audit outcome and respond]
```

**Never let execution flows skip F or H** merely because a route lives under `/internal`, sits in an obscure service, or has its UI feature turned off.

## 4. Classifying functions before defining policies

Each route/function needs a **standardized action** and matching permission scope. Example for a document and tenant management product:

| Function | Action in PDP | Mandatory scope | Principals possibly permitted |
| --- | --- | --- | --- |
| View document | `document:read` | Exact document/tenant | Viewer with object access |
| Permanently delete document | `document:purge` | Exact document/tenant, retention rules | Delegated maintenance role |
| Invite member | `member:invite` | Target tenant | Authorized tenant admin |
| Grant admin role | `member:grant-admin` | Target tenant + recipient | Admin permitted to elevate roles per policy |
| Run reindex | `search:rebuild-index` | Target tenant or controlled resource set | Operations workload or delegated operator |
| Export all data | `tenant:export` | Target tenant, data bounds | Principal with explicit export permission |
| Read audit logs | `audit:read` | Tenant and log type | Auditor or eligible operator |
| Edit policy | `authorization-policy:update` | Policy ID + scope | Policy admin with approval workflow |

**Do not collapse distinct functions into `admin=true` or `canManage=true`.** Actions such as export, purge, grant role, and edit policy carry different impacts; least privilege demands granting **the exact function** within the required scope and conditions.

### What about public endpoints?

Public endpoints still need an **explicit policy**: unauthenticated callers may invoke certain read-only actions on public data, with rate limits, input validation, and publication scope. **Never** implement a model where "any route without authz config is public by default."

For sensitive applications, maintain a registry:

```text
route/method -> action -> authn requirement -> scope loader -> policy

GET  /public/catalog                -> catalog:read-public -> anonymous
GET  /documents/:id                 -> document:read       -> authenticated + object
POST /admin/tenants/:id/exports     -> tenant:export       -> authenticated + tenant
POST /internal/tenants/:id/reindex  -> search:rebuild-index-> workload/operator + tenant
```

Being marked `public` is an **explicit, reviewed decision**, not a fallback branch when a developer forgets to map permissions.

## 5. Route inventory: tracking unpublished endpoints too

A **route inventory** catalogs every actually deployed invocation point, including:

- HTTP method + route template, e.g., `POST /v2/tenants/{tenantId}/exports`.
- GraphQL operations or side-effecting mutations/resolvers.
- gRPC services/methods; worker triggers, message consumers, or privileged event handlers.
- Route aliases, legacy API versions, diagnostic/debug paths, and health/status endpoints.
- Permitted principals, action, resource type, tenant scope, feature flag, and code owner.
- Enforcement points: gateway, in-service PEP, PDP/policy version; audit and test coverage.
- Lifecycle state: active, beta, disabled, deprecated, scheduled-for-removal.

Example inventory table:

| Entry | Method / function | Required protection | Status |
| --- | --- | --- | --- |
| R-01 | `GET /documents/:id` | `document:read` + object tenant | Active |
| R-02 | `POST /admin/members/:id/grant-role` | `member:grant-role` + tenant + delegation ceiling | Active |
| R-03 | `POST /internal/reindex/:tenantId` | `search:rebuild-index` + workload/operator scope | Internal |
| R-04 | `POST /v1/documents/:id/purge` | `document:purge` or remove legacy route | Deprecated |
| R-05 | `Mutation.grantRole` | `member:grant-role` + target tenant | Active |

**OpenAPI/Swagger is a supporting reference, rarely a complete source**: conditionally registered routes, plugins, RPCs, GraphQL, or another server may be missing from the spec. When auditing, **reconcile the runtime route registry/build** against official docs and corresponding policies. Do not scan external systems arbitrarily; for systems you own, prioritize inventorying from source code, frameworks, and deployment configs.

### Every entry point needs a security owner

For a sensitive function, know **which team maintains it**, who owns the policy, when it was tested, which environments still host the route, and during deprecation whether any instance still receives traffic. A doc note saying "internal use only" does not replace real deployment configuration.

## 6. Feature flags, beta routes, and disabled endpoints

Feature flags typically **control rollouts** and do not inherently enforce authorization:

```ts
// WRONG: client flag only hides the feature.
if (userFeatures.canSeeAdminButton) {
  renderPurgeButton();
}
// The /purge API still needs server authn and authz!
```

Server-side rules:

1. **Feature disabled:** disallow running the action; return `404`/`403` or feature-unavailable per contract without leaking internals.
2. **Feature enabled:** still check **subject, action, resource, tenant, and context**; enabling a flag grants no permissions.
3. **Feature flag fails to load:** for flag-gated functions, behave fail-safe; never assume `enabled=true`.
4. **Beta phase:** tester roles or beta allowlists are merely preconditions, not substitutes for object/action permissions.
5. **Long-term off:** when unused, remove the route and deployment privileges altogether rather than hiding only in the frontend.

Leftover routes in old builds, canaries, or staging instances connected to real networks or weakly guarded zones must still be inventoried and risk-assessed.

## 7. Gateway and service: complementary layers, not substitutes

An **API gateway/ingress** can:

- Block traffic from unauthorized network zones.
- Verify baseline authentication and token conditions.
- Apply rate limits, quotas, or expose only an allowlisted set of routes.
- Require mTLS for workloads, govern caller origins, and propagate traces.

The **service/PEP** must still:

- Identify the **actual action** of the invoked function.
- Select the verified subject/workload, never reading identity from untrusted headers.
- Verify **scope**, target tenant, and real object.
- Fetch fresh policy/attributes and deny without a `Permit`.
- Prevent side effects before enforcement and emit safe responses.

This is **defense in depth**. If the gateway recognizes only `/admin/*` while an internal route sits at `/ops/*`, a gap opens. If a service trusts `X-Internal-User` without gateway signing/verification, naming a header "internal" does not make it trustworthy.

### Internal endpoints require workload identity

For service-to-service calls, use proper **machine identity** mechanisms such as mTLS, tokens with verified issuer/audience/scope, or infrastructure workload identities. Distinguish:

- **Which workload** is calling, and does it have permission to invoke that function?
- **Which tenant/job/resource** is it processing, and does that stay within its granted scope?
- If acting on behalf of a user, have the **original actor** and delegation bounds been verified?

A service account may hold `search:rebuild-index` on tenant A without holding it on tenant B. Never default every request "from the internal network" to platform admin.

## 8. PEP, PDP, PIP, and decision handling

When an endpoint is called, the server-side **PEP** requests a decision from the **PDP** based on subject/action/resource/context and trusted attributes from the **PIP**. Policies are authored/approved in the **PAP**.

```mermaid
sequenceDiagram
    participant C as Client or workload
    participant G as Gateway
    participant E as PEP / API
    participant I as PIP / Repository
    participant D as PDP
    participant B as Business / Job
    C->>G: POST /internal/tenants/T/reindex
    G->>G: Verify connection and edge authentication
    G->>E: Verified principal or credentials to validate
    E->>E: Authenticate and map fixed action
    E->>I: Load tenant/resource and principal scope
    I-->>E: Trusted source attributes
    E->>D: subject + search:rebuild-index + tenant + context
    D-->>E: Permit / Deny / NotApplicable / Indeterminate
    alt Permit and valid guards
      E->>B: Write job with controlled scope
      B-->>E: Accepted / committed
      E-->>C: 202 or actual result
    else Non-Permit
      E-->>C: Do not execute, safe error
    end
```

| PDP outcome | Meaning | PEP handling |
| --- | --- | --- |
| `Permit` | Policy permits based on proven attributes | Execute if obligations/other guards pass |
| `Deny` | A rule denies | Block; create no job, write no resource |
| `NotApplicable` | No matching policy under engine semantics | Block per **deny-by-default** |
| `Indeterminate` | Unable to evaluate due to missing attributes or PIP/PDP failure | **Grant no access**; return safe error |

**Fail closed** governs **execution rights**; it does not force every error to return `403`. Dependency outages may return `503`, but must never be treated as `Permit`.

## 9. TypeScript example: protecting a hidden maintenance endpoint

Consider an internal endpoint `POST /internal/tenants/:tenantId/reindex`. It does not appear in the regular-user UI yet accepts requests in the runtime environment. Illustrative policy:

1. Authenticated principals only. Users require `search:rebuild-index` in the target tenant; services require workload identity granted the same action/scope.
2. Target tenant must exist and be in a state supporting the action. Client-supplied IDs are **request parameters**, not authority.
3. Feature must be enabled in **server-side** configuration, yet flags never replace permissions.
4. PDP returns `Permit` only when scope matches; `Deny`, `NotApplicable`, `Indeterminate`, and PIP errors must not enqueue.
5. Created jobs must carry the **verified tenant scope**, never letting arbitrary payload parameters run across all tenants.
6. Workers must re-enforce scope and policy at execution time per system execution rules.

### Illustrative data types

```ts
type Action = "search:rebuild-index";
type Effect = "Permit" | "Deny" | "NotApplicable" | "Indeterminate";

type Principal = {
  id: string;
  kind: "user" | "workload";
  status: "active" | "disabled";
};

type Tenant = {
  id: string;
  status: "active" | "suspended";
  authzVersion: number;
};

type Decision =
  | { effect: "Permit"; policyVersion: string }
  | { effect: "Deny"; reasonCode: string; policyVersion: string }
  | { effect: "NotApplicable"; policyVersion: string }
  | { effect: "Indeterminate"; reasonCode: string; policyVersion?: string };

type AuthorizedJobInput = {
  action: Action;
  tenantId: string;
  requestedBy: { id: string; kind: Principal["kind"] };
  authorizationPolicyVersion: string;
  tenantAuthzVersion: number;
};
```

A job DTO holding version fields is not a **permanent grant**: the worker must re-verify permissions or capabilities under policy at execution time. `authzVersion` helps detect changes, though tenant version alone is insufficient if principal grants/memberships change independently.

### Server handler with a fixed action

```ts
// Express-style pseudocode: Request/Response and dependencies defined by app.
async function reindexTenant(request: Request, reply: Reply) {
  const requestId = createTrustedRequestId();
  const principal = await authenticateUserOrWorkload(request);
  if (!principal || principal.status !== "active") {
    return reply.status(401).send({
      error: "UNAUTHENTICATED", requestId
    });
  }

  const requestedTenantId = parseTenantId(request.params.tenantId);
  if (!requestedTenantId) {
    return reply.status(404).send({ error: "NOT_FOUND", requestId });
  }

  // All target attributes come from server repository; distrust body.isAdmin.
  let tenant: Tenant | null;
  let enabled: boolean;
  try {
    tenant = await tenantRepository.loadById(requestedTenantId);
    if (!tenant) {
      return reply.status(404).send({ error: "NOT_FOUND", requestId });
    }
    enabled = await trustedFeatureFlags.isEnabled(
      "search-reindex", tenant.id
    );
  } catch {
    return reply.status(503).send({
      error: "SERVICE_UNAVAILABLE", requestId
    });
  }

  if (!enabled || !tenant || tenant.status !== "active") {
    // Disallow execution; hiding policy depends on API contract.
    return reply.status(404).send({ error: "NOT_FOUND", requestId });
  }

  // Action fixed on server; request.body.action holds no authority.
  const action: Action = "search:rebuild-index";
  let decision: Decision;
  try {
    decision = await policyDecisionPoint.evaluate({
      subjectId: principal.id,
      principalKind: principal.kind,
      action,
      resourceType: "tenant",
      resourceId: tenant.id,
      resourceAuthzVersion: tenant.authzVersion,
      context: trustedRequestContext(request)
    });
  } catch {
    decision = {
      effect: "Indeterminate", reasonCode: "PDP_UNAVAILABLE"
    };
  }

  await auditDecision({
    requestId, actorId: principal.id,
    action, tenantId: tenant.id,
    effect: decision.effect
  });

  if (decision.effect !== "Permit") {
    const status = decision.effect === "Indeterminate" ? 503 : 403;
    return reply.status(status).send({
      error: "ACCESS_NOT_GRANTED", requestId
    });
  }

  // Enqueue only after Permit; API and worker both enforce guards.
  const intent: AuthorizedJobInput = {
    action,
    tenantId: tenant.id,
    requestedBy: { id: principal.id, kind: principal.kind },
    authorizationPolicyVersion: decision.policyVersion,
    tenantAuthzVersion: tenant.authzVersion
  };
  const job = await maintenanceJobs.enqueueWithGuards(intent);
  return reply.status(202).send({
    data: { jobId: job.id, status: "queued" }, requestId
  });
}
```

**This is architectural pseudocode**, not a standalone runnable TypeScript file. `Request`, `Reply`, repositories, feature flags, PDP, audit, queue, and parsers are integration points needing real implementation. Protect audit/enqueue failures per durability requirements, handle retries/idempotency, and never return `202` before the job is durably accepted per contract. `await auditDecision(...)` can fail; for high-privilege actions, policy may require denying rather than executing without mandatory evidence.

### Why is this code safer than the initial example?

- Performs explicit **authentication**, yet still evaluates **authorization** on the sensitive action.
- Does not treat `/internal`, network origin, or feature flags as permissions.
- Fixes `action` **from the route**, rather than accepting arbitrary actions from the request body.
- Uses `tenant.id` loaded from the repository instead of treating the URL ID as a grant.
- Proceeds to enqueue only on `Permit`; PDP/PIP errors do not become success.
- Binds the job to the exact tenant/action/principal and version to verify at execution time.

**Additional production needs:** verify workload identity/claims and token audience, check worker capabilities, apply job quotas/rate limits, audit outcomes, restrict job-status reading permissions, and handle tenant/grant revocation between enqueue and execute. If the endpoint should hide its existence from unauthorized callers, return `404` consistently on deny; `403` above is merely an illustrative contract choice.

## 10. Function-level and object-level must go together

A privileged route may already have `requireRole("admin")` yet still fail if the role comes from another tenant:

```ts
// WRONG: role is unscoped and target object is unchecked.
if (principal.roles.includes("tenant_admin")) {
  await grantRole(request.params.memberId, "admin");
}
```

Conceptually sounder condition:

```text
Permit member:grant-admin when:
  actor is authenticated and active
  AND actor has permission to grant admin role in targetTenant
  AND targetMember is within valid managed scope
  AND requestedRole is a type the actor is permitted to grant
  AND does not violate separation of duties / approval rules
  AND current policy/context permits
```

**BFLA** is omitting the `member:grant-admin` action check; **BOLA** is invoking the right function on another member/tenant. Evaluate **both**, never just one.

### "Superadmin" must never be implicitly granted

If a product actually has platform operators allowed to manage multiple tenants, that authority needs an explicit policy, scope, justification, strong authentication, auditing, and grant/revoke workflows. Never assume `principal.kind="workload"` or `role="admin"` skips all tenant/object permissions.

## 11. Call-path variants often missing checks

One function can appear across multiple execution paths:

| Variant | Example | Risk |
| --- | --- | --- |
| Different HTTP method | `GET /reports/export` and `POST /reports/export` | Only one method has permission middleware |
| Route alias | `/admin/reindex` and `/ops/reindex` | Alias forgets to register the PEP |
| API versions | `/v1/members/grant` vs. `/v2/members/grant` | V1 retains old unguarded logic |
| GraphQL mutation | `Mutation.grantAdmin` | REST protected, resolver omitted |
| gRPC method | `RoleService.GrantRole` | HTTP gateway guarded, internal RPC unguarded |
| Background consumer | `RoleGrantRequested` message | Worker trusts event data and runs unscoped |
| Batch endpoint | `POST /documents/bulk-delete` | Checks permission only on the first item |
| Export/download | `/jobs/{id}/download` | Job ID treated as an unexpiring capability |
| Debug/maintenance | `/debug/reset-cache` | Route meant for dev left deployed |

### Protocol notes

- **CORS is not authorization.** It restricts certain browsers from reading cross-origin responses; it does not block direct HTTP clients.
- `HEAD` and conditional requests can disclose metadata; check object read permissions accordingly. `OPTIONS`/CORS preflight has its own semantics and must never serve as proof the actual request is permitted.
- With **GraphQL**, enforce at mutations/resolvers including nested fields; HTTP `200` does not prove a mutation was authorized.
- With **gRPC**, an "internal" service/method still must verify principal and scope—never trust the internal network by default.
- With **message queues**, a message arriving from a trusted queue does not prove the original actor held permission; verify trusted origin, scope, and delegation policies.

Ideally, routes implementing **the same action** share a single enforcement service/policy or undergo equivalence testing, preventing fixes in an HTTP controller while leaving workers and RPCs exposed.

## 12. Legacy endpoints, debug routes, and safe decommissioning

An unused endpoint can linger through:

1. Old code still registering routes in new builds.
2. Un-updated or rolled-back service deployments.
3. Gateways still routing to old backends.
4. Older mobile apps/SDKs calling legacy versions.
5. Optional plugins/modules registering routes when configured.

**A deprecation workflow should include:** inventorying, measuring legitimate traffic/consumers, designing replacements, notifying callers, setting a sunset deadline, disabling the route at server/gateway, verifying no alternate paths remain, and security-testing after release. Never merely delete the path from docs and assume the function vanished.

### Health, metrics, and debug

Not every `/health` needs login: a minimal health check returning only basic status may be configured for infrastructure without leaking secrets. However, diagnostic endpoints exposing configs, memory dumps, cache entries, feature flags, or operational controls are **sensitive functions** requiring appropriate policies and network/identity controls.

If a debug route is unnecessary in production, **do not package or register it**. Never assume placing it under `/debug` or a secret URL is secure enough.

## 13. Authorization failures: safe responses, zero side effects

For hidden endpoints:

| Scenario | Typically appropriate response | Security condition |
| --- | --- | --- |
| Unauthenticated | `401 Unauthorized` | Proper challenge scheme when using HTTP auth |
| Authenticated, lacks action permission | `403 Forbidden` | Do not execute; reveal no sensitive rules/roles |
| Hiding private routes/resources | `404 Not Found` | Consistent with hiding contract, avoids enumeration |
| Feature disabled | `404` or feature error per contract | Do not execute; flag is not a permission |
| PDP/PIP error, permission undetermined | `503` or appropriate error | **Never default to allow** when lacking evidence |
| Permitted, job accepted | `202 Accepted` | Do not report job completed; protect status/download |
| Permitted, transaction conflict | `409` or `412` where applicable | Do not report fake `200/204` success |

**A response code is not an authorization control.** A handler returning `403` **after** creating a grant or deleting a document has already caused damage. Action/resource/tenant checks must occur **before side effects**; high-risk writes need guards/transactions preventing permission changes between check and commit (**TOCTOU**).

Public responses must not include missing role lists, confidential owners/tenants, policy rules, stack traces, or tokens. Details belong in server audits governed by view permissions and retention schedules.

## 14. Automating route inventory and "default protected" checks

A helpful strategy is **requiring every route to declare a security contract** upon registration:

```ts
// Declarative config pseudocode; not a specific library.
const routeSecurity = [
  {
    method: "GET",
    path: "/public/catalog",
    access: "public",
    action: "catalog:read-public",
    approvedReason: "Public catalogue"
  },
  {
    method: "POST",
    path: "/internal/tenants/:tenantId/reindex",
    access: "authenticated",
    action: "search:rebuild-index",
    resourceLoader: "loadTenantFromServer"
  }
];

// CI should FAIL if a registered route lacks a security declaration.
// Cross-check method+route templates between registry and contract,
// not only routes documented in OpenAPI.
```

In production code, this registry must have **real bindings to middleware/PEPs**; maintaining an unenforced metadata array does not solve BFLA. Undeclared routes must **fail registration/execution or break builds/tests**, never fall back to public mode.

### Recommended CI/CD controls

- Diff the framework route catalog against entries having authn/authz policies, flags, and owners.
- Verify route aliases, methods, and branches enforce equivalent middleware/PEPs.
- Add negative tests for privileged actions with low-privilege principals; assert **zero side effects**.
- Verify gateway/ingress rules and security groups post-deploy; production routes must never open because staging differed.
- Verify deprecated routes actually stopped serving requests rather than merely disappearing from specs.
- Review every new function: action name, scope, tenant, policy, audit, rate limit, and threat model.
- Unit/integration test `Deny`, `NotApplicable`, `Indeterminate`, and dependency errors.

SAST/linters or framework tests can catch missing decorators, yet cannot replace **semantic** checks: a route annotated `@Authenticated` might still fail to check `search:rebuild-index` on the real tenant.

## 15. Caches, sessions, jobs, and permission changes

Function permissions can change after a user logs in:

- Actor's role is promoted or demoted.
- `search:rebuild-index` permission is revoked.
- Tenant is suspended or transfers ownership.
- Policy version changes.
- Beta feature is turned off.
- Job was enqueued while authorized, then executes after permissions expire.

**Decision caches** must account for principal, action, resource/tenant, policy version, role/grant version, and context. Never reuse a `Permit` from `tenant:A` for `tenant:B` or from `document:read` for `document:purge`.

Once a job is accepted, workers need a clear policy to **re-evaluate permissions at execution time** or enforce scoped, expiring capabilities with revocation as required. `202 Accepted` never grants permanent authority. `GET /jobs/{id}` and `/download` endpoints must also check read permissions on metadata and outputs.

For write functions, permissions valid at request start may expire before commit; use transactions, versions, locks, or revalidation matching sensitivity and consistency requirements. Audits must distinguish **Permit decisions** from **actual job completion/rollback**.

## 16. Logging, auditing, and monitoring hidden endpoint activity

A minimal audit event may contain:

```json
{
  "requestId": "req_9001",
  "actorId": "svc_reindexer",
  "principalType": "workload",
  "action": "search:rebuild-index",
  "resourceType": "tenant",
  "resourceId": "org_a",
  "decisionEffect": "Deny",
  "reasonCode": "SCOPE_NOT_GRANTED",
  "policyVersion": "maintenance-v3",
  "enforcementOutcome": "BLOCKED",
  "timestamp": "2026-11-28T08:00:00Z"
}
```

This is **illustrative data**, not a production audit event. Fields vary by data model; capture the minimum needed for investigation and restrict log viewers.

Never log raw access tokens, cookies, API keys, secrets, sensitive request bodies, or unnecessary cross-tenant details. `requestId` must be server-generated or verified. Public error responses should contain only stable error codes, neutral messages, and a request ID when appropriate.

Useful monitoring signals:

- Call frequency to admin/maintenance routes from unauthorized principals.
- `Deny`/`Indeterminate` counts on privileged actions and changes after deploys.
- Legacy routes still receiving traffic past deprecation notices.
- Requests hitting functions meant to be **disabled**.
- Jobs enqueued without a PDP `Permit` (must equal **0**).
- Drift between API, gateway, and deployment route inventories.

Monitoring reveals drift, yet **does not** replace server-side permission checks.

## 17. Hidden endpoint test matrix

Test against owned systems or approved test environments using explicitly scoped test principals. Goal: prove **no privileged execution path bypasses enforcement**.

| Scenario | Expected outcome |
| --- | --- |
| Unauthenticated user calls maintenance route | `401`/appropriate challenge, zero side effects |
| Viewer knows admin URL and calls directly | `Deny`; no role grant, deletion, or job created |
| Actor with `document:read` calls `document:purge` | Does not infer purge from read |
| `tenant_admin@org_a` calls org_b reindex route | `Deny`, never apply org_a role to org_b |
| Workload scoped to org_a reindex calls org_a | May `Permit` when other conditions hold |
| Workload scoped to org_a reindex calls org_b | `Deny` |
| Client sends forged `isAdmin=true`/`X-Internal-User` | Never treated as authorization evidence |
| Endpoint absent from OpenAPI yet registered | Detected in inventory; has authz contract |
| Admin button hidden via UI flag | API still enforces server-side permission |
| Feature flag disabled while actor holds admin role | Function does not execute |
| Feature flag service times out | Does not default to `enabled=true` |
| V1 hidden from UI, V2 protected | V1 must still be protected or removed |
| Route alias or alternate method | Does not bypass PEP |
| GraphQL mutation for same function | Enforces permissions equivalent to REST |
| gRPC service invokes function directly | Checks workload/user scope |
| Worker receives internal event with forged tenant | Does not run outside verified scope |
| Batch delete contains unauthorized item | No unauthorized deletion, follows atomic/per-item policy |
| PDP returns `NotApplicable` | No `Permit` |
| PDP/PIP times out or returns `Indeterminate` | Zero side effects, safe error |
| ACL/role revoked while cache still holds `Permit` | Does not violate committed revocation window |
| Job enqueued while permitted, worker runs after revocation | Handled per re-check/expiring delegation policy |
| Another user guesses `jobId` to download output | Denied without `job:read-output` permission |
| New admin route lacks security declaration | Build/test fails or blocks by default |
| Removed endpoint still routed by gateway to old service | Test catches live route |
| Policy permits yet transaction rolls back | No fake success returned; accurate audit outcome |
| Denied request still emits queue event | Test fails: side effects must equal 0 |
| `403/404` response contains secret policy/tenant/owner | Test detects information leak |
| Call from "internal" IP by ungranted principal | `Deny`, never treat IP as permission |

### Case study exercises

**Scenario A — Hidden button.** A developer uses `if (user.isAdmin)` to hide/show a "Permanently delete" button. The backend `DELETE /internal/documents/{id}` has no authorization. What is wrong?

**Answer:** Both BFLA and potentially BOLA exist. Users can call the endpoint directly; the backend must check `document:purge` and object/tenant permissions before deleting.

**Scenario B — Office IPs only.** The gateway restricts a route to the internal IP range without verifying principals. Is that enough?

**Answer:** No. IP is a network control, not proof an actor is authorized. Authentication/workload identity and action/tenant scope checks are needed at the PEP.

**Scenario C — Disabled feature flag.** The UI hides the export button because a feature flag is off, yet `POST /beta/export-all` still enqueues jobs when called directly. What is the bug?

**Answer:** Flags only control visibility. The server must block when disabled and separately evaluate `tenant:export` permission and data scope.

**Scenario D — Forgotten v1 API.** `POST /v2/members/grant-role` has a policy, while `/v1/members/grant-role` still runs legacy unguarded code. How to fix?

**Answer:** Guard v1 with the same policy or decommission the route/routing via deprecation. Inventory the runtime, not just v2 docs, and add regression tests for both.

**Scenario E — Privileged workload.** The reindex service is granted access to org_a. A caller changes `tenantId` to org_b in the body and the worker obeys. What is the issue?

**Answer:** Granted scope was bypassed. Bind jobs to verified tenants and check workload grants, tenant/resource, and policy at intake and execution as required.

**Scenario F — PDP returns no decision.** The policy service times out; the handler catches it and calls `enqueueReindex` to preserve availability. Is this safe?

**Answer:** No. This is fail-open. When `Permit` cannot be verified, the PEP must create no job, return a safe error, and record an appropriate audit event.

## 18. Implementation checklist and conclusion

- [ ] Maintain an inventory of **every deployed route/method/mutation/RPC/job trigger**, including hidden/beta/legacy?
- [ ] Every function has a distinct action name, scope loader, and clear policy owner?
- [ ] Public routes are explicitly declared and reviewed exceptions, never omitted authz?
- [ ] Gateway enforces edge networking/authn while services still enforce exact actions?
- [ ] Client/frontend flags govern UX only; server guards routes even on direct calls?
- [ ] Workers/service accounts hold identities and tenant/job grants, never implicit "admin everywhere"?
- [ ] `Permit` applies only when subject/action/resource/context hold; `Deny`/`NotApplicable`/`Indeterminate` never execute?
- [ ] Side effects, queue jobs, and DB writes occur after authorization, with TOCTOU guards?
- [ ] Legacy v1, aliases, alternate methods, GraphQL, gRPC, and async workers enforce equivalent checks?
- [ ] Disabled features, config errors, or PIP/PDP timeouts never fall back to granting access?
- [ ] Caches/refreshes/revocations never reuse `Permit` across scopes or past expirations?
- [ ] Error responses leak no secrets/policies/tenants; audits separate decision and outcome?
- [ ] CI/tests detect routes missing security contracts and verify privileged access fails closed?
- [ ] Unneeded debug/deprecated endpoints are **removed from production**, not merely hidden from UI/specs?

**Conclusion:** Hidden endpoints are a classic illustration of **Broken Function Level Authorization** risk: an obscure path does not make a function secure. Proper protection requires inventorying every live call point, assigning **explicit actions** to functions, verifying principals/workloads, checking **permissions on the exact resource and tenant** on the server, enforcing deny-by-default/fail-closed, and testing direct invocation paths. Combining RBAC, ABAC, object-level authorization, auditing, and endpoint lifecycle governance minimizes the risk of a hidden function becoming a privilege-escalation vector.
