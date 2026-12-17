# Excluding Authenticated Requests, Cookies, or Authorization

Nginx proxy cache can store responses from the backend to serve subsequent requests faster and reduce application load. However, a cache shared across many users creates an important security boundary: responses may only be shared when content is genuinely public and identical for every request sharing the same cache key.

Authenticated requests typically carry session cookies or an `Authorization` header. The backend may use these details to return account-specific data such as profiles, orders, permissions, or personal settings. If Nginx takes user A's cached response and returns it to user B, data can be exposed. If Nginx stores A's private response under a cache key that does not distinguish identity, an unauthenticated request or another account could mistakenly receive that content.

This lesson belongs to the **Caching** chapter of the **NETWORK_PROXY_NGINX** module. The focus is on establishing rules to exclude authenticated requests, cookies, or Authorization from the shared cache, while ensuring private responses are not stored after proxying to the backend.

After this lesson, you will be able to:

- Explain why a shared proxy cache can leak data across user sessions.
- Distinguish `proxy_cache_bypass` and `proxy_no_cache`, and know when both must be used.
- Use `map` to create conditions skipping cache when requests have Authorization or cookies.
- Prevent storing responses with `Set-Cookie` and respect `Cache-Control` from the backend.
- Design public and private locations with distinct caching policies.
- Test with curl to verify responses for different users are not shared.
- Observe `$upstream_cache_status` and logs to detect out-of-scope cache hits.

## 1. Security Boundaries of Proxy Cache

### 1.1. The cache key does not automatically represent user identity

Nginx identifies a cache entry by its cache key. Proxy cache's default cache key is typically based on scheme, proxy host, and request URI. For example, two requests may share the same URL:

~~~http
GET /api/profile HTTP/1.1
Host: app.example.test
Authorization: Bearer token-user-A
~~~

~~~http
GET /api/profile HTTP/1.1
Host: app.example.test
Authorization: Bearer token-user-B
~~~

If the cache key lacks identity-distinguishing info, both requests can map to the same cache key. If A's response is stored and B's request is allowed to read that entry, B risks receiving A's response.

Cookies can cause the same problem:

~~~http
GET /account/orders HTTP/1.1
Cookie: sessionid=session-A
~~~

~~~http
GET /account/orders HTTP/1.1
Cookie: sessionid=session-B
~~~

The URL is identical, yet the backend returns different data based on session. These responses cannot be treated as shared public content.

### 1.2. Example data leakage flow

~~~mermaid
sequenceDiagram
    participant A as User A
    participant N as Nginx cache
    participant B as Backend
    participant C as User B
    A->>N: GET /profile + session A
    N->>B: Cache MISS, forward request A
    B-->>N: Profile A
    N->>N: Store response under key /profile
    N-->>A: Profile A
    C->>N: GET /profile + session B
    N->>N: Cache HIT same key /profile
    N-->>C: Profile A (wrong recipient)
~~~

This is a cross-session data isolation failure. Consequences can include exposing personal info, transaction data, or internal content. A wrong cached response can also cause authorization errors if the frontend uses response data to decide which features to display.

### 1.3. Default principles

For shared caches:

- Requests with Authorization: do not read cache and do not store responses.
- Requests with login/session cookies: do not read cache and do not store responses.
- Responses setting session cookies: do not store in shared cache.
- Backend returning Cache-Control private/no-store/no-cache: respect that policy.
- Endpoints containing personal data: prefer disabling proxy caching completely.
- Cache public responses only with an explicit contract guaranteeing content does not depend on user identity or state.

Do not use cache keys as an authorization mechanism. A cache key only identifies entries; it does not authenticate users and does not replace backend access controls.

## 2. Distinguishing proxy_cache_bypass and proxy_no_cache

The two directives serve different purposes and usually need to appear together when requests must be excluded.

### 2.1. proxy_cache_bypass: do not read cache

`proxy_cache_bypass` decides whether Nginx may pull a response from cache to serve the current request. If any bypass condition evaluates to non-empty and non-`0`, Nginx skips cache lookup and forwards the request to upstream.

Example:

~~~nginx
proxy_cache_bypass $http_authorization;
~~~

If a request has an Authorization header, Nginx does not serve a cache hit for that request. However, this directive by itself does not prohibit responses received from upstream from being stored in the cache.

