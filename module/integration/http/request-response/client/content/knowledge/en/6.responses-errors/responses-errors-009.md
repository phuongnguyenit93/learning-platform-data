# Preserving bounded diagnostic information during exception mapping

## 1. The problem: mapping errors while preserving root-cause diagnosability

A reliable HTTP client must translate failures from the network layer, HTTP protocol, and business contracts into error types understood by the calling application. However, turning everything into `IntegrationException("Call failed")` leaves operators unable to tell whether the failure came from DNS, TLS, a timeout, `429 Too Many Requests`, or a malformed response body.

Conversely, preserving the entire HTTP response, full URL, access tokens, authorization headers, request/response bodies, and raw library exception messages risks leaking personal data, consuming excessive memory, or overflowing log quotas.

Within the **Responses and Errors** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, this lesson aims to design an **exception-mapping mechanism with sufficient, bounded, and safe diagnostic information**. This pattern applies whether calling services with JDK `HttpClient`, Spring `RestClient`, or `WebClient`, while supporting timeouts, retries, connection management, and observability under abnormal network conditions.

Suppose the application sends `POST /payments`:

| Scenario | Overly simplistic mapping | Minimum info to retain |
| --- | --- | --- |
| DNS cannot resolve domain | `ServiceUnavailable` | `DNS/TRANSPORT` category, target service, operation, attempt, duration |
| Untrusted TLS certificate | `ServiceUnavailable` | `TLS` category, root cause, without capturing/storing private keys |
| HTTP `429` | `RequestFailed` | Status `429`, valid `Retry-After` if present, request ID, attempt |
| HTTP `422` with business code `LIMIT_EXCEEDED` | `RequestFailed` | Status `422`, validated business error code, without copying PII-laden prose |
| HTTP `500` returning multi-MB HTML | `RequestFailed` | Status `500`, content type, body-truncated flag; avoid holding full HTML |
| Timeout after sending `POST` | `RequestFailed` | `TIMEOUT` category and **unknown** remote processing state |

**Core principle:** *retain the facts needed to decide and diagnose, not everything the library happens to hand you*. A well-mapped exception conveys **error category**, **available evidence**, **certainty level**, and **root cause**.

## 2. Distinguishing network, HTTP, and business signals

An HTTP request travels from URI resolution through DNS, TCP connect, TLS, and request/response exchange. Failures at different stages allow different conclusions.

~~~mermaid
flowchart TD
    A["HTTP client calls endpoint"] --> B{"HTTP response received?"}
    B -- "No" --> C["DNS/TCP/TLS/timeout/I/O error"]
    C --> D["Classify transport and retain cause"]
    B -- "Yes" --> E["Read bounded status, headers, body"]
    E --> F{"Status/contract?"}
    F -- "4xx/5xx" --> G["HTTP error or contract rejection"]
    F -- "2xx, invalid data" --> H["Response contract error"]
    F -- "2xx, processing" --> I["Pending, business action not finished"]
    F -- "2xx, valid" --> J["Completed or valid business result"]
    D --> K["Return normalized result/exception"]
    G --> K
    H --> K
~~~

### 2.1. No complete HTTP response

- `UnknownHostException`: may indicate an invalid domain name or DNS failure.
- `ConnectException`: connection refused or connection-layer failure; do not assume DNS by default.
- `SSLHandshakeException`: TLS handshake or certificate validation failed.
- `HttpTimeoutException`: request timed out in flight; does not prove the server never processed it.
- `IOException` while sending/reading: may be socket reset, proxy closing connection, or response-read failure.

In these cases, **an HTTP status may not exist**. Never assign status `500` to a network failure: `500` is an HTTP response returned by a server or HTTP component, not a catch-all default for integration faults.

### 2.2. HTTP response received

Receiving `400`, `429`, or `503` differs fundamentally from "unable to connect." Preserve the original status code so callers can decide appropriately:

- `400/422`: usually requires fixing input data or contract compliance.
- `401/403`: authentication or authorization.
- `404`: missing resource or API-defined business state.
- `409`: conflict, possibly from duplicate operations.
- `429`: rate limiting; evaluate retry policy.
- `502/503/504`: gateway/upstream failure or temporary unavailability; never assume side effects definitely did not occur.

Some frameworks throw exceptions by default for HTTP `4xx/5xx`. Those are still **errors with an HTTP response**; never map them into network errors simply because the code caught an exception.

### 2.3. Successful HTTP response violating the contract

