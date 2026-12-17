# Least Connections with `least_conn` and Uneven Processing Times

## 1. Context: does splitting requests evenly mean splitting load evenly?

A web system uses Nginx as a **reverse proxy** in front of two backends serving the same API:

- Backend A typically completes a request in **100 ms**.
- Backend B typically completes the same type of request in **1,500 ms**, for example due to different hardware resources or dependency latency.
- Clients send requests continuously over a sustained period.

Under **round robin**, requests alternate across A and B. Over enough requests, both machines receive a similar number of requests, yet B has to hold **in-flight** requests much longer. Consequently, the number of unfinished requests/connections on B can become substantially higher.

By contrast, Nginx's **least connections** strategy selects a backend based on the number of **active upstream connections** at selection time, taking each server's weight into account. This is often suitable when request processing times vary significantly.

```mermaid
flowchart LR
    C["Clients<br/>short + long requests"]
    N["Nginx<br/>least_conn"]
    A["Backend A<br/>fewer active connections"]
    B["Backend B<br/>more active connections"]
    C --> N
    N -->|"Preferred when eligible"| A
    N -.->|"Can still receive requests"| B
```

This lesson belongs to the **Load Balancing** chapter of the **NETWORK_PROXY_NGINX** module. The module scope covers configuring Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, and TLS/HTTPS; extending to caching, WebSockets, gRPC, rate limiting, logging, and diagnostics. Here, the focus is **`least_conn` in upstream** and why uneven processing times change actual load.

After this lesson, learners will be able to:

1. Distinguish between distributing **request counts** and distributing **active connections**.
2. Understand the `least_conn` mechanism, weights, and tie-breaking rules.
3. Explain why long requests, SSE, or WebSockets affect backend selection.
4. Configure an `upstream` using `least_conn` and `proxy_pass` in the proper context.
5. Recognize algorithm limitations when backends differ in CPU, memory, queues, and latency.
6. Build a lab with fast and slow backends, measure results, and compare against round robin.
7. Distinguish `least_conn` from keepalive, `max_conns`, health checking, and rate limiting.

## 2. From round robin to least connections

Nginx offers several ways to pick a server in an upstream group. For standard HTTP upstreams, **weighted round robin** is the default if no other algorithm is chosen:

```nginx
upstream api_pool {
    server 127.0.0.1:9001;
    server 127.0.0.1:9002;
}
```

If two backends are equivalent and request durations are similar, round robin is easy to reason about and usually works well. However, it **does not look directly at how many requests each backend is currently processing** when picking a server.

To select by active connections, add `least_conn`:

```nginx
upstream api_pool {
    least_conn;

    server 127.0.0.1:9001;
    server 127.0.0.1:9002;
}
```

The `least_conn` directive is declared **inside `upstream` and before the `server` lines** of the group. With two equal-weight, available servers, if A currently has 7 active upstream connections and B has 2, a new request will normally be directed to B.

**What it does NOT mean:** Nginx is not predicting which backend will return a result fastest. Nginx is observing **known active connections in the upstream state**, not directly measuring CPU, database workload, or expected execution time for the next request.

### Quick comparison table

| Criterion | Round robin | `least_conn` |
| --- | --- | --- |
| Information used to select backend | Weighted turn-based distribution | Active upstream connections, factoring in weight |
| When request durations are similar | Simple, usually sufficient | Can also be suitable |
| When request durations vary widely | Backends receiving long requests can accumulate connections | Tends to avoid backends holding many connections |
| When new requests arrive while all backends are idle | Distributes in turn | Can distribute similarly due to ties |
| Knows how much CPU a backend is using? | No | No |
| Knows the latency of a future request? | No | No |
| When a backend returns errors very quickly | Needs proper health/failover | Also needs health/failover; few connections does not mean healthy |

Never call `least_conn` “the best algorithm.” It addresses **one specific load signal**, not the entire capacity problem.

## 3. How do active connections differ from total requests and idle sockets?

Three metrics are easy to confuse:

1. **Total distributed requests**: number of requests sent to a backend over a period of time.
2. **Active upstream connections**: connections currently in use handling a request/response exchange at the moment Nginx chooses a backend.
3. **Idle upstream connections in the keepalive pool**: sockets that have finished an exchange and are waiting to be reused.

The `least_conn` algorithm uses **active connections**, not “requests sent since Nginx started” and not raw OS TCP socket counts that include every idle keepalive socket.

Example:

| Backend | Requests served in 1 minute | Current active upstream connections | Idle keepalive connections |
| --- | ---: | ---: | ---: |
| A | 400 | 2 | 8 |
| B | 400 | 9 | 1 |

Even though both served the same number of requests over the minute, at the next moment A has **fewer active connections**. With equal weights and both available, `least_conn` prefers A. Idle connections may remain open in the pool and consume resources, but should not be counted as “9 + 1 = 10 active units” for B.

### Does one HTTP request equal one TCP connection forever?

No. With HTTP/1.1 `proxy_pass` and keepalive, one upstream connection can be **reused sequentially** across many requests over time. At a given moment, an HTTP/1.1 connection processing an exchange counts as active; once finished and returned to idle, it no longer represents an in-flight request.

A WebSocket or long-lived HTTP stream can occupy an upstream connection for much longer. This mechanism does not map 1:1 to “logged-in users” or “client connections to Nginx.”

## 4. How does least connections choose a backend?

### With equal weights

Suppose two backends both have `weight=1`:

```text
Before a new request:

A: 6 active upstream connections
B: 2 active upstream connections

least_conn  -> selects B (if B is available and hits no other limit)
```

Once Nginx opens/selects a connection for that request, active state changes. If B finishes quickly, B's active count drops and it may continue being selected. If B starts processing slowly, B's active count stays higher and the algorithm tends to send more turns to A.

