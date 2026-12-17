# Distinguishing open_file_cache from HTTP Response Caching

## 1. Two Caches Solving Two Different Problems

Nginx can serve static files directly from the filesystem and can also act as a reverse proxy for HTTP backends. Both cases can use caching, yet the stored data and optimization goals are completely different.

~~~mermaid
flowchart TD
    C["HTTP client"] --> N["Nginx"]
    N --> S{"Where is request handled?"}
    S -->|"Local file"| F["Filesystem"]
    F --> OF["open_file_cache"]
    OF --> M["File descriptor + metadata\nsize, mtime, directory, lookup errors"]
    F --> D["File bytes"]
    D --> C
    S -->|"HTTP upstream"| U["HTTP backend"]
    U --> PC["proxy_cache"]
    PC --> R["HTTP response\nstatus, headers, body"]
    R --> C
~~~

**open_file_cache** caches metadata about files Nginx accesses. It can hold open file descriptors, file sizes, modification times, directory existence info, and certain lookup errors. The goal is to reduce repeated file-open and metadata-stat operations when Nginx serves static content.

**proxy_cache** caches HTTP responses received from upstreams via the HTTP proxy module. It stores cache metadata in a shared memory zone and persists cached responses as files on disk. When a subsequent request matches a cache key and the entry remains valid, Nginx can return the stored response without calling the backend.

The two mechanisms do not replace one another:

- Local files served by Nginx can benefit from **open_file_cache**.
- HTTP responses from backends can be stored by **proxy_cache**.
- **open_file_cache does not store file bodies or HTTP responses**.
- **proxy_cache is not a mechanism for keeping local static file descriptors open**.

This lesson belongs to the **Static Content** chapter of the **NETWORK_PROXY_NGINX** module: practicing Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS; extending into caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting errors in front of backends.

### Learning Objectives

After this lesson, you will be able to:

1. Describe what data `open_file_cache` retains and its benefits when serving local files.
2. Distinguish a file descriptor/metadata cache from an HTTP body cache.
3. Explain the roles of `max`, `inactive`, `valid`, `min_uses`, and `errors`.
4. Configure `open_file_cache` for a location serving static assets.
5. Explain `proxy_cache_path`, `keys_zone`, cache keys, TTL, and cache status.
6. Distinguish `proxy_cache_bypass` from `proxy_no_cache`.
7. Design safe cache policies for public responses and requests carrying `Authorization`/cookies.
8. Understand cache locks, stale responses, background updates, and revalidation.
9. Distinguish Nginx caches from the OS page cache and browser/CDN caches.
10. Practice verifying static files and upstream responses with Nginx and Node.js.

## 2. What Does open_file_cache Retain?

The Nginx HTTP core module provides the `open_file_cache` directive. Per Nginx documentation, this cache can store:

- Open file descriptors.
- File sizes.
- File modification times.
- Information on directory existence.
- File lookup errors such as file not found or permission denied; caching errors requires enabling `open_file_cache_errors` explicitly.

Example:

~~~nginx
http {
    open_file_cache max=1000 inactive=30s;
    open_file_cache_valid 20s;
    open_file_cache_min_uses 2;
    open_file_cache_errors on;

    server {
        listen 80;
        server_name static.example.com;
        root /srv/www;

        location /assets/ {
            try_files $uri =404;
        }
    }
}
~~~

When a client requests `/assets/app.css`, Nginx resolves the local file path, checks the metadata/file-descriptor cache, and reads contents from the filesystem to send. If a matching entry remains valid in cache, Nginx can skip repeated `open`/`stat` operations.

**File contents are still read and sent to the client.** `open_file_cache` does not retain the bytes of `app.css` in a separate HTTP response cache, does not key by URL, and does not emit `HIT`/`MISS` headers like `proxy_cache`.

### 2.1. What Is a File Descriptor?

A file descriptor is an identifier assigned by the operating system to a process when it opens a file. Nginx can reuse that descriptor to read the file instead of reopening the pathname repeatedly.

Conceptual illustration:

~~~text
Without open_file_cache:
Request 1 -> open(path) -> fstat -> read -> close
Request 2 -> open(path) -> fstat -> read -> close
Request 3 -> open(path) -> fstat -> read -> close

With open_file_cache:
Request 1 -> open(path) -> read metadata -> retain descriptor
Request 2 -> reuse cached entry while valid
Request 3 -> reuse cached entry while valid
After validation/inactive interval -> revalidate or evict entry
~~~

Exact syscalls and descriptor lifecycles depend on OS, Nginx version, and file delivery path. This model illustrates the goal of avoiding repeated lookups/opens, not a guarantee that every request skips every syscall.

### 2.2. Metadata Is Not File Contents

Metadata tells Nginx whether the file exists, how large it is, and when it was last modified. Nginx must still read the file's bytes to produce the response, unless those bytes are already held in RAM by the OS page cache.

Thus, all of these can operate concurrently:

- `open_file_cache` reduces file descriptor and metadata lookup work.
- OS page cache retains file data pages in RAM.
- `sendfile` optimizes transferring bytes from file to socket.
- Browser cache stores responses client-side per `Cache-Control`/`Expires`.

Each mechanism has its own purpose and lifecycle.

## 3. open_file_cache Directives

### 3.1. open_file_cache

Syntax:

~~~nginx
open_file_cache off;
open_file_cache max=1000 inactive=30s;
~~~

| Parameter | Meaning |
| --- | --- |
| `off` | Disables `open_file_cache`. |
| `max=N` | Maximum number of entries retained in the cache. |
| `inactive=time` | Duration an entry can go unaccessed before eviction; defaults to 60 seconds. |

When entry count exceeds `max`, Nginx evicts least-recently-used entries via LRU. This limits entry count, not byte storage size in MB/GB.

Example:

~~~nginx
open_file_cache max=5000 inactive=60s;
~~~

This allows up to 5,000 entries and evicts entries unused for 60 seconds. Appropriate values depend on active file count, worker count, descriptor limits, and workload.

### 3.2. open_file_cache_valid

Syntax:

~~~nginx
open_file_cache_valid 30s;
~~~

Sets the interval after which entries in `open_file_cache` must be revalidated. Defaults to 60 seconds.

