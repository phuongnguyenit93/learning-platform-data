# ErrorDecoder and Mapping Errors from Target Services

An application calls an order service via **Spring Cloud OpenFeign**. When the partner returns `404 Not Found`, the application wants to know the order does not exist; when it returns `409 Conflict`, it must recognize a business conflict; when it returns `429` or `503`, it must preserve the HTTP code and `Retry-After` metadata to throttle load. Yet a gateway may return an HTML page instead of JSON errors, or close the connection before delivering a complete response. Catching everything with `catch (Exception)` and turning it into "not found" both masks outages and risks wrongly retrying an already-processed transaction.

**`feign.codec.ErrorDecoder`** converts **HTTP error responses** into exceptions that adapters and business layers understand. Designing it properly requires scoping `ErrorDecoder` accurately, reading error bodies safely, preserving HTTP statuses, separating partner error codes from transport failures, and never confusing **retryability** with **permission to replay a business operation**.

This lesson belongs to the **Spring Cloud OpenFeign** chapter of module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`. The concepts support designing reliable HTTP clients from URIs, headers, methods, and responses to authentication, timeouts, retries, connection management, observability, and abnormal network testing. Examples use **Java 17, Spring Boot 3.x, Spring Cloud OpenFeign 4.x, and Jackson** as an illustrative context; when implementing, verify your actual Spring Cloud release train, Feign core, and HTTP transport versions.

## 1. Where Does ErrorDecoder Sit in the Response Pipeline?

`@FeignClient` declares a Java client, and Spring Cloud OpenFeign builds a proxy to execute HTTP calls. When an HTTP response arrives, Feign routes it according to status code and decoder configuration:

```mermaid
flowchart TD
    A["Application calls @FeignClient method"] --> B["Feign proxy, encoder, HTTP transport"]
    B --> C{"HTTP response received?"}
    C -->|No| T["I/O, TLS, DNS, timeout failure<br/>no status from server"]
    C -->|Yes| D{"Status in success branch?"}
    D -->|Yes, typically 2xx| E["Decoder converts response body to DTO"]
    E --> F["DTO or decode/schema failure"]
    D -->|No| G{"Special status/config,<br/>e.g. 404 allowed to decode?"}
    G -->|Yes| E
    G -->|No| H["ErrorDecoder.decode(methodKey, response)"]
    H --> I["Exception carrying status,<br/>error kind, safe metadata"]
    I --> J["Adapter / service decides business handling & retry"]
    T --> J
    F --> J
```

**Distinguishing three failure paths:**

| Situation | Does ErrorDecoder Handle It? | Focus |
|---|---|---|
| Receiving `404`, `409`, `429`, `503` as an HTTP response | **Usually yes**, barring special configurations/paths | Preserve HTTP status and map error |
| DNS failure, TLS handshake error, connect/read timeout before complete response | **Do not expect ErrorDecoder** | Transport/Feign exception; may have no HTTP status |
| `200` with malformed JSON, empty body, or DTO schema mismatch | **Not ErrorDecoder's default job** | Success response decoder, validation, and data errors |
| `204 No Content` per contract | Not an HTTP error | Do not try to deserialize a required object |
| `404` with `dismiss404` enabled | May enter the normal decode branch | Verify exact config and contract |
| Error body is HTML or broken JSON with valid `503` status | `ErrorDecoder` runs when Feign classifies it as an error response | Preserve `503`; body is secondary diagnostic info |

Depending on Feign version, redirect handling, intermediate statuses, and 404 policies may differ. **Never assume every non-200 response goes through `ErrorDecoder`**, and never design `ErrorDecoder` to fix JSON decoding failures on the `2xx` branch.

## 2. Contract of `feign.codec.ErrorDecoder`

Core interface:

```java
package feign.codec;

import feign.Response;

public interface ErrorDecoder {
    Exception decode(String methodKey, Response response);
}
```

This shows the API signature; library source may include JavaDoc and nested classes. Two parameters:

- **`methodKey`:** identifies the Feign method, typically formatted like `PartnerOrderClient#findById(String)`. It is not a full HTTP route and should not be used as an unbounded metric label.
- **`Response`:** holds status, reason (if present), headers, request metadata, and response body. The error body may be **absent**, very large, single-read only, or fail while reading.

The method returns an `Exception`; Feign throws this exception to report the failed call. When the returned exception carries clear status and error-kind fields, the service layer can distinguish invalid inputs, auth issues, business conflicts, and transient downstream outages.

**Avoid doing this:**

```java
@Override
public Exception decode(String methodKey, Response response) {
    return new RuntimeException("Remote service failed");
}
```

That pattern discards `response.status()`, `Retry-After`, business error codes, and body-read failure causes. If callers can only catch a generic `RuntimeException`, retry, logging, and error handling become guesswork.

## 3. Designing the Error Map Before Writing Code

A reliable integration should maintain an internal error model independent of partner error phrasing:

| HTTP Status / Situation | Suggested Internal Error Kind | Caller Action |
|---|---|---|
| `400 Bad Request` | `REMOTE_BAD_REQUEST` | Fix request payload or mapping |
| `401 Unauthorized` | `REMOTE_AUTHENTICATION` | Check/refresh token per contract; guard against infinite loops |
| `403 Forbidden` | `REMOTE_FORBIDDEN` | Verify permissions and credential scope |
| `404 Not Found` on a **resource lookup endpoint** | `ORDER_NOT_FOUND` | Return not-found if explicitly defined by contract |
| `404` from wrong route/gateway or endpoint lacking not-found semantics | `REMOTE_HTTP_ERROR` | Investigate version/URI/route; do not pretend "order absent" |
| `409 Conflict` | `REMOTE_CONFLICT` | Resolve conflict or state transition |
| `412 Precondition Failed` | `REMOTE_PRECONDITION_FAILED` | Re-read ETag/state; never strip preconditions and retry |
| `422 Unprocessable Content` | `REMOTE_VALIDATION` | Normalize input/business validation errors |
| `429 Too Many Requests` | `REMOTE_RATE_LIMITED` | Respect quota and `Retry-After` within retry budget |
| `502`/`503`/`504` | `REMOTE_UPSTREAM_FAILURE` | Consider bounded retry depending on method/idempotency |
| Other undocumented statuses | `REMOTE_HTTP_ERROR` | Preserve status; investigate API changes |
| `2xx` response with invalid JSON/schema | `INVALID_REMOTE_RESPONSE` | Classify as decoder/validation error, not an HTTP error status |
| Socket/DNS/TLS/timeout without complete response | `TRANSPORT_FAILURE` | Do not fabricate status; check whether request reached server |

This is an **illustrative policy table**, not a Spring or Feign default. For instance, `404` means "order does not exist" only when `GET /orders/{id}` specifies that; on another API, `404` might indicate a missing route, insufficient visibility, or routing failure.

### HTTP Status and Body Error Codes Are Separate Signals

A response might carry:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
X-Correlation-Id: p-83f

{
  "type": "https://api.partner.example/problems/order-state",
  "title": "Order cannot be cancelled",
  "status": 409,
  "detail": "Order has already shipped",
  "instance": "/v1/orders/42",
  "code": "ORDER_ALREADY_SHIPPED"
}
```

In this case:

1. **Actual HTTP status = `409`**: keep this as the most reliable protocol fact.
2. `Content-Type: application/problem+json`: Problem Details error format (RFC 9457).
3. `type` or extension `code`: useful for business classification **only if the partner publishes them as stable identifiers**.
4. `detail`/`title`: diagnostic text that can change across languages, versions, or expose sensitive data; **never match free-form prose to decide retries**.
5. `status` inside the JSON is just a document field; if it differs from the actual HTTP code, **never overwrite the HTTP status with the body value**.

Some APIs do not use Problem Details and return custom schemas like `{"errorCode":"ORDER_LOCKED","message":"..."}`. `ErrorDecoder` should parse **only schemas confirmed by contract**; never share a single error parser blindly across every partner.

## 4. Example Spring Cloud OpenFeign Client Following a Contract

Suppose the partner exposes these endpoints:

| Endpoint | Success Result | Published Errors |
|---|---|---|
| `GET /v1/orders/{id}` | `200` + order JSON | `404` not found, `429` quota, `503` transient |
| `POST /v1/orders` | `201` + JSON and `Location` | `400`/`422` invalid input, `409` conflict, `429`/`503` |
| `PUT /v1/orders/{id}` | `200` or `204` | `412` when ETag is stale |

Client declaration:

```java
import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;

@FeignClient(
    name = "partnerOrders",
    url = "${integration.partner-orders.base-url}",
    configuration = PartnerOrderFeignConfiguration.class)
public interface PartnerOrderClient {

    @GetMapping(
        value = "/v1/orders/{id}",
        produces = MediaType.APPLICATION_JSON_VALUE)
    OrderDto findById(@PathVariable("id") String id);

    @PostMapping(
        value = "/v1/orders",
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<OrderDto> create(
        @RequestHeader("Idempotency-Key") String key,
        @RequestBody CreateOrderRequest request);
}
```

`OrderDto` and `CreateOrderRequest` are application-defined DTOs. In a Spring Boot application, enable Feign client scanning (e.g., `@EnableFeignClients` in an appropriate configuration) with a Spring Cloud OpenFeign version compatible with your Boot release.

`configuration = PartnerOrderFeignConfiguration.class` scopes the `ErrorDecoder` policy to **this partner**. If this dedicated configuration class accidentally falls under global component scanning and registers global beans, the decoder could affect other Feign clients. Organize packages and configurations to preserve the intended bean scope.

## 5. Defining a Structured Internal Exception

Here is a minimal model that services can catch and classify:

```java
public final class PartnerRemoteException extends RuntimeException {
    public enum Kind {
        ORDER_NOT_FOUND,
        BAD_REQUEST,
        AUTHENTICATION,
        FORBIDDEN,
        CONFLICT,
        PRECONDITION_FAILED,
        VALIDATION,
        RATE_LIMITED,
        UPSTREAM_UNAVAILABLE,
        OTHER_HTTP_ERROR
    }

    private final int httpStatus;
    private final Kind kind;
    private final String remoteCode;
    private final String retryAfter;
    private final String diagnostic;

    public PartnerRemoteException(
            int httpStatus, Kind kind, String remoteCode,
            String retryAfter, String diagnostic, Throwable cause) {
        super("Partner HTTP " + httpStatus + " (" + kind + ")", cause);
        this.httpStatus = httpStatus;
        this.kind = kind;
        this.remoteCode = remoteCode;
        this.retryAfter = retryAfter;
        this.diagnostic = diagnostic;
    }

