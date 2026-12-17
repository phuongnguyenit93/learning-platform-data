# Conditions Suitable for Caching Responses and Risks of Caching Personal Data

In the **NETWORK_PROXY_NGINX** module, Nginx can store copies of backend responses in a shared cache zone to serve similar subsequent requests. On a cache hit, Nginx can return the response without calling the application, reducing latency, lowering backend load, and efficiently utilizing network resources.

However, a response should only be cached when it can be safely reused by other requests. Public homepage content, JavaScript files with hashed filenames, or public product catalogs are generally more suitable than account data, order history, private search results, or responses dependent on cookies/tokens.

The greatest risk of a shared cache is **returning one person's data to another person**. If the backend generates a response per user, tenant, access permission, or session, but the cache key does not distinguish those contexts, Nginx may cache the first request's response and return it to subsequent requests. A fast response with HTTP 200 does not prove that data was delivered to the right person.

This lesson helps you decide conditions for caching responses, design cache keys, control requests with cookies/Authorization, respect backend cache directives, and protect personal data. The content connects to Nginx reverse proxy, upstream, virtual hosts, static content, TLS/HTTPS, logging, and backend diagnostics.

After this lesson, you will be able to:

- Distinguish browser cache, shared proxy cache, and application business cache.
- Evaluate responses by method, status, freshness, headers, and personalization.
- Explain the roles of `proxy_cache_path`, `proxy_cache`, `proxy_cache_key`, and `proxy_cache_valid`.
- Design cache keys that separate scheme, host, URI, query string, and necessary representation variants.
- Distinguish `proxy_cache_bypass` from `proxy_no_cache` and configure both for sensitive requests.
- Handle Cookie, Authorization, `Set-Cookie`, `Vary`, `Cache-Control`, and `X-Accel-Expires`.
- Identify cache leakage, cache poisoning, stale personal data, and multi-tenant risks.
- Use cache lock, revalidation, and stale serving for public content.
- Observe `$upstream_cache_status` and cross-check access logs with the backend.
- Build an Nginx lab with public cache and private routes to test MISS, HIT, BYPASS, and policies against storing personal data.

## 1. Where Does Caching Sit in the Reverse Proxy Flow?

When Nginx receives a request, it can serve a static file, call a backend, or retrieve a response from the proxy cache. With a shared proxy cache, Nginx stores responses received from upstream on configured storage and uses metadata in shared memory to look up cache entries.

```mermaid
flowchart TD
    A["Client sends request"] --> B["Nginx selects virtual host and location"]
    B --> C{"Allowed to read cache?"}
    C -->|Yes| D{"Cache entry still valid?"}
    D -->|HIT| E["Return cached response"]
    D -->|MISS / EXPIRED| F["Send request to upstream"]
    C -->|BYPASS| F
    F --> G["Receive response from backend"]
    G --> H{"Response eligible for caching?"}
    H -->|Yes| I["Write response to cache"]
    H -->|No| J["Do not cache response"]
    I --> K["Return response to client"]
    J --> K
    E --> L["End"]
    K --> L
```

There are two independent decisions:

1. **Cache lookup:** is the current request allowed to read a stored response or must it call upstream?
2. **Cache storage:** is the new response allowed to be written to the cache or not?

Nginx provides two corresponding directives: `proxy_cache_bypass` and `proxy_no_cache`. For requests carrying identity or session information, you usually need to control both directions.

### 1.1. Browser cache and shared proxy cache

| Cache Type | Storage Location | Who Can Reuse It? | Common Mechanisms |
|---|---|---|---|
| Browser/private cache | A single user's browser or device | Primarily the same user/device | `Cache-Control: private`, `max-age` |
| Shared proxy cache | Nginx/CDN/reverse proxy | Multiple clients sharing one cache | `proxy_cache`, shared cache policy |
| Application cache | Redis, Memcached, or in-app cache | Depends on key and business logic | Cache keys designed by the application |

A response suitable for browser cache is not necessarily suitable for shared cache. For instance, an account page might be privately cached on the user's device under an appropriate policy, but should not be stored in an Nginx cache shared across many people.

### 1.2. Cache hit and cache miss

- **HIT:** Nginx finds a matching cache entry and can use the stored response.
- **MISS:** No matching entry; Nginx calls upstream.
- **EXPIRED:** An entry exists but its freshness time has expired; Nginx needs to fetch/revalidate a new response.
- **BYPASS:** The request is configured to skip cache lookup.
- **STALE:** Nginx serves an old response per allowed stale policy.
- **UPDATING:** May serve an old copy while a request is updating the cache.
- **REVALIDATED:** An old cache entry has been confirmed still valid via conditional request.

Exact status names should be cross-referenced with the `$upstream_cache_status` variable and Nginx version. Do not infer data safety solely from a HIT status.

### 1.3. Cache reduces repeated work, it does not fix backend logic

If the backend returns wrong data to user A, the cache can store and distribute that mistake faster. Caching does not replace authorization, tenant checks, or validation in the application. These controls must be correct before a response is treated as shareable public content.

## 2. Conditions for a Response to Be Suitable for Shared Cache

Before enabling caching, ask: **if a similar request comes from a different client, is this response still accurate and permitted to be shared?**

A response is generally suitable when:

- The content contains no personal information or per-session data.
- The result is identical for every client sharing the same cache key and same representation variant.
- The backend/application permits storing and reusing the response.
- The method and status align with the cache policy.
- Freshness is clearly defined via response headers or Nginx configuration.
- The cache key includes every data dimension that could make the response differ.
- Storage duration matches the rate of change and the impact of returning stale data.

### 2.1. Evaluation table by content type

| Content | Shared cache? | Conditions/notes |
|---|---|---|
| Content-hashed CSS/JS | Usually suitable | URL changes when content changes; long TTL can be used |
| Public images/logos | Usually suitable | Independent of user/session |
| Public landing pages | Potentially suitable | Control language, hostname, and campaign if they alter content |
| Public product catalogs | Potentially suitable | TTL based on data freshness; cache key covers variants |
| Customer-specific pricing | Should not use shared cache by default | Depends on tenant, contract, or permissions |
| Account profile pages | No | Personal/session data |
| Order history | No | Tied to identity and access permissions |
| API returning payment info | No | Sensitive data and changing state |
| Public search results | Conditionally | Query, locale, filters, and permissions must be in policy/key |
| Responses containing tokens or secrets | No | Do not store in shared cache |
| Internal health checks | Usually unnecessary | Can be returned directly, avoiding cached stale status |
| Transient error responses | Only with explicit policy | Caching 404 may make sense in some cases; do not arbitrarily cache sensitive errors |

### 2.2. Distinguishing public content from personalized content

An endpoint may look identical while its response varies by caller.

Examples:

- `GET /products/42` returning public name and description: cacheable if everyone sees the same data.
- The same endpoint adding membership-specific pricing: the response is no longer uniform.
- `GET /account` returning a profile based on session cookie: must not share cache.
- `GET /orders` returning history based on Authorization token: must not share cache.

Do not decide cacheability solely by HTTP method or URI. You must understand which data and identity generate the response.

### 2.3. Evaluating by freshness duration

