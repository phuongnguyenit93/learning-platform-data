# Designing Error Pages and Fallback Strategies Without Hiding Root Failures

Nginx sitting in front of multiple backends can keep a system serving when an upstream slows down or fails. A website can display a clear error page instead of a raw message; an API can return consistent JSON; a proxy can try another backend or serve stale cached content for public assets. Yet an uncontrolled fallback config can easily cause harm: **returning HTTP 200 when the service is down**, wiping out 502/503/504 signals, hiding outages from monitoring, serving stale data silently, or retrying an already-executed transaction.

In the **Availability and Retries** section of the **NETWORK_PROXY_NGINX** module, this lesson focuses on **improving user experience while preserving root-cause diagnosability**. The concepts apply to Nginx as a web server, reverse proxy, virtual hosts/locations, load-balanced upstreams, TLS/HTTPS, caching, logging, and specialized endpoints such as WebSocket/gRPC.

After this lesson, you will be able to:

- Distinguish **Nginx-generated errors** from **upstream-returned error statuses**, alongside what the client ultimately receives.
- Use `error_page` and `proxy_intercept_errors` to customize **presentation body** without arbitrarily altering **HTTP semantics**.
- Design HTML error pages, JSON error responses, and backup upstream / stale-cache fallbacks for the right request types.
- Bound retries, prevent duplicate execution, and avoid fallback loops or data leaks.
- Log and emit enough metrics to expose real failures even when clients receive friendly error pages or valid cached content.
- Test 502, 503, 504, 404, 401, and 429 intentionally instead of lumping every error into "service under maintenance."

## 1. Pretty Error Pages and Fallback Strategies Are Two Different Functions

### 1.1. Three Goals That Must Not Be Blindly Traded Off

A solid design balances all three simultaneously:

| Goal | Example | Risk if done poorly |
|---|---|---|
| User experience | Clear `/50x.html` page, no stack traces shown | Error page returning 200 tricks browsers, bots, and monitors into thinking the app works |
| Service availability | Trying a backup upstream or serving verified cache | Repeat retries, overly stale data, masking primary backend failures |
| Observability & incident response | Preserving accurate status, logging upstream, request ID, cache state | Prolonged outage never triggers alerts because everything reports "200" |

**Principle:** if the backend cannot serve the request and the fallback is merely an **error notice**, the response must keep an appropriate error status. If a **backup service genuinely fulfills the request** with valid results, a 2xx response is appropriate while recording that the primary upstream failed. If serving **stale cache**, HTTP 200 can be legitimate for a valid cached representation, provided staleness bounds and incident metrics are tracked.

Not every error warrants fallback. For example, 400 (malformed request), 401 (unauthenticated), 403 (forbidden), 404 (missing resource), and 429 (rate-limited) should normally be handled specifically rather than converted into 503 or a generic "system error" page.

### 1.2. Response Origins Can Change Along the Path

~~~mermaid
flowchart TD
    A["Client sends request"] --> B["Nginx selects server/location"]
    B --> C{"Did Nginx reject or serve locally?"}
    C -->|"Yes"| D["Nginx response / local error_page"]
    C -->|"No"| E["Select upstream or cache"]
    E --> F{"Valid cache?"}
    F -->|"HIT"| G["Serve cached entry"]
    F -->|"MISS / revalidation needed"| H["Send request to upstream"]
    H --> I{"Upstream succeeded?"}
    I -->|"Yes"| J["Forward valid response"]
    I -->|"No"| K{"Valid retry/fallback available?"}
    K -->|"Yes"| L["Try backup upstream or stale cache"]
    K -->|"No"| M["Keep error status, serve safe error body"]
    D --> N["Log final status and observed cause"]
    G --> N
    J --> N
    L --> N
    M --> N
~~~

Conceptual diagram: caching, upstream selection, retries, and error interception are applied by Nginx across distinct phases/modules. Each request may go through multiple upstream attempts, switch locations via internal redirects, or be served entirely inside Nginx.

## 2. Which Error Codes Must Be Distinguished?

### 2.1. Meanings of 502, 503, and 504

| HTTP status | Typical meaning | Example in an Nginx system |
|---|---|---|
| `502 Bad Gateway` | Gateway received an invalid response or failed to communicate with a valid upstream | Backend refused connection, closed before sending valid headers, sent malformed headers |
| `503 Service Unavailable` | Service temporarily unavailable, e.g., overload or maintenance | Backend intentionally returns 503; Nginx intentionally returns 503 during maintenance |
| `504 Gateway Timeout` | Gateway did not receive a timely response from upstream | Exceeded configured connect or upstream data-wait timeout |

These are common interpretations, not automatic root-cause proofs from a single status code. Backends can **return 502 or 504 themselves**, while Nginx can also **generate** those codes on connect errors/timeouts. A 503 can likewise come from an upstream proxy ahead of Nginx or from the app. Check logs to confirm origin.

### 2.2. Do Not Turn User Errors into Infrastructure Errors

| Code | Common source | Show 50x page or use backup? |
|---|---|---|
| `400` | Malformed syntax / validation error | No; fix request or return suitable validation details |
| `401` | Missing or invalid credentials | No; preserve `WWW-Authenticate` when required by protocol |
| `403` | Unauthorized, ACL, or WAF block | No; never use fallbacks to bypass access control |
| `404` | Route or resource does not exist | Usually no; a custom 404 page is a separate UX |
| `408` | Timed out reading client request | Does not imply upstream failure |
| `429` | Rate limit exceeded | No; preserve rate-limit semantics and retry hints if present |
| `500` | Internal Nginx or backend error | May present a generic error body, while preserving root cause |
| `502/503/504` | Gateway / availability / timeout | Candidates for custom error bodies or bounded fallbacks |

