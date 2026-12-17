# Coordinating Buffers, Temporary Files, and Disk I/O Under Rising Traffic

## 1. Why Do Buffers and Disk I/O Affect Performance?

Nginx frequently sits between clients and backend applications. As traffic increases, each connection can produce data that must be held in memory, read from an upstream, sent to a client, or spooled to the filesystem. If buffers are too small, Nginx may have to write heavily to disk; if buffers are sized too large, memory consumption across concurrent connections can grow rapidly.

A proxy handles two distinct data streams:

- **Request body:** data sent by the client, such as file uploads or large POST payloads. Nginx can read and buffer the request before sending it to the upstream.
- **Response body:** data returned by the backend, such as large JSON payloads, reports, images, or downloads. Nginx can buffer the response before and while sending it to the client.

These two streams have separate directives and temporary directories. Do not confuse `proxy_request_buffering` with `proxy_buffering`.

```text
                 Client
                    |
          +---------+---------+
          |                   |
      Upload body        Download response
          |                   ^
          v                   |
    Request buffering     Response buffering
    client_body_*         proxy_buffer_*
          |                   ^
          v                   |
       Temp file          Temp file
          |                   ^
          v                   |
        Upstream application
          |                   |
          +-------------------+
```

Buffering lets Nginx absorb speed mismatches between the two sides. For instance, if a backend generates a response quickly while the client downloads slowly, Nginx can read the response from the backend first, hold part in RAM, and spill the excess to temporary files. This frees the backend connection earlier. If response buffering is disabled, the backend may have to hold the connection open for as long as the client's download speed takes.

Temporary files are not inherently an error. They are a mechanism for handling large responses or requests without keeping the entire payload in RAM. Problems arise when filesystem capacity, throughput, IOPS, inodes, or latency cannot keep up with real traffic.

This lesson belongs to the **Performance** chapter of the `NETWORK_PROXY_NGINX` module. The module teaches practical Nginx configuration as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS; while extending into caching, WebSocket, gRPC, access control, rate limiting, logging, and diagnosing issues in front of backends.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish response buffering from request buffering.
2. Explain the roles of `proxy_buffer_size`, `proxy_buffers`, and `proxy_busy_buffers_size`.
3. Configure `proxy_temp_path`, `proxy_temp_file_write_size`, and `proxy_max_temp_file_size`.
4. Configure `client_body_buffer_size` and `client_body_temp_path` for request bodies.
5. Estimate memory and disk space across concurrent connections.
6. Choose temporary file storage locations based on I/O speed, capacity, inodes, and mount lifecycle.
7. Know when to enable/disable buffering for uploads, downloads, and streaming.
8. Measure the impact of slow clients, large responses, and large uploads.
9. Diagnose 502/504 errors, disk full, permission denied, and I/O-induced latency.

## 2. Response Buffering: Decoupling Upstream and Client Speeds

The `proxy_buffering` directive controls whether Nginx buffers responses from upstreams.

### 2.1. When `proxy_buffering` Is Enabled

Example:

```nginx
location /reports/ {
    proxy_pass http://report_backend;
    proxy_buffering on;
}
```

`proxy_buffering on` is the default. Nginx reads the response from the upstream into buffers. If the data does not fit in memory buffers and the client is not reading fast enough, Nginx can write part of the response to temporary files on disk.

Common benefits:

- The backend does not have to hold connections open long solely because a client downloads slowly.
- Nginx paces delivery to the client.
- Large responses do not have to sit completely in RAM.
- Improves the ability to serve many clients with varying network speeds.

In return, Nginx incurs memory allocation and disk I/O. With many large concurrent responses, the temporary directory can grow rapidly and the filesystem can become a bottleneck.

### 2.2. When `proxy_buffering` Is Disabled

```nginx
location /events/ {
    proxy_pass http://event_backend;
    proxy_buffering off;
}
```

