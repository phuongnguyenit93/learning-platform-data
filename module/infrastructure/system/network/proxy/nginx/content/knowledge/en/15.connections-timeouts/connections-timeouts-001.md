# Distinguishing client-side keep-alive from upstream-side keep-alive

An Nginx reverse proxy may maintain **a long-lived connection with a browser**, yet open **a new TCP connection to the backend** for every request. The opposite scenario also occurs: a client sends individual requests over separate connections, while Nginx still reuses an already open idle connection to the backend. Therefore, a `Connection: keep-alive` line on the client side **does not prove** that Nginx is keeping HTTP connections open to the upstream.

In Nginx, the two connection directions are managed **independently**. Directives sharing the same name—`keepalive_timeout`, `keepalive_requests`, or `keepalive_time`—can appear in **two different modules and contexts**, with meanings that apply to two different sides. In addition, starting with **Nginx 1.29.7 (March 2026)**, the default HTTP proxy keep-alive behavior toward upstreams changed; older documentation and configurations must be read in the context of version differences.

This lesson belongs to the **Connections and timeouts** chapter of the `NETWORK_PROXY_NGINX` module. The module covers practical use of Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, TLS/HTTPS, as well as extended topics on caching, WebSocket, gRPC, access control, traffic limiting, logging, and diagnosing issues in front of backends. This lesson focuses on **the difference between HTTP keep-alive for client↔Nginx and Nginx↔upstream**, while providing configurations, measurements, and a self-contained lab you can verify.

After completing this lesson, you will be able to:

- Draw the **two groups of TCP/TLS connections** accurately and explain why they are not a single end-to-end socket path.
- Distinguish **HTTP keep-alive** from **TCP keepalive probes**, request timeouts, response streaming, and WebSocket.
- Read `keepalive_timeout`/`keepalive_requests`/`keepalive_time` correctly in `http/server/location` contexts versus `upstream`.
- Configure an upstream idle connection cache pool, understand **per-worker** limits, and distinguish the idle cache from active connection counts.
- Recognize the differences between Nginx **before 1.29.7** and **from 1.29.7 onward** regarding `proxy_http_version` and default upstream keepalive.
- Read `$connection`, `$connection_requests`, and `$upstream_addr` logs and prove in a lab that both connection directions are reused independently.
- Choose timeouts based on latency requirements, resources, multi-hop reverse proxies, SSE/WebSocket, and backend limits.

## 1. An HTTP request through Nginx has at least two connection hops

Suppose a user calls an API:

```text
Browser ──HTTPS──> Nginx reverse proxy ──HTTP──> Backend A
           (1)                              (2)
```

Hop **(1)** is Nginx's **client-side connection**: client to Nginx, which may use TLS and HTTP/1.1 or HTTP/2.

Hop **(2)** is the **upstream-side connection**: Nginx actively connects to the backend using the protocol configured with `proxy_pass`, which may be HTTP/1.1, HTTP/2 where version-supported, or HTTPS to the backend.

```mermaid
flowchart LR
    C["Client / Browser"] <-->|"Connection A<br/>client-side keep-alive"| N["Nginx<br/>reverse proxy"]
    N <-->|"Connection B1/B2...<br/>upstream keep-alive"| U["Backend / upstream"]
```

**Connections A and B are two separate sockets** that can exist and terminate at different times. Nginx receives a request, selects a backend, sends a new request over an upstream connection (existing or newly opened), and then sends the response back to the client.

This produces four independent scenarios:

| Client side | Upstream side | Behavior |
| --- | --- | --- |
| Keeps connection | Keeps connection | Subsequent requests may reuse both hops, though not necessarily the same backend |
| Keeps connection | Does not keep | Client keeps using the old socket; Nginx may open a new TCP connection to the backend per request |
| Does not keep | Keeps connection | Client opens a new socket; Nginx may reuse an upstream idle connection from the pool |
| Does not keep | Does not keep | Each request may incur connect/handshake overhead on both hops |

Nginx is not required to use **the same backend socket** for every request arriving on **the same client socket**. If the upstream has multiple servers and load balancing is distributing requests, the selected backend can differ even while the browser reuses its connection to Nginx.

### 1.1. "Keep-alive" means keeping the connection open after processing a request

In HTTP/1.1, connection persistence allows exchanging multiple sequential requests/responses over a single connection instead of closing TCP after each response. It helps reduce:

- TCP handshake overhead and, for HTTPS connections, TLS handshake overhead;
- Connection setup wait latency on consecutive requests;
- The number of new sockets created and closed;
- Some CPU, scheduler, and network resource usage.

However, keep-alive **does not** mean "every request is served immediately without opening a new connection." A connection can close due to idle timeouts, request limits, peer errors, configuration changes, overload, shutdown, or application policies.

### 1.2. There is no one-to-one relationship between a client socket and a backend socket

Suppose there are two users, C1 and C2:

```mermaid
sequenceDiagram
    participant C1 as Client 1
    participant C2 as Client 2
    participant N as Nginx
    participant B as Backend
    C1->>N: GET /a (client socket X)
    N->>B: GET /a (upstream socket Y)
    B-->>N: 200
    N-->>C1: 200
    Note over N,B: Y becomes idle in the upstream pool
    C2->>N: GET /b (client socket Z)
    N->>B: GET /b (may reuse Y)
    B-->>N: 200
    N-->>C2: 200
```

Client 2 can use the upstream connection that just served Client 1. The conditions are that it is idle, targets the appropriate destination, resides in a worker/cache eligible for reuse, the backend keeps the socket open, and Nginx has no configuration that forces connection closure.

**Do not confuse connection reuse with session affinity:** keep-alive does not guarantee that user C1 will stick to backend A, does not maintain login state, and does not replace cookies, tokens, or a shared session store.

## 2. Three "keepalive" terms to separate clearly

| Term | Protocol layer | Mechanism | What is it used for? |
| --- | --- | --- | --- |
| **HTTP client keep-alive** | HTTP/1.1 or corresponding HTTP connection model | Keeps client↔Nginx socket open to receive subsequent requests | Reduces client-side connect/TLS handshakes |
| **HTTP upstream keep-alive** | HTTP proxy / upstream | Keeps Nginx↔backend socket open after response completion for reuse | Reduces connect/TLS handshakes and backend socket churn |
| **TCP keepalive** | Operating system TCP | Sends probes when a socket is idle per TCP options | Detects dead TCP connections over time; not an HTTP pool |

The names look similar, but the directives are different:

```nginx
# HTTP client-side idle persistence (ngx_http_core_module):
keepalive_timeout 30s;

# HTTP upstream-side idle persistence (ngx_http_upstream_module):
upstream app_pool {
    server 127.0.0.1:9000;
    keepalive 16;
    keepalive_timeout 45s;
}

# Outbound TCP socket keepalive (ngx_http_proxy_module):
location / {
    proxy_pass http://app_pool;
    proxy_socket_keepalive on;
}
```

Do not treat `proxy_socket_keepalive on;` as a way to enable upstream HTTP connection pooling. It configures **SO_KEEPALIVE on the outbound TCP socket to the upstream**; that socket can still be closed after a response because of HTTP `Connection: close` or HTTP keepalive policies.

Similarly, the `listen ... so_keepalive=on` parameter applies TCP keepalive to the **incoming socket**; it is not how you set the HTTP client-side keep-alive idle timeout.

## 3. Client-side keep-alive: Nginx keeps connections from users

These directives usually live in `http`, `server`, or `location` contexts and belong to **ngx_http_core_module**:

