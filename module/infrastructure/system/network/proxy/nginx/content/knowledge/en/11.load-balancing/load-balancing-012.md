# Identifying Load-Balancing Features: Open Source, Plus, or External Modules

## 1. Why does the same Nginx config work in one place and fail in another?

Suppose an engineer sees a load-balancing example:

```nginx
upstream api_backend {
    least_conn;
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
}
```

`least_conn` works in modern **NGINX Open Source (OSS)**. Yet adding `health_check`, `queue`, `slow_start`, or `sticky` on an older Nginx build may fail validation with `unknown directive` or `invalid parameter`. To understand why, inspect **three independent axes**:

1. **Product edition:** NGINX Open Source vs. **F5 NGINX Plus**, which includes commercial features and services.
2. **Binary version:** several features once exclusive to Plus have been brought into newer OSS releases.
3. **Actually compiled/loaded modules:** a directive may live in an official module, an optional module, or a **third-party module**; finding source code online does not mean the feature exists in your running binary.

This lesson belongs to the **Load Balancing** chapter of the **NETWORK_PROXY_NGINX** module. The module scope includes Nginx as a web server and reverse proxy, virtual hosts, `location`, `upstream`, load balancing, TLS/HTTPS, caching, WebSockets, gRPC, access control, rate limiting, logging, and backend diagnostics.

**Goal:** accurately classify HTTP/L4 load-balancing features across OSS, Plus, and external modules, verify binary/build capabilities, and test safely. Buying a license, adding a plugin, or passing `nginx -t` does not prove load balancing works properly: runtime verification is mandatory.

> Reference baseline: NGINX module documentation as of **December 2026**. Do not assume every NGINX Open Source build released before that date includes directives introduced in newer OSS releases.

## 2. Product name, release branch, and module are three separate questions

```mermaid
flowchart TD
    A["Need an LB capability"]
    B["Identify binary: OSS or Plus"]
    C["Version: stable/mainline, release number"]
    D{"Where does directive belong?"}
    E["Official module<br/>supported in this OSS version"]
    F["Module / capability<br/>belonging to Plus"]
    G["Third-party module<br/>built and installed separately"]
    H["Test nginx -t and behavior on staging"]
    A --> B --> C --> D
    D --> E --> H
    D --> F --> H
    D --> G --> H
```

An **OSS mainline** release and an **OSS stable** release differ in release cadence, not commercial licensing. **NGINX Plus** is a distinct commercial product with extended capabilities and support.

Modules to distinguish:

| Component | Primary scope | Origin |
| --- | --- | --- |
| `ngx_http_upstream_module` | HTTP backend groups, algorithms, weights, keepalive, and peer state | Official NGINX module |
| `ngx_stream_upstream_module` | TCP/UDP balancing inside `stream` | Official NGINX module; may need building/loading |
| `ngx_http_upstream_hc_module` | Periodic active HTTP health checks via `health_check` | Official NGINX module; part of commercial subscription |
| Community `nginx_upstream_check_module` | Adds health checks to Nginx when compatibly integrated | External module |
| Ingress controllers / orchestrators | Program Nginx or manage endpoints via external control plane | Not natively a core NGINX directive |

A business requirement can be solved by multiple architectures, yet **how capabilities are delivered** and operational risks differ.

## 3. Quick matrix: which features are already in OSS?

This table covers **HTTP upstream** on eligible binaries and versions. “Yes” does not mean every old release supports it.

| Feature | NGINX Open Source | NGINX Plus | Notes |
| --- | --- | --- | --- |
| Round robin and `weight` | Yes | Yes | Default when no other algorithm is specified |
| `least_conn` | Yes | Yes | Picks fewer active upstream connections, weighted |
| `ip_hash` | Yes | Yes | Address-based affinity, not session cookies |
| `hash $key consistent` | Yes on builds with `hash` | Yes | Key-based selection with consistent hashing |
| `random two least_conn` | Yes since 1.15.1 | Yes | Power-of-two-choices random algorithm |
| `zone` | Yes since 1.9.0 | Yes | Shared state across workers in one Nginx instance |
| `keepalive` | Yes | Yes | Caches idle upstream sockets, not an active cap |
| `max_conns` | Yes since 1.11.5 | Yes | Formerly commercial-only |
| `max_fails`, `fail_timeout` | Yes | Yes | Passive failure handling |
| `backup`, `down` | Yes, subject to algorithm limits | Yes | Not automatic active health checks |
| Upstream `resolve` / DNS SRV | Yes since 1.27.3 | Yes | Previously commercial-only in this context |
| `sticky cookie` | Yes since 1.29.6 | Yes | No longer accurate to call always Plus-only |
| `sticky route`, `sticky learn` | `sticky` directive in newer OSS; check options/version | Yes | `sticky learn ... sync` remains subscription-only |
| `route` and `drain` on upstream peers | Yes since 1.29.6 | Yes | Previously commercial-only |
| `least_time header` / `last_byte` | Yes since 1.31.0 | Yes | **Do not** assume stable 1.30.x has it |
| Official periodic `health_check` | No in standard OSS | Yes | Requires Plus upstream health-check module |
| Upstream `queue` | No in standard OSS | Yes | Queues requests when no server can be chosen |
| `slow_start` | No in standard OSS | Yes | Gradually ramps weight when a server recovers |
| Dynamic peer/upstream REST API | No built-in NGINX Plus API | Yes | Distinct from DNS re-resolution |
| `state` for dynamically managed upstream groups | No in standard OSS | Yes | Paired with dynamic API |
| Upstream `ntlm` | No in standard OSS | Yes | Connection-level NTLM affinity |
| Community modules adding algorithms/health | Only if compatibly installed | Depends on module | Not synonymous with core OSS or Plus |

