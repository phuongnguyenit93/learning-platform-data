# Limiting Per-Server Connections with `max_conns` and Applicability Conditions

## 1. The problem: protecting individual backends under Nginx load balancing

In the **Load Balancing** chapter of the **NETWORK_PROXY_NGINX** module, an Nginx reverse proxy distributes HTTP requests across multiple backend applications using an `upstream` group. Even when round-robin or `least_conn` distributes requests, a single server can still overload if **concurrent active upstream connections** exceed what it can handle.

For example, an app handles roughly 20 slow concurrent requests comfortably. If a traffic spike opens 100 connections to it, latency and resource consumption climb, leading to timeouts or application failures. Nginx provides the **`max_conns` parameter on each `server` inside an `upstream` group** to cap active connections to that backend.

```nginx
upstream app_pool {
    zone app_pool 64k;

    server 127.0.0.1:3101 max_conns=10;
    server 127.0.0.1:3102 max_conns=20;
}
```

In this example, the first backend has a limit of 10 active upstream connections and the second has 20. This is **not** a limit on total clients visiting the website, nor a limit on requests per second.

This lesson helps learners:

1. Understand **active upstream connections** and the enforcement scope of `max_conns`.
2. Place `max_conns` in the proper context alongside `upstream`, `zone`, and `proxy_pass`.
3. Explain the difference between **per-worker** limits and **cross-worker shared** limits.
4. Recognize why **idle keepalive connections** can make observed TCP sockets exceed `max_conns`.
5. Understand behavior when every backend hits its limit, avoiding confusing `max_conns` with queuing, rate limiting, or health checks.
6. Run a lab with two HTTP backends and concurrent requests; read logs and propose limits grounded in real capacity.

This topic connects with other module subjects: virtual hosts, `location`, reverse proxy, upstream/load balancing, TLS/HTTPS, caching, WebSockets, gRPC, access control, rate limiting, logging, and backend troubleshooting.

## 2. Where does max_conns go and what does it limit?

Syntax of the `server` parameter in an HTTP upstream group:

```nginx
upstream <group_name> {
    server <backend_address> max_conns=<number>;
}
```

Example:

```nginx
upstream catalog_backend {
    server 10.0.0.11:8080 max_conns=30;
    server 10.0.0.12:8080 max_conns=15;
}
```

**`max_conns=N`** caps the maximum **N simultaneous active connections** to an upstream server within the configuration's tracking scope. The default value **0** means no limit from this parameter.

Distinguish the two uses of `server` in Nginx configs:

- **`server { ... }` block inside `http { ... }`:** represents a virtual host accepting client requests.
- **`server IP:PORT max_conns=N;` line inside `upstream { ... }`:** represents a backend and its upstream selection properties.

`max_conns` is **not** a directive written directly inside a virtual host:

```nginx
# CORRECT: max_conns is a parameter of server inside upstream.
upstream pool {
    server 127.0.0.1:3101 max_conns=5;
}

server {
    listen 127.0.0.1:18088;

    location / {
        proxy_pass http://pool;
    }
}
```

A backend can still serve many requests over time. `max_conns=5` does not mean “allow **5 requests then block forever**.” Once an active connection finishes, the backend has room for another connection.

### 2.1. Connection capacity calculation example

If an Nginx instance has three backends:

```nginx
upstream orders_pool {
    zone orders_pool 64k;

    server 10.0.0.11:8080 max_conns=5;
    server 10.0.0.12:8080 max_conns=5;
    server 10.0.0.13:8080 max_conns=10;
}
```

The total **configured active upstream connection limit** across the group is `5 + 5 + 10 = 20`, provided every backend is ready and connection counting is shared via `zone`. This does not guarantee 20 requests finish per second or cap total clients at 20.

In a simple HTTP/1.1 flow, one request waiting on a backend typically occupies one active upstream connection. In systems with client-side HTTP/2, request multiplexing, keepalive, retries, or other protocols, **never mechanically equate TCP connections, in-flight requests, and user counts**.

## 3. Enforcement scope: without zone vs. with zone

This is the most important applicability condition for `max_conns`.

### 3.1. Without a shared memory zone: per-worker limit

Nginx can run multiple **worker processes**. If an upstream group is **not** backed by a shared memory zone, per Nginx documentation, `max_conns` applies **independently per worker**.

