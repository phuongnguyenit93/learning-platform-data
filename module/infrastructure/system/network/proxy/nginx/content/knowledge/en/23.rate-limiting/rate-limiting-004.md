# Understanding rate, burst, delay, and nodelay

## 1. Why Limit Request Rate?

A reverse proxy typically receives traffic from many clients and forwards requests to a set of backends. If a client sends requests too quickly, a coordinated retry wave hits, or a bot creates a large burst, the backend can exhaust its workers, connections, and CPU. As a result, latency spikes, legitimate requests time out, and the service struggles to recover.

Nginx provides the `ngx_http_limit_req_module` module to limit request processing speed by a key, typically the client IP address. The module uses the **leaky bucket** algorithm: each request increases the key's excess; the excess decreases over time at the configured rate. When the excess falls within allowed thresholds, the request is processed immediately, delayed, or rejected depending on configuration.

The four parameters `rate`, `burst`, `delay`, and `nodelay` work together to decide:

- The average processing pace that Nginx aims to maintain.
- How many sudden incoming requests can be accepted beyond that pace.
- How many excess requests may pass through immediately.
- How many excess requests must wait to smooth out traffic.

In the **NETWORK_PROXY_NGINX** module, learners must understand these parameters to protect APIs, login endpoints, search, and backends from traffic spikes. A sound configuration must balance backend protection with the latency perceived by clients.

**Learning Objectives:** After this lesson, learners can declare `limit_req_zone`, attach `limit_req` to a location/server, explain `rate`, `burst`, `delay`, and `nodelay`, predict whether requests are passed/delayed/rejected, enable dry run for observation, and read statuses in the access log.

## 2. Nginx's Leaky Bucket Model

### 2.1. Concept

Picture each key having a bucket holding the amount of excess requests:

- Arriving requests increase the excess.
- Over time, the bucket leaks at the pace defined by `rate`.
- If the excess does not exceed the `burst` threshold, Nginx can accept the request.
- If the excess exceeds the `delay` threshold, Nginx delays the request to smooth the pace.
- If the excess exceeds the `burst` threshold, Nginx rejects the request.

~~~mermaid
flowchart TD
    A["Request arrives"] --> B["Look up state by key"]
    B --> C["Reduce excess by elapsed time"]
    C --> D["Calculate excess after adding new request"]
    D --> E{"excess > burst?"}
    E -->|Yes| R["REJECTED"]
    E -->|No| F{"excess > delay?"}
    F -->|Yes| G["DELAYED"]
    F -->|No| P["PASSED immediately"]
    G --> H["Wait according to rate, then forward"]
    P --> U["Process request"]
    H --> U
~~~

This is a conceptual model. Nginx updates excess over time at millisecond resolution; `burst` and `delay` are fixed thresholds, not counters that reset at the start of every second.

### 2.2. Not a Fixed Window

`rate=10r/s` does not mean Nginx divides time into one-second buckets and allows exactly 10 requests in each bucket. The leaky bucket algorithm tracks excess continuously over time.

Therefore, a client can send a quick group of requests within the `burst` limit, and then must wait or be rejected depending on the policy. When the client stops sending, excess drains down and the capacity to absorb bursts recovers.

### 2.3. State Is Stored per Key

Nginx stores each key's state in the shared memory zone declared by `limit_req_zone`. Workers of the same Nginx instance share this zone, preventing the limit from splitting into separate counters per worker.

If multiple independent Nginx machines are used, each machine has its own memory zone. IP-based limits are then enforced independently on each machine unless a suitable state synchronization or distribution mechanism exists at the deployment layer.

## 3. Declaring Rate and Key with limit_req_zone

### 3.1. Basic Configuration

`limit_req_zone` is declared in the `http` context:

~~~nginx
http {
    limit_req_zone $binary_remote_addr
        zone=per_ip:20m
        rate=10r/s;
}
~~~

| Component | Meaning |
| --- | --- |
| `$binary_remote_addr` | Key identifying the client by IP address in binary form |
| `zone=per_ip:20m` | Shared memory zone named `per_ip`, 20 MB in size |
| `rate=10r/s` | Target processing rate of 10 requests/second per key |

With this configuration, each IP address has its own state. Multiple requests from the same IP consume the same quota, even when targeting different URIs sharing the zone.

### 3.2. Rate Units

