# Size Units, Time Units, and Reading Nginx Configuration Limits

## 1. Why Read Units on a Per-Directive Basis?

When configuring Nginx as a web server or reverse proxy, many lines pair a number with a short suffix:

```nginx
client_max_body_size 10m;
proxy_read_timeout 60s;
limit_req_zone $binary_remote_addr zone=per_ip:10m rate=60r/m;
proxy_cache_path /var/cache/nginx/public
                 keys_zone=public:20m max_size=2g inactive=30m;
```

Here, **`10m` in `client_max_body_size` is 10 MiB**, whereas **`30m` in `inactive` is 30 minutes**; `60r/m` means 60 requests per minute. Although all three contain the letter `m`, they measure three entirely different quantities.

This lesson belongs to the **Configuration** chapter of the **NETWORK_PROXY_NGINX** module. Understanding units helps learners configure Nginx as a web server, reverse proxy, virtual host, `location`, `upstream`, TLS/HTTPS endpoint, and predictable request limiter. This reading skill is equally valuable when managing caching, WebSocket, gRPC, logging, diagnosing timeouts, and setting resource limits in front of backends.

**First principle:** there is no single universal interpretation for numbers in Nginx. Read the **directive name, parameter position, context, and supported syntax** before converting values.

After this lesson, learners can:

- Distinguish bytes, KiB, MiB, GiB; seconds, milliseconds, minutes, hours, and special units.
- Understand bare numbers without suffixes and `0` according to each directive.
- Calculate HTTP request body, buffer, cache, rate, connection, and timeout limits.
- Read multi-tier `http`, `server`, and `location` configurations without mistaking declared values for effective values.
- Use HTTP tests and Nginx logs to verify whether a limit works as intended.

## 2. Size Units: Bytes, k, m, and g

Many Nginx directives measuring **data size** accept an integer in bytes and may support suffixes:

| Notation | Binary value | Conversion example | Notes |
| --- | ---: | --- | --- |
| `1024` | 1,024 bytes | 1 KiB | When directive accepts byte size |
| `1k` or `1K` | 1,024 bytes | 1 KiB | `k` normally denotes multiples of 1,024 |
| `1m` or `1M` | 1,048,576 bytes | 1 MiB | Only when directive takes **size** |
| `1g` or `1G` | 1,073,741,824 bytes | 1 GiB | Used when the specific directive supports `g` |
| `512k` | 524,288 bytes | 512 KiB | Not 512,000 bytes |
| `10m` | 10,485,760 bytes | 10 MiB | Not 10,000,000 bytes |

Supported suffixes **depend on each directive's value parser**. For instance, `max_size=2g` is common for disk caches; do not assume every size directive accepts `g`.

Letters `b`/`B` or `MB` are not arbitrary suffixes you can append to any Nginx directive. Use the exact syntax documented for the directive being configured.

### Distinguishing `MiB` and `MB`

In measurement:

- **1 MiB** = 2²⁰ bytes = 1,048,576 bytes.
- **1 MB** (decimal) = 10⁶ bytes = 1,000,000 bytes.

Therefore, an Nginx threshold `client_max_body_size 10m;` equals roughly **10.49 decimal MB**, while an upload product advertised as "10 MB" might measure in decimal MB. When displaying upload limits in a UI, specify the unit clearly to avoid disputes near the boundary.

### Two Places Using `m` with Completely Different Meanings

```nginx
client_max_body_size 20m;   # 20 MiB per request body
proxy_read_timeout 20m;     # 20 minutes waiting between reads from upstream
```

Reading `m` mechanically produces massive misconfigurations: `20m` in a timeout is **60 times** longer than `20s`, while `20m` in size is **1,024 times** larger than `20k`.

## 3. Time Units and the Case-Sensitivity Trap

Many Nginx directives accepting time intervals support these suffixes:

| Suffix | Time meaning | Example |
| --- | --- | --- |
| `ms` | milliseconds | `200ms` = 0.2 seconds |
| `s` | seconds | `30s` = 30 seconds |
| `m` | minutes | `2m` = 120 seconds |
| `h` | hours | `1h` = 3,600 seconds |
| `d` | days | `1d` = 24 hours |
| `w` | weeks | `1w` = 7 days |
| `M` | 30-day month convention | `1M` = 30 days |
| `y` | 365-day year convention | `1y` = 365 days |

