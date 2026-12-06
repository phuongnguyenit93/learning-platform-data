# Server Reads the Request, Routes It, and Invokes Business Processing

In the HTTP request–response lifecycle, after the client sends a message over an appropriate connection, **the receiving side must understand what the request is asking for and route it to the right handler**. The fact that a server can read bytes from TCP or QUIC does not mean the application has received a valid HTTP request, let alone that a controller or business logic has executed.

This lesson belongs to the **Request Lifecycle** chapter of module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. The goal is to trace the server-side journey: **receive data → parse HTTP message → identify host/method/path → pass through middleware → route → check preconditions → invoke business processing → generate HTTP response**. Connections to URLs, HTTP methods, status codes, headers, bodies, caching, redirects, content negotiation, and transport errors are explained where they actually take effect.

After this lesson, you can:

- Distinguish **reverse proxy**, HTTP server, router, middleware, controller/handler, and business service.
- Explain how a server reads and frames HTTP/1.1, HTTP/2, and HTTP/3, including streaming request bodies.
- Identify why the same path can enter different handlers depending on **method, host, prefix, API version, and routing policies**.
- Point out where authentication, authorization, validation, transactions, idempotency, and early responses happen.
- Read traces to determine whether a request stopped at the proxy, HTTP parser, middleware, router, or business layer.

## 1. What components actually make up “the server”?

In simple systems, a single process accepts a TCP connection, parses HTTP, and calls a handler. In real-world systems, a request can pass through many components:

```text
Client
   │  HTTPS: h1/h2 over TCP or h3 over QUIC/UDP
   ▼
CDN / WAF / Load balancer / Reverse proxy (may be absent)
   │  request accepted, filtered, cached, load-balanced; may terminate TLS
   ▼
Application HTTP server / gateway
   │  reads request, parses/deframes, creates request object/stream
   ▼
Middleware / filters / interceptors
   │  logging, tracing, authentication, rate limiting, policy...
   ▼
Router
   │  matches method + host + path + route constraints
   ▼
Controller / endpoint handler
   │  binds input, validates, invokes service
   ▼
Business service
   │  checks business rules, DB, cache, message broker...
   ▼
Response (status + headers + optional body)
   │
   └──────── returns to client through the corresponding hops
```

This is a **reference architecture**, not a rigid execution order in every framework. For example, an API gateway may route before backend middleware; a WAF may reject before forwarding; a cache may return a response without the service running.

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant P as Edge / reverse proxy
    participant H as HTTP server
    participant M as Middleware & router
    participant S as Business service
    participant D as Database
    C->>P: HTTPS request
    P->>H: Forward appropriate request
    H->>H: Parse message, create request object/stream
    H->>M: Dispatch
    M->>M: Authenticate, validate, match route
    M->>S: Invoke business logic
    S->>D: Query / transaction
    D-->>S: Result
    S-->>M: Business result
    M-->>H: Status, headers, body
    H-->>P: HTTP response
    P-->>C: HTTPS response
```

**Distinguishing easily confused terms:**

| Component | Primary function | Can it generate a response itself? |
| --- | --- | --- |
| **TLS endpoint** | Terminates TLS, verifies session/security configuration | Yes; when handshake/connection fails, there is usually no HTTP response from the app |
| **Reverse proxy / API gateway** | Accepts HTTP, routes upstream, load balances, caches, enforces policy | Yes: redirects, rate limits, gateway errors, or cache hits |
| **HTTP server runtime** | Reads bytes/frames, validates message framing, creates request/response abstractions | Yes: malformed request, headers too large, timeouts |
| **Middleware/filter** | Cross-cutting concerns such as tracing, auth, CORS, rate limits | Yes: `401`, `403`, `429`, preflight, etc. |
| **Router** | Selects handler by method/host/path and constraints | Yes: `404`, `405`, or routing-related responses |
| **Controller/handler** | Reads bound input, validates, invokes service, decides response | Yes |
| **Business service** | Executes business rules, accesses relevant data/services | Returns results/errors for the HTTP layer to map to a response |

Do not see a `503` response and conclude “controller code ran”. A `503` may be returned by a load balancer/gateway when no healthy backend is found. Conversely, seeing a “connected” log at a reverse proxy does not guarantee the request was forwarded to the application.

## 2. Receiving bytes, decoding, and building an HTTP request

### 2.1. Connection and HTTP message are two different scopes

With **HTTP/1.1** over TCP, the server reads a **byte stream**, not one request per TCP packet. For HTTPS, TLS is terminated at the appropriate component to supply cleartext HTTP data to the HTTP parser. The server must separate:

- Request-line such as `POST /v1/orders HTTP/1.1`.
- Header fields, such as `Host`, `Content-Type`, `Content-Length`.
- Blank line terminating headers.
- Request body according to **valid framing** (if present).

Example of a request sent directly to an origin:

```http
POST /v1/orders?source=web HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json
Content-Length: 27

