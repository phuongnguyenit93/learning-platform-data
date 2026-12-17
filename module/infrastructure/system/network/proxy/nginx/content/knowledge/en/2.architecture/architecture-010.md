# Impact of Blocking Operations and Slow Filesystems on Workers

## 1. Learning Objectives and Context

Nginx is known for its **event-driven** architecture: a small number of workers can manage very many concurrent connections. However, that advantage depends on one critical condition: **workers must return quickly to the event loop**. A slow system call, synchronous code path, or sluggish filesystem operation can stall a worker on one task while unrelated connections wait.

This lesson sits in the **Architecture** section of the `NETWORK_PROXY_NGINX` module. Across hands-on labs, Nginx serves static files and acts as a reverse proxy in front of backends using `server`, `location`, `upstream`, TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, and logging. Those features create diverse data paths: some mainly wait on network events, while others touch the OS page cache or filesystem.

After this lesson, learners will be able to:

- Explain why **a single blocking operation inside a worker** can increase latency across many unrelated connections.
- Distinguish a **slowly responding backend** from a **worker blocked by synchronous work**.
- Identify where disk I/O arises: static files, temporary request/response bodies, proxy cache, and logs.
- Analyze the limits of `sendfile`, page cache, `open_file_cache`, and AIO/thread pool options.
- Design tests and observation steps to pinpoint bottlenecks and select appropriate mitigations.

## 2. Workers and Nginx's Event Loop

### 2.1. Why Can One Worker Manage Many Connections?

Normally Nginx runs one **master process** managing **worker processes**. Workers accept and handle connections, execute HTTP phases, apply proxy rules, and perform I/O. On Linux, workers commonly use an event notification mechanism such as `epoll`; on other OSes they may use `kqueue` or a matching mechanism.

Core idea:

1. The worker registers interest in events, such as sockets ready to read or write.
2. The worker processes ready work until it cannot proceed immediately.
3. For unready network I/O, the worker registers/waits for events and **returns control to the event loop**.
4. When the OS signals the next event, the worker resumes the work it can advance.

~~~text
                            ┌───────────────────────┐
 Client A ── socket ───────>│                       │─────> Backend A
 Client B ── socket ───────>│   Nginx worker        │─────> Backend B
 Client C ── socket ───────>│   event loop          │
                            │   events / timers     │
                            └───────────────────────┘
                                      │
                                      └── static files, logs, cache, temp files
~~~

With asynchronous/non-blocking network sockets, a backend that has not responded yet **does not necessarily** stall the worker waiting on that backend. The worker keeps serving other connections. That is Nginx's strength as a reverse proxy.

Yet the event loop does not automatically make **every** piece of code or **every I/O call** non-blocking.

### 2.2. What Does Blocking Mean?

A **blocking** operation forces the current execution thread to wait for completion before moving on. In a single-threaded worker running an event loop, if one call takes 200 ms, that worker cannot handle other events during those 200 ms.

Possible causes include:

- File read/write calls waiting on storage hardware or the filesystem to return data.
- File open, metadata lookup, file locking, or network-filesystem operations hanging.
- Extension modules making slow synchronous calls, such as blocking SDK/service calls or burning excessive CPU inside a request handler.
- Compression, content processing, regex evaluation, or embedded scripting consuming abnormal CPU time before returning to the event loop.
- Log writes or temporary file writes hitting an unresponsive storage backend.

Distinguish **blocking I/O**, **CPU-bound work**, and **non-blocking network waits**. All three can slow down requests, yet they affect workers differently and require different fixes.

### 2.3. Comparing Two Timelines

**Case A: Slow backend while proxy uses non-blocking network I/O.**

~~~text
Time →            0 ms        20 ms                  300 ms

Client A          API request ----------------------- receives response
Worker            sends upstream ── handles B/C/D ── handles A
Backend A         receives request .................. returns result
Client B/C/D                      served while A waits
~~~

Waiting on the upstream is mostly tracked via connection state and timers, rather than the worker sitting idle for all 300 ms. Request A still consumes resources like sockets, buffers, and state inside Nginx.

**Case B: A synchronous file read blocks for 300 ms.**

