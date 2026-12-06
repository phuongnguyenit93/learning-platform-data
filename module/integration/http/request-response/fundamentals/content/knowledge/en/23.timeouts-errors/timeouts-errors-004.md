# Different Time Limits at Client, Proxy, and Server

A user clicks **View Order**. The browser is willing to wait at most **3 seconds**, the API gateway allows waiting on upstream for **5 seconds**, and the Orders application waits on the database for **20 seconds**. After 3 seconds, the browser cancels the request and displays an error. Yet the server may still be waiting on the DB, while the gateway may continue holding the connection until it notices the client has gone. Looking only at a `timeout=5000` setting or a `504` log line cannot tell the full story of what happened.

The lesson **"Different Time Limits at Client, Proxy, and Server"** belongs to the **Timeouts and Errors** chapter in the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. To fully understand the HTTP request–response journey across URL, method, status code, headers, body, protocol versions, and connections, you must know **what start point each layer measures from, what work it can cancel, and what error it observes**. This lesson walks from browser/HTTP client to CDN/load balancer/reverse proxy/API gateway, application server, and downstream services/DB; practicing with illustrative configurations, Java, JavaScript, `curl`, and tracing.

## 1. One Request, Multiple Clocks

A distributed system can consist of:

```text
User
    │
    ▼
Browser / Mobile App / Java HttpClient
    │ HTTPS, client-side timeout
    ▼
CDN / Load Balancer
    │ connection setup/keep-alive, idle/request timeouts
    ▼
Reverse Proxy / API Gateway
    │ upstream connect/send/read timeouts
    ▼
Orders Application Server
    │ header/body/handler/async timeouts
    ▼
Database / Inventory / Payment Service
    │ query timeout, transaction timeout, RPC deadline
    ▼
Result flows back along the same hop chain
```

**There is no single "HTTP timeout" automatically enforced across the entire chain.** Each component can own a timer with a different start milestone and completion criterion.

| Layer | What can it bound? | Who sees the error first? |
|---|---|---|
| Browser/client | DNS/connect/TLS depending on client, response timeout, body read, operation deadline | User or client library |
| CDN/load balancer | Client idle, origin/upstream wait, total request depending on product | Edge and external clients |
| Reverse proxy/gateway | Upstream connect, upstream send/read idle, downstream write idle, buffering | Gateway, which may then turn it into an HTTP response |
| HTTP application server | Header/body read time, async/handler timeout, idle connections | Server, sometimes client |
| Downstream HTTP/RPC | Per-attempt timeout, deadline, retry/backoff | Service calling downstream |
| Database/queue | Statement execution, lock wait, transaction, or job timeout | Application or worker |

Real deployments also involve firewalls, service meshes, NAT, forward proxies, and transport layers. Never assume "client set 3 seconds" will cause **every hop to auto-cancel in 3 seconds**.

### Three Questions to Ask About Any Timeout Setting

1. **Who owns the timer?** Browser, gateway, backend, or DB?
2. **From what start point to what end point does it measure?** Connection, between two byte reads, header wait, or full operation?
3. **When it expires, what does that component do?** Throw an exception, cancel a stream, close a connection, return `408`/`504`, retry, or just log?

Answer these three questions before changing any timeout number.

## 2. Timeline Diagram: Errors Can Surface in Different Places

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant S as Orders server
    participant D as Database
    C->>G: GET /orders/42
    G->>S: GET /orders/42
    S->>D: Query order
    Note over C: Client deadline: 3 s
    Note over G: Upstream timeout: 5 s
    Note over S: DB timeout: 20 s
    Note over C,D: Time keeps elapsing
    C--xG: Stop waiting after 3 s
    D-->>S: May keep processing or finish late
    S-->>G: Late response (if connection still open)
    Note over G: Result may have no client left to receive it
```

Arrows in this diagram are **logical illustrations**, not a guarantee that every implementation continues running after client disconnect. Some gateways/servers propagate cancellation early; others let work finish. **Cancellation is best effort, not a transaction rollback.**

### Scenario A: Client Expires Before Gateway

```text
Client deadline:             3.0 s
Gateway upstream wait:       5.0 s
Backend handler deadline:   10.0 s
Database query timeout:     20.0 s
```

If the DB takes 6 seconds:

- Around **3.0 seconds**, the client may throw a local timeout/abort and the user sees an error.
- The gateway **does not automatically** send `504` to the client at that instant; the gateway's own timeout has not expired yet.
- Backend/DB may keep working and later discover nowhere remains to send the response.
- Some gateway logs attach labels like *client disconnected*; that does not prove the backend failed.

### Scenario B: Gateway Expires Before Client

```text
Client deadline:             8.0 s
Gateway upstream wait:       2.0 s
Backend handler deadline:   10.0 s
Database query timeout:     20.0 s
```

If the gateway waits long enough on upstream and has not yet sent response headers to the client, it may return **`504 Gateway Timeout`** around 2 seconds. The client **receives a real HTTP response** with status `504`, unlike a local timeout with no response.

### Scenario C: Server Times Out Early on Its Own

```text
Client deadline:             8.0 s
Gateway upstream wait:       5.0 s
Backend handler deadline:    1.5 s
DB statement timeout:        1.2 s
```

If the DB times out and the backend catches the error and returns a **controlled response** within the gateway's limit, the client may receive `503`, `500`, `422`, or another code per cause/contract. **There is no HTTP rule that every DB timeout must turn into `504`.** `504` has a specific meaning when a server acting as a gateway/proxy does not receive a timely upstream response.

## 3. Distinguish Timeout Types Before Comparing Seconds

A "5 second" configuration might measure only an idle gap, or the whole request. Never compare `5s` across two layers without knowing the semantics.

| Type | Limited milestone/target | Example trigger |
|---|---|---|
| **Connection acquisition** | Waiting for connection/slot from pool | Pool exhausted |
| **DNS/connect/TLS** | Connection prep chain (per library capability) | Host not found, TCP/TLS incomplete |
| **Request header timeout** | Time receiver waits to read headers | Client sends headers too slowly |
| **Request body read timeout** | Gap waiting for request bytes during upload | Upload stalls |
| **Upstream connect timeout** | Proxy connecting to backend | Backend not accepting TCP/QUIC |
| **Upstream send timeout** | Proxy sending request to backend without progress | Backend reads request too slowly |
| **Upstream read timeout** | Proxy waiting to read response from backend | Backend silent too long |
| **Downstream send timeout** | Proxy/server unable to send data to client | Client reads response too slowly |
| **Keep-alive idle** | Connection with no active request between exchanges | Idle connection closed |
| **Handler/async timeout** | Processing work in application server | Slow handler or incomplete async result |
| **Per-attempt request timeout** | Single HTTP attempt per client semantics | Attempt did not finish on time |
| **Overall operation deadline** | Whole logical operation including retries/redirects/parse | Exceeds end-to-end SLA |

Product naming varies. **Read idle timeout** usually measures the gap between consecutive units of progress; if upstream keeps trickling one byte steadily before expiry, a response can drag on very long without tripping the idle timeout.

### Idle Is Not a Deadline

```text
Proxy upstream read idle:  2 s
Backend sends 1 byte every: 1.5 s
Response remaining: 10 MiB
```

If the implementation resets the read-idle timer whenever bytes arrive, the proxy can wait for hours. An **overall completion deadline** or **minimum throughput policy** is a separate mechanism to stop finite responses from stretching indefinitely.

## 4. Start and End Points of Client Time

A client-side operation can pass through:

```text
start application operation
  ├─ wait for request slot/pool
  ├─ DNS lookup (if needed)
  ├─ TCP or QUIC establishment
  ├─ TLS handshake / security establishment
  ├─ send request headers/body
  ├─ wait for response status/headers
  ├─ receive entire response body
  ├─ decode Content-Encoding, parse/validate
  └─ usable result at application
