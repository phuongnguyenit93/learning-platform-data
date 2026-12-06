# API Gateways and Load Balancers: Their Place in the HTTP Flow

When an application calls `https://api.example.test/v1/orders/123`, the URL only tells the client the **public entry point** of the system. Behind that domain name, there may be multiple servers, multiple replicas of the same service, and multiple distinct services. An **API gateway** helps route requests to the right API and enforce policies at the entry point; a **load balancer** distributes traffic across targets capable of serving the request. Both components frequently participate in the HTTP request–response journey, yet solve different problems.

This lesson belongs to the **Communication Components** group and focuses on practical questions: *Where does the gateway sit, where does the load balancer sit, who decides the route, who picks the instance, who returns the status code, and how do we trace a request across hops?* From there, we can accurately read URLs, methods, headers, bodies, statuses, caching, redirects, content negotiation, HTTP versions, and transport errors across the journey.

## 1. Two Core Functions: Selecting the API and Selecting the Instance

An **API gateway** is an entry point that handles requests at the application layer, typically HTTP-aware. A gateway can:

- Choose a **logical service** based on hostname, method, path, version, or routing policies.
- Enforce **API policies**: authentication, permission checks within its assigned scope, rate limiting, quotas, CORS, and body size limits.
- Forward, enrich, or transform requests/responses per contract; sometimes aggregate data from multiple upstreams.
- Observe requests with logs, metrics, and trace IDs; manage timeouts and error response rules.

A **load balancer** selects one **serving target** from a pool of available targets to distribute load and maintain availability. A target can be a **gateway instance**, an **origin server instance**, or a **service replica**. Depending on the type of load balancer, target selection happens per network connection/flow or per HTTP request.

For example, two distinct decisions:

1. The gateway reads `GET /v1/products/42` and selects **Product Service**, whereas `POST /v1/orders` is routed to **Order Service**.
2. The load balancer picks one of the active instances `order-1`, `order-2`, or `order-3` to process a request belonging to Order Service.

This can be expressed as two questions:

| Component | Main question | Example decision |
| --- | --- | --- |
| API gateway | **Which API/service does this request belong to, and is it allowed to proceed?** | `/v1/orders/**` → Order Service; valid token required |
| Load balancer | **Among eligible targets that can serve it, which target gets this traffic?** | `order-2:8080` from a group of three healthy replicas |

> **Important:** This is a **functional** distinction—they do not have to be two separate products or two separate processes. An API gateway can load-balance upstreams itself; an L7 load balancer can also route by path and apply certain policies. The actual boundary depends on the architecture.

## 2. Position in the Client → Server Journey

An architecture with multiple gateway instances and multiple backend replicas:

```mermaid
flowchart LR
    C["Client\nBrowser / Mobile / Service"] --> E["CDN / WAF\n(optional)"]
    E --> L1["Ingress load balancer\nbalances gateways"]
    L1 --> G1["API Gateway A"]
    L1 --> G2["API Gateway B"]
    G1 --> P["Pool / service discovery\nselects instance"]
    G2 --> P
    P --> O1["Order Service 1"]
    P --> O2["Order Service 2"]
    P --> O3["Order Service 3"]
    O1 --> D[("Database")]
    O2 --> D
    O3 --> D
```

In this example, the client only knows `api.example.test`. The ingress load balancer distributes connections or requests across gateway instances. The gateway checks policies, selects Order Service by URL, and sends the request to a backend instance; instance selection can be handled by the gateway itself, client-side service discovery, or an internal load balancer.

A request does not necessarily traverse **every** box in the diagram. Some small systems only have a single reverse proxy acting as both gateway and load balancer; large systems may have CDNs, ingress controllers, API gateways, service meshes, and multiple LB tiers. Do not infer hop counts solely from a public domain name.

### Three Arrangements That Are All Valid

```mermaid
flowchart TB
    subgraph A["Pattern A: LB in front of gateway"]
        C1["Client"] --> LBA["LB"]
        LBA --> GA["Gateway 1 / Gateway 2"]
        GA --> OA["Backend"]
    end
    subgraph B["Pattern B: Gateway picks replica"]
        C2["Client"] --> GB["Gateway + balancing algorithm"]
        GB --> OB["Replica 1 / Replica 2"]
    end
    subgraph C["Pattern C: Gateway then internal LB"]
        C3["Client"] --> GC["Gateway"]
        GC --> LBC["Internal LB"]
        LBC --> OC["Replica 1 / Replica 2"]
    end
```

- **LB before gateway:** lets one hostname serve multiple gateway instances and keep working when one gateway becomes unavailable.
- **Gateway picks replicas directly:** convenient when the gateway integrates service discovery/load balancing per service.
- **LB after gateway:** the gateway chooses the logical service, while the internal LB picks the instance and tracks endpoint health.

