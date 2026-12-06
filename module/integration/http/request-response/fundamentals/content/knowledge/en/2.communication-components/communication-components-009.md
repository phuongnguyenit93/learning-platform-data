# Diagramming the Request Path and Response Return Path in HTTP

When learning HTTP, people often remember one short sentence: **the client sends a request, and the server returns a response**. That holds true for the basic model, yet is not enough to explain systems with CDNs, proxies, API gateways, load balancers, multiple backends, or caches. A request may **stop at the CDN** without ever reaching the application; a redirect can cause the client to **issue a new request**; a gateway can return `504 Gateway Timeout` even though the origin never sent `504`.

The clearest way to understand this is to **diagram both directions**: which components the request passes through, what each component does, and which components the response travels back through. This lesson in the **Communication Components** chapter teaches how to draw and read request–response diagrams systematically, grounded in URLs, methods, statuses, headers, bodies, caching, redirects, content negotiation, HTTP versions, connections, and transport failures.

After this lesson, you will be able to:

1. Draw **the forward path of a logical request** from client to responder and **the return path of the response**.
2. Distinguish **origin**, proxy/CDN/gateway/LB, HTTP runtime, business service, and database.
3. Annotate arrows with necessary HTTP details without confusing them with **DNS/TCP/TLS**.
4. Draw flow-altering branches such as **cache HIT/MISS**, `304`, `3xx` redirects, `401` from a gateway, `502`/`504`, and failures with no HTTP response yet.
5. Use logs, trace IDs, headers, and hands-on tools to verify **which arrows actually occurred**, instead of drawing architectures from guesswork.

## 1. Start with Two Pictures: Logical and Deployment

A useful HTTP diagram must make clear **what it is depicting**.

### 1.1. Simple Logical Diagram

```mermaid
sequenceDiagram
    participant C as Client
    participant O as Origin server
    C->>O: HTTP request
    O-->>C: HTTP response
```

A logical diagram expresses the **request–response relationship**. It is a good starting point for explaining `GET`, `POST`, `200`, `404`, and body semantics. However, it omits network components and intermediary layers.

### 1.2. Deployment Diagram with Intermediaries

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN / Reverse proxy
    participant G as API gateway
    participant O as Origin application
    C->>E: Public request
    E->>G: Upstream request
    G->>O: Request to origin
    O-->>G: Response from origin
    G-->>E: Upstream response
    E-->>C: Response received by client
```

This diagram shows **the same logical request** forwarded across multiple communication hops. Each hop can have its own connection, headers, and HTTP version. Normal responses travel back through the intermediaries that participated in the request chain, yet **do not conclude every hop definitely exists**: they still depend on configuration and early-exit branches.

> **Diagramming rule:** Explicitly label whether a diagram shows an **intended architecture**, an **illustrative flow**, or an **actual path verified from logs/traces**. Do not treat these three diagram types as equivalent evidence.

## 2. Simple Notation for Reading Diagrams

For an HTTP sequence, use a **sequence diagram** to show chronological order; for routing and multiple branches, use a **flowchart** to show decisions.

| Notation | How to read it | Example |
| --- | --- | --- |
| A column/lane | A component participating in the exchange | Client, CDN, gateway, origin |
| Arrow `A ->> B` | A sends a message or calls B | Client → Gateway |
| Arrow `B -->> A` | B returns a response or outcome | Origin → Gateway |
| Label on arrow | Request/response type or notable details | `GET /v1/products/42`, `200 OK` |
| `alt / else` | **Mutually exclusive** possibilities in the example | Cache HIT or MISS |
| `opt` | An optional step | Emit trace if enabled |
| Note | Conditions, responsibilities, hop protocol | "HTTP/2 + TLS", "Origin receives no request" |
| Decision node in flowchart | Condition causing path branching | "Cache still fresh?" |

**Do not use arrow length as a measure of time.** If latency needs to be shown, write actual measurements taken from tools/tracing along with definitions and measurement points; never infer timing from spacing in the diagram.

### 2.1. Lane Naming Conventions

Name lanes by **their role in the request under consideration**, not just by technology:

- `Browser / Mobile / Service client`: the party issuing the request.
- `DNS resolver`: name lookup component, **not an HTTP intermediary**.
- `CDN / Reverse proxy`: may serve from cache or forward.
- `API gateway`: may route, authenticate, rate-limit, and emit early responses.
- `Load balancer`: selects instances; L4 may not process HTTP messages.
- `Origin HTTP server`: authoritative for producing responses for the target resource.
- `Business service`: executes rules, possibly running **inside the same origin process**.
- `Database / Redis`: data dependencies, **not automatically an HTTP hop**.

One program can serve multiple roles. For instance, Nginx can act as both a reverse proxy and load balancer; there is no need to draw two boxes if only one component exists in practice. Conversely, if a CDN and an independent gateway each have their own logs/timeouts, draw two lanes.

## 3. A Six-Step Method for Diagramming Forward and Return Paths

For any API call, proceed sequentially:

**Step 1 — Write down the URL and a concrete request.** For example:

```http
GET /v1/products/42?locale=vi HTTP/1.1
Host: api.example.test
Accept: application/json

