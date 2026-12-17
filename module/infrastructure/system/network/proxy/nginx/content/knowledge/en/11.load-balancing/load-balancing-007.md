# Adding Standby Servers with `backup` and Temporarily Disabling Servers with `down`

## 1. The problem: needing a standby backend without splitting daily load

Suppose Nginx sits in front of an API with two primary servers and one standby server:

| Role | Internal address | Desired behavior |
| --- | --- | --- |
| Primary A | `10.0.1.11:3000` | Receives requests under normal conditions. |
| Primary B | `10.0.1.12:3000` | Also serves normal requests. |
| Standby C | `10.0.1.13:3000` | Handles requests only when **no primary is available**. |

When Primary A needs maintenance, the operator wants to **stop distributing new requests** to it while keeping Primary B running. At the same time, Standby C must remain in standby and not automatically start acting as a second backend while Primary B is still active.

Two parameters on the `server` directive inside an `upstream` block fulfill these two requirements:

- **`backup`**: marks a server as a **standby**. Nginx routes requests to backup servers only when primary servers are unavailable according to the state Nginx observes/manages.
- **`down`**: marks a server as **permanently unavailable in the current config**, so Nginx excludes it from backend selection for new requests until the configuration changes or a control action updates it.

Both are **upstream server configuration parameters**, not HTTP response statuses, not an OS “shutdown” command, and they do not create active health checks on their own.

This lesson belongs to the **Load Balancing** chapter of the **NETWORK_PROXY_NGINX** module, covering Nginx as a web server and reverse proxy with `virtual host`, `location`, `upstream`, TLS/HTTPS, and mechanisms such as caching, WebSockets, gRPC, logging, access control, rate limiting, and backend troubleshooting.

**Learning objectives:** After this lesson, you will be able to:

1. Explain the difference between **primary**, **backup**, **down**, and a backend temporarily marked unavailable by Nginx due to errors.
2. Configure multiple primary servers and one or more standby servers using `backup`.
3. Use `down` to perform maintenance on a backend without changing public ports or rewriting URLs.
4. Understand the relationship between `max_fails`, `fail_timeout`, and `proxy_next_upstream` in failover scenarios.
5. Properly test normal operation, one primary `down`, and all primaries `down`.
6. Avoid confusing backup with active health checks, session persistence, or full application interchangeability.
7. Inspect `$upstream_addr`, `$upstream_status`, and error logs to determine which backend served each request.

## 2. Nginx load distribution model

Here Nginx acts as an HTTP reverse proxy:

~~~mermaid
flowchart LR
    C["Client"] -->|"HTTPS /api/"| N["Nginx\nVirtual host + location"]
    N --> U["upstream api_cluster"]
    U -->|"Normal"| A["Primary A\n10.0.1.11:3000"]
    U -->|"Normal"| B["Primary B\n10.0.1.12:3000"]
    U -. "When all primaries unavailable" .-> S["Backup C\n10.0.1.13:3000"]
~~~

Nginx accepts HTTP requests on a public listener, matches `server_name` and `location`, and then `proxy_pass` forwards the request to the upstream group. **The `server` lines inside `upstream` define backends, not HTTP virtual hosts.**

Example:

~~~nginx
upstream api_cluster {
    server 10.0.1.11:3000;
    server 10.0.1.12:3000;
    server 10.0.1.13:3000 backup;
}

server {
    listen 80;
    server_name api.example.test;

    location / {
        proxy_set_header Host $host;
        proxy_pass http://api_cluster;
    }
}
~~~

In the `http` context, the first two servers are primaries. The server marked `backup` is used when the primaries are unavailable. Nginx does not give 1/3 of normal traffic to C just because there are three `server` lines.

Under the default **round robin** algorithm, new requests are distributed across available primaries. Results in a small sample do not have to alternate strictly A–B–A–B, especially with retries, long-lived connections, error states, or multiple workers.

## 3. The backup parameter: standby rather than normal load sharing

Syntax:

~~~nginx
upstream app_pool {
    server 10.0.1.11:3000;
    server 10.0.1.12:3000;
    server 10.0.1.13:3000 backup;
}
~~~

**Meaning:** C is declared as a **backup** backend of the upstream group. Nginx prefers available primaries; when primaries are no longer available under Nginx's selection/failure mechanics, it can route requests to the backup.

### 3.1. Backup is not a low-weight backend

These two configurations are **not equivalent**:

~~~nginx
# C is backup: does not participate in normal load sharing.
upstream standby_example {
    server 10.0.1.11:3000;
    server 10.0.1.12:3000;
    server 10.0.1.13:3000 backup;
}
~~~

~~~nginx
# C is still a primary with a small weight.
upstream weighted_example {
    server 10.0.1.11:3000 weight=5;
    server 10.0.1.12:3000 weight=5;
    server 10.0.1.13:3000 weight=1;
}
~~~

In `weighted_example`, C still receives a share of traffic under normal conditions. In `standby_example`, C is not picked as a primary merely because it has idle resources.

