# onStatus and defaultStatusHandler for Error Handling in Spring RestClient

A service-integrating application may receive **404 Not Found** when a resource does not exist, **409 Conflict** on state conflicts, **429 Too Many Requests** when exceeding quotas, or **503 Service Unavailable** when an upstream is overloaded. These cases all produced an **HTTP response**, yet should not be handled with a blanket rule like "retry anything other than 200". Conversely, DNS errors, TLS errors, connect timeouts, or malformed JSON may not be HTTP status errors at all.

**Spring RestClient** lets you build requests with a fluent API and handle statuses at two levels:

- **onStatus(...)**: rules for **a single call through retrieve()**.
- **defaultStatusHandler(...)**: **default rules on RestClient.Builder**, shared across calls made by the client.

This lesson belongs to the **Spring RestClient** chapter in the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, aiming to design reliable HTTP clients for service integration: URIs, headers, methods, responses, authentication, timeouts, retries, and connection management. The focus of this lesson is **preserving error semantics from the upstream**, mapping them to appropriate business errors, and preventing status handlers from accidentally triggering retries or leaking data.

After studying, you will be able to:

1. Distinguish **HTTP status errors**, **transport exceptions**, **deserialization** errors, and business errors.
2. Understand how **retrieve()** handles 4xx/5xx by default and how to customize it with **onStatus**.
3. Configure **defaultStatusHandler** per upstream and understand handler precedence order.
4. Design exceptions carrying **status, Retry-After, and request ID** without exposing sensitive tokens/bodies.
5. Use **exchange()** when full control over all responses is needed, especially when **404 is a value**; understand that `retrieve` status handlers do not apply to `exchange`.
6. Coordinate retries with idempotency, time limits, backoff, jitter, and resources.
7. Test handler precedence and error mapping with **MockRestServiceServer**, then verify timeouts/redirects with a real transport.

> **Versions:** `RestClient` has been available since **Spring Framework 6.1**. Examples use Java 17+, Spring Framework 6.1/6.2, and compatible JSON converters. APIs may change across versions; consult the JavaDoc of the running dependency. The name **api.example.com** is illustrative only.

## 1. Error types to distinguish before writing handlers

A logical HTTP call consists of multiple steps:

~~~mermaid
flowchart TD
    A["Build request: URI, headers, body"] --> B["DNS, pool, TCP, TLS"]
    B -->|"Cannot connect"| T["Transport exception, usually no status"]
    B -->|"Connected"| C["Send request and wait for response"]
    C -->|"Timeout or reset"| T
    C -->|"HTTP response received"| D{"HTTP status"}
    D -->|"2xx"| E["Read and decode response body"]
    D -->|"4xx / 5xx"| F["Status handler"]
    D -->|"Other status"| G["Handle per HTTP and contract"]
    E -->|"Codec/JSON error"| H["Decode exception"]
    E -->|"Valid format"| I["DTO / ResponseEntity"]
    F --> J["Business / upstream HTTP error"]
~~~

| Case | Response present? | Where should it be handled? |
| --- | --- | --- |
| **400, 401, 403, 404** | Yes | Status handler or gateway error policy. |
| **409, 412, 422** | Yes | Domain error, validation/concurrency control. |
| **429, 502, 503, 504** | Yes | Status handler classifies; retry/rate-limit layer decides next action. |
| **Connect timeout, DNS/TLS error** | Usually no | Catch transport exceptions separately. |
| **200 with invalid JSON** | Success status present | Handle codec/contract error; do not fabricate a 503. |
| **200 with truncated response body** | Headers present, body incomplete | Handle error while reading body; do not treat as success. |

**onStatus and defaultStatusHandler only act once an HTTP response has a status to inspect**. They do not replace the request factory, timeouts, TLS, validation, or serializer error handling.

## 2. Default behavior of retrieve()

A simple call:

~~~java
import org.springframework.web.client.RestClient;

record ProductDto(String id, String name, long stock) {}

RestClient client = RestClient.builder()
        .baseUrl("https://api.example.com")
        .build();

ProductDto product = client.get()
        .uri("/v1/products/{id}", "SKU-42")
        .retrieve()
        .body(ProductDto.class);
~~~

**get().uri(...)** builds the request. **retrieve()** creates a **ResponseSpec** to choose how to read the response and declare status handlers. Calling **body(ProductDto.class)** executes the fetch and decodes the body via a message converter.

By default, for **4xx/5xx** responses, **retrieve()** typically throws a **RestClientResponseException** or a corresponding subclass. Hence, **body(ProductDto.class)** does not by default return an error DTO for a 404/503 response. Example:

~~~java
import org.springframework.web.client.RestClientResponseException;

try {
    ProductDto value = client.get()
            .uri("/v1/products/{id}", "SKU-42")
            .retrieve()
            .body(ProductDto.class);
    // Process value if request succeeded.
} catch (RestClientResponseException ex) {
    int status = ex.getStatusCode().value();
    String retryAfter = ex.getResponseHeaders() == null
            ? null
            : ex.getResponseHeaders().getFirst("Retry-After");
    // Classify HTTP error; do not auto-retry every status.
}
~~~