A public page changing daily might accept a 5-minute or 15-minute TTL depending on requirements. A JS file built with a content hash can be cached for months because a new URL is generated when content changes.

Freshness must balance:

- Required data recency.
- How often the backend changes responses.
- Impact of stale data on users.
- Invalidation/versioning capability.
- Backend load upon cache expiration.
- Risk of serving stale data during backend errors.

Do not set a long TTL solely to increase the HIT ratio. A high HIT ratio on wrong or sensitive data is a bad outcome.

## 3. Methods, Status Codes, and Headers Determining Cacheability

Nginx proxy cache has default conditions and directives allowing tuning. You must consider request method, response status, and cache-control headers together.

### 3.1. HTTP methods

By default, proxy cache processes GET and HEAD methods. You can configure it explicitly:

```nginx
proxy_cache_methods GET HEAD;
```

POST, PUT, PATCH, and DELETE typically modify state or depend on body/auth; do not add them to cache methods without specific idempotency and cache semantics design.

For HEAD, Nginx by default can convert HEAD to GET to share the same cache entry via `proxy_cache_convert_head`. If conversion is disabled, check cache key and method to avoid serving the wrong representation.

### 3.2. Response status

Nginx can set freshness by status:

```nginx
proxy_cache_valid 200 301 302 10m;
proxy_cache_valid 404 1m;
```

The example caches 200/301/302 responses for 10 minutes and 404 for 1 minute if other caching conditions allow. Only cache 404 when content is public and having a newly created resource still return a cached 404 is acceptable.

Do not cache all 500/502/503/504 errors by default. If stale-on-error is needed, that is a separate policy, not a decision to cache all error responses.

### 3.3. Response headers controlling cache

Nginx considers response headers such as:

- `X-Accel-Expires`: cache duration directive intended for Nginx.
- `Cache-Control`: HTTP caching policy.
- `Expires`: expiration timestamp.
- `Set-Cookie`: responses with cookies are generally not cached by default.
- `Vary`: indicates request headers that may alter the representation.

Response headers from upstream can dictate freshness and cacheability. Do not ignore these headers to force caching without understanding why the backend set them.

### 3.4. Cache-Control: public, private, no-store, and no-cache

| Directive | HTTP Meaning | Safe Usage |
|---|---|---|
| `public` | Allows shared caches to store the response under appropriate conditions | Use only for content truly safe to share |
| `private` | Response intended for a single user; shared caches should not store it as a shared response | Use for user-bound responses |
| `no-store` | Caches must not store the response | Use for sensitive data or non-storable responses |
| `no-cache` | May be stored but must be revalidated before reuse per HTTP semantics | Use when old copy must not be reused without revalidation |
| `max-age=N` | Cache freshness lifetime in seconds | Set TTL appropriate for recency |
| `s-maxage=N` | Freshness lifetime for shared caches | Distinguish proxy/CDN policy from private cache |
| `must-revalidate` | Once stale, must revalidate before reuse per policy | Useful when arbitrary stale serving is forbidden |

Under HTTP caching semantics, `no-cache` is not synonymous with `no-store`: no-cache allows storage but requires revalidation before reuse; no-store forbids storage. Nginx processes upstream cache directives according to module/version; keep respecting response headers by default and verify actual behavior. Do not use `proxy_ignore_headers` to disable `Cache-Control`, `Expires`, `Set-Cookie`, or `Vary` merely to increase cache hits.

### 3.5. Set-Cookie and Vary

By default, Nginx does not cache upstream responses containing a `Set-Cookie` header. Responses with `Vary: *` are also not cached. For other Vary values, Nginx can use the corresponding request headers to distinguish variants.

Example:

```http
Cache-Control: public, max-age=300
Vary: Accept-Encoding
```

Gzipped and uncompressed responses can be different representations. `Vary` tells the cache which headers affect the representation. Do not strip `Vary` just to raise the HIT ratio; doing so can cause clients to receive the wrong format.

### 3.6. X-Accel-Expires

The backend can send:

```http
X-Accel-Expires: 60
```

Nginx interprets this as a 60-second cache duration directive. A value of `0` disables caching for that response. This header is useful when the application knows which data can be cached and for how long.

Only trusted backends should control this internal header. Do not allow clients to send a similarly named request header to dictate cache policy.

## 4. Cache Key: Which Responses Are Considered the Same Content?

The cache key determines which requests share a cache entry. If the key fails to distinguish a dimension that alters the response, the cache can return the wrong content. If the key distinguishes too many unnecessary dimensions, the cache fragments and the HIT ratio drops.

### 4.1. Default cache key

Nginx proxy cache defaults to a key equivalent to:

```nginx
proxy_cache_key $scheme$proxy_host$request_uri;
```

The default key includes:

- The request scheme, such as HTTP or HTTPS.
- The upstream host being proxied to.
- The request URI, including the query string.

If two virtual hosts use the same upstream name, yet the backend generates different responses based on Host, the default key may not separate the two hosts as intended. In that case, consider adding `$host`.

### 4.2. Key with explicit hostname

Example:

```nginx
proxy_cache_key "$scheme|$host|$request_uri";
```

This key distinguishes:

- HTTP vs. HTTPS.
- Hostname/virtual host.
- URI and query string.

Using an explicit delimiter makes logs/diagnostics easier to read. The cache key must be stable and must not contain secret data.

### 4.3. Query string as part of the URI

The requests:

```text
/catalog?page=1
/catalog?page=2
```

have different `$request_uri` values and typically create separate cache entries. This is correct if query parameters actually alter the response.

Conversely, if the query only contains tracking parameters that do not affect content, the cache can become fragmented by many nearly identical URLs. You can normalize the key, but only after confirming which parameters do not alter the response and contain no personal data.

Do not arbitrarily strip all query strings from the cache key. `?user_id=42` or `?tenant=acme` can be an authorization/data dimension; omitting it from the key can cause leakage.

### 4.4. Representation dimensions to consider

A response can vary by:

- Host/tenant.
- Scheme or redirect policy.
- Query string.
- `Accept-Language`.
- `Accept-Encoding`.
- API/version header.
- Cookie/session.
- Authorization/role.
- Geo/region or feature flags.
- Client device or user agent.

Not every dimension should be placed in the cache key. For personal data, it is usually safer to bypass/no-store rather than storing tokens/cookies in the key. For public variants, use `Vary` or a controlled key dimension.

### 4.5. Vary and cache key

If the backend returns `Vary: Accept-Language`, Nginx can separate variants by that request header. However, inspect all headers that alter the response and ensure upstream actually emits Vary properly.

If the application varies responses by a custom header without sending Vary, the cache may fail to distinguish them. In that case, fix the backend to emit Vary properly or adjust the key/bypass in Nginx.

### 4.6. Do not put raw tokens into the cache key

Do not configure:

```nginx
proxy_cache_key "$scheme|$host|$request_uri|$http_authorization";
```

Authorization tokens are secrets. Cache keys may be stored in metadata/cache files or appear in logs/diagnostics. Placing tokens in the key also creates many entries, increases storage, and makes token revocation harder.

For requests with Authorization, the safe default policy is usually to bypass cache and not store the response. If a special use case requires per-principal caching, you must use a verified internal identifier, have a clear isolation/retention design, and undergo security review.

