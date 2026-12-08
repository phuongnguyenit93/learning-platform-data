# Distinguishing Errors at the Browser, Proxy, Container, and Application

When a Java web application running on Apache Tomcat fails, the symptom the user sees is often only the final link in a processing chain. A blank screen might stem from a JavaScript error; a request failing to reach the server might be caused by DNS, TCP, or TLS; a `502` might occur because a reverse proxy cannot reach Tomcat; a `404` might stem from a context path or URL mapping; and a `500` might originate in application code or a dependency such as a database.

To troubleshoot quickly and accurately, identify **the first boundary where the request stops behaving as expected**. Trace the same request from the browser through the proxy, Tomcat connector/container, servlet, and application logic down to the database or external service. At each boundary, gather evidence on timestamps, request IDs, target addresses, status codes, processing times, and corresponding logs. This approach prevents jumping to conclusions from a single error message.

## 1. Viewing the system as a processing chain

In a typical Tomcat deployment, a request's path can be described as follows:

~~~text
Browser
  |
  | DNS, TCP, TLS, HTTP, JavaScript, cookie
  v
Reverse proxy / Load balancer / WAF
  |
  | upstream routing, timeout, forwarded headers
  v
Tomcat Connector (Coyote)
  |
  | HTTP parsing, connection and request handling
  v
Tomcat Container (Catalina)
  |
  | Engine -> Host -> Context -> Wrapper
  v
Filters -> Servlet / Controller
  |
  | application code and business rules
  v
Database / JNDI DataSource / cache / external API
~~~

Each layer can reject, transform, delay, or terminate a request. For example, a proxy may return `502` before the request ever reaches Tomcat; Tomcat may return `404` when it cannot find a context or servlet; the application may return `404` when a business record does not exist; or the browser may block JavaScript from reading a response due to CORS even though the server processed the request.

| Layer | Responsibilities to inspect | Typical evidence |
|---|---|---|
| Browser | URL, client-side DNS, TLS, HTTP request, JavaScript, cookies, cache, and security policies | DevTools Network/Console, HAR, browser error, request reproduced with `curl` |
| Proxy / gateway | Edge TLS, routing, upstream selection, load balancing, WAF, timeouts, and forwarded headers | Proxy access/error logs, upstream address/status/time, request ID |
| Tomcat connector/container | Listening port, HTTP parsing, connections, web application deployment, context path, servlet mapping, filters, sessions, and container resources | Connector metrics, Tomcat access log, catalina/localhost logs, thread dumps |
| Application | Controller/servlet, authentication, authorization, validation, business logic, exceptions, and dependency config | Application logs, traces, exception stacks, metrics, query logs |
| Dependency | Database, cache, message broker, identity provider, and external APIs | Connection pool metrics, timeouts, health checks, dependency server-side logs |

These boundaries form a diagnostic model. A single product may play multiple roles; Tomcat, for instance, includes both an HTTP Connector and a servlet container. What matters is identifying which component actually received the request, which component generated the response, and which component logged the error.

## 2. Start with evidence from a specific request

Before changing configuration or restarting services, record a reproducible failing case. At minimum, capture:

- Timestamp of the failure, including timezone.
- Full URL, HTTP method, and environment where the error occurred.
- Exact status code or error message; if there is no response, note whether the browser reported a network error, timeout, or aborted request.
- Request ID or trace ID if supported by the system.
- User/role using a log-safe identifier, never recording passwords or tokens.
- Frequency: always happens, only for one user, one URL, one instance, or only under high load.
- Response time and reproduction steps.

An error occurring only on one browser or network may point to a client-side, DNS, corporate proxy, or cookie issue. An error appearing on only one instance may relate to configuration drift, deployment, session state, or local resources. Errors occurring only under high load typically call for inspecting timeouts, thread pools, connection pools, and dependencies.

### Request IDs link logs across layers

In multi-layer systems, timestamps and URLs alone may not suffice to correlate records. Generate or normalize a request ID at a trusted edge component, forward it through proxies to Tomcat, and record it in application logs.

For example, Nginx can assign an ID to each request and forward it:

~~~nginx
location / {
    proxy_pass http://tomcat_backend;
    proxy_set_header X-Request-ID $request_id;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header Host $host;
}
~~~

The application should read and log this ID in a consistent format. Trust only headers controlled by a trusted proxy; do not blindly trust arbitrary values sent by clients. If multiple proxies sit in series, establish clearly which component generates the ID and which only forwards it.

