# Distinguishing Protocol Protection, Infrastructure Config, and Business Authorization

## 1. Three Protection Layers Participating in Every HTTP Request-Response

A request can travel over HTTPS, obey HTTP syntax, pass through a properly configured WAF, reverse proxy, and API gateway, and carry a valid access token—yet still must be **rejected** if the user lacks permission to view or modify the targeted resource.

Conversely, a user having permission to view an order does not make every HTTP request they send valid. Requests with ambiguous framing, sent over non-compliant channels, or exceeding resource limits must still be blocked.

Therefore, in the **HTTP Security** chapter of **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**, clearly distinguish three layers:

1. **Protocol and transport protection:** are HTTP message syntax and semantics valid? Do client and server communicate over an appropriate channel? Are headers, bodies, methods, versions, connections, and formats handled consistently?
2. **Infrastructure configuration and controls:** do gateways, proxies, CDNs, WAFs, load balancers, DNS, firewalls, service meshes, and caches bound traffic, forward accurately, enforce trust boundaries, and prevent abuse?
3. **Authentication, authorization, and business rules:** who is performing the action; are they authorized for **that exact resource**, **that exact tenant**, **that exact action**, and **that exact business state**?

The three layers are related yet **do not replace one another**. A WAF can block dangerous request patterns without knowing which customer owns an order. TLS protects bytes in transit without deciding which employee can approve refunds. An API gateway can verify an access token while the application still must check permissions on every individual record.

After this lesson, you will be able to:

- Trace a request through URL, DNS, TLS, HTTP parser, proxy, cache, handler, and database.
- Identify which layer is responsible for each specific security control.
- Distinguish **authentication** from **authorization**, especially object-level, tenant-level, and state-dependent checks.
- Explain why status codes, CORS, HTTPS, WAFs, rate limits, and access tokens do not themselves prove a caller holds business permissions.
- Design policies, logs, and tests spanning multiple layers to avoid security gaps.

## 2. Journey Diagram: A Request Checked at Multiple Boundaries

Suppose an application exposes an API:

```http
GET /api/orders/7351 HTTP/1.1
Host: api.shop.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Conceptual path:

```text
                  Browser / HTTP client
                           |
                   DNS + TLS / HTTPS
                           |
                           v
                 CDN / Edge / WAF
                  - TLS termination
                  - HTTP parser
                  - IP/rate policy
                  - cache policy
                           |
                           v
                 Reverse proxy / Gateway
                  - route to service
                  - token check (if configured)
                  - sanitize forwarded headers
                  - timeout / retry limits
                           |
                           v
                    Orders service
                  - authenticate principal
                  - tenant and object lookup
                  - authorize read order
                  - validate business rules
                           |
                           v
                     Database / API
                           |
                           v
                 HTTP response to client
```

Each stage can reject the request for a different reason. Some controls repeat across layers for defense in depth: e.g., strict parsers at both edge **and** origin, or token validation at gateway **and** service when architecture warrants.

| Step | Security Question | Primary Responsible Layer |
| --- | --- | --- |
| HTTPS connection | Is the connection protected and TLS endpoint verified properly? | Transport protocol and TLS/infrastructure config |
| HTTP decoding | Are request line/headers/body valid and boundaries unambiguous? | HTTP parser at each hop |
| Forwarding | Which service receives it, are headers spoofed, is caching safe? | Proxy, gateway, CDN, and infrastructure policy |
| Authentication | Are token, session, or workload identity valid? | Configured identity component, app/gateway |
| Resource authorization | May this user read **order 7351** in the matching tenant? | Business service and authorization system |
| State transition | May an order in this state be canceled/refunded? | Business logic and rules |
| Returning response | Are content, status, cache, and headers suitable for recipient? | Application combined with gateway/edge |

Most importantly, identify **the policy enforcement point**. A control is only effective if it sits on every path actually reaching the protected operation or data.

## 3. First Layer: Protocol and Transport Protection

### 3.1. HTTP Parsers, Boundaries, and Message Semantics

An HTTP request carries a URL or request-target, method, headers, and optionally a body. In HTTP/1.1, parsers must pinpoint where the request ends, e.g., via `Content-Length` or `Transfer-Encoding`. If proxy and backend interpret boundaries differently, **HTTP request smuggling** can arise.

```http
POST /api/items HTTP/1.1
Host: api.shop.example.test
Content-Type: application/json
Content-Length: 19

