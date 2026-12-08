# Request Correlation IDs Across Proxy, Tomcat, and Application

In a Java web system running on Apache Tomcat, an HTTP request may traverse a CDN, load balancer, reverse proxy, Tomcat Connector, Servlet Filter, controller, service, and then a database or internal API. When a user encounters a `502`, `500`, or slow transaction, each layer typically writes **its own log** with different timestamps, hostnames, and formats. Without a shared identifier, piecing log lines back into the story of a single request is very difficult, especially under concurrent traffic and high volume.

**A request correlation ID (`requestId`)** solves this: a collision-resistant ID is generated at a trusted boundary, forwarded across appropriate hops, recorded in proxy access logs, Tomcat access logs, and application logs, and optionally returned to the client so users can supply it when reporting errors. When tracing across multiple microservices is required, systems can add **distributed tracing** via W3C Trace Context and OpenTelemetry.

The goal of this lesson is to build a traceable logging path from client to Tomcat and application code, control header-spoofing risks, understand the limits of MDC/`ThreadLocal` in asynchronous processing, and establish production-grade diagnostic and verification procedures.

## 1. Why Are Timestamps, IPs, and URLs Not Enough?

Suppose three users invoke `POST /orders/checkout` at nearly the same instant:

~~~text
10:00:00.125  proxy-1  POST /orders/checkout -> tomcat-a
10:00:00.126  proxy-1  POST /orders/checkout -> tomcat-b
10:00:00.130  tomcat-a  SQL timeout
10:00:00.133  tomcat-b  payment succeeded
10:00:00.140  proxy-1  upstream response 500
~~~

Without a shared ID, we cannot be sure whether node A's SQL error line belongs to the request that returned `500`. Timestamps can drift due to clocks, network buffering, or log flushing. Client IP is not a request identifier either: one user can send parallel requests, and many users can share an IP via NAT, VPNs, or proxies.

A well-correlated log chain looks like:

~~~text
edge     rid=6eae7e4bf8314cb7b87ba9dc96036f55  POST /orders/checkout  upstream=tomcat-a
tomcat   rid=6eae7e4bf8314cb7b87ba9dc96036f55  POST /orders/checkout  500
app      rid=6eae7e4bf8314cb7b87ba9dc96036f55  checkout started
app      rid=6eae7e4bf8314cb7b87ba9dc96036f55  database query failed
edge     rid=6eae7e4bf8314cb7b87ba9dc96036f55  status=500 request_time=0.242
~~~

The ID value above is illustrative only. It is **not** an authentication credential, session ID, or authorization token to read logs. It is a lookup key linking related events.

### 1.1. Operational Benefits

- Join logs from load balancers, Nginx/HAProxy, Tomcat, and applications using a single key.
- Distinguish thousands of requests hitting the same endpoint within the same second.
- Determine whether the proxy failed before Tomcat or the application processed and returned an error.
- Tie a request to its backend/node, build version, deployment, processing duration, and retries.
- Link user support tickets directly to logs/traces for investigation.
- Reduce the need to collect cookies, IP addresses, or personal data just to identify requests.

A correlation ID alone does not prove every causal link. When a single request triggers multiple SQL statements, async tasks, and HTTP calls, you also need spans, operation IDs, timings, and statuses to determine order and causality.

## 2. Distinguishing Request ID, Trace ID, Span ID, and Session ID

| Identifier | Primary Scope | When Does It Change? | Used for Auth? |
|---|---|---|---|
| **Request ID / Correlation ID** | One request from the edge or one defined unit of work | Usually generated per external HTTP request; hops keep the same value | No |
| **Trace ID** | One distributed trace spanning multiple related operations | Preserved across all spans in one trace | No |
| **Span ID** | One individual operation/span within a trace | Changes per span | No |
| **HttpSession / JSESSIONID** | A browser's session with a Context | Persists across requests; rotates on login/session renewal | Session credential; must be protected |
| **Business transaction ID** | Order, payment, or business workflow | Follows domain rules; may be long-lived | Not by default; requires authorization on lookup |
| **Connection ID** | One TCP/HTTP connection or WebSocket | A single connection can carry many requests | No |

**A request ID is not `JSESSIONID`.** Exposed session cookies allow session hijacking; never copy a session cookie into `requestId` for convenient grepping. Conversely, a request ID can safely be returned to users as a support reference code, provided it is not used as a secret or unguarded lookup key to sensitive data.

### 2.1. When to Use a Trace ID Instead of a Request ID?

With a single Tomcat webapp behind one Nginx, `X-Request-ID` is usually enough to tie together the three log layers. If the webapp calls `inventory-service`, `payment-service`, and a message queue, **distributed tracing** clarifies fan-out, call order, and per-span timings. You can log **both request ID and trace ID**:

~~~json
{
  "time": "2026-11-28T03:10:30Z",
  "level": "ERROR",
  "service": "orders",
  "requestId": "6eae7e4bf8314cb7b87ba9dc96036f55",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "spanId": "00f067aa0ba902b7",
  "message": "Failed to reserve inventory"
}
~~~

Both IDs may be generated by different mechanisms. Do not arbitrarily set `X-Request-ID` equal to the trace ID and claim they are equivalent across every tool; agree on the system contract first.

## 3. Three-Tier Correlation ID Architecture

Suppose a browser visits `https://app.example.test/orders/checkout`, Nginx terminates TLS, and forwards the request to Tomcat:

~~~mermaid
flowchart LR
    C[Browser] -->|HTTPS request| E[Nginx Edge]
    E -->|X-Request-ID: rid-1| T[Tomcat Connector]
    T --> V[AccessLogValve]
    T --> F[Servlet Filter]
    F --> A[Service / DAO]
    A --> D[(Database)]
    E --> EL[Proxy access log]
    V --> TL[Tomcat access log]
    A --> AL[Application log + MDC]
    EL --> Q[(Log search / SIEM)]
    TL --> Q
    AL --> Q
