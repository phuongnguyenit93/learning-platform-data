# Defining a Named Upstream and Reusing It Across Multiple Locations

## 1. The Problem: Multiple Paths Sharing One Backend Group

An API service initially runs on a single machine at `10.20.0.11:8080`. The operator configures Nginx:

~~~nginx
location /api/v1/ {
    proxy_pass http://10.20.0.11:8080;
}

location /api/v2/ {
    proxy_pass http://10.20.0.11:8080;
}
~~~

This configuration can satisfy simple needs, but when deploying an additional backend `10.20.0.12:8080`, you have to edit multiple places, risking missed paths or inconsistent load balancing settings. When backends serve equivalent roles, Nginx lets you **define a target group with a stable name**, which multiple `location` blocks then reference.

~~~nginx
upstream api_pool {
    server 10.20.0.11:8080;
    server 10.20.0.12:8080;
}

server {
    listen 8080;
    server_name app.example.test;

    location /api/v1/ {
        proxy_pass http://api_pool;
    }

    location /api/v2/ {
        proxy_pass http://api_pool;
    }
}
~~~

**Placement note:** the snippet above is a configuration fragment inside the `http` context. If placed in a `conf.d/*.conf` file already included inside `http { ... }`, do not nest another `http` block inside it. The name `api_pool` is a logical name chosen by the configurator, **not required to be a DNS domain name**.

As a result, when adding a backend or changing the target selection algorithm, changes are centralized in `upstream api_pool`. Each `location` still decides independently which paths are accepted, whether to strip a URI prefix, how long to wait, and which headers or access policies apply.

Within the **NETWORK_PROXY_NGINX** module, this skill connects virtual host and location configuration with reverse proxying, load balancing, TLS/HTTPS, caching, WebSocket, rate limiting, logging, and troubleshooting in front of backends.

**Learning objectives:** after this lesson, learners can:

1. Declare and reference named HTTP upstreams in the correct context.
2. Reuse a backend group across multiple `location` blocks and multiple virtual hosts while keeping per-route policies independent.
3. Predict which URI the backend receives when `proxy_pass` has or omits a URI part.
4. Understand the relationship between upstream, load-balancing algorithms, keepalive, retries, and availability.
5. Verify which backend actually receives requests using `nginx -t`, `curl`, access/error logs, and upstream variables.

## 2. Three Layers to Separate

| Layer | Key Declarations | Question Answered |
| --- | --- | --- |
| **Virtual host** | HTTP `server`, `listen`, `server_name` | Which port/domain does the client connect to, and which server does Nginx select? |
| **Route** | HTTP `location`, `proxy_pass`, headers, timeouts | Which URIs are handled, and how is the request forwarded? |
| **Backend group** | HTTP `upstream`, `server` lines, algorithm | Which backend machines can receive the request? |

An HTTP request passes through these decisions according to this conceptual diagram:

~~~mermaid
flowchart LR
    C["Client"] --> N["Nginx: app.example.test"]
    N --> V1["location /api/v1/"]
    N --> V2["location /api/v2/"]
    N --> OPS["location /ops/"]
    V1 -->|"proxy_pass http://api_pool"| P["upstream api_pool"]
    V2 -->|"proxy_pass http://api_pool"| P
    OPS -->|"proxy_pass http://api_pool"| P
    P --> S1["10.20.0.11:8080"]
    P --> S2["10.20.0.12:8080"]
~~~

Most importantly: **multiple locations sharing an upstream do not merge into a single route**. They only share the target set and backend selection policy defined in the upstream; Nginx still handles URIs, headers, limits, and timeouts according to the effective configuration of each location.

### Two Different Kinds of `server`

~~~nginx
upstream api_pool {
    server 10.20.0.11:8080;
    server 10.20.0.12:8080;
}

server {
    listen 8080;
    server_name app.example.test;
}
~~~

The line `server 10.20.0.11:8080;` **inside `upstream`** declares a backend. The block `server { listen ...; }` **inside `http`** declares a public-facing virtual host. Both use the keyword `server`, but their functions and contexts differ.

