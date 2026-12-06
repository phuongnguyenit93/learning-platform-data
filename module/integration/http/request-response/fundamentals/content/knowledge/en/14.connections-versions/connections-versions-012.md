# Connection Pools and Library Parallelism Limits

A Java application calls payment, product catalog, and shipping lookup APIs. Initially every request is fast. When 300 concurrent requests arrive, the wait time for `GET /v1/products/42` spikes even though the origin handler only takes 20 ms; the connection chart shows **20 connections in use, 200 tasks waiting to acquire a connection**. Changing `connectTimeout` does not help: most requests **have not even started a new TCP connection**, and are instead waiting for a slot from the **connection pool**.

Another situation: a client uses HTTP/2 and keeps **one TCP/TLS connection** while running multiple concurrent request streams. If you only count sockets, you might mistakenly think "one connection = one request", and then increase the pool indefinitely without understanding **concurrent streams**, flow control, or upstream queueing limits.

A **connection pool** is a set of connection resources managed by an HTTP client, reverse proxy, or server to **reuse** established connections and **limit** the number of concurrent connections/tasks. However, "connection", "request", "stream", "thread", and "user session" are **different** units; the allowed capacity at one layer cannot be inferred automatically from another layer.

This lesson belongs to the **Connections and Versions** chapter of the **HTTP request–response fundamentals** module: we will trace the journey URL → method/headers/body → connection → response/status → cache/redirect/content negotiation and properly classify transport/timeout errors. The practical goal is to choose a concurrency limit that **handles the load under control**, read actual metrics, and retry without causing duplicate transactions.

## 1. Learning Outcomes

After completing this lesson, you will be able to:

1. Distinguish between **connection pool**, **TCP/QUIC socket**, **HTTP connection**, **HTTP/2/3 stream**, **outstanding request**, **worker thread**, and **HTTP session**.
2. Draw the lifecycle of a pooled connection: **create → lease/acquire → use → release → idle → reuse/evict**.
3. Explain **max total connections**, **per-route/per-origin connections**, **pending-acquire queue**, and **request concurrency** limits.
4. Compare HTTP/1.1 keep-alive/sequential reuse with HTTP/2 multiplexing and HTTP/3 QUIC streams.
5. Recognize that **HTTP/2 SETTINGS_MAX_CONCURRENT_STREAMS** differs from **pool size** and **flow-control windows**.
6. Recognize that QUIC **MAX_STREAMS** / **MAX_DATA** / **MAX_STREAM_DATA** differ from application limits.
7. Distinguish between **pool acquisition timeout**, DNS/connect/TLS timeout, response/read timeout, and total deadline.
8. Explain why the **response body must be properly consumed or closed/cancelled** so as not to hold a lease/stream for too long.
9. Understand issues with stale connections, idle timeouts, TTL, LBs, GOAWAY, connection migration, and TLS handshakes.
10. Use Java 17 `HttpClient`, `CompletableFuture`/bounded concurrency, and Apache HttpClient 5 to illustrate various types of limits.
11. Diagnose using active/idle/leased/pending metrics, actual protocol, p95/p99, retry counts, and server traces.
12. Apply HTTP semantics properly with caching, redirects, authentication, content negotiation, `429`/`503`/`504` errors, lost responses, and idempotency.

## 2. Definition: A Pool Is Not One Infinitely Large Connection

An HTTP client may need to call the same origin multiple times:

```text
https://api.example.test/v1/products/42
https://api.example.test/v1/products/43
https://api.example.test/v1/reviews?productId=42
```

If every request creates a new TCP connection and TLS handshake, latency and resource usage increase. A pool holds reusable connections so that subsequent requests **do not always pay the DNS/connect/TLS setup cost from scratch**.

### 2.1. A Common Pool Model

```mermaid
flowchart TD
    A["Application request tasks"] --> B["Connection manager / pool"]
    B --> C{"Suitable connection with remaining capacity?"}
    C -->|"Yes"| D["Lease/reuse connection or open stream"]
    C -->|"No, creation permitted"| E["Create TCP/TLS or QUIC connection"]
    C -->|"No, limit reached"| Q["Bounded pending-acquire queue"]
    Q --> D
    Q --> T["Acquire timeout / cancellation"]
    E --> D
    D --> U["Send HTTP request and receive response"]
    U --> R{"Response/stream finished and resource released?"}
    R -->|"Yes, reusable"| I["Idle pooled connection / new stream capacity"]
    R -->|"Not reusable"| X["Close / evict"]
    I --> B
```

Conceptual diagram: in HTTP/2/3, a **connection can have multiple active streams**, so a "lease" may mean **allocating a stream slot**, not necessarily locking the entire connection exclusively as in common HTTP/1.1 clients.

### 2.2. Easily Confused Terms

| Term | Unit | Meaning |
| --- | --- | --- |
| **TCP connection** | One TCP byte-stream channel | Commonly used transport for HTTP/1.1 and HTTP/2 |
| **QUIC connection** | One QUIC association over UDP | Transport for HTTP/3, with streams and connection IDs |
| **Pooled connection** | Connection held/managed by the manager | Can be idle or active, reused according to policy |
| **Lease/acquire** | Right to use a pool resource | A suitable H1 connection or stream capacity |
| **HTTP/2 stream** | Stream ID within an H2 connection | Typically one request–response |
| **HTTP/3 request stream** | Client-initiated QUIC bidi stream | Request and response on both directions of the same stream |
| **In-flight request** | Incomplete request | May be queued before opening a connection/stream |
| **Worker thread** | Execution resource | Can handle synchronous I/O or callbacks; not synonymous with connection |
| **User session** | Cookie/token/app state | Not synonymous with TCP/QUIC connection |

One user can have multiple connections; one connection can carry requests from multiple users in eligible service-to-service/proxy environments. Do not use a connection ID as an identity for authorization.

## 3. Why Does Connection Reuse Matter?

### 3.1. Per-Connection Cost

When creating a new connection, the client may have to perform:

1. DNS resolution, if no usable cached result is available.
2. TCP handshake **or** QUIC connection establishment.
3. TLS handshake, certificate/hostname validation, ALPN, or TLS 1.3 integrated with QUIC.
4. Initialization of HTTP/2 SETTINGS/connection state or HTTP/3 control/QPACK streams.
5. Sending the request and receiving the response.
6. Releasing the connection or returning it to the pool if still reusable.

Not every step always costs the same number of RTTs: DNS caching, TLS resumption, keep-alive, 0-RTT under suitable conditions, and client/network stacks change the cost.

### 3.2. Keeping Connections Helps, But Is Not Free

- Each TCP socket/QUIC connection consumes memory/buffers and operating system resources.
- TLS/QUIC maintain crypto state and stream/context tables.
- Idle connections may be closed by servers/LBs/NATs.
- Long-lived connections may stick to a backend that is no longer appropriate after a rollout.
- Too many connections create contention; too few cause queueing/latency.
- HTTP/2/3 multiplexing reduces the number of connections needed for a given level of concurrency, but **does not eliminate limits on streams or bandwidth**.

### 3.3. Request–Response Context Remains Unchanged

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
Content-Length: 9

{"id":42}
```

When a connection is reused, **method/path/status/body still retain their HTTP semantics**. A pool does not turn a `GET` into a `POST`, nor does it decide whether data is safely cacheable or retryable.

## 4. Lifecycle of a Pooled HTTP/1.1 Connection

HTTP/1.1 persistent connections allow one connection to process multiple request–response turns **sequentially over time**. Common H1 clients do not use pipelining by default; a connection is leased to one active request and can then be returned to the pool once the response has been properly read/completed.

```mermaid
sequenceDiagram
    autonumber
    participant A as Application
    participant P as HTTP Client Pool
    participant O as Origin

    A->>P: GET /v1/products/42
    P->>P: No suitable idle connection
    P->>O: TCP connect + TLS/ALPN http/1.1
    P->>O: GET /v1/products/42
    O-->>P: HTTP/1.1 200 + Content-Length: 9
    P-->>A: Status/headers/body
    A->>P: Read full body or release per API
    Note over P: Connection evaluated as reusable and transitions to idle
    A->>P: GET /v1/products/43
    P->>O: Reuse TCP connection, send new GET
    O-->>P: HTTP/1.1 200 + body
```

### 4.1. "Headers Received" Is Not Enough to Return a Connection to the Pool

If a response has `Content-Length: 1000000` but the application has only read 20 bytes, an HTTP/1.1 client **must not send a new request on the same byte stream as if the old response had ended**. The remaining response body bytes would be mistaken for the bytes of the new response.

Depending on the library:

- **Consuming to the end of the body** allows connection reuse.
- **Closing the response/body** frees the lease, though sometimes the library must **close the connection** instead of reusing it if the body was not fully read.
- **Cancelling** frees resources with different handling across H1/H2/H3.
- Reading the entire body while improperly holding onto application references/streams can also hold resources.

Always check the response/entity/stream contract of the **specific library**; do not assume calling `close()` guarantees the socket stays reusable.

### 4.2. HTTP/1.1 Keep-Alive Is Not Pool Size

- **Persistent connection**: a TCP connection that can be reused.
- **Pool size**: the number of connections the manager allows holding/creating.
- **Client concurrency**: the number of request tasks actually being executed.
- **Pipelining**: sending multiple requests on an H1 connection before receiving final responses; final responses must follow FIFO order. Not how most modern clients handle H1 by default.

For example, a pool of max 10 H1 connections and 100 simultaneous requests: **this does not mean all 100 requests are immediately sent over 10 connections**. With one outstanding request per H1 connection, at most around 10 requests can be using connections, while the rest wait or follow another policy.

### 4.3. Reuse Is a Permission, Not a Guarantee

The server may send `Connection: close`, close an idle socket, time out, or change backends. The client needs to check whether a connection is still valid; a **stale idle connection** can cause errors on reuse. A request that fails on a reused connection might not have reached the server, or might already have been partially processed by the server: **do not automatically retry POST simply because the socket was old**.

## 5. Max Total and Per-Route/Per-Origin Limits

Many HTTP client libraries or reverse proxies support at least two groups of limits:

- **Max total connections**: the maximum number of connections the pool can manage simultaneously across the entire manager.
- **Max connections per route**: the maximum number of connections to a route/destination as defined by the library.

`Route` is a **library-dependent** concept: it can involve target host, proxy hop, TLS/tunnel, and network route. Do not assume `per-route` always equals `per-origin` per the RFC or `per-service` in a microservices architecture.

### 5.1. H1 Pool Example

Suppose (purely illustrative):

```text
maxTotalConnections = 20
maxConnectionsPerRoute = 8

Route A: api.example.test      uses 8 connections
Route B: auth.example.test     uses 6 connections
Route C: shipping.example.test uses 4 connections