    public int httpStatus() { return httpStatus; }
    public Kind kind() { return kind; }
    public String remoteCode() { return remoteCode; }
    public String retryAfter() { return retryAfter; }
    public String diagnostic() { return diagnostic; }
}
```

Benefits:

- `httpStatus` comes from the **response status line**, not a JSON `status` field.
- `kind` is an adapter-controlled enum unaffected by arbitrary error prose.
- `remoteCode` stores only syntactically validated identifiers (and allowlisted per contract when needed).
- `retryAfter` keeps the raw header for the policy layer to parse and validate; never blindly assume it is a valid delay.
- `diagnostic` is a bounded code like `missing_error_body` or `malformed_error_json`, **never** raw payload text.
- `cause` preserves any exception encountered while reading the body without losing the status.

Not every application must use `RuntimeException`; a custom hierarchy or `Result<T>` model works equally well. The key is keeping business logic from matching strings like `"Order has already shipped"`.

## 6. Implementing a Bounded-Read ErrorDecoder

A partner's error body is **untrusted data**. It may be megabytes long, empty, gateway-generated HTML, malformed JSON, or cut off mid-stream.

The example below:

1. Extracts status and `Retry-After` from the HTTP response.
2. Reads at most **16 KiB + 1 byte** to detect oversized bodies without unbounded buffering.
3. Attempts JSON parsing only when the media type is allowlisted by contract.
4. Extracts only short identifier error codes without copying raw `detail` into the exception.
5. Returns `PartnerRemoteException` for **every HTTP error response** reaching the decoder.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import feign.Response;
import feign.codec.ErrorDecoder;
import java.io.IOException;
import java.io.InputStream;
import java.util.Arrays;
import java.util.Collection;
import java.util.Locale;
import java.util.Map;

public final class PartnerOrderErrorDecoder implements ErrorDecoder {
    private static final int MAX_ERROR_BYTES = 16 * 1024;
    private final ObjectMapper mapper;

    public PartnerOrderErrorDecoder(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    @Override
    public Exception decode(String methodKey, Response response) {
        int status = response.status();
        String retryAfter = firstHeader(response, "Retry-After");
        PartnerRemoteException.Kind kind = classify(status, methodKey);
        byte[] bytes = new byte[0];

        if (response.body() != null) {
            try (InputStream stream = response.body().asInputStream()) {
                bytes = stream.readNBytes(MAX_ERROR_BYTES + 1);
            } catch (IOException readFailure) {
                return new PartnerRemoteException(
                    status, kind, null, retryAfter,
                    "error_body_read_failed", readFailure);
            }
        }

        boolean tooLarge = bytes.length > MAX_ERROR_BYTES;
        if (tooLarge) {
            // Do not parse entire body; stream is already closed by try-with-resources.
            bytes = Arrays.copyOf(bytes, MAX_ERROR_BYTES);
        }

        String diagnostic = tooLarge
            ? "error_body_too_large"
            : bytes.length == 0 ? "empty_error_body" : "none";
        String remoteCode = null;

        String mediaType = firstHeader(response, "Content-Type");
        if (!tooLarge && bytes.length > 0 && isAllowedJson(mediaType)) {
            try {
                JsonNode root = mapper.readTree(bytes);
                if (root != null && root.isObject()) {
                    JsonNode code = root.get("code");
                    if (code == null) {
                        code = root.get("errorCode");
                    }
                    if (code != null && code.isTextual()) {
                        String value = code.asText();
                        if (value.matches("[A-Za-z0-9._-]{1,64}")) {
                            remoteCode = value;
                        }
                    }
                }
            } catch (IOException malformed) {
                diagnostic = "malformed_error_json";
            }
        } else if (bytes.length > 0 && !tooLarge) {
            diagnostic = "unexpected_error_media_type";
        }

        return new PartnerRemoteException(
            status, kind, remoteCode, retryAfter, diagnostic, null);
    }

    private static PartnerRemoteException.Kind classify(
            int status, String methodKey) {
        // Map 404 -> ORDER_NOT_FOUND only for the contract-defined lookup endpoint,
        // not blindly for every 404.
        if (status == 404
                && methodKey.contains("PartnerOrderClient#findById(")) {
            return PartnerRemoteException.Kind.ORDER_NOT_FOUND;
        }
        switch (status) {
            case 400: return PartnerRemoteException.Kind.BAD_REQUEST;
            case 401: return PartnerRemoteException.Kind.AUTHENTICATION;
            case 403: return PartnerRemoteException.Kind.FORBIDDEN;
            case 409: return PartnerRemoteException.Kind.CONFLICT;
            case 412: return PartnerRemoteException.Kind.PRECONDITION_FAILED;
            case 422: return PartnerRemoteException.Kind.VALIDATION;
            case 429: return PartnerRemoteException.Kind.RATE_LIMITED;
            case 502:
            case 503:
            case 504: return PartnerRemoteException.Kind.UPSTREAM_UNAVAILABLE;
            default: return PartnerRemoteException.Kind.OTHER_HTTP_ERROR;
        }
    }

    private static boolean isAllowedJson(String header) {
        if (header == null) {
            return false;
        }
        String type = header.split(";", 2)[0]
            .trim().toLowerCase(Locale.ROOT);
        return type.equals("application/json")
            || type.equals("application/problem+json")
            || type.equals("application/vnd.partner.error+json");
    }

    private static String firstHeader(Response response, String name) {
        for (Map.Entry<String, Collection<String>> entry
                : response.headers().entrySet()) {
            if (entry.getKey().equalsIgnoreCase(name)) {
                Collection<String> values = entry.getValue();
                if (values != null && !values.isEmpty()) {
                    return values.iterator().next();
                }
            }
        }
        return null;
    }
}
```

### Design Decisions and Limitations of the Example

- The code uses Java 11+'s `InputStream.readNBytes(...)`, compatible with Java 17. Reading `MAX_ERROR_BYTES + 1` distinguishes a body truncated by the **application cap** from a smaller complete body; it does not prove the original body was valid.
- The stream closes via `try-with-resources`. Stopping early on an oversized response may prevent connection reuse depending on transport; that is a **reasonable tradeoff to protect memory**, which should be measured in practice.
- When `Content-Type` is `text/html` or missing, the decoder **does not sniff JSON from bytes**. `409` remains `409` even if a gateway sends HTML.
- The example accepts only the listed media types; if a partner uses another `+json` subtype, add it explicitly after verifying the contract rather than accepting all media types unconditionally.
- `"code"`/`"errorCode"` are assumed partner extensions. **Standard Problem Details does not require `code`**; when absent, leave `remoteCode` `null` and rely on status/`type` if confirmed stable by contract.
- Do not use `detail`/`message` as classification keys or store raw bodies in exceptions. If business logic needs per-field validation errors, build a dedicated parser/DTO with allowlists, redaction, depth/size bounds, and fuzz/malformed-input tests.
- Reading part of the body and closing means **you cannot pass the consumed `Response` to another decoder** without reconstructing the body. The example intentionally returns its own exception rather than delegating after reading.
- `methodKey.contains(...)` is an illustrative way to scope endpoint mapping; in larger systems, maintain a tested mapping table or separate decoders per client to avoid brittle coupling to method-key formatting.

Never share a single `ErrorDecoder` across all APIs if their error codes and semantics differ. In payment, identity, or healthcare integrations, misclassifying `404`, `409`, or `429` carries major business risk.

## 7. Registering the Decoder for the Right Feign Client

Spring Cloud OpenFeign allows providing an `ErrorDecoder` bean inside a `@FeignClient`'s dedicated configuration:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import feign.codec.ErrorDecoder;
import org.springframework.context.annotation.Bean;

public class PartnerOrderFeignConfiguration {
    @Bean
    public ErrorDecoder partnerOrderErrorDecoder(ObjectMapper mapper) {
        return new PartnerOrderErrorDecoder(mapper);
    }
}
```

With `@FeignClient(..., configuration = PartnerOrderFeignConfiguration.class)`, the decoder applies inside that client's configuration context. The class does not require `@Configuration` when referenced via `configuration`, though you should verify Spring initialization/registration behavior in your exact version.

### Avoiding Unintended Global Configuration

An Orders Feign client may treat `404` as "order does not exist," whereas a Billing client treats `404` as "wrong endpoint." If Orders' configuration class is component-scanned as a global bean, its error policy may leak to other clients.

Principles:

1. Keep client-specific Feign configs **outside global component-scan scope**, or explicitly manage imports/overrides.
2. Never reuse one partner's decoder bean across all clients merely to reduce class count.
3. When multiple configurations define `ErrorDecoder`, verify **which configuration actually takes effect** in the Feign context.
4. Never replace the default exception decoder with logic returning `null` or an exception lacking the HTTP status.

### Timeouts and Logging Are Separate Responsibilities

A Spring Cloud OpenFeign configuration typically includes properties scoped by **client name**:

```yaml
integration:
  partner-orders:
    base-url: https://api.partner.example

spring:
  cloud:
    openfeign:
      client:
        config:
          partnerOrders:
            connectTimeout: 2000
            readTimeout: 5000
            loggerLevel: basic
```

Timeout values are in **milliseconds** in typical Spring Cloud OpenFeign examples; verify against your version. `loggerLevel: basic` helps observe request method/URL/status/duration, though URIs may contain sensitive queries. Never enable `FULL` logging unconditionally in production, as it can record headers, bodies, and credentials.

**Timeout configuration is not a retry policy.** A timeout can occur after the server has already processed a `POST`; `ErrorDecoder` may not even be invoked if no HTTP response was received.

## 8. Default ErrorDecoder, FeignException, and Retries

Without a custom `ErrorDecoder`, Feign provides `ErrorDecoder.Default`. For HTTP error responses, the default typically builds a `FeignException` or a retryable exception under conditions such as `Retry-After`. Exact class names, body-reading behavior, and details depend on the Feign version.

`FeignException` can expose the HTTP code via `status()`, request metadata, and response info depending on version, so a custom decoder is not always required just to read the HTTP status. However, when mapping domain error codes and enforcing a consistent error schema, a structured decoder makes adapters far easier to test.

### 8.1. ErrorDecoder Is Not Retryer

| Component | Responsibility |
|---|---|
| `ErrorDecoder` | Turns an HTTP error response into an exception |
| Feign `Retryer` | Executes retry attempts on `RetryableException` per policy |
| HTTP client/transport | May perform internal connection recovery or retries per config |
| Resilience4j / Spring Retry / service wrapper | Adds circuit breakers, retries, rate limiters, backoff |
| Business layer | Decides whether an operation is safe to replay and requires idempotency/reconciliation |

**Spring Cloud OpenFeign provides `Retryer.NEVER_RETRY` by default**, unlike plain Feign core's retry defaults in several cases. Consequently, whenever a custom `ErrorDecoder` returns `RetryableException` or a retry policy is added, test the actual behavior under your project's beans and properties; never assume Feign always retries `503` or never retries `IOException`.

Example explicitly disabling retries at the Feign layer:

```java
import feign.Retryer;
import org.springframework.context.annotation.Bean;

public class NoFeignRetryConfiguration {
    @Bean
    Retryer feignRetryer() {
        return Retryer.NEVER_RETRY;
    }
}
```

This class illustrates a configuration usable **in an appropriate Feign context**; you do not need to create a separate class if `PartnerOrderFeignConfiguration` already exists. If the project retries at the service layer, ensure Feign/core/transport do not silently stack extra attempts underneath.

### 8.2. `Retry-After` Is Not a Mandate to Retry Every Request

`Retry-After` may appear as:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 5
```

or:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: Wed, 21 Oct 2037 07:28:00 GMT
```

The first format is **delay seconds** (delta-seconds); the second is an **HTTP-date**. A policy-layer parser should:

- Accept both formats if permitted by contract; handle missing or malformed headers.
- Reject negative, infinite, or excessively large waits; enforce a ceiling bounded by deadline.
- Account for client/server clock skew when parsing HTTP-dates.
- Retry only if method, body, and business semantics allow; **`Retry-After` does not magically make a payment `POST` idempotent**.
- Coordinate with rate limits, circuit breakers, and jittered backoff to avoid thundering herds.

The example decoder preserves the raw header value and **never sleeps or retries inside `decode`**. That is intentional: `ErrorDecoder` only classifies the response, leaving the context-aware caller to decide whether to resend.

### 8.3. Safe Retries by Request Type

| Request | Failure | Retry Guidance |
|---|---|---|
| Read-only GET | `503`, reset, timeout | Bounded retry while deadline and quota remain |
| HEAD | `429` | Honor `Retry-After` and budget |
| PUT same resource, same representation | Disconnect after send | Usually HTTP-idempotent, but check `If-Match` and lost updates |
| DELETE | `404` on subsequent attempt | Resource may already be deleted; handle per contract, not as outage |
| Increment/append PATCH | Timeout after server received request | Do not retry blindly if transformation is non-idempotent |
| Order/payment POST | Timeout/reset after send | **Server state unknown**; requires idempotency key/reconciliation |
| Single-read stream request body | Any retry with body | Do not replay unless bytes can be regenerated identically |

**When a response is lost after the server commits, `ErrorDecoder` cannot help** because the client may never receive an HTTP error response to decode.

## 9. Body Error Codes: Controlled Parsing Without Losing Status

Practical scenarios:

| Partner Response | What Decoder Should Do |
|---|---|
| `409` + `application/problem+json`, valid `code` extension | Keep `409`, map `CONFLICT`, extract validated code |
| `409` + valid JSON missing `code` field | Keep `409`, `remoteCode=null`; do not treat as broken JSON |
| `503` + `text/html` from gateway | Keep `503`, `UPSTREAM_UNAVAILABLE`, diagnostic `unexpected_error_media_type` |
| `429` + empty body with `Retry-After` | Keep `429`, raw header, diagnostic `empty_error_body` |
| `422` + truncated JSON despite complete HTTP response | Keep `422`, diagnostic `malformed_error_json` |
| `502` + multi-MB error body | Do not buffer unboundedly; cap bytes and flag too large |
| `401` + body containing credentials/secrets | Never log raw body; return safe exception |
| No HTTP status due to TLS/timeout | **Does not enter this HTTP table**; handle as transport failure |

### Caution with Problem Details `type`, `detail`, and Schema

In RFC 9457, `type` identifies the problem type, `title` is a short summary, `detail` is an explanation, and `instance` identifies a specific occurrence. Never assume every server provides `code`. If a partner uses `type` as a stable identifier, maintain an allowlist or mapping table of published URI types; never fetch arbitrary `type` URIs **over the network**.

The HTTP status is the primary signal for orchestration decisions. If the body says `{"status":200}` while the actual HTTP status is `503`, keep `503`. You can emit a `problem_status_mismatch` alert metric without logging the raw body.

### Error Bodies May Be Single-Use Streams

Some `feign.Response.Body` implementations are not repeatable. Once `asInputStream()` has been read or closed, **you cannot assume it can be re-read** to construct another exception, log, or run another parser. Therefore:

- Read **at most once** using one chosen strategy.
- If delegating to `ErrorDecoder.Default` after reading, build a new `Response` containing a buffered snapshot, e.g. `response.toBuilder().body(bytes).build()` when supported by your API/version.
- If the body is oversized or streaming, do not try to "cache everything for compatibility"; resource-protection caps come first.
- Never read the body in an interceptor just for logging and expect `ErrorDecoder` to read it again unless the transport buffers safely.

A well-designed `ErrorDecoder` **does not need to retain raw error text** to classify failures; status, allowlisted headers, and contract identifiers are usually enough.

## 10. Handling Exceptions in Adapters and Services

Callers should not depend on exception message prose:

```java
import org.springframework.stereotype.Service;

@Service
public class OrderLookupService {
    private final PartnerOrderClient client;