**4xx/5xx is not the same as a network error**. When a connection cannot be established, Spring typically raises a request/transport error, such as **ResourceAccessException**. When the body contains invalid JSON, an exception can arise from the converter even though the initial status was 200.

### 2.1. toEntity does not bypass status handlers

~~~java
import org.springframework.http.ResponseEntity;

ResponseEntity<ProductDto> result = client.get()
        .uri("/v1/products/{id}", "SKU-42")
        .retrieve()
        .toEntity(ProductDto.class);
~~~

**toEntity** provides status, headers, and body **if the retrieve path completes normally**. However, on 404/503, the handler may throw an exception before returning a `ResponseEntity`. Thus, do not use `toEntity` as a way to receive all error responses as values.

### 2.2. Exceptions to know

| Type | Source | Typically available info |
| --- | --- | --- |
| **HttpClientErrorException** | HTTP 4xx with default error handling | Status, response headers, and error body if read. |
| **HttpServerErrorException** | HTTP 5xx | Status, headers, and error body if read. |
| **RestClientResponseException** | Base class for many HTTP status exceptions | Has status and may have headers/body. |
| **ResourceAccessException** | I/O error while sending/receiving | Transport cause, usually no status. |
| **Other RestClientException** | Codec, contract, or client API | Inspect cause; do not treat every instance as retryable. |
| **Custom domain exception** | Application-declared onStatus/defaultStatusHandler | Status/metadata explicitly preserved by application code. |

Do not catch generic **Exception** to convert everything into 503, because doing so loses error details and may cause upper layers to retry invalid requests.

## 3. onStatus: per-call policy

**ResponseSpec.onStatus** has an overload accepting:

- **Predicate&lt;HttpStatusCode&gt;** to match statuses.
- **ResponseSpec.ErrorHandler** to react when the status matches; the handler receives **request** and **ClientHttpResponse**.

Example mapping 404:

~~~java
final class ProductNotFoundException extends RuntimeException {
    ProductNotFoundException(String id) {
        super("Product not found: " + id);
    }
}

String id = "SKU-42";

ProductDto product = client.get()
        .uri("/v1/products/{id}", id)
        .retrieve()
        .onStatus(
                status -> status.value() == 404,
                (request, response) -> {
                    throw new ProductNotFoundException(id);
                })
        .body(ProductDto.class);
~~~

**onStatus** here only handles 404 for the current request. On 200, the handler does not run; on 429 or 503, this handler does not match either, so subsequent or default handlers process them.

### 3.1. Grouping statuses with predicates

~~~java
import org.springframework.http.HttpStatusCode;

String report = client.get()
        .uri("/v1/reports/{id}", reportId)
        .retrieve()
        .onStatus(
                HttpStatusCode::is5xxServerError,
                (request, response) -> {
                    throw new IllegalStateException(
                            "Report upstream HTTP "
                            + response.getStatusCode().value());
                })
        .body(String.class);
~~~

**is5xxServerError** matches **all 5xx statuses**. If the code intends to retry 502/503/504 but not 501, use a specific predicate; **the status group used for error mapping** is not necessarily the status group eligible for retries.

### 3.2. 409 and 412 are state conflicts, not transient errors

~~~java
final class UpstreamConflictException extends RuntimeException {
    private final int status;

    UpstreamConflictException(int status) {
        super("Upstream conflict: HTTP " + status);
        this.status = status;
    }

    int status() {
        return status;
    }
}

OrderDto order = client.put()
        .uri("/v1/orders/{id}", orderId)
        .header("If-Match", etag)
        .body(updateRequest)
        .retrieve()
        .onStatus(
                code -> code.value() == 409 || code.value() == 412,
                (request, response) -> {
                    throw new UpstreamConflictException(
                            response.getStatusCode().value());
                })
        .body(OrderDto.class);
~~~

In this example, **OrderDto**, **orderId**, **etag**, and **updateRequest** belong to the application. **If-Match** helps detect concurrent updates, but when 412 occurs, the caller needs to refresh data or resolve the conflict, not unconditionally retry the same request.

### 3.3. Handlers can read status and headers

To extract signals for retry/rate limiting:

~~~java
.onStatus(
        code -> code.value() == 429,
        (request, response) -> {
            int status = response.getStatusCode().value();
            String retryAfter =
                    response.getHeaders().getFirst("Retry-After");
            String requestId =
                    response.getHeaders().getFirst("X-Request-Id");

            throw new UpstreamHttpException(
                    status, retryAfter, requestId);
        })
~~~

This is a short fluent segment placed after **retrieve()** and before **body()/toEntity()**. **UpstreamHttpException** is defined in section 5. The handler should retain important metadata and does not necessarily need to read or log the entire error body.

## 4. defaultStatusHandler: policy for the entire RestClient

A gateway often has dozens of endpoints calling the same upstream. If every method needs to classify 429 and 503, copying **onStatus** into every method makes policies inconsistent. Use **RestClient.Builder.defaultStatusHandler**:

~~~java
import org.springframework.web.client.RestClient;

RestClient partnerClient = RestClient.builder()
        .baseUrl("https://api.example.com")
        .defaultStatusHandler(
                status -> status.value() == 429,
                (request, response) -> {
                    throw new UpstreamHttpException(
                            429,
                            response.getHeaders().getFirst("Retry-After"),
                            response.getHeaders().getFirst("X-Request-Id"));
                })
        .defaultStatusHandler(
                status -> status.value() == 502
                        || status.value() == 503
                        || status.value() == 504,
                (request, response) -> {
                    throw new UpstreamHttpException(
                            response.getStatusCode().value(),
                            response.getHeaders().getFirst("Retry-After"),
                            response.getHeaders().getFirst("X-Request-Id"));
                })
        .build();
~~~

Requests executed through **partnerClient.get()/post()/put()...retrieve()** leverage the same rules. The original status code is preserved, enabling the application layer to distinguish 502, 503, and 504.

**defaultStatusHandler is not a retry engine**: the handler only classifies statuses and may throw an exception. Retry decisions belong to a layer aware of the HTTP method, idempotency, body replayability, and deadline.

### 4.1. Precedence order among handlers

On the **retrieve()** path, application order is:

1. **onStatus** attached to the current request.
2. **defaultStatusHandler** entries on the builder, **in registration order**.
3. `RestClient`'s default error handling for 4xx/5xx not handled by earlier handlers.

**The first handler whose predicate matches is used**, not all matching handlers running sequentially.

Example of **incorrect ordering** if you want a dedicated exception for 429:

~~~java
RestClient client = RestClient.builder()
        .defaultStatusHandler(
                code -> code.is4xxClientError(),
                (req, res) -> {
                    throw new IllegalStateException("Generic 4xx");
                })
        .defaultStatusHandler(
                code -> code.value() == 429,
                (req, res) -> {
                    throw new IllegalStateException("Rate limited");
                })
        .build();
~~~

For 429, the earlier **generic 4xx** handler already matches, so the later 429 handler **never gets a chance to run**. Place **429 before generic 4xx**.

Conversely, a request's **per-call 404 onStatus** can take precedence over the generic 4xx default:

~~~java
ProductDto product = client.get()
        .uri("/v1/products/{id}", id)
        .retrieve()
        .onStatus(
                code -> code.value() == 404,
                (req, res) -> {
                    throw new ProductNotFoundException(id);
                })
        .body(ProductDto.class);
~~~

This combines **upstream-wide** policies with **endpoint-specific** exceptions without creating an entirely new client per call.

### 4.2. Overload using ResponseErrorHandler

`RestClient.Builder` also supports **defaultStatusHandler(ResponseErrorHandler)**, useful when RestTemplate-style error handling logic already exists:

~~~java
import org.springframework.web.client.DefaultResponseErrorHandler;
import org.springframework.web.client.RestClient;

RestClient client = RestClient.builder()
        .baseUrl("https://api.example.com")
        .defaultStatusHandler(new DefaultResponseErrorHandler())
        .build();
~~~

With this overload, Spring uses `ResponseErrorHandler`'s **hasError** to decide whether a response matches and **handleError** to process it. For new logic needing only a few specific statuses, **Predicate + ErrorHandler** is usually easier to read and test.

### 4.3. Configuring a client per upstream

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration
class PartnerConfiguration {
    @Bean
    RestClient partnerRestClient(RestClient.Builder builder) {
        return builder
                .baseUrl("https://api.example.com")
                .defaultStatusHandler(
                        code -> code.value() == 429,
                        (req, res) -> {
                            throw new UpstreamHttpException(
                                    429,
                                    res.getHeaders().getFirst("Retry-After"),
                                    res.getHeaders().getFirst("X-Request-Id"));
                        })
                .build();
    }
}
~~~

**RestClient.Builder** is a mutable configuration object; finish configuring it before sharing the client. In production, **baseUrl** must come from trusted configuration and credentials from a managed provider, not hardcoded. If multiple upstreams have different TLS, proxy, token, timeout, or error policies, use **separate gateways/clients per trust boundary**.

## 5. Defining structured exceptions

Instead of throwing **IllegalStateException("HTTP failed")** for every error, gateway exceptions should preserve:

- **Exact HTTP status code**, rather than replacing every status with 500.
- **Retry-After** if provided by the upstream.
- **Request ID/correlation ID** from the upstream when available.
- Upstream name or route template at the gateway/metrics layer.
- Distinct classification for transport/HTTP/decode errors, plus attempt count at the retry layer.

~~~java
public final class UpstreamHttpException extends RuntimeException {
    private final int status;
    private final String retryAfter;
    private final String upstreamRequestId;

    public UpstreamHttpException(
            int status, String retryAfter, String upstreamRequestId) {
        super("Upstream returned HTTP " + status);
        this.status = status;
        this.retryAfter = retryAfter;
        this.upstreamRequestId = upstreamRequestId;
    }

    public int status() {
        return status;
    }

    public String retryAfter() {
        return retryAfter;
    }