{"name":"notebook"}
```

Above, the UTF-8 body is 19 bytes. Parsers must read the exact byte count, validate syntax, and enforce limits. If `Content-Length` is wrong, the app must never guess and "repair" it.

Principles at the HTTP layer:

- Reject malformed messages and ambiguous framing.
- Handle duplicate headers, `Content-Length`, `Transfer-Encoding`, and chunks per specification.
- Enforce header/body size limits, read timeouts, and request-per-connection caps.
- Use methods semantically: `GET` is for safe retrieval per HTTP semantics, never intentional state mutations.
- Specify `Content-Type`/`Accept` accurately; never parse inputs with the wrong format.
- With HTTP/2/HTTP/3, follow frame/stream and header rules; audit translation points to HTTP/1.1.

**Limit:** a syntactically valid request never proves the caller is allowed to read `/api/orders/7351`. Parsers know nothing about order ownership.

### 3.2. What Does HTTPS/TLS Protect?

HTTPS uses TLS to provide **connection confidentiality and integrity**, alongside endpoint authentication when certificates are properly configured. Never treat it as a business authorization layer.

```text
Client -- HTTPS/TLS --> Load balancer -- HTTP or HTTPS --> Origin
```

If TLS terminates at the load balancer, the path from load balancer to origin is **a different connection**. If that hop uses plaintext HTTP, risk depends on network trust, environment, and data; make an explicit architectural decision rather than assuming the entire chain is encrypted just because the client sees a padlock.

Aspects to evaluate:

- Certificates, hostnames, certificate lifecycles, and TLS configuration.
- Where TLS terminates; whether TLS re-encrypts to the origin.
- Whether mTLS authenticates **service-to-service** calls.
- Whether direct access to the origin bypassing the gateway is blocked.
- `Strict-Transport-Security` (HSTS) keeps supporting browsers on HTTPS within scope, yet is not authorization.
- Whether secrets leak via URLs/logs/headers despite encrypted transport.

**TLS answers: "how is this connection protected?"; business logic answers: "what is this caller allowed to do?"** Two separate questions.

### 3.3. Browser Security Headers Have Distinct Roles

An HTML response can use:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8
X-Content-Type-Options: nosniff
Referrer-Policy: strict-origin-when-cross-origin
Content-Security-Policy: default-src 'self'; object-src 'none'
Cache-Control: private, no-store
```

Each header solves a specific concern:

| Header/Mechanism | Focus | Does Not Replace |
| --- | --- | --- |
| `Content-Type` and `X-Content-Type-Options` | Format and curbing MIME sniffing in supported contexts | Authorization |
| `Content-Security-Policy` | Restricts resource loading/execution and browser behaviors | Record ownership checks |
| `Referrer-Policy` | Curbs source URL disclosure via `Referer` | Auth or full URL security |
| `Set-Cookie: ... Secure; HttpOnly; SameSite=...` | Cookie scope, transport, and JS-read restrictions | User/resource permission checks |
| `Cache-Control` | Governs response storage and reuse | Access control for current request |
| CORS | Governs cross-origin JS response reads and call types | Checking user data permissions |

An API allowing CORS for a specific origin **does not mean** every user on that origin may read the data. CORS never replaces authentication and object-level authorization.

## 4. Second Layer: Infrastructure Configuration and Forwarding Boundaries

Applications rarely consist solely of a browser and one server. Between client and handler sit CDNs, WAFs, API gateways, load balancers, reverse proxies, service meshes, egress proxies, and multiple services.

### 4.1. TLS Termination, Routing, and Direct Access

Example:

```text
public hostname: api.shop.example.test
        |
        v
edge ingress / gateway
        |
        +--> /api/orders/* → orders-service
        +--> /api/payments/* → payments-service
        +--> /assets/* → static CDN
```

Gateways restrict ingress, route to proper upstreams, and separate public/private endpoints. Yet if an origin is directly reachable via another public address, gateway-only controls can be bypassed.

Typical architecture:

1. Expose only approved entry points.
2. Restrict network policies/firewalls so backends accept traffic only from trusted components.
3. Enforce consistent authentication/authorization inside services when multiple call paths exist or defense in depth is needed.
4. Audit health/admin/debug endpoints and separate operational ports.

### 4.2. Proxy-Added Headers Require Trusted Provenance

Headers like:

```http
Forwarded: for=192.0.2.10;proto=https;host=api.shop.example.test
X-Forwarded-For: 192.0.2.10
X-Forwarded-Proto: https
X-Forwarded-Host: api.shop.example.test
```

pass external request metadata to downstream apps. However, callers **can send identically named headers themselves**. If apps trust them blindly regardless of source, client IP, scheme, host, or base URLs can be spoofed.

Architecture must define which trusted proxies may create/overwrite headers, which network paths are permitted, and how to strip values from untrusted callers. Never assume a user is "internal" just because `X-Forwarded-For: 127.0.0.1` is present.

### 4.3. What Do WAFs and Rate Limits Mean?

- **WAF:** inspects requests against signatures, rules, reputation, or context. Blocks common attack patterns and throttles anomalous traffic.
- **Rate limit:** caps request frequency by key such as account, token, IP, or endpoint group.
- **Quota:** limits resource consumption over a window or per customer.
- **Timeout/circuit breaker:** contains impact from slow connections, upstream failures, or overload.
- **Egress policy:** restricts where services may connect outbound, mitigating URL-fetching and SSRF risks.