```nginx
# Per-worker limit if the upstream has no zone.
upstream app_pool {
    server 127.0.0.1:3101 max_conns=5;
}
```

Suppose Nginx runs four workers. If every worker uses this backend, total active connections to the backend can reach **roughly 4 × 5 = 20**, rather than 5 across the instance.

```text
Nginx instance: 4 workers
      |
      +-- worker 1 --> backend A: up to 5 active
      +-- worker 2 --> backend A: up to 5 active
      +-- worker 3 --> backend A: up to 5 active
      +-- worker 4 --> backend A: up to 5 active
                              |
                              v
                      Could reach ~20 active
```

The formula `workers × max_conns` illustrates that **the total can exceed what you expected**, not a guarantee that exactly that many connections always occur. Actual worker utilization depends on config and timing.

Therefore, if your goal is protecting a backend by capping active connections **per Nginx instance**, never set `max_conns` while overlooking whether the group has a `zone`.

### 3.2. With a shared memory zone: coordinated connection counting across workers

The `zone` directive places the upstream group in a shared memory region:

```nginx
upstream app_pool {
    zone app_pool 64k;

    server 127.0.0.1:3101 max_conns=5;
}
```

Here, upstream group state is shared among workers of the **same Nginx instance**. `max_conns=5` is tracked against the shared active connection count across workers, rather than giving each worker its own budget of 5.

```text
                   Shared zone app_pool
                   active A <= 5
                     /   |    \
                    /    |     \
                 worker worker worker
                    \    |     /
                     \   |    /
                      backend A
```

**`zone app_pool 64k;`** declares the shared zone name and size. `64k` is an example for a small group, **not a universal formula sufficient for any number of backends**. More peers, state entries, or extra features may require a larger zone; validate with `nginx -t` and realistic configs.

**Scope limit of a shared zone:** a `zone` inside one Nginx instance does not automatically share counters with **another Nginx instance** or another Kubernetes replica. If two standalone Nginx instances both proxy to backend A, each respects its own cap while the **cluster-wide total** stays higher than what either instance sees.

### 3.3. Quick comparison

| Configuration | Effective scope of `max_conns=5` |
| --- | --- |
| One worker, no `zone` | Up to 5 active connections to the peer on that worker |
| Four workers, no `zone` | Up to 5 per worker; total can approach 20 |
| Four workers, with `zone` | 5 active connection limit coordinated across workers in the instance |
| Two Nginx instances, each with `zone` | Each instance caps independently; no cluster-wide counter |
| With idle keepalive | Total **active + idle** sockets can exceed `max_conns`, see Section 4 |

## 4. Active connections and idle keepalive sockets are not the same

`max_conns` controls **active connections**. An **idle keepalive** upstream connection is an open TCP socket kept ready for reuse that is not currently processing an active request.

Example with HTTP upstream:

```nginx
upstream app_pool {
    zone app_pool 64k;

    server 127.0.0.1:3101 max_conns=5;
    keepalive 16;
}

server {
    listen 127.0.0.1:18089;

    location / {
        proxy_pass http://app_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
    }
}
```

**`keepalive 16;`** configures the maximum number of **idle** upstream connections cached per worker; it **does not** cap active connections or total open sockets to the backend. In this lab, `proxy_http_version 1.1` and clearing `Connection` enable proper HTTP connection reuse; compatibility still depends on the backend.

Per Nginx documentation, when idle keepalive connections, multiple workers, and shared memory are combined, **total active + idle connections to an upstream can still exceed `max_conns`**.

Illustrating what can happen:

```text
max_conns = 5 active

5 active connections       <= 5 : valid
3 active + 8 idle TCP      = 11 : total sockets > 5 can still occur
```

Therefore, if `ss -tan` shows more than 5 TCP sockets to a backend, do not immediately assume `max_conns` is broken. Separate active sockets serving requests from idle keepalive sockets. TCP `ESTABLISHED` state **does not** mean “currently processing an HTTP request.”

### 4.1. How to make an initial experiment easy to interpret?

On your first test:

- Leave `keepalive` off in the upstream.
- Add `zone` to avoid separate per-worker budgets.
- Make the backend wait a few seconds before replying so concurrent requests overlap.
- Only after understanding those results, enable `keepalive` and compare open socket counts.

