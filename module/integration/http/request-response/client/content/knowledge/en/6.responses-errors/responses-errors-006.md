# Distinguishing HTTP errors, connection errors, timeouts, and decoding errors

When calling an external service, an application often shows only a generic message: "Unable to reach the API." That phrasing obscures four very different situations: **the server returned an HTTP status indicating an error**, **a connection could not be established or maintained**, **the call did not finish within the allowed time**, or **a response was received but the data could not be decoded**. Each situation has distinct evidence, retryability, business impact, and observability needs.

This lesson belongs to the **Responses and Errors** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module. The goal is to design reliable HTTP clients for service-integration applications: distinguishing failures at the network/HTTP/data boundaries, handling them with Java 21 `HttpClient` and Spring Framework `RestClient`/`WebClient`, choosing timeouts and retries, capturing diagnostics, and testing abnormal network conditions.

Throughout this lesson, imagine `OrderService` querying inventory and charging payments over HTTP. If `GET /stock` returns `503`, that is different from `GET` hitting a DNS error. If `POST /payments` times out, you certainly cannot conclude the payment gateway did not charge the customer. **Accurate error classification is a prerequisite for correct business handling.**

## 1. Classify first by the evidence the client possesses

Errors can be split into two branches: **a reliable HTTP response was received on the client side** or **the HTTP exchange could not be completed at the client level**.

```mermaid
flowchart TD
    A["HTTP client calls external service"] --> B{"Complete HTTP response per used API?"}
    B -- "Yes" --> C{"What are status and body?"}
    C -- "4xx / 5xx" --> D["HTTP error: keep status, headers, error body"]
    C -- "2xx, invalid body" --> E["Decoding or data contract error"]
    C -- "2xx, valid body" --> F["Check business outcome"]
    B -- "No" --> G{"What happened?"}
    G -- "DNS / TCP / TLS / reset" --> H["Connection / transport failure"]
    G -- "Exceeded time limit" --> I["Timeout"]
    G -- "Truncated while reading body" --> J["I/O error reading response"]
```

This diagram is a **model for error handling**, not a claim that every exception corresponds strictly to a single phase. In practice, an HTTP library can receive the status line and then fail while reading the body; a method that returns a complete response may **throw an exception before returning the response object to the caller**. Always inspect the exception type, root cause, and whatever metadata the library preserves.

| Category | Examples | What does the client know for certain? | What cannot be inferred automatically? |
|---|---|---|---|
| **HTTP error** | `400`, `401`, `404`, `429`, `503` | Received a response with a status and usually headers/body | That every `4xx` is user fault; that every `5xx` is retryable; that the action definitely did not run |
| **Connection/transport error** | DNS failure, TCP refused, TLS handshake failure, connection reset | A normal HTTP exchange did not complete | That the request definitely never reached or ran on the server |
| **Timeout** | Connect timeout, response timeout, expired deadline | One phase or the whole call exceeded its time limit | That the server definitely did not process or rolled back |
| **Decoding error** | Malformed JSON, wrong charset, unexpected empty body | Data arrived, but the client cannot interpret it per contract | That the data equals a `500` error or a business failure |
| **Business error** (additional) | `200` with status `DECLINED` | HTTP and possibly JSON are both valid | That the business action succeeded just because HTTP status is `200` |

**Diagnose from evidence, not merely exception names.** For example, `504 Gateway Timeout` is an **HTTP response from a gateway**, unlike `HttpTimeoutException` raised when the client waited too long without receiving a complete response.

## 2. HTTP error: response present, status carries semantics

The HTTP status is the outcome of processing the request at the HTTP layer. Codes `4xx` and `5xx` are typically treated as error responses, though an API may still define them as expected business branches.

### 2.1. Do not lump all 4xx into "bad request"

| HTTP status | Common meaning | Appropriate client handling |
|---|---|---|
| `400 Bad Request` | Request invalid according to the server | Check URI, headers, body, schema; retrying verbatim is usually pointless |
| `401 Unauthorized` | Missing or invalid authentication credentials | May refresh token per policy; do not retry infinitely |
| `403 Forbidden` | Server refuses access rights | Check permissions and token scopes; do not retry as-is |
| `404 Not Found` | Resource or route not found | May be a valid "SKU absent," or a misconfigured URL |
| `409 Conflict` | Conflict with resource state | May require sync/reconciliation; do not overwrite blindly |
| `412 Precondition Failed` | Condition like `If-Match` no longer holds | Re-read version then decide change per business logic |
| `415 Unsupported Media Type` | Server rejects the sent representation or content coding | Fix `Content-Type`/`Content-Encoding`; do not retry verbatim |
| `422 Unprocessable Content` | Syntax may be valid, but content cannot be processed semantically | Display/normalize validation errors per contract |
| `429 Too Many Requests` | Server is rate limiting traffic | Slow down; consider `Retry-After` and deadline |

