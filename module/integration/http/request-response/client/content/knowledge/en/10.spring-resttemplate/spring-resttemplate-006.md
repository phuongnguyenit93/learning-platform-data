# ResponseErrorHandler and Error Mapping

When calling a service through **Spring RestTemplate**, an HTTP response with an error code does not automatically turn into a business result object. By default, RestTemplate inspects the status code and throws an exception for many 4xx/5xx responses. However, **HTTP errors, network errors, decoding errors, and business errors are four distinct situations**: each requires its own classification, observability, and retry decision.

For example, the customer service returns `404` when a user does not exist; the payment service returns `409` when an idempotency key was already processed; the API gateway returns `504` while the upstream operation may already have committed. If you catch every `RestClientException` and return `Optional.empty()`, the application conflates "not found" with "service broken"; if you retry every exception, a write operation can execute twice.

This lesson belongs to the **Spring RestTemplate** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module, aiming to build reliable integration HTTP clients: request/response configuration, authentication, timeouts, retries, connections, observability, and abnormal network testing. The focus is **`ResponseErrorHandler`**, RestTemplate's default mechanism, and mapping technical failures into business states that applications can handle safely. Examples use Java 17+ and Spring Framework 6.x APIs; check the corresponding Javadoc when changing major versions.

> **Foundational rule:** `ResponseErrorHandler` processes **an HTTP response that was received**. It cannot determine the business outcome of a request when the client times out or loses the connection before receiving a response; that situation may be **UNKNOWN**, not FAILED by default.

## 1. Four Error Classes to Distinguish

In a service-integration HTTP client, classify failures along observable boundaries:

| Situation Class | Examples | How RestTemplate Typically Surfaces It | What Can Be Inferred |
| --- | --- | --- | --- |
| **Transport** | DNS unresolved, connection refused, reset, read timeout | `ResourceAccessException` wrapping an I/O cause (depending on `ClientHttpRequestFactory`) | Client had a communication failure; if the request left, business outcome may be undetermined |
| **HTTP error response** | `400`, `404`, `409`, `429`, `500`, `503`, `504` | Under the default handler, typically `RestClientResponseException` and subclasses | Status/headers/body came from an HTTP response; semantics depend on the API contract |
| **Serialization/decoding** | Malformed JSON, unsupported media type, mismatched body shape | May be `RestClientException` related to message conversion/extraction | A response may have arrived, yet could not be decoded into the application's target type |
| **Business outcome** | Body `{"status":"PENDING"}` despite HTTP `200`; or `202 Accepted` | Does not necessarily throw an exception | Server may only have acknowledged receipt of the command, without completing the task |

Processing position inside RestTemplate:

```mermaid
flowchart TD
    A[Application calls RestTemplate] --> B[Build request and write body]
    B --> C[ClientHttpRequestFactory / HTTP transport]
    C -->|I/O error, no complete HTTP response| T[ResourceAccessException or corresponding transport error]
    C -->|Receive ClientHttpResponse| D{ResponseErrorHandler.hasError}
    D -->|true| E[handleError: map HTTP error]
    E --> F[Exception thrown by handler or handler-defined behavior]
    D -->|false| G[Response extractor / HttpMessageConverter]
    G --> H[ResponseEntity or DTO]
    H --> I[Inspect business status in body]
    I --> J[SUCCEEDED / PENDING / REJECTED / UNKNOWN]
    F --> K[Application error policy / reconciliation]
    T --> K
```

Key takeaways from this flow:

- `hasError(...)` decides whether a response enters `handleError(...)`.
- If `hasError(...)` returns `false`, the response proceeds to standard extraction/deserialization; that **does not guarantee** the body matches the success DTO.
- If `handleError(...)` throws an exception, `getForObject(...)` or `exchange(...)` does not return a normal HTTP result to the caller.
- If a failure occurs **before receiving an HTTP response**, there is no `ClientHttpResponse` for the error handler to inspect.
- On HTTP `200` with a body carrying a business error code, the application must inspect the content itself; the default handler does not know service-specific contracts.

### An Empty Response Is Not the Same as Receiving No Response

`HTTP 204 No Content` is a complete HTTP response signaling success per endpoint semantics despite having no body. `RestTemplate.exchange(..., Void.class)` or `ResponseEntity<Void>` can be used when only status/headers are needed.

Conversely, a read timeout before receiving a status or an EOF mid-response must never be turned into a fake `204`. The client has no proof the server finished the action. Especially for payment POSTs, communication failures after sending a request typically require an **idempotency key** or operation lookup for reconciliation.

## 2. What Does RestTemplate Do by Default with 4xx/5xx Statuses?

By default, RestTemplate uses `DefaultResponseErrorHandler`. The handler inspects `ClientHttpResponse` and typically treats **4xx/5xx** status codes as errors. When handling an error response, the handler may read the body, charset, and headers to build an informative exception.

A useful exception hierarchy when separating HTTP error responses from I/O errors:

```text
RestClientException
├─ RestClientResponseException       (has HTTP status, headers, and body)
│  ├─ HttpClientErrorException       (4xx group)
│  │  ├─ BadRequest                  (400)
│  │  ├─ Unauthorized                (401)
│  │  ├─ Forbidden                   (403)
│  │  ├─ NotFound                    (404)
│  │  ├─ Conflict                    (409)
│  │  └─ TooManyRequests             (429)
│  ├─ HttpServerErrorException       (5xx group)
│  └─ UnknownHttpStatusCodeException (non-standard codes where applicable)
└─ ResourceAccessException          (request/response I/O failure)
```

This diagram is **simplified for practical use**: exact subclasses and non-standard status handling can vary across Spring versions. Do not rely on the diagram to assert every non-standard code always throws `UnknownHttpStatusCodeException`. In Spring 6.x, `HttpStatusCode` can represent codes outside the `HttpStatus` enum; check `getStatusCode().value()` as an integer against the specific contract.

Example mapping table:

| HTTP Status | Typical Exception with Default Handler | Correct Interpretation at Integration Layer |
| --- | --- | --- |
| `200` / `201` | Does not throw based on status | Read body/headers and validate business state |
| `202 Accepted` | Does not throw based on status | Request accepted; work may still be `PENDING` |
| `204 No Content` | Does not throw based on status | Success without body; do not attempt to parse empty JSON |
| `400 Bad Request` | `HttpClientErrorException.BadRequest` | Validate request and contract errors; usually do not retry identical payload |
| `401 Unauthorized` | `HttpClientErrorException.Unauthorized` | Check token/credentials and refresh rules |
| `403 Forbidden` | `HttpClientErrorException.Forbidden` | Missing permissions; not solved by blind retries |
| `404 Not Found` | `HttpClientErrorException.NotFound` | Could be absent resource, wrong route, or broken dependency; check endpoint |
| `409 Conflict` | `HttpClientErrorException.Conflict` | Version conflict, concurrent state change, or idempotency conflict |
| `429 Too Many Requests` | `HttpClientErrorException.TooManyRequests` | Shed load, honor `Retry-After` and retry budget |
| `500 Internal Server Error` | `HttpServerErrorException.InternalServerError` | Server failed, though for write commands rollback is not guaranteed |
| `502` / `503` / `504` | `HttpServerErrorException` or subclass | Received HTTP error response from server/gateway; upstream outcome may remain unclear |

Do not assume every `4xx` is "permanent" or every `5xx` is "transient". For instance, a `404` from an operation-status lookup API may reflect **eventual consistency lag** rather than "never received the request"; a `409` may carry the prior execution result under an idempotency contract.

### Calling `exchange()` Does Not Bypass the Error Handler

`RestTemplate.exchange(...)` lets you specify method, headers, body, and receive `ResponseEntity<T>`. However, it **still runs through the error handler** before converting the response into `ResponseEntity<T>`. Thus, the snippet below does not let you read `404` under default settings:

```java
ResponseEntity<UserDto> result = restTemplate.exchange(
        "https://api.example/users/{id}",
        HttpMethod.GET,
        HttpEntity.EMPTY,
        UserDto.class,
        42);

// If upstream returns 404, the default handler throws an exception
// before result is assigned.
```

To branch on `404`, catch the appropriate exception or explicitly change the error policy. Never assume switching from `getForObject(...)` to `exchange(...)` disables default error handling.

## 3. The `ResponseErrorHandler` Contract

The `org.springframework.web.client.ResponseErrorHandler` interface defines two responsibilities:

1. `boolean hasError(ClientHttpResponse response) throws IOException`: determines whether the response is an error according to policy.
2. `handleError(...)`: handles a response marked as an error; typically throws an exception meaningful to the application.

Modern Spring APIs provide an overload accepting request context `handleError(URI url, HttpMethod method, ClientHttpResponse response)`. Version 6.x retains the legacy response-only method, with default/overload behavior depending on the exact version. For version-specific compatibility, check the locked Spring version and verify which overload is actually invoked.

```java
import java.io.IOException;
import java.net.URI;
import org.springframework.http.HttpMethod;
import org.springframework.http.client.ClientHttpResponse;
import org.springframework.web.client.ResponseErrorHandler;

public final class LoggingErrorHandler implements ResponseErrorHandler {
    @Override
    public boolean hasError(ClientHttpResponse response) throws IOException {
        return response.getStatusCode().isError();
    }

    @Override
    public void handleError(ClientHttpResponse response) throws IOException {
        throw new IOException("Remote HTTP error " +
                response.getStatusCode().value());
    }

    @Override
    public void handleError(
            URI url,
            HttpMethod method,
            ClientHttpResponse response) throws IOException {
        handleError(response);
    }
}
```

This example only illustrates the **callback contract** and is not production-ready: it drops status/headers/error body and throws an `IOException` with little context. In production, a proper exception should retain status, remote error code, request ID, contract retryability, and safely loggable fields.

**Important execution rules:**

- `hasError(...)` should rely on simple status/policy checks. Do not arbitrarily **drain the response body inside `hasError(...)`** because the response stream is usually single-read; the handler or message converter may not be able to read it again.
- `handleError(...)` may read the error body, but must bound its size and clarify stream ownership. Avoid reading the body a second time in the caller.
- If `hasError(...)` returns `false` for `404`, `RestTemplate` continues to the response extractor; an error JSON will not magically turn into a valid `UserDto`.
- Error handlers do not receive DNS/connect errors when no HTTP response exists. Alongside the error handler, the application still must catch `ResourceAccessException` or corresponding I/O exceptions.
- Error handlers should be **stateless/thread-safe** because `RestTemplate` and interceptors can be shared across threads. Complete configuration before concurrent use.

## 4. Prefer Defaults, Then Map Exceptions at the Adapter Boundary

In many APIs, the simplest and most durable strategy is keeping `DefaultResponseErrorHandler` and catching `RestClientResponseException` inside a dedicated upstream adapter. This avoids reimplementing framework status reading, body buffering, charset handling, and error code mapping.

Customer-lookup adapter example per REST contract (Java 17+):