```nginx
server {
    listen 8080;
    server_name app.example.test;

    keepalive_timeout 30s;
    keepalive_requests 200;
    keepalive_time 10m;

    location / {
        return 200 "OK\n";
    }
}
```

### 3.1. Client-side keepalive_timeout

`keepalive_timeout 30s;` governs how long **an idle client connection** stays open waiting for the next request.

Example:

```text
t = 0s: client sends GET /a, Nginx returns 200
t = 1s: response finishes, socket can enter idle state
t = 5s: client sends GET /b on the same socket (if still valid)
t = 6s: socket enters idle state again
t > 36s: if there is no new request, idle timeout may close the socket
```

These are **illustrative milestones**, not a guarantee that the operating system closes the socket to the exact millisecond. The client can also actively close earlier.

Syntax with the optional parameter:

```nginx
keepalive_timeout 30s 25s;
```

- First parameter: the idle timeout **Nginx enforces** on the client-side connection.
- Second parameter: the timeout value advertised via the `Keep-Alive: timeout=...` header in applicable HTTP/1.x cases.

The two values can differ. The hint header sent to the client **does not replace** Nginx's actual timeout policy, and you should not assume every browser interprets that header identically.

`keepalive_timeout 0;` in the HTTP core module disables keeping idle **client connections** open for reuse. It **does not automatically disable upstream keepalive**.

According to current `ngx_http_core_module` documentation, the client-side default is `keepalive_timeout 75s;`. In production, however, verify the effective configuration because distributions, templates, or ingress controllers may set a different value.

### 3.2. Client-side keepalive_requests

`keepalive_requests 200;` limits the number of requests that can be served over **a single client connection** before Nginx closes it at an appropriate point.

Do not confuse this:

- `keepalive_requests 200;` is **200 requests per connection**, not 200 requests per second.
- It is not rate limiting; to restrict request rate per IP/user, look at `limit_req` or quota mechanisms.
- A browser can open **multiple parallel connections**; total requests from the browser are not capped at 200.
- Multiplexed HTTP/2 connections have different stream semantics and lifecycle management than HTTP/1.1; do not mechanically equate one request to one new socket.

According to current documentation, the default value is `1000`; before Nginx 1.19.10, the default was `100`. The purpose of this limit is to periodically free memory associated with a connection; setting it to an effectively infinite or huge value can retain resources longer than intended.

### 3.3. Client-side keepalive_time

`keepalive_time 10m;` limits the maximum duration during which a connection can continue to be reused to process requests since the connection was established.

It differs from `keepalive_timeout`:

- `keepalive_timeout` considers **idle time between requests**.
- `keepalive_time` considers **accumulated service age of the connection**.
- `keepalive_requests` considers **number of processed requests**.

All three conditions can coexist; hitting any one threshold can prevent the connection from being kept for subsequent requests. According to current documentation, `keepalive_time` defaults to `1h` and was introduced in Nginx 1.19.10.

### 3.4. keepalive_min_timeout is a newer version option

Nginx 1.27.4 added client-side `keepalive_min_timeout`, controlling the minimum interval during which the server side does not close keep-alive connections for reuse or during graceful shutdown according to the documented mechanism.

This is not a minimum condition forcing the client to keep the socket open, nor does it replace `keepalive_timeout`. Use it only if you understand the graceful shutdown goal and have verified your Nginx version supports it; there is no need to add this directive to every configuration.

## 4. Upstream-side keep-alive: Nginx keeps connections to the backend

When `proxy_pass` forwards requests to an HTTP backend, Nginx can reuse a backend connection that is **idle** after a previous request. Inside an `upstream` block, the connection caching mechanism is controlled by **ngx_http_upstream_module**.

An explicit, readable configuration example:

```nginx
upstream app_pool {
    server 10.0.1.11:9000;
    server 10.0.1.12:9000;

    # Number of idle upstream connections that can be cached per worker.
    keepalive 16;

    # Lifecycle limits for reused upstream sockets.
    keepalive_timeout 45s;
    keepalive_requests 500;
    keepalive_time 10m;
}

server {
    listen 8080;
    server_name app.example.test;

    keepalive_timeout 25s;

    location /api/ {
        proxy_pass http://app_pool;

        # Explicit and compatible with versions older than 1.29.7.
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host app.example.test;
    }
}
```

Notes:

- `keepalive 16;` in **`upstream`** is not `keepalive_timeout 25s;` in **`server`**.
- `keepalive_timeout 45s;` in `upstream` controls **idle backend sockets**; it does not change the client idle timeout.
- `proxy_set_header Connection "";` makes Nginx **omit the Connection header** in this upstream request; suitable for HTTP/1.1 persistent upstream connections when clarity is desired.
- `proxy_http_version 1.1;` declares HTTP/1.1 for the Nginx→upstream leg, independent of the HTTP version on client→Nginx.
- The backend must also support persistent connections and not actively force closure after responses.
- The value `keepalive 16` is a lab/tuning example, **not a limit of 16 total connections of all states to the backend**.

### 4.1. Idle connection cache is per worker, not total connections

According to Nginx documentation:

> The `connections` parameter of `keepalive` sets the maximum number of **idle** connections to upstream servers that are preserved in the cache **of each worker process**.

Suppose:

```text
Nginx: 4 workers
upstream app_pool: keepalive 16
```

There can be up to roughly **4 × 16 = 64 idle connections** cached for the group under a simple model, but:

- **Connections currently active processing requests do not count toward the idle cache quota of 16.** Total active + idle connections can exceed 64.
- The idle cache is **per worker**; worker A does not automatically borrow an idle socket sitting in worker B's private cache.
- Different upstream groups, locations, `local` settings, and Nginx versions can affect how caches are shared.
- Nginx may close idle sockets via LRU when exceeding cache capacity; the backend may also close sockets sooner.
- The formula is not "total connections across the entire system." You must account for multiple Nginx instances, backend groups, active requests, and other proxy hops.

### 4.2. keepalive 16 does not cap backend concurrency at 16

A common misconception:

```nginx
upstream app_pool {
    server 127.0.0.1:9000;
    keepalive 16;
}
```

The configuration above **does not turn the backend into a server receiving at most 16 concurrent connections**. When 300 requests are being processed simultaneously, Nginx can still open far more than 16 active sockets, depending on load and other limits.

If you want to control active connections, look at `max_conns` on upstream servers where supported by your version/build, `limit_conn` on the client side where appropriate, backend limits, worker/FD limits, and admission/concurrency policies. Do not use `keepalive` as a semaphore for active requests.

### 4.3. Upstream keepalive_timeout, keepalive_requests, and keepalive_time

Inside `upstream`:

| Directive | Role on Nginx→backend | Current documented default |
| --- | --- | --- |
| `keepalive_timeout 60s;` | Time an **idle** upstream socket stays open in the cache | 60 seconds |
| `keepalive_requests 1000;` | Number of requests served over one upstream socket before closing | 1000 |
| `keepalive_time 1h;` | Accumulated service age limit of an upstream socket before retiring from reuse | 1 hour |
| `keepalive 16;` | Limit on **cached idle sockets per worker** per configuration | Version-dependent, see section 5 |

Do not treat `keepalive_timeout 60s;` as a deadline requiring the backend to finish processing a request within 60 seconds. A streaming response can last longer; it is governed by the corresponding read/write timeouts while **active**, not solely by the idle keepalive timeout.

### 4.4. Backend closes before Nginx's cache timeout

Suppose Nginx intends to keep upstream sockets idle for 60 seconds, but the backend only keeps HTTP keep-alive idle connections for 10 seconds. The backend has the right to close the socket after 10 seconds. When Nginx attempts to reuse it, it may find the socket closed and have to open a new connection or handle errors according to runtime conditions.

