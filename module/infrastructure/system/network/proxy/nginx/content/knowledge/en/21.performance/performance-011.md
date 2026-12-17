# Impact of Logging, Regular Expressions, and Repeated Configuration on Performance

## 1. Three Frequently Overlooked Sources of Overhead

When tuning Nginx, operators usually focus on worker processes, connection counts, upstreams, and caching. However, excessive logging, numerous regular expressions evaluated per request, or inconsistent repeated configuration blocks can also raise CPU, I/O, and latency.

Three areas to examine:

- **Logging:** every request can emit a log line. Nginx must evaluate variables, format the line, and write to disk or forward to syslog. High traffic drives up byte volume and write frequency.
- **Regex matching:** Nginx may test regular expressions when selecting locations or server names. Numerous regexes, poor ordering, and complex patterns add work to the request path.
- **Repeated configuration:** many near-identical `location` or `server` blocks make configs hard to maintain, introduce extra matching branches, and cause inconsistent behavior. Using `include` reduces duplication when managing configs, though `include` itself does not create a faster runtime loop.

Distinguish config load-time cost from per-request cost. Nginx reads and parses configuration at startup or reload; subsequent requests use the pre-built structures. A long included file is not re-read on every request. Conversely, access logs and regex locations execute during request handling.

### Learning Objectives

After this lesson, you will be able to:

1. Estimate log volume from request rate and log line size.
2. Select appropriate `log_format`, buffering, flushing, and conditional logging.
3. Use `open_log_file_cache` properly and understand limitations of variable log paths.
4. Explain location selection order and the impact of regex matching.
5. Use exact/prefix locations, `^~`, and `map` to avoid unnecessary matching work.
6. Organize snippets with `include` without unintentionally altering directive inheritance rules.
7. Measure CPU, latency, disk I/O, and log volume before/after configuration edits.

## 2. How Does Logging Consume Resources?

Access logs are typically written once per completed request. For each line, Nginx may evaluate variables such as timestamp, status, URI, upstream address, upstream timing, byte counts, and user agent. The formatted line is then written to a file or sent to an external logging pipeline.

### 2.1. Estimating Log Volume

A quick estimate:

```text
log bytes per second
≈ requests per second × average log line bytes

log bytes per day
≈ requests per second × average log line bytes × 86,400
```

For example, a system handling 2,000 requests/second with an average 600-byte log line:

- `2,000 × 600 = 1,200,000` bytes/second, roughly 1.2 MB/second.
- `1.2 MB/s × 86,400 seconds ≈ 103.7 GB/day` in decimal units.

This is raw log volume before accounting for rotation, compression, filesystem overhead, and peak traffic spikes. The example shows how verbose formats can generate hundreds of gigabytes daily.

Before adding variables to logs, define the operational question they answer. To measure upstream latency, log `$upstream_response_time`; to inspect large requests, log `$request_length`. Never log entire headers or bodies merely because it is possible.

### 2.2. Choosing a Lean log_format

`log_format` can only be declared in the `http` context. Example compact format for proxy monitoring:

```nginx
http {
    log_format edge
        '$time_iso8601 status=$status '
        'method=$request_method uri=$uri '
        'request_time=$request_time '
        'upstream=$upstream_addr '
        'upstream_time=$upstream_response_time '
        'bytes=$body_bytes_sent';

    access_log /var/log/nginx/access.log edge;
}
```

Commonly useful variables:

| Variable | Meaning |
|---|---|
| `$status` | HTTP status returned by Nginx |
| `$request_method` | HTTP method |
| `$uri` | Current normalized URI without query string |
| `$request_length` | Size of request line, headers, and body |
| `$body_bytes_sent` | Response body bytes sent to the client |
| `$request_time` | Time from reading first request byte until log write after response completes |
| `$upstream_addr` | Upstream address used |
| `$upstream_status` | Status received from upstream |
| `$upstream_response_time` | Response time from upstream |
| `$connection` | Connection serial number |
| `$connection_requests` | Requests served over the current connection |

`$request` includes the request line and query string. Query strings sometimes contain tokens, reset codes, or private data; unless query inspection is required, log `$uri` and selected fields rather than the full `$request`.

