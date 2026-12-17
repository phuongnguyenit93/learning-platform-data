# Using proxy_cache_lock to Reduce Concurrent Rebuilds of the Same Content

A product page's cache just expired and hundreds of users visit simultaneously. If every request is forwarded to the backend to regenerate the exact same content, the backend may execute hundreds of duplicate database queries or renders. This phenomenon is commonly called a **cache stampede** or **thundering herd**.

Nginx can mitigate that scenario using `proxy_cache_lock`. When locking is enabled, the first request for a cache key goes upstream to populate the cache entry. Other requests sharing the same key wait for the result to be written to the cache instead of simultaneously regenerating content. Once the cache entry appears, waiting requests can use the newly created cached copy.

This lesson belongs to the **Caching** chapter of the `NETWORK_PROXY_NGINX` module. The module practices configuring Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS; content extends to caching, WebSocket, gRPC, access control, rate limiting, logging, and pre-backend troubleshooting. The focus here is **how to use `proxy_cache_lock` to coalesce concurrent cache misses sharing a cache key, configure wait timeout/lock age, and combine with stale caching to reduce backend load**.

After learning, you will be able to:

- Explain cache stampede and why concurrent cache misses can overload the backend.
- Distinguish cache key, cache zone, cache entry, and cache lock.
- Configure `proxy_cache_lock`, `proxy_cache_lock_timeout`, and `proxy_cache_lock_age`.
- Predict which requests go upstream, which wait, and which may bypass the lock.
- Distinguish locking when creating a new cache entry versus updating an expired entry.
- Combine `proxy_cache_use_stale`, `proxy_cache_background_update`, and `proxy_cache_revalidate`.
- Design safe cache keys, handle Authorization/Cookies, and prevent cross-user data leakage.
- Observe `HIT`, `MISS`, `BYPASS`, `EXPIRED`, `STALE`, `UPDATING`, and `REVALIDATED`.
- Test cache stampedes with concurrent requests and measure how many times the backend is actually called.

## 1. What Is a Cache Stampede?

Caching lets Nginx return stored responses without asking the backend on every request. While a cache entry remains valid, many clients can read it concurrently.

The problem arises when a cache entry does not yet exist or has expired. If multiple requests arrive within a short window, each request can see a cache miss and simultaneously send requests to upstream.

For example, `/catalog/today` is requested 500 times in one second. If the content is not yet cached and every request calls the backend, the system can trigger 500 duplicate queries for the exact same data—whereas only a single computation is needed to produce a shareable response.

### 1.1. Before cache lock

```mermaid
sequenceDiagram
    participant C1 as Client 1
    participant C2 as Client 2
    participant C3 as Client 3
    participant N as Nginx cache
    participant B as Backend
    C1->>N: GET /catalog/today
    C2->>N: GET /catalog/today
    C3->>N: GET /catalog/today
    Note over N: All three MISS
    N->>B: Request 1
    N->>B: Request 2
    N->>B: Request 3
    B-->>N: Response 1
    B-->>N: Response 2
    B-->>N: Response 3
    N-->>C1: Response
    N-->>C2: Response
    N-->>C3: Response
```

Requests do not have to arrive at the exact same instant. As long as they arrive before the cache entry finishes being created, the backend can receive repeated duplicate work.

### 1.2. After enabling proxy_cache_lock

```mermaid
sequenceDiagram
    participant C1 as Client 1
    participant C2 as Client 2
    participant C3 as Client 3
    participant N as Nginx cache + lock
    participant B as Backend
    C1->>N: GET /catalog/today
    C2->>N: GET /catalog/today
    C3->>N: GET /catalog/today
    Note over N: Same cache key, no entry yet
    N->>B: Only first request fills cache
    C2->>N: Wait for cache entry/lock
    C3->>N: Wait for cache entry/lock
    B-->>N: Response cached
    N-->>C1: Response from upstream
    N-->>C2: Response from cache
    N-->>C3: Response from cache
```

Once the first response is stored successfully, waiting requests can read the same cache entry. The backend only processes the request once for that key under normal conditions.

### 1.3. Why are stampedes dangerous?

- The backend receives many identical queries and consumes CPU, memory, and connection pools.
- Databases can be overwhelmed by duplicate read queries.
- Slow responses lengthen client waiting times.
- As the backend slows down, the cache-miss window widens and more requests pile in.
- Client retries or multiple proxies can multiply load exponentially.
- One hot endpoint can degrade other endpoints sharing the same backend.

Cache lock reduces duplicate work per cache key. It does not fix inherently slow backend queries, does not cap total requests across distinct URLs, and does not replace capacity planning.

## 2. Concepts to Distinguish

| Concept | Meaning |
| --- | --- |
| Cache zone | Cache area with shared memory index and disk directory storing responses |
| Cache key | Key identifying a response; requests with the same key share one cache entry |
| Cache entry | Stored response along with metadata and validity lifetime |
| Cache miss | No matching entry found or entry unusable |
| Cache lock | Lock coordinating which request may go upstream to create a new entry for a key |
| Lock owner | The request currently allowed to fetch from upstream to populate cache |
| Waiting request | A same-key request waiting for entry creation or lock timeout |
| Origin/upstream | Backend generating the response when cache lacks a valid copy |
| Stale response | Expired response permitted to continue being served per policy |

### 2.1. Cache lock is bound to the cache key

`proxy_cache_lock` does not lock the entire cache zone or website. It coordinates requests by the cache key generated by `proxy_cache_key`.

