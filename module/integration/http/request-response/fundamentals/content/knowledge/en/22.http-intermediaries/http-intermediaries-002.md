# API gateways, load balancing, and host- or path-based routing

When an application has only one server, an HTTP client typically connects to one domain name, sends a request, and reads a response. However, a real platform may have dozens of services: order management, customers, payments, static files, and reporting. Users still want to call intuitive URLs like `https://api.example/v1/orders/42` or `https://static.example/assets/logo.svg`, rather than knowing the IP address, port, and health of each backend.

**API gateways** and **load balancers** are two key mechanisms for solving that problem. A gateway typically provides the API entry point and enforces shared policies; a load balancer picks one of the backends able to serve a request or connection. At the HTTP layer, these components can route by **host/authority**, **path**, method, and other criteria. Yet correct routing is not as simple as checking `path.startsWith("/api")`: you must also account for HTTP version, URI encoding, proxy trust, rewrites, backend health, credentials, and safe retryability.

This lesson belongs to the **HTTP Intermediaries** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. We connect knowledge of URLs, methods, status codes, headers, bodies, protocol versions, and connections with analyzing redirects, content negotiation, caching, and transport errors in a multi-service system.

After this lesson, you will be able to:

- Distinguish API gateway, reverse proxy, ingress, **L4** load balancer, and **L7** load balancer by function.
- Trace a request/response path from public URL to virtual host, route, upstream pool, and backend.
- Explain **Host/`:authority`** and **path prefix** matching, precedence, fallbacks, rewrites, and canonical URLs.
- Describe load-balancing algorithms, health checks, service discovery, sticky sessions, and graceful draining.
- Explain a gateway's impact on authentication, authorization, quotas, rate limiting, CORS, caching, compression, and tracing.
- Analyze `400`, `404`, `421`, `429`, `502`, `503`, and `504` hop by hop.
- Identify security flaws from inconsistent host/path handling, spoofed `Forwarded` headers, POST retries, request smuggling, or cross-account cache mixing.
- Build a Java 11 routing example **without network connections** to separate route selection from actual HTTP transport handling.

## 1. API gateway, reverse proxy, and load balancer: where do they overlap?

First, distinguish **role** from **deployed product**. A single software process can fulfill multiple roles; there is no rule saying "if it's a gateway, it can't load-balance."

| Component | Core responsibility | Must it inspect HTTP method/path? |
|---|---|---|
| **Reverse proxy** | Accepts requests at a public address and creates/forwards requests upstream | Usually yes, if operating at the HTTP layer |
| **API gateway** | API entry point; routing plus authentication, quotas, versioning, policy, observability, and sometimes interface transformation | Usually yes |
| **L4 load balancer** | Distributes connections/flows at the transport layer based on address, port, protocol, and target health | **Not necessarily** |
| **L7 load balancer** | Distributes HTTP requests by host, path, headers, method, or configured criteria | Yes |
| **Ingress / edge gateway** | Infrastructure service entry point; may handle TLS, virtual hosting, routing | Implementation-dependent |
| **Service mesh proxy** | Inbound/outbound proxy between services providing policies, balancing, observability | Usually HTTP-aware |
| **CDN / edge cache** | Serves content close to clients and caches validly; may forward requests to origin | Can double as reverse proxy/gateway |

**An API gateway is not just "a load balancer with a few extra headers."** A gateway typically owns the **API contract**: who is allowed to call, in what format, with what quota, and which endpoints belong to which version. Meanwhile, a load balancer might simply pick a backend from a pool without intervening in the application contract.

### 1.1. Combined model

~~~mermaid
flowchart LR
    C["Client"] --> E["Edge / TLS"]
    E --> G["API gateway"]
    G -->|"Host + path route"| R{"Selected pool"}
    R --> O1["orders-1"]
    R --> O2["orders-2"]
    R --> U1["users-1"]
    R --> U2["users-2"]
~~~

In the diagram, the gateway **selects the service group** via a route; a load-balancing policy **selects an instance** within that group. For example:

~~~text
Host: api.example
Path: /v1/orders/42
    → route: orders-api
    → pool: orders
    → instance: orders-2
~~~

These are **two separate decisions**: *which service to send to* and *which replica to send to*. Picking a healthy instance will not save a request routed to the wrong service.

### 1.2. Reverse proxy and forward proxy

A gateway at the public edge normally acts as a **reverse proxy**. Conversely, a **forward proxy** represents the client side when accessing external resources, usually configured separately by the client.

~~~text
Forward proxy:
  Client → client network's proxy → target website

Reverse proxy / API gateway:
  Client → public service address → internal backend
~~~

Both can appear in the same journey. An HTTP client inside a corporate network may go through a company forward proxy and then hit a public API gateway. Do not infer proxy type merely from the presence of an extra hop.

## 2. Path of an HTTP request in a multi-service architecture

Suppose a system exposes:

~~~text
https://api.example/v1/orders/42?view=summary
~~~

The gateway receives the request and uses an illustrative routing table:

| Public host | Path condition | Route | Upstream pool |
|---|---|---|---|
| `api.example` | `/v1/orders` and sub-segments | `orders-route` | `orders-service` |
| `api.example` | `/v1/users` and sub-segments | `users-route` | `users-service` |
| `api.example` | `/v1/reports` and sub-segments | `reports-route` | `reports-service` |
| `static.example` | `/assets` and sub-segments | `assets-route` | `static-service` |
| Unaccepted host | Any | **Reject** | No upstream selected |

A plausible lifecycle:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as API gateway
    participant B as Orders instance
    C->>G: GET /v1/orders/42?view=summary
    Note over G: Validate authority, route, policy
    Note over G: Select orders-service + healthy instance
    G->>B: GET /orders/42?view=summary
    B-->>G: 200 + JSON
    Note over G: Inspect/transform headers if needed
    G-->>C: 200 + JSON
~~~

Here, the gateway **rewrote the path** from `/v1/orders/42` to `/orders/42` according to a hypothetical upstream contract. A gateway is not required to rewrite: some systems keep the full path intact and let the backend understand the `/v1` prefix.

### 2.1. One logical request, multiple hops

In the exchange above:

- Client ↔ gateway is **one HTTP hop**.
- Gateway ↔ backend is **another HTTP hop**.
- The two hops can use different versions (HTTP/2 and HTTP/1.1), different TLS policies, and different connection pools.
- The client sees the **public** URL; the backend may see a path/authority transformed by the gateway.
- The response received by the client may be generated by the backend, the gateway, or a valid cache.

A gateway cannot simply copy raw bytes from the inbound socket to the outbound socket when protocol conversion, TLS termination, chunked framing, rewriting, or response transformation is involved.

### 2.2. Distinguishing gateway forwarding from redirects

When a gateway forwards `GET /v1/orders/42` to the backend, the client **does not receive a redirect status**. By contrast, if the server returns:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://api.example/v2/orders/42
Content-Length: 0

~~~

then the client receives `308` and can make a **new request** per its redirect policy. `Location` is an instruction in the response, not a description of which upstream the gateway picked internally.