**The decision is made at upstream selection time.** Once a request enters B, `least_conn` does not continuously migrate that in-flight request over to A just because B gets busy.

### With `weight`

Configuration:

```nginx
upstream api_pool {
    least_conn;

    server 10.0.0.11:8080 weight=3;
    server 10.0.0.12:8080 weight=1;
}
```

Nginx evaluates active counts **relative to weight**, so a higher-weight backend can take on more concurrent connections before becoming “relatively busier.” A helpful mental model for comparison is **active connections / weight**, though the actual implementation also handles ties, error states, and other conditions.

| Backend | Active | Weight | Mental model of relative busyness |
| --- | ---: | ---: | --- |
| A | 6 | 3 | 6 / 3 = 2 |
| B | 3 | 1 | 3 / 1 = 3 |

In this example, A has more active connections **in absolute terms**, yet its weight-normalized busyness is lower than B's. `least_conn` can prefer A, unlike an approach that blindly picks the smallest raw active count.

When multiple backends have **equal relative busyness**, Nginx uses a form of **weighted round robin** to break ties among those candidates. Therefore, inspecting a snapshot with tied active counts is not enough to predict with certainty which backend a single request will hit.

**Warning:** `weight` is a distribution weight, not proof that a backend has exact CPU capacity in that ratio. Setting `weight=3` solely because A has three CPUs and B has one can backfire if processing time depends on I/O, memory, or external services.

## 5. Uneven processing times: quantitative example

Suppose clients send an average of **20 requests/second** to Nginx over a sustained interval. Two backends are functionally identical, but due to system differences:

- A serves a request in about **0.1 seconds**.
- B serves a request in about **1.5 seconds**.

If round robin sends roughly **10 requests/second to each backend**, the average number of requests concurrently in progress is approximately:

```text
A: 10 requests/s × 0.1 s = 1 in-flight request (on average)
B: 10 requests/s × 1.5 s = 15 in-flight requests (on average)
```

This intuition comes from **Little's Law**: in steady state, the average number of items in a system roughly equals the average arrival rate multiplied by the average time each item spends in the system. It is **not an exact second-by-second prediction**; bursts, queues, timeouts, errors, retries, and backend capacity limits can cause wide variations.

```mermaid
flowchart LR
    R["20 req/s"]
    RR["Round robin<br/>10 req/s each"]
    A["A: 0.1 s<br/>≈1 in-flight"]
    B["B: 1.5 s<br/>≈15 in-flight"]
    R --> RR
    RR --> A
    RR --> B
```

Switching to `least_conn`, whenever A has fewer active requests than B, Nginx tends to pick A more frequently. Distribution will **not necessarily stay 50/50 by request count**, because the goal is not splitting request turns equally.

In an idealized model assuming constant service rates and no resource limits, relative equilibrium looks roughly like:

```text
λA × 0.1 ≈ λB × 1.5
λA + λB = 20

=> λA ≈ 18.75 requests/s
=> λB ≈ 1.25 requests/s
```

This is only an **illustrative calculation** for two backends with fixed service times, not a guarantee that Nginx will split traffic at those exact rates. In practice, processing times vary with load, heterogeneous requests, proxy buffering, keepalive, Nginx workers, connection limits, and CPU/DB bottlenecks.

### Why is this outcome helpful?

Preferring the peer with fewer active connections can **avoid piling even more requests onto a busy backend**, especially when slow requests keep upstream connections open for noticeable durations.

Yet this also reveals a limit: if A is fast because it is already near full CPU saturation and cannot finish requests any faster, `least_conn` may continue favoring A until A's connections build up enough. **Few connections** does not mean **abundant spare resources**.

## 6. Uneven service times caused by requests, not just machines

It is not always the case that A is always fast and B is always slow. The same backend can receive mixed traffic:

| Request type | Example | Relative duration | Effect on active connections |
| --- | --- | --- | --- |
| Short query | `GET /api/products` from cache | 20–100 ms | Holds connection very briefly |
| CPU-bound task | `POST /api/render` | Several seconds | Holds connection until result returns, if synchronous |
| Slow DB query | `GET /api/report` | Seconds to tens of seconds | Increases in-flight request count |
| SSE / long polling | `GET /events` | Minutes or hours | Connection may stay open long-term |
| WebSocket | `GET /ws` with Upgrade | Very long | One tunnel can hold a backend connection long-term |
| Download | `GET /files/big.zip` | Depends on size, bandwidth, buffering | Upstream connection may be short or long depending on delivery |

In this mix, round robin can accidentally route many long requests to one backend. `least_conn` reflects that one backend is holding more connections, reducing the tendency to keep picking it.

Still, **a low-traffic SSE connection** and **a CPU-saturating video compression request** can each count as one active connection. `least_conn` does not measure per-connection CPU or memory. If workloads differ dramatically, consider separating `location`/`upstream` blocks or services by workload type instead of relying solely on active counts.

## 7. Complete Nginx configuration with `least_conn`

Assume two HTTP backends at `127.0.0.1:9001` and `127.0.0.1:9002`, serving an API under `/api/`. Place the configuration below inside the `http` context (for example, a site file included inside `http` of `nginx.conf`).

