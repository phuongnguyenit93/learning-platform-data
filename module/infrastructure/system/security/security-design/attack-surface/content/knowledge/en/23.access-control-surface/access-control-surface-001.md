# Unauthenticated route

An unauthenticated route is an HTTP/API route that can be called without proving identity via a session, access token, client certificate, or an equivalent authentication mechanism. Some routes need to be intentionally public, such as login pages, public documentation, catalog content, restricted health checks, or webhooks with their own signature verification mechanism. Risk arises when a route becomes anonymously accessible unintentionally, or when a route designed to be public returns data or performs actions beyond its approved purpose.

In an application's attack surface, a route is an interface point that can be called from a browser, mobile app, another service, webhook provider, bot, or the Internet. Every route needs to be classified by host, path, HTTP method, version, authentication requirement, authorization policy, returned data, and action impact. Merely looking at a URL or the fact that the UI does not display a link is not sufficient to conclude that a route is protected.

A route that does not require login still needs an explicit access policy. The system must define who is allowed to call it, how it can be called, what data is made public, what request rate is acceptable, and what actions are prohibited. An unauthenticated caller can be modeled as an anonymous principal with least privilege, rather than being treated as an internal user or trusted by default.

This lesson guides how to identify public routes and routes where authentication was accidentally bypassed; inventory routes at the gateway, reverse proxy, and application layers; distinguish authentication from authorization; design default-deny and a public route allowlist; handle object-level access, tenant isolation, caching, CORS, CSRF, and abuse; and test with requests lacking credentials within an approved scope.

## Learning objectives

After this lesson, you can:

- Explain the difference between an intentionally public route and a route exposed due to missing authentication.
- Build a route inventory by host, path, method, middleware, data, and owner.
- Trace requests across CDN, gateway, reverse proxy, and application router.
- Distinguish authentication, authorization, and object-level permission checks.
- Design a public route allowlist along with default-deny for remaining routes.
- Identify risks caused by middleware order, route precedence, and path normalization.
- Restrict the data and actions that an anonymous caller can access.
- Protect health checks, metrics, webhooks, file endpoints, and API documentation.
- Apply rate limiting, input validation, cache policy, CORS, and CSRF controls appropriately for the context.
- Test routes using requests with missing, invalid, expired, or insufficient credentials.
- Monitor anonymous access events and respond to route exposure.

## 1. Routes and the access surface

A route is a rule that maps a request to a specific handler or function. A route is typically identified by host, path, method, and sometimes by header, content type, version, or protocol.

Examples:

- GET /public/catalog: reads the public catalog.
- POST /auth/login: submits login credentials.
- GET /api/profile: reads the logged-in user's profile.
- DELETE /api/accounts/{id}: deletes an account according to granted permissions.
- GET /internal/metrics: reads internal metrics.
- POST /webhooks/payment: receives events from a payment provider.

These examples only illustrate route categories. Each application must decide which routes are public and which routes require a specific identity, scope, or policy.

### 1.1. Request path across layers

A request may pass through multiple components before reaching the handler:

~~~mermaid
flowchart LR
    C[Anonymous or authenticated client] --> E[CDN / WAF]
    E --> G[API gateway / ingress]
    G --> R[Reverse proxy]
    R --> M[Application middleware]
    M --> T[Route matching]
    T --> A[Authentication]
    A --> Z[Authorization and policy]
    Z --> H[Route handler]
    H --> D[Data and downstream services]
    L[Logs and monitoring] <-->|Events| G
    L <-->|Events| M
    L <-->|Events| H
~~~

One layer may perform authentication while another layer performs authorization. A gateway may block anonymous requests, yet the backend still needs protection if a direct access path exists. Conversely, a gateway may allow requests through to serve public routes while the application must ensure private routes remain protected.

### 1.2. Public does not mean uncontrolled

A public route may not require login, yet it still requires:

- Functional and data limitations.
- Input and output validation.
- Rate limiting and protection against resource exhaustion.
- Control over caching and response content.
- Signature or shared-secret verification for webhooks.
- CORS controls if browser clients need cross-origin access.
- Logging, monitoring, and alerting.
- Abuse handling and availability rules.

