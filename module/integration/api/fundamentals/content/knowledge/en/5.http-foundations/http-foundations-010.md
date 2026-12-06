# Connection Reuse, Multiplexing, and Connection Resource Limits

## 1. Why Does Connection Management Affect the API Contract?

In the **INTEGRATION_API_FUNDAMENTALS** module, an API is designed as a **communication contract between systems**: specifying how requests are sent, responses received, data exchanged, and errors handled. Alongside HTTP methods, URIs, headers, and bodies, an API's effectiveness also depends on how systems **establish, reuse, share, and bound network connections**.

Suppose a sales service needs to call `Inventory API` to check stock for each product. If every request opens a fresh connection, TCP setup—and usually TLS handshakes—repeat over and over. Reusing connections can lower that cost. When requests must run concurrently, HTTP/1.1 and HTTP/2 use different mechanisms. If too many connections or streams are opened, client, gateway, and server all risk resource exhaustion.

Three core questions:

1. **Connection reuse / persistence**: Can multiple requests be sent over an already established connection?
2. **Multiplexing**: Can multiple concurrent requests/responses share a single connection?
3. **Connection resource limits**: How many connections can each party open, how many active requests/streams are allowed, how long to wait, and when to close?

| Concept | Meaning | Potential Benefit | Risk If Mismanaged |
| --- | --- | --- | --- |
| **Connection reuse** | Sequential or concurrent requests reuse an existing connection, depending on HTTP version | Lowers setup latency, TLS handshakes, and system load | Holding too many idle connections; using already-closed connections |
| **Multiplexing** | Multiple request/response streams share one connection | Increases concurrency without opening a separate connection per request | Too many streams, flow-control stalls, bandwidth contention |
| **Connection/stream limits** | Bounds on sockets, streams, queues, memory, and lifetimes | Protects client, gateway, and upstream from overload | Limits too low cause queueing; too high cause resource exhaustion |

**Point to remember:** "A reused connection" is not the same as "multiple requests multiplexed"; nor does "many connections" guarantee high throughput if the server, database, or network is already saturated.

## 2. Which Layers Make Up an HTTP Connection?

An API call passes through several steps. With HTTP/1.1 or HTTP/2 over TLS/TCP:

~~~text
Client                                         API server
  |-- DNS lookup (if needed) ----------------->|
  |-- TCP setup ------------------------------>|
  |<------------------------- TCP complete ----|
  |-- TLS handshake (if HTTPS) --------------->|
  |<--------------------------- TLS complete --|
  |-- HTTP request --------------------------->|
  |<--------------------------- HTTP response -|
  |-- Next request on existing connection ---->|
  |<--------------------------- Response ------|
~~~

DNS, TCP handshake, TLS handshake, HTTP request, and business processing represent **distinct costs**. DNS cost can be reduced via caching; TLS supports session resumption depending on circumstances; connection reuse avoids re-establishing connections on every request while a connection remains usable.

**HTTPS** is HTTP protected by TLS, whereas the HTTP version determines how requests travel inside that connection:

- **HTTP/1.1** typically runs over a TCP connection that can be reused sequentially across requests over time.
- **HTTP/2** typically uses a TLS-encrypted TCP connection in HTTPS deployments; one connection can carry multiple concurrent HTTP **streams**.
- **HTTP/3** runs over **QUIC** on UDP, integrating TLS 1.3 security and multiplexing QUIC streams.

In real systems with **load balancers, proxies, and API gateways**, each hop may use separate connections and protocol versions:

~~~mermaid
flowchart LR
    C["Client"] -->|"HTTP/2 + TLS"| G["API Gateway"]
    G -->|"HTTP/1.1 + TLS"| A["Order API"]
    A -->|"HTTP/2 / gRPC"| I["Inventory Service"]
~~~

The client using HTTP/2 **does not guarantee** every backend hop uses HTTP/2. A gateway may receive many streams from clients while needing **multiple upstream HTTP/1.1 connections**, turning the gateway's upstream pool limit into a bottleneck.

## 3. HTTP/1.1: Persistent Connections and Connection Reuse

### 3.1. Keep-Alive in HTTP/1.1