An HTTP `upstream` must be declared in `http`. Nginx also has `upstream` groups belonging to `stream` for TCP/UDP proxying, but the two belong to different protocol contexts; an HTTP upstream configuration cannot automatically be treated as a shared stream configuration.

## 3. Sample Configuration: One Upstream, Three Locations

Suppose two API replicas run on the internal network:

- API-A: `10.20.0.11:8080`.
- API-B: `10.20.0.12:8080`.
- Clients access Nginx via `app.example.test:8080` in a test environment.

The example below can be placed **inside the `http` context**:

~~~nginx
upstream api_pool {
    least_conn;

    server 10.20.0.11:8080 max_fails=3 fail_timeout=10s;
    server 10.20.0.12:8080 max_fails=3 fail_timeout=10s;

    keepalive 32;
}

server {
    listen 8080;
    server_name app.example.test;

    # Common settings inherited by proxy locations.
    proxy_http_version 1.1;
    proxy_set_header Connection "";
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_connect_timeout 3s;
    proxy_read_timeout 30s;

    access_log /var/log/nginx/app.access.log;
    error_log /var/log/nginx/app.error.log warn;

    location /api/v1/ {
        proxy_pass http://api_pool;
    }

    location /api/v2/ {
        proxy_read_timeout 60s;
        proxy_pass http://api_pool;
    }

    location /ops/ {
        allow 10.0.0.0/8;
        deny all;
        proxy_pass http://api_pool;
    }
}
~~~

**How to read the configuration:**

1. `upstream api_pool` defines **a named target group**; in this example Nginx uses `least_conn` to select the backend with fewer active connections according to the algorithm.
2. `location /api/v1/` and `location /api/v2/` reference the same group. They may be routed to API-A or API-B depending on upstream state.
3. `/api/v2/` has its own `60s` upstream read timeout; `/api/v1/` continues using `30s` from the `server` level.
4. `/ops/` restricts allowed client IPs; the other locations do not automatically inherit `allow`/`deny` lines written only inside `/ops/`.
5. Shared `proxy_set_header` directives at `server` level are inherited when a location **does not declare** directives of the same group itself. This is an important detail when adding a new header to a route.

The IP addresses and domain names above are illustrative. To test in practice, actual backends must listen on those addresses, Nginx must be able to reach the internal network, and log files must have appropriate write permissions.

### Outcomes for Sample Requests

| Request to Nginx | Location | Upstream | URI Received by Backend |
| --- | --- | --- | --- |
| `GET /api/v1/users` | `/api/v1/` | `api_pool` | `/api/v1/users` |
| `GET /api/v2/orders?page=2` | `/api/v2/` | `api_pool` | `/api/v2/orders?page=2` |
| `GET /ops/status` from allowed IP | `/ops/` | `api_pool` | `/ops/status` |
| `GET /ops/status` from denied IP | `/ops/` | Backend not called | Nginx denies per access rule |

These URI outcomes assume no rewrites, regex locations, or other internal redirects. Because `proxy_pass http://api_pool;` **contains no URI component after the upstream name**, Nginx preserves the request path according to the rules of this configuration.

## 4. Decision Point: The URI After `proxy_pass`

The following two lines are not equivalent:

~~~nginx
proxy_pass http://api_pool;
proxy_pass http://api_pool/;
~~~

In the first line, the upstream URL consists of the `http` scheme and group name `api_pool`, **with no URI part**. In the second line, the `/` after the group name is a **URI part** instructing Nginx to replace the path segment matched by the location.

Compare three **independent** configurations (each option applied separately; do not declare overlapping duplicate locations in one server):

~~~nginx
# Option A: backend preserves /public/
location /public/ {
    proxy_pass http://api_pool;
}

# Option B: backend strips /public/
location /public/ {
    proxy_pass http://api_pool/;
}

# Option C: backend changes /public/ to /v2/
location /public/ {
    proxy_pass http://api_pool/v2/;
}
~~~