## 3. L4 and L7 load balancing: picking connections or picking HTTP requests?

### 3.1. Layer 4 load balancer

An **L4** load balancer can distribute TCP connections or transport flows based on source/destination address, port, and backend health **without needing to understand HTTP paths**.

~~~text
TCP client:52344 → public-api:443
    → select backend endpoint A
    → forward transport traffic per L4 architecture
~~~

If the load balancer does not terminate HTTP or TLS, it **cannot inherently see** `GET /v1/orders` or `Host` inside encrypted HTTPS requests. Therefore, do not configure "route `/v1/users` on a pure L4 load balancer" if it lacks L7 or TLS/HTTP inspection capability.

Some appliances can use TLS-layer info, such as SNI when visible, to route before decrypting HTTP. However, **SNI is not the same as HTTP `Host`** and carries no path. SNI visibility also depends on the TLS deployment and metadata protection mechanisms.

### 3.2. Layer 7 load balancer

An **L7** load balancer understands HTTP requests once the connection/protocol is handled. It can select an upstream by:

- `Host` or `:authority`.
- Path prefixes such as `/v1/orders`.
- Methods like `GET` or `POST`, when policy requires.
- Parsed and permitted fields or query parameters in configuration.
- Cookie/session affinity, rollout policies, or trusted metadata.

**The more signals used for routing, the more consistent parsers and trust boundaries must be.** Never have one layer route on raw path, an auth layer evaluate decoded path, and the backend normalize path differently.

### 3.3. Multiplexing affects instance selection

In HTTP/2 and HTTP/3, a single connection can carry **many HTTP streams**. To route individual requests to different upstreams, an L7 component must read the field block and choose a route **per stream/request**, not treat "one connection = one resource or one business endpoint."

An L4 device picking backends per connection cannot automatically distribute encrypted HTTP/2 streams across different services by path. This is why you must identify the operating layer before comparing load-balancing strategies.

## 4. Host-based routing: public authority and virtual hosting

**Host routing** selects a service based on the hostname/authority requested by the client. For example:

~~~http
GET /login HTTP/1.1
Host: accounts.example
Accept: text/html

~~~

and:

~~~http
GET /v1/orders HTTP/1.1
Host: api.example
Accept: application/json

~~~

Two requests may arrive at **the same IP address/edge**, yet the gateway routes them to different upstreams. This is the foundation of **name-based virtual hosting**.

### 4.1. HTTP/1.1 `Host`

In HTTP/1.1, `Host` is the critical request field identifying authority. A request missing `Host` or containing multiple invalid `Host` field lines must be handled per HTTP/1.1 rules rather than arbitrarily picking the first or last line.

~~~http
GET /v1/orders HTTP/1.1
Host: api.example

~~~

The value may include a **port**:

~~~http
Host: api.example:8443
~~~

The gateway must have clear **authority matching rules**, covering scheme, host, port, and IPv6 literals when supported. Hostnames are matched case-insensitively per DNS/URI semantics, which does not mean every byte of the request-target or all header values are case-insensitive.

### 4.2. HTTP/2 and HTTP/3 `:authority`

In HTTP/2/3, request-target information is represented via **pseudo-headers**. A logical field block might look like:

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /v1/orders/42?view=summary
accept: application/json
~~~

A gateway translating H2/H3 to HTTP/1.1 must construct a valid request-target and `Host` for the outbound hop. If authority info appears in multiple places, protocol consistency rules must be followed; never arbitrarily favor one conflicting value.

### 4.3. TLS SNI and HTTP authority

| Signal | Layer used at? | What can it decide? |
|---|---|---|
| DNS | Hostname resolution | Public endpoint address the client connects to |
| TLS SNI (when present) | TLS handshake | Selecting TLS context/certificate or assisting edge routing |
| HTTP/1.1 `Host` | HTTP request | Target authority and virtual host |
| HTTP/2/3 `:authority` | HTTP request field block | Request authority |
| Upstream pool | Gateway configuration | Internal endpoint chosen to connect to |

**SNI does not replace Host/`:authority`.** A TLS connection may be reused for multiple HTTP/2 requests under origin coalescing rules; a gateway should not assume every request on the connection shares the initial SNI authority. It must check whether the server is authorized to serve the requested origin and respond properly when mismatched.

### 4.4. Do not build public URLs from an untrusted Host

An anti-pattern:

~~~text
resetPasswordLink = "https://" + request.headers["Host"] + "/reset?token=..."
~~~

If the gateway/app accepts an unauthorized `Host: attacker.example`, an attacker can manipulate password-reset links or `Location` redirects. Mitigations include allowlisting public hosts, verified tenant mappings, configured canonical base URLs, and full authority validation.

### 4.5. Exact host, wildcard, and default host

An illustrative routing table:

| Host rule | Result |
|---|---|
| Exact `api.example` | `api-gateway-service` |
| Exact `admin.example` | `admin-service`, requiring strict policy |
| Wildcard `*.tenant.example` | Select tenant after validating issued domain |
| No match | Return error or explicitly defined default backend |

Do not assume all proxies automatically prioritize **exact > wildcard > default** identically across configurations. Many products have their own priority systems. You must **specify and test** matching order, especially where wildcards could cover sensitive hosts.

## 5. Path-based routing: prefix, exact, segment, and priority

Path routing uses the URI path component to choose an API. For example, on host `api.example`:

~~~text
/v1/orders/42      → orders-service
/v1/users/12       → users-service
/v1/reports/daily  → reports-service
~~~

It looks simple, yet **character-string matching** can differ from **path-segment matching**.

### 5.1. Why `startsWith("/api")` is not enough

| Path | Should it match segment prefix `/api`? |
|---|---|
| `/api` | Yes |
| `/api/orders` | Yes |
| `/apis` | **No** |
| `/api-v2` | **No** |
| `/Api/orders` | Depends on application-defined case/path rules |
| `/api%2Forders` | **Cannot be guessed** without defining how percent-encoding is handled |

Using just `path.startsWith("/api")` also routes `/apis` to the API. A **segment-boundary** prefix policy usually requires the path to equal the prefix or have a `/` immediately after the prefix.

Not every proxy uses segment-prefix matching by default. Configure matching explicitly and test against the product in use.

### 5.2. Exact path and prefix path

~~~text
Exact:
  /health        → health-handler

Segment prefix:
  /v1/orders     → orders-service
  /v1/users      → users-service

Fallback:
  no match       → 404 or configured fallback
~~~

**Exact match** is useful for health checks, static routes, or specific endpoints. **Prefix match** is useful for resource groups. If both `/v1` and `/v1/orders` exist, you must define which route wins when both match.

### 5.3. Route priority and longest-prefix

Example:

| Config order | Route condition | Upstream |
|---|---|---|
| 1 | `/v1/orders/admin` | `orders-admin` |
| 2 | `/v1/orders` | `orders` |
| 3 | `/v1` | `legacy-api` |

A policy may choose the **most specific prefix** (*longest matching prefix*). Another product may use explicit **priority**, **first-match**, or finer-grained rules. Do not let route configuration rely on undocumented assumptions.