### 2.2. proxy_no_cache: do not store response

`proxy_no_cache` decides whether a response from upstream will be written to cache. If any condition evaluates to non-empty and non-`0`, the current response is not stored.

Example:

~~~nginx
proxy_no_cache $http_authorization;
~~~

If a request has Authorization, Nginx can still forward the request to the backend, but the response will not be saved in the cache.

### 2.3. Why must both be used?

Using only `proxy_cache_bypass` can create a dangerous scenario:

1. Request A carries Authorization so it skips cache lookup.
2. Nginx forwards the request to the backend and receives A's private response.
3. Without `proxy_no_cache`, that response can still be stored under the shared cache key.
4. Request B without Authorization can read the newly stored entry if it shares the key.

Using only `proxy_no_cache` is also insufficient:

1. The cache already holds an old response under the URL key.
2. Request A carries Authorization yet does not bypass lookup.
3. Nginx can return the cached hit before proxying to the backend.
4. The rule against storing new responses does not prevent serving an old cache hit.

Therefore, for authenticated requests, both must generally be configured:

~~~nginx
proxy_cache_bypass $http_authorization;
proxy_no_cache     $http_authorization;
~~~

One condition to skip lookup and one condition to block response storage. This is the core takeaway of the lesson.

## 3. Identifying Authorization and Cookies via map

The `map` directive is declared in the `http` context. Map creates a new variable based on input values and can be used in server/location blocks below.

### 3.1. Skip cache when Authorization is present

~~~nginx
http {
    map $http_authorization $skip_cache_auth {
        default 1;
        ""      0;
    }

    # Other http configurations...
}
~~~

- No Authorization: variable `$skip_cache_auth` gets `0`.
- Authorization present: variable gets `1`.

Use this variable for both bypass and no-cache:

~~~nginx
proxy_cache_bypass $skip_cache_auth;
proxy_no_cache     $skip_cache_auth;
~~~

Map returns explicit `0` or `1` values, making it readable and avoiding confusion when inspecting conditions.

### 3.2. Skip cache when any cookie is present

The safest and simplest way for a public cached location is skipping cache if the request has a Cookie:

~~~nginx
http {
    map $http_cookie $skip_cache_cookie {
        default 1;
        ""      0;
    }
}
~~~

When the browser sends any cookie, the request bypasses cache and the response is also not stored if this variable is used in `proxy_no_cache`. This may reduce cache hits for analytics or UI preference cookies, but avoids having to guess which cookies carry authentication significance.

Apply:

~~~nginx
proxy_cache_bypass $skip_cache_cookie;
proxy_no_cache     $skip_cache_cookie;
~~~

### 3.3. Exclude only known session cookies

If the system has a clear contract and an inventory of cookies, you can bypass only when session cookies appear. For example, a cookie named `sessionid`:

~~~nginx
http {
    map $cookie_sessionid $skip_cache_session {
        default 1;
        ""      0;
    }
}
~~~

This approach is safe only when other cookies are guaranteed not to alter cached responses. If the application also uses `auth_token`, `refresh_token`, or other session cookies, add them or stick to a skip-all-Cookies policy.

Do not assume an unfamiliar cookie name is harmless. The backend might use cookies to determine tenant, locale, entitlement, or personalized content.

### 3.4. Combining multiple conditions

Variables can be passed directly as multiple parameters:

~~~nginx
proxy_cache_bypass $skip_cache_auth $skip_cache_cookie;
proxy_no_cache     $skip_cache_auth $skip_cache_cookie;
~~~

As long as one condition is active, the request skips cache lookup and the response is not stored. Conditions for other headers can be added if the application uses additional authentication mechanisms.

Note that `map` must sit in `http`, not directly inside `server` or `location`. Map variables are evaluated when used; there is no need to create separate maps per location if multiple locations share the same policy.

## 4. Preventing Storage of Responses with Set-Cookie

### 4.1. Set-Cookie commonly denotes private state

The backend may send `Set-Cookie` to create or update a session:

~~~http
HTTP/1.1 200 OK
Set-Cookie: sessionid=abc123; Path=/; HttpOnly; Secure; SameSite=Lax
Content-Type: application/json
~~~

Such responses are usually tied to login, session renewal, or client-specific state. They should not be stored in shared cache to serve other users.