### Three version milestones that frequently trip people up

- **1.27.3:** `resolve` and certain DNS capabilities in `upstream` landed in OSS, no longer Plus-only.
- **1.29.6:** `sticky`, cookie session persistence, `route`, and `drain` entered OSS per module version notes.
- **1.31.0:** `least_time` is documented as available in OSS, previously commercial-only.

2026 release notes also document **1.29.7** switching default HTTP upstream proxying to HTTP/1.1 with keepalive. Thus older tutorials stating `proxy_http_version 1.1` and `Connection` headers are mandatory everywhere no longer reflect current defaults, though keeping them explicitly remains valid.

**Never treat an outdated blog matrix as a permanent license truth.** Whenever a summary clashes with “prior to version ... commercial subscription” notes in directive docs, verify the module reference, release notes, and actual binary.

## 4. Basic distribution algorithms: long present in OSS

### Weighted round robin

```nginx
upstream app_rr {
    server 10.0.0.11:8080 weight=2;
    server 10.0.0.12:8080 weight=1;
}
```

Without another directive, Nginx uses weighted round robin. Average selection shares approach 2:1 under steady conditions, without guaranteeing exact small-batch counts due to retries, failures, backend changes, and other mechanisms.

### Least connections

```nginx
upstream app_least {
    least_conn;
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
}
```

`least_conn` prefers the peer with fewer **active upstream connections**, factoring in weights. Uneven processing times make request distribution diverge from round robin. The algorithm does not directly measure CPU, database queues, or future request latency, and **does not require Plus** for this baseline capability.

### IP hash

```nginx
upstream app_ip {
    ip_hash;
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
}
```

`ip_hash` tends to send requests from the same IP to the same backend, yet NAT/CDNs merge multiple users behind one IP. Behind a proxy, configure **Real IP/trusted proxies** properly before assuming the hashed IP is the real client. This is not a “sticky cookie.”

### Generic hash and consistent hashing

```nginx
upstream app_hash {
    hash $request_uri consistent;
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
}
```

`hash` selects peers from a key; `consistent` reduces key churn when peers are added or removed compared to some simple hashing strategies. `$request_uri` is merely an example: many users call the same URI, so **do not treat this snippet as proof of per-user session affinity**.

### Random two choices

```nginx
upstream app_random {
    random two least_conn;
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
    server 10.0.0.13:8080;
}
```

`random` arrived in 1.15.1, and `random two least_conn` is an OSS algorithm on supporting versions. Variants paired with `least_time` depend on specific version/module support—never extrapolate all options from the `random` keyword alone.

**Never combine multiple upstream selection methods** in one group just because each directive looks valid alone. Certain parameters like `backup` are also restricted alongside `hash`, `ip_hash`, and `random` per docs.

## 5. OSS also includes shared state, keepalive, and passive failure handling

### Shared zone

```nginx
upstream app_pool {
    zone app_pool_zone 64k;
    least_conn;
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
}
```

`zone` has been in OSS since 1.9.0, sharing upstream group state across workers of **one Nginx instance**. It does not sync across separate Nginx machines and **does not grant** peer modification via the Plus API.

### Keepalive

```nginx
upstream app_pool {
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
    keepalive 32;
}
```

`keepalive 32` sets the number of **idle upstream sockets cached per worker**, not 32 requests/second or 32 active connections. As of 1.29.7, Nginx docs note updated keepalive defaults; on older versions pay attention to HTTP version and `Connection` headers.

### `max_conns` and passive failures

```nginx
upstream app_pool {
    zone app_pool_zone 64k;
    least_conn;
    server 10.0.0.11:8080 max_conns=100 max_fails=2 fail_timeout=10s;
    server 10.0.0.12:8080 max_conns=100 max_fails=2 fail_timeout=10s;
}
```

`max_conns` caps active upstream connections within worker/zone scope and module conditions. Present in OSS since 1.11.5, so **not Plus-only on modern releases**.

