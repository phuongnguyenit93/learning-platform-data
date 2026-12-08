# Synchronizing routes, methods, and policies

Both the API gateway and the backend participate in deciding where a request goes and what it is allowed to do. The gateway typically routes by host, path, HTTP method, version, or headers; the backend continues processing business logic and accessing data. If the two layers interpret requests or apply policies differently, a request could be checked as a low-risk operation at the gateway yet executed as a sensitive operation at the backend.

For example, the gateway allows only `GET /api/orders/**` with a read scope, while the backend supports `DELETE` on the same path. If the gateway matches rules by path without considering the method, or a proxy translates the method before the backend handles it, a delete request could slip past an inadequate control layer. Similarly, the gateway might inspect `/api/v1` while rewriting the path to a v2 handler with different policies.

Synchronizing routes, methods, and policies means every layer shares the same request normalization, identifies the same route and action, interprets propagated identity/permissions identically, and enforces aligned security decisions. The gateway forms an edge defense; the backend must still check permissions where business logic executes.

## 1. Why can routes and policies drift apart?

A request passes through multiple components before reaching business code:

```mermaid
flowchart LR
    C[Client] --> E[CDN / WAF]
    E --> G[API Gateway]
    G --> P[Reverse Proxy / Ingress]
    P --> A[Backend Router]
    A --> S[Service / Policy]
    S --> D[(Database / Downstream)]
```

Each component may parse, rewrite, or enrich request metadata. Small differences can create inconsistent security boundaries:

- The gateway matches the path before decoding, while the backend decodes or normalizes again.
- The gateway checks the path while ignoring the HTTP method.
- The gateway permits `POST`, while the backend honors a method override turning it into `DELETE`.
- The gateway routes by a different version/header than the version the backend actually invokes.
- The gateway authenticates the token yet forwards client-supplied identity headers.
- The gateway strips or modifies headers significant to request signatures.
- The gateway exposes a new route before the backend has policies, or the backend opens a new endpoint missing a corresponding gateway rule.
- An internal call path reaches the backend directly and bypasses the gateway.

These bugs often emerge when routes and policies are configured independently across repositories or operations teams. They must be managed as a single shared contract.

## 2. Identifying a request with a consistent attribute set

To stay synchronized, layers must agree on the attributes defining a request:

| Component | Question to align | Example |
|---|---|---|
| Host / authority | Which API is the request targeting? | `api.example.test` |
| HTTP method | Which HTTP action is requested? | `GET`, `PATCH`, `DELETE` |
| Normalized path | Which resource or route is being called? | `/api/orders/ORD-42` |
| API version | Which contract applies? | `v2` |
| Content type | In what format is the body parsed? | `application/json` |
| Identity | Which user or client is authenticated? | User principal or workload identity |
| Permission / scope | Which action is the caller permitted to perform? | `orders:cancel` |
| Tenant / resource scope | Which data scope is permitted? | `tenant-42` |
| Policy version | Which rule set decided allow/deny? | `orders-policy-17` |

Not every layer needs to know every attribute. However, any layer routing traffic or making security decisions must use identical definitions for the relevant attributes. For example, the gateway may check coarse-grained scopes; the backend still checks ownership and order state.

## 3. Managing route inventory and a shared contract

Maintain a route inventory with explicit owners and action descriptions. The inventory should capture at least:

- Target service/backend and responsible owner.
- Host, base path, route template, and API version.
- Supported HTTP methods.
- Authentication requirements and accepted principal types.
- Required functional scopes/permissions.
- Rate limit, quota, body size, and timeout policies.
- CORS rules, allowed content types, and allowed headers.
- Backend object/property authorization requirements.
- Lifecycle status: active, deprecated, or disabled.

Example route inventory:

| Route | Method | Gateway policy | Backend policy |
|---|---|---|---|
| `/api/v2/orders` | `GET` | Valid token, `orders:read`, read rate limit | Tenant scope, filter by data permissions |
| `/api/v2/orders` | `POST` | Valid token, `orders:create`, order creation quota | Validate product, tenant, pricing, and state |
| `/api/v2/orders/{id}` | `GET` | Valid token, `orders:read` | Object authorization and output filtering |
| `/api/v2/orders/{id}` | `PATCH` | Valid token, `orders:update`, body limit | Property authorization, state validation, transaction |
| `/api/v2/orders/{id}/cancel` | `POST` | Valid token, `orders:cancel`, anti-abuse | Owner/role, cancellable state, idempotency |