Use `escape=json` to produce valid JSON logs:

```nginx
log_format edge_json escape=json
    '{"time":"$time_iso8601",'
    '"status":"$status",'
    '"method":"$request_method",'
    '"uri":"$uri",'
    '"request_time":"$request_time",'
    '"upstream_time":"$upstream_response_time",'
    '"bytes":"$body_bytes_sent"}';

access_log /var/log/nginx/access.json edge_json;
```

Never write `Authorization`, cookies, passwords, session IDs, or sensitive request bodies to logs. JSON formatting makes logs structured for parsers, yet does not automatically make logs secure or smaller.

### 2.3. Error Log and Verbosity Levels

`error_log` records errors and diagnostic events. Common levels include `error`, `warn`, `notice`, `info`, and `debug`; selecting a level includes that level and more severe levels.

```nginx
error_log /var/log/nginx/error.log warn;
```

Never leave `debug` logging enabled continuously under high load. Debug logs generate massive output and alter the very performance characteristics under investigation. Debug logging also requires Nginx to be built with debug support; check `nginx -V` before configuring. When needed, scope it tightly in time and scope, then revert to normal operational verbosity.

## 3. Reducing Logging Overhead

### 3.1. Buffering Access Logs

Multiple log lines can be buffered before writing to disk:

```nginx
http {
    log_format edge
        '$time_iso8601 $status $request_method $uri '
        '$request_time $upstream_response_time';

    access_log /var/log/nginx/access.log edge
        buffer=64k
        flush=1s;
}
```

When buffering is enabled, Nginx writes when the buffer lacks space for the next line, when buffered data exceeds the `flush` interval, or when workers reopen log files or shut down. This cuts small disk writes and generally improves I/O efficiency under high request rates.

Larger buffers are not always better:

- Log lines sit longer before appearing on disk.
- Unflushed data can be lost on sudden machine or process crashes.
- Buffer size must fit the platform's atomic write limits.
- Each worker holds its own buffer, so total log buffer memory scales with worker count.

`buffer=64k flush=1s` is only a starting example. Pick values based on request rate, acceptable log delay, worker count, and filesystem.

### 3.2. Compressing Logs on Write

Nginx can compress log blocks on write if built with zlib:

```nginx
access_log /var/log/nginx/access.log.gz edge
    buffer=64k
    gzip=1
    flush=5s;
```

Compression levels run from 1 to 9; level 1 favors speed, while higher levels save more space at extra CPU cost. Nginx compresses in blocks, so written files can be read using tools like `zcat`.

Log compression helps when disk space or log shipping bandwidth is the main constraint. If CPU is already bottlenecked, measure the impact before enabling. Ensure rotation scripts and log collectors understand the compressed format.

### 3.3. Conditional Logging

Not every request holds equal diagnostic value. Low-priority status groups can be omitted using `map` and the `if=` parameter of `access_log`.

```nginx
http {
    map $status $loggable {
        ~^[23] 0;
        default 1;
    }

    log_format edge
        '$time_iso8601 $status $request_method $uri '
        '$request_time $upstream_response_time';

    access_log /var/log/nginx/access.log edge if=$loggable;
}
```

This example skips access logs for 2xx and 3xx responses while retaining other statuses. That policy fits only systems whose audit requirements allow it. In many systems, 2xx logs are essential for traffic, conversion, or SLA accounting; never drop successful requests if operations depend on those metrics.

High-frequency health checks can be excluded individually:

```nginx
server {
    location = /healthz {
        access_log off;
        default_type text/plain;
        return 200 "ok\n";
    }
}
```

`access_log off` inside this location disables inherited access logging for that location. Confirm health checks do not need access logs for outage detection. Error logs remain separate.

### 3.4. Log Rotation

When log files are renamed or replaced during rotation, Nginx must reopen file descriptors to write to the new file. After rotating, send a reopen signal using your service's appropriate command, e.g.:

```bash
sudo nginx -s reopen
```

In systemd or container setups, use the proper service management mechanism. Do not delete an open log file expecting Nginx to switch automatically; the process keeps writing to the old open descriptor until reopened.

