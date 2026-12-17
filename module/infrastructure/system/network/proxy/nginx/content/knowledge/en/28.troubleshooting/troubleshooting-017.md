# Exhausted worker_connections, Open Files, Memory, or Temporary Disk Space

## 1. Identifying Resource Exhaustion

Nginx can stop accepting new connections, return errors for some requests, close active connections, or be killed by the OS/container runtime when a resource limit is reached. Common limits include:

- **worker_connections**: maximum concurrent connections each worker process can open.
- **File descriptors (FD)**: sockets, log files, static files, temporary files, and other open resources a process is permitted to hold.
- **Memory**: memory used by workers, buffers, request pools, TLS, modules, and co-located apps inside the container.
- **Temporary storage**: disk capacity and inodes on the filesystem used to store temporary request bodies, proxied responses, or cache.

These resource groups interact yet do not substitute for each other. Raising `worker_connections` does not automatically raise file descriptor limits; raising file descriptors does not enlarge filesystems; raising memory limits does not fix inode exhaustion. Read symptoms and measure the right resource before changing configuration.

This lesson belongs to the **Troubleshooting** chapter of the **NETWORK_PROXY_NGINX** module. The module covers Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS; content extends to caching, WebSocket, gRPC, access control, rate limiting, logging, and error diagnostics in front of backends.

### Learning Objectives

After this lesson, you will be able to:

1. Explain the role and bounds of `worker_connections`.
2. Estimate connection capacity when Nginx operates as a reverse proxy.
3. Distinguish `worker_connections` from file descriptor limits.
4. Recognize `EMFILE`, `ENFILE`, `ENOSPC`, and `OOM`.
5. Inspect actual FD limits of the Nginx process rather than checking only shell `ulimit`.
6. Measure memory, disk space, inodes, and temporary file usage.
7. Investigate using Nginx logs, `stub_status`, Linux tools, Docker, and Kubernetes.
8. Safely tune Nginx configs and OS/container limits.
9. Reduce resource pressure using timeouts, keepalives, buffering, and rate limits.
10. Build a lab reproducing `worker_connections` exhaustion and verify remediation.

## 2. Understanding Nginx Connection Limits

### 2.1. What Is worker_connections?

The `worker_connections` directive sets the maximum number of concurrent connections a single worker process can open. It is declared in `events`:

~~~nginx
worker_processes auto;

events {
    worker_connections 1024;
}
~~~

If Nginx runs 4 workers with `worker_connections 1024` each, the theoretical total across workers is 4096 connection slots. This is not a guarantee that Nginx can serve 4096 concurrent client requests.

A connection slot can be:

- A client-to-Nginx connection.
- An Nginx-to-upstream backend connection.
- A connection to cache, a resolver, or another component required by the worker.

When reverse proxying, one request usually consumes at least one client connection and one upstream connection during data exchange. Therefore, you cannot multiply `worker_processes` by `worker_connections` and call the product maximum concurrent proxy clients.

### 2.2. Estimating Reverse Proxy Capacity

A rough planning estimate for HTTP reverse proxying:

\[
C_{\text{client}} \approx
\frac{W \times K - R}{F}
\]

Where:

- `W` is the number of worker processes.
- `K` is `worker_connections` per worker.
- `R` is slots reserved for listeners, upstream keepalives, health checks, and internal activity.
- `F` is average connection slots needed per active client.

For ordinary proxied requests, `F` is typically near 2 when client and upstream each use a dedicated connection. If serving only static content, `F` is close to 1. This is merely a planning model, not an exact capacity formula for every workload.

HTTP/2 multiplexes multiple streams onto one client connection, so concurrent requests no longer equal client TCP connections. WebSockets and long polling hold connections open long; upstream keepalives reuse sockets; streaming and gRPC have lifecycles distinct from short requests. Measure against your actual workload.

### 2.3. worker_connections Is Not a Requests-Per-Second Limit

`worker_connections` measures concurrent connections, not throughput or requests per second. A server can process thousands of short requests per second with few concurrent connections, or hold thousands of idle WebSocket/keepalive connections at a tiny request rate.

If RPS climbs without connection counts rising, the bottleneck likely sits in CPU, upstream latency, or bandwidth. If request rate is low yet active connections are high, inspect keepalives, WebSockets, long polling, slow uploads, or clients failing to close connections.

### 2.4. Connection Slots and File Descriptors

Each socket connection consumes one file descriptor in the process. Workers also require FDs for:

- Listening sockets.
- Access/error log files.
- Open static files.
- Temporary request body files.
- Proxy temporary files.
- Cache files or other opened files.
- Sockets connecting to upstreams.

Hence, file descriptor limits can be lower than configured `worker_connections`, preventing workers from using all declared connection slots.

Nginx provides `worker_rlimit_nofile` to set `RLIMIT_NOFILE` for worker processes:

~~~nginx
worker_rlimit_nofile 4096;

events {
    worker_connections 2048;
}
~~~

This setting cannot exceed the OS or runtime hard limit granted to the process. Verify limits granted by systemd, container runtimes, or the operating system.

### 2.5. Limits That Must Be Aligned

| Component | Limit | How to Check |
| --- | --- | --- |
| Nginx worker | `worker_connections` | `nginx -T` |
| Nginx worker process | `RLIMIT_NOFILE` | `/proc/PID/limits` |
| systemd service | `LimitNOFILE` | `systemctl show` |
| Container | `ulimit` `nofile` | `docker inspect` or `/proc/PID/limits` |
| Kernel | `fs.file-max` | `/proc/sys/fs/file-max` |
| Memory cgroup | `memory.max` / container limit | cgroup files, `docker stats`, `kubectl` |
| Filesystem | bytes and inodes | `df -h`, `df -i` |
| Kubernetes pod | `memory`/`ephemeral-storage` requests & limits | Pod spec, `kubectl describe` |