```java
import java.util.Optional;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpEntity;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.RestTemplate;

record UserDto(long id, String displayName) {}

final class CustomerGateway {
    private final RestTemplate restTemplate;

    CustomerGateway(RestTemplate restTemplate) {
        this.restTemplate = restTemplate;
    }

    Optional<UserDto> findById(long id) {
        try {
            ResponseEntity<UserDto> response = restTemplate.exchange(
                    "https://api.example/users/{id}",
                    HttpMethod.GET,
                    HttpEntity.EMPTY,
                    UserDto.class,
                    id);

            return Optional.ofNullable(response.getBody());
        } catch (HttpClientErrorException.NotFound notFound) {
            // Apply ONLY when contract GET /users/{id}: 404 = does not exist.
            return Optional.empty();
        } catch (RestClientResponseException httpError) {
            // HTTP error response received: preserve status and safe diagnostics.
            throw new UpstreamHttpException(
                    "Customer API failed with HTTP " +
                    httpError.getStatusCode().value(),
                    httpError.getStatusCode().value(),
                    httpError);
        } catch (ResourceAccessException transportError) {
            throw new UpstreamUnavailableException(
                    "Customer API transport failure", transportError);
        }
    }
}

final class UpstreamHttpException extends RuntimeException {
    private final int status;
    UpstreamHttpException(String message, int status, Throwable cause) {
        super(message, cause);
        this.status = status;
    }
    int status() { return status; }
}

final class UpstreamUnavailableException extends RuntimeException {
    UpstreamUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Here the adapter returns `Optional.empty()` **only because** `GET /users/{id}` clearly contracts "404 = non-existent". A `404` from `/payments/{id}` or an operation lookup endpoint can mean something else. Also distinguish `200` with an actually null body from `204`: `Optional.ofNullable(...)` fits only if the API permits representing an absent user via a bodyless response. If the contract mandates a JSON object on `200`, treat a null body as a **protocol/contract error**, not `Optional.empty()`.

**Never catch every `RestClientException` and return empty.** Doing so hides malformed requests, missing permissions, rate limits, upstream failures, and JSON parse errors; callers lose the ability to decide retries, surface errors, or mark operations unknown.

### Boundary Between Technical Exceptions and Business Exceptions

The HTTP adapter layer should translate upstream errors into **structured exception types or outcome values** understood by the service layer, rather than leaking Spring subclasses across the entire application. Yet do not discard crucial diagnostics:

- HTTP status and standardized upstream error code.
- Request/correlation ID, endpoint template, and attempt number.
- Contract-defined retryability; never infer solely from `5xx`.
- Business outcome state: rejected, pending, or `UNKNOWN`.
- Technical root cause kept as `cause` for debugging, without exposing sensitive internals to UI.

This decouples business logic from `RestTemplate` and smooths any future move to `RestClient`/`WebClient`.


## 5. Reading Error Bodies for Structured Error Codes

A reliable API returns errors with at least **HTTP status**, **application error code**, **user-safe display message**, and **correlation ID**. Relying solely on `exception.getMessage()` risks leaking full URLs, payloads, or operational details into logs/UI. Separate technical context from business error codes.

Example response following **Problem Details (RFC 9457)**, media type `application/problem+json`:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
X-Request-ID: req-a8b7

{
  "type": "https://errors.example/idempotency-conflict",
  "title": "Operation conflicts with existing request",
  "status": 409,
  "detail": "Operation key is already associated with another payload",
  "instance": "/problems/req-a8b7",
  "code": "IDEMPOTENCY_PAYLOAD_MISMATCH"
}
```

Under RFC 9457, standard members are `type`, `title`, `status`, `detail`, and `instance`; `code` is an **API-defined extension**. The wire HTTP status remains the primary signal; the JSON `status` field is body metadata that should be checked for consistency. Never blindly trust error body values if the server/gateway is untrusted or misbehaving.

### Parse Structurally, with Fallback for Malformed Bodies

Java example with Jackson, usable inside an adapter catching `RestClientResponseException`:

```java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.web.client.RestClientResponseException;

@JsonIgnoreProperties(ignoreUnknown = true)
record ApiProblem(
        String type,
        String title,
        Integer status,
        String detail,
        String instance,
        String code) {}

final class ErrorBodyDecoder {
    private final ObjectMapper mapper;

    ErrorBodyDecoder(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    ApiProblem tryParse(RestClientResponseException error) {
        byte[] raw = error.getResponseBodyAsByteArray();

        // Bounds the application parse step; also bound response reading itself
        // to reliably protect against oversized error bodies.
        if (raw == null || raw.length == 0 || raw.length > 16_384) {
            return null;
        }

        try {
            return mapper.readValue(raw, ApiProblem.class);
        } catch (JsonProcessingException malformed) {
            return null;
        }
    }
}
```

Because upstream error responses may be HTML, plain text, a different JSON schema, or 0 bytes, **never assume every `RestClientResponseException` holds valid Problem Details**. If parsing fails, keep the `HTTP status`, endpoint template, and technical error category for diagnostics; never overwrite the upstream failure with a generic "parse failed" error that erases the original HTTP status.

**Memory limit note:** `getResponseBodyAsByteArray()` returns the body already collected by the default handler. Checking `raw.length` **afterwards** only caps subsequent processing, **not memory already allocated while reading the body**. If a partner can return huge or untrusted error bodies, enforce bounded reading inside a custom handler, cap response sizes at the transport/gateway, or use bounded streaming.

### Never Map Solely on `title` or Free-Form Messages

To distinguish business errors, rely on status + stable schema error codes, for example:

| HTTP Status | Remote Error Code | Suggested Application Action (Illustrative Contract) |
| --- | --- | --- |
| `404` | `USER_NOT_FOUND` | Return non-existent state for user lookup |
| `404` | `OPERATION_NOT_VISIBLE_YET` | Keep reconciling state; do not conclude command never ran |
| `409` | `VERSION_CONFLICT` | Fetch latest version and resolve conflict |
| `409` | `IDEMPOTENCY_PAYLOAD_MISMATCH` | Do not retry same key with different payload; raise integration error |
| `429` | `RATE_LIMITED` | Inspect `Retry-After` and perform bounded retry if safe |
| `503` | `MAINTENANCE` | Back off/conditional retry; do not flood requests |
| `500` | No valid body | Record upstream failure and keep business state `UNKNOWN` if request had side effects |

This table shows an **illustrative contract**; codes like `USER_NOT_FOUND` are not HTTP standards. Partners must document their schemas and meanings; clients should include a fallback for unrecognized future codes to avoid crashing or misinterpreting failures as success.

## 6. When Should You Write a Custom `ResponseErrorHandler`?

Keeping the default handler is a good choice if the application only needs exception mapping at adapter boundaries. A **custom handler** is useful when multiple adapters must enforce uniform HTTP error rules, or when you want to cap error body reads from upstreams before building an exception.

However, custom handlers carry risks:

- Reading the stream twice loses data or breaks parsing.
- Collapsing all statuses into one exception destroys accurate retry logic.
- Suppressing `404` to "return normally" while the message converter tries to parse error JSON as the success DTO.
- Swallowing `IOException` or `5xx` statuses and returning fake success responses.
- Putting untrusted payloads into messages/logs, leaking credentials or personal data.

Below is a handler that **bounds error bytes read from the response stream**, categorizes several statuses, and stores the numeric HTTP status. Assumes Spring Framework 6.x and Java 17+:

```java
import java.io.IOException;
import java.net.URI;
import java.nio.charset.StandardCharsets;

import org.springframework.http.HttpMethod;
import org.springframework.http.client.ClientHttpResponse;
import org.springframework.web.client.ResponseErrorHandler;

class RemoteApiException extends RuntimeException {
    private final int status;
    private final String remoteCategory;

    RemoteApiException(int status, String remoteCategory) {
        super("Remote service returned HTTP " + status);
        this.status = status;
        this.remoteCategory = remoteCategory;
    }

    public int status() { return status; }
    public String remoteCategory() { return remoteCategory; }
}

public final class BoundedApiErrorHandler implements ResponseErrorHandler {
    private static final int MAX_ERROR_BYTES = 8_192;

    @Override
    public boolean hasError(ClientHttpResponse response) throws IOException {
        return response.getStatusCode().isError();
    }

    @Override
    public void handleError(ClientHttpResponse response) throws IOException {
        mapError(response);
    }

    @Override
    public void handleError(
            URI url, HttpMethod method, ClientHttpResponse response)
            throws IOException {
        mapError(response);
    }

    private void mapError(ClientHttpResponse response) throws IOException {
        int status = response.getStatusCode().value();

        // Bounded read to avoid buffering an untrusted error body into RAM.
        byte[] sample = response.getBody().readNBytes(MAX_ERROR_BYTES + 1);
        boolean truncated = sample.length > MAX_ERROR_BYTES;

        // Do not print raw sample to logs. If parsing is needed, bound size,
        // validate content type/charset/schema, and handle truncation separately.
        String category = switch (status) {
            case 400, 422 -> "INVALID_REQUEST";
            case 401, 403 -> "ACCESS_DENIED";
            case 404 -> "NOT_FOUND";
            case 409 -> "CONFLICT";
            case 429 -> "RATE_LIMIT";
            default -> "UPSTREAM_FAILURE";
        };
        if (truncated) {
            category = "OVERSIZED_ERROR_BODY";
        }

        throw new RemoteApiException(status, category);
    }
}
```

In this example, `getBody()` is read up to `8,193` bytes and the handler throws an exception **containing no raw body**. If truncated at the threshold, the underlying connection may no longer qualify for reuse: the framework/transport handles closing resources accordingly, and the client accepts this tradeoff to bound memory. `StandardCharsets` is imported but unused in the snippet and can be removed in real code. If you need to parse error JSON inside the handler, check media type, charset, size, and loggable fields; never parse a truncated slice as complete JSON.

### Registering the Handler at Configuration Time

```java
import org.springframework.web.client.RestTemplate;

RestTemplate template = new RestTemplate();
template.setErrorHandler(new BoundedApiErrorHandler());

// From here on, getForObject/exchange calls will
// use the installed error handler when an HTTP response arrives.
```

Never swap the error handler on **a shared RestTemplate** amid concurrent calls. Configure the client once before publishing the bean into the application. Handlers should be stateless or use thread-safe state.

### Falling Back to the Default Mechanism

A common variation extends `DefaultResponseErrorHandler`, customizing only a few special statuses and calling `super.handleError(...)` for the rest to retain default body details and exceptions. Be sure to override the exact overload called by your Spring version's `RestTemplate`; overriding only the legacy method while calls invoke the context-aware overload can silently bypass custom policy. Define overrides clearly per version, test every status, or keep the simpler adapter pattern catching default exceptions.

## 7. Receiving `ResponseEntity` Even for Errors: Consistent Handling

In some systems (proxies, raw-response adapters, reconciliation workflows), developers want to **inspect every status directly** without the default error handler throwing exceptions. You can configure a policy that marks no status as an error:

```java
import java.io.IOException;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpEntity;
import org.springframework.http.ResponseEntity;
import org.springframework.http.client.ClientHttpResponse;
import org.springframework.web.client.ResponseErrorHandler;
import org.springframework.web.client.RestTemplate;

RestTemplate rawTemplate = new RestTemplate();
rawTemplate.setErrorHandler(new ResponseErrorHandler() {
    @Override
    public boolean hasError(ClientHttpResponse response) throws IOException {
        return false;
    }

    @Override
    public void handleError(ClientHttpResponse response) throws IOException {
        // Never invoked if hasError always returns false.
    }
});

ResponseEntity<String> response = rawTemplate.exchange(
        "https://api.example/users/{id}",
        HttpMethod.GET, HttpEntity.EMPTY, String.class, 42);

int httpStatus = response.getStatusCode().value();
String rawBody = response.getBody();

if (httpStatus == 404) {
    // Handle per GET /users/{id} contract.
} else if (httpStatus >= 500) {
    // Handle upstream failure; do not assume business rollback.
} else if (httpStatus >= 200 && httpStatus < 300) {
    // Parse success body per agreed schema.
}
```

Here the response type is `String.class` to avoid mixing **success DTO** schemas with **error DTO** schemas before checking the status. Using `UserDto.class` could make Spring attempt to deserialize `application/problem+json` into `UserDto` on HTTP `404`, or fail with a converter error on mismatched media types.

**Consequence:** when `hasError(...)` always returns false, **the application itself** bears full responsibility for classifying every error response. Never configure "ignore all errors" on a shared `RestTemplate` and forget status checks at some call sites. A dedicated adapter with safe response types is far safer.

### Is Ignoring 404 Alone in `hasError` Enough?

Not necessarily. Overriding `hasError` to return false solely for `404` passes the response through to the extractor; it **does not automatically turn `404` into `Optional.empty()`**. If the error response carries `{"error":"USER_NOT_FOUND"}` while the client specifies `UserDto.class`, parsing can fail or yield a DTO with missing fields.

For simple GET lookups, **catching `HttpClientErrorException.NotFound` and mapping per contract** is usually less surprising. If you must handle raw responses across multiple statuses, fetch `ResponseEntity<String>` or `byte[]` first, then decode per branch schema.

## 8. Mapping HTTP Statuses to Business Result Kinds

Large systems should not let controllers or jobs call `getForObject(...)` directly and switch on every HTTP status. Centralize mapping inside the **gateway/adapter** so the service layer receives stable domain outcomes.

Example outcome types for a payment command:

```java
public enum PaymentResultKind {
    CONFIRMED_SUCCESS,
    CONFIRMED_REJECTED,
    PENDING,
    UNKNOWN
}

public record PaymentResult(
        PaymentResultKind kind,
        String operationId,
        Integer httpStatus,
        String remoteCode) {}
```

Depending on API contract, the same HTTP status can carry different meanings:

| Status and Data | Suggested Application Outcome | Mandatory Conditions |
| --- | --- | --- |
| `201` with transaction ID and valid `SUCCEEDED` status | `CONFIRMED_SUCCESS` | Verify operation ID, currency, amount, and response consistency |
| `202` with operation ID | `PENDING` | Reliable polling/callback channel exists |
| `400`/`422` validation | `CONFIRMED_REJECTED` | Contract guarantees zero side effects and final rejection |
| `409` with `DUPLICATE_OPERATION` code | May query prior operation | Never blindly treat duplicate as final failure or success |
| `429` | Temporarily unexecuted/throttled per contract | Bounded retry with idempotency; preserve prior attempt tracking |
| `500`/`502`/`503`/`504` | Usually `UNKNOWN` for side-effecting commands | Server may have processed before failing; requires reconciliation |
| Read timeout / reset | `UNKNOWN` if request may have been sent | Do not assume rollback |
| GET lookup `404` | Not found | Only under an explicit lookup contract |

These state names are business examples, **not Spring defaults**. For pure read APIs, `503` can map to "temporarily unavailable"; for write APIs, the same status may require reconciliation because the server could have partially processed it.

**Common trap:** setting `retryable=true` for every `5xx` in a custom handler and letting a framework automatically retry an order-creation POST. Safe retries depend not only on status, but also on idempotency, replayable bodies, deadlines, backoff, `Retry-After`, and prior attempt states.


## 9. Network Errors Bypass `ResponseErrorHandler`

Even the most detailed custom handler never sees cases lacking a valid HTTP response:

- Domain name resolution failure (DNS failure).
- TCP connect refused, TLS handshake failure, or unreachable proxy.
- Socket reset while the client is sending the request.
- Server received and finished processing the request, but the response was lost in transit.
- Client received response headers, yet the body truncated mid-stream, causing read or deserialization failures.

In RestTemplate, I/O errors thrown by the request factory are normally wrapped in `ResourceAccessException`. Yet once a request has been sent, receiving `ResourceAccessException` **does not mean** the server rolled back. In payment apps, persist the operation ID and verify the outcome through a business status channel.

### Distinguishing Connection-Wait, Response-Wait, and Overall Deadline Timeouts

| Phase | Error Examples | Usable Evidence |
| --- | --- | --- |
| Connect/DNS/TLS | Connection refused, connect timeout | If certain the request was never transmitted on **any attempt**, that attempt did not run on the server |
| Sending request | Broken pipe, reset mid-body | Server may have received part or all of the body; state needs verification |
| Waiting for response | Read timeout or gateway timeout | Server may still be running or already committed; do not conclude failed |
| Reading response body | Truncated JSON, mid-stream I/O error | Client received status yet could not confirm the business result |
| Multi-attempt retries | Final attempt hits connect timeout | Never erase history of earlier attempts that may have succeeded |

`connectTimeout` and `readTimeout` belong on the **transport/request factory**, not `ResponseErrorHandler`. Depending on `ClientHttpRequestFactory` (JDK, Apache HttpClient 5, or another transport), exact configuration and exception types differ.

For an operation spanning multiple attempts, enforce an **overall deadline** and cap retry count. A 2-second connect wait + 4-second response wait per retry does not guarantee the total operation finishes in 4 seconds.

### Spring `RestTemplate` with Apache HttpClient 5

Example creating a synchronous client sharing a connection pool and timeouts in Apache HttpClient 5:

```java
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.core5.util.Timeout;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestTemplate;

PoolingHttpClientConnectionManager manager =
        new PoolingHttpClientConnectionManager();
manager.setMaxTotal(80);
manager.setDefaultMaxPerRoute(16);

RequestConfig requestConfig = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofSeconds(1))
        .setResponseTimeout(Timeout.ofSeconds(3))
        .build();

CloseableHttpClient httpClient = HttpClients.custom()
        .setConnectionManager(manager)
        .setDefaultRequestConfig(requestConfig)
        .build();

RestTemplate restTemplate = new RestTemplate(
        new HttpComponentsClientHttpRequestFactory(httpClient));

// httpClient lifecycle is managed and closed on application shutdown.
// RestTemplate is shared; finish configuring before serving requests.
```

This is an **illustrative configuration**, omitting full TLS settings, connection TTLs, and connect timeouts. Add `ConnectionConfig.setConnectTimeout(...)` per your HttpClient 5 version as needed, plus shutdown management for `CloseableHttpClient`. Use `ResponseErrorHandler` solely to classify received responses—never try to turn it into transport configuration.

**Do not create a new RestTemplate and Apache client per request.** Shared connections reduce handshake overhead and enforce per-route resource bounds. Pools do not eliminate business uncertainty after read timeouts.

## 10. Retry Based on Policy, Not on a Single Exception

When building a retry policy, consider at least: **method**, **endpoint semantics**, **replayable request body**, **observed error**, **idempotency**, **Retry-After**, **deadline**, and **attempt count**.

| Situation | Consider Retrying? | Conditions |
| --- | --- | --- |
| Read-only GET hits connect/read timeout | Usually yes, within limits | Avoid overloading upstream; apply backoff/jitter and deadline |
| GET receives `429` | Yes | Honor `Retry-After` if valid and within budget |
| GET receives `503` | Yes | Retry only a few times with total cap; avoid retry storms |
| Order-creation POST hits read timeout | **Not automatically** | Server may have committed; require idempotency key and status lookup/reconciliation |
| POST receives `500` after sending | Insufficient evidence to retry safely | Server may have persisted data before failing response |
| State-changing PATCH | Depends on patch contract | Verify operation idempotency or concurrency/version control |
| `400`/`422` invalid input | Usually no | Payload must be corrected before resending |
| `401` expired token | May refresh/reauth per contract | Cap attempts, prevent infinite loops, do not leak credentials |
| `409` version conflict | Do not retry blindly | Fetch latest version and resolve business conflict |

