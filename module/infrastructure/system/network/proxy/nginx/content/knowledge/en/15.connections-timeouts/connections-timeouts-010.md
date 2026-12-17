# HTTP/1.1, HTTP/2, and client-facing multiplexing

In the **Connections and timeouts** chapter of the **NETWORK_PROXY_NGINX** module, Nginx frequently serves as the ingress point accepting connections from browsers, mobile apps, API clients, or external services. A website can receive thousands of requests in a brief interval, yet TCP connection count, active request count, and concurrent processed requests are not the same metric.

Two common HTTP protocols on the client side are **HTTP/1.1** and **HTTP/2**. HTTP/1.1 can reuse TCP connections via persistent keep-alive; HTTP/2 adds **multiplexing**, allowing multiple request/response streams to coexist on a single TCP connection. Nginx can accept HTTP/2 from clients and forward to backends over HTTP/1.1 or another appropriate protocol. Both legs do not have to use the same protocol.

This lesson focuses on the **client-facing/ingress side**: how Nginx accepts connections, negotiates HTTP protocols, limits concurrent streams, manages keep-alive, timeouts, file descriptors, and observes load. The content sits within Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS; while connecting to caching, WebSocket, gRPC, logging, and backend troubleshooting.

After this lesson, you will be able to:

- Distinguish TCP connections, HTTP requests, HTTP/2 streams, and active requests.
- Explain HTTP/1.1 persistent keep-alive and pipelining, as well as HTTP/2 multiplexing.
- Describe the role of TLS ALPN in negotiating HTTP/2 over HTTPS.
- Configure Nginx to serve HTTP/1.1 and HTTP/2 on the same HTTPS listener.
- Understand `http2_max_concurrent_streams`, `keepalive_timeout`, `keepalive_requests`, `worker_connections`, `worker_rlimit_nofile`, `limit_conn`, and `limit_req`.
- Distinguish client header/body receive timeouts from client response send timeouts and upstream read timeouts.
- Explain why HTTP/2 from the browser does not mean Nginx also uses HTTP/2 to the backend.
- Verify actual protocols using `curl`, `openssl s_client`, access logs, and HTTP/2 inspection tools.
- Design controlled load tests and diagnose connection, overload, stream concurrency, and timeout errors.

## 1. Distinguishing connection, request, and stream

When a browser opens an HTTPS website, it typically establishes a TCP connection to IP and port 443, completes the TLS handshake, and sends HTTP requests. A web page may load HTML, CSS, JavaScript, images, APIs, and many other assets.

Three concepts to keep separate:

- **TCP connection:** a data transport channel between two network endpoints, identified by local/remote addresses, ports, and socket state.
- **HTTP request:** an application request such as `GET /index.html` or `POST /api/orders`.
- **HTTP/2 stream:** a bidirectional logical flow identified within an HTTP/2 connection; each stream carries one independent request/response.

In HTTP/1.1, a persistent TCP connection normally serves multiple requests **sequentially**. In HTTP/2, one TCP connection can contain multiple concurrently active streams.

```mermaid
flowchart TB
    subgraph H1["HTTP/1.1: one persistent connection"]
      C1["TCP connection"] --> R1["Request 1"]
      R1 --> S1["Response 1"]
      S1 --> R2["Request 2"]
      R2 --> S2["Response 2"]
      S2 --> R3["Request 3"]
    end
    subgraph H2["HTTP/2: multiplexing"]
      C2["One TCP + TLS connection"] --> A["Stream 1: HTML"]
      C2 --> B["Stream 3: CSS"]
      C2 --> D["Stream 5: API"]
      C2 --> E["Stream 7: Image"]
    end
```

This diagram illustrates logical requests/streams. In reality, HTTP/2 splits data into frames and can interleave frames from multiple streams over the same connection.

### 1.1. Why counting requests by connection count can mislead

Suppose Nginx has 100 client TCP connections:

- With HTTP/1.1, many connections may sit idle in keep-alive; each may have no active request running.
- With HTTP/2, one connection may carry many simultaneous streams.
- A proxied request may open an additional upstream connection or reuse an idle upstream connection.
- A WebSocket can keep a connection open long while hosting only one communication session.
- An HTTP/2 stream can finish fast while the connection stays open for future streams.

Therefore, observe **both connections and request/stream activity**. Looking at socket counts alone does not reveal application-layer concurrency.

## 2. HTTP/1.1: persistent connections and pipelining

### 2.1. Persistent keep-alive

HTTP/1.1 supports persistent connections: after completing a response, both sides can keep the TCP connection open for reuse by the next request.

Example:

```http
GET /index.html HTTP/1.1
Host: app.example.test

GET /style.css HTTP/1.1
Host: app.example.test
```

Typically, the client sends the next request after the previous response finishes. Connection reuse helps reduce:

- Number of TCP connection setups.
- Number of TLS handshakes for HTTPS.
- Socket and handshake overhead on both client and server.
- Initialization latency for subsequent assets.

Keep-alive **does not** mean multiple HTTP/1.1 requests run concurrently on the same connection. To execute multiple requests concurrently, clients usually open multiple parallel TCP connections.

### 2.2. HTTP/1.1 pipelining

HTTP/1.1 includes pipelining: a client can send multiple requests back-to-back without waiting for each individual response. However, responses must be returned in the exact request order on that connection.

```text
Client sends:  R1 → R2 → R3
Server returns: S1 → S2 → S3
```

If R1 takes a long time, S2 and S3 must wait even if the backend could finish them faster. This is a form of **HTTP/1.1-layer head-of-line blocking**. Pipelining is not widely used by modern browsers as a concurrency mechanism; they typically open multiple connections instead.

### 2.3. Client-side keep-alive and timeouts

Nginx can tune how long idle client connections stay open:

```nginx
http {
    keepalive_timeout 30s;
}
```

`keepalive_timeout` specifies how long Nginx waits on an inactive persistent client connection before closing it. It is not the total time allowed for an active request and not a backend read timeout.

You can cap how many requests are served over one connection:

```nginx
http {
    keepalive_requests 1000;
}
```

Once the limit is reached, the connection closes after processing the corresponding request; the client can open a new connection. Suitable values depend on traffic, memory, and TLS handshake costs. Setting it too low forces constant reconnects; keeping connections infinitely ignores resource lifecycles.

### 2.4. Keep-alive does not guarantee a healthy backend

If a client connection stays open yet the backend has stopped, new requests can still encounter upstream errors. Keep-alive manages client connection reuse; health checks, timeouts, retries, and load balancing are separate mechanisms.

## 3. HTTP/2: streams and multiplexing