## 4. Variable Log Paths and `open_log_file_cache`

Some deployments split logs per virtual host or tenant using variables in the path:

```nginx
map $host $tenant_log {
    default             /var/log/nginx/other.log;
    api.example.test    /var/log/nginx/api.log;
    shop.example.test   /var/log/nginx/shop.log;
}

server {
    access_log $tenant_log edge;
}
```

This allows multi-file logging, yet variable log paths carry important limitations:

- Workers must have permission to create files in the log directory.
- Buffered writes do not work with log paths containing variables.
- Files are generally opened and closed for each log write.
- Nginx validates the request's root directory when writing variable-path logs.
- Frequently accessed files can have their descriptors cached.

`open_log_file_cache` caches file descriptors for frequently used log files whose paths contain variables:

```nginx
http {
    open_log_file_cache
        max=1000
        inactive=20s
        min_uses=2
        valid=1m;
}
```

| Parameter | Meaning |
|---|---|
| `max` | Maximum file descriptors retained in cache |
| `inactive` | Inactivity period before a descriptor is closed |
| `min_uses` | Minimum uses within `inactive` window to retain descriptor |
| `valid` | Interval before rechecking whether the file still exists under the same name |

Do not confuse `open_log_file_cache` with `open_file_cache`. The first caches descriptors for variable-path logs; the second caches metadata/descriptors for static files.

Never use `$http_host` directly to spawn thousands or millions of log files. Client-supplied `Host` headers can be invalid or arbitrary. Use `map` with an explicit allowlist and a default path to bound file count.

## 5. How Does Nginx Select Locations and Evaluate Regex?

Every HTTP request must match one `location` configuration. Nginx evaluates prefix locations first, remembers the longest prefix, and may then test regex locations in declaration order.

### 5.1. Basic Matching Order

Primary sequence:

1. Nginx checks exact-match locations using the `=` modifier.
2. If no exact match hits, Nginx finds the longest prefix location.
3. If the longest prefix carries `^~`, Nginx selects it immediately and skips regex checks.
4. Otherwise, Nginx tests regex locations in order of appearance; the first matching regex wins.
5. If no regex matches, Nginx uses the remembered longest prefix location.

Example:

```nginx
server {
    location = /healthz {
        return 200 "ok\n";
    }

    location ^~ /assets/ {
        root /srv/www/site;
        expires 30d;
    }

    location ~* \.(?:css|js|png|jpg|svg|woff2?)$ {
        root /srv/www/site;
        expires 30d;
    }

    location / {
        proxy_pass http://app_backend;
    }
}
```

- `/healthz` stops immediately at the exact location.
- `/assets/app.css` uses prefix `^~ /assets/`; Nginx skips global regex checks.
- `/images/logo.svg` does not fall under `^~ /assets/`, so it can match the extension regex.
- Remaining requests fall into `/` and proxy to the backend.

In this example, `^~ /assets/` serves files directly under that prefix without depending on the extension regex. If you want the extension regex to process `/assets/`, omit `^~` from that prefix. Choose modifiers for desired routing semantics, not merely thinking `^~` is always faster.

Location matching examines the normalized request URI without query arguments. `/image.png?size=small` is matched against `/image.png`.

### 5.2. Prefix and Exact Matches for Hot Routes

If a route is called frequently and needs no regex, exact matching stops the search immediately:

```nginx
location = / {
    return 200 "home\n";
}

location = /healthz {
    access_log off;
    return 200 "ok\n";
}

location /api/ {
    proxy_pass http://api_backend;
}
```

Exact matches work well for fixed endpoints like `/healthz`, `/readyz`, or the root page. Prefix locations suit route groups sharing a prefix like `/api/`, `/assets/`, or `/downloads/`.

Avoid creating numerous regex locations for routes expressible via prefix or exact matches.

### 5.3. Regex Locations and Declaration Order

Regexes are evaluated sequentially in configuration order; the first match wins. Consequently, a broad regex placed early can shadow more specific regexes below it.