Validation concerns the cached file information, such as metadata or lookup status. It is not an HTTP response TTL and does not mean Nginx caches response bodies for 30 seconds.

Example:

~~~nginx
open_file_cache_valid 10s;
~~~

Nginx re-checks entries on a 10-second validation cycle. A longer interval reduces repeated lookups at the cost of holding stale metadata longer before the next check. A shorter interval detects changes sooner at higher stat overhead.

### 3.3. open_file_cache_min_uses

Syntax:

~~~nginx
open_file_cache_min_uses 2;
~~~

Sets the minimum number of accesses within the `inactive` window required for a file descriptor to remain cached. Defaults to 1.

For example, `2` means a file must be accessed at least twice within the `inactive` period for its descriptor to stay cached under this policy. This helps when a site has many rarely accessed files and you want to cache only frequently requested ones.

This is not a minimum request threshold for storing responses in `proxy_cache`. Both mechanisms have distinct directives and act on different objects.

### 3.4. open_file_cache_errors

Syntax:

~~~nginx
open_file_cache_errors on;
~~~

Defaults to `off`. When enabled, Nginx also caches file lookup errors such as:

- File not found.
- Permission denied.
- Other lookup failures.

This reduces repeated failed lookups, such as continuous requests to a non-existent URL. However, there is a consequence: a newly created file or newly fixed file permissions may not be recognized immediately until the error entry is revalidated.

Example:

~~~nginx
open_file_cache max=2000 inactive=30s;
open_file_cache_valid 5s;
open_file_cache_min_uses 2;
open_file_cache_errors on;
~~~

When enabling error caching, understand your validation interval and file publishing workflow. If a deployment writes a new file right after a lookup failure occurred, check when the entry revalidates before concluding Nginx cannot see the file.

### 3.5. Permitted Contexts

`open_file_cache`, `open_file_cache_valid`, `open_file_cache_min_uses`, and `open_file_cache_errors` may be placed in:

- `http`
- `server`
- `location`

You can set a baseline policy at `http` or `server`, then tune specific static locations. Do not place them inside `stream`, as they belong to the HTTP core module.

## 4. A Static Content Configuration Using open_file_cache

Example:

~~~nginx
http {
    server {
        listen 80;
        server_name static.example.com;
        root /srv/www/site;

        open_file_cache max=10000 inactive=60s;
        open_file_cache_valid 30s;
        open_file_cache_min_uses 2;
        open_file_cache_errors on;

        location /assets/ {
            try_files $uri =404;
            expires 1h;
        }

        location / {
            try_files $uri $uri/ =404;
        }
    }
}
~~~

When a client calls `/assets/app.css`:

1. Nginx maps the URI to a local path under `root`.
2. Nginx checks the `open_file_cache` entry if enabled.
3. If needed, Nginx revalidates metadata/descriptor per policy.
4. Nginx reads the file contents.
5. Nginx returns the response to the client.

The `expires 1h` directive in `location /assets/` sets `Expires` and `Cache-Control` headers for **client caching**. It does not configure `open_file_cache` and sets no TTL for `proxy_cache`.

### 4.1. What Happens When a Static File Is Updated?

`open_file_cache` holds file metadata. If the file on disk changes, Nginx must revalidate the entry to update its information. Before validation occurs, cached metadata/descriptors may not reflect the latest state at that pathname.

For static deployments, prefer versioned/hashed filenames:

~~~text
/assets/app.4f92a1.css
/assets/logo.91bd02.svg
/assets/main.7a02ce.js
~~~

When content changes, publish a new URL. Browsers and CDNs can cache hashed filenames long-term because new URLs denote new content, reducing reliance on purging old URLs.

If overwriting files at the same pathname, choose an `open_file_cache_valid` aligned with update tolerances and test actual deployment behavior. Never assume modifying a file on disk immediately forces every worker to drop its cached entry.

### 4.2. Caching 404 Errors and File Publishing

Suppose a user requests `/assets/new.css` before the file is published. With `open_file_cache_errors on`, the lookup failure may be cached. When deployment creates `new.css` moments later, Nginx can keep returning the cached error until revalidation.

Mitigations:

- Publish asset files before referencing their URLs in pages.
- Use versioned filenames instead of overwriting old pathnames.
- Tune `open_file_cache_valid` to acceptable propagation lag.
- Review error caching if files are generated dynamically or published in stages.

Never disable caching globally just to fix one 404 URL; first check file paths, permissions, symlinks, `root`/`alias`, and validation timing.

## 5. What Does proxy_cache Store?

`proxy_cache` belongs to the HTTP proxy module. It caches **responses from HTTP upstreams** so Nginx can serve them to future matching requests.

~~~mermaid
sequenceDiagram
    participant C1 as Client 1
    participant N as Nginx
    participant B as HTTP backend
    participant C2 as Client 2
    C1->>N: GET /catalog
    N->>N: Cache MISS
    N->>B: Proxy request
    B-->>N: HTTP response + body
    N->>N: Store response in cache
    N-->>C1: Response
    C2->>N: GET /catalog
    N->>N: Cache HIT
    N-->>C2: Cached response
~~~

`proxy_cache` has two primary storage components:

- **Shared memory zone:** stores cache keys and metadata for fast lookup.
- **Cache files on the filesystem:** stores cached responses, including headers/body in Nginx's cache format.

Example cache path declaration:

~~~nginx
http {
    proxy_cache_path /var/cache/nginx/api
        levels=1:2
        keys_zone=api_cache:20m
        max_size=2g
        inactive=30m
        use_temp_path=off;
}
~~~

Parameters:

| Parameter | Meaning |
| --- | --- |
| `path` | Directory storing cache files. |
| `levels` | Subdirectory hierarchy depth for distributing cache files. |
| `keys_zone` | Name and size of the shared memory zone storing keys/metadata. |
| `max_size` | Maximum disk cache size enforced by the cache manager. |
| `inactive` | Entries unaccessed for this duration can be evicted even if still fresh. |
| `use_temp_path=off` | Writes temporary files directly in the configured cache filesystem/path, avoiding cross-filesystem moves. |

**inactive is not a freshness TTL.** A response can still be fresh per `Cache-Control` yet be evicted if unaccessed during the `inactive` period. Conversely, expired responses can remain on disk for revalidation or stale-serving policies.

