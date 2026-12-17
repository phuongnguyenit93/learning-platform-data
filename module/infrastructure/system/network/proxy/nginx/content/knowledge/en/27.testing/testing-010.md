# Testing Cache, CORS, Authentication, and Rate Limiting

An Nginx configuration can pass syntax validation yet still leak data through caching, mistakenly block browsers with CORS, allow access when authentication fails, or throttle legitimate users. These defects often surface only when testing across multiple requests, user states, origins, and concurrent loads.

Tests must verify **observable behavior from both client and backend perspectives**. For caching, prove which responses are stored, reused, and isolated across users. For CORS, verify preflight and actual responses carry the right headers for allowed origins. For authentication, test allowed cases, denied cases, expired tokens, and secondary paths. For rate/concurrency limits, determine which requests are accepted, delayed, or rejected as load rises.

This lesson belongs to the **Testing** chapter of the **NETWORK_PROXY_NGINX** module. You will build test plans for four commonly configured Nginx reverse proxy features: proxy caching, Cross-Origin Resource Sharing (CORS), authentication, and rate/concurrency limiting. Examples use Nginx, curl, browsers, and load generators in a lab environment; illustrative thresholds and hostnames must be replaced with values from your actual system.

After this lesson, you will be able to:

- Distinguish cache `MISS`, `HIT`, `BYPASS`, `EXPIRED`, `STALE`, and related states.
- Check cache keys, query strings, hosts, cookies, `Authorization`, and private data.
- Test CORS preflight, actual requests, disallowed origins, and credentials.
- Distinguish CORS from authentication/authorization.
- Test Basic Auth or authentication via `auth_request`.
- Test rate limits, bursts, `delay`, `nodelay`, and concurrent connection limits.
- Read access logs/headers to determine why a request was served or denied.
- Design a test matrix, load tests, and a pre-release regression checklist.

## 1. Scope and Testing Principles

### 1.1. Four Feature Areas and Core Questions

| Area | Core question | Evidence to collect |
|---|---|---|
| Cache | Are responses stored and reused for the right objects? | `X-Cache-Status`, response body/headers, upstream hit count, cache logs |
| CORS | Does the browser allow scripts from expected origins to read responses? | Preflight response, actual response headers, browser console |
| Authentication | Are requests with missing/wrong/expired credentials blocked? | Status code, `WWW-Authenticate`, auth service log, backend access log |
| Rate/concurrency limit | Are over-limit requests delayed/rejected per policy? | Status code, response time, limit logs/variables, request counts |

An HTTP 200 response alone does not prove configuration correctness. A 200 response might come from another user's cache, CORS headers might permit overly broad origins, or the backend might still receive requests even when the auth service rejected them.

### 1.2. Multi-Layer Testing

Each test case should cross-check at least three points:
1. **Client:** status, response headers, body, and timing.
2. **Nginx:** access/error logs, cache status, upstream status, and timing.
3. **Backend/auth service:** did the request reach the backend, what user/context was received, and what did the backend return?

For CORS, include a real browser because curl does not enforce browser same-origin policy. For rate limiting, add time-based and concurrency measurements. For caching, observe both response bodies and how many times the backend was called.

### 1.3. Safe Lab Environment

Use dedicated test hostnames and backends, such as:
- `proxy.test.example`: Nginx reverse proxy.
- `app.test.example`: frontend.
- `api.test.example`: API backend.
- `auth.test.example`: authentication service.

Generate identifiable test data, such as `X-Origin-Instance`, `X-Test-User`, or a request counter returned by the lab backend. Never place real tokens, real cookies, personal data, or private responses into tests.

Never run load tests, cache purges, credential brute-forcing, or intentionally overloading configurations against production. If production testing is required, obtain an approved test window, traffic profile, and stop thresholds.

### 1.4. Information to Gather Before Running Tests

Record:
- Nginx version and built modules.
- Virtual host/location under test.
- Cache zone, cache key, and bypass/no-cache policies.
- Allowlisted origins.
- Authentication mechanism and identity source.
- Rate key, rate, burst, connection limit, and dry-run state.
- Fronting proxy/load balancer and Real IP configuration.
- Log format, request ID, and backend observation method.

Directives must sit in the proper context. For example, `proxy_cache_path`, `limit_req_zone`, `limit_conn_zone`, and `map` are typically declared in `http`; request-level directives may reside in `server` or `location`. Inspect the real loaded configuration with `nginx -T` instead of reading only one include file.

## 2. Preparing Tools and Test Data

### 2.1. Basic HTTP Tools

`curl` is useful for sending requests with custom headers, cookies, methods, and bodies:

~~~bash
curl -i https://proxy.test.example/api/items
curl -i -H 'Origin: https://app.test.example' https://proxy.test.example/api/items
curl -i -X OPTIONS \
  -H 'Origin: https://app.test.example' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization,content-type' \
  https://proxy.test.example/api/items
~~~

Use `-i` to view response headers; `-v` when inspecting requests/connections; `-w` to record timing; `-o` to save bodies. On Windows PowerShell, call `curl.exe` to avoid PowerShell's `curl` alias.

### 2.2. Browser

Use browser DevTools:
- Network: view OPTIONS preflight and actual requests.
- Headers: compare request `Origin`/`Access-Control-Request-*` with response `Access-Control-*`.
- Console: read CORS errors reported by the browser.
- Application/Storage: inspect cookies, `SameSite`, `Secure`, and credentials.
- Disable cache: disable browser cache when testing proxy cache so browser caching is not mistaken for Nginx caching.

`curl` can send `Origin` headers yet does not block JavaScript from reading responses. Thus, curl-based CORS checks verify only server-emitted headers; browser tests are required to confirm browser behavior.

### 2.3. Load Generation Tools

You can use `hey`, `wrk`, `vegeta`, or `k6` to send concurrent requests and measure latency/status distributions. Choose a tool already available in your lab and fix worker counts, concurrency, duration, and request rate for repeatability.

Do not start with massive connection counts. Start at low load, ramp gradually, and watch CPU, memory, file descriptors, connections, backend load, and error rates. Stop the test if safety thresholds are breached.

### 2.4. Observable Backends

A helpful lab backend can return:
- Name of the instance handling the request.
- Counter of requests reaching the backend.
- User/test identity from authenticated headers.
- One public response and one private response.
- Controllable slow responses or large bodies.
- `Cache-Control`, `Vary`, and `Set-Cookie` headers per test case.

Dynamic data should carry markers to detect caching. For instance, the backend increments `X-Origin-Count` on each invocation; if Nginx returns the same marker across multiple requests, the response may be cached. Combine this with `$upstream_cache_status` instead of inferring from the body alone.