    public String upstreamRequestId() {
        return upstreamRequestId;
    }
}
~~~

This exception **contains no Authorization, Cookie, query tokens, or error body** in its message. Exceptions routinely enter logs or telemetry; embedding sensitive payloads can leak them.

### 5.1. Status and error body are not the same thing

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 30
X-Request-Id: partner-42

{"type":"https://api.example.com/problems/maintenance",
 "title":"Temporarily unavailable"}
~~~

Status/headers are usually sufficient to classify errors. Error bodies can be JSON, gateway HTML, plain text, empty, or contain sensitive data. If reading is necessary:

1. Limit bytes consumed (e.g., 4 KiB/16 KiB for a summary).
2. Check Content-Type and charset, handling malformed JSON.
3. Sanitize PII, tokens, and internal addresses before logging.
4. Do not block too long when an upstream sends the body slowly or never terminates.
5. Do not use the error body as the sole basis for retry decisions.

### 5.2. Handlers reading the body can exhaust data for decoders

**ClientHttpResponse.getBody()** is a stream, typically readable only sequentially. If **onStatus** reads the entire body and **returns normally**, the subsequent **body(...)** step may find the content already consumed. Never use unbounded **readAllBytes()** inside a status handler.

Simpler design:

~~~java
.onStatus(
        HttpStatusCode::isError,
        (request, response) -> {
            throw new UpstreamHttpException(
                    response.getStatusCode().value(),
                    response.getHeaders().getFirst("Retry-After"),
                    response.getHeaders().getFirst("X-Request-Id"));
        })
~~~

This is a fluent configuration segment that goes between **retrieve()** and **body()/toEntity()**. If structured error parsing is desired, use a bounded-read helper with an explicit contract, avoiding buffering unbounded untrusted content.

## 6. What does a non-throwing handler mean?

An **ErrorHandler** can choose not to throw an exception:

~~~java
String raw = client.get()
        .uri("/v1/products/{id}", id)
        .retrieve()
        .onStatus(
                code -> code.value() == 404,
                (req, res) -> {
                    // Intentionally do not throw.
                })
        .body(String.class);
~~~

When 404 matches an empty handler, 404 is treated as handled at the status layer. **retrieve() can still proceed to convert the body into String**. It does **not automatically return Optional.empty()** and does not fabricate a fallback DTO.

If 404 returns a JSON error body differing from the success DTO, using a no-op handler can cause confusion or decode errors. You need to answer:

- Does the caller need to distinguish **404 from 200**?
- Does the 404 response have a body or not, and in what format?
- Do you truly want to return `Optional.empty()`?
- Is this no-op policy being applied too broadly across multiple endpoints?

When 404 is a normal business value, **exchange(...)** is usually clearer.

## 7. exchange(): differs from retrieve() in an important way

**RestClient.exchange(...)** gives a callback direct access to the request/response so it can decide how to process them. **Status handlers registered for retrieve, including onStatus and defaultStatusHandler, are not applied to exchange.**

Example using 404 as **Optional.empty()**:

~~~java
import java.util.Optional;
import com.fasterxml.jackson.databind.ObjectMapper;

record ProductDto(String id, String name, long stock) {}
ObjectMapper mapper = new ObjectMapper();

Optional<ProductDto> product = client.get()
        .uri("/v1/products/{id}", id)
        .exchange((request, response) -> {
            int code = response.getStatusCode().value();

            if (code == 404) {
                return Optional.empty();
            }
            if (code < 200 || code >= 300) {
                throw new UpstreamHttpException(
                        code,
                        response.getHeaders().getFirst("Retry-After"),
                        response.getHeaders().getFirst("X-Request-Id"));
            }

            // Use only for small JSON and responses guaranteed to have a body per contract.
            ProductDto value = mapper.readValue(
                    response.getBody(), ProductDto.class);
            return Optional.of(value);
        });
~~~

The code above demonstrates **deciding based on status before reading the body**. For a **204 No Content** response, do not attempt to parse `ProductDto`; add a branch per contract. For large bodies, read with bounds or use an appropriate streaming mechanism.

### 7.1. Comparing the two response-handling approaches

| Criterion | **retrieve()** | **exchange()** |
| --- | --- | --- |
| API | High-level: body, toEntity | Lower-level: direct callback |
| **onStatus** | Applies | Does not apply |
| **defaultStatusHandler** | Applies | Does not apply |
| Default 4xx/5xx | Typically raises `RestClientResponseException` | Caller checks manually |
| DTO conversion | Spring message converter via `body`/`toEntity` | Callback chooses how to read/parse |
| 404 as `Optional.empty` | Not automatic; needs separate handling | Handled directly |
| Primary risk | Handler reads body improperly or is overly broad | Forgetting to check status, unbounded body reads, bypassing shared rules |

In **exchange()**, do not return the `InputStream` directly outside the callback assuming the response stays open; the response lifecycle is managed by the callback. Read/stream within valid scope and release resources.

**A policy-mandated `defaultStatusHandler` does not automatically protect endpoints using `exchange`**. If an organization requires a shared status rule, test and enforce it at the gateway across both paths.