Therefore, when reuse appears unstable, check:

- Backend idle timeout (Node.js/Java/Python/Go/HTTP server).
- Intermediate load balancers or firewalls with their own idle timeouts.
- Whether the HTTP response includes `Connection: close` or other protocol constraints.
- Whether the backend returns a complete response body so response boundaries are clear.
- Whether sockets are being handled by the same Nginx worker/appropriate cache.

Timeout settings across hops must be coordinated; no single directive forces every layer to keep sockets open.

## 5. Version milestone: default change in Nginx 1.29.7

**This is a critical distinction when reading older Nginx articles.**

According to Nginx's announcement on **March 24, 2026**, Nginx **1.29.7** switched HTTP proxy defaults to **HTTP/1.1** and **enabled upstream keep-alive**, replacing older behavior that previously required manual configuration.

### 5.1. Before Nginx 1.29.7

A classic configuration for reusing HTTP upstream connections:

```nginx
upstream legacy_pool {
    server 127.0.0.1:9000;
    keepalive 16;
}

server {
    listen 8080;

    location / {
        proxy_pass http://legacy_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
    }
}
```

In older versions:

- The default HTTP proxy protocol before 1.29.7 was **HTTP/1.0**.
- Upstream keepalive caching was not enabled by default in related configurations.
- Operators typically declared `keepalive N;` in `upstream`, selected `proxy_http_version 1.1;`, and stripped `Connection: close` from upstream requests.
- Adding only `keepalive 16` while still sending `Connection: close` could cause the backend to close the socket after every response, failing to achieve reuse.

This is why many older examples always come with that **three-directive** pattern.

### 5.2. From Nginx 1.29.7 onward

According to current documentation:

- Default is `proxy_http_version 1.1;`.
- Upstream keepalive idle cache is enabled by default with a limit of **32 connections per worker** per the upstream module.
- Default value `keepalive 32 local;`, where `local` is a new option in 1.29.7 affecting cache sharing across locations.
- The classic pattern `proxy_http_version 1.1; proxy_set_header Connection "";` is often **no longer required solely to enable default keep-alive**, as Nginx applies the new behavior automatically unless overridden by directives that cause connection closure.

Summary table:

| Behavior | Before 1.29.7 | From 1.29.7 |
| --- | --- | --- |
| Default HTTP version to upstream via `proxy_pass` | 1.0 | 1.1 |
| Default upstream idle cache | Not automatically enabled in the modern manner | Enabled, limit 32/worker |
| Need `keepalive N` to enable pooling? | Usually yes | Not required if using defaults |
| Need `proxy_http_version 1.1` + strip `Connection close` to enable reuse? | Yes in common patterns | Usually unnecessary unless overridden |
| Can `keepalive N`/timeouts still be configured explicitly? | Yes, depending on directive/version | Yes |
| Can an older config explicitly disable reuse? | Yes | Yes; check overriding directives |

**Never conclude "running Nginx 1.29.7 means every request will reuse one backend socket."** The pool only retains eligible reusable sockets; backends or policies can still close connections, a worker might lack an idle socket, or a request may target another backend.

### 5.3. Meaning of the local parameter and keepalive 0

Current upstream documentation describes:

```nginx
upstream app_pool {
    server 127.0.0.1:9000;
    keepalive 32 local;
}
```

- `local` (from 1.29.7) restricts sharing cached keepalive connections **across locations** per the module's mechanism, even when upstream addresses match.
- Without `local`, a cached socket with the same upstream server address may be shared across locations under applicable conditions.
- `keepalive 0;` in newer versions supports disabling upstream idle connection caching for the specified group.

Do not copy `local` or `keepalive 0` into older unsupported versions without running `nginx -t`. Even when locations can share a cache in newer versions, **do not** assume a socket belongs to a specific user or session.

### 5.4. Safe approach when managing multiple versions

Before deciding whether to add or remove manual settings, check:

```bash
nginx -v
nginx -V
sudo nginx -t
sudo nginx -T
```

If you maintain multiple clusters or distributions, write explicit configurations compatible with the lowest supported version and test them. Do not guess based on an old blog post or only your development machine's version.

## 6. The Connection header is hop-by-hop, not end-to-end across a proxy

In HTTP/1.1, the `Connection` header describes the policy of the **current connection**.

Example request from a browser:

```http
GET /api/items HTTP/1.1
Host: app.example.test
Connection: keep-alive
```

When Nginx receives the request, the `Connection` header belongs to the **browser→Nginx** connection. Nginx constructs its own upstream request and sets `Connection` appropriately for the backend.

```nginx
location /api/ {
    proxy_pass http://app_pool;

    proxy_http_version 1.1;
    proxy_set_header Connection "";
}
```

The value `""` causes Nginx **not to send that header** to the upstream in this configuration pattern. With HTTP/1.1, connections can be persistent by default unless a close signal or other condition applies.

This differs from forwarding it verbatim:

```nginx
# Do not do this just to preserve whatever header the client sent:
# proxy_set_header Connection $http_connection;
```

A client might send `Connection: close` or another hop-by-hop value. Forwarding the client's header verbatim lets data from another hop dictate backend connection control, which can break proxy correctness, cause protocol errors, or disable reuse.

### 6.1. HTTP/1.1 is persistent by default, yet the backend can still close

When using HTTP/1.1 with clear response framing (such as `Content-Length`, valid chunked transfer encoding, or another determinable body representation), the backend can keep the socket open for the next request.

If the backend returns:

```http
HTTP/1.1 200 OK
Content-Length: 2
Connection: close

OK
```

then the upstream-side socket will be closed after the response according to the header's semantics. `keepalive 16;` in Nginx does not force the backend to ignore that close intent.

If a response requires reading until **EOF** to know where the body ends, the socket generally cannot be reused like an HTTP/1.1 response with explicit body framing. This is another reason to test the application and protocol rather than only Nginx syntax.

### 6.2. proxy_set_header has block-level inheritance rules

Consider this configuration:

```nginx
http {
    proxy_set_header Host app.example.test;
    proxy_set_header Connection "";

    server {
        listen 8080;

        location /api/ {
            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://app_pool;
        }
    }
}
```

A `location` that declares any new `proxy_set_header` **does not automatically inherit all `proxy_set_header` directives from parent levels**. Therefore, merely adding a request ID can inadvertently drop the `Connection ""` or `Host` rules you assumed were present.

Design practice: declare the full set of required proxy headers directly inside the location, or use a controlled include snippet; verify the final effective config with `nginx -T` and inspect the headers actually received by the backend. On older Nginx versions, this inheritance pitfall is frequently why upstream keepalive fails even when `upstream` has `keepalive`.

## 7. Two keepalive_timeout directives share a name but have different contexts

Direct comparison:

```nginx
http {
    # Client ↔ Nginx: ngx_http_core_module.
    keepalive_timeout 25s;

    upstream api_pool {
        server 127.0.0.1:9000;

        # Nginx ↔ upstream: ngx_http_upstream_module.
        keepalive 16;
        keepalive_timeout 50s;
    }

    server {
        listen 8080;
        location / {
            proxy_pass http://api_pool;
        }
    }
}
```

| Question | `keepalive_timeout 25s` in `http` | `keepalive_timeout 50s` in `upstream` |
| --- | --- | --- |
| Which socket? | Browser/client ↔ Nginx | Nginx ↔ backend |
| Which connection is kept? | Client connection after response | Upstream connection after response |
| Who can close early? | Browser, LB/CDN before Nginx, Nginx | Backend, LB/mesh between Nginx-backend, Nginx |
| Does it limit active requests? | No | No |
| Is it a backend response timeout? | No | No |
| Does changing 25s make upstream use 25s? | No | No |
| Does changing 50s force the browser open for 50s? | No | No |

