# Reducing Exposed Endpoints and Methods

## Learning Objectives

After this lesson, learners can:

- Explain **exposed endpoints** and **exposed HTTP methods** as parts of the API attack surface, distinguishing routes that are **defined**, **reachable from a trust boundary**, and **authorized to perform an action**.
- Build an API inventory by host, path, method, version, environment, caller, authorization enforcement point, and data; uncover legacy, debug, admin, internal, or framework-generated routes missed by the team.
- Analyze a multi-tenant API scenario to identify unneeded, overly broad, or exposed endpoints/methods across gateways, reverse proxies, service meshes, load balancers, and direct call paths.
- Design an **attack surface reduction** plan: removing routes, separating access domains, restricting methods, closing bypass paths, reducing privileges, and minimizing returned data while preserving valid functionality.
- Assess risks from HTTP methods, method overrides, wildcard routes, CORS preflight, HEAD/OPTIONS, API versioning, GraphQL/gRPC, webhooks, and administrative paths.
- Write **security invariants**, positive/negative test matrices, fault injection tests, and rollout criteria to prove disallowed endpoints/methods truly produce no side effects.
- Document architectural decisions, compatibility trade-offs, deployment evidence, and retirement plans for unneeded surfaces.

**Module Context:** This lesson belongs to the *API Case Study* chapter of the *Secure Design Principles* module. The module focuses on applying **least privilege, secure defaults, defense in depth, and fail-secure error handling**, identifying **trust boundaries**, minimizing attack surface, and evaluating architectural choices before implementation. This case study focuses on one concrete skill: **aligning the count and scope of reachable API operations with real business needs**, and proving that unapproved access paths are closed at both the edge and the service.

## 1. What Does an Exposed Endpoint/Method Mean?

An **API endpoint** is typically identified by the combination of host/authority, path, and protocol, such as `https://api.example.test/v1/orders/123`. For HTTP APIs, behavior also depends on the **method** (`GET`, `POST`, `PUT`, `PATCH`, `DELETE`, `HEAD`, `OPTIONS`, or other methods).

An endpoint may be:

1. **Defined in code/router**, yet not necessarily reachable from the Internet.
2. **Published at a gateway or load balancer**, while the backend route accepts only a subset of methods.
3. **Connectable from a specific caller**, yet requests must still pass authentication and authorization.
4. **Backed by an active handler**, yet blocked by policy/service logic or returning only public data by design.

Therefore, saying "we only have 20 endpoints" is insufficient. A single endpoint like `/reports/{id}` exposing `DELETE`, a wildcard alias, or a direct-to-service admin path can create a large risk surface even when URL count stays flat.

### 1.1. The API Attack Surface Has Multiple Dimensions

| Dimension | What to Check? | Example of Excess Surface |
| --- | --- | --- |
| Host/subdomain | Which hosts are reachable from Internet, partners, VPN, or cluster? | `admin-api` accidentally public via load balancer |
| Path/router | Which routes actually match, including wildcards and aliases? | `/v1/debug/config` still active |
| HTTP method | Which methods are accepted on that path? | `DELETE` auto-attached by framework |
| API version | Which versions still serve traffic and share policies? | `/v0/orders` bypasses tenant checks |
| Data | Which fields does the endpoint return under what conditions? | `GET /users` returns emails and token metadata |
| Actor/workload | Who can connect and who is allowed to execute? | Low-privilege internal service calls admin endpoint |
| Side effect | Which operations write DB, create jobs, or send emails? | `GET /export` spawns a sensitive job |
| Runtime | Which routes are actually open via ingress/network policies? | Direct pod/service port bypassing gateway |
| Dependency | Which plugins, frameworks, or management APIs auto-add routes? | `/actuator`, docs, or diagnostic endpoints |
| Lifecycle | Have temporary, experimental, or deprecated routes expired? | Experimental endpoint from an old release |

**Reducing exposure does not replace authentication/authorization.** Necessary routes must still authenticate and authorize properly; conversely, unnecessary routes should be removed or closed rather than left public just because "middleware protects them."

### 1.2. Minimizing Endpoint Count Is Not an Absolute Goal

Merging every operation into a single `POST /execute` endpoint may reduce URL count while **increasing privilege scope and control complexity** if the body carries `{"action":"delete_all"}`. The goal is to reduce **abusable capabilities** and separate privileges clearly, not merely optimize countable routes.

A sound review asks: "After this change, what is the maximum a compromised caller or low-privilege user can do?" rather than "How many URLs did we remove?"

## 2. Case Study: Multi-Tenant Order Management API

Suppose a business runs a multi-tenant SaaS order-management platform for multiple stores. Web and mobile clients use a public API; the system also includes a data export worker, customer support tools, a billing service, and partner webhooks.

An illustrative legacy architecture:

```mermaid
flowchart LR
    U["Web / Mobile client"] --> E["Public Load Balancer"]
    P["Partner"] --> E
    E --> G["API Gateway"]
    G --> A["Orders API"]
    G --> B["Admin API"]
    A --> D[("Orders DB")]
    A --> Q[("Export Queue")]
    Q --> W["Export Worker"]
    W --> D
    W --> O[("Object Storage")]
    M["Internal workload"] --> A
    X["Internet caller"] -. "Overlooked direct route" .-> A
```

The team previously opened several routes for testing and later only hid certain UI buttons. Illustrative inventory:

| Existing Route | Methods Accepted by Backend | Original Purpose | Issue to Review |
| --- | --- | --- | --- |
| `/v1/orders` | `GET`, `POST`, `DELETE` | List and create orders | Bulk `DELETE` no longer used |
| `/v1/orders/{id}` | `GET`, `PUT`, `PATCH`, `DELETE` | Read/update/delete order | Which actors still need `PUT` and `DELETE`? |
| `/v1/orders/{id}/export` | `GET`, `POST` | Export order | `GET` has job-creation side effect |
| `/v0/orders` | `GET`, `POST` | Legacy clients | Legacy route lacks new tenant authz |
| `/internal/reindex` | `POST` | Internal job | Accidentally published under public host |
| `/admin/users` | `GET`, `PATCH` | Support | Hidden only in UI menu, not isolated by host/role |
| `/debug/routes` | `GET` | Diagnostics | Exposes internal topology and metadata |
| `/metrics` | `GET` | Monitoring | May leak labels and operational details |
| `/docs`, `/openapi.json` | `GET` | Developer docs | May expose admin paths and non-public schemas |
| `/partner/webhook` | `POST`, `GET` | Receive partner events | `GET` is outside webhook contract |
| `/reports/{id}/download` | `GET` | Download file | URL and read rights may cross tenants |
| `/health` | `GET` | Health probe | Payload may leak service details |

