# Declaring limit_conn_zone and Applying limit_conn

A reverse proxy can receive a large number of simultaneous requests from a client or a group of clients. If one IP address opens too many active requests, the backend can exhaust workers, sockets, file descriptors, or memory. Nginx provides `limit_conn_zone` and `limit_conn` to track concurrent connections by a key and enforce limits per key.

`limit_conn` controls **the number of requests/connections being processed concurrently**, not the number of requests per second. For example, a limit of 10 for an IP means Nginx allows at most 10 requests to be processed concurrently under that key. When one request completes and is released from the active processing state, the next request can be accepted. This protects file-download endpoints, resource-intensive APIs, or upstreams with finite processing capacity.

This lesson belongs to the **Rate Limiting** chapter of the **NETWORK_PROXY_NGINX** module. You will declare shared memory zones, choose appropriate keys, apply limits per client IP and virtual host, understand behavior with HTTP/2/HTTP/3, handle Nginx behind load balancers/CDNs, control configuration inheritance, deploy dry-run, and test with concurrent requests.

After this lesson, you can:

- Explain the role of `limit_conn_zone` and `limit_conn`.
- Distinguish concurrent connection limiting from request rate limiting and bandwidth limiting.
- Choose keys by IP, virtual host, or a multi-dimensional combination.
- Explain why `$binary_remote_addr` is usually preferable to `$remote_addr`.
- Configure the correct client IP when Nginx sits behind a load balancer or CDN.
- Understand how limits are counted under HTTP/1.1, HTTP/2, and HTTP/3.
- Avoid `limit_conn` inheritance pitfalls in child locations.
- Use status codes, logs, and dry-run for controlled rollout.
- Test and diagnose rate/concurrency-limited conditions in a lab environment.

## 1. What Is Concurrent Connection Limiting?

### 1.1. Concurrency Differs from Request Rate

Distinguish three common limit types in Nginx:

| Mechanism | Controlled Quantity | Example |
|---|---|---|
| `limit_conn` | Number of requests/connections processed concurrently per key | One IP limited to at most 8 running requests |
| `limit_req` | Request rate over time | One IP averaging 5 requests/second |
| `limit_rate` | Response transfer rate to client | One download capped at 500 KB/s |

A client sending 100 very fast requests where each finishes immediately may never exceed the concurrency limit. Conversely, a client sending only 2 requests that each hold the connection open for a long time can occupy 2 slots for an extended duration.

`limit_conn` is suited for protecting resources held throughout request processing, such as:

- Large downloads or uploads.
- Report generation, export, or CPU-intensive query endpoints.
- Web endpoints that keep requests open for long periods.
- Backends with a finite number of concurrent workers.
- Preventing one tenant or client from monopolizing total service capacity.

### 1.2. What Does Nginx Count?

The HTTP limit connection module does not count every open TCP socket. A connection is counted only when:
1. A request is currently being processed by the server.
2. Nginx has finished reading the entire request header.

An idle keep-alive connection waiting for the client to send the next request does not continue to occupy a `limit_conn` slot. A client holding a connection open while sending request headers very slowly is also not counted yet until the headers complete; therefore, you must configure appropriate header read timeouts to control slow clients.

When an active request finishes, the state is updated and the slot can be freed. With HTTP/2 and HTTP/3, each concurrent request is counted as a separate connection for the purposes of this module, even though at the transport layer they may share a single TCP or QUIC connection.

### 1.3. Visual Example

Suppose a limit of 2 concurrent requests per IP is configured:

~~~text
Client 203.0.113.10
  Request A ───────────── processing ────────────── completed
  Request B ─────── processing ─────── completed
  Request C ── arrives while A and B still run ── rejected

When A completes:
  Request D ───────────── allowed if slot available
~~~

If A completes before C is evaluated, C can be accepted. The outcome depends on when the requests are processed, not merely the total number of requests sent over the entire session.

### 1.4. What limit_conn Does Not Solve

`limit_conn` is not:
- A server-wide limit on total open sockets.
- A requests-per-second rate limit.
- A download bandwidth limit.
- A limit on the number of connections from Nginx to upstreams.
- An authentication or user authorization mechanism.
- An automatic distributed limiter across multiple independent Nginx machines.

You must combine it with timeouts, request rate limits, body size limits, upstream controls, and system monitoring according to actual protection goals.

