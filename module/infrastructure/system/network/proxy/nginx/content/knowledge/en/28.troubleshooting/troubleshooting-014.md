# Wrong, Stale, or Cross-User Leaked Cached Content

## 1. Objectives and Scope

Nginx proxy caching reduces requests forwarded to backends, shortens response times, and absorbs traffic spikes. However, misconfigured caching can cause users to see stale content, miss updates, receive content meant for another hostname, or—far worse—see private data belonging to another user.

In the **NETWORK_PROXY_NGINX** module, this lesson focuses on diagnosing and fixing wrong, stale, or cross-user leaked cache content. Key areas include cache keys, URIs/query strings, `Host`, cookies, `Authorization`, `Cache-Control`, `Set-Cookie`, `Vary`, TTLs, stale responses, revalidation, bypass, and invalidation.

After this lesson, learners will be able to:

- Distinguish cache miss, hit, bypass, expired, stale, and revalidated states.
- Find causes of caches returning wrong representations or sharing data across hostnames/tenants.
- Choose cache keys reflecting all factors that alter content.
- Protect private responses via cache bypass and cache write prevention.
- Understand how Nginx interprets cache headers from backends.
- Design suitable TTLs, stale serving, revalidation, and cache locks.
- Test caching with logs, `curl`, and reproducible requests.
- Build a procedure to fix, refresh, and verify caches without spiking backend load.

## 2. Proxy Cache Operational Flow

When a request hits a location with `proxy_cache` enabled, Nginx builds a cache key and looks up the matching object in the cache zone:

1. If a valid object matches the key, Nginx can return the cached response (`HIT`).
2. If absent or expired, Nginx calls the upstream to fetch the response (`MISS` or `EXPIRED`).
3. If the response is cacheable, Nginx stores the object under the key and validity period.
4. Subsequent requests reuse the object until it expires, is bypassed, is purged, or is replaced.

~~~mermaid
flowchart TD
    A["Client request"] --> B["Select server and location"]
    B --> C{"Is proxy_cache enabled?"}
    C -->|No| D["Call upstream directly"]
    C -->|Yes| E["Build cache key"]
    E --> F{"Valid object exists?"}
    F -->|Yes| G["Return cache HIT"]
    F -->|No| H["Call upstream or start refresh"]
    H --> I{"Upstream error or object updating?"}
    I -->|Yes| J{"Does stale policy allow?"}
    J -->|Yes| K["Serve stale"]
    J -->|No| L["Return upstream error/response"]
    I -->|No| M["Check headers and cacheability"]
    M --> N{"Allowed to store?"}
    N -->|Yes| O["Store object and return response"]
    N -->|No| P["Return response without storing"]
~~~

Cache is a regenerable storage tier; the backend remains the source of truth unless architecture specifies otherwise. A cache `HIT` only proves Nginx found an object matching the current key—not that the object belongs to the right user or remains valid for business rules.

## 3. Cache Statuses to Recognize

The `$upstream_cache_status` variable shows the request's cache state:

| Status | Common Meaning | Investigation Direction |
| --- | --- | --- |
| `MISS` | No matching object found; Nginx fetched from upstream | Check key, zone, cache eligibility, and prior requests |
| `HIT` | Response served from cache | Check key and TTL; wrong content on HIT usually points to key or invalidation |
| `BYPASS` | Request fetched from upstream instead of reading cache | Check `proxy_cache_bypass`; response may still be written to cache without matching `proxy_no_cache` |
| `EXPIRED` | Object expired; Nginx needs a fresh response | Check TTL, upstream headers, and refresh behavior |
| `STALE` | Nginx served an old object per stale policy | Check upstream failures and `proxy_cache_use_stale` |
| `UPDATING` | Old object returned while another request refreshes cache | Check `proxy_cache_background_update` and locks |
| `REVALIDATED` | Old object confirmed still fresh via conditional request | Check `ETag`/`Last-Modified` and 304 responses |

Status behavior varies by request path, cache zone, and directives used. Correlate logs with request timestamps and live responses; never deduce behavior from one debug header alone.

## 4. The Cache Key Determines What Content Is Shared

### 4.1. Default Cache Key

The default cache key of `proxy_cache` is equivalent to:

~~~nginx
proxy_cache_key $scheme$proxy_host$request_uri;
~~~

The key includes scheme, upstream hostname/address Nginx proxies to, and original request URI (including query string). Thus:

- HTTP and HTTPS have distinct keys via `$scheme`.
- Two distinct upstreams have distinct keys via `$proxy_host`.
- Query strings create distinct keys when `$request_uri` is used.
- Public client hostnames are not necessarily separated if multiple virtual hosts proxy to one upstream.

### 4.2. Bug: Missing Hostname in Key

Suppose two domains share one upstream:

~~~nginx
server {
    listen 80;
    server_name shop-a.example.test;
    location / {
        proxy_cache shared_cache;
        proxy_pass http://app_backend;
    }
}

server {
    listen 80;
    server_name shop-b.example.test;
    location / {
        proxy_cache shared_cache;
        proxy_pass http://app_backend;
    }
}
~~~

If the app varies responses by `Host` yet the key uses only `$scheme$proxy_host$request_uri`, both domains share one cached object for the same path. Users visiting shop B can receive responses generated for shop A.

For public hostname-dependent content, include `$host` in the key:

~~~nginx
proxy_cache_key "$scheme|$host|$request_uri";
~~~

