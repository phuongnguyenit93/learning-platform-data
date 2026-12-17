# Impact of Cache-Control, Expires, Set-Cookie, and Vary

## 1. Why Do These Four Headers Govern Cache Behavior?

In the **NETWORK_PROXY_NGINX** module, Nginx is practiced as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, logging, and pre-backend troubleshooting. When Nginx or a CDN stores responses for reuse, four HTTP header groups directly influence whether a response is stored, shared, and returned to subsequent requests:

- **Cache-Control**: specifies where a response may be stored, how long it remains fresh, and when it must be revalidated.
- **Expires**: provides an absolute timestamp at which a response expires, primarily for compatibility with legacy HTTP caching mechanisms.
- **Set-Cookie**: carries cookies from server to client; it commonly signals that a response may be bound to a user session, though the header itself is not a complete cache directive.
- **Vary**: indicates which request headers alter the response so a cache does not serve the wrong variant to another request.

A caching bug rarely manifests as a syntax error. It can cause users to receive stale content, the wrong language, someone else's personalized response, or session cookies that do not belong to them. Therefore, when configuring caching, you must simultaneously understand HTTP semantics, Nginx caching rules, and how the application generates responses.

Illustrative architecture:

~~~text
Browser
   |
   | HTTP request
   v
Nginx reverse proxy / shared cache
   |                  |
   | cache HIT        | cache MISS / expired
   |                  v
   |              Application origin
   |                  |
   |<--- stored response + cache headers
   |
   v
Browser
~~~

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish a browser's private cache from Nginx/CDN shared caches.
2. Read and choose common Cache-Control directives properly.
3. Understand the differences between no-cache, no-store, private, and public.
4. Explain max-age, s-maxage, Expires, Date, and Age.
5. Configure Nginx's expires directive and understand the headers it generates.
6. Understand why Nginx proxy cache by default does not store responses with Set-Cookie.
7. Distinguish proxy_hide_header from proxy_ignore_headers.
8. Use Vary to separate variants by Accept-Encoding, Accept-Language, or Origin.
9. Distinguish proxy_cache_bypass and proxy_no_cache.
10. Design cache keys, TTL, revalidation, and policies for personalized content.
11. Test HIT/MISS/REVALIDATED, cookies, Cache-Control, and Vary using curl/logs.

## 2. Private Cache and Shared Cache

Not all caches share the same scope.

| Cache Type | Examples | Can Serve Multiple Users? | Role |
| --- | --- | --- | --- |
| Private cache | Cache inside one user's browser | No | Reduces load and speeds up responses for that specific client. |
| Shared cache | Nginx proxy_cache, CDN, reverse proxy cache | Yes | Reuses a single response across multiple requests/clients if policy allows. |
| Application cache | Redis, Memcached, in-application cache | Depends on design | Stores data or computation results per application logic. |

**Cache-Control: private** permits private caches to store the response while preventing shared caches from storing it under HTTP caching semantics.

**Cache-Control: no-store** instructs both private and shared caches not to store the response.

A website can use multiple cache layers simultaneously:

~~~text
Browser private cache
        |
        v
CDN shared cache
        |
        v
Nginx proxy_cache
        |
        v
Application / origin
~~~

A response allowed to be cached in the browser is not automatically allowed to be shared at the CDN or Nginx. Explicitly identify which headers govern each layer.

### 2.1. Request headers and response headers

Cache-Control can appear in both requests and responses, but its meaning depends on the sender.

| Position | Example | Meaning |
| --- | --- | --- |
| Request | Cache-Control: no-cache | Client asks caches not to use a stored response without successful revalidation. |
| Request | Cache-Control: no-store | Caches must not store the request or corresponding response. |
| Request | Cache-Control: max-age=0 | Client does not want a response older than 0; typically triggers validation or re-fetching. |
| Response | Cache-Control: max-age=300 | Response can be used while fresh for 300 seconds. |
| Response | Cache-Control: private | Shared caches must not store the response. |
| Response | Cache-Control: no-store | Caches must not store the response. |

Do not read a Cache-Control header while ignoring request/response direction. When diagnosing, inspect both request headers, response headers, and cache status logs.

## 3. Key Cache-Control Directives

Cache-Control is the primary response header describing response storage and reuse policies.

### 3.1. max-age

Example:

~~~http
Cache-Control: max-age=600
~~~

The response has a freshness lifetime of 600 seconds under HTTP cache age calculation rules.

- max-age applies to both private caches and shared caches.
- While the response is fresh, the cache can reuse it without querying the origin.
- Once stale, the cache must revalidate or fetch a new response, unless a rule permits serving stale.

Commonly used for public content reusable for a defined duration.

### 3.2. s-maxage

Example:

~~~http
Cache-Control: public, max-age=60, s-maxage=300
~~~

- Browsers/private caches use max-age=60.
- Shared caches such as Nginx or CDNs use s-maxage=300.
- s-maxage overrides max-age and Expires for shared caches.
- For shared caches, s-maxage also carries semantics requiring revalidation once the response becomes stale.

This is how different TTLs are set for browsers and reverse proxies. Use a longer TTL at shared caches only when the response is genuinely shareable across users.

### 3.3. public and private

~~~http
Cache-Control: public, max-age=300
~~~

public indicates the response may be stored by a shared cache if other caching conditions allow. It is often useful when responses have attributes that shared caches otherwise handle restrictively by default, such as requests with Authorization.

~~~http
Cache-Control: private, max-age=300
~~~

private permits private caches to store the response while forbidding shared caches from storing it.

**public does not strip personal data from a response.** Do not set public on account pages, per-tenant data, or session-dependent responses merely to increase the cache hit ratio.

### 3.4. no-cache does not mean do not store

~~~http
Cache-Control: no-cache
~~~

no-cache allows a cache to store the response, but the cache must not reuse that response for a subsequent request without first successfully revalidating with the origin.

For example, a browser can retain the response in cache, yet before reusing it must ask the server whether it remains valid. If the origin returns **304 Not Modified**, the cache can use the stored body alongside updated metadata.

Use no-cache when wanting to preserve validation capability while requiring the origin to verify freshness before every reuse.

### 3.5. no-store is the directive prohibiting storage

~~~http
Cache-Control: no-store
~~~

no-store instructs caches not to store the request or response. This is the common choice for responses containing sensitive information or disallowed from storage.

Do not confuse them:

| Directive | Can Cache Store? | Can Reuse Without Asking Origin? |
| --- | --- | --- |
| no-cache | Can store | No, requires successful validation. |
| no-store | Must not store | Cannot use response as a cache entry. |
| private | Private cache may store | Can use while fresh; shared cache must not store. |