HTTP/2 preserves HTTP's request/response model while changing wire transport. Instead of each request being a standalone text stream as in HTTP/1.1, HTTP/2 uses a **binary framing layer**.

An HTTP/2 connection can carry many streams. Each stream has its own ID, and frames from multiple streams can interleave.

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx HTTP/2
    C->>N: HEADERS stream 1 (GET /)
    C->>N: HEADERS stream 3 (GET /app.css)
    C->>N: HEADERS stream 5 (GET /api/items)
    N-->>C: HEADERS stream 1 (200)
    N-->>C: DATA stream 3 (CSS chunk)
    N-->>C: DATA stream 1 (HTML chunk)
    N-->>C: HEADERS stream 5 (200)
    N-->>C: DATA stream 5 (JSON chunk)
    N-->>C: DATA stream 3 (CSS end)
```

Frames do not have to arrive in request completion order. The client can receive interleaved responses for streams 1, 3, and 5 over the same TCP connection.

### 3.1. Basic frame types

| Frame | Role |
|---|---|
| `HEADERS` | Carries request/response headers and stream metadata |
| `DATA` | Carries body payload |
| `SETTINGS` | Exchanges connection parameters, e.g., max concurrent streams |
| `WINDOW_UPDATE` | Adjusts flow-control windows |
| `PING` | Checks/measures round-trip time at the HTTP/2 layer |
| `RST_STREAM` | Cancels a single stream |
| `GOAWAY` | Signals imminent connection closure and last accepted stream |

Each frame belongs to either the connection or a specific stream depending on type. Frames can interleave to support multiplexing.

### 3.2. Stream IDs

Client-initiated streams typically use odd IDs; server-initiated streams use even IDs where protocol rules allow. A connection can carry multiple concurrent streams, each with its own lifecycle.

In Nginx logs, variables such as `$connection` and `$connection_requests` help track which connection served a request and how many requests traversed that connection. They do not capture complete frame traces or stream IDs. When detailed stream IDs/frames are needed, use dedicated HTTP/2 tools such as `nghttp` or packet captures under appropriate TLS conditions.

### 3.3. HPACK and header compression

HTTP/2 uses HPACK to compress headers. The goal is reducing overhead from repeated headers such as `user-agent`, `accept`, `cookie`, and other common fields.

Header compression does not mean every request is tiny or risk-free. Large cookies, excessive custom headers, and poorly compressible values still consume bandwidth, memory, and CPU. Nginx enforces its own header and request limits; do not raise limits simply to accommodate clients sending abnormal headers.

### 3.4. What does multiplexing improve?

- Multiple requests can progress simultaneously on a single connection.
- No need to open a separate TCP connection per asset.
- Reduces TCP/TLS handshakes when a client fetches many assets from the same origin.
- Prevents an HTTP/1.1 response from blocking subsequent responses on the same connection.
- Leverages an established connection for multiple requests/responses.

However, multiplexing does not make CPU, RAM, bandwidth, or backends infinite. Many streams still consume resources and can place heavy pressure on applications.

## 4. Multiplexing does not eliminate all head-of-line blocking

An important point: HTTP/2 removes many HTTP/1.1 queuing issues on a single connection, yet HTTP/2 running over TCP still experiences **TCP-level head-of-line blocking**.

If a TCP segment is lost, TCP must handle retransmission and preserve byte-stream order. Frames belonging to multiple streams sharing that TCP byte stream can all be delayed until the lost segment is recovered.

```mermaid
flowchart TD
    A["HTTP/2 streams 1, 3, 5"] --> B["One TCP byte stream"]
    B --> C{"TCP segment lost?"}
    C -->|No| D["Frames continue decoding"]
    C -->|Yes| E["TCP retransmission / byte order wait"]
    E --> F["Multiple streams may stall together"]
    D --> G["Nginx processes each stream"]
    F --> G