The effective limit is the smallest limit across all relevant layers. Editing one number in `nginx.conf` without verifying runtime limits may yield zero actual change.

## 3. Identifying Symptoms via Logs and Indicators

Log messages typically provide direct clues. Exact wording varies by Nginx version, OS, and modules.

| Indicator | Possible Meaning | Investigation Direction |
| --- | --- | --- |
| `worker_connections are not enough` | Worker exhausted connection slots | `worker_connections`, worker count, connection lifetimes |
| `Too many open files` | Process or system exhausted FDs | `RLIMIT_NOFILE`, `fs.file-max`, FD leaks |
| `accept4() failed (24: Too many open files)` | Unable to allocate FD for new socket | Process FD limit or system-wide file table |
| `open() failed (24: Too many open files)` | Unable to open file/socket due to `EMFILE` | Worker `RLIMIT_NOFILE` |
| `open() failed (28: No space left on device)` | Filesystem out of blocks or inodes | `df -h`, `df -i`, temp paths |
| `write() failed (28: No space left on device)` | Unable to write further data | Disk, quotas, ephemeral storage |
| `upstream timed out` | Slow backend/network; or indirect overload | Upstream latency, timeouts, saturation |
| `connect() failed (111: Connection refused)` | Upstream not listening or rejecting connections | Backend processes, ports, service discovery |
| `Worker exited` / container `OOMKilled` | Process killed due to memory shortage | Memory limits, OOM events, buffers |
| 502/503 spikes during traffic peaks | Nginx/upstream out of capacity or backend errors | Correlate connections, FDs, CPU, memory, upstream |
| Upload or proxied response fails writing temp files | Temp filesystem full or unwritable | `client_body_temp_path`, `proxy_temp_path`, permissions |

### 3.1. Distinguishing Key System Errors

- **EMFILE (Too many open files)**: a single process hit its own FD limit.
- **ENFILE (Too many open files in system)**: the kernel-wide file handle table is exhausted; multiple processes may suffer.
- **ENOSPC (No space left on device)**: filesystem ran out of data blocks or inodes, or hit a quota threshold.
- **OOM (Out of memory)**: OS or memory cgroup cannot allocate additional memory and kills processes/containers.

These failures can cascade simultaneously within one incident. For example, large uploads fill the temp disk; retried requests open extra connections; workers hold connections longer; memory and FDs climb together. Investigate via timeline and correlation rather than patching only the first error seen.

### 3.2. Why 502/503 Alone Does Not Pinpoint the Cause

Nginx can return 502 or 503 when unable to fulfill requests, yet status codes do not specify which resource ran dry. Cross-reference:

- Nginx error logs.
- Access logs with `status`, `upstream_status`, and `request_time`.
- Connection counts and FD usage.
- CPU/memory and OOM events.
- Disk space and inodes on temp paths.
- Backend health and upstream latency.

Seeing 502/503 and raising `proxy_read_timeout` can conceal an underlying capacity exhaustion issue.

## 4. Diagnosing Exhausted worker_connections

### 4.1. Inspecting Current Configuration

~~~bash
nginx -T
~~~

Locate these directives:

~~~text
worker_processes
worker_connections
worker_rlimit_nofile
keepalive_timeout
keepalive_requests
proxy_http_version
upstream keepalive
~~~

Confirm Nginx uses the exact config file and include files. Never assume active runtime settings from an unverified `nginx.conf` file.

### 4.2. Reading stub_status

If Nginx is built with `stub_status`, expose an endpoint accessible only to monitoring:

~~~nginx
server {
    listen 127.0.0.1:8081;

    location = /nginx_status {
        stub_status;
        allow 127.0.0.1;
        deny all;
    }
}
~~~

Example output:

~~~text
Active connections: 120
server accepts handled requests
 15000 15000 28000
Reading: 2 Writing: 18 Waiting: 100
~~~

Meaning:

- `Active connections`: current client connections per `stub_status` accounting.
- `accepts`: total accepted client connections.
- `handled`: total handled connections.
- `requests`: total served requests.
- `Reading`: reading request headers.
- `Writing`: writing responses to clients.
- `Waiting`: idle keepalive connections waiting for the next request.

If `accepts` exceeds `handled`, Nginx hit a resource limit while handling connections. Normally these two counters stay equal.

`stub_status` does not show upstream connections, per-worker FD counts, memory, or disk usage. Do not use `Active connections` alone to calculate remaining `worker_connections` slots. Combine logs, per-process FD counts, and OS metrics.

### 4.3. Checking the Error Log

Look for:

~~~text
worker_connections are not enough
~~~

If this appears during traffic spikes, compare worker count, `worker_connections`, and long-lived connection types. Inspect WebSockets, keepalives, long polling, slow client uploads/downloads, and upstream latency.

### 4.4. Counting Open FDs of Worker Processes

On Linux, locate worker PIDs:

~~~bash
ps -eo pid,ppid,comm,args | grep '[n]ginx: worker'
~~~

Count file descriptors for a worker:

~~~bash
ls -1 /proc/WORKER_PID/fd | wc -l
~~~

Replace `WORKER_PID` with the actual PID. Read its limits:

~~~bash
cat /proc/WORKER_PID/limits
~~~

