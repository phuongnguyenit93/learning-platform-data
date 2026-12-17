# Role of the Cache Manager and Cache Loader Processes in Nginx

In Nginx's architecture, **worker processes** serve HTTP/HTTPS connections and exchange data with backends. When Nginx is configured for **disk caching**, the system also runs two specialized helper processes: the **cache manager** and the **cache loader**. They do not directly return HTTP responses to clients, yet they determine how cache entries are pruned, bounded in size, and reused after the service starts.

This lesson belongs to the **Architecture** chapter of the `NETWORK_PROXY_NGINX` module. The goal is to understand the duties, lifecycles, and coordination among master, workers, cache manager, cache loader, shared memory, and the filesystem. With that foundation, learners can configure, monitor, and troubleshoot caching when running Nginx as a web server or reverse proxy in front of backends. Topics such as virtual hosts, `location`, `upstream`, load balancing, TLS/HTTPS, WebSocket, gRPC, rate limiting, and logging are referenced where they intersect the request path.

## 1. Placing the Two Processes in the Master–Worker Model

In a standard setup, Nginx has one **master process** and one or more **worker processes**:

- **Master process:** reads and validates configuration and manages child process lifecycles; on a valid reload, spawns new workers and asks old workers to finish in-flight connections.
- **Worker process:** accepts and processes connections, selects `server`/`location`, serves static files, proxies to upstreams, checks caches, and reads/writes cache content.
- **Cache manager process:** periodically monitors and prunes cached files based on size limits, free space, and inactivity duration.
- **Cache loader process:** after Nginx starts or reloads configuration, reads **metadata of existing disk cache files** into shared memory; it is a short-lived process.

These two cache processes are **helper processes** managed by Nginx when a corresponding cache path is configured. Their roles differ from workers and they normally do not appear when disk caching is not enabled.

```mermaid
flowchart TB
    M["Master process<br/>Reads config, manages processes"]
    W1["Worker 1<br/>HTTP, TLS, proxy, cache lookup"]
    W2["Worker 2<br/>HTTP, TLS, proxy, cache lookup"]
    CM["Cache manager<br/>Prunes files / enforces size cap"]
    CL["Cache loader<br/>Restores metadata after startup"]
    Z[("Shared memory: keys_zone<br/>Cache index and state")]
    D[("Disk: cache files<br/>Response body + metadata on files")]
    B["Backend / upstream"]

    M --> W1
    M --> W2
    M --> CM
    M --> CL
    W1 <--> Z
    W2 <--> Z
    W1 <--> D
    W2 <--> D
    W1 <--> B
    W2 <--> B
    CM <--> Z
    CM -->|"Delete old files"| D
    CL -->|"Load metadata"| Z
    D -->|"Scan cache files"| CL
```

**Important distinction:** the cache loader does not prefetch data from backends; it only recovers metadata for objects *already cached* on the filesystem. Nor does the cache manager send requests to backends or serve responses to browsers on behalf of workers.

Think of workers as staff reading and writing documents in a warehouse, the cache manager as the custodian discarding stale files to keep the warehouse within capacity, and the cache loader as the clerk rebuilding the catalog index when operations restart.

## 2. How Is an Nginx Cache Structured?

When using `proxy_cache`, Nginx typically coordinates two storage tiers:

| Component | Location | Main Contents | Role |
| --- | --- | --- | --- |
| **Cache key** | Computed per request | Identifies the response by URI, host, query string, or configured variables | Distinguishes cached objects |
| **`keys_zone`** | Shared memory across Nginx processes | Index/metadata, state, and lookup structures | Enables multiple workers to share cache lookups |
| **Cache files** | Filesystem (disk/SSD) | Cached response data plus associated metadata | Persists content across restarts if directory remains |
| **Temporary files** | Controlled by `use_temp_path` and temp settings | Data being written before becoming a committed cache entry | Supports safe atomic cache writes |
| **Cache manager** | Helper process | Does not privately own cache content | Prunes files and updates index state |
| **Cache loader** | Helper process | Does not privately own cache content | Reads metadata from files into `keys_zone` |

