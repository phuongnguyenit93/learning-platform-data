# 429 or 503 Errors Originating from Rate-Limiting Policies

## 1. Understanding the True Origin of 429 and 503

In the **Troubleshooting** chapter of the **NETWORK_PROXY_NGINX** module, learners practice configuring Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS. The module scope also extends to caching, WebSocket, gRPC, access control, rate limiting, logging, and error diagnostics in front of backends.

When Nginx returns HTTP 429 or 503, one possible cause is a rate-limiting policy. However, these two statuses can also come from the application, upstream, another gateway, or host resource exhaustion. Never look only at the client status and conclude Nginx rate-limited the request.

Two HTTP modules are commonly used to limit requests:

- `ngx_http_limit_req_module` limits request processing rate per key, typically client IP.
- `ngx_http_limit_conn_module` limits the number of concurrently processed requests per key.

Both modules default to returning 503 when rejecting requests. A custom status can be configured via `limit_req_status` and `limit_conn_status`, commonly set to 429 for per-client rate policies.

| Status | Meaning in Limiting Context | Example |
| --- | --- | --- |
| 429 Too Many Requests | Client exceeded request or concurrency limit per policy | Exceeded quota by IP, user, or API key |
| 503 Service Unavailable | Service temporarily unable to handle requests or protecting overall capacity | Server-wide load cap, overloaded upstream, or maintenance |

`429` is defined in RFC 6585 for when a client sends too many requests in a given amount of time. Responses may include `Retry-After` to guide when to retry. Nginx does not automatically compute retry intervals tailored to application quotas; if this header is required, define the policy and configure the response accordingly.

`503` does not necessarily mean the backend is dead. Nginx can also return 503 because `limit_req` or `limit_conn` is using its default status, because a shared zone cannot allocate new state, or due to other configurations. Identify which component generated the response.

After this lesson, you will be able to:

1. Distinguish request rate limiting from concurrent request limiting.
2. Explain leaky bucket, burst, delay, and nodelay.
3. Understand what units `limit_conn` counts.
4. Configure shared memory zones and choose suitable keys.
5. Distinguish the default 503 status from a custom 429 status.
6. Enable dry-run mode to observe before blocking traffic.
7. Use error logs, access logs, and limiter status variables to pinpoint the source of 429/503.
8. Distinguish Nginx-rejected responses from upstream responses.
9. Inspect the effects of proxies, IPv4/IPv6, HTTP/2, and multiple Nginx replicas.
10. Reproduce and troubleshoot rate-limit issues in a lab with a slow backend.

## 2. Two Different Limiting Mechanisms

### 2.1. limit_req: Limiting Request Rate

`limit_req` controls the average processing rate of requests per key. The module uses the leaky bucket algorithm: requests arriving too fast can be delayed to pace them at the configured rate; when excess exceeds burst capacity, requests are rejected.

Example:

```nginx
http {
    limit_req_zone $binary_remote_addr zone=per_ip_rate:10m rate=5r/s;

    server {
        location /api/ {
            limit_req zone=per_ip_rate burst=10;
            proxy_pass http://api_backend;
        }
    }
}
```

In this example:

- `$binary_remote_addr` is the key, typically representing the client address.
- `zone=per_ip_rate:10m` creates a shared memory zone named `per_ip_rate` with 10 MB capacity.
- `rate=5r/s` sets an average rate of 5 requests per second per key.
- `burst=10` allows up to 10 requests exceeding the instantaneous rate to be held in the burst queue.
- If the excess exceeds burst capacity, Nginx rejects the request.

A rate of `5r/s` does not mean exactly 5 requests are accepted per wall-clock second. It is an average rate enforced via the leaky bucket mechanism. Burst allows brief traffic spikes without immediately rejecting every request.

### 2.2. burst and Queuing

Without `burst`, requests exceeding the rate are rejected immediately. When `burst` is declared, Nginx can delay excess requests to smooth them into the allowed processing pace.

Example:

```nginx
limit_req zone=per_ip_rate burst=10;
```

By default, excess requests are delayed. When the queue is full, new requests are rejected.

```text
Requests arrive fast
      |
      v
Leaky bucket per key
      |
      +-- Within allowed pace --> process immediately
      |
      +-- Exceeds pace, burst available --> queue to be processed
      |
      +-- Exceeds burst capacity --> reject
```

Burst does not raise the long-term average rate. It only absorbs short traffic spikes.

### 2.3. nodelay and delay

`nodelay` allows requests within the burst to be forwarded immediately instead of waiting sequentially at the configured rate:

```nginx
limit_req zone=per_ip_rate burst=10 nodelay;
```

Nginx still tracks the consumed burst slots. Subsequent requests remain subject to the limit; `nodelay` does not disable rate limiting or allow unlimited traffic.

The `delay=number` parameter (available since Nginx 1.15.7) sets the threshold above which excess requests begin to be delayed. By default this threshold is `0`, meaning all excess requests are delayed unless `nodelay` is used.

