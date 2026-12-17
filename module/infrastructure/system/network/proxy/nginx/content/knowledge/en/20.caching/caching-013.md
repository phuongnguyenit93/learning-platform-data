# Managing Disk Capacity, Inactive Time, and Cache File Lifecycles

## 1. Why Does a Cache Need Lifecycle Management?

In the **Caching** chapter of the **NETWORK_PROXY_NGINX** module, learners practice configuring Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS. The module scope extends to caching, WebSocket, gRPC, access control, rate limiting, logging, and pre-backend troubleshooting.

After enabling `proxy_cache`, Nginx writes responses to the filesystem for reuse. Without managing capacity and lifecycles, the cache can fill the disk, exhaust inodes, accumulate rarely used files, or cause restarts to take too long loading metadata.

Three commonly confused concepts:

- **Freshness/TTL** determines whether a cached response is still considered fresh and eligible to be returned directly.
- **`inactive`** determines how long an entry can go unaccessed before being evicted, even if its TTL has not expired.
- **`max_size` and `min_free`** control the cache manager cleaning up the cache when cache size grows too large or the filesystem has too little free space.

A cache file whose TTL has expired is not necessarily deleted immediately. It may remain on disk in a stale state to be revalidated or replaced upon a new request. Conversely, an entry that is still fresh can still be deleted if it goes unaccessed long enough or the cache manager needs to free space.

After this lesson, you will be able to:

1. Explain the structure of cache paths, cache files, and shared memory zones.
2. Distinguish TTL, `inactive`, `max_size`, and `min_free`.
3. Describe the roles of the cache manager and cache loader.
4. Configure `levels`, `use_temp_path`, `manager_*`, and `loader_*`.
5. Estimate capacity, entry counts, inodes, and metadata memory zones.
6. Observe cache files, disk usage, free space, and cache status.
7. Plan safe cache cleanup, restarts, and cache path changes.
8. Practice capacity limiting and testing inactive behavior with two independent cache zones.

## 2. Where Is a Cache Entry Stored?

### 2.1. Cache path and cache zone

Nginx proxy cache has two storage components:

- **Cache files on disk:** store cached responses.
- **Shared memory zone:** stores keys and metadata so workers can look up cache entries.

Declare `proxy_cache_path` in the `http` context:

```nginx
http {
    proxy_cache_path /var/cache/nginx/catalog
        levels=1:2
        keys_zone=CATALOG:50m
        max_size=5g
        inactive=30m
        use_temp_path=off;
}
```

`proxy_cache_path` is not placed in `server` or `location`. The cache zone is activated inside a location via:

```nginx
location /catalog/ {
    proxy_pass http://catalog_backend;
    proxy_cache CATALOG;
}
```

One cache zone is bound to one cache path. Multiple zones can be declared for workloads with different capacity, inactive, or cache path policies. Zone names must match between `keys_zone` and `proxy_cache`.

### 2.2. How does Nginx name cache files?

The cache filename is generated from the MD5 hash of the cache key. With configuration:

```nginx
proxy_cache_key "$scheme|$host|$request_uri";
```

Nginx hashes the key string and uses that hash to locate the cache file. Nginx does not build a directory tree based on URIs or client-sent filenames.

The `levels` parameter splits the hash into subdirectory levels:

```nginx
proxy_cache_path /var/cache/nginx/cache
    levels=1:2
    keys_zone=MYCACHE:20m;
```

An illustrative structure:

```text
/var/cache/nginx/cache/
└── c/
    └── 29/
        └── b7f54b2df7773722d382f4809d65029c
```

`levels=1:2` creates one subdirectory level taking one hash character and a next level taking two characters. Up to three levels can be used; each level has a depth of one or two characters. Splitting directories avoids placing too many files inside a single directory.

Do not try to find cache entries by guessing filenames from URIs. Use cache keys, logs, and capacity tools for operations.

### 2.3. keys_zone does not hold entire responses

For example, `keys_zone=CATALOG:50m` allocates 50 MB of shared memory for the zone's metadata/keys. Response contents still reside on disk.

Nginx documentation cites an approximate benchmark of around 8,000 cache keys per MB of shared memory zone in open source builds; actual figures vary by version, metadata structure, and usage. Do not treat this figure as a capacity guarantee. Monitor entry counts and memory usage as workload grows.

| Component | Storage Location | What Does It Contain? |
| --- | --- | --- |
| Cached response | Filesystem | Cached response headers and body |
| Cache key/index metadata | Shared memory zone | Key, status, and lookup metadata |
| Temporary file | Cache path or proxy temp path | Response currently being written before completion |
| Logs | Access/error log | Cache statuses and operational errors |

