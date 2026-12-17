# Nginx's Position in the Browser → Proxy → Application → Data Flow

When a user opens a website, the browser usually does not connect directly to the business-logic program or the database. In many systems, **Nginx sits at the edge of the HTTP layer**, receiving requests from the browser, choosing how to handle them, and forwarding the necessary requests to the application behind it. After the application accesses data and produces a result, the response travels back through Nginx to return to the browser.

This lesson places Nginx in its exact position within that architecture, from DNS, HTTPS, virtual hosts, and locations to upstreams, backends, and data stores. This is the foundation for practicing Nginx configuration as a **web server** and **reverse proxy**, before going deeper into load balancing, caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting.

## 1. The Overall Picture

Consider a retail application with a web UI, an order-management API, two running application instances, and a database. A common path for a dynamic request is:

~~~mermaid
flowchart LR
    B["Browser"] -->|"HTTPS: GET /api/orders/42"| N["Nginx<br/>Web server + Reverse proxy"]
    N -->|"Internal HTTP/HTTPS"| A1["Application A<br/>API"]
    N -->|"Internal HTTP/HTTPS"| A2["Application B<br/>API"]
    A1 -->|"Query data"| D[("Database")]
    A2 -->|"Query data"| D
    A1 -.->|"Read/write cache if any"| C[("Redis / cache")]
    A2 -.->|"Read/write cache if any"| C
    N -.->|"Serves static content directly"| S["HTML, CSS, JS, images"]
~~~

The arrows represent communication flows, not that every request passes through every component. An image request can terminate right at Nginx. An order request typically goes to the application, and then the application accesses the database. The browser does not need to know how many application instances sit behind it.

**Two important processing branches:**

1. **Static content:** The browser requests `/assets/logo.svg`; Nginx finds the matching file and returns it directly without calling the API.
2. **Dynamic content:** The browser requests `/api/orders/42`; Nginx selects an upstream and forwards the request to the application; the application checks permissions, reads data, and returns JSON for Nginx to pass back to the browser.

By common architectural convention, **Nginx is the HTTP entry point**, **the application owns business logic**, and **the database owns data storage and querying**. Nginx has modules for handling other protocols, but it does not automatically become a business application just by sitting in front of one.

## 2. What Is Each Component Responsible For?

| Component | What information does it receive? | Primary responsibility | Do not confuse with |
| --- | --- | --- | --- |
| **Browser** | URLs, HTML, JavaScript, JSON data, cookies | Issues HTTP(S) requests, runs UI, renders results | Where SQL executes or DB credentials live |
| **DNS** | Domain names, e.g., `shop.example.test` | Resolves domain names to target addresses | Reverse proxy; DNS does not process `/api/` paths |
| **Nginx** | TCP/TLS connections, HTTP requests, Host, path, headers | Terminates TLS when configured, selects virtual host/location, serves static files, proxies to backend, logs, and applies HTTP-layer policies | Program that calculates totals, confirms orders, or persists business data |
| **Application/backend** | Forwarded HTTP requests | Authentication, authorization, input validation, business logic, calling services and data stores | Internet router or mandatory public TLS endpoint |
| **Database** | Queries from the application over DB protocol | Maintains records, transactions, indexes, consistency | Public endpoint receiving user HTTP requests |
| **Cache/auxiliary services** | Commands from the application, sometimes from Nginx if configured | Reduces read/compute cost or supports sessions, queues, jobs | Mandatory presence in every request |

In front of Nginx there is sometimes a **CDN, WAF, or load balancer**; in that case, those components accept Internet connections first. Nginx's exact placement depends on deployment design, but its reverse-proxy role in the HTTP flow remains the same. A small system might have just one Nginx and one backend; a large system may have multiple proxy layers.

## 3. Tracing One Request End-to-End

Suppose a user accesses **https://shop.example.test/api/orders/42**. The following domain and IPs are illustrative only; they are not live services.

~~~text
Public domain: shop.example.test
Public entry-point IP: 203.0.113.10
Nginx:               :443 (HTTPS)
Backend A:           10.0.1.11:8080
Backend B:           10.0.1.12:8080
Database:            10.0.2.15:5432
~~~

