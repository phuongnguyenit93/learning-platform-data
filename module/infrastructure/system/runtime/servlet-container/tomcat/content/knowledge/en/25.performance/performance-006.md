# Keep-Alive, Long-Lived Connections, and Resource Cost

A Java service on Apache Tomcat can process individual requests quite quickly yet still become slow, drop connections, or run out of resources as client counts rise. Sometimes the cause lies not in Servlet code or the database, but in **how HTTP/TCP connections are created, reused, kept idle, and closed**. A keep-alive setting that is too short triggers heavy TCP/TLS handshakes, whereas a keep-alive that is too long can hold thousands of sockets, file descriptors, and buffers without serving new requests.

Within the **Performance** chapter of module `RUNTIME_SERVLET_CONTAINER_TOMCAT`, this lesson explains HTTP/1.1 persistent connections, how Tomcat NIO/NIO2 manages idle sockets, the parameters `keepAliveTimeout`, `connectionTimeout`, `maxKeepAliveRequests`, `maxConnections`, and `maxThreads`, and how HTTP/2, WebSocket, Servlet async, SSE, and TCP keepalive differ. It also covers estimating resource cost, configuring reverse proxies, observing via JMX/OS, load testing, and production troubleshooting.

**Core message:** keeping connections open reduces connection-setup cost **when those connections will actually be reused**, yet every retained socket also consumes resources. There is no single "best" timeout for every system; the right choice depends on traffic, protocols, topology, resource limits, and latency targets.

Examples use **Apache Tomcat 11.0.29**. Default values are cited from that version's documentation; values inside sample configs are illustrative and **not universal recommendations**. When using Tomcat 9/10, HTTP/2, proxies/CDNs, or different JDKs, verify settings and re-measure.

## 1. Understanding "Keep-Alive" Properly: Three Easily Confused Concepts

### 1.1. HTTP Persistent Connection

In HTTP/1.1, a **persistent connection** lets multiple sequential HTTP requests/responses share **the same TCP connection**. Under RFC 9112, persistence is the default HTTP/1.1 behavior when `Connection: close` is absent and message framing allows safe reuse.

```text
Without reuse:
Client --TCP/TLS-- GET /a --> Server --close
Client --TCP/TLS-- GET /b --> Server --close
Client --TCP/TLS-- GET /c --> Server --close

With reuse:
Client --TCP/TLS-- GET /a --> Server
                  -- GET /b --> Server
                  -- GET /c --> Server
                  -- idle --> eventual close
```

Reuse cuts down TCP handshakes, TLS handshakes, socket/SSL state allocations, and startup overhead across client, proxy, and Tomcat.

### 1.2. TCP Keepalive

**TCP keepalive** is an OS-level mechanism that sends probes after a socket sits idle to detect dead peers. It does **not** mean an HTTP socket is kept open for reusing new requests. OS probe intervals are typically configured at the kernel level and can differ dramatically from Tomcat's `keepAliveTimeout`.

Similarly, `curl --no-keepalive` generally controls **TCP keepalive probes**, not disabling HTTP/1.1 connection reuse. To request no HTTP/1.1 connection reuse, send the `Connection: close` header or configure your HTTP client accordingly.

### 1.3. WebSocket, SSE, and Streaming Connections

"Long-lived connection" can mean three different things:

- **Idle HTTP keep-alive:** the previous request finished, and the socket waits for the next request.
- **Long-running HTTP response:** one request remains active, such as SSE, streaming downloads, or Servlet async.
- **Upgraded WebSocket connection:** HTTP 101 Upgrade switched to bidirectional framing; no longer a sequence of ordinary HTTP/1.1 requests.

These three have different timeouts, buffers, thread usage, and shutdown behavior. Do not tweak `keepAliveTimeout` expecting it to fix WebSocket/SSE disconnects.

### 1.4. Quick Comparison Table

| Concept | Layer | Purpose | Main parameters / mechanisms |
|---|---|---|---|
| HTTP/1.1 persistent connection | HTTP | Reuse a socket across multiple requests | `Connection: close`, `keepAliveTimeout`, `maxKeepAliveRequests` |
| TCP keepalive | TCP/OS | Detect a dead peer after idle time | `SO_KEEPALIVE` and OS TCP settings |
| HTTP/2 connection | HTTP/2 | Multiplex multiple streams over one connection | HTTP/2 `keepAliveTimeout`, stream limits |
| Servlet async/SSE | Servlet/HTTP | One long-lived request, possibly sending data repeatedly | `AsyncContext` timeout, app heartbeat, proxy idle |
| WebSocket | RFC 6455/Jakarta WebSocket | Bidirectional messaging on one connection | WebSocket session idle/read/write timeouts, Ping/Pong |
| TLS session resumption | TLS | Lower cost of new TLS handshakes | TLS session tickets/session IDs per implementation |

## 2. How Do HTTP/1.1 Persistent Connections Work?

### 2.1. HTTP/1.1 Supports Keep-Alive by Default

An HTTP/1.1 request does not need a `Connection: keep-alive` header for the socket to stay open after a response:

```http
GET /orders/42 HTTP/1.1
Host: orders.example.test
Accept: application/json
```

Once the server finishes, if message boundaries are well-defined and neither side requests closure, the client can send the next request over the same connection.

Conversely:

```http
GET /orders/42 HTTP/1.1
Host: orders.example.test
Connection: close
```

signals this is the final request on that connection. The server completes the response and closes per protocol rules. Do not send further requests after sending or receiving `Connection: close`.

### 2.2. Closing After a Response Does Not Mean Truncating In-Flight Data

When deciding not to keep a connection open, Tomcat must finish sending a valid response before closing. Closing a socket mid-body leaves the client with truncated data or a TCP reset.

Under HTTP/1.1, any message on a reusable connection must have unambiguous framing: `Content-Length`, chunked transfer coding, or appropriate framing. The server must never misread leftover bytes from a previous request body as the next request; if a request body cannot be cleanly drained/processed, the connection may have to be closed.

### 2.3. How Many Requests Does One Connection Serve?

Suppose a browser uses one connection sequentially to fetch:

```text
GET /catalog
GET /catalog/42
POST /cart
GET /cart
```

With keep-alive, a single TCP/TLS connection can suffice when reuse conditions hold. However, browsers or HTTP clients may also open multiple parallel connections, switch origins, change protocols, or receive a close instruction from proxies/servers.

**Persistent does not mean "only one socket per user".**

### 2.4. Pipelining Differs from Keep-Alive

HTTP/1.1 **pipelining** sends multiple requests back-to-back without waiting for earlier responses; responses must return in matching order. It suffers from head-of-line blocking and is far less common than HTTP/2 multiplexing.

Tomcat's `maxKeepAliveRequests` caps the total HTTP requests allowed on a kept-alive connection, including pipelined ones. Do not raise this limit thinking it enables "parallel requests" on one HTTP/1.1 socket; concurrency depends on the protocol and implementation.

## 3. Benefits of Connection Reuse and When Those Benefits Shrink

### 3.1. Cost of a New Connection

An HTTPS request to Tomcat directly or through a proxy may involve:

1. IP lookup via DNS if uncached.
2. TCP three-way handshake or equivalent transport setup.
3. TLS handshake, certificate verification, key schedule generation.
4. Allocating socket, connection state, buffers, poller registration.
5. Parsing HTTP headers, routing to Context/Servlet.
6. Application execution, reading/writing response.
7. Closing socket and reclaiming resources if not reused.

Reusing a connection largely avoids steps 2–4, and TLS needs no fresh handshake on **that existing connection**.

### 3.2. When Reuse Brings Large Gains

- Clients call APIs repeatedly at short intervals.
- Microservices call downstreams with properly pooled HTTP clients.
- Proxies hold upstream connections to Tomcat under steady traffic.
- TLS handshakes or network RTT are significant.
- Apps serve many small requests where setup time dominates request cost.

### 3.3. When Holding Connections Long Is Wasteful

- Tens of thousands of clients visit once and leave.
- Spiky traffic bursts separated by long silent periods.
- Mobile clients switch networks or go to sleep.
- Proxies open idle connections to every node without reusing them.
- Apps run on VMs/Pods with tight FD/memory budgets.
- Malicious clients hold idle sockets to exhaust slots.

**Connection reuse pays off only when the probability of another request before timeout is high enough.** Holding idle sockets without new requests makes the server pay "reservation cost" without reaping "reuse benefit".