All three can coexist in the same system at different layers. "Gateway before or after load balancer?" has **no single fixed order for every architecture**; ask *which target pool the LB is balancing*.

## 3. How Do Layer 4 and Layer 7 Load Balancers Differ?

Load balancers are commonly described by the layer of information they use to make decisions.

| Criterion | L4 (transport/network flow) | L7 (HTTP-aware) |
| --- | --- | --- |
| Information used for distribution | IP addresses, ports, TCP/UDP flow info, and backend health | Can read hostname/authority, path, method, headers, cookies; also considers backend health |
| Typical unit of distribution | TCP connection or network flow such as UDP flow | HTTP request/stream or connection, depending on product and configuration |
| Must it decrypt HTTPS? | No; can forward TLS traffic without reading HTTP | To route by path/headers inside HTTPS, usually needs an appropriate TLS termination point |
| Can it modify HTTP headers/body? | Usually no | Yes, if configured |
| Best suited for | TCP/UDP balancing, TLS passthrough, network performance | URL/API-based routing, HTTP policies, header-based routing |
| Caveat | Cannot distinguish `GET /orders` from `POST /payments` when merely forwarding encrypted bytes | Must manage HTTP semantics, request parsing, timeouts, TLS, and trust boundaries |

### L4: One Connection Can Carry Many Requests

Suppose an L4 LB picks `gateway-1` for a TCP connection. HTTP/1.1 can reuse that connection, and HTTP/2 can carry many **streams** on the same connection. Multiple requests from the client will then keep going through the same gateway instance; a **connection-level** distribution algorithm does not mean every HTTP request is spread evenly across backends.

With HTTP/3, data runs over **QUIC over UDP**, so lower-layer balancing devices must handle QUIC flows/connections as designed; one cannot assume a single-TCP-connection model like HTTP/1.1.

### L7: Can Distribute Per Request

An HTTP-aware LB can pick an upstream by method/path, cookies, or other policies. It can serve multiple virtual hosts on the same address and enforce limits on requests/headers/bodies. When an L7 LB sits in front of a gateway, it can pick a **gateway instance**; when sitting behind a gateway, it can pick an **application replica**.

A practical consequence follows: **L7 LBs and API gateways have overlapping capabilities**. When an architecture requires auth, API keys, quotas, versioning, consumer-level policies, and API observability, the gateway role is typically emphasized more explicitly; however, a deployed product may combine those capabilities.

## 4. Tracing a Request Through a Gateway and LB

Suppose a system has public hostname `api.example.test`, two gateway instances, and three Order Service replicas. A user calls:

```http
GET /v1/orders/123?include=items HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
X-Request-ID: req-123

```

`<access-token>` is merely an illustrative placeholder, not a real token. When reading the processing flow, separate steps by responsibility:

1. **URL/DNS:** the client parses `https://api.example.test` and looks up DNS. The returned address may be a CDN/LB or another entry point, not necessarily Order Service's IP.
2. **Connection/TLS:** the client establishes a secure connection to the corresponding TLS termination point. If an L4 LB uses TLS passthrough, TLS may terminate at the gateway; if an edge/L7 LB terminates TLS, the gateway may receive a separate HTTP/TLS connection.
3. **Select gateway instance:** the ingress LB picks a healthy gateway based on algorithm and endpoint status. The client typically does not see this instance's name.
4. **Receive HTTP message:** the gateway reads method `GET`, path/query, authority, headers, and identifies a valid route.
5. **Apply policies:** checks token/quota/rate limit/body size or other rules; if rejected, the gateway **can generate an HTTP response right here**.
6. **Select logical service:** the route `GET /v1/orders/**` maps to Order Service, whereas another route would pick Product Service.
7. **Select replica:** the gateway or internal LB picks `order-2:8080` from the set of healthy instances.
8. **Call upstream:** sends an HTTP request on the internal hop. It may preserve the path or rewrite it per configuration; method, body, and relevant headers must be transmitted per contract.
9. **Process at origin:** Order Service performs required auth/authorization, reads the order, and constructs status/headers/body; it may query a DB or call other services.
10. **Return path:** the response traverses gateway/LB, which may add metadata, compress, cache, or transform per policy, before reaching the client.
11. **Client handles:** reads status (e.g., `200`), `Content-Type`, and JSON body; handles errors if any.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant L as Ingress LB
    participant G as Gateway instance
    participant B as LB / replica selector
    participant O as Order Service replica

    C->>L: GET /v1/orders/123
    L->>G: Forward connection / request
    Note over G: Route + auth + quota
    alt Policy denies request
        G-->>L: 401 / 403 / 429
        L-->>C: Corresponding HTTP response
    else Policy allows request
        G->>B: GET /v1/orders/123
        B->>O: Select healthy instance
        O-->>B: 200 OK + JSON
        B-->>G: Upstream HTTP response
        G-->>L: 200 OK + JSON
        L-->>C: 200 OK + JSON
    end
