# Impact of Large Responses on Temporary Disk and Memory in Nginx

In the **Data Streaming** chapter of the **NETWORK_PROXY_NGINX** module, Nginx does more than receive requests and forward them to a backend. When the backend returns a large response — such as a CSV report, ZIP archive, image, video, large JSON payload, or query export — Nginx must also decide **how fast to read the response, how many bytes to hold in RAM, and whether to spill part of the data temporarily to disk**.

This choice directly affects latency, throughput, worker memory, temporary disk space, and how long an upstream connection stays open. It becomes especially clear when **the backend sends fast while the client downloads slowly**. In web servers and reverse proxies using virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS, understanding this mechanism helps run file download endpoints, large APIs, caching, Server-Sent Events (SSE), WebSocket, or long-lived data streams reliably, while supporting 502/504 analysis, resource limits, and logging.

**Learning objectives:**

- Explain HTTP proxy response buffering and streaming mechanisms.
- Distinguish proxy buffer memory, response temporary files, backend application memory, and persistent caching.
- Understand the roles of `proxy_buffering`, `proxy_buffer_size`, `proxy_buffers`, `proxy_busy_buffers_size`, `proxy_temp_path`, `proxy_max_temp_file_size`, and `proxy_temp_file_write_size`.
- Recognize when large responses cause temp disk writes, when they do not, and why slow clients create **backpressure**.
- Estimate RAM/disk requirements when many responses are active concurrently, and understand the limits of estimates.
- Design configurations for large file downloads and real-time streams, test with `curl`, and observe logs, sockets, RAM, and disk.
- Distinguish response buffering issues from upload body errors, cache errors, upstream timeouts, and insufficient storage capacity.

## 1. Data Flow Through Nginx

Suppose a user downloads a 64 MiB file from an application behind Nginx:

```text
Client → HTTPS → Nginx → HTTP → Backend
                         ← 64 MiB response
Client ← HTTPS ← Nginx
```

The backend can generate data faster than the client can receive it. Nginx must reconcile two speeds:

- **Upstream speed:** how many bytes per second the backend can send to Nginx.
- **Downstream speed:** how many bytes per second Nginx can send to the client.

```mermaid
flowchart LR
    A["Backend returns large response"] --> S["Upstream socket"]
    S --> B["Nginx RAM buffers"]
    B --> C["Socket to client"]
    B -. "When buffering on & spill needed" .-> T["Temporary file on disk"]
    T -. "Read back to send" .-> C
    C --> D["Fast or slow client"]
```

**Not every large response creates a temporary file.** If the client receives fast enough for Nginx to free buffers continuously, Nginx may never need to write to disk. Spill risk rises when the upstream sends fast, the client receives slowly, the response is sufficiently large, and response buffering is enabled.

Nor should you assume Nginx must keep all 64 MiB in RAM. With buffering, Nginx uses memory regions with configured limits and may use temporary disk; if those resources reach limits, upstream reading can be throttled.

### 1.1. Impact on Reliability

A large response can cause the following observations:

| Observation | Potentially related mechanism |
|---|---|
| Worker RAM rises during multiple active downloads | Response buffers and per-connection metadata |
| Large files appear on temp disk and then vanish | Nginx spilling in-flight responses to client |
| High disk write/read I/O | Response buffering using temporary files |
| Backend finishes fast while client takes long to download | Nginx already read much data from upstream and is delivering gradually |
| Backend connection held long when client is slow | Backpressure, especially when response buffering is off |
| No temp files appear despite large downloads | Client is fast enough, buffering is off, or response took another path |
| HTTP 500/502 or filesystem log errors | Permissions, filesystem error, out of space, or another issue to inspect |

A single symptom does not prove root cause. Cross-check Nginx config, client/upstream speeds, storage systems, and logs.

## 2. Two Models: Buffering On and Off

### 2.1. `proxy_buffering on` — Read Ahead and Pacing

For HTTP `proxy_pass`, `proxy_buffering` typically defaults to **`on`**:

```nginx
location /download/ {
    proxy_pass http://127.0.0.1:9000;
    proxy_buffering on;
}
```

When buffering is on, Nginx tries to receive the response from upstream as soon as possible within buffer and I/O limits, rather than forcing the upstream to match the client's pace.

Data is placed into:

1. The buffer receiving the initial part of the response from upstream.
2. Proxy buffers serving the rest of the response.
3. Temporary files, **when needed and permitted**, if unsent data no longer fits in usable RAM regions.

Typical benefits:

- The backend gets a chance to finish sending the response early, freeing resources.
- Slow clients are served by Nginx more independently of backend speed.
- Nginx can smooth out speed mismatches between upstream and downstream.

Costs:

- Consumes RAM proportional to active requests/responses and buffer sizes.
- Can consume temporary disk capacity and I/O.
- Data may be held briefly before being passed to the client, unsuitable for event streams needing immediate flushes.

**Buffering on does not mean Nginx reads the entire response into RAM**, nor does it guarantee a temporary file is written.

### 2.2. `proxy_buffering off` — Forwarding at the Receive/Send Pace

```nginx
location /events/ {
    proxy_pass http://127.0.0.1:9000;
    proxy_buffering off;
}
```

