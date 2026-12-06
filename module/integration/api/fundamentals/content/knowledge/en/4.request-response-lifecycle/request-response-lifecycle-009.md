# Impact of Proxies, Gateways, and Load Balancers on Observable Behavior

When an application calls `POST /v1/orders`, the call rarely travels straight from the client to the order-processing code. It may pass through DNS, CDNs, proxies, load balancers, API gateways, a service mesh, and multiple backends before a response arrives. **What the client observes is the result of the entire intermediary chain**, not necessarily what an individual backend did.

For example, a gateway may return `504 Gateway Timeout` while the backend just committed an order successfully yet replied too late. A proxy may rewrite `/public/v1/orders` to `/v1/orders` before forwarding to the backend. A cache layer may return `200 OK` without calling the backend on that request. A load balancer may send two consecutive requests to two different replicas.

In an API integration contract, this directly affects how **request–response, resource IDs, security, timeouts, retries, performance, and compatibility** are designed. To operate reliably, you must separate client behavior, intermediary behavior, and business-service behavior.

## 1. Which layers can a request pass through?

Example architecture:

~~~mermaid
flowchart LR
    C["Client / partner system"] --> E["CDN / edge proxy / WAF"]
    E --> L["Load balancer"]
    L --> G["API gateway"]
    G --> S["Orders service"]
    S --> D[("Database")]
    G --> A["Inventory service"]
~~~

The exact path is not fixed: a single gateway may act as both reverse proxy and load balancer; a CDN may handle TLS termination, WAF, and caching; in some systems clients connect straight to the gateway. The diagram is an illustrative model for identifying **boundaries of responsibility**.

| Component | Typical role | Observable impact on client |
| --- | --- | --- |
| Forward proxy | Acts on behalf of the client to reach external servers | May restrict targets, alter connections, block requests, or require proxy auth |
| Reverse proxy | Acts on behalf of the server to accept and forward requests | Modifies headers, routes, buffers bodies, caches, times out, or emits errors |
| API gateway | Common entry point applying routing and API policies | Authenticates, performs coarse authorization, rate-limits, transforms requests/responses, versions, retries |
| Layer 4 (L4) load balancer | Distributes connections by TCP/UDP and network info | Picks destination, closes connections, runs health checks; usually does not inspect HTTP paths |
| Layer 7 (L7) load balancer | Distributes based on HTTP host, path, method, or headers | Routes by API, alters headers, enforces timeouts, returns HTTP errors |
| CDN / edge cache | Places content near clients and caches responses when appropriate | Serves cached responses, adds headers, alters latency or freshness |
| WAF | Detects/blocks requests per application protection rules | May return `403` or block pages before requests reach the app |
| Service mesh / sidecar | Coordinates service-to-service communication | mTLS, retries, timeouts, circuit breakers, telemetry, replica selection |

**Do not equate product names with roles:** one component may perform several functions; actual behavior depends on configuration and placement along the path. With an L4 load balancer that does not decrypt HTTP, do not expect it to edit JSON or read `Authorization`. Enforcing policies by route and header requires a component capable of application-protocol handling at the right hop.

### Where do these layers sit?

~~~text
Client application
  ↓ HTTP request (logical operation)
HTTP library, DNS, TCP/TLS
  ↓
Edge / CDN / WAF
  ↓ may open a new TLS connection to origin
Load balancer / API gateway
  ↓ may rewrite, retry, buffer, and open another connection
Application backend
  ↓
Database / dependent services
~~~

Each arrow may represent a **different connection or stream**. The client–gateway and gateway–backend legs may use different HTTP versions. Therefore, "client-side TLS succeeded" is not enough to prove the gateway–backend leg is also encrypted or established.

## 2. Separating three truths: what the client sees, what the gateway did, and what the backend did

A request crossing intermediaries has three perspectives:

1. **Client:** which bytes it sent, whether it received an HTTP status and complete body, or hit a timeout or reset?
2. **Gateway/proxy:** did it accept and authenticate the request, which upstream did it pick, did it recover connections, retry, serve cache, or generate an error?
3. **Backend:** did the handler run, commit a transaction or emit events, and when was the response generated?

The table below illustrates why these three views do not always align:

| What the client observes | What may actually have happened | Correct conclusion |
| --- | --- | --- |
| `200 OK` | Gateway served data from cache | Do not assume the backend was called this time |
| `201 Created` + `Location` | Backend created resource and response traversed gateway | Can use the published URI to read back per contract |
| `401 Unauthorized` | Gateway blocked due to missing/invalid token | Business handler may not have run |
| `429 Too Many Requests` | Gateway applied rate limit | Backend is not necessarily overloaded |
| `502 Bad Gateway` | Gateway hit an upstream communication error or invalid reply | Insufficient to conclude transaction state |
| `503 Service Unavailable` | Gateway found no healthy upstream or backend is overloaded | Analyze error source and retry policy |
| `504 Gateway Timeout` | Gateway timed out waiting for upstream | Backend may still be running or already committed |
| Client timeout, no status received | One of several network legs or layers exceeded client's deadline | Business outcome is **unknown** |
| `200 OK` but body truncated | Connection broke after headers were sent | Response has not been read completely or validly |

**HTTP status is an observation of one communication attempt, not absolute proof of all downstream business effects.** Especially for creating orders, payments, or shipments, you need a way to reconcile outcomes when the network fails.

## 3. Impact on timeouts and overall call deadlines