```

What to note are the **two places execution can stop**: the gateway rejects before calling the backend, or the gateway sends the request to the origin and then replies. Some LBs can also return errors themselves when no healthy backend/gateway is found.

## 5. Which HTTP Components Does a Gateway Route On?

A gateway typically holds a **route table** configured by operators. Example:

| Condition | Logical service | Additional handling |
| --- | --- | --- |
| `GET /v1/products/{id}` | Product Service | May allow public GET caching |
| `GET /v1/orders/{id}` | Order Service | Requires access token/permission to read orders |
| `POST /v1/orders` | Order Service | Checks body, auth, size, idempotency key if API uses one |
| `POST /v1/payments` | Payment Service | Strict quota and authentication policies |
| `OPTIONS /v1/orders` with valid CORS preflight | Can be handled at gateway | Returns CORS headers per policy if gateway owns it |
| URL matches no route | No upstream | Gateway can return `404 Not Found` immediately |

This table is hypothetical to illustrate design, **not a mandatory HTTP specification**. A real router can also match by hostname, version, query, headers, consumer name, or other conditions. Route priority rules must be unambiguous so requests do not go to the wrong service.

### Routing Is Not Redirecting

When a gateway *routes* a request to an upstream, the client usually stays on the same public URL and knows nothing of internal hostnames. When a gateway returns `301`, `302`, `307`, or `308` with `Location`, that is a **redirect**, causing the client to potentially create a **new request** to a different URL.

```text
Route/forward:
Client -> Gateway -> Order Service -> Gateway -> Client
  (client does not need to open a new URL)

Redirect:
Client -> Gateway -- 308 Location: /v2/orders/123 --> Client
Client -> Gateway with URL /v2/orders/123
  (a new request is initiated)
