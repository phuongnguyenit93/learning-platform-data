# Limitations of Nginx Protection Against XSS, SQL Injection, CSRF, and DDoS

## 1. What Can Nginx Protect at the Edge Layer?

In the **NETWORK_PROXY_NGINX** module, Nginx is practiced as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting errors in front of backends.

Sitting in front of an application, Nginx is an important control point. It can terminate TLS, normalize certain requests, enforce size and rate limits, control IPs, attach security headers, route requests through a WAF, or reject unsuitable traffic. These controls shrink the attack surface and protect backend resources.

However, Nginx does not fully understand the application's business context. It does not know whether a string enters an HTML body, a JavaScript string, or an SQL query; it does not know whether a money transfer matches the user's permissions; nor can it independently validate a session-bound CSRF token unless the application supplies that mechanism.

This lesson focuses on four common risk categories:

- **XSS (Cross-Site Scripting):** untrusted data enters a page or DOM in a way that causes the browser to interpret it as executable content.
- **SQL injection:** untrusted data is concatenated into an SQL statement structure.
- **CSRF (Cross-Site Request Forgery):** a logged-in user's browser is tricked into sending a state-changing request to the application.
- **DDoS (Distributed Denial of Service):** massive request or traffic volume exhausts bandwidth, connections, CPU, memory, or backend resources.

Nginx can mitigate the impact of these risks, yet does not replace secure coding, application authorization, database hardening, a proper WAF, and network-layer DDoS protection services.

### Learning Objectives

After this lesson, you can:

1. Distinguish reverse-proxy protections from in-application protections.
2. Explain why Nginx cannot fix XSS and SQL injection flaws on its own.
3. Scope security headers such as `Content-Security-Policy` and `X-Content-Type-Options` properly.
4. Understand the role and limitations of a WAF when inspecting requests.
5. Explain why CSRF tokens and permission checks must live in the application.
6. Distinguish CORS from CSRF protection.
7. Classify DDoS across network, transport, and HTTP/application layers.
8. Configure `limit_req` and `limit_conn` for appropriate endpoints.
9. Restrict request sizes and set timeouts to reduce wasted resources.
10. Handle client IPs accurately when Nginx sits behind a load balancer.
11. Design logs and monitoring to spot anomalous requests without leaking secrets.
12. Build multi-layer testing before promoting configurations to production.

## 2. Responsibility Map for Defense

A web architecture typically consists of multiple layers:

~~~text
Internet
   |
   v
DDoS filtering / CDN / Edge WAF
   |
   v
Nginx reverse proxy
   |-- TLS termination
   |-- IP access control
   |-- rate / connection limits
   |-- request size and timeout
   |-- security response headers
   |-- optional WAF integration
   |
   v
Application
   |-- authentication / authorization
   |-- output encoding / HTML sanitization
   |-- parameterized SQL
   |-- CSRF token / Origin validation
   |-- business rules and quotas
   |
   v
Database / internal services
   |-- least privilege
   |-- network isolation
   |-- resource limits
   |-- audit
~~~

| Risk | How Nginx Can Assist | Layer That Must Address the Root Cause |
| --- | --- | --- |
| XSS | CSP, `nosniff`, WAF, blocking anomalous requests, TLS | Context-aware output encoding, safe DOM APIs, HTML sanitization in application |
| SQL injection | WAF, body/request limits, route controls, logging | Parameterized queries, identifier allowlists, least-privilege database accounts |
| CSRF | Forwarding trusted headers, route/method restrictions, WAF rules, coarse `Origin` checks | CSRF tokens, `SameSite`, `Origin`/`Referer` checks, and authorization in application |
| DDoS | Rate limits, connection limits, timeouts, body size, caching, and upstream protection | CDN/ISP scrubbing, network filtering, autoscaling, app quotas, and capacity planning |

Nginx is an ingress defense layer. By the time a request reaches Nginx, some bandwidth and network capacity have already been consumed. If upstream links or network gear are saturated, Nginx cannot restore choked Internet connectivity on its own.

## 3. Visibility Limits of Nginx

Nginx processes HTTP requests at the proxy layer, yet visibility depends on TLS architecture and enabled modules.

### 3.1. When Nginx Terminates TLS

When Nginx receives HTTPS and decrypts TLS at the HTTP server, it can inspect HTTP methods, URIs, request headers, and bodies per config/modules. A WAF integrated at this point can inspect HTTP content it is configured to support.

Even so, seeing a request body does not mean Nginx understands its business semantics. A JSON field could be a display name, HTML, an SQL parameter, or signed data; only the application knows how that field is used.

### 3.2. When Using TLS Passthrough in Stream

If Nginx uses `stream` to forward TLS untouched, the HTTP payload stays encrypted all the way to the backend. Nginx can read some `ClientHello` info such as SNI/ALPN when SSL preread is enabled, yet cannot inspect HTTP paths, cookies, tokens, HTML, SQL parameters, or CSRF tokens inside the ciphertext.

Therefore, you cannot expect an HTTP WAF running at an Nginx stream proxy to inspect HTTPS payloads when Nginx only performs passthrough. TLS termination must reside at a WAF/gateway capable of decrypting and inspecting, or at the backend.

### 3.3. Nginx Lacks Full Application Context

Nginx does not inherently know:

- Which tenant the current user belongs to.
- Whether the user is authorized to edit the requested record.
- Whether a value will enter JavaScript, an HTML attribute, or an SQL string.
- Whether the request contains a CSRF token matching the session.
- Whether an action violates a business quota.
- Whether an ordinary-looking HTTP string triggers dangerous dynamic SQL inside a stored procedure.

Never use regexes at the reverse proxy to replace backend validation, authorization, or parameter binding.

## 4. XSS: Nginx Can Mitigate Impact, Not Fix Unsafe Output

XSS occurs when untrusted data is interpreted by a browser as executable HTML, JavaScript, CSS, or URLs.

Examples of root causes inside applications:

- A comment rendered directly into HTML without encoding.
- A search term concatenated into a JavaScript string.
- A user-supplied URL placed in `href` without validating the scheme.
- Frontend code inserting untrusted data into the DOM via HTML-interpreting APIs.

### 4.1. Primary Prevention in the Application

Essential measures:

- Use template engines with auto-escaping and never disable it carelessly.
- Encode output for its exact context: HTML text, HTML attribute, JavaScript, CSS, or URL.
- Use safe DOM APIs to insert text instead of raw untrusted HTML strings.
- If user-authored HTML must be accepted, use a maintained HTML sanitizer configured with an allowlist.
- Avoid dangerous sinks like `eval` or APIs interpreting strings as markup/scripts.
- Validate URLs before placing them in `href`/`src`; permit only required schemes.
- Test reflected, stored, and DOM-based XSS.

