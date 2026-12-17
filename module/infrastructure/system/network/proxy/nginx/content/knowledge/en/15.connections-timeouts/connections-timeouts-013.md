# Concurrent connection limits and the impact of operating system limits

## 1. Why does Nginx stop accepting connections even when the backend is healthy?

A reverse proxy is serving APIs and websites. When concurrent client traffic surges, users begin hitting timeouts or connection failures. Nginx logs may show messages such as:

```text
worker_connections are not enough
accept4() failed (24: Too many open files)
connect() failed (99: Cannot assign requested address)
```

These errors can occur even while the backend remains completely healthy. Nginx and the operating system must have sufficient resources to **accept, hold, and forward connections**. Healthy upstream configurations do not help if workers have run out of connection slots or file descriptors to open sockets.

In Nginx, concurrent connections are constrained by several layers of limits:

- **Nginx workers:** `worker_connections` limits how many connections each worker can open.
- **Process file descriptors:** each socket typically uses one file descriptor; `RLIMIT_NOFILE` caps descriptors per process.
- **Operating system:** system-wide file handle limits, socket listen backlogs, TCP queues, and network resources.
- **Network and firewalls:** ephemeral source ports, connection tracking, NAT, and infrastructure limits.
- **Application architecture:** a client connection can spawn an upstream connection; HTTP/2 puts multiple streams on one socket; WebSocket/SSE hold connections open long.

This lesson belongs to the **Connections and timeouts** chapter of the **NETWORK_PROXY_NGINX** module. The module covers practical Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS; extending to caching, WebSocket, gRPC, access control, traffic limiting, logging, and backend diagnostics.

**Learning objectives:** calculate approximate connection limits, understand the relationship between workers and file descriptors, recognize common Linux limits, configure Nginx/systemd in the right order, inspect live connection counts, and diagnose errors without blindly tuning every kernel parameter.

## 2. Nginx handles connections via workers and an event loop

Nginx uses an **event-driven, non-blocking I/O** architecture. Rather than dedicating a thread per client, each worker handles many connections using OS event notification mechanisms (such as `epoll` on Linux).

```mermaid
flowchart TD
    M["Nginx master process"]
    W1["Worker 1<br/>event loop"]
    W2["Worker 2<br/>event loop"]
    W3["Worker N<br/>event loop"]
    C1["Client sockets"]
    U1["Upstream sockets"]
    F["Files / logs / listeners"]
    M --> W1
    M --> W2
    M --> W3
    C1 --> W1
    C1 --> W2
    W1 <--> U1
    W2 <--> U1
    W1 --> F
    W2 --> F
```

- **Master process** reads config, opens listeners, manages workers, and orchestrates reloads.
- **Worker process** accepts connections and processes requests/responses.
- **Event loop** tracks socket readiness and reads/writes when sockets are ready.
- **Upstream connection** is a connection Nginx opens to a backend to proxy requests.
- **File descriptor (FD)** is a process handle referencing sockets, files, pipes, and other I/O resources.

The event-driven model enables Nginx to handle massive concurrency with a small worker count. However, **every socket still consumes OS resources and a worker connection slot**. Event-driven does not mean unlimited connections.

### Connections do not equal requests

One TCP connection can span multiple requests:

- HTTP/1.1 keepalive lets clients reuse one connection for multiple sequential requests.
- HTTP/2 multiplexes many streams/requests on a single TCP connection.
- WebSocket usually holds a long-lived connection after HTTP Upgrade.
- SSE and long polling keep responses open for extended periods.
- A reverse-proxied request typically requires both a client connection and a separate upstream connection unless an upstream connection is reused via pooling.

Therefore, you cannot take requests/second and equate it to TCP connections. Nor can you assume an HTTP/2 connection carries only one active request.

## 3. `worker_processes` and `worker_connections`

Foundational configuration:

```nginx
worker_processes auto;

events {
    worker_connections 4096;
}
```

`worker_processes` sets the number of workers. `auto` tells Nginx to pick based on available CPUs per environment/build. Not every workload benefits simply from adding workers; consider CPU, affinity, container CPU quotas, and real load.

`worker_connections` is the **maximum simultaneous connections a single worker can open**, including:

- Client connections actively being processed.
- Idle client keepalive connections waiting for the next request.
- Connections to upstreams/backends.
- Other connections managed by the worker per module mechanics.

The directive sits inside `events`. This value is **not requests/second, logged-in users, or worker count**.

### Estimating total connection slots

Suppose:

```text
worker_processes = 4
worker_connections = 4096

Theoretical total connection slots:
4 × 4096 = 16,384
```

This is the theoretical slot total across workers, not a promise that the system serves 16,384 concurrent proxied clients. FD limits, listeners, upstream sockets, HTTP keepalive, memory resources, and uneven worker distribution can lower the practical number.

### Why does a reverse proxy typically need roughly two connection slots per active proxy exchange?

A standard proxied HTTP/1.1 request involves:

```text
Client  ---- connection A ----> Nginx
Nginx   ---- connection B ----> Backend
```

When both sockets are open and managed by the worker, they occupy two connection slots. A common rough estimate:

```text
Theoretical active proxied sessions
≈ (worker_processes × worker_connections) / 2
```

For example, 4 workers × 4096 slots gives roughly 8,192 client/upstream pairs in a simplified model. This is **not an exact limit** because:

- Static requests may need no upstream connection.
- Client keepalive holds sockets after requests finish.
- Upstream keepalive pools retain idle sockets for reuse.
- Buffering can cause upstream socket hold times to differ from client socket hold times.
- HTTP/2 multiplexes many requests onto one client TCP connection.
- WebSocket/SSE live long and hold resources differently.
- Listeners, control sockets, and other descriptors also consume slots/resources.

Treat this formula as an **initial capacity-planning estimate**, then verify with load tests and metrics.

## 4. HTTP/1.1, HTTP/2, WebSocket, and SSE change how connections count

| Connection type | Request-to-socket relationship | Impact on Nginx |
| --- | --- | --- |
| HTTP/1.1 without keepalive | Clients may open a new socket per request | More TCP handshakes, FDs, and `TIME_WAIT` |
| HTTP/1.1 keepalive | One client socket serves sequential requests | Reduces churn yet idle sockets still occupy connection slots |
| HTTP/2 | Many concurrent streams on one TCP connection | Stream count does not equal TCP connection count |
| WebSocket | One connection lives long after Upgrade | Occupies slots for the tunnel's entire lifetime |
| SSE | HTTP response stays open long | Client and upstream connections can stay occupied long |
| Long polling | Requests wait long for responses | Many waiting requests can consume many connections |

### HTTP/2 multiplexing does not remove limits

Suppose a browser opens one HTTP/2 connection to Nginx and runs 50 streams. At the TCP layer, the client side has only **one socket**. Yet Nginx may open many upstream connections depending on requests, backends, and proxy behavior. Stream limits, worker connection limits, upstream limits, and memory limits all still apply.

The `limit_conn` directive has an important detail: per Nginx documentation, for HTTP/2 and HTTP/3, **each concurrent request is counted as a separate connection for the purposes of the `limit_conn` module**. That does not turn 50 streams into 50 TCP sockets; it is the accounting semantics of the HTTP module limit.

### WebSocket and SSE

A WebSocket open for hours can occupy one client socket and one upstream socket for the entire proxied lifetime. With 20,000 active WebSockets, slots and FDs can become the bottleneck before CPU, depending on architecture.

SSE behaves similarly when Nginx streams directly and holds upstream open. If response buffering is enabled, upstream socket retention time can differ from client socket retention time. Measure under your exact config.

**Do not use `worker_connections` alone to deduce concurrent user counts.** Account for protocols, keepalive, proxy ratios, upstream sockets, and connection lifetimes.

## 5. Connection slots and file descriptors are related yet distinct limits

Each socket opened by a worker generally requires one **file descriptor**. However, `worker_connections` and `RLIMIT_NOFILE` are not the same setting.

| Limit | Scope | Controlled by |
| --- | --- | --- |
| `worker_connections` | Per-worker connection slots | Nginx `events` |
| `RLIMIT_NOFILE` | Maximum file descriptors per process | OS/process resource limits |
| `fs.file-max` | System-wide Linux file handles | Kernel |
| Listen backlog | Queue of connections waiting for `accept()` | Nginx `listen backlog` and kernel |
| Conntrack table | Flow state tracked by netfilter | Kernel/firewall |

A worker with `worker_connections 8192` yet allowed only 1,024 file descriptors cannot utilize all 8,192 connection slots. Conversely, a huge `RLIMIT_NOFILE` does not let Nginx exceed `worker_connections`.

### FDs are not only for sockets

Worker file descriptors are also used for:

- Listening sockets.
- Access/error log files.
- Open static files.
- Cache/temp files.
- Unix domain sockets.
- Upstream and client connections.
- Internal runtime/event mechanism descriptors.

Therefore, do not set `worker_rlimit_nofile` equal to `worker_connections` and assume every slot stays usable. Leave headroom for non-connection FDs and verify under load.

## 6. `worker_rlimit_nofile`: worker file descriptor limit

Nginx provides a main-context directive:

```nginx
worker_rlimit_nofile 16384;

worker_processes auto;

events {
    worker_connections 8192;
}
```

`worker_rlimit_nofile` sets `RLIMIT_NOFILE` for worker processes. This value must fit within the hard limit inherited from the OS/service manager. It **does not automatically raise hard limits above what the system permits**.

For instance, giving workers 16,384 FDs with 8,192 connection slots leaves headroom for other descriptors, though exact sizing depends on sockets, logs, cache files, upstreams, and workload.

### Why is raising worker_connections without raising nofile useless?

Suppose:

```text
worker_connections = 8192
worker RLIMIT_NOFILE = 1024
```

