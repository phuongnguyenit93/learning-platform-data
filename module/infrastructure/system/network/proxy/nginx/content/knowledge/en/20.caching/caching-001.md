# Distinguishing Browser Cache, CDN, Proxy Cache, and Application Cache

## 1. Why Is It Necessary to Understand Multiple Cache Layers?

In the **NETWORK_PROXY_NGINX** module, Nginx can serve static content, act as a reverse proxy, and cache responses from the backend. An actual request can traverse multiple caching layers:

```text
Browser cache
     |
     | cache miss / revalidation
     v
CDN / edge cache
     |
     | cache miss / revalidation
     v
NGINX reverse proxy cache
     |
     | cache miss
     v
Application cache (Redis / Memcached / in-process)
     |
     | cache miss
     v
Database / origin service
```

Each cache layer has a different location, sharing scope, cache key determination, expiration, and refresh mechanism.

- **Browser cache** resides on the user's device, primarily reducing network load by retaining responses and reusing them according to HTTP caching headers.
- **CDN cache** resides at the CDN provider's edge locations, serving multiple clients from a single shared response if the policy allows.
- **Proxy cache** resides at a reverse proxy such as Nginx, retaining upstream responses on the proxy server or storage to reduce backend calls.
- **Application cache** resides within the application or a cache service such as Redis/Memcached, retaining data or computation results to avoid repeated database or dependency queries.

Without distinguishing the layers, operators may see stale data but purge the wrong place; personal responses may be stored in a shared cache; cache keys may omit a tenant or query parameter; or the browser TTL may be longer than the duration content is allowed to be stale.

This lesson explains how each layer operates, how they coordinate via HTTP headers, how to configure Nginx proxy cache, and how to diagnose where a response is being served from.

After this lesson, learners will be able to:

1. Distinguish browser cache, CDN cache, Nginx proxy cache, and application cache.
2. Explain Cache-Control, Expires, ETag, Last-Modified, Vary, and 304 responses.
3. Construct appropriate cache keys with host, path, query, and partitioned data.
4. Configure proxy_cache_path, proxy_cache, proxy_cache_valid, and cache status in Nginx.
5. Distinguish proxy_cache_bypass from proxy_no_cache.
6. Design caching for public content and exclude personal or sensitive responses.
7. Understand cache hit, miss, revalidation, stale response, cache stampede, and invalidation.
8. Test caching using Nginx, a Node.js backend, and curl.

## 2. Where Does Each Cache Layer Reside?

### 2.1. Browser cache

Browser cache resides on the user's device. The browser can store responses in memory cache or disk cache and decide on reuse based on freshness lifetime, validators, and HTTP directives.

For example, the server returns:

```http
HTTP/1.1 200 OK
Content-Type: text/css
Cache-Control: public, max-age=3600
ETag: "assets-v17"
```

The browser can use the CSS copy for one hour without sending a new request to the server. After the response's freshness expires, the browser can send a conditional request:

```http
GET /assets/app.css HTTP/1.1
If-None-Match: "assets-v17"
```

If the content has not changed, the server returns:

```http
HTTP/1.1 304 Not Modified
ETag: "assets-v17"
Cache-Control: public, max-age=3600
```

The browser continues to use the previously stored body; 304 does not require re-transmitting the entire file.

Browser cache is useful for:

- CSS, JavaScript, fonts, and images with versioned URLs.
- HTML or manifests with an appropriate revalidation policy.
- GET responses that can be safely reused on the same device/user.

Browser cache is not a shared cache across users. Clearing one browser's cache does not remove the CDN or Nginx cache copy.

### 2.2. CDN cache

CDNs cache responses at edge locations. Multiple clients can share a single response copy if the cache key and policy permit.

```text
Client A ----\
Client B -----+----> CDN edge cache ----> Origin
Client C ----/
```

When the CDN already has a matching response, subsequent requests can be returned directly at the edge without reaching the Nginx origin. This reduces latency for users far from the origin and reduces server bandwidth/CPU usage.

CDNs typically consider:

- Cache-Control from the origin, especially s-maxage.
- TTL set or overridden by CDN configuration.
- Cache key consisting of hostname, path, query, and selected headers/cookies.
- Bypass rules by cookie, Authorization, path, or method.
- Purge/invalidation when content changes.
- Stale serving when the origin errors, if supported by the provider.

A CDN is a shared cache. If the cache key omits tenant, language, or headers that alter the response, users may receive content from another request. You must control the cache key and not arbitrarily cache private responses.

### 2.3. Nginx proxy cache

Nginx proxy cache stores responses from upstream into a cache zone configured in Nginx:

```text
Client
  |
  v
NGINX
  |  cache HIT
  +--------------------> return stored response
  |
  | cache MISS
  v
Application upstream
  |
  v
NGINX stores response and returns to client
```

Nginx proxy cache is suitable for GET/HEAD requests with shareable responses, such as public pages, product catalogs, documentation, read APIs, and content forwarded by a CDN to the origin.

The cache zone uses shared memory to manage keys/metadata; response bodies are typically stored in cache files on the filesystem. Therefore, RAM, disk capacity, I/O, and inactive/expiration policies must all be accounted for.

Nginx cache is not an application cache. It stores upstream HTTP responses; it does not understand database objects or internal backend business rules on its own.

### 2.4. Application cache

Application cache resides inside application code or a cache service such as Redis/Memcached. The application can cache:

- Database query results.
- Profiles or configurations per tenant.
- CPU-intensive computation results.
- Token/introspection metadata with appropriate TTL.
- External service call results.

Cache-aside example:

```text
Application needs product:42
       |
       v
    Redis GET
       |
       +---- HIT ----> return data
       |
       +---- MISS
                |
                v
           Database
                |
                v
          Redis SET TTL
                |
                v
             return data
```

Application cache typically has cache keys scoped by domain, tenant, user, data version, and an invalidation policy. It can be used even when the HTTP response is not cached in the browser/CDN/Nginx.

### 2.5. Comparison of the four layers