**`m` differs from `M` in time contexts.** `1m` is one minute, whereas `1M` is a 30-day month. Yet in a size directive, `1m` and `1M` both mean one MiB. The directive's context always dictates how to read it.

Examples:

```nginx
proxy_connect_timeout 5s;
proxy_read_timeout 1m;
client_body_timeout 30s;
keepalive_timeout 65s;
```

Some time parsers support compound expressions like `1h30m`; however, check the syntax and resolution allowed by the specific directive. Writing a single clear unit (`90m`) is usually easier to read and review.

### What Unit Does a Bare Number Have?

There is no rule that "all bare numbers are milliseconds." Many timeout directives interpret bare numbers as **seconds**:

```nginx
proxy_read_timeout 60;      # 60 seconds
proxy_read_timeout 60s;     # 60 seconds; more self-documenting
```

Meanwhile, count or size directives interpret bare numbers in their own units, for example:

```nginx
worker_connections 1024;    # number of connections a worker can open
client_max_body_size 1024;  # 1,024-byte request body
listen 8080;                # TCP port number, not duration
```

Some time directives support millisecond resolution while others accept only seconds; check the specific documentation before using `ms`. Writing `60000` in a directive expecting seconds while intending "60 seconds" turns it into **60,000 seconds**.

## 4. Vocabulary: Which Limit Is Being Measured?

When encountering a directive with a number, first determine which category it belongs to:

| Limit category | Example | Unit/subject | Question to answer |
| --- | --- | --- | --- |
| Request body | `client_max_body_size 16m` | Max body bytes | Will a single upload be accepted? |
| Buffer | `proxy_buffers 8 16k` | Count × size per buffer | How is data buffered in memory? |
| Timeout | `proxy_read_timeout 60s` | Wait interval for I/O operation | Wait between which events? |
| Cache storage | `max_size=2g` | Cache size on disk | Will cache exceed cleanup threshold? |
| Cache metadata | `keys_zone=public:20m` | Shared RAM for index | Is there enough space for metadata? |
| Request rate | `rate=10r/s` | Requests per second per key | Average request arrival rate? |
| Concurrent connections | `limit_conn perip 10` | Concurrent connections/requests per zone | How many active exchanges simultaneously? |
| Bandwidth | `limit_rate 512k` | Bytes/second per request | How fast is the response transmitted? |
| Worker capacity | `worker_connections 1024` | Connections a worker can open | What bounds concurrency? |
| HTTP status | `limit_req_status 429` | HTTP status code | Which code does Nginx return on rejection? |

Do not compare `client_max_body_size 10m` with `limit_rate 10m` by number alone: the first is **total bytes in one request body**, while the second is **bytes per second when sending a response**.

## 5. Request Body and Buffer Limits

### `client_max_body_size`

```nginx
server {
    listen 8080;
    server_name upload.example.test;

    client_max_body_size 16m;

    location /upload/ {
        proxy_pass http://127.0.0.1:3000;
    }
}
```

`client_max_body_size 16m;` caps the **HTTP request body**, not response size, network throughput, or number of stored files. For request bodies exceeding the limit, Nginx typically returns **`413 Content Too Large`** (historically `413 Request Entity Too Large`). Depending on incoming data and how the client sends it, Nginx may detect this via `Content-Length` or while reading the body.

Browsers and backend applications also enforce their own limits: Nginx permitting 16 MiB **does not guarantee** the backend accepts 16 MiB. If the backend allows only 8 MiB, requests below Nginx's limit can still be rejected by the backend.

A value of `0` specifically for **`client_max_body_size`** disables request body size checking for that directive:

```nginx
client_max_body_size 0;
```

This is not a safe default for every upload endpoint. You still must manage disk space, runtime limits, timeouts, body parsing, and backend protection; `0` in another directive can mean something completely different.

### Buffer Sizes Are a Separate Mechanism

```nginx
client_body_buffer_size 32k;

proxy_buffer_size 8k;
proxy_buffers 8 16k;
```