A `404` on `GET /products/{sku}` may map to `ProductNotFound`, whereas the same status on `POST /v1/payments` could mean **wrong endpoint or wrong version**. Never map a status solely from its digits: you need the method, endpoint, and API contract context.

### 2.2. 5xx indicates a server/gateway error, not guaranteed retry safety

| HTTP status | Key points |
|---|---|
| `500 Internal Server Error` | Upstream reports a generic processing failure; side-effecting work may have started |
| `502 Bad Gateway` | Gateway received an invalid response from upstream; client still **has an HTTP response** |
| `503 Service Unavailable` | Server overloaded/in maintenance; may include `Retry-After` |
| `504 Gateway Timeout` | Gateway timed out waiting for upstream; **not a client-side timeout exception** |

For instance, a proxy returns `504` after the payment gateway accepted the charge command, because the response did not reach the gateway in time. The client receives an error status, yet the payment state may still be **unknown**. Unconditionally retrying `POST` risks charging twice.

### 2.3. Preserving error response details

An error response might include:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 3
X-Request-Id: req-7f82

{
  "type": "https://api.example.com/problems/rate-limit",
  "title": "Too many requests",
  "status": 429,
  "detail": "Rate limit exceeded"
}
```

The client should retain the **status**, useful headers like `Retry-After` and request ID, plus safe diagnostic error info. The `status` field inside Problem Details JSON is body data, **not a replacement for the HTTP status line**. If the error body is truncated, malformed JSON, or has an unexpected media type, the client must still preserve the **original HTTP status** instead of turning the whole thing into a "JSON parse error" that hides the `429`.

**Never assume an error body is always JSON.** Gateways may return `502 text/html`, servers may return empty error bodies, or errors may use `application/problem+json` while success responses use `application/json`.

## 3. Connection and transport errors: request/response incomplete

An HTTP call passes through multiple stages before the application processes a response:

```text
Build URI / authenticate
       ↓
DNS (if needed)
       ↓
Reuse pooled connection or open new TCP connection
       ↓
TLS handshake (for HTTPS, if needed)
       ↓
Send request headers / body
       ↓
Server processes
       ↓
Receive status / headers / body
       ↓
Decode content
```

Different stages fail in different ways:

| Fault | Typical symptom | Investigation direction |
|---|---|---|
| DNS resolution failure | Cannot resolve host address | Hostname, DNS resolver, environment config, internal network |
| TCP connection refused | Target rejects new connections | Host/port, firewall, whether target app is listening |
| Network unreachable / reset | Path unreachable or connection dropped | Routing, NAT, proxy, load balancer, idle connection closed |
| TLS handshake/certificate failure | Cannot establish trusted HTTPS channel | CA/trust store, hostname, certificates, TLS version, mTLS |
| Disconnect during upload | Request body not fully sent from client side | How many bytes upstream received, proxy closed connection, retry safety |
| Disconnect during download | Incomplete response body | Do not parse partial JSON as valid data |
| Connection pool exhausted/waiting | Request cannot acquire a slot in time | Pool size, concurrency limit, slow downstream, resource leak |

Not every library reports "connect failure" with the same exception. Nor should you assume **a connection error means the server never processed the request**: over a reused connection, the request may have been sent, processed by the server, and only then dropped on the response path. Use **the observed stage** and business semantics to assess retry safety.

### TLS errors differ from HTTP 401/403

A certificate failure happens **before any application HTTP response exists**, whereas `401`/`403` are HTTP statuses returned by the server. Swapping tokens will not fix a TLS trust error; disabling certificate verification to "fix" SSL is unsafe. TLS errors require checking trust store config, certificates, hostnames, mTLS, proxies, and connection routing.

## 4. Timeout: a wait limit, not a business conclusion

A timeout is a **time-limiting policy**. When it expires, the client stops waiting or cancels the operation according to the library/transport's capabilities. A timeout is not proof that the server rolled back the request.

### 4.1. Distinguishing wait-time limits

| Limit type | Common scope | Example |
|---|---|---|
| **Connect timeout** | Establishing a new connection to target; may have sub-phases per transport | TCP connect fails within 500 ms |
| **Response/read timeout** | Waiting for response or incoming bytes within transport-defined intervals | No response data within 2 s |
| **Request timeout** | A single HTTP exchange as defined by the library | JDK `HttpRequest.Builder.timeout(...)` |
| **Connection-pool acquisition timeout** | Waiting for a connection slot from the pool | Pool busy, exhausted before sending |
| **Total deadline** | Budget for the business operation across all calls, serialization, retries, backoff | Checkout flow must finish within 1.5 s |
| **Reactive pipeline timeout** | Time a subscription waits for signals per operator | Reactor `Mono.timeout(Duration)` |

Option names like "readTimeout" or "responseTimeout" **are not uniform** across JDK HttpClient, Spring request factories, and Reactor Netty. Check the exact definition for your actual transport rather than assuming they represent an end-to-end deadline.

Example order flow with a 1,500 ms budget:

```text
Validate request + DB:             250 ms
Inventory call attempt 1:          350 ms
Valid backoff:                     100 ms
Inventory call attempt 2:          350 ms
Payment + internal completion:     350 ms
Buffer:                            100 ms
Total:                           1,500 ms
```

If each individual call had a 2-second timeout, a single slow call could blow through the 1.5-second budget. Track the overall deadline across steps; launch a new retry only if sufficient reasonable time remains.

### 4.2. Timeout after POST can leave an unknown outcome

```mermaid
sequenceDiagram
    participant O as OrderService
    participant P as Payment API
    O->>P: POST /payments (idempotency-key: order-901)
    P->>P: Record payment charge
    P--xO: Response lost or arrived too late
    Note over O: Client timed out
    Note over P: Payment may have succeeded
    O->>P: GET /payments/by-key/order-901
    P-->>O: Transaction status per contract
