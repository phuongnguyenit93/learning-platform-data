# Testing Large Uploads, Large Downloads, and Slow Clients

## 1. Why Must Large Transfers and Slow Clients Be Tested?

In the **NETWORK_PROXY_NGINX** module, Nginx acts as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS. Systems may also use caching, WebSocket, gRPC, access control, rate limiting, logging, and pre-backend error diagnostics. These capabilities must be tested across varying payload sizes and client speeds, because a small, fast request cannot represent large uploads/downloads or slow connections.

A large file transfer request can consume:

- Bandwidth from the client to Nginx.
- Request/response memory buffers.
- Temporary directory capacity and I/O.
- File descriptors and connection slots.
- CPU for TLS, checksums, compression, or WAF inspection.
- Upstream connections and resources.
- Worker connection hold time and system resources.

A slow client can hold a connection open for a long time even if the backend processes fast. If Nginx does not buffer the response, the backend may stay tied up for the entire duration of the client download. If Nginx buffers the request, the backend may receive the request only after the client finishes sending the entire body. These two options create different trade-offs.

```text
                  Client
                    |
                    | large upload / slow upload
                    v
              +-----------+
              |  NGINX    |
              |           |
              | client    |
              | body      |
              | buffer    |
              +-----+-----+
                    |
                    | proxy_request_buffering
                    v
              +-----------+
              | Upstream  |
              | backend   |
              +-----------+
                    |
                    | large response
                    v
              +-----------+
              |  NGINX    |
              | response  |
              | buffers / |
              | temp file |
              +-----+-----+
                    |
                    | slow download
                    v
                  Client
```

This lesson explains how Nginx receives request bodies, forwards uploads, buffers responses, serves static files, and handles slow clients. The lab builds a backend capable of streaming uploads and serving large downloads to compare buffering against streaming.

After this lesson, you will be able to:

1. Distinguish client body buffering from proxy request buffering and proxy response buffering.
2. Configure `client_max_body_size`, `client_body_buffer_size`, and `client_body_temp_path`.
3. Explain the impact of `proxy_request_buffering on/off` on large uploads.
4. Explain the impact of `proxy_buffering on/off` on large downloads and backends.
5. Choose appropriate timeouts for client body, upstream connect/send/read, and downstream send.
6. Distinguish inter-I/O timeouts from total request deadlines.
7. Check temporary storage space, permissions, and I/O during large file transfers.
8. Simulate slow uploads/downloads with curl and measure duration, size, and status.
9. Detect 413, 408, 499, 502, and 504 in large-transfer scenarios.
10. Evaluate the impact of buffering, concurrency, TLS, and rate limiting.
11. Verify file integrity, content length, and resume support during file downloads.
12. Design a test matrix and acceptance criteria before production rollout.

## 2. Upload Flow Through Nginx

### 2.1. Request Body Processing Steps

When a client sends a POST/PUT with a body, Nginx reads the request line and headers first, then receives the body. The body may be held in memory buffers or written to a temporary directory depending on size and configuration.

With a reverse proxy, Nginx can buffer the entire request body before sending it upstream or forward the body as it reads from the client.

```text
Client sends headers
       |
       v
NGINX checks request size
       |
       v
NGINX reads request body
       |
       +---- fits in body buffer ----> memory
       |
       +---- exceeds buffer ---------> client_body_temp_path
       |
       v
proxy_request_buffering?
       |
       +---- on ----> receive full body, then send upstream
       |
       +---- off ---> stream body to upstream as it arrives
       |
       v
Application processes upload
       |
       v
Response returns to client
```

### 2.2. client_max_body_size

The `client_max_body_size` directive limits the request body size accepted by Nginx:

```nginx
http {
    client_max_body_size 128m;
}
```

It can be set in `http`, `server`, or `location` context. Nginx's default is `1m`. When a request body exceeds the limit, Nginx returns HTTP 413 Request Entity Too Large (in modern HTTP semantics commonly called Content Too Large).

Example applied specifically to uploads:

```nginx
server {
    location /upload/ {
        client_max_body_size 128m;
        proxy_pass http://upload_backend;
    }
}
```

Limits must align with the application, storage, WAF, API gateway, and other proxies along the path. If the edge permits 128 MB while the gateway or application accepts only 32 MB, requests will still fail at a downstream layer.

Do not set `client_max_body_size 0` just to avoid 413 errors. A value of `0` disables body size checking and allows clients to send unlimited data under Nginx's policy.

### 2.3. client_body_buffer_size

`client_body_buffer_size` defines the buffer used to read the request body:

```nginx
client_body_buffer_size 128k;
```

If a body exceeds the buffer size, Nginx may write part or all of the body to a temporary file. This is normal behavior and does not mean the request failed.

Distinguish:

- `client_body_buffer_size`: buffer region when Nginx reads body from the client.
- `proxy_buffer_size`: buffer for the initial part of the upstream response, usually holding response headers.
- `proxy_buffers`: buffers used to read the response body from the upstream.
- `proxy_request_buffering`: controls whether Nginx buffers the request body before sending upstream or streams it.
- `proxy_buffering`: controls whether Nginx buffers the upstream response before/while sending to the client.

Do not make every buffer huge to handle large files. Large buffers increase memory consumption across many concurrent requests.

### 2.4. client_body_temp_path

Temporary files for request bodies are written under `client_body_temp_path`:

```nginx
http {
    client_body_temp_path /var/cache/nginx/client_temp 1 2;
}
```

The directory needs to:

- Exist before Nginx handles requests.
- Be writable by the worker user.
- Have sufficient free space and inodes.
- Reside on a filesystem with appropriate performance.
- Have clear cleanup/monitoring policies.

Do not place this directory on a read-only filesystem if Nginx needs to write bodies. For containers, consider ephemeral storage limits and writable volumes. If the path resides on `tmpfs`, data consumes RAM and is lost on restart.

### 2.5. client_body_timeout

`client_body_timeout` sets the maximum interval between two consecutive read operations for the body from the client:

```nginx
client_body_timeout 30s;
```

This is not a total deadline for the upload to finish. A client sending slowly yet steadily can keep a request open longer than 30 seconds without triggering the timeout. If the client stops sending longer than this interval between two reads, Nginx closes the request.

This distinction is critical when testing slow clients. Separate slow uploads due to low bandwidth from stalled uploads that stop sending data.

### 2.6. client_header_timeout

`client_header_timeout` controls how long Nginx waits for the client to finish sending request headers:

```nginx
client_header_timeout 15s;
```

This is separate from `client_body_timeout`. A client sending headers slowly can hold a connection before Nginx begins reading the body. It helps reduce the risk of slow-header connections occupying resources for too long.

### 2.7. Body Size and Requests Without Content-Length