A clear evaluation flow is usually:

1. Identify the matching virtual host.
2. List path rules that match under the defined normalization.
3. Apply the documented ordering/priority.
4. Select the route and its policies.
5. Select the upstream pool and then an instance.

When nothing matches, the system should have an **explicit fallback**: `404`, JSON error, static fallback, or an allowed default route. Never arbitrarily send unknown paths to the most privileged backend.

### 5.4. Does the query string determine the path route?

The URI:

~~~text
https://api.example/v1/orders?status=pending&page=2
~~~

has path `/v1/orders` and query `status=pending&page=2`. A **path-only** route must not treat `?status=pending` as part of the path prefix. Some gateways **can** route on query parameters, but that must be explicitly configured and parsed/canonicalized accurately.

When routing on query parameters, agree on how to handle repeated names, ordering, percent-encoding, and empty values. Never turn a query parameter into an authorization privilege.

## 6. URL normalization and path security: one request, many representations

Different HTTP layers can interpret the same URI differently if parsing is inconsistent. Cases to test:

~~~text
/v1/orders/42
/v1/orders//42
/v1/orders/../admin
/v1/orders/%2e%2e/admin
/v1/orders/%2Fadmin
/v1/orders%2Fadmin
~~~

What these forms mean depends on URI standards, percent-decoding rules, proxy configuration, framework, and route contract. **Do not assume they are all equivalent or all distinct across every system.**

### 6.1. Risk if layers disagree

Suppose:

- The gateway uses raw path and decides `/public/%2e%2e/admin` belongs to the `/public` route.
- The backend decodes and normalizes it to access `/admin`.

If the gateway permits the public route while the backend serves the admin resource, the authorization boundary is broken. This is a form of **path confusion/routing bypass**.

Mitigations:

1. Define a **canonical URI form** used for routing, auth, and caching; apply it consistently.
2. Use a standard URI parser and controlled percent-encoding rules; avoid multi-pass decoding.
3. Do not treat an encoded slash `%2F` as a segment delimiter unless the contract specifies it.
4. Reject ambiguous/dangerous forms per policy, especially when gateway and upstream use different parsers.
5. Test dot-segments, `//`, encoded characters, case sensitivity, trailing slashes, and Unicode.
6. Never protect a route with a raw string match while the backend uses a differently normalized path.

### 6.2. Host and path must be checked **together**

A request to `admin.example/v1/orders` differs from one to `api.example/v1/orders`. If the gateway matches only the path and routes to a sensitive service while ignoring the host, a normal public domain might accidentally reach internal features.

**The effective route key is usually the combination of authority + path + policy**, not "an arbitrary client-sent field." Even after route selection, authorization must still check principal, permissions, and tenant.

## 7. Path rewriting: public API and backend paths

A gateway may publish a stable public API while the backend only knows internal paths:

~~~http
GET /v1/orders/42?view=summary HTTP/1.1
Host: api.example
Accept: application/json

~~~

After selecting a route, the gateway may construct the upstream request:

~~~http
GET /orders/42?view=summary HTTP/1.1
Host: orders.internal
Accept: application/json

~~~

This is an **example of a specific rewrite contract**: stripping prefix `/v1` and replacing the upstream authority. It is not a mandatory HTTP rule for all API gateways.

### 7.1. What does rewriting affect?

- **Backend routing:** the backend must receive the path expected by its contract.
- **Request signatures:** if a signature covers path/host, rewriting needs a compatible verification design; you cannot assume the client's signature stays valid downstream.
- **Cache keys:** gateways/caches may key by public URI or another representation key; avoid mixing variants or tenants.
- **Logging:** record both the public URI and the upstream target while redacting sensitive data.
- **Redirects and links:** a backend generating absolute URLs from an internal host can misdirect clients.
- **Cookies:** `Domain`/`Path` in `Set-Cookie` must fit the URL the browser sees, not arbitrarily use a backend hostname.

### 7.2. Response Location must use a client-reachable URI

Backend returns:

~~~http
HTTP/1.1 201 Created
Location: http://orders.internal/orders/42
Content-Length: 0

~~~

If the gateway passes `Location` verbatim to the browser, the client may be unable to reach the internal hostname, or internal details leak. A sound design lets the backend/gateway **produce Location per the public API contract**:

~~~http
HTTP/1.1 201 Created
Location: https://api.example/v1/orders/42
Content-Length: 0

~~~

`201 Created` is not an automatic redirect command; `Location` identifies the newly created resource. If the backend wants the client to **GET** another resource after POST, use an appropriate redirect status such as `303 See Other` per HTTP semantics.

### 7.3. Cookie scope and TLS termination

The browser only knows the public host `api.example`. When the backend returns a session cookie:

~~~http
Set-Cookie: sid=REDACTED; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

The gateway must ensure the response reaching the browser has appropriate cookie attributes. If the backend sets `Domain=orders.internal`, a browser on `api.example` will normally reject the cookie due to mismatched domain scope.

When HTTPS terminates at the gateway and internal HTTP goes to the backend, the application must reliably know the **public scheme** so it does not issue downgrade redirects or drop `Secure`. Never take an externally supplied `X-Forwarded-Proto` as proof.

## 8. Picking an instance in an upstream pool: load-balancing algorithms

Once a route is selected, the gateway/load balancer typically has a **pool** of healthy backends:

~~~text
Route orders-service
  ├─ orders-1:8080
  ├─ orders-2:8080
  └─ orders-3:8080
~~~

**Picking a service** and **picking an instance** are two steps. Both may occur inside the same proxy, yet must be understood separately for debugging.

### 8.1. Round robin

Each eligible request is assigned to instances sequentially in rotation.

~~~text
Request 1 → orders-1
Request 2 → orders-2
Request 3 → orders-3
Request 4 → orders-1
~~~

Pros: simple and easy to observe when backends are fairly uniform. Cons: unaware of which requests cost more CPU/latency or which instance is currently busy.

### 8.2. Weighted round robin

When instances have unequal capacity, weights can be assigned:

| Instance | Configured weight |
|---|---:|
| `orders-1` | 3 |
| `orders-2` | 1 |

A weighted balancing policy aims to distribute load proportionally, **without guaranteeing every block of four requests strictly yields 3–1**. The exact algorithm, dynamic weights, readiness, and reconnections alter actual distribution.

### 8.3. Least connections / least requests

- **Least connections:** favors the backend with the fewest open connections as counted by the load balancer.
- **Least requests:** favors the backend with the fewest active in-flight requests, sometimes weighted.

In HTTP/2, one connection can carry many streams, so **counting connections does not equal counting requests**. For long-running tasks, streaming, or gRPC, pick an appropriate metric instead of assuming "fewer connections means less load."

### 8.4. Hashing and consistent hashing

A load balancer can pick an instance using a deterministic key, such as session key or object ID:

~~~text
hash(user-key) → select shard/instance per configuration
~~~

*Consistent hashing* is used to minimize how many keys move when the pool changes, depending on the algorithm. However, hashing **is not authentication**: clients must never be allowed to send `X-User-ID: admin` to get routed to an admin data shard.

