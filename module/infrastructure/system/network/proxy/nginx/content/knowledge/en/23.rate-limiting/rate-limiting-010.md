# Limiting Download Bandwidth with limit_rate

A server can process requests rapidly yet still saturate its network link if many clients download large files simultaneously. In that scenario, limiting requests per second does not directly solve the problem: one request downloading a 2 GB file can consume bandwidth for minutes even though the client sent only a single request.

Nginx provides the **limit_rate** directive to throttle response transmission speed to clients. This mechanism is useful for static file downloads, backups, installer packages, and large backend responses. You can combine **limit_rate_after** to let an initial chunk transmit faster before throttling the remainder.

The most important point: **limit_rate limits response transmission speed per request**. It does not automatically impose an aggregate bandwidth cap across all users, a single IP address, or the entire server. Understand that scope before choosing values and combining with other safeguards.

## 1. What Does limit_rate Control?

The **limit_rate** directive limits the speed at which Nginx sends the response body to a client. The value is specified in bytes per second; size suffixes such as **k** or **m** can express larger units. Example:

~~~nginx
location /downloads/ {
    limit_rate 200k;
}
~~~

In this example, Nginx throttles responses to roughly 200 KiB per second for **each request** matching this location. The default value is 0, meaning no speed limit is applied.

This mechanism applies both to responses Nginx serves directly—such as static files—and responses forwarded from upstreams via reverse proxy. It throttles data sent toward the client; it does not cap the speed at which clients upload request bodies to Nginx.

### 1.1. Per-Request Limit, Not Total Client Bandwidth

Suppose a client opens three concurrent file-download requests, each response limited to 200 KiB/s. Total speed observed by the client can reach roughly 600 KiB/s, depending on network state, buffers, and transmission behavior.

This also happens when a client uses multiple connections or multiple HTTP/2 streams. Each response is throttled independently. Therefore:

- One large file download request can be capped at the configured speed.
- Multiple concurrent downloads can accumulate speeds.
- Multiple distinct clients can simultaneously transfer at their own per-request limit.
- A client can split a file into multiple parallel HTTP Range requests; each request still gets its own limit.

If the goal is capping total bandwidth per user, setting **limit_rate** alone is insufficient. You can combine **limit_conn** to limit active download requests per key, though that only indirectly curbs cumulative throughput. If you need per-account bandwidth quotas or an exact aggregate bandwidth ceiling across multiple Nginx instances, you need mechanisms at the application layer, API gateway, CDN, or network traffic management system with appropriate state.

### 1.2. Distinguishing from limit_req and limit_conn

| Mechanism | Limited Quantity | Example |
|---|---|---|
| **limit_req** | Incoming request rate to Nginx over time | Maximum average 5 requests/second per key |
| **limit_conn** | Concurrently processed requests per key | Maximum 3 active download requests |
| **limit_rate** | Response transfer speed per request | Each download response capped at 200 KiB/s |
| **limit_rate_after** | Initial response bytes sent before applying `limit_rate` | Send first 1 MiB unlimited, cap remainder at 200 KiB/s |

A file download endpoint may need all three primary mechanisms: **limit_req** to prevent rapid bursts of new requests, **limit_conn** to cap a client's concurrent downloads, and **limit_rate** to throttle individual response speeds. Each directive solves a distinct problem.

## 2. Configuring limit_rate for File Downloads

### 2.1. Limiting All Responses in a Location

Suppose Nginx serves files from `/srv/downloads/`:

~~~nginx
server {
    listen 80;
    server_name files.example.com;

    location /downloads/ {
        alias /srv/downloads/;
        limit_rate 200k;
    }
}
~~~

When a client requests `/downloads/archive.zip`, Nginx locates the corresponding file in the mapped directory and throttles response transmission at the configured limit. With the `alias` config above, the file path is formed by appending the URI portion after `/downloads/` to `/srv/downloads/`.

Ensure the Nginx user has file read permissions and the mapped path is accurate. In real environments, use HTTPS and enforce access controls for private files.

### 2.2. Limiting Only a Group of Files

You can apply limits to one specific location while keeping other content at standard settings:

~~~nginx
server {
    listen 443 ssl;
    server_name files.example.com;

    location /public/ {
        alias /srv/public/;
    }

    location /large-downloads/ {
        alias /srv/large-downloads/;
        limit_rate 150k;
    }
}
~~~

Here, files in `/public/` carry no limit from this location, whereas responses under `/large-downloads/` are capped per request. Splitting locations lets you tailor policies by content type, such as large installers or backups.

Check location-matching rules and actual configuration inheritance to confirm requests hit the intended location. Another child location may hold its own policy.