**Do not substitute `weight=1` for `backup` if the requirement is “route to C only when primaries cannot be used.”**

### 3.2. One failing primary does not necessarily activate backup

Suppose A is unavailable while B remains healthy:

~~~mermaid
flowchart LR
    N["Nginx upstream"] -. "A unavailable" .-> A["Primary A\nOUT"]
    N -->|"Primary still remains"| B["Primary B\nACTIVE"]
    N -. "Not needed yet" .-> C["Backup C\nSTANDBY"]
~~~

As long as B is considered available, new requests continue flowing to B. C does not automatically step in to share load alongside B. If B lacks the capacity to handle all traffic, having a backup alone **does not solve capacity scaling**.

Distinguish two goals:

- **High availability (standby):** C enters service only when no primary is available.
- **Load distribution (load sharing):** multiple backends actively serve traffic in parallel.

A system may need both, yet `backup` does not mean “add another primary with lower traffic.”

### 3.3. Multiple backup servers

Multiple standby servers can be declared:

~~~nginx
upstream api_cluster {
    server 10.0.1.11:3000;
    server 10.0.1.12:3000;

    server 10.0.1.13:3000 backup;
    server 10.0.1.14:3000 backup;
}
~~~

Backup servers form the fallback pool Nginx selects from when no primary is available. Do not assume declaration order implies a fixed priority order of C before D for every request and Nginx version.

**Algorithm restriction:** the `backup` parameter cannot be combined with certain load-balancing methods such as `hash`, `ip_hash`, and `random` under Nginx HTTP upstream rules. Therefore, if you are using consistent hashing or IP affinity, check algorithm compatibility before adding `backup`; never treat switching to round robin as a harmless change for session or cache locality.

## 4. The down parameter: explicitly excluding a backend from selection

Syntax:

~~~nginx
upstream app_pool {
    server 10.0.1.11:3000 down;
    server 10.0.1.12:3000;
    server 10.0.1.13:3000 backup;
}
~~~

In this configuration:

- Primary A is marked **down** and is not selected by Nginx for new upstream requests under the current config.
- Primary B remains available, so it continues serving traffic.
- Backup C **is not used yet**, because Primary B is still available.

`down` is commonly used when:

- Patching the OS or application on backend A.
- Isolating a replica with bad data or upgrading its version.
- Temporarily removing a backend from the pool while keeping its address and metadata in config for easy restoration.
- Keeping a slot in an `ip_hash` group when temporarily removing a backend to limit client-IP remapping disruption per the corresponding deployment pattern.

**`down` does not send a stop command to the backend process.** Server A may still be running and returning 200 if you `curl` it directly; only Nginx is instructed not to pick A when proxying through that upstream group.

### 4.1. down vs. backend connection failures

| State | Who triggers it? | Does Nginx automatically retry after a period? |
| --- | --- | --- |
| `server ... down;` | Administrator or applied control configuration. | Does not automatically remove `down` just because the backend recovers. |
| Backend temporarily marked unavailable by `max_fails`/`fail_timeout` | Nginx observing failures under policy. | Can re-include the backend for retry after the configured time; outcome depends on real requests and backend status. |
| Backend service stops, Nginx has not observed failures yet | Incident outside Nginx. | Nginx may still attempt connections and only detect failure through traffic. |
| Active health check marks unhealthy | Separately deployed/supported health-check mechanism. | Depends on health-check config; not automatic via `down`. |

When changing static config from `down` back to active (removing `down`), Nginx must **load the updated config** via reload/restart per operational procedure. In products or dynamic upstream control mechanisms, state updates may happen via a dedicated API; that does not change what `down` means in static configuration examples.

### 4.2. Why not simply delete the server line?

When maintaining A, the obvious edit is deleting:

~~~nginx
server 10.0.1.11:3000;
~~~

However, `down` keeps the entry right in the file, making it easy to audit pool members, straightforward to restore, and in certain hashing methods preserving array slots instead of shifting elements.

Even so, `down` does not preserve in-flight sessions or requests. Stateful applications keeping sessions solely in A's memory need a separate session/data strategy when requests subsequently move to B.

### 4.3. When all primaries are down

~~~nginx
upstream app_pool {
    server 10.0.1.11:3000 down;
    server 10.0.1.12:3000 down;
    server 10.0.1.13:3000 backup;
}
~~~

No primary remains eligible; Nginx can now use C, as it is an available **backup**. This is the easiest state for verifying `backup` via configuration without intentionally stopping real services.

If the **backup also fails or is unavailable**, Nginx cannot conjure a healthy backend out of thin air. Requests can fail with **502 Bad Gateway** or a related error depending on the situation and config.

## 5. backup and down in a behavior matrix

Suppose the pool has two primaries A/B and one backup C, with no special retry factors skewing observation:

| A | B | C | Backend Nginx can select for new requests |
| --- | --- | --- | --- |
| Available | Available | `backup`, healthy | A or B; C stands by. |
| `down` | Available | `backup`, healthy | B; C stays in standby. |
| Available | `down` | `backup`, healthy | A; C stays in standby. |
| `down` | `down` | `backup`, healthy | C becomes the fallback choice. |
| Temporarily marked failed | Available | `backup`, healthy | Primarily B; C does not need to step in. |
| No primary available | No primary available | Backup also failing | No eligible server remains; requests can fail. |