Each hop can set its own timeout:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Orders API
    participant I as Inventory
    C->>G: POST /v1/orders (client deadline: 3 seconds)
    G->>O: Forward (upstream timeout: 2 seconds)
    O->>I: Reserve stock (timeout: 1.5 seconds)
    I-->>O: Result
    O-->>G: Order creation response (may arrive late)
    G-->>C: Response or error from gateway
~~~

These limits are illustrative only. **Each component may start its timer at a different point**, and limits may apply to connecting, waiting for response headers, idle gaps between bytes, or the whole request. Thus you cannot simply sum three timeouts to deduce how long the client will wait.

### Timing limits often confused

| Limit | Where applied | Meaning |
| --- | --- | --- |
| Client connect timeout | Client → edge/gateway | Wait to establish a new connection |
| Client overall deadline | Client | Maximum time client accepts for the whole call as defined |
| Gateway upstream connect timeout | Gateway → backend | Wait to open an upstream connection |
| Gateway upstream response timeout | Gateway → backend | Wait for response or response phase per config |
| Proxy idle timeout | Connection or stream | Closes after prolonged inactivity |
| Backend handler timeout | Backend | Execution time cap on the handler |
| Dependency timeout | Backend → DB/other service | Wait cap on dependent systems |
| Connection drain timeout | Gateway/load balancer when removing a replica | Time for existing requests/connections to finish before closing |

An **idle timeout** does not inherently bound total request duration: if small trickles of data arrive periodically, the stream can drag on. Conversely, a short **overall deadline** can sever a stream even while data flows steadily.

### Timeout order produces different responses

Suppose the client waits at most 3 seconds and the gateway waits for upstream at most 2 seconds:

- The gateway expires first and may return `504 Gateway Timeout` to the client around second two, if it can still emit a response.
- If the client expires first or the link breaks, the client may see an exception with **no HTTP code at all**.
- The backend may keep processing if cancellation is not propagated or handled.
- A proxy may close the connection before the client's deadline due to an idle timeout or load limit; the client sees a reset or read failure.

Design an **end-to-end time budget**, propagate remaining time to cooperating layers, and avoid starting new work once the deadline leaves no useful margin.

### Example budget for a short read call

~~~text
Client deadline:           3000 ms
Client margin:              200 ms
Gateway processing/routing: 150 ms (assumed)
Upstream processing cap:   2400 ms (illustrative)
Remainder:                 for connection, network, body transfer, and variance
~~~

This is not a rigid formula for all applications. Measure real latency percentiles, including **connection pool wait, TLS, gateway queueing, backend, and body reading**. If multiple sub-requests run sequentially, they must share remaining budget; retries must also fit inside the same overall deadline.

## 4. Critical scenario: gateway returns 504 after backend already committed

Suppose the sales system sends an order-creation request:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: pos-order-20261127-157

{
  "customerId": "cus_104",
  "items": [
    { "sku": "SKU-RED-01", "quantity": 2 }
  ]
}
~~~

A possible timeline:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as API gateway
    participant O as Orders API
    participant D as Database
    C->>G: POST /v1/orders + idempotency key
    G->>O: Forward request
    O->>D: INSERT order ord_517
    D-->>O: COMMIT succeeded
    Note over G: Upstream timeout at 2.0 seconds
    G-->>C: 504 Gateway Timeout
    O--xG: 201 Created arrives past limit
    C->>G: Retry same key, same content
    G->>O: Forward/replay per policy
    O-->>G: Return stored result for order ord_517
    G-->>C: Result matching initial creation
~~~

The client sees a `504` error even though order `ord_517` already exists. If it resends `POST` with a new request ID and the backend lacks duplicate control, two orders can be created.

**The API contract must handle "uncertain outcomes."** Common approaches:

- **Idempotency key:** the same key and valid request count as the same business intent within the published scope and retention period.
- **Client reference ID:** allows querying a submitted request by a unique ID rather than re-creating it.
- **Read/reconciliation endpoint:** looks up the resource or task status after a timeout.
- **Async task with ID:** if work routinely exceeds gateway timeouts, return `202 Accepted` with `Location` to track status instead of holding a request open for a long time.

`Idempotency-Key` in the example is an **application contract convention**; its presence does not automatically make gateways/backends deduplicate. Specify uniqueness constraints, retention time, same-key different-payload handling, and consistency when storing results. If the gateway is configured to retry `POST`, safety policies must likewise rely on operation idempotency and duplicate detection.

## 5. Gateways can turn one client call into multiple upstream calls

Some proxies, gateways, or service meshes are configured to retry on connection errors, upstream `5xx` responses, or timeouts. Then:

~~~text
Client sends 1 request
     ↓
Gateway attempt 1 → backend A (timeout)
Gateway attempt 2 → backend B (succeeded)
     ↓
Client receives 1 response
~~~

To the client, this is **one call**; to the backend system, it may be **two handler executions**. If backend A already wrote data before losing the response, backend B cannot tell it is the same business intent without a shared mechanism.

| Request | Gateway auto-retry? | Conditions to consider |
| --- | --- | --- |
| `GET` read order | Possible, within suitable limits | Control deadlines, load, and replica consistency |
| `HEAD` | Possible | Ensure no out-of-contract business side effects |
| `PUT` replace resource | Semantically idempotent | Check update preconditions, ETag, and conflicts |
| `DELETE` | Semantically idempotent | Repeated calls may return different codes without creating wrong repeated effects |
| `PATCH` | Not idempotent by default | Depends on patch format and conditions |
| `POST` create order/payment | **Not safe by default** | Requires deduplication or policy prohibiting auto-retries |

