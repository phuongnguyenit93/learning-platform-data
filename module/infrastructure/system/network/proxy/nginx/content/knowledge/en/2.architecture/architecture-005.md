# How Workers Use CPU, Memory, Sockets, and File Descriptors

## 1. Why Understand Nginx Worker Resources?

In a web system, Nginx can serve static files, act as a reverse proxy in front of applications, distribute requests across backends, terminate TLS/HTTPS, and handle WebSocket or gRPC. To configure and troubleshoot accurately, we need to know which resources a **worker process** consumes when accepting and processing connections.

Nginx stands out for its **event-driven** architecture. Instead of spawning a separate process or thread per client, a worker monitors many network connections inside a single event loop. This design typically reduces scheduling overhead under high concurrency, especially for network I/O workloads.

However, "no thread per request" **does not mean** connections consume no resources. Every TCP connection, in-flight request, buffer, and open file still consumes CPU, memory, sockets, or **file descriptors (FDs)**. Any of these limits can bottleneck Nginx even while the backend remains healthy.

**Learning Objectives**

After this lesson, you will be able to:

1. Describe how the master process and worker processes coordinate while Nginx runs.
2. Explain how the event loop allows one worker to serve many connections.
3. Distinguish CPU time, process memory, kernel memory, sockets, and file descriptors.
4. Roughly estimate connection limits when Nginx acts as a reverse proxy and load balancer.
5. Read configurations involving `worker_processes`, `worker_connections`, `worker_rlimit_nofile`, and `upstream keepalive`.
6. Check symptoms of FD exhaustion, memory pressure, high CPU, and excess connections using Linux tools.

## 2. Master Process, Worker Processes, and Request Path

A typical Nginx deployment consists of **one master process** and **multiple worker processes**. Depending on enabled features, helper processes for caching or other functions may also exist.

```text
                       Operating System
                               │
                         Nginx master
                   reads config, manages workers
                               │
                ┌──────────────┼──────────────┐
                ▼              ▼              ▼
             Worker 1       Worker 2       Worker 3
                │              │              │
              Event          Event          Event
              loop           loop           loop
                │              │              │
                └──────────┬───┴──────────────┘
                           │
                    Listen TCP :443
                           ▲
                           │
                        Clients
                           │
              ┌────────────┴────────────┐
              ▼                         ▼
        Static content            HTTP upstream
                                  ├── Backend A
                                  └── Backend B
```

The diagram shows logical relationships; it does not mean workers take turns processing fragments of the **same** request.

The **master process** is primarily responsible for startup, reading and validating configuration at initialization, managing workers, and receiving reload/shutdown signals. It normally does not run the client HTTP request loop. In common setups, the master creates listening sockets and workers inherit access to them. With options such as `reuseport`, each worker can have its own listening socket.

A **worker process** directly accepts connections reported ready by the OS, reads data, parses HTTP, applies `server`/`location`, serves resources or forwards to backends, and sends responses. Each worker is an **operating system process** with its own address space and resource limits.

Normally, inside an Nginx worker, the main event loop runs on a single execution thread; thus a worker processes events sequentially and does not execute CPU code for all connections simultaneously. Nginx can still use **thread pools for certain I/O tasks** when compiled and configured appropriately, so avoid absolutist claims that Nginx "never uses threads."

### Short Lifecycle of a Reverse Proxy Request

```text
Client                   Nginx worker                         Backend
  │                           │                                  │
  │ TCP connect               │                                  │
  ├──────────────────────────>│ accept()                         │
  │                           │ [client FD created]              │
  │ GET /api/orders           │                                  │
  ├──────────────────────────>│ read request, select location    │
  │                           │                                  │
  │                           │ TCP connect / reuse keepalive    │
  │                           ├─────────────────────────────────>│
  │                           │ [upstream FD in use]             │
  │                           │ GET /api/orders                  │
  │                           ├─────────────────────────────────>│
  │                           │<─────────────────────────────────┤
  │<──────────────────────────┤ forward response                 │
  │                           │                                  │
  │ may keepalive             │ return upstream FD to pool       │
  │ or close connection       │ or close; continue event loop    │
```

