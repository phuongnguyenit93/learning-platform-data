# Responsibilities Handled by Nginx vs. Backend Applications

In a web system, Nginx typically sits in front of applications. Because it sees nearly every HTTP request, Nginx can solve many problems such as routing, TLS, rate limiting, load balancing, and logging. However, **receiving a request does not mean handling all of the request's business logic**. Drawing a clear boundary between Nginx and backend applications keeps configurations clean, reduces security mistakes, and keeps the system easy to evolve.

This lesson belongs to the **Architecture** section of the `NETWORK_PROXY_NGINX` module and focuses on: which responsibilities fit the **Nginx web server/reverse proxy**, which belong in the **backend**, and where both layers must collaborate. This underpins hands-on work with virtual hosts, locations, upstreams, load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting in front of backends.

## 1. Starting from Two Types of Responsibility

Suppose an e-commerce system has a web UI, two API replicas, and a database:

~~~mermaid
flowchart LR
    C["Browser<br/>HTTPS"] --> N["Nginx<br/>HTTP entry point"]
    N -->|"Static content"| F["HTML / CSS / JS / images"]
    N -->|"Proxy /api/"| A["API instance A"]
    N -->|"Proxy /api/"| B["API instance B"]
    A -->|"Business logic and queries"| D[("Database")]
    B -->|"Business logic and queries"| D
    A -.-> K[("Cache / auxiliary services")]
    B -.-> K
~~~

In this model, Nginx answers **"how is a request accepted, protected at the edge, and routed?"** The application answers **"is this request business-valid, what is the user permitted to do, and what data must be read or modified?"** The database handles storage and queries under granted privileges.

For example, when a user clicks **Pay**:

1. Nginx receives the HTTPS request `POST /api/orders/42/pay`, enforces configured technical limits, and forwards the request to an API instance.
2. The backend authenticates the user, verifies authorization on order 42, checks order state, price, and payment rules.
3. The backend coordinates with the database and payment service, executing transaction controls or idempotency checks as needed.
4. The backend produces the business result; Nginx forwards the HTTP response back to the browser and logs operational metrics.

**Nginx should not decide whether an order is eligible for payment.** Conversely, the application typically should not manage public TLS certificates or implement custom load-balancing algorithms across its own replicas when Nginx handles that layer.

## 2. Responsibility Assignment Matrix

In the table below, **"Primary"** indicates the layer that normally owns the decision; **"Supporting"** indicates a layer that can add controls without automatically replacing the primary layer.

| Responsibility | Nginx | Backend / Other Component | Boundary to Understand |
| --- | --- | --- | --- |
| Accepting HTTP(S) at entry point | **Primary** when Nginx is at the edge | Client, upstream CDN/LB may participate | TLS termination point depends on actual architecture |
| Selecting virtual host by domain | **Primary** | App may inspect `Host` to build URLs | `server_name` routes by domain, unaware of business permissions |
| Routing by URL path | **Primary** at proxy boundary | **Primary** for internal API routes | `/api/` routes to API service; `/api/orders/{id}` belongs to backend router |
| Serving static files | **Primary** when files sit on Nginx host | App or object storage can also serve | Static assets do not require the app to render every request |
| Upstream selection, load balancing | **Primary** when Nginx acts as LB | App must support running multiple replicas | Splitting traffic does not share sessions or transactions |
| TLS/HTTPS | **Primary** on TLS leg terminated by Nginx | Front/back legs can use separate TLS | Client → Nginx TLS does not encrypt the next leg by default |
| Request size and rate controls | **Primary** at edge per config | Backend enforces quotas and product rules | IP rate limits differ from per-account quotas |
| Identity verification | Can **support** via Basic Auth or auth subrequest | **Primary** in app / identity system | Early proxy rejection cannot authorize per-record access |
| Order, account, role authorization | Unsuitable as final decision maker | **Primary** in backend | Permissions depend on user, target resource, and business context |
| Input validation | HTTP syntax/size bounds | **Primary** for schemas and business rules | Nginx does not know unit prices, stock, or order status |
| SQL, transactions, data writes | Not a reverse proxy job | **Primary** in backend + DB | Proxy should not hold business database credentials |
| HTTP response caching | Can be **Primary** with `proxy_cache` properly configured | Backend defines cacheability and invalidation; app cache may use Redis | Personalized content demands strict cache controls |
| Response compression, certain HTTP headers | **Primary or Supporting** | Backend sets `Content-Type` and semantic headers | Avoid conflicting header mutations across both layers |
| WebSocket or gRPC proxying | **Primary** for protocol forwarding | Backend implements messages and logic | Requires matching `Upgrade` or `grpc_pass` config |
| Logging, metrics, tracing | **Primary** for proxy-layer telemetry | **Primary** for business events, DB, and cross-service traces | Use a request ID to correlate both views |
| Preventing duplicate transaction execution | Cannot guarantee via LB/retries alone | **Primary** in backend and data layer | Payment POSTs require business-layer idempotency |
| Service health checking | Can aid upstream selection via connect/error signals | Backend exposes meaningful health/readiness endpoints | Defining `upstream` does not automatically enable active health checks |