An HTTP exception thrown by `DefaultResponseErrorHandler` **does not tell you** whether the request is retryable. `HttpServerErrorException` can arrive after the server performed side effects. Meanwhile, `ResourceAccessException` can mean a connect timeout before sending or a read timeout after sending; distinguishing them requires reliable transport/attempt telemetry.

### Parsing `Retry-After` Safely

`Retry-After` can be a non-negative integer in seconds or an HTTP-date formatted timestamp. Never assume:

```java
int seconds = Integer.parseInt(
        exception.getResponseHeaders().getFirst("Retry-After"));
```

This fails when the header is missing, holds an HTTP-date, or overflows integer bounds. Parse according to RFC rules, cap maximum wait duration, account for clock skew on HTTP-dates, and add jitter where appropriate. The header is only a **server hint**—it does not override total deadlines, attempt limits, or idempotency requirements.

### Timeout After Commit: Outcome Is UNKNOWN

A scenario:

```mermaid
sequenceDiagram
    participant A as Service A (RestTemplate)
    participant B as Service B (Billing)
    participant DB as DB B
    A->>B: POST /charges + Idempotency-Key
    B->>DB: Commit charge
    DB-->>B: Success
    B--xA: Response lost
    Note over A: ResourceAccessException: read timeout
    A->>B: GET /operations/{operationId}
    B-->>A: SUCCEEDED + chargeId
    Note over A: Confirmed success, no duplicate charge created
```

If the server provides neither idempotency keys nor a status lookup API, the client cannot guarantee "exactly once" semantics merely by raising timeouts and retrying. You must update the integration contract or add a reconciliation workflow.

## 11. Logging, Tracing, and Error-Handling Security

In production code, never log `RestClientResponseException.getResponseBodyAsString()` verbatim by default. Error bodies can hold personal data, identifiers, access tokens, HTML debug stack traces, or untrusted partner content.

Useful observability fields:

| Field | How to Record | Purpose |
| --- | --- | --- |
| Method and endpoint | `GET /users/{id}`, not URLs with raw IDs/queries | Group by endpoint without high metric cardinality |
| HTTP status | `404`, `409`, `429`, `503`, or null when no response | Separate HTTP errors from transport errors |
| Remote error code | E.g., `IDEMPOTENCY_PAYLOAD_MISMATCH` if schema-verified | Diagnose contract violations |
| Failure category | `HTTP_4XX`, `HTTP_5XX`, `CONNECT`, `READ_TIMEOUT`, `DECODE`, `UNKNOWN` | Dashboards and retry policies |
| Correlation/trace ID | System-issued header verified safe | Distributed tracing across services |
| Duration and attempt count | Measured at the call boundary | Measure latency and retry amplification |
| Operation ID | In access-controlled logs/traces, not metric labels | Reconcile side-effecting operations |
| Retry decision | `NOT_RETRYABLE`, `RETRY_AFTER`, `RECONCILE` | Explain why the app retried or kept `UNKNOWN` |

Spring provides `ClientHttpRequestInterceptor` to inject correlation headers and observe requests/responses before or after execution. Yet **request interceptors and `ResponseErrorHandler` serve distinct responsibilities**: interceptors wrap HTTP execution; error handlers decide whether an HTTP response counts as an error once RestTemplate receives it.

An interceptor that reads the response body to log before handing the response to decoding can exhaust the body stream. When multi-read access is genuinely needed, `BufferingClientHttpRequestFactory` can help in certain setups, though buffering increases memory overhead and is unsuitable for logging large or sensitive payloads. Prefer observing statuses, safe headers, and bounded metadata over full payloads.

### Security Principles for Error Messages

- Never include raw exception messages carrying URLs/tokens/bodies in end-user API responses.
- Expose only business errors with stable codes and curated messages.
- Redact `Authorization`, `Cookie`, `Set-Cookie`, API keys, and sensitive parameters.
- Bound error bodies, verify media type/charset, and protect parsers from unbounded untrusted input.
- Do not let remote error bodies directly dictate retry policy; combine code allowlists, statuses, and contracts.
- Never reflect one tenant's error details to another tenant; protect status lookup endpoints with authorization.
- Keep `cause` in internal exceptions, sanitizing before logging or externalizing messages.

## 12. Testing `DefaultResponseErrorHandler` with `MockRestServiceServer`

Spring Test provides `MockRestServiceServer` to simulate HTTP responses at the `RestTemplate` layer without making real network calls. It fits tests of **HTTP status → exception → business mapping** independent of DNS, sockets, or live upstreams.

Example with JUnit Jupiter and Spring Test:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.RestTemplate;

class RestTemplateDefaultErrorTest {
    @Test
    void notFoundBecomesHttpException() {
        RestTemplate template = new RestTemplate();
        MockRestServiceServer server =
                MockRestServiceServer.createServer(template);

        server.expect(requestTo("https://api.example/users/42"))
                .andExpect(method(HttpMethod.GET))
                .andRespond(withStatus(HttpStatus.NOT_FOUND)
                        .contentType(MediaType.APPLICATION_JSON)
                        .body("{\"code\":\"USER_NOT_FOUND\"}"));

        HttpClientErrorException.NotFound error = assertThrows(
                HttpClientErrorException.NotFound.class,
                () -> template.getForObject(
                        "https://api.example/users/42", String.class));

        assertEquals(404, error.getStatusCode().value());
        assertTrue(error.getResponseBodyAsString()
                .contains("USER_NOT_FOUND"));
        server.verify();
    }
}
```

This test shows `getForObject(...)` throws under the default handler even when the error response body is valid JSON. Inspecting the error body in a **test** is fine; never print raw bodies similarly in production logs.

### Testing a Custom Handler and 409 Status

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestTemplate;

class RestTemplateCustomErrorTest {
    @Test
    void conflictMapsToDomainCategory() {
        RestTemplate template = new RestTemplate();
        template.setErrorHandler(new BoundedApiErrorHandler());

        MockRestServiceServer server =
                MockRestServiceServer.createServer(template);

        server.expect(requestTo("https://api.example/orders/7"))
                .andExpect(method(HttpMethod.PUT))
                .andRespond(withStatus(HttpStatus.CONFLICT)
                        .body("{\"code\":\"VERSION_CONFLICT\"}"));

        RemoteApiException error = assertThrows(
                RemoteApiException.class,
                () -> template.exchange(
                        "https://api.example/orders/7",
                        HttpMethod.PUT,
                        org.springframework.http.HttpEntity.EMPTY,
                        String.class));

        assertEquals(409, error.status());
        assertEquals("CONFLICT", error.remoteCategory());
        server.verify();
    }
}
```