When response buffering is disabled, Nginx forwards data from upstream to the client more synchronously with reception and transmission speeds, without attempting to read the full response ahead. Each read still uses a buffer (related to `proxy_buffer_size`); this does not mean the path **uses zero RAM**.

Possible benefits:

- Avoids temporary files caused by HTTP proxy buffering for this response.
- Reduces risk of holding many response bytes in memory.
- Useful for SSE or responses where the app needs clients to receive parts early.

Trade-offs:

- When clients are slow, Nginx can slow down reading from upstream, creating **backpressure**.
- Backend connections and resources may be held open longer.
- With many slow clients, total active upstream connections or in-flight requests can climb.

**Disabling buffering is not the best solution for every large file.** For example, a service generating reports via heavy computation may prefer finishing delivery to Nginx quickly instead of staying tied up while a slow client downloads.

### 2.3. Comparison Table

| Aspect | `proxy_buffering on` | `proxy_buffering off` |
|---|---|---|
| Reading upstream | Can read ahead of client speed | Follows the pace data is being sent |
| Response RAM | Uses configured buffers | Still uses a buffer, generally less read-ahead |
| Proxy response temp files | Can appear when spill is needed | Not used via standard buffering mechanism |
| Client receives data early | Can be affected by buffering and flush behavior | Better suited for streaming when other layers flush too |
| Backend with slow clients | Can release earlier | More prone to sustained backpressure |
| Typical fit | Downloads, large API payloads, fast backends | SSE, responses needing incremental delivery |
| Main risks | RAM, disk I/O, and temp capacity | Held backends/sockets, latency when clients stall |

Neither option guarantees optimal latency or throughput without measuring under real load.

## 3. Directives Directly Affecting RAM

### 3.1. `proxy_buffer_size`

```nginx
proxy_buffer_size 16k;
```

This directive sets the buffer size used to receive the **first part of the response** from upstream, usually containing response headers. Common defaults are **one system memory page**, typically 4 KiB or 8 KiB depending on platform.

If the backend sends headers larger than can be received, an error may appear:

```text
upstream sent too big header while reading response header from upstream
```

In that case, inspect response header sizes (especially long `Set-Cookie` headers or many cookies) and `proxy_buffer_size`. Increasing `proxy_buffers` is not a direct substitute for the buffer holding initial response headers.

### 3.2. `proxy_buffers`

```nginx
proxy_buffers 8 16k;
```

This configuration permits **8 buffers of 16 KiB each** for reading responses via HTTP proxy. The theoretical total capacity of this buffer group is:

```text
8 × 16 KiB = 128 KiB
```

Defaults are typically 8 buffers of 4 KiB or 8 KiB depending on platform. Buffers are allocated as needed during processing; do not assume every idle connection immediately allocates every buffer upfront.

### 3.3. `proxy_busy_buffers_size`

```nginx
proxy_busy_buffers_size 32k;
```

When buffering is on, this directive limits the portion of buffers that can be busy sending data to the client while Nginx keeps reading from upstream. It is a **limit on existing buffers**, **not an extra RAM pool** added on top of `proxy_buffers`.

For example, do not calculate:

```text
proxy_buffer_size + proxy_buffers + proxy_busy_buffers_size
```

as three independent memory regions. That addition **double-counts** busy buffers.

Normally `proxy_busy_buffers_size` must be set compatibly with the size and count of `proxy_buffers`; invalid configurations may be rejected by `nginx -t`.

### 3.4. Buffer Directives Table

| Directive | Example | Meaning |
|---|---|---|
| `proxy_buffering` | `on` | Enable/disable response buffering |
| `proxy_buffer_size` | `16k` | Buffer for initial response/headers |
| `proxy_buffers` | `8 16k` | Count and size of the proxy buffers pool |
| `proxy_busy_buffers_size` | `32k` | Limit on buffers busy sending to client |
| `proxy_temp_file_write_size` | `64k` | Max data written to a temporary file in one write |
| `proxy_max_temp_file_size` | `256m` | Limit on response-buffering temp file size per directive rules |
| `proxy_temp_path` | `/var/tmp/nginx-proxy 1 2` | Root directory and subdirectory hashing for temp files |

Proxy buffering directives can be placed in `http`, HTTP `server`, or `location` per the corresponding context rules in the docs. Choose explicit placement so download policies are not accidentally applied to SSE or other API endpoints.

## 4. Temporary Disk: When Does Nginx Write Responses to Files?

When buffering is on and backend receive speed exceeds client send speed, buffers can gradually fill. Nginx can use a **temporary file** to hold bytes not yet deliverable to the client.

### 4.1. `proxy_temp_path`

```nginx
http {
    proxy_temp_path /var/tmp/nginx-proxy 1 2;
}
```

Meaning:

- `/var/tmp/nginx-proxy` is the root path holding HTTP proxy temporary files.
- `1 2` are subdirectory levels used to distribute files by Nginx-generated names, not file sizes.
- The root directory and filesystem must exist, have write/read/delete permissions for worker processes, and have sufficient free space/inodes.

If unspecified, Nginx uses a default based on prefix/build; do not guess that every installation uses `/var/cache/nginx`. Inspect the actual configuration and build paths.

**Do not blindly put temp on a slow or full disk.** Temp files can be written and read throughout client downloads; this disk I/O can compete with logs, caches, container overlays, or application data.

