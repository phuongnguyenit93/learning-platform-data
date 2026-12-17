# Configuring proxy_cache, proxy_cache_key, and proxy_cache_valid

## 1. Why Cache at the Reverse Proxy?

In the **Caching** chapter of the **NETWORK_PROXY_NGINX** module, learners practice configuring Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS. The module scope also extends to caching, WebSocket, gRPC, access control, rate limiting, logging, and pre-backend troubleshooting.

When multiple clients request the same content, Nginx can cache responses from upstream. Subsequent requests with the same cache key within the validity period can be served directly from the cache, reducing backend calls, lowering latency, and saving application resources.

Three core directives in this lesson:

- `proxy_cache`: enables caching for a location and selects a shared memory zone.
- `proxy_cache_key`: determines which requests share a cache entry.
- `proxy_cache_valid`: sets cache duration by HTTP status when upstream does not provide an effective expiration policy.

Caching can serve stale/wrong data if the key omits a factor that alters the response, or leak user data if private responses are stored and replayed to someone else. Therefore, key design, TTL, and bypass/no-cache conditions must go hand in hand.

After this lesson, you will be able to:

1. Explain where reverse proxy caching operates in the request path.
2. Declare cache storage and a shared memory zone with `proxy_cache_path`.
3. Enable caching with `proxy_cache` and define cache keys.
4. Set TTLs per status with `proxy_cache_valid`.
5. Understand the impact of `Cache-Control`, `Expires`, `Set-Cookie`, and `Vary` from upstream.
6. Distinguish `proxy_cache_bypass` from `proxy_no_cache`.
7. Configure cache lock, revalidation, and stale responses.
8. Monitor HIT/MISS/BYPASS/EXPIRED via response headers and access logs.
9. Avoid accidentally caching content keyed by cookie, authorization, host, query string, or tenant.
10. Practice using an Nginx reverse proxy and an HTTP backend returning timestamps.

## 2. How Does Proxy Caching Work?

### 2.1. Request flow

Nginx receives a request, computes the cache key, and checks the cache zone. If a valid entry is found, Nginx returns the stored response. If no valid entry exists, Nginx forwards the request to upstream, receives the response, and stores it if eligible.

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx proxy_cache
    participant K as Cache storage
    participant U as Upstream app
    C->>N: GET /products/42
    N->>K: Look up cache key
    alt Valid entry
        K-->>N: Cached response
        N-->>C: Response (HIT)
    else No valid entry
        N->>U: Forward request
        U-->>N: HTTP response
        N->>K: Store response if eligible
        N-->>C: Response (MISS/EXPIRED)
    end