Gateway policies and backend policies do not need to duplicate each other completely. The gateway typically rejects missing tokens, scopes, or exceeded limits at the edge; the backend understands business data and decides object-specific permissions. The route inventory must clearly reflect each layer's responsibilities so no gaps remain.

### 3.1. A single source of truth for route metadata

If routes are declared in multiple places, establish a synchronization process or generate configurations from one reviewed source. OpenAPI specs, a route registry, or schema-validated declarative configs can describe paths, methods, versions, and security metadata.

Not every runtime policy has to be generated from OpenAPI. However, documentation, gateway configurations, and test matrices should be cross-checked automatically or during reviews to catch:

- Backend routes missing a gateway rule.
- Gateway routes pointing to nonexistent handlers.
- Methods permitted by the gateway that the backend does not support.
- Sensitive methods missing dedicated permissions.
- New routes lacking an owner or policy.
- Legacy API versions still active unexpectedly.

## 4. Synchronizing method and path matching

The gateway must match pairs of method and route template, not merely check URL prefixes. For instance, read permissions must not implicitly allow updates or deletes.

An illustrative policy:

```yaml
routes:
  - id: orders-read
    path: /api/v2/orders/**
    methods: [GET, HEAD]
    requiredScopes: [orders:read]
    upstream: orders-service

  - id: orders-update
    path: /api/v2/orders/**
    methods: [PATCH]
    requiredScopes: [orders:update]
    upstream: orders-service

  - id: orders-cancel
    path: /api/v2/orders/*/cancel
    methods: [POST]
    requiredScopes: [orders:cancel]
    upstream: orders-service
```

This is an illustrative configuration, not syntax applicable to every gateway. Check wildcard semantics, path parameters, rule ordering, and how `HEAD` or `OPTIONS` are handled in your actual product.

### 4.1. Avoid ambiguous prefixes

A `/api/admin` rule can match `/api/administrator` if the matcher checks plain string prefixes. A `/api/v1` rule can inadvertently match `/api/v10`. Use segment- or template-based matchers and test visually similar paths.

Do not rely on generic rule ordering if a wildcard rule might shadow a specific rule first. Define precedence explicitly and write tests confirming the exact route selected.

### 4.2. Normalize paths once and consistently

Layers must agree on how to handle:

- Percent encoding such as `%2F`, `%2E`, and double encoding `%252E`.
- Dot segments `.` and `..`.
- Repeated slashes, trailing slashes, and backslashes.
- Unicode normalization and equivalent characters.
- Matrix/path parameters if supported by the framework.
- Path case sensitivity.
- Whether query strings affect routing.

For instance, the gateway evaluates `/api/orders/%2e%2e/admin` as an undecoded string, while the backend decodes it into `/api/admin`. The gateway and backend then disagree on which route is being invoked.

Pick an explicit canonicalization rule, apply it before route matching, and never decode multiple times. Reject requests with ambiguous paths or invalid encodings instead of guessing. If the gateway rewrites paths, record both the original path and effective upstream path in configuration; the backend should not reinterpret paths under different rules.

## 5. Synchronizing HTTP methods and method overrides

Some frameworks support method overrides via headers or form fields, such as `X-HTTP-Method-Override` or `_method`. If the gateway inspects the original `POST` method while the backend translates it to `DELETE`, edge authorization may no longer fit.

Example request to test:

```http
POST /api/v2/orders/ORD-42 HTTP/1.1
X-HTTP-Method-Override: DELETE
Authorization: Bearer <token>
```

Principles:

- Disable method overrides if there is no compatibility requirement.
- If supported, normalize the effective method before gateway authorization.
- Gateway and backend must use the exact same effective method.
- Reject duplicate override headers, multi-valued overrides, or methods outside an allowlist.
- Never allow clients to alter the method after policy evaluation.
- Log both original and effective methods for investigation without logging credentials.

Similarly, check rarely used methods like `TRACE`, `CONNECT`, or custom methods. If the API does not support them, disable them at the gateway, proxy, and application server.

## 6. Synchronizing versions and content negotiation

Versions may reside in the path, headers, or media types. If multiple sources coexist, the gateway and backend must resolve the same version.

Example ambiguous request:

```http
GET /api/v1/orders/ORD-42 HTTP/1.1
X-API-Version: 2
Accept: application/vnd.example.orders.v3+json
```

If the gateway selects v1 while the backend picks v3 from `Accept`, the request passes under a policy mismatched with the executing contract.