## 5. Cookie and Authorization: Two Dimensions That Must Be Controlled

Requests with cookies or Authorization typically indicate a session, user, or permissions. Nginx cannot automatically understand all business meanings of those values. Therefore, if a cache zone is shared across multiple people, establish an explicit policy.

### 5.1. Why relying solely on Set-Cookie is insufficient

By default, Nginx does not cache responses with `Set-Cookie`, but a request carrying a cookie may receive a personalized response without the backend sending Set-Cookie in that response. For example, a session cookie issued earlier.

If Nginx only inspects response headers, it may not realize the response depends on the request cookie. Thus, you need to check the request before reading the cache.

### 5.2. Why using only proxy_cache_bypass is insufficient

`proxy_cache_bypass` prevents a request from fetching a response from the cache when the condition is true. It does not automatically prevent the new response from upstream from being written to the cache.

`proxy_no_cache` prevents storing the received response when the condition is true. It does not automatically prevent a request from reading an existing cache entry.

For sensitive requests, use both:

```nginx
proxy_cache_bypass $skip_auth_cache $skip_cookie_cache;
proxy_no_cache     $skip_auth_cache $skip_cookie_cache;
```

### 5.3. Map to skip requests with Authorization or Cookie

Declare in the HTTP context:

```nginx
http {
    map $http_authorization $skip_auth_cache {
        default 1;
        ""      0;
    }

    map $http_cookie $skip_cookie_cache {
        default 1;
        ""      0;
    }
}
```

Explanation:

- No Authorization header → skip auth variable is 0.
- Any Authorization header present → skip auth variable is 1.
- No Cookie header → skip cookie variable is 0.
- Any Cookie header present → skip cookie variable is 1.

This is a conservative policy: any request with any cookie skips the shared cache. It may lower the HIT ratio, but avoids having to know whether each cookie impacts the response.

### 5.4. Applying the policy in location

```nginx
location /public/ {
    proxy_cache public_cache;

    proxy_cache_bypass $skip_auth_cache $skip_cookie_cache;
    proxy_no_cache     $skip_auth_cache $skip_cookie_cache;

    proxy_pass http://public_backend;
}
```

If a client sends a cookie or Authorization, Nginx calls upstream and does not read from the shared cache; the returned response is also not written to the cache under these conditions.

### 5.5. Private routes should explicitly disable caching

```nginx
location /account/ {
    proxy_cache off;
    proxy_pass http://app_backend;

    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}
```

The backend should also send an appropriate policy, such as:

```http
Cache-Control: private, no-store
```

Disabling caching in Nginx and setting protective response headers at the backend/browser keeps the policy explicit across multiple layers. Do not rely on a single header in case Nginx configuration changes or another cache layer sits in front.

### 5.6. Bypass all cookies or only session cookies?

If you have an inventory of cookies proven not to affect the response, you can consider a finer-grained policy. However, identifying session cookies via complex regexes easily misses new names or case variations.

Only exempt specific cookies when there is a clear contract with the application, thorough testing, and backend owners commit that responses do not depend on the remaining cookies. When unsure, bypass all requests containing Cookie.

## 6. Cache-Control and Policies from the Backend

The backend usually understands business data better than Nginx, so let the backend emit accurate cache headers for each response type.

### 6.1. Public content

Example response for a public catalog:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60, s-maxage=300
ETag: "catalog-v42"
Vary: Accept-Encoding
```

Private/browser caches can use max-age of 60 seconds; shared caches can use s-maxage of 300 seconds under HTTP semantics. Nginx also needs proxy caching configured and must respect the response policy.

### 6.2. Personal content

Example profile response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Vary: Authorization
```

This response should not be stored in a shared proxy cache. The Vary header does not replace authorization and should not be used as the sole measure to separate users.

### 6.3. Do not use proxy_ignore_headers to force caching

The `proxy_ignore_headers` directive can disable processing of certain response headers such as `X-Accel-Expires`, `Expires`, `Cache-Control`, `Set-Cookie`, and `Vary`.

The following example can break cache protections:

```nginx
proxy_ignore_headers Cache-Control Set-Cookie Vary;
```

Do not use this merely to increase the HIT ratio. If the backend sends `Cache-Control: private` or `Set-Cookie`, understand why and fix the cache contract at the source rather than ignoring protections.

### 6.4. X-Accel-Expires and cache control authority

`X-Accel-Expires` is an internal control header for Nginx. Ensure only trusted backends can determine its value. If an untrusted upstream can return arbitrary responses/headers, it could affect freshness or caching behavior.

### 6.5. Client request Cache-Control

Clients may send request directives such as `Cache-Control: no-cache` to request not using a cached response without revalidation under HTTP semantics. Nginx supports rules related to request cache headers; specific behavior should be verified against the running version and configuration.

Do not let clients send an arbitrary header to disable all caching policies system-wide if that could be abused to overload the backend. If force-refresh must be supported, restrict it by endpoint, identity, and rate.

## 7. Basic proxy_cache Configuration

A cache zone must be declared in the HTTP context using `proxy_cache_path`:

```nginx
http {
    proxy_cache_path /var/cache/nginx/public
        levels=1:2
        keys_zone=public_cache:100m
        max_size=5g
        inactive=60m
        use_temp_path=off;

    upstream public_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 80;
        server_name www.example.test;

        location /public/ {
            proxy_cache public_cache;
            proxy_cache_key "$scheme|$host|$request_uri";

            proxy_cache_methods GET HEAD;
            proxy_cache_valid 200 301 302 5m;
            proxy_cache_min_uses 1;

            proxy_pass http://public_backend;
        }
    }
}
```

### 7.1. proxy_cache_path

| Parameter | Meaning |
|---|---|
| Path | Directory storing cache files on disk |
| `levels=1:2` | Organizes cache files into hash-based subdirectory levels |
| `keys_zone=public_cache:100m` | Shared memory zone holding cache keys and metadata |
| `max_size=5g` | Target limit for cache size on disk |
| `inactive=60m` | Entries unaccessed for this duration can be evicted |
| `use_temp_path=off` | Uses the cache path directly for temp files per cache mechanics |

`inactive` is not a freshness lifetime. A response can expire after 5 minutes while its file remains on disk; or an entry not yet expired in freshness can be evicted if unaccessed during the inactive interval. The cache manager cleans up according to policy and background activity.

`max_size` is a size management limit, and should not be viewed as a hard synchronous quota at every instant. The Nginx cache manager may take time to delete entries to bring the cache down to the limit.

### 7.2. keys_zone

`keys_zone` creates a shared memory zone so workers share cache metadata. Response bodies reside on the cache filesystem; shared memory does not hold all bodies.

The zone name must be referenced consistently:

```nginx
proxy_cache_path /var/cache/nginx/public keys_zone=public_cache:100m;
proxy_cache public_cache;
```

Do not reference an undeclared zone or declare path/zone in the wrong context.

### 7.3. Cache directory permissions

Nginx workers need read/write permissions to the cache path as the worker user. If the directory does not exist or permissions are wrong, caching may fail and the error log will record filesystem errors.

Do not use chmod 777 as a workaround. Create the directory and set owner/group properly for the service account, and restrict cache access because files may contain sensitive response data if policies are misconfigured.