| Configuration | Behavior |
| --- | --- |
| No burst | Requests exceeding rate are rejected |
| `burst=10` | Allows up to 10 excess requests in the waiting queue |
| `burst=10 nodelay` | Requests within burst are forwarded immediately |
| `burst=10 delay=5` | Excess within delay threshold is forwarded immediately; excess beyond threshold is delayed |
| Exceeds burst capacity | Request is rejected with configured status |

Choose `delay` according to the API's latency budget. Large queues can slow requests enough to trigger client timeouts even before Nginx returns 429/503.

### 2.4. limit_conn: Limiting Concurrent Processing Requests

`limit_conn` limits the number of requests currently being processed per key:

```nginx
http {
    limit_conn_zone $binary_remote_addr zone=per_ip_conn:10m;

    server {
        location /downloads/ {
            limit_conn per_ip_conn 4;
            proxy_pass http://download_backend;
        }
    }
}
```

In the HTTP module, not every socket is counted. A connection is only counted when it has a request actively being processed by the server and Nginx has finished reading the entire request header.

Therefore:

- Idle keep-alive sockets are not counted as actively processing requests.
- Requests running upstream or sending responses are counted for the duration of processing.
- In HTTP/2 and HTTP/3, each concurrent request is counted as a separate connection for this module's purposes.
- `limit_conn` is not a raw TCP socket counter.

This distinction is critical when investigating 503 or 429 on HTTP/2 websites. A single client holding one TCP connection can send many concurrent requests and hit the `limit_conn` limit.

### 2.5. Multiple Limits Can Apply Simultaneously

Nginx can apply multiple `limit_req` or `limit_conn` directives across different keys:

```nginx
http {
    limit_req_zone $binary_remote_addr zone=perip:10m rate=1r/s;
    limit_req_zone $server_name zone=perserver:10m rate=500r/s;

    limit_conn_zone $binary_remote_addr zone=perip_conn:10m;
    limit_conn_zone $server_name zone=perserver_conn:10m;

    server {
        limit_req zone=perip burst=5 nodelay;
        limit_req zone=perserver burst=100;

        limit_conn perip_conn 20;
        limit_conn perserver_conn 1000;
    }
}
```

This configuration illustrates four limiting layers:

- Request rate per IP.
- Overall request rate per virtual host.
- Concurrent requests per IP.
- Overall concurrent requests per virtual host.

If any limit is exceeded, the request can be rejected. Name zones clearly and log enough detail to tell which policy triggered.

Do not confuse `limit_req` with `limit_rate`. `limit_req` limits incoming request rates to Nginx per key. `limit_rate` limits response body transfer speed to a client; it does not limit requests per second and does not replace a rate limiter.

### 2.6. Inheritance Rules

`limit_req` and `limit_conn` directives are inherited from the enclosing configuration level if and only if the current level does not declare a directive of the same type.

For example, if `server` has `limit_req` and a `location` declares another `limit_req`, that `location` does not automatically inherit `limit_req` directives from `server`. All required limits must be redeclared or pulled from a shared include.

This rule can leave a location looking protected when server-level policies are actually overridden. Inspect the merged configuration via `nginx -T` and read the exact location handling requests.

## 3. Choosing Keys and Shared Memory Zones

### 3.1. The Key Determines Who Gets Limited

The key defines which group of requests shares a counter.

| Key | Scope of Limit | When Suitable |
| --- | --- | --- |
| `$binary_remote_addr` | Per IP address | Public APIs without user identity |
| `$server_name` | Per virtual host | Aggregate website cap |
| Authenticated user ID variable | Per user | Authenticated APIs with stable identity variable |
| IP and route combined | Per IP per API group | When endpoints have distinct quotas |

Do not use arbitrary client-sent headers as trusted keys. Clients can rotate values continuously to create new keys, bypass quotas, or exhaust state capacity in the shared zone.

### 3.2. Why Is binary_remote_addr Commonly Used?

`$binary_remote_addr` is the binary representation of the client address:

- IPv4 occupies 4 bytes.
- IPv6 occupies 16 bytes.

It is more compact than string `$remote_addr` and is a common choice for IP-keyed zones.

Example:

```nginx
limit_req_zone $binary_remote_addr zone=per_ip:10m rate=10r/s;
limit_conn_zone $binary_remote_addr zone=per_ip_conn:10m;
```

### 3.3. When Nginx Sits Behind a Reverse Proxy

If Nginx sits behind a load balancer, `$remote_addr` may be the load balancer's IP. Limiting by that IP can apply a single shared bucket to all users traversing that proxy, producing false 429/503 errors by collapsing all clients into one key.

Configure the Real IP module with an explicit list of trusted proxies before using `$binary_remote_addr`:

```nginx
http {
    set_real_ip_from 192.0.2.10;
    set_real_ip_from 2001:db8:100::10;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    limit_req_zone $binary_remote_addr zone=per_client:10m rate=10r/s;
}
```

Declare only CIDRs of genuinely trusted proxies. Never use `set_real_ip_from 0.0.0.0/0` or trust arbitrary sources. Without a trust boundary, clients can spoof XFF to evade rate limits or corrupt logs.

