# Reverse Proxy, Load Balancer, and API Gateway in the Processing Chain

A REST API returns **201 Created** for an order creation request locally. But once deployed behind a CDN, ingress, and API gateway, clients see **Location** pointing to an internal hostname, logins keep losing cookies, POST occasionally creates two orders, and when the backend hangs, clients sometimes get **502** and sometimes **504**. This is not merely a network configuration bug: **every intermediary layer participates in the HTTP contract, security, and resilience** of the API.

This lesson belongs to the **Deployment and Operations** chapter of the **INTEGRATION_API_REST** module. The goal is to design a consistent REST API spanning resources/URIs, HTTP methods and status codes, authentication, authorization, caching, rate limiting, idempotency, tracing, and testing across the **client → reverse proxy → load balancer → API gateway → Java/Spring service** chain.

## 1. Learning Objectives and Vocabulary

After this lesson, you will be able to:

1. Explain the differences between a **reverse proxy**, a **load balancer (LB)**, and an **API gateway**, even when a single product performs multiple roles.
2. Distinguish **L4/L7 load balancing**, TLS termination/pass-through, HTTP/1.1 keep-alive, and HTTP/2 multiplexing at connection/request boundaries.
3. Design the **Host, Forwarded, X-Forwarded-For, X-Forwarded-Proto** chain so the backend trusts only trusted hops.
4. Keep **URIs, Location, cookies, CORS, error codes, and OpenAPI server URLs** accurate under path rewriting and TLS offload.
5. Configure **health checks, readiness, draining, retries, timeouts, circuit breakers, and rate limits** without causing retry storms or duplicate transactions.
6. Write illustrative **Nginx and Spring Boot/Spring Security** configurations and identify Host-header poisoning, SSRF, and token forwarding vulnerabilities.
7. Test via the **real external path**, fault injection, HA, multi-tenant authorization, and observability traces.

### 1.1. Three Roles, Not Three Separate Product Categories

| Role | Core question | Typical responsibilities |
|---|---|---|
| **Reverse proxy** | Which application server gets the request? | Accepts client connections, forwards HTTP, TLS termination, host/path routing, body limits |
| **Load balancer** | Which replica/backend handles the request? | Selects upstream, health checks, load distribution, removes failing nodes, connection draining |
| **API gateway** | Which API policies apply before the service? | Resource/version routing, JWT/API key, rate limiting, quotas, CORS, controlled transforms, logging |

**Nginx, Envoy, HAProxy, cloud L7 LBs, Kubernetes ingress controllers, and Spring Cloud Gateway** can overlap in roles. A **gateway** can simultaneously act as the reverse proxy and load balancer for a group of services; you do not necessarily deploy three physical boxes named after each role. Classify by **responsibilities and trust boundaries**, not by product logos.

An **L4 LB** picks backends based on TCP/UDP connections and does not understand REST resources, paths, or JWTs without decrypting/intercepting traffic. An **L7 proxy/LB** understands HTTP methods, Host, URIs, headers, and statuses; it can route and rate-limit per request, but must handle HTTP semantics and sensitive data. With TLS pass-through, an L4 device generally cannot read headers inside TLS; when terminating TLS, that layer can inspect data and becomes a governed security boundary.

## 2. Tracing a Request Across Hops

Suppose a client calls **POST https://api.example.test/v1/orders**. Illustrative architecture:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant E as Edge reverse proxy
    participant G as API Gateway
    participant L as Service LB
    participant A as Orders API (Spring)
    participant D as Database
    C->>E: HTTPS POST /v1/orders
    Note over E: TLS, hostname, body limits
    E->>G: Trusted forwarding headers
    Note over G: AuthN, route, limit, trace
    G->>L: HTTP request + identity context
    L->>A: Select healthy replica
    A->>D: Transaction: create order + outbox
    D-->>A: COMMIT OK
    A-->>L: 201 + Location /v1/orders/{id}
    L-->>G: 201
    G-->>E: 201
    E-->>C: 201 Created
~~~

In the diagram, the **service LB** is shown separately for analysis; in Kubernetes, it may be a Service/sidecar or the gateway's discovery mechanism. Regardless of how many hops traffic traverses, the client sees **one public API contract**. Hops must preserve methods/bodies/statuses except for intentionally designed and tested transformations; do not silently turn an HTTP 409 from the service into 500, or turn a POST into a GET on retry.

### 2.1. End-to-End Properties to Track

| Property | Path / checkpoint | Common failure modes |
|---|---|---|
| **Scheme/Host/port** | Public HTTPS → TLS offload → upstream | Spring builds absolute URLs as http://orders:8080 |
| **Request path/query** | /v1/orders through each router | Double prefix stripping, lost query params, or wrong decoding |
| **Method/body/Content-Type** | JSON POST through gateway and service | Proxy rejects large bodies or fails to forward headers properly |
| **Authorization/Cookie** | Browser/client → gateway → API | Tokens logged or forwarded to untrusted services |
| **HTTP status/headers** | Service → gateway → edge → client | Wrong Location, stripped Retry-After, masked 401 challenge |
| **Trace context** | traceparent across all hops | A single request split into disconnected traces |
| **Connection/deadline** | Client → each proxy → service → DB | Gateway returns 504 while DB keeps running and COMMITs after deadline |

This is why testing controllers solely with MockMvc **is not enough**: it skips TLS offload, Host, rewrites, gateway policies, LB routing, connection timeouts, and proxy-generated errors.

## 3. Reverse Proxy: HTTP Ingress and Response Egress

A reverse proxy receives requests **on behalf of backends**, typically handling TLS certificates, HTTP versions, hostname routing, request size limits, compression/caching, and header forwarding. It may serve multiple services on one domain or multiple domains across a pool of IPs.

### 3.1. TLS Termination, Re-encryption, and Pass-through