Rate is declared in requests/second (`r/s`) or requests/minute (`r/m`):

~~~nginx
limit_req_zone $binary_remote_addr zone=fast:10m rate=10r/s;
limit_req_zone $binary_remote_addr zone=slow:10m rate=30r/m;
~~~

`30r/m` equals an average of 0.5 requests/second. Use `r/m` when you need to express a rate slower than one request per second.

Rate is the pace at which excess drains and requests are throttled, not a guarantee of backend latency or throughput. The backend may still process slower than the rate if CPU, database, or dependencies are bottlenecked.

### 3.3. Why Is binary_remote_addr Commonly Used?

`$binary_remote_addr` stores IPv4 addresses in 4 bytes and IPv6 addresses in 16 bytes. Using binary form saves memory compared to the string representation.

Each key also requires state metadata in shared memory. Therefore, zone size must be calculated based on the number of active clients/keys, not just the request rate.

### 3.4. Empty Keys

Requests with an empty key value are not accounted for in the zone. This can be used intentionally to bypass limits for a group of requests, but you must ensure empty keys occur only in authorized cases.

Do not use a client-supplied header as a trusted identity if that header can be spoofed. If rate limiting by API key or user ID, the key value must be authenticated/normalized at a trusted layer before Nginx uses it.

## 4. Meaning of rate

`rate` specifies the pace at which excess is drained and requests are throttled per key.

Example:

~~~nginx
limit_req_zone $binary_remote_addr zone=api:20m rate=5r/s;
~~~

For each IP, Nginx targets an average processing rate of 5 requests/second. If requests arrive steadily at this rate, they are normally processed without significant delay. If requests arrive faster, excess accumulates; `burst` and `delay` decide how that excess is handled.

### 4.1. Low Rate and High Rate

| Rate | Common Use Case | Considerations |
| --- | --- | --- |
| `1r/s` | Login, OTP sending, sensitive actions | Legitimate users may act several times quickly; need small burst and clear responses |
| `5r/s` | Typical API with moderate processing cost | Need to review request mix and number of users sharing NAT |
| `30r/m` | Rarely called endpoints | Must consider retries and client wait times |
| `100r/s` | Lightweight read APIs or static assets via proxy | Must be grounded in measured backend capacity |

These are illustrative examples only, not production defaults. Appropriate rates must come from backend load, legitimate usage, user distribution, and SLAs.

### 4.2. Per-IP Is Not Equal to Per-User

Many users may share one public IP via NAT, corporate networks, or mobile carriers. A per-IP limit that is too low can cause legitimate users to impact one another.

Conversely, a client can change IPs or distribute requests across many IPs to evade limits. For authenticated APIs, you may need to combine IP-based limits with authenticated-identity limits.

## 5. Meaning of burst

`burst` defines the maximum number of excess requests Nginx accepts above the `rate` pace in the current bucket state.

Example:

~~~nginx
limit_req_zone $binary_remote_addr zone=api:20m rate=5r/s;

server {
    location /api/ {
        limit_req zone=api burst=10;
    }
}
~~~

`rate=5r/s` sets a throttling pace of 5 requests/second. `burst=10` allows up to 10 excess requests to be held in the bucket state. These excess requests can be delayed to be processed at the configured pace. When excess exceeds `burst`, new requests are rejected.

### 5.1. Burst Is Not a Time-Window Quota

`burst=10` does not mean a client always gets an extra 10 requests every second. Burst is the bucket's excess capacity, released gradually according to the rate as time passes.

If a client just exhausted the burst, sending additional requests immediately may be rejected. If the client waits long enough for excess to drain, burst capacity gradually recovers.

### 5.2. Large and Small Bursts

| Configuration | Impact |
| --- | --- |
| Small burst | Blocks bursts quickly, protects the backend more tightly, but risks rejecting sudden legitimate traffic spikes |
| Large burst | Absorbs traffic surges better, but can create many waiting requests and increase latency |

A large burst does not increase the backend's sustained processing capacity. It only absorbs short-term fluctuations. If traffic exceeds the rate over a long period, the queue still fills up and new requests are rejected.

## 6. Meaning of delay

`delay` sets a soft threshold inside `burst`: the maximum number of excess requests processed immediately before Nginx starts delaying requests.

Example:

~~~nginx
limit_req_zone $binary_remote_addr zone=api:20m rate=5r/s;