Never configure `error_page 400 401 403 404 429 500 502 503 504 =200 /index.html;` merely so an SPA always renders. Returning 200 on 401/403 can also create security/caching bugs and blind monitoring systems.

### 2.3. Final Status Differs from Upstream Status

Example of a request trying two backends:

~~~text
GET /api/items
    Nginx → backend-A: 503 Service Unavailable
    Nginx → backend-B: 200 OK
    Nginx → client:    200 OK
~~~

Here `$status=200` is accurate because the final request succeeded; **A's failure must still remain observable** through `$upstream_status`, `$upstream_addr`, and metrics.

Conversely, if the backend returns 503 and Nginx swaps the body for custom HTML/JSON, final status **remains 503**. When a config uses `return 200` or `error_page ... =200` to override an error, final status becomes 200—such divergence must be intentional and justified, never accidental.

## 3. `error_page`: Swapping the Body While Preserving Original Status

### 3.1. Syntax and Key Principle

The `error_page` directive handles specified errors by internally routing to another URI:

~~~nginx
error_page 500 502 503 504 /50x.html;
~~~

Without the `=new_code` operator, when Nginx serves this error page, the response status **stays at the original error code** in standard behavior. For example, a 502 error displays the `50x.html` body while keeping `502 Bad Gateway`.

This satisfies both goals: users see a friendly message while automated clients and monitors receive the accurate HTTP status.

### 3.2. Static HTML Error Page with Access Controls

Example inside a `server` block:

~~~nginx
server {
    listen 8080;
    server_name app.example.test;

    # Lightweight error page independent of the main backend.
    error_page 500 502 503 504 /__errors/gateway.html;

    location = /__errors/gateway.html {
        internal;
        alias /srv/nginx-errors/gateway.html;
        default_type text/html;
        add_header Cache-Control "no-store" always;
        add_header X-Request-ID $request_id always;
    }

    location / {
        proxy_pass http://127.0.0.1:9000;
    }
}
~~~

Assuming `/srv/nginx-errors/gateway.html` **already exists**, the Nginx worker has read permission, and the path is deployed independently from the backend. The lesson does not create that file automatically; this is sample code for practicing in a separate environment.

How it works:

1. Client requests a route under `/` and Nginx forwards to the backend.
2. If Nginx hits a 502/504 calling the backend, `error_page` internally redirects to `/__errors/gateway.html`.
3. `internal` blocks clients from requesting that special path directly as a normal webpage.
4. `alias` serves a static file without needing the broken upstream to render the error page.
5. The response preserves the original error status, presenting a consistent body and request ID to help support teams correlate incidents.

**Important exception:** when the backend **returns a valid HTTP error response** like 503, having Nginx replace its body normally requires adding `proxy_intercept_errors on;` on the proxy location. The next section clarifies this difference.

### 3.3. Never Strip Status Codes with `=200` or `return 200`

A misleading configuration:

~~~nginx
# INAPPROPRIATE when trying to represent a failing backend:
error_page 502 503 504 =200 /index.html;
~~~

Even with the backend down, clients see HTTP 200 with an HTML body. Consequences:

- Status-only health checks falsely report the app is healthy.
- HTTP 5xx rate dashboards drop artificially while upstream is broken.
- Bots, search engines, or caches may index the error page as valid content.
- API clients/SDKs may attempt to parse HTML as JSON.
- Outages fail to trigger proper alerting chains.

Intentionally returning fallback 200 for **valid cached data** or a public degraded feature that still satisfies the API contract is a different case. Even then, document the fallback type, staleness limit, and monitor primary failures—never disguise an error notice as valid data.

### 3.4. Error-Page Failures Also Need a Clean Termination

If `gateway.html` itself is missing, Nginx can emit another error or fall into a confusing internal redirect loop. Therefore:

- Ensure error files are packaged/deployed with Nginx and readable by workers.
- Keep error pages minimal, avoiding JavaScript and assets hosted by the broken backend.
- Never `proxy_pass` an error page back to the same failing backend.
- Avoid pointing `error_page` to a URI whose handler redirects back to the same URI/error.
- Test error pages when both the backend and static asset stores are unreachable.

A user-friendly HTML error page typically shows a concise message, a retry hint where safe, and a support/request ID—never internal IPs, file paths, SQL stack traces, or credentials.

## 4. `proxy_intercept_errors`: Choosing Whether to Keep or Replace Upstream Bodies

### 4.1. Default Behavior

In most proxy configs, `proxy_intercept_errors` defaults to `off`:

~~~nginx
location /api/ {
    proxy_intercept_errors off;
    proxy_pass http://127.0.0.1:9000;
}
~~~

If the backend returns:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Retry-After: 30

{"error":"maintenance"}
~~~

Nginx normally passes status 503 and the JSON body straight to the client unless configured otherwise. This works well when the backend API already enforces clean error schemas, headers, and business logging.

### 4.2. Intercepting to Provide a Uniform Error Body

Config used strictly to replace bodies for selected statuses:

~~~nginx
server {
    listen 8080;
    server_name api.example.test;

    location /api/ {
        proxy_intercept_errors on;
        error_page 502 503 504 /__errors/api-unavailable.json;

        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;
        proxy_pass http://127.0.0.1:9000;
    }

    location = /__errors/api-unavailable.json {
        internal;
        alias /srv/nginx-errors/api-unavailable.json;
        default_type application/json;
        add_header Cache-Control "no-store" always;
        add_header X-Request-ID $request_id always;
    }
}
~~~