## 2. Structure of limit_conn_zone and limit_conn

### 2.1. Declaring a Shared Memory Zone

`limit_conn_zone` declares a shared memory area to store per-key counts:

~~~nginx
http {
    limit_conn_zone $binary_remote_addr zone=perip:10m;
}
~~~

Components:
- `$binary_remote_addr`: client IP identification key.
- `zone=perip:10m`: zone named `perip`, 10 MB capacity.
- `http` context: where `limit_conn_zone` is declared.

The memory area is shared among worker processes of the same Nginx instance. As a result, all workers see the same counter for a key rather than each worker counting separately.

This lesson uses the HTTP module `ngx_http_limit_conn_module` for web servers/reverse proxies. Nginx has a separate module `ngx_stream_limit_conn_module` for TCP/UDP proxies in the `stream` context; do not mix directives between the two modules.

The zone name must match consistently when referenced in `limit_conn`. Do not declare two different zones with the same name and incompatible sizes or purposes.

### 2.2. Applying Limits in server or location

After declaring the zone, apply the limit:

~~~nginx
http {
    limit_conn_zone $binary_remote_addr zone=perip:10m;

    server {
        listen 80;
        server_name app.example.test;

        location /download/ {
            limit_conn perip 2;
            proxy_pass http://download_backend;
        }
    }
}
~~~

`limit_conn perip 2` limits each key in the `perip` zone to at most 2 counted requests in this location. Requests exceeding the threshold are rejected with the default status 503, unless another `limit_conn_status` is configured.

`limit_conn` can be placed in `http`, `server`, or `location` context. Choose the configuration level so the policy applies to the exact scope of routes needing protection.

### 2.3. Multiple Limits Can Be Applied Simultaneously

A request can be subject to multiple limits, such as per-IP and aggregate virtual-host limits:

~~~nginx
http {
    limit_conn_zone $binary_remote_addr zone=perip:10m;
    limit_conn_zone $server_name zone=perserver:10m;

    server {
        server_name app.example.test;

        limit_conn perip 10;
        limit_conn perserver 100;

        location /download/ {
            proxy_pass http://download_backend;
        }
    }
}
~~~

A request must satisfy all applicable limits. In this example:
- One IP cannot have more than 10 requests in progress.
- All clients in the virtual host combined cannot exceed 100 requests in progress under the server name key.

A server-wide limit helps protect backends with finite total capacity, even when no single IP exceeds its individual quota.

### 2.4. Empty Keys Are Not Counted

If the key value is empty, Nginx does not record that request in the zone. This is useful when you want to exempt a group of requests, but can also inadvertently disable limiting if the key variable can become empty.

Verify that the key always has a value for requests needing protection. If using `map` to construct keys, define the default case explicitly and avoid letting unmatched clients accidentally fall into an empty key.

## 3. Choosing a Key for the Zone

### 3.1. Limiting by Client IP

Most common configuration:

~~~nginx
limit_conn_zone $binary_remote_addr zone=perip:10m;
~~~

`$binary_remote_addr` has a fixed size: 4 bytes for IPv4 and 16 bytes for IPv6. It uses less memory than the textual `$remote_addr` representation and is usually the right choice for IP keys.

Do not treat `$remote_addr` or `$binary_remote_addr` as a user identity. Many people can share a single public IP via NAT, corporate networks, campuses, or carrier-grade NAT. In that case, an IP quota applies to the entire group of users sharing the address seen by Nginx.

### 3.2. Limiting by Virtual Host

To cap total active requests within a virtual host:

~~~nginx
limit_conn_zone $server_name zone=per_vhost:10m;

server {
    server_name app.example.test;
    limit_conn per_vhost 120;
}
~~~

`$server_name` is the configured name of the server that accepted the request. It fits when you want to group requests by configured virtual host. If multiple aliases reside in the same server block, they typically share the same canonical server name; this works well if the quota is shared across aliases.

### 3.3. Combining Server and IP into One Key

You can build a composite key:

~~~nginx
limit_conn_zone "$server_name:$binary_remote_addr" zone=per_vhost_ip:20m;
~~~

With this, the same IP has separate quotas on each virtual host. For example, a client accessing `app.example.test` and `files.example.test` gets two distinct keys if the server names differ.

