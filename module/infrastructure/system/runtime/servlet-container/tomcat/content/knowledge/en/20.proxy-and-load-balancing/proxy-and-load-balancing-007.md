# Synchronizing Timeouts and Request Limits Across Layers

A Java application deployed on Apache Tomcat rarely receives requests directly from a browser. A request may pass through a CDN, Web Application Firewall (WAF), load balancer, reverse proxy, Tomcat Connector, servlet/filter, HTTP client library, and then reach a database or downstream service. **Each layer has its own timeout clocks, queues, buffers, and size limits.** If these limits are configured independently, users may see 413, 400, 408, 499, 502, or 504 even when the application ultimately succeeds—or conversely, the proxy has already closed the request while a Tomcat thread stays busy.

Synchronizing timeouts and request limits does not mean setting the exact same number at every layer. Connect timeouts, read-idle timeouts, keep-alive timeouts, overall request deadlines, header limits, and payload limits **measure different things**. A sound design clearly distinguishes what each parameter means, allocates time budgets per business operation, and preserves control under overload. Afterward, it must be verified using real requests, multi-layer logs, and measurements under load.

This lesson belongs to the **Proxy and Load Balancing** chapter of the `RUNTIME_SERVLET_CONTAINER_TOMCAT` module. The module covers Tomcat architecture and operations as a servlet container for Java applications—from connectors, servlet lifecycle, classloaders, WARs, sessions, and JNDI to TLS, logging, monitoring, performance, and production troubleshooting. This lesson focuses on aligning network and application layers around a unified service contract, avoiding conflicting timeouts/limits, and supporting verified rollouts and rollbacks.

## 1. The end-to-end picture

A common topology:

~~~mermaid
flowchart LR
    C[Browser / API client] --> L[Edge LB / CDN / WAF]
    L --> P[Nginx / HAProxy]
    P --> T[Tomcat Connector]
    T --> S[Servlet / framework]
    S --> H[Outbound HTTP client]
    S --> D[(Database)]
    H --> X[Dependent service]
~~~

Not every system includes all layers in the diagram. Some clusters use a cloud load balancer forwarding directly to Tomcat, some have Nginx terminating TLS and forwarding HTTP, some use AJP instead of HTTP, or a sidecar proxy sits alongside the application.

Every layer can reject a request before it reaches Tomcat:

| Layer | Typical timeouts | Typical limits |
|---|---|---|
| API client | Connect, request deadline, socket read | Upload size, retry budget |
| Edge LB/CDN/WAF | Idle connection, backend response, product-specific request timeout | Body/header limits, connection/rate limits |
| Reverse proxy | Client header/body read, upstream connect/send/read, keep-alive | `client_max_body_size`, header buffers, buffer capacity |
| Tomcat Connector | `connectionTimeout`, `keepAliveTimeout`, configurable upload timeout | `maxConnections`, `maxThreads`, `maxHttpRequestHeaderSize`, `maxParameterCount` |
| Servlet/framework | Async timeout, request/deadline/interceptor timeout | Multipart config, validation, per-endpoint quotas |
| HTTP client/DB | Pool wait, connect, response/read, query timeout | Pool size, payload limit, connection count |

**Principle:** identify which layer raised the error first. Do not tweak Tomcat `connectionTimeout` when the proxy rejected the request due to `client_max_body_size`; nor simply raise `proxy_read_timeout` if an unbounded database query is stuck.

## 2. Three types of time to keep separate

### 2.1. Connect timeout

A connect timeout bounds the time to establish a TCP connection to the next endpoint, possibly including or excluding adjacent phases depending on the library. For example, Nginx `proxy_connect_timeout` bounds waiting to connect to the Tomcat upstream—**not how long a Servlet is allowed to run**.

A connection established in 10 ms can still wait 50 seconds to read a response. Raising the connect timeout to 60 seconds will not cure a slow Servlet after TCP has already connected.

### 2.2. Idle/read/write timeout

A read timeout typically bounds **an interval with no incoming data** during a read phase. In Nginx, `proxy_read_timeout` applies between two successive reads from the upstream, not as a total deadline to receive the entire response.

For instance, if Tomcat emits one byte every 20 seconds and `proxy_read_timeout` is 30 seconds, a multi-minute response may never trip this timeout because each quiet gap is under 30 seconds.

Similarly, upstream or client write timeouts often measure wait gaps between successive write operations rather than total request/response duration.

### 2.3. Overall request deadline

A **deadline** is the final time by which a business operation must produce a result. For example, a synchronous API must complete within 50 seconds from application receipt, including database calls, dependent services, and processing.

An application can enforce deadlines via cancellation tokens, context deadlines, interceptors, or framework-specific timeouts. Tomcat's `connectionTimeout` alone cannot create a business deadline, because that attribute primarily governs connection/request-line reads rather than total synchronous Servlet execution time.

### 2.4. Keep-alive timeout

An HTTP keep-alive timeout is how long an idle socket may wait for **the next request** on a reused connection—not time allotted for an in-flight request.

Tomcat's `keepAliveTimeout` and Nginx's `keepalive_timeout` govern idle connection lifecycles on different sides. The two numbers need not match, but they should align with connection pooling to avoid premature closes causing excessive reconnects/resets.

### 2.5. Quick comparison table

| Concept | Where the clock starts | Do not mistake it for |
|---|---|---|
| TCP connect | When establishing connection to peer | Business processing duration |
| Header read | While waiting for request headers | Time to read entire upload and response |
| Request body read | While reading client body or sending upstream | API deadline |
| Upstream read-idle | While waiting for response bytes from upstream | Total response duration |
| Application deadline | When logic sets the completion limit | Connection idle timeout |
| Keep-alive idle | After a request finishes on a reused connection | Active request timeout |
| Queue wait | While waiting for a free resource to process a request | Backend connect timeout |

## 3. Draw the timeline before picking numbers

Suppose a synchronous request travels from client through Nginx to Tomcat and then the database:

~~~text
0 ms           8 ms          20 ms          300 ms       1 500 ms
|---------------|--------------|---------------|-------------|
Client -> LB   LB -> Nginx    Nginx -> Tomcat  App -> DB   Response

Additional intervals may include:
- TLS handshake and certificate verification.
- Waiting for an available connection or thread at proxy/Tomcat.
- Reading client headers/body.
- Buffering the request in the reverse proxy.
- Executing auth, filters, JDBC queries, and outbound HTTP calls.
- Streaming or buffering the response back to the client.
~~~

Measurements at each layer start and end at different points. An app may report 1.2 seconds of processing while the client observes 2.5 seconds due to upload transfer, queueing, network latency, and response download.

### 3.1. Rough budget formula

For a non-streaming API, you can estimate:

~~~text
Total client-observed latency
  ≈ TLS/network + ingress queue
    + request transfer/buffering
    + app queue + business processing
    + response transfer + proxy overhead
~~~

This is a descriptive breakdown, **not** a formula for adding timeouts together into a deadline. Timeouts can overlap and some phases run concurrently. Total client latency should be measured via tracing or benchmarks rather than mechanically summing attributes.

### 3.2. Define business targets first

Example operational targets for `/api/orders`:

- p95 latency under 800 ms at normal load.
- p99 under 2 seconds when healthy.
- Dependency failures must not hang requests past 50 seconds.
- Controlled 5xx responses when deadlines expire.
- Oversized requests rejected before exhausting heap or disk.

These numbers are **hypothetical examples**, not universal SLOs. For 2 GiB uploads, long polling, or multi-minute reports, design dedicated endpoints instead of reusing short-query API timeouts.

## 4. Aligning time budgets around the same operation

Instead of setting every timeout to 60 seconds, break down operations:

| Operation | Controlling layer | Example target |
|---|---|---|
| Open TCP from proxy to Tomcat | Nginx `proxy_connect_timeout` | 3 seconds |
| Acquire database connection | JDBC pool acquisition timeout | 2 seconds |
| Run standard query | Appropriate driver/query timeout | 15 seconds |
| Call HTTP dependency | HTTP client connect/read/deadline | 20–25 seconds |
| Complete synchronous business logic | Application deadline | 50 seconds |
| Wait for response bytes from Tomcat | Nginx `proxy_read_timeout` | 65 seconds idle |
| Wait on idle connection at edge | LB idle timeout | e.g. 75 seconds if backend emits nothing sooner |

Numbers in this table only illustrate **operation-specific budgets**. Measure and tune for real workloads. There is no universal law requiring outer timeouts to exceed inner timeouts across every timeout category, because they measure different phases and start points.

### 4.1. Why should inner deadlines usually fire before outer idle timeouts?

For an API returning one final non-streaming response, if the app has a 50-second deadline while the proxy closes connections after 30 seconds of silence, the client sees `504` even though the app keeps working up to second 50.

If you want the app to return a structured error (such as `503` with a business error code), the proxy must **not give up before the app has a chance to finish** that response phase. A `proxy_read_timeout` of 65 seconds can fit a 50-second application deadline here, leaving a small buffer to serialize and transmit the response.

However, `proxy_read_timeout` does not create a total request deadline: a streaming app emitting chunks periodically can stay open longer than 65 seconds. If you need a hard cap on streaming duration, enforce a dedicated limit/deadline.

### 4.2. Avoid overlapping unowned timeouts

If the client has a 30-second deadline, edge has 45 seconds, proxy read-idle is 65 seconds, and app deadline is 50 seconds, the client can walk away before the app stops. Detect client disconnects, cancel downstream work when appropriate, and cap concurrent in-flight work.

Deadline coordination should ensure:

- Never start new downstream service calls if remaining budget is too small.
- Never retry indefinitely, since every retry spends its own timeout.
- Cancel queries/outbound requests when work is no longer useful and drivers support cancellation.
- Log timeouts at **the layer that actually triggered them** and propagate trace IDs across layers.

### 4.3. Clocks start at different times across hops

A 5-second HTTP client timeout may start the instant a user clicks, whereas `proxy_read_timeout` starts only when Nginx waits for data from Tomcat. Comparing two numbers without knowing when their clocks start leads to wrong conclusions.

If passing absolute deadlines between services, account for clock skew and trust boundaries. If propagating relative budgets, each hop should subtract elapsed time and enforce a system-owned maximum rather than letting clients request infinite deadlines.

## 5. Nginx: timeouts to distinguish

Nginx serves as the reverse-proxy example here, though the same principles map to HAProxy, Envoy, or cloud load balancers using **semantically equivalent** settings.

| Nginx directive | Primary purpose | Common misconception |
|---|---|---|
| `proxy_connect_timeout` | Establish connection to upstream | Does not bound Servlet execution time |
| `proxy_send_timeout` | Timeout between write operations sending request to upstream | Not a total upload deadline |
| `proxy_read_timeout` | Timeout between read operations receiving response from upstream | Not a total response duration |
| `client_header_timeout` | Wait for client to send request headers | Does not bound business processing |
| `client_body_timeout` | Wait for client body bytes between reads | Not a total upload duration |
| `send_timeout` | Wait between writes sending response to client | Not an SLA latency cap |
| `keepalive_timeout` | Wait for next request from client on idle connection | Does not apply to an active request |
| `proxy_next_upstream_timeout` | Bounds total time across upstream retries/failover | Does not replace application deadlines |

Each Nginx timeout is scoped to a specific stage rather than controlling every phase end-to-end.

### 5.1. Nginx example in front of Tomcat

Illustrative configuration for a typical API:

~~~nginx
upstream inventory_tomcat {
    server 10.0.10.21:8080;
    server 10.0.10.22:8080;
    keepalive 32;
}

server {
    listen 443 ssl;
    server_name inventory.example.test;

    ssl_certificate     /etc/nginx/tls/inventory.crt;
    ssl_certificate_key /etc/nginx/tls/inventory.key;

    client_header_timeout 15s;
    client_body_timeout 30s;
    keepalive_timeout 20s;
    client_max_body_size 25m;

    location / {
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header Connection "";

        proxy_connect_timeout 3s;
        proxy_send_timeout 30s;
        proxy_read_timeout 65s;
        proxy_pass http://inventory_tomcat;
    }
}
~~~

This is an **illustrative snippet**, not a complete production config. TLS files, firewalls, DNS, trusted proxies, location rules, buffering, retry policies, health checks, and per-endpoint body limits must be added for your real system. Never adopt numbers just because they "look balanced"; validate them against your app and clients.

### 5.2. `proxy_read_timeout` is not a total request timeout

If the backend emits a chunk every 30 seconds while `proxy_read_timeout` is 65 seconds, the response can last much longer than 65 seconds. Conversely, if the backend sends zero bytes for 66 seconds, Nginx closes the upstream and returns `504` if response headers have not yet been sent; if headers were already flushed, the client sees a truncated stream instead of a clean `504`.

To cap total request duration, enforce deadlines in the application, edge, or framework; raising read timeouts just to hide `504` often masks a hung dependency.

### 5.3. `proxy_request_buffering` changes when Tomcat sees uploads

Nginx can buffer request bodies before sending them upstream:

~~~nginx
location /upload/ {
    client_max_body_size 25m;
    proxy_request_buffering on;
    proxy_pass http://inventory_tomcat;
}
~~~

With buffering enabled, slow client uploads are caught by `client_body_timeout` or Nginx temporary storage **before Tomcat receives most of the body**. With buffering disabled, the body streams directly to Tomcat, putting Connector upload timeouts, network stability, and application parsing directly in the path.

Changing buffering also affects retries: once the proxy has already transmitted part of a request body to an upstream, retrying on another backend is constrained and may be business-unsafe. Never turn buffering off just to save disk without testing slow clients, large uploads, and backend failover.

## 6. Tomcat HTTP Connector: timeouts and concurrency

Tomcat receives HTTP connections from proxies or clients through a Connector. For HTTP/1.1 NIO, understand these attributes according to Tomcat's semantics rather than assuming a 1:1 mapping with Nginx.

| Tomcat attribute | Operational meaning | Pitfall to avoid |
|---|---|---|
| `connectionTimeout` | Time waiting for initial request data per Connector rules | Never treat as a Servlet deadline |
| `keepAliveTimeout` | Time waiting for next request on a keep-alive connection | Never confuse with active request duration |
| `maxKeepAliveRequests` | Max requests over one HTTP keep-alive connection | Not the instance's max concurrency |
| `connectionUploadTimeout` | Upload wait timeout when separate upload timeout is enabled | Does not cap total request duration globally |
| `disableUploadTimeout` | Controls whether a distinct timeout applies during uploads | Never toggle without considering proxy buffering |
| `maxConnections` | Max accepted/processed connections per protocol limit | Not equal to application worker thread count |
| `maxThreads` | Connector worker threads if using internal executor | Not equivalent to DB pool size |
| `acceptCount` | OS socket backlog when max connections reached | Not an infinite queue; not a substitute for backpressure |
| `asyncTimeout` | Default timeout for Servlet asynchronous processing | Does not automatically bound synchronous Servlets |

Defaults vary by Tomcat version, protocol, and executor. Read the Tomcat 10.1 HTTP Connector documentation and verify which Connector actually serves traffic before tuning.

### 6.1. Internal Connector example

~~~xml
<Connector
    address="10.0.10.21"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    keepAliveTimeout="15000"
    maxKeepAliveRequests="100"
    maxConnections="8192"
    maxThreads="200"
    acceptCount="100"
    maxHttpRequestHeaderSize="16384"
    maxParameterCount="1000"
    maxPostSize="2097152" />