If an operational requirement demands a hard cap on **total TCP sockets at the backend**, you cannot rely solely on `max_conns`. Account for idle keepalive, number of Nginx instances, non-proxied clients, and backend/infrastructure-level limits.

## 5. max_conns does not create a queue or complete overload protection

Suppose two backends both have `max_conns=1` and each request takes 4 seconds. When 10 requests arrive nearly simultaneously, Nginx grants active upstream connections only to peers under their cap.

When **every eligible peer has reached its limit**, Nginx does not automatically queue excess requests just because `max_conns` is set. Depending on version, peer selection algorithm, and other directives, requests that cannot acquire an upstream can fail immediately, typically showing 5xx errors and corresponding logs.

**Do not assume all 10 requests will neatly finish one by one after 20 seconds.** Queuing behavior requires a queue mechanism supported by your edition/version and architecture; the upstream `queue` directive is a product-conditional feature, not a built-in default in standard open-source Nginx.

Other mechanisms remain essential:

| Mechanism | Role | Do not confuse with `max_conns` |
| --- | --- | --- |
| `least_conn` | Picks the peer with fewer active connections per algorithm | Does not enforce a connection cap |
| `weight` on upstream server | Influences distribution ratios per algorithm | Does not change a peer's active cap |
| `max_fails` and `fail_timeout` | Tracks failures and temporarily marks peers unavailable per passive health | Does not limit active connections |
| `proxy_connect_timeout` | Caps time waiting to establish an upstream connection | Does not queue requests for busy peers |
| `proxy_read_timeout` | Caps wait time between reads from upstream | Does not limit concurrency |
| `limit_conn` | Limits client-side concurrent connections/requests by key in HTTP module | Does not directly cap individual upstream peers |
| `limit_req` | Limits request rate by key | Does not directly count active upstream connections |
| `keepalive` | Caches idle upstream sockets for reuse | Not a ceiling on active or total sockets |

### 5.1. Does least_conn replace max_conns?

No. `least_conn` prefers the backend with fewer active connections relative to weight, yet under rising load every backend still accepts more connections. `max_conns` adds a hard threshold preventing a peer from taking new active connections once its counted budget is full.

Example:

```nginx
upstream api_pool {
    zone api_pool 64k;
    least_conn;

    server 10.0.0.11:8080 weight=1 max_conns=5;
    server 10.0.0.12:8080 weight=2 max_conns=10;
}
```

The second backend has a higher weight and larger active cap. This is an **intentional capacity decision**, not an automatic formula: base it on measured latency, CPU, RAM, app workers, DB connection pools, and real capacity of each backend.

### 5.2. max_fails does not mean connection slots are full

`max_fails` and `fail_timeout` govern how Nginx evaluates a peer after failed communication attempts. A peer full of active connections due to `max_conns` does not mean the service failed or crashed.

Do not manually mark a peer “down” to handle overload if the goal is allowing N active requests and rejecting excess. Identify the actual need: capacity, health, queuing, or rate limiting.

## 6. Two-backend HTTP lab to reproduce the limit

### 6.1. Preparation

You need a Linux host with Nginx, Node.js (or two equivalent HTTP backends), `curl`, and permissions to manage Nginx configuration. The lab binds strictly to loopback:

- Nginx: `127.0.0.1:18088`.
- Backend A: `127.0.0.1:3101`.
- Backend B: `127.0.0.1:3102`.
- Test hostname: `capacity.lab.test`.

Use dedicated ports so websites on 80/443 remain unaffected. `--resolve` lets `curl` send the desired hostname without editing system DNS.

Before editing Nginx, check version and loaded files:

```bash
nginx -v
curl --version
sudo nginx -T
```

On many distributions, files in `/etc/nginx/conf.d/*.conf` are included inside `http { ... }`. Confirm this on your machine. If already inside the `http` context, do not wrap another `http { }` block around it.

### 6.2. Backend simulating slow requests

Create `backends.js` in a dedicated lab directory:

```javascript
const http = require("node:http");

function startBackend(id, port) {
  let active = 0;

  const server = http.createServer((req, res) => {
    active++;
    console.log("BEGIN " + id + " active=" + active + " " + req.url);

    let recorded = false;
    res.on("close", () => {
      if (recorded) return;
      recorded = true;
      active--;
      console.log("END   " + id + " active=" + active);
    });

    // Requests to /slow/* hold the connection for ~4 seconds.
    const delayMs = req.url.startsWith("/slow") ? 4000 : 0;

    setTimeout(() => {
      if (res.destroyed) return;
      res.writeHead(200, {
        "Content-Type": "text/plain; charset=utf-8",
        "X-Backend-ID": id
      });
      res.end("backend=" + id + " uri=" + req.url + "\n");
    }, delayMs);
  });

  server.listen(port, "127.0.0.1", () => {
    console.log(id + " listening on 127.0.0.1:" + port);
  });
}

startBackend("A", 3101);
startBackend("B", 3102);
```

The script prints active request counts per backend for easy verification. `/slow` requests hold the connection for about 4 seconds before responding. **This is a learning backend** without auth, body controls, or production resource limits. Run only on lab loopback.

Start in a separate terminal:

```bash
node backends.js
```

Verify backends **directly**:

```bash
curl --noproxy '*' -i 'http://127.0.0.1:3101/health'
curl --noproxy '*' -i 'http://127.0.0.1:3102/health'
```

Both responses must return 200 with `X-Backend-ID: A` or `X-Backend-ID: B`. If direct checks fail, resolve process/port issues before testing Nginx.

### 6.3. Nginx configuration: one active connection per backend

Assume `/etc/nginx/conf.d/max-conns-lab.conf` is included inside `http`:

```nginx
upstream lab_capacity_pool {
    zone lab_capacity_pool 64k;
    least_conn;

    server 127.0.0.1:3101 max_conns=1;
    server 127.0.0.1:3102 max_conns=1;
}

server {
    listen 127.0.0.1:18088 default_server;
    server_name capacity.lab.test;

    location = /nginx-health {
        default_type text/plain;
        return 200 "nginx ok\n";
    }

    location / {
        proxy_pass http://lab_capacity_pool;

        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

        # Lab disables caching idle upstream keepalive sockets:
        proxy_set_header Connection "close";

        proxy_connect_timeout 2s;
        proxy_read_timeout 10s;

        # Headers to inspect which upstream Nginx tried.
        add_header X-Upstream-Addr $upstream_addr always;
        add_header X-Upstream-Status $upstream_status always;
    }
}
```

Key takeaways:

- `zone lab_capacity_pool 64k;` shares upstream state across workers.
- `max_conns=1` applies **per backend**. Together, both backends can handle roughly two concurrent active connections during the test.
- `least_conn` selects backends by relative active count while respecting `max_conns`.
- This lab omits `keepalive` in upstream and sends `Connection: close` so socket counts are easy to observe. In real deployments, keepalive choices depend on workload characteristics.
- `X-Upstream-Addr` and `X-Upstream-Status` are diagnostic headers. In production, avoid exposing internal backend addresses to clients; log these variables in access logs instead.

Check syntax before reloading:

```bash
sudo nginx -t
sudo systemctl reload nginx
```

If Nginx does not use systemd, run your environment's reload command. If `nginx -t` reports socket or memory collisions, resolve them within the lab config without overwriting production settings.

### 6.4. Single-request checks under low load

Test Nginx directly:

```bash
curl --noproxy '*' -i \
  --resolve 'capacity.lab.test:18088:127.0.0.1' \
  'http://capacity.lab.test:18088/nginx-health'
```

Nginx returns `nginx ok`, which does not prove backends are working yet.

Next, call a backend through the proxy:

```bash
curl --noproxy '*' -i \
  --resolve 'capacity.lab.test:18088:127.0.0.1' \
  'http://capacity.lab.test:18088/health'
```

Expect HTTP 200, `X-Backend-ID` showing A or B, and `X-Upstream-Addr` showing which upstream Nginx contacted. Repeat a few times to observe distribution, without demanding strict A–B alternation since active counts and timing influence selection.

## 7. Concurrent load experiment and reading results

### 7.1. Firing eight slow requests nearly concurrently

Using Bash (on a host with `seq`):