HTTP/1.1 supports **persistent connections** by default: after one request–response pair, the connection can usually be reused for the next request unless protocol rules or either party requests closure. Example:

~~~http
GET /v1/products/BOOK-42 HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 33

{"sku":"BOOK-42","available":120}
~~~

Once the client finishes reading this full response, it can send another request over the same open connection. The presence of `Content-Length` or valid message framing lets the client determine **where the body ends**; if a client fails to consume or properly close the body, some libraries cannot safely reuse the connection.

In HTTP/1.1, a party can send:

~~~http
Connection: close
~~~

to signal that the connection will not be reused after the current exchange. The `Keep-Alive` header is sometimes used to convey hints such as timeouts; **it is not an absolute guarantee** that the server will hold the connection open until that exact instant.

**Do not confuse three similarly named mechanisms:**

| Term | Function | Scope |
| --- | --- | --- |
| **HTTP persistent connection / keep-alive** | Reuses a connection to send more requests | How the HTTP application manages connections |
| **TCP keepalive** | TCP-level probes detecting dead connections after idle periods | Operating system and TCP stack |
| **HTTP/2 PING** | Checks whether an HTTP/2 connection still responds at the protocol level | HTTP/2 connections; use sparingly |

These mechanisms **do not replace** per-request timeouts, and PINGs must not be sent so aggressively that they add load or trigger disconnects.

### 3.2. Limits Under Concurrent Requests

HTTP/1.1 transmits messages as a byte sequence over a TCP connection. **HTTP pipelining** once allowed sending multiple requests before receiving responses, yet responses had to return in order; it saw little adoption due to compatibility issues and **head-of-line blocking**.

Conceptual view:

~~~text
HTTP/1.1 on one connection:
Request A -> Response A
Request B -> Response B
Request C -> Response C

To run concurrently without waiting on ordered responses:
multiple HTTP/1.1 connections are usually kept in a connection pool.
~~~

One slow response A can block response B behind it on the same response stream. Consequently, HTTP/1.1 clients typically open **several parallel connections to an origin** instead of pipelining.

**Takeaway for HTTP/1.1:** connection reuse cuts setup costs, while real concurrency is usually achieved through **multiple connections**; connection counts must be bounded by a connection pool.

## 4. Connection Pools: Controlled Reuse

A **connection pool** is a mechanism where a client or gateway retains a set of reusable connections for the same target (or eligible target group), rather than opening a fresh connection for every request.

~~~mermaid
flowchart LR
    R1["Request A"] --> P["Connection Pool"]
    R2["Request B"] --> P
    R3["Request C"] --> P
    P --> C1["TCP/TLS connection 1"]
    P --> C2["TCP/TLS connection 2"]
    P --> C3["TCP/TLS connection 3"]
    C1 --> S["API Server"]
    C2 --> S
    C3 --> S
~~~

Pools may hold **active connections** and **idle connections**, depending on the library and HTTP version. Not all pools behave identically: many HTTP/2 libraries maintain one or a few connections capable of carrying many concurrent streams.

### 4.1. Common Pool Limits

| Setting | What Does It Limit? | Too Low | Too High |
| --- | --- | --- | --- |
| **Max connections per origin/host** | Connections to one target or route | Requests wait for a connection | Wastes file descriptors, sockets, RAM, TLS handshakes |
| **Max idle connections** | Idle connections retained for reuse | Frequent reconnections | Holds idle resources too long |
| **Idle timeout** | How long an idle connection stays open | Frequent close/reopen churn | Keeps sockets that are no longer useful or were dropped by middleboxes |
| **Max connection lifetime** | Maximum age of a connection | Increases churn if too short | Old connections may outlive desired operational cycles |
| **Pending acquisition queue** | Requests allowed to wait for a connection/stream | Premature rejections or timeouts during bursts | Long queues, higher latency, memory bloat |
| **Connection acquisition timeout** | Max wait to obtain a pool slot | Gives up while capacity still exists | Waits too long, blowing caller deadlines |
| **Max concurrent requests** | In-flight operations allowed on client or server | Reduces throughput | Overloads CPU, DB, downstream |