Even an HTTP-idempotent `GET` can still cause DB load or cost; aggressive retries can worsen overload.

### Retry amplification

If the client, gateway, and service mesh **each try up to 3 times**, one client request can trigger up to `3 × 3 × 3 = 27` attempts at deep layers in the worst case, excluding downstream calls. This is why you must decide **which layer owns retries** and apply retry budgets, backoff, jitter, circuit breakers, or load shedding when needed.

Timeouts and retries cannot fix a system lacking processing capacity. Under overload, reduce accepted work, cap queues, and return structured errors so clients throttle down.

## 6. Paths and queries may be rewritten before reaching the backend

The client may call a public URL:

~~~http
GET /public/v1/orders/ord_517?include=items HTTP/1.1
Host: api.example.com
~~~

The gateway may be configured to forward to:

~~~http
GET /v1/orders/ord_517?include=items HTTP/1.1
Host: orders.internal.example
~~~

These are **two different request targets** at two hops, yet they can represent the same resource in the public contract. The backend should not construct public URLs by concatenating its internal hostname with the path it sees.

### Points to check when rewriting

1. **Prefixes and versions:** the gateway strips `/public`, rewrites `/v1`, or routes by tenant; public API semantics must remain intact.
2. **Trailing slash:** are `/orders` and `/orders/` treated as the same address or redirected?
3. **Case sensitivity:** some routers are case-sensitive; do not lowercase IDs out of habit if the contract treats IDs as case-sensitive.
4. **Percent-encoding:** are `%2F`, `%2E`, and `%25` preserved or decoded before routing?
5. **Query parameters:** does the proxy reorder, drop repeated parameters, alter `+`, or re-encode?
6. **Redirects and `Location`:** after creating a resource, `Location` must point to a URI the client can actually use.
7. **Signatures/canonical requests:** if requests are signed over method, path, query, and headers, an unaccounted-for rewrite can break signature verification.

### `Location` mismatch after creating a resource

Response unsuitable for external clients:

~~~http
HTTP/1.1 201 Created
Location: http://orders-service.default.svc.cluster.local:8080/orders/ord_517
~~~

The internal address is unusable from partner networks and can also leak infrastructure topology. A contract-compliant public response might be:

~~~http
HTTP/1.1 201 Created
Location: https://api.example.com/public/v1/orders/ord_517
~~~

Backend and gateway must agree on who constructs public URIs and which headers are trusted to build them. Never infer scheme/host directly from arbitrary client-supplied headers.

### Special characters and authorization consistency

A risky example:

~~~text
External request:       /v1/files/%252e%252e%252fprivate
Gateway decodes once:   /v1/files/%2e%2e%2fprivate
Backend decodes twice:  /v1/files/../private
~~~

If the gateway checks permissions on one path while the app executes on the post-decode path, **route confusion, authorization bypass, or path traversal** can arise. The contract needs consistent serialization and parsing rules; router, gateway, and backend must be tested together. Use opaque IDs for business entities whenever possible rather than embedding free-form filenames or paths in resource URIs.

## 7. Proxies alter headers and observable metadata

Proxies/gateways often add or adjust headers:

| Header / header group | Common purpose | What to control |
| --- | --- | --- |
| `Host` or HTTP/2 `:authority` | Specifies the target host of the request | Validate allowed hosts; never build URLs from arbitrary hosts |
| `Forwarded` | Standardizes upstream hop info such as `for`, `proto`, `host` | Trust only from proxies configured as trusted |
| `X-Forwarded-For` | Chain of IP addresses across proxies per common convention | Can be spoofed by clients if the gateway does not sanitize properly |
| `X-Forwarded-Proto` | Client-side scheme, e.g., `https` | Must be verified from a trusted proxy to avoid spoofing |
| `X-Forwarded-Host` | Original host per proxy convention | Use with controls to prevent open redirects or host-header injection |
| `X-Request-Id`, `traceparent` | Correlates logs and traces across components | May be generated/normalized at edge; prevent untrusted input from controlling logs |
| `Authorization` | Caller authentication credentials | Forward only per policy, never log tokens |
| `Idempotency-Key` | Identifies repeated write requests per contract | Do not drop or alter across hops on retries |
| `Cache-Control`, `ETag`, `Vary` | Coordinates caching and conditional requests | Must preserve representation semantics and access control |

An example request forwarded by a gateway:

~~~http
GET /v1/orders/ord_517 HTTP/1.1
Host: orders.internal.example
Forwarded: for=198.51.100.22;proto=https;host=api.example.com
X-Request-Id: req_b5e7
Authorization: Bearer <access-token>
~~~

The address `198.51.100.22` is a documentation example address, not a real user. Across multiple proxies, `Forwarded` or `X-Forwarded-For` may contain multiple hops; the system must define **which hops are trusted and how the source IP is selected**.

### Do not trust forwarded headers sent by clients

If a caller sends:

~~~http
X-Forwarded-For: 127.0.0.1
X-Forwarded-Proto: https
X-Forwarded-Host: attacker.example
~~~

and the application trusts these values as gateway metadata, it can misidentify the IP, scheme, or host. That affects rate limits, origin checks, redirect generation, absolute URL construction, and security.

**Rule:** proxies at the trust boundary must strip, overwrite, or manage spoofable headers; backends trust metadata only from recognized hops. Apply this rule consistently, especially when chaining CDNs, load balancers, and gateways.