    public OrderLookupService(PartnerOrderClient client) {
        this.client = client;
    }

    public OrderDto getRequiredOrder(String id) {
        try {
            OrderDto order = client.findById(id);
            if (order == null) {
                throw new IllegalStateException(
                    "Partner returned success without order body");
            }
            return order;
        } catch (PartnerRemoteException ex) {
            switch (ex.kind()) {
                case ORDER_NOT_FOUND:
                    throw new OrderNotFoundException(id);
                case RATE_LIMITED:
                    throw new PartnerQuotaException(ex.retryAfter(), ex);
                case UPSTREAM_UNAVAILABLE:
                    throw new PartnerUnavailableException(ex);
                default:
                    throw new PartnerIntegrationException(
                        ex.httpStatus(), ex);
            }
        }
    }
}
```

`OrderNotFoundException`, `PartnerQuotaException`, `PartnerUnavailableException`, and `PartnerIntegrationException` are application exceptions to define per project architecture. The code switches on an enum rather than comparing partner strings.

**Do not place a retry loop inside `catch` merely upon seeing `UPSTREAM_UNAVAILABLE`.** The service layer must account for total deadline, backoff, idempotency, rate-limit policy, and whether an earlier attempt already requires reconciliation. Retrying a lookup GET may be reasonable; retrying a payment POST may not.

### What Errors May Be Surfaced to End Users?

Exceptions from partners are data from **outside the trust boundary**. When returning errors from your own API to users:

1. Use stable internal business codes (`ORDER_NOT_FOUND`, `PARTNER_UNAVAILABLE`).
2. Never expose internal domains, request URLs with sensitive queries, tokens, or raw partner `detail` strings.
3. Preserve the correlation ID for investigation.
4. Mapping HTTP statuses on **your application's API** is an independent decision; do not blindly echo every partner status code.

For example, if a partner returns `503`, your API may return a normalized temporary-error response rather than exposing raw gateway HTML to the user.

## 11. Unit-Testing ErrorDecoder Directly

Unit tests can construct a synthetic `feign.Response`, invoke `decode(...)` directly, and assert the exception. Advantages: fast, network-free, and verifies exact bounded body parsing.

### 11.1. Cases to Verify

| Test Input | Important Assertion |
|---|---|
| `404` for `PartnerOrderClient#findById(...)` | `ORDER_NOT_FOUND` and `httpStatus=404` |
| `404` for `create(...)` | `OTHER_HTTP_ERROR`; does not misclassify as missing order |
| `409` + JSON `{"code":"ORDER_LOCKED"}` | `CONFLICT`, code preserved |
| `409` + Problem Details missing `code` | `CONFLICT`, `remoteCode=null` |
| `422` + malformed JSON | `VALIDATION`, diagnostic `malformed_error_json` |
| `429` + `Retry-After: 7` | `RATE_LIMITED`, raw header equals `7` |
| `503` + HTML | `UPSTREAM_UNAVAILABLE`, diagnostic `unexpected_error_media_type` |
| `503` + empty body | Preserves `503`, `empty_error_body` |
| `502` + body over 16 KiB | Bounded read, `error_body_too_large` |
| Lowercase `content-type` header | Still recognized as JSON via case-insensitive match |
| Single-read body | Not parsed twice or logged raw |
| JSON with overly long/invalid-char code | `remoteCode=null`; untrusted strings kept out of metrics |
| Body stream throws `IOException` | Exception preserves status and cause without losing root failure |

### 11.2. JUnit 5 Example Testing 409 and Malformed JSON

The example below uses `feign.Response.builder()` to create responses with repeatable bodies **in tests**. In production, bodies may be single-read streams.

```java
import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.ObjectMapper;
import feign.Response;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import org.junit.jupiter.api.Test;

class PartnerOrderErrorDecoderTest {
    private final PartnerOrderErrorDecoder decoder =
        new PartnerOrderErrorDecoder(new ObjectMapper());

    @Test
    void mapsConflictAndRemoteCode() {
        Response response = Response.builder()
            .status(409)
            .reason("Conflict")
            .headers(Map.of(
                "Content-Type", java.util.List.of("application/json")))
            .body("{\"code\":\"ORDER_LOCKED\"}",
                StandardCharsets.UTF_8)
            .build();

        Exception decoded = decoder.decode(
            "PartnerOrderClient#create(String,CreateOrderRequest)",
            response);

        assertInstanceOf(PartnerRemoteException.class, decoded);
        PartnerRemoteException error = (PartnerRemoteException) decoded;
        assertEquals(409, error.httpStatus());
        assertEquals(
            PartnerRemoteException.Kind.CONFLICT, error.kind());
        assertEquals("ORDER_LOCKED", error.remoteCode());
    }

    @Test
    void keepsHttpStatusWhenErrorJsonIsMalformed() {
        Response response = Response.builder()
            .status(503)
            .reason("Service Unavailable")
            .headers(Map.of(
                "Content-Type", java.util.List.of("application/json"),
                "Retry-After", java.util.List.of("5")))
            .body("{\"code\":", StandardCharsets.UTF_8)
            .build();

        PartnerRemoteException error = (PartnerRemoteException)
            decoder.decode("PartnerOrderClient#findById(String)", response);

        assertEquals(503, error.httpStatus());
        assertEquals(
            PartnerRemoteException.Kind.UPSTREAM_UNAVAILABLE,
            error.kind());
        assertEquals("malformed_error_json", error.diagnostic());
        assertEquals("5", error.retryAfter());
    }
}
```

If your specific Feign version requires a `Request` on `Response.builder()` when an internal helper/decoder reads request metadata, add a safe request fixture. The test above reads only response status/headers/body, so it does not depend on `Request`.

## 12. Integration Testing the Feign Proxy with a Real HTTP Stub

Unit-testing the decoder does not prove it **is wired to the right client**. Include at least one test driving the real `@FeignClient` against a loopback HTTP stub to verify Spring Cloud wiring, request routing, exceptions, and retry behavior.

The integration test below uses `MockWebServer` and a minimal Spring Boot test configuration. `@DynamicPropertySource` supplies the URL to the Feign client at context startup; the server starts before properties are evaluated.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.io.IOException;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.cloud.openfeign.EnableFeignClients;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

@SpringBootTest(classes = PartnerOrderFeignIntegrationTest.TestApp.class)
class PartnerOrderFeignIntegrationTest {
    private static final MockWebServer server = new MockWebServer();

