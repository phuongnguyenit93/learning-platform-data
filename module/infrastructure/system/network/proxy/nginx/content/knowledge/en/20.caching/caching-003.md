# Declaring Storage with proxy_cache_path and Choosing Where to Store Data

## 1. Architecture of Nginx Proxy Cache

Nginx can store responses received from upstream to serve subsequent requests without calling the backend each time. This mechanism fits content reusable across multiple requests, such as public catalogs, news pages, metadata, or rarely changing read APIs.

A cache zone consists of two components:

- **Shared memory:** holds cache keys and metadata so Nginx workers can look up cache status.
- **Filesystem:** stores response bodies as cache files.

The `proxy_cache_path` directive declares the file storage path and shared-memory zone. The `proxy_cache` directive in a location selects that zone for requests.

```text
                 HTTP request
                      |
                      v
                Nginx location
                      |
                 proxy_cache
                      |
              +-------+--------+
              |                |
          Cache lookup      Cache MISS
              |                |
          +---+---+            v
          |       |        Application
        HIT     MISS          upstream
          |       |            |
          v       +<--- response
       Client           |
                        v
              Cache file on disk
              + key/metadata in
              shared-memory zone
```

On a cache hit, Nginx returns the stored response. On a cache miss, Nginx calls upstream; eligible responses are saved. Cache is regenerable data, not a database or authoritative source of truth. The application must continue operating when the cache is empty or cleared.

This lesson belongs to the **Caching** chapter of the `NETWORK_PROXY_NGINX` module. The module practices using Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS; content extends to caching, WebSocket, gRPC, access control, rate limiting, logging, and pre-backend diagnostics.

### Learning Objectives

After this lesson, you will be able to:

1. Explain the roles of `proxy_cache_path` and `proxy_cache`.
2. Distinguish metadata in shared memory from response bodies on disk.
3. Declare `keys_zone`, `levels`, `inactive`, `max_size`, and `use_temp_path`.
4. Choose appropriate filesystems, mount points, capacities, and permissions.
5. Enable caching in a reverse proxy location.
6. Design cache keys that avoid mixing responses across hosts, URIs, or users.
7. Configure TTL, bypass, no-cache, cache lock, stale, and revalidation.
8. Observe `HIT`, `MISS`, `BYPASS`, and other statuses.

## 2. Where Is proxy_cache_path Declared?

`proxy_cache_path` belongs to the **`http` context**. Do not place this directive inside `server` or `location`.

```nginx
http {
    proxy_cache_path /var/cache/nginx/api
        levels=1:2
        keys_zone=api_cache:64m
        inactive=60m
        max_size=20g
        use_temp_path=off;

    upstream api_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 80;
        server_name api.example.test;

        location /catalog/ {
            proxy_pass http://api_backend;
            proxy_cache api_cache;
        }
    }
}
```

In this example:

- `/var/cache/nginx/api` is the directory storing cache files.
- `levels=1:2` creates a hash-based subdirectory structure.
- `keys_zone=api_cache:64m` names the metadata zone and allocates 64 MB of shared memory.
- `inactive=60m` allows the cache manager to remove items unaccessed for 60 minutes.
- `max_size=20g` sets the target disk cache limit at 20 GB.
- `use_temp_path=off` writes temporary files directly inside the cache directory.

The `proxy_cache api_cache;` directive in location references the declared zone name. Merely declaring a path does not automatically cache all requests.

### 2.1. Distinguishing directives

| Directive | Context | Role |
|---|---|---|
| `proxy_cache_path` | `http` | Declares path, shared-memory zone, and cache file management |
| `proxy_cache` | `http`, `server`, `location` | Enables a cache zone for requests |
| `proxy_cache_key` | `http`, `server`, `location` | Defines the key of a response |
| `proxy_cache_valid` | `http`, `server`, `location` | Sets cache duration by status |
| `proxy_cache_bypass` | `http`, `server`, `location` | Skips reading from cache when condition is true |
| `proxy_no_cache` | `http`, `server`, `location` | Prevents storing response when condition is true |

Multiple locations can reference the same zone. Sharing a zone does not mean all responses share one entry; the cache key determines which response corresponds to which request.

## 3. Main Parameters of proxy_cache_path

Abbreviated syntax:

```nginx
proxy_cache_path path
    [levels=levels]
    [use_temp_path=on|off]
    keys_zone=name:size
    [inactive=time]
    [max_size=size]
    [min_free=size];
```

| Component | Meaning |
|---|---|
| `path` | Filesystem path storing cache files |
| `levels` | Number of subdirectory levels and character length per level from the hash |
| `use_temp_path` | Chooses where to write temporary files before saving to cache |
| `keys_zone` | Name and size of shared memory holding keys/metadata |
| `inactive` | Duration an item goes unaccessed before being considered inactive |
| `max_size` | Target limit for cache size on the filesystem |
| `min_free` | Minimum free space to preserve on the filesystem; available since Nginx 1.19.1 |

### 3.1. path and levels

`path` is the filesystem directory Nginx uses to store responses. Example:

```nginx
proxy_cache_path /var/cache/nginx/proxy
    levels=1:2
    keys_zone=proxy_cache:32m;
```

The cache key is hashed to generate the filename. `levels=1:2` creates two levels of subdirectories: the first uses one hash character, the next uses two characters. Nginx supports up to three levels; each level uses one or two characters.

```text
/var/cache/nginx/proxy/
├── a/
│   ├── 3f/
│   │   └── cache-object
│   └── 91/
│       └── cache-object
└── b/
    └── 0c/
        └── cache-object
```

The tree above merely illustrates the structure, not fixed filenames. You do not need to manually create hash subdirectories via scripts. A configuration without `levels` is also valid.

### 3.2. keys_zone — shared memory zone

Example `keys_zone=api_cache:64m`:

- `api_cache` is the zone name referenced by `proxy_cache api_cache;`.
- `64m` is the shared memory size holding keys and metadata.
- Response bodies are stored in cache files on disk, not all inside this 64 MB.

Shared memory is shared among workers of the same Nginx instance. This is not a distributed cache across multiple machines. If there are multiple proxy nodes, each node has its own memory zone and local cache.

Nginx documentation estimates 1 MB of zone can store metadata for approximately 8,000 cache keys; this is an approximation depending on version, platform, and metadata. Size according to object count. Increasing shared memory does not increase disk capacity; increasing `max_size` does not automatically allocate extra metadata memory.

### 3.3. inactive, max_size, and min_free

`inactive` is the duration an item goes unaccessed before the cache manager considers it inactive and eligible for deletion. The default is 10 minutes if omitted.

`inactive` is not freshness TTL. A response with a 24-hour TTL that receives no requests for 60 minutes can still be deleted due to `inactive=60m`. Conversely, a frequently accessed item can still expire in freshness and need revalidation or re-fetching.

`max_size` sets the target disk cache size limit. When exceeded, the cache manager cleans up least recently used files. Management runs in the background, so actual usage may exceed the threshold temporarily. This is not a hard filesystem quota.

`min_free` instructs the cache manager to maintain a minimum amount of free space on the cache filesystem. This parameter has been available since Nginx 1.19.1; check your version before using it. It complements `max_size` rather than replacing disk space and inode monitoring.

## 4. use_temp_path and How Temporary Files Are Written

When receiving an upstream response, Nginx may write temporary data before moving it into a cache file. `use_temp_path` determines where those temporary files reside.

### 4.1. use_temp_path=on

```nginx
proxy_cache_path /var/cache/nginx/proxy
    keys_zone=proxy_cache:32m
    use_temp_path=on;
```

When enabled, temporary files are written to the directory declared by `proxy_temp_path`. This is the default behavior. Nginx then moves the file to the cache path.

If the temporary directory and cache path are on two different filesystems, moving the file may require copying data instead of renaming. For large responses, copying can generate extra I/O.

### 4.2. use_temp_path=off

```nginx
proxy_cache_path /var/cache/nginx/proxy
    keys_zone=proxy_cache:32m
    use_temp_path=off;
```

Temporary files are placed directly inside the cache directory. This can avoid cross-filesystem copies when writing large responses because temporary files and cache files reside on the same filesystem.

`off` is generally a sensible choice when wanting to simplify the cache write path without needing a separate temp path. However, ensure the cache directory has enough space and write permissions for both temporary files and cache objects.