**Key distinction:** `backup` defines **selection role**; `down` defines **ineligible status** for an entry. They are not two spellings of the same feature.

Do not treat every HTTP status from a backend as “server unavailable.” Nginx counts an attempt as unsuccessful only according to proxy module rules and `proxy_next_upstream`/related directives, explained next.

## 6. max_fails and fail_timeout: which errors mark a primary temporarily unavailable?

Without `down`, Nginx HTTP upstreams can perform **passive failure detection** by watching real requests.

Example:

~~~nginx
upstream api_pool {
    server 10.0.1.11:3000 max_fails=2 fail_timeout=15s;
    server 10.0.1.12:3000 max_fails=2 fail_timeout=15s;
    server 10.0.1.13:3000 backup;
}
~~~

Basic interpretation:

- `max_fails=2`: threshold of unsuccessful attempts counted for a server within the observation window.
- `fail_timeout=15s`: both the time window for counting failures and the duration the server is marked unavailable after hitting the threshold.
- After that period, Nginx can try the server again via incoming requests per actual selection rules.

Never assume Nginx runs a background daemon continuously pinging backends just because you set `max_fails`. This is a **real-traffic-driven mechanism**, not an active health check.

### 6.1. How are failures counted?

In HTTP proxying, `proxy_next_upstream` specifies conditions under which Nginx can try passing a request to the next server, and also helps define what counts as an **unsuccessful attempt** for `max_fails`.

Example:

~~~nginx
location /api/ {
    proxy_pass http://api_pool;

    proxy_next_upstream error timeout http_502 http_503 http_504;
    proxy_next_upstream_tries 3;
}
~~~

Meaning:

- `error`: error establishing a connection, transmitting the request, or reading the response header.
- `timeout`: timeout during those respective operations.
- `http_502`, `http_503`, `http_504`: when a backend returns these listed HTTP statuses, Nginx can treat them as triggers to try another server before replying to the client, if the request is still retryable.
- `proxy_next_upstream_tries 3`: limits upstream attempts under this directive; does not guarantee three healthy backends exist.

Under Nginx HTTP proxy semantics, conditions like `error`, `timeout`, and `invalid_header` count as unsuccessful attempts under failure rules even if omitted from `proxy_next_upstream`; certain HTTP statuses count as failures only when explicitly listed. `http_403` and `http_404` are not automatic signs of a “broken server.”

**Do not treat HTTP 500/502/503/504 as operationally identical:** an app might deliberately return 503 during maintenance; a network failure might cause Nginx itself to generate 502; or a backend might return 404 for a nonexistent resource while completely healthy.

### 6.2. Relationship between retries and backup

When one primary hits a retryable error, Nginx can try **another primary** in the group. Backup is considered when primaries are unavailable under selection state. This means:

1. One failed connection does not immediately send requests to C.
2. If B is still available, Nginx can try B first.
3. Only after both A and B are considered unavailable does C step in as standby.
4. Subsequent requests may see different outcomes as passive failure state evolves.

You cannot predict failover behavior from a single `backup` line while ignoring `proxy_next_upstream`, number of primaries, error states, and whether response bytes have already been sent to the client.

### 6.3. Critical caveat for single-server groups

In an upstream group with **only a single server**, Nginx's semantics specify that parameters like `max_fails` and `fail_timeout` are ignored because there is no other primary to fail over to. When designing passive-failure tests, use a group with multiple eligible candidates and check your Nginx version's behavior; do not conclude Nginx lacks failure tracking based on a single-backend pool.

### 6.4. Shared state across workers

Nginx runs multiple workers handling connections. Depending on configuration, failure state and counters for an upstream can be tracked per worker or stored in an upstream shared memory zone:

~~~nginx
upstream api_pool {
    zone api_pool 64k;

    server 10.0.1.11:3000 max_fails=2 fail_timeout=15s;
    server 10.0.1.12:3000 max_fails=2 fail_timeout=15s;
    server 10.0.1.13:3000 backup;
}
~~~

`zone` lets workers share runtime configuration and state for the upstream group as supported by the module/version. Without a shared zone, passive failure behavior can vary between workers, especially under load with few failing attempts. **`zone` does not replace active health checks** and does not make backends healthy.

## 7. Backup does not mean active health checking

An active health check proactively sends requests like `GET /health`, checks status/body/timeouts, and decides whether a backend receives traffic. Basic Nginx Open Source upstream setups rely on **passive checks**; active health checks come from NGINX Plus or other builds/modules/architectures.

For example, a backend may **accept TCP connections and return HTTP 200** on `/` even when its order-processing service cannot reach the database. If Nginx receives no configured failure signal, it continues treating the primary as available and **does not fail over to backup**.

Therefore, clearly define “healthy” for the application:

