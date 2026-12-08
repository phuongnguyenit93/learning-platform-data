# 502, 503, 504 at the Proxy and Correlating Tomcat Logs

When users receive HTTP 502, 503, or 504, the very first thing to determine is **which component generated that status code**. A reverse proxy can generate the error itself when it cannot connect to Tomcat, finds no healthy upstream, or times out waiting. An application running inside Tomcat can also intentionally return 503. Thus, seeing an error code in the browser is never enough to conclude Tomcat is broken.

This lesson explains how to interpret all three status codes, configure logs with correlation keys, match proxy access logs against Tomcat's access and application logs, and isolate the root cause using evidence. Examples use Nginx and Apache Tomcat; the same principles apply to Apache HTTP Server, Envoy, ingress controllers, and other load balancers.

## 1. Objectives and Scope

After this lesson, operators will be able to:

- Distinguish proxy-generated 502, 503, and 504 responses from application-returned responses.
- Read upstream fields in access logs to see which backend the proxy hit, how long it took, and what response came back.
- Use a request ID or trace ID to follow a single request across the proxy, Tomcat, and downstream dependencies.
- Distinguish connection failures, TLS handshake errors, no healthy upstreams, thread pool exhaustion, and slow request processing.
- Test the upstream directly from the exact network or container where the proxy operates.
- Choose targeted fixes instead of raising timeouts or restarting Tomcat by guesswork.

The lesson focuses on HTTP reverse proxies and Tomcat. Real production paths may include CDNs, WAFs, ingress controllers, service meshes, internal load balancers, sidecars, firewalls, and multiple network hops. Every layer can alter or generate HTTP responses; always document the actual request path before troubleshooting.

## 2. Request Path and Where Failures Originate

A typical request traverses these components:

~~~~mermaid
flowchart LR
    C[Client or browser] --> E[CDN / WAF / Edge]
    E --> P[Reverse proxy or load balancer]
    P --> T[Tomcat Connector]
    T --> F[Filter chain]
    F --> S[Servlet / Spring MVC]
    S --> D[(Database or downstream service)]
~~~~

Tomcat accepts connections at the Connector, parses HTTP, and passes requests through the container pipeline. Filters and Servlets process the request, potentially calling databases, caches, or external services. Responses travel back through the same chain.

There are at least four places where the client-visible symptom can originate:

1. The proxy cannot open a connection to Tomcat or receives an invalid response from the upstream.
2. The proxy actively rejects the request because no eligible upstream exists, maintenance is active, rate/concurrency limits tripped, or a circuit breaker opened.
3. The application inside Tomcat returns 502, 503, or 504 itself.
4. Tomcat finished processing, yet the proxy or client connection failed while receiving or forwarding the response.

A slow database can delay requests until the proxy times out and returns 504. Here, the original bottleneck sits in the database or application flow, while 504 is merely the proxy's symptom. Conversely, Tomcat can be completely healthy while the proxy points to the wrong port or protocol.

## 3. Meaning of 502, 503, and 504

All three belong to 5xx, yet they describe different conditions under HTTP semantics.

| Code | Meaning | Common scenarios | Clues to look for |
|---|---|---|---|
| 502 Bad Gateway | Gateway or proxy received an invalid response from upstream while acting as a gateway | Connection refused, upstream connection reset, socket closed before headers, malformed protocol response, or invalid headers | Proxy error log showing connect, reset, premature close, invalid header, or TLS handshake errors |
| 503 Service Unavailable | Server cannot currently handle the request, usually due to overload or temporary maintenance | No healthy upstreams, draining instance, open circuit breaker, rate limit, or app rejecting due to capacity | Health check state, endpoints, rejection counters, queues, thread pools, and app logs |
| 504 Gateway Timeout | Gateway or proxy did not receive a timely response from upstream | Upstream connect too slow or upstream processing exceeds proxy timeout | Connect/header/response timings near timeout threshold; request ID and completion time inside Tomcat |

### 3.1. 502 Does Not Equal a Java Error

502 commonly appears when the proxy fails to receive a valid HTTP response from upstream. For example:

- Tomcat has not started or is not listening on the address/port configured in the proxy.
- The proxy connects using HTTPS to a plain-HTTP Tomcat port, or vice versa.
- Tomcat restarts, gets killed, or drops the connection while the proxy is reading the response.
- The upstream closes the connection before sending the status line and response headers.
- Certificates, SNI, trust chains, or TLS versions mismatch between proxy and upstream.
- Response headers are malformed or exceed the proxy's accepted buffer limits.

If the proxy fails to establish a TCP connection, the request never reaches Tomcat's HTTP layer. Tomcat cannot write an access log entry for a request it never received.

### 3.2. 503 Can Be Generated at Multiple Layers

A proxy may return 503 when zero backends are eligible to take traffic—for example, all instances failed readiness checks or were drained. The exact status code a proxy uses depends on the product and config, so inspect the actual status alongside error logs and response flags if present. The application itself can also return 503 to signal maintenance, overload, or temporary unavailability of a feature.

Distinguish two cases:

- **Proxy-generated 503:** normally leaves no matching HTTP entry in Tomcat's access log. Check health checks, upstream status, circuit breakers, connection limits, and proxy logs.
- **Tomcat/app-generated 503:** Tomcat's access log normally records 503 for the request reaching the container. Application logs typically explain why, such as failing to borrow a database connection or maintenance mode.