{"sku":"A-17","quantity":2}
```

The block is formatted for readability; real HTTP/1.1 uses **CRLF** for line endings. This JSON body is 27 UTF-8 bytes. Once the parser knows the request has ended, the server can continue reading another request on the **same persistent connection**, if protocol and connection state allow.

In HTTP/1.1, body length can be determined by `Content-Length`, `Transfer-Encoding: chunked`, or applicable framing rules. **Never assume the end of one `recv()` call equals the end of the body.** `Content-Length` must match actual byte count, and message framing must reject conflicting fields; HTTP parsers/gateways must be strict so hops do not interpret boundaries differently (request smuggling risk).

### 2.2. HTTP/2 and HTTP/3 do not use a text request-line

HTTP/2 typically runs over TCP/TLS, using **binary frames**, **streams**, and HPACK header compression. HTTP/3 runs over QUIC/UDP with integrated TLS 1.3, using HTTP/3 frames and QPACK over QUIC streams.

An equivalent request viewed logically:

```text
:method: POST
:scheme: https
:authority: api.example.com
:path: /v1/orders?source=web
content-type: application/json
accept: application/json

DATA: {"sku":"A-17","quantity":2}
```

This is **not raw text data on the wire**. A server receiving HTTP/2/3 must decode `HEADERS`, `DATA`, and stream state per the protocol; an HTTP/1.1 parser cannot parse those frame bytes. HTTP/2 marks the end of the request portion with the `END_STREAM` flag; HTTP/3 uses the client-side end of the QUIC request stream (FIN).

**Multiplexing** means multiple requests can be in flight concurrently over one HTTP/2 or HTTP/3 connection. The framework must associate each set of headers/body/response with **its exact stream**, never mixing data from request A into request B. With HTTP/1.1, messages must likewise have clean boundaries so bytes of the next message are not misread.

### 2.3. The server must validate before invoking business logic

An HTTP request can only be dispatched once the runtime can interpret it according to protocol and policy. Typical checks include:

| Issue | Possible reaction | Reason |
| --- | --- | --- |
| Invalid request syntax/headers | `400 Bad Request` or protocol/stream error | Cannot trust message parsing |
| Header fields too large | `431 Request Header Fields Too Large` or rejection at server/gateway | Resource limits and parser protection |
| Request body exceeds limit | `413 Content Too Large` | Upload, memory, and policy limits |
| Request times out before fully read | Close connection/stream; sometimes `408 Request Timeout` | HTTP message not completed in time |
| HTTP/2 or HTTP/3 frame/stream rule violation | Stream/connection error per protocol | Not guaranteed to have an HTTP status |
| TLS handshake or certificate failure | Connection fails to establish properly | No valid HTTP request to route yet |

These statuses are **possible examples**, not guarantees that every server returns the same code; some errors are handled by closing the connection or resetting the stream. **Having no HTTP status does not mean the server had no error:** failures can happen before a valid response is formed.

### 2.4. Body streaming and backpressure

After parsing headers, the server can:

1. Read the body into a byte array/string (suitable for small payloads with strict limits).
2. Stream the body incrementally to a parser, file, or downstream service.
3. Reject early **without reading the full body** when policy, auth, or size is invalid.

With HTTP/1.1, receiving the body is governed by TCP flow/congestion control; HTTP/2 adds stream/connection flow control; HTTP/3 uses QUIC stream/connection flow control. **Backpressure** lets the receiver slow down the sender when it cannot keep up. Do not buffer an entire large file in RAM just to validate a few initial headers.

The server can send an early response such as `401` or `413` while the body is still arriving. In HTTP/1.1, `Expect: 100-continue` lets preconditions be checked before the client uploads a large body; `100 Continue` is only an **interim response**, not business completion.

## 3. From network address to the right HTTP virtual host

On a single IP address, multiple hostnames can share a reverse proxy or HTTP server. Therefore, distinguish three pieces of information:

- **Connection IP/port:** the network target to which TCP or QUIC connects.
- **TLS SNI:** the hostname the client expects during TLS setup, helping the TLS endpoint choose the certificate/configuration; SNI **does not itself authenticate** the request.
- **HTTP authority:** `Host` in HTTP/1.1 or `:authority` in HTTP/2/3, indicating which HTTP origin the request targets.

Example:

```text
Client URL:      https://shop.example.com/v1/orders
IP from DNS:     203.0.113.20
TLS SNI:         shop.example.com
HTTP authority:  shop.example.com
Method/path:     GET /v1/orders
```

The `203.0.113.0/24` range is reserved for documentation. In the example, `shop.example.com` is used for certificate verification and may select the virtual host; another hostname pointing to IP `203.0.113.20` can be routed to a different application.

### 3.1. When TLS terminates at a reverse proxy

A common architecture is:

```mermaid
flowchart LR
    C["Client"] -->|"HTTPS/TLS, SNI"| E["Edge / reverse proxy"]
    E -->|"Internal HTTP or HTTPS"| U["App server A"]
    E -->|"Internal HTTP or HTTPS"| V["App server B"]
    U --> DB[("Database")]
    V --> DB