### 2.3. Combining limit_rate_after

To let clients receive the start of a file quickly to begin processing, then slow down the remainder, use **limit_rate_after**:

~~~nginx
location /downloads/ {
    alias /srv/downloads/;

    limit_rate_after 1m;
    limit_rate 200k;
}
~~~

With this configuration, Nginx transfers the first 1 MiB without applying the speed limit; subsequent data is throttled at 200 KiB/s for that request. If the file is smaller than the initial threshold, the entire response may finish before limiting takes effect.

**limit_rate_after** is neither a maximum file size nor a burst allowance shared across multiple requests. It is the initial byte threshold per individual response. Every new request gets its own initial allowance.

Useful use cases include:

- Installer downloads: let clients fetch the initial portion fast, then throttle the bulk payload.
- Backup downloads: curb sustained transfer speed while letting responses start fast.
- Large content delivery: lower prolonged bandwidth consumption while letting responses start promptly.

Choose the threshold based on file sizes, application needs, and available bandwidth budget. If the threshold is too large relative to file size, the rate limit may barely take effect.

## 3. Applying Limits to Reverse Proxy Responses

Nginx can also throttle responses generated by backends:

~~~nginx
upstream report_backend {
    server 127.0.0.1:9000;
}

server {
    listen 443 ssl;
    server_name app.example.com;

    location /exports/ {
        proxy_pass http://report_backend;
        proxy_buffering on;

        limit_rate_after 512k;
        limit_rate 300k;
    }
}
~~~

This example proxies `/exports/` requests to a reporting backend. Nginx allows the first 512 KiB of a response to transmit before capping the rest at 300 KiB/s for that request.

### 3.1. Impact of proxy_buffering

When **proxy_buffering on** (the default in typical proxy configs), Nginx can read the upstream response into buffers and then send it to the client at the throttled speed. If the response exceeds buffer memory, part of the data may spill to temporary files per proxy temp path settings.

This ensures slow-downloading clients do not necessarily force the backend to stream data at the same slow pace for the whole duration. However, monitor memory usage, temporary disk space, and read/write I/O when serving many large responses.

When **proxy_buffering off**, responses are forwarded more synchronously at the pace received from upstream and delivered to the client. A slow client can slow down reading responses from the backend, keeping upstream connections or resources held longer. Test with real workloads before turning off buffering on large-download endpoints.

Never enable or disable buffering merely to make `limit_rate` numbers appear cleaner. Choose buffering based on latency, memory, temp disk, streaming requirements, and backend load resilience.

### 3.2. Backend Downloads May Need Dedicated Policies

Some backends emit their own headers or use streaming, range requests, and dynamic responses. When setting limits at Nginx, verify:

- Responses still carry appropriate status codes and headers.
- Resumable or byte-range downloads work properly if supported by the application.
- Clients do not receive truncated data on slow connections or timeouts.
- Backends do not hold connections too long due to buffering and transfer speeds.
- Error responses are handled properly rather than mistaken for completed file downloads.

Nginx throttles response transmission toward the client. It does not replace file-generation logic, download permissions, authentication, ownership checks, or business quotas in the backend.

## 4. Adjusting Speed by URI or Condition

Since Nginx 1.17.0, the **limit_rate** parameter can contain variables. This lets you choose speeds based on URI or conditions defined in configuration.

Example: apply limits only to large-file download paths:

~~~nginx
http {
    map $uri $download_rate {
        default                 0;
        ~^/downloads/large/     150k;
        ~^/downloads/archive/   300k;
    }

    server {
        listen 443 ssl;
        server_name files.example.com;

        location /downloads/ {
            alias /srv/downloads/;
            limit_rate $download_rate;
        }
    }
}
~~~

In this example:

- URIs outside the two mapped groups receive `0`, meaning no limit applies.
- URIs starting with `/downloads/large/` receive 150 KiB/s per request.
- URIs starting with `/downloads/archive/` receive 300 KiB/s per request.

Map expressions are evaluated per Nginx's precedence rules; inspect URI patterns so a broad pattern does not shadow a specific one. Use normalized URIs and test against real paths.

### 4.1. Choosing Speed by Service Plan

Technically, you can map an authenticated variable to different speeds—such as basic vs. paid tiers. However, never trust a client-supplied header to decide speed or privileges. If clients can set `X-Plan: premium` themselves, they can grant themselves higher priority.

A sound design requires a trustworthy data source:

1. Authenticate the user or API key.
2. Backend or auth layer determines service plan and download entitlement.
3. Nginx receives a variable/metadata set by a trusted component.
4. Rate policy is selected from that variable.
5. Logs record the applied policy for auditing and support.