    static {
        try {
            server.start();
        } catch (IOException ex) {
            throw new ExceptionInInitializerError(ex);
        }
    }

    @SpringBootConfiguration
    @EnableAutoConfiguration
    @EnableFeignClients(clients = PartnerOrderClient.class)
    static class TestApp {}

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add(
            "integration.partner-orders.base-url",
            () -> server.url("/").toString());
    }

    @org.springframework.beans.factory.annotation.Autowired
    PartnerOrderClient client;

    @AfterAll
    static void stop() throws IOException {
        server.shutdown();
    }

    @Test
    void mapsNotFoundFromTheActualFeignClient() throws Exception {
        server.enqueue(new MockResponse()
            .setResponseCode(404)
            .addHeader("Content-Type", "application/problem+json")
            .setBody("{\"title\":\"Not Found\",\"status\":404}"));

        PartnerRemoteException error = assertThrows(
            PartnerRemoteException.class,
            () -> client.findById("missing-42"));

        assertEquals(404, error.httpStatus());
        assertEquals(
            PartnerRemoteException.Kind.ORDER_NOT_FOUND,
            error.kind());

        RecordedRequest request = server.takeRequest(
            3, TimeUnit.SECONDS);
        assertNotNull(request);
        assertEquals("GET", request.getMethod());
        assertEquals("/v1/orders/missing-42",
            request.getRequestUrl().encodedPath());
    }
}
```

The example assumes `PartnerOrderFeignConfiguration` declares the decoder as shown in Section 7 and that Feign/Spring Boot/Jackson dependencies are compatible. In a real test suite, give test cases isolated servers or reset fixtures and avoid parallel execution on a shared queue; never assume total request count is one if tests share a server.

**Do not confuse** `MockWebServer` with mocking the Java interface: invoking `client.findById(...)` through the real Feign proxy verifies `ErrorDecoder` wiring. Other transport tests (TLS/mTLS, proxies, HTTP client implementation, connect/read timeouts) require an HTTPS stub or corresponding staging setup and cannot be replaced by mocks that merely throw exceptions.

### Abnormal Network Test Matrix

| HTTP Stub / Network Condition | Expected Outcome |
|---|---|
| `GET 404` with Problem Details | Feign proxy throws `ORDER_NOT_FOUND`, preserving status |
| `POST 409` with JSON code | Parses code, preserves `CONFLICT`, prevents error body from leaking to success DTO |
| `GET 429` with `Retry-After` | Exception retains header; separate retry policy is bounded |
| `GET 503` HTML body | Keeps `503`, format diagnostic; does not depend on JSON |
| `GET 503` empty body | Still preserves HTTP status for classification |
| `GET 200` with malformed JSON | **Do not** expect `ErrorDecoder`; test success decoder/schema |
| Server sends headers then drops body | Classified as read/transport failure; does not construct partial DTO |
| DNS/connect/TLS failure | Does not fabricate `httpStatus=503`; transport exception |
| Timeout after server processes POST | No retry without idempotency/reconciliation |
| `PUT If-Match` returns `412` | Never strips precondition to retry |
| Oversized/malformed error body | No heap exhaustion; bounded diagnostic recorded |
| Concurrent requests | No mutable response state on shared decoder bean |
| Client with custom config, another without | `ErrorDecoder` does not leak to other client |
| Circuit breaker or `Retryer` enabled | Verify total actual HTTP requests to prevent attempt multiplication |

## 13. Observability and Security in ErrorDecoder

`ErrorDecoder` runs at a moment when sensitive information (request URLs, headers, error bodies) is nearby. Avoid logging raw `Response` objects or `Exception#getMessage()` from arbitrary underlying libraries if messages may contain URLs, tokens, or payloads.

