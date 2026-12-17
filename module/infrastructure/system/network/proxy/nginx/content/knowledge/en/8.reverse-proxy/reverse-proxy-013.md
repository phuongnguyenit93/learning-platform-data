# Responsibility Boundaries Between Nginx and the Application for Routing, Sessions, and Business Errors

## 1. The Problem: A Reverse Proxy Sits in Front of the App Without Replacing It

When Nginx sits in front of a web service, clients usually see only one public address such as `https://app.example.test`. Nginx can terminate TLS, select a virtual host and `location`, forward HTTP to an `upstream` group, enforce rate limits, and write logs. However, Nginx accepting the request **does not mean Nginx should understand all business logic**—such as who may view an order, which user owns a cart, or when a refund is permitted.

For example, a single request `POST /api/orders` spans multiple responsibilities:

1. Nginx decides whether the request should be forwarded to the API service.
2. Nginx establishes a connection to the backend and forwards required headers.
3. The application authenticates the user, authorizes order creation, and validates input.
4. The application executes business logic, persists data transactionally, and picks the response such as `201`, `409`, or `422`.
5. Nginx returns the response to the client and logs status and timings.

If the backend is unreachable, Nginx may return `502` or `504`; that is an **infrastructure/upstream communication error**, not a business decision that the order was invalid. If the application returns `409 Conflict` because the order already exists, Nginx must not mask that domain error behind a generic `502` page.

In the **NETWORK_PROXY_NGINX** module, separating responsibilities forms the basis for implementing virtual hosts, locations, upstreams, load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting in front of backends.

**Learning objectives:** after this lesson, learners can divide responsibilities properly across routing, authentication/sessions, authorization, business errors, and gateway errors; build reverse proxy configurations that preserve API contracts; and explain the roles of trusted headers, caching, retries, session stickiness, and cross-tier logs.

## 2. Responsibility Model Across Layers

~~~mermaid
flowchart LR
    C["Client / browser"] --> E["Nginx at edge"]
    E -->|"Select location, proxy HTTP"| A["API Application"]
    A --> D["Database / dependencies"]
    A --> S["Session store / token verification"]
    E -.-> L["Edge access and error logs"]
    A -.-> M["Application logs and tracing"]
    E -->|"HTTP response"| C
~~~

This diagram shows a reference architecture. Not every system needs a standalone session store: apps may use self-verifying tokens, server-side sessions, or a hybrid approach. Nginx can also perform edge authentication or checks, yet decisions tied directly to business data and domain roles must still be governed consistently at the proper layer.

| Concern | Nginx Is Typically Responsible For | Application Is Typically Responsible For |
| --- | --- | --- |
| Accepting HTTP/HTTPS | Ports, virtual hosts, edge TLS certificates | API routes and input schemas |
| Routing | Selecting `location`, `upstream`, rewriting URI when needed | Selecting controller/handler, resolving resource IDs |
| Load balancing | Choosing an eligible backend instance | Handling business logic on any valid replica |
| Authentication | Optional common edge checks or delegating to auth service | Verifying caller identity per service contract and context |
| Authorization | IP allowlists, mTLS, or designed edge policies | Object-level, organization, order, and action permissions |
| Login sessions | Forwarding cookies/headers, optional affinity | Creating, verifying, refreshing, and revoking sessions |
| Input validation | Request size caps, protocol/format sanity at edge | Schema validation, domain constraints |
| Rate limiting | Coarse per-IP/route limits protecting infrastructure | Quotas per account, plan, role, and business action |
| Caching | HTTP caching when policy allows | Defining which data is public, private, and valid TTLs |
| Backend communication errors | Timeouts, connect failures, controlled failover retries | Handling dependency failures and returning consistent responses |
| Business errors | Preserving backend statuses and bodies per proxy policy | Choosing appropriate `400/401/403/404/409/422` responses |
| Observability | Logging requests, upstreams, timings, gateway error rates | Domain logs, traces, and application root causes |

This is a **helpful default division of responsibilities**, not a rigid ban on Nginx authenticating requests or the application controlling HTTP caching. One concern can span multiple layers, provided there is a clear **primary owner** and explicit data/response contract so two layers never enforce conflicting rules.

## 3. First Boundary: Edge Routing vs. Business Routing

### 3.1. Nginx Decides Which Service Receives the Request

Suppose a website serves a frontend, an API, and a media service:

~~~nginx
# Upstreams belong inside the http context.
upstream app_api {
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
}