```

Proper handling depends on the API:

- Partner supports **idempotency key**: keep the same key for the same business intent; retry only per partner policy.
- **Status-query API** exists: reconcile before altering order state.
- Callbacks/webhooks exist: process the final outcome with signature/validity verification and deduplication.
- No verification mechanism exists: keep business status as **UNKNOWN/PENDING**, alert, and reconcile via operational workflow; never infer `FAILED` solely from a timeout.

This applies both when receiving `502`/`504` and when receiving no response. Separate technical failure from **certainty about side effects**.

## 5. Decoding error: data received, yet unusable

A decoding (*decoding/deserialization*) failure occurs when the client fails to convert response bytes into the target data structure. It differs from an HTTP error: the status can be `200 OK`, yet the body violates the contract.

### 5.1. Four layers to inspect

1. **Is there a body?** `204 No Content` and `HEAD` responses normally have no content; a `200` with an empty body violates the contract if the endpoint promises a DTO.
2. **Is the media type right?** The client expects `application/json` but receives `text/html` from a proxy or `application/octet-stream`.
3. **Are syntax/charset/codec valid?** Broken JSON, invalid UTF-8 per parser rules, truncated response, or failed gzip decompression.
4. **Are schema/semantics valid?** Valid JSON missing a required field, negative numbers where business rules require non-negative, or a `sku` mismatching the request.

| Response | HTTP status | Primary issue |
|---|---|---|
| `{"sku":"A","available":5}` | `200` | Potentially successful after validation |
| `{bad-json` | `200` | **Decode/syntax error** |
| `<html>Upstream error</html>` with `Content-Type: text/html` | `200` | **Content-type mismatch** / contract violation |
| `{"sku":"A","available":-7}` | `200` | **Schema/business rule invalid** despite parseable JSON |
| Empty body | `200` | **Missing payload** if contract requires data |
| No content | `204` | Potentially valid success; do not force JSON parsing |
| Malformed error JSON returned with `503` | `503` | **Primary HTTP error**; error-body decode failure is secondary info |

A deserialization error should never be "patched over" by returning a default object like `available=0`: users would see "out of stock" when the system actually failed to read data. Define a dedicated integration error type and preserve the root cause.

### 5.2. Decoders are not business validators

Jackson or another codec can construct `Stock(String sku, Integer available)` with `available == null` if a field is missing, depending on configuration. After deserializing, enforce required invariants instead of assuming "no exception thrown" means valid data:

```java
public record Stock(String sku, Integer available) {
    public Stock {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku is required");
        }
        if (available == null || available < 0) {
            throw new IllegalArgumentException(
                    "available must be a non-negative integer");
        }
    }
}
```

If a response has `status=200` with an invalid schema, that is a contract failure between client and server. You may alert and open a circuit breaker where appropriate, but **retrying verbatim usually will not fix** a deterministic schema bug.

## 6. Classification matrix across JDK, Spring RestClient, and WebClient

Exception names differ across libraries; application policy should rest on the **underlying failure category**.

| Error category | JDK `HttpClient` (Java 21) | Spring Framework 6.1 `RestClient` | Spring Framework 6.1 `WebClient` |
|---|---|---|---|
| Received HTTP `404`/`503` | `HttpResponse.statusCode()`; `send` does not throw automatically on status | `retrieve()` throws `RestClientResponseException` subtype by default, usually `HttpClientErrorException`/`HttpServerErrorException` | `retrieve()` emits `WebClientResponseException` signal by default |
| DNS/TCP/TLS/reset | `IOException` and specific causes | Typically via `ResourceAccessException` with underlying cause; transport-dependent | Typically via `WebClientRequestException` with underlying cause; connector-dependent |
| Connect timeout | `HttpConnectTimeoutException` (subclass of `HttpTimeoutException`) | I/O exception from request factory; inspect cause | May be cause of `WebClientRequestException` or connector timeout |
| Request/response timeout | `HttpTimeoutException` or relevant `IOException` | Request factory/transport timeout; inspect cause | Connector timeout or Reactor `TimeoutException` from `timeout()` |
| JSON parse/decode | External JSON library like Jackson; no built-in JSON parser in `HttpClient` | Message converter/deserialization error, usually under `RestClientException` or conversion cause | `DecodingException`/`CodecException` or cause inside reactive pipeline |
| Valid JSON violating business rules | Application validation exception | Application validation exception | Application validation exception as an error signal |

Key points:

- `RestClientResponseException` carries status, headers, and response body via Spring's mechanism. It extends `RestClientException`, so **catch the more specific type first**.
- `ResourceAccessException` usually wraps transport I/O errors; do not assume every `ResourceAccessException` means "TCP refused." Inspect `cause` to separate TLS, connect timeouts, or resets.
- `WebClientResponseException` corresponds to an HTTP response; `WebClientRequestException` corresponds to request/transport failures. Never collapse both into `onErrorResume(e -> Mono.empty())`, losing the cause.
- `TimeoutException` can be raised by a reactive operator outside the HTTP transport. Know where the timeout is placed to classify accurately.
- With `BodyHandlers.ofString()`, JDK decodes bytes into a string using its charset rules; to **explicitly inspect content type, size, and raw bytes**, use `BodyHandlers.ofByteArray()` and decode in the adapter.

## 7. Java 21 example: separating HTTP status, transport timeout, and JSON decoding

The code below shows **the boundary of an HTTP adapter**: catch network errors only around `send()`, then validate status, media type, and decode/validate the body in separate steps. Jackson is an external dependency provided by the application, not built into JDK `HttpClient`.

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Locale;

public final class InventoryJdkGateway {
    private final HttpClient http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(1))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    private final ObjectMapper mapper = new ObjectMapper();

    public Stock getStock(String sku) {
        String encodedSku =
                URLEncoder.encode(sku, StandardCharsets.UTF_8);

        URI uri = URI.create(
                "https://inventory.example.com/v1/stock?sku=" + encodedSku);

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(2))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<byte[]> response;
        try {
            response = http.send(
                    request, HttpResponse.BodyHandlers.ofByteArray());
        } catch (HttpConnectTimeoutException ex) {
            throw new DownstreamTimeout("CONNECT_TIMEOUT", ex);
        } catch (HttpTimeoutException ex) {
            throw new DownstreamTimeout("REQUEST_TIMEOUT", ex);
        } catch (IOException ex) {
            throw new DownstreamTransportFailure(ex);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new DownstreamTransportFailure(ex);
        }

        // Status is the HTTP result; do not send every body to the JSON decoder.
        if (response.statusCode() != 200) {
            throw new DownstreamHttpFailure(response.statusCode());
        }

        String contentType = response.headers()
                .firstValue("Content-Type")
                .orElse("")
                .split(";", 2)[0]
                .trim()
                .toLowerCase(Locale.ROOT);
        if (!contentType.equals("application/json")) {
            throw new DownstreamDecodeFailure(
                    "Expected application/json, got " + contentType,
                    null);
        }

        if (response.body().length == 0) {
            throw new DownstreamDecodeFailure("Empty body", null);
        }

        try {
            Stock stock = mapper.readValue(response.body(), Stock.class);
            if (stock.sku() == null || stock.available() == null
                    || stock.available() < 0
                    || !stock.sku().equals(sku)) {
                throw new DownstreamDecodeFailure(
                        "Invalid stock contract", null);
            }
            return stock;
        } catch (JsonProcessingException ex) {
            throw new DownstreamDecodeFailure("Invalid JSON", ex);
        }
    }

    public record Stock(String sku, Integer available) {}

    public static final class DownstreamHttpFailure
            extends RuntimeException {
        public final int status;
        public DownstreamHttpFailure(int status) {
            super("Inventory HTTP " + status);
            this.status = status;
        }
    }

    public static final class DownstreamTransportFailure
            extends RuntimeException {
        public DownstreamTransportFailure(Throwable cause) {
            super("Inventory transport failure", cause);
        }
    }

    public static final class DownstreamTimeout
            extends RuntimeException {
        public DownstreamTimeout(String phase, Throwable cause) {
            super("Inventory " + phase, cause);
        }
    }

    public static final class DownstreamDecodeFailure
            extends RuntimeException {
        public DownstreamDecodeFailure(String message, Throwable cause) {
            super(message, cause);
        }
    }
}
```