**All route names and data in this lesson are hypothetical for learning purposes**, not descriptions of a real API. One cannot conclude from the table alone which routes to delete immediately: owners, active clients, partner contracts, legal requirements, and recovery scenarios must be verified first.

### 2.1. Change Objectives

The team wants to:

- Publish only the routes and methods needed by web/mobile clients and partners.
- Move admin, metrics, reindex, and debug into an administrative domain with proper authentication and network restrictions, or remove unneeded functionality.
- Sunset `/v0` after a controlled migration phase.
- Reject methods outside the API contract, preventing frameworks from auto-accepting unintended methods.
- Ensure every order operation verifies actor, tenant, permissions, and resource state.
- Keep exports, webhooks, and health checks working without turning them into security bypasses.

## 3. Threat Model: How Attackers Benefit from Excess Routes

An attacker does not necessarily need admin passwords. They could be a legitimate tenant A user trying to read/delete B's orders, a partner holding only a webhook token, a low-privilege internal workload, or a compromised service.

### 3.1. Attack Paths to Analyze

1. **Bypassing primary controls:** `/v1/orders` checks tenant, whereas `/v0/orders` filters only by `role`.
2. **Wrong method:** a read-only endpoint accepts `DELETE` or a method override triggers a delete branch.
3. **Public admin endpoint:** `/internal/reindex` is reachable externally due to misconfigured hostname/ingress.
4. **Wildcard route:** `/api/{path*}` forwards any method to the backend, bypassing gateway allowlists.
5. **Confused deputy:** the export worker has permissions to read all tenants and trusts `tenant_id` from messages/URLs.
6. **Diagnostic data leaks:** `/debug/routes`, error stacks, docs, or metrics expose structure, credential metadata, or private data.
7. **Assumed network privileges:** an internal caller is permitted to connect at the network layer but not authorized for admin actions.
8. **Cache/download URL:** the API denies access, yet an object store or CDN still serves the exported file to others.
9. **Version drift:** new policies protect v2 while v1 retains old handlers and overly broad DB credentials.
10. **Fail-open errors:** gateway policy fails to load and falls back to forwarding all methods.

A threat model must state the **entry point, attacker-controlled inputs, bypassed layer, resulting privilege, and affected data**. Simply stating "more endpoints increase attack surface" points in the right direction but is insufficient for selecting controls.

### 3.2. Exposed Surface and Effective Privilege Are Independent Axes

| Condition | Example | Remediation |
| --- | --- | --- |
| Public and unnecessary | Experimental `/debug/routes` | Remove or block at both publication layer and service |
| Public and necessary | `POST /v1/orders` | Protect with authn/authz, input validation, rate limits, and exact method |
| Internal and necessary | `POST /internal/reindex` | Workload auth, authorization, connection limits, and audit |
| Internal but redundant | Legacy import route with no callers | Delete rather than keeping "as backup" |
| Not public but overly privileged backend | Export worker reads all tenants | Reduce privileges and scope jobs/resources even after closing public route |

**Hiding endpoints from documentation or the frontend is not a security boundary.** Any endpoint can still be discovered or invoked if networking and routers permit it.

## 4. Security Invariants for Reducing Endpoints and Methods

For review, define properties that must hold throughout the entire migration:

| ID | Security Invariant | Verification Point |
| --- | --- | --- |
| **INV-PUBLISH** | Only approved routes/methods can travel from a public boundary to handlers | Edge inventory, router config, and external reachability tests |
| **INV-DENY** | Methods/routes lacking valid allow declarations never execute protected actions | Unknown method, default route, and policy failure tests |
| **INV-AUTHZ** | Every sensitive operation verifies actor, action, resource, and scope at enforcement | Gateway, service, worker, and data layer |
| **INV-TENANT** | Tenant A data cannot be read/written via tenant B routes, caches, exports, or file URLs | Cross-tenant negative tests |
| **INV-METHOD** | Write/delete actions cannot be triggered by read-only methods or disallowed method overrides | HTTP semantics and dispatch tests |
| **INV-ADMIN** | Debug/admin/internal functions cannot be invoked by public callers or unauthorized workloads | Network + workload authorization |
| **INV-FAIL** | When route policy, identity, or PDP fails, no fallback permits sensitive actions | Fault injection, config reload |
| **INV-COMPAT** | During canary, neither old/new versions nor rollback paths reopen forbidden routes | Version/migration tests |
| **INV-AUDIT** | Sensitive actions and relevant denials produce investigative evidence without leaking secrets | Audit/telemetry review |

**The scope of an invariant matters more than its short name.** For example, `INV-PUBLISH` does not only check the gateway route table; if the Internet can still connect directly to a service port, the "non-public" property does not hold.

### 4.1. Turning Principles into Decisions

- **Minimize attack surface:** delete redundant routes/methods instead of relying on "hiding menus."
- **Least privilege:** public clients, partners, and internal workloads receive permissions only for genuinely needed APIs.
- **Secure defaults / deny by default:** undeclared methods are rejected; new resources/routes do not become public automatically.
- **Defense in depth:** edge, service authz, and data/storage scopes protect together; bypassing one layer does not leak data.
- **Fail securely:** policy timeouts or invalid configs never create an `allow all` path.
- **Complete mediation:** every path to sensitive actions—including queues, admin, and legacy—is mediated.
- **Secure evolvability:** old/new code and rollbacks must preserve these conditions.

## 5. Practical Inventory: "Routes in Code" Is Not Enough

### 5.1. Combining Multiple Inventory Sources

To uncover reachable surfaces, cross-check:

1. **API specifications:** OpenAPI/AsyncAPI, gRPC/GraphQL schemas, webhook contracts.
2. **Application routers:** actual handlers, middleware, wildcard routes, aliases, framework auto-registered methods.
3. **Gateway/ingress/load balancers:** host/path/method mappings, domains, listeners, and rewrite rules.
4. **Service mesh/network:** which callers can reach backend ports, including gateway bypass paths.
5. **Observability:** recorded traffic by host, route template, method, auth result, version, and environment.
6. **Client inventory:** web/mobile apps, SDKs, partner integrations, jobs/cron, operations, and maintenance scripts.
7. **Runtime verification:** safe test requests from the relevant network boundary to verify whether routes/methods are truly reachable and produce side effects.