```nginx
# More specific first
location ~* \.(?:css|js|png|jpg)$ {
    expires 30d;
}

location ~* \.(?:php|pl|cgi)$ {
    return 404;
}
```

Patterns should anchor start/end cleanly where appropriate, use non-capturing groups `(?:...)` when captures aren't needed, and constrain character classes. Avoid overly broad regexes like `location ~ .*` when a prefix handles the same job.

Complex regexes or nested quantifiers consume more CPU and risk heavy backtracking. Write readable patterns, test valid and edge-case URIs, and measure under load. Character count alone isn't the sole metric; pattern structure and match frequency determine actual cost.

### 5.4. Server Names Can Also Use Regex

Nginx checks exact server names and wildcard hashes before regex server names. Regex server names are evaluated sequentially, so avoid regex for fixed host lists.

Preferred order:

- Exact hostnames for primary virtual hosts.
- Bounded wildcards when grouping subdomains.
- Regex server names only when hostname rules genuinely require pattern matching.

Never write a regex server name to replace a static list of hosts that can be listed explicitly.

## 6. Using `map` Instead of Repeated Branches

`map` derives a variable from one or more source variables and is evaluated lazily only when the resulting variable is used. Defining a large `map` alone incurs no per-request cost if its output variable is unused.

### 6.1. Mapping by Host or URI

Example selecting a backend by host:

```nginx
upstream app_default {
    server 127.0.0.1:8000;
}

upstream api_backend {
    server 127.0.0.1:8100;
}

upstream shop_backend {
    server 127.0.0.1:8200;
}

map $host $backend_name {
    default             app_default;
    api.example.test    api_backend;
    shop.example.test   shop_backend;
}

server {
    location / {
        proxy_pass http://$backend_name;
    }
}
```

Map values here correspond to declared upstream groups. When using variables in `proxy_pass`, ensure values map to defined upstreams or configure a `resolver` if values are hostnames needing DNS resolution.

Example selecting static file caching policy:

```nginx
map $uri $asset_cache_control {
    default "no-store";
    ~* \.(?:css|js|png|jpg|svg|woff2?)$ "public, max-age=2592000";
}

server {
    location / {
        add_header Cache-Control $asset_cache_control always;
    }
}
```

`map` supports string literals, hostname masks, and regular expressions. Literal strings and masks use hash lookups; regexes inside `map` still evaluate in declaration order when reached. String matching in `map` is case-insensitive. When a set of values can be enumerated explicitly, prefer exact keys or hostname maps over regex chains.

### 6.2. Avoid Re-Evaluating the Same Condition in Multiple Places

If multiple locations check the same condition—such as host, device type, or `Upgrade` header—define a single clearly named `map` and reuse it. This prevents repeating regexes everywhere and reduces policy drift across routes.

Still, `map` does not erase regex cost if the `map` itself uses regexes. Prefer exact values and wildcard hashes whenever possible, reserving regexes for genuine pattern needs.

## 7. Repeated Config: `include` Aids Management, Not Automatic Speedup

Many virtual hosts share proxy headers, timeouts, log formats, or security headers. Copying blocks across multiple `server` blocks causes config drift: one block gets updated while another is missed.

Use `include` to share common snippets:

```nginx
# snippets/proxy-common.conf
proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
```

Use inside a location:

```nginx
location /api/ {
    proxy_pass http://api_backend;
    include snippets/proxy-common.conf;
}
```

`include` is processed when Nginx parses configuration. It does not make Nginx open the snippet file on every request. The main benefit is cutting duplication, enforcing consistent policies, and simplifying reviews; never claim that moving lines into an `include` file automatically speeds up request handling.

### 7.1. Includes Must Match Their Context

A snippet file should contain only directives valid in the context where it is included. For example:

- `log_format` and `map` belong in `http`.
- `proxy_set_header` is valid in `http`, `server`, or `location`.
- `location` blocks can only be included where `location` is valid.
- `access_log` is valid in `http`, `server`, or `location`.

Split snippets by purpose and context, such as `maps.conf`, `logging.conf`, and `proxy-headers.conf`. Avoid a catch-all `common.conf` mixing directives from different contexts and included at multiple levels.