By default, Nginx treats an upstream `Set-Cookie` header as a header preventing the response from being cached. An explicit guard can be added in `proxy_no_cache` to make the policy visible:

~~~nginx
proxy_no_cache $upstream_http_set_cookie;
~~~

`$upstream_http_set_cookie` contains the Set-Cookie header value received from upstream. When upstream sends a cookie, that response is not stored.

### 4.2. Do not disable response header protections

Nginx by default considers headers such as `Cache-Control`, `Expires`, `Set-Cookie`, `Vary`, and `X-Accel-Expires` when deciding whether to cache a response. The backend may return:

~~~http
Cache-Control: private
~~~

or:

~~~http
Cache-Control: no-store
~~~

or:

~~~http
Cache-Control: no-cache
~~~

These directives carry distinct meanings yet all need to be respected according to the application's caching policy. Do not add configurations such as:

~~~nginx
# Do not use to force caching private responses:
proxy_ignore_headers Cache-Control Set-Cookie;
~~~

Ignoring these headers can cause responses marked private or non-storable by the backend to be written into shared cache. Use `proxy_ignore_headers` only after thoroughly analyzing semantics and with a clear technical rationale.

### 4.3. Set-Cookie does not replace request bypass

`Set-Cookie` appears only in upstream responses. It can block storing the current response, yet cannot stop Nginx from serving an already-existing cache hit before the request reaches the backend.

Therefore:
- Use request headers/cookies to decide lookup bypass.
- Use the same conditions to prevent storing responses of identity-bearing requests.
- Use `$upstream_http_set_cookie` as an extra protective layer for responses.
- Disable caching on login/logout/session endpoints if those endpoints have authentication semantics.

## 5. Choosing Which Cookies to Bypass

### 5.1. Skipping all cookies is the safe default

Mapping `$http_cookie` excludes every request containing a Cookie. This is suitable when there is no complete cookie inventory and no proof of which cookies leave response content unchanged.

For example, analytics, language preference, or theme cookies may only alter presentation. However, the backend might also use cookies to determine tenant, permissions, experiment cohort, or login state. Without a clear contract, do not guess that a cookie is safe to share.

### 5.2. Bypassing only auth cookies when inventoried

If cache hits must be preserved for requests carrying non-sensitive cookies, you can build a map recognizing only specific session cookies. Example:

~~~nginx
map $http_cookie $skip_cache_session {
    default 0;
    ~*(^|;\s*)(sessionid|auth_token|refresh_token)= 1;
}
~~~

In this example, requests containing cookies named `sessionid`, `auth_token`, or `refresh_token` bypass cache. Replace names with the actual cookies used by your application.

This carries risk if another cookie altering the response is missed. Cookie names in the protocol are case-sensitive; the case-insensitive regex `~*` in the example matches more broadly than exact cookie names. If exact matching is needed, use a case-sensitive regex or map individual `$cookie_<name>` variables for known cookies.

Do not treat a regex matching a few cookies as proof that all remaining cookies are public. Test the backend with each cookie type and user group before narrowing bypass scope.

### 5.3. Other authentication forms

Authorization and Cookie are not the only user-identification mechanisms. Applications may use:
- Dedicated API key headers like `X-API-Key`.
- Tenant or identity headers added by an upstream gateway.
- Client certificates/mTLS.
- Tokens in query strings (avoid this design as tokens leak into URLs, logs, and history).
- Sessions determined via separate hostnames or paths.

If any of those signals makes responses vary by identity, exclude corresponding requests from shared cache or disable caching at the location. Example with an API key:

~~~nginx
map $http_x_api_key $skip_cache_api_key {
    default 1;
    ""      0;
}

proxy_cache_bypass $skip_cache_api_key;
proxy_no_cache     $skip_cache_api_key;
~~~

If Nginx authenticates client certificates, establish dedicated policies for locations depending on certificate identity; do not default to shared caching merely because requests lack Authorization or Cookies.

## 6. Cache-Control, Vary, and Private Responses

### 6.1. Cache-Control headers from the backend

The backend should label responses containing private data:

~~~http
Cache-Control: private, no-store
~~~