Total in use: 18 / 20
```

- Route A has reached **per-route=8**, even though the total pool still has 2 slots left.
- Route B can create another connection if total/per-route allow.
- The total of 20 can fill up while Route C individually has not reached 8.
- A request waiting to **acquire a pool slot** may not have sent DNS/connect/HTTP HEADERS yet.
- Limit configurations can also include pending queue caps, TTL, idle eviction, fairness policies, and connection reuse.

### 5.2. Two-Level Limit Diagram

```mermaid
flowchart TD
    P["Pool max total = 20"] --> A["Route A max 8"]
    P --> B["Route B max 8"]
    P --> C["Route C max 8"]
    A --> A1["8 active → request A9 must wait"]
    B --> B1["6 active → can open more if total permits"]
    C --> C1["4 active → can open more if total permits"]
```

The global limit and per-route limit **both apply simultaneously**, rather than taking the larger of the two values.

### 5.3. Per-Origin Differs from Per-Host and Per-IP

At the URI level, an HTTP origin is typically defined by **scheme + host + port**. The following two URLs are not automatically the same origin:

```text
https://api.example.test/v1/p
https://api.example.test:8443/v1/p
```

However, a library's pool grouping may be more granular or differ from the origin definition. HTTP/2 connection coalescing can reuse a connection across multiple authorities if certificate/origin/security/routing requirements are met. Do not assume all requests sharing an IP reuse a single connection.

## 6. Pending Acquire Queue: The Queue Before Requests Hit the Network

When all suitable connections/stream slots are busy, the library may:

1. **Queue** the request to wait for a resource.
2. **Create an additional connection** if policy permits.
3. **Fail fast** when no capacity remains or the queue is full.
4. **Wait until acquire timeout**.
5. **Cancel** the request if the total deadline or user action expires.

```mermaid
sequenceDiagram
    participant C as Application
    participant P as Client Pool
    participant O as Origin

    C->>P: GET /fast (task B)
    Note over P: Route already has 8/8 connections active
    P-->>C: Pending acquire (HEADERS not sent yet)
    Note over O: Has not received request B
    Note over P: Request A completes, lease is released
    P->>P: Grant connection to B
    P->>O: Send HTTP request B
    O-->>P: HTTP 200 + body
    P-->>C: Response complete
```

### 6.1. Queue Delay Differs from Server Latency

```text
Request created:       t = 0 ms
Pool lease acquired:   t = 700 ms
HTTP HEADERS sent:     t = 705 ms
Origin handler start:  t = 710 ms
Origin handler done:   t = 730 ms
Full response received:t = 750 ms
```

In this hypothetical example, **700 ms is spent waiting in the client pool** and only about 20 ms processing in the handler. Increasing SQL timeouts or "optimizing the JSON parser" will not address the root cause.

### 6.2. Do Not Confuse Pool Queue with Rate Limit

- **Pool queue**: the client does not yet have a connection/stream resource; the request may **not have been sent over the network**.
- **Rate limit**: a gateway/application may return **HTTP `429 Too Many Requests`** for a received request.
- **Server overload**: may return `503` or slow down the handler queue.
- **Gateway upstream timeout**: may return `504`.
- **Client acquire timeout**: is typically a client/library error, **with no HTTP status generated by the origin**.

Do not map every acquire timeout to "server 504" when the gateway never received the request.

### 6.3. Pending Queues Must Be Bounded and Cancellable

If an application creates 100,000 `CompletableFuture` instances while having only 10 pool slots, an unbounded pending queue can retain memory, deadlines, request bodies, and references. **Bounded admission/queueing**, backpressure, and cancellation of expired tasks are necessary.

"The pool only has 10 connections" **does not guarantee** the application only has 10 tasks in existence.

## 7. A Complete Flow: Acquire, Connect, Send, Receive, Release

```mermaid
flowchart TD
    A["Request created"] --> B{"Client permitted to run request?"}
    B -->|"Not yet"| Q0["Application queue / semaphore"]
    Q0 --> B
    B -->|"Yes"| C{"Pool has reusable connection/stream slot?"}
    C -->|"Yes"| U["Lease or allocate stream"]
    C -->|"No, creation allowed"| N["DNS/connect/TLS/QUIC"]
    C -->|"No, max reached"| Q1["Pool pending queue"]
    Q1 --> C
    Q1 --> X["Acquire timeout/cancel"]
    N --> U
    U --> S["Send request HEADERS/body"]
    S --> R["Receive status, headers, body"]
    R --> D{"Response complete or properly cancelled/closed?"}
    D -->|"Yes"| P["Release slot; reuse or close connection"]
    D -->|"No"| L["Hold stream/lease, may stall"]
    L --> D
```

Attach timestamps to each stage. A request can take 2 seconds because of **queue acquire** without any new TLS handshake, or it can take 2 seconds because of **connect/handshake** while the pool still has slots.

## 8. Timeouts: Similar Names, Different Scopes

An SDK may define multiple kinds of timeouts:

| Deadline/timeout | Where does it start? | When expired |
| --- | --- | --- |
| **Application queue wait** | Waiting on semaphore/bounded executor | Task may not have called HTTP client yet |
| **Connection-request/acquire timeout** | Waiting for lease/stream capacity from pool | Network request may not have been sent |
| **DNS resolution timeout** | Host lookup per client resolver | No endpoint result |
| **Connect timeout** | Establishing TCP/QUIC connection per library | Failed to establish connection in time |
| **TLS handshake timeout** | TLS handshake exchange | Certificate/ALPN/handshake incomplete |
| **Response/read timeout** | Waiting for headers/bytes per client policy | Request may already have been sent |
| **Idle timeout** | Idle connection per policy | May be closed/evicted during inactivity |
| **Total request deadline** | From when request starts per contract | Must cover queue/connect/response if designed that way |
| **Gateway upstream timeout** | Proxy waiting on origin | Proxy may generate HTTP `504` |
| **Server processing deadline** | Handler/backend operation | May return HTTP `503`/`504` or cancel per policy |

Exact names vary by library/framework. For example, "socket timeout" usually relates to read inactivity on TCP, **not** pool acquire timeout. Some APIs have a "response timeout" that counts until first bytes/headers without covering the entire streaming body; read the implementation's contract.

### 8.1. Total Deadline Must Account for Queue Time

```text
Business deadline:         1,000 ms
Application queue wait:      400 ms
Pool acquire wait:           300 ms
Connect/TLS (if any):        100 ms
Remaining for response:      200 ms
```

If each layer has an independent 1,000 ms timeout and they are consumed sequentially, end-to-end latency can far exceed the user deadline. You should allocate an explicit **time budget** and propagate/cancel when expired.

### 8.2. A Timeout Does Not Prove the Origin Did Not Process It

If the request was already sent, the origin may have committed to the database before the response was lost. When retrying `POST`, a **server-implemented idempotency key** or reconciliation is required. Do not use a "pool timeout" to assume **every** request never reached the server: you must know whether the timeout occurred **before or after send**.

## 9. HTTP/1.1: Pool Size and Parallelism Are Often Close, But Not Identical

With a typical non-pipelining HTTP/1.1 client, there is **one active HTTP transaction per connection**. For example:

```text
maxConnectionsPerRoute = 5

t=0:   GET /slow    on connection A
t=0:   GET /fast    on connection B
t=0:   GET /image   on connection C
t=0:   GET /stock   on connection D
t=0:   GET /cart    on connection E
t=0:   GET /reviews → pending-acquire queue
```

When A finishes and is released, `/reviews` can use A. However:

- Connections that returned `Connection: close` or were closed by the peer may not be reusable.
- Proxies or servers have different limits.
- Pools do not necessarily distribute leases in FIFO order; fairness depends on the implementation.
- The client may use a different connection when redirecting to another authority.
- HTTP/1.1 pipelining is a special case but rarely used due to FIFO response ordering and complexity.

### 9.1. HTTP/1.1 Pipelining Is Not a Way to Increase Pool Capacity

Pipelining allows multiple outstanding requests on **one H1 connection**, but final responses must arrive in request order. `GET /fast` may have to wait for the response to the preceding `/slow` even if its handler is fast, causing HTTP-level **head-of-line blocking**.

Do not treat pipelining as equivalent to H2/H3 multiplexing, nor assume Java 17 `HttpClient.sendAsync` creates an H1 pipeline.

## 10. HTTP/2: One Connection Has Multiple Request Streams

HTTP/2 defines **streams** with IDs; multiple HTTP requests can travel concurrently over the **same TCP/TLS connection**. Response stream B can finish before stream A.

```mermaid
sequenceDiagram
    participant C as HTTP/2 Client
    participant S as HTTP/2 Server

    Note over C,S: One TCP/TLS connection with ALPN h2
    C->>S: Stream 1 GET /large
    C->>S: Stream 3 GET /fast
    C->>S: Stream 5 GET /other
    S-->>C: Stream 3 :status=200 + DATA + END_STREAM
    S-->>C: Stream 5 :status=200 + DATA + END_STREAM
    S-->>C: Stream 1 :status=200 + DATA + END_STREAM
```

On the same H2 connection, **connections = 1** while **active request streams = 3**. Therefore, assuming "pool size = 1, max parallel requests = 1" is **wrong** if the H2 stack allows multiplexing.

### 10.1. SETTINGS_MAX_CONCURRENT_STREAMS

An HTTP/2 peer can advertise `SETTINGS_MAX_CONCURRENT_STREAMS`: **the number of concurrent peer-initiated streams** an endpoint accepts on the connection.

Illustrative example:

```text
H2 connection C1:
  Server advertised MAX_CONCURRENT_STREAMS = 2

  Stream 1: GET /events      open
  Stream 3: GET /download    open
  GET /fast                  must wait for slot/new connection per policy

  Stream 3 closed
  Stream 5: GET /fast        can be opened