Minimal configuration defining a cache zone in the `http` context:

```nginx
proxy_cache_path /var/cache/nginx/public
                 levels=1:2
                 keys_zone=public_cache:20m
                 max_size=2g
                 inactive=30m
                 use_temp_path=off;
```

Understand each value accurately:

- `/var/cache/nginx/public` is the **disk path** storing cache entries; `levels=1:2` spreads files across subdirectories to limit files per directory.
- `public_cache:20m` declares a **shared memory** region named `public_cache` with 20 MiB for metadata/index. This is **not** a 20 MiB cap on response bodies.
- `max_size=2g` sets the target disk cache size ceiling maintained by the cache manager.
- `inactive=30m` allows evicting entries unaccessed for 30 minutes, **even if their HTTP freshness lifetime has not expired**.
- `use_temp_path=off` writes temporary cache files directly inside the cache directory tree, avoiding expensive cross-filesystem copies.

Cache filenames on disk are derived from the **MD5 hash of the cache key** in Nginx's internal structure; do not treat filenames as URLs or edit them manually as normal operations.

### Distinguishing Three Easily Confused Concepts

Suppose an image entry `/public/banner.png` has been cached:

1. **Freshness / TTL:** whether the response is still considered fresh enough to serve without re-fetching from the backend, controlled by upstream headers or `proxy_cache_valid`.
2. **`inactive`:** whether the entry has been requested within the configured window; if not, the manager can delete it even while still fresh.
3. **`max_size`:** whether total disk cache usage must be trimmed by evicting least recently used entries.

For example, a response cached with a 24-hour TTL and `inactive=30m`: if nobody requests it for 30 minutes, it can be pruned before its TTL expires. Conversely, an entry whose TTL expired but receives steady requests need not vanish from disk immediately; Nginx can refresh or revalidate it per active policy.

## 3. What Does a Worker Actually Do on a Cached Request?

Suppose a client requests `GET /public/logo.svg` via a `location` with `proxy_cache public_cache`:

```mermaid
flowchart TD
    A["Client sends GET /public/logo.svg"]
    W["Worker: select server/location, compute cache key"]
    Q{"Usable cache\nentry exists?"}
    HIT["HIT: read cached content and reply to client"]
    FETCH["MISS / needs update:<br/>request backend per policy"]
    SAVE["If cacheable:<br/>worker writes file and updates metadata"]
    R["Send response to client"]
    A --> W --> Q
    Q -->|"Yes, still fresh"| HIT --> R
    Q -->|"No"| FETCH --> SAVE --> R
```

In practice, additional states like `EXPIRED`, `BYPASS`, `STALE`, `UPDATING`, or `REVALIDATED` occur depending on configuration and responses. The diagram highlights the basic path so you see that cache lookup/write belongs to workers, while the two helper processes focus on maintenance and index recovery.

### Why Use Shared Memory?

Multiple independent workers can handle requests for the same URL. `keys_zone` provides a shared cache catalog instead of each worker keeping an isolated directory. Response payloads reside mainly on the filesystem, allowing the cache to grow far larger than `keys_zone`.

Size metadata RAM for the expected number of entries. Millions of tiny files stress entry count and index size differently than a few huge files stressing disk capacity. Increasing `max_size` does not add room inside `keys_zone`; those two limits govern different resources.

## 4. Cache Manager: Monitoring Capacity and Pruning

### Responsibilities

The cache manager runs periodically to keep the cache within bounds:

- Evicts entries unaccessed longer than `inactive`.
- If disk cache usage exceeds `max_size`, removes entries roughly following **least recently used (LRU)** order.
- If `min_free` is configured and filesystem free space drops below that threshold, continues evicting eligible entries.
- Updates shared state so workers no longer treat evicted entries as available.