Nginx hits the file descriptor ceiling long before exhausting connection slots. Logs show `Too many open files` or accept/connect errors. Raising `worker_connections` further will not fix the root cause.

**Rule:** connection slots must fit within file descriptor limits plus FD headroom; only then investigate kernel/network limits.

## 7. `RLIMIT_NOFILE`: soft limit and hard limit

Linux enforces two file descriptor limit levels:

- **Soft limit:** the active limit enforced on the process. A process can raise its soft limit up to its hard limit.
- **Hard limit:** the ceiling a process cannot raise on its own without appropriate privileges.

Check in your current shell:

```bash
ulimit -Sn
ulimit -Hn
ulimit -n
```

`ulimit` displays limits of **your shell and its child processes**. It is not necessarily the limit of an Nginx service started by systemd.

Check a running Nginx worker:

```bash
cat /proc/<WORKER_PID>/limits
```

Find the `Max open files` line to see the soft/hard limits of that exact worker. Replace `<WORKER_PID>` with the real worker PID.

### `worker_rlimit_nofile` does not replace the service manager

When Nginx runs as a systemd service, limits are granted when systemd spawns the service. A terminal showing `ulimit -n 65535` does not prove the Nginx service has that limit.

Verify all three:

1. Service manager limit.
2. `worker_rlimit_nofile` in Nginx config.
3. Actual worker limits after a proper restart/reload.

## 8. systemd `LimitNOFILE`: configuring the Nginx service properly

For Nginx managed by systemd, the service unit can configure file descriptor limits. The standard approach is creating an override rather than editing package-managed unit files directly.

Open an override:

```bash
sudo systemctl edit nginx
```

Add:

```ini
[Service]
LimitNOFILE=65535
```

Save the override, then run:

```bash
sudo systemctl daemon-reload
sudo systemctl restart nginx
```

**Why is a restart required?** Resource limits are inherited when a process is created. A normal Nginx reload does not respawn the master process with fresh limits. Restart the service per operational procedure and re-verify new workers.

Verify the service property:

```bash
systemctl show nginx -p LimitNOFILE
```

After restarting, locate worker PIDs and inspect:

```bash
ps -eo pid,ppid,cmd | grep '[n]ginx: worker process'
cat /proc/<WORKER_PID>/limits
```

### Distinguish from `/etc/security/limits.conf`

`/etc/security/limits.conf` typically applies via PAM login sessions. It **does not automatically apply to all systemd services**. Running `ulimit -n` in a terminal likewise does not alter a running Nginx service.

**Note:** `LimitNOFILE` must match host policy and kernel capacity. Never crank every service to massive numbers without checking total FDs, memory, and machine process counts.

## 9. System-wide file handle limit: `fs.file-max`

Even when individual workers still have FDs, Linux enforces a system-wide limit on file handles.

Check:

```bash
cat /proc/sys/fs/file-nr
cat /proc/sys/fs/file-max
sysctl fs.file-max
```

`/proc/sys/fs/file-nr` typically shows allocated file handles, allocated-but-unused handles, and the maximum limit (exact layout varies by kernel). `fs.file-max` is the system-wide ceiling.

Distinguish:

- `RLIMIT_NOFILE`: per-process limit.
- `fs.file-max`: kernel-wide file handle ceiling.
- `worker_connections`: connection slots for a single Nginx worker.

If only one worker hits `EMFILE`, raising system-wide `fs.file-max` may not help. If the host exhausts global file handles, raising `worker_rlimit_nofile` alone will not solve it either.

**Do not tune `fs.file-max` by guesswork.** First measure usage, locate any process holding excessive FDs, and check memory and host policy.

## 10. Listen backlog, accept queue, and SYN queue

A new TCP connection is not necessarily accepted by Nginx instantly. The kernel uses queues during connection setup:

```mermaid
flowchart LR
    C["Client SYN"]
    S["Kernel TCP stack"]
    Q1["SYN queue<br/>handshake incomplete"]
    Q2["Accept queue<br/>handshake complete"]
    N["Nginx accept()"]
    C --> S
    S --> Q1
    Q1 --> Q2
    Q2 --> N
```

Two easily confused limits:

- **SYN queue** holds connections mid-TCP handshake. On Linux, `net.ipv4.tcp_max_syn_backlog` is a related parameter.
- **Accept queue** holds connections that finished handshaking and await the application calling `accept()`. The `backlog` value on `listen` and kernel `net.core.somaxconn` govern it.

Nginx example:

```nginx
server {
    listen 443 ssl backlog=4096;
    server_name app.example.test;
}
```

`backlog=4096` requests an accept queue size for the listener within OS limits. The kernel may cap the effective value; you cannot assume an Nginx setting larger than `somaxconn` is honored unchanged.

Check:

```bash
sysctl net.core.somaxconn
sysctl net.ipv4.tcp_max_syn_backlog
ss -lnt
```

If the accept queue overflows, clients can experience connection delays or errors depending on kernel settings, retries, and TCP state. Larger backlogs absorb brief bursts, yet **do not raise sustained processing capacity** if Nginx workers cannot accept fast enough or upstreams are saturated.