Requests may send bodies using `Content-Length` or chunked transfer encoding. Nginx still enforces body limits while reading data, even when `Content-Length` is absent initially.

Do not rely solely on the client-sent `Content-Length` header to protect backends. Nginx must inspect the actual body per policy.

For HTTP/1.1 chunked requests, if streaming the body through the proxy, ensure the proxy HTTP version supports proper transfer framing. Explicitly set `proxy_http_version 1.1` when configuring `proxy_request_buffering off`.

## 3. Buffering Requests When Proxying Uploads

### 3.1. proxy_request_buffering on

By default, `proxy_request_buffering` is `on`. Nginx reads the entire request body before sending the request to the upstream:

```nginx
location /upload/ {
    proxy_request_buffering on;
    proxy_pass http://upload_backend;
}
```

Benefits:

- The backend does not hold a connection throughout a slow client upload.
- Nginx can detect oversized bodies before forwarding to the backend.
- The request is completely received before starting the upstream request.
- More opportunities to retry another upstream before the body is sent.

Costs:

- Nginx holds the client connection open while receiving the body.
- Large bodies may be written to temporary files.
- Temporary storage needs adequate capacity and I/O.
- Slow uploads can increase concurrent open connections and temp files.

### 3.2. proxy_request_buffering off

When buffering is off, Nginx forwards body chunks to the upstream as soon as they are read from the client:

```nginx
location /upload-stream/ {
    proxy_http_version 1.1;
    proxy_request_buffering off;
    proxy_pass http://upload_backend/;
}
```

Benefits:

- The backend can start processing data before the client finishes sending.
- Reduces the need to write the entire request body to temporary files.
- Suitable for streaming uploads or chunk-processing backends.

Costs and limitations:

- The backend endures long-lived connections from slow clients.
- Upstream resources can remain occupied for the upload duration.
- Once Nginx starts sending the body to one upstream, it cannot fail over and retry another upstream as when the body is fully buffered.
- Backpressure, timeouts, and client-disconnect behavior must be tested.

### 3.3. Comparing the Two Modes

| Criterion | `proxy_request_buffering on` | `proxy_request_buffering off` |
| --- | --- | --- |
| Send body to backend | After receiving full body | While receiving body |
| Request temporary files | May be used | Reduces need to buffer full body |
| Backend exposure to slow clients | Lower during upload phase | Higher |
| Backend starts processing early | No | Yes |
| Retry to another upstream | Possible before sending body | Limited once body sending begins |
| Best suited for | Typical uploads, non-streaming backends | Streaming uploads, chunk processing |
| Primary risk | Disk I/O and temporary storage | Holding upstream connections open long |

### 3.4. Choosing Based on Application Type

Use `buffering on` when the backend only processes after having the full file, or to shield the backend from client upload speeds. Use `buffering off` when the application genuinely requires streaming and handles backpressure.

Do not turn off buffering simply because files are large. Large files can buffer to disk; base the decision on throughput, disk capacity, backend concurrency, and latency requirements.

### 3.5. Uploads Across Multiple Proxy Layers

If requests traverse an edge Nginx and then a gateway Nginx, each hop has its own policy. The edge may buffer the body before sending to the gateway; the gateway may buffer again before the application.

This can cause multiple temporary file writes and extra disk I/O. If end-to-end streaming is required, inspect `proxy_request_buffering` at every hop and ensure compatible HTTP versions.

Disabling buffering on one hop does not achieve end-to-end streaming if an upstream/front hop still waits for the full body. Conversely, enabling buffering at one hop can protect downstream backends from slow clients.

## 4. Buffering Responses During Large Downloads

### 4.1. proxy_buffering on

By default, `proxy_buffering` is `on`. Nginx reads the upstream response into buffers and may spill excess to temporary files before/while sending to the client:

```nginx
location /download/ {
    proxy_buffering on;
    proxy_pass http://download_backend;
}
```

Benefits:

- The backend can deliver the response faster and release its connection sooner.
- Slow clients do not necessarily tie up backend connections for the entire download.
- Nginx can pace downstream delivery.
- Absorbs speed mismatches between upstream and client.

Costs:

- Consumes memory for response buffers.
- Large responses may write temporary files.
- Requires capacity, inodes, and I/O for `proxy_temp_path`.
- Nginx still holds the client connection open while sending the response.

### 4.2. proxy_buffering off

When response buffering is disabled:

```nginx
location /download-stream/ {
    proxy_buffering off;
    proxy_pass http://download_backend;
}
```

Nginx passes the response to the client immediately upon receiving from the upstream. If the client reads slowly, backpressure propagates back to the upstream. The backend may have to keep the connection open and pace sending to the client.

This fits streaming responses, event streams, or applications needing immediate forwarding. For typical large file downloads, `buffering on` usually decouples backend speed from client speed better.

### 4.3. Distinguishing proxy_buffering from proxy_request_buffering

| Directive | Data direction | Question |
| --- | --- | --- |
| `proxy_request_buffering` | Client → Nginx → upstream | Does Nginx receive the full upload before sending to backend, or stream immediately? |
| `proxy_buffering` | Upstream → Nginx → client | Does Nginx buffer the response or forward immediately to the client? |

The two directives are independent. You can buffer requests while streaming responses, or stream requests while buffering responses. Select each mode per workload.

### 4.4. proxy_buffer_size and proxy_buffers

Example:

```nginx
location /download/ {
    proxy_buffering on;
    proxy_buffer_size 16k;
    proxy_buffers 8 16k;
    proxy_busy_buffers_size 32k;
    proxy_pass http://download_backend;
}
```

- `proxy_buffer_size` is used for the first part of the upstream response, usually holding response headers.
- `proxy_buffers` specifies the number and size of additional response buffers.
- `proxy_busy_buffers_size` limits the buffers busy sending to the client while remaining buffers can continue reading from the upstream.

These values are examples. Size them according to response headers, concurrency, memory budgets, and real data sizes. Do not use oversized buffer sizes as a substitute for proper temporary storage design.

### 4.5. proxy_temp_path

When responses do not fit in buffers, Nginx can write data to proxy temporary files:

```nginx
http {
    proxy_temp_path /var/cache/nginx/proxy_temp 1 2;
}
```

The directory needs write permissions and adequate space. Monitor space, inodes, disk latency, and file cleanup. With many concurrent large downloads, temporary storage can grow rapidly.

### 4.6. proxy_max_temp_file_size

This directive caps the maximum size of a response written to a temporary file when proxy buffering is enabled:

```nginx
proxy_max_temp_file_size 512m;
```

Setting `0` disables writing responses to temporary files. Nginx then throttles using available buffers and downstream speed; the upstream may experience backpressure sooner.