| Criterion | Browser cache | CDN cache | Nginx proxy cache | Application cache |
| --- | --- | --- | --- | --- |
| Location | Client device | CDN edge | Reverse proxy/origin | App process or cache service |
| Storage unit | HTTP response/resource | HTTP response | Upstream HTTP response | Object, query result, computed data |
| Sharing scope | Usually per browser/profile | Multiple clients by cache key | Multiple clients through proxy by cache key | By application key and store |
| Primary control | HTTP headers, browser policy | HTTP headers and CDN rules | HTTP headers and proxy_cache_* | Code, TTL, invalidation |
| Refresh | Expiry/revalidation | TTL, purge, revalidation | TTL, revalidation, purge mechanism | TTL, update/delete key, version |
| Typical risk | Stale data on device | Data exposure due to wrong cache key | Accidental caching of personal responses | Stale data, stampede, wrong invalidation |
| Observability | DevTools, request headers | CDN cache status/Age | $upstream_cache_status | Cache service metrics/logs |

## 3. HTTP Caching Headers to Understand Properly

HTTP headers are the contract between the origin and caches. Browsers, CDNs, and Nginx may interpret them according to their respective cache roles.

### 3.1. Cache-Control: max-age

max-age specifies how long a response is considered fresh in seconds:

```http
Cache-Control: public, max-age=300
```

A cache can use the response for 300 seconds without re-querying the origin, unless other rules apply or the user triggers a reload via a specific mechanism.

max-age generally applies to browser caches and shared caches if no more specific directive for shared caches is present.

### 3.2. Cache-Control: s-maxage

s-maxage is intended for shared caches such as CDNs and reverse proxy caches:

```http
Cache-Control: public, max-age=60, s-maxage=300
```

In this example:

- The browser can use the response for 60 seconds.
- A shared cache such as a CDN or Nginx can use the response for 300 seconds.
- s-maxage takes precedence over max-age for shared caches when determining freshness.

This allows browsers to refresh more frequently while the edge/proxy offloads the origin for longer. Confirm that the actual CDN and proxy respect the header according to their policies.

### 3.3. public

public indicates that the response may be stored by a shared cache even in certain situations where default caching would restrict it. Use it only when the content is genuinely allowed to be shared across users.

```http
Cache-Control: public, max-age=60, s-maxage=300
```

Do not add public merely to increase the HIT ratio for responses containing account data, cookies, or private access permissions.

### 3.4. private

private allows only private caches such as a browser to store the response; shared caches must not store that response under HTTP caching semantics.

```http
Cache-Control: private, max-age=60
```

For example, a personal profile response may be stored by the browser under an appropriate policy, but must not be shared by a CDN/Nginx shared cache.

If sensitive data should not exist in the client cache, private is not enough; consider no-store.

### 3.5. no-cache

no-cache **does not mean do not store**. It allows a cache to retain the response, but requires revalidating with the origin before reusing that response.

```http
Cache-Control: no-cache
```

For example, HTML that needs to check for a new version on every visit. The browser can store the body and use ETag to ask the server whether it has changed.

### 3.6. no-store

no-store instructs caches not to store the response:

```http
Cache-Control: no-store
```

Used for content whose policy prohibits caching, such as certain responses containing sensitive data. This is a stronger directive than no-cache regarding storage.

no-store does not automatically delete previously stored copies; you need a plan to handle old cached data if the policy changes.

### 3.7. must-revalidate

must-revalidate requires a cache to revalidate once a response becomes stale before reusing it, rather than arbitrarily serving a stale copy when the origin cannot be reached.

```http
Cache-Control: public, max-age=60, must-revalidate
```

Use it only when serving stale responses is unacceptable for the business logic. If the system needs to tolerate origin errors using stale data, consider a different policy and understand how the directive interacts with the proxy/CDN.

### 3.8. immutable

immutable indicates that the content will not change during the declared freshness lifetime:

```http
Cache-Control: public, max-age=31536000, immutable
```

Suitable for assets with a content hash in the URL, such as app.8a31f2c.css. When content changes, the build generates a new URL.

Do not use immutable for app.js if a deployment can overwrite content at the same URL.

### 3.9. stale-while-revalidate and stale-if-error

Some caches support the directives:

```http
Cache-Control: public, max-age=60, stale-while-revalidate=30, stale-if-error=300
```

- stale-while-revalidate=30: the cache can return the stale response within a 30-second window while refreshing in the background.
- stale-if-error=300: the cache can return the stale copy in certain origin error scenarios for up to 300 seconds.

Support depends on the cache implementation and policy. Do not assume all browsers, CDNs, or reverse proxies support them identically.

### 3.10. Expires

Expires is an absolute date/time header for freshness:

```http
Expires: Wed, 10 Dec 2026 10:00:00 GMT
```

Cache-Control: max-age generally takes precedence over Expires when both are present and the cache understands HTTP caching semantics.

In Nginx, these headers can be generated with the expires directive, but avoid producing multiple Cache-Control headers that conflict with headers from upstream.

## 4. Validators and Revalidation

### 4.1. ETag

ETag is a validator identifying a representation version:

```http
HTTP/1.1 200 OK
ETag: "catalog-v42"
Cache-Control: public, max-age=0, must-revalidate
```

When a cache wants to check whether the response has changed, it sends:

```http
If-None-Match: "catalog-v42"
```

If the representation still corresponds to that ETag, the origin returns 304 Not Modified. If it has changed, the origin returns 200 with the new body and new ETag.

An ETag can be a strong or weak validator. A strong ETag typically compares representations at the byte level; a weak ETag starts with W/ and denotes weaker semantic equivalence.

### 4.2. Last-Modified

The origin can return:

```http
Last-Modified: Tue, 09 Dec 2026 08:30:00 GMT
```

The cache revalidates with:

```http
If-Modified-Since: Tue, 09 Dec 2026 08:30:00 GMT
```

If the resource has not changed since that timestamp, the origin returns 304.

Last-Modified has time-based resolution and semantics; ETag is generally more accurate when content can change multiple times within one second or when timestamps do not fully reflect versions.

### 4.3. 304 Not Modified Is Not a Regular Cache Miss

304 indicates that the stored representation is still valid. The cache keeps the old body and updates the necessary metadata from the new response.

```text
Cache already has body + ETag
        |
        v
Send conditional request
        |
        +---- 304 ----> keep stored body, refresh metadata
        |
        +---- 200 ----> replace body and validator
```

Revalidation saves bandwidth compared to re-downloading the entire body, but still sends a request to the origin. It differs from a full cache HIT that does not need to call upstream at all.

### 4.4. Vary

Vary indicates which request headers affect the representation:

```http
Vary: Accept-Language
```

If the origin returns Vietnamese content for Accept-Language: vi and English content for Accept-Language: en, the cache needs to separate the two variants.

```text
GET /guide + Accept-Language: vi -> Vietnamese response
GET /guide + Accept-Language: en -> English response
```