Use composite keys when policy genuinely requires isolating quotas across paired dimensions. Each extra dimension increases stored states, so calculate zone size and expected key counts accordingly.

Composite keys with multiple variables work on modern Nginx versions. Prior to Nginx 1.7.6, `limit_conn_zone` keys could only contain a single variable; check your version when operating older systems.

### 3.4. Avoid Keys Based on Client-Supplied Headers

Do not directly use headers such as `X-User-ID`, `X-Tenant-ID`, or `X-Forwarded-For` as keys if clients can set them themselves. Clients can continuously alter headers to create new keys, bypass quotas, or inflate state count in the zone.

If you want to limit by authenticated user or tenant:
- Identify a trusted identity source.
- Ensure the value is authenticated before the `limit_conn` module needs to evaluate the key.
- Do not trust client-supplied headers.
- Check the processing order of auth modules and `limit_conn`; variables set in later phases may not yet have values when `limit_conn` runs.
- If a trusted identity cannot be supplied at the right stage, use IP or enforce per-user quotas at a backend/API gateway capable of user authentication.

`auth_request_set` sets variables from an auth subrequest in the access phase; do not assume that variable is ready for `limit_conn` running in the preaccess phase. This is why execution phases must be verified before designing per-user quotas.

## 4. Nginx Behind a Load Balancer or CDN

### 4.1. $remote_addr May Be the Proxy Address

If clients connect directly to Nginx, `$remote_addr` is usually the client IP Nginx observes. However, if requests pass through a load balancer, ingress, or CDN, the TCP peer connecting to Nginx may be the intermediate proxy's IP.

Then, if you use:

~~~nginx
limit_conn_zone $binary_remote_addr zone=perip:10m;
~~~

all clients passing through the same proxy can collapse into one key. One user downloading a file could cause others to be rejected because Nginx thinks they share one IP.

### 4.2. Trust Only Allowlisted Proxies

If your infrastructure has trusted proxies, configure the Real IP module with the exact network ranges of those proxies:

~~~nginx
http {
    set_real_ip_from 192.0.2.0/24;
    set_real_ip_from 2001:db8:100::/48;

    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    limit_conn_zone $binary_remote_addr zone=perip:10m;
}
~~~

The CIDRs in the example are documentation-only addresses; replace them with the actual IP ranges of your managed load balancers/CDNs. With this configuration, Nginx only accepts the Real IP header from peers within the declared trusted ranges.

Note when building Nginx from source: `ngx_http_realip_module` is not built by default; you must enable `--with-http_realip_module`. For prepackaged binaries, check build flags with `nginx -V` and confirm Real IP directives are supported before applying.

With `real_ip_recursive on`, Nginx looks for the last untrusted address in the forwarded address chain sent across trusted proxies. You must understand the topology and how the load balancer writes the header so the result matches the intended client IP.

### 4.3. Do Not Trust X-Forwarded-For from Arbitrary Clients

Do not configure every address as a trusted proxy and do not treat headers sent directly from the Internet as client identity. If clients can set `X-Forwarded-For` themselves, they can change the key on every request to evade limits or create excessive states in the shared zone.

Verify these cases:
- Direct requests to Nginx from the Internet.
- Requests passing through an allowlisted load balancer/CDN.
- Requests passing through multiple consecutive proxies.
- Requests carrying forged `X-Forwarded-For` sent by clients.
- Requests bypassing the CDN yet still reaching the origin.

Trust only proxies verifiable via network boundaries, security groups, or firewalls. A matching header name alone never proves a trusted sender.

### 4.4. Verify the Address Nginx Actually Uses

In access logs, you can log both the peer address and the processed address for investigation. After enabling the Real IP module, `$remote_addr` is updated per configuration; `$realip_remote_addr` retains the original peer address prior to modification.

~~~nginx
log_format conn_ip_audit
    'client=$remote_addr peer=$realip_remote_addr '
    'conn_status=$limit_conn_status '
    'request="$request" status=$status';

access_log /var/log/nginx/conn-ip-audit.log conn_ip_audit;
~~~

If all users still show the same proxy IP, check the trusted proxy config, actual headers, proxy ordering, and whether requests arrive from a trusted peer before lowering limits.

## 5. HTTP/1.1, HTTP/2, HTTP/3, and Keep-Alive

### 5.1. HTTP/1.1