```

**This is the limit on request streams on an H2 connection**, which differs from the number of H2 TCP connections allowed by the pool. The client can queue, open another H2 connection if policy allows, or reject the request.

### 10.2. There Is No Mandatory Default of "100 Streams" for Every H2 Server

Some implementations set a specific default, but **HTTP/2 does not require every server to support exactly 100 concurrent streams**. You need to inspect the actual SETTINGS received and runtime configuration.

### 10.3. Flow-Control Windows Differ from Stream Count

HTTP/2 has DATA flow control:

- **Per-stream window**.
- **Per-connection window**.
- `WINDOW_UPDATE` grants additional DATA byte credit.
- `SETTINGS_INITIAL_WINDOW_SIZE` relates to the stream's initial window.

`MAX_CONCURRENT_STREAMS=100` does not mean a single stream can send 100 MB; `WINDOW_UPDATE` increases bytes and does not open additional stream slots.

### 10.4. H2 Over TCP Still Has Transport HOL

An H2 connection carries multiple streams, but frames travel over **one TCP ordered byte stream**. When a TCP segment is lost, subsequent bytes may have to wait for retransmission before reaching the TLS/H2 parser, stalling multiple streams.

Increasing the number of H2 connections can isolate some stalls in a workload, but also increases TLS/CPU/memory/congestion overhead. **Do not grow an H2 pool indefinitely just to fight TCP HOL**; you must measure packet loss/RTT and tail latency.

## 11. HTTP/3: Connection Pools Manage QUIC and Request Streams

HTTP/3 runs over **QUIC/UDP** and uses **client-initiated bidirectional QUIC streams** for HTTP requests; a single QUIC connection can carry multiple streams.

```mermaid
flowchart TB
    C["QUIC connection A\nTLS 1.3/ALPN h3"] --> R0["Bidi stream 0\nGET /products/42"]
    C --> R4["Bidi stream 4\nGET /reviews"]
    C --> R8["Bidi stream 8\nPOST /orders"]
    C --> U1["Uni control stream"]
    C --> U2["Uni QPACK encoder/decoder streams"]
```

Unlike H2:

- Client bidi HTTP/3 request stream IDs are e.g. `0,4,8,...`.
- QUIC has **`MAX_STREAMS`** (bidi/uni credits) to limit how many streams can be initiated.
- QUIC has `MAX_STREAM_DATA` and `MAX_DATA` to limit **bytes/stream and bytes/connection**.
- QUIC has congestion control and stream-level reassembly; it avoids TCP byte-order HOL, though shared limits still exist.
- HTTP/3 control/QPACK streams also consume **unidirectional stream credits**.

### 11.1. QUIC MAX_STREAMS Is Not Identical to H2 MAX_CONCURRENT_STREAMS

`MAX_STREAMS` grants a **cumulative quota of streams permitted to be initiated** by type, which can increase as the peer issues more credits. It does not simply count active streams like HTTP/2 SETTINGS.

```text
QUIC peer grants MAX_STREAMS bidi = 2
  Allowed to open client bidi streams 0 and 4.

Stream 0 closed:
  Not automatically allowed to open stream 8 unless MAX_STREAMS increases.

Peer increases MAX_STREAMS bidi = 3:
  Can open stream 8.
```

Therefore, an HTTP/3 client library may have its own request concurrency policy **in addition to** QUIC transport stream credits.

### 11.2. A QUIC Connection Also Does Not Have Unlimited Bandwidth

Multiple streams share **connection congestion control**, path, memory, and flow-control budgets. If a browser has 300 requests, "H3 multiplexing" does not guarantee all 300 responses are sent simultaneously without waiting.

## 12. What Limit Layers Can an HTTP Client Library Enforce?

```mermaid
flowchart TD
    A["Application tasks"] --> G["Application semaphore / bounded queue"]
    G --> P["Client pool per-route/total connection limits"]
    P --> H2["H2 stream concurrency/remote SETTINGS"]
    P --> H3["H3 QUIC stream-initiation credits"]
    P --> H1["H1 one active request/connection (common)"]
    H2 --> W["H2 DATA flow-control + TCP"]
    H3 --> Q["QUIC stream/connection flow-control + congestion"]
    H1 --> TCP["TCP receiver/congestion"]
    W --> O["Gateway/backend queues"]
    Q --> O
    TCP --> O
```

Depending on the library, not every layer exposes a **public configuration API**. A client may handle H2 connection management/stream slots internally and not let users set `maxConnectionsPerRoute` directly.

### 12.1. Reference Table

| Limit | Scope | Who configures/advertises |
| --- | --- | --- |
| Application in-flight limit | A service/task group | Developer (`Semaphore`/queue/executor) |
| Pool max total | An HTTP client manager | Library/client config |
| Pool max per route | A route per client library | Library/client config |
| Pending acquire max | Pool queue | Library/client config if supported |
| H2 `SETTINGS_MAX_CONCURRENT_STREAMS` | An H2 connection, peer direction | HTTP/2 peer |
| H2 `WINDOW_UPDATE` | Stream/connection DATA bytes | HTTP/2 receiver |
| H3 QUIC `MAX_STREAMS` | A QUIC connection, bidi/uni | QUIC peer |
| H3 QUIC `MAX_DATA` | A QUIC connection stream bytes | QUIC receiver |
| H3 QUIC `MAX_STREAM_DATA` | A QUIC stream bytes | QUIC receiver |
| Server worker pool | Server execution capacity | Server runtime |
| DB connection pool | Database accesses | App/server config |
| Rate limit | Tenant/user/API key/time | Gateway/application policy |

**Do not increase `maxConnections` to solve H3 QPACK blocked HEADERS or a missing DB index** without evidence.

## 13. Hypothetical Numbers: 10 Connections May Be Enough or Far Too Few

Compare three cases, all assuming **10 connections**:

| Protocol/client | Streams per connection | Number of HTTP requests potentially in flight on 10 connections (hypothetical) |
| --- | --- | --- |
| Non-pipelined H1 | Typically 1 active request | Around 10 |
| H2, server allows 20 active streams/con | Up to 20/con under suitable conditions | Potentially up to 200 |
| H3, QUIC stream credits/SDK allow 20 requests/con | Per credits and client policy | Potentially up to 200 |

The table only illustrates **potential capacity under hypothetical configurations**; these are not defaults, do not imply all requests finish together, and do not measure real throughput. CPU, DB, latency, server limits, network bandwidth, and flow/congestion control still apply.

### 13.1. Why Doesn't a Larger Pool Always Make Things Faster?

If the backend only has 16 DB connections and 8 worker slots, letting the client fire 300 concurrent requests can create a **long queue at the backend**, increasing p99 and timeouts/retries. The problem merely **moves from the client pool to the server pool**; it does not disappear.

### 13.2. Concurrent Connections and Impact on Load Balancers

An HTTP/1.1 client with 20 TCP connections can be distributed by an L4 LB across multiple backends. An HTTP/2 client using only one TCP connection may concentrate many streams onto a single backend under connection-level load balancing, depending on the architecture. An L7 proxy can route **per request/stream** and distribute differently.

Do not assume "enabling H2" always improves load balancing across backends. You need to know whether the **LB operates at L4 or L7**, connection stickiness, and routing policy.

## 14. Library Limits Are Not a Universal Constant

Some libraries provide:

- `maxConnTotal` and `maxConnPerRoute` (e.g., Apache HttpClient style).
- `maxConnections`, `pendingAcquireMaxCount`, `pendingAcquireTimeout` (e.g., some reactive/network client stacks).
- HTTP/2 max concurrent streams and connection pool settings at the gateway/server.
- Global/per-host concurrency caps set by wrappers/applications.

**There is no universal "Java default HTTP pool size = 100" across all SDKs/JDKs/frameworks.** Actual values depend on version/runtime/config and are sometimes non-public properties.

### 14.1. Pick the Exact API Layer Being Controlled

For example, increasing `maxConnectionsPerRoute` in an **HTTP/1.1 connection manager** does not change an h2 server's `SETTINGS_MAX_CONCURRENT_STREAMS`. Increasing a client semaphore from 20 to 100 does not automatically increase the server accept queue or DB pool.

You need to verify the exact **library/version** and actual protocol before tuning.


## 15. Java 17 `HttpClient`: Reuse and Observing the Actual Version

`java.net.http.HttpClient` in **JDK 17** supports HTTP/1.1 and HTTP/2, can manage connections, reuse connections when appropriate, and send synchronous/asynchronous requests. It **does not have `HttpClient.Version.HTTP_3` in the standard JDK 17 API**.

**Key point:** Java 17's `HttpClient.Builder` API **does not provide public setters like `setMaxConnTotal(100)` or `setMaxConnPerRoute(20)` like Apache HttpClient's connection manager**. Do not invent non-existent JDK APIs or treat an internal system property as a guaranteed public contract.

### 15.1. Create One Shared Client, Not a New One Per Request

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class ReusedHttpClientDemo {
    private static final HttpClient CLIENT =
        HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_2)
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public static void main(String[] args)
            throws IOException, InterruptedException {
        for (int id : new int[]{41, 42, 43}) {
            HttpRequest req = HttpRequest.newBuilder()
                .uri(URI.create(
                    "https://api.example.test/v1/products/" + id))
                .timeout(Duration.ofSeconds(8))
                .header("Accept", "application/json")
                .GET()
                .build();

            HttpResponse<String> res =
                CLIENT.send(req, HttpResponse.BodyHandlers.ofString());

            System.out.println(
                "id=" + id +
                " status=" + res.statusCode() +
                " actualVersion=" + res.version() +
                " bytesAsString=" + res.body().length());
        }
    }
}
```

**Explanation:**

- `CLIENT` is **a single object reused** across all three requests. This enables connection reuse, though it **does not guarantee** all three definitely use the same socket.
- `Version.HTTP_2` is the **preferred version**; `res.version()` is what tells you whether HTTP/2 or HTTP/1.1 was actually used on the Java client hop.
- `BodyHandlers.ofString()` buffers the body in memory, suitable for **small bodies**; for large reports use a streaming/file handler.
- `connectTimeout` does not replace acquire timeout, response deadline, or total business deadline.
- Do not log tokens, Authorization headers, or bodies containing sensitive data.
- Host `api.example.test` is **illustrative**; replace it with a real HTTPS endpoint authorized for testing.

### 15.2. Why Not Create HttpClient Inside a Loop?

Potentially wasteful pattern:

```java
for (int id = 1; id <= 1000; id++) {
    HttpClient client = HttpClient.newHttpClient();
    // Send one request, then drop the reference to the client.
}
```

Creating many client objects can spawn multiple auxiliary pools/connections/threads and lose reuse benefits. Depending on the JVM/runtime, closing/lifecycle management varies; **reuse one properly configured long-lived client**, rather than creating thousands of clients just to "increase parallelism".

### 15.3. `sendAsync` Does Not Prove Multiplexing

```java
var futureA = CLIENT.sendAsync(
    HttpRequest.newBuilder(
        URI.create("https://api.example.test/v1/products/41"))
        .GET().build(),
    HttpResponse.BodyHandlers.ofString());

var futureB = CLIENT.sendAsync(
    HttpRequest.newBuilder(
        URI.create("https://api.example.test/v1/products/42"))
        .GET().build(),
    HttpResponse.BodyHandlers.ofString());
```

Two `CompletableFuture` instances represent **two asynchronous requests**, but:

- If actually HTTP/1.1, the library may use **two TCP connections**.
- If actually HTTP/2, it may use **two streams on one connection**.
- There may be client-side queueing, connection coalescing, or reconnection.
- There is no basis to conclude `futureA` and `futureB` definitely use a single socket.
- When using `ofString()`, each response's body is still accumulated in memory before the future completes.