Cleanup does not have to scan and delete everything in one blocking pass. It executes in **bounded iterations** to avoid saturating disk I/O.

Parameters in `proxy_cache_path` controlling cleanup pacing:

| Parameter | Default in Nginx Docs | Meaning |
| --- | --- | --- |
| `manager_files` | `100` | Maximum items deleted in one iteration |
| `manager_threshold` | `200ms` | Maximum time budget per iteration |
| `manager_sleep` | `50ms` | Pause interval between iterations |
| `max_size` | No fixed default in directive | Target maximum total cache size if set |
| `min_free` | Effective only when configured | Minimum required free space on the filesystem |
| `inactive` | `10m` | Unaccessed duration before an entry becomes eligible for eviction |

Example increasing the pause between passes when cache storage shares I/O with applications showing contention:

```nginx
proxy_cache_path /var/cache/nginx/public
                 levels=1:2
                 keys_zone=public_cache:20m
                 max_size=2g
                 inactive=30m
                 manager_files=100
                 manager_threshold=200ms
                 manager_sleep=100ms;
```

This is an **illustrative tuning example**, not a universal recommendation. Changing these values shifts eviction speed and I/O load; measure disk usage, latency, and throughput before tuning.

**`max_size` is not an instantaneously enforced hard quota.** During bursts of concurrent writes, disk usage can temporarily exceed `max_size` because the manager works asynchronously in batches. If the disk already has very little free headroom, setting `max_size` alone without monitoring the filesystem can still lead to out-of-space incidents.

### Operational Scenario

A proxy has `max_size=2g` and `inactive=30m`, caching images with uneven popularity. After a promotional campaign, many images are rarely viewed again while remaining on disk. The manager removes unaccessed or least recently used entries to reclaim space. There is no need to write ad-hoc cron jobs deleting Nginx cache files underneath it.

If disk usage still climbs rapidly, check **all** cache zones, logs, temp files, other applications, and filesystem limits; the cache manager only manages cache paths configured in Nginx.

## 5. Cache Loader: Rebuilding the Index from Existing Cache

### Why Is the Loader Needed?

Cached files on disk can survive an Nginx stop and restart. Meanwhile, `keys_zone` is **per-run shared memory**, not a persistent on-disk database.

After Nginx starts with a cache path, the loader is scheduled to scan existing cache files and **populate their metadata into shared memory**. Workers then recognize pre-existing entries and serve valid cached content once indexed.

Per Nginx documentation, the cache loader typically starts **about one minute after Nginx starts**. It runs in throttled batches to limit I/O impact and exits upon completion rather than running continuously like the manager. Nginx's development guide also describes path loaders running after startup or configuration reload.

| Parameter | Default | Meaning |
| --- | --- | --- |
| `loader_files` | `100` | Maximum items loaded in one iteration |
| `loader_threshold` | `200ms` | Time limit for one iteration |
| `loader_sleep` | `50ms` | Pause interval between iterations |

Example configuring recovery pacing:

```nginx
proxy_cache_path /var/cache/nginx/public
                 levels=1:2
                 keys_zone=public_cache:20m
                 max_size=2g
                 inactive=30m
                 loader_files=100
                 loader_threshold=200ms
                 loader_sleep=50ms;
```

**The loader does not warm the cache by calling upstreams.** If no cache file exists for a URI, the loader never sends requests to populate it. If a request arrives before its disk file is indexed, the worker treats it as a cache miss and fetches from the backend normally.

### A Typical Timeline

```text
T0: Nginx starts
    - Workers begin serving requests.
    - Disk may still hold cache files from the previous run.
    - Shared memory index starts fresh for the new cycle.

T0 to ~T0+60s:
    - Requests are served normally.
    - Do not assume all prior disk entries are already indexed.

Around T0+60s:
    - Cache loader begins scanning remaining files on disk.
    - Loads metadata in batches with pauses between iterations.

After completion:
    - Loader exits.
    - Workers continue reading/writing cache on request paths.
    - Cache manager continues enforcing size and inactivity rules.
```

