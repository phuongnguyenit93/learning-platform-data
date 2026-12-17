# Declaring limit_req_zone and Applying limit_req

## 1. What Problem Does Request Rate Limiting Solve?

A reverse proxy can receive more requests than the backend can handle reliably. When clients send bursts to login, search, verification-code, or public API endpoints, the backend can exhaust workers, connection pools, CPU, or database connections. Nginx can limit request processing speed per identifying key to smooth out spikes and reject excess traffic.

The `ngx_http_limit_req_module` module uses the **leaky bucket** algorithm. Nginx tracks state per key inside a shared memory zone. Each request increases the excess; this excess drains over time according to the configured rate. When incoming bursts exceed the allowed burst capacity, Nginx rejects the request. With proper configuration, requests exceeding the rate can be delayed or forwarded immediately within the burst limit.

HTTP-layer rate limiting helps:

- Protect sensitive endpoints such as `/login`, `/otp`, and `/password-reset`.
- Prevent a single client address from consuming too much API capacity.
- Smooth out short bursts before requests reach upstreams.
- Create separate limits per IP, virtual host, or API group.
- Observe excess traffic before turning on enforcement.

Rate limiting does not replace firewalls, network-layer DDoS mitigation, user authentication, or business quotas. IP-based limits can affect multiple users sharing NAT; a distributed botnet can also send requests from many distinct IPs.

This lesson belongs to the **Rate Limiting** chapter of the `NETWORK_PROXY_NGINX` module. The module practices Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS; while extending to caching, WebSockets, gRPC, access control, rate limiting, logging, and pre-backend diagnostics.

### Learning Objectives

After this lesson, you can:

1. Explain the role and contexts of `limit_req_zone` and `limit_req`.
2. Select an appropriate key and declare a shared memory zone.
3. Convert rates between requests/second and requests/minute.
4. Distinguish `burst`, `delay`, and `nodelay`.
5. Apply multiple zones to limit per client and across an entire virtual host.
6. Use dry run to evaluate policies before rejecting requests.
7. Log outcomes via `$limit_req_status`.
8. Combine rate limits with `limit_conn`, Real IP, and allowlists.
9. Test and tune rates based on real metrics.

## 2. Declaring limit_req_zone

`limit_req_zone` creates a shared memory zone that stores key states. This directive can only be declared in the `http` context.

Syntax:

```nginx
limit_req_zone key zone=name:size rate=rate;
```

Example limiting by client IP address:

```nginx
http {
    limit_req_zone $binary_remote_addr
        zone=per_ip:10m
        rate=5r/s;
}
```

Meaning:

- `$binary_remote_addr` is the key. Each IP address has its own state.
- `zone=per_ip:10m` creates a shared memory zone named `per_ip` with a size of 10 MB.
- `rate=5r/s` sets a maximum average pace of 5 requests per second per key.

**Declaring `limit_req_zone` alone does not limit requests.** It only creates the state storage area. You must use `limit_req` in `http`, `server`, or `location` to enforce the policy.

### 2.1. Choosing the Key

The key determines which requests share a state counter. Common choices:

| Key | Meaning | When Appropriate |
|---|---|---|
| `$binary_remote_addr` | Client IP in binary form | Limiting per client address |
| `$remote_addr` | Client IP in string form | Easy to read during debugging, though key has variable size |
| `$server_name` | Virtual host handling the request | Capping total rate per server name |
| `$host` | Normalized host from request | Per-request-host policies when host is controlled |
| Combination of variables and strings | E.g., `$server_name:$binary_remote_addr` | Separating per-client state within each virtual host |

Usually you should use `$binary_remote_addr` for IP limits. This value is always 4 bytes for IPv4 and 16 bytes for IPv6, using shared memory more efficiently than `$remote_addr`.

Do not use the same fixed key for all clients if the goal is per-client limiting. For example, a fixed key `api` creates a single shared counter for everyone hitting that zone.

### 2.2. Choosing Rate and Units

Supported rates:

- `r/s`: requests per second.
- `r/m`: requests per minute.

Example:

```nginx
limit_req_zone $binary_remote_addr zone=login_limit:10m rate=5r/s;
limit_req_zone $binary_remote_addr zone=otp_limit:10m rate=30r/m;
```

`5r/s` corresponds to an average of one request every 200 ms. `30r/m` corresponds to an average of one request every 2 seconds. If you want a pace slower than one request per second, use requests per minute; for example, `30r/m` equals 0.5 requests/second.

