# Connection Pools, Acquisition Wait Time, and Resource Exhaustion Risks

A Java service calls `GET /inventory` 2,000 times/second. At low traffic, one call takes ~40 ms. At peak hours, the server still handles each request in 40 ms, yet **clients wait 800 ms** for a result. The culprit may not be DNS, TLS, or business code: **the HTTP connection pool is full and the acquisition queue grew**, delaying requests before they ever leave the client.

The opposite can happen too: bumping the connection limit from 20 to 500 cuts client wait time, yet floods the backend with 480 additional concurrent requests, causing **DB connection pool exhaustion**, rising CPU, gateway `504`s, and cascading timeouts. **Growing a pool does not magically create processing capacity.**

This lesson belongs to the **Performance** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. We trace the HTTP request–response journey across URL, DNS, TCP/QUIC, TLS, gateway/backend connections, request bodies, response status/headers/body, and returning resources to the pool. The focus is **connection pooling**, **acquisition wait**, **concurrency caps**, **leaks/stale connections**, **deadlines**, **retries/backpressure**, **HTTP/1.1–HTTP/3**, and observing failures. All Java 17, JavaScript Fetch, and `curl` exercises run strictly on localhost or authorized environments.

## 1. What Is a "Connection Pool" and What Problem Does It Solve?

A **connection pool** is a mechanism that retains, selects, and manages a set of reusable connections instead of establishing fresh transport/TLS sessions for every HTTP exchange.

Conceptually:

```text
Application calls GET
    │
    ▼
HTTP client / connection pool
    │
    ├── Suitable connection/stream slot free ──> Send request
    │
    ├── Permitted to open new connection ──────> DNS/connect/TLS → Send
    │
    └── No slot free, cannot open more
              │
              ├── Wait in bounded queue
              └── Acquisition timeout / queue full → reject/error
```

A pool helps by:

- **Reducing new-connection overhead:** avoids repeating DNS lookups and TCP/QUIC/TLS handshakes when reusable connections exist.
- **Bounding resources:** caps connections, sockets, streams, and pending requests.
- **Stabilizing operations:** controls concurrency and wait times.
- **Lowering latency** across many small requests, especially when network RTT is significant.
- **Enabling connection reuse** and multiplexing when supported by the protocol and HTTP client.

However, a pool **also introduces a new queue**. Once slots fill up, requests can stall right inside the caller before the gateway ever sees them.

## 2. Distinguish HTTP Requests, Connections, Streams, Threads, and Users

These counts are **not equivalent**:

| Concept | Unit | Common Wrong Conclusion |
|---|---|---|
| HTTP request | One exchange with method, URL, status, headers/body | "One request always opens one new TCP socket" |
| TCP connection | One transport connection to an endpoint | "One socket executes only one request in its lifetime" |
| QUIC connection | One QUIC connection over UDP, multiple streams | "One QUIC connection is a TCP connection" |
| HTTP/2/HTTP/3 stream | Logical flow carrying one exchange | "One stream equals one OS thread" |
| Client connection pool | Communication resources managed by the client | "Pool size equals user count" |
| Server active handler | Handler executing at a single layer | "Active handlers = all in-flight requests" |
| Thread in a pool | Runtime worker/thread | "Thread count equals HTTP/2 connection count" |
| Database connection | Session/channel to the DB per driver | "HTTP pool has 50 slots so DB can handle 50 queries" |
| Active user | Person using the application | "1,000 users means 1,000 pending requests" |

### HTTP/1.1: Connections Typically Serve Exchanges Sequentially

In most modern HTTP/1.1 applications, one TCP connection is reused for **multiple sequential request–response exchanges**. HTTP/1.1 pipelining exists in the specification but sees limited real-world deployment due to ordering and head-of-line constraints; **never assume one HTTP/1.1 socket processes 100 responses simultaneously**.

### HTTP/2 and HTTP/3: Multiple Streams Can Share One Connection

One HTTP/2 connection can carry many concurrent streams; HTTP/3 uses QUIC streams. Then **connection pool size** and **concurrent request capacity** decouple:

```text
HTTP/1.1 (common model):
  8 sockets × 1 outstanding request/socket ≈ 8 concurrent requests

HTTP/2 (illustrative example):
  2 connections × 100 stream slots/connection
    ≈ up to 200 streams under these two limits,
      before accounting for client/server/flow-control/CPU/DB caps
```

There is no rule that "every HTTP/2 connection always allows 100 streams"; limits depend on `SETTINGS_MAX_CONCURRENT_STREAMS`, client policy, gateways, and server resources.

## 3. Lifecycle of Borrowing and Returning Pool Resources

With an HTTP client using **explicit lease/acquire** (for example, some HTTP/1.1 libraries), a request may go through:

```mermaid
flowchart TD
    A["App needs an HTTP call"] --> B["Request connection/stream lease"]
    B --> C{"Pool has valid slot?"}
    C -->|Yes| D["Use connection/stream"]
    C -->|No| E{"Allowed to open new connection?"}
    E -->|Yes| F["DNS / TCP or QUIC / TLS"]
    F --> D
    E -->|No| G["Wait in bounded queue"]
    G -->|Slot freed before timeout| D
    G -->|Timed out / queue full| H["Acquire error / overload"]
    D --> I["Send request, receive status/headers"]
    I --> J["Read body / cancel stream / close response"]
    J --> K{"Connection still reusable?"}
    K -->|Yes| L["Return capacity to pool"]
    K -->|No| M["Close/discard connection"]
```

Some HTTP clients **do not expose leases directly to the application**; acquisition and stream scheduling happen internally. The diagram remains useful for reasoning, though **timeout APIs and metrics depend on the library**.

### "Release" Does Not Mean Closing the Socket

When a response finishes cleanly:

- **HTTP/1.1:** the client may keep the TCP/TLS socket in the pool for a new exchange.
- **HTTP/2/3:** the stream finishes, freeing its **stream slot**, while the connection continues serving other streams.
- **DB pool:** returning a database connection to the pool normally **does not** close the physical DB session immediately.

If a response is abandoned mid-way, the library may destroy the socket/stream and mark it non-reusable depending on implementation.

## 4. Four Wait Times That Must Be Separated

Imagine a request cannot even be sent because the pool is full:

| Timer | Typical Start / End | When It Expires |
|---|---|---|
| **Pool acquisition / connection request timeout** | Request lease/slot → resource granted | Caller got no slot to start/continue the exchange; library-specific acquire error |
| **Connect timeout** | Start new TCP/QUIC dial → connect phase completes per API | Failed to establish connection in time |
| **Read/response timeout** | Waiting for response headers or next bytes per library semantics | Exchange started, yet response did not arrive or progress in time |
| **Overall request/deadline** | Start of whole operation → result read/parsed per contract | No remaining budget for subsequent phases or attempts |

**There is no single uniform timeout taxonomy across all HTTP clients.** Some libraries expose pool acquisition timeout, connect timeout, socket read timeout, and request deadline separately; others expose only a subset.

Example:

```text
Caller starts           t=0 ms
Pool slot wait          t=0..400 ms
DNS + TCP + TLS         t=400..520 ms
Server processing       t=520..600 ms
Body read + parse       t=600..650 ms

Client total = 650 ms
Pool wait    = 400 ms
Connect+TLS  = 120 ms
App/backend  =  80 ms
Body+parse   =  50 ms
```

**Do not call `server processing time = 80 ms` a 80 ms client total.** Waiting for a connection occupied 400 ms in this example.

## 5. Acquisition Timeout Differs from Connect Timeout

Suppose a client caps at **max 8 connections per route**, and all eight are busy. The ninth request needs a slot:

```text
request #9 → pool queue
             │
             ├─ 200ms: connection #3 finishes response
             │         #9 gets slot and sends
             └─ 300ms: acquisition deadline expires
                       → #9 fails before sending request
```

When **no slot is free**, bumping `connectTimeout` from 1 to 5 seconds **does not directly help** because the client may never have attempted a TCP connect. Investigate pool capacity, lease duration, response cleanup, queueing, and why connections are held so long.

Conversely, if the pool can open a new connection yet TCP connect stalls on SYN/routing, **acquisition wait may be low while the connect phase is slow**. Depending on the library, acquire timing may or may not include dialing a new connection.

### Acquisition Timeout Does Not Automatically Become an HTTP Status

If the caller fails to acquire a connection and throws an exception, **no HTTP request may have reached the backend** and **no HTTP status code exists**. Do not log `504 Gateway Timeout` unless a gateway actually **generated/returned HTTP `504`** while waiting on upstream.

Similarly, `curl exit 28` is curl's local transfer timeout, not HTTP `408`/`504`.

## 6. Pool Queues: Too Short Is Not Always Safe, Too Long Is Not Always Better

A concurrency-limiting pool protects downstream, yet can swell **pending queues**:

```text
100 requests arrive at client
  ├─ 10 requests acquire slots and call backend
  └─ 90 requests wait for slots
        ├─ Some get served after 100-300ms
        ├─ Some exceed overall deadline
        └─ Some are cancelled by caller yet stay queued if cleanup is broken
```

A long queue carries three risks:

1. **Accumulated latency:** requests wait in the pool before network I/O even starts.
2. **Memory retention:** each pending task holds callbacks, context, body, correlation IDs, potentially retaining large objects.
3. **Stale work:** the user already gave up waiting, yet the scheduler dispatches the request anyway if deadline/cancellation checks are missing.

### Queues Need Explicit Bounds

When designing, specify:

- **Maximum pending requests**, not just max physical connections;
- **Max acquisition wait** tied to deadlines;
- **Per-route/per-host capacity** and global caps;
- **Per-tenant fairness/quotas** when serving multiple customers;
- Policy when full: fail fast, shed load, or return fallback;
- Cleanup on timeout, cancellation, or caller disconnect;
- Metrics for queue wait, pending count, and lease hold duration.

An **unbounded** queue can defer errors until out-of-memory crashes instead of protecting the server.

## 7. Little's Law: Why Long Lease Times Inflate Queues

In a stable system at a consistent boundary:

\[
L=\lambda W
\]

Where:

- `L`: average requests inside the system (including queues if the boundary spans queues);
- `λ`: average completion rate (requests/second);
- `W`: mean time a request stays inside the system.

Example: 200 requests/s and mean client HTTP exchange time of 100 ms:

\[
L \approx 200\times0.1 = 20\ \text{requests}.
\]

If the server slows so mean time rises to 500 ms while throughput stays 200/s:

\[
L \approx 200\times0.5 = 100\ \text{requests}.
\]