When disabled, Nginx forwards the response to the client synchronously while reading from the upstream. Nginx skips standard response buffering and does not write responses to proxy temporary files under that mechanism.

This suits certain streaming flows such as Server-Sent Events (SSE), where clients must receive events promptly. However:

- Upstreams may have to hold connections longer if clients are slow.
- Concurrent connections to the backend may rise.
- Both backend and Nginx must be designed for long-lived connections.
- Disabling buffering does not automatically fix timeouts or rate limits.

When response buffering is off, the amount of data Nginx can receive from an upstream at one time is limited by `proxy_buffer_size`. Therefore, this setting remains important on streaming routes.

An upstream can also control buffering via the `X-Accel-Buffering` response header. Nginx honors this header by default. Setting `proxy_ignore_headers X-Accel-Buffering;` ignores it, though that should only be done when buffering policy is intentionally enforced at Nginx.

### 2.3. Choosing Buffering by Response Type

| Content Type | Typical Configuration | Reason |
|---|---|---|
| Standard JSON/API | Enable buffering | Reduces slow-client impact on the backend |
| Reports or large responses | Enable buffering; limit temp files and monitor disk | Decouples upstream/client speeds; controls I/O |
| SSE | Usually disable buffering on streaming routes | Clients receive events promptly |
| App-served downloads | Usually enable buffering to free backends sooner | Nginx absorbs speed mismatch |
| WebSocket | Use dedicated upgrade/timeout config; response buffering does not replace WebSocket proxying | Long-lived bidirectional connection |
| gRPC streaming | Evaluate by stream type and client/backend behavior | Verify flow control and latency |

Never turn buffering off across an entire server just for one streaming endpoint. Isolate routes with different requirements into separate locations.

## 3. Buffers for Upstream Responses

### 3.1. proxy_buffer_size

`proxy_buffer_size` sets the size of the first buffer used to read the initial part of the upstream response, usually containing response headers.

```nginx
location /api/ {
    proxy_pass http://api_backend;
    proxy_buffer_size 16k;
}
```

The default is usually 4 KB or 8 KB depending on platform. If an upstream sends oversized headers, Nginx may log an error such as `upstream sent too big header while reading response header from upstream`. Inspect the actual headers and consider raising the buffer appropriately.

Causes of oversized headers include long cookies, many cookies, redundant app headers, or large tokens. Increasing buffers should not be used to mask abnormal backend headers.

### 3.2. proxy_buffers

`proxy_buffers` sets the number and size of buffers used for a single proxied connection to read upstream responses.

```nginx
location /api/ {
    proxy_pass http://api_backend;
    proxy_buffers 8 16k;
}
```

The syntax is buffer count and size per buffer. For example, 8 buffers of 16 KB each provide a nominal capacity of 128 KB for this buffer group on one connection, in addition to other memory a request/connection needs.

The default is typically 8 buffers of 4 KB or 8 KB depending on platform. Do not inflate buffer counts by guesswork; consider response sizes, client speeds, concurrent connections, and RAM utilization.

### 3.3. proxy_busy_buffers_size

`proxy_busy_buffers_size` limits the total size of buffers that can be busy sending a response to the client while the remaining buffers continue reading from the upstream.

```nginx
location /api/ {
    proxy_pass http://api_backend;
    proxy_buffer_size 16k;
    proxy_buffers 8 16k;
    proxy_busy_buffers_size 32k;
}
```

The value must be compatible with the buffer size and total buffers declared. Nginx rejects configurations with invalid size relationships. Run `nginx -t` after every edit.

Do not equate `proxy_busy_buffers_size` with a connection's total memory. It governs how much buffer space may be busy transmitting responses, whereas `proxy_buffers` describes the buffer pool used to read responses.

### 3.4. Estimating Memory Usage

A rough upper-bound estimate for response buffers is:

```text
memory upper bound
≈ concurrent proxied connections
  × (proxy_buffer_size
     + proxy_buffers_count × proxy_buffer_size_per_buffer)
```

This is only a rough budgeting ceiling. Nginx allocates buffers dynamically along execution paths and config; not every connection holds the maximum allocation simultaneously. Total RAM also includes connection/request state, TLS, upstream connections, cache metadata, request body buffers, worker overhead, and other applications.

For example, with `proxy_buffer_size 16k` and `proxy_buffers 8 16k`, the rough ceiling for those two buffer parts is 144 KB per connection. Across 2,000 connections holding max buffers simultaneously, that illustrative figure already reaches about 281 MB before everything else. Use this calculation to understand concurrency scaling, not as an exact RAM forecast.

## 4. Temporary Files for Responses: `proxy_temp_path`

When response buffering is enabled and a response exceeds RAM buffers, Nginx can write remaining data to temporary files.

### 4.1. Declaring the Path

`proxy_temp_path` specifies the directory for proxied response temporary files. The directive can be placed in supported contexts such as `http`, `server`, or `location`.

```nginx
http {
    proxy_temp_path /var/cache/nginx/proxy_temp 1 2;
}
```

The trailing two numbers illustrate hash character lengths used for subdirectory levels. Nginx builds subdirectories according to the levels config; ensure the parent directory exists and workers have access permissions.

Cache files and proxy temporary files can be separated into distinct paths:

```nginx
proxy_cache_path /var/cache/nginx/cache
    levels=1:2
    keys_zone=api_cache:64m
    max_size=10g;

proxy_temp_path /var/cache/nginx/proxy_temp 1 2;
```

Cache files and temporary files serve different purposes. `proxy_cache_path` holds reusable cached responses; `proxy_temp_path` holds temporary data while Nginx buffers upstream responses. Never place a temp directory inside the document root.

### 4.2. proxy_temp_file_write_size

The `proxy_temp_file_write_size` directive caps how much data Nginx writes to a temporary file in a single write operation.

```nginx
location /downloads/ {
    proxy_pass http://download_backend;
    proxy_buffering on;
    proxy_temp_file_write_size 64k;
}
```

The default is typically 8 KB or 16 KB depending on platform; the default is bounded by the size of two buffers defined by `proxy_buffer_size` and `proxy_buffers`. Raising the write size can reduce small writes, yet also impacts buffer usage and I/O patterns. Values must remain compatible with buffer settings; verify against your running version's docs and `nginx -t`.

### 4.3. proxy_max_temp_file_size

The `proxy_max_temp_file_size` directive caps the temporary file size for a single proxied response.

```nginx
location /downloads/ {
    proxy_pass http://download_backend;
    proxy_buffering on;
    proxy_max_temp_file_size 64m;
}
```

The default is typically 1 GB. Setting it to 0 disables buffering responses to temporary files; it does not disable all in-memory response buffering. This limit does not apply in the same way to cached responses or files persisted by other storage mechanisms.

Once the temp file limit is reached, Nginx continues handling the response within existing RAM buffers and backpressure. If the client is slow, the upstream may have to wait longer because Nginx cannot spill unbounded data to disk.

Pick the limit based on the largest expected response, concurrency, and volume capacity. Avoid setting it too high if many large responses write temp files simultaneously.

### 4.4. Relationship Between Proxy Buffering and Temp Files

| Configuration | Behavior |
|---|---|
| `proxy_buffering on` and temp files permitted | Responses use RAM buffers; overflow can write to disk |
| `proxy_buffering on`, `proxy_max_temp_file_size 0` | No temp file writes; relies on RAM buffers and backpressure |
| `proxy_buffering off` | Streams responses; skips standard temp-file response buffering |
| Upstream sends `X-Accel-Buffering: no` | Can request Nginx to turn off buffering for that response |

If the temp-file volume is slow or nearly full, response buffering can become a latency source. Monitor disk throughput and upstream timings, not just CPU.

