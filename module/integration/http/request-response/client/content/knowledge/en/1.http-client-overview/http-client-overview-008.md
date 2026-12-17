# Learning Progression from a Single Call to Operable Integration

A single HTTP call succeeding on a developer's workstation only proves that **one request received one response under specific conditions**. An operable integration must go much further: send accurate data, distinguish business errors from infrastructure failures, bound wait times, recover from transient glitches without duplicate side effects, use connections efficiently, protect sensitive data, and provide sufficient evidence to diagnose production incidents.

Within **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, this learning path connects URI, method, header, request/response, authentication, timeout, retry, and connection-management concepts with implementation choices using JDK `HttpClient`, Spring `RestClient`, and `WebClient`. The goal is not memorizing individual APIs, but knowing **when to introduce a mechanism, what risk it mitigates, and how to prove it works**.

## 1. End-to-End Scenario and Destination

Suppose an e-commerce application needs to query a warehouse service for available stock of a SKU, and then potentially send a reservation request when a customer places an order:

- `GET /api/stocks?sku=ABC-001`: stock lookup, does not mutate warehouse state.
- `POST /api/reservations`: creates a reservation, can mutate state, and therefore must be handled differently from `GET`.
- The warehouse service requires `Authorization: Bearer <token>`, exchanges JSON over HTTPS, and may return errors, respond slowly, or drop connections unexpectedly.

By the end of this progression, learners should be able to explain **whether a request was sent, what might have happened upon a timeout, whether resending is safe, and where to locate diagnostic evidence**. These questions determine the reliability of an HTTP client in real environments.

| Stage | Question to Answer | Verifiable Artifact |
| --- | --- | --- |
| 0. Contract | Which endpoint, what to send, what to receive? | Contract table, sample requests/responses, and error-code list |
| 1. First call | How to build and send a valid request? | A working `GET` reading status, headers, and body |
| 2. Interpret response | How do `2xx`, `4xx`, `5xx`, and network errors differ? | Clear outcome branches and exception classification |
| 3. Wait bounds | How long to wait and how much budget remains? | Connect timeout, request timeout, and overall deadline |
| 4. Controlled recovery | Under what conditions are retries permitted? | Bounded attempts, backoff, jitter, idempotency |
| 5. Resources & safety | Will concurrent calls cause overload or data leaks? | Reused client, load limits, HTTPS, and secret protection |
| 6. Operations | When production fails, how do you find the root cause? | Logs, metrics, traces, and alert thresholds |
| 7. Verification | Will poor network conditions cause wrong behavior? | Test suite using mock servers and injected faults |

The progression is cumulative. Advance to the next stage only after verifying the previous stage's criteria, rather than adding retries or logging before understanding the contract and error semantics.

## 2. Stage 0 — Lock Down the Contract Before Writing the Client

An HTTP client involves more decisions than a URL. First, confirm:

1. **Address and encoding:** `https` scheme, host, port, path, query parameters; encode parameter values individually, never concatenate user input directly into URIs.
2. **Methods and semantics:** `GET` is read-only; `POST` usually creates side effects; `PUT`/`DELETE` have idempotent semantics per HTTP standard yet must still be checked against the real API contract.
3. **Headers:** `Accept` specifies expected format; `Content-Type` specifies outgoing body; `Authorization` carries credentials; correlation/request IDs support tracing if the service recognizes them.
4. **Data:** JSON structure, charset, required fields, size limits, numeric and date-time formats, and pagination rules if any.
5. **Responses:** success codes, error codes, error bodies, potential empty bodies, rate limits, `Retry-After`, expected latency, and stability commitments.
6. **Business safety:** whether state-mutating requests support `Idempotency-Key` or a unique transaction ID; how to query outcomes when uncertain whether the server processed a request.

Example minimal contract for stock lookup:

~~~http
GET /api/stocks?sku=ABC-001 HTTP/1.1
Host: warehouse.example
Accept: application/json
Authorization: Bearer <token>
X-Correlation-Id: order-7c82
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"sku":"ABC-001","available":12}
~~~

When calling over HTTPS, TLS protects the transport channel; the snippet above illustrates the HTTP message after TLS decryption. The `warehouse.example` domain is illustrative, not a live endpoint.

**Checkpoint:** be able to write a table listing method, URI, headers, schemas, status codes, and side effects for each endpoint. Any unclear error meaning or `POST` resend rule should be captured as a contract question to verify.

## 3. Stage 1 — Make One Call and Observe All Three Response Parts