`max_fails`/`fail_timeout` handle **passive failures** from unsuccessful backend communication attempts. Which HTTP statuses count as unsuccessful attempts depends on `proxy_next_upstream` and module rules. In single-server groups, some failure tracking behaves differently than in multi-server pools.

**Do not equate:**

- `max_conns` = active connection cap.
- `keepalive` = idle connection cache.
- `max_fails`/`fail_timeout` = reaction to failing real requests.
- `health_check` = scheduled active probes, part of the official commercial module.

## 6. Features that moved from Plus to OSS in recent releases

### `resolve`: runtime DNS upstream updates

```nginx
# OSS >= 1.27.3 or Plus with support.
upstream api_dynamic {
    zone api_dynamic_zone 64k;
    resolver 10.0.0.53 valid=30s;
    server api.internal.example:8080 resolve;
}
```

This example assumes Nginx can reach DNS `10.0.0.53` and `api.internal.example` exists. `resolve` refreshes upstream IPs on DNS changes under valid conditions; it does not replace active health checks or controlled service discovery.

### `sticky cookie`: version now matters more than product name

```nginx
# OSS >= 1.29.6 or Plus with support.
upstream session_pool {
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;

    sticky cookie srv_id expires=1h httponly samesite=lax;
}
```

Older OSS releases lacked official `sticky`. Starting in 1.29.6, cookie session persistence opened up to OSS. If apps require persistence, you still need proper session storage, cookie security flags, peer failover, and browser behavior handling.

`sticky` docs also cover `route` and `learn`; **do not assume every option is free**: `sticky learn ... sync` remains marked commercial subscription. Always check exact options and versions.

### `route` and `drain`

Current upstream docs note that peer `route` and `drain` were subscription-only prior to 1.29.6. `drain` stops a peer from taking new **non-session-bound** requests while allowing already-bound requests to continue per module rules. It does not copy sessions or live-migrate open connections.

### `least_time`: major change since 1.31.0

```nginx
# OSS >= 1.31.0 or eligible Plus.
upstream latency_pool {
    least_time header;
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
}
```

`least_time` selects by average response time alongside active connections; `header` emphasizes time to receive response headers, whereas `last_byte` uses time to receive the full response per documentation. It **is not merely an alias for `least_conn`**.

OSS 1.31.0 is a specific milestone. **Stable 1.30.x does not automatically include features just because its version begins with 1.3**. When switching algorithms, track real latency and error rates; small-sample averages can mislead selection.

## 7. Capabilities still belonging to NGINX Plus in current documentation

### Official active health checks

`ngx_http_upstream_hc_module` sends periodic probes to backends, such as a health endpoint, and marks peers unhealthy based on responses.

```nginx
# NGINX Plus example; do not run as-is on standard OSS.
upstream plus_api {
    zone plus_api_zone 64k;
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
}

server {
    listen 127.0.0.1:8080;

    location /api/ {
        proxy_pass http://plus_api;
        health_check uri=/health interval=5s fails=2 passes=2;
    }
}
```

Having `health_check` does not guarantee the app is healthy; the probe endpoint must genuinely reflect readiness. `zone` inside `upstream` is required by the official active health-check module.

### Slow start

```nginx
# NGINX Plus.
upstream plus_api {
    zone plus_api_zone 64k;
    least_conn;

    server 10.0.0.11:8080 slow_start=30s;
    server 10.0.0.12:8080;
}
```

`slow_start` gradually ramps up effective weight when a peer recovers, avoiding a sudden traffic flood. This option has compatibility restrictions with certain algorithms—do not blindly add it to `hash`, `ip_hash`, or `random`.

### Upstream queue

```nginx
# NGINX Plus.
upstream plus_api {
    zone plus_api_zone 64k;
    least_conn;

    server 10.0.0.11:8080 max_conns=100;
    server 10.0.0.12:8080 max_conns=100;

    queue 200 timeout=10s;
}
```

`queue` places requests in a bounded wait queue when no peer can be selected immediately. If the queue fills or times out, Nginx can return HTTP `502` per module docs. This **is not a durable message queue** or business job queue.

### Dynamic upstream API, `state`, and monitoring

NGINX Plus exposes a REST API to add, edit, drain, or remove peers dynamically at runtime, whose administrative endpoints must be strictly locked down. `state` persists dynamically modified group state across reloads. This **differs from OSS `resolve`**, which updates addresses solely via DNS.

Extended capabilities can also include detailed upstream telemetry and `ntlm` connection affinity. Never expose NGINX Plus write APIs to the Internet or assume every upstream automatically gathers rich metrics/health checks without configuration.

**Summary list of features still commercial in official modules:** `health_check`, `queue`, `slow_start`, NGINX Plus API/`state`, `ntlm`, and subscription-marked options such as `sticky learn ... sync`.