Safe structured log example:

```text
partner=partner-orders
client_method=PartnerOrderClient.findById
http_status=503
error_kind=UPSTREAM_UNAVAILABLE
remote_code=none
error_body_diagnostic=unexpected_error_media_type
retry_after_present=true
elapsed_ms=288
trace_id=<trace-id>
```

Only log `remote_code` after validating it belongs to the safe identifier set. Never put raw `Retry-After` values into metric labels; record a present/missing boolean or normalized value in internal traces when appropriate.

### What Must Never Be Logged?

- `Authorization`, `Cookie`, `Set-Cookie`, client secrets, API keys.
- URI queries containing PII, tokens, or transaction data.
- Problem document `detail`, gateway HTML, or unredacted raw JSON error bodies.
- Private key/mTLS credentials or TLS error messages containing sensitive info.
- `X-User-Id`, order IDs, or arbitrary text as high-cardinality metric labels.

If payload capture is needed for investigation, perform it **through a data-governed mechanism**: byte limits, redaction, access controls, retention windows, audit logs, and proper approval. This should never be the default behavior of `ErrorDecoder`.

### Thread Safety and the ErrorDecoder Instance

An `ErrorDecoder` bean is reused across concurrent requests. Keep decoders **stateless** or hold only thread-safe dependencies. A Jackson `ObjectMapper` fully configured before shared use supports concurrent reads; **never mutate mapper configuration during request handling**.