## 3. Lifecycle of a Cache File

### 3.1. From first request to cache HIT

A simplified lifecycle:

```mermaid
flowchart TD
    A["Client request"] --> B["Compute cache key"]
    B --> C{"Cache entry exists and fresh?"}
    C -->|Yes| D["Return HIT response"]
    C -->|No| E["Send request to upstream"]
    E --> F{"Response eligible for caching?"}
    F -->|No| G["Return response, do not store"]
    F -->|Yes| H["Write temporary cache file"]
    H --> I["Finish and rename into cache path"]
    I --> J["Update metadata in keys_zone"]
    J --> K["Next request can HIT"]
```

Nginx writes the response to a temporary file first, then renames the file to the final cache location. Renaming on the same filesystem is generally cheaper than copying files. Hence, Nginx documentation recommends placing the cache path and temporary file directory on the same filesystem when using a separate temporary path.

### 3.2. When an entry's TTL expires

TTL is the freshness duration. When an entry expires:

1. The cache file may still remain on disk.
2. The next request treats the entry as stale.
3. Nginx can fetch a new response from upstream.
4. If `proxy_cache_revalidate` is enabled and validators exist, Nginx can send a conditional request.
5. If upstream returns `304 Not Modified`, Nginx can continue using the stored body and update freshness.
6. If upstream returns new content and the response is cache-eligible, the entry updates.

Example:

```nginx
location /catalog/ {
    proxy_pass http://catalog_backend;
    proxy_cache CATALOG;
    proxy_cache_valid 200 5m;
    proxy_cache_revalidate on;
}
```

`proxy_cache_valid 200 5m` governs freshness of 200 responses when no active expiration policy comes from upstream. `proxy_cache_revalidate on` allows revalidating expired entries via `If-Modified-Since` or `If-None-Match` when suitable validators exist.

### 3.3. An expired cache file does not mean the file was deleted

Distinguish three states:

| State | Meaning | May still be on disk? |
| --- | --- | --- |
| Fresh | Within usability lifetime | Yes |
| Stale/expired | Freshness expired, needs fetch or revalidation | Yes |
| Evicted/deleted | Removed by cache manager or cleanup process | No |

If stale responses are allowed under error or update conditions, Nginx can keep returning the old copy per policy:

```nginx
proxy_cache_use_stale error timeout updating
    http_500 http_502 http_503 http_504;
```

Stale is a strategy for serving old data under specified conditions; it does not guarantee stale files remain on disk indefinitely. The cache manager can still delete entries due to `inactive`, `max_size`, or `min_free`.

## 4. inactive: Evicting Rarely Accessed Entries

### 4.1. inactive measures unaccessed duration

`inactive` is a parameter of `proxy_cache_path`:

```nginx
proxy_cache_path /var/cache/nginx/cache
    keys_zone=MYCACHE:20m
    inactive=30m;
```

If cached data is not accessed within the `inactive` duration, the entry is removed from cache **regardless of whether the response is fresh or stale**. The default is 10 minutes if `inactive` is omitted.

Example:

- A response has a 24-hour TTL.
- `inactive=30m`.
- Nobody accesses the entry for 30 minutes.
- The cache manager can delete the entry even though the response is still fresh per TTL.

If an entry is accessed frequently, it can remain on disk longer than its TTL. In that case, requests after the TTL still have to revalidate or fetch new content before being returned as a fresh HIT.

### 4.2. inactive is neither TTL nor max age

| Configuration | Question Answered |
| --- | --- |
| `proxy_cache_valid 200 10m` | How long is a 200 response considered fresh? |
| `inactive=30m` | How long without access before an entry is removed from cache? |
| `max_size=5g` | What total cache size limit does the cache manager try to enforce? |
| `min_free=1g` | How much minimum free space must the filesystem retain? |

Do not set a short `inactive` just to simulate a TTL. If the goal is rapid content expiration, set an appropriate TTL via `proxy_cache_valid` or upstream cache headers. If the goal is cleaning up rarely used entries, tune `inactive`.

### 4.3. Choosing inactive by workload

| Content Type | Access Characteristics | Considerations |
| --- | --- | --- |
| Public catalog | Many repeat requests, possibly seasonal | `inactive` matching expected access cycle |
| Popular downloads | May be downloaded repeatedly in a short window | Retain entry long enough to serve follow-up accesses |
| Rarely used API | Many keys called only once | Choose short inactive or consider `proxy_cache_min_uses` |
| Daily reports | May only be viewed during one time window | Inactive must cover the gap between views |
| Session/user content | Should not share cache if identity-dependent | Dedicated cache design or do not cache |

