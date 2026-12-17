# Role of Shared Memory Between Workers

## 1. Architectural Problem: Multiple Workers, One Nginx Service

Nginx normally runs with a **one master process managing multiple worker processes** model. The master reads configuration, initializes resources, and coordinates startups and reloads. Workers perform most of the work handling connections, requests, and responses in an event-driven model. You can run one or multiple workers; `worker_processes auto;` lets Nginx determine the worker count from the environment.

Each worker is an **independent operating system process**. Normal memory in one worker does not automatically synchronize with another. However, policies such as "each IP address may send at most a given rate of requests" or "workers share awareness of backend state for load balancing" require a shared view. Nginx addresses part of this need with **shared memory**, typically configured as **shared memory zones**.

This lesson is part of the **Architecture** chapter in the **NETWORK_PROXY_NGINX** module: understanding shared memory explains how Nginx behaves consistently as a web server and reverse proxy, and prepares you for configuring upstreams, load balancing, caching, TLS/HTTPS, access control, rate limiting, logging, and troubleshooting. WebSocket and gRPC applications still pass through workers, though not every piece of state for those protocols is shared via zones.

### Overall Diagram

~~~mermaid
flowchart TB
    M["Master process\nReads config, manages workers"]
    M --> W1["Worker 1\nOwn connections, requests, sockets"]
    M --> W2["Worker 2\nOwn connections, requests, sockets"]
    M --> W3["Worker 3\nOwn connections, requests, sockets"]
    W1 <--> Z[("Shared memory zones\nShared state")]
    W2 <--> Z
    W3 <--> Z
    W1 --> U["Upstream / Backend"]
    W2 --> U
    W3 --> U
    Z -.-> C[("Cache metadata / rate-limit state /\nupstream state / TLS sessions")]
~~~

The arrows between workers and shared memory depict access to common data regions. They do **not** imply every request passes through the master, nor that all three workers share one memory block holding every request or socket.

To see the benefit clearly, suppose Nginx has four workers and wants to limit each IP to **5 requests/second**. If each worker only counted its own requests, a client whose requests land across all four workers could exceed the 5 req/sec service policy. When workers use the **same zone** for the same IP key, Nginx enforces the limit against shared state rather than four isolated counters.

> Shared memory lets workers **coordinate on data explicitly defined as shared**. It does not turn all data structures, connections, or worker RAM into shared data.

## 2. How Do Private Memory and Shared Memory Differ?

### Private Memory per Worker

The operating system gives each process its own address space. In Nginx, most transient processing belongs to each worker:

- State of a request currently handled by that worker, plus normal request and response buffers.
- TCP/HTTP connections managed by that worker; a connection's socket does not automatically migrate to another worker.
- Backend keepalive connections cached inside each worker's connection pool when upstream keepalive is enabled.
- Variables, data structures, and counters that a module does not explicitly place in shared memory.

For instance, worker 1 holding an HTTP keepalive connection to backend A does not mean worker 2 can borrow that socket directly. Certain memory regions or resources inherited at fork time may benefit from OS copy-on-write, but **copy-on-write is not a continuous state synchronization mechanism** across workers.

### Shared Memory

Shared memory is a region mapped so multiple processes access the same data. In Nginx, modules can place coordination structures into zones, for example:

| Need | Common Nginx Configuration | Shared Data |
| --- | --- | --- |
| Request rate limiting | `limit_req_zone` | State supporting the rate-limiting algorithm per key, such as IP. |
| Concurrent request limiting | `limit_conn_zone` | Active request/"connection" counts per key within module rules. |
| Proxy cache metadata memory | `proxy_cache_path ... keys_zone=...` | Cache keys and metadata managing cache entries. |
| Coordinating backend group state | `upstream ... { zone ...; }` | Runtime state and configuration of the upstream group supported for sharing by the module. |
| TLS session reuse | `ssl_session_cache shared:NAME:SIZE` | TLS session information for session resumption, depending on version/protocol. |

These are **different zones serving different purposes**. Declaring a rate-limit zone does not create shared counters for upstreams or TLS. There is no single "universal shared memory store" automatically used by every module.

### Scenarios With and Without Sharing