```

The edge can validate TLS, load balance, enforce access control, cache, inject tracing headers, and forward requests upstream. Backend app servers may only see a **new connection from the proxy**. If the internal hop uses unencrypted HTTP, the client establishing HTTPS with the edge **does not mean** all subsequent hops use TLS. Internal network policy dictates appropriate protection.

Headers such as `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Proto`, or `X-Forwarded-Host` help the backend know the pre-proxy request details, **but must only be trusted when coming from proxies in a trusted configuration**. Headers sent by a client directly can be spoofed. With multiple proxies in a chain, the app must configure trusted hop counts or proxy IP sources before relying on forwarded info for HTTPS detection, client IP, redirect generation, or security decisions.

**An HTTP response can originate directly at the edge:** cache hits, `301` redirects to HTTPS, `403` from a WAF, or `503` when upstream is unavailable. These cases do not necessarily run the application's router or service.

## 4. The router selects a handler from host, method, and path

Once the request is parsed, the **router** looks up a matching handler according to configured rules. A route is not just a path string: in many frameworks it also depends on **HTTP method, hostname, path parameters, API version, or other constraints**.

Example route table for an order management service:

| Method | Route pattern | Handler | Purpose |
| --- | --- | --- | --- |
| `GET` | `/v1/orders` | `listOrders` | List orders |
| `GET` | `/v1/orders/{id}` | `getOrder` | Get order by ID |
| `POST` | `/v1/orders` | `createOrder` | Create order |
| `PATCH` | `/v1/orders/{id}` | `updateOrder` | Partially update order |
| `DELETE` | `/v1/orders/{id}` | `deleteOrder` | Request order deletion |
| `GET` | `/health` | `health` | Service health check |

Example request:

```http
GET /v1/orders/42?expand=items HTTP/1.1
Host: api.example.com
Accept: application/json

```

A typical router matches **`GET` and path `/v1/orders/42`**, extracting path parameter `id = 42`. The query part `expand=items` **is not part of the path pattern** and is normally read separately by the parser/controller. The server never routes on URL fragments because the client does not send fragments in the HTTP request.

### 4.1. Router decision sequence

```mermaid
flowchart TD
    A["Parsed HTTP request"] --> B["Select appropriate virtual host / app"]
    B --> C{"Matching path pattern?"}
    C -- "No" --> N["404 Not Found"]
    C -- "Yes" --> D{"Method allowed?"}
    D -- "No" --> M["405 Method Not Allowed + Allow"]
    D -- "Yes" --> E["Resolve path variables and route constraints"]
    E --> F{"Route and request valid?"}
    F -- "No" --> G["Appropriate error response by error type"]
    F -- "Yes" --> H["Next filters/middleware and handler"]
```

The ordering between middleware and routing **differs across frameworks**; some frameworks check auth before selecting a handler, while others route first and apply endpoint-specific auth. The diagram focuses solely on the matching role.

Points to distinguish:

- **`404 Not Found`:** usually no matching public resource/route exists. A system may also return 404 by policy to avoid disclosing unauthorized resources.
- **`405 Method Not Allowed`:** the resource has known methods, but does not support the called method; HTTP requires the server to send **`Allow`** listing currently supported methods for that resource.
- **`400 Bad Request`:** request syntax or input fails constraints; e.g., a numeric path variable receives an unparseable value, depending on the framework.
- **`406 Not Acceptable`:** the server cannot produce a response representation matching the requested `Accept`.
- **`415 Unsupported Media Type`:** the server does not support the request content's media type/content coding.
- **`401 Unauthorized` / `403 Forbidden`:** authentication/authorization; may be handled **before** the router returns 404/405.

Not every framework returns these statuses in the exact same situations and order. For example, a router might hide supported methods on a route blocked by auth, or handle `HEAD`/`OPTIONS` automatically per configuration.

### 4.2. Path matching and easy-to-miss pitfalls

Important routing considerations:

1. **Static vs. parameterized routes:** `/v1/orders/search` can collide with `/v1/orders/{id}`; clear precedence rules are needed so `search` is not parsed as an ID.
2. **Trailing slashes and case sensitivity:** `/orders`, `/orders/`, and `/Orders` may be treated as identical or distinct depending on framework configuration; do not guess.
3. **Path normalization and percent-encoding:** paths with `%2F`, dot segments, or encoded characters must be normalized consistently across proxy and backend. Normalization mismatches can misroute or bypass policies.
4. **Route versioning:** `/v1/orders` and `/v2/orders` can invoke different handlers/logic.
5. **Host-based routing:** `tenant-a.example.com` and `tenant-b.example.com` may resolve to the same IP yet map to different apps/tenants; the server must validate allowed authorities and tenant permissions rather than trusting an arbitrary host string to access data.
6. **Query string:** queries control filtering/sorting/pagination in the handler; the path itself does not change because of `?page=2`.

A matching route **does not guarantee the caller is authorized to act**. Authorization must verify access on **the specific resource**, e.g., user A cannot read `/v1/orders/42` if that order belongs to user B.

## 5. Middleware, validation, and policy checks

Middleware (or filters/interceptors) executes shared logic before/after handlers. Depending on the framework, they are structured as pipelines, nested calls, or hooks.

A reference pipeline:

```mermaid
flowchart TD
    I["HTTP request"] --> T["Request ID, tracing, logging"]
    T --> L["Rate limit / policy / CORS if needed"]
    L --> A["Authentication"]
    A --> Z["Authorization"]
    Z --> B["Body binding + input validation"]
    B --> R["Route handler / business service"]
    R --> O["Response middleware, metrics"]
    O --> E["HTTP response"]
    L -. "reject" .-> X["Early response"]
    A -. "reject" .-> X
    Z -. "reject" .-> X
    B -. "reject" .-> X