For `HTTP 200` with unparseable JSON or a missing required `paymentId` field, the proper failure is **response contract violation**. If `HTTP 202 Accepted` includes an operation ID, callers typically must track the job rather than converting it immediately to "completed."

An API may return `200` with `{"success":false,"code":"LIMIT_EXCEEDED"}`. If the contract defines that as a business rejection, the adapter must map it to the appropriate business error type while still recording HTTP status `200` in diagnostic metadata.

## 3. Designing a diagnostic information budget

"Bounded" must be made concrete via **byte/character limits, field counts, allowed data sources, and retention lifecycles**, not vague advice like "don't log too much."

### 3.1. Deliberately retained fields

The table below is an **illustrative budget**, not a mandatory universal standard. Adjust to your data, logging policy, and operational needs:

| Field | Source | Suggested policy |
| --- | --- | --- |
| `dependency` | Client config | Known service identifier, e.g., `payment-provider`; never raw URL |
| `operation` | Business code | Fixed operation name, e.g., `authorizePayment` |
| `method` | Request | One of the permitted HTTP methods |
| `routeTemplate` | Route config | `/payments/{paymentId}`, omitting concrete path IDs |
| `phase` / `failureKind` | Error classifier | Enum such as `DNS`, `TLS`, `TIMEOUT`, `HTTP_STATUS`, `CONTRACT` |
| `httpStatus` | Response | Integer `100–599` only when a status actually arrived |
| `providerCode` | Contracted error field | Allowlisted codes only, e.g., uppercase/digits/underscores up to 48 chars |
| `providerRequestId` | Selected response header | Validated characters only, capped around 96 chars |
| `retryAfter` | Response header | Parsed into a bounded timestamp/delay; never log long raw headers |
| `attempt` | Retry policy | Non-negative integer attempt count |
| `elapsedMillis` | Monotonic clock | Elapsed latency measured with `System.nanoTime()` |
| `bodyTruncated` | Bounded body reader | Boolean indicating whether the body sample exceeded the cap |
| `traceId` | Trusted tracing context | Validated/normalized ID; never put personal data in metric labels |
| `cause` | Root exception | Retained as internal cause; control logging/serialization |

**Fields to avoid retaining verbatim:** `Authorization`, `Cookie`, `Set-Cookie`, API keys, URIs with tokens in query strings, raw request/response bodies, card numbers, passwords, customer names, uploaded file payloads, external stack traces, or full header maps.

### 3.2. Layered bounds

Separate three enforcement boundaries:

1. **Read/buffer bound:** stop large error bodies from entering RAM. For example, read at most 4 KiB plus one byte to detect truncation.
2. **Extraction bound:** extract only error codes, request IDs, or structured fields; do not embed the entire sampled body inside exceptions.
3. **Logging and exception-propagation bound:** emit only validated fields, capping field counts, lengths, and retention periods.

Calling `substring(0, 500)` **after** the library has buffered a 100 MB body does not solve memory risk. Apply bounds as early as possible at the point of reading or decoding.

### 3.3. Do not confuse bytes with characters

A 4 KiB limit means **4096 bytes**, not 4096 Unicode characters. Slicing a UTF-8 byte array mid-sequence can corrupt multi-byte characters (such as Vietnamese text). If you must display a safe text snippet, decode with an explicit decoder policy—or better yet, parse a known error schema and extract only permitted fields.

A truncated body sample can produce incomplete JSON. Never pass it to a business parser and conclude the API returned invalid JSON; record `bodyTruncated=true` and treat the sample strictly as diagnostic metadata, not the full response.

## 4. Keep only what explains the failure

### 4.1. Status codes, error codes, and Problem Details

When an API returns structured errors per contract, prefer **stable error codes** over free-form messages.

Example Problem Details response:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
X-Request-ID: req_8fa2

{
  "type": "https://api.example.com/problems/limit-exceeded",
  "title": "Limit exceeded",
  "status": 422,
  "detail": "Customer 958... exceeded a configured limit",
  "code": "LIMIT_EXCEEDED"
}
~~~

You can retain `httpStatus=422`, `providerCode=LIMIT_EXCEEDED`, and `providerRequestId=req_8fa2`. Because `detail` contains customer information, it **must not** be logged verbatim. `title` and `type` must also be validated since partner-supplied data remains untrusted input.

Not all APIs use Problem Details, and `code` is not a mandatory field in that specification. Follow **the specific API contract** to map fields while validating length, type, and character sets. If the schema is untrustworthy or content type differs from expectations, preserve the status and contract-error flag without guessing an error code from HTML.