Do not infer that a route is safe simply because the returned data is called public. System structural information, metadata, object identifiers, stack traces, or internal state can be leaked through seemingly harmless responses.

## 2. Classifying routes by authentication requirements

Every route needs an approved access state. A reference classification model:

| Route type | Identity requirement | Examples | Primary controls |
|---|---|---|---|
| Public read | Not required | Catalog, public article | Data allowlist, rate limit, cache |
| Public action | No user session; may require separate proof | Login, password reset request | Anti-abuse, validation, token/challenge |
| Authenticated user | User identity | Profile, order history | Authentication and object-level authorization |
| Privileged/admin | Elevated role or permission | Admin console, user management | MFA, strong authorization, audit |
| Service-to-service | Workload identity | Internal API | mTLS/OIDC, audience, scope |
| Webhook | Provider identity/signature | Payment event | Signature, timestamp, replay protection |
| Operational/internal | Network + identity control | Metrics, diagnostics | Private network and explicit authorization |

### 2.1. Intentionally public routes

Public routes must be declared in the inventory and have an owner. Design documentation should record:

- Business purpose.
- Supported host/path/method.
- Data permitted to be returned.
- Accepted request body and query parameters.
- Whether side effects exist.
- Rate limits and quotas.
- Cache policy.
- Anti-abuse mechanisms.
- Owner, approver, and review date.
- Similar routes that must require authentication.

### 2.2. Unintentionally public routes

Common causes:

- A new route is added without attaching authentication middleware.
- Middleware applies only to a prefix, while the route lies outside that prefix.
- A router is mounted before the protective middleware.
- Another HTTP method such as POST, PUT, or DELETE lacks a corresponding policy.
- Gateway path rewriting causes the request to bypass the intended policy.
- Route aliases, legacy versions, or debug endpoints are overlooked.
- The framework allows a handler to inherit a public configuration from a parent router.
- An exception configuration is broader than intended.
- The backend is directly reachable, bypassing the gateway.
- A route path is changed without updating the legacy policy.

### 2.3. Anonymous principal

Callers without credentials can be modeled as an anonymous principal. This principal should have explicit and minimal permissions, such as only reading a public dataset or submitting a request to a restricted queue.

Do not assign anonymous callers to a user, member, or internal role. Do not let authorization logic interpret a missing identity as an allowed case. When a policy requires an identity and the request lacks a valid identity, the outcome must be deny.

## 3. Authentication and authorization

Authentication answers the question "who is the caller?". Authorization answers "what is this caller allowed to do on which resource?". These two steps are related but do not replace each other.

### 3.1. Authentication

A route requiring authentication may accept:

- A verified session cookie.
- A valid access token with the correct issuer, audience, expiry, and signature.
- A client certificate or workload identity.
- An organization-approved identity mechanism.

Checking a token solely based on whether the header exists is insufficient. Tokens with invalid signatures, expired timestamps, wrong audience, wrong issuer, or revoked status must be rejected.

### 3.2. Authorization

After authentication, permissions must be checked by action and resource:

- Role or permission.
- Tenant/organization membership.
- Ownership or delegated access.
- Scope and resource relationship.
- Business state.
- Policy by environment or sensitivity level.

A logged-in user does not automatically have permission to read every object. A route `GET /api/orders/{id}` must verify that the caller has permission for the exact requested order.

### 3.3. Do not substitute authentication for authorization

If a route only checks for a valid token and then returns an object by the ID in the URL, Broken Object Level Authorization (BOLA/IDOR) can occur. Similarly, an admin route could be accessed by a logged-in user who lacks the admin role.

Each handler needs to check permissions on the specific object or invoke a policy layer with full context. Do not rely on hard-to-guess IDs as a substitute for authorization.

## 4. Route inventory and access matrix

The inventory is the foundation for reviewing public routes, identity-requiring routes, and exceptions. It must be compiled from source code, API specifications, gateway configurations, and runtime observation.

### 4.1. Inventory fields