With HTTP/1.1, one connection typically handles one request at a time. Keep-alive allows reusing the connection for subsequent requests, but an idle keep-alive connection is not continuously counted toward `limit_conn`.

While a request is being processed, it occupies one slot under the key. If the same IP opens multiple connections and sends multiple concurrent requests, active requests accumulate under the key.

### 5.2. HTTP/2 and HTTP/3

HTTP/2 multiplexes multiple streams over one TCP connection; HTTP/3 multiplexes streams over QUIC. For `limit_conn`, each concurrent request is counted as a separate connection. Thus, a browser opening only one HTTP/2 connection to Nginx can still consume multiple slots when sending concurrent requests.

For example, if an IP has a limit of 4:
- One request processing: uses 1 slot.
- Four concurrent requests: uses all 4 slots.
- Fifth concurrent request: rejected if all four previous requests are still counted.

Do not interpret a limit of 4 as "only four TCP connections allowed." It is the count of active requests/concurrency tracked by the module per key.

### 5.3. Long Polling, Streaming, and WebSocket

Long-held requests can occupy slots for much longer:
- Long polling holds a request waiting for events.
- Server-Sent Events keep the response open to push events.
- Large uploads/downloads hold the request throughout transfer.
- WebSocket starts with an HTTP upgrade; the post-upgrade lifecycle has distinct connection characteristics and must be tested on your specific version/configuration.

If you apply a small limit to a location serving streaming or WebSocket, a single user can rapidly exhaust their own quota. Set limits based on endpoint behavior and separate locations if workloads differ.

Do not use `limit_conn` to replace HTTP/2 stream limits, worker counts, timeouts, or WebSocket session-limiting policies. Each mechanism controls a different resource layer.

### 5.4. Slow Headers and Timeouts

Because requests are counted only after Nginx finishes reading all headers, a client holding a connection open and sending headers very slowly may not consume a `limit_conn` slot during that phase. Set a reasonable `client_header_timeout`:

~~~nginx
http {
    client_header_timeout 10s;
}
~~~

10 seconds is just an example; choose based on client networks and application needs. Coordinate body read timeouts, upstream timeouts, and overall resource limits. Never raise timeouts indefinitely simply because `limit_conn` is active.

## 6. Configuration Inheritance and Multiple Policies

### 6.1. Critical Inheritance Rule

`limit_conn` directives are inherited from the outer level **only if the current level does not declare any `limit_conn` directives**.

Example:

~~~nginx
http {
    limit_conn_zone $binary_remote_addr zone=perip:10m;
    limit_conn_zone $server_name zone=perserver:10m;

    server {
        limit_conn perip 10;
        limit_conn perserver 100;

        location /api/ {
            # No limit_conn declared here:
            # both server-level policies are inherited.
            proxy_pass http://api_backend;
        }

        location /download/ {
            # Declaring only perip at this level drops both parent rules.
            limit_conn perip 2;
            proxy_pass http://download_backend;
        }
    }
}
~~~

In location `/download/`, declaring only `perip 2` causes both `perip 10` and `perserver 100` from `server` to not be inherited. If you want to change the per-IP threshold while retaining the server-wide limit, redeclare both:

~~~nginx
location /download/ {
    limit_conn perip 2;
    limit_conn perserver 100;

    proxy_pass http://download_backend;
}
~~~

This is an easy configuration mistake to overlook when adding a custom limit to one route.

### 6.2. Multiple Zones Simultaneously

One location can declare multiple `limit_conn` directives. Each limit is evaluated; requests must satisfy all of them:

~~~nginx
http {
    limit_conn_zone $binary_remote_addr zone=perip:10m;
    limit_conn_zone $server_name zone=perserver:10m;

    server {
        server_name app.example.test;

        location /api/ {
            limit_conn perip 12;
            limit_conn perserver 150;

            proxy_pass http://api_backend;
        }
    }
}
~~~

This example limits 12 running requests per IP and 150 concurrent requests across the virtual host. Real values must be grounded in backend capacity tests and normal traffic.

### 6.3. Zones Are Shared Within One Nginx Instance, Not Across a Cluster

Shared memory zones are shared across worker processes of the same Nginx instance. If there are four independent Nginx replicas behind a load balancer, each replica has its own counter.

Thus, a limit of 10 per IP on each replica can allow more than 10 total requests when traffic is spread across replicas. This is not a distributed quota.