Exact timing and duration depend on Nginx version, entry count, configuration, and system load. With massive caches, loading may remain incomplete for several minutes. Therefore, a low `HIT` rate right after startup **is not enough to conclude disk cache files were lost**.

### How Do Restart, Config Reload, and Cache Deletion Differ?

| Action | Typical Behavior | Deletes Disk Cache Content? |
| --- | --- | --- |
| `nginx -s reload` / `systemctl reload nginx` | Master loads valid new config; old workers drain, new workers serve requests; helpers follow config lifecycle | Does not automatically delete cache files |
| Nginx service restart | Previous run's processes terminate; new run initializes runtime state, loader indexes existing cache files | No, provided the cache directory and files remain |
| Deleting cache directory or volume | Stored files vanish; subsequent requests rebuild cache per policy | Yes; separate data operation |
| Changing `proxy_cache_key` or cache path | Old entries may no longer match the new key/path | Does not necessarily delete old files, though it can cause many `MISS`es |

Across a reload, Nginx can reuse compatible shared memory regions. Hence do not assume **every reload wipes the index and turns every first request into a `MISS`**, nor treat reload as a cache-purge command. If changing zone size, zone name, or cache format/structure, check the impact for your specific Nginx version and environment.

## 6. Complete Hands-On Configuration: Reverse Proxy with Cache

Suppose Nginx fronts an HTTP backend at `127.0.0.1:8080`. The backend serves public images under `/public/`; the data contains no personal information and does not vary by logged-in user. The goal is to cap total cache at 2 GiB, evict entries unviewed for 30 minutes, and inspect cache behavior via logs.

Place the configuration below inside the **`http` context** (e.g., an included file under `http`). Apply only after creating the cache directory with appropriate permissions for the Nginx process.

```nginx
# Inside http context:
proxy_cache_path /var/cache/nginx/public
                 levels=1:2
                 keys_zone=public_cache:20m
                 max_size=2g
                 inactive=30m
                 use_temp_path=off
                 manager_files=100
                 manager_threshold=200ms
                 manager_sleep=50ms
                 loader_files=100
                 loader_threshold=200ms
                 loader_sleep=50ms;

log_format cache_diag
    '$remote_addr "$request" status=$status '
    'upstream=$upstream_addr upstream_time=$upstream_response_time '
    'cache=$upstream_cache_status request_time=$request_time';

server {
    listen 80;
    server_name cache.example.test;

    access_log /var/log/nginx/cache-access.log cache_diag;
    error_log  /var/log/nginx/cache-error.log warn;

    location /public/ {
        proxy_pass http://127.0.0.1:8080;

        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_cache public_cache;
        proxy_cache_key "$scheme$host$request_uri";
        proxy_cache_valid 200 10m;
        proxy_cache_valid 404 30s;
        proxy_cache_lock on;

        # For this demo caching public content only:
        # requests with Cookie/Authorization bypass shared cache lookup/writes.
        proxy_cache_bypass $http_authorization $http_cookie;
        proxy_no_cache    $http_authorization $http_cookie;

        add_header X-Cache-Status $upstream_cache_status always;
    }

    location / {
        proxy_pass http://127.0.0.1:8080;
    }
}
```

Direct connections to manager/loader:

1. `proxy_cache_path` creates the **cache region with disk path and `keys_zone`**. That path is what cache manager and cache loader manage.
2. `proxy_cache public_cache` inside `location /public/` enables worker cache reads/writes for eligible requests.
3. `proxy_cache_valid` sets freshness for listed status codes **when not overridden by higher-priority upstream headers**.
4. `max_size` and `inactive` control **manager eviction**; they do not decide whether a response is private or cacheable.
5. `loader_*` controls **metadata recovery pacing from disk** when the loader runs; it does not alter `proxy_cache_valid`.
6. `proxy_cache_lock on` reduces concurrent backend calls while populating an uncached key, though it does not guarantee only one upstream call under all high-load edge cases.
7. `$upstream_cache_status` exposes worker cache behavior, typically `MISS`, `HIT`, `BYPASS`, `EXPIRED`, `STALE`, `UPDATING`, and `REVALIDATED` depending on circumstances.

The name `cache.example.test` is a test domain; real browser access requires a valid domain, DNS, and (when public) TLS/HTTPS. The example only demonstrates plain HTTP on loopback/lab; in real HTTPS deployments, disk caching works identically while the `server` block and connections add TLS settings.

### Quick Verification

First verify the backend exists, Nginx validates config, and the cache directory is writable:

```bash
curl -I http://127.0.0.1:8080/public/logo.svg

sudo nginx -t
sudo systemctl reload nginx
```

Use `--resolve` to target the local virtual host without modifying DNS:

```bash
curl -I --resolve cache.example.test:80:127.0.0.1 \
  http://cache.example.test/public/logo.svg

curl -I --resolve cache.example.test:80:127.0.0.1 \
  http://cache.example.test/public/logo.svg
```

If the backend returns a cacheable response, keys match, and nothing blocks caching, the first request usually returns `X-Cache-Status: MISS` and the next returns `HIT`. Use `GET` when verifying content caching strictly; `HEAD` is also cache-supported by default in Nginx, though application cache headers/responses may vary.

If you see only `MISS`, check backend `Cache-Control`, `Expires`, `Set-Cookie`, and `Vary` headers alongside `proxy_cache_bypass`, `proxy_no_cache`, HTTP status codes, and `proxy_cache_key`. Nginx normally refuses to cache responses containing `Set-Cookie` or no-cache headers unless explicitly configured to ignore/handle them differently.

**Access control note:** this example deliberately avoids caching requests carrying `Cookie` or `Authorization`. Whenever an app generates user-specific responses, never share a single cache key for private data. Separate public/private routes, audit upstream headers, and validate cache isolation before scaling.

## 7. Observing Live Processes and Cache Activity

### Looking at the Process Table

On Linux, depending on timing and configuration, you may see:

```bash
ps -eo pid,ppid,stat,args | grep '[n]ginx:'
```

Illustrative output:

```text
1001     1  Ss   nginx: master process /usr/sbin/nginx
1002  1001  S    nginx: worker process
1003  1001  S    nginx: worker process
1004  1001  S    nginx: cache manager process
1005  1001  S    nginx: cache loader process
```

The cache loader may **be absent when checking later** because it exits once metadata scanning/loading finishes. Not seeing `cache loader process` in `ps` **does not prove the loader never ran**. Conversely, seeing a cache manager in the process list does not prove every URL is cached; caching scope is still governed by `proxy_cache` inside `http`, `server`, or `location`.

### What to Measure?

| Indicator | How to Observe | Cautious Interpretation |
| --- | --- | --- |
| Cache status | `X-Cache-Status` in lab; `$upstream_cache_status` in logs | Shows HIT/MISS/BYPASS/EXPIRED per policy |
| Response latency | `$request_time` and `$upstream_response_time` | Compares cache hit latency vs. backend; still account for TLS/network |
| Cache size | `du -sh /var/cache/nginx/public` | Disk usage at measurement time |
| Free disk space | `df -h /var/cache/nginx/public` | Checks if filesystem has headroom for cache and other files |
| Cache file count | `find /var/cache/nginx/public -type f | wc -l` | Shows entry density; does not replace size measurement |
| Processes | `ps -eo pid,ppid,stat,args` | Inspects workers, manager, and loader (if running) |
| Error logs | `tail -n 100 /var/log/nginx/cache-error.log` | Spots permission, I/O, disk, and upstream errors |