Actual parameter names depend on the library; do not treat the names in this table as universal HTTP settings.

### 4.2. Why Must the Pool Be Shared?

If an application constructs a **new HTTP client per request**, each client creates its own pool; the result is zero reuse and poor control over total connections. Normally, maintain an **HTTP client/pool aligned with the application lifecycle**, shared across requests sharing connection policy, and close it cleanly on shutdown.

Conceptual example:

~~~text
Application startup:
  inventoryClient = HTTPClient(
    connection_pool = shared,
    max_connections_per_origin = configured_limit,
    idle_timeout = configured_timeout
  )

On business request:
  response = inventoryClient.GET("/v1/inventory/BOOK-42")
  consume/close response body properly

On shutdown:
  stop accepting new work
  let in-flight requests finish within a bound
  close pool and release connections
~~~

This is **pseudocode**, not a specific library's API. In practice, check your connection manager's semantics: whether pools are partitioned by origin, proxy, TLS identity, HTTP version, or tenant.

### 4.3. A Key Operational Principle

A pool is a **finite resource**. When all connections/streams are busy, new requests must **queue with a hard bound, be rejected, or shed cleanly**; never allow queues to grow unboundedly. Nor will an oversized pool fix anything if the backing data store can only serve a limited number of concurrent requests.

## 5. HTTP/2: Multiple Streams on One Connection

### 5.1. What Is Multiplexing?

HTTP/2 splits data into **frames** and attaches them to **streams** with distinct IDs. Multiple streams can run concurrently on one connection, and frames belonging to different streams can be **interleaved**.

~~~text
One HTTP/2 connection (illustrative):

Time --->
| Stream 1: HEADER | Stream 3: HEADER | Stream 1: DATA |
| Stream 5: HEADER | Stream 3: DATA   | Stream 5: DATA |
| Stream 1: DATA   | Stream 3: DATA   | Stream 5: DATA |

Client:
  Request A -- Stream 1 -- Response A
  Request B -- Stream 3 -- Response B
  Request C -- Stream 5 -- Response C
~~~

In HTTP/1.1, a slow response can block another response due to connection-level ordering. HTTP/2 gives each flow **its own lifecycle and frames**, so response B can keep progressing even while response A is delayed at the application layer.

**Multiplexing does not mean "unlimited concurrent requests"**: the server still has limits on streams, CPU, memory, network speed, databases, and downstream dependencies.

### 5.2. Typical Benefits

- **Reduces the need to open many connections** for concurrency compared to multi-connection HTTP/1.1 patterns.
- **Reduces repeated handshake costs**, reusing an already established connection across many streams.
- **Multiple responses progress concurrently**, without waiting for prior responses to finish like ordered pipelining.
- **HPACK header compression** avoids re-transmitting repeated headers across requests; configure appropriate size and memory bounds.

Do not assume HTTP/2 is always faster than HTTP/1.1. For a single small request on a fresh connection or a CPU-bound upstream, gains may be minimal. Performance must be measured under realistic workloads.

### 5.3. Concurrent Stream Limits

HTTP/2 defines **SETTINGS_MAX_CONCURRENT_STREAMS** so each endpoint advertises how many concurrent streams it permits the peer to open. This is a **per-connection, per-direction limit**, not a service-wide quota.

Conceptual example:

~~~text
Server permits at most 100 open streams on an HTTP/2 connection.
Client has 250 requests to send simultaneously.

One way to manage this:
  100 requests use active streams
  150 requests wait for a slot or open another connection if policy permits
~~~

The number **100 is strictly illustrative**. Actual values are configured by endpoints and client/server libraries and can change while a connection is active. Never assume all HTTP/2 servers permit the same stream count.

When workloads have many slow requests, having few free streams increases wait queues. A client library may open extra connections once the stream limit is hit, though that **depends on the implementation and pool policy**, not universal mandatory behavior.

### 5.4. Stream-Level and Connection-Level Flow Control

HTTP/2 includes **flow control** to stop a sender from transmitting DATA faster than the receiver can consume and process it:

- **Stream-level window** bounds DATA bytes in flight on an individual stream.
- **Connection-level window** bounds total DATA bytes allowed across the entire connection.
- As the receiver consumes data, window updates (e.g., `WINDOW_UPDATE`) allow the sender to transmit more.

For instance, if an application receives a large download stream yet **fails to consume the body**, the window may never reopen fully. This stalls that stream—and in some cases affects other streams via the connection window or shared resources.

**Flow control is not business rate limiting.** Flow control regulates byte flow to protect buffers; rate limiting restricts request counts or resource usage per client/tenant and may respond with `429 Too Many Requests`.

### 5.5. HTTP/2 Still Faces TCP Head-of-Line Blocking

Every HTTP/2 stream inside one TCP connection shares **one ordered TCP byte stream**. When a TCP segment is lost and retransmitted, subsequent bytes cannot be delivered in order to the HTTP/2 layer until TCP recovers the missing segment. Therefore:

> HTTP/2 removes HTTP/1.1 pipelined response ordering stalls, **yet does not eliminate TCP-level head-of-line blocking under packet loss**.

That is one reason HTTP/3 uses QUIC with independent transport-layer streams.

## 6. HTTP/3 and QUIC: How Stream Blocking Limits Change

HTTP/3 runs over **QUIC (UDP)**. QUIC provides encrypted connections, congestion control, retransmission, and multiple independent streams. Each HTTP request/response normally uses one HTTP/3 stream over QUIC.

### 6.1. Key Differences

| Feature | HTTP/2 over TCP | HTTP/3 over QUIC |
| --- | --- | --- |
| Transport layer | TCP, typically with TLS | QUIC over UDP, integrated TLS 1.3 |
| Request multiplexing | Yes, via HTTP/2 streams | Yes, via QUIC/HTTP/3 streams |
| Packet loss in one stream | Can block data progress of other streams at the TCP layer | Retransmitting one affected stream does not force other streams to wait on a single byte order |
| Bandwidth sharing | Streams share the TCP connection | Streams still share the network path and QUIC congestion control |
| Stream limits | HTTP/2 uses `SETTINGS_MAX_CONCURRENT_STREAMS` | QUIC regulates openable streams via QUIC transport mechanics |
| Operations | Broadly compatible with HTTP/2 infrastructure | Depends on QUIC/UDP support across client, proxy, network, and server |

HTTP/3 can improve multi-stream behavior under packet loss, yet **does not remove all congestion latency**. If physical bandwidth is saturated or the server is overloaded, streams still contend for resources.

### 6.2. You Cannot Switch Protocols with One Random Config Line

HTTP/3 usability depends on **client, server, negotiation mechanisms, firewalls, proxies, and UDP infrastructure**. If a proxy in front of a server only speaks HTTP/2, the backend hop might not use QUIC. When selecting protocol versions, test realistic loads, monitor negotiation and fallback rates, and verify timeouts and retries work in every case.

## 7. Connection Resource Limits at Client, Gateway, and Server

No single "max connections" setting solves everything. Each layer has its own limits:

~~~mermaid
flowchart LR
    C["Client pool<br/>connections + pending queue"] --> G["Gateway<br/>active requests + streams"]
    G --> U["Upstream pool<br/>connections / streams"]
    U --> A["API workers<br/>CPU + memory"]
    A --> D["Database pool<br/>concurrent queries"]
~~~

| Layer | Typical Resources / Limits | Symptoms When Hit |
| --- | --- | --- |
| **Client** | Sockets, per-origin connections, streams, pending queue, deadlines | Connection acquisition wait spikes; timeouts despite fast server |
| **Gateway / load balancer** | Frontend/backend connections, streams, in-flight requests, buffers | 502/503/504, resets, growing upstream queues |
| **API server** | File descriptors, memory per socket/stream, CPU, request workers | New connections refused, rising latency, 503 |
| **Database** | DB connection pool, transactions/locks, query concurrency | Pool acquire time spikes, slow queries, lock contention |
| **OS / network** | File descriptors, ephemeral ports, socket buffers, conntrack | Socket open errors, port exhaustion, excessive TIME_WAIT |
| **Consumer / tenant** | Request quota, byte rate, stream count, background jobs | 429 or contract limit errors |