## 8. Passive failures and active health checking are two distinct mechanisms

```nginx
# OSS: relies on failed attempts during real traffic.
upstream api_pool {
    server 10.0.0.11:8080 max_fails=3 fail_timeout=10s;
    server 10.0.0.12:8080 max_fails=3 fail_timeout=10s;
}
```

```nginx
# NGINX Plus: example using plus_api group with zone from Section 7.
location /api/ {
    proxy_pass http://plus_api;
    health_check uri=/health;
}
```

| Aspect | OSS passive | Plus active |
| --- | --- | --- |
| When failures are detected | Through real failed requests per module rules | Through periodic probes independent of client traffic |
| Requires real traffic? | Usually yes | No |
| Validates body/header readiness content? | Not via `max_fails` | Can use `match` in the health module |
| Backend returns 200 with broken business logic | May go undetected | Can be detected with proper health `match` |
| Overhead | Tied to real traffic | Generates dedicated probe traffic |
| Need Plus just for `max_fails`? | No | No |

If OSS needs active probing, consider external monitoring/orchestrators or a vetted community module; those **are not the official `health_check` directive** without the commercial module.

## 9. HTTP vs. TCP/UDP balancing: do not mix up module contexts

`http { upstream ... }` handles Layer 7 HTTP load balancing. `stream { upstream ... }` serves Layer 4 TCP/UDP. OSS supports `stream` when compiled in or installed/loaded as a dynamic module.

```nginx
# main level; DO NOT place inside http { }.
stream {
    upstream tcp_pool {
        least_conn;
        server 10.0.0.11:9000;
        server 10.0.0.12:9000;
    }

    server {
        listen 9000;
        proxy_pass tcp_pool;
    }
}
```

A minimal OSS build lacking `ngx_stream_module` reports `unknown directive "stream"`. That **does not prove** TCP/UDP balancing is Plus-only; check `nginx -V`, installed packages, and `load_module`.

Health/monitoring options for `stream` have their own modules and scope; never copy HTTP `health_check` blindly into `stream`.

## 10. Third-party modules are not “default OSS features”

One community example is `yaoweibin/nginx_upstream_check_module`, which adds custom active health checking when properly integrated. Some versions require patching Nginx upstream internals, creating different maintenance risks than official modules.

**Keep clearly separate:**

- Having a GitHub repository ≠ module is installed.
- An external module offering health checks ≠ NGINX OSS natively includes official `health_check`.
- Working on Nginx 1.20 ≠ guaranteed compatible with 1.30.
- External modules may compile statically or load dynamically, yet not all support both.
- Open source alone does not guarantee security, quality, or ABI compatibility.

Before adopting an external module, audit releases/commits, license, maintainers, disclosed CVEs, required patches, multi-worker behavior, reload safety, and rollback plans.

External tools like **Kubernetes readiness probes**, service discovery, service meshes, or OpenResty/Lua solve parts of the problem, yet always attribute capabilities accurately to **the component providing them** rather than mislabeling them native NGINX OSS directives.

## 11. Static vs. dynamic modules: same feature, different inspection

- **Static:** compiled into the Nginx binary, visible via configure arguments in `nginx -V`.
- **Dynamic:** built as `.so` files and loaded via `load_module` in the **main context** (before `events`/`http`).

Syntax illustration only; the filename is a placeholder, **not an installable module**:

```nginx
load_module modules/ngx_example_extra_module.so;

events {
    worker_connections 1024;
}

http {
    # ...
}
```

Never place `load_module` inside `http` or `location`. Loading a dynamic module compiled against a different binary can trigger binary incompatibility errors. `--with-compat` helps in supported scenarios, yet **does not guarantee** every `.so` works across all builds.

Some community modules require core source patches, meaning **replacing the Nginx binary** is mandatory instead of merely dropping in a `.so` file. Plan security patching and long-term maintenance ownership accordingly.

## 12. Checking the exact product, version, and build actually running

On Linux or an appropriate shell:

```bash
nginx -v
nginx -V 2>&1
command -v nginx
ps -ef | grep '[n]ginx'
```

`nginx -V` shows version, flags, and build info; not every dynamically loaded module appears in configure arguments, so combine it with `nginx -T` and `load_module` directives.

If the real Nginx runs inside container `edge-nginx`, host commands may inspect **a completely different binary**:

```bash
docker exec edge-nginx nginx -V
docker exec edge-nginx nginx -t
```

On hosts with multiple installations or config paths, verify which binary and config file the live traffic-serving process uses. Never trust a random `nginx -v` output on multi-version hosts.

Read effective configuration:

```bash
sudo nginx -t
sudo nginx -T
```