| URI Sent by Client | A: Backend Receives | B: Backend Receives | C: Backend Receives |
| --- | --- | --- | --- |
| `/public/users` | `/public/users` | `/users` | `/v2/users` |
| `/public/orders?id=7` | `/public/orders?id=7` | `/orders?id=7` | `/v2/orders?id=7` |

The backend group remains **`api_pool`** in all three options. URI replacement behavior is decided at **`location` and the URL form of `proxy_pass`**, not in the upstream name or member list.

### Rules Have Exceptions

The prefix replacement above applies to **standard prefix locations** without special rewrites. Re-evaluate when:

- `location` is a regex or named location, where a URI prefix cannot be determined for replacement in the usual way.
- The request has already had its URI modified by `rewrite ... break` inside the same location.
- `proxy_pass` uses variables in the URL or the request undergoes an internal redirect.

In many of these cases, the clear approach is to use `proxy_pass http://api_pool;` **without a URI**, and then verify the URI actually received at the backend. Never add or drop trailing slashes out of habit.

### Sharing an Upstream with Two Different URI Styles

For example, a system has a public API requiring the `/gateway/` prefix stripped, while an internal API keeps its URI intact:

~~~nginx
location /gateway/ {
    proxy_pass http://api_pool/;
}

location /internal/ {
    allow 10.0.0.0/8;
    deny all;
    proxy_pass http://api_pool;
}
~~~

A request `/gateway/users` arrives at the backend as `/users`; an `/internal/status` request from a valid source arrives at the backend as `/internal/status`. Same upstream, yet each location carries independent routing and access control rules.

## 5. Multiple Locations Sharing an Upstream with Different Customizations

When reusing an upstream, it helps to clearly separate the **shared part** from the **per-route part**.

| Component | Typically Placed Where? | Automatically Shared? |
| --- | --- | --- |
| Backend address list | `upstream` | Yes, locations referencing the same name use the same group |
| Load-balancing algorithm | `upstream` | Yes, applies to that group |
| Retained connection pool | `keepalive` in `upstream` | Connections to upstream members can be reused, depending on worker and config |
| URI sent to backend | `proxy_pass` and rewrites at `location` | No; each location can have a different path |
| Request headers to backend | `proxy_set_header` | Inherited per module rules; can differ per location |
| Proxy timeouts | `proxy_connect_timeout`, `proxy_read_timeout`, `proxy_send_timeout` | Can be inherited/overridden by context |
| Request rate limits | `limit_req` at `http`/`server`/`location` | Per context and its own inheritance rules |
| Allowed client IPs | `allow`, `deny` | Per context, not determined by `upstream` |
| Response caching | `proxy_cache` and related directives | Per location/context, depending on policy |

An upstream only solves **selecting a backend connection**. It is not a "shared inheritance configuration block" that automatically carries all headers, timeouts, access rules, and URIs for the locations calling it.

### Example: Separate Timeout for a Slow API

~~~nginx
server {
    listen 8080;
    server_name app.example.test;

    proxy_connect_timeout 2s;
    proxy_read_timeout 20s;

    location /api/search/ {
        proxy_pass http://api_pool;
    }

    location /api/export/ {
        proxy_read_timeout 120s;
        proxy_pass http://api_pool;
    }
}
~~~

In this example, both routes may reach the same backend; `/api/export/` is allowed to wait longer **between reads from the upstream**. `proxy_read_timeout` is not the maximum total deadline for the entire request. Inspect actual backend performance and processing time rather than simply increasing timeouts if a service is consistently slow.

### Example: Custom Header Can Drop Common Headers

Suppose a server already has:

~~~nginx
server {
    listen 8080;
    server_name app.example.test;

    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;

    location /api/ {
        proxy_pass http://api_pool;
    }

    location /api/experimental/ {
        proxy_set_header X-Experiment "enabled";
        proxy_pass http://api_pool;
    }
}
~~~