Assume the file content looks like:

~~~json
{
  "error": "upstream_unavailable",
  "message": "Service temporarily unavailable",
  "request_id_hint": "See X-Request-ID header"
}
~~~

Nginx does not dynamically interpolate variables inside static JSON files; the `X-Request-ID` response header provides per-request log correlation. Never put literal placeholders like `"request_id":"$request_id"` in a static file expecting Nginx to substitute variables.

With `error_page 502 503 504 /...` and no `=200`:

- Backend returns 503: Nginx can swap the error body for the static JSON, while status stays 503.
- Backend unreachable: Nginx can generate 502, serve the same static body, and preserve 502.
- Backend too slow: Nginx can generate 504, serve the same body, and preserve 504.

Note: the shared body sets `error="upstream_unavailable"` for all three codes, while **status** still distinguishes the failure nature. If your API contract requires distinct JSON error codes for 502/503/504, use separate files/handlers. Routing through `error_page` can also strip headers from the original backend error response (such as `Retry-After` or `Set-Cookie`), so explicitly verify which headers must be preserved or re-added instead of inspecting only the body.

### 4.3. Scope of Interception

`proxy_intercept_errors on` allows Nginx to consider handling upstream HTTP responses with codes **300 or higher** via `error_page` when a matching rule exists. It does not automatically convert all 3xx/4xx/5xx responses into a generic error page.

For example, configuring only `error_page 502 503 504 ...` still passes an API 404 straight through normally unless another rule matches it. Avoid adding 401, 403, or 429 to the intercept list just to enforce "one shared error format," since they carry distinct auth, authorization, and rate-limit semantics.

Moreover, other modules have their own interception mechanisms. `proxy_intercept_errors` belongs to the **HTTP proxy module**; with FastCGI/gRPC, check that module's specific directives and behavior rather than copying blindly.

## 5. Separate Policies for Websites and APIs

### 5.1. Websites: Friendly Presentation While Preserving Machine Status

A website might need:

~~~nginx
error_page 404 /__errors/not-found.html;
error_page 500 502 503 504 /__errors/gateway.html;
~~~

The 404 page can guide users to other content; the 50x page explains a temporary outage. With valid files and handlers, the respective 404 and 5xx statuses stay intact.

Do not serve a 50x page with HTTP 200 just to keep browsers from showing an error status. The right fix is **changing the error UI**, not erasing the error signal.

To protect user experience:

- Write clear, helpful copy without blaming the user.
- Suggest "Please try again later" when actions are safe to repeat; for submitted transactions, instruct users to check status first.
- Include a link to the homepage if the homepage is independent and available.
- Avoid loading CSS/JS/fonts from the broken backend itself unless unnecessary.
- Never expose internal details in the body.
- Never set `Cache-Control` headers that let browsers/CDNs cache an error page too long.

### 5.2. APIs: Preserve JSON and Contract Semantics

For APIs, clients decide retries and UI state based on **HTTP status** and body schema. A sensible response when a backend fails:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store
X-Request-ID: example-request-id

{"error":"service_unavailable","message":"Try again later"}
~~~

This is an **illustrative response**; real `X-Request-ID` headers must come from an actual generated ID, never hardcoded to `"example-request-id"` for all requests.

If recovery timing is known or retry policy is defined, you can include `Retry-After` on 503 responses per HTTP standards. Never emit `Retry-After: 1` causing clients to retry immediately against an overloaded backend; that triggers retry storms. Clients should enforce attempt caps, exponential backoff, and jitter.

For order/payment creation endpoints, even when clients receive 502/503/504, **they cannot assume side effects did not execute**. API contracts need idempotency keys or status-query endpoints.

### 5.3. Avoid Collapsing All Errors into One 503 Code

Example:

~~~nginx
# Intentionally collapses all listed errors into a new 503:
error_page 502 503 504 = @maintenance;

location @maintenance {
    default_type text/plain;
    return 503 "Service temporarily unavailable\n";
}
~~~

Because the named handler explicitly returns 503, clients can no longer tell 502/504 apart from an upstream 503. This **can be reasonable** if a public gateway contract standardizes on 503 for an outage class, yet it erases client-side differentiation and demands reliable upstream failure logging.

In this lesson, the preferred default is **keeping the original status** and replacing only the body. If status remapping is required, document it as an intentional API policy, test it, and continue monitoring the original upstream status.

## 6. Backup Upstreams: Return 200 Only When Truly Serving Results

### 6.1. Backup Servers and `proxy_next_upstream`

An upstream group can combine primary and backup servers:

~~~nginx
upstream app_pool {
    server 127.0.0.1:9001 max_fails=1 fail_timeout=10s;
    server 127.0.0.1:9002 backup;
}

server {
    listen 8080;
    server_name app.example.test;

    location / {
        proxy_connect_timeout 2s;
        proxy_read_timeout 10s;

        proxy_next_upstream error timeout invalid_header http_502 http_503 http_504;
        proxy_next_upstream_tries 2;
        proxy_next_upstream_timeout 12s;

        proxy_pass http://app_pool;
    }
}
~~~

Meaning:

- Server `9001` is primary; `9002` is marked `backup`.
- Nginx can try the backup if the primary is deemed unavailable per upstream state and retry conditions.
- `proxy_next_upstream` lists conditions permitting trying a next server.
- `proxy_next_upstream_tries` and `proxy_next_upstream_timeout` bound further attempts, preventing runaway retries.
- `max_fails` and `fail_timeout` govern when an upstream is marked unavailable after counted failures.