When no request ID exists, correlate temporarily by timestamp, method, path, client address, and processing duration. Keep in mind that clocks on different hosts can drift; synchronizing system clocks makes correlation far more reliable.

## 3. Diagnosing at the browser

The browser is both an HTTP client and an execution environment for HTML, CSS, and JavaScript. Consequently, a visual error does not automatically mean the backend returned an error. Check both network requests and the Console.

### 3.1. Using DevTools Network and Console

Open Developer Tools, select the Network tab, enable Preserve log, and reproduce the error. For relevant requests, inspect:

1. **Request URL and method:** are the host, context path, path, query, and HTTP method right?
2. **Status and response:** did the server return a status? Is the body JSON, an HTML error page from a proxy, a login page, or an application response?
3. **Request headers:** are `Host`, `Origin`, `Cookie`, `Authorization`, `Content-Type`, and custom headers sent as expected?
4. **Response headers:** are `Content-Type`, `Location`, `Set-Cookie`, `Cache-Control`, `Access-Control-Allow-Origin`, and security headers valid?
5. **Timing:** where was time spent across DNS, connection, TLS, waiting/TTFB, and download?
6. **Initiator:** which script, form, navigation, or service worker initiated the request?

The Console tab reveals JavaScript errors, resource loading failures, CSP violations, mixed content, and CORS errors. Keep the full message together with the affected URL; one initial failure often triggers multiple cascading errors.

### 3.2. Common browser-side symptoms

| Symptom | Possibilities to check | How to verify |
|---|---|---|
| Blank page even though document returned `200` | JavaScript exception, failed bundle load, client-side API failure, or render bug | Console, Network, source maps, and API responses |
| Request has no HTTP status | DNS, TCP, TLS, offline, timeout, extension blocking, or aborted request | Network status message; retry with `curl` from the same host |
| Console reports CORS | Preflight `OPTIONS` or response missing/invalid CORS headers | Inspect both `OPTIONS` and actual request, `Origin`, and response headers |
| Resource blocked by CSP | Content Security Policy disallows that script, style, image, or connect target | Console and `Content-Security-Policy` header |
| Cookie not sent | `Domain`, `Path`, `Secure`, `SameSite`, expiry, or third-party cookie policy | Request `Cookie` and response `Set-Cookie` |
| Stale content despite backend update | Browser cache, service worker, CDN, or proxy cache | Disable cache, inspect cache headers and service worker |
| Redirect loop or bounced back to login | Session cookie not saved/sent, wrong scheme/host behind proxy, expired session, or auth config | `301`/`302` chain, `Location`, `Set-Cookie`, and cookies on follow-up requests |
| Some files load while others fail | Wrong base path, MIME type, cache, CORS, or relative paths | Compare URLs and responses of individual assets |

### 3.3. CORS does not always mean the request missed the server

When JavaScript calls a cross-origin API, the browser enforces the Same-Origin Policy and CORS. For requests requiring preflight, the browser sends an `OPTIONS` request first to ask whether the server permits that origin, method, and headers.

If `OPTIONS` fails or lacks valid CORS headers, the browser may not send the actual request at all. In other cases, the actual request did reach the server and the server returned a response, yet the browser blocks JavaScript from reading it. Inspect both the Network tab and server logs to tell whether the request stopped at preflight, at the actual request, or at the browser's response check.

Never "fix" CORS by casually allowing all origins alongside credentials. Configuration must match valid origins, methods, headers, and the application's cookie policy.

### 3.4. Cookies, sessions, and redirects

For session-based applications, inspect `Set-Cookie` on the login response and `Cookie` on subsequent requests. Common misconfigured attributes include:

- `Domain` and `Path` do not cover the actual URL.
- Cookie has `Secure` while the client accesses over HTTP.
- `SameSite` does not match the navigation or cross-site API flow.
- Cookie is expired or blocked by browser privacy policies.
- Proxy terminates HTTPS while Tomcat/application sees the scheme as HTTP, causing incorrect redirect URLs or cookie flags.

If the browser repeatedly bounces back to the login page, compare session cookies across every redirect step. Also verify proxy configuration and forwarded headers in Tomcat/the application.

### 3.5. Reproducing requests outside the browser

You can use `curl` to inspect HTTP responses without JavaScript rendering:

~~~bash
curl -v -i https://app.example.com/myapp/api/orders
~~~