```bash
for i in $(seq 1 8); do
  (
    curl --noproxy '*' -sS -o /dev/null \
      -w "request=$i status=%{http_code} total=%{time_total}s\n" \
      --resolve 'capacity.lab.test:18088:127.0.0.1' \
      "http://capacity.lab.test:18088/slow?id=$i"
  ) &
done
wait
```

This is a **concurrency test**, not a high-precision benchmark. Requests start nearly simultaneously with slight jitter from process scheduling, TCP setup, and the OS.

With `max_conns=1` per backend, `zone`, and no keepalive cache in the lab:

- The two backends only accept active connections up to their configured budget within the Nginx instance.
- Some requests finish after ~4 seconds with 200.
- Excess requests arriving while all peers are busy **can fail fast** rather than being automatically queued by Nginx.
- Exact 200/5xx counts are not a rigid ratio because start/end times overlap imperfectly and depend on version and retry settings.

Record **each request's status**, actual timings, backend BEGIN/END logs, and Nginx upstream logs before drawing conclusions. Never declare production capacity from a single run.

### 7.2. Testing a different threshold

After recording the baseline, switch to:

```nginx
upstream lab_capacity_pool {
    zone lab_capacity_pool 64k;
    least_conn;

    server 127.0.0.1:3101 max_conns=2;
    server 127.0.0.1:3102 max_conns=2;
}
```

This **replaces** the old upstream: keep only one `upstream lab_capacity_pool` block in the final config. Run `nginx -t`, reload, and repeat the eight concurrent requests. Compare active counts per backend and the share of 200s vs. errors.

With 2 ready backends in the lab, the active budget is now roughly 4; this still does not mean literally 4 requests will succeed under every arrival timing.

### 7.3. Removing zone to observe per-worker differences

In the lab only, remove:

```nginx
zone lab_capacity_pool 64k;
```

Set `max_conns=1` and use multiple workers if your environment permits. Then measure active connections per backend.

With a single worker, you will see little difference. With multiple workers, total active connections to a backend can exceed 1 because **each worker tracks its own budget**. Never interpret results without knowing how many Nginx worker processes are running. Restore `zone` afterward when instance-wide coordination is wanted.

### 7.4. Testing idle keepalive (advanced section)

Once active limits are clear, configure a pool with `keepalive` and HTTP/1.1 connection reuse:

```nginx
upstream lab_capacity_pool {
    zone lab_capacity_pool 64k;
    server 127.0.0.1:3101 max_conns=2;
    server 127.0.0.1:3102 max_conns=2;
    keepalive 8;
}

server {
    listen 127.0.0.1:18090;
    server_name keepalive.lab.test;

    location / {
        proxy_pass http://lab_capacity_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
    }
}
```

Check open TCP sockets after running many requests and compare against active requests logged by the backend. **Total ESTABLISHED sockets can exceed `max_conns` because of idle sockets**, especially across multiple workers; this is not evidence that Nginx violated the **active** limit.

This config block is an **alternative** or separate advanced test; do not declare two upstreams with the same name alongside the earlier lab block.

## 8. Measurement: what to inspect besides HTTP 200?

When load balancing, every test must correlate client requests with selected backends and upstream statuses.

### 8.1. Suggested log format

Define inside the `http` context:

```nginx
log_format upstream_capacity
    'remote=$remote_addr request="$request" '
    'status=$status upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'connect_time="$upstream_connect_time" '
    'response_time="$upstream_response_time" '
    'request_time="$request_time"';
```

Apply inside the lab `server`:

```nginx
access_log /var/log/nginx/upstream-capacity-access.log upstream_capacity;
```

Key variables:

| Variable | Meaning |
| --- | --- |
| `$upstream_addr` | Address(es) of one or more upstreams attempted |
| `$upstream_status` | HTTP status code(s) returned on upstream attempts, if any |
| `$upstream_connect_time` | Time spent connecting to upstream |
| `$upstream_response_time` | Time spent receiving upstream response |
| `$request_time` | Total request processing time at Nginx |
| `$status` | Final response code Nginx sent to the client |

If a request cannot select any backend, upstream fields may lack a backend address unlike successful requests. On retries, one request can record **multiple upstream values**; never parse a log field assuming only one backend was tried.

### 8.2. Nginx and backend logs

```bash
sudo nginx -t
sudo nginx -T
sudo tail -n 100 /var/log/nginx/error.log
sudo tail -n 100 /var/log/nginx/upstream-capacity-access.log
sudo ss -tan
```