This example **maps HTTP status to a technical category**, without distinguishing `VERSION_CONFLICT` from `IDEMPOTENCY_PAYLOAD_MISMATCH`. If business logic needs finer distinctions, parse the error body against the agreed schema with size bounds and proper fallbacks.

### Testing a `200` Containing a Business Error State

The default handler does not recognize `{"status":"REJECTED"}` as an error when HTTP status is `200`. Add service-layer tests for this:

```java
// Test idea:
// Upstream: HTTP 200, {"operationId":"op-42","status":"REJECTED"}
// RestTemplate does not throw an HTTP exception.
// Adapter parses DTO and maps it to REJECTED state per API contract.
```

This test matters because "no exception thrown" **does not mean** the operation succeeded. Conversely, when `202` means `PENDING`, the adapter must not return `CONFIRMED_SUCCESS` merely because the status is `2xx`.


## 13. Realistic Testing: Network Failures, Malformed Bodies, and Contracts

`MockRestServiceServer` is great for status-mapping tests, yet it is **not** the only test tool you need. To distinguish connect timeouts, read timeouts, partial response bodies, or server commits followed by dropped responses, run **integration tests against a real HTTP test server** (e.g., MockWebServer, WireMock, or a local test server depending on your environment). Ensure `RestTemplate` uses a `ClientHttpRequestFactory` matching production for the aspects under test.

### Minimum Test Matrix

| Case | Expected Adapter Behavior |
| --- | --- |
| `GET /users/42` returns `200` + valid user JSON | Returns `UserDto`, error handler not invoked for 2xx |
| `GET /users/42` returns `404 USER_NOT_FOUND` | Returns not found **if** contracted, never lumped with timeouts |
| `GET /users/42` returns `503` | Upstream error, bounded retry or temporarily unavailable response |
| HTTP `204` without body | Treated as success per endpoint; no forced JSON parse |
| HTTP `202` with operation ID | `PENDING`, saves ID and polls final outcome |
| HTTP `409 VERSION_CONFLICT` | Maps conflict; caller refreshes version |
| HTTP `409 IDEMPOTENCY_PAYLOAD_MISMATCH` | Rejects mismatched payload/key; no blind retries |
| HTTP `429` with `Retry-After: 2` | Parses wait hint, enforces total deadline and retry policy |
| HTTP `500` with HTML body | Does not crash forcing Problem Details parse; preserves status and falls back |
| HTTP `502`/`504` from gateway | Treated as HTTP error response; does not assume upstream didn't commit |
| HTTP `200` with schema-invalid JSON | Decode/contract error, not treated as success |
| HTTP `200` with `{"status":"REJECTED"}` | Maps business failure despite no HTTP exception |
| Connection refused | No HTTP status; surfaces corresponding transport failure |
| Server receives POST, commits, then closes socket | Persists `UNKNOWN` state, then reconciles operation ID |
| Unusually large error body | Bounded read/parse, no memory exhaustion |
| Wrong `Content-Type` or charset header | Error parser falls back cleanly; preserves HTTP status |
| Concurrent requests | Stateless/thread-safe handler; correlation IDs do not mix across calls |
| Multiple retries | Operation ID preserved and retry budget respected |

**Contract testing with partners:** verify not only HTTP codes but also error semantics. Does the partner guarantee `400` causes zero side effects? Does `409` return the prior operation's result? Is `Retry-After` valid? Is the status API strongly consistent and how long are operation records retained? Without clear answers, exception mapping alone cannot make retries safe.

### Testing "Server Committed but Response Lost"

Steps to simulate:

1. Generate a stable operation ID in the client and persist state `CREATED`.
2. Send POST to the fake server with an idempotency key and payload.
3. Fake server records the simulated side effect once, then **closes the connection before sending a response**.
4. Client `RestTemplate` encounters an I/O error or incomplete response.
5. Gateway transitions state to `UNKNOWN` instead of `FAILED`.
6. Client calls the status API with the **same operation ID**; fake server returns `SUCCEEDED`.
7. Client concludes success from the lookup without creating a second command.
8. Retrying the same key/payload (if API-supported) must not increase side effects; reusing the key with a different payload must be rejected per contract.

This test exposes a classic mistake: retrying after a read timeout with a **new operation ID** executes the action twice. It also verifies error handling beyond `ResponseErrorHandler`: I/O errors must never be silently converted into a fabricated HTTP `500`.

## 14. Comparing Error Handling Across RestTemplate, RestClient, and WebClient

When maintaining RestTemplate while evaluating Spring `RestClient` or `WebClient`, separate **HTTP invocation API semantics** from **business error policies**.

| Topic | RestTemplate | RestClient | WebClient |
| --- | --- | --- | --- |
| Programming model | Synchronous, direct method calls | Synchronous, fluent API | Reactive, returns `Mono`/`Flux` |
| Common HTTP error hook | `ResponseErrorHandler` | `defaultStatusHandler(...)`, `onStatus(...)`, or `exchange(...)` | `onStatus(...)`, `exchangeToMono(...)`, or pipeline status handlers |
| Default on 4xx/5xx | Typically throws `HttpClientErrorException`/`HttpServerErrorException` | `retrieve()` typically throws `RestClientResponseException` | `retrieve()` typically emits `WebClientResponseException` in reactive pipeline |
| Transport errors | Typically `ResourceAccessException` | Typically `ResourceAccessException` or transport error per request factory | Typically `WebClientRequestException` or connector error |
| Manual status handling | Custom handler / catching response exception | `exchange(...)` | `exchangeToMono(...)` |
| Body streaming | Per request factory and message converters | Per request factory and converters | Per reactive codecs and backpressure |
| Retries | Not resolved for business logic by handler | Needs dedicated retry policy | Reactor `retryWhen` resubscribes, requiring idempotency |