| Check level | Sufficient to prove the API works? |
| --- | --- |
| TCP connect succeeds | Only shows a socket is accepting connections. |
| Backend returns valid HTTP headers | Does not guarantee business logic or DB health. |
| HTTP 200 from `/` | May just be a static default page. |
| `/health` endpoint verifying critical dependencies | More useful, though check cost and dependency coupling must be weighed. |
| Real business requests and error metrics | Provides real proof, though issues may be detected only after affecting clients. |

**`backup` is a priority rule, not a promise to “auto-failover every application error.”** A high-availability plan requires coordinating health checks, readiness, replication, capacity, monitoring, and incident procedures.

## 8. Controlled maintenance with down

Suppose Primary A needs patching without taking down the entire API.

### 8.1. Before maintenance

~~~nginx
upstream api_pool {
    server 10.0.1.11:3000;
    server 10.0.1.12:3000;
    server 10.0.1.13:3000 backup;
}
~~~

### 8.2. During maintenance of Primary A

~~~nginx
upstream api_pool {
    server 10.0.1.11:3000 down;
    server 10.0.1.12:3000;
    server 10.0.1.13:3000 backup;
}
~~~

A receives no new requests through this Nginx group, B stays an active primary, and C waits in standby.

### 8.3. Validating and reloading the right instance

~~~bash
sudo nginx -t
sudo systemctl reload nginx
~~~

**Reload only if `nginx -t` succeeds.** On systems without systemd, replace `systemctl` with the appropriate reload mechanism, such as whatever manages the Nginx master in a container orchestrator.

After reloading, test **real requests** and inspect logs to confirm the new config took effect. `nginx -t` only proves syntax/basic setup validity, not that backend B has sufficient capacity.

### 8.4. Restoring A

Once A passes health verification, remove `down` and reload again:

~~~nginx
server 10.0.1.11:3000;
~~~

Bring the backend back **under a controlled plan**, monitoring 5xx responses, latency, and database/session compatibility. If A was upgraded to a version incompatible with B/C, merely removing `down` will not make them functionally consistent.

### 8.5. down and long-lived connections

A reload spawns new workers serving the new configuration while old workers and existing open connections wind down under graceful shutdown rules. WebSocket, SSE, or long-lived gRPC/HTTP responses may continue on the old backend for a while, or close according to timeouts/deployment lifecycle.

Hence, **`down` does not instantly sever all existing connections**. If maintenance requires zero active connections on A, you need a draining workflow, active-connection tracking, timeouts, and application reconnect handling.

## 9. Warnings about load-balancing algorithms and session affinity

### 9.1. Round robin: default and easy to test

~~~nginx
upstream api_pool {
    server 10.0.1.11:3000;
    server 10.0.1.12:3000;
    server 10.0.1.13:3000 backup;
}
~~~

Without another algorithm specified, Nginx normally uses round robin among available primaries. This is a great setup for learning `backup` semantics.

### 9.2. least_conn still requires understanding backend state

~~~nginx
upstream api_pool {
    least_conn;

    server 10.0.1.11:3000;
    server 10.0.1.12:3000;
    server 10.0.1.13:3000 backup;
}
~~~

`least_conn` prefers the backend with fewer active connections per algorithm/weight rules. Still, C remains a backup; it does not act as a primary merely because C has 0 active connections.

For apps with long requests (SSE/WebSocket), connection count is a helpful load signal yet **does not equal CPU/memory/latency**. A backend with fewer connections can still be heavier depending on request cost.

### 9.3. ip_hash and down

`ip_hash` normally routes requests from a client IP to the same backend, subject to availability and pool changes. When temporarily taking a server offline, Nginx recommends `down` to **keep its entry in the hash table**, reducing key remapping compared to deleting the server:

~~~nginx
upstream sticky_example {
    ip_hash;

    server 10.0.1.11:3000;
    server 10.0.1.12:3000 down;
}
~~~

This example **omits backup**, because `backup` is restricted alongside `ip_hash`. If your system relies on sticky sessions, do not switch algorithms just to add `backup` without assessing impacts on session state, cookies/data, and routing. `down` also does not preserve in-memory sessions on the removed server.

### 9.4. Limits of other methods

Depending on the algorithm and Nginx version, `backup` may be disallowed with `hash`, `ip_hash`, or `random`. When changing configurations, **`nginx -t` is mandatory**, plus functional and session-affinity testing; valid syntax alone does not prove unchanged user experience.

## 10. Reverse proxying to backup: keeping URIs, headers, and TLS consistent

A standby backend is only useful if it **honors the same request contract** and produces responses compatible with primaries.

HTTP proxy example:

~~~nginx
upstream api_pool {
    server 10.0.1.11:3000;
    server 10.0.1.12:3000;
    server 10.0.1.13:3000 backup;
}

server {
    listen 80;
    server_name api.example.test;

    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 2s;
        proxy_read_timeout 30s;
        proxy_next_upstream error timeout http_502 http_503 http_504;

        proxy_pass http://api_pool;
    }
}
~~~