Find the `Max open files` line. This reflects the live running process limit, far more reliable than inspecting `ulimit` in an admin shell.

Inside containers, PID namespaces can cause PIDs to differ from host PIDs. Run commands inside the right container or map host PIDs via container runtime tools.

### 4.5. Measuring FDs Across All Workers

You can use a shell loop on Linux:

~~~bash
for pid in $(pgrep -f 'nginx: worker process'); do
  printf 'pid=%s fd_count=' "$pid"
  ls -1 "/proc/$pid/fd" | wc -l
done
~~~

This command is read-only observation. Process matching patterns may vary if Nginx runs under a wrapper or custom binary name. Verify PIDs before embedding in automated scripts.

### 4.6. Checking systemd and Kernel Limits

With systemd:

~~~bash
systemctl show nginx --property=LimitNOFILE
systemctl cat nginx
~~~

Inspect system-wide limits:

~~~bash
cat /proc/sys/fs/file-max
cat /proc/sys/fs/file-nr
~~~

`file-max` is the kernel-wide file handle limit. `file-nr` shows allocated file handles, free allocated handles, and the maximum limit; on modern Linux kernels, the middle column is usually `0`. Consult your OS kernel documentation if detailed column semantics are needed.

`ulimit -n` reports only the current shell's limit. Services launched by systemd or container runtimes can receive entirely different limits.

## 5. Diagnosing File Descriptor Exhaustion

### 5.1. EMFILE: Per-Process Limit

When a worker reaches its soft FD limit, accepting sockets or opening static, log, or temp files fails. Error logs may record:

~~~text
accept4() failed (24: Too many open files)
~~~

or:

~~~text
open() ".../index.html" failed (24: Too many open files)
~~~

Inspect:

1. Open FD count per worker.
2. `Max open files` in `/proc/PID/limits`.
3. `worker_connections` and `worker_rlimit_nofile`.
4. Client/upstream sockets and open files.
5. Whether FD usage climbs steadily without dropping.
6. Modules, log rotation, or sidecar apps potentially leaking file descriptors.

### 5.2. ENFILE: System-Wide Limit

When the kernel exhausts file handles, multiple unrelated processes can hit open errors together. Inspect `file-nr` and `file-max`, and check whether other processes consume excessive FDs.

Do not blindly raise `fs.file-max`. Identify which process holds the FDs and assess kernel RAM and host limits before editing.

### 5.3. Finding Processes Using the Most FDs

You can run:

~~~bash
lsof -nP | awk 'NR > 1 { count[$2]++ } END { for (pid in count) print count[pid], pid }' | sort -nr | head
~~~

If `lsof` is absent, inspect `/proc`:

~~~bash
for d in /proc/[0-9]*; do
  pid=$(basename "$d")
  n=$(ls -1 "$d/fd" 2>/dev/null | wc -l)
  printf '%s %s\n' "$n" "$pid"
done | sort -nr | head
~~~

These commands may require root privileges to read other processes' FDs. On busy hosts, counts shift dynamically; treat results as an investigative snapshot rather than exact time-series metrics.

### 5.4. Open File Cache and FDs

`open_file_cache` caches file metadata and file descriptors for frequently accessed files. It reduces syscalls yet holds open FDs longer. When enabled, align `max`, `inactive`, and `valid` with your file counts and FD budgets.

Do not reflexively disable `open_file_cache`. First measure FD usage and confirm whether cached descriptors contribute noticeably.

## 6. Diagnosing Memory Exhaustion

### 6.1. Memory Is Not Pre-Allocated per worker_connections

`worker_connections` does not pre-allocate fixed RAM per connection slot. Actual memory usage depends on active requests, buffers, TLS, modules, caches, response/request bodies, connection lifetimes, and traffic patterns.

Common memory consumers:

- Request pools and per-request metadata.
- Client header/body buffers.
- Proxy buffers and response buffers.
- TLS session state and handshakes.
- Module internal structures.
- Cache metadata or shared memory zones.
- OS memory mappings and page cache.
- Co-located sidecars/agents inside the container or pod.

Hence, no single memory-per-connection figure fits all configs. Measure under representative load and monitor peak memory.

### 6.2. Recognizing OOM

In Docker:

~~~bash
docker stats nginx-proxy
docker inspect nginx-proxy
docker logs --tail=200 nginx-proxy
~~~

In Kubernetes:

~~~bash
kubectl describe pod POD_NAME
kubectl top pod POD_NAME --containers
kubectl logs POD_NAME -c nginx --previous
~~~

Look for `OOMKilled`, exit code `137`, restart counts, and memory pressure events. Exit code `137` indicates `SIGKILL`, which can occur for other reasons; verify container OOM status and node/kernel events before concluding OOM.

On Linux hosts, inspect kernel logs:

~~~bash
dmesg -T | grep -i -E 'oom|killed process|out of memory'
~~~

Access to `dmesg` may be restricted. Use `journalctl` or system logs if `dmesg` is unavailable.

### 6.3. Reading Memory Cgroups

On cgroup v2, common files include:

~~~text
/sys/fs/cgroup/memory.current
/sys/fs/cgroup/memory.max
/sys/fs/cgroup/memory.events
~~~

- `memory.current`: current cgroup memory usage.
- `memory.max`: hard limit; value `max` indicates no hard limit set on that cgroup.
- `memory.events`: event counters such as `low`, `high`, `max`, `oom`, and `oom_kill`.

Actual paths can differ with cgroup namespaces or nested hierarchies. Inspect mounts and process cgroup paths.

### 6.4. Checking Buffers and Caches

Inspect settings that raise memory usage:

~~~text
client_header_buffer_size
large_client_header_buffers
client_body_buffer_size
proxy_buffer_size
proxy_buffers
proxy_busy_buffers_size
ssl_session_cache
keys_zone
open_file_cache
~~~

Each serves a distinct purpose. Do not shrink buffers before verifying how much real requests/headers/responses require. Shrinking too aggressively causes new errors or increases disk I/O.

### 6.5. Distinguishing Memory Leaks from Memory Peaks

If memory rises with traffic and falls when traffic subsides, it is likely normal workload peaks. If memory climbs steadily over hours or days under flat traffic, investigate leaks, unbounded caches, lingering connections, third-party modules, and sidecars.

Measure per process and per cgroup against connection/request counts and release versions. Worker RSS includes shared mappings, so never sum raw worker RSS values to infer physical memory usage; inspect cgroup memory metrics instead.

## 7. Diagnosing Temporary Storage Exhaustion

### 7.1. When Does Nginx Write Temporary Files?

Nginx writes temporary files when buffering large requests/responses:

- Client request bodies spill to `client_body_temp_path`.
- Proxy response buffering spills upstream responses to `proxy_temp_path`.
- Proxy caching writes cached objects to `proxy_cache_path`.
- Access/error logs and co-located tools also consume filesystem space.

Related directives:

~~~nginx
http {
    client_body_temp_path /var/cache/nginx/client_temp;
    proxy_temp_path /var/cache/nginx/proxy_temp;
}
~~~

Actual paths depend on the image/package and write permissions. Inside containers, these paths may reside on the writable layer, mounted volumes, or ephemeral storage.

### 7.2. ENOSPC: Exhausted Blocks or Inodes

Two distinct conditions exist:

- Out of byte blocks: cannot write additional bytes.
- Out of inodes: free bytes remain yet no new files can be created.

Inspect:

~~~bash
df -h
df -i
~~~

Check per-directory usage:

~~~bash
du -xhd1 /var/cache/nginx 2>/dev/null | sort -h
du -xhd1 /var/log 2>/dev/null | sort -h
~~~

Substitute actual temp/cache/log paths. Do not delete active cache/temp files held open by processes just to reclaim space before understanding lifecycles and impact.

### 7.3. Checking Write Permissions

~~~bash
namei -l /var/cache/nginx/client_temp
ls -ld /var/cache/nginx /var/cache/nginx/client_temp
~~~

Workers require traverse and write permissions. If containers run non-root or with read-only root filesystems, mount writable volumes/`emptyDir`s on writable paths with proper owner/mode.

### 7.4. Kubernetes Ephemeral Storage

In Kubernetes, temp files consume container writable layers or `emptyDir` volumes. Pods get evicted if exceeding `ephemeral-storage` limits or if nodes run out of ephemeral storage.

Inspect:

~~~bash
kubectl describe pod POD_NAME
kubectl get events --sort-by=.lastTimestamp
kubectl describe node NODE_NAME
~~~

In the Pod spec, `ephemeral-storage` requests/limits can be set per container. If using `emptyDir`, inspect `sizeLimit` and backing medium. With memory-backed `emptyDir`, stored data counts toward container/pod memory usage under Kubernetes accounting; never treat it as free disk.

### 7.5. Controlled Cleanup

- Identify actual temp, cache, and log paths.
- Check which files are open or actively tracked by cache indexes.
- Rely on proper retention/rotation and cache manager cleanup.
- Provision quotas and capacity matching peak uploads/proxy buffering.
- Never wipe live temp/cache directories with wildcards.
- For caches, use purge/expire mechanisms aligned with cache keys and app workflows.

Do not manually delete open log files without knowing how processes hold descriptors; rotate and signal/reopen per service procedures.

## 8. Fixing worker_connections and File Descriptor Limits

### 8.1. Calculating Limits Before Increasing

Before editing, record worker count, `worker_connections` per worker, worker FD soft/hard limits, client/upstream connections, open log/static/temp/cache files, and long-lived connection types like WebSocket or long polling.

For example, 4 workers × 2048 `worker_connections` equals 8192 theoretical slots. If reverse proxy traffic consumes roughly two slots per active request, usable client capacity is much lower. Process FD limits, upstream capacity, memory, and kernel limits can constrain capacity earlier.

Never set `worker_connections` higher than the process FD allowance. Reserve FDs for listening sockets, logs, temp files, and other files.

### 8.2. Nginx Configuration

Illustrative baseline config to size against load:

~~~nginx
worker_processes auto;
worker_rlimit_nofile 8192;

events {
    worker_connections 4096;
}
~~~

`worker_rlimit_nofile` must sit within limits permitted by the OS/runtime. `worker_connections` must leave FD headroom for listeners, logs, and files.

`multi_accept on` lets a worker accept all pending new connections per event notification. It does not raise total connection capacity and is not optimal for every workload. Enable only after benchmarking and understanding accept distribution.

### 8.3. Raising LimitNOFILE in systemd

Create an override:

~~~ini
[Service]
LimitNOFILE=8192
~~~

Open the editor via:

~~~bash
sudo systemctl edit nginx
~~~

After saving:

~~~bash
sudo systemctl daemon-reload
sudo systemctl restart nginx
~~~

New process limits take effect when the service restarts. Afterward verify:

~~~bash
systemctl show nginx --property=LimitNOFILE
cat /proc/NGINX_WORKER_PID/limits
~~~

Substitute the new worker PID. Never assume a systemd setting took effect simply because the override file exists.

### 8.4. Adjusting Kernel Limits on ENFILE