## 3. Overall Matrix and Pass Criteria

### 3.1. Test Matrix

| Area | Test case | Expected outcome |
|---|---|---|
| Cache | First request MISS, subsequent HIT | Backend called on first; subsequent served from cache |
| Cache | Different query string or Host | Cache keys separated per policy |
| Cache | Private Authorization/cookie | Responses never shared across users |
| Cache | Bypass/no-cache | Requests skip lookup or avoid storage per config |
| Cache | Expire/revalidate/stale | Behavior matches TTL and stale policies |
| CORS | Allowlisted origin | ACAO returns exact allowed origin |
| CORS | Disallowed origin | No valid ACAO; browser blocks JS from reading response |
| CORS | OPTIONS preflight | Status and allow-method/header/max-age accurate |
| CORS | Credentials | Specific origin, credentials header, and valid cookie policy |
| Auth | Missing/wrong credentials | 401 or 403 per mechanism |
| Auth | Valid/expired credentials | Allowed or rejected accurately |
| Auth | Bypass/public paths | Only intended endpoints public |
| Limit | Below rate | Requests processed normally |
| Limit | Over rate within burst | Delayed or rejected per config |
| Limit | Over connection limit | Over-limit requests/connections rejected |
| Limit | After recovery period | Requests accepted again |
| Limit | Multiple replicas/proxies | Behavior reflects per-instance shared zone scope |

### 3.2. PASS Criteria

A test group passes only when:
- Status/headers/body match policy.
- Backend is called the exact expected number of times with the right identity.
- No data leaks across hosts, tenants, users, or origins.
- Logs explain the observed outcomes.
- Behavior is repeatable across re-runs.
- Negative tests (deny/bypass/limit) are also verified.

Document which test cases run against standalone Nginx and which run through an Ingress Controller if the architecture uses both. Do not assume a controller uses the same annotations or semantics as direct Nginx configuration.

## 4. Testing Proxy Caching

### 4.1. Understanding Cache States

Nginx exposes `$upstream_cache_status` to observe a request's cache state:

| Status | Meaning during testing |
|---|---|
| `MISS` | No matching object found; Nginx calls upstream to fetch response |
| `HIT` | Response served from cache |
| `BYPASS` | Request skipped cache lookup per configured condition |
| `EXPIRED` | Object expired; Nginx must revalidate/fetch response from upstream |
| `STALE` | Nginx served stale object per stale policy |
| `UPDATING` | May serve stale object while another request updates the cache |
| `REVALIDATED` | Object confirmed still valid via revalidation |

Observed status depends on configuration, cache metadata, and request context. Never infer purely from status 200; expose `$upstream_cache_status` in a lab response header and in access logs.

### 4.2. Sample Cache Configuration for Public Content

Declare the cache zone in the `http` context:

~~~nginx
http {
    proxy_cache_path /var/cache/nginx/api
        levels=1:2
        keys_zone=api_cache:20m
        max_size=1g
        inactive=60m
        use_temp_path=off;

    upstream api_backend {
        server 10.20.0.11:8080;
        server 10.20.0.12:8080;
        keepalive 32;
    }

    server {
        listen 80;
        server_name proxy.test.example;

        location /public/ {
            proxy_cache api_cache;
            proxy_cache_key "$scheme|$request_method|$host|$request_uri";
            proxy_cache_methods GET HEAD;
            proxy_cache_valid 200 10m;
            proxy_cache_valid 404 1m;
            proxy_cache_lock on;

            add_header X-Cache-Status $upstream_cache_status always;

            proxy_set_header Host $host;
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_pass http://api_backend;
        }
    }
}
~~~

TTLs in the example are illustrative. The cache directory must exist or be creatable by Nginx with appropriate permissions and sufficient capacity. In production, evaluate filesystem performance, eviction, cache keys, upstream headers, and whether content is safe to share.

`proxy_cache_methods` defaults to caching GET and HEAD. Add other methods only with safely designed semantics; never cache POST merely to boost hit ratios. Cache keys must differentiate requests that can yield different responses.

### 4.3. Testing MISS Then HIT

Run the same request twice:

~~~bash
curl -si https://proxy.test.example/public/catalog | findstr /I "HTTP X-Cache-Status"
curl -si https://proxy.test.example/public/catalog | findstr /I "HTTP X-Cache-Status"
~~~

Expected outcome if the response is cacheable:
- First request: `X-Cache-Status: MISS`; Nginx calls backend.
- Second request: `X-Cache-Status: HIT`; backend does not generate a new response.
- Body and cacheable headers match the first response within the TTL window.

If both return MISS, inspect upstream `Cache-Control`, `Expires`, `Set-Cookie`, `Vary`, status code, `proxy_cache_valid`, cache key, directory permissions, and cache zone. Also check whether `proxy_cache_bypass` or `proxy_no_cache` is triggered.

If both return HIT, the cache may have been warmed by a previous test. Use a unique uncached key, such as a random test query, or clear the lab cache via a controlled procedure. Never purge production cache just to run a single test.

### 4.4. Testing Cache Keys

The cache key must include every factor that can alter the response. Test sequentially:
- Different hosts if one Nginx serves multiple virtual hosts.
- Different paths.
- Same path with different query strings.
- Different methods if policy caches methods beyond GET/HEAD.
- Different headers/languages if the backend emits `Vary`.
- HTTP vs. HTTPS schemes if responses depend on scheme.

In the key example above, `$host`, `$request_method`, and `$request_uri` are included. `$request_uri` contains path and query string. If you intentionally omit query strings or a component from the key to increase hit ratio, prove that component affects neither content, authorization, nor tenant.

Never shorten a cache key in a way that lets two users/tenants share private responses. Including `$host` in a cache key also does not replace Host header validation; accept only valid hostnames in server blocks.

### 4.5. Testing Private Data and Cache Bypass

A conservative setup bypasses cache when requests carry `Authorization` or a session cookie:

~~~nginx
location /api/ {
    proxy_cache api_cache;
    proxy_cache_key "$scheme|$request_method|$host|$request_uri";

    proxy_cache_bypass $http_authorization $cookie_session;
    proxy_no_cache $http_authorization $cookie_session $upstream_http_set_cookie;

    proxy_cache_valid 200 5m;
    add_header X-Cache-Status $upstream_cache_status always;

    proxy_pass http://api_backend;
}
~~~

The two directives have distinct roles:
- `proxy_cache_bypass`: do not read responses from cache when the condition matches.
- `proxy_no_cache`: do not store the upstream response into cache when the condition matches.

For personal content, both are usually required: blocking storage while still reading cache could serve a previously stored response; bypassing reads while still storing could save private data for a subsequent request. Check upstream cache policy headers too, and avoid using `proxy_ignore_headers` in ways that accidentally ignore security directives.