```

HTTP/3 uses QUIC over UDP and implements transport-layer per-stream delivery, preventing a single packet loss from stalling unrelated streams. Yet HTTP/3 is a distinct protocol, not something automatically gained by enabling HTTP/2 multiplexing.

### 4.1. Two-level flow control

HTTP/2 implements flow control at:

- **Stream level:** limits data sent on individual streams.
- **Connection level:** limits total data sent across the entire connection.

Receivers use `WINDOW_UPDATE` to advertise capacity to accept more data. Flow control lets receivers pace senders and prevents one side from flooding data beyond consumption capacity.

Flow control differs from rate limiting:

- Flow control paces bytes in flight on a connection/stream.
- Rate limiting throttles request rates by a key/policy.
- Concurrency limiting caps simultaneous active operations.

One slow stream does not necessarily impact other streams identically, though TCP-level packet loss can still affect every stream on the connection.

## 5. TLS ALPN: how Nginx and clients pick HTTP/2

With HTTPS, HTTP/2 is typically negotiated via **ALPN (Application-Layer Protocol Negotiation)** during the TLS handshake. The client advertises supported protocols, for example:

```text
Client ALPN protocols: h2, http/1.1
Server selects:        h2
```

- `h2` is the ALPN identifier for HTTP/2 over TLS.
- `http/1.1` is HTTP/1.1.
- If `h2` cannot be negotiated, client and server fall back to HTTP/1.1 if both support it.

**SNI and ALPN have different roles:**

| TLS component | Purpose |
|---|---|
| SNI | Tells the server which hostname the client wants to connect to so it picks the right TLS virtual host/certificate |
| ALPN | Negotiates the application-layer protocol, e.g., HTTP/2 vs. HTTP/1.1 |
| Certificate SAN | Lets the client verify the certificate matches the hostname |
| HTTP Host / `:authority` | Identifies request authority after TLS is established |

A certificate matching the hostname does not prove HTTP/2 was negotiated; ALPN `h2` is what confirms protocol selection.

### 5.1. Checking HTTP/2 module support in Nginx

HTTP/2 support depends on the module built into the binary. Check:

```bash
nginx -V 2>&1
```

Look for the option:

```text
--with-http_v2_module
```

Without the module, HTTP/2 directives are rejected or unsupported. Also verify you are checking the right running binary, as environments can have multiple Nginx installations.

### 5.2. Modern configuration syntax

In newer Nginx releases supporting the standalone `http2` directive (introduced in Nginx 1.25.1), you can write:

```nginx
server {
    listen 443 ssl;
    http2 on;

    server_name app.example.test;

    ssl_certificate /etc/nginx/tls/app/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/app/privkey.pem;

    location / {
        proxy_pass http://app_backend;
    }
}
```

In older versions, the common syntax is:

```nginx
server {
    listen 443 ssl http2;
    server_name app.example.test;

    ssl_certificate /etc/nginx/tls/app/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/app/privkey.pem;

    location / {
        proxy_pass http://app_backend;
    }
}
```

The `http2` parameter on `listen` is deprecated in newer releases; use the syntax matching your deployed version. Do not combine both carelessly. Run `nginx -t` after choosing syntax.

### 5.3. HTTP/1.1 can still be served on the same listener

Enabling HTTP/2 does not mean accepting HTTP/2 exclusively. An HTTPS listener can negotiate `h2` or `http/1.1` via ALPN depending on client/server support. This ensures compatibility across browsers and API clients of varying capabilities.

Do not rely on clients sending `Upgrade: h2c` as a standard mechanism for browsers to switch to HTTP/2 over TLS. For HTTPS, ALPN is the primary negotiation path.

## 6. Configuring Nginx to serve HTTP/1.1 and HTTP/2 on the frontend

The example below illustrates an HTTPS virtual host accepting both protocols and proxying to an HTTP/1.1 backend:

```nginx
http {
    upstream app_backend {
        server 127.0.0.1:9000;
        keepalive 32;
    }

    server {
        listen 443 ssl;
        http2 on;
        server_name app.example.test;

        ssl_certificate /etc/nginx/tls/app/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/app/privkey.pem;

        location / {
            proxy_pass http://app_backend;

            # Upstream side is HTTP/1.1 to support keepalive.
            proxy_http_version 1.1;
            proxy_set_header Connection "";

            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        }
    }
}
```

This is a fragment inside the `http` context; you still need `events`, process configuration, certificates/keys, and a backend. On older Nginx versions, replace `http2 on;` with the syntax supported by that version.

### 6.1. Frontend HTTP/2 does not require upstream HTTP/2

The path can be:

```text
Browser -- HTTP/2 over TLS --> Nginx -- HTTP/1.1 --> Backend
```

Nginx receives HTTP/2 streams, processes each request, and sends corresponding HTTP/1.1 requests on the proxy leg. This is very common and not a misconfiguration.

The protocol between Nginx and the backend is an independent decision:

- HTTP proxy can use HTTP/1.1 to the backend.
- gRPC typically uses HTTP/2 on the upstream hop via `grpc_pass`.
- Traditional WebSocket proxying uses HTTP/1.1 Upgrade on the applicable hop.
- HTTPS upstreams add a separate TLS handshake and certificate verification.

Never assume that because the browser sends HTTP/2, the backend must support HTTP/2.

### 6.2. Upstream keepalive is an idle connection cache

In the example:

```nginx
upstream app_backend {
    server 127.0.0.1:9000;
    keepalive 32;
}
```

`keepalive 32` sets the cache size of **idle** upstream connections retained per worker under the upstream keepalive mechanism. It is **not** a limit on total active connections to the backend.

To use HTTP/1.1 upstream keepalive with HTTP proxy, use matching settings such as `proxy_http_version 1.1;` and clear `Connection: close` with `proxy_set_header Connection "";` as shown. This is an upstream connection reuse mechanism independent of frontend HTTP/2 multiplexing.

### 6.3. Connection-specific headers do not belong in HTTP/2

HTTP/2 forbids connection-specific headers such as:

- `Connection`
- `Keep-Alive`
- `Proxy-Connection`
- `Transfer-Encoding` (protocol exception around `TE: trailers`)

Nginx handles framing and protocol translation between hops. Do not attempt to emit `Connection: keep-alive` inside HTTP/2 requests as done in HTTP/1.1. When Nginx proxies to HTTP/1.1, headers are generated per upstream-hop policy.

## 7. Limiting concurrent streams with http2_max_concurrent_streams

An HTTP/2 connection can open many streams, yet the server can cap how many concurrent streams are permitted.

```nginx
http {
    http2_max_concurrent_streams 128;
}
```

Or placed inside a matching `server`:

```nginx
server {
    listen 443 ssl;
    http2 on;

    http2_max_concurrent_streams 64;
}
```

The `http2_max_concurrent_streams` directive caps maximum simultaneous streams on a single HTTP/2 connection. Higher values allow more concurrent requests at once, yet increase potential resource consumption to manage.

### 7.1. This limit is not TCP connection count

Suppose:

- A client has one HTTP/2 connection.
- Server allows up to 64 concurrent streams per connection.
- Client sends 40 simultaneous requests.

Normally, all 40 streams run concurrently on one TCP connection. If the client wants to open more streams past the limit, it may queue, throttle concurrency, or open another connection depending on implementation and protocol state.

Do not interpret `http2_max_concurrent_streams 64;` as "Nginx accepts only 64 clients" or "the entire server runs only 64 requests."

### 7.2. Choosing values based on resources

Too low a limit queues requests on the client, hurting page load latency for asset-heavy pages. Too high a limit allows one connection to spawn many active requests, consuming worker RAM, CPU, upstream file descriptors, and application resources.

When tuning, measure:

- Concurrent streams/requests.
- Worker RAM and container memory.
- CPU, TLS cost, and network throughput.
- Upstream connection counts, queues, and latency.
- 429/502/503/504 rates and timeout errors.
- Load from a single client IP vs. aggregate load.

No single value is optimal for every website.

## 8. Connection capacity, worker_connections, and file descriptors

### 8.1. worker_connections

`worker_connections` limits the maximum simultaneous connections one worker can open, covering **both client connections and upstream connections**:

```nginx
events {
    worker_connections 4096;
}
```

It counts connections/sockets managed by the worker, not individual HTTP/2 streams as separate TCP sockets. Even so, each stream requires processing state, buffers, request contexts, and may trigger upstream connections.

### 8.2. worker_processes and theoretical limits

Example:

```nginx
worker_processes auto;

