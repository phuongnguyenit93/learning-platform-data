# Distinguishing Connections, Requests, HTTP/2 Streams, and Processes

In Nginx's architecture, four concepts—**connection**, **HTTP request**, **HTTP/2 stream**, and **process**—are related yet reside at different layers. Confusing them leads to wrong conclusions such as "every request opens a TCP connection," "each HTTP/2 stream uses a worker," or "`worker_connections` equals concurrent requests."

This lesson belongs to the **Architecture** chapter of the `NETWORK_PROXY_NGINX` module. Examples place Nginx as a web server and reverse proxy in front of backends with TLS/HTTPS, upstreams, and load balancing. Making this distinction also clarifies caching, WebSocket, gRPC, logging, and resource limits in Nginx.

After this lesson, learners will be able to:

- Identify the **unit** and **lifetime scope** of a connection, request, HTTP/2 stream, and process.
- Explain why many concurrent requests can travel over **one** HTTP/2 connection yet require **multiple** upstream connections.
- Describe master/worker processes, event-driven handling, and the lifecycle of a request through Nginx.
- Read configuration and access logs without confusing socket counts, request counts, stream counts, and worker counts.
- Diagnose connection-limit issues, processing bottlenecks, or mismatched expectations when proxying HTTP/2 to backends.

## 1. Four Concepts at Four Different Scopes

| Concept | Nature | When Created? | Scope / Lifetime | What It Is **Not** |
| --- | --- | --- | --- | --- |
| **Connection** | A network connection, typically a TCP socket between two endpoints; HTTPS adds TLS over TCP | Two endpoints establish a connection | Can outlive multiple requests via keep-alive; closes on timeout, error, or explicit close by either side | Not a single request |
| **HTTP request** | An HTTP message: method, target, headers, and optional body; Nginx allocates a request context | Client sends an HTTP request | From receipt and processing until completion or cancellation | Neither a TCP socket nor an OS process |
| **HTTP/2 stream** | A logical channel with an ID inside **one HTTP/2 connection**, carrying frames for a single request/response exchange | Either side opens a stream via HTTP/2 frames | Lives inside its parent connection; can be active concurrently with other streams | Neither a TCP connection nor a worker |
| **Process** | An OS process running Nginx code, with its own PID and resources | Nginx starts or replaces processes | Exists independently of individual requests; a worker serves many connections and requests | Not a request or HTTP/2 stream |

Two connection directions must be named explicitly:

- **Downstream / front-end connection**: the **client ↔ Nginx** connection. For example, a browser opens TCP/TLS to Nginx port 443.
- **Upstream / back-end connection**: the **Nginx ↔ backend application** connection. For example, Nginx opens or reuses TCP to `127.0.0.1:8081`. This is a separate socket with its own keep-alive, timeouts, and limits.

Operating at the HTTP layer, a reverse proxy therefore **does not pass a single raw TCP socket straight through from the browser to the application**. Nginx receives the request at the front, performs routing, and initiates a corresponding HTTP exchange at the back. With standard `proxy_pass`, **the client can use HTTP/2 while the Nginx → backend connection uses HTTP/1.1**.

> Terminology note: an **HTTP/2 stream** is a logical channel in the HTTP/2 protocol; a **TCP byte stream** is the byte sequence of a TCP connection; and Nginx's **`stream` module** proxies TCP/UDP at the transport layer. These three uses of "stream" do not refer to the same thing.

## 2. Relationship Diagram: One Connection, Multiple Streams, Multiple Requests, One Worker

Suppose a browser opens an HTTPS connection negotiated as HTTP/2. The client sends two nearly simultaneous requests: one to an API, one for a static asset.

```mermaid
flowchart LR
    C["Browser"] -->|"1 TCP + TLS connection (HTTP/2)"| W["Nginx worker<br/>PID 2401"]
    W -->|"HTTP/2 stream 1"| R1["Request GET /api/users"]
    W -->|"HTTP/2 stream 3"| R2["Request GET /assets/app.js"]
    R1 -->|"HTTP/1.1 upstream connection"| B["Backend API :8081"]
    R2 -->|"Read file / cache"| F["Static asset"]
    M["Nginx master<br/>manages workers"] -.-> W
```

