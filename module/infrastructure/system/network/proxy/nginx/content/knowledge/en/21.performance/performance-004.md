# Client Connection Cost and Upstream Connections in Capacity Planning

## 1. A Reverse Proxy Consumes Connections on Both Sides

In the **Performance** chapter of the **NETWORK_PROXY_NGINX** module, learners practice configuring Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS. The module also extends to caching, WebSocket, gRPC, access control, rate limiting, logging, and diagnosing issues in front of backends.

When Nginx receives a request from a client and forwards it to an application, a worker typically manages at least two independent sockets:

- One client → Nginx connection.
- One Nginx → upstream connection for the duration the request needs the backend.

These two sockets consume resources on different sides. The client connection may stay in keepalive state waiting for the next request; the upstream connection may also be kept idle in a pool for reuse. With WebSockets or long-lived streams, both sides may need to remain open for the entire session.

Therefore, merely counting active clients is not enough for sizing Nginx. You must account for active upstream connections, idle upstream connections, file descriptor limits, worker counts, keepalive durations, how clients multiplex requests, and the backend's connection acceptance capacity.

After this lesson, you will be able to:

1. Distinguish between TCP connections, HTTP keepalive connections, and requests/streams.
2. Explain socket cost on both the client and upstream sides.
3. Properly configure keepalive for clients and upstreams.
4. Understand `worker_connections`, `worker_processes`, and file descriptor limits.
5. Estimate concurrent connections for a reverse proxy using a capacity model.
6. Evaluate the impact of HTTP/2, TLS, WebSockets, and long requests.
7. Limit connections per upstream using `max_conns` when appropriate.
8. Monitor backlogs, ephemeral ports, file descriptors, and connection states.
9. Use access logs, `stub_status`, `ss`, and `/proc` for diagnostics.
10. Practice observing client connections and upstream keepalive using Nginx and Python.

## 2. Distinguishing Requests, Streams, and Connections

### 2.1. A Proxied Request Usually Traverses Two Sockets

Simple HTTP/1.1 model:

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx worker
    participant U as Upstream app
    C->>N: TCP connection A
    C->>N: HTTP request
    N->>U: TCP connection B
    N->>U: Forward HTTP request
    U-->>N: HTTP response
    N-->>C: HTTP response
    Note over C,N: Connection A can be kept keepalive
    Note over N,U: Connection B can return to upstream keepalive pool