### 4.6. Testing User and Tenant Isolation

Create two test identities with distinct content:
1. User A calls the private endpoint with Authorization/cookie A.
2. Verify the backend returns marker A and the response is not cached.
3. User B calls the same URL with Authorization/cookie B.
4. Verify the backend returns marker B.
5. User A calls again and still receives marker A.
6. Requests without credentials must be rejected by the auth layer.

PASS when A's response is never served to B or vice versa, and logs show cache bypass/no-cache matching policy. Checking status 200 alone is insufficient; compare body/markers and backend identity.

### 4.7. Testing Cache-Control, Set-Cookie, and Vary

Nginx cache honors upstream response headers such as `Cache-Control`, `Expires`, `Set-Cookie`, `Vary`, and `X-Accel-Expires`. Have the test backend return in turn:
- `Cache-Control: public, max-age=60`.
- `Cache-Control: private` or `no-store`.
- `Set-Cookie`.
- `Vary: Accept-Language`.
- `Vary: *`.

Observe whether the response caches, its effective TTL, and key variants. Do not assume `proxy_cache_valid` caches every response regardless of upstream directives; nor disable handling of these headers without assessing risks. When responses carry `Set-Cookie` or private data, verify an explicit caching policy before allowing sharing.

### 4.8. Testing EXPIRED, Revalidation, and Stale

Configure a short TTL in the lab to test:
- First request MISS, subsequent HIT.
- Wait past TTL then call again: observe EXPIRED and upstream call.
- If upstream supports `ETag`/`Last-Modified`, check revalidation and `REVALIDATED` status where appropriate.
- When upstream temporarily fails, verify `proxy_cache_use_stale` serves stale only for permitted conditions.
- If using background updates, confirm stale is served during the update and the next request receives the fresh object.

Example stale policy:

~~~nginx
proxy_cache_use_stale error timeout updating
    http_500 http_502 http_503 http_504;
proxy_cache_background_update on;
proxy_cache_revalidate on;
~~~

Stale responses improve availability yet do not fit every dataset. Never serve stale responses for balances, permissions, or freshness-critical data unless business rules permit it. Test TTLs, stale windows, and contents returned after upstream recovery.

### 4.9. Testing Cache Stampede and Cache Lock

When many clients concurrently request a newly expired key, multiple requests may hit the upstream simultaneously without coordination. With `proxy_cache_lock on`, one request fetches the object while others wait or follow lock timeout policies.

Set up a slow backend endpoint, clear/cool the key in the lab, and send concurrent requests to the same URL. Observe:
- How many requests the backend receives.
- How long requests wait on the cache lock.
- Whether response statuses/bodies match.
- Whether `proxy_cache_lock_timeout` and `proxy_cache_lock_age` let requests fall through to the upstream separately.

Do not use cache locks to mask an excessively slow backend; monitor both client and upstream latency.

## 5. Testing CORS

### 5.1. What Problem Does CORS Solve?

CORS is a browser mechanism controlling whether JavaScript from one origin may read responses from another origin. An origin consists of scheme, host, and port. For example, `https://app.test.example` and `https://api.test.example` are two different origins even though they share the root domain.

CORS is neither authentication nor authorization:
- CORS does not verify who the user is.
- CORS does not block non-browser clients; curl or server-to-server clients can still send requests.
- CORS primarily decides whether a browser permits scripts to read cross-origin responses.
- Backends must still enforce identity authentication and data authorization.

### 5.2. Simple Requests and Preflight

Certain cross-origin requests can be sent without preflight if they meet Fetch/CORS conditions. Requests using methods/headers/content types outside the simple group trigger browsers to send an OPTIONS preflight first.

Preflight typically includes:
- `Origin`: origin of the page calling the API.
- `Access-Control-Request-Method`: method the browser intends to use.
- `Access-Control-Request-Headers`: list of headers the actual request intends to send.

The server must respond with appropriate `Access-Control-*` headers. If preflight is not accepted, the browser usually skips sending the actual request.

### 5.3. Configuring an Origin Allowlist

Use `map` in the `http` context to echo back only allowed origins:

~~~nginx
http {
    map $http_origin $cors_allow_origin {
        default "";
        "~^https://app\.test\.example$"   $http_origin;
        "~^https://admin\.test\.example$" $http_origin;
    }

    server {
        listen 443 ssl;
        server_name api.test.example;

        location /api/ {
            if ($request_method = OPTIONS) {
                return 204;
            }

            add_header Access-Control-Allow-Origin $cors_allow_origin always;
            add_header Access-Control-Allow-Methods "GET, POST, PUT, DELETE, OPTIONS" always;
            add_header Access-Control-Allow-Headers "Authorization, Content-Type, X-Request-ID" always;
            add_header Access-Control-Max-Age 600 always;
            add_header Vary Origin always;

            proxy_pass http://api_backend;
        }
    }
}
~~~

`map` populates ACAO only when `Origin` matches the allowlist. For unmatched origins, the variable is empty so `Access-Control-Allow-Origin` is omitted. OPTIONS returns 204 in this example; disallowed origins still receive no valid ACAO, so browsers block JavaScript from proceeding with the cross-origin flow.

This example is a testing skeleton, not a complete policy for every application. Verify actual methods/headers, authentication, cookies, and `add_header` inheritance in the full configuration.

### 5.4. Testing Preflight with curl

~~~bash
curl -i -X OPTIONS https://api.test.example/api/items \
  -H 'Origin: https://app.test.example' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization,content-type,x-request-id'
~~~

For an allowed origin, verify:
- Preflight status succeeds per policy, e.g., 204.
- `Access-Control-Allow-Origin` matches `https://app.test.example` exactly.
- `Access-Control-Allow-Methods` includes `POST`.
- `Access-Control-Allow-Headers` allows `Authorization`, `Content-Type`, and `X-Request-ID`.
- `Access-Control-Max-Age` matches the intended cap.
- `Vary: Origin` is present so intermediate caches do not serve CORS responses to the wrong origin.

If the browser sends a requested header outside the allowlist, preflight must not allow that header. Do not blindly reflect arbitrary `Access-Control-Request-Headers` values from clients.

### 5.5. Testing Disallowed Origins

~~~bash
curl -i -X OPTIONS https://api.test.example/api/items \
  -H 'Origin: https://evil.test.invalid' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization'
~~~

Outcomes to verify:
- No valid ACAO for unknown origins.
- Unknown origins are not reflected into the response.
- Browsers do not send the actual request after a failed preflight.
- API still enforces authentication/authorization independently if called directly by non-browser clients.