In this example:

- **1 downstream connection** holds one TCP socket (with one TLS session) on the client side.
- **2 HTTP/2 streams** are two logical channels *multiplexed* over that same connection.
- **2 HTTP requests** are processed independently by Nginx at the HTTP layer; each can hit a different `location`.
- **1 worker process** owns the downstream connection and handles its I/O events; the worker does not spawn another process for the second request.
- **1 upstream connection** may be opened for the API request; the static file request does not require an upstream. If multiple API requests await backend replies concurrently, Nginx may need multiple upstream connections, depending on protocol and configuration.

The counts "1" and "2" above illustrate **one scenario**, not a fixed ratio. A single Nginx instance serves thousands of connections across multiple workers, and each HTTP/2 connection can carry many streams and requests.

## 3. Connection: A Real Socket That Can Be Reused

### 3.1. With HTTP/1.1

A client can send request A, receive response A, and then send request B over the **same HTTP/1.1 connection** if both sides maintain keep-alive. Thus:

```text
TCP connection C1
    ├─ GET /a → response A complete
    ├─ GET /b → response B complete
    └─ GET /c → response C complete
```

At the protocol level, HTTP/1.1 defines pipelining, but many real-world clients and proxies avoid it, and responses must still preserve order. Do not assume an HTTP/1.1 connection handles multiple concurrent responses via multiplexing like HTTP/2.

To issue multiple concurrent requests, HTTP/1.1 clients typically open additional TCP connections. Each new connection consumes socket resources and may require another TLS handshake.

### 3.2. With HTTP/2

HTTP/2 multiplexes multiple HTTP exchanges into **uniquely identified streams** on a single TCP connection. `HEADERS` and `DATA` frames from different streams can interleave:

```text
TCP/TLS connection C2 (HTTP/2)
    ├─ Stream 1: HEADERS  GET /api/users
    ├─ Stream 3: HEADERS  GET /assets/app.js
    ├─ Stream 3: DATA     response app.js (part 1)
    ├─ Stream 1: DATA     response users (part 1)
    ├─ Stream 3: DATA     response app.js (end)
    └─ Stream 1: DATA     response users (end)
```

Because stream 3 and stream 1 can be active together, the response to the later request **can finish before** the earlier request. Stream IDs only have meaning within their **containing HTTP/2 connection**; two distinct connections can both have a "stream 1."

Each ordinary HTTP request over HTTP/2 maps to one stream for that request/response exchange. With **gRPC**, one HTTP/2 stream usually carries one RPC, though the RPC payload can contain **multiple application messages** over time (client streaming, server streaming, or bidirectional). Hence **one stream does not necessarily equal one gRPC message**.

### 3.3. Multiplexing Does Not Eliminate All Blocking

HTTP/2 frees responses from HTTP/1.1 ordering constraints, yet all streams on the same connection share **one TCP byte stream**. When a TCP packet is lost, recovery and in-order byte delivery can stall frames of **multiple streams**: this is TCP-layer *head-of-line blocking*.

HTTP/2 also has **flow control** at both the stream and connection levels. A sender must respect receive windows. Having multiple concurrent streams therefore **does not guarantee** fast processing or equal bandwidth sharing for every request.

## 4. Request: The Unit of Routing and HTTP Processing

A request can pass through multiple steps:

1. Nginx decodes the protocol and receives the method, URI, headers, and optional body.
2. Selects the matching `server` and `location`; applies rewrites, access control, authentication, rate limiting, or caching per configuration.
3. Serves a static file, returns an immediate response, retrieves cached content, or forwards via `proxy_pass` / `grpc_pass` to a backend.
4. Receives the response, applies appropriate processing, sends headers/body to the client, and writes the access log upon completion.