no-store is a protocol directive, not an absolute guarantee against leakage. It does not replace TLS, access control, log protection, retention policies, or deleting data previously stored in an earlier system.

### 3.6. must-revalidate and proxy-revalidate

~~~http
Cache-Control: max-age=60, must-revalidate
~~~

Once a response becomes stale, the cache must revalidate with the origin before reusing it. The cache must not arbitrarily serve a stale response merely because the origin is temporarily unreachable.

proxy-revalidate has similar semantics for shared caches. The s-maxage directive also implies proxy-revalidate semantics for shared caches.

If Nginx is configured to serve stale responses on upstream errors, compare that policy against origin directives. Do not mechanically enable stale serving for responses requiring mandatory revalidation.

### 3.7. immutable

~~~http
Cache-Control: public, max-age=31536000, immutable
~~~

immutable indicates the representation will not change during its freshness lifetime. It is useful for assets with content hashes in their filenames, such as:

~~~text
/assets/app.7f3a91c2.js
/assets/logo.4b2d8e10.svg
~~~

When content changes, a new build creates a new URL. Do not set immutable on stable URLs like /assets/app.js if content at that URL can be replaced.

### 3.8. stale-while-revalidate and stale-if-error

Example:

~~~http
Cache-Control: public, max-age=60, stale-while-revalidate=30, stale-if-error=300
~~~

- stale-while-revalidate allows a cache to continue serving a stale response for a window while performing background validation/updating.
- stale-if-error allows a cache to use a stale response when the origin encounters certain specified errors.

These are cache extensions; verify support per cache. In Nginx, directives such as proxy_cache_use_stale and proxy_cache_background_update control part of stale/update behavior. They do not replace classifying responses and verifying content correctness.

## 4. Expires: Absolute Timestamp When a Response Expires

Example:

~~~http
Expires: Wed, 10 Dec 2026 10:00:00 GMT
~~~

Expires contains an absolute HTTP-date. Caches compare this timestamp against the current time to determine whether a response is still fresh or stale.

| Header/Directive | How Freshness Is Expressed |
| --- | --- |
| Cache-Control: max-age=600 | Duration in seconds. |
| Cache-Control: s-maxage=600 | Duration for shared caches. |
| Expires | Absolute timestamp per HTTP-date. |

When a response has both Cache-Control: max-age and Expires, max-age takes precedence. For shared caches, s-maxage takes precedence over both max-age and Expires.

Example:

~~~http
Date: Wed, 10 Dec 2026 09:00:00 GMT
Cache-Control: max-age=600
Expires: Wed, 10 Dec 2026 12:00:00 GMT
~~~

Caches use max-age=600 instead of waiting until Expires at 12:00. The Date and Age headers also participate in calculating the response's current age; caches do not simply use receipt time as a fresh baseline in every case.

### 4.1. Age shows how long a response has been in cache

Example:

~~~http
Age: 120
Cache-Control: max-age=600
~~~

Age: 120 indicates the response currently has an age of roughly 120 seconds under HTTP cache calculation rules. With no other factors, the response has about 480 seconds of freshness remaining.

Do not reset the full max-age every time a response passes through another cache. Caches must track response age across the delivery chain.

### 4.2. Expired Expires header

If Expires is in the past, the response is stale. Caches can send conditional requests to revalidate via ETag or Last-Modified, or re-fetch a new response.

A fixed Expires timestamp can cause unexpected behavior if system clocks skew. For newer systems, Cache-Control max-age/s-maxage is generally easier to operate because it expresses relative duration.

## 5. Nginx's expires Directive

Nginx has the **expires** directive in the HTTP headers module. This directive adds or modifies the **Expires** and **Cache-Control** response headers for supported response codes.

Syntax:

~~~nginx
expires time;
expires modified time;
expires epoch;
expires max;
expires off;
~~~

The directive can be declared in http, server, location, or if inside location.

By default, **expires off** means Nginx does not automatically add or modify these two headers. The directive affects only response codes supported by the headers module, such as 200, 201, 204, 206, 301, 302, 303, 304, 307, and 308. Verify actual status codes if an expires configuration seems to have no effect.

### 5.1. Positive duration

~~~nginx
location /assets/ {
    expires 30d;
}
~~~

Nginx sets Expires to the current time plus 30 days and generates:

~~~http
Cache-Control: max-age=2592000
~~~

This is suitable for public assets reusable for 30 days when content at the URL does not change unexpectedly.

### 5.2. Negative duration

~~~nginx
location /account/ {
    expires -1;
}
~~~

A negative duration sets Expires in the past and:

~~~http
Cache-Control: no-cache
~~~

It allows caches to retain the response while requiring revalidation before reuse. If sensitive content must not be stored, use an appropriate no-store policy instead of assuming expires -1 prohibits storage.

### 5.3. epoch, max, and off

~~~nginx
location /sensitive/ {
    expires epoch;
}
~~~

epoch sets Expires to a timestamp in the past and Cache-Control to no-cache.

~~~nginx
location /versioned-assets/ {
    expires max;
}
~~~

max sets Expires far in the future and Cache-Control to a max-age of roughly 10 years. Use only with immutable URLs, typically content-hashed files.

~~~nginx
location /api/ {
    expires off;
}
~~~

off disables Nginx adding or modifying Expires/Cache-Control via the expires directive at the current level. It does not automatically remove headers returned by the backend.

A value of **0** creates Expires at the current time and Cache-Control: max-age=0; a negative value creates Expires in the past and Cache-Control: no-cache. To forbid caches from storing a response, use no-store rather than merely setting max-age=0.

~~~nginx
location /frequently-changing/ {
    expires 0;
}
~~~

### 5.4. modified and time of day

~~~nginx
location /archive/ {
    expires modified +24h;
}
~~~

With modified, Expires is calculated from the file's mtime plus the configured duration. If an old file has existed for a long time, the expiration timestamp may already be in the past when the client receives it.

Nginx also supports time-of-day syntax with `@`, for example:

~~~nginx
expires @15h30m;
~~~

Use these forms only when caching policy genuinely needs to depend on mtime or time of day. For dynamic content from upstream, generally let the origin emit Cache-Control/Expires based on business logic.

### 5.5. Selecting expires by Content-Type

A map can select a policy based on response content type:

~~~nginx
map $sent_http_content_type $asset_expires {
    default                off;
    ~*image/               max;
    text/css               30d;
    application/javascript 30d;
    application/pdf        1d;
}

server {
    location / {
        expires $asset_expires;
    }
}
~~~