**100 average in-flight requests are needed** within that system boundary in the hypothetical state. If the pool allows only 20 active requests, the remainder must wait elsewhere, be rejected, or arrival throughput drops below 200/s.

### Simple Capacity Estimate from Slot Hold Time

For a pool serving one request at a time per slot (simple HTTP/1.1 model), if:

- There are `C = 20` slots;
- Mean slot hold time is `S = 0.1 s`;

ideal serving throughput is:

\[
X_{\mathrm{ideal}}\approx \frac{C}{S} =
\frac{20}{0.1}=200\ \text{req/s}.
\]

If `S` increases to 0.4 s, the ideal upper bound drops to 50 req/s with the same slot count. In reality, connection reuse, queue scheduling, network effects, protocol multiplexing, failures, and workload variance cause measurements to diverge from estimates.

**Little's Law uses means and steady state**; never plug p95/p99 in for `W` and claim exactness. Likewise, never use `maxActive=20` (peak) as `L` (mean).

## 8. Saturation: Increasing Pool Size Can Shift the Bottleneck to the Backend

Suppose an API client has:

```text
maxConnectionsPerRoute = 10
mean request hold time = 100 ms
Backend DB pool        = 20
Backend safe throughput ~ 80 req/s
```

Raising the client pool to 100 can:

- Briefly shrink the client-side queue;
- Increase concurrent HTTP requests hitting the backend;
- Make the DB connection pool wait spike;
- Drive up backend CPU, memory, queue depth, and timeouts;
- Trigger `429`/`503`/`504` or resets;
- With retries, amplify traffic and leave the system worse off than before.

### Reading Offered vs. Completed Throughput

| Offered requests/s | Completed requests/s | p95 Latency | Error Rate |
|---:|---:|---:|---:|
| 20 | 20 | 60 ms | 0% |
| 50 | 50 | 85 ms | 0% |
| 80 | 79 | 150 ms | 1% |
| 120 | 85 | 900 ms | 18% |
| 200 | 70 | 2,400 ms | 42% |

This is **illustrative data**, not a benchmark. The system nears capacity when **success throughput stops scaling proportionally while latency and errors climb**.

**Pool size is not "horsepower"**: it is one of several throttles regulating work flow. Locate the real bottleneck from measurements rather than blindly enlarging connections.

## 9. HTTP/1.1 Pools: More Connections Usually Mean More Sockets

In standard HTTP/1.1:

- One connection serves multiple exchanges **sequentially**.
- When more concurrent requests are needed, the client opens multiple connections to the same origin.
- Each TCP/TLS connection requires socket state, a file descriptor/handle, memory buffers, and TLS state, with corresponding resources on the server.
- Connection reuse avoids repeated DNS/TCP/TLS, yet **idle connections still consume resources**.
- When a response completes cleanly, the connection returns to the idle pool.

### Response Framing Affects Release

Suppose HTTP/1.1 returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 24

{"status":"READY","n":3}
```

In this wire example, `Content-Length` must match the exact UTF-8 body byte count. The client needs to confirm **the response message finished** before safely reusing the connection. If a stream is not drained or the body resets mid-transfer, the library may have to discard the connection.

`Content-Length` is neither a timeout nor a pool connection count. Still, **broken framing** can cause a response to look incomplete, tying up the request/connection or forcing a socket close.

### `Connection: close`

When an HTTP/1.1 peer sends `Connection: close` or closes the socket after responding, the client must not reuse that connection. This can drive up **connection churn**. The `Connection` header is **hop-by-hop**; never send it arbitrarily in HTTP/2 or HTTP/3.

## 10. HTTP/2: One TCP Connection Can Carry Many Active Streams

HTTP/2 multiplexes multiple streams over the same connection:

```text
HTTP/2 client connection A
    Stream 1: GET /inventory/42  ── RUNNING
    Stream 3: GET /inventory/43  ── RUNNING
    Stream 5: GET /price/42      ── WAIT RESPONSE
    Stream 7: GET /price/43      ── RUNNING

Connection A is still just ONE TCP/TLS connection.
```

When stream 1 completes, **stream capacity** is freed without necessarily closing connection A.

Limits come from several places:

- `SETTINGS_MAX_CONCURRENT_STREAMS` (advertised by the peer);
- Client library imposing a lower cap;
- Stream- and connection-level flow control;
- Connection pool partitioning by origin, proxy, TLS/SNI/authority;
- Server capacity, request queues, DB pools, CPU;
- TCP congestion control and packet loss.

### A Classic Misconfiguration

Setting `maxConnections=1` for HTTP/2 **does not necessarily limit the system to one request** because that connection carries multiple streams. Conversely, a stream-limited server can make requests queue **even while socket count remains 1**.

For HTTP/2, **active streams, pending streams, and stream-slot wait** metrics can be far more revealing than counting TCP sockets. Not every Java 17 HTTP client exposes public APIs to inspect those metrics directly.

## 11. HTTP/3: QUIC Connections Also Have Stream and Capacity Limits

HTTP/3 runs on QUIC/UDP with multiplexed streams, so:

- **Never measure an HTTP/3 pool by TCP socket count** to infer total concurrent requests;
- QUIC enforces max streams, flow control, packet recovery, and connection-level state;
- `RESET_STREAM`/`STOP_SENDING` are stream-level signals, not HTTP statuses;
- QUIC connection idle timeouts, path migration, and NAT affect lifetime;
- HTTP/3 may fall back to HTTP/2 depending on client, network, and policy.

Reusing QUIC connections still avoids new handshakes while valid, yet **stream counts are not infinite**. A server sending response headers fast while dribbling the body ties up stream resources and flow-control windows for considerable time.

### Never Compare Pool Settings by Identical Numbers Across Protocols

`maxConnections=8` in HTTP/1.1 yields very different concurrency from `maxConnections=8` in HTTP/2/3. When benchmarking:

1. Record the **actually negotiated HTTP version**;
2. Measure **connections and concurrent streams** (where observable);
3. Hold workload, response size, and region constant;
4. Read latency + completed throughput + errors + resource headroom;
5. Never infer capacity from TCP socket count alone.

## 12. One Request Can Wait Across **Multiple Pools** at Multiple Tiers

Not only the Java client has a connection pool. A request may pass through:

```mermaid
flowchart LR
    C["Client HTTP pool"] --> G["Gateway upstream pool"]
    G --> A["Application handler / thread pool"]
    A --> H["Internal HTTP client pool"]
    H --> S["Downstream service"]
    S --> D["Database connection pool"]
```

Each tier has its own **capacity and queue**. Example:

```text
Client:
    waits for HTTP pool slot 150ms

Gateway:
    waits for upstream connection 80ms

App:
    waits in executor queue 120ms

Service A:
    waits for DB connection 500ms

DB:
    query executes 30ms
```

Looking solely at the **30 ms** query time misleads you into thinking the system is "plenty fast". End-to-end latency can be far higher due to combined queues, transport, and response bodies.

### HTTP Pools and DB Pools Do Not Auto-Synchronize

Suppose a gateway permits 200 active upstream calls while the backend service has only 20 DB connections. When handlers hit the DB concurrently:

- Many handlers block in `getConnection()`;
- HTTP responses slow down, holding stream/socket slots longer;
- Gateway pending upstream requests grow;
- Callers hit pool acquisition waits;
- Request timeouts and retries can flood the system further.

**Do not fix this by enlarging every pool blindly.** Identify the true bottleneck and apply admission control aligned with downstream capacity.

### Does Waiting Happen Before or After the Handler?

A `server_handler_duration_ms` metric may start **after the request has already passed the accept backlog and executor queue**. If dashboards only show handler latency, pre-handler queueing disappears. Likewise, `client_pool_wait_ms` occurs before any HTTP bytes are transmitted.

Place spans and metrics at **actual boundaries** and distinguish "accepted by listener" from "handler began executing".

## 13. Pool Configuration Parameters to Understand Properly

No identical set of knobs exists across every HTTP library. The table covers **concepts**; actual option names vary across Apache HttpClient, OkHttp, Netty, Jetty, Java HttpClient, proxies, and DB drivers.

| Conceptual Parameter | Purpose | Risk If Misconfigured |
|---|---|---|
| **Max total connections** | Global pool cap | Too low: pool wait; too high: FD/CPU/memory exhaustion |
| **Max per-origin/per-route** | Stops one backend from consuming all global slots | Too low: starves hot route; too high: overloads backend |
| **Max streams per connection** | HTTP/2/3 concurrency cap | Slot starvation even while connection stays alive |
| **Max pending acquisitions** | Bounded queue for waiters | Unbounded: memory/tail latency; too small: premature rejections |
| **Acquire timeout** | Max wait for a slot | Too long: expired requests run late; too short: spikes fail easily |
| **Connect timeout** | Bounds dialing the endpoint | Does not cap pool wait occurring before connect |
| **Idle timeout** | Closes idle connections after an interval | Too short: churn; too long: holds resources |
| **Max connection lifetime** | Drains connections past max age | Helpful for deploys/rotation, raises churn if too short |
| **Minimum idle connections** | Pre-keeps warm connections if supported | Can hold FD/TLS state during low traffic |
| **Pending request priority/fairness** | Order for serving waiters when slots open | Starvation if hot tenants monopolize slots |
| **Eviction/validation** | Drops stale/broken connections | No validation: resets; excessive checks: extra RTT |
| **HTTP/2 coalescing policy** | Reuses across eligible origins | Authority/cert mismatch → 421 or security risks |
| **Graceful shutdown/drain** | Stops new calls, finishes/cancels active ones | Abrupt close during deploy causes mass resets |

### Global Limits and Per-Route Limits Apply Simultaneously

A pool with `maxTotal=100` and `maxPerRoute=20` will not let route A take 80 slots just because other routes are idle, unless exceptions are configured. Yet **monitoring only `pool total active=20/100`** can trick operators into thinking plenty of room remains while route A has already hit its per-route cap.

Therefore expose **per-route active/pending** metrics alongside global totals. Avoid putting raw URLs with IDs or query strings into metric labels to prevent cardinality explosion; use **normalized route templates/origins**.

## 14. Starvation and Fairness Across Routes, Tenants, or Priorities

A caller downloading a 200 MB file over the same downstream holds an HTTP/1.1 connection far longer than a 200-byte JSON GET. If large transfers occupy the whole pool, small fast requests wait behind them even though each finishes quickly on its own.

### Head-of-Line Blocking in the Pool Queue

```text
Pool max=2
Connection A: file download, 30s remaining
Connection B: long poll, 15s remaining