Add only dimensions that genuinely alter the representation. If content is private per user/session, adding cookies or user IDs to keys is not a safe default; bypass caching for private responses instead.

### 4.3. Bug: Omitting Query Strings from Key

If the configuration uses:

~~~nginx
proxy_cache_key "$scheme|$host|$uri";
~~~

then `$uri` excludes the query string. Two requests:

- `/catalog?category=books`
- `/catalog?category=music`

share the same key even though the backend returns different lists. Whenever query strings alter content, use `$request_uri` or a normalized key including all relevant parameters.

### 4.4. Do Not Blindly Include Every Query Parameter in the Key

Some parameters exist solely for tracking (`utm_source`, `utm_campaign`) and do not change responses. Including all query parameters in the key fragments cache into many near-identical objects.

Conversely, stripping parameters that actually affect content causes cache collisions. Classify parameters:

- Parameters changing data/representation: must stay in the key or be handled via appropriate `Vary`.
- Tracking parameters with no response impact: can be normalized or omitted from keys once verified the backend ignores them.
- Session identifiers, tokens, or sensitive values: never turn them into shared cache keys; prefer bypassing.

If normalizing query strings, do so via controlled maps/variables preserving consistent ordering and encoding, and test meaningful combinations. Avoid naive regex query stripping when duplicate keys or complex encodings exist.

### 4.5. Header-Dependent Content

If the backend varies responses by `Accept-Language`, `Accept-Encoding`, or other headers, the cache must distinguish representations. Standard practice is having the backend send `Vary` naming headers that change output. Nginx uses `Vary` to manage cache variants.

Do not arbitrarily stuff every request header into `proxy_cache_key`: that fragments cache and explodes object counts. For custom headers, confirm the backend actually depends on them and choose `Vary` or targeted key dimensions.

## 5. Cache-Controlling Response Headers

### 5.1. Key Headers

Nginx inspects upstream headers to decide whether and how long a response is cached:

| Header | Effect |
| --- | --- |
| `Cache-Control` | Cache directives such as `public`, `private`, `no-cache`, `no-store`, and `max-age` |
| `Expires` | Expiration timestamp of the response |
| `X-Accel-Expires` | Nginx-specific header controlling cache duration |
| `Set-Cookie` | Responses carrying cookies are normally not cached by Nginx by default |
| `Vary` | Lists request headers producing distinct representations |
| `ETag` | Validator allowing clients/proxies to send conditional requests |
| `Last-Modified` | Modification-timestamp validator |

Directives such as `proxy_cache_valid` provide fallback cache durations per status code when upstream headers omit validity directives. `X-Accel-Expires` takes high priority; absent that, Nginx checks `Expires` or `Cache-Control`. `Set-Cookie` and `Vary` also affect storage eligibility and variant keying.

### 5.2. Meaning of Cache-Control

- `public` permits shared caching if other conditions allow, yet sets no TTL by itself; an expiration directive or `proxy_cache_valid` is still needed.
- `private` designates the response for private caches only; Nginx proxy cache does not store `private` responses by default.
- `no-store` forbids storing the response; Nginx proxy cache does not store it by default.
- `no-cache` in HTTP semantics requires revalidation prior to reuse. However, Nginx proxy cache by default does not store upstream responses marked `no-cache`; do not assume Nginx stores and automatically revalidates them.
- `max-age=N` sets maximum response age in seconds.

Never confuse `no-cache` with `no-store`: one demands revalidation before reuse, the other forbids storage. Nginx proxy cache by default refuses to cache `no-cache`, `private`, and `no-store` responses. For personal or confidential data, backends should emit explicit policies and Nginx should add extra defensive layers.

To set TTLs for Nginx, prefer `X-Accel-Expires`, `Expires`/`Cache-Control: max-age`, or `proxy_cache_valid`. Do not rely on `s-maxage` to control proxy caching without verifying behavior on your running Nginx version.

### 5.3. Set-Cookie and Private Data

Responses with `Set-Cookie` are not cached by Nginx proxy cache by default. This is an important safeguard, yet not a substitute for sound cache design:

- A backend can return personal data without emitting `Set-Cookie` on that specific response.
- A backend can vary content by incoming cookies without setting `Set-Cookie`; if the response also omits `private`/`no-store`, shared cache configs can store it.
- Never use `proxy_ignore_headers Set-Cookie` to force caching unless proven safe.

For account pages, shopping carts, profiles, admin panels, or APIs returning user data, disable shared caching on the location or bypass based on authentication/session policies.

### 5.4. Vary and Cache Variants

Example where a backend serves two language representations:

~~~http
Vary: Accept-Language
Cache-Control: public, max-age=300
~~~

Nginx Open Source supports `Vary` handling since version 1.7.7. Nginx can store separate variants keyed by `Accept-Language` values. If a backend varies output by a header without emitting `Vary`, shared caches can serve the wrong representation to subsequent requests.

`Vary: *` cannot be used as a normal shared cache variant selector; such responses are not cached under standard `Vary` rules. Never strip or ignore `Vary` when the backend relies on it for content correctness.

### 5.5. Never Disable Cache-Control Headers Arbitrarily

`proxy_ignore_headers` makes Nginx ignore headers such as `Cache-Control`, `Expires`, `Set-Cookie`, `Vary`, or `X-Accel-Expires`. Ignoring protective headers allows responses marked `private`/`no-store` by the backend to enter the shared cache.