~~~

These numbers are **examples to illustrate units and ranges**, not recommended production baselines for every app. Connector timeouts are in milliseconds (ms), whereas Nginx commonly uses `3s`, `30s`. Confusing `20000` with seconds produces severe misconfigurations.

In practice, bind the Connector to a private address if Nginx runs on another host inside a protected network. Use `127.0.0.1` when co-located; never bind `0.0.0.0` assuming nobody can reach it publicly.

### 6.2. Why does `connectionTimeout=20000` not stop a 20-second Servlet?

Suppose Tomcat finished reading the request headers and the Servlet runs a 90-second database call. `connectionTimeout` is not a watchdog over Servlet invocation, so execution continues regardless of the `20000` ms setting.

For synchronous execution, enforce timeouts/deadlines in the application/framework and dependency clients. For async Servlets, `AsyncContext.setTimeout` and timeout listeners help, though container timeout callbacks do not automatically abort work running in external executors or active SQL statements.

### 6.3. `AsyncContext` timeout and background tasks

Illustrative example using Servlet asynchronous mode:

~~~java
import jakarta.servlet.AsyncContext;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet(urlPatterns = "/async-report", asyncSupported = true)
public class ReportServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {
        AsyncContext async = request.startAsync();
        async.setTimeout(50_000);  // 50 seconds

        // Only illustrates setting timeout; in real systems:
        // run business logic on a bounded managed executor,
        // register an AsyncListener, and ensure complete/cleanup.
        async.start(() -> {
            try {
                async.getResponse().setContentType("text/plain;charset=UTF-8");
                async.getResponse().getWriter().write("done");
            } catch (IOException error) {
                // Controlled logging; never print sensitive data.
            } finally {
                async.complete();
            }
        });
    }
}
~~~

This snippet only sets an async threshold and simulates instant work—it is **not a production-ready long-running report pattern**. Real applications must handle timeouts firing before background tasks finish, avoid writing to closed responses, cancel work where appropriate, and bound thread pools. For genuinely long async tasks, `AsyncListener.onTimeout` should coordinate cancellation and cleanup.

### 6.4. Thread pools, queueing, and `maxConnections`

In synchronous Servlets, worker threads block while waiting on HTTP dependencies or JDBC. A huge `maxThreads` will not raise throughput if the database pool is tiny or downstream services are saturated.

~~~text
Client connections
    -> Tomcat maxConnections / socket accept
    -> Executor/maxThreads
    -> Servlet
    -> JDBC pool (max connections)
    -> Database
~~~

When inner resources saturate, raising `maxThreads` too high only increases queueing, p99 latency, and memory usage. Design concurrency budgets holistically across thread pools, DB pools, bulkheads, queue timeouts, and rate limiting instead of blindly bumping `acceptCount`.

Tomcat can also use a shared `Executor`. When a Connector references an `Executor`, `maxThreads` on the Connector may no longer govern worker threads; check the actual `Executor`. That is another reason reading a single attribute in `server.xml` is insufficient to explain runtime behavior.

### 6.5. Connection upload timeout

If an application must accept streamed uploads directly, evaluate `connectionUploadTimeout` together with `disableUploadTimeout`, checking docs for your exact version. When Nginx buffers the entire body before forwarding, Tomcat usually stays shielded from slow client network links.

For long uploads, separate the phases:

- Slow client sending causes Nginx `client_body_timeout`.
- Slow Nginx transmission to Tomcat causes `proxy_send_timeout`.
- Tomcat awaits body bytes on its Connector.
- Application parses multipart, writes temp files, or uploads to object storage.
- Slow client reads response after upload finishes.

Do not paper over all phases with a giant 10-minute timeout; isolate upload endpoints and pick targeted resource protections.

## 7. Request limits must be layered properly

Requests vary across distinct size dimensions:

~~~text
HTTP request line:
  POST /api/items?filter=... HTTP/1.1
Headers:
  Host, Cookie, Authorization, tracing, custom headers...
Body:
  application/json
  application/x-www-form-urlencoded
  multipart/form-data
  binary stream
~~~

A header limit does not stop an oversized JSON body; a form-parameter limit does not automatically stop a raw binary upload. Distinguish:

| Type | Example limit | Purpose |
|---|---|---|
| URI/request line | Proxy request-line buffers, Tomcat request-header parsing limits | Prevent huge URIs from exhausting memory or failing parsers |
| Single header field | Nginx header buffer limit | Block an oversized `Cookie`/`Authorization` field |
| Total headers | Tomcat `maxHttpRequestHeaderSize` and proxy limits | Block excessive cumulative headers |
| Whole request body | Nginx `client_max_body_size`, API gateway body limit | Reject out-of-policy uploads/requests before backend |
| Form decoding | Tomcat `maxPostSize`, `maxParameterCount` | Bound form-parameter parsing cost |
| Multipart | `@MultipartConfig` or framework multipart settings | Limit total multipart, per-file size, and temp space |
| JSON/query semantics | Framework validation, max collection depth/items | Reject byte-valid payloads that are business-oversized |
| Response | Proxy buffers, app serialization, client body limits | Protect memory, disk, and network during egress |

### 7.1. Exceptions to "outer limits must not be smaller than inner limits"

If an app allows 20 MiB per file and 24 MiB total multipart, the proxy might set 25 MiB to leave room for boundary overhead, letting the app enforce file-type, auth, and per-part rules.

However, if the proxy intentionally caps global bodies at 10 MiB for platform protection while one internal app expects 24 MiB, that policy mismatch should be solved via a dedicated route or direct object-storage upload. There is no universal "bigger outside is always better" rule; what matters is **effective limits aligned with the API contract and expected error responses**.

### 7.2. Nginx `client_max_body_size`

Example upload API location with a dedicated limit:

~~~nginx
location /api/upload/ {
    client_max_body_size 25m;
    proxy_request_buffering on;
    proxy_pass http://inventory_tomcat;
}
~~~

Nginx returns HTTP `413` when a request body exceeds the configured cap. Depending on `Content-Length` vs. streaming, rejection can happen before or while reading the body. If Nginx returns `413`, raising Tomcat limits will not fix it.

Nginx body limits can sit in `http`, `server`, or `location` blocks. With multiple locations, confirm **which rule actually matches** the URI; a specialized upload location can override the server default.

### 7.3. Header limits between Nginx and Tomcat

Nginx uses `client_header_buffer_size` and `large_client_header_buffers` for HTTP/1.x request lines/headers; these do not map 1:1 onto Tomcat's cumulative `maxHttpRequestHeaderSize`.

Example:

~~~nginx
server {
    listen 443 ssl;
    server_name inventory.example.test;
    client_header_buffer_size 2k;
    large_client_header_buffers 4 16k;
    # ...
}
~~~

With that config, Nginx can accept a set of headers whose combined byte length still exceeds Tomcat's total header cap. Thus **setting 16 KiB at both layers does not guarantee identical acceptance**. Tomcat enforces total request-header bytes, whereas the proxy enforces per-buffer and buffer-count caps.

When requests are rejected:

- `400` may indicate Tomcat failed to parse request/headers.
- `414` typically relates to an oversized request URI at the proxy.
- `431` relates to oversized headers depending on server/proxy.
- `502` can appear at the proxy if the backend abruptly drops the connection on a parse failure; verify in logs.

Never blindly raise header limits to hundreds of KiB just to "fix" bloated cookies. Investigate whether the app is issuing oversized tokens/cookies or accumulating excessive tracing headers.

### 7.4. `maxPostSize` is not a global upload limit

Tomcat's `maxPostSize` governs POST bytes processed by the container when **parsing form parameters**; it is not a universal switch capping JSON bodies, binary streams, or streams read directly via `ServletInputStream`.

