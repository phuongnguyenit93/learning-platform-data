# retrieve, onStatus, and WebClientResponseException

## 1. Why is response handling a core responsibility of WebClient?

In the **Spring WebClient** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, a client calling external services must do more than send the right URI, method, headers, and body. When a response arrives, the application must also distinguish:

- The service returned HTTP success, yet the business action is still pending or was rejected.
- The service returned `404` because the resource does not exist, which may be a valid lookup outcome.
- The service returned `429` with a retry time window.
- The service returned `422` with a business error code that needs mapping to a structured error.
- The service returned `503` with HTML instead of JSON, which must not be forced through DTO decoding.
- DNS, TCP, TLS, or a timeout failed **before a complete HTTP response was received**.
- The server returned `200`, yet the JSON cannot be decoded or is missing a required field.

A reliable client must classify all of these cases **without blocking the event loop**, without buffering response bodies indefinitely, without leaking tokens/PII, and without blindly retrying side-effecting operations.

This lesson focuses on three closely related concepts:

1. `retrieve()` — declaring how to extract response bodies or status/headers in the high-level API.
2. `onStatus(...)` — customizing how HTTP statuses become error signals in the reactive pipeline.
3. `WebClientResponseException` — the exception carrying HTTP status, headers, and response details when a response is treated as an error.

Examples use **Java 17+**, Reactor `Mono`/`Flux`, and Spring Framework **6.1/6.2**. For Spring 5.x or 7.x, check the actual version's API signatures, especially changes from `HttpStatus` to `HttpStatusCode`.

## 2. Lifecycle of a WebClient call in Reactor

`WebClient` is a reactive HTTP client that does not execute a request when chaining builder methods. Normally, the request starts when a subscriber registers on the created `Mono` or `Flux`.

~~~mermaid
flowchart TD
    A["WebClient.get / post"] --> B["URI, header, body"]
    B --> C["retrieve() creates ResponseSpec"]
    C --> D["onStatus handlers or defaults"]
    D --> E["bodyToMono / bodyToFlux / toEntity"]
    E --> F["Reactive publisher: not yet on the network"]
    F --> G["subscribe"]
    G --> H["DNS, connect, TLS, HTTP exchange"]
    H --> I{"HTTP response received?"}
    I -- "No" --> J["Transport exception: WebClientRequestException, timeout..."]
    I -- "Yes" --> K{"Status treated as error?"}
    K -- "Yes" --> L["WebClientResponseException or custom exception"]
    K -- "No" --> M["Decode body / ResponseEntity"]
    M --> N{"Decode and contract valid?"}
    N -- "Yes" --> O["onNext + onComplete / Mono.empty"]
    N -- "No" --> P["Decoding/contract error"]
    J --> Q["onError"]
    L --> Q
    P --> Q
~~~

Three primary Reactor signals:

| Signal | Meaning | Impact on caller |
| --- | --- | --- |
| `onNext(value)` | A value was emitted | For `Mono`, at most one value |
| `onComplete()` | Stream ended normally | Can complete without emitting a value |
| `onError(error)` | Stream terminated with an error | Error handler must handle or propagate it |

**Do not confuse `Mono.empty()` with HTTP `404`.** An empty `Mono` can come from `204 No Content`, an empty body, or an `onErrorResume` handler intentionally suppressing an error. Only the API contract determines which business outcome an absence of data represents.

### 2.1. A minimal GET call

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.builder()
        .baseUrl("https://catalog.partner.example")
        .defaultHeader("X-Client-Name", "integration-app")
        .build();

record Item(String sku, String name) {}

Mono<Item> itemMono = webClient.get()
        .uri("/v1/items/{sku}", "SKU-17")
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .bodyToMono(Item.class);
~~~

Here `itemMono` is a pipeline describing the operation. In a WebFlux application, you normally **return the `Mono` or chain further operators**, letting the framework subscribe and send the response to the caller. Calling `block()` on an event loop can stall the thread; block only at intentional synchronous boundaries with an evaluated threading model.

### 2.2. Getting status and headers alongside the body with toEntity

~~~java
import org.springframework.http.ResponseEntity;

Mono<ResponseEntity<Item>> entityMono = webClient.get()
        .uri("/v1/items/{sku}", "SKU-17")
        .retrieve()
        .toEntity(Item.class);
~~~

`ResponseEntity` preserves status, headers, and body. It is appropriate when the caller needs `ETag`, a request ID, or the success status. **However, `retrieve()` still applies its default error rule from status 400 upward**: `toEntity(Item.class)` is not a way to "receive any 4xx response as normal data".

If an endpoint only needs success status/headers without a body, `toBodilessEntity()` can be used; this does not turn `4xx/5xx` into success results.

## 3. Default behavior of retrieve()

When no matching handler is registered, `retrieve()` normally turns HTTP statuses **400 and above** into a `WebClientResponseException` error signal via its response exception creation mechanism.

~~~java
Mono<Item> result = webClient.get()
        .uri("/v1/items/{sku}", "missing")
        .retrieve()
        .bodyToMono(Item.class);

// If the server returns 404, the subscriber normally receives WebClientResponseException.NotFound.
~~~