Log filenames and paths vary by installation. In containers, logs typically go to stdout/stderr. `nginx -T` can print sensitive configuration details; redact before sharing.

To observe concurrency, measure **requests actually executing** on the backend, active upstream connections from reliable metrics, and idle socket counts. Counting all `ESTABLISHED` TCP sockets via `ss` cannot separate active requests from idle keepalive sockets.

### 8.3. Production metrics to monitor

- Active upstream connections per backend/instance (where appropriate metrics exist).
- In-flight requests, processing duration, throughput, and 2xx/4xx/5xx rates.
- Timeouts, connection refused rates, retries, and peer re-selections.
- CPU, RAM, thread/process pools, DB connection pools, and backend internal queue depths.
- Idle keepalive sockets, file descriptor limits, and socket pressure.
- Distribution across backends, percentile latency (p50/p95/p99), and behavior when a backend becomes unavailable.

Never rely on a `max_conns` number alone to infer whether a backend has enough CPU or DB connections. Connection caps govern one form of concurrency and do not replace application observability.

## 9. Interaction with retries, backend failures, and health

### 9.1. When a backend cannot be reached

If backend A shuts down, Nginx may try backend B depending on peer selection and `proxy_next_upstream`. `max_conns` still governs active connections to B; A going down does not automatically raise B's limit.

`proxy_next_upstream` defines retry conditions; it does not guarantee every request can retry, especially once response headers/bytes have been sent to the client or when body/method rules disallow retries. Do not use retries as a workaround for universally overloaded backends.

Example:

```nginx
location / {
    proxy_pass http://lab_capacity_pool;

    proxy_connect_timeout 2s;
    proxy_read_timeout 10s;
    proxy_next_upstream error timeout;
}
```

Notably, a peer can become ineligible due to hitting its connection limit rather than a socket error. Check logs and true peer state before calling it “server down.”

### 9.2. max_fails and fail_timeout

Example:

```nginx
upstream api_pool {
    zone api_pool 64k;

    server 10.0.0.11:8080 max_conns=10 max_fails=3 fail_timeout=10s;
    server 10.0.0.12:8080 max_conns=10 max_fails=3 fail_timeout=10s;
}
```

Here:

- `max_conns=10`: caps active upstream connections per peer.
- `max_fails=3` and `fail_timeout=10s`: tune passive failure tracking within the observation window and temporary exclusion duration per Nginx behavior.

These parameters complement each other yet have different units and roles. Raising `max_fails` does not increase capacity, and raising `max_conns` does not fix a backend returning malformed HTTP.

### 9.3. How does a slow backend affect concurrency?

A slow backend holds active connections longer. At the same incoming arrival rate, concurrent connections rise because each one stays open longer. Therefore, `max_conns` is especially useful for shielding slow backends from connection floods, though excess requests fail fast unless buffered/queued elsewhere.

Architecturally, pair sensible timeouts, backend capacity, and—where needed—a bounded queue on a supported tier. Never keep cranking up limits to mask severe backend latency.

## 10. Common misconceptions

| Misconception | Reality |
| --- | --- |
| `max_conns=10` means at most 10 requests per second | False; caps active upstream connections, not RPS |
| `max_conns=10` means at most 10 clients connected to Nginx | False; client-facing connections are on the other leg |
| With 4 workers and no `zone`, the instance still caps at 10 total | False; limits normally apply per worker |
| Adding `zone` makes all Nginx replicas share one counter | False; shared memory is scoped to one instance |
| `ss` showing 20 ESTABLISHED sockets means `max_conns=10` failed | Not necessarily; many can be idle keepalive sockets |
| `keepalive 16` caps total TCP connections to the backend | False; relates primarily to caching idle upstream sockets |
| Nginx automatically queues excess requests when backends hit `max_conns` | Not by default; check queue feature availability if needed |
| `least_conn` guarantees no backend ever overloads | No; peer selection is not an active connection cap |
| `max_fails` counts currently open connections | No; it tracks failure attempts under policy |
| Raising `proxy_read_timeout` fixes active connection exhaustion | No; longer timeouts can keep connections occupied even longer |
| `max_conns` protects against traffic bypassing Nginx | No; direct backend connections are outside Nginx's counter |
| Multiple upstream groups pointing to the same IP automatically share one cap | No; check how groups and connections are structured |