Tomcat running out of threads or connections does not always produce 503. Depending on the Connector, executor, queues, and OS, behavior can manifest as queued requests, slow responses, refused connections, resets, or timeouts. Never infer the root cause from a 503 status alone.

### 3.3. 504 Means the Proxy Timed Out Waiting

504 typically occurs when the proxy forwarded the request upstream yet failed to receive required bytes within its configured deadline. Determine which phase the proxy was waiting in:

- **Connect timeout:** proxy did not finish the TCP handshake with Tomcat.
- **Response header timeout:** connection succeeded, yet Tomcat did not send response headers in time.
- **Read timeout between reads:** proxy was receiving the response, yet an idle gap between consecutive reads exceeded the limit.
- **Timeout at another intermediate hop:** an edge ingress or outer load balancer timed out before an internal proxy did.

A 504 does not prove Tomcat stopped working on the request. The proxy may close the upstream socket while application code or a database query continues executing. Thus, a client may receive 504 at 10:00:25 while Tomcat logs completion at 10:00:31.

## 4. Distinguishing Client Status from Upstream Status

A proxy access log typically records at least two statuses:

- **Final status sent to the client:** the HTTP code the client actually received after proxy handling, retries, or custom error pages.
- **Upstream status:** the HTTP code the proxy received from the backend, if the backend sent an HTTP response.

These two codes can match or differ. For example:

| Scenario | Client status | Upstream status | Tomcat access log |
|---|---:|---|---|
| App returns 503 | 503 | 503 | Usually logs 503 |
| Proxy cannot connect to backend | 502 | Often no upstream code | Usually no matching request |
| App returns 200, proxy fails to forward full response | Often 502 or 504 depending on failure | May record 200 or status from attempt | Likely logs 200 |
| Proxy finds no healthy backend | 503 | Often no upstream response | Usually no matching request |
| Proxy times out waiting on app | 504 | Often no complete upstream status | Logs 504 if app returned it; otherwise may log late or omit completion |

Exact field names vary by proxy. In Nginx, **`$status`** is the final client status, while **`$upstream_status`** records statuses from upstream attempts. When a proxy retries across multiple upstreams, upstream fields can hold comma-separated lists reflecting each attempt in order. Empty or hyphen (`-`) values usually mean no upstream value was recorded; always read error logs and retry config to interpret accurately.

Never rely on the `Server` header, HTML styling, or error page text to decide which layer produced the status. Proxies can rewrite or strip those headers. Trustworthy evidence comes from per-layer access logs, request IDs, timestamps, upstream addresses, and application logs.

## 5. Log Fields Needed for Correlation

Good log records let you answer:

- When did the request arrive, and on which host or instance?
- What is the request ID?
- Which method and path did the client request?
- Which upstream did the proxy route to?
- What were the final outcome and upstream outcome?
- How long did the proxy take to connect, receive headers, and receive the full response?
- On Tomcat, which node and thread handled it, what status was returned, and how long did it take?
- Did the app call databases or external services, and how long did those calls take?

Fields to capture in proxy logs:

| Field | Purpose |
|---|---|
| Timestamp with timezone | Align events across machines |
| Request ID or trace ID | Locate the same request across every layer |
| Host, method, URI, or route | Identify the failing endpoint |
| Status | Final code sent to the client |
| Upstream address | Selected backend |
| Upstream status | Status returned by the backend |
| Upstream connect time | Time to establish upstream connection |
| Upstream header time | Time until response headers arrived |
| Upstream response time | Time to receive full response from upstream |
| Request time | Total proxy processing time |
| Instance/pod and service name | Identify the exact receiving process |

Control URI logging carefully. If logging query strings, never record tokens, session IDs, personal data, or secrets that might appear in URLs. Logging route templates instead of raw URLs reduces both security risk and log cardinality.

## 6. Configuring Nginx Access Logs to Observe Upstreams

The following example logs upstream timings and outcomes per request. Adjust log paths, upstreams, and retention policies for your environment.

~~~~nginx
http {
    log_format upstream_json escape=json
        '{"time":"$time_iso8601",'
        '"request_id":"$request_id",'
        '"remote_addr":"$remote_addr",'
        '"host":"$host",'
        '"method":"$request_method",'
        '"uri":"$uri",'
        '"status":"$status",'
        '"request_time":"$request_time",'
        '"upstream_addr":"$upstream_addr",'
        '"upstream_status":"$upstream_status",'
        '"upstream_connect_time":"$upstream_connect_time",'
        '"upstream_header_time":"$upstream_header_time",'
        '"upstream_response_time":"$upstream_response_time"}';

    upstream tomcat_backend {
        server tomcat-a.internal:8080;
        server tomcat-b.internal:8080;
        keepalive 32;
    }

    server {
        listen 443 ssl;
        server_name app.example.internal;

        access_log /var/log/nginx/access_upstream.json upstream_json;

        location / {
            proxy_pass http://tomcat_backend;
            proxy_http_version 1.1;
            proxy_set_header Connection "";

            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_connect_timeout 2s;
            proxy_send_timeout 20s;
            proxy_read_timeout 25s;
        }
    }
}
~~~~

Key fields:

- **`$request_id`:** ID generated by Nginx per request. This config logs it and forwards it to Tomcat.
- **`$upstream_addr`:** backend addresses attempted.
- **`$upstream_status`:** statuses received across upstream attempts, if any.
- **`$upstream_connect_time`:** time to connect to the upstream.
- **`$upstream_header_time`:** time until response headers arrive from upstream.
- **`$upstream_response_time`:** time to receive the response from upstream.
- **`$request_time`:** total Nginx request duration.

