# Key-Based Hashing and Consistent Hashing in Nginx Load Balancing

In the **Load Balancing** chapter of the **NETWORK_PROXY_NGINX** module, a practical question when placing Nginx in front of multiple backends is: **which request should be sent to which backend?** With Round Robin, Nginx cycles through requests. With Least Connections, Nginx prefers the backend with fewer active connections. However, some systems need requests sharing a specific attribute to reach **the same backend** to improve cache locality or maintain relative routing stability.

The `hash` directive inside an `upstream` block lets Nginx choose a backend based on **a key** (hash key). Adding the `consistent` parameter enables **Ketama-style consistent hashing**, which reduces the number of keys moved to different backends when the server list changes.

This lesson explains everything from key selection to production operations: virtual hosts, `location`, `upstream`, load balancing by session/tenant/URI, TLS/HTTPS, access control, logging, health/failover, and HTTP services behind Nginx. These techniques also support performance analysis for caching, WebSockets, gRPC, and distributed backends, though each protocol has its own directives and requirements.

After this lesson, you will be able to:

- Write valid `hash key;` and `hash key consistent;` configurations in HTTP `upstream` blocks.
- Distinguish key-based hashing from Round Robin, `least_conn`, `ip_hash`, and cookie-based sticky sessions.
- Explain the hash ring and why consistent hashing reduces churn when adding or removing backends.
- Choose keys with appropriate **stability, dispersion, and trustworthiness** for your needs.
- Evaluate the impact of missing cookies, NAT IPs, varying query parameters, weighted backends, and upstream membership changes.
- Distinguish **relatively stable routing** from guarantees of session persistence, replication, high availability, or security.
- Build a lab with an Nginx front proxy and three simulated backends, verify routing stability, and inspect operational logs.

## 1. Problem: why is Round Robin sometimes not enough?

Suppose Nginx routes requests to three backends:

```mermaid
flowchart LR
    C["Clients"] --> N["Nginx reverse proxy"]
    N --> A["Backend A<br/>127.0.0.1:9001"]
    N --> B["Backend B<br/>127.0.0.1:9002"]
    N --> D["Backend C<br/>127.0.0.1:9003"]
```

With Round Robin, consecutive requests can be spread across A, B, and C according to the algorithm and backend state. That works well for **stateless** backends of similar capacity.

Yet certain systems have different requirements:

- Backends maintain **local caches**: requests for the same object should prefer the same node to raise cache hit rates.
- Data is partitioned by **tenant**: requests for the same tenant often benefit from hitting the same processing cluster or shard.
- A backend holds **local session state**: requests in the same session need continuity, though this still carries risks if a node fails.
- A media-processing service keeps assets loaded into RAM by key: requests for the same media ID benefit from returning to the same host.
- A group of caching servers wants to minimize cache keys moving between nodes during scaling.

For example, if `/images/123` hits A first and B next, both nodes may have to load that asset into their separate caches. If the same key keeps reaching A while the backend set is stable, cached data can be reused.

**The goal of hash routing is not strictly even request distribution.** It prioritizes **consistency of backend selection per key**. Actual load balance depends on key count, per-key request frequency, backend weights, node health, and request types.

## 2. The `hash` directive in HTTP `upstream`

Basic syntax in the HTTP upstream hash module:

```nginx
hash key [consistent];
```

Where:

- `key` is a string/expression built from Nginx variables and static text.
- Without `consistent`: Nginx uses the module's default key-hashing method.
- With `consistent`: Nginx uses Ketama-style consistent hashing.

Example:

```nginx
http {
    upstream api_pool {
        hash $request_uri consistent;

        server 127.0.0.1:9001;
        server 127.0.0.1:9002;
        server 127.0.0.1:9003;
    }

    server {
        listen 8080;
        server_name app.example.test;

        location /api/ {
            proxy_set_header Host $host;
            proxy_pass http://api_pool;
        }
    }
}
```

**Placement:** `hash` is declared **inside HTTP `upstream { ... }`**, not inside `location`, HTTP `server`, or `events`. HTTP `upstream` blocks sit in `http`. `proxy_pass` inside `location` references the `api_pool` group name.

Each upstream should use **one primary load-balancing method**. Do not stack `least_conn;`, `ip_hash;`, or a second `hash` inside the same group expecting them to combine sequentially.

### 2.1. Module and support check

`hash` belongs to `ngx_http_upstream_hash_module`. It is included in many common Nginx builds, though availability depends on build/packaging; verify with:

```bash
nginx -v 2>&1
nginx -V 2>&1
nginx -t
```

If `nginx -t` reports `unknown directive "hash"`, inspect your build, modules, directive spelling, and context. Do not assume a module must appear as `--with-...` in `nginx -V`: many default modules are compiled in without a dedicated `--with` flag.

### 2.2. Evaluating the key per request

Example:

```nginx
hash $request_uri consistent;
```

Nginx evaluates `$request_uri` on each request to compute the key. Given the same request URI and a stable backend list, routing tends to return to the same backend **as long as that backend remains available**.

Be careful to distinguish:

- `$request_uri`: original URI, normally including path and query string.
- `$uri`: current normalized URI path, which can change via rewrites/internal redirects and excludes query parameters.
- `$arg_user`: value of query parameter `user`.
- `$cookie_session`: value of cookie named `session`.
- `$remote_addr`: current client IP seen by Nginx, possibly updated by HTTP realip.

Choosing the wrong variable can cause **many requests to share one key** or unexpectedly bounce the same user across backends.

## 3. How do standard hashing and consistent hashing differ?