## 5. Buffers for Request Bodies: `client_body_*`

Request buffering controls data sent from clients. Common cases are file uploads, form submissions, and large POST JSON payloads.

### 5.1. proxy_request_buffering

`proxy_request_buffering` decides whether Nginx reads the entire client request body before forwarding it to the upstream.

Default:

```nginx
location /upload/ {
    proxy_pass http://upload_backend;
    proxy_request_buffering on;
}
```

When enabled, Nginx reads the client body first, holds part in memory buffers, and spills overflow to client body temporary files if needed. Nginx then sends the body to the upstream. This prevents slow-uploading clients from tying up backend connections for the duration of the upload.

When disabled:

```nginx
location /upload/ {
    proxy_pass http://upload_backend;
    proxy_request_buffering off;
}
```

Nginx forwards the request body to the upstream as chunks arrive. This is useful when the backend processes streams or wants to begin handling data before the client upload finishes.

There is an important consequence: once Nginx starts sending the request body to an upstream, the request generally cannot be retried on a different upstream peer the way a fully buffered body can. Therefore, `off` must be evaluated alongside retry policies, load balancing, and the application's streaming capabilities.

Note for requests using chunked transfer encoding: Nginx may still buffer the body if the proxy connection to the upstream does not use HTTP/1.1 or HTTP/2. If streaming these requests is required, verify `proxy_http_version 1.1` (or appropriate HTTP/2 upstream settings for your version) and confirm backend support; do not assume `proxy_request_buffering off` always eliminates all buffering.

### 5.2. client_body_buffer_size

`client_body_buffer_size` sets the buffer size used to read client request bodies.

```nginx
http {
    client_body_buffer_size 16k;
}
```

The default is typically 8 KB or 16 KB depending on platform. If a request body exceeds the buffer, the entire body or remaining portion may be written to a temporary file on disk depending on how Nginx handles the body.

Do not set this buffer to tens of megabytes just to avoid temp files if many concurrent uploads occur. Request body memory also multiplies by concurrency and can trigger RAM pressure.

### 5.3. client_body_temp_path

`client_body_temp_path` specifies the directory holding client request body temporary files:

```nginx
http {
    client_body_temp_path /var/cache/nginx/client_temp 1 2;
}
```

Separate this directory from `proxy_temp_path` so request uploads and response buffering can be monitored independently. Both directories can share a volume if capacity and I/O are budgeted, but ensure workers have permissions and the volume is mounted before Nginx starts.

### 5.4. client_max_body_size

`client_max_body_size` limits accepted request body sizes:

```nginx
location /upload/ {
    client_max_body_size 100m;
}
```

The default is typically 1 MB. When exceeded, Nginx returns `413 Request Entity Too Large`. Set limits matching business rules, disk space, and backend capacity; never leave uploads unbounded on public endpoints.

## 6. Choosing Buffering by Workload

No single buffer configuration fits every route. Group requests by body size, response size, client speed, and streaming needs.

| Workload | Request Buffering | Response Buffering | Reason |
|---|---|---|---|
| Small JSON API | On | On | Default behavior usually fits |
| Large file uploads | On to protect backends; off if streaming needed | Depends on response | Balances retries, disk, and connection hold times |
| Large file downloads | No significant body | Usually on | Decouples backend and client speeds |
| SSE/event streams | Usually no body | Usually off | Lowers event delivery latency |
| Backend returning large reports | Depends on request | On, cap temp files | Backend finishes sooner than slow clients |
| gRPC streaming | Depends on method and client | Evaluate separately | Preserves streams and flow control |

If only a few endpoints need streaming, configure them inside their specific `location` blocks. Avoid changing `proxy_buffering` or `proxy_request_buffering` at the `http` level without evaluating every application.