Logical example:

- Client sits idle for 30 seconds after a response → Nginx may have already closed the **client connection** due to the 25s limit.
- Backend socket sits idle for 30 seconds → it may still remain in the **upstream pool** thanks to the 50s timeout if the backend hasn't closed it and the cache has space.
- Client opens a new socket and sends a request → Nginx can still reuse the existing backend socket.

This clearly illustrates that **client reconnect does not imply upstream reconnect**.

## 8. Client-side HTTP/2 and HTTP/3 do not turn upstream into HTTP/2

One HTTP/2 connection can carry **multiple concurrent streams/requests**. Browsers typically use one or a few long-lived TLS connections for many resources.

```mermaid
flowchart LR
    C["Browser<br/>1 HTTP/2 connection"] --> N["Nginx"]
    N -->|"HTTP/1.1 upstream socket A"| B1["Backend 1"]
    N -->|"HTTP/1.1 upstream socket B"| B1
    N -->|"HTTP/1.1 upstream socket C"| B2["Backend 2"]
```

Client-side HTTP/2 connections and HTTP upstream connections **do not have a one-to-one ratio**:

- One HTTP/2 connection can carry many simultaneously executing requests.
- When the upstream uses HTTP/1.1, concurrent requests typically need separate active connections (do not assume streams share a single active HTTP/1.1 socket).
- When the backend finishes responding, eligible sockets can be placed into the upstream idle cache.
- Backend selection also depends on `upstream`/load balancing, not on the stream count on the client connection.
- HTTP/3 uses QUIC, not the same kind of client TCP connection; assuming "one browser has one TCP socket to Nginx" does not apply to HTTP/3.

Recent Nginx versions may support `proxy_http_version 2` under applicable conditions/modules, but **the upstream hop protocol is an independent choice**, not automatically inherited from client-side HTTP/2 or HTTP/3.

### 8.1. HTTP/2 stream limits are not the upstream keepalive pool

For instance, the number of concurrent streams on an HTTP/2 connection can be affected by HTTP/2 configuration and client/server SETTINGS. That controls **HTTP/2 stream concurrency**, unlike `keepalive 16` which is an **idle upstream socket cache**.

Do not calculate:
`1 client HTTP/2 connection = 1 upstream connection`.

Instead, measure request concurrency, backend active connections, idle connections, and total Nginx FDs.

## 9. Keep-alive with TLS, load balancing, and multiple proxies

### 9.1. Client side is HTTPS; upstream side can be HTTP or HTTPS

```nginx
upstream secured_backends {
    server 10.0.1.11:9443;
    server 10.0.1.12:9443;
    keepalive 16;
}

server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/certs/app-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/app-privkey.pem;

    keepalive_timeout 25s;

    location / {
        proxy_pass https://secured_backends;

        proxy_http_version 1.1;
        proxy_set_header Connection "";

        # Configure upstream TLS to match the real backend PKI.
        proxy_ssl_server_name on;
        proxy_ssl_name internal-api.example.test;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;
    }
}
```

Keeping Nginx→upstream HTTPS sockets open avoids repeated TCP/TLS handshakes, yet **does not remove the need to verify the upstream connection's certificate when the socket is established**. The hostname `internal-api.example.test`, CA path, and certificates are examples; they must match each real backend's TLS identity. Proxy keepalive does not imply end-to-end HTTPS if another hop still uses plain HTTP.

### 9.2. Each hop has its own timeouts and sockets

With the topology:

```text
Browser --HTTPS--> CDN --HTTPS/HTTP--> Nginx --HTTP--> Backend
```

there may be:

- Browser↔CDN keep-alive policy.
- CDN↔Nginx keep-alive policy.
- Nginx↔Backend upstream keep-alive policy.
- Intermediate firewall/load balancer idle timeouts.
- Backend framework timeouts.

If browsers report frequent reconnects, Nginx↔backend keep-alive is not necessarily broken. If the backend logs thousands of new TCP accepts, browsers are not necessarily opening new sockets—CDN↔Nginx might be stable while Nginx↔backend lacks reuse.

**Analyze each hop before tuning timeouts.**

### 9.3. Keepalive does not pin users to a backend

```nginx
upstream app_pool {
    least_conn;
    server 10.0.1.11:9000;
    server 10.0.1.12:9000;
    keepalive 32;
}
```

`least_conn` selects a server based on active connections/weights per its algorithm; the keepalive cache only helps reuse idle sockets to **the appropriately selected server**. It does not create sticky sessions by cookie or IP.

For stateful APIs, you need separate session and failover mechanisms. Changing the keepalive pool does not fix "users lose login state because requests go to another node."

## 10. Complete configuration: separating client and upstream per endpoint

Example HTTP reverse proxy deployment in a test network with two backends:

```nginx
http {
    upstream api_pool {
        least_conn;

        server 10.0.1.11:9000 max_fails=2 fail_timeout=10s;
        server 10.0.1.12:9000 max_fails=2 fail_timeout=10s;

        keepalive 32;
        keepalive_timeout 45s;
        keepalive_requests 1000;
        keepalive_time 30m;
    }

    server {
        listen 8080;
        server_name api.example.test;

        # Manages idle connections from clients only.
        keepalive_timeout 25s;
        keepalive_requests 500;
        keepalive_time 10m;

        location /api/ {
            proxy_pass http://api_pool;
            proxy_http_version 1.1;

            # Avoid forcing backend close after every response.
            proxy_set_header Connection "";
            proxy_set_header Host api.example.test;
            proxy_set_header X-Request-ID $request_id;

            # Timeouts while executing an active upstream request.
            proxy_connect_timeout 2s;
            proxy_send_timeout 10s;
            proxy_read_timeout 30s;
        }
    }
}
```

### 10.1. Layer-by-layer explanation

1. `keepalive_timeout 25s` in `server`: keeps **idle client sockets** open up to the corresponding limit.
2. `keepalive_requests 500` and `keepalive_time 10m` in `server`: limits client-side connection lifetime by request count and connection age.
3. `keepalive 32` in `upstream`: maximum **idle backend connections** per worker for the applicable group/cache.
4. `keepalive_timeout 45s` in `upstream`: idle duration of cached backend sockets.
5. `keepalive_requests 1000`/`keepalive_time 30m` in `upstream`: lifetime limits for Nginx↔backend sockets.
6. `proxy_http_version 1.1` and `Connection ""`: explicitly selects HTTP/1.1 persistent behavior, especially clear for older versions.
7. `proxy_connect_timeout`/`proxy_send_timeout`/`proxy_read_timeout`: apply to **active attempts**, not the idle cache.

These numbers are **learning examples**, not optimal configurations for every system. Base your settings on SLOs, traffic, file descriptor limits, backend idle timeouts, and Nginx resources.

### 10.2. A quick decision table