Rate is not a fixed per-minute or per-hour quota. `limit_req` tracks excess and drains it continuously over time, so it smooths pace and bursts continuously rather than resetting a counter at the top of every minute.

### 2.3. Shared Memory Zone and Capacity

Zones are shared across workers of the same Nginx instance. As a result, requests hitting different workers still share state per key.

State occupies extra memory beyond the key itself. According to Nginx documentation, on 64-bit platforms one state uses roughly 128 bytes; 1 MB can hold approximately 8,000 states. This is a budgeting estimate, not a fixed count across every version or platform.

When a zone fills up, Nginx evicts the least recently used states. If a new state still cannot be allocated, the request may be terminated with an error. A public endpoint seeing millions of IPs or random keys can pressure the zone even if each IP sends few requests.

Plan for concurrent key count, zone size, and number of zones. Do not grow zones indefinitely; monitor unique client counts and real traffic behavior.

### 2.4. Empty Keys Are Not Counted

If the key value is an empty string, the request is not counted in the zone. You can use this behavior for intentional allowlists:

```nginx
http {
    geo $limit_exempt {
        default         0;
        10.0.0.0/8      1;
        192.168.0.0/16  1;
    }

    map $limit_exempt $limit_key {
        0               $binary_remote_addr;
        1               "";
    }

    limit_req_zone $limit_key
        zone=public_per_ip:10m
        rate=5r/s;
}
```

In this example, addresses within the two network ranges are exempt from this zone; other addresses use IP as the key. Use allowlists only when ranges are truly trusted and managed. If Nginx sits behind a load balancer, configure Real IP accurately first so `$binary_remote_addr` represents the true client.

## 3. Applying limit_req

The `limit_req` directive references a zone created with `limit_req_zone`. It can be placed in `http`, `server`, or `location` context.

Syntax:

```nginx
limit_req zone=name [burst=number] [nodelay | delay=number];
```

Example limiting a login endpoint:

```nginx
http {
    limit_req_zone $binary_remote_addr
        zone=login_per_ip:10m
        rate=5r/s;

    server {
        listen 80;
        server_name app.example.test;

        location /login/ {
            limit_req zone=login_per_ip;
            proxy_pass http://auth_backend;
        }
    }
}
```

Omitting `burst` means burst defaults to 0. Requests arriving faster than the allowed rate will be rejected immediately. This is a strict policy that may suit sensitive endpoints, though it can impact legitimate users when browsers or apps fire multiple concurrent requests.

### 3.1. Apply Only to Routes Needing Protection

Different endpoints can have different rates:

```nginx
http {
    limit_req_zone $binary_remote_addr
        zone=login_per_ip:10m rate=3r/s;

    limit_req_zone $binary_remote_addr
        zone=api_per_ip:20m rate=20r/s;

    server {
        location /login/ {
            limit_req zone=login_per_ip burst=3;
            proxy_pass http://auth_backend;
        }

        location /api/ {
            limit_req zone=api_per_ip burst=40;
            proxy_pass http://api_backend;
        }

        location /assets/ {
            root /srv/www/site;
        }
    }
}
```

In this example, the login endpoint has a lower rate than the general API. Static assets do not use these two zones. Identify routes and application behavior before picking limits; one shared number for every endpoint rarely reflects true backend costs.

### 3.2. Multiple limit_req Directives Applied Together

A request can be governed by multiple limits simultaneously, such as per-IP rate and overall virtual-host rate:

```nginx
http {
    limit_req_zone $binary_remote_addr
        zone=per_ip:20m rate=10r/s;

    limit_req_zone $server_name
        zone=per_vhost:10m rate=500r/s;

    server {
        server_name api.example.test;

        location /api/ {
            limit_req zone=per_ip burst=20;
            limit_req zone=per_vhost burst=100;
            proxy_pass http://api_backend;
        }
    }
}
```

The two limits serve different goals:

- `per_ip` stops one client from taking too much capacity.
- `per_vhost` protects the total capacity of the backend serving the virtual host.

If any limit requires rejecting the request, the request is rejected. If multiple limits impose delays, Nginx applies the longest required delay. Test the combined effect; a broad zone can reject traffic even when the per-IP zone still has capacity.

### 3.3. Inheritance Rules

`limit_req` is inherited from the parent configuration level if and only if the current level declares no `limit_req` directives at all.

Example:

```nginx
http {
    limit_req_zone $binary_remote_addr zone=per_ip:10m rate=10r/s;

    server {
        limit_req zone=per_ip burst=20;

        location /api/ {
            # Inherits limit_req from server
            proxy_pass http://api_backend;
        }

        location /bulk/ {
            # Has its own limit_req so the server-level set is not inherited
            limit_req zone=per_ip burst=5;
            proxy_pass http://bulk_backend;
        }
    }
}
```

If you add a `limit_req` to a location, declare every limit that should apply in that location. Never assume server-level directives are added automatically.

## 4. Understanding burst, delay, and nodelay

Rate is the average processing pace Nginx tries to maintain per key. Requests arriving too quickly can be delayed or rejected depending on burst configuration and delay handling.

### 4.1. burst Is the Number of Excess Requests Accepted Temporarily

Example:

```nginx
limit_req_zone $binary_remote_addr zone=api_limit:10m rate=5r/s;

location /api/ {
    limit_req zone=api_limit burst=10;
    proxy_pass http://api_backend;
}
```

At a rate of 5 requests/second, the average spacing is 200 ms. The `burst=10` parameter allows up to 10 excess requests to be held in the bucket state. Requests beyond burst are rejected.

Without `nodelay` or `delay`, Nginx delays excess requests to bring them back to the configured pace. Therefore, `burst` does not mean the backend will receive all excess requests at once; requests may have to wait.

If `burst` is omitted, the default is 0. Requests arriving too quickly are then rejected immediately instead of being held in the burst portion.

### 4.2. burst Combined with nodelay

To let a short burst pass straight to the backend, use `nodelay`:

```nginx
location /api/ {
    limit_req zone=api_limit burst=10 nodelay;
    proxy_pass http://api_backend;
}
```

With `nodelay`, requests inside burst are forwarded immediately without waiting to be spaced by the rate. However, Nginx still records the consumed burst inside zone state. Subsequent arriving requests remain subject to limits until excess drains over time.

Thus, `nodelay` does not disable rate limiting and does not create an infinite rate. It trades immediate burst latency for the backend's ability to handle multiple simultaneous requests. Use it only when upstreams have enough capacity for that spike.

### 4.3. delay Sets a Threshold Before Delaying Begins

The `delay` parameter was added in Nginx 1.15.7. It lets part of the excess pass immediately while subsequent excess is delayed:

```nginx
location /api/ {
    limit_req zone=api_limit burst=10 delay=3;
    proxy_pass http://api_backend;
}
```

In this example, the first three excess requests are forwarded immediately. When excess exceeds 3 without exceeding burst 10, Nginx delays requests to smooth out the pace. Once excess exceeds burst, requests are rejected.

`delay=0` matches the default behavior with burst: every excess request is delayed. `delay` must be less than or equal to `burst`. Use `delay` when you want a small batch of rapid requests to pass without delay while still pacing subsequent requests.

### 4.4. Comparing Modes

| Configuration | Excess Requests | When Exceeding Burst |
|---|---|---|
| No `burst` | Rejected immediately | No burst slots |
| `burst=10` | Delayed to follow rate | Rejected |
| `burst=10 nodelay` | Forwarded immediately within burst | Rejected |
| `burst=10 delay=3` | First three excess requests pass immediately; subsequent delayed | Rejected |

Pick a mode based on backend behavior:

- Use default delay when smoothing load and the backend should not absorb bursts at once.
- Use `nodelay` when the backend has spare capacity and you want lower latency for short bursts.
- Use `delay=N` when balancing a small immediate burst with throttling for the remainder.

### 4.5. Timeline Illustration

Suppose rate is 2 requests/second, corresponding to roughly 500 ms per request. When several requests arrive together:

```text
Config: rate=2r/s, burst=4

Default burst (delay):
Client:    R1 R2 R3 R4 R5 ...
Nginx:     R1 --R2 --R3 --R4 --R5
           paced according to rate

burst=4 nodelay:
Client:    R1 R2 R3 R4 R5 R6 ...
Nginx:     R1 R2 R3 R4 R5 X
           <--- burst --->
           subsequent request rejected until bucket drains

burst=4 delay=1:
Client:    R1 R2 R3 R4 R5 R6 ...
Nginx:     R1 R2 --R3 --R4 --R5 X
           R1 is baseline; part of excess passes immediately,
           the rest is delayed
```

This diagram gives intuition only. Exact timing depends on individual request arrival times, rate, prior excess state, and other active zones. Do not substitute diagrams for testing with real workloads.