```

The full URL is `https://api.example.test/v1/products/42?locale=vi`. In this HTTP/1.1 example, the request target is path/query and `Host` carries the authority; HTTP/2/3 use different wire representations.

**Step 2 — Identify the client and public entry point.** Where does the client connect? DNS might point to a CDN, gateway, or directly to the origin. Never label a DNS-resolved IP as the "origin IP" without verification.

**Step 3 — List the components actually involved.** Example: browser → CDN → gateway → Product Service. If Product Service queries a database, add a DB lane, yet label it as an **internal query**—do not call it an HTTP request if it speaks a database protocol.

**Step 4 — Draw the request's forward path first.** Each arrow indicates who creates/forwards the request to whom, whether method/path are kept or rewritten, and which protocol the hop uses if relevant.

**Step 5 — Draw decisions and the response's return path.** Ask which component **creates the status/body**; draw the response returning from there. If the gateway returns `401` or the CDN serves from cache, **do not draw extra arrows to the origin** in that branch.

**Step 6 — Annotate evidence and unknowns.** Use request IDs, cache HIT/MISS, upstream status, hop durations, and logs to verify. If upstream logs are unavailable, mark "unverified" instead of assuming a service definitely ran.

Quick checklist:

| Question | What goes wrong if missed? |
| --- | --- |
| **Which request** and URL did the client send? | Confusing resources/methods |
| Which entry point does DNS point to? | Mistaking CDN/gateway for the origin |
| **Who can stop the request early?** | Drawing spurious arrows to the backend |
| **Who generated the response?** | Attributing the status to the origin wrongly |
| Is there a **new request from redirect** or **internal forwarding**? | Merging two requests into one |
| Does each hop have its own connection/TLS/version? | Assuming browser and origin always share the same HTTP version |
| Does the request carry a body or sensitive data? | Omitting side effects or exposing tokens |
| Is there log/trace evidence or only assumptions? | Diagram is unreliable for debugging |

## 4. Foundational Example: GET Going Directly to the Origin

A client requests product data over HTTP/1.1; assume no HTTP intermediaries:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as Origin HTTP server

    C->>O: GET /v1/products/42
    Note over O: Route + check data
    O-->>C: 200 OK + Content-Type: application/json + body
```

Illustrative request:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

Illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: public, max-age=60

{"id":42,"name":"Bình giữ nhiệt","priceVnd":250000}
```

How to read it:

1. **The request line** carries method `GET`, path, and HTTP version (in the illustrative HTTP/1.1 format).
2. `Host` associates the request with the target authority; `Accept` indicates the client wants JSON.
3. The origin handles the resource or invokes an internal business layer.
4. `200 OK` along with `Content-Type` and body form the **response**, traveling back to the client across the connection hop.
5. `Cache-Control` may permit caches to retain the representation; it does not turn `GET` into a write operation.

Never draw a separate "JSON response" arrow followed by a "200 response" arrow; **status, headers, and body belong to the same HTTP response**, even though bytes may arrive across multiple chunks/frames and instants.

### 4.1. Not Every GET Hits the Database

If the origin has an application cache (such as Redis), you can draw:

```mermaid
sequenceDiagram
    participant C as Client
    participant O as Origin HTTP handler
    participant R as Redis application cache
    participant D as Database
    C->>O: GET /v1/products/42
    O->>R: Lookup product:42
    alt App cache HIT
        R-->>O: Stored object
    else App cache MISS
        R-->>O: No value
        O->>D: Read product
        D-->>O: Product object
        O->>R: Store object with TTL
    end
    O-->>C: 200 OK + JSON
```

Be explicit about **where the cache lives**. An application cache in Redis is not the same as a browser/CDN HTTP cache; the origin still received the request even when data came from Redis.

## 5. Adding DNS, Connections, and TLS to Diagrams Properly

Before sending an HTTP request over HTTPS, the client needs the target address and must establish a secure channel per protocol type.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant D as DNS resolver
    participant E as Edge / HTTPS endpoint
    participant O as Origin

    C->>D: Look up api.example.test if needed
    D-->>C: Entry point address
    Note over C,E: Establish transport and TLS if no suitable connection exists
    C->>E: HTTPS request
    E->>O: Upstream HTTP request
    O-->>E: HTTP response
    E-->>C: HTTPS response
