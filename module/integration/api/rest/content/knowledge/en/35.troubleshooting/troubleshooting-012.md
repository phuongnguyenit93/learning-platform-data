# 502, 503, 504 and Failures in Gateways, Applications, or Dependencies

A client calls `POST /api/v1/orders`, waits four seconds, and receives `504 Gateway Timeout`. Did the order write roll back? You cannot tell from `504` alone: the gateway may have stopped waiting while Spring Boot kept processing and the database **committed**. Another time, the exact same endpoint returns `502 Bad Gateway` because the reverse proxy could not connect upstream or received an invalid HTTP response. Meanwhile, `503 Service Unavailable` can mean the gateway had no ready backend, the API intentionally shed load, or a dependent service is under maintenance.

In the **INTEGRATION_API_REST** module, the HTTP contract defines resources, URIs, methods, status codes, error handling, caching, idempotency, and testing. The **Troubleshooting** chapter uses that contract to answer three practical questions: **Who generated the status? Which hop failed? How far did data writes actually commit?** This lesson focuses on the chain client → Nginx/Ingress/API Gateway → Java/Spring Boot → database/HTTP dependency/message broker, with configs, logs, traces, runbooks, and tests.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Accurately explain `502`, `503`, and `504` under HTTP semantics, distinguishing them from `500`, `429`, `408`, and dropped connections.
2. Pinpoint the **response-generating layer** from gateway access logs, upstream status/timings, Spring logs, traces, and health/endpoint state.
3. Diagnose DNS/upstream address errors, TLS issues, connection refused, no healthy endpoints, read timeouts, pool saturation, deadlocks, and dependency outages.
4. Design timeout budgets across call chains; understand why timeouts do not imply transaction rollbacks and why retrying `POST` can duplicate side effects.
5. Select timeouts, readiness probes, overload responses, and retry/circuit-breaker settings without turning transient blips into retry storms.
6. Write MockMvc, WireMock/Testcontainers, and gateway E2E tests verifying both **HTTP responses** and **post-failure business state**.

**Investigation principle:** *where 502/503/504 appears is not necessarily where the root cause lies*. A gateway may return `504` due to a slow database SQL query, while the app may return `503` because an HTTP dependency returned `503` and business rules forbid fallback.

## 2. Understanding 502, 503, and 504 Accurately

Under HTTP semantics (RFC 9110), these three statuses represent distinct conditions:

| Status | General meaning | Typical issuer | What you **cannot** infer |
| --- | --- | --- | --- |
| **502 Bad Gateway** | Server acting as gateway/proxy received an invalid response from upstream while trying to fulfill the request | Reverse proxy, API gateway, ingress, or a service acting as a gateway | Cannot assume upstream rolled back; cannot assume all 502s mean bad JSON bodies |
| **503 Service Unavailable** | Server is currently unable to handle the request, typically due to overload or maintenance, often temporary | Gateway or application, sometimes load balancer policy | Cannot guarantee outage is brief; cannot assume retries are safe |
| **504 Gateway Timeout** | Gateway/proxy did not receive a timely response from an upstream required to complete the request | Gateway, reverse proxy, or a service acting as a gateway | Cannot assume upstream never received the request or did not commit |

**502** is commonly logged by Nginx on connection refused, premature upstream close, or malformed HTTP headers; exact rules and statuses vary by failure mode and proxy config. **503** indicates unavailability or overload; a gateway with zero healthy endpoints often emits `503`, though some setups emit `502` or another code. **504** typically occurs when the gateway contacted upstream yet hit its connect/read timeout policy.

### 2.1. Distinguishing Commonly Confused Statuses

| Status | How to distinguish during triage |
| --- | --- |
| `500 Internal Server Error` | Generic internal failure—e.g., Spring/DB/mapper bug. If the gateway merely forwards `500`, **do not** call it a gateway `502` |
| `429 Too Many Requests` | Rate/quota limit applied to client/tenant/policy; distinct from general service overload |
| `408 Request Timeout` | Server did not receive the complete request from the client in time; not `504` waiting on upstream |
| `401 Unauthorized` / `403 Forbidden` | Authentication/authorization failure; gateway auth blocking pre-app is not an infra outage |
| `404 Not Found` | Route/resource missing or existence hidden by policy; not `502/503/504` |
| `499` in Nginx logs | **Non-standard HTTP**; Nginx uses it internally when the client closes the connection early, not sent to clients |
| Network/TLS error, no HTTP response | Client sees "connection reset", "TLS handshake failure", or "DNS error"; do not invent `502/504` when no HTTP response arrived |

The response body is also a clue: `502 text/html` may be a proxy's default error page, while `503 application/problem+json` may come from Spring `@RestControllerAdvice`. Still, proxies can rewrite error pages, statuses, or content types. Inspecting HTML vs. JSON **never proves** the origin alone; correlate logs and traces across hops.

## 3. Hop Map and Where Failures Originate

Consider this architecture:

~~~mermaid
flowchart LR
    C["Client"] --> E["Edge / CDN"]
    E --> G["Ingress / API Gateway"]
    G --> A["Spring Boot Orders API"]
    A --> DB[("PostgreSQL")]
    A --> H["Shipping / Payment HTTP API"]
    A --> Q[("Broker / Outbox")]
    M["Logs · Metrics · Traces"] -.-> E
    M -.-> G
    M -.-> A
    M -.-> H