end application operation
```

A library's `connectTimeout` does not necessarily limit downloading JSON. A `responseTimeout` does not necessarily cover parsing. A `requestTimeout` may cover **a single HTTP request**, not a multi-request workflow.

**Client deadlines** must explicitly state which completion point they target. If the screen needs complete JSON to render, receiving `200 OK` headers is not final success.

### `fetch()` Can Return Before the Body Is Fully Read

In JavaScript:

```javascript
const response = await fetch("/api/orders/42");
// Response object is available, but body may not be fully read yet.

const order = await response.json();
// Now the JSON body must actually finish downloading/decoding/parsing.
```

If you only apply timeouts/metrics up to `fetch()` resolving, you can miss `response.json()` duration. For large files, reading the full body can be the slowest part.

### A Local Timeout Does Not Automatically Create an HTTP Status

When a browser or runtime cancels due to an expired deadline before receiving a response, it typically reports a local exception/abort. **There is no mandatory HTTP status** corresponding to every local client timeout. The client should record an error category like `client_deadline_exceeded` instead of fabricating a `504` status when no gateway response arrived.

## 5. CDN/Load Balancer Layer: Edge Connection and Origin Connection Are Two Hops

When a CDN or load balancer is present:

```text
Browser
  │ HTTPS to edge
  ▼
CDN / Public Load Balancer
  │ HTTPS/HTTP to origin or gateway
  ▼
Application Gateway
  │ Internal HTTP to service
  ▼
Backend
```

Two connections/streams can be tracked independently:

- **Client-to-edge:** time from browser to CDN/LB.
- **Edge-to-origin:** time CDN/LB spends connecting to and waiting on origin.

The browser may complete TLS to the edge in 100 ms while the CDN waits 8 seconds on the origin. Conversely, the backend may be healthy while client-to-edge has a weak network and downloads the body slowly.

Different CDN/LB products expose different **connect, idle, first-byte, origin response, and total request** limits. Some impose *hard caps*, while others allow configuration; defaults and implementations vary by vendor. **Never guess CDN/LB defaults without checking documentation and actual configuration.**

### Edge Timeouts Can Produce Non-JSON Error Pages

Suppose the API normally returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":42,"status":"READY"}
```

But the CDN times out waiting on origin and generates an error response:

```http
HTTP/1.1 504 Gateway Timeout
Content-Type: text/html

<html><body>Gateway Timeout</body></html>
```

The client sent `Accept: application/json`, yet **you must not assume** errors generated by intermediary infrastructure are always JSON. Inspect status, actual `Content-Type`, actual response body, and useful headers/request IDs provided by the infrastructure.

## 6. Reverse Proxy/API Gateway: Upstream and Downstream Timeouts

A reverse proxy manages at least two directions of work:

```text
Client                  Reverse Proxy                 Backend
   │ ── request ──────────> │ ── upstream request ─────> │
   │                        │                            │
   │ <─ downstream response │ <─ upstream response ───── │
```

Important timeouts do not sit on the same stream direction:

1. **Proxy receiving request from client:** limits reading headers/body, byte counts, and idle time.
2. **Proxy connecting to backend:** upstream connect timeout.
3. **Proxy sending request to backend:** upstream send timeout.
4. **Proxy waiting for backend response:** upstream read timeout or response/header timeout depending on proxy.
5. **Proxy sending response to client:** downstream write/send timeout.
6. **Proxy keeping idle connections:** keep-alive idle timeout.

An `upstream read timeout` does **not** limit how fast the browser reads data from the proxy. A `downstream send timeout` is **not** a backend DB timeout.

### Example Timeline with a Proxy

```text
t = 0 ms     client sends POST /upload to proxy
t = 300 ms   proxy finishes receiving body (if buffering)
t = 350 ms   proxy connects to backend
t = 450 ms   proxy sends request to backend
t = 2500 ms  backend starts sending response
t = 2800 ms  proxy finishes sending response to client
```

If the proxy has `upstream read idle 1s` and the backend **sends nothing from t=450 to t=2500**, the proxy may time out **before** the backend begins returning a response. Raising the client read timeout from 3s to 10s will not make the proxy wait longer on the backend.

Conversely, if the backend sends heartbeats or body chunks every 500 ms, a 1s read-idle timer **may not fire** even though total time exceeds 3s. Enforce a separate total deadline when business logic requires it.

## 7. NGINX Example: Each Directive Has a Scope

The following snippet is an **illustrative NGINX HTTP reverse proxy configuration**, not a copy-paste production config. Values must be tuned to workload and NGINX version:

```nginx
http {
    upstream orders_backend {
        server 127.0.0.1:8080;
    }

    server {
        listen 80;

        client_header_timeout 10s;
        client_body_timeout   15s;
        keepalive_timeout     30s;
        client_max_body_size  1m;

        location /api/ {
            proxy_pass http://orders_backend;

            proxy_connect_timeout 1s;
            proxy_send_timeout    5s;
            proxy_read_timeout    5s;

            send_timeout 10s;
        }
    }
}
```

General scope of directives in the example:

| Directive | Scope |
|---|---|
| `client_header_timeout` | Time to receive request headers from client per NGINX semantics |
| `client_body_timeout` | Time **between read operations** of request body from client; not total upload duration |
| `keepalive_timeout` | Time an idle connection stays open waiting for the next request |
| `client_max_body_size` | **Body size** limit, not a time limit |
| `proxy_connect_timeout` | Establishing connection to upstream |
| `proxy_send_timeout` | Time **between write operations** sending request to upstream |
| `proxy_read_timeout` | Time **between read operations** receiving response from upstream |
| `send_timeout` | Time **between write operations** sending response to client |

**`proxy_read_timeout 5s` does not mean "every request finishes within 5 seconds."** If upstream steadily delivers data before each 5-second interval elapses, the response can last much longer.

### Buffering Affects When Proxies Read/Send Bodies

NGINX provides options like `proxy_request_buffering` and `proxy_buffering`. When request buffering is on, the proxy may **receive/buffer the client's body before sending it to upstream**; when buffering is off, data can stream to the backend while the client is still uploading.

Consequences:

- If upstream has not seen the request immediately, the backend is not necessarily slow; the proxy might still be awaiting the upload.
- If upstream responds quickly while the client downloads slowly, the proxy may buffer part of it and consume memory/disk.
- Proxy body-receive time, backend processing time, and client download time can **overlap or offset** each other.

Do not guess buffering semantics solely from `Content-Length`. Inspect the **current proxy config**, protocol, and per-hop traces.

### What Can an NGINX Timeout Look Like?

If upstream fails to return sufficient data before `proxy_read_timeout` and the proxy **has not yet sent headers** to the client, the proxy can generate `504 Gateway Timeout` via its error-handling path. If the proxy already sent `200 OK` and part of the response, it **cannot retroactively change the sent status** to `504` in the same response. The result may be a truncated or reset stream.

Some NGINX logs record `499` when the client closes the connection before the server finishes the response. **`499` is a non-standard NGINX log code, not an HTTP status code defined by RFC 9110.**

## 8. Application Server: Request Receive Limits Differ from Processing Limits

Backends typically have at least three groups of timeouts:

- **Receiving HTTP request:** time to read request line/headers/body, client-to-server connection, keep-alive.
- **Processing request:** HTTP handler, async servlet, framework execution, or per-request execution.
- **Underlying dependencies:** HTTP/RPC calls, database queries, lock waits, transactions, external APIs.

Example of an endpoint waiting too long on the DB:

```text
Gateway sends request to Orders at t=0.4s
Orders handler starts t=0.5s
DB query starts t=0.6s
DB statement timeout after 10s
Gateway proxy_read_timeout 3s (upstream silent)
Browser deadline 5s
```

If Orders **sends nothing** to the gateway before 3 seconds, the gateway may return `504` around t=3.4s, even while the DB is still working. Increasing the browser request timeout to 30 seconds **will not solve** the gateway limit.

### Framework Timeouts Do Not Necessarily Stop Running Work

Many application timeout mechanisms only:

- Complete a promise/future with an exception;
- Cancel a subscription or mark a result expired;
- Signal an interrupt/cancellation to a task;
- Send an HTTP error if still possible.

If the thread running the work **does not support cancellation** or the DB already committed, a handler timeout cannot undo side effects. For example, Java's `CompletableFuture.orTimeout(...)` completes the future with `TimeoutException` upon expiration per API; that **does not guarantee** automatically cancelling blocking underlying work already running.

Only real testing and framework/driver documentation confirm what gets cancelled, which resources are freed, and which transactions committed.

## 9. Databases and Downstream Services Also Have Their Own Clocks

If Orders calls Inventory and Payment:

```text
Gateway → Orders handler
              ├─ Inventory HTTP call
              ├─ Payment HTTP call
              └─ Database transaction
```

You might set:

- **Inventory request timeout:** 700 ms per attempt.
- **Payment request timeout:** 1,000 ms per attempt.
- **DB statement timeout:** 1,500 ms.
- **Orders handler deadline:** 2,000 ms.
- **Gateway upstream timeout:** 2,500 ms.
- **Client operation deadline:** 3,000 ms.

These values are only **an example of a relatively budget-aligned system**, not a mandatory universal rule. Account as well for **network transit, queuing, retries, and parsing**; values must not be "added up as guaranteed sequential blocks".

### Query Timeout Is Not Transaction Timeout

A DB driver may bound **a single SQL statement**; a transaction can span multiple SQL statements, lock waits, and non-DB work. Some statement cancellation mechanisms do not ensure transaction rollback if other work already committed. When the overall request deadline expires, handle **transaction state and idempotency** per data design.

Do not turn every database error into `504`. An HTTP application server can return `500`, `503`, `409`, or another business error depending on source and contract; `504` specifically describes a gateway/proxy failing to receive a timely upstream response.

## 10. Overall Budget and Remaining Time at Each Layer

The solution is not "set the same `timeout: 5s` on every layer." An **overall budget** is established at the start of the logical operation, and each hop **uses what remains**.

In-process formula:

```text
operationStart = monotonicNow()
operationBudget = 3000 ms

remaining = operationBudget - (monotonicNow() - operationStart)
effectiveLimit = min(localPhaseCap, remaining - safetyMargin)

if effectiveLimit <= 0:
    do not start new work
```

Example:

| Milestone | Elapsed from start | Left in 3,000 ms budget |
|---|---:|---:|
| Client starts | 0 ms | 3,000 ms |
| Connect/reach gateway | 250 ms | 2,750 ms |
| Gateway auth/routing | 400 ms | 2,600 ms |
| Reaches Orders | 550 ms | 2,450 ms |
| Orders validate and queue | 800 ms | 2,200 ms |
| Orders about to call DB | 1,000 ms | 2,000 ms |
| Margin reserved for response/parse | 200 ms reserve | **Max ~1,800 ms** for DB per illustrative policy |