Internal IPs here are **illustrative addresses**. For HTTPS clients, a port 443 listener needs TLS/certificates, not just `listen 80`. Whether Nginx talks to backends via `http://` or `https://` is an **independent decision** from client-side TLS.

### 10.1. Do not alter paths during failover

`proxy_pass http://api_pool;` has no URI component. When no rewrite occurs, requests reach backends with their original paths per proxy rules. When Nginx picks C instead of A/B, **backend C must understand the exact same URL/method/body/headers**.

Changing prefixes with `proxy_pass http://api_pool/;` in a prefix location applies **to both primaries and backups**, not only the backup. Do not run a backup with incompatible path logic expecting `backup` to rewrite URIs for it.

### 10.2. Host/X-Forwarded-For and security

If the API distinguishes tenants by HTTP Host, primaries and backups must enforce identical rules and trust boundaries. `proxy_set_header Host $host;` forwards the Host Nginx handles, and `$proxy_add_x_forwarded_for` appends to existing XFF; **do not blindly trust client-supplied XFF**.

If Nginx sits behind an LB/CDN, Real IP / trusted proxies must be consistent before using client IP for access control or `limit_req_zone $binary_remote_addr`. During failover, backups must never trust forgeable headers.

### 10.3. HTTPS to backends

If the upstream uses TLS:

~~~nginx
location / {
    proxy_pass https://api_tls_pool;
    proxy_ssl_server_name on;
    proxy_ssl_name api.internal.example;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;
}
~~~

This snippet illustrates directives for the **Nginx → upstream** hop; you must declare `upstream api_tls_pool` with valid backends and certificates in your environment. `proxy_ssl_name` must match a name covered by the upstream certificate. If the backup uses a different hostname/certificate, configure TLS verification to cover **every server in the pool**, rather than disabling verification because the backup has a different certificate.

### 10.4. Caching and rate limiting

If Nginx caches a public response, new requests may be served from cache **without contacting any upstream**. Thus, seeing HTTP 200 while all primaries are `down` does not automatically prove the backup served it. In labs, disable `proxy_cache` and inspect `$upstream_addr`.

`limit_req` at Nginx still runs before requests reach A/B/C per the HTTP config. Failover does not change rate limits, yet when only one primary remains, load on that single backend can spike. Plan capacity and alert on traffic concentration onto one server.

## 11. Self-contained lab: Nginx simulating two primaries and one backup

This exercise **does not require three separate apps**. One Nginx instance plays two roles: **reverse proxy** at `127.0.0.1:18080` and **three simulated backends** on ports `18181`, `18182`, and `18183`. Each backend returns a distinct label so routing is clear.

**Prerequisites:** Nginx installed, permissions to edit config and reload, these ports free, and writable log directories. This uses loopback only, suited for labs; never expose test listeners to the Internet.

### 11.1. Initial lab configuration

Place the snippet below in a file included by `http`, such as `conf.d/load-balancing-lab.conf` if the main config includes `conf.d/*.conf`. **Do not nest `http { ... }` if the file is already inside the HTTP context.**

~~~nginx
log_format lb_debug
    'host=$host path=$request_uri '
    'status=$status upstream=$upstream_addr '
    'upstream_status=$upstream_status '
    'request_time=$request_time '
    'upstream_time=$upstream_response_time';

upstream api_lab_pool {
    server 127.0.0.1:18181;
    server 127.0.0.1:18182;
    server 127.0.0.1:18183 backup;
}

# Main reverse proxy.
server {
    listen 127.0.0.1:18080;
    server_name api.lab.test;

    access_log /var/log/nginx/lb-lab-access.log lb_debug;

    location / {
        proxy_set_header Host $host;
        proxy_pass http://api_lab_pool;
    }
}

# Primary A (simulated backend).
server {
    listen 127.0.0.1:18181;
    server_name backend-a.lab.test;

    location / {
        default_type text/plain;
        return 200 "backend=primary-a uri=$request_uri\n";
    }
}

# Primary B (simulated backend).
server {
    listen 127.0.0.1:18182;
    server_name backend-b.lab.test;

    location / {
        default_type text/plain;
        return 200 "backend=primary-b uri=$request_uri\n";
    }
}

# Backup C (simulated backend).
server {
    listen 127.0.0.1:18183;
    server_name backend-c.lab.test;

    location / {
        default_type text/plain;
        return 200 "backend=backup-c uri=$request_uri\n";
    }
}
~~~

The simulated backends always return **200** and their name label. Hence, the lab uses `down` to deterministically trigger failover to the backup rather than relying on random errors or passive health checks.

### 11.2. Safely loading the configuration

On Linux with systemd:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
sudo ss -ltnp
~~~

**Only reload if `nginx -t` succeeds.** If Nginx is not running yet, start it via the appropriate mechanism; inside containers without systemd, use that environment's Nginx control command. Look for listeners `127.0.0.1:18080`, `18181`, `18182`, and `18183`.

### 11.3. Normal check: only Primary A/B

~~~bash
curl -i --resolve api.lab.test:18080:127.0.0.1 \
  http://api.lab.test:18080/health