Example:

```nginx
proxy_cache_key "$scheme$proxy_host$request_uri";
```

Requests sharing scheme, upstream host, and full URI (including query string) share the same key under this expression. Requests to `/catalog/today?page=1` and `/catalog/today?page=2` have two distinct keys.

If the cache key includes a variable that changes per request—such as a request ID, timestamp, or random cookie—seemingly identical requests get different keys and are not coalesced by the same lock.

### 2.2. Cache lock is not a distributed lock

A cache zone uses shared memory to share state across worker processes of a single Nginx instance. Workers in that instance can coordinate over the shared cache zone.

If there are three independent Nginx machines, each with its own cache zone, each machine can have its own lock owner for the same URL. `proxy_cache_lock` does not create a distributed lock across hosts and does not replace a distributed coordination system.

## 3. Enabling proxy_cache_lock

Three related directives:

```nginx
proxy_cache_lock on;
proxy_cache_lock_timeout 5s;
proxy_cache_lock_age 5s;
```

| Directive | Default | Effect |
| --- | --- | --- |
| `proxy_cache_lock` | `off` | Allows only one request at a time to populate a new cache entry for the same cache key |
| `proxy_cache_lock_timeout` | `5s` | How long a request waits for the lock; once elapsed, request is forwarded upstream but its response is not cached |
| `proxy_cache_lock_age` | `5s` | If the most recent cache-filling request has not completed within this period, Nginx may allow one more request upstream |

`proxy_cache_lock` appeared in Nginx 1.1.12. `proxy_cache_lock_age` appeared in 1.7.8. Verify your actual Nginx version if configurations must run on older binaries.

### 3.1. What happens to the first request?

When a cache key has no entry yet:

1. The first request acquires permission to go upstream to fetch the response.
2. Nginx receives the response and checks whether it is cacheable.
3. If cacheable, Nginx writes the response into cache.
4. Waiting requests sharing the key can use the new entry.
5. The lock is released once cache filling finishes or the lock is no longer held.

If upstream returns a non-cacheable response—for instance, one with a no-store policy—there is no new cache entry for subsequent requests to use. Cache lock cannot turn a non-cacheable response into a cacheable one.

### 3.2. What happens to the remaining requests?

Requests sharing the cache key while one request is populating the entry wait:

- If the cache entry appears before timeout expires, they can receive the response from cache.
- If `proxy_cache_lock_timeout` expires, that request is sent to upstream.
- The response from a lock-timed-out request will not be saved into cache under current lock timeout mechanics.

Therefore, `proxy_cache_lock_timeout` is a wait limit, not a backend timeout and not the cache entry's lifetime.

### 3.3. Timeline diagram

Suppose the backend takes 3 seconds to generate a response, `proxy_cache_lock_timeout` is 10 seconds, and `proxy_cache_lock_age` is 30 seconds:

```text
Time          0s          1s          2s          3s
              |-----------|-----------|-----------|
Request A     MISS -> upstream -----------------> cache write
Request B       MISS -> wait -------------------> cache read
Request C        MISS -> wait ------------------> cache read
Backend       [--------- generate response -----]
Lock          [------------- held -------------]
Result        1 upstream fill, waiting requests use cache
```

This is the ideal scenario: the response finishes generating before lock timeout or lock age triggers.

## 4. Distinguishing lock_timeout and lock_age

These two directives address two different situations. Do not treat them as two spellings of the same timeout.

### 4.1. proxy_cache_lock_timeout: limits how long a request waits

Example:

```nginx
proxy_cache_lock on;
proxy_cache_lock_timeout 4s;
```

If a request waits for the lock longer than 4 seconds, Nginx forwards that request to upstream. The response from a request exceeding lock timeout is not cached.

Consequences:

- Clients do not wait indefinitely for another request to finish.
- The backend may receive extra requests if cache entry creation is too slow.
- Timed-out requests can reduce stampede protection effectiveness.
- Raising the timeout reduces duplicate requests yet increases client wait times.

Choose values based on real response generation times, p95/p99 latency, upstream timeouts, and client SLAs. Do not set an excessively long timeout just to force all requests to wait.

### 4.2. proxy_cache_lock_age: allows one more request if filling takes too long

Example:

```nginx
proxy_cache_lock on;
proxy_cache_lock_age 15s;
```

If the most recent request sent upstream to populate cache has still not finished after 15 seconds, Nginx can send one additional request to upstream. This acts as a safety valve when a lock owner hangs or the backend takes abnormally long.

`proxy_cache_lock_age` does not mean every waiting request gets sent to the backend every 15 seconds. It permits one extra cache-filling request when the previous request has not finished within the specified lock age.

### 4.3. Comparison table

| Situation | Governing Directive | Behavior |
| --- | --- | --- |
| New same-key request arrives while filling | `proxy_cache_lock on` | Waits instead of going upstream immediately |
| Waited too long | `proxy_cache_lock_timeout` | Request is forwarded upstream; its response is not cached |
| Initial fill request runs too long | `proxy_cache_lock_age` | May permit one more request to go upstream |
| Backend returns non-cacheable response | Cache policy/response headers | No new entry for waiters to use |
| Cache entry already expired | Stale/revalidation policy | Must consider `proxy_cache_use_stale`, background update, and revalidate |

### 4.4. Value selection example

Suppose an aggregation endpoint normally takes 800 ms, with p99 around 2 seconds:

```nginx
proxy_cache_lock on;
proxy_cache_lock_timeout 5s;
proxy_cache_lock_age 10s;
```

These numbers are examples only. A 5-second lock timeout lets requests wait longer than typical p99; a 10-second lock age provides an opportunity for a supplemental request if the lock owner stalls abnormally.

If upstream has a 3-second timeout while lock timeout is set to 30 seconds, waiting requests could live far longer than the backend is allowed to process. Coordinate timeouts and test behavior when the backend is slow.

## 5. Complete Cache Zone and Lock Configuration

`proxy_cache_path` declares storage and shared memory zone. `proxy_cache` enables caching in a location. `proxy_cache_lock` coordinates cache fills for the same key.

Example:

```nginx
http {
    proxy_cache_path /var/cache/nginx/content
        levels=1:2
        keys_zone=content_cache:20m
        max_size=2g
        inactive=60m
        use_temp_path=off;

    upstream catalog_backend {
        server 127.0.0.1:8080;
    }

    server {
        listen 80;
        server_name shop.example.test;

        location /catalog/ {
            proxy_pass http://catalog_backend;

            proxy_cache content_cache;
            proxy_cache_key "$scheme$proxy_host$request_uri";

            proxy_cache_lock on;
            proxy_cache_lock_timeout 10s;
            proxy_cache_lock_age 30s;

            proxy_cache_valid 200 5m;
            proxy_cache_valid 404 30s;

            add_header X-Cache-Status $upstream_cache_status always;
        }
    }
}
```

In this example:

- `proxy_cache_path` stores cache files at `/var/cache/nginx/content`.
- `keys_zone=content_cache:20m` creates shared memory zone named `content_cache`.
- `max_size=2g` sets disk cache limit managed by the cache manager.
- `inactive=60m` evicts entries unaccessed for this duration, whether fresh or stale.
- `proxy_cache content_cache` enables the cache zone in location.
- `proxy_cache_key` identifies responses.
- `proxy_cache_lock on` coalesces concurrent same-key cache misses.
- `proxy_cache_valid` specifies cache durations for listed HTTP statuses.
- `X-Cache-Status` aids observing cache status.

### 5.1. Distinguishing inactive and cache validity

`inactive` is not TTL. `proxy_cache_valid` and cache headers determine how long a response stays fresh; `inactive` determines when a cache item is dropped if unaccessed for that duration.

An entry can expire after 5 minutes yet stay on disk for revalidation or updating. Conversely, an entry with a long TTL can still be deleted if unaccessed for the `inactive` window.

### 5.2. Filesystem permissions and cache path

Nginx workers must have permission to write cache files and read them back; the cache manager also needs permission to manage the directory. Create the directory, owner/group, and permissions matching the Nginx worker user.

`use_temp_path=off` places temporary files inside the cache path to avoid cross-filesystem copies when cache writes finish. Use only when the cache path has sufficient space and aligns with filesystem policies.

### 5.3. Cache zone is shared across workers, not across servers

Workers of the same instance share cache zone metadata. If multiple Nginx instances run on multiple hosts, each instance can have its own cache and lock. Avoiding duplicate origin fills across nodes requires routing/consistent affinity or another cache/distributed coordination layer; `proxy_cache_lock` itself is not a distributed lock.

## 6. Cache Keys Determine Which Requests Are Coalesced

Cache lock is effective only when requests actually share the same cache key. Poor key design can render locks ineffective or serve wrong data.

### 6.1. Default key

Per the proxy module, the default cache key has a form equivalent to:

```nginx
proxy_cache_key $scheme$proxy_host$request_uri;
```

`$request_uri` contains the original URI including query string. Thus `/product?id=1` and `/product?id=2` default to two different cache keys.

### 6.2. Overly granular keys undermine lock effectiveness

For example, do not add request IDs:

```nginx
proxy_cache_key "$scheme$proxy_host$request_uri$request_id";
```

Every request gets a different request ID, so every request generates a different key. No requests share a key for the lock to coalesce.

Similarly, adding the current timestamp or a nonce to the key renders cache hit ratios virtually useless.

### 6.3. Overly broad keys risk data leakage

Dangerous example:

```nginx
# Dangerous if responses depend on query string:
proxy_cache_key "$scheme$proxy_host$uri";
```

Here `$uri` omits the query string. Two requests with different queries can hit the same key even though the backend generates different content.

For personalized content, keys must reflect every factor altering the representation or bypass cache. Do not place raw tokens or secrets in cache keys/logs unnecessarily.

### 6.4. Cookies, Authorization, and private responses

Do not share-cache responses dependent on user identity if the cache key does not isolate individual users. A cautious safe config can bypass lookup and prevent storing responses when Authorization or Cookie is present:

```nginx
location /api/ {
    proxy_pass http://application;

    proxy_cache content_cache;
    proxy_cache_key "$scheme$proxy_host$request_uri";

    proxy_cache_bypass $http_authorization $http_cookie;
    proxy_no_cache      $http_authorization $http_cookie;

    proxy_cache_lock on;
}
```

The two directives have different roles:

- `proxy_cache_bypass`: do not retrieve response from cache for matching requests.
- `proxy_no_cache`: do not store upstream response into cache when condition is true.

Use both to avoid cases where a personalized request skips cache lookup yet its response gets written as shared cache for other requests. In real applications, use variables/maps to bypass only specific session cookies or auth headers rather than bypassing every Cookie.

### 6.5. Set-Cookie and Vary