```

**Pipeline ordering is an architectural choice:** there is no single universal order for all servers. For instance, CORS preflight may be handled before authentication; rate limiting may need user identity; body validation should occur only after size limits to avoid wasting resources.

### 5.1. Authentication differs from authorization

**Authentication** answers “who is calling?”. The server may verify a session cookie, access token, mTLS identity, or an application-appropriate mechanism.

**Authorization** answers “what is this principal allowed to do to this specific resource?”. Holding a valid access token **does not mean** permission to read or modify all orders.

| Condition | Common response |
| --- | --- |
| Missing or invalid credentials for a protected resource | `401 Unauthorized`; when appropriate to protocol, include `WWW-Authenticate` challenge |
| Authenticated but lacks permission | `403 Forbidden` |
| Rate limit exceeded | `429 Too Many Requests`, optionally with `Retry-After` |
| CORS preflight | Browser sends `OPTIONS` with relevant headers; server/policy may return preflight response without invoking business handler |

**CORS is not a server-side authorization mechanism:** it restricts when browsers allow JavaScript to read cross-origin responses; other HTTP clients or scripts are not constrained by CORS in the same way. The server must still authenticate and authorize every sensitive operation.

### 5.2. Binding the request body, type checking, and semantics

Suppose the order-creation body is:

```json
{
  "sku": "A-17",
  "quantity": 2
}
```

There are at least three levels of checks:

| Level | Example | Typical error |
| --- | --- | --- |
| **Message/framing** | Did the full body arrive per Content-Length/stream FIN; does size exceed limits? | `400`/`413` or transport error |
| **Input parsing and schema** | Is JSON valid? Is `quantity` an integer? Is `sku` missing? | `400 Bad Request` or `422 Unprocessable Content` depending on contract |
| **Business rules** | Does the SKU exist; does quantity exceed inventory or customer quota? | `404`, `409`, `422`, or domain-specific response |

**Do not conflate “JSON parsed successfully” with “business valid”.** Syntactically valid JSON can still request a negative quantity or a discontinued product. Likewise, do not treat every parse exception as HTTP `500`; invalid request input normally warrants a `4xx` response.

Important limits before parsing:

- Enforce limits on body size, field count, JSON depth, and read/parse duration to mitigate resource abuse.
- Do not trust `userId` inside the body when identity/tenant must come from the authenticated context.
- Never build SQL queries by concatenating request input; use parameterized queries/repositories properly.
- Align path/host normalization between gateway and application so policies do not diverge.

### 5.3. How does cross-cutting context reach the handler?

After middleware, the handler typically receives a **request context** holding server-trusted metadata: request ID, trace/span context, user identity, verified tenant, deadline, and other attributes. Query/body/headers from the client remain **untrusted input** until validated and policy-checked.

Headers like `traceparent` or `X-Request-ID` assist correlation, but client-supplied values should be checked for format/limits. Never use them as proof of user authentication.

## 6. Controller/handler invokes business processing

Once the route matches and policies pass, the **controller** (or endpoint handler) has a thin responsibility: read validated parameters, invoke the **business service**, and translate results/errors into an HTTP response.

Example for `POST /v1/orders`:

1. Read JSON body; validate `sku` and `quantity`.
2. Obtain customer identity from the authenticated context rather than trusting a client-supplied `customerId`.
3. Call `OrderService.createOrder(customer, sku, quantity, requestKey)`.
4. The service validates SKU, inventory, quotas, pricing rules, and business permissions.
5. The service uses a transaction/repository to persist consistent state and optionally coordinate external actions.
6. The handler returns `201 Created` with `Location: /v1/orders/{id}` and JSON response once creation finishes.

### 6.1. Separating handler and service responsibilities

| Layer | Should handle | Should avoid |
| --- | --- | --- |
| Router | Match host/method/path and choose endpoint | Processing payments or complex queries |
| Handler/controller | HTTP input/output, boundary validation, mapping errors to statuses | Containing all inventory/payment rules |
| Business service | Invariants, business logic, transaction boundaries, data coordination | Depending directly on sockets/HTTP frames |
| Repository/data access | Controlled data retrieval or persistence | Choosing HTTP status codes for the client |
| External integrations | Calling payment/inventory/message brokers per contract | Hiding timeouts/retries without idempotency |

A handler might **not** call a service: static files, health endpoints, cached responses, redirects, or preflight responses may be served at other layers.

### 6.2. Transactions, concurrency, and idempotency

Creating an order is a state-changing operation. If two requests simultaneously buy the last item in stock, simply checking stock with `SELECT` and subtracting in two unprotected statements can oversell. The service must use **transactions and appropriate concurrency controls** (locking, optimistic versioning, conditional updates, or equivalent designs).

If a client sends POST, times out, and retries, the backend **may already have created the order on the first try**. For APIs supporting an **idempotency key**, the service typically stores and checks the key in an appropriate scope, bound to the request content and result to prevent duplicate execution. Key check/insert must be **atomic** against concurrent races; merely sending an `Idempotency-Key` header from the client does not guarantee single execution on the service.

When business logic must call an external system, a single database transaction **does not automatically make external actions atomic**. Outboxes, message queues, and idempotent processing rules help bridge DB commits and event publishing. For instance, if a request is accepted but the work is not yet finished, the API can return `202 Accepted` with a status-lookup mechanism instead of claiming `201 Created` before the order actually exists.

### 6.3. When downstream is slow or fails

A service may call a database, cache, payment gateway, or inventory service; each dependency has its own timeouts/limits. The client may time out before the server finishes, yet the server will not necessarily stop immediately. Cancellation or closing the socket **does not necessarily roll back transactions or external calls**.

Propagate reasonable deadlines/cancellations across layers where supported by the framework, avoid holding threads/connections indefinitely, and enforce idempotency before retrying state-changing calls. A dependency failure may map to `502 Bad Gateway`, `503 Service Unavailable`, `504 Gateway Timeout`, or an application error depending on which layer acts as gateway and the API contract. Do not assume every database timeout always returns one fixed status.

## 7. Building the HTTP response from processing results

After the controller/service finishes or rejects the request, the server builds an HTTP response with **status code, headers, and body if permitted/needed**. Not every successful operation returns `200 OK`.

| Situation | Typical status | Notes |
| --- | --- | --- |
| Resource read succeeds | `200 OK` | Usually includes representation |
| Resource creation finishes | `201 Created` | May include `Location` pointing to the resource URI |
| Accepted for background processing | `202 Accepted` | Work may be incomplete; needs a way to check outcome |
| Succeeds with no content returned | `204 No Content` | Send no message body |
| Conditional request revalidated | `304 Not Modified` | No response body; uses metadata/cache |
| Invalid request data | `400 Bad Request` or `422 Unprocessable Content` | Depends on validation type and API contract |
| Insufficient auth/permissions | `401` or `403` | Distinguish unauthenticated vs. forbidden |
| Path has no handler/resource | `404 Not Found` | May come from router or service |
| Method not supported | `405 Method Not Allowed` | Send `Allow` listing supported methods |
| Business state conflict | `409 Conflict` | E.g., order already canceled |
| ETag/update precondition no longer true | `412 Precondition Failed` | Often with `If-Match` |
| Request limit exceeded | `429 Too Many Requests` | May include `Retry-After` |
| Unexpected internal error | `500 Internal Server Error` | Do not return stack traces or secrets |
| Invalid / timed-out gateway upstream | `502` / `504` | Usually from reverse proxy/gateway |
| Service temporarily unavailable | `503 Service Unavailable` | May include `Retry-After` |

**HTTP status expresses communication outcome.** Returning `200` for every error and stuffing custom error codes inside the body prevents clients, proxies, caches, and monitoring from applying standard HTTP behavior.

### 7.1. Content negotiation and body formatting

If the client sends:

```http
Accept: application/json
Accept-Language: vi
Accept-Encoding: gzip, br
```

The server can pick a JSON representation, Vietnamese content, and an appropriate content coding. After selecting the representation, it serializes the data to bytes, sets matching `Content-Type` and `Content-Encoding`, and frames the body per the HTTP version.

If the response varies by certain request headers and is cacheable, consider `Vary`. **Compressing headers with HPACK/QPACK** in HTTP/2/3 is separate from **compressing the representation with gzip/br**. `Accept` is content negotiation; ALPN `h2`/`h3` is HTTP version negotiation and does not replace `Accept`.

### 7.2. Caching, redirects, and bodyless responses

**Caching:** GET can be served from cache or revalidated with `If-None-Match`/`If-Modified-Since`. If the data is unchanged and the condition holds, the server can return `304 Not Modified` instead of sending the full representation. A `304` response is not empty JSON.

**Redirects:** The server or proxy can return `301`, `302`, `303`, `307`, or `308` with `Location`. The client decides whether to follow the redirect and may have to open a connection to a different origin. Redirects **differ from internal routing**: routing selects a handler for the incoming request, whereas a redirect tells the client to issue a new request to another URL.

**No message body:** `HEAD`, `1xx`, `204`, and `304` must follow rules against sending a message body. Metadata like `Content-Length` may still appear on HEAD/304 under specific rules, but does not mean sending that many body bytes.

Example order-creation response:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/42
Cache-Control: no-store

{"id":42,"status":"created"}
```