## 5. Returning Status Codes and Recording Limited Requests

By default, Nginx returns HTTP 503 for requests rejected for exceeding rate. For public APIs, HTTP 429 Too Many Requests usually expresses more accurately that the client sent too fast.

### 5.1. Setting the Status Code

```nginx
http {
    limit_req_status 429;
}
```

`limit_req_status` can be placed in `http`, `server`, or `location` context. The default is 503. Choose the status code according to the API contract and client retry handling.

Nginx does not automatically compute and add a `Retry-After` header matching remaining bucket wait time. If the API needs this header, design the response in the application or configure a gateway with a suitable policy. A fixed `Retry-After` value is only a rough hint and does not reflect exact bucket recovery time.

### 5.2. Adjusting Log Level

`limit_req_log_level` sets the log level for delayed or rejected requests:

```nginx
http {
    limit_req_log_level warn;
}
```

The default is `error`. Logs for delayed requests are recorded one level lower than rejection logs. For example, setting `warn` logs delayed requests at `info`, while rejected requests are logged at `warn`.

In systems with many over-threshold requests, overly verbose logging increases I/O and pollutes error logs. Pick an appropriate level and use access log metrics for aggregate analysis.

### 5.3. Dry Run Before Enforcement

You can enable dry run mode to observe which requests would be limited without actually delaying or rejecting them:

```nginx
http {
    limit_req_dry_run on;

    limit_req_zone $binary_remote_addr
        zone=api_per_ip:10m
        rate=10r/s;

    server {
        location /api/ {
            limit_req zone=api_per_ip burst=20;
            proxy_pass http://api_backend;
        }
    }
}
```

In dry run, Nginx still updates state and records over-threshold requests in the zone, without enforcing the limiting action. This directive has existed since Nginx 1.17.1.

Run dry run over a period representative of real traffic, including peak hours and batch jobs. Use results to tune rate/burst before switching to enforcement. Dry run does not replace load testing because backends still receive all over-threshold requests.

### 5.4. Recording Status via $limit_req_status

The `$limit_req_status` variable has existed since Nginx 1.17.6. Possible values:

| Value | Meaning |
|---|---|
| `PASSED` | Request was neither delayed nor rejected |
| `DELAYED` | Request was delayed due to rate limit |
| `REJECTED` | Request was rejected |
| `DELAYED_DRY_RUN` | Request would have been delayed, but dry run only logged it |
| `REJECTED_DRY_RUN` | Request would have been rejected, but dry run only logged it |

You can include this variable in the access log:

```nginx
http {
    log_format rate_diag
        '$time_iso8601 status=$status '
        'client=$remote_addr method=$request_method uri=$uri '
        'limit_req=$limit_req_status '
        'request_time=$request_time upstream_time=$upstream_response_time';

    access_log /var/log/nginx/rate-limit.log rate_diag;
}
```

When evaluating dry run, count `DELAYED_DRY_RUN` and `REJECTED_DRY_RUN` statuses by route, IP, or client group. Never write `Authorization`, cookies, or tokens to logs. If keeping detailed logs in production, plan disk capacity and rotation.

### 5.5. Moving from Dry Run to Enforcement

Recommended rollout procedure:

1. Declare zones and apply `limit_req` with `limit_req_dry_run on`.
2. Log `$limit_req_status` to the access log.
3. Observe normal daytime traffic, peak hours, NAT clients, and batch jobs.
4. Tune key, rate, burst, and delay based on metrics.
5. Switch `limit_req_dry_run off` or remove the dry run directive to enable limiting.
6. Monitor 429/503 responses, latency, error rates, and client feedback after enforcement.

Never jump straight to enforcement based on a single short test or one client address.

## 6. Determining Real Client Address Behind a Load Balancer

Limiting by `$binary_remote_addr` is accurate only if that variable represents the real client address. When Nginx sits behind a load balancer, ingress, or another reverse proxy, `$remote_addr` defaults to the intermediate proxy's address. All users traversing the same proxy then share one key and get limited as one client.

If a trusted proxy sends `X-Forwarded-For`, configure the Real IP module with the exact proxy address ranges:

```nginx
http {
    set_real_ip_from 10.20.0.0/16;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    limit_req_zone $binary_remote_addr
        zone=per_client:10m
        rate=10r/s;
}
```

