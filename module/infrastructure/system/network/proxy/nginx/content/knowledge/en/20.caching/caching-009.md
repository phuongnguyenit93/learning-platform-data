# Observing HIT, MISS, BYPASS, EXPIRED, and STALE via `$upstream_cache_status`

## 1. Why Observe Cache Status?

When Nginx acts as a reverse proxy, `proxy_cache` can cache responses from upstream to serve subsequent requests. Caching helps reduce requests reaching the application, lower latency, and stabilize the system when upstream faces high load. However, merely enabling caching is not enough to know whether the system is operating correctly.

A request may be served directly from cache, find no stored copy, skip cache due to request conditions, encounter an expired entry, temporarily serve a stale copy on upstream error, or validate an old entry with upstream.

Nginx provides the `$upstream_cache_status` variable to observe cache access outcomes for requests traversing the proxy module. Common statuses include `HIT`, `MISS`, `BYPASS`, `EXPIRED`, `STALE`, `UPDATING`, and `REVALIDATED`.

This variable answers **how Nginx handled caching for the request**. It is not an HTTP response status, nor does it directly indicate whether application business logic succeeded or failed.

In the **NETWORK_PROXY_NGINX** module, learners need to know how to enable proxy cache, log status, cross-check against upstream status, and interpret these statuses to diagnose cache hit ratio, cache bypass, stale content, and backend errors.

**Learning objectives:** after this lesson, learners can configure `proxy_cache_path` and `proxy_cache`, log `$upstream_cache_status` in access logs, distinguish seven statuses, understand the roles of `proxy_cache_bypass` and `proxy_no_cache`, enable revalidation/stale/background update, and investigate abnormal results.

## 2. Basic Processing Flow of Proxy Cache

~~~mermaid
flowchart TD
    A["Client sends request"] --> B["Nginx builds cache key"]
    B --> C{"Allowed to look up cache?"}
    C -->|No| D["BYPASS: send request to upstream"]
    C -->|Yes| E{"Fresh entry exists?"}
    E -->|Yes| F["HIT: return response from cache"]
    E -->|No entry| G["MISS: call upstream"]
    E -->|Entry expired| H{"Can serve stale?"}
    H -->|Yes| I["STALE or UPDATING: return old copy"]
    H -->|No| J["EXPIRED: call upstream"]
    J --> K{"Revalidate and upstream returns 304?"}
    K -->|Yes| L["REVALIDATED: use stored body"]
    K -->|No| M["Store new response if cacheable"]
    D --> N["Return upstream response"]
    G --> M
    M --> N
~~~

The diagram illustrates the main branches. Final status depends on cache key, freshness, bypass conditions, upstream response headers, and enabled cache directives.

### 2.1. Caching has two independent steps

A request can be evaluated at two points:

1. **Cache read:** does Nginx look up and use an existing entry?
2. **Cache write:** is the response just received from upstream eligible for storage?

| Purpose | Directive |
| --- | --- |
| Select cache zone | `proxy_cache` |
| Skip reading cache per request condition | `proxy_cache_bypass` |
| Prevent storing upstream response per condition | `proxy_no_cache` |
| Set cache duration by status | `proxy_cache_valid` |
| Permit serving stale responses | `proxy_cache_use_stale` |

In particular, `proxy_cache_bypass` and `proxy_no_cache` do not substitute for one another. If a request contains cookies or Authorization and must avoid both reading and writing cache, both typically need to be configured with the same conditions.

## 3. Preparing the Cache Zone with proxy_cache_path

### 3.1. Declaring the cache zone

The `proxy_cache_path` directive is declared in the `http` context:

~~~nginx
http {
    proxy_cache_path /var/cache/nginx/app
        levels=1:2
        keys_zone=APP_CACHE:100m
        max_size=10g
        inactive=60m
        use_temp_path=off;
}
~~~

| Parameter | Role |
| --- | --- |
| Path /var/cache/nginx/app | Where cache files live on disk |
| levels=1:2 | Splits cache files into subdirectories to avoid too many files in one directory |
| keys_zone=APP_CACHE:100m | Creates shared memory zone named APP_CACHE storing cache metadata/keys |
| max_size=10g | Disk cache size limit enforced by the cache manager |
| inactive=60m | Entries unaccessed for 60 minutes can be evicted even if validity has not expired |
| use_temp_path=off | Writes temporary files inside the cache structure instead of a separate temp directory |