curl -i --resolve api.lab.test:18080:127.0.0.1 \
  http://api.lab.test:18080/orders/42
~~~

Send multiple requests to observe:

~~~bash
for i in 1 2 3 4 5 6 7 8; do
    curl -s --resolve api.lab.test:18080:127.0.0.1 \
      "http://api.lab.test:18080/test-$i"
done
~~~

Bodies should contain `backend=primary-a` or `backend=primary-b`, and never `backend=backup-c` while both primaries are available. Do not expect strictly alternating requests on every turn, because the goal is verifying **which group is chosen**, not proving a rigid round-robin schedule across eight calls.

### 11.4. Temporarily disabling A with down

**Edit just one line in the lab upstream**:

~~~nginx
upstream api_lab_pool {
    server 127.0.0.1:18181 down;
    server 127.0.0.1:18182;
    server 127.0.0.1:18183 backup;
}
~~~

Run `nginx -t` and reload cleanly. Send a request again:

~~~bash
curl -i --resolve api.lab.test:18080:127.0.0.1 \
  http://api.lab.test:18080/orders/42
~~~

Expected body is `backend=primary-b`. **Backup C is not used yet** because B remains an eligible primary. You can also test `http://127.0.0.1:18181/` directly and still get A's response: confirming `down` **does not shut down backend A**, it only removes A from the proxy pool.

### 11.5. All primaries down: backup takes over

Change the upstream to:

~~~nginx
upstream api_lab_pool {
    server 127.0.0.1:18181 down;
    server 127.0.0.1:18182 down;
    server 127.0.0.1:18183 backup;
}
~~~

Validate syntax and reload:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
~~~

Send a test request:

~~~bash
curl -i --resolve api.lab.test:18080:127.0.0.1 \
  http://api.lab.test:18080/orders/42
~~~

Expected result:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain

backend=backup-c uri=/orders/42
~~~

Nginx still accepts the exact same client hostname/port/URI, while upstream selects C. **`backup` does not redirect clients to a new URL** or require browsers to query a different hostname.

### 11.6. Restoring A and B

Remove `down` from both primary lines in the lab pool, run `nginx -t`, and reload. Send multiple requests again: traffic distributes across A/B, and C returns to standby.

If responses still come from C, check:

- Did Nginx reload the right instance/config file?
- Is there still a `down` flag in the active configuration?
- Is there a duplicate upstream name or another server block matching the request?
- Is a cache/CDN sitting in the path?
- Which port does `$upstream_addr` actually log?

### 11.7. Cross-checking upstream logs

~~~bash
sudo tail -n 50 /var/log/nginx/lb-lab-access.log
~~~

Example:

~~~text
host=api.lab.test path=/orders/42 status=200 upstream=127.0.0.1:18182 upstream_status=200 ...
host=api.lab.test path=/orders/42 status=200 upstream=127.0.0.1:18183 upstream_status=200 ...
~~~

The first line shows B handling the request; the second shows C. `$upstream_addr` is **stronger evidence** than HTTP 200 alone, since all three mock backends return 200.

Logs vary with circumstances and Nginx versions. `$upstream_addr` or `$upstream_status` can hold multiple entries if Nginx tries multiple upstreams on one request. When an attempt fails before receiving an HTTP status from the backend, inspect the error log alongside the upstream list to tell them apart.

## 12. Extending the lab: testing real failures and retries

The `down` lab above is a **repeatable** test unaffected by health-check timing. However, it **does not fully demonstrate** how Nginx detects failing backends at runtime.

To investigate passive failover, you need independent backend processes/containers so you can stop one backend without stopping Nginx. Then:

1. Configure two primaries and one backup.
2. Set `max_fails`/`fail_timeout` and `proxy_next_upstream` appropriately.
3. Send real requests, then stop or induce connection failures on one primary.
4. Observe initial failed requests and any “upstream server temporarily disabled” log entries.
5. Once both primaries are marked unavailable by Nginx, verify whether the backup gets picked.
6. Restart the primaries, wait the corresponding duration, send new requests, and verify recovery behavior.

**Never stop Nginx** to simulate a broken backend in a lab where Nginx and all three backends share the same process, as that stops both the reverse proxy and all three mock backends.

### Avoid claiming zero-downtime failover

Even with a backup, some requests during failure detection may get 502/504, stall, or time out. A partially sent response (like SSE or a large file download) cannot seamlessly “switch backends mid-stream” while keeping the response intact.

To improve resilience, combine readiness checks, safe retries, proper timeouts, circuit breaking at the right layer, and client reconnect/replay where needed.

## 13. Considerations for write APIs, WebSockets, SSE, and gRPC

### 13.1. POST/PUT cannot be retried unconditionally

If `POST /orders` to A wrote an order to the database and the connection dropped before the response reached Nginx, resending it to B/C risks creating **duplicate orders**. Nginx `proxy_next_upstream` restricts retries by failure type and method; business safety still requires idempotency keys, transaction semantics, or tailored design.