| Scenario | If Data Resides Only Per Worker | When Module Uses Appropriate Shared Memory |
| --- | --- | --- |
| A client hits different workers sequentially | Each worker sees only its own history of that client | Workers enforce quotas from shared state per key. |
| Multiple workers observe backend failures | Failure counts may be tracked separately | Upstream group state can be shared as configured. |
| One worker creates a cache entry | Metadata would be inconsistent if kept only in process memory | Workers can look up cache entries in the shared index zone. |
| One worker holds an upstream keepalive socket | Socket remains owned by that worker | A shared memory zone does **not** turn keepalive sockets into shared resources. |

## 3. How Do Shared Memory Zones Work?

### 3.1. Zones Have a Name and a Size

Many modules require configuring a **zone name** and **size**, such as:

~~~nginx
limit_req_zone $binary_remote_addr zone=per_ip_requests:10m rate=5r/s;
~~~

Meaning:

- `$binary_remote_addr`: value used as the **key**, here the binary IP address of the peer observed by Nginx.
- `per_ip_requests`: **name** of the memory zone referenced wherever the limit is applied.
- `10m`: size of the shared memory zone—**not** 10 MB of RAM per IP and **not** 10 MB per worker.
- `rate=5r/s`: rate-limiting policy, not the zone size.

With a multi-worker Nginx instance, all workers using this config access the same `per_ip_requests` zone. Entries are indexed by IP key inside the zone, accumulating an IP's activity across workers.

### 3.2. Why Is Synchronization Required?

Suppose two workers simultaneously want to update the state for the same IP:

1. Worker A reads the timestamp and current usage for that IP.
2. Worker B also reads that state.
3. If both write updates independently without coordination, one update can overwrite the other or corrupt state.

Nginx and its modules use synchronization mechanisms implemented in core/modules, including locks or atomic operations where appropriate, to protect shared data. Nginx modules commonly manage allocations in shared regions via a **slab allocator**; storage structure details vary by module.

This introduces a trade-off: shared state keeps policies consistent across workers, yet operations cannot freely mutate shared locations without synchronization. Under a huge number of keys and high contention, locking, memory access, allocation, and evicting stale entries can affect performance.

An Nginx administrator **does not need to write mutexes** for standard directives. Your job is to understand sharing scope, pick appropriate keys, provision adequate size, and watch for symptoms of zone pressure.

### 3.3. What Does a Zone Hold, and What Does It Not Hold?

Shared memory does not mean caching web responses in RAM. What a zone contains is determined by the module:

- A `limit_req` zone stores state needed to compute rate limits per key; it does not store full HTTP bodies.
- A proxy cache `keys_zone` holds **keys and metadata**. With filesystem proxy caching, **cached response bodies reside on disk** at the declared path.
- An `upstream` zone stores backend group data Nginx needs to share; it does not contain the backend application.
- An `ssl_session_cache` zone holds data for TLS session resumption; it is not a store of full HTTPS requests.
- Even when shared memory is used, individual request buffers and active connections are still handled by workers.

## 4. The Primary Example: Consistent Rate Limiting Across Workers

Consider an API fronted by Nginx. The goal is to limit each IP to an average of 5 requests/sec, with a burst allowance. Illustrative config:

~~~nginx
http {
    # Declare key, zone size, and rate.
    limit_req_zone $binary_remote_addr zone=api_rate:10m rate=5r/s;

    server {
        listen 8080;
        server_name api.example.test;

        location /api/ {
            # Enforce policy on requests matching this location.
            limit_req zone=api_rate burst=10 nodelay;
            limit_req_status 429;

            proxy_pass http://127.0.0.1:3000;
        }
    }
}
~~~

**Key points to remember:**

1. `limit_req_zone` creates the shared zone and defines how usage is measured per key; declared in the `http` context.
2. `limit_req` applies that zone inside `server` or `location`, where enforcement takes effect.
3. When multiple workers receive requests from the **same IP**, that IP's activity is accounted against the shared zone.
4. `rate=5r/s` is a time-based rate-limiting algorithm, **not a fixed counter reset strictly once per second**.
5. `burst=10 nodelay` allows a burst above the steady rate to be served immediately within the burst budget; excess requests are rejected, returning HTTP `429` in this example. Omitting `nodelay` delays queued burst requests instead of serving them immediately, per module behavior.

Do not interpret this example as "every exact second yields at most five responses." Exact behavior depends on burst size, request arrival cadence, and Nginx's time accounting.

### Choosing a Reliable Key

In the example, `$binary_remote_addr` represents the IP address Nginx sees after applying any client-IP resolution config. When Nginx sits **behind a CDN, load balancer, or another proxy**, the direct peer address may be the upstream proxy's IP. Consequently, many legitimate users get lumped under **one** rate-limit key.