| HTTP response | Default retrieve behavior | What the caller must know |
| --- | --- | --- |
| `200 OK` with valid JSON | Decodes `Item` and emits value | Still validate business constraints |
| `204 No Content` | `bodyToMono(Item.class)` typically completes empty | Does not turn into `Item(null, null)` |
| `202 Accepted` | Decodes body if present | May only indicate work was accepted |
| `301/302/307/308` | Not treated as error statuses by `retrieve` by default | Auto-redirect depends on the HTTP connector; do not guess |
| `400 Bad Request` | `WebClientResponseException` | Payload or contract needs inspection |
| `401/403` | `WebClientResponseException` with corresponding status | Authentication or authorization; do not log tokens |
| `404 Not Found` | Typically `WebClientResponseException.NotFound` | Can map to resource absence if API defines it |
| `409 Conflict` | HTTP error signal | May stem from idempotency or state conflict |
| `422 Unprocessable Content` | HTTP error signal | Error body may carry a business code |
| `429 Too Many Requests` | `WebClientResponseException.TooManyRequests` | Consider `Retry-After`, deadline, and idempotency |
| `500/502/503/504` | HTTP error signal | An HTTP response exists, distinct from TCP/TLS errors |
| `200` with unparseable JSON | Decode/codec error | Do not fabricate a fake HTTP `500` |

**Key distinction:** `retrieve()` does not decide retries, does not interpret business codes inside JSON, and does not guarantee every HTTP 2xx means "business success". It provides default status error rules and response decoding.

### 3.1. Difference between HTTP errors and transport errors

If DNS fails to resolve, a TLS handshake fails, or the connection is refused, **there is no HTTP status to read**. With `WebClient`, request/transport failures typically surface as `WebClientRequestException` with a specific cause; timeouts may be represented differently depending on Reactor Netty, the timeout operator, and the connector.

Therefore, never write:

~~~java
// Wrong: every error is turned into HTTP 500.
.onErrorMap(error -> new IllegalStateException("HTTP 500", error))
~~~

`400/500` are **responses with a status**; `UnknownHostException`/`ConnectException`/SSL are **transport errors**. Fabricating statuses corrupts retry logic, metrics, diagnostics, and error reporting.

## 4. What does WebClientResponseException contain?

`WebClientResponseException` is the exception Spring WebClient uses to represent an HTTP response treated as an error. Commonly available details:

- `getStatusCode()`: the HTTP code via `HttpStatusCode` in Spring 6.x.
- `getHeaders()`: available response headers.
- `getResponseBodyAsByteArray()` and `getResponseBodyAsString()`: retained error body if available.
- `getRequest()`: associated request when populated on the exception.
- Common status subtypes such as `NotFound`, `TooManyRequests`, `InternalServerError`, and `ServiceUnavailable`.

Classification example:

~~~java
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;

Mono<Item> result = webClient.get()
        .uri("/v1/items/{sku}", "SKU-17")
        .retrieve()
        .bodyToMono(Item.class)
        .doOnError(WebClientResponseException.class, ex -> {
            int status = ex.getStatusCode().value();
            // Log status and operation; do not log sensitive bodies or headers.
            System.out.println("Catalog HTTP status=" + status);
        });
~~~

`doOnError(...)` is a **side-effect observation** operator; it does not swallow the exception. Afterward, the error continues downstream to the subscriber. To convert an error into another result or exception, use `onErrorResume(...)` or `onErrorMap(...)` conditionally.

### 4.1. Do not log raw exceptions or bodies by default

Although useful for debugging, the body inside `WebClientResponseException` may contain account numbers, emails, session IDs, URLs with tokens, or HTML where a gateway reflects the request. Exception messages and headers can also hold sensitive data.

Use a diagnostic allowlist, for example:

| Field | How to keep safe |
| --- | --- |
| `dependency` | Preconfigured logical name such as `catalog-provider` |
| `operation` | `getItem`, not the raw URI |
| `routeTemplate` | `/v1/items/{sku}` instead of the actual SKU |
| `httpStatus` | Integer when a response exists |
| `requestId` | Extracted only from allowlisted headers with bounded length |
| `retryAfter` | Parsed per contract with bounded values |
| `elapsedMillis` / `attempt` | Measurements with low-cardinality labels |
| `failureKind` | HTTP_STATUS, TRANSPORT, TIMEOUT, DECODE, CONTRACT |
| `cause` | Kept internal; control stack-trace exposure |

Never copy the entire `getHeaders()`, response body, or `Throwable.toString()` into structured logs or user-facing error responses.

### 4.2. Buffer limits when creating exceptions

By default, `retrieve()`'s error handler may retain response data to construct `WebClientResponseException`. If a gateway returns a huge HTML body, reading and buffering it can exceed codec/memory budgets.

One way to configure the decoder buffer in Spring WebClient:

~~~java
WebClient boundedClient = WebClient.builder()
        .baseUrl("https://catalog.partner.example")
        .codecs(codecs -> codecs.defaultCodecs()
                .maxInMemorySize(16 * 1024))
        .build();
~~~

This limit applies to codec-related decode/buffer operations, **not the total HTTP bytes sent on the wire**. When an error response exceeds the limit, the application may receive a data-buffer or decode error instead of the clean HTTP exception expected; test oversized error bodies against your actual Spring and connector versions.