Upstream fields can hold multiple values when Nginx retries or switches upstream peers. Preserve order and cross-check with error logs; never inspect only the final value and ignore earlier failed attempts.

This sample omits TLS between Nginx and Tomcat. If the upstream uses HTTPS, configure proper upstream TLS verification, SNI, and CA trust—for example via **`proxy_ssl_server_name`**, **`proxy_ssl_name`**, **`proxy_ssl_verify`**, and a trusted CA. Never disable certificate verification just to silence an error.

If Nginx sits behind a CDN or another proxy, **`$remote_addr`** may be the preceding proxy's IP. Configure real-IP extraction and trust forwarded headers only from verified proxy addresses. Only use **`$proxy_add_x_forwarded_for`** when the previous hop is trusted; at the outermost edge, validate sources or overwrite the header per network policy. Never trust arbitrary `X-Forwarded-For` values supplied directly by Internet clients.

## 7. Configuring `AccessLogValve` in Tomcat

`AccessLogValve` records requests accepted and processed by Tomcat at the container layer. Example placed inside the appropriate `Host` or `Engine` in `server.xml`:

~~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="localhost_access_log"
       suffix=".txt"
       pattern='%a %t "%r" %s %b %D "%{X-Request-ID}i" "%{X-Forwarded-For}i" "%I"' />
~~~~

Token meanings:

- **`%a`:** remote IP address seen by the request when logged.
- **`%t`:** timestamp when the request was logged.
- **`%r`:** request line (method, URI, and HTTP protocol).
- **`%s`:** HTTP response status recorded by Tomcat.
- **`%b`:** response body byte count, or `-` if zero bytes.
- **`%D`:** request processing duration in milliseconds.
- **`%{X-Request-ID}i`:** value of the incoming `X-Request-ID` request header.
- **`%{X-Forwarded-For}i`:** value of the incoming `X-Forwarded-For` header.
- **`%I`:** name of the thread processing the request.

The path **`directory="logs"`** is relative to `CATALINA_BASE`. In containerized deployments, check volumes or stdout/stderr streams collected by the platform. Do not assume every Tomcat setup writes logs to the same path.

`AccessLogValve` and application logs serve different roles. Access logs capture container-level requests, statuses, and timings. Application logs contain stack traces, business state, database errors, and detailed execution context. Catalina/JULI logs record container lifecycle, startup, deployment, connectors, and internal errors. Inspect all three during incident analysis.

If a request is rejected before Tomcat receives a complete HTTP request, `AccessLogValve` may have no entry. Missing access log lines alone do not prove Tomcat is down; inspect ports, connectors, startup logs, network connectivity, and logging config.

## 8. Handling `X-Forwarded-For` and `RemoteIpValve` Safely

When Tomcat sits behind a reverse proxy, the peer IP Tomcat sees directly is usually the proxy's IP. `X-Forwarded-For` can carry the original client IP, but only if the request comes from a trusted proxy that strips or overwrites untrusted client headers.

Example `RemoteIpValve` configuration for a specific internal proxy subnet:

~~~~xml
<Valve className="org.apache.catalina.valves.RemoteIpValve"
       internalProxies="10\.20\.0\.\d+|127\.\d+\.\d+\.\d+"
       remoteIpHeader="x-forwarded-for"
       protocolHeader="x-forwarded-proto" />
~~~~

This regex is illustrative; replace it with your real proxy addresses or CIDR/regex patterns. Never set `internalProxies` to match all addresses. Across multi-hop proxies, verify exactly which hops are trusted and how Tomcat parses the proxy chain.

`RemoteIpValve` updates the remote address and scheme observed by the request. Place the Valve appropriately in the pipeline so downstream Valves and applications see the validated values. Test both proxied requests and direct requests. If Tomcat's port is reachable from untrusted networks, block direct external access or enforce authentication accordingly.

Never treat `X-Forwarded-For` as identity proof. It is routing metadata, not authentication evidence. For cross-service identity, use dedicated authentication and trace contexts.

## 9. Adding Request IDs to Application Logs

Proxies can log a request ID, yet applications must also embed that ID into their own logs. With SLF4J MDC, a Jakarta Servlet `Filter` can bind the ID throughout request execution.

~~~~java
public final class RequestIdFilter implements Filter {
    private static final Pattern SAFE_ID =
        Pattern.compile("[A-Za-z0-9._-]{1,80}");

    @Override
    public void doFilter(
            ServletRequest request,
            ServletResponse response,
            FilterChain chain)
            throws IOException, ServletException {

        HttpServletRequest req = (HttpServletRequest) request;
        HttpServletResponse res = (HttpServletResponse) response;

        String requestId = req.getHeader("X-Request-ID");

        // Accept IDs only from a trusted ingress/proxy.
        // If the app can be called directly, generate a fresh ID
        // or verify the request origin before keeping the header value.
        if (requestId == null || !SAFE_ID.matcher(requestId).matches()) {
            requestId = UUID.randomUUID().toString();
        }

        String previous = MDC.get("requestId");
        MDC.put("requestId", requestId);
        res.setHeader("X-Request-ID", requestId);

        try {
            chain.doFilter(req, res);
        } finally {
            if (previous == null) {
                MDC.remove("requestId");
            } else {
                MDC.put("requestId", previous);
            }
        }
    }
}
~~~~

This example targets Jakarta Servlet API and SLF4J. Register the Filter in the right order within the application. In Spring Boot, `OncePerRequestFilter` with explicit registration ordering can be used.