~~~

A `504` seen by the client could come from **edge waiting on gateway**, **gateway waiting on Spring**, or **Spring acting as a gateway waiting on Shipping API and mapping the timeout to 504**. Separate clearly:

- **Response origin:** the component that actually generated the status/body returned to the client.
- **Failing hop:** the first connection/call that failed or timed out.
- **Root cause:** why that hop failed to respond—e.g., held SQL locks, GC pauses, full connection pools, DNS errors, empty rollout endpoints, or provider overload.
- **Business outcome:** whether transactions committed or external side effects executed.

For example: **response origin = Nginx**, **failing hop = Nginx → Spring read timeout**, **root cause = HikariCP pending on SQL locks**, and **business outcome = uncommitted** or **committed after response deadline** depending on exact timing.

### 3.1. Initial Decision Tree

~~~mermaid
flowchart TD
    A["Client receives 502 / 503 / 504"] --> B{"Verified HTTP response and status?"}
    B -- "No" --> C["Investigate DNS / TLS / TCP / client timeout"]
    B -- "Yes" --> D{"Does gateway show matching upstream call?"}
    D -- "No" --> E["Routing, local rejection, no healthy backends, cache/WAF"]
    D -- "Yes" --> F{"Did app receive request and log trace?"}
    F -- "No" --> G["Connect/TLS/Service endpoints/proxy header timeout"]
    F -- "Yes" --> H{"Did app itself emit 5xx?"}
    H -- "Yes" --> I["Spring exception, DB/outbound client, overload policy"]
    H -- "No" --> J["Gateway timeout/invalid response/client disconnect"]
    I --> K["Verify commit/side effects and retry safety"]
    J --> K
~~~

This is an **investigation guide**, not a deterministic state machine from a single status. Trace sampling, dropped logs, gateway caches, or aborted sockets can make it look like "no logs exist" even when the backend ran. Correlate multiple signals using exact request IDs and timestamps.

## 4. Gather Evidence Before Changing Configurations

Minimum evidence to collect:

| Data | Example | Purpose |
| --- | --- | --- |
| Method, public URL, scrubbed query | `POST https://api.example.test/api/v1/orders` | Identify exact endpoint and route |
| Status / content type / short body | `504 text/html` or Problem Details | Separate responses by layer |
| Timestamp and duration | UTC timestamp, 4.51 seconds | Compare timeout budgets across client/edge/gateway/app |
| Request / correlation ID | `X-Request-ID: diag-order-17` | Stitch logs across hops |
| Version / instance / region | `orders-api v42, pod-3` | Spot rollouts, version skew, or zone failures |
| Gateway `status/upstream_status` | `504 / -` or comma-separated values | See whether gateway picked/called upstream and what came back |
| Per-hop timings | connect / header / response times | Separate connect stalls from post-connect latency |
| App spans / metrics | controller, DB, HTTP client, pool waits | Pinpoint internal bottleneck |
| Business state | Order ID, idempotency record, outbox | Verify commit, duplicates, or partial effects |

Never log `Authorization`, session cookies, refresh tokens, API keys, or PII bodies in tickets or diagnostic logs. Use synthetic test data, masking, or restricted access when IDs are needed; never turn request IDs into high-cardinality metric labels.

### 4.1. Reproducing with curl Without Disabling TLS

~~~bash
curl --silent --show-error --include \
  --connect-timeout 2 \
  --max-time 8 \
  -H "Accept: application/json" \
  -H "X-Request-ID: diag-order-017" \
  -H "Authorization: Bearer <test-access-token>" \
  "https://api.example.test/api/v1/orders/8c9b4ca4-2211-4cd0-a949-d176bcb8e35f"
~~~

`--connect-timeout` and `--max-time` are **`curl`'s own client timeouts**, not server settings. Use dedicated test tokens and keep real secrets out of shell history and CI logs. To inspect TLS/connect timings, use `curl --write-out`:

~~~bash
curl --silent --output /dev/null \
  --write-out 'status=%{http_code} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  --max-time 8 \
  "https://api.example.test/actuator/health"
~~~

This command is just a timing example for an endpoint the tester **is authorized to call**; health endpoints are often excluded from public routes. `time_starttransfer` aggregates everything up to the first byte and **cannot isolate** DB wait, outbound HTTP, and gateway queuing on its own. If `curl` times out before receiving an HTTP response, `http_code` may print `000`—that is **not `504`**. Never use `-k/--insecure` pretending it "fixes" an issue: it disables certificate verification and hides TLS errors or MITM risks.

For side-effecting `POST` endpoints, **never blindly replay** just for triage. Use dedicated test fixtures, contracted `Idempotency-Key`s, or safe read/health endpoints. If a write operation must be reproduced, prepare cleanup/reconciliation and avoid triggering real payment gateways unintentionally.

## 5. Nginx: Reading `$status`, `$upstream_status`, and Timings Accurately

A diagnostic access-log format can capture key variables:

~~~nginx
log_format gateway_diag
  'rid=$request_id '
  'method=$request_method host=$host uri="$uri" '
  'status=$status upstream_status="$upstream_status" '
  'request_time=$request_time '
  'upstream_connect_time="$upstream_connect_time" '
  'upstream_header_time="$upstream_header_time" '
  'upstream_response_time="$upstream_response_time" '
  'upstream_addr="$upstream_addr"';