- `private`: response intended for a single user's private cache, not shared caches.
- `no-store`: do not store the response in any cache.
- `no-cache`: may be stored but must revalidate before reuse; does not mean "do not store".
- `public`: allows shared caches to store under appropriate conditions, but does not prove the response is actually identical for all users.

For sensitive data, `private, no-store` is usually an unambiguous choice. Nginx proxy cache processes upstream Cache-Control by default; do not ignore these headers to force caching.

### 6.2. Vary is not an authorization boundary

The `Vary` header tells caches which request headers the response depends on, such as `Accept-Encoding`. A backend can return `Vary: Cookie` or `Vary: Authorization`, yet Vary should not be relied upon as the sole protection layer for login data.

Vary can multiply cache variants, complicate purging, and does not replace excluding credentials from shared cache. Do not configure `proxy_ignore_headers Vary` for responses that may depend on headers. Use bypass/no-cache or disable caching for private endpoints.

### 6.3. Do not add Cache-Control public to identity-bound responses

Avoid applying forced shared-cache headers such as:

~~~nginx
# Do not arbitrarily set on endpoints with private data:
add_header Cache-Control "public, max-age=300";
~~~

This header can cause browsers, CDNs, or other intermediary caches to treat the response as shareable. Caching policies must follow data semantics and stay consistent across Nginx, backend, and CDN.

### 6.4. Authorization may not be the only header

Map `$http_authorization` detects the Authorization header. If the backend also trusts an internal header like `X-Authenticated-User`, verify whether that header is set by a trusted gateway or can be spoofed by clients. If the header affects content, it must also be factored into cache policy. Before proxying, the gateway should strip client-supplied identity headers and set the verified value.

## 7. Organizing Public and Private Locations

An easy-to-audit design separates public URLs from private URLs:

~~~nginx
server {
    # Public catalog content cacheable with exclusion conditions.
    location ^~ /public/catalog/ {
        proxy_pass http://public_api;

        proxy_cache public_cache;
        proxy_cache_bypass $skip_cache_auth $skip_cache_cookie;
        proxy_no_cache
            $skip_cache_auth
            $skip_cache_cookie
            $upstream_http_set_cookie;
    }

    # Profile, orders, settings, and sessions always reach backend.
    location ^~ /private/ {
        proxy_cache off;
        proxy_pass http://private_api;
        proxy_set_header Authorization $http_authorization;
        proxy_set_header Cookie $http_cookie;
    }

    # Authentication state-changing endpoints never cache.
    location = /login {
        proxy_cache off;
        proxy_pass http://auth_api;
    }

    location = /logout {
        proxy_cache off;
        proxy_pass http://auth_api;
    }

    location ^~ /auth/ {
        proxy_cache off;
        proxy_pass http://auth_api;
    }
}
~~~

This snippet illustrates locations inside a server with corresponding upstreams declared. In a real config, you do not need to re-set Authorization/Cookie headers if the proxy module forwards them by default; declare them explicitly only when system header policy requires it. Do not strip credentials before a backend needing authentication.

### 7.1. Public endpoints must genuinely be public

A URL containing `/public/` does not automatically make responses public data. The backend must ensure responses do not change by user, session, tenant, permissions, or cookies. If a query parameter or header alters data, include it in the cache key when semantics are designed for caching, or bypass cache if it carries identity.

### 7.2. Do not blindly enable caching at the server level

If cache config is placed in a broad context, audit every child location and authentication endpoint. Enable `proxy_cache` on locations with explicit public data contracts. For private endpoints, `proxy_cache off` makes policy explicit and prevents unintended cache configuration inheritance.

### 7.3. Do not use cache keys to replace access control

Adding `$http_authorization` or `$cookie_sessionid` to the cache key is not a default method for caching private data. Tokens/cookies can appear in cache diagnostics, spawn huge numbers of entries, prolong personal data lifespans, and complicate purging. For per-user data, prefer avoiding shared cache; if private caching is required, build a dedicated identity-scoped cache design with defined lifecycle and protections.

## 8. Sample Configuration for Caching Public Content

The example below targets a public endpoint shareable across all users. Requests with Authorization or any Cookie skip cache lookup; their responses are not saved. Responses with Set-Cookie are also not saved.

