# Distinguishing Success at the Network, HTTP, and Business Layers

## 1. Why Can an HTTP Call "Succeed" While the Work Still Fails?

When building an HTTP client for a service-integration application, saying "the API call succeeded" is not precise enough. A request may reach the server and receive HTTP `200 OK` while the transaction is declined; conversely, receiving `409 Conflict` still means the client communicated with the server and received an explicit decision. Checking only "was an exception thrown?" or "is the status code 200?" leads systems to record wrong outcomes, retry improperly, and create duplicate transactions.

Within the **HTTP Client Overview** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, this lesson lays the groundwork for designing reliable HTTP clients: accurately reading signals across connections, URIs/headers, responses, authentication, timeouts, retries, and business outcomes. Every single request must be evaluated across **three separate layers**.

| Evaluation Layer | Question to Answer | Typical Evidence | What This Layer Does **Not** Guarantee |
| --- | --- | --- | --- |
| **Transport / Network** | Did the client send/receive and read the required HTTP response? | A valid HTTP response exists and the body was fully read per the active handler; or a DNS, connection, TLS, timeout, or I/O error occurred | Status is `2xx`; the business operation succeeded |
| **HTTP** | What does the server's status code mean per the protocol and API contract? | `2xx` HTTP-level processing success; `3xx` redirection/conditional; `4xx` request-side issue; `5xx` server/infrastructure issue | The ultimate business goal completed |
| **Business** | Does the outcome satisfy the operation's goal and rules? | JSON payload, resource state, domain error codes, API contract, asynchronous job result | Matching the HTTP status code or the absence of client exceptions |

**Core rule:** receiving an HTTP response signals that communication occurred; `2xx` indicates successful HTTP processing per that code's semantics; **only the business contract** determines whether the work achieved its goal, is pending, or was rejected.

### Three Outcomes to Distinguish

Suppose the application calls a payment service to confirm a transaction:

1. **Network succeeded, HTTP non-2xx:** the client receives `HTTP 422` with JSON `{"code":"INVALID_AMOUNT"}`. The server replied completely; the request was invalid.
2. **Network and HTTP succeeded, business failed:** the client receives `HTTP 200` with `{"decision":"DECLINED","reason":"INSUFFICIENT_FUNDS"}`. The API processed a valid request, yet the payment was declined.
3. **Network and HTTP succeeded, business incomplete:** the client receives `HTTP 202 Accepted` with a path to check progress. The server accepted the job; payment completion cannot yet be claimed.
4. **Network failed, business unknown:** the client sends a payment-creation request and times out waiting for the response. The server **may have processed it** before the connection dropped; do not conclude the payment definitely failed.

In example (2), "declined" can be a **valid business outcome** of an authorization check. Distinguish *the API successfully executing the evaluation* from *the user's desire for the payment to be approved*.

## 2. Request Lifecycle and Decision Points

```mermaid
flowchart TD
    A["Build request: URI, method, headers, body"] --> B["DNS / connect / TLS / send request"]
    B --> C{"Response received and read?"}
    C -- "No" --> N["Transport failure; server-side processing state may be unknown"]
    C -- "Yes" --> D["Inspect status, headers, and body per contract"]
    D --> E{"HTTP status?"}
    E -- "2xx" --> F{"Business operation finished?"}
    E -- "3xx / 4xx / 5xx" --> G["Handle redirect, cache, error, or conditional retry"]
    F -- "Yes" --> H["Business completed"]
    F -- "In progress" --> I["Pending: poll status / webhook"]
    F -- "Declined" --> J["Negative business outcome"]
    F -- "Cannot read/interpret body" --> K["Response contract error"]
```

The typical path includes name resolution, connection setup (plus TLS for HTTPS), sending the request, receiving status/headers, and reading/decoding the body. Failures can happen at **any** point. Opening a TCP/TLS connection **does not** prove the request finished sending. Receiving the status line **does not** prove the entire body was read—especially with streaming responses.

In applications using JDK `HttpClient.send(..., BodyHandlers.ofString(...))`, the method returning `HttpResponse<String>` indicates the body was collected into a string. With `WebClient` or streaming APIs, receiving the status before subscribing to or consuming the entire body does not mean stream reading completed. With HTTP/2, streams can share one connection; "connection alive" and "specific request succeeded" are distinct signals.

Also separate two kinds of *unknown*:

- **No complete response:** the client lacks evidence to tell how far the server received or processed the request, especially when failure occurs after sending the body.
- **Response received without usable business data:** status `200` with JSON missing a required field, violating the schema, or containing an undefined state; treat this as a **contract violation**, never silently mark it successful.