```

Connections A and B are two separate TCP connections. Nginx reads the request from A, creates or retrieves an upstream connection over B, transfers data, and sends the response back over A.

During processing, the worker must manage both connections. Once the response finishes:

- The client connection can become an idle keepalive waiting for the next request.
- The upstream connection can be returned to the pool if the protocol and configuration allow.
- If not reused, Nginx closes the corresponding connection.

### 2.2. Connection Is Not Synonymous with Request

| Concept | Meaning | Example |
| --- | --- | --- |
| TCP connection | Established TCP socket between two endpoints | Client connects to Nginx port 443 |
| HTTP request | A single resource request over HTTP | `GET /products/42` |
| HTTP keepalive | Reusing the same TCP connection for sequential requests | A browser downloads multiple files over one HTTP/1.1 connection |
| HTTP/2 stream | A logical request/response stream within an HTTP/2 connection | Multiple requests run concurrently over one TCP connection |
| Upstream connection | Socket opened by Nginx to the backend | Nginx connects to `10.0.0.11:9000` |
| WebSocket session | Long-lived bidirectional connection after HTTP Upgrade | Chat client keeps a tunnel open to backend |

One client can send many requests over a single connection. Conversely, one proxied request may require another upstream connection. When accounting for `worker_connections`, Nginx counts connections, not requests as an equivalent unit.

### 2.3. HTTP/1.1 Keepalive and HTTP/2 Multiplexing

With HTTP/1.1 keepalive, multiple requests can sequentially share a single TCP connection. In typical usage, an HTTP/1.1 connection handles one request at a time; once the response finishes, the connection returns to an idle state for reuse.

HTTP/2 allows multiple concurrent streams over the same TCP connection. A client can open a single HTTP/2 connection to Nginx while having many requests in flight simultaneously.

This changes the math:

- Client TCP connection count can be lower than the number of active requests.
- Each stream still consumes memory, processing state, and may require upstream work.
- If the upstream uses HTTP/1.1, multiple concurrent requests may still require multiple upstream connections.
- `worker_connections` counts socket connections; it is not a limit on HTTP/2 streams.

### 2.4. Long-Lived Connections Hold Resources Longer

WebSockets, gRPC streaming, long file downloads, or requests to slow backends can hold connections open for a long time. Even a connection sending no data for a period can occupy a connection slot if it stays in keepalive or awaits streams.

Consequently, concurrent connections depend not only on RPS, but also on connection lifetime, request duration, and idle retention times configured in Nginx.

## 3. Cost of Client Connections

### 3.1. Client Keepalive Reduces TCP/TLS Handshakes

If clients close TCP after every response, the next request must create a new connection. With HTTPS, creating a new connection may also trigger a TLS handshake. Keepalive lets clients reuse established connections:

```nginx
http {
    keepalive_timeout 30s;
    keepalive_requests 1000;
    keepalive_time 1h;
}
```

- `keepalive_timeout`: how long Nginx keeps a client connection idle waiting for the next request.
- `keepalive_requests`: maximum number of requests served over one client keepalive connection before closing.
- `keepalive_time`: limits total duration for processing requests over a keepalive connection; after this threshold, the connection closes following the next request.

`keepalive_timeout` defaults to 75 seconds in current Nginx documentation. `keepalive_requests` defaults to 1000; prior to Nginx 1.19.10, the default was 100. `keepalive_time` was introduced in Nginx 1.19.10. Check your actual version before relying on defaults.

### 3.2. Keepalive Helps, Yet Holds Idle Sockets

Keepalive reduces:

- TCP connection setup.
- Repeated TLS handshakes.
- Handshake CPU overhead.
- Latency for subsequent requests.
- Connection churn and some `TIME_WAIT` pressure.

However, idle connections still consume:

- One connection slot in the worker.
- One file descriptor.
- Memory for connection and TLS state, if applicable.
- Kernel resources such as socket buffers and TCP state table entries.

If `keepalive_timeout` is too long, many low-activity clients can hold idle sockets and exhaust `worker_connections` even when active request rates are low. If too short, clients must reconnect frequently, raising CPU and latency. Choose the duration based on client behavior, load, and resource limits.

### 3.3. keepalive_requests Enables Controlled Connection Recycling

`keepalive_requests` caps requests per client connection. Setting it too low increases connection churn; setting it too high can retain connection-allocated memory longer. Nginx recommends not setting it excessively high without specific measurement justification.

Example:

```nginx
server {
    listen 8080;
    keepalive_timeout 30s;
    keepalive_requests 500;
}
```

This value is a client-side policy. It does not control how many requests an upstream connection is reused for; upstreams have their own keepalive directives.

### 3.4. TCP Keepalive Differs from HTTP Keepalive

These two concepts have similar names but different purposes:

- **HTTP keepalive:** keeps an HTTP connection open to reuse for subsequent requests.
- **TCP keepalive (`SO_KEEPALIVE`):** kernel sends probes to check whether a peer is still responsive on long-idle connections.

`keepalive_timeout` controls how long an idle HTTP connection stays open. The `so_keepalive` parameter on `listen` controls socket-level TCP keepalive. Enabling TCP keepalive does not automatically make HTTP connections reusable and does not replace application or proxy timeouts.

## 4. Cost and Reuse of Upstream Connections

### 4.1. Upstream Keepalive Is a Per-Worker Pool of Idle Connections

Nginx can hold finished upstream connections in an idle state so subsequent requests can reuse them:

```nginx
upstream app_backend {
    server 10.0.0.11:9000;
    server 10.0.0.12:9000;

    keepalive 32;
    keepalive_timeout 30s;
    keepalive_requests 500;
}
```

`keepalive 32` sets the maximum number of **idle connections** cached per worker process for this upstream group. If exceeded, the least recently used idle connections are closed.

With 4 workers and `keepalive 32`, an upstream group can hold up to roughly 128 idle upstream connections across all workers. Actual numbers depend on selected backends, location/group count, timeouts, request rate, and how many connections are reusable.

### 4.2. keepalive Does Not Cap Total Upstream Connections

This is a critical point: `keepalive 32` does not mean Nginx opens at most 32 connections to the upstream. It only caps the number of **idle connections retained for reuse** in each worker's cache.

When many requests arrive concurrently, Nginx can still open additional active upstream connections. Therefore, do not use `keepalive` as a substitute for backend concurrency limits.

### 4.3. Configuring HTTP/1.1 for Upstream Keepalive to Work

Example compatible across many Nginx versions:

```nginx
upstream app_backend {
    server 127.0.0.1:9000;
    keepalive 32;
}

server {
    listen 8080;

    location / {
        proxy_pass http://app_backend;

        proxy_http_version 1.1;
        proxy_set_header Connection "";
    }
}
```

For HTTP upstreams, use HTTP/1.1 or HTTP/2 and clear the `Connection` header so connections can stay open. In Nginx versions prior to 1.29.7, `proxy_http_version` defaulted to 1.0; explicit configuration avoids relying on defaults. Starting in 1.29.7, the default is HTTP/1.1 and the upstream keepalive cache is enabled by default with a limit of 32 idle connections per worker, though you should still inspect your actual config and running version rather than assuming.

If the upstream closes the connection, sends `Connection: close`, or does not support persistent HTTP, Nginx cannot reuse that connection.

### 4.4. Limiting Upstream Connection Age and Request Count

You can control the upstream pool:

```nginx
upstream app_backend {
    server 127.0.0.1:9000;

    keepalive 32;
    keepalive_timeout 30s;
    keepalive_requests 500;
    keepalive_time 30m;
}
```

- `keepalive_timeout`: how long an idle upstream connection stays in the pool.
- `keepalive_requests`: maximum requests over one upstream keepalive connection.
- `keepalive_time`: maximum duration for processing requests over the connection; once exceeded, the connection closes after the next request.

`keepalive_requests` and `keepalive_time` rotate connections periodically, preventing resources allocated to a single connection from being held indefinitely. These directives have specific version requirements; check documentation for your installed Nginx version.

### 4.5. TLS to Upstreams Also Benefits from Connection Reuse

When Nginx connects to backends over HTTPS, reusing an upstream TLS connection avoids repeating TCP/TLS handshakes per request. This lowers CPU and latency, though idle upstream TLS connections still occupy sockets and memory.

Connection reuse does not replace upstream TLS verification. Certificate verification, SNI, and CA settings must still be configured properly when using HTTPS to backends.

## 5. worker_connections and worker_processes

### 5.1. worker_connections Is Connections per Worker

Configuration:

```nginx
worker_processes auto;