Pending:
    #1 GET /health
    #2 GET /price
    #3 GET /inventory
```

Without dedicated capacity, three tiny GETs can time out even though the backend could serve them in milliseconds.

Remedies depending on contract:

- Separate pools, routes, or priorities for **latency-sensitive traffic** vs. bulk transfers;
- Cap concurrency on large downloads and long polls;
- Use HTTP/2/3 multiplexing where supported, while still managing stream/flow-control limits;
- Choose fairness policies and max pending waits;
- Fail fast when budget runs out;
- Stream large downloads with size, idle, and total deadlines plus cancellation.

**Separating pools does not automatically isolate downstream bottlenecks**: if both pools hit the same DB or CPU, you also need **bulkheads at the shared resource**.

### One Tenant Must Not Starve Other Tenants

If one tenant fires 10,000 requests/s, a single global FIFO queue can cause small tenants to time out as well. You may need quotas, fair queueing, or adaptive concurrency per tenant/route. **Never let an unauthenticated user-supplied tenant ID** dictate quota tiers without authentication and authorization.

## 15. Which Resources Can Exhaust When Opening Too Many Connections?

Oversized pools or heavy connection churn can exhaust multiple resources:

| Resource | Symptoms | What to Investigate |
|---|---|---|
| **File descriptors / handles** | Unable to open sockets/files, `Too many open files` | FD count, ulimit/OS quotas, connection lifetime |
| **Ephemeral ports** | Outbound connections fail, port pressure | Local port range, TIME_WAIT, NAT/LB, and reuse |
| **Socket/kernel buffers** | Kernel/network RAM grows | Active/idle sockets, send/receive buffers |
| **TLS/QUIC state** | High handshake CPU/memory | Handshakes/s, full vs. resumed, idle connection count |
| **Java heap/native memory** | GC/heap pressure or native memory climb | Pending futures, response bodies, pools |
| **Threads** | Huge thread counts, scheduling/context switching | Blocking handlers, unbounded executors |
| **Connection pool queue** | Pending requests climb, wait latency spikes | MaxPending, acquire wait histogram |
| **Database sessions** | DB pool exhausted, transaction/lock waits | Active DB connections, transaction duration |
| **Gateway upstream slots** | 502/503/504, queueing | Upstream active/idle/pending, backend latency |
| **CPU** | Saturation despite flat RPS | TLS/serialization/compression/DB compute |
| **Network bandwidth** | Slow body transfers, backpressure | Bytes/s, retransmissions, packet loss |

### Ephemeral Ports and `TIME_WAIT`

In TCP, rapidly opening and closing outbound connections can leave many sockets in `TIME_WAIT`. The OS manages port ranges, reuse rules, and 4-tuples; **seeing many `TIME_WAIT` sockets does not automatically mean ports are exhausted**. Diagnose from **new connection creation rate, port range, socket states, real errors, and NAT behavior**.

Never arbitrarily slash TCP `TIME_WAIT` or disable OS safety checks to "boost throughput" when the real bug is code creating a new `HttpClient` per request.

### Low Connection Count Is Not Always Safe

A single HTTP/2 connection can hold 100 streams, each with unread bodies, buffers, and application contexts. **Few sockets** does not mean low memory, CPU, or concurrency. Track **active streams, in-flight requests, and pending queues**.

## 16. "Connection Leak" Bugs: Unreleased Response Bodies

One of the most common real-world causes of gradual pool exhaustion is **receiving headers and failing to consume or close the response body stream**.

### Anti-Pattern with Java `BodyHandlers.ofInputStream()`

```java
// ANTI-PATTERN: response body stream is never closed.
HttpResponse<InputStream> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofInputStream()
);

if (response.statusCode() == 200) {
    return response.headers(); // Body was never read or closed.
}
```

`BodyHandlers.ofInputStream()` returns before the application reads the full body. If code forgets to close the stream or leaks it on an error path, stream/connection resources can stay tied up and never return to reusable state.

### Proper Handling with `try-with-resources`

```java
import java.io.InputStream;
import java.net.http.HttpResponse;

HttpResponse<InputStream> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofInputStream()
);

try (InputStream body = response.body()) {
    if (response.statusCode() != 200) {
        // Error branches must still close the stream.
        throw new IllegalStateException(
            "HTTP " + response.statusCode()
        );
    }

    // Read only a payload bounded per contract.
    byte[] firstChunk = body.readNBytes(4096);
    System.out.println("Read " + firstChunk.length + " bytes");
}
```

**Closing the stream does not guarantee the underlying TCP connection is reused** if the body was not completely read; the client may cancel/reset the stream or close the socket depending on HTTP version and implementation. Still, closing is mandatory to **avoid holding resources indefinitely**. For maximum HTTP/1.1 reuse, either read the valid body completely or rely on safe draining where appropriate.

### `BodyHandlers.ofString()` Does Not Fit Every Body

`ofString()`/`ofByteArray()` eagerly buffer the entire body inside the handler, which is convenient for **small** responses. For gigabyte-scale files, buffering into RAM risks OOM and worsens exhaustion. Use **streaming, byte caps, content validation**, and cleanup.

### Streams Interrupted by Timeout or Cancellation

A client timing out mid-body can render the stream non-reusable; code must still handle exceptions and release/cancel resources. Never map `200` headers alone to "download succeeded" when the body was cut short.

## 17. Stale Connections: The Pool Thinks It Is Alive, Yet the Network Closed It

An idle connection may be closed by:

- Gateway/LB hitting its **idle timeout**;
- Server restarts or rolling deploys;
- Expired NAT mappings;
- Firewalls or mobile network drops;
- Peer sending `GOAWAY` (HTTP/2/3) or transport close/reset;
- Invalidated TLS/QUIC sessions;
- DNS/service discovery endpoint changes;
- Proxy routing shifts on failed health checks.

When the client picks such a connection, the request can hit a reset or EOF. HTTP clients often handle stale connections, yet **never assume every library safely retries all HTTP methods automatically**.

### Checking Stale Connections Has a Cost

A pool may:

- Use a shorter idle timeout than downstream;
- Validate connections before reuse per policy;
- Proactively evict long-idle connections;
- Perform bounded retries on **idempotent requests**;
- Open a fresh connection when the peer closed.

Each strategy trades errors against extra connect/TLS handshakes, probes, or CPU. **Never disable all timeouts** trying to keep sockets alive forever.

### Idle Timeout Differs from Active Request Read Timeout

An HTTP persistent connection might close after 30 seconds of **having no request on it**, while a long poll intentionally holds one active request pending for 15 seconds. Those are two different conditions:

- **Keep-alive idle timeout:** connection sitting idle between exchanges.
- **Per-request read/response timeout:** request sent and awaiting response/progress.
- **Total deadline:** limit for completing the entire operation.

Blindly setting all three to 30 s without understanding their semantics invites subtle failures.

## 18. Reuse vs. New Connections: DNS, TLS, Redirects, and Caching Effects

A cold request may pay DNS, TCP/QUIC, and TLS; a qualifying warm request skips most of that setup. Still:

- DNS cache TTL is **not socket lifetime**;
- TLS session **resumption** optimizes a **new** connection, distinct from reusing an open socket/QUIC connection;
- HTTP/3 integrates QUIC/TLS without adding a TCP handshake;
- `301/302/303/307/308` redirects can jump to a **different origin**, requiring a separate pool/connection;
- Proxies open separate upstream connections rather than sharing the browser→proxy connection;
- CDN cache hits cut origin calls even while the client connects to the edge;
- HTTP/2 coalescing across origins is valid only when certificate/authority/routing/security rules hold.

### URLs and Origins

An HTTP connection pool typically partitions by scheme, host, port, proxy, and TLS/security attributes depending on the client. Two URLs:

```text
https://api.example.test:443/items
http://api.example.test:80/items
```

are **not the same origin**; never expect plain HTTP to reuse an HTTPS TLS connection. Likewise, `https://api.example.test` and `https://other.example.test` might share an IP without automatically coalescing.

### Caching Can Hide Pool Bottlenecks

When responses are served from browser or CDN cache per HTTP semantics without contacting the origin, requests bypass the upstream HTTP connection pool. When cache hit rates shift, real backend request rates shift, changing pool queueing and throughput along with them.

Therefore, when comparing before/after pool tuning, hold **cache policy, Accept/Accept-Encoding, response size, redirect chain, and HTTP version** consistent.

## 19. Pool Acquisition Timeout Must Share the Overall Deadline

A common mistake:

```text
Overall UI deadline: 2s

Client acquires pool slot: 1.8s
Then HTTP request timeout: 2s
Then retry timeout: 2s

Total operation can far exceed 2s.
```

**Pool wait time comes out of the overall budget**, rather than resetting a fresh deadline after a lease is granted.

Suppose:

- Overall budget when caller starts: `B = 2000 ms`;
- Time spent queueing/acquiring: `E = 900 ms`;
- Parent margin for response/parsing: `M = 150 ms`;
- Local HTTP call cap: `C = 1200 ms`.

Downstream budget must not exceed:

\[
T_\mathrm{child}=\max\big(0,\min(B-E,C)-M\big)
=\max(0,\min(1100,1200)-150)=950\text{ ms}.
\]

### Monotonic Clock in Java

`System.nanoTime()` is right for measuring elapsed duration within **the same process**. Never pass raw `nanoTime()` across services as a comparable timestamp; for cross-machine deadline propagation, pass a **relative remaining budget or absolute UTC deadline under a reliable contract** with clamping, clock-skew policy, and safety margins.

### Already-Expired Queued Work Should Not Be Released to the Backend

If a task sat waiting 2.5 seconds to acquire a slot on a 2-second deadline, acquiring a connection and finally firing the HTTP call creates **wasted work** and potentially late side effects. **Check expiration right before sending**, and if expired, release the slot and cancel/abort per contract.

### Retries and Deadlines

A GET reset on a stale pooled connection may retry on a fresh connection, yet **the retry attempt must spend only the remaining budget**, including backoff and fresh DNS/TLS setup. Never give each attempt a brand-new 2-second timeout when the overall deadline is still 2 seconds.

## 20. Distinguishing Pool Errors from HTTP `408`, `429`, `502`, `503`, `504`