- `client_body_buffer_size 32k`: buffer size used when reading request bodies; if the body exceeds it, Nginx may spill to temporary files depending on handling.
- `proxy_buffer_size 8k`: buffer size for the first part of a response received from upstream.
- `proxy_buffers 8 16k`: configures **8 buffers of 16 KiB each**, totaling 128 KiB for that pool; this is not "8 × 16 bytes."
- Buffers do not impose an absolute limit on HTTP response size. When buffering is on, Nginx can write excess data to temporary files depending on directives and conditions.

Buffers that are too small increase disk writes or cause errors if upstream headers exceed buffer capacity; buffers that are too large increase RAM pressure under high concurrency. Measure response profiles, connection counts, and spill-to-disk behavior before raising them across the board.

### Some Buffer Directives Take Two Different Types of Values

```nginx
large_client_header_buffers 4 8k;
```

`4` is the **buffer count**, and `8k` is the **size of one buffer**. With this directive, a single request line or single large header field must fit within a single buffer, so you cannot simply treat `4 × 8 KiB` as the maximum size for *one* header field.

## 6. Timeouts: Ask "Waiting Between Which Two Operations?"

In a reverse proxy, a timeout does not always cap the duration of **the entire request**.

| Directive | Example | Trigger point | Practical interpretation |
| --- | --- | --- | --- |
| `client_header_timeout` | `10s` | Reading headers from client | Wait for client to send full headers within limit |
| `client_body_timeout` | `30s` | Reading body from client | Wait between consecutive body reads, not total upload duration by default |
| `proxy_connect_timeout` | `5s` | Nginx connecting to upstream | Limit on establishing connection to backend |
| `proxy_send_timeout` | `30s` | Nginx sending request to upstream | Wait between consecutive request writes, not total upload time by default |
| `proxy_read_timeout` | `60s` | Nginx receiving response from upstream | Wait between consecutive upstream reads, not total response timeout |
| `send_timeout` | `30s` | Nginx sending response to client | Wait between consecutive client writes |
| `keepalive_timeout` | `65s` | Keeping client connection open after request | Idle timeout for keep-alive connections |
| `ssl_session_timeout` | `10m` | Reusing TLS session | Configured session reuse lifetime |

### Example: Does a Two-Minute Response Necessarily Exceed `proxy_read_timeout 60s`?

No. If the backend streams data continuously and **no gap between consecutive reads exceeds 60 seconds**, Nginx can complete a response lasting two minutes or longer. However, if upstream sends no data for more than 60 seconds since the previous read, Nginx times out and returns an error or closes the connection depending on processing stage.

Keep this in mind when proxying long-running reports, streaming events, WebSockets, or slow HTTP APIs.

### Example: A Long Total Upload Does Not Violate `client_body_timeout`

A client uploading a large file over a slow yet steady link may finish after several minutes despite `client_body_timeout 30s`, provided no pause between body reads exceeds the threshold. Limiting **total request duration** requires appropriate mechanisms at the application, load balancer, or architectural tier.

### Caution When Changing Timeouts

- Raising `proxy_read_timeout` helps legitimate long requests, yet holds connections open longer against hung backends.
- Lowering timeouts detects slow upstreams faster, yet breaks legitimately slow/streaming requests.
- Nginx timeouts are only one tier: CDNs, load balancers, ingress, applications, and clients each have their own limits.
- WebSocket/gRPC paths require tuning timeouts and keepalives for their protocol's traffic patterns instead of copying numbers from short HTTP APIs.

## 7. Request Rate Limiting: `limit_req_zone` and `limit_req`

Nginx uses `ngx_http_limit_req_module` to control **request processing rate per key**. Typically, the key is a reliably determined client IP.

Example:

```nginx
http {
    limit_req_zone $binary_remote_addr zone=req_per_ip:10m rate=10r/s;

    server {
        listen 8080;

        location /api/ {
            limit_req zone=req_per_ip burst=20 nodelay;
            limit_req_status 429;
            proxy_pass http://127.0.0.1:3000;
        }
    }
}
```

How to read this accurately:

- `$binary_remote_addr`: IP-based key; actual address depends on intermediate proxies and trusted Real IP config.
- `zone=req_per_ip:10m`: allocates **10 MiB of shared memory** for per-key limit state. `10m` is **not** 10 minutes or 10 requests.
- `rate=10r/s`: average rate limit of **10 requests/second per key**.
- `burst=20`: allows a burst excess tracked by the limiter's leaky-bucket accounting, not "permanently adding 20 requests/second."
- `nodelay`: excess requests within the burst budget are processed immediately while still updating limit state; requests beyond the budget are rejected.
- `limit_req_status 429`: selects HTTP 429 when `limit_req` rejects a request. The module default is another code (usually 503) if unset.

Nginx uses a **leaky bucket** algorithm; accepted requests at a given instant can exceed `rate` thanks to `burst`. Do not treat `rate=10r/s` as a rigid "strictly 10 requests per calendar second" counter regardless of arrival history.

### `r/s` vs `r/m`

| Example | Meaning | Equivalent average rate |
| --- | --- | --- |
| `rate=10r/s` | 10 requests/second | 600 requests/minute |
| `rate=60r/m` | 60 requests/minute | 1 request/second |
| `rate=120r/m` | 120 requests/minute | 2 requests/second |

`r/m` means requests **per minute**, not "requests per MiB." Nor can you write `rate=1m` expecting "one million requests"; rate syntax is specific to the directive.

You can observe limiter behavior before blocking traffic with `limit_req_dry_run on;` on supported versions and inspecting logs; remember dry-run mode does not reject requests like enforcement mode.

### Keys and Replica Count Affect Effective Limits

When Nginx sits behind a CDN or load balancer, `$remote_addr` may be the upstream proxy's IP. Using that directly as the key lumps all clients together. Configure `set_real_ip_from` and real-IP header (`real_ip_header`) **only for trusted proxies**, since arbitrary client headers can be spoofed.

With multiple independent Nginx instances, each instance maintains its own `limit_req_zone` state. A 10 r/s limit **per instance** does not automatically equal 10 r/s **cluster-wide**. Cluster-wide rate limiting requires additional architecture.

## 8. Connection Count and Bandwidth Limits

### `limit_conn` Measures Concurrency, Not Requests Per Second

```nginx
http {
    limit_conn_zone $binary_remote_addr zone=conn_per_ip:10m;

    server {
        listen 8080;

        location /download/ {
            limit_conn conn_per_ip 10;
            limit_conn_status 429;
            proxy_pass http://127.0.0.1:3000;
        }
    }
}
```

- `zone=conn_per_ip:10m`: **10 MiB shared RAM zone** storing per-key state.
- `limit_conn conn_per_ip 10`: enforces a limit of **10 concurrent connections** counted per module rules for the same key.
- Concurrency differs from `rate=10r/s`. A client can send many short requests within one second while keeping very few concurrent connections; conversely, a client holding many slow requests open can exceed concurrency limits even at a low request rate.

`limit_conn` only counts connections once Nginx has processed the request to the relevant stage (after reading request headers). With HTTP/2 and HTTP/3, concurrent streams over a single transport connection may be counted individually per module rules; thus "10 connections" does not trivially translate to "10 TCP sockets."

### `limit_rate` Measures Bytes Per Second

```nginx
location /download/ {
    limit_rate_after 1m;
    limit_rate 512k;
}
```

- `limit_rate_after 1m`: begins rate-limiting after transmitting the specified amount of response data (here 1 MiB).
- `limit_rate 512k`: caps response transmission speed at roughly **512 KiB/second per request** (524,288 bytes/second).
- This is not **512 kilobits/second**. Converted to bits/second: 512 KiB/s × 8 ≈ 4.19 Mbit/s decimal.

Because `limit_rate` applies **per request**, a client opening multiple parallel downloads achieves higher aggregate bandwidth than the per-request threshold. Controlling aggregate bandwidth per client or cluster requires appropriate network-layer controls.

## 9. Worker Resource Limits: Connection Count Is Not RAM Size

Example in main/events context:

```nginx
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    keepalive_timeout 65s;
}
```