### 5.1. keys_zone Does Not Store Bodies

For example, `keys_zone=api_cache:20m` does not mean Nginx caches at most 20 MB of response bodies. It is the shared memory region storing keys/metadata for lookups. Response bodies are stored as cache files under `path`.

Increasing `keys_zone` accommodates more cache keys, but does not replace `max_size` or filesystem capacity. Monitor memory, disk space, and the cache manager.

### 5.2. max_size and inactive

`max_size` caps total disk cache usage managed by the cache manager. When exceeded, the cache manager evicts least-recently-used entries to bring size back down.

`inactive` sets the idle duration before eviction regardless of response freshness.

Never set `max_size` higher than real filesystem capacity without leaving headroom for logs, temporary files, other caches, and OS operations.

## 6. Basic proxy_cache Configuration

Simple configuration:

~~~nginx
http {
    proxy_cache_path /var/cache/nginx/api
        levels=1:2
        keys_zone=api_cache:20m
        max_size=2g
        inactive=30m;

    upstream api_backend {
        server 127.0.0.1:8081;
    }

    server {
        listen 80;
        server_name api.example.com;

        location /catalog/ {
            proxy_pass http://api_backend;

            proxy_cache api_cache;
            proxy_cache_key "$scheme$host$request_uri";
            proxy_cache_methods GET HEAD;
            proxy_cache_valid 200 5m;
            proxy_cache_valid 404 30s;

            add_header X-Cache-Status $upstream_cache_status always;
        }
    }
}
~~~

In this example:

1. `proxy_cache_path` creates the cache zone and storage path.
2. `proxy_cache api_cache` enables caching in the location.
3. `proxy_cache_key` constructs the response identifier.
4. `proxy_cache_valid` sets cache durations by status code when upstreams do not supply higher-precedence cache policies.
5. `X-Cache-Status` exposes cache state in responses for inspection.

This configuration is a learning example. For production APIs, verify public/private responses, authentication, cookies, tenants, and varying headers before enabling caching.

## 7. Cache Key: Which Two Requests Share the Same Response?

The cache key determines which cached response can be reused. A common key:

~~~nginx
proxy_cache_key "$scheme$host$request_uri";
~~~

This key includes:

- HTTP/HTTPS scheme.
- Requested `Host`.
- URI including query string.

If the backend returns different content by language, tenant, header, or cookie, the key must distinguish those variants or rely on proper `Vary` handling. Never let user A's response be served to user B merely because URLs match.

For example, if the backend varies responses by `Accept-Language`:

~~~http
Vary: Accept-Language
~~~

Nginx processes `Vary` to separate cache variants by the corresponding request header. Still, inspect response headers and cache keys in real environments; never strip `Vary` to inflate hit ratios when contents genuinely differ.

### 7.1. Query Strings and Cache Fragmentation

URLs:

~~~text
/catalog?page=1
/catalog?page=2
/catalog?page=1&utm_source=mail
~~~

produce separate cache keys if the key includes the full request URI. Tracking parameters that do not alter content can lower cache hit rates.

Normalize or strip query parameters only when certain they never affect the response. Never strip parameters controlling business logic, pagination, filtering, tenants, or authorization.

### 7.2. Cookies and Authorization

Responses may depend on session cookies or the `Authorization` header. If keys fail to distinguish users and caching still serves responses, private data can leak across users.

A safe baseline often bypasses caching whenever credentials are present:

~~~nginx
proxy_cache_bypass $http_authorization $cookie_session;
proxy_no_cache      $http_authorization $cookie_session;
~~~

These two directives have distinct roles:

- `proxy_cache_bypass`: skips reading a cached response for matching requests.
- `proxy_no_cache`: prevents storing the upstream response into cache for matching requests.

Use both so authenticated requests neither read public cached responses nor write personal responses into shared cache. Replace `session` in `$cookie_session` with your application's real cookie name.

Never assume Nginx understands application authorization rules. If responses depend on identity, role, tenant, feature flags, or entitlements, design explicit key isolation or do not cache those responses.

## 8. TTL and Response Headers

### 8.1. proxy_cache_valid

Example:

~~~nginx
proxy_cache_valid 200 302 10m;
proxy_cache_valid 404 1m;
~~~

- HTTP 200 and 302 are cached for 10 minutes.
- HTTP 404 is cached for 1 minute.

If only a duration is given:

~~~nginx
proxy_cache_valid 5m;
~~~

that duration applies to the default status codes supported by the directive: 200, 301, and 302. The `any` parameter applies to all status codes, though use it only when clear policies exist for errors and unexpected responses.

### 8.2. Upstream Response Headers Can Govern Freshness

Nginx inspects response headers to determine cacheability. Note:

- `X-Accel-Expires` can set the response's cache duration.
- Without `X-Accel-Expires`, `Expires` or `Cache-Control` can determine freshness.
- If a response includes `Set-Cookie`, Nginx does not cache it by default.
- If `Vary` is `*`, the response is not cached.
- `Vary` with specific header names partitions cached variants.

Example upstream response:

~~~http
Cache-Control: public, max-age=300
ETag: "catalog-v42"
Vary: Accept-Language
~~~

Nginx can cache the response per header policy and revalidate upon expiration if configured. When responses carry `Set-Cookie` or `Cache-Control: private`/`no-store`, do not override those directives recklessly.

### 8.3. Do Not Confuse expires with proxy_cache_valid

Directive:

~~~nginx
expires 1h;
~~~

typically emits `Expires` and `Cache-Control` headers informing browsers/downstream proxies how long they may retain the response.

Directive:

~~~nginx
proxy_cache_valid 200 5m;
~~~

sets the cache duration inside Nginx's proxy cache when no higher-precedence response header dictates otherwise.

A location can simultaneously serve responses from `proxy_cache` and send `Cache-Control` to browsers. Those are two separate cache layers with potentially different TTLs. Design them so browsers do not retain content longer than the application permits.

## 9. proxy_cache_bypass and proxy_no_cache

This pair of directives is easily confused:

| Directive | Effect | Question It Answers |
| --- | --- | --- |
| `proxy_cache_bypass` | Skips reading/retrieving responses from cache. | May this request use a cached response? |
| `proxy_no_cache` | Prevents saving the current response to cache. | May the received response be written into cache? |