You can configure the Real IP module to extract the real client IP, but only trust forwarding headers from **trusted proxies**, declared via `set_real_ip_from` and matching `real_ip_header` for your architecture. Directly keying off an unvalidated `X-Forwarded-For` allows spoofing or quota fragmentation.

Beyond IP, keys can use an authenticated application identity when the system provides a trustworthy value. Key choice and presence determine who shares the same quota.

### Do Not Confuse with `limit_conn_zone`

~~~nginx
http {
    limit_conn_zone $binary_remote_addr zone=api_concurrency:10m;

    server {
        listen 8080;
        server_name api.example.test;

        location /api/ {
            limit_conn api_concurrency 20;
            proxy_pass http://127.0.0.1:3000;
        }
    }
}
~~~

`limit_req` controls **request rate**, whereas `limit_conn` controls the number of concurrent active requests/"connections" counted by module rules. With `limit_conn`, a connection is only counted once request headers have been completely read and the request is being processed; for HTTP/2 or HTTP/3, concurrent requests can each be counted separately. Thus `limit_conn 20` is **not** a hard cap of 20 TCP sockets per IP in every state.

Both mechanisms rely on shared state so workers do not enforce isolated per-worker limits.

## 5. Shared Memory in Proxy Cache: Metadata vs. Content

A reverse proxy cache typically needs two things together:

- **Content store**: response bodies, related headers, and cached files stored by Nginx on the filesystem.
- **Metadata store**: mapping cache keys to entries, lookup data, and cache coordination, typically in `keys_zone`.

Example in the `http` context:

~~~nginx
proxy_cache_path /var/cache/nginx/assets
    levels=1:2
    keys_zone=assets_meta:20m
    max_size=1g
    inactive=30m
    use_temp_path=off;

server {
    listen 8080;
    server_name static.example.test;

    location /assets/ {
        proxy_cache assets_meta;
        proxy_cache_valid 200 10m;
        proxy_cache_lock on;

        proxy_pass http://127.0.0.1:3000;
        add_header X-Cache-Status $upstream_cache_status always;
    }
}
~~~

Breakdown of each part:

| Component | Role |
| --- | --- |
| `/var/cache/nginx/assets` | Filesystem directory storing cached items; must exist with proper permissions. |
| `keys_zone=assets_meta:20m` | Allocates 20 MB of shared memory for **keys and metadata**; not 20 MB for bodies. |
| `max_size=1g` | Target cap for total disk cache size managed by cache manager; not zone RAM limit. |
| `inactive=30m` | Entries unaccessed for this duration may be evicted even if their freshness lifetime has not expired. |
| `proxy_cache assets_meta` | Activates the named cache zone for this location. |
| `proxy_cache_valid 200 10m` | Sets cache duration for 200 responses when Nginx applies this rule, subject to other cache headers/policies. |
| `proxy_cache_lock on` | Coordinates concurrent requests for the same uncached key to reduce simultaneous backend hits. |
| `$upstream_cache_status` | Log/header variable showing states such as `HIT`, `MISS`, `BYPASS`, or `EXPIRED`. |

**Cache Flow Diagram:**

~~~mermaid
flowchart LR
    R["Request arrives at worker"] --> K{"Lookup key\nin shared zone"}
    K -->|"Usable entry exists"| D[("Read content\nfrom disk")]
    D --> O["Response to client"]
    K -->|"MISS or needs update"| B["Call upstream"]
    B --> S["Store cache entry if eligible"]
    S --> K
    S --> O
~~~

This diagram simplifies logical flow; real execution checks expiration, HTTP policies, key locking, and non-cacheable cases.

When Nginx restarts, **disk files can remain** in the cache directory, but the new shared memory zone does not automatically retain RAM contents from the prior process. The **cache loader** incrementally repopulates metadata for existing disk entries; the **cache manager** handles evictions according to policy. Hence distinguish "cache was wiped" from "cache index is still being rebuilt."

In a multi-node Nginx deployment, each node usually has its own disk cache and shared memory. Using the same `keys_zone` name on two hosts **does not** replicate metadata or cached files over the network.

> Only cache appropriate content. Personalized responses, responses with cookies, authenticated data, or sensitive content require carefully vetted caching policies; shared memory does not automatically make cached data safe.