location /api/ {
    limit_req zone=api burst=20 delay=5;
}
~~~

In this example, the throttling pace is 5 requests/second per key. Up to the first 5 excess requests are processed immediately. Subsequent excess requests are still accepted if they have not exceeded `burst`, but are delayed to smooth traffic. When excess exceeds 20, new requests are rejected.

### 6.1. Default Delay

If `burst` is declared without specifying `delay` or `nodelay`, the default delay value is 0. This means all excess requests are delayed; no portion of excess gets priority to pass immediately.

~~~nginx
limit_req zone=api burst=20;
~~~

In the configuration above, Nginx allows up to 20 excess requests in the bucket but delays them according to the rate. If a client sends too fast, requests wait longer; if excess exceeds burst, requests are rejected.

### 6.2. Delay Increases with Excess

When excess exceeds the `delay` threshold without exceeding `burst`, the delay time grows with the portion of excess above the delay threshold and inversely with the rate.

\[
\text{delay time} \approx
\frac{\text{excess} - \text{delay threshold}}{\text{rate}}
\]

This is a conceptual explanation; Nginx calculates time using internal units and millisecond resolution. The further a request exceeds the delay threshold, the longer the wait time.

### 6.3. When Should delay Be Used?

`delay` fits when the backend needs smoother traffic yet you still want to accept part of a short burst without making the client wait. For example, an API can serve the first few requests of a burst quickly, then throttle the rest.

Do not set a large delay if clients have short timeouts or requests lose value after waiting. For time-sensitive endpoints, rejecting early with 429 can be more predictable than holding requests for a long time.

## 7. Meaning of nodelay

`nodelay` allows all excess requests within the `burst` limit to be processed immediately without waiting for the rate pace. Nginx still records the excess in the bucket; therefore, used burst slots are not freed instantaneously but drain gradually according to the rate.

~~~nginx
limit_req_zone $binary_remote_addr zone=api:20m rate=5r/s;

location /api/ {
    limit_req zone=api burst=20 nodelay;
}
~~~

With `burst=20 nodelay`, a client can push up to 20 excess requests through immediately while slots remain. If the client keeps sending when the bucket is full, new requests are rejected. Used slots drain gradually at 5 requests/second.

### 7.1. Nodelay Does Not Disable the Rate Limit

`nodelay` does not mean turning off rate limiting. It only removes the wait time for excess requests within the burst range. The excess state is still tracked, and subsequent requests can be rejected until the bucket leaks enough to free capacity.

### 7.2. Nodelay Can Create Spikes to the Backend

Because excess requests are forwarded immediately, the backend may receive a large group of requests in a very short time. This helps if the backend has enough capacity for the burst, but is dangerous if the backend can only handle a steady pace.

Do not use a large burst with `nodelay` merely to hide latency from clients. Verify whether the backend has enough concurrency, connections, and CPU to handle the entire burst simultaneously.

### 7.3. Nodelay and Delay Are Two Different Choices

| Configuration | Excess Requests Within Threshold | Behavior |
| --- | --- | --- |
| `burst=10` | Up to 10 | All excess requests are delayed according to rate |
| `burst=10 delay=3` | Up to 10 | First 3 excess requests pass immediately; subsequent excess is delayed |
| `burst=10 nodelay` | Up to 10 | All excess requests pass immediately |
| `burst=0` or burst omitted | No excess capacity | Requests exceeding rate are rejected |

`nodelay` is equivalent to setting the delay threshold equal to burst: every accepted excess request avoids waiting.

## 8. Comparing with a Scenario

Suppose a client sends 12 requests almost simultaneously. The zone has `rate=5r/s`, `burst=10`. Ignore prior requests and assume an initially empty bucket.

| Policy | First 5 Excess Requests | Next 5 Excess Requests | 11th Excess Request Onward |
| --- | --- | --- | --- |
| Neither `delay` nor `nodelay` specified | Accepted but delayed | Accepted but delayed | Rejected upon exceeding burst |
| `delay=5` | Pass immediately | Delayed | Rejected upon exceeding burst |
| `nodelay` | Pass immediately | Pass immediately | Rejected upon exceeding burst |

In this example, the first request is not an excess request; the next 10 requests fit inside the burst; the 12th request exceeds burst capacity and is rejected. The table only illustrates starting from an empty bucket. If the key already has excess from prior traffic, fewer requests can be accepted right away.