From this matrix, a clear design heuristic emerges: **rules tied to protocols, connections, or edge resources** naturally fit Nginx; **rules tied to users, data, and business intent** belong in the backend. Shared concerns like security, caching, and observability span both layers.

## 3. Which Specific Jobs Does Nginx Perform?

### 3.1. Accepting Connections and Routing Requests to the Right Service

Nginx listens on ports 80 and 443, handles HTTP/HTTPS, and distinguishes domains using `server` blocks. Inside a `server` block, Nginx selects a `location` based on URI and Nginx matching rules. Outcomes include:

- Serving `/assets/app.js` directly from disk.
- Forwarding `/api/users` to the API upstream group.
- Forwarding `/images/` to a separate image service.
- Returning 404 or 403 per proxy policy.

Nginx picks destinations from protocol-level metadata. **The backend still runs its own router**: one Nginx `location /api/` can forward hundreds of routes like `GET /api/orders` and `POST /api/orders` to the backend; the application decides which routes are valid and what each does.

Nginx can also rewrite or redirect, but distinguish the two: a **redirect** returns a 3xx status forcing the browser to make a new request; **`proxy_pass`** forwards server-side while the browser address bar normally stays unchanged.

### 3.2. Managing Upstream Connections and Load Balancing

An `upstream` block lets one logical name point to multiple replicas of a service. Nginx distributes requests using default round-robin or other configured algorithms, utilizing resources efficiently and helping maintain availability if one backend fails.

However:

- If all backend replicas share one failing database, adding backend replicas will not fix the database outage.
- If backends store sessions in per-instance RAM, a request hitting a different replica loses state. You need shared session storage, suitable tokens, or appropriate stickiness/consistency.
- If Nginx is the sole entry point, it can also be a single point of failure. High availability requires designing redundancy across proxy, network, and data tiers.
- Retrying requests with side effects carelessly can execute business actions twice. Idempotency must be enforced in the backend/data layer.

In standard Nginx builds, parameters like `max_fails` and `fail_timeout` provide passive upstream failure detection across live traffic. Do not assume active `/health` polling exists merely from defining an `upstream`; active health checks depend on product edition or external tooling.

### 3.3. Protecting and Optimizing the HTTP Layer

Nginx can enforce body size limits, timeouts, request rate limits, IP access rules, and connection handling. It can also compress responses, buffer data, and cache responses when enabled. These mechanisms protect edge resources and reduce load on backends.

A **10 req/sec/IP** limit at Nginx does not replace a product rule like **100 verification code sends per account per day**. Attackers can rotate IPs, and legitimate users may share an IP behind NAT. The backend must enforce per-account quotas, lockouts, and abuse detection based on identity and behavior.

Nor is Nginx a complete WAF out of the box merely because it sits at the edge. Detecting and blocking advanced HTTP attacks depends on dedicated WAF modules, WAF services, or extra security layers. For user data, the backend must still validate inputs and encode/escape outputs in context.

### 3.4. Recording HTTP Exchange Telemetry

Nginx observes request arrival times, URIs, status codes, contacted upstreams, proxy processing durations, and network or protocol errors. This visibility is vital for distinguishing whether a request was rejected at the proxy or stalled inside the backend.

Nginx **does not automatically know** which SQL index a query used, how much inventory was deducted, or whether an order failed due to an expired promo code. Those events require logs, metrics, and tracing from the backend, DB, or relevant services.

## 4. What Must the Backend Application Own?

### 4.1. Authentication and Per-Resource Authorization

The backend must verify who is calling the API, whether the session/token is valid, and whether the user is permitted to act on **that exact resource**. For example:

~~~text
GET /api/orders/42

Nginx:   Forwards request to API, enforces HTTP limits.
Backend: Who is the caller? Who owns order 42?
         Does the order state allow viewing?
         Which fields may be returned?
Database: Returns rows for the query executed by the backend.
~~~

Nginx can block IPs, require Basic Auth on an admin path, or call an auth service via `auth_request` when configured. Yet the decision **"can user A view user B's order?"** must be enforced where data and ownership are understood—normally the backend. Even with an upstream auth gateway, backends still need an explicit trust model and authorization checks.

### 4.2. Business Rules and Data Consistency

Calculating totals, checking stock, confirming payments, granting entitlements, emitting audit events, or preventing duplicate orders require system state awareness. The backend is responsible for:

1. Validating schemas and business invariants.
2. Executing database/service operations with appropriate privileges.
3. Managing transactions, error handling, retries, and business-level idempotency.
4. Returning meaningful HTTP statuses (400, 401, 403, 404, 409, 422, 500...) and structured response bodies.
5. Recording audit events for compliance, traceability, and incident response.

For example, Nginx should never implement logic like "10% discount on orders over 2 million VND" using convoluted `rewrite` rules. Whenever promotion rules change or database consistency matters, that logic must be tested and deployed with the business application.

### 4.3. Managing Business Data and Secrets

Normally the backend holds database credentials, follows least-privilege access, manages connection pools, runs transactions, and executes queries. Nginx handles HTTP traffic and **does not need** business database passwords for API proxying. Passing through Nginx is also never a reason for the backend to blindly trust client-supplied input.

Resources are protected in depth: Nginx constrains the entry point; the backend enforces identity and authorization; the database enforces data permissions and integrity constraints. Layers reinforce one another so a single proxy misconfiguration does not expose private data to the public.

## 5. Config Example: Seeing the Boundary Directly in Nginx Config

Assume the frontend UI lives at `/srv/shop-ui`, the API runs on two internal hosts, and Nginx terminates TLS for `shop.example.test`. The snippet below belongs in Nginx's **`http`** context; IPs, directories, and certificates are illustrative and must match your real environment.

~~~nginx
# Configuration inside http { ... }
upstream shop_api {
    server 10.0.1.11:8080 max_fails=3 fail_timeout=10s;
    server 10.0.1.12:8080 max_fails=3 fail_timeout=10s;
    keepalive 32;
}

limit_req_zone $binary_remote_addr zone=api_per_ip:10m rate=10r/s;
limit_req_status 429;

log_format edge '$remote_addr "$request" status=$status '
                'request_time=$request_time upstream=$upstream_addr '
                'upstream_status=$upstream_status '
                'upstream_time=$upstream_response_time request_id=$request_id';

