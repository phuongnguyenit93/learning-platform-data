# Slow clients, slow upstreams, and how connections stay open for a long time

## 1. Why can a request keep a connection open for a very long time?

When Nginx acts as a reverse proxy, a request typically traverses at least two independent network connections:

```text
Client
  │
  │ Connection A: client ──> Nginx
  ▼
Nginx reverse proxy
  │
  │ Connection B: Nginx ──> upstream/backend
  ▼
Application
```

A request can stall at several different stages:

- Client sends the request line or headers too slowly.
- Client uploads the body slowly, intermittently, or incompletely.
- Nginx waits on the TCP/TLS connection to the backend.
- Backend accepts the request yet takes a long time before returning a response.
- Backend sends the response in pieces with long silent pauses.
- Client downloads the response slowly, making it hard for Nginx to write bytes to the socket.
- Keep-alive or WebSocket connections remain open for extended periods.

If you apply a single generic timeout to every situation, the system can prematurely cut off legitimate connections or hold resources too long against unresponsive clients or backends.

This lesson belongs to the **Connections and timeouts** chapter of the `NETWORK_PROXY_NGINX` module. The module covers using Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS; while expanding into caching, WebSocket, gRPC, access control, traffic limiting, logging, and diagnosing issues in front of backends.

The focus of this lesson is distinguishing **slow clients**, **slow upstreams**, and **long-lived connections**, and then picking the right directive for each leg. Timeouts are part of resource, latency, and user-experience design—not simply adding seconds until errors vanish.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish timeouts for reading requests from clients, sending responses to clients, and communicating with upstreams.
2. Explain accurately what `client_header_timeout`, `client_body_timeout`, `send_timeout`, and `keepalive_timeout` mean.
3. Distinguish `proxy_connect_timeout`, `proxy_send_timeout`, and `proxy_read_timeout`.
4. Understand why many timeouts measure intervals **between I/O operations**, not total request deadlines.
5. Distinguish request buffering, response buffering, keep-alive, and streaming connections.
6. Design timeouts for regular APIs, uploads, SSE, WebSocket, and gRPC.
7. Estimate the impact of long-lived connections on worker connections, file descriptors, and backends.
8. Test slow-responding backends using Nginx, `curl`, and logs.

## 2. A request has multiple stages and multiple clocks

An HTTP request through a reverse proxy is not a single operation. Nginx accepts the client connection, reads the request line/headers, reads the body if present, selects a location, establishes an upstream connection, sends the request, reads the response, and writes the response back to the client.

```text
Client                    Nginx                         Upstream
  │                         │                               │
  ├── TCP/TLS connect ─────>│                               │
  ├── Request line/header ─>│                               │
  ├── Request body ────────>│                               │
  │                         ├── TCP/TLS connect ───────────>│
  │                         ├── Send request/body ─────────>│
  │                         │                               ├─ processing
  │                         │<── Response headers/body ─────┤
  │<── Response headers/body┤                               │
  │                         │                               │
```

Each stage has its own timeout responsibility:

| Stage | Representative timeout | What the clock tracks |
|---|---|---|
| Reading request headers from client | `client_header_timeout` | Time waiting for client to send complete headers |
| Reading body from client | `client_body_timeout` | Silent interval between body reads |
| Connecting to upstream | `proxy_connect_timeout` | Time to establish connection to backend |
| Sending request to upstream | `proxy_send_timeout` | Silent interval between writes to upstream |
| Reading response from upstream | `proxy_read_timeout` | Silent interval between reads from upstream |
| Sending response to client | `send_timeout` | Silent interval between writes to client |
| Keeping idle client connection | `keepalive_timeout` | Time waiting for next request on an idle connection |

**No single timeout represents the entire request.** A request can exceed 60 seconds total and remain valid if I/O operations continue progressing within each directive's limit. Conversely, a connection can close within seconds if a specific phase stalls without progress.

## 3. Client-side timeouts: reading headers, body, and sending responses

### 3.1. client_header_timeout: client sends headers too slowly

`client_header_timeout` limits how long Nginx waits for the client to transmit the **entire request header**. If the client fails to finish sending headers within the allowed time, Nginx returns `408 Request Time-out`.

```nginx
http {
    client_header_timeout 15s;
}
```

The default listed in Nginx documentation is `60s`. It can be placed in `http`, `server`, or `location`.

This directive helps curb connections held open while clients fail to complete headers, a behavior associated with **Slowloris**. However, setting it too low can impact users on weak mobile networks, distant proxies, or slow TLS handshakes/connection setups.

### 3.2. client_body_timeout: client uploads intermittently

`client_body_timeout` controls the wait interval between **two successive reads of the request body**. If the client transmits no additional data within the timeout interval, Nginx closes the request with a timeout error.