### 8.5. Latency-aware and locality-aware policies

Some systems consider observed latency, zone/region, error rate, circuit breakers, or instance capacity. These are **product policies**, not mandatory HTTP features.

Before picking an algorithm, characterize the workload:

- Short requests or long-lived streaming?
- Uniform backends or stronger/weaker nodes?
- Local session state?
- Data residency or tenant locality constraints?
- Do health checks reflect actual readiness?

## 9. Health checks, readiness, and service discovery

A load balancer should not keep sending traffic to an instance that stopped serving. That requires a mechanism to **detect backends capable of accepting requests**.

### 9.1. Liveness differs from readiness

| Check | Question | Example |
|---|---|---|
| **Liveness** | Is the process still running / not deadlocked? | Check whether the server still answers a lightweight endpoint |
| **Readiness** | Is the instance ready to take current traffic? | Configuration loaded, required dependencies connected, basic resources available |
| **Active health check** | Load balancer actively sends probes | `GET /health/ready` per contract |
| **Passive health check** | Uses real traffic errors/latency to evaluate | Repeated connection failures, resets, or error responses |

A `/health/ready` endpoint might return:

~~~http
GET /health/ready HTTP/1.1
Host: orders.internal

~~~

~~~http
HTTP/1.1 200 OK
Content-Length: 2

OK
~~~

This is an **example health-check contract**: an instance can be deemed healthy when meeting configured status, body, and timing rules. There is no HTTP rule forcing every application to use `/health/ready` or `200` for every check.

### 9.2. A passing health check does not guarantee business requests succeed

A server may return `200` on `/health/ready` while the payment endpoint fails because a bank service is unresponsive. Conversely, failure of a non-critical auxiliary dependency should not necessarily eject the whole instance from the pool.

Keep health checks **lightweight and stable**, separate from endpoints with side effects, so probes do not accidentally create data or add load. Define thresholds for ejection/reinstatement, warm-up times, and hysteresis to prevent healthy/unhealthy flapping.

### 9.3. Service discovery and dynamic pools

In container/orchestrator environments, instances change IP and count. Gateways/load balancers update pools via:

- DNS with appropriate caching/refresh policies.
- A registry or control plane with a discovery API.
- Service mesh, orchestration, or dynamic configuration updates.

Never hardcode an ephemeral pod IP as a public URL. Every pool change must consider **readiness, draining, TLS identity, backend version, and reconnection behavior**.

### 9.4. Draining and graceful shutdown

When deploying a new version:

1. Mark the instance **not to accept new requests**.
2. Allow in-flight requests to finish within a time limit.
3. Signal stream/connection closure using the appropriate protocol mechanism.
4. Only then stop the instance.

HTTP/2 uses signals like `GOAWAY`, while HTTP/1.1 has its own persistent connection management. **`Connection: close` belongs only to HTTP/1.x**, not as a control mechanism for HTTP/2/3. For long streaming requests, apply appropriate deadlines and drain logic.

## 10. Sticky sessions: when a user's requests must return to the same instance

If session state is held **only in a backend's RAM**, a subsequent request routed to another instance may lose login state or workflow progress. A load balancer can use **session affinity/sticky sessions** to prefer the same backend for a duration.

~~~text
Browser has cookie LB_SESSION=abc
  → gateway maps abc to orders-2
  → next request can continue to orders-2
~~~

However:

- An affinity cookie is not an authentication cookie.
- Browser cookies can be lost, expire, or be blocked by policy.
- A backend can still die or be drained, so affinity **does not guarantee** always hitting one instance.
- Sticky sessions can skew load distribution and hinder scaling.
- If hashing by IP, many users can share a NAT IP, and IPs can change.

**A more resilient design** keeps backends relatively stateless, holding needed session/data in a controlled shared store. Sticky sessions can be helpful, but do not replace proper failover and session management.

## 11. An API gateway enforces policies, not blind trust in headers

An API gateway may be responsible for:

~~~mermaid
flowchart TD
    I["Inbound request"] --> V["Validate authority, path, method"]
    V --> A["Authenticate / authorize"]
    A --> Q["Quota / rate limit / policy"]
    Q --> R["Route + select healthy upstream"]
    R --> U["Forward HTTP message"]
    U --> S["Observe / transform valid response"]
    S --> O["Outbound response"]
~~~

This diagram shows **one plausible pipeline**, not a fixed order across all products. Actual ordering matters: if a cache serves a response before authentication/cache policies are checked properly, private data can leak; if rate limiting runs too late, the backend may already be overloaded.

### 11.1. Authentication and authorization

Request:

~~~http
GET /v1/orders/42 HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN
Accept: application/json

~~~

The gateway can validate the token via an authorized mechanism. Yet **identity authentication** alone is insufficient to allow reading every order. Authorization must also verify access by order ID, tenant, and scope—at the gateway, backend, or coordinated under a clear model.

Never accept:

~~~http
X-Authenticated-User: admin
~~~

sent by a client as proof of identity. If the gateway passes principal metadata to the backend, the edge must strip client-forged values, protect the upstream channel, and the backend must trust only configured gateways.

### 11.2. Rate limiting and quotas

A gateway can limit:

- Requests per principal/API key over a time window.
- Traffic per tenant/route.
- Concurrent requests or compute cost.
- Calls to sensitive upstreams.

When exceeded:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Length: 0

~~~

`429` indicates rate-limit exceeded; `Retry-After: 30` suggests waiting in **seconds**. Not every gateway returns `Retry-After`; clients need their own backoff and deadlines. Never use a self-declared client IP in `X-Forwarded-For` as the rate-limit key without verifying the proxy chain.

### 11.3. Response protection and CORS

For cross-origin browser fetch calls, a gateway may handle preflight:

~~~http
OPTIONS /v1/orders/42 HTTP/1.1
Host: api.example
Origin: https://app.example
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization

~~~

A policy allowing a specific origin may return:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example
Access-Control-Allow-Methods: GET
Access-Control-Allow-Headers: Authorization
Vary: Origin

~~~

This is an **illustrative CORS policy response**; with credentials, `Access-Control-Allow-Credentials` and browser policies must also be evaluated. **CORS is not authentication**: non-browser HTTP clients can still call the API, so the backend/gateway must enforce permissions independently.

### 11.4. API versioning and transformation

A gateway can route:

~~~text
/v1/orders/* → legacy-orders
/v2/orders/* → orders-v2
~~~

Or use an explicit media-type contract to pick a version, for example via `Accept`. Avoid inventing conflicting `X-Api-Version` headers alongside paths or media types without specifying **which signal wins**.

If a gateway transforms JSON, compresses/decompresses, or translates error codes, it must update `Content-Type`, `Content-Encoding`, `Content-Length`, `ETag`, and cache metadata as appropriate. Never modify a body while leaving stale metadata behind.

## 12. Caching, content negotiation, and routing

A gateway/CDN can return a cached response **without selecting a backend instance for the current request**. That is valid behavior when satisfying HTTP Caching rules.

### 12.1. Cache keys are usually more than URL paths

A response selected by:

~~~http
GET /docs HTTP/1.1
Host: docs.example
Accept-Language: vi
Accept-Encoding: gzip

~~~

with response:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Content-Encoding: gzip
Vary: Accept-Language, Accept-Encoding
Cache-Control: public, max-age=120
~~~

Caches must evaluate **target URI**, freshness, and variant selection via `Vary` per caching rules. Using only path `/docs` while ignoring host or relevant request fields can serve content for the wrong domain, language, or encoding.

### 12.2. Host-based routing does not automatically isolate caches

Two hosts:

~~~text
tenant-a.example/profile
tenant-b.example/profile
~~~

can share path `/profile` while belonging to different tenants. If a cache keys only on path without authority/required conditions, data can mix. **Tenant isolation cannot rely solely on a client-supplied custom header.**

### 12.3. Responses with Authorization and Cookie

Shared caches have special restrictions for requests carrying `Authorization`. For personal account data, responses commonly use:

~~~http
Cache-Control: private, no-store
~~~

`private` and `no-store` are cache directives with distinct semantics. Cookie requests/`Set-Cookie` do not automatically make every response uncacheable either; understand the full policy rather than inferring from one field's presence.

### 12.4. Compression and proxy transformations

A gateway may choose to compress responses per `Accept-Encoding`, but must ensure `Content-Encoding` matches the bytes transmitted. When converting HTTP/1.1 chunked to HTTP/2, the gateway must dechunk before sending DATA frames; **`Transfer-Encoding`** is transport/message framing, distinct from **`Content-Encoding`** representation metadata.

Do not abuse `Vary: Authorization` or `Vary: Cookie` as the sole safeguard for sensitive data; cache keys and authentication must be designed holistically.

## 13. HTTP/1.1 ↔ HTTP/2 ↔ HTTP/3: routing and connections

A gateway can receive:

~~~text
Client ── HTTP/2 over TLS ──> Gateway ── HTTP/1.1 ──> Backend
~~~

or:

~~~text
Client ── HTTP/3 over QUIC ──> Edge ── HTTP/2 ──> Service
~~~

### 13.1. Message format differences

**HTTP/1.1**:

~~~http
GET /v1/orders/42 HTTP/1.1
Host: api.example
Accept: application/json

~~~

**Logical HTTP/2/3 field block**:

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /v1/orders/42
accept: application/json
~~~

H2/H3 require lowercase field names, use pseudo-headers to represent request components, and have distinct frame/stream structures. The gateway must **construct a request conforming to the target version**, not copy the raw H1 request line.

### 13.2. Connection-specific headers do not traverse hops

In HTTP/1.1:

~~~http
Connection: X-Hop-Marker, close
X-Hop-Marker: edge-3
~~~

When forwarding, an intermediary must process `Connection` and omit nominated fields like `X-Hop-Marker` from the next hop. HTTP/2 and HTTP/3 **forbid H1-style connection-specific fields**, such as `Connection`, `Keep-Alive`, `Proxy-Connection`, `Transfer-Encoding`, and `Upgrade`. `TE: trailers` is a limited exception allowed in H2/H3 requests.

### 13.3. Connection reuse and request routing

A gateway may maintain a **connection pool** to backends. One persistent H1 connection can carry sequential requests; one H2 connection can carry many concurrent streams. This:

- Reduces the cost of opening new connections.
- Requires accurate timeout and draining handling.
- Does not eliminate route selection: each request still has its own target, method, and policies.
- Does not mean requests on the same connection necessarily belong to the same tenant.

An upstream H1 `Connection: close` response **does not force** the gateway to close the entire client HTTP/2 connection. Both legs have separate connection lifecycles.

## 14. Forwarded, Via, and identifying the original client

A gateway typically encounters multiple request identities:

~~~text
TCP peer seen by gateway: CDN address
Public client IP declared by CDN: external address
Authenticated principal: user or service
Tenant: governed by authorization contract
~~~

**These four concepts are distinct.** An IP is not an authenticated identity, and `Forwarded` is not a security token.

### 14.1. `Forwarded` and `X-Forwarded-*`

Example:

~~~http
Forwarded: for=192.0.2.10;proto=https;host=api.example
~~~

or:

~~~http
X-Forwarded-For: 192.0.2.10
X-Forwarded-Proto: https
X-Forwarded-Host: api.example
~~~

`192.0.2.10` is a **documentation address**, not a real client. These fields are only trustworthy when emitted by **configured trusted proxies** that stripped/normalized attacker-supplied external values.

### 14.2. Concrete trust boundary

~~~mermaid
flowchart LR
    U["Untrusted client"] --> C["Trusted CDN / edge"]
    C --> G["Gateway"]
    G --> B["Backend"]
~~~

A sound model:

1. The edge strips forwarded identity fields that clients are not allowed to control.
2. The edge adds actual hop and public scheme/authority data per policy.
3. The gateway only accepts metadata from an authenticated edge; if arriving directly from a client, do not trust those fields.
4. The backend only trusts principal metadata that the gateway is authorized to create and deliver over a protected channel.
5. Authorization verifies subject/scope/tenant/resource, not an unverifiable `X-User-Role`.

### 14.3. `Via`

~~~http
Via: 1.1 gateway.example
~~~

`Via` describes HTTP intermediaries participating in forwarding per the field's semantics, aiding chain diagnostics. However, it does not authenticate which proxy produced a value; do not grant access based on a `Via` line.

### 14.4. Correlation IDs and tracing

A gateway can generate or propagate request IDs/tracing metadata, such as W3C `traceparent`/`tracestate` for distributed tracing. Hops should correlate trace spans without logging raw `Authorization`, `Cookie`, or unnecessary personal data.

**Correlation IDs are observability tools, not credentials.** Client-supplied request IDs can be spoofed or collide; gateways must enforce length, format, and trust policies.

## 15. Common errors at gateways and upstreams

### 15.1. Read the status alongside the hop that produced it

| Status | Typical meaning | Possible producers and checks |
|---|---|---|
| `400 Bad Request` | Invalid request or unprocessable per HTTP rules | Edge/gateway parser, authority, header size/framing |
| `401 Unauthorized` | Missing valid credentials for the resource | Authentication middleware or origin; check `WWW-Authenticate` |
| `403 Forbidden` | Request understood but refused | WAF, authorization, policy at gateway or backend |
| `404 Not Found` | No matching representation/resource | Unmatched route or backend returned 404; must distinguish |
| `421 Misdirected Request` | Request sent over a connection unsuitable for this authority | HTTP origin/coalescing/TLS/connection routing |
| `429 Too Many Requests` | Rate limit/quota exceeded | Gateway or backend; check `Retry-After` if present |
| `502 Bad Gateway` | Gateway received an invalid upstream response while fulfilling request | Upstream protocol, TLS/DNS, response framing |
| `503 Service Unavailable` | Temporarily unable to handle request | No healthy instances, overload, maintenance, origin |
| `504 Gateway Timeout` | Gateway did not receive upstream response on time | Connect/read timeout, upstream latency, network |

**You cannot identify the emitting layer from the number alone.** A gateway may return `404` when no route matches, while a backend may also return `404` for a nonexistent order. Distinguishing the two requires logs, route name, upstream address, and traces.

### 15.2. 502, 503, and 504

A typical chain:

~~~text
Client → Gateway → orders-service
                ├─ Invalid upstream response → often 502
                ├─ No ready backend / overload → often 503
                └─ Upstream did not reply in time → often 504
~~~

This is a **common semantic classification**, while actual statuses depend on context and configuration. `504` does not prove the backend did not process the request: it may have committed a transaction while the response arrived too late.

### 15.3. Per-hop timeouts

A request involves multiple timers:

- TLS/transport connection establishment.
- Waiting for an available pool connection.
- Sending request headers/body upstream.
- Waiting for initial response headers.
- Reading response content/stream.
- Client's total deadline.

If the gateway has `timeout=5s` while the client deadline is `3s`, the client may give up before the gateway. If the backend takes `8s`, the gateway may emit `504` after `5s`; the backend keeps processing unless an effective cancellation mechanism exists.

### 15.4. Retries: do not multiply requests with side effects

A gateway retrying on connect failure while the client also retries on `504` can cause **retry amplification**. For `POST /payments`, the earlier attempt may already have created a transaction. Requirements:

1. Retry only when method/idempotency contracts permit.
2. Use backend-enforced idempotency keys when supported by the API.
3. Cap attempts, deadlines, and total retry budget.
4. Use backoff/jitter to avoid worsening overload.
5. Observe retries at **both client and gateway**.
6. Do not replay non-replayable streaming bodies.

There is no general HTTP status meaning "every POST may be resent immediately." `Retry-After` is a timing hint, not a substitute for idempotency.

## 16. Security in host/path routing and load balancing

### 16.1. Host header injection and virtual-host confusion

If a gateway accepts any `Host` and forwards to a sensitive backend via an unchecked fallback, a client may reach "internal" hosts with a spoofed name. Defenses:

- Allowlist public hosts/authorities.
- Default-**deny** route or intentional safe fallback.
- Separate tenant routing from authentication and authorization.
- Verify SNI/authority/HTTP origin consistency per policy.
- Never use unverified hosts for account recovery URLs or cache identity.

### 16.2. Path confusion and encoded paths

A raw path `/public/%2e%2e/admin` can be normalized differently across layers. The gateway must share one canonical path policy across **routing, auth, rewriting, caching**, and the backend. Otherwise, path traversal/routing bypasses can arise.

Never decode `%2F` into `/` at one layer while keeping it encoded at another. Test path casing, duplicate slashes, dot-segments, and trailing slashes.

### 16.3. Request smuggling from inconsistent framing

A suspicious HTTP/1.1 message:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example
Transfer-Encoding: chunked
Content-Length: 100

~~~

Senders must not emit messages containing both `Transfer-Encoding` and `Content-Length`. If gateway and backend disagree on request boundaries, **HTTP request smuggling** can occur.

Reject conflicting/invalid framing; when translating HTTP/1.1 ↔ H2/H3, parse/dechunk and construct proper outbound framing. **Stripping a header name while leaving chunk markers is insufficient.**

### 16.4. SSRF and open proxies

Gateways/backends with endpoints that fetch external URLs from user parameters can be directed at private networks or metadata services. Protections must apply on **every redirect hop**, after DNS resolution, and against the actual destination address per scheme/host/port/IP allowlists.

Do not let gateway routing turn into an **open forward proxy** for arbitrary clients just because a wildcard route exists. Restrict outbound destinations, usage permissions, and traffic.

### 16.5. Secret leaks in logs and policy metadata

Never log raw `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`, URL query tokens, or sensitive payloads in access logs/tracing. Useful logs include **route name, backend pool, status, latency, retry count, and validated correlation ID**.

An API gateway has broader privileges than a single small backend: hence the need for least privilege, configuration governance, auditing, and restricted admin access to the gateway.

## 17. Java 11+: simulating host/path route selection without network calls

The Java example below **opens no sockets** and does not implement a real reverse proxy. It takes a host and path **already validated/canonicalized under a hypothetical contract**, selects a route, and prints the chosen pool. We intentionally separate **routing decisions** from **load-balancing/protocol handling**.

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.util.List;
import java.util.Locale;

public class GatewayRoutingDemo {
    static final class Route {
        final String host;
        final String prefix;
        final String pool;

        Route(String host, String prefix, String pool) {
            this.host = host;
            this.prefix = prefix;
            this.pool = pool;
        }
    }

    // Illustrative config: ordering and specificity must be explicitly defined.
    static final List<Route> ROUTES = List.of(
        new Route("api.example", "/v1/orders/admin", "orders-admin"),
        new Route("api.example", "/v1/orders", "orders-service"),
        new Route("api.example", "/v1/users", "users-service"),
        new Route("static.example", "/assets", "static-service")
    );

    static boolean matchesSegmentPrefix(String path, String prefix) {
        return path.equals(prefix) || path.startsWith(prefix + "/");
    }

    // Inputs must be authority/path already validated and normalized by the HTTP layer.
    static String selectPool(String validatedHost, String validatedPath) {
        String host = validatedHost.toLowerCase(Locale.ROOT);
        for (Route route : ROUTES) {
            if (route.host.equals(host)
                    && matchesSegmentPrefix(validatedPath, route.prefix)) {
                return route.pool;
            }
        }
        return "(no route)";
    }

    public static void main(String[] args) {
        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://api.example/v1/orders/42"))
            .header("Accept", "application/json")
            .GET()
            .build();

        // Demo extracts host and path from the constructed URI; does not parse raw H1/H2.
        String host = request.uri().getHost();
        String path = request.uri().getRawPath();

        System.out.println(selectPool(host, path));
        // orders-service
        System.out.println(selectPool("api.example", "/v1/orders/7"));
        // orders-service
        System.out.println(selectPool("api.example", "/v1/orders-admin"));
        // (no route)
        System.out.println(selectPool("api.example", "/v1/orders/admin/9"));
        // orders-admin
        System.out.println(selectPool("static.example", "/assets/app.js"));
        // static-service
        System.out.println(selectPool("unknown.example", "/v1/orders"));
        // (no route)
    }
}
~~~

### 17.1. What does the example illustrate?

- Both host and path **are conditions** for route selection.
- Segment prefix `/v1/orders` does not match `/v1/orders-admin`.
- Specific route `/v1/orders/admin` is checked before general route `/v1/orders` because **we intentionally ordered them that way**. In real products, define explicit route priority/longest-prefix rather than relying on accidental ordering.
- A route can pick a **pool**, while the code does not yet pick a specific instance.
- Unknown hosts get `(no route)` instead of accidentally reaching a privileged service.

### 17.2. What the code omits and must not be assumed to do

1. `getRawPath()` does not perform security path canonicalization. The demo is only safe over pre-validated input; **never** run it directly on raw Internet requests.
2. It does not validate duplicate `Host`, SNI, `:authority`, port, IDNA, percent-encoding, or dot-segments.
3. It does not parse HTTP/1.1 wire bytes, accept connections, or enforce TLS, CORS, authentication, or authorization.
4. It does not perform path rewriting, healthy instance selection, rate limiting, retries, proxy caching, or stream forwarding.
5. It does not process `Content-Length`, `Transfer-Encoding`, trailers, request bodies, or HTTP/2/3 frames.
6. It carries no production routing rules, service discovery, or observability.

To build a real gateway, use an HTTP server/proxy framework supporting the required protocol and security rules, then test the entire pipeline. This example solely teaches **route matching**.

### 17.3. A small routing test matrix

| Host | Path | Expected per demo code |
|---|---|---|
| `api.example` | `/v1/orders` | `orders-service` |
| `api.example` | `/v1/orders/42` | `orders-service` |
| `api.example` | `/v1/orders/admin/9` | `orders-admin` |
| `api.example` | `/v1/orders-admin` | No match |
| `api.example` | `/v1/users/10` | `users-service` |
| `static.example` | `/assets/a.css` | `static-service` |
| `unknown.example` | `/v1/orders` | No match |
| `api.example` | `/v1/orders%2Fadmin` | Must inspect canonicalization; never rely on naive raw code for security decisions |

## 18. Debugging along the path: find the first failing hop

When a client reports "the API returns 404 even though the backend has the endpoint," do not immediately edit the backend. Draw the path first:

~~~text
Client
  → CDN/edge (TLS, virtual host)
  → API gateway (path route, auth, quota)
  → upstream pool (health check, balancing)
  → backend instance (endpoint / data)
  ← response back through the layers
~~~

### 18.1. Investigation checklist

1. **Public URL and method:** is it `https://api.example/v1/orders/42` or another host/path?
2. **TLS endpoint:** are DNS/SNI/certificate/ALPN right? Does any redirect change origins?
3. **Host/`:authority`:** does it match a virtual host? Are port, casing, wildcard, and default host right?
4. **Path rule:** are exact/prefix/regex, priority, and canonicalization right?
5. **Rewrite:** did upstream receive `/orders/42` or `/v1/orders/42`? Was the query preserved properly?
6. **Gateway policy:** did authentication, authorization, rate limiting, CORS, or WAF block before upstream?
7. **Upstream pool:** are there healthy instances? Are service discovery, readiness, and upstream TLS right?
8. **Balancing:** which instance was selected? Sticky sessions, zone, weight, or least-requests?
9. **Framing:** were H1/H2/H3 conversion, Content-Length, chunked, and body/stream transferred properly?
10. **Response source:** did the gateway generate 404/429/503 or did the backend return it? Was it a cache hit or stale response?
11. **Timeout/retry:** were there 502/504, retries, deadlines, and idempotency checks?
12. **Logs/tracing:** are secret-redacted request IDs, route names, upstream statuses, and elapsed times consistent on **both sides of each hop**?

### 18.2. Common symptom table

| Symptom | First suspect | Check |
|---|---|---|
| `404` on only one host | Virtual host mismatch | Host/authority, wildcard, default route |
| `404` at gateway, backend returns `200` directly | Wrong rewrite/prefix | Route priority, path backend actually received |
| `421` on HTTP/2 | Unsuitable authority/connection | Origin coalescing, SNI/TLS, virtual host policy |
| Unstable per-user `429` | Bad rate-limit key or principal | Auth source, trusted forwarded fields |
| `502` after deploy | Upstream handshake/protocol mismatch | Service port, TLS, HTTP version, response framing |
| `503` while instances are running | Readiness or pool discovery | Healthy endpoints, thresholds, route pool |
| `504` after POST | Upstream latency/timeouts | Deadlines, backend logs, whether transaction committed |
| Cookie works only when calling backend directly | Domain/Path/Secure/public scheme | Rewrites and `Set-Cookie` through gateway |
| Redirect to `orders.internal` | Location built from upstream host | Public base URL, trusted Forwarded |
| Vietnamese and English responses mixed | Wrong cache key/Vary | Accept-Language, authority, cache policy |
| HTTP/2 malformed header | H1 Connection/Transfer-Encoding leaked into H2 | Gateway protocol conversion |
| Admin path reachable from public host | Wrong wildcard/fallback/prefix or authorization | Host+path rule, principal/tenant policy |
| One instance always overloaded | Weights, sticky sessions, slow requests | Balancing algorithm, active requests, health |
| Retry storms when upstream overloaded | Both client and gateway retrying | Retry budget, backoff, deadlines |

## 19. Worked scenario exercises

### Exercise A — How do gateways and load balancers differ?

A system has a component that routes `/v1/orders` to the orders pool, then picks `orders-2` among three instances.

**Question:** How many logical decisions are there?

**Solution:** At least two: **route selection** picks the service/pool; **load balancing** picks the instance. One product may execute both.

### Exercise B — Does L4 read paths inside HTTPS?

A TCP load balancer does not terminate TLS and only forwards flows to backends.

**Question:** Can it automatically route `/v1/orders` and `/v1/users` to two services by HTTP path?

**Solution:** No, if it only operates at L4 and does not inspect HTTP after TLS. An HTTP-aware L7 proxy/gateway or suitable architecture is needed.

### Exercise C — Two hosts on the same IP

~~~http
GET / HTTP/1.1
Host: api.example

~~~

and:

~~~http
GET / HTTP/1.1
Host: admin.example

~~~

**Question:** Since they share an IP, must they go to the same upstream?

**Solution:** No. An L7 gateway can use **virtual hosts** to select different pools. Both authorities must be validated and routed per policy.

### Exercise D — Does prefix /api match /apis?

A gateway defines a **path-segment** prefix route `/api`.

**Solution:** `/api` and `/api/orders` match; `/apis` and `/api-v2` do **not** match. A naive `startsWith("/api")` behaves differently and may break the contract.

### Exercise E — Overlapping path rules

Rules: `/v1/orders` and `/v1/orders/admin`.

**Question:** Which route is selected for `/v1/orders/admin/5`?

**Solution:** If the policy is **longest matching segment-prefix**, `/v1/orders/admin` is chosen. However, verify whether the product uses that rule or configured priority/first-match.

### Exercise F — Encoded slash and path confusion

Request path `/v1/orders%2Fadmin` is interpreted differently by the gateway and the backend.

**Question:** Can you let the backend decide everything so the gateway skips validation?

**Solution:** No. Routing, auth, and backend must agree on canonicalization or reject ambiguous forms. Divergent parsers can cause routing bypasses.

### Exercise G — 201 Location is a backend URL

Backend returns:

~~~http
HTTP/1.1 201 Created
Location: http://orders.internal/orders/42
Content-Length: 0

~~~

**Question:** Why might the browser fail?

**Solution:** The internal upstream host may be unreachable externally. The backend/gateway should emit a **public** resource URI, such as `https://api.example/v1/orders/42`, per contract. `201` is not a redirect status.

### Exercise H — Weighted balancing

Two backends are assigned weights 3 and 1.

**Question:** Is it guaranteed that every four consecutive requests are split strictly 3/1?

**Solution:** No. Weights describe distribution tendencies per algorithm; instance health, policies, and scheduling affect actual outcomes.

### Exercise I — Least connections with HTTP/2

Backend A has one connection with 100 running streams; B has two connections with one stream each.

**Question:** Can you conclude A is less loaded than B just because it has one connection?

**Solution:** No. H2 multiplexes multiple requests/streams over a single connection; connection counts do not reflect active requests or processing cost.

### Exercise J — Health check

An instance returns `200` at `/health`, yet many business requests consistently return `500`.

**Question:** Can you assert the instance is completely healthy?

**Solution:** No. A health endpoint measures a defined condition; check readiness, dependency failures, and passive health metrics. Avoid side-effectful business logic inside health probes.

### Exercise K — Sticky sessions

The browser has an affinity cookie pointing to `orders-2`; that instance dies.

**Question:** Does the cookie guarantee the next request succeeds on `orders-2`?

**Solution:** No. You need failover/shared session state or an explicit session-loss policy. Sticky sessions do not replace fault-tolerant design.

### Exercise L — Rate limiting from X-Forwarded-For

Client sends:

~~~http
X-Forwarded-For: 127.0.0.1
~~~

**Question:** May the gateway bypass quotas thinking it came from localhost?

**Solution:** No. Headers can be spoofed by clients; only trust forwarded metadata from a trusted edge. Rate-limit keys should use properly verified identities/observations.

### Exercise M — API gateway handling CORS

A cross-origin browser calls an API with `Authorization`; preflight `OPTIONS` gets `403`.

**Question:** Can you conclude the Bearer token is invalid?

**Solution:** No. Preflight checks CORS policy for origin/method/request headers before the main request; it may have been blocked by CORS rules. API authentication must be debugged separately.

### Exercise N — Where is 404 coming from?

The client gets `404`; gateway logs show no upstream status.

**Question:** Is the error definitely caused by a missing endpoint on the backend?

**Solution:** No. The gateway may have found no matching route and returned `404` immediately. Check host/path/priority and routing policies first.

### Exercise O — 504 after payment POST

The gateway sent a POST, waited 5 seconds on the upstream, and returned `504` to the client.

**Question:** Should the client immediately re-POST?

**Solution:** Not by default. The backend may have committed while the response arrived late. Use an idempotency contract/transaction ID, status lookup, and sensible retry limits.

### Exercise P — HTTP/2 does not use Connection: close

A gateway tries to put into an H2 field block:

~~~text
connection: close
transfer-encoding: chunked
~~~

**Question:** Is this valid?

**Solution:** No. These are HTTP/1.1-style connection-specific fields forbidden in H2/H3. Translate framing/streams and manage connections using the newer version's mechanisms.

### Exercise Q — Cache mixing tenants

The gateway routes `tenant-a.example` and `tenant-b.example` correctly, but the shared cache key is just `/profile`.

**Solution:** Fixing routing alone is not enough. Cache keys/authorization and reuse policies must distinguish authority, principal, and required conditions; avoid serving personal data through an unsafe shared cache.

### Exercise R — Rewriting and request signatures

The client signs requests over path `/v1/orders/42`; the gateway rewrites it to `/orders/42` and sends to the backend.

**Question:** Can the backend verify the signature as if the path never changed?

**Solution:** Not by default. The signature specification must define signed components, verification boundaries, and how the gateway conveys verification results; never skip signature checks because of rewriting.

### Exercise S — Default route

A gateway has a wildcard catch-all route to `admin-service` when host matching fails.

**Question:** Is this a safe fallback?

**Solution:** Usually no. Invalid hosts/paths should be rejected or sent to an intentional, properly authorized fallback. Sending unknown requests to a privileged service widens the attack surface.

### Exercise T — Gateway and cached responses

A CDN returns `200` from a valid cached entry, with no request logged at `orders-service`.

**Question:** Did the gateway drop the request?

**Solution:** Not necessarily. A cache hit is a valid result when adhering to `Cache-Control`, `Vary`, authority, authentication, and HTTP Caching rules.

## 20. Operational checklists and references

### 20.1. When designing routing

1. **Public URL contract:** clearly define host/authority, path, scheme, port, and version.
2. **Host validation:** exact/wildcard/default with explicit priorities, allowlists, and invalid-host checks.
3. **Path matching:** exact/prefix/segment/regex and precedence must be documented.
4. **Canonicalization:** handle encoded slashes, dot-segments, double slashes, and casing consistently across routing/auth/backend.
5. **Rewrites:** what path does the backend receive, and how are public `Location` and `Set-Cookie` generated properly?
6. **Upstream pool:** healthy instances, weights, balancing algorithms, discovery, and failover.
7. **Sessions:** avoid binding critical state to a single instance; sticky sessions need fallbacks.
8. **Security:** upstream TLS, trusted Forwarded headers, authentication, authorization, and trustworthy rate-limit keys.
9. **Caching:** distinguish authority, `Vary` variants, private responses, and response transforms.
10. **Protocol:** HTTP/1.1 ↔ H2/H3 framing, hop-by-hop fields, and connection draining.

### 20.2. When debugging errors

1. Draw the actual path: client → CDN → gateway → route → pool → instance.
2. Inspect the **first hop** that differs from expectations, not just the final status.
3. Read method, URI, Host/`:authority`, post-rewrite path, and status at each hop.
4. Cross-reference route name, backend address, health, retries, timeouts, and secret-redacted logs.
5. Distinguish requests that were **forwarded**, **redirected**, **retried**, or served from **cache**.
6. Check for lost idempotency, credential leaks, cross-account cache mixing, or inconsistent parsers.

**Conclusion:** **An API gateway controls how requests are admitted and policies applied; host/path routing selects the service; a load balancer selects the backend instance.** These three functions may live in the same system, yet differ in semantics and troubleshooting. An HTTP path is only correct when authority, path, method, content, caching, credentials, and intermediate connections are handled consistently from the public URL to the backend and back.

### Normative documents and further reading

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): methods, statuses, proxies/gateways, routing, authority, authentication, representation metadata, and `Location`.
- [RFC 9110 — Section 7: Routing HTTP Messages](https://www.rfc-editor.org/rfc/rfc9110.html#section-7): target URI, authority, intermediaries, and message forwarding.
- [RFC 9110 — Section 3.7: Intermediaries](https://www.rfc-editor.org/rfc/rfc9110.html#section-3.7): proxies, gateways, tunnels, and HTTP intermediary roles.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): request-target, `Host`, framing, `Content-Length`, and `Transfer-Encoding`.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html): pseudo-headers, streams, routing/coalescing, and connection-specific fields.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): HTTP over QUIC, field sections, streams, and connection management.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): cache keys, `Vary`, `Age`, validators, and shared caches.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986.html): URI authority, path segments, dot-segments, and percent-encoding.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239.html): `Forwarded` syntax and proxy chain model.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585.html): `429 Too Many Requests` and additional codes.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): trust boundaries when passing Bearer tokens.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): `traceparent` and `tracestate` for distributed tracing, not authentication.