Although both locations use `api_pool`, `/api/experimental/` **does not inherit the `proxy_set_header` group declared at the server level**: having a `proxy_set_header` directive in the location prevents inheritance of custom headers from the parent context. This can cause the backend to receive an unexpected `Host`, IP, or scheme.

The fix is to redeclare the necessary headers **at the same level**:

~~~nginx
location /api/experimental/ {
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Experiment "enabled";
    proxy_pass http://api_pool;
}
~~~

When there are many locations, an `include` snippet containing common headers can avoid repetition; `include` inserts directives in the exact context where it appears. Check file paths and other directives in the snippet to avoid duplicate loads or dropped headers.

`X-Forwarded-*` headers must be evaluated by the backend under a proxy trust model. The backend should not trust values set by external clients without passing through authorized proxies; if a load balancer/CDN sits in front of Nginx, configure real IP and proxy-chain handling accordingly.

## 6. Backend Selection Mechanisms in Upstream

### 6.1. Default: Round Robin

~~~nginx
upstream api_pool {
    server 10.20.0.11:8080;
    server 10.20.0.12:8080;
}
~~~

When no other algorithm is declared, HTTP upstream uses **weighted round robin** to select an available backend server. Do not interpret this as meaning every sequence of two requests strictly alternates A then B; outcomes also depend on multiple workers, in-flight requests, failed servers, or retries.

### 6.2. `least_conn`: Accounting for Active Connections

~~~nginx
upstream api_pool {
    least_conn;
    server 10.20.0.11:8080;
    server 10.20.0.12:8080;
}
~~~

`least_conn` favors the server with fewer active connections, weighted according to the algorithm. It can be suitable when request processing times are uneven. It does not guarantee that the selected backend has the most free CPU or memory.

### 6.3. Weights

~~~nginx
upstream api_pool {
    server 10.20.0.11:8080 weight=3;
    server 10.20.0.12:8080 weight=1;
}
~~~

When both backends are healthy and conditions are comparable, the first backend has a higher **selection weight**. Observed request ratios in a small sample can still fluctuate due to load, errors, and algorithmic policies.

### 6.4. `ip_hash` and Sessions

~~~nginx
upstream api_pool {
    ip_hash;
    server 10.20.0.11:8080;
    server 10.20.0.12:8080;
}
~~~

`ip_hash` attempts to route requests from a given client IP address to the same backend when possible. This is only address-based affinity and **does not replace session management**: many clients can share an IP via NAT, client IPs can change, and when upstream members change state the actual target can change. For systems that need to scale, a shared session store or stateless backends are usually easier to manage.

The examples above are **mutually exclusive algorithm choices**; do not place multiple alternative algorithms inside one upstream.

## 7. Keepalive: Reusing Connections to Backends

If every new request opens a new TCP connection to the backend, handshakes, socket allocation, and connection state add overhead. The `keepalive` directive in upstream lets each Nginx worker keep **a number of idle upstream connections** for reuse:

~~~nginx
upstream api_pool {
    server 10.20.0.11:8080;
    server 10.20.0.12:8080;
    keepalive 32;
}

server {
    listen 8080;
    server_name app.example.test;

    proxy_http_version 1.1;
    proxy_set_header Connection "";
    proxy_set_header Host $host;

    location /api/v1/ {
        proxy_pass http://api_pool;
    }

    location /api/v2/ {
        proxy_pass http://api_pool;
    }
}
~~~

In the example, `keepalive 32` limits the number of **idle upstream connections cached per worker** for that group. This is **not** a maximum cap of 32 active connections, nor is it the number of allowed backends.

Both `location` blocks sending to `api_pool` can benefit from reused upstream connections when Nginx and the HTTP backend support it. The example explicitly specifies HTTP/1.1 and clears the `Connection` header toward upstream to support proper keepalive, including on older Nginx releases with different protocol defaults. The backend must support persistent connections; both proxy and application also have their own timeouts.

**Distinguishing three kinds of connections:**

