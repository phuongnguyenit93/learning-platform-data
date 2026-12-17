# Logging Redacted Method, Host, Status, Duration, and Errors

## 1. Why Does an HTTP Client Need Logs Detailed Enough to Diagnose Without Leaking Data?

This lesson belongs to the **Request Observability** chapter in the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The module focuses on designing reliable HTTP clients for service-integration applications: URIs, headers, methods, responses, authentication, timeouts, retries, connection pooling, error handling, and abnormal network testing.

Suppose Order Service calls Inventory API to reserve stock before creating an order. When the partner slows down, engineers need to know:

- Which **method** the request used: GET, POST, PUT, PATCH, or DELETE?
- Which **host or upstream service** was called?
- Which **HTTP status** was received: 200, 404, 429, 503... or was no response received at all?
- How much **duration** was spent at which layer, in milliseconds?
- If it failed, did the error fall into **DNS, TLS, connect timeout, read timeout, reset, pool timeout, decoding, or business validation**?
- Which operation/trace did the request belong to, was it **retried**, and which attempt number was it?

However, logging a raw HTTP request/response can contain:

```http
POST /v1/customers/cus-817/orders?access_token=secret&email=an@example.com HTTP/1.1
Host: partner.example.net
Authorization: Bearer eyJ...
Cookie: session=...
X-Api-Key: secret
Content-Type: application/json

{"customerId":"cus-817","phone":"+8490...","cardNumber":"..."}
```

**If you log requests and responses verbatim, your observability pipeline becomes a leak vector for tokens, cookies, PII, payment data, or sensitive IDs.** Useful diagnostic logs do not need those values.

### Learning Objectives

After this lesson, you can:

1. Design **structured logs** containing `method`, `host/service`, `status`, `duration_ms`, `error_category`, and safe correlation identifiers.
2. Separate **error HTTP statuses** from **pre-response transport errors** instead of writing fake statuses like `0` or `500` for network timeouts.
3. Define timing scopes: pool wait, connect, headers receive, body read, decode, full operation, and retries.
4. Log method/host in a controlled way without accidentally logging raw URLs/queries, userinfo, or tenant data.
5. Apply **allowlists of permitted log fields** and **redaction at the source**, rather than relying solely on post-hoc regex scrubbing.
6. Integrate safe logging/observation into JDK `HttpClient`, Spring `RestClient`, and `WebClient`.
7. Separate per-attempt logs from whole-operation logs, combining tracing/metrics without duplication or high-cardinality labels.
8. Test with fake payloads and tokens to prove zero secrets leak across successes, 4xx/5xx, exceptions, retries, and cancellations.

**Scope:** Java 17+, SLF4J 2.x, and Spring Framework 6.x / Spring Boot 3.x serve as examples. Always inspect actual versions, request factories/connectors, interceptors, and observability instrumentation. This lesson covers **outbound HTTP clients**; inbound access logs on reverse proxies or API gateways carry additional policies.

## 2. Logging an Outbound Call: Which Fields Are Essential?

Desired normalized JSON event example:

```json
{
  "event": "outbound_http_attempt",
  "service": "order-service",
  "peer_service": "inventory-api",
  "peer_host": "inventory.partner.example",
  "method": "POST",
  "route": "/v1/reservations",
  "http_status": 503,
  "duration_ms": 783,
  "outcome": "http_error",
  "error_category": "http_5xx",
  "attempt": 2,
  "trace_id": "4b8f1c0e8c7a46efb1d23316a39a58cb",
  "span_id": "5eb1a47d3b825c61"
}
```

This is illustrative data, not captured from a live environment. A good log event is **machine-queryable, keeps metrics low-cardinality, and contains zero sensitive data**.

| Field | Meaning | Safety rule |
|---|---|---|
| `event` | Event type, e.g. `outbound_http_attempt` | Fixed value from controlled list |
| `service` | Service issuing the request | Internal configured name, never user input |
| `peer_service` | Logical partner/integration name | Controlled alias, e.g. `inventory-api` |
| `peer_host` | Target host | Only from trusted host allowlist/registry, or replaced by alias |
| `method` | HTTP method | Restricted to valid HTTP methods, never arbitrary payload strings |
| `route` | Stable route template | Use `/orders/{id}`, never raw path with IDs |
| `http_status` | Actual HTTP status if received | `null` / `not_received` when no response arrived |
| `duration_ms` | Duration of the measured scope | Must clarify headers-only vs. full operation |
| `outcome` | `success`, `http_error`, `transport_error`, `cancelled`... | Unified taxonomy |
| `error_category` | Normalized error group | Never log raw exception messages or bodies |
| `attempt` | Attempt ordinal | From retry policy, not inferred by counting logs |
| `trace_id`, `span_id` | Trace correlation | Generated per tracing spec, never business IDs |
| `operation` | Business action: `reserve_inventory` | Fixed catalog, never arbitrary strings |
| `retryable` | Does policy consider it retriable? | Distinguish from “actually retried” |
| `timeout_phase` | `pool_acquire`, `connect`, `response`, `body` | Record only with transport evidence |
| `bytes_in`, `bytes_out` | Data size | Byte counts only, never payload content |

### 2.1. Method and Host Must Be Separated from Raw URLs

The following log is **bad**:

```text
Calling https://api.partner.example/customers/cus-817?email=an@example.com&token=secret
```

The following log is useful with far lower leakage risk:

```text
method=GET peer_service=customer-api peer_host=api.partner.example
route=/customers/{id} outcome=success http_status=200 duration_ms=92
```

Risk does not stop at query strings. URLs can also contain **userinfo**, passwords in the authority, opaque identifiers in paths, signed URLs, and access tokens in fragments or path segments. If URIs are constructed from caller input, the host itself may hold untrusted data or internal hostnames that should never enter telemetry.

**Preferred approach:** `peer_service` and `route` come from application-controlled configuration and URI templates. When actual `peer_host` is needed, log only the canonicalized host validated against an allowlist—never `URI.toString()`.

### 2.2. Which Host Is Actually Being Logged?

In apps using DNS, proxies, service discovery, and load balancers, “host” can mean several things:

- **Logical service ID:** `inventory-service` in service discovery.
- **URI authority host:** `inventory.partner.example` in the request URL.
- **Resolved IP/endpoint:** concrete IP address after DNS/LB.
- **Proxy host:** egress proxy or service mesh gateway.
- **TLS SNI/certificate name:** peer identity used for HTTPS.

Never label a `proxy_address` or `resolved_ip` as `peer_host` without making it explicit. When logging host, know whether it is captured **before or after** redirects or load balancing. In many architectures, service alias + allowlisted host suffice for troubleshooting; concrete IPs belong in controlled network/trace telemetry rather than every application log.

### 2.3. Use Meaningful `null` Instead of Fake Codes

Two cases:

```json
{"event":"outbound_http_attempt","http_status":503,"outcome":"http_error"}
```

```json
{"event":"outbound_http_attempt","http_status":null,"outcome":"transport_error","error_category":"connect_timeout"}
```

First case: server/proxy returned HTTP 503 and the client **received a status**. Second case: the client **never received a valid HTTP response**. Never assign 500, 408, or 504 to socket errors. A gateway might translate a network failure into 502/503/504 at another hop, but that is the HTTP status returned by **that hop**, not directly by the Partner.

## 3. Logs Have a Different Purpose from Metrics and Traces

Three complementary telemetry signals:

| Signal | Best used for | Example |
|---|---|---|
| **Logs** | Investigating a specific event/request, reason, and context | `trace_id`, `error_category`, `attempt` |
| **Metrics** | Measuring trends, SLOs, and alerts across total requests | p95 duration, error rate, retries, pool pending |
| **Traces** | Following execution paths across services/operations | Inbound checkout span → outbound inventory span |

If every request writes `INFO` logs with full stack traces and raw bodies, log volume explodes during partner outages. With aggregate metrics alone, engineers struggle to locate affected individual requests. Combine **low-cardinality metrics + structured logs + distributed traces** with proper sampling and retention.

Example design:

- Metrics count `http_client_requests_total` by service alias, method, route template, status class, and outcome.
- Histograms record `http_client_duration_seconds` with SLO-aligned buckets.
- Trace spans attach non-sensitive status/error tags and correlation.
- Logs emit necessary events, sampling successes while retaining failures/slow calls per policy.

**Never put raw URLs, customer IDs, emails, order IDs, trace IDs, or exception messages into metric labels.** Each distinct value allocates a new time series, driving up cardinality and operational cost.

## 4. Choosing Duration Scope: Headers Are Not Always Full Body Completion

An “HTTP call duration” can stop at multiple milestones:

```mermaid
flowchart LR
    A[Start operation] --> B[Pool acquire]
    B --> C[DNS / connect / TLS]
    C --> D[Send request]
    D --> E[Receive headers]
    E --> F[Read response body]
    F --> G[Decode + validate]
    G --> H[Business handling]
    H --> I[Operation complete]
```

Define each clock explicitly:

| Metric / log field | Starts | Ends |
|---|---|---|
| `pool_acquire_ms` | Wait for connection starts | Connection granted or timed out |
| `connect_ms` | Connection establishment starts | Connect/TLS completes per instrumentation |
| `time_to_headers_ms` | HTTP attempt starts | Response headers/status received |
| `body_read_ms` | Consuming response body starts | Body complete/error/cancel |
| `http_exchange_ms` | HTTP attempt starts | Per instrumentation contract: headers or full body |
| `decode_ms` | Parse/decode starts | Valid DTO/object or error |
| `operation_duration_ms` | Integration business logic starts | Final result or failure |
| `retry_delay_ms` | Backoff wait starts | Next attempt starts |

### 4.1. Use a Monotonic Clock for Elapsed Time

Do not compute elapsed durations by subtracting two `Instant.now()` calls when precise execution timing matters. Wall clocks can jump under NTP or manual adjustments. Use `System.nanoTime()`:

```java
long started = System.nanoTime();
try {
    // Send HTTP request, process response.
} finally {
    long elapsedNanos = System.nanoTime() - started;
    long elapsedMs =
            java.util.concurrent.TimeUnit.NANOSECONDS
                    .toMillis(elapsedNanos);
}
```

`nanoTime()` measures **in-process elapsed duration**, not timestamps to store and subtract across two hosts. Logging frameworks automatically attach wall-clock timestamps separately; never confuse timestamps with elapsed durations.

Sub-millisecond durations truncate to 0 ms. If short tail latencies matter, retain `duration_ns` or `duration_seconds` in suitable precision and format only for display; never invent artificial precision.

### 4.2. Streaming Changes What “Completed” Means

With JDK `BodyHandlers.ofInputStream()`, `send()` can return as soon as headers/stream arrive, before the caller finishes reading. Logging duration around `send()` usually captures time to obtain the response/stream, **not the time to download 2 GB**.

With a Spring `RestClient` interceptor, timing around `execution.execute(...)` reflects when the transport returns `ClientHttpResponse`, which may precede upper-layer body consumption.

With `WebClient`, a filter around `next.exchange(request)` may only cover until `ClientResponse`, **excluding body decoding or streaming**. To measure full-body duration, place the timer at the body-consumption boundary and handle completion, error, and cancellation.

### 4.3. Retries Require at Least Two Views

One operation calls Partner across three attempts:

```text
attempt=1: connect_timeout 350 ms
backoff:  120 ms
attempt=2: HTTP 503       480 ms
backoff:  250 ms
attempt=3: HTTP 200       420 ms
decode:    40 ms

operation_duration ≈ 1660 ms (excluding other overhead)
```

Logging only the third attempt (420 ms) misrepresents user latency. Logging only the 1,660 ms total hides partner timeouts and retry counts.

Separate:

- **Attempt event:** method, host, status/error category, and duration per attempt.
- **Logical operation event:** business operation, total elapsed, attempt count, final success/failure, deadline/cancellation.
- **Trace spans:** parent operation span and child client attempts when tracing design permits.

Never write 4–5 redundant logs with the same event name and accidentally count failures multiple times. Define measurement and counting units explicitly.

## 5. Redaction Policy: Allowlist Data Instead of Trying to Scrub Everything with Regex

**Redaction** removes or masks data forbidden from telemetry. The strongest HTTP client logging policy is **never collecting sensitive values in the first place**.

### 5.1. Data Never Logged by Default

| HTTP location | Sensitive examples | Policy |
|---|---|---|
| Request headers | `Authorization`, `Proxy-Authorization`, `Cookie`, `X-Api-Key` | Never log values |
| Response headers | `Set-Cookie`, detailed auth challenges, signed URLs | Never log raw values |
| Query params | `access_token`, `code`, `sig`, `email`, `password` | Never log raw query strings |
| Path | `/customers/{customerId}`, reset tokens, session IDs | Log template, never raw ID/path |
| Request body | Username, address, password, card number, business secrets | Never log raw body |
| Response body | Access/refresh tokens, PII, health records, error details | Never log raw body |
| Exception | URL, endpoint, header, body inside `getMessage()` | Log error category / sanitized metadata only |
| Stack trace | Raw URI and payload inside wrapped exceptions | Restrict access; never log in full by default |
| Redirect | `Location` with token/signed URL | Never log raw redirect target |
| TLS/network | Sensitive certificate subjects/hosts | Log strictly necessary details under access control |

Even `X-Request-Id` and `traceparent` must be checked for format, length, and trusted origin when arriving from upstream. Never let callers inject newlines or malicious JSON into logs disguised as a “correlation ID”.

### 5.2. Data That Should Be Logged

- Method from known HTTP methods.
- Upstream service alias and allowlisted host.
- Fixed route template or operation name.
- Actual HTTP status code, or `null` when no response arrived.
- Duration, attempt index, outcome, and error category.
- Tracing-managed trace/span IDs.
- Byte counts in/out, if measured safely.
- **Quantitative** rate-limit info such as retry delay, without logging raw headers that could carry unexpected strings.

Define a **log data contract** just like an API contract: allowed fields, sources, read permissions, retention period, and forbidden fields.

### 5.3. When You Genuinely Must Debug a Payload

Prefer:

1. Reproducing locally with test fixtures containing synthetic data.
2. Using correlation IDs to inspect traces and metrics.
3. Increasing log verbosity **for event metadata** first, not raw bodies.
4. For severe incidents requiring content inspection, use an approved debug workflow: minimal scope, strict access control, short expiration, tested redaction, and audit trail.
5. Never allow an unrestricted `logEverything=true` toggle in production.

Regex scrubbers hunting for `Bearer ...` cannot catch every token variant, XML/JSON escaping, path secrets, Base64 blobs, or custom headers. **Keeping bodies and raw headers out of the logger** beats trying to sanitize them afterward.

## 6. A Safe and Useful Error Taxonomy

Never log `exception.getMessage()` as a default field: HTTP client exception messages often embed full URLs, sensitive hostnames, or response bodies.