Do not set `0` merely to avoid disk I/O without measuring the impact on upstream connections. Nor set the cap overly high without accounting for aggregate capacity across concurrent responses.

### 4.7. proxy_temp_file_write_size

This directive controls the chunk size written per temporary file write operation:

```nginx
proxy_temp_file_write_size 64k;
```

Tune according to buffer sizes and filesystem. Too small increases write syscalls; too large increases data buffered per write. Measure under realistic workloads rather than tuning from a single file download.

### 4.8. X-Accel-Buffering Header

An upstream can send `X-Accel-Buffering` to control response buffering. When the application emits this header, Nginx can alter buffering behavior per response.

Do not let untrusted backends freely control buffering on every route. You can configure policy to ignore the header when Nginx needs centralized control, while testing impacts on streaming endpoints that rely on buffering off.

## 5. Serving Large Static Files

### 5.1. Static Files via root or alias

Nginx can serve files directly without proxying to an application:

```nginx
server {
    listen 8080;
    server_name files.lab.test;

    location /files/ {
        alias /srv/files/;
        sendfile on;
    }
}
```

For URL `/files/archive.bin`, Nginx looks up `/srv/files/archive.bin`. Verify paths, read permissions, and directory traverse permissions.

### 5.2. sendfile

`sendfile` enables Nginx to use kernel mechanisms to transfer file data to sockets more efficiently under supported conditions:

```nginx
sendfile on;
```

This is a common choice for large static files. It does not replace disk capacity, network throughput, or concurrency controls. Test behavior across your real filesystem, container volumes, and platform.

### 5.3. Range Requests and Resume

HTTP `Range` lets clients request part of a file. Nginx's static file module supports byte ranges in standard cases.

Example:

```bash
curl -H 'Range: bytes=0-1048575' \
  -D headers.txt \
  -o first-megabyte.bin \
  http://127.0.0.1:18092/static/large.bin
```

Expect `206 Partial Content` and an appropriate `Content-Range`. Range allows clients to re-fetch segments or resume downloads if both server and client support it.

For files served through an upstream, resume capability depends on whether the backend application handles `Range`/`If-Range` properly. Do not assume every reverse-proxied download supports resume out of the box.

### 5.4. Content-Length and Streaming Responses

When the backend knows the file size upfront, `Content-Length` helps clients show progress and detect truncated responses. For streaming responses of unknown size, use transfer framing appropriate for the HTTP version.

Inspect actual responses through Nginx, as buffering, compression, or transformations can alter how data is transferred.

## 6. Timeouts and Slow Clients

### 6.1. There Is No Single Timeout for an Entire Request

Nginx has distinct timeouts for different phases:

| Directive | Phase | Meaning |
| --- | --- | --- |
| `client_header_timeout` | Client sending headers | Time to receive request headers |
| `client_body_timeout` | Client sending body | Interval between two body read operations |
| `send_timeout` | Nginx sending response to client | Interval between two successful write operations |
| `proxy_connect_timeout` | Nginx connecting to upstream | Time to establish connection |
| `proxy_send_timeout` | Nginx sending request to upstream | Interval between two write operations |
| `proxy_read_timeout` | Nginx reading response from upstream | Interval between two read operations |
| `keepalive_timeout` | Client connection idle | Duration to keep idle keepalive connections open |

Inter-I/O timeouts are not total request deadlines. A request transferring data continuously can run longer than the timeout value without being terminated.

### 6.2. client_body_timeout Is Not Total Upload Time

Example:

```nginx
client_body_timeout 30s;
```

If a client sends chunks steadily without leaving a gap exceeding 30 seconds between two reads, an upload can last several minutes without breaching the timeout. If the client pauses sending body data longer than the threshold, Nginx can close the request.

During testing, record upload speed and when the backend receives the first chunk. Do not conclude the timeout is broken simply because total upload time exceeds 30 seconds.

### 6.3. proxy_send_timeout and proxy_read_timeout

Example:

```nginx
proxy_connect_timeout 5s;
proxy_send_timeout 60s;
proxy_read_timeout 60s;
```

- `proxy_connect_timeout` limits upstream connection establishment.
- `proxy_send_timeout` measures intervals between writes sending the request upstream.
- `proxy_read_timeout` measures intervals between reads receiving the response from upstream.

If a backend processes for a long time before sending any bytes, `proxy_read_timeout` can expire. If the backend sends data steadily, total response time can exceed the timeout value.

### 6.4. send_timeout for Slow Downstream Clients

```nginx
send_timeout 30s;
```

`send_timeout` limits intervals between writes sending the response to the client. It does not limit total download duration.

A client downloading steadily at low speed can hold the connection longer than 30 seconds. A client that stops reading long enough can have its connection closed by Nginx.

### 6.5. Separating Timeouts by Location

Uploads and downloads have different profiles. Configure them separately:

```nginx
location /upload/ {
    client_body_timeout 120s;
    proxy_send_timeout 120s;
    proxy_read_timeout 120s;
    proxy_request_buffering on;
    proxy_pass http://upload_backend;
}

location /download/ {
    send_timeout 60s;
    proxy_read_timeout 120s;
    proxy_buffering on;
    proxy_pass http://download_backend;
}
```

Values are examples only. Raising timeouts must be paired with size, concurrency, rate, and capacity limits. Overly long timeouts let connections stay open longer and increase resource exhaustion risk.

### 6.6. Slowloris and Slow Body

Clients sending headers or bodies very slowly can tie up connections. Typical coordinated defenses:

- `client_header_timeout`.
- `client_body_timeout`.
- `client_max_body_size`.
- `limit_conn` on an appropriate key.
- Firewall/load balancer connection limits.
- Rate limiting at appropriate layers.
- Monitoring active connections and request duration.

Do not simply raise timeouts to accommodate slow clients. Define minimum acceptable rates, business max durations, and capacity limits.

## 7. Limiting Download Speed

### 7.1. limit_rate

Nginx can throttle response transmission speed per request:

```nginx
location /downloads/ {
    limit_rate 512k;
    root /srv/www;
}
```

`512k` is roughly 512 KiB/s in Nginx size notation. `limit_rate` applies to a single request/connection response; it is not an aggregate per-user quota across multiple connections.

### 7.2. limit_rate_after

You can allow an initial portion of the response to transfer quickly before throttling:

```nginx
location /downloads/ {
    limit_rate_after 1m;
    limit_rate 512k;
    root /srv/www;
}
```

This example lets the first 1 MB transfer before limiting the remainder. This can improve initial perceived latency for file downloads, but must be tested across multiple clients and parallel connections.

### 7.3. Rate Limiting Does Not Replace Concurrency Control