JDK 11+ provides `java.net.http.HttpClient`. The example below uses a reused client instance, a `GET` request with timeouts, and basic response handling:

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public final class StockLookup {
    private static final HttpClient CLIENT = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(1))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public static String getStock(String sku, String accessToken)
            throws IOException, InterruptedException {
        String queryValue = URLEncoder.encode(sku, StandardCharsets.UTF_8);
        URI uri = URI.create(
                "https://warehouse.example/api/stocks?sku=" + queryValue);

        HttpRequest request = HttpRequest.newBuilder(uri)
                .GET()
                .timeout(Duration.ofSeconds(3))
                .header("Accept", "application/json")
                .header("Authorization", "Bearer " + accessToken)
                .build();

        HttpResponse<String> response = CLIENT.send(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        if (response.statusCode() == 200) {
            return response.body();
        }
        throw new IOException(
                "Warehouse returned HTTP " + response.statusCode());
    }
}
~~~

`URLEncoder` fits **query parameter values under form-encoding rules** in this example; do not apply it blindly to full URLs or path segments. For complex URIs, prefer framework-provided URI builders. `CLIENT` is reused across requests to benefit from connection management; do not construct a new client for every SKU.

The code intentionally returns the raw JSON string to stay focused on the protocol. In real integrations, parse into a DTO, validate schema/field values, and separate invalid payloads from HTTP errors. Also note that `BodyHandlers.ofString` buffers the entire response body in memory: unsuitable if payloads can be huge or streamed files.

**Distinguishing call components:**

| Component | Minimum Verification | Risk if Omitted |
| --- | --- | --- |
| URI | Host, scheme, path, query, and encoding | Wrong resource called, broken query, parameter injection |
| Method | `GET`, `POST`, `PUT`, `PATCH`, `DELETE` per contract | Unintended side effects or server rejection |
| Request headers/body | Bearer token, `Accept`, `Content-Type`, JSON | Auth failure, server unable to decode payload |
| Status | Check `statusCode()` before handling body | Treating HTML/JSON error pages as valid data |
| Response headers | `Content-Type`, `Retry-After`, request ID | Wrong media-type parsing, missing server hints |
| Response body | DTO, schema, empty body, and size | Runtime failures or corrupted business data |

**Checkpoint:** execute the `200` happy path, deliberately supply a bad token to observe `401`, use a nonexistent SKU to observe `404` (if defined by the contract), and record the exact status, headers, and body actually returned by the server.

## 4. Stage 2 — Turn Raw Responses into Meaningful Outcomes

A reliable integration must separate at least three categories:

- **Protocol-level success:** HTTP `2xx` received; proceed to validate payload and business rules. `204 No Content` has no body to decode like standard JSON.
- **Server-reported error response:** an HTTP response still arrived, such as `400`, `401`, `404`, `409`, `429`, or `503`; status and error body provide vital classification signals.
- **Incomplete or missing response:** DNS, connection, TLS, timeout, mid-stream drop, or truncated body; in some cases it cannot be concluded whether the server processed the request.

| Case | Initial Interpretation | Handling Direction |
| --- | --- | --- |
| `200`/`201`/`204` | Success per contract | Decode/validate body appropriately per status |
| `400`/`422` | Invalid request or data | Fix input; do not retry verbatim |
| `401`/`403` | Authentication or authorization issue | Inspect credential/permission flow; avoid blind retries |
| `404` | Resource not found | Evaluate per business rules: may be a valid outcome |
| `409` | State conflict | Resolve per contract; avoid repeating old action |
| `429` | Rate limit exceeded | Wait per `Retry-After` if present, within time budget |
| `502`/`503`/`504` | Gateway/dependency failure | May perform bounded retries if operation is safe |
| Timeout / dropped connection | Server-side processing outcome may be unknown | Check idempotency and query status before resending |

Common pitfall: **HTTP `500` is not the same as a connection failure exception**. With `500`, the server sent an HTTP response; with a network error, the client may receive no information at all about processing state. Moreover, an HTTP `200` can still carry schema-violating data or a business error encoded inside the body.

In application code, normalize these outcomes into structured categories such as `InvalidRequest`, `Unauthorized`, `NotFound`, `RateLimited`, `UpstreamUnavailable`, and `UnknownOutcome`. Never catch all exceptions and return an empty string or turn everything into a `500` from your own service: doing so hides root causes and triggers wrong business decisions.

## 5. Stage 3 — Define Wait Bounds and Call Budgets

A client must never wait indefinitely merely because a server has not replied. Understand the types of time limits:

- **Connect timeout:** maximum time to establish a TCP connection (and depending on library, certain connection phases have separate settings); does not replace a limit on the whole request.
- **Request/response timeout:** limit on sending and receiving the response, with exact scope depending on the library and body handling. `HttpRequest.Builder.timeout(...)` sets a single JDK request's timeout.
- **Transport-level read/response timeout:** useful when the server connects yet trickles data very slowly; configure per underlying HTTP engine.
- **Overall deadline:** total time the business flow allows across **all attempts**, including connection wait, data transfer, and retry backoff intervals.

For example, suppose an e-commerce service has at most 5 seconds to decide whether stock information is obtainable. If each attempt has a 3-second request timeout and the client tries three times with sleep intervals, total time can far exceed 5 seconds. Therefore, the **overall deadline** must govern retries, and the timeout of each subsequent attempt must never exceed the remaining time.

~~~text
Business budget: 5.0 seconds
  Attempt 1: max 2.0 seconds -> timeout
  Wait:      0.2 seconds
  Attempt 2: max 2.0 seconds -> HTTP 503
  Wait:      0.3 seconds
  Remaining: 0.5 seconds -> decide whether to stop or try with remaining budget
~~~

Numbers are illustrative for budget math, not universal defaults. Account for measured latency, provider SLAs, application processing time, and fallback cost. When catching `InterruptedException` in synchronous APIs to convert it to another error, restore the interrupt flag via `Thread.currentThread().interrupt()`.

**Checkpoint:** simulate a server replying after 10 seconds; verify the client aborts at the configured timeout and that an entire retry sequence never exceeds the intended business budget.

## 6. Stage 4 — Retries: Recovering Transient Failures Without Corrupting Data

Retries help when transient errors self-resolve, yet improper retries overload struggling systems further and can create **duplicate orders or reservations**.

Before retrying, answer four questions:

1. **Is the error likely transient?** E.g., `429`, `503`, dropped connections, brief timeouts. Schema parse errors, rejected tokens, and bad payloads generally do not succeed by resending unchanged.
2. **Is the operation safe to repeat?** Read-only `GET` normally is; creating `POST` may not be unless the API explicitly supports an idempotency key or verified equivalent.
3. **How much time remains?** Stop if the deadline is nearly exhausted or max attempts have been reached.
4. **Did the server specify a wait hint?** For `429` or `503`, inspect `Retry-After`; validate its value and cap it within remaining budget.

An easily verifiable orchestration pattern:

~~~text
deadline = now + business_budget
for attempt in 1..maxAttempts:
    if past deadline: return timeout error
    execute request with timeout <= remaining_time
    if success and valid body: return result
    if error not retryable or operation unsafe to repeat: stop
    if attempts exhausted: stop
    compute backoff + jitter wait duration
    apply valid Retry-After if policy requires
    if waiting would exceed deadline: stop
    sleep then retry
~~~

**Exponential backoff** increases wait times progressively (e.g., 200 ms, 400 ms, 800 ms), with a cap. **Jitter** adds randomness so multiple clients do not retry in lockstep at the exact same instant. Cap retries by both attempt count and deadline, and monitor attempt metrics to spot load amplification.

### Critical Example: `POST` Timeout

An application sends `POST /api/reservations` and times out after transmitting the request. Two possibilities exist: the warehouse never received/saved the request, **or** it reserved the stock while the response never made it back. The client cannot infer from a timeout that the action did not happen.

If the API supports idempotency, generate **one stable idempotency key for that logical business operation** and reuse it across retries:

~~~http
POST /api/reservations HTTP/1.1
Content-Type: application/json
Authorization: Bearer <token>
Idempotency-Key: order-9245-reservation-1

{"orderId":"9245","sku":"ABC-001","quantity":1}
~~~

The server must actually enforce key semantics and retention windows for this mechanism to work. If the API lacks support, prefer **querying status by order ID** or running a reconciliation flow before submitting another creation request. Handling uncertain outcomes properly is often the biggest gap between a working demo and a production integration.

## 7. Stage 5 — Connection Management, Security, and Load Limits

As request volume grows, creating a new client per call wastes connection, TLS, and system resources. Manage `HttpClient`/`RestClient`/`WebClient` as long-lived reused instances across the application lifecycle; size connection pools appropriately for the underlying HTTP engine. With HTTP/2, many requests can share one connection when supported by both ends, though concurrency limits and latency still need measurement.

Operational constraints to observe:

- **Connections and concurrency:** set bounds aligned with app resources and server capacity; add bulkheads or semaphores when concurrent calls can burst.
- **Body and streaming:** avoid unbounded buffering in RAM; set reasonable size caps and close/consume streams cleanly when streaming bodies.
- **Transport security:** use HTTPS, verify certificates and hostnames; never disable TLS verification to work around certificate errors.
- **Credentials:** source tokens from secret stores or proper token issuers; rotate and refresh per contract; never hardcode or log tokens.
- **Destinations:** if URIs can be influenced by external inputs, restrict allowed hosts/schemes/targets to mitigate SSRF; control redirects, especially when requests carry auth headers.
- **Resources when dependencies slow down:** combine timeouts, connection caps, queues, and early rejection policies to prevent cascading exhaustion across the app.

**Checkpoint:** run increasing numbers of concurrent queries while observing latency, connections, threads, and memory. Verify zero tokens appear in logs and requests cannot be redirected to disallowed hosts.

## 8. Stage 6 — Choosing Tools Based on Application Model

Three common options solve the same HTTP problem using different execution models:

| Tool | Best Suited When | Special Considerations |
| --- | --- | --- |
| JDK `HttpClient` (Java 11+) | Java apps wanting minimal dependencies, using sync or `sendAsync` | Implement error mapping, serialization, retries, and telemetry yourself |
| Spring `RestClient` (Spring Framework 6.1+) | Spring MVC/blocking apps wanting a fluent API with Spring converters and config | Configure timeouts/pooling on the chosen request factory; handle status exceptions |
| Spring `WebClient` | Reactive flows or streaming and high-concurrency async I/O | Never block the event loop; configure timeouts, concurrency limits, and reactive error handling |

With Spring `RestClient`, a basic `GET` looks like:

~~~java
RestClient restClient = RestClient.builder()
        .baseUrl("https://warehouse.example")
        .build();

String json = restClient.get()
        .uri(builder -> builder.path("/api/stocks")
                .queryParam("sku", sku)
                .build())
        .header("Accept", "application/json")
        .header("Authorization", "Bearer " + accessToken)
        .retrieve()
        .body(String.class);
~~~

This snippet focuses on the core call, assuming `sku`, `accessToken`, and imports are defined. By default, `retrieve()` raises errors on many `4xx`/`5xx` statuses; applications must map exceptions/statuses into domain error groups. Actual timeout and pooling configuration depends on the selected `ClientHttpRequestFactory`.

With `WebClient`, the result stays reactive:

~~~java
WebClient webClient = WebClient.builder()
        .baseUrl("https://warehouse.example")
        .build();

Mono<String> result = webClient.get()
        .uri(builder -> builder.path("/api/stocks")
                .queryParam("sku", sku)
                .build())
        .header("Authorization", "Bearer " + accessToken)
        .retrieve()
        .bodyToMono(String.class)
        .timeout(Duration.ofSeconds(3));
~~~

`Mono.timeout` bounds the reactive pipeline upon subscription; it does not replace connect and read timeouts on the HTTP transport. Calling `block()` on a reactive event-loop thread can stall the event loop. Choose blocking vs. reactive based on architecture and I/O concurrency—not the misconception that reactive is always faster.

Crucially, **integration policies must stay consistent across tools**: contracts, deadlines, error classification, security, retries, metrics, and tests still need explicit design regardless of programming API.

## 9. Stage 7 — Sufficient Observability to Operate and Reproduce Failures

Logging `"call failed"` does not reveal what happened. Every call should yield enough data to answer: which logical endpoint is failing, what is the error rate, how long did it take, how many retries ran, is the connection pool saturated, and which business transaction does it belong to?

### Minimum Operational Signal Set

| Signal | What to Record | What Not to Record |
| --- | --- | --- |
| Structured logs | Target service name, method, route template, status/error group, duration, attempt, correlation ID | Bearer tokens, cookies, secrets, payloads with sensitive data |
| Metrics | Total requests, success/error rate, p50/p95/p99 latency, timeouts, retries, pool saturation | High-cardinality SKU/order IDs as metric labels |
| Distributed tracing | HTTP client span, timestamps, trace linkage via standard headers when supported | Private user data or raw authorization headers |
| Alerts | Rising `5xx`/timeout rates, p95 threshold breaches, high retry ratio, pool exhaustion | Alerts firing on isolated single requests without context |

Example log entry informative enough for triage without leaking secrets:

~~~json
{
  "event": "upstream_http_call",
  "dependency": "warehouse",
  "method": "GET",
  "route": "/api/stocks",
  "status": 503,
  "attempt": 2,
  "duration_ms": 842,
  "trace_id": "4d1e...a91b",
  "outcome": "retry_exhausted"
}
~~~

Measure duration both **per attempt** and for the **entire business operation**. Measuring only the final attempt hides the real latency users experience. Rising retry counts signal a degrading dependency even when final success rates still look healthy.