Recommendations:

- Choose a single official version source per API surface.
- If multiple sources are supported, define precedence and reject conflicting signals.
- Never fall back silently to another version when the version is missing or unsupported.
- Align `Accept` and `Content-Type` with the selected schema/handler.
- Log the normalized version in logs/traces and metrics.
- Ensure all active versions enforce policies commensurate with their risk.

The gateway must not downgrade versions silently to "rescue" a request if doing so alters validation or authorization. The backend should verify that the forwarded version matches the selected route.

## 7. Propagating identities and trusted headers

The gateway may authenticate access tokens and pass identity details to the backend. This is a critical trust boundary: the backend must trust only headers created by the gateway after the gateway stripped client-supplied values with the same names.

Internal headers might include:

```http
X-Authenticated-Subject: user-123
X-Authenticated-Client: partner-17
X-Authenticated-Tenant: tenant-42
X-Granted-Scopes: orders:read orders:update
X-Request-Id: req-7f3a
```

These names are illustrative only. Never let clients send these headers directly and have the backend treat them as authenticated identities.

### 7.1. Strip and regenerate trusted headers

At the gateway:

1. Remove all internal identity headers a client might supply.
2. Authenticate the token or workload credential.
3. Derive principal, audience, tenant, and scopes from verified data.
4. Generate internal headers per a fixed schema—or better, propagate tokens/identity contexts via a protected mechanism.
5. Forward requests to the backend over an internal channel with service-to-service authentication.

The backend should accept traffic only from authorized gateways or workloads, using network policies and mTLS/service identities where appropriate. If the backend is reachable directly, never trust identity headers merely because their names begin with `X-Internal-`.

### 7.2. Never turn scopes into object-level permissions

The gateway can verify `orders:read`, yet the backend still needs to verify the caller is allowed to read the specific order, tenant, and properties. Scopes represent broad functional permissions; they do not prove ownership of individual records.

Avoid passing an unsigned or unprotected `X-Granted-Scopes` string across the network and having the backend trust it blindly. Use short-lived internal tokens with dedicated audiences, mTLS identities, or integrity-protected contexts. Whichever method is chosen, clearly define who can issue and who can verify the context.

## 8. Synchronizing authorization policies between gateway and backend

Do not attempt to place all business authorization inside the gateway. The gateway generally lacks data on owners, workflow states, sharing relationships, or property-level permissions.

Responsibilities can be divided as follows:

| Layer | Appropriate controls | Examples |
|---|---|---|
| CDN/WAF | Block common malicious traffic, limit connections | IP reputation, request size, protocol anomalies |
| API gateway | Preliminary authentication, route/method allowlists, coarse scopes, quotas/rate limits | Reject callers missing `orders:cancel` |
| Backend service | Object/property authorization and business rules | Only cancel orders owned by the tenant and in a cancellable state |
| Database | Integrity constraints and tenant scoping where appropriate | Row-level security, foreign keys, conditional updates |

The gateway and backend can both verify certain critical permissions for defense in depth. However, they must agree on the policy source and denial behavior. If the gateway allows a request yet the backend denies it, the request must fail. If the gateway denies early, the backend must execute no side effects.

### 8.1. Deny-by-default at both layers

New routes lacking a gateway policy must not become public automatically. New endpoints lacking backend authorization must not become permitted merely because a request passed through the gateway.

Default settings:

- The gateway denies undeclared routes/methods.
- The backend requires authentication and permissions for all business endpoints.
- Unknown scopes, unknown routes, and unknown versions must never default to allow.
- If the policy store or authorization service is unavailable, behavior must follow the endpoint's defined fail-closed policy.
- Health check or public endpoints must be explicitly declared and restrict returned data.

Never use a `permitAll` or `allow *` rule as a shortcut for unknown routes. For endpoints with special availability needs, fallbacks must be explicitly designed and risk-assessed.

## 9. Synchronizing validation, body limits, and content types

The gateway typically enforces limits on request sizes, content types, and certain headers before forwarding. The backend must still validate schemas and business data because internal call paths may exist or gateway configs may change.

Items to align:

- Body size limits, header size limits, header counts, and timeouts.
- Supported `Content-Type` and media types.
- Handling of duplicate headers and duplicate query parameters.
- Path/query normalization and character encoding.
- Schema versions, unknown fields, and enum handling.
- Multipart boundaries, file sizes, and filenames.
- Compression/decompression and post-decompression size limits.
- Request signature/canonicalization rules if used.