~~~text
Time →            0 ms        20 ms                  300 ms

Client A          file request ────────────────────── receives data chunk
Worker            open/read file [     BLOCKED     ] ── processes queued events
Client B          API request ....... waiting ......... begins processing
Client C          sends data ........ waiting ......... resumes processing
~~~

In Case B, many pending events inside that worker suffer even though they have nothing to do with Client A's file. Other workers may continue normally, causing unpredictable latency spikes or affecting only a subset of connections.

## 3. How Does a Slow Filesystem Stall a Worker?

### 3.1. Static Files and the Page Cache

Suppose Nginx serves `/assets/video.mp4`. Two common situations occur:

- **Warm page cache:** file pages already reside in OS RAM, so reads finish rapidly.
- **Cold page cache:** the OS must fetch data from SSD/HDD, network storage, or virtualized storage. Reads can take significant time and system calls wait.

`sendfile on;` reduces data copies between kernel and user space when transmitting files. This is a valuable optimization, yet **it does not guarantee the send call always returns immediately**. If pages must be read from disk on a page-cache miss, the filesystem layer can still trigger an I/O wait.

Key principle: **non-blocking sockets ≠ non-blocking file I/O**. On many platforms, "file descriptor readiness" does not predict whether reading a regular file will stall on a disk miss.

### 3.2. Metadata, File Opens, and Network Filesystems

Reading file contents is not the only costly operation. A worker may need to:

- Check file existence, permissions, and modification times.
- Open file descriptors, resolve paths, and traverse symlinks.
- Look up inodes, directory entries, or file metadata.
- Read certificates, auxiliary config, or module-referenced files at request time, depending on design.

Even for small files, remote filesystems like NFS or network-attached storage can make `open`/`stat` or reads slow due to network latency, disconnects, locks, or storage server load.

**Not all listed operations always run directly on the event loop thread in every configuration.** Verify exact code paths and versions. However, whenever a synchronous operation executes inside the worker, blocking can occur.

### 3.3. Request Bodies and Temporary Files

When Nginx receives large uploads with buffering enabled, the body is not always kept solely in RAM. Part or all of the body can spill to temporary files once buffers fill.

Example:

~~~nginx
location /upload/ {
    client_body_buffer_size 64k;
    proxy_request_buffering on;
    proxy_pass http://upload_backend;
}
~~~

- `client_body_buffer_size` sets the initial memory buffer for request bodies where applicable.
- `proxy_request_buffering on` directs Nginx to read and buffer the request body before forwarding to the backend.
- Large bodies can write temporary files under `client_body_temp_path`, depending on configuration and payload size.

This isolates slow client upload speeds from backends, at the cost of disk write pressure and temp space limits. Switching to `proxy_request_buffering off` enables streaming bodies to the backend in some scenarios, while changing retry behavior, backpressure, and how backends receive data; do not disable it just to avoid temp files without weighing those side effects.

### 3.4. Response Buffering and Proxy Cache

For backend responses, `proxy_buffering on` lets Nginx read data and buffer it while slower clients consume it. If a response exceeds RAM buffers and config allows, Nginx can spill portions to **proxy temporary files**.

With `proxy_cache`, Nginx also reads/writes cache objects on disk. A cache hit is not guaranteed to be "RAM-only": metadata/keys live in shared memory, while response bodies typically reside on configured disk storage. A cold cache hit can still incur disk reads.

~~~text
Client ──request──> Nginx ───────────> Upstream
                       │                  │
                       │<──── response ───┘
                       ├── RAM buffers
                       ├── proxy temp file (if threshold exceeded)
                       └── proxy cache file (if cache enabled and eligible)
~~~

Different storage paths can compete for the same IOPS or bandwidth. A wave of large uploads, cache-miss storms, or response spills can slow down static-file serving too.

### 3.5. Logging, Additional Processing, and TLS

`access_log` and `error_log` normally write to files. On busy filesystems, log writes can add latency. Buffered/flushed logging reduces write frequency at the expense of delayed log visibility and potential loss of unflushed entries on a crash.

TLS handshakes, compression, or content-processing modules can consume substantial CPU. While not file I/O, holding the worker in synchronous work still prevents the event loop from advancing smoothly.