```

Redirect rules affect method/body: `307` and `308` preserve method/body when the client automatically follows the redirect; `303` directs to GET (except HEAD), while `301`/`302` have historical compatibility behavior for some POST requests.

### Path Rewriting and the Host Header

Suppose the public API uses `/api/v1/orders/123` while the internal app only understands `/v1/orders/123`. The gateway can strip the `/api` prefix **if intentionally configured**. The backend then sees a different path than the client, while the business operation preserves its intended meaning.

`Host` (HTTP/1.1), `:authority` (HTTP/2/HTTP/3), and TLS SNI serve related but distinct purposes. The gateway must explicitly define which authority is used for routing, which authority is sent upstream, and how `Location` and absolute URLs are constructed, avoiding broken links or trusting forged values sent by the client.

## 6. Gateway Policy Enforcement Before Calling the Origin

An API gateway is often the right place to enforce shared policies across APIs, yet that **does not eliminate the origin's security/business responsibilities**.

### Authentication, Authorization, and Identity

- The gateway may require an API key, OAuth access token, request signature, or identity from mTLS.
- The gateway can validate tokens, `scope` claims, or permissions defined in policies; invalid requests can be blocked.
- For bearer-token APIs, validate details per contract (signature or introspection, issuer, audience, expiration, permissions...), rather than treating the mere presence of a token string as sufficient.
- The origin still needs to protect resources by **user/tenant/subject** and must not blindly trust client-declared headers. If the gateway passes internal identity, there must be a network/trust boundary and mechanisms preventing client spoofing.

Distinguishing common statuses:

| Status | Commonly seen scenario |
| --- | --- |
| `401 Unauthorized` | Missing or invalid authentication credentials for the resource; a `401` response needs an appropriate authentication challenge (`WWW-Authenticate`) |
| `403 Forbidden` | Request understood but refused, possibly due to insufficient permissions |
| `407 Proxy Authentication Required` | **Forward proxy** demands authentication to the proxy itself; not the default mechanism of an API gateway for API consumers |
| `429 Too Many Requests` | Rate limit/quota exceeded per policy |
| `413 Content Too Large` | Request body size exceeds enforced limit |

A status tells the client the HTTP outcome category, **not conclusively which layer produced the status**. The gateway can return `403`, yet the origin can also return `403` and the gateway simply forwards it.

### Rate Limiting Differs from Load Balancing

Two mechanisms frequently confused:

- **Load balancing:** distributing requests/connections across instances capable of serving them.
- **Rate limiting:** deciding **whether to let a request proceed** based on usage, identity, or quota within a time window.

For example, if one user sends 1,000 requests/second, having ten healthy backends **does not automatically mean** 1,000 requests/second are permitted. A gateway can limit per user, client ID, API key, or endpoint. When exceeding limits, `429` may include `Retry-After` to tell the client how long to wait, though not every system provides that header.

When there are multiple gateway instances, rate limiters need an appropriate consistency strategy (e.g., shared counters) if policy requires a **system-wide quota**. Independent counters per instance can cause observed limits to fluctuate depending on load-balancing decisions.

### CORS, Body, and Content Negotiation

A gateway can handle **CORS preflight `OPTIONS`** and inject or validate CORS headers per application policy. CORS is primarily enforced by **browsers** to control JavaScript's ability to read cross-origin responses; it does not replace server authentication.

A gateway can reject oversized requests, validate `Content-Type`, or negotiate/transform representations. Keep distinct:

- `Content-Type` of the request: media type of **the body the client is sending**.
- `Accept` of the request: media type the client **wants to receive** in the response.
- `Accept-Encoding`: content encodings the client can understand.
- `Content-Encoding` and `Vary`: response metadata that must stay consistent if the gateway compresses or alters representations so caches use the right variants.

A gateway that modifies a JSON body must update related metadata such as `Content-Type`, length, validators/cache headers, and signatures if any. Policy may cause a gateway to return `406 Not Acceptable` or `415 Unsupported Media Type`, depending on the failure and API contract.

## 7. On What Criteria Does a Load Balancer Select a Backend?

Once the gateway decides to **call Order Service**, picking a replica can follow several strategies:

| Strategy | Typical selection method | Trade-offs to remember |
| --- | --- | --- |
| Round robin | Cycles through endpoints considered available | Simple, suits roughly equivalent instances; does not reflect per-request workload |
| Weighted round robin | Higher-weight instances receive a larger share of selections | Used when machine capacities differ or during rollouts; weights must be managed carefully |
| Least connections / least requests | Prefers backend with fewer active connections or in-flight requests, depending on algorithm | Useful when request durations vary; calculation depends on product |
| Key-based hash | Selects backend from hash of a key such as session/user ID | Can provide destination stability; watch for skew and membership changes |
| Consistent hashing | Distributes keys so endpoint pool changes disrupt fewer keys than simple modulo hashing | Suits some stateful/cache affinity cases; does not guarantee perfect balance |
| Random / power of two choices | Picks randomly or compares load between two candidates | Useful at large scale when appropriate load signals exist |

These strategies **do not replace health checks**. The LB needs to know which set of endpoints can actually accept requests.

### Health Checks and Readiness

- **Active health check:** periodically calls a health endpoint or connects to the target to assess it.
- **Passive health check:** relies on real traffic outcomes such as connection failures or configured error responses.
- **Readiness vs. liveness:** a process can still be running (live) yet not ready for traffic (not ready)—for example, not yet connected to the database or still starting up.
- **Drain/graceful shutdown:** when removing an instance from a pool, the system must stop sending new requests and allow in-flight requests to finish within design limits.

Having no healthy backends can cause the LB/gateway to return `503 Service Unavailable` or another product-specific error, rather than routing to an arbitrary endpoint.

### Sticky Sessions and Application State

If an application stores sessions only in one instance's memory, some systems configure **session affinity/sticky sessions** via cookies or routing keys. This can steer a session back to the same backend, but complicates balancing and increases impact when an instance is removed. Stateless API designs, shared session stores, or state migration mechanisms generally yield better scaling and resilience.

**Beware of retries/failover:** if a `POST` request has already been processed by the origin yet the response was lost, an LB/gateway retrying the request on another instance can trigger duplicate side effects. Do not enable unconditional retries for payment/order operations; use bounded retries and idempotency keys per API contract.

## 8. A Request Can Be Balanced at Multiple Levels

Consider the journey:

```mermaid
sequenceDiagram
    autonumber
    participant C as Mobile Client
    participant L1 as Edge LB (L4/L7)
    participant G as Gateway B
    participant L2 as Internal LB
    participant O as Order Service 2
    participant D as Database

    C->>L1: POST /v1/orders
    L1->>G: Pick Gateway B
    Note over G: Validate token, rate limit, route
    G->>L2: Pick Order Service group
    L2->>O: Pick Order Service 2
    O->>D: Write order
    D-->>O: Order #123
    O-->>L2: 201 Created + Location
    L2-->>G: 201 Created
    G-->>L1: 201 Created
    L1-->>C: 201 Created