Only after confirming system-wide file handles are exhausted and `file-max` is the constraint, consider raising:

~~~bash
sysctl fs.file-max
sudo sysctl -w fs.file-max=200000
~~~

To persist across reboots, configure the appropriate distribution sysctl file and verify with `sysctl fs.file-max`. `200000` is merely an example, not a universal recommendation.

Raising `file-max` will not fix `EMFILE` on a worker whose `RLIMIT_NOFILE` is too low. Fix the exact constrained tier.

### 8.5. Reducing Connection Pressure

Ways to cut concurrent connection usage:

- Use upstream keepalives to reuse backend connections where suitable.
- Tune `keepalive_timeout` to match client behavior and server capacity.
- Bound WebSocket/long-polling lifetimes and idle policies.
- Limit per-IP or per-key concurrency with `limit_conn` where appropriate.
- Use rate limits to curb bursts; note rate limits do not directly replace connection limits.
- Reduce upstream latency and slow backend processing so connections finish sooner.
- Isolate long upload/download traffic from short API requests.
- Offload static assets to a CDN if architecture allows.

Setting `keepalive_timeout` too low increases TCP/TLS handshakes and CPU. Tune based on traffic patterns and client behavior.

### 8.6. Verifying After Changes

1. Run `nginx -t`.
2. Confirm systemd/container FD limits.
3. Reload or restart the right service per deployment procedure.
4. Read `nginx -T` and `/proc/PID/limits`.
5. Run controlled load tests.
6. Monitor `worker_connections`, FD counts, error logs, and upstream health.
7. Confirm no elevated memory/disk pressure or backend overload occurs.

## 9. Fixing Memory Exhaustion

### 9.1. Identifying Which Process or Container Hit OOM

If only one worker restarted, check worker error logs and kernel/container events. If the whole container/pod was `OOMKilled`, check total memory across the cgroup including sidecars and helper processes.

Correlate OOM timestamps with active connections, request body and response buffers, TLS handshakes/connections, cache/shared memory zones, traffic peaks, and recent deployments.

### 9.2. Tuning Memory Limits with Evidence

If memory limits are lower than legitimate peak usage, raise requests/limits after measuring. If memory grows abnormally, hunt down leaks or oversized cache/buffer settings before bumping limits.

In Kubernetes, declare `resources`:

~~~yaml
resources:
  requests:
    memory: "256Mi"
  limits:
    memory: "512Mi"
~~~

This illustrates a small container, not default sizing for all Nginx workloads. Base requests/limits on measured load, TLS, modules, caches, and connection counts.

### 9.3. Optimizing Configuration and Workload

- Avoid raising `proxy_buffers` or client buffers needlessly.
- Set sensible request body limits.
- Size cache metadata zones appropriately.
- Monitor TLS session caches and connection reuse.
- Apply rate/concurrency limits to abuse-prone endpoints.
- Consider moving heavy sidecars/collectors out of the Nginx pod if they compete for memory.
- Investigate third-party modules and version-specific memory leaks.

Do not cut `worker_connections` just to fix OOM without calculating memory per connection/workload. Inspect buffers, caches, sidecars, and cgroup limits together.

## 10. Fixing Temporary Storage Exhaustion

### 10.1. Identifying Which Filesystem Is Full

Check filesystems hosting `client_body_temp_path`, `proxy_temp_path`, `proxy_cache_path`, and log paths:

~~~bash
df -h /var/cache/nginx
df -i /var/cache/nginx
du -xhd1 /var/cache/nginx
~~~

If temp files write to `/tmp` or a separate mount, check that exact mount. `df -h` on root `/` does not reflect every volume.

### 10.2. Provisioning Capacity and Proper Mounts

In Docker, mount volumes for temp/cache when the writable layer lacks space. Confirm workers have write access and volumes exceed peak buffering demand.

In Kubernetes, use `emptyDir` with `sizeLimit`. Snippet from a Pod spec where `volumes` and `containers` sit under `spec`:

~~~yaml
volumes:
  - name: nginx-temp
    emptyDir:
      sizeLimit: 2Gi
containers:
  - name: nginx
    volumeMounts:
      - name: nginx-temp
        mountPath: /var/cache/nginx
    resources:
      requests:
        ephemeral-storage: "1Gi"
      limits:
        ephemeral-storage: "3Gi"
~~~

This illustrates structure; if Nginx writes to multiple paths, mount each path appropriately or use a unified directory layout. `emptyDir.sizeLimit` and container `ephemeral-storage` limits have distinct semantics; monitor both.

### 10.3. Reducing Temporary Data Volume

- Cap `client_max_body_size` per endpoint.
- Avoid buffering huge responses to disk if backend/client streaming works cleanly.
- Tune cache validity and retention.
- Cap concurrent uploads.
- Upload massive files directly to object storage where fitting.
- Ensure log rotation and retention run properly.
- Watch inode usage if storing many tiny files.

Do not disable proxy buffering purely to avoid filling disks if doing so holds upstream connections open too long or breaks retries. Weigh disk, network, backend, and client timeouts together.

## 11. Operating in Docker and Kubernetes

### 11.1. Docker: Checking ulimits and Resource Usage

Inspect container configuration:

~~~bash
docker inspect nginx-proxy
~~~

Inspect live resource usage:

~~~bash
docker stats nginx-proxy
~~~

Inspect process limits inside the container:

~~~bash
docker exec nginx-proxy sh -c 'cat /proc/1/limits'
~~~

PID 1 may be an entrypoint wrapper rather than a worker. To check workers, look up worker PIDs inside the container and read `/proc/PID/limits`.