Application log lines can include timestamp, level, service, instance, `requestId`, `traceId`, thread, route, status, duration, and dependency name. Example:

~~~~text
2026-11-28T14:05:12.481Z INFO service=orders instance=tomcat-a
requestId=7f2d1c route=/api/orders status=200 durationMs=83 thread=http-nio-8080-exec-14
~~~~

Never log full request bodies, `Authorization` headers, cookies, session IDs, or sensitive data for debugging convenience. Validate request ID length and characters to block log injection. If your stack already uses OpenTelemetry, propagate W3C Trace Context and include `traceId`/`spanId` in logs rather than inventing an unlinked ID system.

## 10. Step-by-Step Request Log Correlation Workflow

A practical workflow starts at the proxy log, since that is usually where the client-facing status is observed.

~~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Proxy
    participant T as Tomcat
    participant A as Application
    participant D as Database

    C->>P: Request + request ID
    P->>T: Forward request + request ID
    T->>A: Filter / Servlet
    A->>D: Query
    D-->>A: Result
    A-->>T: HTTP response
    T-->>P: Upstream response
    P-->>C: Final response
~~~~

Follow these steps in order:

1. Locate the request in proxy access logs using the request ID. If unknown to the client, locate it via timestamp, host, method, path, and verified IP, then grab the ID from the log.
2. Record final status, upstream address, upstream status, and all timing fields. Check proxy error logs for the same timestamp.
3. Search Tomcat access logs across all instances that could have handled the request using the request ID. Check status, processing duration, and thread name.
4. Search application logs by request ID or trace ID. Read stack traces and dependency logs from the same window.
5. If Tomcat has no entry, verify the proxy dialed the right IP/port, whether the request reached the connector, and whether access logging is enabled and collected.
6. Cross-check metrics, health checks, deployment state, and restart events on that exact instance.
7. Conclude a root cause only when path, timing, and layer evidence all agree.

Do not correlate logs by whole-second timestamps alone. Use high-precision timestamps, consistent timezones, and clock synchronization via NTP or equivalent. Logs from multiple hosts can arrive late or out of order in central collectors; sort by event timestamp.

## 11. Diagnosing 502: Upstream Connection or Invalid Response

### 11.1. Connection Refused

Nginx error logs typically report failing to connect to upstream with `connection refused`. Common causes:

- Tomcat has not started, just restarted, or has not finished booting.
- The Connector listens on a different port than configured in the proxy.
- Tomcat binds only to loopback while the proxy runs in another container or host.
- Service discovery returned a stale address or a removed endpoint.
- Firewalls or network policies actively reject the connection.

How to verify:

- Check Tomcat process/service state and startup logs.
- Check the Connector in `server.xml`, its bind address, and listening port.
- Run a TCP check directly from the proxy's host or container.
- Compare the upstream address in access logs against the instance's actual IP.
- Inspect rollout, restart, readiness, and endpoint-change events.

On Linux, use `ss` to inspect listening sockets. Never test only from your workstation; succeeding from a laptop does not prove a proxy in another subnet or container can reach that endpoint.

### 11.2. Connection Reset or Premature Upstream Close

If the proxy connects yet the upstream closes the socket before sending response headers, clients may receive 502. Possible causes include:

- The JVM or container was killed mid-request.
- The Tomcat process crashed, hit a fatal `OutOfMemoryError`, or was terminated by the kernel OOM killer.
- A network middlebox reset the connection.
- The application or connector closed the connection abnormally.
- The proxy reused a pooled keep-alive connection that had just expired on the upstream side.

Look for restart events, exit codes, `OOMKilled`, final stack traces, kernel logs, or platform events. Correlate reset timestamps with deployments and health checks. If only one instance exhibits resets, compare its config and health against healthy peers.

### 11.3. Protocol Mismatch or TLS Failure

A frequent bug is the proxy speaking HTTP to an HTTPS-only Tomcat port, or sending TLS to a plain-HTTP port. Proxies can also omit proper SNI, distrust the upstream CA, or fail hostname verification.

Verify configuration hop by hop:

- Client to edge: public certificate and edge TLS.
- Edge to reverse proxy: protocol and certificate on that hop, if present.
- Reverse proxy to Tomcat: HTTP vs. HTTPS, port, SNI, hostname, truststore, and CA.
- Tomcat Connector: `SSLHostConfig`, certificate chain, and actual port.

Use `openssl s_client` with the exact hostname/SNI to inspect the handshake and chain. Do not assume upstream TLS is healthy just because a browser loads the public domain; the two hops may use different certificates, truststores, and hostnames.

### 11.4. Malformed or Oversized Response Headers

A proxy can reject responses if the upstream emits invalid headers or exceeds proxy header buffer limits. Read error logs to distinguish syntax errors from buffer-size limits. Inspect headers added by the app, SSO, cookies, or upstream proxies.

When hitting buffer limits, locate what inflated the headers and determine the safe threshold. Huge session cookies, multiple `Set-Cookie` headers, or duplicated headers can push responses past limits. Increase proxy buffers only after measuring actual sizes and safe limits; never mask runaway response headers blindly.

### 11.5. Request Missing from Tomcat Access Logs

If the proxy logs 502 with no matching request ID in Tomcat, check in order:

1. Did the proxy select the right upstream address?
2. Did TCP connect succeed?
3. Did the TLS handshake finish?
4. Did the request hit the expected connector?
5. Did Tomcat receive the request yet close the socket before writing the access log?
6. Was access logging disabled, redirected, rotated, or dropped by the collector?