Input validation helps restrict format, length, and data types. It does not replace context-aware output encoding.

### 4.2. Content Security Policy as a Mitigation Layer

Nginx can add **Content-Security-Policy (CSP)** to responses:

~~~nginx
server {
    listen 443 ssl;
    server_name app.example.com;

    add_header Content-Security-Policy
        "default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
        always;

    location / {
        proxy_pass http://application;
    }
}
~~~

Meaning of directives in the example:

- **default-src 'self'**: by default, load resources only from the same origin.
- **object-src 'none'**: disallow plugin/object content.
- **base-uri 'self'**: restrict the document's base URL.
- **frame-ancestors 'none'**: disallow embedding the page in frames on other websites.

This is an illustrative starting policy, not a universal policy for every site. Applications using CDNs, external fonts, inline scripts, or payment widgets require tailored policies. Inventory legitimate resources before enforcing.

### 4.3. Staged CSP Rollout

An overly strict CSP can break legitimate functionality. A sound process:

1. Identify script, style, image, font, connect, and frame origins the application truly needs.
2. Deploy **Content-Security-Policy-Report-Only** to observe violations without blocking.
3. Classify valid versus invalid violations.
4. Refine policy, preferring nonces/hashes for scripts where appropriate instead of loosening with `unsafe-inline`.
5. Switch to enforced `Content-Security-Policy`.
6. Monitor browser errors and CSP reports post-deployment.

Report-only example:

~~~nginx
add_header Content-Security-Policy-Report-Only
    "default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
    always;
~~~

Nginx merely emits the header. It does not generate secure per-response nonces, analyze application scripts automatically, or guarantee the CSP lacks overly broad allowlists.

### 4.4. Additional Security Headers

Nginx can add response headers:

~~~nginx
server {
    add_header X-Content-Type-Options "nosniff" always;
    add_header Referrer-Policy "strict-origin-when-cross-origin" always;
}
~~~

- **X-Content-Type-Options: nosniff** instructs browsers not to guess certain MIME types in specified contexts.
- **Referrer-Policy** controls how much `Referer` info browsers send.

For HTTPS websites, HSTS can be used:

~~~nginx
server {
    listen 443 ssl;
    server_name app.example.com;

    add_header Strict-Transport-Security "max-age=31536000" always;
}
~~~

Emit HSTS only over HTTPS. Add **includeSubDomains** only if all relevant subdomains are HTTPS-ready. Enrolling in preload is a long-term commitment; verify all domains beforehand.

These headers provide defense-in-depth. They do not replace output encoding, authorization, or content controls.

### 4.5. add_header Inheritance Note

By default, **add_header** directives in a child level are inherited from a parent level only when the child level defines no `add_header` of its own. A location adding a custom header can cause server-level headers to stop being inherited as operators expected.

Example:

~~~nginx
server {
    add_header X-Content-Type-Options "nosniff" always;

    location /api/ {
        add_header Cache-Control "no-store" always;
        proxy_pass http://application;
    }
}
~~~

Never assume `location /api/` automatically retains `X-Content-Type-Options`. Test actual responses and use include files or declare policies in the proper contexts. The **add_header_inherit** directive adds a merge option in newer versions; verify your version before using it.

Do not rely on legacy **X-XSS-Protection** as a modern XSS defense. Prioritize CSP and in-application protections.

## 5. SQL Injection: A Reverse Proxy Cannot Fix SQL Queries

SQL injection occurs when untrusted data is concatenated into the structure of an SQL statement or similar query language.

Example of dangerous logic in an application:

~~~text
query = "SELECT * FROM users WHERE name = '" + userInput + "'"
~~~

Nginx sees only the HTTP request sent to the backend. It has no idea which SQL query the database driver constructs, whether a stored procedure concatenates dynamic strings, or whether an ORM runs unsafe queries.

### 5.1. Primary Defense: Parameterized Queries

The application must separate query structure from data:

~~~sql
SELECT * FROM users WHERE name = ?
~~~

Values are supplied via database driver parameter binding. Never concatenate user data directly into SQL strings and try to escape it manually.

Structural choices that cannot be bound—such as table names, column names, or sort directions—must map through a fixed application-managed allowlist:

~~~text
sort = allowlist[userSelectedSort]
direction = allowlist[userSelectedDirection]
query = "SELECT ... ORDER BY " + sort + " " + direction
~~~

The example illustrates the principle: selected values must come from literal constants defined in the application, never arbitrary client strings.

### 5.2. Database Least Privilege

If an application suffers SQL injection, overly broad database privileges worsen the blast radius.

- Separate database accounts by service and environment.
- Grant only necessary `SELECT`/`INSERT`/`UPDATE`/`DELETE` privileges.
- Never run routine requests under DBA/admin accounts.
- Scope permissions to specific schemas, tables, or views.
- Never grant unnecessary filesystem or execution privileges.
- Audit stored procedures and dynamic SQL inside procedures.
- Audit queries incorporating request input.

### 5.3. How Does Nginx Help with SQL Injection?

Nginx can:

- Limit body size with `client_max_body_size`.
- Rate-limit requests with `limit_req`.
- Block certain IPs or unauthorized routes.
- Route requests through a WAF with SQL injection detection rules.
- Log metadata for investigations.
- Allow backends to accept traffic only from Nginx or trusted networks.

Nginx cannot guarantee a request string will not trigger dangerous SQL. A completely valid HTTP request can still invoke a flawed SQL statement inside the application.

### 5.4. WAF Pattern Detection Does Not Prove a Request Is Safe

A WAF inspects URIs, headers, and bodies using rules/signatures. It catches many suspicious patterns yet has limitations:

- May cause false positives on valid business data.
- May miss payloads due to encoding, parser differentials, or application logic.
- May miss DOM-based XSS occurring solely in browser JavaScript, since the dangerous execution flow may never appear in HTTP requests sent to the WAF.
- Does not know user permissions per record.
- Does not replace parameterized queries.
- Does not protect stored procedures using dynamic SQL if requests lack signatures recognized by the WAF.
- May increase CPU and latency when inspecting large bodies.

Treat a WAF as a supplemental detection/blocking layer requiring tuning and monitoring.

## 6. CSRF: Nginx Cannot Verify User Intent by Itself

CSRF exploits the browser's automatic inclusion of credentials such as session cookies when visiting websites. Another site can cause the browser to dispatch a request to an application where the user is logged in.

Nginx sees the request, yet cannot tell whether it originated from a legitimate action inside the user's own UI session.

### 6.1. CSRF Tokens in the Application