### 3.1. Basic key hashing idea

A hash function maps a key to a numeric value. A common conceptual model used to explain this is:

```text
node_index = H(key) mod N
```

For instance, `H("user-alice")` yields a number, takes modulo `N=3`, and picks one of three nodes. This is purely an **intuitive model**, **not an exact description of Nginx's `hash` implementation source code**.

When scaling from three nodes to four nodes, modulo changes from `mod 3` to `mod 4`. Many keys that previously landed on A, B, or C shift to other backends even though the old backends are still running.

For systems using local caches, this causes a massive wave of cache misses on new nodes requiring repopulation.

### 3.2. Consistent hashing builds a hash ring

Consistent hashing places both backends and keys onto a **hash value ring**. From a key's position, the algorithm selects a backend point according to a deterministic rule on the ring. Ketama uses multiple **virtual points** per backend to spread keys more smoothly.

```mermaid
flowchart LR
    K["Key user-alice"] --> H["Hash key"]
    H --> R["Locate on Ketama ring"]
    R --> S["Pick corresponding backend point"]
    S --> A["Selected backend"]
```

Visualizing a simplified ring:

```text
                 [A]
           .-------------.
       [C]                 [B]
           '-------------'
                 [A]
```

This ASCII diagram only illustrates the logical ring; Nginx Ketama places many virtual points per backend, not literally one or two points as drawn.

When a node D is added, only key ranges near D's points need to move to D. Keys in unaffected regions continue mapping to their previous backends.

### 3.3. What improves when adding/removing servers?

| Scenario | Non-consistent hash | Consistent hashing |
|---|---|---|
| Backend list unchanged and healthy | Same key usually selects same node | Same key usually selects same node |
| Adding a backend | Can move a large fraction of keys | Primarily remaps key ranges assigned to the new node |
| Removing a backend | Can move many keys across nodes | Primarily reassigns keys previously owned by the removed node |
| Changing weights | Distribution/mapping can change significantly | Ring changes; some remapping still happens |
| One backend fails | Failover handling required | Failover still required; same node not guaranteed |
| Backends store sessions only in RAM | Risk of losing state on remap | **Still** risks losing state on remap or failure |

On an ideally balanced ring, adding one equal-capacity node to `N` nodes moves roughly `1/(N+1)` of keys to the new node in expectation. This is a **probabilistic intuition**, not a fixed-ratio promise for a live cluster: key counts, weights, and virtual point layouts alter exact outcomes.

**Consistent hashing reduces churn; it does not eliminate churn.**

### 3.4. A conceptual comparison

Suppose 100,000 keys are distributed across A, B, and C, and you need to add D for capacity.

- Under simple modulo hashing, a huge portion of keys can switch hosts.
- Under consistent hashing, most keys remain pinned to their existing nodes while a fraction shifts to D.
- Keys moved to D can experience **temporary cache misses** or need to fetch data from shared storage.

The benefit is cutting down **cache warm-up** work or shard reshuffling. However, if a backend is the sole copy of data, consistent hashing **does not copy data** onto D; the application must manage persistence or replication independently.

## 4. Choosing the hash key: the most critical step

Enabling `consistent` accomplishes nothing if the chosen key does not match your application's needs. Evaluate a candidate key along three criteria:

1. **Stability:** do requests that belong together produce the same key?
2. **Dispersion:** are there enough distinct key values without too much traffic concentrated on one key?
3. **Trustworthiness:** can clients arbitrarily manipulate the key to skew load, access another tenant's data, or bypass policy?

### 4.1. Hashing by URI

```nginx
upstream cache_pool {
    hash $request_uri consistent;

    server 127.0.0.1:9001;
    server 127.0.0.1:9002;
    server 127.0.0.1:9003;
}
```

Useful when you want requests with the **same request URI** to hit the same node, such as backends holding per-resource caches.

Pros:

- Requires no cookies or login state.
- Requests for the same URL stay fairly stable while backend membership is unchanged.
- Works well if backend cache keys are primarily URL-based.

Risks:

- `$request_uri` **includes the query string**; `/product/1?sort=asc` and `/product/1?sort=desc` yield different keys.
- Tracking query parameters like `utm_source` or timestamps fragment caches and destroy locality.
- One ultra-popular URL can still overload a single node.
- The same URL may serve different permissions or content per user; URL hashing **does not** replace cache keys accounting for auth or HTTP headers.

If grouping by normalized path is desired, consider `$uri`, while accounting for rewrites and internal redirects.

### 4.2. Hashing by IP address

```nginx
upstream api_pool {
    hash $remote_addr consistent;

    server 127.0.0.1:9001;
    server 127.0.0.1:9002;
}
```

A client generally uses the same IP over a period and therefore tends to reach the same backend.

Limitations:

- Many users behind a NAT or corporate proxy share one IP and pile onto one node.
- IPs change as users move between Wi-Fi/mobile, VPNs, or proxies.
- If Nginx sits behind a load balancer **without restoring real client IP**, all requests carry the load balancer's `$remote_addr`.
- A user's IPv4 and IPv6 addresses produce different keys.
- IP is not user identity and is unfit for authorization.

If using `$remote_addr` behind a CDN/ingress, configure and test `set_real_ip_from`, `real_ip_header`, and `real_ip_recursive` along your **trusted proxy chain**. Never substitute raw `$http_x_forwarded_for` if clients can spoof that header.

### 4.3. Hashing by session cookie

```nginx
upstream session_pool {
    hash $cookie_session_id consistent;

    server 127.0.0.1:9001;
    server 127.0.0.1:9002;
    server 127.0.0.1:9003;
}
```

