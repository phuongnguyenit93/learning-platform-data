# API gateway

## Learning objectives

After this lesson, you can:

- Describe the position of an API gateway in web application architecture and the trust boundaries it controls.
- Distinguish between API gateway, reverse proxy, load balancer, ingress controller, service mesh, and Backend for Frontend (BFF).
- Design routing by host, path, method, and API version with explicit allowlists.
- Define the gateway's responsibilities in TLS, authentication, authorization, CORS, CSRF, rate limiting, and request controls.
- Understand how to propagate identity and headers across multiple proxies without trusting client-supplied data.
- Design appropriate timeouts, retries, circuit breakers, body limits, caching, and error handling.
- Protect gateways against path confusion, request smuggling, SSRF, header injection, and data exposure.
- Establish logging, tracing, metrics, and security testing procedures for gateways.

## 1. What is an API gateway?

An API gateway is a managed entry point for a system's APIs. Clients send requests to the gateway; the gateway checks shared policies, selects the target service, forwards the request, and returns the response. Gateways typically sit in front of one or more backend services.

In a web application, the browser might call a public API hostname, such as https://api.example.test. The gateway receives those requests and routes them to the appropriate services:

- /api/v1/accounts/* to Account Service.
- /api/v1/orders/* to Order Service.
- /api/v1/catalog/* to Catalog Service.

A gateway helps centralize API-boundary policies such as TLS, token validation, rate limiting, request size limits, CORS, request ID generation, and routing. It can also aggregate responses or translate protocols when the architecture has a clear need.

A gateway does not automatically make the backend secure. If downstream services trust every request arriving from the internal network, attackers can bypass the gateway if they find a direct access path. Every service must still verify service identity, enforce business authorization, validate data, and handle errors safely.

### 1.1. Position in the architecture

~~~mermaid
flowchart LR
    B["Browser / Mobile Client"] -->|HTTPS| E["Edge / CDN / WAF"]
    E --> G["API Gateway"]
    G -->|mTLS / service identity| A["Account Service"]
    G -->|mTLS / service identity| O["Order Service"]
    G -->|mTLS / service identity| C["Catalog Service"]
    A --> D[("Account DB")]
    O --> D2[("Order DB")]
    C --> D3[("Catalog DB")]
    G --> M["Logs / Metrics / Traces"]
~~~

Typical flow:

1. Client connects to the public hostname over HTTPS.
2. Edge or CDN accepts the connection and applies perimeter policies if configured.
3. API gateway validates host, route, method, request limits, and applicable authentication policies.
4. Gateway forwards the request to the backend over a controlled internal network, typically using TLS or mTLS.
5. Backend verifies identity and resource permissions, then executes business logic.
6. Gateway returns the response and emits telemetry stripped of sensitive data.

Edge, WAF, and gateway may be deployed within the same platform, yet ownership of each policy must be clearly delineated. A CORS header added at both the CDN and the gateway can produce an invalid response; two uncoordinated rate-limit layers can mistakenly lock out legitimate clients.

### 1.2. Trust boundaries

Each leg of a request has a different level of trust:

| Boundary | Data to treat as untrusted | Required controls |
|---|---|---|
| Browser → Edge | URL, method, body, cookie, Authorization, Origin, forwarding headers | TLS, request validation, size limits, abuse prevention |
| Edge → Gateway | Headers added or preserved by proxies, source IP, protocol | Trust only authenticated proxies; normalize forwarding headers |
| Gateway → Service | Caller identity, token/claims, forwarded path and headers | TLS/mTLS, service identity, route allowlist |
| Service → Database | Object ID, tenant, filter, business data | Authorization, parameterized queries, transactions |
| Gateway → Telemetry | URL, body, headers, errors, and user identifiers | Redaction, access control, retention period |

Never consider a request trustworthy merely because it passed through the gateway. The gateway is a policy enforcement layer; the backend must still protect its resources.

## 2. Distinguishing API-layer components

| Component | Primary responsibility | Question to answer |
|---|---|---|
| Reverse proxy | Receives requests and forwards them upstream | Which server does the request go to? |
| Load balancer | Distributes requests across instances | Which instance is available? |
| API gateway | Manages API entry points, policies, routing, and telemetry | Who may call which API, under what limits? |
| Ingress controller | Exposes routes from outside into a cluster | Which host/path goes to which service? |
| Service mesh | Manages service-to-service communication | How do services authenticate and observe one another? |
| BFF | API tailored for a specific client type or experience | What data does the browser need and in what shape? |

One product may fulfill multiple roles. What matters is that deployment diagrams show where TLS terminates, where tokens are verified, where CORS is added, where rate limits are evaluated, and where logs are written.

### 2.1. API gateway and BFF

An API gateway typically provides shared policies and routing across multiple clients. A BFF is a backend layer designed specifically for a single frontend or client group, capable of aggregating data from multiple services and shaping responses for the UI.

For example:

- A Web BFF aggregates profile, display permissions, and order counts for a dashboard.
- A Mobile BFF returns leaner payloads and can support older app versions.
- The API gateway enforces TLS, common authentication, request limits, and routes requests to BFFs or services.

Avoid turning the gateway into a container for all business logic. If the gateway performs too many transformations, logic becomes scattered away from data-owning services and hard to test.

## 3. Routing design and API versioning

### 3.1. Allowlist-based routing

Routes should be explicitly declared by host, path, method, and upstream. Avoid accepting arbitrary upstream URLs from client queries, headers, or bodies.

Sample route table:

| Public route | Method | Upstream | Requirements |
|---|---|---|---|
| /api/v1/accounts/me | GET | Account Service | User session or access token |
| /api/v1/orders | GET, POST | Order Service | Authentication and corresponding permissions |
| /api/v1/orders/{id} | GET | Order Service | Permission check on specific order |
| /api/v1/catalog | GET | Catalog Service | May be public, rate limited |
| /health/ready | Internal GET | Gateway/health handler | Permitted only from monitoring network |

Public routes should not automatically map to all backend paths. Permitted methods must be defined and unlisted methods rejected. If a backend exposes admin, debug, or internal health endpoints, do not publish them merely because they sit under the same prefix.

### 3.2. Path normalization

Proxy and backend components may process paths differently. Differences such as double slashes, dots in paths, percent-encoding, backslashes, Unicode normalization, or multiple decodes can lead to route bypasses.

Principles:

- Normalize paths according to a single consistent rule before routing.
- Do not decode percent-encoding multiple times across layers.
- Reject ambiguous paths or invalid encodings unless required by the application.
- Do not use loose prefix matching where routes require segment boundaries.
- Enforce method and path under the same policy.
- Backends must apply rules compatible with the gateway; never let gateway and backend interpret the same URL as two different resources.

For instance, route /api/v1/admin should not accidentally allow /api/v1/administrator merely due to a string prefix check. Match path segments or use structured route templates.

### 3.3. Versioning

APIs can be versioned in the path (/v1, /v2) or via media types/headers. Whichever approach is chosen, establish a process:

1. Publish contracts and version support windows.
2. Deploy compatible backends before shifting traffic.
3. Allow old and new clients to operate concurrently during transition periods.
4. Track requests by version and client release.
5. Retire old versions after notice and measuring remaining usage.

The gateway can route /v1 and /v2 to different services or handlers, yet should not arbitrarily alter business semantics of requests to mask breaking changes.

## 4. TLS, proxies, and connection identity

### 4.1. TLS at edge and gateway

TLS protects data in transit. Many systems terminate TLS at a CDN or load balancer, then forward requests over an internal network to the gateway. If that downstream leg uses unencrypted HTTP, requests can be read or altered by components on that network.

Options:

- TLS from client to edge and continued TLS from edge to gateway.
- TLS from gateway to each service.
- mTLS between gateway and services to verify both endpoints of the connection.
- End-to-end TLS when architecture requires backends to terminate TLS themselves.

TLS termination at the edge does not mean downstream requests are inherently trustworthy. Control network paths, authenticate proxies, and protect forwarded headers.

### 4.2. X-Forwarded-* and Forwarded

Headers such as Forwarded, X-Forwarded-For, X-Forwarded-Proto, and X-Forwarded-Host typically describe original connection details. Clients can send these headers themselves.

The gateway should trust only values added by proxies on a configured trusted-proxy list. When receiving Internet requests:

- Strip or overwrite client-supplied forwarding headers.
- Trusted edges must record source address and scheme consistently.
- The gateway reads forwarding headers only from authenticated hops.
- Backends must not infer client IP from arbitrary headers.
- Do not use X-Forwarded-Host to construct absolute URLs or password reset links without host allowlist validation.

Otherwise, attackers can spoof IPs to evade rate limits, spoof schemes to generate insecure redirects, or corrupt logs and audits.

### 4.3. Host and authority validation

Accept only published hosts. Reject hosts outside the allowlist instead of generating redirects or callback URLs based on arbitrary Host values.

Validate Host at edge/gateway and in the application when Host affects tenants, absolute URLs, callbacks, or cookie domains. Never trust Host, :authority, or forwarded host merely because a request reached the backend.

## 5. Authentication and authorization

### 5.1. Gateway identity authentication

The gateway can verify access tokens or sessions before forwarding requests. For JWTs, verify at minimum:

- Signature using trusted keys and an allowlisted algorithm.
- iss matches the configured issuer.
- aud matches the target API receiving the token.
- exp and nbf (if present in the token) under a controlled clock policy.
- kid maps to the appropriate key in trusted JWKS.
- Token type and required claims match the usage flow.

Never merely decode a JWT and trust its payload. Base64 decoding does not verify signatures. Never accept algorithms chosen by the token outside policy; never fetch keys from arbitrary URLs or jku headers supplied by the token.

During key rotation, the gateway must support multiple valid keys across the transition window, cache JWKS with expiration, and handle rotation cleanly. If new keys cannot be fetched, policy must define explicitly when to reject requests rather than silently skipping verification.

### 5.2. Authentication is not authorization

The gateway can confirm a request carries a valid token with a scope such as orders:read. That is insufficient to conclude the user can view every order.

The backend owning the data must enforce object-level and tenant-level permissions:

- Does the user belong to the tenant containing the order?
- Does the user have a role allowing them to view this order?
- Is the order in a state allowing the operation?
- Are the returned data fields permitted for that role?

The gateway can enforce coarse-grained policies like requiring scopes or roles to reduce load, yet the backend must still enforce business authorization. Never treat a client-supplied X-User-Role header as proof of permissions.

### 5.3. Propagating identity to backends

Once the gateway has verified a token, it can forward the original token or generate an internal identity assertion. Each approach requires clear trust boundaries.

If using internal headers such as X-Authenticated-User:

- The gateway must strip any client-supplied headers of the same name.
- Only the gateway is permitted to generate that header.
- Backends accept traffic only from the gateway or authorized workload identities.
- Headers must have integrity protection via TLS/mTLS.
- Do not include sensitive claims or unnecessary personal data in headers.

An alternative is for backends to verify access tokens themselves. This increases service independence and reduces reliance on trusting a single gateway, yet requires consistent key and policy management. Choose a model per threat model; do not mix both approaches arbitrarily.

## 6. Browser sessions, cookies, and CSRF

### 6.1. Gateway with session cookies

For browser applications, the BFF pattern typically keeps access tokens on the backend and uses a session cookie for the browser. Cookies should be designed with appropriate attributes:

~~~http
Set-Cookie: __Host-session=<opaque-value>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Attributes:

- Secure: sends cookies only over HTTPS.
- HttpOnly: JavaScript cannot read cookies via document.cookie.
- SameSite: reduces cookies being sent in certain cross-site contexts.
- __Host- prefix: requires Secure, Path=/, and no Domain attribute per cookie prefix rules in supporting browsers.

Session cookies should be high-entropy opaque identifiers managed server-side with expiration and revocation mechanisms. Never embed long-lived credentials or business privileges directly into cookies without proper signing, rotation, and revocation design.

### 6.2. CSRF remains an application responsibility

Cookies are automatically sent by browsers according to cookie rules. Another website can trigger certain requests to an API even when its JavaScript cannot read the response. Therefore, CORS does not replace CSRF protection.

For state-changing endpoints using session cookies:

- Use session-bound CSRF tokens or an evaluated equivalent mechanism.
- Validate Origin and/or Referer per appropriate policy for unsafe requests.
- Use Fetch Metadata such as Sec-Fetch-Site as supplemental signals.
- Configure appropriate SameSite without treating it as the sole defense layer.
- Never mutate data via GET, HEAD, or OPTIONS.
- Require extra confirmation for sensitive operations such as email changes, permission updates, or payments.

The gateway can validate generic CSRF tokens/headers if the architecture places session and token ownership there. If backends own sessions or business logic, backends must validate tokens and permissions. Establish a clear contract between gateway and services so checks are neither skipped nor applied in conflicting ways.

### 6.3. BFF and tokens in the browser

When using a BFF, the browser calls the BFF with a session cookie and the BFF calls internal APIs with appropriate service or user-delegation tokens. CSRF defenses are required at the BFF because cookies are sent automatically. Do not store refresh tokens or long-lived access tokens in localStorage just to simplify the gateway.

## 7. CORS at the API gateway

### 7.1. Choosing one policy owner

CORS is enforced by the browser based on response headers. It can be configured at the gateway, edge, or application; what matters is having only one final responsible layer per route.

If both CDN and gateway add Access-Control-Allow-Origin, responses may contain multiple invalid ACAO values. If the gateway returns CORS headers for OPTIONS while the backend omits them on the actual response, the browser still blocks JavaScript from reading the response.

For each route, document:

- List of allowed origins.
- Allowed methods and request headers.
- Whether credentials are required.
- Which response headers are exposed.
- How OPTIONS is handled.
- Whether CORS headers appear on error responses.

### 7.2. Exact origin allowlist

Origin comparisons cover scheme, host, and port. Never use substring matching like endsWith("example.test") without parsing and verifying hostname boundaries. Never blindly reflect arbitrary request Origins.

Example policy:

| Origin | Decision |
|---|---|
| https://app.example.test | Allow if in allowlist |
| https://admin.example.test | Allow only on admin routes if required |
| http://app.example.test | Reject if environment uses HTTPS only |
| https://app.example.test.evil.test | Reject |
| https://app.example.test:8443 | Reject if port is not configured |
| null | Reject unless an opaque origin use case has been separately evaluated |

If responses vary by Origin, return Vary: Origin so caches distinguish responses. If a genuinely public route uses no credentials, wildcard may fit. If credentials are used, ACAO must be a specific origin and Access-Control-Allow-Credentials: true.

### 7.3. Preflight and actual requests

The gateway must handle OPTIONS preflight under the same route policy as actual requests. For example, a browser wants to send JSON and a custom header:

~~~http
OPTIONS /api/v1/orders HTTP/1.1
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

Example response:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, POST
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Access-Control-Allow-Credentials: true
Access-Control-Max-Age: 300
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
~~~

Do not require login cookies to process preflight; preflight requests do not carry the actual request's credentials. Actual requests must still undergo normal authentication and authorization.

### 7.4. CORS does not protect APIs from non-browser clients

curl, mobile apps, or server-to-server scripts are not subject to browser CORS enforcement. Callers can set arbitrary Origin headers. Therefore:

- CORS controls only whether the browser lets JavaScript read responses.
- Authentication determines caller identity.
- Authorization decides what the caller may do.
- CSRF protects authenticated requests using auto-sent cookies.
- Rate limits and abuse protection constrain API usage.

## 8. Security headers and web content

Gateways can add or standardize certain security headers, yet response types and owning applications must be identified.

| Header | Role | Notes |
|---|---|---|
| Strict-Transport-Security | Instructs browser to use HTTPS for policy duration | Enable only after HTTPS is stable across relevant hosts/subdomains |
| X-Content-Type-Options: nosniff | Prevents MIME sniffing in applicable contexts | Backend must still return accurate Content-Type |
| Referrer-Policy | Controls referrer info sent | Choose per privacy requirements |
| Content-Security-Policy | Restricts document content and script sources | Usually owned by the HTML application; do not apply one generic policy to all APIs |
| frame-ancestors | Controls which websites may embed documents | Suitable for HTML responses; does not replace authorization |
| Cache-Control | Controls HTTP caching | Personal responses typically require private or no-store depending on data |

CSP, Trusted Types, and output encoding help applications prevent XSS. An API gateway cannot fix an unsafe DOM sink in the frontend. The gateway can forward or add headers, yet CSP policies must align with actual scripts, styles, workers, frames, and resources of the application.

For JSON APIs, do not mechanically attach complex CSPs and assume XSS is solved. Focus on Content-Type, nosniff, CORS, caching, and authentication. For HTML served by a gateway/BFF, CSP policies must be tested on the exact pages with appropriate nonces/hashes.

HSTS includeSubDomains or preload has broad impact. Use only when every subdomain in scope supports HTTPS and rollback procedures have been evaluated.

## 9. Request controls at the gateway

### 9.1. Size and content-type limits

Limit request body, header size, header count, and request read timeouts. Each route can have distinct limits:

- JSON API: small body, strict schema.
- Upload: size, file type, timeout, and dedicated storage.
- Webhook: body limit and provider signature verification.
- GraphQL: depth, complexity, batch size, and execution time limits.
- Search: query length and result count limits.

Never trust client-declared Content-Type as proof of valid content. Backends must parse and validate bodies against schemas. For uploads, never rely solely on file extensions; verify data type, filename, storage location, and download permissions.

### 9.2. HTTP methods and headers

Allow only necessary methods per route. Reject unsupported methods and prevent unusual methods from falling through to default handlers.

Strip or properly handle hop-by-hop headers such as Connection, Keep-Alive, Transfer-Encoding, TE, Trailer, Upgrade, and headers listed in Connection. Do not forward client-supplied internal headers if backends could interpret them as identity or policy.

Never trust X-User, X-Role, X-Tenant, X-Forwarded-For, or similar headers from the Internet. The gateway must strip client-sent values and add verified data only when permitted by internal contracts.

### 9.3. Request smuggling

Request smuggling occurs when proxies or servers interpret HTTP request boundaries differently. Notable cases involve inconsistent handling between Content-Length and Transfer-Encoding, or differing parsers across multiple hops.

Defenses:

- Use supported proxy and server versions kept up to date with patches.
- Normalize and reject requests with ambiguous framing.
- Do not forward hop-by-hop headers verbatim.
- Maintain consistent HTTP parsers and protocol translation across hops.
- Test the full edge → gateway → backend chain, not just individual components.
- Never roll a custom HTTP parser or assemble requests via string concatenation.

## 10. Rate limiting and abuse prevention

### 10.1. Limit classification

Rate limits can be keyed on:

- Source IP verified via trusted proxies.
- User ID or tenant after authentication.
- API key or client identity.
- Route and method.
- Request cost, such as search or export.
- Total traffic of a tenant or the entire system.

Do not use IP as the sole key for all APIs. Multiple users can share NAT; attackers can rotate IPs; client-sent IP headers can be forged if proxies do not normalize them.

### 10.2. Token bucket

Token bucket is a common implementation. A bucket has maximum capacity B and refills at rate r tokens per second. Requests consume tokens by cost. When tokens are insufficient, the gateway rejects or delays requests per policy.

Illustrative policy:

| Route | Illustrative limit | Key |
|---|---|---|
| GET catalog | 120 requests/minute | IP or client identity |
| POST login | 5 attempts/minute | IP combined with normalized account identifier |
| POST order | 20 requests/minute | User + tenant |
| Export report | 2 requests/5 minutes | User + tenant |
| Internal health check | Per monitoring system | Service identity |

These are illustrative values, not recommendations to apply verbatim. Base them on traffic baselines, SLAs, and backend cost.

When throttled, return 429 Too Many Requests and Retry-After if a retry time can be determined. Never disclose information about other users in error bodies.

### 10.3. Distributed rate limiting

If the gateway runs multiple instances, per-instance in-memory counters do not enforce global limits. A client can spread requests across instances to exceed total quota.

Options:

- Shared store or distributed rate limiter.
- Per-instance quota allocation with explicit global bounds.
- Edge token bucket combined with user-level gateway policy.
- Quotas by tenant and backend cost.

Define behavior when the shared store fails: reject, fall back to reduced local quotas, or temporarily allow low-risk routes. Never apply a blanket fail-open mode across login, payments, and public endpoints.

## 11. Timeouts, retries, and circuit breakers

### 11.1. Per-hop timeouts

Requests traverse multiple components; total time must stay within client deadlines. Set distinct timeouts for upstream connection, request sending, response reading, and overall processing time.

Example:

- Gateway has an 8-second overall deadline for a read API.
- Upstream connection timeout is at most 1 second.
- Backend processing deadline is shorter than the gateway deadline.
- Gateway returns a controlled error when upstream exceeds its deadline.

Values must be grounded in actual latencies and SLAs. Overly long timeouts hold connections and resources; overly short timeouts cause false errors under high backend load.

### 11.2. Retries

Retries can amplify load when a backend is failing. Retry only when:

- The request is safely repeatable or carries an idempotency key.
- The error is transient and on the retryable error list.
- Remaining time fits within the deadline.
- Retry count is small, using backoff and jitter.
- Never retry authentication, authorization, or validation errors.

Never blindly retry order-creation POSTs. If the client does not know whether the first request was processed, retrying can create duplicate transactions. Use idempotency keys stored and verified by the backend.

### 11.3. Circuit breakers

A circuit breaker tracks upstream errors and temporarily pauses sending requests when a service exceeds an error threshold. After a wait window, a few probe requests are sent to check whether the service has recovered.

Common states:

- Closed: requests are forwarded normally.
- Open: blocks requests to the failing upstream and fails fast.
- Half-open: lets a small number of test requests through to verify recovery.

Circuit breakers must distinguish caller errors (4xx) from upstream errors (5xx/timeouts). Never trip a circuit merely because users submit invalid data. Also avoid overly sensitive circuits that isolate healthy services over brief error blips.

## 12. Caching and sensitive data

A gateway can cache public responses to reduce backend load, yet caching must accurately respect identity and response variants.

Never share-cache responses depending on:

- Session cookies or Authorization.
- User ID, tenant, or access permissions.
- Personalized headers.
- Payment, profile, or sensitive data.

For personal responses, consider Cache-Control: private or no-store per requirements. private prevents shared caches from storing responses while still allowing the browser's private cache; no-store instructs caches not to store responses. Choose policies matching data sensitivity and legal requirements.

If public responses vary by Accept, Accept-Language, or Origin, the Vary header must reflect factors affecting the response. Do not configure cache keys on arbitrary unbounded headers, which can cause cache poisoning or cache fragmentation.

Cache keys should strip meaningless queries/headers or normalize them intentionally. Never strip parameters that alter content or access permissions. Never use caching as a substitute for authorization.

## 13. SSRF, redirects, and outbound requests

A gateway sometimes calls upstreams based on configured URLs or client parameters. If clients can control target URLs, the gateway can become an SSRF vector.

Defenses:

- Use static route maps or controlled service discovery.
- Never let clients pass arbitrary upstream URLs.
- If external URLs must be called, allowlist scheme, hostname, and port.
- Block loopback, link-local, private, and metadata endpoints per threat model.
- Validate DNS resolution and defend against DNS rebinding in outbound flows.
- Handle redirects with bounds; never automatically follow redirects to disallowed hosts.
- Enforce egress firewalls and service identities.

Redirects from upstreams must also be evaluated. Never let responses return Location pointing to internal hostnames or disallowed hosts passed straight to the browser if doing so leaks topology or creates an open redirect.

## 14. WebSockets, streaming, and uploads

Not every API is a standard JSON request/response.

### 14.1. WebSockets

If the gateway supports WebSockets:

- Permit only required routes and origins.
- Authenticate during handshake and verify channel/topic permissions.
- Control lifetime, connection counts, and message counts.
- Limit frame sizes and message rates.
- Handle session revocation and close connections when identities expire.
- Never treat the Origin header as authentication; it is only a policy signal for browser clients.

Session cookies may be sent during handshake per cookie rules; evaluate CSRF-like cross-site WebSocket hijacking and enforce appropriate Origin/authorization checks.

### 14.2. Streaming and uploads

For streaming, SSE, or large uploads, the gateway must limit idle time, total duration, size, and concurrent connections. Do not buffer entire large files in gateway memory if the architecture supports streaming or direct uploads to secure storage.

When using signed upload URLs, the backend must generate URLs with appropriate scope, object key, content length/type, and expiration. The gateway should not turn into an open upload proxy to arbitrary URLs.

## 15. Observability and error handling

### 15.1. Request IDs and distributed tracing

Every request needs a correlation ID or trace context to link logs across edge, gateway, and backends.

- If accepting a request ID from a client, do not use it as a trusted identifier; generate a new internal ID or validate format and record it separately.
- Propagate trace context per the chosen standard.
- Never place tokens, cookies, or personal data in trace baggage.
- Limit request ID length and characters to prevent log injection.
- Log route templates instead of raw URLs containing IDs or sensitive queries when unnecessary.

### 15.2. Metrics

| Metric | Meaning |
|---|---|
| Request count | Traffic by route, method, status |
| Latency p50/p95/p99 | Response time by upstream |
| Upstream error rate | Rate of 5xx and timeouts from backend |
| 4xx rate | Caller, auth, validation, or route errors |
| Rate-limit count | Throttled requests |
| Auth failures | Invalid or expired tokens/sessions |
| Preflight count/failure | OPTIONS and CORS errors |
| Connection pool | Active and waiting connections |
| Circuit state | Upstream closed/open/half-open |
| Payload size | Request/response size distribution |

Metrics require bounded-cardinality labels. Never use raw user IDs, emails, or full URLs as labels as this increases cost and leaks data.

### 15.3. Safe logging

Do not log by default:

- Authorization headers.
- Cookies or Set-Cookie.
- Access/refresh tokens.
- CSRF tokens.
- Passwords, OTPs, or form contents.
- Upload bodies or responses containing personal data.
- Query strings with secrets or identifying information.

Log route template, status, latency, upstream name, release ID, request ID, and policy outcomes. When payload investigation is required, use controlled access processes, redaction, and short retention.

### 15.4. Error responses

The gateway should return consistent errors without exposing stack traces, internal hostnames, private IP addresses, database names, or upstream configurations.

Example error response:

~~~http
HTTP/1.1 502 Bad Gateway
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: 8b4d0c2a
~~~

~~~json
{
  "type": "about:blank",
  "title": "Upstream service unavailable",
  "status": 502,
  "requestId": "8b4d0c2a"
}
~~~

Error distinctions:

- 400: invalid request.
- 401: missing or invalid authentication credentials.
- 403: authenticated but unauthorized.
- 404: route or resource does not exist per policy.
- 405: unsupported method.
- 413: request body too large.
- 429: rate limit exceeded.
- 502: upstream returned invalid response or gateway-upstream error.
- 503: gateway or upstream temporarily unavailable.
- 504: upstream timeout.

Never pass backend statuses through mechanically if those statuses leak information or mislead callers. Yet keep contracts clear enough for clients to handle retries and authentication.

## 16. Limited reverse proxy configuration example

The Nginx configuration snippet below illustrates a fixed route to Order Service, body limits, timeouts, and forwarded headers. This is a baseline configuration to learn how policies are organized; adapt to topology, Nginx version, modules, and real policies before use.

~~~nginx
http {
    limit_req_zone $binary_remote_addr zone=api_per_ip:10m rate=10r/s;

    upstream order_service {
        server 10.20.0.15:8080;
        keepalive 32;
    }

    server {
        listen 443 ssl;
        server_name api.example.test;

        client_max_body_size 1m;
        client_header_timeout 10s;
        client_body_timeout 10s;
        send_timeout 15s;

        location = /api/v1/orders {
            limit_req zone=api_per_ip burst=20 nodelay;

            if ($request_method !~ ^(GET|POST)$) {
                return 405;
            }

            proxy_pass http://order_service;
            proxy_http_version 1.1;

            proxy_set_header Host order-service.internal;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $remote_addr;
            proxy_set_header X-Forwarded-Proto https;

            proxy_set_header Connection "";
            proxy_connect_timeout 1s;
            proxy_send_timeout 5s;
            proxy_read_timeout 5s;

            add_header X-Content-Type-Options nosniff always;
            add_header Referrer-Policy strict-origin-when-cross-origin always;
        }
    }
}
~~~

Notes on applying:

- The example omits TLS certificate/key config; add certificate, protocol, and cipher settings per organizational baseline.
- Upstream uses HTTP for illustration. Environments with network security requirements must use TLS/mTLS to upstreams.
- $remote_addr is trustworthy only if Nginx receives direct client connections or the real IP module is properly configured with trusted proxies.
- Rate limiting here is by IP and is only one layer. User/tenant-scoped APIs need separate limit keys after authentication.
- `if` in Nginx has context limitations; for large systems, use separate routes or a tested policy layer.
- This configuration does not yet cover CORS, JWT, CSRF, business authorization, request smuggling, or WebSockets.
- Do not apply `add_header` globally without understanding inheritance and response statuses; test headers on both errors and preflights.
- An Nginx reverse proxy does not automatically become a complete API gateway without policies, identity, telemetry, and operations.

## 17. Testing an API gateway

### 17.1. Routing tests

- Valid routes reach the correct upstream.
- Disallowed hosts are rejected.
- Paths closely resembling valid routes are not misrouted.
- Methods outside the allowlist return 405.
- Percent-encoded paths, dots, double slashes, and Unicode are handled consistently.
- Admin and internal health routes are not publicly exposed.

### 17.2. Authentication and authorization tests

- Missing, invalid-signature, wrong-issuer, or wrong-audience tokens are rejected.
- Expired or not-yet-valid tokens are rejected.
- Nonexistent kid and JWKS failures are handled safely.
- Insufficient role/scope is rejected.
- Authenticated users who do not own an object still cannot read or modify that object.
- Forged client headers X-User, X-Role, and X-Tenant do not alter identity.
- Backends cannot be called directly to bypass gateway policies.

### 17.3. CORS and CSRF tests

- Allowlisted origins are handled properly.
- Unknown origins, wrong schemes, wrong ports, fake suffixes, and null are rejected per policy.
- Preflight for valid methods/headers returns proper ACAO, ACAM, ACAH, and ACAC.
- Credentialed requests use specific origins; never combine wildcard with credentials.
- Error responses also include appropriate CORS headers if the frontend needs to read errors.
- State-changing requests using cookies must have CSRF protection.
- Simple cross-origin requests must not be considered blocked merely because the CORS response was blocked.

### 17.4. Limit and resilience tests

- Oversized bodies are rejected before consuming excessive resources.
- Overly long or too many headers are rejected.
- Upstream timeouts return consistent gateway errors.
- Retries do not create duplicate transactions.
- Circuit breakers open on upstream failures and recover per policy.
- Rate limits operate across multiple gateway instances.
- Uploads, streaming, and WebSockets enforce appropriate connection/frame limits.
- When Redis/JWKS/identity provider fails, the gateway fails open/closed per defined policy.

### 17.5. Logging and error detail tests

- Tokens, cookies, passwords, OTPs, and CSRF tokens are not logged.
- Request IDs are correlated between gateway and backend.
- Raw queries containing sensitive data do not appear in default logs.
- Error responses do not contain stack traces, internal hostnames, or upstream details.
- Metrics do not create high cardinality from user IDs or dynamic URLs.

## 18. Reference test matrix

| ID | Group | Scenario | Expected result |
|---|---|---|---|
| GW-01 | Routing | Valid route | Reaches right upstream |
| GW-02 | Routing | Unknown host | Rejected |
| GW-03 | Routing | Disallowed method | 405 |
| GW-04 | Routing | Ambiguous path encoding | Rejected or normalized consistently |
| GW-05 | Identity | Missing/bad-signature token | 401 |
| GW-06 | Identity | Wrong aud/iss/exp token | 401 |
| GW-07 | Authorization | User does not own object | 403 or 404 per policy |
| GW-08 | Header | Client forges X-User/X-Role | Forged values stripped |
| GW-09 | Proxy | Client forges X-Forwarded-For | Does not affect trusted client IP |
| GW-10 | CORS | Valid origin | Headers match policy |
| GW-11 | CORS | Origin outside allowlist | Cannot read response |
| GW-12 | CORS | Valid OPTIONS | Preflight succeeds |
| GW-13 | CSRF | Cookie request missing token | Rejected |
| GW-14 | Limits | Oversized body | 413 |
| GW-15 | Rate limit | Exceeds quota | 429 and Retry-After if applicable |
| GW-16 | Resilience | Upstream timeout | 504 |
| GW-17 | Resilience | Upstream errors | Circuit breaker per policy |
| GW-18 | Cache | Personal response | Excluded from shared cache |
| GW-19 | SSRF | Client requests arbitrary upstream URL | Rejected |
| GW-20 | Logging | Request with token/cookie | Secrets redacted |
| GW-21 | Error | Internal upstream failure | Response does not expose topology |
| GW-22 | Direct access | Calling backend bypassing gateway | Rejected by network/service identity |

### 18.1. PASS criteria

A test case passes only when the request is routed properly, policies are enforced at the right layer, backends cannot be bypassed, responses leak no data, and telemetry is sufficient for tracing without storing secrets. Record route, method, status, upstream, browser/client, request ID, and gateway version.

Never mark PASS merely because a valid request returns 200. Test negative cases, multiple tabs/clients, direct backend calls, and network dependency failures.

## 19. Design and operations checklist

### Design

- [ ] Clear diagram of edge, gateway, services, and trust boundaries.
- [ ] Route allowlist by host, path, method, and version.
- [ ] No client-controlled upstream URLs.
- [ ] TLS/mTLS specified at each hop.
- [ ] Trusted proxies and forwarding headers defined.
- [ ] Ownership defined for verifying tokens, sessions, and CSRF.
- [ ] Ownership defined for CORS and security headers.
- [ ] Backends still enforce business authorization.
- [ ] Body, header, timeout, and connection limits configured.

### Implementation

- [ ] Gateway and proxies kept patched.
- [ ] Secrets and keys managed outside public configurations.
- [ ] JWKS/key rotation has expiration and failure handling.
- [ ] Rate limits use verified keys and support multiple instances.
- [ ] Caches do not store private data unintentionally.
- [ ] Error responses expose no stack traces or topology.
- [ ] Logs redact cookies, tokens, passwords, and sensitive bodies.
- [ ] Backends accept traffic only from permitted sources/service identities.

### Operations

- [ ] Monitor latency, error rates, 429s, auth failures, and upstream health.
- [ ] Monitor circuit breakers and connection pools.
- [ ] Test failover, timeouts, retries, and key rotation.
- [ ] Have procedures to revoke credentials and keys.
- [ ] Have rollbacks for gateway configs and route versions.
- [ ] Have runbooks when identity provider, JWKS, or rate-limit stores fail.
- [ ] Review access permissions for logs, traces, and dashboards.

## 20. Common design mistakes

**Trusting all client headers.** Headers like X-Forwarded-For, X-User, or X-Tenant can be forged. Trust only data generated by verified proxies or gateways.

**Authenticating only at the gateway.** Gateway token verification does not prove a user may access a specific object. Backends must still verify business permissions.

**Using CORS as authorization.** Non-browser clients are not bound by browser CORS enforcement. APIs still require authentication and authorization.

**Using SameSite as the sole CSRF defense.** SameSite helps yet does not replace CSRF tokens, Origin checks, and confirmation of sensitive actions.

**Exposing all backend routes.** Internal, debug, and admin routes can be accidentally exposed. Use allowlists and test direct access.

**Retrying every request.** Retrying non-idempotent POSTs can create duplicate actions. Retries require policies by method, error type, and deadline.

**Caching responses with Authorization.** Shared caches can serve one user's data to another if keys or policies are wrong. Never cache personal responses by default.

**Using client IP as identity.** IPs can share NAT or be spoofed via forwarding headers. Rate limits should incorporate verified user, tenant, and client identities.

**Putting all business logic in the gateway.** Business logic becomes fragmented, hard to test, and hard to keep consistent. Keep cross-cutting policies at the gateway; let services own business logic.

**Skipping full proxy-chain testing.** Each proxy may look right alone while failing when combined due to parsing, forwarding, caching, or header bugs. Test the entire request path.

## 21. Self-check questions

### Question 1

What is the primary role of an API gateway?

A. Replace all authorization in the backend.  
B. Provide a managed API entry point, routing, and shared policy enforcement.  
C. Store all business data.  
D. Replace TLS.

**Answer: B.** The gateway centralizes routing and policies at the API boundary; services must still protect resources.

### Question 2

The gateway verifies a JWT has scope orders:read. What must still happen at the Order Service?

A. Nothing else needs to be checked.  
B. Verify the user has permission to view the specific order and belongs to the corresponding tenant.  
C. Trust any X-User-Role from the client.  
D. Allow access to all orders.

**Answer: B.** Scopes are usually coarse-grained permissions; object-level authorization belongs to the data-owning service.

### Question 3

When can X-Forwarded-For be trusted?

A. Always trust it because it is a standard header.  
B. When the header is generated/normalized by a configured trusted proxy and the request arrives from that hop.  
C. When the client sends it over HTTPS.  
D. When the value has an IPv4 format.

**Answer: B.** Clients can send this header themselves; trusted proxies must be identified.

### Question 4

Why does CORS not replace authentication?

A. CORS works only over HTTP.  
B. Non-browser clients are not subject to browser CORS enforcement.  
C. CORS always requires cookies.  
D. CORS encrypts responses.

**Answer: B.** CORS controls whether browsers let JavaScript read responses; it does not establish caller identity.

### Question 5

A browser calls an API with a session cookie and POSTs to modify data. Which defense is appropriate?

A. Enable wildcard CORS only.  
B. CSRF tokens and appropriate Origin/Fetch Metadata checks, alongside cookie policy.  
C. Change POST to GET.  
D. Check Content-Type only.

**Answer: B.** Cookies are sent automatically per browser rules; state-changing requests must be protected.

### Question 6

How should Access-Control-Allow-Origin be used on credentialed responses?

A. Always use *.  
B. Return a specific allowlist-verified origin and Access-Control-Allow-Credentials true.  
C. Return multiple origins in a comma-separated string.  
D. Ignore the request Origin.

**Answer: B.** Wildcards are invalid for credentialed CORS responses.

### Question 7

Why do backends still need authentication even when receiving requests only from the gateway?

A. Because the gateway cannot route.  
B. Direct access paths or misconfigurations can bypass the gateway; services must verify service identity and permissions.  
C. Because TLS does not work in internal networks.  
D. Because rate limits do not apply to backends.

**Answer: B.** Network location is not strong enough proof of identity.

### Question 8

What is the risk of retrying an order-creation POST?

A. Automatically lowers latency.  
B. Can create duplicate orders if the first request was processed yet its response was lost.  
C. Always blocked by CORS.  
D. Changes the JWT signature.

**Answer: B.** Use idempotency keys and safe duplicate handling.

### Question 9

When a gateway returns 429, which header can guide the client on when to retry?

A. Retry-After.  
B. Content-Security-Policy.  
C. Access-Control-Expose-Headers.  
D. X-Frame-Options.

**Answer: A.** Retry-After can indicate a retry timestamp or delay interval.

### Question 10

What does request smuggling typically involve?

A. Browser not saving cookies.  
B. Hops interpreting HTTP request boundaries inconsistently.  
C. JWT missing scopes.  
D. CSP missing nonces.

**Answer: B.** Normalize framing and test the entire proxy chain.

### Question 11

How should an API response depending on a session cookie be cached?

A. Public, max-age=86400.  
B. Use an appropriate private/no-store policy and exclude from shared caches.  
C. Cache by IP.  
D. Omit Vary and omit Authorization.

**Answer: B.** Shared caches can leak personal responses if keys/policies are wrong.

### Question 12

A gateway accepts an arbitrary upstream URL from a query parameter. What is the main risk?

A. SSRF to internal services or metadata endpoints.  
B. Increased CORS capability.  
C. Reduced request smuggling.  
D. Automatically enabling mTLS.

**Answer: A.** Upstreams should be selected from static route maps or controlled service discovery.

## 22. Key terminology

| Term | Meaning |
|---|---|
| API gateway | API entry point managing routing and shared policies |
| Reverse proxy | Proxy that receives requests and forwards them upstream |
| Upstream | Target service or server called by the gateway |
| BFF | Backend designed specifically for a frontend/client |
| Trust boundary | Boundary where data or identity must be verified |
| Authentication | Determining the caller's identity |
| Authorization | Deciding which resources/actions a caller may access |
| JWT | Token containing structured claims; signature and claims must be verified |
| JWKS | Set of public keys used to verify tokens |
| mTLS | TLS authenticating both client and server with certificates |
| CORS | Browser policy permitting JavaScript to read cross-origin responses |
| CSRF | Forging authenticated requests from a browser |
| Rate limiting | Restricting request frequency or cost |
| Circuit breaker | Mechanism that temporarily trips requests to failing upstreams |
| Idempotency key | Key enabling safe handling of potentially repeated requests |
| Request smuggling | Exploiting HTTP request parsing discrepancies across hops |
| SSRF | Causing a server to send requests to unintended destinations |
| Trusted proxy | Proxy configured to supply original connection information |
| Correlation ID | Identifier used to link logs and traces across services |

## References

- OWASP — [API Security Top 10](https://owasp.org/API-Security/): common risk categories when building and operating APIs.
- OWASP — [REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): authentication, authorization, methods, and securing REST APIs.
- OWASP — [Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): principles for resource-level permission checks.
- OWASP — [Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF defense for cookie-based applications.
- OWASP — [HTTP Headers Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html): HTTP security headers and implementation guidance.
- OWASP — [Server Side Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): outbound request controls and SSRF prevention.
- IETF — [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP method, header, and response semantics.
- IETF — [RFC 9112: HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): HTTP/1.1 framing and parsing.
- IETF — [RFC 9700: Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth 2.0 security practices.
- MDN — [Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/CORS): CORS mechanism in browsers.
- MDN — [HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Cookies): cookie attributes and browser handling.
- NGINX — [Reverse proxy](https://docs.nginx.com/nginx/admin-guide/web-server/reverse-proxy/): configuring upstream proxies.

An API gateway is an important policy enforcement layer at the API boundary. Good design coordinates the gateway with the edge, browser, identity provider, and backends; verifies identity at every boundary, keeps business authorization in the data-owning services, and tests both legitimate flows and rejected cases.