If you need to send specific headers:

~~~bash
curl -v -i \
  -H "Accept: application/json" \
  -H "X-Request-ID: diagnostic-001" \
  https://app.example.com/myapp/api/orders
~~~

Compare the browser request with `curl`: URL, method, `Origin`, cookies, `Authorization`, `Content-Type`, and body. `curl` does not fully replicate browser CORS enforcement, cookie jars, JavaScript, service workers, or browser caching; a request succeeding in `curl` does not prove the browser experience works too.

Never leave real tokens, session cookies, or personal data in shell history, tickets, or shared logs. Use test accounts and short-lived credentials when reproducing authenticated flows.

## 4. Diagnosing at the reverse proxy, gateway, or load balancer

A proxy sitting between the client and Tomcat can terminate TLS, enforce WAF rules, select backends, limit requests, and manage timeouts. When a proxy returns an error, the response may have been generated at the proxy without Tomcat ever receiving the request.

### 4.1. Reading status codes alongside the response source

| Symptom | Common meaning | What to check |
|---|---|---|
| `400` before reaching Tomcat | Proxy rejected the request or request violates parser/policy | Proxy error log, header/body sizes, URI, and WAF rules |
| `401`/`403` | Could come from gateway auth, WAF, access policy, or application | Determine which log recorded the request and inspect response body/headers |
| `404` | Proxy has no matching route, wrong upstream path, or backend returned `404` | Compare URI before/after rewrite and Tomcat's access log |
| `413` | Body exceeded limit at proxy or container | Compare request body limits across layers |
| `502 Bad Gateway` | Proxy failed to connect to upstream or received an invalid response | Upstream address, connect errors, resets, protocol, and Tomcat status |
| `503 Service Unavailable` | Upstream unready, no healthy backend left, or application/container rejected request | Health checks, backend pool, deployment state, and resource saturation |
| `504 Gateway Timeout` | Proxy waited on upstream past its limit | Connect/response times, Tomcat access log, threads, and dependencies |

Status codes are only clues. An application can intentionally return `502`/`503`/`504`; a WAF can return `403`; a proxy can pass through backend statuses verbatim. Inspect the response body, response headers, proxy logs, and Tomcat access log to confirm the source.

Some Nginx setups log `499` when the client closes the connection before Nginx finishes sending the response. This is an internal Nginx status code commonly seen in logs, not a standard status received by clients in all situations. It can appear when a user cancels a request, a browser times out, or a client disconnects while the upstream is still processing.

### 4.2. Reading upstream timings

Proxy access logs should record total request time, upstream connect time, upstream header time, upstream response time, and which upstream was chosen. In Nginx, variables such as request time, upstream connect time, upstream header time, and upstream response time help isolate bottlenecks:

- High connect time or connection failure: check upstream DNS, network routing, firewalls, Tomcat port, and process state.
- High header time: Tomcat or the application took a long time before sending response headers; check thread pool, application code, and dependencies.
- High response time after headers are sent: the response body is being generated or transferred slowly; check queries, streaming, payload size, and network.
- Multiple upstreams failing sequentially: inspect backend config, health checks, unhealthy instances, or retries amplifying load.

Do not raise timeouts immediately upon seeing `504`. First determine which step is slow upstream. Increasing timeouts can leave requests hanging longer, holding threads and connections longer, and severely degrading the system under load.

### 4.3. Checking routing and forwarded headers

Proxies can alter the URI before forwarding. For example, a trailing slash (or lack thereof) in `proxy_pass` can change the path sent to the backend. Record:

- `Host` received by the proxy and `Host` received by Tomcat.
- Original URI and URI after rewrite.
- Original scheme (HTTP/HTTPS), client IP, and port.
- Upstream address, retry count, and wait duration.
- Request/response headers stripped, overwritten, or added.

`X-Forwarded-For`, `X-Forwarded-Proto`, and `X-Forwarded-Host` require a clear trust policy. Tomcat and the application should accept values set only by trusted proxies. Trusting client-supplied headers directly can falsify or corrupt logged IPs, redirects, absolute URLs, and security policies.

## 5. Diagnosing at the Tomcat Connector and Container

Once a request reaches the Tomcat host, separate Connector/Coyote issues from Catalina or web application issues.

### 5.1. Connector: ports, connections, and HTTP parsing

The Connector accepts connections and hands requests to the container. Check:

1. Is the Tomcat process running and listening on the expected address and port?
2. Can the proxy connect to the backend address from the proxy machine itself?
3. Is the Connector using the intended protocol, TLS configuration, and certificate if TLS terminates at Tomcat?
4. Are there request parsing errors, oversized headers, invalid request lines, or protocol mismatches?
5. Are connection counts, concurrent requests, busy threads, or queues hitting limits?

Parameters such as `maxThreads`, `maxConnections`, and `acceptCount` affect connection acceptance and processing depending on connector/protocol. Do not tune them by guesswork. Correlate metrics, thread dumps, CPU, heap, latency, and dependency wait times before making adjustments.

Useful checks from an authorized host:

~~~bash
curl -v http://127.0.0.1:8080/myapp/health
~~~

On Linux, check listening sockets with `ss`:

~~~bash
ss -lntp
~~~

If the proxy runs on a separate host, test from the proxy machine to the real backend address. Testing `localhost` on the Tomcat host only proves the service accepts local connections on that host, not that firewalls or network paths from the proxy work.

### 5.2. Catalina: application deployment and routing

Catalina manages the container hierarchy. A request must pass through the right Engine, Host, Context, and Wrapper before reaching a servlet.

| Component | Question to check | Example failure |
|---|---|---|
| Engine | Which Engine receives the request? | Multiple Engines configured or unexpected default host |
| Host | Does the hostname match a virtual host? | Domain routes to another Host or app lives under a different Host |
| Context | Are the context path and application deployed? | Requesting `/api` when the WAR is deployed under `/myapp` |
| Wrapper | Does the URL pattern map to a servlet? | Wrong mapping, missing servlet, or wrong HTTP method handling |
| Filter | Did a filter block, redirect, or throw an exception? | Auth filter, CORS filter, encoding filter |

Common causes:

- The WAR is not deployed, failed deployment, or was undeployed.
- The WAR filename creates a context path different from the URL clients call.
- Misconfigured context, virtual host, or welcome file.
- Mismatched servlet mapping, annotation scanning, or `web.xml`.
- A Filter or Valve rejected the request before it reached the servlet.
- Incompatible Servlet API version or `javax`/`jakarta` namespace mismatch.

If Tomcat returns `404`, check the context root first, then inspect mappings and application routes. Not every `404` comes from Tomcat: the application may intentionally return `404` when a record or endpoint is not found.

### 5.3. Distinguishing status codes at the container layer

| Status | Possible Tomcat/container-layer causes | What to cross-check |
|---|---|---|
| `400` | Invalid HTTP request, rejected header or request line | Connector log, proxy rewrites, request headers |
| `401`/`403` | Container security constraint, authenticator, or filter | Realm/auth config, security constraints, filter logs |
| `404` | Missing context, undeployed app, or unmatched servlet/resource mapping | Host, context path, deployment logs, URL mappings |
| `405` | HTTP method not supported by the servlet/endpoint | Mapping and list of supported HTTP methods |
| `413` | Request body exceeded limit at connector or upstream layer | `maxPostSize` and proxy/application limits |
| `500` | Exception in servlet/filter or component initialization failure | Stack trace, localhost/catalina log, and application log |
| `503` | Application not ready, initializing/shutting down, or container rejecting work | Deployment state, connector/host/context status, and resource saturation |

These are common possibilities, not an exhaustive one-to-one table. Determine whether the response came from the Connector, a Valve, a Filter, a servlet, or the proxy.

### 5.4. Reading the right Tomcat logs

Depending on the OS, installation layout, and JULI logging configuration, logs may live in the `logs` directory or be shipped to centralized logging. Useful sources include:

- **Tomcat startup/catalina log:** startup failures, server config errors, app deployment, connector messages, and container-level exceptions.
- **localhost log:** Host/Context messages and web application deployment events depending on logging setup.
- **Access log:** method, URI, status, bytes, client address, and processing time when `AccessLogValve` is enabled.
- **Application log:** logs emitted by frameworks and application code; location depends on configuration.
- **JVM diagnostics:** thread dumps, heap, GC, and process info for resource-related incidents.

Do not search only for the string `ERROR`. Correlate timestamps and request IDs; read lines immediately preceding an exception to find the initial cause. A startup deployment error can produce a wave of `404` responses afterward.

`AccessLogValve` can be enabled in the appropriate `Host` or `Engine` configuration. Illustrative example:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="localhost_access_log"
       suffix=".txt"
       pattern="%h %l %u %t &quot;%r&quot; %s %b %D %{X-Request-ID}i" />