```

Each HTTP arrow represents a **logical communication hop**, not necessarily that every box opens a fresh TCP connection per request; systems can reuse connections and multiplex. `201 Created` can be generated by the origin and pass back through multiple layers before reaching the client. Observing the response alone does not let the client immediately deduce which instance wrote the data without tracing/logging.

If the gateway balances replicas directly, `L2` can disappear; if the ingress LB is L4 passthrough, it forwards the TLS stream and cannot inspect the HTTP body. Actual architecture must be determined from configuration and per-hop observation.

## 9. Headers and Connections When Requests Traverse Gateways/LBs

### HTTP Information That Must Stay Accurate

| Information group | What matters at gateway / L7 LB |
| --- | --- |
| Method `GET`/`POST`/`PUT`/`DELETE` | Preserve operation meaning; rewrites must not silently alter methods and change business semantics |
| Path/query and authority | Route to the correct API; do not drop critical query params or corrupt public hostnames |
| `Authorization`, `Cookie` | Forward or replace per security architecture; never log sensitive tokens |
| `Accept`, `Content-Type` | Preserve format/body-type metadata so origin parses accurately |
| `Cache-Control`, `ETag`, `Vary` | Respect cacheability and data variants, especially with personal data |
| `Location` | When backend returns a redirect or `201`, it must be a URI the client can understand/reach per contract |
| Request/trace ID | Correlate gateway and origin logs to investigate a request |
| `Connection` and hop-by-hop fields | Valid only for their respective connection/hop; must be handled properly when proxying |
| Content framing | `Content-Length`/`Transfer-Encoding` and body delivery must remain consistent after proxy transformations |

### Forwarding Client Information

The origin usually only sees the **network address of the gateway/LB** as its direct peer. Systems can add `Forwarded` or common headers `X-Forwarded-For`, `X-Forwarded-Proto`, and `X-Forwarded-Host`, though Internet clients can also **spoof them**.

A **trusted proxy boundary** must be established: the edge gateway strips/normalizes untrusted values per policy, and the origin only relies on info coming from trusted proxies. If an L4 LB needs to pass the original peer address, some deployments use the **PROXY protocol**; this is connection-layer metadata, **not an HTTP header**, and both ends of the connection must support and configure it identically.

### Each Hop Can Use a Different HTTP Version

```text
Client             Edge L7 LB          API Gateway         Origin
   | HTTP/3 (QUIC)    |                    |                 |
   |----------------->| HTTP/2 over TLS    |                 |
   |                  |------------------->| HTTP/1.1        |
   |                  |                    |---------------->|
   |                  |                    |<----------------|
   |                  |<-------------------|                 |
   |<-----------------|                    |                 |
```

HTTP/1.1, HTTP/2, and HTTP/3 share the core semantics of methods, statuses, and header fields, while differing in framing, connections, and multiplexing. The edge can speak HTTP/3 to the browser and HTTP/2 to the gateway, while the gateway uses HTTP/1.1 to the origin.

TLS can also **terminate at the edge or gateway**, then be re-established on the next hop. HTTPS on the client side **does not automatically prove** all upstream hops are encrypted. An L4 LB using TLS passthrough, meanwhile, may not decrypt HTTPS content.

## 10. Caching, Redirects, and Responses Can Be Created at the Gateway

### Caching

A gateway or CDN with caching can return a `200 OK` response for `GET` **right at the edge** without calling the origin. If the stored copy is stale, the cache can revalidate with `If-None-Match`; the origin returns `304 Not Modified` with no body, and the cache combines metadata with the stored body to return the appropriate representation to the client.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway / Cache
    participant O as Product Origin
    C->>G: GET /v1/products/42
    alt Cache HIT still fresh
        G-->>C: 200 OK + stored body
    else Cache needs revalidation
        G->>O: GET + If-None-Match
        O-->>G: 304 Not Modified
        G-->>C: 200 OK + stored body
    else Cache MISS
        G->>O: GET /v1/products/42
        O-->>G: 200 OK + ETag + Cache-Control + body
        G-->>C: 200 OK + body
    end
```

`Cache-Control: public, max-age=60` is appropriate only when the data is genuinely public and caching conditions are met. APIs containing user-specific data need `private`/`no-store` policies or other appropriate protections to avoid leaking data via shared caches. `Vary` must be respected when representations depend on request headers like `Accept-Language`.

### Redirects

A gateway can return:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://api.example.test/v2/orders/123