- `worker_processes auto` lets Nginx choose worker count from detected CPU resources; **`auto` is not a size or time unit**.
- `worker_connections 1024` caps the connections **each worker** can open (including upstream connections and other worker-managed connections), not HTTP requests/second.
- Effective capacity is further constrained by OS file descriptors, `worker_rlimit_nofile`, CPU/RAM, TLS overhead, and sockets required per request.

Do not infer that 4 workers × 1,024 connections = 4,096 guaranteed concurrent reverse-proxy clients. A proxied request may consume **one client connection and one upstream connection**, alongside keep-alive connections and other resources. Actual client concurrency can be lower than simple multiplication.

## 10. Cache: Distinguishing RAM, Disk, Retention Time, and Entry Count

A common reverse-proxy cache configuration:

```nginx
proxy_cache_path /var/cache/nginx/public
                 levels=1:2
                 keys_zone=public_cache:20m
                 max_size=2g
                 inactive=30m
                 use_temp_path=off
                 manager_threshold=200ms
                 manager_sleep=50ms
                 loader_threshold=200ms;
```

How to read each parameter:

| Parameter | Value | Quantity | Effect |
| --- | --- | --- | --- |
| `keys_zone=public_cache:20m` | 20 MiB | Shared RAM | Stores cache entry metadata/index |
| `max_size=2g` | 2 GiB | Disk cache capacity | Cache manager prunes per policy when needed |
| `inactive=30m` | 30 minutes | Unaccessed time | Unused entries may be evicted |
| `manager_threshold=200ms` | 200 milliseconds | Time limit per cleanup pass | Throttles cache manager work |
| `manager_sleep=50ms` | 50 milliseconds | Pause between passes | Throttles cleanup frequency |
| `loader_threshold=200ms` | 200 milliseconds | Time limit per metadata load pass | Throttles cache loader |

**`keys_zone` and `max_size` are two separate resources.** 20 MiB for metadata does not cap response payload storage at 20 MiB. Cached payloads reside primarily in files on disk.

**`inactive` is not response TTL.** For example:

```nginx
location /public/ {
    proxy_pass http://127.0.0.1:3000;
    proxy_cache public_cache;
    proxy_cache_valid 200 10m;
}
```

`proxy_cache_valid 200 10m` sets a 10-minute freshness lifetime for 200 responses where headers/policies do not override or forbid caching; `inactive=30m` governs when rarely accessed entries can be purged from cache, even if still fresh.

`max_size` is also not an instantaneously enforced hard quota: Nginx's cache manager deletes files in periodic passes, so disk usage may temporarily exceed the threshold. Monitor filesystem utilization in operations rather than relying solely on `max_size`.

### Cache Units Do Not Use a Single System

Inside the same `proxy_cache_path` directive:

- `keys_zone=:20m` is **MiB of RAM**.
- `max_size=2g` is **GiB on disk**.
- `inactive=30m` is **minutes**.
- `manager_sleep=50ms` is **milliseconds**.

Reading the entire line with "m means mega" will get at least one parameter wrong.

## 11. Context and Inheritance: Finding the Actually Effective Value

A directive may appear across multiple contexts. For directives supporting multi-level placement, values set inside `location` usually take precedence over values inherited from `server` or `http`, subject to each directive/module's rules.

```nginx
http {
    client_max_body_size 4m;
    proxy_read_timeout 30s;

    server {
        listen 8080;
        server_name api.example.test;

        client_max_body_size 8m;

        location /api/ {
            proxy_pass http://127.0.0.1:3000;
            proxy_read_timeout 90s;
        }

        location /upload/ {
            client_max_body_size 32m;
            proxy_pass http://127.0.0.1:3000;
        }
    }
}
```

With this example:

| Request to Nginx | Expected body limit | Expected proxy read timeout |
| --- | --- | --- |
| `/api/items` | 8 MiB, from `server` | 90 seconds, from `location /api/` |
| `/upload/file` | 32 MiB, from `location /upload/` | 30 seconds, inherited from `http` |
| Another `server` without overrides | 4 MiB, if inherited | 30 seconds, if inherited |

This explains the specific directives in this example. **Do not generalize that all Nginx directives inherit identically.** For example, `limit_req` has its own inheritance rule: parent rules are inherited only if the current level declares none. `proxy_cache_path` is declared in `http`; do not move it as-is into `location`.