events {
    worker_connections 4096;
}
```

- `worker_processes`: number of worker processes.
- `worker_connections`: maximum simultaneous connections each worker can open.

Current Nginx documentation states the default `worker_connections` is 512. This value covers **every connection managed by the worker**, including client connections and connections to proxied servers. It is not client count alone.

Theoretical total connection slot ceiling:

```text
total worker connection slots
≈ worker_processes × worker_connections
```

Example with 4 workers and 4096 connections per worker:

```text
4 × 4096 = 16,384 connection slots
```

This is a theoretical ceiling before accounting for file descriptors, listening sockets, uneven distribution across workers, idle upstream pools, and other resources.

### 5.2. Why Does a Proxy Often Need Roughly Two Slots per Active Request?

In a standard HTTP/1.1 reverse proxy, a request being forwarded typically involves:

1. One client connection to Nginx.
2. One upstream connection to the backend.

If 1,000 concurrent requests are all waiting on the backend, roughly 2,000 connection slots may be needed just for those two sides—before counting idle client keepalives, idle upstream keepalives, listeners, and other connections.

This is a rule of thumb, not an absolute constant. HTTP/2 multiplexes many streams on one client connection; upstream connection reuse varies with concurrency; WebSockets or long streams typically hold client/upstream pairs for the whole session.

### 5.3. Example Slot Calculation Across a Worker Pool

Suppose:

- 4 workers.
- `worker_connections 4096`.
- 3,000 idle keepalive client connections.
- 2,000 active proxied requests, each using one client socket and one upstream socket.
- 256 idle upstream keepalive connections.

Estimate:

```text
client idle connections       = 3,000
active proxy client sockets   = 2,000
active upstream sockets       = 2,000
idle upstream keepalive       =   256
--------------------------------------
estimated connection slots    = 7,256
```

The theoretical total is 16,384 slots. However, you must also account for listeners, internal connections, uneven worker distribution, FD limits, and long-lived connections. Never run near 100% of the limit; leave headroom for bursts and traffic shifts.

### 5.4. worker_connections Is Not the File Descriptor Limit

A worker also opens other file descriptors:

- Listening sockets.
- Access/error logs.
- Static files being read.
- Cache files and temporary files.
- Upstream/client sockets.
- Other files or sockets used by modules.

Therefore, the process's open-file limit can be lower than `worker_connections`. Nginx documentation notes that actual connections cannot exceed the current open file limit.

## 6. File Descriptors and OS Limits

### 6.1. worker_rlimit_nofile

Nginx provides a directive to set the file descriptor limit for workers:

```nginx
worker_rlimit_nofile 16384;
```

`worker_rlimit_nofile` changes `RLIMIT_NOFILE` for worker processes. This value must align with the limits granted to Nginx by the OS or service manager.

For instance, if `worker_connections` is 8192 but the process can only open 1024 file descriptors, the worker cannot use all 8192 connection slots.

### 6.2. systemd LimitNOFILE

If Nginx runs under systemd, the unit can limit open files. Example override:

```ini
[Service]
LimitNOFILE=16384
```

You can edit the override using:

```bash
sudo systemctl edit nginx
```

After saving the override, apply per host procedures:

```bash
sudo systemctl daemon-reload
sudo systemctl restart nginx
```

The service name may differ across distributions. Restarting can interrupt connections if there is no graceful/redundant procedure; apply in an appropriate environment and verify the exact unit.

The systemd value must be high enough for Nginx to apply `worker_rlimit_nofile`, while staying within kernel limits and operational policy.

### 6.3. Checking Actual Limits

Check the current shell's limit:

```bash
ulimit -n
```

This command does not necessarily reflect the running Nginx service's limit. Check a worker process:

```bash
cat /proc/<WORKER_PID>/limits
ls /proc/<WORKER_PID>/fd | wc -l
```

- `Max open files` shows the process limit.
- The number of entries in `/proc/<PID>/fd` is the descriptor count open at the time of checking.

To view the systemd configuration:

```bash
systemctl show nginx -p LimitNOFILE
```

Replace `<WORKER_PID>` with an actual worker PID and the service name with the unit in use.

### 6.4. Choosing worker_connections and RLIMIT_NOFILE

Example configuration:

```nginx
worker_processes auto;
worker_rlimit_nofile 16384;