```

The reverse proxy cache sits between clients and the backend. Clients do not need to know where cache entries live; Nginx handles lookup, storage, expiration, and replaying responses.

### 2.2. Required components

| Component | Directive/Concept | Role |
| --- | --- | --- |
| Cache directory | `proxy_cache_path` | Where cached responses live on the filesystem |
| Shared memory zone | `keys_zone` in `proxy_cache_path` | Stores metadata and keys for fast worker lookup |
| Cache activation | `proxy_cache` | Enables the cache zone in a location |
| Cache key | `proxy_cache_key` | Identifies equivalent requests |
| Validity/TTL | `proxy_cache_valid` | Duration by status if response provides no other policy |
| Cache eligibility | Method and response headers | Determines whether the response is stored |
| Observability | `$upstream_cache_status` | Indicates the cache lookup result |

### 2.3. Cache is not a place to store every response

By default, Nginx proxy cache primarily caches GET and HEAD requests. Responses with directives such as `Cache-Control: private`, `no-cache`, `no-store`, `Set-Cookie`, or `Vary: *` may be excluded from caching per module rules. Upstream `X-Accel-Expires`, `Expires`, `Cache-Control`, and `Vary` headers also affect lifetime and cache variants.

Consequently, `proxy_cache_valid` is not a command that forces storing every response. It provides a fallback duration per status; upstream cacheability rules remain respected unless configuration actively alters that behavior.

## 3. Declaring Cache Storage with proxy_cache_path

### 3.1. Syntax and context

`proxy_cache_path` is declared in the `http` context, never inside `server` or `location`:

```nginx
http {
    proxy_cache_path /var/cache/nginx/proxy
        levels=1:2
        keys_zone=STATIC:100m
        max_size=10g
        inactive=60m
        use_temp_path=off;

    # server blocks...
}
```

Parameters:

| Parameter | Meaning |
| --- | --- |
| `/var/cache/nginx/proxy` | Root directory containing cache files |
| `levels=1:2` | Splits into subdirectories by trailing hash characters to avoid too many files in one directory |
| `keys_zone=STATIC:100m` | Creates shared memory zone named `STATIC`, size 100 MB |
| `max_size=10g` | Target limit for disk cache capacity |
| `inactive=60m` | Entries unaccessed for 60 minutes can be evicted by cache manager, regardless of TTL |
| `use_temp_path=off` | Writes temporary files directly on the cache filesystem instead of a separate temp directory |

The zone name `STATIC` will be referenced by `proxy_cache STATIC;`. Zone names must be unique within the configuration.

### 3.2. Cache directory and shared memory zone are distinct

- **Cache directory** holds response contents on disk.
- **Shared memory zone** holds metadata and keys for Nginx entry lookups.
- **Cache manager** manages capacity and evicts entries per policy.
- **Cache loader** loads metadata of existing cache files after Nginx starts.

`keys_zone=STATIC:100m` does not mean cached responses are capped at 100 MB. That is shared memory for metadata/keys. Disk cache file size is controlled separately via `max_size`.

Zone size must match cache key count and workload. A cache with millions of entries needs more metadata than one with a few thousand entries; monitor memory and logs instead of picking an arbitrary size.

### 3.3. Cache filesystem permissions

Nginx needs permission to create and write cache files. The cache directory must exist per deployment method, sit on a filesystem with adequate space, and allow appropriate worker/cache manager access.

For example on Linux, if workers run as `www-data`:

```bash
sudo install -d -o www-data -g www-data -m 0750 /var/cache/nginx/proxy
```

If workers run as `nginx`, substitute the corresponding user/group. Do not grant `777` to the cache directory. With SELinux/AppArmor, systemd sandboxing, or containers, ensure policies/mounts also permit writing to the cache path.

### 3.4. max_size and inactive are not TTL

These two parameters are often confused:

- `proxy_cache_valid` determines a response's validity period by status when no other expiration policy exists.
- `inactive` evicts entries unaccessed for a period of time, even if the response still has remaining TTL.
- `max_size` sets a target capacity limit; the cache manager can evict old entries to bring usage down to the threshold.

For example, if a response has a 24-hour TTL yet nobody accesses it for 60 minutes while `inactive=60m`, the entry can be cleaned up before 24 hours elapse. Conversely, a frequently accessed entry can stay on disk longer than its TTL, though it will not be treated as fresh after expiration.

## 4. Enabling Cache with proxy_cache

### 4.1. Basic configuration

Suppose an upstream group is declared:

```nginx
upstream app_backend {
    server 127.0.0.1:9000;
    server 127.0.0.1:9001;
}
```

Enable cache in a location:

```nginx
location /catalog/ {
    proxy_pass http://app_backend;

    proxy_cache STATIC;
    proxy_cache_valid 200 10m;
    proxy_cache_valid 301 302 1m;

    add_header X-Cache-Status $upstream_cache_status always;
}
```

`proxy_cache STATIC;` enables cache zone `STATIC` for requests passing through the location. The two `proxy_cache_valid` lines set durations for status 200 and 301/302 responses if upstream sends no active cache expiration policy.

It is unnecessary to cache every application endpoint. Typically enable it only for GET/HEAD with stable responses, such as public catalogs, info pages, or read APIs shareable across multiple clients.

### 4.2. Choosing appropriate locations

Example caching only public catalogs:

```nginx
location ^~ /api/public/catalog/ {
    proxy_pass http://app_backend;

    proxy_cache STATIC;
    proxy_cache_key "$scheme|$host|$request_uri";
    proxy_cache_valid 200 5m;
    proxy_cache_valid 404 30s;

    add_header X-Cache-Status $upstream_cache_status always;
}