### 3.4. Cost Comparison Example

Suppose an upstream issues 20,000 HTTP requests/minute:

```text
Without reuse:
20,000 new TCP connections/minute
≈ 333 new TCP connections/second

If each connection handles an average of 20 requests:
1,000 new TCP connections/minute
≈ 16.7 new TCP connections/second
```

These numbers illustrate the concept of reuse; they do **not** claim fixed CPU or millisecond savings per request. Actual savings depend on RTT, TLS resumption, proxy hops, and TCP behavior.

## 4. How Does Tomcat NIO/NIO2 Keep Idle Sockets?

### 4.1. NIO Does Not Dedicate a Waiting Thread to Every Idle Socket

Tomcat HTTP NIO/NIO2 uses non-blocking/asynchronous I/O for network readiness. Synchronous Servlet execution normally requires a thread while handling a request. Once the response finishes, a kept-alive HTTP/1.1 connection returns to **waiting for the next request** via the poller/endpoint, without holding a request worker thread while idle.

```mermaid
flowchart TD
    A[Acceptor accepts TCP connection] --> B[Endpoint / poller monitors readiness]
    B --> C{Request bytes available?}
    C -->|No| I[Idle keep-alive: holds socket and state, not a dedicated request thread]
    I -->|New request or timeout| C
    C -->|Yes| P[Parse HTTP request]
    P --> W[Executor thread runs Servlet]
    W --> R[Complete response]
    R --> K{Keep-alive eligible?}
    K -->|Yes| B
    K -->|No| X[Close socket, reclaim resources]
    C -->|Timeout| X
```

This is a **conceptual diagram**, not every state inside Tomcat endpoints. SSL handshakes, sendfile, async dispatches, and upgraded protocols follow distinct paths.

### 4.2. Idle Connection Cost Is Not Zero

Even without tying up a dedicated worker thread, an idle socket can still hold:

- TCP socket and file descriptor/handle.
- OS socket structures and buffers.
- SSL/TLS state if TLS terminates at that Connector.
- Tomcat socket wrapper, protocol/endpoint state, and poller structures.
- Some buffer/processor objects depending on version and cache settings.
- State on reverse proxies/LBs and NAT devices along the path.

Never treat 10,000 idle sockets as "free" just because `currentThreadsBusy` is low.

### 4.3. NIO Does Not Make Servlet Logic Asynchronous Automatically

If a Servlet runs synchronous JDBC and waits 3 seconds for a query, the worker thread stays held throughout that wait. Network NIO improves socket I/O efficiency; it does not make JDBC calls non-blocking.

Likewise, Servlet async and virtual threads are **task-processing models**. Never treat max connection count as the number of concurrent business requests Tomcat can run.

## 5. Key Tomcat Configuration Settings for Keep-Alive

### 5.1. HTTP Connector Defaults in Tomcat 11.0.29

| Attribute | Documented default | Meaning |
|---|---|---|
| `connectionTimeout` | `60000` ms | Waiting for request line after accept; sample `server.xml` often sets `20000` ms |
| `keepAliveTimeout` | Equals `connectionTimeout` if unspecified | Waiting for next HTTP request on an idle connection |
| `maxKeepAliveRequests` | `100` | Maximum HTTP requests on a kept-alive connection |
| `maxConnections` | `8192` | Connections the endpoint accepts/processes concurrently per Connector semantics |
| `maxThreads` | `200` | Cap on request-processing threads when using internal platform-thread pool |
| `minSpareThreads` | `10` | Minimum threads kept in internal pool |
| `acceptCount` | `100` | Desired OS listen backlog length when limit is reached |
| `processorCache` | `200` | Number of processor/request/response objects cached to cut allocations |
| `asyncTimeout` | `30000` ms | Default Servlet async request timeout |
| `connectionUploadTimeout` | `300000` ms | Upload timeout when `disableUploadTimeout=false` |
| `disableUploadTimeout` | `true` | By default does not apply a separate upload timeout |
| `useVirtualThreads` | `false` | By default internal Executor does not use virtual threads |

**These are defaults for Tomcat 11.0.29 HTTP Connector Standard Implementation**, not HTTP/2, WebSocket, AJP, Nginx, or vendor-managed builds. A real installation's `server.xml` may already override them.

### 5.2. `connectionTimeout` Differs from `keepAliveTimeout`

- `connectionTimeout`: wait window for request arrival (especially the request URI line) after accepting a connection; also affects reading request bodies depending on `disableUploadTimeout`.
- `keepAliveTimeout`: wait window **for the next request after the previous request finishes** on an HTTP keep-alive connection.

If unset, Tomcat inherits `keepAliveTimeout` from `connectionTimeout`. Thus changing `connectionTimeout` alone can unintentionally alter idle socket retention.

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    keepAliveTimeout="15000" />
```

Example: 20 seconds for connection/request-line timeout per the model above, 15 seconds waiting idle for the next HTTP request. An active request executing inside a Servlet is not killed after 15 seconds by this setting.

### 5.3. Why Distinguish Code Defaults from Sample `server.xml`?

Tomcat 11 documentation states `connectionTimeout` **defaults to 60,000 ms**, while noting the `server.xml` shipped with Tomcat **explicitly sets 20,000 ms**. Assuming "20 seconds is the default" fails if you define a Connector yourself without setting that attribute.

Operational rule: inspect the **effective configuration** of your exact Connector/instance rather than relying on default tables or copied snippets.

### 5.4. `maxKeepAliveRequests` Is Not a User Limit

`maxKeepAliveRequests=100` means one connection can handle up to that limit of requests before closing per Tomcat policy. It does **not** cap total RPS, client count, or concurrent connections. Special values:

| Value | Effect |
|---:|---|
| `1` | Disables HTTP/1.0 and HTTP/1.1 keep-alive/pipelining on the Connector |
| `100` | Default HTTP requests per connection |
| `-1` | No limit on keep-alive/pipelined requests under this attribute |
| Higher finite value | Allows more reuse before closing |

Setting `-1` reduces churn when clients reuse connections heavily, yet retains connection-associated allocations very long. Do not treat unlimited as optimal by default; benchmark against workload and memory.

### 5.5. Do Not Set Infinite Timeouts to Fix Disconnects

Tomcat allows `keepAliveTimeout="-1"` to wait indefinitely. That can hold unused sockets for huge periods, risking resource exhaustion, slowing rolling deployments/draining, and adding memory/FD pressure.

**Recommended method:** start with finite timeouts, measure reuse/idle ratios/connection churn, and adjust incrementally. Only use infinite timeouts in special topologies with strict resource bounds, ACLs, and explicit cleanup strategies.

## 6. Intentional HTTP/1.1 Connector Configuration Example

### 6.1. Deployment Topology

```text
Clients --HTTPS--> Reverse proxy 10.24.1.10
                           |
                           | HTTP/1.1 keep-alive :8080
                           v
                    Tomcat 10.24.0.15
                           |
                           v
                        orders.war
```

Assumes Tomcat accepts traffic only from the trusted proxy, never exposed publicly; if backend traffic crosses untrusted networks, enforce TLS/mTLS or proper path protection per policy.

### 6.2. `server.xml` Fragment

```xml
<Connector
    address="10.24.0.15"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    keepAliveTimeout="25000"
    maxKeepAliveRequests="200"
    maxConnections="8192"
    maxThreads="200"
    minSpareThreads="10"
    acceptCount="100" />
```

Numbers are **illustrative**. Setting `keepAliveTimeout=25000` does not force the proxy to use 25 seconds. With an upstream connection pool, configure the proxy to close idle connections **sooner** than Tomcat to reduce races where the proxy picks a socket Tomcat just closed; even then, every idle pool must handle stale sockets with appropriate retries.

### 6.3. Preserve Existing Configuration

This is not a complete `server.xml`. When applying:

- Target the right Connector handling upstream traffic.
- Preserve required `SSLHostConfig`/`UpgradeProtocol`/`Executor` elements.
- Do not modify unrelated Connectors just from copying snippets.
- Review bind addresses, firewalls, and existing thread pools.
- Roll out in staging first with rollback readiness.

A file with multiple Connectors may enforce distinct timeout policies; never lump all traffic into one parameter set.

### 6.4. When Using a Shared Executor

```xml
<Service name="Catalina">
    <Executor name="sharedExecutor"
              namePrefix="tomcat-exec-"
              maxThreads="300"
              minSpareThreads="30" />

    <Connector port="8080"
               protocol="org.apache.coyote.http11.Http11NioProtocol"
               executor="sharedExecutor"
               connectionTimeout="20000"
               keepAliveTimeout="20000" />