For stateful session applications, the common mechanism is a synchronizer token:

1. The server generates an unpredictable random token bound to the session.
2. The application embeds the token in forms or responses readable by authorized clients.
3. The client sends the token in a form field or custom request header when performing state-changing actions.
4. The server compares the received token against the session's token.
5. Requests missing or mismatching the token are rejected.

Tokens must not appear in URLs or logs. Do not check merely that a token exists; verify it matches the session using constant-time/safe comparison.

For stateless systems, signed double-submit cookies bound to the session can be used. Never naively compare two cookie/client-controlled values; cryptographic signatures and session binding are required.

### 6.2. SameSite as Defense-in-Depth

Session cookies can set attributes:

~~~http
Set-Cookie: session=...; Secure; HttpOnly; SameSite=Lax; Path=/
~~~

- **Strict** restricts sending cookies across a broader set of cross-site contexts, though it can affect legitimate navigations from external websites.
- **Lax** generally allows certain top-level navigations using safe methods while blocking many cross-site subrequests.
- **None** allows cookies in cross-site contexts and requires `Secure`.

`SameSite` does not replace CSRF tokens in most applications. Check same-site subdomains, browser compatibility, and ensure GET/HEAD never mutate state.

### 6.3. Checking Origin and Referer

Applications can validate state-changing requests' **Origin** or **Referer** against known public origins.

Comparisons must match the full origin including scheme, host, and port where applicable. Never use loose string checks like verifying whether a hostname merely contains a substring.

If both `Origin` and `Referer` are missing or `Origin` is `null`, do not assume the request is trusted by default. Rely on fallback tokens or policies tailored to legitimate clients.

When sitting behind a proxy, configure the target origin from trusted server-side settings. Never trust arbitrary client-sent `X-Forwarded-Host` or `X-Forwarded-Proto`.

### 6.4. Fetch Metadata

Some browsers send headers such as:

- `Sec-Fetch-Site`
- `Sec-Fetch-Mode`
- `Sec-Fetch-Dest`
- `Sec-Fetch-User`

Applications can use `Sec-Fetch-Site` to distinguish `same-origin`, `same-site`, `cross-site`, or `none` requests. This provides an additional signal to block unwanted cross-site state-changing requests.

Maintain fallbacks for clients omitting Fetch Metadata. Also verify intermediate proxies do not strip or alter these headers. Never treat headers from arbitrary HTTP clients as proof of identity; they merely supply request context.

### 6.5. CORS Is Not CSRF Protection

CORS determines whether JavaScript from another origin may read responses. It does not stop all cross-origin requests from being sent to the server.

An HTML form or simple request can dispatch requests without reading responses. Therefore, CORS does not replace CSRF tokens, `SameSite`, and `Origin` checks.

### 6.6. To What Extent Can Nginx Assist with CSRF?

Nginx can:

- Forward accurate `Host`, scheme, and client addresses from trusted proxies.
- Block unneeded methods or routes.
- Add/hide headers per policy.
- Integrate a WAF with rules checking `Origin`/Fetch Metadata.
- Log denied requests.

However, Nginx does not generate session-bound tokens, know which token is valid for which user, or understand which operations alter business state. For proper CSRF validation, the application must verify tokens or equivalent mechanisms.

Never mechanically block every request lacking `Origin` across all locations: webhooks, health checks, API clients, and certain legitimate navigations behave differently. Identify endpoints and clients before applying policy.

## 7. WAF in Front of Applications: Useful Yet Bounded

A Web Application Firewall analyzes requests/responses against protocol rules, signatures, and policies. A WAF can catch certain XSS patterns, SQL injection, protocol violations, disallowed file types, and anomalous requests.

A WAF can be deployed:

- At the CDN/edge in front of Nginx.
- Integrated into Nginx via a supported module.
- In a dedicated gateway between Nginx and backends.
- On a cloud/application delivery platform with built-in WAF.

F5 documentation currently lists **F5 WAF for NGINX** as a distinct product option. Deployment capability depends on platform, package, version, and license. Do not assume WAF features exist in default open-source Nginx.

### 7.1. A WAF Requires TLS Visibility

The WAF must see the requests it needs to inspect. If TLS terminates at a CDN, the CDN/WAF can inspect before forwarding. If TLS passes through Nginx stream untouched, HTTP payloads are invisible at Nginx for HTTP WAF inspection.

Clearly define where TLS terminates and who is responsible for decrypting, inspecting, and re-encrypting the next hop.

### 7.2. False Positives and Tuning

A rule may block valid requests, such as user content containing special characters or JSON fields resembling attack signatures.

WAF rollout workflow:

1. Start in monitor/log mode or a non-blocking policy if supported by the platform.
2. Collect false positives from legitimate traffic.
3. Categorize by endpoint, content type, and data field.
4. Apply narrow policy tuning per route/parameter; avoid disabling entire rule sets.
5. Run regression tests for login, upload, search, APIs, and webhooks.
6. Transition to blocking in stages.
7. Monitor false positives, latency, CPU, 4xx/5xx errors, and signature versions.
8. Keep a policy rollback procedure ready when errors arise.

### 7.3. Checking Module Lifecycle

Never install an outdated WAF module merely because you found a guide on the Internet. Check maintenance status, compatibility with Nginx version/ABI, package repositories, security patches, and vendor support.

Nginx documentation notes that the legacy NGINX Plus ModSecurity WAF module reached End-of-Life in March 2024. Distinguish that legacy module from current F5 WAF for NGINX offerings and other third-party integrations.

## 8. DDoS: Classification by Layer and Reverse-Proxy Limits

DDoS is not a single type of request. Appropriate mitigations depend on where resources become exhausted.

| Category | Exhausted Resource | Appropriate Defense Layer |
| --- | --- | --- |
| Volumetric/network | Internet bandwidth, edge gear, links | ISP, upstream filtering, CDN/Anycast, DDoS scrubbing services |
| Transport/protocol | Connection state, sockets, handshakes, network gear | Firewall/edge mitigation, kernel/network tuning, load balancers |
| HTTP/application flood | Workers, CPU, request processing, upstreams | CDN/WAF, Nginx `limit_req`/`limit_conn`, caching, app quotas |
| Resource-intensive endpoint | Database, search, export, report, login | Per-route/user/API-key rate limits, queues, query budgets, app authorization |
| Slow client/request | Sockets, memory buffers, wait time | Header/body timeouts, request size limits, edge protection, capacity planning |

### 8.1. Nginx Cannot Absorb an Already Saturated Link

If traffic exceeds link capacity before reaching the server, Nginx does not even receive all packets to process. Nginx rate limits take effect only after traffic traverses upstream network layers.