events {
    worker_connections 8192;
}
```

In this setup, each worker has up to 8192 connection slots while permitted to open up to 16384 file descriptors to leave room for files, logs, and other descriptors. Specific numbers should reflect load and system limits; setting them too high does not create extra RAM, CPU, backend capacity, or ephemeral ports.

## 7. Limiting Connections to Upstreams

### 7.1. max_conns Limits Active Connections to a Peer

You can limit concurrent connections to each server in an upstream group:

```nginx
upstream app_backend {
    zone app_backend 64k;

    server 10.0.0.11:9000 max_conns=200;
    server 10.0.0.12:9000 max_conns=200;

    keepalive 32;
}
```

`max_conns=200` limits active connections to the respective peer. `zone` stores upstream state in shared memory so limits are shared across workers.

If an upstream group lacks a shared memory `zone`, `max_conns` operates per worker process. With multiple workers, total active connections across Nginx can exceed the number declared per peer.

### 7.2. Active and Idle Are Two Different Categories

`max_conns` limits active connections, whereas `keepalive` caches idle connections. When idle keepalive connections, multiple workers, and shared memory are active together, total active plus idle connections to a peer can exceed `max_conns`.

Do not treat `max_conns` as a hard cap on all upstream sockets. Understand the directive's exact semantics and measure both active and idle connections.

### 7.3. When an Upstream Reaches Its Limit

If a backend reaches its active connection limit, Nginx must choose another peer if available; if no eligible peer remains, requests may fail or wait depending on system design. Setting `max_conns` too low reduces throughput; setting it too high can overload the backend.

Choose the limit based on backend capacity:

- Number of backend workers/threads/processes.
- Database and downstream dependency connection pools.
- Memory consumed per request.
- Average processing time and tail latency.
- Sustainable load the backend handles standalone.

### 7.4. Do Not Confuse max_conns with limit_conn

`max_conns` limits connections Nginx opens to an upstream peer. `limit_conn` limits client connections by a key, typically IP address:

```nginx
http {
    limit_conn_zone $binary_remote_addr zone=per_ip:10m;

    server {
        location /download/ {
            limit_conn per_ip 10;
        }
    }
}
```

The `limit_conn` module only counts a connection while a request is being processed and the full request header has been read; it is not a counter of every accepted TCP socket or idle client keepalive. Therefore, do not use `limit_conn` as a substitute for `worker_connections` or upstream limits.

## 8. Backlog, Ephemeral Ports, and Connection Churn

### 8.1. Listen Backlog Is the Queue Waiting to Be Accepted

You can specify backlog on a listener:

```nginx
server {
    listen 443 ssl backlog=2048;
}
```

`backlog` sets the maximum length of the queue of pending connections waiting to be accepted on the listening socket. On many systems, Nginx's default is 511; the effective value is also bounded by the OS, e.g., `net.core.somaxconn` on Linux.

A larger backlog helps absorb short bursts when workers cannot `accept()` fast enough. It does not increase connections already managed by workers, does not raise `worker_connections`, and does not speed up the backend. If workers or the backend are saturated, raising backlog only delays when requests get rejected.

### 8.2. Ephemeral Ports on the Nginx Side

When Nginx opens outbound TCP connections to an upstream, the OS picks a local source port (usually an ephemeral port). With high connection churn to the same backend address/port, available TCP tuples, NAT mappings, or the conntrack table can become limits.

Upstream keepalive reuse reduces socket open/close frequency and lowers churn. However, an overly large pool can hold many idle sockets on the backend. Balance reuse against how many connections the upstream can handle.

Check on Linux:

```bash
cat /proc/sys/net/ipv4/ip_local_port_range
ss -s
ss -tan state time-wait
```

If Nginx sits behind NAT or a stateful firewall, also check the conntrack table and network device limits. Do not change ephemeral port ranges or TCP sysctls based on a single symptom; identify the actual limit being hit.

### 8.3. TIME_WAIT and Connection Closing Overhead

When a connection closes, TCP may keep it in `TIME_WAIT` state for a period to ensure stale segments do not confuse new connections. If the proxy opens and closes an upstream connection per request, connection churn and `TIME_WAIT` counts can rise.

Upstream keepalive reduces new connections and connection closes. However, keepalive does not replace proper timeouts, backend health checks, or handling stale connections closed by peers.

### 8.4. Backlog, Worker Limits, and Upstream Limits Solve Different Problems

| Limit | Scope | Addresses |
| --- | --- | --- |
| `listen backlog` | Queue on listening socket | Connection bursts waiting for `accept` |
| `worker_connections` | Each Nginx worker | Total connections Nginx manages concurrently |
| `worker_rlimit_nofile`/`LimitNOFILE` | Process/service file descriptors | Number of sockets/files the process can open |
| Upstream `max_conns` | Each upstream peer | Active connections to the backend |
| `limit_conn` | Clients by key | Restricting connections per client group |
| Ephemeral ports/conntrack | Kernel/NAT | Capacity to create and track outbound TCP tuples |

Raising one limit does not automatically raise the others.

## 9. TLS and Connection Retention Cost

### 9.1. TLS Handshakes Consume CPU

A new HTTPS client connection requires a TLS handshake. Handshakes consume CPU and can involve certificate exchange, validation, and session key generation. When clients reuse keepalive connections, multiple requests can share one TLS connection and avoid fresh handshakes.

TLS session resumption reduces cost when a client must open a new connection while holding a valid session. It is not equivalent to keeping a TCP connection open.

### 9.2. Long Keepalives Are Not Always Better

Keeping many idle TLS connections reduces handshakes but also retains state and memory. With many short-lived or low-request clients, a long `keepalive_timeout` can consume many connection slots.

Measure:

- Active and waiting client connections.
- TLS handshake rate and session reuse if suitable telemetry is available.
- Worker CPU under HTTPS load.
- Connections opened/closed per second.
- Requests per connection ratio.

Select timeouts based on observed behavior and resource limits.

### 9.3. HTTP/2 Reduces Client Sockets, Not Request Cost

HTTP/2 multiplexes many streams over a single client TCP connection, reducing client sockets needed for the same request concurrency. Nevertheless, each stream still has state, buffers, header/body processing, and can open or use an upstream connection.

If the upstream is HTTP/1.1, Nginx still has to manage concurrency limits on the backend side. Thus, low client connection counts do not prove the upstream is lightly loaded.

## 10. Capacity Modeling and Little's Law

### 10.1. Estimating Active Requests

Little's Law:

```text
L = λ × W
```

Where:

- `L`: average number of requests in the system.
- `λ`: average throughput (requests/second).
- `W`: average time a request spends in the system (seconds).

For example, if Nginx forwards 1,200 requests/second with an average request duration of 0.25 seconds from receipt to completion:

```text
L = 1200 × 0.25 = 300 active requests on average
```

This is the average number of requests being processed, not total client connections. If 4,000 clients hold idle keepalives, Nginx can still have roughly 4,000 client sockets even with only 300 active requests.

### 10.2. Estimating Active Upstream Connections

If 1,200 requests/second have an average upstream wait time of 0.12 seconds:

```text
upstream active connections
≈ 1200 × 0.12
= 144
```

This is an estimate for standard HTTP/1.1 proxying where each request waiting on the backend uses one upstream connection. It excludes the idle upstream keepalive pool and can vary with multiplexing or other protocols.

### 10.3. Per-Worker Connection Slot Formula

A simple model:

```text
connections per worker
≈ client active
 + client idle keepalive
 + upstream active
 + upstream idle keepalive
 + listener/other connections
