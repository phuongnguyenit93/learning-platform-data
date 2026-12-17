# Upstream Groups and Distributing Requests Across Multiple Servers

## 1. The problem: one URL, multiple application servers

Suppose the public website at `https://shop.example.test` has three application servers handling the same API:

```text
                    Client
                      │
                      │ HTTPS
                      ▼
                 Nginx :443
                 Reverse proxy
                      │
          ┌───────────┼───────────┐
          ▼           ▼           ▼
      Backend A   Backend B   Backend C
      :3000       :3000       :3000
```

Users only know a single domain name. Nginx is responsible for receiving the request, selecting an appropriate backend, forwarding the request, and returning the response. **Load balancing** makes it possible to use multiple application servers instead of sending all traffic to a single machine. The group of backends eligible to receive requests is described using an **`upstream`** block in the Nginx HTTP configuration.

This lesson belongs to the **Load Balancing** chapter of the `NETWORK_PROXY_NGINX` module. The module focuses on practicing Nginx as a web server/reverse proxy with virtual hosts, `location`, `upstream`, TLS/HTTPS, and extended capabilities such as caching, WebSockets, gRPC, access control, rate limiting, logging, and backend troubleshooting. In this lesson, the focus is on **how Nginx represents a group of backends and decides which member receives a request**; advanced optimization techniques are referenced where needed so the underlying mechanisms are used properly.

Several goals can be achieved when multiple backends serve the same application:

- **Traffic distribution:** avoid concentrating load on a single instance and utilize CPU/RAM resources across multiple machines.
- **Scalability:** add backends as demand grows, while accounting for actual capacity and service discovery mechanisms.
- **Fault tolerance:** when one backend fails, Nginx can try or select another backend under permitted conditions.
- **Flexible deployment:** gradually shift traffic or keep a standby backend.
- **Operational observability:** log the upstream server that received each request, its status, and its latency to investigate incidents.

However, an `upstream` group **does not automatically guarantee high availability**. Backends may share a failing database, session state may reside only in one machine's RAM, or the network between Nginx and all backends may go down. Load balancing is one part of a reliability architecture and does not replace application design and monitoring.

### Learning objectives

After this lesson, you will be able to:

1. Define an `upstream` group and connect it to `proxy_pass`.
2. Distinguish between backends, proxies, requests, connections, and member selection algorithms.
3. Explain the default **weighted round-robin** algorithm as well as `least_conn`, `ip_hash`, and `hash`.
4. Understand the `weight`, `backup`, `down`, `max_fails`, and `fail_timeout` parameters at a practical level.
5. Distinguish between temporarily removing a backend, retrying a request, and active health checks.
6. Build an Nginx lab with simulated backends, send multiple requests with `curl`, and observe the results.
7. Avoid misconceptions when upstream keepalive, sessions, a CDN/proxy in front of Nginx, and multiple workers are involved.
8. Use `$upstream_addr`, `$upstream_status`, and `$upstream_response_time` for diagnostics.

## 2. What is an upstream? Distinguishing it from location and proxy_pass

In Nginx's HTTP context, `upstream` **names a group of servers eligible to receive requests**. A `server` block uses that group to select a backend and can attach parameters to each member.

Basic example:

```nginx
# Placed inside the http context:
upstream app_pool {
    server 10.0.0.11:3000;
    server 10.0.0.12:3000;
    server 10.0.0.13:3000;
}

server {
    listen 80;
    server_name shop.example.test;

    location /api/ {
        proxy_pass http://app_pool;
        proxy_set_header Host $host;
    }
}
```

The addresses `10.0.0.11`, `10.0.0.12`, and `10.0.0.13` are **illustrative addresses** and only work if you have real backends listening on those ports.

These components have distinct responsibilities:

| Component | Role | Example |
|---|---|---|
| Outer `server` | Nginx virtual host receiving requests from clients | `listen 80; server_name shop.example.test;` |
| `location` | Selects how to handle a request by URI | `location /api/ { ... }` |
| `upstream` | Group of backends eligible for selection | `upstream app_pool { server ...; }` |
| `proxy_pass` | Sends the HTTP request to a target or upstream group | `proxy_pass http://app_pool;` |

A `GET /api/orders` request first enters the Nginx `server`, then matches `location /api/`, and then the proxy module uses the `app_pool` group to select a backend.

**Do not confuse the two `server` keywords:** `server { ... }` in the `http` context is a virtual server accepting incoming requests; whereas `server 10.0.0.11:3000;` inside `upstream` declares **a backend member**. They have different meanings and contexts.

A backend can run on another host, inside a container, or on the same host on a dedicated port. The requirement is that from where Nginx runs, the backend address and port are reachable over the protocol used by `proxy_pass`.

### Is declaring an upstream mandatory?