### 3.4. Empty Keys Are Not Counted

If the key evaluates to an empty string, the request is not tracked in the shared zone. This matters when using user IDs or optional headers.

For instance, a user ID variable populated only after authentication: if unauthenticated requests yield an empty variable yet still enter a location limited by that variable, they may bypass counting. Provide a fallback key or separate locations/phases so every request falls into an explicit quota bucket.

Do not use raw tokens as keys. If per-user quotas are needed, use a stable internal identifier after authentication.

### 3.5. Zones Are Shared Memory Within One Nginx Instance

Workers in the same Nginx instance share zone state, so requests hitting different workers still share the same bucket.

However, multiple Nginx replicas on separate machines or containers do not automatically share these counters. If clients distribute requests across replicas, per-IP limits effectively multiply by the replica count. For cluster-wide quotas, use intentional sticky routing or a centralized rate-limiting system at the appropriate tier.

### 3.6. Zone Capacity

Shared memory zones store state per key. An undersized zone may fail to hold enough keys when client counts are high or keys churn rapidly.

With `limit_req_zone`, when the zone fills up, Nginx can evict the least recently used states; if it still cannot allocate new state, the request terminates with an error. With `limit_conn_zone`, if no space remains to record state, subsequent requests can receive errors.

If many clients unexpectedly receive 503 despite staying below quota, check the error log for zone allocation failures and evaluate:

- Concurrent key count.
- Zone size.
- Whether the key has high cardinality or is client-controlled.
- Whether multiple locations/virtual hosts share one zone.
- Whether zones should be split by policy.

Do not blindly enlarge zone size if the root cause is a client-manipulable key.

## 4. Distinguishing 429 and 503 in Nginx Configuration

### 4.1. Default Status

Nginx defaults to returning 503 when `limit_req` rejects a request:

```nginx
limit_req_status 503;
```

Nginx also defaults to returning 503 when `limit_conn` rejects a request:

```nginx
limit_conn_status 503;
```

Hence, a 503 response can be valid limiter behavior rather than backend unavailability.

### 4.2. Choosing 429 for Per-Client Limits

If policy requires signaling clearly that the client sent too many requests, configure:

```nginx
http {
    limit_req_status 429;
    limit_conn_status 429;

    limit_req_zone $binary_remote_addr zone=per_ip:10m rate=5r/s;
    limit_conn_zone $binary_remote_addr zone=per_ip_conn:10m;

    server {
        location /api/ {
            limit_req zone=per_ip burst=10 nodelay;
            limit_conn per_ip_conn 20;

            proxy_pass http://api_backend;
        }
    }
}
```

Upon exceeding either limit, Nginx returns 429. Clients can recognize this as policy throttling and back off or retry per API guidance.

### 4.3. When Should You Keep 503?

503 is more suitable when Nginx protects overall service capacity, such as a virtual-host-wide concurrency cap preventing worker/backend exhaustion. 429 usually fits per-client or per-user quotas.

There is no mandatory mapping between directives and statuses. What matters is API contract consistency:

- 429: client should slow down or wait for quota recovery.
- 503: service is temporarily unable to accept more load or unavailable.
- Upstreams can return 429/503 under their own policies.
- A fronting gateway can also rewrite statuses or generate its own responses.

`limit_req_status` applies to requests rejected by `limit_req` in that context; `limit_conn_status` applies to `limit_conn`. If a single location uses multiple zones of the same type, the status directive cannot pick different codes per zone. To return distinct statuses for different policy groups, split contexts/configs or handle responses at another layer.

### 4.4. Retry-After

RFC 6585 allows 429 responses to include `Retry-After`. This header can be a delay in seconds or an HTTP date.

Nginx does not automatically compute per-key quota recovery times and does not add `Retry-After` simply because `limit_req_status 429` is set. If the API needs this header, define retry intervals per policy and generate responses in the application layer or a custom response config. Do not send a static value if it fails to reflect when the quota actually recovers.

Clients should:
- Respect `Retry-After` if present.
- Use exponential backoff with jitter when no guidance is provided.
- Avoid immediate tight-loop retries after 429 or 503.
- Never retry non-idempotent requests without idempotency mechanisms.

### 4.5. 429 Should Not Be Cached

Per RFC 6585, 429 responses must not be cached. Ensure fronting CDNs/reverse proxies do not mistakenly store and reuse 429 responses. For 503 responses, cache behavior depends on configuration and cache layer semantics; do not assume it matches 429.

## 5. Reading Logs to Identify Which Limiter Triggered

### 5.1. limit_req Error Logs

When rejecting a request, the error log typically contains a message like:

```text
limiting requests, excess: 1.000 by zone "per_ip", client: 198.51.100.25, server: api.example.test, request: "GET /api/items HTTP/1.1", host: "api.example.test"
```

From this log you can identify:

- `limiting requests`: request rate limiter triggered.
- `excess`: amount exceeding bucket state at that moment.
- `zone`: shared memory zone name.
- `client`: client address Nginx used.
- `request` and `host`: limited request.