```nginx
server {
    client_body_timeout 20s;
}
```

The default is `60s`. Understand this accurately: it is not a limit on total upload duration. An upload lasting many minutes remains valid as long as the client keeps sending data without a pause between two reads exceeding 20 seconds.

For instance, a client sends a 100 MiB file at a slow yet steady pace; total time can exceed the timeout. Only if the client pauses sending mid-transfer longer than allowed does Nginx time out.

**Distinguish from `client_max_body_size`:**

- `client_body_timeout` limits the wait interval for incoming data.
- `client_max_body_size` limits total request body size.
- `client_body_buffer_size` controls buffering when reading the body.

Raising the timeout does not permit bodies larger than the size limit; raising the body size limit does not resolve a client that stops sending data for too long.

### 3.3. send_timeout: client downloads responses too slowly

`send_timeout` governs the time interval between two successive writes to the client. If Nginx cannot write more data within this period, the connection is closed.

```nginx
http {
    send_timeout 30s;
}
```

The default is `60s`. This is not a deadline to finish sending the entire response. A client can download a large file over several minutes as long as data writes continue progressing; if the socket accepts no new data within the timeout interval, Nginx closes the connection.

This directive must be tuned considering slow clients, large responses, and unstable networks. Setting it too high can hold many stalled connections; setting it too low can disconnect legitimate users.

### 3.4. keepalive_timeout: waiting for the client's next request

`keepalive_timeout` controls how long Nginx holds an idle client connection after completing a request, waiting for the next HTTP request on the same connection.

```nginx
server {
    keepalive_timeout 30s;
}
```

Its common default is `75s`. It is not a processing timeout for an active request, not `proxy_read_timeout`, and not the maximum lifetime of a WebSocket.

An idle keep-alive connection closing after timeout is not a business error; the client simply opens a new connection for its next request.

## 4. Upstream-side timeouts: connect, send, and read

When Nginx proxies requests to a backend, three common directives are:

```nginx
location /api/ {
    proxy_pass http://app_pool;

    proxy_connect_timeout 3s;
    proxy_send_timeout 15s;
    proxy_read_timeout 30s;
}
```

| Directive | Monitors | Failure example |
|---|---|---|
| `proxy_connect_timeout` | Establishing connection to upstream | Backend port closed, network issue, or handshake never completes |
| `proxy_send_timeout` | Interval between request writes to upstream | Backend not consuming data fast enough or outbound path stalled |
| `proxy_read_timeout` | Interval between response reads from upstream | Backend silent too long between headers/body or between chunks |

The default values documented by Nginx for all three directives are `60s`. Actual values should reflect SLAs, application behavior, and topology. Nginx documentation also notes `proxy_connect_timeout` usually cannot exceed roughly 75 seconds due to system limits.

### 4.1. proxy_connect_timeout: backend unreachable

Example:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;
    proxy_connect_timeout 2s;
}
```

If the backend is not listening on port 9000, the connection is typically refused immediately; if there is a network problem or SYN packets go unanswered, Nginx may wait until timeout. The client usually sees `502 Bad Gateway` or a corresponding gateway error.

Connection timeout does not measure how long the application processes a request after connecting. Raising `proxy_connect_timeout` will not fix a backend running slow SQL queries.

### 4.2. proxy_send_timeout: Nginx sends request body to backend

This directive matters for requests with large bodies, uploads, or slow-reading backends. It limits the time interval between writes from Nginx to upstream.

```nginx
location /upload/ {
    proxy_pass http://upload_backend;
    proxy_send_timeout 30s;
}
```

If Nginx is streaming a body and the backend stops reading, send buffers/sockets fill up; when writes cannot proceed within the timeout, upstream communication times out.

It does not limit total upload duration from the client. With `proxy_request_buffering on` (default), Nginx generally reads the client body first before sending to upstream; slow client uploads and slow backend body reads occur in separate phases.

### 4.3. proxy_read_timeout: backend goes silent during processing or streaming

`proxy_read_timeout` is the wait time between two successive reads from upstream. If the backend sends no additional data within this interval, Nginx closes the upstream connection and usually returns `504 Gateway Time-out` to the client.

```nginx
location /reports/ {
    proxy_pass http://report_backend;
    proxy_read_timeout 90s;
}
```

This **does not mean** Nginx gives the backend at most 90 seconds to complete the response. The backend can stream data in parts, each arriving before the timeout expires, keeping the connection open much longer.

Conversely, an API expected to respond in 2 seconds that stays silent for 30 seconds will time out if `proxy_read_timeout 10s`.

### 4.4. Timeouts between I/O operations are not total deadlines

Example with `proxy_read_timeout 15s`:

```text
Time:      0s       10s       20s       30s       40s
Backend:   data ─── data ─── data ─── data ─── data
Gap:             10s       10s       10s       10s