| Type | Endpoints | Why Distinguish? |
| --- | --- | --- |
| Client → Nginx | Browser/API client to Nginx | May use HTTPS/HTTP/2; does not depend directly on upstream `keepalive` |
| Nginx → backend | Nginx worker to server in `api_pool` | Upstream `keepalive` relates to connection caching on this hop |
| Backend → database | Application to DB | Managed by application/DB connection pool, not controlled by Nginx |

Setting `keepalive` does not automatically improve load balancing or limit total connections. When a backend needs concurrency limits, evaluate resources and throttling mechanisms at each layer.

## 8. Failure Detection, Failover, and Retry

An upstream group gives Nginx **multiple candidate backends**, but does not automatically guarantee high availability.

~~~nginx
upstream api_pool {
    server 10.20.0.11:8080 max_fails=3 fail_timeout=10s;
    server 10.20.0.12:8080 max_fails=3 fail_timeout=10s;
}
~~~

With multiple servers, `max_fails` and `fail_timeout` participate in **passive failure tracking**: connection/request failures that Nginx classifies as unsuccessful can temporarily mark a server unavailable. This does not mean every Nginx edition automatically runs active health checks against a `/health` endpoint.

To control certain conditions for trying another backend, configure per route:

~~~nginx
location /api/ {
    proxy_connect_timeout 2s;
    proxy_read_timeout 15s;

    proxy_next_upstream error timeout http_502 http_503 http_504;
    proxy_next_upstream_tries 2;

    proxy_pass http://api_pool;
}
~~~

Key points to understand:

- Certain connection/timeout failures can trigger Nginx to try another member according to the policy and allowed attempts.
- Not every application error response is retried. For example, `404` is usually a route/data outcome and is not treated as a backend failure requiring rebalancing.
- Once Nginx has already sent part of the response to the client, it cannot arbitrarily replace that response with a new one from another backend.
- **Non-idempotent** requests such as a POST creating an order require particular care with retries; if the backend already executed the operation before the connection dropped, retrying can cause duplicate processing unless designed with an idempotency key or application-level controls.

If only **one server** is declared in an upstream, some passive failure parameters behave differently or are ignored per Nginx rules; a single-member configuration cannot be considered HA merely because `max_fails` is set.

### Failures Are Not Only in Nginx

Two API replicas may share a dependency on the same database, queue, or authentication system. Even if Nginx successfully rotates between API-A and API-B, a failure in the shared dependency will still cause both backends to fail. Monitor latency, CPU, application state, DB connections, and data consistency.

## 9. Reusing an Upstream Across Multiple Virtual Hosts

An HTTP upstream declared in `http` can be referenced by multiple HTTP `server` blocks, not only multiple locations within one virtual host:

~~~nginx
upstream shared_api {
    server 10.20.0.11:8080;
    server 10.20.0.12:8080;
}

server {
    listen 8080;
    server_name customer.example.test;

    location /api/ {
        proxy_set_header Host $host;
        proxy_pass http://shared_api;
    }
}

server {
    listen 8080;
    server_name admin.example.test;

    location /admin-api/ {
        allow 10.0.0.0/8;
        deny all;

        proxy_set_header Host $host;
        proxy_pass http://shared_api;
    }
}
~~~

The virtual hosts share the **backend list** while allowing different access policies and `Host` headers. The backend must distinguish routes/hosts if the application serves multiple domains.

Notable point: if two servers share `shared_api`, the customer domain and admin domain are not automatically isolated in backend resources, application cache, or data. Consider separating upstream groups when two workloads need different limits, capacity, or trust levels.

### One Upstream or Multiple Upstreams?

| Scenario | Should Share an Upstream? | Reason |
| --- | --- | --- |
| `/api/v1/` and `/api/v2/` are both supported by the same two backends | Usually yes | Same backend pool and load-balancing policy |
| `/public/` and `/private/` run on the same API cluster | Possible, if routes and permissions are controlled at each layer | Shared target, but separate protection must be configured |
| `/images/` requires a different media service from the API | Usually separate group | Different backend pool and protocol/performance profile |
| Slow export jobs need a dedicated worker cluster | May need a separate upstream | Prevents long workloads from impacting fast APIs |
| Backend A only supports v1, backend B only supports v2 | Do not combine into one group | Nginx could send requests to a backend lacking the route |