access_log /var/log/nginx/api_access.log gateway_diag;
~~~

This example is for controlled environments. `$uri` may already be normalized/rewritten and is not always the exact path the upstream finally receives. `$request_uri` preserves the raw URI with query strings, which can contain sensitive data; mask and bound retention if used. Never log headers or auth bodies unconditionally.

Variables to understand:

- `$status`: final HTTP status Nginx recorded for the client request.
- `$upstream_status`: status(es) from upstream attempts, potentially comma-separated across retries; not every failure yields an app HTTP status.
- `$request_time`: total Nginx request processing time per module semantics.
- `$upstream_connect_time`: time to establish the upstream connection, including TLS handshake where applicable.
- `$upstream_header_time`: time until response headers arrive from upstream.
- `$upstream_response_time`: time to receive the upstream response, potentially recorded per attempt.

Values like `-` can appear when no upstream was contacted, data didn't arrive yet, or certain errors occurred; **never conclude "the request never reached the app" from `-` alone**.

### 5.1. Sample Log Readings

~~~text
# Case A: Gateway waited on app until timeout; cross-check error logs.
rid=diag-101 method=GET host=api.example.test uri="/api/v1/orders"
status=504 upstream_status="504" request_time=5.001
upstream_connect_time="0.002" upstream_header_time="-" upstream_response_time="5.000"

# Case B: App intentionally returned 503, gateway forwarded it.
rid=diag-102 method=GET host=api.example.test uri="/api/v1/orders"
status=503 upstream_status="503" request_time=0.025
upstream_connect_time="0.001" upstream_header_time="0.020" upstream_response_time="0.020"

# Case C: Failed to connect upstream; gateway returned 502.
rid=diag-103 method=GET host=api.example.test uri="/api/v1/orders"
status=502 upstream_status="502" request_time=0.003
upstream_connect_time="-" upstream_header_time="-" upstream_response_time="0.001"
~~~

These log lines are **illustrative scenarios**, not guaranteed verbatim across all Nginx/ingress versions. For Case A, check Nginx error logs for `upstream timed out (...) while reading response header from upstream`. For Case C, look for `connect() failed (111: Connection refused) while connecting to upstream` or OS equivalents—never assume "the app doesn't exist" before inspecting Service endpoints and TLS.

### 5.2. Proxy Timeout Phases

~~~nginx
location /api/ {
    proxy_pass http://orders_backend;

    proxy_connect_timeout 2s;
    proxy_send_timeout 10s;
    proxy_read_timeout 5s;
}
~~~

- `proxy_connect_timeout`: caps time to open an upstream connection; does not cover DNS/TLS or end-to-end client deadlines.
- `proxy_send_timeout`: timeout **between consecutive writes** when sending the request upstream; not a total upload duration limit.
- `proxy_read_timeout`: timeout **between consecutive reads** waiting for upstream response data; not an absolute ceiling on streaming responses that drip bytes periodically.

Thus, a slow stream emitting bytes intermittently can run longer than 5 seconds under `proxy_read_timeout 5s`, whereas a non-streaming request silent for 5 seconds triggers `504`. Across **multi-layer proxies**, every layer enforces its own timeouts—inspect all configs, not just one Nginx block.

Do not "fix" `504` by immediately bumping `proxy_read_timeout` from 5 seconds to 5 minutes. Holding connections longer inflates pending queues, saturates pools, and prolongs user-facing hangs. Know the product deadline, p95/p99 latency, app response behavior, and real causes like DB locks or slow dependencies.

### 5.3. Proxy Retries Can Duplicate POSTs

Nginx can retry another upstream under `proxy_next_upstream` and retry limits. Defaults and eligible conditions depend on config/module/version; **never assume gateways always retry 502/503/504 or never retry POST**.

A config line like:

~~~nginx
# POLICY ILLUSTRATION ONLY; do not copy blindly for write APIs.
proxy_next_upstream error timeout http_502 http_503 http_504;
proxy_next_upstream_tries 2;
~~~

must be evaluated alongside HTTP method, whether body bytes were already transmitted, buffering, and Nginx's non-idempotent retry rules. Even if the gateway doesn't retry, **client SDKs and service meshes** may still retry. Audit total actual attempts and require `Idempotency-Key` on write operations.

## 6. Kubernetes Ingress, Services, and "No Healthy Upstream"

In Kubernetes, Ingress/Gateway targets a Service, which routes to EndpointSlices/Pod IPs. When `502/503/504` strikes, check in order:

1. Does the Ingress rule/host/path select the right backend Service?
2. Do Service `port`/`targetPort`, HTTP/HTTPS protocol, and EndpointSlices point to live Pods/ports?
3. Are Pods **Ready**, or are containers restarting, CrashLooping, OOMKilled, or listening on the wrong port?
4. Did the Ingress controller pick up new endpoints post-rollout, or do canary/routes point to an old version?
5. Are NetworkPolicies, firewalls, service meshes, TLS SNI, or upstream schemes blocking traffic?
6. Did the backend actually receive the request (inbound trace/log), or only health probes?

Diagnostic commands for authorized cluster environments:

~~~bash
kubectl -n api get ingress
kubectl -n api describe ingress orders-api
kubectl -n api get service orders-service
kubectl -n api get endpointslice -l kubernetes.io/service-name=orders-service
kubectl -n api get pods -l app=orders-api -o wide
kubectl -n api describe pod <pod-name>
kubectl -n api logs <pod-name> -c <container-name> --since=10m
~~~