Exact wording can vary across versions. Key indicators are the phrase `limiting requests` and the zone name.

### 5.2. limit_conn Error Logs

When concurrency is exceeded, the error log typically looks like:

```text
limiting connections by zone "per_ip_conn", client: 198.51.100.25, server: api.example.test, request: "GET /downloads/file.bin HTTP/1.1", host: "api.example.test"
```

The indicator `limiting connections by zone` identifies `limit_conn` as the rejecting mechanism.

### 5.3. Adjusting Log Levels

Both modules log limiting events at the `error` level by default. You can set the log level:

```nginx
http {
    limit_req_log_level warn;
    limit_conn_log_level warn;
}
```

With `limit_req_log_level`, rejected requests log at the chosen level; delayed requests log one level lower. For example, selecting `warn` logs delays at `info`.

Avoid verbose logging over long periods under heavy traffic. An attack or misbehaving client can generate massive log volume, straining disks and log pipelines.

### 5.4. Recording Limiter Status in Access Logs

Since Nginx 1.17.6, these variables are available:

- `$limit_req_status`: `PASSED`, `DELAYED`, `REJECTED`, `DELAYED_DRY_RUN`, or `REJECTED_DRY_RUN`.
- `$limit_conn_status`: `PASSED`, `REJECTED`, or `REJECTED_DRY_RUN`.

Example:

```nginx
http {
    log_format limit_diag escape=json
        '{"time":"$time_iso8601",'
        '"client":"$remote_addr",'
        '"method":"$request_method",'
        '"uri":"$uri",'
        '"status":$status,'
        '"limit_req":"$limit_req_status",'
        '"limit_conn":"$limit_conn_status",'
        '"upstream_status":"$upstream_status",'
        '"upstream_addr":"$upstream_addr",'
        '"request_time":"$request_time"}';

    server {
        access_log /var/log/nginx/limit-access.json limit_diag;
    }
}
```

`$uri` omits the query string, reducing the risk of logging tokens or sensitive data. On Nginx versions older than 1.17.6, these two status variables do not exist; rely on error logs and status/upstream fields for investigation.

### 5.5. Distinguishing Nginx-Blocked Requests from Upstream Errors

Read these fields together:

| `$status` | `$limit_req_status` | `$limit_conn_status` | `$upstream_status` | Common Interpretation |
| --- | --- | --- | --- | --- |
| 429 | `REJECTED` | `PASSED` or unevaluated | `-` | Nginx rejected via `limit_req` configured with status 429 |
| 429 | `PASSED` or unevaluated | `REJECTED` | `-` | Nginx rejected via `limit_conn` configured with status 429 |
| 503 | `REJECTED` | `PASSED` or unevaluated | `-` | Nginx rejected via `limit_req` using default status 503 |
| 503 | `PASSED` or unevaluated | `REJECTED` | `-` | Nginx rejected via `limit_conn` using default status 503 |
| 429 | `PASSED` | `PASSED` | 429 | Upstream returned 429; Nginx limiters did not reject |
| 503 | `PASSED` | `PASSED` | 503 | Upstream returned 503 or an upstream tier returned 503 |
| 503 | `PASSED` | `PASSED` | `-` | Likely Nginx or another module generated 503 before upstream; check error log and config |

`$upstream_status` is usually a hyphen if the request was rejected before proxying upstream. However, if internal redirects, multiple upstream attempts, or multi-tier proxies occur, inspect complete logs and configuration before concluding.

### 5.6. Access Logs and Error Logs Complement Each Other

- Access logs show the final status, client key, zone status, upstream status, and request duration.
- Error logs explain which limiter rejected, which zone, and why.
- Metrics show trends and reject counts over time.
- Application logs reveal whether the upstream itself returned 429/503.

Never rely on a single log source alone.

## 6. Dry-Run Before Enabling Hard Limits

### 6.1. limit_req_dry_run

Since Nginx 1.17.1, `limit_req_dry_run on` lets Nginx compute and record rate-exceeding requests without actually delaying or rejecting them:

```nginx
http {
    limit_req_dry_run on;
}
```

Requests still forward normally; shared zone state is still tracked. When access logs support `$limit_req_status`, you will observe `DELAYED_DRY_RUN` or `REJECTED_DRY_RUN`.

### 6.2. limit_conn_dry_run

Since Nginx 1.17.6, `limit_conn_dry_run on` records concurrency-exceeding requests without actually rejecting them:

```nginx
http {
    limit_conn_dry_run on;
}
```

The `$limit_conn_status` variable will report `REJECTED_DRY_RUN`.

### 6.3. Observation Configuration Before Enforcement

Example:

```nginx
http {
    limit_req_zone $binary_remote_addr zone=per_ip_rate:10m rate=5r/s;
    limit_conn_zone $binary_remote_addr zone=per_ip_conn:10m;

    limit_req_dry_run on;
    limit_conn_dry_run on;

    limit_req_log_level warn;
    limit_conn_log_level warn;

    log_format limit_diag escape=json
        '{"client":"$remote_addr",'
        '"uri":"$uri",'
        '"status":$status,'
        '"limit_req":"$limit_req_status",'
        '"limit_conn":"$limit_conn_status"}';

    server {
        location /api/ {
            limit_req zone=per_ip_rate burst=10 nodelay;
            limit_conn per_ip_conn 20;
            proxy_pass http://api_backend;
        }
    }
}
```

Observe over a period representing both normal and peak traffic:

- Percentage of requests that would be rejected if enforcement were active.
- Which clients hit limits most frequently.
- How many requests are merely valid short bursts.
- Whether the key accidentally collapses multiple users into one bucket.
- Whether zone capacity is sufficient.
- Whether the backend tolerates current concurrency.

### 6.4. Switching to Enforcement

After evaluating and agreeing on quotas, disable dry-run:

```nginx
limit_req_dry_run off;
limit_conn_dry_run off;
```

Validate configuration before reloading:

```bash
nginx -t
nginx -s reload
```

If rollback is required, re-enable dry-run or restore the controlled configuration. Do not use dry-run as protection during severe system overload because requests are still allowed through.

## 7. Step-by-Step 429 or 503 Diagnostic Workflow

### 7.1. Step 1 — Identify Where the Status Was Generated

Collect:

- Status received by the client.
- Response headers and body.
- Nginx access log.
- Nginx error log.
- Upstream status and upstream address.
- Request ID to correlate across tiers.

If `$limit_req_status` is `REJECTED` or `$limit_conn_status` is `REJECTED`, the Nginx limiter is the direct candidate. If both are `PASSED` and `$upstream_status` equals 429/503, inspect the application/upstream.

### 7.2. Step 2 — Identify the Limiter and Zone

Look for messages:

- `limiting requests, excess: ... by zone ...`
- `limiting connections by zone ...`

Match the zone name in logs to `limit_req_zone` or `limit_conn_zone` in configuration. Inspect the key, rate, burst, and concurrency limit.

### 7.3. Step 3 — Verify Client Identity

If limiting by IP:

1. Determine whether Nginx receives TCP connections directly from clients or a load balancer.
2. Inspect `$remote_addr` and the Real IP module.
3. Verify the trusted proxy list.
4. Check whether clients can spoof `X-Forwarded-For`.
5. Confirm whether multiple users are collapsed onto one proxy IP.
6. Check whether IPv4/IPv6 create distinct keys as intended.

If the key is wrong, raising quotas only masks client identification failures and creates rate-limit bypasses.

### 7.4. Step 4 — Determine Whether Policy Matches Workload

Inspect:

- Whether average rate matches API behavior.
- Whether burst suffices for legitimate traffic spikes.
- Whether `nodelay` lets bursts hit the upstream too quickly.
- Whether `delay` causes client timeouts.
- Whether concurrency limits are too low for HTTP/2 or long-running endpoints.
- Whether a global cap competes with per-client quotas.
- Whether automatic client retries multiply traffic exponentially.

### 7.5. Step 5 — Check Upstream and Host Capacity

If upstream status is 503 or limiters show no rejections:

- Check backend health and application logs.
- Check upstream connect/response times.
- Check queues, worker pools, database pools, and dependencies.
- Check Nginx worker connections and file descriptors.
- Check CPU, memory, network, and disk.
- Check fronting CDN, API gateway, or ingress tiers.

Do not immediately disable limiters when seeing 429/503. If the backend is truly overloaded, removing limits can worsen the outage.

### 7.6. Step 6 — Check Multiple Replicas

If running multiple Nginx replicas:

- Compare actual quotas per replica.
- Check whether the load balancer distributes clients consistently.
- Determine whether quotas apply per-instance or cluster-wide.
- If cluster-wide quotas are required, use a centralized mechanism rather than assuming shared zones synchronize across machines.

### 7.7. Step 7 — Make Controlled Changes

Change one parameter at a time:

1. Enable dry-run if supported by your version.
2. Gather a baseline.
3. Adjust rate or burst with justification.
4. Check 429/503 rates, latency, and backend load.
5. Monitor after reloading.
6. Document the change and results.
7. Keep a rollback plan ready.

## 8. Symptom and Remediation Table