A client can open multiple connections to download in parallel. Per-request `limit_rate` does not ensure a client's aggregate throughput stays below a shared cap.

If total concurrency or total bandwidth per account must be limited, apply policies at the gateway/application or use a shared-state rate limiter. Combine `limit_conn` and rate limits using verified keys.

## 8. Temporary Storage and System Resources

### 8.1. Two Primary Temporary File Types

| Directive | Data written | When it can occur |
| --- | --- | --- |
| `client_body_temp_path` | Client request body | Large uploads or request buffering |
| `proxy_temp_path` | Upstream response body | Response buffering exceeding memory buffers |

Both directories can reside on the same filesystem or separate ones. On the same filesystem, concurrent uploads and downloads compete for space and I/O.

### 8.2. Capacity Estimation

A rough estimate for temporary storage:

- Number of concurrently buffered uploads × average body size.
- Number of concurrently buffered downloads × unsent response portion.
- Add headroom for logs, OS files, and other workloads.
- Add safety margin for bursts and max file size.

For instance, 20 concurrent 100 MB uploads could require up to roughly 2 GB of temporary storage if full bodies buffer to disk. This is a capacity estimate, not an exact formula, since parts of a body may remain in memory or already be forwarded.

### 8.3. Filesystems and Inodes

Monitor:

- Free disk space.
- Free inodes.
- IOPS and disk latency.
- Filesystem quotas.
- Mount options.
- Container ephemeral storage.
- Disk pressure on Kubernetes nodes.
- Permissions and ownership.
- SELinux/AppArmor policies.

A full disk can break uploads/downloads even when Nginx config is valid. A directory with free space but exhausted inodes can also fail to create new temporary files.

### 8.4. Separating Volumes for Temporary Data

In container environments, you can mount a dedicated volume for temp data. Ensure:

- Directories exist before Nginx starts.
- Worker user has write permissions.
- Volume is not read-only.
- Capacity limit covers peak load.
- Cleanup happens when containers are replaced.
- Avoid sharing volumes with persistent business data if Nginx deletes temp files.

Temporary files are transient buffers. Never rely on them as durable upload storage; the application must persist files to proper storage.

### 8.5. Memory and Concurrency

Each request can use multiple buffers and hold sockets/file descriptors. As concurrency rises, total memory pressure grows even if individual buffers are small.

Monitor:

- Active connections.
- Worker process memory.
- File descriptors.
- Buffer/temp file activity.
- Request duration.
- CPU and disk wait.
- Upstream active connections.

Do not raise `worker_connections` while ignoring file descriptor, memory, and backend capacity limits.

## 9. Designing Large-Transfer Tests

### 9.1. Choosing Test Sizes

Select representative size tiers:

| Tier | Example size | Goal |
| --- | ---: | --- |
| Small | 1 MB | Baseline |
| Medium | 16 MB | Buffer transition |
| Large | 64 MB | Temporary files and throughput |
| Very large | 128 MB | Test configured limit |
| Over limit | 129 MB | Verify 413 |

Numbers are lab examples for `client_max_body_size 128m`. Production must use realistic sizes and application policies.

### 9.2. Testing Uploads

For each size tier, record:

- HTTP status.
- Uploaded bytes.
- Upload time.
- Average throughput.
- Request ID.
- Timestamp when backend receives first chunk.
- Timestamp when backend receives last chunk.
- Temporary storage usage.
- CPU, memory, and disk I/O.

Compare `proxy_request_buffering on` and `off`.

### 9.3. Testing Downloads

Record:

- HTTP status.
- `Content-Length` or actual bytes received.
- Download duration.
- Throughput.
- File hash when verifying integrity.
- Upstream response completion time.
- Temporary file usage.
- Active upstream connections.

Compare `proxy_buffering on` and `off` with both fast and slow clients.

### 9.4. Testing Slow Clients

Use `curl --limit-rate` to throttle transfer speed:

```bash
curl --limit-rate 512k ...
```

For uploads, throttle body sending rate. For downloads, throttle response receiving rate. Observe whether the backend stays tied up on connections or whether Nginx buffers data to temporary storage.

### 9.5. Testing Concurrency

Do not test only a single file. Run multiple concurrent uploads/downloads to uncover:

- Disk capacity exhaustion.
- File descriptor exhaustion.
- Backend connection saturation.
- Queueing and latency.
- 413/408/499/502/504 errors.
- Buffer/temp file growth.
- CPU and memory pressure.

Ramp concurrency gradually and within bounds in staging. Never generate load exceeding production capacity without an authorized control plan.

### 9.6. Verifying Content Integrity

For uploads, the backend can compute SHA-256 while reading the body. Compare client and backend hashes to confirm no data loss or corruption.

For downloads, compare the received file against the source hash. Verify actual bytes received, `Content-Length`, and status. A 200 response with a truncated or corrupted file is still a test failure.

## 10. Lab: Large Uploads/Downloads and Slow Clients

This lab uses Linux/WSL, Nginx, Node.js, and curl. All listeners bind to loopback. Never run experimental configurations on production Nginx.

### 10.1. Diagram and Ports

```text
curl
 |
 | upload / slow upload
 | slow download
 v
NGINX 127.0.0.1:18092
 |
 +---- client body buffer/temp
 |
 +---- proxy request buffering on/off
 |
 +---- proxy response buffering on/off
 |
 +---- proxy temp files
 |
 v
Node.js 127.0.0.1:3209
   /upload
   /download/<megabytes>
```

| Component | Address/Path |
| --- | --- |
| Nginx | `127.0.0.1:18092` |
| Node.js backend | `127.0.0.1:3209` |
| Client body temp | `/tmp/nginx-large/client_body` |
| Proxy temp | `/tmp/nginx-large/proxy_temp` |
| Access log | `/tmp/nginx-large/access.log` |
| Error log | `/tmp/nginx-large/error.log` |

### 10.2. Creating Lab Directories

```bash
mkdir -p /tmp/nginx-large/client_body
mkdir -p /tmp/nginx-large/proxy_temp
mkdir -p /tmp/nginx-large/static
```

The Nginx worker needs write permissions to both temporary directories and read permissions on static files. If running Nginx as a different user, adjust ownership/permissions accordingly.

### 10.3. Creating the Node.js Backend

Create `/tmp/nginx-large/app.js`:

```javascript
const http = require("node:http");
const crypto = require("node:crypto");

const server = http.createServer((req, res) => {
  const requestId = req.headers["x-request-id"] || "-";

  if (req.method === "POST" && req.url === "/upload") {
    const startedAt = Date.now();
    const hash = crypto.createHash("sha256");
    let bytes = 0;
    let firstChunkAt = null;

    console.log(JSON.stringify({
      event: "upload-request-start",
      requestId,
      time: new Date(startedAt).toISOString()
    }));

    req.on("data", (chunk) => {
      if (firstChunkAt === null) {
        firstChunkAt = Date.now();
        console.log(JSON.stringify({
          event: "upload-first-chunk",
          requestId,
          elapsedMs: firstChunkAt - startedAt
        }));
      }
      bytes += chunk.length;
      hash.update(chunk);
    });

    req.on("end", () => {
      const record = {
        event: "upload-complete",
        requestId,
        bytes,
        sha256: hash.digest("hex"),
        durationMs: Date.now() - startedAt
      };
      console.log(JSON.stringify(record));
      res.writeHead(200, {
        "Content-Type": "application/json",
        "Cache-Control": "no-store",
        "X-Request-ID": requestId
      });
      res.end(JSON.stringify(record) + "\n");
    });

    req.on("aborted", () => {
      console.log(JSON.stringify({
        event: "upload-aborted",
        requestId,
        bytes
      }));
    });
    return;
  }

  const match = req.url.match(/^\/download\/([0-9]+)$/);
  if (req.method === "GET" && match) {
    const mb = Math.min(Math.max(Number(match[1]) || 1, 1), 256);
    const totalBytes = mb * 1024 * 1024;
    const chunk = Buffer.alloc(64 * 1024, 0x61);
    let sent = 0;
    const startedAt = Date.now();

    res.writeHead(200, {
      "Content-Type": "application/octet-stream",
      "Content-Length": String(totalBytes),
      "Cache-Control": "no-store",
      "X-Request-ID": requestId
    });

    function pump() {
      while (sent < totalBytes) {
        const length = Math.min(chunk.length, totalBytes - sent);
        sent += length;
        const data = length === chunk.length ? chunk : chunk.subarray(0, length);
        if (!res.write(data)) {
          res.once("drain", pump);
          return;
        }
      }
      res.end(() => {
        console.log(JSON.stringify({
          event: "download-generated",
          requestId,
          bytes: sent,
          durationMs: Date.now() - startedAt
        }));
      });
    }

    res.on("close", () => {
      if (!res.writableEnded) {
        console.log(JSON.stringify({
          event: "download-client-closed",
          requestId,
          bytesGenerated: sent
        }));
      }
    });

    pump();
    return;
  }

  res.writeHead(404, { "Content-Type": "text/plain" });
  res.end("not found\n");
});

server.listen(3209, "127.0.0.1", () => {
  console.log("large-transfer lab backend listening on 127.0.0.1:3209");
});
```

The backend streams uploads, counting bytes and computing SHA-256 without buffering the entire file in memory. Downloads are emitted in 64 KiB chunks with backpressure handling when the socket buffer fills.

Run:

```bash
node /tmp/nginx-large/app.js
```

### 10.4. Creating the Nginx Configuration

Create `/tmp/nginx-large/nginx.conf`:

```nginx
worker_processes 2;
pid /tmp/nginx-large/nginx.pid;
error_log /tmp/nginx-large/error.log info;

events {
    worker_connections 512;
}

http {
    client_max_body_size 128m;
    client_body_buffer_size 128k;
    client_body_temp_path /tmp/nginx-large/client_body 1 2;
    client_body_timeout 30s;
    client_header_timeout 15s;

    proxy_temp_path /tmp/nginx-large/proxy_temp 1 2;

    proxy_connect_timeout 5s;
    proxy_send_timeout 60s;
    proxy_read_timeout 60s;
    proxy_http_version 1.1;

    log_format large_transfer
        '$time_iso8601 request_id=$request_id '
        'method=$request_method uri=$uri status=$status '
        'request_length=$request_length request_time=$request_time '
        'body_bytes_sent=$body_bytes_sent '
        'upstream_addr=$upstream_addr '
        'upstream_status=$upstream_status '
        'upstream_response_time=$upstream_response_time';

    access_log /tmp/nginx-large/access.log large_transfer;

    upstream large_backend {
        server 127.0.0.1:3209;
    }

    server {
        listen 127.0.0.1:18092;
        server_name large.lab.test;

        send_timeout 30s;

        location = /upload-buffered {
            proxy_request_buffering on;
            proxy_set_header X-Request-ID $request_id;
            add_header X-Request-ID $request_id always;
            proxy_pass http://large_backend/upload;
        }

        location = /upload-stream {
            proxy_request_buffering off;
            proxy_set_header X-Request-ID $request_id;
            add_header X-Request-ID $request_id always;
            proxy_pass http://large_backend/upload;
        }

        location /download/ {
            proxy_buffering on;
            proxy_buffer_size 16k;
            proxy_buffers 8 16k;
            proxy_busy_buffers_size 32k;
            proxy_temp_file_write_size 64k;
            proxy_max_temp_file_size 512m;

            proxy_set_header X-Request-ID $request_id;
            add_header X-Request-ID $request_id always;
            proxy_pass http://large_backend;
        }

        location /download-stream/ {
            rewrite ^/download-stream/(.*)$ /download/$1 break;
            proxy_buffering off;

            proxy_set_header X-Request-ID $request_id;
            add_header X-Request-ID $request_id always;
            proxy_pass http://large_backend;
        }

        location /static/ {
            alias /tmp/nginx-large/static/;
            sendfile on;
        }
    }
}
```

The `/upload-buffered` and `/upload-stream` locations both target backend `/upload` with opposite request buffering modes. Both download locations use the same backend `/download/MB` route with opposite response buffering modes.

### 10.5. Checking and Starting Nginx

```bash
nginx -t -c /tmp/nginx-large/nginx.conf
nginx -c /tmp/nginx-large/nginx.conf
ss -lntp | grep -E '18092|3209'
```

If a separate prefix is needed for the lab, pass `-p` pointing to the lab directory. Confirm both the Nginx listener and Node.js backend bind only to loopback.

### 10.6. Creating the Upload Payload

Create a 64 MB file:

```bash
dd if=/dev/zero of=/tmp/nginx-large/payload.bin bs=1M count=64 status=progress
sha256sum /tmp/nginx-large/payload.bin
```

Record the client-side hash to compare against the hash returned by the backend.

### 10.7. Upload with Buffering Enabled

```bash
curl --noproxy '*' -sS -D /tmp/nginx-large/upload-buffered.headers \
  -o /tmp/nginx-large/upload-buffered.json \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @/tmp/nginx-large/payload.bin \
  -w 'status=%{http_code} uploaded=%{size_upload} total=%{time_total}s\n' \
  http://127.0.0.1:18092/upload-buffered

cat /tmp/nginx-large/upload-buffered.json
```

Expect status 200, backend receiving all 64 MB, and SHA-256 matching the source file. In Node.js logs, `upload-first-chunk` typically appears after Nginx has received the full request body because `proxy_request_buffering` is on.