## 8. Mapping statuses per API contract

| Status | Common meaning | How the application reacts | Retry original request? |
| --- | --- | --- | --- |
| **400 Bad Request** | Invalid request | Validation/contract error | Usually no |
| **401 Unauthorized** | Missing/invalid auth | Check token, avoid leaking credentials | Do not auto-retry verbatim |
| **403 Forbidden** | Insufficient permissions | Permission/config error | No |
| **404 Not Found** | Resource not found | Exception or `Optional.empty` depending on endpoint | Usually no |
| **409 Conflict** | State conflict | Conflict error, fetch fresh state | Do not retry verbatim |
| **412 Precondition Failed** | ETag/If-Match mismatch | Handle optimistic locking | Do not retry verbatim |
| **422 Unprocessable Content** | Semantically invalid data | Domain validation | Usually no |
| **429 Too Many Requests** | Quota/rate limit | `Retry-After`, shed load | Conditional |
| **500 Internal Server Error** | Unknown server error | Investigate; may repeat due to bug | Not by default |
| **502 Bad Gateway** | Gateway received abnormal upstream response | Bounded retry if safe | Conditional |
| **503 Service Unavailable** | Overload/maintenance | Backoff, `Retry-After`, circuit breaker | Conditional |
| **504 Gateway Timeout** | Gateway did not receive timely response | Upstream may have already committed operation | Be cautious with writes |

**404 does not always carry the same meaning**:

- GET product on a search page: may return `Optional.empty()`.
- GET required configuration: may be a critical configuration error.
- Repeated DELETE: 404 may be considered "resource already absent" per contract.
- GET payment status: 404 may require additional reconciliation before concluding.

A global default policy should not automatically turn **every 404 into null**, as that loses business distinctions.

### 8.1. 3xx, 204, and 304 are not equivalent to 4xx/5xx

- **204 No Content** is success without a body; do not parse a DTO.
- **304 Not Modified** relates to conditional requests and caches, carrying no new body.
- **301/302/303/307/308** may be automatically followed by the transport. If a redirect leads to a login page returning 200 HTML, JSON decoding can break despite a final status of 200.
- Do not rely on a final status handler to verify allowed intermediate hosts, because the request may already have been sent.

## 9. Retry-After and limits of automatic retries

The **Retry-After** header has two forms:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
~~~

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: Tue, 15 Nov 1994 08:12:31 GMT
~~~

**30** is the number of seconds to wait; HTTP-date indicates a point in time. Once a retry is decided, the delay can take **max(backoff with jitter, valid Retry-After)**.

Do not put **Thread.sleep** directly inside `onStatus` to "solve 429". The handler lacks full visibility into the overall deadline, idempotency, whether the body can be replayed, and can hold threads/connections open unnecessarily.

### 9.1. Simple parser avoiding overflow

~~~java
import java.math.BigInteger;
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.Optional;

public final class RetryAfterSupport {
    private static final Duration LARGE_HINT = Duration.ofDays(1);

    private RetryAfterSupport() {}

    public static Optional<Duration> parse(String raw, Instant now) {
        if (raw == null || raw.isBlank()) {
            return Optional.empty();
        }

        String value = raw.trim();
        if (value.matches("[0-9]+")) {
            BigInteger seconds = new BigInteger(value);
            BigInteger max = BigInteger.valueOf(LARGE_HINT.getSeconds());
            if (seconds.compareTo(max) > 0) {
                return Optional.of(LARGE_HINT);
            }
            return Optional.of(Duration.ofSeconds(seconds.longValueExact()));
        }

        try {
            Instant target = ZonedDateTime.parse(
                    value, DateTimeFormatter.RFC_1123_DATE_TIME)
                    .toInstant();
            if (!target.isAfter(now)) {
                return Optional.of(Duration.ZERO);
            }
            Duration wait = Duration.between(now, target);
            return Optional.of(wait.compareTo(LARGE_HINT) > 0
                    ? LARGE_HINT : wait);
        } catch (DateTimeParseException ex) {
            return Optional.empty();
        }
    }
}
~~~

This is an illustrative parser for **seconds and common IMF-fixdate**; it does not cover every historical HTTP-date variant. **LARGE_HINT** only flags an excessively large wait interval, not a suggestion to block a thread for an entire day. When the delay exceeds the caller's deadline, stop retrying within the logical call and, if business rules allow, use a deferred job.

| Value | What to handle |
| --- | --- |
| **30** | Wait at least 30 seconds if deadline allows. |
| **0** | No additional wait requested; local backoff can still apply. |
| **-1, 1.5, never** | Not a valid delay-seconds; use fallback policy or stop. |
| **Very large number** | Do not overflow to 0 and retry immediately. |
| **HTTP-date in the past** | Do not produce a negative delay; consider local backoff. |
| **HTTP-date far in the future** | Do not exceed overall deadline. |
| **Multiple inconsistent Retry-After headers** | Do not arbitrarily pick the shortest duration. |

### 9.2. Mandatory conditions before retrying