To know the real mechanism, check the negotiated version, connection/stream IDs in logs, and pool metrics of the implementation.

## 16. Bounding Java Application-Side Concurrency with a Bounded Executor

When an SDK does not expose detailed pool configuration, the application can still limit the number of running HTTP calls and waiting tasks. The **JDK 17** example below sets:

- At most **4 worker tasks** executing synchronous client `send`.
- At most **4 tasks waiting in the queue**.
- Tasks exceeding capacity are rejected quickly via `AbortPolicy`.

This is **application request concurrency**, **not HTTP/2 SETTINGS** or internal pool configuration.

### 16.1. A Self-Contained Demonstration Program

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.Future;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class BoundedHttpCallsDemo {
    private static HttpRequest requestFor(int id) {
        return HttpRequest.newBuilder()
            .uri(URI.create(
                "https://api.example.test/v1/products/" + id))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .GET()
            .build();
    }

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_2)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        ThreadPoolExecutor executor = new ThreadPoolExecutor(
            4, 4,
            0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(4),
            new ThreadPoolExecutor.AbortPolicy()
        );

        List<Future<String>> results = new ArrayList<>();
        try {
            // 6 tasks is a small number to illustrate 4 active + <=4 queued.
            for (int id = 41; id <= 46; id++) {
                final int productId = id;

                results.add(executor.submit(() -> {
                    HttpResponse<String> res = client.send(
                        requestFor(productId),
                        HttpResponse.BodyHandlers.ofString());

                    return productId
                        + " status=" + res.statusCode()
                        + " version=" + res.version();
                }));
            }

            for (Future<String> result : results) {
                System.out.println(result.get());
            }
        } finally {
            executor.shutdown();
        }
    }
}
```

### 16.2. Things to Understand Before Putting Into Production

1. `new ArrayBlockingQueue<>(4)` **bounds the task queue**; standard `newFixedThreadPool` has a queue not bounded by a finite capacity parameter.
2. `4` workers **does not mean** the server allows exactly 4 H2 streams. Client libraries/proxies/backends have their own budgets.
3. A worker executing `client.send` can block on DNS/connect, TLS, server response, or pool queue; thread limits are used to **cap the number of tasks entering the pipeline**, not to prove there are 4 connections.
4. `AbortPolicy` rejects when full; production code must handle `RejectedExecutionException` and decide whether to apply backpressure, queue elsewhere, or return `503` if appropriate for a server API.
5. Calling `result.get()` in **submission order** can print A before B even if B completed earlier; do not infer response order from print order.
6. `BodyHandlers.ofString()` suits small JSON; large bodies require streaming and memory limits.
7. Async/reactive APIs with a **bounded in-flight count** can be used instead of one worker thread per blocking request, depending on workload and library.
8. This example does not implement full retry/cancellation/business deadlines; do not copy it verbatim to process production payments.

### 16.3. A Semaphore Is Also Not a Pool Limit

A `Semaphore` can limit request tasks at the application layer:

```java
import java.util.concurrent.Semaphore;

Semaphore maxInFlight = new Semaphore(8);

// Worker acquires a permit before starting the HTTP call.
maxInFlight.acquire();
try {
    // Execute and wait for the COMPLETE response.
} finally {
    maxInFlight.release();
}
```

Do not release the permit right after receiving only **response HEADERS**, if streaming the body still consumes network/connection capacity and the policy intends to limit the **entire transfer**. Some contracts limit only concurrent request admission rather than the whole body: you must clearly define what is being counted.

And if 50,000 tasks simultaneously wait on `acquire()`, a semaphore **alone does not bound the number of waiters**; you need a bounded queue/backpressure in front of it.

## 17. Apache HttpClient 5: Illustrating Explicit Pool Configuration

With **Apache HttpClient 5 Classic** (commonly HTTP/1.1), there is a public API to configure the connection manager:

- `PoolingHttpClientConnectionManagerBuilder` to create the pool manager.
- `setMaxConnTotal(...)` to limit total connections.
- `setMaxConnPerRoute(...)` to limit per route.
- `RequestConfig.setConnectionRequestTimeout(...)` to limit lease wait time.

### 17.1. Configuration Example

```java
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.http.io.entity.EntityUtils;
import org.apache.hc.core5.util.Timeout;

public final class ApacheClassicPoolDemo {
    public static void main(String[] args) throws Exception {
        PoolingHttpClientConnectionManager manager =
            PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(30)
                .setMaxConnPerRoute(8)
                .build();

        RequestConfig requestConfig = RequestConfig.custom()
            .setConnectionRequestTimeout(Timeout.ofSeconds(2))
            .setResponseTimeout(Timeout.ofSeconds(5))
            .build();

        try (CloseableHttpClient client = HttpClients.custom()
                .setConnectionManager(manager)
                .setDefaultRequestConfig(requestConfig)
                .build()) {

            HttpGet request = new HttpGet(
                "https://api.example.test/v1/products/42");

            int code = client.execute(request, response -> {
                try {
                    // Demo discarding body: consume before exiting handler
                    // so the connection manager has an appropriate reuse opportunity.
                    EntityUtils.consume(response.getEntity());
                    return response.getCode();
                } finally {
                    // execute with response handler manages response
                    // lifecycle according to the API contract.
                }
            });

            System.out.println("HTTP status=" + code);
        }
    }
}
```

**Version/library notes:**

- You must add the **Apache HttpComponents Client 5** dependency matching the exact API version used, e.g., Maven coordinate `org.apache.httpcomponents.client5:httpclient5`. This library is not in the standard JDK.
- APIs/overloads can change across minor versions; in practice use a specific dependency/version and refer to the corresponding javadocs.
- **Classic** `CloseableHttpClient` is not automatically an HTTP/2/H3 client; `setMaxConnPerRoute` here illustrates a **traditional connection pool**.
- `ConnectionRequestTimeout` is **waiting for a lease from the manager**, distinct from TCP connect timeout. `ResponseTimeout` has API/implementation-dependent semantics; do not assume it is always the total deadline for a streaming body.
- Preferably use the response-handler API to consume/close the entity per contract; do not just read `status` and leave the entity unconsumed.
- Do not use a `200` status result to infer "the connection is definitely reusable": the server/transport may decide to close it.

### 17.2. Why Are Both Max Total and Per Route Needed?

```text
max total:      30
max per route:   8

At time X:
  Route product API: 8/8 leased
  Route auth API:    7/8 leased
  Route shipping:    4/8 leased
  Total leased:     19/30

A new request to product API may have to wait,
even though total 19 < 30.
```

If you only look at total connections, operators can miss **per-route saturation**.

### 17.3. Pool Metrics Are Not Synonymous

In many classic connection managers:

- **Leased**: resources currently borrowed/in use.
- **Available/idle**: connections retained that can be leased out.
- **Pending**: tasks waiting to be granted a connection.
- **Max**: the corresponding configured limit.

With HTTP/2/3 clients, you **also need active streams/stream credits**, because one connection can serve multiple requests simultaneously.

## 18. Response Body: A Very Common Source of "Lease Leaks"

Consider an H1 client pool with a maximum of 5 connections. The application makes 5 streaming requests and **reads only the headers** before forgetting the bodies. Those connections may remain held or have to be closed instead of being reusable.

```mermaid
sequenceDiagram
    participant A as Application
    participant P as HTTP Connection Pool
    participant O as API Origin

    A->>P: GET /v1/reports/1
    P->>O: Lease H1 connection A + send request
    O-->>P: 200 headers + streaming body
    P-->>A: Response stream (not fully read)
    Note over A: Forgot to close/consume body
    Note over P: Lease/connection resources not released as expected
    A->>P: GET /v1/products/42
    Note over P: Subsequent request may wait for pool slot
```

### 18.1. Three Body Situations

| Application behavior | Possible consequence |
| --- | --- |
| Read full body per framing | HTTP client has basis to reuse the connection |
| Close/cancel response early via proper API | Releases stream/lease; H1 connection may have to close |
| Neither read nor close, hold reference indefinitely | Connection/stream/memory can be held, causing pending queue |

### 18.2. H2/H3 Are Affected Too

In HTTP/2 and HTTP/3, abandoning a body can:

- Keep the request stream active.
- Prevent flow-control credit from replenishing at the right pace because the client is not consuming.
- Cause `MAX_CONCURRENT_STREAMS`/`MAX_STREAMS` pressure.
- Affect shared connection flow control.
- Occupy buffers/stream metadata.
- Cause other requests to wait even though the number of TCP/QUIC connections does not increase.

Therefore, the rule **"close/consume the response" applies to all HTTP versions**, though how libraries cancel/release varies.

### 18.3. Using InputStream with Java 17

```java
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class StreamingResponseDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_2)
            .build();

        HttpRequest req = HttpRequest.newBuilder()
            .uri(URI.create(
                "https://api.example.test/v1/reports/7"))
            .timeout(Duration.ofSeconds(30))
            .GET()
            .build();

        HttpResponse<InputStream> response = client.send(
            req, HttpResponse.BodyHandlers.ofInputStream());

        System.out.println(response.version());
        System.out.println(response.statusCode());

        try (InputStream body = response.body()) {
            byte[] buf = new byte[8192];
            long bytes = 0;
            int read;

            while ((read = body.read(buf)) != -1) {
                bytes += read;
                // Write to file / parse stream with bounds,
                // avoid storing the entire large body in RAM.
            }

            System.out.println("body bytes=" + bytes);
        }
    }
}
```

- `BodyHandlers.ofInputStream()` allows consuming the body as a stream.
- `try-with-resources` helps close the body stream upon completion/error.
- Depending on HTTP version/runtime, closing before EOF may render the connection non-reusable or reset the stream; there is **no guarantee** the socket stays in the pool.
- Each `read(8192)` does not map 1:1 to `WINDOW_UPDATE`/QUIC `MAX_DATA`; the library performs buffering.
- For large bodies, enforce max bytes, deadlines, checksums, and cancellation.

## 19. Keep-Alive, Idle Eviction, and Connection TTL

Keeping connections too long helps reuse, but increases the risk of stale sockets/routes.

### 19.1. Idle Timeout

**Idle timeout** is the duration a connection sits unused / without appropriate activity before being closed by the client/server/LB/NAT per policy. Different layers can have **different** durations.

```text
Client pool idle eviction:   60 s  (example)
Load balancer idle timeout:  30 s  (example)
Origin keep-alive timeout:   45 s  (example)

After 40 s idle:
  Client may still hold a socket it thinks is reusable,
  but LB already closed it earlier.