```

Total Nginx limit:

```text
total slots ≈ worker_processes × worker_connections
```

You must inspect per-worker usage because connection distribution is not guaranteed to be perfectly uniform. One worker can hit its limit before the cluster total reaches its theoretical ceiling.

### 10.4. Sizing Example with Headroom

Suppose 4 workers, each with 4096 connection slots:

```text
theoretical total slots = 4 × 4096 = 16,384
```

Expected load includes:

- 2,500 idle client keepalive connections.
- 1,000 active proxied requests: 1,000 client sockets and 1,000 upstream sockets.
- 128 idle upstream keepalive connections.
- Roughly 200 listeners/internal connections and other connection resources.

Estimate:

```text
2500 + 1000 + 1000 + 128 + 200 = 4,828 slots
```

This number is well below the theoretical limit, yet you still need headroom for bursts, WebSockets, long downloads, uneven distribution across workers, and other locations. Then verify file descriptor limits. Do not use averages to overlook an overloaded individual worker.

### 10.5. Accounting for Backend Capacity

Suppose two backend nodes can each sustain 250 active requests steadily. If Nginx opens 1,000 upstream connections simultaneously, raising `worker_connections` will not make the backend process 1,000 requests.

Overall capacity is constrained by the weakest component:

- Nginx connection slots.
- File descriptors and kernel socket resources.
- Nginx CPU/memory.
- Upstream active connection limits.
- Backend threads/workers and dependency pools.
- Network/NAT/conntrack.
- Connection and request retention times.

## 11. Reference Configuration for a Reverse Proxy

The example below demonstrates worker capacity, client keepalive, upstream keepalive, and active connection limits:

```nginx
worker_processes auto;
worker_rlimit_nofile 16384;

events {
    worker_connections 8192;
}