If you need accurate cluster-wide or tenant-wide concurrency limits, you need a coordinating component with shared state at the system level, or limits enforced inside backends/services capable of cross-replica coordination.

## 7. Shared Zone Capacity and Operational Limits

### 7.1. Estimating Capacity

A zone stores state for each tracked key. Each state also includes internal metadata, so required capacity is more than just the IP bytes.

According to Nginx documentation, on 64-bit platforms, one MB of zone can hold approximately 16 thousand 64-byte states. Actual capacity depends on data structures, key counts, and overhead; treat this as an initial estimate rather than an exact quota.

Example:

~~~nginx
limit_conn_zone $binary_remote_addr zone=perip:20m;
~~~

A 20 MB zone holds far more keys than a 1 MB zone, yet should not be increased arbitrarily. Estimate:
- Concurrent IPs/tenants likely to appear.
- Rate at which new keys are created.
- Number of virtual hosts and separate zones.
- RAM allocated to Nginx and its workers.
- Logs and metrics when zones near exhaustion.

### 7.2. What Happens When a Zone Runs Out of Space?

If a shared memory zone runs out of room to create a new state, Nginx cannot continue tracking new keys and subsequent requests may receive errors. This is an operational incident to monitor, not an auto-expanding zone mechanism.

If logs show zone-full messages or state allocation errors:
1. Determine actual key counts and traffic volume.
2. Check for abnormally high-cardinality keys caused by client-modifiable inputs.
3. Increase zone size based on memory calculations.
4. Audit and remove unnecessary zones.
5. Re-verify after reload and monitor logs.

Do not use arbitrary headers or full URIs as keys merely to partition quotas; high-cardinality keys can exhaust zones rapidly.

### 7.3. Zone Names and Configuration Lifecycle

Zones are declared in the HTTP context and shared across workers. When changing zone size or structure, verify how Nginx handles shared memory zones during reload. Do not alter zone names or sizes in production without testing reload procedures and version compatibility.

## 8. Status, Logs, and Dry-Run Mode

### 8.1. Status When Exceeding Limits

By default, requests exceeding `limit_conn` receive HTTP 503 Service Unavailable. You can change the status:

~~~nginx
http {
    limit_conn_status 429;
}
~~~

429 Too Many Requests is often suitable when indicating the client exceeded a concurrency quota. Pick statuses consistent with your API contract and client retry behavior. Nginx does not automatically build a full retry policy or `Retry-After` simply because status 429 is set.

### 8.2. Adjusting Log Level

By default, rejections caused by `limit_conn` are logged at the `error` level. You can change this:

~~~nginx
http {
    limit_conn_log_level warn;
}
~~~

Available levels include `info`, `notice`, `warn`, and `error`. Pick a level sufficient for operations to detect limiting events without generating excessive log volume when normal traffic occasionally touches the threshold.

### 8.3. Dry-Run Before Hard Blocking

Starting in Nginx 1.17.6, dry-run mode can be enabled:

~~~nginx
http {
    limit_conn_dry_run on;
}
~~~

In this mode, Nginx still records requests exceeding the limit in the shared zone but does not reject them. This lets you observe real traffic to tune thresholds before turning on enforcement.

Rollout path:
1. Declare zones and candidate thresholds.
2. Enable `limit_conn_dry_run on`.
3. Log and measure threshold breaches by IP/route.
4. Tune thresholds to avoid blocking legitimate users.
5. Switch `limit_conn_dry_run off` to start rejecting over-limit requests.
6. Monitor 429/503 statuses, logs, and backend impact.

Dry-run does not replace load testing. It observes real traffic but does not prove the application can survive unprecedented traffic spikes.

### 8.4. Observing with the $limit_conn_status Variable

Starting in Nginx 1.17.6, the `$limit_conn_status` variable stores the evaluation result:
- `PASSED`: request did not exceed the limit.
- `REJECTED`: request exceeded the limit and was rejected.
- `REJECTED_DRY_RUN`: request exceeded the threshold in dry-run yet was still processed.

You can log this variable in the access log:

~~~nginx
log_format conn_limit_audit
    'time=$time_iso8601 client=$remote_addr '
    'host=$host uri="$uri" status=$status '
    'limit_conn=$limit_conn_status '
    'request_time=$request_time '
    'upstream_status="$upstream_status"';