Example:

~~~nginx
location /api/ {
    proxy_pass http://api_backend;

    proxy_cache api_cache;
    proxy_cache_key "$scheme$host$request_uri";

    proxy_cache_bypass $http_authorization $cookie_session;
    proxy_no_cache      $http_authorization $cookie_session;
}
~~~

If you configure only `proxy_cache_bypass` for `Authorization`, Nginx calls the upstream instead of reading cache, yet the returned response is still evaluated for caching. Pair with `proxy_no_cache` using the same condition to prevent storing that response.

Condition variables are considered active when non-empty and not equal to `"0"`. Inspect cookie/header variables and session validation behavior carefully.

### 9.1. Do Not Cache Private Responses in Public Cache

Avoid broad overrides such as:

~~~nginx
proxy_ignore_headers Cache-Control Set-Cookie;
~~~

to force caching responses an upstream marked private. Ignoring cache-control headers risks data leaks or policy violations.

If an API must be cached per tenant/user, design explicit cache keys and isolation, test with two distinct identities, and verify zero cross-user leakage. If isolation cannot be proven, do not cache the response.

## 10. Cache Lock and Thundering Herd

Suppose a popular object just expired. Thousands of simultaneous requests arrive for the same key. If all see `MISS`/`EXPIRED`, Nginx could forward many concurrent requests to the backend to rebuild the same response.

This is a cache stampede or thundering herd.

Use:

~~~nginx
proxy_cache_lock on;
proxy_cache_lock_timeout 5s;
proxy_cache_lock_age 10s;
~~~

With cache lock enabled, one request is allowed upstream to populate a new cache entry for that key. Other concurrent requests for the same key wait for the cached entry to appear or until the lock timeout expires. Once timed out, waiting requests may pass upstream, though their responses are not cached per the directive's defined behavior.

Locking reduces concurrent requests populating one cache key. It is not an application-wide mutex and does not guarantee the backend receives only one request in every edge case.

## 11. Stale Responses, Background Updates, and Revalidation

### 11.1. Serving Stale When Upstreams Fail

An expired cache response can still be helpful if the backend temporarily fails. Example:

~~~nginx
proxy_cache_use_stale error timeout invalid_header
                       http_500 http_502 http_503 http_504;
~~~

This directive allows serving stale entries under the listed error conditions when a stale entry exists. This improves availability during brief backend outages, though clients receive older data.

Enable stale serving only for content whose business logic tolerates staleness. Never serve stale data for real-time requirements like permissions, balances, or transaction states.

### 11.2. Background Updates

~~~nginx
proxy_cache_background_update on;
proxy_cache_use_stale updating error timeout
                       http_500 http_502 http_503 http_504;
~~~

When a cached response expires and stale serving during `updating` is allowed, Nginx can immediately return the stale copy to the client while a background subrequest refreshes the cache.

This lowers client latency on certain workloads. Verify stale policy, response headers, and update behavior against your running Nginx version.

### 11.3. Revalidation with ETag and Last-Modified

~~~nginx
proxy_cache_revalidate on;
~~~

When a cache entry expires, Nginx can issue conditional requests with `If-Modified-Since` or `If-None-Match` if the previous response supplied `Last-Modified` or `ETag`. The upstream can respond `304 Not Modified` to confirm nothing changed; Nginx keeps using the cached representation and refreshes its validity per rules.

Revalidation avoids re-transferring unchanged response bodies. It differs from unconditionally serving stale data without asking the upstream.

## 12. Observing proxy_cache Status

The `$upstream_cache_status` variable reports cache status. Common values:

| Value | Meaning |
| --- | --- |
| `MISS` | No matching response in cache; Nginx fetched from upstream. |
| `HIT` | Response served from cache. |
| `BYPASS` | Request bypassed cache per condition. |
| `EXPIRED` | Entry expired; Nginx must refresh from upstream. |
| `STALE` | Nginx served stale response per stale policy. |
| `UPDATING` | Stale response served during background update. |
| `REVALIDATED` | Entry revalidated with upstream. |

Log example:

~~~nginx
log_format cache_log
    '$remote_addr "$request" status=$status '
    'cache=$upstream_cache_status '
    'request_time=$request_time '
    'upstream_time=$upstream_response_time';

access_log /var/log/nginx/cache-access.log cache_log;
~~~

Or add a response header in a test location:

~~~nginx
add_header X-Cache-Status $upstream_cache_status always;
~~~

Avoid exposing debug headers publicly if they reveal unnecessary topology or operational details. Enable them only in labs or internal environments.

### 12.1. open_file_cache Has No Equivalent HIT/MISS Status

`open_file_cache` is not an HTTP response cache. Nginx does not expose a `HIT`/`MISS` status variable for `open_file_cache` analogous to `$upstream_cache_status`.

Returning identical static bodies across requests does not prove `open_file_cache` is caching bodies. To evaluate `open_file_cache`, observe filesystem workloads, syscalls, latency, and file descriptor behavior; do not look for a `HIT` response header.

## 13. Comparing open_file_cache, proxy_cache, OS Page Cache, and Browser Cache

| Mechanism | Where Stored | Data | Who Reuses It? | Goal |
| --- | --- | --- | --- | --- |
| `open_file_cache` | Nginx internal cache | File descriptors, size, mtime, directory info, optional lookup errors | Nginx serving local files | Reduce lookup/open/metadata operations. |
| `proxy_cache` | Shared memory zone + cache files | HTTP responses from upstream | Nginx proxy | Reduce backend requests and response generation time. |
| OS page cache | Kernel-managed RAM | File data pages | Kernel/processes reading files | Reduce physical storage reads. |
| Browser cache | Client-side memory/disk | HTTP representations and metadata | Browser | Avoid network requests or revalidate with server. |
| CDN/other reverse proxy cache | Edge/proxy cache | HTTP responses | Edge/proxy | Reduce latency and origin load. |

### 13.1. OS Page Cache

The operating system keeps file data pages in RAM after reading them. Subsequent reads of the same file can be served from kernel RAM rather than disk storage.

The OS page cache holds **file bytes**. `open_file_cache` holds **descriptors and metadata**. Both operate concurrently, but they are not the same thing.

### 13.2. sendfile

~~~nginx
sendfile on;
~~~