For routes using `grpc_pass`, do not mechanically apply `proxy_*` directives: Nginx uses a dedicated gRPC module with `grpc_buffer_size` for responses, passing responses to clients immediately upon receipt. Read the `ngx_http_grpc_module` documentation and test streams according to the gRPC protocol.

## 7. Selecting Filesystems and Budgeting I/O

Temporary files can generate substantial write load when many large responses or uploads happen concurrently. Choose volumes based on capacity, throughput, IOPS, latency, inodes, and observability.

### 7.1. Separating Volumes from the Operating System

Example layout:

```text
/var/cache/nginx/
├── proxy_temp/
├── client_temp/
└── cache/

/var/log/nginx/
└── access.log
    error.log

/srv/www/site/public/
└── static files
```

Keep temp directories separate from the document root. If using a dedicated volume, prevent temporary files from filling the root partition hosting the OS and logs.

Caches can be rebuilt; temporary files exist only during request handling. Both require limits and monitoring since they can consume disk space together.

### 7.2. SSD/NVMe vs. Network Storage

- **Local SSD/NVMe:** usually offers low latency and solid IOPS, fitting multi-file proxy temp I/O.
- **Dedicated block volume:** helps cap capacity and isolate from the root filesystem; must be mounted before Nginx starts.
- **Ephemeral disk/container writable layer:** easy to deploy, though data disappears on container replacement and carries separate quotas.
- **NFS or network storage:** latency and throughput depend on network, storage server, and locking; use only after testing under real workloads.

Do not assume NFS is a good choice for proxy temporary files. Network I/O can slow responses and stall multiple workers waiting on the filesystem.

### 7.3. Estimating Temporary Disk Demand

A rough capacity calculation:

```text
temporary disk demand
≈ concurrent large responses × average temp bytes per response
 + concurrent buffered uploads × average temp body bytes
 + safety margin
```

For example, 100 concurrent responses each spilling 20 MB to temp files can demand roughly 2 GB before counting uploads, logs, and safety margin. This is a peak estimate, not fixed consumption; measure actual buffering ratios and file lifetimes.

### 7.4. Monitoring Byte Capacity and Inodes

Check:

```bash
df -h /var/cache/nginx
df -i /var/cache/nginx
du -sh /var/cache/nginx/proxy_temp
du -sh /var/cache/nginx/client_temp
```

`df -h` shows free blocks; `df -i` shows free inodes. Many small files can exhaust inodes even while gigabytes remain free. `du` shows current directory usage, though values can change rapidly under active traffic.

Never use `chmod -R 777` to fix write errors. Identify the worker user/group, traverse permissions on every parent directory, and SELinux/AppArmor policies.

### 7.5. Capacity, Throughput, and IOPS Are Three Distinct Limits

- **Capacity:** total bytes that can be stored.
- **Throughput:** bytes read/written per second.
- **IOPS/latency:** I/O operations per second and completion time per operation.

A volume with plenty of capacity can still crawl due to low throughput or high latency. Conversely, a fast SSD that is too small can fill up during concurrent large uploads/downloads. Monitor all three dimensions.

## 8. Optimizing Static File Delivery Without Confusing It with Proxy Temp

`sendfile` and `aio` generally relate to serving static files from the filesystem. They do not replace `proxy_buffering` or `proxy_temp_path`.

### 8.1. sendfile

```nginx
http {
    sendfile on;
    tcp_nopush on;
}
```

`sendfile on` lets Nginx use the OS `sendfile` mechanism when serving static files. `tcp_nopush on` can optimize sending headers and file data when combined with `sendfile` on supported platforms.

These directives do not mean every proxied response streams straight from backend files. Proxied responses still follow proxy buffering and separate temp file rules.

### 8.2. `aio threads` and `directio`

Certain large-file workloads can consider `aio threads` or `directio` depending on OS, filesystem, and Nginx build. Each carries specific scope and trade-offs; do not enable them merely because CPU or disk looks busy.