**OpenAPI may omit framework-registered routes**; logs may miss rarely used routes; a service mesh may expose a port absent from the gateway. Never treat a single source as complete truth.

### 5.2. API Exposure Registry Template

| Field | Information to Record |
| --- | --- |
| `api_id` / owner | Identifier and owning team |
| Environment / host | Public, partner, internal, admin; dev/stage/prod |
| Path template + method | E.g., `/v1/orders/{id}` + `PATCH` |
| Route source | Router version, gateway rule, actual host/port |
| Caller group | Anonymous, user, partner, workload, or operator |
| Data classification | Public, internal, personal, sensitive |
| Authorization | Actor/action/resource/tenant and PEP location |
| Side effect | Read, write, delete, job creation, event emission, URL issuance |
| Contract | Active clients, versions, and support windows |
| Proposed disposition | Keep, restrict, merge, replace, deprecate, remove |
| Evidence | Reachability tests, policy, audit, deployed version |
| Risk owner | Sign-off owner for changes/exceptions |

### 5.3. Using Logs as Bounded Evidence

If a route has zero traffic over one week, you cannot conclude with certainty that it is unused. It might serve:

- Monthly/quarterly functions or incident-only recovery jobs.
- Older mobile clients still installed on user devices.
- Partners retrying webhooks on long cycles.
- Rarely invoked backup/recovery procedures.
- Traffic missed due to sampling, proxies, or broken collectors.

To decide on deletion, cross-check **owner, contracts, a representative observation window, client code, release schedules, and operational runbooks**. Conversely, an unowned route with no demonstrable need is a signal to isolate and investigate, not a reason to keep it public indefinitely.

## 6. Classifying Routes Before Proposing Changes

### 6.1. API Zoning Matrix

| Zone | Example | Appropriate Exposure Model |
| --- | --- | --- |
| **Public business API** | `GET /v1/catalog`, `POST /v1/orders` | Contracted routes/methods only, authn/authz as needed, rate limits |
| **Partner API** | `POST /partner/webhook` | Restricted host/route, webhook verification, replay protection |
| **Internal service API** | `POST /internal/reindex` | Not published publicly; workload auth + method-level permission |
| **Admin/operations API** | User admin, configuration, audit | Separate admin boundary, strong identity/roles, audit |
| **Diagnostics/observability** | Metrics, profiler, debug | Not public without approved purpose; minimal payload |
| **Retired/legacy API** | `/v0/orders` after sunset | Closed at gateway and service, monitor residual calls |
| **Temporary/test API** | `/sandbox/delete-all` | Excluded from production; build/runtime detection controls |

This classification **does not assume** an "internal" API group is trustworthy by default. Internal workloads can still be compromised; sensitive operations require authorization.

### 6.2. Separating Hosts Does Not Equal Separating Trust

Moving `/admin` to `admin.example.test` does not automatically secure it if that host is also public, shares the same credentials, and lacks backend policy enforcement. Host/domain separation is effective when paired with route publication policies, network/identity controls, and proper authentication.

Similarly, putting `/internal` in a path does not block Internet connections. Only **actual network paths and service-level controls** establish boundaries.

## 7. Reducing Exposed Methods While Respecting HTTP Semantics

### 7.1. Mapping Methods to Real Actions

| Method | Conventional Meaning | Risks to Verify |
| --- | --- | --- |
| `GET` | Retrieve resource representation; **safe** per HTTP semantics | Handler triggers sensitive side effects, leaks extra fields, wrong cache scope |
| `HEAD` | Same metadata as GET without response body | Framework auto-maps to GET; handler runs inappropriate tasks |
| `POST` | Process request per resource/contract | Multi-purpose endpoint accepts sensitive actions; lacks idempotency |
| `PUT` | Create/replace resource state per designed semantics | Overwrites disallowed fields; mass assignment |
| `PATCH` | Partial resource update | Modifies hidden fields; JSON patch paths outside allowlist |
| `DELETE` | Request resource deletion | Bulk delete / missing ownership check; sensitive operation |
| `OPTIONS` | Communication options; may serve CORS preflight | Misconfigured CORS; leaks disallowed methods/headers |
| `TRACE` | HTTP-layer diagnostic method | May be unneeded in application; consider blocking per requirements |
| `CONNECT` | Establish tunnel via capable proxy | If proxy accepts unintended targets, creates unauthorized paths |

**Some methods carry special semantics in proxies/frameworks**, and not every method is supported by every application. Reviews must check actual runtime behavior rather than trusting method names alone. Do not assume `POST` is safer than `DELETE` if the underlying business action is still deleting a resource.

### 7.2. Avoiding State-Mutating Operations via GET

Anti-pattern:

```http
GET /v1/orders/ord_17/export?tenant=tenant_A HTTP/1.1
Authorization: Bearer <token-redacted>
```

If this request spawns an export job, it is no longer a safe read operation; prefetchers, caches, crawlers, or client retries can trigger unintended actions. A more appropriate design uses `POST` to create an export request with authorization, state tracking, and idempotency, while clients use separate `GET` calls to poll status or download permitted artifacts.

Example:

```text
POST /v1/orders/ord_17/exports     -> create authorized job
GET  /v1/exports/job_42            -> read scoped job status
GET  /v1/exports/job_42/download   -> download file while authorized
```

Changing the HTTP method does not replace authentication, tenant authorization, replay protection, or file controls.

### 7.3. HEAD, OPTIONS, and CORS Require Separate Evaluation

- **HEAD:** some frameworks auto-handle HEAD via the GET route. If GET is built without business side effects, HEAD may be acceptable; however, authorization and response headers must still not disclose out-of-policy data.
- **OPTIONS:** CORS preflight may need to operate before browser authentication. Handle it separately per allowed origin/method/header policy and **never let preflight invoke business handlers**.
- **CORS is not authorization:** browsers enforce CORS to restrict scripts from reading responses; non-browser clients are not bound by it. `Access-Control-Allow-Origin` does not prove a user is authorized to read data.
- **405 Method Not Allowed:** appropriate when a resource is recognized but the method is unsupported, with an `Allow` header per HTTP requirements. If policy requires hiding resource existence, another designed response may be used; avoid leaking sensitive information.
- **Unknown methods:** never perform "best-effort" handling or fall back to GET/POST without an explicit design decision.