```

These are **hypothetical** values, not universal defaults. A client/library may detect the closed connection and create a new one, or the first reuse attempt may hit an error.

### 19.2. TTL Differs from Idle Timeout

- **Idle timeout** counts from when a connection becomes inactive per policy.
- **Connection TTL (time-to-live)** caps the **maximum age** of a connection, even when active.
- **Max requests per connection**, if supported by the server/proxy, is another policy.
- **TLS session resumption ticket lifetime** is not the HTTP connection TTL.
- **Alt-Svc `ma`** is not the TCP/QUIC socket idle timeout.

### 19.3. Stale-Check Does Not Guarantee Protection Against Every Race

An idle connection may be checked before reuse and then closed by the peer right after the check. **No local check guarantees the peer will keep the socket open until the response completes**. Clients still need proper error classification and safe retries.

### 19.4. HTTP/2 GOAWAY, HTTP/3 GOAWAY

`GOAWAY` lets a server signal that it is preparing to **stop accepting new request streams** according to protocol rules, typically to drain a connection during rollout/shutdown. It is not HTTP `503` and does not automatically turn existing streams into errors.

A connection manager can create a new connection upon seeing GOAWAY and let the old connection finish only its permitted in-flight requests.

## 20. Load Balancers, DNS, and Backend "Stickiness"

An HTTP client that reuses long-lived connections can interact in specific ways with load balancing mechanisms.

```mermaid
flowchart LR
    C["HTTP Client pool\n1 or more connections"] --> LB["L4 Load Balancer"]
    LB --> A["Backend A"]
    LB --> B["Backend B"]
    LB --> D["Backend C"]
```

### 20.1. L4 and L7 Differ

- An **L4 LB** typically distributes connections/flows at the transport layer; many requests on one H2 connection may all go to **a single backend** if the LB only selects per connection.
- An **L7 proxy/gateway** can terminate H2/H3 and then route **each request/stream** to an upstream pool, distributing according to route/content policy.
- A CDN may maintain an H3 connection from the browser while using **multiple H1/H2 upstream connections** to the origin.

Do not use "H2 has one connection" to conclude all requests go to the same backend when an L7 proxy is present; nor assume good load balancing just because there are many sockets.

### 20.2. DNS Caching and Connection Reuse

Changes to DNS A/AAAA records may **not take immediate effect on already open pooled connections**. Clients may keep using connections to the old IP until those connections are closed/evicted or routing policy changes.

DNS TTL and connection TTL are two different lifetimes. During rollouts, blue-green switches, or incident response, connections sometimes need to be drained/evicted rather than just changing DNS.

### 20.3. Connection Coalescing

HTTP/2/3 can reuse a connection for **multiple origins** if certificate/authority/endpoint requirements are satisfied. This is an additional mechanism handled automatically by compliant HTTP clients/stacks; it does not mean "all domains sharing an IP share a pool".

## 21. Long-Lived Responses: SSE, Downloads, and gRPC Streaming

Long-lived connections/streams can alter capacity quite differently from small JSON requests.

### 21.1. Server-Sent Events

`GET /v1/events` with `Content-Type: text/event-stream` can keep a response stream open for minutes or hours per contract.

- In HTTP/1.1: a long-lived SSE response typically occupies one TCP connection in the client pool.
- In HTTP/2: SSE can occupy a long-lived stream slot; other streams can still use the connection within SETTINGS/flow-control limits.
- In HTTP/3: SSE/streaming (if supported by the stack) occupies corresponding QUIC stream resources/credits.
- A receiver failing to read events can trigger a flow-control stall.

### 21.2. Large Downloads and Small Requests

```mermaid
sequenceDiagram
    participant C as Client
    participant O as Server

    C->>O: HTTP/2 stream 1 GET /download-2GB
    C->>O: HTTP/2 stream 3 GET /notifications/count
    O-->>C: Stream 3 200 + small DATA + END_STREAM
    O-->>C: Stream 1 continuing DATA chunks
```

H2 allows small responses to **overtake** large downloads at the HTTP layer, though streams still share TCP/congestion/flow-control windows. H3 avoids TCP cross-stream byte-order HOL, but still shares connection congestion control and QUIC flow-control budgets.

### 21.3. Should Long-Lived Workloads Use Separate Pools/Clients?

You can consider **pool separation or bulkheading** between long-lived streaming traffic and latency-sensitive APIs if starvation is measured. However, do not immediately spin up a new client for every request: too many pools fragment capacity and increase connection count.

A reasonable design might use:
- A dedicated HTTP client for SSE/downloading with appropriate deadlines/stream caps.
- A shared HTTP client for JSON/API requests with bounded concurrency.
- Circuit breakers/admission control for slow routes.
- Separate metrics to observe the volume of long-lived active streams.

## 22. Simple Capacity Calculations

### 22.1. Little's Law: Requests in the System

In steady state under appropriate assumptions:

\[
L = \lambda W
\]

Where:

- \(L\): average number of requests in the system (including waiting + processing).
- \(\lambda\): steady arrival/completion rate (requests/second).
- \(W\): average time a request spends in the system (seconds).

Suppose:

\[
\lambda = 50\ \text{requests/s},\quad W=0.20\ \text{s}
\]

Then:

\[
L = 50\times0.20 = 10\ \text{requests}
\]

This is the **average outstanding requests**, not a configuration formula saying "pool must = 10".

### 22.2. Why Can p99 Spike?

If p50 request latency is 100 ms but p99 is 3 seconds, bursts or a slow downstream can hold active slots for a long time, grow the pending queue, and force new requests to wait. With H1, each long request can occupy a connection; with H2/H3, it occupies stream capacity and shared connection resources.

Never size limits using **average latency** without accounting for variance/burstiness, tail latency, memory, and rejection policy.

### 22.3. Idealized Throughput Bound for H1

With \(N\) HTTP/1.1 connections, each carrying only **one active request** and constant average latency \(W\), an intuitive bound is:

\[
\text{Throughput} \approx \frac{N}{W}
\]

For example, \(N=10\), \(W=0.2\ \text{s}\) → about 50 req/s in an idealized model. This is **not a real-world guarantee**: think time, RTT, pool scheduling, CPU/DB/network, caching, retries, and backend limits can alter actual results.

### 22.4. A Queue Example

```text
Client admission target: 40 active requests
Origin stable capacity:  30 concurrent requests
Incoming burst:          120 requests

If all 120 are allowed to run:
  30 are processed by the backend,
  90 may pile up in downstream queues, consuming buffers/timeouts.

If capped at 40 with a bounded queue:
  pressure is visible/limited early,
  allowing fail-fast or backpressure according to policy.
```

**There is no rule that limit=40 is always right.** You must measure queue wait, throughput, p95/p99, error rates, and the called service's capacity.

## 23. How to Choose Safe Pool Limits

A controlled process:

1. **Profile the workload**: requests per second, payload sizes, uploads/downloads, streaming, origins.
2. **Measure downstream latency**: p50/p95/p99, not just average.
3. **Verify actual HTTP versions**: H1/H2/H3, HTTP/2 SETTINGS, and QUIC stream credits.
4. **Check backend capacity**: workers/DB pool/rate-limit/gateway.
5. **Set modest initial limits** for per-route, total, pending queue, and application in-flight.
6. **Separate acquire timeout from response deadline** to see where clients are waiting.
7. **Apply backpressure/cancellation** and bounded memory.
8. **Run controlled load tests** with warm/cold connections and steady/burst traffic.
9. **Monitor throughput, p95/p99, pending, leased/idle, server errors, and retry counts**.
10. **Adjust incrementally** one limit at a time based on evidence, with a rollback plan.

### 23.1. Pool Too Small

Signs:
- Per-route/total **leased ≈ max** for extended periods.
- **Pending acquire** grows.
- The origin handler is idle at times while client requests have not been sent.
- Acquire timeouts/rejections rise before any HTTP response exists.
- p95/p99 increases primarily before `request_sent`.

### 23.2. Pool Too Large

Signs:
- Origin worker/DB pool becomes overloaded.
- CPU/memory/file descriptors rise sharply.
- Very large numbers of idle TCP/TLS/QUIC connections.
- Retry storms worsen the situation.
- Total throughput stops growing even as connections increase, while p99 and errors climb.
- L4 LB/connection stickiness causes load skew.

### 23.3. Pool Sized Properly But Latency Still High

Possible causes:
- Slow DB queries/locks.
- HTTP/2 TCP packet loss/HOL.
- QUIC congestion/flow-control stalls.
- QPACK blocked header sections.
- Oversized headers/bodies or misconfigured content compression.
- Cache MISS or revalidation latency.
- Redirect chains or authentication/token refresh.
- Connection establishment/certificate validation.

**The pool is one link in the chain; not all latency comes from the pool.**


## 24. CDN, Gateway, and Origin: Each Hop Has Its Own Pool

In practice, clients do not always talk directly to the origin. A system might look like:

```mermaid
flowchart LR
    B["Browser\nH3 QUIC connections"] --> E["CDN Edge\nFrontend H3, upstream pool"]
    E -->|"H2/TLS TCP"| G["API Gateway\nH2 inbound, H1 upstream pool"]
    G -->|"H1/TCP TLS"| O["Java Origin\nWorker/DB pools"]
    O --> DB["Database"]
```

At each hop:

| Hop | Resource that can saturate | Who sees errors/slowness? |
| --- | --- | --- |
| Browser → CDN | QUIC stream credits, congestion, edge admission | Browser sees pending/timeout |
| CDN → gateway | H2 connections, active streams, upstream acquire queue | CDN holds frontend request and waits |
| Gateway → origin | H1 per-route pool, idle/stale sockets | Gateway waits on acquire/reconnect |
| Origin → database | DB connection pool, locks, query queue | Handler runs slowly or times out |
| CDN cache | HIT/MISS/revalidation | Cache HIT may not need upstream |

### 24.1. Example of an Exhausted Upstream Pool

```mermaid
sequenceDiagram
    participant B as Browser H3
    participant E as CDN
    participant G as API Gateway
    participant O as Java Origin

    B->>E: H3 stream 0 GET /fast
    E->>G: H2 stream 1 GET /fast
    Note over G: Upstream H1 pool to origin reached max
    Note over O: Origin has not received /fast request
    G->>G: Pending acquire 600 ms
    G->>O: H1 GET /fast when connection available
    O-->>G: 200 after 20 ms handler
    G-->>E: H2 :status=200 + DATA
    E-->>B: H3 :status=200 + DATA