### 4.2. Extract only allowlisted headers

`X-Request-ID` or a partner-provided correlation ID aids cross-system troubleshooting. However, external header values remain untrusted: they may be excessively long or contain control characters.

Extract only headers meaningful for observability or retries—such as `X-Request-ID`, `Retry-After`, and `Content-Type`—after validation. Never copy the entire header map into exceptions or logs because it may contain `Set-Cookie`, tokens, or other sensitive data.

For `Retry-After`, HTTP headers may hold **seconds** or an **HTTP-date**. Logs should store the parsed, bounded delay per retry policy; a long or unparseable raw string should never become a metric label or exception message.

### 4.3. URIs and identifiers

Many endpoints embed real IDs in paths, such as `/customers/0123456789/documents`. Logging full URIs can leak data or explode metric cardinality. Use **route templates** like `/customers/{customerId}/documents`, retaining only validated request/correlation IDs for tracing when needed.

Never log raw query strings, which sometimes contain emails, search terms, access tokens, or signed URLs. A stable dependency name and operation name usually suffice to pinpoint an issue.

## 5. Structured exception model

You can use a single integration-boundary exception type carrying immutable diagnostics:

~~~mermaid
classDiagram
    class RemoteCallException {
        +FailureKind kind
        +CallDiagnostic diagnostic
        +Throwable cause
    }
    class CallDiagnostic {
        +String dependency
        +String operation
        +String method
        +String routeTemplate
        +Integer httpStatus
        +String providerRequestId
        +long elapsedMillis
        +int attempt
        +boolean bodyTruncated
    }
    class FailureKind {
        <<enumeration>>
        DNS
        CONNECT
        TLS
        TIMEOUT
        TRANSPORT
        HTTP_STATUS
        RESPONSE_BODY_IO
        CONTRACT
    }
    RemoteCallException --> FailureKind
    RemoteCallException --> CallDiagnostic
~~~

An exception object should guarantee:

- **Stable kind:** callers never parse prose from `getMessage()`.
- **Status only when a response exists:** `null` when no sufficiently reliable HTTP response arrived.
- **Bounded diagnostic:** excludes raw bodies and full header maps.
- **Preserved cause:** the underlying library cause is attached via `new RemoteCallException(..., cause)` for investigation in controlled logs.
- **Generic, safe message:** e.g., "Upstream request failed"; never concatenate underlying exception messages or response bodies into externally visible messages.

Note: **keeping the cause does not mean always logging the entire cause**. Some library exceptions include URIs, query strings, or remote snippets in their messages. Loggers often print messages and stack traces automatically when passed an exception object. Enforce log access controls, decide intentionally where causes may be printed, apply redaction, and never serialize whole `Throwable` objects in public API responses.

### 5.1. When are separate exception subclasses needed?

Two common designs:

1. A single `RemoteCallException` with immutable `kind` and `diagnostic`, well-suited when callers switch on an enum.
2. Subclasses like `RemoteTimeoutException`, `RemoteHttpException`, and `RemoteContractException`, fitting callers that catch by class.

Either way, **avoid multi-layer wrapping that drops status or cause**. Each adapter should translate errors at one well-defined boundary; once normalized, propagate the exception rather than wrapping it needlessly.

## 6. Complete example with JDK HttpClient

This Java 17+ example demonstrates a DELETE operation whose contract defines **success as `204 No Content`**. Other statuses map to error categories. To diagnose error responses, the client reads at most **4097 bytes**, detecting whether the body exceeds **4096 bytes**, while keeping the body bytes themselves out of the exception.

The example intentionally avoids building API requests from raw user input; callers must pass a validated `HttpRequest` and known `attempt` count. Production clients need separate authentication and retry configuration.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.net.http.HttpClient;
import java.net.http.HttpHeaders;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import javax.net.ssl.SSLHandshakeException;

public final class SafeDeleteClient {
    private static final int MAX_ERROR_BYTES = 4096;
    private final HttpClient client;

    public SafeDeleteClient(HttpClient client) {
        this.client = client;
    }

    public enum FailureKind {
        TLS, TIMEOUT, TRANSPORT, HTTP_STATUS,
        RESPONSE_BODY_IO, CONTRACT, INTERRUPTED
    }

    public record CallDiagnostic(
            String dependency,
            String operation,
            String method,
            String routeTemplate,
            Integer httpStatus,
            String providerRequestId,
            long elapsedMillis,
            int attempt,
            boolean bodyTruncated) {}