No. For a single backend:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:3000;
}
```

Nginx can proxy directly without a named group. `upstream` becomes useful when you have **multiple backends**, want to configure a distribution algorithm, weights, connection reuse, or failure parameters, or want to separate the backend list from the `location` configuration.

### Distinguishing a URI from a group name

```nginx
location /api/ {
    proxy_pass http://app_pool;
}
```

The form above **has no URI** after the address, and normally forwards the `/api/orders` path intact to the backend when no rewrite occurs.

By contrast:

```nginx
location /api/ {
    proxy_pass http://app_pool/;
}
```

has a `/` URI after the group name; with a normal prefix location, Nginx replaces `/api/` with `/`, so the backend receives `/orders`. **URI replacement and backend selection are two independent decisions.** Load balancing properly while sending the wrong path can still cause every backend to return 404.

## 3. Weighted round-robin: the default distribution mechanism

When multiple members are declared without specifying another algorithm, an Nginx HTTP upstream typically uses **weighted round-robin**. Without an explicit `weight`, the default weight for regular members is **1**.

```nginx
upstream app_pool {
    server 10.0.0.11:3000;
    server 10.0.0.12:3000;
    server 10.0.0.13:3000;
}
```

When all backends are eligible to receive requests, the algorithm distributes requests roughly evenly by selection count over time.

```text
Selection flow illustration, not a guaranteed schedule:

Request 1 ──> A
Request 2 ──> B
Request 3 ──> C
Request 4 ──> A
Request 5 ──> B
Request 6 ──> C
...
```

**This is an illustrative diagram**. The actual order and observed counts can differ when Nginx has multiple workers, backend states change, retries happen, active connections vary, weights are configured, or other operational conditions apply. Do not treat a short sequence of a few requests as proof that the algorithm must always pick A → B → C in exact order.

### 3.1. Weights using weight

For example, if backend A is stronger than backend B:

```nginx
upstream app_pool {
    server 10.0.0.11:3000 weight=3;
    server 10.0.0.12:3000 weight=1;
}
```

Under normal conditions, Nginx targets a selection ratio close to **3:1**: roughly 75% of selections go to A and 25% to B across many requests. Weight is not a CPU limit, does not measure machine capacity in real time, and does not guarantee an exact ratio over a small sample.

| Backend | Weight | Theoretical steady-state share |
|---|---:|---:|
| A | 3 | 3 / (3 + 1) = 75% |
| B | 1 | 1 / (3 + 1) = 25% |

Changing `weight=3` to `weight=5` makes the new theoretical ratio 5:1. This is a **relative weight**, not a maximum request limit or “5 concurrent requests.”

### 3.2. When should different weights be used?

One backend may have more CPU/RAM, or you may want to shift part of the traffic onto a new group of machines. However, `weight` is only a selection signal; it does not directly measure the latency or health of each backend. You should examine throughput, processing time, error rate, and backend resources before increasing a weight.

For systems whose endpoints vary widely in cost (for example, lightweight reads versus heavy reporting requests), splitting the same number of requests **does not mean splitting the same amount of work**. You may need another algorithm or separate upstream groups per traffic type.

## 4. least_conn: preferring machines with fewer active connections

Nginx supports `least_conn` inside an upstream group to select based on the number of **active connections** to each backend, taking configured weights into account.

```nginx
upstream app_pool {
    least_conn;

    server 10.0.0.11:3000;
    server 10.0.0.12:3000;
    server 10.0.0.13:3000;
}
```

The idea: if A currently has more active connections than B, B can be preferred for a new upstream request/connection. When connection counts tie under the algorithm, round-robin criteria can participate in choosing the member.

```text
At selection time (illustrative):
A: 10 active connections
B:  4 active connections
C:  7 active connections