A 10s DB query timeout is far too large **relative to the useful budget remaining**; the backend can assign a tighter timeout to the query or stop the operation before calling the DB.

### Monotonic Clock Is Not a UTC Timestamp

To measure elapsed time **within one process**, use a monotonic clock such as `System.nanoTime()` (Java) or `performance.now()` (JavaScript). Do not send `System.nanoTime()` directly from machine A to machine B: monotonic clocks on two processes/machines **do not share the same time origin**.

Propagating a budget across hops requires a **custom contract** or RPC support; there is no universal HTTP header that forces every proxy/backend to enforce an end-to-end deadline automatically.

## 11. Propagating Deadlines Across Services Without Granting Fresh Time

An operation often traverses multiple internal HTTP calls. If the initial caller allows **3,000 ms**, each service must not start a fresh **3,000 ms** timeout after already spending time receiving and processing the request.

### Remaining-Time Header: An Illustrative Internal Contract

```http
GET /orders/42 HTTP/1.1
Host: orders.internal.example
X-Request-Timeout-Ms: 2100
Accept: application/json
```

`X-Request-Timeout-Ms` here is a **system-defined header**, not a standard HTTP header that every server is required to understand. The gateway can send **remaining milliseconds**, and Orders accepts it only if it arrives from a trusted hop.

Receiver rule:

```text
trustedRemainingMs = deadline forwarded by trusted gateway
localMaxMs         = Orders cap for this route
effectiveBudgetMs  = min(trustedRemainingMs, localMaxMs)

remainingAfterWorkMs =
    effectiveBudgetMs - elapsedHereMs - completionMarginMs

if remainingAfterWorkMs <= 0:
    stop planning new downstream work
else:
    downstreamTimeoutMs = min(perCallCapMs, remainingAfterWorkMs)
```

Track time **consumed inside each service**. A remaining-duration header also has a weakness: time a message spends **on the wire and in queues** before the receiver begins counting can make the value stale. Update rules on send, safety margins, or switching to absolute deadlines (where architecture allows) help mitigate this.

### Absolute Deadlines and Clock Skew

You can pass a cutoff timestamp like `2026-11-29T12:00:03Z` under an internal contract. This lets all hops reference the same timestamp, but relies on **wall-clock synchronization** across machines. If machine A is 500 ms skewed from machine B, remaining time will be misestimated.

Guidelines:

- **Within one process:** measure elapsed with a monotonic clock.
- **Across processes:** define deadline format/units clearly and tolerate or manage clock skew.
- **At each hop:** enforce a `localMax`, never trusting arbitrary values supplied by Internet clients.
- **When budget expires:** stop launching new downstream work; safely cancel work that can still be stopped.

### Do Not Let Callers Command Unbounded Resources

If the gateway reads `X-Request-Timeout-Ms: 86400000` from a public client and blindly trusts it, a caller can ask the server to hold resources for an entire day. **Strip/overwrite** internal headers at the trust boundary, validate syntax/numbers, and clamp to hard per-endpoint limits.

A deadline is a **work-bounding hint**, not authorization for resource access. Authentication, authorization, and quotas still run independently.

## 12. HTTP Error Codes Visible from Outside

Each layer can produce its own response, or **fail to send a response** if the connection already closed.

| Situation | Observable signal | What must **not** be concluded |
|---|---|---|
| Browser expires and cancels | `AbortError`/`TimeoutError` or local exception per runtime | Does not prove HTTP `408`/`504` occurred |
| DNS/connect/TLS error before HTTP request | Network/SSL exception, may have no status | Not an API-returned `500` |
| HTTP server waits too long for incomplete request | May return `408 Request Timeout` | Not every client timeout |
| Gateway times out waiting on upstream | May return `504 Gateway Timeout` | Does not prove upstream failed to commit |
| Gateway receives invalid upstream response | May return `502 Bad Gateway` | Not automatically just a read timeout |
| Server/gateway temporarily unavailable | May return `503 Service Unavailable` | Not always caused by timeout |
| Rate limit | May return `429 Too Many Requests` | Does not necessarily happen on slow connections |
| NGINX logs client closing connection | May record `499` | `499` is **not a standard HTTP status** |
| Status `200` sent, then upstream/body cut | Client sees body read/framing/parse error | Body is not complete just because `200` arrived |

### `408 Request Timeout`

Under HTTP semantics, `408` is typically used by a server when it did not receive a complete request within the time it was prepared to wait. For instance, the sender transmitted partial headers and stalled:

```http
HTTP/1.1 408 Request Timeout
Content-Length: 0
Connection: close
```

**`408` is not a status "self-generated" by the browser** when it stops waiting for a response. A client network timeout may just be an exception with no HTTP message at all.

### `504 Gateway Timeout`

A gateway waiting on a needed upstream response that expires may generate:

```http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Gateway Timeout",
  "status": 504,
  "detail": "Upstream did not respond in time."
}
```

This is merely a Problem Details JSON example. **CDNs, load balancers, or other reverse proxies may return HTML or an empty body**. Clients must always inspect the actual response `Content-Type`.

`504` indicates **the gateway did not receive the required upstream response in time**, but does not specify whether the timeout occurred during **connect, TLS, response headers, or body read**; gateway logs/traces are needed to distinguish them.

### `499` in NGINX Logs

Example log:

```text
status=499 upstream_status="-"
request_time=3.001
method=GET path=/api/orders/42
```

This is an **illustrative log format**. `499` is a non-standard code used by NGINX in some scenarios where the client closes the connection before the server finishes the response. Never build an API contract expecting clients to parse `HTTP/1.1 499` as a standard HTTP status.

**Absence of `504` does not prove no timeout occurred.** Failure may be at the client, the proxy may close the stream instead of sending an error, or the server may have sent headers before failing.

## 13. Once Headers Are Sent: Cannot Turn `200` into `504`

Suppose the backend starts streaming JSON:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Transfer-Encoding: chunked