No single inactive value fits all systems. Measure the interval between accesses to the same key, working set size, and backend re-fetch cost.

### 4.4. proxy_cache_min_uses reduces single-use entries

`proxy_cache_min_uses` sets the minimum number of requests before a response is cached:

```nginx
location /reports/ {
    proxy_pass http://report_backend;
    proxy_cache MYCACHE;
    proxy_cache_min_uses 3;
    proxy_cache_valid 200 10m;
}
```

With this setting, responses are cached only after the key has been requested the specified number of times. Initial requests still go upstream. This directive can reduce cache pollution when many URLs are called only once, at the expense of extra backend processing before the entry is created.

## 5. max_size and min_free: Managing Disk Capacity

### 5.1. max_size is a target limit for cache

Example:

```nginx
proxy_cache_path /var/cache/nginx/catalog
    keys_zone=CATALOG:50m
    max_size=5g
    inactive=30m;
```

`max_size=5g` sets the cache size threshold monitored by the cache manager. When cache exceeds the threshold, the cache manager evicts least recently used (LRU) data across processing cycles.

Do not treat `max_size` as a synchronous, exact-byte hard quota. The cache manager runs periodically in the background; usage can exceed the threshold temporarily before cleanup cycles finish. Leave headroom for temporary files, in-flight writes, logs, app data, and other workloads on the filesystem.

### 5.2. min_free preserves free space for the filesystem

`min_free` sets the minimum amount of free space to retain on the cache filesystem. Example:

```nginx
proxy_cache_path /var/cache/nginx/catalog
    keys_zone=CATALOG:50m
    max_size=5g
    min_free=2g
    inactive=30m;
```

The two parameters differ:

- `max_size=5g`: target cap for cached data.
- `min_free=2g`: requires the filesystem to keep at least 2 GB free; when free space drops below the threshold, the cache manager performs LRU eviction.

`min_free` has been supported since Nginx 1.19.1. Verify your version before using it; older builds will fail configuration checks if they do not recognize this parameter.

Do not set `min_free` larger than the volume's realistic availability. If a filesystem has 10 GB total while another app needs 7 GB, setting `min_free=5g` can cause the cache to be continuously wiped.

### 5.3. LRU eviction

When cache size must be reduced or free space restored, the cache manager evicts data in least-recently-used order. This is eviction by access recency, not shortest remaining TTL.

An entry with a long TTL can still be deleted if rarely accessed. An entry nearing TTL expiration yet frequently accessed can be kept until revalidation or space reclamation is required.

Therefore, cache hit ratios depend on freshness, working set, and disk capacity alike. If the cache is too small for the active key set, entries get evicted and re-fetched repeatedly, causing churn.

### 5.4. Cache capacity and inodes

A filesystem has two resources to monitor:

- **Byte capacity:** total size of cache files.
- **Inodes:** number of files/directories that can be created.

A cache containing millions of small files can exhaust inodes even when `df -h` shows many GBs free. Check both:

```bash
df -h /var/cache/nginx
df -i /var/cache/nginx
du -sh /var/cache/nginx
```

`du` shows space used by the directory tree; `df` shows filesystem status; `df -i` shows remaining inodes. Account for both cache files and temporary files, not just shared memory zone metrics.

## 6. Cache Manager and Cache Loader

### 6.1. Cache manager cleans data in the background

Nginx spawns a cache manager process to monitor `max_size` and `min_free`. When cache exceeds limits or the filesystem runs low on free space, the manager deletes LRU entries in batches.

Parameters controlling cleanup cadence:

| Parameter | Default | Meaning |
| --- | ---: | --- |
| `manager_files` | 100 | Maximum items deleted in one cycle |
| `manager_threshold` | 200 ms | Maximum duration of one cycle |
| `manager_sleep` | 50 ms | Pause duration between cycles |

Example:

```nginx
proxy_cache_path /var/cache/nginx/cache
    keys_zone=MYCACHE:50m
    max_size=10g
    manager_files=200
    manager_threshold=200ms
    manager_sleep=50ms;
```

Increasing `manager_files` can clean faster during cache spikes, but can also increase I/O and filesystem activity. Setting it too low can leave the cache above `max_size` longer. Tune only after observing write rates, I/O latency, and actual cleanup speed.

The `manager_files`, `manager_threshold`, and `manager_sleep` parameters appeared in Nginx 1.11.5.

### 6.2. Cache loader loads metadata after restart