This example only illustrates status, headers, and body; HTTP/1.1 on the wire requires **valid message framing**, such as `Content-Length` or chunked encoding, or connection closure where allowed by rules.

### 7.3. Structured error responses

An API can use media type `application/problem+json` to help clients understand errors:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Conflict","status":409,
 "detail":"Order cannot be canceled in its current state"}
```

Never return stack traces, SQL queries, tokens, internal hostnames, or sensitive info to the client. In server logs, use a request ID/trace ID so errors can be traced without exposing private details.

## 8. Concurrency, backpressure, and server-side timeouts

One HTTP connection can carry many requests over time. HTTP/2 and HTTP/3 also allow **multiple concurrent streams**, though **each stream does not necessarily map to one OS thread**.

| Resource | What to control |
| --- | --- |
| Listener/socket | Connection limits, idle timeouts, backlog, graceful shutdown |
| Worker threads/event loop | Avoid running long blocking operations on event loops |
| Request buffers | Header/body size limits, streaming, backpressure |
| HTTP/2/3 streams | Concurrency, flow control, resets, and cancellation |
| Database pool | Connection limits, acquisition wait time |
| Downstream clients | Timeouts, retry budgets, circuit breakers where appropriate |
| Response writer | Streaming, slow clients, proper resource cleanup |

A slow request may be **waiting on a DB connection or thread**, not just the network. If a service holds a database transaction/lock while waiting on a slow payment gateway, other requests can suffer.

**Timeouts to distinguish:**

- Header/body read timeout when the client sends the request too slowly.
- Handler deadline when business logic does not finish in time.
- Downstream connect/read timeout when a dependency is slow or disconnects.
- Idle connection timeout when a socket stays inactive too long.

Some timeouts produce HTTP `408`, `503`, or `504` if a response can still be sent; others close/reset the stream **without returning an HTTP status**. There is no rule that “every timeout is a `504`”.

If a client disconnects, the server **does not necessarily stop immediately** while writing to a database or calling downstream. Cancellation depends on runtime, libraries, and how the service propagates stop signals. For state-changing POSTs, a request timeout does not mean the transaction rolled back.

## 9. Diagnosing which layer stopped the request

Suppose the system returns `503` while the app shows no request:

```text
Client            POST /v1/orders → HTTP 503
Edge / proxy      route=orders, upstream healthy=0, returned 503
HTTP app server   no matching request trace
OrderService      not invoked
```

This indicates **the proxy generated the HTTP response**, leaving no basis to blame a controller bug.

Hypothetical timeline for a successful request:

```text
request_id=req-7a1
edge.received         +0 ms
edge.forwarded        +4 ms
app.parsed             +8 ms
auth.completed       +11 ms
route.matched        +12 ms   POST /v1/orders
inventory.checked    +29 ms
database.committed   +44 ms
response.completed   +50 ms   201 Created
```

If the client loses connectivity after `database.committed`, the server may still have created the order even though the client received no response. Subsequent calls must check idempotency or business state before retrying.

| Sign | Where to investigate first | What not to guess |
| --- | --- | --- |
| TLS alert, no HTTP response | TLS endpoint | Controller ran |
| `400` from malformed headers | Parser/gateway | Business service received the data |
| `401` from policy | Auth middleware/edge | Handler ran |
| `404` | Router, auth policy, or business logic | Database definitely lacks the record |
| `405` + `Allow` | Method matching | URL host was wrong |
| `409` from order creation | Business rules/state | Error is in TCP |
| `429` | Rate limiter at edge/gateway/app | Database is slow |
| `502`/`504` returned by proxy | Upstream connectivity/timeout | Backend sent the exact same status |
| `201` but client fails to read full body | Response may already have started | Server transaction did not commit |

A useful trace logs: request ID, trace/span ID when distributed tracing is present, method, route template (e.g., `/v1/orders/{id}`), status, duration, HTTP version, upstream, and error type. Avoid logging raw `Authorization`, `Cookie`, or personal data in query/body. When accepting `traceparent`/`X-Request-ID` from clients, validate format/size before trusting or displaying them.

## 10. Case study: which layers handle an order-creation POST?

Suppose a client calls the order-creation API with the message:

```http
POST /v1/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json
Authorization: Bearer <redacted>
Idempotency-Key: order-req-123
Content-Length: 27