~~~

In this model:

1. **Nginx edge** generates a fresh ID for Internet requests and records it in its access log.
2. Nginx sets `X-Request-ID` when calling the backend, ignoring any client-supplied ID.
3. **Tomcat `AccessLogValve`** logs the proxy-supplied header alongside HTTP metadata.
4. **Servlet Filter** reads the sanitized ID, stores it in a request attribute and logging context (MDC).
5. Controllers/services emit application logs carrying the same ID; when calling internal services, forward the correlation context per policy.
6. Nginx can return the ID in a response header so users can quote it on errors, even when execution never reaches the Filter.

### 3.1. Contract Between Layers

| Layer | Creates, Forwards, or Uses ID? | Responsibility |
|---|---|---|
| Public ingress / trusted edge | **Creates/sanitizes** ID | Enforces length, charset, and origin; logs; forwards |
| Internal proxy | **Forwards** ID received from trusted peer | Never blindly trusts Internet client IDs; logs hop/backend |
| Tomcat Connector/Valve | **Records** header into access log | Captures early requests and final status/duration |
| Servlet Filter | **Extracts and binds** ID to request + MDC | Validates/falls back, optionally sets response header |
| Application service | **Logs and propagates** ID | Includes in structured logs and internal downstream calls |
| Log collector/observability | **Indexes/queries** | Ensures field mapping, retention, and access control |

Do not let every layer generate an unrelated ID. If a layer must issue its own ID due to crossing a trust boundary, record the **parent/upstream correlation ID** in a separate metadata field (after validation) rather than overwriting and erasing the link.

## 4. Deciding Who Creates Request IDs and Who Is Trusted

### 4.1. The Edge Should Own IDs for External Requests

An HTTP client can inject its own header:

~~~http
GET /orders/checkout HTTP/1.1
Host: app.example.test
X-Request-ID: admin-login-success
~~~

`X-Request-ID` has no built-in authentication. If an app reads and trusts the raw header blindly, attackers can forge IDs matching other requests, inject confusing strings, or disrupt analytics pipelines.

A sound policy:

- At the **first public entry point**, generate a fresh ID using a low-collision random source or the reverse proxy's sanitized ID generator.
- Overwrite any `X-Request-ID` sent by Internet clients, unless your organization has a dedicated mechanism to authenticate, isolate, and handle client-supplied IDs.
- Allow only approved proxies/LBs to reach Tomcat's internal port.
- Downstream proxies preserve IDs sent by trusted upstreams and reject arbitrary headers from bypass paths.
- For internal work starting from schedulers/queues, generate the ID at the job boundary and propagate it through processing steps.

Format checks like length and character set prevent log injection, yet **do not prove a trusted origin**. A 32-character hex header can still be forged by an attacker if infrastructure skips network trust boundaries.

### 4.2. Choosing a Simple, Low-Collision Format

Common formats:

- UUID version 4, e.g. `84a17ba9-4eaa-434e-a089-c94f7af2607a`.
- 32 hex characters generated from 16 random bytes, such as Nginx's `$request_id` variable.
- Internal IDs with a clear prefix and strong randomness.

Never use millisecond timestamps, client IPs, thread IDs, or local counters as cluster-wide correlation IDs without uniqueness guarantees. For log search, a short ASCII-only ID without newlines, quotes, or control characters and with bounded length prevents parser and cardinality issues.

### 4.3. Multiple Edges or a CDN in Front of Nginx

If a CDN/ingress sits ahead of Nginx, ID ownership should be settled at the **first trusted boundary**. For instance, if the CDN issues an ID authenticated over a private link and Nginx wants to preserve it, specify the header, trusted peer allowlist, validation step, and fallback when missing/invalid. If Nginx cannot authenticate the upstream, it should mint its own ID and optionally log the CDN ID in a secondary field if safe.

Never treat a client's `$http_x_request_id` as the primary ID merely because it passed through a proxy. That carries the same risk as blindly trusting `X-Forwarded-For` or `X-Forwarded-Host`.

## 5. Configuring Nginx to Generate and Log Request IDs

Suppose Nginx is the **sole public edge** in front of Tomcat. The snippet below illustrates configuration inside an `http` context, including a JSON `log_format` and a simple `server` block.

~~~nginx
http {
    log_format correlated escape=json
        '{"time":"$time_iso8601",'
        '"requestId":"$request_id",'
        '"method":"$request_method",'
        '"path":"$uri",'
        '"status":$status,'
        '"upstreamAddr":"$upstream_addr",'
        '"upstreamStatus":"$upstream_status",'
        '"requestTime":"$request_time",'
        '"upstreamTime":"$upstream_response_time"}';

    access_log /var/log/nginx/access_correlated.log correlated;

    server {
        listen 443 ssl;
        server_name app.example.test;

        ssl_certificate     /etc/nginx/tls/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/private.key;

        location / {
            proxy_pass http://127.0.0.1:8080;
            proxy_http_version 1.1;

            proxy_set_header Host              $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Forwarded-For   $remote_addr;

            # Edge generates the ID; never accept client-sent header.
            proxy_set_header X-Request-ID $request_id;

            # Only one layer owns the response header sent to clients.
            proxy_hide_header X-Request-ID;
            add_header X-Request-ID $request_id always;
        }
    }
}
~~~

**Note:** this is a teaching example, not a complete production Nginx configuration. If the file is included inside Nginx's `http` context, do not wrap another nested `http { ... }` block. Add policies for unknown hostnames, HTTP→HTTPS redirects, timeouts, WebSocket/streaming, limits, TLS hardening, backup logging, and security headers. Ensure Tomcat accepts backend traffic only from trusted sources.