Map is declared in http. Verify the actual Content-Type sent by Nginx, especially for custom MIME types or proxied responses. Do not rely solely on content type if a URL might contain personal data.

### 5.6. expires affects response headers, not proxy_cache_valid

Distinguish two goals:

- **expires** creates or modifies Cache-Control/Expires seen by clients and upstream-facing caches.
- **proxy_cache_valid** sets a fallback cache duration for responses in Nginx proxy cache when the response provides no higher-priority freshness directive.

If Nginx both serves static files and acts as a reverse proxy, identify which directive applies to which responses. With proxy_cache, typically rely on Cache-Control/Expires from the origin or configure proxy_cache_valid explicitly; do not assume expires in the headers filter automatically sets internal TTL for proxy cache.

Avoid producing two conflicting Cache-Control headers by unintentionally combining expires and add_header Cache-Control. Inspect the final response using curl.

## 6. Set-Cookie and the Risk of Mis-Caching User Sessions

Example response:

~~~http
HTTP/1.1 200 OK
Set-Cookie: session_id=abc123; Secure; HttpOnly; SameSite=Lax
Content-Type: text/html
~~~

Set-Cookie instructs the client to store or update a cookie. Cookies often carry session identifiers, preferences, or other info sent back by the client on subsequent requests.

A response with Set-Cookie generally needs careful assessment because it may contain or initialize user-specific state.

### 6.1. Set-Cookie is not Cache-Control

The Set-Cookie header alone does not describe whether a response may be stored, how long a cache entry stays fresh, whether the response is shareable across users, or whether a cache must revalidate.

Under HTTP caching semantics, Set-Cookie should not be treated as a universal no-store directive for all cache types. Cache-Control policies and cache implementation rules remain essential.

However, **Nginx proxy cache by default does not store responses containing Set-Cookie**. This is Nginx's default protection to avoid storing responses that may be tied to a user session.

### 6.2. Why can Set-Cookie responses be dangerous when shared?

Suppose the backend returns a dashboard page along with a cookie:

~~~http
Set-Cookie: session_id=user-A-session; Secure; HttpOnly
Cache-Control: public, max-age=300
~~~

If the cache is configured to ignore Set-Cookie handling and stores this response, user B's request could receive user A's response or cookie.

Consequences can include:

- Sessions being shared or overwritten.
- Personalized content leaking to another user.
- Users being logged into the wrong account.
- Tenant data mixing across customers.

For responses with sessions or personal data, use a clear policy such as:

~~~http
Cache-Control: private, no-store
~~~

or at least private if private browser caches are permitted to store it per policy. no-store fits when the response must not be stored in any cache.

### 6.3. Nginx handling Set-Cookie in proxy_cache

By default, if upstream returns a response with a **Set-Cookie** header, Nginx does not cache that response.

Example:

~~~nginx
location /account/ {
    proxy_pass http://application;
    proxy_cache public_cache;
}
~~~

If the application returns Set-Cookie, that response is still forwarded to the client normally, but is not stored in the proxy cache by default.

This can lower the cache hit ratio more than desired if the backend accidentally emits Set-Cookie on public pages too. Fix application logic to issue cookies only when necessary, or separate public endpoints from session endpoints. Do not rush to ignore Set-Cookie merely to boost cache hit rates.

### 6.4. proxy_ignore_headers Set-Cookie is highly sensitive

~~~nginx
proxy_ignore_headers Set-Cookie;
~~~

This directive stops Nginx from treating Set-Cookie as a cache-control signal from upstream. It can cause responses with Set-Cookie to be cached if other conditions allow.

**Do not use this directive for responses with session cookies or personalized content.** If enabled, you must prove the response is genuinely safe to share, test with multiple independent clients, and have a clear technical justification.

### 6.5. proxy_hide_header is not the same as proxy_ignore_headers

~~~nginx
proxy_hide_header Set-Cookie;
~~~

proxy_hide_header prevents the Set-Cookie header from being sent from upstream to the client. It controls forwarding the header out to clients.

Meanwhile:

~~~nginx
proxy_ignore_headers Set-Cookie;
~~~

proxy_ignore_headers prevents Nginx from processing Set-Cookie as a header affecting caching.

| Directive | Effect |
| --- | --- |
| proxy_hide_header Set-Cookie | Hides Set-Cookie header from responses sent to clients. |
| proxy_ignore_headers Set-Cookie | Ignores Set-Cookie's impact on response/cache processing logic. |

Hiding cookies is not a way to make a response safe to cache. If the application needs session cookies, do not arbitrarily hide the header, as doing so can break authentication or prevent clients from receiving cookies.

## 7. Vary: Caches Must Distinguish Response Variants

One URL can produce multiple different representations depending on request headers.

For example, /manual/ returns Vietnamese HTML if the client sends:

~~~http
Accept-Language: vi
~~~

and English HTML if the client sends:

~~~http
Accept-Language: en
~~~

If a cache keys solely on URL without knowing the response depends on Accept-Language, it may return the Vietnamese copy to an English-requesting user.

The **Vary** header announces which request headers influence the representation:

~~~http
Vary: Accept-Language
~~~

Caches must compare the headers listed in Vary between the current request and the request that created the cache entry before reusing a response.

### 7.1. Common Vary examples

| Vary | Why Do Representations Differ? |
| --- | --- |
| Accept-Encoding | Server returns gzip, br, or uncompressed content. |
| Accept-Language | Server returns content by language. |
| Origin | Server returns CORS Access-Control-Allow-Origin matching the client's origin. |
| Accept | Server picks JSON, HTML, or another format via content negotiation. |
| User-Agent | Some legacy systems return different content by device/browser type. |

Example response:

~~~http
Content-Type: text/html
Vary: Accept-Language
~~~

The cache distinguishes representations generated from requests with different Accept-Language values.

### 7.2. Vary: Accept-Encoding

When the server can return compressed or uncompressed responses:

~~~http
Vary: Accept-Encoding
Content-Encoding: gzip
~~~

Nginx has the directive:

~~~nginx
gzip_vary on;
~~~

This directive adds Vary: Accept-Encoding to responses when gzip is enabled and the response is compressed, preventing intermediate caches from serving a compressed representation to clients that do not support it.

If a response varies by Accept-Encoding yet lacks an appropriate Vary, shared caches can serve the wrong representation to other requests.

### 7.3. Vary: Origin for CORS

An API may respond:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
~~~

If the server selects Access-Control-Allow-Origin based on the request Origin, Vary: Origin helps caches separate responses for different origins.