## 6. Shared Memory in Upstream Groups and Load Balancing

Nginx can define a backend group:

~~~nginx
upstream api_pool {
    zone api_pool_state 128k;

    server 127.0.0.1:3000 max_fails=3 fail_timeout=10s;
    server 127.0.0.1:3001 max_fails=3 fail_timeout=10s;
}
~~~

`zone api_pool_state 128k;` creates a shared memory zone for the upstream group's configuration and runtime state. With a zone, upstream state supported for sharing by the module can be observed and updated jointly by workers. This is especially relevant for server selection metadata, connection limits, or passive health tracking under existing policy.

With `max_fails=3 fail_timeout=10s`, Nginx tracks failed connection/exchange attempts per upstream module rules over a time window to consider temporarily avoiding a backend. **Read in context:** what counts as a failure depends on `proxy_next_upstream` or equivalent directives; `fail_timeout` also governs how long a backend is temporarily treated as unavailable. Do not assume any three HTTP responses always mark a server down.

Common pitfalls:

- **Without `zone`:** much of the upstream group's runtime state is tracked per worker. Worker A seeing a failing backend does not immediately make worker B share the exact same view.
- **With `zone`:** module-shared state lives in the common region of the **same Nginx instance**. However, Nginx is not obligated to share every kind of state, algorithm, or module feature.
- **`keepalive` in upstream:** caches idle upstream sockets per worker; even with a shared upstream zone, idle keepalive sockets do not become a cross-worker socket pool.
- **Multiple Nginx replicas:** a zone with the same name on two hosts or two containers represents two separate memory regions; backend failure state does not auto-sync across hosts.

The distinction between shared and private state explains why you must inspect **both upstream directives and deployment topology** when evaluating load-balancing behavior.

## 7. Shared Session Cache for TLS/HTTPS

When Nginx terminates TLS for many clients, TLS session resumption reduces repeated handshake overhead. Session information can be shared across workers using a **shared SSL session cache**:

~~~nginx
server {
    listen 443 ssl;
    server_name secure.example.test;

    ssl_certificate /etc/nginx/certs/secure.example.test.crt;
    ssl_certificate_key /etc/nginx/certs/secure.example.test.key;

    ssl_session_cache shared:TLS_SESSIONS:10m;
    ssl_session_timeout 10m;

    location / {
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

This example only shows directive placement; real certificates, key permissions, DNS, TLS policies, and security hardening are required before deployment.

`shared:TLS_SESSIONS:10m` is a named shared cache. When a client first connects to worker A and subsequently connects to worker B, sharing suitable session data enables session resumption across workers. Exact behavior depends on Nginx version, TLS library, TLS 1.2/TLS 1.3, and the resumption mechanism in use.

Do not conclude from this example that **all TLS state** is shared. Live state for an active TLS connection is still managed by the worker serving that connection. The shared session cache is not a store for HTTPS buffers, nor does it replace certificate, private key, or TLS policy management.

If Nginx runs on multiple machines, `shared:TLS_SESSIONS` on each host does not automatically create a cluster-wide TLS session cache.

## 8. Shared Memory Lifecycle: Startup, Reload, and Restart

Understanding zone lifecycles prevents misdiagnosis.

### Startup

At startup, Nginx reads configuration and sets up required zones. Spawned workers can access the initialized shared memory regions. Zone capacity is a finite resource independent of most worker private memory.

### Graceful Reload

When loading a valid configuration via `nginx -s reload` or equivalent signal, the master can spawn new workers while letting old workers finish in-flight connections. For compatible zones reused under the same master, certain shared state can persist across reloads.

However, **do not assume every piece of data in every zone always survives every reload**. Changing zone name, size, related module/config, or deployment behavior can reinitialize the resource or cause config errors. Check logs and module-specific behavior.

### Full Stop and Cold Restart

When old Nginx processes exit completely and a new instance starts, the previous instance's shared memory **is not persistent storage**. In-RAM rate-limit counters, upstream state, and metadata start fresh. For disk proxy cache, cached files can survive and have their index reloaded.

### Scaling Across Multiple Instances/Containers

~~~mermaid
flowchart TB
    LB["Load balancer / CDN"]
    LB --> N1["Nginx instance A"]
    LB --> N2["Nginx instance B"]
    N1 --> ZA[("Shared zone A\nShared by Workers A1, A2")]
    N2 --> ZB[("Shared zone B\nShared by Workers B1, B2")]
~~~

Workers of instance A share zone A; workers of instance B use zone B. **There is no default sync edge between zones A and B.** If system-wide limits are required, design a shared coordination layer such as a centralized API gateway, distributed rate-limiting solution, or external state store outside Nginx. Shared memory zones only solve sharing **within a single configured Nginx instance**, not cluster-wide consistency.

## 9. Lab Exercise: Observing Zones in a Reverse Proxy

The integrated configuration below combines three needs: per-IP rate limiting, cache metadata storage, and shared backend group state. It can serve as a **learning template** after adjusting paths and preparing backend apps.

~~~nginx
worker_processes 2;

events {
    worker_connections 1024;
}

http {
    # Rate-limit and concurrent-request state.
    limit_req_zone $binary_remote_addr zone=per_ip_rate:10m rate=5r/s;
    limit_conn_zone $binary_remote_addr zone=per_ip_active:10m;

    # Backend group state shared across workers.
    upstream app_pool {
        zone app_pool_state 128k;
        server 127.0.0.1:3000 max_fails=2 fail_timeout=10s;
        server 127.0.0.1:3001 max_fails=2 fail_timeout=10s;
    }

    # Cache body on disk; metadata in shared zone.
    proxy_cache_path /var/cache/nginx/lesson
        levels=1:2
        keys_zone=lesson_cache:20m
        max_size=512m
        inactive=10m
        use_temp_path=off;

    log_format shared_state
        'pid=$pid client=$remote_addr host=$host '
        'status=$status upstream=$upstream_addr '
        'limit=$limit_req_status cache=$upstream_cache_status '
        'request_time=$request_time upstream_time=$upstream_response_time';

    server {
        listen 8080;
        server_name lab.example.test;

        access_log /var/log/nginx/shared_state.log shared_state;

        location /api/ {
            limit_req zone=per_ip_rate burst=5 nodelay;
            limit_req_status 429;
            limit_conn per_ip_active 20;

            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_pass http://app_pool;
        }

        location /assets/ {
            proxy_cache lesson_cache;
            proxy_cache_valid 200 10m;
            proxy_cache_lock on;
            add_header X-Cache-Status $upstream_cache_status always;

            proxy_pass http://app_pool;
        }
    }
}
~~~

**Prerequisites for testing:** Nginx built with the corresponding HTTP modules; two backend apps listening on ports 3000 and 3001; cache/log directories existing with write permissions for the Nginx process; and the test config placed in the proper context without conflicting with existing config. Backend addresses `127.0.0.1` are local to **Nginx's runtime environment**; if Nginx runs in its own container, they generally do not point to a separate backend container. The example omits HTTPS and per-user cache rules, so it is suitable only for a lab environment where `/assets/` is safe for public caching.

### Step 1: Validate Configuration

~~~bash
nginx -t
~~~

If valid and you manage that instance, reload it:

~~~bash
nginx -s reload
~~~

Do not overwrite a production config wholesale with this example; integrate only appropriate snippets into existing systems.

### Step 2: Send Requests with Explicit Hostname

From a host able to reach Nginx at `127.0.0.1:8080`:

~~~bash
curl -i --resolve lab.example.test:8080:127.0.0.1 \
  http://lab.example.test:8080/api/health

curl -i --resolve lab.example.test:8080:127.0.0.1 \
  http://lab.example.test:8080/assets/logo.png
~~~

`--resolve` specifies the target IP while preserving the HTTP request hostname. `/api/health` and `/assets/logo.png` only succeed if the backend provides them.

### Step 3: Observe Differences in the Log

Open the configured access log and inspect the fields:

| Log Field | Question It Helps Answer |
| --- | --- |
| `pid` | Which worker processed the request? |
| `client` | Which IP was recorded for the `$binary_remote_addr` key? |
| `limit` | Did rate limiting allow, delay, or reject the request? |
| `cache` | Was the cache outcome `MISS`, `HIT`, or another state? |
| `upstream` | Which backend was contacted? |
| `request_time` / `upstream_time` | How do total request time and backend exchange time compare? |

Send a rapid burst of requests and observe requests handled by different PIDs. If the rate exceeds the policy, limit state is enforced on the **same client key in the shared zone** rather than resetting per PID. Exact outcomes depend on connection distribution, send rate, burst, and backend behavior; not every trial hits multiple PIDs or immediately triggers `429`.

For caching, the first request for an eligible resource may be `MISS`, and subsequent requests can be `HIT` even when handled by a different worker. If the backend sends cache-prohibiting headers or ineligible responses, do not expect `HIT`.

### Step 4: Compare Reload vs. Restart

In the lab, after generating requests to populate state, run a valid reload and re-check the logs. Compatible zones can be reused. After a full stop and cold start, in-RAM counters can reset, while cache metadata may need to be reloaded from surviving disk files.

Do not rely on a single request to claim all shared memory survived or was lost. Observe behavior over an interval and separate **in-RAM counters**, **cache index**, and **disk cache files**.

## 10. Monitoring Capacity and Troubleshooting

Shared memory zones have finite sizes. If too many keys are tracked or a module needs more metadata than allocated, Nginx may fail to insert new entries, reject requests, or log errors/warnings depending on module and scenario.

| Symptom | Likely Cause | Investigation Steps |
| --- | --- | --- |
| Startup/reload error related to zone | Zone too small for config, mismatched name/definition, or allocation failed | Check `nginx -t` output and error log, zone name, size, and matching directive. |
| Rate limit returns `429` more than expected | Wrong IP key due to seeing CDN/proxy IP; threshold or burst too low | Check `$remote_addr`, trusted proxy chain, `limit_req_zone`, and `limit_req`. |
| Effective rate limit grows after adding replicas | Each Nginx instance has its own zone | Verify instance count and enforcement layer; consider centralized coordination for cluster-wide limits. |
| Continuous cache `MISS` | Uncacheable response; changing key; zone or disk content missing | Check cache headers, `proxy_cache_key`, disk permissions, expiration, and error log. |
| Appears all cache lost after restart | Shared RAM metadata reinitialized, loader needs time; or cache path gone | Inspect disk files, cache path, and index loading progress. |
| Workers still keep private upstream sockets | Keepalive connections are local to each worker | Check keepalive config, connection logs, and request distribution; do not treat shared zones as shared socket pools. |
| Backend status differs across instances | `upstream zone` shares only within one instance | Identify process, container, VM boundaries, and external load-balancing topology. |

### Sizing Principles

There is no rule saying "for N workers, multiply zone size by N." A shared zone is sized by the module's **data storage requirements** and number of keys/objects, not worker count × size. You should:

1. Estimate the number of IPs, tokens, cache keys, or backends tracked, plus key growth rate.
2. Consult documentation for your module and Nginx version to choose an initial size; per-entry memory footprints vary by module.
3. Monitor error logs, cache hit/miss ratios, rate-limited responses, disk usage, and performance as traffic evolves.
4. Adjust sizes in a test environment and verify reload behavior and state continuity before rolling out to live traffic.

Enlarging shared memory **does not replace** proper cache key design, targeting limits to the right identity, or a suitable distributed architecture.

## 11. Check Questions

**Question 1.** With four workers and `limit_req_zone` using the same zone name per IP, does each worker treat that IP as a brand-new client with its own quota?

**Question 2.** Nginx declares `keys_zone=product_meta:20m`. Can we conclude all product response bodies fit inside 20 MB of shared memory?

**Question 3.** When enabling `zone` inside an upstream block, do idle backend keepalive connections become shared across all workers?

**Question 4.** A system runs three Nginx containers, each with `limit_req_zone ... zone=api:10m`. Why can a single IP send more total requests than one container's limit?

**Question 5.** After a full Nginx restart, disk cache files remain yet the `MISS` ratio increases temporarily. Does this contradict the role of shared memory?

**Suggested Answers:**

1. **No.** Sharing the same zone and key means workers share rate-limit state within that Nginx instance.
2. **No.** `keys_zone` stores keys and metadata; proxy cache bodies are typically stored on the filesystem under `proxy_cache_path`.
3. **No.** Idle upstream keepalive connection pools remain private to each worker.
4. Because each container is a separate Nginx instance with isolated memory; identical zone names do not synchronize across containers.
5. **No.** In-RAM metadata must be reinitialized/reloaded, while cached data files can persist on disk.

Shared memory is a **deliberate coordination mechanism** for specific shared state across Nginx workers. When reading a configuration, ask three questions: **what data is the module sharing, within which process/instance boundary does the zone exist, and should that data live ephemerally in RAM or persistently on disk?** Answering these three questions leads to consistent reverse proxy designs and sharper troubleshooting across rate limiting, load balancing, caching, and TLS.