```nginx
upstream api_pool {
    # Share upstream state across workers of the
    # same Nginx instance (if version/build supports it).
    zone api_pool_zone 64k;

    # Place the method before server lines.
    least_conn;

    server 127.0.0.1:9001 weight=1 max_fails=2 fail_timeout=10s;
    server 127.0.0.1:9002 weight=1 max_fails=2 fail_timeout=10s;

    # Idle upstream sockets cached per worker.
    keepalive 16;
}

log_format lb_trace
    '$remote_addr "$request" status=$status '
    'upstream=$upstream_addr upstream_status=$upstream_status '
    'upstream_connect_time=$upstream_connect_time '
    'upstream_response_time=$upstream_response_time '
    'request_time=$request_time';

server {
    listen 127.0.0.1:8080;
    server_name lb.example.test;

    access_log /var/log/nginx/lb-access.log lb_trace;
    error_log  /var/log/nginx/lb-error.log warn;

    location /api/ {
        proxy_pass http://api_pool;
        proxy_http_version 1.1;

        # Enable HTTP/1.1 upstream keepalive;
        # avoid sending default Connection: close.
        proxy_set_header Connection "";

        proxy_set_header Host              $host;
        proxy_set_header X-Real-IP         $remote_addr;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 3s;
        proxy_send_timeout 30s;
        proxy_read_timeout 30s;
    }
}
```

**Reading the configuration layer by layer:**

- `upstream api_pool` groups servers sharing the same role.
- `least_conn` determines how a server is chosen from the group when a request needs an upstream connection.
- `zone api_pool_zone 64k` shares runtime group config/state across workers within **one Nginx instance**; it does not automatically share state across different Nginx hosts.
- `weight=1` on both backends means neither is preferred by weight.
- `max_fails=2 fail_timeout=10s` tunes marking a server unavailable after **unsuccessful attempts** as defined by the proxy module; it does not mean Nginx periodically probes an application `/health` endpoint.
- `keepalive 16` is the maximum number of **idle upstream connections cached per worker**, not a cap of 16 active connections.
- `proxy_http_version 1.1` together with `proxy_set_header Connection "";` works with HTTP/1.1 backends supporting persistent connections.
- `proxy_pass http://api_pool;` omits a URI part, so `/api/users` normally reaches the backend as `/api/users`.

**Example scope limits:** listening solely on loopback is for lab testing. In production, configure appropriate interfaces, firewalls, and TLS/HTTPS. Backends must also be running on the declared ports, and log paths must be writable.

You do not need to tune `worker_processes`, `worker_connections`, or rewrite all of `nginx.conf` just to enable `least_conn`. Measure before altering resource limits.

## 8. Why is `zone` important with multiple workers?

Nginx can run multiple workers. Without a shared memory zone for upstream state, each worker may track backend group information independently. In a multi-worker configuration, that causes each worker to weigh only the active connections it knows about rather than a consistent view across the entire instance.

```nginx
upstream api_pool {
    zone api_pool_zone 64k;
    least_conn;
    server 127.0.0.1:9001;
    server 127.0.0.1:9002;
}
```

A `zone` lets workers in the **same instance** share upstream state for more consistent backend selection. This is useful when measuring and running `least_conn` across multiple workers.

However:

- Not every type of worker state or resource becomes shared merely by adding `zone`.
- The HTTP keepalive pool still caches idle sockets **per worker**.
- An `upstream` group on Nginx instance A does not automatically share connection counters with instance B on another node.
- When Nginx sits behind an external load balancer with multiple replicas, each replica only sees the traffic it receives.
- Verify `zone` support and sizing for your Nginx version/build.

**`64k` in `zone` is the shared memory size**, not 64,000 requests/second or a body limit. Choosing a zone that is too small can cause configuration errors or insufficient space for state; size it according to server count and deployment needs.

## 9. Weight does not replace backend capacity checks

Another server pair configuration:

```nginx
upstream api_pool {
    least_conn;
    server 10.0.0.11:8080 weight=2;
    server 10.0.0.12:8080 weight=1;
}
```

Interpretation:

- A has twice B's weight, so it can carry a **relatively higher active level** before becoming less attractive under `least_conn`.
- If both have equal active counts, A is normally preferred based on normalized busyness.
- `weight=2` does not promise “A will definitely receive exactly 2/3 of requests” in every time window.
- If B holds many long-lived SSE requests, A may receive short HTTP requests far beyond a 2:1 ratio.

### When should weights differ?

Consider differing weights when backends clearly differ in serving capacity—for example CPU, RAM, application limits, DB connections, or measured latency. Always base weights on **actual load testing**, not just hostnames or vCPU counts.

If one backend degrades abnormally, do not immediately raise another backend's weight without checking bottlenecks. Also review session data, service uniformity, and failover readiness before sending it extra traffic.

## 10. HTTP keepalive and `least_conn`: do not miscount idle sockets

Many configurations combine both:

```nginx
upstream api_pool {
    least_conn;
    server 127.0.0.1:9001;
    server 127.0.0.1:9002;
    keepalive 16;
}

server {
    listen 8080;
    location /api/ {
        proxy_pass http://api_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
    }
}
```

`keepalive 16` allows Nginx to keep upstream connections **that finished requests** open for reuse. An open TCP socket does not necessarily mean the backend is currently processing a request. Do not look at `netstat`/`ss` and assume all `ESTABLISHED` sockets count as active in `least_conn`.

Notable points:

1. **Connection reuse** reduces upstream TCP/TLS handshake overhead.
2. **Least connections** decides which server gets new work based on active connection state tracked by the algorithm.
3. A backend with many idle sockets can still be considered lightly loaded if few requests are actively using connections.
4. Backends may close idle sockets on timeout; that does not break `least_conn`.
5. For WebSockets, a socket tunneling data is a long-lived active connection, not an idle keepalive socket ready for the next request.

Combining both mechanisms is helpful, as they solve **two separate problems**: server selection and connection overhead reduction.

## 11. `max_conns` and `least_conn`: picking the least loaded does not mean unlimited

In Nginx versions supporting the `max_conns` upstream `server` parameter, you can cap concurrent connections to each backend:

```nginx
upstream api_pool {
    zone api_pool_zone 64k;
    least_conn;

    server 10.0.0.11:8080 max_conns=100;
    server 10.0.0.12:8080 max_conns=50;
}
```