If proxy logs show `connection refused`, the request never reached Tomcat. If proxy logs show upstream reset, investigate connector, JVM, and network layers together. Never treat a missing access log line as sole proof.

## 12. Diagnosing 503: No Capacity or Explicit Application Rejection

### 12.1. No Healthy Upstreams

At the load balancer or ingress layer, 503 appears when zero endpoints pass health checks. Inspect:

- Healthy vs. unhealthy upstream counts and failure reasons.
- Readiness probes, startup probes, and rollout state.
- Service selectors, `EndpointSlice` objects, or backend pools.
- Drain policies during deploys and graceful shutdown timers.
- Circuit breakers, outlier detection, or concurrency limits.

A `Running` Pod does not mean the application is ready for traffic. Failing readiness removes an instance from endpoints while the process remains alive. Conversely, an overly aggressive liveness probe can restart a slow instance and worsen cluster-wide errors.

### 12.2. Application Intentionally Returns 503

If Tomcat's access log records 503, inspect application logs for why:

- Maintenance mode or a feature flag.
- Open circuit breaker triggered by a failing dependency.
- Rate limiter rejecting excess traffic.
- Work queue at capacity.
- Inability to borrow a database connection from the pool.
- Overloaded dependency causing the app to shed load early.

The app should return concise error details, include `Retry-After` where appropriate, and log internal reasons alongside the request ID. Never leak stack traces, internal hostnames, or config details to clients.

### 12.3. Tomcat or Application Overload

Key components to check:

- **`maxThreads` or Executor:** request-processing threads may be exhausted. If the Connector uses a shared Executor, inspect the Executor config because Connector-level thread limits may be ignored.
- **`maxConnections`:** cap on concurrent connections managed by the Connector.
- **`acceptCount`:** OS accept-queue backlog when capacity limits are reached; actual behavior also depends on connector implementation and kernel limits.
- **Database connection pool:** requests may hold Tomcat threads while waiting for connections.
- **CPU and GC:** CPU throttling, GC pauses, or allocation pressure can collapse throughput.
- **Dependencies:** a slow or unreachable API can tie up worker threads indefinitely.
- **Container/host limits:** file descriptors, thread/process limits, memory, or network connection caps.

Under overload, symptoms include climbing latency, growing queues, timeouts, resets, or rejected requests. Inspect thread pool, connection, queue, CPU, heap, GC, and DB pool metrics together. Raising `maxThreads` alone can let more concurrent requests hammer the database and worsen degradation.

### 12.4. Distinguishing Proxy 503 from Tomcat 503

Use three pieces of evidence:

1. Final status in proxy access logs.
2. Upstream status recorded by the proxy.
3. Status of the same request in Tomcat `AccessLogValve`.

If the proxy returns 503 with no upstream response and Tomcat never saw the request, check backend state, health checks, and circuit breakers. If Tomcat logged 503 with the matching request ID, examine application rejection logic and dependencies. If codes disagree, check retries, error interception, and outer proxy layers.

## 13. Diagnosing 504: Identifying Which Phase Timed Out

### 13.1. Connect Timeout

If upstream connect time nears the connect timeout limit, the issue usually involves the network or connection acceptance:

- Upstream ignores SYN or packets are dropped.
- Routing, firewall, network policy, or service mesh misconfiguration.
- DNS resolves to an unreachable IP.
- Upstream is saturated and cannot accept new connections.
- Proxy targets the wrong IP or port.

Inspect connect time, upstream address, DNS from the proxy's environment, TCP reachability, and connection metrics. Absence of requests in Tomcat aligns with requests failing before the HTTP layer.

### 13.2. Waiting Too Long for Response Headers

If connect time is low yet header time is high or incomplete, the proxy connected to Tomcat but never received headers in time. Common causes:

- Requests waiting in queue for a worker thread.
- Worker threads blocked on a database, HTTP client, or filesystem.
- Lock contention or deadlocks.
- CPU throttling, GC pauses, or host overload.
- Synchronous code running long tasks before writing headers.

Search Tomcat access logs for the request ID. If Tomcat's duration equals or exceeds the proxy timeout, take thread dumps during the incident, and check JFR/GC logs and dependency timings. A thread dump taken after the incident clears misses the blocked state.

### 13.3. Interrupted Mid-Stream Response

Nginx `proxy_read_timeout` bounds the maximum idle interval between two consecutive read operations from upstream; it is not always a cap on total response duration. A streaming response can run much longer if it emits bytes steadily, whereas a response that stalls silent longer than the read window times out.

Similarly, `proxy_send_timeout` bounds intervals between consecutive writes to upstream. Verify the exact timeout semantics of your proxy software rather than applying one number blindly everywhere.

### 13.4. Tomcat Finishes After the Client Already Received 504

This frequently confuses operators. For example:

- 14:05:00.000 proxy forwards request to Tomcat.
- 14:05:25.000 proxy times out and returns 504.
- 14:05:31.200 Tomcat finishes processing and writes 200 in its access log.

Tomcat logging 200 does not contradict the client's 504. It shows Tomcat completed work after the proxy gave up waiting. Check whether the proxy closed the upstream socket, whether the app cancels work on client disconnect, and whether downstream calls kept running. For requests with side effects, design idempotency so client retries do not create duplicate transactions.

## 14. Reading Logs by Proxy Type

### Nginx