If the cache ignores a header listed in Vary, it may return the wrong language or representation. Do not use an overly broad Vary such as the entire Cookie unless necessary, as it can significantly reduce cache hits.

### 4.5. Query Strings and Cache Keys

The following two URIs may represent different data:

```text
/products?page=1
/products?page=2
```

The cache key must distinguish them if query parameters affect the content. By default, the Nginx proxy cache key typically includes scheme, proxy host, and request URI. If you write a custom key, you must retain the required components.

You must also decide whether tracking query parameters like utm_source should create separate cache variants or be normalized/ignored. Only strip query parameters when you are certain they do not affect the representation or authorization.

## 5. Cache Keys and Data Safety

### 5.1. The Cache Key Determines Which Responses Are Shared

A cache key is the identifier of a stored representation. If two requests have the same key, the cache may treat them as the same content.

Example key:

```nginx
proxy_cache_key "$scheme$host$request_uri";
```

This key includes the HTTP/HTTPS scheme, the request host received by Nginx, and the request URI including the query string.

Using $host can help separate cache by virtual host when multiple domains share an upstream. The Nginx default key typically uses $scheme$proxy_host$request_uri; choose the key according to your architecture and ensure you do not merge two virtual hosts that have different content.

### 5.2. Missing Tenant or Language in the Key

If a response is generated per tenant or header, but the cache key does not distinguish them, there is a risk of cross-tenant data leak.

Example:

```text
GET /dashboard
X-Tenant: tenant-A

GET /dashboard
X-Tenant: tenant-B
```

If the backend returns different dashboards but the proxy cache only keys by URL, tenant-B's request could receive tenant-A's response.

Possible solutions include:

- Do not cache per-tenant responses in a shared proxy.
- Include the authenticated and normalized tenant ID in the cache key.
- Use a URL/path with a tenant segment if the design allows.
- Use Vary for headers that genuinely affect the representation and are properly supported by the cache.
- Ensure arbitrary client-supplied tenant headers are not trusted.

### 5.3. Cookie and Authorization

Responses with Cookies or depending on Authorization require careful review.

Principles:

- Do not cache personal responses in a shared cache without a secure partitioning design.
- Use private or no-store for appropriate responses.
- Bypass cache when the request has Authorization if the policy does not allow shared caching.
- Use proxy_no_cache to prevent storing responses with private data.
- Do not arbitrarily add cookies/tokens to the cache key: the key may contain sensitive data and create too many variants.
- Do not use proxy_ignore_headers to ignore Set-Cookie or Cache-Control without understanding the risks.

By default, Nginx does not cache responses with Set-Cookie and respects cache-control headers such as Cache-Control, Expires, and X-Accel-Expires, unless configured to ignore the corresponding headers. Do not bypass default protections merely to boost the HIT ratio.

### 5.4. Cache Poisoning

Cache poisoning occurs when a request input affects the response but is not reflected in the cache key, or an attacker can control headers/host/query that the cache does not partition properly.

For example, the backend generates content based on X-Forwarded-Host, but the cache key only includes a fixed host. If this header can be spoofed by a client, a malicious response may be cached and served to others.

Mitigations:

- Trust proxy headers only from authenticated/trusted sources.
- Normalize Host and forwarded headers at the gateway.
- The cache key must include every data dimension affecting the representation.
- Do not cache responses with uncontrolled headers/metadata.
- Test header, query, and cookie variants before enabling shared cache.

## 6. Nginx Proxy Cache: Main Components

### 6.1. proxy_cache_path

proxy_cache_path declares a cache zone and is placed in the http context:

```nginx
http {
    proxy_cache_path /var/cache/nginx/api
        levels=1:2
        keys_zone=api_cache:100m
        max_size=5g
        inactive=60m
        use_temp_path=off;
}
```

Parameters:

- /var/cache/nginx/api: directory storing cache files.
- levels=1:2: subdirectory hierarchy by hash characters to avoid putting too many files in one directory.
- keys_zone=api_cache:100m: shared memory zone containing cache keys and metadata.
- max_size=5g: disk cache size limit enforced by the cache manager.
- inactive=60m: entries not accessed for 60 minutes can be evicted even if not yet expired in freshness.
- use_temp_path=off: writes temporary files to the same filesystem as the cache path, avoiding cross-filesystem copies in some configurations.

keys_zone is the metadata size in shared memory, not the cached body capacity. max_size is the disk cache limit; the cache manager can clean up old files when the threshold is exceeded.

The cache directory must be accessible to the Nginx worker/cache manager with appropriate permissions. Ensure the filesystem has sufficient space and inodes.

### 6.2. proxy_cache

Enable a cache zone inside a location:

```nginx
location /api/public/ {
    proxy_pass http://api_backend;
    proxy_cache api_cache;
}
```

proxy_cache api_cache binds the request to the declared cache zone. A practical configuration also needs cache key, validity, bypass conditions, and response policies.

### 6.3. proxy_cache_key

Example:

```nginx
proxy_cache_key "$scheme$host$request_uri";
```

Do not use an overly short key like just $uri if the query string or host alters the response.

If the backend serves multiple languages based on Accept-Language, ensure Vary is handled properly or add a normalized dimension to the key. Only add dimensions that are truly necessary to avoid creating too many cache variants.

### 6.4. proxy_cache_valid

Set caching duration by status code:

```nginx
proxy_cache_valid 200 10m;
proxy_cache_valid 301 302 1h;
proxy_cache_valid 404 1m;
```

If upstream does not specify a cache lifetime via relevant headers, proxy_cache_valid provides the lifetime for the corresponding status codes.

Upstream headers such as X-Accel-Expires, Expires, Cache-Control, and Set-Cookie can affect or prevent caching according to Nginx semantics. proxy_cache_valid should not be treated as a command that overrides every origin policy.

You can use proxy_cache_valid any 1m, but you should not arbitrarily cache every status. Explicitly choose reusable status codes and appropriate durations.

### 6.5. proxy_cache_methods

Nginx caches GET and HEAD by default. You can declare it explicitly:

```nginx
proxy_cache_methods GET HEAD;
```

Do not cache POST merely to reduce load. POST often carries a body or produces side effects; caching it requires specific semantics, a key that includes the payload appropriately, and guarantees of safety when shared.

### 6.6. proxy_cache_min_uses

Cache a response only after a minimum number of requests:

```nginx
proxy_cache_min_uses 2;
```