{"sku":"A-17","quantity":2}
```

Typical journey:

1. **Edge:** Accepts HTTPS, terminates TLS, parses HTTP request; may run WAF, rate limits, and upstream selection.
2. **HTTP runtime:** Receives and deframes the request, giving the handler access to read the body. If HTTP/2/3, binds each message to its stream.
3. **Middleware:** Generates request ID, validates token, checks API permissions, rate limits, and common constraints.
4. **Router:** Matches `POST` with `/v1/orders`, selecting `createOrder`. `GET` on the same path can route to a different handler.
5. **Binding/validation:** Parses JSON; validates `sku`, type, and value of `quantity`. Invalid JSON may return `400`; syntactically valid data violating constraints may return `422` per API.
6. **Service:** Checks data permissions, inventory, idempotency key, transaction, and creates the order.
7. **Handler:** Returns `201 Created`, `Location: /v1/orders/42`, and JSON of the newly created order.
8. **Response pipeline:** Serializes, sends with proper framing/protocol, and records metrics and traces.

```mermaid
sequenceDiagram
    participant C as Client
    participant E as Edge
    participant M as Middleware + router
    participant O as OrderService
    participant D as Database
    C->>E: POST /v1/orders, JSON
    E->>M: Forward request
    M->>M: Auth, validation, route
    M->>O: createOrder(sku, quantity, key)
    O->>D: Transaction with business checks
    D-->>O: Order #42 created
    O-->>M: OrderCreated(42)
    M-->>E: 201 Created, Location, JSON
    E-->>C: Response