~~~nginx
http {
    proxy_cache_path /var/cache/nginx/public
        levels=1:2
        keys_zone=public_cache:100m
        max_size=2g
        inactive=30m
        use_temp_path=off;

    map $http_authorization $skip_cache_auth {
        default 1;
        ""      0;
    }

    # Safe policy: if any Cookie is present, do not use shared cache.
    map $http_cookie $skip_cache_cookie {
        default 1;
        ""      0;
    }

    upstream public_api {
        server 10.60.0.21:8080;
        server 10.60.0.22:8080;
    }

    server {
        listen 443 ssl;
        http2 on;
        server_name api.example.test;

        ssl_certificate     /etc/nginx/tls/api.fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/api.key;

        location /public/catalog/ {
            proxy_pass http://public_api;

            proxy_cache public_cache;
            proxy_cache_key "$scheme|$host|$request_uri";
            proxy_cache_methods GET HEAD;
            proxy_cache_valid 200 10m;
            proxy_cache_lock on;

            proxy_cache_bypass $skip_cache_auth $skip_cache_cookie;
            proxy_no_cache
                $skip_cache_auth
                $skip_cache_cookie
                $upstream_http_set_cookie;

            add_header X-Cache-Status $upstream_cache_status always;
        }

        location ^~ /account/ {
            proxy_cache off;
            proxy_pass http://public_api;
        }

        location ^~ /auth/ {
            proxy_cache off;
            proxy_pass http://public_api;
        }
    }
}
~~~

IPs, domains, and certificate paths are illustrative values only. `proxy_cache_path` and `map` are placed in `http`; `proxy_cache` along with bypass/no-cache are placed inside the location serving public content.

### 8.1. Why does the cache key include host?

~~~nginx
proxy_cache_key "$scheme|$host|$request_uri";
~~~

The cache key includes scheme, host, and URI. This avoids two virtual hosts sharing a cache zone and URI yet having different public content from sharing an entry.

This cache key omits Authorization or session cookies because policy requires identity-bearing requests to bypass and not store. Do not add raw tokens to the cache key to "fix" session isolation: tokens are secrets, can generate massive entry counts, are hard to purge, and expose credentials through observability tools or cache file/diagnostic names.

### 8.2. Why do login endpoints disable caching completely?

Login, logout, refresh token, session, and account data endpoints have specialized semantics. They can alter authentication state or return user-specific data. Using `proxy_cache off` on dedicated locations makes the policy explicit and avoids relying on every request sending proper headers/cookies.

If login endpoints sit under a different prefix, create locations matching real routes. Check exact paths such as `/login` and `/logout` if they do not reside under `/auth/`.

### 8.3. Scope of the two exclusion conditions

In this example:
- Requests without Authorization and Cookie can query cache.
- Requests with Authorization or Cookie go directly to upstream.
- Responses to requests with Authorization or Cookie are not stored.
- Responses with Set-Cookie are not stored.
- Login and account data endpoints do not use cache even when requests lack credentials.

These directives apply at the location level. If there are nested locations, regex locations, or internal redirects, verify which cache policy actually takes effect for the final request.

## 9. Testing to Prove Zero Data Leakage

Private cache testing requires at least two independent identities plus an unauthenticated request. Checking response status alone is insufficient; compare both bodies and cache statuses.

### 9.1. Generate a cache hit for public content

Send the same public request twice:

~~~bash
curl -i https://api.example.test/public/catalog/item-1
curl -i https://api.example.test/public/catalog/item-1
~~~

Expectations:
- First call is typically `MISS`.
- Next call can be `HIT` if the response is cacheable and unexpired.
- Both bodies are identical because the endpoint is verified public.
- `X-Cache-Status` should be enabled only in test environments or restricted per operational policy.

If the backend response has `Cache-Control: private`, `no-store`, `no-cache`, or `Set-Cookie`, the result may not become a HIT; that is the expected behavior per response policy.

### 9.2. Send a request with Authorization

~~~bash
curl -i \
  -H "Authorization: Bearer token-user-A" \
  https://api.example.test/public/catalog/item-1
~~~

Expectation: request bypasses cache lookup and is forwarded to the backend. With the configured map, `$skip_cache_auth` equals `1`, so cache status typically shows `BYPASS`.

Send a request with a different identity:

~~~bash
curl -i \
  -H "Authorization: Bearer token-user-B" \
  https://api.example.test/public/catalog/item-1