~~~

This pattern logs client address, request line, status, bytes, processing time, and incoming request ID. Verify exact syntax and placement for your running Tomcat version. Access logs may contain URLs, query strings, or identifiers; control file permissions, retention, and sensitive data exposure.

## 6. Diagnosing inside the application

Once you have proven the request reaches the servlet/controller, focus on application code and application configuration.

### 6.1. Tracing where the request goes

Follow the path from filters or interceptors into the servlet/controller:

- Did the request map to the expected endpoint?
- Was it redirected by an authentication flow?
- Did authorization reject the user or tenant?
- Did validation reject the body, parameters, or headers?
- Was an exception caught and converted into an error response?
- Did an exception handler/global handler alter the status code and response body?

With Spring MVC, inspect `DispatcherServlet`, handler mappings, controllers, interceptors, exception resolvers, and the filter chain. With plain Servlet apps, inspect servlet mappings, filters, and listeners. Logs should capture full exception stacks in secure internal locations, while client responses should avoid exposing stack traces, SQL, internal file paths, or secrets.

### 6.2. Distinguishing business errors from infrastructure errors

Some `4xx` responses are valid business outcomes: invalid input, insufficient permissions, missing records, or order states that disallow an operation. Do not treat every `4xx` as an infrastructure failure.

Conversely, an API may return `200` with an error status inside the payload due to legacy API contracts or poor design. Inspect both the response body and application logs rather than relying on status codes alone.

### 6.3. Checking dependencies

An application can receive requests properly yet slow down or fail when calling:

- Databases via JNDI `DataSource` or a connection pool.
- Caches such as Redis.
- Message brokers.
- Identity providers or OAuth/OIDC services.
- External REST/gRPC APIs.
- Filesystems, object storage, or internal services.

Signals to look for:

- `Connection refused` or DNS lookup errors for dependency hosts.
- Exhausted connection pools and rising connection acquisition wait times.
- Slow SQL queries, lock contention, or deadlocks.
- HTTP client timeouts, excessive retries, or open circuit breakers.
- Expired credentials, invalid TLS certificates, or revoked permissions.
- Dependencies returning `429`, `5xx`, or unexpected response schemas.

Compare dependency call durations against total request duration. If the proxy reports `504` after 30 seconds and application traces show a database query took 29 seconds, raising the proxy timeout will not solve the root cause. Optimize the query, indexes, transaction scope, pool sizing, or database capacity.

### 6.4. Thread pools and resource bottlenecks

When many requests slow down simultaneously, examine:

- Is CPU continuously high?
- Is heap growing, or are GC pauses lengthening?
- Are busy request-processing threads hitting their limit?
- What monitors, locks, database connections, or network I/O are threads waiting on?
- Does the connection pool still have idle connections?
- Is a single endpoint or dependency consuming most of the time?

A thread dump captures thread states at a point in time. Take several dumps spaced briefly apart to see whether threads are making progress or stuck. The JVM provides appropriate tools, for example:

~~~bash
jcmd <pid> Thread.print
~~~

Replace `<pid>` with the Tomcat JVM process ID. Protect thread dumps carefully, as stack traces can reveal class names, URLs, context values, or internal details. Do not conclude a thread pool is undersized solely from a large thread count; examine thread states and which resources they are waiting on.

## 7. Sequential isolation workflow

A practical procedure can follow these steps:

1. **Reproduce and record:** capture URL, method, timestamp, status, response body, request ID, and scope of impact.
2. **Inspect the browser:** Network, Console, cookies, CORS, cache, redirects, and timing.
3. **Inspect the edge:** confirm DNS/TLS/connectivity and check whether the proxy received the request.
4. **Inspect the upstream:** check which backend the proxy picked, connect time, header time, response time, and error logs.
5. **Correlate with Tomcat:** search for the request in the access log; if absent, check routing and network path before Tomcat.
6. **Inspect the container:** Connector, Host, Context, Wrapper, deployment, Filters, Valves, and sessions.
7. **Inspect the application:** controller/servlet, auth, validation, exceptions, and business logic.
8. **Inspect dependencies:** databases, JNDI `DataSource`, caches, brokers, and external APIs.
9. **Test the hypothesis:** apply one small change or controlled test request; compare before and after using the same criteria.
10. **Document root cause and prevention:** update dashboards, alerts, runbooks, timeout budgets, and required logging.