</Service>
```

This snippet only shows Executor and Connector placement inside `Service`; it is not a deployable configuration.

When a Connector references a valid Executor, Connector-level thread-pool attributes (such as `maxThreads`) **no longer control request-thread counts**. Tomcat may report them as `-1` via JMX to signal they are unused. Measure and tune the actual Executor instead.

## 7. Three Easily Confused Limits: `maxConnections`, `maxThreads`, `acceptCount`

### 7.1. Each Limit Sits at a Different Layer

```mermaid
flowchart TD
    C[Clients open TCP] --> OS[OS listen backlog / acceptCount]
    OS --> EP[Tomcat endpoint / maxConnections]
    EP --> P[Poller: active & idle connections]
    P --> EX[Executor threads / maxThreads]
    EX --> APP[Servlet/JSP/DB]
    P -->|Idle keep-alive| IDLE[Holds socket, no dedicated worker]
```

Simplified diagram; exact acceptance/queue sequencing varies by implementation, OS, and how Tomcat reaches its connection limit.

### 7.2. `maxConnections`

`maxConnections` (default 8192) caps concurrent connections accepted and processed by the HTTP Connector implementation. Once reached, Tomcat pauses accepting/processing more per documented behavior, while the OS may hold pending connection attempts in the listen backlog.

With 8,000 idle keep-alive sockets against an 8,192 cap, very little headroom remains for new clients regardless of low busy threads. These are illustrative numbers; measure real sockets and endpoint states in your environment.

A documented detail: upon reaching the limit, Tomcat may accept one additional connection and block processing it until the count drops. Do not treat the cap as an exact hard wall equal to socket count at every instant.

### 7.3. `maxThreads`

For a Connector using an internal platform-thread executor, `maxThreads=200` caps request-processing threads. An idle HTTP/1.1 keep-alive socket **typically does not occupy a thread** throughout its idle wait.

Conversely, synchronous Servlets calling slow downstreams can hold threads for long spans. Hence:

```text
8,000 open connections
  80 requests actively processing
  7,920 connections waiting idle

=> Does NOT imply 8,000 request-processing threads.
```

If using a shared Executor, inspect the Executor's attributes instead of relying on Connector `maxThreads`.

### 7.4. `acceptCount`

`acceptCount=100` is the requested OS listen queue length when the connection limit is reached. The OS may clamp or ignore the requested size; real TCP backlogs depend on `somaxconn`, SYN queues, kernel policies, and container environments.

Never raise `acceptCount` endlessly to mask an under-provisioned backend. A huge backlog often just makes clients wait longer before timing out without raising throughput.

### 7.5. Illustrative Bottleneck Patterns

| Symptom | Connections | Busy threads | Likely cause |
|---|---|---|---|
| Near `maxConnections`, threads idle | Very high, many idle | Low | Idle sockets consuming too many slots |
| Moderate connections, threads near max | Moderate | High | Business thread/DB waits |
| New connects time out/refused | Rising fast | Could be high or low | Backlog/ACL/LB/connection cap |
| Latency climbs while RPS stays flat | Little change | Possibly high | Downstream queues, locks, GC |
| Many TLS handshakes/second | High churn | Not necessarily high | Too-short keep-alive, LB churn, client behavior |

Use metrics together rather than guessing root cause from one chart.

## 8. Estimating Memory and File Descriptor Costs

### 8.1. A Connection Occupies Multiple Layers

In Tomcat and the operating system:

```text
TCP connection
├── kernel socket state
├── receive/send buffers (OS, often auto-tuned)
├── file descriptor / handle
├── Tomcat SocketWrapper / endpoint bookkeeping
├── poller registration / timers
├── TLS state/buffers (if TLS terminates in Tomcat)
└── HTTP protocol state, cached Processor depending on lifecycle
```

There is no universal constant like "every Tomcat keep-alive socket always costs 16 KiB". Cost depends on kernel TCP autotuning, TLS provider, traffic, Connector, direct buffers, and timing of measurement.

### 8.2. Illustrative Budget Model

Suppose we **empirically measure** a workload and estimate 32 KiB average RAM per idle connection on a host (covering the associated overhead reflected by the measurement):

\[
20\,000 \times 32\,\text{KiB} = 640\,000\,\text{KiB} \approx 625\,\text{MiB}
\]

This is a **mathematical example**, not Tomcat 11's actual consumption. That footprint spans JVM heap, direct memory, native allocations, and kernel memory; `Runtime.totalMemory()` cannot observe all of it.

Measure process RSS, container memory, OS socket memory, heap/direct memory, and FD counts together.

### 8.3. OS and Container Constraints

A container may be bounded by:

- Open file descriptor limits (`ulimit -n`/service limits).
- Container memory/cgroup limits.
- Kernel socket memory and network namespace limits.
- Conntrack/NAT table limits if present.
- Upstream LB/proxy limits.
- CPU and network bandwidth.
- JVM heap/direct memory/TLS allocations.

Setting `maxConnections=50000` when the process can open only ~10,000 file descriptors does not let the server handle 50,000 sockets.

### 8.4. Kernel State After Closure

Closing TCP connections can leave kernel states like `TIME_WAIT`. High rates of **new connections per second** can cause port exhaustion on clients/proxies even after Tomcat closes sockets. In particular, a reverse proxy connecting from a limited source IP/port pool to the same backend IP:port can hit ephemeral-port or NAT limits.

Do not blindly tweak kernel sysctls to shorten `TIME_WAIT` or reuse ports aggressively; fix the root cause of connection churn first.

### 8.5. Oversized Buffers Also Consume Memory

Parameters like `maxHttpRequestHeaderSize`, `maxHttpResponseHeaderSize`, or buffer sizes can hold large allocations. Tomcat HTTP Connector docs note that allowing 1 MiB request headers with 100 concurrent requests can consume 100 MiB of heap for headers alone.

Do not raise HTTP header/body limits arbitrarily just because a client hit a 400 error. Inspect valid payloads, cookie/header bloat, proxy headers, and actual sizes.

## 9. TCP Keepalive Does Not Replace HTTP Timeouts

### 9.1. TCP `SO_KEEPALIVE` Probes Operate at the Network Layer

An OS can start sending TCP keepalive probes after a long idle period and repeat them to check whether a peer is still reachable. Its primary job is detecting half-open connections or dead peers.

That differs from a product rule like "keep idle HTTP connections waiting at most 20 seconds for the next request". Tomcat's `keepAliveTimeout` usually closes idle connections long before the first OS TCP keepalive probe ever fires.

### 9.2. Four Different Timers

| Timer | Scope | Meaning |
|---|---|---|
| Tomcat HTTP `keepAliveTimeout` | Idle HTTP/1.1 connection | Waiting for next request |
| Tomcat `connectionTimeout` | Connection/request line and body per config | Controlling specific request read windows |
| OS TCP keepalive | TCP connection | Probing to detect dead peers |
| Nginx `proxy_read_timeout` | Between consecutive reads from upstream response | Detecting when upstream stops sending data |

Likewise, TLS session lifetime/resumption and HTTP/2 stream/connection keepalives have their own rules. Never change a timeout arbitrarily just because its name includes "keepalive".

### 9.3. Example Bug from Confusing Timeout Types

WebSockets frequently drop after 60 seconds of silence behind Nginx. An operator raises Tomcat `keepAliveTimeout` from 20 seconds to 5 minutes, yet nothing improves.

After HTTP Upgrade, WebSockets use a long-lived tunnel. The culprit may be Nginx's `proxy_read_timeout` or a CDN/LB idle timeout—not Tomcat's HTTP idle keep-alive waiting for a next request.

## 10. Nginx, HAProxy, and Load Balancers Have Their Own Keep-Alives

### 10.1. Two Hops Are Two Separate Connections

```text
Browser --- HTTPS persistent connection ---> Nginx
                                              |
                                              +--- HTTP/1.1 upstream keepalive ---> Tomcat