Cache files can persist on disk across Nginx restarts if the cache path and filesystem are preserved. At startup, Nginx needs to load metadata of existing cache files into the shared memory zone for lookups.

The cache loader starts roughly one minute after Nginx starts and loads in batches. Parameters:

| Parameter | Default | Meaning |
| --- | ---: | --- |
| `loader_files` | 100 | Maximum items loaded in one cycle |
| `loader_threshold` | 200 ms | Maximum duration of one cycle |
| `loader_sleep` | 50 ms | Pause duration between cycles |

Example:

```nginx
proxy_cache_path /var/cache/nginx/cache
    keys_zone=MYCACHE:50m
    max_size=10g
    loader_files=200
    loader_threshold=200ms
    loader_sleep=50ms;
```

The loader restores metadata from existing cache files; it does not call upstream to regenerate responses. Large caches with millions of files can take time for the loader to scan and load. Do not judge post-restart cache health solely from the first few seconds; monitor logs and cache statuses during startup.

The `loader_files`, `loader_threshold`, and `loader_sleep` parameters also appeared in Nginx 1.11.5.

### 6.3. Do not confuse cache manager with cache loader

| Process | Job | When Useful |
| --- | --- | --- |
| Cache manager | Evicts inactive/LRU entries to meet capacity and free-space targets | Cache exceeds thresholds or disk space must be freed |
| Cache loader | Reads existing cache files and populates metadata into zone | After Nginx restarts |

The manager handles eviction; the loader restores the index. Both run in bounded cycles to avoid monopolizing resources in a single pass.

## 7. Temporary Files and Filesystems

### 7.1. Nginx writes responses via temporary files

When upstream returns a cacheable response, Nginx can write the response to a temporary file and rename it into the cache path upon completion. The temporary directory is governed by `use_temp_path` and `proxy_temp_path`.

By default `use_temp_path` is `on`, using `proxy_temp_path` for the location. When set to `off`, temporary files are written directly inside the cache directory:

```nginx
proxy_cache_path /var/cache/nginx/cache
    levels=1:2
    keys_zone=MYCACHE:20m
    use_temp_path=off;
```

If the temporary path and cache path reside on two different filesystems, Nginx must copy the data across instead of doing a cheap same-filesystem rename. For large responses, copying increases I/O and required temporary capacity.

### 7.2. Choosing the cache filesystem

When designing cache storage, consider:

- Place cache on a volume with suitable capacity and IOPS.
- Do not let cache fill the filesystem holding the OS, logs, or databases.
- Reserve space for temporary files and in-flight writes.
- Monitor inodes, not just bytes.
- Use persistent mounts if cache should survive restarts/redeploys.
- In containers, declare explicit volume/cache mounts and worker permissions.
- If cache is regenerable data, assess the impact when volumes are wiped or nodes replaced.

Cache is a regenerable copy from upstream, yet losing cache can trigger a sudden backend load spike. When clearing large caches, consider warm-up or rate limiting to avoid subsequent cache stampedes.

### 7.3. Cache directory permissions

Workers/cache manager must have access to the cache directory and parent directories. For worker `www-data`:

```bash
sudo install -d -o www-data -g www-data -m 0750 /var/cache/nginx/cache
```

Do not use `chmod -R 777`. If the cache directory reports `Permission denied`, check owner/group/mode, ACLs, SELinux/AppArmor, systemd sandboxing, and container mounts.

## 8. Estimating Capacity and Cardinality

### 8.1. Estimating the working set

Start with an estimate:

```text
cache working set
≈ number of frequently accessed cache keys
  × average response size
```

For example, 30,000 active keys with an average response size of 80 KB:

```text
30,000 × 80 KB ≈ 2.4 GB
```

This is a rough estimate. Add filesystem overhead, cache metadata, temporary files, large responses, query/header variants, and reserve headroom.

### 8.2. Cardinality of cache keys

An endpoint can generate many cache keys due to:

- Paths and query strings.
- Hosts/virtual hosts.
- Languages via `Vary: Accept-Language`.
- Response formats via `Accept`.
- Other dimensions included in the key.

Rising key cardinality increases cache file count, inodes, metadata, and risk of cache pollution. Do not arbitrarily add every header to the key; include only dimensions that truly alter the response and ensure the backend maintains an accurate `Vary` contract.

### 8.3. Choosing dedicated zone and disk budgets

Suppose a machine has a 20 GB cache volume. You should not set `max_size=20g` if the volume must also hold temporary files or other data. You might allocate 12 GB as the cache target, a 2 GB free-space floor, and keep the remainder as headroom; numbers must match your workload rather than acting as universal defaults.