`keys_zone` is shared memory among workers for cache metadata lookups; the 100 MB size is **not** the cached body capacity. Bodies are stored in the cache directory on disk.

`max_size` is a limit maintained by the cache manager evicting entries when needed. It does not guarantee usage can never exceed the limit momentarily under heavy load or before cleanup finishes.

`inactive` measures unaccessed time, not freshness time. An entry may still be fresh yet get evicted because it went unused during the inactive window.

### 3.2. Attaching the zone to server/location

~~~nginx
location /catalog/ {
    proxy_pass http://catalog_backend;
    proxy_cache APP_CACHE;
}
~~~

The name after `proxy_cache` must match the zone name declared in `keys_zone`. Merely declaring `proxy_cache_path` without enabling `proxy_cache` in the proxy location means requests will not use that cache zone.

### 3.3. Directory permissions

Nginx workers must have permissions to create and read files in the cache directory. When initializing the environment, create the directory and assign owner/group matching the Nginx worker user. If permissions are wrong, the error log may record permission denied errors and caching will not work as expected.

Do not place the cache directory in a temp directory subject to unexpected OS cleanup. Monitor disk space, inodes, and permissions.

## 4. Cache Key Determines Which Requests Share an Entry

### 4.1. Default key

By default, Nginx uses a cache key of the form:

~~~nginx
proxy_cache_key $scheme$proxy_host$request_uri;
~~~

The key combines scheme, proxy host, and original URI including query string. Two requests with different keys look up two different cache entries.

Example:

~~~text
https://api.example.test/catalog?page=1
https://api.example.test/catalog?page=2
~~~

Both URLs have different query strings and therefore typically produce different cache keys.

### 4.2. When to customize the key?

~~~nginx
proxy_cache_key "$scheme|$host|$request_uri";
~~~

However, do not add variables to the key just because you can. Keys with too many dimensions lower the cache hit ratio and create duplicates. Keys missing distinguishing dimensions can cause users to receive wrong responses. GET and HEAD should generally share cache entries; include method in the key only if the application genuinely needs them cached as distinct representations and proxy cache's HEAD-to-GET conversion behavior has been checked.

Before dropping or normalizing query strings, verify which query parameters alter content. If page, locale, currency, format, or filters affect the response, the cache key must reflect those values.

### 4.3. Cookies and Authorization do not automatically become cache keys

If upstream generates content by cookie or login info, do not assume the cache automatically separates every user. Choose one of these approaches:

- Skip cache lookup and do not store responses for requests with private identity.
- Design a cache key with a safe partitioning component if per-user-group caching is truly needed.
- Separate public endpoints and personalized endpoints into distinct locations/policies.

Do not put raw tokens or session cookies into cache keys or access logs. If partitioning by identity is necessary, use a stable, controlled identifier and assess data exposure risk.

### 4.4. Vary and representation

Nginx proxy cache respects the `Vary` header from upstream. If responses vary by `Accept-Encoding` or headers listed in Vary, the cache must distinguish corresponding representations.

Inspect upstream responses and cache keys before manually adding header variables to the key. Avoid creating two conflicting representation-distinguishing mechanisms.

## 5. Meaning of $upstream_cache_status

This is the variable to record to understand how Nginx interacted with the cache.

| Status | Meaning | Typical Behavior |
| --- | --- | --- |
| `HIT` | Found a fresh response in cache | Returns response from cache, usually without calling upstream |
| `MISS` | No matching entry in cache | Calls upstream; response can be stored if cacheable |
| `BYPASS` | Request skipped cache lookup due to bypass conditions | Calls upstream; response storage still depends on other conditions and policies |
| `EXPIRED` | Entry exists but validity expired | Calls upstream to fetch new representation or revalidate |
| `STALE` | Stale entry used instead of failing/unavailable upstream response | Returns old response per stale policy |
| `UPDATING` | Stale entry used while another request updates cache | Returns old copy while update runs in background |
| `REVALIDATED` | Stale entry confirmed still valid by upstream | Uses stored body and updates cache metadata |