### 5.1. Meaning of Variables and Directives

| Component | Role | What to Verify |
|---|---|---|
| `$request_id` | ID generated by Nginx for its request | Supported by your Nginx version/build; format and generation |
| `proxy_set_header X-Request-ID $request_id` | Passes standardized ID to Tomcat | Overwrites any client-supplied header |
| `log_format ... escape=json` | Writes records containing `requestId` for collectors | Verify parser, JSON escaping, and untrusted chars |
| `$upstream_addr` | Which backend was selected | May list multiple addresses on proxy retries |
| `$upstream_status` | Upstream status codes | May list multiple values across retries |
| `$request_time` | Processing duration seen by Nginx | Not equivalent to Java code execution time |
| `proxy_hide_header` | Hides duplicate response header emitted by backend | Prevents clients receiving multiple `X-Request-ID` headers |
| `add_header ... always` | Emits request ID on responses, including many 4xx/5xx | Test actual locations and error handlers |

When Nginx is the outermost edge, overwriting inbound IDs is essential. When Nginx sits **behind** a trusted ingress responsible for generating request IDs, reverse the contract: keep the ingress-verified ID and generate a fallback ID only when missing. Never copy the example above verbatim into a multi-tier setup expecting the whole system to keep one ID.

### 5.2. Avoid Logging Query Strings and Sensitive Data

Nginx's `$request_uri` variable includes the query string. Poorly designed URLs can carry tokens, password reset codes, emails, or personal data. The log example above uses `$uri` (Nginx's normalized path) and intentionally avoids `$args`, `Cookie`, and `Authorization`.

This does not guarantee paths are always harmless: URL paths themselves sometimes contain sensitive identifiers. Design routes and log policies to keep only fields required for investigation. Avoid logging raw request bodies, tokens, `Set-Cookie`, and passwords. For WAF/security incidents, detailed payload capture requires strict access and retention policies.

### 5.3. When the Proxy Fails Before Tomcat Receives the Request

If Nginx cannot reach the backend, the client may get `502 Bad Gateway` with **no application log**. Because Nginx generates the ID at the edge, the proxy log still records `requestId` and status `502`; operators use that ID to confirm the failure occurred at proxy/upstream connectivity rather than hunting for nonexistent controller logs.

If Nginx serves error pages via a separate `location`, verify `X-Request-ID` is still emitted as expected. Header emission depends on Nginx block scope/inheritance across locations, not just the primary route snippet.

## 6. Tomcat `AccessLogValve` Recording the Same ID

Tomcat provides `org.apache.catalina.valves.AccessLogValve` for container access logs. When Nginx forwards `X-Request-ID`, use a pattern reading that request header:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access"
       suffix=".log"
       requestAttributesEnabled="true"
       pattern="%a %t &quot;%m %U %H&quot; %s %b %D rid=%{X-Request-ID}i" />
~~~

Place this inside the appropriate Host/Context in Tomcat configuration per desired log scope. Notable tokens:

| Pattern | Typical Meaning |
|---|---|
| `%a` | Remote address; consider `RemoteIpValve` when behind a proxy |
| `%t` | Request timestamp |
| `%m` | HTTP method |
| `%U` | Requested URL path, excluding query string |
| `%H` | HTTP protocol |
| `%s` | HTTP status code |
| `%b` | Response size per `AccessLogValve` rules |
| `%D` | Request processing duration (microseconds in Tomcat 10.1/11; milliseconds in Tomcat 9 — check version) |
| `%{X-Request-ID}i` | Value of the `X-Request-ID` request header |

An example line:

~~~text
10.0.0.10 [28/Nov/2026:10:10:30 +0700] "POST /orders/checkout HTTP/1.1" 500 412 242 rid=6eae7e4bf8314cb7b87ba9dc96036f55
~~~

In real logs, `%a` shows the reverse proxy IP unless `RemoteIpValve` is configured. With `RemoteIpValve`, `requestAttributesEnabled="true"` lets `AccessLogValve` read the updated request attributes; verify output against your exact Tomcat version and Valve ordering in the pipeline.

### 6.1. Requests Reaching Tomcat Without Running the Filter

Requests that fail to map to an app, trigger container error handling, or get rejected by an Authenticator may **never enter business Servlet Filters**. `AccessLogValve` still captures them at the container pipeline level; `%{X-Request-ID}i` identifies the request even when the app logs nothing.

This is why IDs should originate at the **edge** and be logged by **Tomcat** access logs, rather than being generated only inside a controller after authentication succeeds.

### 6.2. When Does the Access Log Appear?

`AccessLogValve` writes records when the request finishes. For Servlet async, SSE, or open WebSocket connections, completion/logging occurs later than the handshake or request start. Do not see `onOpen` in app logs and conclude a missing access log means the request never reached the container.

For active long-lived connections, supplement with connection/session metrics, start/end markers, and tracing; HTTP access logs do not replace WebSocket lifecycle logs or SSE metrics.

### 6.3. Do Not Confuse `AccessLogValve` with JULI

Tomcat has distinct log sources:

- **Access log:** per-HTTP-request status, URI, duration, upstream ID per pattern.
- **Container/internal log (JULI):** startup, deployment, Connector, classloader, session, internal exceptions.
- **Application log:** business processing emitted by Servlets/services/frameworks.
- **Proxy log:** ingress, TLS, upstream status/latency, backend selection, and retries.

A correlation ID logged by `AccessLogValve` **does not automatically appear** in every Tomcat JULI internal log line. Likewise, configuring SLF4J MDC in an application does not alter container JULI logs. To link container exceptions, include request metadata, trace context, or available fields supported by your logging pipeline.

## 7. Servlet Filter Binding the ID to Request and MDC

The application can read the request ID in an early Filter and place it into SLF4J's **Mapped Diagnostic Context (MDC)** so log statements on the same thread include the ID automatically.