Here `$cookie_session_id` reads the `session_id` cookie sent on the request.

Characteristics:

- Requests carrying the same cookie value tend to select the same node.
- Avoids relying on IP, reducing impact from NAT and IP changes.
- Before login or session creation, the key value can be **empty**.
- Session IDs may change on re-login, refresh, or security rotation, altering the mapping.
- Clients can craft arbitrary cookies; Nginx `hash` does not validate cookie authenticity.

Watch out: **all requests missing the cookie produce the same empty key**, funneling them onto one backend. This is an often-overlooked hotspot on login pages and unauthenticated traffic.

### 4.4. Hashing by tenant or business entity

```nginx
upstream tenants_pool {
    hash $arg_tenant consistent;

    server 127.0.0.1:9001;
    server 127.0.0.1:9002;
    server 127.0.0.1:9003;
}
```

This example is great **for understanding the mechanism**, yet `$arg_tenant` is a client-supplied URL value. In production:

- Backends must still authorize the user against the requested tenant.
- If tenant IDs are sensitive, do not log them verbatim in public logs.
- One huge tenant can create a hotspot because all its traffic maps to one node.
- If tenant ID is omitted, requests fall back to an empty key.

A stronger design derives the tenant ID **validated by a trusted layer** and passed to Nginx via a header controlled by an ingress/application gateway. Never treat an arbitrary client header as verified.

### 4.5. Key selection table

| Key | Advantages | Limitations to evaluate | Best suited for |
|---|---|---|---|
| `$request_uri` | Groups by full URL | Query churn, hot URLs, per-user data | URL-based caching |
| `$uri` | Groups by current path | Few paths can concentrate load; rewrites change key | Path-based objects |
| `$remote_addr` | No cookies needed | NAT, LB, IPv6, IP changes | IP locality when topology is clear |
| `$cookie_session_id` | Pins by session once cookie exists | Missing cookies, rotation, client spoofing | Per-user sessions/cache with safe backends |
| `$arg_tenant` | Transparent for labs/testing | Untrusted query, large tenants skew load | Demos or routing with separate validation |
| `$http_x_tenant_id` | Usable behind trusted ingress | Header spoofable if edge isn't locked down | Multi-tenant when trust boundary is enforced |
| `$arg_object_id` | Pins by entity | Missing ID, hot objects, data permissions | Object-level cache/compute |

No single key is “best” for every system. What matters is matching the unit requiring stability: **request URI, user, session, tenant, or object**.

## 5. Empty keys and `map`: designing an intentional fallback

Suppose you want to hash by session cookie, yet many initial requests lack the cookie:

```nginx
hash $cookie_session_id consistent;
```

When the cookie is missing, the empty key sends unauthenticated requests to the same backend.

You can use `map` to provide a fallback:

```nginx
http {
    map $cookie_session_id $affinity_key {
        default $cookie_session_id;
        ""      $remote_addr;
    }

    upstream app_pool {
        hash $affinity_key consistent;

        server 127.0.0.1:9001;
        server 127.0.0.1:9002;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_pass http://app_pool;
        }
    }
}
```

Explanation:

1. If `session_id` is non-empty, use the cookie as the key.
2. If the cookie is empty/missing, fall back to `$remote_addr`.
3. `hash` simply evaluates `$affinity_key`, avoiding an `if` block around `proxy_pass`.

**Trade-off to understand:** the IP fallback can still group NAT users onto one node. Moreover, a request before receiving the cookie and the request after receiving the cookie **can hit two different backends**. The application must still behave correctly across node switches.

In critical systems, consider keys issued by an authentication layer or a shared session store rather than a static IP fallback.

### 5.1. Do not put session secrets into URLs or logs just to inspect hash keys

Session IDs or access tokens are sensitive credentials. Using `$cookie_session_id` as a hash key does not require logging its raw value. In logs, prefer `$upstream_addr`, status, and timings; if key correlation is needed, anonymize values and manage logs per your organization's data policy.

## 6. Weighted consistent hashing

Not all backends have equal capacity. Example:

```nginx
upstream weighted_pool {
    hash $request_uri consistent;

    server 127.0.0.1:9001 weight=3;
    server 127.0.0.1:9002 weight=1;
    server 127.0.0.1:9003 weight=2;
}
```

Weights tell Nginx to assign more keys/traffic to higher-weight nodes. In an ideal model with many keys and roughly uniform traffic, key shares approximate:

```text
A : B : C = 3 : 1 : 2
              total = 6
A ~ 3/6, B ~ 1/6, C ~ 2/6
```

Yet **request ratios and CPU do not necessarily match key ratios**. A single hot key can generate thousands of requests while many other keys are rarely called. Consistent hashing has no knowledge of per-key processing cost when making selections.

When changing `weight`:

- The hash ring and assigned ranges can shift.
- A subset of keys can move between nodes.
- Cache locality or sharded data may require warm-up or migration.
- Watch for overloaded nodes and error rates after any change.

Do not treat `weight` as a CPU cap, absolute connection limit, or tenant quota; it is purely a parameter of the distribution algorithm.

## 7. Backend failures, failover, and health checks

### 7.1. Affinity is not a guarantee of “always the same server”

An upstream group might look like:

```nginx
upstream app_pool {
    hash $cookie_session_id consistent;

    server 127.0.0.1:9001 max_fails=2 fail_timeout=10s;
    server 127.0.0.1:9002 max_fails=2 fail_timeout=10s;
    server 127.0.0.1:9003 max_fails=2 fail_timeout=10s;
}
```