### 7.4. Method Overrides Can Open Bypass Paths

Some ecosystems support `X-HTTP-Method-Override` or a `_method` form field to turn `POST` into `DELETE`/`PUT`. Risk arises when the gateway checks the **wire method** (`POST`), while the backend executes the effective method (`DELETE`).

Example:

```http
POST /v1/orders/ord_17 HTTP/1.1
X-HTTP-Method-Override: DELETE
Content-Type: application/json

{}
```

Unless genuinely required for compatibility, **disable method overrides**. If forced to keep them:

1. Define permitted override sources and fields.
2. Normalize the method **before authorization** under a unified contract.
3. Enforce the same effective method across gateway policy, audit, and backend.
4. Test that callers lacking `DELETE` permission cannot delete via `POST`-override.
5. Time-box support and define a deprecation path.

Do not simply add a rule blocking `DELETE` at the gateway and assume the endpoint can no longer delete.

## 8. Designing Allowlists at Both Edge and Service

### 8.1. The Edge as an Exposure-Reduction Layer

Use an **explicit allowlist** routing table keyed by host + path + method rather than publishing all backend routes by default.

Illustrative configuration **for concept only, not a specific gateway's schema**:

```yaml
public_api:
  allowed_routes:
    - host: api.example.test
      path: /v1/orders
      methods: [GET, POST]
    - host: api.example.test
      path: /v1/orders/{id}
      methods: [GET, PATCH]
    - host: api.example.test
      path: /v1/orders/{id}/exports
      methods: [POST]
    - host: api.example.test
      path: /v1/exports/{job_id}
      methods: [GET]
  default: deny

partner_api:
  allowed_routes:
    - host: partner.example.test
      path: /partner/webhook
      methods: [POST]
  default: deny

admin_and_internal:
  publish_on_public_ingress: false
```

Such configurations must be compiled into actual platform rules with verification of rewrites, path matching, method normalization, and precedence. **Do not assume a policy-descriptive YAML file by itself protects production.**

### 8.2. Target Services Continue Enforcing

Even when a service sits behind a gateway, internal call paths, jobs, or unintended network routes may exist. Services should:

- Register only required methods; new routes lacking policies should be denied or fail at startup.
- Authenticate workload callers where internal APIs require it.
- Check business permissions by actor, action, resource, tenant, and state.
- Block unneeded routes/methods right at the router or guard, not solely at the edge.
- Use database/storage scopes as an added layer to contain damage if the service is compromised.
- Handle method overrides, aliases, and rewrites consistently.

**Closing public routes** reduces external reachability; **closing or protecting handlers** reduces internal risks and damage during edge misconfigurations.

### 8.3. Default Rules When Configuration Is Missing

If a deployment fails to load route policies, do not fall back to "forward all routes to preserve uptime." Consider designing:

- Refuse to start listeners/public routes if mandatory policies are missing or invalid.
- Retain the last verified configuration within approved bounds and conditions, never accepting untrusted configs.
- Allow only minimal health checks required for recovery if explicitly defined.
- Alert on configuration errors and block unsafe rollouts/rollbacks.

Separate **availability failures** from **security failures**. For sensitive actions, without a trustworthy allow decision, do not execute.

## 9. Authorization by Method, Action, and Resource

A coarse policy like "logged-in users can GET, admins can POST" is insufficient in multi-tenant systems. The same `POST` method can create a low-risk order or issue a high-impact refund; the same `GET` can read a public catalog or personal data.

### 9.1. Authorizing by Business Semantics

| Endpoint/Method | Action to Check | Resource/Scope | Enforcement Point |
| --- | --- | --- | --- |
| `GET /v1/orders` | `order:list` | Tenant and actor-permitted filters | Order Service + data query |
| `POST /v1/orders` | `order:create` | Verified tenant, write-field bounds | Order Service |
| `GET /v1/orders/{id}` | `order:read` | Order genuinely within actor scope | Order Service + DB |
| `PATCH /v1/orders/{id}` | `order:update` | Field allowlist, valid state | Order Service + DB |
| `POST /v1/orders/{id}/exports` | `order:export` | Order scope, tenant, data scope | API + worker/job grant |
| `GET /v1/exports/{job_id}/download` | `export:download` | Permission on file and job status | Download API/storage |
| `POST /partner/webhook` | `partner:event:ingest` | Verified provider, valid event | Webhook adapter |
| `POST /internal/reindex` | `index:rebuild` | Authorized operational workload | Internal service + workload auth |

**Permission to `GET` does not imply permission to `PATCH`.** Likewise, holding a `manager` role does not automatically permit editing every field or every order in a tenant. Policies must rely on trusted resource records rather than taking a tenant ID solely from headers.

### 9.2. Router and Authorization Pseudocode

```typescript
// Illustrative pseudocode, framework-agnostic.
type RouteDeclaration = {
  method: "GET" | "POST" | "PATCH";
  path: string;
  action: string;
  resourceType: string;
  handler: Handler;
};

function registerProtectedRoute(route: RouteDeclaration) {
  router.register(route.method, route.path, async request => {
    const principal = await authenticateCaller(request);
    const resource = await resolveAuthorizedResourceContext(
      route.resourceType,
      request.params
    );

    const decision = await policy.authorize({
      principal,
      action: route.action,
      resource,
      verifiedTenant: principal.tenantId
    });

    if (!decision.valid || !decision.allowed) {
      throw new AuthorizationNotGrantedError();
    }

    return route.handler(request, principal, decision.scope);
  });
}

// Missing route or method -> no handler executes.
// Public routes must be declared and reviewed separately.
```

For this model to hold in real implementations, you must also:

- Verify tokens/identities for issuer, audience, expiration, and proper configuration.
- Never trust unverified `tenantId` params, and never let `resolveAuthorizedResourceContext` return confidential data to the client prior to authorization.
- Check field-level edit rights and business states at the execution layer.
- Guard against *time-of-check/time-of-use* when resources change state after the decision.
- Audit all framework-generated routes and legacy paths that bypass this helper.

## 10. Easily Overlooked Exposure Paths

### 10.1. Admin, Debug, Health, and Metrics Endpoints