By default, upstream responses with `Set-Cookie` are not cached. Responses with `Vary: *` are also not cached. For other `Vary` responses, Nginx checks corresponding request headers when storing/looking up cache.

Do not use `proxy_ignore_headers Set-Cookie` or `proxy_ignore_headers Vary` to force caching without assessing data-sharing risks. Cache lock cannot fix a broken cache key/representation; it only coalesces same-key requests.

## 7. Expired Cache Entries: Stale, Background Update, and Revalidation

A cache miss due to no existing entry and an expired cache entry are two different states. With an expired entry, Nginx may still retain the old response on disk. If policy permits serving stale, Nginx can keep serving that response while the backend produces a new copy.

### 7.1. proxy_cache_use_stale

This directive specifies cases where Nginx may serve a stale response:

```nginx
proxy_cache_use_stale error timeout updating
    http_500 http_502 http_503 http_504;
```

Example permits stale when:

- Unable to communicate with upstream due to error or timeout.
- Cache entry is currently updating (updating).
- Upstream returns specified error HTTP statuses.

Do not arbitrarily enable http_403 or http_404. If the backend returns an access error or missing resource, serving stale can mask business changes or newly revoked permissions.

### 7.2. proxy_cache_background_update

`proxy_cache_background_update on` allows Nginx to launch a background subrequest to update an expired cache entry while the client receives the stale response.

This directive must be paired with `proxy_cache_use_stale updating` to permit serving stale while the entry is updating:

```nginx
location /catalog/ {
    proxy_pass http://catalog_backend;

    proxy_cache content_cache;
    proxy_cache_key "$scheme$proxy_host$request_uri";
    proxy_cache_valid 200 5m;

    proxy_cache_use_stale error timeout updating
        http_500 http_502 http_503 http_504;

    proxy_cache_background_update on;
    proxy_cache_revalidate on;
}
```

When an entry expires and a request arrives:

1. Nginx can return the stale copy to the client.
2. A background subrequest is sent upstream to update the entry.
3. Subsequent requests can continue receiving stale while the update runs.
4. Once the new response is saved, later requests get the fresh copy.

This is Nginx's stale-while-revalidate mechanism. It lowers latency for the first request after cache expiration while avoiding sending bursts of requests to the backend when stale/update are configured properly.

### 7.3. proxy_cache_revalidate

`proxy_cache_revalidate on` allows Nginx to revalidate an expired cache entry via conditional requests using `If-Modified-Since` and `If-None-Match`.

If the backend provides `Last-Modified` or `ETag` and content is unchanged, the backend can return `304 Not Modified`. Nginx can keep using the cached body instead of downloading the entire response again.

Initial response example:

```http
HTTP/1.1 200 OK
ETag: "catalog-v42"
Last-Modified: Tue, 01 Dec 2026 10:00:00 GMT
Cache-Control: public, max-age=60
```

When the entry expires, Nginx can send conditional requests:

```http
If-None-Match: "catalog-v42"
If-Modified-Since: Tue, 01 Dec 2026 10:00:00 GMT
```

If unchanged, upstream returns 304 and Nginx revalidates the old entry. If changed, upstream returns the new response.

### 7.4. Cache lock and background update solve two different stages

| Scenario | Appropriate Mechanism |
| --- | --- |
| No cache entry yet, many concurrent MISSes | `proxy_cache_lock on` |
| One request creating new entry, same-key request arrives after | `proxy_cache_lock_timeout` controls wait duration |
| Fill request runs too long | `proxy_cache_lock_age` may allow an additional upstream request |
| Entry expired yet old copy can be served | `proxy_cache_use_stale` |
| Want to return stale while updating in background | `proxy_cache_background_update on` paired with `proxy_cache_use_stale updating` |
| Want to ask backend if old content changed | `proxy_cache_revalidate on` with ETag/Last-Modified |

Do not enable stale by default for all data. Public catalog content can often tolerate seconds or minutes of staleness; balances, access permissions, or payment status may require fresh data every time.

## 8. Bypass, No-Cache, and Response Storage Conditions

Cache lock is helpful only if responses can be cached. You must understand the directives controlling cache reading and cache writing.

### 8.1. proxy_cache_bypass

`proxy_cache_bypass` determines when a request may not read a response from cache.

```nginx
proxy_cache_bypass $http_authorization;
```

If a request carries an Authorization header, Nginx skips cache lookup and forwards the request to upstream.

### 8.2. proxy_no_cache

`proxy_no_cache` determines when a response received from upstream will not be saved in cache.

```nginx
proxy_no_cache $http_authorization;
```

If a request carries Authorization, the upstream response is not written to cache.

### 8.3. Why are both usually required?

Using bypass alone can cause:

1. Request with Authorization skips cache.
2. Backend returns private response.
3. Response is still written into cache without a `proxy_no_cache` condition.
4. Subsequent public request can receive the private response from cache if sharing the key.

Thus, for endpoints that may receive personalized data, both are typically configured:

```nginx
proxy_cache_bypass $http_authorization $http_cookie;
proxy_no_cache      $http_authorization $http_cookie;
```

This is a conservative configuration. For apps with analytics cookies or content-unrelated cookies, use `map` to identify specific session cookies to avoid bypassing cache too broadly.

### 8.4. Responses that should not be cached

Generally avoid caching:

- Responses with user-dependent data when cache keys do not isolate users.
- Responses containing tokens, sessions, or secret content.
- Responses containing `Set-Cookie` when cookies represent new sessions.
- Responses with `Cache-Control: private` or `no-store`.
- `Vary: *` responses.
- Transient error responses if policy forbids storing errors.