**Do not misunderstand:** this config does not perform continuous active health checks like an external probe service. Nginx Open Source normally uses **passive failure detection** for many upstream setups. Live behavior depends on server count, error type, configuration, version, and traffic passing through. Having a `backup` also produces no success if the backup itself is broken.

If the client finally gets 200 from the backup, that can be legitimate because the backup **genuinely served valid content**. Even so, logs/metrics must record that the primary failed and backup traffic rose.

### 6.2. When Should You Not Retry?

| Request | Can proxy retry be safe? | Reason |
|---|---|---|
| `GET /catalog/items` with no side effects | Usually yes, within latency budget | Result can be fetched from another backend |
| `HEAD /health` | Can be suitable | Not intended to mutate business state |
| `POST /payments` | Requires high caution | Old backend may commit before connection drops |
| `POST /emails/send` | Needs idempotency key / uniqueness | Retry can send two emails |
| Streaming large request body | Usually restricted | Body may be partially sent, hard to replay exactly |
| Upgraded WebSocket (101) | Not retryable as normal HTTP request | Tunnel connection already established |
| Non-idempotent gRPC RPC | Depends on protocol/SDK/app | HTTP/2 streams and `grpc-status` have distinct semantics |

Nginx restricts retrying **non-idempotent requests already sent to an upstream**. Never enable `proxy_next_upstream non_idempotent` mechanically. Design application-layer idempotency before allowing proxies/clients to resend writes.

### 6.3. Retry Is Not a Guarantee of "Guaranteed Success"

Nginx can try another upstream **only before it begins sending response data to the client**. Once the backend sends headers and part of the body and the socket breaks, Nginx cannot retract sent bytes to substitute a fresh status. The client receives a truncated response while Nginx logs a body-send error.

Retries also need latency budgets. If a client/LB enforces a 5-second timeout while Nginx tries two backends for 10 seconds each, the client drops the request before fallback finishes; extra retries yield zero perceived availability improvement.

### 6.4. When a Backup Differs in Content or Version

A backup is useful only if it upholds **the same contract** as the primary: compatible routes, sufficiently fresh data, acceptable consistency, and identical permissions. If a backup is an outdated staging box or lags heavily in replication, returning 200 from the backup can be worse than transparently returning 503.

Verify switchover criteria clearly:

- Do both backends support compatible schemas and API versions?
- Does the backup hold complete data or only a subset?
- Is there session state or an open transaction pinned solely to the primary?
- Must sticky sessions stay intact or is a shared session store used?
- Could failing over cause dual writes in two places?

Never use a backup simply to keep 5xx off a dashboard.

## 7. Stale Cache: A Useful Fallback When Status Is Kept Transparent

### 7.1. Serving Cached Content When Upstream Fails

For public data that tolerates slight staleness, Nginx can serve expired cached objects when upstream fails.

Example in the `http` context:

~~~nginx
proxy_cache_path /var/cache/nginx/public
    levels=1:2
    keys_zone=public_cache:10m
    max_size=256m
    inactive=30m;
~~~

And inside a `server`:

~~~nginx
location /public/ {
    proxy_cache public_cache;
    proxy_cache_valid 200 60s;

    # Serve stored copy if backend errors, times out, or is updating.
    proxy_cache_use_stale error timeout updating http_500 http_502 http_503 http_504;

    add_header X-Cache-Status $upstream_cache_status always;
    proxy_pass http://127.0.0.1:9000;
}
~~~

Typical sequence:

1. An initial request to `/public/news` succeeds and Nginx caches the cacheable 200 response.
2. After freshness expires, the backend experiences an outage.
3. Nginx can serve the **stale copy** while it remains in cache and policy permits.
4. The client receives HTTP 200 because it receives a valid stored representation.
5. `$upstream_cache_status` records `STALE` or a related state; upstream logs/metrics show why revalidation failed.

**Correctness depends on the data.** For public news, content a few minutes old is acceptable. For account balances, access permissions, or payment results, serving stale 200 can be completely wrong.

### 7.2. Stale Cache Does Not Mean Hiding Failures

Not every `/public/` request has a cached entry available. On cache MISS while the backend is down, Nginx still returns 502/503/504 or the configured error page. Monitor:

- `HIT/MISS/STALE/UPDATING` ratios.
- Connect errors, timeouts, and HTTP 5xx from the primary upstream.
- Age of served content, TTLs, and consistency requirements.
- How long the backend remains down even while most clients see 200.
- Fraction of requests ineligible for cache that still receive errors.

`X-Cache-Status` is handy in test environments; in production you may omit internal hints from public responses while keeping complete metrics in observability pipelines.

### 7.3. Beware Caching Private Data and Errors

Never enable stale caching for private responses without strict safeguards. Cache keys and headers such as `Authorization`, `Cookie`, `Set-Cookie`, `Cache-Control: private/no-store`, and `Vary` control storage and isolation.

Never force-cache everything with `proxy_ignore_headers Cache-Control Set-Cookie;` without assessing risks. Returning user A's 200 response to user B is a far worse failure than a brief outage.

Note: `proxy_cache_use_stale` works only when **a matching cached object already exists** and stale criteria are satisfied; it does not replace backup upstreams, job queues, or error pages for uncached requests.

## 8. Other Fallbacks: When to Use and When to Avoid

### 8.1. Intentional Maintenance Mode

During a planned maintenance window, operators can intentionally return 503 with a friendly body:

~~~nginx
server {
    listen 8080;
    server_name maintenance.example.test;

    error_page 503 /__errors/maintenance.html;

    location / {
        return 503;
    }

    location = /__errors/maintenance.html {
        internal;
        alias /srv/nginx-errors/maintenance.html;
        default_type text/html;
        add_header Cache-Control "no-store" always;
    }
}
~~~

This example serves a dedicated maintenance virtual host. There is no need to proxy to a backend under maintenance, and clients see an accurate 503. If recovery time is known and policy allows, consider `Retry-After`; never invent fake timestamps.

In production apps, design maintenance mode so liveness/monitoring endpoints follow separate policies and never report false success for user-facing readiness.

### 8.2. "Offline" Pages for Read-Only Content

A read-only documentation site can serve static snapshots if its dynamic renderer fails. When static builds are verified, accurate, and contain no private data, returning 200 can make sense.

Still, verify:

- Is it returning real content or merely a "site is down" banner?
- Does the offline copy match the requested URL and data?
- Are headers/banners needed so users know content may be dated?
- How is the primary renderer's outage logged and alerted?
- Once the renderer recovers, does traffic cleanly return to the live path?

Never map every route onto a single 200 HTML page: that becomes a **soft 404/soft 500**, confusing APIs, search crawlers, and uptime monitors.

### 8.3. Redirecting to a Backup Website

You can redirect users to another domain during deliberate migrations or when a verified secondary endpoint exists. However, 301/302/307/308 redirects trigger **a brand-new client request**, not transparent proxy failover.

Consequences:

- API clients may not follow redirects automatically.
- POST methods/bodies can alter depending on redirect code and client.
- Cookies, sessions, CORS, TLS certificates, and hostnames can differ.
- If the backup site redirects back to the primary domain, a loop forms.
- Misconfigured 301/308 redirects can be cached long-term.

For brief backend outages, internal backup upstreams surprise clients far less than cross-host redirects. For intentional site failovers, test every client type.

## 9. Logging: Record the Root Error Even When Fallback Succeeds

### 9.1. Most Important Variables

| Variable | Information | Why it is needed |
|---|---|---|
| `$status` | Final status Nginx records for the request | Shows what client/gateway saw |
| `$upstream_status` | Statuses of upstream contacts; may be a list | Can show 503 on primary followed by 200 on backup |
| `$upstream_addr` | Upstream addresses tried | Distinguishes primary, backup, and unreachable addresses |
| `$upstream_connect_time` | Connect time to upstreams | Analyzes network/unresponsive backend issues |
| `$upstream_header_time` | Time until response headers arrived | Investigates backends slow before emitting status |
| `$upstream_response_time` | Upstream response handling/delivery time | Spots slow backends and multiple attempts |
| `$request_time` | Total request time recorded by Nginx | Compares against client/LB timeouts |
| `$upstream_cache_status` | HIT/MISS/STALE... when caching is enabled | Spots degraded service masked by cache |
| `$sent_http_content_type` | Content-Type of final response | Confirms JSON/HTML matches API contract |
| `$sent_http_location` | Location header sent to client on redirect | Catches broken fallback redirects |
| `$request_id` | Correlation ID | Links Nginx events with backend logs |

Not every variable holds a value on every request. For instance, `/health` served directly by Nginx has no upstream; a cache HIT skips contacting backends; pre-header connect failures lack an upstream HTTP status. Never assume `$upstream_status=-` proves a backend did nothing in every architecture: verify stage, cache, retry, and backend logs.

### 9.2. Comprehensive Log Format for a Gateway

Declare in `http`:

~~~nginx
log_format availability_audit
    'rid=$request_id host="$host" request="$request" '
    'status=$status upstream_status="$upstream_status" '
    'upstream="$upstream_addr" '
    'u_connect="$upstream_connect_time" '
    'u_header="$upstream_header_time" '
    'u_response="$upstream_response_time" '
    'cache="$upstream_cache_status" '
    'sent_type="$sent_http_content_type" '
    'location="$sent_http_location" '
    'request_time=$request_time';
~~~

Apply:

~~~nginx
access_log /var/log/nginx/availability.log availability_audit;
error_log  /var/log/nginx/error.log warn;
~~~

Access logs reveal upstream chains and final status. Error logs explain connection errors, DNS failures, invalid headers, timeouts, unreadable error-page files, or internal redirect loops.

For backend correlation, forward:

~~~nginx
proxy_set_header X-Request-ID $request_id;
~~~

Backends log the ID upon receipt, processing, and commit. If one request retries onto another backend, sharing the same request ID ties multiple upstream attempts to one Nginx request. A new client retry gets a new request ID; use a **business idempotency key** to connect client retry attempts.

### 9.3. Examples Reading Logs After Successful Fallbacks

~~~text
rid=abc123 request="GET /public/news HTTP/1.1"
status=200 upstream_status="503, 200"
upstream="127.0.0.1:9001, 127.0.0.1:9002"
cache="-" request_time=0.120
~~~

Client received 200, yet logs show backend-A returned 503 and backend-B returned 200. Operations must not treat this as "error-free"; track A's error rate/load and backup usage frequency.

Stale cache example:

~~~text
rid=xyz999 request="GET /public/news HTTP/1.1"
status=200 upstream_status="503"
upstream="127.0.0.1:9001" cache="STALE"
request_time=0.015
~~~

This is an **illustrative log entry** for detecting a failing backend and serving stale cache. Actual upstream/cache fields vary by stage and config; not every STALE shows identical upstream formatting. What matters is metrics capturing both **degraded service** and **usable client outcomes**.