events {
    worker_connections 4096;
}
```

With N workers, multiplying N × 4096 gives only a **rough theoretical upper bound** on configured worker connection slots. Actual capacity also depends on:

- Process and OS file descriptor limits.
- RAM, CPU, network bandwidth, and socket buffers.
- Ratio of client connections to upstream connections.
- Active HTTP/2 streams and requests.
- TLS handshakes, idle keep-alive connections, and long-lived connections.
- Modules, caches, logs, and other sockets.

Never treat this product as a guaranteed concurrent user count without load testing.

### 8.3. File descriptors

Each socket typically consumes one file descriptor. Workers also need descriptors for log files, static files, caches, temp files, and internal resources.

Process limits can be set in the main context:

```nginx
worker_rlimit_nofile 8192;
```

Actual limits still depend on what the OS/service manager grants the process. When Nginx runs under systemd, containers, or orchestrators, verify service/container limits; editing the Nginx directive alone does not raise external limits.

When encountering errors like:

```text
worker_connections are not enough
```

or file/socket open failures exceeding limits, check `worker_connections`, `worker_rlimit_nofile`, process/OS limits, and actual connection counts.

### 8.4. HTTP/2 changes connection usage patterns

HTTP/2 can reduce client TCP connection counts relative to HTTP/1.1 when a client loads many resources, yet that does not reduce total resource consumption proportionally. One HTTP/2 connection can carry many active requests; each request still requires processing and can generate independent upstream activity.

A reverse proxy can exhibit:
- Fewer client TCP sockets.
- More concurrent HTTP/2 streams.
- Many active backend requests.
- Upstream socket counts governed by keepalive, protocol, and backend state.

Capacity planning must track **connection counts and request concurrency side by side**.

## 9. limit_conn and limit_req in an HTTP/2 environment

### 9.1. limit_conn: limiting concurrent activity by key

Example limiting concurrent activity per client IP:

```nginx
http {
    limit_conn_zone $binary_remote_addr zone=perip:10m;

    server {
        listen 443 ssl;
        http2 on;

        location /api/ {
            limit_conn perip 20;
            proxy_pass http://api_backend;
        }
    }
}
```

A crucial Nginx detail: **with HTTP/2 and HTTP/3, each concurrent request counts as a separate connection for the purpose of the `limit_conn` module**. Therefore, a limit of 20 does not mean a client can open only 20 TCP sockets; it limits concurrent requests tracked by key.

If clients sit behind NAT, multiple users share one IP and share the quota. If keying by session/tenant, ensure that value comes from a verified trusted source; never trust arbitrary client headers.

### 9.2. limit_req: limiting request rate

```nginx
http {
    limit_req_zone $binary_remote_addr zone=api_rate:10m rate=10r/s;

    server {
        listen 443 ssl;
        http2 on;

        location /api/ {
            limit_req zone=api_rate burst=20 nodelay;
            proxy_pass http://api_backend;
        }
    }
}
```

`limit_req` throttles request rate by key and configured rate. It differs from `limit_conn`:

| Mechanism | Controls | Example goal |
|---|---|---|
| `http2_max_concurrent_streams` | Concurrent streams on one HTTP/2 connection | Bound multiplexing on a single connection |
| `limit_conn` | Concurrent requests/connections by key | Prevent one client from running too many active requests |
| `limit_req` | Request rate over time by key | Cap request rate |
| `worker_connections` | Socket connections per worker | Protect connection-layer capacity |

One client might send slow requests holding high concurrency; another client might fire bursts of short requests at very high speed. Choose limits matching the behavior you want to control.

### 9.3. HTTP/2 does not automatically bypass rate limits

Multiplexing allows a client to dispatch many requests rapidly over a single connection. If rate limits were designed under the assumption "one TCP connection equals one request," policies may underestimate load. Use request-limiting modules with proper keys and test with a real HTTP/2 client.

## 10. Client-side and upstream-side timeouts

Timeouts are often misconfigured because directives have similar names yet govern different communication segments.

| Directive | Direction | Meaning |
|---|---|---|
| `client_header_timeout` | Client → Nginx | Time to receive complete request headers |
| `client_body_timeout` | Client → Nginx | Maximum interval between successive reads of request body |
| `send_timeout` | Nginx → Client | Maximum interval between successive writes to client |
| `keepalive_timeout` | Client ↔ Nginx | Idle connection retention time |
| `proxy_connect_timeout` | Nginx → Upstream | Backend connection establishment time |
| `proxy_send_timeout` | Nginx → Upstream | Interval between request writes to backend |
| `proxy_read_timeout` | Upstream → Nginx | Interval between response reads from backend |

### 10.1. Timeouts between I/O operations, not total duration

Example:

```nginx
server {
    client_header_timeout 10s;
    client_body_timeout 30s;
    send_timeout 30s;

    location /api/ {
        proxy_connect_timeout 3s;
        proxy_send_timeout 30s;
        proxy_read_timeout 60s;
        proxy_pass http://api_backend;
    }
}
```

These values are lab examples only. Timeouts such as `client_body_timeout`, `send_timeout`, `proxy_send_timeout`, and `proxy_read_timeout` generally measure the interval between I/O operations, not the total time a request may exist.

For example, a backend can stream a response for 10 minutes as long as data flows within the timeout gap; conversely, a silent gap exceeding `proxy_read_timeout` can terminate the request even when total response size is small.

### 10.2. keepalive_timeout is not a request timeout

`keepalive_timeout` applies when a connection is idle waiting for the next request. A request actively transmitting a response is not closed simply because the keep-alive idle period elapsed.

With HTTP/2, a connection can hold multiple active streams; the connection is not idle while eligible activity continues. Do not use `keepalive_timeout` to handle slow backend responses; inspect timeouts on the right hop.

### 10.3. Client and upstream timeouts can yield different outcomes

Suppose:

- Browser maintains an HTTP/2 connection to Nginx.
- Nginx sends an HTTP/1.1 request to the backend.
- Backend waits on a database and sends no bytes for 90 seconds.
- `proxy_read_timeout` is 60 seconds.

Nginx can close the request due to upstream silence, while the client's HTTP/2 connection remains alive for other streams. One failing stream does not necessarily tear down the entire HTTP/2 connection.

## 11. HTTP/2 does not mean every HTTP/1.1 feature works unchanged

### 11.1. Connection-specific headers

HTTP/2 forbids headers such as `Connection: keep-alive` or `Upgrade: websocket` in the HTTP/1.1 sense. Nginx handles protocol translation when proxying across hops.

Do not copy raw HTTP/1.1 headers onto HTTP/2 requests expecting them to work identically.

### 11.2. WebSocket

Traditional WebSocket starts with an HTTP/1.1 Upgrade and becomes a bidirectional tunnel. A typical proxy configuration:

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

server {
    listen 443 ssl;
    http2 on;

    location /ws/ {
        proxy_pass http://websocket_backend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_read_timeout 1h;
    }
}
```

This example demonstrates **HTTP/1.1 Upgrade on the proxy hop to the backend**. Do not assume HTTP/2 uses `Upgrade`/`Connection` headers like HTTP/1.1. If clients need WebSocket over HTTP/2 Extended CONNECT, check explicit support across Nginx, client, and infrastructure; do not assume classic WebSocket config automatically covers every WebSocket-over-HTTP/2 scenario.

### 11.3. SSE

Server-Sent Events typically use a long HTTP response and a single stream. HTTP/2 can carry SSE on one stream without needing a separate TCP connection per event stream. Each stream still consumes resources, requiring attention to buffering, flushing, timeouts, client reconnects, and flow control.