In particular, limits must apply both before and after decompression to prevent decompression bombs. The gateway and backend must not rely on differing parsers where one layer validates the first value while the other consumes the last value.

## 10. Rate limits and quotas aligned to the same route identity

The gateway is a convenient place to apply rate limits because it observes centralized traffic. However, limit keys must rely on verified identities and actual operations rather than raw paths or IPs alone.

Combine:

- IP rate limits for edge abuse protection.
- Client/API key or user principal rate limits.
- Tenant/project quotas.
- Per-route and per-method limits, since listing via `GET` differs in cost from exporting via `POST`.
- Concurrency limits for resource-intensive operations.
- Limits by body size or resource count in batches.

If the gateway routes `/api/v2/orders/{id}/cancel` while the backend logs the route template `/orders/{id}/cancel`, both layers need a canonical route identity so metrics and quotas are not split into unintended buckets. Avoid using raw paths containing IDs as metric labels if that causes high cardinality.

The backend must also enforce business resource limits because routes may be invoked by workers or internal services bypassing the gateway. When both gateway and backend enforce limits, avoid inadvertently double-counting quotas.

## 11. CORS, OPTIONS, and preflight

The gateway frequently handles CORS or injects CORS response headers. The backend may also have a CORS configuration. Conflicting configs can break valid requests or accidentally broaden allowed origins.

Designate a single authoritative place for CORS and ensure:

- Explicit origin allowlists; never reflect arbitrary origins.
- Permit only required methods and request headers.
- Never combine wildcard origins with credentials improperly.
- Preflight `OPTIONS` is never interpreted as authorization to execute the method.
- Actual requests still pass through authentication and authorization.
- Gateway and backend never return conflicting CORS headers.

If the gateway handles preflight before routing to the backend, write tests verifying that actual `DELETE` requests are still checked by the backend for `orders:cancel`.

## 12. Preserving request signatures across proxies

Some APIs use HMAC or HTTP Message Signatures to verify requests. The gateway may alter paths, queries, headers, encoding, or bodies before the backend verifies the signature. Differing canonicalization can invalidate signatures or cause requests to be interpreted differently.

Rules to align:

- Define which layer verifies the signature: gateway or backend.
- Specify the exact bytes or canonical components signed.
- Do not rewrite signed components after verification unless an explicit re-signing workflow exists.
- If the gateway verifies and forwards context, the backend needs a way to verify that context came from a trusted gateway.
- Do not forward sensitive signatures/headers to unintended origins outside the contract.
- Timestamps, nonces, and replay stores must share scope across multiple processing instances.

Never let the gateway verify a signature on the raw path while the backend routes on a differently decoded path. If rewriting is needed, verify at the backend against the final representation or wrap in a protected internal envelope recording both original and effective requests.

## 13. Deploying policy changes safely

Routes and policies often evolve independently of backend code. A flawed gateway change can block legitimate traffic or expose sensitive routes. Manage policies as code:

1. Review route, method, upstream, and permission changes together.
2. Validate configs with gateway schemas/linters.
3. Test route matching against valid paths/methods and anomalous variants.
4. Reconcile the route inventory with actual backend endpoints.
5. Run authorization regression tests across both gateway and backend.
6. Deploy canary or phased traffic rollouts where supported by the platform.
7. Watch `401`/`403`/`404`/`405`/`429`, route misses, and upstream errors.
8. Maintain clear rollback procedures and versioned configurations.

Never edit production policies manually without audit trails and versioning. For emergency patches mitigating a vulnerability, document the rationale, approver, impact scope, and plan to reconcile configuration afterward.

### 13.1. Checking drift between gateway and backend

Automated checks can reconcile:

- Routes/methods in OpenAPI or the route inventory.
- Routes/methods published by the gateway.
- Route mappings to upstream services.
- Permissions declared in policies.
- Backend annotations or service guards.
- Existing test cases.

The goal is catching endpoints missing policies or gateway routes targeting unintended handlers. Config comparison alone does not prove full runtime correctness, yet it detects drift early before deployment.

## 14. Route, method, and policy test matrix

Tests must traverse both the gateway path and the backend path in test environments. Use separate tokens/fixtures per permission, restorable test resources, and verify side effects afterward.