An OPTIONS 204 response does not by itself mean CORS is allowed. Browsers inspect the `Access-Control-*` headers to decide whether to proceed.

### 5.6. Testing Actual Requests

Send a request with `Origin`:

~~~bash
curl -i https://api.test.example/api/items \
  -H 'Origin: https://app.test.example'
~~~

Verify the actual response also carries the matching `Access-Control-Allow-Origin`. Adding CORS headers only to OPTIONS while forgetting GET/POST responses is a common mistake: preflight passes yet JavaScript still cannot read the actual response.

Also run a browser test:
1. Open a page on `https://app.test.example`.
2. Call the API on `https://api.test.example`.
3. Inspect Network to verify both OPTIONS and actual requests appear.
4. Check Console and response headers.
5. Repeat from a disallowed origin.

### 5.7. Testing Credentials and Cookies

If the browser sends credentials such as cookies or HTTP authentication:
- Response must include `Access-Control-Allow-Credentials: true`.
- `Access-Control-Allow-Origin` must be a specific origin, never `*`.
- Cookies must satisfy `Domain`/`Path`/`Secure`/`SameSite` and browser third-party cookie rules.
- Frontend must enable credentials mode, e.g., `fetch(..., { credentials: "include" })`.

Example response headers for credentialed requests:

~~~nginx
add_header Access-Control-Allow-Origin $cors_allow_origin always;
add_header Access-Control-Allow-Credentials "true" always;
add_header Vary Origin always;
~~~

Never return `Access-Control-Allow-Credentials: true` alongside `Access-Control-Allow-Origin: *`. With dynamic allowlists, confirm the exact origin echoed and that `Vary: Origin` is preserved. CORS does not replace backend session/token validation.

### 5.8. Testing CORS Combined with Authentication

OPTIONS preflight requests generally do not carry cookies/Authorization the way actual requests do, so auth middleware can accidentally return 401 on OPTIONS. Check:
- OPTIONS is handled before the auth gate when policy requires.
- Actual GET/POST requests still enforce authentication.
- Unknown origins receive no ACAO even if preflight returns 204.
- No private routes are accidentally opened just by letting OPTIONS through.
- Auth service is not invoked on preflight if the design does not require it.

One pattern answers OPTIONS in the appropriate location before applying `auth_request`, while ensuring preflight responses advertise only permitted methods/headers/origins. Test direct non-browser requests as well to prove the backend still enforces authentication.

### 5.9. Vary and Intermediate Caches

If CORS responses vary by `Origin`, intermediate HTTP caches must know the response depends on `Origin`. Include `Vary: Origin` and test whether CDNs/shared caches honor `Vary`. If preflight OPTIONS responses are also cached, responses may depend further on `Access-Control-Request-Method` and `Access-Control-Request-Headers`; configure `Vary`/cache keys accordingly or avoid caching preflight in shared caches.

Test CORS on both cache HIT and cache MISS. A response cached with ACAO for origin A must never serve ACAO for origin B. Caching and CORS must be tested together as a single integrated system.

### 5.10. Note on add_header Inheritance

In Nginx, `add_header` in a lower context follows inheritance rules: parent `add_header` directives are inherited only if the current context declares no `add_header` directives at all. Adding CORS headers inside a `location` can stop security headers declared at the `server` level from being inherited as expected.

Inspect actual responses after every edit. When security headers are needed across many locations, structure shared includes consistently and check version support for `add_header_inherit` if you intend to use it. Never assume a header in a parent config automatically appears in every response.

## 6. Testing Authentication

### 6.1. Distinguishing Authentication and Authorization

- **Authentication:** verifying identity, e.g., Basic Auth, session cookies, bearer tokens, or external identity providers.
- **Authorization:** deciding which actions an identity may perform on a resource.
- **Access control in Nginx:** can block by IP, method, path, or `auth_request` subrequest results; backends must still enforce business-level authorization.

Tests must confirm requests are rejected at the intended layer and the backend never receives requests when the edge denies them. Nginx proxying a request to the backend and the backend returning 401 is a different flow from Nginx blocking before proxying.

### 6.2. Testing Basic Auth

Lab configuration:

~~~nginx
server {
    listen 443 ssl;
    server_name proxy.test.example;

    location /private/ {
        auth_basic "Restricted area";
        auth_basic_user_file /etc/nginx/.htpasswd;
        proxy_pass http://app_backend;
    }
}
~~~

Password files should be generated with an appropriate tool like `htpasswd` using a hash scheme supported by Nginx/OpenSSL. Never store plaintext passwords or commit credential files to repositories. Basic Auth is safe to transmit only over TLS; never use it over public plain HTTP.

### 6.3. Testing Allow and Deny for Basic Auth

Run these cases:

~~~bash
# Without credentials
curl -si https://proxy.test.example/private/report

# With valid credentials of a lab account
curl -si -u labuser:lab-password https://proxy.test.example/private/report

# With wrong credentials
curl -si -u labuser:wrong-password https://proxy.test.example/private/report
~~~

Expected outcomes:
- Missing credentials: 401 with `WWW-Authenticate`.
- Valid credentials: request proxied to backend, returns application response.
- Wrong credentials: 401; backend never receives the private request.

Never put real passwords in scripts, CI logs, or shell history. Use test-runner secret injection and least-privilege lab accounts.

### 6.4. Testing auth_request

With an external auth service, Nginx can send a subrequest to a verification endpoint before proxying the main request:

~~~nginx
location /private/ {
    auth_request /_auth;
    auth_request_set $auth_user $upstream_http_x_authenticated_user;
    proxy_set_header X-Authenticated-User $auth_user;
    proxy_pass http://app_backend;
}

location = /_auth {
    internal;
    proxy_pass http://auth_backend/verify;
    proxy_pass_request_body off;
    proxy_set_header Content-Length "";
    proxy_set_header X-Original-URI $request_uri;
    proxy_set_header X-Original-Method $request_method;
    proxy_set_header Authorization $http_authorization;
    proxy_set_header Cookie $http_cookie;
}
~~~

Endpoint `/_auth` is marked `internal` so clients cannot call it directly by URL. The auth service returns 2xx to allow, 401 or 403 to deny; other statuses are typically treated as auth errors and can fail the main request. Verify the `auth_request` module is compiled into Nginx with `nginx -V` and check the exact endpoint/method expected by the auth service.

### 6.5. Testing Auth Subrequest States

| Auth service outcome | Expected outcome on main request |
|---|---|
| 2xx | Allow request to proceed to backend |
| 401 | Reject; client must authenticate |
| 403 | Reject; identity lacks permission |
| 5xx or timeout | Treat as auth dependency error; must not silently allow through |