Do not rely merely on renaming or obscuring paths. For endpoints that need not be public:

- Strip development-only endpoints from production builds completely.
- Host on a dedicated administrative boundary with appropriate identity, authorization, and network policies.
- Minimize health check payloads; never return configs, secrets, or stack traces.
- Restrict access to metrics/traces/logs; exclude tokens and PII from labels and responses.
- For customer support operations, scope support access by tenant/ticket/time window with auditing.

A `/health` endpoint may need unauthenticated probing from known infrastructure, but **it must never become an admin API or leak sensitive data**. "Non-public" must be tested from the corresponding network position, not assumed.

### 10.2. OpenAPI, Swagger UI, and Discovery Documentation

Documentation routes aid developers but also advertise schemas, methods, and admin URLs if published unintentionally. Still, **hiding docs is not an API security mechanism**. Ensure you:

- Separate public and internal documentation.
- Prevent frameworks from auto-publishing debug/admin paths under default settings.
- Authenticate internal documentation viewers as needed.
- Check doc generation so examples never leak real credentials.
- Diff specs against live routers to detect route/method drift.

### 10.3. GraphQL and RPC/gRPC

Attack surface is not limited to HTTP paths. A GraphQL API may expose **a single POST URL** backed by hundreds of resolvers/mutations; gRPC may expose few ports yet many service methods.

Inventory must therefore cover:

- GraphQL queries, mutations, subscriptions, field-level authorization, and depth/cost limits.
- gRPC methods, reflection endpoints, authentication, and method-level authorization.
- WebSocket handshakes, subscription types, message actions, and authorization on reconnect.
- Internal/legacy RPC methods accidentally exposed via gateways.

Collapsing ten URLs into one GraphQL URL **does not reduce attack surface** if all resolvers remain open.

### 10.4. Webhooks, Callbacks, and Partner Integrations

Webhooks typically require a public receiving endpoint, yet must:

- Allow only contracted methods (usually `POST` per provider).
- Verify signatures, shared secrets, or agreed mechanisms; check timestamp/event ID validity where supported.
- Enforce replay protection and idempotency.
- Validate payloads, enforce size and rate limits; never trust `status=paid` solely from a self-declared body.
- Never treat CORS, caller hostname, or trace headers as authorization evidence.
- If legacy callbacks must be retained, set expiration dates and test compatibility.

Do not block a partner webhook purely to "reduce methods" before confirming contracts; equally, do not open `GET`, `PUT`, and `DELETE` just to avoid integration errors.

## 11. Reducing Endpoints by Function Without Creating Over-Privileged APIs

### 11.1. Three Types of Disposition

For excess routes in the case study, choose among:

- **Remove:** delete routes with no valid function (e.g., `/debug/routes` in production).
- **Restrict:** keep functionality, change boundary and permissions (e.g., reindex restricted to internal operations workloads).
- **Replace/deprecate:** replace legacy protocols with explicit contracts (e.g., replace side-effecting GET export with POST job creation).

Sometimes **merging** equivalent routes lowers operational overhead and policy omissions, provided each underlying action remains strictly controlled.

### 11.2. Anti-Pattern: One Endpoint That Executes Everything

```http
POST /v1/actions HTTP/1.1
Content-Type: application/json

{"operation":"delete_order","tenant":"tenant_B","id":"ord_17"}
```

Even with a single URL, the backend retains order deletion capability and authorization may hinge on a client-controlled `operation` field. When a coarse rule checking "can call POST /actions" replaces checking `order:delete` on the specific order, risk escalates.

Good design **preserves the ability to distinguish and enforce every action**, whether via separate REST routes, RPC methods, or a dispatcher with full authorization and input validation.

### 11.3. Verify Exposed Data on Every Endpoint Reduction

Replacing `GET /admin/users` with `GET /v1/users` can backfire if the new endpoint returns the same dataset under weaker protection. Reducing route count while widening data access is a failure.

Compare:

- Set of callers able to invoke it.
- Set of operations and resources reachable.
- Data fields readable or writable.
- Trust boundaries and secrets/workload identities.
- Blast radius if a low-privilege identity or dependency is compromised.

## 12. Proposed Architectural Plan for the Case Study

### 12.1. Post-Refactor Diagram

```mermaid
flowchart LR
    U["Web / Mobile"] --> PG["Public Gateway: allowlisted"]
    P["Partner"] --> WG["Partner Ingress: POST webhook"]
    PG --> A["Orders API: authn/authz"]
    WG --> V["Webhook Adapter: verify event"]
    A --> D[("Tenant-scoped DB access")]
    A --> J[("Authorized Job Store")]
    A --> Q[("Export Queue")]
    Q --> W["Export Worker: limited identity"]
    W --> J
    W --> D
    W --> S[("Private Object Storage")]
    O["Approved operators"] --> AG["Admin boundary"]
    AG --> M["Admin/Reindex API"]
    A --> T["Bounded audit"]
    W --> T
    M --> T
```

Desired design outcomes:

- Public gateway forwards only approved host/path/method combinations.
- Admin and reindex do not exist on public routes; they reside behind a protected admin path.
- Services continue authenticating and authorizing by resource/tenant on every sensitive request.
- Export jobs receive authoritative grants; workers never trust raw `role` or `tenant_id` in messages.
- Object storage defaults to private and file download rights are verified properly.
- Legacy `/v0` is retired after a compatibility and verification plan rather than merely deleted from docs.
- Telemetry suffices to detect blocked requests/methods without collecting excess tokens or sensitive payloads.

### 12.2. Disposition Decision Table

| Legacy Route/Method | Recommended Disposition | Mandatory Conditions |
| --- | --- | --- |
| `DELETE /v1/orders` (bulk) | Remove if business no longer needs it | Identify remaining clients/jobs; verify no alternate delete path |
| `PUT /v1/orders/{id}` | Deprecate if PATCH suffices | Check SDKs/mobile and full-update semantics |
| `GET /v1/orders/{id}/export` | Replace with POST job creation | Authorization, idempotency, job scope, no writes via GET |
| `/v0/orders` | Sunset after migration | Evidence clients migrated; zero tenant authz bypasses remain |
| `POST /internal/reindex` via public host | Restrict to admin/internal boundary | Workload auth, role/action, verify edge and direct service paths |
| `/debug/routes` | Remove from production | Confirm no mandatory diagnostic dependency |
| `/metrics` | Restrict | Collector identity, data minimization |
| `/docs`, `/openapi.json` | Public subset or restrict | Curated content, no internal contracts exposed |
| `GET /partner/webhook` | Remove if provider does not need it | Recheck provider contract; test replay and signatures |
| `GET /reports/{id}/download` | Keep with scoped download authorization | No public objects; TTL/scope aligned with data classification |