### Hop-by-hop vs. end-to-end headers

Some headers control the **connection between two hops**, such as `Connection` and fields listed by it under HTTP/1.1 mechanisms. Proxies must not mechanically copy hop-by-hop metadata as if it were an end-to-end commitment. `Transfer-Encoding` and framing also have different rules between HTTP/1.1 and HTTP/2.

Conversely, headers carrying business and contract meaning such as `Content-Type`, `If-Match`, `Idempotency-Key`, or relevant authentication headers must be forwarded or handled under explicit policy. If a gateway accidentally drops `If-Match`, the backend may accept an unconditional update the client intended to guard.

## 8. TLS termination and security boundaries

"The client uses HTTPS" does not automatically mean the backend also receives the request over TLS. There are at least three options:

~~~text
A. TLS passthrough
Client ==TLS==> Load balancer ==TLS==> Backend
                   (no HTTP decryption at L4 LB)

B. TLS termination at gateway
Client ==TLS==> Gateway --internal HTTP--> Backend

C. TLS termination followed by re-encryption
Client ==TLS==> Gateway ==TLS / mTLS==> Backend
~~~

The choice depends on environment and security policy. In B, the gateway–backend leg uses unencrypted HTTP, so network boundaries and infrastructure trust must be assessed. In C, internal links can use TLS or mTLS to authenticate services.

### Common integration mistakes

- The backend assumes the request arrived over HTTP and builds redirects with `http://...` even though the client used HTTPS, causing broken redirects or loops.
- The backend relies directly on the connection IP, which is the gateway's IP, and uses it to distinguish end users.
- The gateway validates tokens, but the backend skips resource-level authorization: requests to `/orders/{id}` can accidentally read another tenant's data if backend policy is missing.
- Expired TLS certificates, hostname mismatches, or cipher settings on one hop break connectivity before the backend handler is ever called.
- The gateway passes internal identity headers that outsiders could spoof if no trust boundary is enforced.

In API integration, **caller authentication**, **service authentication on internal hops**, and **resource-level authorization** are separate responsibilities. Where each is enforced must be explicit; validating a token once at the gateway does not automatically secure every backend in every deployment model.

## 9. Load balancing changes which replica handles a request

A load balancer picks a destination among interchangeable backends:

~~~mermaid
flowchart LR
    C["Client"] --> LB["Load balancer"]
    LB --> A["Orders replica A"]
    LB --> B["Orders replica B"]
    LB --> D["Orders replica C"]
    A --> DB[("Shared data / state")]
    B --> DB
    D --> DB
~~~

One request may hit replica A, the next replica B. The client still sees the same public URI `/v1/orders/ord_517`. Therefore, **the API contract must not depend on the client always routing to the same process**.

### Consequences to manage

- **Session and task state:** if a replica stores sessions or job outcomes solely in local memory, a subsequent request hitting another replica will miss them. Use shared state or an explicit distributed-state strategy.
- **Per-replica caches:** replicas A and B may hold differently aged data. If the API promises read-after-write, define how consistent reads are achieved.
- **Mixed versions during rollouts:** during rolling deployments, old and new replicas serve concurrently; both must honor the published contract.
- **Health checks:** a replica healthy at TCP level may not handle business requests well; use suitable health/readiness checks.
- **Connection draining:** when removing a replica from rotation, handle in-flight requests and long-lived connections like SSE/WebSocket cleanly.
- **Sticky sessions:** useful in some systems, but never implicitly assume every follow-up request returns to one replica; failover can break stickiness.

### Example of unshared task state bug

~~~text
POST /v1/export-jobs  → replica A → creates job_91 only in A's RAM
GET  /v1/export-jobs/job_91 → replica B → 404
~~~

The client receives `404` for a newly created job even though the endpoint validly returned `202` moments earlier. The root fix is **shared job state persistence** or a published, compatible partitioning/routing architecture. Adding sticky sessions only hides the bug temporarily and fails if A goes down.

### Health checks affect client status codes

If no healthy upstream remains, the load balancer/gateway may return `503` or another error per implementation. If an open connection closes when a replica leaves the pool, the client may see a reset even though requests previously worked fine. Include these behaviors in retry and reconciliation policies.

## 10. Proxy buffering changes when the client sees data

A backend may send an early response or stream chunks, yet a proxy configured to **buffer** waits before forwarding to the client. This affects observed latency and how clients handle data.

~~~text
Backend:  header → chunk 1 → chunk 2 → chunk 3
Proxy:    [       accumulated in buffer      ] → flush once
Client:                                           finally receives data
~~~

Consequences:

- **Client TTFB** can be much higher than when the backend actually sent headers.
- Server-Sent Events (SSE) may arrive in batches instead of event by event; heartbeats fail to arrive in time and connections close due to idle timeouts.
- For large uploads, a proxy may read the entire body before forwarding upstream; the backend cannot stream-process the upload from the start.
- Proxies may enforce body size limits and return `413 Content Too Large` before the backend runs, or enforce different limits than the backend.
- Once a proxy sends headers to the client, errors mid-body cannot easily change the status code.

### SSE and long polling require tailored settings

SSE example:

~~~http
GET /v1/jobs/job_91/events HTTP/1.1
Accept: text/event-stream
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache

id: 17
event: job.progress
data: {"jobId":"job_91","progressPercent":60}

id: 18
event: job.completed
data: {"jobId":"job_91","status":"completed"}