- `set_real_ip_from` specifies proxies allowed to supply replacement client addresses.
- `real_ip_header` chooses the header holding the address.
- `real_ip_recursive on` lets Nginx locate the appropriate client address in the address chain when trusted proxies build the header properly.

Declare only CIDRs of proxies truly under infrastructure control. Never set `set_real_ip_from 0.0.0.0/0` or trust arbitrary `X-Forwarded-For` headers from the Internet; clients can spoof headers and change keys to evade limits or get others limited.

After configuring Real IP, verify `$remote_addr` in access logs from multiple access paths. Check `nginx -V` to verify the binary includes the Real IP module if needed. If there is no upstream proxy, use `$binary_remote_addr` directly.

## 7. Combining Rate Limits with Other Limits

`limit_req` controls request processing rate. It does not directly cap open connections or transmitted response bytes.

### 7.1. limit_conn Limits Concurrent Connections

The `ngx_http_limit_conn_module` module uses `limit_conn_zone` and `limit_conn` to cap concurrent connections per key:

```nginx
http {
    limit_conn_zone $binary_remote_addr zone=per_ip_conn:10m;

    server {
        location /downloads/ {
            limit_conn per_ip_conn 3;
            proxy_pass http://download_backend;
        }
    }
}
```

`limit_conn` helps when a client opens too many concurrent requests or connections. Nginx counts a connection only after full request headers are read and the request is being processed. With HTTP/2 and HTTP/3, each concurrent request counts as a separate connection for this module.

`limit_req` can likewise only evaluate after Nginx has read and parsed request headers. Thus, these directives do not replace handling connections that send headers slowly or never finish; evaluate `client_header_timeout`, network-level connection limits, and worker capacity as well.

### 7.2. limit_rate Limits Response Transmission Speed

`limit_rate` caps response body transfer speed per request. If a client opens multiple concurrent requests/connections, total speed can multiply accordingly:

```nginx
location /downloads/ {
    limit_rate 500k;
    proxy_pass http://download_backend;
}
```

This directive throttles bytes/second, not requests/second. Use it to control response bandwidth; note that parallel requests raise total bandwidth proportionally. Use `limit_req` to control request rate.

### 7.3. Choosing the Right Tool

| Need | Mechanism |
|---|---|
| Limit request count over a time interval | `limit_req_zone` + `limit_req` |
| Limit concurrently processed requests/connections | `limit_conn_zone` + `limit_conn` |
| Limit response body transmission speed | `limit_rate` |
| Limit operations per account or plan | Quota in application or API gateway with authenticated identity |
| Block network traffic at connection/IP layer | Firewall, load balancer, or suitable DDoS mitigation system |

IP-based rate limits are not equivalent to per-account quotas. One IP address can represent an entire office, school, or mobile network; conversely, one user can change IPs. Quotas by account, tenant, or plan should be enforced at a layer with authenticated identity and business data.

### 7.4. Applying Multi-Layer Protection

Example download endpoint limiting both request rate and connection count:

```nginx
http {
    limit_req_zone $binary_remote_addr zone=download_rate:10m rate=5r/s;
    limit_conn_zone $binary_remote_addr zone=download_conn:10m;

    server {
        location /downloads/ {
            limit_req zone=download_rate burst=10 nodelay;
            limit_conn download_conn 3;
            limit_rate 500k;
            proxy_pass http://download_backend;
        }
    }
}
```

Three directives control three distinct dimensions. Verify total backend capacity and bandwidth when stacking limits; IP-based limits can also affect multiple users behind NAT.

## 8. Choosing Policy Keys and Rates by Business Context

A reasonable rate depends on endpoint cost, backend processing time, client behavior, and baseline traffic. Do not apply the same rate to every API.

### 8.1. Endpoint Classification

| Endpoint Group | Characteristics | Policy Direction |
|---|---|---|
| Login, OTP sending, password reset | Sensitive to brute force and SMS/email cost | Low IP rate; supplement with per-account limits in the application |
| Standard read APIs | May see many short requests from UI | Higher rate, moderate burst |
| Search, heavy queries | CPU- or database-intensive | Lower rate than simple reads; may add aggregate cap |
| Upload/download | Bandwidth-heavy and long connections | Combine request rate, connection count, and byte rate |
| Health checks | Steady cadence from monitoring systems | Dedicated policy or exempt with clear operational rationale |

### 8.2. Be Careful with NAT and IPv6