### 4.2. `proxy_max_temp_file_size` Is Not a Download Size Limit

```nginx
proxy_max_temp_file_size 256m;
```

This directive limits the temporary file size used to buffer **one HTTP proxy response** in standard handling. A common default is `1024m`. The value:

```nginx
proxy_max_temp_file_size 0;
```

disables response buffering into temporary files under this mechanism.

Distinguish clearly:

- `256m` **does not mean** the backend cannot send a 300 MiB or 2 GiB response.
- When the temp file limit is reached, Nginx may throttle upstream reads to match client send capacity, rather than rejecting the response just because it exceeds the threshold.
- Setting `0` does not disable all RAM buffers: `proxy_buffering` can remain `on` and still use buffers.
- This limit does not apply the same way to responses **cached or stored on disk**; `proxy_cache` and `proxy_store` follow separate rules.

Therefore, do not use `proxy_max_temp_file_size` as a way to cap client payload sizes. If downloads must be restricted by product policy, enforce it at the backend or another suitable mechanism.

### 4.3. `proxy_temp_file_write_size`

```nginx
proxy_temp_file_write_size 64k;
```

This directive sets the maximum data Nginx writes to a temporary file in **a single write** under proxy buffering. It affects I/O batching, not total temp file size or maximum response RAM.

Do not force a huge value solely because download files are big. Consider buffer sizes, disk characteristics, and I/O measurements; changing it may not improve throughput when clients are bandwidth-limited.

### 4.4. Are Temporary Files Kept Forever?

Temporary files for response buffering generally have a lifecycle tied to the request; once no longer needed, Nginx closes/deletes them per its mechanism. They are not long-term storage.

However, when many clients download slowly or requests stay open long, temp file count and concurrent disk consumption can surge. If process or filesystem issues occur, check for leftover files, but **do not blindly delete files currently in use by Nginx** in production.

## 5. Large Responses Do Not Always Consume Full RAM

Suppose an HTTP proxy uses:

```nginx
proxy_buffer_size 16k;
proxy_buffers 8 16k;
proxy_busy_buffers_size 32k;
```

A **rough estimate** of buffer capacity associated with a response being buffered is:

```text
16 KiB + (8 × 16 KiB) = 144 KiB
```

If 3,000 responses are active simultaneously and each uses nearly the full configured buffers:

```text
3,000 × 144 KiB = 432,000 KiB ≈ 422 MiB
```

This is **not** an exact forecast of Nginx RSS. Why?

- Nginx allocates/manages buffers on demand; not every request is in the same state.
- Beyond proxy buffers, there is memory for connections, request headers, TLS, Nginx structs, allocators, and other modules.
- One worker can hold many connections, not all of which are buffering responses.
- A response might use a temp file, yet metadata/file descriptors and buffers still consume RAM.
- The kernel maintains page cache, socket buffers, and memory outside direct worker RSS.
- When caching, compression, filters, or other processors are enabled, resource usage is more complex.

### 5.1. Do Not Mis-Add `proxy_busy_buffers_size`

In the example above, **32 KiB busy buffers is not an additional 32 KiB allocated**. It caps the busy portion of existing buffers; adding it onto 144 KiB misinterprets the directive.

### 5.2. Response File Size Does Not Scale Linearly with Per-Request RAM

A 2 GiB file does not force Nginx to hold 2 GiB in RAM. With buffering on, Nginx can use bounded RAM buffers and temporary files. With buffering off, Nginx forwards at the receive/send pace and may keep upstream busy longer.

What matters is the **number of large requests active concurrently** and the **speed gap between upstream and client**, not merely the size of a single file.

### 5.3. Estimating Disk Pressure

For example, if 250 slow clients each temporarily use up to 256 MiB:

```text
250 × 256 MiB = 64,000 MiB ≈ 62.5 GiB
```

This is only an **extreme-assumption concurrent capacity scenario**, not a claim that Nginx pre-allocates that capacity or that every request hits the limit. In reality, temp files grow as data arrives and are deleted when requests finish or throttled upstream via backpressure.

Even so, the scenario shows why a small temp filesystem can face pressure even if each response only buffers a portion of a file.

## 6. Backpressure: How Do Slow Clients Affect the Backend?

**Backpressure** occurs when the consumer cannot absorb data as fast as the producer sends it. In the model:

```text
Fast backend → Nginx → Slow client
```

Nginx must choose between buffering data temporarily or slowing down reads from the backend.

### 6.1. When Buffering Is On

- Nginx reads upstream relatively quickly up to RAM/disk/resource limits.
- When needed, Nginx writes unsent data into temporary files.
- The backend can finish the request earlier while Nginx keeps serving the slow client.
- If temp buffers hit limits or I/O bottlenecks, upstream reads can also be throttled.

### 6.2. When Buffering Is Off

- Nginx tries to pass bytes to the client at the receive pace.
- When the client socket cannot receive quickly, Nginx slows upstream reads.
- TCP flow control can propagate pressure back to the backend.
- A data-export request can hold the backend and upstream connection open longer.

### 6.3. No Single Buffering Mode Is Optimal for Every Endpoint