1. **Recoverable status/error**: 429, 502, 503, 504 are candidates; 501 is usually not.
2. **Idempotent or deduplicated operation**: GET/HEAD are typically safe to retry; order-creating POSTs need upstream-supported idempotency keys.
3. **Body can be replayed with exact content**: a single-read `InputStream` cannot be replayed.
4. **Remaining max attempts and overall deadline**; per-attempt timeouts do not replace the overall deadline.
5. **Respect `Retry-After` and rate limits**, using backoff+jitter to avoid synchronized retry storms across clients.
6. **Do not change the credential destination** when building a new request or following redirects.

HTTP **504** or a client timeout on POST does not prove the upstream failed to commit the operation. If the response is lost after creating an order, resending without an idempotency key can create duplicate orders. For payments/orders, prefer status lookup/reconciliation when the outcome is uncertain.

## 10. Request factory, timeouts, redirects, and connection pooling

`RestClient` is a synchronous HTTP client, while DNS/TCP/TLS/connection pooling/redirects rely on **`ClientHttpRequestFactory`**. Example:

~~~java
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

RestClient client = RestClient.builder()
        .baseUrl("https://api.example.com")
        .requestFactory(new HttpComponentsClientHttpRequestFactory())
        .defaultStatusHandler(
                code -> code.value() == 503,
                (req, res) -> {
                    throw new UpstreamHttpException(
                            503,
                            res.getHeaders().getFirst("Retry-After"),
                            res.getHeaders().getFirst("X-Request-Id"));
                })
        .build();
~~~

In Spring 6, **`HttpComponentsClientHttpRequestFactory`** requires a compatible Apache HttpClient on the classpath. For production, also configure TLS, connection pool, connect timeout, connection lease timeout, and response timeout according to the implementation/version.

| Limit type | Role | How does it differ from a status handler? |
| --- | --- | --- |
| **Connect timeout** | Limits connection establishment. | May not have an HTTP response yet. |
| **Pool timeout** | Limits waiting for an idle connection. | Not an HTTP 503. |
| **Read/response timeout** | Limits waiting for response/data. | May happen mid-200 body. |
| **Overall deadline** | Covers multiple attempts and backoff. | Managed by business/retry layer. |
| **HTTP 408/504** | Actual status from server/gateway. | Visible to status handlers. |

### 10.1. Auto-following redirects can hide intermediate statuses

If the transport follows a 302 automatically, the application may only see the **final response** via `retrieve`/`onStatus`. Therefore:

- Do not automatically trust a **Location** pointing to a different host.
- Do not forward Authorization/Cookie/body to a new origin unless authorized.
- When per-hop inspection is required, disable auto-follow on the transport and resolve/validate `Location` manually before the next connection.
- Checking the final URL after the request has already completed **cannot prevent a request from having been sent to an off-allowlist host**.

**onStatus is a status-handling mechanism, not an SSRF firewall**. If the application accepts dynamic URLs, destination policies and network-layer egress controls are required.

### 10.2. Resources when handling error bodies

A handler performing unbounded error-body reads can spike heap usage, hold connections open, and induce additional timeouts. Do not share one `RestClient` across upstreams with differing credential/TLS policies if that risks header leakage. Configure appropriate pool/concurrency limits, close responses per transport lifecycle, and bound diagnostic data.

## 11. Designing a gateway with shared and specific rules

Suppose a catalog service has endpoints:

~~~text
GET   /v1/products/{id}       404 -> not found
POST  /v1/orders              409 -> order conflict
GET   /v1/inventory/{sku}     429 -> rate limit
GET   /v1/reports/{id}        503 -> temporary unavailable
~~~

**Shared rules**: builder `defaultStatusHandler` for 429 and 502/503/504; request factory configuring timeouts/TLS/pooling; gateway preserving route templates and correlation IDs.

**Specific rules**: GET product 404 maps to `ProductNotFoundException` or `Optional.empty` via `exchange`; POST order 409 maps to domain conflict; GET inventory uses bounded retries; payment POST does not auto-retry when outcome is uncertain.

~~~mermaid
flowchart TD
    A["Business service"] --> B["Per-upstream gateway"]
    B --> C["RestClient with defaultStatusHandler"]
    C --> D["ClientHttpRequestFactory"]
    D --> E["Upstream API"]
    C --> F["Custom HTTP exception"]
    F --> G["Error mapping + RetryPolicy"]
    B --> H["Endpoint-specific onStatus"]
~~~

Gateway example:

~~~java
import org.springframework.web.client.RestClient;

public final class CatalogGateway {
    private final RestClient client;

    public CatalogGateway(RestClient client) {
        this.client = client;
    }

    public ProductDto requireProduct(String rawId) {
        if (rawId == null
                || !rawId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid product ID");
        }

        ProductDto product = client.get()
                .uri("/v1/products/{id}", rawId)
                .retrieve()
                .onStatus(
                        code -> code.value() == 404,
                        (req, res) -> {
                            throw new ProductNotFoundException(rawId);
                        })
                .body(ProductDto.class);

        if (product == null) {
            throw new IllegalStateException("Missing product response");
        }
        return product;
    }
}
~~~