| Group | Fields to record |
|---|---|
| Identity | Route ID, service, owner, version |
| Matching | Host, path pattern, HTTP method, protocol |
| Entry point | CDN, gateway, ingress, proxy, direct backend |
| Middleware | Middleware chain, order, exception |
| Authentication | Required/optional/none, identity type |
| Authorization | Role, scope, tenant, object policy |
| Data | Request/response classification, fields |
| Side effect | Read, write, delete, external call |
| Abuse control | Rate, quota, payload limit, timeout |
| Cache | Cache key, TTL, private/public, vary |
| Browser controls | CORS, CSRF, cookie behavior |
| Observability | Audit event, metrics, alert |
| Lifecycle | Created, reviewed, deprecated, last tested |

Do not record access tokens, session cookies, or secrets in the inventory. Record only the identity type, secret reference, and policy identifier.

### 4.2. Access matrix

Reference matrix:

| Route | Anonymous | Authenticated user | Admin | Service identity |
|---|---:|---:|---:|---:|
| GET /public/catalog | Allow | Allow | Allow | Allow |
| POST /auth/login | Limited | Limited | Limited | Deny |
| GET /api/profile | Deny | Own profile | Policy-based | Deny |
| GET /api/orders/{id} | Deny | Own/authorized order | Policy-based | Service policy |
| DELETE /admin/users/{id} | Deny | Deny | Explicit permission | Deny |
| GET /internal/metrics | Deny | Deny | Restricted | Monitoring identity |
| POST /webhooks/payment | Signature required | Not applicable | Not applicable | Provider proof |

Allow, Deny, and Limited must be translated into testable policies in code or at the gateway. In particular, a webhook is not an anonymous route in the sense of trusting any request; it authenticates the event source using a signature or dedicated proof mechanism.

### 4.3. Route inventory must include methods

A single path can have multiple methods with different permissions. For example, `GET /api/documents/{id}` may require user ownership, whereas `DELETE` requires higher privileges. Do not record a single row for a path and assume all methods share the same policy.

Review HEAD, OPTIONS, PATCH, PUT, DELETE, and extended methods if supported by the framework. Verify how the framework handles undeclared methods.

## 5. Default-deny and public route allowlist

Secure design starts from every route requiring authentication except for explicitly declared public exceptions. Specific implementation details depend on the framework, but the principle is a clear, narrow, and testable policy.

### 5.1. Default-deny

- New routes require an identity by default.
- If a policy is not found, deny.
- Do not use a public wildcard for an entire prefix if only a few endpoints need to be public.
- Do not let child routes unexpectedly inherit a public state.
- Separate policies for each HTTP method.
- Separate user, admin, and service identities.
- Require review when a route is transitioned from private to public.

### 5.2. Public allowlist

An allowlist should explicitly specify the route ID, host, path, method, and reason for being public. Do not simply mark a prefix like `/api/*` as public, because doing so can accidentally expose handlers added later.

Reference policy example:

~~~yaml
routes:
  - id: public-catalog-read
    host: api.example.test
    path: /public/catalog
    methods:
      - GET
    access: anonymous
    data_classification: public
    rate_limit: catalog_read_policy
    cache: public_catalog_policy
    owner: commerce-api
    review_required: true

  - id: user-profile-read
    host: api.example.test
    path: /api/profile
    methods:
      - GET
    access: authenticated
    authorization: self_profile
    data_classification: personal
    cache: private_no_store
    owner: identity-api
~~~

This is reference metadata, not a universal schema for every gateway or framework. The policy must be translated into actual configuration and the results tested.

### 5.3. Router separation

Public and private routers can be separated for readability:

~~~text
registerPublicRoute("GET", "/public/catalog", catalogHandler)

registerProtectedGroup("/api", [
    authenticateRequest,
    requireAuthenticatedPrincipal,
    apiRouter
])

registerProtectedGroup("/admin", [
    authenticateRequest,
    requireAdminPermission,
    adminRouter
])
~~~

This example only illustrates the concept. You must verify the order in which the framework executes middleware and whether the router can be accessed through another mount point. Do not place a sensitive route inside a public router and rely on the handler remembering to check permissions.

## 6. Middleware order and route matching

Middleware consists of processing steps before or after the handler. Ordering errors can prevent authentication or authorization from running.

### 6.1. Reference processing order

A pipeline typically needs to:

1. Normalize the request according to consistent rules.
2. Verify host, protocol, and trusted proxy metadata.
3. Apply request size and connection limits.
4. Record correlation ID and non-sensitive security context.
5. Match route and method.
6. Authenticate identity if required by the route.
7. Check authorization and tenant/object policy.
8. Validate input and business invariants.
9. Execute the handler.
10. Apply response headers, cache policy, and audit.

The exact order varies by framework. What matters is not letting sensitive handlers execute before authentication/authorization, and not trusting client-supplied identity headers.

### 6.2. Route shadowing

Specific routes and wildcard routes can compete:

- /api/users/me
- /api/users/{id}
- /api/{resource}/{id}
- /{*path}

If a wildcard route is registered first or matches more broadly than expected, requests may reach a handler with a different policy. Review route precedence and test similar paths.

### 6.3. Prefixes and mount points

If middleware only protects `/api/private/*`, an alias such as `/private/api/*`, `/v1/*`, or a directly mounted route can bypass the policy. Maintain a single place defining route access and inspect all mount points.

## 7. Path normalization and proxy mismatch

Gateways, reverse proxies, and application frameworks may interpret paths differently. Inconsistencies can create bypass paths around authentication.

Forms to check:

- Double slashes or trailing slashes.
- Percent-encoding and multi-encoded characters.
- Dot segments and `..` segments.
- Backslashes in environments with differing handling.
- Case sensitivity.
- Unicode normalization.
- Path parameters or matrix parameters.
- Header overrides or rewrites.
- Duplicate headers and conflicting hosts.
- URL rewrites between gateway and backend.

Do not write different normalization rules at each layer. Choose a canonical form, apply it consistently, and reject ambiguous requests. Test both the path through the gateway and the direct backend access path if the backend is reachable.

### 7.1. Method override

Some frameworks or proxies support method override via a header or form field. If the gateway checks `GET` while the application converts the request into `DELETE`, policy can be bypassed. Disable method override if unnecessary, or ensure every layer checks the same effective method.

### 7.2. Header trust

Do not trust headers like `X-User`, `X-Role`, `X-Forwarded-For`, or `X-Original-URL` from Internet clients. Only accept headers overwritten by trusted proxies, strip client-sent values, and restrict sources permitted to connect directly to the backend.

## 8. Routes commonly requiring public access and associated risks

### 8.1. Login and account recovery

Login and password reset typically must allow unauthenticated requests, but require:

- Rate limiting by IP, account identifier, and appropriate device/risk signals.
- Responses that do not disclose whether an account exists.
- Challenges or anti-automation controls where needed.
- Random, single-use, expiring reset tokens.
- No logging of passwords, reset tokens, or OTPs.
- Limits on resend and verification attempts.
- Disallowing redirects to arbitrary URLs after login.
- Controls against session fixation and proper cookie flags.

### 8.2. Public content and catalog

Return only approved fields. Avoid serializing entire database objects and relying on the client to hide fields. Do not let public endpoints return internal ID mappings, emails, moderation states, supplier data, or unnecessary operational metadata.

### 8.3. Health checks

Separate liveness and readiness. Liveness usually returns only process status; readiness can reflect dependencies required to serve traffic. Do not expose connection strings, internal hostnames, detailed versions, dependency topology, or secrets in health responses.

Deep check endpoints should be restricted by network or identity. Do not let a public health route become an internal service reconnaissance tool.

### 8.4. Metrics and diagnostics

Metrics, profiling, debug, trace dumps, and admin diagnostics are usually not public routes. They can disclose hostnames, paths, tenant IDs, query patterns, feature flags, exceptions, or system information. Place them on a private network and require a monitoring identity or operational permissions.

### 8.5. Webhooks

Webhooks can accept requests without a user session but must verify the provider:

- Verify the signature over the raw request body according to provider instructions.
- Verify timestamps and limit clock skew.
- Use event IDs or idempotency to prevent replay.
- Limit payload size and content type.
- Process events asynchronously after verification.
- Do not rely on an IP allowlist as the sole control if the provider uses changing IP ranges.
- Do not execute side effects before signature verification completes.

## 9. Object-level authorization and data

An authenticated route can still leak data if permissions are not checked on the object. For public routes, avoid allowing anonymous callers to select internal objects by ID, slug, or query parameter.

### 9.1. BOLA/IDOR

Risk example:

`GET /api/invoices/10042` returns an invoice by ID without checking owner or tenant. An attacker can change the ID to read another invoice.

Mitigations:

- Derive tenant/user context from the verified identity.
- Query objects within the scope the caller is permitted to access.
- Enforce permissions on the server, not relying on the UI.
- Use a consistent policy service for read/write/delete.
- Avoid overly detailed response differentiation when an object does not exist or is unauthorized.
- Audit access to sensitive objects.

Random IDs reduce guessability but do not replace authorization.

### 9.2. Public object access

If an object needs to be shared publicly, use a dedicated share token with high entropy, specific scope, expiry, and revocation capability. The token must be protected from referrers, logs, and analytics. A public link should not expose the entire collection or related objects.

### 9.3. Tenant isolation

Do not take a tenant ID from the request body and trust it. Derive tenant context from the verified principal or validate membership. For public routes, do not let callers choose an internal tenant unless the use case is intentionally public and data is restricted.

## 10. Input validation and side effects

Public routes frequently receive input from untrusted sources. Validation must be performed on the server and tied to business rules.

Controls:

- Schema validation for path, query, headers, and body.
- Limits on length, element count, file size, and nesting depth.
- Strict data type parsing, rejecting ambiguous values.
- Parameterized queries and safe serialization.
- URL/destination validation to prevent SSRF.
- Restricting file types and actual content.
- Path traversal protection when accessing files.
- Validating redirect targets.
- Timeouts and concurrency limits.
- Idempotency for retryable operations.
- Preventing anonymous requests from triggering unbounded expensive tasks.

Do not treat input validation as a replacement for authentication. A schema-valid request can still be unauthorized.

## 11. Abuse control and resource limits

Public routes can be called automatically in high volume. Rate limits should be based on route type and consumed resources.

### 11.1. Limiting layers

- Requests per IP/network prefix where appropriate.
- Requests per account or normalized identifier.
- Token bucket or leaky bucket per endpoint.
- Concurrent request limits.
- Payload size and upload quotas.
- Maximum pagination and query complexity.
- Timeouts and downstream budgets.
- Queue depth and background job quotas.
- Login/reset attempt limits.
- CAPTCHA/challenge based on risk signals where appropriate.

Rate limiting solely by IP can impact users sharing NAT or be bypassed via multiple IPs. Combine multiple signals while avoiding collecting fingerprints beyond necessity and policy.

### 11.2. GraphQL and query endpoints

If a public route accepts arbitrary-complexity queries, limit depth, breadth, resolver cost, alias count, batch size, and timeout. Do not let anonymous callers query the entire graph or trigger N+1 queries causing resource exhaustion.

### 11.3. File and media endpoints

Limit file size, decompression ratio, image dimensions, page count, and processing time. Run file parsing inside isolated workers. Do not serve files from caller-controlled arbitrary paths.

## 12. CORS, CSRF, and cookies

CORS is a browser policy that determines which origin's JavaScript can read cross-origin responses. CORS is not authentication and does not block non-browser clients like curl, server-side scripts, or attackers sending direct HTTP requests.

### 12.1. CORS

- Allowlist only genuinely needed origins.
- Avoid wildcard origins when using credentials.
- Do not reflect arbitrary origins from requests.
- Restrict methods and headers.
- Inspect preflight OPTIONS handling.
- Do not include sensitive data in public responses just because CORS blocks other browsers.
- Ensure gateway and application enforce a consistent CORS policy.

### 12.2. CSRF

CSRF typically involves browsers automatically sending credentials such as cookies to another site. For state-changing routes using cookie sessions, apply appropriate CSRF tokens or mechanisms, `SameSite` cookies, and `Origin`/`Referer` checks per policy.

Public routes not using cookie auth can still be abused, though CSRF is not a substitute for rate limiting or authorization. For bearer tokens explicitly attached to headers by JavaScript, the threat model differs from automatically sent cookies.

### 12.3. Cookies

Session cookies need appropriate flags such as `Secure`, `HttpOnly`, and `SameSite` matching the application flow. Do not set session cookies on overly broad domains unnecessarily. Public routes should not inadvertently create or mutate session state in ways that enable session fixation.

## 13. Caching and response behavior