### 7.1. Three Limits That Must Be Separated

**Connection limit** is the number of open connections. **Stream/concurrency limit** is the number of simultaneous in-flight operations. **Rate limit** is the volume of requests or bytes permitted **within a time window**. Example:

~~~text
Max open connections:         20
Max concurrent HTTP requests: 200
Rate limit:                   1000 requests/minute/tenant
~~~

These are **three completely distinct example metrics** that can coexist. One HTTP/2 connection can carry many concurrent requests; a request taking several seconds holds active resources much longer than one taking milliseconds.

### 7.2. Why Does Concurrency Rise When Latency Rises?

Under steady-state conditions, **Little's Law** gives an approximate relationship:

\[
\text{Average concurrent requests} \approx
\text{Requests/second} \times
\text{Average response time (seconds)}
\]

Suppose 300 RPS with an average latency of **0.2 seconds** yields average concurrency around **60 requests**. If latency climbs to **2 seconds** while still receiving 300 RPS, concurrency climbs to roughly **600 requests** if the system sustains that arrival rate. This is an illustrative steady-state calculation, not directly applicable to transient peaks or unstable queues.

Consequence: **slower infrastructure drives open request counts sharply higher**, consuming more memory, sockets, and queues, which slows the system down further. Never size concurrency limits using average RPS alone.

### 7.3. Ephemeral Ports and TIME_WAIT

Creating many short-lived TCP connections forces the OS to manage local ports and closed-connection states. In certain NAT/proxy setups, high churn of short-lived connections can trigger **ephemeral port exhaustion** or pressure connection-tracking tables. **Connection reuse** reduces churn, yet does not make active socket capacity infinite.

Do not "fix" this by blindly disabling TIME_WAIT or cranking up OS limits. First check whether clients are **recreating HTTP clients/pools per request**, leaking unconsumed response bodies, lacking concurrency bounds, or over-retrying.

## 8. Timeouts at Different Layers

"5-second timeout" is an incomplete statement. A network request has multiple wait phases:

| Timeout / Deadline | Start and End | When Exceeded |
| --- | --- | --- |
| **Connection acquisition timeout** | Waiting for a slot in the connection/stream pool | Client has no connection resource to send request |
| **Connect timeout** | Establishing TCP connection (or equivalent transport) | Failed to connect in time |
| **TLS handshake timeout** | Completing the security handshake | No secure session established in time |
| **Request write timeout** | Transmitting the request body | Body upload unfinished in time |
| **Response-header / first-byte timeout** | Waiting for server to start responding | No response headers received in time |
| **Read/idle timeout** | Waiting for next data chunk while reading/streaming | No data within permitted interval |
| **Overall request deadline** | Total time budget allocated to the call | Client stops waiting per total budget |
| **Idle connection timeout** | Connection sitting unused after a request | Closes idle connection to reclaim resources |

Exact names and mechanics differ across libraries. Always identify **which timeout fired**, because the remediation differs completely:

- Long wait for a pool slot → inspect **pool occupancy, concurrency, and pending queue**.
- Slow new connections → inspect **DNS, TCP/TLS, network, or server limits**.
- Slow first byte → inspect **queues, CPU, DB, upstream**.
- Mid-stream stall → inspect **flow control, slow receiver reads, dropped connections**.

### Timeouts and Business Correctness

A client timeout **does not mean the server did not execute**. If an order-creation POST was sent and the connection dropped after the server committed, retrying unconditionally can create a duplicate order. APIs need **idempotency keys, request IDs, or status lookup endpoints** per the contract.

Closing a connection on either server or client **does not automatically roll back** a database transaction or reverse a processed payment.

## 9. Connection Closure, Stream Resets, and Graceful Shutdown

Connections can close even when the application expects reuse: server deployments, idle timeouts, load balancer backend shifts, proxy resets, network errors, or resource limits.

### 9.1. Reused Connections Are Not Guaranteed to Last Forever

Clients must handle scenarios such as:

- Pool picks an idle connection that the server already closed.
- Connection drops mid-request or mid-response read.
- One HTTP/2 stream is reset while sibling streams keep running.
- Gateway is gracefully shutting down and stops accepting new requests.