Run tests with valid tokens, invalid signatures, expired tokens, missing tokens, revoked sessions, and unavailable auth service. Cross-check:
- Status received by client.
- Number of times auth service was called.
- Whether backend received the request.
- Whether identity headers were forwarded properly.
- Whether error logs distinguish auth denials from auth service failures.

Never configure fail-open on private endpoints without an explicit threat model and approved business decision. When the auth service is down, fail-closed protects data better though it reduces availability; design dependencies and alerts accordingly.

### 6.6. Testing Public Paths and Bypasses

If public endpoints like `/health` or static assets exist, disable auth only at the exact intended locations:

~~~nginx
location = /health {
    auth_basic off;
    auth_request off;
    return 200 "ok";
}

location /private/ {
    auth_basic "Restricted";
    auth_basic_user_file /etc/nginx/.htpasswd;
    proxy_pass http://app_backend;
}
~~~

Test:
- `/health` is accessible per policy.
- `/private/report` still requires credentials.
- `/private/../health`, encoded paths, trailing slashes, and near-match paths create no bypass.
- Rewrites/internal redirects do not accidentally route private requests into public locations.

Do not use broad `if` conditions or ambiguous prefixes to open routes. Check location matching and normalization with `nginx -T` alongside live requests.

### 6.7. Testing Combined Auth and Cache

For private responses, do not share caches across users by default. Have two users request the same URI and verify bodies/identities never leak across users. If caching authenticated responses is genuinely required, key the cache on the verified identity and tightly control storage, TTL, and invalidation.

Never use raw bearer tokens or session IDs as metric labels. When considering per-user caching, evaluate data sensitivity, cache read permissions, logout/revocation, invalidation, and token rotation. Bypass/no-cache for requests carrying `Authorization` or session cookies is usually safer.

### 6.8. Authentication Regression Matrix

| Test | Input | What to verify |
|---|---|---|
| No credential | No Authorization/cookie | 401 or policy deny |
| Invalid credential | Wrong password/token | 401; backend receives no private request |
| Expired credential | Expired token/expired session | Denied per policy |
| Revoked session | Logged-out/revoked session | Denied; no stale auth cache reused |
| Valid identity | Valid credentials | Allowed and right identity forwarded |
| Insufficient permission | Valid user lacking permissions | 403 or backend authorization deny |
| Auth service unavailable | Timeout/5xx | Fail-closed or approved policy |
| Public endpoint | Intended health/static route | Only intended endpoints public |
| Private endpoint variants | Encoded paths, trailing slashes, other methods | No bypass |
| CORS preflight | Unauthenticated OPTIONS | Preflight per policy; actual request still requires auth |

## 7. Testing Rate Limiting and Connection Limiting

### 7.1. Distinguishing Rate Limiting and Connection Limiting

- **Rate limiting** caps request velocity by key, e.g., requests per second per client IP.
- **Connection limiting** caps concurrent connections/requests by key.
- A client can send many sequential requests at high rate with few concurrent connections; conversely, a few slow requests can hold many connections open even at a low request rate.

Never use `limit_conn` as a substitute for `limit_req` or vice versa. Choose the limit type according to the resource being protected: request processing rate, worker connections, upstream capacity, or backend concurrency.

### 7.2. Sample limit_req and limit_conn Configuration

Declare zones in the `http` context:

~~~nginx
http {
    limit_req_zone $binary_remote_addr
        zone=per_ip_rate:10m
        rate=5r/s;

    limit_conn_zone $binary_remote_addr
        zone=per_ip_conn:10m;

    server {
        listen 80;
        server_name proxy.test.example;

        location /api/ {
            limit_req zone=per_ip_rate burst=10 nodelay;
            limit_req_status 429;

            limit_conn per_ip_conn 20;
            limit_conn_status 429;

            proxy_pass http://api_backend;
        }
    }
}
~~~

In the example:
- `limit_req_zone` creates a shared memory zone named `per_ip_rate`, with a base rate of 5 requests/second per key.
- `burst=10` allows a burst of excess requests above the base rate to be handled per queue/burst policy.
- `nodelay` lets requests within the burst forward immediately instead of delaying them to smooth the rate.
- `limit_conn_zone` tracks active connection counts per key; `limit_conn` sets the concurrency cap.
- `limit_req_status` and `limit_conn_status` set the status returned when throttled; the example uses 429.

Values `5r/s`, `burst 10`, and `20` connections are illustrative only. Select keys, rates, bursts, and concurrency based on legitimate client patterns, backend capacity, and SLOs.

### 7.3. Understanding burst, delay, and nodelay

`limit_req` uses a leaky bucket algorithm to smooth request rates:
- Requests within the base rate are processed normally.
- Requests exceeding the rate yet within `burst` can be delayed to match the rate.
- Requests exceeding both rate and burst are rejected.
- With `nodelay`, requests within `burst` execute immediately; consumed burst tokens still affect subsequent request acceptance until the bucket drains.

Thus, `burst=10 nodelay` does not grant 10 free requests/second indefinitely. It lets a short spike pass immediately, after which the bucket still needs time to recover. Test with timed request sequences rather than firing one burst and concluding.

### 7.4. Testing Below and Above the Rate

Use a lab endpoint capable of receiving rapid requests:

~~~bash
# Send a single request
curl -si https://proxy.test.example/api/ping

# Send a sequence of requests to observe status and delay
for i in $(seq 1 30); do
  curl -sS -o /dev/null -w '%{http_code} %{time_total}\n' \
    https://proxy.test.example/api/ping
done
~~~

Outcomes to observe:
- Requests below threshold return the application status.
- Requests inside burst may show delay if `nodelay` is not used.
- Requests exceeding burst are rejected with the configured status, e.g., 429.
- After waiting for the bucket to recover, valid requests are accepted again.

### 7.5. Testing Dry-Run Before Enforcing

Nginx supports dry-run mode for request rate limiting in supporting versions:

~~~nginx
http {
    limit_req_zone $binary_remote_addr zone=per_ip_rate:10m rate=5r/s;

    server {
        location /api/ {
            limit_req zone=per_ip_rate burst=10;
            limit_req_dry_run on;
            limit_req_status 429;
            proxy_pass http://api_backend;
        }
    }
}
~~~

In dry-run mode, requests that would have been delayed/rejected are recorded in dry-run state without actually being throttled. Use logs or `$limit_req_status` to evaluate false positives on live traffic before turning on enforcement. Check that your Nginx version supports this directive.

Once thresholds stabilize:
1. Disable dry-run in a reviewed change.
2. Monitor 429s, delays, backend load, and client retries.
3. Tune rate/burst if legitimate client groups are throttled by mistake.
4. Keep dashboards to detect shifting traffic patterns.