Condensed decision flow:

~~~mermaid
flowchart TD
    A["User reports error"] --> B["Reproduce, record URL / timestamp / request ID"]
    B --> C{"Did the browser send the request?"}
    C -->|No| D["Check DNS, TCP, TLS, cache, JS, CORS, cookies"]
    C -->|Yes| E{"Did the proxy record the request?"}
    E -->|No| F["Check DNS, listener, firewall, and routing to proxy"]
    E -->|Yes| G{"Is the request in Tomcat access log?"}
    G -->|No| H["Check upstream, rewrite, WAF, timeouts, and backend connectivity"]
    G -->|Yes| I{"Did the container route to the right app?"}
    I -->|No| J["Check Connector, Host, Context, mapping, Filters, deployment"]
    I -->|Yes| K{"Did the application succeed?"}
    K -->|No| L["Check exceptions, auth, validation, and business logic"]
    K -->|Yes| M{"Are dependencies healthy?"}
    M -->|No| N["Check DB, pools, cache, broker, and external APIs"]
    M -->|Yes| O["Check response, browser rendering, and displayed data"]
~~~

The diagram helps select which layer to inspect next; in real incidents, multiple issues can overlap. For instance, a proxy timeout can stem from a slow database, while a browser cancelling a request can make the proxy log `499` even as the application continues processing.

## 8. Quick symptom-to-investigation table

| Symptom | Starting point | Next checks |
|---|---|---|
| Domain fails to open | Browser and DNS | DNS records, resolver, routing, firewall, TLS |
| TLS certificate warning | TLS at browser or proxy | Hostname/SAN, chain, expiry, SNI, and TLS termination point |
| Browser reports CORS | Browser Network/Console | `OPTIONS`, `Origin`, allowed headers/methods, and actual response |
| Proxy returns `502` | Proxy error log | Backend address, Connector port, process state, resets, and protocol |
| Proxy returns `504` | Upstream timing | Tomcat access time, thread dumps, queries, and API dependencies |
| Tomcat returns `404` | Catalina access/deploy logs | Host, context path, WAR name, servlet mapping, and routes |
| Tomcat returns `500` | Application/localhost logs | First exception, filter/controller, and dependencies |
| Fails for only one user | Browser/session/auth | Cookies, roles, tenant, data, and session affinity |
| Fails on only one instance | Proxy upstream and instance logs | Deployment version, config, JNDI, classloader, sessions, and resources |
| Fails only under high load | System-wide metrics | Thread pool, accept queue, CPU, GC, connection pool, DB, and retries |
| Bounced back to login after signing in | Cookies and redirect chain | `Set-Cookie`, `SameSite`/`Secure`, sessions, proxy scheme, and auth |
| API returns `200` yet UI fails | Browser Console and payload | JSON schema, JavaScript, state management, and rendering |

## 9. Practical scenario: request fails with 504 through a proxy

Suppose a user calls a report endpoint. Via the public domain, the request takes around 30 seconds and returns `504`. Calling the health endpoint still returns `200`.

Do not start by raising the proxy timeout. Trace the same request:

**Step 1 — Browser:** Network shows the full request was sent with no DNS/TLS errors; the `504` response is HTML generated by the gateway. TTFB is nearly 30 seconds.

**Step 2 — Proxy:** the error log records `upstream timed out while reading response header`. The upstream address points to the right Tomcat instance. Connect time is low, while header wait time is nearly 30 seconds. This shows the proxy connected to Tomcat but did not receive response headers in time.

**Step 3 — Tomcat:** the access log contains the matching request with a processing duration near 30 seconds. Thus, the request reached Tomcat; the failure did not stop at the browser or proxy routing.

**Step 4 — Application:** application logs show the controller calling the reporting service and then waiting to acquire a connection from the `DataSource`. Metrics confirm the connection pool has zero idle connections and acquisition wait time is climbing.

**Step 5 — Dependency:** the report query runs slowly and holds a connection inside a transaction for too long. Concurrent requests exhaust the pool.

The root-cause hypothesis has been narrowed down to the query and connection usage. Remediation may involve optimizing the query/indexes, shortening transaction hold times, checking for connection leaks, sizing the pool within database limits, and capping endpoint concurrency. Afterward, re-measure query duration, pool wait time, request latency, and `504` rate under representative load.