For `application/json`, enforce body size limits at the proxy/API gateway and/or application layer. For multipart uploads, rely on `MultipartConfig` or framework file/request caps. Never raise `maxPostSize` to 100 MiB thinking every endpoint is now safely capped at 100 MiB.

### 7.5. `maxParameterCount`

Tomcat uses `maxParameterCount` to cap how many parameters the container parses from query strings and form bodies. This mitigates parameter-explosion risks, but does not replace validation on JSON payloads or business queries.

When the limit is hit, behavior can depend on container configuration and filters; do not assume a single uniform HTTP status code across all versions. If your app must **reject oversized requests** cleanly rather than continuing with dropped parameters or parse errors, use explicit rejection checks and test them.

## 8. Multipart: separating file size from total request size

Example file-upload Servlet with limits:

~~~java
import jakarta.servlet.annotation.MultipartConfig;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;

@WebServlet("/api/upload")
@MultipartConfig(
    fileSizeThreshold = 1024 * 1024,
    maxFileSize = 20L * 1024 * 1024,
    maxRequestSize = 24L * 1024 * 1024
)
public class UploadServlet extends HttpServlet {
    // In doPost, enforce authentication, file-type validation,
    // filename sanitization, storage quotas, and upload error handling.
}
~~~

Meaning:

- `maxFileSize` is the maximum size of **a single file**.
- `maxRequestSize` is the maximum size of **the entire multipart request**, including all parts and overhead.
- `fileSizeThreshold` sets the size threshold beyond which parts spill to disk; it is not a security cap for total request size.

If you cap `maxFileSize` at 20 MiB without capping `maxRequestSize`, multiple files in one request can blow past memory/disk budgets. Conversely, if Nginx caps total body size at 15 MiB, clients can never upload a 20 MiB file through that route.

For real uploads, leave headroom in `maxRequestSize` for multipart boundaries and metadata. The proxy cap may sit slightly above the app cap so the app can emit domain-specific error payloads—or lower if the priority is shedding abuse early at the edge with `413`.

### 8.1. Temporary file precautions

With multipart parsing, uploaded parts may be written to a temp directory. Control:

- Temp volume capacity and quotas.
- Directory permissions.
- Cleanup even on client disconnect or upload failures.
- Concurrent uploads and bandwidth limits.
- Ensuring upload paths can never write into `CATALINA_BASE/webapps` or `WEB-INF/lib`.

Individual requests under the byte limit can still exhaust resources if thousands of clients upload simultaneously. Pair body limits with concurrency/rate limits and capacity planning.

### 8.2. Very large uploads: consider changing architecture

For multi-gigabyte files, streaming everything through LB/proxy/Tomcat ties up long-lived connections, internal bandwidth, and temp disk. A common pattern lets clients upload directly to object storage via short-lived signed URLs/tokens while the backend handles authorization, metadata, and completion callbacks.

This architecture still needs auth, validation, checksums, antivirus scanning, and error handling, while keeping heavy bulk transfers off regular API thread/connection budgets.

## 9. HAProxy and cloud load balancers: map by semantics, not by name

Not all reverse proxies use Nginx-like directives. HAProxy, for example, defines these timeout groups:

| HAProxy setting | Typically controls | Closest Nginx problem area |
|---|---|---|
| `timeout connect` | Waiting to connect to backend server | `proxy_connect_timeout` |
| `timeout client` | Client-side inactivity depending on state/protocol | Client-side read/write inactivity, not identical to one directive |
| `timeout server` | Backend-side inactivity waiting/sending data | `proxy_read_timeout`/`proxy_send_timeout` depending on direction |
| `timeout http-request` | Waiting for a complete valid HTTP request per HAProxy rules | `client_header_timeout` in intent, not exact equivalence |
| `timeout http-keep-alive` | Waiting for the next HTTP request | `keepalive_timeout` |
| `timeout queue` | Max wait for a free backend slot | Queue budget |
| `timeout tunnel` | Connection after upgrading to a tunnel | WebSocket/tunnel idle budget |

Example:

~~~haproxy
defaults
    mode http
    timeout connect       3s
    timeout client        70s
    timeout server        65s
    timeout http-request  15s
    timeout http-keep-alive 15s
    timeout queue         2s

frontend https_in
    bind :443 ssl crt /etc/haproxy/certs/inventory.pem
    default_backend tomcat_nodes

backend tomcat_nodes
    balance roundrobin
    option httpchk GET /health/ready
    server node1 10.0.10.21:8080 check
    server node2 10.0.10.22:8080 check
~~~

This structural snippet compares timeouts; certificates must be secured, health endpoints must fit the app/`Host`, and proxy–Tomcat trust must be configured separately. HAProxy versions differ in syntax and features, so check the manual for your running version.

Never mechanically translate `proxy_read_timeout 65s` into `timeout server 65s` assuming identical behavior. HAProxy models HTTP requests, tunnels, client/server activity, and queues distinctly.

### 9.1. Cloud load balancers: idle and request timeouts may differ

A cloud load balancer can enforce:

- Idle timeouts for connections sending no bytes.
- Backend connection timeouts.
- Per-request or per-stream response timeouts.
- Header size, body size, or total upload time limits.
- Health-check thresholds and ejection timings.
- Connection draining / deregistration delays during deploys.

No universal numbers fit all cloud providers. Read documentation for **the exact product, LB tier (L4/L7), protocol (HTTP/1.1 vs. HTTP/2), and frontend–backend path**.

For example, a 60-second LB idle timeout does not necessarily mean total request duration is capped at 60 seconds. Active streaming may last longer; conversely, a request that emits no chunk before the idle cutoff gets closed even though the app is still working.

### 9.2. Health checks and timeouts

Health-check timeouts must be short, stable, and measure meaningful capacity. If `/health/ready` runs heavy queries or waits on slow dependencies, the LB may repeatedly pull and re-add nodes, piling load onto surviving instances.

Distinguish:

- Liveness: can the process make progress, or does it need restarting?
- Readiness: is the node ready for new traffic?
- Dependency health: are databases/services functioning adequately?

Do not use a heavy aggregate check with a long deadline as the probe for every node. Test per-node overload behavior, draining schedules, and in-flight connection handling during deployments.

## 10. Client timeouts, retries, and duplicate side-effect risks

A proxy timeout response **does not prove Tomcat stopped executing**. Example:

~~~text
T=0s   Client POST /payments
T=1s   Tomcat receives request
T=25s  Client times out, closes connection
T=30s  Database commit succeeds
T=35s  Tomcat writes response, but client is gone
T=36s  Client retries POST /payments
~~~

Without idempotency on `/payments`, retrying creates a duplicate charge. This is a business-contract and timeout-coordination issue, never fixed by raising `maxThreads`.

### 10.1. Classifying retryable requests

| Request type | Safe to retry automatically? | Conditions |
|---|---|---|
| Read-only `GET` | Often worth considering | No side effects; bounded attempts and total budget |
| `HEAD` | Similar to `GET` when standard-compliant | Does not mutate state |
| Properly idempotent `PUT` | Conditional | Check version/ETag and ordering |
| `POST` creating orders/payments | Never retry blindly | Requires idempotency key and server deduplication |
| Multipart file upload | Depends on body replayability | Verify checksums, resumability, and temp cleanup |
| Streaming/SSE/WebSocket | Do not retry like plain requests | Dedicated reconnect protocol and sequence/cursor |

HTTP methods do not guarantee 100% real-world safety if an application violates HTTP semantics. Inspect actual endpoint behavior and downstream state.

### 10.2. Bounding retries within a shared budget

If every downstream call has a 25-second timeout and the proxy/client allows 3 retries, total duration can blow far past business budgets—especially with exponential backoff.

Instead:

1. Set a deadline or total retry budget for the entire operation.
2. Give each attempt only the remaining time.
3. Cap attempt counts and add jittered backoff.
4. Never stack uncoordinated retries simultaneously at client, proxy, SDK, and service layers.
5. Retry only appropriate transient failures on idempotent/deduplicated endpoints.
6. Record attempt counts in traces to separate primary faults from retry amplification.

When multiple layers retry independently, one user request can fan out into dozens of backend requests—hitting hardest right when databases or dependencies are already overloaded.

### 10.3. Nginx `proxy_next_upstream`

Nginx can fail over to another upstream on configured error types under specific rules and constraints. Intentional example:

~~~nginx
location /api/ {
    proxy_next_upstream error timeout;
    proxy_next_upstream_tries 2;
    proxy_next_upstream_timeout 8s;
    proxy_pass http://inventory_tomcat;
}
~~~

This snippet illustrates the relevant directives, **not** that every `POST` with side effects can be resent after an upstream timeout. Retry eligibility also depends on whether the request was already transmitted to the upstream, body replayability, and Nginx's rules. Never enable non-idempotent retries without an explicit business idempotency contract.

### 10.4. Client disconnects must be observed

When clients time out or cancel requests, the proxy may log `499` (an Nginx internal log code), while the application thread is not automatically interrupted. Measure how much work continues after client disconnects and implement cancellation where libraries/drivers support it.

Never catch `InterruptedException` and swallow the stop signal in background work. For work that must complete regardless of client disconnect, turn it into an async job returning a job ID/status endpoint instead of holding an HTTP connection open indefinitely.

## 11. Long polling, Server-Sent Events, and WebSocket

Standard APIs return one complete response; streaming and upgraded connections follow different timeout models.

### 11.1. Long polling

Long polling holds a request open until an event arrives or an intentional timeout expires. If the app long-polls for 55 seconds while `proxy_read_timeout` is 30 seconds with no bytes sent, the proxy will time out before the app responds.

Common design:

- Set the app long-poll timeout shorter than the upstream read-idle limit.
- Have clients issue a fresh poll upon receiving a valid empty/expired response.
- Cap concurrent connections/requests and Tomcat resources.
- Avoid tying up synchronous Servlet threads for thousands of idle long-polls; use async I/O appropriately.

### 11.2. Server-Sent Events (SSE)

SSE keeps an HTTP response stream open and emits events or heartbeats. `proxy_read_timeout` tracks gaps between upstream reads; heartbeats prevent idle timeouts, yet **do not replace** total connection caps or backpressure.

In Nginx, consider `proxy_buffering off` on SSE routes so clients receive events immediately rather than waiting for buffers to fill. Disabling buffering changes memory/network dynamics and must be tested with slow clients.

Dedicated SSE example (combine with appropriate headers and routing):

~~~nginx
location /events/ {
    proxy_http_version 1.1;
    proxy_buffering off;
    proxy_read_timeout 90s;
    proxy_pass http://inventory_tomcat;
}
~~~

If the app sends heartbeats every 20–30 seconds, a 90-second read-idle leaves headroom for jitter/congestion. Tune heartbeat/read-idle intervals against real clients and LBs; never use heartbeats to circumvent a real business deadline.

### 11.3. WebSocket

WebSocket upgrades HTTP into a long-lived connection, usually with its own ping/pong and idle timeouts. Nginx must forward `Upgrade` and `Connection` headers properly for HTTP/1.1 WebSocket:

~~~nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

server {
    listen 443 ssl;
    server_name realtime.example.test;
    # ssl_certificate and ssl_certificate_key ...

    location /ws/ {
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_read_timeout 120s;
        proxy_pass http://inventory_tomcat;
    }
}
~~~

The `map` block must sit inside the `http` context, not inside `location`. This snippet assumes Nginx already configures TLS, DNS, auth, and routing. In production, test WebSocket handshakes, ping/pong, idle disconnects, network failover, and draining when nodes leave the pool.

If an LB has an idle timeout shorter than the heartbeat interval, connections will still drop even when Tomcat and Nginx allow longer periods. Give WebSockets their own timeout policy; **never blindly inherit short REST API timeouts**.

### 11.4. Large responses and slow clients

For endpoints returning large files or reports, a slow reader can tie up proxy connections and buffers for a long time. Nginx `proxy_buffering`, `proxy_buffers`, `proxy_max_temp_file_size`, and `send_timeout` govern upstream reads, temporary disk writes, and client writes—these are not equivalent to a response size cap.

To protect the system:

- Paginate results instead of returning giant JSON payloads where possible.
- Serve large downloads directly from object storage.
- Apply bandwidth/connection limits as needed.
- Monitor temp disk usage and slow-client counts.
- Never expand response buffering indefinitely just to "fix" slow downloads.

## 12. Distinguishing 400, 408, 413, 431, 499, 502, 503, and 504 errors

Each status code points to a condition at **the layer that emitted the response**, not necessarily Tomcat:

| Code or symptom | Common meaning | Where to check first |
|---|---|---|
| `400 Bad Request` | Malformed request line, headers, or syntax | Access/error logs of first receiving layer and Tomcat parser |
| `408 Request Timeout` | HTTP server did not receive the full request in time | Client header/body timeouts, slow uploads |
| `413 Content Too Large` | Body exceeded allowed limit | WAF/LB, Nginx `client_max_body_size`, framework upload limits |
| `414 URI Too Long` | URI/request target too long | Proxy URI buffers, app query generation |
| `431 Request Header Fields Too Large` | Headers exceeded server limits | Cookie/token/header limits and proxy parser |
| `499` (Nginx log) | Client closed connection before Nginx finished sending response | Client deadlines/disconnects, slow upstream |
| `502 Bad Gateway` | Proxy hit upstream communication error, invalid response, or connection reset | Nginx/HAProxy error logs, Tomcat socket/startup |
| `503 Service Unavailable` | No healthy/ready upstream capacity, or app actively shedding load | Health checks, pool exhaustion, readiness, app throttling |
| `504 Gateway Timeout` | Proxy/gateway waited on upstream past limit | Upstream read/response/connect phase, app/dependency latency |
| Connection reset / truncated body | Peer closed connection mid-stream | Proxy read/write, Tomcat keep-alive, streaming, client disconnect |

`499` is an **Nginx internal log code**, not a standard HTTP status browsers always see. Depending on whether headers were already sent, a proxy timeout may not appear as a clean `504` page; once headers and partial body are flushed, the proxy cannot retroactively change the status to `504`.

### 12.1. Why is the request missing from Tomcat's access log?

A `413` request may be rejected by Nginx right after inspecting `Content-Length` or mid-body, **never reaching Tomcat**. Checking only application access logs can make it look like the client never sent the request.

Therefore:

1. Start with request ID, timestamp, and status at the edge/proxy.
2. Check whether an upstream address, upstream status, and upstream timing appear.
3. If no upstream request occurred, investigate the blocking outer layer.
4. If forwarded upstream, correlate with Tomcat access/application logs.

A Tomcat `400` can also happen during header parsing before any Servlet runs; Servlet-filter logs may miss those requests too.

### 12.2. Reading Nginx logs on `504`

An error log entry may state something equivalent to:

~~~text
upstream timed out (110: Connection timed out)
while reading response header from upstream
~~~

This tells you the proxy was waiting for upstream response headers when the threshold expired. Ask:

- Was the request dispatched to Tomcat?
- Is the Tomcat thread blocked on DB, a lock, an outbound service, or starved of workers?
- Did the app emit response headers before the timeout?
- Was a retry sent to another backend?
- Did the same request finish inside the app after the proxy already returned `504`?

Raising `proxy_read_timeout` makes sense only if long requests are **part of the accepted contract** and every layer supports them. When latency stems from deadlocks or unbounded queries, raising timeouts only prolongs hangs and wastes connections.