Design a stable error category set:

| Error category | Situation | `http_status` |
|---|---|---|
| `dns_failure` | Hostname resolution failed | `null` |
| `connect_timeout` | Connection did not establish in time | `null` |
| `connect_failure` | Connection refused / unreachable | `null` |
| `tls_failure` | TLS handshake / certificate validation error | `null` |
| `pool_acquire_timeout` | Timed out waiting for pooled connection | `null` |
| `response_timeout` | Response not received in time | `null`, unless status already arrived |
| `body_read_error` | Stream read failed after receiving headers | Received status if available |
| `connection_reset` | Peer closed/reset unexpectedly | With or without status |
| `http_4xx` | Server returned 4xx | 400–499 |
| `http_5xx` | Server returned 5xx | 500–599 |
| `decode_error` | JSON/mapping error on body | Status may be 2xx |
| `contract_violation` | Missing/null/wrong-type field or business mismatch | Status may be 2xx |
| `cancelled` | Caller/operation cancelled | Status may or may not exist |
| `deadline_exceeded` | Operation exceeded business budget | Status may or may not exist |
| `unknown_client_error` | Unclassified error | Per received response |

**Not every exception identifies a single phase unambiguously.** For example, `SocketTimeoutException` can fire during connect or read depending on client/transport; only emit `connect_timeout` with transport class/phase evidence. When uncertain, emit `io_timeout`/`network_io` rather than misattributing the phase.

### 6.1. Are HTTP 4xx/5xx Always “Errors” in Logs?

HTTP 404 can be a normal business result for lookups; 409 can be an expected idempotent conflict to handle; 429 and 503 reflect server state. From the HTTP transport view, the client received a response, so logs still carry the actual `http_status`.

Do not log every 4xx at `ERROR` level. Classify thoughtfully:

- 2xx/3xx: normally `DEBUG` or sampled `INFO`.
- Expected lookup 404: `INFO`/`DEBUG` with outcome `not_found`.
- 429/503: rate-controlled `WARN`, since bursts can flood logs.
- Persistent/anomalous 5xx: alert via metrics/traces, with sampled/aggregated log events.
- Security/contract failures: `WARN` or `ERROR` by severity, without sensitive payloads.

Log levels depend on SLOs, business semantics, and threat models—not HTTP status class alone.

### 6.2. Do Not Log Duplicate Stack Traces at Every Layer

Avoid printing the same stack trace in the HTTP interceptor, retry layer, service layer, and global exception handler. That multiplies log volume and risks leaking raw URIs/PII repeatedly.

A clean strategy:

- At **transport attempt**: log safe metadata, error category, attempt, and duration.
- At **business boundary**: log final outcome with job/operation correlation without repeating raw error bodies.
- When stack traces are required: log once at a governed, redacted layer rather than dumping request/response payloads by default.


## 7. JDK HttpClient: Wrapper Logging Only Selected Metadata

JDK §HttpClient§ does not mandate SLF4J. Applications can wrap §send()§ to standardize logging.

The following pattern:

- Logs zero full URIs, bodies, headers, or exception messages.
- Logs method and host only after matching host against an **allowlist**.
- Logs real status code, or null when errors occur before a response.
- Uses §System.nanoTime()§ for elapsed time.
- Propagates exceptions and interrupts intact to the caller, **never swallowing errors**.
- Measures only until §send()§ returns; duration interpretation depends on the body handler.

§§§java
import java.io.IOException;
import java.net.ConnectException;
import java.net.URI;
import java.net.UnknownHostException;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.util.Locale;
import java.util.Set;
import java.util.concurrent.TimeUnit;
import javax.net.ssl.SSLException;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class LoggedJdkHttpClient {

    private static final Logger LOG =
            LoggerFactory.getLogger(LoggedJdkHttpClient.class);

    // In production, load from controlled integration configuration.
    private static final Set<String> APPROVED_HOSTS =
            Set.of("inventory.partner.example", "orders.partner.example");

    private final HttpClient client;
    private final String peerService;

    public LoggedJdkHttpClient(
            HttpClient client, String peerService) {
        this.client = client;
        this.peerService = peerService;
    }

    public <T> HttpResponse<T> send(
            HttpRequest request,
            HttpResponse.BodyHandler<T> bodyHandler)
            throws IOException, InterruptedException {

        long started = System.nanoTime();
        Integer httpStatus = null;
        String outcome = "unknown";
        String errorCategory = "none";

        try {
            HttpResponse<T> response =
                    client.send(request, bodyHandler);

            httpStatus = response.statusCode();
            outcome = httpStatus >= 400
                    ? "http_error" : "response_received";
            errorCategory = httpStatus >= 500
                    ? "http_5xx"
                    : httpStatus >= 400 ? "http_4xx" : "none";

            return response;
        } catch (HttpTimeoutException error) {
            outcome = "transport_error";
            errorCategory = "io_timeout";
            throw error;
        } catch (IOException error) {
            outcome = "transport_error";
            errorCategory = classifyIo(error);
            throw error;
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            outcome = "cancelled";
            errorCategory = "interrupted";
            throw error;
        } catch (RuntimeException error) {
            outcome = "client_failure";
            errorCategory = "client_runtime";
            throw error;
        } finally {
            long durationMs = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - started);

            LOG.info(
                "event=outbound_http_attempt peer_service={} "
              + "peer_host={} method={} http_status={} "
              + "duration_ms={} timing_scope={} outcome={} "
              + "error_category={}",
                peerService,
                safeHost(request.uri()),
                request.method(),
                httpStatus,
                durationMs,
                "send_return",
                outcome,
                errorCategory
            );
        }
    }

    private static String safeHost(URI uri) {
        String host = uri.getHost();
        if (host == null) {
            return "unknown";
        }
        String normalized = host.toLowerCase(Locale.ROOT);
        return APPROVED_HOSTS.contains(normalized)
                ? normalized : "unapproved";
    }

    private static String classifyIo(IOException error) {
        if (error instanceof UnknownHostException) {
            return "dns_failure";
        }
        if (error instanceof ConnectException) {
            return "connect_failure";
        }
        if (error instanceof SSLException) {
            return "tls_failure";
        }
        return "network_io";
    }
}
§§§

### 7.1. What Is Guaranteed and What Is Not?

- §http_status§ is §null§ if §send()§ fails with no response; never fabricates a status.
- §safeHost()§ never serializes query/path/credentials. Hosts outside the allowlist log §unapproved§ instead of leaking arbitrary hostnames.
- §peerService§ must also be a **validated fixed string from config**, not a user-supplied string; the constructor omits validation deliberately to stay focused.
- §HttpTimeoutException§ alone cannot reliably distinguish connect vs. body phase across every configuration; log §io_timeout§ unless phase-specific instrumentation exists.
- IOException can wrap root causes deeper in the cause chain. This example checks direct classes minimally; production can inspect a bounded cause chain **by type**, never logging §message§.
- §InterruptedException§ must propagate to the caller; restore the interrupt flag at boundaries when appropriate rather than retrying endlessly.
- §RuntimeException§ safely maps to §client_runtime§; to catch decode/contract errors, instrument the decoding layer too.
- This does not log HTTP/2 stream frames or pure wire timing; the timer wraps the §send§ API and however the body handler completes.

### 7.2. Important Difference Between BodyHandlers

§§§java
// Body has been converted to String when send() returns;
// duration in wrapper includes receiving the body.
var stringResponse = logged.send(
        request, HttpResponse.BodyHandlers.ofString());