```

Boundaries to note:

- **A DNS lookup is not an HTTP request** to the API; DNS can be skipped on a call when cached/existing info or connections are already present.
- **TCP handshakes/TLS handshakes** are not `GET`/`POST`; they are transport/security setup steps prior to sending requests on that hop.
- For HTTP/1.1 or HTTP/2 over HTTPS, this is usually **TCP + TLS**. For HTTP/3, requests travel over **QUIC over UDP**, integrating TLS 1.3 security.
- If the edge terminates TLS and calls the origin over a new TLS session, there are **two separate TLS sessions**. If the internal hop runs unencrypted HTTP, assess that hop's security independently.
- An HTTP/1.1 connection can be reused for many requests; HTTP/2/3 can multiplex multiple requests/streams. Therefore, **never draw a TCP/TLS handshake before every single request by default**.

**Only include DNS and handshakes in a diagram when they serve the question.** For business routing problems, a note "connection already established" suffices. For DNS/TLS failures, draw or annotate them explicitly so transport errors are not confused with HTTP statuses.

## 6. Multi-Intermediary Systems: Routing, Load Balancing, Origin, and Database

Suppose an e-commerce system has:

- Public hostname `api.example.test` served via a CDN.
- An API gateway enforcing policies and routing.
- A load balancer / replica selector routing requests to one of the Order Service instances.
- Order Service querying a database to retrieve data.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant E as CDN / Reverse proxy
    participant G as API gateway
    participant L as Load balancer / replica selector
    participant O as Order Service (origin)
    participant D as Database

    C->>E: GET /v1/orders/123
    E->>G: Forward GET
    Note over G: Auth + route /v1/orders
    G->>L: Forward request to Order Service
    L->>O: Select available instance
    O->>D: Query order 123
    D-->>O: Order data
    O-->>L: 200 OK + JSON
    L-->>G: HTTP response
    G-->>E: HTTP response
    E-->>C: 200 OK + JSON
```

The diagram explains **one successful call**. To avoid mixing responsibilities, label each segment accurately:

| Segment | Meaning of arrow | Useful observations |
| --- | --- | --- |
| Client → CDN | External request | Public URL, method, request headers, hop duration |
| CDN → Gateway | Upstream request when CDN forwards | Cache MISS or bypass, route, upstream hostname |
| Gateway → LB | Policy-cleared request headed to service group | Auth result, rate limit, service name |
| LB → Order Service | Specific replica selection | Instance ID, health, connect/reuse |
| Order Service → Database | Data query | Likely SQL/DB protocol, **do not assume HTTP** |
| Order Service → LB | HTTP response from origin | Upstream status, body/metadata |
| LB → Gateway → CDN → Client | Return path of response | Headers may be added/edited, caching, compression, timeouts |

**Specifically:** the API gateway and load balancer can be the same process. In another architecture, an LB can sit before the gateway to distribute traffic across gateway instances. Diagrams must reflect **actual component placement** rather than imposing one fixed order on every system.

### 6.1. If the Backend Calls Another Service, Draw Nested Requests

Order Service might call Inventory Service to check stock:

```mermaid
sequenceDiagram
    participant C as Client
    participant O as Order Service (origin for /orders)
    participant I as Inventory Service (origin for /stock)
    C->>O: GET /v1/orders/123
    O->>I: GET /v1/stock/42
    I-->>O: 200 OK + stock
    O-->>C: 200 OK + order representation
```

There are **two logical HTTP requests**: client → Order Service, and Order Service (acting as an **HTTP client** in the new call) → Inventory Service. The response from Inventory **is not automatically the response sent to the initial client**; Order Service still processes/composes its own response.

Do not draw an arrow "client → inventory" if the client never actually calls Inventory Service.

## 7. Annotating Arrows: Informative Without Clutter

A request arrow should include **at least method and target path**; when relevant, add headers/body, hop labels, and permissions.

### 7.1. GET Request

```http
GET /v1/products/42?locale=vi HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi
X-Request-ID: req-001

```

Minimal diagram label: `GET /v1/products/42?locale=vi`.

Note beside gateway/origin lane: `Accept: application/json`, `Accept-Language: vi` when analyzing **content negotiation**; `X-Request-ID` when correlating logs.

### 7.2. POST Request with Body and Side Effects

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Idempotency-Key: demo-order-001

{"productId":42,"quantity":1}
```

Diagram label: `POST /v1/orders (JSON, Idempotency-Key)`. Record the **side effect** "commit order #123" on the origin/database lane if it actually occurred. Do not add `Idempotency-Key` to a diagram if the system does not support that mechanism; it is an API policy, not automatic duplicate prevention built into HTTP.

### 7.3. Response Including Status, Headers, and Body

```http
HTTP/1.1 201 Created
Location: /v1/orders/123
Content-Type: application/json

{"id":123,"status":"created"}
```

Diagram label: `201 Created + Location: /v1/orders/123`, adding "JSON body" if helpful. `Content-Type` identifies the response body type, while `Location` on `201` typically points to the primary newly created resource.

### 7.4. Label Reference by Diagramming Goal

| Goal | Request label to write | Response label to write |
| --- | --- | --- |
| Routing | Method + path/query + host when needed | Status + target upstream |
| Authentication | Credentials **present/absent**, never write secrets | `401`/`403` and where generated |
| JSON analysis | `Content-Type` + key body schema/fields | `Content-Type`, status, body shape |
| Caching | Request `Cache-Control`, `If-None-Match` if present | `Cache-Control`, `ETag`, `Vary`, `Age`, `200`/`304` |
| Redirects | Method + initial URL | `3xx` + `Location`, follow-up request |
| Error diagnosis | Request ID, route, hop, deadline | Status **and who created it**, transport failure, timeout |
| Connection diagnosis | HTTP version, TLS endpoint, port | HTTP response present/absent; connection reset/close |

**Never put bearer tokens, session cookie IDs, passwords, or raw PII** in public diagrams. Placeholders like `<redacted>` or "auth header present" suffice for technical clarity.

## 8. Branch One: Cache HIT, MISS, and Revalidation

If a diagram only draws the path to the origin, it will be wrong whenever an **HTTP cache answers early**.

### 8.1. Browser Cache HIT: No Network Request

```mermaid
sequenceDiagram
    participant C as Browser + private HTTP cache
    participant E as CDN / Edge
    participant O as Origin
    Note over C: Fresh representation exists in HTTP cache
    Note over C: App receives data back from browser cache
    Note over E,O: No new network request in this branch