### 8.1. Choosing Policy by Endpoint Type

| Endpoint | Selection Direction | Reason |
| --- | --- | --- |
| Login/OTP | Low rate, small burst; consider delay or early reject | Curb brute force and rapid retries |
| Cacheable read APIs | Rate per IP/user, moderate burst | Absorb UI interactions firing multiple API calls |
| Write APIs | Tight rate, clear reject response | Protect transactions and backend |
| Webhooks | Rate per verified partner/key | One partner does not consume all capacity |
| Internal batch endpoints | Separate zone and job-sized burst | Prevent batches from impacting user traffic |

No single configuration is optimal for every endpoint. Separate zones by protection goal and user group.

## 9. Multi-Tier Limit Configuration

An API may need per-IP limits alongside a total virtual host rate limit. Two independent zones help protect both an individual client and the overall backend.

~~~nginx
http {
    limit_req_zone $binary_remote_addr
        zone=per_ip:20m
        rate=10r/s;

    limit_req_zone $server_name
        zone=per_vhost:10m
        rate=1000r/s;

    log_format rate_limit
        '$time_iso8601 remote=$remote_addr '
        'request="$request" status=$status '
        'limit_req=$limit_req_status '
        'request_time=$request_time';

    server {
        listen 80;
        server_name app.example.test;

        location /api/ {
            limit_req zone=per_ip burst=20 delay=5;
            limit_req zone=per_vhost burst=100 nodelay;
            limit_req_status 429;
            limit_req_log_level notice;

            access_log /var/log/nginx/rate-limit.log rate_limit;
            proxy_pass http://app_backend;
        }
    }
}
~~~

In this example:

- `per_ip` limits each IP at 10 requests/second, allowing the first 5 excess requests to pass immediately and throttling the remaining excess within burst 20.
- `per_vhost` applies an aggregate limit for the server name at 1000 requests/second; burst 100 is forwarded immediately if slots remain.
- Requests may have to satisfy both zones. If either zone rejects, the request is not forwarded upstream.
- `limit_req_status 429` returns Too Many Requests when Nginx rejects a request due to exceeding a limit.

### 9.1. Multiple limit_req Directives Applied Together

Multiple `limit_req` directives can be declared in the same context. The example above applies per-IP and per-vhost simultaneously. Each zone maintains state and computes excess independently.

Note on inheritance: `limit_req` directives from an outer level are inherited if and only if the current level declares no `limit_req` directives at all. If `server` has one `limit_req` but `location` declares another `limit_req`, the `server`-level configuration is not automatically added on top. Redeclare all zones needed in that location.

### 9.2. Per-Server Limit Is Not the Sum Across Multiple Servers

The `$server_name` key creates state per server name value. Virtual hosts with different names can have separate budgets even if they share a backend. If the goal is an aggregate limit for a group of routes or the entire backend across multiple hosts, choose a key and zone representing the true sharing scope.

### 9.3. HTTP Code on Rejection

By default, the module returns HTTP 503 for rejected requests. For public APIs, you can set `limit_req_status 429` to clearly indicate the client sent too many requests.

Nginx does not automatically add a `Retry-After` header based on bucket recovery time. If the API needs to advise retry timing, design the response at the application layer or use an appropriate verified mechanism.

## 10. Real Client Address When Nginx Sits Behind a Load Balancer

If Nginx receives traffic from a load balancer, `$remote_addr` may be the load balancer's address rather than the final client's address. Using `$binary_remote_addr` directly in this case can collapse many users into the same key and make them share a single quota.

You can configure the Real IP module so Nginx accepts the client address from a header sent by a trusted proxy:

~~~nginx
http {
    set_real_ip_from 10.0.10.0/24;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    limit_req_zone $binary_remote_addr
        zone=per_real_ip:20m
        rate=10r/s;
}
~~~

`set_real_ip_from` must list the exact address ranges of trusted load balancers/proxies. Trust the forwarded header only when requests come from those proxies. Never set the trusted range to `0.0.0.0/0` or `::/0`, because clients can spoof addresses in the header.

`real_ip_recursive on` helps find the appropriate client address in a forwarded chain when intermediate proxies are declared as trusted. You must design a consistent proxy chain and header handling; otherwise, Nginx may pick the wrong address or mistakenly merge users.