```

If the client experiences a read timeout after sending POST, it **does not know for sure** where the request stopped. Request ID, traces, and idempotency/status lookup per the API contract are required before retrying.

## 11. Java example: route → controller → service

This example uses **Java 17+ with Spring Web**, illustrating how a framework routes requests and calls a service. It is educational code meant for a Spring Boot app with the Spring Web dependency; data is stored in memory, **without persistence, transactions, authentication, or production idempotency**.

```java
import java.net.URI;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.atomic.AtomicLong;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Service;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

record CreateOrder(String sku, Integer quantity) {}
record OrderView(long id, String sku, int quantity) {}

@RestController
@RequestMapping("/v1/orders")
class OrdersController {
    private final OrdersService orders;

    OrdersController(OrdersService orders) {
        this.orders = orders;
    }

    @GetMapping(path = "/{id}", produces = "application/json")
    ResponseEntity<OrderView> get(@PathVariable long id) {
        return orders.find(id)
                .map(ResponseEntity::ok)
                .orElseGet(() -> ResponseEntity.notFound().build());
    }

    @PostMapping(consumes = "application/json",
                 produces = "application/json")
    ResponseEntity<OrderView> create(@RequestBody CreateOrder body) {
        if (body.sku() == null
                || !body.sku().matches("[A-Z0-9-]{1,20}")
                || body.quantity() == null
                || body.quantity() < 1) {
            throw new ResponseStatusException(
                    HttpStatus.UNPROCESSABLE_ENTITY,
                    "Invalid SKU or quantity");
        }

        OrderView created = orders.create(body);
        return ResponseEntity
                .created(URI.create("/v1/orders/" + created.id()))
                .body(created);
    }
}

@Service
class OrdersService {
    private final AtomicLong nextId = new AtomicLong(41);
    private final ConcurrentMap<Long, OrderView> store =
            new ConcurrentHashMap<>();

    OrderView create(CreateOrder input) {
        long id = nextId.incrementAndGet();
        OrderView item = new OrderView(
                id, input.sku(), input.quantity());
        store.put(id, item);
        return item;
    }

    Optional<OrderView> find(long id) {
        return Optional.ofNullable(store.get(id));
    }
}
```

In this example:

- `@GetMapping("/{id}")` and `@PostMapping` are distinct routes based on **method + path**.
- The framework binds JSON into `CreateOrder`; a body with invalid syntax/types can be rejected before calling the service.
- The controller validates input then calls `OrdersService.create`; `ResponseEntity.created(...)` produces `201 Created` and `Location`.
- `GET /v1/orders/42` returns `200` when present, `404` when not found.
- Spring Web handles HTTP parsing/serialization/framing; controller code **does not send TCP packets or HTTP/2 frames directly**.
- `ConcurrentHashMap`/`AtomicLong` are illustrative only: process restarts lose data, and multiple instances do not share state. Production requires proper databases, transactions, authorization, concurrency, and idempotency.

## 12. Hands-on testing routing with curl

The following commands assume the Spring Web app containing the controller above is running at `http://localhost:8080`. If no server is listening, you will get a **connection error**, not HTTP `404` or `405`.

**Linux/macOS:**

```bash
# Create JSON order; example ID starts at 42
curl -i http://localhost:8080/v1/orders \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data-binary '{"sku":"A-17","quantity":2}'

# Read newly created order
curl -i http://localhost:8080/v1/orders/42

# Path exists, but DELETE is not declared
curl -i -X DELETE http://localhost:8080/v1/orders

# Media type incompatible with POST route
curl -i http://localhost:8080/v1/orders \
  -H 'Content-Type: text/plain' \
  --data-binary 'A-17'

# Syntactically valid JSON, but invalid quantity
curl -i http://localhost:8080/v1/orders \
  -H 'Content-Type: application/json' \
  --data-binary '{"sku":"A-17","quantity":-1}'
```

**Windows PowerShell** (one command per line):