### Distinguish backlog from worker_connections

- `backlog` is connections waiting to be accepted at the listener.
- `worker_connections` is connection slots a worker can manage.
- `RLIMIT_NOFILE` is the process file descriptor limit.

Raising `backlog` will not fix `worker_connections are not enough`. Raising `worker_connections` will not necessarily fix accept queue overflows. Read the right signals and metrics.

## 11. Ephemeral ports and outbound connections from Nginx to upstream

When Nginx opens a TCP connection to a backend, the OS usually picks a **temporary source port (ephemeral port)** unless a fixed source port is bound.

```text
Nginx: 10.0.0.5:ephemeral-port
       |
       | TCP connection
       v
Backend: 10.0.1.20:8080
```

A TCP connection is identified by its source/destination address/port tuple and protocol. With many concurrent connections from one source IP to one backend IP:port, available source ports and socket states can become a bottleneck.

Check the ephemeral port range:

```bash
sysctl net.ipv4.ip_local_port_range
```

When encountering:

```text
connect() failed (99: Cannot assign requested address) while connecting to upstream
```

inspect ephemeral port allocation, per-backend connection counts, source addresses, NAT, and socket states. This is **not** always the backend refusing connections.

### Upstream keepalive can reduce connection churn

```nginx
upstream app_pool {
    server 10.0.1.20:8080;
    server 10.0.1.21:8080;

    keepalive 64;
}

location /api/ {
    proxy_pass http://app_pool;
    proxy_http_version 1.1;
    proxy_set_header Connection "";
}
```

Upstream keepalive reuses idle connections, reducing constant TCP open/close churn. However, `keepalive 64` is the **per-worker** idle connection cache size, not a total active upstream cap. Actual sockets also depend on worker count and peers.

Keepalive cannot fix an overloaded backend or poorly sized connection pools. Measure active/idle sockets and backend capacity.

### TIME_WAIT does not mean an active Nginx connection

After a TCP connection closes, the kernel can hold `TIME_WAIT` state briefly to handle delayed segments and protect TCP correctness. Closed sockets in a process no longer consume worker FDs, so **`TIME_WAIT` does not count as an active Nginx connection slot**. Even so, huge `TIME_WAIT` counts reflect connection churn and can pressure ephemeral ports/network state.

Do not blindly toggle sysctls like `tcp_tw_reuse` or slash timeouts to "erase `TIME_WAIT`." First curb churn via proper keepalive, connection pooling, upstream design, and traffic analysis.

## 12. Conntrack and NAT: stateful network-layer limits

An Nginx machine may traverse firewalls/NATs running Linux netfilter connection tracking. Each flow is tracked in a **conntrack table**. If the table fills up, new connections can fail even while Nginx still has plenty of connection slots and FDs.

Check if your system uses conntrack:

```bash
sysctl net.netfilter.nf_conntrack_max
conntrack -S
```

Available tools/paths depend on kernel and installed packages. Not every Nginx host uses conntrack; never increase `nf_conntrack_max` without evidence the table is filling.

Conntrack is a **firewall/NAT path limit**, not an Nginx directive. If Nginx sits behind a cloud load balancer, NAT gateway, or container networking, the limit may sit in that infrastructure and require monitoring at that layer.

## 13. Memory and per-connection resources

A connection is more than an FD. It can require:

- Nginx connection/request structures.
- Read/write buffers and configured proxy buffers.
- TLS state, session, and handshake memory.
- Kernel socket buffers.
- Upstream state and module metadata.
- Memory for request bodies/temp files when buffering.
- Buffer/stream state for WebSocket, SSE, HTTP/2/gRPC.

There is no single fixed RAM number per Nginx connection. An idle keepalive connection may consume far less than a TLS connection processing a large body or long stream. Directives like `proxy_buffers`, `client_body_buffer_size`, TLS session caches, HTTP/2 streams, and modules all affect usage.

**Raising `worker_connections` without budgeting RAM lets the machine accept more sockets until it runs out of memory or swaps.** Capacity planning must measure worker RSS, container/cgroup memory, kernel socket memory, and response buffering under load.

### Container memory/FD limits

When running Nginx in containers, inspect:

- File descriptor limits granted to the process by the runtime/container.
- Container/cgroup memory limits.
- CPU quotas and actual allocated CPUs.
- Host kernel networking limits and NAT/conntrack paths.
- Actual worker count inside the container.

`worker_processes auto` may see host CPU counts rather than container quotas depending on runtime/kernel/version. Do not assume `auto` always chooses the optimal worker count; check process lists and live metrics.

## 14. Nginx limits and per-client limits: `limit_conn`

`worker_connections` and OS limits are **overall capacity limits**. To stop a single client/key from monopolizing connections, the HTTP module provides `limit_conn_zone` and `limit_conn`.

```nginx
# Inside http context:
limit_conn_zone $binary_remote_addr zone=per_ip:10m;

server {
    listen 8080;

    location / {
        limit_conn per_ip 20;
        proxy_pass http://app_pool;
    }
}
```