### 7.2. Understand Inheritance Rules

Several directives follow replacement-style inheritance: parent-level directives are inherited only if the current level defines no directive of the same type.

Example with `proxy_set_header`:

```nginx
server {
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

    location /api/ {
        # Declaring a proxy_set_header here stops inheriting
        # the server-level proxy_set_header group.
        proxy_set_header X-Request-ID $request_id;
        proxy_pass http://api_backend;
    }
}
```

In this `location`, adding a single `proxy_set_header` drops the `Host` and `X-Forwarded-For` headers declared at the `server` level. Put the entire group of required headers into a snippet and include them together in the location, or declare them at the appropriate level to prevent accidental overrides.

`access_log` and `add_header` also follow inheritance rules depending on whether the current level defines the corresponding directive. Whenever moving directives into a location, check `nginx -T` and verify actual logs/headers still appear as intended.

### 7.3. Do Not Duplicate Regex Locations Unnecessarily

If multiple `server` blocks share an identical regex location, consider factoring shared directives into snippets or consolidating under a common prefix when logic matches. Even with `include`, Nginx still evaluates matching across all loaded locations. `include` reduces maintenance duplication, yet does not reduce the number of regexes evaluated.

To lower matching overhead, restructure routing: use exact/prefix matches where suitable, consolidate truly identical regexes, and eliminate redundant regexes.

## 8. Static File Cache and Log File Cache Are Two Different Mechanisms

Nginx has two similarly named directives:

- `open_file_cache`: caches static file metadata such as file descriptors, sizes, modification times, and lookup errors.
- `open_log_file_cache`: caches file descriptors for log files whose paths contain variables.

Example caching static file metadata:

```nginx
location /assets/ {
    root /srv/www/site;
    open_file_cache max=10000 inactive=30s;
    open_file_cache_valid 60s;
    open_file_cache_min_uses 2;
    open_file_cache_errors on;
}
```

Example caching log descriptors:

```nginx
http {
    open_log_file_cache max=1000 inactive=20s min_uses=2 valid=1m;
}
```

Both mechanisms optimize completely different file operations. Never enable one expecting it to speed up the other. `open_file_cache` also retains file metadata for a period, so tune `valid` and `inactive` to match static content update frequency.

## 9. Controlled Measurement and Optimization Workflow

Optimizing logging and regex requires before/after data. Do not change multiple settings simultaneously, or it becomes hard to tell what caused the difference.

### 9.1. Capture a Baseline

Record:

- Request rate and concurrent connections.
- p50, p95, p99 latency.
- Per-worker and total CPU.
- Disk write throughput, IOPS, and latency.
- Log bytes per second/day.
- Error rate, status codes, and upstream response time.
- Counts of locations, regex locations, and regex server names.
- Open log files and open file descriptors.

Helpful Linux commands:

```bash
iostat -xz 1
pidstat -u -d -p ALL 1
vmstat 1
df -h /var/log/nginx
df -i /var/log/nginx
ss -s
```

Use `nginx -T` to inspect the expanded config after includes, and `nginx -V` to inspect compiled modules/options:

```bash
sudo nginx -t
sudo nginx -T
nginx -V
```

`nginx -t` checks syntax and certain constraints; it does not measure performance or guarantee requests enter the expected location.

### 9.2. Load Testing

Use `wrk` from a dedicated load generator machine:

```bash
wrk -t4 -c200 -d60s --latency http://127.0.0.1:8080/
```

Compare identical workloads across:

1. Current log format.
2. Leaner log format.
3. Buffered access logs.
4. Conditional logging permitted by policy.
5. Fewer regexes or prefix/exact locations.
6. Consolidated shared config confirming unchanged behavior.

Keep backends, datasets, warm/cold cache states, TLS, and connection counts fixed across runs. If the load generator runs on the same host as Nginx, generator CPU can skew measurements; prefer a separate host.

Evaluate throughput, latency percentiles, CPU, disk I/O, and error rates together. Higher requests/second paired with degraded p99 or lost logs is not a successful optimization.

### 9.3. Choosing Changes by Symptom