```

This is an **HTTP response** for the client to consider making a new request. Do not confuse it with the gateway **forwarding** a request to another upstream, which generally does not ask the client to change URLs.

### Responses Do Not Necessarily Come from the Origin

The gateway can generate `401`, `403`, `404`, `413`, `429`; the LB can generate `503`; the upstream can generate `200`, `201`, `304`, or `500`. A single status **does not prove** which layer generated the response. To tell them apart, use traces/logs and upstream hop data rather than guessing from the status.

## 11. Reading Failures: Gateway, Load Balancer, or Origin?

Some common scenarios:

| Symptom at client | Possible source | How to inspect |
| --- | --- | --- |
| `401 Unauthorized` | Gateway or origin requires valid credentials | Check `WWW-Authenticate`, auth policies, request ID |
| `403 Forbidden` | Gateway blocked or origin denied permission | Check policies and resource-level permissions |
| `404 Not Found` | Gateway has no route or origin lacks resource | Compare route table and origin logs |
| `429 Too Many Requests` | Gateway/rate limiter or origin enforced limit | Check rate-limit key, quota, `Retry-After` if present |
| `502 Bad Gateway` | Gateway/proxy did not receive a valid upstream response | Check internal DNS, TCP/TLS, protocol, and upstream logs |
| `503 Service Unavailable` | No healthy instance, backend overloaded/in maintenance, or upstream refused | Check health/readiness, connection pools, load, and deployments |
| `504 Gateway Timeout` | Gateway/proxy waited too long for upstream | Compare per-hop timeouts, traces, dependency queries |
| `500 Internal Server Error` | Processing error in a response-generating component, typically the application | Check exceptions/logs of the component that actually created the response |
| DNS/TCP/TLS error before HTTP | Client, network, connection endpoint, or TLS handshake | Do not infer an HTTP status; inspect transport errors separately |

Specifically, `504` is an **HTTP response generated by a gateway/proxy** in an upstream timeout situation. Conversely, if the client loses network connectivity before receiving a response, it may only see an exception or timeout with **no HTTP status code**.

### Multi-Layer Timeouts

```text
Client timeout: 8s
    -> Gateway upstream timeout: 5s
        -> Order Service timeout to Inventory: 4s
            -> Inventory processing takes long
```

When a dependency is slow, the gateway can return `504` before the origin finishes; or the origin itself may return `503`/`500` per its own error handling. These time numbers are only a hypothetical model. Downstream timeouts must be designed compatibly with upstream time budgets to limit wasted work and cascading failures.

### Retries by Method and Side Effects

- Retrying `GET` on transient connection failures can be reasonable if bounded by attempt limits, backoff/jitter, and overall timeout.
- Never automatically retry every `POST` just because of `502` or a dropped connection: the request may **already have created an order/payment** before the response was lost.
- For operations needing safe retries, design an **idempotency key** or business-status check mechanism, passing the key consistently through the gateway to the origin.
- Retrying at **multiple layers** (client + gateway + service) can multiply request volume and overload the system; clearly designate which layer owns retries.

An LB removing an unhealthy replica and routing new requests to another replica improves availability; that **does not guarantee** replaying requests with side effects is safe.

## 12. Observing via Request ID: Who Received It, Who Processed It?

To trace real failures, use a consistent ID generated or validated by a trusted edge layer, for example:

```http
GET /v1/orders/123 HTTP/1.1
Host: api.example.test
Accept: application/json
X-Request-ID: req-2026-001

```

The gateway can start a **span** in distributed tracing and forward `traceparent` per the system's mechanism. The origin logs the same trace ID so one request can be correlated across gateway, service replica, and dependencies. However, **client-supplied IDs must be validated/normalized properly** and never used as proof of identity.

An illustrative log table:

| Hop | Request ID | Route/instance | Result | Duration |
| --- | --- | --- | --- | --- |
| Edge LB | `req-2026-001` | `gateway-B` | Forwarded | 12 ms |
| Gateway B | `req-2026-001` | `order-service` | Auth pass, route match | 8 ms |
| Internal LB | `req-2026-001` | `order-2` | Replica selected | 2 ms |
| Order Service 2 | `req-2026-001` | `GET /v1/orders/123` | `200 OK` | 43 ms |

These figures are purely **illustrative**, not a standard formula: durations across hops can overlap and depend on metric definitions. Reading latency and routes requires knowing where measurements are taken, sampling strategies, and clocks.

When encountering `502`/`504`, a useful checklist:

1. **Client and entry point:** URL/hostname, TLS handshake, HTTP version, connection error vs. HTTP response, request ID.
2. **LB before gateway:** are gateways healthy, which instance was chosen, were there connection/tunnel errors.
3. **Gateway:** route match, auth/rate limit, cache HIT/MISS, upstream called, status generated by gateway or forwarded.
4. **Internal LB:** healthy replica list, reason for picking or skipping an instance, connect/read timeout errors.
5. **Origin:** which handler ran, what status/body was created, was data written, dependency timing.
6. **Response path:** any redirect, cache, rewrite, compression, or dropped connection on the return hop.

## 13. Illustrative Configuration: Balancing Order Service with Nginx

Example using Nginx as an **L7 reverse proxy and load balancer** for three Order Service replicas. Assume Nginx runs on an internal network, hostnames `order-1`, `order-2`, `order-3` are resolvable, and the client/gateway calls port `8080`. This configuration **illustrates load balancing functionality**, not a complete production configuration:

```nginx
upstream order_backends {
    least_conn;
    server order-1:8080 max_fails=3 fail_timeout=10s;
    server order-2:8080 max_fails=3 fail_timeout=10s;
    server order-3:8080 max_fails=3 fail_timeout=10s;
}