// send() can return InputStream before full body is read;
// duration in wrapper is not full download duration.
var streamingResponse = logged.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (var input = streamingResponse.body()) {
    // Read stream with byte limit/deadline and proper cleanup.
    input.transferTo(output);
}
§§§

Variable §output§ here must be an OutputStream owned by the caller and closed via try-with-resources. §transferTo§ imposes no size cap or overall deadline; production needs a byte-bounded copy loop and cancellation policy.

To measure full download duration, start the timer **before** calling §send§ and stop it only after stream copying/validation succeeds or fails/cancels. Never change §timing_scope=send_return§ to §full_body§ if code does not actually consume the body inside that scope.

### 7.3. `sendAsync` and Asynchronous Logging

With §sendAsync§, a common trap is timing only the call that creates the §CompletableFuture§ instead of when the future completes:

§§§java
long started = System.nanoTime();

CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(
                request, HttpResponse.BodyHandlers.ofString());

return future.whenComplete((response, failure) -> {
    long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
            System.nanoTime() - started);

    Integer status = response == null
            ? null : response.statusCode();

    String errorCategory = failure == null
            ? "none" : "async_failure";

    LOG.info(
            "event=outbound_http_attempt method={} peer_service={} "
          + "http_status={} duration_ms={} error_category={}",
            request.method(),
            "inventory-api",
            status,
            elapsedMs,
            errorCategory);
});
§§§

This is a skeleton: §CompletableFuture§, §client§, and §LOG§ are dependencies declared in the enclosing class. §failure§ may be a §CompletionException§ wrapping the root cause; inspect exception types safely when classifying. **Never log §failure.getMessage()§ or §failure§ directly** without a redaction policy. Cancellation of the future/HTTP exchange must be tested per implementation; never assume calling §cancel()§ immediately aborts the socket or server side effects.

## 8. Spring `RestClient`: `ClientHttpRequestInterceptor` Is Not a Full Response-Body Logger

Spring §RestClient§ accepts a §ClientHttpRequestInterceptor§ to inject headers and log metadata. Interceptors fit well for:

- Outbound method/target.
- Status headers from §ClientHttpResponse§.
- Time until §execute(...)§ returns a response (transport-dependent).
- IOException/RuntimeException before a response arrives.

**Do not read request/response bodies to log them.** If an interceptor consumes the stream without buffering/replaying properly, downstream decoders lose the body; enabling buffering spikes memory and easily leaks secrets.

### 8.1. Safe Interceptor Example

§§§java
import java.io.IOException;
import java.net.URI;
import java.util.Locale;
import java.util.Set;
import java.util.concurrent.TimeUnit;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpRequest;
import org.springframework.http.client.ClientHttpRequestExecution;
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.http.client.ClientHttpResponse;

public final class SafeOutboundLogInterceptor
        implements ClientHttpRequestInterceptor {

    private static final Logger LOG =
            LoggerFactory.getLogger(SafeOutboundLogInterceptor.class);

    private final String peerService;
    private final Set<String> allowedHosts;

    public SafeOutboundLogInterceptor(
            String peerService, Set<String> allowedHosts) {
        this.peerService = peerService;
        this.allowedHosts = allowedHosts;
    }

    @Override
    public ClientHttpResponse intercept(
            HttpRequest request, byte[] body,
            ClientHttpRequestExecution execution)
            throws IOException {

        long started = System.nanoTime();
        Integer status = null;
        String outcome = "unknown";
        String errorCategory = "none";

        try {
            ClientHttpResponse response =
                    execution.execute(request, body);
            status = response.getStatusCode().value();
            outcome = status >= 400
                    ? "http_error" : "response_headers";
            errorCategory = status >= 500
                    ? "http_5xx"
                    : status >= 400 ? "http_4xx" : "none";
            return response;

        } catch (IOException error) {
            outcome = "transport_error";
            errorCategory = "network_io";
            throw error;

        } catch (RuntimeException error) {
            outcome = "client_failure";
            errorCategory = "client_runtime";
            throw error;

        } finally {
            long durationMs = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - started);
            LOG.info(
                "event=outbound_http_attempt peer_service={} "
              + "peer_host={} method={} http_status={} "
              + "duration_ms={} timing_scope={} "
              + "outcome={} error_category={}",
                peerService,
                safeHost(request.getURI()),
                request.getMethod().name(),
                status,
                durationMs,
                "exchange_return",
                outcome,
                errorCategory
            );
        }
    }

    private String safeHost(URI uri) {
        String host = uri.getHost();
        if (host == null) {
            return "unknown";
        }
        String normalized = host.toLowerCase(Locale.ROOT);
        return allowedHosts.contains(normalized)
                ? normalized : "unapproved";
    }
}
§§§

Attach to §RestClient§ in Spring Boot when the dependency is declared:

§§§java
@Bean
RestClient inventoryRestClient(RestClient.Builder builder) {
    return builder
            .baseUrl("https://inventory.partner.example")
            .requestInterceptor(new SafeOutboundLogInterceptor(
                    "inventory-api",
                    Set.of("inventory.partner.example")))
            .build();
}
§§§

§@Bean§ and §Set§ require matching imports. Configure transport, TLS, timeouts, auth, and observation on the builder per application needs; this interceptor provides none of those protections.

### 8.2. Limits and Response Ownership

- The interceptor **must not close §ClientHttpResponse§ before returning it**, because upper RestClient layers still need to read the body. Framework/consumer APIs own body and connection release.
- When §execution.execute§ returns a response, the interceptor knows the status yet **cannot know whether the entire body will be read cleanly**.
- An HTTP 200 with malformed JSON still logs attempt status 200 in the interceptor; §decode_error§ occurs **afterward** in the decoder/service. Emit an operation-completion log for contract errors, or use Observation instrumentation scoped around deserialization.
- Using buffering request factories to log bodies spikes memory/latency, breaks streaming, and leaks data. Never enable buffering solely to print requests/responses for easy debugging.
- Wrapper §ResourceAccessException§ can be thrown at the RestClient layer **above the interceptor**; interceptor logs should classify only what the interceptor actually observes.
- If a proxy returns 502, log status 502 for this hop—never claim Partner returned 502 without evidence.
- When retries wrap outside the interceptor, attempt events log once per attempt; when retries sit inside the transport, the interceptor may see only the outer layer's execution. Verify interceptor placement relative to retries.

### 8.3. Preventing URL Leaks from Auto-Logging

Beyond your application interceptor, other components can log requests automatically:

- HTTP transport loggers (Apache HttpClient, Jetty, JDK HttpClient, Reactor Netty).
- HTTP wire logging / Netty wiretap.
- Spring DEBUG/TRACE filters or framework exception handlers.
- Proxy, service mesh, and gateway access logs.
- OpenTelemetry span attributes and resource instrumentation.
- APM agents and unhandled-exception reporters.

A redacted application interceptor **is not enough** if the transport logger dumps `Authorization`, full request URIs, or response bodies. Audit logging configurations across every telemetry path, not just application code.

## 9. Spring `WebClient`: Subscription Time, Headers, and Cancellation

§WebClient§ operates on reactive streams. Building a §Mono§ does not send a request yet; execution usually triggers upon subscription. Therefore, **the attempt clock must start when subscription runs**, not when the pipeline is constructed.

You can use an §ExchangeFilterFunction§ to time until §ClientResponse§ arrives and log normalized statuses or transport errors.

### 9.1. Illustrative Filter Without Reading the Body