Here, `max_conns=100` and `max_conns=50` are **active concurrent connection** thresholds managed by Nginx per server according to module and config behavior. They are neither requests/second caps nor total user limits.

Important caveats:

- When the upstream has a **shared memory zone**, active connection limits can be enforced across workers in the instance; without shared memory, the limit may apply **per worker**.
- Because of idle keepalive sockets, multiple workers, and state-sharing behavior, actual TCP sockets observed on a backend can exceed `max_conns` if counting raw sockets, particularly under conditions noted in Nginx documentation.
- `least_conn` tries to pick a server by load, yet **cannot bypass** unavailable server states or enforced connection caps.
- If all backends reach their limit or become unavailable, requests may fail or require appropriate queueing/failover; `least_conn` itself **is not an unbounded queue**.
- Do not treat `max_conns` as the sole protection for application database pools or thread pools.

**Do not confuse `max_conns` with `keepalive 16`:** one caps active connections, while the other is the number of idle upstream sockets cached for reuse. They govern two different things.

## 12. Health checking and fast failures: the downside of the algorithm

Suppose B experiences an issue and **returns HTTP 500 almost instantaneously**. Because each failed request completes quickly, B may consistently have **few active connections**. If only connection counts are considered without failure status, `least_conn` may keep seeing B as the least busy candidate.

Therefore, the system also needs failure marking, retries, and backend health monitoring.

```nginx
upstream api_pool {
    least_conn;

    server 10.0.0.11:8080 max_fails=2 fail_timeout=10s;
    server 10.0.0.12:8080 max_fails=2 fail_timeout=10s;
}
```

**Distinctions to keep in mind:**

- `max_fails` and `fail_timeout` support **passive failure handling** based on connection/communication failures Nginx treats as unsuccessful attempts; they do not automatically probe `/health` on a schedule.
- HTTP `500` **does not automatically** make Nginx count an attempt as unsuccessful in every configuration. Which HTTP codes count depends on `proxy_next_upstream` and module rules.
- A backend returning `200` with incorrect business data or abnormally slow responses may still appear “available” at the Nginx layer.
- **Active health checks** and certain response-time-aware balancing features depend on the Nginx product/version; do not assume arbitrary Nginx OSS builds share NGINX Plus capabilities.

Example retry limits for an API can be added in `location`:

```nginx
location /api/ {
    proxy_pass http://api_pool;

    proxy_next_upstream error timeout http_502 http_503 http_504;
    proxy_next_upstream_tries 2;

    proxy_connect_timeout 3s;
    proxy_read_timeout 30s;
}
```

This example intentionally **does not** broadly enable retries for non-idempotent methods. For a POST creating an order or payment, the backend may have partially processed the request before the connection broke; blind retries can cause duplicate writes. Nor can Nginx always retry once response bytes have been sent to the client. Review default behavior and per-API policies, and use idempotency keys where business logic requires them.

**Summary:** `least_conn` is a distribution algorithm among available backends. It does not replace health checking, timeouts, circuit breakers, or application-level retry logic.

## 13. `proxy_buffering` changes how long upstream connections stay occupied

Nginx can buffer backend responses:

```nginx
location /download/ {
    proxy_pass http://api_pool;
    proxy_buffering on;
}
```

With `proxy_buffering on`, Nginx can read the response from the backend into RAM and temporary files faster than the client reads it. The backend gets a chance to **finish sending data and release the upstream connection sooner**, even while the client is still downloading from Nginx.

Conversely:

```nginx
location /stream/ {
    proxy_pass http://api_pool;
    proxy_buffering off;
}
```

With `proxy_buffering off`, Nginx relays data from upstream closer to the client's receiving pace. If the client is slow, backpressure can extend how long the upstream connection stays in use.

Consequently, for the same backend and response size, the “active connection” duration seen by `least_conn` can differ depending on buffering, client speed, and how the backend emits data.

**Do not confuse:**

- An open request between **client ↔ Nginx** does not necessarily mean an active connection between **Nginx ↔ backend**.
- Once Nginx finishes receiving the response and closes/returns the upstream connection to the keepalive pool, a slow client reading from buffers does not keep the backend counted as active.
- By contrast, long-lived SSE/WebSockets can keep the upstream connection active for long periods, causing `least_conn` to prefer another backend for new requests.

This ties directly into location, upstream, and streaming policy design in the module.

## 14. SSE, long polling, and WebSockets: long-lived connections can dominate selection

### Server-Sent Events and long polling

SSE is typically a `text/event-stream` HTTP response held open for minutes or longer. When Nginx streams it directly (commonly with `proxy_buffering off`), each active stream continues affecting the upstream group's active counter.

```nginx
upstream event_pool {
    least_conn;
    server 10.0.0.21:8080;
    server 10.0.0.22:8080;
}

server {
    listen 8080;

    location /events/ {
        proxy_pass http://event_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";

        proxy_buffering off;
        proxy_read_timeout 1h;
    }
}
```

With many long streams, `least_conn` can route new streams to the backend with fewer open stream connections. However, **connection count does not reflect events/second, CPU, or data volume**: a nearly idle stream and a high-throughput stream each count as one connection.

### WebSocket

Traditional WebSockets use an HTTP/1.1 Upgrade and then turn into a tunnel. A WebSocket typically holds a backend connection open for a long time, so active counts can signal Nginx to avoid backends already holding many sockets.

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream ws_pool {
    least_conn;
    server 10.0.0.31:8080;
    server 10.0.0.32:8080;
}