Never store `lastResponse`, `lastErrorCode`, or `retryAfter` in mutable fields on the decoder, as concurrent requests will overwrite them and leak tenant data.

## 14. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Mapping every `404` to `Optional.empty()` | Masks broken routes or permission errors | Map per endpoint and explicit contract |
| Calling `response.body().toString()` to parse | Not the actual JSON body; may just be an object summary | Read `asInputStream()` safely with bounds |
| Reading the body twice | Single-read stream failure / missing data | Read once or build a controlled snapshot |
| Putting raw error body in exception/log | Secret leakage, log bloat, memory pressure | Normalize status, kind, and validated remote code |
| Parsing body while ignoring HTTP status | `503` HTML turns into generic JSON error | Status first, body parsing second |
| Treating JSON `status` as actual HTTP status | Trusts potentially inaccurate body payload | Always use `response.status()` |
| Parsing every `application/*+json` with one schema | Confuses Problem Details with custom errors | Allowlist exact media types and schemas |
| Treating broken `200` JSON as `ErrorDecoder`'s job | Success decoder errors go unclassified | Handle success-path validation/decoding separately |
| Returning `RetryableException` for every `5xx` | Can duplicate POSTs with side effects | Base retries on idempotency, replayable body, and deadline |
| Assuming `Retry-After` mandates retrying | Violates POST semantics, risks exceeding deadline | Parse with bounds and retry only when safe |
| Leaving config global instead of per-client | Other clients inherit wrong error mappings | Isolate via `@FeignClient(configuration=...)` |
| Enabling `FULL` logging in production debugging | Leaks tokens, cookies, raw bodies | Bounded logging, redaction, and trace metadata |
| Unit-testing decoder without testing proxy | Decoder never wired yet tests pass | Test Feign proxy against a real HTTP stub |
| Ignoring active Feign `Retryer` | SDK and service retries stack | Explicit policy and verify actual request count |