§§§java
import java.net.URI;
import java.util.Locale;
import java.util.Set;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.web.reactive.function.client.ClientRequest;
import org.springframework.web.reactive.function.client.ClientResponse;
import org.springframework.web.reactive.function.client.ExchangeFilterFunction;
import org.springframework.web.reactive.function.client.ExchangeFunction;

import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;

public final class SafeWebClientLogFilter
        implements ExchangeFilterFunction {

    private static final Logger LOG =
            LoggerFactory.getLogger(SafeWebClientLogFilter.class);

    private final String peerService;
    private final Set<String> allowedHosts;

    public SafeWebClientLogFilter(
            String peerService, Set<String> allowedHosts) {
        this.peerService = peerService;
        this.allowedHosts = allowedHosts;
    }

    @Override
    public Mono<ClientResponse> filter(
            ClientRequest request, ExchangeFunction next) {

        return Mono.defer(() -> {
            long started = System.nanoTime();
            AtomicReference<Integer> httpStatus =
                    new AtomicReference<>();
            AtomicReference<String> errorCategory =
                    new AtomicReference<>("none");

            return next.exchange(request)
                    .doOnNext(response ->
                            httpStatus.set(
                                    response.statusCode().value()))
                    .doOnError(error ->
                            errorCategory.set("transport_or_exchange"))
                    .doFinally(signal -> {
                        Integer status = httpStatus.get();
                        String outcome;
                        if (signal == SignalType.CANCEL) {
                            outcome = "cancelled";
                        } else if (!"none".equals(errorCategory.get())) {
                            outcome = "exchange_failure";
                        } else if (status != null && status >= 400) {
                            outcome = "http_error";
                            errorCategory.set(status >= 500
                                    ? "http_5xx" : "http_4xx");
                        } else {
                            outcome = "response_headers";
                        }

                        long durationMs =
                                TimeUnit.NANOSECONDS.toMillis(
                                        System.nanoTime() - started);

                        LOG.info(
                            "event=outbound_http_attempt peer_service={} "
                          + "peer_host={} method={} http_status={} "
                          + "duration_ms={} timing_scope={} "
                          + "outcome={} error_category={}",
                            peerService,
                            safeHost(request.url()),
                            request.method().name(),
                            status,
                            durationMs,
                            "client_response_emitted",
                            outcome,
                            errorCategory.get()
                        );
                    });
        });
    }

    private String safeHost(URI uri) {
        String host = uri.getHost();
        if (host == null) {
            return "unknown";
        }
        String normalized = host.toLowerCase(Locale.ROOT);
        return allowedHosts.contains(normalized)
                ? normalized : "unapproved";
    }
}
§§§

Configuration example:

§§§java
@Bean
WebClient inventoryWebClient(WebClient.Builder builder) {
    return builder
            .baseUrl("https://inventory.partner.example")
            .filter(new SafeWebClientLogFilter(
                    "inventory-api",
                    Set.of("inventory.partner.example")))
            .build();
}
§§§

### 9.2. Understanding Filter Limitations Accurately

- §Mono.defer§ creates a fresh timer and holders **per subscription**, avoiding shared mutable state across subscribers.
- §next.exchange(request)§ emits §ClientResponse§ once the HTTP response is ready; the filter **does not know whether downstream decoders finished reading the body**.
- §retrieve().bodyToMono(...)§ can still emit §WebClientResponseException§ after the filter logged the status, because status handling happens higher up. The filter does not capture all decode or business errors.
- §doFinally(CANCEL)§ in this filter only observes cancellations occurring **before the exchange Mono finishes**. If the caller cancels while streaming the body, the filter has already completed and misses that cancellation.
- Never log raw §request.url()§, §ClientResponse.headers()§, or §error.getMessage()§.
- §transport_or_exchange§ is a conservative classification because the filter lacks phase evidence; expand safely using exception classes or connector metrics.
- When a reactive publisher resubscribes under §retryWhen§, §Mono.defer§ measures each new attempt; verify the filter sits inside the retry operator as intended.
- Never trigger extra subscriptions just to log; logging must observe the existing pipeline without firing extra HTTP requests.
- If Spring Boot already auto-configures observation on `WebClient`, let the framework handle spans/metrics first and add custom events only for genuinely missing details. Never stack two filters logging duplicate attempts or emitting duplicate spans.

### 9.3. Measuring Full-Body Duration Requires Measuring at the Consumer Boundary

Example with a JSON object response body:

§§§java
public Mono<InventoryDto> fetchInventory(
        WebClient client, String sku) {

    return Mono.defer(() -> {
        long started = System.nanoTime();

        return client.get()
                .uri("/api/v1/items/{sku}", sku)
                .retrieve()
                .bodyToMono(InventoryDto.class)
                .doFinally(signal -> {
                    long durationMs =
                            TimeUnit.NANOSECONDS.toMillis(
                                System.nanoTime() - started);
                    // Log fixed metadata (operation, signal, duration);
                    // never log sku, body, or exception message.
                    safeOperationLogger.record(
                            "fetch_inventory",
                            signal.name(),
                            durationMs);
                });
    });
}
§§§

§InventoryDto§ and §safeOperationLogger§ are application-defined types/components; §sku§ expands the URI template yet is **never logged**. This timer spans the HTTP exchange, body decode, and downstream terminal signal of this publisher; any business validation or DB work outside this publisher is excluded.

For streaming downloads:

- Wrap the timer around **the entire pipeline: download → write → close → checksum → publish** if the operation SLO measures until the file is usable.
- Observe §ON_COMPLETE§, §ON_ERROR§, and §CANCEL§ where the full body is visible, not merely in the response-headers filter.
- Never retain or log §DataBuffer§ contents; pooled buffers must be released by their proper owner.
- On caller cancellation, status 200 may already have arrived yet the final operation outcome is §cancelled§, not success.

### 9.4. Reactor Context Differs from `ThreadLocal` MDC

In WebFlux, execution can hop threads on §publishOn§/§subscribeOn§. Storing trace ID or request ID manually in §ThreadLocal§ risks losing values or bleeding into unrelated tasks without proper context propagation.

Use Micrometer Context Propagation / OpenTelemetry / Reactor Context matching your framework version to carry correlation across requests, HTTP clients, schedulers, and logs. Never stuff raw user IDs or tokens into MDC; MDC fields must also obey redaction and tenant isolation. For asynchronous background jobs, persist a safe operation reference and rebuild authenticated context in the worker rather than copying stale caller security contexts blindly.

## 10. Placing Logs in the Lifecycle to Avoid Miscounting Outcomes

Consider the flow:

§§§mermaid
flowchart TD
    A[Business operation starts] --> B[Attempt 1]
    B --> C{HTTP response?}
    C -->|No| D[Transport error + safe log]
    C -->|Yes| E[HTTP status + safe log]
    D --> F{Retry budget left?}
    E --> G{Response usable?}
    G -->|No, retryable| F
    F -->|Yes| H[Backoff + Next attempt]
    F -->|No| I[Final operation failure]
    G -->|Yes| J[Decode + validate body]
    J --> K{Contract/domain valid?}
    K -->|No| I
    K -->|Yes| L[Final operation success]
    H --> C
    I --> M[Operation event + metrics]
    L --> M
§§§

General flow: each retry is a new HTTP attempt, even with identical method and URL. For APIs with side effects, retries are allowed only when idempotency, deadlines, and outcome policies permit; **never retry POST blindly when responses vanish**.

### 10.1. Sample Attempt and Operation Events