### 10.1. Verifying the Address Used as Key

In staging, log `$remote_addr`, `$realip_remote_addr`, and `$binary_remote_addr` (if inspection is needed) to verify Nginx sees the right client. Do not write the entire forwarded chain to public logs if headers may contain sensitive information.

If Nginx accepts direct connections from clients, you do not need Real IP just to enable per-IP rate limiting. In that case `$remote_addr` is already the TCP peer Nginx sees.

## 11. Shared Memory Zone Capacity

`limit_req_zone` creates shared memory to store key states. Zone size must accommodate the number of active clients/keys during real traffic windows.

On 64-bit systems, Nginx documentation estimates one state occupies about 128 bytes; a 1 MB zone can hold roughly 8,000 states. This is an estimate, as it depends on internal structures and allocation overhead.

Example:

~~~nginx
limit_req_zone $binary_remote_addr
    zone=per_ip:20m
    rate=10r/s;
~~~

A 20 MB zone has a theoretical capacity of around 160,000 keys under that estimate, but you should reserve headroom for overhead and client count fluctuations.

### 11.1. When the Zone Runs Out of Space

When a zone has no space left, Nginx can evict the least recently used state. If a new state still cannot be allocated after reclamation, the request may be terminated with an error.

This can cause unexpected errors when a large number of new IPs/keys appear, such as distributed bots or clients constantly rotating IPs. Monitor error logs and estimated key counts to adjust zone size.

### 11.2. Do Not Create Excessively High-Cardinality Keys

If a key includes the full URI, query string, request ID, or a per-request changing header, each request can create a new state. This quickly exhausts the zone and defeats per-user limiting.

Choose stable keys with appropriate cardinality, such as IP address, authenticated user ID, or verified API key. Avoid putting raw tokens or secrets in keys.

## 12. Dry Run Before Enabling Enforcement

When unsure about appropriate rate/burst values, you can enable `limit_req_dry_run on` to observe impact before actually delaying or rejecting requests:

~~~nginx
http {
    limit_req_zone $binary_remote_addr
        zone=api:20m
        rate=10r/s;

    limit_req_dry_run on;

    log_format rate_observe
        '$remote_addr "$request" status=$status '
        'limit_req=$limit_req_status '
        'request_time=$request_time';

    server {
        location /api/ {
            limit_req zone=api burst=20 delay=5;
            access_log /var/log/nginx/rate-observe.log rate_observe;
            proxy_pass http://app_backend;
        }
    }
}
~~~

In dry run, Nginx still calculates and records excess in the shared zone as usual, but does not actually throttle processing speed: requests are neither delayed nor rejected by `limit_req`. This lets you estimate how many requests will be affected when switching to enforcement.

### 12.1. Values of limit_req_status

The `$limit_req_status` variable reflects the module's outcome:

| Value | Meaning |
| --- | --- |
| `PASSED` | Request stayed within limits and was processed normally |
| `DELAYED` | Request was accepted but delayed |
| `REJECTED` | Request was rejected for exceeding burst |
| `DELAYED_DRY_RUN` | With enforcement on, request would be delayed; currently only recorded in dry run |
| `REJECTED_DRY_RUN` | With enforcement on, request would be rejected; currently only recorded in dry run |

This variable was added in Nginx 1.17.6. If an older Nginx version does not support the variable, you can still use existing logs/error logs, though you lose this direct classification.

### 12.2. Transitioning from Dry Run to Enforcement

During observation:

1. Log `$limit_req_status` and group by route/appropriately anonymized key.
2. Measure `DELAYED_DRY_RUN` and `REJECTED_DRY_RUN` ratios per endpoint.
3. Cross-reference with latency, error rate, retries, and backend load.
4. Tune rate, burst, and delay to reduce impact on legitimate users.
5. Switch `limit_req_dry_run off` only when thresholds are ready and a rollback plan exists.

Dry run does not protect the backend from bursts during observation because requests are still forwarded normally. Do not keep dry run on long-term while the backend is overloaded.

## 13. Logging and Responses When Limited

### 13.1. Log Level

`limit_req_log_level` controls the log level when requests are delayed or rejected. The default is `error`. Logs for delayed requests are recorded one level lower than rejection logs; for example, setting `notice` logs delays at `info`.

~~~nginx
limit_req_log_level notice;
limit_req_status 429;
~~~