http {
    keepalive_timeout 30s;
    keepalive_requests 1000;
    keepalive_time 1h;

    upstream app_backend {
        zone app_backend 64k;

        server 10.0.0.11:9000 max_conns=300;
        server 10.0.0.12:9000 max_conns=300;

        keepalive 64;
        keepalive_timeout 30s;
        keepalive_requests 1000;
        keepalive_time 30m;
    }

    log_format connection_capacity
        '$time_iso8601 "$request" status=$status '
        'connection=$connection '
        'connection_requests=$connection_requests '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'connect_time="$upstream_connect_time" '
        'response_time="$upstream_response_time"';

    server {
        listen 443 ssl;
        http2 on;
        server_name app.example.test;

        ssl_certificate     /etc/nginx/tls/app/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/app/privkey.pem;

        access_log /var/log/nginx/connection-capacity.log connection_capacity;

        location / {
            proxy_pass http://app_backend;

            proxy_http_version 1.1;
            proxy_set_header Connection "";

            proxy_connect_timeout 3s;
            proxy_read_timeout 30s;
        }
    }
}
```

Before applying:

- Ensure systemd `LimitNOFILE` is not lower than what workers need.
- Verify the Nginx version supports `http2 on`, `keepalive_time`, and the directives used.
- `keepalive 64` is at most 64 idle upstream connections per worker for the group, not a total connection cap.
- `max_conns=300` is the active limit per peer; a shared `zone` shares state across workers.
- Choose `max_conns` based on backend capacity, not how many sockets Nginx can open.
- Run `nginx -t` before reloading and monitor active/idle connections post-deployment.

## 12. Observing Connections and Detecting Bottlenecks

### 12.1. stub_status Measures Client Connections

If the Nginx build includes `ngx_http_stub_status_module`, you can enable an internal endpoint:

```nginx
server {
    listen 127.0.0.1:8081;

    location = /basic_status {
        stub_status;
        allow 127.0.0.1;
        deny all;
    }
}
```

Sample output:

```text
Active connections: 291
server accepts handled requests
 16630948 16630948 31070465
Reading: 6 Writing: 179 Waiting: 106
```

- `Active connections`: current client connections, including `Waiting`.
- `Reading`: connections reading request headers.
- `Writing`: connections sending responses to clients.
- `Waiting`: idle client connections waiting for the next request.

`stub_status` provides client-side metrics; it does not directly report total active/idle upstream connections. This module is not built by default in every Nginx package; check build options.

### 12.2. Logging Connection ID and Requests per Connection

Nginx provides variables:

- `$connection`: connection serial number.
- `$connection_requests`: number of requests handled over the current connection.

Example:

```nginx
log_format connection_debug
    '$remote_addr "$request" '
    'conn=$connection conn_reqs=$connection_requests '
    'status=$status '
    'upstream="$upstream_addr" '
    'connect="$upstream_connect_time" '
    'response="$upstream_response_time"';
```

If multiple requests share the same `conn` while `conn_reqs` increments, the client is reusing the same connection. To observe upstream reuse, check backend logs or upstream telemetry; Nginx access logs do not automatically record the upstream socket's source port.

### 12.3. Inspecting Sockets on Linux

Common commands:

```bash
ss -s
ss -tan state established
ss -tan state time-wait
ss -lnt
```

Filter by port:

```bash
ss -tan '( sport = :443 or dport = :9000 )'
```

Use `ss -p` if you need to see which process owns a socket and have sufficient privileges. Check worker FD counts via `/proc/<PID>/fd`.

### 12.4. Signs of Worker Connection Exhaustion

The error log may record:

```text
worker_connections are not enough
```

When you see this error:

1. Check `worker_connections` and worker count.
2. Check active/waiting client connections via `stub_status`.
3. Check active/idle upstream connections.
4. Count actual worker FDs and inspect `Max open files`.
5. Look for long-lived connections like WebSockets, streaming, or overly long client keepalives.
6. Inspect request latency and backend response times.
7. Inspect backlogs, kernel socket states, and upstream capacity.
8. Only raise limits after confirming OS resources and the backend can support them.

### 12.5. Distinguishing Types of Saturation

| Symptom | Likely Saturating |
| --- | --- |
| `worker_connections are not enough` | Worker connection slots |
| `Too many open files` | File descriptor limit |
| Growing listen queue / dropped accepts | Workers not accepting fast enough or backlog/kernel limit |
| Many `TIME_WAIT` sockets, rising upstream connect time | Connection churn / ephemeral ports / NAT |
| High upstream connect time or connect timeouts | Backend/network not accepting connections fast enough |
| High upstream response time, prolonged client writing | Slow backend or large responses |
| Many clients in `Waiting` | Idle client keepalives holding connection slots |
| Backend active connections hitting `max_conns` | Upstream peer reached active limit |

## 13. Lab: Observing Client Keepalive and Upstream Connection Reuse

This lab uses a Python HTTP/1.1 backend that logs client connection addresses/ports. Nginx proxies to the backend with upstream keepalive. When multiple sequential requests use the same client connection, access logs show client connection reuse; Python logs help observe upstream socket reuse.

### 13.1. Create the Python Backend

Create a lab directory:

```bash
mkdir -p /tmp/nginx-connection-lab
cd /tmp/nginx-connection-lab
```

Create `backend.py`:

```python
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_GET(self):
        generated = datetime.now(timezone.utc).isoformat()
        peer = f"{self.client_address[0]}:{self.client_address[1]}"
        body = (
            f"path={self.path}\n"
            f"backend_peer={peer}\n"
            f"generated_at={generated}\n"
        ).encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

        print(
            f"request path={self.path} "
            f"peer={peer} generated_at={generated}"
        )

    def log_message(self, fmt, *args):
        print(fmt % args)

if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 19082), Handler)
    print("backend listening on 127.0.0.1:19082")
    server.serve_forever()