```

The client sees `h3`, yet the source of delay is the **gateway's HTTP/1.1 upstream pool**. Raising browser QUIC MAX_STREAMS **does not directly solve** the gateway lacking an H1 connection to the origin.

### 24.2. Backpressure Between Hops

An L7 proxy reading an upstream body and writing downstream to a client can experience:

- Upstream reads faster than downstream writes.
- Downstream client reads the body very slowly.
- H2/QUIC flow-control windows not expanding fast enough.
- Memory buffer accumulation if the proxy is unbounded.
- Streaming upload requests waiting for an upstream connection slot.

A healthy proxy must have **bounded buffering, streaming/backpressure, and cancellation** by design. Converting h3↔h2↔h1 must preserve HTTP framing semantics.

### 24.3. Route Affinity and Connection Stickiness

If one H2 upstream connection from the CDN is pinned to a single gateway instance, multiple streams may pile onto that instance. Request-level L7 load balancing can help distribute load, though it is not guaranteed if policy routing/sticky sessions are enforced.

Do not conclude that a pool of 20 total connections automatically distributes evenly across 20 backends.

## 25. Cache and Connection Pool: Fewer Requests Differs from More Connections

HTTP caching affects how often upstream must be called, thereby reducing connection pool pressure.

```mermaid
sequenceDiagram
    participant C as Browser
    participant E as CDN Cache
    participant O as Origin

    C->>E: GET /v1/products/42
    alt Fresh cache HIT
        E-->>C: 200 + cached body
        Note over O: No upstream pool acquire needed for this request
    else Cache MISS
        E->>O: Acquire upstream connection and GET /v1/products/42
        O-->>E: 200 + representation
        E-->>C: 200 + body
    end
```

### 25.1. Conditional GET and ETag

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "product42-v7"
Accept-Language: vi

```

If unchanged:

```http
HTTP/1.1 304 Not Modified
ETag: "product42-v7"
Vary: Accept-Language

```

`304` **has no response body**. A cache with a valid stored representation can reuse it, reducing bytes transferred and connection/stream hold time in some workloads. However, a conditional GET **is still an HTTP request** that may require an upstream lease if the cache cannot serve locally.

### 25.2. A Cache HIT Does Not Grant More Connections

Caching reduces upstream workload; it **does not change** `maxConnTotal`, `SETTINGS_MAX_CONCURRENT_STREAMS`, `MAX_STREAMS`, TCP congestion windows, or QUIC MAX_DATA. Do not call HPACK/QPACK dynamic tables "response caches": they only compress header fields.

### 25.3. Private Data Requires Proper Cache Policy

- `Cache-Control: private` restricts shared caches from reusing private responses.
- `Cache-Control: no-store` directs not storing per HTTP caching semantics.
- `Cache-Control: no-cache` may allow storage but requires revalidation before reuse.
- `Vary: Accept-Language` distinguishes cached variants when the representation varies by language.
- Authenticated/private endpoints should not be cached publicly at will just to "reduce connection pool load".

## 26. Redirects Can Switch to a Different Route and Pool

A response can return:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://files.example.test/reports/42
Content-Length: 0

```

If the HTTP client follows the redirect:

1. The initial request to `api.example.test` uses its corresponding pool/route.
2. The client receives `308 Location` and determines method/body semantics.
3. A **new HTTP request** to `files.example.test` may need a different route, DNS, connection/ALPN.
4. Acquire/connect/TLS queueing may occur at the new destination.
5. Authorization/cookie scope and redirect count/deadlines must be protected.

**`307` and `308` preserve method/body** when followed automatically; `303` typically switches to GET except HEAD; `301`/`302` have historical behavior with certain POSTs. Do not treat a redirect chain as a single request when accounting for total connection/resource consumption.

### 26.1. Why Can Redirects Cause Timeouts?

An HTTP client has per-route=5 for route A, while route B is full. A request redirected to route B may have to wait for a new acquire even though route A still has free slots. If you only check the log saying "first GET was fast", you will miss the second request.

### 26.2. Alt-Svc Differs from HTTP Redirect

`Alt-Svc: h3=":443"; ma=3600` advertises an alternative service for the **same origin**; the client can choose a QUIC/H3 connection per policy. It does not generate a `3xx` response, does not change the target URL, and does not guarantee the current request uses H3.

H3 and H2 pools can coexist during probing/fallback phases; **count connections by transport/version**, rather than merging them into one TCP pool.

## 27. Content Negotiation and Body Size Affect Lease Hold Time

Two requests to the same URL with different `Accept`/`Accept-Language` headers can receive vastly different response sizes:

```text
Request A:
  GET /v1/reports/7
  Accept: application/pdf
  Accept-Language: vi

Request B:
  GET /v1/reports/7
  Accept: application/json
  Accept-Language: en
```

If A returns a 200 MB PDF and B returns 2 KB JSON:

- In HTTP/1.1, the connection returning the PDF may be held until the body finishes/closes.
- In H2/H3 on separate streams, B can complete earlier than A while still sharing the connection flow/congestion budget.
- A cache with proper `Vary` can avoid a network request for a stored representation.
- `Content-Encoding: gzip`/`br` can shrink body bytes, indirectly reducing resource hold time.
- HPACK/QPACK compress **headers**, not the application body.
- `Content-Type: application/pdf` is a media type; it does not determine connection-pool grouping.

**Do not grow the pool just because responses are large** when switching to streaming, pagination, range requests, or appropriate compression can better solve the actual requirement.

## 28. HTTP Statuses Are Not Pool Events

A common mistake is seeing a request fail and assigning a generic HTTP code, even though the request **was never sent**.

| Phenomenon | Is there a real HTTP response? | How to classify |
| --- | --- | --- |
| Acquire timeout before send | **Not necessarily** | Client-side pool/resource error |
| DNS lookup failure | **No** | Name resolution error |
| TCP connect refused/timeout | **No** | Network/connect error |
| TLS certificate/ALPN failure | **No** | TLS handshake error |
| H2 stream limit queue | **Not yet** for the queued request | Client/peer stream capacity |
| QUIC MAX_STREAMS blocked | **Not yet** for the unopened stream | Transport stream-initiation budget |
| HTTP `429 Too Many Requests` | **Yes** | Rate-limit policy response |
| HTTP `503 Service Unavailable` | **Yes** | Server/gateway temporarily unavailable |
| HTTP `504 Gateway Timeout` | **Yes** if sent by gateway | Upstream timeout response |
| HTTP `502 Bad Gateway` | **Yes** if sent by gateway | Upstream failure response |
| HTTP `421 Misdirected Request` | **Yes** | Unsuitable authority/connection routing |
| H2 `RST_STREAM` | Not inherently | Stream reset/protocol signal |
| H3 QUIC `CONNECTION_CLOSE` | Not inherently | Transport connection close |
| HTTP `200` with truncated body | Has status, **incomplete response** | Transfer failure |

### 28.1. Status 0 Is Not a Standard HTTP Status

An SDK using `status=0` to indicate a network failure is an **application convention**, not a standard HTTP status code. Do not lump it into server `5xx` statistics without separate labeling.

### 28.2. H2 GOAWAY and Idle Close

A pooled H2 connection may receive **`GOAWAY`** when the server drains, or be closed due to network/idle policy. The library must avoid assigning new requests to a connection that no longer accepts streams; sometimes it must open another connection and properly classify requests that were or were not processed.

That is a lifecycle/protocol issue, not HTTP `503` by default.

### 28.3. HTTP Success Requires a Complete Body

A response with headers `:status=200` whose stream resets before receiving the full body **is not a complete transfer**. Check HTTP/2 END_STREAM or H3 QUIC FIN, Content-Length if present, and application checksums/integrity. Do not release/cancel and record the whole operation as successful solely based on status.

## 29. Retries: Distinguish Before and After the Request Is Sent

### 29.1. Pool Acquire Timeout Before Network Send

```mermaid
sequenceDiagram
    participant A as Application
    participant P as HTTP Client Pool
    participant O as Origin

    A->>P: POST /v1/orders, waiting to acquire
    Note over P: No slot; request not sent
    P-->>A: Acquire timeout
    Note over O: Has not received POST from this attempt
```

If **verified** that the request was definitely not sent, you may consider re-enqueueing under retry/admission policy. However, avoid unbounded backlogs and ensure the library timeout genuinely occurred **before the send step**.

### 29.2. Response Lost After Origin Commit

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Order Service
    participant D as Database

    C->>G: POST /v1/orders
    G->>O: Forward POST
    O->>D: COMMIT order #123
    D-->>O: Committed
    Note over C,G: Stale/reset pooled connection or network drop before response
    O-->>G: HTTP 201 Created + Location
    Note over C: Uncertain whether the order was created
```

The client not receiving `201` **does not prove** the origin did not commit. Blindly retrying `POST` can create duplicate orders.

### 29.3. Method Semantics

| Method | Basic semantics | Retry considerations |
| --- | --- | --- |
| `GET`/`HEAD` | Safe, idempotent | Usually safely retryable with bounds if endpoint honors semantics |
| `PUT` | Idempotent per intended effect | Consider `If-Match`/ETag and side effects |
| `DELETE` | Idempotent per intended effect | Subsequent status results may differ |
| `POST` | Not idempotent by default | Server-backed idempotency key/reconciliation |
| `PATCH` | Not idempotent by default | Depends on patch format and business contract |

### 29.4. Idempotency-Key

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: create-order-req-001

{"productId":42,"quantity":1}
```

An API may implement `Idempotency-Key` to identify the same operation across retries. **The header by itself does not guarantee** exactly-once processing: the server must bind the key to the payload, store state/output, and handle concurrent duplicates.

### 29.5. Retry Amplification

If the client retries 3 times, the gateway retries 3 times, and the service adapter retries 3 times, the workload can be amplified, further saturating connection pools and building queues. Choose a single responsible retry layer, max attempts, backoff/jitter, and a **total deadline**.

**Increasing the pool limit while leaving a retry storm unchecked can worsen overload.**

## 30. Observability: Look at Queue, Connection, and Stream Together

A useful dashboard does not just plot "number of connections" — it should distinguish:

| Metric group | What to observe | Purpose |
| --- | --- | --- |
| Client admission | active requests, queued tasks, rejected tasks | Was it blocked before the library? |
| Pool route/total | max, leased, available/idle, pending acquire | Is the pool exhausted, and on which route? |
| Acquisition | p50/p95/p99 acquire latency, timeouts | How long do requests wait for a slot? |
| Connect/TLS/QUIC | new connection count, handshake latency/errors | Paying setup cost or reusing? |
| Reuse/eviction | reuse hits, idle closes, TTL expiry, stale failures | Are long-lived connections effective? |
| HTTP version | actual H1/H2/H3 per hop | Is multiplexing really happening? |
| H2 streams | active streams, SETTINGS limit, queue wait | Running short on stream slots? |
| H2 DATA | stream/connection flow windows | Is DATA blocked by flow control? |
| H3 QUIC | MAX_STREAMS/MAX_DATA/RTT/loss | Blocked by stream credits or network? |
| Gateway | upstream pool wait, cache status, route | Who generated the response, did it reach origin? |
| Origin | handler queue, DB pool wait, SQL duration | Slow backend processing or never received? |
| HTTP response | status, body complete, retries | Genuine success or partial? |
| Capacity | CPU, memory, file descriptors | Is a large pool consuming too many resources? |

### 30.1. An Easy-to-Read Sample Trace

```text
All timestamps illustrative:

Client:
  t=0      task created
  t=10     app admission permit
  t=10     pool acquire started
  t=610    pool acquire succeeded
  t=615    HTTP GET HEADERS sent
  t=640    response headers received
  t=645    response body complete
  t=646    lease released

Gateway:
  t=617    request received
  t=625    upstream response ready
  t=640    response forwarded

Origin:
  t=620    handler started
  t=630    handler completed
```

Supported conclusion: the request spent roughly **600 ms in pool acquire**, while the origin handler only took about 10 ms. Check per-route active/idle/pending metrics, body leaks, and long-lived requests before tuning the controller.

### 30.2. A Trace for Stream Limits

```text
H2 connection:
  Peer SETTINGS_MAX_CONCURRENT_STREAMS = 2

t=0      stream 1 GET /events active
t=1      stream 3 GET /download active
t=2      request /fast created
t=600    stream 3 ends
t=605    request /fast assigned stream 5
t=610    HEADERS sent
t=630    response complete
```

It is not a lack of a new TCP socket. The client may be waiting for **stream capacity** on one H2 connection, or opting not to open another connection. To draw the right conclusion, inspect the client connection manager logs.

### 30.3. Do Not Misread Dashboard Terminology

One library might label leased sockets as "active connections", while another counts **active network channels** or **active streams**. Know the metric definition before comparing two libraries. An H2 pool showing 1 active connection but 100 active request streams is normal if the peer and configuration permit it.

## 31. curl and DevTools: Practically Verifying Protocol and Connection Reuse

### 31.1. Check the Build

```bash
curl --version
```

Not every `curl` build supports HTTP2/HTTP3/QUIC. Check supported features first; an unsupported-feature error from the tool **does not prove** the server lacks H3.

### 31.2. Observe Each Version

```bash
# Replace illustrative hostname with a real endpoint authorized for testing.

curl --verbose --http1.1 \
  'https://api.example.test/v1/products/42'

curl --verbose --http2 \
  'https://api.example.test/v1/products/42'

# Only if curl has HTTP/3/QUIC support:
curl --verbose --http3 \
  'https://api.example.test/v1/products/42'
```

Usage:

```bash
curl --silent --show-error --output /dev/null \
  --write-out 'http=%{http_version} status=%{http_code} dns=%{time_namelookup} connect=%{time_connect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  --http2 \
  'https://api.example.test/v1/products/42'
```

Actual version **belongs only to the curl → endpoint hop of the transfer**, and does not automatically reveal upstream gateway→origin hops.

### 31.3. Observe Reuse Across Multiple URLs

```bash
curl --verbose --http1.1 \
  'https://api.example.test/v1/products/42' \
  'https://api.example.test/v1/products/43'
```

A single curl invocation with multiple URLs can reuse a connection if still valid; verbose output may indicate reuse. However:

- This is not evidence of HTTP/1.1 **pipelining**.
- You cannot infer how many pending leases exist from a single simple curl command.
- Redirecting to another host, `Connection: close`, or transport errors can change the connection.
- Verifying pool saturation requires a client/load harness with concurrency and metrics.

### 31.4. Send Concurrently If curl Supports It

```bash
curl --parallel --parallel-max 4 --http2 \
  --output /dev/null 'https://api.example.test/v1/products/41' \
  --output /dev/null 'https://api.example.test/v1/products/42' \
  --output /dev/null 'https://api.example.test/v1/products/43'
```

The command performs concurrent transfers via the tool, which **does not guarantee** all share the same H2 TCP connection; inspect verbose/trace output and server logs to verify stream/connection mapping.

### 31.5. Browser DevTools

The Network panel typically shows:

- Protocol: `h2`, `h3`, `http/1.1`.
- Queued/Stalled: may reflect client scheduler, pool slots, request prioritization, or other causes.
- Connection/TLS timing: connection creation cost when applicable.
- TTFB and Content Download.
- Cache/Service Worker source.
- Request initiator/redirect chain.

**DevTools "Stalled" does not by itself prove "the pool is full".** Correlate with client metrics/logs and server traces.

## 32. A Repeatable Java Lab

The lab uses the local **Java 17 JDK HttpServer** to create two endpoints:

- `/slow`: simulates 800 ms processing.
- `/fast`: simulates 20 ms processing.

It helps distinguish **client application concurrency**, **server worker queue**, and **connection reuse**. **It is not an H2/H3 server** and does not demonstrate TCP loss/HOL.

### 32.1. Local HTTP/1.1 Server

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.Executors;

public final class PoolLabServer {
    private static void serve(HttpExchange ex, long delayMs)
            throws IOException {
        try {
            if (!"GET".equals(ex.getRequestMethod())) {
                ex.getResponseHeaders().set("Allow", "GET");
                ex.sendResponseHeaders(405, -1);
                return;
            }

            try {
                Thread.sleep(delayMs);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                ex.sendResponseHeaders(503, -1);
                return;
            }

            byte[] data = ("{\"delayMs\":" + delayMs + "}")
                .getBytes(StandardCharsets.UTF_8);

            ex.getResponseHeaders().set(
                "Content-Type", "application/json");
            ex.getResponseHeaders().set(
                "Cache-Control", "no-store");

            ex.sendResponseHeaders(200, data.length);
            try (OutputStream output = ex.getResponseBody()) {
                output.write(data);
            }
        } finally {
            ex.close();
        }
    }

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8080), 0);

        server.createContext("/slow", ex -> serve(ex, 800));
        server.createContext("/fast", ex -> serve(ex, 20));
        server.setExecutor(Executors.newFixedThreadPool(8));
        server.start();

        System.out.println("Lab: http://127.0.0.1:8080");
    }
}
```

Compile/run inside a **lab directory created by the learner**, not performed as a worker task:

```bash
javac --add-modules jdk.httpserver PoolLabServer.java
java --add-modules jdk.httpserver PoolLabServer
```

### 32.2. Sequential Check from curl

```bash
curl --verbose --http1.1 \
  'http://127.0.0.1:8080/slow' \
  'http://127.0.0.1:8080/fast'
```

If curl processes URLs sequentially and reuses the TCP connection, the `/fast` request may only be sent after the `/slow` response. This is **client sequential behavior**, not automatically pipelining HOL.

### 32.3. Try Concurrent Requests

```bash
curl --parallel --parallel-max 2 --http1.1 \
  --output /dev/null 'http://127.0.0.1:8080/slow' \
  --output /dev/null 'http://127.0.0.1:8080/fast'
```

The client can use **two H1 TCP connections**, and `/fast` can complete earlier. To verify real pooling, confirm connection counts via logs/metrics. The JDK local server does not have HTTP/2's `SETTINGS_MAX_CONCURRENT_STREAMS`.

### 32.4. Suggested Experiments with the Apache HC5 Pool

Starting from `ApacheClassicPoolDemo`:

1. Set `maxConnPerRoute=1`, create multiple tasks calling `/slow` and `/fast` on the same route.
2. Observe leased/pending counts and acquire duration.
3. Set `maxConnPerRoute=2`, measure request concurrency again.
4. Intentionally read the response body slowly; observe the lease.
5. Call `close/consume` properly, observe pending drop.
6. Set `ConnectionRequestTimeout` lower than queue wait, observe client-side failures **with no HTTP response**.
7. Keep the server worker pool wide enough not to conflate it with backend queueing.
8. Do not use this benchmark as a production default: it carries overhead/scheduling/lab bias.

## 33. Step-by-Step Troubleshooting Checklist

1. **Confirm client/library version** and the actual pool API in use.
2. **Check the actual protocol**: H1, H2, or H3 on each hop?
3. **Identify which queue**: application queue, pool pending, stream queue, proxy upstream queue, or DB pool?
4. **Read max total/per-route** and the corresponding active/leased/available/pending values.
5. **Check body lifecycle**: are streams abandoned without being consumed/closed/cancelled?
6. **Inspect long-lived requests**: how long do SSE, downloads, and streaming hold slots?
7. **Separate acquire/connect/TLS/response/total deadlines**.
8. **Check connection reuse/idle close/TTL**: stale sockets, GOAWAY, reconnect rate.
9. **Check H2 SETTINGS/QUIC stream credits** if multiplexing is used.
10. **Check TCP/QUIC flow/congestion** if response bodies are slow despite available slots.
11. **Check proxies/LBs**: independent frontend and upstream pools, L4/L7 routing.
12. **Check cache**: HIT/MISS, `ETag`/`304`, `Vary`; did the request reach the origin?
13. **Check redirects**: new request to another route/authority, credential scope.
14. **Separate HTTP status from network errors** and verify body completion.
15. **Reconcile POST/PATCH** if it could have committed before the response error.
16. **Measure after changes**: throughput, p50/p95/p99, pending, errors, memory, server saturation.

### 33.1. Symptom → Hypothesis Table

| Symptom | Hypothesis to check | What not to conclude immediately |
| --- | --- | --- |
| High pending acquire, per-route leased=max | Pool route saturated | Server SQL is slow |
| High pending, total=max while individual routes < max | Global pool limit | Only one route is broken |
| Pool has idle sockets yet many new connects | Stale/TTL/route mismatch/validation | Keep-alive is always disabled |
| H1 body unclosed, pool out of slots | Resource lifecycle leak | Server returned `429` |
| H2 one socket, many requests running | Stream multiplexing | Pool only has concurrency=1 |
| H2 streams queueing | SETTINGS limit/client policy | TCP connect timeout |
| H3 stream not yet open | QUIC MAX_STREAMS/client policy | MAX_DATA is definitely exhausted |
| H3 stream open, data stalled | QUIC flow/congestion/QPACK/app | Pool max total is definitely wrong |
| Gateway generates `504` | Upstream timeout | Client connection acquire timeout |
| Browser h3, origin h1 | Per-hop version conversion | One side is reporting falsely |
| Growing pool increases p99 | Downstream contention/overload | Always need to increase further |
| POST response lost | Business outcome uncertain | Allowed to retry unconditionally |

## 34. Common Misconceptions