Nginx handles `Cache-Control`, `Expires`, `Set-Cookie`, `Vary`, and `X-Accel-Expires` from upstream by default. Do not ignore these headers without understanding their impact on cache safety.

### 8.5. proxy_cache_methods and proxy_cache_min_uses

By default Nginx caches GET and HEAD methods. If expanding cached methods, consider idempotency semantics and whether responses depend on request bodies.

```nginx
proxy_cache_methods GET HEAD;
proxy_cache_min_uses 2;
```

`proxy_cache_min_uses 2` requires a response to be requested at least twice before caching. This avoids caching rarely visited URLs, though initial requests still go upstream.

`proxy_cache_lock` does not turn the first request into a HIT; it coordinates entry creation when the response is eligible for caching.

## 9. Observing Cache Status

The `$upstream_cache_status` variable shows how Nginx used the cache. You can expose this variable in a response header in staging or in access logs.

Example:

```nginx
add_header X-Cache-Status $upstream_cache_status always;
```

Common statuses:

| Status | Meaning |
| --- | --- |
| `MISS` | No matching response in cache; Nginx fetched from upstream. Response can be cached. |
| `BYPASS` | Request skipped cache per `proxy_cache_bypass`; response may still be stored unless `proxy_no_cache` blocks it. |
| `EXPIRED` | Cache entry expired; Nginx fetched new response from upstream. |
| `STALE` | Nginx returned old response per `proxy_cache_use_stale` policy. |
| `UPDATING` | Nginx returned stale because entry is updating and stale updating is permitted. |
| `REVALIDATED` | Expired entry successfully revalidated with upstream, usually via conditional request. |
| `HIT` | Response served from valid cache. |

`MISS` does not mean caching failed to save. It only shows the current request did not obtain a response from cache; once upstream returns a cacheable response, it can be written to cache so the next request receives `HIT`.

### 9.1. Logging cache status

```nginx
log_format cache_log
    '$remote_addr [$time_iso8601] '
    '"$request" status=$status '
    'cache=$upstream_cache_status '
    'upstream=$upstream_addr '
    'upstream_status=$upstream_status '
    'request_time=$request_time '
    'upstream_time=$upstream_response_time '
    'bytes=$body_bytes_sent';

access_log /var/log/nginx/cache-access.log cache_log;
```

This log distinguishes requests served from cache versus backend, while comparing latency and upstream addresses.

### 9.2. Use debug headers selectively

`X-Cache-Status` is helpful during testing, yet need not be exposed to all clients in production. If retained, avoid putting cache keys, filesystem paths, or internal data in responses.

Use internal access logs to monitor cache status and enable headers only in staging or test endpoints.

## 10. Limitations of proxy_cache_lock

Cache lock reduces duplication, yet does not guarantee strictly one request under all conditions.

### 10.1. Lock timeout can generate extra upstream requests

When a request waits past `proxy_cache_lock_timeout`, it is forwarded upstream and its response is not cached. If the backend is slower than the timeout, multiple waiters can sequentially bypass the lock and add load.

### 10.2. Lock age can allow an extra fill request

If the most recent fill request has not finished after `proxy_cache_lock_age`, Nginx can allow an extra request to upstream. This prevents indefinite locking from a hung request, yet can produce two computations for the same key.

### 10.3. Non-cacheable responses create no shared result

If upstream returns `Cache-Control: no-store`, `Set-Cookie`, `Vary: *`, or an uncached status, Nginx does not create the expected entry. Subsequent requests will still have to call upstream.

### 10.4. Lock does not protect the backend from all load types

Different cache keys have different locks. A concurrent traffic spike across thousands of new URLs can still send thousands of origin requests. Cache lock is not a global rate limiter.

### 10.5. Multiple Nginx instances can populate cache independently

Cache lock coordinates within one instance's cache zone. When a load balancer spreads requests across multiple independent cache nodes, each node may have to populate its own cache. Reducing cross-node duplication requires appropriate cache topology, routing, or coordination layers.

### 10.6. Lock does not solve invalidation or content changes

If the backend updates data while cache remains fresh, locking does not expire the cache automatically. You need TTLs, versioned URLs, purge/invalidation, or revalidation per data policy.

### 10.7. Lock does not replace concurrency limits and capacity

If thousands of distinct cache keys miss simultaneously, each key can still have its own lock owner. Use rate limiting, upstream connection limits, application queues, or backend protection mechanisms to bound total load.

## 11. Lab: Observing Cache Stampede With and Without Lock

This lab uses a slow Python HTTP origin and an isolated Nginx instance on loopback. The backend increments a counter on every call and returns a generation ID in the response. When multiple concurrent requests query the same URL:

- With lock disabled: the backend can receive multiple requests for the same key.
- With lock enabled: one request creates the cache entry; same-key requests wait and use the cache once the response is written.

Run the lab on a Linux VM/container with Nginx and Python 3. Never use this listener in production.

### 11.1. Create the slow origin backend