If the access log displays a dash instead of a status, check whether the request traversed a proxy location with caching enabled and whether the variable applies in that context. A dash is not an extra cache status and should not be interpreted as MISS or BYPASS.

### 5.1. HIT

`HIT` means Nginx found a matching entry and the entry is still fresh. The response is served from cache:

~~~text
cache_status=HIT upstream_status=-
~~~

`$upstream_status` may have no value because Nginx did not need to call upstream for this request. This is the normal signature of a cache hit.

### 5.2. MISS

`MISS` means no entry was found for the current cache key. Nginx sends the request to upstream:

~~~text
cache_status=MISS upstream_status=200
~~~

If the response is eligible for caching, Nginx can save it. Subsequent requests with the same key, within validity, and not bypassed can become HIT.

MISS is not necessarily an error. First-time requests, new URLs, new query strings, or recently evicted entries all produce MISS.

### 5.3. BYPASS

`BYPASS` means the request was configured to skip reading cache, typically due to `proxy_cache_bypass` conditions:

~~~text
cache_status=BYPASS upstream_status=200
~~~

For example, requests with Authorization or login session cookies can be bypassed to fetch responses directly from upstream.

BYPASS does not automatically prove the response will not be written to cache. To prevent storing responses, `proxy_no_cache` must also be evaluated.

### 5.4. EXPIRED

`EXPIRED` means the cache key has an entry, but the entry is no longer fresh. Nginx must ask upstream:

~~~text
cache_status=EXPIRED upstream_status=200
~~~

If upstream returns new content, Nginx can replace the old cache entry with the new response when cacheable.

If `proxy_cache_revalidate` is enabled and upstream confirms content is unchanged with 304, the status can be `REVALIDATED` instead of re-downloading the body.

### 5.5. STALE

`STALE` means Nginx returned an expired old response because a stale-allowing condition occurred, typically upstream error or timeout:

~~~text
cache_status=STALE upstream_status=502
~~~

This keeps the application temporarily serving when the backend has issues. However, content may be outdated; do not use stale for all data types, especially balances, access permissions, inventory, or transaction states requiring high consistency.

### 5.6. UPDATING

`UPDATING` typically appears when a stale entry is returned to the client while Nginx updates the entry in the background or another request is performing the update, per stale/update config.

~~~text
cache_status=UPDATING upstream_status=-
~~~

The client receives the stale copy to reduce latency while the update request fetches the fresh copy. If upstream is slow, multiple clients may continue receiving stale copies during the allowed window.

### 5.7. REVALIDATED

`REVALIDATED` appears when a stale entry is verified with upstream via conditional request and upstream returns 304 Not Modified. Nginx continues using the stored body and updates freshness info:

~~~text
cache_status=REVALIDATED upstream_status=304
~~~

This is a good outcome: content does not need re-transferring, yet freshness is confirmed with the origin.

## 6. Distinguishing Cache Status from HTTP Status

`$upstream_cache_status` and `$status` describe two different aspects:

| Variable | Question Answered | Example |
| --- | --- | --- |
| `$upstream_cache_status` | How was the cache used? | HIT, MISS, BYPASS, EXPIRED |
| `$status` | Which HTTP status did Nginx return to client? | 200, 304, 404, 502 |
| `$upstream_status` | Which HTTP status did upstream return? | 200, 304, 500, 502 |
| `$upstream_addr` | Which upstream did Nginx contact? | 10.0.0.10:8080 |
| `$request_time` | Total time Nginx spent handling request | 0.012 |
| `$upstream_response_time` | Time to receive response from upstream | 0.145 |

Examples:

| Cache status | HTTP status | Upstream status | Interpretation |
| --- | ---: | ---: | --- |
| HIT | 200 | - | Served fresh cached copy |
| MISS | 200 | 200 | Cache miss, upstream returned fresh content |
| EXPIRED | 200 | 200 | Entry expired, upstream returned fresh content |
| REVALIDATED | 200 | 304 | Upstream confirmed old body still valid |
| STALE | 200 | 502 | Served stale copy despite upstream error |
| BYPASS | 200 | 200 | Request skipped lookup and fetched upstream response |