~~~

Expectation: request B also bypasses. If the backend returns personalized content, B's body must match B and not mistakenly repeat A's cached response.

### 9.3. Send requests with session cookies

~~~bash
curl -i \
  -H "Cookie: sessionid=session-A" \
  https://api.example.test/public/catalog/item-1

curl -i \
  -H "Cookie: sessionid=session-B" \
  https://api.example.test/public/catalog/item-1
~~~

With the skip-all-Cookies policy, both requests bypass cache. No specific cookie name is required for exclusion.

### 9.4. Test responses with Set-Cookie

Use a test endpoint configured on the backend to emit Set-Cookie:

~~~bash
curl -i https://api.example.test/public/catalog/session-check
~~~

Expect the response containing `Set-Cookie` not to be stored in the shared cache. Call again and inspect cache status/body; the previous request's session cookie must never be replayed via a cache hit.

### 9.5. Test private endpoints

~~~bash
curl -i \
  -H "Authorization: Bearer token-user-A" \
  https://api.example.test/private/profile
~~~

Expectation: private endpoints always reach the backend and do not use cache. Check responses across two users, covering profiles, permissions, and personal data. Do not rely on whether a request sent credentials to decide caching on this endpoint.

### 9.6. Test matrix

| Request | Bypass Lookup | Store Response | Expected Outcome |
|---|---:|---:|---|
| Public GET, no cookie/auth | No | Possible | MISS first, HIT afterward |
| GET with Authorization | Yes | No | Backend returns identity-accurate response |
| GET with session Cookie | Yes | No | Backend returns session-accurate response |
| GET with any cookie under safe map | Yes | No | Cache not shared |
| Upstream response has Set-Cookie | Depends on request | No | Session cookie not stored |
| Backend returns Cache-Control private/no-store | Depends on request | No | Backend header respected |
| `/private/` endpoint | Cache unused | No | Always calls backend |
| Login/logout endpoints | Cache unused | No | Auth state not stored |

Do not confirm `BYPASS` alone. Verify the body matches the user, no cache hit occurs, and the subsequent request does not receive content just returned to the previous user.

## 10. Logging and Observability Without Leaking Credentials

Cache status and bypass flags can be logged without logging tokens/cookies:

~~~nginx
log_format cache_audit
    'time=$time_iso8601 host=$host request="$request" '
    'status=$status cache=$upstream_cache_status '
    'skip_auth=$skip_cache_auth '
    'skip_cookie=$skip_cache_cookie '
    'upstream=$upstream_addr '
    'request_time=$request_time';

access_log /var/log/nginx/cache-audit.log cache_audit;
~~~

Useful fields:
- `$upstream_cache_status`: cache status such as MISS, HIT, BYPASS, EXPIRED, STALE, UPDATING, or REVALIDATED.
- `$skip_cache_auth`: whether the request had Authorization per map.
- `$skip_cache_cookie`: whether the request had Cookie per map.
- `$upstream_addr`: backend receiving the request.
- `$status` and `$request_time`: HTTP status and processing duration.

Do not write `$http_authorization`, `$http_cookie`, tokens, session IDs, or full request headers into access logs. Do not put credentials into cache keys, metric labels, or trace attributes. If correlation is needed, use a random request ID carrying no authentication info.

`X-Cache-Status` is useful in labs but can expose internal cache state. In production, consider omitting this response header or displaying it only to trusted operational networks.

## 11. Troubleshooting Common Issues

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Request with Authorization still gets HIT | Bypass condition not in selected location or wrong map | `nginx -T`, log skip flags and cache status |
| Request A generates response, B receives A's body | Missing bypass lookup or shared cache key for personalized response | Check both `proxy_cache_bypass` and `proxy_no_cache` |
| Credentialed request bypasses yet response later appears in cache | Bypass present without no-cache condition | Check `proxy_no_cache` and map conditions |
| Unauthenticated request receives old user data | Personal entry was stored under shared key | Purge/clear cache per procedure and review cache policy |
| Response with Set-Cookie gets cached | Set-Cookie handling ignored or missing extra guard | Check `proxy_ignore_headers` and `$upstream_http_set_cookie` |
| Backend returns private/no-store yet Nginx still caches | Header ignored or policy overridden | Check `proxy_ignore_headers`, included configs, and upstream response |
| Analytics cookies reduce cache hits | Map excludes all Cookies | Confirm cookies are truly benign before allowing cache |
| API key is not bypassed | API key header not mapped | Add condition for actual auth header |
| Login endpoint cached when no cookie present | Endpoint outside private/auth location | Add exact/prefix location with `proxy_cache off` |
| Unexpected cache status | Cache key, method, TTL, response header, or another location taking effect | `nginx -T`, response headers, cache logs |