This can reduce storing URLs accessed only once. This value should be weighed against the workload; it does not replace TTL or cache key.

## 7. Bypass, No-Cache, and Cache Locking

### 7.1. proxy_cache_bypass

proxy_cache_bypass prevents Nginx from **reading and returning** a response from the cache when the condition evaluates to true:

```nginx
proxy_cache_bypass $http_authorization;
```

Requests with Authorization will skip the cache and be forwarded to upstream.

### 7.2. proxy_no_cache

proxy_no_cache prevents Nginx from **saving the received response** into the cache when the condition evaluates to true:

```nginx
proxy_no_cache $http_authorization;
```

The two directives have different roles:

| Directive | Behavior |
| --- | --- |
| proxy_cache_bypass | Do not use a cached response for this request |
| proxy_no_cache | Do not store the upstream response of this request |

For personal data, you typically need to consider both. If you only bypass while still storing the upstream response, that response can become a cache entry used by subsequent requests.

Example:

```nginx
proxy_cache_bypass $http_authorization $http_cookie;
proxy_no_cache $http_authorization $http_cookie;
```

This is a conservative policy: requests with Authorization or Cookie bypass the shared cache and their responses are not stored. If a website uses cookies for all users, this policy can significantly reduce cache hits; clearly separate public and private routes instead of enabling caching indiscriminately.

### 7.3. proxy_cache_lock

When multiple concurrent requests hit a cache miss for the same key, they can all call upstream simultaneously, causing a cache stampede. proxy_cache_lock on allows one request to populate the cache entry while other requests wait for the result instead of generating multiple upstream requests:

```nginx
proxy_cache_lock on;
proxy_cache_lock_timeout 5s;
proxy_cache_lock_age 10s;
```

These limits control how long requests wait for the lock and when another request may be allowed to populate the cache entry if the lock-holding request takes too long. Values should be tuned to upstream latency.

Cache lock reduces duplicate requests within a single cache node/zone, but does not solve every stampede across multiple CDN edges or multiple independent proxy nodes.

### 7.4. proxy_cache_revalidate

Enable conditional revalidation when a cache entry becomes stale:

```nginx
proxy_cache_revalidate on;
```

Nginx can use If-Modified-Since or If-None-Match based on stored metadata to query upstream. If upstream returns 304, Nginx retains the cached body and updates metadata.

Revalidation reduces bandwidth but still requires calling the origin. The backend must emit ETag or Last-Modified properly.

### 7.5. proxy_cache_background_update

Allows refreshing an entry in the background while serving a stale response:

```nginx
proxy_cache_background_update on;
proxy_cache_use_stale updating error timeout http_500 http_502 http_503 http_504;
```

When a cache entry is stale and a request starts updating it, Nginx can return the stale copy while the update runs in the background as configured. You must evaluate tolerance for stale data and error states.

### 7.6. proxy_cache_use_stale

Example:

```nginx
proxy_cache_use_stale
    error timeout updating
    http_500 http_502 http_503 http_504;
```

Nginx can serve a stale response under the declared conditions. This increases availability when upstream errors occur, but may return outdated data.

Do not use stale for data requiring strict freshness such as access permissions, payment status, or inventory information with high business impact, unless the allowable staleness is clearly defined.

## 8. TTL and Invalidation

### 8.1. TTL Is a Freshness Limit, Not a Guarantee of Deletion at That Exact Time

TTL determines how long a response is considered fresh. After the TTL expires, the cache can revalidate or re-fetch when a new request arrives.

An entry may still exist on disk after becoming stale, which does not mean it is always allowed to be served as fresh. inactive in proxy_cache_path is the unaccessed duration before an entry is evicted; it differs from freshness TTL.

### 8.2. Versioned URLs

For static assets, a simple and reliable invalidation approach is changing the URL when content changes:

```text
/assets/app.a81d02.css
/assets/app.b904ef.css
```

These can be cached long-term with immutable. HTML needs to refresh quickly enough to point to the new URLs.

Versioned URLs avoid having to purge individual old files and reduce the risk of clients holding onto stale copies at the same URL.

### 8.3. Purging CDN and Proxy Cache

When content needs to change immediately:

- CDNs typically provide an API or dashboard to purge by URL, prefix, or tag depending on the provider.
- Nginx Open Source does not have a general cache purge mechanism enabled by default in all builds.
- Some purge features belong to NGINX Plus or additional modules; verify the module and version.
- URL versioning or cache key versioning can be used to switch to new entries without deleting active cache files.

Do not manually delete the entire cache directory while Nginx is running as a default purge method; doing so can cause heavy I/O, race with the cache manager, and trigger mass cache misses.

### 8.4. Application Cache Invalidation

Application cache can be invalidated by:

- TTL.
- Deleting keys when an entity changes.
- Version inside the key.
- Events emitted after a transaction.
- Cache tags or dependency graphs.
- Scheduled background refresh.

For example, when product 42 changes, the application needs to update or delete product:42, related category lists, and any derived caches depending on that data. Deleting one key while forgetting derived keys can still leave stale data behind.

### 8.5. Cache Consistency

There is no single invalidation strategy suitable for all data:

| Data | Commonly considered strategy |
| --- | --- |
| Asset with content hash | Long TTL, immutable |
| Public landing page | Moderate TTL, stale if acceptable |
| Product catalog | Short/moderate TTL, event-driven purge |
| Price or inventory | Short TTL, revalidation or no shared-cache depending on business logic |
| User profile | Private/browser or per-user app cache; no public shared-cache |
| Access permissions/session | Do not rely on public cache; strict freshness required |
| Large report results | App cache by parameters and permissions, clear version/invalidation |

## 9. Application Cache: Common Patterns

### 9.1. Cache-aside

The application checks the cache first; on a miss, it reads the source, writes to the cache, and returns the result:

```text
Application
    |
    v
Cache GET
    |
    +--- HIT ---> return
    |
    +--- MISS
            |
            v
         Database
            |
            v
         Cache SET
            |
            v
          return
```

The advantage is simplicity and caching only data that is actually accessed. The disadvantage is that multiple concurrent misses can query the database simultaneously; single-flight/locking or TTL jitter is needed under high load.

### 9.2. Read-through

The application reads through a cache abstraction. The cache fetches data from the source itself on a miss. This pattern centralizes load logic in the cache layer, but requires understanding the library's retry, error, and invalidation behavior.

### 9.3. Write-through