```

The browser still performs an application-level fetch for the resource, yet can satisfy it from its local HTTP cache per policy instead of sending a network request. When diagramming, **do not invent an arrow to the CDN just to make the diagram look balanced**.

### 8.2. CDN Cache HIT and MISS

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN shared cache
    participant O as Origin
    C->>E: GET /v1/products/42
    alt Cache HIT still fresh
        E-->>C: 200 OK + body from cache
        Note over O: Does not receive this GET
    else Cache MISS
        E->>O: GET /v1/products/42
        O-->>E: 200 OK + ETag + Cache-Control + body
        E-->>C: 200 OK + body
    end
```

In the HIT branch, the response arrow **starts at the CDN**, not the origin. The data may originally come from an earlier origin response, yet the origin **did not process the current request**.

### 8.3. Revalidation: Origin Returns 304, Client Can Receive 200

First pass, origin permits caching:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "product-42-v7"

{"id":42,"name":"Bình giữ nhiệt"}
```

When the stored entry is stale and needs checking, the cache can send:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "product-42-v7"

```

If the representation is unchanged, the origin can return:

```http
HTTP/1.1 304 Not Modified
ETag: "product-42-v7"
Cache-Control: public, max-age=60

```

`304` **has no body**. Diagram it as two statuses on two hops:

```mermaid
sequenceDiagram
    participant C as Client
    participant E as Intermediate cache
    participant O as Origin
    C->>E: GET /v1/products/42
    Note over E: Stored copy stale, has ETag
    E->>O: GET + If-None-Match: "product-42-v7"
    O-->>E: 304 Not Modified (no body)
    Note over E: Reuse prior body + updated metadata
    E-->>C: 200 OK + body from cache
```

With a direct conditional GET from the client, the client itself can receive `304`. Do not claim every cache always turns `304` into `200`; the diagram above assumes **the client sent an unconditional request**, while the cache itself revalidated a stored entry.

### 8.4. Essential Cache Annotations When Diagramming

- **Cache key:** URI, method, and relevant variants; `Vary` can distinguish by `Accept-Language`, `Accept-Encoding`, etc.
- **Freshness:** `Cache-Control: max-age`/`s-maxage` and `Age` help assess reuse; `no-cache` means revalidate, not forbid storing.
- **Private data:** `private` prevents shared caches from storing; `no-store` tells caches not to store per HTTP policy. Never use `public` on user/tenant-specific responses if that risks leaking data.
- **Application cache:** Redis inside the origin is a separate layer; a CDN MISS can still be a Redis HIT.

If cache HIT/MISS is unknown, draw **two hypothetical branches** instead of asserting the request reached the database.

## 9. Branch Two: A Redirect Is a New Request

A common mistake is drawing `301` or `308` as an arrow "gateway forwards request to the new URL." An **HTTP redirect** is a response sent back to the client, after which the client **may issue a follow-up request**.

Suppose the old endpoint `/v1/products/42` moved to `/v2/products/42`:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant E as Edge / Gateway
    participant O as Product origin

    C->>E: GET /v1/products/42
    E-->>C: 308 Permanent Redirect + Location: /v2/products/42
    Note over C: Client evaluates and follows redirect
    C->>E: GET /v2/products/42 (new request)
    E->>O: GET /v2/products/42
    O-->>E: 200 OK + JSON
    E-->>C: 200 OK + JSON
```

The first response is **`308`**, and the second request's response is **`200`**. When debugging, there will be two request timestamps and potentially two request IDs; do not merge them into a single `200` response if you want to understand the journey.

### Redirect vs. Internal Forwarding

```text
Internal forwarding:
Client -> Gateway -> Origin
Client <- Gateway <- Origin
    Client does not need to call a new URL.

Redirect:
Client -> Gateway
Client <- Gateway : 3xx + Location
Client -> target in Location (new request, possibly via another gateway)
Client <- new target : next response
```

Details to note on diagrams:

- `307 Temporary Redirect` and `308 Permanent Redirect` require preserving method/body when the client auto-follows redirects.
- `303 See Other` typically makes the client fetch the other URI via `GET`, except for `HEAD`.
- `301` and `302` carry historical compatibility behavior, notably the possibility of turning `POST` into `GET` in some clients.
- `Location` may point to a different hostname; **cookies, Authorization, and TLS trust** must then be evaluated for the new request. Never assume secrets will or should be forwarded to the new host.
- Redirects can be generated by a CDN, reverse proxy, or origin. Only logs/tracing reveal which layer produced one in a specific request.

## 10. Branch Three: Gateway Rejects Before Reaching the Origin

A gateway can validate tokens, rate-limit, or check routes before forwarding:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant O as Order Service
    C->>G: GET /v1/orders/123
    alt Missing valid credentials
        G-->>C: 401 Unauthorized + WWW-Authenticate
        Note over O: Receives no request
    else Rate limit exceeded
        G-->>C: 429 Too Many Requests
        Note over O: Receives no request
    else Allowed and valid route
        G->>O: Forward GET /v1/orders/123
        O-->>G: 200 OK + JSON or app error
        G-->>C: Corresponding response
    end
```