~~~

If a proxy buffers every chunk before forwarding, the client may see no progress until the connection closes. For SSE, verify **buffering, HTTP version, idle timeouts, heartbeats, connection limits, and caching policies** at every hop.

**Long polling** can also time out at the gateway before the server has a chance to respond. The client then keeps getting errors instead of a valid "no changes yet" response. Client, proxy, and handler wait limits must align with the chosen interaction model.

### WebSocket and gRPC through proxies

- **WebSocket:** requires protocol upgrade or equivalent mechanism supported by the proxy; not every standard HTTP-routing gateway forwards bidirectional connections automatically.
- **gRPC:** depends on HTTP/2 and hop support for streams/metadata/trailers; a gateway translating gRPC to JSON/HTTP must be designed explicitly.
- **HTTP/2 multiplexing:** multiple streams share one connection; per-stream limits or stream resets differ from losing the whole TCP connection.
- **Trailers:** if the protocol/application uses trailing response metadata, verify proxies support and forward them properly.

When a client sees "streams disconnect randomly after 60 seconds," check proxy and gateway timeouts/heartbeats before blaming backend business logic.

## 11. CDN/proxy caching can prevent the backend from being called

A proxy or CDN can store responses and serve them from cache for matching requests. This reduces latency and system load, but can cause clients to receive **stale data** or, if misconfigured, **data they are not authorized to see**.

Public resource example:

~~~http
GET /v1/catalog/products/sku_17 HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "catalog-42"

{
  "id": "sku_17",
  "name": "Insulated bottle",
  "priceMinor": 250000
}
~~~

With an appropriate cache policy, another call within the freshness window can be served directly at the edge. **Exactly when a cache is used** also depends on request method, status, headers, cache key rules, and other policies.

### Private caching and authenticated data

Order responses usually contain personal or permission-scoped data:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "ord_517",
  "customerId": "cus_104",
  "status": "confirmed"
}
~~~

`private` forbids shared caches from storing the response; `no-store` instructs caches not to store the request/response per HTTP caching rules. Depending on sensitivity and performance needs, APIs may choose less restrictive policies with appropriate controls, but **must never carelessly share authorized data across tenants in a shared cache**.

Check these commonly overlooked details:

1. **Cache key:** does it include host, path, and all query parameters that affect content?
2. **Authorization/cookies:** does the cache avoid sharing responses from authenticated requests across users?
3. **`Vary`:** if content depends on `Accept-Language` or other headers, is that represented properly in the key when needed?
4. **`ETag` and `If-None-Match`:** does the proxy respond `304 Not Modified` matching the representation the client holds?
5. **Invalidation:** after updating a resource, how soon does the cache expire or refresh?
6. **Stale content:** does the API allow serving stale content when origin fails; if so, which data is permitted?
7. **Query normalization:** two URLs with different parameter orders may cache differently; never alter filter semantics when normalizing.

A cache hit can produce `200 OK` with no corresponding request log on the backend. When troubleshooting, examine edge/cache telemetry alongside application telemetry.

### Caching and payment/order status

Do not use the same long-TTL cache policy for a public catalog and high-accuracy payment status. If an API promises reading back fresh status after a write, the cache layer must honor that guarantee via bypass, invalidation, or equivalent consistency mechanisms. If the contract permits stale reads, publish the lag window or consistency model explicitly.

## 12. API gateways can generate errors the backend never sees

Gateways typically enforce policies before routing:

~~~mermaid
flowchart TD
    R["Request reaches gateway"] --> W{"WAF / schema check?"}
    W -->|"Rejected"| X["4xx from gateway"]
    W -->|"Valid"| A{"Auth / permissions?"}
    A -->|"Failed"| Y["401/403"]
    A -->|"Passed"| L{"Rate limit / quota?"}
    L -->|"Exceeded"| Z["429"]
    L -->|"Allowed"| U{"Healthy upstream?"}
    U -->|"No"| S["503 or matching error"]
    U -->|"Yes"| B["Forward to backend"]
    B --> Q["App processes business logic"]
~~~

Check order is **illustrative** and may differ by architecture. A `401` response from the gateway may have a different body than a `401` from the backend unless unified by the contract. That forces clients to write multiple error-parsing branches for the same condition.

### Standardizing errors at the edge

A standard error using `application/problem+json` can be shared across both backend and gateway:

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 15
X-Request-Id: req_6f2

{
  "type": "https://api.example.com/problems/rate-limit",
  "title": "Rate limit exceeded",
  "status": 429,
  "code": "RATE_LIMITED",
  "requestId": "req_6f2"
}
~~~

Extension fields `code` and `requestId` are conventions of this example API. The contract should specify whether errors originating from the gateway or backend **share the same minimal schema**, and in which cases connections break before any body is received.

Categorized status signals help the client:

- **`400` / `422`:** fix request or bad data; do not repeatedly retry identically.
- **`401`:** handle authentication through the supported flow.
- **`403`:** check permissions; do not escalate retry frequency.
- **`404`:** check resource/tenant and information-hiding rules.
- **`409` / `412`:** re-read state or resolve conflict.
- **`429`:** throttle down; consider `Retry-After` if present.
- **`502` / `503` / `504`:** evaluate bounded retries, write safety, and remaining deadline.

**`408 Request Timeout`** per HTTP semantics relates to the server not receiving a complete request on time; do not treat it as a synonym for `504`. Some proxies log **`499`** when the client closes the connection: this is an implementation-specific log code, **not a standard HTTP status code clients can expect**.