| Endpoint type | Starting suggestion | What else to check |
|---|---|---|
| Large file downloads from fast backend | `proxy_buffering on` | RAM, temp path, throughput, slow clients |
| Dynamically generated backend reports | Depends on cost of holding backend request | Concurrency, generation time, temp quota |
| SSE (text/event-stream) | Usually `proxy_buffering off` | Backend flush, proxies/CDN, timeouts, compression |
| Newline-delimited JSON streaming | Usually test `off` | Client per-line parsing, latency, backend connections |
| Small JSON APIs | Default `on` usually makes sense | Header sizes, concurrent load |
| WebSocket after HTTP Upgrade | Per corresponding tunnel mechanism | `Upgrade`/`Connection`, timeouts; do not treat like a normal download body |
| gRPC streaming via `grpc_pass` | Use gRPC-specific configuration | HTTP/2, dedicated module and directives |

## 7. Distinguishing Response Buffering from Request Buffering

A common mistake is choosing the wrong directive when an application handles uploads or downloads.

| Data direction | Related directives | Example |
|---|---|---|
| **Backend → Nginx → client** | `proxy_buffering`, `proxy_buffers`, `proxy_temp_path` | ZIP downloads, large JSON |
| **Client → Nginx → backend** | `proxy_request_buffering`, `client_body_buffer_size`, `client_body_temp_path` | File uploads, POST bodies |
| **Static files served by Nginx** | `sendfile`, `aio`, `directio`, and platform file I/O mechanisms | Nginx reads files directly |
| **HTTP proxy cache** | `proxy_cache_path`, `proxy_cache`, cache keys, TTL | Storing responses for reuse |

Example:

```nginx
location /upload/ {
    proxy_request_buffering off;
    proxy_pass http://127.0.0.1:9000;
}
```

This line affects **upload request bodies**, not directly buffering of **large responses** returned by the backend. Do not use it to "fix" temp disk errors occurring during downloads.

Similarly, `client_max_body_size` caps request bodies **entering Nginx**, not download response sizes.

## 8. Response Buffering and Cache Are Two Different Mechanisms

**Response buffering temporary files** help Nginx serve a single request when the client is slow. **Proxy cache** stores responses by policy, key, and TTL to serve other requests.

```nginx
http {
    proxy_cache_path /var/cache/nginx
        levels=1:2 keys_zone=downloads:10m max_size=2g inactive=30m;

    server {
        listen 8080;

        location /public/ {
            proxy_cache downloads;
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

In this configuration, `proxy_cache_path` is where cache lives. Temporary files may be used during cache fill, yet **they must not be conflated**:

- `proxy_max_temp_file_size 0` is not a command that disables all disk writes related to proxy cache or `proxy_store`.
- `proxy_cache_path` can configure `use_temp_path=off` to write cache temp files directly in the cache filesystem per cache module rules.
- Cache has its own lifecycle, eviction, and policies; a single request's temp buffer file is normally not reused across independent requests.

**Security note:** Responses carrying cookies, tokens, or personal data must not be cached in a shared cache carelessly. Before enabling caching on authenticated APIs, examine cache keys, `Cache-Control`, `Set-Cookie`, `proxy_cache_bypass`, and `proxy_no_cache`.

## 9. Controlling Buffering Per Location or Response

### 9.1. Normal File Downloads

```nginx
location /downloads/ {
    proxy_pass http://127.0.0.1:9000;

    proxy_buffering on;
    proxy_buffer_size 16k;
    proxy_buffers 8 16k;
    proxy_busy_buffers_size 32k;

    proxy_temp_file_write_size 64k;
    proxy_max_temp_file_size 256m;
}
```

This template deliberately:

1. Allows read-ahead from upstream.
2. Uses RAM buffers with explicit sizes.
3. Permits temp files up to the configured cap for uncached/unstored responses.
4. Requires monitoring RAM, disk, and live speeds to adjust.

Do not copy these numbers as optimal for every machine. RAM, traffic, and I/O vary across environments.

### 9.2. SSE: Prioritizing Early Event Delivery

```nginx
location /events/ {
    proxy_pass http://127.0.0.1:9000;

    proxy_buffering off;
    proxy_read_timeout 1h;

    proxy_set_header Host $host;
}
```

When the backend sends `Content-Type: text/event-stream` and flushes each event, turning off proxy response buffering makes events less likely to be held back at Nginx.

However:

- The backend framework might buffer itself before flushing.
- Compression such as gzip or another CDN/proxy layer might buffer.
- TCP, TLS, and HTTP/2 still have buffering/flow control mechanisms.
- `proxy_read_timeout` is the timeout **between upstream reads**, not a cap on total response duration. If the backend stays silent longer than the timeout, the connection may close; SSE heartbeats must fit.

Measure per-event latency from backend to client rather than just checking `nginx -t`.

### 9.3. Backend Control via `X-Accel-Buffering`

An HTTP backend can emit the header:

```http
X-Accel-Buffering: no
```

When honored by Nginx, this header can disable response buffering **for that response** even if the default config has buffering on. A value of `yes` can enable buffering per the corresponding mechanism.

Note:

- `X-Accel-Buffering` is a signal sent by upstream for Nginx to decide response handling; it is not a normal response header intended for browsers.
- If `proxy_ignore_headers X-Accel-Buffering;` is configured, Nginx does not act on this header in the standard way.
- Only allow trusted backends to control behaviors affecting resources and latency; inspect live config if behavior differs from expectations.

**Do not confuse** Nginx adding an `X-Accel-Buffering` header to a response after upstream processing with the backend emitting the header to Nginx during handling.

## 10. How Does a Large Response Enter Memory and Disk?

Suppose the backend sends a 256 MiB file, the client receives slowly, and the configuration is:

```nginx
proxy_buffering on;
proxy_buffer_size 16k;
proxy_buffers 8 16k;
proxy_busy_buffers_size 32k;
proxy_temp_file_write_size 64k;
proxy_max_temp_file_size 256m;
```

Conceptual sequence of events:

1. Nginx receives response headers and begins reading the body.
2. Data enters proxy buffers that have free space.
3. The client consumes data slowly; some buffers are not yet released.
4. As pressure builds and conditions permit, Nginx writes unsent response parts to a temporary file.
5. Nginx continues sending the body from buffers or the temp file to the client.
6. If buffers/temp files or I/O speeds cannot keep up, Nginx slows upstream reads.
7. When the request finishes or is canceled, temporary data is cleaned up per the corresponding mechanism.

This sequence does not promise a response steps rigidly on a fixed schedule. Nginx coordinates multiple buffers, sockets, and files asynchronously; exact ordering depends on connection speeds, kernel, and worker state.

### 10.1. Why Are There Temp-File Warning Logs?

You may see a message such as:

```text
an upstream response is buffered to a temporary file ... while reading upstream
```

This message **does not automatically mean the request failed**. It indicates Nginx had to use a temporary file because RAM buffers were insufficient to hold unsent data under those conditions.

If it happens frequently in high volume, inspect load, temp capacity, disk throughput, and client speed profiles rather than simply enlarging buffers until the warning disappears.

### 10.2. When Temp Runs Out of Space

If the filesystem holding temporary files runs out of bytes or inodes, Nginx can log I/O errors in the error log and requests may be affected. Exact symptoms depend on how much of the response was already sent to the client and how errors are handled.

Initial checks on Linux:

```bash
df -h /var/tmp/nginx-proxy
df -i /var/tmp/nginx-proxy
du -sh /var/tmp/nginx-proxy
```

`df -h` checks filesystem space; `df -i` checks inodes; `du -sh` checks space under existing directory entries. For unlinked files still held open, `du` may not reflect all occupied disk space; combine process and filesystem inspection.

## 11. Self-Contained Lab: Observing Response Temporary Files

Lab goal: run a **fast large-file backend** and an **Nginx reverse proxy** on two loopback ports, then use a slow-downloading client to observe memory, temporary files, and response times.

Run in a Linux test environment using a single dedicated lab Nginx instance. The sample below requires no Internet or separate backend app; Nginx acts as both static HTTP backend and reverse proxy.

### 11.1. Preparing Test Data

For example, create directories and a 32 MiB file within lab scope:

```bash
mkdir -p /tmp/nginx-stream-lab/data
mkdir -p /tmp/nginx-stream-lab/logs
mkdir -p /tmp/nginx-stream-lab/proxy_temp