`nginx -t` validates syntax and key resources; `nginx -T` prints all included config files read. **Never publish full `nginx -T` output if it exposes certificate paths or sensitive internal details.** Target the exact binary and config path of the running process.

### Interim conclusion before testing features

An older OSS build rejecting `sticky` does not prove Nginx OSS **permanently** lacks cookie stickiness. An OSS package missing `stream` does not prove L4 balancing requires Plus. And a Plus binary does not guarantee reliable active health checks if your probe endpoint is poorly designed.

## 13. Workflow for identifying an unfamiliar directive

When encountering `unknown directive` or `invalid parameter`, do not jump to “must buy Plus” or “install external module.” Follow the evidence trail:

```mermaid
flowchart TD
    A["Receive new config"]
    B["Check module docs and version milestones"]
    C["Check binary OSS / Plus and build flags"]
    D["Module built-in or separate install?"]
    E["Test nginx -t on staging"]
    F{"Syntax valid?"}
    G["Read error + exact line + context"]
    H["Test requests / failures / session affinity"]
    I["Verify logs and SLOs before rollout"]
    A --> B --> C --> D --> E --> F
    F -->|No| G --> B
    F -->|Yes| H --> I
```

| Symptom | Investigation path |
| --- | --- |
| `unknown directive "least_time"` | Check if OSS is at least **1.31.0**; do not assume all OSS lacks it |
| `unknown directive "sticky"` | Check **1.29.6** milestone, proper `upstream`, and supported options |
| `unknown directive "health_check"` | Check whether official commercial health-check module is present |
| `unknown directive "queue"` | Check if binary is eligible Plus vs. standard OSS |
| `invalid parameter "resolve"` | Check **1.27.3** milestone, `zone`, `resolver`, and context |
| `unknown directive "stream"` | Missing stream module or `stream` block placed in wrong scope |
| `module ... is not binary compatible` | Halt deploy; obtain ABI/binary-compatible module build |
| `"sticky" directive is not allowed here` | Wrong context, not sufficient proof of license issue |
| `nginx -t` passes yet requests return `502` | Runtime backend failure, DNS, network, TLS, or no eligible peer |

**Record these artifacts:** `nginx -V` from the exact running process, effective `-T` config, directive docs with version notes, verbatim `nginx -t` errors, and real request test results. Syntax validation is necessary, not proof of healthy runtime behavior.

## 14. OSS lab configuration: `least_conn`, logging, and passive failover

Assume two HTTP backends at `127.0.0.1:9001` and `127.0.0.1:9002` both handle `/api/items`. This example uses common OSS HTTP upstream directives on a supporting version:

```nginx
# File included inside http context.
upstream api_pool {
    zone api_pool_zone 64k;
    least_conn;

    server 127.0.0.1:9001 weight=1 max_fails=2 fail_timeout=10s;
    server 127.0.0.1:9002 weight=1 max_fails=2 fail_timeout=10s;

    keepalive 16;
}

log_format lb_trace
    '$remote_addr "$request" status=$status '
    'upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_time="$upstream_response_time" '
    'request_time=$request_time';

server {
    listen 127.0.0.1:8080;
    server_name lb.example.test;

    access_log /var/log/nginx/lb-access.log lb_trace;

    location /api/ {
        proxy_pass http://api_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";

        proxy_set_header Host              $host;
        proxy_set_header X-Real-IP         $remote_addr;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 3s;
        proxy_read_timeout 30s;
    }
}
```

Do not wrap another `http { ... }` block if the site file is already included inside `http` in `nginx.conf`. Ensure log paths are writable, both backends are running, and ports are free. `proxy_pass http://api_pool;` **omits a URI part**, so normal `/api/items` requests reach backends with that path intact.

`proxy_http_version 1.1` and `Connection ""` are written explicitly so learners recognize HTTP keepalive intent; starting in OSS 1.29.7, defaults changed so some lines may be redundant. Under Docker Compose, `127.0.0.1` inside the Nginx container **does not point to other backend containers**; use service names and internal container networks.

Validate and apply conditionally:

```bash
sudo nginx -t
sudo nginx -T
# Reload only when nginx -t PASSES:
sudo systemctl reload nginx
```

Test request:

```bash
curl -i -H 'Host: lb.example.test' \
  http://127.0.0.1:8080/api/items
```

Do not take a single 200 response as proof the algorithm distributes properly. Backends must report instance IDs and receive concurrent requests.

## 15. Node.js lab: two backends reporting their identity

The snippet below is a **template learners create in a separate lab directory**, not a file written into the project.