### Gateways may handle CORS and preflight

For cross-origin browser apps, `OPTIONS` preflight requests may be answered by the gateway before reaching the backend. If CORS configuration omits `Authorization` or `Idempotency-Key` headers the client needs, the browser may block the call even when the backend endpoint is implemented properly.

CORS is enforced by browsers; **it does not replace API authentication and authorization**. For server-to-server clients, browser CORS behavior usually does not apply. Contracts and edge configuration must align on which methods/headers are allowed when browsers are consumers.

## 13. Proxies can transform representations and body transfer

A JSON response passing through a proxy may be compressed, chunked, or transferred over HTTP/2. These transformations affect what the client receives and how it monitors traffic:

- **`Content-Encoding: gzip`:** bytes on the wire may be compressed; HTTP libraries may decompress automatically.
- **`Content-Length`:** if present, represents the **byte length of the message content** per applicable rules; not the Unicode character count.
- **`Transfer-Encoding: chunked`:** an HTTP/1.1 framing mechanism; must not be carried verbatim into HTTP/2.
- **Body limits:** the gateway may reject large requests before the backend receives them.
- **Header normalization:** HTTP/2 has specific constraints, such as lowercase header names on the wire; applications must not depend on header casing.
- **Compression and security:** avoid compressing or reflecting sensitive data carelessly when an attacker can influence response content; limit decompressed size to prevent overload.

If a proxy has already sent `200 OK` and started streaming the body before the connection drops, the client may receive an **incomplete response**. You cannot reliably change the initial status to `500` after headers have been sent. The client must read the full body and validate JSON/schema—and checksums if appropriate—before treating an important response as successful.

### Content-Type and schema translation

If a gateway translates SOAP/XML, gRPC, or internal formats into public JSON, the final behavior must match the external contract:

- Field names and data types preserve the schema.
- Timestamps, monetary amounts, and units do not lose precision or change meaning.
- Upstream errors map to published HTTP codes and application error codes.
- Resources are identified by canonical IDs/URIs, without leaking internal endpoints.

A gateway capable of transformation does not guarantee correct translation; test the contract from the outer edge through the backend.

## 14. End-to-end observability: where to measure to find root causes

A multi-hop request produces multiple timing records and IDs. Do not rely on a **single backend latency metric** to explain the entire user experience.

| Measurement point | Metrics to inspect | What can be inferred |
| --- | --- | --- |
| Client | Total time, connect, TTFB, body read, timeouts/resets | How long the user actually waited |
| CDN/edge | Cache hit/miss, WAF blocks, bytes, edge latency | Whether the request was blocked or served at edge |
| Load balancer | Selected upstream, health, connection errors, resets | Whether distribution failed or replicas drained |
| Gateway | Route, auth result, rate limit, queue, upstream time, retry attempts | Whether the request was altered, cut short, canceled, or retried |
| Backend | Handler latency, status, exceptions, commit ID | How far the application processed |
| Database/dependency | Query latency, timeouts, transaction commits, dependency failures | Cause of slowness and actual effects |
| System-wide | Trace ID, correlation ID, event ID/idempotency key | Links records belonging to the same business intent |

### Distinguishing request ID, trace ID, and business IDs

- **Request ID:** identifies a single HTTP request across an HTTP boundary or logged by a gateway.
- **Trace ID:** connects spans belonging to a distributed task; one trace may contain many requests/dependencies.
- **Idempotency key:** identifies one client write intent within a defined scope/TTL.
- **Order ID/job ID:** identifies a durable **business resource**.
- **Event ID:** identifies an event for deduplication and reconciliation.

Never substitute these ID types for one another. A retry may have a new request ID yet the **same idempotency key**; one task may span multiple traces or spans; an order ID persists across many requests.

### Example consolidated observability log across three layers

~~~json
{
  "client": {
    "requestId": "req_91",
    "method": "POST",
    "path": "/v1/orders",
    "elapsedMs": 2040,
    "observedStatus": 504
  },
  "gateway": {
    "requestId": "req_91",
    "route": "orders-create",
    "upstreamAttempts": 1,
    "upstreamTimeoutMs": 2000,
    "generatedStatus": 504
  },
  "backend": {
    "requestId": "req_91",
    "operation": "create-order",
    "committedOrderId": "ord_517",
    "finishedAfterMs": 2300
  }
}
~~~

This is an **illustrative composite record**, not a mandatory log schema. It shows why the frontend observed `504` while the backend created `ord_517`. In practice logs from the three layers are stored separately; correlation links them across timelines and trust boundaries. Never log raw access tokens, payloads containing personal information, or sensitive idempotency keys.

### Distinguishing server latency from client latency

For example, the backend measures handler time at `120 ms`, while the client takes `900 ms`. The gap may come from DNS, TLS handshake, pool wait, proxy buffering, network transit, cache validation, or body transfer. Conversely, the backend may take `600 ms` while the client sees only `20 ms` thanks to a cache hit. **Only compare metrics with the same semantics and scope.**

## 15. Testing strategies to verify proxies/gateways preserve the contract

Unit tests of the handler are necessary but insufficient. You must test through a public entry path matching production or an environment with equivalent intermediary policies, because errors can arise before the handler runs.