**Key points in the example:**

1. JDK `send()` **returns a response for HTTP `404`/`503`** when the exchange finishes; status-based errors are decided by the adapter.
2. `HttpConnectTimeoutException` is caught **before** `HttpTimeoutException` because it is a subtype.
3. `IOException` is caught strictly around `send()`. Putting `mapper.readValue(...)` inside the same `try` block and catching `IOException` could misclassify JSON parsing errors (which can extend `IOException`) as **network failures**.
4. `InterruptedException` restores the interrupt flag rather than silently ignoring task cancellation.
5. The media-type check is simplified for a JSON contract; production code should use a syntactically compliant media-type parser and enforce response-size limits.
6. Data contract errors are detected **after** JSON parsing, not conflated with HTTP status errors.
7. The example performs no automatic retries. Retrying belongs to an adapter/business policy aware of error types and idempotency.

For simplicity, the example treats any status other than `200` as `DownstreamHttpFailure`. In real integrations, `404` may map to "SKU not found," and `304` or `204` may be valid on other endpoints; never copy `status != 200` blindly across all APIs.

Retaining `HttpResponse<byte[]>` also enables reading error statuses, headers, and bodies per contract. When parsing error bodies, limit length and **never let an error-body decode failure mask the original HTTP status**.

## 8. Spring Framework 6.1 RestClient: catch response errors before transport errors