`max_fails` and `fail_timeout` influence how Nginx marks a peer unavailable after failed communication attempts under upstream rules; exactly what counts as an unsuccessful attempt also depends on `proxy_next_upstream` and retry semantics.

If the node a key normally maps to becomes unavailable, Nginx can choose another peer via the algorithm/failover. Once the node recovers, requests can return to it.

Consequences:

- The fallback node's local cache may be cold.
- Sessions stored solely in the original node's RAM will be missing on the fallback node.
- A request partially processed on node A cannot always be safely replayed on node B.
- Health recovery does not guarantee everything snaps back seamlessly, because application state and system conditions evolve.

### 7.2. Passive checks vs. active health checks

In a standard Nginx setup, `max_fails`/`fail_timeout` rely on **passive failure detection**: real request attempts provide the failure signal.

Active health checks or dynamic upstream updates depend on the version, product, module, and deployment architecture. Never assume every Nginx build actively polls `/health` on backends by default.

### 7.3. `proxy_next_upstream` and retries

`proxy_next_upstream` lets Nginx try another peer on qualifying failures within configured limits:

```nginx
location /api/ {
    proxy_pass http://app_pool;

    proxy_next_upstream error timeout;
    proxy_next_upstream_tries 2;
}
```

Illustratively, this allows trying another peer on connection errors/timeouts up to the attempt cap. Retries remain constrained by whether response headers/bytes have already been sent to the client, request body buffering, and HTTP method idempotency.

**Do not broadly enable retries for payment POSTs or side-effecting operations without an idempotency key and clear application contract.** Hash load balancing does not make a non-idempotent request safe to replay.

### 7.4. Do not use hash routing as a substitute for replication

If node A is the sole location holding data for key X and A goes down, consistent hashing does not magically give node B a copy of X. You need one of the following:

- Centralized or distributed durable storage.
- Data replication across nodes.
- A shared session store such as Redis/DB where appropriate.
- Data-tier migration/rebalance mechanisms on shard membership changes.
- Controlled recovery and cache warm-up.

**Consistent hashing decides where to send requests, not where data already lives.**

## 8. Comparison with `ip_hash`, Round Robin, and Least Connections

| Method | Sample config | Key / criterion | Strengths | Limitations |
|---|---|---|---|---|
| Round Robin | No explicit method directive | Cycles through peers/weights | Easy for stateless backends | No key-based locality |
| Least Connections | `least_conn;` | Active connections, weighted | Fits varying connection/hold durations | Does not pin one user to one peer |
| IP Hash | `ip_hash;` | Client IP per algorithm rules | IP affinity, concise syntax | NAT/proxy/IP changes, fixed key |
| Key Hash | `hash $request_uri;` | Custom variable key | Flexible URI/cookie/tenant selection | Large remapping on group changes |
| Consistent Hash | `hash $request_uri consistent;` | Custom variable + Ketama ring | Reduces remapping when adding/removing peers | Skew/hotspots possible; external state needed |

`ip_hash` is not identical to `hash $remote_addr;`. HTTP upstream `ip_hash` extracts keys specifically: Nginx docs note it uses the **first three octets** for IPv4 and the full address for IPv6. `hash $remote_addr consistent;` hashes the variable string using a different method.

### 8.1. When is Round Robin better than hash?

If backends are completely stateless and all nodes access the same data, Round Robin or Least Connections is usually simpler. Hashing can overload one node when a few keys are extremely hot while other nodes sit idle.

If your goal is **maximum CPU load balancing**, do not adopt consistent hashing just because it sounds “modern.” Pick algorithms from system requirements and measured data.

### 8.2. Consistent hashing is not an Nginx-issued sticky cookie

`hash $cookie_session_id consistent;` only **reads an existing cookie** to compute a key. It does not:

- Generate session cookies.
- Sign or verify cookies.
- Inject `Set-Cookie` headers into responses.
- Guarantee the next backend possesses session state.
- Perform authentication or authorization.

Load-balancer-issued sticky cookies are a separate feature set that varies by Nginx product/module. Do not say “sticky cookie” as if it were the automatic behavior of `hash`.

## 9. Practical layout: tenant, URI, and cache

Suppose a multi-tenant API handles three request patterns:

```text
GET /api/products/123?lang=vi
GET /api/products/123?lang=en
GET /api/orders/9001
```

You might want:

- **Product cache** locality by product ID.
- **Tenant** affinity by verified tenant ID.
- No affinity needed for **health checks**.

A clean, controllable layout separates routes or uses dedicated upstreams:

```nginx
http {
    upstream product_pool {
        hash $uri consistent;
        server 127.0.0.1:9001;
        server 127.0.0.1:9002;
    }

    upstream general_pool {
        server 127.0.0.1:9011;
        server 127.0.0.1:9012;
    }

    server {
        listen 8080;
        server_name api.example.test;

        location = /health {
            return 200 "ok\n";
        }

        location /api/products/ {
            proxy_pass http://product_pool;
        }

        location /api/ {
            proxy_pass http://general_pool;
        }
    }
}
```

Here `$uri` helps requests for the same product path land on the same node even with different query strings. However, if languages render different cached content, the application must include `lang` in its cache key. **The hash routing key and the backend cache key do not have to be identical.**

When URL rewrites exist, verify what `$uri` holds at the moment proxy upstream selection runs. With `$request_uri`, adding query parameters changes the key; with `$uri`, rewritten requests may group differently.

## 10. Self-contained lab: three backends and one front proxy