While the proxy exchanges data with a backend, Nginx typically has **at least two network connections involved**: client–Nginx and Nginx–backend. Each open TCP socket corresponds to an FD **inside the owning process**. For static pages, Nginx may open an additional FD for the content file. For HTTPS, the TLS session consumes extra CPU/memory resources but does not inherently create an extra TCP socket solely due to encryption.

## 3. How Do Workers Use CPU?

### 3.1. Event Loop vs. One-Thread-Per-Connection

On Linux, Nginx commonly uses an I/O readiness notification mechanism like `epoll`; on other operating systems it may use an equivalent such as `kqueue` on FreeBSD. Workers register interest in read/write events and act when the OS indicates a socket can make progress.

The pseudocode below illustrates the concept, **not Nginx's actual source code or exact execution order**:

```text
while (worker_is_running) {
    events = wait_for_ready_io_events();

    for (event in events) {
        if (listen_socket_ready)   accept_new_connections();
        if (client_has_data)       read_and_process_request();
        if (upstream_ready)        read_or_write_with_backend();
        if (client_writable)       send_more_response();
    }

    handle_timers_and_related_work();
}
```

When a worker waits for a backend response over a **non-blocking** socket, it does not sit idle waiting solely on that backend; it processes other ready sockets. Hence thousands of connections can be managed by one worker without thousands of application threads.

Still, CPU processing takes real time. A CPU-heavy operation or a blocking call not offloaded to a suitable mechanism can slow down all other connections in that worker.

### 3.2. Operations That Consume CPU

| Nginx Task | Typical CPU Impact |
|---|---|
| HTTP parsing, `server`/`location` selection, header processing | Per-request cost; complex regexes can increase CPU |
| TLS handshakes, HTTPS encryption/decryption | Raises CPU during high TLS session creation or heavy encrypted throughput |
| `gzip` compression and content filters | Trades CPU cycles for lower bandwidth |
| Access control, rate limiting, logging | Adds work along the request path |
| Reverse proxy read/write | CPU for event handling, buffer copies, and protocol work; also depends on I/O |
| Serving large files with `sendfile` | Can reduce user-space copies; still uses kernel, memory, and network resources |

**Nginx does not burn CPU on behalf of a slow backend in the same way it burns CPU on its own tasks.** If the backend application takes 2 seconds to run a query, Nginx mostly holds request state and waits for I/O; backend CPU must be measured separately.

### 3.3. Choosing Worker Count

In the main context of `nginx.conf`:

```nginx
worker_processes auto;
```

The `auto` setting lets Nginx choose worker count based on the number of processors visible to the system. Multiple workers allow the OS to schedule them across CPU cores, but:

- **One worker does not mean one permanently dedicated CPU core.** The OS can migrate workers across cores unless affinity is configured.
- **More workers do not automatically increase throughput.** Performance also depends on actual allocated CPU, cgroup/container limits, workload, shared locks, disk, backends, and network connections.
- If running inside a container with a CPU quota lower than visible host CPUs, check the quota and benchmark empirically rather than relying blindly on `auto`.
- `worker_cpu_affinity` can pin workers to CPUs where appropriate, but it is an advanced tuning option not needed by default everywhere.

For lightly loaded reverse proxies, worker count often matters less than **backend connectivity and buffer/FD settings**. Under heavy TLS, compression, or high requests/sec, worker CPU can become a clear bottleneck.

## 4. How Do Workers Use Memory?

The question "how much RAM does one Nginx connection take?" has no single fixed answer. Cost varies by protocol, state, header/body sizes, buffer settings, caching, TLS, modules, and active requests.