Failed attempt:

§§§json
{
  "event": "outbound_http_attempt",
  "peer_service": "fulfillment-api",
  "method": "POST",
  "route": "/v1/batches",
  "http_status": null,
  "duration_ms": 1500,
  "timing_scope": "attempt",
  "outcome": "transport_error",
  "error_category": "io_timeout",
  "attempt": 1
}
§§§

Subsequent attempt succeeding when retry is permitted by contract:

§§§json
{
  "event": "outbound_http_attempt",
  "peer_service": "fulfillment-api",
  "method": "POST",
  "route": "/v1/batches",
  "http_status": 201,
  "duration_ms": 310,
  "timing_scope": "attempt",
  "outcome": "success",
  "error_category": "none",
  "attempt": 2
}
§§§

Final operation:

§§§json
{
  "event": "outbound_operation_complete",
  "operation": "create_fulfillment_batch",
  "peer_service": "fulfillment-api",
  "attempt_count": 2,
  "duration_ms": 2050,
  "outcome": "success",
  "result_status": "created"
}
§§§

Numbers are illustrative; the operation event includes backoff and validation, so it need not equal the sum of attempt durations. For side-effecting operations whose first attempt timed out after Partner processed it, a subsequent attempt is safe only with an **idempotency key, remote status lookup, or reconciliation**. Never cite this example as justification to retry every POST.

### 10.2. Avoid Multiplying Logs Across Layered Retries

An HTTP client wrapper, Resilience4j decorator, Spring filter, service layer, and gateway may all log the same failure. If every layer logs §ERROR§ with a stack trace, one failure emits dozens of lines and obscures which event is final.

Convention:

- Attempt logger owns one event per attempt.
- Operation boundary owns one final event.
- Global error handlers log only sanitized inbound failures if needed; avoid repeating all outbound metadata.
- Auto-instrumented metrics/tracing maintain consistent names/span models; count attempts or operations **once in your chosen metric**.


## 11. Logging HTTP Errors and Missing-Response Errors Differently

### 11.1. Server Actually Returned 503

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 2
Content-Type: application/problem+json

{"title":"Unavailable","detail":"contact=an@example.com"}
```

Log **metadata**, never copy the error body:

```json
{
  "event": "outbound_http_attempt",
  "method": "GET",
  "peer_service": "inventory-api",
  "peer_host": "inventory.partner.example",
  "route": "/items/{sku}",
  "http_status": 503,
  "duration_ms": 617,
  "outcome": "http_error",
  "error_category": "http_5xx",
  "retry_after_seconds": 2
}
```

If `Retry-After` is needed, parse and validate the header into a **bounded numeric delay** per policy instead of logging the raw header string, which could carry unexpected text.

### 11.2. DNS Failure or Connect Timeout

```json
{
  "event": "outbound_http_attempt",
  "method": "GET",
  "peer_service": "inventory-api",
  "peer_host": "inventory.partner.example",
  "http_status": null,
  "duration_ms": 143,
  "outcome": "transport_error",
  "error_category": "dns_failure"
}
```

Never assign `404` to DNS failures, `500` to generic exceptions, or `504` to connect timeouts when no gateway actually returned that HTTP code. If an upstream proxy returns 502, log status 502 **for the called hop**—never claim Partner returned 502 without proof.

### 11.3. HTTP 200 with Invalid JSON

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"itemId":null,"available":"not-a-boolean"}
```

The transport attempt remains HTTP 200. The decoder/domain boundary emits a separate event:

```json
{
  "event": "outbound_operation_complete",
  "operation": "lookup_inventory",
  "peer_service": "inventory-api",
  "last_http_status": 200,
  "duration_ms": 218,
  "outcome": "contract_violation",
  "error_category": "invalid_response_schema"
}
```

Never rewrite the upstream status to 500 just because the app could not parse the response. If your application then returns 502 to its inbound client, that status belongs to a **different hop**.

### 11.4. HTTP 200 with Cancelled Download

```json
{
  "event": "outbound_stream_complete",
  "peer_service": "report-api",
  "method": "GET",
  "http_status": 200,
  "duration_ms": 2300,
  "bytes_received": 314572800,
  "outcome": "cancelled",
  "error_category": "client_cancel"
}
```

Receiving 200 headers does not mean the whole file succeeded. If the body truncates, hits a byte cap, fails checksum, or is cancelled by the caller, the **operation** did not succeed. Close the stream/connection, clean up temp files, and record the outcome at the full-body boundary.

### 11.5. POST Timeout with Unknown Remote Outcome

```json
{
  "event": "outbound_operation_complete",
  "operation": "create_shipment",
  "peer_service": "fulfillment-api",
  "method": "POST",
  "last_http_status": null,
  "duration_ms": 3000,
  "outcome": "unknown_remote_outcome",
  "error_category": "response_timeout",
  "reconciliation_required": true
}
```

**Never log `failed_without_side_effect` merely because no response arrived.** Partner may already have committed the shipment. Use operation ID, idempotency key, status lookup, and reconciliation. Never log raw idempotency keys if they act as capabilities or reveal sensitive business intent.

## 12. Controlling Exception Messages, Stack Traces, and Log Injection

### 12.1. Anti-Pattern: Logging Both URI and `Throwable`

```java
try {
    return restClient.get()
            .uri(userProvidedUri)
            .retrieve()
            .body(String.class);
} catch (Exception error) {
    // Never use when URI/message may contain tokens or PII.
    log.error("Request failed for " + userProvidedUri, error);
    throw error;
}
```

Three common leaks:

1. `userProvidedUri` contains query/path tokens, userinfo, and IDs.
2. `error.getMessage()` contains raw URLs, reason phrases, or response bodies added by the HTTP framework.
3. Stack traces and cause chains carry similar messages; appenders/collectors ship everything to centralized logs.

Replace with fixed metadata:

```java
log.warn(
    "event=outbound_operation_complete operation={} "
  + "peer_service={} outcome={} error_category={}",
    "lookup_customer",
    "customer-api",
    "failed",
    safeErrorCategory(error)
);
```

`safeErrorCategory` is a helper that **returns values strictly from a fixed enum/string set**, never deriving labels from exception messages. When stack traces are needed for investigation, enforce restricted access, data minimization, and redaction—never log raw throwables by default at every layer.

### 12.2. Classify by Type, Not by Message

```java
import java.net.ConnectException;
import java.net.SocketTimeoutException;
import java.net.UnknownHostException;
import java.net.http.HttpTimeoutException;
import javax.net.ssl.SSLException;

static String safeErrorCategory(Throwable error) {
    Throwable current = error;
    for (int depth = 0; current != null && depth < 8; depth++) {
        if (current instanceof UnknownHostException) {
            return "dns_failure";
        }
        if (current instanceof ConnectException) {
            return "connect_failure";
        }
        if (current instanceof SSLException) {
            return "tls_failure";
        }
        if (current instanceof HttpTimeoutException
                || current instanceof SocketTimeoutException) {
            return "io_timeout";
        }
        current = current.getCause();
    }
    return "other_client_error";
}
```

Place this snippet inside a Java class; helpers can be shared across integrations. Guard cause-chain traversal against cycles and bound depth. Never infer connect vs. read phase solely from a generic timeout when the transport provides no proof.

### 12.3. CRLF and Log Forging

If a caller-controlled custom header contains newlines or control characters, string-concatenated logs can split into two lines, forge timestamps/levels, or break log parsers. Enforce:

- Format allowlist and length cap on request/correlation IDs.
- Never allow users to set `timestamp`, `level`, `service`, or `outcome` fields directly.
- Use structured encoders that escape control characters properly.
- Never concatenate raw user values into log messages, even with placeholders.
- Cap maximum log event size.
- Never turn raw `X-Request-Id` or `baggage` into dynamic metric labels.

## 13. Structured Logging and Trace Correlation

SLF4J 2.x fluent key-value logging works cleanly:

```java
logger.atInfo()
        .addKeyValue("event", "outbound_http_attempt")
        .addKeyValue("peer_service", "inventory-api")
        .addKeyValue("method", "GET")
        .addKeyValue("peer_host", "inventory.partner.example")
        .addKeyValue("http_status", 200)
        .addKeyValue("duration_ms", 87)
        .addKeyValue("outcome", "success")
        .log("HTTP client request completed");
```

Actual JSON formatting depends on Logback/Log4j2/appenders/collectors; `addKeyValue` does not perform redaction automatically. Never pass full `request`, `response`, or `exception` objects to the logger to invoke `toString()`.

### 13.1. Null Status Is `null`, Not `0`

```json
{"http_status":null,"outcome":"transport_error","error_category":"connect_failure"}
```

Never use `http_status:0`, because HTTP has no status code 0. If your logger omits null fields, include `response_received:false` and standardize the schema for dashboards; never count missing-status errors into the upstream HTTP 5xx rate.

### 13.2. Route Templates Instead of Raw Paths

```text
BAD:  route=/api/orders/ord-847191
GOOD: route=/api/orders/{orderId}
GOOD: operation=lookup_order
```

Not every client library preserves the URI template after building the request. When the template is lost, attach a static **operation name** at the gateway method rather than running regexes over paths that might carry secrets.

### 13.3. Metrics and OpenTelemetry

When Spring Boot uses Actuator/Micrometer Observation/tracing bridges:

- Spring-managed `RestClient.Builder` and `WebClient.Builder` already wire observations; calling `new` outside auto-configuration loses instrumentation.
- Check actual version/config before adding extra interceptors/spans to avoid duplicates.
- Metrics should use **low-cardinality** labels: peer service alias, method, route template, outcome/status class.
- Trace spans connect inbound requests → outbound attempts via trace/span IDs; never use trace IDs as authorization or idempotency keys.
- Never put raw URLs, user IDs, emails, order IDs, tokens, queries, or exception messages into metric labels, span attributes, or baggage.
- Reactor Context and MDC `ThreadLocal` require instrumentation-supported context propagation; never copy raw caller security context into background tasks lacking a clear owner.
- Baggage can carry sensitive data; control which fields are allowed to propagate to Partners.

```mermaid
sequenceDiagram
    participant UI as Browser
    participant O as Order Service
    participant I as Inventory API
    participant P as Payment API
    UI->>O: POST /checkout (trace context)
    O->>I: POST /reservations (client span)
    I-->>O: 201
    O->>P: POST /authorizations (client span)
    P-->>O: 503
    O-->>UI: Response per business policy
```

Traces locate execution chains, yet trace storage still requires RBAC, retention, data minimization, and sampling policies.

## 14. Operating Safe Logging

### 14.1. Redaction at the Source

Collector-side regex redaction is **only a secondary defense**. Before reaching the collector, logs may already pass through container stdout, node log files, sidecars, APM agents, and networks. A secret emitted by the application already has many opportunities to leak. Therefore, **never emit raw secrets in the first place**.

Also audit:

- Wire logging / Netty wiretap, Apache/JDK transport DEBUG/TRACE loggers.
- Spring filters and exception handlers.
- Proxy, service mesh, gateway, and load balancer access logs.
- Distributed tracing attributes and request/response event capture.
- APM plugins and error-reporting SDKs.
- Test/staging configs accidentally carried into production.

### 14.2. Sampling and Log Floods

An incident generating 100,000 `503` responses can emit hundreds of thousands of logs and overwhelm pipelines if every attempt logs a stack trace. Use success sampling, log rate limiting, bounded cardinality, and metric counters to track error rates cleanly. **Never rely on sampling to hide secrets**: even 1% of events carrying real tokens is a data breach.

### 14.3. Data Retention and Access Control

- Restrict log access by team, service, and environment.
- Enforce retention limits, deletion policies, and query auditing.
- Encrypt logs in transit and at rest appropriately.
- Never paste raw production logs into issue trackers, chat, or personal laptops.
- Reproduce issues with synthetic/test tokens.
- Govern event fields and how trace IDs link back to sensitive business data.

## 15. Unit Testing Redaction: Inspecting Actual Logger Output

Example using Spring `spring-test`, JUnit 5, and Logback `ListAppender`. It tests the **application interceptor**; other loggers still need their own tests and configs.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.io.IOException;
import java.net.URI;
import java.util.Set;
import java.util.stream.Collectors;

import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;

import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.mock.http.client.MockClientHttpRequest;
import org.springframework.mock.http.client.MockClientHttpResponse;

class SafeOutboundLogInterceptorTest {