```

Run the backend in a separate terminal:

```bash
python3 backend.py
```

The backend uses HTTP/1.1 and sends `Content-Length` so connections can remain open. It binds only to loopback and has no authentication; use solely in a local lab.

### 13.2. Configure the Lab Nginx

Create `/tmp/nginx-connection-lab.conf`:

```nginx
worker_processes 1;
worker_rlimit_nofile 4096;
pid /tmp/nginx-connection-lab.pid;
error_log /tmp/nginx-connection-lab-error.log info;

events {
    worker_connections 1024;
}

http {
    upstream lab_backend {
        server 127.0.0.1:19082;

        keepalive 8;
        keepalive_timeout 30s;
        keepalive_requests 100;
    }

    log_format connection_lab
        '$time_iso8601 "$request" status=$status '
        'client_conn=$connection '
        'client_requests=$connection_requests '
        'upstream="$upstream_addr" '
        'connect_time="$upstream_connect_time" '
        'response_time="$upstream_response_time"';

    access_log /tmp/nginx-connection-lab-access.log connection_lab;

    server {
        listen 127.0.0.1:18086 backlog=256;
        server_name localhost;

        keepalive_timeout 30s;
        keepalive_requests 100;

        location / {
            proxy_pass http://lab_backend;

            proxy_http_version 1.1;
            proxy_set_header Connection "";
        }

        location = /basic_status {
            stub_status;
            allow 127.0.0.1;
            deny all;
        }
    }
}
```

This is a standalone `main`-level config. If your Nginx build lacks `stub_status`, omit the `/basic_status` location. If running a separate instance under a non-root user, ensure PID/log paths have appropriate permissions. Do not paste the whole `events`/`http` block into a running production configuration.

Validate and start:

```bash
sudo nginx -t -c /tmp/nginx-connection-lab.conf
sudo nginx -c /tmp/nginx-connection-lab.conf
```

### 13.3. Observe Multiple Requests Over the Same Client Connection

Use one `curl` invocation with multiple URLs on the same host:

```bash
curl --http1.1 -i \
  http://127.0.0.1:18086/one \
  http://127.0.0.1:18086/two \
  http://127.0.0.1:18086/three
```

In the access log:

```bash
tail -n 20 /tmp/nginx-connection-lab-access.log
```

Observe `client_conn` staying constant while `client_requests` increases. This shows `curl` reused the same client HTTP connection for multiple requests.

### 13.4. Observe Upstream Socket Reuse

Check the Python terminal. The backend logs `backend_peer` in `IP:port` format. When Nginx reuses the same upstream TCP connection, sequential requests can appear with the same source port from Nginx.

Read response bodies again:

```bash
curl --http1.1 -sS \
  http://127.0.0.1:18086/a \
  http://127.0.0.1:18086/b \
  http://127.0.0.1:18086/c