HTTP 200 does not mean cache hit. Conversely, cache MISS does not mean the request failed. A MISS request can return HTTP 200 normally.

Do not rely solely on HTTP 2xx/5xx to measure cache effectiveness. Track cache status and HTTP status as two separate metric groups.

## 7. Complete Configuration to Observe Cache Status

~~~nginx
http {
    proxy_cache_path /var/cache/nginx/app
        levels=1:2
        keys_zone=APP_CACHE:100m
        max_size=10g
        inactive=60m
        use_temp_path=off;

    map $http_authorization $skip_cache_auth {
        default 1;
        ""      0;
    }

    map $http_cookie $skip_cache_cookie {
        default 1;
        ""      0;
    }

    upstream app_backend {
        server 10.0.0.11:8080;
        server 10.0.0.12:8080;
    }

    log_format cache_observe
        '$time_iso8601 '
        'client=$remote_addr '
        'request="$request" '
        'status=$status '
        'cache=$upstream_cache_status '
        'upstream_status="$upstream_status" '
        'upstream_addr="$upstream_addr" '
        'request_time=$request_time '
        'upstream_time="$upstream_response_time"';

    server {
        listen 80;
        server_name app.example.test;

        access_log /var/log/nginx/cache-access.log cache_observe;

        location /public/ {
            proxy_pass http://app_backend;

            proxy_cache APP_CACHE;
            proxy_cache_key "$scheme|$host|$request_uri";
            proxy_cache_methods GET HEAD;
            proxy_cache_valid 200 10m;
            proxy_cache_valid 404 1m;

            proxy_cache_bypass $skip_cache_auth $skip_cache_cookie;
            proxy_no_cache $skip_cache_auth $skip_cache_cookie;

            proxy_cache_lock on;
            proxy_cache_revalidate on;

            add_header X-Cache-Status $upstream_cache_status always;
        }
    }
}
~~~

The example assumes upstream returns only public content at location `/public/`. If the backend has personalized content not fully identified by Authorization/cookies, adjust policies before enabling cache. In production, you may emit X-Cache-Status only in internal environments or restrict recipients.

### 7.1. Why are both proxy_cache_bypass and proxy_no_cache present?

The two maps above set skip variables to 1 when a request has Authorization or cookies:

- `proxy_cache_bypass` prevents Nginx from using a cache entry for that request.
- `proxy_no_cache` prevents the response received from upstream from being written to cache.

With only `proxy_no_cache`, Nginx can still read an existing cache entry before evaluating response storage. For personalized endpoints, this can cause data leakage.

With only `proxy_cache_bypass`, the request fetches the response from upstream, yet that response can still be written to cache without a matching `proxy_no_cache` condition.

### 7.2. X-Cache-Status header

~~~http
X-Cache-Status: HIT
~~~

This header allows quick inspection via curl or DevTools. It is a custom configuration-added header, not a standard HTTP caching header. Avoid exposing internal info unnecessarily.

## 8. Logging and Reading Request Sequences

### 8.1. Minimal access log

At minimum, log:

- `$upstream_cache_status`: cache status.
- `$status`: HTTP status sent to client.
- `$upstream_status`: HTTP status from upstream.
- `$upstream_addr`: peer contacted.
- `$request_time`: total request duration.
- `$upstream_response_time`: upstream duration.

Example:

~~~text
2026-12-06T11:00:00+00:00 request="GET /public/items" status=200 cache=MISS upstream_status="200" upstream_addr="10.0.0.11:8080" request_time=0.084 upstream_time="0.083"
2026-12-06T11:00:01+00:00 request="GET /public/items" status=200 cache=HIT upstream_status="-" upstream_addr="-" request_time=0.001 upstream_time="-"
~~~

The first request calls upstream and can write cache. The second request is served from cache so upstream is not needed.

### 8.2. Reading multiple requests with the same cache key