Key limit: **a WAF does not know which customer owns an order**, rate limits don't make unauthorized actions legitimate, and dangerous requests can still slip past detection rules. These reduce overall risk without replacing business logic.

### 4.4. Caches and CDNs Create Additional Data Boundaries

Suppose a response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"orderId":7351,"amount":125000}
```

If personalized for one user, shared caches must never serve it to another user. For sensitive data, `private` and/or `no-store` are critical directives depending on goal; `no-store` forbids compliant caches from storing responses, while `private` permits private caches only per rules. Never rely solely on these headers if custom CDN rules override them.

Every route varying by `Authorization`, cookies, tenants, or roles requires explicit caching policies. A cache key containing only `/api/orders/7351` cannot separate distinct recipients.

**Risk:** an initially well-authorized request gets its response served by a front-end cache to another caller. Always test **response delivery paths** across CDN/gateway as well as the application.

### 4.5. Retries, Timeouts, and Idempotency

Infrastructure may retry requests on upstream failures. Yet business operations like charging money or creating orders must avoid unintended duplicates.

```http
POST /api/payments HTTP/1.1
Host: api.shop.example.test
Idempotency-Key: request-unique-key
Authorization: Bearer <access-token>
Content-Type: application/json

{"orderId":7351,"amount":125000}
```

`Idempotency-Key` can be an API convention linking retries to one already-processed operation; HTTP does not make every `POST` idempotent automatically when you add that header. The server must persist key state, bind it to caller and payload, enforce expiry, and handle concurrency properly.

**Gateway retry rules** must align with HTTP and business semantics. A timeout never proves backend execution failed.

## 5. Third Layer: Authentication, Authorization, and Business Rules

### 5.1. Authentication Differs from Authorization

- **Authentication:** the system establishes who the caller is or which workload they represent, via sessions, tokens, certificates, or other mechanisms.
- **Authorization:** once authenticated, the system decides whether the caller may perform **that specific action on that specific resource in the current context**.

For example, a valid `Bearer` token may identify user 42. That still does not prove user 42 may read order 7351. The app must check which tenant and owner own the order, who it is shared with, and active permission rules.

| Question | Example | Layer / Outcome |
| --- | --- | --- |
| Is the token valid? | Signature, issuer, audience, expiry, revocation state | Authentication / token validation |
| Does the token carry the required scope? | `orders:read` | Coarse-grained API/action permission |
| Which tenant owns the order? | `order.tenantId` vs. principal's tenant | Tenant authorization |
| What is the user's relationship to the order? | Owner, shared recipient, authorized support agent | Object-level authorization |
| Does state permit the operation? | Delivered orders cannot cancel like pending orders | Business rule |
| Is extra approval required? | Refunds over threshold require second approver | Workflow authorization |

A gateway can validate token signatures and `orders:read` scope; **only the service** has enough context to verify whether `orders/7351` belongs to that user.

### 5.2. Broken Object Level Authorization (BOLA/IDOR)

Using the same API:

```http
GET /api/orders/7351 HTTP/1.1
Host: api.shop.example.test
Authorization: Bearer <token-user-42>
Accept: application/json
```

Case 1: order 7351 belongs to user 42 in the authenticated tenant → may return `200 OK` if other conditions pass.

Case 2: order 7351 belongs to user 99 or another tenant → **must be rejected**, even when user 42's token is completely valid, TLS is sound, and the WAF accepted the request.

The vulnerability arises when a handler merely does:

```text
order = repository.findById(request.path.orderId)
return order   // Missing permission check for this order.
```

Proper design verifies the link between caller and object:

```text
principal = authenticate(request)
order = repository.findByIdWithinTenant(
    id = request.path.orderId,
    tenantId = principal.tenantId
)

if order does not exist:
    return 404

if not policy.canRead(principal, order):
    return 403 (or 404 per existence-hiding policy)

return representation of order
```

`tenantId` and `principal` rights must come from verified identity and trusted systems; never trust unverified caller-supplied `X-Tenant-ID`, body fields, or queries.

### 5.3. Role-Based Access Control Alone Is Often Insufficient

RBAC helps, yet holding `ROLE_CUSTOMER` does not let every customer read every other customer's orders. Combine:

- **Tenant boundary:** which organization/customer group owns the data?
- **Ownership/relationship:** is the user the owner, delegate, or related participant?
- **Action:** read, edit, delete, approve, export.
- **State:** pending, locked, shipped, refunded.
- **Context:** environment, session level, time window, quotas, and operational policies if applicable.

Even a system administrator does not automatically hold rights to execute **every business action**. Infrastructure rights, app privileges, and transaction approvals often require separation under least privilege.

### 5.4. Never Check Permissions Only in the UI

Hiding a "Delete" button on the frontend is merely a display choice. Callers can send HTTP requests directly. Backends must enforce permissions at execution time.

Likewise, if an API spans REST, message consumers, and batch jobs, ensure every path executing sensitive operations enforces policy—relying solely on a controller annotation leaves alternate paths unprotected.

## 6. Distinguishing the Three Layers Using One Scenario

Suppose user 42 calls an API to cancel order 7351:

```http
POST /api/orders/7351/cancel HTTP/1.1
Host: api.shop.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json