```

Nginx maintains a **client-facing** connection pool and a separate **upstream-facing** connection pool. A browser opening 2 connections does not mean Nginx opens 2 connections to Tomcat. Upstream reuse can keep backend connections far lower than client counts.

### 10.2. Nginx Upstream Keepalive Example

```nginx
upstream tomcat_backend {
    server 10.24.0.11:8080;
    server 10.24.0.12:8080;

    # Caps cached IDLE connections per worker, not total opens.
    keepalive 32;
    keepalive_timeout 15s;
    keepalive_requests 1000;
}

server {
    listen 443 ssl;
    server_name orders.example.test;

    # TLS certificates and policies defined in real config.
    location / {
        proxy_pass http://tomcat_backend;

        # Helpful for compatibility across Nginx versions.
        proxy_http_version 1.1;

        # Do not forward Connection: close to upstream.
        proxy_set_header Connection "";

        proxy_set_header Host orders.example.test;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host orders.example.test;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Forwarded-For $remote_addr;
    }
}
```

This is a fragment only; production also needs SSL/certificates, default server/Host allowlists, backend network controls, error handling, and logging. Behind a CDN, `$remote_addr` may be the CDN IP; configure trusted-proxy handling if real client IPs are needed.

### 10.3. Watch Out for Default Changes Across Nginx Versions

Current Nginx documentation notes that starting in **1.29.7**, upstream keepalive caching defaults to `32` idle connections per worker, whereas older versions required enabling it manually. `proxy_http_version` also defaults to HTTP/1.1 in that newer branch; many older configs had to set `proxy_http_version 1.1` explicitly.

**Never assume** every Nginx version enables or disables upstream keepalive identically. Read the docs for your exact version and verify the effective config.

### 10.4. `upstream keepalive 32` Does Not Cap Total Connections at 32

Per Nginx docs, `keepalive 32` caps the number of **idle cached upstream connections per worker**. It is not the total active + idle connections a worker can open to backends.

For example, with 16 Nginx worker processes each caching 32 idle connections, idle upstream sockets can far exceed 32. And under concurrent load, active connections are not restricted by this idle-cache quota.

### 10.5. Aligning Timers on Both Sides

Example intentional configuration:

```text
Nginx upstream keepalive_timeout: 15 s
Tomcat HTTP keepAliveTimeout:     25 s
Nginx proxy_read_timeout:        60 s (between upstream reads)
Client-facing keepalive:         per separate frontend policy
```

Picking an upstream idle cache timeout **shorter** than Tomcat's reduces the chance Nginx grabs a cached socket just closed by the backend. Even so, network races and backend restarts still happen; HTTP clients/proxies must handle stale connections and retry **only when safe per HTTP/idempotency rules**.

Never apply these numbers directly to HTTP streaming or WebSockets, which need dedicated timeout/behavior designs.

## 11. HTTP/2: One Connection, Multiple Streams

### 11.1. Fundamental Difference

HTTP/1.1 typically handles requests/responses sequentially on one connection; HTTP/2 supports **multiplexing multiple concurrent streams** over one TCP connection. Hence:

```text
HTTP/1.1:
Connection #1 -> Request A -> Response A -> Request B
Connection #2 -> Request C -> Response C

HTTP/2:
One TCP/TLS connection
  +-> Stream 1: Request A / Response A
  +-> Stream 3: Request B / Response B
  +-> Stream 5: Request C / Response C
```

One connection can carry multiple concurrent requests, yet each stream still consumes processing capacity.

### 11.2. Tomcat HTTP/2 `UpgradeProtocol` Has Its Own Timeouts

Tomcat 11 configures HTTP/2 as an `UpgradeProtocol` inside an HTTP/1.1 Connector. Key attributes:

| HTTP/2 attribute | Tomcat 11 documented default | Meaning |
|---|---:|---|
| `keepAliveTimeout` | `20000` ms | Waiting for HTTP/2 frames with no active streams before closing connection |
| `maxConcurrentStreams` | `100` | Maximum active streams per connection |
| `maxConcurrentStreamExecution` | `20` | Streams per connection allowed concurrent execution threads |
| `initialWindowSize` | `65535` | Initial flow-control window |

**Do not treat the HTTP/1.1 Connector's `keepAliveTimeout` as the HTTP/2 default.** Same attribute name, different implementation and scope.

### 11.3. Example HTTP/2 Configuration

```xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true">
    <!-- Configure SSLHostConfig / Certificate per TLS How-To. -->
    <UpgradeProtocol className="org.apache.coyote.http2.Http2Protocol"
                     keepAliveTimeout="20000"
                     maxConcurrentStreams="100"
                     maxConcurrentStreamExecution="20" />
</Connector>
```

This fragment shows placement only—it is **not** a working HTTPS Connector without valid `SSLHostConfig`/Certificates. HTTP/2 at the edge does not require the proxy to speak HTTP/2 to Tomcat; many setups use client-facing HTTP/2 and upstream HTTP/1.1.

### 11.4. Connection Count Is Not Stream Count

Suppose one HTTP/2 connection carries 80 active streams. Reading connection count = 1 and concluding load is tiny would be completely wrong.

Monitor request throughput, active streams, executor saturation, and buffers/flow control alongside connection counts.

### 11.5. HTTP/2 Still Faces CPU/Memory and Fairness Limits

Multiplexing reduces connection overhead yet can introduce pressure from:

- Many simultaneously active streams.
- Flow control and buffering when clients read slowly.
- Header decompression/HPACK processing.
- Oversized headers or excessive control frames.
- TLS CPU usage.
- Stream prioritization/queueing.

Do not raise `maxConcurrentStreams` arbitrarily if max threads, memory, or downstreams cannot keep up. A single client can generate heavy parallel work over one socket.

## 12. WebSocket: Different from HTTP Keep-Alive After Upgrade

### 12.1. After Receiving `101 Switching Protocols`

A WebSocket begins with an HTTP/1.1 Upgrade, then switches to WebSocket frames:

```http
GET /chat/ws HTTP/1.1
Host: chat.example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Version: 13
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
```

Upon successful handshake:

```http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
```

This is an **upgraded connection**, not an idle HTTP connection waiting for a new request. Using HTTP `maxKeepAliveRequests` to "cap WebSocket messages" is wrong.

### 12.2. Appropriate WebSocket Timeouts

The Tomcat WebSocket How-To documents:

- `jakarta.websocket.Session.setMaxIdleTimeout(long)`.
- `org.apache.tomcat.websocket.READ_IDLE_TIMEOUT_MS`.
- `org.apache.tomcat.websocket.WRITE_IDLE_TIMEOUT_MS`.
- `BLOCKING_SEND_TIMEOUT` and close-response wait duration.

These govern WebSocket liveness and message I/O, not Connector HTTP keepalive.

### 12.3. WebSocket Resource Cost

Every active WebSocket connection can retain:

- TCP/TLS/socket state.
- WebSocket Session + endpoint/user properties.
- Buffers, send queues, and event subscriptions.
- Heartbeats/timers.
- Connections on proxies/LBs and broker-side state.

NIO lets Tomcat hold many sockets without dedicating a blocked thread to each idle connection, yet message callbacks, send queues, and business tasks still consume CPU/threads/memory.

### 12.4. When a Backend Node Dies

A load balancer cannot migrate an open WebSocket connection to another node. Clients must reconnect and restore subscriptions/state, using backoff/jitter to prevent reconnect storms.

Do not assume HTTP sticky sessions automatically "copy" live sockets to another Tomcat node. HTTP keepalive tuning does not replace WebSocket connection draining design.

## 13. SSE, Streaming, and Servlet Async

### 13.1. Server-Sent Events Keep the Response Open

SSE typically uses `Content-Type: text/event-stream`; the server pushes events inside a single HTTP response. It is not a sequence of HTTP requests on an idle keep-alive connection.

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache

event: price
data: {"value": 42}

: heartbeat

```

A comment line can act as an application heartbeat; if proxy buffering is enabled, data may not flush promptly, causing clients/proxies to treat the stream as silent.

### 13.2. Servlet Async Frees Request Threads While Waiting

Conceptual example:

```java
AsyncContext async = request.startAsync();
async.setTimeout(60_000L);
// Logic must call complete() on finish; run tasks on a managed executor
// with proper error/timeout/cleanup handling.
```

This snippet illustrates API usage only, not a complete servlet. Servlet async releases the worker thread while suspended, yet still holds the response, connection, timeout state, and application objects. Mishandling it leaks async contexts.