Many users behind one NAT address share a key. If rate is too low, legitimate users may get limited together. For IPv6, `$binary_remote_addr` uses the full IPv6 address; a client may use multiple addresses within one prefix. If business needs require limiting by prefix or account, design keys deliberately rather than assuming one IP equals one user.

Do not treat client-supplied headers like `X-User-ID` or `X-Tenant-ID` as trusted keys before authentication. A client can alter header values to create new keys and evade rate limits. To limit by user/tenant, use an identity verified by a trusted component and consider enforcing quotas inside the application or API gateway.

### 8.3. Per-IP Rate and Service-Wide Rate

You can combine a per-IP zone with a per-virtual-host zone as shown in section 3.2. Per-IP rates protect fairness across clients; per-server-name rates protect a virtual host's total backend capacity.

Nginx shared memory zones are shared across workers of the same instance and do not automatically sync across multiple Nginx machines. If a load balancer distributes clients across multiple Nginx nodes, each node holds separate state; effective cluster-wide allowance can exceed the single-node configured limit.

If you need a consistent cluster-wide or per-account quota, use a centralized rate limiter or quota mechanism at the application/API gateway. Never treat local Nginx zones as distributed counters.

## 9. Complete Reference Configuration

The example below applies an IP rate to login, both per-IP and aggregate virtual-host rates to the API, and returns 429 when limits are exceeded:

```nginx
http {
    # Enable Real IP lines only if Nginx receives requests from a trusted proxy.
    # Replace CIDR with the actual network range of your load balancer/ingress.
    # set_real_ip_from 10.20.0.0/16;
    # real_ip_header X-Forwarded-For;
    # real_ip_recursive on;

    limit_req_zone $binary_remote_addr
        zone=login_per_ip:10m
        rate=10r/m;

    limit_req_zone $binary_remote_addr
        zone=api_per_ip:20m
        rate=20r/s;

    limit_req_zone $server_name
        zone=api_per_vhost:10m
        rate=500r/s;

    limit_req_status 429;
    limit_req_log_level warn;

    log_format rate_diag
        '$time_iso8601 status=$status '
        'client=$remote_addr method=$request_method uri=$uri '
        'limit_req=$limit_req_status '
        'request_time=$request_time upstream_time=$upstream_response_time';

    access_log /var/log/nginx/rate-limit.log rate_diag;

    upstream auth_backend {
        server 127.0.0.1:9001;
    }

    upstream api_backend {
        server 127.0.0.1:9002;
        server 127.0.0.1:9003;
    }

    server {
        listen 80;
        server_name api.example.test;

        location /login/ {
            limit_req zone=login_per_ip burst=2 nodelay;
            proxy_pass http://auth_backend;
        }

        location /api/ {
            limit_req zone=api_per_ip burst=40 delay=10;
            limit_req zone=api_per_vhost burst=100 nodelay;
            proxy_pass http://api_backend;
        }

        location /healthz {
            access_log off;
            return 200 "ok\n";
        }
    }
}
```

Before applying, adjust upstream addresses, rates, bursts, trusted proxy CIDRs, and log paths for your environment. In the example, the login rate is 10 requests/minute per IP; the API allows 20 requests/second per IP and 500 requests/second for the virtual host. These numbers are illustrative, not general recommended defaults.

## 10. Lab: Observing burst, dry run, and Limit Status

The lab sets up a small HTTP backend with Nginx in front to observe passed or rejected requests. Commands are practice instructions and were not run on a live environment while authoring.

### 10.1. Run the Test Backend

Run a Node.js backend on loopback:

```bash
node -e '
const http = require("http");

http.createServer((req, res) => {
  res.writeHead(200, { "Content-Type": "text/plain" });
  res.end("backend received " + req.url + "\n");
}).listen(19000, "127.0.0.1", () => {
  console.log("rate limit lab backend on 127.0.0.1:19000");
});
'
```

The backend returns 200 for every request reaching upstream. This distinguishes requests rejected by Nginx from requests forwarded upstream.

### 10.2. Declare Zone and Logs

In the `http` context, configure:

```nginx
http {
    limit_req_zone $binary_remote_addr
        zone=lab_per_ip:10m
        rate=2r/s;

    limit_req_dry_run on;
    limit_req_status 429;
    limit_req_log_level notice;

    log_format rate_lab
        '$time_iso8601 status=$status '
        'uri=$uri client=$remote_addr '
        'limit_req=$limit_req_status '
        'request_time=$request_time';

    access_log /var/log/nginx/rate-lab.log rate_lab;

    upstream rate_lab_backend {
        server 127.0.0.1:19000;
    }

    server {
        listen 127.0.0.1:18080;
        server_name rate-lab.test;

        location / {
            limit_req zone=lab_per_ip burst=3 nodelay;
            proxy_pass http://rate_lab_backend;
        }
    }
}
```