### 7.4. proxy_cache

`proxy_cache public_cache;` enables the cache zone for the location. It can be placed in http/server/location per directive scope and inheritance rules.

Do not enable caching server-wide and assume every route is public. Start with locations confirmed to contain public content, then expand according to explicit policy.

### 7.5. proxy_cache_valid

`proxy_cache_valid` sets cache duration by status code if the response does not provide higher-precedence freshness directives.

```nginx
proxy_cache_valid 200 301 302 10m;
proxy_cache_valid 404 30s;
```

For example, a short-lived 404 can avoid calling the backend repeatedly for a missing file. However, if a file was just deployed, users may continue receiving 404 for 30 seconds. Only cache errors when that impact is acceptable.

### 7.6. proxy_cache_min_uses

```nginx
proxy_cache_min_uses 2;
```

A cache key must be requested at least twice within the relevant freshness/inactive tracking window before the response is stored. This can reduce cache entries for rarely accessed URLs, at the cost of extra backend calls before the cache is populated.

## 8. Cache Keys and How to Avoid Cache Leakage

A good cache key separates differing responses and groups equivalent requests. List all inputs that cause the backend to produce differing responses before choosing a key.

### 8.1. Same URI but different virtual host

Suppose two hosts proxy to the same upstream group:

- `shop-a.example.test/products` returns tenant A's catalog.
- `shop-b.example.test/products` returns tenant B's catalog.

If the cache key only uses scheme, upstream name, and URI, the two hosts can collide on the same entry because they share the upstream group and path. Add `$host` to separate them:

```nginx
proxy_cache_key "$scheme|$host|$request_uri";
```

### 8.2. Same host but different tenant header

If the backend identifies the tenant via an `X-Tenant-ID` header, Host may not be enough. However, do not blindly put an arbitrary client header directly into the key and treat it as an authenticated tenant.

Better:

1. Authenticate the tenant at a trusted layer.
2. If content is genuinely public per tenant, create a verified tenant variable.
3. Include that variable in the cache key.
4. If the response contains private data, bypass caching rather than using a per-tenant shared cache without clear requirements and security review.

### 8.3. Cookie and Authorization are not safe default cache keys

Do not use a shared cache key for session-dependent responses. Putting entire cookies/tokens into the key can store secrets in cache metadata and sharply increase cache cardinality.

Conservative policy:

```nginx
proxy_cache_bypass $skip_auth_cache $skip_cookie_cache;
proxy_no_cache     $skip_auth_cache $skip_cookie_cache;
```

### 8.4. Vary and representation

If the response varies by `Accept-Language` or `Accept-Encoding`, the backend should send the corresponding `Vary` header. If the backend omits it, the cache may return the wrong language or encoding.

Example:

```http
Vary: Accept-Language, Accept-Encoding
```

Do not mechanically add Vary if the backend does not actually create variants for that header; unnecessary Vary fragments the cache.

### 8.5. Cache poisoning

Cache poisoning occurs when a request causes the cache to store a response containing data influenced by an input that is omitted from the cache key or uncontrolled.

Risk examples:

- Backend builds absolute URLs from `X-Forwarded-Host` while the cache key does not distinguish that header.
- Response depends on `Accept-Language` but lacks Vary.
- A query parameter alters content but is stripped from the key.
- Unvalidated Host header used by the backend to generate redirects or links.
- A request sends a special header causing the backend to return an abnormal response, which is then reused for other clients.

Reduce risk by normalizing Host, trusting proxy headers properly, identifying all variants, using allowlists, and bypassing cache for untrusted requests.

## 9. Personal Data and Shared Cache Risks

### 9.1. Data leakage scenario

Suppose:

1. User A logs in and calls `GET /account/profile`.
2. Backend returns A's name, email, and profile details.
3. Nginx caches the response under a key containing only host and URI.
4. User B calls the same URI.
5. The cache returns A's stored response.

This is cross-user data leakage. No backend compromise is needed; only misconfigured cache policy and key.

### 9.2. Common sources of personalization

- Session cookie.
- Authorization bearer token.
- Client certificate identity.
- Tenant/customer ID.
- Role/permission.
- Subscription plan.
- Locale or region.
- Per-user feature flag.
- A/B experiment assignment.
- IP-based personalization.
- Query parameter containing user/account ID.

Ask the backend owner: "Does the response change based on identity or permissions?" If yes, do not put it in a shared cache keyed solely by URI.

### 9.3. Private cache and no-store

For profile, account, payment, order history, or token responses, you can use:

```nginx
location /account/ {
    proxy_cache off;
    proxy_pass http://app_backend;
}
```

And have the backend return:

```http
Cache-Control: private, no-store
```

`proxy_cache off` prevents Nginx from using a cache zone in that location. The response header helps browsers and other shared caches understand the policy. These two layers complement each other.

### 9.4. Do not cache a response merely because the method is GET

GET is commonly used for reads and is cacheable under HTTP semantics, but GET does not mean the response is public. `GET /account` is still private data. You must examine auth, response headers, and business logic.

### 9.5. Do not cache POST out of habit

POST usually carries a body and can trigger state changes. If you add POST to `proxy_cache_methods` without the key covering all body inputs, different requests can share the wrong cache entry. Avoid caching POST unless the API is explicitly designed for caching and semantics are verified.

### 9.6. Sensitive data in query strings

Do not place bearer tokens, session IDs, or personal data in URL query strings whenever avoidable. Query strings can appear in cache keys, access logs, browser history, monitoring, and referrers. If a query contains secrets, treat it as sensitive data and bypass caching; better yet, redesign the API to use safer headers/body.

### 9.7. Stale data after logout or permission change

A user who just logged out, had permissions revoked, or switched tenants could still receive an old response if a cache entry is reused. For authorization-dependent data, a short TTL is not sufficient protection. Bypass/no-store and backend authorization checks on every request are required.

## 10. Cache-Control and Set-Cookie in Responses

### 10.1. Set-Cookie

By default, Nginx does not cache responses containing `Set-Cookie`. This prevents storing certain responses that initialize sessions or modify cookies.

However, do not rely on Set-Cookie to identify every personalized response. A response can depend on a request cookie without emitting Set-Cookie. Use a request bypass policy and appropriate response Cache-Control.

### 10.2. Vary: *

Responses with `Vary: *` are not cached under proxy cache rules. This signals that the backend does not want the response reused across a normal set of request headers.

Do not strip `Vary` to force caching. If a response has specific Vary headers, Nginx must retain the ability to distinguish representations by the corresponding request headers.

### 10.3. Cache-Control private/no-store

For personal responses:

```http
Cache-Control: private, no-store
Set-Cookie: session=...
```

This is an explicit policy not to store the response in a shared cache. If Nginx is configured to ignore these headers, the policy can be broken.

### 10.4. X-Accel-Expires: 0

The backend can send `X-Accel-Expires: 0` to instruct Nginx not to cache that response. This mechanism is useful when the application can decide cacheability based on business data.

### 10.5. proxy_hide_header is not the same as proxy_ignore_headers

- `proxy_hide_header` controls which response headers Nginx omits from sending to the client.
- `proxy_ignore_headers` controls whether Nginx skips processing certain response headers for features like caching or redirects.