### Testing Against an Error Matrix

Do not rely on the Internet or live warehouse service failing at convenient moments. Use a mock HTTP server or test environment with controllable responses, simulating delays and dropped connections at the appropriate layer.

| Test Case | Simulation | Expected Behavior |
| --- | --- | --- |
| Contract match | `200` + valid JSON | Parses accurately, no retries |
| Invalid body | `200` + schema-violating JSON | Reports data error, does not treat as success |
| Input error | `400` or `422` | Does not retry verbatim |
| Unauthorized | `401` or `403` | Does not log tokens, maps to proper error group |
| Not found | `404` | Handles per business rules, no default retry |
| Rate limited | `429` + `Retry-After` | Retries only within budget and cap |
| Transient outage | `503` then `200` | Bounded `GET` retry succeeds on subsequent attempt |
| Slow response | Server delays beyond timeout | Client stops waiting; overall deadline honored |
| Dropped connection | Closes connection mid-request/response | Classifies network error; does not assume server skipped execution |
| Lost `POST` response | Server processes `POST` yet response never returns | No duplicate reservation; uses key/reconciliation per contract |
| High concurrency | Concurrent load exceeds limits | Controlled overload behavior without resource exhaustion |
| TLS error | Invalid certificate or hostname | Rejects connection; never disables TLS verification |

Specifically for idempotency tests, prove that **sending the same key twice produces only one business effect** when the server claims support. Client-side mocks alone cannot prove server guarantees; run integration tests against the provider's API or sandbox environment.

## 10. Combining Stages into an Operational Flow

~~~mermaid
flowchart TD
    A["Receive business need and deadline"] --> B["Build URI, headers, body from contract"]
    B --> C["Verify auth, HTTPS target, and remaining budget"]
    C --> D["Send request via reused client"]
    D --> E{"HTTP response received?"}
    E -->|Yes| F{"Status and body valid?"}
    F -->|Yes| G["Return business data"]
    F -->|No| H["Classify HTTP or data error"]
    E -->|No| I["Classify timeout/connection/TLS error"]
    H --> J{"Retry safe and budget left?"}
    I --> J
    J -->|Yes| K["Backoff, jitter, honor Retry-After"]
    K --> C
    J -->|No| L["Return structured error or unknown outcome"]
    G --> M["Emit metrics, logs, traces"]
    L --> M
~~~

The diagram shows logical orchestration. In real implementations, metrics and traces should cover **every individual attempt**, even when no response arrives or an operation cancels early.

## 11. Capstone Exercise and Acceptance Criteria

**Assignment:** Build a `WarehouseGateway` component exposing `getAvailableStock(sku)` and `reserve(orderId, sku, quantity)`. Complete `GET` first; add `POST` only after error classification and retry constraints are verified.

Initial version requirements:

1. Document the request/response contract, authentication rules, and status mappings; configure host/tokens from an environment-appropriate source.
2. Use a reused client for `GET`, encode queries properly, and parse JSON into a validated DTO.
3. Distinguish at least `NotFound`, `Unauthorized`, `RateLimited`, `UpstreamUnavailable`, `Timeout`, and `InvalidResponse`.
4. Bound timeouts and overall operation deadline. Implement bounded `GET` retries with backoff/jitter, honoring `Retry-After` and remaining time budget.
5. For `POST`, demonstrate an idempotency or reconciliation policy; never retry unconditionally when the prior outcome is unknown.
6. Record metrics for latency, errors, timeouts, and retries; log normalized route/status/correlation ID with sensitive data masked.
7. Run mock server tests for `200`, `400`, `401`, `404`, `429`, `503`, timeouts, and dropped connections; include a lost-response `POST` case.

**Passing criteria:** a test proving one happy-path call is necessary but insufficient. An integration is deemed operable only when it **returns accurate results under normal conditions, stops promptly under failures, prevents duplicate side effects, protects resources from exhaustion, and equips on-call engineers to pinpoint root causes**.

### Self-Check Questions

1. Why should a `GET` returning `503` and a `POST` timing out not share the same retry rule?
2. Does a successful TCP connection guarantee the server will return a response before the request timeout?
3. When a server returns `200` with a schema-invalid body, is that a successful business call?
4. Why is a 3-second per-request timeout insufficient to enforce a 5-second deadline on an operation that retries?
5. If post-retry success rate is high yet p95 latency spikes sharply, which metric exposes the problem early?
6. Why are both HTTP client reuse and concurrency limits essential when calling dependent services?

Answering these questions—and backing them with automated test cases—marks the transition from simply "knowing how to make an HTTP call" to designing an operable HTTP client integration.