If the server always returns the same wildcard value independent of request Origin, adding Vary: Origin is not strictly necessary. Determine which headers the response actually varies on.

### 7.4. Vary: * cannot match for reuse

~~~http
Vary: *
~~~

Under HTTP caching semantics, a response with Vary: * cannot be treated as matching a subsequent request in the normal way. **Nginx proxy cache does not store responses with Vary: *.**

If an origin sends Vary: * unexpectedly, inspect which middleware or framework is adding that header and decide whether it is intentional.

### 7.5. Vary: Cookie can create too many variants

~~~http
Vary: Cookie
~~~

If cookies contain session IDs or many values varying per user, caches can generate huge numbers of variants with virtually zero cache hits across users.

Vary: Cookie also does not replace authorization. For session-dependent content, usually bypass and avoid storing in shared caches rather than trying to cache across the entire cookie header.

### 7.6. Vary does not replace cache keys and access policies

Vary handles request headers explicitly named by the response. It does not automatically classify every personalization factor such as backend session state, user identity authenticated outside headers, tenant derived from tokens, database permissions, or cookies the response forgot to list in Vary.

If a response depends on private data yet lacks Vary or bypass/no-cache, the cache can return the wrong content. For personalized responses, the safe approach is generally not using shared cache.

## 8. In What Order Does Nginx proxy_cache Read Headers?

When configuring Nginx proxy cache, response storage duration can be determined by:

1. **X-Accel-Expires** from upstream.
2. Absent X-Accel-Expires, the **Expires** or **Cache-Control** headers.
3. If the response provides no suitable cache duration, **proxy_cache_valid** configuration can set a default duration.

For example, upstream sends:

~~~http
X-Accel-Expires: 30
Cache-Control: public, max-age=600
~~~

Nginx uses a 30-second cache duration per X-Accel-Expires.

If X-Accel-Expires has a value of **0**, the response is not cached. If this header is absent, Nginx examines Expires/Cache-Control.

### 8.1. Set-Cookie and Vary in Nginx cache rules

Nginx proxy cache by default:

- Does not cache responses with Set-Cookie.
- Does not cache responses with Vary: *.
- Caches responses with Vary other than * per the request headers specified by Vary.
- Processes Cache-Control and Expires to determine storability and freshness.

These behaviors can be altered using **proxy_ignore_headers**. Change them only when you fully understand the consequences.

### 8.2. proxy_cache_valid as fallback TTL

~~~nginx
location /public-api/ {
    proxy_cache public_cache;
    proxy_cache_valid 200 301 302 5m;
    proxy_pass http://application;
}
~~~

If upstream gives no higher-precedence cache duration, Nginx can cache statuses 200, 301, and 302 for 5 minutes.

Different durations can be set by status:

~~~nginx
proxy_cache_valid 200 302 10m;
proxy_cache_valid 404 1m;
~~~

If only a duration is declared without specifying statuses, Nginx applies it to 200, 301, and 302. Using any can cache every status; evaluate carefully as error responses or sensitive responses could be unintentionally stored.

### 8.3. Origin cache headers take precedence over proxy_cache_valid

If the origin sends valid Cache-Control or Expires, these headers take precedence over proxy_cache_valid's fallback TTL.

Example:

~~~http
Cache-Control: private, no-store
~~~

Do not expect proxy_cache_valid 200 1h to override upstream's no-store policy. If Nginx is configured to ignore Cache-Control, that is a separate policy change and can leak data.

## 9. Cache Keys and Vary

Nginx must determine which request a cached response entry belongs to. The **proxy_cache_key** directive defines the cache key.

Default:

~~~nginx
proxy_cache_key $scheme$proxy_host$request_uri;
~~~

The key typically includes HTTP/HTTPS scheme, upstream proxy host name, and full URI, usually including query string via request_uri.

A custom key can be set:

~~~nginx
proxy_cache_key "$scheme$host$request_uri";
~~~

This is useful if one upstream serves multiple hostnames and content differs by Host.

### 9.1. Do not drop the query string when queries affect content

Suppose an API:

~~~text
/products?page=1
/products?page=2
~~~

If the cache key uses only $uri, both requests can share a cache entry because $uri omits the query string. When queries alter content, use $request_uri or add appropriate queries to the key.

Do not strip query parameters merely to raise the hit ratio if they affect the result.

### 9.2. Vary and proxy_cache_key perform two related tasks

- **proxy_cache_key** defines the base key of the request.
- **Vary** instructs caches to distinguish representations by the request headers specified in the response.

Nginx natively handles Vary in proxy cache. You do not need to manually add every header to the cache key if the origin already emits Vary properly. Still, inspect real responses and ensure the origin does not forget Vary for a header-dependent representation.

### 9.3. Do not blindly cache by Cookie

Adding the entire $http_cookie to the cache key can produce vast numbers of variants and store personalized content. If a response genuinely depends on session cookies, typically bypass caching and prevent storage instead of turning cookies into a cache key.

For non-sensitive preferences like language, you can normalize into a small allowlisted value using map if the application is designed to share by that preference. Ensure every other factor that could personalize the response is also handled.

## 10. proxy_cache_bypass and proxy_no_cache

These two directives typically go together when requests carry authentication or cookies.

### 10.1. proxy_cache_bypass

~~~nginx
proxy_cache_bypass $http_authorization;
~~~

If any parameter has a non-empty, non-0 value, Nginx does not use the cache to serve that request. The request is forwarded to upstream.

It controls **cache reading**.

### 10.2. proxy_no_cache

~~~nginx
proxy_no_cache $http_authorization;
~~~

If the condition has a non-empty, non-0 value, the response received from upstream will not be stored in cache.

It controls **cache writing**.

### 10.3. Why are both usually needed?

With only bypass, a request with Authorization does not read cache, yet the upstream response can still be stored without a write-prevention condition.

With only no_cache, a request with Authorization can read an existing cache entry; the new response is not saved, yet the old response can still be served.

Safer pattern for routes with cookies/Authorization:

~~~nginx
map $http_authorization $skip_auth_cache {
    default 1;
    ""      0;
}

map $http_cookie $skip_cookie_cache {
    default 1;
    ""      0;
}

server {
    location /api/ {
        proxy_cache public_cache;

        proxy_cache_bypass $skip_auth_cache $skip_cookie_cache;
        proxy_no_cache     $skip_auth_cache $skip_cookie_cache;

        proxy_pass http://application;
    }
}
~~~

In this example, any request with Authorization or Cookie skips cache and its response is not stored. This is a conservative policy that can lower hit ratios if the application uses benign cookies; relax only after explicitly classifying cookies and responses.