Example:

```nginx
proxy_cache_path /mnt/nginx-cache/catalog
    levels=1:2
    keys_zone=CATALOG:100m
    max_size=12g
    min_free=2g
    inactive=2h
    use_temp_path=off;
```

Before using `min_free`, confirm Nginx is version 1.19.1 or newer. Measure actual working set and monitor eviction; if the cache manager continuously deletes and recreates the same keys, increase capacity or reduce cardinality/TTL/entry sizes per business requirements.

## 9. Observing and Diagnosing Cache Lifecycles

### 9.1. Cache status in access logs

Use `$upstream_cache_status`:

```nginx
log_format cache_lifecycle
    '$time_iso8601 "$request" status=$status '
    'cache=$upstream_cache_status '
    'upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'request_time=$request_time '
    'upstream_time="$upstream_response_time"';

server {
    access_log /var/log/nginx/cache-lifecycle.log cache_lifecycle;
}
```

Common statuses:

| Status | Meaning |
| --- | --- |
| `MISS` | No usable entry; response fetched from upstream |
| `HIT` | Response served from cache |
| `EXPIRED` | Entry exceeded freshness and needs updating |
| `STALE` | Old response served per allowed policy |
| `UPDATING` | Stale returned while entry updates |
| `REVALIDATED` | Stale entry revalidated and remains usable |
| `BYPASS` | Request skipped cache per conditions |
| `-` | No corresponding cache status |

### 9.2. Monitoring disk space and inodes

Common Linux commands:

```bash
df -h /var/cache/nginx
df -i /var/cache/nginx
du -sh /var/cache/nginx
find /var/cache/nginx -type f | wc -l
```

- `df -h`: filesystem capacity and free space.
- `df -i`: remaining inodes.
- `du -sh`: total size of the cache tree.
- `find ... | wc -l`: current file count, which can be I/O-heavy on huge trees.

With caches containing millions of files, avoid running full-tree `find` repeatedly during peak hours. Use filesystem metrics, dashboards, or rate-limited inventory jobs.

### 9.3. Cache manager not cleaning fast enough

Symptom: `du` shows cache staying above `max_size` for a while.

Check:

1. Is the manager running and free of filesystem errors?
2. Are `manager_files`, `manager_threshold`, and `manager_sleep` too low relative to file creation rate?
3. Is disk I/O bottlenecked?
4. Are temporary files consuming significant space?
5. Does the cache path contain non-cache files?
6. Are multiple cache zones or other processes sharing the same filesystem?

Do not bump `manager_files` massively right away; abrupt changes can trigger bursts of deletions and I/O. Adjust incrementally and measure impact.

### 9.4. Cache loader taking long after restart

If the cache path holds huge numbers of files, the loader scans and loads metadata in batches. Inspect startup logs, filesystem speed, and entry counts. Do not delete cache files just to speed up the loader unless the backend has enough capacity to absorb a cold-cache start.

If cache does not need to persist across deployments, you can pick a new cache path per release or clear cache in a controlled way, provided you plan warm-up and protect the backend from sudden MISS bursts.

### 9.5. Distinguishing capacity errors from permission errors

| Symptom | Possible Cause | Check |
| --- | --- | --- |
| Cache fails to write new files | Disk full, inode full, permission denied | `df -h`, `df -i`, error log |
| Cache exceeds `max_size` | Manager cleans periodically, high write rate | Monitor `du`, manager logs, and I/O |
| Cache entries vanish despite long TTL | `inactive` or LRU eviction | Check access patterns, `inactive`, `max_size`, `min_free` |
| Many MISSes after restart | Loader still loading, new cache path, or cache files gone | Startup logs, cache path, and filesystem mount |
| Some nodes HIT while others MISS | Per-node local cache or unshared path | Check topology and cache volume |
| Cache directory has many temp files | Large/incomplete responses or separate temp path | Check `use_temp_path`, `proxy_temp_path`, upstream |
| Cache hit ratio steadily drops | Large working set, high key cardinality, eviction | Key design, TTL, `inactive`, disk budget |
| `min_free` triggers continuously | Volume low on space or threshold set too high | `df -h`, sizes of co-located workloads |

## 10. Safe Cache Cleanup and Changing Cache Paths

### 10.1. Do not manually delete active cache files

Do not run recursive delete commands on a cache directory actively served by Nginx as a routine cleanup method. Deleting files outside management mechanics can desynchronize metadata, cause race errors with workers, or trigger I/O spikes.

Prefer:

- Letting `inactive`, `max_size`, and `min_free` govern automatic eviction.
- Using TTL/revalidation to govern freshness.
- Using key versioning when content changes across releases.
- If clearing the entire cache is needed, plan to stop or isolate the instance, verify the exact cache path, perform controlled cleanup, then restart and warm up.

### 10.2. Changing the cache path

When changing `proxy_cache_path`, Nginx uses the new path. Old cache files are not automatically moved to the new path. If the old path remains, old data can stay on disk unused by the new zone.

Change procedure:

1. Record current zone config, path, size, and permissions.
2. Create the new cache directory with proper owner/group/mode.
3. Verify mount, free space, inodes, and security policies.
4. Update `proxy_cache_path` and zone references in managed config.
5. Run `nginx -t`.
6. Reload the exact instance.
7. Monitor MISSes, backend load, disk usage, and error logs.
8. Clean up the old path only after verifying no instance uses it and a rollback plan is in place.

Do not `mv` an active cache tree to another filesystem and assume all files/metadata stay intact and workers remain unaffected.

### 10.3. Cache purge and deployment editions

The `proxy_cache_purge` directive in official Nginx documentation is currently marked as a commercial subscription feature. Do not assume this directive exists in every open source Nginx build.

A common approach is versioning URLs/keys of immutable resources, such as `/assets/app.a1b2c3.js`; new releases get new keys and do not depend on deleting individual old cache files. For dynamic content needing immediate invalidation, design a protected purge API or cache-management mechanism matching your deployed edition/modules.

Do not expose an unauthenticated, unrestricted purge endpoint; attackers can trigger mass cache misses and spike backend load.

## 11. Lab: Observing max_size and inactive Using Two Cache Zones

This lab builds a Python backend returning timestamps and controllable body sizes. Nginx uses two separate cache zones:

- `SIZE`: small `max_size` to observe the cache manager evicting LRU entries.
- `IDLE`: short `inactive` to observe entries deleted even while TTL remains valid.

Run in a Linux lab with Nginx and Python. Replace `www-data` user/group with your actual worker identity.

### 11.1. Create the backend

```bash
mkdir -p /tmp/nginx-cache-lifecycle-lab
cd /tmp/nginx-cache-lifecycle-lab
```

Create `backend.py`:

```python
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        query = parse_qs(parsed.query)

        try:
            requested_size = int(query.get("bytes", ["1024"])[0])
        except ValueError:
            requested_size = 1024

        size = max(128, min(requested_size, 256 * 1024))
        generated = datetime.now(timezone.utc).isoformat()
        prefix = (
            f"path={parsed.path}\n"
            f"query={parsed.query}\n"
            f"generated_at={generated}\n"
        ).encode("utf-8")

        body = (prefix + b"x" * size)[:size]
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", str(len(body)))
        # Omit Cache-Control/Expires to rely on proxy_cache_valid.
        self.end_headers()
        self.wfile.write(body)
        print(f"generated {self.path} at {generated}, bytes={len(body)}")

    def log_message(self, fmt, *args):
        print(fmt % args)

if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 19081), Handler)
    print("backend listening on 127.0.0.1:19081")
    server.serve_forever()
```

Run the backend in a separate terminal:

```bash
python3 backend.py
```

The backend binds strictly to loopback without authentication; use only in local labs.

### 11.2. Create two cache directories

For example, if the worker user/group is `www-data`:

```bash
sudo install -d -o www-data -g www-data -m 0750 /tmp/nginx-cache-lifecycle-lab/size
sudo install -d -o www-data -g www-data -m 0750 /tmp/nginx-cache-lifecycle-lab/idle
```

If workers run as another user, change owner/group accordingly. Never grant `0777`.

### 11.3. Lab Nginx configuration

Create `/tmp/nginx-cache-lifecycle-lab.conf`:

```nginx
user www-data www-data;
worker_processes 1;
pid /tmp/nginx-cache-lifecycle-lab.pid;
error_log /tmp/nginx-cache-lifecycle-lab-error.log info;

events {
    worker_connections 256;
}

http {
    proxy_cache_path /tmp/nginx-cache-lifecycle-lab/size
        levels=1:2
        keys_zone=SIZE:10m
        max_size=2m
        inactive=10m
        manager_files=20
        manager_threshold=100ms
        manager_sleep=50ms
        use_temp_path=off;

    proxy_cache_path /tmp/nginx-cache-lifecycle-lab/idle
        levels=1:2
        keys_zone=IDLE:10m
        max_size=50m
        inactive=20s
        manager_files=20
        manager_threshold=100ms
        manager_sleep=50ms
        use_temp_path=off;

    log_format lifecycle_lab
        '$time_iso8601 "$request" status=$status '
        'cache=$upstream_cache_status '
        'upstream="$upstream_addr" '
        'request_time=$request_time';

    access_log /tmp/nginx-cache-lifecycle-lab-access.log lifecycle_lab;

    server {
        listen 127.0.0.1:18085;
        server_name localhost;

        location /size/ {
            proxy_pass http://127.0.0.1:19081;

            proxy_cache SIZE;
            proxy_cache_key "$scheme|$host|$request_uri";
            proxy_cache_valid 200 10m;

            add_header X-Cache-Status $upstream_cache_status always;
        }

        location /idle/ {
            proxy_pass http://127.0.0.1:19081;

            proxy_cache IDLE;
            proxy_cache_key "$scheme|$host|$request_uri";
            proxy_cache_valid 200 10m;

            add_header X-Cache-Status $upstream_cache_status always;
        }
    }
}
```

Both zones have a 10-minute TTL yet different `inactive` settings. `SIZE` has a 2 MB max size; `IDLE` has a 20-second inactive window. This is a standalone `main`-level configuration; do not paste the entire `events`/`http` block into a running production Nginx.

Validate and start the lab instance:

```bash
sudo nginx -t -c /tmp/nginx-cache-lifecycle-lab.conf
sudo nginx -c /tmp/nginx-cache-lifecycle-lab.conf
```

### 11.4. Observe cache HIT in the IDLE zone

Send the first request:

```bash
curl -i "http://127.0.0.1:18085/idle/item?id=1"
```

Expect `X-Cache-Status: MISS`. Send the exact same request again:

```bash
curl -i "http://127.0.0.1:18085/idle/item?id=1"
```

Expect `HIT` and the timestamp in the body to stay identical.

### 11.5. Observe inactive despite remaining TTL

Wait longer than 20 seconds:

```bash
sleep 35
```

Send the exact same URI again:

```bash
curl -i "http://127.0.0.1:18085/idle/item?id=1"
```

Expect the entry was removed by the cache manager due to `inactive`, so the request must fetch a fresh response and typically shows `MISS`. The 10-minute TTL has not expired; this proves `inactive` is independent of freshness. Deletion occurs across manager cycles, so you may need to wait a few extra cycles on a busy host.

### 11.6. Push SIZE beyond max_size

Each response is roughly 128 KB. Populate many distinct keys via query `id`:

```bash
for i in $(seq 1 60); do
    curl -sS -o /dev/null \
      "http://127.0.0.1:18085/size/item?id=$i&bytes=131072"
done
```

Theoretical total responses exceed 7 MB while `max_size=2m`. The cache manager will evict LRU entries across cycles to bring cache down to the target limit. Wait a few seconds and inspect:

```bash
du -sh /tmp/nginx-cache-lifecycle-lab/size
find /tmp/nginx-cache-lifecycle-lab/size -type f | wc -l
df -h /tmp/nginx-cache-lifecycle-lab
df -i /tmp/nginx-cache-lifecycle-lab
```

Observed usage can briefly exceed 2 MB due to background manager cycles, temporary files, and measurement timing. Do not expect an instantaneous exact hard cap.

Retry an older key:

```bash
curl -i "http://127.0.0.1:18085/size/item?id=1&bytes=131072"
```

If the entry was evicted by LRU, the request will MISS and the backend generates a new response. Which entries stay depends on access order and manager cadence.

### 11.7. Read logs and stop the lab

```bash
tail -n 50 /tmp/nginx-cache-lifecycle-lab-access.log
tail -n 50 /tmp/nginx-cache-lifecycle-lab-error.log
```

Cross-check `HIT`, `MISS`, timestamps, usage, and file counts. Stop the lab Nginx instance:

```bash
sudo nginx -s quit -c /tmp/nginx-cache-lifecycle-lab.conf
```

Stop the Python server with Ctrl+C. Delete the lab directory only after confirming it holds purely test data and no processes use it.

## 12. Practice Exercises

### Exercise A — TTL remaining yet entry deleted

A response has `proxy_cache_valid 200 24h`, and the cache path has `inactive=30m`. No requests access the key for 45 minutes.

**Question:** can the entry be deleted?

**Answer:** Yes. `inactive` removes entries unaccessed for 30 minutes regardless of whether the response is still fresh. TTL and inactive govern two different aspects.

### Exercise B — Stale entry still on disk

A response has a 5-minute TTL. After 8 minutes, `du` still shows the corresponding file in the cache directory.