server {
    listen 8080;

    location /ws/ {
        proxy_pass http://ws_pool;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_read_timeout 1h;
    }
}
```

This config uses `least_conn` for initial WebSocket backend selection, but **does not move an established WebSocket to another backend when active counts change**. WebSocket upgrades require proper `Upgrade`/`Connection` headers and timeouts; `least_conn` does not handle those for you.

### gRPC

gRPC typically uses HTTP/2 and `grpc_pass`, not the HTTP/1.1 `proxy_pass` pattern. Multiplexed gRPC streams behave differently from HTTP/1.1; evaluate connection and concurrency semantics for the specific module and protocol used.

When optimizing gRPC, verify your Nginx version, how `grpc_pass` uses upstream groups, stream counts, CPU load, and backend queues. Do not assume one HTTP/2 TCP connection equals one business unit of work.

## 15. When should upstream groups be split?

Suppose an application handles both ultra-short requests and long-lived connections:

```text
/api/products   -> JSON, 20–50 ms
/api/report     -> reports, 5–30 s
/events/        -> SSE, long-lived
/ws/            -> WebSocket, long-lived
```

If everything shares one upstream, active connections from SSE and WebSockets can dominate `least_conn`'s signal, even though short JSON requests have completely different CPU/DB needs.

One architectural option is **splitting pools by workload type**:

```nginx
upstream api_short_pool {
    least_conn;
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
}

upstream event_pool {
    least_conn;
    server 10.0.0.21:8080;
    server 10.0.0.22:8080;
}

server {
    listen 8080;

    location /api/ {
        proxy_pass http://api_short_pool;
    }

    location /events/ {
        proxy_pass http://event_pool;
        proxy_buffering off;
    }
}
```

This approach makes sense when backend/worker pools are **provisioned or deployed separately** per workload class. Do not create two differently named upstreams pointing to the exact same backend processes and resource pool and expect real workload isolation: they will still contend for the same CPU, RAM, DB connections, and network.

Splitting groups must be paired with capacity planning, scaling rules, session/state design, and per-group observability.

## 16. Lab: building two backends with different response times

This lab simulates two HTTP backends handling the same request with different response times:

- Backend `fast` at `127.0.0.1:9001`: responds in ~**100 ms**.
- Backend `slow` at `127.0.0.1:9002`: responds in ~**1,500 ms**.
- Nginx listens at `127.0.0.1:8080` and selects upstream via `least_conn`.

**Note:** this simulates I/O delay using Node.js timers. It does not generate CPU or DB pressure equivalent to production workloads, and is not a benchmark proving real-world gains. Run only in a controlled lab environment.

### Step 1 — Node.js backend returning machine name and latency

Create `backend-demo.js` in a **dedicated lab directory**:

```javascript
const http = require("node:http");

const port = Number(process.argv[2] || 9001);
const name = process.argv[3] || "fast";
const baseDelayMs = Number(process.argv[4] || 100);

let active = 0;
let completed = 0;

http.createServer((req, res) => {
  const path = new URL(req.url, "http://localhost").pathname;

  if (path === "/health") {
    res.writeHead(200, { "Content-Type": "text/plain" });
    res.end("ok\n");
    return;
  }

  if (path !== "/api/work") {
    res.writeHead(404, { "Content-Type": "text/plain" });
    res.end("not found\n");
    return;
  }

  active += 1;
  const activeAtStart = active;
  const startedAt = Date.now();

  const timer = setTimeout(() => {
    completed += 1;
    const response = {
      backend: name,
      delayMs: baseDelayMs,
      activeAtStart,
      activeAtFinish: active,
      durationMs: Date.now() - startedAt,
      completed
    };

    res.writeHead(200, {
      "Content-Type": "application/json; charset=utf-8"
    });
    res.end(JSON.stringify(response) + "\n");
    active -= 1;
  }, baseDelayMs);

  // Prevent timer leaks when client/proxy closes connection early.
  res.on("close", () => {
    if (!res.writableEnded) {
      clearTimeout(timer);
      active -= 1;
    }
  });
}).listen(port, "127.0.0.1", () => {
  console.log(name + " backend listening on " + port +
              ", delay=" + baseDelayMs + "ms");
});
```

In two separate terminals:

```bash
node backend-demo.js 9001 fast 100
```

```bash
node backend-demo.js 9002 slow 1500
```

Test directly:

```bash
curl -sS http://127.0.0.1:9001/api/work
curl -sS http://127.0.0.1:9002/api/work
```

Example output:

```json
{"backend":"fast","delayMs":100,"activeAtStart":1,"activeAtFinish":1,"durationMs":103,"completed":1}
```

`durationMs` values vary with timers and scheduling. Do not expect strictly 100 or 1,500 milliseconds.

### Step 2 — Nginx in `least_conn` mode

Add the configuration to a file included by Nginx inside the `http` context:

```nginx
upstream demo_pool {
    zone demo_pool_zone 64k;
    least_conn;

    server 127.0.0.1:9001;
    server 127.0.0.1:9002;

    keepalive 8;
}

log_format leastconn_lab
    '$remote_addr "$request" status=$status '
    'upstream=$upstream_addr '
    'upstream_time=$upstream_response_time '
    'request_time=$request_time';

server {
    listen 127.0.0.1:8080;
    server_name lb.example.test;

    access_log /var/log/nginx/leastconn-lab.log leastconn_lab;

    location /api/ {
        proxy_pass http://demo_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;

        proxy_connect_timeout 3s;
        proxy_read_timeout 5s;
    }
}
```

**Do not nest `http { ... }`** if the file is already included inside `http`. Backends and Nginx must share the same network namespace for this loopback example; in Docker Compose, use internal service names/ports instead of assuming `127.0.0.1` inside the Nginx container reaches backend containers.

Validate:

```bash
sudo nginx -t
sudo nginx -T
```

Reload only when valid:

```bash
sudo systemctl reload nginx
```

If the machine manages Nginx differently, reload using your standard process. `nginx -T` may print sensitive config details; do not publish its output outside authorized scope.

### Step 3 — Sending requests and checking backend responses

```bash
curl -sS -H 'Host: lb.example.test' \
  http://127.0.0.1:8080/api/work