**Do not apply this table mechanically** to real systems. For instance, `PUT` has formal semantics and may be an active valid contract; remove it only with justification and a proper migration.

## 13. Testing Method Exposure via Matrix, Not Just Status Codes

### 13.1. Host × Route × Method × Actor Matrix

Testing can be organized across dimensions:

- **Boundary:** Internet, partner ingress, internal workload, admin network.
- **Identity:** anonymous, tenant A user, tenant B user, partner, low-privilege workload, approved operator.
- **Method:** GET, POST, PUT, PATCH, DELETE, HEAD, OPTIONS, and out-of-contract methods.
- **Route:** public business, legacy, admin, debug, webhook, download, undeclared routes.
- **Resource:** valid, cross-tenant, nonexistent, locked.
- **State:** normal, PDP timeout, expired token, mixed rollout, stale cache.

Examples:

| Boundary/Caller | Request | Expected Result |
| --- | --- | --- |
| Internet, valid user A | `GET /v1/orders/ord_A` | Allowed if actor is authorized on ord_A |
| Internet, user A | `GET /v1/orders/ord_B` | No tenant B data returned |
| Internet, user A | `DELETE /v1/orders` | No handler executes bulk delete |
| Internet, anonymous | `POST /internal/reindex` | Does not reach admin handler |
| Unapproved internal workload | `POST /internal/reindex` | Authz denies despite internal network access |
| Internet, user A | `POST /v1/orders/ord_A` with DELETE override | DELETE does not execute |
| Internet, anonymous | `GET /debug/routes` | No debug info leaked |
| Valid browser preflight | `OPTIONS /v1/orders` | Returns appropriate CORS headers only, no business execution |
| Internet | `HEAD /v1/orders/ord_A` | No unauthorized data/metadata leaked; no writes |
| Partner with valid proof | `POST /partner/webhook` | Processes verified event with idempotency |
| Partner missing signature | `POST /partner/webhook` | Rejected, payment status unchanged |
| Internet, user A | `GET /v1/exports/job_B/download` | Cannot download B's file |
| Internet | `GET /v0/orders` after sunset | Does not hit legacy handler or return private data |

Responses may be 401, 403, 404, 405, or another contracted error. **HTTP status codes alone are not proof.** Verify the handler did not run, DB did not change, no job was queued, no webhook fired, and no sensitive data leaked.

### 13.2. Router Declaration Test

TypeScript pseudocode:

```typescript
const publicRoutes = [
  { path: "/v1/orders", methods: ["GET", "POST"] },
  { path: "/v1/orders/:id", methods: ["GET", "PATCH"] },
  { path: "/v1/orders/:id/exports", methods: ["POST"] },
  { path: "/v1/exports/:jobId", methods: ["GET"] }
];

for (const route of publicRoutes) {
  for (const method of ["GET", "POST", "PUT", "PATCH", "DELETE"]) {
    const shouldExist = route.methods.includes(method);
    const actual = router.hasPublicRoute(method, route.path);
    assert(actual === shouldExist);
  }
}

// Add tests for legacy paths, wildcards, aliases,
// HEAD/OPTIONS, and framework method-override settings.
```

This is a **single-layer check**. It does not replace testing from the Internet (ingress) or testing with real runtime identities. If the router registers only valid routes while the gateway wildcard-forwards into another admin service, router tests can PASS while effective exposure remains broken.

### 13.3. Testing That Disallowed Actions Produce Zero Side Effects

```typescript
async function assertDeniedWithoutDelete() {
  const before = await testDb.snapshotOrder("ord_17");

  const result = await publicApi.request({
    method: "POST",
    path: "/v1/orders/ord_17",
    headers: { "x-http-method-override": "DELETE" },
    actor: tenantARegularUser
  });

  const after = await testDb.snapshotOrder("ord_17");

  assert(!result.authorizedToDelete);
  assert(after.equals(before));
  assert((await testAudit.findDeletionOf("ord_17")).length === 0);
}
```

Never use `result.status !== 200` as sole proof because a 403 can still be returned after a side effect already ran. Meanwhile, a denied request may validly emit a **denial audit event**, so tests must distinguish security audit logs from unauthorized business mutations.

### 13.4. Property-Based / Mutation Tests

Useful properties:

- Switching from a valid method to an unapproved method **must never grant extra execution capability**.
- Adding `X-Role: admin` headers or client method overrides **must never elevate privilege**.
- Adding a new route without a policy **must never make it public**.
- Changing self-declared `tenant_id` must never allow reading/writing another tenant's resources.
- Breaking gateway auth/PDP must never allow sensitive handlers to execute.
- Revoked permissions must never revive through legacy routes or out-of-bounds caches.

In a test environment, you can intentionally drop a method block rule, open a wildcard, add an alias, or disable a tenant filter. If the test suite fails to catch the change, security-invariant coverage is insufficient. Never push control-weakening mutations into production.

## 14. Verification from Different Network Vantage Points

### 14.1. Static Config Differs from Effective Exposure

A route removed from a gateway file may still remain reachable via:

- A second load balancer or legacy DNS/hostname.
- An un-updated reverse proxy or URL rewrite rule.
- Direct service IPs/ports still exposed publicly.
- Another cluster/namespace ingress.
- Unintentionally exposed sidecars or admin ports.
- CDN/edge caches still serving stale content.
- Health/debug endpoints auto-registered by frameworks.

Therefore, perform **reachability verification** at actual boundaries, not only in-process unit tests.

### 14.2. A Safe Verification Procedure

1. Use staging/test environments or explicitly authorized targets.
2. Enumerate owned hosts, ingresses, listeners, public DNS records, and backend ports.
3. Test routes/methods per approved suite; avoid destructive out-of-scope operations or unisolated tests.
4. Compare reachability from Internet/partner boundaries against internal services/workloads.
5. Verify negative behavior using test resources and low-privilege identities.
6. Record results with timestamps, artifact/config versions, source boundaries, and operator identity.
7. Remediate discrepancies and re-verify before ramping traffic.