Do not enable retry options for non-idempotent methods just to make failover look stronger. Test large request bodies, mid-transfer timeouts, and real network failures.

### 13.2. WebSockets and SSE are long-lived connections

For WebSockets/SSE, Nginx picks a backend when the connection or streaming HTTP request starts. When that backend goes `down` after a reload or crashes, existing connections **do not migrate** to C seamlessly.

- WebSocket clients generally must reconnect and re-authenticate.
- SSE `EventSource` typically auto-reconnects; to avoid losing events, use event IDs and replay mechanisms.
- If session/state lives only on A, C will lack needed context.

Test connection draining and load balancing for long-lived connections; do not assume requests/second reflects active connection counts.

### 13.3. gRPC

gRPC uses HTTP/2 with its own streaming model, normally proxied via `grpc_pass` and related directives. Never use standard HTTP `proxy_pass` examples to assume Nginx retries and fails over gRPC streams identically. Check your Nginx version/module, gRPC retry policies, and client behavior.

## 14. Backup correctness at the data and capacity level

**A server can be alive yet unusable as a standby.** Before adding `backup`, confirm:

| Dimension | Question |
| --- | --- |
| App version | Is C API/schema-compatible with A/B? |
| Database | Does C point to the same data source or a sufficiently synced replica? |
| Sessions | Can sessions/cookies work on C, or are they trapped in A/B's RAM? |
| Secrets/keys | Does C have the right JWT signing keys, encryption keys, and env vars? |
| Dependencies | Can C reach databases, message brokers, object storage, and auth services? |
| TLS/backend protocol | Does C match the exact HTTP/TLS/gRPC/WebSocket contract of primaries? |
| Capacity | Can C survive the load when **both A and B** are down? |
| Network | Does Nginx have routes, firewall rules, and DNS to C? |
| Logging/observability | Does C emit the same trace IDs and metrics as primaries? |
| Rollback | Is there a procedure to restore A/B without losing or duplicating data? |

`backup` only controls part of server selection. It does not handle data replication, distributed consistency, capacity scaling, login state, or schema maintenance.

For critical workloads, test the **C-only** scenario near production traffic levels before declaring the system HA-ready.

## 15. Diagnostics: why isn't the backup receiving traffic?

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| C gets no requests during normal traffic | That is the exact design of `backup`. | Confirm whether standby or active load sharing is wanted. |
| A is down yet C still gets no traffic | B is still an available primary. | Inspect the state of all primaries. |
| C gets no traffic despite HTTP 500 from A/B | Error codes may not count as upstream failures under current policy. | Check `proxy_next_upstream`, `max_fails`, and logs. |
| C gets no traffic despite A/B being “unhealthy” | A/B still accept TCP/HTTP and no health check catches business errors. | Add appropriate readiness/health checks. |
| Nginx returns 502 when A/B fail | C is unreachable, primaries not marked failed properly, or request unretryable. | Check error log, C connectivity, retry settings. |
| A still appears in logs after marking `down` | Wrong instance/file reloaded, stale logs, or long-lived connections still open. | Check `nginx -T`, log timestamps, worker/reload state. |
| Syntax error combining `backup` with algorithm | Algorithm does not allow `backup` in this configuration. | Check documentation support and pick a compatible model. |
| Nginx temporarily drops servers “unexpectedly” | Passive failures from timeouts/connections/policy hit threshold; multi-worker state differs. | Check `max_fails`, `fail_timeout`, `zone`, and upstream error logs. |
| Requests to B spike when A is `down` | Backup does not share load while B remains available. | Capacity plan, proactively add primaries or scaling. |
| C returns 200 yet API fails business logic | C lacks matching data, secrets, or schema. | Verify readiness and app compatibility. |
| Cache still serves 200 when all backends fail | Response came from cache, not C. | Check `$upstream_cache_status` and `$upstream_addr`. |
| WebSocket/SSE drops during maintenance | Existing long connections do not migrate to a new backend. | Drain + reconnect/session/replay. |

### Minimal logging to identify which backend was selected

In `http`:

~~~nginx
log_format upstream_choice
    'host=$host request="$request" '
    'status=$status upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'connect_time="$upstream_connect_time" '
    'response_time="$upstream_response_time" '
    'request_time="$request_time" '
    'cache="$upstream_cache_status"';
~~~

In the server block:

~~~nginx
access_log /var/log/nginx/upstream-choice.log upstream_choice;
~~~

- `$upstream_addr`: backend address(es) contacted; may list multiple on retries.
- `$upstream_status`: upstream response status codes if available, possibly reflecting multiple attempts.
- `$upstream_connect_time`: upstream connection setup time, useful for spotting connect timeouts.
- `$upstream_response_time`: upstream response duration within request context, not purely business execution time.
- `$upstream_cache_status`: separates HIT/BYPASS/MISS when proxy caching is active.

Do not log tokens, cookies, or sensitive fields uncontrolled in access logs; query strings can carry secrets too. Correlate timings and attempt counts with the error log during troubleshooting.

## 16. Verified rollout and rollback workflow