This lab lets you observe: **the same key is routed to the same backend within a stable upstream group**. We run four HTTP `server` blocks inside one test Nginx instance so no external app is needed.

Simulated backends listen on three loopback ports: `19081`, `19082`, and `19083`. The front proxy listens on `127.0.0.1:18080`. The key is the `user` query parameter.

**Lab limitation:** all three “backends” live inside the same Nginx instance, so this tests routing only—it **does not** simulate independent failure domains, RAM, CPU, or health checks of three separate application servers.

### 10.1. Preparing an isolated directory

On a test Linux host:

```bash
mkdir -p /tmp/nginx-hash-lab/logs
```

Use only lab directories you control. If production Nginx is running on the host, do not reuse its ports, PID file, or logs. Ensure the Nginx worker user has write permissions to the logs directory; actual permissions depend on the configured user.

### 10.2. Complete `nginx-hash.conf` configuration

Save the configuration to `/tmp/nginx-hash-lab/nginx-hash.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-hash-lab/nginx.pid;
error_log /tmp/nginx-hash-lab/logs/error.log warn;

events {
    worker_connections 1024;
}

http {
    log_format hash_trace
        '"$request" key="$arg_user" '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'status=$status request_time=$request_time';

    access_log /tmp/nginx-hash-lab/logs/access.log hash_trace;

    upstream demo_pool {
        hash $arg_user consistent;

        server 127.0.0.1:19081;
        server 127.0.0.1:19082;
        server 127.0.0.1:19083;
    }

    # Simulated Backend A.
    server {
        listen 127.0.0.1:19081;
        server_name backend-a.test;

        location / {
            default_type text/plain;
            return 200 "backend=A request=$request_uri\n";
        }
    }

    # Simulated Backend B.
    server {
        listen 127.0.0.1:19082;
        server_name backend-b.test;

        location / {
            default_type text/plain;
            return 200 "backend=B request=$request_uri\n";
        }
    }

    # Simulated Backend C.
    server {
        listen 127.0.0.1:19083;
        server_name backend-c.test;

        location / {
            default_type text/plain;
            return 200 "backend=C request=$request_uri\n";
        }
    }

    # Front reverse proxy.
    server {
        listen 127.0.0.1:18080;
        server_name localhost;

        location / {
            proxy_set_header Host $host;
            proxy_pass http://demo_pool;
        }
    }
}
```

Key things to note in the config:

- `hash $arg_user consistent;` sits **inside upstream**, not in the front `location`.
- Three servers on ports 19081–19083 return distinct text sufficient to identify the target backend.
- The front server calls `proxy_pass http://demo_pool;` and preserves the original request URI without rewrites.
- The access log records `$upstream_addr` so you can see which port was chosen.

### 10.3. Validating and starting the isolated instance

First test syntax:

```bash
nginx -t \
  -c /tmp/nginx-hash-lab/nginx-hash.conf \
  -p /tmp/nginx-hash-lab/
```

`nginx -t` **does not start Nginx**. Provided the ports are free and your environment is ready, start the isolated lab instance:

```bash
nginx \
  -c /tmp/nginx-hash-lab/nginx-hash.conf \
  -p /tmp/nginx-hash-lab/
```

Do not run the startup command again once the lab instance is already running; if you edit the config, use reload with the exact same `-c` and `-p` flags.

### 10.4. Testing consistency for the same key

```bash
curl -sS 'http://127.0.0.1:18080/api/items?user=alice'
curl -sS 'http://127.0.0.1:18080/api/profile?user=alice'
curl -sS 'http://127.0.0.1:18080/api/orders?user=alice'
```

The requests have **different URIs** yet the same `$arg_user` value `alice`, so they normally route to **the same backend** while the upstream list stays unchanged and peers are healthy.

Sample output might look like:

```text
backend=B request=/api/items?user=alice
backend=B request=/api/profile?user=alice
backend=B request=/api/orders?user=alice
```

**B is only an illustrative output**, not a guaranteed target across all Nginx builds or server layouts. The takeaway to verify is **same key → same node**, not “Alice always goes to B.”

Try other keys:

```bash
curl -sS 'http://127.0.0.1:18080/api/items?user=bob'
curl -sS 'http://127.0.0.1:18080/api/items?user=charlie'
curl -sS 'http://127.0.0.1:18080/api/items?user=dora'
```

Different keys **may** hit the same or different backends. Hashing does not guarantee that these users split evenly across all three nodes.

### 10.5. Testing an empty key

```bash
curl -sS 'http://127.0.0.1:18080/api/items'
curl -sS 'http://127.0.0.1:18080/api/profile'
curl -sS 'http://127.0.0.1:18080/api/orders'
```

Without a `user` query parameter, `$arg_user` is empty for all three requests. They tend to hit the exact same backend despite differing paths. This directly reproduces the hotspot risk when applications hash on an optional key.

### 10.6. Checking logs per request

```bash
tail -n 20 /tmp/nginx-hash-lab/logs/access.log
```

Log lines look like:

```text
"GET /api/items?user=alice HTTP/1.1" key="alice" upstream="127.0.0.1:19082" upstream_status="200" status=200 request_time=0.002
```

Timings, chosen port, and request order are illustrative. `$upstream_addr` is a useful signal for verifying the final backend or retry chain; when multiple upstream attempts happen, the variable can contain multiple addresses.

**Do not log real session/token values** merely to debug hash keys. This lab uses dummy usernames; production must follow data-protection rules and redact identifiers.

### 10.7. Comparing standard `hash` vs. `consistent`