Java example using **Jakarta Servlet** (Tomcat 10+) and SLF4J:

~~~java
package com.example.orders.logging;

import jakarta.servlet.DispatcherType;
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.annotation.WebFilter;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.MDC;

import java.io.IOException;
import java.util.UUID;
import java.util.regex.Pattern;

@WebFilter(
    urlPatterns = "/*",
    dispatcherTypes = {
        DispatcherType.REQUEST,
        DispatcherType.ASYNC,
        DispatcherType.ERROR
    },
    asyncSupported = true
)
public final class CorrelationIdFilter implements Filter {

    public static final String HEADER = "X-Request-ID";
    public static final String ATTRIBUTE =
        CorrelationIdFilter.class.getName() + ".requestId";

    // Supports Nginx request_id (hex) or hyphenated UUIDv4.
    private static final Pattern SAFE_ID =
        Pattern.compile("[A-Za-z0-9_-]{16,80}");

    @Override
    public void doFilter(ServletRequest rawRequest,
                         ServletResponse rawResponse,
                         FilterChain chain)
            throws IOException, ServletException {

        HttpServletRequest request = (HttpServletRequest) rawRequest;
        HttpServletResponse response = (HttpServletResponse) rawResponse;

        String requestId = (String) request.getAttribute(ATTRIBUTE);
        if (requestId == null) {
            String forwarded = request.getHeader(HEADER);
            requestId = forwarded != null
                    && SAFE_ID.matcher(forwarded).matches()
                ? forwarded
                : UUID.randomUUID().toString();

            request.setAttribute(ATTRIBUTE, requestId);
        }

        if (!response.isCommitted()) {
            response.setHeader(HEADER, requestId);
        }

        // MDC is bound to the current thread; must be cleared when leaving Filter.
        try (MDC.MDCCloseable ignored =
                 MDC.putCloseable("requestId", requestId)) {
            chain.doFilter(request, response);
        }
    }
}
~~~

This snippet illustrates an **assumed contract**: Tomcat is not exposed directly, a trusted proxy overwrote `X-Request-ID`, and it sent a valid format. It validates length/charset and creates a fallback UUID, yet regex **cannot verify who sent the header**. If clients can reach the backend directly, an attacker can send a matching string to spoof an ID. Enforce the network trust boundary, not just regex.

Key points:

1. `DispatcherType.REQUEST` covers normal requests; `ASYNC` and `ERROR` reattach context during those dispatches when the Filter runs.
2. Storing the ID as a request attribute preserves it across dispatches on the same request without relying on MDC staying on one worker thread.
3. `MDC.putCloseable` sets the ID on the current thread and removes it upon exiting the `try` block.
4. `response.setHeader` sets **one** value; in the Nginx setup using `proxy_hide_header`/`add_header`, the edge owns the response header visible to clients.
5. SLF4J API/backend must be included in the WAR's dependencies; Tomcat does not ship Logback to all apps.

For Tomcat 9, Servlet API imports use `javax.servlet.*` instead of `jakarta.servlet.*`. `org.slf4j.MDC` belongs to SLF4J and does not change package names under Jakarta.

### 7.1. Filter Ordering and Security

To include the ID in all application logs, the correlation Filter must execute early in the webapp's pipeline. Filter registration order determines which logs get the ID; when mixing annotations, descriptors, and security Filter chains, check actual registration order. **Container Authenticator** steps can run before Servlet Filters, making the ID in container access logs especially valuable.

Never use a request ID to authenticate users, bypass CSRF/authorization, or decide whether a client may read a log record. A valid ID is strictly a search key; log access must remain governed by the observability system's RBAC.

## 8. Writing Application Logs Containing MDC

Suppose a service uses SLF4J:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class CheckoutService {
    private static final Logger log =
        LoggerFactory.getLogger(CheckoutService.class);

    public void checkout(String orderRef) {
        log.info("checkout.started orderRef={}", orderRef);

        try {
            reserveInventory(orderRef);
            log.info("checkout.inventory_reserved orderRef={}", orderRef);
        } catch (RuntimeException ex) {
            log.error("checkout.failed orderRef={}", orderRef, ex);
            throw ex;
        }
    }

    private void reserveInventory(String orderRef) {
        // Business / DB execution, condensed illustration.
    }
}
~~~

If the application uses Logback, an appender pattern can insert MDC:

~~~xml
<configuration>
    <appender name="CONSOLE"
              class="ch.qos.logback.core.ConsoleAppender">
        <encoder>
            <pattern>
                %d{ISO8601} %-5level [%thread] rid=%X{requestId:-missing} %logger{30} - %msg%n
            </pattern>
        </encoder>
    </appender>

    <root level="INFO">
        <appender-ref ref="CONSOLE" />
    </root>
</configuration>
~~~

In containerized environments, writing to stdout/stderr for an agent/collector to ingest is usually simpler than managing scattered files. If the app uses Log4j 2 or `java.util.logging`, configure the corresponding logging context; **SLF4J's MDC API does not automatically cause other backends/loggers to print the same field**.

Example output line:

~~~text
2026-11-28 10:10:30 INFO [http-nio-8080-exec-7] rid=6eae7e4bf8314cb7b87ba9dc96036f55 CheckoutService - checkout.started orderRef=ord-428
~~~

Distinguish `orderRef` from `requestId`: an order may be accessed by many requests, whereas a request ID describes one execution. Never log card numbers, payment tokens, passwords, cookies, or full sensitive payloads just because having an ID makes them "easy to find."

## 9. Asynchronous Processing: MDC Does Not Auto-Propagate Across Threads

MDC usually relies on a context bound to the **current thread**. In Tomcat, an HTTP request may be processed via Servlet async, `CompletableFuture`, executors, scheduled tasks, or HTTP/JDBC library callbacks. When work continues on another thread, the Filter's MDC value **does not automatically follow**.