### 12.3. `502` from stale keep-alive connections

When proxies pool and reuse upstream connections, a peer can close an idle socket right as the proxy attempts to reuse it. Proxies normally retry on a fresh socket under certain rules, yet `502` or resets can still occur depending on timing, retry policy, and request type.

Check:

- Keep-alive idle timeouts on both sides and connection pooling settings.
- Max requests per HTTP/1.1 connection.
- Connection draining during rollouts.
- Connection reset/closed logs from both Tomcat and proxy.
- Where the socket actually closed: proxy, LB, Tomcat, or firewall.

Do not try to set all keep-alive timeouts equal down to the millisecond expecting zero race conditions. Instead, handle stale connections/retries safely, track reset rates, and leave sensible margins.

## 13. Observability: correlating logs and timings across layers

One request can leave three different outcomes: client sees `504`, Nginx logs `504`, while the Servlet finishes with `200` too late. Without correlation IDs and per-hop timings, diagnosing root cause is guesswork.

### 13.1. Attaching a request ID at the trusted boundary

Nginx example setting a proxy-controlled ID:

~~~nginx
location / {
    proxy_set_header X-Request-ID $request_id;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_pass http://inventory_tomcat;
}
~~~

The application logs `X-Request-ID` into structured logs via MDC or equivalent. Never treat arbitrary client-supplied IDs as unique or trusted without normalization/bounding. When using W3C Trace Context, preserve `traceparent` under your tracing pipeline's trust policy; never store secrets in user-controlled trace metadata or treat it as an auth signal.

### 13.2. Nginx timing variables

Useful Nginx variables:

| Variable | Common meaning |
|---|---|
| `$request_time` | Total request processing time observed by Nginx |
| `$upstream_connect_time` | Time to establish connection to upstream |
| `$upstream_header_time` | Time until upstream response headers arrive |
| `$upstream_response_time` | Time to receive full response from upstream |
| `$upstream_status` | Status from upstream, or comma-separated list across multiple attempts |
| `$status` | Final status Nginx wrote for the request |
| `$request_length` | Received request bytes (request line, headers, body per Nginx definition) |
| `$body_bytes_sent` | Body bytes sent to client, excluding response headers |

Illustrative timing log format:

~~~nginx
log_format timing
    'id=$request_id status=$status '
    'request_time=$request_time '
    'upstream=$upstream_addr '
    'upstream_status=$upstream_status '
    'upstream_connect=$upstream_connect_time '
    'upstream_header=$upstream_header_time '
    'upstream_response=$upstream_response_time '
    'request_length=$request_length';

access_log /var/log/nginx/inventory_timing.log timing;
~~~

Place `log_format` in the valid Nginx context (`http`) and `access_log` in server/location per structure. This is not a complete production log schema. When retries hit multiple upstreams, upstream timing/status variables hold multiple separated values—never parse them assuming a single decimal number.

Never log raw request bodies, `Authorization` headers, `Cookie` headers, or queries holding secrets in the name of "full observability." Mask sensitive fields and link logs via controlled trace IDs.

### 13.3. Tomcat access logs

Tomcat's `AccessLogValve` records container-side processing times. Structural example:

~~~xml
<Valve
    className="org.apache.catalina.valves.AccessLogValve"
    directory="logs"
    prefix="inventory_access"
    suffix=".log"
    pattern="%h %t &quot;%m %U&quot; %s %D" />
~~~

In `AccessLogValve`, `%D` logs processing duration in milliseconds on the referenced Tomcat version. With Servlet async, proxy buffering, or logging at a different lifecycle stage, measured duration may differ from client-observed latency.

To correlate proxy and app logs reliably, put the shared request ID in application logs. You can extend the `AccessLogValve` pattern or filter logs by design; if logging proxy-assigned headers, verify Tomcat reads them only from trusted proxies.

### 13.4. Metrics and traces to watch

A meaningful dashboard separates:

- Client p50/p95/p99 latency by route and method.
- Proxy upstream connect/header/response times.
- Proxy and upstream 4xx/5xx counts—especially `413`, `499`, `502`, `504`.
- Request body bytes, upload rates, and rejected bytes.
- Tomcat active connections, busy threads, and `Executor` queues if used.
- JVM heap/GC, socket errors, and open file descriptors.
- JDBC pool active/waiting/timed-out counts and query latency.
- Outbound HTTP client timeouts and retry attempt counts.
- Canceled requests, orphaned work continuing after disconnect, and deadline breaches.

When p99 rises while throughput falls, inspect queues and DB contention instead of merely tweaking network timeouts. When `413` spikes after a release, inspect body size distributions and matched router/location rules.

## 14. Intentional fault-injection test suite

Design scenarios in **authorized staging**, using test accounts and synthetic data. Avoid sending giant payloads or thousands of slow connections to production to probe limits.

### 14.1. Test matrix

| Scenario | What to verify | Expected signals |
|---|---|---|
| Normal API request | Traverses all hops with matching trace ID | Success status and normal timings |
| Slow backend under deadline | Proxy waits long enough | App returns response without `504` |
| Backend exceeds app deadline | App aborts its own work | Structured error and clean resource release |
| Backend hangs past proxy read-idle | Proxy closes upstream per policy | `504` or connection close depending on timing |
| Body exceeds Nginx cap | Never hits Tomcat | `413` at proxy; no Servlet log |
| Body under Nginx cap, over app multipart cap | Tomcat/app rejects cleanly | Expected app exception/status |
| Oversized cookie/headers | Identify rejecting layer | `400`/`431` depending on parser/proxy |
| Query with excessive parameters | Parameter parsing cap | Rejected or handled per tested policy |
| Slow client upload | Client body timeout and resource budget | No unbounded sockets or temp disk |
| Client aborts mid-request | App detects/cancels where appropriate | No runaway background work |
| Backend node ejected from pool | Failover/connection draining | No duplicate side-effect actions |
| Idle SSE/WebSocket | Heartbeat/idle per design | No unintended disconnects |

### 14.2. Measuring phases with `curl`

In a test environment:

~~~bash
curl -sS \
  --connect-timeout 5 \
  --max-time 80 \
  -o /dev/null \
  -w 'http=%{http_code} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  https://inventory.example.test/api/orders
~~~

`curl`'s timing metrics reflect the **client's vantage point** and do not isolate queuing inside Tomcat or the DB; they tell you whether delay happens before connect, during TLS, before first byte, or during body transfer. Account for HTTP proxies, DNS caches, or connection reuse when interpreting results.

### 14.3. Testing upload limits

To test `413`, prepare an approved synthetic file in staging and run:

~~~bash
curl --fail-with-body \
  --max-time 90 \
  -F "file=@sample-test.bin" \
  https://inventory-staging.example.test/api/upload
~~~

Create files just below and just above configured thresholds to verify boundaries and multipart overhead. Never use real files containing PII. Test both known `Content-Length` and chunked/streaming bodies if real clients use them.

### 14.4. Testing controlled backend delays

If your app has a **staging-only** test endpoint, make it sleep for 5, 45, 55, and 70 seconds. Log the trace ID and handler start/end timestamps to see which layer cuts the request first.

Never deploy a public endpoint accepting arbitrary sleep parameters—it becomes a DoS vector. Bound allowed delays, enforce auth, and keep test-delay endpoints out of production.

### 14.5. Bounded load testing

Test with controlled ramp-up and agreed concurrency:

1. Measure baseline at normal traffic.
2. Gradually raise concurrent requests.
3. Watch p95/p99 latency, busy threads, DB pool waits, queues, and error rates.
4. Record the threshold where timeouts or drops begin.
5. Lower load and verify full recovery with no stuck backlog.