dd if=/dev/zero of=/tmp/nginx-stream-lab/data/large.bin bs=1M count=32
```

This is dummy data. **Do not** create large temp files on low-space production filesystems. `proxy_temp` must have permissions suitable for the Nginx worker in the runtime environment.

### 11.2. Test Nginx Configuration

Save as `/tmp/nginx-stream-lab/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-stream-lab/nginx.pid;
error_log /tmp/nginx-stream-lab/logs/error.log warn;

events {
    worker_connections 1024;
}

http {
    gzip off;

    log_format streaming
        '$remote_addr "$request" $status '
        'request_time=$request_time '
        'upstream_time=$upstream_response_time '
        'upstream_len=$upstream_response_length '
        'body_sent=$body_bytes_sent';

    access_log /tmp/nginx-stream-lab/logs/access.log streaming;

    proxy_temp_path /tmp/nginx-stream-lab/proxy_temp 1 2;

    # Simulated backend, loopback only.
    server {
        listen 127.0.0.1:19081;
        server_name backend.test;
        root /tmp/nginx-stream-lab/data;

        location = /large.bin {
            try_files $uri =404;
        }
    }

    # Simulated reverse proxy, loopback only.
    server {
        listen 127.0.0.1:18080;
        server_name localhost;

        location = /large.bin {
            proxy_pass http://127.0.0.1:19081/large.bin;

            proxy_buffering on;
            proxy_buffer_size 16k;
            proxy_buffers 8 16k;
            proxy_busy_buffers_size 32k;
            proxy_temp_file_write_size 64k;
            proxy_max_temp_file_size 256m;
        }
    }
}
```

**Conditions to run:** ports `18080`/`19081` are free, file and log paths exist, and the process has proper read/write permissions. This config uses a dedicated PID file, yet startup flags must still be checked to avoid affecting another Nginx instance.

### 11.3. Checking Configuration and Starting the Lab

```bash
nginx -t -c /tmp/nginx-stream-lab/nginx.conf -p /tmp/nginx-stream-lab/
```

`nginx -t` only tests configuration; it **does not start** the service. If successful and no lab instance is already running, start the dedicated instance in the prepared environment:

```bash
nginx -c /tmp/nginx-stream-lab/nginx.conf -p /tmp/nginx-stream-lab/
```

Do not mechanically re-run the start command if lab Nginx is already running; manage lifecycle via the exact PID/prefix and verify listeners first.

Verify backend and proxy:

```bash
curl -I http://127.0.0.1:19081/large.bin
curl -I http://127.0.0.1:18080/large.bin
```

If both return appropriate statuses, that confirms initial routing; it does not yet prove temp files were used.

### 11.4. Creating a Slow-Downloading Client

In one terminal:

```bash
curl --limit-rate 512k -o /dev/null \
    http://127.0.0.1:18080/large.bin