| Condition | Recommendation |
|---|---|
| Temp path and cache path on the same filesystem | Both modes can work; measure actual I/O |
| Two paths on different filesystems | Consider `use_temp_path=off` to avoid copying |
| Want to isolate temp files on a separate volume | Can use `on`, but account for extra capacity and I/O |
| Large responses, heavy cache writes | Measure throughput, latency, and disk write load |

## 5. Choosing Where to Place Cache on the Filesystem

The cache path impacts performance, stability, and operability. Decide based on workload and deployment environment.

| Location | Pros | Considerations |
|---|---|---|
| Dedicated local SSD/NVMe | Fast random I/O, low latency | Capacity, wear, monitoring, and per-node isolated cache |
| Dedicated volume/block device | Easy capacity limiting and isolation from root filesystem | Must be mounted before Nginx starts |
| Persistent volume in container | Cache can survive container replacement | Depends on storage class and latency |
| Ephemeral disk | Can be cheap and fast; no need to retain cache across restarts | Cache lost on instance replacement or pod reschedule |
| NFS/shared filesystem | Can share data in some architectures | Latency, locking, semantics, and failover need thorough testing |

Local cache on SSD/NVMe is usually a good starting point. Each node builds its own cache, reducing dependence on network storage; in return, new nodes may need time to warm up their cache.

Do not assume the shared-memory zone syncs across multiple machines. If multiple nodes share one NFS cache directory, test filesystem semantics, file locking, latency, failover, and cache manager/loader behavior. This is not an automatic distributed cache.

### 5.1. Separating cache from document root and root filesystem

An easy-to-manage layout:

```text
/var/cache/nginx/
└── api/
    └── cache files...

/var/log/nginx/
└── access.log
    error.log

/srv/www/site/public/
└── static website files
```

The cache should sit on a separately monitorable volume or mount point. Do not place the cache directory inside the document root; cache files are not public content and accidentally mapping them to URLs can leak stored responses.

Avoid small system partitions where logs or other services could run out of space. Cache is regenerable and does not need backing up like a database, but the mount point must be stably managed if cache retention across restarts is desired.

### 5.2. Permissions and mounts

The Nginx worker process needs permission to traverse parent directories, read/write cache files, create subdirectories per `levels`, and access temporary files if using a separate temp path.

The worker user name depends on the package and configuration. Check the actual running process; do not assume every system uses `nginx` or `www-data`.

Check examples:

```bash
ps -eo user,pid,comm | grep nginx
namei -l /var/cache/nginx/api
df -h /var/cache/nginx
df -i /var/cache/nginx
```

`df -h` shows free byte space; `df -i` shows free inodes. A volume can have many GBs left yet run out of inodes if holding too many small files.

Do not use `chmod -R 777` to fix permission errors. Grant least-privilege permissions to the worker user/group and check SELinux/AppArmor if Unix permissions look right yet Nginx still cannot access it.

If the cache path resides on a separate volume, the volume must be mounted before Nginx uses it. In containers, mounts must be ready before the Nginx process starts. If a volume is unmounted, Nginx might write to a directory of the same name on the root filesystem depending on config and permissions; verify mount points at startup and in monitoring.

## 6. Cache Keys and Which Responses Are Cached?

Declaring a zone alone is not enough. A location must enable caching:

```nginx
location /public-api/ {
    proxy_pass http://api_backend;
    proxy_cache api_cache;
}
```

If `proxy_cache_key` is not configured, Nginx uses a default key equivalent to:

```nginx
proxy_cache_key $scheme$proxy_host$request_uri;
```

The default key includes scheme, proxy host, and request URI. `$request_uri` preserves the original URI along with the query string. Thus `/catalog?id=1` and `/catalog?id=2` create different cache entries.

If multiple virtual hosts proxy to one upstream while responses vary by Host, ensure host is distinguished in the key. A custom key might use:

```nginx
proxy_cache_key "$scheme|$host|$request_uri";
```

Do not arbitrarily add or omit query parameters from the key. If a parameter affects the response and is omitted from the key, Nginx may return one request's content to another request.

If responses vary by language, encoding, tenant, or another header, the cache must distinguish variants. Nginx supports handling upstream `Vary` responses; `Vary: *` prevents the response from being cached. Only add dimensions that truly affect the representation and test to avoid cache fragmentation.