Example:

~~~text
Tomcat worker A:
  Filter sets rid=R1
  Service submits async task
  Filter exits, A's MDC is cleared

Executor worker B:
  Runs async task
  MDC may be empty, or hold stale data if cleanup failed
~~~

### 9.1. Passing the Request ID as Explicit Data

At task submission time, **capture the immutable value**—do not hold onto the entire `HttpServletRequest`:

~~~java
String requestId =
    (String) request.getAttribute(CorrelationIdFilter.ATTRIBUTE);

managedExecutor.execute(() -> {
    try (MDC.MDCCloseable ignored =
             MDC.putCloseable("requestId", requestId)) {
        log.info("async.inventory_check_started");
        performInventoryCheck();
    }
});
~~~

Here `managedExecutor` represents an executor whose lifecycle, queue, and resource limits are managed by the app/container. Never spawn an unbounded thread per request. Each callback must set and clear context in a `finally` or `try-with-resources` block to prevent **MDC contamination**, where request B is logged with request A's ID when worker threads are reused.

### 9.2. Using `AsyncContext` and Error Dispatches

In Servlet async:

- Execution may leave the initial thread before the HTTP response finishes.
- A Filter registered on `DispatcherType.ASYNC` runs only on matching async dispatches, not automatically around every executor callback.
- `AsyncListener` observes complete/timeout/error lifecycle events, but does not replace propagating MDC to worker threads.
- On async timeout or error after response commit, the Filter cannot reliably add response headers at the last moment; the edge should still maintain its own request ID and log.
- Never store mutable logging contexts or credentials in `ThreadLocal`s across requests without cleanup.

Applications can use OpenTelemetry instrumentation or framework context propagation for complex cases. Check all apps using Servlet async, reactive pipelines, and post-response callbacks.

### 9.3. WebSocket and SSE

WebSockets start with an HTTP handshake and can receive an edge request ID. However, a single WebSocket connection typically exchanges **many messages** over its lifetime; do not treat the handshake request ID as the unique ID for all business messages hours later.

Distinguish:

- **Handshake request ID:** links the access log at connection setup.
- **Connection ID:** random identifier for socket lifetime, not a credential.
- **Message/operation ID:** tied to each message or action, usable for deduplication/retries.
- **Trace ID/span ID:** when tracing message handlers or downstream calls.

With SSE and long polling, requests can last long or reconnect repeatedly; client reconnects generate **new request IDs** while the same subscription/business correlation ID may persist. Avoid confusing one connection with one user session or one business operation.

## 10. Propagating Correlation IDs to Downstream Services

When a Tomcat app calls another service over HTTP, include the request ID on outgoing requests **if the target service belongs to the defined trust domain**:

~~~java
import java.net.URI;
import java.net.http.HttpRequest;

String requestId =
    (String) request.getAttribute(CorrelationIdFilter.ATTRIBUTE);

HttpRequest downstreamRequest = HttpRequest.newBuilder()
    .uri(URI.create("https://inventory.internal.example/items/check"))
    .header("X-Request-ID", requestId)
    .GET()
    .build();
~~~

This snippet only builds the request; sending, timeouts, response handling, and downstream authentication must be designed properly. Never send internal correlation IDs to arbitrary third parties if doing so could correlate user activity beyond approved purposes.

### 10.1. One Inbound Request Can Trigger Multiple Downstream Calls

~~~mermaid
flowchart TD
    E[Edge request rid=R1] --> A[Orders / Tomcat]
    A --> B[Inventory API rid=R1]
    A --> C[Payment API rid=R1]
    A --> D[Shipping API rid=R1]
    B --> L[(Logs)]
    C --> L
    D --> L
    A --> L
~~~

Here, all three services log `rid=R1`, though completion order may differ from invocation order. When downstream calls involve retries or fan-out, add fields:

| Field | Purpose |
|---|---|
| `requestId` | Links the original request to operations in the same unit of work |
| `service` and `instance` | Identifies where the log originated |
| `operation` | Distinguishes inventory check, payment, shipping |
| `attempt` | Distinguishes initial call from retries |
| `traceId`/`spanId` | Links parent–child relationships via distributed tracing |
| `eventId`/`businessId` | Distinguishes messages or business actions that may be reprocessed |

A request ID **does not inherently establish causal order**: a log arriving earlier at the collector can belong to a span that started later due to network delay, buffering, or clock skew.

### 10.2. New Requests, Retries, and Redirects

- Browser sends two separate HTTP requests to the same URL → edge usually generates **two distinct request IDs**.
- Proxy retries the same inbound request on backend A then B → upstream attempts usually carry **the same edge request ID**; logs should include `upstream_addr`/attempt.
- Application retries an internal HTTP call → can keep the original ID to link them and log `attempt=2` on the retry.
- Browser follows `302`/`307` and issues a new request → usually receives a new edge ID; linking across redirects requires additional trace/business flow context.
- Request enqueued onto a message queue → pass metadata via a defined, bounded envelope without accidentally embedding credentials or raw HTTP headers.

Never mint a brand-new correlation ID on every log statement; doing so defeats the purpose of correlation.

## 11. W3C Trace Context and OpenTelemetry

When distributed tracing is active, the `traceparent` header standardizes span propagation over HTTP. General format of W3C Trace Context:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

It consists of version, **16-byte trace ID** (32 hex chars), **8-byte parent span ID** (16 hex chars), and trace flags. `tracestate` can carry vendor-specific tracing metadata per spec. Systems may also use W3C Baggage to pass approved context.