The health endpoint still returns `200` because it does not traverse the reporting path and may not touch the database. A simple health check does not prove every business flow in the application is healthy.

## 10. Logging, monitoring, and tracing to shorten resolution time

A production system should have three complementary observability pillars:

### Logs — knowing what happened

- Proxy access/error logs: request, upstream, status, and duration.
- Tomcat access log: whether the request entered the container and how long it took.
- Tomcat/container logs: startup, deployment, connector, context, and runtime errors.
- Application logs: request ID, business operation, exceptions, and dependencies.
- Dependency logs: queries, connections, timeouts, and target-service errors.

Logs should include standardized timestamps, severity levels, service/instance identifiers, request IDs, and enough context to diagnose causes. Avoid logging passwords, access tokens, raw session IDs, card data, or sensitive payloads. Use masking, field allowlists, and access controls.

### Metrics — knowing the scale of the problem

Useful indicators:

- Request rate, `4xx`/`5xx` rates, and p50/p95/p99 latency at both proxy and application.
- Upstream connect time, response time, retries, and unhealthy backend counts.
- Tomcat busy threads, current threads, max threads, active connections, and request processing time.
- JVM heap usage, GC pauses, CPU, process uptime, and thread count.
- Database pool active/idle/waiting counts, query latency, timeouts, and connection counts.
- Error rates, latency, and saturation for caches, brokers, and external APIs.

Compare metrics per instance to spot a single node diverging from the rest. Cluster-wide averages can mask one failing instance.

### Traces — knowing where time is spent

Distributed tracing breaks a request into spans across the proxy, application, and dependencies. With a consistent trace ID, you can see time spent in controllers, databases, HTTP clients, or brokers. Configure standard trace propagation and keep sensitive data out of span attributes.

Logs answer what specific event occurred; metrics show magnitude and trends; traces reveal the path and timing of a single request. Combining all three quickly distinguishes errors at the browser, proxy, Tomcat, or application.

## 11. Common troubleshooting mistakes

**Restarting immediately on `500` or `503`.** Restarting can destroy evidence, clear state, and only mask symptoms temporarily. Before restarting, collect logs, metrics, thread dumps, and deployment status whenever possible.

**Assuming `404` is always Tomcat's fault.** `404` can come from proxy routing, context path, servlet mapping, or business logic. Find which component generated the response.

**Raising timeouts to cure every `504`.** Timeouts are merely wait caps. If a query, lock, or dependency is stalled, raising timeouts can exhaust threads and connections even faster.

**Checking only the catalina log.** A request leaves records across access logs, application logs, proxy logs, or dependency logs. No single log file holds the entire journey.

**Treating a `200` health endpoint as proof the whole system is healthy.** Health checks should distinguish liveness from readiness and verify targeted dependencies. A lightweight endpoint can miss failures in real business paths.

**Changing multiple settings at once.** Changing proxy timeouts, Tomcat thread pools, and database pools simultaneously makes it hard to know what caused the outcome. Make changes with a clear hypothesis, measurement, and rollback plan.

**Sharing HAR files or logs containing sensitive data.** HAR captures can contain cookies, `Authorization` headers, queries, and request/response payloads. Sanitize and redact sensitive fields before sharing.

## 12. Incident handling checklist

1. Record timestamp, timezone, URL, method, status, impact scope, and request ID.
2. Save browser evidence: Network, Console, redirects, cookies, and timing.
3. Determine whether the response came from the browser, proxy, Tomcat, or application.
4. Locate the same request in proxy logs and Tomcat access logs.
5. Inspect upstream timings, Connector, deployment, context, and servlet mappings.
6. Search the request ID in application logs, exception stacks, and traces.
7. Check dependencies, pools, threads, CPU, heap, and GC if bottlenecks appear.
8. Review configuration and recent changes: deployments, certificates, DNS, routing, secrets, datasources, or firewalls.
9. Test the hypothesis using a controlled request and a small change.
10. Document root cause, impact, recovery steps, and preventive measures.

## Conclusion

Distinguishing errors at the browser, proxy, Tomcat container, and application comes down to finding the first boundary where the request veers off course. Browser DevTools show what the client sent and which policies blocked it; proxy logs show which upstream was selected and where it waited; Tomcat access and container logs confirm the request entered the runtime and how it was routed; application logs and traces show what application code and dependencies did. When every layer records consistent request IDs, timestamps, and durations, tracing from a visible symptom down to the root cause becomes fast and verifiable.