When cache behaves contrary to backend headers, search for `proxy_ignore_headers` in the effective configuration. Never use it to "fix" cache hits/misses before understanding why the backend emitted those headers.

## 6. Protecting Private Content and Preventing Data Leaks

### 6.1. Two Directives with Distinct Roles

| Directive | Effect |
| --- | --- |
| `proxy_cache_bypass` | Skips reading from cache for the current request; Nginx fetches from upstream |
| `proxy_no_cache` | Prevents the current response from being written into cache |

Using only `proxy_cache_bypass` still allows the response fetched from the backend to be written into cache for later requests. Whenever responses carry private data, prevent both reading and writing by combining both directives.

### 6.2. Mapping Requests with Authorization or Cookie

Place `map` in the `http` context:

~~~nginx
map $http_authorization $skip_auth_cache {
    default 1;
    ""      0;
}

map $http_cookie $skip_cookie_cache {
    default 1;
    ""      0;
}
~~~

These maps bypass caching when requests include `Authorization` or any cookie. This is conservative; it may lower hit rates for requests carrying unrelated cookies, yet it is far safer to audit than guessing which cookies are safe to ignore.

Inside the cached location:

~~~nginx
proxy_cache public_cache;
proxy_cache_bypass $skip_auth_cache $skip_cookie_cache;
proxy_no_cache     $skip_auth_cache $skip_cookie_cache;
~~~

Multiple arguments to these directives combine with logical OR: any non-empty, non-`0` value activates bypass/no-cache.

### 6.3. Separating Public and Private Locations

Example:

~~~nginx
location /public/ {
    proxy_cache public_cache;
    proxy_cache_bypass $skip_auth_cache $skip_cookie_cache;
    proxy_no_cache $skip_auth_cache $skip_cookie_cache;
    proxy_pass http://app_backend;
}

location /account/ {
    proxy_cache off;
    proxy_pass http://app_backend;
}
~~~

Public routes cache when requests carry no auth/cookies. Account routes disable caching completely. Backends should still emit `Cache-Control: private, no-store` on sensitive data so browsers and other proxies do not store responses.

### 6.4. Do Not Cache by User ID as a Privacy Substitute

Adding session IDs or tokens to cache keys creates per-user objects, yet raises the risk of leaking tokens through cache metadata/logs, explodes object counts, and complicates invalidation. For private responses, bypass/no-cache is safer in most applications.

Consider tenant-partitioned caching only when the architecture has an explicit public-per-tenant data model, tenant IDs are verified at a trusted layer, keys derive from verified values, and tests prove clients cannot spoof tenants via arbitrary request headers.

## 7. Controlled Sample Proxy Cache Configuration

The following illustrates caching public content while bypassing when requests carry `Authorization`, `Cookie`, or client no-cache directives. `map` and `proxy_cache_path` sit in the `http` context:

~~~nginx
http {
    proxy_cache_path /var/cache/nginx/public
        levels=1:2
        keys_zone=public_cache:100m
        max_size=2g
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

    map $http_cache_control $skip_client_cache {
        ~*no-cache 1;
        ~*no-store 1;
        default 0;
    }

    upstream app_backend {
        server 127.0.0.1:3000;
        keepalive 32;
    }

    server {
        listen 8080;
        server_name cache.example.test;

        location /public/ {
            proxy_cache public_cache;
            proxy_cache_key "$scheme|$host|$request_uri";
            proxy_cache_methods GET HEAD;
            proxy_cache_valid 200 301 10m;
            proxy_cache_valid 404 1m;
            proxy_cache_min_uses 2;
            proxy_cache_lock on;

            proxy_cache_bypass
                $skip_auth_cache
                $skip_cookie_cache
                $skip_client_cache;
            proxy_no_cache
                $skip_auth_cache
                $skip_cookie_cache
                $skip_client_cache;

            add_header X-Cache-Status $upstream_cache_status always;
            proxy_set_header Host $host;
            proxy_pass http://app_backend;
        }

        location /account/ {
            proxy_cache off;
            proxy_set_header Host $host;
            proxy_pass http://app_backend;
        }
    }
}
~~~

This is a lab example; adjust upstreams, ports, paths, and TTLs for your environment. Client `Cache-Control` triggers bypass here only because a matching `map` exists; without that map and directive, sending that header does not automatically make Nginx skip cache.

### 7.1. Meaning of Cache Path and Zone Parameters

| Parameter | Meaning |
| --- | --- |
| `/var/cache/nginx/public` | Filesystem directory holding cached objects |
| `levels=1:2` | Subdirectory hierarchy avoiding too many files in one directory |
| `keys_zone=public_cache:100m` | Shared memory region storing cache keys and metadata |
| `max_size=2g` | Target maximum disk cache size |
| `inactive=60m` | Unaccessed objects can be evicted after this duration even if TTL remains |
| `use_temp_path=off` | Writes temp cache files on the same filesystem/path to reduce cross-filesystem copies |

`keys_zone` is not disk capacity for cached objects. `max_size` is enforced periodically by the cache manager, so actual disk usage can briefly exceed the limit before cleanup.

### 7.2. Meaning of Directives

- `proxy_cache` enables the cache zone for the location.
- `proxy_cache_key` defines object identity.
- `proxy_cache_methods GET HEAD` specifies cacheable methods; Nginx defaults to `GET` and `HEAD`.
- `proxy_cache_valid` sets fallback cache durations by status code.
- `proxy_cache_min_uses` requires a key to be requested a threshold number of times before caching.
- `proxy_cache_lock on` ensures only one concurrent `MISS` per key fetches the object from upstream.
- `proxy_cache_bypass` decides whether the request reads from cache.
- `proxy_no_cache` decides whether the response is written to cache.
- `add_header X-Cache-Status` adds an observation header for lab testing only.