New request -> B is preferred
```

**Do not equate “number of connections” with “number of requests to process” or current CPU usage.** One request can consume heavy CPU despite a short-lived connection, whereas a WebSocket connection can stay open for a long time while using little CPU. `least_conn` observes load in terms of connections, not task queues or RAM consumption.

### When is least_conn useful?

- Requests or connections to backends have widely varying processing times.
- Backends hold many long-lived connections.
- You want to avoid sending more connections to a backend that already has many open connections.

Still, if backends are resource-bound per *request* or serve mixed workloads, measure the actual behavior. No single algorithm is best for every application.

### least_conn with weight

```nginx
upstream app_pool {
    least_conn;
    server 10.0.0.11:3000 weight=3;
    server 10.0.0.12:3000 weight=1;
}
```

Weights change how the algorithm compares and selects backends. You should not naively assume backend A will always be chosen 3 out of every 4 requests like weighted round-robin; the algorithm also considers **active connections at selection time**.

## 5. ip_hash: keeping affinity based on client address

`ip_hash` selects a backend based on the IP address Nginx treats as the client:

```nginx
upstream app_pool {
    ip_hash;

    server 10.0.0.11:3000;
    server 10.0.0.12:3000;
}
```

The usual goal is for requests from the same client to be routed to **the same backend while the group remains stable**. This can help legacy applications that still store sessions in each instance's memory, but its limitations must be clearly understood.

### 5.1. An IP is not a session identifier

- Many users can share a single public IP due to NAT, corporate networks, or ISPs.
- A single user can change IP addresses when switching between Wi-Fi and mobile networks or traversing multiple egress paths.
- Nginx sitting behind a CDN or load balancer may only see the IP of the **front proxy**.
- When a backend is removed, members are added/removed, or the topology changes, the mapping can change.

Therefore, `ip_hash` **does not guarantee absolute session persistence**, and it can skew distribution if many clients are grouped behind the same address.

### 5.2. When behind another proxy

If Nginx receives every connection from a load balancer at `10.0.0.5`, Nginx may see `$remote_addr=10.0.0.5` for many users. Using `ip_hash` in that situation can cause traffic to concentrate undesirably.

To determine the logical client IP, you must properly design **trusted proxies** and the Real IP module. Do not blindly trust a client-supplied `X-Forwarded-For` header; backend selection behavior could be manipulated if the IP source is untrusted.

### 5.3. Better architectural options for sessions

For applications that can be modified, prefer storing sessions in a shared store or designing stateless services so requests handled by any healthy backend work properly. If strict sticky sessions are truly required, carefully evaluate session affinity mechanisms appropriate for your Nginx product/version and failover design; `ip_hash` is only one IP-based option.

## 6. hash: mapping requests by a key

`hash` lets you select a backend using the value of a key expression rather than only an IP address:

```nginx
upstream cache_pool {
    hash $request_uri consistent;

    server 10.0.0.11:3000;
    server 10.0.0.12:3000;
    server 10.0.0.13:3000;
}
```

In this example, the original request URI is the key. Two requests with the same key value tend to be routed to the same backend as long as the group is intact and the member is eligible. The `consistent` keyword uses a **consistent hashing** variant to reduce the number of keys remapped when the group membership changes, compared to simple hashing over the server set.

```text
Key /catalog/items/42 -> hash -> Backend B
Key /catalog/items/43 -> hash -> Backend A
Key /catalog/items/42 -> hash -> Backend B
```

This is only a conceptual diagram, not the actual hash output of Nginx on illustrative IPs.

### Choosing the right hash key for the problem

| Key | Effect and risks |
|---|---|
| `$request_uri` | Same original URI usually goes to the same backend; changing query parameters creates different keys |
| `$uri` | Based on the current URI; rewrites or internal redirects can affect it |
| `$host$uri` | Combines host and URI; needed to distinguish domains |
| `$cookie_session` | Can provide affinity by session cookie when present and controlled |

**Do not use a key with poor cardinality or distribution without measuring.** For example, if every request hits the same `/api/search` URI and you hash solely on `$uri`, all of them may pile onto one backend; conversely, random query parameters can change distribution dramatically.

A client-generated cookie is not automatically a valid session. If you use it for affinity, avoid empty keys or keys easily manipulated to create hotspots. Hashing does not replace authentication, session validation, or HA design.

## 7. Comparing request distribution methods

| Method | Directive/parameter in upstream | Main rule | Usually appropriate when |
|---|---|---|---|
| Weighted round-robin (default) | `server ... weight=N;` | Distributes by relative weight | Backends are relatively similar and request costs are not heavily skewed |
| Least connections | `least_conn;` | Considers active connections and weights | Long-lived connections or widely varying processing durations exist |
| IP hash | `ip_hash;` | Based on the client IP Nginx uses | IP-based affinity is needed and NAT/proxy implications are understood |
| Generic hash | `hash <key> [consistent];` | Based on a request key, optionally using consistent hashing | You want the same key routed to the same backend, e.g. cache affinity |

Configure only **one primary selection mechanism** appropriate for an upstream group. Do not combine `least_conn` and `ip_hash` in the same group expecting both to govern together; syntax/module restrictions apply to combinations.

Optional or advanced algorithms such as random, response-time-based selection, or cookie stickiness may depend on **version, module, or commercial editions**. Always verify what your actual Nginx build supports instead of assuming every feature is available in open-source builds.

### Request-based or connection-based load balancing?

In a typical HTTP reverse proxy, Nginx selects an upstream peer when starting to process a request that needs proxying. A request may reuse an existing upstream connection kept open via keepalive; **physical connections and HTTP requests are not the same unit**. Therefore:

- Do not use the count of unique TCP connections to infer the exact number of HTTP requests distributed.
- Do not assume a connection from a browser to Nginx must stay pinned to a single backend.
- A streaming/WebSocket request may hold a connection open for a long time; a short HTTP request can finish very quickly.
- Client-side HTTP/2 can multiplex many streams over one connection; that does not require all requests to go to the same backend.

## 8. Upstream member parameters

Inside each group, `server` lines can take parameters controlling selection, failures, and standby behavior:

```nginx
upstream app_pool {
    server 10.0.0.11:3000 weight=3 max_fails=2 fail_timeout=10s;
    server 10.0.0.12:3000 weight=1 max_fails=2 fail_timeout=10s;
    server 10.0.0.13:3000 backup;
}
```

| Parameter | Basic meaning | Misconceptions to avoid |
|---|---|---|
| `weight=N` | Relative weight when selecting a backend | Not a maximum request limit or CPU cap |
| `max_fails=N` | Number of unsuccessful attempts counted within the observation window before temporarily treating the server as unavailable | Does not count every HTTP status as an error under the same rule |
| `fail_timeout=10s` | Failure observation window and the period a server is temporarily avoided under passive checks | Not a request timeout or an active health check interval |
| `backup` | Marks a standby backend used when primary backends are unavailable | Does not mean it continuously receives a fixed percentage of requests |
| `down` | Marks a member as not eligible for selection | Does not auto-recover via active health checks |
| `max_conns=N` | Limits active connections to a member as supported by the mechanism/module | Not a requests/sec cap or an absolute total socket limit in every configuration |

Some parameters have combination restrictions with algorithms like `ip_hash`/`hash`; you must verify the syntax accepted by your specific Nginx version. Do not arbitrarily combine options just because each line looks valid individually.

### 8.1. Backup is not an “extra power machine”

If backend C is marked `backup`, Nginx prefers primary backends A and B as long as they are considered available. When the primary group cannot serve requests, C can receive requests according to backup rules. Always check failover rules and C's capacity: if C can only handle part of the load, having a backup will not preserve full performance in all cases.

### 8.2. Down explicitly removes a server from distribution

```nginx
upstream app_pool {
    server 10.0.0.11:3000;
    server 10.0.0.12:3000 down;
}
```

In this example, B is excluded from selection under the current configuration. This form can be used during controlled operations, but **it is not a complete connection-draining workflow**: in-flight requests/connections and long-lived sessions require separate handling policies.

Do not edit production configurations to mark a server `down` without change control and capacity validation for the remaining machines.

## 9. Passive health check: how does Nginx know a backend is failing?

In most common open-source Nginx HTTP upstream configurations, the baseline mechanism is **passive failure detection**. Nginx learns from actual attempts to connect, send a request, and receive a response, and uses `max_fails`/`fail_timeout` rules to temporarily avoid a peer.

Example:

```nginx
upstream app_pool {
    server 10.0.0.11:3000 max_fails=2 fail_timeout=10s;
    server 10.0.0.12:3000 max_fails=2 fail_timeout=10s;
}
```

Conceptually: if a backend experiences enough attempts considered unsuccessful within the observation window, Nginx can temporarily skip that backend for `fail_timeout`, and then try using it again under the passive mechanism.

**Not every HTTP 4xx/5xx status automatically marks a peer as failed.** Which kinds of attempts count as unsuccessful is tied to `proxy_next_upstream`; for example, connection errors and timeouts are treated differently from HTTP 404. Do not rely on an application-level 404 response assuming Nginx will automatically drop the backend.

### 9.1. A single member is a special case

For a group with only one backend, Nginx applies a special rule: the server's `max_fails` and `fail_timeout` parameters do not work the same way as in a multi-peer group; a single server is not permanently removed from selection in the same manner. Because no other peer exists, “automatically failing over to another machine” cannot happen.

Real failover requires **at least one eligible alternative target**, along with prepared data and sessions so it can handle requests.

### 9.2. Active health checks differ from passive health checks

An **active health check** is when the proxy proactively calls an endpoint such as `/healthz` on a schedule even when there are no user requests, and uses the result to evaluate backend status. This capability must be distinguished from passive health checks driven by real traffic.

In many default open-source Nginx builds, simply writing:

```nginx
location = /healthz {
    return 200 "ok\n";
}
```

**does not automatically enable** an active health checker for an `upstream` group. Certain active health check features exist in NGINX Plus or other modules/solutions depending on deployment. Do not state that configuring `max_fails`/`fail_timeout` will cause Nginx to ping `/healthz` on its own.

A health endpoint is still useful for external load balancers, Kubernetes probes, or separately configured monitoring systems.

### 9.3. Zone and upstream state across multiple workers

Certain operational state and load-balancing statistics may need to be shared across Nginx workers. The `zone` directive inside an upstream provides a shared memory region to store the group's runtime state/configuration for supported features:

```nginx
upstream app_pool {
    zone app_pool 64k;

    server 10.0.0.11:3000;
    server 10.0.0.12:3000;
}
```

`zone` does not mean active health checks are enabled. Nor is it a response buffer or an application session store. The memory size must fit the number of peers and actual features; 64 KiB is only an illustration.

Without `zone`, some state may be managed per worker, leading to slightly inconsistent views across workers. When observing ratios or error counts in multi-worker production environments, inspect aggregated values over time and configuration specifics.

## 10. Request retries: proxy_next_upstream and safety limits

When a backend fails, Nginx can try another peer if alternatives remain and **the request is still eligible for retry**. The `proxy_next_upstream` directive controls which situations allow considering the next peer.

Example:

```nginx
location /api/ {
    proxy_pass http://app_pool;

    proxy_next_upstream error timeout http_502 http_503 http_504;
    proxy_next_upstream_tries 2;
    proxy_next_upstream_timeout 5s;
}
```

Explanation:

- `error`: upstream communication errors eligible for trying the next peer.
- `timeout`: timeouts during upstream-related phases within the scope of the directive.
- `http_502`, `http_503`, `http_504`: listed upstream statuses that trigger considering the next peer.
- `proxy_next_upstream_tries 2`: caps the **total number of upstream attempts for the request** at that maximum, including the initial attempt, subject to actual conditions.
- `proxy_next_upstream_timeout 5s`: caps the time spent on the upstream retry chain under this directive, without replacing individual connect/read timeouts.

Retrying is not possible when only one peer is available, when request data cannot be safely re-sent, or when part of the response has already been sent to the client. Retry mechanics have more conditions than “see 503, definitely resend.”

### Be careful with POST and operations with side effects

Suppose a backend has already written an order to the database, but Nginx loses the connection before receiving the response. Retrying the same POST to another backend can create a **duplicate order** if the application does not support idempotency.

By default, Nginx restricts retrying **non-idempotent** methods like `POST`/`PATCH`/`LOCK` once the request has been sent to an upstream, unless explicitly permitted. Do not enable retrying non-idempotent requests just to lower error rates without idempotency keys, deduplication, or application-level transactions.

Note that `proxy_request_buffering off` can stream the request body incrementally to the backend, which **limits retry capability** once body transmission has started. Retry design must consider HTTP method, body buffering, transmission phase, and response state.

## 11. Upstream keepalive: reusing connections is not re-selecting requests

Nginx can keep already-open HTTP connections to backends to reduce TCP connection setup overhead for subsequent requests.

Clear configuration example compatible across many versions:

```nginx
upstream app_pool {
    server 10.0.0.11:3000;
    server 10.0.0.12:3000;
    keepalive 32;
}