{"reason":"No longer needed"}
```

Each layer must evaluate independently:

| Layer | Example Checks | Result on Failure |
| --- | --- | --- |
| Protocol | Valid request syntax, method/body framing, media type? | `400`/`405`/`415` per error |
| Transport/infra | TLS, route to orders-service, size/rate limits, upstream healthy? | Blocked at edge; `413`/`429`/`502`/`504` per case |
| Authentication | Valid token, issuer/audience/expiry, active account? | Usually `401 Unauthorized` with proper challenge |
| Business authorization | May user cancel **order 7351** in that tenant? | Usually `403 Forbidden` or `404` to hide existence |
| Business state | Can a delivered or fully settled order be canceled directly? | Possibly `409 Conflict` or domain error |
| Recording outcome | Applied once, audited, and valid response returned? | `200`/`204` or other status per contract |

Status codes are **manifestations of a layer's decision**, not the authorization logic itself. A `200 OK` from a proxy could just be a cached response; security verification requires checking how responses are generated, authorized, and distributed.

## 7. Responsibility Model: Where Does Each Control Belong?

| Threat / Requirement | Protocol and Browser | Infrastructure | Business / Application |
| --- | --- | --- | --- |
| Bad HTTP framing, request smuggling | Consistent parser, reject ambiguous input | Align proxy and origin parsers, curb desync | Never handle raw HTTP bytes in business code |
| Eavesdropping between client and edge | HTTPS/TLS | Certificates, TLS termination, origin-hop protection | Keep secrets out of URLs/logs |
| DDoS / anomalous traffic | Protocol/connection limits | WAF, rate limits, quotas, autoscaling, upstream timeouts | Business-level quotas and per-account abuse controls |
| XSS / HTML injection | Browser CSP, `nosniff` | Accurate edge headers preserved intact | Output encoding/sanitizers and safe DOM APIs |
| CSRF with session cookies | `SameSite` cookies, Origin/Fetch Metadata | Consistent CORS/proxy headers | CSRF tokens/Origin policy prior to state change |
| SSRF on backend URL fetch | URL/HTTP client parser and redirect policy | Egress firewall/proxy, DNS/IP rules | Permit only valid business destinations |
| Accessing another user's order | HTTP does not solve this | Gateway can verify coarse scopes | **Object/tenant-level authorization** |
| State-violating operations | Semantically accurate HTTP methods | Retry/timeout rules avoiding corruption | State machines, validation, idempotency |
| Cache leaks | HTTP cache semantics | CDN/gateway cache keys and bypass | Mark sensitive responses; auth before rendering |
| Credential leaks in logs | No header replaces logging policy | Ingress/observability redaction | Never log tokens/secrets in app logs |

The table shows **shared responsibilities**, yet final decision points must be crisp. If infrastructure authenticates requests, services still must know **which trusted principal** was propagated and which permissions remain to verify.

## 8. Once the API Gateway Authenticates, What Must the App Still Do?

A gateway can block tokenless requests, verify JWT signatures or mTLS certificates, and forward requests to services. That is valuable control, yet trust boundaries still apply.

### What the Gateway Can Know

- The request holds valid credentials per configured issuer and audience.
- Granted coarse scopes/roles.
- Route, HTTP method, host, IP, headers, and rate limits.
- Route policy: which caller groups may invoke this endpoint.

### What Only the Business Service Usually Knows Completely

- Which database record corresponds to `orderId`.
- Whether `tenantId` matches the principal's tenant.
- Whether the resource is shared or delegated to that principal.
- Whether the order's state allows the requested action.
- Quotas, secondary approvals, race conditions, and transactional rules.

### Be Careful with Forwarded Identity Headers

If a gateway sends:

```http
X-Authenticated-User: user-42
X-Authenticated-Tenant: tenant-7
```

the service **may trust these headers only if** all ingress paths ensure they were created/overwritten by the trusted gateway, clients cannot reach the service directly, and inter-tier links are properly protected. In many systems, passing a signed, audience-scoped internal token for the service to verify itself is clearer; architectural choice depends on threat model and performance.

Never accept `X-User-ID`, `X-Role`, or `X-Tenant-ID` from external requests as business authorization sources.

## 9. Java: Placing Permission Checks Where Full Data Exists

Spring-style pseudocode for reading an order. Aims to illustrate **where authorization lives**, not standalone runnable code:

```java
@GetMapping("/api/orders/{orderId}")
public ResponseEntity<OrderDto> getOrder(
        @PathVariable UUID orderId,
        Authentication authentication) {

    // PrincipalContext must originate from verified authentication.
    PrincipalContext principal =
        (PrincipalContext) authentication.getPrincipal();

    // Query strictly within the principal's verified tenant.
    Order order = orderRepository
        .findByIdAndTenantId(orderId, principal.tenantId())
        .orElseThrow(NotFoundException::new);

    // Object-level authorization: verify relationship and read rights.
    orderAuthorization.requireCanRead(principal, order);

    return ResponseEntity.ok()
        .cacheControl(CacheControl.noStore())
        .body(OrderDto.from(order));
}
```

`PrincipalContext`, `Order`, `orderAuthorization`, and repositories here are hypothetical app components; production requires concrete definitions and tests. Notice the code deliberately **does not** pull tenant IDs from caller-supplied query parameters or headers.

Key takeaways:

1. Tokens/sessions must be verified in filters/security middleware per app configuration.
2. Tenant is sourced from trusted identity and active tenant policies.
3. Repositories scope queries by tenant where appropriate.
4. Object-level authorization still runs after loading the object.
5. Controllers return field-bounded DTOs; never dump raw entities containing sensitive fields.
6. Personalized data uses response cache controls.
7. If message consumers or batch jobs invoke the same logic, enforce permissions in the service/domain layer rather than solely in HTTP controllers.

### Enforcing in the Service Layer to Prevent Bypasses

A reusable layout:

```text
HTTP Controller
   |
   v