10
{"items":[{"id":
```

This example intentionally illustrates an **incomplete partial message**, not a valid finished HTTP response. The JSON and framing lack their endings.

If the reverse proxy already forwarded `200 OK` and those headers to the client, and then upstream stops sending past `proxy_read_timeout`:

1. The proxy can cut the upstream connection or HTTP stream.
2. The proxy **cannot change the already-sent `200` status to `504`** in the same response.
3. The client may observe a reset stream, incomplete HTTP framing, or a JSON parser error.
4. Gateway logs may record an upstream timeout even though the access log/downstream recorded the initial status.

Therefore:

**A status code describes the response at a point in time; it does not prove the entire body was received and decoded successfully.**

### Checking Completeness by HTTP Version

- **HTTP/1.1 with `Content-Length`:** if fewer bytes arrive than declared before the connection closes, the body is truncated.
- **HTTP/1.1 chunked:** valid framing and terminating chunk must arrive; missing terminating chunk is a completeness error.
- **HTTP/2:** end-of-stream/stream reset and frame semantics determine body completeness.
- **HTTP/3:** handle QUIC streams and end signals per HTTP/3, without assuming HTTP/1.1 chunked transfer coding.
- **`204`, `304`, and `HEAD` responses:** semantically have no response body to wait for, even if representation metadata headers exist.

Especially for streams and file downloads, prepare strategies for truncated bodies, checksums/ETags, or resuming when supported by the contract.

## 14. HTTP/1.1, HTTP/2, HTTP/3, and Connection Lifecycle

Connection-level and stream-level timeout mechanisms differ across protocols.

### HTTP/1.1

HTTP/1.1 uses persistent connections that can be reused across multiple requests. A **keep-alive idle timeout** usually limits how long a connection remains idle after an exchange ends. It is **not necessarily** the max duration of an active response transfer.

With `Transfer-Encoding: chunked`, a streaming response can send chunks over a long period, needing separate **read idle** and **overall/application deadline** limits.

### HTTP/2

HTTP/2 multiplexes multiple request/response streams over one connection. One slow stream **does not necessarily** mark the whole connection idle at the transport layer; other streams can stay active. An HTTP client/proxy should separate:

- Connection-level liveness;
- Stream-level response progress;
- Request/operation deadlines;
- Flow control and backpressure.

A stream reset or `GOAWAY` is not generically equivalent to "HTTP `504`"; inspect the cause and response state per layer.

### HTTP/3

HTTP/3 runs on QUIC. QUIC defines its own **connection idle timeouts** and stream mechanisms. It does not use HTTP/1.1 `Transfer-Encoding: chunked`, nor identical TCP connect/keep-alive behavior.

**Do not copy an HTTP/1.1 socket timeout config straight to HTTP/3** if the product defines them differently. Always confirm the active protocol, connection reuse, and how the HTTP client/gateway maps timeouts.

### Flow Control/Backpressure

If the browser consumes the response slowly, the gateway can block writing to the client even when upstream already produced all data. A **downstream send timeout** can fire; increasing `proxy_read_timeout` to upstream **will not fix** browser-side bandwidth.

Conversely, if the backend has not produced response bytes yet, **upstream read timeout** is the place to investigate. Separate read and write directions in traces and logs.

## 15. Streaming, SSE, and Long Polling Need Separate Timing Models

Not every endpoint must "return the full body in 3 seconds."

### Server-Sent Events

An SSE endpoint typically holds a connection open for a long time:

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache

: keep-alive

event: status
data: {"orderId":"O-42","state":"PROCESSING"}

: keep-alive

```

Lines starting with `:` are SSE comments; systems often use them as heartbeats. However, **transport heartbeats do not mean the application made business progress**.

Policies generally need to separate:

| Limit | Goal |
|---|---|
| Connection/response establishment deadline | Stream must start on time |
| Read idle / heartbeat timeout | Detect when stream loses contact |
| Application progress deadline | Useful event or task completion occurs on time |
| Stream lifetime / renewal | Limit lifespan of long-lived connections |
| Resource/concurrency limits | Avoid holding too many concurrent streams |

### Proxy Buffering and Heartbeats

If upstream sends SSE heartbeats every 10 seconds but a reverse proxy **buffers** them instead of flushing immediately to the browser, the browser can hit a read idle timeout even while the backend writes heartbeats. Streaming setups must ensure **proper flush and buffering policies** alongside per-hop keepalive rules.

Do not solve this by setting all timeouts to infinity. You need **meaningful heartbeats, resource limits, periodic reconnects**, and monitoring of stream counts and cancellations.

### Long Polling

A long-poll request may hold the connection for 20–30 seconds by contract and then return a response even when no event occurred. The gateway upstream timeout must accommodate this pattern, or the endpoint can use shorter poll windows. Meanwhile, the client deadline for the **entire multi-poll chain** is a separate target.

### Large Uploads/Downloads

For large file uploads or downloads, a 3-second cap is often unsuitable. Typically combine **size limits, idle timeouts, minimum throughput, reasonable total duration, and resumable protocols** if needed. Small JSON APIs can use tighter deadlines. Limits should depend on **route/workload**, not one number across the whole system.

## 16. Multi-Layer Retries Can Multiply Request Counts

One risk when multiple components own timeouts is that **proxy, application, and client all retry**.

Example:

```text
Browser: up to 3 attempts
Gateway: up to 2 attempts per upstream request
Orders: up to 3 attempts to Inventory per call
```

In a worst-case scenario, ignoring other constraints, Inventory calls can reach:

```text
3 browser attempts × 2 gateway attempts × 3 inventory attempts
= 18 Inventory calls
```

One initial logical operation can amplify into many downstream requests. If a service is overloaded, a **retry storm** worsens latency and timeouts.

**Do not assume every gateway retries by default.** Check actual retry policies, retryable statuses/exceptions, max attempts, backoff, and request-body replayability.

### Principles for Controlled Retries

1. Pick the **layer that owns retries**; avoid stacking retries across layers unnecessarily.
2. Never blindly retry a side-effecting `POST`.
3. Use **exponential backoff with jitter** plus retry quotas/concurrency limits.
4. All attempts and backoff must fit within the **overall operation deadline**.
5. When a server returns `Retry-After` in appropriate contexts, read it and wait only if budget remains; otherwise end the current operation.
6. Monitor `attempt_count` and `retry_reason` in traces; do not log only the final succeeding request.

### Which Layer Times Out First?

If the client expires at 2 seconds while the proxy retries upstream at 1.8 seconds and takes another 2 seconds, the proxy may execute a retry **for a caller that already left**. Coordinate cancellation or deadline propagation, while never relying on cancellation as a rollback guarantee.

## 17. Cancellation, Idempotency, and Committed Side Effects

Payment scenario:

```http
POST /payments HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"orderId":"O-42","amountMinor":1999,"currency":"USD"}
```

Timeline might be:

```text
t=0.0s  Client starts POST
t=0.4s  Gateway forwards to Payment service
t=1.2s  Payment service commits transaction
t=2.0s  Client deadline expires, cancels connection
t=2.4s  Payment service returns 201, but caller is no longer receiving
```

The client sees a timeout, yet **the payment was created**. If the client resends the same POST without idempotency semantics, it can create two transactions.

Contract-appropriate options:

- **Idempotency key** understood and enforced by the server, paired with request fingerprint checks and transaction state.
- **Status query** by known identifier before retrying.
- **`PUT` to a predetermined resource URI** if API semantics allow.
- **Asynchronous reconciliation** with `PENDING`/`CONFIRMED` states when downstream outcome is uncertain.

Never assume adding an `Idempotency-Key` header prevents duplicates if the server lacks corresponding logic. Nor should a timeout be treated as a definite `FAILED` outcome.

### Cancellation at Each Layer

Client abort can cause:

- Browser cancels `fetch` and response reading stream.
- Gateway receives connection/stream closed signal.
- Backend/framework detects cancellation and cancels downstream calls if supported.
- DB driver attempts to cancel statement if configured.

Yet **there is no guarantee** all started work stops immediately. A committed transaction is not undone simply because the browser cancelled. Timeout defenses must go hand in hand with **data consistency design**.

## 18. Java 11+ HttpClient: Client Timeouts vs. HTTP Statuses

Java `java.net.http.HttpClient` provides `connectTimeout` on the client and `timeout` on each `HttpRequest`. They **do not configure proxy, backend, or DB timeouts**.

Java 17 example:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import javax.net.ssl.SSLHandshakeException;

public class LayeredHttpTimeouts {
    public static void main(String[] args) throws Exception {
        long started = System.nanoTime();
        long operationLimit = Duration.ofSeconds(3).toNanos();

        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofMillis(700))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        long remaining = operationLimit -
            (System.nanoTime() - started);

        if (remaining <= 0) {
            throw new HttpTimeoutException("Operation deadline");
        }

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                "https://api.example.test/orders/42"
            ))
            .header("Accept", "application/json")
            .timeout(Duration.ofNanos(remaining))
            .GET()
            .build();

        try {
            HttpResponse<byte[]> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofByteArray()
            );

            System.out.println("HTTP " + response.statusCode());
            if (response.statusCode() == 504) {
                System.out.println(
                    "A gateway/proxy returned HTTP 504"
                );
            } else if (response.statusCode() == 200) {
                System.out.println(
                    "Received " + response.body().length + " bytes"
                );
            }

            if (System.nanoTime() - started > operationLimit) {
                throw new HttpTimeoutException(
                    "Operation finished after deadline"
                );
            }
        } catch (HttpConnectTimeoutException e) {
            System.err.println("Local connect timeout");
        } catch (HttpTimeoutException e) {
            System.err.println("Local client/request timeout");
        } catch (SSLHandshakeException e) {
            System.err.println("TLS handshake failed");
        } catch (IOException e) {
            System.err.println(
                "Network/I/O error: " + e.getClass().getSimpleName()
            );
        }
    }
}
```

Points to remember:

- Catch `HttpConnectTimeoutException` **before** `HttpTimeoutException` because it is a subclass.
- Receiving an `HttpResponse` with `statusCode() == 504` is a **real HTTP response** from a server/gateway along the path, not Java's `HttpTimeoutException`.
- For DNS/connect/TLS errors before an HTTP response, there may be no `statusCode()` to read.
- `BodyHandlers.ofByteArray()` suits small bodies only; production needs byte limits/streaming.
- `HttpRequest.timeout` manages a single request per the Java API, **not automatically covering** post-`send()` parse/validation steps or app-level multi-retry workflows.
- With `BodyHandlers.ofInputStream()`, `send()` can return while the body stream is still being read; apply appropriate deadlines/cancellation to subsequent reading.
- The code demonstrates **a single GET attempt** and intentionally does not auto-retry, since retry is a separate business policy.

### The Server Can Expire Before the Java Client

With `request.timeout(3s)` and a 1s gateway upstream wait, Java can receive `504` around 1 second — without waiting 3 seconds for an exception. Conversely, if the gateway waits 10 seconds while Java request timeout is 3 seconds, Java can cancel first, receiving no `504`.

`api.example.test` is an illustrative URL, not a live endpoint to run against. Do not treat the example as a timing commitment of a real network.

## 19. JavaScript Browser: One Signal for Both Fetch and Body Reading

In browsers, you can set an operation deadline via `AbortSignal.timeout()` in supported environments:

```javascript
async function loadOrder() {
  const signal = AbortSignal.timeout(3000);

  const response = await fetch("/api/orders/42", {
    method: "GET",
    headers: { Accept: "application/json" },
    signal
  });

  if (!response.ok) {
    // If gateway returned 504, we have an actual HTTP response.
    throw new Error("HTTP " + response.status);
  }

  const type = response.headers.get("content-type") ?? "";
  if (!type.toLowerCase().includes("application/json")) {
    throw new Error("Unexpected Content-Type: " + type);
  }

  // Read body under the same request/signal.
  return await response.json();
}
```

**Do not create a fresh 3-second signal for `response.json()`** as if downloading the body were outside the operation. In Fetch, aborting the signal can affect body reading as well. However, JavaScript timers/`AbortController` are not real-time schedulers and **cannot interrupt a synchronous CPU task** running too long after JSON is parsed.

### Separating Local Abort from `504`

```javascript
try {
  const order = await loadOrder();
  console.log(order);
} catch (error) {
  console.error(error);
  // Record network/abort/error status explicitly in telemetry.
}
```

If `fetch` aborts before a response arrives, there is usually **no HTTP status**. If the gateway actually returns `504` before the deadline, `fetch` resolves `Response` with `status=504`, and the code must handle the error response.

To pinpoint where the timeout happened, you need a **trace ID** and telemetry from gateway/backend, not solely the browser exception text.

### Do Not Turn Every Error into a Fake `504`

Wrong:

```javascript
try {
  await loadOrder();
} catch (error) {
  throw new Error("HTTP 504"); // Wrong: could be DNS, TLS, abort, parse...
}
```

Right direction: classify **actual HTTP responses**, connection errors, cancellation errors, body parse failures, and validation errors into distinct labels. This allows comparing metrics between client and server.

## 20. Measuring with `curl`, DevTools, and Gateway Logs

A `curl` command helps observe the request from the client side:

```bash
curl --silent --show-error \
  --connect-timeout 0.8 \
  --max-time 3 \
  --output /dev/null \
  --write-out 'dns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s http=%{http_code}\n' \
  'https://api.example.test/orders/42'