With WebSocket and gRPC, long-lived connections and multiplexed streams make **event loop jitter** more noticeable: delayed event handling can disrupt heartbeats, stream frames, or timeouts. WebSocket/gRPC do not cause blocking file I/O themselves; trouble arises when they **share workers** with blocking tasks.

## 4. System-Level Consequences

### 4.1. Head-of-Line Blocking Inside a Worker

A file-serving request can keep a worker busy, delaying events for unrelated sockets. This is **head-of-line blocking in the event scheduler**, distinct from HTTP/1.1 protocol head-of-line blocking on a single connection.

Suppose a worker handles hundreds of connections and a filesystem call stalls for 250 ms. If events arrive at 400 events/sec, roughly **100 new events pile up waiting** (`400 × 0.25 = 100`). This only illustrates backlog accumulation, **not** an exact prediction of failed requests or final latency: OS scheduling, worker distribution, and actual I/O change the result.

Typical effects:

- **Rising tail latency:** p95/p99 can degrade sharply even when mean latency barely moves.
- **Spurious timeouts:** network links and backends are alive, yet read/write events or timers fire late.
- **Cross-traffic unfairness:** lightweight requests wait behind requests touching slow disks.
- **Reduced effective throughput** when blocking calls recur frequently.
- **Queue buildup** across layers: socket buffers, accept queues, thread pools, request buffers, and backends.

### 4.2. Why Raising `worker_connections` Does Not Fix It

`worker_connections` caps how many connections a worker manages under given conditions. Raising that cap does not make synchronous code return faster. If a worker blocks for 250 ms, allowing more open connections simply leaves more connections stalled simultaneously.

Increasing `worker_processes` can reduce blast radius in some cases because other workers stay free. However, all workers can still contend on the same underlying disk, and if blocking I/O hits every worker, the root problem remains.

### 4.3. Why a Slow Backend Does Not Inherently Block a Worker

With standard `proxy_pass`, Nginx uses non-blocking socket I/O. A backend taking 800 ms **can** give that request an ~800 ms response time while the worker keeps serving other connections during the wait.

Conversely, a third-party module making a synchronous call to a backend or reading a file over NFS inside the worker can stall the event loop. Therefore, high `$upstream_response_time` alone does not mean the worker is blocked; inspect static endpoint latency, CPU, disk, and worker activity as well.

## 5. Mitigation Mechanisms and Their Limits

| Mechanism | Where It Helps | What It Does Not Solve |
|---|---|---|
| `sendfile` | Reduces copies when sending files on supported platforms | Does not prevent waiting on page-cache misses or slow filesystems |
| OS page cache | Keeps frequently read data in RAM | Does not fix cold caches, oversized working sets, or hung storage |
| `open_file_cache` | Caches file descriptors, metadata, and lookup results per policy | Does not cache full file contents or cure slow disk reads |
| `aio threads` | Offloads **Nginx-supported file I/O operations** to a thread pool so the event loop does not wait directly | Does not automatically move all logging, temp files, or custom synchronous modules to threads |
| Native AIO / `aio on` | Enables OS-level asynchronous file I/O per platform and config | Does not apply to every I/O path; on Linux has alignment and `directio` constraints |
| `proxy_buffering` | Decouples upstream read rate from slow client receive rates | Large responses can increase temp file and disk pressure |
| `proxy_request_buffering` | Decouples client upload speed from backend reads | Large uploads can write temp files |
| Faster / separated storage | Reduces I/O latency and contention | Does not fix CPU-blocking code or synchronous module logic |
| More workers | Spreads events across more processes | Does not eliminate per-worker blocking or add unlimited disk IOPS |

### 5.1. `open_file_cache`: Lookup Optimization, Not Content Caching

Example:

~~~nginx
http {
    open_file_cache max=10000 inactive=30s;
    open_file_cache_valid 60s;
    open_file_cache_min_uses 2;
    open_file_cache_errors on;

    server {
        listen 8080;
        root /srv/www;

        location /assets/ {
            try_files $uri =404;
        }
    }
}
~~~