- **TLS termination at the edge:** client uses HTTPS to the edge, which decrypts and forwards the request. If the internal hop uses HTTP, it requires a trusted network and appropriate protections; for stricter requirements, use **re-encryption between hops**, often combined with mTLS.
- **TLS pass-through:** the LB forwards the TLS stream without inspecting bodies or headers; routing typically uses IP/port or SNI within protocol and configuration limits. JWT/URI policies cannot be enforced at a hop that does not decrypt HTTP.
- **Internal mTLS:** verifies the **service/workload identity** of hops; it does not replace end-user authentication or resource-level authorization.

**X-Forwarded-Proto: https** does not by itself prove the upstream connection is encrypted. It merely describes the **public scheme observed by a trusted hop**. If a proxy or application accepts that header from the Internet, external attackers can trick the app into believing requests arrived over HTTPS or manipulate redirects and cookies.

### 3.2. Hop-by-Hop vs. End-to-End Headers

HTTP intermediaries manage their own connections and must not blindly forward fields that apply only to a single hop. Headers such as **Connection** and any fields listed in it, along with **Transfer-Encoding, Keep-Alive, and Upgrade**, must be handled according to HTTP version and semantics rather than copied arbitrarily. HTTP/2 imposes specific restrictions on connection-specific headers.

Conversely, many headers reflecting the API contract must be **preserved in a controlled way**, such as **ETag, If-Match, Cache-Control, Retry-After, WWW-Authenticate, Location, Content-Type, and Idempotency-Key**. A proxy may actively convert encodings or transfer framing, but must not distort representation or method semantics.

### 3.3. Path Rewriting Must Have a Single Source of Truth

Suppose the public route is **/api/v1/orders** while the backend uses **/v1/orders**. There are two clear choices:

1. **Gateway strips /api** before calling Spring, and Spring maps /v1/orders; public URLs are centrally managed at the gateway.
2. **Spring is aware of the /api context path**, and the gateway forwards the path intact; never strip twice.

If Spring returns **Location: /v1/orders/o-918** under option 1, clients receive a URI different from the public prefix unless the gateway reliably rewrites Location or the service constructs a **public relative URI** like **/api/v1/orders/o-918**. It is best to establish **one public resource URI contract** and verify it in integration tests; never patch it ad hoc per request Host.

**URI encoding** must be consistent: %2F in path segments, plus/space in queries, UTF-8, trailing slashes, and duplicate slashes can be interpreted differently by edge, gateway, and Spring. Avoid double decoding or differing canonicalization that could create divergence between security routing and business routing. Enforce method, path, and header/body size limits at the edge, while avoiding overly broad WAF rules that accidentally block valid OpenAPI endpoints.

## 4. Forwarded Headers and Trust Boundaries

Backends usually see only the **remote address of the nearest proxy** and an HTTP/TLS connection distinct from the public connection. So applications can build redirects, absolute URIs, cookies, and accurate logs, proxies use **Forwarded (RFC 7239)** or the common **X-Forwarded-For, X-Forwarded-Proto, X-Forwarded-Host, X-Forwarded-Port, and X-Forwarded-Prefix** headers.

~~~http
GET /v1/orders/o-918 HTTP/1.1
Host: orders.internal.example
Forwarded: for=203.0.113.42;proto=https;host=api.example.test
X-Forwarded-For: 203.0.113.42
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.test
X-Request-Id: req-918
~~~

These values are **examples**, not things Java/Spring verifies cryptographically. Clients on the Internet can also send these headers. **Prerequisite:** only allow trusted ingress/proxies to call the backend directly, **strip or overwrite client-supplied forwarded headers at the first boundary**, and define clear append/preserve rules across trusted proxies.

### 4.1. Rules for a Trusted Proxy Chain

1. At the **public edge**, reset **X-Forwarded-Proto and X-Forwarded-Host** from the verified TLS/Host request; never keep client-supplied values.
2. For **X-Forwarded-For**, build the chain from trusted peer addresses per policy; subsequent proxies append only after verifying the prior connection came from an authorized proxy.
3. At the **API gateway/backend**, consume these headers only if the network path guarantees requests come from a trusted hop; otherwise, **discard them**.
4. Never trust **x-user, x-role, or x-tenant-id** headers from a browser as a principal. Internal identity propagation requires service-to-service authentication, verified signatures/claims, and explicit policies.
5. Record the **client IP using a trusted proxy algorithm**, not by arbitrarily grabbing the first or last XFF element. IP is a weak operational/rate-limiting signal, **not authorization**.

If an intermediate proxy preserves **Forwarded** while generating **X-Forwarded-*** and the two sets disagree, Spring may misinterpret the scheme or host. Pick **one canonical convention**, test across multiple hops, and ensure values are regenerated consistently. Do not simply add headers at the final proxy while ignoring spoofing from the Internet.

### 4.2. Host-Header Poisoning, Redirects, and Cookies

Some frameworks generate absolute URLs from the request Host or forwarded host. If an external actor controls them, responses might contain:

~~~http
HTTP/1.1 302 Found
Location: https://attacker.example/reset-password?token=...
~~~

This is an **anti-pattern illustration**: password-reset links, OAuth callbacks, absolute Locations, confirmation emails, or OpenAPI URLs constructed from an untrusted Host. Choose the **public base URL from configuration** for sensitive links; accept only allowlisted Hosts, and let the trusted edge control forwarded headers.

Cookies are also affected by scheme/path/domain. Browsers send **Secure cookies** only over HTTPS; **HttpOnly** does not replace CSRF protection, and **SameSite** must balance cross-site UX. If the API sits behind /api but the backend sets a cookie with **Path=/internal**, browsers may omit the cookie on public routes. If you want a **__Host-** prefixed cookie, it requires **Secure; Path=/; and no Domain**. Test cookies against the **public HTTPS endpoint**, never extrapolate from local HTTP.