The decision to share is not based solely on backends using the same port. **All members in an upstream must actually be capable of handling every request sent from the locations referencing that group**.

## 10. DNS and Hostnames in Upstreams

Upstream members can use hostnames:

~~~nginx
upstream api_pool {
    server api-a.internal.example:8080;
    server api-b.internal.example:8080;
}
~~~

However, the **logical name of the upstream** (e.g., `api_pool`) and the **DNS name of a member** (e.g., `api-a.internal.example`) are two distinct concepts.

In traditional configurations, Nginx resolves backend names when loading/testing the configuration and does not automatically update addresses whenever DNS records change. Some versions and configuration modes support refreshing upstream member DNS using `resolver`, `resolve`, and a shared memory `zone`; support varies by version/distribution. Do not paste these options into configuration without checking `nginx -V` and documentation matching the running version.

With containers or orchestration environments, backend IPs can change on restart/scale. Using a **name** in an upstream group does not automatically provide dynamic service discovery, health checks, or instant load-balancer updates. Choose a discovery mechanism compatible with the Nginx version in use, or update/reload configurations via your environment's workflow.

## 11. TLS, WebSocket, gRPC, and Cache When Sharing Upstreams

### 11.1. Client-Side HTTPS and Backend-Side HTTPS Are Two Hops

~~~text
Client --HTTPS--> Nginx --HTTP or HTTPS--> api_pool
~~~

An Nginx `server` can accept HTTPS from clients while proxying HTTP over an internal network:

~~~nginx
location /api/ {
    proxy_pass http://api_pool;
}
~~~

If policy requires encrypting the Nginx → backend hop, use a corresponding HTTPS upstream and configure backend identity verification:

~~~nginx
# Placed inside a location of an appropriate HTTPS virtual host.
location /api/ {
    proxy_ssl_server_name on;
    proxy_ssl_name api.internal.example;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/tls/backend-ca.pem;
    proxy_pass https://api_tls_pool;
}
~~~

The snippet assumes a separate `api_tls_pool` group defined with TLS-listening members, a backend certificate valid for `api.internal.example`, and an existing trusted CA file. You cannot simply change `http://` to `https://` if the backend does not support TLS. Sharing an HTTP upstream group does not automatically encrypt traffic.

### 11.2. WebSocket

WebSocket can continue using HTTP proxying to the same backend group **if all members support the WebSocket endpoint**. Example:

~~~nginx
# http context:
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

# Inside HTTP server:
location /ws/ {
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
    proxy_read_timeout 1h;
    proxy_pass http://api_pool;
}
~~~

The `map` and `location` blocks belong in **two different contexts**. A location declaring a new `proxy_set_header` must declare all headers actually required, due to group-wide inheritance rules. A named upstream does not automatically initiate WebSocket Upgrade; the backend must support the protocol and appropriate timeouts must be set.

### 11.3. gRPC

If the backend serves gRPC, Nginx must forward using `grpc_pass` with the appropriate upstream protocol. A dedicated HTTP upstream group can be defined for gRPC servers:

~~~nginx
# http context:
upstream grpc_pool {
    server 10.20.0.21:50051;
    server 10.20.0.22:50051;
}

# In a server configured to support HTTP/2 from clients:
location / {
    grpc_pass grpc://grpc_pool;
}
~~~

This example illustrates a **dedicated gRPC backend group**. Do not use a regular HTTP/1.1 API group for `grpc_pass` unless the servers in that group actually serve gRPC on that port. `grpc://` uses unencrypted gRPC over HTTP/2 to the upstream; `grpcs://` is for TLS upstreams. Client-side protocol settings must also match.

### 11.4. Caching

Two locations can share `api_pool`, yet one route caches responses while the other does not:

~~~nginx
# http context:
proxy_cache_path /var/cache/nginx/public
    levels=1:2
    keys_zone=public_cache:10m
    max_size=1g
    inactive=10m;