Nginx OSS does not inherently understand application subscription semantics. If a trusted authentication and metadata-passing flow is not yet in place, apply limits by URI or location rather than simulating user tiers with arbitrary headers.

### 4.2. Never Use Uncontrolled Variable Values

When using variables in **limit_rate**, define a clear default value and constrain the set of possible values. Avoid letting arbitrary client inputs become configuration values. Malformed or invalid values can break behavior or create unintended policies.

After modifying maps or directives, check syntax with:

~~~bash
sudo nginx -t
~~~

Reload only when validation passes and test requests confirm hitting the right server/location.

## 5. Choosing Speeds Based on Capacity and Experience

No single number fits every system. A limit should account for:

- Actual outbound bandwidth of the server or cluster.
- Expected number of concurrent downloading clients.
- File sizes and user-acceptable download durations.
- Content priority—for instance, urgent patches vs. archival backups.
- Disk and proxy buffer capacity if responses are buffered temporarily.
- Client connectivity over mobile networks or high-latency links.

For example, if one response is capped at 200 KiB/s, a 100 MiB file needs at least roughly 512 seconds for the throttled data portion, excluding overhead and network latency. If many requests download concurrently, total bandwidth scales with concurrent responses.

### 5.1. Estimating Concurrent Downloads

Suppose a server allocates roughly 20 MiB/s for the downloads group. If each response is capped at 200 KiB/s, simple division yields roughly 100 responses transmitting concurrently at target speed:

~~~text
20 MiB/s ÷ 200 KiB/s ≈ 100 responses
~~~

This is only a rough initial estimate. Reality includes protocol overhead, other machine load, client speeds, buffering efficiency, and network jitter. If 100 responses simultaneously hit the cap, the download group nearly exhausts the 20 MiB/s budget. Leave headroom for other traffic and verify with operational metrics.

If you also set **limit_conn** to 2 concurrent download requests per client key, one client under that key can have at most two responses capped at 200 KiB/s each. Aggregate throughput is roughly 400 KiB/s when both responses stream continuously. This is not an exact per-account or daily byte quota.

### 5.2. Speed Limits and Download Duration

Setting the limit too low can drag out downloads, causing users to cancel requests or hit timeouts at proxies, CDNs, or clients. Calculate expected durations for large files and compare against timeouts and resume policies. For very long downloads, consider supporting Range requests and resumable transfers after disconnects.

Never set timeouts shorter than expected download durations if you want clients to fetch large files in one continuous response. Nor should you raise timeouts infinitely; define connection lifecycles, retry/resume mechanisms, and resources held throughout requests.

## 6. Monitoring Bandwidth Limiting Effectiveness

### 6.1. Logging Bytes Sent and Request Duration

You can log response body size sent to clients and request processing time:

~~~nginx
log_format download_audit
    '$time_iso8601 '
    'status=$status '
    'uri="$uri" '
    'body_bytes=$body_bytes_sent '
    'request_time=$request_time '
    'remote_addr=$remote_addr';

access_log /var/log/nginx/download_audit.log download_audit;
~~~

Useful fields:

- **$body_bytes_sent**: response body bytes sent to the client, excluding response headers.
- **$request_time**: time elapsed from when Nginx reads the first request byte until logging after completing response transmission.
- **$status**: response status code.
- **$uri**: normalized URI, typically safer than logging full query strings if queries may contain sensitive data.

Log aggregation can inspect file size distributions, download times, completed requests, and client cohorts. Do not divide `$body_bytes_sent` by `$request_time` as an exact measurement of the throttled transfer rate: request time can include processing time, upstream wait time, and other factors. Use network telemetry and client-side measurements to confirm actual throughput.

### 6.2. Observing from the Client

Use `curl` to measure a single test download:

~~~bash
curl -L -o /dev/null \
  -w 'status=%{http_code} size=%{size_download} speed=%{speed_download}B/s total=%{time_total}s\n' \
  https://files.example.com/downloads/archive.zip
~~~

The fields show status, downloaded bytes, average speed, and total duration from the client's perspective. Test with a file large enough that data past `limit_rate_after` forms a significant fraction of the response. If the file is too small, the client may finish before throttling kicks in.

During testing, record both average speed and per-interval speeds if your tool supports it. A short measurement can be skewed by the unthrottled initial chunk, client-side caches, network conditions, and connection handshake time.

### 6.3. Testing Multiple Concurrent Requests

Run these scenarios in staging:

1. One client downloads one large file to verify single-response speed.
2. One client downloads multiple files in parallel to observe per-request cumulative speed.
3. Multiple clients download concurrently to inspect total outbound bandwidth.
4. Download a file smaller than `limit_rate_after` to confirm short responses are not throttled like large files.
5. Download files via reverse proxy to compare buffering on vs. off.

Monitor CPU, RAM, network throughput, disk I/O, proxy temp file usage, upstream connections, and status codes. When client speeds fall below configured limits, the bottleneck may be the client's network or a slow backend rather than Nginx throttling.

## 7. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| `limit_rate` caps total bandwidth for an IP | The limit applies per request; multiple requests can accumulate |
| `limit_rate` caps requests/second | It caps response body transfer speed; use `limit_req` for request rate |
| `limit_rate_after` is a rate-limit burst | It is the initial response byte count sent before `limit_rate` applies |
| `limit_rate` controls upload speed | It throttles response data sent from Nginx to clients |
| `limit_conn` and `limit_rate` are the same mechanism | `limit_conn` counts active requests; `limit_rate` limits each response's transfer speed |
| A `limit_rate` setting guarantees the client gets that exact speed | It is a throttling ceiling; networks, clients, and backends can yield lower real speeds |
| Setting `limit_rate` in a location limits the whole cluster | Each Nginx instance and request has its own scope; cluster-wide quotas require centralized controls |

### 7.1. Rate Limiting Does Not Replace Data Quotas

If a business requirement states each account may download only 10 GiB per day, **limit_rate** cannot count daily total bytes and lock accounts upon exceeding quotas. You need authentication, byte accounting, and quota management at the application layer or a dedicated service.

Likewise, if total outbound throughput of the entire server must stay below 100 MiB/s, per-response limits do not guarantee that total. Multiple requests and users can still sum past the cap. Use OS traffic shaping, network appliances, cloud platforms, or CDNs to enforce aggregate bandwidth ceilings.

## 8. Hands-On Exercise: Throttling Large File Downloads

**Scenario:** Nginx serves installer packages and backup files. Operations wants to send the first 1 MiB quickly, then cap each download response at 250 KiB/s. The team also wants to observe what happens when a client downloads multiple files simultaneously.

**Execution:**

1. Prepare a test file significantly larger than 1 MiB in a directory Nginx can read.
2. Create location `/downloads/` mapped to that file directory.
3. Configure **limit_rate_after 1m** and **limit_rate 250k**.
4. Validate syntax with **nginx -t**, reload, and verify the URL returns the file properly.
5. Use `curl` to measure a single download; record size, average speed, and duration.
6. Download multiple files concurrently from one client to observe cumulative speed across requests.
7. Test a file smaller than 1 MiB and verify it completes before throttling begins.
8. If files are served via upstream, retest with proxy buffering on; observe network usage, temp disk, and how long the backend holds connections.
9. Review logs, compare actual speeds, and tune limits against the bandwidth budget.

Example configuration:

~~~nginx
server {
    listen 443 ssl;
    server_name files.example.com;

    location /downloads/ {
        alias /srv/downloads/;
        limit_rate_after 1m;
        limit_rate 250k;
    }
}
~~~

If an additional requirement caps each IP at two concurrent downloads, declare **limit_conn_zone** in the **http** block and apply **limit_conn** in the location. Remember that IP limits can affect users sharing NAT, and multiple Nginx instances do not share state with one another.

**Completion Criteria:**

- Explain that `limit_rate` is measured in bytes/second and applied per request.
- Explain how `limit_rate_after` affects the initial portion of a response.
- Demonstrate that multiple concurrent requests can accumulate bandwidth.
- Distinguish response speed limiting from request rate, concurrency, and upload limiting.
- Verify speeds from both the client and Nginx logs.
- Comment on the effects of proxy buffering and bandwidth budgets.

## 9. Self-Check Questions

1. If one response is capped at 200 KiB/s and a client opens four parallel download requests, what can total speed reach under ideal conditions?
2. Why does `limit_rate` not create an aggregate per-account bandwidth quota?
3. What effect does `limit_rate_after 1m` have on a file that is only 700 KiB?
4. With `proxy_buffering` enabled, how does Nginx handle upstream responses and deliver them to clients?
5. Why can a slow-downloading client cause the backend to hold resources longer when `proxy_buffering` is off?
6. When should `limit_rate` be combined with `limit_conn`?
7. What type of mechanism is required if the goal is capping total outbound bandwidth of the entire server?

Download bandwidth limiting is a response-throttling tool that helps allocate links fairly and reduce the impact of large downloads. Clearly establish whether you want to limit each response, each client, or the entire system; pick directives matching that scope, test with multiple concurrent requests, and measure from both Nginx and clients before broad rollout.