- **"A connection pool is an HTTP session pool."** False. A socket/QUIC connection is not a user session.
- **"One connection holds only one HTTP request in every version."** False. H2/H3 have streams.
- **"An H2 connection with 100 streams means 100 TCP sockets."** False.
- **"Pool max total and per-route are the same limit."** False. Either can block independently.
- **"Per-route is always the same as per-origin in every library."** False. Route grouping depends on library/proxy/tunnel.
- **"Per-route=10 means 10 requests/second."** False. It is the manager's connection count limit.
- **"Pool=10 always means at most 10 requests running."** Not true with H2/H3 multiplexing.
- **"Having an idle connection guarantees the client reuses it."** False. Route, TLS, idle state, and policy decide.
- **"Increasing connectTimeout reduces acquire queueing."** False. Two different stages.
- **"Acquire timeout produces HTTP 504 from the origin."** No. No network request may have been made.
- **"Receiving HTTP `200` means the lease is released."** False. The body may not be consumed/closed yet.
- **"Closing the body early always keeps the socket reusable."** False. An H1 connection may have to be closed.
- **"HTTP/1.1 keep-alive is pipelining."** False. Sequential reuse is not pipelining.
- **"Java sendAsync(HTTP_1_1) definitely uses pipelining."** False. It may use multiple TCP connections.
- **"HTTP/2 MAX_CONCURRENT_STREAMS is max TCP connections."** False. It limits streams.
- **"HTTP/2 WINDOW_UPDATE grants additional connection slots."** False. It grants DATA byte credit.
- **"HTTP/3 uses H2 SETTINGS_MAX_CONCURRENT_STREAMS."** False. QUIC uses MAX_STREAMS and client policy.
- **"QUIC MAX_STREAMS is just the count of currently active streams."** False. It is stream-initiation credits that can increase.
- **"H3 has no flow control because it runs over UDP."** False. QUIC has MAX_DATA/MAX_STREAM_DATA.
- **"Each HTTP/3 request is one UDP socket."** False. Multiple streams share a QUIC connection.
- **"A pooled connection lives forever even if the LB changes DNS/timeouts."** False. TTL/idle/stale/routing affect it.
- **"Growing the pool indefinitely always increases throughput."** False. It can overload the backend.
- **"DB pool=8 means HTTP pool must be 8."** No 1:1 rule exists; workload and usage must be considered.
- **"The HTTP version the client sees is the version the origin uses."** False when an L7 proxy/CDN is present.
- **"A cache HIT means the origin receives a GET."** False. Upstream can be skipped.
- **"Alt-Svc changes the URL like a 308 redirect."** False. Alternative service keeps the target origin.
- **"Redirecting to a new host definitely still uses the same pool route."** False.
- **"Content-Encoding gzip makes HPACK/QPACK compress the body."** False. Different mechanisms.
- **"Stalled in DevTools proves the pool is definitely full."** Insufficient evidence.
- **"HTTP 429 is a connection-pool frame."** False. It is an HTTP rate-limit status.
- **"TLS handshake failure always returns HTTP 500."** False. There may be no HTTP response.
- **"HTTP `200` headers mean the body downloaded successfully."** False. It can be truncated.
- **"A pool acquire timeout means POST never committed in all cases."** False; you must know which attempt/stage timed out.
- **"Idempotency-Key guarantees exactly-once even if the server implements nothing."** False.
- **"Adding retries at every layer makes the system stronger."** False. Retry amplification can overload pools/backends.

## 35. Self-Check Scenarios

**Scenario A.** An H1 client pool has max per-route=5; 5 streaming GETs are incomplete and a sixth GET arrives. What might it have to wait for?

**Scenario B.** An HTTP/2 client has one TCP connection with 10 active requests across 10 streams. Does this violate pool size=1?

**Scenario C.** Pool max total=20, per-route=8. Route A already has 8 connections while total is only 13. Why might the next Route A request still wait?

**Scenario D.** Pool max total=20, route A=6, B=7, C=7. Route D requests a new connection; per-route D still has capacity. Why might it still wait?

**Scenario E.** Does Java 17 `HttpClient.Builder` have a `setMaxConnPerRoute(8)` public API?

**Scenario F.** `HttpClient.Version.HTTP_2` is configured, yet `response.version()` prints HTTP_1_1. What did the request actually use on the Java hop?

**Scenario G.** A task waits 900 ms for a pool lease and then the origin takes 20 ms. Where should you look for the bottleneck first?

**Scenario H.** `ConnectionRequestTimeout` expires before HTTP HEADERS are sent. Must the origin necessarily have returned HTTP `504`?

**Scenario I.** A client only reads status `200` on an 80 MB H1 response body and abandons the body. Why might subsequent requests slow down?

**Scenario J.** If an H1 response body is closed before EOF, is the socket guaranteed to stay reusable?

**Scenario K.** An H2 server advertises `MAX_CONCURRENT_STREAMS=2`, two streams are active, and the client wants to open a third request. Will sending more `WINDOW_UPDATE` solve the lack of a stream slot?

**Scenario L.** An H2 stream slot is available, but the connection DATA window=0. Can the request immediately receive response DATA?

**Scenario M.** QUIC MAX_STREAMS bidi quota is exhausted, while plenty of MAX_DATA remains. Will increasing MAX_DATA allow opening a new stream?

**Scenario N.** An H3 QUIC connection has streams 0/4/8. Does that mean the client used three UDP sockets?

**Scenario O.** Browser speaks h3 to CDN, CDN speaks h2 to gateway, gateway speaks h1 to origin. Does the origin logging HTTP/1.1 refute the browser using h3?

**Scenario P.** An API's DNS A record changes IP, while a pooled TCP connection remains active. Does the client immediately switch to the new IP?

**Scenario Q.** An L4 load balancer distributes per connection; one H2 connection carries very many streams. Is it possible for many requests to concentrate on one backend?

**Scenario R.** `Connection: close` from an H1 peer after a response. Must the client return the old socket to the idle reusable pool?

**Scenario S.** An H2 server sends GOAWAY during shutdown. Do all active requests necessarily receive HTTP `503`?

**Scenario T.** HTTP `429` appears when the client increases concurrency. Can we conclude pool max total was exceeded and automatically caused 429?

**Scenario U.** A CDN cache HIT returns `200`. Must an upstream origin connection be acquired for that request?

**Scenario V.** Origin returns `304 Not Modified` for a conditional GET. Does `304` have a body, and what does it reduce?

**Scenario W.** A `308` redirect points to another hostname. Might the new request have to wait on another route's pool?

**Scenario X.** `GET /reports` returns a 100 MB PDF, `GET /products` returns 2 KB JSON. How does body size impact an H1 lease and H2 streams?

**Scenario Y.** An application has an 8-permit semaphore but spawns 100,000 tasks waiting on the semaphore. Is the queue truly bounded?

**Scenario Z.** Origin DB pool has only 8 connections; the client increases HTTP pool from 20 to 200. Is p99 guaranteed to drop?

**Scenario AA.** Client `POST /orders` was sent; origin committed, yet the response did not arrive. What risk does an immediate retry carry?

**Scenario AB.** Apache HC5 configured max total=30/per-route=8. Metrics show total leased=19, route A leased=8. Which limit should be examined?

**Scenario AC.** Browser DevTools shows "Stalled", yet server logs show no request. Could this be client-side queueing? What metrics are needed?

**Scenario AD.** An H2 connection is slow due to TCP segment loss; is increasing per-route connections guaranteed to solve everything completely?

**Scenario AE.** Client sees HTTP `200` headers, then the stream resets before body completion. Should the download be recorded as successful?

**Scenario AF.** An H3 client has opened a QUIC request stream, yet the QPACK field section cannot be decoded because a dynamic entry has not arrived. Is this a connection pool limit or another cause?

### Suggested Answers

1. **A:** Waits for a connection lease/per-route capacity; long-lived streams are holding the H1 connections.
2. **B:** No. HTTP/2 multiplexes multiple streams over one TCP connection.
3. **C:** Route A has reached its per-route limit even though total still has slots.
4. **D:** Global max total=20 is full, even though route D still has per-route capacity.
5. **E:** No. JDK 17 HttpClient's public Builder lacks that setter; another client or wrapper is needed.
6. **F:** HTTP/1.1 on the Java client hop.
7. **G:** Pool acquisition/route saturation, body leaks, or client queueing.
8. **H:** No. The request may not have gone over the network, with no HTTP response from the origin.
9. **I:** Lease/body is incomplete so the connection may not be reusable; pending queue grows.
10. **J:** No. Closing early may force closing the socket rather than reusing it.
11. **K:** No. WINDOW_UPDATE increases DATA credit; stream slots follow the SETTINGS limit.
12. **L:** No. DATA is blocked by flow control despite an available stream slot.
13. **M:** No. Only MAX_STREAMS grants stream-initiation credits.
14. **N:** No. All streams share one QUIC connection/UDP path.
15. **O:** No. HTTP version is per hop.
16. **P:** Not necessarily. Pooled connections to the old IP can continue until closed/evicted.
17. **Q:** Yes. L4 connection affinity can funnel many H2 streams to that backend.
18. **R:** No. The peer wants to close, not reuse that socket.
19. **S:** No. GOAWAY is for draining/lifecycle and does not automatically generate `503` for all streams.
20. **T:** No. `429` is an HTTP rate-limit response, not a pool frame.
21. **U:** No. A cache HIT can skip the upstream request.
22. **V:** `304` has no body; it reduces representation bytes that must be retransmitted during revalidation.
23. **W:** Yes. A redirect creates a new request to a different route/authority.
24. **X:** An H1 lease may be held until body end; H2 has separate streams yet shares flow/congestion resources.
25. **Y:** Not yet. A semaphore bounds permits, not the number of waiting tasks; a bounded queue is required.
26. **Z:** No. It can shift the bottleneck to the DB/worker pool and raise p99.
27. **AA:** May create duplicate orders; an idempotency key/state reconciliation is needed.
28. **AB:** Per-route A=8 is saturated even though total has headroom; check pending/lease duration.
29. **AC:** Yes. Check application queue, client pool pending, and stream/connection acquire timestamps.
30. **AD:** Not guaranteed. Can increase network and resource overhead; measure TCP loss, RTT, throughput, and p99.
31. **AE:** No. HTTP status does not prove a complete body; verify framing/length/integrity.
32. **AF:** QPACK dynamic-table dependency blocking; not inherently a pool lease or MAX_STREAMS limit.

---

**Remember:** **Connection pools manage and reuse connections; library parallelism limits can lie at application tasks, per-route/total connections, pending acquire queues, or HTTP/2/3 stream credits.** In **HTTP/1.1**, typical clients need one connection per active request (without pipelining); in **HTTP/2**, multiple HTTP streams share one TCP/TLS connection with `SETTINGS_MAX_CONCURRENT_STREAMS` and flow control; in **HTTP/3**, multiple QUIC streams share one QUIC connection with `MAX_STREAMS`/`MAX_DATA`/`MAX_STREAM_DATA`. **Do not treat pool size as a universal request concurrency figure across all protocols.** Always measure **queued/acquire/connect/send/response/body complete/release** and verify actual protocols **per hop**; read/close bodies properly, bound queues/retries, and preserve cache/redirect/auth semantics. **An acquire timeout before sending does not mean the server returned an HTTP error**, and **a lost POST response after the origin committed** requires idempotency/reconciliation before retrying.