OrderApplicationService
   |
   +--> Load order within trusted tenant
   |
   +--> OrderAuthorization.requireCanCancel(principal, order)
   |
   +--> BusinessPolicy.requireCancelable(order)
   |
   +--> Persist transition + audit
   |
   v
Return result
```

`Authorization.requireCanCancel` and `BusinessPolicy.requireCancelable` perform two distinct jobs:

- Authorization: whether the principal **has permission** to perform the action.
- Business rule: whether the action **is valid given current data state**.

Even a manager authorized to oversee orders cannot cancel an already-delivered order if workflow rules forbid it.

## 10. 401, 403, 404, 409, 429, 502: Do Not Misinfer from Status Codes

HTTP status codes convey outcome categories, not the full security policy executed.

| Status | Standard Meaning | Relevance to This Lesson |
| --- | --- | --- |
| `400 Bad Request` | Malformed syntax or unprocessable per contract | Malformed request, invalid input data |
| `401 Unauthorized` | Lacks valid credentials for auth-required resource | Expired token, missing credentials; `WWW-Authenticate` per scheme |
| `403 Forbidden` | Server understood request yet refuses execution | Authenticated caller lacks permission, or policy denial |
| `404 Not Found` | Resource missing, or server hides existence per allowed context | Non-existent ID or existence-hiding policy |
| `405 Method Not Allowed` | Method unsupported on resource | Endpoint accepts POST only, client sent GET |
| `409 Conflict` | Conflicts with current state | Canceling finalized order, concurrent record version conflict |
| `413 Content Too Large` | Request content exceeds limits | Edge or app rejects oversized body |
| `415 Unsupported Media Type` | Request media type unsupported | API receives form data yet supports JSON only |
| `429 Too Many Requests` | Request rate limit exceeded | Gateway/rate limiter rejects per policy |
| `502 Bad Gateway` | Gateway received invalid response from upstream | Proxy/upstream fault |
| `504 Gateway Timeout` | Gateway timed out waiting for upstream | Network error, timeout, or slow upstream |

**Do not conflate 401 and 403:** `401` generally signals authentication with valid credentials is needed; `403` signals the request was understood yet refused. If intentionally using `404` to mask resource existence, enforce consistency so metadata, timing, and caching do not leak existence.

A `403` generated by a WAF **is not** proof the app verified ownership. A `200` does not prove the live service generated the response; a CDN could serve cached content. Always inspect logs and decisions at each layer.

## 11. Caching, Conditional Requests, and Authorization

A client may send:

```http
GET /api/orders/7351 HTTP/1.1
Host: api.shop.example.test
Authorization: Bearer <access-token>
If-None-Match: "order-7351-v7"
Accept: application/json
```

The server may evaluate `ETag`/`If-None-Match` and return `304 Not Modified` if unchanged. However, **conditional requests never bypass authentication/authorization**. Before returning `304` for a protected representation, verify the caller is currently authorized to access that resource.

Likewise, knowing an order's `ETag` does not grant permission to read the resource. `ETag` is a cache/representation validator, not an access privilege.

Questions to verify:

- Is the response personalized or tenant-scoped?
- Does the CDN key/bypass caches properly around `Authorization`/cookies/tenants?
- Do `304`/`206` Range paths run the same permission checks as standard GETs?
- Do caches partition representations by `Accept`, `Accept-Encoding`, and `Vary` properly?
- What if permissions are revoked between requests while the `ETag` stays unchanged?

A protocol-valid `304` or `206` response can still leak data if authorization is skipped.

## 12. Cookies, CORS, and CSRF: Why Browsers Are Not the Final Permission Layer

A web app may use session cookies:

```http
GET /account HTTP/1.1
Host: portal.example.test
Cookie: __Host-session=<session-id>
```

`HttpOnly` restricts JavaScript reading values; `SameSite` restricts cross-site cookie attachment; `Secure` restricts transport. None of these **decide** whether a user may modify someone else's account.

When browsers auto-send session cookies on mutating requests, backends evaluate CSRF tokens/Origin/Fetch Metadata per threat model. Even with a valid CSRF token, **resource-level authorization remains mandatory**.

CORS governs cross-origin script reads and request mechanics, proving neither user identity nor authorization. Example:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://dashboard.partner.test
Access-Control-Allow-Credentials: true
```