    public static final class RemoteCallException
            extends RuntimeException {
        private final FailureKind kind;
        private final CallDiagnostic diagnostic;

        public RemoteCallException(
                FailureKind kind,
                CallDiagnostic diagnostic,
                Throwable cause) {
            // Never append cause message or raw body to message.
            super("Upstream request failed: " + kind, cause);
            this.kind = kind;
            this.diagnostic = diagnostic;
        }

        public FailureKind kind() {
            return kind;
        }

        public CallDiagnostic diagnostic() {
            return diagnostic;
        }
    }

    private static String safeRequestId(HttpHeaders headers) {
        return headers.firstValue("X-Request-ID")
                .filter(v -> v.matches("[A-Za-z0-9._:-]{1,96}"))
                .orElse(null);
    }

    private static long elapsedMillis(long startedNanos) {
        return Duration.ofNanos(
                System.nanoTime() - startedNanos).toMillis();
    }

    private static RemoteCallException failure(
            FailureKind kind,
            Integer httpStatus,
            String requestId,
            long startedNanos,
            int attempt,
            boolean truncated,
            Throwable cause) {
        var diagnostic = new CallDiagnostic(
                "document-provider", "deleteDocument",
                "DELETE", "/documents/{documentId}",
                httpStatus, requestId, elapsedMillis(startedNanos),
                attempt, truncated);
        return new RemoteCallException(kind, diagnostic, cause);
    }

    public void deleteExpectingNoContent(
            HttpRequest request, int attempt) {
        long start = System.nanoTime();
        final HttpResponse<InputStream> response;

        try {
            response = client.send(
                    request, HttpResponse.BodyHandlers.ofInputStream());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw failure(FailureKind.INTERRUPTED, null, null,
                    start, attempt, false, e);
        } catch (HttpTimeoutException e) {
            throw failure(FailureKind.TIMEOUT, null, null,
                    start, attempt, false, e);
        } catch (SSLHandshakeException e) {
            throw failure(FailureKind.TLS, null, null,
                    start, attempt, false, e);
        } catch (IOException e) {
            throw failure(FailureKind.TRANSPORT, null, null,
                    start, attempt, false, e);
        }

        int status = response.statusCode();
        String requestId = safeRequestId(response.headers());

        // This operation accepts only 204 as success per contract.
        // Close stream on every branch to avoid resource leaks.
        try (InputStream in = response.body()) {
            if (status == 204) {
                return;
            }

            // Cap bytes read; never store content in exception or logs.
            // Read one extra byte to detect truncation.
            byte[] prefix = in.readNBytes(MAX_ERROR_BYTES + 1);
            boolean truncated = prefix.length > MAX_ERROR_BYTES;

            FailureKind kind = (status >= 400 && status <= 599)
                    ? FailureKind.HTTP_STATUS
                    : FailureKind.CONTRACT;

            throw failure(kind, status, requestId,
                    start, attempt, truncated, null);
        } catch (IOException e) {
            // Headers/status already received: preserve status despite body read error.
            throw failure(FailureKind.RESPONSE_BODY_IO,
                    status, requestId, start, attempt, false, e);
        }
    }
}
~~~

Example usage reusing the client:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.time.Duration;

HttpClient shared = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .build();

SafeDeleteClient adapter = new SafeDeleteClient(shared);

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.example.com/documents/42"))
        .timeout(Duration.ofSeconds(8))
        .header("Accept", "application/json")
        .DELETE()
        .build();

try {
    adapter.deleteExpectingNoContent(request, 1);
} catch (SafeDeleteClient.RemoteCallException e) {
    var d = e.diagnostic();
    // Emit validated fields only; do not log raw body/cause.
    System.out.printf(
            "kind=%s dependency=%s route=%s status=%s attempt=%d%n",
            e.kind(), d.dependency(), d.routeTemplate(),
            d.httpStatus(), d.attempt());
    throw e;
}
~~~

### 6.1. Strengths and limitations of the example