In the first two branches, **there is no gateway → origin arrow**. In systems with security middleware inside the origin, requests can reach the server before being rejected; in that case, add the middleware layer to the diagram accurately.

Distinguishing statuses by meaning:

| Status | Where can it originate? | What to annotate when drawing |
| --- | --- | --- |
| `401 Unauthorized` | Gateway, security middleware, or origin | Party demanding credentials; appropriate `WWW-Authenticate` info |
| `403 Forbidden` | Gateway or origin authorization logic | Understood yet denied |
| `404 Not Found` | Gateway has no route or origin lacks resource | Which step decided "not found"? |
| `405 Method Not Allowed` | Router/gateway/framework | Which methods the resource/route permits; `Allow` |
| `429 Too Many Requests` | Gateway/rate limiter or origin | Who enforces quota, is `Retry-After` present? |
| `500 Internal Server Error` | HTTP component hit processing error | Not enough alone to blame one Java class |
| `503 Service Unavailable` | Gateway/LB or origin | Any healthy backends, maintenance/overload? |

Do not label "origin returned `401`" if logs show the gateway blocked it itself. Conversely, do not blame every `403` on the gateway merely because a gateway exists.

## 11. Branch Four: Path Failures and Gateway Timeouts

Three different kinds of scenarios must be drawn differently:

### 11.1. DNS/TCP/TLS Fails Before HTTP

```mermaid
sequenceDiagram
    participant C as Client
    participant D as DNS resolver
    participant E as HTTPS endpoint
    C->>D: Look up api.example.test
    D-->>C: DNS lookup failed
    Note over C: No HTTP response to read
    Note over E: Receives no HTTP request
```

DNS failures, certificate errors, or inability to connect can cause the client to receive an **exception/transport error with no HTTP status code**. Never draw `HTTP 500` or `HTTP 504` if no HTTP component actually sent a response.

If DNS succeeds yet the TLS handshake fails, change the arrow label to **TLS failure** and keep the same conclusion: there is no successful HTTP response to read.

### 11.2. Proxy Generates 502 or 504

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Origin
    C->>G: GET /v1/orders/123
    G->>O: Forward GET
    Note over G,O: Did not receive valid or timely upstream response
    alt Invalid upstream response / qualifying gateway error
        G-->>C: 502 Bad Gateway
    else Timed out waiting for upstream
        G-->>C: 504 Gateway Timeout
    end
```

The `502`/`504` arrow **starts at the gateway**. The origin may not have received the request, may have received it and processed slowly, or may have completed while the response never reached the gateway. Determining which requires per-hop logs and actual timestamps.

### 11.3. Response Lost After Origin Wrote Data

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Order Service
    participant D as Database
    C->>G: POST /v1/orders (Idempotency-Key if API supports)
    G->>O: Forward POST
    O->>D: COMMIT create order #123
    D-->>O: Succeeded
    Note over C,G: Client loses connection / times out
    O-->>G: 201 Created + Location: /v1/orders/123
    Note over C: Uncertain whether HTTP response arrived
```

This is the **broken return path** case. The diagram must clearly distinguish:

- **Business side effect occurred** in the database (if logs confirm).
- Origin may have generated `201`.
- Client may **not have received `201`**, so from the client's view there is no proof the order was created.
- Arbitrarily retrying `POST` can create duplicate records. An idempotency key/status reconciliation is needed per API contract.

In the diagram, omit the `G -->> C: 201` arrow since we are illustrating the scenario where **the response never reached the client**.

### 11.4. Mid-Stream Failure While Streaming

For file downloads or long streams, the origin may already have sent `200` status and part of the body before failing. Once headers are sent, the server component generally **cannot retroactively change status to `500`** for bytes already delivered to the client. When diagramming, annotate:

```text
Origin -> Client: 200 OK + start streaming
Origin -X-> Client: mid-body error / connection closed
Client: received partial body, may observe truncated transfer
```

An HTTP response can begin and then be delivered **incompletely**. Do not collapse this into "origin returned `500`" when the status on the wire was actually `200`.

## 12. Content Negotiation: Which Response Is Picked, Which Variant Is Cached?

When a client sends `Accept` and `Accept-Language`, an origin can choose among multiple representations for the same URI. This is why diagrams must note **headers governing representation**, not just the path.

Example:

```http
GET /v1/reports/7 HTTP/1.1
Host: api.example.test
Accept: application/pdf
Accept-Language: vi

```

The server might return:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Language: vi
Cache-Control: private, max-age=60
Vary: Accept, Accept-Language

<binary PDF body>
```

Here `<binary PDF body>` is an **illustrative placeholder**, not real PDF bytes. Diagram:

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN / Cache
    participant O as Report Origin
    C->>E: GET /v1/reports/7, Accept: application/pdf
    E->>O: Forward GET (if no valid cached copy)
    Note over O: Pick Vietnamese PDF per Accept / Accept-Language
    O-->>E: 200 + application/pdf + Vary
    E-->>C: Appropriate response per cache policy
```