The request is the unit observed by variables such as `$request_method`, `$request_uri`, `$status`, `$request_time`, and `$request_id`. **Multiple requests on the same connection still maintain separate processing states and outcomes**: request A can return 200 while request B returns 404, with different latencies and upstreams.

Internally, Nginx also uses **subrequests** (e.g., certain authentication or auxiliary modules) and **internal redirects**. Thus you should not claim that one client request always corresponds strictly to one internal processing action or one backend call. In this lesson, "request" defaults to **an HTTP request from a client** unless an internal request is explicitly specified.

## 5. Process: Master, Workers, and Event-Driven Handling

Nginx typically uses the **master/worker** model:

- **Master process** reads configuration, creates/manages workers, and coordinates reloads and shutdowns. The master does not directly process routine individual HTTP requests.
- **Worker process** accepts connections and handles networking, HTTP, proxying, caching, etc., via an event loop and non-blocking I/O. Each worker manages **many active sockets and requests**; it does not spawn a new process or thread per request.
- Certain tasks, such as file I/O when suitably configured, can be delegated to a **thread pool** or helper mechanism. "Event-driven" describes the primary connection-handling architecture, not an absolute claim that Nginx never uses threads anywhere.

Nginx can run multiple workers, for instance:

```text
Master PID 2400
  ├─ Worker PID 2401 ── connection C1 ── multiple requests/HTTP/2 streams
  ├─ Worker PID 2402 ── connection C2 ── multiple requests/HTTP/2 streams
  └─ Worker PID 2403 ── connection C3 ── multiple requests/HTTP/2 streams
```

Normally, **an existing downstream TCP connection is managed by one worker**; requests and HTTP/2 streams arriving over that connection are processed in that worker's context. Distributing **new connections** across workers does not imply individual requests on an existing connection hop to other workers.

This has an operational consequence: even with many workers, a single high-load HTTP/2 connection keeps its Nginx-side protocol work concentrated on the worker owning that connection. Actual workload and scalability still depend on CPU, backends, other sockets, and I/O tasks.

### During a Configuration Reload

During a normal reload, the master starts new workers while allowing old workers to stop accepting new connections, finish in-flight work, and exit. During this transition, **both old and new worker PIDs** can appear in logs. Do not mistake changing PIDs for a single request "jumping processes" mid-flight.

## 6. Mapping Between Units: No Fixed Ratios

| Scenario | Downstream Connections | Client Requests | HTTP/2 Streams | Nginx Workers |
| --- | ---: | ---: | ---: | --- |
| One GET over HTTP/1.1 then close | 1 | 1 | 0 (not HTTP/2) | Usually 1 worker managing the connection |
| Three sequential GETs over HTTP/1.1 keep-alive | 1 | 3 | 0 | Same worker owning that connection |
| Three concurrent GETs over one HTTP/2 connection | 1 | 3 | 3 | Same worker owning that connection |
| Two browsers, each opening one HTTP/2 connection with two requests | 2 | 4 | 4 | Could be 1 or 2 workers, depending on connection distribution |
| Three concurrent HTTP/2 requests, all proxied to HTTP/1.1 backends | 1 | 3 | 3 | 1 worker handling downstream; upstream socket count depends on config and timing |

The worker column describes **the worker owning the downstream connection**, not backend application processes. Configuring multiple Nginx workers does not ensure every worker always receives equal load.

Also distinguish **concurrency** from **throughput**: 100 concurrently active requests is an instantaneous state; 100 requests/second is a rate over time. Connections, streams, in-flight requests, and requests/second are **four distinct metrics**.

## 7. HTTP/2 Traffic Flowing Through a Reverse Proxy

Suppose a client has one HTTP/2 connection to Nginx and sends two requests: `GET /api/users` and `GET /api/orders`. Behind Nginx are two HTTP/1.1 backends in an upstream pool.