- When JDK `HttpClient.send(...)` receives `404/500`, it normally returns an `HttpResponse`; that status **does not make the JDK throw an HTTP-status exception automatically**.
- `BodyHandlers.ofInputStream()` prevents `ofString()` or `ofByteArray()` from loading the entire error body into RAM before the adapter applies its cap.
- Closing `InputStream` after reading the bounded prefix prevents resource leaks; **closing early** on an unread response can prevent connection reuse. That is a trade-off to accept or handle with a bounded drain policy in production clients.
- `bodyTruncated=true` here means **the body had more than 4096 bytes at read time**, not that full JSON was parsed. If the server sends no body or ends at exactly 4096 bytes, the flag is false.
- Stream-read failures after receiving status are tagged `RESPONSE_BODY_IO` while keeping `httpStatus`. `IOException` occurring before an `HttpResponse` arrives is tagged `TRANSPORT` with a null status.
- `elapsedMillis` includes time up to receiving status and reading the bounded prefix; it is not purely server processing time.
- For `204`, the example expects no body per HTTP semantics; for endpoints returning data on `200`, read and validate the success body per its own contract with matching size caps.
- The enum separates only `TLS`, `TIMEOUT`, and general `TRANSPORT`. To split DNS/CONNECT in production, classify further from the exception cause chain actually returned by your library, avoiding string matching on messages.

### 6.2. Why not keep the raw error body inside the exception?

A gateway may return a long HTML page, JSON containing personal values, or binary bytes. Putting the raw body into `RemoteCallException` turns the exception into an unintended data carrier likely to surface in logs, error tracking, or API responses.

If a service needs a specific business code, extend the adapter to parse **a small, untruncated JSON response matching an expected media type and known schema**, retaining only the validated `code` field (e.g., matching `[A-Z][A-Z0-9_]{0,47}`). If parsing fails or the body was truncated, never guess a business code from a raw text fragment.

Example allowlist validation after parsing JSON with a trusted JSON parser:

~~~java
private static String allowedProviderCode(String rawCode) {
    if (rawCode == null) return null;
    return rawCode.matches("[A-Z][A-Z0-9_]{0,47}")
            ? rawCode : null;
}
~~~

This regex is merely a **length/character gate**; also verify whether the code belongs to the published API code set if unexpected values must be rejected. Never parse HTML or unstructured text with regex just to "guess" an error.

## 7. Spring RestClient: two distinct exception branches

With Spring `RestClient.retrieve()`, `4xx/5xx` responses typically map to `RestClientResponseException` (and subtypes), while I/O errors flow through `ResourceAccessException`. Map both branches separately before producing a unified `RemoteCallException`.

~~~java
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.ResourceAccessException;

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.example.com")
        .build();

try {
    restClient.delete()
            .uri("/documents/{id}", "42")
            .retrieve()
            .toBodilessEntity();
} catch (RestClientResponseException ex) {
    int status = ex.getStatusCode().value();
    // Preserve status and cause; extract headers/body strictly via allowlist.
    // getResponseBodyAsByteArray() may already be buffered beforehand.
    throw mapHttpStatus(status, ex);
} catch (ResourceAccessException ex) {
    // Classify timeout, TLS, or transport from typed cause chain.
    throw mapTransport(ex);
}
~~~

`mapHttpStatus(...)` and `mapTransport(...)` are adapter methods **you must implement**; the snippet illustrates the mapping points, not a standalone compilable Java class.

Points to watch with `RestClient`:

1. `RestClientResponseException` exposes status/headers/body for HTTP errors, yet the body inside the exception may already have been buffered; **truncating at log time does not replace read caps at the client layer**.
2. `ex.getMessage()` and `ex.getResponseBodyAsString()` must not be logged verbatim. Messages may embed response bodies or external details.
3. Check the request factory, converters, and data-limit rules for your Spring version. For strict error-body size control, read/stream with bounds at a lower layer or configure the underlying client accordingly.
4. With `RestClient.exchange(...)`, callback code handles status directly; `retrieve()`'s default status handlers do not run in the same way. Classify explicitly and consume/close bodies properly.

**Never map every `ResourceAccessException` to timeout:** it can also wrap `ConnectException`, `SSLException`, and other `IOException` types. Walk the cause chain with a depth limit, checking exception classes rather than parsing message text.

## 8. Spring WebClient: mapping in reactive pipelines

With Spring `WebClient.retrieve()`, HTTP `4xx/5xx` normally turns into a `WebClientResponseException` error signal, while connection errors appear as `WebClientRequestException`. Perform mapping at the adapter boundary without creating another exception carrying the full response.

Simple example bounding body decoding size via codec configuration:

~~~java
import org.springframework.http.HttpStatusCode;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientRequestException;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.example.com")
        .codecs(codecs -> codecs.defaultCodecs()
                .maxInMemorySize(8 * 1024))
        .build();