On write, the application updates both the cache and the data source in a synchronous workflow. This keeps the cache fresh immediately after a write if the operation succeeds, but requires handling consistency when one step succeeds and the other fails.

### 9.4. Write-behind / write-back

The application writes to the cache first, then syncs to the source later. This pattern reduces write latency but increases the risk of data loss if the cache or worker fails before flushing. Use only with appropriate durability, queuing, and recovery.

### 9.5. TTL jitter

If thousands of keys are created simultaneously with an exact 300-second TTL, they can expire almost at the same time. Adding random jitter spreads out refresh times:

```text
Effective TTL = Base TTL + random jitter
Example: 300s + random(0..60s)
```

Jitter helps reduce expiration stampedes, but does not replace cache locking or load limiting.

### 9.6. Negative caching

Non-existent results can be cached briefly, such as 404 for missing slugs. This reduces repeated queries for non-existent keys, but the TTL should be short and invalidated when a new resource is created.

Do not cache 404s for too long if data can be created immediately after the first request.

## 10. Cache Stampede, Stale Data, and Risks

### 10.1. Cache stampede

A popular key expires, and hundreds of simultaneous requests see a miss and call the database/backend. The backend can overload at the exact moment the cache needs refreshing.

Mitigations:

- Nginx proxy_cache_lock.
- Single-flight in application cache.
- TTL jitter.
- Refresh ahead of expiration.
- Concurrency limits and queuing.
- Use stale-while-revalidate if business logic allows.

### 10.2. Multi-layer thundering herd

A full CDN purge, cleared Nginx cache, or deployment changing cache keys can cause multiple edges/proxies to miss simultaneously and funnel load to the origin.

A rollout plan should:

- Purge in scoped batches if supported by the provider.
- Warm hot URLs in a controlled manner.
- Use cache locking at each proxy.
- Rate-limit requests to the origin.
- Monitor upstream request rate and latency.
- Have a stale policy if data permits.

### 10.3. Stale data

A stale response is not necessarily a bug. It is a trade-off between freshness, latency, and availability.

Before enabling stale serving, answer:

- How old is data allowed to be at maximum?
- If the origin errors, is returning old data permitted?
- Does the data affect permissions, money, or transaction state?
- Does the client display the update timestamp?
- When the origin recovers, how does the cache refresh?

### 10.4. Cache key collision and data leak

If a key omits tenant, language, host, or necessary variation, responses can be shared with the wrong recipients.

Do not cache authenticated responses in a shared cache without a verified key and authorization design. Do not use a broad proxy_ignore_headers to force caching responses that upstream marked private/no-store.

### 10.5. Cache fragmentation

If a key includes every tracking query parameter, cookie, or unnecessary header, the same content can generate thousands of nearly identical entries.

Normalize the key only when you know precisely which parameters do not affect the response. Do not strip parameters with business meaning, locale, tenant, or access permissions.

## 11. Sample Nginx Proxy Cache Configuration

The example below caches public content from an HTTP upstream:

```nginx
http {
    proxy_cache_path /var/cache/nginx/public
        levels=1:2
        keys_zone=public_cache:50m
        max_size=2g
        inactive=30m
        use_temp_path=off;

    upstream web_backend {
        server 127.0.0.1:3201;
    }

    server {
        listen 8080;
        server_name cache.lab.test;

        location / {
            proxy_pass http://web_backend;

            proxy_http_version 1.1;
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_cache public_cache;
            proxy_cache_key "$scheme$host$request_uri";
            proxy_cache_methods GET HEAD;
            proxy_cache_valid 200 10s;
            proxy_cache_valid 404 2s;

            proxy_cache_bypass $http_authorization $http_cookie;
            proxy_no_cache $http_authorization $http_cookie;

            proxy_cache_lock on;
            proxy_cache_revalidate on;

            add_header X-Cache-Status $upstream_cache_status always;
        }
    }
}
```

This is an illustrative configuration. If the file is included inside an existing http block, do not add a nested http block. In practice, public and private routes should be clearly separated instead of bypassing every cookie if most of the website uses harmless cookies.

### 11.1. Understanding the cache key

$scheme$host$request_uri separates HTTP/HTTPS, hostname, and the full URI including query string. If the backend returns content based on headers like Accept-Language, ensure Vary is handled properly or add a normalized dimension to the key.

### 11.2. Understanding cache validity

proxy_cache_valid 200 10s is a fallback duration by status when upstream does not provide an appropriate freshness policy. If upstream returns Cache-Control, Expires, or X-Accel-Expires, Nginx uses that metadata according to module rules.

Responses with Set-Cookie, Cache-Control: private, no-cache, no-store, or X-Accel-Expires: 0 are generally not cached by default. Do not ignore these headers without evaluating privacy and semantics.

### 11.3. Private routes

Separate routes can be isolated:

```nginx
location /account/ {
    proxy_pass http://web_backend;

    proxy_cache off;
    proxy_set_header Host $host;
}
```

The backend should return an appropriate Cache-Control, such as private, no-store for sensitive data. proxy_cache off disables proxy caching in that location; browsers/CDNs still need appropriate policy headers.

### 11.4. Stale policy for public content

If content is allowed to be stale briefly when the backend errors:

```nginx
location /catalog/ {
    proxy_pass http://web_backend;

    proxy_cache public_cache;
    proxy_cache_valid 200 30s;

    proxy_cache_use_stale
        error timeout updating
        http_500 http_502 http_503 http_504;

    proxy_cache_background_update on;
    proxy_cache_lock on;

    add_header X-Cache-Status $upstream_cache_status always;
}
```

Enable stale only for routes whose semantics allow it. Do not apply this policy to access-permission endpoints or transactional operations.

## 12. Reading Cache Status and Identifying the HIT Layer

### 12.1. Nginx $upstream_cache_status

You can add:

```nginx
add_header X-Cache-Status $upstream_cache_status always;
```

Common values:

| Status | Meaning |
| --- | --- |
| MISS | No matching entry; request fetches response from upstream |
| HIT | Response served from cache |
| BYPASS | Request skipped cache according to configured conditions |
| EXPIRED | Entry exceeded freshness and needs fetching/revalidating |
| STALE | Nginx returned stale entry per policy |
| UPDATING | Returned stale while entry is being updated in the background |
| REVALIDATED | Entry confirmed still valid via revalidation |

Exact values can depend on processing flow, retries, and version. If there are multiple upstream attempts, read both the access log and error log.

### 12.2. Logging timing and cache status

Access log example:

```nginx
log_format cache_trace
    'request="$request" status=$status '
    'cache="$upstream_cache_status" '
    'request_time=$request_time '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_time="$upstream_response_time"';

access_log /var/log/nginx/cache-access.log cache_trace;
```

Place log_format in the http context. $upstream_cache_status shows Nginx's cache decision; upstream_addr, upstream_status, and upstream_response_time help determine whether the backend was called and how long it took.

Some HIT requests have no upstream timing because they do not generate an upstream request. When analyzing, distinguish empty values from errors.

### 12.3. Browser HIT Does Not Mean Nginx HIT

The request path can stop at any layer:

```text
Browser HIT
    -> does not send request to CDN/Nginx

Browser MISS, CDN HIT
    -> CDN returns response, origin receives no request

Browser MISS, CDN MISS, Nginx HIT
    -> Nginx returns response, application receives no request

All MISS
    -> request reaches application; app cache may HIT or MISS
```

The X-Cache-Status header added by Nginx reflects Nginx cache only when the request actually reaches Nginx. If the browser or CDN already HIT, that header may not appear in the response returned to the client.

### 12.4. Age and CDN cache status

A CDN may return Age to indicate how long the response has been in the shared cache, along with proprietary headers such as X-Cache, CF-Cache-Status, or another name depending on the provider.

There is no single standard CDN cache status header across all services. Read provider documentation and cross-check CDN analytics/dashboards.

## 13. Lab: Nginx Cache in Front of a Node.js Backend

This lab simulates Nginx proxy caching. It helps observe MISS, HIT, private responses, and language variants. The lab does not deploy a real CDN; CDN is simulated in the architecture explanation.

### 13.1. Diagram and ports

```text
curl / browser
     |
     v
NGINX 127.0.0.1:18081
     |
     | proxy_cache
     v
Node.js backend 127.0.0.1:3201
```

All listeners bind to loopback only. Do not expose lab ports to external networks.

| Component | Address |
| --- | --- |
| Nginx | 127.0.0.1:18081 |
| Node.js backend | 127.0.0.1:3201 |
| Test host | cache.lab.test |
| Cache directory | /var/cache/nginx/cache-lab |

### 13.2. Create the Node.js backend

Create `app.js` in the lab directory:

```javascript
const http = require("node:http");

let publicCounter = 0;
let privateCounter = 0;
let revalidateCounter = 0;

const server = http.createServer((req, res) => {
  const url = new URL(req.url, "http://127.0.0.1");

  if (url.pathname === "/public") {
    publicCounter += 1;
    res.writeHead(200, {
      "Content-Type": "application/json",
      "Cache-Control": "public, max-age=5, s-maxage=15",
      "ETag": '"public-v1"'
    });
    res.end(JSON.stringify({
      route: "public",
      backendCount: publicCounter,
      generatedAt: new Date().toISOString()
    }));
    return;
  }

  if (url.pathname === "/private") {
    privateCounter += 1;
    res.writeHead(200, {
      "Content-Type": "application/json",
      "Cache-Control": "private, no-store"
    });
    res.end(JSON.stringify({
      route: "private",
      backendCount: privateCounter,
      generatedAt: new Date().toISOString()
    }));
    return;
  }

  if (url.pathname === "/vary") {
    const language = req.headers["accept-language"] || "unspecified";
    res.writeHead(200, {
      "Content-Type": "text/plain; charset=utf-8",
      "Cache-Control": "public, max-age=30",
      "Vary": "Accept-Language"
    });
    res.end("language=" + language + "\n");
    return;
  }

  if (url.pathname === "/revalidate") {
    revalidateCounter += 1;
    const etag = '"revalidate-v1"';

    res.setHeader("ETag", etag);
    res.setHeader("Cache-Control", "public, max-age=2");

    if (req.headers["if-none-match"] === etag) {
      res.writeHead(304);
      res.end();
      return;
    }

    res.writeHead(200, {
      "Content-Type": "text/plain; charset=utf-8"
    });
    res.end("stable representation; origin checks=" +
      revalidateCounter + "\n");
    return;
  }

  res.writeHead(404, {
    "Content-Type": "text/plain",
    "Cache-Control": "no-store"
  });
  res.end("not found\n");
});

server.listen(3201, "127.0.0.1", () => {
  console.log("cache lab backend listening on 127.0.0.1:3201");
});
```

Run:

```bash
node app.js
```

Test the backend directly:

```bash
curl --noproxy '*' -i http://127.0.0.1:3201/public
```

Expect HTTP 200 and Cache-Control: public, max-age=5, s-maxage=15.

### 13.3. Create the cache directory

On Linux:

```bash
sudo mkdir -p /var/cache/nginx/cache-lab
```

Ensure the Nginx user has write permission to the directory and the filesystem has available space. User/group varies by installation; check the worker process before granting permissions.

Do not use 777 permissions. Only grant the required permissions to the Nginx user/group.

### 13.4. Configure Nginx

Create a file included inside the http context, e.g., cache-lab.conf:

```nginx
proxy_cache_path /var/cache/nginx/cache-lab
    levels=1:2
    keys_zone=lab_cache:10m
    max_size=100m
    inactive=10m
    use_temp_path=off;

upstream cache_lab_backend {
    server 127.0.0.1:3201;
}

server {
    listen 127.0.0.1:18081;
    server_name cache.lab.test;

    location = /private {
        proxy_pass http://cache_lab_backend;

        proxy_cache off;
        proxy_set_header Host $host;
        add_header X-Cache-Status $upstream_cache_status always;
    }

    location / {
        proxy_pass http://cache_lab_backend;

        proxy_http_version 1.1;
        proxy_set_header Host $host;

        proxy_cache lab_cache;
        proxy_cache_key "$scheme$host$request_uri";
        proxy_cache_methods GET HEAD;
        proxy_cache_revalidate on;
        proxy_cache_lock on;

        proxy_cache_valid 200 10s;
        proxy_cache_valid 404 2s;

        proxy_cache_bypass $http_authorization;
        proxy_no_cache $http_authorization;

        add_header X-Cache-Status $upstream_cache_status always;
    }
}
```

The backend returns Cache-Control for each endpoint. The /public response has max-age=5 and s-maxage=15; a shared proxy cache can use s-maxage per semantics. The /private response has private, no-store and the route also explicitly disables Nginx caching.

If the file is already included inside the http block, do not wrap it in another http {}. proxy_cache_path must be in the http context, not inside server or location.

### 13.5. Verify and reload