### 13.3. Do Not Use `keepAliveTimeout` to Control SSE Lifetime

An SSE response lasting 20 minutes does not mean Tomcat is holding an idle HTTP keep-alive for 20 minutes; the request is still active. Relevant timeouts:

- Servlet async timeout and application policy.
- Proxy read/send inactivity timeouts.
- Client reconnection handling.
- Load balancer idle policies.
- Heartbeat/flush behavior.

### 13.4. Streaming Responses Can Cause HTTP/1.1 Head-of-Line Blocking

While an HTTP/1.1 connection transfers a large response or active SSE stream, another request cannot interleave over that same connection like HTTP/2 streams. Clients may open additional connections.

SSE often fits HTTP/2 well when browsers/proxies support it, yet active streams and buffers still require limits. Never apply the same latency SLO to a 50 ms REST GET and a multi-hour stream.

## 14. Mismatched Timeouts Across Hops Cause Hard-to-Diagnose Failures

### 14.1. Multi-Hop Paths

```text
Browser
  -> CDN: client connection idle
  -> Load balancer: downstream/upstream idle
  -> Nginx: keepalive_timeout and upstream keepalive_timeout
  -> Tomcat HTTP: keepAliveTimeout
  -> Tomcat app: asyncTimeout / WebSocket session timeout
  -> JDBC/HTTP client: pool idle/connection/request timeouts
```

There is no "single keep-alive knob" governing all of these hops.

### 14.2. Common Mismatches

| Symptom | Likely cause |
|---|---|
| Nginx hits connection reset reusing upstream socket | Tomcat closed idle socket before Nginx evicted it from cache |
| Browser GET intermittently fails after idle | Edge/client reused stale connection or network NAT state expired |
| WebSocket drops after fixed interval | Proxy read timeout / CDN idle / WebSocket session timeout |
| SSE disconnects after quiet period | Buffering / missing heartbeat / proxy inactivity |
| A POST succeeded yet client retried | Response lost during connection close or timeout |
| Huge `TIME_WAIT` count on proxy | Heavy connection churn, low idle reuse |

Never blindly raise every timeout to 5 minutes; isolate **which hop triggered the disconnect**.

### 14.3. Stale Pooled Connection Risk

Suppose:

```text
Tomcat keepAliveTimeout:        10s
Nginx upstream idle cache TTL:  30s
```

If Nginx selects a socket the backend already closed, the next write can hit a connection reset. An HTTP client/proxy may auto-retry **certain safe requests**, yet retrying non-idempotent writes can cause duplicates. Making proxy idle cache TTL shorter than Tomcat's idle timeout lowers—though never eliminates—this race.

### 14.4. Do Not Equate `proxy_read_timeout` with `keepalive_timeout`

In Nginx:

- `keepalive_timeout`: how long an idle HTTP connection stays open in its directive scope.
- `proxy_read_timeout`: timeout **between two consecutive reads from an upstream response**, not total response duration.
- `proxy_send_timeout`: timeout between consecutive writes of a request to upstream.
- `upstream keepalive_timeout`: how long **idle cached upstream** connections are kept.

If the backend spends 90 seconds building JSON without sending response bytes, `proxy_read_timeout` can trigger a 504 even if upstream keepalive cache timeout is very long.

## 15. Optimizing Under Load: Throughput, Concurrency, and Little's Law

### 15.1. Measure Request Throughput and Latency First

Three minimum metrics:

- **RPS:** HTTP requests arriving or completing per second over the same population.
- **Request latency:** p50/p95/p99 and mean duration per route.
- **Error rate:** 5xx/timeouts at public edge and backend.

Low connection reuse shows up as high new connections/s and TLS handshakes/s even with steady RPS. Conversely, high idle socket counts can bottleneck `maxConnections` even while threads are idle.

### 15.2. Estimating Concurrency with Little's Law

In steady state, with consistent boundaries:

\[
L \approx \lambda W
\]

- `L`: average requests inside the system.
- `λ`: completed throughput (requests/second).
- `W`: mean response time (seconds).

Example:

```text
RPS = 400
Mean request time = 0.10 s
Average in-flight requests ≈ 400 * 0.10 = 40
```

With 5,000 HTTP keep-alive sockets and only 40 in-flight requests, you do not need 5,000 worker threads. You do still need sufficient connections/FDs/memory for those sockets.

### 15.3. Little's Law Does Not Replace Idle Connection Modeling

Little's Law applies to subsystems when boundaries match. Plugging request processing `W=0.10s` to explain 5,000 idle connections is wrong because idle lifetime differs from request response time.

To estimate idle connections, inspect arrival/reuse patterns, connection lifetimes/timeouts, and socket states directly. Request RPS alone cannot determine connection counts when clients keep sockets open across multiple requests.

### 15.4. Capacity Model Including Traffic Bursts

Example instance:

```text
MaxConnections (configured):      8192
Established/active TCP sockets:   7000
Busy request threads:             110 / 200
Idle keep-alive sockets:          6500 (measured estimate)
New connections per second:        300
HTTP RPS:                         900
```

The system has not hit `maxThreads`, yet headroom under `maxConnections` is tight. A burst opening many new connections can hit backlogs/connection failures before worker threads saturate.

**Sound conclusion:** investigate why idle connections are so high, review proxy pooling and lifecycles, and adjust timeouts/connection budgets. Do not blindly raise `maxThreads`.

### 15.5. As Node Counts Grow, Connection Budgets Grow Too

A reverse proxy with N workers, each caching up to M idle upstream connections **per upstream group per config**, can create substantial idle sockets across multiple Tomcat nodes. Meanwhile client-facing connections and active upstream connections distribute differently.

Inspect sockets on **each Tomcat instance** rather than mechanically multiplying proxy configs, since worker load balancing, reuse, and topology alter actual counts.

## 16. Security: Slow Clients, Request Smuggling, and Resource Exhaustion

### 16.1. Normal Idle Keep-Alive Differs from Slowloris

A normal idle keep-alive connection has **finished its previous request** and waits for the next. A slow-client attack opens connections and drips request headers byte by byte, or trickles request bodies slowly, tying up connection slots/processing resources.

Different defenses apply:

- `keepAliveTimeout` bounds waiting for the next request.
- `connectionTimeout` bounds certain request-line/body read phases per config.
- HTTP header count/size limits bound parsing resources.
- Reverse proxies/WAFs/rate limits stop slow/abusive clients early.
- Network ACLs reduce direct backend exposure.
- OS backlog/FD/memory limits act as final guardrails.

Never assume `keepAliveTimeout=5s` blocks all slow-header or slow-body attacks.

### 16.2. Request Body Reading and Keep-Alive Reuse

Per RFC 9112, keeping a connection persistent requires unambiguous message framing. The server must read or handle the full request body, or close the connection, lest unread bytes be misinterpreted as the next request.

Tomcat's `maxSwallowSize` bounds how much unread request body Tomcat swallows when an upload request fails/is rejected in certain cases. Never set `maxSwallowSize=-1` unconditionally, as it invites unbounded body-read pressure.

### 16.3. Parsing and Header Limits

Attributes such as `maxHttpRequestHeaderSize`, `maxHeaderCount`, `maxParameterCount`, `maxPostSize`, and `maxSwallowSize` protect distinct surfaces.

Raising every limit because a client "occasionally sends oversized cookies" worsens memory footprints. Audit valid payloads, trim bloated cookies, and enforce caps at the edge first.

### 16.4. Timeouts Do Not Replace Rate Limiting

A client can open/close connections rapidly and send valid requests at an overwhelming rate. Timeouts bound wait durations, not per-client or per-service RPS.

Combine:

- Edge connection rate limits.
- Per-principal/tenant HTTP request rate limits.
- Per-user/API-key quotas.
- WAF/bot protections.
- Backpressure/queue limits.
- Downstream circuit breakers.
- Observability to distinguish abuse from organic growth.

### 16.5. HTTP Request Smuggling Is a Framing/Trust Boundary Issue

When proxies and Tomcat disagree on `Content-Length`, `Transfer-Encoding`, or request boundaries, request desynchronization risks arise. This is never fixed by tweaking keep-alive timeouts.

Keep Tomcat/proxies patched, align HTTP parsing configs, block direct proxy-bypass traffic, and run controlled protocol tests. Never disable parser validation just to keep connections alive longer.