With `proxy_cache_min_uses 2`, the first request's response is not stored; the request hitting the threshold stores it. Consequently, when testing repeated requests, you may see `HIT` only on the third request. Omitting this directive defaults to `1`.

Do not enable `POST` caching just to inflate hit ratios. `POST` carries bodies and state-changing semantics; caching other methods requires custom keys/eligibility and explicit safety verification.

## 8. TTL, Stale Responses, and Revalidation

### 8.1. TTL Differs from inactive

TTL defines how long a response stays fresh. Once TTL expires, the object becomes expired and Nginx must fetch a fresh response or revalidate before reusing it.

`inactive` in `proxy_cache_path` is how long an object can go unaccessed before the cache manager can evict it. An object with a long TTL that receives no hits during `inactive` can still be deleted. Conversely, an expired object accessed constantly can stay on disk while requiring refreshes.

### 8.2. Choosing TTLs by Content Type

| Content Type | Suggested Policy | Rationale |
| --- | --- | --- |
| Content-hashed static files | Long TTL, up to one year | Content changes produce new URLs |
| Rarely changing public pages | Minutes to hours | Balances freshness and backend load |
| Frequently updated public APIs | Short TTL or revalidation | Limits data staleness |
| Account/cart pages | No shared proxy cache | Tied to user/session |
| 404 responses | Very short TTL or uncached | Resources may be created shortly |
| 301 redirects | Cache only when routes stabilize | Wrong redirects linger long in cache |

These are design guidelines, not mandatory defaults. Base TTLs on freshness requirements, update frequency, backend capacity, and business impact of serving stale data.

### 8.3. Upstream Headers Can Prevent Caching

If Nginx skips caching despite `proxy_cache_valid`, inspect:

- `Cache-Control: private`, `no-cache`, or `no-store`.
- `Set-Cookie`.
- `Vary`, especially `Vary: *`.
- `X-Accel-Expires: 0` or expired values.
- Already-expired `Expires` header.
- `proxy_buffering off` in the location; Nginx does not cache proxied responses when buffering is off.
- Request method or bypass/no-cache rules.

Do not strip these headers before understanding why the backend emits them. If the backend marks a response `private`/`no-store`, that may be an intentional security boundary.

### 8.4. Revalidation with ETag and Last-Modified

When enabled:

~~~nginx
proxy_cache_revalidate on;
~~~

Nginx uses conditional requests with `If-Modified-Since` and `If-None-Match` to ask the upstream whether cached objects remain valid. If the upstream replies `304 Not Modified`, Nginx reuses the stored body and refreshes expiration metadata from the new response.

Revalidation saves bandwidth when content is unchanged, though it still sends a request upstream. Backends must emit accurate `ETag`/`Last-Modified` validators; broken validators can pin stale data in cache.

## 9. Serving Stale on Upstream Failures

### 9.1. When Is Stale Useful?

If a backend is temporarily unavailable, continuing to serve stale public objects reduces disruption. This trades freshness for availability: users see older data for a bounded period.

Example:

~~~nginx
location /public/ {
    proxy_cache public_cache;
    proxy_cache_valid 200 5m;
    proxy_cache_use_stale
        error
        timeout
        updating
        http_500
        http_502
        http_503
        http_504;
    proxy_cache_background_update on;
    proxy_cache_lock on;
    proxy_pass http://app_backend;
}
~~~

With this setup, Nginx serves stale objects under the listed conditions. `updating` allows concurrent requests to receive stale content while one refresh runs. `proxy_cache_background_update on` triggers background subrequests to refresh expired objects.

### 9.2. Do Not Serve Stale for All Data Types

Stale fits landing pages, public catalogs, or low-sensitivity content. Never arbitrarily serve stale for:

- Balances, payment states, or access permissions.
- Prices/inventory with strict business consistency rules.
- Per-user personal data.
- Responses containing tokens or credentials.

If stale data can cause bad business decisions or leak data, disable stale on that route. Document maximum acceptable staleness in service requirements.

Nginx also supports `stale-while-revalidate` and `stale-if-error` extensions in `Cache-Control` since 1.11.10. Directives in `proxy_cache_use_stale` take precedence over response header extensions; verify effective policies to determine real stale windows.

### 9.3. Cache Lock Prevents Thundering Herds

When a hot object expires while hundreds of concurrent requests arrive, all requests can hit the backend simultaneously without coordination. `proxy_cache_lock on` ensures only one request fetches the fresh object while others wait or proceed per timeout policy.

Related settings:

- `proxy_cache_lock_age` caps how long the lock holder can take before another request is permitted to fetch.
- `proxy_cache_lock_timeout` caps how long waiting requests block; upon timeout, requests proceed upstream without caching their responses under the lock.

Choose values aligned with backend latency and acceptable request wait times. Locks curb concurrent fetches per key; they do not fix wrong cache keys or general backend overload.

## 10. Cache Invalidation and Content Refresh

### 10.1. Why Is Invalidation Hard?

One piece of content may live under multiple keys: different hostnames, query parameters, schemes, `Vary` variants, or URL aliases. Deleting one object does not mean every representation has been removed.