In Compose, configure `nofile` for a container:

~~~yaml
services:
  nginx:
    image: nginx:stable
    ulimits:
      nofile:
        soft: 8192
        hard: 8192
~~~

After changing `ulimits`, recreate the container so new processes inherit the updated limits. Align Nginx's `worker_rlimit_nofile` with container `ulimits`.

### 11.2. Kubernetes: Inspecting Pods and Nodes

Run:

~~~bash
kubectl describe pod POD_NAME
kubectl top pod POD_NAME --containers
kubectl get events --sort-by=.lastTimestamp
kubectl logs POD_NAME -c nginx --previous
~~~

Inspect:

- `OOMKilled` and restart counts.
- `Evicted` due to `ephemeral-storage` or node pressure.
- Container memory requests/limits.
- `ephemeral-storage` requests/limits.
- `emptyDir` `sizeLimit` and mount paths.
- Node filesystem/inode pressure.
- Nginx worker logs and rendered configs.

The Kubernetes Pod API has no standard `ulimit nofile` field applying universally across container runtimes. File descriptor limits usually inherit from the node/container runtime or process startup config. Verify `/proc/PID/limits` inside the container; if changes are needed, coordinate with node/runtime settings and cluster security policies rather than assuming adding a `resources` field suffices.

### 11.3. Never Expose Status Endpoints Publicly

`stub_status` and metrics endpoints expose internal state. Expose them only on monitoring networks or restrict with `allow`/`deny`, authentication, and network policies. Never publish admin endpoints directly to the internet.

## 12. Designing Capacity Dashboards and Alerts

### 12.1. Metrics to Monitor

| Group | Metric / Source | Purpose |
| --- | --- | --- |
| Nginx connections | `active`, `reading`, `writing`, `waiting` from `stub_status`/exporter | Track connection trends |
| Nginx counters | `accepts`, `handled`, `requests` | Spot dropped accepts and traffic |
| File descriptors | Per-worker FD count / `Max open files` | Track process FD limits |
| Kernel FDs | `file-nr` / `file-max` | Spot system-wide FD pressure |
| Memory | RSS, cgroup `memory.current`, `memory.events` | Detect peaks and OOMs |
| Temporary storage | Filesystem bytes, inodes, volume usage | Detect `ENOSPC` |
| Containers | Restarts, `OOMKilled`, CPU/memory | Tie incidents to runtime |
| Upstreams | Response time, failure rate, active connections | Detect backends holding connections long |

`stub_status` does not report FDs, memory, or temp disk usage. Use node exporter, cAdvisor, container metrics, or equivalent agents for these signals.

### 12.2. Calculating Utilization Percentages

For FDs:

\[
FD\ utilization =
\frac{FD_{\text{open}}}{FD_{\text{soft limit}}} \times 100\%
\]

For disk:

\[
Disk\ utilization =
\frac{Bytes_{\text{used}}}{Bytes_{\text{available}} + Bytes_{\text{used}}} \times 100\%
\]

For memory cgroups:

\[
Memory\ utilization =
\frac{memory.current}{memory.max} \times 100\%
\]

If `memory.max` is `max` or uncapped, do not apply this formula literally. Use the real capacity baseline/limit for calculations.

For `worker_connections`, collect per-worker metrics if your exporter supports them. Never divide `stub_status` active connections by `worker_connections` assuming exact utilization: `stub_status` omits upstream sockets and per-worker distribution.

### 12.3. Setting Thresholds from Baselines and Headroom

Starting observation points, not mandatory universal thresholds:

- Warning when FD usage sustains above 70–80% of soft limit.
- Critical when FD usage nears soft limit or `EMFILE` appears.
- Warning when temp filesystems pass 75–80% or inodes drop fast.
- Critical when `ENOSPC` occurs or volumes approach full.
- Memory alerts based on working set vs. memory limit paired with `memory.events`/OOM.
- Connection capacity alerts based on real utilization, rejected connections, and error logs.

Pick thresholds factoring in bursts, growth rate, scaling lead time, and service criticality. Every alert should link to a runbook and owner.

### 12.4. Pairing Capacity with User Impact

Do not page merely because one gauge looks high if users are unaffected. Correlate:

- Connection/FD saturation with failed accepts or request errors.
- Disk pressure with temp file write errors and upload failures.
- Memory pressure with latency, restarts, or `OOMKilled`.
- Upstream latency with connection lifetimes and worker utilization.

The goal is catching pressure early enough to preserve headroom without noisy alerts during healthy peak load.

## 13. Hands-On: Reproducing worker_connections Exhaustion with Docker

This lab spins up an Nginx container with 1 worker and 32 connection slots. A Python script opens many TCP sockets and sends incomplete request headers so connections stay open concurrently. Once the worker hits its cap, Nginx logs `worker_connections are not enough` and stops accepting new connections until slots free up.

### 13.1. Creating the Directory

~~~bash
mkdir nginx-resource-lab
cd nginx-resource-lab
~~~

### 13.2. Creating nginx.conf

~~~nginx
worker_processes 1;
worker_rlimit_nofile 128;
pid /tmp/nginx.pid;
error_log stderr notice;

events {
    worker_connections 32;
}

http {
    access_log /dev/stdout;

    server {
        listen 8080;
        server_name _;

        location = /nginx_status {
            stub_status;
        }

        location = /healthz {
            default_type text/plain;
            return 200 "ok\n";
        }

        location / {
            default_type text/plain;
            return 200 "resource lab\n";
        }
    }
}
~~~

### 13.3. Creating compose.yaml