| Observation | Source | How to Interpret |
|---|---|---|
| Java client pool acquire timeout | Local/library | Failed to obtain slot in time; **HTTP request may not have been sent** |
| `HttpConnectTimeoutException` | Local Java network setup | Connection to server failed to complete in time |
| `HttpTimeoutException` | Local Java request | Request did not complete within library timeout |
| `curl exit 28` | Local curl | Transfer timeout; **not HTTP status 28** |
| `408 Request Timeout` | Real HTTP response | Server did not receive full request message in time |
| `429 Too Many Requests` | Real HTTP response | Caller exceeded rate/quota; may include Retry-After |
| `502 Bad Gateway` | Real HTTP response from gateway | Gateway received invalid/error upstream response per semantics |
| `503 Service Unavailable` | Real HTTP response | Service temporarily unavailable/overloaded |
| `504 Gateway Timeout` | Real HTTP response from gateway | Gateway did not receive required upstream response in time |
| `200 OK` + truncated body | Headers arrived, transfer failed | **Do not** treat client operation as successful |
| HTTP/2 `RST_STREAM` or QUIC reset | Protocol stream signal | Not automatically HTTP 504 |
| `421 Misdirected Request` | Real HTTP response | Authority/connection routing mismatch, possibly coalescing |

**Pool acquisition timeouts have no standard HTTP status code.** An API gateway might deliberately emit `503` if overloaded before opening an upstream call, or `504` if it timed out waiting on upstream under gateway semantics. That is a **policy of the HTTP-emitting layer**, not a rule that "every timeout is 504".

### `Retry-After` Does Not Grant Extra Capacity

An origin returns:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 5
Content-Type: application/problem+json

{"title":"Service temporarily unavailable"}
```

The client can treat this hint as a bounded wait **within remaining deadline**. If the user deadline has 1 second left, never sleep 5 seconds and retry as if the original request were still valid.

### Cancellation Does Not Guarantee Rolling Back Side Effects

A `POST /payments` may already have committed before the client hits a pool timeout on a retry or a gateway timeout. Never treat "timeout" as proof a payment did not happen. Use idempotency keys, operation IDs, and contract-defined reconciliation.

## 21. Java 17 `HttpClient`: What Is and Isn't Publicly Configurable?

JDK 17's `java.net.http.HttpClient` manages connections internally. You can:

- Create **one instance** and reuse it across requests;
- Configure `connectTimeout(Duration)`;
- Configure **per-request** timeout via `HttpRequest.Builder.timeout(Duration)`;
- Prefer HTTP/1.1 or HTTP/2 via `version(...)`;
- Use `send`/`sendAsync`;
- Use `BodyHandlers.ofString()`, `ofByteArray()`, or `ofInputStream()` with proper lifecycles.

However, **JDK 17's public API does not expose standard setters like `maxTotalConnections`, `maxConnectionsPerRoute`, `connectionRequestTimeout`, or `poolAcquisitionDuration` found in some other HTTP libraries**. Never write examples such as:

```java
// NOT java.net.http.HttpClient JDK 17 API:
client.setMaxConnectionsPerRoute(10);
client.setConnectionRequestTimeout(200);
```

Those two lines only illustrate **nonexistent APIs**, not compilable code.

### Application-Layer Concurrency Cap: A **Bulkhead**

When the JDK client does not expose a needed public acquisition cap, you can wrap calls in a **`Semaphore`** to limit active requests **launched by this application**.

```text
Application tasks
    │
    ▼
Semaphore(4)  ← APPLICATION concurrency cap
    │
    ▼
Shared Java HttpClient
    │
    ▼
Internal HTTP connection/stream manager
    │
    ▼
Network / Gateway / Server
```

**A Semaphore is not `HttpClient`'s real pool acquisition timeout.** It is an **application-level admission/bulkhead** enforcing a separate cap before calling the HTTP client. The client can still wait inside its internal pool/transport after acquiring a permit. Instrumentation must never label `semaphore_wait_ms` as `internal_connection_pool_wait_ms`.

### Why Reuse the Same Client Instance?

Creating a fresh `HttpClient.newHttpClient()` per business operation wastes connection caches, TLS state, and resources. Reuse one instance aligned with lifecycle, auth, proxy, and security scope. Never share cookie, token, or client-certificate contexts across tenants if doing so breaks isolation.

### Timeouts Must Share an **Overall Deadline**

`connectTimeout` does not automatically limit waiting for a Semaphore permit, executor queue wait, retries, or application parsing. Every operation needs an **overall budget** started at the right milestone (typically when the operation is received), subtracting elapsed time as it progresses.

## 22. Java HttpServer Demo: Server with Bounded Active Work Slots

Build a localhost HTTP server to observe concurrency caps, active work counts, and `503` responses. The example uses JDK 17+, binds strictly to `127.0.0.1:8099`, and has **no real data or business side effects**.

Test contract:

| Endpoint | Meaning |
|---|---|
| `GET /work?delayMs=400&bytes=256` | Sleeps 400 ms, returns 256 bytes; delay 0–1500, bytes 1–4096 |
| `GET /metrics` | JSON reporting started, succeeded, rejected, failed, active, and peak counts |
| Server semaphore | At most 8 handlers inside the work section |
| Server executor | 16 threads, **with its own queue** ahead of the handler |
| No permit free | `503 Service Unavailable` + `Retry-After: 1` per demo contract |

### Code `HttpPoolServerDemo.java`

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.LongAdder;

public final class HttpPoolServerDemo {
    private static final Semaphore SLOTS =
        new Semaphore(8);
    private static final AtomicInteger ACTIVE =
        new AtomicInteger();
    private static final AtomicInteger PEAK =
        new AtomicInteger();

    private static final LongAdder STARTED =
        new LongAdder();
    private static final LongAdder SUCCEEDED =
        new LongAdder();
    private static final LongAdder REJECTED =
        new LongAdder();
    private static final LongAdder FAILED =
        new LongAdder();

    private static long number(
        URI uri, String key, long fallback
    ) {
        String query = uri.getRawQuery();
        if (query == null) return fallback;

        for (String item : query.split("&")) {
            String[] pair = item.split("=", 2);
            if (pair.length == 2 && key.equals(pair[0])) {
                return Long.parseLong(pair[1]);
            }
        }
        return fallback;
    }

    private static void send(
        HttpExchange x, int status,
        String contentType, byte[] bytes
    ) throws IOException {
        x.getResponseHeaders().set(
            "Content-Type", contentType
        );
        x.getResponseHeaders().set(
            "Cache-Control", "no-store"
        );
        x.sendResponseHeaders(status, bytes.length);

        try (var out = x.getResponseBody()) {
            out.write(bytes);
        }
    }

    private static void text(
        HttpExchange x, int status, String message
    ) throws IOException {
        send(x, status, "text/plain; charset=utf-8",
            message.getBytes(StandardCharsets.UTF_8));
    }

    private static void work(HttpExchange x) {
        STARTED.increment();
        boolean acquired = false;

        try {
            if (!"GET".equals(x.getRequestMethod())) {
                x.getResponseHeaders().set("Allow", "GET");
                text(x, 405, "GET required");
                return;
            }

            final long delayMs;
            final long byteCount;

            try {
                delayMs = number(
                    x.getRequestURI(), "delayMs", 400
                );
                byteCount = number(
                    x.getRequestURI(), "bytes", 256
                );
            } catch (NumberFormatException error) {
                text(x, 400, "Invalid number");
                return;
            }

            if (delayMs < 0 || delayMs > 1500
                    || byteCount < 1 || byteCount > 4096) {
                text(x, 400, "Outside demo limits");
                return;
            }

            acquired = SLOTS.tryAcquire();
            if (!acquired) {
                REJECTED.increment();
                x.getResponseHeaders().set(
                    "Retry-After", "1"
                );
                text(x, 503, "Active work capacity full");
                return;
            }

            int activeNow = ACTIVE.incrementAndGet();
            PEAK.accumulateAndGet(
                activeNow, Math::max
            );

            // Thread.sleep simulates a waiting workload,
            // NOT CPU-bound business work.
            Thread.sleep(delayMs);

            byte[] bytes = new byte[(int) byteCount];
            Arrays.fill(bytes, (byte) 'x');
            send(x, 200,
                "application/octet-stream", bytes);
            SUCCEEDED.increment();

        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            FAILED.increment();
            try {
                text(x, 503, "Interrupted");
            } catch (IOException ignored) {
                // Caller may have closed transport.
            }
        } catch (IOException error) {
            FAILED.increment();
            System.err.println(
                "Response delivery failed: "
                + error.getClass().getSimpleName()
            );
        } finally {
            if (acquired) {
                ACTIVE.decrementAndGet();
                SLOTS.release();
            }
            x.close();
        }
    }

    private static void metrics(HttpExchange x)
        throws IOException {
        if (!"GET".equals(x.getRequestMethod())) {
            text(x, 405, "GET required");
            return;
        }

        String json = "{"
            + "\"started\":" + STARTED.sum() + ","
            + "\"succeeded\":" + SUCCEEDED.sum() + ","
            + "\"rejected\":" + REJECTED.sum() + ","
            + "\"failed\":" + FAILED.sum() + ","
            + "\"active\":" + ACTIVE.get() + ","
            + "\"peakActive\":" + PEAK.get()
            + "}";

        send(x, 200, "application/json",
            json.getBytes(StandardCharsets.UTF_8));
    }

    public static void main(String[] args)
        throws Exception {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8099), 0
        );

        server.createContext("/work",
            HttpPoolServerDemo::work);

        server.createContext("/metrics", x -> {
            try {
                metrics(x);
            } finally {
                x.close();
            }
        });

        server.setExecutor(
            Executors.newFixedThreadPool(16)
        );
        server.start();

        System.out.println(
            "Demo at http://127.0.0.1:8099/work"
        );
        // Stop with Ctrl+C after testing.
    }
}
```

### How to Run

In terminal A:

```bash
java --add-modules jdk.httpserver HttpPoolServerDemo.java
```

In terminal B:

```bash
curl --silent --show-error --include \
  --max-time 3 \
  'http://127.0.0.1:8099/work?delayMs=400&bytes=256'

curl --silent --show-error \
  'http://127.0.0.1:8099/metrics'
```

The server typically returns `200 OK` with 256 `x` characters in the body, plus JSON metrics separately. Client latency is not fixed at exactly 400 ms due to scheduling, transport, and body transfer.

### Simulation Limitations