Clients should let the HTTP library evict broken connections, establish replacements when needed, and retry **only when the operation is safe per contract**. Never auto-retry side-effecting POSTs without verifying the outcome.

### 9.2. GOAWAY in HTTP/2

HTTP/2 includes a **GOAWAY** frame so an endpoint can signal it will no longer accept new streams on that connection. It also carries information telling the peer the highest stream ID that may have been processed. Clients normally shift new requests onto another connection per library policy.

This helps during **rolling deployments or shutdowns**. However, GOAWAY does not guarantee all in-flight requests finished cleanly; determining which requests are safe to retry depends on protocol semantics, actual state, and operation idempotency.

HTTP/3 has its own graceful shutdown notifications with HTTP/3/QUIC-specific semantics. Do not apply HTTP/2 stream ID rules to interpret HTTP/3 bytes.

### 9.3. Controlled Shutdown

Reference operational sequence:

1. Stop accepting new requests/streams or signal draining at the gateway.
2. Allow in-flight requests to complete within an appropriate **drain deadline**.
3. Signal connection closure via protocol/infrastructure mechanisms.
4. Close connections, release sockets, and terminate the process.

If the drain window is too short, active requests are severed en masse; if too long, deployments hang on long-lived streams. For server streaming or gRPC, define explicit rules for **cancellation, reconnection, and replay**.

## 10. Distinguishing Traffic, Connection Count, and Stream Count

Hypothetical example comparing ways to serve **500 concurrent requests**:

| Illustrative Setup | Connections | Concurrency Unit | Key Concerns |
| --- | --- | --- | --- |
| HTTP/1.1, no pipelining | May need many connections to run in parallel | Typically one active request per connection | Socket count and TLS sessions |
| HTTP/2 multiplexed | May use fewer connections | Multiple streams per connection, within limits | Stream limits, flow control, memory, and queues |
| HTTP/3 multiplexed | May use fewer QUIC connections | Multiple concurrent QUIC streams | QUIC stream limits, flow control, and congestion control |

Avoid rigid claims like "HTTP/2 needs only one connection" or "HTTP/3 is always better." Optimal connection count also depends on origin, load balancer, bandwidth, packet loss, endpoint count, pool policy, and resources.

### When the Gateway Becomes the Bottleneck

~~~text
100 HTTP/2 client connections
   | many concurrent streams
   v
API Gateway
   | pool of only 10 HTTP/1.1 connections upstream
   v
Order API
~~~

Outside the gateway, traffic looks multiplexed over HTTP/2, yet upstream HTTP/1.1 can process only a fraction concurrently across 10 connections, forcing the rest to queue. That is why you must measure **each hop** rather than looking only at client latency charts.

### Connection Coalescing Must Not Be Assumed Arbitrarily

Some HTTP/2 clients reuse connections across multiple origins when certificate, DNS resolution, and server authority criteria are met. Still, never treat arbitrary hostnames as shareable on one connection solely because they share an IP address. TLS security, origin policies, and authorization rules must be honored by libraries.

## 11. Sizing Limits to Integration Requirements

To pick settings for an `Inventory API`, gather requirements:

| Area | Questions to Ask | Evidence |
| --- | --- | --- |
| **Traffic** | Average and peak RPS? How long do bursts last? | Access logs, flash-sale forecasts |
| **Latency** | p95/p99 at target load? Client timeouts? | Gateway latency, load tests |
| **Concurrency** | How many active requests/streams run simultaneously? | Active streams, in-flight requests |
| **Protocol** | Do client/gateway/upstream use HTTP/1.1, HTTP/2, or HTTP/3? | ALPN/negotiation metrics, proxy configs |
| **Pool** | Max active/idle connections, pending queue, idle timeout? | Pool metrics and timeout counters |
| **Payload** | Largest request/response body? Any long streams? | Payload histograms, memory profiles |
| **Reliability** | On connection drop, which requests can safely retry? | Idempotency contract, operation status |
| **Security** | TLS/mTLS, per-request auth, tenant isolation? | Architecture review, auth metrics |
| **Operations** | How do deploys/drains affect long connections? | Shutdown tests, GOAWAY/reset metrics |