### 7.6. Testing limit_conn with Slow Requests

To test concurrency, use a backend endpoint that deliberately pauses a few seconds before replying. Send concurrent requests with the same key:
- Requests up to the threshold are accepted.
- Requests exceeding the concurrency cap receive `limit_conn_status`.
- As running requests finish, slots free up and new requests are accepted.

Nginx begins counting a connection only after reading the request headers. Send requests with complete headers to a slow endpoint; do not confuse connections slowly sending headers with requests counted against `limit_conn`.

Do not use a fast sequential loop to verify `limit_conn`; that mostly tests request rate. Use concurrency tools like `hey`, `wrk`, or `k6` while observing active connections, backend request counts, and access logs.

### 7.7. Understanding HTTP/2, HTTP/3, and Keepalive

`limit_conn` counts concurrent requests per Nginx's semantics; over HTTP/2 and HTTP/3, each concurrent request counts as a separate connection for this limit. Hence, a single multiplexed TCP/TLS connection can consume multiple `limit_conn` slots simultaneously.

Keepalive keeps connections idle between requests, whereas `limit_conn` does not merely count `ESTABLISHED` TCP sockets. Test on the actual protocol clients use and check documentation for your Nginx version.

### 7.8. Testing Shared Zones and Multiple Replicas

Shared memory zones are shared among workers of a single Nginx instance, not automatically synchronized across independent Nginx instances/pods. If a load balancer spreads a client across three replicas, each replica maintains its own counter; aggregate throughput can exceed a single replica's configured rate.

Test:
- Pinning the same client to a single fixed replica if possible.
- Sending through the load balancer across multiple replicas.
- Comparing zone states and total requests reaching the backend.
- Clarifying whether the desired rate limit is per-instance or global.

If cluster-wide quotas are required, use a distributed rate-limiting mechanism/shared service or a gateway supporting global policies. Never describe a local `limit_req_zone` as a global quota.

## 8. Testing Client IP and Limit Scope

### 8.1. Why Can IP-Based Rate Keys Fail Behind a Proxy?

If Nginx sits behind a CDN or load balancer, default `$remote_addr` may be the fronting proxy's IP. When keying on `$binary_remote_addr`, many clients collapse into one bucket unless Real IP is properly configured.

Conversely, trusting `X-Forwarded-For` from every source lets clients spoof IPs to evade limits. Trust headers/PROXY protocol only from proxies verified by network path and exact CIDRs.

### 8.2. Trusted Proxy Example

~~~nginx
http {
    set_real_ip_from 192.0.2.0/24;
    set_real_ip_from 2001:db8:100::/48;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    limit_req_zone $binary_remote_addr
        zone=per_client:10m
        rate=10r/s;
}
~~~

CIDRs in the example are documentation ranges for illustration; substitute real proxy addresses. Never add broad public ranges or networks outside your control. If the load balancer uses PROXY protocol, configure listeners and Real IP for that protocol instead of assuming `X-Forwarded-For`.

### 8.3. Testing Spoofing and Client Identity

Run three cases:
1. Direct client from an untrusted network sending forged `X-Forwarded-For: 198.51.100.10`.
2. Client traversing a trusted load balancer that sets/appends headers per policy.
3. Two distinct clients traversing the same LB and calling the rate-limited endpoint.

PASS when:
- Forged headers from direct clients fail to change the identity Nginx trusts.
- Proxied clients are identified accurately from the trusted proxy chain.
- Two genuinely different clients get separate buckets if policy is per-client.
- A client cannot arbitrarily pick another IP to evade rate limits.

Log `$remote_addr` and `$realip_remote_addr` when investigating, ensuring logs capture no sensitive data outside operational needs.

### 8.4. Testing Multiple Nginx Replicas

Shared zones are not shared across independent Nginx pods. With N replicas, theoretical total quota scales by instance count if traffic balances evenly and each replica shares the same config. Actual behavior also depends on sticky routing, load balancing, and each instance's bucket state.

Test all of:
- Pinning requests to one replica.
- Distributing through Service/load balancer.
- Scaling replica count in the lab.
- Restarting one replica and watching bucket reset/reinitialization.
- Sending bursts from one client across multiple replicas.

If requirements mandate a system-wide quota per user/API key, consider a distributed-state rate-limit service or global-quota gateway. Never treat local shared memory as a cluster-wide shared counter.

## 9. Integration Testing Across Cache, CORS, Auth, and Rate Limits

### 9.1. Why Must Combinations Be Tested?

Features may work in isolation yet clash inside the same location:
- Caching may return another origin's/user's response if keys and `Vary` are wrong.
- Auth may block OPTIONS before the browser sends the actual request.
- Rate limits may reject preflight or prevent browsers from reading 429 errors if CORS headers are missing.
- Caching may keep serving responses after a user logs out or loses permissions.
- Misconfigured Real IP may lump many clients into one rate bucket.

### 9.2. Integration Matrix

| Combination | Test | PASS condition |
|---|---|---|
| Cache + auth | User A and B call same private URI | No body/identity sharing; private responses bypass/no-cache |
| Cache + CORS | Origin A and B call same public URI | Accurate ACAO per origin; cache never serves wrong origin; `Vary` preserved |
| CORS + auth | OPTIONS then actual request | Preflight valid; actual request still requires credentials |
| CORS + rate limit | Request returns 429 | Browser from allowed origin can read error response per policy |
| Auth + rate limit | Send multiple bad credentials | Rate policy shields auth/backend; leaks no auth details |
| Real IP + rate limit | Multiple clients behind same LB | Buckets keyed by verified client, not LB IP |
| Cache + stale + auth | Upstream/auth service errors | No stale private responses served outside policy |
| All together | Public cache, private auth, CORS allowlist, and rate limit | No bypasses, data leaks, or conflicting statuses/headers |

### 9.3. Testing CORS on Error Responses

Browsers need to read cross-origin responses per policy even when the API returns errors such as 401, 403, 429, or 5xx. If CORS headers are added only for 2xx statuses, the frontend may see only a generic CORS error instead of the real status.

Use `add_header ... always` for headers required on error responses and verify:
- 401 from auth layer has ACAO for allowed origins.
- 403 authorization deny has ACAO for allowed origins.
- 429 from `limit_req`/`limit_conn` has ACAO for allowed origins.
- 502/504 has ACAO when returned by Nginx.
- Disallowed origins still receive no valid ACAO.

Never add `Access-Control-Allow-Origin: *` just to let the frontend read errors. Continue enforcing the same allowlist and credential rules as on success responses.

### 9.4. Testing Preflight and Rate Limiting