With `RestClient` in a Spring Boot 3.3 application, `retrieve()` provides default error handling for HTTP `4xx`/`5xx`. In integration code, you can receive raw bytes first and decode in a separate step to keep error boundaries sharp.

```java
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Service;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;

@Service
public class InventoryRestGateway {
    private final RestClient client;

    public InventoryRestGateway(RestClient.Builder builder) {
        this.client = builder
                .baseUrl("https://inventory.example.com")
                .build();
    }

    public byte[] fetchStockBytes(String rawSku) {
        try {
            ResponseEntity<byte[]> response = client.get()
                    .uri(uri -> uri.path("/v1/stock")
                            .queryParam("sku", rawSku)
                            .build())
                    .accept(MediaType.APPLICATION_JSON)
                    .retrieve()
                    .toEntity(byte[].class);

            byte[] body = response.getBody();
            if (body == null) {
                throw new IllegalStateException(
                        "Inventory response body is missing");
            }
            return body;
        } catch (RestClientResponseException ex) {
            // HTTP status present (4xx/5xx); preserve status/headers/error body.
            throw new InventoryHttpException(
                    ex.getStatusCode().value(), ex);
        } catch (ResourceAccessException ex) {
            // I/O or timeout from request factory: inspect cause.
            throw new InventoryTransportException(ex);
        } catch (RestClientException ex) {
            // Other client failure: converter, setup, execution...
            throw new InventoryClientException(ex);
        }
    }

    public static class InventoryHttpException
            extends RuntimeException {
        public final int status;
        public InventoryHttpException(int status, Throwable cause) {
            super("Inventory HTTP " + status, cause);
            this.status = status;
        }
    }

    public static class InventoryTransportException
            extends RuntimeException {
        public InventoryTransportException(Throwable cause) {
            super("Inventory transport failure", cause);
        }
    }

    public static class InventoryClientException
            extends RuntimeException {
        public InventoryClientException(Throwable cause) {
            super("Inventory client failure", cause);
        }
    }
}
```

This illustrates **coarse classification at the HTTP boundary**. Add a `decodeStock(byte[])` method checking `Content-Type` and schema after fetching; if `Content-Type` validation is needed, return headers alongside bytes or switch to `exchange(...)` to inspect the response inline. Never assume all remaining `RestClientException` subclasses are decode errors: they may stem from converters, setup, or other execution issues.

If the API treats `404` as a normal business branch, use `onStatus(...)` with a dedicated mapper, or `exchange((request, response) -> ...)` to read status and body explicitly. With `exchange(...)`, the application must handle HTTP statuses explicitly since `retrieve()`'s default status handling is bypassed.

**Timeouts and connection pools depend on the request factory:** `RestClient` is a synchronous facade; TCP/TLS/timeout behavior may flow through JDK's factory, Apache HttpComponents, or another transport. To separate connect timeouts from read timeouts, check the specific request factory and exception causes rather than relying solely on the `ResourceAccessException` wrapper name.

## 9. Spring Framework 6.1 WebClient: separating error signals in reactive pipelines

`WebClient` uses `Mono`/`Flux`. With `retrieve()`, `4xx`/`5xx` statuses typically become `WebClientResponseException`; request/transport errors become `WebClientRequestException`; decoding errors surface as `DecodingException` or codec-related exceptions.

The example below maps common failures into application-boundary failure groups:

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import org.springframework.core.codec.DecodingException;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientRequestException;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;

@Service
public class InventoryWebGateway {
    private final WebClient api;

    public InventoryWebGateway(WebClient.Builder builder) {
        this.api = builder
                .baseUrl("https://inventory.example.com")
                .build();
    }

    public Mono<Stock> getStock(String rawSku) {
        return api.get()
                .uri(uri -> uri.path("/v1/stock")
                        .queryParam("sku", rawSku)
                        .build())
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .bodyToMono(Stock.class)
                .switchIfEmpty(Mono.error(
                        new IllegalStateException("Missing stock body")))
                .timeout(Duration.ofSeconds(2))
                .onErrorMap(WebClientResponseException.class, ex ->
                        new InventoryFailure("HTTP_"
                                + ex.getStatusCode().value(), ex))
                .onErrorMap(TimeoutException.class, ex ->
                        new InventoryFailure("DEADLINE_TIMEOUT", ex))
                .onErrorMap(WebClientRequestException.class, ex ->
                        new InventoryFailure("TRANSPORT", ex))
                .onErrorMap(DecodingException.class, ex ->
                        new InventoryFailure("DECODE", ex));
    }