# Inside server:
location /public/catalog/ {
    proxy_cache public_cache;
    proxy_cache_valid 200 30s;
    proxy_pass http://api_pool;
}

location /private/profile/ {
    proxy_pass http://api_pool;
}
~~~

`proxy_cache_path` and the `location` blocks belong to **two configuration levels**; the example caches only the public route when responses qualify. Examine cookies, `Authorization`, cache keys, backend headers, and private data before enabling caching. Sharing an upstream does not mean responses from every route share the same cache policy.

## 12. Observing Which Upstream Actually Handles a Request

To verify that multiple locations use the same backend group, measure the **actual upstream contacted** rather than merely reading the name `api_pool` in the config file.

### 12.1. Logging Upstream Addresses and Timings

Declare `log_format` in `http`:

~~~nginx
log_format upstream_trace
    '$remote_addr "$request" status=$status '
    'upstream=$upstream_addr upstream_status=$upstream_status '
    'upstream_connect=$upstream_connect_time '
    'upstream_header=$upstream_header_time '
    'upstream_response=$upstream_response_time '
    'request_time=$request_time';
~~~

In `server`, select that log format:

~~~nginx
access_log /var/log/nginx/upstream-trace.log upstream_trace;
~~~

`$upstream_addr` usually reveals which backend address was contacted; `$upstream_status` helps correlate response codes from the upstream. Connect, header, and response time variables help separate connection delays from backend processing.

When Nginx retries multiple backends or performs internal redirects across upstreams, upstream variables can contain **multiple values**. Never assume a log line always reflects just one backend. Cross-check `$status`, access/error logs, and application logs.

### 12.2. Verification Commands

On a Linux system with Nginx and the corresponding configuration:

~~~bash
# Inspect version and relevant build flags
nginx -V 2>&1

# Validate syntax before applying
sudo nginx -t

# View included configuration files
sudo nginx -T
~~~

`nginx -T` prints the entire loaded configuration; output may expose internal addresses or inline secrets. Only share output after reviewing its contents. Passing `nginx -t` confirms valid syntax within the scope of Nginx checks, **not** that every upstream server is healthy or every backend route exists.

Once the configuration is checked and applied to a test service listening on port 8080 at `127.0.0.1`:

~~~bash
curl -i --resolve app.example.test:8080:127.0.0.1 \
  http://app.example.test:8080/api/v1/users

curl -i --resolve app.example.test:8080:127.0.0.1 \
  http://app.example.test:8080/api/v2/orders
~~~

With the example in Section 3, both requests select the `api_pool` group. To determine whether API-A or API-B received a given request, inspect the access log using `$upstream_addr` and backend logs. The final HTTP result depends on actual endpoints; do not assume every request returns 200.

If the environment uses systemd, after `nginx -t` succeeds you can reload with:

~~~bash
sudo systemctl reload nginx
~~~

In container environments or when running multiple Nginx masters, apply configuration to the right process, binary, and config file. Do not reload a live user-facing service just to test illustrative backend addresses.

## 13. Common Errors When Reusing Upstreams

| Symptom | Possible Cause | Where to Check |
| --- | --- | --- |
| `"upstream" directive is not allowed here` | Placed `upstream` block inside HTTP `server`/`location` | Move declaration up to the `http` context |
| `host not found in upstream` on config load | Backend DNS name failed to resolve at the required stage | Check DNS, resolver, Nginx version, and member name |
| `no live upstreams` | No upstream member available at request time | Check backend health, passive failures, and error log |
| HTTP 502 | Backend connection failed, backend closed early, or protocol error | Check `$upstream_addr`, error log, IP/port, and app |
| HTTP 504 | Upstream did not respond before timeout condition | Check `proxy_connect_timeout`, `proxy_read_timeout`, backend load |
| One location works, another returns 404 | Backends expect different URI/paths | Compare `proxy_pass` with/without `/`; verify backend routes |
| WebSocket works on old route but fails on new route | Missing Upgrade/Connection headers, timeout, or unsupported backend | Check WebSocket location's specific config |
| Backend receives wrong `Host` or scheme | `proxy_set_header` group overridden at location | Check header inheritance and logged received requests |
| All requests hit one machine | Affinity algorithm, weights, backend state, or small sample | Check actual `upstream`, `$upstream_addr`, and each backend's state |
| Traffic scales up yet API stays slow | Database, locks, sessions, or shared dependency bottleneck | Measure processing time in backend and dependencies |