| Header/Field | Role | Should Not Be Used As |
|---|---|---|
| `X-Request-ID` | Request/log correlation ID per internal contract | Session token or auth proof |
| `traceparent` | Standard trace/span context propagation across services | Business payload, credential |
| `tracestate` | Standardized vendor-specific tracing info | Uncontrolled arbitrary data carrier |
| `baggage` | Approved key/value context across hops | Channel for PII, tokens, or secrets |
| `traceId` in logs | Find logs belonging to the same distributed trace | Proof that all spans in the trace were collected |

OpenTelemetry can automatically create root/span contexts, propagate `traceparent`, and enrich logs with trace/span IDs depending on SDK/agent and logging integration. There is no need to write a custom `traceparent` parser in every Servlet if standard instrumentation is already in place.

### 11.1. Trust Boundaries Also Apply to Tracing

External HTTP clients can also send `traceparent` or `baggage`. Whether to honor remote parents, start new root traces, sample, and accept baggage must be an **explicit edge/tracer policy**. Never let external clients force arbitrary trace IDs to pollute logs or inject uncontrolled baggage values into logs/metrics.

For log correlation, you can keep `requestId` separately and also log `traceId` when tracing is active; no need to force every ID to be a copy of another header.

### 11.2. Sampling Does Not Mean All Logs Disappear

Distributed tracing may be **sampled**, so not every request stores a complete set of spans. Still, edge access logs and application error logs can record request IDs per policy. When investigating an incident lacking a trace, the request ID lets you retrieve logs within retention.

Never assume a non-empty `traceId` guarantees the trace exists in the backend: the SDK may not have exported it, it may have been sampled out, the collector may have failed, or trace retention may have expired.

## 12. Structuring Logs for Efficient Search

Propagating the ID is step one; you must also ensure **log collectors parse the same field consistently**. Illustrative JSON record:

~~~json
{
  "@timestamp": "2026-11-28T03:10:30.242Z",
  "service.name": "orders",
  "service.instance.id": "tomcat-a",
  "deployment.version": "build-2026-11-28-a",
  "environment": "production",
  "requestId": "6eae7e4bf8314cb7b87ba9dc96036f55",
  "method": "POST",
  "route": "/orders/checkout",
  "status": 500,
  "durationMs": 242,
  "level": "ERROR",
  "event": "checkout.failed",
  "message": "Database operation exceeded timeout"
}
~~~

Principles:

- Standardize the field name `requestId`, or maintain explicit mappings between `request_id`/`requestId`/`rid` per source.
- Attach `service`, `instance`, `environment`, and `deployment.version` to identify which release handled the request.
- Use standard timestamps with explicit timezones, preferring UTC for cross-source queries; sync clocks via trusted OS timekeeping.
- Record elapsed duration directly rather than subtracting two timestamps from unsynchronized machines.
- Structured logging avoids fragile regex parsing over free-form text.
- Never turn `requestId` into a **metric label**: one ID per request creates unbounded cardinality.
- Consider traffic-based access log sampling while preserving error coverage and documenting visibility gaps.
- Access logs may be buffered/delayed before reaching collectors; search across IDs with ingestion lag in mind.

### 12.1. Do Not Reconstruct Order Solely by Timestamp Arrival

A single request through Nginx/Servlet/DB can appear to arrive in this order:

~~~text
03:10:30.100Z app: checkout started
03:10:30.130Z app: inventory call started
03:10:30.180Z app: inventory call finished
03:10:30.242Z nginx: request finished, status=500
03:10:30.250Z collector: app logs arrive
03:10:30.300Z collector: nginx logs arrive
~~~

When an event was **emitted** and when it was **ingested by the collector** are two different things. Search across a sufficiently wide time window, prefer explicit-timezone event timestamps, and correlate via request ID/tracing spans rather than assuming ingestion order equals execution order.

### 12.2. Cardinality and Retention Pitfalls

Correlation IDs are highly unique; store them in logs/traces with indexes and retention governed by cost and operational need. Adding request ID as a Prometheus label such as `http_requests_total{request_id="..."}` explodes time-series count, exhausting memory and observability budgets.

Use low-cardinality metric labels like service, route template, status class, and environment; keep request IDs in logs or exemplars/traces when supported by your pipeline. For GDPR/privacy rules, review log retention and query access since requests may indirectly correlate to users.

## 13. Security and Privacy of Correlation IDs

### 13.1. Log Injection and Source Spoofing

An adversary may send:

~~~http
X-Request-ID: fake
~~~

or extremely long values containing control/newline characters if the edge does not sanitize them. Consequences include noisy logs, parser failures, or colliding identifiers in alerts. Mitigations:

1. Edge generates fresh IDs for Internet requests or authenticates upstream ID origins.
2. Filter validates **length and character set** before inserting into MDC/headers.
3. Collectors apply JSON escaping and field size limits.
4. Never use request IDs to make RBAC, tenant, admin privilege, or payment status decisions.
5. Never allow clients to view full logs merely because they know an ID.

### 13.2. Sensitive Data and PII

Never use `JSESSIONID`, access tokens, `Authorization` headers, emails, or phone numbers as request IDs. Do not embed user data inside an ID when only a random identifier is needed. Protect business ID fields that could reveal identity using appropriate logging and retention policies.

If returned in an HTTP response, the ID must be an opaque value granting zero access privileges. A support ID must never become a guessable token allowing someone to read another user's transaction history.

### 13.3. Impact of Untrusted Proxies

If attackers can call the Tomcat backend directly, even a format-validating Filter **can still accept an attacker-chosen ID**. Lock down backend access with firewalls, security groups, network policies, or bind addresses so only trusted proxies connect. If internal callers legitimately reach the app without passing through the edge proxy, classify those entry points explicitly and mint IDs there rather than blindly trusting headers.

### 13.4. Logging Does Not Replace Tracing or Business Audits