Determine whether `limit_req` applies to OPTIONS. If browsers emit frequent preflights due to low `Access-Control-Max-Age` or varying request headers, preflight traffic can drain rate buckets. Verify:
- Valid OPTIONS handled per policy.
- Unknown origins granted no CORS rights.
- Actual requests still subject to rate limits.
- 429 responses carry CORS headers for allowed origins.
- Changing method or path creates no rate-limit bypass.

If excluding OPTIONS from rate limits, do so only after evaluating preflight abuse potential and resource caps. CORS preflight is not authentication; never permit actual requests simply because OPTIONS succeeded.

### 9.5. Testing Cache After Logout or Permission Revocation

1. User A authenticates and calls a private endpoint.
2. Perform logout or revoke the session.
3. Re-call the same URI with the old session.
4. Call the same URI from User B.
5. Observe cache status, auth service, and backend.

PASS when a revoked session does not continue receiving private content via a cache HIT. When private responses are uncached, post-logout requests must hit the auth gate and be rejected. If identity-keyed caching is used, test invalidation and TTL per security requirements.

## 10. Logs, Results, and Failure Diagnosis

### 10.1. Access Logs for Testing

You can define a dedicated format in the `http` context correlating status, cache, and limit states:

~~~nginx
http {
    log_format feature_test
        'time=$time_iso8601 '
        'request_id=$request_id '
        'host=$host uri="$uri" method=$request_method '
        'status=$status request_time=$request_time '
        'cache=$upstream_cache_status '
        'upstream_status="$upstream_status" '
        'limit_req=$limit_req_status '
        'limit_conn=$limit_conn_status';

    access_log /var/log/nginx/feature-test.log feature_test;
}
~~~

Limit status variables depend on module/version. Confirm your Nginx build supports them and the log format sits in the right context. Never use request IDs, full URLs with IDs, tokens, cookies, or raw Authorization as metric labels. If logging `Origin` to investigate CORS, cap retention and avoid turning arbitrary origins into high-cardinality labels.

### 10.2. Reading Logs and Correlating with the Backend

For each test case, record:
- Test ID and timestamp.
- Host, route template, method, and status.
- Cache status.
- Upstream address/status and timing if proxied.
- Limit request/connection status.
- Auth service decision.
- Backend hit count and test identity.
- Origin/preflight headers if testing CORS.
- Response body marker and timing.

Do not assume a cache HIT merely because `upstream_status` is empty; the request may have been blocked by auth or answered internally by Nginx. Cross-check cache status and response body.

### 10.3. Common Troubleshooting Matrix

| Symptom | Possible cause | Investigation path |
|---|---|---|
| Cache always MISS | Response ineligible, TTL/key changing, bypass/no-cache active | Check cache status, upstream `Cache-Control`, `Set-Cookie`, `Vary`, and key |
| Cache always HIT with stale content | Long TTL, stale policy, or cache key missing component | Check TTL, key, stale policy, and backend marker |
| User A gets User B's response | Private cache shared, key missing identity, or broken bypass/no-cache | Disable private caching, inspect key, test user isolation |
| CORS preflight returns 401 | Auth runs before OPTIONS handler | Inspect location/`auth_request` and test OPTIONS alone |
| Preflight passes yet browser reports CORS error | Actual response missing ACAO or header/method mismatch | Inspect actual response in Network tab |
| CORS fails only on 401/429/5xx | Headers omitted on error statuses | Check `always` and `add_header` inheritance |
| Credentialed CORS rejected by browser | ACAO is wildcard or credentials/cookie policy wrong | Use specific origin, check credentials and cookies |
| All clients hit 429 together | Rate key sees CDN/LB IP | Check Real IP and trusted proxies |
| Clients easily bypass rate limit | Trusting `X-Forwarded-For` outside trust boundary | Trust only proxy CIDRs and block direct origin paths |
| `limit_conn` misses concurrency | Test runs sequentially or endpoint too fast | Use slow endpoint and true concurrency |
| Auth request returns 500 | Auth service error, missing module, or wrong subrequest | Check module, endpoint, timeout, and auth logs |
| Multiple replicas allow higher total rate | Zone shared only within one instance | Evaluate per-instance/global quotas and distributed solutions |

### 10.4. Checking Configuration Before and After Changes

~~~bash
sudo nginx -t
sudo nginx -T
nginx -V
~~~

- `nginx -t`: checks syntax and referenced file accessibility.
- `nginx -T`: prints effective configuration after includes; verify which directives actually apply in each location.
- `nginx -V`: shows version and build options/modules.

After reloading, re-run smoke tests for public routes, private routes, CORS preflight, cache MISS/HIT, and rate-limit thresholds. Never rely solely on reload exit status to conclude features work.

## 11. Running Regression Tests

### 11.1. Execution Order

A regression run can follow this sequence:
1. Capture baseline config, Nginx version, upstream topology, and test data.
2. Run `nginx -t`; confirm zero configuration errors.
3. Run public/private route smoke tests and record status/body.
4. Test caching independently: MISS, HIT, bypass, private responses, and expiry.
5. Test CORS: allowlist, denied origin, preflight, actual requests, and credentials in a browser.
6. Test authentication: missing/wrong/expired/valid/revoked credentials and auth service failure.
7. Test rate/connection limits: below rate, burst, over threshold, recovery, and multiple replicas.
8. Run combined cache + CORS + auth + rate limit tests.
9. Inspect logs, compare backend hit counts, and confirm zero data leaks.
10. Save results, configuration, and PASS/FAIL decision.

### 11.2. Cache Smoke Test

~~~bash
curl -si https://proxy.test.example/public/catalog
curl -si https://proxy.test.example/public/catalog
curl -si "https://proxy.test.example/public/catalog?variant=blue"
curl -si "https://proxy.test.example/public/catalog?variant=red"
~~~

Record `X-Cache-Status`, body marker, and backend hit count. When a response is not permitted to cache, document why and verify BYPASS/no-cache per policy.

### 11.3. CORS and Auth Smoke Test

~~~bash
curl -i -X OPTIONS https://api.test.example/api/items \
  -H 'Origin: https://app.test.example' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization,content-type'

curl -i https://api.test.example/api/items \
  -H 'Origin: https://app.test.example'

curl -si https://proxy.test.example/private/report
curl -si -u labuser:lab-password https://proxy.test.example/private/report
~~~

After the curl commands, open the lab frontend in a browser and repeat the actual cross-origin request. Verify the browser reads the response when the origin is valid and blocks script access when disallowed. Use lab accounts, never production credentials.

### 11.4. Rate and Concurrency Smoke Test

~~~bash
hey -n 100 -c 20 https://proxy.test.example/api/ping
~~~