### 11.4. gRPC

gRPC uses HTTP/2 for framing and streams on its protocol leg. With Nginx, `grpc_pass` is typically used toward gRPC backends; this configuration differs from HTTP `proxy_pass`. Do not assume a normal HTTP/1.1 upstream proxy serves gRPC simply because clients connect to Nginx via HTTP/2.

## 12. TLS session reuse and HTTP/2 connection reuse

HTTP/2 multiplexing runs over an established connection. TLS session resumption is a separate mechanism:

- **Connection reuse:** continuing to use the same active TCP/TLS connection for multiple requests/streams.
- **TLS session resumption:** establishing a new TCP/TLS connection while abbreviating the handshake using session tickets/caches per TLS mechanisms.
- **HTTP/2 multiplexing:** carrying multiple concurrent streams on the same HTTP/2 connection.

Do not conflate these three mechanisms. HTTP/2 tuning does not replace secure TLS configuration; session resumption does not mean requests are multiplexed onto the same old connection.

Under certain conditions, browsers can coalesce an HTTP/2 connection across multiple origins if authority, certificate, and network conditions align. Thus, the initial TLS connection's SNI and each request's HTTP `:authority` do not always match. Virtual host design must handle authority properly rather than relying on a naive string comparison for security validation.

## 13. Logging and observing real protocols

### 13.1. Access log

Declare a log format in the `http` context:

```nginx
http {
    log_format connection_trace
        'time="$time_iso8601" '
        'client=$remote_addr '
        'protocol="$server_protocol" '
        'connection=$connection '
        'connection_requests=$connection_requests '
        'status=$status '
        'request_time=$request_time '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        '"$request"';

    server {
        listen 443 ssl;
        http2 on;

        access_log /var/log/nginx/connection-trace.log connection_trace;
    }
}
```

Useful variables:

| Variable | Meaning |
|---|---|
| `$server_protocol` | Protocol of the request, e.g., `HTTP/1.1` or `HTTP/2.0` |
| `$connection` | Sequential connection number assigned by Nginx |
| `$connection_requests` | Number of requests served through that connection |
| `$request_time` | Request processing time as measured by Nginx |
| `$upstream_addr` | Peer address(es) attempted, potentially multiple on retries |
| `$upstream_status` | Status codes from upstream attempts |
| `$status` | Final status sent to client |

With HTTP/2, multiple requests can appear with the same connection ID and incrementing request counts. Access logs show request/connection activity; inspecting individual frames and stream IDs requires dedicated tools.

### 13.2. Counting HTTP/1.1 and HTTP/2

You can aggregate access logs by `$server_protocol` to find the ratio of HTTP/1.1 vs. HTTP/2 requests. Be careful: request share is not TCP connection share or user share. A single HTTP/2 connection can generate many log lines.

### 13.3. Do not log sensitive data just to debug multiplexing

Protocol, connection ID, request time, status, and upstream address usually suffice for baseline analysis. Avoid logging `Authorization`, cookies, session tokens, and request bodies unless explicitly required with proper access control and retention policies.

## 14. Standalone lab: testing HTTP/1.1 and HTTP/2 on the same listener

Lab goals:

- Run an isolated Nginx instance on loopback.
- Serve HTTPS for hostname `app.h2.test`.
- Allow HTTP/1.1 and HTTP/2 on the same listener.
- Use `curl` to confirm the negotiated protocol.
- Use `openssl s_client` to observe ALPN.
- Inspect access logs to see multiple requests over the same connection.
- If `nghttp` is available, observe multiple streams on one HTTP/2 connection.

**Limitations:** This is a client-side protocol lab. The mock backend runs inside the same Nginx instance so no external service is needed; it does not simulate production load, multiple workers, TLS offload, or separate failure domains.

### 14.1. Preparing directories

On a test Linux system with Nginx, OpenSSL, and curl:

```bash
mkdir -p /tmp/nginx-h2-lab/certs
mkdir -p /tmp/nginx-h2-lab/logs
```

Use loopback port `18443` for frontend and `19000` for the mock backend. Confirm ports are free and the Nginx worker has permissions to read certificates/keys and write logs. Do not use production PIDs, ports, or directories.

### 14.2. Creating a test certificate with SAN

```bash
openssl req -x509 -newkey rsa:2048 -sha256 -nodes \
  -keyout /tmp/nginx-h2-lab/certs/app.key \
  -out /tmp/nginx-h2-lab/certs/app.crt \
  -days 2 \
  -subj "/CN=app.h2.test" \
  -addext "subjectAltName=DNS:app.h2.test"
```

This self-signed certificate is strictly for the lab. Use it as a test CA trust anchor with `curl --cacert`; never install it into production trust stores or serve it on public websites.

### 14.3. Complete Nginx configuration

Save at `/tmp/nginx-h2-lab/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-h2-lab/nginx.pid;
error_log /tmp/nginx-h2-lab/logs/error.log notice;

events {
    worker_connections 512;
}

http {
    log_format h2_trace
        'protocol="$server_protocol" '
        'connection=$connection '
        'connection_requests=$connection_requests '
        'status=$status '
        'request_time=$request_time '
        '"$request"';

    access_log /tmp/nginx-h2-lab/logs/access.log h2_trace;

    # Mock HTTP backend, listening on loopback only.
    server {
        listen 127.0.0.1:19000;
        server_name backend.h2.test;

        default_type text/plain;

        location / {
            return 200 "backend response: $request_uri\n";
        }
    }

    # HTTPS frontend accepting HTTP/1.1 and HTTP/2.
    server {
        listen 127.0.0.1:18443 ssl;
        http2 on;
        server_name app.h2.test;

        ssl_certificate /tmp/nginx-h2-lab/certs/app.crt;
        ssl_certificate_key /tmp/nginx-h2-lab/certs/app.key;

        location / {
            proxy_pass http://127.0.0.1:19000;
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
        }
    }
}
```

If an older Nginx version does not support `http2 on;`, replace with:

```nginx
listen 127.0.0.1:18443 ssl http2;
```

Do not use both simultaneously. If `nginx -t` reports unknown directive or invalid parameter, check `nginx -v`, `nginx -V`, and HTTP/2 module support before proceeding.

### 14.4. Validating configuration and starting

```bash
nginx -t \
  -c /tmp/nginx-h2-lab/nginx.conf \
  -p /tmp/nginx-h2-lab/
```

`nginx -t` validates configuration without starting the instance. If valid and ports are free:

```bash
nginx \
  -c /tmp/nginx-h2-lab/nginx.conf \
  -p /tmp/nginx-h2-lab/
```