Do not enable overly verbose logging under heavy traffic if the logging system lacks capacity. A bot sending thousands of requests can generate massive log volume, increasing I/O and obscuring critical errors.

### 13.2. HTTP 429

`429 Too Many Requests` is the appropriate response code for APIs when clients exceed the allowed rate. The module's default code is 503, so configure `limit_req_status 429` if you want to return 429.

Nginx does not automatically calculate and add `Retry-After` per rejected request. If clients need to know when to retry, the API can return this header from the application or use a clearly designed retry policy.

### 13.3. Preventing Simultaneous Client Retries

If many clients receive 429 at once and retry immediately, the system can suffer a new burst. Clients should use exponential backoff and jitter; the server should provide retry guidance aligned with API semantics.

For write requests, clients need idempotency keys or deduplication mechanisms before retrying automatically.

## 14. Request Limits Differ from Connection and Bandwidth Limits

`limit_req` throttles request processing speed per key. It does not directly limit transmitted bytes or concurrent connections.

| Mechanism | Controls | Example Goal |
| --- | --- | --- |
| `limit_req` | Request rate per key | Each IP does not exceed requests/second |
| `limit_conn` | Concurrent connections per key | One IP does not hold too many connections at once |
| `limit_rate` | Response transfer rate to client | Cap download speed |

A client can send few requests yet hold many open connections; that case requires `limit_conn`. A client can send at a low request rate yet download large files; that case requires `limit_rate`. Modules can be combined, but calculate carefully to avoid overlapping limits harming legitimate users.

Nginx rate limiting also does not replace DDoS protection at CDNs, firewalls, load balancers, or upstream networks. If traffic saturates the link before reaching Nginx, the HTTP module cannot recover occupied bandwidth.

## 15. Distributed Limiting Across Multiple Nginx Instances

Shared memory zones are shared among workers of the same Nginx instance. If there are multiple independent instances behind a load balancer, each instance has its own state; the same client may be counted on different nodes.

For example, if an IP is distributed evenly across 4 nodes and each node allows 10r/s, the total observed rate can be higher than 10r/s because each node applies its own local quota. This is not a cluster-wide quota.

With NGINX Plus, zone synchronization can sync zone state between instances in supported configurations. Zone synchronization is a commercial capability; do not assume the `sync` parameter is available in every Nginx Open Source build.

If you need accurate cluster-wide limits by account or API key, place the rate limiter in an API gateway/service using a shared state store, or ensure requests for a key are consistently routed to the same node. Evaluate synchronization latency, network partitions, and node failure behavior.

Do not multiply the number of nodes by the rate and treat it as a cluster-wide quota if the goal is a global limit. Clearly define whether the limit is per-IP per-node, cluster-wide per-IP, per-user, or per-tenant.

## 16. Nginx Versions and Compatibility

Directives and variables were added across several versions:

| Feature | Introduced Version |
| --- | --- |
| `ngx_http_limit_req_module` | 0.7.21 |
| `limit_req_log_level` | 0.8.18 |
| `limit_req_status` | 1.3.15 |
| `delay=` parameter | 1.15.7 |
| `limit_req_dry_run` | 1.17.1 |
| `$limit_req_status` variable | 1.17.6 |

Before using `delay=`, dry run, or the status variable, check the Nginx version:

~~~bash
nginx -v
nginx -V
nginx -t
~~~

`nginx -V` displays build arguments. If configuring Real IP as discussed earlier, confirm the binary includes `ngx_http_realip_module`; this module must be built with `--with-http_realip_module`.

Do not put new directives into production configs before confirming the running binary supports them. In environments running multiple Nginx versions, verify each node so one node does not fail to reload while others accept the new config.

## 17. Diagnosing When Rate Limiting Does Not Behave as Expected

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Multiple users are limited together | Nginx sees the load balancer's IP | Inspect Real IP and trusted proxies |
| Client sends very fast yet is not limited | Empty key, location lacks limit_req, or dry run is enabled | Inspect key, context, and `limit_req_dry_run` |
| Requests are delayed too long | Low rate, large burst, and default delay=0 | Review delay/burst and client latency |
| Backend receives large spikes despite rate limit | Using `nodelay` with large burst | Check concurrency and `nodelay` policy |
| Legitimate requests get 429 | Per-IP rate too low or many users behind NAT | Analyze traffic per IP/user and tune zone |
| Rate limits differ across nodes | Each instance has its own shared zone | Check traffic distribution and sync architecture |
| Zone frequently runs out of space | Key cardinality too high or zone too small | Inspect keys and error logs |
| Status missing from access log | Version lacks variable support or `log_format` omits it | Check version and format |