Mono<Void> result = webClient.delete()
        .uri("/documents/{id}", "42")
        .retrieve()
        .onStatus(HttpStatusCode::isError, response ->
            response.bodyToMono(byte[].class)
                .defaultIfEmpty(new byte[0])
                .map(bytes -> new ProviderHttpFailure(
                        response.statusCode().value(),
                        bytes.length)))
        .bodyToMono(Void.class)
        .onErrorMap(WebClientRequestException.class,
                ex -> mapTransport(ex));
~~~

In this example, `ProviderHttpFailure` is an internal exception to define and `mapTransport(...)` is an application-supplied mapper. The code highlights **where error signals are handled** and keeping error bytes out of the exception. With this setup, `maxInMemorySize` caps buffer sizes for relevant decoders; exceeding the cap can raise an error before the HTTP-status mapper completes. Test oversized error bodies to properly classify `DataBufferLimitException` or corresponding decode errors.

Additional notes:

- `Mono` executes only upon subscription; errors may arise during subscription, connection, receiving headers, or decoding the body.
- `onStatus(...)` fits declarative status handling; `exchangeToMono(...)` helps when you want explicit control over every response branch and body consumption.
- With default `retrieve()`, `WebClientResponseException` holds buffered status, headers, and body per client mechanics; never copy that object verbatim into logs.
- Error signals may represent timeouts/cancellations, decoder failures, HTTP errors, or business failures; classify them before retrying.
- Retain the original exception as the normalized exception's cause while controlling how stack traces and partner messages are logged.

## 9. Designing a consistent error-mapping pipeline

An adapter can follow this flow:

~~~mermaid
flowchart TD
    A["HTTP outcome or exception received"] --> B["Identify error source category"]
    B --> C{"HTTP status present?"}
    C -- "No" --> D["Classify DNS, connect, TLS, timeout, I/O"]
    C -- "Yes" --> E["Record status; select allowlisted headers"]
    E --> F{"Body needed for business error?"}
    F -- "Yes" --> G["Bounded read/parse against known schema"]
    F -- "No" --> H["Discard body"]
    G --> I["Select valid error code, strip sensitive data"]
    H --> I
    D --> I
    I --> J["Build kind + immutable diagnostic + cause"]
    J --> K["Emit safe log/metric fields"]
    K --> L["Return normalized error to caller"]
~~~

### 9.1. Classification order to prevent data loss

1. **Preserve the source layer:** HTTP response present or no-response failure?
2. **Capture certain facts:** status, validated request ID, duration, attempt, root error.
3. **Read body within budget:** only if required by contract; decode with proper media type/charset.
4. **Map semantics:** `HTTP_STATUS`, `CONTRACT`, `BUSINESS_REJECTED`, or `PENDING` per API.
5. **Preserve cause:** never throw `new RuntimeException("failed")` discarding the original exception.
6. **Prevent leakage outward:** separate internal diagnostic models from external user-facing messages.

If the service layer only needs to know "partner temporarily unavailable," upper layers can act on `failureKind`. When investigation is needed, operators look up `traceId`/`providerRequestId` in internal diagnostics without needing the full response body in the exception.

### 9.2. Measuring duration accurately

Use a monotonic clock like `System.nanoTime()` to measure elapsed time; never subtract wall-clock timestamps because system clocks can jump via NTP or manual edits. You can log UTC timestamps for correlation, while measuring elapsed intervals monotonically.

If a request takes three attempts, separate **per-attempt duration** from **total operation duration**. Never misattribute retry backoff delays into a single "server latency."

## 10. Walking the cause chain safely

Java frequently nests causes across several layers:

~~~text
RemoteCallException(kind=TRANSPORT)
  caused by ResourceAccessException
    caused by ConnectException
      caused by SocketException
~~~

Never inspect message text to classify error types, as messages vary across OSes, locales, and library versions.

A **depth-bounded** cause-chain walker can help:

~~~java
import java.net.ConnectException;
import java.net.UnknownHostException;
import java.net.http.HttpTimeoutException;
import javax.net.ssl.SSLHandshakeException;

static String classifyCause(Throwable error) {
    Throwable current = error;
    for (int depth = 0; depth < 12 && current != null; depth++) {
        if (current instanceof HttpTimeoutException) return "TIMEOUT";
        if (current instanceof SSLHandshakeException) return "TLS";
        if (current instanceof UnknownHostException) return "DNS";
        if (current instanceof ConnectException) return "CONNECT";
        Throwable next = current.getCause();
        if (next == current) break;
        current = next;
    }
    return "TRANSPORT";
}
~~~

This is a basic example: it classifies the first match from outer to inner, fitting many wrappers though **not an absolute rule**. In production code, account for library-specific timeout classes, prevent cause cycles, and test common chains. Depth bounds protect against anomalous exception graphs or wasted traversal.