`<pod-name>` and `<container-name>` are placeholders. There is no single fixed HTTP status for "Service has no endpoints": ingress-nginx, cloud load balancers, and service meshes can return `502`, `503`, or another response. **Read the specific controller's logs** to confirm.

### 6.1. Readiness, Liveness, and Rolling Deployments

A Spring Boot deployment may expose Actuator health probes:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health

server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
~~~

Example Kubernetes probes when Actuator shares the main port and root context:

~~~yaml
readinessProbe:
  httpGet:
    path: /actuator/health/readiness
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3
livenessProbe:
  httpGet:
    path: /actuator/health/liveness
    port: 8080
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
~~~

Paths and timings are **illustrative only**. If `server.servlet.context-path` or a separate management port is configured, adjust probe paths accordingly. Readiness removes a Pod from receiving new traffic until ready; liveness restarts a wedged process. **Avoid letting transient DB/Redis blips fail liveness across all replicas**, triggering mass restarts and prolonging outages. During scale-in, coordinate readiness, `preStop` hooks if used, graceful shutdown, and `terminationGracePeriodSeconds` because endpoint propagation is not instantaneous.

A Ready Pod returning `503` can indicate application overload, an open circuit breaker, or a failing shared dependency. Conversely, missing endpoints do not prove Spring code is broken: it can simply be a wrong probe path, ongoing rollout, or mismatched label selector.

### 6.2. Wrong HTTP/HTTPS Scheme and Upstream TLS

If the gateway connects over `http://service:8080` while the backend expects TLS (or vice versa), proxies see connection resets or invalid headers and typically return `502`. When using HTTPS upstream, verify CA trust, certificates, hostname/SNI, mutual TLS, and service-mesh policies. Never disable TLS verification just to "make requests pass"—that is a dangerous security change that masks misconfiguration.

## 7. Spring Boot: Intentional 503 vs. Exception 5xx

A `@RestControllerAdvice` can return `503` when a dependency is unavailable or when the app sheds load under saturation. In that case, the gateway **simply forwards** the response; the client sees `503`, while the root cause lies in the DB, broker, or provider.

Example mapping an application-classified exception:

~~~java
@RestControllerAdvice
public class DependencyErrors {

    @ExceptionHandler(UpstreamUnavailableException.class)
    public ResponseEntity<ProblemDetail> unavailable(
            UpstreamUnavailableException exception) {
        ProblemDetail problem = ProblemDetail.forStatus(
            HttpStatus.SERVICE_UNAVAILABLE);
        problem.setTitle("Service temporarily unavailable");
        problem.setDetail("Unable to complete the request at this time.");
        problem.setProperty("code", "DEPENDENCY_UNAVAILABLE");

        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
            .header(HttpHeaders.RETRY_AFTER, "3")
            .contentType(MediaType.valueOf("application/problem+json"))
            .body(problem);
    }
}
~~~

`UpstreamUnavailableException` is an application-defined exception; full class definitions and mappings are omitted. `Retry-After: 3` is valid only when the service has a reasoned basis for that retry hint—never attach it blindly to every error. RFC 9457 `ProblemDetail` provides stable error payloads, yet must never leak tokens, internal hostnames, SQL, stack traces, or raw upstream bodies publicly.

### 7.1. Should Dependency Failures Map to 502, 503, or 504?

There is no rule that "if a provider returns 503, the API must return 503". It depends on the API's role:

| Scenario | Reasonable strategy | Notes |
| --- | --- | --- |
| API acts as gateway to upstream, receives protocol-invalid response | `502 Bad Gateway` | Keep public error codes stable; don't leak upstream internals |
| API acts as gateway, upstream wait expires | `504 Gateway Timeout` | Use only when semantically accurate; clients still need idempotency |
| API cannot fulfill business operation because essential dependency is down | `503 Service Unavailable` | Signals this service itself cannot serve requests right now |
| Domain error like "insufficient stock" | `409 Conflict` per contract | Do not confuse with infrastructure outage |
| Invalid client payload | `400` or `422` per contract | Never turn verified input errors into `502/503` |
| Config error / unexpected bug | `500 Internal Server Error` | Alert and fix root cause; avoid masking as `503` |

Define an explicit **error taxonomy** and consistent HTTP mapping in OpenAPI/Problem Details, separating fixable client mistakes, resource state conflicts, and temporary unavailability. If an API is not actually acting as a gateway, mapping a dependency timeout to `503` often makes more sense than `504`—what matters is a clear, evidence-backed contract.

### 7.2. Thread Starvation, DB Pools, GC, and Slow Dependencies

Spring Boot can stall before emitting any response due to:

- Tomcat worker threads blocked waiting on JDBC or HTTP clients, leaving zero slots for new requests;
- HikariCP `active=max`, `pending>0`, connection acquire timeouts from slow queries or long transactions;
- SQL locks, deadlocks, missing indexes, or transactions holding DB connections across external API calls;
- Exhausted HTTP client pools, DNS/TLS/connect/read timeouts;
- Saturated executor queues blocking or rejecting tasks;
- Stop-the-world GC pauses, CPU throttling, memory pressure/OOM;
- WebFlux event loops blocked by JDBC or synchronous calls.