### 6.1. Methods and TTL

By default, Nginx caches GET and HEAD. You can declare explicitly:

```nginx
proxy_cache_methods GET HEAD;
proxy_cache_convert_head on;
proxy_cache_valid 200 10m;
proxy_cache_valid 301 302 1h;
proxy_cache_valid 404 30s;
```

`proxy_cache_convert_head` is on by default; HEAD can be converted in a way compatible with the GET cache. Do not cache POST or state-changing methods just to raise the hit rate. Only expand methods if the application has idempotent semantics and key/invalidation are explicitly designed.

`proxy_cache_valid` sets cache duration by status code. If there are no cache directives from upstream, these values determine freshness for the listed statuses. Cache 404s briefly or not at all depending on workload; retaining a 404 too long can mask a newly created object.

### 6.2. Upstream headers

By default, Nginx respects response headers such as:

- `X-Accel-Expires`: cache duration specifically for Nginx.
- `Expires` and `Cache-Control`: freshness and caching directives.
- `Set-Cookie`: responses with cookies may not be stored by default.
- `Vary`: distinguishes representations by request header.

`private`, `no-cache`, `no-store`, and `Vary: *` directives affect whether a response is stored. Do not use `proxy_ignore_headers` to bypass these directives without understanding data and security implications.

`proxy_cache_min_uses 2;` can require a key to be requested multiple times before storing. This helps avoid filling the cache with one-off URLs, but causes initial requests to always reach upstream.

## 7. Bypass and Not Storing Responses

Two directives often need to be used together:

- `proxy_cache_bypass`: do not read and use cache for the request when condition is true; request goes to upstream.
- `proxy_no_cache`: do not write the received response to cache when condition is true.

Example skipping cache for requests with Authorization:

```nginx
location /api/ {
    proxy_pass http://api_backend;

    proxy_cache api_cache;
    proxy_cache_bypass $http_authorization;
    proxy_no_cache $http_authorization;
}
```

If using only `proxy_cache_bypass`, a request with Authorization does not read from cache, yet the upstream response can still be stored. If using only `proxy_no_cache`, the request can still receive a stale cached response. For personal data, both behaviors are needed.

A map can be declared in the `http` context:

```nginx
map $http_authorization $skip_authorized_cache {
    default 1;
    ""      0;
}
```

Then use `$skip_authorized_cache` for both directives. If the application uses session cookies, add conditions based on the exact authentication cookie name of the application; do not guess cookie names or skip all cookies if that causes unnecessary cache misses.

Do not cache responses containing per-user data just because the URL looks the same. Be especially careful with profiles, transaction histories, shopping carts, user permissions, per-tenant responses, and responses with session cookies. The safe default is not to cache sensitive responses.

## 8. Cache Stampede, Stale, and Revalidation

When a key is missing or just expired, multiple concurrent requests may hit the backend together. This phenomenon is commonly called a cache stampede. The `proxy_cache_lock on;` directive allows one request to fetch the object while other requests with the same key wait for the cached result.

### 8.1. Cache lock

`proxy_cache_lock on` allows one request to fetch the object while other requests sharing the key wait for the cache result:

```nginx
location /catalog/ {
    proxy_pass http://catalog_backend;
    proxy_cache catalog_cache;

    proxy_cache_lock on;
    proxy_cache_lock_timeout 5s;
    proxy_cache_lock_age 10s;
}
```

`proxy_cache_lock_timeout` limits how long a request waits for the lock. `proxy_cache_lock_age` allows another request to begin fetching the object if the lock-holding request takes longer than the specified time. Locking reduces upstream load but does not replace capacity planning.

### 8.2. Serving stale when the backend errors

```nginx
location /catalog/ {
    proxy_pass http://catalog_backend;
    proxy_cache catalog_cache;

    proxy_cache_use_stale
        error
        timeout
        invalid_header
        updating
        http_500
        http_502
        http_503
        http_504;
}
```

Nginx can return an existing stale response when the corresponding conditions occur. `updating` allows serving stale while another request is updating the object.

A stale response is outdated data. Use it only when business requirements tolerate update delay; do not use it for payment status, exact inventory, access permissions, or data requiring immediate consistency.