| Step | Component | What happens |
| --- | --- | --- |
| 1 | Browser and DNS | The browser resolves the target address for `shop.example.test`; it may use a cached DNS record. |
| 2 | Browser and entry point | Establishes a TCP connection and TLS session if using HTTPS over TCP; verifies the certificate matches the domain. Over an open HTTP/2 connection, multiple requests can share one connection. |
| 3 | Nginx | Receives a request like `GET /api/orders/42`, reads `Host`, URI, method, and headers; selects the matching `server` block and then `location`. |
| 4 | Nginx → backend | Picks a server from the `upstream` pool, builds the forwarded request, adds configured headers, and sends it to the backend. |
| 5 | Backend → data | The application checks identity/access permissions, executes business logic, and queries the DB or cache when needed. |
| 6 | Backend → Nginx | The application generates an HTTP response, such as `200` with JSON, or `404`/`403` if invalid per business logic. |
| 7 | Nginx → browser | Nginx receives the upstream response and may log, buffer, or apply policies; then sends status, headers, and body to the client. |
| 8 | Browser | JavaScript processes JSON and updates the UI; a subsequent user action may trigger new requests. |

Example HTTP-level request and response:

~~~http
GET /api/orders/42 HTTP/1.1
Host: shop.example.test
Accept: application/json
Cookie: session=...
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":42,"status":"shipped"}
~~~

This illustrates application-layer HTTP content; over the Internet with HTTPS, HTTP data is encrypted inside the TLS session. The backend may use HTTP/1.1 even if the browser connects over HTTP/2; Nginx can speak different protocols on each hop.

Key takeaway: **Nginx does not create order records itself**. When a request needs data, the application decides which queries run, what permissions apply, and what the response means. Nginx primarily controls *requests reaching the right service* and *responses returning to the right client*.

## 4. How Does Nginx Decide Where to Forward a Request?

At the HTTP layer, three concepts work together:

- **server block (virtual host):** A configuration group for a port/address and domain name. For instance, `shop.example.test` and `admin.example.test` can be handled differently even on the same Nginx instance.
- **location:** Defines how to handle URIs inside a `server` block, such as `/assets/` for static files and `/api/` for the API.
- **upstream:** Name of a backend group. Nginx can distribute requests across multiple servers, defaulting to round-robin if no other algorithm is configured.

Routing model for the example:

~~~mermaid
flowchart TD
    R["Request arrives at Nginx"] --> H{"Which virtual host does Host match?"}
    H -->|"shop.example.test"| P{"Requested URI?"}
    H -->|"Other domain"| V["Corresponding server block<br/>or default virtual host"]
    P -->|"/assets/..."| F["Read static file"]
    P -->|"/api/..."| U["proxy_pass to api_backend"]
    P -->|"Other paths"| W["Return web UI / index.html"]
    U --> A["Application runs business logic"]
    A --> D[("DB / cache when needed")]
~~~

Nginx has more detailed `location` precedence rules than simple substring matching: exact (`=`), prefix (including `^~`), and regular expression locations have separate evaluation orders. In the example below, the `/api/` and `/assets/` prefixes suffice to distinguish the basic branches.

### Sample Configuration to Read Step by Step

The following snippet illustrates a common structure. It assumes DNS, certificates, UI directory, and backend addresses are prepared. Domains, IPs, and certificate paths must be replaced for the actual environment.

~~~nginx
# Inside the http { ... } context
upstream api_backend {
    server 10.0.1.11:8080 max_fails=3 fail_timeout=10s;
    server 10.0.1.12:8080 max_fails=3 fail_timeout=10s;
    keepalive 32;
}

# Redirect users from HTTP to HTTPS.
server {
    listen 80;
    server_name shop.example.test;
    return 301 https://$host$request_uri;
}