| Symptom | Approach |
|---|---|
| High disk writes, fast-growing logs | Trim log format, enable buffered writes, rotation, and deliberate logging policies |
| CPU scales with request rate despite light upstreams | Check expensive log variables, regex locations, and regex server names |
| Many small log files opening/closing constantly | Review `map` path allowlists and `open_log_file_cache` |
| Requests hit the wrong location | Verify exact/prefix/`^~` and regex order in effective config |
| Adding one header in a location drops other headers | Check inheritance rules and include the full directive group |
| Config hard to review, server block drift | Split snippets by context and include consistently |
| Debug logs spiking disk/CPU | Narrow scope, duration, and log level |

## 10. Lab: Measuring Logging and Location Matching

This lab builds a small Nginx static server that omits health check logs and logs only non-2xx/3xx statuses. The commands below are guidelines; they were not executed in a live environment during authoring.

### 10.1. Create Test Data

```bash
mkdir -p /tmp/nginx-perf-lab/public/assets
printf 'hello nginx\n' > /tmp/nginx-perf-lab/public/index.html
printf 'body { color: black; }\n' > /tmp/nginx-perf-lab/public/assets/site.css
```

### 10.2. Configure in the `http` Context

Place `map` and `log_format` in `http`:

```nginx
map $status $loggable {
    ~^[23] 0;
    default 1;
}

log_format perf_lab
    '$time_iso8601 status=$status '
    'method=$request_method uri=$uri '
    'request_time=$request_time bytes=$body_bytes_sent';

server {
    listen 127.0.0.1:18080;
    server_name perf-lab.test;
    root /tmp/nginx-perf-lab/public;

    access_log /var/log/nginx/perf-lab.log perf_lab
        buffer=32k flush=1s if=$loggable;

    location = /healthz {
        access_log off;
        default_type text/plain;
        return 200 "ok\n";
    }

    location ^~ /assets/ {
        expires 1h;
        try_files $uri =404;
    }

    location ~* \.(?:css|js|png|jpg|svg)$ {
        expires 1h;
        try_files $uri =404;
    }

    location / {
        try_files $uri $uri/ =404;
    }
}
```

This is an example to observe the concepts. In real configurations, confirm the log directory exists and the worker user has write permissions.

### 10.3. Validate and Send Requests

```bash
sudo nginx -t
sudo nginx -s reload

curl -i http://127.0.0.1:18080/healthz
curl -i http://127.0.0.1:18080/
curl -i http://127.0.0.1:18080/assets/site.css
curl -i http://127.0.0.1:18080/missing
```

Expected:

- `/healthz` returns 200 and writes no access log per location config.
- `/` and `/assets/site.css` succeed; `map` excludes 2xx/3xx statuses from the access log.
- `/missing` returns 404 and is logged.
- Requests to `/assets/` match prefix `^~`; Nginx skips trailing extension regexes.

Check the log:

```bash
tail -n 20 /var/log/nginx/perf-lab.log
```

### 10.4. Compare Unbuffered vs. Buffered Logging

In the lab environment, run the same request batch with unbuffered access logs, then switch to `buffer=32k flush=1s`, reload, and re-run. Compare:

- Worker CPU.
- Disk write rate.
- p95/p99 latency.
- Final log size.
- Delay before log lines appear after the last request.

Buffered logs may not appear immediately until the buffer fills or the flush interval elapses. That is expected behavior, not lost logs.

### 10.5. Compare Regex and Prefix

Try replacing `location ^~ /assets/` with `location /assets/` and send the same requests. Without `^~`, Nginx continues to test regexes and the extension regex can match. Inspect response content and `Expires` headers to observe the matching shift.

After testing, restore the modifier matching your desired policy. Never judge performance from one request; run repeated load under identical conditions.

### 10.6. Clean Up the Lab

Remove only the lab server block, `map`, and `log_format`, run `nginx -t`, and reload a valid configuration. Delete `/tmp/nginx-perf-lab` you created only after no config references it. Never delete production logs or production configuration files.

## 11. Self-Check Exercises