In the lab config, change:

```nginx
hash $arg_user consistent;
```

to:

```nginx
hash $arg_user;
```

Run `nginx -t` and reload **the lab instance**:

```bash
nginx -s reload \
  -c /tmp/nginx-hash-lab/nginx-hash.conf \
  -p /tmp/nginx-hash-lab/
```

In an unchanged backend group, the same key still maps to the same backend. The major difference appears when **adding/removing peers or changing weights**: consistent hashing is designed to minimize remapping.

For a quantitative comparison, record `user → upstream` mappings across **many keys** before and after modifying the list. Never use just three sample keys to claim a specific remapping percentage.

If you want to add backend D on port 19084 in the lab, declare **both the mock server block on 19084 and the upstream entry** before measuring; do not add an address with no listener and mistake connection errors for hashing effects.

### 10.8. Stopping the lab

```bash
nginx -s quit \
  -c /tmp/nginx-hash-lab/nginx-hash.conf \
  -p /tmp/nginx-hash-lab/
```

Confirm the lab instance has stopped before cleaning up test files. Never run this against production prefixes, PIDs, or configs.

## 11. Evaluating load: key skew and hot keys

Consistent hashing solves **mapping stability**, not **balanced load**.

Suppose there are three tenants:

| Tenant | Requests per minute | Backend chosen by hash |
|---|---:|---|
| `tenant-small-a` | 100 | A |
| `tenant-small-b` | 120 | B |
| `tenant-large` | 20,000 | C |

Even though all three tenants spread across three distinct nodes, backend C handles nearly all traffic. Adding more backends **will not automatically** split the huge tenant's load: one key normally maps to a single healthy backend at a time.

### 11.1. Handling hot keys

Depending on the application, you can:

- Choose a finer-grained key, such as object ID instead of tenant ID, if semantics permit.
- Isolate large tenants onto dedicated upstreams/worker pools with sufficient capacity.
- Use caching or replication so multiple nodes can serve popular resources.
- Apply request rate limits so a single user/tenant cannot overwhelm a node.
- Scale up resources on the backend owning the hot key.
- Re-examine whether affinity is truly needed for correctness or merely a performance optimization.

Do not inject randomness into a key if the app strictly requires identical objects to return to the same backend. A random suffix destroys locality benefits.

### 11.2. Key cardinality and entropy

- **Low cardinality:** only a few key values (e.g., `free`/`premium`), easily producing hotspots.
- **High, stable cardinality:** thousands of user/session/object IDs distribute much better if traffic is reasonably diverse.
- **High cardinality with useless churn:** timestamps, random query strings, or unique request IDs give every request a fresh key, eliminating key locality.
- **Hot keys:** a single high-frequency key can dominate load despite many other keys.

Measure **requests per key**, not just distinct key count.

### 11.3. Weights cannot fix every skew

Increasing backend C's weight assigns even more keys to C, which makes things worse if C already owns a massive hot tenant. Weights are only one part of capacity planning and do not replace traffic profiling.

## 12. Real IP, trusted headers, and security

A common topology:

```text
Internet client → CDN/LB → Nginx → application pool
```

Nginx may see the CDN/LB IP in `$remote_addr`. Using `hash $remote_addr consistent;` without proper HTTP realip configuration causes many clients to hash to the same node due to the shared proxy address.

An illustrative realip configuration:

```nginx
http {
    # Replace with the actual IP of your trusted LB.
    set_real_ip_from 10.20.0.10;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    upstream pool {
        hash $remote_addr consistent;
        server 127.0.0.1:9001;
        server 127.0.0.1:9002;
    }

    server {
        listen 8080;
        location / {
            proxy_pass http://pool;
        }
    }
}
```

Use `set_real_ip_from` only for proxies you **truly trust**. Never blindly set `0.0.0.0/0` or `::/0`: if Nginx allows direct clients to supply `X-Forwarded-For` and trusts that header, addresses can be spoofed.

Likewise, `hash $http_x_tenant_id consistent;` uses an unauthenticated header by itself; a client could alter the key to manipulate distribution. Backends must enforce tenant data authorization. **Hashing is neither security nor access control.**

## 13. Observing and operating upstream changes

### 13.1. Signals to collect

| Signal | Why it matters |
|---|---|
| Request count by `$upstream_addr` | Shows load distribution across nodes |
| `$upstream_status` | Reveals errors and retry chains |
| `$upstream_response_time` | Shows per-backend latency |
| `$request_time` | Compares total request duration |
| 502/503/504 rate | Tracks upstream availability |
| CPU, RAM, queues, active connections per backend | Detects skewed load and hot keys |
| Backend cache hit rate | Measures locality and cache warm-up |
| Keys changing nodes during scaling | Measures consistent hashing effectiveness |
| Requests missing a key | Detects empty-key hotspots |

Sample log format:

```nginx
http {
    log_format upstream_hash
        'request="$request" '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'request_time=$request_time '
        'upstream_time="$upstream_response_time"';

    access_log /var/log/nginx/upstream-hash.log upstream_hash;
}
```

This snippet belongs in `http`. It **intentionally avoids logging cookies or tokens**, though request lines can still carry sensitive query parameters. In production, review log filtering and access permissions.

### 13.2. Scenario: adding a node

Before adding a peer:

1. Define the goal: reduce CPU, grow cache capacity, or scale tenant throughput?
2. Capture a baseline: p95/p99 latency, per-peer load, error rates, cache hits, request distribution.
3. Ensure the new backend has compatible data, configs, secrets, and schemas.
4. Add the peer following your Nginx deployment process, run `nginx -t`, and apply to the right instance.
5. Watch error rates, remapping, cache misses, and load on the new node.
6. Have a rollback plan ready if the new backend misbehaves.