# HTTPS entry point.
server {
    listen 443 ssl;
    server_name shop.example.test;

    ssl_certificate     /etc/nginx/certs/shop.crt;
    ssl_certificate_key /etc/nginx/certs/shop.key;

    root /srv/shop-ui;
    index index.html;

    # Useful when correlating Nginx logs with backend logs.
    add_header X-Request-ID $request_id always;

    location /assets/ {
        try_files $uri =404;
        expires 1h;
    }

    location /api/ {
        proxy_pass http://api_backend;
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

**Reading the configuration by flow:**

1. Requests to port 80 are redirected to HTTPS; HTTPS requests to `shop.example.test` are handled by the `server` block on port 443.
2. **/assets/logo.svg:** Nginx looks up `/srv/shop-ui/assets/logo.svg` and returns it if it exists, otherwise returns `404`.
3. **/api/orders/42:** Nginx forwards the request to a member of `api_backend`; the backend receives path `/api/orders/42` and handles it.
4. **/orders:** Nginx can return `/srv/shop-ui/index.html` so the browser-side JavaScript router handles the UI route.

The timeout directives in the example bound individual waits for connecting, sending the request, and reading the response on the upstream side; they are **not** an absolute total cap on end-to-end business completion time. Retry, buffering, and client-side timeout behavior also depend on other settings.

### One Slash Changes the Path

With the prefix location `/api/`, the following two configurations are **not equivalent**:

~~~nginx
location /api/ {
    proxy_pass http://api_backend;
}
# /api/orders/42 -> backend receives /api/orders/42

location /api/ {
    proxy_pass http://api_backend/;
}
# /api/orders/42 -> backend receives /orders/42
~~~

In this basic prefix location case, when `proxy_pass` has a URI part of **/**, Nginx replaces the matched location prefix with that URI part. If the backend is coded to expect `/api/orders/42`, accidentally adding a trailing `/` to `proxy_pass` can cause the API to return `404`. This is a very common misconfiguration. URI replacement rules have additional exceptions for regex locations, variables, and rewrites; examine those separately when using them.

## 5. Why Have Upstreams and Multiple Backends?

A single backend is enough for a test environment, but production usually runs multiple replicas of the same application. **`upstream`** gives Nginx a logical name to send requests to that server group.

~~~text
Browser --HTTPS--> Nginx --HTTP--> app A :8080
                       |
                       +--HTTP--> app B :8080
~~~

Benefits include load distribution, the ability to continue serving if one replica fails, and scaling application replicas when needed. However, **Nginx does not automatically guarantee high availability**: if there is only one Nginx, Nginx itself remains a single point of failure; if both backends depend on a single DB, the DB is also a single point of failure.

Common Nginx editions support passive upstream failure checks based on real traffic interactions via parameters like `max_fails` and `fail_timeout` in the example; active health checks are conditional on product edition and configuration. Do not assume declaring two servers automatically provides a business-level health check at `/health`.

If the application keeps login state or shopping carts in each instance's local memory, shifting requests between A and B can cause inconsistencies. In practice, consider signed session cookies or a shared session store, data consistency, and designing backends with minimal local-state dependence. Load balancing does not substitute for sound application design.

## 6. TLS, Network, and Trust Boundaries

When a browser uses **https://**, it establishes a secure connection to **the TLS termination endpoint it actually reaches**. In the sample architecture, that point is Nginx:

~~~text
Browser == HTTPS/TLS ==> Nginx -- internal HTTP --> Backend -- DB protocol --> Database
~~~

Nginx decrypts the request to route at the HTTP layer, then opens another connection to the backend. If internal encryption is required, HTTPS can be configured from Nginx to the backend; if a CDN or load balancer sits in front, TLS may be terminated or re-established at one or more layers. **HTTPS between browser and Nginx does not automatically encrypt Nginx → backend or backend → DB.**

Reverse proxy headers carry important context:

| Header | What is it used for? | Caveat |
| --- | --- | --- |
| **Host** | Tells backend which domain name the client is accessing | Must be forwarded properly if backend routes by domain name |
| **X-Forwarded-For** | Carries the chain of IP addresses across proxies | Clients can spoof values; backend must only trust configured trusted proxies |
| **X-Real-IP** | Usually records client IP or the IP determined by a trusted proxy layer | If a CDN/LB sits in front, default `$remote_addr` may be that layer's IP |
| **X-Forwarded-Proto** | Tells backend the scheme seen by the proxy, usually `http`/`https` | If TLS terminated at a layer before Nginx, `$scheme` at Nginx may be `http` |
| **X-Request-ID** | Correlates logs of the same request across layers | Generation and forwarding rules must be consistent across the chain |

**Trust boundaries are critical:** for example, `$proxy_add_x_forwarded_for` appends the peer IP to the chain, yet the chain can already contain values sent by the client. The application must not treat the entire chain as proof of identity. If Nginx sits behind a trusted proxy, explicitly identify which proxy IPs are trusted and configure client-IP extraction accordingly. Likewise, backends should not accept direct Internet traffic if the design permits access only through the Nginx control point.

Security responsibilities differ at each layer: Nginx typically handles TLS, request size limits, rate limits, and edge access policies; the backend handles authentication, resource-level authorization, and input validation; the DB enforces data permissions and transactions. Passing through Nginx must never be treated as proof that a user is authorized to view an order.

## 7. Flows with Different Shapes

Not every browser request is a short HTTP request returning JSON. Positioning Nginx properly for other cases avoids confusion when scaling the system.

| Case | What does Nginx do? | Subsequent data flow |
| --- | --- | --- |
| **Static web / SPA** | Serves HTML, JS, CSS, images, or falls back to `index.html` | Browser loads UI code; JavaScript may call APIs separately |
| **REST/HTTP API** | Proxies requests by host/path, selects upstream | Backend runs business logic and calls DB/cache |
| **HTTP caching at proxy** | When enabled and configured properly, may serve stored response without calling backend | Must control cache key, TTL, and private data; does not auto-cache all APIs by default |
| **WebSocket** | Handles HTTP Upgrade and maintains bidirectional forwarding when configured | Client and backend exchange data over long-lived connection; timeouts must be suitable |
| **gRPC** | Uses gRPC proxying, e.g., `grpc_pass`, with appropriate HTTP/2 protocol requirements | gRPC backend receives RPCs; cannot arbitrarily substitute plain HTTP `proxy_pass` |
| **Large upload/download** | Can throttle or buffer request/response data per configuration | Must consider `client_max_body_size`, buffering, and timeouts |

For WebSocket, plain HTTP forwarding without proper `Upgrade`/`Connection` headers can cause the handshake to fail. When introducing WebSocket, design a dedicated `location` and test long-lived connections. For gRPC, verify HTTP/2 support and use the gRPC directive. These techniques extend the general **client → Nginx → service** path rather than replacing the layer positions.

**Caching at Nginx** also differs from caching inside the backend. Reverse-proxy caching stores HTTP responses per HTTP rules and Nginx config; Redis used by the application typically stores objects, sessions, or query results. A response containing personal order details must not enter a shared cache without a safe cache-key policy and data controls.

## 8. At Which Layer Do Errors Occur?

When users say "the website isn't working", you need to determine how far the request got. HTTP status codes help narrow down the issue but **do not prove which layer caused it**: both Nginx and the backend can generate `404` or `503`.

| Symptom | Possibilities to check | Where to observe first |
| --- | --- | --- |
| Domain cannot be resolved | Wrong DNS record, DNS cache, nonexistent domain | DNS and domain configuration |
| Certificate or TLS handshake error | Wrong domain/expired certificate, TLS config, or upstream TLS layer | Certificate, server block, and TLS endpoint |
| Unexpected **301/302** or redirect loop | Wrong HTTP/HTTPS redirect, backend sees wrong scheme, multiple proxy layers redirecting | Location/server block, `X-Forwarded-Proto`, and application |
| **404** | Nginx didn't find expected file/location, or backend lacks route/resource | Access log, `upstream_status`, URL received by backend |
| **502 Bad Gateway** | Nginx cannot connect to upstream, connection refused, or invalid upstream response | Nginx error log, backend port, application process |
| **504 Gateway Timeout** | Nginx waited past the timeout for upstream | Timeouts, backend latency, DB, and network |
| **413 Request Entity Too Large** | Body exceeds Nginx limit or a front proxy limit | `client_max_body_size` and upload limits |
| **429/503 under traffic spike** | Rate limit, overload, or service actively rejecting; exact code depends on config | Access log, limit config, and backend status |
| **499 in Nginx access log** | Client closed connection before Nginx completed the response | Processing time, client timeout, and per-layer logs |

Example: a request to `/api/orders/42` returns `404`. Do not rush to fix data in the DB. First ask whether the request was routed into `location /api/` or fell into `/index.html`; whether Nginx passed URI `/api/orders/42` or turned it into `/orders/42`; and whether the `404` was generated by Nginx itself or returned by the backend.

Conversely, when Nginx logs `"connect() failed (111: Connection refused) while connecting to upstream"`, the issue is in Nginx-to-backend communication: the service may not be running, is listening on the wrong port, is bound only to localhost, or is blocked by network policy. A `502` here does not mean the DB is broken.

## 9. Observing and Diagnosing Along the Path

Nginx has two basic log sources:

- **Access log** shows which requests arrived, status, timing, upstream address, and upstream status if configured to record those fields.
- **Error log** records incidents while Nginx handles requests, connections, or upstream communication; correlate timestamps and related requests.

A log format can be declared in the `http` context as follows:

~~~nginx
log_format edge '$remote_addr "$request" status=$status '
                'request_time=$request_time '
                'upstream_addr=$upstream_addr '
                'upstream_status=$upstream_status '
                'upstream_time=$upstream_response_time '
                'request_id=$request_id';

access_log /var/log/nginx/access.log edge;
~~~

Time variables are in seconds. **`$request_time`** measures total request processing time at Nginx; **`$upstream_response_time`** measures time associated with upstream communication. A request serving a static file usually has no `upstream_addr`. In retry or multi-upstream scenarios, upstream fields may contain multiple values. Do not infer DB latency from `request_time` alone.

A practical troubleshooting sequence:

1. **Verify from the client side:** does the domain resolve correctly, is HTTPS valid, what are the status and response headers/body?
2. **Check whether Nginx received the request:** locate the corresponding access log entry; inspect Host, URI, status, request ID, and timing.
3. **Verify routing:** which `server` block and `location` matched, did `proxy_pass` preserve or rewrite the path, and which upstream was actually called?
4. **Check Nginx → backend connectivity:** is the backend listening on the right address/port, and are the network path and timeouts suitable?
5. **Check the backend:** trace by request ID; check routes, business logic, application errors, processing time, and DB/cache connections.
6. **Check the data layer when evidence points there:** slow queries, locks, connection pool exhaustion, DB timeouts, or data errors.

Reference commands when you have access to the corresponding environment:

~~~bash
# Inspect status, headers, and connection details from the client side.
curl -i https://shop.example.test/api/health
curl -sv -o /dev/null https://shop.example.test/api/health

# Validate Nginx configuration syntax before applying.
nginx -t

# After configuration is valid and the operational change is approved.
nginx -s reload

# From a machine/network with direct connectivity to the backend:
curl -i http://10.0.1.11:8080/api/health
~~~

`curl` commands with illustrative domains only make sense once the corresponding environment is configured; do not use options that skip certificate verification to hide TLS errors. On real systems, service names, addresses, health routes, execution permissions, and reload methods (systemd, container, orchestration) may differ.

**How to deduce from logs:** if the access log shows `status=502` and `upstream_addr=10.0.1.11:8080`, the request reached Nginx and Nginx at least attempted that backend. If the backend has no matching request log, check the error log and connection state first. If the backend does have a log entry, use the request ID to locate business-logic or data-query errors. If the request does not appear in Nginx's access log, check DNS, network, and any upstream proxies in front.

## 10. Architecture Practice Exercises

**Scenario A — UI works, API returns 502.** The browser loads `/assets/app.js` but calling `/api/me` fails. Identify which branches the two requests took, which logs to check, and why successfully loading JavaScript does not prove the backend is running.

**Scenario B — API works directly, returns 404 through Nginx.** The backend returns data for `/api/orders/42`, while accessing via Nginx returns `404`. Compare the two `proxy_pass` variants with and without a trailing `/`, then check which URI the backend actually receives.

**Scenario C — Backend sees every request from the same IP.** The system sits behind a CDN and then Nginx. Distinguish the IP connecting directly to Nginx from the end-user IP, explain why an arbitrary `X-Forwarded-For` header must not be trusted, and identify where the trusted proxy list needs to be configured.

**Scenario D — 504 when exporting a report.** Requests reach Nginx normally, but the report-export API takes a long time querying the DB. Propose the order for checking `request_time`, `upstream_response_time`, backend logs, and DB queries; explain why merely increasing `proxy_read_timeout` does not fix the root cause.

### Self-Check Points After This Lesson

1. Why shouldn't the browser hold DB connection details and passwords, even when the site uses Nginx?
2. At which processing branch do `/assets/logo.svg` and `/api/orders/42` diverge?
3. How do virtual host, location, and upstream solve three distinct routing problems?
4. Which hop does HTTPS from browser to Nginx protect, and when is additional TLS needed on the backend hop?
5. Can you conclude the backend or DB is broken solely from HTTP 404, 502, or 504? What additional evidence is needed?

A good way to test your understanding is to redraw the flow for your real system, explicitly labeling the **public connection entry point**, **TLS termination point**, **backend address**, **data read/write layer**, and **where corresponding logs are written**. Once each hop is clearly distinguished, advanced configurations like load balancing, caching, WebSocket, gRPC, and rate limiting fall cleanly into place within the architecture.