```mermaid
sequenceDiagram
    participant C as Client (HTTP/2)
    participant N as Nginx worker
    participant A as Backend A (HTTP/1.1)
    participant B as Backend B (HTTP/1.1)
    Note over C,N: Single TCP/TLS connection; ALPN negotiates h2
    C->>N: HEADERS stream 1: GET /api/users
    C->>N: HEADERS stream 3: GET /api/orders
    par Handle request /api/users
        N->>A: GET /api/users via upstream connection U1
        A-->>N: HTTP/1.1 200 + body
    and Handle request /api/orders
        N->>B: GET /api/orders via upstream connection U2
        B-->>N: HTTP/1.1 200 + body
    end
    N-->>C: HEADERS/DATA for stream 3
    N-->>C: HEADERS/DATA for stream 1
    Note over C,N: Streams close; connection may stay open
```

The two upstream sockets `U1` and `U2` in the diagram represent **one possible execution** for two concurrent requests; load-balancing algorithms, keep-alive, upstream errors, and timing can route them to the same or different backend servers. Key takeaway: **client-side multiplexing does not automatically become HTTP/2 multiplexing on the backend side**.

With standard HTTP `proxy_pass`, Nginx typically uses HTTP/1.0 or HTTP/1.1 toward the upstream depending on version/configuration; explicitly setting `proxy_http_version 1.1` enables HTTP/1.1 keep-alive in the example. For **gRPC** services, `grpc_pass` uses the appropriate protocol for gRPC/HTTP/2. For **classic WebSocket**, protocol upgrade typically relies on HTTP/1.1 `Upgrade` and requires forwarding the corresponding headers. Each protocol path must be evaluated separately rather than inferred solely from the client using HTTP/2.

## 8. Illustrative Configuration and Meaning of Limits

The example below targets Nginx builds supporting `http2 on;` (modern versions starting from 1.25.1). Replace domain names, certificates, and backend addresses to match your lab environment before use. Certificate paths are illustrative.

```nginx
worker_processes auto;

events {
    worker_connections 2048;
}

http {
    log_format conn_trace
        'pid=$pid conn=$connection nreq=$connection_requests '
        'proto=$server_protocol rid=$request_id '
        'method=$request_method uri="$request_uri" status=$status '
        'rt=$request_time upstream="$upstream_addr" '
        'upstream_rt="$upstream_response_time"';

    access_log logs/conn_trace.log conn_trace;

    upstream app_pool {
        server 127.0.0.1:8081;
        server 127.0.0.1:8082;
        keepalive 32;
    }

    server {
        listen 443 ssl;
        http2 on;
        http2_max_concurrent_streams 64;
        server_name nginx-lab.example;

        ssl_certificate     /etc/nginx/certs/nginx-lab.crt;
        ssl_certificate_key /etc/nginx/certs/nginx-lab.key;

        location /health {
            default_type text/plain;
            return 200 "ok\n";
        }

        location /api/ {
            proxy_pass http://app_pool;
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Request-ID $request_id;
        }
    }
}
```

Frequently misunderstood lines:

| Directive / Parameter | Actual Limit or Behavior | What Not to Infer |
| --- | --- | --- |
| `worker_processes auto` | Lets Nginx choose worker count based on runtime environment | Each worker handles only one request |
| `worker_connections 2048` | Maximum concurrent connections **each worker** can open, subject to other system limits | Whole Nginx accepts only 2048 requests or 2048 users |
| `http2 on` | Enables HTTP/2 on the properly configured server | Forces all upstreams to switch to HTTP/2 |
| `http2_max_concurrent_streams 64` | Limits **concurrent active HTTP/2 streams on a single connection** | Whole server only allows 64 requests or max 64 requests/sec |
| `keepalive 32` in `upstream` | Caches up to 32 **idle upstream connections per worker** for this upstream group | Only allows 32 concurrent upstream requests host-wide |
| `proxy_http_version 1.1` | Selects HTTP/1.1 on the Nginx → HTTP upstream leg via `proxy_pass` | Alters the client → Nginx protocol |
| `proxy_set_header Connection ""` | Avoids forwarding arbitrary `Connection` headers unsuitable for HTTP/1.1 upstream reuse | Automatically opens more HTTP/2 streams on the backend |