`du`/`find` traversals over huge caches generate heavy I/O; choose measurement timing carefully on busy systems. Use appropriate read permissions for the cache path; example paths may differ from real installations.

### Separating Backend Issues from Cache Issues

Suppose `/public/logo.svg` returns `200` directly from the backend, yet Nginx always logs `MISS`:

- Is the worker matching the `location` containing `proxy_cache public_cache`? Check virtual host and path.
- Does the response carry anti-cache headers or `Set-Cookie`?
- Do `Authorization`/`Cookie` headers trigger bypass in the example policy?
- Does the key vary by query string or hostname?
- Does the cache directory have write permissions and free filesystem space?
- Does `keys_zone` have sufficient metadata capacity for the expected key count?

If `HIT` works well yet disk usage keeps growing, check `max_size`, `inactive`, write rate, number of cache paths, and manager I/O throughput. These are two distinct problem classes: **whether a response is cacheable** vs. **managing cached data lifecycle**.

## 8. Common Misleading Scenarios

### Scenario A: Restart Drops HITs for the First Few Minutes

A site uses SSD file caching. After a restart, disk files remain intact yet `HIT` drops and backend CPU climbs.

A reasonable explanation is that metadata zones reinitialized and the loader needs time to scan files. Still verify that the cache path mounted properly, read permissions did not change, and `proxy_cache_key` matches prior config. Avoid concluding from a single HIT metric alone.

### Scenario B: Cache Briefly Exceeds `max_size`

When many large responses are written concurrently, write rate can outpace manager deletion. `max_size` is **enforced asynchronously in batches**, so filesystem usage can temporarily overshoot. Lowering `max_size` does not reclaim everything instantly.

Address this by examining cache write rate, free disk capacity, and manager pacing, and adjusting cache policy or storage capacity as appropriate. Avoid manually deleting cache files while Nginx is actively serving requests.

### Scenario C: Long TTL Yet Entry Disappears

A response has a 1-day TTL, yet receives low traffic and `inactive=30m`. After 30 minutes without access, the manager prunes it. The next request triggers a backend fetch. This works as designed; `inactive` and TTL are independent mechanisms.

### Scenario D: Workers Running Without a Visible Cache Loader

A server has run stably for hours since boot. The loader completed its scan and exited, so `nginx: cache loader process` no longer appears in the process list. Evaluate caching via config, disk files, logs, and request status—do not treat the absence of a short-lived process as a fault.

### Scenario E: Requests Still HIT Right After Reload

Nginx applies updated config via graceful reload; the existing cache directory stays intact and compatible shared memory can be reused. Hence many requests continue returning `HIT`. A reload is neither a cache-purge API nor a guarantee that the cache starts empty.

## 9. Architectural Boundaries When Scaling Out

Disk caching is normally **local to an Nginx instance/host or volume**. With two Nginx nodes behind a load balancer, each using its own disk and `keys_zone`, HIT ratios can diverge even for identical URLs. Node A's cache manager and loader do not sync files with node B. Use a shared cache tier or CDN if cross-node reuse is required, while evaluating data consistency needs.

Load balancing across multiple `upstream` servers does not make Nginx's cache distributed. `proxy_cache_key` and headers such as host, scheme, query string, cookie, and authorization must be designed consistently, especially in multi-virtual-host or multi-tenant environments.

Cache manager/cache loader are also not responsible for:

- **TLS/HTTPS:** Nginx terminates TLS at configured endpoints; cache helpers do not select certificates.
- **WebSocket:** upgraded connections require dedicated proxy settings; standard HTTP response caching does not apply to live WebSocket frames.
- **gRPC:** requires HTTP/2 and `grpc_pass`; if using module-specific caching, check exact directives and eligible responses.
- **Rate limiting / access control:** workers enforce rules per `location`; caching is not an authorization control.
- **Logging:** access/error logs and metrics provide observability; manager and loader do not replace request logging.