```

Meaning:

- `--connect-timeout` bounds the **connection establishment phase** per curl semantics.
- `--max-time` bounds **one transfer** in curl; when using `--retry`, multiple attempts/backoff must be accounted for separately.
- `time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer`, and `time_total` are **cumulative timestamps from transfer start**, not standalone durations to sum directly.
- When curl times out, the exit code is usually **28** — this is **not HTTP status 28**.
- `-o /dev/null` fits POSIX/Bash; on Windows use an appropriate sink like `NUL`.

### Tracking Redirects and Final Response

```bash
curl --silent --show-error --location \
  --max-redirs 3 \
  --connect-timeout 1 \
  --max-time 3 \
  --output /dev/null \
  --write-out 'redirects=%{num_redirects} total=%{time_total}s http=%{http_code}\n' \
  'https://api.example.test/reports/42'
```

Redirecting to another host can trigger new DNS/TLS. **The whole chain** must share the deadline rather than resetting the timeout per URL if the end-to-end target is 3 seconds.

When debugging in the browser, open **Developer Tools → Network** and inspect Queueing/Stalled, DNS, Initial connection, SSL, Waiting (TTFB), and Content Download. Item names and precision vary by browser; with connection reuse or caching, some phases may be near 0.

### Comparing Client Timing with Gateway Timing

Suppose:

```text
Client total duration:               2.900 s
Gateway request duration:            2.500 s
Gateway upstream header wait:        2.000 s
Orders application processing time:  1.700 s
Database query span:                 1.300 s
```

**Do not add** these numbers as independent stages: the DB span may sit inside the Orders span, Orders inside upstream wait, upstream wait inside gateway request, and gateway request inside client total.

Use **waterfall tracing/critical path** and inspect each span's start/end timestamps along with queuing and network overhead to determine which layer consumed the deadline.

## 21. Testing Timeouts at Each Layer Boundary

To verify timeouts cleanly, use a **mock upstream** or a test environment you control. Never deliberately hold connections or blast load against production.

| Test scenario | Constructed behavior | Expectation to verify |
|---|---|---|
| **A. Client shorter than proxy** | Client 1s; proxy/upstream 5s | Client aborts first, gateway logs client-disconnect; backend may continue |
| **B. Proxy shorter than client** | Client 5s; proxy upstream read 1s; backend silent 2s | If headers not sent yet, proxy may return `504` |
| **C. Backend times out early** | Backend query 0.5s timeout; gateway 3s | Backend returns controlled error if handled; not automatically `504` |
| **D. Upstream trickles** | 1 byte/0.5s; read idle 1s; total deadline 3s | Read idle may not trigger; total deadline must stop it |
| **E. Client reads slowly** | Proxy cannot write downstream | Exercises downstream send timeout, not upstream read |
| **F. Gateway already sent headers** | Upstream stops mid-body | Client may see `200` with truncated body/stream |
| **G. Slow request body** | Client stops sending body > body idle | App/proxy may return `408` or close connection |
| **H. Redirect to new host** | `302 Location` to different origin | DNS/TLS and shared deadline recalculated properly |
| **I. Two-layer retry** | Both gateway and client retry | Count downstream requests, ensure no retry storm |
| **J. POST commits then times out** | Payment commits before response cancelled | Idempotency/reconciliation avoids double charge |
| **K. SSE with heartbeats** | Comment every 10s, no business event | Channel stays alive, but business progress timeout acts independently |
| **L. `304` response** | Conditional GET cache validation | Do not wait for JSON body; cache uses existing representation |
| **M. HTTP/2 connection reuse** | Multiple streams on one connection | Separate stream timeout from connection idle |

### 6-Step Practice Workflow

1. Set **one client-side deadline** and record start time with a monotonic clock.
2. Configure **intentional timeouts** on gateway and backend, documenting each setting's semantics.
3. Build a mock endpoint that can delay **headers**, **body**, **connect**, or proactively reset streams per test case.
4. Send requests via `curl`/Java/browser, recording **actual status or exception**, elapsed time, and bytes received.
5. Correlate **gateway access/error logs**, handler spans, and DB events using the same request/trace ID.
6. Change **one timeout parameter at a time**, re-run, and verify the expected result.

Never raise all timeouts simultaneously, as doing so hides root-cause clues.

## 22. Designing Timeout Policies by Route and Environment

A clear deployment policy should separate:

| Endpoint type | How to set limits |
|---|---|
| Small JSON GET | Short client total deadline, sufficient gateway upstream read, backend per-call smaller than remaining |
| Order/payment creation POST | Deadline plus idempotency/reconciliation; handle uncertain outcomes |
| Large upload | Body size limits, upload idle, throughput, and reasonable total time |
| Large file download | Streaming/range, byte/throughput/idle limits, total budget scaled to file |
| SSE/long polling | Separate establishment timeout, heartbeat, stream lifetime, progress deadline |
| Heavy multi-minute job | Consider `202 Accepted` and status-check endpoint rather than a very long synchronous response |

### Checklist for Production Changes

- [ ] Map the request path: client → CDN/LB → gateway → backend → downstream.
- [ ] List **configured timeouts at every hop**, their units, and semantics — not guessed defaults.
- [ ] Distinguish connect, header wait, idle read/write, handler, DB, and total deadline.
- [ ] Enforce a shared **operation budget**; downstream receives remaining time inside trust boundaries.
- [ ] Reserve enough margin for network, response serialization, transfer, and parsing.
- [ ] Bound retries and avoid uncontrolled stacked retries; apply backoff/jitter.
- [ ] Side-effecting POSTs have idempotency or outcome reconciliation.
- [ ] Log/trace IDs, attempts, stages, statuses, elapsed times, and specific timeout types.
- [ ] Test body streaming, redirects, caching, and HTTP versions.
- [ ] Test `200` with an incomplete body.
- [ ] Measure p50/p95/p99 and error rates on every change, not just "fewer timeouts".

**Timeout tuning is not a race to pick the largest numbers.** Too short causes false errors; too long pins connections/threads/DB resources and can trigger cascading failures. The goal is scoping limits to SLOs, endpoint behavior, network stability, and system resilience.

## 23. Self-Check Exercises

**Question 1.** Browser times out after 2 seconds while gateway allows 5 seconds for upstream. Is the browser guaranteed to receive `504` at second 2?

**Answer:** No. The browser may cancel locally with no HTTP response. The gateway is not forced to generate `504` just because the client stopped waiting.

**Question 2.** Gateway exhausts `proxy_read_timeout` when upstream sends zero bytes. Which HTTP status can typically appear if the gateway has not sent headers to the client yet?

**Answer:** `504 Gateway Timeout` may be generated by the gateway, depending on config and failure path. If headers were already sent, the sent status cannot be changed to `504`.

**Question 3.** Does `proxy_read_timeout 5s` guarantee every response completes within 5 seconds?

**Answer:** No. In NGINX, it limits the gap between consecutive reads from upstream, not total response duration.

**Question 4.** Does `keepalive_timeout 30s` force an actively streaming response body to stop after 30 seconds?

**Answer:** It should not be understood that way. Keep-alive idle usually governs idle connections **between** requests, not a hard deadline on an active response.

**Question 5.** Backend query timeout is 1 second and returns `503`; gateway upstream timeout is 3 seconds. Must the client see `504`?

**Answer:** No. If the backend returns a valid `503` in time, the gateway usually forwards that response to the client. `504` is a specific gateway timeout, not every DB error.

**Question 6.** Is NGINX log `499` a standard HTTP status that clients check with `response.status === 499`?

**Answer:** No. `499` is a non-standard NGINX log code; when the client has already closed the connection, there is typically no such response status to read.

**Question 7.** Client receives `200 OK` and then the body drops mid-JSON. Is the data considered fully successful?

**Answer:** No. The status arrived, but the body is incomplete; handle framing/stream/parse errors and do not use partial data.

**Question 8.** A service receives a remaining-timeout header of 10,000 ms, yet its local max is only 2,000 ms. How much should it grant the work?

**Answer:** At most 2,000 ms before subtracting elapsed/margin, provided the header came from a trusted source. Never let callers override local resource caps.

**Question 9.** Client does 3 attempts, gateway 2 attempts, backend 3 Inventory attempts. At most how many downstream calls can occur if every attempt executes?

**Answer:** Illustratively multiplying attempts: `3 × 2 × 3 = 18`. This shows how multi-layer retries amplify load.

**Question 10.** Why can retrying `POST /payments` after a client timeout be dangerous?

**Answer:** The backend may have committed the payment while the response never reached the client. Idempotency/status lookup or reconciliation is required.

**Question 11.** If a CDN returns an HTML `504`, may a client that sent `Accept: application/json` call `response.json()` immediately?

**Answer:** No. Check status and actual response `Content-Type`; infrastructure may return HTML error pages.

**Question 12.** Does Java's `HttpClient.connectTimeout(700ms)` change proxy upstream timeout or DB statement timeout?

**Answer:** No. It is a client-side HTTP setting for establishing new connections per API; it does not control remote infrastructure.

**Question 13.** SSE sends a heartbeat every 10 seconds, but no business event arrives for 5 minutes. Does that mean "no timeout" at all?

**Answer:** No. The channel may stay alive under idle timeout, while the business progress deadline may already have expired.

**Question 14.** Why must you not sum client total, gateway request, handler, and DB query durations to find total latency?

**Answer:** Intervals are typically **nested**; summing double-counts them. Use timelines/waterfalls and critical path.

**Question 15.** An HTTP/2 client reuses an already-open connection. Does connect timeout re-apply intact for each new stream?

**Answer:** No. Streams on an existing connection do not establish a new transport connection; use request/stream deadlines and appropriate limits.

## Key Takeaways

- **Each layer has its own clock:** client, CDN/LB, reverse proxy, application server, downstream, and DB. One layer's timeout **does not automatically control** another.
- **Connect, request read, upstream read idle, downstream send, handler, and DB timeouts are not equivalent.** Setting names and measurement points must be verified against the actual product.
- **`408`** pertains to the server not receiving a complete request in time; **`504`** usually reflects a gateway timing out on upstream; **`499`** is a non-standard NGINX log code. Local timeouts may have **no HTTP status**.
- **An early `200` status does not prove a complete body.** When a stream cuts after headers, the proxy cannot alter the sent status; clients must verify framing and parsing.
- **One shared deadline** across retries, redirects, and hops prevents re-granting full timeouts. Propagate remaining time within trust boundaries and enforce local max caps.
- **Cancellation does not guarantee rollback.** Especially for POST/payments, design idempotency or state reconciliation.
- Diagnose using **multi-hop tracing, actual status, exception type, stage durations, and body length**. Tune individual timeouts based on SLOs and controlled tests.

### References

- [RFC 9110 — HTTP Semantics: 408, 502, 503, 504, Retry-After, idempotence](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9111 — HTTP Caching and conditional requests](https://www.rfc-editor.org/rfc/rfc9111.html)
- [RFC 9112 — HTTP/1.1: message framing](https://www.rfc-editor.org/rfc/rfc9112.html)
- [RFC 9113 — HTTP/2: multiplexing, streams, flow control](https://www.rfc-editor.org/rfc/rfc9113.html)
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)
- [NGINX — ngx_http_proxy_module: proxy_connect_timeout / proxy_send_timeout / proxy_read_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [NGINX — ngx_http_core_module: client_body_timeout, client_header_timeout, send_timeout, keepalive_timeout](https://nginx.org/en/docs/http/ngx_http_core_module.html)
- [Java SE 17 — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 17 — HttpRequest.Builder.timeout](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html#timeout(java.time.Duration))
- [MDN — AbortSignal.timeout()](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/timeout_static)
- [curl — manpage: --connect-timeout, --max-time, --write-out](https://curl.se/docs/manpage.html)
- [OpenTelemetry — Distributed tracing](https://opentelemetry.io/docs/concepts/signals/traces/)