### 8.3. Background update

```nginx
proxy_cache_background_update on;
proxy_cache_use_stale updating error timeout http_500 http_502 http_503 http_504;
```

`proxy_cache_background_update on` allows Nginx to launch a background subrequest to update a stale object while the client can receive a stale response under the `updating` policy.

### 8.4. Revalidation

```nginx
proxy_cache_revalidate on;
```

`proxy_cache_revalidate on` allows Nginx to use conditions such as `If-Modified-Since` and `If-None-Match` when a cached object expires freshness but has a validator. If content has not changed, upstream can return 304 and Nginx continues using the existing cached body.

Revalidation still requires a request to upstream. It differs from a full cache hit where Nginx returns a response without contacting the backend.

## 9. Cache Manager, Loader, and Cache Status

Nginx has background processes:

- **Cache manager:** checks limits like `max_size` and `inactive`, then cleans up cache files as needed.
- **Cache loader:** after Nginx starts, reads cache file metadata on disk to populate necessary state into the shared-memory zone.

The `manager_files`, `manager_sleep`, `manager_threshold`, `loader_files`, `loader_sleep`, and `loader_threshold` parameters tune processing cadence. Only tune them after observing file counts, cache warm-up time, and I/O load; defaults are usually a good starting point.

The `$upstream_cache_status` variable shows the cache processing result. A response header can be added in test environments:

```nginx
location /catalog/ {
    proxy_pass http://catalog_backend;
    proxy_cache catalog_cache;
    add_header X-Cache-Status $upstream_cache_status always;
}
```

| Status | Meaning |
|---|---|
| `MISS` | No matching object; Nginx calls upstream |
| `HIT` | Response retrieved from cache |
| `BYPASS` | Bypass condition prevented reading cache |
| `EXPIRED` | Object exceeded freshness; Nginx re-processes with upstream |
| `STALE` | Nginx returned old object per stale policy |
| `UPDATING` | Stale object returned while updating |
| `REVALIDATED` | Upstream confirmed object unchanged and cache reused |

Diagnostic headers are useful in labs, but consider removing or restricting them in production if you do not want to expose infrastructure details. Do not log Authorization tokens, cookies, or sensitive payloads.

Access log example:

```nginx
log_format cache_diag
    '$remote_addr "$request" status=$status '
    'cache=$upstream_cache_status '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'response_time=$upstream_response_time '
    'request_time=$request_time';

access_log /var/log/nginx/cache_access.log cache_diag;
```

If status is always MISS, check whether the key changes by query, cookies/headers, response headers, TTL, or request method.

## 10. Choosing Storage by Deployment Scale

### 10.1. Single Nginx node

A single node can use local SSD:

```nginx
proxy_cache_path /var/cache/nginx/api
    levels=1:2
    keys_zone=api_cache:32m
    inactive=30m
    max_size=8g
    use_temp_path=off;
```

Advantages are a short read/write path and no need for network storage services. On node restart, cache files may remain on disk and the loader restores metadata per Nginx mechanisms. If the node is replaced or the disk wiped, the cache cold-starts; the backend must withstand the initial miss burst.

### 10.2. Multiple Nginx nodes

```text
                 Load balancer
                 /           \
                v             v
          Nginx node A   Nginx node B
          local cache    local cache
                |             |
                +------v------+
                   API backend
```

Each node has its own local cache and shared-memory zone. A request may MISS on node A yet HIT on node B. This is normal behavior when cache is not shared.

Consistent routing or per-node cache warming can be used to improve the hit ratio, but you must weigh load distribution, node failure, and topology. Do not treat local cache as an authoritative data source.

### 10.3. Containers and Kubernetes

- Use explicit volumes/mount paths for cache.
- If cache can be lost across restarts, use bounded and monitored ephemeral storage.
- If cache must persist across container replacements, choose a persistent volume and test latency/throughput.
- Set appropriate resource limits for ephemeral disk and keys_zone memory.
- Ensure the container worker UID/GID has write permissions to the volume.
- Ensure the volume is mounted before Nginx runs.

In Kubernetes, Pod-local cache is usually lost when a Pod is replaced or rescheduled. That can be a suitable choice since cache is regenerable; ensure the backend has enough capacity to handle cold caches.