Caches can store public or private responses. A route mistakenly marked public can cause personal data to be cached and served to other callers.

Determine:

- Does the response depend on identity/cookies?
- Does the cache key include necessary query parameters/headers?
- Is a shared CDN cache used?
- What are the TTL and stale behaviors?
- Is `Vary` configured properly?
- Can errors or sensitive redirects be cached?
- Is cache purged when data changes?
- Does the response contain tokens or personal data?

For user-specific data, `Cache-Control: private` or `no-store` is typically used depending on requirements. Do not rely on identical URLs to cache responses with different authorizations. Public caching should only apply when responses are genuinely identical across anonymous callers per policy.

## 14. Route exposure via gateway and backend

An API gateway, ingress, or reverse proxy typically handles TLS termination, routing, rate limiting, authentication, or rewriting. Know which layer is the policy enforcement point and which layer merely forwards traffic.

### 14.1. Gateway policy

- Public routes are explicitly declared by host/path/method.
- Private routes require identity before forwarding.
- No unintended public wildcards.
- Path rewrites do not alter access classification.
- Verify direct backend access is blocked or the backend protects itself.
- Gateway-added identity headers must overwrite values from untrusted sources.
- Gateway admin/config endpoints are not public.
- Policy changes are reviewed and audited.

### 14.2. Direct backend access

If a service is reachable via an internal load balancer, pod IP, service mesh, or alternate hostname, verify authentication at the backend. Do not assume internal traffic is always trustworthy.

### 14.3. Versions and legacy routes

Older API versions may retain weaker policies. When adding `/v2`, do not leave `/v1` unintentionally public. The inventory must record aliases, deprecated paths, and backward-compatibility routes.

## 15. Example implementation of public and private routes

A service has a public catalog and a private order API. Reference organization:

~~~javascript
// Public route: response contains only approved fields.
app.get("/public/catalog", publicRateLimit, validateCatalogQuery, catalogHandler);

// Protected group: authentication runs before the dedicated router.
app.use("/api", authenticateRequest, requireUserPrincipal, apiRouter);

// Object-level policy lives in the handler/service layer.
async function getOrder(req, res) {
  const order = await orderService.findVisibleToPrincipal(
    req.auth.principalId,
    req.params.orderId
  );

  if (!order) {
    return res.sendStatus(404);
  }

  return res.json(toPublicOrderView(order));
}
~~~

This snippet is a structural example, not a drop-in implementation. Check the framework, route mount order, error handling, async behavior, and how `authenticateRequest` constructs the principal. Handlers must fail closed if the principal is missing or invalid.

### 15.1. Items to review

- Does the public handler return full objects directly from the ORM?
- Does the private router have aliases mounted outside `/api`?
- Is middleware registered before all protected routes?
- Does the error handler expose stack traces or tokens?
- Are object queries scoped by principal/tenant?
- Is rate limiting applied before expensive processing?
- Does the backend expose direct endpoints bypassing the gateway?

## 16. Logging, auditing, and monitoring

Route access logs help detect newly exposed public routes, brute force, enumeration, and abuse. Logging must avoid recording credentials or sensitive payloads.

Appropriate fields to record:

- Route ID, host, method, and normalized path.
- Access classification and policy decision.
- Anonymous/authenticated/service principal type.
- Status code and latency.
- Rate limit decision.
- Request size and response size.
- Source network metadata permitted by policy.
- Correlation ID and gateway/backend trace.
- Authorization denial reason at a non-disclosing level.
- Route/config changes and the actor performing them.

Do not log Authorization headers, cookies, passwords, reset tokens, webhook secrets, or sensitive raw bodies.

### 16.1. Alerting signals

| Signal | Meaning to investigate |
|---|---|
| Anonymous requests to private routes | Possible missing or bypassed authentication |
| New route receiving Internet traffic | Unexpected route exposure or rollout |
| Abnormal spike in 401/403 | Brute force, scanning, or client misconfiguration |
| Many sequential IDs queried | Enumeration or BOLA probing |
| Successful anonymous POST/DELETE | Public write route requiring verification |
| Requests via path variants | Normalization or route matching mismatch |
| Direct backend requests | Gateway bypass or network segmentation gap |
| Metrics/admin routes receiving public traffic | Operational endpoint exposure |
| Cache hit returning user data | Cache isolation failure |
| OPTIONS/CORS policy change | Browser access policy drift |