`sendfile` lets Nginx use the OS's efficient file transfer mechanism under supported conditions. It optimizes sending file bytes to sockets; the directive itself creates no cache and sets no TTL.

### 13.3. Browser Cache and Cache-Control

Example:

~~~nginx
location /assets/ {
    expires 1y;
}
~~~

Nginx emits headers telling clients to cache static assets. Browsers can reuse cached copies without calling Nginx on every request, subject to freshness and cache policies.

For content-hashed filenames, long-term policies can be used:

~~~nginx
location /assets/versioned/ {
    add_header Cache-Control "public, max-age=31536000, immutable";
}
~~~

Use `immutable` only when the URL changes whenever content changes. Overwriting content at the same URL while claiming `immutable` traps browsers on stale versions long-term.

## 14. Which Caches Does a Request Traverse?

A user loading a page may pass through multiple layers:

~~~mermaid
flowchart LR
    B["Browser cache"] --> CDN["CDN cache"]
    CDN --> N["Nginx"]
    N --> L["Local file"]
    N --> P["proxy_cache"]
    P --> O["Origin HTTP backend"]
    L --> N
    O --> P
    P --> N
    N --> CDN
    CDN --> B
~~~

Example loading `/assets/app.hash.css`:

1. Browser checks local cache.
2. If a network request is needed, the CDN checks edge cache.
3. Request reaches Nginx.
4. Nginx looks up the local file; `open_file_cache` accelerates descriptor/metadata lookup.
5. Kernel may serve file bytes from the OS page cache.
6. Nginx returns the response with `Cache-Control` guiding browser/CDN storage.

Example calling `/api/catalog`:

1. Browser/CDN may have their own cached response.
2. Request reaches Nginx.
3. Nginx checks `proxy_cache` by cache key.
4. On `HIT`, returns the stored response.
5. On `MISS`/`EXPIRED`/`BYPASS`, Nginx calls the HTTP backend.
6. Response may be stored if policy permits.
7. Nginx returns the response to the client.

Requests served by browser or CDN caches never reach Nginx. Therefore, Nginx access log counts may be lower than actual user page views.

## 15. Safe Cache Policies for Static and Dynamic Content

### 15.1. Versioned Static Assets

CSS, JavaScript, images, and fonts suit long-term caching when filenames change with content hashes.

~~~nginx
location /assets/ {
    try_files $uri =404;
    expires 1y;
    add_header Cache-Control "public, immutable";
}
~~~

`open_file_cache` can be enabled at the `server` context to reduce metadata lookups. Browser caching is governed by `expires`/`Cache-Control`. These are two separate layers.

### 15.2. Public API Responses

A public catalog may suit `proxy_cache`:

~~~nginx
location /public/catalog/ {
    proxy_pass http://catalog_backend;

    proxy_cache api_cache;
    proxy_cache_key "$scheme$host$request_uri";
    proxy_cache_valid 200 2m;

    proxy_cache_lock on;
    add_header X-Cache-Status $upstream_cache_status always;
}
~~~

Confirm responses are genuinely public and do not vary by cookie, `Authorization`, or hidden identity.

### 15.3. Private API Responses

Example profile or account endpoint:

~~~nginx
location /private/ {
    proxy_pass http://api_backend;

    proxy_cache api_cache;
    proxy_cache_bypass $http_authorization $cookie_session;
    proxy_no_cache $http_authorization $cookie_session;
}
~~~

If an endpoint always returns personal data, it is safest not to enable `proxy_cache` in that location at all. The snippet above illustrates the bypass mechanism; per-user caching requires strict cache key design and security review.

### 15.4. Do Not Cache Every Response

Be cautious with:

- Responses containing `Set-Cookie`.
- Responses with `Cache-Control: private` or `no-store`.
- Responses depending on `Authorization`/session.
- Per-tenant or per-role content.
- Rapidly changing data.
- APIs causing side effects or returning transaction results.
- Non-`GET`/`HEAD` request methods unless governed by an explicit policy.

Caching is a consistency and authorization decision, not merely a performance optimization.

## 16. Lab: Comparing open_file_cache and proxy_cache

The lab uses:

- Nginx HTTP at `127.0.0.1:18080`.
- Node.js HTTP backend at `127.0.0.1:18081`.
- Local static file under `/tmp/nginx-cache-lab`.
- `proxy_cache` with a short 5-second TTL.
- A backend endpoint returning a request counter to observe `MISS` and `HIT`.

**Prerequisites:** a Linux lab machine with Nginx HTTP proxy module, Node.js, and npm; ports 18080/18081 available; permissions to create lab directories and test Nginx configs. Commands apply strictly to the lab and do not modify course files outside the assigned files.

### 16.1. Create the Static File

~~~bash
sudo mkdir -p /tmp/nginx-cache-lab/assets
printf 'body { color: navy; }\n' | sudo tee /tmp/nginx-cache-lab/assets/app.css
~~~

Nginx serves this file directly from the filesystem. It serves as the target for observing `open_file_cache`.

### 16.2. Create an HTTP Backend with a Request Counter

Create directory and `server.js`:

~~~bash
mkdir -p proxy-cache-lab
cd proxy-cache-lab
~~~

~~~javascript
const http = require("node:http");

let hits = 0;

const server = http.createServer((req, res) => {
  hits += 1;

  res.writeHead(200, {
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "public, max-age=5",
    "X-Origin-Hit": String(hits)
  });

  res.end(JSON.stringify({
    path: req.url,
    originHit: hits,
    generatedAt: new Date().toISOString()
  }) + "\n");
});

server.listen(18081, "127.0.0.1", () => {
  console.log("HTTP backend listening on 127.0.0.1:18081");
});
~~~

Run:

~~~bash
node server.js
~~~

The backend serves the same endpoint while incrementing `originHit` on every request that actually reaches Node. `Cache-Control` sets a 5-second freshness window so Nginx can cache responses during that interval.

### 16.3. Nginx Configuration

Add this configuration inside the lab Nginx's `http` context. If the file is included from `nginx.conf` inside `http`, place only the `proxy_cache_path`/`upstream`/`server` directives inside the matching context without nesting another `http` block.