## 3. Reading HTTP Status Codes Semantically

### 3.1. The 2xx Group: Request Processed at the HTTP Level

| Status | Common Meaning | Can Business Success Be Concluded? |
| --- | --- | --- |
| `200 OK` | Request processed; body represents the result per API | Only after validating body and business conditions |
| `201 Created` | Resource created; may include `Location` | Confirms resource creation if API follows standard contract; still verify ID and required state |
| `202 Accepted` | Request accepted for processing, possibly not yet started | **Cannot conclude completion**; must track job/resource |
| `204 No Content` | Request processed, response has no body | Valid for operations like `DELETE` if contract states so; do not attempt to parse JSON |
| `206 Partial Content` | Returns partial representation for a range request | Does not mean the entire content was downloaded |

`2xx` does not mean "every business step succeeded completely." For example, a system creates a record with `201` while the record is in `PENDING_REVIEW` state, whereas the workflow target is `ACTIVE`. Record-creation outcome and workflow completion must be tracked separately.

### 3.2. The 3xx, 4xx, 5xx Groups: An HTTP Response Was Received

- **3xx:** `301/302/307/308` specify redirection under defined conditions. A client may follow redirects automatically, leaving the application seeing only the final status. For requests carrying bodies or tokens, review redirect policy and destination hosts; never forward sensitive headers to another origin by default. `304 Not Modified` is a valid response to a conditional request and is only usable when a matching cached copy exists; do not treat it simply as an error because it is "not 2xx."
- **4xx:** `400` bad request; `401` valid authentication required; `403` insufficient permission; `404` not found; `409` state conflict; `422` syntactically valid content that cannot be processed per business rules; `429` rate limited. These are **valid HTTP responses**, not DNS/TCP failures.
- **5xx:** `500` server processing error; `502` gateway received an invalid upstream response; `503` temporarily unavailable; `504` gateway timed out waiting for upstream. The client received a status from an HTTP component, but cannot assume whether the final service produced side effects.

A `400` or `409` is sometimes a **normal handleable outcome** in application logic: displaying input validation errors, reporting an existing resource, or running conflict resolution. It remains an unsuccessful HTTP result under `2xx` criteria, yet it is not a network outage.

Statuses like `429` or `503` may carry a `Retry-After` header. Retry only when the method, API contract, rate-limit policy, and operation repeatability allow. Error responses may use the *Problem Details* structure (e.g., `type`, `title`, `status`, `detail`); regardless of format, parse the error body per contract instead of merely printing a generic "HTTP error."

## 4. Determining Business Success from the API Contract

HTTP status is the first signal, yet business decisions also rely on:

- **Domain states:** `APPROVED`, `DECLINED`, `PENDING`, `CANCELLED`; understand what each state means.
- **Required fields:** `paymentId`, `orderId`, resource version, amount, and currency; check for missing, blank, or mistyped fields.
- **Workflow completion criteria:** a background task was accepted but has not finished; a record was created awaiting approval.
- **Business error codes and custom conventions:** e.g., a legacy system returning `200` with `{"success":false,"errorCode":"LIMIT_EXCEEDED"}`. This must not be treated as business success.
- **Post-write consistency:** where high certainty is required, query resource state or await a reliable webhook; never assume every system finishes synchronously.

Example of three HTTP `2xx` responses leading to different actions:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"paymentId":"pay_123","decision":"APPROVED"}
```

→ **Completed** if the contract defines `APPROVED` as terminal and required fields are valid.

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"paymentId":"pay_124","decision":"DECLINED","reason":"INSUFFICIENT_FUNDS"}
```

→ **Business rejected**; do not automatically retry like a network error.

```http
HTTP/1.1 202 Accepted
Location: /operations/op_125
Retry-After: 5
```

→ **In progress**. Poll the tracking resource per API instructions or await a webhook. Never report "payment succeeded" merely upon receiving `202`. `Location` and `Retry-After` here illustrate an API supporting status tracking; not every `202` response mandates both headers.

**API design note:** APIs should use proper HTTP status semantics and consistent error bodies. However, a real-world integration HTTP client must work with the existing contract—even when an API wraps business errors inside `200`. Place error normalization inside that service's adapter so the rest of the application receives a clean result model.

## 5. Modeling Outcomes: Do Not Collapse Everything into a Boolean

A method returning `boolean success` discards vital information. At a minimum, separate these branches:

| Application Outcome | Complete HTTP Response? | HTTP Status | Business State | Handling Direction |
| --- | --- | --- | --- | --- |
| `TRANSPORT_FAILURE` | No | None or insufficient to use | **UNKNOWN** if request may have reached server | Record cause; check idempotency before retrying |
| `HTTP_NOT_SUCCESS` | Yes | Outside accepted HTTP criteria for the operation | Unconfirmed / per error contract | Handle `401`, `409`, `429`, `5xx` per policy |
| `BUSINESS_REJECTED` | Yes | Often `2xx` in error-wrapping API examples | Rejected | Return reason to caller; do not blindly retry |
| `BUSINESS_PENDING` | Yes | Usually `202`, sometimes `200` | Incomplete | Track job/status |
| `BUSINESS_COMPLETED` | Yes | Valid status per contract | Complete and valid data | Forward result |
| `CONTRACT_ERROR` | May have valid status | Any | Cannot conclude because response has invalid format/semantics | Report integration error, preserve safe diagnostics |

The **UNKNOWN** state is critical in distributed systems. For example, after sending `POST /payments`, the service records the payment, and then a proxy drops the connection before the client receives the response. Retrying immediately with a fresh request can charge twice. Use a service-supported **idempotency key** or query by request/transaction ID to reconcile; call again only when deduplication guarantees exist.

An API may express business rejection with a `4xx` status and error body instead of `200`. Technically the outcome is `HTTP_NOT_SUCCESS`, while the adapter can map it to a *business rejection* for domain handling. Both perspectives should remain distinct in logs and metrics.

## 6. Java Example with JDK `HttpClient`: Classifying All Three Layers

This Java 17+ snippet uses `java.net.http.HttpClient` and **Jackson** (`jackson-databind`) to parse JSON. Assumed contract for `POST /api/authorizations`:

- `200` + `decision=APPROVED` and valid `paymentId`: business completed; `decision=DECLINED`: rejected.
- `202`: request is being processed and progress can be queried.
- Any status other than `200`/`202`: classify by HTTP group; an unexpected `2xx` is also a contract error for this specific endpoint.
- The service honors `Idempotency-Key` to prevent duplicates when the caller retries the same operation.

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Map;

public final class PaymentClient {
    enum Outcome {
        TRANSPORT_FAILURE, HTTP_NOT_SUCCESS, CONTRACT_ERROR,
        BUSINESS_PENDING, BUSINESS_REJECTED, BUSINESS_COMPLETED
    }

    record Evaluation(Outcome outcome, Integer httpStatus, String detail) {}

    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();
    private final ObjectMapper mapper = new ObjectMapper();