    public record Stock(String sku, Integer available) {}

    public static class InventoryFailure extends RuntimeException {
        public InventoryFailure(String kind, Throwable cause) {
            super(kind, cause);
        }
    }
}
```

**Additions needed for production:**

- `switchIfEmpty(...)` catches a missing body but currently emits `IllegalStateException`; replace it with an application **contract/decode** exception.
- Decoding the object does not ensure `available >= 0` or that `sku` matches the input. Add validation in `map(...)` or inside a validating DTO.
- `Mono.timeout(Duration)` limits the duration for the subscribed publisher at that point in the chain; when retrying, design an **overall deadline** that does not reset unintentionally on every attempt.
- A connector/Netty timeout may be wrapped inside `WebClientRequestException` rather than Reactor's `TimeoutException`. Separating "connect vs response timeout" requires inspecting the cause chain and connector configuration.
- With `retrieve()`, an `application/problem+json` error body may be stored inside `WebClientResponseException`; parse it safely within bounds to construct domain errors while always keeping the original HTTP status.
- With `exchangeToMono(...)`, you can inspect status and headers before decoding to handle special contracts; ensure the response body is consumed or released per the API contract.
- Never use `onErrorResume(e -> Mono.empty())` across all errors just to keep the stream alive: that masks HTTP `503`, timeouts, or invalid schemas as empty data.
- Never call `block()` on a reactive event loop. If an MVC caller needs a synchronous result, define clear boundaries and thread models.

This snippet focuses on **exception classification**. In projects calling many endpoints, place the error classifier and metric/trace templates in a shared client adapter, while keeping retry rules per operation.

## 10. Designing an error model for integration applications

HTTP libraries and transports throw different exceptions. The business layer should not have to catch `IOException`, `WebClientResponseException`, or `ResourceAccessException` directly to decide what to report to users. An adapter can map them into a **stable error model**:

| Normalized error kind | Important metadata | Example business decision |
|---|---|---|
| `REMOTE_HTTP` | Downstream, method, endpoint template, HTTP status, retry-after, request ID | `404` → SKU does not exist; `429` → throttle |
| `NETWORK` | Observed phase/timing, TLS/DNS/reset cause | Mark downstream temporarily unreachable |
| `TIMEOUT` | Connect/response/total deadline, elapsed time, attempt count | Unknown state for operations with side effects |
| `DECODE` | Expected/actual media type, parser error, body size | Report contract violation, alert integration team |
| `CONTRACT` | Missing field, schema version, invalid business value | Reject returned data |
| `BUSINESS_REJECTED` | API-defined business rejection code | Show context-appropriate business message |

Example transport-independent model:

```java
public enum DownstreamFailureKind {
    REMOTE_HTTP,
    NETWORK,
    TIMEOUT,
    DECODE,
    CONTRACT,
    BUSINESS_REJECTED
}