Connection continues because each read makes progress before 15s.
```

However:

```text
Time:      0s       10s       20s       30s
Backend:   data ─── [no new data] ─── ...

proxy_read_timeout = 15s
                 └──> silent gap exceeds threshold, connection times out
```

If the business requires a **total deadline** (e.g., a report must finish within 2 minutes of receiving the request), enforce the deadline in the application/API gateway or appropriate orchestration layer. Do not rely on a gap timeout between reads to create a total deadline.

## 5. Table of common directives and default values

The table below summarizes common directives in Nginx HTTP core/proxy modules. Default values should be verified against your deployed Nginx version; included files or specific scopes may override them.

| Directive | Typical Nginx-documented default | Scope of meaning |
|---|---|---|
| `client_header_timeout` | `60s` | Waiting for complete request headers from client |
| `client_body_timeout` | `60s` | Interval between request body reads |
| `send_timeout` | `60s` | Interval between response writes to client |
| `keepalive_timeout` | `75s` | Idle time between requests on client connection |
| `proxy_connect_timeout` | `60s` | Establishing upstream connection |
| `proxy_send_timeout` | `60s` | Interval between request writes to upstream |
| `proxy_read_timeout` | `60s` | Interval between response reads from upstream |
| `proxy_request_buffering` | `on` | Buffer request body before sending upstream |
| `proxy_buffering` | `on` | Buffer upstream response before/while sending to client |
| `proxy_ignore_client_abort` | `off` | Default stops upstream processing when client closes connection |

Do not memorize defaults while ignoring semantics. In practice, run `nginx -T` to inspect loaded config and consult version-specific documentation when confirming values.

## 6. Buffering and backpressure: why do slow clients affect upstreams?

### 6.1. Request buffering

By default, `proxy_request_buffering on` makes Nginx read the entire request body from the client before sending the body to upstream. Bodies may live in memory buffers or temporary files depending on size/config.

```nginx
location /upload/ {
    proxy_request_buffering on;
    proxy_pass http://upload_backend;
}
```

Common advantages:

- The backend does not have to hold the request while a slow client uploads.
- Nginx completes body reading before selecting/sending to upstream per the proxy workflow.
- Can support retries/failover better in some situations since the request is buffered, depending on method and send state.

Trade-offs:

- Increases temp disk I/O and disk usage for large bodies.
- Backend begins receiving the request later, after Nginx finishes reading the body.
- Requires monitoring temp path, filesystem space, and write speed.

When disabled:

```nginx
location /upload/ {
    proxy_request_buffering off;
    proxy_http_version 1.1;
    proxy_pass http://upload_backend;
}
```

Nginx can send the body to upstream as soon as it arrives from the client, reducing buffering and start latency. However, the backend may have to hold resources throughout the client upload; retrying to another peer becomes restricted once body sending begins. For chunked bodies, streaming behavior also depends on configured upstream version/protocol; set the appropriate HTTP version explicitly when needed.

### 6.2. Response buffering

By default, `proxy_buffering on` allows Nginx to read responses from upstream into buffers; overflow beyond buffers can spill to temporary files per config. Nginx can read from the backend faster than the client downloads, releasing upstream connections sooner once responses are sufficiently buffered.

```nginx
location /downloads/ {
    proxy_buffering on;
    proxy_pass http://file_backend;
}
```

When disabled:

```nginx
location /events/ {
    proxy_buffering off;
    proxy_pass http://event_backend;
}
```

Nginx forwards data to the client as received from upstream rather than buffering per default rules. This suits certain streaming/SSE flows, yet **slow-downloading clients can push backpressure to upstream**. The backend may have to hold connections and resources longer.

### 6.3. What is backpressure?

Backpressure occurs when a consumer cannot absorb data as fast as the producer sends it. Example:

```text
Backend produces response quickly
       │
       ▼
Nginx buffer is bounded
       │
       ▼
Client downloads very slowly

Buffer fills -> Nginx slows down reading upstream
             -> Backend may hold connections longer
```

Buffering decouples producer and consumer speeds within buffer limits. It cannot provide infinite capacity. If responses are large, clients are slow, and temp files fill up, the system can still hit resource bottlenecks.

**Do not use `proxy_buffering off` as a generic trick to "reduce latency."** For small API responses, default buffering is usually appropriate. Disable it only when streaming requires it and you understand the backend/client trade-offs.

## 7. Keep-alive, idle connections, and long-lived connections are three distinct concepts

### 7.1. Client keep-alive

`keepalive_timeout` applies to a client connection that finished one request and is waiting for the next. This is an **idle** connection.

```nginx
server {
    keepalive_timeout 30s;
}
```

It does not cap an active request at 30 seconds. If the client sends the next request before the connection closes, Nginx continues using that connection.

### 7.2. Upstream keepalive

In HTTP upstreams, the `keepalive` directive retains a cache of **idle** upstream connections that workers can reuse:

```nginx
upstream app_pool {
    server 10.0.0.11:9000;
    server 10.0.0.12:9000;
    keepalive 32;
}