### 4.1. Four Memory Consumers Easily Confused

| Area | What It Holds | Key Point to Remember |
|---|---|---|
| **Worker private memory** | Connection/request objects, parser structs, proxy buffers, TLS state, and module data | Different workers have separate private memory; per-worker load can differ |
| **Nginx shared memory zones** | State shared across workers, e.g., rate-limit zones, cache metadata/stats | Multiple workers map the same region; do not multiply the shared zone size by worker count |
| **Kernel memory** | Sockets and TCP buffers, connection state, OS structures | Nginx RSS alone does not reveal total networking memory cost |
| **OS page cache / disk storage** | Cached file data, disk cache entries, temporary files | File caching does not mean all content lives inside worker heap RAM |

For example, `proxy_cache_path` uses **disk cache** for responses while `keys_zone` stores **cache metadata in shared memory**. These are two separate resources. Likewise, `open_file_cache` caches file metadata and can keep FDs open; it does not cache entire file contents in worker heap.

When inspecting `ps` or `top`, **RSS** across workers can double-count shared pages. For accurate physical memory analysis, examine shared breakdowns or PSS/`smaps_rollup` if supported by the OS; simply summing RSS across all workers can overcount memory.

### 4.2. Buffers When Nginx Acts as a Reverse Proxy

Nginx does not necessarily flush every upstream byte immediately to the client. With `proxy_buffering on`, Nginx reads upstream responses into buffers, sends them at the client's pace, or spills to temporary files when responses are large and allowed by config.

Example:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;

    proxy_buffering on;
    proxy_buffer_size 16k;
    proxy_buffers 8 16k;
}
```

In this example, the configuration allows one initial 16 KiB buffer and up to eight additional 16 KiB buffers via `proxy_buffers`: total **configured** capacity is 16 + 8 × 16 = **144 KiB** for those response buffers, excluding request structs and other overhead. Nginx allocates and uses them as needed; 144 KiB is **not** a fixed RAM block permanently reserved by every client.

If 2,000 concurrent responses happened to fill all those buffers at once, this buffer portion alone would be roughly:

\[
2\,000 \times 144\ \mathrm{KiB}
= 288\,000\ \mathrm{KiB}
\approx 281{,}25\ \mathrm{MiB}.
\]

This is an **illustrative scenario** showing how concurrency multiplies buffer usage, not an exact memory prediction formula for arbitrary Nginx setups. Other buffers, TLS state, caches, idle connections, and kernel memory must still be accounted for separately.

### 4.3. Scenarios That Alter Memory Usage

- **Client keepalive:** retains connection state and socket while temporarily idle; saves handshake CPU at the cost of idle connection resources.
- **Upstream keepalive:** retains backend connections for reuse; reduces connect cost while holding FDs and associated memory.
- **WebSocket:** long-lived connections requiring state and two sockets to be maintained over long durations.
- **HTTP/2 / gRPC:** multiple requests/streams share one client TCP connection, yet each active stream can still allocate processing state, buffers, and upstream connections as proxied.
- **HTTPS:** adds TLS state, encryption, and buffers; session/connection reuse reduces handshake cost.
- **Large uploads:** bodies do not have to remain entirely in RAM; Nginx can write to temporary directories based on size and `client_body_buffer_size`/`client_body_temp_path`.
- **Caching:** metadata/cache zones, disk cache files, and OS page cache must be tracked separately.

Thus, when RAM climbs, ask **how many connections are open**, **how many requests are actively processing**, **how much buffer each request holds**, and **how much memory belongs to the kernel or shared memory**.

## 5. Sockets and File Descriptors: Relationship and Lifecycle

### 5.1. What Is a Socket? What Is an FD?

A **socket** is a communication endpoint a process uses for network I/O. A TCP socket represents connection operations; a Unix-domain socket supports inter-process communication on the same host.

A **file descriptor (FD)** is a small integer that **a single process** uses to reference an open I/O resource: sockets, files, pipes, event polling objects, and other kernel resources. The same FD number like `7` can refer to completely different resources in two separate workers.

In other words:

- A socket is **a type of I/O resource**.
- An FD is the **per-process handle** referencing that I/O resource.
- An open network connection usually holds one socket FD on the Nginx side.
- **Not every FD is a socket.** FDs are also used for static files, log files, cache/temp files, pipes, and internal resources.
- FD limits apply **per process**; they are not a single global pool divided among all workers.

### 5.2. Common FDs Held by a Worker

| FD Type | When Does It Appear? | Notes |
|---|---|---|
| **Listening socket** | Nginx listens on `:80`, `:443`, or other ports | May be inherited/shared by workers; with `reuseport`, each worker can have its own socket |
| **Client socket** | Client TCP connection accepted via `accept()` | Remains open for the connection lifetime, including idle keepalive |
| **Upstream socket** | Reverse proxy connects to HTTP, TCP, or Unix-socket backend | Adds FDs when requests hit backends; connection pools hold idle sockets |
| **Static file** | Nginx reads HTML, CSS, images, or downloads | May close after serving or stay cached via FD cache if configured |
| **Log file** | Writing access/error logs | FDs can stay open long-term across processes per OS semantics |
| **Temp / cache file** | Buffering request/response bodies to disk, proxy cache | High load can increase FD and disk I/O pressure |
| **Event / IPC** | Epoll, pipes, or inter-process control channels | Also counts against the worker's FD budget |

Separate **TCP connections** from **HTTP requests**. One keepalive connection can serve many sequential requests. One HTTP/2 connection can serve many concurrent streams. Therefore **requests/sec, active requests, sockets, and FDs are not four names for the same metric**.

### 5.3. How Each Traffic Type Uses Sockets

```text
A. Nginx serving static files:
Client TCP ──[1 socket FD at Nginx]──> Worker ──[may open file FD]──> File