- `ACTIVE` counts only handlers **that acquired a semaphore permit**, not requests sitting in the socket accept backlog, HTTP server executor queue, or HTTP client.
- `peakActive≤8` reflects the semaphore; **never infer mean in-flight from peak**.
- `Executors.newFixedThreadPool(16)` has a task queue unbounded by the `8`-permit cap. Requests can still queue **before entering the handler**. This is **not a production server with complete admission control**.
- `Thread.sleep` simulates waiting, not CPU, DB, or TLS work.
- `succeeded` increments when the server finishes writing without throwing IOException, **which does not prove the final browser parsed/validated the full body**.
- There is no authentication, TLS, client identity, database, per-tenant quota, request body validation, or real tracing.
- Run on loopback only with a few dozen GETs; never expose this server to the Internet.

## 23. Java HttpClient Demo: Measuring **Application Permit Wait** and Deadlines

The client example spawns **24 tasks** across up to **12 worker threads**, yet limits **4 active HTTP calls** via `Semaphore(4, true)`. Each task has an overall budget of 2,400 ms measured **from executor submission**, including time spent waiting for a worker and semaphore.

Inside each task:

1. Compute **executor queue wait** from submission time;
2. If the deadline already expired, do not send HTTP;
3. Wait on the semaphore for at most **250 ms**, or less if remaining budget is tighter;
4. After acquiring the permit, recompute remaining budget;
5. Set `HttpRequest.timeout` below remaining budget, reserving a 100 ms margin;
6. Read the entire 256-byte body with `BodyHandlers.ofByteArray()`;
7. Release the permit in `finally` across success, `503`, and timeouts.

**Important:** The Semaphore is a **client-side bulkhead** added by the demo; it **does not measure JDK HttpClient's internal connection acquisition queue**. Both queues can exist concurrently.

### Code `BoundedHttpPoolClientDemo.java`

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class BoundedHttpPoolClientDemo {
    private static final URI URL = URI.create(
        "http://127.0.0.1:8099/work?delayMs=400&bytes=256"
    );

    private static final long BUDGET_NS =
        Duration.ofMillis(2400).toNanos();

    private static final Semaphore BULKHEAD =
        new Semaphore(4, true);

    private static final HttpClient CLIENT =
        HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(1))
            .followRedirects(HttpClient.Redirect.NEVER)
            .version(HttpClient.Version.HTTP_1_1)
            .build();

    record Outcome(
        int index,
        String kind,
        int status,
        long queueMs,
        long permitWaitMs,
        long totalMs
    ) {}

    static long ms(long nanos) {
        return TimeUnit.NANOSECONDS.toMillis(
            Math.max(0, nanos)
        );
    }

    static Outcome outcome(
        int index, String kind, int status,
        long submitted, long queueMs, long permitMs
    ) {
        return new Outcome(
            index, kind, status, queueMs, permitMs,
            ms(System.nanoTime() - submitted)
        );
    }

    static Outcome one(
        int index, long submitted
    ) {
        long enteredAt = System.nanoTime();
        long queueMs = ms(enteredAt - submitted);
        long permitMs = 0;
        boolean acquired = false;

        try {
            long remaining = BUDGET_NS -
                (System.nanoTime() - submitted);

            if (remaining <=
                    TimeUnit.MILLISECONDS.toNanos(100)) {
                return outcome(
                    index, "EXPIRED_IN_QUEUE", 0,
                    submitted, queueMs, 0
                );
            }

            long maxWaitNs = Math.min(
                TimeUnit.MILLISECONDS.toNanos(250),
                remaining -
                    TimeUnit.MILLISECONDS.toNanos(100)
            );

            long waitStarted = System.nanoTime();
            acquired = BULKHEAD.tryAcquire(
                maxWaitNs, TimeUnit.NANOSECONDS
            );
            permitMs = ms(
                System.nanoTime() - waitStarted
            );

            if (!acquired) {
                return outcome(
                    index, "BULKHEAD_ACQUIRE_TIMEOUT", 0,
                    submitted, queueMs, permitMs
                );
            }

            // Remaining budget MUST be computed after queue and acquire.
            remaining = BUDGET_NS -
                (System.nanoTime() - submitted);

            long callNs = Math.min(
                TimeUnit.MILLISECONDS.toNanos(1500),
                remaining -
                    TimeUnit.MILLISECONDS.toNanos(100)
            );

            if (callNs <= 0) {
                return outcome(
                    index, "EXPIRED_AFTER_ACQUIRE", 0,
                    submitted, queueMs, permitMs
                );
            }

            HttpRequest request = HttpRequest.newBuilder()
                .uri(URL)
                .timeout(Duration.ofNanos(callNs))
                .GET()
                .build();

            HttpResponse<byte[]> response = CLIENT.send(
                request,
                HttpResponse.BodyHandlers.ofByteArray()
            );

            int status = response.statusCode();
            if (status == 200 &&
                    response.body().length == 256) {
                return outcome(
                    index, "OK", status,
                    submitted, queueMs, permitMs
                );
            }

            return outcome(
                index, "HTTP_OR_BODY_ERROR", status,
                submitted, queueMs, permitMs
            );

        } catch (HttpTimeoutException error) {
            return outcome(
                index, "REQUEST_TIMEOUT", 0,
                submitted, queueMs, permitMs
            );

        } catch (IOException error) {
            return outcome(
                index, "NETWORK_ERROR", 0,
                submitted, queueMs, permitMs
            );

        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            return outcome(
                index, "INTERRUPTED", 0,
                submitted, queueMs, permitMs
            );

        } finally {
            if (acquired) BULKHEAD.release();
        }
    }

    public static void main(String[] args)
        throws Exception {
        ExecutorService executor =
            Executors.newFixedThreadPool(12);

        List<Future<Outcome>> futures =
            new ArrayList<>();

        long batchStarted = System.nanoTime();

        for (int index = 0; index < 24; index++) {
            final int requestIndex = index + 1;
            final long submitted = System.nanoTime();

            futures.add(executor.submit(
                (Callable<Outcome>)
                    () -> one(requestIndex, submitted)
            ));
        }

        int success = 0;
        int acquireTimeout = 0;
        int requestTimeout = 0;
        int other = 0;

        for (Future<Outcome> future : futures) {
            Outcome sample = future.get();

            System.out.printf(
                Locale.ROOT,
                "#%02d kind=%s status=%d "
                    + "executorQueue=%dms "
                    + "permitWait=%dms total=%dms%n",
                sample.index(), sample.kind(),
                sample.status(), sample.queueMs(),
                sample.permitWaitMs(), sample.totalMs()
            );

            switch (sample.kind()) {
                case "OK" -> success++;
                case "BULKHEAD_ACQUIRE_TIMEOUT" ->
                    acquireTimeout++;
                case "REQUEST_TIMEOUT" ->
                    requestTimeout++;
                default -> other++;
            }
        }

        executor.shutdown();

        double seconds =
            (System.nanoTime() - batchStarted)
            / 1_000_000_000.0;

        System.out.printf(
            Locale.ROOT,
            "24 requests, elapsed=%.3fs "
                + "success=%d acquire_timeout=%d "
                + "request_timeout=%d other=%d "
                + "success_RPS=%.2f%n",
            seconds, success, acquireTimeout,
            requestTimeout, other,
            success / seconds
        );
    }
}
```

### Running

Keep `HttpPoolServerDemo.java` running in terminal A. In terminal B:

```bash
java BoundedHttpPoolClientDemo.java
```

Read the output and compare against server `/metrics`.

**Output varies with scheduling, with no fixed output**: some requests acquire permits and return `200`; others hit **bulkhead acquisition timeout** before any network call; some tasks sitting in the executor queue may hit the overall deadline.

### Three Milestones That Must Be Distinguished

| Demo Field | Measured From Where? | Does Not Represent |
|---|---|---|
| `executorQueueMs` | Task submitted → worker thread begins running | Actual HTTP connection pool wait |
| `permitWaitMs` | `Semaphore.tryAcquire` start → acquired or timed out | JDK internal connection acquisition |
| `totalMs` | Task submitted → task produces Outcome | Browser end-user latency or server handler duration |

`request.timeout` is computed from remaining budget **after permit acquisition**, never granting another 2,400 ms to the attempt. When no permit is free, no new HTTP request is opened, so server `started` can be less than 24.

### Limitations of the Client Demo

- `Executors.newFixedThreadPool(12)` has an **unbounded executor queue by executor type**; the demo submits only **24 tasks**, keeping work finite. Production should use **bounded work queues** and explicit cancellation.
- `Semaphore(4, true)` is purely the application's admission guard and **does not dictate `HttpClient`'s max HTTP sockets or streams**.
- `Outcome.status=0` is a sentinel value **in the Java object**, **not HTTP status code 0** on the wire.
- `BodyHandlers.ofByteArray()` fits the **256-byte demo body**; large bodies require size caps and streaming.
- Java timeouts do not guarantee server work stops immediately; the GET demo has no side effects. Never swap in a payment POST with uncontrolled retries.
- Running 24 requests is too small to assess production p99 or real infrastructure capacity.

## 24. Browser Fetch: Limiting In-Flight Requests Instead of Piling Them Up

Browsers manage their own connection/stream scheduling, mostly **without exposing public APIs for apps to set max sockets per origin**. JavaScript should bound **how many requests the application itself launches** and remaining deadlines, rather than assuming direct visibility into the internal connection pool.

If you open `http://127.0.0.1:8099/metrics` in a browser, you can run the following in DevTools Console; `/work` is same-origin so no CORS is needed:

```javascript
async function boundedFetchDemo({
  maxInFlight = 4,
  total = 12
} = {}) {
  if (!Number.isInteger(maxInFlight) ||
      maxInFlight < 1 || maxInFlight > 4 ||
      !Number.isInteger(total) ||
      total < 1 || total > 20) {
    throw new Error("Outside safe localhost limits");
  }

  let next = 0;
  const samples = [];
  const batchStart = performance.now();

  async function worker() {
    while (true) {
      const index = next++;
      if (index >= total) return;

      const started = performance.now();

      try {
        const response = await fetch(
          "/work?delayMs=400&bytes=256",
          {
            method: "GET",
            cache: "no-store",
            signal: AbortSignal.timeout(2000)
          }
        );

        // Read full body so the request genuinely completes.
        const bytes =
          (await response.arrayBuffer()).byteLength;

        samples.push({
          index,
          status: response.status,
          bytes,
          elapsedMs: performance.now() - started,
          success: response.status === 200 &&
                   bytes === 256
        });

      } catch (error) {
        samples.push({
          index,
          status: null,
          bytes: 0,
          elapsedMs: performance.now() - started,
          success: false,
          error: error?.name ?? "network error"
        });
      }
    }
  }

  await Promise.all(Array.from(
    { length: maxInFlight },
    () => worker()
  ));

  const seconds =
    (performance.now() - batchStart) / 1000;

  const successful = samples.filter(x => x.success);
  const failed = samples.length - successful.length;

  const summary = {
    attempted: samples.length,
    maxInFlight,
    success: successful.length,
    failed,
    elapsedSeconds: Number(seconds.toFixed(3)),
    successfulRps: Number(
      (successful.length / seconds).toFixed(2)
    )
  };

  console.table(summary);
  return { summary, samples };
}

await boundedFetchDemo({
  maxInFlight: 4,
  total: 12
});
```