If an API routinely returns large error bodies, consider mapping in `onStatus` **using only status and allowlisted headers** without buffering the entire body. If you need a business code from error JSON, decode only when content type, size, and schema are valid, with a safe fallback when parsing fails.

## 5. onStatus: mapping statuses to meaningful errors

Primary signature in Spring 6.x:

~~~java
ResponseSpec onStatus(
        Predicate<HttpStatusCode> statusPredicate,
        Function<ClientResponse, Mono<? extends Throwable>> exceptionFunction);
~~~

`onStatus` takes:

1. A predicate selecting which statuses to handle.
2. A function from `ClientResponse` to `Mono<? extends Throwable>` producing the error emitted to the subscriber.

Handlers are evaluated in registration order; the first matching handler can determine the outcome, so register specific rules before broad ones.

Catalog example:

~~~java
import org.springframework.http.HttpStatusCode;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class CatalogWebClient {
    public record Item(String sku, String name) {}

    public static final class ItemMissingException
            extends RuntimeException {
        public ItemMissingException() {
            super("Catalog item not found");
        }
    }

    public static final class CatalogUnavailableException
            extends RuntimeException {
        private final int httpStatus;
        public CatalogUnavailableException(int httpStatus) {
            super("Catalog upstream unavailable");
            this.httpStatus = httpStatus;
        }
        public int httpStatus() {
            return httpStatus;
        }
    }

    private final WebClient client;

    public CatalogWebClient(WebClient client) {
        this.client = client;
    }

    public Mono<Item> getItem(String sku) {
        return client.get()
                .uri("/v1/items/{sku}", sku)
                .retrieve()
                .onStatus(
                        status -> status.value() == 404,
                        response -> Mono.just(
                                new ItemMissingException()))
                .onStatus(
                        HttpStatusCode::is5xxServerError,
                        response -> Mono.just(
                                new CatalogUnavailableException(
                                        response.statusCode().value())))
                .bodyToMono(Item.class);
    }
}
~~~

Here:

- `404` is mapped to the domain exception `ItemMissingException`, without placing the user's SKU into the exception message.
- `5xx` is translated to `CatalogUnavailableException` carrying the status.
- `429` and other `4xx` codes match neither handler, so they fall through to default handling and typically yield `WebClientResponseException`.
- Constructing the exception directly from status **avoids loading the error body into a String**.
- Depending on framework body handling, the error response is not decoded into `Item`; verify resource release in tests.

### 5.1. When you need to read a business error code from JSON

Suppose the partner returns:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/json

{"code":"QUOTA_EXCEEDED","message":"Account 123... reached limit"}
~~~

Assuming the contract defines `code` as machine-readable and `message` may hold personal data, extract only `code`:

~~~java
record PartnerError(String code, String message) {}

static String safeCode(String value) {
    if (value == null || !value.matches("[A-Z][A-Z0-9_]{0,47}")) {
        return "UNSPECIFIED";
    }
    return value;
}

Mono<Item> result = webClient.get()
        .uri("/v1/items/{sku}", "SKU-17")
        .retrieve()
        .onStatus(
                status -> status.value() == 422,
                response -> response.bodyToMono(PartnerError.class)
                        .map(body -> (Throwable)
                                new PartnerRejectedException(
                                        safeCode(body.code())))
                        .switchIfEmpty(Mono.just(
                                new PartnerRejectedException("UNSPECIFIED"))))
        .bodyToMono(Item.class);
~~~

`PartnerRejectedException` is an application-defined custom exception. This snippet illustrates the code-extraction technique; to run standalone, define that class and `webClient`/`Item` as in your project.

**Production additions needed:** check that response `Content-Type` matches JSON, configure buffer limits, validate `code` against the API's allowed set, and handle non-JSON or oversized error bodies. If parsing fails inside `onStatus`, preserve the HTTP status on the adapter exception rather than treating a decode error as a DNS/transport failure. Never expose the partner's `message` in logs or user responses.

### 5.2. Using createException when you want to retain the original HTTP error

Some systems want to retain Spring's original exception as `cause`:

~~~java
Mono<Item> result = webClient.get()
        .uri("/v1/items/{sku}", "SKU-17")
        .retrieve()
        .onStatus(
                HttpStatusCode::is5xxServerError,
                response -> response.createException()
                        .map(ex -> new UpstreamCallException(
                                "Catalog failure",
                                response.statusCode().value(),
                                ex)))
        .bodyToMono(Item.class);
~~~

`UpstreamCallException` is a custom application-defined type. This retains Spring's cause/response, **but can buffer the error body** to build `WebClientResponseException`, so do not use it unthinkingly on untrusted or huge responses.

When only status plus a request ID header is needed, building a compact allowlisted exception is usually preferable. When deep investigation is required, retain the cause internally with appropriate access controls and retention; do not automatically dump full stack traces and response bodies into general logs.

## 6. onStatus returning Mono.empty(): what does it mean exactly?

A special case:

~~~java
Mono<String> result = webClient.get()
        .uri("/v1/raw/{id}", "17")
        .retrieve()
        .onStatus(
                status -> status.value() == 404,
                response -> Mono.empty())
        .bodyToMono(String.class);