### 4.3. CORS, CSRF, and Proxy Forwarding

CORS is a browser policy governing cross-origin response reads, not an authentication mechanism. The gateway may handle **OPTIONS** preflights, but actual responses must carry consistent CORS policies. Never use **Access-Control-Allow-Origin: \*** with credentialed requests; use an explicit origin allowlist and handle **Vary: Origin** properly when responses vary by Origin.

A **cookie-backed API** must protect state-changing operations against **CSRF**, even when CORS is enabled at the gateway. A **Bearer JWT in Authorization** is not attached automatically by browsers like cookies, yet the API must still guard against XSS, token leakage, scope misuse, and resource-level authorization gaps. If a public path accepts both cookies and bearer tokens, do not globally disable CSRF just because some routes use JWT.

## 5. Load Balancer: Selecting Healthy Nodes and Draining Safely

**An LB is not just round-robin.** It must ensure requests go only to upstreams capable of executing them, detect when nodes lose readiness, balance load according to capacity, and pull nodes out of rotation before shutdown/deployment.

### 5.1. L4 Connection Balancing vs. L7 Request Balancing

| Aspect | L4 LB | L7 LB/proxy |
|---|---|---|
| Backend selection unit | TCP connection/flow | HTTP request/stream depending on implementation |
| Visibility | IP/port, connection state | Host, path, method, headers, HTTP status |
| TLS | Can pass through | Typically terminates or re-encrypts |
| Keep-alive / HTTP/2 | Multiple requests can share the chosen connection | Can route per request/stream |
| Use cases | Network flow distribution, simple/high-throughput | API routing, canary, header/rate policies |

**L4 connection balancing does not guarantee request balancing**: one HTTP/2 connection can multiplex thousands of streams while another sits nearly idle. Measure active requests, connection/stream saturation, and per-replica latency. For long-lived WebSocket/SSE/streaming connections, a single request can pin a connection for a long time; LB and gateway need dedicated timeouts, draining, and connection limits.

### 5.2. Choosing Algorithms by Workload

- **Round robin:** simple and effective when replicas are homogeneous and requests are short; unaware of a request holding a DB lock for 30 seconds.
- **Least connections / least outstanding requests:** fits variable-duration requests; raw connection count may not reflect in-flight work under HTTP/2 multiplexing.
- **Weighted balancing:** adjusts for replicas with different CPU/memory or 1–5% canaries; requires measuring true capacity.
- **Consistent hashing/affinity:** sends a key repeatedly to the same backend, helping cache locality; **does not** replace a shared session store or ensure idempotency if a node dies.

**Sticky sessions** can keep an HTTP session on the same replica, but during autoscale, failover, or node crashes, local state is still lost. In multi-replica Java Spring deployments, critical sessions require a **shared store** such as Spring Session Redis or a proper stateless bearer design; never mistake affinity for durable state.

### 5.3. Health, Liveness, Readiness, and Graceful Draining

**Liveness** answers whether the process needs to be restarted. **Readiness** answers whether the instance is ready to accept new requests. If the DB or IdP is briefly slow, a deep liveness probe can cause the entire cluster to enter a restart loop. Readiness should reflect essential serving capability with clear unready criteria; avoid uncontrolled dependencies on an upstream that trigger cascading evictions.

~~~text
ROLLING DEPLOY (illustrative):
1. New replica starts -> JVM warm-up, required dependencies verified.
2. Readiness PASS -> LB brings it into rotation.
3. Old replica transitions readiness to FAIL before shutdown.
4. LB stops sending new requests; drains active HTTP requests/streams.
5. Grace period allows in-flight operations and workers to finish; frees resources.
6. Terminate when grace period expires, observing unfinished operations.
~~~

Account for **endpoint/readiness propagation delay** from the orchestrator to the LB, proxy connection draining, and **terminationGracePeriod** relative to request deadlines. For jobs longer than the grace period, offload to a **durable queue/lease** rather than keeping an HTTP connection open for hours. Never let shutdown interrupt a committing payment and trigger a retry as a brand-new operation.

### 5.4. Retry Upstream Only When Safe

An LB may retry another node if **the connection was never established or upstream failed beforehand**; however, once a POST request has been sent, the first attempt may already have committed on the server before the response was lost. Automatically forwarding POST to a second replica can create **two orders or two transactions**, even when the retry happens at the proxy rather than in an SDK.

**GET/HEAD** are generally safer for bounded retries with deadlines, jitter, and cache controls. **PUT/DELETE** have idempotent intended effects yet still need ETag/version checks under concurrency. **POST/PATCH** must have explicit policies and idempotency contracts; never enable automatic retries merely because the HTTP status is 502/503/504. When clients send **Idempotency-Key**, all replicas must share a **durable operation store** to deduplicate; in-memory counters do not work across replicas.

## 6. API Gateway: Shared Policy Enforcement Without Replacing Domain Services

An API gateway is the logical entry point for clients, typically owning a **public API namespace**, selecting backends, and applying per-route policies. Gateways fit **uniform, early checks that do not depend deeply on domain data**:

| Gateway policy | Why it helps | What the service must still do |
|---|---|---|
| Route/version: /v1/orders → orders-service | Decouples public URLs from service discovery | Uphold resource/method/status contracts |
| Preliminary JWT, API key auth | Rejects invalid requests before hitting DB | Verify principal/scopes per trust boundary |
| Rate limits and body/header limits | Protects shared capacity against exhaustion | Business quotas, idempotency, concurrency limits |
| CORS/preflight | Consistent origin policy | CSRF for cookie writes, accurate response headers |
| Circuit breaker/timeouts | Sheds overloaded paths | Business state, async recovery/outbox |
| Metrics/tracing | Measures all traffic at the perimeter | Measure commits, domain outcomes, downstream calls |
| Canary/weighted traffic | Progressive version rollout | Backward-compatible API contracts and schemas |