### Reading the Results Properly

- `maxInFlight=4` caps **Fetch promises launched concurrently by this code**, not directly TCP/QUIC connections or server threads.
- `await response.arrayBuffer()` includes body read inside client elapsed time.
- Browsers may use HTTP/1.1 or HTTP/2/3 depending on the server; the JDK `HttpServer` demo serves plain HTTP/1.1 on loopback.
- `AbortSignal.timeout(2000)` is a browser-side timeout **per GET**, not a Java server timeout.
- `response.status=503` is a real HTTP response; Fetch exceptions on aborts or network errors **do not mean HTTP status 504**.
- Closing the browser tab may leave backend work running briefly; the Java server demo does not detect disconnects mid-`Thread.sleep`.

### Resource Timing for Connection Phases

On a same-origin page, `PerformanceResourceTiming` exposes `domainLookupStart/End`, `connectStart/End`, `secureConnectionStart`, `requestStart`, and `responseStart/End`. Yet on reused connections, DNS/connect phases can report near-0 durations; **browser privacy, caching, and CORS/Timing-Allow-Origin** also affect visibility. Never treat `connect=0` as proof the internal HTTP client pool had no queue.

## 25. `curl`: Measures Connection Setup, Yet Cannot Always Measure Pool Acquire

`curl --write-out` provides helpful milestones:

```bash
curl --http1.1 --silent --show-error \
  --connect-timeout 1 \
  --max-time 3 \
  --output /dev/null \
  --write-out 'http=%{http_code} exit=%{exitcode} new_conn=%{num_connects} dns=%{time_namelookup}s connect=%{time_connect}s ttfb=%{time_starttransfer}s total=%{time_total}s bytes=%{size_download}\n' \
  'http://127.0.0.1:8099/work?delayMs=400&bytes=256'
```

| Variable | Meaning |
|---|---|
| `time_namelookup` | Name resolution completion milestone per curl |
| `time_connect` | Remote connect milestone per curl |
| `time_appconnect` | TLS/application handshake milestone when applicable |
| `time_starttransfer` | First response byte milestone |
| `time_total` | Total transfer duration per curl |
| `num_connects` | New connections created by curl in the transfer |
| `http_code` | HTTP response status if present |
| `exitcode` | Curl exit code, distinct from HTTP status |
| `size_download` | Downloaded body bytes reported by curl |

**All `time_*` values are cumulative milestones**; never sum them to compute total. For instance, DNS and connect sit inside `time_starttransfer`.

### Testing Reuse Within **One curl Invocation**

Two curl commands in separate shell processes **do not share libcurl's connection cache by default**. To observe same-process reuse:

```bash
curl --http1.1 --silent --show-error \
  --output /dev/null \
  --write-out 'new_conn=%{num_connects} total=%{time_total}s\n' \
  'http://127.0.0.1:8099/work?delayMs=100&bytes=256' \
  --output /dev/null \
  'http://127.0.0.1:8099/work?delayMs=100&bytes=256'
```

When server/client keep the HTTP/1.1 connection alive, the first transfer **may** show `num_connects=1` and the second `0`. No output is guaranteed: server/proxy/OS may close the socket or policy may disallow reuse.

### Testing a Bounded Number of Parallel Requests

If your curl build supports parallel transfers:

```bash
curl --http1.1 --parallel --parallel-max 4 \
  --silent --show-error \
  --output /dev/null \
  'http://127.0.0.1:8099/work?delayMs=400&bytes=256' \
  --output /dev/null \
  'http://127.0.0.1:8099/work?delayMs=400&bytes=256' \
  --output /dev/null \
  'http://127.0.0.1:8099/work?delayMs=400&bytes=256' \
  --output /dev/null \
  'http://127.0.0.1:8099/work?delayMs=400&bytes=256'
```

Tests only **four localhost requests**. It can open multiple HTTP/1.1 connections to run in parallel; with HTTP/2/3, stream behavior differs. `--parallel-max` is **a cap on that curl invocation**, not on server semaphores or database pools.

### Curl Cannot Reveal Internal Acquisition Wait Inside a Java Client

`curl` and `java.net.http.HttpClient` maintain separate connection managers. Even though curl reports `num_connects`, it **cannot measure the connection wait queue inside a separate Java process**. Instrument the actual client/service instead.

**Windows PowerShell:** in some environments `curl` is an alias, so call `curl.exe`. To discard body output, use `--output NUL` instead of Bash's `/dev/null`.

## 26. Observability: Finding **Where a Pool Exhausts** Requires Measuring Phases Separately

Operational questions to answer:

1. Are requests **waiting on a pool** or already sent over the network?
2. Did the pool hit its **global cap**, **per-route cap**, or **stream-slot cap**?
3. Are connections busy due to slow server processing, slow body downloads, long polling, or **leaks**?
4. Is the client **opening/closing connections constantly**?
5. Which pool runs out first: HTTP client, gateway upstream, server executor, or DB pool?
6. How many attempts timed out **before the request ever left the client**?

### Essential Metrics Table

| Conceptual Metric | Type | Meaning |
|---|---|---|
| `http_client_pool_active_connections` | Gauge | Active connections in client scope |
| `http_client_pool_idle_connections` | Gauge | Idle connections in pool |
| `http_client_pool_pending_requests` | Gauge | Requests awaiting a pool resource |
| `http_client_acquire_duration_seconds` | Histogram | Time to acquire a lease/slot |
| `http_client_acquire_timeouts_total` | Counter | Attempts failing to acquire a resource in time |
| `http_client_new_connections_total` | Counter | Connection creation / churn |
| `http_client_connection_lifetime_seconds` | Histogram | How long connections stay alive |
| `http_client_connection_reuse_total` | Counter | Requests reusing existing connections |
| `http_client_connect_duration_seconds` | Histogram | TCP/QUIC connect time |
| `http_client_tls_handshake_duration_seconds` | Histogram | TLS handshake time |
| `http_client_in_flight_requests` | Gauge | HTTP requests sent/active within boundary |
| `http_client_streams_active` | Gauge | Active HTTP/2/3 streams |
| `http_client_request_duration_seconds` | Histogram | Full HTTP exchange latency per definition |
| `http_client_response_body_bytes` | Histogram/counter | Response size |
| `http_client_body_incomplete_total` | Counter | Headers/status arrived without complete body |
| `server_executor_queue_depth` | Gauge | Tasks waiting to run on server |
| `db_pool_active/idle/pending` | Gauges | DB pool bottlenecks |
| `http_requests_by_status_total` | Counter | 200/429/503/504 etc. |
| `client_timeout_by_stage_total` | Counter | Acquire/connect/headers/body/total |
| `retry_attempts_per_operation` | Histogram | Retry amplification |

These are **illustrative metric names**, not all mandatory OpenTelemetry semantic conventions. In practice, JDK 17 `HttpClient` may **not expose full internal pool metrics via public APIs**. When internal metrics are unavailable, add appropriate instrumentation or use a library exposing official hooks/metrics; **never name `Semaphore.tryAcquire` wait as `pool_wait_ms` and claim it is the actual pool lease time**.

### Illustrative Tracing Span

```text
operation_id=quote-874
route=/inventory/{sku}
client=http-client-A
protocol=http/1.1
attempt=1
executor_queue_ms=60
bulkhead_wait_ms=180
internal_pool_wait_ms=unknown
dns_ms=0
connect_ms=0
tls_ms=0
upstream_response_wait_ms=140
body_read_ms=20
http_status=200
response_body_complete=true
overall_elapsed_ms=400
```

**`internal_pool_wait_ms=unknown` is honest telemetry** when a library lacks that measurement, far better than subtracting `total - handler` and pretending the result is exact.

### Disciplined Labels

Appropriate labels: service name, **route template**, operation type, HTTP version, region, result class, normalized pool name. Never embed full URLs with IDs, user IDs, request IDs, access tokens, or queries containing credentials into labels—**unbounded cardinality** and data leaks follow.

## 27. Reading Charts Together: Latency, Throughput, Pool Wait, and Errors

A hypothetical dataset:

| Offered RPS | Successful RPS | Client p95 | Acquire p95 | Pending Peak | HTTP 503 |
|---:|---:|---:|---:|---:|---:|
| 30 | 30 | 80 ms | 2 ms | 1 | 0 |
| 60 | 59 | 140 ms | 20 ms | 12 | 1 |
| 90 | 85 | 600 ms | 250 ms | 75 | 5 |
| 130 | 84 | 1,700 ms | 900 ms | 230 | 46 |

The table is illustrative only. When offered rate climbs from 90 to 130 while successful RPS stalls and acquire wait, pending count, and errors surge, the system is **near or past capacity** for this workload. Never raise the pool to 1,000 without understanding backend throughput caps and downstream queues.

### Common p95 Misinterpretation

If pool acquisition timeout is set to 200 ms, slower requests get **rejected** and never enter the **successful requests** latency histogram. Success p95 can drop while overall user experience deteriorates.

Always view together:

- Offered requests/s, completed responses/s, and **successful operations/s**;
- Pool acquisition timeout counts;
- Transport errors, `429/503/504`, and local timeouts;
- Mean/p50/p95/p99 latency with population and window;
- Active/pending/idle connections and streams;
- Response body completion and sizes;
- Downstream queues, DB capacity, and CPU.

### In-Flight Requests and Little's Law Require the Same Boundary

Never divide **CDN edge RPS** by **DB service handler latency** to compute client pool concurrency. `L=λW` is meaningful only when `L`, `λ`, and `W` are measured at the **same system boundary**, in steady state, using **means**.

## 28. NGINX Upstream Keepalive: Reuse Is Not an Active Concurrency Limit

A reverse proxy can **retain idle upstream connections** to avoid opening a fresh TCP connection for every request to the application. Illustrative NGINX configuration for **learning** (do not copy verbatim to production):

```nginx
upstream local_inventory {
    server 127.0.0.1:8099;

    # Example: cache up to 16 idle upstream connections
    # per worker per NGINX semantics/config/version.
    keepalive 16;
}

server {
    listen 8080;

    location /work {
        proxy_pass http://local_inventory;
        proxy_http_version 1.1;
        proxy_set_header Connection "";

        proxy_connect_timeout 2s;
        proxy_read_timeout 5s;
        proxy_send_timeout 5s;
    }
}
```