~~~

When a handler returns `Mono.empty()`, Spring **does not turn the matching status into an error via that handler** and instead lets the response proceed through normal body decoding. It **does not mean ignoring the 404 response** and **does not guarantee the final result is `Mono.empty()`**.

If the server returns `404` with body `{"error":"missing"}`, the example above can emit that error JSON string as a successful value! If `String.class` is replaced with a business DTO, the decoder can fail trying to parse an error body as a success DTO.

**Therefore, do not use `onStatus(..., response -> Mono.empty())` just to mean "404 = not found".** When `404` represents valid absence, consider two clearer patterns.

### 6.1. Approach 1: map the 404 exception to Mono.empty after decoding

~~~java
import org.springframework.web.reactive.function.client.WebClientResponseException;

Mono<Item> itemOrEmpty = webClient.get()
        .uri("/v1/items/{sku}", "SKU-17")
        .retrieve()
        .bodyToMono(Item.class)
        .onErrorResume(
                WebClientResponseException.NotFound.class,
                error -> Mono.empty());
~~~

This has clear semantics: if the server returns 404, emit no `Item`; if 500 or DNS fails, continue reporting the error. However, the 404 status goes through Spring's default error handling (which may retain the error body in the exception), so consider the buffer budget noted earlier.

### 6.2. Approach 2: exchangeToMono when per-status control is needed

~~~java
import java.util.Optional;
import org.springframework.http.HttpStatus;
import reactor.core.publisher.Mono;

Mono<Optional<Item>> maybeItem = webClient.get()
        .uri("/v1/items/{sku}", "SKU-17")
        .exchangeToMono(response -> {
            if (response.statusCode().value() == 404) {
                return Mono.just(Optional.empty());
            }
            if (response.statusCode().equals(HttpStatus.OK)) {
                return response.bodyToMono(Item.class)
                        .map(Optional::of);
            }
            return response.createException()
                    .flatMap(Mono::error);
        });
~~~

With `exchangeToMono`, the code explicitly controls status checking and decoding without relying on `retrieve`'s status handlers. Once the publisher returned from the callback completes, Spring checks and releases any unconsumed body; if you need to read the body, do so **inside the callback**.

Advantage: you can truly treat `404` as resource absence without passing error JSON through the success decoder. Drawback: you must handle all remaining statuses completely and obey the contract yourself, or risk mishandling unexpected codes.

### 6.3. Which approach fits best?

| Need | Approach |
| --- | --- |
| Most 2xx responses are uniform; 4xx/5xx are errors | `retrieve().bodyToMono(...)` |
| Only want to translate 404 or 429 into domain exceptions | `retrieve().onStatus(...)` |
| 404 means no data | `onErrorResume(WebClientResponseException.NotFound.class, ...)` or `exchangeToMono` |
| Must return different DTO types per status | `exchangeToMono` / `exchangeToFlux` |
| Want status + headers on a success response | `retrieve().toEntity(...)` |
| Need only status/headers, no body | `retrieve().toBodilessEntity()` |
| Want to preserve 202 pending status and operation ID | Decode body per contract and return `Pending`, never assume completed |

## 7. onRawStatus, handler ordering, and default behavior

Spring `WebClient.ResponseSpec` also provides `onRawStatus(IntPredicate, Function<...>)` when matching raw integer HTTP codes, including non-standard codes without an enum constant.

~~~java
Mono<String> result = webClient.get()
        .uri("/v1/health")
        .retrieve()
        .onRawStatus(
                status -> status == 429,
                response -> Mono.just(
                        new IllegalStateException(
                                "Partner rate limited request")))
        .bodyToMono(String.class);
~~~

When registering multiple handlers, **place specific rules before broad rules**:

~~~java
Mono<String> result = webClient.get()
        .uri("/v1/health")
        .retrieve()
        .onStatus(
                s -> s.value() == 429,
                r -> Mono.just(new RateLimitedException()))
        .onStatus(
                HttpStatusCode::is4xxClientError,
                r -> Mono.just(new PartnerClientErrorException(
                        r.statusCode().value())))
        .onStatus(
                HttpStatusCode::is5xxServerError,
                r -> Mono.just(new PartnerServerErrorException(
                        r.statusCode().value())))
        .bodyToMono(String.class);
~~~

`RateLimitedException`, `PartnerClientErrorException`, and `PartnerServerErrorException` are illustrative custom classes. Placing `is4xxClientError` before the `429` handler lets the broad rule intercept `429`, losing specialized rate-limit classification.

A handler matching only 404 does not replace default handling for 500. Whenever no handler matches an error status, Spring falls back to default error handling.

## 8. Classifying errors in a reactive pipeline

Adapter-layer exceptions fall into distinct groups:

| Error group | Signal/symptom | Example | Typical action |
| --- | --- | --- | --- |
| HTTP_STATUS | HTTP response received with error status | `WebClientResponseException` 404/429/503 | Check contract, status, retry policy |
| TRANSPORT | Request failed before a valid response | `WebClientRequestException`, DNS/TCP/TLS cause | Diagnose root cause, timeout/connect |
| TIMEOUT | Time budget exceeded | Reactor `TimeoutException` or connector error | Remote state may be unknown |
| DECODE | Returned body cannot be decoded | Invalid JSON, unsupported media type | Contract/format error; do not map to HTTP 500 |
| BUFFER_LIMIT | Buffered body exceeds cap | `DataBufferLimitException` | Bound body size and decoding strategy |
| CONTRACT | Decoded, yet missing required fields | Empty `paymentId` on a 200 response | Response contract failure |
| BUSINESS_REJECTED | API reports business rejection | `DECLINED` inside a 200 body | Return business outcome; do not retry like network |

HTTP errors from `retrieve` carry status and response body; transport errors carry only request/cause and no status. If `HTTP 200` arrives and DTO parsing fails, retain the status in adapter context if measurable, but do not wrap it as a fake `WebClientResponseException 500`.

### 8.1. onErrorMap to convert into structured adapter exceptions

A simple pattern:

~~~java
import org.springframework.web.reactive.function.client.WebClientRequestException;
import org.springframework.web.reactive.function.client.WebClientResponseException;

Mono<Item> result = webClient.get()
        .uri("/v1/items/{sku}", "SKU-17")
        .retrieve()
        .bodyToMono(Item.class)
        .onErrorMap(WebClientResponseException.class,
                ex -> new RemoteHttpFailure(
                        ex.getStatusCode().value(), ex))
        .onErrorMap(WebClientRequestException.class,
                ex -> new RemoteTransportFailure(ex));
~~~

`RemoteHttpFailure` and `RemoteTransportFailure` should be defined in the adapter. They should keep `cause`, failure kind, and **bounded** diagnostics (dependency, operation, route template, attempt, status when present) rather than copying raw response bodies.

Writing an overly broad `onErrorMap(Throwable.class, ...)` can wrap programming bugs (like `NullPointerException`) or Reactor cancellations as "network errors". Match specific exception types and leave unknown bugs intact so they are properly observed.

### 8.2. onErrorResume for controlled recovery

For example, `404` from a lookup API means "not found", whereas `503` must remain an error:

~~~java
Mono<Item> itemOrEmpty = webClient.get()
        .uri("/v1/items/{sku}", "SKU-17")
        .retrieve()
        .bodyToMono(Item.class)
        .onErrorResume(
                WebClientResponseException.NotFound.class,
                ex -> Mono.empty());
~~~

**Never write** `onErrorResume(error -> Mono.empty())` for all errors. Swallowing `503`, TLS errors, and decode failures causes callers to confuse broken infrastructure with a nonexistent resource, corrupting downstream state.

If falling back to a local cache after `503`, restrict it to data and business scenarios where stale data is acceptable, and record the fallback source in the result and metrics. Never apply it casually to payments, exact inventory, or authorization data.

## 9. Retries and bounding call counts

Reactor's `retryWhen(...)` **resubscribes** to the source on matching errors. For an HTTP call, that usually triggers a new HTTP send. Placed after `bodyToMono`, errors can come from status, transport, or decoding; filter carefully.

Example **intended only for safe GETs per contract**:

~~~java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

static boolean retryableStatus(Throwable error) {
    if (!(error instanceof WebClientResponseException ex)) {
        return false;
    }
    int status = ex.getStatusCode().value();
    return status == 429 || status == 502
            || status == 503 || status == 504;
}

Mono<Item> item = webClient.get()
        .uri("/v1/items/{sku}", "SKU-17")
        .retrieve()
        .bodyToMono(Item.class)
        .retryWhen(
                Retry.backoff(2, Duration.ofMillis(200))
                        .maxBackoff(Duration.ofSeconds(2))
                        .filter(ExampleClass::retryableStatus)
                        .onRetryExhaustedThrow(
                                (spec, signal) -> signal.failure()))
        .timeout(Duration.ofSeconds(5));
~~~

`ExampleClass` represents the enclosing class holding `retryableStatus`. In real code, use your class name or an inline predicate. With `Retry.backoff(2, ...)`, `2` means **at most two retries**, i.e., up to three attempts if errors persist within the deadline.

**Warnings:**

- Server `Retry-After` may demand a wait different from backoff; parse and honor it within deadline limits.
- `timeout(5s)` **after** `retryWhen` bounds the total duration of the preceding pipeline per Reactor semantics; it does not replace transport connect/read/write timeouts.
- A one-shot request body stream may fail to replay upon resubscription.
- For order- or payment-creating `POST` calls, retry only when the API supports idempotency keys/operation IDs or reconciliation. A timeout does not prove the server never received the request.
- Never retry `400`, `401`, `403`, `404`, `422`, or JSON parse errors by default.
- Some connectors perform internal recovery and redirects, so **application-counted attempts can differ from actual network exchanges**.

### 9.1. Cancellation and undetermined outcome

In a reactive HTTP client, a caller can cancel the subscription due to a deadline or downstream loss of interest. Cancellation normally asks the transport to stop in-flight work, yet **does not roll back server-side side effects**.

For `POST /payments`:

~~~mermaid
sequenceDiagram
    participant C as WebClient
    participant S as Payment API
    C->>S: POST /payments (Idempotency-Key: op-123)
    Note over S: Server may have recorded payment
    S--xC: Response lost or caller cancels
    Note over C: Remote outcome undetermined
    C->>S: Query operation op-123
    S-->>C: Completed or not created
    Note over C: Retry only per idempotency contract