### 9.4. Track Two Separate Metric Sets

Track at least:

1. **Client-facing SLIs:** final 5xx error rate, latency, user-perceived availability.
2. **Origin/upstream SLIs:** connect errors, timeouts, upstream 5xx, retries, backup usage rate, and stale-cache rate.

Looking solely at client-facing 5xx makes a system running endlessly on stale cache or backups look 100% healthy long after primary origin died. Looking solely at upstream 5xx misses that backups cushioned user impact. Both are needed.

## 10. Designing Error Responses and Headers Properly

### 10.1. Keep Cache-Control Matched to Response Type

Generic HTML or JSON error pages should not be cached long-term accidentally, especially if tied to request/user context:

~~~nginx
location = /__errors/api-unavailable.json {
    internal;
    alias /srv/nginx-errors/api-unavailable.json;
    default_type application/json;
    add_header Cache-Control "no-store" always;
    add_header X-Request-ID $request_id always;
}
~~~

Never apply `Cache-Control: no-store` broadly to public endpoints designed for stale caching, or you break stale fallback. Keep **error-page** policies and **cacheable public data** policies separate.

### 10.2. Interpret `Retry-After` Accurately

`Retry-After` may accompany `503` and certain other responses to suggest when to retry. It is **not a guarantee** that the service will definitely recover after that exact number of seconds.

Illustrative example:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 60
Cache-Control: no-store
Content-Type: application/json

{"error":"service_unavailable"}
~~~

Do not emit this header for unknown failures lacking a sound retry policy. Thousands of clients retrying at exactly 60 seconds cause spikes; clients should apply backoff and jitter within capped budgets.

When error pages are generated via `error_page` interception, backend headers such as `Retry-After` may **not be preserved automatically**. Inspect final client responses and explicitly re-emit essential API headers rather than silently dropping them.

### 10.3. Security Headers on 4xx/5xx Errors

Security headers like `X-Content-Type-Options`, `Content-Security-Policy`, or HSTS on HTTPS must be verified on error responses too. `add_header ... always` extends emission across error codes; `add_header` **inheritance rules** mean parent `server`/`http` headers drop out if a child location defines its own `add_header` (depending on version/config).

Never test only 200 responses. Run `curl -i` on 404, 502, and 503 to verify status, Content-Type, Cache-Control, and security headers.

### 10.4. Never Leak Internal Details or Tokens

Public error pages must not contain:

- Internal upstream addresses such as `10.0.0.12:9000`.
- Stack traces, SQL queries, filesystem paths, or environment variables.
- Request bodies, tokens, cookies, or full query strings with sensitive data.
- Secrets or internal backend inventories.
- Structural details aiding infrastructure reconnaissance.

Return a short public error code and request ID while keeping details in access-controlled logs. Logs themselves require PII scrubbing, access control, and retention bounds.

## 11. Impact on WebSocket, gRPC, and Streaming

### 11.1. WebSocket After Status 101

WebSocket typically begins with an HTTP/1.1 Upgrade, the backend replies `101 Switching Protocols`, and the proxy switches into a bidirectional tunnel. Once handshake and message exchange begin, **a broken tunnel cannot be replaced with an HTML 503 page** on that same connection like a fresh request.

- If the backend rejects during the handshake itself, the client sees an HTTP error response and certain `error_page` rules can apply where appropriate.
- If an upgraded tunnel breaks, clients need reconnect logic, heartbeats/pings, and session/message recovery.
- Never automatically retry a WebSocket stream that already exchanged messages just because upstream closed; messages may already have been processed.

### 11.2. gRPC: HTTP Status vs. grpc-status Differ

A gRPC request over HTTP/2 can receive HTTP `:status=200` alongside non-zero `grpc-status` in trailers, such as `UNAVAILABLE`. In that case HTTP 200 **does not prove the RPC succeeded**.

Nginx uses `grpc_pass` in gRPC configurations rather than `proxy_pass`. Interception/error pages in the gRPC module use dedicated directives like `grpc_intercept_errors`; it is not identical to plain HTTP proxying. Returning an HTML error page breaks gRPC clients expecting gRPC framing.

For gRPC, design protocol-compliant errors, separate transport errors from RPC errors, and check `grpc-status`/trailers/backend logs. Use gRPC client/SDK retry rules, method idempotency, and deadlines—never convert 502 into HTML/JSON blindly.

### 11.3. SSE and Already-Started Responses

SSE typically returns `200` and keeps the connection open to stream events. If upstream drops after 10 events, the 200 headers have already been sent; Nginx cannot change the status to 502/503 on that response. Clients must detect stream closure and reconnect using backoff and event IDs if supported.

`proxy_buffering off` delivers events promptly, yet once response transmission starts, HTML/JSON fallbacks no longer apply like short requests. High availability for long streams requires **protocol-level reconnect and resumption**, not relying on `error_page`.

## 12. Lab: Injecting Controlled Failures and Observing Root Causes

### 12.1. Goals and Principles

Run in a lab environment—never inject failures in production. Goals are proving:

- When a backend is unreachable, clients receive the accurate error status (typically 502) and safe error body without internal leaks.
- When a backend returns 503, enabling interception swaps only the body without arbitrarily altering status.
- When a backend exceeds timeout, clients receive an accurate 504 with logs explaining why.
- With backup or stale cache, clients may get 200 while logs/metrics expose the primary failure.
- 404/401/429 do not turn into 503 automatically when representing business or access-control outcomes.

### 12.2. Lab Nginx Config: JSON Responses Preserving Error Codes