**The gateway cannot know whether a user is allowed to view order o-918** if ownership lives in the DB. Inside the service, you still need **BOLA/IDOR checks** by tenant, owner, role, and resource state. Never enforce critical authorization only at the gateway while leaving the service open to all internal callers, because requests can arrive from workers, sidecars, or other network paths.

### 6.1. JWT/Identity Between Gateway and Backend

Two common models:

1. **Each service validates JWTs itself**: the gateway may perform preliminary checks to shed load, while the backend still validates signature/issuer/audience/lifetime/scope. Clear trust boundaries at the cost of extra verification work.
2. **Gateway issues an internal assertion**: the gateway validates public credentials, then forwards an identity assertion **signed or protected by mTLS plus verified identity policies**, and the backend trusts it only from the trusted gateway. The design must prevent spoofing/replay, control claim mapping, and verify the trust chain.

Never pass **X-User-Id: admin** straight from the browser to the backend as an identity. When propagating identity, the gateway must **strip client-supplied identity headers**, regenerate them from validated credentials, and the backend must verify them per contract. Never forward end-user bearer tokens to external hosts, analytics APIs, or unrelated webhooks; tokens carry **audiences and scopes** tailored to specific services.

**Issuer is not audience**: a JWT validly signed by the identity provider may still have been issued for a different API. The API resource server must verify **audience** per contract. Key rotation and JWKS cache outages need explicit policies; when unable to authenticate safely, do not silently let traffic through just because the gateway is degraded.

### 6.2. Multi-Layer Rate Limiting

The **edge** can rate-limit pre-authentication by trusted network/IP to curb abuse. The **gateway** limits by **verified client/tenant/operation**, while the **service** enforces voucher claim quotas, concurrency caps, or report budgets. With multiple gateway replicas, in-memory limiters per gateway **do not form a global quota**; use Redis/distributed limiters or an appropriate architecture if policies advertise system-wide limits.

Do not count **HTTP retries** as a new reward claim; business quotas must track **logical operations and transactions**. A valid request exceeding a rate limit should receive **429 + Retry-After**; a temporarily degraded service or limiter should return **503**, not be disguised as user abuse. When multiple rate-limiting layers operate together, limit headers must document their **scope**; never promise a single remaining count representing every tenant/global budget.

### 6.3. Single Source of Truth for OpenAPI and Error Contracts

Public API URIs are what clients use, not internal hostnames: OpenAPI **servers** and documented **Location, Link, pagination cursors, and webhook callbacks** must use the public base URL. Gateway routes must not invent undocumented API versions. When rewrites or prefixes change, update contract SDKs/docs in the same deployment.

For backend errors, the gateway should normally **preserve HTTP status codes and meaningful headers**, for example:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"https://api.example.test/problems/order-conflict",
 "title":"Order conflict","status":409,"code":"ORDER_CONFLICT"}
~~~

If the **gateway generates an error itself** (auth failure, rate limit, upstream unavailable), it should also return standardized **Problem Details** with type/code and trace ID, while **never spoofing domain errors**. The same client needs to distinguish **401 auth, 403 authz, 404 not found, 409 conflict, 429 throttled, and 502/503/504 proxy/dependency failures**. Consistently configure **WWW-Authenticate, Retry-After, Content-Type, and Cache-Control**, not just the JSON body.

### 6.4. Gateway Caching and HTTP Semantics

A gateway can cache **GET/HEAD** in accordance with Cache-Control/ETag/Vary, yet **must never cache tenant-specific representations as public**. **Authorization, Cookie, Accept-Language, queries, and filters** can alter responses, so cache keys and policies must be tightly defined. A cache sitting between two HTTP requests **does not guarantee read-after-write**; after POST 201, GET can hit stale cache if invalidation is misconfigured.

Never enable caching for **POST order creation**, responses containing secrets, or user profiles. If the gateway performs compression, preserve **Content-Encoding, strong/weak ETag validators, and Vary: Accept-Encoding** semantics accurately for the actual representation. Static docs/health endpoints may use different caching policies than data-bearing APIs.

## 7. Timeouts, Error Codes, and Retries Across Hops

A request may traverse a **client timeout, edge read timeout, gateway response timeout, backend servlet timeout, DB statement timeout, and downstream HTTP client timeout**. Each setting bounds **a different interval**. The total budget must be designed from the client experience down: if a client only waits 3 seconds, the gateway should not run a 20-second retry chain that returns a response the client already abandoned.

### 7.1. Align Deadlines Instead of Stacking Arbitrary Timeouts

Simple example for a synchronous checkout POST with a **4-second client deadline**:

| Component | Illustrative limit | Purpose |
|---|---|---|
| Client total | 4,000 ms | User experience |
| Edge → Gateway | Under 3,800 ms | Avoid waiting after client disconnects |
| Gateway → service | Under 3,500 ms | Leave time to return response through proxies |
| Service DB + business | Separate budget within remaining time | Prevent tasks from outrunning ability to respond |
| Tracing/logging | Asynchronous and bounded | Never block the critical path |

Numbers are illustrative; **do not add them mechanically**: each timeout typically bounds a single hop/phase rather than a cumulative deadline accounting for elapsed time. Use **reliably propagated absolute deadlines** or compute remaining budget at each step; configure distinct timeouts for connect, idle/read, overall request, and pool acquisition. On retries, **remaining budget must shrink**, never reset to the full value on every attempt.

**Cancellation is not rollback.** When a proxy drops a connection on timeout, the Spring service or DB transaction may **still COMMIT**. APIs with side effects should implement **Idempotency-Key + operation status/reconciliation**; receiving 502/504 does not allow the client to conclude payment failed. For long workflows, return **202 Accepted + Location to a durably stored operation** instead of holding an HTTP request open indefinitely.