## 17. Longer Application Lifecycles and Shutdown/Redeploy

### 17.1. Idle Keep-Alive During Node Draining

To remove a Tomcat node from a load balancer:

1. Mark the node draining/unready so it stops receiving **new traffic**.
2. Proxy stops routing new upstream requests to that node.
3. In-flight requests finish within a deadline.
4. Pooled idle connections to the node are closed/not reused.
5. After the deadline, stop Connector/Tomcat per runbook.
6. Clients/proxies reconnect to healthy nodes and retry safely where appropriate.

An idle HTTP keep-alive socket is not a business session; it can close when needed without migrating state. If a new request races with socket closure, clients/proxies must handle stale connections cleanly.

### 17.2. WebSockets and SSE Need Dedicated Draining

If a node holds thousands of WebSockets or multi-hour SSE streams, pulling it from the LB does not move existing connections. Apps need deadlines, close/reconnect protocols, and subscription/event resumption.

Never wait indefinitely for every socket to expire naturally during an urgent security rollout.

### 17.3. HTTP/2 Provides `GOAWAY`

HTTP/2 defines the `GOAWAY` frame to announce a connection will stop accepting new streams, letting clients open fresh connections. Tomcat HTTP/2 exposes `drainTimeout` for `GOAWAY` handling on graceful close.

Do not equate HTTP/2 `GOAWAY` with HTTP/1.1 `Connection: close`; they belong to different protocols and clients handle them differently.

### 17.4. Never Retry POST Unconditionally After a Connection Reset

A client can hit a reset after the server committed a transaction if the response failed in transit. Blindly retrying non-idempotent operations creates duplicate transactions.

Use idempotency keys, transaction-state lookups, and HTTP-compliant retry policies. Keep-alive tuning never eliminates duplicate business operations by itself.

## 18. Observing Connection Reuse and Resource Cost via Metrics

### 18.1. Recommended Metrics

| Group | Suggested metrics | Notes |
|---|---|---|
| HTTP requests | Requests/s, p95/p99, 4xx/5xx, bytes/s | Split by route/Connector |
| Connections | Active/established, new connections/s, idle connections | Verify source and semantics |
| Threads | Current threads, busy threads, executor queue | Shared Executor differs from Connector pool |
| Tomcat limits | Configured `maxConnections`/`maxThreads`, rejected/connect failures | Rejection counters vary across exporters |
| OS networking | FDs, `ESTABLISHED`, `TIME_WAIT`, SYN backlog, conntrack | Scope to the right namespace/port |
| TLS | New vs. resumed handshakes, handshake time/failures | Collector/proxy dependent |
| Reverse proxy | Upstream active/idle/reuse, 502/504, upstream connect time | Separate edge vs. backend traffic |
| JVM | Heap, direct memory, RSS, GC pauses, CPU | Idle socket cost goes beyond heap |
| Streaming | Open SSE/WebSockets, lifetimes, disconnect reasons | Do not lump with idle HTTP requests |
| Dependencies | JDBC pool wait, outbound HTTP pool, timeouts | Backpressure outside Tomcat |

Metric names here are **suggestions**, not a claim that Tomcat 11 exposes all of them identically via JMX/Prometheus.

### 18.2. Tomcat JMX

Commonly inspected MBeans:

```text
Catalina:type=ThreadPool,name="http-nio-8080"
Catalina:type=GlobalRequestProcessor,name="http-nio-8080"
```

ObjectNames vary by address, port, protocol, and version. Monitor:

- `currentThreadCount`, `currentThreadsBusy` (when using that thread pool).
- `connectionCount` or endpoint connection attributes.
- `requestCount`, `errorCount`, and `processingTime` on `GlobalRequestProcessor`.
- Executor metrics when a shared Executor is configured.

Do not confuse `requestCount` with TCP connections or keep-alive reuses; it counts requests per Connector semantics.

### 18.3. Inspecting Sockets and FDs on Linux

On authorized hosts/staging:

```bash
# View TCP ESTABLISHED sockets on backend port 8080:
ss -tan state established '( sport = :8080 )'

# View overall socket states (host may run multiple processes):
ss -s

# Count Tomcat process file descriptors, if permitted:
ls /proc/<TOMCAT_PID>/fd | wc -l
```

Replace `<TOMCAT_PID>` with the real PID. The first command only filters OS-level sockets and cannot tell which are idle keep-alive; pair it with app/endpoint metrics or authorized inspection. Do not paste full host socket dumps containing sensitive IPs/ports into tickets without sanitizing.

### 18.4. JVM Thread Dumps Do Not Show One Blocked Thread per Idle Socket

With NIO, the poller tracks idle sockets, so thread dumps do not show a dedicated Java thread waiting on each socket.

If hundreds of threads are `WAITING` on DB/locks, that is a request-processing bottleneck; if busy threads are low while sockets are high, check connection budgets and timeouts. Thread dumps supplement network metrics rather than replacing them.

### 18.5. Protect Remote JMX

If using remote JMX for metrics, never expose admin ports to the Internet. Enforce authentication, TLS, firewall/bastion rules, and read-only access. Prefer local agents/exporters over public remote JMX.

## 19. Testing HTTP Connection Reuse with `curl`

### 19.1. Verifying Reuse Within One Client Process

`curl` maintains a connection cache within a single invocation. Example:

```bash
# In one curl process, request two URLs on the same origin over HTTP/1.1.
# Use -v to inspect connection selection/reuse.
curl --http1.1 --verbose \
  --output /dev/null \
  'https://staging.example.test/api/health' \
  --output /dev/null \
  'https://staging.example.test/api/health'
```

In verbose output, look for messages like "Re-using existing connection"/"Reuse" or matching connection IDs depending on curl version. When hitting the public edge, this proves **client ↔ edge** reuse only, not **edge ↔ Tomcat** reuse.

### 19.2. Comparing Against `Connection: close`

```bash
curl --http1.1 --verbose \
  --header 'Connection: close' \
  --output /dev/null \
  'https://staging.example.test/api/health' \
  --output /dev/null \
  'https://staging.example.test/api/health'
```

In HTTP/1.1, `Connection: close` tells the server to close after the response, prompting the HTTP client to open a fresh connection for the second transfer. Do not use `curl --no-keepalive` to test HTTP persistence, since that targets TCP probes.

### 19.3. Measuring Connection Setup Time

```bash
curl --http1.1 --silent --show-error \
  --output /dev/null \
  --write-out 'connect=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://staging.example.test/api/health'
```

`curl` timers generally measure cumulatively from transfer start rather than as isolated phase deltas; e.g., `time_appconnect` is when the TLS handshake finished relative to start. Compute stage differences carefully while accounting for connection reuse.

### 19.4. Never Conclude from One Request

A single request varies due to DNS caching, TLS session resumption, CDN hits, route selection, JVM warm-up, or GC. Instead:

- Warm up the application.
- Run multiple controlled rounds.
- Keep payloads, concurrency, and traffic mix identical.
- Compare p50/p95/p99 histograms and new connections/s.
- Measure both backend and public edge endpoints if permitted.
- Check resource cost before deciding.

## 20. Benchmarking Keep-Alive Across Two Contrasting Scenarios

### 20.1. Scenario A: Steady Traffic, Small Requests

Assumptions:

```text
RPS:                   2,000
Mean payload:          1 KiB
Client request gap:    < 1 second
RTT:                   significant
TLS endpoint:          Nginx
Backend:               Tomcat HTTP/1.1
```

Here, upstream keepalive usually pays off due to high reuse rates. The goal is cutting new upstream connections/s and connect time without holding excessive idle connections. Measure proxy/Tomcat CPU, throughput, p95, 5xx, FDs, and connection churn.

### 20.2. Scenario B: Many Infrequently Active Clients

Assumptions:

```text
50,000 clients visit once then stay idle for several minutes
Tomcat backend maxConnections=8192
Proxy can pool many connections
```

Holding a dedicated backend socket per client for minutes would quickly hit Tomcat's connection limit. However, proxy pooling may **not** hold backend sockets one-to-one with clients, so measure actual backend sockets before drawing conclusions.

With low reuse, shorter timeouts and bounded idle pools reduce footprint. Too short, however, raises connection churn and TLS overhead. Benchmark to locate the sweet spot.

### 20.3. Test Matrix Design