For volumetric DDoS, coordinate with ISPs, CDN/Anycast, cloud DDoS protection, or upstream filtering. Nginx serves as a supplemental protection layer for HTTP/application traffic.

### 8.2. IP Rate Limiting Does Not Stop All Distributed Bots

Per-IP limits help against a single client flooding requests, yet a distributed botnet uses many distinct IPs. Conversely, many legitimate users share a single IP behind NAT/proxies.

Combine suitable signals:

- IP behind trusted proxies.
- API keys or account identities at the application.
- Route and resource cost.
- CDN bot management/challenges.
- Per-tenant/user quotas.
- Caching for public content.
- Backend concurrency limits.

Never use IP as user identity.

## 9. Limiting Request Rates with limit_req

The **ngx_http_limit_req_module** module uses the leaky bucket algorithm to cap request processing rates per key. Typically the key is the client address.

### 9.1. Defining Zones

The **limit_req_zone** directive belongs in the `http` context:

~~~nginx
http {
    limit_req_zone $binary_remote_addr
        zone=api_per_ip:20m
        rate=10r/s;
}
~~~

Meaning:

- **$binary_remote_addr**: key is the binary client address, using less memory than string representation.
- **zone=api_per_ip:20m**: shared memory zone holding rate-limit state.
- **rate=10r/s**: average rate of 10 requests per second per key.

Shared memory zones are shared across workers within a single Nginx instance. Independent Nginx nodes do not automatically synchronize zone state with each other.

### 9.2. Applying limit_req

~~~nginx
location /api/search/ {
    limit_req zone=api_per_ip burst=20;
    limit_req_status 429;

    proxy_pass http://application;
}
~~~

If requests arrive faster than the permitted rate, Nginx delays excess requests within the burst capacity. Beyond burst capacity, requests are rejected.

### 9.3. Understanding burst and nodelay

~~~nginx
limit_req zone=api_per_ip burst=20;
~~~

By default, excess requests are delayed to smooth processing near the configured rate. This creates a brief queue and can increase latency.

~~~nginx
limit_req zone=api_per_ip burst=20 nodelay;
~~~

With **nodelay**, requests fitting inside the burst are forwarded immediately instead of queued. Requests exceeding burst are still rejected. This can transmit instantaneous load spikes to the backend, so do not enable `nodelay` solely to cut wait time without evaluating backend capacity.

### 9.4. Per-Route Limits

Do not apply one rate across every endpoint. Example:

- Login and verification code sending: stricter limits.
- Search/report/export: lower limits due to high resource cost.
- Lightweight read-only APIs: may allow higher rates.
- Health checks: require dedicated policies to avoid accidental rate limiting.

Example defining multiple zones in `http`:

~~~nginx
http {
    limit_req_zone $binary_remote_addr
        zone=login_per_ip:10m
        rate=5r/m;

    limit_req_zone $binary_remote_addr
        zone=api_per_ip:20m
        rate=10r/s;

    server {
        location = /login {
            limit_req zone=login_per_ip burst=5 nodelay;
            limit_req_status 429;
            proxy_pass http://application;
        }

        location /api/ {
            limit_req zone=api_per_ip burst=20;
            limit_req_status 429;
            proxy_pass http://application;
        }
    }
}
~~~

Values in the example are illustrative. Login rates must account for shared-IP users; API rates must reflect legitimate behavior and backend capacity.

### 9.5. Dry Run Before Enforcement

Nginx supports **limit_req_dry_run** since version 1.17.1. In dry-run mode, Nginx logs requests exceeding thresholds without actually limiting them.

~~~nginx
http {
    limit_req_dry_run on;
}
~~~

Use logs/metrics to observe how many requests would be delayed/rejected. Once suitable thresholds are determined, switch dry run to `off` and monitor 429 rates.

### 9.6. Status Code for Rate Limits

By default, `limit_req` returns status 503. You can change it to 429:

~~~nginx
limit_req_status 429;
~~~

HTTP 429 clearly signals the client sent too many requests in a given timeframe. Applications can add `Retry-After` when a concrete retry policy exists; avoid hardcoding arbitrary retry intervals if the system cannot determine them.

## 10. Limiting Concurrent Connections with limit_conn

Rate limits and connection limits address two separate concerns:

- **limit_req** limits request processing rate.
- **limit_conn** limits concurrent requests/connections counted by the module.

Define zones in `http`:

~~~nginx
http {
    limit_conn_zone $binary_remote_addr
        zone=per_ip_conn:10m;

    limit_conn_zone $server_name
        zone=per_server_conn:10m;
}
~~~

Apply:

~~~nginx
location /downloads/ {
    limit_conn per_ip_conn 5;
    limit_conn per_server_conn 500;

    proxy_pass http://download_backend;
}
~~~

This example caps at 5 counted concurrent connections/requests per IP and 500 per virtual server. Tune based on real load and protocols.

### 10.1. HTTP/2 and HTTP/3

In HTTP/2 and HTTP/3, each concurrent request is treated as a separate connection for `limit_conn` purposes. Therefore, `limit_conn` does not simply count physical browser TCP sockets.

Test with real multiplexing and concurrency. A browser may use one transport connection while issuing multiple concurrent requests.

### 10.2. Dry Run and Status

The **limit_conn_dry_run** directive has existed since Nginx 1.17.6. Enable it to log threshold breaches without rejecting requests yet.

~~~nginx
limit_conn_dry_run on;
limit_conn_status 429;
~~~

The default status for `limit_conn` is also 503. Use 429 to indicate a concurrency limit was exceeded.

## 11. Client IP When Nginx Sits Behind a Load Balancer

IP-based rate limits are accurate only when Nginx sees a trustworthy client address.

If Nginx receives connections from a load balancer, **$remote_addr** may hold the load balancer's IP. All clients then collapse into a single rate-limit key.

Configure the Real IP module:

~~~nginx
http {
    set_real_ip_from 10.20.0.10;
    set_real_ip_from 10.20.0.11;

    real_ip_header X-Forwarded-For;
    real_ip_recursive on;
}
~~~

These addresses illustrate two trusted proxies. Declare only the exact IPs/CIDRs of load balancers actually delivering traffic to Nginx.

### 11.1. Never Trust X-Forwarded-For from Arbitrary Clients

If Nginx accepts `X-Forwarded-For` from arbitrary Internet sources, clients can claim fake addresses and falsify access logs or rate-limit keys.

Requirements:

- Trust headers only from proxies verified via `set_real_ip_from`.
- Block or restrict direct connections to Nginx if architecture mandates traffic flow through the load balancer.
- Specify the exact `real_ip_header` or PROXY protocol.
- Set `real_ip_recursive` appropriately for the proxy chain.
- Never treat client-controlled headers as identity.