Do not run the start command again if the lab is already running. When editing config, always pass `-c` and `-p` to validate/reload the test instance.

### 14.5. Testing HTTP/2 with curl

```bash
curl --noproxy '*' -i \
  --resolve app.h2.test:18443:127.0.0.1 \
  --cacert /tmp/nginx-h2-lab/certs/app.crt \
  --http2 \
  https://app.h2.test:18443/one
```

Check which HTTP version curl actually used:

```bash
curl --noproxy '*' -sS -o /dev/null \
  --resolve app.h2.test:18443:127.0.0.1 \
  --cacert /tmp/nginx-h2-lab/certs/app.crt \
  --http2 \
  -w 'HTTP version: %{http_version}\n' \
  https://app.h2.test:18443/one
```

If output is `2`, curl used HTTP/2. If `1.1`, check ALPN, module, listener config, and curl build. Depending on build, `--http2` can try HTTP/2 and fall back to HTTP/1.1; therefore **check `%{http_version}`**, not merely that curl exited successfully.

### 14.6. Comparing HTTP/1.1

```bash
curl --noproxy '*' -i \
  --resolve app.h2.test:18443:127.0.0.1 \
  --cacert /tmp/nginx-h2-lab/certs/app.crt \
  --http1.1 \
  https://app.h2.test:18443/one
```

Same hostname and listener, client requests HTTP/1.1. Nginx negotiates ALPN `http/1.1` and returns an HTTP/1.1 response.

This proves one listener can support both protocols; each protocol does not need a separate IP.

### 14.7. Observing ALPN with OpenSSL

```bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -servername app.h2.test \
  -alpn h2,http/1.1 \
  -CAfile /tmp/nginx-h2-lab/certs/app.crt \
  -verify_hostname app.h2.test \
  -verify_return_error \
  < /dev/null
```

Look for a line like:

```text
ALPN protocol: h2
```

If you see `http/1.1`, server/client selected HTTP/1.1. If no protocol was selected, check client ALPN offer, HTTP/2 module, server config, and TLS library.

This command checks TLS/ALPN without sending an HTTP GET. It does not prove backend proxying works; use curl to verify HTTP request/response handling.

### 14.8. Observing multiple streams on one connection

If `nghttp` from nghttp2 is installed, send multiple requests to the same origin:

```bash
nghttp -nv \
  https://app.h2.test:18443/one \
  https://app.h2.test:18443/two \
  https://app.h2.test:18443/three
```

Ensure the tool resolves the hostname to loopback in the lab environment (e.g., DNS/hosts mapping in a test container or a resolve mechanism supported by your tool version). Inspect output for a single HTTP/2 connection and multiple stream IDs. Exact formatting depends on the nghttp2 version.

Without `nghttp`, access logs still show protocol and connection ID across requests. Send a few requests:

```bash
curl --noproxy '*' -sS \
  --resolve app.h2.test:18443:127.0.0.1 \
  --cacert /tmp/nginx-h2-lab/certs/app.crt \
  --http2 https://app.h2.test:18443/one

curl --noproxy '*' -sS \
  --resolve app.h2.test:18443:127.0.0.1 \
  --cacert /tmp/nginx-h2-lab/certs/app.crt \
  --http2 https://app.h2.test:18443/two
```

Two separate curl invocations **do not guarantee** connection reuse because each process opens its own connection. To demonstrate multiplexing over one connection, use a client that retains the connection and opens multiple streams such as `nghttp`, or inspect browser/equivalent tool traces.

### 14.9. Reading the access log

```bash
tail -n 30 /tmp/nginx-h2-lab/logs/access.log
```

The log may show:

```text
protocol="HTTP/2.0" connection=7 connection_requests=1 status=200 ...
protocol="HTTP/2.0" connection=7 connection_requests=2 status=200 ...
```

This is only an example. When requests genuinely share a connection, you see the same connection ID and rising request counts. If each curl ran separately, connection IDs will typically differ.

### 14.10. Stopping the lab

```bash
nginx -s quit \
  -c /tmp/nginx-h2-lab/nginx.conf \
  -p /tmp/nginx-h2-lab/
```

Confirm the lab instance stopped before cleaning up the directory. Never run stop against production Nginx PIDs/configs.

## 15. Reading results and diagnosing by layer

When clients report a website is slow or failing to load, do not immediately blame HTTP/2. Check layer by layer:

1. **DNS and TCP:** does the hostname point to the right endpoint; is port 443 accepting connections?
2. **TLS:** are certificate/SNI right; does the handshake complete?
3. **ALPN:** do client and server negotiate `h2`?
4. **HTTP:** are status, Host/`:authority`, request headers, and routing right?
5. **Nginx capacity:** are worker connections, file descriptors, memory, or stream concurrency constrained?
6. **Upstream:** is the backend reachable, responding properly, and using appropriate timeouts?
7. **Application:** are DB, cache, queues, or downstream dependencies slow?

### 15.1. Command to check protocol

```bash
curl -sS -o /dev/null \
  -w 'version=%{http_version} status=%{http_code} total=%{time_total}\n' \
  --http2 https://app.example.test/
```

The `version` output confirms the actual HTTP version used for the request. If an environment proxy is active, pass `--noproxy '*'` in labs or configure the proxy properly to avoid checking the wrong endpoint.

### 15.2. Checking TLS and ALPN

```bash
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -alpn h2,http/1.1 \
  -showcerts < /dev/null
```

Check:

- Does the presented certificate match the hostname?
- Are the chain and validity dates valid?
- Does ALPN select `h2`?
- Is the connected IP the expected endpoint?

### 15.3. Checking config and binary

```bash
nginx -v 2>&1
nginx -V 2>&1
nginx -t
nginx -T
```

`nginx -T` can display sensitive configuration details. Read/share output only within authorized scope; redact secrets, tokens, sensitive paths, and internal details when needed.

### 15.4. Common symptoms