A named `upstream` simplifies management, but does not eliminate path, protocol, access control, or application logic bugs. Effective troubleshooting usually starts by tracing **client request → location → proxy_pass → upstream member → backend response**.

## 14. Exercises: Choosing Where to Place Configuration

### Exercise 1 — Shared Backend, Different Timeouts

A system has `/catalog/` and `/reports/` both served by API-A and API-B. `/reports/` may wait longer for responses. Determine:

1. How many upstreams should be declared?
2. Where should the backend list be placed?
3. Which directive goes specifically inside `/reports/`?

**Suggested answer:** Use one named HTTP upstream (provided both backends support both routes); declare the server list in `http`; each location calls `proxy_pass http://api_pool;`. Set a dedicated `proxy_read_timeout` inside the `/reports/` location. There is no need to duplicate the server list merely because two routes have different timeouts.

### Exercise 2 — Computing the Path Received by the Backend

Suppose the three locations below are **three independent options**, each referencing `api_pool`:

~~~nginx
# A
location /service/ {
    proxy_pass http://api_pool;
}

# B
location /service/ {
    proxy_pass http://api_pool/;
}

# C
location /service/ {
    proxy_pass http://api_pool/v3/;
}
~~~

For the request `GET /service/users?active=true`, the backend receives:

| Option | URI Received by Backend |
| --- | --- |
| A | `/service/users?active=true` |
| B | `/users?active=true` |
| C | `/v3/users?active=true` |

All three share the **backend pool**; only the URI replacement rule differs.

### Exercise 3 — A Subtle Mistake When Adding Headers

Given the configuration:

~~~nginx
server {
    listen 8080;
    server_name app.example.test;

    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;

    location /api/ {
        proxy_pass http://api_pool;
    }

    location /api/beta/ {
        proxy_set_header X-Release "beta";
        proxy_pass http://api_pool;
    }
}
~~~

**Question:** Does `/api/beta/` automatically inherit the custom headers `Host` and `X-Forwarded-Proto` from `server`?

**Answer:** No. This location declares its own `proxy_set_header`, so the same-type directive group at the server level is not inherited. You must re-add `Host` and `X-Forwarded-Proto` inside the location itself (or include an equivalent snippet). The fact that both routes share `api_pool` has no effect on header inheritance rules.

### Exercise 4 — Two Backends Not Supporting the Same APIs

Backend A only supports `/v1/`, while backend B only supports `/v2/`. If both A and B are placed in `api_pool` and both locations `/v1/` and `/v2/` call this group, what can happen?

**Answer:** Nginx can pick a backend lacking the corresponding route, causing some requests to return 404/405 or incorrect responses. Use two upstream groups with matching backend sets, or upgrade the backends so both handle every distributed route. This is the single most important criterion for deciding whether an upstream can be reused: **equivalent capability among members to handle every routed request**.

## 15. How to Think When Adding a New Location

For each new route, sequentially determine **(1)** which requests match that location, **(2)** which backends can handle the route, **(3)** whether an existing upstream can be reused or a separate group is needed, **(4)** what URI the backend expects to receive, **(5)** which headers, access rules, timeouts, and caching apply, and **(6)** which logs prove the request reached the intended backend.

A well-structured configuration can use **one named upstream in `http` and multiple `location` blocks with independent policies**. This keeps adding or replacing backends centralized, while per-route decisions remain explicit at the request entry point. On deployment, verify both Nginx configuration and backend behavior to ensure reusing a target group does not mask differences in URI, protocol, or capability.