### 11.2. NAT and Shared Networks

A campus, office, or mobile carrier can place many users behind one public IP. Overly tight per-IP rate limits cause false positives.

Combine per-user/API-key quotas in the application with per-IP rate limits at the edge. Never swap the IP key for arbitrary client-supplied headers.

## 12. Request Size Limits and Timeouts

These directives reduce resources tied up by oversized requests or stalled connections.

### 12.1. client_max_body_size

~~~nginx
location /api/ {
    client_max_body_size 2m;
    proxy_pass http://application;
}
~~~

This directive caps request body size. If exceeded, Nginx returns **413 Request Entity Too Large** (reason phrase may vary by version).

The default is `1m`. Setting `0` disables body size checks; never use `0` in production as a fix for upload errors.

Set limits per endpoint:

- JSON APIs usually need small limits.
- File uploads need dedicated thresholds and in-application file validation.
- Never raise body limits broadly across all routes just because one upload endpoint handles large files.

### 12.2. Header and Body Timeouts

Example:

~~~nginx
server {
    client_header_timeout 10s;
    client_body_timeout 15s;
}
~~~

- **client_header_timeout** limits time to receive the entire request header.
- **client_body_timeout** limits intervals between successive body reads.

These timeouts are not total maximum request durations. A client trickling data faster than the inter-read timeout can keep a request open longer. Choose values fitting user networks, upload sizes, and business needs.

### 12.3. Upstream Timeouts

~~~nginx
location /api/ {
    proxy_connect_timeout 3s;
    proxy_send_timeout 30s;
    proxy_read_timeout 30s;

    proxy_pass http://application;
}
~~~

- **proxy_connect_timeout** limits time establishing a connection to upstream.
- **proxy_send_timeout** limits intervals between successive request writes to upstream.
- **proxy_read_timeout** limits intervals between successive response reads from upstream.

`proxy_read_timeout` is not a total response duration cap. For streaming, SSE, or long-polling endpoints, tune timeouts to match application data cadence and heartbeats.

### 12.4. Do Not Apply Short Timeouts to All Routes

Overly short timeouts can break:

- File uploads over slow networks.
- WebSockets or long polling.
- Legitimate reports/exports.
- Long-running business APIs.
- Streaming responses.

Create dedicated locations for routes with distinct profiles, set timeouts per SLA, and monitor 408/499/502/504 rates.

## 13. Sample Configuration: Protecting an API with Multiple Limit Layers

The following example combines rate limits, connection limits, body size, timeouts, and metadata logging:

~~~nginx
http {
    limit_req_zone $binary_remote_addr
        zone=login_per_ip:10m
        rate=5r/m;

    limit_req_zone $binary_remote_addr
        zone=api_per_ip:20m
        rate=10r/s;

    limit_conn_zone $binary_remote_addr
        zone=per_ip_conn:10m;

    limit_conn_zone $server_name
        zone=per_server_conn:10m;

    log_format edge_security
        'time=$time_iso8601 '
        'remote=$remote_addr '
        'method=$request_method '
        'uri="$uri" '
        'status=$status '
        'request_length=$request_length '
        'request_time=$request_time '
        'upstream_time=$upstream_response_time '
        'limit_req=$limit_req_status';

    upstream application {
        server 10.20.1.11:8080;
        server 10.20.1.12:8080;
    }

    server {
        listen 443 ssl;
        server_name api.example.com;

        access_log /var/log/nginx/edge-security.log edge_security;

        client_header_timeout 10s;
        client_body_timeout 15s;

        location = /login {
            limit_req zone=login_per_ip burst=5 nodelay;
            limit_req_status 429;

            client_max_body_size 64k;

            proxy_connect_timeout 3s;
            proxy_send_timeout 15s;
            proxy_read_timeout 15s;

            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_pass http://application;
        }

        location /api/ {
            limit_req zone=api_per_ip burst=20;
            limit_req_status 429;

            limit_conn per_ip_conn 20;
            limit_conn per_server_conn 1000;
            limit_conn_status 429;

            client_max_body_size 2m;
            client_body_timeout 15s;

            proxy_connect_timeout 3s;
            proxy_send_timeout 30s;
            proxy_read_timeout 30s;

            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_pass http://application;
        }
    }
}
~~~

This is an illustrative configuration, not default production values. Before applying:

- Replace upstream addresses with real backends.
- Add certificate/key paths in the right places.
- Verify the Nginx build includes required modules.
- Verify Real IP if a load balancer sits in front.
- Check location matching and inheritance rules for `limit_req`/`limit_conn`.
- Run dry run and measure legitimate traffic before enforcing.
- Tune thresholds per endpoint and backend capacity.

### 13.1. Rate/Connection Limit Inheritance Rules

`limit_req` and `limit_conn` directives are inherited from parent levels when the current level declares no directive of the same type. Once a location declares its own `limit_req`, do not assume all server-level `limit_req` directives remain active in that location.

To enforce both per-IP and per-virtual-server limits simultaneously, declare both zones and both directives at the appropriate level.

### 13.2. Rate Limit Is Not a Bandwidth Limit

`limit_req` caps request processing rate. It does not limit total downloaded bytes.

Nginx offers **limit_rate** to cap response transfer rate to clients in certain scenarios. That is response bandwidth throttling, not a replacement for request rate limits or DDoS scrubbing.

## 14. WAF and Rate Limiting Must Work Together

Rate limits and WAF solve two distinct sets of questions:

| Mechanism | Question |
| --- | --- |
| `limit_req` | How fast is a key sending requests? |
| `limit_conn` | How many counted concurrent requests/connections does a key have? |
| WAF | Does the request violate protocol/security policies or match attack patterns? |
| Authentication | Who is sending the request? |
| Authorization | Is that identity allowed to perform this action? |
| Application quota | Does the user/tenant still have business quota left? |

A request may violate no WAF rules yet still consume excessive CPU/database resources. Conversely, a request within rate limits may carry malicious payloads. Combine policies by route, identity, and processing cost.

### 14.1. Expensive Endpoints Need Dedicated Quotas

Endpoints like full-text search, data export, report generation, or email sending can cost far more resources than simple read endpoints.

Consider:

- Dedicated per-route rate limits.
- Per-account/API-key quotas in the application.
- Concurrency caps for heavy jobs.
- Queues and worker pools.
- Maximum execution deadlines for tasks.
- Caching where data permits.
- Idempotency keys for job-creation calls.
- Limits on row counts or query timeouts.

Never merely raise rate limits because clients send syntactically valid requests.