Measure under a representative workload covering file sizes, client counts, TLS, cache state, and storage type. A tweak that reduces CPU can raise I/O or latency if misconfigured.

## 9. Measuring and Diagnosing Under Load

Never guess buffer sizes from a single request. Gather data under representative load and compare before/after each change.

### 9.1. Logging Upstream Timings and Bytes

Example:

```nginx
log_format io_diag
    '$remote_addr "$request" status=$status '
    'request_length=$request_length '
    'body_sent=$body_bytes_sent '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_time="$upstream_response_time" '
    'request_time=$request_time '
    'upstream_cache=$upstream_cache_status';

access_log /var/log/nginx/io_access.log io_diag;
```

Fields aiding analysis:

- `request_length`: size of request received from client, including request line, headers, and body.
- `body_bytes_sent`: body bytes Nginx sent to the client.
- `upstream_response_time`: time to receive response from upstream as measured by Nginx.
- `request_time`: total request time until response transmission finishes.
- `upstream_addr` and `upstream_status`: chosen backend and returned status.
- `upstream_cache_status`: cache state if proxy caching is configured on the location.

Never log `Authorization`, cookies, or sensitive request bodies just to measure performance.

### 9.2. Observing the Operating System

Useful Linux tools:

```bash
iostat -xz 1
pidstat -dru -p ALL 1
vmstat 1
df -h
df -i
ss -s
```

- `iostat -xz 1`: monitor block device throughput, queues, and latency.
- `pidstat`: monitor CPU, memory, and I/O per process.
- `vmstat`: track run queues, swap, and system state.
- `df`: monitor block capacity and inodes.
- `ss -s`: view socket and connection summaries.

These commands require appropriate privileges and packages. Read metrics over time and correlate with request logs; a single snapshot can miss peak bursts.

### 9.3. Symptoms to Investigate

| Symptom | Where to Investigate |
|---|---|
| Backend holds connections long when clients download slowly | Check `proxy_buffering`, response size, and client speed |
| Temporary directory grows rapidly | Check response/upload concurrency, temp-file limits, and volume capacity |
| 413 during upload | Check `client_max_body_size` |
| 502 with oversized upstream header error | Inspect backend headers and `proxy_buffer_size` |
| Disk latency rises, requests slow down | Inspect temp files, volumes, IOPS, and throughput |
| RAM rises with concurrency | Estimate per-connection buffer/request memory |
| Upload fails to retry to another upstream | Check `proxy_request_buffering off` and when body bytes began sending |
| SSE delivers events with delay | Check Nginx buffering and `X-Accel-Buffering` header |
| Disk has free space yet writes fail | Check inodes, permissions, and security policies |

## 10. Lab: Large Responses, Large Uploads, and Temporary Files

This lab uses a Node.js backend and Nginx to observe response buffering, request buffering, and temporary files. The commands are practical instructions; they were not executed in a live environment during authoring.

### 10.1. Create Directories

```bash
mkdir -p /tmp/nginx-io-lab/proxy_temp
mkdir -p /tmp/nginx-io-lab/client_temp
```

### 10.2. Run the Node.js Backend

Open a terminal and start the server:

```bash
node -e '
const http = require("http");

http.createServer((req, res) => {
  if (req.url === "/large") {
    const body = Buffer.alloc(8 * 1024 * 1024, "x");
    res.writeHead(200, {
      "Content-Type": "application/octet-stream",
      "Content-Length": body.length
    });
    res.end(body);
    return;
  }

  if (req.url === "/upload" && req.method === "POST") {
    let bytes = 0;
    req.on("data", chunk => { bytes += chunk.length; });
    req.on("end", () => {
      res.writeHead(200, { "Content-Type": "application/json" });
      res.end(JSON.stringify({ received_bytes: bytes }) + "\n");
    });
    return;
  }

  res.writeHead(200, { "Content-Type": "text/plain" });
  res.end("io lab backend\n");
}).listen(19000, "127.0.0.1", () => {
  console.log("io lab backend on 127.0.0.1:19000");
});
'
```