```javascript
const http = require("node:http");

const port = Number(process.argv[2] || 9001);
const id = process.argv[3] || "A";
let active = 0;

http.createServer((req, res) => {
  active += 1;
  const atStart = active;

  if (req.url.startsWith("/api/health")) {
    res.writeHead(200, {"Content-Type": "text/plain"});
    res.end("ok\n");
    active -= 1;
    return;
  }

  const delayMs = req.url.includes("slow=1") ? 750 : 40;
  const task = setTimeout(() => {
    res.writeHead(200, {
      "Content-Type": "application/json; charset=utf-8",
      "X-Backend-ID": id
    });
    res.end(JSON.stringify({
      backend: id,
      uri: req.url,
      activeAtStart: atStart,
      delayMs
    }) + "\n");
    active -= 1;
  }, delayMs);

  res.on("close", () => {
    if (!res.writableEnded) {
      clearTimeout(task);
      active -= 1;
    }
  });
}).listen(port, "127.0.0.1", () => {
  console.log("Backend " + id + " listening on " + port);
});
```

Run in **two separate terminals**:

```bash
node backend-demo.js 9001 A
node backend-demo.js 9002 B
```

And send requests:

```bash
curl -i http://127.0.0.1:9001/api/items
curl -i http://127.0.0.1:9002/api/items
curl -i -H 'Host: lb.example.test' \
  'http://127.0.0.1:8080/api/items?slow=1'
```

`X-Backend-ID` shows which peer answered. If sent strictly sequentially, active counts return to 0 after every response, making `least_conn` look like round robin. To tell them apart, fire overlapping requests in an authorized lab while watching both Nginx logs and backend counters.

Node timers here simulate only delay; they do not faithfully represent CPU, databases, connection pools, or real workloads.

## 16. Two examples that run only on qualifying recent OSS versions

### A. Cookie affinity since 1.29.6

```nginx
# OSS >= 1.29.6 or supported Plus.
upstream session_pool {
    server 127.0.0.1:9001;
    server 127.0.0.1:9002;

    sticky cookie srv_id expires=1h httponly samesite=lax;
}

server {
    listen 127.0.0.1:8081;

    location /app/ {
        proxy_pass http://session_pool/;
    }
}
```

With `proxy_pass .../` ending in `/`, `/app/hello` normally arrives at the backend as `/hello`. In the lab, the app echoes its received URI for verification.

Use a cookie jar across two requests:

```bash
curl -i -c cookies.txt http://127.0.0.1:8081/app/hello
curl -i -b cookies.txt http://127.0.0.1:8081/app/hello
```

Inspect `Set-Cookie` and backend ID. **Two coincidental hits to the same backend do not prove stickiness**; check the cookie and run many requests, including peer failures. For public HTTPS, configure `Secure`/`SameSite` properly and remember affinity never replaces a shared session store.

### B. Updating upstream IPs via DNS since 1.27.3

```nginx
upstream dynamic_pool {
    zone dynamic_pool_zone 64k;
    resolver 10.0.0.53 valid=30s;

    server api.internal.example:8080 resolve;
}
```

DNS names and resolver IPs here are illustrative; real network entries are required to test. `resolve` refreshes IPs via DNS—it is neither equivalent to Plus's REST API for modifying weights/peers nor an active `/health` prober.

## 17. Plus example: classify line by line, never lump the whole block together

```nginx
# NGINX Plus, official upstream health-check module.
upstream plus_pool {
    zone plus_pool_zone 64k;
    least_conn;

    server 10.0.0.11:8080 max_conns=100 slow_start=30s;
    server 10.0.0.12:8080 max_conns=100 slow_start=30s;

    queue 200 timeout=10s;
}

server {
    listen 127.0.0.1:8080;

    location /api/ {
        proxy_pass http://plus_pool;
        health_check uri=/health interval=5s fails=2 passes=2;
    }
}
```

| Component | Classification |
| --- | --- |
| `zone` | Also available in modern OSS |
| `least_conn` | Also available in OSS |
| `max_conns` | Also available in OSS since 1.11.5 |
| `slow_start` | Remains Plus-only in current documentation |
| `queue` | Remains Plus-only in current documentation |
| `health_check` | Official Plus module |

This is an **identification example**—do not copy it onto standard OSS expecting `nginx -t` to pass. Even on Plus, it helps only when `/health` reflects true readiness and `max_conns`/`queue` fit the workload. The NGINX Plus API for dynamic peer management is a separate capability and is not automatically enabled merely by having `zone`.

## 18. Community modules: maintenance matters as much as features

If running older OSS yet needing active health probes, you can evaluate third-party `nginx_upstream_check_module`. Never copy a `check` syntax from an undated blog and attribute it to NGINX core.

Evaluation workflow:

1. Record exact Nginx version/build, package vendor, and target environment.
2. Pick an exact module commit/release, verify license, and check compatibility docs.
3. Check whether the module requires patching upstream core or loads dynamically.
4. Build an isolated artifact, test `nginx -t`, reload, graceful shutdown, and multiple workers.
5. Intentionally drop and restore a backend, measuring detection/exclusion timing.
6. Measure memory, CPU, logs, and crash risks; plan upgrades and rollbacks.
7. Document clearly in runbooks that the feature comes from an **external module**, not standard OSS.