## 15. Reasoning Exercises

**Scenario A.** `GET /orders/42` returns `404` with an empty body. Should this be treated as a JSON parse error?

**Answer:** No. Status `404` is sufficient for contract classification. If the endpoint defines 404 as not-found, the decoder can return `ORDER_NOT_FOUND`; the empty body is merely diagnostic metadata.

**Scenario B.** `POST /payments` returns `503` and `Retry-After: 5`, and the client does not know whether the server processed the request. Should `ErrorDecoder` return `RetryableException` so Feign retries immediately?

**Answer:** Not by default. `503`/`Retry-After` signals a transient error and suggested wait time, but does not prove the prior transaction was not created. Retry only with an idempotency key/reconciliation and an explicit policy.

**Scenario C.** `GET` returns `200 OK`, `Content-Type: application/json`, with truncated body `{"id":`. Is `ErrorDecoder` called?

**Answer:** Usually no; the status belongs to the success branch. The JSON decoder or response validation step will fail. Do not lump this into `REMOTE_HTTP_ERROR`.

**Scenario D.** `GET` fails with an untrusted TLS certificate. Is there an HTTP status to log?

**Answer:** Usually no complete HTTP response exists. Log `TLS_HANDSHAKE_FAILURE` and cause; do not fabricate `503`. Never disable certificate or hostname validation to work around the error.

**Scenario E.** A `409` response returns `application/problem+json` with an English `detail`; next week the server switches it to Vietnamese. Should business mapping depend on that prose?

**Answer:** No. Rely on HTTP status and published stable identifiers (`type`/extension `code`) if available. `title`/`detail` are descriptive text subject to change.

**Scenario F.** `ErrorDecoder` reads 5 MB for debug logging and then calls `new ErrorDecoder.Default().decode(methodKey, response)`. What are the risks?

**Answer:** Excessive memory consumption plus exhausting the body stream before the default decoder reads it. Read with strict bounds; if delegating, construct a compatible response snapshot instead of passing a drained stream.

**Scenario G.** For Client A, `404` means "not found"; for Client B, `404` means "bad endpoint." A shared decoder maps both to `Optional.empty()`. How do you fix this?

**Answer:** Use separate `ErrorDecoder`s or client/method-contract mappings preserving the status in exceptions. Never let a shared handler hide Client B's deployment errors.

## 16. Pre-Deployment Checklist

- [ ] **HTTP error responses**, **transport failures**, and **success-response decode/schema errors** are clearly separated.
- [ ] `ErrorDecoder.decode(methodKey, response)` preserves actual HTTP status and does not collapse errors into generic exceptions.
- [ ] Mapping of `404`/`409`/`412`/`422`/`429`/`503` follows per-endpoint contracts, not global status assumptions.
- [ ] Error bodies are read at most once, bounded in size, closed cleanly, and never copied verbatim into logs/exceptions.
- [ ] Empty bodies, gateway HTML, `application/problem+json`, and malformed JSON are handled without losing HTTP status.
- [ ] Only published schemas and allowlisted error codes/Problem Details types are accepted.
- [ ] `Retry-After` is preserved/parsed with bounds, distinguishing delta-seconds from HTTP-date.
- [ ] Side-effecting POST/PATCH calls are never retried solely on `5xx` or `RetryableException`.
- [ ] Retry policies are explicit across Feign `Retryer`, transport, and application layers with time and attempt budgets.
- [ ] Idempotency keys and transaction states are reconciled whenever a request may have been processed prior to timeout.
- [ ] Decoders are registered on the **intended Feign client** and prevented from leaking via component scan.
- [ ] `ErrorDecoder` is thread-safe and holds no shared mutable response/error fields.
- [ ] Metrics/logs/traces capture method/status/error kind/correlation ID safely without tokens, cookies, PII, or raw payloads.
- [ ] Unit tests cover status, media types, bounded bodies, and headers; proxy integration tests run against a real HTTP stub.
- [ ] Timeouts, TLS, proxies, connection resets, and malformed `2xx` JSON are tested on the corresponding transport/decoder layers.

**Key takeaway:** **`ErrorDecoder` turns an HTTP error response into a structured application error; it does not replace the success-response parser and does not handle DNS/TLS/timeout failures.** When designing it, follow **HTTP status → contract-based classification → bounded error-body parsing → safe retry metadata**, then let the business-context layer decide whether resending the request is safe. That boundary keeps Spring Cloud OpenFeign partner error handling clear, observable, and safe from duplicate transactions.