A gateway `504` can fire **before** the app logs an exception because the app is still stuck processing. Always inspect latency and saturation metrics alongside stack traces.

| Metric | Signal | Next step |
| --- | --- | --- |
| `http.server.requests` p95/p99 and 5xx | API latency/errors from Spring's perspective | Did requests reach the app, or did gateway rewrite statuses? |
| Tomcat busy/current/max threads | Request workers saturated | Thread dump, DB/HTTP waits, GC |
| Hikari active/max/pending/acquire | DB connection pool pressure | Slow SQL, locks, transactions, leaks |
| HTTP client latency / pending connections | Slow HTTP dependency | Provider logs, timeouts, retries, DNS/TLS |
| Executor active/queued/rejected | Task queue overloaded | Overload policy, job age, worker throughput |
| JVM GC pauses, allocation, CPU | JVM stalled or resource-starved | JFR, heap, container limits, CPU throttling |
| Broker lag / oldest outbox age | Async work stalled | Consumers/backlog/retries/DLQ; don't infer completion from `202` |

Never "increase Tomcat `maxThreads`" while HikariCP is starving for connections: that just lets more threads pile up waiting on the database, making overload worse.

## 8. Timeout Budgets from Client to Dependencies

Suppose:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant A as Orders API
    participant D as PostgreSQL
    participant S as Shipping provider
    C->>G: POST /orders
    G->>A: Forward
    A->>D: Transaction / query
    D-->>A: Result
    A->>S: GET /quote
    Note over A,S: Outbound read timeout/retry
    S-->>A: 503 or delayed response
    Note over C,G: Client/gateway have independent deadlines
    A-->>G: 201 / Problem Details if budget remains
    G-->>C: Response if client still waiting
~~~

**Deadline** is the maximum end-to-end completion time for the use case; **per-hop timeouts** bound individual connect/read/acquire steps. If every hop allows 10 seconds with two retries, total runtime exceeds the client's timeout long before finishing.

Illustrative budget:

| Layer | Suggested limit in example | Meaning |
| --- | --- | --- |
| Client | 5 s total | Users will not wait forever; may time out even if server commits |
| Gateway overall budget | ~4.5 s | Leaves margin before client gives up |
| Application use-case deadline | ~4 s | Leaves room to map errors and send response |
| Outbound dependency | 1 s per attempt, max 2 attempts | Retries + backoff must fit inside remaining deadline |
| DB acquire / query | Smaller than remaining budget | Must not monopolize the request; test real DB cancellation |

These numbers are **not universal defaults**—calibrate against SLOs, p99, traffic, network RTT, and hop counts. Gateways may only expose idle/read timeouts rather than a true overall deadline; distinguish those in real configurations. Systems without retries allocate budgets differently.

### 8.1. Why Increasing Timeouts Often Fails to Fix 504

If a DB query holds a lock for 30 seconds, raising the gateway read timeout from 5s to 60s holds every worker and connection 12x longer. Under sustained load, queues and pending connections balloon. If a dependency is down, waiting longer just drags out the failure.

Correct order: **measure root cause**, cap concurrency/queues, optimize queries or fix the dependency, set accurate per-hop timeouts, and align deadlines with observed behavior. Every retry needs bounded attempts and budgets to avoid multiplying load upstream.

### 8.2. Timeouts Never Cancel Already-Completed Side Effects

The most severe write-API failure mode:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant A as Replica A
    participant D as Database
    C->>G: POST /orders + Idempotency-Key: req-77
    G->>A: Forward
    A->>D: INSERT order + idempotency record
    D-->>A: COMMIT OK
    Note over G,A: Gateway deadline expires
    G-->>C: 504 Gateway Timeout
    A--xG: 201 arrives late; nobody listening
    C->>G: Retry POST with same key/payload
    G->>A: Forward to any replica
    A->>D: Read committed result by key
    D-->>A: Existing order
    A-->>C: Same result, no second order created
~~~

If the client sends a **different key** on retry, a second order can be created. If the gateway auto-retries `POST` without an idempotent backend, duplicates also occur. Conversely, a `502` from connection reset after a provider captured payment does not prove payment failed. Side effects like charges require idempotency keys/reconciliation per provider contract, not just local transactions.

### 8.3. Retry Contracts and `Retry-After`

Retry only when:

1. The failure is plausibly transient per contract and retrying can help.
2. The operation is safe or idempotency is enforced where side effects occur.
3. Overall deadline, attempt limits, and retry budgets still permit it.
4. Backoff + jitter are applied, honoring `Retry-After` if present, without creating retry storms.
5. Transaction state after a timeout is never assumed rolled back.

`Retry-After` can be seconds or an HTTP-date, and is not a guarantee the retry will succeed. `429` usually relates to quotas, `503` to overload/maintenance, while `502`/`504` normally lack reliable server-suggested retry intervals.

## 9. Instrumentation: Metrics, Traces, and Logs Must Correlate per Request

### 9.1. Correlation IDs and Trace Context

Pass a consistent `request ID` across gateway and app alongside standard trace propagation (`traceparent` per W3C Trace Context) where supported. Gateways must **enforce trust boundaries on incoming headers**: validate or mint fresh IDs rather than blindly trusting arbitrary values that risk log injection or label cardinality. Apps emit IDs in structured logs and response headers per policy.