B. Nginx as HTTP/1.1 reverse proxy:
Client TCP ──[client FD]──> Worker ──[upstream FD]──> Backend TCP

C. WebSocket after upgrade:
Client TCP ══[long-lived FD]══ Worker ══[long-lived FD]══ Backend TCP

D. HTTP/2 from client:
1 client TCP FD ──> Worker ──> multiple concurrent requests/streams,
                               may need multiple upstream FDs
```

In case B, a single request typically involves two TCP connections at Nginx while forwarding. This explains why `worker_connections = 4096` **does not mean** one worker handles 4,096 concurrently active reverse-proxy clients.

## 6. Three Groups of Limits to Distinguish

### 6.1. `worker_processes`: Process Count

```nginx
worker_processes auto;
```

This directive sets how many workers process traffic. It affects CPU utilization, the number of event loops, and the number of **per-process** resource budgets. It does not directly set requests/second.

### 6.2. `worker_connections`: Connections Managed by Each Worker

Inside the `events` block:

```nginx
events {
    worker_connections 4096;
}
```

`worker_connections` limits how many concurrent connections a worker can open/manage under Nginx's connection model. In a reverse proxy, this **includes backend connections**, not just client connections. Other FDs like files and logs still consume the OS FD limit.

Rough formula:

\[
C_{\text{total, theoretical}} = W \times C_{\text{worker}}
\]

Where `W` is the number of workers and `C_worker` is `worker_connections`. This describes **theoretical maximum configured connection slots**, not the number of HTTP clients successfully served.

For example, 4 workers × 4096 slots = **16,384 connection slots**. If all active requests are HTTP/1.1 reverse-proxy requests with one client socket and one upstream socket per request, an initial idealized estimate is about **8,192 concurrently proxied requests**. Actual capacity can be much lower due to idle keepalive, other connections, auxiliary FDs, OS limits, memory, CPU, ephemeral source ports, backend limits, and uneven worker load.

With HTTP/2, many requests can share one client TCP socket, so the naive divide-by-two rule does not apply mechanically. With long-lived WebSockets, requests/sec may be low while many connection slots remain occupied.

### 6.3. `RLIMIT_NOFILE`: Total Open FDs Permitted for a Process

Even if `worker_connections` permits many connections, a worker cannot open unlimited FDs. Linux enforces soft/hard limits on open FDs per process, commonly called the **nofile limit** or `RLIMIT_NOFILE`.

Nginx provides a directive in the main context:

```nginx
worker_rlimit_nofile 16384;
```

This requests adjusting the FD limit of **worker processes**. You must still verify permissions, hard limits, and limits set by the service manager or system. For instance, if Nginx runs under systemd, the unit's `LimitNOFILE` setting also matters. Declaring `worker_rlimit_nofile` does not guarantee all OS limits and privileges permit that value.

Other related limits:

- **Listen backlog:** connections waiting for the application to `accept()`, distinct from sockets already accepted by workers.
- **Kernel/TCP socket memory:** many connections consume kernel RAM even if workers do not hold bodies in user space.
- **Connection tracking, ephemeral port limits, firewall/NAT:** especially critical when Nginx opens many **outbound** connections to backends.
- **Backend limits:** backends only accept so many connections, causing errors even when Nginx still has FDs available.

Do not blindly raise `worker_connections` when seeing "overload" errors. Identify **which limit was actually hit**.

## 7. Illustrative Resource Configuration for a Reverse Proxy

Here is a minimal `nginx.conf` example to learn the key parameters. Assume two real HTTP backends are running at `127.0.0.1:9001` and `127.0.0.1:9002` on the same host. Port `8080` over HTTP is used so TLS certificates or privileged port binding are unnecessary in the lab.

```nginx
# Main context
worker_processes auto;
worker_rlimit_nofile 16384;