### Reading `upstream keepalive 16` Correctly

- This is **not a cap limiting total active upstream requests to at most 16**.
- It governs **caching idle keepalive upstream connections** per worker/context per version semantics.
- Active connections can exceed the cached idle count; separate directives are needed to bound concurrency/admission.
- Reverse proxy → upstream connections are **a separate pool** from browser → reverse proxy connections.
- `proxy_read_timeout` usually measures **intervals between successive reads from upstream**, not an absolute total request deadline.
- If NGINX/the gateway queues requests while the backend is overloaded, raising keepalive will not cure a DB bottleneck.

### In a Production System

You must coordinate:

1. NGINX worker count, upstream idle cache, and backend keep-alive;
2. Active connection limits and upstream drain/health policies;
3. Gateway request queues and overload policies;
4. Connect timeouts, read-idle timeouts, and overall deadlines;
5. Public-facing HTTP/2/3 behavior;
6. Per-hop TLS termination and connection reuse.

**Never inspect `netstat` on one host alone** and claim you know total in-flight HTTP requests across the path. Multiple proxies, instances, and multiplexed streams may exist.

## 29. Retry Storms, Circuit Breakers, and Bulkheads

When a pool runs out of slots, callers may retry:

```text
Original requests: 100
Client retries each twice: +200 attempts
Gateway also retries upstream twice:
    total downstream attempts can multiply several-fold
```

If every request retries immediately, **pool exhaustion turns into a prolonged outage**.

### Principled Retries

- **Classify errors:** an acquire timeout may reflect local capacity, unlike an origin `503`; handling can differ.
- **Honor overall deadlines:** every attempt and backoff uses remaining time budget.
- **Exponential backoff + jitter:** desynchronizes retries.
- **Retry budget/quota:** never allow unlimited attempts.
- **Circuit breaker:** sheds calls to clearly failing/overloaded downstreams.
- **Bulkhead:** isolates concurrency per group so a slow service cannot starve shared resources.
- **Idempotency:** retrying side-effecting `POST`/`PATCH` requires a proper contract, never relying on timeouts alone.
- **Cancellation cleanup:** drop expired waiters so stale work does not crush the pool.

### Circuit Breakers Do Not Replace Pool Capacity

A circuit breaker decides **whether to attempt calling downstream** based on error/health state; a pool manages **connection/stream resources**. The two complement each other but are not interchangeable. Open circuit breakers also need half-open probe policies so all clients do not probe simultaneously.

### Priority Order of Remedies

1. **Eliminate leaked/stuck response streams**.
2. Measure acquisition wait, queues, and connection churn to find what holds slots too long.
3. Enforce bounded concurrency, queues, deadlines, and overload policies.
4. Optimize the backend (DB, CPU, caching, response sizes) if it is the bottleneck.
5. Tune pool sizes **with before/after measurements**.
6. Add retries, circuit breakers, and fairness aligned with contracts without overcomplicating before knowing the cause.

## 30. Connection Pool Security and Isolation

Pools can hold connections bound to **security contexts**, proxies, TLS settings, and state:

- TLS client certificates, trust stores, and hostname validation;
- SNI, ALPN, and HTTP/2 connection coalescing;
- Proxy credentials and routing;
- Client-level cookie managers or authorization policies;
- Tenant-specific network policies;
- Connection-level authentication in certain protocols/implementations.

**Never merge connection pools across tenants or different client certificates just to save handshakes** if doing so risks cross-tenant access leaks. A shared Java `HttpClient` can be safe when each request supplies proper auth headers and keeps isolation, yet you **must control** cookie managers, redirects, proxies, and credential sources; never assume every context is safe to share.

### Redirects and SSRF

A backend HTTP client asked to fetch arbitrary URLs faces SSRF risks. Enforce origin/IP/redirect allowlists, never auto-forward bearer tokens to new hosts, and never rely on connection coalescing to skip hostname verification.

### Load Testing and Safety Guardrails

Test concurrency, timeouts, and overload strictly on **localhost or authorized staging**, using small request counts and finite budgets. Never try to provoke port exhaustion or thousands of open sockets against public services. This demo intentionally caps at 24 Java GETs and 12 Fetch GETs.

## 31. Connection Pool Test Matrix

| Case | How to Test | Result / Behavior to Verify |
|---|---|---|
| **A. Sequential reuse** | Two GETs in same client/process | Connection can be reused when response completes |
| **B. New client per request** | Create new client a few times on localhost | Potential rise in connection churn |
| **C. Exhaust application permits** | More tasks than `Semaphore(4)` | `BULKHEAD_ACQUIRE_TIMEOUT` before HTTP |
| **D. Exhaust server permits** | Over 8 active `/work` calls | Server may return `503` per policy |
| **E. Long executor queue** | 24 tasks, 12 workers | Executor queue time differs from permit wait |
| **F. Deadline expires in queue** | Tight budget, long task wait | No HTTP call sent past deadline |
| **G. Unclosed body stream** | Controlled bad client on streaming response | Slot/connection held; cleanup needed |
| **H. Complete body** | Read full 256-byte response | Client validates body before releasing bulkhead |
| **I. Idle connection closed** | Wait past idle timeout in staging | Opens fresh connection or retries safely |
| **J. Rolling deploy** | Backend drains / sends GOAWAY cleanly | Reconnect/cleanup without retry storm |
| **K. DNS IP change** | Controlled service discovery test | Pool/DNS lifecycle does not pin dead endpoint forever |
| **L. Per-route pool** | One hot route, one normal route | No unexpected starvation across routes |
| **M. Per-tenant fairness** | Tenant A heavy load, B light | B's quota and latency stay protected |
| **N. HTTP/2 stream cap** | Cap concurrent streams in staging | Pending streams not misdiagnosed as TCP pool leak |
| **O. HTTP/3 QUIC idle** | Idle connection close | Do not mistake QUIC reset for HTTP 504 |
| **P. Gateway upstream pool** | Proxy between caller and backend | Separate client→proxy vs. proxy→backend timings |
| **Q. DB pool exhausted** | Cap DB sessions in test | Growing HTTP pool does not cure DB pool wait |
| **R. `429` vs. `503`** | Trigger quota vs. full work slots in staging | Classify admission policies accurately |
| **S. Local connect timeout** | Route to unreachable test endpoint | Do not label as HTTP 504 |
| **T. GET timeout** | Caller times out before server finishes | Request may keep running on backend |
| **U. Side-effecting POST** | Idempotency/reconciliation contract test | No blind replay when response drops |
| **V. Incomplete response body** | Cut stream mid-transfer in staging | Do not record success on `200` headers alone |
| **W. Cache hit/miss** | Compare cached vs. origin paths | Origin RPS and pool saturation differ |
| **X. Retry overload** | 429/503 with Retry-After, multiple callers | Backoff/jitter avoids synchronized storms |
| **Y. Bounded load** | Under 24 localhost requests | No impact outside test scope |

### Acceptance Criteria

A solid implementation must demonstrate that:

- Pools never hold **leases/streams** indefinitely after timeouts, cancellations, or exceptions;
- **Acquisition wait and queue depth** are instrumented and bounded;
- Expired-deadline requests **are not dispatched late** once a slot opens;
- Overload behavior is consistent and avoids retry storms;
- Per-route/tenant fairness holds reasonably;
- Resource usage (FDs, memory, CPU, TLS handshakes, DB connections) stays stable under target load;
- Real HTTP statuses, local errors, and business outcomes are categorized separately.

## 32. Common Mistakes

| Mistake | Consequence | Right Approach |
|---|---|---|
| "Raising pool from 20 to 500 must be faster" | Pushes overload onto DB/backend | Measure success RPS/latency/resources; find bottleneck |
| Confusing pool wait with DNS/connect | Tunes wrong timeout or address | Separate acquire, connect, and response |
| `connectTimeout` = `connectionRequestTimeout` | Fails to bound acquire queue | Use the right library-specific timeout |
| Assuming JDK `HttpClient` has `setMaxConnectionsPerRoute` | Method does not exist in JDK 17 public API | Use appropriate library/hooks or app bulkhead |
| Treating `Semaphore` wait as actual HTTP pool wait | Misleading metric | Name it `application_bulkhead_wait` |
| Unbounded pending queue | Memory and tail latency blow up | Bounded queue, deadlines, fail fast |
| Granting a fresh timeout after acquire | Exceeds overall deadline | Compute remaining budget right before call |
| Retrying full pool immediately without pause | Retry storm | Bounded retries, backoff, jitter |
| Forgetting to release permit on error paths | Slowly exhausts pool | `try/finally` / structured cleanup |
| Leaving `InputStream` unclosed | Ties up stream/socket resources | `try-with-resources` |
| `ofByteArray` on GB-scale responses | Heap exhaustion / OOM | Byte caps and streaming |
| Many HTTP/2 streams = many TCP connections | Wrong concurrency diagnosis | Measure stream slots and connections separately |
| Treating HTTP/3 connections as TCP sockets | Wrong protocol layer | Inspect QUIC state and streams |
| Enlarging HTTP pool to fix DB pool wait | More handlers block on DB | Fix DB bottleneck / concurrency limits |
| Using peak concurrency as mean `L` | Misapplies Little's Law | Use mean in-flight at consistent scope |
| Sending `Connection: close` in HTTP/2 | Violates protocol semantics | Use hop-by-hop headers properly in HTTP/1.x |
| Disabling TLS verify to cut pool latency | MITM vulnerability | Keep certificate verification enabled |
| Keeping idle sockets forever | FD/memory usage, stale connections | Tune idle/max lifetimes |
| Treating NGINX `proxy_read_timeout` as overall deadline | Streaming requests can outlive it | Separate read-idle vs. total deadline |
| Origin `503` = client acquire timeout | Misidentifies error source | Separate HTTP statuses from local exceptions |
| Client timeout = gateway `504` | Misleading logs | Log 504 only when actually received |
| Server wrote body = browser parsed it | Premature success reporting | Measure client full-body/integrity metrics |
| CDN cache hit = origin handles equal RPS | Origin may not even be called | Measure edge and origin separately |
| Dropping failed requests from all p95s | Survivorship bias | Report latency alongside errors/timeouts |
| Testing port exhaustion on production | Outage risk | Test only bounded staging/loopback |

## 33. Self-Check Exercises