### 7.2. Which Layer Produces 502, 503, and 504?

~~~http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"https://api.example.test/problems/upstream-timeout",
 "title":"Upstream timed out","status":504,"code":"UPSTREAM_TIMEOUT"}
~~~

| Code | Typical meaning | Example |
|---|---|---|
| **502 Bad Gateway** | Proxy/gateway received an invalid response from upstream or hit a deployment communication failure | Upstream closed connection prematurely, malformed response |
| **503 Service Unavailable** | Service temporarily unable to handle requests | No healthy backend, overload, maintenance, pool exhausted |
| **504 Gateway Timeout** | Proxy/gateway did not receive a response from upstream within its timeout | Gateway response timeout expires while orders-service waits on DB |
| **429 Too Many Requests** | Client/actor exceeded policy limit | User sends too many OTPs or GETs |
| **408 Request Timeout** | Server did not receive the complete request from client in time | Client uploads slowly or stalls sending body |

**502/503/504 do not have to originate from the Spring application.** Inspect **response server headers, ingress metrics, gateway logs, and proxy upstream status/latency** to pinpoint the layer generating the error. An app may proactively return 503 when out of capacity; a client can also see 503 because the LB has no healthy backend left. 504 only means the proxy **did not receive a response in time**—it does not prove the server transaction rolled back.

Some ingress/proxies log **499** to denote client connection closure, but **499 is not a standard HTTP status code** and is not sent as a standard HTTP response by default. Treat it as a vendor-specific internal metric/log; do not declare it in OpenAPI as a standard REST response.

### 7.3. Retry Storms and Attempt Amplification

Client retrying twice, gateway retrying twice, and service SDK retrying twice can yield **3 × 3 × 3 = 27 attempts** for one logical request when each layer interprets "2 retries" as two extra tries. If a request causes side effects, the system must control **end-to-end attempt budgets** and idempotency from start to finish.

Preferred approach: retry **at a single layer with sufficient context on safety/deadlines**, using exponential backoff + jitter, concurrency caps, and **circuit breakers/admission control** to shed new work when downstreams are overloaded. Respect **Retry-After** on 429/503 while total deadline remains; never retry 401/403 or 400 validation errors just to boost success rates.

## 8. Deployment Example: Nginx Edge → Gateway → Spring Orders API

Assume the public API is **https://api.example.test/v1/orders**, Nginx is the edge validating Host and terminating TLS, the gateway is an internal cluster, and Orders API sits behind service discovery. **This example is not a complete production configuration**: certificates, DNS, ACLs, secrets, TLS policies, limiters, health checks, and discovery must be engineered for the actual environment.

### 8.1. Nginx Reverse Proxy with Clear Header Boundaries

~~~nginx
upstream internal_api_gateways {
    least_conn;
    server gateway-a.internal.example:8080 max_fails=3 fail_timeout=10s;
    server gateway-b.internal.example:8080 max_fails=3 fail_timeout=10s;
    keepalive 32;
}

server {
    listen 443 ssl;
    server_name api.example.test;

    ssl_certificate     /etc/tls/fullchain.pem;
    ssl_certificate_key /etc/tls/privatekey.pem;
    client_max_body_size 2m;

    location /v1/ {
        proxy_http_version 1.1;
        proxy_pass http://internal_api_gateways;

        # Public edge: overwrite headers that clients could spoof.
        proxy_set_header Host api.example.test;
        proxy_set_header X-Forwarded-Host api.example.test;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Prefix "";
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header Forwarded "";
        proxy_set_header Connection "";

        proxy_connect_timeout 1s;
        proxy_send_timeout 5s;
        proxy_read_timeout 5s;

        # Do not automatically try a second backend for side-effecting POSTs.
        proxy_next_upstream error timeout;
        proxy_next_upstream_tries 1;
    }
}
~~~

**Points to understand rather than copy blindly:**

- **X-Forwarded-For = $remote_addr** is valid when this is the **trusted public edge** seeing the real client peer. If behind a trusted CDN/LB, this value will be the **CDN IP**, requiring an explicit trusted real-IP chain; never use **$http_x_forwarded_for** directly as identity.
- **X-Forwarded-Prefix** is cleared in the example because both the public path and gateway use /v1. When a prefix is truly needed, only the trusted edge/gateway sets it after validating the route; never let clients request context-path changes.
- **proxy_pass** here **has no URI suffix**, preserving the public /v1/... path to the gateway. If a route must change prefixes, establish tested rewrite rules and update the Location contract.
- **max_fails/fail_timeout** in this upstream reflects Nginx's **passive** failure detection, not a complete active readiness probe. Adding/removing nodes from rotation based on readiness requires properly configured and tested discovery/orchestrator/health-check mechanisms.
- **Internal gateway using HTTP** merely illustrates an isolated network; if the trust model requires per-hop protection, switch to **HTTPS/mTLS** and validate upstream certificates/identities.
- **proxy_next_upstream_tries 1** caps upstream attempts to one in this example; GET may use separately reviewed retry rules without exceeding deadlines. Upstream retry behavior also depends on proxy version/config and whether a response has already been partially sent.
- **proxy_read_timeout** usually limits the **idle interval without new data from upstream**, not automatically the **total HTTP response duration**. If a total deadline is required, design and measure it separately.
- The snippet only serves **/v1/** over HTTPS; define explicit policies for invalid hostnames, HTTP→HTTPS redirects, and admin/actuator routes. Never expose /actuator/prometheus to the public Internet.

In real deployments, also address **HTTP/2, SSE, gRPC, WebSockets, streaming uploads, proxy buffering**, and dedicated TLS/connection tuning. For SSE, buffering or idle timeouts can prevent clients from receiving events while the backend emits them; for large uploads, max body size/timeouts and signed URLs must be designed together.

### 8.2. Gateway Routing by Public URI, Avoiding Double Rewrites

A vendor-neutral architectural gateway policy could define:

~~~yaml
routes:
  - id: orders-v1
    externalPath: /v1/orders/**
    backendService: orders-service
    preservePath: true
    methods: [GET, POST, PUT, PATCH, DELETE]
    authentication: jwt
    audience: orders-api
    ratePolicy: orders-client-tenant
    connectTimeoutMs: 500
    responseTimeoutMs: 3000
    retryNonIdempotent: false
~~~

This is an **illustrative YAML policy**, **not a runnable configuration schema for Spring Cloud Gateway or any specific product**. Real configurations must match the gateway version and be tested across ingress, security, and discovery; do not paste this illustrative snippet into Spring's application.yml expecting it to run. A gateway route must map **/v1/orders/** to the backend preserving the corresponding path, with policies for **404 unmatched routes, OPTIONS preflight, and health**.

### 8.3. Spring Boot Seeing the Correct Public Scheme

~~~properties
# Enable only when ingress reliably strips/overwrites Forwarded/X-Forwarded-*.
server.forward-headers-strategy=framework

# Illustrative graceful shutdown for in-flight HTTP requests.
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=20s
management.endpoint.health.probes.enabled=true
~~~

**server.forward-headers-strategy=framework** lets Spring Framework process forwarded headers via the corresponding mechanism. It **does not create a trust boundary** and cannot tell whether a client spoofed headers. For apps behind ingress, select **FRAMEWORK or NATIVE** matching your container/proxy setup, **avoiding double processing of forwarded headers**. If the backend can be reached directly from untrusted networks, **lock down network access and strip headers first**, not just properties.

If public URIs are always **/v1/orders/{id}**, generating a **relative Location** avoids relying on proxy-forwarded scheme/Host:

~~~java
import java.net.URI;
import java.util.UUID;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;

record CreatedOrder(UUID id, String state) {}

class OrderHttpResponses {
    static ResponseEntity<CreatedOrder> created(CreatedOrder order) {
        URI location = URI.create("/v1/orders/" + order.id());
        return ResponseEntity.created(location)
                .cacheControl(CacheControl.noStore())
                .body(order);
    }
}
~~~

This Java snippet only builds a response from a server-generated ID; **the service must COMMIT before the controller emits 201**. If the API uses a public prefix /api while the backend only knows /v1, the relative Location here must use the **real public path**, or the gateway must rewrite Location under clear, tested rules. Never build Location from a client-supplied **X-Forwarded-Host**. With **201** for a committed resource whose payment runs later, the body state should be **PENDING**, never a fake "PAID".

### 8.4. Spring Security on the Backend and Internal Routes

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersSecurityConfiguration {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http.authorizeHttpRequests(auth -> auth
                    .requestMatchers(HttpMethod.GET, "/v1/orders/**")
                        .hasAuthority("SCOPE_orders:read")
                    .requestMatchers(HttpMethod.POST, "/v1/orders")
                        .hasAuthority("SCOPE_orders:write")
                    .anyRequest().authenticated())
                .oauth2ResourceServer(oauth2 ->
                        oauth2.jwt(Customizer.withDefaults()))
                .sessionManagement(session ->
                        session.sessionCreationPolicy(
                                SessionCreationPolicy.STATELESS))
                .csrf(csrf -> csrf.disable())
                .build();
    }
}
~~~

**Disable CSRF only if this is genuinely a bearer-only API that does not authenticate writes via automatically sent cookies.** For browser session cookies or BFFs, enforce CSRF protection on write routes. Include the OAuth2 Resource Server dependency, configure the JWT decoder's **issuer, audience, lifetime, and trusted algorithms/keys**, and authorize each order by **tenant/owner**, not merely route scopes. **Actuator/metrics/admin** paths should live on a separate port/network/policy; this illustrative filter chain does not replace that design.

## 9. Observability Across Proxy, Gateway, and Service

A **504 from the gateway** will not appear in Orders API's HTTP 5xx metrics if the request never reached the service. Therefore, dashboards must connect three layers: **edge incoming**, **gateway upstream**, and **backend HTTP/business outcomes**. Each layer should record at least request count/status, latency, active/pending connections, and upstream errors.

### 9.1. Tracing One Request and One Logical Operation

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <redacted>
Idempotency-Key: order-op-918
traceparent: 00-81bf2f4b7e1f46b38b63128a9f6c2385-7a0823d41c752e93-01
Content-Type: application/json

{"cartId":"c-918"}
~~~

**traceparent (W3C Trace Context)** links spans across edge/gateway/orders/payment when every hop instruments and propagates it properly. **X-Request-ID** helps correlate logs for a single request; **Idempotency-Key/operationId** identifies a logical operation across attempts. Never use client-supplied values as **trusted identifiers or metric labels**; validate length/characters, generate IDs at the trust boundary when needed, and never log tokens or baggage containing PII.

| Symptom | Metrics/logs to cross-check |
|---|---|
| Edge 5xx spikes, backend 5xx flat | LB no healthy upstream, TLS/connect error, gateway timeout |
| Gateway 504 spikes, service keeps processing | Upstream timeout, DB query/lock, client cancellation after commit |
| 401/403 spikes after rollout | JWT issuer/audience/JWKS, gateway policy diverging from backend |
| 429 spikes | Throttle policy, tenant/actor key, NAT issue/false positives |
| p99 rises while CPU is low | DB pool pending, queues, locks, network/dependency delays |
| POST retries create duplicate orders | Operation store/idempotency, proxy retries, concurrent requests |
| Read-after-write 404 | Replica lag/cache staleness or tenant authorization |

Dashboards should include **route template, method, status family, region, and release version** with bounded cardinality. Never use **orderId, sessionId, client IP, JWT, or raw path** as metric labels. Logs/traces must mask **Authorization, Cookie, Set-Cookie, signed URLs, and sensitive body fields**. Retention periods and telemetry viewing permissions must be governed like an internal data system.