### Sample Limit Budget Template (Placeholder Values)

~~~yaml
service: Inventory API
consumers: Order Service, Web Gateway
traffic:
  averageRps: 120
  peakRps: 600
  peakDurationSeconds: 180
http:
  preferredProtocol: HTTP/2
  fallback: HTTP/1.1 (if permitted by system)
clientPool:
  maxConnectionsPerOrigin: TBD
  maxIdleConnections: TBD
  connectionAcquireTimeoutMs: TBD
  idleTimeoutSeconds: TBD
request:
  overallDeadlineMs: TBD
  maxInFlightRequests: TBD
server:
  maxConcurrentStreams: TBD  # Applies when using HTTP/2
  maxRequestBodyBytes: TBD
acceptance:
  p95LatencyMsAtPeak: TBD
  successfulResponseRatioAtPeak: TBD
  maxPendingRequests: TBD
~~~

This is an **illustrative requirement sheet**, not a valid configuration file for a specific library. All `TBD` values must be determined from empirical data. Limits on connections, streams, and queues must be validated alongside **CPU, DB pools, upstream latency, and error rates**; raising individual limits blindly can reduce throughput if the system enters overload.

### Misconfigurations and Their Consequences

| Choice | Risk | Remediation |
| --- | --- | --- |
| Creating a new HTTP client for every GET | Extra TCP/TLS handshakes and churn | Use a properly lifecycle-scoped client/pool |
| HTTP/1.1 pool with only 1 connection under high concurrency | Requests queue unnecessarily even though server has capacity | Tune connection count and concurrency after measuring |
| Holding thousands of idle connections too long | Wastes sockets, RAM, and file descriptors | Set idle timeouts, max idle counts, monitor usage |
| Unbounded pool wait queue | Infinite queues, rising latency and memory | Bounded queues, deadlines, and backpressure |
| Assuming HTTP/2 permits infinite streams | Stream/CPU/DB overload, stream resets | Respect SETTINGS, bound in-flight requests |
| Failing to consume/close response bodies | Leaks or prevents reuse depending on library | Manage body and lifecycle properly |
| Retrying every POST timeout | Duplicate orders or charges | Idempotency keys, status lookup |
| Server dropping connections immediately on deploy | Cuts off active requests/streams | Graceful shutdown, draining, and reconnect handling |

## 12. Observing and Testing Connection Behavior

A load test reporting only **RPS and p95 latency** is insufficient to prove connection reuse and multiplexing are working well. Resource consumption and wait points must also be inspected.

### 12.1. Metrics to Collect

| Metric | What It Reveals in Analysis |
| --- | --- |
| **Connections created / second** | Connection churn; unexpected spikes often mean broken reuse |
| **Open connections (active/idle)** | Whether the pool is saturated or holding excessive idle connections |
| **Connection acquisition wait time** | Requests stalling in the pool rather than on the server |
| **TLS handshake rate and latency** | Cost of establishing new connections |
| **HTTP/2 active streams per connection** | Multiplexing utilization and proximity to limits |
| **Pending requests / queue depth** | Backpressure and timeout risk |
| **Flow-control stalled time** | Streams stalled due to slow receivers or closed windows |
| **Reset / GOAWAY / connection close counts** | Connection disruptions, deployments, or protocol errors |
| **p50/p95/p99 request latency** | Response quality across percentiles |
| **Error rate (429/502/503/504)** | Quota pressure, upstream errors, gateway failures, and timeouts |
| **Process sockets, file descriptors, memory** | Actual resource cost of connections and streams |

Exact metric names and availability vary by library and infrastructure. Tag with **service, endpoint, instance, consumer, and HTTP version** carefully without creating excessive label cardinality.

### 12.2. Test Scenarios to Include