Before invalidating, identify:

1. Which cache zone holds the object.
2. The exact cache key of the request.
3. Which host/path/query/headers produce variants.
4. Whether browser caches, CDNs, or load balancer caches also sit in front.
5. When new content must take effect and how much downtime/load is acceptable.

### 10.2. Invalidation Strategies

| Strategy | Usage | Pros / Cons |
| --- | --- | --- |
| Short TTL | Set short cache lifetimes | Simple, yet leaves a stale window |
| Versioned URLs | Include content hash/version in asset names | Ideal for static assets; no need to purge old URLs |
| Version in cache key | Include namespace like `v3` in key | Triggers controlled misses post-release; old objects expire naturally |
| Conditional revalidation | Use `ETag`/`Last-Modified` | Saves body bandwidth, still queries upstream |
| Supported purge | Use purge feature of deployed edition/module | Requires checking license/module and securing purge endpoint |

Example bumping cache namespace:

~~~nginx
proxy_cache_key "catalog-v3|$scheme|$host|$request_uri";
~~~

After deployment, the new key creates a fresh namespace so requests stop hitting old-namespace objects. This does not delete old files off disk immediately; the cache manager reaps them per policy and capacity.

### 10.3. Purge Is Not Always Built In

Do not assume every Nginx Open Source build includes a built-in purge directive. Purge capabilities depend on edition, subscription, or third-party modules. When exposing a purge endpoint:

- Permit only internal operators/services.
- Enforce authentication and authorization.
- Restrict purgeable paths/keys.
- Never expose purge endpoints publicly.
- Write audit logs and verify object removal.

Never expose an endpoint accepting arbitrary purge keys from the internet; attackers can continuously wipe caches to force all traffic onto backends.

### 10.4. Never Arbitrarily Delete a Live Cache Directory

Directly deleting the entire cache directory triggers heavy I/O, spikes cache misses, and floods the backend with load. Disk object paths are also non-trivial to infer from URLs because Nginx hashes cache keys into internal directory layouts.

If clearing cache on a host is required, follow a maintenance plan: identify zone/path, assess backend load, prepare rate limits/capacity, use supported purge mechanisms, or follow a controlled stop/move procedure. Never run recursive deletes on an active cache path as a first-response debugging step.

## 11. Diagnosing with Logs and Response Headers

### 11.1. Recording Cache Status

In lab or staging environments, add a header:

~~~nginx
add_header X-Cache-Status $upstream_cache_status always;
~~~

And log:

~~~nginx
log_format cache_debug escape=json
    '{'
      '"time":"$time_iso8601",'
      '"host":"$host",'
      '"method":"$request_method",'
      '"uri":"$uri",'
      '"cache_status":"$upstream_cache_status",'
      '"status":$status,'
      '"upstream_addr":"$upstream_addr",'
      '"upstream_status":"$upstream_status",'
      '"request_time":$request_time,'
      '"cache_key_view":"$scheme|$host|$request_uri"'
    '}';

access_log /var/log/nginx/cache-debug.log cache_debug;
~~~

Place `log_format` in the `http` context. The `cache_key_view` field simply visualizes key components in the example; if your config uses namespaces or other keys, adjust the field to mirror the actual key. Never log tokens, cookies, `Authorization`, or sensitive query parameters. If query strings contain secrets, omit full request URIs from logs and record only `$uri`.

`X-Cache-Status` helps during testing, though avoid exposing it broadly if unnecessary. Restrict it to staging or internal networks; never expose keys or sensitive data in headers.

### 11.2. Basic curl Commands

Send two identical requests:

~~~bash
curl -sS -D - -o /dev/null https://cache.example.test/public/catalog
curl -sS -D - -o /dev/null https://cache.example.test/public/catalog
~~~

With debug headers enabled and default `proxy_cache_min_uses` of 1, the first request is normally `MISS` and the second `HIT` if cacheable and still fresh. With `proxy_cache_min_uses 2`, an extra request is needed before seeing `HIT`.

Inspect content and cache headers:

~~~bash
curl -i https://cache.example.test/public/catalog
curl -sS -D - -o /dev/null \
  -H 'Accept-Language: vi' \
  https://cache.example.test/public/catalog
curl -sS -D - -o /dev/null \
  -H 'Accept-Language: en' \
  https://cache.example.test/public/catalog
~~~

Compare `Vary`, `Cache-Control`, `Age` (if present), `ETag`, `Last-Modified`, and `X-Cache-Status`. Not every deployment emits an `Age` header; its absence does not prove the response skipped cache.

### 11.3. Testing Bypass by Cookie and Authorization

~~~bash
curl -i https://cache.example.test/public/catalog
curl -i -H 'Cookie: session=example' \
  https://cache.example.test/public/catalog
curl -i -H 'Authorization: Bearer test-token' \
  https://cache.example.test/public/catalog
~~~

In the sample config, the last two requests must bypass and not write responses into the shared cache. Use dummy tokens in labs; never record real tokens in shell history or logs.

### 11.4. Comparing Two Hostnames Sharing an Upstream

~~~bash
curl -i -H 'Host: shop-a.example.test' http://127.0.0.1/public/home
curl -i -H 'Host: shop-b.example.test' http://127.0.0.1/public/home
~~~

If output varies by `Host`, both requests must yield representations matching their respective hostnames. Confirm whether `$host` appears in the key and inspect response bodies/markers from the backend. Do not rely solely on `HIT` status; a `HIT` for the wrong hostname indicates a missing dimension in the key.