Orchestrators like Kubernetes can also use readiness probes to stop sending traffic to unready pods. Still, orchestrator readiness **does not turn into Nginx's `health_check` directive**. Solutions differ in control plane, failover rules, and enforcement scope.

## 19. Decision matrix by business requirement

| Requirement | Sensible starting point | When to consider alternatives |
| --- | --- | --- |
| Split requests across 2 HTTP backends | OSS `upstream`, round robin/`least_conn` | Plus is unnecessary for basic balancing |
| IP-based session affinity | OSS `ip_hash` | NAT/CDN merges users; inspect Real IP |
| Cookie-based session affinity | OSS >= 1.29.6 with `sticky cookie` | Older OSS: upgrade, Plus, or external solution |
| Latency-aware peer selection | OSS >= 1.31.0 with `least_time` | Older stable builds do not support it |
| Upstream IPs changing via DNS | OSS >= 1.27.3 with `resolve` | Older builds need external discovery/reload |
| Passive failover | OSS `max_fails`/`fail_timeout` | Does not replace active probing |
| Periodic probing of status/header/body | Plus `health_check`/`match` | Or vetted external health controller/module |
| Gradual ramp-up of recovered peers | Plus `slow_start` | Or external weight management |
| Queue when no peer can be selected | Plus `queue` | Or application queues serving different goals |
| Modify peer list via NGINX REST API | NGINX Plus API | OSS `resolve`/reload uses a different mechanism |
| TCP/UDP load balancing | OSS `stream` when module is present | Plus if additional advanced capabilities are needed |
| Custom algorithm or specialized health logic | External module/OpenResty or another proxy | Audit ABI, security, and support |

No single option fits every organization. External modules cost build, testing, security patching, and debugging effort. Plus costs licensing and deployment alignment. Specific requirements and SLOs should drive the decision.

## 20. Logs and acceptance metrics

In `http`, you can log:

```nginx
log_format lb_diag
    '$remote_addr "$request" '
    'status=$status upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_connect_time="$upstream_connect_time" '
    'upstream_response_time="$upstream_response_time" '
    'request_time=$request_time';
```

`$upstream_addr` identifies the contacted peer (or multiple on retries). `$upstream_response_time` tracks upstream exchange time, and `$request_time` captures total request duration seen by Nginx. None of these variables prove “OSS vs. Plus,” nor guarantee backends have ample CPU or DB capacity.

To validate `least_conn`/`least_time`, compare:

- Error rates and timeout rates.
- P50/P95/P99 latency and total throughput.
- CPU, memory, queues, and active connections per backend.
- Distribution across fast/slow requests, bursts, and streaming.
- Behavior during peer outage/recovery and across reloads/worker scaling.
- For `sticky`, session continuity rate and failover behavior.
- For active health checks, probe endpoint false positives and false negatives.

Passing `nginx -t` is the start of acceptance testing, not the finish line.

## 21. Misconceptions to avoid

| Claim | Correction |
| --- | --- |
| “`least_conn` is Plus-only.” | False: OSS supports it. |
| “`least_time` is permanently Plus-only.” | No longer true since OSS 1.31.0. |
| “Cookie stickiness requires external modules on OSS.” | No longer true since OSS 1.29.6. |
| “Upstream `resolve` is only for Plus.” | No longer true since OSS 1.27.3. |
| “`max_conns`/`zone` are always Plus-only.” | False on modern OSS releases. |
| “`max_fails` is an active health check.” | False; it is passive failure handling. |
| “`zone` enables the REST API to edit peers.” | False; shared state differs from management APIs. |
| “`stream` does not run on OSS.” | Runs if the module is installed/compiled/loaded. |
| “Any GitHub module is built into OSS.” | False; must be integrated and tested. |
| “`unknown directive` always means missing license.” | Could be version, missing module, or wrong context. |
| “Stable 1.30.x automatically includes 1.31.0 features.” | False; check exact version numbers. |
| “Plus health checks guarantee a healthy app.” | Probe endpoints can still be misdesigned. |
| “One 200 response proves the algorithm works.” | Need load, latency, health, and complete logging. |

## 22. Review questions and suggested answers

**Question 1.** Using `least_conn`, `weight`, and passive failover for two backends. Is Plus required?

*Hint:* No. Those are foundational OSS capabilities on appropriate versions.

**Question 2.** OSS 1.26 rejects `server host:8080 resolve;` inside upstream. What is the likely reason?

*Hint:* Upstream `resolve` entered OSS in 1.27.3; 1.26 lacks that syntax/support in module history.

**Question 3.** OSS 1.30.x rejects `least_time header;` yet recent docs list it for OSS. Is that a contradiction?