## 11. Sample Configuration: Caching Public Assets

The example below creates a shared cache zone and caches public assets:

~~~nginx
http {
    proxy_cache_path /var/cache/nginx/public
        levels=1:2
        keys_zone=public_cache:50m
        max_size=5g
        inactive=60m
        use_temp_path=off;

    upstream static_origin {
        server 10.20.1.11:8080;
        server 10.20.1.12:8080;
    }

    server {
        listen 8080;
        server_name assets.example.test;

        location /assets/ {
            proxy_pass http://static_origin;

            proxy_set_header Host $host;

            proxy_cache public_cache;
            proxy_cache_key "$scheme$host$request_uri";

            proxy_cache_valid 200 301 302 10m;
            proxy_cache_revalidate on;
            proxy_cache_lock on;

            add_header X-Cache-Status $upstream_cache_status always;
        }
    }
}
~~~

Components:

- **proxy_cache_path** declares the cache file location and shared memory zone.
- **keys_zone** keeps cache key metadata in shared memory.
- **max_size** sets the disk cache size limit; cache manager can clean old entries as needed.
- **inactive** specifies that entries unaccessed for this duration can be deleted even if still fresh.
- **proxy_cache** enables the cache zone at the location.
- **proxy_cache_valid** sets fallback TTLs by status.
- **proxy_cache_revalidate** enables revalidating stale responses via If-Modified-Since and If-None-Match when validators exist.
- **proxy_cache_lock** helps limit concurrent requests from simultaneously populating a new cache entry.
- **X-Cache-Status** aids cache observation; keep diagnostic headers only if environment policy permits.

Origin can return:

~~~http
Cache-Control: public, max-age=3600
Vary: Accept-Encoding
ETag: "asset-v42"
~~~

Nginx respects Cache-Control and Vary from upstream. If origin returns Set-Cookie or Vary: *, the response is not cached by default.

### 11.1. Do not blindly share a single cache zone across all content

A cache zone can be shared across multiple locations, provided you agree on:

- Does the cache key distinguish hostname and scheme appropriately?
- Do routes share the same freshness policy?
- Are there personalized responses or Authorization?
- Should cache zones be separated by content type/tenant?
- Are capacity and inactive duration suitable?

Separating cache zones can clarify operations and purging, but does not replace a proper cache key.

## 12. Sample Configuration: Not Caching Personalized Content

For account pages or session-dependent APIs, you can proactively skip cache:

~~~nginx
map $http_authorization $skip_auth_cache {
    default 1;
    ""      0;
}

map $http_cookie $skip_cookie_cache {
    default 1;
    ""      0;
}

server {
    location /account/ {
        proxy_pass http://application;

        proxy_cache public_cache;

        proxy_cache_bypass $skip_auth_cache $skip_cookie_cache;
        proxy_no_cache     $skip_auth_cache $skip_cookie_cache;

        add_header Cache-Control "private, no-store" always;
    }
}
~~~

In this example:

- Requests with Authorization or Cookie do not read cache.
- Corresponding responses are not stored.
- Responses received by clients are tagged private, no-store.

This is a defense-in-depth policy. Confirm whether application responses are truly sensitive and inspect upstream headers. When using add_header, check inheritance rules and avoid creating a Cache-Control conflicting with origin headers.

If all requests to a route involve personalized data, disable cache at the location via:

~~~nginx
location /account/ {
    proxy_cache off;
    proxy_pass http://application;

    add_header Cache-Control "private, no-store" always;
}
~~~

Do not enable proxy_cache at a parent level and assume merely adding Cache-Control suffices if proxy config intentionally ignores control headers.

## 13. Revalidating Cache with ETag and Last-Modified

A response can carry validators:

~~~http
ETag: "page-v17"
Last-Modified: Wed, 10 Dec 2026 08:00:00 GMT
Cache-Control: public, max-age=60
~~~

Once the response becomes stale, caches can send conditional requests:

~~~http
If-None-Match: "page-v17"
If-Modified-Since: Wed, 10 Dec 2026 08:00:00 GMT
~~~

If content has not changed, the origin returns:

~~~http
HTTP/1.1 304 Not Modified
ETag: "page-v17"
Cache-Control: public, max-age=60
~~~

The cache can continue using the stored body and update freshness metadata. No need to transmit the full body again.

### 13.1. proxy_cache_revalidate

~~~nginx
location /catalog/ {
    proxy_cache public_cache;
    proxy_cache_revalidate on;

    proxy_cache_valid 200 10m;
    proxy_pass http://catalog_origin;
}
~~~

proxy_cache_revalidate on enables Nginx to send conditional requests when cached items become stale, based on Last-Modified and ETag stored in the cached response.

This saves bandwidth when content changes infrequently. It does not automatically make stale responses fresh again without origin confirmation.

### 13.2. no-cache and 304

A response with:

~~~http
Cache-Control: no-cache
ETag: "v17"
~~~

can be stored yet requires validation before reuse. If the origin returns 304, the cache can serve the stored representation.

This is why no-cache differs from no-store: one directive requires validation before reuse; the other forbids storage.

## 14. Operating Stale Cache and Background Updates

For public content, you may want to serve a stale copy while Nginx updates the cache or when the origin errors. Nginx provides the directives:

~~~nginx
location /public-catalog/ {
    proxy_cache public_cache;

    proxy_cache_background_update on;
    proxy_cache_use_stale error timeout updating
                            http_500 http_502 http_503 http_504;

    proxy_cache_valid 200 5m;
    proxy_pass http://catalog_origin;
}
~~~

- **proxy_cache_background_update on** permits sending a background subrequest to update an expired cache item while returning the stale copy to the client.
- **proxy_cache_use_stale** permits using stale responses in the listed scenarios, such as errors, timeouts, or updating.

Use only with data tolerant of staleness for a period of time. Do not use this pattern for account balances, access permissions, payment states, or content requiring absolute freshness.

If the origin returns must-revalidate, no-cache, or no-store, check interaction with the running Nginx version's stale-serving policy. Do not enable proxy_cache_use_stale to inadvertently contradict application freshness requirements.

## 15. How Do Cache-Control, Expires, Set-Cookie, and Vary Interact?