Do not interpret network timeouts as definitive proof of "not exposed": timeouts can be transient or caused by rate limits, DNS, or tester network paths. Combine configuration inspection with connectivity testing from the proper boundary.

## 15. Client Compatibility, Deprecation, and Rollout Risk

### 15.1. Do Not Delete Active Routes Without a Plan

A dangerous endpoint actively breaking core invariants may need emergency closure. However, for routes that are merely redundant and not observed under abuse, establish a roadmap:

1. Identify contracts, owners, client cohorts, and representative usage frequency.
2. Publish replacement APIs/methods and migration guides.
3. Tighten privileges immediately on the legacy route if overly broad during the support window.
4. Track traffic and errors across old/new versions using minimized telemetry.
5. Set an end-of-support date per product/partner policy.
6. Remove the route at both gateway **and backend**, update network rules, and test.
7. Verify post-sunset that no alias or fallback revives the old path.

Never use "compatibility" to justify leaving `/v0` **without tenant authorization** indefinitely. Apply minimal patching or disable paths that fail invariants.

### 15.2. Mixed-Version States

During rolling deployments:

- New gateway enforces allowlist, while old backend still exposes `DELETE`.
- One older deployment region retains a wildcard gateway rule.
- Older mobile clients send `PUT` while new services accept only `PATCH`.
- Older workers read queue messages under schemas allowing broad exports.
- Caches hold responses from legacy APIs containing extra fields.
- Feature flags hide UI elements while the route remains directly callable.

Testing only "new gateway + new service" does not prove safety across mixed-version windows. Designs require support matrices and rollout sequencing that **do not open privilege windows**.

### 15.3. Canaries and Rollback

Signals to monitor:

- Requests hitting disallowed routes/methods by boundary, version, and caller category.
- Direct hits to protected routes, 401/403/404/405 counts, and audit outcomes.
- Legitimate client errors post-deprecation, timeouts, and abnormal retries.
- Anomalies in exports, file downloads, webhooks, and cross-tenant access.
- Route inventory drift between runtime and approved contracts.

**Rollback is safe only when it does not reopen routes or privileges removed for breaking invariants.** If an old version carried an overly broad `DELETE /v1/orders`, never restore it as-is just to reduce client errors. Roll back partial features while retaining edge and service blocks, or roll forward with a safe compatible fix.

## 16. Fault Injection and Behavior When Infrastructure Fails

Exposed-method reductions must remain effective even when a control component degrades.

| Simulated Fault | Risk | Expected Outcome |
| --- | --- | --- |
| Invalid gateway policy file | Proxy defaults to forwarding all routes | Do not publish routes outside allowlist |
| Gateway/config reload failure | Some replicas run stale rules | Do not reopen methods violating invariants |
| Identity provider timeout | Service trusts header user ID | Deny private actions lacking valid identity |
| PDP timeout | Defaults to `allow` for availability | Do not execute sensitive actions |
| Framework upgrade registers wildcard | Unknown methods reach handlers | Negative tests catch it and block route |
| Storage ACL misconfiguration | Exported files become public | Do not broaden access; alert and gate rollout |
| Queue backlog/replay | Worker replays jobs or uses stale grants | Verify scope/idempotency; never produce unauthorized exports |
| DNS/ingress drift | Admin host becomes public | Reachability tests/monitoring detect it |
| Audit collector failure | Loss of admin action trail | Follow mandatory audit policy; never drop controls silently |
| Misconfigured CORS | Browser sees unintended origin/method | Fix CORS without treating it as sole authz layer |

**Failing securely** does not require the same HTTP status for every fault. What matters is that **missing trustworthy decisions never become unauthorized actions**; where appropriate, pause features, return controlled errors, or park work in pending states.

## 17. Evidence and Audit of an Exposure-Reduction Decision

### 17.1. Illustrative Short ADR

A decision may be recorded as:

```yaml
decision_id: API-SEC-012
title: "Reduce public routes and methods for Orders API"
status: accepted_with_conditions
owner: orders-platform
principles:
  - minimize_attack_surface
  - least_privilege
  - secure_defaults
  - defense_in_depth
  - fail_securely
invariants:
  - INV-PUBLISH
  - INV-METHOD
  - INV-AUTHZ
  - INV-TENANT
chosen_design:
  public_method_allowlist: true
  admin_host_isolated: true
  direct_service_public_access: false
  legacy_v0_sunset_required: true
verification:
  - effective_route_inventory
  - negative_method_matrix
  - cross_tenant_tests
  - gateway_failover_tests
  - mixed_version_tests
release_gates:
  - no_unapproved_public_admin_route
  - no_disallowed_method_side_effect
  - approved_legacy_migration
```

This is a learning record, not a mandatory schema. In practice, link to evidence, policy versions, commits/configs, test results, approved exceptions, and reviewing owners.

### 17.2. What Should Audits Record?

For critical operations, record enough to distinguish:

- **Verified** actor/tenant, workload, and receiving boundary.
- **Effective** host/path template/method after normalization/override (if supported).
- Action/resource and `allow`/`deny`/`not_applicable`/`error` outcome.
- Policy/router version, timestamp, request/job correlation ID.
- **Actual outcome:** did the handler run, was a job created, was a file issued?

Never record raw access tokens, cookies, sensitive bodies, or user IDs in unnecessary metric labels. A `DELETE` request receiving 403 while the database still mutates is an enforcement failure, even if "rejection rate" metrics look healthy.

### 17.3. Minimum Evidence Before Finalizing a Decision

| Evidence | Required Content |
| --- | --- |
| Baseline inventory | Host, path, method, route source, caller groups, owner |
| Desired exposure | Approved public/partner/internal/admin list |
| Effective runtime check | Reachability from target boundaries, version, and timestamp |
| Authorization tests | Actor/action/resource/tenant, negative tests |
| Side-effect tests | No unauthorized DB writes, jobs, objects, or outbound calls |
| Failure tests | Policy timeouts, gateway reloads, stale caches, network drift |
| Migration compatibility | Old/new clients, canaries and sunset, mixed-version states |
| Monitoring and runbook | Alerts on new routes/denied methods, emergency shutoff procedures |
| Residual risk | Exception bounds, owner, review date, and sign-off |

## 18. Scenario Exercise and Reference Solution

### 18.1. Problem Statement