Read both access logs and error logs. Access logs report statuses, upstream addresses, and timings; error logs capture connect failures, resets, timeouts, and header errors. On retries, check every upstream address, status, and duration in order.

### Apache HTTP Server with `mod_proxy`

Configure access logs to record final status, processing duration, and request ID. `mod_log_config` provides tokens such as **`%>s`** for final status and **`%D`** for service time in microseconds. `mod_proxy`/`mod_proxy_http` error logs reveal upstream connect and read failures. Debug-level logging is verbose; enable it strictly within controlled windows and protect the logs.

### Envoy

Alongside HTTP statuses, Envoy logs response flags explaining proxy-layer causes. Common flags include:

| Flag | General meaning |
|---|---|
| UH | No healthy upstream hosts |
| UF | Upstream connection failure |
| UC | Upstream connection termination |
| UT | Upstream request timeout |
| UO | Upstream overflow |
| NR | No route configured |

Exact flag names and formats vary by version and config. Interpret response flags alongside cluster, upstream host, duration, and Envoy logs; never map one flag to a single assumed app bug.

## 15. Aligning Timeouts and Retries to a Unified Budget

Every layer carries its own timeout: client, CDN, ingress, reverse proxy, application HTTP client, database driver, and business logic. Without a shared timeout budget, inner layers keep running long after outer callers gave up.

Illustrative budget for a synchronous API:

| Layer | Illustrative budget |
|---|---:|
| Database query deadline | 15 seconds |
| Application deadline | 20 seconds |
| Proxy upstream read timeout | 25 seconds |
| Edge/load balancer timeout | 30 seconds |
| Client timeout | 35 seconds |

These numbers are not defaults. Base yours on SLOs, latency distributions, request types, and cancellation support. Dependency timeouts should normally be shorter than application deadlines so the app still has time to handle errors and emit controlled responses.

Retries help ride out transient glitches yet can amplify load on an overloaded system. Never blindly retry non-idempotent requests such as order creation unless the API enforces idempotency keys and deduplication. Verify:

- Max retry attempts and whether exponential backoff/jitter is used.
- Which HTTP methods and statuses trigger retries.
- Whether total elapsed time across retries fits within the client deadline.
- Whether every retry attempt is logged and traced.
- Whether retries multiply concurrent requests when the backend is already overloaded.

Never increase timeouts solely to make 504s disappear from dashboards. If the root cause is a deadlock, exhausted pool, or hung dependency, longer timeouts tie up threads and connections even longer and delay recovery.

## 16. Testing Commands from the Right Network Context

The commands below apply to Linux. Run them from the host, container, or network namespace closest to the proxy; testing from a laptop is only useful if it shares the proxy's network path.

### 16.1. Testing HTTP to Tomcat

~~~~bash
curl -sv --connect-timeout 2 --max-time 10 \
  http://tomcat-a.internal:8080/health
~~~~

To inspect per-phase timings through the proxy:

~~~~bash
curl -sS -D - -o /dev/null \
  -w 'status=%{http_code} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  https://app.example.internal/api/health
~~~~

**`time_starttransfer`** approximates when curl receives the first byte; **`time_total`** is total request duration. These are client-side timings; compare them with proxy timings to identify which layer adds latency.

### 16.2. Checking DNS and Ports

~~~~bash
getent hosts tomcat-a.internal
nc -vz -w 2 tomcat-a.internal 8080
ss -lntp
~~~~

When testing connectivity from a Windows machine:

~~~~powershell
Test-NetConnection tomcat-a.internal -Port 8080
~~~~

Results from a Windows workstation reflect only that machine's network path. If the proxy runs in Kubernetes or an isolated subnet, test from a pod or host sharing the proxy's network.

### 16.3. Checking TLS to Upstream

~~~~bash
openssl s_client \
  -connect tomcat-a.internal:8443 \
  -servername tomcat-a.internal \
  -showcerts
~~~~

Verify hostname, SNI, validity dates, chain, and trusted CA. Use the exact hostname the proxy is configured to validate; connecting by IP can yield different results if the server selects certificates by SNI.

### 16.4. Checking Tomcat Service Logs

~~~~bash
journalctl -u tomcat --since "2026-11-28 14:00:00" --until "2026-11-28 14:10:00"
~~~~

Adjust service name and timezone for your host. For containerized Tomcat, inspect container logs and workload restart status, checking both current and previous container logs when supported.

### 16.5. Checking Kubernetes

~~~~bash
kubectl get pods -o wide
kubectl get endpointslice -l kubernetes.io/service-name=tomcat-service
kubectl describe pod tomcat-pod-name
kubectl logs tomcat-pod-name --since=10m
kubectl logs tomcat-pod-name --previous
~~~~

Inspect Pod Ready state, restart count, termination reason, probe events, `EndpointSlice`, and previous container logs. If endpoints are missing, check selectors and readiness. If Pods hit `OOMKilled` or crash loops, inspect memory limits, heap/native memory, and node events.

## 17. Three Sample Investigation Scenarios

### Scenario A: 502 Immediately After Deploy

**Symptom:** clients see 502 briefly after a rollout.

**Evidence:**

- Proxy access log shows status 502.
- Error log records connection refused to an upstream address.
- Request ID is absent from Tomcat access logs.
- The target instance just restarted or its connector had not bound the port yet.

**Reasonable conclusion:** the proxy routed to an unready backend or could not reach Tomcat's port. This is a rollout readiness/routing issue, with no evidence of business-code errors causing the 502.