| Symptom | Possibility | Direction to check |
|---|---|---|
| curl uses HTTP/1.1 despite `--http2` | curl build lacks HTTP/2, ALPN didn't pick h2, or Nginx lacks module | `curl -V`, `openssl s_client -alpn`, `nginx -V` |
| Nginx reports unknown directive `http2` | Older version or module/build lacks syntax support | Check version and use matching syntax |
| Nginx reports invalid `http2` parameter in `listen` | Modern/legacy syntax used on wrong version | Use `http2 on;` or `listen` parameter per version |
| TLS succeeds yet HTTP/2 is not negotiated | ALPN/client/server configuration | Check ALPN and selected protocol |
| Requests queue despite HTTP/2 | Hit max concurrent streams, slow upstream, or client queue | Measure streams, backend latency, concurrency |
| Nginx reports insufficient worker connections | Socket count exceeded worker limit | `worker_connections`, worker count, upstream sockets |
| File/socket open failures | File descriptor limit or OS service limit | `worker_rlimit_nofile`, process/OS limits |
| One client generates many concurrent requests | Normal multiplexing or misbehaving client | `limit_conn`, `limit_req`, stream concurrency |
| 429 appears with many streams | Rate limiting or app policy | Check `limit_req`, key, and burst |
| 503/`limit_conn` under HTTP/2 | Per-key concurrency exceeded limit | Remember each concurrent request counts separately for `limit_conn` |
| HTTP/2 frontend yet backend returns protocol errors | Mismatched upstream protocol/headers | Check `proxy_http_version`, `grpc_pass`, WebSocket path |
| One stream errors yet connection stays alive | Per-request/stream error or upstream timeout | Read status/logs per request; do not assume connection died |
| All streams on one connection slow together | TCP packet loss, congestion, or client/network issue | Network retransmissions, latency, connection metrics |
| HTTP/2 slower than HTTP/1.1 in a test | TLS, CPU, proxy, network, concurrency, or non-equivalent test | Compare identical workload, protocol trace, latency distribution |
| WebSocket fails to upgrade over HTTP/2 | Wrong HTTP/1.1 Upgrade usage or missing Extended CONNECT support | Check client protocol and actual websocket config |

### 15.5. Do not confuse multiplexing with throughput

HTTP/2 lets multiple streams progress together, yet total throughput remains bounded by:

- Network bandwidth and TCP congestion control.
- CPU for TLS, header compression, and request processing.
- Flow-control windows.
- Backend, DB, and cache capacity.
- Allowed concurrent streams.
- Disk I/O or buffering for large responses.
- Rate/concurrency limits and timeouts.

A page with 100 small assets may load better due to fewer connection setups; an API backed by a slow backend will not automatically speed up just by switching HTTP/1.1 to HTTP/2.

## 16. Key differences to remember when designing systems

| Feature | HTTP/1.1 | HTTP/2 |
|---|---|---|
| Framing | Text-based message format | Binary frames |
| Persistent connection | Yes | Yes |
| Multiple concurrent requests on one connection | Not normally; pipelining is limited and ordered responses | Yes, via multiple streams |
| Header compression | No equivalent standard header compression in HTTP/1.1 | HPACK |
| Multiplexing | No | Yes |
| Head-of-line | Response ordering in pipelining and separate connections | No HTTP/1.1 response ordering across streams; TCP-level HOL still exists |
| Negotiation over HTTPS | HTTP/1.1 via ALPN or fallback | ALPN `h2` |
| Connection-specific headers | Headers like `Connection` exist | Forbidden in HTTP/2 |
| TCP connection count | Browsers can open multiple connections to an origin | One connection can carry many streams |
| Flow control | TCP/socket at transport layer | TCP plus HTTP/2 stream/connection flow control |
| Backend protocol | Can be HTTP/1.1 | Frontend HTTP/2 does not mandate upstream HTTP/2 |

## 17. HTTP/2 and services behind Nginx

### 17.1. Virtual hosts and SNI

SNI lets Nginx select the TLS server/certificate during handshake; ALPN selects the HTTP protocol. After handshake, HTTP `Host` or `:authority` drives routing. One HTTPS listener can serve HTTP/1.1 and HTTP/2 across multiple virtual hosts, provided certificates, SNI, `server_name`, and routing are configured accurately.

### 17.2. Reverse proxy and upstream

An HTTP/2 frontend can proxy to an HTTP/1.1 upstream. If upstream keepalive is enabled, configure proxy HTTP version and `Connection` header accordingly. Do not count one HTTP/2 client connection as a single backend connection: multiple streams can create multiple upstream operations.

### 17.3. Cache

Nginx proxy caching usually handles responses by cache key and policy. HTTP/2 multiplexing does not automatically isolate cache keys across tenants. When multiple streams request the same resource, verify cache keys, cache locks, authorization, and response headers per application policy.

### 17.4. WebSocket

Traditional WebSocket relies on HTTP/1.1 Upgrade. When accepting client traffic over HTTP/2, verify how clients initiate WebSockets and whether Extended CONNECT is supported; do not use `Connection` headers in HTTP/2 as if it were HTTP/1.1.

### 17.5. gRPC

gRPC uses HTTP/2 and has distinct stream semantics. With Nginx, use gRPC-specific settings like `grpc_pass`; do not proxy gRPC by treating requests as standard HTTP/1.1 JSON.

## 18. Exercises and answers

### Exercise 1. Is keep-alive the same as multiplexing?

An HTTP/1.1 connection serves 20 requests sequentially without closing TCP. Is this multiplexing?

**Answer:** No. That is persistent keep-alive. Multiplexing allows multiple streams with active requests/responses concurrently on the same HTTP/2 connection.

### Exercise 2. How many requests on an HTTP/2 connection?

Nginx sets `http2_max_concurrent_streams 64;`. Does this mean the server accepts only 64 clients?

**Answer:** No. It caps concurrent streams per HTTP/2 connection, not client count or server-wide connection count.

### Exercise 3. Why is ALPN needed?

A client supporting HTTP/1.1 and HTTP/2 connects via HTTPS to Nginx. Which mechanism lets both sides choose the protocol?

**Answer:** ALPN during the TLS handshake. Selecting `h2` uses HTTP/2; selecting `http/1.1` uses HTTP/1.1.

### Exercise 4. How do SNI and ALPN differ?

**Answer:** SNI selects the hostname/TLS virtual server and certificate; ALPN negotiates the application-layer protocol such as HTTP/2 or HTTP/1.1.

### Exercise 5. HTTP/2 frontend, HTTP/1.1 upstream

Browsers send HTTP/2 yet the backend only supports HTTP/1.1. Can Nginx reverse proxy?

**Answer:** Yes. Nginx handles frontend HTTP/2 and generates HTTP/1.1 requests on the upstream leg when configured properly. The two legs are independent.

### Exercise 6. Does worker_connections count streams?

Nginx has 100 HTTP/2 streams on a single client TCP connection. Does `worker_connections` increase by 100 solely for those 100 streams?

**Answer:** Not in terms of socket connections; `worker_connections` counts connections/sockets. Streams still consume request state and resources and can generate upstream connections.

### Exercise 7. limit_conn with HTTP/2

A client has one TCP connection yet 15 concurrent HTTP/2 requests. Can `limit_conn perip 10;` restrict it?

**Answer:** Yes. For HTTP/2 and HTTP/3, each concurrent request counts separately for `limit_conn`, rather than counting only TCP sockets.