| Goal / symptom | What to check first? |
| --- | --- |
| Browser frequently opens new TCP/TLS connections for new requests | Client-side `keepalive_timeout`, browser, CDN/LB before Nginx |
| Nginx logs show client connection reuse, but backend logs constant accepts | Upstream `keepalive`, HTTP version, `Connection`, backend idle timeout |
| Very large number of idle backend sockets | Upstream `keepalive N`, worker/instance count, upstream `keepalive_timeout` |
| Raised `keepalive 1000`, but backend still caps at 100 active connections | Idle cache does not cap active connections; check concurrency/admission/backends |
| Backend responds slowly and Nginx returns 504 | `proxy_read_timeout`, upstream app latency, retries; not idle keepalive timeout |
| Many concurrent HTTP/2 requests open many backend sockets | Can be normal with HTTP/1.1 upstream; measure active streams/requests |
| WebSocket disconnects after 60 seconds of silence | `proxy_read_timeout`/heartbeat, not standard idle HTTP keepalive |
| Reused upstream socket fails because backend closed early | Align relative idle timeouts, error/retry handling, and inter-hop connections |
| Want to detect dead TCP sockets | TCP `so_keepalive`/`proxy_socket_keepalive`; do not confuse with HTTP idle reuse |

## 11. Active timeouts differ from idle timeouts

A common mistake is thinking "backend keeps connections for 45 seconds means an API running 50 seconds will fail." That is **incorrect if 45 seconds is the upstream keepalive idle timeout**.

Example:

```nginx
upstream api_pool {
    server 127.0.0.1:9000;
    keepalive 16;
    keepalive_timeout 45s;
}

server {
    listen 8080;

    keepalive_timeout 20s;

    location / {
        proxy_pass http://api_pool;
        proxy_read_timeout 90s;
        send_timeout 30s;
    }
}
```

| Point in time | Related directive |
| --- | --- |
| Browser **finished receiving** response and Nginx waits for next request | Client `keepalive_timeout 20s` |
| Upstream **finished returning** response and Nginx waits for another request | Upstream `keepalive_timeout 45s` |
| Nginx is **waiting for backend to send response data** | `proxy_read_timeout 90s`, measured between successive reads |
| Nginx is **sending response to a slow client** | `send_timeout 30s`, measured between successive writes |
| Nginx is **establishing TCP to backend** | `proxy_connect_timeout` |
| Nginx is **sending request body to backend** | `proxy_send_timeout` |
| Nginx is waiting for **client to send request headers** | `client_header_timeout` |
| Nginx is waiting for **client to send request body** | `client_body_timeout` |

**An idle keep-alive timeout begins taking effect after a connection finishes processing and enters the waiting-for-reuse state**; it does not limit the total processing time of an active request.

### 11.1. proxy_read_timeout is generally not a total request deadline

`proxy_read_timeout 90s;` sets the wait interval between upstream read operations. An SSE stream sending a heartbeat every 20 seconds can stay open longer than 90 seconds. That does not violate `proxy_read_timeout` as long as the backend keeps supplying data as required.

Conversely, if the backend stays **silent** longer than the timeout interval, Nginx may disconnect even if the TCP socket has not been closed. That is an active read timeout error, not an upstream idle keepalive timeout.

### 11.2. Client-side send_timeout is not client keepalive_timeout

`send_timeout` governs sending the response **while the request is active**. An extremely slow client reading a response can trigger an Nginx send timeout, whereas a client that has finished reading the response and sends no further requests relates to `keepalive_timeout`.

Do not raise `keepalive_timeout` to fix slow clients receiving large files; examine bandwidth, backpressure, buffering, and `send_timeout`.

### 11.3. Request body and response buffering are not an idle connection pool

`proxy_buffering` controls reading/holding the **response body** from upstream; `proxy_request_buffering` controls receiving/holding the **request body** from the client. They do not replace `keepalive` in `upstream`.

Buffering can affect when the backend finishes its response and the socket becomes idle, especially with slow clients; however, **body buffers** and the **idle connection cache** are two separate mechanisms.

## 12. Self-contained lab: proving both keep-alive directions operate independently

This lab requires only Nginx on loopback—no Node.js/Python needed. It uses:

- `127.0.0.1:19080`: mock Nginx HTTP backend, outputting the ID of **the socket seen by the backend**.
- `127.0.0.1:18080`: front Nginx **allowing client keep-alive** and reusing upstream.
- `127.0.0.1:18081`: front Nginx **disabling client-side keep-alive** while still able to reuse upstream.
- An upstream group with `keepalive 16`; location `/reuse` sends an empty `Connection` so the backend is reused, while location `/close-upstream` explicitly sends `Connection: close` as a control case.

**Prerequisites:** use a dedicated lab Nginx instance or unused ports; the configuration blocks below belong inside the `http` context; do not place debug labs on public production listeners. In a lab with multiple workers, upstream socket reuse is **not guaranteed** on every request because the cache is per-worker; if consistent results are needed, run a dedicated lab instance with `worker_processes 1;` in the **lab instance's own main configuration context**, rather than modifying production Nginx just to test.

### 12.1. Upstream and log configuration

```nginx
# Place the following blocks inside http {} of your lab Nginx.

upstream demo_keepalive {
    server 127.0.0.1:19080;

    keepalive 16;
    keepalive_timeout 45s;
    keepalive_requests 1000;
}

log_format frontend_ka
    'client_socket=$connection client_requests=$connection_requests '
    'request="$request" status=$status '
    'upstream="$upstream_addr" upstream_connect_time="$upstream_connect_time" '
    'request_time=$request_time';

log_format backend_ka
    'backend_socket=$connection backend_requests=$connection_requests '
    'request="$request" peer=$remote_addr status=$status';
```

`$connection` is the sequential **connection number inside the logging Nginx instance**, and `$connection_requests` shows the number of requests served over that connection.

- In the **frontend access log**, these variables refer to the **client→frontend** socket.
- In the **backend access log**, the same variable names refer to the **frontend→backend** socket.
- Do not compare the two `$connection` numbers across hops as if they must match: even within the same Nginx instance, they are **two independent sockets**.

### 12.2. HTTP backend returning connection ID

```nginx
server {
    listen 127.0.0.1:19080;
    server_name backend.local;

    keepalive_timeout 60s;
    access_log /var/log/nginx/ka-backend.log backend_ka;

    location / {
        default_type text/plain;
        return 200 "backend_connection=$connection\nbackend_connection_requests=$connection_requests\nrequest_uri=$request_uri\n";
    }
}
```

If the front Nginx reuses the same upstream socket, the backend can return:

```text
backend_connection=17
backend_connection_requests=1
request_uri=/reuse?a=1
```

and then on another request:

```text
backend_connection=17
backend_connection_requests=2
request_uri=/reuse?a=2
```

Two responses sharing `backend_connection=17` with an incrementing `backend_connection_requests` prove that the backend sees **the same HTTP connection** used for subsequent requests. The number `17` is only an example: actual IDs depend on the environment.

### 12.3. Frontend A: keeping client and upstream connections

```nginx
server {
    listen 127.0.0.1:18080;
    server_name ka.example.test;

    keepalive_timeout 30s;
    keepalive_requests 200;
    access_log /var/log/nginx/ka-frontend.log frontend_ka;

    location /reuse {
        proxy_pass http://demo_keepalive;
        proxy_http_version 1.1;
        proxy_set_header Host backend.local;
        proxy_set_header Connection "";
    }

    location /close-upstream {
        proxy_pass http://demo_keepalive;
        proxy_http_version 1.1;
        proxy_set_header Host backend.local;

        # Control test only: ask backend to close after response.
        proxy_set_header Connection close;
    }
}
```

This is an intentional example demonstrating that `Connection close` in the **upstream request** affects the **frontend→backend** leg, without saying anything on its own about keeping the browser→frontend socket.

### 12.4. Frontend B: closing client connections while potentially keeping upstream