**Common ground:** no API automatically turns a post-commit timeout into a certain business outcome. All three require deadlines, idempotency, operation tracking, tracing, and network fault tests.

Migrating from RestTemplate to `RestClient` should never be a blind method rename. Review where status handling, exception types, interceptors, request factories, timeouts, and response body consumption live. For `WebClient`, remember publishers are lazy: retry/resubscription can trigger extra attempts.

## 15. Case Study Exercise: Order and Payment Service

An application uses `RestTemplate` to call two upstreams:

**Customer API:** `GET /customers/{id}` returns `200` with a DTO or `404 USER_NOT_FOUND`. When upstream fails with `503`, the application must report the system unavailable rather than treating the user as non-existent.

**Payment API:** `POST /charges` may return `201 SUCCEEDED`, `202 PROCESSING`, `409 IDEMPOTENCY_PAYLOAD_MISMATCH`, or `504`. If disconnected after sending, the app cannot know whether the charge was created.

### Design Requirements

- Use `RestTemplate` with the default handler or a custom handler preserving clear status/cause.
- Customer API adapter returns `Optional<Customer>` **only** when contracted `404 = non-existent`; `503` must remain a dependency failure.
- Payment API adapter generates an operation ID / idempotency key **before** sending; outcomes are `CONFIRMED_SUCCESS`, `PENDING`, `CONFIRMED_REJECTED`, and `UNKNOWN`.
- `504` or read timeout after POST must never automatically map to `CONFIRMED_REJECTED`.
- Provide status lookup and durable reconciliation when outcomes cannot be confirmed.
- Logs must never include card numbers, tokens, payment payloads, or verbatim error bodies.

### Analyzing Sample Responses

| Observation | Reasonable Mapping |
| --- | --- |
| Customer GET returns `404 USER_NOT_FOUND` | `Optional.empty()` if contracted |
| Customer GET returns `503` | `UpstreamUnavailableException` or equivalent structured error |
| Payment POST returns `201` + `chargeId`, `SUCCEEDED` | `CONFIRMED_SUCCESS` after verifying body |
| Payment POST returns `202 PROCESSING` | `PENDING` and persist operation ID |
| Payment POST returns `409 IDEMPOTENCY_PAYLOAD_MISMATCH` | Reject payload change under same key; fix caller logic |
| Payment POST returns `504` | `UNKNOWN`; look up prior operation status |
| Payment POST hits read timeout | `UNKNOWN`; do not issue a fresh POST with a new key |
| Payment status lookup returns `SUCCEEDED` | Mark succeeded; do not create another charge |

**Self-Check Questions:**

1. Why can `exchange(...)` still throw `HttpClientErrorException.NotFound`?
2. Does `hasError(...)` see an `IOException` during DNS or TCP connect?
3. Why is overriding `hasError` to return false for `404` insufficient to get `Optional.empty()`?
4. When should you catch `RestClientResponseException` versus `ResourceAccessException`?
5. Why is reading the response body inside `hasError(...)` error-prone?
6. Why doesn't checking `getResponseBodyAsByteArray().length` after the default handler bound memory while reading the body?
7. Is `Retry-After` always an integer number of seconds?
8. Does a POST receiving `504` guarantee the server did not commit?
9. Why must status-mapping unit tests be paired with dropped-response network tests?
10. What fields belong in a domain exception instead of storing only a message string?

**Hints:** (1) `exchange` still uses the error handler. (2) No. (3) The response extractor may still try to parse the error body into the success DTO. (4) HTTP error response vs. transport error. (5) The body stream is usually single-read. (6) The body was already buffered into memory before checking length. (7) No, it can be an HTTP-date. (8) No. (9) Timeouts do not prove a transaction didn't execute. (10) Status, remote error code, category, operation/correlation ID, and a sanitized cause.

## 16. Production Checklist for `ResponseErrorHandler`

- [ ] Understand that RestTemplate defaults to `DefaultResponseErrorHandler` and throws exceptions on many 4xx/5xx statuses.
- [ ] Distinguish HTTP error responses, transport exceptions, decoding errors, and business statuses inside bodies.
- [ ] Define clear contracts for `404`, `409`, `429`, `500`/`503`/`504`; never collapse them into one type.
- [ ] When keeping the default handler, catch `RestClientResponseException` to safely extract status, headers, error body, and preserve `cause`.
- [ ] When using a custom handler, avoid reading the body in `hasError(...)` and avoid losing the error payload if parsing is needed.
- [ ] Bound error body sizes at **read time**, not only after buffering into a `byte[]`.
- [ ] Do not suppress `404` in a global handler if endpoints differ in semantics.
- [ ] Never classify Retry/Failure solely by status; consider method, idempotency, `Retry-After`, and deadlines.
- [ ] For side-effecting POST/PATCH, lost responses may mean **UNKNOWN**; support operation IDs and reconciliation.
- [ ] Configure timeouts/connection pools on the actual `ClientHttpRequestFactory`; handlers do not replace transport config.
- [ ] Complete `RestTemplate`/handler configuration before multi-threaded use; never mutate policies mid-flight.
- [ ] Log method, route template, HTTP status, error category, and attempt/correlation ID; avoid logging sensitive tokens/bodies.
- [ ] Test HTTP 2xx/202/204, 404, 409, 429, 5xx, malformed/missing bodies, and connect/response network failures.
- [ ] Include an integration test where the server commits the request yet drops the response, ensuring retries don't duplicate side effects.

### References

- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — using `RestTemplate`, `RestClient`, and HTTP clients.
- [Spring Framework — RestTemplate](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/RestTemplate.html) — request execution, error handler, request factory, and response extraction.
- [Spring Framework — ResponseErrorHandler](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/ResponseErrorHandler.html) — `hasError`, `handleError`, and API contract.
- [Spring Framework — DefaultResponseErrorHandler](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/DefaultResponseErrorHandler.html) — default HTTP error response mapping.
- [Spring Framework — RestClientResponseException](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/RestClientResponseException.html) — exception HTTP status, headers, and response body.
- [Spring Framework — MockRestServiceServer](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/test/web/client/MockRestServiceServer.html) — simulating HTTP statuses/responses to test RestTemplate.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — status code meanings, `Retry-After`, and HTTP methods.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) — structure of `application/problem+json` and extension members.