**Effective placement also depends on virtual host and `location` selection algorithms.** If a request lands on the default `server`, gets rewritten, or matches a higher-priority regex `location`, the effective limit may not be the line you were looking at. When diagnosing, verify included files, hostname, port, and selected `location`.

## 12. A Practical Configuration Focused on Units

The following lab assumes an HTTP backend running on `127.0.0.1:3000` and Nginx configured with appropriate read/write permissions for cache directories. The configuration illustrates the `http` level—**do not paste an entire `http { ... }` block into a file already included inside `http`**.

```nginx
http {
    # Zone size is in MiB of RAM; rate is in requests/second.
    limit_req_zone $binary_remote_addr zone=api_per_ip:10m rate=5r/s;
    limit_conn_zone $binary_remote_addr zone=conn_per_ip:10m;

    # Cache metadata in RAM, payloads on disk, inactive is time.
    proxy_cache_path /var/cache/nginx/public
                     levels=1:2
                     keys_zone=public_cache:20m
                     max_size=1g
                     inactive=20m
                     use_temp_path=off;

    log_format limit_diag
        '$remote_addr "$request" status=$status '
        'request_time=$request_time '
        'upstream_time=$upstream_response_time '
        'cache=$upstream_cache_status';

    server {
        listen 8080;
        server_name limits.example.test;

        access_log /var/log/nginx/limits-access.log limit_diag;
        error_log  /var/log/nginx/limits-error.log warn;

        client_max_body_size 16m;
        client_header_timeout 10s;
        client_body_timeout 30s;
        keepalive_timeout 65s;

        location /api/ {
            proxy_pass http://127.0.0.1:3000;

            proxy_connect_timeout 5s;
            proxy_send_timeout 30s;
            proxy_read_timeout 60s;

            limit_req zone=api_per_ip burst=10 nodelay;
            limit_req_status 429;
            limit_conn conn_per_ip 20;
            limit_conn_status 429;
        }

        location /public/ {
            proxy_pass http://127.0.0.1:3000;

            proxy_cache public_cache;
            proxy_cache_key "$scheme$host$request_uri";
            proxy_cache_valid 200 10m;
            proxy_cache_valid 404 30s;

            # Do not share cached responses carrying client auth credentials.
            proxy_cache_bypass $http_authorization $http_cookie;
            proxy_no_cache    $http_authorization $http_cookie;
        }

        location /download/ {
            proxy_pass http://127.0.0.1:3000;
            limit_rate_after 1m;
            limit_rate 512k;
        }
    }
}
```

**Reading by resource group:**

1. `16m` in `client_max_body_size` is the maximum **request body** size.
2. `10s`, `30s`, `65s`, `5s`, and `60s` are **durations**; each timeout measures a specific wait interval.
3. `10m` and `20m` in `keys_zone`/`zone` are **RAM for metadata/state**.
4. `1g` is the **target disk cache limit**; `20m` in `inactive` is **20 minutes**.
5. `5r/s` is **requests/second per key**; `burst=10` is the **excess request burst allowance** under limiter rules.
6. `limit_conn ... 20` is the **concurrency limit per key**.
7. `limit_rate 512k` is **512 KiB/second per request**; `limit_rate_after 1m` is the data threshold before throttling starts.

The example intentionally separates `/api/`, `/public/`, and `/download/` to show limits applied per `location`. In production, add TLS/HTTPS rules, virtual hosts, header policies, and backend-specific safeguards.

### Checking the Loaded Configuration

```bash
sudo nginx -t
sudo nginx -T
```

Reload only if configuration validation succeeds:

```bash
sudo systemctl reload nginx
```

`nginx -T` prints the entire effective configuration, useful with `include`s and multiple virtual hosts; output may contain sensitive operational data, so store/share only within authorized boundaries.

## 13. Reading Logs and Empirical Measurement

Log variables have their own units; do not guess from variable names alone:

| Variable | Meaning | Display unit |
| --- | --- | --- |
| `$request_time` | Request processing time at Nginx | **Seconds**, typically millisecond resolution, e.g. `0.250` |
| `$upstream_response_time` | Time to receive response from upstream | **Seconds**, e.g. `1.235`, may be a list or `-` depending on flow |
| `$body_bytes_sent` | Response body bytes sent to client | **Bytes** |
| `$request_length` | Request size (components tracked by variable) | **Bytes** |
| `$status` | Response HTTP status | **Status code**, unitless |
| `$upstream_cache_status` | Cache result such as HIT/MISS/BYPASS | **Text status** |

Hypothetical log line:

```text
192.0.2.10 "GET /api/report HTTP/1.1" status=200 request_time=1.245 upstream_time=1.201 cache=-
```

`request_time=1.245` means **1.245 seconds**, not 1.245 milliseconds. You cannot conclude `proxy_read_timeout 1s` must trigger just because total `request_time` exceeds one second: that timeout measures intervals differently than total request time.

### Body Size Measurement Test

Prepare two test files on the client host, one smaller than 16 MiB and one larger than 16 MiB, and POST them to a supporting backend endpoint:

```bash
curl -i -X POST --data-binary @small-payload.bin \
  http://127.0.0.1:8080/api/upload

curl -i -X POST --data-binary @large-payload.bin \
  http://127.0.0.1:8080/api/upload
```

Expected with the example config: payloads above 16 MiB normally receive `413` from Nginx. Smaller payloads can still be rejected by the backend for business logic or backend limits. Test files and endpoints must be prepared in the lab; commands above illustrate request syntax only.

### Request Rate Measurement Test

Send multiple sequential requests to `/api/` and check statuses/logs. When `429` appears, distinguish clearly:

- Was the request rejected by `limit_req` or `limit_conn` (check context and logs)?
- Did requests arrive under one IP key or multiple keys?
- Was concurrency high, or were requests arriving in bursts?
- Did an upstream proxy/CDN cause Nginx to see the wrong source address?

Do not infer from "5 r/s" that the sixth request within any calendar second is guaranteed to be blocked; `burst` and leaky-bucket state change the outcome.

## 14. Common Misinterpretations

| Misinterpretation | Correct conclusion |
| --- | --- |
| `client_max_body_size 10m` is 10 minutes | It is 10 MiB request body |
| `proxy_read_timeout 10m` is 10 MiB | It is 10 minutes waiting between upstream reads |
| `inactive=30m` is a 30-minute cache TTL | It is a 30-minute **unaccessed** window before eviction eligibility |
| `keys_zone=cache:20m` means cache stores 20 MiB of images | It is 20 MiB of **shared memory for metadata**, not disk payloads |
| `max_size=2g` never exceeds 2 GiB for even a millisecond | Cache manager prunes in passes; temporary overages can occur |
| `rate=60r/m` means 60 requests per megabyte | Means 60 requests/minute |
| `limit_rate 256k` means 256 kbit/s server-wide | It is 256 KiB/s **per request**, roughly 2.10 Mbit/s |
| `proxy_buffers 8 16k` is 16 buffers of 8 bytes each | It is 8 buffers of 16 KiB each |
| `proxy_read_timeout 60s` caps every response at 60 seconds total | Primarily caps **wait between read operations** |
| `worker_connections 1024` means each worker handles 1,024 concurrent proxy clients | Workers open both client and upstream connections, plus OS/resource caps apply |
| `limit_conn per_ip 10` equals 10 requests per second | It limits **concurrent** connections/requests, unlike rate limits |
| Every directive treats `0` as unlimited | `0` depends on the directive; e.g. `client_max_body_size 0` disables body checking |
| Editing a value in one `location` and reloading applies to all requests | Must verify actual selected `server`/`location`, inheritance, and includes |

### Four-Question Troubleshooting Model

When a unit-related setting causes an issue, walk through in order:

1. **Quantity:** is that number measuring bytes, seconds, requests/second, connections, or buffer count?
2. **Scope:** does it apply per request, per client/key, per worker, per cache zone, or per instance?
3. **Timing:** does the limit trigger immediately (like 413 body size), periodically/in passes (cache manager), or across idle intervals (timeouts)?
4. **Placement:** is the directive in the right `http`/`server`/`location`, overridden, uninherited, or omitted by `include`?