Archive load-test results alongside artifact checksums, Tomcat/Nginx versions, JVM flags, CPU/memory specs, topology, and timeout configs. Never compare two runs under differing conditions and attribute changes to a single parameter.

## 15. Case study: aligning timeouts and upload limits for Inventory API

Suppose `Inventory` is a WAR at the root Context of Tomcat 10.1, with two nodes behind Nginx and an edge load balancer. Endpoints:

- `GET /api/orders`: synchronous API targeting fast completion and a 50-second max deadline when dependencies fail.
- `POST /api/upload`: allows single files up to 20 MiB and total multipart requests up to 24 MiB.
- `GET /events`: SSE with ~25-second heartbeats.
- `/health/ready`: fast readiness probe, no heavy queries.

Assumed edge LB constraint: idle timeout can be set to 75 seconds on standard API routes. If your LB product cannot configure timeouts per route or an outer hop has a lower cap, redesign around that cap instead of assuming 75 seconds takes effect.

### 15.1. Proposed test budget

| Component | Test value | Question to verify |
|---|---|---|
| Application business deadline | 50 seconds | Does the app truly cancel/bound work? |
| JDBC query timeout | 15 seconds for standard queries | Are slow queries aborted, or do they return late? |
| Outbound HTTP call budget | Max 25 seconds inside shared deadline | Can retries exceed 50 seconds? |
| Nginx `proxy_connect_timeout` | 3 seconds | Do dead backends fail fast? |
| Nginx `proxy_read_timeout` | 65 seconds idle | Can the app return its own error before proxy timeout? |
| Edge LB idle timeout | 75 seconds (if product supports) | Are connections dropped before the app finishes? |
| Tomcat `connectionTimeout` | 20,000 ms | Are slow request headers/connections handled per policy? |
| Tomcat `keepAliveTimeout` | 15,000 ms | Does the upstream pool experience frequent resets? |
| Nginx `client_max_body_size` | ~25 MiB (`25m`) | Does a 24 MiB total multipart upload pass through? |
| Multipart `maxFileSize` | 20 MiB | Is each individual file constrained properly? |
| Multipart `maxRequestSize` | 24 MiB | Are multi-part totals and overhead constrained? |

Important note: **the 50-second deadline must actually be implemented in code**, not merely written in a design doc. If a synchronous Servlet calls JDBC with no query timeout, that line in the budget table does nothing at runtime.

### 15.2. Example Nginx config

~~~nginx
upstream inventory_tomcat {
    server 10.0.10.21:8080;
    server 10.0.10.22:8080;
    keepalive 32;
}

server {
    listen 443 ssl;
    server_name inventory.example.test;

    ssl_certificate     /etc/nginx/tls/inventory.crt;
    ssl_certificate_key /etc/nginx/tls/inventory.key;

    client_header_timeout 15s;
    client_body_timeout 30s;
    client_max_body_size 2m;

    location /api/ {
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header Connection "";

        proxy_connect_timeout 3s;
        proxy_send_timeout 30s;
        proxy_read_timeout 65s;
        proxy_pass http://inventory_tomcat;
    }

    location /api/upload {
        client_max_body_size 25m;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_request_buffering on;
        proxy_connect_timeout 3s;
        proxy_send_timeout 45s;
        proxy_read_timeout 65s;
        proxy_pass http://inventory_tomcat;
    }

    location /events {
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;
        proxy_buffering off;
        proxy_read_timeout 90s;
        proxy_pass http://inventory_tomcat;
    }
}
~~~

This sets a `2m` default body limit on API routes with a dedicated `25m` upload location. Watch **Nginx location matching rules**: when prefix and regex locations coexist, verify which block is chosen. This compact snippet lacks regex locations, rewrites, and ingress annotations; do not drop it in unchanged as a complete production config.

Also verify **edge LB/WAF** body limits. If the edge LB caps bodies at 10 MiB, a `25m` Nginx location will not let clients upload 20 MiB.

If the system serves subpaths like `/api/upload/abc`, configure matching locations/routes explicitly instead of assuming `/api/upload` matches only one exact endpoint. Test neighboring URLs to ensure limits are not accidentally loosened elsewhere.

### 15.3. Matching Tomcat configuration

~~~xml
<Connector
    address="10.0.10.21"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    keepAliveTimeout="15000"
    maxConnections="8192"
    maxThreads="200"
    maxHttpRequestHeaderSize="16384"
    maxParameterCount="1000"
    maxPostSize="2097152" />
~~~

The second node must bind its own address or use an appropriate bind strategy. Here `maxPostSize` at 2 MiB limits parameter parsing—it **does not** cap multipart uploads at 2 MiB or 25 MiB. Multipart controllers/servlets still need `@MultipartConfig` with `maxFileSize` and `maxRequestSize` as shown earlier.

Nginx may send forwarded headers, yet Tomcat should trust them only from valid proxies with `RemoteIpValve` or an equivalent secure setup. Never expose this backend Connector publicly.

### 15.4. Acceptance criteria

The change passes only when:

1. Fast `GET /api/orders` calls meet latency targets.
2. When dependencies hang, the app exits cleanly at its deadline/cancellation without leaking threads.
3. No `504` occurs before the deadline for non-streaming API requests under normal network conditions.
4. Files under 20 MiB within a 24 MiB total multipart upload succeed.
5. Files over 20 MiB or total multipart over 24 MiB are rejected cleanly.
6. Bodies exceeding 25 MiB are blocked at Nginx (unless blocked earlier by the edge).
7. SSE heartbeats and LB idle timeouts work harmoniously.
8. Client disconnects do not leave excessive orphaned work running.
9. Draining a node produces neither duplicate `POST`s nor widespread failed requests.
10. Nginx, Tomcat, and application logs share correlation IDs and accurate timings.

Do not declare victory from a single passing request. Run multiple iterations, apply controlled load, inspect p95/p99, and exercise failure cases.

## 16. Safely rolling out timeout and limit changes

Timeout changes fail silently: stale connections retain old policies, low traffic hides queueing until load rises, or only upload paths break.

A safe rollout sequence:

1. **Inventory:** snapshot all LB, Nginx/HAProxy, Tomcat, framework, DB/HTTP client configs and artifact versions.
2. **Baseline:** capture p50/p95/p99, `408`/`413`/`499`/`502`/`504` counts, busy threads, DB pool waits, and upload size distributions.
3. **API contract:** define deadlines, max sizes, and rejection behavior per endpoint group.
4. **Design:** map each constraint to the exact operation and owning layer, clarifying idle timeout vs. total deadline.
5. **Review:** check security, data integrity, retry/idempotency, and client behavior.
6. **Staging:** mirror production artifacts/topology and run both happy-path and fault matrices.
7. **Canary:** update one node/route and trace LB, proxy, and app logs by request ID.
8. **Progressive rollout:** expand traffic share as error rates and latencies stay within thresholds.
9. **Draining:** handle long requests/WebSockets per policy when rotating nodes.
10. **Rollback:** restore prior config/version immediately if errors spike, features break, or data corrupts.

### 16.1. Effective config can live in multiple places

A single parameter might come from:

- Host Nginx/HAProxy files.
- Kubernetes Ingress Controller annotations or ConfigMaps.
- Cloud LB listener/target group/route settings.
- Tomcat `server.xml`, `Executor`, Context XML, and JVM system properties.
- Application framework config and environment variables.
- HTTP client SDKs, JDBC pools, or database settings.

Never edit one file and assume everything is "in sync." With an Ingress Controller, rendered config can come from multiple layers; manual edits may get overwritten on the next deploy.

### 16.2. Restart required or reload possible?

Tomcat Connector/`Executor` edits in `server.xml` generally require an instance restart to take effect. Nginx supports config reloads, though you must still validate syntax and monitor graceful worker shutdown so long-lived connections are not abruptly severed unintentionally.