## 15. Logging and Observing Anomalous Signals

A useful access log captures enough for investigations without collecting secrets.

Example:

~~~nginx
log_format edge_security
    'time=$time_iso8601 '
    'remote=$remote_addr '
    'method=$request_method '
    'uri="$uri" '
    'status=$status '
    'request_length=$request_length '
    'request_time=$request_time '
    'upstream=$upstream_addr '
    'upstream_status=$upstream_status '
    'upstream_time=$upstream_response_time '
    'limit_req=$limit_req_status';

access_log /var/log/nginx/edge-security.log edge_security;
~~~

Useful fields:

- **remote**: client address as seen by Nginx after Real IP configuration.
- **method/uri**: request method and path without automatically logging query strings.
- **status**: HTTP outcome.
- **request_length**: received request size.
- **request_time**: overall processing time at Nginx.
- **upstream_status/upstream_time**: backend result and timing.
- **limit_req**: rate-limiting status on versions supporting this variable.

### 15.1. Do Not Log Secrets

Avoid directly logging:

- `Authorization` headers.
- Cookies or session IDs.
- CSRF tokens.
- API keys.
- Passwords.
- Request bodies containing personal data.
- Query strings when they may hold tokens or sensitive info.

`$request_uri` and `$request` can contain query strings. If logs only need the path, log `$uri` and method instead of the full request line.

### 15.2. Metrics to Monitor

Monitor by route, virtual host, and backend:

- Request rate and concurrency.
- Rates of HTTP 429, 413, 408, 499, 502, 503, and 504.
- CPU, memory, file descriptors, and worker connections.
- Upstream connection counts and response times.
- Cache HIT/MISS on cached routes.
- Counts of rate-limited/delayed requests.
- WAF alerts, blocks, false positives, and policy versions.
- Database connection pools, query latency, and queue depth.

A spike in 429s might indicate a bot, yet could also signal overly tight thresholds or legitimate clients retrying too aggressively. Correlate application logs and metrics before blocking further.

## 16. Lab A: Testing limit_req in a Local Environment

This lab uses a test backend and loopback Nginx. Never run high-load tests against production or systems you do not own.

### 16.1. Diagram

~~~text
curl
 |
 v
Nginx 127.0.0.1:8080
 |-- limit_req
 |
 v
Test backend 127.0.0.1:9000
~~~

### 16.2. Configuration

~~~nginx
http {
    limit_req_zone $binary_remote_addr
        zone=lab_api:10m
        rate=2r/s;

    log_format lab_limit
        'remote=$remote_addr '
        'uri=$uri '
        'status=$status '
        'limit_req=$limit_req_status';

    server {
        listen 127.0.0.1:8080;
        server_name localhost;

        access_log /var/log/nginx/lab-limit.log lab_limit;

        location /api/ {
            limit_req zone=lab_api burst=3 nodelay;
            limit_req_status 429;

            proxy_pass http://127.0.0.1:9000;
        }
    }
}
~~~

### 16.3. Syntax Check

~~~bash
sudo nginx -t
sudo nginx -s reload
~~~

Confirm the test backend is listening on port 9000.

### 16.4. Send a Small Burst of Requests

~~~bash
for i in $(seq 1 8); do
    curl -s -o /dev/null -w '%{http_code}\n' \
      http://127.0.0.1:8080/api/ping
done
~~~

With rate `2r/s` and `burst=3 nodelay`, a few requests above the rate pass immediately within the burst; requests exceeding burst receive 429. Exact counts depend on timing and zone state.

### 16.5. Inspect Logs

~~~bash
sudo tail -f /var/log/nginx/lab-limit.log
~~~

Inspect `limit_req` status. On supported versions, the variable displays `PASSED`, `DELAYED`, `REJECTED`, or corresponding dry-run statuses.

### 16.6. Test Dry Run

Add:

~~~nginx
limit_req_dry_run on;
~~~

Resend the same batch of requests. Nginx records requests exceeding the threshold without rejecting them in dry-run mode.

After profiling legitimate traffic, turn dry run off and retest 429 behavior.

## 17. Lab B: Testing Request Size and Timeouts

Use a test upload endpoint on loopback.

### 17.1. Configuration

~~~nginx
server {
    listen 127.0.0.1:8081;
    server_name localhost;

    client_header_timeout 5s;
    client_body_timeout 5s;

    location /upload/ {
        client_max_body_size 64k;
        proxy_pass http://127.0.0.1:9000;
    }
}
~~~

### 17.2. Send a Body Within Limits

~~~bash
curl -i -X POST \
  --data-binary @small-file.bin \
  http://127.0.0.1:8081/upload/
~~~

The test backend must support the corresponding POST endpoint.

### 17.3. Send an Oversized Body

Create a test file larger than 64 KB inside the lab directory, then resend it. Nginx is expected to return **413** before forwarding the request body to the backend.

Never use real or sensitive data files in the lab.

### 17.4. Check Timeouts

Use a test client capable of trickling headers/body slowly in the local environment. Observe request timeouts and logs. Remember timeouts apply to intervals between reads, not total request duration.

## 18. Lab C: Testing Security Headers and CSP

Use a test static page containing no external scripts.

### 18.1. Report-Only Configuration

~~~nginx
server {
    listen 127.0.0.1:8082;
    server_name localhost;

    add_header Content-Security-Policy-Report-Only
        "default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
        always;

    add_header X-Content-Type-Options "nosniff" always;
    add_header Referrer-Policy "strict-origin-when-cross-origin" always;

    location / {
        root /srv/www/security-lab;
        index index.html;
    }
}
~~~

### 18.2. Check Response

~~~bash
curl -i http://127.0.0.1:8082/
~~~

Confirm security headers appear properly. Use browser developer tools to observe CSP report-only violations if the page references resources outside the policy.

### 18.3. Testing Untrusted Content in the Application

Create a lab input field and render its value as plain text via safe framework/DOM APIs. Use a harmless marker string like **<b>demo</b>** to verify browsers display characters as literal text rather than interpreting markup.

Nginx cannot make an unsafe output sink safe solely by adding CSP. Fix output encoding in the application.

## 19. Lab D: Testing Application CSRF Policy

This lab requires a state-changing endpoint in a test application.

Test these cases:

1. POST request missing CSRF token.
2. POST request with wrong token.
3. POST request with valid session token.
4. POST request with valid `Origin`.
5. POST request with disallowed `Origin`.
6. Request missing `Origin`/`Referer` yet carrying a valid token.
7. GET request performs no state changes.
8. Cross-site request carrying unexpected Fetch Metadata.

Expected results:

- Missing/wrong token is rejected.
- Valid token and valid session are accepted when authorization permits.
- Invalid `Origin` is rejected per policy.
- Safe methods perform no state-changing operations.
- Fetch Metadata headers act as supplemental signals; the application still maintains fallbacks.

Nginx can sit in front of the application and forward headers, yet comparing tokens/sessions and making business decisions must happen in the application.

## 20. Troubleshooting: Protective Limits Not Behaving as Expected

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Rate limit has no effect | `limit_req_zone`/`limit_req` in wrong context or another location matched | Check `nginx -T` and location matching. |
| Multiple users rate-limited together | Nginx sees load balancer/NAT IP | Check `$remote_addr` and trusted Real IP. |
| Clients rotate IPs to evade limits | Rate limit relies solely on IP | Add per-account/API-key quotas in app and edge bot controls. |
| Valid requests get 429 | Rate/burst too low or clients retry aggressively | Measure baseline and test dry run before enforcing. |
| Backend still overloaded despite `limit_req` | Distributed IPs or expensive endpoints | Combine CDN, WAF, global quotas, queues, and app-level limits. |
| `limit_conn` does not match TCP socket count | HTTP/2/HTTP/3 counts each concurrent request | Test HTTP concurrency and check module docs. |
| 413 appears on valid uploads | `client_max_body_size` below business requirement | Create separate upload location and limit by file type. |
| 408 hits slow-network clients | `client_header_timeout`/`body_timeout` too short | Review user networks and inter-chunk read intervals. |
| 504 from upstream | `proxy_read_timeout` or slow backend processing | Check upstream time, backend logs, and read intervals. |
| CSP breaks page | Policy omits valid resource origins or inline scripts | Use report-only, triage violations, and refine policy narrowly. |
| XSS still occurs despite CSP | Unsafe output, overly broad policy, or DOM XSS | Fix output encoding/safe DOM and audit CSP. |
| SQL injection still bypasses WAF | WAF lacks query context or payload evades signatures | Audit parameterized queries and dynamic SQL in app. |
| CSRF still occurs despite CORS | CORS does not block all cross-origin requests | Add tokens, `SameSite`, and `Origin` validation in app. |
| CSRF checks fail after adding proxy | `Origin`/`Host`/`Proto` altered or headers stripped | Check trusted proxy and canonical public origin. |
| WAF blocks valid requests | False positive or overly strict policy/signatures | Use monitor mode, analyze route/parameter, and tune narrowly. |
| WAF misses HTTPS payloads | TLS passthrough or WAF sits behind non-decrypting hop | Locate TLS termination and place WAF where traffic is visible. |
| Missing security headers | `add_header` inheritance or response status code | Check location and real responses with `curl -i`. |
| Logs expose tokens/sessions | Logging `$request`, query, `Cookie`, or `Authorization` | Strip sensitive data and log only necessary metadata. |
| DDoS still saturates link | Bandwidth exhausted prior to Nginx | Use ISP/CDN/upstream DDoS filtering. |
| Rate limits not synced across nodes | Shared memory zones belong to a single instance | Synchronize policy at edge or centralize quotas in app. |

### Diagnostic Workflow

1. Determine whether traffic is blocked at CDN, firewall, Nginx WAF, Nginx core, or application.
2. Check TLS termination and where HTTP payloads become visible.
3. Verify virtual server/location and actually built modules.
4. Inspect rate-limit key, burst, status code, and Real IP.
5. Correlate request rate with CPU, connections, backend latency, and queues.
6. Check body size and timeouts per endpoint.
7. For XSS, inspect output encoding, sanitizers, and CSP reports.
8. For SQL injection, audit parameter binding, dynamic SQL, and database privileges.
9. For CSRF, audit tokens/sessions, `SameSite`, `Origin`/`Referer`, and Fetch Metadata.
10. For WAF, check policy version, false positives, and audit events.
11. For volumetric DDoS, inspect bandwidth/edge metrics and contact upstream providers.
12. Never log raw passwords, cookies, authorization, or CSRF tokens while troubleshooting.

## 21. Pre-Production Protection Design Checklist

### Nginx Ingress

- [ ] Identify where TLS terminates: CDN, WAF, Nginx, or backend.
- [ ] Trust forwarded headers only from verified proxies.
- [ ] Configure `limit_req` per endpoint with suitable keys.
- [ ] Configure `limit_conn` on routes needing concurrency caps.
- [ ] Use dry run to observe before enforcing where version supports it.
- [ ] Set `client_max_body_size` per route.
- [ ] Set `client_header_timeout`, `client_body_timeout`, and upstream timeouts per legitimate behavior.
- [ ] Never assume Nginx rate limits stop volumetric DDoS.

### XSS

- [ ] Application encodes output per exact context.
- [ ] Use safe DOM APIs and a maintained sanitizer when accepting HTML.
- [ ] Validate CSP in report-only mode before enforcing.
- [ ] Audit `add_header` inheritance.
- [ ] Enable `nosniff` and appropriate security headers.
- [ ] Enable HSTS only on HTTPS and extend to subdomains only when ready.

### SQL Injection

- [ ] Queries use parameterized statements.
- [ ] Dynamic identifiers/sort directions use allowlists.
- [ ] Stored procedures do not concatenate dynamic SQL from input.
- [ ] Database accounts enforce least privilege.
- [ ] WAF acts strictly as a supplemental detection/blocking layer.
- [ ] Never rely on Nginx regexes to sanitize queries.

### CSRF

- [ ] State-changing requests require CSRF tokens or equivalent mechanisms.
- [ ] Session cookies carry `Secure`, `HttpOnly`, and appropriate `SameSite`.
- [ ] GET/HEAD never mutate state.
- [ ] `Origin`/`Referer` checked with exact-origin matching.
- [ ] Fetch Metadata provides fallbacks for clients omitting headers.
- [ ] CORS is never treated as CSRF protection.
- [ ] Canonical public origin and forwarded headers are trusted accurately.

### DDoS and Operations

- [ ] CDN/ISP/upstream DDoS plan exists for volumetric attacks.
- [ ] Capacity baselines established for bandwidth, workers, file descriptors, and backends.
- [ ] Resource-heavy endpoints have dedicated quotas/concurrency caps.
- [ ] Public content uses caching where appropriate.
- [ ] Logs/metrics track 429, 413, 408, 499, 502, 503, and 504.
- [ ] Never log tokens, cookies, or sensitive request bodies.
- [ ] WAF has tuning, signature update, and rollback procedures.
- [ ] Runbooks exist for traffic spikes and backend overload.

## 22. Exercises and Self-Check Questions

### Exercise 1. Dividing XSS Responsibilities