Consistent hashing reduces key churn but **does not replace rollout discipline or health checks**.

### 13.3. DNS changes do not mean Nginx swaps peers instantaneously

If an `upstream` uses hostnames, updating backend IPs via DNS depends on how Nginx resolves names, startup/reload timing, and runtime DNS re-resolution features of your specific version/product. Never assume every upstream automatically detects new pod IPs just because DNS records updated.

In Kubernetes or autoscaling setups, confirm how ingress/service discovery updates Nginx membership rather than adding `consistent` and assuming scaling is solved.

## 14. Common mistakes

| Symptom | Possible cause | Check steps |
|---|---|---|
| `nginx -t` says `"hash" directive is not allowed here` | `hash` placed outside HTTP `upstream` | Inspect `http → upstream` hierarchy |
| `nginx -t` says `unknown directive "hash"` | Unsupported module or different binary | Check `nginx -V` and modules/build |
| All guest requests hit one node | Cookie/arg/header key is empty | Log anonymized keys, test keyless requests |
| All clients hit one node despite many real IPs | Using `$remote_addr` while Nginx only sees LB | Inspect realip and TCP peer |
| Same user switches backends after login | New session cookie issued or rotated | Compare keys before and after login |
| Same request URI gives different results | Membership changed, peer failed, retries, or different key | Check `$upstream_addr`, statuses, and raw keys |
| Adding a backend causes a spike in cache misses | Key remapping and cold cache on new node | Track cache hit rates and warm-up |
| One node pinned at 100% CPU | Hot key, large tenant, or skewed traffic | Check requests per key/peer and weights |
| 502 when one peer fails | Upstream connection failed and retry ineligible | Check error log, `proxy_next_upstream`, backend health |
| Sessions lost when peer changes | State stored locally on node, unshared | Use shared session store or replication |
| New backend gets zero traffic | Reload missed, health/membership/DNS misconfigured | Check `nginx -T`, access logs, upstream status |
| `hash $request_uri` misses constantly | Query contains tracking params or request IDs | Compare `$request_uri` vs. `$uri` |
| Trying to combine `least_conn` and `hash` | Multiple peer selection methods in one upstream | Keep only the appropriate method |
| Client-controlled key causes imbalance | Forged tenant/header/arg or crafted hotspot key | Check trust boundaries, rate limits, auth |

### 14.1. Do not jump to blaming the algorithm

If `curl` returns 502 yet hash mappings are consistent, the cause may be a backend not listening on the expected port, upstream TLS mismatch, failing health, or timeouts. Hashing only picks the starting peer and order; it does not keep backends alive.

If requests are evenly distributed yet CPU differs wildly, one node may be handling costlier requests or hitting different queue/DB bottlenecks. Never look at request count alone.

## 15. Hashing and other protocols/features

### 15.1. HTTPS/TLS

When Nginx terminates TLS and proxies HTTP upstream, the hash key is evaluated on the decrypted HTTP request. Changing TLS ports or certificates does not alter hash logic, though `$host`, cookies, URIs, and `server`/`location` routing can alter the key.

When hashing `$remote_addr`, IPv4 vs. IPv6 clients or CDN hops may present varying addresses. Verify against real connections and trusted source IPs.

### 15.2. WebSockets

WebSockets start with an HTTP Upgrade and become long-lived connections. Upstream hashing can select a backend **for the initial handshake** when configured on HTTP proxy. Once upgraded, the WebSocket remains a bidirectional connection to that chosen backend; Nginx does not re-hash individual frames.

If the backend disconnects mid-stream, consistent hashing does not transparently move active WebSocket state to another node. The application must handle reconnects and state management.

### 15.3. gRPC

When using `grpc_pass`, Nginx uses protocol-specific upstream mechanics and directives. Never assume HTTP proxy examples like `proxy_set_header` or HTTP retry behavior apply identically. If gRPC affinity is needed, verify module support, key variables, stream lifetimes, and version compatibility.

### 15.4. Nginx proxy cache vs. backend caches

`proxy_cache` caches responses inside Nginx per Nginx's caching rules, whereas URI hashing typically leverages **caches living on each upstream backend**. The two layers have distinct TTLs, keys, eviction policies, and access controls.

If Nginx's own cache serves a request without contacting any backend, the upstream hash algorithm **does not run** for that request. Never infer backend selection frequencies directly from Nginx cache-hit counts.

## 16. Exercises and answers

### Exercise 1. Placement of `hash`

What is wrong with the following configuration?

```nginx
http {
    server {
        listen 8080;
        hash $remote_addr consistent;
        location / {
            proxy_pass http://api_pool;
        }
    }
}
```

**Answer:** `hash` is invalid inside an HTTP `server` block; declare `upstream api_pool { hash ... consistent; server ...; }` in `http` and reference `api_pool` from `location`.

### Exercise 2. URI hashing and query strings

With `hash $request_uri consistent;`, must `/products/42?lang=vi` and `/products/42?lang=en` go to the same node?

**Answer:** No. `$request_uri` includes differing query strings, producing two different keys. They might land on the same node by coincidence, with no guarantee.

### Exercise 3. Missing cookies

An upstream uses `hash $cookie_sid consistent;`. Most visitors are unauthenticated guests.

**Answer:** When cookie `sid` is missing, the key is empty for everyone, funneling guest requests onto one node. Handle unauthenticated visitors intentionally using `map`/fallback and test distribution.