- `limit_conn_zone` declares a shared memory zone storing state by key.
- `$binary_remote_addr` keys by the client IP Nginx observes.
- `limit_conn per_ip 20` caps connections per key within the applicable location/server per module semantics.

**Important notes:**

- With HTTP/2 and HTTP/3, each concurrent request counts as a separate connection for `limit_conn`, even when multiplexed on one TCP/QUIC connection.
- Requests are counted after Nginx reads request headers; this module is not an L4 firewall blocking TCP handshakes.
- If multiple users sit behind NAT sharing an IP, per-IP limits affect the entire group.
- If Nginx sits behind an LB, configure Real IP/trusted proxies accurately before keying on client IP.
- `limit_conn` does not replace `worker_connections`, `RLIMIT_NOFILE`, or conntrack.

### `limit_req` differs from `limit_conn`

```nginx
# Inside http context:
limit_req_zone $binary_remote_addr zone=req_per_ip:10m rate=10r/s;

server {
    location /api/ {
        limit_req zone=req_per_ip burst=20 nodelay;
        proxy_pass http://app_pool;
    }
}
```

`limit_req` throttles **request rate by key**, typically via leaky bucket; `limit_conn` caps **concurrent requests/connections per HTTP module semantics**. A client can send few requests/second while holding many long-lived WebSockets; rate limits cannot replace connection limits there. Conversely, an HTTP/2 connection can fire bursts of rapid requests; connection limits alone are not rate limits.

Pick appropriate keys and weigh NAT, trusted proxies, IPv6, and client identity. Never key directly on `$http_x_forwarded_for` if clients can spoof the header.

## 15. Upstream `max_conns` is not a client connection limit

You can cap active connections per upstream peer:

```nginx
upstream app_pool {
    zone app_pool_zone 64k;
    least_conn;

    server 10.0.1.20:8080 max_conns=200;
    server 10.0.1.21:8080 max_conns=200;

    keepalive 32;
}
```

`max_conns` applies to **active upstream connections to a peer**, whereas `worker_connections` governs worker connection slots and `limit_conn` governs HTTP-layer keys.

| Directive | Target limited | Does not replace |
| --- | --- | --- |
| `worker_connections` | Total connection slots per worker | OS FD limits |
| `worker_rlimit_nofile` | Worker file descriptor limit | Nginx connection slots |
| `limit_conn` | Concurrent connections/requests per key at HTTP layer | TCP accept backlog |
| `limit_req` | Request rate per key | Long-lived connection caps |
| `max_conns` | Active connections to an upstream peer | Client socket capacity |
| `keepalive` | Cached idle upstream sockets per worker | Active connection cap |

When an upstream has a `zone`, active connection state and limits can be shared across workers in an instance; without a `zone`, limits apply per worker. Idle keepalive sockets can also cause total backend sockets to differ from `max_conns`.

**Do not set `max_conns=100` and assume Nginx serves at most 100 clients.** A client connection might not need an upstream or may hit another peer; conversely, many clients can share a bounded backend group.

## 16. Capacity estimation and coordinated configuration

Suppose an Nginx instance runs 4 workers with `worker_connections 8192`. An active proxied HTTP/1.1 exchange typically consumes one client socket and one upstream socket:

```text
4 workers × 8192 connection slots = 32,768 slots (theoretical)

Estimated client/upstream pairs:
32,768 / 2 = 16,384 pairs
```

Do not deploy production right at 16,384 without headroom. Subtract resources for listeners, client/upstream keepalives, files, health checks, WebSocket/SSE, HTTP/2 multiplexing, uneven worker load, and socket memory. This is an **estimate**, not a concurrent client guarantee.

Example configuration:

```nginx
# Main context:
worker_processes auto;
worker_rlimit_nofile 65535;

events {
    worker_connections 8192;
}

http {
    # Upstreams/servers included here.
}
```

These values are only a starting point for lab/capacity planning. `worker_rlimit_nofile` does not set systemd hard limits and does not guarantee the host grants enough file handles.

### systemd override

Open override:

```bash
sudo systemctl edit nginx
```

Add:

```ini
[Service]
LimitNOFILE=65535
```

After saving:

```bash
sudo systemctl daemon-reload
sudo systemctl restart nginx
systemctl show nginx -p LimitNOFILE
```

Resource limits are inherited at process creation, so restart the service per operational policy for new masters/workers to pick up new limits. Re-verify worker PIDs and `/proc/<WORKER_PID>/limits`. Running `ulimit -n` in a terminal does not update a running systemd service.

### Containers and CPU quotas

If a container is CPU-throttled, `worker_processes auto` may see a different CPU count than the container's quota. Verify live processes and allocated CPUs:

```bash
ps -eo pid,ppid,cmd | grep '[n]ginx: worker process'
nproc
```

`nproc` can be affected by CPU affinity/quotas. Do not add workers just to fix FD exhaustion; more processes can raise FD/memory overhead and resource contention.