| Response | Browser/private cache | Default Nginx shared proxy cache | Things to watch out for |
| --- | --- | --- | --- |
| Cache-Control: public, max-age=300 | Can store and serve while fresh | Can cache if other conditions allow | Response must genuinely be safe to share. |
| Cache-Control: private, max-age=300 | Can store | Should not store in shared cache | Fits user-specific responses. |
| Cache-Control: no-cache | Can store but must validate | Do not reuse without validation; check upstream policy | Not synonymous with no-store. |
| Cache-Control: no-store | Must not store | Not cached per default header policy | Does not replace access control. |
| Future Expires | Can be fresh until that time unless overridden by Cache-Control | Nginx can use if no higher-precedence freshness directive exists | Cache-Control max-age/s-maxage has higher precedence. |
| Set-Cookie | Does not automatically mean no-store | Nginx does not cache responses with Set-Cookie by default | Do not ignore this header for session responses. |
| Vary: Accept-Encoding | Can store compressed/uncompressed variants | Nginx distinguishes by request headers listed in Vary | Origin must emit Vary accurately. |
| Vary: * | Cannot reuse via normal match | Nginx does not cache this response | Investigate why origin emits wildcard. |

The table describes protocol behavior and Nginx defaults; specific caches may have custom configurations or extensions. Always test with real responses rather than reasoning from a single header.

## 16. Cache Security and Data Leakage Bugs

### 16.1. Cache poisoning due to missing cache key components

If a response depends on queries or headers yet the cache key/Vary fails to reflect that difference, one request can cause the cache to store an unsuitable representation for another request.

Example:

~~~text
/search?q=public
/search?q=private
~~~

If the key uses only /search, both results can collide. Use request_uri or design keys including all components affecting the response.

### 16.2. Cache deception

If location config or cache keys misclassify URLs, a dynamic endpoint can be mistaken for a static asset. For instance, an account route ending in .css or .jpg could accidentally match a long-cached location.

Do not rely solely on file extensions. Verify actual routes, response headers, authentication, and content. Separate static asset locations from dynamic APIs.

### 16.3. Do not trust request Cache-Control to grant permissions

Clients can send:

~~~http
Cache-Control: public
~~~

or application-defined query parameters. These values do not prove a response is safe to share.

Response cache policy should be decided by the origin or trusted Nginx configuration. Do not use client-declared headers as grounds to skip authorization or turn private responses into public ones.

### 16.4. Policy changes do not delete old cache entries

If a route previously allowed caching and now switches to no-store, previously stored responses may persist in cache until they expire, are deleted, or are replaced by cache mechanics.

When changing from public to private/no-store:

1. Identify old cache zones and cache keys.
2. Purge or delete entries via a supported procedure.
3. Confirm all related edge/CDN caches have also been addressed.
4. Test with requests from two different users/sessions.
5. Verify old responses are no longer served.

Do not assume simply deploying new headers automatically clears previously stored content.

### 16.5. no-store does not replace data protection

For sensitive responses, combine:

- Application authentication and authorization.
- HTTPS/TLS.
- Appropriate Cache-Control: private, no-store.
- proxy_cache_bypass and proxy_no_cache when routes may traverse a cache zone.
- Avoiding logging tokens/cookies or sensitive content.
- Restricting read permissions on the filesystem cache directory.
- Retention and purge policies for caches outside Nginx.

## 17. Logging and Inspecting Cache Status

Nginx provides the **$upstream_cache_status** variable to observe cache status.

A log format:

~~~nginx
http {
    log_format cache_access
        'time=$time_iso8601 '
        'request="$request" '
        'status=$status '
        'cache=$upstream_cache_status '
        'upstream=$upstream_addr '
        'upstream_status=$upstream_status '
        'request_time=$request_time '
        'upstream_response_time=$upstream_response_time';

    access_log /var/log/nginx/cache-access.log cache_access;
}
~~~

Common statuses:

| Value | Meaning |
| --- | --- |
| MISS | No matching cache entry; Nginx fetches response from upstream. |
| HIT | Nginx uses fresh response in cache. |
| EXPIRED | Entry expired; Nginx contacts upstream to update. |
| STALE | Nginx serves stale response per allowed policy. |
| UPDATING | One request is updating the cache, another can receive stale if config permits. |
| REVALIDATED | Stale cache entry successfully revalidated and reusable. |
| BYPASS | Request skipped reading cache due to proxy_cache_bypass condition. |

$upstream_cache_status helps diagnose caching, but does not explain all HTTP semantics or backend response generation reasons. Cross-reference with Cache-Control, Expires, Set-Cookie, Vary, and application logs.

### 17.1. Do not log credentials to diagnose caches

Do not write full $http_cookie or $http_authorization into access logs. Use boolean flags like cache=BYPASS, request IDs, and controlled URIs instead of logging tokens/session IDs.

If you need to tell whether a request had cookies, use a map variable yielding has_cookie=1/0 without outputting actual cookie values.

## 18. Lab: Testing Four Headers with Nginx proxy_cache

This lab uses a test origin capable of returning different responses by path and an Nginx proxy cache in front. You can build the origin with any mock HTTP app; the lab focuses on headers and cache observation.

### 18.1. Lab diagram

~~~text
curl / Browser
      |
      v
Nginx proxy :8080
      |
      | cache zone
      |
      +---- MISS / EXPIRED ----> Mock origin :9000
      |
      +<--- response headers/body
      |
      +---- HIT -------------> Client
~~~

Prerequisites:

- Nginx with HTTP proxy module.
- A mock origin listening on **127.0.0.1:9000**.
- Origin has endpoints returning selectable headers:
  - /public: Cache-Control public, max-age.
  - /private: Cache-Control private.
  - /nocache: Cache-Control no-cache and ETag.
  - /nostore: Cache-Control no-store.
  - /cookie: Set-Cookie.
  - /vary: Vary: Accept-Language.
  - /vary-star: Vary: *.
- Nginx listening on **127.0.0.1:8080**.

If using a different mock server, preserve the corresponding header behavior.

### 18.2. Nginx configuration

~~~nginx
worker_processes 1;

events {
    worker_connections 1024;
}

http {
    proxy_cache_path /tmp/nginx-cache-lab
        levels=1:2
        keys_zone=lab_cache:10m
        max_size=100m
        inactive=10m
        use_temp_path=off;

    upstream mock_origin {
        server 127.0.0.1:9000;
    }

    log_format cache_lab
        'request="$request" '
        'status=$status '
        'cache=$upstream_cache_status '
        'upstream=$upstream_addr '
        'request_time=$request_time';

    server {
        listen 127.0.0.1:8080;
        server_name localhost;

        access_log /var/log/nginx/cache-lab.log cache_lab;

        location / {
            proxy_pass http://mock_origin;

            proxy_set_header Host $host;

            proxy_cache lab_cache;
            proxy_cache_key "$scheme$host$request_uri";
            proxy_cache_valid 200 1m;

            add_header X-Cache-Status $upstream_cache_status always;
        }
    }
}
~~~