Never emit full `Throwable.toString()` as a structured log field, as it can contain sensitive messages. Restrict deep cause/stack-trace logging to access-controlled systems with redaction and appropriate retention policies.

## 11. Relation to retries and operation uncertainty

Diagnostic metadata informs retry decisions, yet **an error code alone does not make retrying safe**.

| Failure | Retryable? | Critical conditions |
| --- | --- | --- |
| Transient DNS | Possibly, bounded | Separate misconfigured hostnames from temporary DNS glitches |
| Connect timeout | Possibly, bounded | Consider operation type and remaining deadline |
| Untrusted TLS certificate | Usually do not retry verbatim | Fix certificate/trust store/hostname |
| HTTP `429` | Possibly after waiting | Honor `Retry-After`, budget, and repeatability |
| HTTP `503` | Possibly on some APIs | Backoff, jitter, deadline, side-effect risk |
| HTTP `400/422` | Usually do not retry verbatim | Fix request or business payload |
| Timeout after sending `POST` | **No blind retries** | Reconcile or use server-supported idempotency key |
| HTTP `200` with `DECLINED` | Not a network error | Handle business outcome |

**Critical hazard:** a client sends `POST /payments` and times out. No HTTP response does not mean the server did not commit the transaction. When mapping errors, pass enough signal to the orchestration layer to mark remote state **UNKNOWN**, rather than returning `FAILED` and spawning a duplicate request.

You can add a `remoteOutcomeCertainty` field such as `UNKNOWN` or `CONFIRMED_REJECTED` if the domain needs to distinguish them. Never assume "no response = no side effect." An idempotency key works only when the server actually supports it and defines its scope.

## 12. Observability: logs, metrics, and traces carry different data volumes

### 12.1. Safe structured logging

Example sanitized event:

~~~json
{
  "event": "remote_http_call_failed",
  "dependency": "payment-provider",
  "operation": "authorizePayment",
  "method": "POST",
  "routeTemplate": "/payments",
  "failureKind": "HTTP_STATUS",
  "httpStatus": 429,
  "providerRequestId": "req_8fa2",
  "attempt": 2,
  "elapsedMillis": 317,
  "bodyTruncated": false,
  "retryableCandidate": true
}
~~~

`retryableCandidate` is operational metadata, **not the final retry decision**; the decision must factor in method, idempotency, attempt count, deadline, and partner policy.

Never log `requestBody`, `responseBody`, `Authorization`, or full URIs. If debug logging exists, audit access policies and logger layouts so `cause` is not accidentally printed raw into general logs.

### 12.2. Keep metric labels low-cardinality

Good metric labels: `dependency`, `operation`, `method`, `failureKind`, and status class `2xx/4xx/5xx`. Avoid `providerRequestId`, customer IDs, raw URLs, exception messages, or unbounded error codes in metric labels because of high cardinality.

A useful metric set includes:

- Transport error rate by `failureKind`.
- HTTP `429` and `5xx` rate by dependency/operation.
- Request latency, per-attempt latency, and retry counts.
- Body truncation counts when exceeding the diagnostic budget.
- Contract/schema error counts and business rejection rates.

### 12.3. Distributed tracing

Traces/spans link calls across services. Spans can carry status and failure kind as safe attributes linked to a trace ID. Never attach bodies or secret headers as span attributes. If the partner returns a request ID, store it as a controlled span attribute—not as a high-cardinality metric label.

## 13. Security during exception mapping

Server-supplied data is **untrusted input**, even over HTTPS from a familiar provider. Exceptions or error responses may reflect personal data sent in the request.

Watch for:

- **Header injection / log forging:** request IDs containing CR/LF, control characters, or excessive length. Filter characters and cap length before logging.
- **Bodies containing secrets:** an error page may echo query strings or tokens. Never retain raw bodies.
- **Long Unicode strings:** bound by bytes at read time and characters at display time to avoid OOM or bloated error strings.
- **Library exception messages:** can embed host, path, URL, or upstream snippets; never append them to user-facing messages.
- **Cause/stack trace:** helpful internally, yet loggers may print them automatically. Enable only in controlled environments/sinks.
- **External storage:** error trackers, alerting tools, and APMs may forward metadata externally; apply allowlist policies before exporting data.
- **File upload payloads:** never place file bytes, PII-bearing filenames, or internal file paths in exceptions.
- **Normalized external responses:** your application API should return a safe error code and correlation ID rather than stack traces or raw upstream responses.