For private report data, `private` prevents shared caches from storing; the browser's private cache may store within policy limits. If the data is sensitive and must not be stored in HTTP caches, consider `no-store`.

Decisions to annotate:

- `Accept`: representation type desired by client; if none matches, `406 Not Acceptable` may occur.
- `Content-Type`: actual media type of the transmitted body; if a request body has an unsupported media type, `415 Unsupported Media Type` may occur.
- `Accept-Encoding` / `Content-Encoding`: negotiating/declaring representation encoding (e.g., compression), **distinct from TLS**.
- `Vary`: caches must pick the matching variant based on request headers affecting representation.
- If a CDN compresses or transforms a representation, metadata such as `Content-Encoding`, `Content-Length`, and validators must accurately reflect the resulting body.

Never draw "CDN returns PDF" from cache when you only know the CDN holds a JSON copy for that URI; cache keys/`Vary` may require a separate cached entry.

## 13. HTTP Versions and Connections: Draw Them on Hops, Not on Users

One logical request can use different protocols between each pair of components:

```mermaid
flowchart LR
    C["Browser"] -->|"HTTP/3 over QUIC"| E["CDN edge"]
    E -->|"HTTP/2 + TLS"| G["Gateway"]
    G -->|"HTTP/1.1 on internal network"| O["Origin"]
```

**Never infer from HTTP/3 in the browser that the origin application runs QUIC.** Nor infer from `Connection: keep-alive` on one hop that all other hops share the same socket.

### 13.1. Distinguishing Three Quantities

| Object | Example | What not to infer |
| --- | --- | --- |
| **Logical HTTP request** | One `GET /v1/products/42` from browser | Does not automatically equal TCP connection count |
| **Connections/streams per hop** | Browser ↔ CDN shares one QUIC connection with many streams | Does not automatically equal one user |
| **User session** | Cookie/session or bearer token across many requests | Is not automatically tied to one socket |

In HTTP/1.1, one connection can carry sequential requests. HTTP/2 and HTTP/3 can multiplex many requests/streams. If a proxy reuses an origin connection across multiple users' requests, the origin **must not use peer address/connection ID as user identity**.

### 13.2. Placement of TLS Termination

If a CDN receives HTTPS and then sends plain HTTP to the origin:

```text
Browser == HTTPS/TLS ==> CDN
CDN     == internal HTTP ==> Origin
```

The diagram highlights that the first hop has TLS protection, while the second hop must be reviewed separately for security. If the CDN connects over HTTPS to the origin, annotate a second TLS session. If an L4 load balancer uses TLS passthrough, it cannot read HTTP paths/headers/bodies for API-level routing.

## 14. Diagram Templates for Design or Incident Investigation

### 14.1. High-Level Architecture Template

Use when explaining **possible** paths:

```mermaid
flowchart LR
    C["Client"] --> E["CDN / Reverse proxy"]
    E --> G["Gateway"]
    G --> L["Load balancer / service discovery"]
    L --> O["Origin application"]
    O --> D[("Database / downstream")]
```

Limitation: does not show status codes or the return path. **Never rely on this diagram alone** to conclude which component produced `504` or where a request was blocked.

### 14.2. Sequence Template for a Successful Request

Use when showing **ordering and the return path**:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant E as Edge
    participant O as Origin
    C->>E: GET /resource
    E->>O: Forward GET /resource
    O-->>E: 200 OK + representation
    E-->>C: 200 OK + representation
```

Each response arrow returns to the exact lane from the immediately preceding hop. If an intermediary transforms the response, note where and which metadata changed.

### 14.3. Decision Flow Template for Branches

Use when distinguishing **whether a request reached the origin**:

```mermaid
flowchart TD
    A["Client requests GET"] --> B{"Browser HTTP cache fresh?"}
    B -->|"Yes"| BC["Browser returns stored copy"]
    B -->|"No"| E["Request goes to CDN"]
    E --> F{"CDN cache fresh?"}
    F -->|"Yes"| EC["CDN returns 200 from cache"]
    F -->|"No"| G{"Gateway policy allows?"}
    G -->|"No"| ERR["Gateway generates 4xx"]
    G -->|"Yes"| O["Origin processes"]
    O --> RES["Origin generates HTTP response"]
    RES --> BACK["Response returns via gateway/CDN"]
    BACK --> CLIENT["Client receives response"]
    BC --> DONE["Complete at client"]
    EC --> DONE
    ERR --> DONE
    CLIENT --> DONE