### Exercise 4. Adding a backend

Why is `hash $uri consistent;` usually better than `hash $uri;` when adding a node to a cluster with local caches?

**Answer:** Consistent hashing reduces how many keys are remapped on membership changes, so fewer cache entries need warming on the new node, depending on key distribution and ring layout.

### Exercise 5. One oversized tenant

A three-node group has tenant X generating 80% of traffic while other tenants share 20%. Will hashing by tenant ID balance the load?

**Answer:** No. Tenant X is a hot key concentrating most traffic onto a single backend. Choose a finer-grained key if semantics allow, or allocate dedicated capacity for large tenants.

### Exercise 6. State stored only in RAM

User A's session lives only in backend 1's RAM. Does consistent hashing prevent session loss if backend 1 dies?

**Answer:** No. When a peer fails, requests shift to another node that lacks that RAM state. You need a shared session store, replication, or session recovery.

### Exercise 7. NAT and real IP

`hash $remote_addr consistent;` is used behind an LB. Every request shows `$remote_addr=10.20.0.10`. What happens?

**Answer:** All requests share the LB's IP key and funnel onto one node. Understand the topology and configure realip properly from trusted LBs, or choose a more suitable trusted application key.

### Exercise 8. Retries and POST

Nginx sends an order-creation POST to backend A, hits an error, and tries backend B. Does consistent hashing prevent duplicate order creation?

**Answer:** No. Hash routing does not manage idempotency or transactions. Enforce safe retry policies and backend idempotency keys; never unconditionally retry side-effecting calls.

### Exercise 9. Weights

With three nodes weighted `3:1:2`, will each minute always receive exactly 50%, 16.7%, and 33.3% of requests?

**Answer:** No. That is the nominal key/capacity distribution under ideal conditions. Key frequency and per-key cost vary widely, so actual request shares will not match exactly.

### Exercise 10. Cookie affinity vs. sticky cookies

Does `hash $cookie_session_id consistent;` automatically issue a session cookie to browsers?

**Answer:** No. Nginx merely reads an existing cookie value as a hash key. Issuing and validating session cookies belongs to the application or a dedicated sticky-session feature.

### Exercise 11. Observing the real backend

One user calls many different URIs with the same `$arg_user` key. Which variable should you inspect to verify the selected upstream?

**Answer:** `$upstream_addr`, alongside `$upstream_status` and proper request logs. On retries, multiple addresses can appear; never assume every request contacts only one peer.

### Exercise 12. Hash keys and sensitive data

Backends require session affinity. Should you log every raw `$cookie_session_id` value in access logs for debugging?

**Answer:** No. It may be a session secret. Log only the minimum needed, protect log access, and use synthetic test data in labs.

## 17. Checklist for designing hash routing

Before deploying consistent hashing to a production upstream, verify:

- [ ] The real goal is **key-based locality/affinity**, not simply even load spreading.
- [ ] You picked the right hash unit: request, object, user, session, or tenant.
- [ ] The key remains stable across requests that need to stay together.
- [ ] You tested **missing, empty, changing, and spoofed** cookie/header/arg values.
- [ ] You evaluated key cardinality and potential hot keys causing load skew.
- [ ] Untrusted client inputs are never treated as security boundaries.
- [ ] If hashing by IP behind proxies, realip is properly configured with trusted proxy lists.
- [ ] Backends are stateless or backed by a shared session/data store when mappings change.
- [ ] Safe failover, timeout, and retry policies exist for non-idempotent requests.
- [ ] Load distribution is verified across `weight` changes and adding/removing peers.
- [ ] Nginx module/binary support and `hash` syntax inside `upstream` are confirmed.
- [ ] Logging/metrics track `$upstream_addr`, statuses, latency, CPU, and cache hits.
- [ ] Cache warm-up or data migration plans exist if backends hold local cache/state.
- [ ] HTTP proxying, WebSockets, gRPC, and Nginx cache vs. backend caches are clearly separated.
- [ ] `nginx -t` passed, the right instance was reloaded, and real requests were verified afterward.

## 18. Conclusion

The `hash key;` directive lets Nginx pick backends from a key value rather than merely cycling requests. `hash key consistent;` uses a Ketama hash ring to **reduce how many keys change nodes** when backends are added, removed, or adjusted.

To use it well, remember that **the key governs the outcome**: missing keys create hotspots, constantly changing keys break affinity, skewed keys overload one node, and client-controlled keys cannot enforce access control. Consistent hashing does not replicate sessions, health-check backends, or guarantee a request always lands on one node during failures or retries.

Combined with sound key selection, healthy upstreams, reliable session/data stores, and real traffic measurements, Nginx can boost cache locality and smooth out backend pool scaling—while **application correctness must still never depend on a key always sticking to one machine**.

## References

- [NGINX — ngx_http_upstream_hash_module: hash](https://nginx.org/en/docs/http/ngx_http_upstream_hash_module.html)
- [NGINX — ngx_http_upstream_module: upstream, server, weight, max_fails, fail_timeout](https://nginx.org/en/docs/http/ngx_http_upstream_module.html)
- [NGINX — ngx_http_upstream_ip_hash_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#ip_hash)
- [NGINX — ngx_http_proxy_module: proxy_pass and proxy_next_upstream](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_next_upstream)
- [NGINX — ngx_http_realip_module](https://nginx.org/en/docs/http/ngx_http_realip_module.html)
- [NGINX — ngx_http_map_module](https://nginx.org/en/docs/http/ngx_http_map_module.html)