*Hint:* No. `least_time` opened in OSS 1.31.0, not retroactively in 1.30.x stable.

**Question 4.** OSS 1.29.6 has cookie stickiness, so is `sticky learn ... sync` definitely non-commercial now?

*Hint:* No. `sync` remains marked commercial subscription in documentation.

**Question 5.** Does `max_fails=3` cause Nginx to send health probes when there is no traffic?

*Hint:* No. Passive failure handling requires real requests per module mechanics.

**Question 6.** Seeing `unknown directive "stream"`, does that prove you must buy Plus to balance TCP?

*Hint:* No. Check the stream module and context in your OSS binary.

**Question 7.** What issue can occur with `ip_hash` behind a CDN when Nginx only sees CDN IPs?

*Hint:* Many clients share one key and funnel onto one peer. Configure Real IP/trust boundaries or choose another affinity strategy.

**Question 8.** Does `zone app_zone 64k;` enable the NGINX Plus API in OSS?

*Hint:* No. Shared state does not create a management REST API.

**Question 9.** An OSS build includes a community module providing health checks. How should that capability's origin be documented?

*Hint:* Integrated third-party module; do not label it built-in OSS.

**Question 10.** A config uses `slow_start`, `health_check`, and `least_conn`. Which directives remain Plus-only?

*Hint:* `slow_start` and `health_check`; `least_conn` does not require Plus.

**Question 11.** `nginx -t` PASSES yet subsequent requests return `502`. Should you conclude “wrong license”?

*Hint:* No. Check upstream reachability, DNS, TLS, timeouts, and logs.

**Question 12.** Why shouldn't you buy Plus solely because an old blog says sticky is commercial-only?

*Hint:* Product feature availability has evolved across releases; check official version notes and verify on the real binary.

## 23. Checklist, conclusion, and references

- [ ] Clearly state the goal: algorithm, sticky sessions, health probing, queuing, DNS, or dynamic management API.
- [ ] Inspect the exact running binary: OSS/Plus, mainline/stable, and `nginx -V`.
- [ ] Cross-check OSS milestones: `resolve` **1.27.3**, `sticky` **1.29.6**, `least_time` **1.31.0**.
- [ ] Check module/ABI/context: `http`, `stream`, `upstream`, `location`, `main`.
- [ ] Do not confuse passive `max_fails` with active `health_check`.
- [ ] Do not confuse idle `keepalive` with active `max_conns`.
- [ ] Do not confuse `zone` or `resolve` with NGINX Plus's dynamic management API.
- [ ] If adopting an external module, verify origin, license, patches, build, security, and rollback.
- [ ] Run `nginx -t`, inspect effective config, and test real requests before rollout.
- [ ] Monitor per-peer logs/metrics, P95/P99 latency, error rates, failures, and session behavior.
- [ ] If using Plus, restrict management API access and verify subscription/version.
- [ ] For WebSockets/gRPC, verify protocol-specific modules; HTTP balancing does not apply identically to all transports.

**Conclusion:** NGINX Open Source already includes strong load-balancing features: round robin, `least_conn`, `ip_hash`, `hash`, `random`, shared state, and passive failover. Newer releases also incorporate formerly commercial features like `resolve`, `sticky`, and `least_time` at specific version milestones. NGINX Plus retains advanced operational capabilities including official active health checks, `slow_start`, `queue`, and peer management APIs. External modules can fill specialized gaps while increasing compatibility and security maintenance responsibilities.

**Proper classification workflow:** define the goal → check product/version → identify module → validate config → test behavior under realistic workload.

### References

- [NGINX — ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): syntax, version notes, and subscription scope.
- [NGINX — Using nginx as HTTP load balancer](https://nginx.org/en/docs/http/load_balancing.html): HTTP load-balancing methods.
- [NGINX — News 2026](https://nginx.org/2026.html): release schedule for 1.29.x, 1.30, and 1.31.
- [NGINX Community Blog — Open-sourced Session Persistence](https://blog.nginx.org/blog/nginx-oss-1-29-6-and-1-29-7-open-sourced-session-persistence-multipath-tcp-and-more): new sticky cookies in OSS.
- [NGINX — ngx_http_upstream_hc_module](https://nginx.org/en/docs/http/ngx_http_upstream_hc_module.html): official subscription active health checks.
- [NGINX Plus — Dynamic Configuration API](https://docs.nginx.com/nginx/admin-guide/load-balancer/dynamic-configuration-api/): managing peers via API and `state`.
- [NGINX — TCP and UDP Load Balancing](https://docs.nginx.com/nginx/admin-guide/load-balancer/tcp-udp-load-balancer/): `stream` module for L4.
- [GitHub — yaoweibin/nginx_upstream_check_module](https://github.com/yaoweibin/nginx_upstream_check_module): example community health-check module.