### 17.1. Order of Inspection

1. Confirm requests hit the right `server`/`location` containing the `limit_req` directive.
2. Confirm `limit_req_zone` is declared in the `http` context and the zone name matches.
3. Verify the actual key value, especially when load balancers or Real IP are involved.
4. Check whether `limit_req_dry_run` is enabled.
5. Read `$limit_req_status` and error logs to distinguish pass, delay, and reject.
6. Check inheritance: a directive in `location` can override `limit_req` inherited from `server`.
7. Check whether the shared zone has enough memory and keys have reasonable cardinality.
8. If running multiple Nginx instances, determine whether limits apply locally or cluster-wide.

Do not immediately raise the rate upon seeing 429s. First identify whether those requests came from an overly fast client, multiple users behind NAT, a wrong client address, or an unsuitable key configuration.

## 18. Hands-On Lab

### 18.1. Rate Limit Configuration for Test Endpoints

~~~nginx
http {
    limit_req_zone $binary_remote_addr
        zone=lab_per_ip:10m
        rate=2r/s;

    limit_req_status 429;

    log_format lab_rate
        '$remote_addr "$request" status=$status '
        'limit_req=$limit_req_status '
        'request_time=$request_time';

    server {
        listen 8080;
        server_name localhost;

        access_log /var/log/nginx/lab-rate.log lab_rate;

        location /fast/ {
            limit_req zone=lab_per_ip burst=4;
            return 200 "accepted\n";
        }

        location /smooth/ {
            limit_req zone=lab_per_ip burst=4 delay=1;
            return 200 "accepted\n";
        }

        location /instant/ {
            limit_req zone=lab_per_ip burst=4 nodelay;
            return 200 "accepted\n";
        }
    }
}
~~~

This is an illustrative configuration for a standalone lab instance. All three locations share a zone so the same IP shares state; when comparing, wait for excess to drain near 0 between test runs or use separate zones/keys to isolate results.

### 18.2. Sending Rapid Requests

~~~bash
seq 1 10 | xargs -P 10 -I {} \
    curl -sS -o /dev/null -w '%{http_code} %{time_total}\n' \
    http://127.0.0.1:8080/fast/
~~~

The command sends 10 concurrent requests to make the burst behavior clear. You may need GNU xargs or an equivalent load tool on other operating systems.

Observations:

- Requests processed immediately typically have low duration.
- Delayed requests have higher total time.
- Requests exceeding burst receive HTTP 429 as configured.

### 18.3. Comparing delay and nodelay

Send the same batch of requests to `/smooth/` and `/instant/` after waiting for prior state to drain. Compare client latency and how many requests the backend receives in a short span.

`delay` smooths outgoing traffic but increases wait time for excess requests. `nodelay` lets bursts pass faster but can send spikes to the backend. Record both latency and concurrency; do not evaluate solely by successful request count.

### 18.4. Testing Dry Run

Enable `limit_req_dry_run on`, resend the same workload, and inspect `$limit_req_status` in the access log. Requests that would be delayed/rejected under enforcement appear with dry-run statuses, yet clients still receive normal responses.

After the lab, turn off dry run and restore the test configuration. Never run burst tests against production services.

## 19. Scenario Exercises and Solutions

### Exercise 1 — Rate and Burst

A zone declares `rate=5r/s` and a location declares `burst=10`. Does burst mean the client can send 10 extra requests every second?

**Answer:** No. Burst is the bucket's excess capacity, drained gradually at the rate. It is not a fixed quota per one-second window.

### Exercise 2 — Burst Without nodelay

With `burst=20` and neither `delay` nor `nodelay`, how are excess requests handled?

**Answer:** Default delay is 0, so accepted excess requests are delayed to smooth traffic. When excess exceeds 20, new requests are rejected.

### Exercise 3 — Delay of 5

With `burst=20 delay=5`, what happens when a key has excess above 5 but not exceeding 20?

**Answer:** Requests are accepted but delayed. Up to the first 5 excess requests can pass immediately; excess beyond the delay threshold is throttled.