The `/large` endpoint returns 8 MB. The `/upload` endpoint counts received bytes and returns JSON.

### 10.3. Configure Nginx

Place these directives in appropriate contexts:

```nginx
http {
    proxy_temp_path /tmp/nginx-io-lab/proxy_temp 1 2;
    client_body_temp_path /tmp/nginx-io-lab/client_temp 1 2;

    upstream io_lab_backend {
        server 127.0.0.1:19000;
    }

    server {
        listen 127.0.0.1:18080;
        server_name io-lab.test;

        location /large {
            proxy_pass http://io_lab_backend;

            proxy_buffering on;
            proxy_buffer_size 16k;
            proxy_buffers 8 16k;
            proxy_busy_buffers_size 32k;

            proxy_temp_file_write_size 64k;
            proxy_max_temp_file_size 4m;
        }

        location /upload {
            proxy_pass http://io_lab_backend;

            client_max_body_size 20m;
            client_body_buffer_size 16k;
            proxy_request_buffering on;
        }
    }
}
```

`proxy_max_temp_file_size 4m` caps the temporary response file for a single response. An 8 MB file may require buffering and temp files when the client reads slowly. Nginx can still pace the stream once the temp file limit is reached.

### 10.4. Validate and Reload

```bash
sudo nginx -t
sudo nginx -s reload
sudo ss -ltnp | grep -E ':18080|:19000'
```

Reload only after `nginx -t` succeeds. If Nginx runs inside a container, loopback inside the container does not automatically point to the host or another backend container.

### 10.5. Test Response Buffering

Fetch the large response with client rate limiting:

```bash
curl --limit-rate 128k \
  -o /dev/null \
  -w 'status=%{http_code} total=%{time_total}s bytes=%{size_download}\n' \
  http://127.0.0.1:18080/large
```

While downloading, open another terminal and watch the temp directory:

```bash
du -sh /tmp/nginx-io-lab/proxy_temp
find /tmp/nginx-io-lab/proxy_temp -type f
```

Temporary files may exist while the response is buffered and be removed once the request finishes. Visibility depends on client speed, buffers, filesystem, and Nginx version; if no files appear, try a slower client rate or a larger response within lab limits.

### 10.6. Test Request Buffering During Upload

Create a 2 MB upload file:

```bash
dd if=/dev/zero of=/tmp/nginx-io-lab/upload.bin bs=1M count=2
```

Send the file:

```bash
curl -i \
  --data-binary @/tmp/nginx-io-lab/upload.bin \
  http://127.0.0.1:18080/upload
```

With `client_body_buffer_size 16k`, request bodies exceeding the buffer can be written into the client body temporary directory when request buffering is enabled. The backend returns `received_bytes` near 2 MB.

To compare streaming requests, temporarily change `proxy_request_buffering on` to `off`, run `nginx -t`, reload, and resend the file. Observe when the backend starts receiving body data and note how upstream retry capability changes once Nginx begins sending the body.

### 10.7. Clean Up the Lab

Stop Node.js with `Ctrl+C`. Remove only the lab server block and path directives, run `nginx -t`, and reload a valid configuration. Delete `/tmp/nginx-io-lab` that you created only after no configuration references it; never delete production temporary paths.

## 11. Self-Check Exercises

1. **Two buffering types:** How do `proxy_buffering` and `proxy_request_buffering` differ?  
   **Answer:** The first controls responses from upstreams; the second controls request bodies from clients.

2. **Slow clients:** Why can response buffering let a backend release connections earlier?  
   **Answer:** Nginx reads the response from the backend into buffers/temp files, then delivers it to the client at the client's pace.

3. **Large headers:** Which directive should be inspected on an `upstream sent too big header` error?  
   **Answer:** Inspect actual headers and consider `proxy_buffer_size`; never raise it blindly if the backend emits abnormal cookies/headers.