~~~nginx
proxy_cache_path /var/cache/nginx/proxy-lab
    levels=1:2
    keys_zone=lab_cache:10m
    max_size=100m
    inactive=10m
    use_temp_path=off;

upstream cache_lab_backend {
    server 127.0.0.1:18081;
}

server {
    listen 127.0.0.1:18080;
    server_name cache.lab.test;

    root /tmp/nginx-cache-lab;

    open_file_cache max=1000 inactive=30s;
    open_file_cache_valid 10s;
    open_file_cache_min_uses 2;
    open_file_cache_errors on;

    location /assets/ {
        try_files $uri =404;
        expires 1h;
    }

    location /api/ {
        proxy_pass http://cache_lab_backend;

        proxy_cache lab_cache;
        proxy_cache_key "$scheme$host$request_uri";
        proxy_cache_methods GET HEAD;
        proxy_cache_valid 200 5s;

        proxy_cache_bypass $http_authorization $cookie_session;
        proxy_no_cache $http_authorization $cookie_session;

        proxy_cache_lock on;

        add_header X-Cache-Status $upstream_cache_status always;
    }
}
~~~

Notes:

- `open_file_cache` is set in `server` to apply to local files in this virtual server.
- `proxy_cache_path` declares the zone in the `http` context.
- `proxy_cache` is enabled only in `location /api/`.
- Backend responses have `Cache-Control: max-age=5`; `proxy_cache_valid 200 5s` acts as fallback when responses omit higher-precedence cache durations.
- `Authorization` and `session` cookies bypass cache and prevent storing responses.
- `location /assets/` has no `proxy_pass`, so it does not use `proxy_cache`.

The cache directory must be writable by the Nginx worker/cache manager user. Set appropriate permissions for the lab; never grant world-writable permissions in production.

### 16.4. Verify Configuration and Listeners

~~~bash
sudo nginx -t
sudo systemctl reload nginx
sudo ss -ltnp
~~~

Reload only if `nginx -t` passes. In containers without systemd, use your environment's Nginx control command.

Verify Nginx listens on `127.0.0.1:18080` and Node backend listens on `127.0.0.1:18081`.

### 16.5. Test the Local Static File

~~~bash
curl -i http://127.0.0.1:18080/assets/app.css
curl -i http://127.0.0.1:18080/assets/app.css
~~~

Expected:

- Response body is the CSS content.
- `Expires`/`Cache-Control` headers are emitted by `expires 1h`.
- No `X-Cache-Status` from `proxy_cache` appears on the static location.
- Nginx may use `open_file_cache` to reuse metadata/file descriptors.

Two identical responses do not prove `open_file_cache` is caching response bodies. There is no body `HIT`/`MISS` state here.

### 16.6. Test proxy_cache MISS Then HIT

Call the API the first time:

~~~bash
curl -i http://127.0.0.1:18080/api/item
~~~

Expected headers:

~~~text
X-Cache-Status: MISS
X-Origin-Hit: 1
~~~

Call again immediately:

~~~bash
curl -i http://127.0.0.1:18080/api/item
~~~

Expected:

~~~text
X-Cache-Status: HIT
X-Origin-Hit: 1
~~~

Body and `X-Origin-Hit` stay unchanged because Nginx served the second response from `proxy_cache`. The Node backend did not process the second request while the cache entry remained fresh.

### 16.7. Wait for TTL Expiration

Wait over 5 seconds, then call again:

~~~bash
sleep 6
curl -i http://127.0.0.1:18080/api/item
~~~

Expected: response is fetched again from upstream; cache status can be `EXPIRED` or `MISS` depending on entry state; `X-Origin-Hit` increments.

Calling again immediately afterward yields `HIT` with the updated `originHit` value.

### 16.8. Test Bypass with Authorization

~~~bash
curl -i -H 'Authorization: Bearer lab-token' \
  http://127.0.0.1:18080/api/item
~~~

Expected:

- `X-Cache-Status` is `BYPASS`.
- Node backend receives a new request and `originHit` increments.
- The response is not stored in cache per `proxy_no_cache`.

Call again without `Authorization`; Nginx can still return the earlier public entry if still fresh. This demonstrates why both `bypass` and `no_cache` should be verified together in a policy.

The lab backend does not verify tokens or produce personalized content; the header merely simulates the bypass condition. Never use this lab as a production authentication pattern.

### 16.9. Test a Missing Static URL

~~~bash
curl -i http://127.0.0.1:18080/assets/missing.css
~~~

Nginx returns 404. With `open_file_cache_errors on`, lookup failures can be cached per policy. If you subsequently create a file at that pathname, observe how long until the entry revalidates and retry the request. This illustrates negative lookup caching, not `proxy_cache` storing a 404 response.

### 16.10. Inspect Logs and Compare Both Mechanisms

Check Nginx access/error logs and Node backend output:

~~~bash
sudo tail -n 80 /var/log/nginx/access.log
sudo tail -n 80 /var/log/nginx/error.log
~~~

Comparison:

| Test | Data Source | Observable Signal |
| --- | --- | --- |
| `GET /assets/app.css` | Local file | Served by Nginx; no proxy cache status. |
| `GET /api/item` first call | HTTP backend | `MISS` and backend counter increments. |
| `GET /api/item` second call within TTL | `proxy_cache` | `HIT` and backend counter unchanged. |
| `GET /api/item` after TTL | HTTP backend | `EXPIRED`/`MISS` and backend counter increments. |
| `GET /api/item` with `Authorization` | HTTP backend | `BYPASS`; response not stored per `proxy_no_cache`. |
| `GET /assets/missing.css` | Filesystem lookup | `404`; `open_file_cache_errors` can retain lookup failure. |

`open_file_cache` has no `HIT`/`MISS` response header. To measure its performance impact, compare filesystem workloads and serving times under repeated access while holding other variables constant.

### 16.11. Clean Up the Lab

- Remove the test `server` block and `proxy_cache_path` from included configs.
- Run `nginx -t` and reload the right instance.
- Stop the Node.js server.
- Delete cache directories, static assets, and lab folders per test machine policy.
- Confirm loopback listeners 18080/18081 are no longer active.
- Never delete production Nginx caches or content by mistake during cleanup.