```

Repeating this command sequentially may alternate or not alternate, as active counts change over time. **Sending requests one by one sequentially and waiting for each to finish is not a good test for `least_conn`**: on each turn both backends can drop back to 0 active and tie-breaking makes results look like round robin.

To meaningfully observe the algorithm, you need **multiple concurrent requests or continuous arrivals before previous responses finish**.

## 17. Generating continuous arrivals and comparing distribution

Create `load-client.js` in the lab directory. The script below uses Node.js's built-in HTTP module to send **80 requests** spaced about **50 ms** apart, keeping multiple requests in flight simultaneously.

```javascript
const http = require("node:http");

const total = 80;
const gapMs = 50;
const counts = {};
const latencies = [];
let started = 0;
let finished = 0;
let failed = 0;

function reportIfDone() {
  if (finished !== total) return;
  const meanMs = latencies.reduce((a, b) => a + b, 0) /
                 (latencies.length || 1);
  console.log("Backend counts:", counts);
  console.log("Completed:", total - failed,
              "Errors:", failed,
              "Mean client time (ms):", meanMs.toFixed(1));
}

function oneRequest(id) {
  const begin = Date.now();

  const req = http.get({
    hostname: "127.0.0.1",
    port: 8080,
    path: "/api/work",
    headers: {
      Host: "lb.example.test",
      Connection: "close"
    }
  }, (res) => {
    let body = "";
    res.setEncoding("utf8");
    res.on("data", (chunk) => { body += chunk; });
    res.on("end", () => {
      const ms = Date.now() - begin;
      latencies.push(ms);

      try {
        const data = JSON.parse(body);
        const name = data.backend || "unknown";
        counts[name] = (counts[name] || 0) + 1;
        if (res.statusCode !== 200) failed += 1;
        console.log("#" + id + ": " + name + " " + ms + " ms");
      } catch (e) {
        failed += 1;
        console.log("#" + id + ": invalid response (" +
                    res.statusCode + ")");
      }

      finished += 1;
      reportIfDone();
    });
  });

  req.on("error", (err) => {
    failed += 1;
    finished += 1;
    console.log("#" + id + ": " + err.message);
    reportIfDone();
  });
}

const timer = setInterval(() => {
  started += 1;
  oneRequest(started);

  if (started >= total) {
    clearInterval(timer);
  }
}, gapMs);
```

Run:

```bash
node load-client.js
```

When running `least_conn` against fast/slow backends, you can observe the `fast` backend receiving **more requests** while `slow` still holds multiple in-flight requests. However, **do not enforce a fixed ratio**: results depend on arrival intervals, backend service times, scheduling, worker count, connection pools, and system factors.

### Baseline comparison with round robin

In `upstream demo_pool`, remove or comment out `least_conn;`:

```nginx
upstream demo_pool {
    zone demo_pool_zone 64k;

    # Without least_conn => default round robin.
    server 127.0.0.1:9001;
    server 127.0.0.1:9002;

    keepalive 8;
}
```

Validate/reload, then re-run `node load-client.js`.

With round robin and both backends available, request counts are more evenly split, yet **active connections on the slow backend** can climb higher because it holds requests longer. This is the crucial comparison: **request count ≠ in-flight request count**.

A single measurement run is not enough to judge stability. Repeat trials and record successful request counts, latency, in-flight requests, CPU, and error logs. Keep the same environment, worker count, and backend delays across runs.

### Sample result recording table

| Test | Requests to A | Requests to B | Max active A | Max active B | Mean/P95 latency |
| --- | ---: | ---: | ---: | ---: | --- |
| Round robin | measure | measure | measure | measure | measure |
| `least_conn` | measure | measure | measure | measure | measure |
| `least_conn` + weights | measure | measure | measure | measure | measure |

Do not fill in fabricated numbers as measured results. The script illustrates request counts and mean client latency; to record `Max active` or P95, extend the backend/client or collect metrics from monitoring.

## 18. Reading Nginx logs properly

A suitable log format:

```nginx
log_format lb_diagnostic
    '$remote_addr "$request" '
    'status=$status upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_connect_time="$upstream_connect_time" '
    'upstream_response_time="$upstream_response_time" '
    'request_time=$request_time';