~~~

This is **remote outcome ambiguity**. The adapter should preserve a state like `UNKNOWN` whenever the server might have processed the call; never transition straight to `FAILED` and resend with a fresh key.

## 10. onStatus and consuming response bodies: avoiding leaks and OOM

HTTP response bodies tie directly to connections and buffers. With `retrieve().bodyToMono(...)` or `bodyToFlux(...)`, Spring and the codecs manage consumption within the pipeline. When writing custom handlers, know who decodes or releases the body.

### 10.1. Body management patterns

| Handling approach | What happens | Notes |
| --- | --- | --- |
| `retrieve().bodyToMono(Dto.class)` | Decodes body via codec | 4xx/5xx become errors by default; still needs decode limits |
| `onStatus(..., response -> Mono.just(ex))` | Maps error from status/headers | Avoids buffering raw body; framework handles releasing unused body |
| `onStatus(..., response -> response.bodyToMono(ErrorDto.class)...)` | Decodes error body then builds Throwable | Enforce body limits, schema/charset, and fallback |
| `onStatus(..., response -> Mono.empty())` | Suppresses treating status as error; proceeds to decode | Does not automatically turn 404 into an empty Mono |
| `exchangeToMono(...)` | Callback controls per-status handling | Unconsumed body is checked/released by Spring after callback publisher completes |
| `bodyToFlux(DataBuffer.class)` | Low-level buffer access | Must honor `DataBuffer` ownership/release; avoid leaking pooled buffers |

Do not use the legacy `exchange()` API without compatibility reasons and an explicit body-management plan. Spring recommends `exchangeToMono`/`exchangeToFlux` when deep control is required to reduce the risk of unreleased response bodies.

### 10.2. Do not retain unbounded error JSON

Suppose a gateway returns HTTP `500` with 10 MB of HTML. If you write:

~~~java
.onStatus(HttpStatusCode::is5xxServerError,
        response -> response.bodyToMono(String.class)
                .map(html -> new IllegalStateException(html)))
~~~

the application wastes memory and risks exposing URLs or secrets. Instead, status plus a validated request ID header is usually enough:

~~~java
static String safeRequestId(String raw) {
    return raw != null && raw.matches("[A-Za-z0-9._:-]{1,96}")
            ? raw : null;
}

Mono<Item> safe = webClient.get()
        .uri("/v1/items/{sku}", "SKU-17")
        .retrieve()
        .onStatus(HttpStatusCode::is5xxServerError, response -> {
            int status = response.statusCode().value();
            String requestId = safeRequestId(
                    response.headers().asHttpHeaders()
                            .getFirst("X-Request-ID"));
            return Mono.just(
                    new RemoteServiceException(status, requestId));
        })
        .bodyToMono(Item.class);
~~~

`RemoteServiceException` is a custom exception holding two bounded fields and a safe message. Do not store `response.headers().asHttpHeaders()` wholesale, and never log the HTML body. When a business code must be parsed, validate `Content-Type` and enforce size budgets via codec configuration or bounded reads.

## 11. When to use exchangeToMono instead of retrieve?

`retrieve()` is the clean default when most 2xx responses decode to a single DTO type and error statuses map to exceptions. `exchangeToMono()` fits when different statuses yield **different result types**, or when decisions depend on headers/status before reading the body.

Example job-creation endpoint returning `201 Created` or `202 Accepted`:

~~~java
import org.springframework.http.HttpStatus;
import reactor.core.publisher.Mono;

sealed interface SubmissionResult
        permits Completed, Pending {}

record Completed(String id) implements SubmissionResult {}
record Pending(String operationId) implements SubmissionResult {}

record CreatedPayload(String id) {}
record AcceptedPayload(String operationId) {}

Mono<SubmissionResult> submission =
        webClient.post()
                .uri("/v1/imports")
                .bodyValue(new ImportCommand("batch-17"))
                .exchangeToMono(response -> {
                    if (response.statusCode().equals(HttpStatus.CREATED)) {
                        return response.bodyToMono(CreatedPayload.class)
                                .map(payload -> (SubmissionResult)
                                        new Completed(payload.id()));
                    }
                    if (response.statusCode().equals(HttpStatus.ACCEPTED)) {
                        return response.bodyToMono(AcceptedPayload.class)
                                .map(payload -> (SubmissionResult)
                                        new Pending(payload.operationId()));
                    }
                    return response.createException().flatMap(Mono::error);
                });
~~~

`ImportCommand` is an illustrative DTO to define per the real API. A `202` response maps to `Pending`, not `Completed`. `exchangeToMono` does not run `retrieve`'s default error handlers; the code must include explicit handling for unsupported statuses.

**Note on resource release:** after the `Mono`/`Flux` returned by the callback completes, Spring checks and releases any unconsumed body. If decoding is required, perform it inside the callback; never retain a `ClientResponse` to decode outside its lifecycle.

## 12. Observability and security when mapping responses

In service-integration applications, logs and metrics should distinguish **HTTP status, connector failures, decode failures, and business outcomes**.