| Test | Variable changed | Metrics to watch |
|---|---|---|
| Baseline | Current config | RPS, p95/p99, 5xx, new conns/s |
| Short keepalive | 5–10 s hypothetical | Idle sockets, churn, CPU |
| Medium keepalive | 15–30 s hypothetical | Reuse, FDs, latency |
| Long keepalive | 60–120 s hypothetical | RAM, `maxConnections` pressure |
| Low/high `maxKeepAliveRequests` | 1/100/500 in lab | New connections/s and throughput |
| Burst | Bounded arrival rate surge | Backlog/rejects/latency |
| Mixed clients | APIs, browsers, mobile pauses | Idle distribution and stale reuse |
| Node drain | Stop new requests, stop node | Resets/502/retry outcomes |

These intervals are **benchmark parameters**, not generic recommendations. Run in representative staging without disrupting real users.

### 20.4. One Change per Round

Never alter `keepAliveTimeout`, `maxConnections`, TLS mode, `maxThreads`, and DB pools simultaneously and attribute results to keep-alive. Change one variable group under control, compare against baseline, and preserve rollback configs.

## 21. Incident Analysis: Many Idle Sockets, New Requests Timing Out

### 21.1. Symptoms

An `orders` service behind an LB shows:

```text
Normal RPS:                         350
Tomcat currentThreadsBusy:          35 / 200
TCP ESTABLISHED to Tomcat:        ~8100
Tomcat maxConnections:             8192
Proxy new upstream connections/s:   high
Client errors:                    502/connection timeout spikes
```

Anomaly: threads are unblocked, yet connections are near ceiling.

### 21.2. Hypotheses

1. Proxy caches hold many unused idle upstream sockets.
2. Tomcat `keepAliveTimeout` is far longer than reuse patterns warrant.
3. HTTP clients open connections without reusing them.
4. Long-running streaming/WebSocket sessions count toward socket totals.
5. A node was pulled from LB without closing old sockets.
6. FD/resource state leaks in proxy/app, or abusive clients hold sockets.

### 21.3. Diagnostic Workflow

**Step 1:** verify per-node figures; never accidentally sum sockets across processes.

**Step 2:** inspect TCP peers: Nginx/LB or direct clients? If unauthorized direct clients exist, fix the trust boundary.

**Step 3:** determine idle vs. active/streaming ratios, connection ages, and reuse. `ss -tan` shows TCP state only, not HTTP idle state; pair it with app/endpoint metrics.

**Step 4:** check Nginx worker count, upstream idle cache settings, and Nginx version.

**Step 5:** compare Tomcat `keepAliveTimeout` with proxy `keepalive_timeout` and `maxKeepAliveRequests`.

**Step 6:** inspect FDs, native memory, RSS, conntrack, `TIME_WAIT`, and resets.

**Step 7:** test idle pool/timeout adjustments **in staging or canary**.

**Step 8:** verify p95/5xx/new connections/s after changes, not merely fewer open sockets.

### 21.4. Do Not Raise `maxThreads` Here

With low busy threads and sockets near `maxConnections`, raising `maxThreads` helps nothing. Raising `maxConnections` helps only if OS FDs, memory, and serving capacity have headroom—and you still must fix why sockets pile up.

## 22. Opposite Incident Analysis: Keep-Alive Too Short

### 22.1. Symptoms

A configuration sets:

```text
Tomcat keepAliveTimeout=1000 ms
Nginx upstream keepalive_timeout=30s
Client HTTP RPS steady
TLS handshakes or TCP connects/s spike sharply
Nginx upstream prematurely closed/reset errors
```

Tomcat closes idle sockets after 1 second; the proxy tries reusing a closed socket when the next request arrives 2 seconds later.

### 22.2. Separate Root Causes

- Is it truly a stale-connection race, or backend resets from deploys/kills?
- Is the proxy silently retrying safe requests and hiding errors?
- Where does TLS terminate? If TLS terminates at Nginx, backend TCP connects rise without **necessarily** raising backend TLS handshakes.
- Did a deploy, DNS/route shift, or worker recycle occur concurrently?
- Does client HTTP/2 vs. upstream HTTP/1.1 have mismatched reuse settings?

### 22.3. Remediation

1. Read effective timeouts at every hop.
2. Make proxy idle TTL meaningfully shorter than Tomcat's.
3. Avoid setting Tomcat idle timeout shorter than real inter-request gaps.
4. Keep `maxKeepAliveRequests` bounded within resource budgets.
5. Load-test backend socket closures and stop/restarts.
6. Retry only requests meeting idempotency policy.
7. Monitor new connections/s, p95/5xx, and proxy/Tomcat CPU.

### 22.4. Why Not Use `-1`?

Switching from 1 second to infinite can mask connection resets while accumulating idle sockets indefinitely. A benchmarked finite interval strikes a far safer balance.

## 23. Runbook When Connection Pressure or Timeouts Rise

### 23.1. Scenario: Steady RPS, Rising Connections

1. Check active vs. idle sockets and HTTP/1.1 vs. HTTP/2/WebSocket mix.
2. Check connection ages/idle times and whether app streaming is running.
3. Check proxy keepalive pools and worker counts.
4. Check Tomcat `keepAliveTimeout`/`maxKeepAliveRequests`.
5. Check OS FDs, RSS, GC, direct memory, and network states.
6. Rule out origin bypass or client abuse.
7. Canary a shorter idle TTL/pool quota or tighter connection budget.
8. Re-measure new connections/s, latency, and 502/504s.

### 23.2. Scenario: 502/504 Spikes After Timeout Changes

1. Separate 502s (resets/refused) from 504s (upstream response timeouts).
2. Compare `proxy_read_timeout` against upstream operation duration.
3. Check for mismatched Tomcat/proxy idle TTLs.
4. Check new TCP/TLS handshakes and stale retries.
5. Inspect Connector logs and proxy upstream error messages.
6. Roll back if the edit caused a regression.
7. Audit PUT/POST retries for duplicate operations.

### 23.3. Scenario: Rising TLS CPU

1. Identify whether TLS terminates at the edge or Tomcat.
2. Check new connections/s, TLS handshakes/s, and session resumption.
3. Check whether client/proxy configs disabled HTTP keepalive.
4. Check TLS cert/cipher/protocol changes and CPU cost.
5. Check network RTT/latency and traffic mix.
6. Restore reuse at the exact churning hop rather than raising `maxThreads`.

### 23.4. Scenario: Node Fails to Finish Draining

1. Inspect idle HTTP sockets, active requests, and WebSocket/SSE sessions.
2. Verify the LB stopped sending new connections/requests.
3. Confirm proxy connection pools closed or stopped routing to the node.
4. Let in-flight requests finish within a deadline.
5. For WS/SSE, apply app-level reconnect/close protocols.
6. Close after the graceful deadline and watch client retries/errors.
7. Ensure the new release does not trigger reconnect storms.

### 23.5. Scenario: Busy Threads High While Connections Stay Low

1. Check request latency and downstream spans.
2. Check JDBC pool borrow waits, slow SQL, and HTTP client timeouts.
3. Measure busy threads/Executor queues on the active pool.
4. Separate blocking Servlets from async requests.
5. Do not raise `maxConnections` as a first response.
6. Add backpressure, business timeouts, DB fixes, or capacity where measurements justify.

## 24. Common Mistakes