**Remediation:** fix readiness probes so Ready flips true only after connectors and the app are truly ready; inspect startup probes; keep old instances in the pool until new ones pass readiness; verify ports and endpoints update accurately.

### Scenario B: 503 Spikes When Database Slows Down

**Symptom:** an endpoint returns 503 while other requests show higher latency.

**Evidence:**

- Proxy connected successfully to Tomcat.
- Tomcat access log records 503 with the matching request ID.
- Application logs show failures acquiring connections from the database pool within timeout.
- Metrics show active connections at max and pending acquisitions climbing.

**Reasonable conclusion:** the application intentionally returned 503 when unable to borrow a connection, while the underlying cause lies in the database or how the app uses the pool.

**Remediation:** investigate slow queries, long transactions holding connections, pool sizing, database connection limits, and endpoint concurrency. Keep controlled early rejection in place so the database slowdown does not tie up every Tomcat thread.

### Scenario C: 504 Yet Tomcat Eventually Logs 200

**Symptom:** client gets 504 after roughly 25 seconds; Tomcat access log records 200 after roughly 31 seconds.

**Evidence:**

- Proxy connect time is low.
- Proxy waited nearly 25 seconds for response headers before returning 504.
- Tomcat recorded completion after 31 seconds.
- Tracing shows a database query consumed most of that duration.

**Reasonable conclusion:** the request entered the app and took longer than the proxy's budget. Tomcat finished after the client already timed out.

**Remediation:** optimize the query, enforce dependency deadlines, inspect locks and pools, and evaluate whether the endpoint belongs in a synchronous flow. For inherently slow operations, consider an asynchronous job pattern with status polling or callbacks rather than raising proxy timeouts and ignoring client/DB limits.

## 18. 5xx Incident Investigation Runbook

When alerted to a sudden surge in 502/503/504 errors, proceed in order:

1. **Determine scope:** one route, tenant, region, proxy, or the entire service? Break down error rate and latency by instance.
2. **Sample requests:** pick several representative request IDs with timestamps, statuses, and routes. Avoid diagnosing solely from a single outlier request.
3. **Read proxy logs:** inspect client status, upstream status, upstream address, connect/header/response timings, and retries.
4. **Check health:** verify healthy/unhealthy backend counts, readiness, rollouts, draining, restarts, and service discovery state.
5. **Correlate Tomcat:** search for those request IDs across all instances; inspect statuses, durations, threads, and exceptions.
6. **Check dependencies:** database pools, HTTP client pools, caches, queues, DNS, and external services.
7. **Check resources:** CPU, memory, GC pauses, threads, file descriptors, sockets, network errors, and container limits.
8. **Test safely:** probe health endpoints and a representative request from the proxy's network. Avoid adding heavy load while the service is degraded.
9. **Mitigate:** drain bad instances from the pool, roll back deployments, throttle concurrency, trip circuit breakers, or shift traffic per verified runbooks.
10. **Verify recovery:** monitor error rates, latency, queues, pools, and health over a sustained window; confirm fresh requests traverse every layer cleanly.
11. **Document root cause:** distinguish root cause, contributing factors, and symptoms. Save sample request IDs and timestamps for post-incident review.

Never restart the entire cluster immediately upon seeing 5xx errors. Mass restarts wipe diagnostic state, erase active thread dumps, and slam databases and caches with simultaneous cold-start load. When restarting an instance for recovery, capture logs, metrics, and process state first if conditions permit.

## 19. Metrics That Catch Causes Before Major Incidents

Monitor metric groups across both the proxy and Tomcat:

| Group | Suggested metrics | Questions to answer |
|---|---|---|
| Proxy | Request counts by status, upstream errors, connect/header/response latency, retry counts | Which route or backend is failing? |
| Tomcat Connector | Current connections, max connections, busy threads, request count, processing time | Is the connector saturating or queuing? |
| JVM | Used heap, old generation, GC pauses, allocation rate, thread count | Is the JVM stalling in GC or short on resources? |
| Application | Per-route latency, exceptions, queue depth, rejections | Which endpoint is slow or shedding requests? |
| Database | Pool active/idle/pending, acquisition time, query latency, connection errors | Are requests blocked waiting on the database? |
| OS / container | CPU usage/throttling, memory, OOM, file descriptors, socket states | Are resource limits or network errors occurring? |
| Health / deploy | Ready endpoints, restart counts, rollout duration, probe failures | Are backends being dropped from pools or restarting? |

Alert on error ratios and latency, broken down by route and instance. A small pocket of 502s on one instance can disappear inside global averages. Conversely, raw-count alerts false-fire during normal traffic growth. Use rates, minimum sample counts, and time windows tuned to actual traffic.

## 20. Common Misconceptions to Avoid

- **“502 means Tomcat crashed.”** 502 can equally stem from wrong ports, protocol mismatches, TLS errors, upstream resets, or invalid response headers.
- **“503 means Tomcat ran out of `maxThreads`.”** 503 can come from a proxy with zero healthy backends or explicit app rejection; thread saturation shows up in several ways.
- **“504 means the request isn't running.”** The application may still be processing long after the proxy timed out.
- **“Tomcat logged 200 so the proxy couldn't have returned 504.”** Both layers measure timing and status at different points; Tomcat can finish after the proxy's deadline expired.
- **“No Tomcat access log means the proxy never sent the request.”** Connections can abort before access logging, or logs may be missing due to config or collection issues.
- **“Raising timeouts fixes 504.”** Longer timeouts hold threads and connections longer, increasing overload risk.
- **“More retries improve availability.”** Retries can amplify load and duplicate transactions when requests are not idempotent.
- **“X-Forwarded-For is always the client IP.”** That header is trustworthy only when sanitized and forwarded by trusted proxies.
- **“One dashboard status tells you the cause.”** You need request IDs, per-layer logs, timings, and simultaneous metrics.