```

Compare `backend_peer` and Python logs. If ports differ, check Nginx version, `proxy_http_version`, `Connection` header, upstream keepalive, and whether the backend closes the connection.

### 13.5. Disable Upstream Keepalive to Compare

In the lab config, change the upstream to:

```nginx
upstream lab_backend {
    server 127.0.0.1:19082;
    keepalive 0;
}
```

Keep `proxy_http_version 1.1` and `proxy_set_header Connection "";`, run `nginx -t`, and reload the lab instance. Send the request sequence again. Nginx does not retain idle upstream connections in the pool when `keepalive 0`; Python logs will typically show new source ports as connections are recreated.

Restore `keepalive 8` after observing.

### 13.6. Observe Client Connections and Worker Status

Query the status endpoint:

```bash
curl -i http://127.0.0.1:18086/basic_status
```

Send multiple consecutive requests and view the access log. `stub_status` reflects client connections; backend logs reflect connections to the upstream. Having both views prevents inferring upstream load solely from client connection counts.

### 13.7. Inspect Sockets and Stop the Lab

```bash
ss -tan '( sport = :18086 or dport = :19082 )'
tail -n 30 /tmp/nginx-connection-lab-error.log
```

Stop the lab Nginx instance:

```bash
sudo nginx -s quit -c /tmp/nginx-connection-lab.conf
```

Stop the Python server with `Ctrl+C`. Only remove `/tmp/nginx-connection-lab` after confirming it is lab data and no processes are still using it.

## 14. Practice Exercises

### Exercise A — How Many Connection Slots Does One Proxied Request Consume?

Nginx receives an HTTP/1.1 request and forwards it to a backend using a new upstream connection.

**Question:** While the request is being processed, what is the minimum number of socket connections needed for both legs?

**Answer:** Usually two: one client → Nginx and one Nginx → upstream. This excludes listeners and other connections.

### Exercise B — Calculating Total Slots

There are 4 workers, each with `worker_connections 2048`.

**Question:** What is the theoretical total number of connection slots?

**Answer:** `4 × 2048 = 8192`. This is the theoretical total; file descriptors, worker distribution, and client/upstream connections can still make the practical limit lower.

### Exercise C — Does `keepalive 32` Cap Total Upstream Connections at 32?

An upstream group has `keepalive 32` and receives 500 concurrent requests.

**Question:** Is Nginx capped at 32 total upstream connections?

**Answer:** No. 32 is the maximum number of idle keepalive connections cached per worker for that group. Active connections can still grow with concurrency; use `max_conns` if you need to limit active connections per peer.

### Exercise D — worker_connections and File Descriptors

`worker_connections` is 8192, but the worker's `Max open files` is only 2048.

**Question:** Can Nginx use all 8192 connections?

**Answer:** No. Actual connections cannot exceed the open files limit. Check `worker_rlimit_nofile`, systemd `LimitNOFILE`, and kernel limits.

### Exercise E — Idle Client Keepalives

`stub_status` shows Active connections 5000, Waiting 4200, Reading 50, Writing 750.

**Question:** Does 4200 Waiting mean 4200 requests are running?

**Answer:** No. `Waiting` represents idle client connections waiting for the next request. They still consume connection slots even though no request is currently being processed.

### Exercise F — HTTP/2 and HTTP/1.1 Upstream

One client has one HTTP/2 connection with 50 concurrent streams. Nginx proxies to an HTTP/1.1 backend.

**Question:** Can you conclude Nginx needs only one upstream connection?

**Answer:** No. One client TCP connection can carry 50 streams, but concurrent requests on an HTTP/1.1 upstream may require multiple upstream connections. The actual number depends on timing, reuse, and configuration.

### Exercise G — Backlog Increased, Requests Still Time Out

Listen backlog was raised from 511 to 4096, yet the backend stays overloaded and clients time out.

**Question:** Why didn't backlog solve it?

**Answer:** Backlog only increases the queue of connections waiting to be accepted. It does not add worker connection slots, file descriptors, backend worker capacity, or request processing speed.

## 15. Connection Sizing and Operations Checklist

- [ ] Distinguished TCP connections, HTTP requests, HTTP/2 streams, and upstream connections.
- [ ] Accounted for both client sockets and upstream sockets in the reverse proxy.
- [ ] Client `keepalive_timeout` fits traffic and idle client counts.
- [ ] `keepalive_requests` and `keepalive_time` do not retain connections unnecessarily long.
- [ ] Upstream `keepalive` is understood as a per-worker idle connection cache.
- [ ] `proxy_http_version` and `Connection` header allow proper upstream reuse.
- [ ] Upstream `keepalive_timeout` and `keepalive_requests` align with backend behavior.
- [ ] `worker_processes` and `worker_connections` are sized for concurrent connections.
- [ ] `worker_rlimit_nofile` and systemd `LimitNOFILE` are high enough with headroom.
- [ ] Accounted for file descriptors used by listeners, logs, static files, caches, and sockets.
- [ ] Upstream `max_conns` is based on backend capacity and uses a shared `zone` when shared across workers.
- [ ] Do not confuse `max_conns`, `keepalive`, `limit_conn`, and `worker_connections`.
- [ ] Backlog fits bursts and kernel limits; never use backlog to mask saturation.
- [ ] Checked ephemeral ports, `TIME_WAIT`, and conntrack under high connection churn.
- [ ] Monitored TLS handshake rate and connection reuse under heavy HTTPS load.
- [ ] HTTP/2 stream concurrency is accounted for separately from client socket counts.
- [ ] WebSockets/long streams are counted as long-held connections on both sides.
- [ ] `stub_status` or equivalent telemetry exists for client connections.
- [ ] Access logs include `$connection`, `$connection_requests`, and upstream timings.
- [ ] Checked actual FDs, socket states, and error logs during load tests.
- [ ] Tested bursts, idle keepalives, slow backends, upstream limits, and restarts/reloads.
- [ ] Maintained headroom for bursts instead of running near theoretical limits.

## 16. References

- [NGINX Core Module](https://nginx.org/en/docs/ngx_core_module.html) — `worker_processes`, `worker_connections`, and `worker_rlimit_nofile`.
- [NGINX HTTP Core Module](https://nginx.org/en/docs/http/ngx_http_core_module.html) — client `keepalive_timeout`, `keepalive_requests`, `keepalive_time`, and `listen backlog`.
- [NGINX Upstream Module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html) — upstream `keepalive`, `keepalive_timeout`, `keepalive_requests`, `keepalive_time`, `max_conns`, and shared `zone`.
- [NGINX Stub Status Module](https://nginx.org/en/docs/http/ngx_http_stub_status_module.html) — Active, Reading, Writing, Waiting, and client connection metrics.
- [NGINX Limit Conn Module](https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html) — connection limiting by key and counting conditions.

---

### Key Takeaways

A reverse proxy manages connections on both sides. An actively proxied HTTP/1.1 request typically requires one client socket and one upstream socket; afterward, both may be kept idle for reuse. HTTP/2 multiplexes multiple streams over one client socket, but it does not eliminate request processing costs or backend connections.

`worker_connections` is a per-worker connection limit covering both clients and upstreams. Actual capacity is further bounded by file descriptors, the kernel, upstream capacity, and connection retention. Upstream `keepalive` only caps idle connections cached per worker; `max_conns` limits active connections to a peer. Combine Little's Law, idle clients, active/idle upstreams, TLS, backlog, ephemeral ports, and live metrics to size with headroom rather than looking at RPS alone.