location ^~ /api/private/ {
    proxy_pass http://app_backend;
    # Do not enable proxy_cache here.
}
```

The private location does not use shared caching. If responses contain user data or access permissions depend on identity, default to letting the backend respond directly or design a carefully reviewed dedicated cache key and policy.

### 4.3. Request methods

By default, Nginx caches GET and HEAD methods. Additional methods can be configured via `proxy_cache_methods`, but you should not cache POST/PUT/PATCH merely to reduce load. Write methods often have side effects, bodies, and personalization; improper caching can drop operations or return wrong responses.

`proxy_cache_convert_head` is on by default to handle HEAD like GET in the cache. If altering this behavior, re-verify cache keys and equivalence between HEAD/GET.

## 5. Designing Cache Keys with proxy_cache_key

### 5.1. The cache key determines which requests share a response

A cache key must include every factor that can alter the response. If two requests share a key, Nginx can share the cache entry.

Configuration:

```nginx
proxy_cache_key "$scheme|$host|$request_uri";
```

Where:

- `$scheme`: distinguishes HTTP and HTTPS if responses depend on scheme.
- `$host`: distinguishes virtual hosts/domains.
- `$request_uri`: URI sent by the client, including path and query string.

Examples:

| Request | Illustrative cache key |
| --- | --- |
| `https://shop.example.test/catalog?page=1` | `https\|shop.example.test\|/catalog?page=1` |
| `https://shop.example.test/catalog?page=2` | `https\|shop.example.test\|/catalog?page=2` |
| `https://api.example.test/catalog?page=1` | `https\|api.example.test\|/catalog?page=1` |

The `|` separator makes components easier to read while debugging. You do not have to use that exact string; what matters is that the key accurately distinguishes differing responses.

### 5.2. Query strings can change content

`$request_uri` includes the query string. Thus `/search?q=nginx` and `/search?q=apache` have different keys.

If `$uri` is used instead of `$request_uri`, the query string is absent from the key. Two requests with the same path yet different parameters can share a cache entry and return wrong results.

Only drop query strings from the key after proving queries do not affect responses, or after intentionally normalizing parameters. Do not strip pagination, filter, language, or format parameters if the backend uses them to build responses.

### 5.3. Host and upstream host

If multiple virtual hosts share one upstream group, the key should distinguish hostname when content differs by domain. If the key uses only `$proxy_host` or upstream address, domains can accidentally share responses.

Conversely, if multiple hostnames genuinely serve identical content and policy permits sharing, you can normalize the host. This decision must be based on how the backend handles `Host`, tenants, and site configuration.

### 5.4. Headers and Vary

If responses depend on a header such as `Accept-Language`, the backend should return:

```http
Vary: Accept-Language
```

Nginx uses `Vary` to store appropriate variants. Responses with `Vary: *` are not cached under default rules.

If the application alters content by header without sending `Vary`, the cache may return the wrong language or format. Fix the HTTP contract at the backend or include the necessary variation dimension in the cache key.

### 5.5. Cookies, authorization, and personalized content

A page may differ by session cookie, bearer token, tenant, or user permissions. Do not use a shared cache key consisting solely of URL for personalized responses.

A common safe pattern is bypassing cache when requests have cookies or authorization, while preventing storage of corresponding responses:

```nginx
location /api/ {
    proxy_pass http://app_backend;

    proxy_cache STATIC;
    proxy_cache_key "$scheme|$host|$request_uri";

    proxy_cache_bypass $http_authorization $http_cookie;
    proxy_no_cache $http_authorization $http_cookie $upstream_http_set_cookie;

    proxy_cache_valid 200 5m;
    add_header X-Cache-Status $upstream_cache_status always;
}
```

This configuration intentionally skips cache for requests with Authorization or Cookie, and avoids caching responses meeting those conditions or upstream responses containing `Set-Cookie`. If the application has identity-unrelated cookies, you can build narrower conditions after fully understanding the cookie contract; bypassing all cookies by default is safer and easier to reason about.

## 6. Setting Expiration with proxy_cache_valid

### 6.1. Syntax

```nginx
proxy_cache_valid [code ...] time;
```

Example:

```nginx
proxy_cache_valid 200 302 10m;
proxy_cache_valid 404 1m;
proxy_cache_valid any 30s;
```

| Configuration | Meaning |
| --- | --- |
| `200 302 10m` | Status 200 and 302 responses have a 10-minute lifetime |
| `404 1m` | Status 404 responses have a 1-minute lifetime |
| `any 30s` | Remaining statuses have a 30-second lifetime if no higher-priority response header policy applies |

Do not use `any` with a long TTL without assessing 4xx/5xx impact. A transient backend error cached can cause clients to keep receiving errors after the backend recovers.

### 6.2. Order and duration by response status

Multiple lines can be defined so each status gets an appropriate TTL:

```nginx
location /catalog/ {
    proxy_pass http://app_backend;

    proxy_cache STATIC;
    proxy_cache_valid 200 10m;
    proxy_cache_valid 301 302 2m;
    proxy_cache_valid 404 20s;
}
```