Treat a `backup`/`down` change as a routing change capable of affecting service availability.

~~~mermaid
flowchart TD
    A["Identify primary/backup and C's capacity"] --> B["Backup / review config"]
    B --> C["Mark A down or add C backup"]
    C --> D["nginx -t"]
    D --> E{"Config valid?"}
    E -->|"No"| F["Fix config"]
    F --> D
    E -->|"Yes"| G["Reload right instance"]
    G --> H["curl multiple requests + check upstream logs"]
    H --> I{"Right backend chosen?"}
    I -->|"No"| J["Restore previous config and inspect errors"]
    I -->|"Yes"| K["Monitor 5xx, latency, load, and sessions"]
~~~

**Pre-change checklist:**

1. Inspect app state on A/B/C, distinguishing “genuinely failing server” from “planned `down` server.”
2. Identify remaining primaries after the edit; recalculate expected capacity.
3. Verify C shares the same HTTP contract, data, secrets, and dependency access.
4. Confirm which upstream group `proxy_pass` actually references and which algorithm it uses.
5. Check retry policies, especially for write methods and streaming responses.
6. Run `nginx -t` and reload the right environment.
7. Send requests with accurate `Host`/SNI and URI; verify `$upstream_addr` in logs.
8. Monitor 5xx responses, open connections, backend times, sessions, and per-node health.
9. Keep a verified rollback config and app/data recovery plan ready.

**Never just ping backend C and declare failover ready.** Test the real path: client → Nginx virtual host → upstream selection → C → data/backend dependencies.

## 17. Self-check questions and exercises

**Question 1.** An upstream has primaries A/B and `backup` C. Both A and B are healthy. Does C receive a daily round-robin share of requests?

**Question 2.** When A is marked `down` while B stays healthy, do new requests normally go to B or C?

**Question 3.** When both A and B are `down`, and C is `backup` and healthy, what role does C play?

**Question 4.** Does `down` send a stop command to the application process or block direct connections to that backend?

**Question 5.** Why doesn't a primary returning HTTP 404 mean Nginx should automatically switch to a backup server?

**Question 6.** Does `max_fails=2 fail_timeout=15s` create an active health check pinging the backend every 15 seconds?

**Question 7.** How does `proxy_next_upstream error timeout http_502 http_503;` affect retries and failure counting?

**Question 8.** Why can't `weight=1` replace `backup` when pure standby behavior is required?

**Question 9.** When using `ip_hash`, why is `down` sometimes better than deleting a server from the file?

**Question 10.** You want to add `backup` to an upstream using `ip_hash`. What must you do before deploying?

**Question 11.** After reloading config marking A `down`, users still see streaming traffic on A. Does that prove Nginx is wrongly picking A for new requests?

**Question 12.** Nginx returns HTTP 200 when all primaries are `down`. What must you verify to confirm the backup actually served it?

**Question 13.** When a POST API already wrote data on A before the connection dropped prior to response, what risk does retrying to C carry?

**Question 14.** In the lab with A=18181, B=18182, C=18183, what does `upstream=127.0.0.1:18183` in the log indicate?

**Question 15.** Why can server C be consistently “healthy” at TCP level yet remain an unreliable backup functionally?

### Reference answers

1. **No.** `backup` does not participate in normal load sharing while primaries are available.
2. B remains primary; C does not need to receive requests yet.
3. C becomes the standby target when no eligible primary remains.
4. **No.** `down` only excludes the entry from upstream selection in that config; the backend can keep running independently.
5. 404 can mean a nonexistent resource rather than an unavailable server; retry/failure semantics are governed separately.
6. **No.** These are passive failure thresholds and evaluation/unavailable windows; they do not generate active probes.
7. Nginx can retry under the listed conditions when eligible, and qualifying conditions count as unsuccessful attempts for passive failure tracking.
8. `weight=1` still sends normal traffic to the server; `backup` keeps it in standby.
9. Keeping the entry in the hash structure can reduce client mapping churn during temporary node removal.
10. Check `backup` compatibility restrictions with `ip_hash`, pick an appropriate HA/session design, run `nginx -t`, and test behavior.
11. Not necessarily. Pre-existing open connections can persist during graceful shutdown/draining.
12. Inspect `$upstream_addr` and `$upstream_cache_status`, or backend markers; 200 might come from cache or another handler.
13. Can cause repeated side effects or duplicate data; controlled idempotency/retry policies are needed.
14. Nginx contacted backend C (port 18183) on the logged request; verify status and body to confirm.
15. Because data sync, schemas, secrets, dependencies, capacity, and business readiness are also required.

**Conclusion:** `backup` defines a **standby server when no primary is available**; `down` defines a **server excluded from selection in the active configuration**. Both parameters support safe maintenance and backend outages, yet do not automatically provide active health checks, data consistency, adequate capacity, or zero-downtime migration of long-lived connections. Always verify actual upstream status with requests and logs, combining `max_fails`, `fail_timeout`, `proxy_next_upstream`, and controlled reload/rollback procedures.