events {
    worker_connections 4096;
}

http {
    upstream app_pool {
        server 127.0.0.1:9001;
        server 127.0.0.1:9002;

        # Number of IDLE upstream connections cached per worker.
        # Not a limit on total backend connections.
        keepalive 32;
    }

    server {
        listen 8080;
        server_name localhost;

        # How long to keep an idle client HTTP connection open.
        keepalive_timeout 15s;

        location / {
            proxy_pass http://app_pool;

            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_connect_timeout 3s;
            proxy_read_timeout 30s;

            proxy_buffering on;
            proxy_buffer_size 16k;
            proxy_buffers 8 16k;
        }
    }
}
```

Configuration must be placed at the proper level; different distributions organize `include` files differently. When modifying a live Nginx setup, merge directives into existing contexts rather than nesting a second `http` block.

Reading the config from a resource perspective:

- `worker_processes auto`: spawns workers based on CPUs detected by Nginx.
- `worker_rlimit_nofile 16384`: sets the desired nofile limit per worker, subject to actual OS limits.
- `worker_connections 4096`: each worker's connection-slot budget.
- `upstream keepalive 32`: **each worker** retains up to 32 **idle upstream connections in this upstream's cache**; does not cap active upstream connections at 32.
- `keepalive_timeout 15s`: shortens how long idle client sockets remain held, at the trade-off of more frequent reconnects.
- `proxy_buffers` and `proxy_buffer_size`: determine memory potentially allocated for buffering in-flight responses.
- `proxy_connect_timeout` and `proxy_read_timeout`: bound wait times in distinct phases; neither limits total end-to-end duration of a streaming response.

**Do not interpret `keepalive 32` as "32 connections per server" or "at most 32 clients."** It is the number of **idle upstream connections cached for reuse per worker for that upstream group**. Actual open connections also include active ones and can exceed this cache size.

To test on a Linux host with Nginx and suitable backends:

```bash
sudo nginx -t
sudo nginx -s reload