This does not grant every user on the partner dashboard access to `/api/orders/7351`. The API must still authenticate, authorize, and avoid opening credentialed CORS to untrusted origins.

For APIs exclusively accepting explicitly attached bearer tokens, CSRF analysis differs from auto-sent cookies. Never apply one blanket CSRF assumption without checking actual credential mechanisms.

## 13. SSRF, Open Redirects, and Egress Infrastructure

Sometimes business features fetch resources from user-supplied URLs, such as previews, image imports, or webhooks. This introduces another multi-layer boundary:

```text
External input URL
       |
       v
Application: business target validation
       |
       v
HTTP client: parse URL, DNS, redirects, connect
       |
       v
Egress proxy/firewall: block disallowed addresses
       |
       v
Remote HTTP server
```

- **Protocol/HTTP client:** parses URLs, handles `Location`, methods, and bodies; never follows ambiguous redirects blindly.
- **Infrastructure:** blocks egress to internal networks/metadata/control planes or out-of-policy targets; controls where DNS and connections occur.
- **Business logic:** determines which URLs/endpoints are permitted, who may register webhooks, and what payloads get sent.

A valid `https://...` URL **does not prove it is an authorized destination**. DNS can point to internal IPs; redirects can bounce to another host. Egress controls limit blast radius without replacing product-level permission logic.

## 14. False Senses of Security to Eliminate

| Claim | Flaw | Missing Control |
| --- | --- | --- |
| "We use HTTPS so data can't be accessed without permission." | TLS protects connections, not user permissions. | Resource authentication and authorization |
| "WAF is on so the endpoint has no IDOR." | WAF doesn't know database ownership. | Object-level authorization |
| "Gateway validated the JWT so order checks aren't needed." | Valid tokens only prove principal/coarse scopes. | Tenant/owner/state policies |
| "Frontend hid the delete button so nobody can delete." | Callers can send raw HTTP requests directly. | Backend enforcement at execution |
| "CORS blocks all external requests." | Simple requests still send; CORS mainly governs reading responses and preflights. | Auth, CSRF defense, and input validation |
| "We saw a 403 so ownership was definitely checked." | 403 could come from WAF, gateway, or another policy. | Decision logs at the handler |
| "Rate limiting stops account abuse." | Low request volumes can still perform unauthorized actions. | Permissions and business anomaly checks |
| "Caching speeds things up so cache personalized GETs at CDN." | Cache keys may collide across principals. | Proper cache policies and partitioning |
| "Retrying after 504 is always safe." | Backend may have committed despite gateway timeout. | Idempotency and state reconciliation |
| "Service-to-service mTLS means the user is authorized." | mTLS identifies workloads, not end-user rights. | Principal propagation and business permissions |

## 15. Observing Outcomes via Logs, Traces, and Metrics

For failed requests, correlate **where it was rejected** and **why**. An edge might emit `403` without the app ever seeing the request, or the app emits `403` after an ownership check.

Illustrative log samples (using synthetic IDs):

```text
trace=req-101 edge=ALLOW http_parser=PASS
gateway=ALLOW token=VALID scope=orders:read
service=orders decision=DENY_OBJECT_OWNERSHIP
tenant_match=true object_owner_match=false
response_status=403

trace=req-102 edge=DENY_MALFORMED_HTTP
gateway=NOT_REACHED service=NOT_REACHED
response_status=400

trace=req-103 edge=ALLOW gateway=ALLOW
service=NOT_REACHED upstream=TIMEOUT
response_status=504

trace=req-104 edge=ALLOW cache=HIT
cache_policy=PRIVATE_BYPASS_EXPECTED
decision=INVESTIGATE_CROSS_PRINCIPAL_CACHE
```