This reduces repeated file open/lookup calls when conditions fit. Understand its lifetime and validity window: if files are updated or deleted, cached metadata can cause observed behavior to lag behind live disk changes.

Crucially, `open_file_cache` **does not keep the bytes of `/assets/large.iso` in RAM**. Actual read throughput still relies on the page cache, storage hardware, and access patterns.

### 5.2. `sendfile` and `aio threads`

When serving large static files encounters blocking reads, evaluate Nginx's **threaded AIO**. This requires Nginx compiled with thread support (typically check `--with-threads` in `nginx -V`), and behavior depends on platform and version.

Standalone learning example:

~~~nginx
# Main context: outside events/http/server.
thread_pool file_pool threads=16 max_queue=1024;

events {
    worker_connections 2048;
}

http {
    server {
        listen 8080;
        server_name files.example.test;

        location /files/ {
            root /srv/www;
            sendfile on;
            aio threads=file_pool;
        }
    }
}
~~~

For URI `/files/archive.tar`, `root` above maps to `/srv/www/files/archive.tar`. This illustrates the relationship among `location`, physical file path, and file-sending path.

- `thread_pool file_pool threads=16 max_queue=1024;` declares 16 worker threads with a queue limit of 1,024 waiting tasks. Numbers are illustrative; optimal values depend on disk, CPU, and workload.
- `aio threads=file_pool;` tells Nginx to offload **supported** file I/O operations to that pool.
- The worker can continue handling other events while a thread handles eligible work; on completion, control returns to the worker's processing path.
- A thread pool creates no extra physical disk bandwidth. If storage is too slow, queues grow and can hit `max_queue`; monitor errors, latency, and queue depth rather than raising thread counts indefinitely.

**Compatibility note:** never assume every Nginx build or package supports `aio threads`. Run `nginx -V` to verify build flags, `nginx -t` to validate syntax, and benchmark on your target platform. Offloading file I/O is not a cure-all for blocking code in custom modules or applications.

### 5.3. `aio on` and `directio` Are Not `aio threads`

Nginx also offers AIO tied to native OS capabilities. On Linux, native file AIO imposes requirements around `directio` and buffer alignment; when combined with `sendfile`, the chosen I/O path depends on `directio` thresholds and Nginx version.

Do not assume:

- Turning on `aio on` makes every read/write, including `access_log`, asynchronous.
- Enabling `directio` always speeds things up: bypassing the page cache can slow down repeated reads of hot files.
- Enabling `sendfile`, `aio threads`, and `directio` simultaneously always yields peak performance.

Sound practice is **selecting mechanisms for your file access pattern, platform, and build**, then comparing measurements under realistic load.

## 6. Investigating a Real-World Scenario

Suppose Nginx serves two routes:

- `/assets/` serves images and videos from network-attached storage.
- `/api/` proxies to a healthy internal HTTP backend.

Users notice `/api/ping` occasionally takes up to 400 ms, even though calling the backend directly responds in 5 ms. The spikes coincide with heavy large-file downloads from `/assets/`.

**Hypothesis A:** storage reads block inside one or more workers, delaying API event handling.

**Hypothesis B:** shared network/storage saturates while workers keep up with events; delay occurs elsewhere.

**Hypothesis C:** CPU contention from compression/TLS or a module delays API requests.

Gather measurements to distinguish these hypotheses instead of jumping from correlation to conclusion.

### 6.1. Logging to Separate Proxy vs. Upstream Delays

Example log config inside `http`:

~~~nginx
log_format perf
    '$remote_addr [$time_local] "$request" '
    'status=$status rt=$request_time '
    'uct=$upstream_connect_time urt=$upstream_response_time '
    'bytes=$body_bytes_sent';

access_log /var/log/nginx/access.log perf;
~~~

Key variables explained:

- `$request_time`: total request time recorded by Nginx, from reading the first request bytes until logging upon completion.
- `$upstream_connect_time`: time spent establishing the upstream connection on proxied requests.
- `$upstream_response_time`: time recorded receiving the response from the upstream; across retries, multiple segments may appear.
- For static responses not hitting an upstream, `$upstream_*` fields appear as `-`; this is normal.