### 16.2. Metrics

Track request counts by route ID, method, access class, status class, and decision. Avoid using raw user IDs, tokens, or high-cardinality path parameters as metric labels. Use controlled logs/traces for detailed investigation.

## 17. Testing unauthenticated routes

Testing should start from the route inventory and expected access matrix. Use only environments, accounts, data, and endpoints within the approved scope.

### 17.1. Anonymous requests

For each route classified as protected, send a request without cookies, Authorization headers, or client certificates. Verify the request is rejected before the handler performs any side effect.

For public routes, verify responses contain only allowlisted data and behavior does not exceed the intended purpose.

### 17.2. Credential state matrix

Test each protected route with:

- Missing credentials.
- Malformed credentials.
- Token with an invalid signature.
- Expired token.
- Token with wrong issuer or audience.
- Revoked token.
- Expired session.
- Valid identity lacking scope.
- Valid user not belonging to the tenant/object.
- Service identity with wrong audience or certificate.

Results must match policy. Not all cases must return the same status code, but none may be treated as a privileged principal.

### 17.3. Method and path matrix

- Test GET/HEAD/OPTIONS/POST/PUT/PATCH/DELETE within scope.
- Check trailing slashes, duplicate slashes, and encoded paths.
- Check aliases and legacy versions.
- Check case/Unicode normalization where supported by the framework.
- Check method override if enabled.
- Check wildcard routes and route precedence.
- Compare requests passing through the gateway with permitted direct backend test paths.

Do not fuzz production or send high-load payloads without approval.

### 17.4. Object and tenant tests

Use two test users and two test tenants. Verify user A cannot read, modify, or delete user/tenant B's objects by altering IDs, slugs, or query parameters. Test both GET and state-changing methods.

### 17.5. Browser controls

- Verify the CORS origin allowlist.
- Verify preflight OPTIONS handling.
- Verify CSRF protection for cookie-authenticated state changes.
- Verify SameSite/Secure/HttpOnly cookies.
- Verify caching does not share private responses.
- Verify redirects and `Location` headers.

### 17.6. Public route abuse

Use bounded test traffic to verify rate limits, quotas, timeouts, body sizes, pagination, and query complexity. Verify login/reset/webhook endpoints do not disclose accounts, accept replays, or trigger duplicate side effects.

### 17.7. Stopping conditions

Stop testing if requests create transactions, delete/modify real data, send real notifications, lock user accounts, exhaust resources, or touch out-of-scope endpoints. Stop immediately if real user sensitive data is discovered. Record route ID, method, test identity, timestamp, request correlation ID, and result; do not store credentials or sensitive payloads. Report to the point of contact per the Rules of Engagement.

## 18. Responding when an unintended public route is discovered

When a sensitive route is anonymously accessible, prioritize blocking access and determining the scope of exposed data/actions.

Reference workflow:

1. Identify host, path, method, route ID, and aliases.
2. Add a deny rule or authentication requirement at the appropriate policy enforcement point.
3. Secure direct backend access and check gateway rewrites.
4. Preserve access logs, gateway logs, traces, and deployment/config history.
5. Determine when the route became public and related anonymous traffic.
6. Identify returned data and executed side effects.
7. Identify affected objects/tenants/users.
8. Revoke credentials or sessions if there is a risk of exposure.
9. Purge shared caches if sensitive responses were cached.
10. Fix middleware, route mappings, and the access matrix.
11. Re-test anonymous and authenticated behavior.
12. Update inventory, alerts, and route change review processes.

Do not merely change the URL or hide links in the UI. Attackers can call routes directly. Do not delete logs or cache evidence before assessing the incident.

## 19. Sample access control route inventory

The YAML below illustrates two routes in a service. This is reference metadata and must be adapted to the actual policy schema.