Answering these four questions usually isolates most cases where "the config looked right, yet the system behaved differently."

## 15. Practice Exercises

**Exercise 1 — Conversions.** How many bytes is `client_max_body_size 8m;`? How many seconds is `proxy_read_timeout 2m;`?

*Hint:* 8 × 1,048,576 = **8,388,608 bytes**; 2 × 60 = **120 seconds**.

**Exercise 2 — Same letter `m`.** In `keys_zone=api:10m rate=60r/m` and `inactive=30m`, identify each unit.

*Hint:* 10 MiB RAM for zone; 60 requests/minute; 30 minutes without access.

**Exercise 3 — Timeouts.** A backend streams data over 150 seconds, sending a chunk every 15 seconds; Nginx uses `proxy_read_timeout 30s`. Will it necessarily time out because the total response exceeds 30 seconds?

*Hint:* No; inspect the interval between upstream reads. If no gap exceeds the threshold and other conditions remain normal, the long response can complete.

**Exercise 4 — Buffers.** How many buffers and how many total bytes does `proxy_buffers 16 8k;` allocate for that pool?

*Hint:* 16 buffers × 8 × 1,024 = **131,072 bytes** (128 KiB), excluding other buffers/allocations.

**Exercise 5 — Bandwidth.** Does `limit_rate 1m;` mean at most 1 megabit per second for the entire server?

*Hint:* No. It caps roughly **1 MiB per second per request** where active; aggregate bandwidth depends on concurrent requests and other policies.

**Exercise 6 — Rate and burst.** Does `rate=5r/s` with `burst=10 nodelay` guarantee the sixth request sent within a calendar second always gets `429`?

*Hint:* No. Nginx evaluates rate state continuously over time and `burst` permits controlled bursts; `nodelay` lets in-budget burst requests execute immediately.

**Exercise 7 — Cache.** `max_size=1g`, `keys_zone=cache:8m`, and `inactive=15m`: state the resource or duration for each, and explain why 8 MiB does not cap cached response size.

*Hint:* 1 GiB disk, 8 MiB RAM metadata, 15 minutes unaccessed; cached payloads sit on disk.

**Exercise 8 — Inheritance.** `http` sets `client_max_body_size 4m`, `server` sets `8m`, and `location /upload/` sets `32m`. Which limit applies to `/upload/`?

*Hint:* Under matching configuration, **32 MiB** at `location`. Still verify the actual `server`/`location` matched.

## 16. Conclusion

In Nginx, a value like `10m` does not declare on its own whether it is size or duration. Meaning comes from **the directive and parameter position**. For web server and reverse proxy configs, separate at least four dimensions:

- **Size**: bytes, KiB, MiB, GiB; e.g., request body, buffers, metadata RAM, and disk cache.
- **Time**: `ms`, `s`, `m`, `h`; especially read timeouts by the exact event waited on.
- **Rate/concurrency**: `r/s`, `r/m`, `limit_rate`, `limit_conn`; each measures a distinct phenomenon.
- **Configuration scope**: `main`, `events`, `http`, `server`, `location`, and directive-specific inheritance rules.

Reading units accurately from the start helps you pick sane thresholds, avoid excessive timeouts, prevent `413` upload failures, misconfigured rate limits, memory exhaustion, full cache disks, or misdiagnosed backend timeouts.

### Official References

- [NGINX — Configuring NGINX and NGINX Plus as a Web Server](https://docs.nginx.com/nginx/admin-guide/web-server/web-server/).
- [NGINX — Core module](https://nginx.org/en/docs/ngx_core_module.html): `worker_processes`, `worker_rlimit_nofile`, and main directives.
- [NGINX — ngx_http_core_module](https://nginx.org/en/docs/http/ngx_http_core_module.html): `client_max_body_size`, `client_body_timeout`, `keepalive_timeout`, `limit_rate`, etc.
- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): timeouts, buffering, caching, and `proxy_cache_path`.
- [NGINX — ngx_http_limit_req_module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html): `rate`, `burst`, `limit_req_zone`.
- [NGINX — ngx_http_limit_conn_module](https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html): per-key concurrency limiting.