```

Depending on CPU/disk/network speed, buffering mechanics, and lab conditions, you **may** see temp files appear. Use another terminal to observe:

```bash
du -sh /tmp/nginx-stream-lab/proxy_temp
df -h /tmp/nginx-stream-lab/proxy_temp
tail -n 30 /tmp/nginx-stream-lab/logs/error.log
```

Do not treat `du` showing 0 at one moment as proof buffering isn't working: files may already be deleted, the response may not create enough pressure, the client may not be slow enough, or Nginx has not spilled yet. You can adjust client speed or file size **within lab scope** to test.

### 11.5. Comparing with Buffering Off

In the proxy's `location = /large.bin`, change:

```nginx
proxy_buffering on;
```

to:

```nginx
proxy_buffering off;
```

Then run `nginx -t`, reload the exact test instance, and repeat the slow download. Observe:

- Do proxy response temp files still appear?
- How do `$request_time` and `$upstream_response_time` change?
- How long does the upstream connection exist compared to when buffering is on?
- How are Nginx and backend memory/CPU affected under multiple downloads?

In the lab, backend and proxy are two HTTP servers inside one Nginx instance, so results **do not isolate backend application resources like a real system**. The lab demonstrates the mechanism and observation method; to pick production settings, test with real apps and traffic.

### 11.6. Safely Tearing Down the Lab

When finished, stop **only the test instance** using the specified PID/config/prefix parameters, then clean up paths created by the lab:

```bash
nginx -s quit -c /tmp/nginx-stream-lab/nginx.conf -p /tmp/nginx-stream-lab/
```

Remove `/tmp/nginx-stream-lab` only after confirming the instance stopped and no files remain in use. Never apply this cleanup command to production temp/cache directories.

## 12. Reading Logs to Understand Upstream and Client Timing

You can log:

```nginx
log_format timing
    '$remote_addr "$request" $status '
    'request_time=$request_time '
    'upstream_response_time=$upstream_response_time '
    'upstream_response_length=$upstream_response_length '
    'body_bytes_sent=$body_bytes_sent';