## 17. Configuration Errors and Diagnostics

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Static files still read from disk despite `open_file_cache` | `open_file_cache` caches descriptors/metadata, not response bodies. | Distinguish file bytes, OS page cache, and metadata cache. |
| No `X-Cache-Status` for static URL | Location does not use `proxy_cache`. | Check `location` and `proxy_pass`. |
| API hits backend every time | `proxy_cache` not enabled, keys vary, or response uncacheable. | Check zone, key, `Cache-Control`, `Set-Cookie`, `Vary`, and status. |
| Cache `HIT` returns stale data | TTL too long, wrong key, or missing invalidation/revalidation. | Check freshness, `Cache-Control`, `ETag`, `Last-Modified`, and cache key. |
| User A receives User B's response | Cache key/policy fails to distinguish identity or private response cached. | `bypass`/`no_cache`, `Authorization`, cookies, tenant, and `Vary`. |
| `Authorization` request still reads cache | Configured `proxy_no_cache` without `bypass`. | Add `proxy_cache_bypass` for matching condition. |
| Personal response gets cached | Configured `bypass` without `no_cache`. | Add `proxy_no_cache` with matching condition. |
| Concurrent `MISS` floods overload backend | Multiple requests populating one key simultaneously. | Check `proxy_cache_lock` and request concurrency. |
| Entry evicted before TTL expires | `inactive` elapsed or `max_size`/cache manager evicted entry. | Distinguish `inactive` from freshness TTL; check disk/cache manager. |
| Newly created file still 404 briefly | `open_file_cache_errors` cached lookup error or entry not yet revalidated. | Check `open_file_cache_errors` and `open_file_cache_valid`. |
| Updated file still shows old content to clients | Open file/metadata validation, browser/CDN freshness, or unchanged URL. | Check file path, versioned filenames, `Cache-Control`, and each cache layer. |
| Cache disk grows continuously | Unsuitable `max_size`, long `inactive`, or low disk space on cache path. | Check `max_size`, `inactive`, filesystem, and cache manager. |
| Cache zone fails to initialize | Wrong path/permissions or invalid `keys_zone`. | `nginx -t`, directory permissions, and error log. |
| Response not cached despite status 200 | `Cache-Control`/`Set-Cookie`/`Vary` headers or `bypass`/`no_cache` condition. | Inspect response headers and condition variables. |
| Nginx serves stale responses unexpectedly | `proxy_cache_use_stale` permits stale serving in that condition. | Check stale policy and cache status logs. |

### 17.1. Distinguishing Cache Bugs from Origin Bugs

When a response is wrong, inspect in order:

1. Did the request reach the intended Nginx virtual host/location?
2. Does the cache key include host, scheme, URI/query, and required variants?
3. Is the status `HIT`, `MISS`, `BYPASS`, `EXPIRED`, `STALE`, or `REVALIDATED`?
4. Did the upstream receive the request and what headers/body did it return?
5. Does the response include `Set-Cookie`, `Cache-Control`, `Expires`, or `Vary`?
6. Is a browser/CDN serving an old copy before requests even reach Nginx?
7. Are static file paths, permissions, symlinks, and metadata right?

Do not wipe the entire cache before identifying which cache layer caused the issue. Purging or deleting cache directories can hit the backend with a sudden wave of simultaneous `MISS` requests.

## 18. Selecting Configurations by Workload

| Workload | Appropriate Mechanism | Reason |
| --- | --- | --- |
| Many requests reading the same local files | `open_file_cache` | Reduces lookup/open and metadata operations. |
| Content-hashed static assets | Browser/CDN `Cache-Control` + optional `open_file_cache` | Clients store responses; Nginx optimizes file lookups. |
| Rarely changing public `GET` API | `proxy_cache` | Reuses HTTP responses and reduces origin load. |
| Session-based profile API | Do not cache or use verified partitioned caching | Prevents private responses leaking across users. |
| Real-time data responses | Short TTL or no caching | Minimizes data staleness. |
| Occasionally unreachable backend | Controlled `proxy_cache_use_stale` | Can continue serving older data during recovery. |
| Files rapidly created/deleted | Be cautious with `open_file_cache_errors` and `valid` | Negative lookup caching delays noticing new files. |
| Content varying by language | `Vary`/cache key on the proper dimension | Each variant requires its own cached representation. |

### 18.1. Evaluating open_file_cache

Start by asking:

- Are many local files accessed repeatedly?
- Is `open`/`stat`/lookup overhead significant in profiling?
- Are there many rarely accessed files causing cache churn?
- Are files overwritten in place frequently?
- Can the application tolerate the metadata validation interval?
- Does error caching fit the file publishing workflow?

Do not enable `open_file_cache` with a huge `max` merely because a large number looks safe. Monitor active files, descriptor usage, and OS limits.

### 18.2. Evaluating proxy_cache

Start by asking:

- Are responses public and identical across eligible clients?
- Does the cache key distinguish every dimension that changes responses?
- What is the maximum staleness the business tolerates?
- Does the backend emit `Cache-Control`/`Expires`/`ETag`/`Last-Modified`?
- Should stale responses be served during backend errors?
- Is there a cache stampede risk?
- Must requests carrying credentials be bypassed and excluded from storage?
- Is there sufficient disk/memory and monitoring for cache status?

Cache policies must flow from response semantics, never merely from an endpoint using `GET`.

## 19. Production Deployment Checklist

### open_file_cache

1. Enable only in valid HTTP contexts: `http`, `server`, or `location`.
2. Size `max` to active file count and descriptor limits.
3. Choose `inactive` based on access frequency.
4. Choose `valid` based on file-change detection requirements.
5. Choose `min_uses` to avoid retaining rarely accessed files unnecessarily.
6. Enable `errors` only when negative lookup caching effects are understood.
7. Verify publishing, renaming, symlinks, permissions, and file rotation workflows.
8. Keep metadata caching distinct from OS page cache and `sendfile`.

### proxy_cache

9. Declare `proxy_cache_path` in the `http` context.
10. Configure `keys_zone` and a cache path with proper write permissions.
11. Set `max_size`/`inactive` matching capacity and eviction policies.
12. Enable `proxy_cache` only in locations with public/cacheable responses.
13. Choose cache keys separating host, URI, query, and response variants.
14. Respect `Cache-Control`, `Expires`, `Set-Cookie`, and `Vary`.
15. Use `proxy_cache_bypass` to avoid reading cache on requests requiring bypass.
16. Use `proxy_no_cache` to avoid storing responses requiring exclusion.
17. Consider `proxy_cache_lock` when many concurrent `MISS` requests hit the same key.
18. Consider stale/background updates/revalidation per consistency requirements.
19. Log `$upstream_cache_status` and track cache hit ratios.
20. Never cache private data without proven isolation.