A correlation ID aids request troubleshooting, but does not by itself guarantee audit log integrity, business ordering, or non-repudiation. Sensitive actions (permission changes, account deletion, payments) require dedicated audit records capturing actor, action, outcome, timestamp, minimal metadata, and tamper protection. Request ID is just an additional **linking** field.

## 14. Lab: End-to-End Verification Across Proxy → Tomcat → Application

Assume an authorized staging environment at `https://app.example.test/health/ready` with the Filter enabled. Steps:

### 14.1. Verify Response Contains Request ID

~~~bash
curl -sS -D - -o /dev/null \
  https://app.example.test/health/ready \
  | grep -i '^X-Request-ID:'
~~~

Expect a non-empty value. Call the endpoint twice and confirm the IDs differ per the "one ID per external HTTP request" contract. If the header is missing, inspect `add_header` and proxy location inheritance or the Filter; do not immediately assume Tomcat failed to run.

### 14.2. Verify Edge Overwrites Client-Supplied IDs

~~~bash
curl -sS -D - -o /dev/null \
  -H 'X-Request-ID: attacker-controlled-id-123' \
  https://app.example.test/health/ready \
  | grep -i '^X-Request-ID:'
~~~

In the **Nginx public edge mints new IDs** design, the returned header must differ from the attacker's string. Then confirm in logs that Tomcat and the app recorded Nginx's generated ID, not the spoofed header. Do not judge solely by `200 OK` or a single proxy log line.

### 14.3. Locate the Exact Request in Each Log

1. Note `X-Request-ID` from the test response and a narrow time window.
2. Search Nginx JSON logs by `requestId` and check `upstreamAddr`/`status`.
3. Search Tomcat access logs by `rid=...` and check method/path/status/duration.
4. Search application logs and confirm business events carry the same ID.
5. If the app called other services, continue searching by request ID and trace ID, checking service/attempt.
6. Check build ID/backend; an error on one node may come from config drift or a mismatched WAR revision.

Example chain:

~~~text
Nginx:  requestId=R2 status=500 upstreamAddr=10.0.0.21:8080
Tomcat: rid=R2 method=POST uri=/orders/checkout status=500
App:    requestId=R2 event=checkout.started
App:    requestId=R2 event=inventory.failed
~~~

This verifies **cross-tier correlation**, not merely that a header exists.

### 14.4. Test Failures That Never Reach the Servlet

Safely test in staging:

- Non-existent URL to verify Tomcat or proxy `404` still carries an ID.
- Authorization-blocked endpoint to verify `401`/`403` and Filter/`AccessLogValve` coverage.
- Backend temporarily removed from pool to verify proxy `502` has an ID even with zero app logs.
- Controlled exception request to verify app error logs contain the ID and HTTP error responses hide stack traces.
- Async Servlet endpoint to verify MDC inside callbacks when explicitly propagated.
- Traffic across multiple backends to ensure every node logs the same field and collectors ingest all of them.

Never induce side-effect errors on production databases just to test logging. Use approved fault injection and safe test endpoints.

### 14.5. Parallel Request Testing

Send multiple concurrent requests, each getting its own ID, and verify there is **no MDC leak** across workers. After a request finishes, subsequent requests must not inherit the prior request's ID. With Java Executors/async, test callbacks after worker threads are reused.

When proxy retries occur, one ID may appear across multiple backend access logs **for the same inbound request**; that is not necessarily a duplicate-logging bug. Inspect upstream attempt, backend, and timestamps to interpret accurately.

## 15. Common Pitfalls

| Symptom | Possible Cause | Check / Remediation |
|---|---|---|
| Proxy has request ID, Tomcat log lacks it | Nginx missed `proxy_set_header` or bad `AccessLogValve` pattern | Check upstream header, `%{X-Request-ID}i`, and log scope |
| Tomcat has ID, app log lacks it | Filter didn't run, MDC missing from logger pattern | Check Filter mapping/order and Logback/SLF4J integration |
| App log shows previous request's ID | Forgot to clear MDC on reused thread | Use `try/finally`/`MDC.putCloseable`; check async propagation |
| Same request has two unrelated IDs | Proxy or framework regenerated ID | Define ID ownership; regenerate only at intended trust boundaries |
| User sends fake ID and logs accept it verbatim | Edge preserved client-sent header | Mint fresh ID at public ingress; lock down backend |
| Client receives two `X-Request-ID` response headers | Both proxy and app add the header | Assign one response owner; hide upstream header if edge emits it |
| Proxy `502` with zero app logs | Error happened before Tomcat/Servlet | Rely on ingress ID and upstream error logs |
| One ID appears on two backends | Proxy retried/failed over the same inbound request | Check `upstream_addr`, attempt, idempotency, and traces |
| Access log has wrong client IP | Proxy TCP peer not handled via trust chain | Check `RemoteIpValve`, peer allowlist, `AccessLogValve` request attributes |
| Trace ID exists, no spans found | Sampling, exporter/collector failure, or expired retention | Check OpenTelemetry pipeline and sampling policy |
| Log search fails to join despite matching header | Different field names, parser/escaping, or clock skew | Standardize mapping, timezone, and check ingestion lag |
| ID present synchronously, missing in callbacks | MDC does not auto-cross threads | Capture ID and reattach inside async executor/callback |
| Login failure before Servlet Filter lacks app ID | Authenticator runs prior to Filter | Maintain correlation at edge and container access log |
| Dashboard metrics cardinality spikes | Using request ID as metric label | Remove high-cardinality label; look up IDs via logs/traces |

## 16. Real-World Incident Walkthrough: Intermittent Checkout Errors

Suppose a user reports checkout failed at 10:10, and the UI displayed:

~~~text
Unable to complete transaction.
Support reference: 6eae7e4bf8314cb7b87ba9dc96036f55
~~~

The on-call engineer proceeds:

1. Search proxy logs for the request ID. Identify the request hit `tomcat-b`, status `500`, upstream duration 2.4 seconds.
2. Search Tomcat `AccessLogValve` for the same ID, confirming method/path and that the request entered Context `/orders`.
3. Search application logs for the ID, seeing `checkout.started` followed by `inventory.timeout`.
4. Search downstream inventory traces/logs; find a retry to another backend carrying the same request ID with a separate span/attempt.
5. Inspect DB/network/latency in that window and check deployment versions across nodes.
6. Identify the root cause supported by evidence, e.g., pool acquisition timeout or slow inventory API. **A correlation ID only locates evidence; it does not diagnose the cause by itself.**
7. Deploy the fix to canary and verify the full log/trace flow alongside business metrics, not just seeing `200`.

Diagnostic flowchart:

~~~mermaid
flowchart TD
    U[User provides request ID] --> E{Found in edge log?}
    E -->|No| A[Check time window, endpoint, retention, ID origin]
    E -->|Yes| P{Upstream Tomcat present?}
    P -->|No| X[Investigate DNS/TLS/proxy/LB/502]
    P -->|Yes| T{Tomcat access log with same ID?}
    T -->|No| N[Check request forwarding and log scope]
    T -->|Yes| L{Application log with same ID?}
    L -->|No| F[Filter mapping, auth, MDC, early failure]
    L -->|Yes| D[Trace downstream spans, DB, retries, and business errors]
    D --> R[Root cause + mitigation + verify]
~~~

This workflow moves from **public ingress** to **container** to **business service**, avoiding guessing SQL errors from uncertain timestamps and hostnames.

## 17. When Is a Request ID Enough vs. Full Distributed Tracing?

| Architecture | Minimum Recommendation | When to Upgrade |
|---|---|---|
| Single Tomcat behind Nginx | Unified `X-Request-ID` + `AccessLogValve` + MDC | When async fan-out or latency becomes hard to break down |
| Multiple Tomcat instances behind LB | Shared ID from edge, backend/version in logs | When proxy retries, failover, and session routing grow complex |
| App calling multiple HTTP services | Propagate request ID to trusted downstream | Add W3C `traceparent`, span hierarchy, and instrumentation |
| Async workers/message queues | Controlled correlation context in message envelope | Span links, message IDs, idempotency, context propagation |
| WebSocket/SSE | Handshake request ID + connection/message IDs | Per-message/operation tracing and message latency tracking |
| Sensitive-data incidents | Opaque ID + log access RBAC/retention | Tamper-evident audits and privacy review |

You do not necessarily need a heavy tracing platform to solve the three-tier proxy–Tomcat–application problem. Conversely, do not try to use a lone correlation ID as a replacement for span hierarchies, latency breakdowns, or transaction audits in complex distributed systems.

## 18. Production Checklist

### A. ID Generation and Propagation

- [ ] Designated **one trusted layer** to generate correlation IDs for inbound Internet traffic.
- [ ] Public edge overwrites or validates client-sent IDs; backends accept traffic only from authorized proxies.
- [ ] IDs have low collision risk, bounded length, restricted charset, and zero sensitive data.
- [ ] `X-Request-ID` header name and contract are standardized across edge, internal proxies, and Tomcat.
- [ ] Multiple proxies/retries preserve the original ID or record controlled parent-ID relationships.
- [ ] Responses return a valid ID where user-facing support lookup is desired, without duplicate headers.

### B. Logging Across Proxy, Tomcat, and Application

- [ ] Nginx/HAProxy log request ID alongside upstream node, status, and latency.
- [ ] Tomcat `AccessLogValve` logs `%{X-Request-ID}i` plus method/path/status/duration.
- [ ] Servlet Filter sets request attribute/MDC; app logger patterns/structured logs actually emit the field.
- [ ] Container JULI, access logs, and app logs are distinguished without assuming a shared MDC.
- [ ] Log parsers/collectors normalize `requestId` across sources with timestamp/instance/version.
- [ ] Raw cookies, tokens, passwords, sensitive request bodies, and unneeded query strings are never logged.

### C. Concurrency and Long-Lived Connections

- [ ] MDC is cleared after every request and callback; no IDs leak across pooled threads.
- [ ] Async dispatches/executors explicitly propagate context rather than relying on `ThreadLocal`.
- [ ] WebSocket/SSE/long polling maintain connection/message IDs where needed instead of reusing handshake IDs for all operations.
- [ ] Downstream HTTP/messaging receives context per trust policy; retries/attempts/spans are distinguished.

### D. Security and Diagnostics

- [ ] Request ID is never used as a session credential, log-access token, or business authorization.
- [ ] Tested `404`, `401/403`, `500`, `502`, and pre-Filter failure handling.
- [ ] Tested client header spoofing, parallel requests, multiple backends, and differing deployment versions.
- [ ] Verified end-to-end lookup across edge → Tomcat → app → downstream in an incident drill.
- [ ] Metrics never use request ID as a high-cardinality label; retention/PII/RBAC are enforced.
- [ ] Procedures still cover minimal log lookup when traces are sampled out or collectors lag.

## Conclusion

Request correlation IDs work only when **every layer honors one contract**: a trusted edge mints or normalizes the ID, reverse proxies forward it, Tomcat `AccessLogValve` records it in HTTP access logs, a Servlet Filter binds it to MDC, and the application propagates it to authorized downstream services. Take special care to prevent `X-Request-ID` spoofing, clean up `ThreadLocal` under concurrent/async execution, distinguish request IDs from session IDs and W3C trace/span IDs, and keep log schemas consistent for search.

In production, verify with a real request that **proxy logs, Tomcat logs, and application logs carry the same ID**, including during errors and proxy retries. A request ID does not replace tracing, metrics, auditing, or access control, yet it provides a simple, effective bridge from a user-reported error code to the exact technical evidence inside Apache Tomcat.