server {
    listen 80;
    server_name app.example.test;

    location / {
        proxy_pass http://app_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
    }
}
```

`keepalive 32;` in an upstream relates to the number of **idle upstream connections retained in the cache** per Nginx's mechanism—it is neither a cap of 32 total connections nor 32 requests/second. Newer Nginx versions may change some HTTP upstream defaults; inspect the active directives rather than relying on older version defaults.

Be sure to distinguish:

| Concept | Unit | Example |
|---|---|---|
| HTTP request | One application request | `GET /api/orders` |
| Client–Nginx connection | TCP/TLS or HTTP/2 connection to the reverse proxy | One keepalive client |
| Nginx–backend connection | Upstream connection eligible for reuse | TCP to `10.0.0.11:3000` |
| Keepalive pool | Cache of idle upstream connections | `keepalive 32;` |
| Backend weight | Relative peer selection ratio | `weight=3` |
| `least_conn` input | Number of active upstream connections at selection time | 10 vs. 4 |

**Enabling upstream keepalive does not mean “one backend per client.”** One HTTP/1.1 client sending multiple requests can be distributed across multiple backends over those requests, depending on the algorithm and affinity rules. Conversely, a single backend connection can be reused across multiple requests over time.

When using WebSockets or long-lived streaming responses, keep in mind that connections stay occupied longer and affect algorithm choices and capacity.

## 12. Lab: observing load balancing with three Nginx servers on one host

The lab below does not require a separate Node.js or Python application. One Nginx acts as a **reverse proxy** on port `18080`, alongside two **simulated backends** listening on `19001` and `19002`. Each backend returns its own name so you can observe which one was selected.

The example assumes Nginx is installed on Linux and `curl` is available. The configuration below goes **inside the `http` context**. If your installation includes `/etc/nginx/conf.d/*.conf` from `http`, you can place the `upstream` and `server` blocks in a test file there; **do not insert another nested `http` block**. Do not overwrite production configuration.

### 12.1. Configuring the upstream and two test backends

```nginx
# Backend group using the default round-robin algorithm.
upstream lab_pool {
    server 127.0.0.1:19001;
    server 127.0.0.1:19002;
}

# Backend A.
server {
    listen 127.0.0.1:19001;
    server_name backend-a.test;

    location / {
        default_type text/plain;
        add_header X-Lab-Backend "A" always;
        return 200 "backend=A\nuri=$request_uri\n";
    }
}

# Backend B.
server {
    listen 127.0.0.1:19002;
    server_name backend-b.test;

    location / {
        default_type text/plain;
        add_header X-Lab-Backend "B" always;
        return 200 "backend=B\nuri=$request_uri\n";
    }
}

# Frontend Nginx reverse proxy.
server {
    listen 127.0.0.1:18080;
    server_name lb.test;

    location / {
        proxy_pass http://lab_pool;
        proxy_set_header Host $host;
    }
}
```

With `proxy_pass http://lab_pool;` (no URI after the group name), the simulated backends normally receive the same request target URI sent by the client when there is no rewrite.

Ports `18080`, `19001`, and `19002` are for lab use only. If another service is already using them, switch to free ports and update all references. Backends A and B do not proxy further; they return responses immediately and therefore create no proxy loop.

### 12.2. Validating the configuration

```bash
sudo nginx -t
sudo nginx -s reload
sudo ss -ltnp | grep -E ':18080|:19001|:19002'
```

Only reload if `nginx -t` succeeds. If running Nginx inside a container, loopback addresses belong to the container's network namespace, and `curl` commands must run in the appropriate network environment rather than blindly on the host.

### 12.3. Sending multiple requests and observing backend responses

```bash
for i in $(seq 1 12); do
    curl -sS -H 'Host: lb.test' \
      'http://127.0.0.1:18080/api/orders?limit=10'
done
```

Each response looks like:

```text
backend=A
uri=/api/orders?limit=10
```

or:

```text
backend=B
uri=/api/orders?limit=10
```

When no backend is failing and weights are equal to 1, over enough requests you will typically observe both backends receiving traffic. The response sequence does not have to alternate strictly A/B on every run.

Inspect headers as well:

```bash
curl -i -H 'Host: lb.test' \
  'http://127.0.0.1:18080/api/orders'
```

The Nginx proxy normally forwards the `X-Lab-Backend` header from the backend to the client, so the response will contain `X-Lab-Backend: A` or `X-Lab-Backend: B`.

### 12.4. Changing weights to 3:1

Replace **only the lab's upstream block** with:

```nginx
upstream lab_pool {
    server 127.0.0.1:19001 weight=3;
    server 127.0.0.1:19002 weight=1;
}
```

Test and reload the configuration, then send multiple requests. Over a sufficiently large sample, A's selection share is typically higher than B's, approaching a 3:1 weight ratio when there are no errors. Because each `curl` call is not guaranteed to hit the same worker or state, treat this test as an empirical observation rather than proof of an exact ratio per group of four requests.

If you want to count responses, you can filter the bodies in a Linux shell:

```bash
for i in $(seq 1 100); do
    curl -sS -H 'Host: lb.test' \
      'http://127.0.0.1:18080/demo'
done | grep '^backend=' | sort | uniq -c
```

This command counts received responses, **not** an exact log of internal algorithm selections when retries or errors occur. If connection errors occur, check HTTP status codes and logs so failed requests are not silently ignored.

### 12.5. Trying least_conn conceptually

You can replace the upstream block with:

```nginx
upstream lab_pool {
    least_conn;
    server 127.0.0.1:19001;
    server 127.0.0.1:19002;
}
```

Because both A and B respond to `return 200` very quickly, concurrency in this lab is usually low, so **you should not expect to see a dramatic difference** from `least_conn`. Testing the algorithm under realistic load requires backends with latency, multiple concurrent clients, and connection-state observation; that is a dedicated load-testing exercise.

### 12.6. Testing an unavailable backend

Once you understand the normal lab behavior, you can **temporarily** change one upstream line in the test environment to a port with no listening service:

```nginx
upstream lab_pool {
    server 127.0.0.1:19001;
    server 127.0.0.1:19999 max_fails=1 fail_timeout=10s;
}
```

When `19999` truly has no listener, Nginx may encounter a connection error to that peer, subject to retry options and passive health behavior; the final response may still succeed via backend A or fail if retrying is not possible. **Do not assume every request must return the same status.** Check the error log and `$upstream_addr` to see which requests attempted the failing peer.

After the test, **restore the original lab upstream configuration** and reload once valid. Do not leave `19999` in production configurations.

## 13. Logging: knowing which backend handled a request

In a multi-backend system, investigating “intermittent failures” is difficult without upstream details.

You can create a `log_format` in the `http` context:

```nginx
log_format upstream_diag
    '$remote_addr "$request" status=$status '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_connect_time="$upstream_connect_time" '
    'upstream_response_time="$upstream_response_time" '
    'request_time=$request_time';
```

Inside the frontend Nginx `server`:

```nginx
access_log /var/log/nginx/upstream_diag.log upstream_diag;
```

Key variables:

| Variable | Common meaning |
|---|---|
| `$upstream_addr` | Address of the backend(s) Nginx contacted |
| `$upstream_status` | Status codes from upstream attempts |
| `$upstream_connect_time` | Time spent connecting to upstream |
| `$upstream_response_time` | Time spent receiving upstream response |
| `$request_time` | Total request processing time at Nginx |
| `$status` | HTTP status Nginx sent to the client |

Illustrative example:

```text
198.51.100.27 "GET /api/orders HTTP/1.1" status=200 upstream_addr="10.0.0.11:3000" upstream_status="200" upstream_connect_time="0.001" upstream_response_time="0.015" request_time=0.016
```

Addresses `198.51.100.27` and `10.0.0.11` are used for documentation. When **multiple upstream attempts** occur, `$upstream_addr`, `$upstream_status`, and timing variables can contain **multiple values**, not just a single address. When analyzing distribution, you need to know which backend ultimately handled the request and whether retries took place.

Example:

```text
upstream_addr="10.0.0.11:3000, 10.0.0.12:3000"
upstream_status="502, 200"
```

This line illustrates a retry sequence, not a guaranteed output from the lab. If upstream status is 200 after a 502, the client may only see 200 while the system still has a failing backend that requires investigation.

**Note:** upstream variables are empty if the request is served directly by Nginx without contacting a backend. Log paths and write permissions depend on your Linux installation. Do not log request bodies or sensitive tokens just to inspect load-balancing algorithms.

### When to use metrics instead of just reading logs?

To evaluate an algorithm, observe over a sufficiently long period:

- Request/response rate per backend.
- HTTP 5xx, timeouts, refused connections, and retry counts.
- p50/p95/p99 response times per backend.
- CPU, RAM, queues, active connections, and application limits.
- Behavior shifts when a backend is temporarily removed or added to the group.

**Balancing request counts** does not guarantee **balanced resource usage**. One backend might receive fewer requests yet handle much heavier ones.

## 14. Relationship with sessions, caching, WebSockets, and gRPC

### 14.1. Application sessions

If a login session exists only in backend A's memory, a subsequent request sent to B can lose session state. Round-robin does not automatically migrate sessions from A to B.

Common architectural solutions are storing sessions in a shared store, using tokens verifiable by every backend, or designing bounded affinity with failover. `ip_hash` can help some legacy setups, but risks from NAT, changing IPs, and failing backends remain.

### 14.2. Caching

If Nginx uses `proxy_cache` in front, a **cache hit** may not select any backend at all. When measuring upstream load, distinguish between client requests hitting Nginx and requests actually forwarded to backends. A caching policy can drastically reduce traffic to `upstream` without the distribution algorithm having changed.

If caching lives on **each backend**, key-based hashing can increase the chance that requests for the same content land on the same machine and keep its cache warm; however, it also introduces the risk of uneven load if keys are skewed.

### 14.3. WebSockets and long-lived connections

WebSockets usually begin with an HTTP upgrade request and then maintain a long-lived connection. The backend chosen at connection setup is not arbitrarily changed mid-connection by Nginx via round-robin as individual HTTP requests are.

In systems with many long-lived WebSocket connections, consider the algorithm, connection counts, timeouts, backend resources, and shared state across nodes. Broadcast or group chat features generally require a message bus or shared state store; load balancing does not automatically synchronize messages across backends.

### 14.4. gRPC

Nginx HTTP includes a module and the `grpc_pass` directive for proxying HTTP/2-based gRPC. Upstream groups can also be used with matching gRPC configurations, but HTTP/1.1 directives like `proxy_set_header Connection` should not be blindly copied over to gRPC.

A gRPC stream can live for a long time and carry many messages; do not treat each message as an independent HTTP request re-balanced across backends. Design routing/sessions and evaluate load according to stream characteristics.

### 14.5. TLS and hops

You can terminate HTTPS at Nginx and use HTTP to the backends:

```text
Client ──HTTPS──> Nginx ──HTTP──> app_pool
```

Or use HTTPS on the upstream hop as well:

```nginx
location / {
    proxy_pass https://app_pool;
    proxy_ssl_server_name on;
}
```

With real upstream TLS, configure CA trust, server names, certificate verification, and proper security settings; `proxy_ssl_server_name on` is only part of the setup. Having multiple backends does not change the fundamental rules of securing each hop.

## 15. Common errors and misconceptions

| Symptom | Possible cause | Check steps |
|---|---|---|
| All requests hit one backend | `ip_hash` with shared IP, fixed hash key, skewed weights, or other backends marked out | `nginx -T`, actual client IP, algorithm, upstream logs |
| 3:1 ratio not visible in first 4 requests | Weighted RR does not guarantee exact counts on tiny samples | Test with many requests and inspect logs |
| Nginx randomly returns 502/504 | Some backends failing, timing out, or protocol mismatch | `$upstream_addr`, `$upstream_status`, error log |
| Backends return 404 despite healthy upstream connection | Wrong `proxy_pass` URI or rewrite | Compare URI received by backend with `location` |
| Sessions “appear and disappear” | Sessions stored only in per-node RAM | Shared sessions/tokens or appropriate affinity |
| Backup backend receives no traffic while A/B are healthy | Expected standby behavior by design | Check `backup` config and primary status |
| `max_fails` set but errors still happen | Passive checks require traffic, have failure windows and retry limits | `max_fails`, `fail_timeout`, `proxy_next_upstream` |
| Single peer expected to auto-failover | No eligible alternative target exists | Add a real second backend |
| Backend A CPU high despite equal request count with B | Different request costs, cache, or data skew | Compare p95 CPU, request types, processing times |
| Added `keepalive` thinking it caps connections | `keepalive` primarily caches idle connections | Distinguish pool from `max_conns` |
| CDN causes `ip_hash` to skew distribution | Nginx sees proxy IP | Real IP with trusted sources, check NAT |
| Retries create duplicate operations | Retrying requests with side effects | Idempotency, retry limits, monitoring |

### A practical diagnostic workflow

**Step 1 — Verify the configuration Nginx actually loaded.**

```bash
sudo nginx -t
sudo nginx -T
```

`nginx -t` validates syntax; `nginx -T` prints the full configuration after includes. Only inspect output in authorized environments because configs can include deployment details.

**Step 2 — Verify DNS, IP/port, and connectivity from Nginx.** Nginx must be able to reach each backend; check that backends are truly listening and firewalls allow traffic. If upstream TLS is used, verify the protocol and certificates.

**Step 3 — Confirm requests enter the expected server/location.** Another virtual host or regex location might `proxy_pass` to a different upstream, making you think the algorithm is not distributing traffic.

**Step 4 — Enable logging with `upstream_addr`/`status`/`time`.** Match failed requests against every backend tried instead of looking only at the final HTTP status.

**Step 5 — Test with a sufficiently large sample.** Send requests using `curl` and measure responses, keeping in mind that cache hits or retries can make counts differ from total client requests.

**Step 6 — Change only one factor at a time.** For example, keep backends unchanged while switching algorithms, or keep the algorithm unchanged while adjusting weights. Record before/after results so you know which change helped.

## 16. Self-check exercises

### Exercise 1 — Distinguishing upstream from public server

Given:

```nginx
upstream api_pool {
    server 10.0.0.11:9000;
    server 10.0.0.12:9000;
}

server {
    listen 80;
    server_name api.example.test;
    location / {
        proxy_pass http://api_pool;
    }
}
```

**Question:** What port does Nginx listen on for clients, how many backends are there, and which directive selects the group?

**Answer:** Public Nginx listens on port 80; there are two backends on port 9000; `proxy_pass http://api_pool;` selects the upstream group so the proxy module can choose a peer.

### Exercise 2 — Weighted distribution

```nginx
upstream pool {
    server 10.0.0.11:9000 weight=4;
    server 10.0.0.12:9000 weight=1;
}
```

**Question:** What is the theoretical steady-state selection ratio?

**Answer:** A:B is close to 4:1 over many requests, corresponding to 80% and 20% by weight. It does not guarantee that every exact batch of 5 requests sends 4 to A and 1 to B under all conditions.

### Exercise 3 — Least connections

Backend A has 20 active connections and B has 3; both have equal weight and are available. Under `least_conn`, which backend tends to be preferred?

**Answer:** B, because it has fewer active connections. However, the algorithm does not directly measure CPU or per-request processing time.

### Exercise 4 — IP hash behind a CDN

Nginx receives thousands of clients through two CDN IP addresses. What problem can occur when using `ip_hash`?

**Answer:** Nginx may see primarily the CDN IPs instead of user IPs, routing many requests to only a subset of backends. You need to restore the logical client IP through trusted proxies and consider other affinity strategies or stateless sessions.

### Exercise 5 — Query strings and hash

```nginx
upstream cache_pool {
    hash $request_uri consistent;
    server 10.0.0.11:9000;
    server 10.0.0.12:9000;
}
```

Must the two URIs `/catalog/items?page=1` and `/catalog/items?page=2` go to the same backend?

**Answer:** No. `$request_uri` normally includes the query string, so two different values can hash to different backends. Key selection must align with actual affinity/caching goals.

### Exercise 6 — Backup and failure

```nginx
upstream pool {
    server 10.0.0.11:9000;
    server 10.0.0.12:9000 backup;
}
```

**Question:** Does B receive 50% of requests?

**Answer:** No. B is a backup; while A is available, B does not receive an equal share like a primary backend. B is considered when the primary group can no longer serve requests under upstream rules.

### Exercise 7 — Retrying POST

A client sends a POST to create an order; backend A may have written the data before Nginx lost the connection prior to receiving the response. Should non-idempotent retries be enabled unconditionally to reduce errors?

**Answer:** No. That risks creating duplicate orders. You need idempotency keys/deduplication or suitable transaction design before allowing retries with side effects.

### Exercise 8 — Distinguishing algorithm bugs from URL errors

```nginx
location /api/ {
    proxy_pass http://app_pool/;
}
```

Backends only expose `/api/orders`. Clients request `/api/orders` and both backends return 404. Is this necessarily a round-robin bug?

**Answer:** No. In a normal prefix location, `/api/` is replaced with `/`, so backends receive `/orders`. To preserve `/api/orders`, omit the trailing URI after the upstream name: `proxy_pass http://app_pool;`.

### Exercise 9 — Checking distribution

You see 100 requests reach Nginx, but upstream logs show only 60 requests reaching backends. Why?

**Answer:** Remaining requests may have been served from cache, answered directly by Nginx, rate-limited/rejected before proxying, or routed to another location. Check `$status`, `$upstream_addr`, cache status (if any), and location rules.

### Exercise 10 — Keepalive

Does `keepalive 32;` in an `upstream` mean the group can open at most 32 connections or accept at most 32 requests/second?

**Answer:** No. The directive controls the cache of idle upstream connections per Nginx's mechanism; total active connections and throughput must be checked via other metrics.

## 17. Summary and references

**Key takeaways:**

- `upstream` in the HTTP context declares a **backend group**; `proxy_pass` binds a route to that group.
- By default, Nginx typically uses **weighted round-robin**; `weight` expresses relative capacity/selection ratio, not a request cap.
- `least_conn` prefers peers by active connections; `ip_hash` hashes client IP; `hash` uses a request key. Algorithm choice depends on workload characteristics and affinity requirements.
- `max_fails`/`fail_timeout` primarily serve **passive** failure detection, not active health checks. `backup` provides standby targets when primaries are unavailable.
- `proxy_next_upstream` can allow trying another backend, subject to limits around response/body transmission and safety for non-idempotent methods.
- Upstream `keepalive` retains idle connections for reuse; it neither caps total connections nor guarantees sticky sessions.
- Observe real behavior using **`$upstream_addr`, `$upstream_status`, and upstream timings**. Request ratios alone do not reflect CPU, latency, or backend correctness.
- Load balancing does not replace shared sessions/data, network security, monitoring, cache policies, or application resilience.

Official documentation for checking version-specific features and semantics in Nginx:

- [Nginx — ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): `upstream`, `server`, `weight`, `least_conn`, `ip_hash`, `hash`, `backup`, and peer states.
- [Nginx — HTTP load balancing](https://nginx.org/en/docs/http/load_balancing.html): backend selection and common algorithms.
- [Nginx — proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass): request forwarding, URI handling, and upstream addresses.
- [Nginx — proxy_next_upstream](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_next_upstream): conditions for trying another peer and retry limits.
- [Nginx — upstream keepalive](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#keepalive): reusable upstream connections.

When building an upstream group, start by asking **“are the backends truly interchangeable, and what signal should distribute requests?”**. Then verify with backends returning distinct identifiers, a large enough `curl` sample, and access logs containing upstream fields. That approach helps you apply algorithms properly and avoid mistaking URI, session, or connectivity bugs for load-balancing issues.