Available ceiling is further bounded by **file descriptor limits** (e.g., `worker_rlimit_nofile` and `ulimit -n`), upstream sockets, memory, timeouts, and backend load. In a reverse proxy, one transaction can hold both downstream and upstream sockets; therefore taking `worker_processes × worker_connections` as maximum concurrent requests is **inaccurate**.

In older Nginx versions without `http2 on;`, the HTTP/2 directive syntax was typically `listen 443 ssl http2;`; verify your installed version and built modules before applying. After editing, validate syntax and reload with:

```bash
nginx -t
nginx -s reload
```

Only reload when `nginx -t` succeeds and you hold appropriate administrative privileges.

## 9. Reading Logs to Separate Units

In the example's `log_format`, the fields mean:

- `$pid`: PID of the worker writing the log line.
- `$connection`: Nginx connection sequence number; pair it with `$pid` when analyzing logs, especially around reloads.
- `$connection_requests`: number of requests created/processed on the connection according to Nginx's variable; useful for observing connection reuse.
- `$server_protocol`: HTTP version on the client → Nginx leg, e.g., `HTTP/1.1` or `HTTP/2.0`.
- `$request_id`: request identifier, useful for correlating logs across tiers when forwarded, e.g., via `X-Request-ID`.
- `$request_time`, `$upstream_addr`, `$upstream_response_time`: request duration, contacted backend, and upstream time; for internally served responses, upstream fields may appear as `-`.

Suppose an illustrative log contains three lines:

```text
pid=2401 conn=27 nreq=1 proto=HTTP/2.0 rid=a1 method=GET uri="/api/users" status=200 rt=0.120 upstream="127.0.0.1:8081" upstream_rt="0.119"
pid=2401 conn=27 nreq=2 proto=HTTP/2.0 rid=b2 method=GET uri="/health" status=200 rt=0.003 upstream="-" upstream_rt="-"
pid=2402 conn=28 nreq=1 proto=HTTP/1.1 rid=c3 method=GET uri="/api/orders" status=200 rt=0.085 upstream="127.0.0.1:8082" upstream_rt="0.084"
```

From these lines you can deduce:

1. Requests `a1` and `b2` share **connection 27** logged by **worker 2401**, using **HTTP/2**.
2. Request `b2` was served by Nginx at `/health` without contacting an upstream; request `a1` called backend `8081`.
3. Request `c3` belongs to **connection 28**, logged by **worker 2402**, and used **HTTP/1.1** on the client leg.

You **cannot** deduce the HTTP/2 stream IDs from these lines or prove that the two requests on connection 27 executed simultaneously. Standard access logs do not by default provide an **HTTP/2 stream ID** field analogous to `$connection`. To inspect frames and stream IDs, use appropriate protocol tooling (such as verbose HTTP/2 clients, debug logs when appropriate, or packet captures with TLS decryption). Nor should you assume **log line order at request completion** matches stream creation order.

### Quick Lab Verification

First ensure the lab server has certificates and upstreams running, then execute:

```bash
curl -V
curl --http2 -v --resolve nginx-lab.example:443:127.0.0.1 \
  https://nginx-lab.example/health
```

In `curl -V`, confirm your curl build supports HTTP/2; in the verbose output of the request, inspect TLS/ALPN and the negotiated protocol. If the lab uses a self-signed untrusted certificate, you may temporarily pass `-k` **strictly for testing**.

Then send multiple requests through **a single client session that supports connection reuse or multiplexing** (such as a browser with Developer Tools), and compare `$connection`, `$connection_requests`, and `$request_id` in the log. **Running separate independent `curl` commands does not prove requests share a connection**; each `curl` process can open its own connection.

## 10. Common Reasoning Errors and Troubleshooting Directions