curl -i -H 'Host: localhost' http://127.0.0.1:8080/
```

Reload only after `nginx -t` succeeds. If backends are not running, the config can be valid while requests return `502 Bad Gateway`; that is a backend connectivity issue, not a syntax error.

## 8. Monitoring CPU, Memory, Sockets, and FDs on Linux

When diagnosing, measure all four resource groups **together**, then cross-check with access logs, error logs, and backend health.

### 8.1. Identifying Nginx Processes

```bash
ps -eo pid,ppid,%cpu,rss,comm,args | grep '[n]ginx'
```

Output normally shows one master process and multiple workers. Key columns:

- `PID`: process ID used to check per-process FD limits.
- `PPID`: parent-child relationship confirming workers belong to the master.
- `%CPU`: CPU percentage used by the process over the command's sampling interval.
- `RSS`: physical memory mapped into the process, which may include shared memory regions.

If workers show widely different CPU usage, traffic distribution may be uneven, or long-lived connections may be concentrated on a few workers; check connection counts and workload type.

### 8.2. Checking FD Limits and Open FDs

First find an actual **worker** PID and replace `12345` in the commands below:

```bash
cat /proc/12345/limits
ls -1 /proc/12345/fd | wc -l
ls -l /proc/12345/fd | head -30
```

In `/proc/12345/limits`, find the `Max open files` line to see the soft and hard limits currently applied **to that specific worker**. Counting `/proc/12345/fd` shows the approximate FD count at the time of measurement, including sockets, files, and other FD types; it is an instantaneous snapshot, not the number of running requests.

If Nginx runs under systemd, check the unit's effective setting:

```bash
systemctl show nginx -p LimitNOFILE
```

Running `ulimit -n` in your shell only shows **that shell's** limit, not proof that a systemd-started worker shares the same limit. On some installations, the service unit name may differ from `nginx`.

### 8.3. Inspecting Listening Sockets and Network Connections

```bash
sudo ss -ltnp
sudo ss -tanp | grep ':8080'
```

`ss -ltnp` lists listening TCP sockets, verifying whether Nginx bound properly to `:8080` or `:443`. `ss -tanp` lists TCP states and owning processes when run with sufficient privileges; with backends on `127.0.0.1:9001`, `9002`, you can filter by those ports to observe upstream connections. `lsof -p 12345` (if installed) also helps classify a worker's FDs.

**Note:** TCP states such as `TIME_WAIT` exist at the kernel level after the process has closed the socket; do not assume every `TIME_WAIT` line represents an open FD inside a worker.

### 8.4. Combining Logs with Resource Metrics

In `http`, define a log format for reverse proxy analysis:

```nginx
log_format upstream_timing
    '$remote_addr "$request" $status '
    'rt=$request_time '
    'ua=$upstream_addr '
    'us=$upstream_status '
    'urt=$upstream_response_time';