If `request_time` is high while `upstream_response_time` is low, inspect remaining phases: client upload speed, client response-read speed, static files, buffering, or internal proxy work. **The gap alone does not prove worker blocking**: the two metrics measure different spans.

### 6.2. Inspecting Build Flags and Active Config

~~~bash
nginx -v
nginx -V 2>&1
nginx -t
~~~

Confirm available modules and thread AIO support. When viewing full config via `nginx -T`, handle sensitive data in outputs carefully.

Inspect directives capable of generating disk I/O:

- `root`/`alias`, `try_files`, `sendfile`, `aio`, `directio`.
- `client_body_buffer_size`, `client_body_temp_path`, `proxy_request_buffering`.
- `proxy_buffering`, `proxy_buffers`, `proxy_temp_path`, `proxy_cache_path`.
- `access_log`, `error_log`, and actual storage mount paths.

If cache, temp files, and logs share a mount on the same device, they can contend on I/O even when triggered by separate `location`s.

### 6.3. Measuring at the OS Level

On Linux, use appropriate tools if installed:

~~~bash
# Observe CPU, runnable queue, and system-wide I/O activity.
vmstat 1

# Check block device latency, wait time, and utilization.
iostat -xz 1

# Inspect per-process I/O where tools and permissions allow.
pidstat -d 1
~~~

Fields such as `await`, `aqu-sz`, and `%util` in `iostat` depend on tool version and device architecture; never apply a single magic threshold across SSDs, RAID arrays, and virtual disks. For NFS, object storage gateways, or network filesystems, inspect mount and storage-server metrics too: local block disk stats may miss remote storage bottlenecks.

Profilers, tracers, or syscall summaries can reveal exactly where workers spend time, though attaching live tools adds overhead and requires proper authorization and environment suitability.

### 6.4. Designing Verification Tests

1. Generate steady `/api/ping` traffic and record p50/p95/p99, request rate, errors, and timeouts.
2. Add representative static-file download load; observe whether API latency shifts.
3. Compare **first reads** against **subsequent reads** for page-cache effects, without assuming subsequent reads stay warm forever.
4. Capture CPU, disk, network, remote filesystem, and backend metrics concurrently.
5. Change one variable at a time in staging—such as faster storage, moving temp/cache off contended disks, or enabling thread AIO where supported—and re-measure under identical load.
6. Test failure modes: sudden disk latency spikes, backend timeouts, heavy concurrent uploads, and stalled logging paths.

**Never drop kernel page caches or inject disk faults on production hosts just to test.** Use staging environments or safe non-destructive workloads instead.

### 6.5. Quick Inference Matrix

| Observation | Possible Indication | Next Action |
|---|---|---|
| API slows during cold file loads; direct backend remains fast | File I/O/metadata impacting worker scheduling or host resources | Compare workers, syscall timings, and storage metrics; test thread pool on eligible paths |
| `$upstream_response_time` rises alongside backend CPU | Backend itself or a backend dependency is slow | Profile backend, DB, queues, and timeouts; do not blame Nginx alone |
| Large uploads spike disk writes and slow `/api/` | Request body buffering or temp files contending on storage | Check request temp path, buffer size, and streaming policy |
| Disk cache hits remain slow | Cached objects reading from slow storage or cold page cache | Inspect device latency, cache vs. working set size, and storage placement |
| High worker CPU while disk is idle | Synchronous computation, compression, regex, or CPU-heavy module | Profile CPU, review modules/config/traffic, limit per-request work |
| Everything slows down—both static and proxy | Host-level CPU, network, disk, or scheduler contention across workers | Inspect host-wide metrics, not just request logs |
| Thread pool enabled yet latency stays poor | Path not offloaded, queue saturated, or storage still bottlenecked | Verify code path, queue limits, build flags, disk metrics, and before/after benchmarks |

## 7. Design Principles to Keep Workers Unblocked

### 7.1. Keep Event Handling Short and Predictable

CPU-heavy tasks, unpredictable file reads, or synchronous calls inside modules risk stalling workers before the event loop advances. For custom extensions, verify APIs use asynchronous patterns and keep blocking calls out of handlers.

### 7.2. Isolate I/O Classes and Bound Load