| Observation | Correct Understanding | What to Check |
| --- | --- | --- |
| More requests than downstream connections | HTTP/1.1 keep-alive or HTTP/2 multiplexing reuses connections | Check `$server_protocol`, `$connection`, `$connection_requests`, and concurrency |
| Client uses HTTP/2 while backend logs HTTP/1.1 | Nginx terminates HTTP/2 at the client side and opens an independent HTTP upstream leg | Check `proxy_pass`, `proxy_http_version`, and backend protocol |
| `worker_connections are not enough` | Worker cannot open more connections; upstream sockets also count toward the limit | Check error log, file descriptor limits, open connections, and upstream config |
| Low requests/sec despite high `http2_max_concurrent_streams` | Concurrent stream limit does not guarantee throughput | Measure `$request_time`, `$upstream_response_time`, CPU, backend, and flow control |
| Multiple requests share `$connection` yet finish at different times | HTTP/2 requests process/complete independently; logs are written on completion | Compare request IDs, timestamps, and backend state; do not substitute log order for stream ID |
| One worker has high CPU while others sit idle | Connection load or blocking tasks on that worker may be uneven | Inspect connection distribution, per-PID CPU, blocking tasks, and worker config |
| 502 or 504 on some requests | Failure/timeout can occur on the upstream leg alone without breaking the downstream connection | Check request ID, `$upstream_addr`, `$upstream_response_time`, and error log |
| HTTP/2 enabled yet clients use HTTP/1.1 | Client support, TLS/ALPN, upstream proxy in front of Nginx, or server config differs from expectation | Check `curl -V`, ALPN result, `nginx -t`, and `$server_protocol` |

For Nginx optimization tasks, measure **open sockets**, **active requests**, **requests/sec**, **latency**, **worker count**, **CPU**, and **upstream connections** independently. Changing a connection-layer setting will not fix a bottleneck inside the backend or database.

## 11. Check Your Understanding

**Question 1.** A browser sends 20 requests over one HTTP/2 connection. Must there be 20 TCP connections or 20 worker processes?

**Answer:** No. That can be **1 downstream TCP connection**, **20 HTTP/2 streams** corresponding to 20 requests, and **1 Nginx worker** managing that connection. Upstream connections are a separate matter.

**Question 2.** Two requests share `$pid` but have different `$connection` values. Do they belong to the same HTTP/2 connection?

**Answer:** No. One worker handles many separate TCP connections. Check `$connection` and protocol fields.

**Question 3.** Two requests share `$connection` and `HTTP/1.1`. Can we conclude they ran concurrently like two HTTP/2 streams?

**Answer:** No. They could be two **sequential** requests over HTTP/1.1 keep-alive.

**Question 4.** Does raising `worker_connections` from 1024 to 2048 double Nginx's requests/sec?

**Answer:** Not necessarily. It only raises one per-worker connection limit; CPU, file descriptors, backend, network, and latency can still be the bottleneck.

**Question 5.** An HTTP/2 connection has 10 streams, each proxying a request to an HTTP/1.1 upstream. Will the backend necessarily see only 1 TCP connection?

**Answer:** No. Nginx can use multiple upstream TCP connections for concurrent exchanges; upstream keep-alive only allows reusing connections when eligible.

**Question 6.** When request A on HTTP/2 stream 1 finishes, must the TCP connection close too?

**Answer:** No. A stream can close while the connection remains open for other streams or new requests, subject to timeouts, errors, and either endpoint's decision.

## 12. Design and Operations Takeaways

When reading an Nginx architecture, ask questions at the right layer:

- **Connection:** which socket connects **which two endpoints**, downstream or upstream, and is it being reused?
- **Request:** what resource is the client requesting, and how is it routed, logged, and served?
- **HTTP/2 stream:** inside **which HTTP/2 connection** is it running, and which exchanges can execute concurrently with it?
- **Process:** **which worker PID** owns the connection and handles events, while how does the master manage process lifecycles?

Separating these four layers accurately explains HTTP/2 multiplexing benefits, Nginx's event-driven model, `worker_connections` limits, and why a reverse proxy still manages **independent upstream connections** even when clients speak HTTP/2.