```

This is a simplified model omitting revalidation/redirects. When adding them, never wire `304` and `3xx` inaccurately: `304` uses a conditionally validated stored copy, whereas `3xx` can trigger a brand-new request from the client.

### 14.4. Evidence Source Annotation Template

When a diagram supports production incident investigation, annotate:

| Arrow / Event | Required evidence |
| --- | --- |
| Client sent request | Client log/DevTools/curl trace, timestamp, request ID |
| Gateway received request | Gateway access log, route, upstream |
| Cache HIT/MISS | Cache metrics/logs or verified provider headers |
| Origin handler ran | Application request/span logs |
| Database committed | Appropriate transaction log/audit record |
| Origin generated response | Application/runtime logs, upstream status |
| Client received full body | Client completion event, response status/length/checksum if applicable |
| Timeout at which hop | Timeout config + timestamps + upstream timing |

Clearly marking "**observed**" vs. "**assumed**" shows readers which arrows are proven. Headers like `Via` or `Server` are not complete proof of every hop; HTTP intermediaries can hide or alter metadata per policy.

## 15. Hands-On: Building a Diagram from an HTTP Trace

### 15.1. Collecting Client-Visible Evidence

Assume a live test API is running; `*.example.test` hostnames in this lesson are examples only and must be replaced with valid hosts:

```bash
# Display status, response headers, and body
curl --include \
  -H 'Accept: application/json' \
  https://api.example.test/v1/products/42

# Observe request, connection, and steps visible to the client
curl --verbose \
  https://api.example.test/v1/products/42

# Follow redirect chain when explicitly wanting to issue follow-up requests
curl --include --location \
  https://api.example.test/old-path

# Perform conditional GET with illustrative ETag
curl --include \
  -H 'If-None-Match: "product-42-v7"' \
  https://api.example.test/v1/products/42
```

`curl --verbose` can print credentials, cookies, or sensitive info; only save/share redacted output. Curl mainly sees the **client ↔ entry-point hop**, and does not automatically expose gateway → origin connections.

### 15.2. Drawing Based on Per-Hop Data

Suppose logs for one request show:

| Location | Recorded event | Conclusion to draw |
| --- | --- | --- |
| Client | `GET /v1/products/42` → `200` | Client received HTTP response |
| CDN | `MISS`, upstream gateway called | Draw CDN → gateway arrow |
| Gateway | Routed to Product Service, upstream status `200` | Draw gateway → Product Service arrow |
| Product Service | Handler processed, Redis HIT | Origin received request, did not query DB this time |
| Redis | Held `product:42` object | Draw app → Redis arrow, **do not draw** app → DB this time |

From that, draw:

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN (MISS)
    participant G as Gateway
    participant O as Product Service
    participant R as Redis

    C->>E: GET /v1/products/42
    E->>G: Forward GET
    G->>O: Forward GET
    O->>R: Lookup product:42
    R-->>O: HIT + object
    O-->>G: 200 OK + JSON
    G-->>E: 200 OK + JSON
    E-->>C: 200 OK + JSON
```

If Product Service has no logs and CDN recorded a HIT, **omit all arrows after CDN** for that request. Never bend reality to fit a "standard" architecture diagram.

### 15.3. Timing Analysis

If adding timings, you can record:

- **Client-observed** duration from invocation until full response receipt.
- **Gateway upstream-wait** duration from gateway logs.
- **Origin handler** execution time from application spans.
- **Database query** duration if any.

These intervals can overlap or follow different definitions; **never add them directly into a total latency** without matching measurement rules and reference clocks. Never write unmeasured millisecond numbers onto production diagrams.

## 16. Comprehensive Example: Placing an Order Across Multiple Hops

A user views a product and creates an order. There are **two independent HTTP requests**, each with its own forward and return path:

```mermaid
sequenceDiagram
    autonumber
    participant C as Browser
    participant E as CDN / Edge
    participant G as API gateway
    participant P as Product Service
    participant O as Order Service
    participant D as Database

    C->>E: GET /v1/products/42
    alt CDN has fresh copy
        E-->>C: 200 OK + product from cache
    else CDN MISS
        E->>G: Forward GET
        G->>P: Route to Product Service
        P->>D: Read product
        D-->>P: Product data
        P-->>G: 200 OK + JSON
        G-->>E: 200 OK + JSON
        E-->>C: 200 OK + JSON
    end

    C->>E: POST /v1/orders + JSON
    E->>G: Forward POST per policy
    G->>O: Route to Order Service
    O->>D: Check rules and write order
    D-->>O: COMMIT order #123
    O-->>G: 201 Created + Location
    G-->>E: 201 Created + Location
    E-->>C: 201 Created + Location
```

Accurate way to read it:

1. `GET /v1/products/42` can **stop at the CDN** if a fresh entry exists. In the illustrated MISS case, it continues to Product Service and the database.
2. `POST /v1/orders` is a **different** request, with a body and side effects. The diagram does not serve cached copies to replay POST.
3. The gateway can enforce auth/rate limits on both; in the success flow, it passes them through per configuration.
4. `201 Created` is generated by Order Service, with `Location` pointing to the created order resource. Intermediaries pass the response back to the client.
5. If the return response arrow breaks after commit, the client must use a result check/idempotency mechanism rather than assuming POST failed.
6. One client–CDN connection may carry both requests or not, depending on HTTP version and connection policy. The sequence diagram above **makes no commitment** on socket counts.

## 17. Common Diagramming Mistakes