Hiding `Set-Cookie` from the client does not remove its effect from cache processing. Conversely, ignoring cache-control headers alters response storage behavior. Do not use these two directives interchangeably.

## 11. Revalidation and Serving Stale Responses

A cache does not necessarily have to re-download the entire response upon expiration. HTTP conditional requests allow Nginx to ask the backend whether the representation has changed.

### 11.1. ETag and Last-Modified

The backend can return:

```http
ETag: "catalog-v42"
Last-Modified: Tue, 01 Dec 2026 10:00:00 GMT
Cache-Control: public, max-age=60
```

After the cache entry expires, Nginx can send conditional requests using `If-None-Match` or `If-Modified-Since` if revalidation is enabled:

```nginx
proxy_cache_revalidate on;
```

If the backend returns 304 Not Modified, Nginx can continue using the stored cached body and update freshness based on the new response. If the backend returns new content, the cache is updated.

### 11.2. proxy_cache_lock and thundering herd

When a cache entry expires, multiple concurrent requests can call upstream simultaneously for the same content. This spike in load is called a thundering herd.

```nginx
proxy_cache_lock on;
proxy_cache_lock_timeout 5s;
proxy_cache_lock_age 10s;
```

Cache lock limits how many simultaneous requests go upstream to populate a new cache entry. Other requests wait for the entry to be created; when timeout/age limits are reached, behavior depends on the directives and requests may proceed upstream. Measure latency and upstream load when tuning.

### 11.3. Serving stale when the backend errors

```nginx
proxy_cache_use_stale error timeout updating
    http_500 http_502 http_503 http_504;
```

This configuration allows Nginx to serve a stale response in the listed scenarios. This is an option for public content that can tolerate brief staleness, such as landing pages or catalogs.

Do not use stale serving for profiles, custom pricing, account balances, access permissions, or transaction state. A stale response can be business-incorrect and cause severe consequences.

### 11.4. Background update

```nginx
proxy_cache_background_update on;
proxy_cache_use_stale updating;
```

When configured alongside an appropriate stale policy, Nginx can serve a stale response while a background subrequest updates the cache entry. The backend still needs enough capacity for refreshes, and update errors must be monitored.

### 11.5. Stale is not cache invalidation

Stale serving allows using an old response conditionally; it does not delete data or guarantee every cache entry is immediately updated when business data changes.

If data requires immediate invalidation, design versioned URLs, appropriate TTLs, a supported purge mechanism, or an application-layer cache with explicit invalidation.

## 12. Invalidation, Versioning, and Cache Operations

### 12.1. Versioned assets

For static assets, content-hashed filenames are a simple invalidation strategy:

```text
/app.7c21a9.js
/app.4d19ef.js
```

When content changes, the build produces a new URL. The old URL can continue caching long-term without causing users to receive the wrong new copy.

### 12.2. TTL for frequently updated content

Catalogs, news, or public data that change frequently can use shorter TTLs combined with revalidation. TTLs should be based on freshness SLAs and update frequency.

### 12.3. Cache purging

Do not assume all Nginx OSS builds have a built-in cache purge directive. Purge capabilities depend on edition/module/package; some solutions use separate modules or cache-management APIs/controllers.

Before deploying purge, verify the module is actually present in the binary and restrict purge permissions. An open purge endpoint can be abused to continuously clear the cache or overload the backend.

### 12.4. Cache manager and inactive

The cache manager manages disk space and evicts entries per policy. `inactive` measures how long an entry goes unaccessed, not how long a response stays fresh. Do not use inactive as a content TTL.

### 12.5. Disk capacity and access permissions

Cache files can contain response bodies, including unintended data if policies are wrong. Therefore:

- Use separate cache directories per purpose/data group.
- Restrict which users/groups can read the cache.
- Monitor disk space and inodes.
- Establish retention and cleanup policies.
- Avoid backing up caches that may contain sensitive responses like application data.
- Consider encryption at rest per system requirements.
- Do not place the cache directory inside the web root.

## 13. Logging and Measuring Cache Effectiveness

The `$upstream_cache_status` variable indicates the cache status of a request.

You can log:

```nginx
http {
    log_format cache_trace
        'time="$time_iso8601" '
        'client=$remote_addr '
        'host="$host" '
        'request="$request" '
        'status=$status '
        'cache="$upstream_cache_status" '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'request_time=$request_time '
        'upstream_time="$upstream_response_time"';

    access_log /var/log/nginx/cache-access.log cache_trace;
}
```

### 13.1. Exposing cache status in responses

In test environments, you can add:

```nginx
add_header X-Cache-Status $upstream_cache_status always;
```

This header helps curl/browser devtools observe HIT/MISS/BYPASS. Consider omitting internal details in production if unnecessary; enable only in staging or internal monitoring.

### 13.2. Common statuses

| Status | General Meaning |
|---|---|
| `MISS` | No matching entry found; called upstream |
| `HIT` | Served response from cache |
| `BYPASS` | Request configured to skip cache lookup |
| `EXPIRED` | Old entry expired; needed fetch/revalidation |
| `STALE` | Served old entry per stale policy |
| `UPDATING` | Served entry while cache update is in progress |
| `REVALIDATED` | Entry revalidated |
| `-` | No cache status applicable or cache not used |

Exact values can vary by scenario and version. Inspect error logs, upstream logs, and configs together.

### 13.3. Measuring cache hit ratio properly

Hit ratio can be calculated from HIT requests divided by total cache-eligible requests over a time window. Do not lump BYPASS/private/API requests into the denominator and conclude the cache is ineffective.

Also monitor:

- How much upstream request volume decreased.
- p50/p95/p99 response times.
- Cache disk usage and eviction.
- MISS/EXPIRED/REVALIDATED ratios.
- BYPASS ratio by route/reason.
- Cache storage/permission errors.
- Stale responses and backend error rates.
- Response correctness per tenant/user.

A high hit ratio is not the sole goal. Response correctness and data safety matter more.

### 13.4. Do not log tokens or cookies to debug caching

Cache keys, request URIs, and headers can contain sensitive data. Do not add Authorization, session cookies, or request bodies to logs just to troubleshoot cache hits. Use request IDs, routes, cache status, host, upstream, and sanitized metadata.

## 14. Reference Configuration: Cache Public, Bypass Private

The following example illustrates a configuration with a clear boundary between public content and private account routes.

```nginx
http {
    proxy_cache_path /var/cache/nginx/public
        levels=1:2
        keys_zone=public_cache:100m
        max_size=5g
        inactive=60m
        use_temp_path=off;

    map $http_authorization $skip_auth_cache {
        default 1;
        ""      0;
    }

    map $http_cookie $skip_cookie_cache {
        default 1;
        ""      0;
    }

    upstream public_backend {
        server 10.20.0.11:8080;
        server 10.20.0.12:8080;
    }

    upstream app_backend {
        server 10.20.1.11:8080;
        server 10.20.1.12:8080;
    }

    server {
        listen 443 ssl;
        http2 on;
        server_name www.example.test;

        ssl_certificate /etc/nginx/tls/www/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/www/privkey.pem;

        location /public/ {
            proxy_cache public_cache;
            proxy_cache_key "$scheme|$host|$request_uri";

            proxy_cache_methods GET HEAD;
            proxy_cache_valid 200 301 302 5m;
            proxy_cache_min_uses 1;
            proxy_cache_lock on;
            proxy_cache_revalidate on;

            proxy_cache_bypass $skip_auth_cache $skip_cookie_cache;
            proxy_no_cache     $skip_auth_cache $skip_cookie_cache;

            proxy_set_header Host $host;
            proxy_pass http://public_backend;

            add_header X-Cache-Status $upstream_cache_status always;
        }

        location /account/ {
            proxy_cache off;

            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_pass http://app_backend;

            add_header Cache-Control "private, no-store" always;
        }
    }
}
```