## 17. Observing connections and file descriptors

### Inspecting workers and actual limits

```bash
ps -eo pid,ppid,cmd | grep '[n]ginx'
cat /proc/<WORKER_PID>/limits
```

Look for `Max open files` to verify soft/hard limits. Use an actual worker PID; the master PID does not reflect per-worker runtime state.

### Inspecting TCP sockets

```bash
ss -s
ss -tan state established
ss -lnt
ss -tan state time-wait
```

`ss -s` summarizes sockets; `ss -tan state established` lists established TCP sockets host-wide; `ss -lnt` shows listeners and related backlogs. Filter by port:

```bash
ss -tan '( sport = :443 or dport = :443 )'
```

These commands do not separate Nginx sockets from SSH/database/other app sockets unless filtered by process/port. `TIME_WAIT` no longer consumes an active worker FD, yet reflects churn and port/network pressure.

### Counting worker FDs

If `lsof` is available:

```bash
sudo lsof -p <WORKER_PID>
sudo ls -1 /proc/<WORKER_PID>/fd | wc -l
```

`/proc/<PID>/fd` holds symlinks to open descriptors. Sample counts across multiple points during load tests to capture peaks; a single snapshot can miss FD exhaustion spikes.

### Global file handles

```bash
cat /proc/sys/fs/file-nr
cat /proc/sys/fs/file-max
sysctl fs.file-max
```

`RLIMIT_NOFILE` is per-process, while `fs.file-max` is kernel-wide. If a worker hits `EMFILE`, raising global `fs.file-max` may not help.

## 18. `stub_status` and reading Active connections metrics

If the binary includes `ngx_http_stub_status_module`, expose an endpoint restricted to loopback:

```nginx
server {
    listen 127.0.0.1:8088;

    location = /nginx_status {
        stub_status;
        allow 127.0.0.1;
        deny all;
    }
}
```

Sample output:

```text
Active connections: 42
server accepts handled requests
 1000 1000 3500
Reading: 1 Writing: 5 Waiting: 36
```

- **Active connections:** active client connections per status module semantics.
- **Reading:** Nginx reading request headers.
- **Writing:** Nginx sending responses to clients.
- **Waiting:** idle client connections waiting for the next request, typically keepalive.
- **accepts/handled/requests:** cumulative counters as reported by the module.

`stub_status` is useful for client connection trends yet **is not a full per-upstream-peer metrics table** and does not replace FD/OS telemetry. Protect the status endpoint; never expose it publicly.

With HTTP/2, concurrent stream/request counts differ from client TCP connection counts. Read metrics according to their exact semantics rather than converting directly into user counts.

## 19. Diagnosing connection capacity failures

| Log / symptom | Layer possibly exhausted | Verification direction |
| --- | --- | --- |
| `worker_connections are not enough` | Worker connection slots | `worker_connections`, worker count, client + upstream sockets, idle keepalive |
| `accept4() failed (24: Too many open files)` | `EMFILE`: process FD limit | `/proc/PID/limits`, `worker_rlimit_nofile`, systemd `LimitNOFILE` |
| `open() ... failed (24: Too many open files)` | Worker FDs | FD count, cache/temp/log files, RLIMIT |
| `Too many open files in system` / `ENFILE` | Global file handles | `fs.file-nr`, `fs.file-max`, other processes |
| `connect() failed (99: Cannot assign requested address)` | Possibly ephemeral ports/source IP or network | `ip_local_port_range`, socket states, NAT, backend tuple |
| Slow client connects during bursts | Accept/SYN queue, CPU, or network | `somaxconn`, `tcp_max_syn_backlog`, `ListenOverflows`/`Drops` |
| Excessive `TIME_WAIT` | Connection churn | Keepalive, client behavior, upstream reuse |
| Requests reach Nginx yet upstream connects time out | Backend/network capacity | Backend listener/backlog, network latency, upstream FDs |
| High backend sockets despite small `max_conns` | Idle keepalive or worker/zone scope | Distinguish active/idle and shared zone |
| `stub_status` shows few Active yet high FDs | FDs are not solely client sockets | Upstream idle, static files, logs, cache/temp, modules |
| `limit_conn` returns 503 | HTTP-key concurrency cap | Key, NAT/Real IP, HTTP/2 semantics |
| Still failing after restart | New limit not applied or leak/churn persists | New PID, service limits, FD trend, error logs |

### Distinguishing EMFILE and ENFILE

- **EMFILE:** the process hit its own file descriptor limit, usually tied to `RLIMIT_NOFILE`.
- **ENFILE:** the system hit its global file handle limit.

Both can surface as "Too many open files," yet their fixes differ. Raising `fs.file-max` does not fix a worker hitting its soft limit; raising `worker_rlimit_nofile` does not fix a host out of global handles.

### Checking listen queue overflows

On Linux, if `nstat` is available:

```bash
nstat -az | grep -E 'ListenOverflows|ListenDrops|TCPReqQFull'
```