| Call | Cache status | Upstream status | Interpretation |
| ---: | --- | --- | --- |
| 1 | MISS | 200 | No entry yet, fetched response from backend |
| 2 | HIT | - | Entry still fresh, served cache |
| 3 | HIT | - | Continued serving cache |
| 4 | EXPIRED | 200 | Entry stale, fetched new response |
| 5 | HIT | - | Newly updated entry reused |

This sequence is normal behavior when a TTL expires. If the second request is still MISS, inspect cache key, response headers, bypass conditions, and whether the response was disallowed from storage.

### 8.3. Do not draw conclusions from a single log line

A MISS line can be normal when a URL newly appears. A BYPASS line can be intentional for security. A STALE line can mean fault tolerance is working. Group logs by URL/cache key, time, upstream, and request type to spot trends.

Do not log cookies, Authorization, tokens, or full query strings that may hold secrets. If cache keys must be analyzed, log a filtered version or non-reversible hash per security policy.

## 9. Controlling Validity and Which Responses Are Cached

### 9.1. proxy_cache_valid

~~~nginx
proxy_cache_valid 200 10m;
proxy_cache_valid 301 302 1m;
proxy_cache_valid 404 30s;
~~~

This directive sets cache duration for the specified HTTP statuses. Freshness information from upstream such as `X-Accel-Expires`, `Expires`, and `Cache-Control` also influences caching decisions.

Do not cache all errors for long periods. 404 may be transient during deploys, while 500 may contain responses that should not be stored.

### 9.2. Upstream headers

Nginx by default considers cache-control headers from upstream, including `X-Accel-Expires`, `Expires`, `Cache-Control`, `Set-Cookie`, and `Vary`.

For instance, responses with `Cache-Control: private` or `no-store` generally should not be stored by a shared proxy cache. Responses with Set-Cookie are also excluded from caching under default proxy cache behavior.

Do not use `proxy_ignore_headers` to ignore those headers merely to raise the hit ratio. Ignoring Set-Cookie, Cache-Control, or Vary can cause the cache to store content for the wrong recipient or wrong representation.

### 9.3. Cacheable methods

Proxy cache applies by default to GET and HEAD. You can declare explicitly:

~~~nginx
proxy_cache_methods GET HEAD;
~~~

Do not generically cache POST/PUT/PATCH/DELETE. State-modifying methods require analyzing idempotency, request bodies, permissions, and application semantics before designing caching.

### 9.4. Responses with Set-Cookie

If upstream returns Set-Cookie, Nginx by default does not save that response into the proxy cache. This is an important protective behavior for session-bearing responses.

Do not configure:

~~~nginx
proxy_ignore_headers Set-Cookie;
~~~

unless you have proven the response contains no personal data and understand the consequences. Ignoring this header can cause the shared cache to distribute cookies or session-bound content to wrong recipients.

## 10. Revalidation and REVALIDATED Status

### 10.1. Enabling revalidation

~~~nginx
proxy_cache_revalidate on;
~~~

When a cache entry becomes stale, Nginx can use conditional requests with `If-Modified-Since` and `If-None-Match` based on stored metadata. If upstream returns 304, Nginx updates metadata and reuses the old cached body.

Revalidation saves body transfer only when the stored response has appropriate validators. If upstream provides neither ETag nor Last-Modified, Nginx lacks validators to verify content and may have to fetch a full new response.

### 10.2. Identifying in logs

~~~text
cache=REVALIDATED status=200 upstream_status=304
~~~

The client typically receives the full representation with an appropriate HTTP status, while upstream only needs to return 304 confirming content is unchanged. Therefore `$status` and `$upstream_status` can differ.

### 10.3. Revalidation differs from cache hit

- HIT: entry still fresh, no need to ask upstream.
- REVALIDATED: entry stale, Nginx asked upstream and upstream confirmed old body remains valid.
- EXPIRED: entry stale, Nginx asked upstream for new content or handled per new response.

Revalidation saves body bandwidth yet still generates a request to the origin. If upstream latency is high, frequent revalidation still imposes noticeable load.

## 11. Serving Stale When Upstream Errors

### 11.1. proxy_cache_use_stale

~~~nginx
proxy_cache_use_stale
    error
    timeout
    invalid_header
    updating
    http_500
    http_502
    http_503
    http_504;