### Rollout and Verification

21. Run `nginx -t` before reloading.
2. Verify static content and API endpoints separately.
3. Test `MISS`/`HIT`/`EXPIRED`/`BYPASS` with controlled requests.
4. Test two distinct users/sessions to confirm zero response leakage.
5. Monitor disk usage, cache manager behavior, and free filesystem space.
6. Measure before/after performance under equivalent workloads.
7. Maintain a rollback plan for cache policies if stale or wrong responses appear.

~~~mermaid
flowchart TD
    A["Nginx receives HTTP request"] --> B{"Where is content?"}
    B -->|"Local file"| C["Filesystem lookup"]
    C --> D["open_file_cache"]
    D --> E["Descriptor/metadata valid?"]
    E --> F["Read file bytes"]
    F --> G["Return response"]
    B -->|"HTTP upstream"| H["Build cache key"]
    H --> I{"Cache entry fresh?"}
    I -->|"Yes"| J["proxy_cache HIT"]
    J --> G
    I -->|"No"| K["Bypass/lock/revalidate policy"]
    K --> L["Call upstream"]
    L --> M{"Response cacheable?"}
    M -->|"Yes"| N["Store response per TTL"]
    M -->|"No"| O["Return response, do not store"]
    N --> G
    O --> G
~~~

## 20. Self-Check Questions

**Question 1.** What kinds of information does `open_file_cache` retain?

**Question 2.** Why is `open_file_cache` not considered an HTTP response body cache?

**Question 3.** Does `open_file_cache_valid 10s` set a TTL for file contents or a metadata validation interval?

**Question 4.** What does `open_file_cache_min_uses` mean?

**Question 5.** How can `open_file_cache_errors on` affect a newly published file after a 404 lookup?

**Question 6.** In which components does `proxy_cache` store data?

**Question 7.** Does `keys_zone=api_cache:20m` mean response bodies are capped at 20 MB?

**Question 8.** How does `proxy_cache_path` `inactive` differ from `proxy_cache_valid`?

**Question 9.** How does `proxy_cache_bypass` differ from `proxy_no_cache`?

**Question 10.** Why do requests carrying `Authorization` normally need explicit `bypass`/`no_cache` policies?

**Question 11.** How do `Set-Cookie` and `Vary: *` affect `proxy_cache`?

**Question 12.** What problem does `proxy_cache_lock` address?

**Question 13.** What are the benefits and risks of `proxy_cache_use_stale`?

**Question 14.** Does `expires 1h` enable `open_file_cache` or `proxy_cache`?

**Question 15.** How does the OS page cache differ from `open_file_cache`?

**Question 16.** Why do content-hashed static assets suit `Cache-Control: immutable`?

**Question 17.** Why does `X-Cache-Status: HIT` not appear on a location serving only local files?

**Question 18.** If two different users call the same URL while responses depend on session, what must be done before enabling `proxy_cache`?

### Reference Answers

1. File descriptors, file size, `mtime`, directory existence info, and optionally file lookup errors.
2. Because it retains file info to cut down lookups/opens; Nginx still reads file bytes to construct responses.
3. The interval after which `open_file_cache` entries must be revalidated.
4. Minimum accesses within the `inactive` window before a file descriptor stays cached.
5. Lookup failures can remain cached until revalidation; the new file may not be seen right away.
6. Keys/metadata in a shared memory zone and cached response files on the filesystem.
7. No. That is the shared memory size for keys/metadata; bodies are stored as cache files.
8. `inactive` evicts entries unaccessed for that period; `proxy_cache_valid` sets freshness by response status when headers do not specify a higher-precedence policy.
9. `bypass` skips reading from cache; `no_cache` prevents writing the current response into cache.
10. Responses may depend on user identity; shared caching risks leaking data across users.
11. `Set-Cookie` disables caching by default; `Vary: *` also prevents caching, while specific `Vary` headers separate variants.
12. Reduces concurrent requests hitting the upstream simultaneously to populate the same cache entry.
13. Keeps serving during origin errors; risk is returning stale data incompatible with business rules.
14. No. `expires` controls client-side freshness headers; `open_file_cache` and `proxy_cache` are separate mechanisms.
15. OS page cache holds file byte pages in the kernel; `open_file_cache` holds descriptors and metadata.
16. When content changes, the filename/hash changes too; browsers can cache old URLs long-term without colliding with new content.
17. Because the location does not use HTTP proxy caching; `open_file_cache` has no `HIT`/`MISS` response state.
18. Analyze identity-dependent dimensions, design explicit cache keys/isolation or `bypass`/`no_cache`; if safety cannot be proven, do not cache.

## 21. References

- [Nginx HTTP core module](https://nginx.org/en/docs/http/ngx_http_core_module.html) — `open_file_cache`, `open_file_cache_valid`, `open_file_cache_min_uses`, and `open_file_cache_errors`.
- [Nginx HTTP proxy module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html) — `proxy_cache_path`, `proxy_cache_key`, `proxy_cache_valid`, `bypass`/`no_cache`, cache lock, stale, and revalidation.
- [NGINX Admin Guide: Content Caching](https://docs.nginx.com/nginx/admin-guide/content-cache/content-caching/) — configuring and operating HTTP content caching.
- [Nginx HTTP headers module](https://nginx.org/en/docs/http/ngx_http_headers_module.html) — `expires` and `add_header` to control response headers.

**Conclusion:** choose each cache mechanism for the exact data you want to reuse. **open_file_cache** optimizes Nginx's local file lookups and opens by retaining descriptors/metadata; **proxy_cache** stores HTTP responses from upstreams for reuse by cache key and freshness policy. The OS page cache retains file bytes in kernel memory, while `Cache-Control`/`Expires` govern browser and CDN caching. Sound design keeps these layers distinct, sets appropriate TTLs/validation, guards private responses, and verifies cache status before production rollout.