Standalone `nginx.conf` example on port 8080 (ensure the JSON file exists first):

~~~nginx
events {
    worker_connections 1024;
}

http {
    log_format failover_audit
        'rid=$request_id request="$request" status=$status '
        'upstream_status="$upstream_status" '
        'upstream="$upstream_addr" '
        'upstream_time="$upstream_response_time" '
        'cache="$upstream_cache_status" request_time=$request_time';

    server {
        listen 8080;
        server_name api.example.test;

        access_log /var/log/nginx/failover-audit.log failover_audit;
        error_log  /var/log/nginx/failover-error.log warn;

        location = /health {
            default_type text/plain;
            return 200 "nginx alive\n";
        }

        location /api/ {
            proxy_connect_timeout 2s;
            proxy_read_timeout 3s;
            proxy_intercept_errors on;

            error_page 502 503 504 /__errors/api-unavailable.json;

            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://127.0.0.1:9000;
        }

        location = /__errors/api-unavailable.json {
            internal;
            alias /srv/nginx-errors/api-unavailable.json;
            default_type application/json;
            add_header Cache-Control "no-store" always;
            add_header X-Request-ID $request_id always;
        }
    }
}
~~~

`/srv/nginx-errors/api-unavailable.json` must exist with valid JSON, for example:

~~~json
{"error":"upstream_unavailable","message":"Service temporarily unavailable"}
~~~

This file is a **lab prerequisite**; workspace instructions restrict writing only to the assigned Markdown/YAML files, so do not create actual lab files in the workspace during authoring.

Here `/health` shows **the Nginx process can answer requests**, not that the backend is healthy. Never use an Nginx-only health endpoint to claim full application readiness.

### 12.3. Validate Syntax and Test Responses

Before reload:

~~~bash
sudo nginx -t
sudo nginx -T
~~~

If using systemd and syntax is valid:

~~~bash
sudo systemctl reload nginx
~~~

Pass explicit Host headers:

~~~bash
curl -i -H 'Host: api.example.test' \
  http://127.0.0.1:8080/health

curl -i -H 'Host: api.example.test' \
  http://127.0.0.1:8080/api/items
~~~

Next simulate scenarios on the lab backend:

1. **Backend not listening on port 9000:** yields 502; Nginx sends error JSON while preserving status.
2. **Backend returns HTTP 503 with its own JSON:** with interception on and matching `error_page`, client gets uniform error JSON with status 503.
3. **Backend delays headers over 3 seconds:** yields 504; distinguish from 502 in error logs.
4. **Backend returns valid 404 JSON:** since config intercepts only 502/503/504, client still receives the backend's 404 and JSON.
5. **Backend returns valid 200 JSON:** client receives normal output.

Keep test payloads harmless; never fire side-effecting POSTs just to test retries. If running Nginx in containers or non-systemd hosts, adjust reload commands and log paths accordingly.

### 12.4. Inspect Body, Headers, and Logs

~~~bash
curl -sS -D - -o /dev/null \
  -H 'Host: api.example.test' \
  http://127.0.0.1:8080/api/items
~~~

`-D - -o /dev/null` prints response headers without the body. Use `curl -i` when verifying JSON/HTML payloads. To test HTTPS and SNI, keep the hostname in the URL, e.g., `curl --resolve api.example.test:443:127.0.0.1 https://api.example.test/...` with valid certificates.

Log observations:

| Scenario | Possible final `$status` | `$upstream_status` | What to confirm |
|---|---|---|---|
| Nginx self-serves `/health` | 200 | `-` | Only confirms proxy is up |
| Backend returns 200 | 200 | 200 | Body/headers succeeded |
| Backend returns 404 | 404 | 404 | 404 not wrongly intercepted |
| Backend unreachable | 502 | May show 502 or failed attempt info | Error log shows `connect() failed` |
| Backend returns 503 | 503 | 503 | Uniform error body with status intact |
| Upstream too slow | 504 | May show timeout/504 per module formatting | Error log shows `upstream timed out` |
| Primary 503, backup 200 retry | 200 | May show `503, 200` | Primary failed yet request succeeded |
| Stale cache 200 | 200 | May show upstream failure code or empty | `$upstream_cache_status` exposes degraded cache |

`$upstream_status` strings can contain multiple elements or lack an actual backend HTTP code; this table describes typical patterns rather than rigid formatting.

## 13. Common Design Mistakes

### 13.1. "A Good Error Page Always Returns 200"

False when the body only reports that the backend failed. Status 200 corrupts response semantics and breaks dashboards, SEO, and caches. HTML error pages should use `error_page` **preserving status**; APIs should return JSON with proper status codes.

### 13.2. "We Have a Backup, So We Don't Need Primary Alerts"

False. A continually active backup can exhaust capacity or drift out of data sync. Alert whenever backup usage, timeouts, or primary 5xx rates rise, even while client-facing SLIs stay green.

### 13.3. "Enabling Retries Makes Failed POSTs Retry Safely"

Not guaranteed. A dropped connection before receiving a response does not prove the backend did not commit. You need idempotency, transactions, and method/business-aware retry rules; never turn on `non_idempotent` carelessly.

### 13.4. "Stale Cache Hides 5xxs Without Limits"

Incorrect. Stale serving suits only previously cached content tolerating staleness. For balances, orders, or permissions, serving inaccurate stale 200s can be worse than a temporary error.

### 13.5. "`error_page` Should Replace 401, 403, and 429 Too"