| Symptom | Possible Cause | Investigation Direction |
| --- | --- | --- |
| Many 503s, log has `limiting requests` | `limit_req` using default status | Inspect rate/burst and set appropriate `limit_req_status` |
| Many 503s, log has `limiting connections` | `limit_conn` using default status | Inspect concurrency and `limit_conn_status` |
| Many 429s from one proxy IP | Nginx did not restore client IP behind LB | Check Real IP module and trust list |
| Client varies XFF yet hits same key limit | Nginx uses real `remote_addr` or proxy header untrusted | Verify trust boundary; do not use raw XFF as key |
| 429 yet limiter status `PASSED` | App/upstream or another proxy tier returned 429 | Check `upstream_status` and backend logs |
| 503 yet limiter status `PASSED` | Upstream, maintenance, or another module returned 503 | Check `upstream_status`, error log, and health |
| 503 for many clients despite low traffic | Zone ran out of memory or misconfiguration | Check error log and shared zone size |
| Normal users get 429 after enabling CDN | Multiple clients collapsed to CDN IP | Verify `real_ip_header` and `set_real_ip_from` |
| Legitimate burst traffic rejected | `burst` too low or unconfigured | Measure traffic and tune `burst` |
| Slow requests despite not being rejected | Burst queued or `delay` too large | Inspect `$limit_req_status` and latency |
| Backend load spikes despite rate limit | `nodelay` lets bursts hit upstream immediately | Check burst capacity and pick appropriate `delay` |
| HTTP/2 client hits 429 at lower concurrency than expected | Each concurrent request counted separately by `limit_conn` | Size concurrency per request/stream, not TCP socket |
| Quotas differ across replicas | Shared zones only share within one Nginx instance | Use centralized quotas or stable routing |
| Logs lack limit status variables | Nginx older than 1.17.6 | Use error logs or plan a tested upgrade |
| Dry-run directive reports `unknown directive` | Older Nginx version | Check version; omit directive or plan upgrade |

## 9. Reference Configuration for APIs

Example combining per-IP rate limiting, per-IP concurrency, and global virtual-host request rate:

```nginx
http {
    # Average rate per client IP.
    limit_req_zone $binary_remote_addr zone=api_per_ip:20m rate=10r/s;

    # Limit actively processed requests per client IP.
    limit_conn_zone $binary_remote_addr zone=api_conn_per_ip:20m;

    # Aggregate rate limit per virtual host.
    limit_req_zone $server_name zone=api_global_rate:10m rate=1000r/s;

    log_format api_limit escape=json
        '{"time":"$time_iso8601",'
        '"request_id":"$request_id",'
        '"client":"$remote_addr",'
        '"uri":"$uri",'
        '"status":$status,'
        '"limit_req":"$limit_req_status",'
        '"limit_conn":"$limit_conn_status",'
        '"upstream_status":"$upstream_status",'
        '"upstream_addr":"$upstream_addr",'
        '"request_time":"$request_time"}';

    server {
        listen 443 ssl;
        server_name api.example.test;

        ssl_certificate     /etc/nginx/tls/api/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/api/privkey.pem;

        access_log /var/log/nginx/api-limit.json api_limit;

        limit_req_status 429;
        limit_conn_status 429;

        limit_req_log_level warn;
        limit_conn_log_level warn;

        location /api/ {
            limit_req zone=api_per_ip burst=20 nodelay;
            limit_req zone=api_global_rate burst=200;

            limit_conn api_conn_per_ip 30;

            proxy_pass http://api_backend;
            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
        }
    }
}
```

Notes:

- Valid TLS certificate/key must be configured on the actual server.
- Replace example certificate/key paths with valid files for the virtual host.
- Rates and bursts are examples and must be tuned using load metrics.
- If a load balancer sits in front, configure Real IP properly before using IP keys.
- Global rate via `$server_name` applies per Nginx instance, not synchronized cluster-wide automatically.
- `limit_req` and `limit_conn` in this location are declared at the same level, so server-level policies do not automatically inherit down into the location.
- `$limit_req_status` and `$limit_conn_status` require Nginx 1.17.6 or newer.

## 10. Lab: Reproducing 429 and 503 from Limiters

The lab creates an Nginx loopback listener and a Python backend returning slow responses to observe rate limiting and concurrency. Run on Linux or a lab environment with Nginx/Python; do not execute on production.

### 10.1. Creating Directories

```bash
mkdir -p /tmp/nginx-limit-lab/logs
cd /tmp/nginx-limit-lab
```

### 10.2. Creating a Slow Backend

Create `backend.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import sleep
from urllib.parse import urlparse

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlparse(self.path).path

        if path.startswith("/concurrent/"):
            sleep(2)
        elif path.startswith("/rate/"):
            sleep(0.2)

        body = (
            "backend handled request\n"
            f"path={path}\n"
        ).encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        print(fmt % args)

if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 19093), Handler)
    print("slow backend listening on 127.0.0.1:19093")
    server.serve_forever()
```

Start in a separate terminal:

```bash
python3 backend.py
```

The backend sleeps 2 seconds on `/concurrent/` to hold requests open long enough to test concurrency. The `/rate/` path returns faster.

### 10.3. Nginx Configuration