```nginx
server {
    listen 127.0.0.1:18081;
    server_name ka.example.test;

    # Disable client-side idle connection reuse on this listener.
    keepalive_timeout 0;

    access_log /var/log/nginx/ka-frontend-no-client-ka.log frontend_ka;

    location /reuse {
        proxy_pass http://demo_keepalive;
        proxy_http_version 1.1;
        proxy_set_header Host backend.local;
        proxy_set_header Connection "";
    }
}
```

Even though listener 18081 closes the client connection after the response, the `demo_keepalive` upstream group can still keep backend connections idle; it is not automatically disabled by `keepalive_timeout 0` at the `server` level.

### 12.5. Loading config and testing multiple URLs in one curl invocation

After confirming the lab Nginx is configured properly and has no conflicting ports/log paths:

```bash
sudo nginx -t
sudo nginx -s reload
```

Test multiple HTTP/1.1 requests to the same origin in a single curl process without adding `-H 'Connection: close'`:

```bash
curl --http1.1 -v \
  -H 'Host: ka.example.test' \
  'http://127.0.0.1:18080/reuse?a=1' \
  'http://127.0.0.1:18080/reuse?a=2' \
  'http://127.0.0.1:18080/reuse?a=3'
```

In verbose output, `curl` may report **reusing the connection to the frontend** across URLs. In the frontend access log, check:

```text
client_socket=12 client_requests=1 ...
client_socket=12 client_requests=2 ...
client_socket=12 client_requests=3 ...
```

This is an **illustrative** log. Actual numbers may vary; what to observe is **same client_socket, increasing counter**.

The backend may return the same `backend_connection` with incrementing `backend_connection_requests` if all requests hit the same worker/cache and the backend keeps the socket open. If reuse isn't seen on every attempt, **do not immediately assume a broken config**: inspect worker count, backend responses, locations, idle pool state, and request timing.

### 12.6. Disabling client keepalive does not force backend reconnect

```bash
curl --http1.1 -v \
  -H 'Host: ka.example.test' \
  'http://127.0.0.1:18081/reuse?a=1' \
  'http://127.0.0.1:18081/reuse?a=2' \
  'http://127.0.0.1:18081/reuse?a=3'
```

With `keepalive_timeout 0` on listener 18081, the client will need a new connection for the next request after the response under normal conditions. However, the backend can still report the **same backend_connection** across requests because the worker's upstream cache is still holding the socket.

This is direct evidence for the statement:

> **Disabling client keep-alive does not mean disabling upstream keep-alive.**

### 12.7. Keeping client while requesting backend socket closure

```bash
curl --http1.1 -v \
  -H 'Host: ka.example.test' \
  'http://127.0.0.1:18080/close-upstream?a=1' \
  'http://127.0.0.1:18080/close-upstream?a=2' \
  'http://127.0.0.1:18080/close-upstream?a=3'
```

The frontend can continue using **one client socket** if requests/responses complete validly, yet the backend is asked to close the connection after each response, so you can observe **different `backend_connection` values**, with `backend_connection_requests=1` under normal conditions.

This is evidence for the statement:

> **Keeping client keep-alive does not guarantee keeping upstream keep-alive.**

Note: in an Nginx instance with multiple workers, logs from different workers may interleave; to evaluate properly, use request IDs, timestamps, and sufficient repeated test runs.

### 12.8. Testing the backend directly and comparing with frontend

```bash
curl --http1.1 -v \
  -H 'Host: backend.local' \
  'http://127.0.0.1:19080/test?a=1' \
  'http://127.0.0.1:19080/test?a=2'
```

This test shows that **the backend itself supports HTTP keep-alive** when its client is curl. However, that **does not prove** the frontend Nginx is reusing backend sockets. You must measure both sides before concluding.

### 12.9. Verification triad required together

| Measurement | Meaningful result | What it cannot prove alone |
| --- | --- | --- |
| Frontend `$connection` and `$connection_requests` | Whether the client connection is reused | Does not tell if the backend connection is reused |
| Backend `$connection` and `$connection_requests` | Whether one Nginx→backend socket serves multiple requests | Does not tell if the client uses HTTP/2 or reuses sockets |
| Frontend `$upstream_connect_time` | Upstream connect time in the attempt | Low/0 value is **not enough** to prove reuse without backend logs |

## 13. Production observation: distinguishing client sockets and upstream sockets

In an Nginx reverse proxy, you can use a log format such as:

```nginx
log_format connections_trace
    'request_id="$request_id" '
    'conn=$connection conn_requests=$connection_requests '
    'status=$status method="$request_method" '
    'upstream="$upstream_addr" '
    'upstream_connect="$upstream_connect_time" '
    'upstream_status="$upstream_status" '
    'upstream_response="$upstream_response_time" '
    'request_time=$request_time';

access_log /var/log/nginx/connections-trace.log connections_trace;
```

### 13.1. Three kinds of signals to distinguish

**Signal 1 — Frontend connection reuse:** Consecutive requests share the same `$connection` and show increasing `$connection_requests` in logs on the same Nginx worker/instance.

**Signal 2 — Upstream connection reuse:** The backend sees one socket from Nginx serving multiple requests, or backend connection setup/accept counts drop under a comparable workload. Looking at `$upstream_addr` alone is insufficient because **the same backend IP:port does not mean the same socket**.

**Signal 3 — User impact:** Latency/TTFB, TCP/TLS handshake counts, CPU, socket open/close rates, and 502/504 errors. This is the actual operational impact of reuse configuration; having reuse may still yield minimal latency improvement if backend business logic is slow.

### 13.2. A single access log is usually insufficient to identify backend sockets

`$connection` in the reverse proxy's log is the **client-side connection ID**. It is **not directly the ID of the upstream socket** chosen by Nginx. `$upstream_addr` shows the attempted backend address; it does not distinguish reuse from a new connection to the same IP.

Better ways to prove reuse:

- Log connection ID/remote peer on the **backend HTTP server**, then correlate via request ID.
- Check `accept()`/TCP established/new connection counts in observable telemetry.
- Measure upstream connect time before/after changes, treating near-zero values as a **supporting indicator**, not sole proof.
- Inspect socket counts using appropriate OS tools in lab/admin environments without reading out-of-scope configurations.

### 13.3. Data across multiple Nginx workers

When multiple workers receive traffic:

- Each worker has its own idle cache according to module/version behavior.
- A new client request may land on a different worker than the previous request.
- One worker having an idle socket to backend A does not guarantee another worker has a similar socket.
- `keepalive N` multiplied by workers/instances affects total idle sockets.
- Logs across multiple workers can interleave and appear out of client-observed order.

In quantitative labs, using a single worker can reduce randomness; in production, **do not reduce worker count just to raise the reuse ratio** if doing so hurts throughput.

## 14. Resources, costs, and trade-offs of upstream keep-alive

### 14.1. Benefits

- Reduces TCP connections to the backend.
- With HTTPS upstreams, reduces TLS handshakes.
- Reduces CPU and new socket handling overhead on the backend.
- Can reduce latency/TTFB for short requests with frequent repeated calls.
- Lets Nginx utilize ready connections when requests target the same peer.

### 14.2. Costs

- Keeping idle sockets consumes file descriptors on both Nginx and the backend.
- Retains TCP/TLS state, memory, and per-connection resources.
- Many workers, upstream groups, and Nginx instances multiply idle socket counts.
- Overly large pools shrink the FD budget available for **active connections** and new requests.
- If backends or firewalls close idle sockets early, reuse can become unstable and requires proper error handling.

### 14.3. Simple resource estimation

Suppose you have:

```text
8 Nginx workers / instance
3 Nginx instances
2 upstream groups
keepalive 32 (idle cache per worker per group in this example)
```