    @Test
    void redactsUriSecretsAndExceptionMessage()
            throws IOException {

        Logger logger = (Logger) LoggerFactory.getLogger(
                SafeOutboundLogInterceptor.class);
        ListAppender<ILoggingEvent> appender = new ListAppender<>();
        appender.start();
        logger.addAppender(appender);

        try {
            var interceptor = new SafeOutboundLogInterceptor(
                    "inventory-api",
                    Set.of("inventory.partner.example"));

            var request = new MockClientHttpRequest(
                    HttpMethod.POST,
                    URI.create(
                       "https://user:password@inventory.partner.example"
                     + "/customers/cus-817/reservations"
                     + "?access_token=super-secret-value"));

            var response = interceptor.intercept(
                    request, new byte[0],
                    (httpRequest, requestBody) ->
                            new MockClientHttpResponse(
                                    new byte[0],
                                    HttpStatus.SERVICE_UNAVAILABLE));
            assertEquals(503, response.getStatusCode().value());
            response.close();

            assertThrows(IOException.class, () ->
                    interceptor.intercept(
                            request, new byte[0],
                            (httpRequest, requestBody) -> {
                                throw new IOException(
                                        "Bearer another-secret");
                            }));

            String logText = appender.list.stream()
                    .map(ILoggingEvent::getFormattedMessage)
                    .collect(Collectors.joining("\n"));

            assertTrue(logText.contains("method=POST"));
            assertTrue(logText.contains(
                    "peer_host=inventory.partner.example"));
            assertTrue(logText.contains("http_status=503"));
            assertTrue(logText.contains("outcome=transport_error"));

            assertFalse(logText.contains("super-secret-value"));
            assertFalse(logText.contains("another-secret"));
            assertFalse(logText.contains("cus-817"));
            assertFalse(logText.contains("user:password"));
            assertFalse(logText.contains("access_token"));
        } finally {
            logger.detachAppender(appender);
            appender.stop();
        }
    }
}
```

This test uses **synthetic strings**. Never test with live API keys, tokens, or real PII. Because multiple loggers/appenders can exist, this unit test does not yet prove transport wiretaps, gateways, collectors, or tracing exporters exclude sensitive data.

### 15.1. Essential Test Matrix

| Scenario | What to assert |
|---|---|
| GET 200 valid JSON | Method/host/status/duration present; zero body |
| 404 normal lookup | Real status 404; outcome per contract |
| 429/503 + `Retry-After` | Real status; normalized retry metadata |
| DNS/TLS/connect timeout | No fabricated HTTP status; accurate error category or safe fallback |
| HTTP 200 with invalid JSON | Attempt status 200; operation logs decode/contract error |
| HTTP 200 with cancelled stream | Final body outcome cancelled, never success |
| URL with access token in query | Zero raw query/token in logs |
| URL with password in userinfo | Zero username/password leaked |
| Path with customer/order IDs | Zero raw IDs logged |
| `Authorization`, `Cookie`, `X-Api-Key` | Zero header values logged |
| Error body with email/phone | Zero PII logged |
| Exception message with URL/secret | Zero raw message/thrown exception logged |
| Redirect to host outside allowlist | Host masked/aliased and redirect controlled |
| `WebClient` `retryWhen` | One attempt event per subscription; final operation not double-counted |
| Unsubscribed `Mono` | Zero fake HTTP attempt logs |
| Cancel before headers | Status null and cancellation recorded |
| Cancel mid-body stream | Status may be 200 while operation records cancelled |
| Concurrent tenants/traces | Zero MDC/trace or tenant data cross-talk |
| User-supplied ID with newline | Zero CRLF log injection |
| Wiretap enabled in tests | Detects/forbids sensitive data in raw transport logs |
| Dynamic host outside allowlist | Raw hostname not logged |
| Mass error storm | Log volume stays within budget; metrics capture full counts |

### 15.2. Fault Injection with a Local Server

Use WireMock/MockWebServer or a local HTTP test server to simulate:

1. Returning 503 with an error body containing a “fake token” string.
2. Closing the socket before sending any HTTP status.
3. Returning 200 and truncating the JSON body after a few bytes.
4. Delaying headers or body past the deadline.
5. Returning 429 with valid integer `Retry-After` and malformed headers.
6. Redirecting to a URL carrying a query signature.
7. Returning an oversized response triggering decoder limits.
8. Running concurrent `WebClient` requests and cancelling some subscriptions mid-stream.
9. Testing POST with lost response after side effects to verify `unknown_remote_outcome`.
10. Comparing wiretap settings enabled in staging vs. disabled in production.

Assert HTTP outcomes, log events, response body cleanup/connection reuse, and **absence of secrets**. A test asserting only `duration_ms` exists without checking semantics is insufficient.

## 16. Practice Lab: Observing Order Service Calling Inventory API

**Context:** Order Service uses `RestClient` and `WebClient` to call `https://inventory.partner.example` with a Bearer token. GET lookups have timeouts and may retry 503 within budget. During peak hours, checkout slows down, and dashboards must isolate HTTP/transport failures. The logging platform must never store tokens, SKUs, customer IDs, or PII from error bodies.

**Requirements:**

1. Define an event schema with `method`, `peer_service`, `peer_host`, `route`, `http_status`, `duration_ms`, `timing_scope`, `outcome`, `error_category`, `attempt`, and `trace_id`.
2. Attach a safe interceptor to `RestClient` and a safe filter to `WebClient` using host allowlists/aliases.
3. Wrap a pure-Java JDK client call, separating `ofString` and `ofInputStream` timing scopes.
4. Log real status 503 and `http_status=null` for pre-response errors; never substitute inbound API status codes.
5. Log an operation event when JSON decoding fails after 200 without rewriting the upstream status.
6. Retry GET within budget, logging attempt index and total operation duration without multiplying metrics across layers.
7. Never log raw URI/queries, tokens, bodies, exception messages, raw user/tenant IDs, signed URLs, or redirect `Location` headers.
8. Reuse Spring/Micrometer built-in tracing if present without adding duplicate instrumentation.
9. Build dashboards for p95/p99 duration, error rates, retry counts, pool pending, and full-body cancellations.
10. Test loggers with fake secrets and HTTP faults; verify both accurate event structure and zero prohibited data.
11. Audit DEBUG/wiretap settings across transport, proxy, and collector.
12. Define sampling, RBAC, retention, and a safe temporary debug-escalation policy.

**Acceptance criteria:** Operations can inspect **redacted method, host, status, duration, and root cause**; statuses are never fabricated when no response arrived; retries and streaming observe exact boundaries; zero logging paths leak raw tokens or PII.

## 17. Common Mistakes

- **“Log every header and body for easier debugging.”** Leaks tokens/PII and inflates memory/log costs.
- **“Masking `Authorization` alone is enough.”** Queries, URL paths, cookies, redirects, and exception messages also carry secrets.
- **“Logger placeholders redact automatically.”** Placeholders do not sanitize.
- **“We have to log `URI.toString()` to know the host.”** An allowlisted host and route template suffice.
- **“On timeout, set `status=504`.”** Only log 504 if an HTTP 504 response actually arrived.
- **“HTTP 200 means the file/JSON completed.”** Body may truncate, fail decoding, or cancel.
- **“Interceptors measure full streaming downloads.”** Usually stop once response headers arrive.
- **“Creating a `WebClient` `Mono` sends the request.”** Subscription triggers execution.
- **“The filter saw status, so it catches all decode errors.”** Decoding often runs after the filter.
- **“Logging throwables at every layer is harmless.”** Leaks raw URIs/bodies and multiplies log volume.
- **“Logging only the final attempt suffices for p99.”** Drops retry/backoff delays.
- **“Every attempt is a separate business operation.”** Wrong measurement unit.
- **“Metric labels can hold full URLs or customer IDs.”** High cardinality and privacy risk.
- **“Filtering secrets at the collector is enough.”** Raw data already traversed nodes and sidecars.
- **“A redacted application interceptor guarantees all logs are safe.”** Transport wiretap/APM agents can log independently.
- **“Cancelling the HTTP request prevents server side effects.”** Server may already have processed it.
- **“Testing only the happy path suffices.”** Errors, retries, and cancellations are where leaks happen most.

## 18. Summary and Self-Check Questions

**Key takeaway:** Outbound HTTP logs should answer **which method, which peer host, which HTTP status if any, how long in which scope, what outcome/error category, and which trace/attempt**. Log **concisely, accurately, and safely** using allowlisted structured fields; never emit full URIs, bodies, credentials, exception messages, or PII into telemetry.

HTTP 503 differs from a DNS failure; missing-response errors must never fabricate statuses. Time-to-headers differs from reading the full body, especially with streaming. Attempt latency differs from operation latency with retries. Redact at the source and audit every layer—including transport, tracing, and collectors.

**Self-check questions:**

1. Why must `http_status` be `null` on a DNS failure instead of `500`?
2. To log the host without leaking tokens, why avoid `URI.toString()`?
3. How do `peer_service`, URI host, resolved IP, and proxy host differ?
4. Why use `System.nanoTime()` for duration instead of subtracting two wall-clock timestamps?
5. With `BodyHandlers.ofInputStream()`, does `send()` returning mean download finished?
6. Why might a `RestClient` interceptor log `200` even when business decoding fails?
7. How does `Mono.defer` help time `WebClient` calls per subscription?
8. When a response received status `200` yet the body stream is cancelled, what should the final outcome be?
9. Across three retry attempts, how should attempt events and the final operation event be logged?
10. Why can exception messages and stack traces contain credentials?
11. How does drawing `error_category` from a fixed set benefit both metrics and privacy?
12. How does collector-side redaction differ from source-side allowlisting?
13. Why avoid full URLs and user IDs as metric labels?
14. Does a log test verifying `503` pass if the error body leaks an email address?
15. The interceptor redacts properly yet Netty wiretap is on—what risk remains to check?