location /api/ {
    proxy_pass http://app_pool;
    proxy_http_version 1.1;
    proxy_set_header Connection "";
}
```

`keepalive 32;` is the number of cached idle upstream connections per worker per module mechanism—not a total limit on active Nginx sockets, not 32 concurrent requests, and not a response processing timeout.

Modern Nginx versions may have different `proxy_http_version` defaults than older ones. Explicitly setting `1.1` and clearing the hop-by-hop `Connection` header keeps upstream keepalive examples clear and broadly compatible.

### 7.3. Long-lived active connections

WebSocket, SSE, long polling, large downloads, and gRPC streaming can keep connections/streams open for a long time. They are not idle connections waiting for a future request.

```text
Keep-alive idle:
Request 1 -> Response 1 -> [waiting for request 2] -> closes after idle timeout

Long-lived stream:
Request opens stream -> data -> data -> heartbeat -> data -> ends
                     <------ same single request/stream ------->
```

For streams, read/write timeouts and heartbeats determine whether the connection stays alive. `keepalive_timeout` does not replace `proxy_read_timeout`.

## 8. SSE, WebSocket, and gRPC: configuring timeouts by protocol

### 8.1. Server-Sent Events (SSE)

SSE is a one-way HTTP response stream from server to browser. A connection can live long and receive periodic events/heartbeats.

```nginx
location /events/ {
    proxy_pass http://event_backend;

    proxy_buffering off;
    proxy_read_timeout 5m;
    proxy_send_timeout 30s;
}
```

The backend needs to emit data/heartbeats more often than `proxy_read_timeout` so the connection is not treated as silent. Nginx can also honor `X-Accel-Buffering: no` from upstream if header handling permits; however, explicitly setting `proxy_buffering off` in the location makes intent clearer.

SSE does not require sending fake business events just to keep the connection open; comment heartbeats following SSE format suffice. If other proxies/CDNs/load balancers have shorter idle timeouts, account for those layers too.

### 8.2. WebSocket

WebSocket typically begins with an HTTP/1.1 Upgrade and transitions into a bidirectional protocol over the upgraded connection.

```nginx
# Inside http:
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

# Inside server:
location /ws/ {
    proxy_pass http://ws_backend;

    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;

    proxy_read_timeout 1h;
    proxy_send_timeout 1h;
}
```

`proxy_read_timeout` can close the connection if upstream sends no data within the timeout window. For quiet WebSockets, backend/client may need periodic ping/pong or heartbeats. `proxy_send_timeout` relates to Nginx writing data to upstream, not the WebSocket's total lifetime.

A 1-hour timeout is an example, not a default or universal recommendation. Check browser, CDN, load balancer, firewall, NAT, and backend timeouts.

### 8.3. gRPC

gRPC typically uses HTTP/2; Nginx uses `grpc_pass` and dedicated directives:

```nginx
location / {
    grpc_pass grpcs://grpc_backend;

    grpc_connect_timeout 5s;
    grpc_send_timeout 30s;
    grpc_read_timeout 5m;
}
```

The gRPC timeouts carry corresponding meanings for connecting, sending requests, and reading responses from upstream. `grpc_read_timeout` is the interval between reads, not the total RPC deadline. Total deadlines are typically propagated and enforced by clients/gRPC applications per gRPC semantics; proxy timeouts do not replace business deadlines.

Do not use `proxy_read_timeout` in place of `grpc_read_timeout` in a `grpc_pass` configuration.

### 8.4. Stream module for TCP/UDP

When Nginx uses `stream` to proxy TCP, timeout directives belong to the stream module—for example `proxy_timeout`, with its own semantics for read/write activity between I/O operations. Do not mechanically copy HTTP `proxy_read_timeout`/`proxy_send_timeout` into `stream`.

## 9. Designing timeouts by workload type

Do not use the exact same values for every endpoint. The table below is **a starting point for discussion**, not a universal standard:

| Request type | Characteristics | Policy to consider |
|---|---|---|
| Standard read/write API | Short response, fast expected backend | Short connect, SLA-aligned read timeout, app request deadline |
| Heavy report | Long backend processing, response may start late | Per-location timeout and explicit business deadline |
| Large upload | Client may transmit long, body may buffer | Body timeout per acceptable speed, temp space, and request buffering |
| Large download | Client may receive slowly | Sensible send timeout, buffering/temp storage, bandwidth monitoring |
| SSE | Long response stream, heartbeats | Disable response buffering, read timeout longer than heartbeat period |
| WebSocket | Long bidirectional connection | Upgrade headers, heartbeat/ping-pong, idle timeouts across all layers |
| gRPC streaming | Long HTTP/2 stream, repeated messages | `grpc` read/send timeouts, gRPC deadlines, and keepalive policy |
| TCP stream | Non-HTTP connection | Stream module and dedicated timeouts |

### Both short and long timeouts have costs

- Timeout **too short**: disconnects users on weak links, backends under brief load spikes, or valid tasks.
- Timeout **too long**: holds connections, file descriptors, memory buffers, and backend workers longer; delays incident detection.
- Timeout **inconsistent across layers**: CDN closes before Nginx; browser times out before backend; Nginx waits after client already abandoned.

Determine deadlines at the application layer, then allocate a time budget across steps: connect, queue, process, read/write, and return response. Avoid setting every layer to 5 minutes without understanding total user wait time.

## 10. How do long-lived connections affect Nginx resources?

Nginx uses an event-driven architecture; a connection waiting on I/O does not occupy a dedicated thread as in thread-per-request models, yet it still consumes resources.

Resources to watch:

- **Worker connection slots:** `worker_connections` limits simultaneous connections a worker can open; this includes both client and upstream connections.
- **File descriptors:** each socket/file consumes a descriptor; OS limits and `worker_rlimit_nofile` can become bottlenecks.
- **Memory:** each connection/request uses data structures and buffers; HTTP/2 streams also consume resources despite sharing a TCP connection.
- **Upstream capacity:** backends may hold workers, threads, coroutines, DB connections, or sessions for long requests/streams.
- **Temporary storage:** request/response buffering can write to disk.
- **Network state:** sockets, TLS state, NAT/firewall state, and connection tracking.

In a reverse proxy, an active request typically holds at least **one client socket and one upstream socket**. Therefore, you cannot simply treat `worker_connections 4096` as 4096 concurrent proxied requests. Actual capacity depends on worker count, connection ratios, HTTP/2 multiplexing, file descriptors, memory, and backend limits.

### Configuration example and estimation

```nginx
worker_processes auto;
worker_rlimit_nofile 65535;