**Question 1.** What two problems is an HTTP connection pool designed to solve?

**Answer:** Reusing connections to cut repeated transport/TLS setup overhead, while managing and bounding resources and concurrency per policy.

**Question 2.** An HTTP/1.1 pool has 8 sockets, where each socket serves one active request at a time. Roughly how many active requests can run at once under that model?

**Answer:** Roughly 8, excluding queued requests or opening extra sockets. This number does not apply directly to HTTP/2/3 streams.

**Question 3.** An HTTP/2 connection carries 100 active streams; must there be 100 TCP connections?

**Answer:** No. One TCP/TLS connection can carry many streams if limits allow.

**Question 4.** An acquisition timeout occurs when the pool has no free slots. Has the HTTP server definitely received the request?

**Answer:** Not necessarily; the client may not have sent any HTTP bytes yet. Never fabricate an HTTP status.

**Question 5.** Why doesn't increasing `connectTimeout` directly fix long `acquire wait`?

**Answer:** Connect timeout bounds opening a new connection; pool acquisition wait happens while waiting for a resource/slot, possibly before any connect starts.

**Question 6.** A client sees a steady 50 requests/s with a mean request time of 200 ms in the system. Roughly what mean in-flight count does Little's Law predict?

**Answer:** `L = 50 × 0.2 = 10 requests`, assuming consistent scope and steady state.

**Question 7.** A pool has 20 exclusive slots with a 400 ms mean slot hold time. Roughly what is the ideal throughput under the simple model?

**Answer:** `20 / 0.4 = 50 requests/s` if enough offered load exists and no other bottleneck limits it.

**Question 8.** With `maxTotal=100` and `maxPerRoute=20`, route A currently uses 20 slots while total pool usage is 25. Can route A definitely acquire 10 more slots?

**Answer:** No. The per-route cap is already hit even though global capacity remains.

**Question 9.** Why must pending queues also be bounded, not just active connections?

**Answer:** Unbounded queues retain memory/context, inflate latency, and risk dispatching stale work past deadlines, causing resource exhaustion.

**Question 10.** A `BodyHandlers.ofInputStream()` body stream is returned, yet code neither reads nor closes it. What is the risk?

**Answer:** Stream/socket resources can remain held and fail to release/reuse cleanly. Close in both success and error paths.

**Question 11.** Does closing an `InputStream` mid-body guarantee the HTTP/1.1 socket stays reusable?

**Answer:** No. The library may cancel/close the connection because the response was incomplete, though closing still frees resources.

**Question 12.** Is `BodyHandlers.ofByteArray()` suitable for loading a 5 GB file into RAM with no cap?

**Answer:** No. Enforce byte limits and streaming per contract.

**Question 13.** After a rolling deploy, a client hits a reset on a stale connection. Can a GET request be retried?

**Answer:** Yes, under an idempotent retry policy with an overall deadline, bounded attempts, and backoff—never infinite retries.

**Question 14.** When a caller stops waiting on an HTTP request, does the backend server always stop its DB query immediately?

**Answer:** No. Cancellation can be best-effort; drivers/backends might not notice immediately or cannot roll back already-committed work.

**Question 15.** In the Java demo, does `Semaphore(4, true)` mean the JDK's internal HttpClient pool has exactly 4 TCP sockets?

**Answer:** No. It only caps how many application calls enter the HTTP invocation block concurrently.

**Question 16.** `executorQueueMs=100`, `permitWaitMs=200`, server handler 50 ms. Can client total be only 50 ms?

**Answer:** Not within the same operation boundary; the client already spent the queue and permit waits plus network/response overhead.

**Question 17.** Do browsers expose a universal API for JS to set Fetch's "max TCP sockets = 4" for arbitrary origins?

**Answer:** No universal public control exists. Apps can bound **how many Fetch calls they launch concurrently**.

**Question 18.** Why can `Connection: close` reduce reuse in HTTP/1.1?

**Answer:** It signals the connection will not stay open for further exchanges, potentially forcing new TCP/TLS connections.

**Question 19.** Should `Connection: close` be sent arbitrarily in HTTP/2?

**Answer:** No. Connection-specific headers are invalid under HTTP/2 semantics.

**Question 20.** Is NGINX `proxy_read_timeout` guaranteed to equal the total deadline of the whole request?

**Answer:** No. It typically bounds gaps between successive reads from upstream; separate read-idle timeouts from total deadlines.

**Question 21.** Does `upstream keepalive 16` cap total active upstream requests across all of NGINX at 16?

**Answer:** No. It configures cached idle upstream connections per worker/semantics, not a global active concurrency limit.

**Question 22.** A client pool saturates while the origin returns 200 fast when requests actually arrive. Is that contradictory?

**Answer:** No. The client can stall waiting for a slot before hitting the network while the origin handles arriving calls quickly. Measure both client acquire and origin handler.

**Question 23.** Are a server-returned HTTP 503 and a Java local acquire timeout the same thing?

**Answer:** No. 503 is a real HTTP response; a local acquire timeout may send no HTTP request at all.

**Question 24.** Is `curl exit 28` HTTP status 504?

**Answer:** No. Exit 28 is a local timeout; HTTP 504 exists only when a gateway actually returns status 504.

**Question 25.** Raising an HTTP pool to 100 while the DB pool is only 20 can cause what outcome?

**Answer:** More concurrent HTTP requests hit the backend and block on the DB, increasing queues, tail latency, and timeouts without necessarily raising successful throughput.

**Question 26.** Why does `HTTP/2 active_streams` matter when socket counts are small?

**Answer:** One socket can carry many streams; socket count alone hides concurrent request count, buffering, and flow-control usage.

**Question 27.** Can the demo's `peakActive=8` substitute for mean concurrency in `L=λW`?

**Answer:** No. Little's Law requires **mean in-flight** within the same boundary, not peak.

**Question 28.** If an LB expires idle connections, should a client force those connections to stay open at all costs?

**Answer:** No. Configure compatible idle/max-age policies and safe retries, avoiding stale sockets, leaks, and probe storms.

**Question 29.** Pool acquisition is taking too long; will increasing TCP keepalive probes fix it?

**Answer:** No. Pool wait usually reflects busy slots and queueing rather than TCP liveness; measure the actual cause.

**Question 30.** A CDN has a 90% cache hit rate; client HTTP requests rise while origin pool wait falls. Does that make sense?

**Answer:** Yes. The edge serves most traffic from cache, cutting origin load—still measure cache hit/miss and actual origin traffic.

**Question 31.** On a pool acquire timeout, is it safe for an app to auto-retry `POST /payments` with a brand-new operation key?

**Answer:** No. An earlier attempt may have succeeded/committed at another tier; use a stable idempotency key and contract reconciliation.

**Question 32.** To prove pool tuning actually helped, which signal groups must be watched?

**Answer:** Acquisition wait/pending, connections/streams, successful RPS, p95/p99 latency, 429/503/504/timeouts, DB queues, CPU/FD/memory, and connection churn—with consistent workload, response size, and protocol.

## Key Takeaways

- **Connection pools retain reusable connections or stream capacity**, cutting DNS/TCP/QUIC/TLS setup while introducing **resource acquisition queues** and FD/memory overhead.
- **Pool acquisition timeout differs from connect timeout, read/response timeout, and overall deadline.** Failing to get a slot can happen **before sending any HTTP request**, leaving no HTTP status.
- **HTTP/1.1, HTTP/2, and HTTP/3 use distinct concurrency models.** Sockets/QUIC connections, streams, threads, active handlers, and user counts are not interchangeable.
- **Responses require disciplined lifecycles**: read/close bodies across success, error, timeout, and cancellation paths. Forgetting to close `InputStream` leaks pool capacity.
- **Idle timeouts, max lifetimes, and stale connections** must be managed; holding endless idle sockets has real costs too, not just opening new ones.
- **Both pool caps and pending queues must be bounded.** Enforce per-route/per-tenant fairness and bulkheads so one workload cannot starve another.
- **Never enlarge pools blindly when slow.** Oversized pools can push bottlenecks onto DBs, CPUs, gateways, ephemeral ports, or TLS.
- **Overall deadlines include executor queues, acquire waits, and HTTP transfers**; recompute remaining budget before every call and retry instead of granting fresh timeouts after acquiring a slot.
- **Java 17 `HttpClient` lacks public APIs like `setConnectionRequestTimeout` found in other libraries.** A demo `Semaphore` bounds application concurrency, **not internal pool acquisition**.
- Monitor **active/idle/pending, acquire wait, new connections/s, active streams, body completion, latency, success RPS, error rate, and resource usage** together.
- Separate **local failures** (`HttpTimeoutException`, acquire timeouts, `curl exit 28`) from **real HTTP response statuses** (`429`/`503`/`504`).
- Load-test **only in authorized environments with finite requests**, never trying to exhaust file descriptors or ephemeral ports in production.

### References

- [RFC 9110 — HTTP Semantics: methods, status codes, Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9111 — HTTP Caching: cache hit, validators, 304](https://www.rfc-editor.org/rfc/rfc9111.html)
- [RFC 9112 — HTTP/1.1 framing and persistent connections](https://www.rfc-editor.org/rfc/rfc9112.html)
- [RFC 9113 — HTTP/2 streams, flow control, connection management](https://www.rfc-editor.org/rfc/rfc9113.html)
- [RFC 9114 — HTTP/3 streams and connection lifecycle](https://www.rfc-editor.org/rfc/rfc9114.html)
- [RFC 9000 — QUIC transport: streams and connection state](https://www.rfc-editor.org/rfc/rfc9000.html)
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)
- [Java SE 17 — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 17 — HttpRequest.Builder.timeout](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html#timeout(java.time.Duration))
- [Java SE 17 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html)
- [Java SE 17 — HttpServer](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html)
- [Java SE 17 — Semaphore](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Semaphore.html)
- [Java SE 17 — System.nanoTime](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/System.html#nanoTime())
- [MDN — HTTP connection management](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Connection_management_in_HTTP_1.x)
- [MDN — Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API)
- [MDN — AbortSignal.timeout()](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/timeout_static)
- [NGINX — Upstream keepalive and connection management](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#keepalive)
- [NGINX — proxy_read_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_read_timeout)
- [curl — manpage: timing, --parallel, --max-time](https://curl.se/docs/manpage.html)
- [OpenTelemetry — Distributed tracing](https://opentelemetry.io/docs/concepts/signals/traces/)
- [OpenTelemetry — Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/)
- [Google SRE Book — Handling Overload](https://sre.google/sre-book/handling-overload/)