server {
    listen 8080;
    server_name orders.internal.example.test;

    location /v1/orders/ {
        proxy_pass http://order_backends;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $remote_addr;

        proxy_connect_timeout 2s;
        proxy_read_timeout 10s;
    }
}
```

Reading the configuration:

1. `upstream order_backends` declares a **three-instance pool**; `least_conn` prefers the target with fewer active connections according to Nginx's algorithm.
2. `max_fails` and `fail_timeout` are **passive** failure evaluation parameters when selecting an upstream under corresponding conditions; they do not turn this example into a full active health-check system.
3. `location /v1/orders/` only matches paths with the `/v1/orders/` prefix. A route for `/v1/orders` itself (without trailing `/`) must be configured separately if the API uses that URL.
4. `proxy_pass http://order_backends` specifies no URI after the upstream name, so it preserves the request path per Nginx behavior (without automatically stripping `/v1/orders/`).
5. `$request_id` generates/reads an Nginx-side ID for correlation; the backend can log this ID if tracing contracts align.
6. `$remote_addr` is **the direct peer IP seen by Nginx**. If a gateway sits in front, this may be the gateway's IP, not the end user's IP. Getting the real IP requires proper trusted proxy configuration.
7. `$scheme` is the scheme of the **hop arriving at Nginx**. Since the example uses internal HTTP on port `8080`, it can be `http` even if the user accessed the edge earlier via HTTPS. Passing the **public scheme** requires a proper, trusted proxy/header chain.

Do not trust `X-Forwarded-For` from the Internet by default to determine user IPs. When placing Nginx behind an API gateway, you also need to ensure the proxy can only be called by the gateway, routes are properly protected, upstream transport and timeouts match, and logging, TLS/mTLS (if required), size limits, readiness, and graceful instance shutdown are configured.

### Gateway Routing Is a Separate Step from Upstream Balancing

The following is **pseudoconfiguration** (not runnable syntax for a specific product) showing how a gateway decides the logical service before a pool selects a replica:

```yaml
# Pseudoconfiguration: illustrates the concept, not a file to deploy
routes:
  - match:
      host: api.example.test
      pathPrefix: /v1/orders
      methods: [GET, POST]
    policies:
      authentication: required
      rateLimit: enabled
    upstreamService: order-service

services:
  order-service:
    endpoints:
      - order-1:8080
      - order-2:8080
      - order-3:8080
    loadBalancing: least-connections
```

In practice, use the official configuration syntax of your deployed gateway/LB; how routes, policies, discovery, health checks, and algorithms are written depends on each product.

## 14. Practical Observation of Gateways and Load Balancing

The `*.example.test` domains are for illustration only and do not guarantee live servers. Replace them with endpoints from your environment.

### 14.1. Reading Status, Headers, and Redirects

```bash
# Show API status, headers, and body
curl --include \
  --header 'Accept: application/json' \
  https://api.example.test/v1/products/42

# Observe client-visible connection and protocol details
curl --verbose https://api.example.test/v1/products/42

# Explicitly follow redirects (curl does not follow Location by default)
curl --include --location https://api.example.test/old-path
```

Use `--verbose` carefully because it can print authentication credentials or cookies. Output usually only shows the **client-facing hop** and public responses, and does not itself prove which backend replica processed the request.

### 14.2. Sending Multiple Requests and Inspecting Responses

```bash
# Observe multiple calls; only infer instance if the system exposes appropriate observability
curl --include https://api.example.test/v1/orders/123
curl --include https://api.example.test/v1/orders/123
curl --include https://api.example.test/v1/orders/123
```

There is no guarantee the three requests above hit three different replicas: the LB might use keepalive, sticky sessions, hashing, caching, weights, or connection-based algorithms. Verifying load balancing requires checking **LB access logs/metrics** or **service traces**, not guessing just because JSON responses look identical.

### 14.3. Observing Requests with Bodies and Business Outcomes

```bash
# Illustrative command; execute only against test environments permitted to write data
curl --include \
  --request POST \
  --header 'Content-Type: application/json' \
  --header 'Accept: application/json' \
  --data '{"productId":42,"quantity":1}' \
  https://api.example.test/v1/orders
```