upstream media_api {
    server 10.0.0.21:9000;
}

server {
    listen 80;
    server_name app.example.test;

    root /srv/www/frontend;

    location /assets/ {
        try_files $uri =404;
    }

    location /api/ {
        proxy_pass http://app_api;
    }

    location /media/ {
        proxy_pass http://media_api;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
~~~

Here Nginx selects the **target service**: static frontend files, the API backend pool, or the media backend pool. Nginx does not need to know which database table holds images, payment status, or access rights to a private file.

Note that this snippet illustrates plain HTTP on port 80. Public production deployments normally add HTTPS with valid certificates, redirect rules, and resource protection.

### 3.2. The Application Decides Endpoints and Business Behavior

Once `GET /api/orders/123` reaches `app_api`, only the application knows:

- Whether route `GET /api/orders/{id}` exists.
- Whether order `123` exists.
- Whether the current user may read that order.
- Whether the order's existence should be hidden for security reasons.
- Which JSON payload, status code, and audit log to produce.

`location /api/` permitting the route **does not imply the client is authorized to view every order under `/api/`**. Nginx selects the general destination, while the application enforces identity- and resource-bound access rules.

### 3.3. The URI Sent by Nginx to the Backend Is a Contract

Compare two **mutually exclusive** configurations:

~~~nginx
# A: keep /api/ in the URI sent to backend
location /api/ {
    proxy_pass http://app_api;
}

# B: strip /api/ from the URI sent to backend
location /api/ {
    proxy_pass http://app_api/;
}
~~~

| Client Requests | A: Backend Receives | B: Backend Receives |
| --- | --- | --- |
| `/api/orders/123` | `/api/orders/123` | `/orders/123` |
| `/api/users?page=2` | `/api/users?page=2` | `/users?page=2` |

In a standard prefix location, **the trailing `/` in `proxy_pass` governs replacement of the location-matched URI segment**. If the application mounts `/api/orders/{id}` yet Nginx accidentally uses form B, requests return `404` even while the backend is healthy.

URI replacement has exceptions for regex/named locations, variables in `proxy_pass`, and `rewrite ... break`. Always verify the actual URI received by the backend rather than reading only what the client sends.

### 3.4. API Versioning: How to Split Responsibility?

Nginx can route `/api/v1/` to a legacy backend pool and `/api/v2/` to a modern pool:

~~~nginx
location /api/v1/ {
    proxy_pass http://legacy_api;
}

location /api/v2/ {
    proxy_pass http://modern_api;
}
~~~

Yet **API version contracts and semantics** remain with the application/services: schemas, validation, pagination, state machines, and compatibility guarantees. Do not use Nginx regex rewrites to pretend a v1 endpoint is a v2 endpoint when business semantics differ.

## 4. Second Boundary: Authentication, Authorization, and Sessions

### 4.1. Three Concepts That Cannot Replace Each Other

| Concept | Question Answered | Example |
| --- | --- | --- |
| Authentication | Who is the caller? | Verifying session cookie, access token, mTLS |
| Authorization | What may that caller do with this resource? | Order owner can read; admin can approve |
| Session | How is login state maintained across requests? | Session ID, expiration, refresh/revocation |

Nginx can enforce an edge control layer, such as restricting requests to a specific IP range:

~~~nginx
location /internal/ {
    allow 10.0.0.0/8;
    deny all;
    proxy_pass http://app_api;
}
~~~

This **does not replace** application-level authorization checks. A user on an allowed IP may still lack permission to update an order, read customer records, or modify account settings.

When Nginx sits behind a CDN/load balancer, `$remote_addr` can be the upstream proxy's IP rather than the original client. To apply IP allowlists or rate limits by real client IP, configure real-IP extraction with a **trusted proxy list**; never trust arbitrary client-sent `X-Forwarded-For` headers.

### 4.2. Where Are Session Cookies Used?

Consider a server-side session login flow:

~~~mermaid
sequenceDiagram
    participant C as Browser
    participant N as Nginx
    participant A as Application
    participant S as Session store
    C->>N: POST /api/login
    N->>A: Forward request
    A->>S: Create session after authentication
    S-->>A: Session ID
    A-->>N: 200 + Set-Cookie
    N-->>C: 200 + Set-Cookie
    C->>N: GET /api/me + Cookie
    N->>A: Forward Cookie
    A->>S: Verify session
    S-->>A: Session data
    A-->>N: 200 JSON or 401
    N-->>C: Response
~~~

Typically:

- **The application/auth system** decides when to issue, expire, refresh, and revoke sessions; session IDs must be unpredictable.
- **Nginx** forwards `Cookie` and `Set-Cookie` headers per proxy rules and relevant directives. Placing it in front of the app does not create a session store.
- **The client** stores and sends cookies per `Domain`, `Path`, `Secure`, `HttpOnly`, `SameSite`, and browser policies.

If JWTs are used, the application or authorized verification service must validate signature, issuer, audience, expiration, revocation policy (if any), and claims. Nginx merely forwarding `Authorization` does not mean the token was verified.

### 4.3. TLS Termination Affects Cookies and Redirects

When clients connect over HTTPS to Nginx while Nginx uses HTTP to the backend, the app needs the **public scheme** to set `Secure` cookies, build absolute URLs, or avoid redirect loops. Example:

~~~nginx
location /api/ {
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_pass http://app_api;
}
~~~

If TLS terminates directly at Nginx, `$scheme` on the HTTPS server is `https`. If TLS already terminated at a proxy **in front of Nginx**, Nginx sees HTTP and `$scheme` is `http`; design how public scheme is propagated through trusted proxies. Never blindly trust arbitrary `X-Forwarded-Proto` headers from clients.

The application remains responsible for emitting proper cookie attributes (`Secure`, `HttpOnly`, `SameSite`, `Path`, expiry) and defending against CSRF when cookies authorize state-changing actions. Not every HTTPS request is automatically session-safe.

### 4.4. Sticky Sessions Are Not Session Management

Two backends behind Nginx may receive alternating requests:

~~~nginx
upstream app_api {
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
}
~~~

If the app stores sessions **only in backend A's memory**, a follow-up request hitting backend B looks unauthenticated. Upstream affinity options (like `ip_hash`) try to send the same client IP to the same server, yet that **is not a reliable session-persistence solution**:

- Multiple clients share an IP behind NAT.
- Client IPs change, or a backend can fail.
- Scaling/deployments remap IPs across servers.
- Tokens/sessions still need proper validation and revocation across the system.

For flexible load balancing, applications generally need **properly designed stateless authentication** or a **shared session store** (with synchronization and expiration). Affinity may serve as a secondary optimization in suitable workloads, never the sole guarantee of login correctness.

### 4.5. Nginx Can Perform Edge Authentication, Given a Clear Contract

A gateway can use mTLS, HTTP Basic for internal tools, or `auth_request` to consult an external auth service. That helps block invalid requests early, provided you clarify:

1. Who is the authoritative verifier of identity?
2. Which headers deliver identity to the backend, and can clients spoof them?
3. Does the backend still verify object-level authorization?
4. When Nginx or the auth service errors, does the system **fail closed** or skip checks?

Even when the gateway confirms "this user is logged in," only the application/authorization service with domain context can decide "may this user refund order 123?"

## 5. Third Boundary: HTTP Statuses and Business Errors

### 5.1. Do Not Equate Every 4xx/5xx with an Nginx Error

| HTTP Status | Common Source | Interpretation and Handling |
| --- | --- | --- |
| `400 Bad Request` | Nginx or application | Invalid request; check which tier rejected it |
| `401 Unauthorized` | Application/auth gateway | Unauthenticated; app usually drives auth challenge |
| `403 Forbidden` | Nginx access rule or application | IP-blocked or lacking business permission |
| `404 Not Found` | Nginx or application | Missing file/route or nonexistent/hidden resource |
| `409 Conflict` | Application | State conflict such as stale version update or duplicate resource |
| `413 Content Too Large` | Usually Nginx, also possible in app | Body exceeds size limit at one tier |
| `422 Unprocessable Content` | Application | Request parsed, yet payload violates domain constraints |
| `429 Too Many Requests` | Nginx or application | Edge rate limit or per-account business quota exceeded |
| `500 Internal Server Error` | Usually application; Nginx can also emit | Unexpected error in processing tier |
| `502 Bad Gateway` | Usually Nginx | Upstream unreachable, closed early, or returned invalid HTTP |
| `503 Service Unavailable` | Nginx or application | Capacity exhausted, maintenance, or backend explicitly unavailable |
| `504 Gateway Timeout` | Usually Nginx | Upstream connect/read exceeded timeout |

You cannot determine the error source from the HTTP status number alone. Inspect **`$status`, `$upstream_status`, `$upstream_addr`**, Nginx error logs, and application logs to see which tier generated the response.

For instance, the app returns:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/json

{"code":"ORDER_ALREADY_EXISTS","message":"Order already exists"}
~~~

This is a **business decision**. Nginx should normally forward the matching status/body to the client rather than turning it into 200 or 500 just to normalize output. APIs need an explicit contract for error codes, machine-readable codes, and request IDs; Nginx cannot infer the meaning of `ORDER_ALREADY_EXISTS` from the URL path.

### 5.2. Upstream 4xx/5xx Responses Are Normally Forwarded

In HTTP proxying, `proxy_intercept_errors off;` is the default: upstream responses with status 300+ are forwarded to the client rather than intercepted by `error_page`.

~~~nginx
location /api/ {
    proxy_intercept_errors off;
    proxy_pass http://app_api;
}
~~~

This suits API clients needing **structured business error JSON produced by the application**. Nginx can still adjust certain headers per proxy settings, without overwriting business error payloads with HTML pages.

If `proxy_intercept_errors on;` is enabled alongside a matching `error_page`, Nginx intercepts the upstream response and substitutes another payload:

~~~nginx
# Illustrates effect; NOT recommended by default for APIs.
location /api/ {
    proxy_intercept_errors on;
    error_page 404 /generic-404.html;
    proxy_pass http://app_api;
}
~~~

Here, the application's JSON 404 can be replaced by Nginx HTML. Clients lose structured error details, and distinguishing "missing route" from "missing order" becomes harder. If using custom error pages, separate HTML websites from JSON APIs and verify final status codes.

### 5.3. Gateway Errors Differ from Application Errors

Compare two requests:

**Case A — business rejection:**

~~~text
Client -> Nginx -> API
                 API returns 422 JSON: INVALID_ORDER_TOTAL
Client <- Nginx <- API
~~~

**Case B — backend unreachable:**

~~~text
Client -> Nginx -> [API connection refused]
Client <- Nginx returns 502 Bad Gateway
~~~

In Case B, Nginx cannot know whether an order was rejected or committed. If the request was a POST and the connection dropped mid-flight, **the backend may already have executed the operation** before Nginx detected failure. This is critical for payments, order creation, emails, and non-repeatable actions.

## 6. Reverse Proxy Retries Do Not Replace Business Idempotency

An upstream with multiple backends allows Nginx to try another server under defined conditions:

~~~nginx
upstream app_api {
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
}

location /api/catalog/ {
    proxy_connect_timeout 2s;
    proxy_read_timeout 15s;
    proxy_next_upstream error timeout http_502 http_503 http_504;
    proxy_next_upstream_tries 2;
    proxy_pass http://app_api;
}
~~~

This example assumes placement inside `server` under `http` for a read-only catalog route. It lets Nginx switch upstreams on **selected failure conditions**, yet does not guarantee the backend always returns 200 or executes exactly once.

For `POST /api/orders`, the crucial question is: **did the backend persist the order before the connection failed?** Edge Nginx lacks the domain state to know. When an operation must avoid duplicates, the application should use an idempotency key, unique constraints, or proper transactions.

Notes on Nginx behavior:

- `proxy_next_upstream` governs when Nginx can try another backend; non-idempotent methods have special restrictions against retrying once the request has been sent upstream.
- The `non_idempotent` option alters that restriction, yet enabling it carelessly increases duplicate business side effects.
- Once part of the response has been sent to the client, Nginx cannot silently swap in a brand-new response.
- Network-level retries do not replace circuit breakers, load shedding, or application-level transactions.

In short: **Nginx decides which connection attempt to retry; the application guarantees one-time business execution**.

## 7. Edge Rate Limiting and Business Quotas Are Two Distinct Layers

Nginx can shed excessive traffic at the edge by IP:

~~~nginx
# http context:
limit_req_zone $binary_remote_addr zone=per_ip_api:10m rate=10r/s;

# Inside server:
location /api/ {
    limit_req zone=per_ip_api burst=20 nodelay;
    limit_req_status 429;
    proxy_pass http://app_api;
}
~~~

This protects the backend from floods. Yet IP-based Nginx limits **do not know**:

- Whether an account is on a free or paid tier.
- How many exports per day an organization has used.
- Which account exceeded its storage quota.
- Which operation has higher business cost than another.

Limits tied to user identity, organization, subscription, or domain rules belong in the application or a policy service with full identity and state context. Both layers work well together: Nginx blocks coarse abnormal traffic, while the app enforces exact business quotas.

Note that **IP-based rate limits** can impact users sharing NAT, and become ineffective or inaccurate if Nginx sits behind a proxy without proper real-IP extraction. `limit_req` also follows context inheritance rules; declaring a new `limit_req` in a child location may drop parent `limit_req` rules.

## 8. Caching, CORS, and Headers: Who Owns the Policy?

### 8.1. Nginx Caching Must Respect Data Privacy

Nginx can cache HTTP responses to offload the backend:

~~~nginx
# http context:
proxy_cache_path /var/cache/nginx/catalog
    keys_zone=catalog_cache:10m
    levels=1:2
    max_size=512m
    inactive=10m;

# Inside server:
location /api/public/catalog/ {
    proxy_cache catalog_cache;
    proxy_cache_valid 200 30s;
    proxy_pass http://app_api;
}
~~~

This applies strictly to a **public catalog** after verifying cache policy. Only the application knows whether a response contains personal data or depends on `Authorization`, cookies, or permissions. Nginx manages cache keys, headers, and bypass rules, yet enabling caching without understanding data scope risks leaking responses across users.

For `/api/me`, `/api/orders`, or session-dependent data, keep **shared proxy caching disabled by default** until strict isolation and verification are designed. Headers like `Cache-Control: private, no-store` set by the app communicate policy to intermediaries, provided Nginx is not configured to ignore them.

### 8.2. CORS Needs One Consistent Owner

CORS is the browser mechanism governing whether JavaScript on one origin may read responses from another origin. Nginx can add `Access-Control-Allow-*` headers or answer preflights, while the application may need to decide allowed origins per user/tenant.

A practical rule is **assigning one layer as the CORS policy owner per API**, rather than having Nginx and the backend emit conflicting headers. Never return `Access-Control-Allow-Origin: *` with credentials enabled as a universal CORS shortcut; browsers disallow that combination.

Nor is CORS an **API authentication or authorization mechanism**: non-browser clients call APIs directly. Access checks must still be enforced by the application or authorized gateway.

### 8.3. Trusted Headers Are Not Proof of Authentication

Nginx can forward request context:

~~~nginx
proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
proxy_set_header X-Request-ID $request_id;
~~~

These help the backend understand host, IP, scheme, and correlation ID. However:

- `X-Forwarded-For` can contain client-injected entries; define trusted proxy hops and never use arbitrary IPs for authorization.
- `$host` originates from the request/virtual host and must be handled carefully when building absolute URLs or redirects.
- `X-Request-ID` helps correlate logs, **not authenticate requests**.
- Gateway-asserted user/role headers are trustworthy only if clients **cannot reach the backend directly to spoof them**, and the inter-service channel is secured.

An important configuration trap: `proxy_set_header` is inherited **as a group**. Declaring a new `proxy_set_header` inside a location drops parent custom headers there. Redeclare all needed headers in the location or include a snippet in the right context.

## 9. Reference Architecture: Clear Gateway Responsibilities

This example assumes Nginx receives HTTPS for an SPA and API. Backends run HTTP on an internal network, two app replicas support all API routes, and authentication/sessions are designed to support load balancing.

~~~nginx
# Complete example illustrating http context structure.
# Do not wrap in http {} if file is already included inside http.
http {
    log_format edge_trace
        'rid=$request_id host=$host method=$request_method '
        'uri=$uri status=$status upstream=$upstream_addr '
        'upstream_status=$upstream_status '
        'request_time=$request_time upstream_time=$upstream_response_time';

    upstream app_api {
        server 10.0.0.11:8080;
        server 10.0.0.12:8080;
    }

    server {
        listen 80;
        server_name app.example.test;
        return 308 https://app.example.test$request_uri;
    }

    server {
        listen 443 ssl;
        server_name app.example.test;

        ssl_certificate /etc/nginx/tls/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/privkey.pem;

        root /srv/www/frontend;
        index index.html;
        access_log /var/log/nginx/app.access.log edge_trace;
        error_log /var/log/nginx/app.error.log warn;

        # Preserve backend business status/responses.
        proxy_intercept_errors off;

        # Shared headers for proxy locations that do not declare
        # their own proxy_set_header at a lower level.
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Request-ID $request_id;

        # Nginx-only liveness, NOT representative of backends.
        location = /edge-health {
            allow 127.0.0.1;
            deny all;
            return 200 "nginx edge ready\n";
        }

        # Static frontend: Nginx handles file lookup.
        location /assets/ {
            try_files $uri =404;
        }

        # API: application handles detailed routes, auth,
        # sessions, data, and business errors.
        location /api/ {
            proxy_connect_timeout 3s;
            proxy_read_timeout 30s;
            proxy_pass http://app_api;
        }

        # Extra IP restriction; does not replace RBAC inside app.
        location /admin-api/ {
            allow 10.0.0.0/8;
            deny all;
            proxy_pass http://app_api;
        }

        # SPA frontend; must not capture API paths.
        location / {
            try_files $uri $uri/ /index.html;
        }
    }
}
~~~

**Example assumptions:** TLS files, frontend directory, and log directories exist; backends listen on port 8080; configuration sits in the right context. `/api/` and `/admin-api/` both **preserve their URI prefixes** when forwarded to the app because `proxy_pass http://app_api;` omits a URI part. The app must define the matching routes.

Important points to read accurately:

1. **`/edge-health` only verifies Nginx can answer**, not that backends, databases, or session stores are healthy. Maintain separate readiness endpoints and monitoring for the application.
2. `/admin-api/` adds only network restriction. Users on allowed IPs must still be authenticated and authorized by the app; if Nginx sits behind a load balancer, review real-IP handling.
3. `proxy_intercept_errors off` lets the API preserve application error responses; upstream connection failures still generate 502/504 at Nginx.
4. `X-Request-ID` is passed by Nginx for log correlation. The application must actually log that ID to enable cross-tier tracing.
5. Client-side HTTPS **does not mean** Nginx → backend HTTP is encrypted. If TLS is required internally, configure upstream HTTPS with certificate verification and suitable network controls.
6. Addresses like `example.test`, IPs, and file paths are illustrative and do not make a runnable environment by themselves. Never deploy this example directly to production without substituting real config.

### Where Should a New Policy Live?

| New Requirement | Primary Owner | Explanation |
| --- | --- | --- |
| Redirect all HTTP to HTTPS | Nginx | Clear transport/edge behavior |
| Route `/api/` requests to a backend cluster | Nginx | Edge routing |
| Only the order owner may view `/api/orders/123` | Application/authorization service | Requires caller identity and object data |
| Sessions expire after 30 minutes of inactivity | Application/session service | Session lifecycle management |
| HTTP bodies exceeding a size cap | Nginx and/or application | Nginx protects resources; app still validates payload |
| Free-tier accounts capped at 5 exports/day | Application/policy service | Requires account, quota, and persistent state |
| Deduplicate orders sharing an `Idempotency-Key` | Application and database | Prevents duplicates on retries/timeouts |
| Never cache responses with personal data | App defines policy, Nginx enforces | Align HTTP cache contract and cache keys |
| Determine whether upstream returned 502 or app returned 409 | Both Nginx and app logs | Each tier holds distinct diagnostic data |

## 10. WebSocket and gRPC: The Boundaries Remain the Same

### WebSocket

When a client opens WebSocket, Nginx proxies the upgrade handshake and relays data over the established connection. The application remains responsible for authentication, channel authorization, chat-room state, and business messages.

~~~nginx
# http context:
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

# Inside HTTP server:
location /ws/ {
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
    proxy_read_timeout 1h;
    proxy_pass http://app_api;
}
~~~

`map` sits in `http`, while `location` sits inside `server`. Because this location defines `proxy_set_header`, declare all required headers to send to the backend. Long-lived WebSocket connections may require pub/sub event distribution across application replicas; upstream affinity alone does not synchronize chat state across replicas.

### gRPC

If the application uses gRPC, Nginx requires `grpc_pass` and compatible HTTP/2 setup; the backend owns service/method names, auth, and gRPC status codes. A gRPC response can carry HTTP/2 status `200` yet contain a **non-zero gRPC status in trailers**; never conclude a business call succeeded solely from the HTTP code.

Conversely, connection failures between Nginx and the gRPC server generate gateway/transport errors. Combine Nginx logs, client-side gRPC statuses/trailers, and application tracing to pinpoint the failing layer.

## 11. Identifying the Failing Layer from Status Codes and Logs

### 11.1. Traces to Correlate

In Nginx, use a log format in `http`:

~~~nginx
log_format request_trace
    'rid=$request_id host=$host method=$request_method '
    'uri=$uri status=$status '
    'upstream=$upstream_addr upstream_status=$upstream_status '
    'upstream_connect=$upstream_connect_time '
    'upstream_response=$upstream_response_time '
    'request_time=$request_time';
~~~

Then attach `access_log ... request_trace;` in the appropriate server. Under the same ID, application logs should capture route/controller name, protected internal user identifier, business error details, and trace links (without logging tokens, cookies, passwords, or unnecessary sensitive data).

| Evidence | Likely Explanation | Next Check |
| --- | --- | --- |
| `status=403`, empty `upstream_status` | Likely blocked by Nginx before proxying | `allow`/`deny`, WAF/auth module, error log |
| `status=403`, `upstream_status=403` | Likely rejected by backend | App logs, RBAC, caller identity, resource check |
| `status=404`, no upstream | Likely Nginx file lookup or unmatched location | `root`, `alias`, `try_files`, and routing |
| `status=404`, `upstream_status=404` | Backend returned 404 | URI received by backend and app routing/resource |
| `status=409`, `upstream_status=409` | Application reported conflict | App logs and business rules |
| `status=502`, upstream connect failed | Nginx could not talk to backend | IP/port, network, app status, error log |
| `status=504` with high upstream time | Backend slow or timed out | Timeouts, CPU, DB, dependencies, traces |
| `status=429`, no upstream | Likely Nginx rate limit | `limit_req`, real IP, status config |
| `status=429`, `upstream_status=429` | Likely application per-account quota | App quotas and logs |

A single request can hit multiple backends due to retries or internal redirects; `$upstream_addr` and `$upstream_status` can hold **multiple values**. Read them carefully rather than assuming one request hits only one backend.

Nginx also records log-only codes like **499** when a client disconnects before Nginx finishes the response. This is an access-log status code, not a standard HTTP status sent to the client in that situation.

### 11.2. Outside-In Troubleshooting Sequence

**Step 1 — Verify binary and configuration**

~~~bash
nginx -V 2>&1
sudo nginx -t
sudo nginx -T
~~~

`nginx -V` reports version and build options; `nginx -t` validates syntax/conditions; `nginx -T` prints included files. `nginx -T` output may contain internal details or secrets, so protect it carefully. Never treat passing `nginx -t` as proof the backend is healthy.

**Step 2 — Send a request to the right host and port**

These commands illustrate testing if Nginx listens on HTTPS port 443 at `127.0.0.1` with valid certificates:

~~~bash
curl -i --resolve app.example.test:443:127.0.0.1 \
  https://app.example.test/api/orders/123

curl -i --resolve app.example.test:443:127.0.0.1 \
  https://app.example.test/edge-health
~~~

If test certificates use a private CA, pass `--cacert /path/to/lab-ca.pem` rather than disabling TLS verification out of habit. The second request may return `403` if Nginx sees an IP outside the allowlist, and even `200` only proves the edge is up.

**Step 3 — Inspect what the backend actually received**

Check application logs by correlation ID to confirm URL, method, `Host`, scheme, trusted IP, and session info. If the app returned 404, distinguish "no matching route" from "object missing or hidden."

**Step 4 — Pinpoint the tier emitting the error**

Combine client status, upstream status, upstream address, and Nginx error log. If Nginx returned 502, check connectivity; if the backend returned 409/422, check business logic; if edge returned 403, check access policies; if app returned 401, check session/token.

**Step 5 — Verify deploy/retry effects**

Repeat requests with the same cookie across multiple calls and backend replicas to catch non-shared local sessions. On mutating endpoints, test idempotency, timeouts, and retries without replaying real payment calls.

## 12. Common Architectural Anti-Patterns

| Mistake | Consequence | Better Design |
| --- | --- | --- |
| Encoding all business rules in `location`/regex | Hard to govern permissions and API versions; brittle configs | Nginx handles edge routing; app manages domain routes |
| Treating IP allowlist as user authentication | Users from the same IP can access unauthorized data | App authenticates and checks RBAC/object permissions |
| Storing sessions solely in one backend's RAM | Intermittent logouts under load balancing | Shared session store or suitable stateless design |
| Using `ip_hash` to patch all session bugs | Fails under NAT, scaling, or backend failure | Fix session architecture first; affinity is secondary |
| Enabling `proxy_intercept_errors` for all APIs | Business JSON errors turn into HTML pages | Keep app responses intact when needed; customize intentionally |
| Retrying POST without idempotency | Duplicate orders or double charges | Idempotency keys and database constraints |
| Treating 502/504 as business validation errors | Wrong-layer debugging, unsafe client retries | Separate gateway/transport errors from app statuses |
| Shared caching on session-dependent endpoints | Risk of leaking data between users | App defines cache policy; Nginx validates and enforces |
| Blindly trusting `X-Forwarded-For` from Internet | IP spoofing bypasses rate limits and IP checks | Trust only explicitly configured proxy hops |
| Monitoring only HTTP status for gRPC | Misses errors in gRPC trailers | Track gRPC status and app logs/traces |
| Treating Nginx `/health` as whole-system health | Nginx stays green while app/DB are down | Separate edge liveness, app readiness, and dependency health |

## 13. Case Studies

### Exercise 1 — Who Owns What?

For each requirement, identify the primary handler:

1. Redirect HTTP port 80 connections to HTTPS.
2. Route `/api/` to two backend replicas.
3. Verify the caller owns order `123`.
4. Return an error when order quantity exceeds inventory.
5. Cap traffic at 10 requests/sec per IP at the public gateway.
6. Cap free-tier accounts at 5 exports/day.
7. Keep users logged in when one backend goes down.
8. Record which server replied and which business route executed.

**Suggested answers:** (1) Nginx; (2) Nginx; (3) application/authorization service; (4) application; (5) Nginx is the right edge protection layer, accounting for trusted real IP; (6) application/policy service; (7) application/session architecture; (8) both Nginx and the application linked by a shared correlation ID.

### Exercise 2 — Distinguishing Three Errors with the Same "Failed to Fetch Order" Symptom

Suppose a client calls `GET /api/orders/123`:

- **Case A:** Nginx logs `status=404`, no upstream.
- **Case B:** Nginx logs `status=404 upstream_status=404`.
- **Case C:** Nginx logs `status=502`, error log shows upstream connect error.

**Analysis:**

- A: check Nginx `server`/`location` matching, `try_files`, or direct 404 returns; do not jump to concluding the order does not exist.
- B: the request reached the backend and the backend returned 404; check the URI Nginx sent, app routes, and caller permissions.
- C: communication failure to the backend; check IP/port, network, app listener, and error logs. Never turn 502 into 404 to display "order not found."

### Exercise 3 — Unstable Login After Scaling

An app runs two backends A/B in one upstream. Some `GET /api/me` requests return 200 while others return 401, even with the same session cookie.

**Question:** Is Nginx selecting the wrong upstream? Should you enable `ip_hash` right away?

**Hint:** Not enough evidence to blame Nginx. Check whether both backends share the session store, token signing keys, cookie settings, clock sync, issuer/audience, and revocation logic. `ip_hash` might reduce errors temporarily in some scenarios, yet fails to guarantee correctness when backends change or clients use NAT.

### Exercise 4 — POST Timed Out Yet Order Was Created

A client sends `POST /api/orders`; Nginx returns 504; the user retries and two orders exist.

**Analysis:** 504 only means the gateway got no response within the timeout—not that the first attempt never wrote data. The application needs idempotency and unique constraints/transactions to handle repeats safely. Nginx can tune timeouts and retries, yet cannot replace the business guarantee that "one order-creation intent executes only once."

### Exercise 5 — Backend Returns 409 Yet Client Receives HTML 404

An API normally returns structured JSON errors. After a config edit, clients receive generic HTML error pages for certain backend status codes.

**Where to check:** inspect `proxy_intercept_errors`, `error_page`, internal redirects, and raw backend responses; trace how Nginx forwards statuses and bodies. To preserve business JSON payloads, avoid generic HTML error interception on API routes. Do not guess solely from a `Content-Type` header.

## 14. Operational Principles and Conclusion

Check responsibility boundaries before any change using six questions:

1. **Is this an edge concern or a business-domain concern?** Choosing a backend differs from deciding what a user may do.
2. **Who owns identity and sessions?** Forwarding cookies/tokens is not verifying or storing sessions.
3. **Who decides error codes and payloads?** Business 409/422 differs from backend communication 502/504.
4. **Does the action mutate data or trigger side effects?** If so, retries must pair with application idempotency.
5. **Do caching, CORS, and forwarded headers have a clear owner?** Avoid conflicting rules or trusting spoofed input.
6. **Which logs prove where the error originated?** Combine request ID, Nginx status, upstream status, and application traces to locate the exact tier.

A reliable reverse proxy **excels at the edge**: accepting connections, routing, load balancing, enforcing resource limits, securing transport, forwarding responses, and providing observability. The application **excels at business logic**: identity, resource permissions, sessions, validation, transactions, retry safety, and error contracts. When both layers coordinate via clear URIs, headers, statuses, cookies, and logs, systems scale cleanly without sacrificing correctness or security.