## 12. Workflow for Investigating Wrong Cache Behavior

Follow this sequence to isolate root causes:

1. **Reproduce:** record hostname, method, path, query, relevant headers, and timestamp.
2. **Identify cache layer:** browser, CDN, load balancer, Nginx, or application cache.
3. **Read cache status:** inspect `$upstream_cache_status`, response headers, and access logs.
4. **Verify key:** compare scheme, host, upstream, URI, query, and representation dimensions.
5. **Check privacy:** check if the request carries cookies/`Authorization`, and whether responses have `Set-Cookie` or `Cache-Control: private`/`no-store`.
6. **Check Vary:** verify whether the backend varies output by headers yet omits `Vary`.
7. **Check validity:** inspect `proxy_cache_valid`, `X-Accel-Expires`, `Cache-Control`, `Expires`, and stale policies.
8. **Check bypass/no-cache:** verify maps and both directives apply to the right location.
9. **Check invalidation:** confirm whether deployment changed URLs/key namespaces or purged the right cache layer.
10. **Fix safely:** update key/policy, run `nginx -t`, and reload per procedure.
11. **Verify:** re-send identical requests in sequence, comparing body, status, cache status, and logs.
12. **Monitor:** watch backend load, cache hit ratio, 5xx, and latency after changes.

Do not purge the entire cache before understanding the root cause. Wiping caches destroys initial evidence and risks thundering herds against backends.

## 13. Symptom and Cause Table

| Symptom | Possible Cause | Priority Check |
| --- | --- | --- |
| Stale content despite backend update | Long TTL, stale enabled, or unpurged/unversioned key | Cache status, TTL, stale policy, key namespace |
| First and subsequent requests are `MISS` | Response uncacheable, `proxy_buffering off`, shifting key, bypass/no-cache, or path/permission error | Cache headers, key, maps, error log, cache directory permissions |
| Shop A's response appears on shop B | Cache key lacks `Host`/tenant dimension | Compare keys and upstream `Host`; disable cache for private data |
| Two distinct queries return identical list | Key uses `$uri` instead of `$request_uri` or strips meaningful query | Inspect key and backend responses |
| Wrong language/encoding content | Backend omitted `Vary` or key ignores representation | Response `Vary` and request headers |
| Request with cookie still gets public cache | Cookie map not applied or another location enables cache | `$http_cookie`, effective config, `BYPASS` status |
| Private response gets cached | Only `bypass` used without `no_cache`, or `Set-Cookie`/`Cache-Control` ignored | Both directives and `proxy_ignore_headers` |
| Nginx always returns `STALE` | Upstream error, failed update, or overly broad stale policy | Error log, upstream status, `use_stale`/`background_update` |
| Hit ratio drops sharply after deploy | Changed URLs/key namespaces, query tracking fragmentation, or short TTL | Analyze key distribution and release version |
| Backend overloads after purge | Bulk deletion or cold cache | Rates, cache lock, warm-up, and backend capacity |
| Content unchanged despite file edit | Browser/CDN cache or different Nginx cache zone | Inspect each layer, `Age`/`Via`/`X-Cache`, and hostname |
| Cache directory balloons | `max_size`/`inactive`/zone sizing or fragmented high-cardinality keys | Cache manager, disk usage, key cardinality |
| `Cache-Control` header ignored | `proxy_ignore_headers` or cache policy override | `nginx -T` and upstream response headers |

## 14. Common Configuration Mistakes

### 14.1. Bypassing Reads While Still Writing Private Responses

Wrong:

~~~nginx
proxy_cache_bypass $http_cookie;
~~~

This condition only skips reading cache. If the upstream returns a private response, it can still be written into cache. Add `proxy_no_cache` with the same condition, or turn caching off for private locations.

### 14.2. Omitting Host from Cache Key

Wrong when output depends on hostname:

~~~nginx
proxy_cache_key "$scheme|$proxy_host|$request_uri";
~~~

Fix for host-dependent public content:

~~~nginx
proxy_cache_key "$scheme|$host|$request_uri";
~~~

If content depends on an authenticated tenant, use a tenant identifier from a trusted application layer and enforce authorization checks before permitting caching; whenever safety cannot be proven, bypass.

### 14.3. Omitting Query String from Key

Wrong when queries alter output:

~~~nginx
proxy_cache_key "$scheme|$host|$uri";
~~~

Fix:

~~~nginx
proxy_cache_key "$scheme|$host|$request_uri";
~~~

### 14.4. Ignoring Cache-Control to Boost Hit Ratios

Never use `proxy_ignore_headers Cache-Control` or `proxy_ignore_headers Set-Cookie` just to inflate cache hits. Doing so breaks `private`/`no-store` boundaries enforced by backends. Fix caching policies at the backend or separate public/private routes.

### 14.5. Caching POST or Per-User Responses Carelessly

Never add `POST` to `proxy_cache_methods` without designing body-aware keying, authorization, side-effect safety, and invalidation. Never cache account responses under shared keys. Separate routes and apply bypass/no-cache matching auth policies.

## 15. Lab: Reproducing Cache Collision Between Two Virtual Hosts

### 15.1. Creating a Test Backend

Create `server.js`:

~~~javascript
const http = require("node:http");