| Scenario | Outcome to verify |
|---|---|
| Valid route and method, matching scope | Gateway routes to correct upstream; backend still enforces object/business rules |
| Valid path, method lacks permission | Denied; no side effects |
| Unsupported method | `405` or contract response; no misrouting |
| Path prefix closely resembling sensitive route | Does not match the wrong handler |
| Encoded slash/dot segment or double encoding | Gateway/backend normalize identically or reject |
| Method override from POST to DELETE | Cannot alter method after authorization |
| Conflicting path version and header version | Request rejected per policy |
| Unknown version | Does not fall back to default upstream |
| Client sends forged `X-Authenticated-Subject` | Gateway strips it; backend ignores client-supplied values |
| Direct backend call | Network/service identity or backend auth blocks gateway bypass |
| Gateway permits, backend lacks object permission | Backend denies and writes no data |
| Backend adds new route not declared in gateway | Not exposed unexpectedly; drift detected |
| Gateway has route pointing to nonexistent handler | Deployment/tests catch upstream route mismatch |
| Duplicate headers/query parameters | Layers handle consistently or reject |
| CORS preflight permits DELETE, caller lacks scope | Actual `DELETE` request is still rejected |
| Signature across proxy/rewrite | Signature verified against the exact intended representation |
| Per-route/method rate limit | Buckets match principal, tenant, and action |
| Policy service outage | Does not fail open outside approved fallbacks |
| Route config rollback | Previous policy version restores consistently |

Run integration tests against a real gateway or equivalent environment, not merely mocked matchers. Test backends directly to confirm protection does not depend solely on the gateway. For write routes, inspect databases, events, and downstream calls to verify rejected requests create zero side effects.

## 15. Monitoring and auditing

Logs and traces should correlate requests across layers without leaking credentials. Useful metadata includes:

- Correlation ID or trace ID.
- Route ID and normalized route template.
- Original path and effective upstream path if rewritten, following safe logging policies.
- Original method and effective method if method normalization occurs.
- Selected API version.
- Gateway policy ID/version and allow/deny outcome.
- Backend service, authorization decision, and business error code.
- Log-safe principal/client ID and tenant.
- Upstream status, latency, and retry count.

Never log access tokens, API keys, cookies, or sensitive bodies. Avoid logging raw query strings if they might hold personal data or credentials.

Monitor signals:

- Spikes in 401/403 by route or client.
- Requests hitting nonexistent routes/methods.
- Calls using deprecated or disabled API versions.
- Unusual spikes in gateway-allow yet backend-deny ratios.
- Client-spoofed identity headers or duplicate headers.
- Path normalization/rewrite mismatches.
- Routes lacking an owner or policy version.
- Backend traffic bypassing the gateway outside approved internal flows.

## 16. Gateway and backend synchronization checklist

- [ ] A route inventory exists with owner, upstream, path, method, and API version.
- [ ] Gateway and backend share identical path normalization and route matching rules.
- [ ] Policies consider both method and path; unsupported methods are rejected.
- [ ] Method overrides are disabled or normalized prior to authorization.
- [ ] Versions are uniquely determined; conflicting signals and unknown versions are rejected.
- [ ] Client-sent identity headers are stripped before the gateway generates trusted context.
- [ ] Backends trust context only from authenticated gateways/workloads.
- [ ] Coarse gateway authorization does not replace backend object/property authorization.
- [ ] Every new route applies deny-by-default at both layers.
- [ ] Body size, content type, parser, and validation limits are aligned.
- [ ] Rate limits/quotas use matching route identities and principals.
- [ ] CORS/`OPTIONS` are never mistaken for authorization.
- [ ] Request signatures are never invalidated or semantically altered by proxy rewrites.
- [ ] Policies are versioned, reviewed, tested, canary-deployed, and rollback-ready.
- [ ] Tests cover drift, gateway bypass, direct backend access, and side effects.
- [ ] Logs/traces correlate across layers without leaking credentials or sensitive data.

## 17. Design principles

Treat routes, methods, versions, and policies as an end-to-end contract from the edge to business execution. The gateway must route accurately, authenticate or enforce appropriate scopes, cap resources, and reject undeclared routes. The backend must verify context comes from a trusted source, check permissions, tenants, objects, attributes, and state before creating side effects.

Normalize paths and methods once under shared rules; never let method overrides, version ambiguity, spoofed headers, or rewrites produce a different request than the one inspected. Manage route inventories and policies as code, test across both gateway and backend, and monitor drift post-deployment. **A request is secure only when every layer agrees on which route it calls, by which method, under which version, and which policy must be enforced.**