~~~yaml
route_inventory:
  service: catalog-api
  default_access: deny
  routes:
    - id: public-catalog
      host: api.example.test
      path: /public/catalog
      methods:
        - GET
      authentication: none
      authorization: anonymous_read_allowlist
      response_fields:
        - item_name
        - public_description
        - public_price
      rate_limit: public_catalog_policy
      cache: shared_public_short_ttl
      owner: commerce-team
      review_required: true

    - id: customer-order
      host: api.example.test
      path: /api/orders/{order_id}
      methods:
        - GET
      authentication: required
      authorization: tenant_and_object_owner
      data_classification: confidential
      cache: private_no_store
      audit: access_decision
      owner: order-service-team
      review_required: true
~~~

Fields such as `default_access`, `response_fields`, `tenant_and_object_owner`, and `shared_public_short_ttl` are illustrative policy names, not universal executable configurations. They must be mapped to the framework, gateway, authorization service, and cache provider in use.

## 20. Common mistakes

**Assuming a route without a UI link cannot be accessed.** Routes can still be called directly. Inventory and testing must cover unlinked endpoints.

**Marking an entire prefix as public.** New sensitive routes can be added under the same prefix. Use a per-route and per-method allowlist.

**Checking only GET.** POST, PUT, PATCH, DELETE, HEAD, or OPTIONS may have different policies. Test the method matrix.

**Treating authenticated as authorized.** Logged-in users may still access objects or functions outside their permissions. Check object and tenant permissions.

**Using CORS as authentication.** CORS does not prevent non-browser clients from calling APIs. Protect with authentication, authorization, and abuse controls.

**Letting the backend trust client-supplied identity headers.** Headers can be spoofed. Trust only verified proxies and overwrite client headers.

**Not verifying middleware order.** Routes can execute before authentication. Review router registration and test anonymous requests.

**Protecting only the gateway.** The backend can be called directly via an internal network or alternate hostname. Enforce policy at the backend and restrict network paths.

**Overly detailed public health/metrics endpoints.** Responses can reveal internal structure and state. Separate liveness/readiness and restrict diagnostics.

**Caching private responses as public.** CDNs can serve one user's data to another caller. Design cache keys and directives around identity.

**Webhooks not verifying signatures.** Any client could forge events. Verify signatures, timestamps, and replay protection before side effects.

**Relying solely on hard-to-guess IDs.** Hard-to-guess IDs do not replace object authorization. Check permissions on each object.

**Not reviewing aliases and legacy routes.** Old routes may remain public after new routes are protected. Maintain an inventory by host/path/method/version.

**Logging entire requests.** Tokens, cookies, and personal data can be written to logs. Log necessary metadata and redact payloads.

## 21. Unauthenticated route review process

A review cycle can follow this sequence:

1. Collect routes from application routers, API specifications, gateways, ingresses, and runtime observations.
2. Normalize the inventory by host, path, method, version, and owner.
3. Classify routes as public, authenticated, privileged, service-to-service, webhook, and operational.
4. Record public purpose, data, side effects, rate limits, and cache policy.
5. Verify default-deny, public allowlist, middleware order, and route precedence.
6. Cross-check path rewrites, normalization, method overrides, and direct backend access.
7. Verify authentication, authorization, object-level policy, and tenant isolation.
8. Review CORS, CSRF, cookies, caching, webhook signatures, and input validation.
9. Test anonymous requests, invalid/expired credentials, method/path variants, and abuse controls within scope.
10. Inspect logs, alerts, metrics, and response behavior.
11. Remediate route exposure, purge caches if needed, and assess affected data/side effects.
12. Record evidence, owner, priority, and remediation deadline.
13. Update the inventory whenever routes, methods, gateway policies, or middleware change.

Every route needs a classification, owner, authentication requirement, authorization rule, data scope, side effects, and test evidence. When the inventory is linked to gateway configs, application routes, and runtime logs, an organization can detect unexpectedly opened routes before they become access paths to sensitive data or functions.

## Conclusion

Unauthenticated routes can be a legitimate part of an application, but they must be intentionally public, constrained by host/path/method, and serve only approved data or actions. Risk typically emerges when routes lack middleware, policies apply to the wrong prefix, gateways and backends interpret requests differently, or authentication is confused with authorization. Defense requires a complete inventory, default-deny, a narrow public allowlist, object/tenant checks, abuse limits, cache and browser flow protections, and direct testing with anonymous requests. When route classification is managed as part of the access control surface, organizations can identify and reduce unauthenticated entry points before they are abused.