### Exercise 4 — Nodelay

With `burst=10 nodelay`, a client sends a burst of 10 excess requests nearly simultaneously.

**Answer:** Requests within the burst are forwarded immediately. Nginx still records excess; slots are not freed right away and instead drain gradually at the rate. Subsequent requests may be rejected if the bucket remains full.

### Exercise 5 — Multiple Users Hit 429 Together

Nginx sits behind a load balancer and uses `$binary_remote_addr` as the key. Multiple users are limited together.

**Answer:** Nginx may be seeing the load balancer's address. Configure Real IP with the trusted proxy list, verify client addresses, and never trust forwarded headers from arbitrary sources.

### Exercise 6 — Why Does Dry Run Still Show Reject Status?

Logs show `REJECTED_DRY_RUN` yet clients still receive HTTP 200.

**Answer:** Dry run still computes excess and records the hypothetical outcome, without actually rejecting requests. This is a signal for evaluation before enabling enforcement.

### Exercise 7 — Two Nginx Nodes Yield Double the Rate Limit

A client is distributed across two independent Nginx instances; each node is configured at 10r/s.

**Answer:** Each node has its own shared zone, so the quota is local. The client can achieve a total rate higher than 10r/s when traffic crosses multiple nodes. Supported zone synchronization, consistent routing, or a distributed rate limiter is required if a cluster-wide quota is needed.

### Exercise 8 — Rate Limiting Does Not Block Concurrent Connections

A client sends few requests but opens hundreds of simultaneous connections.

**Answer:** `limit_req` limits request rate, not concurrent connections. Consider `limit_conn` and other resource limits.

## 20. Deployment Checklist

- [ ] Identify endpoints to protect and measured backend capacity.
- [ ] Choose a stable, trustworthy key matching the limit scope.
- [ ] Use `$binary_remote_addr` when limiting by IP.
- [ ] If behind a load balancer, trust forwarded headers only from verified trusted proxies.
- [ ] Declare `limit_req_zone` in the `http` context with adequate shared memory.
- [ ] Choose `rate` according to legitimate traffic and SLAs.
- [ ] Choose `burst` to absorb short-term fluctuations.
- [ ] Choose `delay` or `nodelay` based on the backend's ability to handle bursts.
- [ ] Check whether delayed excess requests could exceed client timeouts.
- [ ] Apply multiple zones when both per-IP and aggregate vhost limits are needed.
- [ ] Verify `limit_req` inheritance rules across `http`/`server`/`location`.
- [ ] Set `limit_req_status 429` if APIs should return Too Many Requests.
- [ ] Log `$limit_req_status` and track pass/delay/reject ratios.
- [ ] Use dry run to evaluate before enabling enforcement.
- [ ] Monitor zone capacity and key count.
- [ ] Determine whether limits apply per-node or cluster-wide.
- [ ] Combine `limit_req` with `limit_conn`/`limit_rate` when distinct controls are needed.
- [ ] Design retries with backoff, jitter, and idempotency for write requests.
- [ ] Benchmark in staging with stop thresholds and a rollback plan.

## 21. Conclusion

`rate` defines the throttling pace per key; `burst` is the acceptable excess capacity; `delay` splits the burst into an immediately processed portion and a waiting portion; `nodelay` lets all excess requests within the burst pass immediately while retaining excess state to limit subsequent requests.

Do not treat `burst` as a per-second quota or `nodelay` as disabling rate limiting. Both operate on leaky bucket state and must be chosen according to actual backend capacity. For APIs, observe status via dry run and access logs before enforcing, verify the true client IP when intermediate proxies exist, and clearly establish whether limits take effect per node or cluster-wide.

## 22. References

- [Nginx — Module ngx_http_limit_req_module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html): `limit_req_zone`, `rate`, `burst`, `delay`, `nodelay`, dry run, status, and the `limit_req_status` variable.
- [Nginx — Rate Limiting with NGINX](https://blog.nginx.org/blog/rate-limiting-nginx): practical examples of `burst` and `nodelay`.
- [Nginx — Real IP module](https://nginx.org/en/docs/http/ngx_http_realip_module.html): determining client address behind proxies/load balancers.
- [Nginx — Module ngx_http_limit_conn_module](https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html): limiting concurrent connections.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): semantics of HTTP 429 Too Many Requests.