**ProductDto** and **ProductNotFoundException** were illustrated earlier. The gateway only accepts a format-validated **ID**, then uses a URI variable, never accepting arbitrary full URLs. `RestClient` is injected and configured in a separate layer.

### 11.1. Handling error branches at the caller

~~~java
try {
    ProductDto product = gateway.requireProduct("SKU-42");
    // Continue business logic.
} catch (ProductNotFoundException notFound) {
    // Map according to domain contract.
} catch (UpstreamHttpException upstreamError) {
    // Inspect status/Retry-After, consider idempotency and deadline.
} catch (org.springframework.web.client.ResourceAccessException ioError) {
    // Transport/network timeout, no guaranteed status.
}
~~~

Do not assume **every 404** across the entire system goes through `ProductNotFoundException`. This 404 `onStatus` applies only to one call, while other endpoints may use different policies.

## 12. Testing with MockRestServiceServer

**MockRestServiceServer** from **spring-test** allows creating mock responses for `RestClient.Builder` without needing real network sockets. JUnit 5 example:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

class RestClientStatusHandlerTest {
    @Test
    void defaultHandlerMaps503AndKeepsRetryAfter() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://api.example.com")
                .defaultStatusHandler(
                        code -> code.value() == 503,
                        (request, response) -> {
                            throw new UpstreamHttpException(
                                    503,
                                    response.getHeaders().getFirst(
                                            "Retry-After"),
                                    response.getHeaders().getFirst(
                                            "X-Request-Id"));
                        });

        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();
        RestClient client = builder.build();

        server.expect(requestTo(
                    "https://api.example.com/v1/inventory/SKU-7"))
                .andExpect(method(HttpMethod.GET))
                .andRespond(withStatus(HttpStatus.SERVICE_UNAVAILABLE)
                        .header("Retry-After", "3")
                        .header("X-Request-Id", "partner-42"));

        UpstreamHttpException error = assertThrows(
                UpstreamHttpException.class,
                () -> client.get()
                        .uri("/v1/inventory/{sku}", "SKU-7")
                        .retrieve()
                        .body(String.class));

        assertEquals(503, error.status());
        assertEquals("3", error.retryAfter());
        assertEquals("partner-42", error.upstreamRequestId());
        server.verify();
    }
}
~~~

This test verifies **status mapping**, not connect timeouts or TLS. To test transport behavior, use a socket-based HTTP server such as **WireMock** or **MockWebServer** with the exact production request factory.

### 12.1. Testing handler precedence

One test should configure a generic default handler for 4xx and a per-request **404 onStatus**. When the mock server returns 404, assert receiving **ProductNotFoundException** instead of generic 4xx. The next test registers two overlapping default handlers and verifies the **first-registered handler** takes effect.

Another test: call **exchange(...)** with a 404 response and verify it returns `int 404` instead of throwing an exception from `defaultStatusHandler`. Callback example:

~~~java
int status = client.get()
        .uri("/v1/products/{id}", "MISSING")
        .exchange((request, response) ->
                response.getStatusCode().value());

assertEquals(404, status);
~~~

This snippet assumes the test has registered a 404 response for the request; it illustrates the rule that **exchange does not apply status handlers**.

### 12.2. Mandatory test matrix

| Scenario | What to verify |
| --- | --- |
| **Valid 200 JSON** | Error handlers not invoked; returns DTO. |
| **204 No Content** | Does not attempt to parse an empty body. |
| **404 with onStatus** | Domain-specific exception is thrown. |
| **404 without onStatus** | Default 4xx or fallback handles it. |
| **409/412** | Domain conflict, does not retry original request. |
| **429 + Retry-After: 30** | Header preserved; retry layer does not retry early. |
| **429 invalid header** | Does not overflow to 0 or sleep indefinitely. |
| **502/503/504** | Handler preserves original status code. |
| **501** | Does not auto-retry merely because it is 5xx. |
| **Both onStatus and default match** | `onStatus` takes precedence. |
| **Two defaults both match** | Earlier-registered handler is used. |
| **Non-throwing handler** | Subsequent body conversion must match contract. |
| **exchange 404** | Bypasses `defaultStatusHandler`. |
| **HTTP 200 with invalid JSON** | Decode error, not mapped to 503. |
| **Transport timeout** | Distinct I/O error, `onStatus` does not run. |
| **302 changing host** | Does not send token/request to disallowed host. |
| **Very large error body** | Does not buffer unboundedly in status handler. |
| **Multiple GETs hitting 503** | Retry rate/concurrency/deadline prevents load storms. |

### 12.3. Testing real transport

With a socket-based server, test: sending 200 headers then cutting off the body; delayed 503 responses; 429 `Retry-After` longer than the deadline; 302 changing hosts; concurrent requests with a bounded pool; POST returning 504 after upstream wrote data. **Counting how many requests the server actually receives** matters more than asserting only the final status.

## 13. Observability and troubleshooting