### Safety Principles for Deploying Cache

1. Cache only eligible content: classify public vs. private, check `Set-Cookie`, `Cache-Control`, `Authorization`, and key selection.
2. Isolate keys across safety boundaries; never share cache keys across tenants or hosts serving distinct content.
3. Grant cache directory ownership/permissions strictly to the Nginx user; avoid broad sharing or unmanaged storage.
4. Monitor disk usage, inodes, and HIT/MISS rates; a `max_size` threshold does not replace resource monitoring.
5. Test restarts and reloads in representative staging to observe shifts in HIT ratio, I/O, and upstream load.
6. When active invalidation is required, design an invalidation/purge mechanism suitable for your Nginx edition/modules; do not rely on the cache manager to immediately delete a specific URL.

## 10. Hands-On Exercises and Check Questions

**Exercise 1 — Process Identification.** Run `ps -eo pid,ppid,stat,args` on an Nginx host with disk caching enabled. Distinguish master, workers, manager, and loader; explain why the loader may disappear in a later check.

*Suggested answer:* Master coordinates, workers serve requests, manager prunes periodically; loader runs briefly to load metadata from disk files. Once finished, it is no longer a long-running process.

**Exercise 2 — Distinguishing Thresholds.** An entry is cached with `proxy_cache_valid 200 24h`, goes unaccessed for 40 minutes, and `inactive=30m`. Is it guaranteed to stay on disk for 24 hours?

*Suggested answer:* No. The manager can evict the entry due to `inactive` before its TTL expires. TTL governs freshness, while `inactive` governs retention without access.

**Exercise 3 — Investigating `MISS` After Restart.** Nginx just restarted; the cache directory still holds hundreds of thousands of files, yet the HIT ratio is low. Outline a brief checklist.

*Suggested answer:* Verify directory/volume mount and permissions; check cache key/path, location matching, and bypass/no-cache headers; confirm whether the loader is still running against newly initialized shared memory; monitor `$upstream_cache_status` and backend load over time.

**Exercise 4 — Capacity Overshoot.** `max_size=2g`, yet disk measurement reports ~2.2 GiB right after a traffic burst. Is Nginx necessarily misconfigured?

*Suggested answer:* Not necessarily. The manager prunes in batches, allowing temporary overshoots. Re-measure over time, compare write vs. eviction rates, check `inactive`, other cache paths, and free disk space.

**Exercise 5 — Security Mindset.** An API returns user-specific order lists based on a login session cookie. Should a shared `proxy_cache_key` based solely on URI be enabled for all requests?

*Suggested answer:* No. User-specific responses must never be stored under a shared key lacking auth context. Bypass cache or design strict isolation with vetted keys, headers, and access controls.

## 11. Key Takeaways

- **Workers** serve requests and perform cache lookups, reads, and writes.
- **Cache manager** maintains disk cache storage: handling `inactive`, `max_size`, and `min_free` in bounded batches.
- **Cache loader** restores metadata of pre-existing cache files into `keys_zone` after Nginx starts an operational cycle; it does not actively request backends to warm cache.
- **`keys_zone` is shared memory**, whereas cache payloads live in **files on disk**. Metadata and payloads therefore have distinct lifecycles.
- **TTL, `inactive`, disk caps, and cache keys** solve different problems. Understanding them helps diagnose `MISS`es, disk growth, premature evictions, and unexpected backend spikes.

### Official References

- [NGINX — Module ngx_http_proxy_module: proxy_cache_path](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_path): defines `keys_zone`, `inactive`, `max_size`, and manager/loader parameters.
- [NGINX — Beginner's Guide](https://nginx.org/en/docs/beginners_guide.html): master–worker architecture and configuration reloading.
- [NGINX — Development Guide](https://nginx.org/en/docs/dev/development_guide.html): helper processes, path manager, and path loader mechanics.