public record DownstreamFailure(
        DownstreamFailureKind kind,
        String service,
        String operation,
        Integer httpStatus,
        String requestId,
        boolean outcomeKnown,
        String safeMessage
) {}
```

The `outcomeKnown` flag **must not be inferred solely from whether an HTTP status exists**: `503` on a payment transaction does not guarantee zero side effects, and `200` can accompany a `PENDING` status. In real systems, define richer outcome states such as `CONFIRMED_SUCCESS`, `CONFIRMED_FAILURE`, and `UNKNOWN` per contract if needed.

**Separate internal error objects from user-facing responses.** Logs/traces can hold the exception chain, status, and safe request ID; external responses must never expose internal hostnames, access tokens, raw bodies with personal data, or stack traces.

## 11. Retry: resend only with sound justification

Error classification informs retry decisions, **not an automatic permission to retry**. Whether repeating a request is safe depends on the method, idempotency key, target contract, and business state.

| Failure | GET inventory lookup | POST payment creation |
|---|---|---|
| `400`/`415` from invalid request | Do not retry verbatim; fix request | Do not retry verbatim |
| `401` expired token | May refresh token per policy and retry once | Only if request is safe/idempotent and deadline permits |
| `404` | Usually return "not found" if defined by contract | Investigate route/contract; do not assume retry safety |
| `429` | May retry a few times after backoff/`Retry-After` | Only per contract/idempotency; avoid duplicate charges |
| `503`/`504` | May retry within limits if deadline remains | Reconcile or reuse same idempotency key before retrying |
| DNS/connect failure | May retry transient glitches; avoid retrying persistent config/TLS errors | Assess certainty and deduplication guarantees |
| Timeout after sending request | May retry GET within budget | **UNKNOWN**; do not blindly resend |
| Invalid JSON/schema | Usually do not retry; report contract failure | Do not retry; preserve evidence and investigate |
| `200` response with `DECLINED` | Per business contract | Never treat business rejection as a network error to retry |

Required guardrails:

1. **Maximum attempt count** and remaining deadline budget.
2. **Exponential backoff with jitter** so clients do not stampede together.
3. **Honor `Retry-After`** when present, parsing valid values and checking against deadlines.
4. **Keep retry responsibility at one primary layer** where possible, avoiding stacked retries across gateway, service, and SDK.
5. **Concurrency caps, pool limits, bulkheads/circuit breakers** so one overloaded downstream does not bring down the entire application.
6. **Track idempotency/outcomes** for side-effecting calls; never treat a successful retry as proof that the previous attempt never ran.

HTTP `GET` has safe and idempotent semantics per specification, though poorly implemented APIs can still cause side effects. `PUT`/`DELETE` have idempotent semantics, yet clients must check specific contracts; `POST` is not idempotent by default, though some APIs support `Idempotency-Key` for deduplication.

### Understanding Retry-After properly

`Retry-After` can represent a **delay in seconds** or an **HTTP-date**, not just a single integer format. When receiving `429` or `503` with a valid header, clients may use it as a retry-timing hint; if the wait exceeds the deadline or quota, terminate cleanly instead of waiting indefinitely.

## 12. Observability: measure failure categories separately

A single "HTTP client failed" metric makes root-cause analysis much harder. In production integrations, measure and log:

| Metric / attribute | Suggested values | Purpose |
|---|---|---|
| `service` / `operation` | `inventory / get-stock` | Identify dependency and operation semantics |
| `http.status_code` | `429`, `503`, or **absent** | Recorded only when an HTTP response was received |
| `failure.kind` | `HTTP`, `NETWORK`, `TIMEOUT`, `DECODE`, `CONTRACT` | Track accurate failure trends |
| `duration_ms` | Total call duration | Detect p95/p99 latency issues |
| `timeout.phase` | `connect`, `response`, `total` when identifiable | Pinpoint which phase stalled |
| `retry.attempt` | Attempt number executed | Detect whether retries amplify load |
| `downstream.request_id` | API-issued ID | Cross-reference logs and support tickets |
| `trace_id` | Distributed trace ID | Stitch calls across services |

When no HTTP response exists, never invent a `500` or `504` status for a connection timeout. Record "no response" or leave status absent and classify the failure separately. Conversely, receiving `504` from a gateway must be recorded as **HTTP status 504**, never stripped and relabeled as an internal timeout.

**Avoid sensitive data and high cardinality:** never use full URLs with customer IDs, tokens, session IDs, or response bodies as metric labels. Logs should use endpoint templates, elapsed time, status, failure kind, request ID, and redacted messages. For decode errors, if body inspection is needed for diagnostics, store only controlled, size-bounded samples stripped of personal information.

## 13. Testing the four failure groups with an HTTP mock server

Unit tests for exception-mapping methods verify domain errors, while integration tests using WireMock, MockWebServer, or another HTTP test server reproduce real HTTP responses, delays, connection drops, and corrupted bodies. A mock that only returns valid JSON **does not prove** the client handles abnormal networks.

### 13.1. Minimum test matrix

| Test case | Simulated server/network | Classification and behavior to verify |
|---|---|---|
| HTTP `404` | Returns `404 application/problem+json` | Status present; mapped per contract; not a network error |
| HTTP `429` | Returns `429` + `Retry-After: 2` | Preserves header; retries only if deadline/contract allows |
| HTTP `503` | Returns `503`, then `200` | Bounded retry for GET; attempt count recorded |
| HTTP `504` | Gateway returns status `504` | Records HTTP status; not confused with client timeout exception |
| DNS failure | Unresolvable host in controlled test setup | `NETWORK`, status absent |
| TCP refused | No server listening on test port | `NETWORK`, no HTTP response |
| TLS certificate mismatch | TLS server with untrusted certificate | `NETWORK/TLS`, verification not disabled |
| Connect timeout | Unreachable connect within timeout in suitable test environment | `TIMEOUT/connect` when identifiable |
| Response timeout | Server accepts connection but delays response past limit | `TIMEOUT`, deadline honored |
| Reset mid-body | Server sends partial payload then closes connection | Partial JSON not parsed as valid data |
| Status `200` + HTML | `Content-Type: text/html` and HTML body | `DECODE/CONTRACT`, response metadata kept |
| Status `200` + broken JSON | `{bad-json` | `DECODE`; not fabricated as HTTP `500` |
| Status `200` + missing field | `{"sku":"A"}` | `CONTRACT` or validation error |
| Valid `204` | Response without body | No deserialization attempted |
| HTTP `500` + broken body | `500 application/json` with unparseable JSON | Keeps HTTP `500` as primary cause |
| Timeout after `POST /payments` | Server commits transaction but delays response | No duplicate charge; reconciliation/idempotency used |
| Concurrent timeouts | Multiple connections waiting on downstream | Pool/threads not exhausted; concurrency capped |

Not every scenario fits a single in-process mock. Real connect timeouts may need controlled network/proxy tests; TLS mismatches need an HTTPS test server; pool exhaustion needs real transport tests. Time-dependent tests should use generous margins and avoid uncontrolled `Thread.sleep`.

### 13.2. Verifying status is not masked by parser errors

A critical test:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
X-Request-Id: upstream-abc

{invalid-json
```

Expected outcome: the adapter reports **HTTP `503`** and retains the request ID; the failure to parse error JSON can be recorded as secondary diagnostic context. If code parses the body **before checking status**, `JsonProcessingException` can obscure the `503` cause.

Conversely:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{invalid-json
```

Expected outcome: **decode error**, without fabricating a client-generated `500` status. If your system must return a status to its own callers, your internal API's status is a separate application-layer decision; never log it as the status received from downstream.

### 13.3. Simulating "succeeded on server, failed on client"

Test a `POST` with an idempotency key:

1. Server persists `paymentId`, then intentionally delays the response past the client timeout.
2. Client times out, classifies as `UNKNOWN`, and saves `idempotencyKey`.
3. Client **does not send a new transaction with a different key**.
4. Client calls the status-lookup API or retries per contract with **the same key**.
5. Assert the server created only **one** payment and the system updates to the correct final state.

This test verifies a business property more valuable than "retrying succeeds": the system remains safe when the client does not know how far the previous request progressed.

## 14. Synthesis scenario: OrderService depending on three APIs

An order flow requires:

- `Inventory API`: `GET /stock?sku=...`.
- `Pricing API`: `GET /prices/{sku}`.
- `Payment API`: `POST /payments`.

Suppose the following outcomes occur:

| Actual outcome | Accurate classification | Recommended handling |
|---|---|---|
| Inventory returns `404` | HTTP response with status; possibly nonexistent product | Verify contract, report product not found |
| Pricing hits `java.net.UnknownHostException` | Network/DNS | Report dependency unavailable; never substitute price `0` |
| Inventory waits past deadline | Timeout | If GET is safe and budget remains, bounded retry; otherwise report uncertain/unavailable |
| Pricing returns `200` with `{"price":"N/A"}` | Decode/schema mismatch | Never coerce to `0`; raise data contract alert |
| Payment returns `409` with "duplicate-idempotency-key" | HTTP response; API-defined business situation | Reconcile prior transaction per contract |
| Payment times out after upload | Timeout; side-effect status unknown | Keep order pending, reconcile via idempotency key |

An adapter can be structured as a pipeline:

```text
HTTP transport / client library
             ↓
Separate HTTP status vs network vs timeout vs decode
             ↓
Normalize error with downstream + operation + evidence
             ↓
Apply bounded retry / bulkhead / deadline
             ↓
Business layer:
  - NotFound => appropriate message
  - Unavailable => report temporarily unable to process
  - Contract error => integration alert, reject bad data
  - Payment UNKNOWN => reconcile, prevent duplicate charge
             ↓
Safe logs / metrics / traces for monitoring and recovery
```

There is no single `catch` recipe valid for every endpoint. Given the same timeout, a lookup `GET` and a charging `POST` demand different handling because **side effects and certainty about the outcome differ**.

## 15. Self-check questions

1. Why is `504 Gateway Timeout` an HTTP error, whereas `HttpTimeoutException` is a client-side timeout?
2. Why does HTTP `200` not guarantee valid JSON data or business success?
3. When JDK `send()` receives `503`, does it throw an HTTP-status exception by default?
4. Why must `HttpConnectTimeoutException` be caught before `HttpTimeoutException` in Java?
5. In Spring `RestClient`, what is the difference between `RestClientResponseException` and `ResourceAccessException`?
6. In `WebClient`, how do you distinguish `WebClientResponseException`, `WebClientRequestException`, and `DecodingException`?
7. Why should you avoid wrapping both `http.send()` and the JSON parser in a single `catch (IOException)` block if you want accurate error classification?
8. If the server returns `503` with a syntactically invalid JSON body, which error should remain the primary cause?
9. When is `404` a normal business outcome, and when is it an endpoint configuration error?
10. What does a `POST` timeout after sending the request prove about whether payment was executed?
11. Why do per-call HTTP timeouts not replace an overall business deadline?
12. What formats can `Retry-After` take, and why must you never wait unboundedly based on that header?
13. When no HTTP response exists, how should the `http.status_code` metric be handled?
14. Which tests require HTTP mocks, and which must exercise real TLS/transport/networks?
15. How do you prove a system does not charge twice when the first response is lost?

**Key takeaway:** **HTTP errors** carry response and status evidence; **connection errors** involve establishing/maintaining transport; **timeouts** state that the wait budget expired, not that the transaction failed; **decoding errors** state that received data cannot be used per contract. Reliable HTTP client design preserves these distinctions from Java/Spring libraries through domain errors, metrics, retries, and reconciliation workflows. Only with accurate classification can applications avoid dangerous mistakes like retrying duplicate charges, turning data errors into "out of stock," or hiding `503` behind a JSON parsing exception.