| Mistake | Why wrong? | Right practice |
|---|---|---|
| Treating HTTP keep-alive and TCP keepalive as identical | Different layers and purposes | Separate HTTP reuse from OS probes |
| Treating `keepAliveTimeout` as max duration for every request | Only waits for next request on idle sockets | Check request/read/async/proxy timeouts |
| Assuming `connectionTimeout` code default is always 20s | Docs default is 60s; sample `server.xml` sets 20s | Read effective Connector config |
| Setting `maxKeepAliveRequests=1` thinking it speeds things up | Disables HTTP/1.x reuse | Measure new connections and RTT/TLS cost |
| Setting `maxKeepAliveRequests=-1` and `keepAliveTimeout=-1` regardless of load | Holds resources indefinitely along two axes | Use finite timeouts and benchmark |
| Equating `maxConnections` with `maxThreads` | NIO holds many idle sockets with few threads | Track both limits separately |
| Raising `maxThreads` to fix full idle sockets | Wrong bottleneck | Check `maxConnections`/FDs/pools |
| Raising `acceptCount` to raise throughput | Backlog only holds connection attempts | Relieve actual saturation |
| Assuming each idle socket costs one dedicated thread | NIO poller handles readiness | Measure FDs/memory instead of dedicated threads |
| Treating Nginx `keepalive 32` as an active connection cap | It caches **idle** connections per worker | Measure active + idle and worker count |
| Using `proxy_read_timeout` to manage cached idle connections | It bounds waits between upstream response bytes | Use upstream `keepalive_timeout` |
| Ignoring Nginx default changes across versions | Config behavior shifts | Check version docs and runtime |
| Using HTTP/1.1 `keepAliveTimeout` to fix HTTP/2 idle | HTTP/2 has its own setting | Read HTTP/2 `UpgradeProtocol` docs |
| Counting HTTP/2 connections as HTTP requests | One connection carries many streams | Measure streams and requests |
| Using HTTP keepalive to keep WebSockets alive | Upgrade switches protocols | Use WS heartbeats/session idle |
| Using `keepAliveTimeout` to bound SSE streams | SSE responses stay active | Use app/async/proxy streaming timers |
| Keeping sockets open forever to avoid handshakes | Invites exhaustion | Use bounded idle timeouts and pool caps |
| Treating `FIN`/`TIME_WAIT` as errors | Normal TCP closure uses `TIME_WAIT` | Correlate churn with errors |
| Auto-retrying POST after stale connection errors | Risks duplicate transactions | Use idempotency keys and retry policies |
| Changing multiple tuning knobs at once | Cannot attribute improvement | Baseline, canary, one change at a time |
| Watching heap only while ignoring kernel/socket memory | Idle sockets consume off-heap/OS resources | Track RSS, FDs, direct memory, kernel stats |
| Measuring only RPS in load tests, ignoring opens/s | Hides handshake churn or idle pressure | Collect throughput, latency, sockets, memory |
| Assuming longer timeouts mean higher stability | Holds dead connections, blocks draining | Use finite bounds fit to SLOs and traffic |

## 25. Production Checklist

### HTTP Connector and Thread/Connection Budgets

- [ ] Know exact Tomcat version, protocol (NIO/NIO2), Connector, and Executor.
- [ ] `connectionTimeout` sized for valid request lines/bodies.
- [ ] `keepAliveTimeout` intentionally matches or differs from `connectionTimeout`, never forgotten at default.
- [ ] `maxKeepAliveRequests` finite or `-1` based on benchmarks and policy.
- [ ] `maxConnections` fits FD/memory headroom.
- [ ] `maxThreads`/shared Executor sized for synchronous load, not confused with sockets.
- [ ] `acceptCount` fits OS backlog without masking missing capacity.
- [ ] `processorCache` and HTTP header sizes reviewed under high memory/GC.
- [ ] Upload/request body limits match threat model.
- [ ] No infinite timeouts without reclamation plans.

### Reverse Proxy and LB

- [ ] Client → CDN → LB → Nginx → Tomcat hop map is up to date.
- [ ] Know where TLS terminates and whether backend TLS/mTLS is required.
- [ ] HTTP upstream reuse intentionally enabled/disabled.
- [ ] Know exact Nginx keepalive settings/version.
- [ ] Understand `keepalive 32` is cached **idle** connections per worker, not a connection cap.
- [ ] Tested mismatch behavior between upstream idle TTL and Tomcat idle timeout.
- [ ] `proxy_read_timeout` distinguished from idle HTTP keepalive.
- [ ] No backend ports exposed publicly unnecessarily.
- [ ] Stale pooled connections and retries handled safely per HTTP semantics.

### Long-Lived Connections and Other Protocols

- [ ] HTTP/2 idle timeouts/stream limits reviewed separately from HTTP/1.1.
- [ ] WebSockets have session idle timeouts, heartbeats, and reconnect logic.
- [ ] SSE/streaming has proper async timeouts and proxy heartbeats/flushing.
- [ ] Active WS/SSE stream counts and send buffers are bounded.
- [ ] Rolling deployments enforce finite draining deadlines.
- [ ] Clients use per-operation retries/backoff/idempotency.
- [ ] Tested mobile/NAT/client pauses and idle disconnects.

### Metrics, Security, and Load Testing

- [ ] Collect RPS, p95/p99, 5xx, new connections/s, active/idle sockets.
- [ ] Collect Tomcat JMX request/ThreadPool/connection metrics on the right Connector.
- [ ] Track FDs, RSS, heap/direct memory, `TIME_WAIT`, and TLS CPU.
- [ ] Alert on `maxConnections` pressure, FD exhaustion, and reset/502/504 spikes.
- [ ] Protect against slow clients, header/body abuse, and connection floods.
- [ ] Load tests cover steady traffic, bursts, many idle clients, and failovers.
- [ ] Every tuning change uses baseline, single variable, canary, and rollback.
- [ ] Have runbooks for keepalive mismatches, busy threads, and LB timeouts.
- [ ] Do not log or paste sensitive credentials or internal IPs externally.

## 26. Key Points to Remember

- **HTTP/1.1 keep-alive** reuses TCP connections across multiple HTTP requests; it is standard HTTP/1.1 behavior unless closure is requested.
- **TCP keepalive** probes for dead peers at the OS layer, not HTTP connection reuse.
- **Idle keep-alive sockets** do not hold dedicated Tomcat NIO worker threads, yet still consume FDs, OS memory, buffers, and endpoint/TLS state.
- Tomcat 11 defaults to `maxKeepAliveRequests=100`; `1` disables HTTP/1.x reuse, `-1` removes the per-connection request cap.
- `keepAliveTimeout` defaults to `connectionTimeout`; the `connectionTimeout` attribute default is **60s**, whereas Tomcat's sample `server.xml` sets **20s**.
- Tomcat's HTTP Connector defaults to `maxConnections=8192`, `maxThreads=200`, and `acceptCount=100`; each bounds a distinct layer.
- Shared Executors and virtual threads alter thread-budget semantics; always inspect the effective pool.
- A long-lived WebSocket or SSE connection is not an idle HTTP/1.1 keep-alive.
- HTTP/2 has its own `keepAliveTimeout` and stream limits; one connection carries multiple concurrent streams.
- Nginx keeps separate client and upstream keepalive settings; upstream `keepalive 32` does not cap active connections.
- Setting proxy idle cache TTL longer than Tomcat's idle timeout increases stale-reuse resets.
- Connection churn drives TCP/TLS handshakes, `TIME_WAIT`, and port/CPU pressure; overly long keep-alive drives resource exhaustion.
- Do not treat `Connection: close` and post-response `FIN` as bugs; inspect status codes, resets, and request correctness.
- Measure sockets, RPS, latency, connection opens/s, FDs, memory, and 502/504s together before tuning.
- Never retry non-idempotent operations on connection resets without an idempotency strategy.
- Choose keep-alive settings via controlled benchmarks, finite limits, canary rollouts, and rollbacks.

## Official References

Defaults and semantics were cross-checked against **Apache Tomcat 11.0.29 (Nov 9, 2026)**, RFC 9112, and published Nginx documentation accessed on **Nov 28, 2026**. Never substitute default table numbers for checking the effective `server.xml`/JMX of your running instance.

- [Apache Tomcat 11 — HTTP Connector Configuration Reference](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat 11 — HTTP/2 Upgrade Protocol Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/http2.html)
- [Apache Tomcat 11 — Executor (Thread Pool) Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/executor.html)
- [Apache Tomcat 11 — Monitoring and Managing Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html)
- [Apache Tomcat 11 — WebSocket How-To](https://tomcat.apache.org/tomcat-11.0-doc/web-socket-howto.html)
- [Apache Tomcat 11 — Valve Component / AccessLogValve](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [RFC 9112 — HTTP/1.1, Connection Management](https://www.rfc-editor.org/rfc/rfc9112.html#section-9)
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html)
- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455.html)
- [NGINX — HTTP Upstream Module / keepalive](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#keepalive)
- [NGINX — HTTP Core Module / keepalive_timeout](https://nginx.org/en/docs/http/ngx_http_core_module.html#keepalive_timeout)
- [NGINX — HTTP Proxy Module / proxy_read_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_read_timeout)
- [Linux man-pages — tcp(7)](https://man7.org/linux/man-pages/man7/tcp.7.html)