access_log /var/log/nginx/conn-limit.log conn_limit_audit;
~~~

Do not log tokens, cookies, or sensitive data. When reading logs, distinguish requests rejected by Nginx prior to upstream proxying from errors returned by the backend.

## 9. Complete Sample Configuration

The example below limits concurrency per IP and across the virtual host, applying the policy only to file download routes. During observation, dry-run is enabled and the intended rejection status is 429.

~~~nginx
http {
    # Each client IP gets its own state.
    limit_conn_zone $binary_remote_addr zone=perip:20m;

    # All clients in the virtual host share one counter.
    limit_conn_zone $server_name zone=per_vhost:10m;

    # Observe before enabling enforcement.
    limit_conn_dry_run on;
    limit_conn_status 429;
    limit_conn_log_level warn;

    log_format conn_limit_audit
        'time=$time_iso8601 client=$remote_addr '
        'host=$host uri="$uri" status=$status '
        'limit_conn=$limit_conn_status '
        'request_time=$request_time '
        'upstream_status="$upstream_status"';

    access_log /var/log/nginx/conn-limit.log conn_limit_audit;

    upstream files_backend {
        server 10.90.0.21:8080;
        server 10.90.0.22:8080;
    }

    server {
        listen 443 ssl;
        server_name files.example.test;

        ssl_certificate     /etc/nginx/tls/files.fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/files.key;

        location ^~ /download/ {
            # At most 3 in-flight requests per IP.
            limit_conn perip 3;

            # At most 80 in-flight requests in the virtual host.
            limit_conn per_vhost 80;

            proxy_pass http://files_backend;
            proxy_read_timeout 120s;
        }

        location / {
            proxy_pass http://files_backend;
        }
    }
}
~~~

Backend addresses, hostnames, and certificate paths are illustrative values. With this configuration, only requests handled at `/download/` are subject to the two limits; location `/` declares no `limit_conn`, so it is not subject to these two limits.

When observation ends, change `limit_conn_dry_run on` to `off` so enforcement begins. If you want limits applied server-wide, place `limit_conn` directives in the `server` context and check inheritance rules in all child locations.

### 9.1. Why Use Two Zones?

Per-IP limits ensure a single client cannot occupy too many slots. Per-server limits protect the total capacity of the virtual host. With only a per-IP limit, hundreds of IPs could send requests simultaneously and still overload the backend.

### 9.2. Why Limit Only the Download Location?

Downloads usually hold requests open longer than metadata-read endpoints. You can assign distinct quotas by workload:
- `/download/`: lower concurrency quota due to long transfers.
- `/api/report/`: quota matched to report processing capacity.
- `/healthz`: usually does not need the same limits as downloads, though still needs abuse protection.
- `/ws/`: requires dedicated policies aligned with session lifecycle.

Never set a single threshold across every route when processing costs differ significantly.

## 10. Testing Concurrent Connection Limits

### 10.1. Verify Configuration Before Testing

Before reloading, run:

~~~bash
sudo nginx -t
sudo nginx -T
~~~

Confirm:
- Zones are declared in the HTTP context.
- Zone names in `limit_conn` match declared zone names.
- The test location is actually selected.
- Thresholds and status match targets.
- Real IP trusts only required proxy ranges.
- Dry-run is enabled or disabled matching the test phase.

### 10.2. Generate Requests Held Open Long Enough

To observe concurrency, the lab endpoint must respond slowly enough for multiple requests to coexist. You can use a large test file or an endpoint simulating slow downloads. Example of a client-throttled request:

~~~bash
curl --limit-rate 10k -o /dev/null \
  https://files.example.test/download/test-large.bin
~~~

Open multiple terminals or use a load generator to send concurrent requests. Never use production endpoints or sensitive files for testing.

### 10.3. Sending Multiple Concurrent Requests

If ApacheBench is installed:

~~~bash
ab -n 20 -c 5 https://files.example.test/download/test-large.bin
~~~

In this example, 20 requests are sent with a target concurrency of 5. If the threshold is 3 and responses take long enough, some requests may be rejected while three other requests occupy the slots.

If using `hey`:

~~~bash
hey -n 20 -c 5 https://files.example.test/download/test-large.bin
~~~