~~~yaml
services:
  nginx:
    image: nginx:stable
    container_name: nginx-resource-lab
    ports:
      - "127.0.0.1:18080:8080"
    volumes:
      - "./nginx.conf:/etc/nginx/nginx.conf:ro"
    ulimits:
      nofile:
        soft: 128
        hard: 128
~~~

`worker_connections` is set to 32 to create an easily observable low ceiling. `nofile` 128 is set higher so the lab hits connection slots before FDs.

### 13.4. Starting and Verifying

~~~bash
docker compose config
docker compose up -d
docker compose ps
docker compose exec nginx nginx -t
curl -i http://127.0.0.1:18080/healthz
curl -i http://127.0.0.1:18080/nginx_status
~~~

Record baseline status and inspect logs:

~~~bash
docker logs --tail=50 nginx-resource-lab
~~~

### 13.5. Creating a Script to Hold Many Connections

Create `hold_connections.py`:

~~~python
import socket
import time

HOST = "127.0.0.1"
PORT = 18080
COUNT = 80
HOLD_SECONDS = 15

sockets = []

for index in range(COUNT):
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(3)

    try:
        sock.connect((HOST, PORT))
        sock.sendall(
            b"GET / HTTP/1.1\r\n"
            b"Host: localhost\r\n"
            b"X-Hold: "
        )
        sockets.append(sock)
    except OSError as error:
        print("connection", index, "failed:", error)
        sock.close()

print("opened sockets:", len(sockets))
print("holding connections for", HOLD_SECONDS, "seconds")
time.sleep(HOLD_SECONDS)

for sock in sockets:
    sock.close()

print("closed all sockets")
~~~

The script sends a partial request header and keeps sockets open. Nginx holds connections in the header-reading state until clients finish or time out. Run on the host terminal:

~~~bash
python3 hold_connections.py
~~~

On Windows you can run:

~~~powershell
py -3 hold_connections.py
~~~

While running, the worker hits 32 connection slots. Some `connect()` calls may still succeed in the kernel TCP backlog before Nginx calls `accept`; client socket counts do not equal connections accepted by Nginx. Check status and error logs after a few sockets release or after the script ends.

### 13.6. Observing and Confirming

In another terminal:

~~~bash
docker logs --tail=100 nginx-resource-lab
~~~

Look for `worker_connections are not enough`. Sending an extra status request while the worker is saturated can stall or fail because it also needs a connection slot. Wait for the script to close sockets, then test:

~~~bash
curl -i http://127.0.0.1:18080/nginx_status
curl -i http://127.0.0.1:18080/healthz
~~~

Read `Active connections` and compare against normal levels. Numbers drop once clients close sockets.

### 13.7. Raising Capacity Safely

Edit `nginx.conf`:

~~~nginx
worker_processes 1;
worker_rlimit_nofile 128;
pid /tmp/nginx.pid;
error_log stderr notice;

events {
    worker_connections 128;
}
~~~

Validate and reload:

~~~bash
docker compose exec nginx nginx -t
docker compose exec nginx nginx -s reload
~~~

Re-run the script. With 80 sockets and FD limit 128, Nginx has additional slots to accept them, though exact capacity still depends on FD overhead and runtime. Inspect error logs, `stub_status`, and process FD counts to verify.

### 13.8. Experimenting with a Lower FD Limit

To observe the difference between `worker_connections` and file descriptor limits, run a separate lab experiment:

- Keep `worker_connections` at 128.
- Lower `worker_rlimit_nofile` and Compose `ulimits.nofile` to a lower value such as `48`.
- Recreate the container so the new runtime limit applies.
- Re-run the script and inspect logs.

The worker can hit `EMFILE` before exhausting all 128 connection slots because FDs are also required for listeners, logs, and other files. `48` is illustrative and may need tuning depending on the image/runtime for Nginx to start.

Never apply such low limits in production. The goal is observing the two independent layers of limits.

### 13.9. Cleanup

~~~bash
docker compose down
~~~

Stop any running scripts and delete the lab directory only after confirming no active containers reference lab config files.

## 14. Resource Exhaustion Troubleshooting Checklist

### Connections and FDs

1. Verify actual `worker_connections` and `worker_processes` via `nginx -T`.
2. Search error logs for `worker_connections are not enough`.
3. Read open FD counts and `Max open files` for every worker.
4. Check `worker_rlimit_nofile` and systemd/container `ulimit`.
5. Check `file-nr`/`file-max` if suspecting `ENFILE`.
6. Separate client connections from upstream connections.
7. Identify WebSockets, keepalives, long polling, or slow requests holding connections.
8. Raise limits only after calculating capacity and checking backend capacity.

### Memory

9. Check `OOMKilled`, exit codes, restarts, and kernel events.
10. Measure cgroup memory usage against limits.
11. Correlate memory with connection counts, buffers, caches, and traffic.
12. Inspect sidecars and helper processes inside the same pod/container.
13. Hunt down leaks or unbounded caches before raising memory limits.

### Temporary Storage

14. Identify `client_body_temp_path`, `proxy_temp_path`, and cache paths.
15. Run `df -h` and `df -i` on the exact filesystems.
16. Check volume quotas, ephemeral storage, and write permissions.
17. Locate large temp files or broken retention policies.
18. Never arbitrarily delete open files in use.

### Post-Fix

19. Run `nginx -t` and reload/recreate the right service.
20. Verify `/proc/PID/limits` and runtime configuration after changes.
21. Load-test connections under control.
22. Monitor error logs, FDs, memory, disk, and upstreams.
23. Confirm request errors dropped and adequate headroom remains.
24. Document capacity baselines and runbooks for early detection next time.