**Question:** is this wrong?

**Answer:** No. TTL expiry only marks the entry stale; the file does not have to be deleted immediately. Subsequent requests can revalidate/fetch or serve stale per policy. The cache manager deletes later per inactive or capacity needs.

### Exercise C — max_size and min_free

A filesystem has 20 GB. Cache sets `max_size=8g min_free=3g`. Another workload writes additional data, dropping free space to 2 GB.

**Question:** which condition will the cache manager care about?

**Answer:** Free space dropped below `min_free=3g`, so the manager can delete LRU cache data to restore free space. `max_size` and `min_free` are two independent conditions.

### Exercise D — keys_zone is not a disk quota

Config has `keys_zone=STATIC:100m max_size=10g`.

**Question:** does this mean the cache only uses 100 MB?

**Answer:** No. 100 MB is the shared memory zone for metadata/keys; `max_size=10g` is the cache capacity threshold on the filesystem.

### Exercise E — Cache exceeding max_size

After populating many files, `du` shows 2.4 GB of cache despite `max_size=2g`.

**Question:** is this necessarily a misconfiguration?

**Answer:** Not necessarily. The cache manager cleans up in the background per cycle, so usage can temporarily exceed the threshold. Inspect manager activity, disk I/O, temporary files, and usage trend over time.

### Exercise F — Cache loader after restart

Nginx restarts, cache files still reside on the volume, yet the first few seconds produce many MISSes.

**Question:** what needs checking?

**Answer:** The cache loader starts roughly one minute after startup and loads metadata in batches. Check cache path, zone, startup logs, file count, and loader completion before concluding the cache was lost.

### Exercise G — Running out of inodes before bytes

`df -h` shows 40% space free, yet new cacheable requests fail to write files. `df -i` reports 100% inodes used.

**Question:** how to address this?

**Answer:** The filesystem exhausted inodes due to an excessive file count. Reduce key cardinality/cache entries, tune inactive/max_size, use an appropriate filesystem, and monitor inodes; adding byte capacity alone does not fix inode exhaustion.

## 13. Cache Operations Checklist

- [ ] `proxy_cache_path` is declared in the `http` context.
- [ ] Cache path resides on a volume with suitable capacity, IOPS, and inodes.
- [ ] Workers/cache manager have access permissions to cache path and parent directories.
- [ ] `keys_zone` is sized by key count, not confused with disk quota.
- [ ] `levels` fits file count and filesystem structure.
- [ ] `use_temp_path` is chosen considering same vs. different filesystems.
- [ ] `inactive` reflects the interval between accesses to the same key.
- [ ] TTL is managed separately via `proxy_cache_valid` or response headers.
- [ ] `max_size` leaves headroom for temporary files and co-located workloads.
- [ ] `min_free` is used only when version-supported and sized to real volume needs.
- [ ] Cache manager cleans fast enough; tune `manager_*` only after measuring.
- [ ] Cache loader is accounted for on restarts with large caches; tune `loader_*` only after measuring.
- [ ] Monitored bytes, inodes, file counts, I/O, and `$upstream_cache_status`.
- [ ] Stale responses enabled only for data tolerant of staleness.
- [ ] Cache lock and `proxy_cache_min_uses` considered for suitable workloads.
- [ ] Never manually delete active cache directories.
- [ ] Changing cache paths has a plan for reload, warm-up, and cleaning old paths.
- [ ] Plan exists to prevent cache stampedes when cache cold-starts or is cleared.
- [ ] Tested behavior across restarts, disk full, inode full, and upstream failures.

## 14. References

- [NGINX HTTP Proxy Module — proxy_cache_path](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_path) — cache path, levels, keys_zone, inactive, max_size, min_free, manager, and loader.
- [NGINX HTTP Proxy Module — proxy_cache_valid](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_valid) — freshness by response status and cache headers.
- [NGINX HTTP Proxy Module — proxy_cache_min_uses](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_min_uses) — minimum request threshold before caching.

---

### Remember

`proxy_cache_valid` decides **how long a response remains fresh**; `inactive` decides **how long an entry goes unaccessed before eviction**; `max_size` and `min_free` decide **when the cache manager must free space**. These four concepts do not replace one another.

The cache manager evicts inactive or LRU entries in cycles; the cache loader populates metadata from cache files after Nginx starts. Cached responses live on disk, while `keys_zone` stores metadata in shared memory. Monitor bytes, inodes, cache key counts, I/O, manager/loader, and cache status together to keep cache within bounds without causing cache churn or overloading the backend when the cache is cold.