Storage bounds go beyond byte counts in exceptions: consider retention, access permissions, lookup by correlation ID, and procedures for purging accidentally logged sensitive data.

## 14. Testing error-mapping design

Effective tests verify both **what is retained** and **what is stripped**.

| Simulated scenario | Outcome to verify |
| --- | --- |
| DNS failure before request sent | `failureKind=DNS/TRANSPORT`, `httpStatus=null`, typed cause preserved |
| Untrusted TLS certificate | `failureKind=TLS`, no fabricated HTTP `500` |
| Connection reset while reading response | I/O error mapped; status kept if headers arrived; cause preserved |
| HTTP `429` + valid `Retry-After` | Preserves `429` and parsed/bounded wait; no invalid auto-retry |
| HTTP `422` + JSON `code=LIMIT_EXCEEDED` | Retains valid code only; strips `detail` containing PII |
| HTTP `500` with 5 MB body | Not buffered completely into diagnostics; truncation flag set per budget |
| HTTP `500` HTML body | HTML not parsed into a business code |
| HTTP `200` non-contract JSON | `CONTRACT`, not labeled transport failure |
| HTTP `202` still processing | Returns pending/operation ID per contract; not marked completed |
| Oversized or CR/LF `X-Request-ID` | Rejected/normalized ID; no log injection |
| URL with email or token in query | Logs contain only route template; no query or secret |
| Cause message with sensitive data | Structured logs omit raw cause/message |
| HTTP `503` failing mid-body read | `503` status preserved; `failureKind=RESPONSE_BODY_IO` |
| Timeout after POST possibly committed | Remote outcome is unknown; retry policy uses idempotency/reconciliation |
| Body with UTF-8 sliced mid-character | Truncated sample not used to judge JSON validity |
| Multi-layer exception wrappers | Cause chain preserved without losing status/provider code |

Use WireMock or MockWebServer to produce statuses, headers, large bodies, slow responses, and socket drops. For real TLS/DNS, use integration environments with controlled certificates and resolvers. Test logging via a mock appender and assert directly that output **contains no** tokens, emails, raw bodies, full URLs, or sensitive message strings.

When testing large bodies, verify **memory/buffer bounds at the read layer**, not just logged string lengths. Truncating after the whole body enters RAM defeats resource bounding.

## 15. Comprehensive scenario exercise

A ticketing application calls a partner via `POST /reservations` with a custom correlation ID. The partner can return:

1. `409 Conflict` with code `RESERVATION_EXISTS` and a valid request ID.
2. `429 Too Many Requests` with `Retry-After: 3`.
3. `502 Bad Gateway` returning a large HTML page echoing part of a URL containing a user email.
4. HTTP `200` with JSON `{"state":"DECLINED","detail":"..."}`.
5. Timeout immediately after sending the body; the partner may have already created the ticket.

Design `RemoteCallException` and `CallDiagnostic` so that:

- The orchestration layer distinguishes HTTP errors, business rejections, and timeouts.
- Operators see dependency/operation, status, request ID, attempt, and latency without viewing the full payload.
- Neither HTML nor email appears in exceptions or logs.
- On `429`, retry eligibility can be assessed by policy without assuming POST is automatically safe.
- On timeout, remote state is marked unknown with a lookup/idempotency step.
- Tests prove sensitive data never crosses the adapter boundary.

**Acceptance criteria:** errors are classified structurally, root causes are preserved for permitted investigation, diagnostic data stays within defined budgets, and private data is never exposed.

## 16. Key points to remember

1. **Exception mapping must preserve truth at each layer:** no response differs from HTTP `4xx/5xx`; HTTP status differs from business outcome.
2. **Diagnostic info needs a budget:** bound bytes read, field lengths, header sets, and retained fields—before logging even begins.
3. **Prefer structured data:** dependency, operation, route template, HTTP status, failure kind, validated provider code, request ID, attempt, and duration.
4. **Keep cause while controlling exposure:** preserve the cause chain on exceptions without automatically dumping raw messages/stack traces to logs or public API responses.
5. **Base retries on real state:** timeouts after state-mutating requests can leave server state unknown; require idempotency or reconciliation.
6. **Test bad cases too:** multi-MB bodies, error HTML, schema-invalid JSON, malicious headers, mid-stream disconnects, and deeply wrapped exceptions.

A reliable HTTP client provides enough data to explain failures and operate systems while strictly bounding collected payloads. This forms the foundation for service-integration adapters with solid observability, security, and resilience to abnormal networks.