With cloud load balancers, updates can have propagation delays or rolling rollout rules depending on the provider. Do not assume existing connections pick up new timeouts instantly.

After rollout, verify:

- Running processes loaded the new config.
- **New** connections/requests observe the new thresholds as expected.
- No stale node remains running mismatched policies.
- Default/route overrides are not shadowing the change.

### 16.3. Rollback triggers

Roll back if you observe:

- Significant rise in `504` on valid requests.
- Rise in `413`/`400` for supported payloads.
- Rise in `499` caused by latency or abnormal retries.
- WebSockets/SSE dropping repeatedly.
- Abnormal growth in active threads/connections or temp disk usage.
- Non-idempotent `POST`s executing twice.
- App hitting deadlines without canceling downstream work.

Never "fix" issues by setting every limit to infinity. Restore the last known safe configuration first and preserve diagnostic evidence for root-cause analysis.

## 17. Common mistakes

**Setting 60 seconds at every layer.** Those numbers mean different things: a 60s connect timeout masks a dead backend, whereas a 60s read-idle fails to bound multi-minute streams.

**Treating Tomcat `connectionTimeout` as Servlet execution time.** It does not bound total time spent on DB or HTTP calls inside synchronous handlers.

**Raising `proxy_read_timeout` to cure every `504`.** When the backend has a deadlock or exhausted DB pool, longer waits only hold connections open longer and accelerate saturation.

**Treating `maxPostSize` as a universal JSON/multipart limit.** Separate form-parameter parsing, raw body caps, and multipart limits.

**Setting proxy body limits lower than the API contract without a dedicated route.** Valid uploads get blocked at the proxy even though the application allows them.

**Testing only one header in isolation.** Proxy and Tomcat enforce distinct per-field, request-line, and total-header limits; many small cookies combined can still breach the total.

**Ignoring slow clients and proxy buffering.** With buffering off, Tomcat absorbs slow network uploads directly; with buffering on, Nginx/temp disk absorbs them first.

**Increasing `maxThreads` before inspecting the DB pool.** Extra threads may simply pile onto internal queues, increasing latency and memory pressure.

**Retrying all timeout errors, including side-effecting `POST`s.** The backend may have committed even though the proxy/client lost the response. Require idempotency and deduplication.

**Blaming the client whenever `499` appears.** `499` often happens because the client gave up on a slow backend; investigate end-to-end.

**Applying REST API timeouts to SSE/WebSocket.** Long-lived connections need dedicated heartbeat, idle, and draining policies.

**Reading only application logs.** Requests rejected by WAF/edge/Nginx never appear in Tomcat.

**Confusing request deadlines with LB idle timeouts.** Silence over a short window does not equal exceeding a total business deadline.

**Stacking uncoordinated retries across layers.** One request can multiply into numerous attempts across SDKs, service mesh, proxy, and app.

## 18. Pre-production checklist

### 18.1. Architecture and time budgets

- [ ] Mapped the full Client → Edge/LB → Reverse proxy → Tomcat → framework → dependency chain.
- [ ] Identified where TLS terminates and how scheme/`Host` propagate safely.
- [ ] Categorized endpoints: synchronous APIs, uploads, streaming/SSE, WebSockets, batch/reports.
- [ ] Documented latency SLOs and business deadlines per group.
- [ ] Every timeout specifies units, owner, start phase, and expiration behavior.
- [ ] Connect, idle/read, keep-alive, and total request deadlines are clearly separated.
- [ ] Application deadlines implement real cancellation/cleanup, not just paper docs.
- [ ] Retry policy defines total budget, attempt caps, and idempotency rules.

### 18.2. Proxy, LB, and Tomcat

- [ ] Edge/LB timeouts verified for exact product tier, listener, and route.
- [ ] Nginx/HAProxy timeouts matched by semantics, not copied blindly.
- [ ] Proxy buffering chosen intentionally per request type.
- [ ] Tomcat `connectionTimeout`/`keepAliveTimeout`/`asyncTimeout` scopes clearly understood.
- [ ] `maxConnections`, `maxThreads`, `Executor`, `acceptCount`, and DB pools capacity-tested together.
- [ ] SSE/WebSocket/long-polling timeouts tested separately.
- [ ] Connection draining and rollouts do not trigger duplicate side effects.

### 18.3. Request limits and security

- [ ] Edge and proxy do not block payloads allowed by the API contract unintentionally.
- [ ] Body limits, header limits, request-line limits, and query/form counts kept distinct.
- [ ] `maxPostSize` is not misused as a global body limit.
- [ ] Multipart `maxFileSize`, `maxRequestSize`, and temp disk quotas sized realistically.
- [ ] JSON depth/item counts and resource ownership validated inside the application.
- [ ] Limits never opened to infinity without load testing.
- [ ] Forwarded headers and request IDs trusted only within the trust boundary.
- [ ] Logs contain no credentials, tokens, PII, or raw bodies.

### 18.4. Testing and operations

- [ ] Tested normal requests and slow requests straddling deadline boundaries.
- [ ] Tested `413`, `400`/`431`, client disconnects, `502`/`504`, and streamed uploads.
- [ ] Tested side-effecting HTTP methods under failover and retries.
- [ ] Correlation IDs tie edge, proxy, Tomcat, and application logs together.
- [ ] Dashboards track proxy timings, status codes, Tomcat threads/connections, DB pools, and retries.
- [ ] Tested canary/rollout across multiple nodes rather than one local request.
- [ ] Rollback config and post-restart/reload verification steps documented and tested.

## 19. Official references

- [Apache Tomcat 10.1 - HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): `connectionTimeout`, `keepAliveTimeout`, `maxConnections`, `maxThreads`, `maxHttpRequestHeaderSize`, `maxPostSize`, `maxParameterCount`, and upload timeouts.
- [Apache Tomcat 10.1 - Executor](https://tomcat.apache.org/tomcat-10.1-doc/config/executor.html): shared thread pools and concurrency.
- [Apache Tomcat 10.1 - Access Log Valve](https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html): processing durations and per-request logging.
- [Nginx - ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_connect_timeout`, `proxy_read_timeout`, buffering, and upstream retries.
- [Nginx - ngx_http_core_module](https://nginx.org/en/docs/http/ngx_http_core_module.html): `client_max_body_size`, `client_header_timeout`, `client_body_timeout`, `keepalive_timeout`, and header buffers.
- [Nginx - ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): upstream peers and keepalive.
- [Nginx - ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html): `log_format` and `access_log`.
- [HAProxy Official Documentation](https://docs.haproxy.org/): `timeout connect/client/server/http-request`, queue, tunnel, and health checks (pick the manual matching your version).
- [Jakarta Servlet 6.0 Specification](https://jakarta.ee/specifications/servlet/6.0/): `AsyncContext`, `MultipartConfig`, request processing.
- [RFC 9110 - HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): status codes, request methods, and HTTP principles.
- [RFC 6585 - Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `431 Request Header Fields Too Large`.

Examples reference Tomcat 10.1, Nginx, and HAProxy, not one universal template. Defaults, option semantics, and error behavior can vary by version/protocol, load-balancer vendor, and topology. Before modifying production, check documentation for **the exact versions in operation** and measure real timings at each hop.

**Conclusion:** Synchronizing timeouts and request limits across client, LB, proxy, Tomcat, and dependencies is not setting equal numbers everywhere. You must design **explicit business deadlines**, distinguish connect/idle/keep-alive/queue timeouts, enforce header/body/form/multipart caps at the right layers, constrain retries around idempotency, and trace request IDs end-to-end. A change succeeds only when it honors the API contract, reduces unexpected timeouts under load, and is proven via logs/metrics, smoke tests, canary rollouts, and rollback readiness.