If the response is `201 Created`, the client can check `Location` to locate the created resource. If the request times out after sending, **do not automatically resend POST** before checking the idempotency contract or order state.

### 14.4. How to Read Useful Headers

| Header | Accurate interpretation |
| --- | --- |
| `Location` | Redirect target URI or newly created resource, depending on status |
| `Retry-After` | Wait duration before retrying, if provided |
| `Via` | May indicate some HTTP intermediaries that processed the message; not a complete trusted map |
| `Age` | Suggests the response was served via a cache per HTTP caching rules |
| `X-Request-ID` / `traceparent` | Helps correlate logs/traces when components propagate them consistently |
| `Server` / CDN-specific headers | Public info set by the component emitting the response; insufficient to prove which layer ran business logic |
| `Cache-Control` / `Vary` | Essential for evaluating cacheability and whether variants must be separated |

## 15. Misconceptions to Avoid

- **"API gateway and load balancer are always two separate physical boxes."** No. One L7 proxy can handle both API routing and balancing; many systems split them into multiple layers.
- **"The LB always sits before the gateway."** There is no fixed order; an LB can balance **gateway instances** or **application replicas** behind the gateway.
- **"Load balancing means every request goes to a different backend."** No. L4 typically distributes connections/flows; keepalive, HTTP/2 multiplexing, or affinity can keep many requests on the same target.
- **"If the gateway handles auth, the backend needs no permission checks."** No. The origin still needs to protect resources/tenants and only trust identity across a designed trust boundary.
- **"Getting `429` means the backend is overloaded."** Not necessarily. It could simply be a quota/rate limit at the gateway even while the backend is idle.
- **"Getting `200` means the origin just ran."** No. A gateway/CDN cache can return a response without contacting the origin.
- **"Seeing `502` immediately tells you backend code has a bug."** No. Upstream TCP/TLS failures, proxy framing issues, or invalid responses can also cause `502`.
- **"HTTP/3 at the client means the whole system uses HTTP/3."** No. Gateway/LB/origin hops can use different protocols.
- **"Retrying every request through the LB is safe."** No. `POST` may already have written data when the response was lost.
- **"`X-Forwarded-For` is always the real IP."** No. You must inspect the trusted proxy chain and avoid spoofed data.

## 16. Self-Check Scenarios

**Scenario 1.** An API gateway has three instances. An LB sits in front of the gateway, and three Order Service replicas sit behind it. **Which target groups** need balancing, and what role does the gateway still perform?

**Scenario 2.** A client uses HTTP/2 and maintains a long-lived connection to an L4 LB. Multiple consecutive requests all reach the same gateway instance. Is the load-balancing algorithm definitely broken?

**Scenario 3.** The gateway returns `429 Too Many Requests`. The Order Service backend has no log of this request. Is this necessarily a logging failure? What should you check?

**Scenario 4.** The gateway routes `/v1/payments` to Payment Service, and the internal LB selects replica `payment-2`. The client drops connection after sending `POST` without receiving a response. Should it immediately retry via `payment-3`?

**Scenario 5.** A gateway receives HTTPS from the client and calls HTTP to the origin; the browser displays the HTTPS lock icon. Is the entire path encrypted?

**Scenario 6.** The client receives `504 Gateway Timeout` while origin logs show it wrote the order. Explain why both observations can be true simultaneously.

### Reference Answers

1. The ingress LB balances **gateway instances**; the gateway selects the **logical service** by route and applies policies; the gateway or internal LB can balance **Order Service replicas**.
2. No. L4 can hold one TCP connection to the same target while HTTP/2 multiplexes many streams/requests over that connection.
3. Not necessarily. The gateway can stop the request at rate-limit policy and generate `429` itself. Check quota configuration, rate-limit keys, gateway logs, and `Retry-After` if present.
4. Do not retry arbitrarily. The request may have created a transaction; an idempotency key/reconciliation mechanism and API-defined retry policy are needed.
5. Not necessarily. HTTPS protects the hop up to the TLS termination point; if the gateway uses HTTP to the origin, the internal hop must be assessed separately and appropriately secured.
6. The gateway can exceed its upstream wait time and generate `504` **after the origin has already executed side effects**, yet before the gateway receives the corresponding HTTP response.

---

**Remember:** The **API gateway** decides whether an HTTP request is allowed to proceed and routes it to which **logical service**; the **load balancer** chooses a serving target within a healthy **instance pool**, either before or after the gateway. A system can combine both functions or deploy multiple layers. To understand the full request–response journey accurately, trace **URL → entry point → gateway policies → route → replica → origin → status/headers/body → return path**, identifying each HTTP/TLS hop, cache, redirect, and potential failure point.