```bash
sudo nginx -t
sudo nginx -T
sudo systemctl reload nginx
sudo ss -lntp
```

If the system does not use systemd, use the appropriate reload command. Only reload after nginx -t succeeds.

### 13.6. Test public cache on first request

```bash
curl --noproxy '*' -i \
  --resolve 'cache.lab.test:18081:127.0.0.1' \
  http://cache.lab.test:18081/public
```

Expect header X-Cache-Status: MISS and body containing backendCount.

Call again immediately:

```bash
curl --noproxy '*' -i \
  --resolve 'cache.lab.test:18081:127.0.0.1' \
  http://cache.lab.test:18081/public
```

Expect HIT; the body retains the old backendCount because Nginx returns the stored response. The backend does not need to process the second request.

### 13.7. Test cache expiration

Wait longer than 15 seconds to exceed the shared cache's s-maxage=15 and call again. max-age=5 is only the freshness lifetime for private caches such as browsers; Nginx proxy cache is a shared cache so it uses s-maxage when present:

```bash
sleep 16
curl --noproxy '*' -i \
  --resolve 'cache.lab.test:18081:127.0.0.1' \
  http://cache.lab.test:18081/public
```

The entry has exceeded freshness according to the response's s-maxage=15. Nginx can fetch a new response from upstream and log EXPIRED or a related status depending on the processing flow. Call again immediately to observe a new HIT.

When s-maxage is present, the shared cache lifetime can differ from the browser max-age. Cross-check headers and $upstream_cache_status to confirm behavior on the running version.

### 13.8. Test private responses

Call twice:

```bash
curl --noproxy '*' -i \
  --resolve 'cache.lab.test:18081:127.0.0.1' \
  http://cache.lab.test:18081/private

curl --noproxy '*' -i \
  --resolve 'cache.lab.test:18081:127.0.0.1' \
  http://cache.lab.test:18081/private
```

Expect backendCount to increment on each call because the route does not use Nginx proxy cache and the response has private, no-store.

This test distinguishes public cached routes from private routes. In production, you must also verify CDN and browser policies; proxy_cache off only controls Nginx proxy cache.

### 13.9. Test Vary by language

Call with two headers:

```bash
curl --noproxy '*' -i \
  -H 'Accept-Language: vi' \
  --resolve 'cache.lab.test:18081:127.0.0.1' \
  http://cache.lab.test:18081/vary

curl --noproxy '*' -i \
  -H 'Accept-Language: en' \
  --resolve 'cache.lab.test:18081:127.0.0.1' \
  http://cache.lab.test:18081/vary
```

Expect the body to accurately reflect the language header. Origin returns Vary: Accept-Language; the cache must separate representations by this header. Repeat each language to observe cache hits for each variant.

If you change the cache key or disable Vary processing at a layer, test carefully to avoid serving the wrong language.

### 13.10. Test revalidation with ETag

Call the endpoint:

```bash
curl --noproxy '*' -i \
  --resolve 'cache.lab.test:18081:127.0.0.1' \
  http://cache.lab.test:18081/revalidate
```

The response has an ETag and max-age of 2 seconds. Wait for the entry to become stale:

```bash
sleep 3
curl --noproxy '*' -i \
  --resolve 'cache.lab.test:18081:127.0.0.1' \
  http://cache.lab.test:18081/revalidate
```

With proxy_cache_revalidate on, Nginx can send a conditional request with If-None-Match. The backend returns 304 if the ETag still matches. Nginx retains the cached body and updates freshness metadata.

Observe the backend logs to see the revalidation request; the client typically still receives the full representation body from Nginx cache rather than necessarily receiving 304.

### 13.11. Test bypass with Authorization

Call the public endpoint with Authorization:

```bash
curl --noproxy '*' -i \
  -H 'Authorization: Bearer lab-token' \
  --resolve 'cache.lab.test:18081:127.0.0.1' \
  http://cache.lab.test:18081/public
```

The proxy_cache_bypass configuration prevents requests with Authorization from reading the cache entry. proxy_no_cache prevents the response of this request from being stored.

Call again without Authorization to confirm the public cache entry was not replaced by the bypassed request's response.

### 13.12. Inspect the cache directory and logs

```bash
sudo find /var/cache/nginx/cache-lab -type f
sudo tail -n 100 /var/log/nginx/error.log
```

Cache files are organized by hash/levels. Do not manually edit or delete active cache files to inspect them. Use the cache status header and logs to observe the processing flow.

## 14. Diagnosing Cache Misses, Stale Data, and Cache Leaks

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Nginx always MISS | Upstream returns no-store, private, Set-Cookie, or key changes | Response headers, cache key, cache status |
| Browser still sees old content after deploy | Browser freshness still valid or unversioned URL | DevTools, Cache-Control, ETag, URL |
| CDN HIT but no Nginx logs | CDN returns response at edge | CDN cache status/Age/analytics |
| Nginx HIT but backend sees no request | Nginx serves cached entry | $upstream_cache_status, backend access log |
| User A receives User B's data | Shared cache key missing tenant/user dimension | Cache key, Cookie/Authorization, Vary |
| Languages mixed up | Vary or cache key does not separate Accept-Language | Response Vary and request headers |
| Simultaneous cache misses after deploy | Broad purge, cache key changed, or simultaneous TTL expiry | Origin RPS, cache hit ratio, deploy events |
| Backend load spikes when popular key expires | Cache stampede | Upstream RPS, proxy_cache_lock, app single-flight |
| Nginx cache does not revalidate | Missing ETag/Last-Modified or revalidation off | Request conditional headers, proxy_cache_revalidate |
| Private response still cached | Header ignore rules or missing bypass/no-cache | proxy_ignore_headers, Set-Cookie, Cache-Control |
| Cache disk exceeds expectation | max_size, inactive, filesystem, or cache manager | Disk usage, cache path, inactive policy |
| 304 but client lacks body | Client lacks matching representation or wrong validator | ETag, request conditional headers, client cache |
| X-Cache-Status missing | Request does not reach Nginx or different add_header scope | Browser/CDN cache, location selection, headers |

### 14.1. Procedure to identify which layer HIT

1. Check browser DevTools: did the request actually leave the browser, or does status show memory/disk cache?
2. Check CDN headers and analytics: CDN HIT/MISS/BYPASS, Age, and cache key.
3. Check Nginx X-Cache-Status or access log.
4. Check application logs to see if the request reached the backend.
5. If the backend was called, check app cache metrics before concluding the database was queried.