With `rate=2r/s`, a key has an average pace of two requests per second. `burst=3 nodelay` lets a short burst above rate pass immediately within burst. `limit_req_dry_run on` logs over-threshold requests without blocking yet.

If Nginx already has an `http` block in the main config file, place `limit_req_zone`, `limit_req_dry_run`, `log_format`, and `upstream` inside that block; do not nest a second `http` block inside.

### 10.3. Validate and Generate Burst

Check syntax then reload:

```bash
sudo nginx -t
sudo nginx -s reload
```

Send multiple concurrent requests from the same host:

```bash
seq 1 12 | xargs -P12 -I{} sh -c \
  'curl -s -o /dev/null -w "%{http_code} %{time_total}\n" http://127.0.0.1:18080/request-{}'
```

In dry run, responses are still forwarded to the backend, so all requests may receive 200. Because this example uses `nodelay`, requests exceeding burst are logged as `REJECTED_DRY_RUN`; if testing delayed mode, `DELAYED_DRY_RUN` can also appear.

Inspect logs:

```bash
tail -n 30 /var/log/nginx/rate-lab.log
```

All requests in the lab come from the same loopback IP and thus share one key. This clearly illustrates how one client uses burst; do not extrapolate this result to multiple client IPs.

### 10.4. Enable Enforcement

After observing dry run, change:

```nginx
limit_req_dry_run off;
```

Run again:

```bash
sudo nginx -t
sudo nginx -s reload

seq 1 12 | xargs -P12 -I{} sh -c \
  'curl -s -o /dev/null -w "%{http_code} %{time_total}\n" http://127.0.0.1:18080/request-{}'
```

Now requests exceeding burst can receive HTTP 429 due to `limit_req_status 429`. Requests within burst are forwarded immediately due to `nodelay`. Access log status can be `PASSED`, `REJECTED`, or corresponding values based on processing outcomes.

### 10.5. Comparing delay with nodelay

Change the location to:

```nginx
location / {
    limit_req zone=lab_per_ip burst=3;
    proxy_pass http://rate_lab_backend;
}
```

Re-run the same burst. Requests exceeding rate yet still within burst will be delayed, so response times may rise. Then test:

```nginx
location / {
    limit_req zone=lab_per_ip burst=3 delay=1;
    proxy_pass http://rate_lab_backend;
}
```

Compare how many requests are forwarded immediately, delayed, and rejected. Keep load generation pace and backend identical so results remain comparable.

### 10.6. Lab Cleanup

Stop Node.js with `Ctrl+C`. Remove only the added server block, upstream, zone, and log format; run `nginx -t` and reload a valid configuration. Delete lab log files and configs you created only once no longer referenced. Never delete production logs or zones.

## 11. Common Errors and Diagnostics

| Symptom | Possible Cause | How to Check |
|---|---|---|
| `unknown directive "limit_req_zone"` | Binary lacks HTTP limit request module or config loaded by another binary | Check `nginx -V` and build options |
| `limit_req_zone` not allowed in current context | Placed in `server` or `location` | Move directive into `http` |
| Zone does not exist | Name in `limit_req zone=...` mismatches `zone=...` | Compare zone names in both directives |
| All users are limited together | Nginx sees only the load balancer/proxy IP | Configure Real IP with exact trusted proxies and inspect `$remote_addr` |
| No rejections seen despite exceeding threshold | `limit_req_dry_run on` still enabled | Check dry run and `$limit_req_status` |
| Legitimate users receive 429 | Rate/burst too low or many users behind NAT | Analyze keys, routes, and peak-hour traffic |
| Requests still limited after adding location limit | Current directive replaces parent inherited group | Declare all applicable zones in the location |
| Zone full or state allocation failure | Too many unique keys or zone too small | Measure cardinality, read error log, and size zone thoughtfully |
| Error log grows rapidly | `limit_req_log_level` too verbose or heavy over-limit traffic | Adjust log level and monitor via access log |
| Clients retry continuously after 429 | Clients lack backoff or misunderstand response code | Design retries with exponential backoff and jitter |

### Diagnostic Procedure