## 21. Log Security and Data Hygiene

Logs are vital operational data and can carry sensitive details. Follow these rules:

- Never log `Authorization`, cookies, access tokens, session IDs, passwords, or request bodies containing personal data.
- Restrict request ID length and character sets to prevent log injection.
- Never trust forwarded headers from unverified sources; accept them only from configured proxy addresses.
- Restrict log access, encrypt in transit and at rest, and enforce retention policies.
- Synchronize clocks across proxies, Tomcat, databases, and nodes.
- Retain previous container logs across restarts whenever the platform supports it.
- Never turn on broad debug logging in production without evaluating disk, privacy, and performance impact.
- Mask or normalize URIs containing sensitive query parameters before logging.

A request ID is not a secret and never replaces authentication. Never let callers use a request ID to retrieve logs or data belonging to another request.

## 22. Staging Practice Drills

Run these inside a controlled test environment; never induce deliberate failures in production.

### Drill 1: Create 502 from an Unlistening Upstream

1. Use a test Tomcat instance on a known port.
2. Confirm the proxy points to that address.
3. Stop the instance or point the upstream to an unused port.
4. Send a request with a request ID and save proxy access/error logs.
5. Check client status, upstream address, and connect error.
6. Confirm Tomcat received no request, then restore the instance and verify health checks.

Goal: recognize pre-HTTP connection failures without confusing them with Servlet exceptions.

### Drill 2: Create 503 from the Application

1. Create a staging endpoint that returns a controlled 503 and logs the request ID.
2. Send a request through the proxy.
3. Compare client status, upstream status, and Tomcat `AccessLogValve`.
4. Locate the request ID in application logs.
5. Add `Retry-After` if appropriate and observe client handling.

Goal: verify that 503 can originate from the app and leave clear evidence inside Tomcat.

### Drill 3: Create 504 from Slow Processing

1. Create a staging endpoint with a fixed delay exceeding the proxy timeout.
2. Lower the proxy timeout to reproduce the failure cleanly.
3. Record timestamps and request IDs at the client, proxy, and Tomcat.
4. Observe when the client receives 504 versus when Tomcat writes its access log.
5. Check whether the task continues running after client disconnect.
6. Restore timeouts and remove the test endpoint afterward.

Goal: understand the gap between when the proxy abandons a request and when the app finishes processing.

### Drill 4: Observe Retries and Idempotency

1. Configure staging with two upstreams, one intentionally unhealthy.
2. Send an idempotent request and inspect which upstreams were attempted.
3. Verify logs record address, status, and timing for every attempt.
4. For write endpoints, test with an idempotency key and confirm retries do not create duplicate records.
5. Check whether total retry duration fits inside the client deadline.

Goal: understand how retries affect load, timing, and business correctness.

## 23. Production Operations Checklist

Before promoting configuration to production, verify:

- [ ] You know the full request path from client through CDN/WAF/proxy to Tomcat.
- [ ] Proxy access logs record final status, upstream address/status, and timings.
- [ ] Tomcat `AccessLogValve` records status, duration, request ID, and instance.
- [ ] Application logs include request ID or trace ID without sensitive data.
- [ ] Proxies generate or validate request IDs; forwarded headers are trusted only from trusted proxies.
- [ ] Health checks and readiness probes reflect genuine request-handling readiness.
- [ ] Client, proxy, app, and dependency timeouts fit within a unified budget.
- [ ] Retries enforce max attempts, backoff, and idempotency rules.
- [ ] Metrics cover proxies, Connectors, JVM, app pools, and dependencies.
- [ ] Runbooks exist to distinguish connection failures, no healthy upstreams, and upstream timeouts.
- [ ] Logs, traces, and metrics share synchronized timestamps and appropriate retention.
- [ ] Staging drills verify 502, 503, and 504 detection and log correlation.

## 24. References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): defines HTTP status code semantics, including 502, 503, and 504.
- [Nginx ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_pass`, timeouts, retries, and related proxy directives.
- [Nginx ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html): `log_format`, `access_log`, and upstream variables.
- [Apache Tomcat 10.1 — Access Log Valve](https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html#Access_Log_Valve): `AccessLogValve` configuration and pattern tokens.
- [Apache Tomcat 10.1 — Remote IP Valve](https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html#Remote_IP_Valve): handling address and protocol headers from trusted reverse proxies.
- [Apache Tomcat 10.1 — HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): Connector configuration and connection/thread limits.
- [Apache HTTP Server — mod_proxy](https://httpd.apache.org/docs/2.4/mod/mod_proxy.html): reverse proxy and worker configuration.
- [Envoy — Access log response flags](https://www.envoyproxy.io/docs/envoy/latest/configuration/observability/access_log/usage): meaning of response flags in Envoy logs.
- [Kubernetes — Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/): how probes affect workload state and lifecycle.
- [OpenTelemetry — Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/): propagating trace context across services.

When troubleshooting 502, 503, or 504, connect three perspectives: the status code the client received, the upstream response observed by the proxy, and the outcome recorded by Tomcat for that same request. Request IDs link the records together; timings identify which layer stalled or dropped the connection. When all three views align, remediation rests on verifiable causes rather than guessing from a single error code.