```

Commonly used variables:

| Variable | Meaning | Caution |
| --- | --- | --- |
| `$upstream_addr` | Backend endpoint contacted | Can contain multiple addresses on retries |
| `$upstream_status` | HTTP status received from upstream | Can contain multiple statuses if retried |
| `$upstream_connect_time` | Time to connect to upstream | Does not directly measure backend CPU |
| `$upstream_response_time` | Time Nginx spent exchanging/receiving upstream response | Not synonymous with full client download time |
| `$request_time` | Total request duration at Nginx as measured by the module | Can exceed upstream time when clients are slow |
| `$status` | Status sent to the client | Does not prove the backend is healthy just because it is 200 |

Log example:

```text
192.0.2.10 "GET /api/work HTTP/1.1" status=200 upstream_addr="127.0.0.1:9002" upstream_status="200" upstream_connect_time="0.001" upstream_response_time="1.502" request_time=1.504
```

You can tell the request went to backend port `9002` and that the backend took roughly 1.5 seconds to respond in that measurement. **Do not conclude from a single log line whether `least_conn` is working correctly or not**, since the algorithm relies on the active state of **all backends at decision time**.

### Access logs do not include each backend's active connection count

`$upstream_addr` and `$upstream_response_time` let you **count distribution and observe latency**. However, a standard access log line is not a snapshot of Nginx's internal upstream active counters.

For deeper verification:

- Have the lab backend log its active count whenever a request starts and finishes.
- Use a metrics system tracking per-backend active requests, queues, and latency.
- Monitor upstream health, errors, timeouts, and TCP socket counts.
- If your product/deployment supports detailed upstream statistics APIs, follow that version's documentation; do not assume every Nginx OSS build includes NGINX Plus variables/APIs.

`stub_status` can expose general Nginx status counters (if the module is available), yet **it does not provide full per-peer active connection breakdowns**.

## 19. Distinguishing `least_conn` from other algorithms and limits

| Mechanism | Question it answers | Difference from `least_conn` |
| --- | --- | --- |
| Round robin | Which backend is next in turn? | Does not directly balance by active connections |
| Weighted round robin | How to split turns by weight? | Primarily counts selection turns, not open requests |
| `least_conn` | Which backend has fewer active connections **relative to weight**? | Main topic |
| `ip_hash` | How does one IP tend toward the same backend? | Focuses on IP stickiness, not active count |
| `hash` | How to select a backend from a custom key? | Focuses on key-based routing |
| `random two least_conn` | Pick two random candidates then compare busyness | Does not evaluate the entire group exactly like `least_conn` |
| `limit_req` | How many requests per key over time? | Request rate limiting, does not pick upstreams |
| `limit_conn` | Limit concurrent connections/requests per key? | Limiting policy, does not pick which backend |
| `max_conns` | Cap active connections to one backend? | Per-server threshold, not a selection algorithm |
| Timeout / failover | When to abandon a slow/failing peer? | Supplements error control, does not replace balancing |

`least_time` (selecting based on response time and active count) is a feature in certain NGINX Plus products/versions; do not assume an open-source Nginx installation provides that directive. If latency matters more than connection count, verify your product, version, and system model.

## 20. Common configuration mistakes

| Symptom | Possible cause | Check steps |
| --- | --- | --- |
| Two backends still get roughly 50/50 requests | Requests are too short; both sides sit at 0 active on each selection | Test with concurrent load and differing backend delays |
| One backend gets many requests yet few active connections | Backend finishes fast before the next arrival | This may be the intended `least_conn` behavior |
| A backend returning fast errors keeps getting chosen | Low active count despite unhealthy app | Error log, passive health settings, timeouts, inspect app |
| Nginx returns `502 Bad Gateway` | Cannot reach peer, peer returned malformed headers, or no peer available | `error_log`, `$upstream_addr`, test direct backend connection |
| Nginx returns `504 Gateway Timeout` | Upstream too slow, exceeded connect/read timeout | Check `proxy_connect_timeout`/`proxy_read_timeout` and backend latency |
| Configured `keepalive 16` yet see many TCP sockets | `keepalive` does not cap total active sockets | Distinguish idle pool from active/request count |
| Set `max_conns=50` yet count more sockets | Idle keepalive sockets and worker/zone behavior | Read docs on active/idle sockets and shared state |
| Different workers distribute unevenly | Upstream state not shared or workers see uneven traffic | Inspect `zone`, worker count, and metrics |
| WebSockets pile onto one peer | Initial load skew, very long connections, or other session routing | Check `least_conn`, live socket state, sticky rules |
| Changed `weight` but turn ratios do not match expectation | `least_conn` balances relative active connections, not strict request ratios | Measure active/weight and long-term distribution |
| Cannot connect to Dockerized backends | Used `127.0.0.1` inside the Nginx container | Use the proper container-network service DNS name |
| Lab results vary across runs | Closely spaced arrivals, timers, CPU scheduler, pools, workers | Re-run controlled experiments and collect logs |
| Application loses login sessions | Per-backend local session state; requests are not sticky | Use shared session storage or proper affinity |

### Caution regarding session affinity

`least_conn` does not guarantee a user will always be sent to the same backend. If sessions live only in one instance's RAM, users can encounter errors when a subsequent request lands on a different backend.

The standard solution is **storing state/sessions in a shared store**, or applying an affinity mechanism tailored to your architecture. Never expect `least_conn` to create sticky sessions.

## 21. Strategy for choosing an algorithm in real systems

Use these questions to guide your choice:

1. **Are all backends equivalent?** If not, measure capacity and consider `weight` or separate pools.
2. **Do request durations vary widely?** If yes and active connections are a good signal, try `least_conn`.
3. **Do long-lived connections make up a large share?** SSE/WebSockets strongly affect active counts; check whether each connection consumes comparable resources.
4. **Can backends fail fast or queue internally?** You must have health checks, timeouts, error rates, and metrics; low active counts are not enough.
5. **Are there multiple workers or multiple Nginx replicas?** Understand the state scope of `zone` and each instance.
6. **Do clients download slowly?** Check `proxy_buffering`, as it alters how long upstream connections remain held.
7. **Are there session or cache-locality constraints?** Least connections can switch peers across requests; it is not an affinity strategy.
8. **Do you have latency SLOs and measurement capability?** Compare round robin against `least_conn` using P50/P95/P99, error rate, CPU, queue length, and active connections.

Roll out changes reversibly: keep a baseline configuration, test in staging or on a small slice of traffic, and watch errors, latency, and backend load before expanding.

## 22. Exercises and suggested answers

**Exercise 1 — Server selection.** A has 7 active connections, B has 3; both are `weight=1` and available. Whom will `least_conn` prefer?

*Hint:* B has fewer active connections, so it is the preferred candidate.

**Exercise 2 — Weights.** A has 6 active, `weight=3`; B has 3 active, `weight=1`. Ignoring failure states, which peer has lower relative busyness?

*Hint:* A: 6/3 = 2; B: 3/1 = 3, so A has lower relative busyness.

**Exercise 3 — Persistent connections.** A has 4 active connections and 20 idle keepalive sockets. B has 6 active and 2 idle. Should all sockets be summed to pick B?

*Hint:* No. `least_conn` balances active upstream connections under its mechanism; idle sockets are not 20 running requests.

**Exercise 4 — Response time.** Under round robin, each server receives 10 req/s. A handles each request in 0.1 s, B in 1.5 s. Roughly how many in-flight tasks are running on average?

*Hint:* A ≈ 1, B ≈ 15 once steady state is reached under simple assumptions.

**Exercise 5 — Testing.** Why isn't sending 20 sequential `curl` commands and counting backends enough to distinguish round robin from `least_conn`?

*Hint:* After each response, both servers return to 0 active; every turn becomes a tie. You need concurrent or overlapping requests.

**Exercise 6 — SSE.** Backend A holds 100 long-lived SSE streams with very low CPU; backend B runs 10 heavy compression requests saturating CPU. Will `least_conn` necessarily pick the CPU-freer backend?

*Hint:* No. It observes active connections, not CPU or per-request processing cost.

**Exercise 7 — Buffering.** A backend returns a large file quickly while the client downloads slowly. Why can `proxy_buffering on` prevent the backend from holding the connection as long as `off`?

*Hint:* Nginx can read the response into buffers/temp files early and continue streaming to the client; the upstream connection can be freed sooner.

**Exercise 8 — Multiple workers.** Why might you add `zone api_pool_zone 64k;` in an upstream?

*Hint:* It provides shared memory for upstream state across workers within the same Nginx instance; it does not synchronize across separate Nginx machines.

**Exercise 9 — Fast errors.** A failing backend returns HTTP 500 in 5 ms. Why does a low active connection count fail to prove the backend is healthy?

*Hint:* Failed requests close quickly, keeping active counts low. You need failure handling, retries, error rates, and application health checks.

**Exercise 10 — Connection limits.** Does `max_conns=50` mean the same thing as `keepalive 50`?

*Hint:* No. `max_conns` sets a per-peer active connection cap; `keepalive` sets the number of idle upstream connections cached per worker.

**Exercise 11 — Sessions.** Does `least_conn` guarantee subsequent requests from the same user reach the same backend?

*Hint:* No. You need shared session storage or an appropriate affinity mechanism.

**Exercise 12 — Acceptance testing.** Which two metrics alone are insufficient to prove `least_conn` improved production?

*Hint:* Looking only at per-backend request count or average latency. You also need latency percentiles, error rate, CPU/DB queues, active connections, backend availability, and observations over time.

## 23. Deployment checklist

- [ ] Confirm backends serve the same API contract; understand state/session constraints.
- [ ] Place `least_conn;` in the `upstream` context before `server` declarations.
- [ ] Set `weight` based on measured capacity if backends are unequal.
- [ ] Consider `zone` when running multiple workers; remember its scope is one Nginx instance.
- [ ] Check `keepalive`, HTTP/1.1, and `Connection`; distinguish idle from active.
- [ ] Configure safe timeouts, passive failure handling, and API retries; do not blindly retry POSTs.
- [ ] If using `max_conns`, verify version support and do not confuse it with idle sockets.
- [ ] Review short/long request mix, SSE, WebSockets, gRPC, and `proxy_buffering` effects.
- [ ] Log `$upstream_addr`, `$upstream_response_time`, `$upstream_status`, and `$request_time`.
- [ ] Measure backend active/concurrent requests, CPU, queues, error rates, and P95/P99.
- [ ] Compare against round robin at matching concurrency/workload, not sequential `curl`.
- [ ] Validate config with `nginx -t` before reloading; test controlled failover.
- [ ] Choose session affinity or shared session storage if the app requires state.
- [ ] For Docker/Kubernetes, verify DNS, ports, networking, and backend IP churn.
- [ ] Monitor long-term behavior and keep a rollback ready if errors or latency rise.

## 24. Conclusion

Nginx's `least_conn` selects upstreams based on **active connections weighted by server weight**, not total served requests or idle sockets. When backends hold requests for vastly different durations, this approach can distribute load more sensibly than simply cycling request turns.

The strength of `least_conn` is also its limitation: active connections are an **indirect signal** of load. They do not measure CPU, business complexity, database queues, or future processing speed. Especially with SSE, WebSockets, buffering, and fast-failing backends, the link between active connections and “healthier backend” is no longer straightforward.

A solid deployment combines **the load-balancing algorithm**, **shared upstream state**, **timeouts/failure handling**, **keepalive**, **per-backend observability**, and **controlled concurrency comparisons**. Only then can you know whether `least_conn` truly improves latency, reliability, and resource utilization in your live system.

### Official references

- [NGINX — ngx_http_upstream_module: least_conn](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#least_conn): algorithm selecting the server with fewer active connections and weights.
- [NGINX — ngx_http_upstream_module: zone](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#zone): shared memory for an upstream group.
- [NGINX — ngx_http_upstream_module: server](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#server): `weight`, `max_conns`, `max_fails`, and `fail_timeout`.
- [NGINX — ngx_http_upstream_module: keepalive](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#keepalive): cached idle upstream connections.
- [NGINX — ngx_http_proxy_module: proxy_next_upstream](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_next_upstream): HTTP upstream errors and retries.
- [NGINX — ngx_http_proxy_module: proxy_buffering](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_buffering): response buffering and upstream connection hold time.
- [NGINX — Using nginx as HTTP load balancer](https://nginx.org/en/docs/http/load_balancing.html): overview of load-balancing methods.
- [NGINX — WebSocket proxying](https://nginx.org/en/docs/http/websocket.html): Upgrade/tunnel connections in a reverse proxy environment.