### 14.1. Why does the public location still bypass Cookie/Authorization?

A URL under `/public/` might be called by a logged-in client. The backend might alter the response based on session even though the route is named public. Bypassing requests with Cookie/Authorization is a conservative measure so shared cache is not used for responses not yet proven public.

If a public endpoint genuinely does not depend on cookies/tokens, a finer-grained policy can be designed after testing. Do not remove bypass simply because the path contains the word public.

### 14.2. Why do private routes explicitly turn off caching?

`/account/` is treated as per-user data. `proxy_cache off` prevents Nginx from using shared cache at this location; the `private, no-store` response header informs other caches not to share/store the data.

### 14.3. Note on using add_header

`add_header` has specific inheritance rules. If server/location already declares add_header at another level, check the entire header policy after adding configurations. The diagnostic header `X-Cache-Status` does not replace the backend's Cache-Control policy.

### 14.4. Do not cache server-wide without classifying routes

A broad cache location such as `location /` can cover account routes, APIs, callbacks, private files, and newly added endpoints in the future. Starting with an allowlist of public routes is easier to review. When the application adds a new route, it will not automatically enter the cache.

## 15. Lab: Testing Public Cache and Private Bypass

This lab builds a static backend and an Nginx reverse proxy. Nginx caches public routes, bypasses requests with cookies/Authorization, and disables caching for private routes.

**Objectives:**

- First request to a public file gets status MISS.
- Repeated request with the same key gets status HIT.
- Public request with Cookie or Authorization gets status BYPASS and does not write the response to cache.
- Private route returns Cache-Control private/no-store and does not use cache.
- Different query strings generate different cache keys.
- Observe cache status and backend access log.

**Requirements:** A test Linux environment with Nginx supporting proxy cache, Python 3, and curl. The lab uses loopback, frontend port 18080, backend port 19000, and dedicated directories under /tmp. Do not use production Nginx cache paths, PIDs, or ports.

### 15.1. Create backend content

```bash
mkdir -p /tmp/nginx-cache-lab/backend/public
mkdir -p /tmp/nginx-cache-lab/backend/private
mkdir -p /tmp/nginx-cache-lab/cache
mkdir -p /tmp/nginx-cache-lab/logs
```

Create the public file:

```bash
cat > /tmp/nginx-cache-lab/backend/public/hello.txt <<'EOF'
Public catalog response v1
EOF
```

Create the private file:

```bash
cat > /tmp/nginx-cache-lab/backend/private/profile.txt <<'EOF'
Private profile placeholder for lab
EOF
```

The private file is just dummy data to test non-cached routes. Do not use real personal information in the lab.

### 15.2. Start the static backend

In a separate terminal:

```bash
python3 -m http.server 19000 \
  --bind 127.0.0.1 \
  --directory /tmp/nginx-cache-lab/backend
```

The backend serves files and logs every request. If Python 3 is unavailable, use an equivalent test static HTTP server; keep the port/path consistent or adjust the config synchronously.

### 15.3. Lab Nginx configuration

Save `/tmp/nginx-cache-lab/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-cache-lab/nginx.pid;
error_log /tmp/nginx-cache-lab/logs/error.log notice;

events {
    worker_connections 512;
}

http {
    proxy_cache_path /tmp/nginx-cache-lab/cache
        levels=1:2
        keys_zone=lab_public:10m
        max_size=100m
        inactive=10m
        use_temp_path=off;

    map $http_authorization $skip_auth_cache {
        default 1;
        ""      0;
    }

    map $http_cookie $skip_cookie_cache {
        default 1;
        ""      0;
    }

    log_format cache_lab
        'request="$request" '
        'host="$host" '
        'cache="$upstream_cache_status" '
        'status=$status '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status"';

    access_log /tmp/nginx-cache-lab/logs/access.log cache_lab;

    upstream static_backend {
        server 127.0.0.1:19000;
    }

    server {
        listen 127.0.0.1:18080;
        server_name cache-lab.local;

        location /public/ {
            proxy_cache lab_public;
            proxy_cache_key "$scheme|$host|$request_uri";
            proxy_cache_methods GET HEAD;
            proxy_cache_valid 200 30s;
            proxy_cache_lock on;

            proxy_cache_bypass $skip_auth_cache $skip_cookie_cache;
            proxy_no_cache     $skip_auth_cache $skip_cookie_cache;

            proxy_pass http://static_backend;

            add_header X-Cache-Status $upstream_cache_status always;
        }

        location /private/ {
            proxy_cache off;
            proxy_pass http://static_backend;

            add_header Cache-Control "private, no-store" always;
        }
    }
}
```

The lab does not need TLS to test proxy cache semantics. Production should use HTTPS at the frontend and consider TLS to upstream depending on the network model.

### 15.4. Validate and start Nginx

```bash
nginx -t \
  -c /tmp/nginx-cache-lab/nginx.conf \
  -p /tmp/nginx-cache-lab/
```

If the config is valid and the port is free:

```bash
nginx \
  -c /tmp/nginx-cache-lab/nginx.conf \
  -p /tmp/nginx-cache-lab/
```

`nginx -t` only tests the configuration; it does not start the instance. Use the exact `-c` and `-p` flags when starting/reloading/stopping so production Nginx is not affected.

### 15.5. First public request: MISS

```bash
curl -i http://127.0.0.1:18080/public/hello.txt
```

Expected result:

- HTTP 200.
- Header `X-Cache-Status: MISS`.
- Body `Public catalog response v1`.
- Backend receives one request.

### 15.6. Repeated request: HIT

Send the same URL again:

```bash
curl -i http://127.0.0.1:18080/public/hello.txt
```

Expected result is `X-Cache-Status: HIT`. The backend does not need to reprocess the request while the entry remains fresh.

### 15.7. Cookie: BYPASS

```bash
curl -i \
  -H 'Cookie: session=lab-user' \
  http://127.0.0.1:18080/public/hello.txt
```

Expected result is `BYPASS`. Nginx does not use shared cache for requests with cookies, and `proxy_no_cache` prevents this request's response from being stored.

Send a request without cookies again. It can still receive the previously created public cache entry; the cookie request neither used the entry nor overwrote the shared entry.

### 15.8. Authorization: BYPASS

```bash
curl -i \
  -H 'Authorization: Bearer lab-token' \
  http://127.0.0.1:18080/public/hello.txt
```

Expected result is `BYPASS`. The dummy token is only for testing the condition; do not use real tokens in lab commands/logs.