events {
    worker_connections 4096;
}
```

Values are illustrative. Verify actual file descriptor limits of the service/container and OS. Raising `worker_connections` without checking descriptor limits or backend capacity creates no extra serving ability.

A rough estimate: if most concurrent proxied requests require two separate sockets (client and upstream), maximum concurrent requests by connection slots can be substantially lower than `worker_processes × worker_connections`. This is only a planning estimate, not a replacement for benchmarks and real metrics.

### max_conns and upstream keepalive

Nginx upstream supports `max_conns=N` to limit **active connections** to a peer under supported conditions. Note this limit depends on shared-memory zones and workers; without shared state, total connections across multiple workers can exceed the per-worker number. Idle connections in the keepalive cache are another resource category.

Do not use `keepalive N` to cap total connections. Distinguish `keepalive` (idle connection cache) from `max_conns` (active connection cap per upstream mechanism).

## 11. Client cancellation and proxy_ignore_client_abort

Users may close tabs, cancel downloads, or drop offline while the backend is still processing.

By default, `proxy_ignore_client_abort off`: when the client closes the connection before receiving the response, Nginx usually closes the corresponding upstream connection per proxy behavior. If enabled:

```nginx
location /long-job/ {
    proxy_pass http://job_backend;
    proxy_ignore_client_abort on;
}
```

Nginx can continue processing the upstream request even after the client disconnects. This fits tasks that must finish even if the user leaves the page, yet can also leave the backend spending resources on work with no recipient left.

**Do not enable globally without careful thought.** If a long task must continue after the client leaves, design it as an asynchronous job: the API creates the job and returns an ID fast, workers process independently, and the client polls or subscribes for results. That pattern is usually cleaner than keeping an HTTP request open indefinitely.

## 12. Lab: slow-responding backend and stream with heartbeats

This lab uses a Node.js backend on `127.0.0.1:19000` and an Nginx reverse proxy on `127.0.0.1:18080`. The backend exposes two endpoints:

- `/delay`: waits 8 seconds before returning a response.
- `/stream`: emits periodic heartbeats, simulating SSE.

The goal is observing `proxy_read_timeout` when the backend stays silent vs. when it keeps sending data. These are practical instructions; commands were not executed on a live environment while authoring.

### 12.1. Running the Node.js backend

Open a terminal with Node.js:

```bash
node -e '
const http = require("http");