    public Evaluation authorize(String orderId, String idempotencyKey) {
        final String body;
        try {
            body = mapper.writeValueAsString(Map.of("orderId", orderId));
        } catch (JsonProcessingException e) {
            throw new IllegalArgumentException("Cannot serialize request", e);
        }

        HttpRequest request = HttpRequest.newBuilder(
                    URI.create("https://payments.example/api/authorizations"))
                .timeout(Duration.ofSeconds(6))
                .header("Accept", "application/json")
                .header("Content-Type", "application/json")
                .header("Idempotency-Key", idempotencyKey)
                .POST(HttpRequest.BodyPublishers.ofString(body, StandardCharsets.UTF_8))
                .build();

        final HttpResponse<String> response;
        try {
            response = client.send(request,
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt(); // Preserve cancellation signal
            return new Evaluation(Outcome.TRANSPORT_FAILURE, null,
                    "Interrupted; server outcome may be unknown");
        } catch (IOException e) { // DNS, connect, TLS, timeout, read...
            return new Evaluation(Outcome.TRANSPORT_FAILURE, null,
                    e.getClass().getSimpleName());
        }

        int status = response.statusCode();
        if (status == 202) {
            String location = response.headers().firstValue("Location")
                    .orElse("Use API contract to query operation status");
            return new Evaluation(Outcome.BUSINESS_PENDING, status, location);
        }
        if (status < 200 || status >= 300) {
            return new Evaluation(Outcome.HTTP_NOT_SUCCESS, status,
                    "Inspect status, safe error fields and Retry-After");
        }
        if (status != 200) {
            return new Evaluation(Outcome.CONTRACT_ERROR, status,
                    "Unexpected 2xx for this endpoint");
        }

        try {
            JsonNode payload = mapper.readTree(response.body());
            if (payload == null || !payload.hasNonNull("decision")) {
                return new Evaluation(Outcome.CONTRACT_ERROR, status,
                        "Missing decision");
            }
            String decision = payload.path("decision").asText();
            return switch (decision) {
                case "DECLINED" ->
                    new Evaluation(Outcome.BUSINESS_REJECTED, status,
                            payload.path("reason").asText("Not specified"));
                case "APPROVED" -> {
                    String paymentId = payload.path("paymentId").asText("");
                    yield paymentId.isBlank()
                        ? new Evaluation(Outcome.CONTRACT_ERROR, status,
                                "Missing paymentId")
                        : new Evaluation(Outcome.BUSINESS_COMPLETED, status,
                                paymentId);
                }
                default ->
                    new Evaluation(Outcome.CONTRACT_ERROR, status,
                            "Unknown decision: " + decision);
            };
        } catch (JsonProcessingException e) {
            return new Evaluation(Outcome.CONTRACT_ERROR, status,
                    "Invalid JSON response");
        }
    }
}
```

**How to read the code:**

1. `IOException` or `InterruptedException` during sending/reading → transport failure; no safe conclusion about server-side effects. `HttpTimeoutException`, DNS errors, and TLS errors are concrete cases to record separately in telemetry.
2. `HttpResponse<String>` returned → inspect status first; do not blindly parse JSON from an HTML error page or empty body. For `202`, return **pending**.
3. For status `200`, validate JSON and business state. Contract-violating JSON is classified as **CONTRACT_ERROR** rather than "success."
4. `Idempotency-Key` works only when the server **actually supports it and defines its validity window**; merely adding the header on the client does not guarantee deduplication.

In production code, inject `HttpClient`, `ObjectMapper`, base URI, and timeout configuration via the constructor for testability. Enforce body size limits, sanitize error details, and establish retry/observability policies in a shared client layer. The snippet above focuses on **outcome classification**, not a full production client.

### Comparing Default Behavior Across HTTP Clients

| Java API | Upon Receiving HTTP 404/500 | What Is Needed for Business Evaluation |
| --- | --- | --- |
| JDK `HttpClient.send(...)` | Usually returns `HttpResponse` with `statusCode()`; `4xx`/`5xx` statuses alone do not throw an HTTP-status exception | Inspect status, headers, and body, then map per contract |
| Spring `RestClient.retrieve()` | By default treats `4xx`/`5xx` as errors and throws corresponding exceptions; customizable via `onStatus(...)` | Catch/map status exceptions and validate payload on `2xx` |
| Spring `WebClient.retrieve()` | By default turns `4xx`/`5xx` into an error signal in the reactive pipeline; customizable via `onStatus(...)` | Handle error signals, status, and domain JSON; `exchangeToMono(...)` grants full response control |

Merely having a framework API throw an exception **does not** turn it into a network error. For example, `WebClientResponseException.NotFound` proves an HTTP `404` arrived, whereas connection failures raise different exception types. With `RestClient.exchange(...)` or `WebClient.exchangeToMono(...)`, the callback author is responsible for inspecting status branches. With reactive/streaming clients, errors can also surface while **consuming the body**, even after headers arrive.

## 7. Timeouts, Retries, and Outcome Uncertainty

When the client lacks a complete response, never immediately equate that with "the server did not receive the request":

| Failure Point | What Does the Client Know for Sure? | How to Handle Retries? |
| --- | --- | --- |
| DNS resolution failed / connection refused | No connection was established to target; this request did not reach the endpoint over that connection | May perform bounded retries after verifying config, DNS, and network |
| TLS handshake failed | No valid HTTPS channel established | Fix trust/certificate/protocol; blind retries rarely help |
| Timeout waiting for response **after sending request** | Unknown whether the server committed the change | Use idempotency key, status lookup, or reconciliation |
| Connection dropped while reading body | Status may be known, but response is incomplete | Never treat incomplete data as success; consider retries based on operation semantics |
| HTTP `429`/`503` | Clear response received, yet request did not meet HTTP success criteria | Check `Retry-After`, exponential backoff, and jitter; cap attempt count |
| HTTP `400`/`401`/`403`/`422` | Request rejected at HTTP level; cause may be in body | Fix request or token/permissions; do not retry verbatim indefinitely |
| `200` + `DECLINED` | Server issued a business decision | Pass decision to caller; do not retry like an infrastructure failure |

**Idempotent** means sending the same request multiple times has the same intended effect on server state (e.g., `GET`, or `PUT`/`DELETE` when the server honors their semantics). It does not mean every call returns the identical status or incurs zero cost. `POST` requests creating orders or payments are generally **not idempotent by default**; they require an API-provided mechanism. Safe retrying also depends on the error code, the stage at which failure occurred, and the flow's overall retry budget.

Distinguish timeouts: *connection timeout* bounds establishing a connection; *request/response timeout* bounds waiting for a request/response exchange per the client API; *read/stream timeout* may require separate configuration for slow reads or streaming. Setting `connectTimeout` alone **does not** cover the remaining timeouts. Track total request duration, retry count, and caller deadline so multiple layers do not multiply request volume unexpectedly.

## 8. Observing and Testing Across All Three Layers

A dashboard counting only "success when no exception" or relying solely on `status < 400` is insufficient. Collect independent signals:

- **Transport:** DNS, connect, TLS, timeout, body-read errors, cancellations, total duration; separate requests that received a response from those that did not.
- **HTTP:** method, normalized endpoint name, status code, `2xx`/`3xx`/`4xx`/`5xx` groups, `Retry-After` when relevant; account for `304` and redirects.
- **Business:** `completed`, `pending`, `rejected`, `unknown`, `contract_error`; transition rate from pending to terminal states.
- **Correlation:** request ID, trace ID, operation/idempotency ID, attempt number. Never log access tokens, secrets, card numbers, or full personal data; avoid high-cardinality variable IDs inside metric URL labels.

Structured log example (illustrative data):

```json
{
  "service": "payment-provider",
  "operation": "authorize",
  "transport": "response_received",
  "httpStatus": 200,
  "businessOutcome": "rejected",
  "reasonCode": "INSUFFICIENT_FUNDS",
  "attempt": 1,
  "latencyMs": 187,
  "correlationId": "req-7f2a"
}
```

These fields answer both *Is the payment provider healthy over HTTP?* and *What is the transaction approval rate?* Those are two distinct metrics and must not be conflated. A service can return plenty of `200` responses while approval rates drop due to business rules or partner policies.

### Simulation Scenario Matrix

Use a fake HTTP server or tools such as WireMock/MockWebServer (matching your stack) to deliberately generate responses and network faults:

| Scenario | Expected Adapter Behavior |
| --- | --- |
| HTTP `200` + `APPROVED`, all fields present | `BUSINESS_COMPLETED` |
| HTTP `200` + `DECLINED` | `BUSINESS_REJECTED`, no automatic retry |
| HTTP `200` + malformed JSON / missing `decision` | `CONTRACT_ERROR` |
| HTTP `202` + operation ID/`Location` per contract | `BUSINESS_PENDING`, with follow-up polling path |
| HTTP `204` on endpoint allowing no-body | Success per contract, no body parsing |
| HTTP `204` on endpoint requiring JSON | `CONTRACT_ERROR` |
| HTTP `400`/`401`/`403`/`409`/`422` | Recognize HTTP response, map error code/actionable handling |
| HTTP `429` with `Retry-After` | Conditional, bounded retry |
| HTTP `503`/`504` | Record HTTP error; do not infer side effects from status alone |
| DNS/TLS/connect failure | Transport failure; dedicated diagnostics |
| Server receives `POST` then drops connection before response | Server outcome **UNKNOWN**; reconcile/idempotency before retrying |
| Body truncated mid-stream after headers/status arrived | Never mark successful before full body is read |
| Redirect to another host | Enforce redirect policy and credential protection |
| `202` followed by job ending as `FAILED` | Record initial acceptance, yet final business failure |

In retry tests, assert **the number of requests sent** and **the number of side effects** on the fake server—not just the final exception or status. This is especially crucial for state-mutating `POST` transactions.

## 9. Decision Checklist for an HTTP Client

When finalizing an external service adapter, verify in order:

1. **Was the required response received and read?** If not: log the transport error type, mark remote outcome as *unknown* when applicable, and apply safe retry rules.
2. **What do HTTP status/headers say?** Distinguish `2xx`, `3xx`, `4xx`, `5xx`; handle redirects, auth, rate limits, and error bodies per contract.
3. **Does the response match the format promised by the endpoint?** Check content type when required, schema, required fields, status enums, and empty-body cases.
4. **Is the business goal completed, rejected, or still pending?** Return structured outcomes instead of booleans. For `202`, define how completion is tracked.
5. **If retrying, is the operation safe to repeat?** Check method, idempotency key, transaction ID, retry cap, and deadline.
6. **Are diagnostic signals sufficient?** Record status, error category, duration, correlation ID, attempt count, and business outcome; scrub sensitive data.

### Short Case Exercise

A booking application sends `POST /bookings`, receives `HTTP 201` with `{"bookingId":"b17","state":"PENDING_PAYMENT"}`. The UI must display **reserved, awaiting payment** if defined by the contract, not "booking completed" when the workflow requires payment. If the client subsequently times out during another call and retries, it must query the booking via request ID/idempotency key before creating another booking.

**Remember:** *transport success*, *HTTP success*, and *business goal completion* are three independent conclusions. A reliable HTTP client preserves all three signals so callers make sound decisions when encountering business rejections, asynchronous processing, network failures, and uncertain outcomes.