### 15.9. Private route: no caching

```bash
curl -i http://127.0.0.1:18080/private/profile.txt
```

Expected result:

- Body from backend.
- Header `Cache-Control: private, no-store`.
- No HIT status for the private route because of `proxy_cache off`.

Send the request multiple times and observe backend logs; every request still reaches the backend.

### 15.10. Query string creates different keys

```bash
curl -i 'http://127.0.0.1:18080/public/hello.txt?edition=one'
curl -i 'http://127.0.0.1:18080/public/hello.txt?edition=two'
curl -i 'http://127.0.0.1:18080/public/hello.txt?edition=one'
```

With a cache key containing `$request_uri`, two query strings create two separate entries. The third call with `edition=one` can be a HIT if the entry is still fresh.

In the lab, the static server ignores query strings, so bodies may look identical even though keys differ. This illustrates cache keys; in a real application, only retain the query dimension if it reflects response semantics.

### 15.11. Cache expiration

The lab cache TTL is 30 seconds. After waiting longer than 30 seconds, call again:

```bash
curl -i http://127.0.0.1:18080/public/hello.txt
```

Nginx needs to fetch a new response or revalidate depending on headers/config. Status may be EXPIRED/MISS depending on the situation.

### 15.12. Read logs

```bash
tail -n 30 /tmp/nginx-cache-lab/logs/access.log
```

Compare:

- First request without cookie: MISS.
- Repeated request: HIT.
- Request with Cookie: BYPASS.
- Request with Authorization: BYPASS.
- Private route: no cache used.
- Different query: different entry.

Backend logs from the Python server confirm which requests actually reached upstream. Do not rely solely on the cache status header when needing to prove backend load dropped.

### 15.13. Clean up the lab

Stop the exact Nginx instance:

```bash
nginx -s quit \
  -c /tmp/nginx-cache-lab/nginx.conf \
  -p /tmp/nginx-cache-lab/
```

Terminate the static backend process in the lab terminal. Confirm both processes have stopped before cleaning up cache/files. Do not use the default stop command to stop production Nginx.

## 16. Common Cache Configuration Mistakes

| Symptom | Possible Cause | Troubleshooting Direction |
|---|---|---|
| Always MISS | Cache zone not enabled, key varies, TTL is 0, non-cacheable response | `$upstream_cache_status`, Cache-Control, key, status |
| Always BYPASS | Bypass map always non-zero or request has Cookie/Authorization | Log skip conditions, check headers |
| Private request gets HIT | Private location inherits cache or bypass policy missing | `proxy_cache off`, bypass/no_cache, effective config |
| User A sees User B's data | Cache key lacks identity/tenant dimension or personal response cached | Disable route cache, check Cookie/Auth/Vary |
| Host A receives Host B's content | Key lacks $host while upstream response depends on Host | `proxy_cache_key` and virtual hosts |
| Wrong language | Backend omits Vary or key lacks dimension | `Vary: Accept-Language`, backend behavior |
| Response stale longer than expected | TTL/Cache-Control, stale policy, or inactive misunderstood | `proxy_cache_valid`, response headers, stale directives |
| Cache-Control no-store still cached | `proxy_ignore_headers` disables policy or another cache sits in front | Check ignore headers and all cache layers |
| Set-Cookie response cached | Set-Cookie ignored or another cache layer does not respect it | `proxy_ignore_headers`, cache status, response headers |
| Backend still receives every request | Request BYPASS, non-cacheable response, or differing keys | Backend logs, query, Vary, status, TTL |
| Disk cache grows too fast | High key cardinality, long TTL/inactive, or many variants | Cache path, query, host, metrics |
| Disk full | max_size/manager, quota, or cache path storage | Disk usage, cache manager, logs |
| Cache lock does not reduce load | Lock timeout/age or request keys differ | `proxy_cache_lock_timeout`, key, concurrency |
| Stale response not used | Stale conditions not configured or no entry exists | `proxy_cache_use_stale` and cache state |
| Purge does not work | Module/edition unsupported or wrong endpoint | Check build/module and purge permissions |
| Nginx fails to write cache files | Permission, directory, or filesystem issue | Error log, worker user, mount |
| 404 persists after deploy | 404 cached per policy | 404 TTL, invalidation/versioned URL |
| Cache HIT even though backend just changed | Entry still fresh or invalidation not run | TTL, ETag, revalidation, versioning |

### 16.1. Always inspect both request and response

Cacheability does not live in a single directive. Check:

1. Request method and request headers.
2. Computed cache key.
3. Bypass conditions.
4. Upstream response status.
5. Cache-Control, Expires, X-Accel-Expires, Set-Cookie, and Vary.
6. proxy_cache_valid and other cache directives.
7. Cache zone/path and disk status.
8. Cache status, upstream logs, and actual response.

### 16.2. Use nginx -T carefully

`nginx -T` shows the configuration after includes, especially since cache directives can be declared across multiple contexts. Output may contain internal paths, hostnames, credentials, or secrets. Share only within trusted scopes and redact sensitive information.

## 17. Practice Exercises with Answers

### Exercise 1. Public or private?

`GET /products/42` returns the same public description for everyone. Can it be cached?

**Answer:** Yes, if the response does not depend on cookies/auth/tenant or other unkeyed dimensions, the backend permits caching, and the TTL is appropriate.

### Exercise 2. Profile endpoint

`GET /account/profile` returns information based on a session cookie. Should shared proxy caching be enabled?

**Answer:** No. Disable caching or bypass both lookup and storage; the backend should return `Cache-Control: private, no-store`.

### Exercise 3. How does proxy_cache_bypass differ from proxy_no_cache?

**Answer:** `proxy_cache_bypass` prevents a request from reading a response from cache when the condition is true. `proxy_no_cache` prevents a new response from being stored. Sensitive requests require both.

### Exercise 4. Cookie in request but no Set-Cookie in response

The backend receives a session cookie and returns a profile without emitting Set-Cookie. Could Nginx cache it?

**Answer:** There is a risk if the request policy does not bypass. The absence of Set-Cookie in the response does not prove the content is public. You must check the request Cookie and disable both lookup and storage.

### Exercise 5. Authorization header

An endpoint accepts an Authorization Bearer token but shares the same URI across all users. Should it be cached by default?

**Answer:** No. The token can change permissions or data. A conservative policy is to bypass and not store responses; only design per-principal caching after a dedicated review with verified principals.

### Exercise 6. Cache key missing Host

Two virtual hosts share an upstream name and URI but return different tenant content. What risk does the default key carry?

**Answer:** Both hosts may share a cache entry if the remaining key components match. Add $host or separate cache zones/routes appropriately; private data should still be bypassed.

### Exercise 7. Query string

`/catalog?page=1` and `/catalog?page=2` produce different responses. Should query strings be dropped from the key?

**Answer:** No, unless parameters have been accurately canonicalized and proven not to affect the response. If page is dropped, the cache can return the wrong page.

### Exercise 8. Vary

The backend returns responses based on Accept-Language without sending Vary. What is the risk?

**Answer:** The cache can share representations across languages. Fix the backend to send `Vary: Accept-Language` or design an appropriate key/bypass.

### Exercise 9. Cache-Control no-store