If cache is discovered to have served wrong-user data, address both existing cache entries and other cache layers such as CDNs, browsers, or downstream reverse proxies. Fixing the configuration alone does not delete previously stored data; purge via controlled procedures, then retest with independent identities.

## 12. Deployment Checklist

Before enabling shared cache:

1. Is the endpoint truly public and identical for every user?
2. Are there requests with Authorization? Are they mapped and bypassed on lookup?
3. Are there session cookies or response-altering cookies? Does the exclusion policy cover enough?
4. Are both `proxy_cache_bypass` and `proxy_no_cache` used?
5. Are responses with Set-Cookie prevented from storage?
6. Does the backend return Cache-Control private/no-store/no-cache with proper semantics?
7. Was `proxy_ignore_headers` accidentally used to skip protective headers?
8. Are login, logout, refresh token, session, and profile set to cache off?
9. Do API keys, mTLS, tenant headers, or other auth mechanisms affect responses?
10. Does the cache key separate host and URI appropriately?
11. Are tokens/cookies written to logs, traces, metrics, or cache keys?
12. Have user A, user B, and anonymous been tested against the same URL?
13. Have both cache status and body been verified, not just HTTP status?
14. Have CDN/browser caches in front of or behind Nginx been reviewed?
15. Is there a procedure to purge old cache entries if leakage is discovered?

## 13. Practice and Self-Check Exercises

1. Why can two requests with the same URL yet different Authorization receive the same cache entry?
2. Explain the difference between `proxy_cache_bypass` and `proxy_no_cache`.
3. Describe a scenario using only bypass where user A's response still gets stored in cache.
4. Describe a scenario using only no-cache where user B's request still receives an old cache hit.
5. Write a map so requests with Authorization get bypass value 1.
6. Write a map so any Cookie is excluded from shared cache.
7. When can only known session cookies be excluded? What is the risk of missing a cookie?
8. Why should `Set-Cookie` from upstream prevent a response from being stored?
9. Distinguish `Cache-Control: private`, `no-store`, and `no-cache`.
10. Why shouldn't `Vary: Cookie` serve as the sole authorization protection layer?
11. Why shouldn't raw tokens be added to `proxy_cache_key`?
12. Write a public location config using cache while bypassing/no-caching when credentials exist.
13. Write private/login/logout locations using `proxy_cache off`.
14. An API uses `X-API-Key` instead of Authorization. What map should be added?
15. A service uses mTLS to identify clients. Why might a request without cookies still carry private data?
16. User A logs in, calls `/profile`, then user B calls the same URL. Design a test proving bodies are not shared.
17. A request carries analytics cookies without a session. Why might a bypass-all-cookies policy still make sense?
18. Backend returns `Cache-Control: private, no-store` yet Nginx caches the response. Which directives need checking?
19. Why shouldn't `proxy_ignore_headers Cache-Control Set-Cookie` be configured arbitrarily?
20. Reading access logs containing `$upstream_cache_status` and skip flags. How do you confirm a credentialed request bypassed?
21. After fixing config, why must old cache entries still be purged?
22. If a CDN in front of Nginx caches private responses, is a correct Nginx config alone sufficient protection?
23. A public location has another regex location matching the URL. How do you determine which cache policy actually takes effect?
24. Design a test matrix covering anonymous, two sessions, two bearer tokens, Set-Cookie, private/no-store, and cache hits.
25. Explain why per-user data should generally traverse a location not using shared cache.

Upon completing the lab, record the **request URL**, **test identity (A/B/anonymous)**, **bypass flags**, **cache status**, **HTTP status**, **Cache-Control**, **Set-Cookie**, and **received body**. Do not record real tokens or session IDs in reports. The goal is to prove identity-bearing requests always follow isolated policies and can never receive another user's response from the shared cache.