Create `slow_origin.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock
from datetime import datetime, timezone
import time

counter = 0
counter_lock = Lock()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        global counter

        with counter_lock:
            counter += 1
            generation = counter

        print(
            f"origin_request={generation} "
            f"path={self.path} "
            f"time={datetime.now(timezone.utc).isoformat()}",
            flush=True,
        )

        # Simulate time-consuming backend content generation.
        time.sleep(3)

        body = (
            f"origin_generation={generation}\n"
            f"generated_at={datetime.now(timezone.utc).isoformat()}\n"
        ).encode()

        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "public, max-age=30")
        self.send_header("X-Origin-Generation", str(generation))
        self.end_headers()
        self.wfile.write(body)


server = ThreadingHTTPServer(("127.0.0.1", 18090), Handler)
print("Slow origin listening on 127.0.0.1:18090", flush=True)
server.serve_forever()
```

Run the origin:

```bash
python3 slow_origin.py
```

Every time the backend receives a request, the terminal prints an `origin_request` line. This counts how many times the origin is actually called in the lab.

### 11.2. Create an isolated Nginx cache instance

Create lab directories:

```bash
mkdir -p nginx-cache-lab/logs
mkdir -p nginx-cache-lab/cache
```

Create `nginx-cache-lab/nginx.conf`:

```nginx
worker_processes 1;
pid logs/nginx.pid;
error_log logs/error.log info;

events {
    worker_connections 512;
}

http {
    proxy_cache_path cache
        levels=1:2
        keys_zone=lab_cache:10m
        max_size=100m
        inactive=10m
        use_temp_path=off;

    log_format cache_lab
        'request="$request" status=$status '
        'cache=$upstream_cache_status '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'request_time=$request_time '
        'upstream_time="$upstream_response_time"';

    access_log logs/access.log cache_lab;

    upstream slow_origin {
        server 127.0.0.1:18090;
    }

    server {
        listen 127.0.0.1:18091;
        server_name localhost;

        location /locked {
            proxy_pass http://slow_origin;

            proxy_cache lab_cache;
            proxy_cache_key "$scheme$proxy_host$request_uri";
            proxy_cache_valid 200 30s;

            proxy_cache_lock on;
            proxy_cache_lock_timeout 10s;
            proxy_cache_lock_age 30s;

            add_header X-Cache-Status $upstream_cache_status always;
        }

        location /unlocked {
            proxy_pass http://slow_origin;

            proxy_cache lab_cache;
            proxy_cache_key "$scheme$proxy_host$request_uri";
            proxy_cache_valid 200 30s;

            proxy_cache_lock off;

            add_header X-Cache-Status $upstream_cache_status always;
        }
    }
}
```

Cache and log paths are relative to the lab Nginx prefix. Run this isolated instance separately so other serving websites are unaffected.

### 11.3. Validate and start lab Nginx

From the parent directory containing `nginx-cache-lab`:

```bash
nginx -p "$PWD/nginx-cache-lab/" -c nginx.conf -t
nginx -p "$PWD/nginx-cache-lab/" -c nginx.conf
```

If Nginx requires an absolute prefix, pass the absolute path to the lab directory. Confirm listener `127.0.0.1:18091` is active.

### 11.4. Test concurrent requests with lock disabled

Use a fresh URL to ensure the cache is MISS:

```bash
seq 1 20 | xargs -P20 -I{} curl -sS \
  -o /dev/null \
  -w "request={} status=%{http_code}\n" \
  "http://127.0.0.1:18091/unlocked?run=first"
```

Watch the Python terminal. If requests actually overlap during the 3-second origin sleep, the backend will receive multiple requests for the same URI. Actual count depends on scheduling and client startup timing.

### 11.5. Test concurrent requests with lock enabled

Use a fresh cache key:

```bash
seq 1 20 | xargs -P20 -I{} curl -sS \
  -D - \
  -o /dev/null \
  "http://127.0.0.1:18091/locked?run=first" \
  | grep -Ei "HTTP/|X-Cache-Status|X-Origin-Generation"
```

With the origin taking 3 seconds, lock timeout 10 seconds, and lock age 30 seconds, expect only one request to generate the response at the origin during the normal MISS burst. Waiting requests receive the cached response once the entry is written.

Cross-check the Python terminal: the number of `origin_request` lines for `/locked?run=first` reveals how many times the backend was called.

### 11.6. Call again to observe HIT

Once the cache entry is populated:

```bash
curl -i "http://127.0.0.1:18091/locked?run=first"
```

Expect `X-Cache-Status: HIT`. The Python terminal does not increment the request counter for this call.

### 11.7. Compare both locations using separate keys

Locations `/locked` and `/unlocked` share the same cache zone yet have different URIs, creating different cache keys. This enables comparison without clearing cache between tests.

To test again, change the query value (`run=second`, `run=third`, ...). Each query value produces a new key under the configured cache key.

### 11.8. Test a short lock timeout

Temporarily change:

```nginx
proxy_cache_lock_timeout 1s;
```

The origin still takes 3 seconds. Send concurrent requests to a new key. Several waiters can exceed the lock timeout, get forwarded to the origin, and timed-out requests' responses are not cached.

Observe the Python terminal and access logs to see origin requests increase. Restore the appropriate timeout after testing.

### 11.9. Test expired cache entry and stale update

Inside location `/locked`, add:

```nginx
proxy_cache_use_stale updating error timeout;
proxy_cache_background_update on;
proxy_cache_revalidate on;
```

Create an entry, wait past 30 seconds, then call again. When stale policy permits, Nginx can return the old response while a background subrequest updates cache. Observe `UPDATING`/`STALE` in access logs and `HIT` after the new entry is written.

Exact outcomes depend on request arrival timing and update status. This tests stale/background update, unlike the initial cache miss handled by cache lock.

### 11.10. Stop the lab

Stop lab Nginx:

```bash
nginx -p "$PWD/nginx-cache-lab/" -c nginx.conf -s quit
```

Stop the Python origin with Ctrl+C. Delete the lab directory only after verifying the exact path and confirming it holds no data you need to keep.

## 12. Common Issues and How to Handle Them

| Symptom | Possible Cause | Troubleshooting Direction |
| --- | --- | --- |
| Backend still receives multiple same-key requests | Lock not enabled, cache keys differ, or non-cacheable response | Check `proxy_cache_lock`, `proxy_cache_key`, cache status, and response headers |
| Requests for same URL still produce many MISSes | Differing query string, scheme, or proxy host creates distinct keys | Log logical key and compare full request URIs |
| Waiters go upstream after a few seconds | `proxy_cache_lock_timeout` expired | Check timeout vs. origin latency |
| Extra fill request sent when origin is very slow | `proxy_cache_lock_age` reached | Compare origin duration vs. lock age |
| MISS response not saved | Cache-Control/no-store, Set-Cookie, Vary:*, or uncached status | Check upstream response headers and `proxy_cache_valid` |
| Request with Authorization receives wrong cached data | Missing bypass/no-cache or key fails to isolate users | Bypass lookup and prevent storing personalized responses |
| BYPASS yet response still appears in cache | Has `proxy_cache_bypass` without `proxy_no_cache` | Check both directives share identical conditions |
| Expired entry spikes backend load | Stale/background update or revalidation unconfigured | Evaluate `proxy_cache_use_stale`, `proxy_cache_background_update`, ETag |
| UPDATING never appears | Background update or stale updating not enabled | Check both directives and expired entry state |
| Cache lock does not coordinate across two Nginx nodes | Each node has an isolated cache zone | Design routing/cache topology or coordination layer |
| `nginx -t` reports unknown directive | Nginx too old or binary lacks suitable HTTP proxy cache module | Check version and build/package |
| Cache directory permission denied | Worker/cache manager lacks directory access | Check owner/group, mode, and mount policy |
| Cache zone full or cache manager deletes files | `max_size`, disk space, or inactive policy | Monitor cache size, free space, and access frequency |
| X-Cache-Status missing | Header not added in location or overridden | Check `add_header` inheritance and upstream responses |
| HIT yet content stale too long | TTL too long or incomplete invalidation | Adjust validity, versioned URLs, or purge/revalidate |
| POST requests not cached as desired | Default cache methods are GET/HEAD | Review semantics and `proxy_cache_methods`; avoid arbitrarily caching write requests |

### 12.1. Diagnostic sequence

1. Confirm the request actually enters a location with `proxy_cache`.
2. Compare cache keys across requests; check query, scheme, host, and added variables.
3. Inspect `$upstream_cache_status` for HIT/MISS/BYPASS/EXPIRED/STALE/UPDATING.
4. Check `proxy_cache_lock on` and both lock timeout/age values.
5. Check upstream latency, response status, and Cache-Control headers.
6. Confirm responses are cacheable and lack `Set-Cookie` or `Vary: *`.
7. For expired content, check stale/update/revalidation separately.
8. Cross-check the number of requests received by the backend, not just client requests sent to Nginx.

## 13. Production Deployment Checklist

1. **Cache scope:** enable caching only for safely shareable responses.
2. **Cache key:** ensure every factor altering representation is accounted for.
3. **Lock:** enable `proxy_cache_lock on` for endpoints risking concurrent same-key misses.
4. **Lock timeout:** choose based on p95/p99 origin latency and client SLA.
5. **Lock age:** choose so hung fill requests do not hold locks excessively long.
6. **Cacheability:** confirm statuses and cache headers allow storing responses.
7. **Personalization:** bypass lookup and prevent storing responses with Authorization/Cookies properly.
8. **Stale policy:** serve stale only for data tolerant of staleness.
9. **Background update:** enable `proxy_cache_background_update` alongside stale updating when appropriate.
10. **Revalidation:** use ETag/Last-Modified and `proxy_cache_revalidate` if supported by backend.
11. **Cache zone:** size shared memory keys_zone, disk max_size, inactive, and filesystem capacity.
12. **Topology:** remember locks coordinate only within one Nginx instance's cache zone.
13. **Timeouts:** coordinate lock timeout, lock age, `proxy_connect_timeout`, `proxy_read_timeout`, and app timeouts.
14. **Observability:** log cache status, upstream time, response status, and request ID.
15. **Load test:** test cold cache starts, expiry bursts, slow backends, timeouts, and diverse keys.
16. **Failure policy:** test upstream failures, stale responses, and non-cacheable responses.
17. **Security:** do not use shared cache for private responses unless keys isolate identity.
18. **Version:** confirm Nginx binary supports all directives used.
19. **Capacity:** combine cache lock with rate limiting and backend load limits if needed.
20. **Change management:** run `nginx -t`, verify in staging, then roll out and monitor hit ratio/origin request rate.

## 14. Practice Exercises with Answers

**Question 1.** What is a cache stampede?

**Answer:** Multiple requests sharing a cache key simultaneously encounter a cache miss or expired entry and all call the backend to generate the exact same response, causing duplicate load.

**Question 2.** What does `proxy_cache_lock on` do?

**Answer:** Allows only one request at a time to populate a new cache entry for the same cache key; other same-key requests wait for the cache entry or lock timeout.

**Question 3.** Does cache lock lock by URL or by cache key?