Results depend on endpoint processing time. With overly fast responses, requests can finish one after another before exceeding the threshold; use a lab endpoint with steady latency to observe clearly.

### 10.4. Testing HTTP/2

If Nginx supports HTTP/2 and the client has suitable tooling, you can use `h2load` to create multiple streams over one connection:

~~~bash
h2load -n 30 -c 1 -m 10 https://files.example.test/download/test-large.bin
~~~

`-c 1` creates one client connection and `-m 10` allows multiple concurrent streams. This demonstrates that `limit_conn` counts each concurrent request rather than merely counting TCP connections. Tool version and TLS/ALPN support can affect results.

### 10.5. Comparing Dry-Run and Enforcement

Run two test passes against the same endpoint and concurrency:
1. Enable `limit_conn_dry_run on` and observe that responses are still processed despite exceeding the threshold.
2. Disable dry-run with `limit_conn_dry_run off` and repeat the same load.
3. Compare status codes, the `$limit_conn_status` variable, and access/error logs.
4. Confirm rejected requests do not reach upstream.
5. Lower concurrency below the threshold and confirm requests are accepted.

Do not judge success by a single status code alone. Verify that concurrent requests are genuinely held open, keys are identified properly, and over-limit requests are classified as expected.

### 10.6. Testing Multiple Clients and NAT

Test from:
- Two different public IPs.
- Two machines inside the same NAT network.
- Two clients behind the same load balancer.
- Direct-to-origin client and via-CDN client if architecture permits.

If multiple clients behind the same NAT are limited as a group, that is a consequence of IP-based quotas. Adjust thresholds or choose another key only after confirming client boundaries and quota-bypass risks.

## 11. Diagnosing Common Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| One client gets 429/503 despite sending few requests | Multiple long-running requests or multiple users sharing NAT | Inspect concurrency, remote address, and request duration |
| All clients behind CDN collapse into one quota | Real IP unconfigured or wrong trusted proxy | Inspect peer, client IP, `set_real_ip_from`, and headers |
| Clients change `X-Forwarded-For` to bypass quota | Trusting headers from untrusted peers | Trust only proxy CIDRs and restrict direct paths to origin |
| Multiple locations have different thresholds yet one rule vanishes | Child location has `limit_conn`, stopping parent rule inheritance | Inspect all `limit_conn` directives in `nginx -T` |
| Single HTTP/2 TCP connection still hits limits | Each concurrent request is counted separately | Check active stream count |
| Idle keep-alive does not raise quota usage | Request finished and connection is idle | Normal module behavior |
| Slow request headers are not counted | Nginx has not finished reading request headers | Check `client_header_timeout` and logs |
| Dry-run logs over-limit yet responses succeed | Dry-run is enabled | Check `limit_conn_dry_run` and `limit_conn_status` |
| Missing `limit_conn_status` variable | Nginx older than 1.17.6 or log format omits variable | Check version and log configuration |
| Zone full or cannot allocate new state | Zone too small or key cardinality too high | Inspect error logs, sizing, and key source |
| Server-wide limit does not work | Server name key unexpected or location does not inherit rule | Check `server_name`, zone, and location matching |
| Replicas behind LB exceed intended total quota | Each Nginx instance has its own shared zone | Use distributed quotas at an appropriate layer if cluster-wide limits are needed |
| `unknown directive "limit_conn_zone"` | HTTP `limit_conn` module not built/loaded or directive in wrong context | Check `nginx -V`, loaded modules, and `http` context |
| Zone name not found or mismatched | `limit_conn` references undeclared or misspelled name | Compare names in `limit_conn_zone` and `limit_conn` |
| Duplicate zone name config with different sizes | Included files declare same zone name inconsistently | Find all zone declarations in `nginx -T` and keep one consistent definition |

### 11.1. Distinguishing Nginx-Blocked Requests from Upstream Errors

When `limit_conn` rejects a request, Nginx generates the response per configuration and the request is not forwarded upstream. When the backend returns 429/503, the request reached upstream and the status came from the backend.

Log `$status` and `$upstream_status` together in the access log. Cross-reference error logs containing zone limit messages to pinpoint which layer originated the error.

### 11.2. Never Raise Quotas Just to Mask Errors