Upper-bound idle socket estimate in a simple model where each group has an independent cache:

```text
8 × 3 × 2 × 32 = 1,536 idle upstream sockets
```

This is an **illustrative estimate, not a measurement or guarantee**. Actual counts may be lower due to insufficient traffic, closed sockets, or different cache scopes/versions; total active + idle connections can also be higher. If there are multiple backend peers, cached connections to peers usually **share the group/worker cache quota**, rather than automatically giving "32 per backend" within one upstream group.

When capacity planning, count FDs for **both socket ends** in Nginx: client sockets and upstream sockets; plus files, logs, and worker internals. `worker_connections` also reflects total connections a worker can open, not maximum client requests independent of upstream sockets.

### 14.4. When to reduce cache size or timeouts?

Consider lowering `keepalive N` or upstream idle timeout if:

- Backends have many ephemeral instances and low QPS per backend.
- Idle connections approach FD limits while active requests are starved.
- Backends have low connection limits and there are many Nginx instances.
- Short firewall/load balancer idle timeouts frequently close sockets.
- Reducing connection churn yields no latency benefit while keeping sockets open too long.

However, setting it too small can force repeated TCP/TLS handshakes on every burst, increasing CPU and tail latency. **Do not optimize around a fixed magic number:** measure churn, latency, active/idle connection counts, and backend cost.

## 15. Distinguishing WebSocket, SSE, and gRPC from HTTP keep-alive

### 15.1. WebSocket is a long-lived active connection, not idle HTTP keepalive

Once HTTP/1.1 Upgrade succeeds, Nginx switches to a WebSocket tunnel. This connection can transmit frames repeatedly and is **active under the WebSocket protocol**, not an idle HTTP socket waiting for the next request.

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

server {
    listen 8080;

    location /ws/ {
        proxy_pass http://127.0.0.1:9001;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_read_timeout 3600s;
    }
}
```

WebSocket configuration has specific **Upgrade/Connection** goals. Do not mechanically replace `proxy_set_header Connection $connection_upgrade;` with `Connection ""` simply because you want upstream keepalive for normal APIs.

When a WebSocket has no data, `proxy_read_timeout` and ping/pong/heartbeats determine whether it stays alive; do not confuse a tunnel timeout with `keepalive_timeout` for idle sockets after an HTTP response.

### 15.2. SSE is a long-running HTTP response

SSE uses `text/event-stream`. An SSE response is actively being sent over HTTP and can remain open for many minutes; during that time, the upstream connection is **actively serving a request**, not sitting in the idle keepalive cache.

```nginx
location = /events {
    proxy_pass http://127.0.0.1:9002;
    proxy_http_version 1.1;
    proxy_set_header Connection "";

    proxy_buffering off;
    proxy_read_timeout 90s;
}
```

`proxy_buffering off` delivers events sooner; it is not how you enable upstream keepalive. After the stream finishes normally, the socket may be considered for reuse if protocol and peer behavior allow. While long streams remain open, budget for **active connections**, not just the idle cache.

### 15.3. gRPC uses a different module

With `grpc_pass`, Nginx uses HTTP/2 and gRPC/HTTP2 stream/connection management. Directives such as `grpc_read_timeout`, `grpc_send_timeout`, and gRPC module settings play their respective roles; do not copy `proxy_http_version 1.1`/`proxy_set_header Connection ""` from HTTP `proxy_pass` into gRPC and assume keepalive is configured properly.

Similarly, Nginx `stream` (TCP/UDP proxy) has its own lifecycle/session and timeouts; **HTTP upstream keepalive** is not a universal directive for every protocol in every context.

## 16. Common issues and diagnostic directions

| Symptom | Possible cause | Check / resolution |
| --- | --- | --- |
| Browser reuses connections, but backend TCP accepts grow per request | Upstream HTTP/1.0, `Connection: close`, missing idle cache on old versions | Check version, `proxy_http_version`, `proxy_set_header`, `keepalive` |
| Client opens new TCP/TLS per request | Short client keepalive timeout, LB/CDN closing, client actively closing | Check frontend `$connection`/`$connection_requests` logs and path before Nginx |
| Backend sockets reused, yet frontend always reconnects | Client-side timeout is 0 or client closes, upstream cache still active | Expected independent behavior; do not alter backend before understanding symptom |
| `keepalive 16` set, but backend has 100 active connections | 16 only caps idle cache per worker | Use appropriate concurrency controls; do not treat keepalive as max active |
| More than 16 idle sockets across cluster | Per-worker cache, multiple instances/groups | Multiply across workers/instances and check version |
| Backend closes socket after 10s despite upstream timeout 60s | Backend/LB has shorter timeout | Align both ends, check backend `Connection` header |
| Added `keepalive 32`, yet latency did not improve | Backend latency dominates, requests hit many peers, or sockets aren't reused | Measure backend connection identity, TTFB, handshake counts |
| Proxy returns 502 after reusing an idle socket | Socket already closed by peer/LB, network issue, retry policy | Compare backend timeouts, error log, keepalive cache, `proxy_next_upstream` |
| `proxy_read_timeout` drops a stream | Backend silent too long between data sends | Heartbeat/adjust read timeout; do not increase idle keepalive |
| `keepalive_timeout 0` in `server`, yet backend still shows reuse | Only disables **client-side** keepalive | Valid behavior; inspect upstream separately |
| `keepalive_timeout 0` in `upstream` errors or behaves differently | Different version/context, misunderstood semantics | Check HTTP core vs upstream module and version |
| New Nginx still sends `Connection: close` upstream | Explicit inherited/overridden config or backend closing | Check `nginx -T`, actual location, headers sent to backend |
| Old Nginx has no reuse despite HTTP/1.1-capable backend | Proxy HTTP version defaults to 1.0, rules not declared | Add explicit version-compatible configuration |
| HTTP/2 client uses one socket, yet many backend sockets open | Client-side stream multiplexing, HTTP/1.1 upstream | Normal under high concurrency; measure active requests |
| Client HSTS/TLS stable, yet upstream HTTPS reconnects constantly | Upstream keepalive missing/not reused, backend TLS timeout | Check upstream handshake/connection metrics and CA/SNI |
| WebSocket Upgrade fails after setting `Connection` to empty | Applied HTTP keepalive rule to WebSocket | Preserve protocol-correct Upgrade/Connection |
| Lowering keepalive raises CPU | TCP/TLS handshake churn | Restore appropriate pool size after measuring |
| Large pool exhausts FDs | Idle caches across workers/groups + active sockets | Shrink pool/timeouts, increase capacity thoughtfully |
| New Nginx differs from old docs | Defaults changed in 1.29.7 | Check exact docs/version; do not blindly apply legacy patterns |

## 17. Practice questions with solutions

**Q1.** A browser sends three requests over one TCP connection to Nginx. Does Nginx necessarily use one TCP connection to the backend?

**Answer:** No. They are two independent socket hops. Nginx may open multiple backend connections depending on the selected peer, concurrency, or upstream policies.

**Q2.** A client closes its connection after every response. Can Nginx still reuse a backend socket across two different clients?

**Answer:** Yes, if an upstream idle connection is cached, in the same eligible worker/cache, targeting the matching destination, and the backend has not closed the socket.

**Q3.** Do `keepalive_timeout 20s;` in `server` and `keepalive_timeout 50s;` in `upstream` conflict?

**Answer:** No. They govern **two different kinds of idle connections**: client↔Nginx and Nginx↔backend.

**Q4.** Does `keepalive 16;` in `upstream` cap concurrent in-flight requests at 16?

**Answer:** No. It limits the number of **cached idle upstream sockets per worker** in the applicable scope, not total active connections or concurrency.

**Q5.** Will a backend socket serving a two-minute SSE stream be closed by `keepalive_timeout 45s` in `upstream`?

**Answer:** Not solely because of the 45s idle keepalive timeout. The socket is actively serving a response; check `proxy_read_timeout`, hop idle timeouts, and data cadence.

**Q6.** In Nginx 1.28, why does a simple `proxy_pass http://app_pool;` not have HTTP/1.1 upstream keepalive by default like Nginx 1.29.7?