http.createServer((req, res) => {
  if (req.url.startsWith("/delay")) {
    setTimeout(() => {
      if (!res.destroyed) {
        res.writeHead(200, { "Content-Type": "text/plain" });
        res.end("backend completed after 8 seconds\n");
      }
    }, 8000);
    return;
  }

  if (req.url.startsWith("/stream")) {
    res.writeHead(200, {
      "Content-Type": "text/event-stream",
      "Cache-Control": "no-cache"
    });

    let count = 0;
    const timer = setInterval(() => {
      count += 1;
      if (res.destroyed) {
        clearInterval(timer);
        return;
      }
      res.write(": heartbeat " + count + "\n\n");
      if (count >= 5) {
        clearInterval(timer);
        res.write("data: finished\n\n");
        res.end();
      }
    }, 5000);

    res.on("close", () => clearInterval(timer));
    return;
  }

  res.writeHead(200, { "Content-Type": "text/plain" });
  res.end("backend-ok\n");
}).listen(19000, "127.0.0.1", () => {
  console.log("backend listening on 127.0.0.1:19000");
});
'
```

The backend is for lab use only and binds loopback. Do not use this code as a production application; it has no authentication, load limits, job management, or comprehensive operational error handling.

### 12.2. Nginx configuration

Place the following `server` block inside Nginx's `http` context. If `/etc/nginx/conf.d/*.conf` is already included from `http`, do not wrap another `http { ... }` block inside it.

```nginx
server {
    listen 127.0.0.1:18080;
    server_name timeout.test;

    # Backend endpoint waits 8s, yet proxy waits only 3s
    # between reads from upstream.
    location = /delay {
        proxy_pass http://127.0.0.1:19000;
        proxy_connect_timeout 2s;
        proxy_read_timeout 3s;
    }

    # Stream emits heartbeat every 5s; read timeout exceeds heartbeat.
    location = /stream {
        proxy_pass http://127.0.0.1:19000;
        proxy_buffering off;
        proxy_read_timeout 15s;
        proxy_send_timeout 15s;
    }

    location / {
        proxy_pass http://127.0.0.1:19000;
    }
}
```

Check configuration and ports:

```bash
sudo nginx -t
sudo nginx -s reload
sudo ss -ltnp | grep -E ':18080|:19000'
```

Reload only when `nginx -t` succeeds. If ports are in use, update both Node.js and Nginx consistently. If Nginx runs in a container, loopback inside the container does not automatically point to the host.

### 12.3. Testing a slow backend

```bash
curl -i --max-time 12 \
  -H 'Host: timeout.test' \
  'http://127.0.0.1:18080/delay'
```

The backend waits 8 seconds before sending its first byte while `proxy_read_timeout` is 3 seconds. Expected outcome: Nginx returns **504 Gateway Time-out** before the backend responds. `--max-time 12` on curl only caps the client side so the test concludes; it does not change Nginx's timeout.

Try raising `proxy_read_timeout` in that location to `10s`, test, and reload. Resend the request: the backend can return HTTP 200 after roughly 8 seconds. This demonstrates upstream read timeout is the silent gap between reads, not an immutable total deadline.

### 12.4. Testing a stream with heartbeats

```bash
curl -N -i --max-time 35 \
  -H 'Host: timeout.test' \
  'http://127.0.0.1:18080/stream'
```

`-N` disables curl buffering so incoming chunks appear immediately. The backend emits a heartbeat every 5 seconds while `proxy_read_timeout` is 15 seconds, so the connection survives all five heartbeats and finishes cleanly.

If you lower `proxy_read_timeout` to 3 seconds, the backend stays silent 5 seconds between heartbeats; Nginx times out before the next event arrives. This shows why streams need heartbeats aligned with every intermediary's timeout.

### 12.5. Testing a slow-downloading client

You can use `curl --limit-rate` to throttle response download speed:

```bash
curl -N --limit-rate 1k --max-time 30 \
  -H 'Host: timeout.test' \
  'http://127.0.0.1:18080/stream'
```

This test observes client receive speed and backpressure effects; it **does not guarantee** triggering `send_timeout` because the timeout tracks intervals between Nginx writes and kernel socket buffers may keep accepting bytes while curl reads slowly. Reproducing a send timeout reliably requires a large response, a non-reading client, or controlled network shaping.

Likewise, rate-limiting an upload with `curl --limit-rate` only produces a slow upload; if the client keeps sending steadily within each `client_body_timeout` interval, the request may not time out. To test upload stall timeouts, simulate an actual pause exceeding the threshold.

### 12.6. Cleaning up the lab

Stop Node.js with `Ctrl+C` in the backend terminal. Remove only the lab server block, run `nginx -t`, and reload a valid configuration. Do not delete or overwrite production configs outside the scope of this exercise.

## 13. Logging and reading timeouts

An access log can record total duration and upstream timings:

```nginx
log_format timeout_diag
    '$remote_addr "$request" status=$status '
    'request_time=$request_time '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'connect="$upstream_connect_time" '
    'header="$upstream_header_time" '
    'response="$upstream_response_time"';

access_log /var/log/nginx/timeout_diag.log timeout_diag;
```

Variables:

| Variable | Meaning |
|---|---|
| `$request_time` | Time from when Nginx reads the first byte from the client until completing log write after the response |
| `$upstream_connect_time` | Upstream connection setup time; may include required setup steps |
| `$upstream_header_time` | Time to receive response headers from upstream |
| `$upstream_response_time` | Time to receive response from upstream |
| `$upstream_addr` | Backend contacted; may contain multiple values on retries |
| `$upstream_status` | Statuses from upstream attempts |
| `$status` | Final status Nginx returned to client |

Example:

```text
status=504 request_time=3.002
upstream_addr="127.0.0.1:19000"
upstream_status="504"
connect="0.001" header="-" response="3.001"
```

This illustrative log shows fast connection setup followed by failing to receive response headers within the read timeout. Exact formatting of empty fields, delimiters, and multiple upstream attempts depends on configuration and retry order.

**Do not conclude solely from `request_time`.** A request might wait on a slow client upload before proxying upstream, or the response might be buffered and sent slowly to the client. Combine error logs, upstream timings, and endpoint characteristics.

### Error log

In a Linux environment, inspect logs with:

```bash
sudo tail -n 100 /var/log/nginx/error.log
```

Messages like `upstream timed out ... while reading response header from upstream` indicate a timeout while waiting for upstream headers; `while sending request to upstream` indicates the request send phase; `while reading upstream` can relate to the response body. Exact phrasing depends on version and failure point.

Do not leave global debug logging enabled long-term on production just to inspect one request; debug logs generate large volumes and may contain sensitive data.

## 14. Common timeout design mistakes

| Config/symptom | Problem | How to adjust thinking |
|---|---|---|
| Raising `proxy_read_timeout` to 10 minutes for all APIs | Holds failed/hung requests long, delays incident detection | Separate locations by workload and enforce app deadlines |
| Using `keepalive_timeout` to fix 504s | Adjusting idle client connections, not upstream reads | Identify which stage is timing out |
| Raising `proxy_connect_timeout` to fix slow backend queries | Connect already finished; query/response is the issue | Check `proxy_read_timeout` and backend timing |
| Disabling `proxy_buffering` on every endpoint | Slow clients can push backpressure to upstream | Disable only for streaming that needs it |
| Using `proxy_request_buffering off` on large uploads without measuring | Backend held throughout upload, harder retries | Evaluate body size, client speed, and backend capacity |
| Setting 1s timeout for Internet users | Users on slow networks get dropped | Use SLAs and real latency distributions |
| Using 1h timeout so "errors go away" | Holds resources long and hides hung backends | Deadlines, heartbeats, cancellation, and concurrency limits |
| Treating `proxy_read_timeout` as max runtime | It is the gap between reads | Total deadlines must be enforced at the application layer |
| Assuming WebSocket is protected by `keepalive_timeout` | WebSocket is an active connection after Upgrade | Use tunnel timeouts and heartbeats |
| Looking only at status 504 | Does not reveal whether client, Nginx, or upstream waited | Phase logs, upstream timings, and error logs |

## 15. Ordered timeout design checklist

When an endpoint is slow, follow this sequence:

1. **Map the hops:** client → CDN/LB → Nginx → upstream → dependency.
2. **Identify the stage:** client sending headers/body, connecting upstream, sending request, waiting for response, streaming, or sending to client.
3. **Identify the active clock:** pick the directive matching the stage; do not raise every timeout at once.
4. **Set business deadlines:** how fast must the API finish? Should long tasks move to async jobs?
5. **Choose buffering:** should the request body be buffered to decouple slow uploads from the backend? Should the response stream?
6. **Check long-lived connections:** heartbeats, CDN/firewall/LB idle timeouts, connection counts, and backend resources.
7. **Measure load and backpressure:** worker connections, file descriptors, memory, temp disk, CPU, upstream connections.
8. **Check retry/cancel:** was the request body already sent, do POSTs have side effects, should the backend continue if the client aborts?
9. **Observe logs/metrics:** upstream timings, statuses, timeout phases, and open connection counts.
10. **Test realistic load:** slow networks, slow backends, silent streams, client aborts, and backend restarts in a test environment.

A sound timeout is the result of a **time and resource budget**, not "bigger is always better."

## 16. Self-check exercises

### Exercise 1 — Slow client upload

A client sends a body continuously for 2 minutes, yet between Nginx body reads no pause ever exceeds `client_body_timeout 30s`. Must the request time out after 30 seconds?

**Answer:** No. `client_body_timeout` measures the interval between body reads, not total upload time.

### Exercise 2 — Backend processes for 40 seconds

The backend stays silent for 40 seconds before sending response headers. Nginx sets `proxy_read_timeout 30s`. What is the likely outcome?

**Answer:** Nginx times out because the silent interval between reads exceeds 30 seconds, typically returning 504. Raising the timeout only makes sense if 40 seconds is valid per SLA.

### Exercise 3 — Stream once every 10 seconds

An SSE backend sends a heartbeat every 10 seconds. Nginx sets `proxy_read_timeout 8s`. Why can the connection close?

**Answer:** The 10-second silent gap exceeds the 8-second read timeout. Either raise the timeout appropriately or shorten the heartbeat interval, while checking other intermediaries.

### Exercise 4 — Picking the connection timeout

The backend is not listening on port 9000. Which directive relates most closely to upstream connection establishment time?

**Answer:** `proxy_connect_timeout`. If the backend refuses TCP immediately, the error can appear instantly; the timeout mainly helps when connections stall/never complete.

### Exercise 5 — Client downloads response slowly

The backend generates a 100 MiB file quickly, and the client downloads very slowly. Which directive monitors the interval between data writes to the client?

**Answer:** `send_timeout`. `proxy_read_timeout` monitors Nginx reading from upstream, not the client's download speed.

### Exercise 6 — Keeping idle connections open

The client finished receiving the response and keeps the TCP connection open for the next request. Which directive controls this idle duration?

**Answer:** `keepalive_timeout`. It is not a request processing timeout or an upstream read timeout.

### Exercise 7 — Upstream keepalive

Does `keepalive 32;` in an upstream block mean at most 32 active connections are allowed?

**Answer:** No. It caps the cache of idle upstream connections per Nginx mechanism, not total active connections.

### Exercise 8 — Request buffering

Does disabling `proxy_request_buffering` remove `client_body_timeout` and `client_max_body_size`?

**Answer:** No. These directives serve different purposes. Streaming the body lets the backend receive data while the client uploads, yet body size limits and client read timeouts still apply.

### Exercise 9 — A request lasting longer than proxy_read_timeout

The backend sends a data chunk every 20 seconds and `proxy_read_timeout` is 30 seconds. Can a 10-minute request still continue?

**Answer:** Yes, as long as every read progresses within the limit and no other layer imposes a timeout. Read timeout is not a total deadline.

### Exercise 10 — Client closes tab

A client cancels a report-generation request. Should `proxy_ignore_client_abort on` be enabled on every route?

**Answer:** No. Enable it only when business logic requires upstream to keep processing after client disconnect. For long tasks, an asynchronous job with an explicit ID and status is generally preferable.

## 17. Summary and references

- **Slow clients** require inspecting `client_header_timeout`, `client_body_timeout`, and `send_timeout` at the appropriate read/write phase.
- **Slow upstreams** require distinguishing `proxy_connect_timeout`, `proxy_send_timeout`, and `proxy_read_timeout`.
- Many Nginx timeouts are intervals between I/O operations, **not maximum total durations** for a request or stream.
- `keepalive_timeout` holds idle client connections; `keepalive` in `upstream` caches idle upstream sockets; WebSocket/SSE/gRPC streams are active connections with separate timeouts and heartbeats.
- `proxy_request_buffering` and `proxy_buffering` control opposite body directions; buffering decouples speeds at the cost of RAM/disk and backpressure.
- Long-lived connections consume connection slots, file descriptors, memory, and backend capacity; monitor `worker_connections`, OS limits, and upstreams.
- Timeout design should align with SLAs, application deadlines, workload types, retry/cancellation behavior, and all intermediate proxies.

Official documentation:

- [Nginx — ngx_http_core_module](https://nginx.org/en/docs/http/ngx_http_core_module.html): `client_header_timeout`, `client_body_timeout`, `send_timeout`, `keepalive_timeout`.
- [Nginx — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_connect_timeout`, `proxy_send_timeout`, `proxy_read_timeout`, buffering, and client abort.
- [Nginx — ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): upstream keepalive and connection limits.
- [Nginx — ngx_http_grpc_module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html): timeouts when proxying gRPC.
- [Nginx — WebSocket proxying](https://nginx.org/en/docs/http/websocket.html): WebSocket upgrade and header forwarding.
- [Nginx — Beginner’s Guide](https://nginx.org/en/docs/beginners_guide.html): worker, event, and baseline configuration architecture.

When investigating a dropped connection, the first question is **"Who is Nginx waiting on, what operation is it waiting for, and how long has the silence lasted?"** Pinpoint the stage first, then pick timeouts, buffering, or heartbeats. That approach cleanly separates slow clients, slow backends, and legitimate long-lived connections without holding excessive resources.