If the backend is frequently overloaded, raising `limit_conn` can allow even higher concurrency and worsen the incident. Before raising it, check:
- CPU, memory, file descriptors, and sockets.
- Upstream processing time.
- Backend worker/connection pool counts.
- Which requests hold slots unusually long.
- Ratio of legitimate traffic to automated traffic.
- Whether caching, queuing, or rate limiting is needed at another layer.

## 12. Deployment Checklist

Before enabling enforcement:

1. Is the goal clearly concurrency, not confused with request rate or bandwidth?
2. Is the zone declared in the HTTP context?
3. Does the key accurately represent the client or virtual host?
4. Can the key be empty or have unbounded cardinality?
5. Is `$binary_remote_addr` used for IP keys where appropriate?
6. If behind a CDN/load balancer, does Real IP trust only verified proxy CIDRs?
7. Are HTTP/2/3 and streaming accounted for in thresholds?
8. Do download, upload, report, long polling, and WebSocket endpoints have dedicated suitable quotas?
9. Have `limit_conn` inheritance rules in child locations been audited?
10. Is zone size adequate for expected key counts and available RAM?
11. Do status 429/503 and log level match the client/API contract?
12. Was dry-run used to observe before hard blocking?
13. Does the access log include `$limit_conn_status`, `status`, and `upstream_status`?
14. Can the backend be accessed directly bypassing the proxy?
15. If running multiple Nginx replicas, is it understood that limits are local per instance?
16. Have multiple clients, concurrent requests, and NAT been tested?
17. Are dashboards/alerts in place for rejections, zone exhaustion, and upstream saturation?
18. Are threshold change, reload, and rollback procedures established?

## 13. Practice Exercises and Self-Check

1. Explain the difference between `limit_conn`, `limit_req`, and `limit_rate`.
2. Write a `limit_conn_zone` configuration by client IPv4/IPv6 using `binary_remote_addr`.
3. Explain the role of zone name and shared memory size.
4. Why is `limit_conn_zone` only declared in the `http` context?
5. Write a location allowing at most 2 concurrent requests per IP.
6. Write two zones to limit concurrency per IP and per virtual host.
7. Why are empty keys not counted in `limit_conn_zone`?
8. Compare `$remote_addr` and `$binary_remote_addr` in format and memory usage.
9. Nginx sits behind a CDN. How should Real IP be configured to quota by client?
10. Why should `X-Forwarded-For` never be trusted from arbitrary Internet requests?
11. Why can a single HTTP/2 TCP connection occupy multiple `limit_conn` slots?
12. Does an idle keep-alive connection continue to occupy a slot?
13. Why are slow request headers not yet counted toward `limit_conn`?
14. When should `client_header_timeout` be combined?
15. Explain `limit_conn` inheritance rules from `server` down to `location`.
16. A location has its own `limit_conn`. How do you also keep the server's per-IP limit?
17. Is a shared memory zone shared across multiple independent Nginx replicas?
18. Approximately how many states can one MB of zone store on a 64-bit platform per Nginx documentation, and why is this only an estimate?
19. By default, what status does a request exceeding `limit_conn` receive? When do you choose 429?
20. How does `limit_conn_dry_run` work and in which version was it introduced?
21. Explain the three values `PASSED`, `REJECTED`, and `REJECTED_DRY_RUN`.
22. Write an access log capturing client IP, `limit_conn_status`, and `upstream_status` without logging credentials.
23. Design a concurrency test of 5 requests against a limit of 2 and a slow-processing endpoint.
24. A group of office employees behind the same NAT gets limited. How would you investigate and adjust the policy?
25. When one Nginx replica is limited to 10 requests/IP yet the system has 4 replicas, why can total quota exceed 10?

When completing the lab, record **zone/key**, **thresholds**, **verified client IP**, **concurrent request count**, **HTTP status**, **limit_conn_status**, **upstream_status**, and processing time. Use non-sensitive test load data. The goal is to prove limits are counted accurately per key, do not mistakenly block legitimate clients, and protect backend processing capacity.

## 14. References

- [Nginx HTTP limit_conn module](https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html)
- [Nginx Stream limit_conn module](https://nginx.org/en/docs/stream/ngx_stream_limit_conn_module.html)
- [Nginx Real IP module](https://nginx.org/en/docs/http/ngx_http_realip_module.html)
- [Nginx HTTP/2 module](https://nginx.org/en/docs/http/ngx_http_v2_module.html)
- [Nginx HTTP limit_req module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html)