### 14.2. Procedure to investigate wrong-user responses

1. Identify the URL, host, tenant, user, and request headers affecting the response.
2. Compare cache keys in CDN and Nginx.
3. Check Vary, Cookie, Authorization, and Set-Cookie.
4. Check proxy_cache_bypass, proxy_no_cache, and any proxy_ignore_headers.
5. Disable shared cache for the sensitive route until key partitioning is verified.
6. Purge wrong entries via the mechanism supported by the cache provider.
7. Test two users/tenants against the same URL and confirm no cross-response leakage.

Do not merely clear the cache and conclude the bug is resolved; fix the root cause in the cache key/policy so the issue does not recur.

## 15. Route Cache Design Checklist

Before enabling caching, answer these questions:

| Question | Decision Needed |
| --- | --- |
| Is the response identical for all users? | Public/shared or private |
| Which methods are cached? | Usually GET/HEAD |
| Which host, query, header, or cookie alters the response? | Cache key and Vary |
| Does the response involve Authorization or Set-Cookie? | Bypass/no-cache or no shared-cache |
| How long is freshness acceptable? | max-age/s-maxage/TTL |
| Should stale be served when origin errors? | stale policy |
| When data changes, how is invalidation done? | TTL, versioned URL, purge, event |
| Could concurrent cache misses overload the backend? | Lock, single-flight, warmup |
| Is revalidation needed? | ETag/Last-Modified |
| How will caching be monitored? | HIT ratio, MISS, BYPASS, Age, latency, origin RPS |

A route should only be cached after knowing which data dimensions the response depends on. If undetermined, start with caching disabled or a private/no-store policy and measure first.

## 16. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| no-cache means do not store | False: it may be stored but must be revalidated before use |
| no-store and private are the same | False: private blocks shared cache; no-store prohibits storing |
| Browser purge clears CDN/Nginx cache | False: each layer has its own cache store |
| CDN HIT means the backend was called | False: HIT usually avoids calling the origin |
| Nginx proxy_cache_valid always overrides upstream Cache-Control | False: upstream cache headers are respected by Nginx per module semantics |
| proxy_cache_bypass prevents storing responses | False: it skips reading cache; proxy_no_cache prevents storing |
| Adding Cookie to cache key is always safe | False: risks exposing tokens in keys/logs and causes cache fragmentation |
| Long TTL always improves performance without trade-offs | False: freshness and invalidation can be wrong |
| ETag prevents requests from reaching origin | False: revalidation still sends a request to origin, usually only saving the body |
| HTTP 304 is an error response | False: it is a normal revalidation result |
| Cache stampede only happens in Redis | False: it can happen in CDN, Nginx, and application caches |
| inactive is the freshness TTL | False: inactive controls how long an unaccessed entry remains before eviction |
| A cache hit means data is always fresh | False: freshness and stale policy determine recency |
| Purging one layer clears all underlying layers | False: each cache layer has separate invalidation |

## 17. Hands-On Exercises

### Exercise 1 — Draw the cache path

Draw Browser → CDN → Nginx proxy cache → Application cache → Database. Describe the cases of browser HIT, CDN HIT, Nginx HIT, and all cache MISS. State which layers receive the request in each case.

### Exercise 2 — Read Cache-Control

Given the response:

```http
Cache-Control: public, max-age=60, s-maxage=300, stale-while-revalidate=30
ETag: "catalog-v4"
Vary: Accept-Language
```

Explain browser and shared cache freshness, the meaning of stale-while-revalidate, the role of ETag, and how variants are separated by language.

### Exercise 3 — Design a cache key

An API returns catalogs by host, tenant, and language. Propose an appropriate cache key and Vary. Explain the consequences if the key only includes the path.

### Exercise 4 — Distinguish bypass and no-cache

Given a request with Authorization and a response containing personal data. Write an Nginx configuration using proxy_cache_bypass and proxy_no_cache; explain why using only one of them may be insufficient.

### Exercise 5 — Cache stampede

A popular URL expires simultaneously with 500 incoming requests. Propose how to combine proxy_cache_lock, TTL jitter, background refresh, and origin load limiting.

### Exercise 6 — Revalidation

Create a backend returning ETag and Last-Modified. Use curl to send If-None-Match and If-Modified-Since. Observe 304 and explain why the body does not need to be retransmitted.

### Exercise 7 — Cache policy by data type

Propose policies for content-hashed assets, HTML, catalog pages, product prices, user profiles, and payment status. Explicitly state whether browser/CDN/Nginx may cache each.

### Exercise 8 — Diagnose stale data

A user still sees old data after deployment. Write an inspection procedure covering browser cache, CDN cache, Nginx cache, and application cache; identify invalidation at each layer.

### Exercise 9 — Test Vary and tenant isolation

Use two requests with the same URL but different Accept-Language or tenant headers. Verify that the cache returns the correct representation and does not leak data across tenants.

### Acceptance Criteria

- Correctly distinguish browser, CDN, Nginx proxy, and application caches.
- Correctly explain max-age, s-maxage, public, private, no-cache, no-store, must-revalidate, immutable, and stale directives.
- Understand ETag, Last-Modified, conditional requests, and 304.
- Design cache keys covering required host/query/tenant/representation dimensions.
- Configure Nginx cache zone, TTL, lock, revalidation, and cache status.
- Distinguish proxy_cache_bypass from proxy_no_cache.
- Do not shared-cache personal or sensitive responses.
- Explain TTL, invalidation, stale data, cache stampede, and cache poisoning.
- Use curl/logs to verify HIT, MISS, BYPASS, and revalidation.

## 18. Official References

- [NGINX Proxy Module — proxy_cache_path](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_path): declare cache zone and disk cache.
- [NGINX Proxy Module — proxy_cache](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache): enable cache in location.
- [NGINX Proxy Module — proxy_cache_key](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_key): cache key.
- [NGINX Proxy Module — proxy_cache_bypass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_bypass): skip cache lookup.
- [NGINX Proxy Module — proxy_no_cache](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_no_cache): prevent storing response.
- [NGINX Proxy Module — proxy_cache_use_stale](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_use_stale): serve stale responses.
- [NGINX Proxy Module — proxy_cache_revalidate](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_revalidate): revalidation with validators.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): HTTP caching semantics.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): validators, conditional requests, and status codes.
- [MDN — HTTP Caching](https://developer.mozilla.org/en-US/docs/Web/HTTP/Caching): browser and shared caches.