- **Drawing only client → server and forgetting the return path.** Every request should show who created the response and how it returned to the client, except for clearly marked transport failures.
- **Drawing the origin in every request.** Browser cache HITs or CDN cache HITs can complete before reaching the origin.
- **Drawing DNS as an HTTP proxy.** A DNS lookup is name resolution, not an HTTP request-forwarding hop.
- **Equating one request with one TCP connection.** Keep-alive, HTTP/2, and HTTP/3 permit reuse/multiplexing.
- **Assuming browser and origin share the same HTTP version.** Each proxy hop can use a different version and TLS session.
- **Equating redirects with forwarding.** Redirects return `3xx` and the client issues a new request; forwarding means the proxy calls upstream.
- **Drawing `304` with a JSON body.** `304 Not Modified` has no body; the cache uses its stored representation.
- **Drawing `504` as a response from the origin.** On gateway timeouts, the gateway usually generates `504`; the root cause may sit at any upstream hop.
- **Drawing `201` reaching the client despite a dropped connection.** The origin creating a response does not guarantee the client received it.
- **Assuming the DB returns status `404` itself.** Business code/HTTP adapters decide HTTP responses; DBs typically speak their own protocols.
- **Omitting where caches live.** Redis cache inside the origin differs from CDN/browser HTTP caches.
- **Relying on public headers to assert every hop.** Component logs/traces are required; headers can be modified or omitted.
- **Putting real tokens/cookies in diagrams.** Use abstract placeholders and protect credentials.
- **Drawing a "certain" path from incomplete info.** State assumptions or unverified branches explicitly.

## 18. Self-Check Exercises

**Scenario A.** A client sends `GET /v1/products/42`. The CDN reports a fresh cache HIT and returns `200 OK`. Describe which lanes and arrows **must appear**; did the origin receive this request?

**Scenario B.** The gateway receives `GET /v1/orders/123` and returns `401 Unauthorized` due to a missing token. Where should the response arrow originate on the diagram? Should a request arrow to Order Service be drawn?

**Scenario C.** A client calls `GET /old`, receives `308 Location: /new`, and follows the redirect; endpoint `/new` returns `200`. How many requests occurred, and what are the two response statuses in order?

**Scenario D.** A CDN revalidates with `If-None-Match`, and the origin returns bodyless `304`. The client sent an unconditional request yet receives `200` with a body. Explain the response arrows on each hop.

**Scenario E.** The browser uses HTTP/3 to the CDN, the CDN uses HTTP/2 to the gateway, and the gateway uses HTTP/1.1 to the origin. If you draw one request arrow from browser to origin labeled solely "HTTP/3," what is wrong with the diagram?

**Scenario F.** A client sends `POST /v1/orders`; the database commit succeeds, yet the connection to the client resets before receiving the response. Draw/describe the state of the request, commit, and response, and explain whether unconditional retrying is safe.

**Scenario G.** A response returns the wrong language when passing through a CDN. The origin emits Vietnamese for `Accept-Language: vi` and English for `en`. Which headers/cache rules should be annotated on the diagram to investigate?

**Scenario H.** The client fails to resolve DNS. Should an arrow "origin → client: `500`" be drawn? Why or why not?

**Scenario I.** Product Service gets a Redis HIT when serving a CDN MISS request. Which arrows should be drawn between CDN, origin, Redis, and database?

**Scenario J.** A request gets `504`. You only have the client status and no gateway/upstream logs. Can you assert whether the origin processed it or not? What must be written on the diagram?

### Reference Answers

1. **A:** Client → CDN with `GET` and CDN → Client with `200` from cache. Omit any request arrow to the origin; the origin receives no new request in the HIT branch.
2. **B:** The `401` arrow starts at the gateway and returns to the client. Do not draw Gateway → Order Service when the gateway blocked it first.
3. **C:** There are **two requests**: `GET /old` receives `308`, then `GET /new` receives `200`. `308` is the response to the first request, not forwarding.
4. **D:** CDN → origin is a conditional GET; origin → CDN is bodyless `304`. The CDN uses its stored body, so CDN → client can be `200` with the complete representation.
5. **E:** It omits proxies and per-hop protocol versions. At minimum, annotate HTTP/3, HTTP/2, and HTTP/1.1 on their respective hops.
6. **F:** Draw POST reaching the origin, COMMIT at the database, and the return response path breaking before the client. Do not retry POST arbitrarily; an idempotency key or status reconciliation per contract is needed.
7. **G:** Annotate `Accept-Language` on the request, `Content-Language` and `Vary: Accept-Language` on the response, and cache key/variants and HIT/MISS at the CDN.
8. **H:** No. DNS failure happens before HTTP; the client has no HTTP status `500` to read.
9. **I:** CDN → origin due to CDN MISS; origin → Redis and Redis → origin due to app cache HIT; origin → CDN → client for the response. **Do not draw** origin → database for that request if Redis satisfied it.
10. **J:** Cannot determine. `504` is a gateway-timeout HTTP response, leaving origin execution status unknown. Mark "upstream outcome unknown," add hypothetical branches, or wait for log/trace evidence.

---

**Remember:** An accurate HTTP diagram must show **where the request travels, who decides whether to continue or stop, who creates the response, and which hops the response travels back through**. Start with client, entry point, and origin; add gateway, load balancer, caches, and dependencies matching real architecture; attach method/path/headers/body to requests and status/headers/body to responses; use branches for caching, redirects, and failures. When no HTTP response exists due to network errors, or when a request committed yet the response was lost, **never draw an outcome the client never received**. Separating observed facts from assumptions is the highest value of request–response diagrams in design and operations.