Catalog 200 responses may remain stable longer than 404s. A short TTL for 404s avoids holding a "not found" result for long after new content is created.

Cache durations must fit freshness requirements, invalidation capabilities, and staleness tolerance. There is no single right TTL for every endpoint.

### 6.3. Upstream cache headers can dictate TTL

Nginx considers response headers such as:

- `X-Accel-Expires`: cache lifetime specified by upstream.
- `Expires`: HTTP expiration date/time.
- `Cache-Control`: cache directives like `max-age`, `s-maxage`, `private`, `no-cache`, `no-store`.
- `Set-Cookie`: by default causes responses not to be cached.
- `Vary`: creates cache variants by header; `Vary: *` is not cached.

`proxy_cache_valid` supplies duration by status when upstream sets no other effective cache lifetime. If upstream returns `Cache-Control: no-store`, Nginx should not store the response simply because `proxy_cache_valid` is configured.

Do not use `proxy_ignore_headers` to ignore `Cache-Control`, `Set-Cookie`, or `Vary` merely to increase cache hits. Ignoring those headers can cause personal data or non-shareable responses to be stored and served to other clients.

### 6.4. Distinguishing TTL from browser cache

`proxy_cache_valid` controls Nginx's internal cache. It does not automatically equate to the TTL used by browsers or external CDNs. `Cache-Control` headers sent to clients can originate from upstream, Nginx `expires`, or `add_header`.

Design separately:

1. How long Nginx stores upstream responses.
2. How long browsers/CDNs are allowed to store responses.
3. How the backend updates content and how caches are revalidated or invalidated.

Do not emit `Cache-Control: public` for personalized responses just to increase cache efficiency.

## 7. Bypassing Requests and Preventing Response Storage

### 7.1. proxy_cache_bypass

`proxy_cache_bypass` determines when Nginx **does not read/use cache** for the current request. If any condition evaluates to non-empty and non-`"0"`, the request bypasses cache and goes to upstream.

Example:

```nginx
proxy_cache_bypass $http_authorization $http_cookie;
```

Requests with Authorization or Cookie proceed to the backend instead of receiving a cached response.

### 7.2. proxy_no_cache

`proxy_no_cache` determines when Nginx **does not store the response** received from upstream into the cache.

Example:

```nginx
proxy_no_cache $http_authorization $http_cookie $upstream_http_set_cookie;
```

Requests with personal info or upstream responses setting cookies will not create new cache entries.

### 7.3. Why are both usually required?

| Directive | Controls | If only this directive is used |
| --- | --- | --- |
| `proxy_cache_bypass` | Do not read cache entry for request | Upstream response can still be stored if eligible |
| `proxy_no_cache` | Do not store response in cache | Request can still read an existing entry if not bypassed |

For authenticated routes, both are usually required: authenticated requests do not receive shared cache and private responses are not stored. With only `proxy_no_cache`, a cookie-bearing request can still get a HIT created by another request sharing the key. With only `proxy_cache_bypass`, the private response just fetched from upstream can still be stored for the next request.

### 7.4. Conditional bypass for debugging

A dedicated query parameter can be added for lab/staging environments:

```nginx
proxy_cache_bypass $arg_nocache;
proxy_no_cache $arg_nocache;
```

A `?nocache=1` request both bypasses existing cache and prevents storing the new response. Do not leave an arbitrary debug parameter open as a public bypass path in production if it allows overloading the backend.

## 8. Cache Lock, Revalidation, and Stale Responses

### 8.1. Cache stampede and proxy_cache_lock

When an entry expires, multiple concurrent requests can all see a cache miss and hit the backend simultaneously. This creates a load burst, commonly called a cache stampede.

Enable cache lock:

```nginx
location /catalog/ {
    proxy_pass http://app_backend;

    proxy_cache STATIC;
    proxy_cache_key "$scheme|$host|$request_uri";
    proxy_cache_valid 200 5m;

    proxy_cache_lock on;
    proxy_cache_lock_timeout 5s;
    proxy_cache_lock_age 10s;
}
```

With `proxy_cache_lock on`, one request is permitted to fetch the response from upstream to populate the cache entry; other requests with the same key wait for the cached result instead of simultaneously firing upstream requests.

`proxy_cache_lock_timeout` limits how long a request waits for the lock. Once exceeded, the request may be sent to upstream; the timed-out waiting request's response is not used to populate the cache under lock rules. `proxy_cache_lock_age` allows an additional request to go upstream if the lock-holding request has not finished within the specified period.