```powershell
curl.exe -i "http://localhost:8080/v1/orders" -H "Content-Type: application/json" --data-binary '{"sku":"A-17","quantity":2}'
curl.exe -i "http://localhost:8080/v1/orders/42"
curl.exe -i -X DELETE "http://localhost:8080/v1/orders"
```

On Windows PowerShell 5.1, double quotes in JSON strings may be passed differently than expected to native executables. When needed, save UTF-8 JSON to a file and use `--data-binary @order.json`. Use `curl.exe` to avoid the `curl` alias in some PowerShell versions.

| Request | Expected demo outcome | Processing layer |
| --- | --- | --- |
| Valid JSON POST | `201`, `Location`, JSON | Controller → service |
| GET ID 42 after first POST | `200` | GET route → in-memory store lookup |
| GET nonexistent ID | `404` | Controller resource not found |
| DELETE `/v1/orders` | Usually `405` with `Allow` | Router/framework |
| POST `text/plain` | Usually `415` | Media type / route constraint |
| POST `quantity: -1` | `422` | Controller validation |
| GET undeclared path | Usually `404` | Router |

Exact outcomes depend on Spring version, security filters, reverse proxies, and exception handlers; do not treat this table as a contract for an unimplemented server.

### 12.1. Hop-by-hop debugging checklist

1. **Actual sent request:** method, authority, path/query, Content-Type, Accept, body size, and HTTP version.
2. **Connection target:** direct to app or via proxy, where TLS terminates, and whether an HTTP response was received?
3. **Edge:** did caching, WAF, load balancing, or rate limiting return an early response?
4. **HTTP runtime:** were message framing, headers, body, streams, and timeouts valid?
5. **Middleware:** did authentication, authorization, CORS, tracing, and policies let the request through?
6. **Router:** did method/path/host match the right handler?
7. **Service:** what traces exist for database commits, downstream calls, business rules, and idempotency?
8. **Response:** were status, headers, and body complete and sent back to the client across the right hops?

Use `curl -v` or network traces to observe more, but **mask tokens, cookies, personal info, and payment data** before sharing logs.

## 13. Self-check questions

### Question 1. The server returns `405` even though the path in the URL exists. Is this normal?

**Yes.** The path can point to a valid resource while the method is unsupported. `405 Method Not Allowed` differs from `404 Not Found` and should include an appropriate `Allow` header.

### Question 2. The proxy saw the request and returned `503`; the app has no logs. Is the controller definitely broken?

**No.** The proxy may have found no healthy upstream and generated the response itself. Inspect upstream routing logs, request IDs, and traces.

### Question 3. Does successful JSON parsing guarantee business validity?

**No.** Data can still violate schemas, user permissions, inventory rules, or resource state. HTTP parsing, input validation, and business validation are distinct steps.

### Question 4. Does one HTTP/2 connection having 5 streams mean there are 5 TCP connections?

**No.** Multiple HTTP/2 streams can run on the same TCP connection. HTTP/3 works similarly for multiplexing, but over QUIC/UDP.

### Question 5. Client timed out after POST; service logs show commit. Should the request be resent immediately?

**Do not retry blindly.** The transaction may have succeeded even though the client received no response; rely on server-supported idempotency or look up the transaction status.

### Question 6. Conditional GET receives `304` with no body. Did the server forget to serialize JSON?

**No.** `304 Not Modified` belongs to cache validation and carries no message body. The client/cache uses the stored representation.

### Question 7. The backend sees `X-Forwarded-Proto: https`. Can it trust it unconditionally?

**No.** Only trust forwarded headers when they come through proxies configured as trusted; clients can forge fake headers.

### Question 8. The server returned `201`, and the client failed to read the full body. Is the order definitely not created?

**No.** The server may have committed before the network interruption. Check the idempotency key, request ID, or resource state.

## 14. Key takeaways

1. **Reading a request** requires valid HTTP parsing/framing; a single TCP packet or QUIC datagram is not a complete HTTP message.
2. **The router picks a handler** by host/method/path and constraints; `404`, `405`, `415`, and `406` represent different situations.
3. **Middleware** handles tracing, auth, rate limits, and policies; it can respond before the handler.
4. **Handlers/controllers coordinate HTTP; services execute business rules** with appropriate transactions, concurrency, and idempotency.
5. **Edge, parser, middleware, router, and service can all produce responses/errors**, so a status code alone does not reveal which layer handled it.
6. **A proper response** needs appropriate status, headers, body, and framing; `201`, `202`, `204`, and `304` cannot be interchanged arbitrarily.
7. **Timeouts/client disconnects do not guarantee rollback**; a POST can succeed even when the client sees no response.
8. **HTTP/1.1, HTTP/2, and HTTP/3 transport differently** while preserving the same semantics for methods, status codes, content negotiation, caching, and redirects.

Tracing the complete journey **receive bytes/frames → parse request → middleware → route → business service → construct response → send back to client** helps you pinpoint API error root causes and build reliable client–server communication.