A comment page renders user-submitted data. Identify which tasks belong to Nginx and which belong to the application. Explain why CSP does not replace output encoding.

### Exercise 2. SQL Injection and WAF

A search API accepts a sort column name via query parameter. Describe how to implement an application allowlist and why parameterized queries cannot bind arbitrary column names. State the supplemental role of a WAF.

### Exercise 3. CSRF and CORS

A frontend permits CORS from a trusted origin yet has no CSRF tokens. Explain why CORS is insufficient. Propose matching token, `SameSite`, and `Origin` validation.

### Exercise 4. Using limit_req

A login endpoint allows an average rate of 5 requests/minute per IP. Write `limit_req_zone`, `limit_req` burst, and status 429. Explain the difference between `nodelay` and default delay.

### Exercise 5. Combining Rate and Connection Limits

An API can accept short bursts while the backend handles at most 20 concurrent requests per IP. Write a configuration combining `limit_req` and `limit_conn`. Explain which resource each directive protects.

### Exercise 6. Real IP Behind a Load Balancer

Nginx sees every request coming from the same load balancer IP. Describe how to use `set_real_ip_from` and `real_ip_header`. Why must `X-Forwarded-For` not be trusted from arbitrary clients?

### Exercise 7. Slow Requests and Timeouts

A client sends a request body very slowly. Choose suitable `client_header_timeout`, `client_body_timeout`, and `client_max_body_size`. Explain why inter-read timeout is not total request time.

### Exercise 8. Volumetric DDoS

Nginx caps 10 requests/second/IP, yet the network link still saturates. Identify the limits of this defense and propose the needed ISP/CDN/upstream layers.

### Exercise 9. WAF False Positive

A WAF blocks a legitimate JSON upload endpoint. Design a monitor, event analysis, policy tuning, and regression testing workflow before re-enabling blocking.

### Exercise 10. Multiple Nginx Nodes

A cluster has four Nginx instances using per-IP `limit_req_zone`. Why is rate-limit state not shared automatically across machines? Propose adding centralized quotas at the edge or application.

### Self-Check Questions

1. Does Nginx automatically fix XSS bugs in applications?
2. Why must output encoding depend on context?
3. How does CSP help reduce XSS impact?
4. Why should CSP be tested using report-only?
5. What bug can `add_header` inheritance cause?
6. Does Nginx know the final SQL query executed by the backend?
7. How do parameterized queries protect against SQL injection?
8. Why are allowlists needed for column names and sort directions?
9. In what cases can a WAF miss SQL injection?
10. Why do database accounts need least privilege?
11. Which browser behavior does CSRF exploit?
12. What must a synchronizer token be bound to?
13. How do `SameSite` Strict and Lax differ?
14. Why does `SameSite` not replace CSRF tokens in all applications?
15. On what principle must `Origin` and `Referer` be compared?
16. What information does Fetch Metadata provide?
17. Does CORS block all cross-origin requests?
18. Why can Nginx not verify session CSRF tokens by itself?
19. Why does a WAF need a TLS termination point?
20. How do WAF false positives affect applications?
21. How does volumetric DDoS differ from HTTP floods?
22. Why can Nginx not resolve an already saturated network link?
23. Which algorithm does `limit_req` use?
24. In which context is `limit_req_zone` declared?
25. How do `burst` and `nodelay` affect requests?
26. How does `limit_conn` differ from `limit_req`?
27. How do HTTP/2 and HTTP/3 affect `limit_conn` counting?
28. Why can per-IP rate limiting falsely block users behind NAT?
29. Why trust forwarded headers only from trusted proxies?
30. Which status does `client_max_body_size` return when a body is too large?
31. Is `client_body_timeout` the total duration to receive a body?
32. Which interval does `proxy_read_timeout` measure?
33. How does dry run help roll out rate limits safely?
34. Why are per-account/API-key quotas needed in addition to IP?
35. Which fields should be omitted from security access logs?

## 23. Key Takeaways

- Nginx is a reverse proxy and ingress control layer; it reduces the attack surface yet does not replace secure coding and authorization in applications.
- For **XSS**, primary defenses are context-aware output encoding, safe DOM APIs, and HTML sanitization when needed. CSP, `nosniff`, and WAFs are supplemental layers.
- For **SQL injection**, use parameterized queries, identifier allowlists, and database least privilege. Nginx does not see the final SQL query executed by the backend.
- For **CSRF**, use session-bound tokens, `SameSite`, `Origin`/`Referer` validation, and Fetch Metadata per policy. CORS is not CSRF protection.
- For **DDoS**, distinguish volumetric/network, protocol, HTTP floods, and resource-heavy endpoints. Use ISP/CDN/upstream filtering at the network layer and Nginx rate/connection limits for HTTP traffic.
- **limit_req** caps request rate via leaky bucket; `burst` absorbs bounded spikes, and `nodelay` forwards burst requests immediately rather than delaying them.
- **limit_conn** caps concurrency; under HTTP/2 and HTTP/3 each concurrent request counts individually per module rules.
- **client_max_body_size** caps bodies and returns 413 when exceeded; timeouts normally measure intervals between reads/writes rather than total request duration.
- IP-based rate limits require accurate Real IP/trusted proxies; never trust arbitrary client `X-Forwarded-For` headers and never use IPs as identity.
- WAFs require TLS visibility, policy tuning, signature updates, monitoring, and rollbacks. WAFs have false positives and do not guarantee catching every application flaw.
- Independent Nginx instances do not share rate-limit state automatically; cluster-wide quotas require edge or application-level coordination.
- Log sufficient metadata; never log passwords, cookies, authorization headers, CSRF tokens, or sensitive request bodies.

### Official References for Cross-Checking

- Nginx — Request rate limiting module: https://nginx.org/en/docs/http/ngx_http_limit_req_module.html
- Nginx — Connection limiting module: https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html
- Nginx — Core module (request size and timeouts): https://nginx.org/en/docs/http/ngx_http_core_module.html
- Nginx — Headers module: https://nginx.org/en/docs/http/ngx_http_headers_module.html
- Nginx — Real IP module: https://nginx.org/en/docs/http/ngx_http_realip_module.html
- F5 — WAF for NGINX: https://docs.nginx.com/app-delivery/platform/app-protect/enable-waf/
- OWASP — Cross-Site Scripting Prevention Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html
- OWASP — SQL Injection Prevention Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html
- OWASP — CSRF Prevention Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html
- OWASP — Denial of Service Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html

Hostnames, IPs, rates, body sizes, timeouts, and policies in examples are illustrative only. Before production, measure valid traffic baselines, confirm modules/versions, test dry run and staging, audit false positives, and roll out per endpoint with clear monitoring and rollback.