Choose timeouts based on real response times. Too short a lock loses stampede protection; too long makes clients wait excessively.

### 8.2. Revalidation with proxy_cache_revalidate

When a cache entry expires, Nginx can revalidate with upstream via conditional requests if the previous response had validators such as `Last-Modified` or `ETag`:

```nginx
proxy_cache_revalidate on;
```

Upstream can return `304 Not Modified`, indicating content is unchanged. Nginx updates freshness metadata and continues using the cached content, saving bandwidth compared to re-downloading the full response.

Revalidation is effective only when upstream emits valid validators and supports conditional requests. Do not confuse 304 with a new response body; 304 confirms the stored representation remains valid.

### 8.3. Serving stale when upstream errors or is updating

Nginx can be permitted to return an old entry in certain scenarios:

```nginx
proxy_cache_use_stale
    error
    timeout
    invalid_header
    updating
    http_500
    http_502
    http_503
    http_504;
```

The conditions mean:

- `error`, `timeout`, `invalid_header`: connection or upstream response errors.
- `http_500` through `http_504`: the specified server error statuses.
- `updating`: another request is currently updating the entry; the current request can receive the stale copy while waiting.

Stale keeps services operating when the backend is temporarily unavailable, though data may be outdated. Enable only for stale-tolerant content; do not arbitrarily apply to balances, payment states, access permissions, or data requiring immediate consistency.

### 8.4. Background update

`proxy_cache_background_update on` allows Nginx to initiate a background request to update a stale entry while the client receives the stale response, when paired with an appropriate stale configuration:

```nginx
proxy_cache_background_update on;
proxy_cache_use_stale updating error timeout
    http_500 http_502 http_503 http_504;
```

Verify your Nginx version supports this directive and test behavior against a real upstream. Background update does not make stale data instantaneously fresh; it is a strategy balancing availability and freshness.

## 9. Observing Cache Hits and Misses

### 9.1. The $upstream_cache_status variable

Nginx provides `$upstream_cache_status` to observe cache outcomes:

| Value | Meaning |
| --- | --- |
| `MISS` | No valid entry found; request forwarded to upstream |
| `HIT` | Response returned from cache |
| `BYPASS` | Request configured to skip cache |
| `EXPIRED` | Entry expired; Nginx fetches new response from upstream |
| `STALE` | Nginx returned stale response per configured conditions |
| `UPDATING` | Nginx returned stale while entry is being updated |
| `REVALIDATED` | Entry revalidated and remains usable |
| `-` | Cache not applied or no corresponding cache status |

### 9.2. Sending cache status to clients in test environments

Inside location:

```nginx
add_header X-Cache-Status $upstream_cache_status always;
```

Clients can inspect the header:

```bash
curl -i https://cache.example.test/catalog/items
```

This header is useful in staging/labs. In public production, consider whether to expose internal cache details; you may keep this information strictly in access logs.

### 9.3. Logging cache status and upstream timing

```nginx
log_format cache_timing
    '$time_iso8601 "$request" status=$status '
    'cache=$upstream_cache_status '
    'upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'request_time=$request_time '
    'upstream_time="$upstream_response_time"';

server {
    access_log /var/log/nginx/cache-access.log cache_timing;

    location /catalog/ {
        proxy_pass http://app_backend;
        proxy_cache STATIC;
        proxy_cache_valid 200 5m;
        add_header X-Cache-Status $upstream_cache_status always;
    }
}
```

When reading logs:

- Rising `HIT` shows the cache is serving requests.
- Continuous `MISS` can be caused by overly volatile keys, short TTLs, or low repeat traffic.
- `BYPASS` can be caused by cookies/authorization or bypass conditions.
- Frequent `EXPIRED` can indicate too short a TTL or content regularly requested after expiry.
- `STALE` shows Nginx is prioritizing availability per configured policy.

Do not optimize solely by raising the hit ratio. Verify responses are correct for the user, tenant, language, and timing.

## 10. Complete Configuration Example for a Public Catalog

The following example combines cache path, key, TTL, bypass, lock, stale, and logging:

```nginx
http {
    proxy_cache_path /var/cache/nginx/catalog
        levels=1:2
        keys_zone=CATALOG:50m
        max_size=5g
        inactive=30m
        use_temp_path=off;

    upstream catalog_backend {
        server 10.0.0.11:8080;
        server 10.0.0.12:8080;
    }

    log_format catalog_cache
        '$time_iso8601 "$request" status=$status '
        'cache=$upstream_cache_status '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'request_time=$request_time';

    server {
        listen 443 ssl;
        http2 on;
        server_name shop.example.test;

        ssl_certificate     /etc/nginx/tls/shop/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/shop/privkey.pem;

        access_log /var/log/nginx/catalog-cache.log catalog_cache;

        location ^~ /api/public/catalog/ {
            proxy_pass http://catalog_backend;

            proxy_cache CATALOG;
            proxy_cache_key "$scheme|$host|$request_uri";

            proxy_cache_valid 200 5m;
            proxy_cache_valid 404 20s;

            proxy_cache_lock on;
            proxy_cache_revalidate on;
            proxy_cache_use_stale error timeout updating
                http_500 http_502 http_503 http_504;

            proxy_cache_bypass $http_authorization $http_cookie;
            proxy_no_cache $http_authorization $http_cookie
                $upstream_http_set_cookie;

            add_header X-Cache-Status $upstream_cache_status always;
        }

        location ^~ /api/private/ {
            proxy_pass http://catalog_backend;
            # Do not share-cache personalized responses.
        }
    }
}
```

This is a template for learning how to combine directives. Before real-world use, you must:

- Create the cache directory and grant permissions to the Nginx worker.
- Confirm upstream does not return personalized responses under public URLs.
- Check backend `Vary`, `Cache-Control`, `Set-Cookie`, and validators.
- Confirm query string and host are present in the cache key if they alter the response.
- Verify TLS, `nginx -t`, logs, and repeated request outcomes.
- Choose TTLs according to freshness requirements and content update plans.

## 11. Lab: Observing MISS, HIT, and EXPIRED

The lab uses a Python HTTP backend returning a timestamp whenever called. Nginx caches 200 responses for 20 seconds. On repeated requests within the TTL, the timestamp must stay identical and cache status transitions from MISS to HIT.

### 11.1. Create the timestamp backend

Create the lab directory and `backend.py`:

```bash
mkdir -p /tmp/nginx-cache-lab
cd /tmp/nginx-cache-lab
```

```python
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        generated = datetime.now(timezone.utc).isoformat()
        body = (
            f"path={self.path}\n"
            f"generated_at={generated}\n"
        ).encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        # Intentionally omit Cache-Control/Expires to test proxy_cache_valid.
        self.end_headers()
        self.wfile.write(body)
        print(f"generated response for {self.path} at {generated}")

    def log_message(self, fmt, *args):
        print(fmt % args)

if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 19080), Handler)
    print("backend listening on 127.0.0.1:19080")
    server.serve_forever()
```

Run the backend in a separate terminal:

```bash
python3 backend.py
```

The backend listens only on loopback with no authentication; use only in local labs.

### 11.2. Create the cache directory

For example, if the worker user is `www-data`:

```bash
sudo install -d -o www-data -g www-data -m 0750 /tmp/nginx-cache-lab/cache
```

Replace user/group with the actual worker identity. The cache directory needs appropriate write permissions; do not use mode `0777`.

### 11.3. Standalone Nginx configuration

Create `/tmp/nginx-cache-lab.conf`:

```nginx
user www-data www-data;
worker_processes 1;
pid /tmp/nginx-cache-lab.pid;
error_log /tmp/nginx-cache-lab-error.log info;

events {
    worker_connections 256;
}

http {
    proxy_cache_path /tmp/nginx-cache-lab/cache
        levels=1:2
        keys_zone=LAB:10m
        max_size=100m
        inactive=5m
        use_temp_path=off;

    log_format cache_lab
        '$time_iso8601 "$request" status=$status '
        'cache=$upstream_cache_status '
        'upstream="$upstream_addr" '
        'upstream_time="$upstream_response_time"';

    access_log /tmp/nginx-cache-lab-access.log cache_lab;

    server {
        listen 127.0.0.1:18084;
        server_name localhost;

        location / {
            proxy_pass http://127.0.0.1:19080;

            proxy_cache LAB;
            proxy_cache_key "$scheme|$host|$request_uri";
            proxy_cache_valid 200 20s;

            add_header X-Cache-Status $upstream_cache_status always;
        }
    }
}
```

This configuration is a standalone `main`-level instance. If your Nginx version or environment uses another user, adjust the `user` line and cache directory permissions accordingly. Do not paste the entire `events`/`http` block into a running production config.

Test and start the lab instance:

```bash
sudo nginx -t -c /tmp/nginx-cache-lab.conf
sudo nginx -c /tmp/nginx-cache-lab.conf
```

### 11.4. Observe MISS then HIT

First request:

```bash
curl -i http://127.0.0.1:18084/time
```

Expect header `X-Cache-Status: MISS` and a body with a fresh timestamp.

Send the same request again:

```bash
curl -i http://127.0.0.1:18084/time
```

Expect `X-Cache-Status: HIT` and the exact same timestamp as the first call. The backend does not need to generate a new response on HIT.

### 11.5. Test keys with query strings

Send two URIs:

```bash
curl -i "http://127.0.0.1:18084/time?lang=vi"
curl -i "http://127.0.0.1:18084/time?lang=en"
```

Because the key uses `$request_uri`, two different queries create different cache keys. The first call to each URI will be MISS; repeated requests to the same URI become HIT.

### 11.6. Observe expiration

Wait more than 20 seconds and send again:

```bash
sleep 21
curl -i http://127.0.0.1:18084/time
```

Expect cache status `EXPIRED` or the corresponding miss status depending on version and scenario, after which the backend generates a new timestamp. Send again to observe HIT with the new timestamp.

### 11.7. Read logs and stop the lab

Read logs:

```bash
tail -n 30 /tmp/nginx-cache-lab-access.log
tail -n 30 /tmp/nginx-cache-lab-error.log
```

Cross-check cache status against the number of times the backend printed `generated response`. Once done, stop the lab Nginx instance:

```bash
sudo nginx -s quit -c /tmp/nginx-cache-lab.conf
```

Stop the Python server with Ctrl+C. Delete `/tmp/nginx-cache-lab` only after confirming it is strictly lab data and no processes are using it.

## 12. Common Cache Mistakes

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Every request is MISS | Key changes continuously, TTL expired, backend sends `no-store`, request bypassed | Log `$upstream_cache_status`, key, and response headers |
| Old response returned too long | Long upstream TTL, `inactive` mistaken for TTL, stale policy | Check `Cache-Control`, `X-Accel-Expires`, `proxy_cache_valid` |
| Two hostnames return mixed-up content | Cache key omits host when upstream is shared | Add `$host` or required hostname dimension |
| Different queries return same content | Used `$uri` and omitted query from key | Use `$request_uri` or a key containing meaningful parameters |
| User A receives User B's response | Cache key missing personalization dimension or cookie/auth not bypassed | Bypass and no-cache private responses; inspect `Vary` |
| Response with Set-Cookie still stored | Ignored cacheability headers or wrong policy | Check `proxy_ignore_headers`, `proxy_no_cache` |
| Backend overloaded when entry expires | Cache stampede | Enable `proxy_cache_lock`, check concurrent requests |
| Client receives stale on backend error | `proxy_cache_use_stale` permits it | Check freshness requirements and stale conditions |
| Cache directory reports Permission denied | Worker/cache manager cannot write or MAC/sandbox blocks | `namei -l`, owner/group, ACL, SELinux/AppArmor |
| Cache unused after restart | Different path/mount, cache files lost, zone config changed | Check cache path, volume, and startup logs |
| HEAD and GET behave unexpectedly | `proxy_cache_convert_head` or differing cache keys | Check method, conversion, and key |
| `proxy_cache_valid` does not behave as expected | Upstream sends expiration headers or response is non-cacheable | Read `Cache-Control`, `Expires`, `Set-Cookie`, `Vary` |

## 13. Practice Exercises

### Exercise A — Compute the cache key

Configuration:

```nginx
proxy_cache_key "$scheme|$host|$request_uri";
```

Two requests:

```text
https://shop.example.test/items?page=1
https://shop.example.test/items?page=2
```

**Question:** Do the two requests share a cache entry?

**Answer:** No. `$request_uri` includes the query string so `page=1` and `page=2` generate different keys.

### Exercise B — Choose TTL by status

The catalog returns 200 when data is found and 404 when a product is missing. 200 content changes slowly, yet new products may be created shortly after a 404 request occurred.

**Task:** choose reasonable TTLs.

**Suggested Answer:**

```nginx
proxy_cache_valid 200 5m;
proxy_cache_valid 404 20s;
```

404 gets a short TTL to avoid holding a "not found" result for long. Real values depend on update frequency and freshness requirements.

### Exercise C — Distinguish bypass and no_cache

A request with a session cookie must always go to the backend, and its response must not be saved in the cache.

**Answer:**