~~~

Conditions specify error types or states under which Nginx may serve an old cache copy. Choose conditions matching your SLA and data consistency requirements.

### 11.2. Identifying STALE

~~~text
cache=STALE status=200 upstream_status=502
~~~

Client-side HTTP status can be 200 because Nginx serves old cached content. Upstream status reveals the backend attempt timed out or errored.

Do not conclude the backend is healthy merely because clients still receive 200. Monitor both cache status and upstream status.

### 11.3. Which data should not serve stale?

Stale helps for rarely changing public content such as catalogs, articles, or non-sensitive configs. Be cautious with financial balances/history, payment/order status, access permissions, inventory, or data needing near-real-time updates.

If using stale for such data, enforce freshness bounds and application-level consistency handling.

## 12. Background Update and UPDATING

### 12.1. Configuration

~~~nginx
proxy_cache_background_update on;
proxy_cache_use_stale updating error timeout http_500 http_502 http_503 http_504;
~~~

When an entry becomes stale, Nginx can return the stale copy immediately to the client and send a background update request. This avoids making all clients wait on upstream just because a cache entry expired.

### 12.2. Identifying UPDATING

~~~text
cache=UPDATING status=200 upstream_status="-"
~~~

The client is served from the stale entry while another request performs the update. There is no upstream status for the current request if this specific request did not call upstream.

### 12.3. Conditions and limitations

Background update does not make stale data fresh instantly. If upstream continuously errors or updates fail, Nginx can continue serving stale copies within policy limits. Monitor entry age, upstream errors, and update durations.

## 13. Cache Lock and Concurrent Requests

### 13.1. Cache stampede problem

When an entry expires and hundreds of requests arrive together, if every request calls upstream, the backend can receive a sudden load spike. This phenomenon is commonly called a cache stampede.

### 13.2. Enabling proxy_cache_lock

~~~nginx
proxy_cache_lock on;
proxy_cache_lock_timeout 5s;
proxy_cache_lock_age 10s;
~~~

For a given cache key, Nginx allows one request to populate the entry; other requests wait for the entry to be created or until the configured limit. This reduces concurrent requests hitting upstream on a cache miss.

`proxy_cache_lock_timeout` and `proxy_cache_lock_age` govern waiting time and how long a request is considered holding the lock. If timeout/age is exceeded, another request may be allowed upstream per directive rules.

Cache lock reduces stampede load, yet does not replace concurrency limits, rate limits, or backend capacity.

## 14. BYPASS and NO_CACHE in Real Operations

### 14.1. Bypass by Authorization

~~~nginx
map $http_authorization $skip_auth_cache {
    default 1;
    ""      0;
}

location /api/ {
    proxy_cache API_CACHE;
    proxy_cache_bypass $skip_auth_cache;
    proxy_no_cache $skip_auth_cache;
    proxy_pass http://api_backend;
}
~~~

Requests with Authorization skip cache lookup and do not store responses. Requests without Authorization still follow the general cache policy.

### 14.2. Bypass by cookie

~~~nginx
map $http_cookie $skip_cookie_cache {
    default 1;
    ""      0;
}
~~~

The map above skips cache when any cookie exists. This is conservative, yet can lower the hit ratio if cookies contain only analytics or preferences that leave responses unchanged. In production systems, you can parse/normalize required cookies via map or separate public/private routes, provided you prove no cookie alters content before allowing shared caching.

### 14.3. Distinguishing via logs

| Configuration | Typical Status | Meaning |
| --- | --- | --- |
| proxy_cache_bypass condition true | BYPASS | Did not read cache entry for request |
| proxy_no_cache condition true, no bypass | Could be MISS or HIT depending on cache lookup | Current response not stored; lookup can still occur |
| Both conditions true | BYPASS | Skips lookup and does not store response |

Seeing only MISS does not tell whether the response was stored. Inspect `proxy_no_cache` conditions, upstream response headers, and the next request's logs.

## 15. Diagnostics by Cache Status