http.createServer((req, res) => {
  const host = req.headers.host || "unknown";
  const url = new URL(req.url, "http://localhost");
  const privateRoute = url.pathname.startsWith("/account/");

  res.setHeader("Content-Type", "application/json; charset=utf-8");
  if (privateRoute) {
    res.setHeader("Cache-Control", "private, no-store");
  } else {
    res.setHeader("Cache-Control", "public, max-age=60");
    res.setHeader("Vary", "Accept-Language");
  }

  res.end(JSON.stringify({
    host,
    path: url.pathname,
    language: req.headers["accept-language"] || "default",
    cookiePresent: Boolean(req.headers.cookie),
    generatedAt: new Date().toISOString()
  }));
}).listen(3000, "0.0.0.0");
~~~

The backend returns hostname and generation timestamp so learners can spot which cache object is served. The account endpoint returns `private, no-store`; the backend never echoes cookie values in the response.

Run the backend in the lab environment:

~~~bash
node server.js
~~~

### 15.2. Nginx Configuration with Cache Key Bug

Create the cache zone in the `http` context:

~~~nginx
proxy_cache_path /tmp/nginx-cache
    levels=1:2
    keys_zone=lab_cache:10m
    max_size=100m
    inactive=10m;

map $http_cookie $skip_cookie_cache {
    default 1;
    ""      0;
}

map $http_authorization $skip_auth_cache {
    default 1;
    ""      0;
}

upstream lab_backend {
    server 127.0.0.1:3000;
}

server {
    listen 8080;
    server_name shop-a.example.test shop-b.example.test;

    location /public/ {
        proxy_cache lab_cache;
        proxy_cache_key "$scheme|$proxy_host|$request_uri";
        proxy_cache_valid 200 60s;
        proxy_cache_bypass $skip_cookie_cache $skip_auth_cache;
        proxy_no_cache $skip_cookie_cache $skip_auth_cache;
        add_header X-Cache-Status $upstream_cache_status always;
        proxy_set_header Host $host;
        proxy_pass http://lab_backend;
    }

    location /account/ {
        proxy_cache off;
        proxy_set_header Host $host;
        proxy_pass http://lab_backend;
    }
}
~~~

This configuration intentionally uses a key missing the public hostname. `$proxy_host` here is the upstream name `lab_backend`, identical for both virtual hosts, while the backend varies output by `Host`. The lab assumes Nginx and Node.js run on the same host; if Nginx runs in a container, replace `127.0.0.1:3000` with the backend's reachable DNS service name/address.

### 15.3. Reproducing the Bug

Send the first request:

~~~bash
curl -i -H 'Host: shop-a.example.test' \
  http://127.0.0.1:8080/public/home
~~~

The response contains `host: shop-a.example.test` and cache status is normally `MISS`. Send a similar request for shop B:

~~~bash
curl -i -H 'Host: shop-b.example.test' \
  http://127.0.0.1:8080/public/home
~~~

Because the cache key does not distinguish `Host`, the second request becomes `HIT` and returns the body generated for shop A. This is a cache collision due to a missing key dimension, not a virtual host selection bug.

### 15.4. Fixing the Cache Key

Replace:

~~~nginx
proxy_cache_key "$scheme|$proxy_host|$request_uri";
~~~

with:

~~~nginx
proxy_cache_key "$scheme|$host|$request_uri";
~~~

Validate configuration and reload:

~~~bash
nginx -t
nginx -s reload
~~~

Re-send requests for shop A and shop B. Since the key changed, both will `MISS` initially; each response must contain its matching hostname. Repeat each request to observe distinct `HIT`s per host.

### 15.5. Testing Private Routes and Cookies

~~~bash
curl -i -H 'Host: shop-a.example.test' \
  -H 'Cookie: session=alice' \
  http://127.0.0.1:8080/public/home
curl -i -H 'Host: shop-a.example.test' \
  -H 'Authorization: Bearer test-token' \
  http://127.0.0.1:8080/public/home
curl -i -H 'Host: shop-a.example.test' \
  -H 'Cookie: session=alice' \
  http://127.0.0.1:8080/account/profile
~~~

Requests with cookies or `Authorization` must bypass and avoid writing responses into shared cache inside the public location. Account routes disable caching; the backend also returns `private, no-store`. Verify responses are never served from objects cached by earlier requests.

### 15.6. Ending the Lab

Restore safe configuration, delete lab cache files once Nginx stops or per environment cleanup rules, and stop the backend. Never use lab cache directories for production data.

## 16. Scenario Exercises and Solutions

### Exercise 1 — Shop B Receives Shop A's Home Page

**Scenario:** Two hostnames share an upstream. Response bodies depend on `Host`, yet the key only includes scheme, `proxy_host`, and `request_uri`.

**Answer:** Add `Host` to the cache key when responses are public per hostname. If responses carry private data or tenant authorization, bypass/no-cache and do not rely on client-sent `Host` to enforce permissions.

### Exercise 2 — Two Filters Return the Same List

**Scenario:** `/products?type=book` and `/products?type=music` return the same cached object.

**Answer:** Check whether the key uses `$uri`, dropping the query string. Use `$request_uri` or a normalized key retaining all response-affecting parameters.

### Exercise 3 — English Content Shown to Vietnamese Users

**Scenario:** Backend selects language via `Accept-Language`, yet responses omit `Vary`.

**Answer:** The backend must send `Vary: Accept-Language`, or the key must separate languages per tested policy. Never ignore `Vary`.

### Exercise 4 — User B Sees User A's Account Data