This is a short lab to observe default behavior. Do not use a cache zone in /tmp for production. Production requires dedicated filesystem, permissions, capacity, retention, and monitoring.

### 18.3. Validate configuration and start

~~~bash
sudo nginx -t
sudo nginx -s reload
~~~

Confirm the mock origin is running before calling Nginx.

### 18.4. Test Cache-Control public

~~~bash
curl -i http://127.0.0.1:8080/public
curl -i http://127.0.0.1:8080/public
~~~

Observe:

- First request is typically MISS.
- Next request can be HIT while the response remains fresh.
- X-Cache-Status response header reflects status.
- If origin returns a different max-age, Nginx uses freshness from upstream headers instead of relying solely on fallback TTL.

### 18.5. Test private and no-store

~~~bash
curl -i http://127.0.0.1:8080/private
curl -i http://127.0.0.1:8080/private

curl -i http://127.0.0.1:8080/nostore
curl -i http://127.0.0.1:8080/nostore
~~~

Verify responses do not become cache HIT under shared cache policy. Compare origin's Cache-Control with cache status.

### 18.6. Test no-cache and ETag

~~~bash
curl -i http://127.0.0.1:8080/nocache
curl -i http://127.0.0.1:8080/nocache
~~~

Temporarily enable proxy_cache_revalidate on inside location and call again. Origin must support ETag/conditional requests to return 304 when the representation is unchanged.

Observe ETag, If-None-Match, upstream status, and cache status.

### 18.7. Test Set-Cookie

~~~bash
curl -i http://127.0.0.1:8080/cookie
curl -i http://127.0.0.1:8080/cookie
~~~

Origin returns Set-Cookie. By default, Nginx does not cache this response. Verify subsequent requests still reach origin instead of getting HIT.

Do not add proxy_ignore_headers Set-Cookie to this lab unless conducting a controlled experiment and understanding the session-sharing risk.

### 18.8. Test Vary

Send two requests with different languages:

~~~bash
curl -i -H 'Accept-Language: vi' http://127.0.0.1:8080/vary
curl -i -H 'Accept-Language: en' http://127.0.0.1:8080/vary
curl -i -H 'Accept-Language: vi' http://127.0.0.1:8080/vary
~~~

Origin needs to return different representations and:

~~~http
Vary: Accept-Language
~~~

The Vietnamese request must not mistakenly receive the English representation. Repeated Vietnamese requests can become HIT for the matching variant.

### 18.9. Test Vary: *

~~~bash
curl -i http://127.0.0.1:8080/vary-star
curl -i http://127.0.0.1:8080/vary-star
~~~

Nginx does not cache responses with Vary: * by default. Confirm logs do not transition to HIT for this response.

### 18.10. Test bypass and no_cache for cookies

Add map at the http level:

~~~nginx
map $http_cookie $skip_cookie_cache {
    default 1;
    ""      0;
}
~~~

In location:

~~~nginx
proxy_cache_bypass $skip_cookie_cache;
proxy_no_cache $skip_cookie_cache;
~~~

Call the same URI with and without Cookie. Requests with cookies must bypass cache and responses must not be stored. Test both directives: one controls cache read, the other controls cache write.

## 19. Troubleshooting: Common Cache Mistakes

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Always MISS | Cache-Control no-store/private, Set-Cookie, Vary: *, key changes, or request bypassed | Inspect response headers, key, cookies, and cache status logs. |
| Private response cached | Ignored Cache-Control/Set-Cookie, key missing session dimension, or wrong bypass/no_cache | Check proxy_ignore_headers, proxy_cache_bypass, proxy_no_cache, and cache key. |
| User A receives User B's content | Cache shared personalized responses | Disable shared cache for route, add private/no-store, and purge old entries. |
| Browser holds asset too long | max-age/Expires too long for unversioned URL | Use content-hashed filenames or reduce TTL. |
| CDN/Nginx holds response longer than browser | s-maxage longer than max-age | Check both s-maxage and max-age. |
| Expires does not work as expected | Cache-Control max-age/s-maxage takes higher precedence | Read all response headers and Age. |
| no-cache response still stored | no-cache allows storage but requires revalidation | Check ETag/Last-Modified and conditional requests. |
| no-store response still gets HIT | proxy_ignore_headers Cache-Control or another cache config ignores header | Check Nginx config, CDN, and cache layers. |
| Set-Cookie response still gets HIT | proxy_ignore_headers Set-Cookie or another cache has separate policy | Check Nginx and CDN; verify sessions are not shared. |
| Cookie does not reach browser | proxy_hide_header Set-Cookie or application does not emit cookie | Check response headers and proxy_hide_header. |
| Vietnamese request gets English copy | Origin missing Vary: Accept-Language or cache ignores variants | Check Vary and individual request responses. |
| Client gets wrong gzip representation | Missing Vary: Accept-Encoding or gzip_vary not enabled | Check Content-Encoding and Vary. |
| Random CORS errors | ACAO response varies by Origin without Vary: Origin | Check request Origin and response Vary. |
| Many cache variants with no HIT | Vary: Cookie/User-Agent or header with too many values | Reduce variant dimensions or bypass personalized routes. |
| Cache key collides across different queries | Used $uri instead of request_uri when queries alter response | Check proxy_cache_key. |
| Old cache still appears after deploy | Old entry not yet expired/purged | Purge or wait TTL; inspect all cache layers. |
| Nginx returns stale on origin error | proxy_cache_use_stale or background update | Check stale policy and origin freshness requirements. |
| X-Cache-Status missing | add_header inheritance or response/status behavior | Check effective location and header configuration. |
| TTL differs from proxy_cache_valid | Upstream sent X-Accel-Expires/Expires/Cache-Control | Check upstream headers and freshness precedence. |

### Diagnostic workflow

1. Identify whether the response came from browser, CDN, Nginx proxy cache, or origin.
2. Record request URI, method, Host, presence of Cookie/Authorization, and relevant request headers.
3. Inspect response Cache-Control, Expires, Date, Age, Set-Cookie, and Vary.
4. Check Nginx $upstream_cache_status.
5. Verify cache key distinguishes necessary scheme, host, URI, and query.
6. Check proxy_cache_bypass and proxy_no_cache.
7. Check proxy_ignore_headers and proxy_hide_header.
8. Check ETag/Last-Modified if stale responses require revalidation.
9. Compare responses of two independent users/sessions to spot cache leakage.
10. If changing public/private/no-store policies, purge old entries per procedure.
11. Inspect all cache layers, not just Nginx.
12. Do not log raw Cookie or Authorization values during root cause analysis.