```nginx
proxy_cache_bypass $http_cookie;
proxy_no_cache $http_cookie $upstream_http_set_cookie;
```

`proxy_cache_bypass` prevents reading cache; `proxy_no_cache` prevents saving the response.

### Exercise D — Upstream returns Cache-Control no-store

The location has `proxy_cache_valid 200 10m`, yet upstream returns `Cache-Control: no-store`.

**Question:** Does Nginx store the response?

**Answer:** By default, no. Upstream cacheability headers take effect; `proxy_cache_valid` does not force storing responses marked `no-store`. Do not ignore this header if the response contains private data or is forbidden from storage.

### Exercise E — Cache stampede

A popular URL expires simultaneously and 500 requests arrive in one second.

**Task:** which directive helps reduce the burst to the backend?

**Answer:** `proxy_cache_lock on;` allows one request to populate the cache entry while same-key requests wait; also tune `proxy_cache_lock_timeout` and `proxy_cache_lock_age`.

### Exercise F — Is stale appropriate?

The catalog backend temporarily fails. Cache holds a 2-minute-old response. The account balance endpoint also has a 2-minute-old response.

**Question:** should stale be used for both?

**Answer:** Public catalogs can accept stale if products and prices have an appropriate freshness policy. Account balances generally should not serve stale because it can cause wrong decisions; consistency and business safety requirements must be evaluated.

### Exercise G — Find why there are no HITs

Access logs always show `MISS`, the key contains `$request_uri`, and upstream returns `Cache-Control: private`.

**Answer:** The response is marked private by upstream so it is not stored under default rules. Check whether the endpoint is genuinely public data; if private is intentional, keep it uncached. Do not strip headers just to boost the hit ratio.

## 14. Checklist Before Enabling Production Proxy Cache

- [ ] Cache path is declared in the `http` context with a unique zone name.
- [ ] Cache directory exists, has adequate capacity, and workers/cache manager have proper permissions.
- [ ] `max_size`, `inactive`, `levels`, and `keys_zone` fit entry count and filesystem.
- [ ] Caching is enabled only for safely shareable routes and methods.
- [ ] Cache key includes scheme/host/path/query or dimensions that actually alter responses.
- [ ] Headers altering responses are represented via `Vary` or matching key dimensions.
- [ ] Cookies, Authorization, and tenant/user data are appropriately bypassed/no-cached.
- [ ] `proxy_cache_bypass` and `proxy_no_cache` are distinguished and configured for their exact targets.
- [ ] `proxy_cache_valid` sets appropriate per-status TTLs; errors are not arbitrarily cached for long periods.
- [ ] Inspected `Cache-Control`, `Expires`, `X-Accel-Expires`, `Set-Cookie`, and `Vary` from upstream.
- [ ] Cacheability headers are not ignored without evaluating security and personal data risks.
- [ ] Cache lock is considered for hot keys and stampede-prone backends.
- [ ] Revalidation/stale are enabled only when backend and business logic support such freshness.
- [ ] Retries/stale do not mask data write errors or financial state.
- [ ] `$upstream_cache_status` is logged; debug headers are enabled only in appropriate environments.
- [ ] Tested MISS, HIT, EXPIRED, BYPASS, different queries, and private responses.
- [ ] Tested behavior across restarts, full cache path, slow upstream, and upstream errors.
- [ ] Run `nginx -t` before reloading and monitor hit ratio alongside correctness after deployment.

## 15. References

- [NGINX proxy module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html) — `proxy_cache_path`, `proxy_cache`, `proxy_cache_key`, `proxy_cache_valid`, bypass, no-cache, stale, and lock.
- [NGINX caching guide](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache) — cache directives and related behavior.
- [RFC 9111: HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) — semantics of `Cache-Control`, freshness, validation, and shared caches.

---

### Remember

`proxy_cache_path` creates response storage and a shared memory zone; `proxy_cache` enables the zone for a location; `proxy_cache_key` determines which requests are treated as equivalent; `proxy_cache_valid` sets TTLs by status when upstream does not provide an effective expiration policy. Cache keys must distinguish host, path, query, and every dimension altering the response.

Distinguish `proxy_cache_bypass` (do not read cache for the request) from `proxy_no_cache` (do not store the response). For personal data, cookies, or authorization, default to not using shared cache. Monitor `$upstream_cache_status`, respect `Cache-Control`/`Set-Cookie`/`Vary`, and enable stale, revalidation, or cache lock only when you understand their impact on freshness and data correctness.