| Log Clue | Possible Cause | How to Check |
| --- | --- | --- |
| Continuous MISS for same URL | Key changes, response non-cacheable, TTL too short, or entry evicted | Compare cache key, query, Cache-Control, Set-Cookie, and validity |
| High BYPASS | Requests have Authorization/cookies or bypass condition always true | Check map and percentage of personalized requests |
| Sudden spike in EXPIRED | Simultaneous TTL expirations or short upstream validity | Inspect cache_valid, origin headers, and deploy timestamps |
| Rising STALE | Upstream timeouts/errors with stale policy active | Cross-check upstream_status, error log, and cache age |
| Frequent UPDATING | Many requests hitting stale entry while background refresh runs | Inspect upstream latency and update results |
| Frequent REVALIDATED | Entries expire frequently yet content rarely changes | Consider suitable TTL and check upstream ETag/Last-Modified |
| Low HIT despite repeat traffic | Overly broad cache key, bypass, Set-Cookie, Vary, or short TTL | Check each factor and analyze per route |
| High HIT yet wrong content | Cache key lacks distinguishing variable or caches private data | Check tenant, cookies, auth, Vary, and purge |
| HTTP 200 alongside STALE | Nginx returned old content during upstream error | Do not judge backend health solely from client status |
| HIT with empty upstream_status | No request sent to upstream | Normal behavior for a cache hit |

### 15.1. Continuous MISS

Check actual cache key, host/scheme/query, Authorization/cookies, Set-Cookie, Cache-Control, Vary, inactive timeout, and eviction due to max_size.

### 15.2. Unexpected BYPASS

Log normalized conditions (without raw tokens/cookies) to see which map triggers. Inspect the corresponding map variable. Maps with `default 1` bypass whenever values fail to match an allow branch.

### 15.3. Prolonged STALE

If STALE persists, check whether upstream has DNS/connect/timeout/5xx errors, how old the cache entry is, which conditions `proxy_cache_use_stale` permits, whether application-level stale bounds exist, and whether dedicated alerts fire when serving stale.

STALE is a fallback mechanism, not an indefinitely healthy state.

## 16. Measuring Cache Hit Ratio Properly

### 16.1. Counting statuses

Group logs by `$upstream_cache_status` to count HIT, MISS, EXPIRED, REVALIDATED, BYPASS, STALE, and UPDATING. Statuses carry distinct meanings; do not lump them all into hit/miss without documenting the formula.

### 16.2. Reference formula

\[
\text{Hit ratio} =
\frac{\text{HIT}}
{\text{HIT}+\text{MISS}+\text{EXPIRED}+\text{REVALIDATED}}
\times 100\%
\]

This is one internal definition measuring requests served from fresh entries without revalidation. Depending on goals, REVALIDATED can be counted as a form of successful cache reuse, or BYPASS excluded from the denominator.

No single formula fits every system. Clearly state whether the denominator includes BYPASS, whether REVALIDATED counts as conditional hit or upstream interaction, whether STALE/UPDATING count as cache served or degraded response, and whether metrics count requests or bytes.

Request-based hit ratio does not reflect saved byte volume. A 2 KB HTML response and a 200 MB video file each count as one request. For large content, also track bytes served from cache versus upstream bytes.

### 16.3. Grouping by route

Do not look solely at system-wide hit ratio. Group by route/resource type, cache zone, HTTP method, upstream/backend, public vs. authenticated traffic, cache status, and HTTP status.

Avoid putting raw query strings or sensitive cookies into metric labels, as cardinality can explode and leak data.

## 17. Testing with curl

Suppose Nginx has a debug header:

~~~nginx
add_header X-Cache-Status $upstream_cache_status always;
~~~

Call the same URL multiple times:

~~~bash
curl -sSI http://app.example.test/public/items
curl -sSI http://app.example.test/public/items
curl -sSI http://app.example.test/public/items
~~~

If the response is cacheable with the same cache key, the first call is typically MISS; subsequent calls within TTL are typically HIT.

To test BYPASS, send an Authorization header:

~~~bash
curl -sSI \
  -H 'Authorization: Bearer example-token' \
  http://app.example.test/public/items
~~~

In labs, tokens are dummy values only. Never put real tokens into shell history or logs.