**Answer:** Before 1.29.7, HTTP proxy defaulted to 1.0 and upstream idle keepalive was not enabled by default under the new mechanism; it typically required `upstream keepalive`, `proxy_http_version 1.1`, and removing `Connection: close`.

**Q7.** From Nginx 1.29.7 onward, must you always write `keepalive 32;` just to enable upstream keepalive?

**Answer:** No. Upstream keepalive is enabled by default with a cache of 32 idle connections per worker per current documentation; explicit configuration remains useful for tuning pool/timeouts or clarity.

**Q8.** A backend response includes `Connection: close`. Can an upstream block with `keepalive 32` force the backend to keep the socket open?

**Answer:** No. The backend can actively close the connection; HTTP persistent reuse requires agreement from both sides and compatible protocol framing.

**Q9.** Why does `proxy_socket_keepalive on;` not replace `upstream keepalive 16;`?

**Answer:** `proxy_socket_keepalive` enables TCP SO_KEEPALIVE on the outbound socket, whereas `upstream keepalive` manages the cache of idle HTTP connections for request reuse.

**Q10.** An HTTP/2 client opens one connection and sends 20 concurrent requests; Nginx proxies HTTP/1.1 to the backend. Can more than one active backend socket exist?

**Answer:** Yes. HTTP/2 multiplexes multiple streams over one client connection; concurrent requests to an HTTP/1.1 upstream generally require multiple backend connections.

**Q11.** Is `keepalive_requests 200` in `server` a rate limit of 200 requests/second?

**Answer:** No. It limits the number of requests **per client keep-alive connection**, not requests/second, per user, or per IP.

**Q12.** How do `proxy_read_timeout 60s` and upstream `keepalive_timeout 45s` differ?

**Answer:** The first measures silence between response reads during an **active request**; the second measures **idle** duration when the backend socket is free and sitting in the pool.

**Q13.** Nginx has four workers and `keepalive 16` in one group. Is the entire instance guaranteed never to use more than 16 backend sockets?

**Answer:** No. There can be up to roughly 64 idle sockets for the group across four workers under a simple model, plus active sockets exceeding the idle cache limit.

**Q14.** After adding `proxy_set_header X-Request-ID $request_id;` in a location, upstream keepalive on an older Nginx suddenly drops. What should you check?

**Answer:** `proxy_set_header` uses block-level inheritance; adding the directive in `location` can drop `Connection ""`/`Host` from parent contexts. Inspect the loaded configuration and headers actually received by the backend.

**Q15.** A WebSocket disconnects after 60 seconds with no frames. Will raising client-side `keepalive_timeout 300s` reliably fix it?

**Answer:** No. After Upgrade, a WebSocket is an active tunnel, not an idle HTTP connection waiting for a request; check `proxy_read_timeout`, heartbeats, and idle timeouts across hops.

**Q16.** Is measuring `$upstream_connect_time=0.000` enough to prove backend socket reuse?

**Answer:** No. A new connect over loopback can also be very fast or rounded to zero; correlate backend connection IDs/accept metrics together with request IDs.

## 18. Operational checklist for two-sided keep-alive

1. **Map every connection hop:** client/CDN/edge → Nginx → backend; identify protocol and idle timeout at each hop.
2. **Check Nginx version:** before or from 1.29.7; do default `proxy_http_version` and upstream keepalive differ?
3. **Distinguish contexts:** `keepalive_timeout` in `http/server/location` is client-side; in `upstream` it is backend-side.
4. **Size the pool properly:** `keepalive N` controls idle upstream connections per worker, not active concurrency.
5. **Check HTTP protocol/headers:** `proxy_http_version 1.1`, appropriate `Connection`; do not blindly forward hop-by-hop headers from clients.
6. **Check backend and middleboxes:** does the backend support persistent connections, what idle timeouts exist, does it send `Connection: close`?
7. **Calculate capacity:** active/idle socket counts, worker processes, upstream groups, file descriptors, TLS state, and backend connection limits.
8. **Separate idle and active timeouts:** client/upstream keepalive timeouts differ from `proxy_connect_timeout`, `proxy_read_timeout`, and `send_timeout`.
9. **Account for HTTP/2/3:** client stream counts and backend socket counts are not equal; do not infer upstream protocol from the client.
10. **Verify special routes:** WebSocket Upgrade, SSE, gRPC, HTTP proxy, and TCP/UDP streams require dedicated handling.
11. **Observe the frontend:** `$connection`/`$connection_requests` to see if client sockets are reused.
12. **Observe the backend:** connection ID/accept counts to see if upstream sockets are reused; do not rely solely on `$upstream_addr`.
13. **Measure real impact:** TTFB, CPU, TLS handshake counts, connection churn, p95/p99 latency, and 502/504 rates.
14. **Test failure conditions:** backend closing sockets early, worker reloads, client disconnects, multiple workers, load balancing across nodes.
15. **Make verified changes:** `nginx -t` before reload, `nginx -T` to check effective config, roll out incrementally, and monitor effects.

**Conclusion:** client-side keep-alive helps **browsers or upstream proxies reuse connections into Nginx**, whereas upstream-side keep-alive helps **Nginx reuse connections to backends**. The two mechanisms are independent in sockets, timeouts, request counts, and lifecycles. Good configuration requires knowing the right context/module, especially the changes in Nginx 1.29.7, and measuring both sides. Never use `keepalive_timeout` to fix active response timeouts, `keepalive N` to limit active concurrency, or TCP keepalive probes to replace HTTP connection pooling.

## References

- [Nginx — ngx_http_core_module: keepalive_timeout](https://nginx.org/en/docs/http/ngx_http_core_module.html#keepalive_timeout)
- [Nginx — ngx_http_core_module: keepalive_requests](https://nginx.org/en/docs/http/ngx_http_core_module.html#keepalive_requests)
- [Nginx — ngx_http_core_module: keepalive_time](https://nginx.org/en/docs/http/ngx_http_core_module.html#keepalive_time)
- [Nginx — ngx_http_core_module: keepalive_min_timeout](https://nginx.org/en/docs/http/ngx_http_core_module.html#keepalive_min_timeout)
- [Nginx — ngx_http_upstream_module: keepalive](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#keepalive)
- [Nginx — ngx_http_upstream_module: keepalive_timeout](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#keepalive_timeout)
- [Nginx — ngx_http_upstream_module: keepalive_requests](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#keepalive_requests)
- [Nginx — ngx_http_proxy_module: proxy_http_version](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_http_version)
- [Nginx — ngx_http_proxy_module: proxy_set_header](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_set_header)
- [Nginx — ngx_http_proxy_module: proxy_socket_keepalive](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_socket_keepalive)
- [Nginx — ngx_http_proxy_module: proxy_read_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_read_timeout)
- [Nginx Community Blog, 24/03/2026 — Keep-alive to upstreams is now default in NGINX 1.29.7](https://blog.nginx.org/blog/keep-alive-to-upstreams-is-now-default-in-nginx-1-29-7)
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112)
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113)