In real systems, fields like decision, cache policy, and ownership require deliberate instrumentation; HTTP servers do not generate all of those automatically.

Suggested observability fields:

- Trace/request ID spanning proxy, gateway, and service.
- Route, method, HTTP version, per-hop status, upstream, and error type.
- Auth outcome: pass/fail, issuer/audience or policy version as appropriate.
- Authz outcome: `ALLOW`/`DENY`, resource type, action, safe policy reason.
- Cache hit/miss/bypass, retry count, timeouts, rate-limit decisions.
- Service identity, masked/pseudonymized tenant ID where appropriate, correlated with business audit logs.

**Never log raw Authorization tokens, cookie/session IDs, payment payloads, personal data, or secrets.** Never expose full internal rejection reasons to callers if they could reveal permission structures or object existence.

### Root-Cause Triage Order

1. Did the request reach the edge? Did TLS or the HTTP parser reject it?
2. Did WAF, rate limits, or route policies block it?
3. Did the proxy route to the right service? Did a cache answer directly?
4. Was the principal properly authenticated and safely propagated to the service?
5. Did the handler load the resource strictly within the right tenant?
6. Were action/resource authorization and business state checked before side effects?
7. Did the response or cache serve the right representation to the caller?

This structured triage avoids mismatched fixes: raising timeouts won't fix missing permissions; turning off WAF won't fix bad parsing; adding JWT checks won't fix BOLA.

## 16. Three-Layer Test Matrix

Build a lab with a test client, edge/gateway, orders-service, and test data spanning at least two users across two tenants. Every test must inspect both the response **and side effects** (before/after data state).

| Case | Setup | Expected Outcome |
| --- | --- | --- |
| Valid HTTP request | Correct URL/method/headers/body, valid token and rights | Succeeds per contract |
| Invalid framing | HTTP/1.1 invalid body length in lab | Parser safely rejects; handler never runs |
| Wrong media type | POST JSON endpoint sent unsupported media type | 415 prior to business logic |
| Missing token | Call auth-required route | 401/appropriate challenge; zero side effects |
| Valid token, missing scope | Caller lacks `orders:read` | 403 or corresponding policy |
| Same tenant, wrong owner | User A requests User B's order | Rejected per policy; zero content leak |
| Cross-tenant | User A alters ID to target Tenant B's order | No cross-tenant access |
| Right role, wrong state | Authorized user cancels an already-delivered order | Rejected per business state |
| Direct origin call | Bypass gateway via lab network | Origin unreachable directly, or service enforces auth |
| Spoofed proxy headers | Caller injects `X-Authenticated-User`/`X-Forwarded-For` | Does not alter trusted identity or policy |
| WAF passes request | Benign-looking request targeting unowned order | Service still denies |
| Rate limit | Burst valid requests in lab | Throttled per designed key without data leaks |
| Personalized CDN cache | User B hits URL just fetched by User A | Does not receive User A's data |
| Conditional GET | User loses access after caching an ETag | Does not receive 304/out-of-privilege representation |
| Cookie/CSRF | Browser POSTs with cookie lacking CSRF token per policy | Rejected prior to side effects |
| Redirect/egress | Backend fetches allowed URL redirecting to forbidden net | New target blocked at policy/egress |
| Payment retry | Gateway times out after service committed transaction | Idempotency/reconciliation prevents duplicates |
| JSON response | JSON Content-Type, frontend renders user input | No XSS via DOM sinks |
| Upstream timeout | Service fails to reply in time | 504 or clean error without leaking internals |

Even when a test returns `403` as expected, verify **which layer rejected it**. If a BOLA test got blocked by the WAF due to an odd input, you haven't proven business authorization works—use a **valid HTTP request** lacking resource ownership to properly test BOLA.

### Positive Tests Matter Too

Alongside negative rejections, verify authorized callers succeed on legitimate operations. A rule blocking everything could "pass" negative checks while breaking the product.

## 17. Self-Assessment Scenarios

### Scenario A — Valid HTTPS and Access Token

User A calls `GET /api/orders/7351` over HTTPS with a valid token holding `orders:read`. Order 7351 belongs to User B.

**Question:** Which layer must reject?

**Answer:** The business service or authorization engine possessing resource details must deny read access. TLS and token validation can both succeed without granting rights to B's order.

### Scenario B — WAF Returns 403

A request sends malformed strings and the WAF returns `403` before reaching the service. QA concludes the handler enforces permissions.

**Answer:** Unproven. The request never reached the handler; send a syntactically valid request lacking ownership to test business permissions.

### Scenario C — Gateway Enforces JWT Validation

The API gateway verifies signature, `exp`, `iss`, `aud`, and scopes. Orders service fetches the order by URL ID and returns it without checking tenant/owner.

**Answer:** Still vulnerable to Broken Object Level Authorization. Gateways cannot replace checking resource relationships in the database.