- Place caches, temp files, and logs on capable storage with headroom; separate them when contention is observed.
- Enforce body size limits, timeouts, `limit_req`, or `limit_conn` to protect system capacity where justified.
- Configure buffering intentionally. Streaming uploads avoids temp writes at the expense of holding backend connections longer; response buffering frees backends from slow clients while potentially writing temp files.
- For high-throughput large file delivery, consider a CDN or dedicated object/media tier to reduce cold file reads on primary Nginx instances.
- Avoid tuning worker counts, thread pools, or buffers by guesswork. Every setting carries RAM, CPU, queue, or I/O trade-offs.

### 7.3. Combine Logging with Underlying Resource Diagnostics

Monitor both **request latency** and **underlying resource latency**. Seeing HTTP 200 is insufficient proof of system health. Separate p99 of static endpoints, p99 of proxied endpoints, backend times, disk latency, CPU usage, and error rates. For TLS/WebSocket/gRPC, track connection and timeout metrics to catch micro-stalls missed by simple HTTP health checks.

## 8. Hands-On Exercises and Self-Check Questions

### Exercise 1: Timeline Analysis

One Nginx worker receives events for three requests:

- A: forwarded to backend, backend takes 600 ms.
- B: serves a file; synchronous filesystem call stalls 180 ms.
- C: simple API request, backend replies in 3 ms.

**Question:** How do A and B differ in their effect on the worker's ability to serve C?

**Hint:** With non-blocking upstream I/O, A waits on the backend while the worker stays free to serve C. If B genuinely stalls the worker inside a 180 ms syscall, C's events wait until B returns control. C's actual delay also depends on event arrival order and which worker owns each connection.

### Exercise 2: Choosing a Static-File Mitigation

A server serves 1–2 GB files from storage with fluctuating latency. Operations proposes: enabling `open_file_cache`, enabling `sendfile`, testing `aio threads`, or multiplying `worker_connections` by 10.

**Question:** What problem does each option address, and which option does not directly address slow file-read waits?

**Hint:** `open_file_cache` optimizes metadata/FD lookups, `sendfile` reduces copies, `aio threads` can offload supported file I/O; `worker_connections` never speeds up blocking syscalls. Benchmark across cold-cache, warm-cache, and thread-pool queue behavior.

### Exercise 3: Distinguishing Buffering Effects

After enabling proxy buffering, the backend finishes requests faster, yet disk writes rise and Nginx p99 degrades on very large responses.

**Question:** What might be happening, and which directives should you check?

**Hint:** Responses may be spilling from RAM buffers to temp files. Check `proxy_buffering`, `proxy_buffers` sizing, temp file limits/paths, client download speeds, and disk health; do not disable buffering globally without considering backpressure.

### Exercise 4: Avoiding False Metric Conclusions

Logs show `request_time=0.500` and `upstream_response_time=0.490` for an API request, while `/assets/` simultaneously experiences slow reads.

**Question:** Is there sufficient evidence to conclude the worker was disk-blocked for 490 ms?

**Hint:** No. `upstream_response_time` reflects upstream duration as measured by Nginx; check other endpoints, direct backend latency, and filesystem metrics. Concurrent anomalies do not automatically prove causation.

## 9. Key Takeaways

1. **An Nginx worker handles many connections because most network I/O is event-driven.** That efficiency relies on handlers running fast and returning to the event loop.
2. **Standard filesystems can block synchronously** when data/metadata is cold or storage slows down; `sendfile` does not eliminate page-cache miss delays.
3. **Temporary files, proxy caches, and logs** are disk I/O sources beyond static files. Inspect the full data path before blaming either backend or proxy.
4. **A slow backend and a blocked worker** are distinct scenarios even when both produce slow requests; measure upstream latency alongside proxy and OS metrics.
5. **Threaded AIO, caches, and storage tuning** have specific applicability bounds. Verify Nginx version/build flags, run `nginx -t`, benchmark under realistic load, and watch p95/p99, disk latency, and queues before deploying.

Configuration snippets in this lesson illustrate mechanisms on a compatible Nginx build. Production deployments require adding TLS/HTTPS protection, access restrictions, directory permissions, and logging suited to your operating environment.