**Answer:** By the cache key generated by `proxy_cache_key`. Two visually similar URLs differing in query or key variables can use two separate locks.

**Question 4.** Does `proxy_cache_lock_timeout 5s` mean the backend timeout is 5 seconds?

**Answer:** No. That is how long waiters wait for the lock. Once elapsed, the request is forwarded upstream and the timed-out request's response is not cached.

**Question 5.** How does `proxy_cache_lock_age` differ from `proxy_cache_lock_timeout`?

**Answer:** Lock timeout limits how long waiters wait; lock age permits one extra request to go upstream if the latest fill request has not finished within the lock age window.

**Question 6.** Why doesn't cache lock help if every request has a distinct request ID in the cache key?

**Answer:** Because each request generates a distinct key, so they do not map to the same cache entry and do not share a lock.

**Question 7.** Why must a fresh cache miss be distinguished from an expired cache entry?

**Answer:** Lock focuses on filling new cache entries; stale entries can be served and updated via `proxy_cache_use_stale`, background updates, and revalidation.

**Question 8.** What does `proxy_cache_background_update on` do?

**Answer:** Starts a background subrequest to update an expired cache entry while clients receive a stale response, provided stale updating is allowed.

**Question 9.** Why does background update require `proxy_cache_use_stale updating`?

**Answer:** Because Nginx must be permitted to return the stale copy while the entry is updating. Without stale updating, clients may have to wait for the updated response.

**Question 10.** Which headers does `proxy_cache_revalidate on` use?

**Answer:** Conditional requests with `If-Modified-Since` and `If-None-Match`, based on `Last-Modified` and `ETag` of the cached response.

**Question 11.** What is the difference between `proxy_cache_bypass` and `proxy_no_cache`?

**Answer:** Bypass prevents reading a response from cache; no_cache prevents storing a response received from upstream into cache.

**Question 12.** Why do endpoints with Authorization typically require both bypass and no_cache?

**Answer:** So authenticated requests do not read shared cache and personalized responses are not written into shared cache.

**Question 13.** How does `Set-Cookie` affect proxy cache?

**Answer:** By default, upstream responses with Set-Cookie are not cached. Do not bypass this rule without evaluating session/data leakage risks.

**Question 14.** How do `HIT` and `MISS` differ?

**Answer:** HIT means the response was served from cache; MISS means no matching response existed so Nginx fetched from upstream, and the response can be cached for subsequent requests.

**Question 15.** Does cache lock coordinate across two independent Nginx machines?

**Answer:** No. Locking uses state inside the instance's cache zone; nodes with separate cache zones can each trigger origin fills.

**Question 16.** Does cache lock replace rate limiting?

**Answer:** No. It coalesces same-key requests during fill; thousands of distinct keys can still send thousands of requests to the backend.

## 15. Operational Reminders

```text
Cold cache / cache miss:
  Same cache key
       |
       v
  proxy_cache_lock
       |
       +--> One request fills cache from upstream
       |
       +--> Other requests wait
                 |
                 +--> Entry appears: read cache
                 |
                 +--> lock_timeout: request goes upstream,
                 |                  response is not cached
                 |
                 +--> lock_age: one more fill may be allowed

Expired cache:
  Existing stale entry
       |
       +--> proxy_cache_use_stale updating
       +--> proxy_cache_background_update
       +--> proxy_cache_revalidate
```

Three things to keep clear:

- **The cache key determines request grouping:** only requests with the same key share a cache entry and lock.
- **Lock coordinates cache filling:** it reduces duplicate upstream calls, though lock timeout/age and non-cacheable responses can still generate extra origin requests.
- **Stale updating is a separate mechanism:** for expired entries, use stale/background update/revalidation according to staleness tolerance.

**Conclusion:** `proxy_cache_lock` helps Nginx coalesce concurrent cache misses for the same cache key by allowing one request to populate cache while remaining requests wait. `proxy_cache_lock_timeout` limits wait duration; `proxy_cache_lock_age` permits an extra fill request if the prior request runs too long. For expired entries, evaluate `proxy_cache_use_stale`, `proxy_cache_background_update`, and `proxy_cache_revalidate`. Final effectiveness depends on accurate cache keys, cacheable responses, security policies, and tracking actual backend call counts.

## References

- [Nginx — ngx_http_proxy_module: proxy_cache_lock and cache directives](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [Nginx — ngx_http_upstream_module: $upstream_cache_status](https://nginx.org/en/docs/http/ngx_http_upstream_module.html)
- [NGINX — A Guide to Caching with NGINX](https://blog.nginx.org/blog/nginx-caching-guide)

## Technical Notes on TTL and Revalidation

Durations supplied by upstream response headers can take precedence over `proxy_cache_valid` configuration. `X-Accel-Expires` is evaluated first; absent that header, Nginx checks `Expires` or `Cache-Control`. Responses with `Set-Cookie` are not cached by default, and `Vary: *` also prevents caching. Therefore, inspect live responses before inferring TTL solely from configuration files.

The sample origin in the lab returns only `Cache-Control` without sending `ETag` or `Last-Modified`; hence the stale test demonstrates background updates rather than proving 304 conditional revalidation. To test revalidation, extend the origin to emit stable validators and handle `If-None-Match` or `If-Modified-Since` accordingly.
Version milestones to remember: `proxy_cache_revalidate` was added in Nginx 1.5.7; `proxy_cache_background_update` in 1.11.10. When deploying on older distributions, verify your binary version instead of relying solely on docs for the latest release.