```

Then configure `access_log` using this format in `server`, e.g.:

```nginx
access_log /var/log/nginx/access.log upstream_timing;
```

Log paths depend on the installation and process write permissions. Key variables:

- `$request_time`: request processing duration at Nginx as defined by the log module.
- `$upstream_addr`: backend address contacted.
- `$upstream_status`: status code returned by the upstream or corresponding state.
- `$upstream_response_time`: upstream response duration; may contain multiple values if Nginx tried multiple upstreams.

Timing logs help separate slow backend responses from busy workers or slow client connections, though OS metrics and timestamps should still be cross-checked before concluding.

## 9. Real-World Scenario: Choosing Parameters and Finding Bottlenecks

Suppose a `NETWORK_PROXY_NGINX` service runs four workers, each with `worker_connections 4096`. Nginx sits in front of two APIs, accepts HTTPS from clients, and maintains upstream keepalive. During a traffic spike, some requests return `502`/`504`.

If you just multiply `4 × 4096 = 16384` and claim the system handles 16,384 concurrent users, you have overlooked multiple resource layers.

### Step 1: Identify Connection Types

- Normal proxied HTTP/1.1 requests typically need both a client FD and an upstream FD.
- Idle client connections can still hold client FDs.
- Upstream pools hold idle sockets for reuse.
- Long-lived WebSockets retain both client and upstream sockets.
- One HTTP/2 connection can carry many requests/streams; count active streams and per-request resources too.

### Step 2: Check Actual Worker FD Budget

If `/proc/PID/limits` shows a lower file limit than expected, workers can run out of FDs **before** reaching `worker_connections`. In the error log, messages like `Too many open files` or `accept()`/`socket()`/`open()` failures with `EMFILE` point to per-process FD limits.

Conversely, `worker_connections are not enough` points to the worker's connection-slot limit; raising `nofile` **alone** will not raise this configuration cap.

### Step 3: Compare CPU and Memory Against Traffic

If worker CPU nears saturation during TLS handshakes or heavy gzip, raising FD limits adds zero CPU capacity. If RSS/PSS or system memory grows with concurrent proxied responses, review buffer sizes, large responses, connection counts, and temporary file usage.

### Step 4: Verify Backends and Network

If backends refuse new connections, reset them, time out, or respond slowly, Nginx will report errors even when workers still have plenty of resources. Check upstream logs, queued/open connections to backends, and backend CPU/RAM/pools before making sweeping proxy config changes.

### Quick Diagnostic Table

| Symptom | Signal to Look For | Investigation Direction |
|---|---|---|
| `Too many open files` or `EMFILE` | Open FDs near worker soft limit | `/proc/PID/limits`, `/proc/PID/fd`, service nofile, connection/file caches |
| `worker_connections are not enough` | Worker hit connection-slot limit | Client and upstream connections, keepalive, WebSocket, worker count, `events` |
| High worker CPU, rising latency | High %CPU; heavy TLS/gzip/regex/logging | CPU quota, request types, TLS, compression, traffic pattern |
| RAM rises with load | RSS/PSS, shared memory, socket memory, buffers | `proxy_buffering`, upload bodies, TLS, cache, concurrency |
| Many `502`s | Upstream refused/dropped connections or protocol mismatch | Backends, `proxy_pass`, ports, sockets, error log |
| Many `504`s | Waiting too long on upstream | Backend latency, queues, timeouts, network |
| Latency grows with many slow clients | Many client sockets / response buffers | Client keepalive, network speeds, buffers, timeouts, concurrency limits |
| Uneven load across workers | Clear CPU/FD skew across PIDs | Accept distribution, long-lived connections, affinity, reuseport, workload |

The symptoms in this table are **investigation leads**, not definitive conclusions from a single log line.

## 10. Common Misconceptions

**"Nginx has 4 workers on a 4-CPU host, so each worker owns one core."** No. Workers are OS processes; the OS schedules them unless CPU affinity is configured. Container CPU quotas can also make visible CPU count differ from allocated capacity.

**"Nginx is event-driven, so 100,000 connections require no RAM."** No. Workers, kernel sockets, TLS, and buffers all require memory. The more long-lived connections you hold, the more carefully memory and FDs must be measured.

**"`worker_connections 4096` means 4096 requests/sec."** No. It is a per-worker concurrent connection limit, completely distinct from requests/sec throughput.

**"Increasing `worker_connections` is enough to handle more clients."** No. `nofile`, RAM, CPU, backend, and network limits can all be hit first. Nginx also holds upstream connections when proxying.

**"Configuring `keepalive 32` caps backend connections at 32 total."** No. It sets the number of **idle upstream connections cached per worker** in that upstream group; active busy connections are not capped by this number.

**"One TCP socket equals one HTTP request."** No. Keepalive serves multiple sequential requests; HTTP/2 runs multiple concurrent streams on one TCP connection.

**"All proxy-related RAM sits inside worker RSS."** No. Kernel socket buffers, page cache, shared memory, and disk caches must be accounted for separately; RSS can also double-count shared memory.

**"Nginx returning `502` definitely means FD exhaustion."** No. Stopped backends, early connection closes, protocol mismatches, and other upstream issues also produce `502`. Check the error log and backend health.

## 11. Lab Exercise and Self-Check Questions

### Lab Exercise: Observe Changes as Connection Count Rises

**Prerequisites:** use a test machine with Nginx and at least one running HTTP backend. Avoid running heavy load tests directly on production.

1. Configure Nginx as a reverse proxy to the backend using `worker_processes auto` and `worker_connections 1024` (or a value appropriate for the test host).
2. Record worker PIDs, `Max open files` limit, and open FD count before load.
3. Generate multiple keepalive HTTP requests or run a load tool with a well-defined client concurrency; simultaneously observe `ss`, CPU, RSS, and FD counts for several workers.
4. Switch to a long-lived connection scenario (such as WebSocket if supported by the backend); compare open connection counts with requests/second.
5. Test an endpoint returning large responses to observe proxy buffering and I/O impact; compare memory against concurrent requests.
6. Collect error logs and metrics, then explain the bottleneck using **configuration + measurements**, not `worker_connections` alone.

This is an observational exercise; there is no requirement for every test host to hit a fixed requests/second target.

### Check Questions

**Question 1.** With `worker_processes 2` and `worker_connections 1024`, can we guarantee Nginx serves 2048 concurrently active reverse-proxy clients?

**Answer:** No. 2048 is the theoretical total connection slots, whereas each proxied request normally uses both a client and an upstream connection, plus other FDs/limits apply.

**Question 2.** Does a request for a static image file need an upstream socket?

**Answer:** No, if Nginx reads and returns the file directly. It uses a client socket and may open a file FD; no network connection to a backend is needed.

**Question 3.** Why can holding 5,000 WebSocket connections be heavier than 5,000 fast-completing HTTP requests?

**Answer:** WebSockets hold sockets and state for long periods (typically on both client and upstream sides); short HTTP requests quickly release or reuse connections.

**Question 4.** If increasing `worker_rlimit_nofile` still results in `worker_connections are not enough`, what should you check?

**Answer:** Check `worker_connections`, actual client/upstream connection counts, distribution across workers, keepalive, and traffic type. The nofile limit and connection-slot cap are two separate limits.

**Question 5.** Why can summing RSS across all workers overestimate memory consumption?

**Answer:** Because processes can map the same shared memory zones and shared libraries; each process's RSS may count those same physical pages again.

**Question 6.** Does `upstream keepalive 32` guarantee the backend only receives 32 connections from the entire Nginx instance?

**Answer:** No. It is a **per-worker** cache limit on idle upstream connections for that upstream, not a cap on total open or active connections.

## 12. Connecting This Knowledge to Upcoming Nginx Topics

Understanding workers helps predict the effects of Nginx configuration:

- When configuring `server`, `location`, and `proxy_pass`, think in terms of **client socket → worker → upstream socket**.
- When configuring `upstream` load balancing, consider concurrent sockets and idle connection caches per worker.
- When enabling TLS/HTTPS, gzip, WebSocket, or gRPC, account for **CPU, protocol state, connection lifetimes, and buffers**.
- When enabling caching, rate limiting, or logging, distinguish **private memory, shared memory zones, disk I/O, and FDs**.
- When facing errors before the backend, cross-check **error logs + process metrics + OS limits + backend health** to find the real root cause.

A worker is an event-driven process with its own CPU time, memory, and FD table. Both sockets and files consume FDs; reverse proxying typically consumes FDs on both sides. `worker_processes`, `worker_connections`, and nofile limits govern distinct facets of system capacity. Only when viewed alongside network conditions, buffer configuration, and backend capacity can Nginx's true serving capability be accurately evaluated.