### 10.4. Capacity planning

To choose `max_size`, estimate object count, response sizes, TTL, data change rate, percentage of cacheable requests, temporary file space, and safety headroom for the cache manager.

If average responses are small yet there are millions of URLs with distinct queries, metadata and inodes can become bottlenecks before byte capacity. If responses contain many large files, throughput and disk capacity matter more than key count. Measure the actual workload.

## 11. Complete Configuration and Testing Lab

Example for a public catalog API:

```nginx
http {
    proxy_cache_path /var/cache/nginx/catalog
        levels=1:2
        keys_zone=catalog_cache:64m
        inactive=45m
        max_size=15g
        use_temp_path=off;

    upstream catalog_backend {
        server 10.0.0.11:9000;
        server 10.0.0.12:9000;
    }

    server {
        listen 443 ssl;
        http2 on;
        server_name api.example.test;

        ssl_certificate     /etc/nginx/tls/api-fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/api.key;

        location /catalog/ {
            proxy_pass http://catalog_backend;
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_cache catalog_cache;
            proxy_cache_key "$scheme|$host|$request_uri";
            proxy_cache_methods GET HEAD;
            proxy_cache_valid 200 10m;
            proxy_cache_valid 404 30s;

            proxy_cache_lock on;
            proxy_cache_revalidate on;
            proxy_cache_use_stale error timeout updating http_500 http_502 http_503 http_504;
            proxy_cache_background_update on;

            proxy_cache_bypass $http_authorization;
            proxy_no_cache $http_authorization;

            add_header X-Cache-Status $upstream_cache_status always;
        }
    }
}
```

Before using this configuration, verify that the cache path sits on a volume with sufficient space, workers have read/write permissions, the backend returns only publicly shareable data, response headers align with TTL, the key distinguishes host/scheme/query, and hit/miss/bypass/stale have been tested.

`http2 on;` depends on the frontend Nginx version. In older versions, the syntax to enable HTTP/2 may differ; the caching mechanism does not depend on how HTTP/2 is declared.

### 11.1. Lab: creating a cache zone and request-counting backend

This lab uses a Node.js request-counting backend, Nginx proxy cache, and curl. Commands are hands-on guidance; they were not executed in a live environment while authoring the lesson.

Create the lab directory:

```bash
mkdir -p /tmp/nginx-cache-lab/cache
```

Run the request-counting backend:

```bash
node -e '
const http = require("http");
let count = 0;

http.createServer((req, res) => {
  count += 1;
  res.writeHead(200, {
    "Content-Type": "application/json",
    "Cache-Control": "public, max-age=20"
  });
  res.end(JSON.stringify({
    backend_requests: count,
    path: req.url,
    authenticated: Boolean(req.headers.authorization)
  }) + "\n");
}).listen(19000, "127.0.0.1", () => {
  console.log("cache lab backend on 127.0.0.1:19000");
});
'
```

The backend increments a counter each time it receives a request and returns `Cache-Control` allowing 20-second caching. It serves loopback only and implements no real authentication.

In the `http` context, declare:

```nginx
proxy_cache_path /tmp/nginx-cache-lab/cache
    levels=1:2
    keys_zone=lab_cache:10m
    inactive=2m
    max_size=100m
    use_temp_path=off;

upstream cache_lab_backend {
    server 127.0.0.1:19000;
}

server {
    listen 127.0.0.1:18080;
    server_name cache-lab.test;

    location /api/ {
        proxy_pass http://cache_lab_backend;

        proxy_cache lab_cache;
        proxy_cache_key "$scheme|$host|$request_uri";
        proxy_cache_methods GET HEAD;
        proxy_cache_valid 200 20s;
        proxy_cache_lock on;

        proxy_cache_bypass $http_authorization;
        proxy_no_cache $http_authorization;

        add_header X-Cache-Status $upstream_cache_status always;
    }
}
```

Test and reload:

```bash
sudo nginx -t
sudo nginx -s reload
sudo ss -ltnp | grep -E ':18080|:19000'
```

Only reload when `nginx -t` succeeds. If Nginx runs inside a container, `127.0.0.1` inside the container does not by default point to the host or another backend container.

Send the same request multiple times:

```bash
curl -i http://127.0.0.1:18080/api/items?id=1
curl -i http://127.0.0.1:18080/api/items?id=1
curl -i http://127.0.0.1:18080/api/items?id=1
```

Expect the first request to have `X-Cache-Status: MISS` and body `backend_requests: 1`. Subsequent requests have `HIT` and the body retains the same counter. Query `id=2` creates a different key and thus MISSes.

Test bypass:

```bash
curl -i -H 'Authorization: Bearer lab-token' \
  'http://127.0.0.1:18080/api/items?id=1'
```

The request with Authorization reaches the backend and does not pull the response from cache. Afterward, send a request without Authorization again; the previously cached public object can still return HIT. The response with Authorization was not saved because both `proxy_cache_bypass` and `proxy_no_cache` are configured.

Observe TTL expiration:

```bash
sleep 22
curl -i 'http://127.0.0.1:18080/api/items?id=1'
```

Nginx processes the freshness-expired object with upstream. Status can be `EXPIRED` or `MISS` depending on the situation and whether the object is still retained in cache.

Clean up the lab: stop the backend with `Ctrl+C`, remove only the lab server block and cache path directive, run `nginx -t`, and reload a valid configuration. Delete only the lab directory you created once no configuration references it; do not delete production cache paths.

## 12. Common Errors and Diagnostics

| Symptom | Possible Cause | How to Check |
|---|---|---|
| `unknown directive "proxy_cache_path"` | Placed in wrong context or binary lacks HTTP proxy module | Check `nginx -V`, placement in `http`, and `nginx -t` |
| Cache zone does not exist | Wrong zone name or `proxy_cache_path` not loaded | Compare `keys_zone` and `proxy_cache` |
| Permission denied | Worker lacks traverse/write permission or SELinux/AppArmor blocks | `namei -l`, process user, and error log |
| Cache path missing after restart | Mount not ready or directory on ephemeral storage | Check mounts, startup order, and volume |
| Disk full despite max_size | Manager cleans asynchronously, temp files, or other data consuming space | `df -h`, `df -i`, temp path, and manager |
| Always MISS | Key varies, response non-cacheable, TTL expired, or request bypassed | Cache status, key, method, headers, and TTL |
| User A's response appears for User B | Key/policy fails to distinguish private data | Bypass auth/session, audit key and response |
| Backend overloaded during cold start | Empty cache or many simultaneous misses | Cache lock, controlled warm-up, and capacity |
| Old response returned when backend errors | Stale policy permits serving old data | Check whether business logic accepts stale data |
| Shared memory zone full | Too many keys relative to zone size | Object count and keys_zone capacity |

### Diagnostic workflow

1. Run `nginx -t` to confirm directives and context.
2. Use `nginx -T` to view the actual loaded `proxy_cache_path` and `proxy_cache`.
3. Check filesystem mount, byte space, inodes, and worker permissions.
4. Inspect `X-Cache-Status` or `$upstream_cache_status`.
5. Compare cache key, method, query, Authorization/cookie, and response headers.
6. Verify TTL from `proxy_cache_valid`, `Cache-Control`, `Expires`, or `X-Accel-Expires`.
7. If the backend errors, check the stale policy and confirm whether old data is permitted to be served.

`nginx -t` validates configuration syntax; it does not prove the cache path has sufficient space, the backend is healthy, or responses are cached accurately per business logic.

## 13. Self-Check Exercises

### Exercise 1 — Context of proxy_cache_path

Can `proxy_cache_path` be declared inside `location /api/`?

**Answer:** No. This directive belongs to the `http` context; `proxy_cache` is the directive used inside a location to select a zone.

### Exercise 2 — Two storage locations

Does `keys_zone=api_cache:64m` mean response bodies are stored in 64 MB of RAM?

**Answer:** No. It is shared memory holding keys and metadata. Response bodies reside in cache files on the filesystem.

### Exercise 3 — TTL and inactive

An object has a 24-hour TTL but is not accessed for 60 minutes; `inactive=60m`. What can happen?

**Answer:** The cache manager can delete the object due to inactivity, even though the freshness TTL has not expired. Inactive and TTL are two separate concepts.

### Exercise 4 — max_size

Does `max_size=10g` guarantee the filesystem will never exceed 10 GB?