server {
    listen 80;
    server_name shop.example.test;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl;
    server_name shop.example.test;

    ssl_certificate     /etc/nginx/certs/shop.crt;
    ssl_certificate_key /etc/nginx/certs/shop.key;

    root /srv/shop-ui;
    index index.html;
    access_log /var/log/nginx/shop-access.log edge;

    location /assets/ {
        try_files $uri =404;
        expires 1h;
    }

    location /api/ {
        limit_req zone=api_per_ip burst=20 nodelay;
        client_max_body_size 2m;

        proxy_pass http://shop_api;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Request-ID $request_id;
        proxy_set_header Connection "";

        proxy_connect_timeout 3s;
        proxy_send_timeout 30s;
        proxy_read_timeout 30s;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
~~~

**Lines showing Nginx responsibilities:**

- **`listen`, `server_name`, `ssl_certificate`:** define entry point and TLS.
- **`location /assets/` and `try_files`:** decide whether static files are served directly.
- **`location /api/` and `proxy_pass`:** route API requests to backends, preserving the path when `proxy_pass` has no URI suffix.
- **`upstream shop_api`:** defines the backend pool and distributes requests.
- **`limit_req`, `client_max_body_size`:** enforce request rate and body size limits at the edge.
- **`proxy_set_header`:** passes context headers to backends; the application must know which headers to trust.
- **`proxy_*_timeout`, `access_log`:** govern upstream wait behavior and proxy observability.

**What is absent from this config:** checking which orders a user may view, pricing, inventory, coupon deductions, database transactions, or payment states. Those belong in the backend API handlers, services, and data layer.

### One Configuration Detail That Can Break an API

In a basic prefix `location /api/`, two forms have very different effects:

~~~nginx
location /api/ {
    proxy_pass http://shop_api;
}
# Request /api/orders/42 -> backend receives /api/orders/42

location /api/ {
    proxy_pass http://shop_api/;
}
# Request /api/orders/42 -> backend receives /orders/42
~~~

Adding a trailing **/** URI to `proxy_pass` makes Nginx replace the matched `/api/` prefix with `/`. If the backend only registers `/api/orders/42`, the second form causes 404 errors even though the backend is healthy. URI replacement rules have exceptions for regex locations, rewrites, and variable-based `proxy_pass`; do not overgeneralize this example to every location type.

### Do Not Overlook Environment Assumptions

This example uses HTTPS from client to Nginx and plain HTTP internally to backends; if your environment requires encrypting the backend leg, configure HTTPS upstreams and verify certificates per policy. Rate limiting by `$binary_remote_addr` uses the peer address seen by Nginx: behind a CDN/load balancer, that may be the proxy's IP rather than the end user's. When reading real client IPs from headers, trust only explicitly configured proxies rather than accepting arbitrary client-supplied headers.

The timeouts above apply to individual upstream communication phases; they are not an absolute cap on total transaction duration. Limits, load-balancing algorithms, and backend counts must be measured and tuned against real requirements.

## 6. Three Overlap Areas Easy to Misassign

### 6.1. Proxy Authentication vs. Application Authorization

A system may configure Nginx to allow `/admin/` only from an internal network, enforce Basic Auth, or call a login verification service. That is an **entry barrier**. Afterward, the backend must still check which account can read HR data, orders, or perform admin actions.

For instance, an authenticated user may only be authorized to view order 42. Nginx cannot tell whether they may view order 43 simply because both paths start with `/api/orders/`. Per-resource authorization is a business decision requiring data and context.

If Nginx injects or forwards identity headers like `X-User-ID` from an auth service, the backend may trust them **only when requests are guaranteed to arrive exclusively through that trusted proxy layer**. Never allow internet clients to reach the backend directly and spoof identity headers.

### 6.2. Edge Rate Limiting vs. Account Quotas

Nginx excels at technical throttling such as requests/sec/IP or connection limits. The backend excels at rules like "an account can run at most three concurrent reports" or "a phone number can receive at most five OTPs within an interval."

| Scenario | Handled at Nginx | Handled at Application |
| --- | --- | --- |
| Client sends 1,000 req/sec to API | Rate limit/burst and reject early per policy | May flag abuse patterns and protect sensitive resources |
| One account requests OTPs repeatedly across many IPs | Per-IP throttling slows traffic but is insufficient | Quotas per account, phone number, time window, and risk score |
| User uploads an oversized file | `client_max_body_size` blocks early per config | Validates file type, upload permission, contents, and business quotas |
| Many users share one NAT IP | Per-IP limits can affect innocent users together | Quotas per authenticated identity and subscription tier |

In the example config, **`limit_req_status 429`** selects HTTP 429 for throttled requests; without it, the default status of `limit_req` differs. A 429 only means the request hit the configured limit, not that the user violated a product-level quota.

### 6.3. Reverse Proxy Caching vs. Application Caching

These two caches operate at different semantic levels:

- **Nginx proxy cache** stores HTTP responses by key, duration, and configured rules, serving hits without calling the backend.
- **Application cache** stores domain objects, query results, session state, or computed values, commonly in systems like Redis.

The backend knows which data is safe to cache and when invalidation is required: public pages may cache for long durations, while account data, order histories, or responses with cookies/authorization require extreme caution. Never enable shared proxy caching on personalized endpoints just to reduce load.

Nginx only caches when configured and eligible. Never assume every `GET` request is cached or that every backend header produces identical effects across all configurations.

## 7. WebSocket, gRPC, and Long-Lived Connections: Who Does What?

With ordinary REST APIs, one request produces one response relatively quickly. Other protocols alter how Nginx forwards traffic without changing where business logic executes.

| Traffic Type | What Nginx Must Do | What Backend Must Do |
| --- | --- | --- |
| HTTP API | Forward request/response, pick upstream, apply limits and timeouts | Handle API routes, data, permissions, and logic |
| WebSocket | Forward `Upgrade`/`Connection` headers, keep bidirectional proxy and suitable timeouts | Manage connections, chat rooms, session auth, events/messages |
| gRPC | Use gRPC forwarding config such as `grpc_pass` with HTTP/2 requirements | Define services/methods, process RPCs and messages |
| Streaming / Server-Sent Events | Manage buffering and timeouts so chunks are not held too long | Emit continuous events and handle client disconnects |
| Large files | Enforce size limits, buffer/spill, timeouts, and transfer | Verify permissions, file types, and storage workflow |

WebSocket begins with an HTTP handshake before switching to a bidirectional channel; Nginx must forward the required `Upgrade` headers. gRPC uses Nginx's dedicated forwarding mechanism over compatible HTTP/2. Do not assume a standard HTTP API `proxy_pass` block works unchanged for every protocol.

The application still produces WebSocket messages, handles RPCs, and enforces data integrity. Nginx remains the forwarding layer enforcing configured protocol and connection policies.

## 8. Troubleshooting: Is the Bug in Nginx, Backend, or DB?

When errors occur, assigning the fix accurately requires separating **where the error is observed** from **where the root cause originates**. A 504 displayed by Nginx may stem from the application waiting on a database query, while a 404 may come from either Nginx or the backend.

| Symptom | Primary Possibilities | What to Check |
| --- | --- | --- |
| HTTPS unreachable | DNS, firewall, certificate, port/TLS endpoint | DNS, entry connectivity, certs, Nginx error log |
| JS/CSS returns 404 while API works | Wrong `root`/`alias`/`try_files` or undeployed files | Static location config, file paths, access log |
| API returns 404 via Nginx but succeeds directly | Wrong location, rewrite, or trailing `/` in `proxy_pass` | Actual URI received by backend, proxy logs, backend router logs |
| **502 Bad Gateway** | Upstream refused connection, closed early, or sent invalid response | Nginx error log, host/port, backend process, network |
| **504 Gateway Timeout** | Nginx waited on upstream past timeout; backend may stall on DB/dependencies | Upstream timings, backend logs, DB queries |
| **413** on upload | Body exceeded limit at proxy or upstream layer | `client_max_body_size`, CDN/LB limits, backend limits |
| **429** on some requests | Rate-limit policy at proxy or application | Nginx logs, policy, quotas |
| API returns 403 for a specific order | Backend denied data access or Nginx matched a block rule | Upstream status, authorization logic, proxy rules |
| Users "randomly logged out" after scaling backend | In-memory per-instance sessions, cookies, or wrong reverse proxy headers | Session architecture, cookies, `Host`/scheme headers, instance logs |
| WebSockets disconnect frequently | Upgrade headers, timeouts, intermediate proxies, or backend close | Handshake, `proxy_read_timeout`, backend events |

**Log correlation example:** Nginx logs `status=502`, `upstream=10.0.1.11:8080`, and `upstream_status` empty or failed. That directs investigation to upstream connectivity or response validity. If `status=404` and `upstream_status=404`, the backend itself returned 404; inspect the forwarded path and API routing rules. Accurate diagnosis requires checking access logs, error logs, and backend logs together.

For sensitive requests, avoid logging full `Authorization` headers, cookies, bodies, or personal data in access logs. Proxy logs need enough operational detail while complying with system data-protection policies.

### Using a Request ID to Link Both Layers

A practical pattern is having Nginx generate a request ID and pass it downstream via header:

~~~nginx
proxy_set_header X-Request-ID $request_id;
~~~

The backend logs that ID alongside its own processing and forwards it to downstream services. When users report errors, you can trace:

~~~text
Nginx access log:
request_id=abc123 status=504 upstream=10.0.1.12:8080

Backend application log:
request_id=abc123 action=GET_/api/reports state=waiting_for_db

Database metrics:
Query latency rising, connection pool waiting
~~~

These lines are simulated data illustrating an investigation flow. Nginx itself cannot identify which SQL query is slow; the backend must log and correlate traces. In multi-proxy architectures, standardize request ID generation, sanitization, and propagation to avoid duplicates or trusting spoofed client headers.

## 9. Decision Process for Placing a New Feature

When asked to add a capability, ask sequentially:

1. **Does it require understanding business data?** If it needs order ownership, currency, stock, transaction state, or product rules, put the decision in the backend.
2. **Does it mainly involve connections, domains, paths, or protocols?** Routing, TLS termination, timeouts, and upstream forwarding are natural Nginx jobs.
3. **Does Nginx have enough information to do it safely?** IP blocking fits at the edge; preventing per-user OTP spam requires backend/identity services.
4. **If both layers participate, where is the authoritative source of truth?** Nginx can fail fast on technical limits; the backend is authoritative for business logic and per-object authorization.
5. **How will failures be observed and tested?** Each layer needs logs/metrics, request IDs, and dedicated tests; business API tests cannot be replaced by an Nginx syntax check.

### Common Design Mistakes

**Mistake 1 — Assuming "we enabled HTTPS" secures every hop.** HTTPS between browser and Nginx only encrypts that hop. If the network between Nginx and backends is untrusted, use TLS or appropriate protection on the backend hop too. Likewise, backend → DB links need their own security policy.

**Mistake 2 — Blindly trusting `X-Forwarded-For` or `X-User-ID`.** Clients can supply these headers. Trust identity headers only after establishing a trusted proxy chain, blocking direct backend bypass, and controlling which component may overwrite headers.

**Mistake 3 — Encoding product rules into locations and rewrites.** An `/api/` prefix belongs in routing; "how much refund a VIP user may claim" belongs in the backend because it depends on permissions, state, and data.

**Mistake 4 — Simply raising timeouts when a backend is slow.** Increasing `proxy_read_timeout` lets requests wait longer without fixing slow queries or exhausted DB pools. Measure time at each hop.

**Mistake 5 — Enabling proxy cache for all responses.** Caching responses carrying sessions, orders, or private access without strict rules risks leaking user data. The backend must emit explicit cache directives, and Nginx must obey safe config.

**Mistake 6 — Assuming load balancing makes retries business-safe.** Even with many upstream replicas, executing a payment `POST` twice causes serious damage without application idempotency or data constraints.

## 10. Practice Assigning Responsibilities

### Scenario A — Protecting an Order API

Requirement: curb bursts from a single IP, restrict customers to viewing only their own orders, and ensure payment actions never execute twice.

**Assignment:** Nginx rate-limits at the HTTP layer; the backend authenticates users and verifies order ownership; the backend and DB enforce idempotency and payment consistency. If a CDN/WAF exists, those add protection in front of Nginx.

### Scenario B — Serving a Web UI and API

Requirement: `/assets/` serves static files from the web host, `/api/` proxies to the backend pool, and UI route `/orders/42` serves a SPA.

**Assignment:** Nginx matches locations, serves files, and falls back to `index.html`. Browser JavaScript handles UI screen routing; the backend API decides what order data is returned. Nginx does not authorize whether the user may view order 42 just from the UI path `/orders/42`.

### Scenario C — Debugging a 504 During Report Generation

Requirement: after 30 seconds, users get 504 errors even though other APIs keep working.

**Investigation split:** inspect Nginx upstream logs/timeouts to confirm when waiting timed out; backend logs report generation duration; DB shows queries, locks, and connection pools. Once root cause is found, optimize queries, move work to an async queue, or tune timeouts appropriately.

### Scenario D — Real-Time Chat over WebSocket

Requirement: browsers keep chat connections open and exchange messages in real time.

**Assignment:** Nginx proxies the `Upgrade` handshake and long-lived connection to the chat service with suitable timeouts; the chat service authenticates participants, checks room permissions, handles message delivery, history, and connection state. Across multiple chat replicas, backend architecture needs an event/state-sharing mechanism across instances.

### Self-Assessment Questions

1. Nginx can reject `POST /api/orders` for an oversized body. Who decides whether the order exceeds the account's purchase limit, and why?
2. An API returns 404 through Nginx yet succeeds when called directly. Which details must you compare before changing the backend router?
3. Is IP rate limiting enough to stop one account from spamming OTPs across different networks? Which component must enforce per-identity quotas?
4. Why does HTTPS at the Nginx layer not automatically secure connections to the database?
5. When an upstream returns 502, can you conclude the entire backend service is down? Which logs and connection points should you check?
6. Why do Nginx proxy cache and an application's Redis cache need different storage policies?
7. When adding a backend replica, what properties must the application guarantee regarding sessions, idempotency, and data access?

When designing or troubleshooting an Nginx architecture, explicitly identify **who accepts the connection, who selects the service, who verifies data permissions, who persists data, and who logs each step**. Keeping this boundary sharp lets Nginx excel as a web server and reverse proxy while keeping business decisions where full context lives.