1. **Steady load**: measure RPS, p95/p99 latency, connection creation rate, and pool reuse.
2. **Short burst**: multiply concurrency sharply and observe queues, stream limits, 429/503, and recovery.
3. **Large response bodies / long streams**: verify flow control, RAM, and client body consumption.
4. **Slow-reading client**: check whether server/gateway buffers bloat or affect sibling streams.
5. **Packet loss and elevated RTT**: compare HTTP/1.1, HTTP/2, and HTTP/3 behavior where supported.
6. **Idle connection closure from one side**: verify client detects and replaces stale connections and retries safely.
7. **Rolling deployment**: check draining, GOAWAY/resets, and in-flight requests.
8. **Slow downstream or exhausted DB pool**: verify bounded queues, fail-fast, and no cascading overload.
9. **Retry after dropped response**: confirm side-effecting operations are not duplicated.

**Acceptance criteria should specify context:** HTTP version, pool/stream config, request sizes, read/write ratio, network region, peak duration, error criteria, and latency thresholds. Never claim "handles 600 RPS" if most requests timed out or returned corrupt data.

## 13. Practice Exercise: Analyzing a Load Scenario

A system has `OrderService` calling `InventoryService`:

- Average 120 requests/sec, peaking at 600 requests/sec for three minutes.
- A new HTTP client is instantiated on every request.
- The external gateway uses HTTP/2 yet calls upstream over HTTP/1.1.
- The gateway holds only ten upstream connections.
- During peaks, many requests wait 2 seconds before even reaching InventoryService.
- Several reservation POSTs time out and are automatically retried.

**Questions:**

1. Why can TLS handshakes surge even though requests target the same API?
2. Does the client using HTTP/2 guarantee the upstream hop is multiplexed too?
3. What indicates **pool waiting** is contributing heavily to latency?
4. Should upstream max connections be raised immediately to 1,000 without further measurement?
5. What is the risk of retrying reservation POSTs after timeouts?
6. Which metrics should be collected to test hypotheses before changing settings?

### Suggested Answers

1. Instantiating a new HTTP client per request creates separate pools, preventing reuse of existing TCP/TLS connections.
2. No; the gateway can downgrade external HTTP/2 to upstream HTTP/1.1. Upstream connection limits can still bottleneck.
3. High `connection acquisition` wait time and rising pending queues while pure upstream latency stays flat.
4. No; measure CPU, sockets, DB pools, processing times, and per-instance load first. Raising it blindly can shift the bottleneck upstream or exhaust resources.
5. The first request may have reserved stock before the response dropped; retrying can double-reserve stock. Request IDs/idempotency and status verification are needed.
6. Connection creation rate, active/idle pool counts, acquisition wait time, queue depth, active streams, open sockets, per-hop p95/p99, upstream errors, and timeout counts.

## 14. Design and Review Checklist

- [ ] **HTTP version per hop** (client–gateway–server) is identified, without assuming one protocol end-to-end.
- [ ] HTTP clients/pools are reused with proper lifecycles and response bodies are properly managed.
- [ ] **Persistent connections** are distinguished from **multiplexing**, **TCP keepalive**, and **HTTP/2 PING**.
- [ ] Bounds and metrics exist for **active/idle connections**, **streams**, **in-flight requests**, and **wait queues**.
- [ ] Policies define **idle timeout, connect timeout, acquire timeout, and overall deadline**.
- [ ] **Rate/traffic**, **concurrency**, and **connection** limits are documented as distinct quantities.
- [ ] Protocol flow control and stream limits are respected; slow-reading clients are handled cleanly.
- [ ] Retries happen only when safe per operation semantics; side-effecting requests use idempotency or outcome lookup.
- [ ] Tested against **dropped connections, stream resets, rolling deploys, burst traffic, and slow downstreams**.
- [ ] Settings are validated by **latency, throughput, error rate, and resource usage** on representative workloads.

---

**Key Takeaways:** **Connection reuse** avoids repeated setup costs; **multiplexing** lets multiple requests/responses share one connection; **resource limits** keep those mechanisms stable under load. HTTP/1.1 typically needs multiple connections for concurrency, HTTP/2 multiplexes via streams over TCP, and HTTP/3 uses QUIC streams to lessen TCP head-of-line blocking impact. Reliable API design combines **pools, timeouts, flow control, concurrency bounds, safe retries, and per-hop observability**, rather than simply increasing connection counts.