Create `nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-limit-lab/nginx.pid;
error_log /tmp/nginx-limit-lab/logs/error.log warn;

events {
    worker_connections 256;
}

http {
    limit_req_zone $binary_remote_addr zone=lab_rate:1m rate=2r/s;
    limit_conn_zone $binary_remote_addr zone=lab_conn:1m;

    log_format lab_limit escape=json
        '{"time":"$time_iso8601",'
        '"uri":"$uri",'
        '"client":"$remote_addr",'
        '"status":$status,'
        '"limit_req":"$limit_req_status",'
        '"limit_conn":"$limit_conn_status",'
        '"upstream_status":"$upstream_status",'
        '"request_time":"$request_time"}';

    server {
        listen 127.0.0.1:18093;
        server_name localhost;

        access_log /tmp/nginx-limit-lab/logs/access.json lab_limit;

        limit_req_status 429;
        limit_conn_status 429;
        limit_req_log_level warn;
        limit_conn_log_level warn;

        # Initially enable dry-run to observe.
        limit_req_dry_run on;
        limit_conn_dry_run on;

        location /rate/ {
            limit_req zone=lab_rate burst=2 nodelay;
            proxy_pass http://127.0.0.1:19093;
        }

        location /concurrent/ {
            limit_conn lab_conn 2;
            proxy_pass http://127.0.0.1:19093;
        }
    }
}
```

The config uses two separate locations so you know whether 429 came from the rate limiter or connection limiter. The log format uses two status variables requiring Nginx 1.17.6 or newer. On older versions, omit those two fields and use the error log to identify the limiter.

### 10.4. Validating and Starting

```bash
nginx -V 2>&1
nginx -t -c /tmp/nginx-limit-lab/nginx.conf
nginx -c /tmp/nginx-limit-lab/nginx.conf
```

Confirm Nginx listens on `127.0.0.1:18093` and the Python backend listens on `127.0.0.1:19093`.

### 10.5. Testing Rate Limit in Dry-Run Mode

Send several rapid requests to `/rate/`:

```bash
for i in $(seq 1 10); do
    curl -sS -o /dev/null -w '%{http_code}\n' \
      http://127.0.0.1:18093/rate/ &
done
wait
```

Because dry-run is enabled, requests exceeding quota still forward to the backend and typically return 200. Inspect the access log:

```bash
tail -n 20 /tmp/nginx-limit-lab/logs/access.json
```

Look for `REJECTED_DRY_RUN` or `DELAYED_DRY_RUN`. This shows how the limiter would act if enforcement were turned on.

### 10.6. Testing Concurrency in Dry-Run Mode

Send multiple concurrent requests to the slow backend:

```bash
for i in $(seq 1 8); do
    curl -sS -o /dev/null -w '%{http_code}\n' \
      http://127.0.0.1:18093/concurrent/ &
done
wait
```

Requests still forward because dry-run does not reject. The access log will record `REJECTED_DRY_RUN` for requests exceeding concurrency.

### 10.7. Enabling Enforcement to Observe 429

Edit configuration:

```nginx
limit_req_dry_run off;
limit_conn_dry_run off;
```

Validate and reload:

```bash
nginx -t -c /tmp/nginx-limit-lab/nginx.conf
nginx -c /tmp/nginx-limit-lab/nginx.conf -s reload
```

Send burst requests again:

```bash
for i in $(seq 1 10); do
    curl -sS -o /dev/null -w '%{http_code}\n' \
      http://127.0.0.1:18093/rate/ &
done
wait
```

Some requests will receive 200, while requests exceeding burst capacity will receive 429. Exact counts depend on arrival timing and bucket state; wait for the bucket to drain before repeating.

### 10.8. Testing Concurrency to Reproduce 429

```bash
for i in $(seq 1 8); do
    curl -sS -o /dev/null -w '%{http_code}\n' \
      http://127.0.0.1:18093/concurrent/ &
done
wait
```

With a limit of 2 active requests per IP and a backend sleeping 2 seconds, concurrent requests exceeding the limit will receive 429. The first two requests are processed; subsequent requests are rejected while concurrency slots remain full.

### 10.9. Changing Limiter Status Back to 503

To observe the default status, change:

```nginx
limit_req_status 503;
limit_conn_status 503;
```

Reload and repeat the tests. Requests rejected by the limiters will now return 503 instead of 429.

This demonstrates that the exact same limiting policy can produce different statuses depending on configuration. Status 503 in this scenario did not originate from the Python backend.

### 10.10. Cross-Referencing Access Logs and Error Logs

```bash
tail -n 50 /tmp/nginx-limit-lab/logs/access.json
tail -n 50 /tmp/nginx-limit-lab/logs/error.log
```

Compare:

- `status`: final response.
- `limit_req`: rate limiter status.
- `limit_conn`: concurrency limiter status.
- `upstream_status`: backend status.
- Error log: which zone rejected the request.

If a request was rejected by a limiter before proxying, `upstream_status` is usually `-`. If the backend itself returned 429/503, the limiter shows `PASSED` and upstream status displays the corresponding response.

### 10.11. Stopping the Lab

```bash
nginx -c /tmp/nginx-limit-lab/nginx.conf -s quit
```

Stop the Python backend with Ctrl+C. Delete the lab directory only after confirming both processes have stopped and logs are no longer needed.

## 11. Practice Exercises

### Exercise A — 503 When Exceeding Rate

A config defines `limit_req_zone` and `limit_req` without setting `limit_req_status`. When sending a burst, clients receive 503.

**Answer:** 503 is the default rejection status of `limit_req`. Set `limit_req_status 429` if you want to convey rate-limiting semantics accurately.