Exact counter names depend on kernel version. Increasing counters during load tests indicates pressure on accept/SYN queues; inspect backlog, accept rate, CPU, and network. Do not raise backlogs blindly while workers are already saturated.

## 20. Load testing: measure before raising limits

Generate load only on **staging or authorized test systems**, with controlled concurrency and duration.

### Test procedure

1. Record baseline: worker count, `worker_connections`, FD limits, sockets, CPU/RAM, and backend capacity.
2. Ramp concurrency gradually rather than launching tens of thousands of connections at once.
3. Test separately: HTTP/1.1 keepalive, HTTP/2 if enabled, static files, reverse proxy, and WebSocket/SSE if used.
4. Monitor per-worker FDs, socket states, error logs, CPU/RAM, accept queues, and upstream connections.
5. Record P50/P95/P99 latency, error rate, throughput, and completed requests.
6. Stop ramping if errors/latency cross thresholds or backend/infrastructure destabilizes.
7. Change one limit at a time and rerun the same workload to verify whether the change genuinely helped.

Example load tools against a lab endpoint you control:

```bash
wrk -t4 -c200 -d60s http://127.0.0.1:8080/

# Or:
hey -n 10000 -c 200 http://127.0.0.1:8080/
```

These tools may not be preinstalled; thread/concurrency/duration flags are examples, **not production recommendations**. Start low and monitor the backend as well.

### Results recording template

| Metric | Before change | After change | Question |
| --- | --- | --- | --- |
| Max FD / worker | Measure | Measure | Did it approach RLIMIT? |
| Active client connections | Measure | Measure | Did workers still have slots? |
| Upstream active/idle | Measure | Measure | Did connections pile up on backend? |
| `ListenOverflows`/`ListenDrops` | Measure | Measure | Did accept queue overflow? |
| CPU/RAM | Measure | Measure | Was headroom left? |
| P95/P99 latency | Measure | Measure | Did user experience improve? |
| 4xx/5xx/timeouts | Measure | Measure | Did error rate rise or drop? |
| Throughput | Measure | Measure | Did it rise while tail latency stayed healthy? |

Never fabricate metrics. Higher requests/second paired with spiking P99 or exhausted backend DB connections is not an overall win.

## 21. Common wrong ways to raise limits

- **Only raising `worker_connections`:** if `RLIMIT_NOFILE` is low, workers cannot use the extra slots; if backlog/ports/conntrack saturate, requests still fail.
- **Only running `ulimit -n` in a terminal:** Nginx started by systemd retains its service limits.
- **Raising `LimitNOFILE` while forgetting worker limits:** the service gets higher FDs yet Nginx worker config remains under-sized.
- **Raising `fs.file-max` when workers hit EMFILE:** changing the global cap does not fix a per-process limit.
- **Raising backlog to fix saturated workers:** bigger queues only delay timeouts if workers cannot accept/handle fast enough.
- **Disabling keepalive to cut socket counts:** increases TCP churn, handshakes, `TIME_WAIT`, and ephemeral port pressure.
- **Slashing timeouts to free slots:** severs legitimate requests, streams, and long tasks.
- **Blindly adding workers:** raises FD/memory overhead and context switching without guaranteeing higher throughput.

## 22. Self-check exercises and suggested answers

**Exercise 1 — Estimating slots.** Nginx has 4 workers, each with `worker_connections 4096`. Theoretical total connection slots?

*Hint:* 4 × 4096 = 16,384 slots, before accounting for other limits.

**Exercise 2 — Two-hop proxying.** Why can we not assert 16,384 slots means 16,384 concurrent proxied HTTP/1.1 clients?

*Hint:* A proxied exchange usually uses both a client socket and an upstream socket; listeners, idle keepalives, and other FDs also consume resources. Rough pair capacity starts around half, minus headroom.

**Exercise 3 — Low FDs.** `worker_connections 8192`, yet `/proc/PID/limits` shows `Max open files` is only 1024. Which layer runs out first?

*Hint:* The FD limit exhausts before connection slots; raising `worker_connections` does not help.

**Exercise 4 — EMFILE/ENFILE.** A worker reports `EMFILE`. Should you immediately raise `fs.file-max`?

*Hint:* No. `EMFILE` is per-process; inspect `RLIMIT_NOFILE`, systemd `LimitNOFILE`, and `worker_rlimit_nofile`.

**Exercise 5 — HTTP/2.** One TCP connection carries 30 HTTP/2 streams. Can we say Nginx used 30 client TCP sockets?

*Hint:* No. Multiple streams multiplex over one TCP connection; upstream requests may still open separate sockets.

**Exercise 6 — WebSocket.** Why can many idle WebSockets exhaust worker connection slots even while CPU stays low?

*Hint:* Tunnels hold both client sockets and typically upstream sockets for the connection's lifetime.

**Exercise 7 — TIME_WAIT.** There are 20,000 `TIME_WAIT` sockets. Are 20,000 FDs still open inside workers?