### Exercise 8. Does keepalive_timeout close long requests?

A response streams continuously for 5 minutes. Does `keepalive_timeout 30s;` mean Nginx closes the response after 30 seconds?

**Answer:** No. That is the idle timeout waiting for the next request. Response/upstream timeouts are separate directives.

### Exercise 9. proxy_read_timeout

A backend emits chunks steadily, taking 10 minutes total. Will `proxy_read_timeout 60s;` necessarily time out the request at minute 1?

**Answer:** No. It is the interval between successive upstream reads. As long as data keeps arriving within the allowed interval, total duration can exceed 60 seconds.

### Exercise 10. Multiplexing and TCP loss

Can a lost TCP segment on an HTTP/2 connection affect other streams?

**Answer:** Yes. HTTP/2 multiplexing does not eliminate TCP-level head-of-line blocking; TCP must restore byte-stream order before passing data up to HTTP/2.

### Exercise 11. curl --http2 returns version 1.1

Curl succeeds yet `%{http_version}` prints `1.1`. Can we conclude HTTP/2 is working?

**Answer:** No. `--http2` can fall back depending on build/negotiation. Verify the actual version and ALPN.

### Exercise 12. Two curl processes

Two separate curl commands call two URLs on the same hostname. Access logs show different connection IDs. Does that prove Nginx is not multiplexing?

**Answer:** No. Each process opens its own connection. To demonstrate multiplexing, use one client holding the same connection open with multiple streams.

### Exercise 13. HTTP/2 forbids Connection headers

Why should you not send `Connection: keep-alive` in HTTP/2?

**Answer:** HTTP/2 prohibits connection-specific headers such as `Connection` and `Keep-Alive`. Connection lifetime is managed by protocol framing/settings and client/server behavior.

### Exercise 14. WebSocket over HTTP/2

Can you apply an HTTP/1.1 `Upgrade: websocket` and `Connection: upgrade` config directly to an HTTP/2 request?

**Answer:** No. HTTP/2 prohibits those connection-specific headers. WebSocket over HTTP/2 uses Extended CONNECT where supported by client and server; traditional proxying uses HTTP/1.1 Upgrade on the applicable leg.

### Exercise 15. Raising max streams to fix 502

Nginx returns 502 because the backend refuses connections. Will raising `http2_max_concurrent_streams` solve it?

**Answer:** No. Upstream 502 requires checking the backend, connectivity, DNS, timeouts, and retries. Max streams adjusts frontend concurrency, not backend health.

### Exercise 16. HTTP/2 and rate limiting

A client sends 100 requests in one second over a single HTTP/2 connection. Which policy is suited to throttling request rate?

**Answer:** `limit_req` or application/API-layer rate limiting using an appropriate key. `http2_max_concurrent_streams` caps concurrent streams, not requests per second.

## 19. Deployment and operational checklist

- [ ] Determine whether client-facing listeners need HTTP/1.1, HTTP/2, or both.
- [ ] Verify the Nginx binary includes the HTTP/2 module and pick version-appropriate syntax.
- [ ] Confirm certificates, SAN, SNI, and ALPN work properly for target hostnames.
- [ ] Verify the negotiated protocol with curl/ALPN rather than trusting configuration alone.
- [ ] Distinguish HTTP/1.1 keep-alive from HTTP/2 multiplexing.
- [ ] Tune `http2_max_concurrent_streams` based on resources and measurements.
- [ ] Separate connection counts, stream concurrency, and request rates.
- [ ] Size `worker_connections`, file descriptors, OS limits, and RAM.
- [ ] Tune `keepalive_timeout` and `keepalive_requests` for the workload.
- [ ] Design `limit_conn` and `limit_req` with trusted keys.
- [ ] Distinguish client header/body/send timeouts from upstream connect/send/read timeouts.
- [ ] Never use `keepalive_timeout` to address slow backend responses.
- [ ] Verify frontend HTTP/2 and upstream protocols independently.
- [ ] Give WebSocket/gRPC/SSE protocol-correct configs and separate timeouts.
- [ ] Log protocol, connection ID, request count, status, and upstream in access logs when needed.
- [ ] Test HTTP/1.1 clients, HTTP/2 clients, non-ALPN clients, and high stream concurrency.
- [ ] Monitor 429/502/503/504, CPU, RAM, sockets, file descriptors, and upstream latency.
- [ ] Run `nginx -t`, reload the target instance, and verify live behavior after changes.

## 20. Summary

HTTP/1.1 can reuse TCP connections via keep-alive, yet requests on the same connection are usually processed sequentially; pipelining is constrained because responses must stay ordered. HTTP/2 uses streams and binary frames to multiplex multiple concurrent requests/responses over one connection, cutting TCP/TLS connection counts and improving multi-asset loading.

Multiplexing does not remove all limits. Every stream still consumes resources; servers cap concurrency via `http2_max_concurrent_streams`; workers need adequate connections/file descriptors; `limit_conn` and `limit_req` govern distinct load types. HTTP/2 over TCP still faces head-of-line blocking upon packet loss.

In Nginx, separate **client → Nginx protocol** from **Nginx → upstream protocol**. Browsers can speak HTTP/2 while Nginx proxies to an HTTP/1.1 backend. ALPN negotiates HTTP versions; SNI selects TLS identity; HTTP `Host`/`:authority` and `location` control routing. Timeouts must match the exact I/O leg and activity type.

A solid deployment is verified by actual protocol checks, access logs, stream/connection metrics, and controlled load tests—not merely by adding `http2 on;` and assuming multiplexing works everywhere.

## References

- [NGINX — ngx_http_v2_module](https://nginx.org/en/docs/http/ngx_http_v2_module.html)
- [NGINX — ngx_http_core_module: keepalive_timeout](https://nginx.org/en/docs/http/ngx_http_core_module.html#keepalive_timeout)
- [NGINX — ngx_http_core_module: keepalive_requests](https://nginx.org/en/docs/http/ngx_http_core_module.html#keepalive_requests)
- [NGINX — ngx_core_module: worker_connections](https://nginx.org/en/docs/ngx_core_module.html#worker_connections)
- [NGINX — ngx_http_limit_conn_module](https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html)
- [NGINX — ngx_http_limit_req_module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html)
- [NGINX — ngx_http_proxy_module: proxy timeouts and proxy_http_version](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113)
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114)
- [RFC 7301 — TLS Application-Layer Protocol Negotiation Extension](https://www.rfc-editor.org/rfc/rfc7301)
- [RFC 7541 — HPACK: Header Compression for HTTP/2](https://www.rfc-editor.org/rfc/rfc7541)