The backend returns `Cache-Control: no-store`. Should `proxy_ignore_headers Cache-Control` be used to force storage?

**Answer:** No. No-store is a directive prohibiting storage. Ignoring it can leak data or violate the caching contract.

### Exercise 10. no-cache and no-store

How do the two directives differ?

**Answer:** Under HTTP semantics, no-cache allows storage but requires revalidation before reuse; no-store forbids storage. Verify how your Nginx version handles response directives and do not disable protections.

### Exercise 11. Set-Cookie

How does Nginx handle responses with Set-Cookie by default?

**Answer:** Responses with Set-Cookie are not cached by default. However, you still need to bypass requests with session cookies because personalized responses may not emit Set-Cookie.

### Exercise 12. Vary: *

A response has `Vary: *`. Should Vary be removed to allow caching?

**Answer:** No. Vary * indicates the response cannot be reused based on a normal set of request headers; ignoring it can serve the wrong representation.

### Exercise 13. Cache hit ratio

A system achieves 95% HIT, but user profiles are mistakenly cached. Is the caching considered successful?

**Answer:** No. Correctness and safety matter more than hit ratio. Stop caching sensitive routes, clear invalid cache entries, and review keys/policies.

### Exercise 14. Cache lock

Many concurrent requests simultaneously need an object that just expired. Which directive helps limit multiple requests going upstream to populate the cache?

**Answer:** `proxy_cache_lock on` with appropriate timeout/age. Check latency and backend load.

### Exercise 15. Revalidation

The backend provides an ETag and the response has expired. Which directive allows Nginx to use conditional requests to validate the entry?

**Answer:** `proxy_cache_revalidate on`. Nginx can use If-None-Match/If-Modified-Since and receive 304 when content has not changed.

### Exercise 16. Stale on backend error

Should stale serving be enabled on an account balance endpoint to avoid 502 errors?

**Answer:** No. Balances are sensitive data where freshness is critical. Serving stale can lead users to make wrong decisions. Stale is better suited for public content tolerant of staleness.

### Exercise 17. Inactive and freshness

Does `inactive=60m` mean a response is cached for exactly 60 minutes?

**Answer:** No. Inactive is the unaccessed duration before an entry may be evicted. Freshness is determined by response headers or `proxy_cache_valid`.

### Exercise 18. Versioned asset

File `app.a1b2.js` changes to `app.c3d4.js` after a build. Why can a long TTL be used?

**Answer:** The new URL represents new content. Clients/caches using the old URL do not confuse it with the new version; file hashes achieve invalidation through URL versioning.

### Exercise 19. Cache-Control and X-Accel-Expires

The backend sends `X-Accel-Expires: 0`, yet Nginx still caches. What needs checking?

**Answer:** Check `proxy_ignore_headers`, cache zone/location, cache status, and other cache layers. Ensure Nginx is not configured to ignore internal headers.

### Exercise 20. Private route and cache inheritance

A `/account/` location sits inside a server that has caching enabled at a parent level. What should be done?

**Answer:** Explicitly set `proxy_cache off` for the private location, ensure no other proxy_cache config is re-enabled at an applicable level, and have the backend return private/no-store.

## 18. Cache Decision Checklist

### Content and Access Control

- [ ] Determined whether the response contains personal, financial, session, or secret data.
- [ ] Determined whether the response varies by user, tenant, role, token, cookie, or client identity.
- [ ] Confirmed with the application owner that content can be shared across clients with the same key.
- [ ] Private/account/payment/order endpoints are not inside a public cache zone.
- [ ] Requests with Cookie/Authorization are bypassed and not stored, unless covered by a reviewed policy.

### HTTP Cache Semantics

- [ ] Cacheable methods are restricted, defaulting to GET/HEAD per policy.
- [ ] Statuses are explicitly configured with proxy_cache_valid when needed.
- [ ] Backend sends appropriate Cache-Control/Expires/X-Accel-Expires.
- [ ] Set-Cookie and Vary are handled properly.
- [ ] No-store/private are not disabled via proxy_ignore_headers.
- [ ] No-cache is understood under revalidation semantics.
- [ ] POST or business errors are not cached without explicit design.

### Cache Keys and Variants

- [ ] Cache key includes scheme, host, URI/query, and all necessary public dimensions.
- [ ] Multi-tenant routing is separated via key/zone or bypass.
- [ ] Vary accurately reflects request headers that alter the response.
- [ ] Raw tokens/cookies are not placed into the cache key.
- [ ] Query parameters affecting responses or permissions are not stripped.
- [ ] Host and forwarded headers are normalized from trusted sources.

### Storage and Operations

- [ ] Cache path, keys_zone, max_size, and inactive are sized for capacity.
- [ ] Workers have the minimum required filesystem permissions.
- [ ] Plans exist for TTL, revalidation, and invalidation/versioning.
- [ ] Cache lock/stale/background update are used intentionally.
- [ ] Stale applies only to content tolerant of staleness.
- [ ] Cache directory is outside the web root and protected.
- [ ] Disk, inodes, eviction, and cache errors are monitored.

### Testing and Monitoring

- [ ] Tested MISS then HIT for a public object.
- [ ] Tested that Cookie/Authorization results in BYPASS and no storage.
- [ ] Tested that private routes do not use shared cache.
- [ ] Tested that Host/query/Vary generate proper variants.
- [ ] Verified actual response headers and status codes.
- [ ] Access logs include cache status, upstream, and required latency fields.
- [ ] Cross-checked backend logs to confirm reduced request volume.
- [ ] Tested stale/revalidation and backend unavailability if those features are used.
- [ ] Ran `nginx -t` and checked the right instance after changes.

## 19. Summary

Shared proxy caching is only suitable when responses can be safely shared across all requests using the same cache key. You must evaluate method, status, freshness, response headers, request identity, and all representation variants. Stable public content is typically suitable; profiles, orders, payments, accounts, and session-dependent responses need caching bypassed or disabled.

The cache key is the boundary separating responses. Missing host, tenant, query, or Vary dimensions can cause one client to receive another client's content. For requests with Cookie/Authorization, use both `proxy_cache_bypass` and `proxy_no_cache` to block both reading from and writing to the shared cache. Keep backend `Cache-Control`, `Set-Cookie`, and `Vary` protections intact; do not disable them just to increase the HIT ratio.

`proxy_cache_lock`, revalidation, and stale serving can reduce backend load, but stale is suitable only for public content tolerant of staleness. Monitor cache status, upstream traffic, disk usage, and response correctness. **A good cache must both reduce duplicate work and uphold data boundaries across users and tenants.**

## References

- [NGINX — ngx_http_proxy_module: proxy_cache](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache)
- [NGINX — ngx_http_proxy_module: proxy_cache_path](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_path)
- [NGINX — ngx_http_proxy_module: proxy_cache_key](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_key)
- [NGINX — ngx_http_proxy_module: proxy_cache_bypass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_bypass)
- [NGINX — ngx_http_proxy_module: proxy_no_cache](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_no_cache)
- [NGINX — ngx_http_proxy_module: proxy_cache_revalidate](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_revalidate)
- [NGINX — ngx_http_proxy_module: proxy_cache_use_stale](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_use_stale)
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