Avoid when errors carry distinct semantics. 401 preserves auth challenges; 403 must not bypass ACLs; 429 communicates rate limits. A blanket error page strips critical headers and schemas.

### 13.6. "Proxy Intercepts the Body While Keeping Upstream Headers Intact"

Not by default. An internal redirect to an error page generates a fresh response from a different handler; headers like `Retry-After`, `WWW-Authenticate`, or cookies may disappear. Inspect actual client-visible headers and re-emit essential ones explicitly.

### 13.7. "502 Definitely Came from the Backend Application"

No. Nginx generates 502 itself on refused connections or invalid upstream responses. Use error logs, upstream addresses/statuses, timestamps, and app logs to tell them apart.

### 13.8. "If the Client Saw 200, There Is No Root Failure to Investigate"

False for backups and stale caches. Upstream logs and metrics still capture the initial failure. Monitor both **final status** and **upstream attempts / cache outcomes**.

### 13.9. "Making the Error Page Look Nice Is Enough"

If an error page relies on APIs, dynamic CSS, or the very backend that died, the error page fails too. Keep error pages minimal, statically hosted, status-accurate, and backed by support IDs; verify missing-file and permission-denied cases too.

## 14. Decision Process for Designing Fallbacks

Walk through these questions when reviewing a `location`:

1. **Is the request a read or a write?** Are there side effects, transactions, uploads, or streaming?
2. **Which failures need handling?** Connect failures, timeouts, HTTP 503, missing resources, unauthenticated callers, or rate limits?
3. **Is there a genuine fallback source?** A contract-equivalent backup or verified cache? If not, keep the error status and improve the body.
4. **Which status can be sent honestly?** If valid data is genuinely served, 200 can fit. If merely reporting failure, keep 5xx.
5. **Is retrying safe?** Do HTTP method, idempotency, request body, and latency budgets allow it?
6. **Does the error page depend on failing components?** Are static files and read permissions guaranteed?
7. **Are headers still accurate?** `Content-Type`, `Cache-Control`, `Retry-After`, security headers, CORS, and cookies.
8. **Are failures hidden from observability?** Do dashboards show upstream failures, backup usage, stale cache, and trace IDs?
9. **Are loops possible?** Can internal redirects, `proxy_redirect`, domain redirects, fallback routes, or proxy tiers loop back?
10. **Are there security impacts?** Could fallback bypass authentication, leak data, cache private responses, or expose internal endpoints?

A strong design passes not only "does the error page show up," but also **controlled failure testing**: clients get accurate statuses and safe bodies, primary failures remain flagged, and operators can trace root causes straight from logs.

## 15. Hands-On Exercises and Self-Check

1. A backend is not listening on port 9000, so Nginx returns 502. Design an `error_page` showing HTML while keeping status 502. Why not use `=200`?
2. A backend returns 503 JSON with `Retry-After: 30`. Compare client responses with `proxy_intercept_errors off` versus enabled with `error_page 503 /__errors/api-unavailable.json;`. Which header might need to be re-added?
3. An API endpoint returns 404 when an ID does not exist. Why should you not intercept 404 into "Service temporarily unavailable"?
4. With primary `9001` and backup `9002`, primary returns 503 and backup returns 200. Predict `$status`, `$upstream_status`, `$upstream_addr`, and required alerts.
5. State conditions making an interrupted payment POST unsafe for Nginx to auto-retry. What risk does an idempotency key solve?
6. Why can Nginx not try another backend once part of the response body has been sent to the client?
7. Configure `proxy_cache_use_stale error timeout http_503;` on `/public/news`. When can Nginx return a cached 200, and when must it still return an error?
8. Contrast stale caching for public news versus account balances. Why can identical 200 statuses carry very different safety risks?
9. Write two distinct log formats: one for client-facing status/latency, one for upstream attempts/cache state. Why is looking solely at `$status` insufficient?
10. A static JSON error file does not exist or lacks read permissions. What secondary failures can occur, and which commands/logs verify them?
11. An SPA configures `error_page 502 503 504 =200 /index.html;`. Analyze risks for browsers, API SDKs, uptime checks, search bots, and caches.
12. A backend emits `Location: https://app.example.test/login` in a 302; Nginx redirects that path back to the old origin. Explain the loop when fallback uses redirects instead of internal proxying.
13. For gRPC, why is HTTP 200 insufficient to prove RPC success? What issues does an HTML error page cause gRPC clients?
14. For active WebSocket/SSE streams already delivering data, why can an upstream drop not simply be replaced by a 503 error page?
15. An API returns 429 due to Nginx `limit_req`. Why should you not fail over to a backup upstream to "bypass" that limit?
16. When the primary backend is unhealthy yet the backup serves full valid content, what status should clients get? Which metrics tell operators the system is running degraded?
17. Design a 503 maintenance page with `Cache-Control: no-store` and `Retry-After` emitted only when a sensible retry time exists. Contrast with stale caching of valid data.
18. Build a test matrix covering backend 200, 404, 503, unreachable, timeout, backup 200, and stale cache 200; for each case record final status, upstream status, cache status, body, request ID, and root cause.
19. A CDN returns 504 to clients while origin Nginx logs 499 because the CDN closed the connection early. Which timeouts/logs should be compared before changing error pages?
20. Audit a pretty-error-page config against five criteria: **honest status**, **safe body**, **no loops**, **proper headers/caching**, and **observable upstream failures**.

During practice, always separate two questions: **"Did the client get a useful result?"** and **"Is the backend system operating normally?"** A good fallback improves the first answer when the second is broken, yet must never strip operators of their ability to answer the second.