~~~json
{
  "dependency": "catalog-provider",
  "operation": "getItem",
  "method": "GET",
  "routeTemplate": "/v1/items/{sku}",
  "httpStatus": 429,
  "failureKind": "HTTP_STATUS",
  "attempt": 2,
  "elapsedMillis": 381,
  "providerRequestId": "req_8fa2",
  "businessOutcome": "NOT_DETERMINED"
}
~~~

This illustrates curated telemetry data. Fields taken from external headers must be validated; never use user IDs, full URLs/queries, exception messages, or per-request unique IDs as high-cardinality metric labels.

### 12.1. Error levels to distinguish

| Level | Examples | Where classified |
| --- | --- | --- |
| HTTP error | 404, 429, 503 | `onStatus` or `WebClientResponseException` |
| Network error | DNS, connect reset, TLS | `WebClientRequestException` and cause chain |
| Codec error | Invalid JSON, unexpected content type | Decoder, `onErrorMap` for matching failures |
| Contract error | 200 response missing `operationId` | Post-decode validation |
| Business error | Status `DECLINED` in a 200 body | Adapter/Domain layer |
| Undetermined outcome | Timeout after POST | Orchestration and reconciliation |

### 12.2. MDC and reactive context

In a reactive pipeline, a single task may hop across threads. Never assume values in `ThreadLocal` or MDC automatically remain present across operators and threads without configured context propagation. Use Reactor `Context`, Micrometer Observation/Tracing, and proper framework integration to propagate correlation/trace IDs independently of thread identity.

Do not attach full auth tokens, cookies, or sensitive bodies to Reactor Context, as other components or logging hooks may inspect it unexpectedly. Retain only required metadata with clear scope.

## 13. Layered testing for retrieve/onStatus

The test suite should verify both **Reactor signals** and **actual HTTP request counts**, rather than asserting only exception messages.

### 13.1. Baseline test matrix

| Test case | Simulated response / fault | Expectation |
| --- | --- | --- |
| HTTP 200 valid JSON | `{"sku":"SKU-17","name":"Demo"}` | `Mono<Item>` emits one DTO and completes |
| HTTP 204 bodyless | `204 No Content` | `bodyToMono` completes empty |
| HTTP 202 pending | JSON operation ID | Returns `Pending`, not `Completed` |
| HTTP 404 default | `404` + error JSON | `WebClientResponseException.NotFound` |
| HTTP 404 custom mapping | `onStatus(404, ...)` | Correct domain exception; does not swallow 500 |
| HTTP 404 as absence | `onErrorResume(NotFound.class,...)` | `Mono.empty()`, does not decode error body as DTO |
| `onStatus(404, Mono.empty())` | `404` with error JSON | Decoder still processes body; test prevents empty-Mono misconception |
| HTTP 422 valid code | Schema-valid ErrorDto | Custom exception retains code, drops PII message |
| HTTP 422 non-JSON body | HTML or malformed JSON | Classified as decode error / safe fallback; no raw body logged |
| HTTP 429 | `Retry-After: 3` | Captures status/rate limit and drives retry conditions |
| HTTP 500/503 | Small error body | Properly classified HTTP status with/without custom exception |
| HTTP 500 oversized body | > configured buffer budget | No unbounded buffering; handles body-limit error |
| Connection refused | No HTTP response | `WebClientRequestException` or transport error, status null |
| DNS failure | Unresolvable host | Classified as DNS/transport, status null |
| TLS handshake error | Untrusted certificate | Not mapped to fake HTTP 500 |
| Timeout before response | Delay > deadline | Classified as timeout; does not assume remote did not commit |
| HTTP 200 broken JSON | Unparseable body | Decode/contract error, not treated as HTTP 500 |
| RetryWhen after HTTP 503 | Server returns 503 repeatedly | Attempts strictly bounded; deadline honored |
| POST delivered then response lost | Server persists side effect then resets | No blind retry; idempotency/reconciliation used |
| Downstream cancel | Subscriber cancels | Cleanup runs and unknown outcome handled explicitly |

### 13.2. Testing pipelines with StepVerifier

A test can verify that `404` maps to a custom exception:

~~~java
import org.junit.jupiter.api.Test;
import reactor.test.StepVerifier;

@Test
void mapsNotFoundToDomainError() {
    // fakeWebClient is configured against a mock server returning HTTP 404.
    CatalogWebClient gateway = new CatalogWebClient(fakeWebClient);

    StepVerifier.create(gateway.getItem("missing-sku"))
            .expectError(CatalogWebClient.ItemMissingException.class)
            .verify();
}
~~~

This snippet assumes `fakeWebClient` is a test fixture set up in the test class. To run it, supply a WebClient backed by `MockWebServer`, WireMock, or a mock `ExchangeFunction`; never point unit tests at the real Internet.

For 429 and retry tests, the mock server must record received requests so you can assert the maximum call count. `StepVerifier` observes only reactive outputs and does not by itself prove transport exchange counts.

### 13.3. Resource and memory checks

When response bodies are large, test both decode limits and cleanup:

- Server returns `503` with multi-MB HTML; adapter retains only status and safe ID.
- Oversized error JSON returned; parser does not allocate without bound.
- Cancel `Flux<DataBuffer>` mid-stream; verify pooled buffers and connections are released.
- Simulate response headers arriving followed by stalled body; connector and operator timeouts trigger.
- With `exchangeToMono`, do not leak `ClientResponse` outside the callback for late reading.
- Inspect test logs to confirm **no tokens, cookies, PII, or raw bodies** appear.

## 14. Integrated practice scenario

A scheduling system integrates with a partner API exposing three endpoints:

1. `GET /slots/{id}`: returns `200` with slot data or `404` if nonexistent.
2. `POST /reservations`: returns `201` on booking success, `202` if processing, `422` with code `NO_CAPACITY` if full.
3. `GET /operations/{operationId}`: looks up the outcome when POST times out or returns 202.

Tasks:

- Use `retrieve().bodyToMono(Slot.class)` for GET; map 404 to an explicit absent result.
- Use `onStatus` to convert `422` into a business exception holding code `NO_CAPACITY` without logging raw messages.
- Use `exchangeToMono` for POST when returning distinct `Completed`/`Pending` types based on `201/202`.
- Distinguish HTTP `429` and `503` from `WebClientRequestException` caused by DNS or TLS.
- Set sensible connect/response/call deadlines in transport and Reactor; a timeout must never translate directly to "booking failed".
- When POST might have been processed before timing out, query the operation ID or use an idempotency key per contract.
- Write tests for `200/201/202/404/422/429/503`, malformed JSON, oversized error bodies, socket resets, and retry counts.
- Emit structured telemetry containing dependency, route template, HTTP status, failure kind, attempt, and business outcome—without tokens, phone numbers, or user payloads.

**Acceptance criteria:** statuses map with accurate semantics, transport errors stay distinct from HTTP errors, sensitive data is protected, retries are bounded, and undetermined outcomes go through reconciliation.

## 15. Implementation checklist

1. Is `retrieve()`'s default behavior (turning `400+` into errors while `2xx` still needs separate decoding and validation) clearly understood?
2. Do `onStatus` rules use specific predicates and proper handler ordering?
3. Is a handler returning `Mono.empty()` accurately understood as **suppressing error mapping**, not discarding the response?
4. For legitimate 404s, did you pick `onErrorResume(NotFound.class,...)` or `exchangeToMono` rather than decoding error JSON as a success DTO?
5. Is logging of body/headers/message from `WebClientResponseException` restricted?
6. Are transport/DNS/TLS errors separated from HTTP statuses that received a response?
7. Are JSON decode errors on HTTP 200 classified as decode/contract errors rather than fake HTTP 500s?
8. Are oversized error bodies and `DataBufferLimitException` covered by tests?
9. Does `exchangeToMono` consume or release bodies within its lifecycle?
10. Does `retryWhen` define status filters, deadlines, backoff, and clear attempt caps?
11. For side-effecting POSTs, is there an idempotency key or outcome-lookup mechanism before retrying?
12. Does Reactor Context/tracing propagate correlation IDs across thread hops without exposing secrets?
13. Do tests assert both network exchange counts and business states?

## 16. References

- [Spring Framework — WebClient retrieve](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-retrieve.html): default 4xx/5xx rules and using `onStatus`.
- [Spring Framework 6.2 — WebClient.ResponseSpec API](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/web/reactive/function/client/WebClient.ResponseSpec.html): `onStatus`, `onRawStatus`, `bodyToMono`, `toEntity` signatures and `Mono.empty()` semantics.
- [Spring Framework — WebClient exchange](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-exchange.html): `exchangeToMono`, `exchangeToFlux`, and body release.
- [Spring Framework — WebClient configuration](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html): connector, codec, and client configuration.
- [Project Reactor — error handling](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html): `onErrorResume`, `onErrorMap`, `doOnError`.
- [Project Reactor — retry](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html#_retrying): retry signals and backoff.

## 17. Key takeaways

- `retrieve()` is a convenient API for extracting bodies/entities. By default it errors on HTTP statuses 400 and above via `WebClientResponseException`; never infer business success solely from a 2xx status.
- `onStatus(predicate, handler)` translates statuses into structured exceptions. Register specific handlers before broad ones.
- `onStatus(..., response -> Mono.empty())` **does not discard the response**—it only suppresses mapping that status as an error; the body still flows through the normal decoder.
- `WebClientResponseException` carries error status/headers/body that can aid debugging yet contain sensitive data. Retain only validated, bounded diagnostics.
- `WebClientRequestException` and DNS/TCP/TLS failures are transport errors, not fake HTTP 500s. Malformed JSON on HTTP 200 is a decode/contract error.
- `exchangeToMono` fits when deep per-status control is needed, decoding inside the callback and letting Spring release unconsumed data.
- `retryWhen` can trigger extra network requests. Retry only when method, body, and business semantics permit; timeout or cancellation after a POST does not prove the server failed to commit.
- Simultaneously testing status handling, error signals, body limits, resource release, attempt counts, and business outcomes makes HTTP integration clients far more reliable.

By drawing clear boundaries between HTTP status codes, transport failures, decoding errors, and business rejections, Spring WebClient returns meaningful data or errors while safeguarding sensitive data, observability, and recovery under abnormal network conditions.