Example timeline:

~~~text
12:00:00.000 ingress  rid=req-17  POST /api/v1/orders started
12:00:00.012 app      rid=req-17  controller entered  replica=v42-pod-3
12:00:00.045 app      rid=req-17  Hikari acquire wait started
12:00:04.501 ingress  rid=req-17  status=504 upstream_timeout
12:00:04.800 app      rid=req-17  transaction committed orderId=TEST-17
12:00:04.807 app      rid=req-17  attempt to write HTTP 201 failed/client gone
~~~

This timeline is **illustrative**—never put real IDs in public production logs. Looking at ingress alone suggests no order was created; looking at the app alone suggests the client got `201`. Both views are needed to know the business outcome. Sync clocks via NTP and distinguish wall-clock timestamps from monotonic durations; when traces are sampled, missing spans do not prove the request never ran.

### 9.2. Prometheus/Micrometer: Watch Every Layer

With Spring Boot Actuator/Micrometer and Prometheus registry, typical metrics (exact names/exporters depend on version) include:

- `http.server.requests`: app-level counts/durations/statuses/route templates; excludes requests stopped at the gateway.
- Outbound HTTP client metrics: latency, status, connect/read errors, retries, pending connections.
- `hikaricp.connections.active/pending/acquire/timeout`: DB pool saturation; verify exact names/tags on `/actuator/metrics` or `/actuator/prometheus`.
- JVM GC pauses, CPU, memory, executor saturation.
- Gateway metrics: `502`/`503`/`504` counts, upstream connect errors, timeouts, no healthy backends, queue waits.

Example PromQL for **HTTP 5xx observed by Spring itself**:

~~~promql
sum(rate(http_server_requests_seconds_count{
  status=~"5.."
}[5m]))
~~~

Example 5xx percentage by app route:

~~~promql
sum(rate(http_server_requests_seconds_count{
  uri="/api/v1/orders",status=~"5.."
}[5m]))
/
clamp_min(sum(rate(http_server_requests_seconds_count{
  uri="/api/v1/orders"
}[5m])), 1e-9)
~~~

These queries **miss** `502`/`504` responses emitted entirely at the gateway before Spring responds. Build dashboards combining **gateway errors** and **application errors** alongside request rate, latency, pending DB connections, container restarts, downstream p95, CPU, and deployment markers. Never rely on a single aggregate 5xx chart without knowing which layer emitted it.

## 10. Three Short Runbooks by Status Code

### 10.1. 502 Bad Gateway

1. Confirm it is actually HTTP `502` (not just a client "network error").
2. Inspect gateway error/access logs for the request ID: `connect() failed`, `upstream prematurely closed connection`, `invalid header`, or TLS handshake?
3. Check upstream scheme/host/port, Service EndpointSlices, readiness, Pod restarts, listening ports, and TLS/mTLS.
4. If upstream received the request, check for app crashes/OOM, early socket closes, invalid headers, or intermediate pool/proxy drops.
5. Test direct backend status/response with the **same principal and path** in a test environment without bypassing security to draw conclusions.
6. Post-fix, re-verify via the public gateway; add connect-failure alerts and smoke tests if caused by rollout config.

Do not assume every `502` means "server is dead". A live process can still drop a connection mid-response due to exceptions, timeouts, shutdown, or another intermediate proxy.

### 10.2. 503 Service Unavailable

1. Compare `$status` and `$upstream_status`: did the app intentionally emit `503`, or did the gateway fail to route?
2. If the gateway emitted `503` pre-app, inspect ready endpoints, rollouts, ingress controller, circuit breakers, rate limits, and gateway policies.
3. If the app emitted `503`, inspect sanitized Problem Details/error codes, pool/thread saturation, and DB/broker/provider availability.
4. Verify `Retry-After`/overload policies are justified, client retries are bounded, and only safe/idempotent ops retry.
5. Fix the root cause: scale workers only if downstream has headroom, restore DB/providers, or roll back config—**never just bump threads/pools**.
6. Verify recovery via error rates, latency, pending/queue age, and job completion rates after `503`s clear.

`503` can be **intentional and well-designed** load shedding protecting the system. The goal is not eliminating all `503`s by accepting unbounded traffic only to let everything time out.

### 10.3. 504 Gateway Timeout

1. Identify which exact gateway deadline expired: connect, read, idle, or an outer proxy timeout.
2. Compare `request_time`, `upstream_connect_time`, `upstream_header_time`/response time, and app traces.
3. Locate where time went: DB acquire, SQL locks, HTTP dependencies, executor queues, GC, or streaming responses.
4. Audit the timeout budget across client → gateway → app → dependency, catching cases where outer deadlines are shorter than inner ones.
5. For `POST` or write operations, **check idempotency keys and transaction/side-effect records before retrying**.
6. Fix bottlenecks, cap concurrency/retry budgets, and tune timeouts only in line with SLOs; regression-test gateway timeouts and lost post-commit responses.

Never assume a transaction rolled back because the gateway closed the socket. Even for `202` async jobs, an HTTP timeout does not prove the job wasn't enqueued.

## 11. Testing with Java/Spring, WireMock, and Real Gateways

### 11.1. Controller Test for Error Mapping

At the MVC slice layer, verify service exceptions map to `503` Problem Details without spinning up DBs or proxies:

~~~java
@WebMvcTest(OrderController.class)
@Import(DependencyErrors.class)
class OrderUnavailableControllerTest {
    @Autowired MockMvc mvc;
    @MockitoBean OrderService orders;

    @Test
    void dependencyUnavailableMapsTo503() throws Exception {
        when(orders.preview(any()))
            .thenThrow(new UpstreamUnavailableException());

        mvc.perform(post("/api/v1/orders/preview")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.preview")))
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"skuId":"11111111-1111-4111-8111-111111111111",
                     "quantity":1}
                    """))
            .andExpect(status().isServiceUnavailable())
            .andExpect(header().string("Retry-After", "3"))
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.valueOf("application/problem+json")))
            .andExpect(jsonPath("$.code")
                .value("DEPENDENCY_UNAVAILABLE"));
    }
}
~~~

This is a **test skeleton**: it assumes `OrderController`, `OrderService.preview`, DTOs, Spring Security rules, and exceptions exist; imports are omitted. `@MockitoBean` targets Spring Framework 6.2+/Boot 3.4+; older Boot 3 projects use `@MockBean`. `with(jwt())` mocks a principal **without verifying JWT signature/issuer/audience**. Controller tests prove HTTP contracts, **not** real dependency outages or ingress routing.

### 11.2. Integration Tests with Dependency Fault Injection

Use WireMock/MockWebServer as an **HTTP dependency** returning sequences of faults:

| Mock response | Verify at API | Also observe |
| --- | --- | --- |
| `200` valid JSON | API returns expected data | Single normal request |
| `429` + `Retry-After` | Respects budget/policy, no tight retry loop | Attempt count and wait interval |
| `503` a few times then `200` | Bounded GET retry if contract allows | Call count / overall deadline |
| Sustained `503` | API fails with stable error, no infinite loop | Circuit breaker / rejection counters |
| Response delay exceeding read timeout | HTTP client throws timeout and app maps intentionally | No leaked threads/connections |
| Connection reset post-send | Does not assume upstream `POST` failed | Idempotency / reconciliation |
| Corrupted HTTP body/headers | Classified as protocol/contract error | No raw upstream response leaked |

WireMock example:

~~~java
shipping.stubFor(get(urlPathEqualTo("/v1/quotes"))
    .willReturn(aResponse()
        .withStatus(503)
        .withHeader("Retry-After", "2")));

shipping.stubFor(get(urlPathEqualTo("/v1/slow-quotes"))
    .willReturn(aResponse()
        .withStatus(200)
        .withFixedDelay(2000)
        .withHeader("Content-Type", "application/json")
        .withBody("""
            {"fee":25000,"currency":"VND"}
            """)));
~~~

Assumes a WireMock server `shipping` and Spring HTTP client configured with its base URL. Test against real `RestClient`/`WebClient` timeouts rather than mocking Java client methods. Exact status mappings depend on adapter policies—never assume every upstream `503` must pass straight through as `503`.

### 11.3. Gateway Timeouts Differ from Client Timeouts

`MockMvc` runs in-memory inside Spring and **never traverses sockets or gateways**, so it cannot prove Nginx emits `504`. HTTP E2E tests should:

1. Start the real app on a test port or container with an endpoint/dependency configured for controlled delay in test mode.
2. Start the gateway with a timeout **shorter than** the app delay and valid routing.
3. Call through the public/staging gateway, asserting `504` or the proxy's configured timeout status.
4. Correlate upstream request logs, request ID, and DB state after the app finishes.
5. Re-run with the app finishing faster than the gateway timeout to verify normal success.
6. Verify client retries with the same `Idempotency-Key` **produce no second side effect**.

Never use production to deliberately trigger `504`s with lock-holding requests. Use small workloads, bounded durations, cleanup, and isolated test resources. Proxies map statuses differently—assert **your deployed gateway's contract**, not assumptions.

### 11.4. Testing Readiness and Deployments

In an isolated Kubernetes environment, test:

- Zero Ready Pods: gateway responds stably per policy without hanging forever.
- App starting up: readiness blocks traffic until initialized.
- Pod restart: backend endpoints update; in-flight requests follow safe retry policy.
- N/N+1 rollout: both versions honor health and routing contracts without random `5xx`.
- Small HikariCP pool + simulated slow SQL: watch pending/timeouts and separate app `503` from proxy `504`.
- Dependency down: API fails safely with accurate error codes and circuit-breaker metrics.

Kill Pods or disrupt traffic only in authorized clusters; never tweak production liveness/readiness just to simulate faults.

## 12. Sample Incident: 504 After Order Already Created

**Symptom:** Client `POST /api/v1/orders` with `Idempotency-Key: "checkout-17"` gets `504` after ~4.5 seconds. The user clicks "Retry" and two orders appear.

**Evidence to gather:** Gateway shows `request_time≈4.5` and `upstream_status=504`; app trace shows the first DB transaction committed at ~4.8 seconds; the second request carried a brand-new key because the UI generated a fresh key per click. This proves a gateway response timeout **does not roll back** writes.

**Root-cause hypothesis:** App slowed down waiting on DB connections/SQL locks or a dependency; gateway deadline was shorter than processing; UI/API idempotency policy failed to preserve the same key across retries of one operation. Confirm via actual metrics/traces instead of timestamps alone.

**Principled fix:** Persist transaction/idempotency records in a shared store with unique constraints, keep one key per order intent, replay committed results on retry, size timeout budgets with margin, and eliminate bottlenecks. For downstream payments, enforce provider idempotency or reconciliation. Add tests for "commit followed by lost response", concurrent duplicates, and UI handling of ambiguous outcomes instead of allowing unchecked resubmissions.

**Verification criteria:** With the same key/payload, even across different replicas after a gateway timeout, only one order/reservation exists, its result is queryable, and logs leak no sensitive data.

## 13. Practice Exercises

**Exercise 1 — Distinguishing Statuses.** Three incidents occur: (a) Nginx cannot connect to Tomcat's port, (b) Spring intentionally returns `503` Problem Details because a dependency is down, (c) Nginx times out waiting for response headers. Predict possible HTTP statuses, and list **evidence to collect** proving response origin rather than assuming one status per error.

**Exercise 2 — Reading Access Logs.** Gateway logs `status=504, upstream_connect_time=0.002, upstream_header_time=-, upstream_response_time=5.000`; app logs show the request entered and Hikari pending spiked. Build the timeline, three root-cause hypotheses, metrics/traces to inspect, and why raising `proxy_read_timeout` alone is wrong.

**Exercise 3 — Timeout Budget.** Client timeout is 6s, gateway read timeout is 4s, and the API calls two dependencies each doing 3 retries × 2s plus backoff. Show why the budget is impossible; design an overall deadline, per-attempt timeouts, max attempts, and DB timeouts so the API terminates cleanly. Explain how `proxy_read_timeout` behaves on streaming responses.

**Exercise 4 — 503 During Rollouts.** Kubernetes Ingress returns errors when 0 Pods are Ready. Inspect readiness endpoints, Service selectors/EndpointSlices, `targetPort`, and rolling updates. Propose ways to eliminate downtime and distinguish "no backends" `503` from "app busy" `503`.

**Exercise 5 — Retries and Double Charges.** Provider `POST /v1/charges` captured money before resetting the connection; the client got gateway `502`. Design `Idempotency-Key` or reconciliation APIs; test sending the same key with a different payload and explain why blindly rotating keys on retry is unsafe.

**Exercise 6 — WireMock + Spring.** Configure WireMock to return `429 Retry-After`, `503`, and 2s delays; configure `RestClient`/`WebClient` with bounded timeouts and retries. Assert call counts, deadlines, public responses, and that no order is created when quote lookup fails before the transaction.

**Exercise 7 — E2E and Telemetry.** Run an isolated API behind an Nginx gateway. Force the app to take longer than the gateway deadline yet still commit a row. Verify gateway `504`, app commit, and same-key replay causing zero duplicates. Build a dashboard with gateway `502/503/504`, app p95/5xx, Hikari pending, outbound timeouts, and Pod readiness.

**Exercise 8 — Write a Runbook.** Draft a one-page runbook for "503 spike after deploy": triage, request ID/timing evidence, isolating status origin, store/dependency/ready-endpoint causes, rollback criteria, recovery checks, and log-redaction security bounds.

### Evaluation Criteria

Solutions pass when they: (1) separate HTTP status from root cause and business outcome; (2) trace the failing hop via logs/timings/traces; (3) align timeouts to bounded budgets; (4) never assume timeouts roll back DB transactions or provider side effects; (5) respect idempotency on retries; (6) cover MVC, HTTP dependency, and real gateway tests; and (7) troubleshoot without leaking secrets, disabling TLS/auth, or generating hazardous production load.

## 14. 502/503/504 Handling Checklist

- [ ] Verified the client received a real HTTP status rather than DNS/TLS/TCP/`curl` timeouts.
- [ ] Recorded method, public URL, timestamp, request ID/trace ID, and involved version/instance.
- [ ] Separated gateway-emitted statuses from app-emitted statuses using `$status`/`$upstream_status` + logs/traces.
- [ ] Identified the exact failing hop: gateway→app, app→DB, app→HTTP dependency, or worker/broker.
- [ ] Understood Nginx connect/read/send timeouts as per-phase limits rather than always total deadlines.
- [ ] Checked Kubernetes Ingress/Service/EndpointSlices, readiness, ports, TLS/mTLS, and rollout state.
- [ ] Correlated Spring threads/executors, Hikari pools, DB locks/slow SQL, outbound HTTP clients, and JVM/GC as needed.
- [ ] Ensured app error taxonomy/Problem Details leak no tokens, internal hosts, stack traces, or raw provider bodies.
- [ ] Paired intentional overload `503`s with bounded queues/retry policies instead of accepting unbounded load.
- [ ] Verified `POST` commits and idempotency records before retrying; reconciled external provider side effects.
- [ ] Confirmed client/gateway/app/dependency timeouts and retry budgets fit within the product deadline.
- [ ] Added WireMock/MockMvc/E2E tests covering `502/503/504` by origin, readiness, and post-commit response loss.
- [ ] Maintained dashboards, alerts, rollback plans, and runbooks without disabling TLS/auth or causing production faults.

**Conclusion:** `502`, `503`, and `504` are valuable signals, **not root-cause diagnoses**. Trace every request hop-by-hop to determine who generated the response, which connection or dependency stalled, and whether business data committed. Combining gateway logs, Spring metrics/traces, timeout budgets, and idempotency lets operations restore APIs without turning transient infrastructure blips into data corruption or retry storms.