## 10. Integration Testing from Client Through the Real Hop Chain

**Controller unit tests do not verify proxies.** You need a test environment with a TLS endpoint, real routing, at least two service replicas, and gateway policies matching production. To avoid executing real transactions, use isolated databases, payment stubs, test tokens/identities, and appropriate DNS/certificates.

### 10.1. Contract and Security Matrix

| Scenario | How to execute | Outcome to prove |
|---|---|---|
| Public HTTPS → backend HTTP/TLS | Send GET via public domain | 200 on right path, no redirect to internal hostname |
| **201 + Location** | POST creating committed resource | Location uses public URI; GET on Location reads resource within scope |
| **Forwarded spoofing** | Client sends fake X-Forwarded-Host/Proto/For | Edge overwrites, backend does not build URLs or identity from fake headers |
| Missing/invalid bearer token | Send 401/403 from public endpoint | Correct WWW-Authenticate/Problem Details, never forward token to foreign host |
| Tenant A uses Tenant B's ID | Send GET/PUT with A's JWT | B's data not leaked, even after gateway auth passes |
| Preflight and cookies | OPTIONS/POST with different Origin | CORS allowlist, Vary, and CSRF policies enforced |
| Query/encoded path | %2F, duplicate slashes, Unicode, complex queries | Proxy/gateway/Spring agree on one canonical route or reject safely |
| Oversized header/body | Send input over limits | 413/431/400 per contract, no OOM |
| Backend returns ETag/Cache-Control | GET/If-Match via gateway | Headers preserved; 412 not turned into 500 |
| Backend returns 409/429 | Trigger conflict and rate limit | Problem Details, Retry-After not stripped by gateway |
| One replica fails readiness | Fail node's readiness | Stops receiving new requests after propagation delay |
| Rolling deploy/drain | Send in-flight requests then shut down | Requests finish within grace or retry safely by operation ID |
| Gateway timeout after DB commit | Delay response past deadline | Client does not create duplicate order when retrying with same Idempotency-Key |
| No healthy backends left | Fail all test backends | 503/502 per implementation, alerts and fallback observed |
| Proxy loses scrape/trace | Block exporter or break propagation | No-data alert fires, not falsely reported healthy |

Every test should assert **response status, headers, body, side effects, and telemetry**. For example, on a timeout after COMMIT, asserting only "client got 504" is insufficient: verify the DB has only **one logical order**, the operation record stored the correct outcome, and retrying with the same key replays the right outcome.

### 10.2. Java Test for Host-Independent Location Response

The JUnit 5 test below verifies the response builder from Section 8.3:

~~~java
import java.net.URI;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import static org.junit.jupiter.api.Assertions.*;

class OrderHttpResponsesTest {
    @Test
    void createdUsesPublicRelativeResourceUri() {
        UUID id = UUID.fromString(
                "57337722-1111-4444-8888-999999999999");
        var response = OrderHttpResponses.created(
                new CreatedOrder(id, "PENDING"));

        assertEquals(HttpStatus.CREATED, response.getStatusCode());
        assertEquals(URI.create("/v1/orders/" + id),
                response.getHeaders().getLocation());
        assertEquals("PENDING", response.getBody().state());
        assertTrue(response.getHeaders().getCacheControl()
                .contains("no-store"));
    }
}
~~~

This test **only proves the Location builder**, not that the reverse proxy preserves the header or that the DB committed. End-to-end integration tests over the public HTTPS endpoint, with tokens and data fixtures, are needed to verify **actual Location/Host/CORS/cookies**. Standalone Spring Security tests with **MockMvc + spring-security-test** can check 401/403/scopes, but mock JWTs **do not verify real signatures/issuers/audiences**; that requires integration tests against a mock IdP/JWKS or tokens signed with test keys.

Example HTTP client checks on a test environment without executing real transactions:

~~~bash
# Run with the trusted certificate of the test environment.
curl --include --silent --show-error \
  https://api.example.test/v1/health

# Spoofed client headers must be stripped/overwritten by the edge.
curl --include --silent --show-error \
  -H "X-Forwarded-Host: attacker.invalid" \
  -H "X-Forwarded-Proto: http" \
  https://api.example.test/v1/health
~~~

These commands are **illustrative test operations**; the /v1/health path and domain name must be configured in the test environment. Returning 200 is not enough to prove Host-spoofing protection: you need a test endpoint with Spring-built redirects/Locations, verify host/scheme **through the public edge**, and confirm the server ignores spoofed identity headers. Never disable certificate verification to "make TLS pass".

### 10.3. Timed Fault Injection

~~~text
TEST A — Failover before request sent:
  Gateway sends GET to a node failing connect;
  per policy allows bounded retry to healthy node;
  assert GET succeeds within retry budget.

TEST B — POST committed but response cut:
  Service writes order + idempotency result and COMMITs;
  proxy cuts response or times out before client gets 201;
  client retries with SAME key/payload;
  assert total orders = 1, no duplicate charge.

TEST C — Graceful drain:
  Remove node A from readiness while keeping one request in flight;
  LB stops routing new requests to A;
  A finishes the old request within grace (or operation is reconciled).

TEST D — Gateway/DB overload:
  Limit DB connections or have downstream return 503;
  observe 502/503/504 by origin layer;
  assert no retry storm occurs and system recovers once fault clears.
~~~

Run fault injection in clearly scoped **test/staging** environments; never break production for testing without safe procedures. Timing tests should use reproducible barriers/proxy fault hooks; **Thread.sleep** is not proof that a request committed or that the LB stopped routing.

## 11. Operations Runbook When Failures Span Multiple Layers

An "API 5xx spike" alert must point to **dashboards and runbooks** that triage by hop:

1. **Confirm impact:** start from RPS, error rate, p95/p99 at the public edge; separate 401/403/429 from 5xx and pinpoint route/region.
2. **Locate the first failing layer:** compare edge status, gateway upstream status/latency, backend traces, and DB/pool metrics. If edge logs 504 while backend saw no request, check connect/routing; if backend kept running after timeout, check commit uncertainty.
3. **Check recent changes:** ingress rules, gateway policies, TLS/secrets, route rewrites, deployment versions, readiness configs, DB migrations. Exercise caution rolling back if schemas changed incompatibly.
4. **Mitigate impact:** take unready replicas out, adjust traffic/canaries, cap retries, pause background workloads, or trip circuit breakers per policy; never disable authorization/CSRF/idempotency just to reduce errors.
5. **Reconcile business outcomes:** check order/operation IDs and outbox/payment statuses after 502/504; never reissue financial commands under a new key.
6. **Confirm recovery:** 5xx drops, latency/queues return to acceptable bounds, readiness stabilizes, no rising backlog/duplicates; update incident timeline and runbook.

Runbooks should list **owner, escalation, time-range-preserving dashboard deep links, safe inspection commands, rollback conditions, and closure criteria**. A 503 caused by having zero healthy backends differs from a 503 actively shed by the app under overload; without distinguishing **upstream response vs. proxy-generated response**, investigations head down the wrong path.

## 12. Exercise: Multi-Replica REST API Deployment Behind a Gateway

An **Orders API** system runs four Spring Boot replicas in Kubernetes, a gateway handling JWT and rate limiting, and a reverse proxy public edge terminating TLS. Web clients use session cookies on a BFF; mobile apps use bearer tokens. POST /v1/orders uses **Idempotency-Key**, returning 201 if the order committed or 202 if a durable operation job was created. Post-deploy, users report **Location contains an internal hostname**, occasional **504s where money was still charged**, and scattered 403s when the new canary receives traffic.

Design and explain:

1. **Hop diagram and responsibilities:** edge, gateway, service LB, Spring API, DB/outbox; identify who terminates TLS, who checks JWT, and who enforces owner/tenant authorization.
2. **Forwarded headers:** strip/overwrite policy for X-Forwarded-* at public ingress, Spring's header handling mechanism, and Host poisoning prevention; handling a CDN in front of the edge.
3. **URI/Location:** public path /v1/orders, whether gateway rewrites or preserves; HTTP tests for Location, ETag, Cache-Control, and pagination links.
4. **Health and rollout:** readiness, liveness, drain/grace, 5% canary, and rollback criteria; avoiding cluster-wide restarts when the DB slows slightly.
5. **Timeouts/retries:** budget from client to DB, 504-after-COMMIT scenario, idempotency, and PSP reconciliation.
6. **Security:** browser cookie CSRF, mobile bearer audience/scope, internal mTLS, tenant isolation, and CORS.
7. **Testing:** at least six test cases via public endpoint, including XFF spoofing, one node losing readiness, POST response-lost-after-commit, canary auth failure, no healthy backends, and redirects/cookies.
8. **Observability/runbook:** distinguishing edge, gateway, and Spring errors; selecting metrics, traces, and incident closure criteria.

**Hints:** build Location **relative to the public URI** or use a trusted public origin, never client-supplied headers. Never retry POST across replicas without a durable idempotency store. Canaries must share the same public contract version, JWT trust config, and compatible migrations. **HTTP 504 is an unknown outcome to the client**, not proof payment rolled back. Web cookies need CSRF; gateway-validated JWTs still do not replace domain authorization in the backend.

## 13. Checklist and References

- [ ] Documented all hops, plus who owns TLS, routing, auth, rate limiting, health, and backend ownership.
- [ ] **Forwarded/X-Forwarded-*** headers trusted only after trusted ingress strip/overwrite; backend never directly exposed to the Internet.
- [ ] Public **scheme/Host/URI/Location/OpenAPI** aligned; rewrites, percent-encoding, and queries tested.
- [ ] **401/403/404/409/429/502/503/504** and **Retry-After/WWW-Authenticate** preserve proper semantics.
- [ ] **JWT issuer/audience/scope** and domain tenant/owner enforced; CORS, CSRF, and cookies have distinct policies.
- [ ] LB configured with readiness/drain, suitable algorithm, canary/rollback, and durable session/operation storage.
- [ ] Timeouts/retries share an overall deadline; side-effecting POSTs have idempotency + reconciliation, never equating cancellation with rollback.
- [ ] Gateway cache/rate limit do not leak personal data or break read-after-write.
- [ ] Dashboards/traces connect edge to service/DB; fault injection tested across multiple replicas and public HTTPS.

References: **RFC 9110 HTTP Semantics**, https://www.rfc-editor.org/rfc/rfc9110.html; **RFC 7239 Forwarded HTTP Extension**, https://www.rfc-editor.org/rfc/rfc7239.html; **RFC 9457 Problem Details**, https://www.rfc-editor.org/rfc/rfc9457.html; **W3C Trace Context**, https://www.w3.org/TR/trace-context/; **Spring Boot Using Behind a Proxy**, https://docs.spring.io/spring-boot/reference/how-to/webserver.html; **Spring Security Resource Server**, https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html; **Nginx HTTP Proxy Module**, https://nginx.org/en/docs/http/ngx_http_proxy_module.html; **Kubernetes Probes**, https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/.

**Conclusion:** Reverse proxies protect and route HTTP at the edge, load balancers distribute traffic to healthy backends, and API gateways apply uniform API policies; one product can fulfill multiple roles. For a REST API to operate reliably, you must verify **the HTTP contract and security boundaries across the entire chain**, from Host/Forwarded down to commits and retries. **A passing 201 in a unit test is not enough if Location, headers, permissions, deadlines, or idempotency break at an intermediate layer.**