```

The `log_format` directive belongs to `http`. Key variables:

| Variable | Practical meaning |
|---|---|
| `$request_time` | Request processing time up to logging after sending the response |
| `$upstream_response_time` | Time Nginx spent receiving the response from upstream per upstream module measurement |
| `$upstream_response_length` | Data volume received from upstream for the corresponding processing |
| `$body_bytes_sent` | Body bytes sent to client, excluding HTTP headers |
| `$status` | Final HTTP status of the request |

Sample observation:

```text
request_time=35.000 upstream_response_time=0.120
```

This can suggest the backend finished quickly while Nginx served a slow client. **You cannot conclude with certainty from a single log line that a temp file was written**; check error logs/temp path and system state.

When buffering is off, upstream time can stretch closer to client speed when upstream sends under backpressure; however, it also depends on the backend, other proxies, keepalive, and how Nginx measures.

### 12.1. Do Not Treat a Single Number as Sole Proof

To draw reliable conclusions, cross-check:

1. Effective `proxy_buffering` config at the final location.
2. Whether the response had an `X-Accel-Buffering` header.
3. Actual upstream and downstream speeds.
4. Whether the error log has temp-file warnings.
5. Free space/inodes on the temp filesystem.
6. Worker RSS, sockets, and concurrent request count.
7. Cache, compression, and backend status.

## 13. Timeout Limits When Delivering Large Responses

A large response may take a long time without necessarily timing out as long as data keeps flowing steadily. Distinguish:

| Directive | Basic scope | Common misconception |
|---|---|---|
| `proxy_connect_timeout` | Time to establish upstream connection | Not total file download duration |
| `proxy_read_timeout` | Interval between two successful reads from upstream | Not total duration of entire response |
| `send_timeout` | Interval between two data write operations to client | Not total download duration limit |
| `proxy_send_timeout` | Interval between writes of request to upstream | Primarily relates to request direction |
| `client_body_timeout` | Reading request body from client | Does not solve response downloads |

For example, a backend taking a long time to generate data **without sending any bytes** can hit `proxy_read_timeout`, whether the final size is huge or tiny.

A client downloading slowly while receiving data steadily may avoid `send_timeout`. Conversely, a client that stops reading entirely can cause Nginx to close the connection due to timeout or network mechanics.

Do not reflexively raise all timeouts to huge values. First identify which segment stalled, whether the backend is flushing, and whether the client is still reading data.

## 14. Common Errors and How to Diagnose Them

| Symptom | Possibilities | Next check |
|---|---|---|
| Warning log `response buffered to a temporary file` | RAM buffers insufficient for current upstream/client speeds | Client speed, temp size, disk I/O, buffering policy |
| Temp disk full or `No space left on device` | Multiple concurrent responses, filesystem/inode limits | `df -h`, `df -i`, `du`, error log |
| Worker RSS grows sharply | Many active buffers, TLS, other modules/filters | Concurrent requests, RSS, buffer config |
| Backend busy long on slow client downloads | Backpressure and/or `proxy_buffering off` | Compare upstream time/request time, sockets |
| SSE receives events in batches | Buffering at Nginx/backend/CDN/compression | `proxy_buffering off`, backend flush, every layer |
| Large JSON slow to download despite fast backend | Slow client/network, TLS, or temp file I/O | Upstream and request times, throughput |
| `Upstream sent too big header` | Upstream headers exceed initial read buffer | `proxy_buffer_size`, headers and `Set-Cookie` |
| 502/504 during large downloads | Upstream dropped connection, timeout, network/backend error | Error log, `proxy_read_timeout`, and backend logs |
| Disabled temp files via `proxy_max_temp_file_size 0` but RAM still used | RAM buffers remain enabled; no "zero-memory mode" | `proxy_buffering`, `proxy_buffers`, active connections |
| Changing `proxy_buffering` has no effect | `X-Accel-Buffering` header or different location | `nginx -T`, upstream headers, actual routing |
| Thought response temp, actually upload | Separate request-body temp path and buffering | `client_body_temp_path`, `proxy_request_buffering` |
| Large files in cache despite `max_temp_file_size=0` | Proxy cache/store uses separate mechanisms | `proxy_cache_path`, `proxy_store`, cache headers |
| Static file downloads faster than proxied | Static file I/O/sendfile path differs from upstream proxy | Compare matching models, don't infer from file size alone |

### 14.1. Diagnosing Insufficient Disk Space

Read the error log to see which file path is affected. If it is `proxy_temp_path`:

- Check whether the filesystem is out of bytes or inodes.
- Identify the count of active large download requests and client speeds.
- Check if temp files share a volume with cache/logs/application.
- Consider moving temp to a capable filesystem, limiting load, or adjusting buffering per endpoint after measuring.
- Avoid deleting open files or blindly disabling temp mechanisms when the backend cannot tolerate slow clients.

### 14.2. Diagnosing RAM Growth

Check:

- Count of active requests with large responses.
- `proxy_buffer_size` and `proxy_buffers` values at the actual location.
- Whether buffers were raised excessively after seeing temp warnings.
- Kernel page cache, TCP sockets, TLS, and other modules.
- Whether there are many small response/chunk streams across huge connection counts.

Merely enlarging buffers to reduce disk writes can shift pressure **from disk to RAM**, raising OOM risk in containers or small hosts.

### 14.3. Diagnosing 502/504

First confirm which error log type appears:

- Did the backend close the connection mid-way?
- Could Nginx not connect to upstream?
- Did the backend send the response slowly or remain silent past `proxy_read_timeout`?
- Did filesystem/temp files report I/O errors?
- Does the backend have enough workers/connections to handle slow clients when buffering is off?

Do not infer from status 504 that buffers are missing, or from a temp-file warning that the backend is broken.

## 15. Impact of TLS, HTTP/2, and Streaming Protocols

### 15.1. TLS/HTTPS

TLS adds encryption/decryption work and per-connection memory, without changing the core principle: Nginx must reconcile upstream and client speeds. If many HTTPS connections download large files concurrently, TLS and socket resources can contribute to RAM/CPU alongside proxy buffers.

### 15.2. HTTP/2 and HTTP/3

HTTP/2 allows multiple streams over one TCP connection; HTTP/3 uses QUIC. Do not assume one client connection maps to exactly one response or one upstream request.

Flow control and multiplexing affect how data is distributed to clients. When sizing resources, inspect **concurrent active streams/responses**, not just TCP connection counts.

Specific HTTP/3 configurations also depend on Nginx version/build, QUIC/TLS, and listeners; do not use HTTP proxy buffering directives as a substitute for protocol configuration.

### 15.3. SSE, WebSocket, and gRPC Streaming

- **SSE:** continuous HTTP response; check `proxy_buffering off`, backend flushes, and heartbeats.
- **WebSocket:** after the Upgrade handshake, Nginx operates as a tunnel; requires appropriate `proxy_http_version`, `Upgrade`/`Connection` headers, and timeouts. Do not apply HTTP download temp-file reasoning to every WebSocket frame.
- **gRPC streaming:** Nginx uses `grpc_pass` and corresponding module directives; `proxy_buffering` belongs to the HTTP proxy module and does not automatically control gRPC responses like `proxy_pass`.

In all three cases, **per-chunk data latency** and **long-lived connection counts** matter more than looking only at `Content-Length`.

## 16. Exercises and Answers

### Exercise 1. Do Large Responses Always Create Temp Files?

An endpoint returns 100 MiB, `proxy_buffering on`, and the client is on a very fast LAN.

**Answer:** Not necessarily. If the client receives fast and buffers are released continuously, Nginx may not need to spill the response to a temporary file. Inspect the temp path and logs.

### Exercise 2. Calculating Reference Buffer Capacity

Given `proxy_buffer_size 16k;`, `proxy_buffers 8 16k;`, and `proxy_busy_buffers_size 32k;`. Estimate total buffer capacity when nearly fully used?

**Answer:** About `16 + 8 × 16 = 144 KiB` for those regions. Do not add 32 KiB busy because it is a cap on existing buffers. This is not exact RSS per request.

### Exercise 3. 2 GiB File, 256 MiB Max Temp

```nginx
proxy_max_temp_file_size 256m;
```

**Question:** Does Nginx always reject a 2 GiB download?

**Answer:** No. The directive limits temporary files used for buffering within its scope, not the total response `Content-Length`. Nginx can continue transferring while throttling upstream reads.

### Exercise 4. SSE Arrives Slowly in Batches

**Question:** What should be checked before increasing timeouts?

**Answer:** Check `proxy_buffering`, `X-Accel-Buffering` headers, backend flushing, compression, and intermediate proxies/CDNs. Timeouts primarily handle periods with no I/O, not forcing Nginx to flush events early.

### Exercise 5. Does Turning Buffering Off Mean Zero RAM?

**Answer:** False. Nginx still uses socket buffers and response read buffers, plus connection/TLS/module memory. `proxy_buffering off` mainly reduces read-ahead and avoids the standard temp-file response buffering mechanism.

### Exercise 6. Why Does the Backend Hold Requests Long When Clients Are Slow?

**Answer:** When response buffering is off or buffer/temp resources hit limits, Nginx may not read upstream quickly; backpressure forces the backend to hold the connection and send at the client's pace.

### Exercise 7. Are Temp-File Logs and 502 Errors Synonymous?

**Answer:** No. Warnings about buffering to temp files can appear even when requests succeed; 502 requires checking upstream connection/protocol errors or other issues in the error log.

### Exercise 8. 500 MiB Upload Causes Temp Files

**Question:** Should `proxy_max_temp_file_size` be tuned first?

**Answer:** Not if temp files appear due to **request body uploads**. Inspect `client_body_temp_path`, `client_body_buffer_size`, and `proxy_request_buffering`; that is the opposite data direction.

### Exercise 9. Why Can Enlarging Buffers Trigger OOM?

**Answer:** Potential RAM buffers grow with active response count. If each request gets a larger buffer allocation and concurrency is high, total RAM can surge significantly even as temp files drop. Measure RAM, disk, and request counts together.

### Exercise 10. Is Cache the Same as Response Temp Files?

**Answer:** No. Cache has storage and cross-request reuse policies; proxy buffering temp files serve to smooth delivery of the current response. `proxy_max_temp_file_size 0` does not automatically disable all disk writes from cache/store.

## 17. Pre-Deployment Configuration Checklist

- [ ] Identify endpoint type: file download, large JSON API, SSE, WebSocket, or gRPC.
- [ ] Know response size distributions and **concurrent large responses**, not just the largest single file.
- [ ] Test slow clients, fast clients, and disconnecting clients.
- [ ] Confirm effective `proxy_buffering` and `X-Accel-Buffering` headers.
- [ ] Explicitly set `proxy_buffer_size`, `proxy_buffers`, and understand `proxy_busy_buffers_size` is not additive memory.
- [ ] Provision temp space with adequate capacity/inodes/permissions without straining critical volumes.
- [ ] Understand `proxy_max_temp_file_size` is not a response body limit.
- [ ] Distinguish response temp from request body temp and proxy cache.
- [ ] Measure RAM/RSS, disk I/O, latency, request time, and upstream time under production-like load.
- [ ] Test oversized header errors, timeouts, disk-full conditions, and upstream disconnects.
- [ ] For SSE, verify events reach clients in real time through every proxy layer.
- [ ] For TLS/HTTP2, account for active streams/requests and auxiliary resources.
- [ ] Run `nginx -t` and reload the right instance before comparing results.
- [ ] Establish monitoring and alerts for temp space, memory, and upstream errors post-deployment.

## 18. Summary

**Large responses create resource pressure mainly when backend and client speeds diverge, especially with many concurrent slow clients.** With `proxy_buffering on`, Nginx can read ahead from the backend, hold data in RAM buffers, and spill to temporary files if needed. With `proxy_buffering off`, Nginx forwards closer to the client's pace, easing temp-file pressure but potentially keeping upstreams and backends busy longer.

Directives `proxy_buffers`, `proxy_buffer_size`, `proxy_busy_buffers_size`, `proxy_temp_path`, `proxy_max_temp_file_size`, and `proxy_temp_file_write_size` control different boundaries; **they do not replace one another**. Choose based on measurements of RAM, disk, I/O, timeouts, and concurrent request counts—not merely a single response size.

## References

- [NGINX — ngx_http_proxy_module: proxy_buffering](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_buffering)
- [NGINX — ngx_http_proxy_module: proxy_buffers](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_buffers)
- [NGINX — ngx_http_proxy_module: proxy_max_temp_file_size](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_max_temp_file_size)
- [NGINX — ngx_http_proxy_module: proxy_temp_path](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_temp_path)
- [NGINX — ngx_http_proxy_module: proxy_read_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_read_timeout)
- [NGINX — ngx_http_core_module: client_body_temp_path](https://nginx.org/en/docs/http/ngx_http_core_module.html#client_body_temp_path)
- [NGINX — ngx_http_proxy_module: proxy_cache_path](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_path)