### 10.8. Upload with Streaming

```bash
curl --noproxy '*' -sS -D /tmp/nginx-large/upload-stream.headers \
  -o /tmp/nginx-large/upload-stream.json \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @/tmp/nginx-large/payload.bin \
  -w 'status=%{http_code} uploaded=%{size_upload} total=%{time_total}s\n' \
  http://127.0.0.1:18092/upload-stream

cat /tmp/nginx-large/upload-stream.json
```

Expect the backend to receive the first chunk earlier during the client upload. Compare duration, bytes, and SHA-256 against buffered mode.

### 10.9. Slow Upload

Throttle upload speed to 512 KiB/s:

```bash
curl --noproxy '*' --limit-rate 512k -sS \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @/tmp/nginx-large/payload.bin \
  -w 'status=%{http_code} uploaded=%{size_upload} total=%{time_total}s\n' \
  http://127.0.0.1:18092/upload-buffered
```

Repeat against `/upload-stream`. Compare when the backend receives the first chunk and the number of active upstream connections. In buffered mode, the backend is typically not held on a connection for the entire client upload.

### 10.10. Testing the Body Size Limit

Create a file exceeding the 128 MB limit, e.g., 129 MB:

```bash
dd if=/dev/zero of=/tmp/nginx-large/oversize.bin bs=1M count=129 status=progress
```

Send:

```bash
curl --noproxy '*' -i \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @/tmp/nginx-large/oversize.bin \
  http://127.0.0.1:18092/upload-buffered
```

Expect Nginx to return 413. For requests with `Content-Length`, Nginx can detect the limit breach from headers before reading the entire body. The backend should not log an `upload-complete` event for requests rejected by Nginx.

### 10.11. Large Download with Buffering Enabled

Download a 64 MB file:

```bash
curl --noproxy '*' -sS \
  -o /tmp/nginx-large/download-buffered.bin \
  -w 'status=%{http_code} downloaded=%{size_download} total=%{time_total}s\n' \
  http://127.0.0.1:18092/download/64

sha256sum /tmp/nginx-large/download-buffered.bin
```

Expect status 200, size 64 MB, and hash matching the backend-generated bytes. Watch Node.js logs: the backend may finish sending the response to Nginx before the client finishes downloading.

### 10.12. Slow Download with Buffering Enabled

```bash
curl --noproxy '*' --limit-rate 512k -sS \
  -o /dev/null \
  -w 'status=%{http_code} downloaded=%{size_download} total=%{time_total}s\n' \
  http://127.0.0.1:18092/download/64
```

The client takes longer to receive the file. With `proxy_buffering on`, Nginx can read the response quickly from the backend and store the remainder in memory/temp files. Monitor `proxy_temp_path` and backend completion time.

### 10.13. Slow Download with Buffering Disabled

```bash
curl --noproxy '*' --limit-rate 512k -sS \
  -o /dev/null \
  -w 'status=%{http_code} downloaded=%{size_download} total=%{time_total}s\n' \
  http://127.0.0.1:18092/download-stream/64
```

Compare with `/download/64`. With buffering off, client speed can exert backpressure onto the backend and prolong how long the backend holds the connection.

### 10.14. Observing Temporary Storage

While a large upload/download is running, inspect:

```bash
du -sh /tmp/nginx-large/client_body
du -sh /tmp/nginx-large/proxy_temp
df -h /tmp
df -i /tmp
```

Timing matters because Nginx may unlink/delete temporary files as soon as a request finishes. Run slow tests or larger files if you need clearer observation.

### 10.15. Testing Static Files and Range

Create a static file:

```bash
dd if=/dev/zero of=/tmp/nginx-large/static/large.bin bs=1M count=64 status=progress
```

Fetch the beginning portion of the file:

```bash
curl --noproxy '*' -H 'Range: bytes=0-1048575' \
  -D /tmp/nginx-large/range.headers \
  -o /tmp/nginx-large/range.bin \
  http://127.0.0.1:18092/static/large.bin

cat /tmp/nginx-large/range.headers
```

Expect `206 Partial Content` and `Content-Range` describing the exact byte range. Verify the range file size is 1 MiB.

### 10.16. Checking Access and Error Logs

```bash
tail -n 100 /tmp/nginx-large/access.log
tail -n 100 /tmp/nginx-large/error.log
```

Cross-reference request ID, `request_length`, `request_time`, status, and upstream response time. Do not log or share upload bodies, tokens, or sensitive data in logs.

### 10.17. Cleaning Up the Lab

Stop lab Nginx:

```bash
nginx -s quit -c /tmp/nginx-large/nginx.conf
```

Stop Node.js with Ctrl+C in the terminal running the backend. Delete `/tmp/nginx-large` only when payloads/logs are no longer needed for analysis. Never run system-wide cleanup commands on shared hosts.

## 11. Interpreting Test Results

### 11.1. Upload Buffering

| Observation | Buffering on | Buffering off |
| --- | --- | --- |
| Backend receives first chunk | After Nginx receives full body | While client is sending |
| Backend connection duration | Usually shorter for slow clients | Can approach full upload duration |
| Request temp file | Can be created | Reduces need to buffer full body |
| Retry on upstream failure | Possible before body is sent | Limited once body sending begins |
| Best suited for | Shielding backend from slow clients | Streaming uploads |

### 11.2. Download Buffering

| Observation | Buffering on | Buffering off |
| --- | --- | --- |
| Backend sends response | Nginx can read quickly and buffer | Subject to client backpressure |
| Slow client | Nginx holds buffer/temp file | Upstream may have to wait |
| Temporary response file | Can be created | Reduced/unused for this response |
| Backend connection duration | Can be shorter | Can be prolonged |
| Best suited for | Standard large downloads | Streams requiring immediate forwarding |

### 11.3. Log Variables to Track

You can log:

```nginx
log_format transfer
    'request_id=$request_id '
    'status=$status '
    'request_length=$request_length '
    'request_time=$request_time '
    'body_bytes_sent=$body_bytes_sent '
    'upstream_addr=$upstream_addr '
    'upstream_status=$upstream_status '
    'upstream_response_time=$upstream_response_time';
```

Interpretation:

- `request_length` estimates received request line, headers, and body bytes.
- `request_time` covers receiving the request and sending the response in Nginx.
- `body_bytes_sent` is the response body bytes Nginx sent to the client.
- `upstream_response_time` shows the time receiving the response from the upstream.
- `status` separates success, client aborts, and gateway errors.

Do not treat `request_time` as pure backend time. For slow downloads, `request_time` can be high simply because Nginx takes a long time sending the response to the client.

### 11.4. Verifying Integrity