## 15. Self-Check Questions

**Question 1.** What does `worker_connections` limit?

**Question 2.** Why is `worker_processes` multiplied by `worker_connections` not the maximum concurrent proxy clients?

**Question 3.** Which connections does a reverse-proxied request typically hold?

**Question 4.** Why does HTTP/2 multiplexing make connection counts differ from request concurrency?

**Question 5.** Is `worker_connections` an RPS limit?

**Question 6.** What is `worker_rlimit_nofile` used for?

**Question 7.** How do `EMFILE` and `ENFILE` differ?

**Question 8.** Exhaustion of which filesystem resources can cause `ENOSPC`?

**Question 9.** Why might `ulimit -n` in your shell not match Nginx's actual limit?

**Question 10.** Which metrics does `stub_status` provide?

**Question 11.** Why are `stub_status` active connections insufficient to calculate `worker_connections` utilization accurately?

**Question 12.** What does `upstream_status` help isolate when Nginx returns 502/503?

**Question 13.** Why does a high `worker_connections` setting not mean memory is pre-allocated?

**Question 14.** Are `OOMKilled` and exit code 137 always synonymous?

**Question 15.** Which cgroup v2 files help inspect memory usage and OOM events?

**Question 16.** What purposes do `client_body_temp_path` and `proxy_temp_path` serve?

**Question 17.** Why must you run `df -i` alongside `df -h`?

**Question 18.** Why does raising `client_body_buffer_size` not solve disk-full errors?

**Question 19.** Which command checks systemd's `LimitNOFILE`?

**Question 20.** Why must container `ulimits` and `worker_rlimit_nofile` align?

**Question 21.** Does Kubernetes have a standard per-Pod `ulimit nofile` field?

**Question 22.** When should you consider increasing `fs.file-max`?

**Question 23.** Why can setting `keepalive_timeout` too low backfire?

**Question 24.** Which metrics belong on a capacity dashboard?

**Question 25.** Why must you test after raising `worker_connections`?

### Reference Answers

1. Maximum concurrent connections each worker process can open.
2. Because reverse proxying also uses upstream sockets, FD limits, and other resources.
3. Client-to-Nginx and Nginx-to-upstream.
4. Multiple HTTP/2 streams share a single TCP connection.
5. No; it caps concurrent connections.
6. Sets `RLIMIT_NOFILE` for worker processes within OS-permitted bounds.
7. `EMFILE` is per-process FD exhaustion; `ENFILE` is system-wide file handle exhaustion.
8. Exhausted blocks, inodes, or quotas.
9. Service managers/container runtimes can grant different `RLIMIT`s than interactive shells.
10. Active connections, accepts, handled, requests, reading, writing, and waiting.
11. `stub_status` does not report upstream sockets or per-worker FD distribution.
12. Separates whether the upstream returned a status vs. Nginx generating an error pre-proxy.
13. Memory grows dynamically with workload, buffers, requests, TLS, caches, and modules.
14. No; 137 is `SIGKILL` and requires checking OOM status and kernel/runtime events.
15. `memory.current`, `memory.max`, and `memory.events`.
16. Storing temporary request bodies and proxied responses.
17. A filesystem can have free bytes left yet zero free inodes.
18. Buffers do not add filesystem disk space.
19. `systemctl show nginx --property=LimitNOFILE`.
20. Workers cannot exceed container/process hard limits.
21. Not directly in the standard Pod API; verify runtime/node/process limits.
22. Only after confirming kernel-wide file handle table exhaustion.
23. It increases reconnects and TLS handshakes, adding CPU/network overhead.
24. Connections, FD usage, `file-max`, memory, disk/inodes, OOM/restarts, and upstream latency.
25. To verify real capacity and catch new bottlenecks in FDs, memory, disk, or backends.

## 16. References

- [Nginx Core Module — worker_connections](https://nginx.org/en/docs/ngx_core_module.html#worker_connections) — per-worker connection limits.
- [Nginx Core Module — worker_rlimit_nofile](https://nginx.org/en/docs/ngx_core_module.html#worker_rlimit_nofile) — per-worker file descriptor limits.
- [Nginx HTTP stub_status module](https://nginx.org/en/docs/http/ngx_http_stub_status_module.html) — connection counters and client states.
- [Nginx HTTP Core Module](https://nginx.org/en/docs/http/ngx_http_core_module.html) — request body buffers, timeouts, and temporary paths.
- [Nginx Proxy Module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html) — request/response buffering and proxy temporary files.
- [Linux proc filesystem](https://docs.kernel.org/filesystems/proc.html) — process details and limits under `/proc`.
- [Linux kernel sysctl — fs.file-max](https://docs.kernel.org/admin-guide/sysctl/fs.html) — system-wide file handle limits.
- [systemd.resource-control](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html) — `LimitNOFILE` and process restrictions.
- [Docker Compose services — ulimits](https://docs.docker.com/reference/compose-file/services/#ulimits) — configuring container process limits.
- [Kubernetes resource management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — memory and ephemeral storage requests/limits.

**Conclusion:** When Nginx exhausts resources, pinpoint the exact constrained tier: worker connection slots, per-process or kernel file descriptors, cgroup memory, or filesystem bytes/inodes. Use error logs, `stub_status`, `/proc`, runtime metrics, and filesystem tools to measure before making changes. Limit increases must align across systemd/container runtimes and backend capacity; afterward, load-test and monitor headroom to avoid shifting bottlenecks onto another resource.