| Scenario | Test action | Outcome to verify |
| --- | --- | --- |
| Routing and rewrites | Call public URI with path/query; check routing to backend | Method, parameters, and IDs preserved accurately |
| Resource creation | Successful `POST`, check `Location` | URI has public scheme/host/path and can be read back |
| Post-commit timeout | Deliberately delay response after write succeeds | Client gets error yet can reconcile without duplicates |
| Proxy retries | Trigger transient upstream error | Attempt counts logged; write operation not erroneously duplicated |
| Mid-body disconnect | Cut response after headers | Client does not treat incomplete JSON as success |
| Encoded slash / double decode | Try `%2F`, `%252F`, `%2E%2E` | Gateway and router behave consistently, no auth bypass |
| Spoofed forwarded headers | Client sends `X-Forwarded-For`/`Host` | Client metadata does not cross trust boundary |
| Multi-tenant caching | Same path with two tenants' tokens | No cross-tenant data leakage |
| Cache revalidation | `If-None-Match` and ETag | `304`/`200` returns matching representation conditionally |
| Quota exhausted | Exceed client/tenant limits | `429` and retry policy consistent |
| Multiple replicas | Create job on replica A, read on B | Shared resource state, independent of replica RAM |
| Rolling deployment | Run multiple backend versions simultaneously | Schemas and errors remain compatible |
| SSE/long polling | Hold connection and send heartbeats | Not buffered/severed outside policy; reconnect works |
| Browser CORS | Send preflight with required headers | Gateway permits methods/headers per contract |
| Unhealthy backends | Drain all upstreams from pool | Clear client error and clean recovery once healthy |

Some tests require fault-injection tools, staging environments, and traces; the goal is not "force every proxy to return a single code," but to **verify end-to-end behavior matches the published contract**.

### Testing timeouts in the right place

To prove the gateway returns `504` after its upstream limit, simply slowing down the backend **is not enough**: ensure the client deadline is longer than the gateway timeout so the client actually stays around to receive `504`. If the client timeout is shorter, you will observe a client timeout—which is expected. Therefore, document every layer's timeout settings in test scenarios.

### Verifying business execution counts

When testing retries, check **the number of resources created in the database** and emitted events, not just whether the client received a single success response. A call appearing successful after a gateway retry may still have created two records without proper idempotency.

## 16. Designing an API contract aware of intermediary layers

For a new integration API, follow this process:

1. **Map the path from client to system of record.** List hops that may terminate TLS, rewrite URLs, cache, retry, buffer, rate-limit, or generate errors.
2. **Specify public URIs and internal URIs.** Resource IDs/`Location` must make sense to clients; path translation at the gateway is a tested implementation detail.
3. **Design authentication and permissions.** Specify tokens/scopes, tenants, trusted proxies, gateway policies, and final resource authorization.
4. **Allocate deadlines.** Start/end points, per-hop timeouts, remaining budget for dependencies, cancellation policies.
5. **Choose where retries live.** Separate reads from writes; enforce attempt caps and backoff; provide idempotency/reconciliation for resource creation.
6. **Define caching and consistency.** Cache only suitable objects; prevent CDNs from serving private data to the wrong user.
7. **Clarify streaming and large bodies.** Check buffering, headers, sizes, timeouts, flow control, and resumability.
8. **Standardize errors and telemetry.** Clients know how to handle `429`, `502`, `503`, `504`, and transport errors; request/trace IDs propagate cleanly.
9. **Test through real entrypoints.** Verify backend builds run properly through all hops, including rolling deployments and health failovers.
10. **Publish contract limits.** Rate limits, timeouts, data freshness, retry strategies, API versions, and behavior on unexpected failures.

### Sample responsibility table for an orders API

| Responsibility | Primary responsible component | Condition preserved in contract |
| --- | --- | --- |
| Authenticate external access tokens | Gateway and/or centralized auth layer | Block unauthenticated/invalid requests; backend gets trusted caller context |
| Authorize order viewing | Orders service via trusted auth source | No cross-tenant/cross-resource data leaks |
| Route `/v1/orders` | Gateway | Do not alter method, ID, or query meaning |
| Issue order ID and prevent duplicates | Orders service and state store | Same valid request never creates two orders within deduplication scope |
| Upstream call timeout | Gateway | Bounded wait and documented observable errors |
| Overall deadline | Client, propagated downstream when possible | Client does not wait past budget; understands uncertain outcomes |
| Cache public catalog | CDN/gateway | Does not affect private data or violate freshness commitments |
| Normalize request IDs | Edge/gateway | Cross-hop correlation, never trusting spoofed client headers |
| Health and replica distribution | Load balancer | Draining replicas does not break resource consistency |
| Incident tracking | Client + gateway + backend | Logs/metrics/traces separate communication errors from business effects |

The responsibility matrix must reflect actual architecture. A gateway can perform deep authorization checks if given appropriate data/policies, yet **edge checks never justify skipping resource protection at boundaries that could be called directly or mistakenly trusted**.

## 17. Common misconceptions