The upload backend logs timestamps when receiving the request and the first chunk, and returns bytes and SHA-256. Compare the client start timestamp against the `upload-request-start` event to see when the backend began receiving the request. With buffering on, this event typically appears after the client finishes sending the body; with buffering off, it appears while the client is still uploading.

Compare hashes with:

```bash
sha256sum /tmp/nginx-large/payload.bin
```

The download lab emits repeated `0x61` bytes, so you can hash the downloaded file and compare across buffering modes. If two modes produce differing contents, check truncation, client aborts, proxy timeouts, and backend streaming logic.

### 11.5. Measuring Throughput

Approximate throughput:

```text
throughput = bytes_transferred / elapsed_seconds
```

Convert clearly between bits/s and bytes/s. `curl --limit-rate` usually uses byte units; network interface dashboards may display bits/s. Never compare two numbers in different units.

### 11.6. Evaluating Backend Occupancy

Compare Node.js's `upload-first-chunk` and `upload-complete` timestamps. For downloads, compare `download-generated` and when curl completes.

If the backend finishes early while the client is still downloading, Nginx successfully decoupled upstream speed from downstream speed in that test. If the backend finishes around the same time as the client, buffering might be off, temp files capped, or the response small enough to fit inside memory buffers.

## 12. Common Failure Scenarios

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Upload returns 413 | Body exceeds `client_max_body_size` | Effective config at every hop, request size |
| Upload returns 408 | Client sends body too slowly or pauses longer than `client_body_timeout` | Intervals between writes |
| Large upload fails when disk near full | `client_body_temp_path` out of space/inodes | `df`, `du`, permissions, error log |
| Backend gets body only after upload finishes | `proxy_request_buffering on` | Compare first-chunk timestamps |
| Backend connection held long during upload | `proxy_request_buffering off` and slow client | Upstream active connections |
| Upload cannot retry another server | Body already started sending upstream | `proxy_request_buffering` and upstream retry |
| Large download grows disk usage | `proxy_buffering on` writing temp files | `proxy_temp_path` and `proxy_max_temp_file_size` |
| Backend held open on slow client download | `proxy_buffering off` | Upstream response time and client rate |
| Download gets truncated | `send_timeout`, client abort, disk, or upstream failure | curl bytes, error log, status |
| Download returns 504 | Upstream sends no data within `proxy_read_timeout` | Backend first byte and read timeout |
| Slow-downloading client gets disconnected | `send_timeout` or network interruption | Gaps between writes |
| Temporary file cannot be created | Missing directory permissions, read-only, or SELinux/AppArmor | Ownership, mounts, audit log |
| Disk stays full after download finishes | Temp files uncleaned or other logs/temp workloads | `du`, `lsof`, cleanup behavior |
| High memory usage | Large buffers/high concurrency | Worker memory, `proxy_buffers`, active requests |
| Upload/download slow despite fast backend | Client bandwidth or buffering/temp disk bottleneck | Client rate, disk I/O, upstream timing |
| Rising 499s | Client closes connection before response completes | Client timeout, download duration |
| Rising 502s | Upstream reset or connect failure | Error log, `upstream_addr`/`status` |
| Range returns 200 instead of 206 | Backend or route lacks Range support as expected | Response headers, static vs. proxy |
| Hash mismatch | Truncation, transformation, or different test source | `Content-Length`, bytes, checksum |
| Concurrent requests overload Nginx | Connection, file descriptor, disk, or upstream capacity | Active connections, worker limits, disk wait |

### 12.1. Investigation Workflow

1. Determine whether the failure is in upload, upstream processing, or download.
2. Record body/response size and request ID.
3. Check `client_max_body_size` and timeouts at each hop.
4. Determine request/response buffering modes.
5. Check `client_body_temp_path` and `proxy_temp_path`.
6. Read access/error logs and upstream timing.
7. Check whether the client paused sending/reading.
8. Check how many bytes the backend received and when.
9. Compare hashes and `Content-Length`.
10. Measure disk, memory, CPU, and active connections.
11. Re-run at low concurrency to isolate the cause.
12. Adjust one variable at a time and re-test.

### 12.2. Observation Commands

```bash
nginx -t
nginx -T
df -h
df -i
du -sh /var/cache/nginx/client_temp
du -sh /var/cache/nginx/proxy_temp
ss -tan
tail -n 100 /var/log/nginx/access.log
tail -n 100 /var/log/nginx/error.log
```

Adjust paths to match your real configuration. `nginx -T` and logs may contain internal details; review and redact before sharing.

## 13. Tuning and Deployment Principles

### 13.1. Do Not Optimize Solely by Increasing Buffers

Larger buffers can reduce temp file writes in some workloads, yet multiply memory usage across concurrent requests. Tuning must factor in both concurrency and total memory budget.

### 13.2. Do Not Disable Buffering on Instinct

- Standard uploads: `buffering on` generally shields the backend.
- Streaming uploads: `buffering off` if the application supports chunk processing.
- Large file downloads: `buffering on` usually frees the backend sooner.
- Streaming responses: `buffering off` when immediate forwarding is needed.

Test against realistic traffic before rolling out widely.

### 13.3. Timeouts Must Match Capacity

Longer timeouts let requests live longer. Combined with slow clients and high concurrency, Nginx can accumulate open connections, buffers, and temporary files.

Combine:

- Body size limits.
- Phase-specific timeouts.
- Rate limits and connection limits.
- Temporary storage quotas.
- Backend concurrency limits.
- Monitoring and alerting.
- Client retry/resume policies.

### 13.4. Enforce Limits at Every Proxy Hop

Each proxy may have its own `client_max_body_size`, buffering, and timeouts. Maintain a policy matrix across edge, gateway, and application ingress. Edge input limits should match downstream limits so Nginx does not accept large payloads only for the backend to reject them.

### 13.5. Durable Uploads Belong to Application/Storage

Nginx temporary files are transient buffers only. Applications must:

- Authorize upload permissions.
- Validate file types and contents.
- Enforce per-user/tenant quotas.
- Persist to durable storage.
- Handle incomplete files.
- Scan for malware if required by policy.
- Never trust client-supplied filenames or `Content-Type`.

Never treat successful Nginx buffering as durable file storage.

### 13.6. Monitoring and Alerting

Track:

- 413/408/499/502/504 rates.
- Upload/download bytes and durations.
- Active connections.
- Upstream active connections.
- Request body temp usage.
- Proxy temp usage.
- Disk free space and inodes.
- Disk latency/throughput.
- Worker memory/CPU.
- Backend upload/download duration.
- Hash/integrity failures if reported by the application.

Alert before temp filesystems fill up; do not wait until Nginx starts returning 500/5xx.

## 14. Acceptance Checklist