### Scenario D — User Loses Permission While CDN Holds Cache

User A once had rights to read a report and the response was cached. After revocation, the same URL still returns the cached body from the shared CDN.

**Answer:** Redesign cache policy and authorization path. For sensitive personalized data, bypass shared caches or strictly partition and enforce current rights. Correct app behavior isn't enough if distribution layers leak stale caches.

### Scenario E — Frontend Hides the Refund Button

The UI renders `Refund` only for managers. Another employee sends the POST directly and the backend executes the refund.

**Answer:** Missing backend authorization. UIs only guide UX; they are never trusted policy enforcement points.

### Scenario F — POST Hits Timeout

Gateway returns `504` after forwarding a payment request. The client immediately retries and two transactions are recorded.

**Answer:** Timeouts do not prove the first request wasn't executed. Implement idempotency, transactional auditing, and business state reconciliation before retrying.

### Scenario G — Exposed Origin

The gateway enforces rate limits and token validation. A public IP routes straight to the origin, where API routes skip auth checks.

**Answer:** Infrastructure bypass plus misplaced service reliance on the gateway. Restrict network ingress to the origin, authenticate service-to-service traffic, and protect sensitive operations inside the service.

### Scenario H — GET with ETag Skips Permission Checks

A user obtains a report's ETag before losing access. Later they send `If-None-Match` and the service returns `304` whenever the ETag matches without checking authn/authz.

**Answer:** Wrong. Conditional requests never exempt authorization; verify access rights before evaluating cache validators for protected resources.

## 18. Secure HTTP API Design Checklist

When auditing an API from client to database, verify step by step:

1. **Protocol:** strict HTTP parser, unambiguous framing, valid methods/content types/body limits.
2. **TLS:** clear TLS termination points, certificate setup, upstream connections, and mTLS where needed.
3. **Gateway/edge:** routes, WAF, rate limits, quotas, timeouts, retries, and network ingress configured properly.
4. **Forwarded headers:** never trust caller-supplied identity/host/IP; accept only from trusted proxies over controlled paths.
5. **Authentication:** tokens/sessions/certificates verified for issuer, audience, expiry, and state.
6. **Authorization:** validate action, tenant, owner, relationships, and exact resource rights.
7. **Business state:** verify state and preconditions prior to writes; idempotency for retryable operations.
8. **Frontend/browser:** CORS, CSRF, cookie flags, output encoding, CSP, and MIME types handled properly.
9. **Responses:** omit unnecessary sensitive fields; accurate status/body/`Content-Type`; no internal stack/topology leaks in errors.
10. **Caching:** personalized data never shared across principals, especially across CDNs, ETags, and errors.
11. **Observability:** cross-hop traces, audited security decisions, redacted tokens/cookies and PII.
12. **Testing:** cover malformed HTTP, gateway bypass, missing tokens, cross-tenant, cross-owner, invalid states, caching, and retries.

Whenever delegating controls to gateways or libraries/frameworks, **measure and verify actual behavior** end-to-end rather than just checking that a flag was turned on.

## 19. Summary and Reference Materials

The three defensive layers answer three groups of questions:

- **Protocol/transport:** "Are requests and responses exchanged and parsed accurately over a properly protected channel?"
- **Infrastructure:** "Which checkpoints does the request traverse; can any be bypassed, misrouted, exhausted, or leaked via caches?"
- **Business logic:** "Is this principal allowed to perform this action on this exact resource, within this tenant and current state?"

A system needs **all three right**, with each layer fulfilling its own responsibility. Successful HTTP security is not just having HTTPS, a WAF, and `200` statuses—it is ensuring every request is parsed consistently, traverses trusted infrastructure boundaries, and executes business operations only when the caller holds real authorization.

References:

- **RFC 9110 — HTTP Semantics:** methods, statuses, headers, authentication, and representation semantics.
- **RFC 9111 — HTTP Caching:** cache controls, shared/private caches, and conditional behavior.
- **RFC 9112, RFC 9113, RFC 9114:** HTTP/1.1, HTTP/2, and HTTP/3 framing/transport.
- **RFC 8446 — TLS 1.3:** transport-layer connection protection.
- **OWASP API Security Top 10:** especially Broken Object Level Authorization and resource/permission management.
- **OWASP Authorization Cheat Sheet:** deny by default, least privilege, verifying rights on every request and object.
- **OWASP ASVS:** authentication, authorization, HTTP security, sessions, and data control requirements.
- **NIST SP 800-207 — Zero Trust Architecture:** explicit verification, least privilege, and trust boundaries.

**Closing Question:** A `GET /api/orders/7351` request uses valid HTTPS, passes the WAF, and carries a validly signed JWT. Can you return the order right away? **No.** The orders service must still verify the caller is authorized for **order 7351** within the right tenant and business context before building the response.