### Exercise B — 429 Yet Upstream Has No Requests

Access log shows status 429, `limit_req_status=REJECTED`, and `upstream_status=-`.

**Answer:** Nginx rejected the request before forwarding upstream. Check the zone, rate, burst, and key.

### Exercise C — Upstream Returns 429

Access log shows status 429, `limit_req_status=PASSED`, `limit_conn_status=PASSED`, and `upstream_status=429`.

**Answer:** The application or upstream returned 429; Nginx limiters were not the source of rejection. Check backend quotas.

### Exercise D — Multiple Clients Share One Quota

Nginx sits behind a load balancer and all requests are throttled under the same IP.

**Answer:** Nginx may be keying on the load balancer's IP. Configure the Real IP module with an accurate trust list before using `$binary_remote_addr`.

### Exercise E — Single TCP Connection Yet Multiple Requests Blocked by limit_conn

A client uses HTTP/2, opens one TCP connection, and sends multiple concurrent requests. Some requests get 429.

**Answer:** In HTTP/2/3, each concurrent request is counted separately by the HTTP `limit_conn` module. Do not interpret `limit_conn` as raw TCP socket count.

### Exercise F — Dry-Run Still Returns 200

Configuration sets `limit_req_dry_run on`, logs record `REJECTED_DRY_RUN`, yet clients receive 200.

**Answer:** This is expected behavior. Dry-run tracks excess requests without actually rejecting them. Turn dry-run off after evaluating and finalizing quotas.

### Exercise G — Quotas Differ Between Two Replicas

Two Nginx replicas share identical configuration, yet clients receive different allowed request counts.

**Answer:** Shared memory zones do not synchronize across machines/replicas automatically. If cluster-wide quotas are required, use centralized counters or suitable routing design.

## 12. Operations and Troubleshooting Checklist

- [ ] Determined whether Nginx, upstream, or another proxy tier generated the status.
- [ ] Distinguished `limit_req` from `limit_conn`.
- [ ] Checked `rate`, `burst`, `delay`, and `nodelay`.
- [ ] Understood `limit_conn` counts active processing requests, not all idle sockets.
- [ ] Checked HTTP/2/3 concurrent request counting rules.
- [ ] Shared zones use stable keys with appropriate cardinality.
- [ ] Used `$binary_remote_addr` for IP-based limits where appropriate.
- [ ] Real IP trust list is accurate if Nginx sits behind proxies.
- [ ] Avoided using raw `X-Forwarded-For` or arbitrary headers as trusted keys.
- [ ] Evaluated the impact of empty keys.
- [ ] Distinguished per-instance shared zones from cluster-wide quotas.
- [ ] Selected status 429 or 503 matching the API contract.
- [ ] Clients are guided on appropriate retry/backoff.
- [ ] `Retry-After` is sent only when carrying an accurate policy value.
- [ ] Error logs contain limiter messages and zone names.
- [ ] Access logs record `$status`, `$upstream_status`, and limiter status where supported by version.
- [ ] Checked Nginx version for dry-run and embedded status variables.
- [ ] Dry-run used prior to enforcement when traffic evaluation is needed.
- [ ] Checked zone memory and state allocation failures.
- [ ] Evaluated latency and backend load when tuning `burst`/`nodelay`.
- [ ] Directives inherit properly across `server`/`location`.
- [ ] Ran `nginx -t` before reloading.
- [ ] Maintained a rollback plan if 429/503 rates spike abnormally.

## 13. References

- [NGINX ngx_http_limit_req_module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html) — leaky bucket, `rate`, `burst`, `nodelay`, `delay`, dry-run, status, and embedded variables.
- [NGINX ngx_http_limit_conn_module](https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html) — concurrent request limits, HTTP/2/3 counting, dry-run, and status.
- [NGINX ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html) — `access_log`, `log_format`, and log variables.
- [NGINX Core functionality](https://nginx.org/en/docs/ngx_core_module.html) — `error_log` and log levels.
- [RFC 6585, Section 4](https://www.rfc-editor.org/rfc/rfc6585.html#section-4) — semantics of `429 Too Many Requests` and `Retry-After`.
- [NGINX Community Blog: Rate Limiting with NGINX](https://blog.nginx.org/blog/rate-limiting-nginx) — examples of `rate`, `burst`, `nodelay`, and logging.

---

### Key Takeaways

`limit_req` limits request rates using a leaky bucket; `burst` absorbs spikes, `nodelay` forwards bursts immediately, and `delay` sets the threshold where delaying starts. `limit_conn` caps actively processed requests per key; in HTTP/2 and HTTP/3, each concurrent request is counted individually, while idle keep-alive sockets are not automatically counted.

Both limiters default to 503 on rejection; configure 429 via `limit_req_status` and `limit_conn_status` to express client quotas. To pinpoint error sources, cross-reference `$limit_req_status`, `$limit_conn_status`, `$status`, `$upstream_status`, and error logs. Pick reliable keys, verify Real IP behind proxies, test with dry-run before enforcement, and never confuse limiter statuses with upstream failures.