### Large Uploads

- [ ] Bodies within limit are accepted.
- [ ] Bodies exceeding limit return 413.
- [ ] `buffering on` sends body to backend after Nginx finishes receiving.
- [ ] `buffering off` streams body while client uploads.
- [ ] Backend SHA-256 matches source file.
- [ ] Temporary paths are writable and have sufficient capacity.
- [ ] Slow clients are handled per configured timeouts.
- [ ] Client aborts do not cause the backend to retain incomplete files outside policy.

### Large Downloads

- [ ] Responses have proper status and `Content-Length`.
- [ ] Received files match expected byte count and hash.
- [ ] `buffering on` releases backend earlier for slow clients.
- [ ] `buffering off` tested for streaming endpoints.
- [ ] Proxy temp path has sufficient capacity.
- [ ] Range/resume works if required by the application.
- [ ] `send_timeout` does not disconnect legitimate clients.
- [ ] Client aborts are logged and cleaned up properly.

### Slow Clients and Concurrency

- [ ] Inter-I/O timeouts distinguished from overall request timeouts.
- [ ] Tested slow uploads and slow downloads.
- [ ] Tested concurrent transfers in staging.
- [ ] Monitored memory, disk, inodes, and file descriptors.
- [ ] Upstream not kept busy beyond capacity.
- [ ] Rate limits/connection limits appropriate.
- [ ] Error/access logs sufficient for investigation.

## 15. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| `client_body_buffer_size` limits upload size | `client_max_body_size` is the body size limit |
| Files larger than the body buffer are rejected | Nginx can spill excess to temporary files |
| `proxy_request_buffering` and `proxy_buffering` are the same | One controls request bodies, the other controls responses |
| Turning off request buffering is always better for large uploads | Backends can be tied up on connections at client speed |
| Enabling response buffering keeps the entire response in RAM | Nginx can spill excess to temporary files |
| `client_body_timeout` is total upload time | It measures the interval between body read operations |
| `proxy_read_timeout` is total response time | It measures the interval between reads from upstream |
| `send_timeout` is total download time | It measures the interval between writes to the client |
| `limit_rate` caps a user's total bandwidth | It applies per request/connection response, not as an aggregate user quota |
| Nginx temp files are durable upload storage | They are transient data only |
| Passing `nginx -t` proves large uploads work | Runtime, disk, timeouts, and backend must be tested |
| HTTP 200 means the file wasn't truncated | Bytes, `Content-Length`, and hashes must be verified |
| A slow client always triggers a timeout | If I/O continues steadily within the timeout interval, a request can run much longer |
| Raising timeouts fixes all upload failures | It can keep connections open longer and increase resource pressure |
| Range requests are always supported by proxied backends | Upstream application and actual responses must be tested |

## 16. Practice Exercises

### Exercise 1 — Distinguishing Buffers

Explain the roles of `client_body_buffer_size`, `proxy_buffer_size`, `proxy_buffers`, `proxy_request_buffering`, and `proxy_buffering`. State which directives affect uploads and which affect downloads.

### Exercise 2 — Testing 413

Nginx sets `client_max_body_size 32m`. Design tests for 16 MB, 32 MB, and 40 MB files. Predict the status and determine whether the backend receives the request.

### Exercise 3 — Upload Buffering

Using the same 64 MB file, test `proxy_request_buffering on` and `off`. Record when the backend receives the first chunk, completion time, and upstream connection duration.

### Exercise 4 — Slow Upload

Throttle the client to 256 KiB/s. Explain why `client_body_timeout 30s` does not necessarily terminate an upload lasting several minutes if data arrives steadily.

### Exercise 5 — Download Buffering

Use a 64 MB response and a client downloading at 256 KiB/s. Compare `proxy_buffering on/off` in terms of backend completion time, temporary disk usage, and connection occupancy.

### Exercise 6 — Temporary Storage

Design a capacity estimate for 30 concurrent uploads of 80 MB each plus 20 downloads of 100 MB responses. Describe how to calculate headroom and set disk/inode alerts.

### Exercise 7 — Range and Resume

Test Range requests against static files and upstream files. Verify 206, `Content-Range`, and integrity of the resumed segment.

### Exercise 8 — Timeouts

Distinguish `client_body_timeout`, `proxy_send_timeout`, `proxy_read_timeout`, and `send_timeout`. Give an example where a request times out even though total elapsed time has not exceeded the configured number.

### Exercise 9 — Client Abort

Have the client cancel a download after 5 seconds. Observe status 499 or corresponding log entry, backend connection state, and temporary file cleanup.

### Exercise 10 — Concurrency

Run concurrent uploads/downloads in staging. Monitor memory, disk I/O, file descriptors, active connections, and backend latency. Identify the first bottleneck.

### Exercise 11 — Location Design

Write two upload locations: one buffered and one streaming. Write two download locations: one buffered and one streaming. Explain which workload fits each location.

### Exercise 12 — Acceptance Plan

Create a test matrix covering size, client speed, concurrency, buffering mode, expected status, hash, temp storage, and latency. Propose go/no-go thresholds before production.

### Acceptance Criteria

- Correctly distinguish buffer types and data directions.
- Configure `client_max_body_size` and temp paths appropriately.
- Understand trade-offs of `proxy_request_buffering on/off`.
- Understand trade-offs of `proxy_buffering on/off`.
- Configure timeouts per I/O phase.
- Test slow uploads/downloads and concurrency.
- Verify size, `Content-Length`, Range, and checksums.
- Detect 413, 408, 499, 502, and 504.
- Monitor temporary storage, memory, disk I/O, and backend occupancy.
- Maintain a pre-deployment acceptance checklist.

## 17. Official References

- [NGINX Core Module](https://nginx.org/en/docs/ngx_core_module.html): `client_body_temp_path`, `client_body_buffer_size`, `client_body_timeout`, and `send_timeout`.
- [NGINX HTTP Core Module](https://nginx.org/en/docs/http/ngx_http_core_module.html): `client_max_body_size`, `client_header_timeout`, `sendfile`, and `limit_rate`.
- [NGINX HTTP Proxy Module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_request_buffering`, `proxy_buffering`, proxy buffers, temp files, and upstream timeouts.
- [NGINX HTTP Limit Rate](https://nginx.org/en/docs/http/ngx_http_core_module.html#limit_rate): `limit_rate` and `limit_rate_after`.
- [NGINX Static Content](https://nginx.org/en/docs/http/ngx_http_core_module.html#alias): `root`, `alias`, and static file serving.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): `Content-Length`, `Range`, 206, and 413 semantics.
- [curl Manual](https://curl.se/docs/manpage.html): `--limit-rate`, `--data-binary`, `--range`, and transfer metrics.