**Scenario:** Route `/account/` uses shared cache and the key has no session dimension.

**Answer:** Disable proxy cache on account routes or bypass/no-cache on authentication/cookies. Backends must emit `Cache-Control: private, no-store`; check logs and safely purge already-stored objects.

### Exercise 5 — Requests with Cookie Still Get HIT

**Scenario:** Configuration uses only `proxy_cache_bypass $http_cookie`.

**Answer:** Verify whether the map/variable and location apply. Bypass only skips reading cache; add `proxy_no_cache` so responses to those requests are never written into the shared cache.

### Exercise 6 — Backend Updated Yet Nginx Serves Old Content

**Scenario:** Response has a 30-minute TTL and has not expired.

**Answer:** Inspect `Cache-Control`, `X-Accel-Expires`, `Expires`, and cache status. Choose suitable TTLs, revalidation, or versioned URLs/keys. If purging is required, identify the right zone/key and use a supported mechanism.

### Exercise 7 — Nginx Serves Stale Even After Backend Recovers

**Scenario:** `proxy_cache_use_stale` permits stale during `updating`, and background updates are failing.

**Answer:** Inspect upstream errors, cache status, conditional requests, and validators. Confirm background updates finish; narrow stale conditions if stale data is unacceptable.

### Exercise 8 — Backend Overloads After Purge

**Scenario:** Many objects are deleted simultaneously and traffic floods the backend immediately.

**Answer:** Use targeted purges, versioned URLs, or phased rollouts; enable cache locking per key, rate-limit warm-up, and verify backend capacity.

### Exercise 9 — Hit Ratio Plummets After Release

**Scenario:** The team added tracking query params to the cache key and changed the namespace in the same deploy.

**Answer:** Analyze key cardinality and revisions. Strip tracking parameters only after confirming they do not affect output; roll out namespace versioning intentionally and monitor cache warm-up.

### Exercise 10 — no-store Responses Still Cached

**Scenario:** Nginx has `proxy_ignore_headers Cache-Control Set-Cookie`.

**Answer:** Ignoring those headers disabled backend safeguards. Remove the ignore setting unless specially justified, separate private routes, and verify cache keys/policies before resuming traffic.

## 17. Pre-Enable / Pre-Edit Proxy Cache Checklist

- [ ] Clearly separated routes with public content from routes with private data.
- [ ] Identified every factor changing responses: `Host`, scheme, URI, query, `Vary`, and tenant context.
- [ ] Cache key distinguishes all public representations that must stay separate.
- [ ] Shared cache is never used for personal responses without a proven partitioning and auth model.
- [ ] Requests carrying `Authorization`/cookies are bypassed per policy.
- [ ] Both `proxy_cache_bypass` and `proxy_no_cache` are used wherever both reads and writes must be avoided.
- [ ] Backends emit accurate `Cache-Control`, `Set-Cookie`, and `Vary` headers.
- [ ] Protective headers are not stripped arbitrarily with `proxy_ignore_headers`.
- [ ] TTLs match freshness needs and backend load.
- [ ] Stale serving is enabled only for content tolerable when stale.
- [ ] `ETag`/`Last-Modified` are accurate when using revalidation.
- [ ] Cache locks and background updates tested under concurrent load.
- [ ] Invalidation/versioning strategy defined and all cache layers checked.
- [ ] Cache directory has right permissions, capacity, and monitoring.
- [ ] Debug logs/response headers never leak cookies, tokens, or sensitive queries.
- [ ] Tested `MISS`/`HIT`/`BYPASS`/`EXPIRED`/`STALE` and verified actual response bodies.
- [ ] Tested two hostnames, two queries, two languages, and requests with/without cookies.
- [ ] Prepared warm-up/capacity plan before broad purges.

## 18. Conclusion

Wrong cache behavior typically stems from cache keys missing factors that change responses, misunderstood backend policy headers, or flawed bypass/invalidation mechanisms. When multiple virtual hosts share an upstream, the default key may fail to separate public hostnames; when keys drop query strings or ignore `Vary`, distinct representations collide onto one cached object.

The gravest risk is private data stored inside a shared cache. Separate public/private routes, use `proxy_cache_bypass` to skip reading cache, and `proxy_no_cache` to prevent writing private responses. Preserve backend `Cache-Control`, `Set-Cookie`, and `Vary` headers unless governed by a verified design.

When investigating, reproduce requests, inspect `$upstream_cache_status`, verify keys and response headers, check TTL/stale/revalidation settings, and fix one root cause at a time. Plan invalidations carefully because wide purges trigger thundering herds and overload backends. Conclude an incident is resolved only when body, hostname/tenant, cache status, backend load, and logs are all verified correct.

## 19. References

- [Nginx — Proxy module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): proxy caching, cache keys, bypass, no-cache, stale, revalidation, and cache locks.
- [NGINX — A Guide to Caching with NGINX](https://blog.nginx.org/blog/nginx-caching-guide): cache statuses, `Cache-Control`, cache keys, stale responses, and tuning directives.
- [Nginx — FastCGI cache module](https://nginx.org/en/docs/http/ngx_http_fastcgi_module.html): reference for similar caching concepts when proxying to FastCGI.
- [Nginx — HTTP Core module](https://nginx.org/en/docs/http/ngx_http_core_module.html): `map`, variables, `add_header`, and `access_log`.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): semantics of `Cache-Control`, shared caches, private responses, and validation.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): `ETag`, conditional requests, representations, and `Vary`.