## 20. Practice Exercises and Self-Check Questions

### Exercise 1. Choose Cache-Control for an asset

A JavaScript file has a content hash in its name and is never overwritten at the same URL. Choose an appropriate Cache-Control so browsers and CDNs can cache it long-term. Explain the roles of public, max-age, and immutable.

### Exercise 2. Distinguish no-cache and no-store

An account page may contain sensitive data. Compare Cache-Control: no-cache with Cache-Control: no-store. Choose the policy and explain why using only expires -1 is insufficient to prohibit storage.

### Exercise 3. Two different TTLs

A public API needs 30 seconds of browser cache yet 5 minutes of CDN/Nginx cache. Write Cache-Control with max-age and s-maxage. Explain which directive shared caches prioritize.

### Exercise 4. Set-Cookie and Nginx

An origin returns HTML along with a session Set-Cookie. Nginx proxy_cache gets no HITs. Explain default behavior. Why can proxy_ignore_headers Set-Cookie cause session leakage? Distinguish it from proxy_hide_header.

### Exercise 5. Vary by language

An endpoint returns Vietnamese or English HTML based on Accept-Language. Write the appropriate Vary response header and describe how to test both variants with curl.

### Exercise 6. Vary for CORS

An API returns Access-Control-Allow-Origin equal to the request's Origin value. Why is Vary: Origin needed? What can happen if a CDN shares responses without considering Origin?

### Exercise 7. Cache key missing query

An Nginx setup uses proxy_cache_key $scheme$host$uri; for a search endpoint. Requests with different queries receive the same cached result. Explain the cause and write a proper cache key.

### Exercise 8. Bypass and do not store

A route may receive a session cookie or Authorization. Write maps so requests with either value bypass cache and responses are not stored. Explain why both proxy_cache_bypass and proxy_no_cache are required.

### Exercise 9. no-cache and ETag

A response has Cache-Control: no-cache and an ETag. Describe the next request, conditional request, and 304 response. Why can the response still remain in the cache?

### Exercise 10. Switching from public to private

An endpoint was previously cached publicly but now returns personal data. Plan the header updates, bypass/no_cache configuration, purging of old cache, and verification that previous users' responses are gone.

### Self-Check Questions

1. How does a private cache differ from a shared cache?
2. What does Cache-Control max-age specify?
3. Which cache type does s-maxage apply to?
4. How do public and private differ?
5. Why is no-cache not synonymous with no-store?
6. When should no-store be used?
7. What does must-revalidate mean after a response becomes stale?
8. Which type of URL is immutable suitable for?
9. Does Expires represent a timestamp or a duration?
10. When both max-age and Expires exist, which do caches prioritize?
11. Does s-maxage take precedence over Expires in shared caches?
12. What Cache-Control does expires -1 generate?
13. Which type of asset is expires max suitable for?
14. What role does proxy_cache_valid play?
15. How does Nginx handle responses with Set-Cookie by default?
16. Why is Set-Cookie not a universal no-store directive?
17. What risk does proxy_ignore_headers Set-Cookie carry?
18. How does proxy_hide_header differ from proxy_ignore_headers?
19. What problem does Vary solve?
20. Why can Vary: * not produce normal cache hits?
21. When responses vary by Accept-Encoding, which header is needed?
22. When CORS responses vary by Origin, which Vary is needed?
23. Why does Vary: Cookie typically create too many variants?
24. How does proxy_cache_key differ from Vary?
25. Does proxy_cache_bypass control cache reading or writing?
26. Does proxy_no_cache control cache reading or writing?
27. Why do routes with Authorization usually require both directives?
28. How do ETag and Last-Modified support revalidation?
29. How can $upstream_cache_status help diagnose issues?
30. When switching from public to no-store, why must old cache entries be handled?

## 21. Key Takeaways to Remember

- **Cache-Control** is the primary directive governing response storability and freshness.
- **max-age** applies to private and shared caches; **s-maxage** overrides max-age/Expires in shared caches.
- **public** allows shared caching when other conditions are met; **private** prevents shared caches from storing responses.
- **no-cache** permits storage but mandates validation before reuse; **no-store** forbids storage.
- **Expires** is an absolute HTTP-date. When max-age is present, max-age takes precedence; s-maxage has higher precedence in shared caches.
- Nginx's **expires** directive creates/modifies Expires and Cache-Control on responses; it does not replace proxy_cache_valid for setting fallback TTLs in Nginx proxy cache.
- Nginx proxy cache by default does not store responses containing **Set-Cookie**. Do not ignore Set-Cookie handling for responses containing sessions or personal data.
- **proxy_hide_header** hides headers from clients; **proxy_ignore_headers** ignores a header's effect on cache processing. The two directives are not interchangeable.
- **Vary** indicates which request headers yield different representations. Vary: * is not stored by Nginx proxy cache; Vary: Cookie can generate excessive variants.
- **proxy_cache_key** identifies a cache entry; it must include URI/query/host/scheme components affecting the response. Nginx handles Vary natively when caching.
- **proxy_cache_bypass** skips cache on read; **proxy_no_cache** prevents writing responses to cache. Personalized routes typically require both.
- ETag and Last-Modified allow caches to revalidate stale responses and receive 304 when content is unchanged.
- When changing cache policies, handle old entries in Nginx/CDN and test with multiple users/sessions.
- Do not log raw Cookie/Authorization; inspect cache status, response headers, and origin logs for diagnostics.

### Official References for Cross-Checking

- Nginx — Proxy module (proxy_cache, proxy_cache_valid, proxy_ignore_headers, proxy_cache_key): https://nginx.org/en/docs/http/ngx_http_proxy_module.html
- Nginx — Headers module (expires): https://nginx.org/en/docs/http/ngx_http_headers_module.html
- Nginx — gzip module (gzip_vary): https://nginx.org/en/docs/http/ngx_http_gzip_module.html
- RFC 9111 — HTTP Caching: https://www.rfc-editor.org/rfc/rfc9111
- RFC 9110 — HTTP Semantics: https://www.rfc-editor.org/rfc/rfc9110
- RFC 8246 — HTTP Immutable Responses: https://www.rfc-editor.org/rfc/rfc8246
- OWASP — Web Cache Security Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Web_Cache_Security_Cheat_Sheet.html

TTLs, hostnames, IPs, cookies, and cache paths in examples are illustrative values only. Before production, explicitly classify public, personalized, and sensitive responses; test browser, Nginx, and CDN layers to ensure a single cache entry is never shared with the wrong recipient.