## 11. Practice exercises

### Exercise 1 — Calculating enforcement scope

An Nginx instance runs four workers, the upstream has no `zone`, and each peer sets `max_conns=6`.

1. Explain the maximum active connections per worker to a peer.
2. Estimate the total active connections that could appear across all four workers.
3. Add `zone` and explain how the limit's meaning changes.
4. Suppose you add a second independent Nginx instance: does the cluster-wide limit stay 6?

### Exercise 2 — Reproducing load pressure

Using the lab in Sections 6 and 7, fire eight nearly simultaneous `/slow` requests. Collect:

- Count of 200 responses, error responses, and per-request duration.
- BEGIN/END logs and peak active count on each backend.
- Matching Nginx access log lines and selected upstreams.

Explain why you cannot expect all requests to automatically queue and return 200 solely from `max_conns`.

### Exercise 3 — Comparing with zone vs. without zone

With multiple workers, test:

```nginx
upstream pool_test {
    server 127.0.0.1:3101 max_conns=1;
}
```

Then add:

```nginx
zone pool_test 64k;
```

Measure total active connections on the peer and explain the counting scope. Keep only **one** active upstream definition per run and run `nginx -t` then reload.

### Exercise 4 — Impact of keepalive

Enable `keepalive` in the upstream, configure HTTP/1.1, and reuse connections. Observe open TCP sockets after requests complete versus active requests. Explain why `max_conns` is not a total socket ceiling when idle keepalive exists.

### Exercise 5 — Sizing unequal capacities

Backend A has 2 app workers; backend B has 8 workers and more RAM. Propose an **initial hypothesis** for `weight` and `max_conns` from measured capacity, run load tests, inspect p95 latency/error rates, and adjust. Do not assume B is always 4x faster solely from worker count: CPU, I/O, DB queries, and app behavior vary.

### Exercise 6 — Choosing the right limiting tool

For the requirements “one client IP can send at most 20 requests/second,” “one backend accepts at most 10 active connections,” and “the whole system uses at most 50 DB connections,” pick the appropriate mechanism:

- `limit_req` for client-side request rates by key;
- `max_conns` for Nginx-managed active upstream connections;
- DB connection pooling/limits in the application or database tier for DB resources.

Explain why all three problems cannot be solved adequately with `max_conns` alone.

## 12. Completion criteria

You have mastered this exercise when you can:

- Write `server IP:PORT max_conns=N;` correctly inside an `upstream` block.
- Identify `max_conns=0` as imposing no active limit via this parameter.
- Clearly contrast per-worker enforcement without `zone` against cross-worker sharing with `zone`.
- Explain why `keepalive` allows total active + idle TCP sockets to exceed `max_conns`.
- Run test backends and measure concurrent requests without claiming a fixed RPS limit from `max_conns`.
- Distinguish peer selection, health/failure detection, timeouts, rate limiting, and queuing from upstream connection caps.
- Use logs to verify which peer was chosen, how requests failed, and upstream latency.
- Propose limits grounded in backend metrics, Nginx instance count, latency, and actual concurrency.

**Remember:** `max_conns` is a control on **active connections from Nginx to each backend**. For instance-wide enforcement, use `zone`; to interpret raw socket counts, account for `keepalive`; for complete protection, combine observability, timeouts, rate limits, and backend capacity.

## 13. References

- [NGINX ngx_http_upstream_module — server](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#server): peer definitions, `max_conns`, `max_fails`, and `fail_timeout`.
- [NGINX ngx_http_upstream_module — zone](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#zone): shared memory state across workers.
- [NGINX ngx_http_upstream_module — keepalive](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#keepalive): idle upstream connection cache.
- [NGINX ngx_http_upstream_module — least_conn](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#least_conn): active-connection upstream selection.
- [NGINX ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_pass`, `proxy_next_upstream`, and timeouts.
- [NGINX ngx_http_limit_conn_module](https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html): client-side connection limiting by key.
- [NGINX ngx_http_limit_req_module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html): HTTP request rate limiting.
- [curl manual](https://curl.se/docs/manpage.html): `-i`, `--resolve`, and `-w` for inspecting requests and responses.