Start with low request/concurrency counts in the lab, then ramp up. Record status distribution, latency, requests reaching the backend, limit statuses, and resources. For `limit_conn`, target an endpoint that holds requests open long enough for concurrent requests to genuinely overlap.

### 11.5. Test Results to Archive

| Field | Example value |
|---|---|
| Test ID | `CACHE-01`, `CORS-03`, `AUTH-02`, `LIMIT-04` |
| Environment/version | lab, Nginx version, controller image |
| Route/host | route template and virtual host |
| Input | Origin, method, cookie/token test identity, request rate |
| Expected | Status, headers, body marker, cache/limit state |
| Actual | Client-observed outcome |
| Backend evidence | Hit count, auth decision, identity |
| Log evidence | Request ID, cache status, upstream/limit status |
| Result | PASS/FAIL/BLOCKED |
| Notes | Discrepancies, root cause, owner, and follow-up |

Never archive plaintext passwords, tokens, cookies, or private data in test reports. Use test identities and redact secrets before attaching logs.

## 12. Pre-Release Checklist

### 12.1. Cache

1. Does the cache key distinguish host, URI/query, and every factor altering the response?
2. Are GET/HEAD the cached methods per policy; are other methods excluded?
3. Do private responses, `Authorization`, session cookies, and `Set-Cookie` bypass/no-cache properly?
4. Are `Cache-Control`, `Expires`, `Vary`, and `X-Accel-Expires` handled accurately?
5. Are MISS/HIT/BYPASS/EXPIRED/STALE observed and explainable?
6. Are TTL, stale windows, cache lock, and filesystem appropriate?
7. Were user/tenant isolation and post-logout/revocation behavior tested?

### 12.2. CORS

1. Does the origin allowlist match exact scheme/host/port without reflecting arbitrary origins?
2. Does preflight allow only required methods/headers and return expected status/headers?
3. Do actual responses also include CORS headers?
4. Do 401/403/429/5xx responses include CORS headers per policy?
5. Do credentialed requests return a specific origin, never a wildcard?
6. Is `Vary: Origin` preserved and tested across intermediate caches?
7. Did browser tests confirm behavior rather than relying on curl alone?
8. Does OPTIONS coordinate cleanly with auth and rate limits?

### 12.3. Authentication

1. Were missing, invalid, expired, revoked, and valid credentials all tested?
2. Do 401/403 and `WWW-Authenticate` match the mechanism?
3. Does the backend receive zero requests rejected by Nginx/auth service?
4. Are auth service timeouts/5xx handled per approved fail-open/fail-closed policy?
5. Are only exact public paths open; do encoded paths/rewrites create no bypass?
6. Does caching never resurrect responses after logout/revocation?
7. Are secrets/passwords/tokens kept out of logs and test reports?

### 12.4. Rate and Connection Limiting

1. Does the key reflect the real client/user behind CDNs/load balancers?
2. Are trusted proxy CIDRs and Real IP verified?
3. Were rate, burst, `nodelay`/`delay`, and connection thresholds tested?
4. Was dry-run used before enforcing where needed?
5. Are 429s returned and logged properly?
6. Does the backend receive zero edge-rejected requests?
7. Were HTTP/2/HTTP/3 and slow requests tested for concurrency?
8. Is per-instance vs. global shared zone scope well understood?
9. Was recovery verified after buckets/connection slots drained?

### 12.5. Regression and Operations

- Config passed `nginx -t`; diff reviewed.
- Smoke tests run post-reload/deploy.
- Access/error logs provide diagnostic detail without leaking secrets.
- Dashboards surface cache status, CORS errors, auth outcomes, 429s, and backend health.
- Tests executed inside labs or approved test windows.
- PASS/FAIL results and evidence archived for reproducibility.
- Rollback plan ready in case of cache leaks, auth bypasses, or mis-throttled traffic.

## 13. Practice Exercises and Self-Check

1. Distinguish cache `MISS`, `HIT`, `BYPASS`, `EXPIRED`, `STALE`, `UPDATING`, and `REVALIDATED`.
2. Design a cache key for a public API serving multiple hosts and query parameters.
3. Why can a cache key missing host or query string serve the wrong response?
4. Distinguish the roles of `proxy_cache_bypass` and `proxy_no_cache`.
5. Design a test proving User A's response is never returned to User B.
6. The backend emits `Cache-Control: private`/`no-store` or `Set-Cookie`; what must be checked before permitting caching?
7. Design a test separating Nginx proxy caching from browser caching.
8. Why test both cache HIT and MISS together with CORS?
9. What components make up an Origin? Why are two different subdomains two different origins?
10. Distinguish simple requests from preflight requests.
11. Write a curl command simulating an OPTIONS preflight with POST and an `Authorization` header.
12. Why can curl not replace browser CORS testing?
13. Why is a wildcard `Access-Control-Allow-Origin` invalid with credentialed CORS?
14. What does `Vary: Origin` protect when CORS responses traverse shared caches?
15. Why does CORS not replace authentication and authorization?
16. Distinguish Basic Auth and `auth_request`.
17. What do 2xx, 401, 403, and 5xx from an `auth_request` subrequest mean?
18. Design tests for expired tokens, revoked sessions, and auth service timeouts.
19. Why test public paths alongside encoded paths/trailing slashes to catch auth bypasses?
20. Distinguish `limit_req` and `limit_conn`.
21. Explain rate, burst, and `nodelay` using a concrete sequence of requests.
22. Why must a slow endpoint be used when testing `limit_conn`?
23. Why is `limit_req`'s shared memory zone not a global quota across multiple Nginx pods?
24. Why must trusted proxies be verified before using client IP as a rate key?
25. Build a regression plan combining caching, CORS, authentication, and rate limiting; specify expected results, log evidence, and PASS conditions.

Once complete, archive a test report containing **test ID**, **Nginx/controller version**, **route/host**, **input**, **expected/actual**, **cache status**, **CORS headers**, **auth decision**, **rate/connection outcome**, **backend evidence**, **log reference**, and **PASS/FAIL**. The goal is proving the configuration safeguards data and resources both under normal conditions and when requests are denied or load spikes.

## 14. References

- [NGINX proxy module — proxy cache](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [NGINX limit_req module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html)
- [NGINX limit_conn module](https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html)
- [NGINX auth_basic module](https://nginx.org/en/docs/http/ngx_http_auth_basic_module.html)
- [NGINX auth_request module](https://nginx.org/en/docs/http/ngx_http_auth_request_module.html)
- [NGINX headers module](https://nginx.org/en/docs/http/ngx_http_headers_module.html)
- [MDN: Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/CORS)
- [MDN: HTTP caching](https://developer.mozilla.org/en/docs/Web/HTTP/Caching)
- [Kubernetes Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/)