1. **Log volume:** How much raw data per day does 1,000 requests/second with an average 500-byte log line generate?  
   **Answer:** `1,000 × 500 × 86,400 = 43.2 GB/day` in decimal units.

2. **Buffered logs:** Which cost does buffering reduce, and what trade-off does it introduce?  
   **Answer:** reduces small disk writes; introduces flush delay and risk of losing unflushed lines on sudden crashes.

3. **Conditional logging:** What effect does a status map returning 0 have on `access_log` with `if=`?  
   **Answer:** the request is not written to the access log.

4. **Variable log paths:** Why should log paths containing `$host` use an allowlist?  
   **Answer:** client-supplied host headers can spawn unexpected files and exhaust descriptors/inodes.

5. **`open_log_file_cache`:** Which files does this directive cache?  
   **Answer:** file descriptors of log files whose paths contain variables; not static file caches.

6. **Exact locations:** What advantage does `location = /healthz` provide?  
   **Answer:** an exact match halts location searching immediately upon match.

7. **Regex order:** If two regex locations both match, which does Nginx pick?  
   **Answer:** the first matching regex in declaration order.

8. **`^~`:** How does a longest prefix location with `^~` affect matching?  
   **Answer:** Nginx skips testing regex locations after selecting that prefix.

9. **`map`:** Does declaring a large `map` without using its result variable add per-request overhead?  
   **Answer:** no; map variables are evaluated lazily only when referenced.

10. **`include`:** Does moving config lines into an `include` file automatically reduce per-request CPU?  
    **Answer:** no. `include` is evaluated at config load time; its benefit is cutting duplication and config drift. Reducing runtime matching requires reducing evaluated branches/regexes.

## 12. Checklist and References

Before deploying logging and matching optimizations, verify:

- [ ] Log format includes only variables needed for operations and troubleshooting.
- [ ] Query strings, `Authorization`, cookies, and sensitive data are not logged inadvertently.
- [ ] Log storage sized according to request rate and retention.
- [ ] Buffer/flush settings match log-latency tolerances and worker counts.
- [ ] Log compression enabled only after measuring CPU/disk trade-offs.
- [ ] Conditional logging does not drop required audit or SLA metrics.
- [ ] Health checks skip access logs only when alternate monitoring covers them.
- [ ] Variable log paths restricted via allowlists.
- [ ] `open_log_file_cache` used strictly for variable-path logs.
- [ ] Exact/prefix locations preferred wherever route semantics allow.
- [ ] Regex locations use clear patterns with verified order.
- [ ] `^~` prefix used only when skipping regex locations is desired.
- [ ] `map` puts exact/wildcard entries before regexes where possible.
- [ ] Regex server names used only when pattern matching is genuinely required.
- [ ] Snippets included only in valid contexts.
- [ ] Checked inheritance rules for `access_log`, `add_header`, and `proxy_set_header`.
- [ ] Compared p95/p99, CPU, disk I/O, error rate, and log volume before/after.
- [ ] `nginx -t` succeeded before reloading.

Official references:

- [Nginx — ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html): `access_log`, buffering, gzip, conditional logging, `open_log_file_cache`, and `log_format`.
- [Nginx — ngx_http_core_module](https://nginx.org/en/docs/http/ngx_http_core_module.html): location matching, `open_file_cache`, and core directives.
- [Nginx — ngx_http_map_module](https://nginx.org/en/docs/http/ngx_http_map_module.html): `map` variables, precedence, and hash lookups.
- [Nginx — Request processing](https://nginx.org/en/docs/http/request_processing.html): server and location selection per request.
- [Nginx — Server names](https://nginx.org/en/docs/http/server_names.html): server name lookup order and regex cost.

**Key takeaway:** logging incurs cost proportional to request rate and line size; buffering cuts write syscalls at the cost of delayed flushing. Regex locations and regex server names are evaluated sequentially, so favor exact/prefix matches and use `^~` when skipping regexes is appropriate. `map` consolidates conditions, while `include` manages repeated config; `include` does not speed up requests on its own because Nginx resolves it at config load time. Always measure latency, CPU, disk I/O, and log quality before finalizing changes.