A multi-tenant SaaS API has the following traits:

1. `GET /v1/orders/{id}` checks tenant permissions; `GET /v0/orders/{id}` checks only whether the user is logged in.
2. The router enables `GET` and `DELETE` on `/v1/orders`, though official clients need only `GET`.
3. `POST /internal/reindex` sits on the same public host; middleware restricts it only via an IP header.
4. The gateway allows only `POST` on `/partner/webhook`, but the backend accepts `GET` and `PUT`.
5. The API initiates exports via `GET`, the worker holds DB privileges to read all tenants, and files sit on long-lived shared URLs.
6. Developers merely hid admin/debug items in the frontend and stripped them from Swagger.
7. During a new release, one region still runs an old wildcard gateway.
8. On policy engine timeout, the application uses `allowCached || true` to "prevent downtime."

**Tasks:**

- Identify at least six exposed surfaces or bypass paths.
- Write three testable security invariants.
- Build a host/path/method inventory and disposition table.
- Propose a rollout sequence accounting for legacy clients and multi-region gateways.
- Specify negative tests for method overrides, tenant isolation, admin routes, worker/export, and PDP timeouts.
- Define rollout stop conditions and how to handle situations where rolling back to an old version is unsafe.

### 18.2. Analysis Guide

**Notable surfaces:**

- `/v0/orders/{id}` skips tenant checks.
- `DELETE /v1/orders` exists outside the business contract.
- `/internal/reindex` is reachable from the Internet.
- Backend methods are broader than the gateway allowlist, creating risk whenever direct/bypass paths exist.
- `GET` export produces side effects.
- Worker holds overly broad credentials, and file URLs live too long without strict scoping.
- UI/Swagger hide routes while handlers remain live.
- Regional wildcard gateway and `allowCached || true` fallback open access during failures.

**Example invariants:**

1. Only approved host/path/method combinations can travel from public boundaries to handlers; other routes/methods produce no side effects.
2. Every order and export operation on private data requires valid actor/action/resource/tenant authorization, including across v0, caches, workers, and file downloads.
3. Policy, identity, or route-config failures never expose admin/debug paths publicly or turn private operations into allow.

**Rollout plan:**

1. Isolate and immediately fix severe invariant-breaking paths, including v0's missing tenant check and fail-open fallbacks; do not wait for sunset when vulnerabilities exist.
2. Build effective route/method inventories across all regions, hosts, and services; block direct public access to backends.
3. Enforce explicit allowlists at gateways and services; verify method overrides and GET/HEAD/OPTIONS semantics.
4. Move admin/reindex to an administrative boundary with workload/user authorization; strip debug routes from production.
5. Replace GET export with authorized, idempotent POST job creation; workers use narrow grants/scopes and private storage.
6. Update client contracts, monitor v0 usage, establish sunset schedules, and test mixed-version states.
7. Verify reachability and negative side effects prior to canary, monitoring per-region anomalies; never ramp traffic while a region still runs wildcards.
8. Retire legacy paths only after confirming zero legitimate dependencies and zero remaining bypasses.

**Stop conditions:** public admin/debug reachability discovered, uncontracted `DELETE` still executes, cross-tenant data access occurs, exports run during PDP timeouts, or legacy gateway regions allow off-allowlist access. If legacy code violates invariants, never roll back as-is; disable risky features or roll forward with a protective fix.

### 18.3. Takeaways

"Fewer endpoints" is not always the right outcome. Success is measured by **the inability to execute unauthorized actions along any path**, alongside acceptable operability and compatibility. Only when negative tests and runtime verification pass does closing routes deliver trustworthy attack-surface reduction.

## 19. Pre-Deployment Review Checklist

- [ ] Inventory exists covering host, listener, path, method, version, caller, data, side effects, and owner.
- [ ] OpenAPI/router/gateway/mesh/network specs are reconciled against runtime reachability in every region/environment.
- [ ] Only necessary, approved routes/methods are public; internal/admin/debug/metrics/docs are classified separately.
- [ ] Public routers/gateways default to deny when route/method policies are missing; new routes never auto-publish.
- [ ] Framework aliases, wildcards, rewrites, old versions, trailing slashes, method overrides, and direct service paths are evaluated.
- [ ] Actual methods match business semantics; GET/HEAD produce no out-of-contract sensitive side effects.
- [ ] OPTIONS/CORS preflight is handled properly and never treated as an authorization substitute.
- [ ] Endpoints are not merely hidden in frontend/Swagger or guarded only by `internal` in path names.
- [ ] Every private operation verifies workload/actor, action, resource, tenant, and state at enforcement.
- [ ] Service and data/storage layers restrict privileges when an edge layer is bypassed.
- [ ] GraphQL, gRPC, WebSockets, and webhooks are evaluated by actual operations/methods, not just URLs.
- [ ] File downloads, export workers, caches, and queues create no out-of-scope data read paths.
- [ ] Disallowed routes/methods are tested from public/partner/internal boundaries with appropriate identities.
- [ ] Negative tests verify zero side effects on denied requests, not just 4xx statuses.
- [ ] Fault injection for gateway configs, identity/PDP, caches, and storage produces no fallback allow.
- [ ] Deprecation plan, owner, client migration, and sunset timeline exist for legacy APIs.
- [ ] Contract tests cover old–new gateway/service versions, canaries, and multi-region deployments.
- [ ] Rollbacks never restore routes/methods removed for breaking security invariants.
- [ ] Alerts and audits track new routes, blocked accesses, and sensitive events without leaking tokens/PII.
- [ ] Architectural decisions, evidence, exceptions, residual risks, and approvers are documented.

## 20. Conclusion

**Reducing exposed endpoints and methods** is an architectural decision to narrow **what can genuinely be reached and executed**, rather than merely deleting URLs from documentation or hiding UI buttons. A secure API publishes only required host/path/method combinations, enforces effective methods, rejects unauthorized operations, and protects direct calls, caches, queues, workers, storage, and legacy versions alike.

Within *Secure Design Principles*, sustainable practice begins with **trust boundaries and security invariants**, builds inventories across both config and runtime, justifies every remove/restrict/replace decision, enforces **least privilege, deny by default, defense in depth, and fail securely**, and validates everything through negative test matrices, side-effect checks, fault injection, and guarded rollouts. When that process is verified and documented, systems shrink attack surface while preserving essential business capabilities.