1. Run `nginx -t` to validate config and contexts.
2. Use `nginx -T` to confirm zones and where `limit_req` applies.
3. Inspect `$remote_addr`, actual keys, and trusted proxies.
4. Read `$limit_req_status` to distinguish pass, delay, reject, and dry run.
5. Correlate status codes, request rate, burst, and latency.
6. Check unique key counts, zone size, and error logs if the zone faces pressure.
7. With multiple Nginx nodes, verify whether the policy runs per node or requires a cluster-wide quota.

## 12. Self-Check Exercises and Checklist

### Exercises

1. **Context:** Can `limit_req_zone` be declared inside `location`?  
   **Answer:** No. This directive belongs only in the `http` context; `limit_req` is what goes in `http`, `server`, or `location`.

2. **Key:** Why choose `$binary_remote_addr` instead of a fixed key?  
   **Answer:** Each IP gets its own state; a fixed key creates one shared counter for all clients.

3. **Rate:** What average interval between requests corresponds to `10r/s`?  
   **Answer:** About 100 ms per request.

4. **Rate per minute:** How many requests per second is `30r/m`?  
   **Answer:** 0.5 requests/second, corresponding to an average of one request every 2 seconds.

5. **Burst:** What does `burst=5` without `nodelay` mean?  
   **Answer:** Nginx accepts excess up to burst and delays requests exceeding rate; excess past burst is rejected.

6. **nodelay:** Does `burst=5 nodelay` disable the rate limit?  
   **Answer:** No. Requests in burst are forwarded immediately, but burst slots remain accounted for and drain gradually over time.

7. **delay:** How does `burst=10 delay=3` handle excess requests?  
   **Answer:** The first three excess requests are forwarded immediately; subsequent excess is delayed until exceeding burst, when requests are rejected.

8. **Dry run:** Does `REJECTED_DRY_RUN` mean the client received 429?  
   **Answer:** No. That request would have been rejected, yet dry run only recorded it and still processed the request.

9. **Load balancer:** Why might all clients share one rate key when Nginx sits behind a proxy?  
   **Answer:** `$remote_addr` may be the proxy's address. Configure Real IP only for trusted proxies.

10. **Multiple nodes:** Does one Nginx instance's zone automatically share state with another instance?  
    **Answer:** No. Shared memory zones are shared only among workers of the same instance; cluster-wide quotas require a centralized mechanism.

### Deployment Checklist

- [ ] `limit_req_zone` is declared in the `http` context.
- [ ] `limit_req` references the exact zone name.
- [ ] Key represents the client or group being limited.
- [ ] If behind a reverse proxy, Real IP trusts only verified proxies/CIDRs.
- [ ] Rate and burst are grounded in backend capacity and real traffic.
- [ ] Delay, `nodelay`, or `delay=N` behavior is explicitly chosen.
- [ ] Locations with custom `limit_req` declare all required zones.
- [ ] Evaluated impact on NAT, IPv6, and legitimate clients.
- [ ] Dry run is used prior to enforcement for major policy changes.
- [ ] Access log records `$limit_req_status` without sensitive tokens/cookies.
- [ ] `limit_req_status` matches API contract; clients apply backoff on 429.
- [ ] Distinguished request rate, concurrent connections, and bandwidth.
- [ ] Verified zone size, key counts, and error logs.
- [ ] Established whether rate limit is per-instance or requires cluster-wide quota.
- [ ] `nginx -t` succeeds before reload.

Official references:

- [Nginx — ngx_http_limit_req_module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html): `limit_req_zone`, `limit_req`, burst, delay, nodelay, dry run, status, and log level.
- [Nginx — ngx_http_limit_conn_module](https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html): limiting concurrent connections per key.
- [Nginx — ngx_http_core_module](https://nginx.org/en/docs/ngx_core_module.html): `limit_rate` and response transmission speed limits.
- [Nginx — ngx_http_realip_module](https://nginx.org/en/docs/http/ngx_http_realip_module.html): determining client address behind trusted proxies.
- [Nginx Community Blog — Rate Limiting with NGINX](https://blog.nginx.org/blog/rate-limiting-nginx): explaining leaky bucket, burst, and nodelay with examples.

**Remember:** `limit_req_zone` creates shared memory state by key and rate; `limit_req` applies the zone to routes. `burst` permits excess within bounds, `nodelay` forwards burst immediately, and `delay` sets a threshold before delaying starts. Verify the real client IP, run dry run, log `$limit_req_status`, and tune policies based on traffic and backend capacity.