4. **Response temp files:** What does `proxy_max_temp_file_size 0` mean?  
   **Answer:** Disables spilling responses to temporary files; it does not disable all RAM buffering.

5. **Large uploads:** What can Nginx do when a request body exceeds `client_body_buffer_size`?  
   **Answer:** Write the body or excess portion to a client body temporary file.

6. **Streaming uploads:** What risk arises with `proxy_request_buffering off`?  
   **Answer:** Once Nginx begins sending the body to an upstream, the request generally cannot be retried on another upstream peer.

7. **Capacity:** Why monitor inodes in addition to byte usage?  
   **Answer:** A volume can exhaust inodes even with gigabytes remaining, especially when creating many small temporary files.

8. **SSE:** Why does an SSE endpoint typically disable response buffering?  
   **Answer:** So events reach clients promptly instead of sitting in buffers; evaluate long-lived backend connections accordingly.

9. **Filesystem:** Why avoid placing temp paths inside the document root?  
   **Answer:** To prevent temporary files from accidentally being exposed as public web content.

10. **RAM estimation:** How does concurrency affect buffer budgets?  
    **Answer:** Per-connection buffer limits multiplied by concurrent connections determine potential memory demand; add all other memory consumers as well.

## 12. Checklist and References

Before tuning buffers and temporary files, verify:

- [ ] Distinguished response buffering from request buffering.
- [ ] Disabled buffering only on routes truly needing streaming.
- [ ] `proxy_buffer_size`, `proxy_buffers`, and `proxy_busy_buffers_size` are compatible.
- [ ] Oversized upstream headers inspected before enlarging buffers.
- [ ] `proxy_temp_path` sits outside document root with proper write permissions.
- [ ] `proxy_temp_file_write_size` and `proxy_max_temp_file_size` fit response sizes.
- [ ] `client_body_buffer_size` and `client_body_temp_path` fit upload workloads.
- [ ] `client_max_body_size` enforces business limits.
- [ ] `proxy_request_buffering off` evaluated alongside retries and load balancing.
- [ ] RAM budgeted for concurrency and maximum buffers.
- [ ] Volume provides sufficient capacity, inodes, throughput, and IOPS.
- [ ] Mount point is available before Nginx starts.
- [ ] Monitored `df -h`, `df -i`, I/O latency, and request timing under load.
- [ ] Logs exclude tokens, cookies, and sensitive request bodies.
- [ ] Tested large responses, large uploads, slow clients, and streaming.
- [ ] `nginx -t` succeeded before reloading.

Official references:

- [Nginx — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_buffering`, `proxy_buffers`, `proxy_buffer_size`, `proxy_temp_path`, `proxy_request_buffering`, and related directives.
- [Nginx — ngx_http_core_module](https://nginx.org/en/docs/http/ngx_http_core_module.html): `client_body_buffer_size`, `client_body_temp_path`, `client_max_body_size`, `sendfile`, and `aio`.
- [Nginx — ngx_http_grpc_module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html): `grpc_pass` and `grpc_buffer_size` for gRPC connections.
- [Nginx — Admin Guide: Reverse Proxy](https://docs.nginx.com/nginx/admin-guide/web-server/reverse-proxy/): reverse proxy context and request/response handling.
- [Linux — iostat](https://man7.org/linux/man-pages/man1/iostat.1.html): monitoring block device throughput, queues, and latency.
- [Linux — df](https://man7.org/linux/man-pages/man1/df.1.html): monitoring filesystem capacity and inodes.

**Key takeaway:** response buffering protects backends from slow-downloading clients using RAM and optional temporary files; request buffering lets Nginx read client bodies before forwarding them to backends. Both streams have separate buffers, temp paths, and trade-offs. As traffic grows, set limits according to concurrency, disk capacity, and I/O speed, and measure under a representative workload before changing configuration.