**Answer:** No. The cache manager cleans up in the background so actual usage can exceed the limit temporarily; filesystem-level monitoring and quotas are needed.

### Exercise 5 — use_temp_path

Why consider `use_temp_path=off`?

**Answer:** Temporary files are written directly into the cache directory, which can avoid copying when the temp path and cache path sit on two different filesystems.

### Exercise 6 — Cache key and query string

With a key containing `$request_uri`, do two requests `/items?id=1` and `/items?id=2` share the same cache entry?

**Answer:** No. The query string is part of the request URI, so they generate different keys.

### Exercise 7 — Bypass and no_cache

Why are both `proxy_cache_bypass` and `proxy_no_cache` typically configured for Authorization?

**Answer:** Bypass prevents reading responses from cache; no_cache prevents storing responses received from upstream. Missing either one can produce undesirable behavior.

### Exercise 8 — Cache stampede

Multiple concurrent requests simultaneously MISS the same key. Which directive helps reduce duplicate requests to the backend?

**Answer:** `proxy_cache_lock on;` combined with appropriate timeout/age.

### Exercise 9 — Stale response

Should `proxy_cache_use_stale` be used for an API returning account balances?

**Answer:** Usually no. Outdated data can cause wrong decisions; stale is appropriate only when business logic accepts the delay and risks have been assessed.

### Exercise 10 — Multiple proxy nodes

Does Nginx node A's shared-memory zone automatically sync with node B?

**Answer:** No. Each Nginx instance has its own shared memory; local caches can differ across nodes.

### Exercise 11 — Response with Set-Cookie

Should `Set-Cookie` be ignored in order to cache every response?

**Answer:** No. The header can indicate a session or personal data; ignoring it can cause data leakage across users.

### Exercise 12 — Checking HIT

Which variable indicates a request retrieved its response from cache?

**Answer:** `$upstream_cache_status`; a value of `HIT` indicates the response was retrieved from cache.

## 14. Checklist and References

Before enabling proxy cache, verify:

- [ ] `proxy_cache_path` is declared in the `http` context.
- [ ] The `keys_zone` name matches `proxy_cache` in the location.
- [ ] Shared-memory metadata and cache files on disk are distinguished.
- [ ] `levels` fits the object count and filesystem.
- [ ] `inactive` is understood as unaccessed time, not freshness TTL.
- [ ] `max_size` and free filesystem space are monitored separately.
- [ ] `use_temp_path` is chosen based on temp path and cache path locations.
- [ ] Cache path sits on an appropriate mount, not inside the document root.
- [ ] Workers have least-privilege permissions to read/write and create subdirectories.
- [ ] Byte space, inodes, I/O, and cache loader/manager are monitored.
- [ ] Cache key distinguishes scheme, host, URI, query, and variants affecting the response.
- [ ] Personalized responses or those with Authorization/session are bypassed and not stored.
- [ ] TTL aligns with `Cache-Control`, `Expires`, and business requirements.
- [ ] Cache lock, stale, and background update are enabled only when appropriate.
- [ ] Tested HIT, MISS, BYPASS, TTL expiration, and backend errors.
- [ ] Evaluated cold start when a node or volume is replaced.
- [ ] `nginx -t` succeeds before reloading.

References:

- [Nginx — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_cache_path`, `proxy_cache`, cache key, TTL, bypass, stale, lock, and revalidation.
- [Nginx — proxy cache overview](https://docs.nginx.com/nginx/admin-guide/content-cache/content-caching/): content cache design and deployment examples.
- [Nginx — ngx_http_core_module](https://nginx.org/en/docs/http/ngx_http_core_module.html): contexts, filesystem, and core configuration.
- [Linux — df](https://man7.org/linux/man-pages/man1/df.1.html): checking block space and inode usage.

**Remember:** `proxy_cache_path` creates a storage area consisting of a shared-memory zone for keys/metadata and a filesystem directory for response bodies. Choose the path based on I/O speed, capacity, mount lifecycle, and worker permissions; use `keys_zone`, `levels`, `inactive`, `max_size`, and `use_temp_path` to control the cache. Then, `proxy_cache` in location decides which requests use that zone. A cache should only store safely shareable responses, with keys and TTLs accurately reflecting what the backend returns.