*Hint:* No. The process closed the sockets while the kernel retains TCP state; this can indicate churn/port pressure.

**Exercise 8 — Backlog.** `listen backlog=8192` while `net.core.somaxconn=512`. Is the effective accept queue guaranteed to be 8192?

*Hint:* No. The kernel can cap backlog at `somaxconn`.

**Exercise 9 — Ephemeral ports.** Nginx logs `Cannot assign requested address` while opening many connections to the same backend. What should you inspect?

*Hint:* Ephemeral port range, source IPs, tuple reuse, `TIME_WAIT`, NAT, and per-peer connection counts.

**Exercise 10 — limit_conn and limit_req.** An API gets 100 short requests/second over just 1 TCP keepalive connection. Which directive controls request rate?

*Hint:* `limit_req` by key/rate; `limit_conn` does not replace rate limiting.

**Exercise 11 — max_conns.** Does `max_conns=100` mean Nginx accepts at most 100 clients?

*Hint:* No. It caps active upstream connections to a peer per module/zone/worker scope.

**Exercise 12 — systemd.** `ulimit -n 65535` is set in the terminal, yet the Nginx service still reports low FDs. Why?

*Hint:* Terminal limits do not propagate to services already spawned by systemd; check `LimitNOFILE` and worker PIDs.

**Exercise 13 — conntrack.** Workers still have slots/FDs, yet a host behind NAT cannot open new flows. Which layer may be exhausted?

*Hint:* The conntrack table or network-layer NAT resources, if netfilter tracking is active.

**Exercise 14 — memory.** Is raising `worker_connections` from 4096 to 65535 guaranteed safe if the host has plenty of FDs?

*Hint:* No. Measure memory, TLS state, socket buffers, proxy buffers, and cgroup limits.

**Exercise 15 — diagnostics.** Logs show `worker_connections are not enough` while FDs remain far below RLIMIT. What should you inspect?

*Hint:* Per-worker connection slots, client + upstream sockets, idle keepalives, WebSocket/SSE, and uneven load across workers.

## 23. Deployment checklist and summary

- [ ] Verify actual worker count, CPU/quotas, and `worker_connections`.
- [ ] Estimate both client and upstream connections; leave headroom for listeners, keepalives, files, and other sockets.
- [ ] Distinguish TCP connections, HTTP requests, HTTP/2 streams, WebSocket, and SSE.
- [ ] Set `worker_rlimit_nofile` to match connection slots plus FD headroom.
- [ ] Check soft/hard `RLIMIT_NOFILE` of **actual running workers**.
- [ ] For systemd, configure `LimitNOFILE` and restart the service so new process limits take effect.
- [ ] Check `fs.file-max` if global file handles show signs of exhaustion.
- [ ] Check `listen backlog`, `net.core.somaxconn`, and `tcp_max_syn_backlog` on listen queue overflows.
- [ ] Check `ip_local_port_range`, socket states, and NAT when upstreams report address assignment failures.
- [ ] Inspect conntrack only if the network path actually uses netfilter state tracking.
- [ ] Distinguish `limit_conn`, `limit_req`, and upstream `max_conns`.
- [ ] Monitor memory, CPU, FDs, socket states, latency, and backend capacity.
- [ ] Run controlled load tests on staging; change one limit at a time.
- [ ] Review error logs/metrics after reloads and keep rollback ready if errors/latency spike.

**Summary:** Nginx's concurrent connection capacity is not governed by a single parameter. `worker_connections` sets connection slots per worker; `RLIMIT_NOFILE` caps file descriptors; the kernel also enforces global file handles, TCP backlogs, ephemeral ports, conntrack, and memory/socket resources. Reverse proxies typically consume both client and upstream connections, while HTTP/2 multiplexing and WebSocket/SSE complicate the request-to-socket relationship.

The right approach is **measuring at the right layer before raising limits**: inspect workers, FDs, socket states, listen queues, source ports, and backends; configure Nginx together with the service manager/OS under a capacity plan with headroom; then load test with realistic traffic. Raising one limit without checking the next layer only shifts the bottleneck elsewhere.

### References

- [NGINX — Core module](https://nginx.org/en/docs/ngx_core_module.html): `worker_processes`, `worker_rlimit_nofile`, and `worker_connections`.
- [NGINX — HTTP limit_conn module](https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html): per-key limits and HTTP/2/3 semantics.
- [NGINX — HTTP upstream module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): `keepalive` and `max_conns`.
- [Linux man-pages — getrlimit(2)](https://man7.org/linux/man-pages/man2/getrlimit.2.html): soft/hard resource limits, `RLIMIT_NOFILE`.
- [Linux kernel documentation — IP sysctl](https://docs.kernel.org/networking/ip-sysctl.html): TCP backlog and network sysctls.
- [systemd.exec — resource limits](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html): `LimitNOFILE` and service process limits.
- [Linux man-pages — listen(2)](https://man7.org/linux/man-pages/man2/listen.2.html): listening socket backlog.