| Misconception | Why it is wrong | Correct understanding |
| --- | --- | --- |
| "Client getting `504` means backend wrote nothing" | Gateway may expire after backend commits | Look up or safely retry with idempotency key |
| "Proxies only pass bytes so they don't affect APIs" | They can rewrite, cache, transform, buffer, retry, and emit errors | Verify behavior across the full chain |
| "Nothing in backend logs means client never called" | WAF, gateway, or cache may handle it before backend | Check edge/gateway and correlation IDs |
| "One client request always equals one handler run" | Gateway/mesh may retry multiple upstreams | Track attempts and guard against duplicate writes |
| "Client HTTPS means every hop uses TLS" | Gateway may terminate TLS | Specify encryption/auth per hop |
| "`X-Forwarded-For` is always the real IP" | Clients can spoof headers | Trust only trusted proxies and valid hop chains |
| "With a load balancer, sticky sessions always hold" | Failover/rollouts can switch replicas | Use shared state or clear partitioning |
| "SSE is slow because backend sends slowly" | Proxy may buffer and apply idle timeouts | Inspect every hop and streaming config |
| "`200` means client received the full body" | Body may truncate mid-stream | Verify read/parse/integrity |
| "A cache hit is always fresh data" | Caches have TTLs, stale policies, and invalidation lag | Publish consistency and proper cache keys |
| "Every error code comes from the backend" | Gateway/WAF/LB can emit errors before the app | Standardize errors and track origin |
| "Gateway auth means no need to check order permissions" | Valid token does not authorize every ID | Authorize per resource and tenant |
| "Raising timeouts eliminates `504`" | Masks bottlenecks and ties up resources longer | Measure root cause, switch to async if needed |
| "Changing internal paths doesn't affect clients" | `Location`, redirects, signatures, and cache keys can break | Separate public URIs from upstream URIs |

## 18. Checklist before putting an API behind a proxy/gateway/load balancer

- [ ] Documented hops and roles of L4/L7, CDN, WAF, gateway, and service mesh if present.
- [ ] Verified public URIs, host/scheme/path, and rewrite rules from the client perspective.
- [ ] Ensured `Location`, redirects, and returned links never leak internal upstream addresses.
- [ ] Verified auth, conditional update, idempotency, and correlation headers across all hops.
- [ ] Never trust client-supplied `Forwarded`/`X-Forwarded-*`; configured trusted proxies.
- [ ] Enforced appropriate TLS/mTLS at network boundaries requiring protection.
- [ ] Confirmed rate limits, WAF, CORS, and permission checks do not emit out-of-contract errors.
- [ ] Separated client, gateway, handler, dependency, and streaming timeouts with a time budget.
- [ ] Intentionally assigned retries across layers; protected writes with deduplication/reconciliation.
- [ ] Verified load balancing and rolling deployments do not drop resource state on replica switches.
- [ ] Tuned proxy buffering and idle timeouts for SSE, long polling, WebSocket, or gRPC if used.
- [ ] Verified cache keys, TTL, `Cache-Control`, `ETag`, `Vary`, and private data isolation.
- [ ] Ensured clients safely handle gateway/backend error codes and connection drops.
- [ ] Ensured logs/metrics/traces capture client requests, upstream attempts, and business outcomes.
- [ ] Tested post-commit disconnects, `504`s, encoded paths, multi-tenant caching, and failover.

## 19. Self-practice through integration scenarios

**Scenario 1.** The gateway has a 2-second upstream timeout. The backend commits the order in 1.8 seconds, then takes another 0.5 seconds to send its response. The client gets `504`. Should it automatically resend `POST` with a new key?

**Hint:** No. The order may already exist. Use the same idempotency key per contract or a reconciliation endpoint to determine the created order ID.

**Scenario 2.** A client calls `GET /v1/orders/ord_517`, yet backend logs show no request. The client still gets `200`. Is this definitely a logging bug?

**Hint:** Not necessarily. The response may have been served from a CDN/proxy cache. Check cache policies and edge logs; for permission-scoped order data, verify caching does not leak data.

**Scenario 3.** A system emits `Location: http://orders.internal:8080/orders/ord_517` behind a gateway exposing `https://api.example.com/v1/orders`. Where is the bug?

**Hint:** The backend or gateway is generating URLs from the upstream address instead of the public URI. Align how `Location` is constructed/rewritten and how trusted host/protocol headers are handled.

**Scenario 4.** A client sends a single `POST`, yet auditing shows the backend received it three times. Does that necessarily mean the client called three times?

**Hint:** No. The gateway or mesh may have retried. Check per-hop telemetry, request IDs, attempt counts, and idempotency keys; assign retry ownership clearly.

**Scenario 5.** SSE progress updates appear only once every 30 seconds on the UI, while backend logs show events emitted every second. What can you check?

**Hint:** Check proxy buffering, HTTP stream flushing, heartbeats, idle timeouts, and chunked delivery. Do not conclude the backend is slow solely from the client experience.

**Scenario 6.** Replica A handles job creation and returns `202` with ID `job_91`. Subsequent polling hits replica B and returns `404`. What needs to change?

**Hint:** Fix where job state is stored, replication/consistency, and routing. A published job must be reachable via its canonical URI regardless of which replica handles the request, unless the contract explicitly states otherwise.

**Scenario 7.** The gateway lets a request with a valid token reach `GET /organizations/org_b/orders/ord_901`, even though the caller only has access to `org_a`. Is this because the load balancer picked the wrong replica?

**Hint:** The core issue is per-tenant and per-object authorization. Knowing an ID or holding a valid token does not grant access to `org_b`. The backend and appropriate policy layer must verify actual authorization relationships.

## Key Takeaways

**Proxies, gateways, and load balancers participate directly in the behavior clients observe.** They can alter paths, headers, connections, responses, delivery timing, caching, backend call counts, and error codes. When a request fails, separate **what the client received**, **what intermediary layers did**, and **what the backend executed in business logic**. A resilient API contract must have stable public URIs, per-resource authorization, bounded deadlines and retries, post-timeout reconciliation, clear caching/streaming policies, and end-to-end traceability.