| Signal | Value |
| --- | --- |
| **Upstream name, route template, HTTP method** | Monitor per contract, avoiding dynamic-ID metric labels. |
| **Original status** | Distinguish 401/404/409/429/503. |
| **Which handler matched** | Diagnose generic handlers shadowing specific ones. |
| **Retry-After and applied delay** | Verify quotas and premature retries. |
| **Upstream request ID / trace ID** | Correlate with server logs. |
| **Per-attempt/overall latency** | Separate network slowness from backoff time. |
| **Transport and decode errors** | Do not conflate with HTTP statuses. |
| **Retry count, deadline exhausted** | Detect retry storms. |

Do not log `Authorization`, `Cookie`, full signed URLs, or sensitive error bodies. Exception messages should include the status code and sanitized operation name, without embedding raw upstream-controlled data directly.

### 13.1. When errors are mis-mapped

If the application always sees **UpstreamHttpException: 500**, check:

1. Is a handler overwriting the real status with a constant?
2. Is a predicate overly broad, e.g., `isError` on all endpoints?
3. Is a generic `defaultStatusHandler` registered before the 429 rule?
4. Is **exchange()** being used while forgetting shared status policies?
5. Was there actually an HTTP response, or was it DNS/TLS/timeout/JSON decode?
6. Did the HTTP transport auto-redirect to an endpoint returning HTML?

Isolating each layer prevents fixing symptoms by adding reckless retries.

## 14. Common implementation mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Overly broad **onStatus(isError)** | Shadows specific `defaultStatusHandler` | Keep predicates tightly scoped to business logic. |
| Registering default 4xx before default 429 | 429 handler never runs. | Place specific before generic. |
| Empty 404 handler expecting `Optional.empty` | `retrieve` may still attempt to parse body. | Use `exchange` or explicit domain error. |
| Reading every error body with **readAllBytes()** | Heap growth, held connections, payload leaks. | Bounded read or read only status/headers. |
| Retrying directly inside status handler | Loses control over attempts, deadline, body replay. | Separate `RetryPolicy` layer. |
| Believing `toEntity` always returns a 503 `ResponseEntity` | `retrieve` may throw an exception. | Catch proper type or use `exchange`. |
| Believing `exchange` applies `defaultStatusHandler` | Bypasses shared policies. | Check statuses manually in callback. |
| Retrying every `RestClientException` | Retries parse and validation errors too. | Classify HTTP/transport/codec separately. |
| Retrying POST after timeout without a key | May create duplicate records. | Idempotency/reconciliation. |
| Enabling auto-redirect and checking only final URL | Request may already have hit an invalid host. | Validate before each hop. |
| Missing timeouts/pool limits | Hanging requests or overload. | Properly configured factory. |
| Using one client sharing tokens across origins | Unintended credential leakage. | Dedicated client per upstream. |

## 15. Adoption checklist

1. **Distinguish** HTTP response errors, transport exceptions, and decode/contract errors.
2. **Understand default `retrieve`**: 4xx/5xx usually throws `RestClientResponseException`; `toEntity` does not automatically skip handlers.
3. **Use `onStatus` per endpoint** for domain-specific statuses like 404, 409, 412.
4. **Use `defaultStatusHandler` on the builder** for upstream-wide rules like 429, 503.
5. **Order precedence properly**: per-request `onStatus` before defaults; among defaults, specific before generic.
6. **Preserve HTTP codes and key headers** in exceptions, especially `Retry-After` and request IDs.
7. **Avoid unbounded reading/logging of error bodies**, preventing leaks of tokens, PII, and sensitive URIs.
8. **Use `exchange` when full status control is needed** and remember `retrieve` status handlers do not execute.
9. **Retries must account for** method, idempotency, body replay, `Retry-After`, jitter, max attempts, and overall deadline.
10. **Configure transport**: appropriate TLS, timeouts, pool, proxy, and redirect policies.
11. **Test precedence** with `MockRestServiceServer` and **real networking** with socket-based servers.
12. **Observe logical operations and attempts**, never mixing 429/503 with client timeouts or JSON errors.

**Remember:** **onStatus** handles per-request specifics; **defaultStatusHandler** handles per-upstream defaults. They apply to **retrieve()**, do not automatically apply to **exchange()**, and **do not replace retry mechanisms, URI protection, timeouts, or network policies**. A reliable HTTP client must preserve the true status, distinguish error sources, and retry only when safe.

### References

- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — `RestClient`, `retrieve`, `exchange`, status handlers.
- [Spring Framework — RestClient API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/RestClient.html) — fluent API.
- [Spring Framework — RestClient.ResponseSpec](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/RestClient.ResponseSpec.html) — `onStatus`, `body`, `toEntity`.
- [Spring Framework — RestClient.Builder](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/RestClient.Builder.html) — `defaultStatusHandler` and client configuration.
- [Spring Framework — ResponseErrorHandler](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/ResponseErrorHandler.html) — HTTP error handling mechanism.
- [Spring Framework — MockRestServiceServer](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/test/web/client/MockRestServiceServer.html) — client testing without real sockets.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — 4xx/5xx, `Retry-After`, idempotency.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585#section-4) — 429 Too Many Requests.