To test EXPIRED, set a very short TTL in the lab environment, wait for the entry to expire, and re-call the URL. To test STALE, have a previously cached entry, then induce upstream timeout/error with appropriate `proxy_cache_use_stale` configured.

## 18. Scenario Exercises and Solutions

### Exercise 1 — Two consecutive requests

First request logs `cache=MISS upstream_status=200`. Second request logs `cache=HIT upstream_status=-`.

**Answer:** first call had no entry, so Nginx called upstream and stored the response. Second call found a fresh entry and returned it from cache; empty upstream status is normal.

### Exercise 2 — Why does a request with a token still receive cached content?

Location has only `proxy_no_cache $skip_auth_cache;`, without `proxy_cache_bypass`.

**Answer:** proxy_no_cache prevents storing new responses but does not skip cache lookup. Requests can still receive existing entries. For personalized requests, add proxy_cache_bypass with the same condition.

### Exercise 3 — EXPIRED yet upstream status is 304

Log shows `cache=REVALIDATED upstream_status=304`.

**Answer:** Nginx used validators to ask upstream; upstream confirmed the representation had not changed. Nginx used the cached body and updated metadata.

### Exercise 4 — HTTP 200 yet cache status STALE

Upstream timed out, and Nginx returned the old cached response with HTTP 200.

**Answer:** the client received stale content to maintain service availability. HTTP 200 does not prove upstream is healthy; monitor cache status, upstream status, and entry age.

### Exercise 5 — How does UPDATING differ from STALE?

**Answer:** STALE is an old response used because upstream encountered an error/unavailability condition allowing stale. UPDATING is an old response used while a cache update operation is currently underway. Both can return outdated content.

### Exercise 6 — Continuous MISS despite identical URL

**Answer:** check actual cache key, host/scheme/query, Authorization/cookie, Set-Cookie, Cache-Control, Vary, inactive timeout, and eviction from max_size. Visually identical URLs do not guarantee identical cache keys.

### Exercise 7 — Does BYPASS mean the response was not stored?

**Answer:** not necessarily. BYPASS indicates the request skipped cache lookup. To prevent storing responses, configure `proxy_no_cache` appropriately. The two directives govern two different stages.

### Exercise 8 — High HIT ratio yet users receive wrong tenant data

**Answer:** suspect the cache key fails to distinguish tenants or personalized data is being shared-cached. Temporarily disable caching on that route, inspect auth/cookie/Vary, and redesign key partitioning before re-enabling.

## 19. Proxy Cache Operations Checklist

- [ ] Declare cache path and keys_zone in the http context.
- [ ] Ensure workers have read/write permissions on the cache directory.
- [ ] Enable proxy_cache with the right zone in locations needing caching.
- [ ] Cache key includes all factors altering representations.
- [ ] Do not put raw tokens/cookies in keys or logs.
- [ ] Distinguish proxy_cache_bypass and proxy_no_cache.
- [ ] Skip lookup and avoid storing responses for personalized requests when needed.
- [ ] Respect Cache-Control, Expires, Set-Cookie, and Vary from upstream.
- [ ] Set proxy_cache_valid by status and data type.
- [ ] Use proxy_cache_revalidate when conditional validation is needed.
- [ ] Use proxy_cache_use_stale only for suitable data.
- [ ] Consider proxy_cache_background_update and proxy_cache_lock to reduce stampedes.
- [ ] Log $upstream_cache_status alongside status, upstream_status, and timing.
- [ ] Monitor cache hit ratio, bytes saved, stale serving, and upstream errors.
- [ ] Alert on prolonged STALE or abnormal spikes in BYPASS/MISS.
- [ ] Monitor disk space, inodes, cache eviction, and permissions.

## 20. References

- [Nginx — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): proxy_cache, proxy_cache_bypass, proxy_no_cache, stale, lock, revalidation, and $upstream_cache_status.
- [Nginx — proxy_cache_path](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_path): cache directory, keys_zone, max_size, inactive, and cache manager.
- [Nginx — A Guide to Caching with Nginx](https://www.nginx.com/blog/nginx-caching-guide/): cache architecture, validity, bypass, and operations.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): freshness, validation, and HTTP cache semantics.
