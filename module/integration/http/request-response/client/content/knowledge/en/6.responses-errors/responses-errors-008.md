# Empty responses, wrong Content-Type, and invalid bodies

An HTTP client calls `GET /v1/orders/42` and receives `200 OK`, yet the response body contains only a few bytes of HTML. Another time, the same API legitimately returns `204 No Content` per contract. On yet another occasion, the server sends `Content-Type: application/json`, but the body is truncated mid-stream when the network drops. If all cases are handled by calling `body(OrderDto.class)` and catching one broad exception, the application struggles to distinguish **no valid data**, **partner contract violation**, **decoding failure**, and **transport failure**.

This lesson belongs to the **Responses and Errors** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The goal is to design reliable HTTP clients for response handling, connecting to URIs, headers, methods, authentication, timeouts, retries, connection management, observability, and abnormal network testing. Examples focus on **JDK `HttpClient`**, **Spring `RestClient`**, and **Spring `WebClient`**.

## 1. Separate three layers: HTTP, data representation, and business rules

When receiving a response, do not ask only "is the HTTP code 2xx?" Inspect across three layers:

| Layer | Question | Failure examples |
| --- | --- | --- |
| **Protocol and transport** | Were a valid HTTP response and complete body received? | Connection reset while reading body, framing error, read timeout |
| **Representation** | Is this status permitted to carry a body? Do `Content-Type` and bytes match the agreed format? | `200` with empty body when JSON is required; `Content-Type: text/html`; malformed JSON |
| **Business contract** | Does the parsed data match the endpoint's schema and semantics? | Missing `id`, `status` outside enum, JSON `null` where an object is required |

Syntactically valid JSON does not guarantee business contract compliance. Conversely, a response with no body at all **is not always an error**: `204`, `205`, `304`, and `HEAD` responses all carry specific semantics.

```mermaid
flowchart TD
    A["HTTP client receives response"] --> B{"Complete response received?"}
    B -->|No| T["Transport / timeout failure<br/>may lack HTTP status"]
    B -->|Yes| C{"Method and status<br/>permit a body?"}
    C -->|No| N["Handle bodyless response<br/>per contract"]
    C -->|Yes| D{"Contract requires a body?"}
    D -->|Yes, but empty| P["Contract violation / response error"]
    D -->|No or body present| E{"Content-Type valid?"}
    E -->|No| M["Unsupported/unexpected media type"]
    E -->|Yes| F{"Decode and parse succeeded?"}
    F -->|No| J["Decoding / syntax error"]
    F -->|Yes| G{"Schema + business rules valid?"}
    G -->|No| V["Partner data error"]
    G -->|Yes| S["Return validated result"]
```

This flowchart outlines the check for **a single endpoint**. If the status is `404` or `503`, classify the HTTP outcome before trying to parse the body as a success DTO. Some endpoints return standard `application/problem+json` errors, while gateways may return HTML or empty responses during upstream outages.

## 2. Cases where having no response body is valid

| Case | Body semantics | Client handling |
| --- | --- | --- |
| **`HEAD`, regardless of final status** | A HEAD response **has no message body**; headers describe the resource, largely matching GET | Read status/headers; **do not parse DTO body** |
| **`204 No Content`** | Succeeded with **no response content** | Confirm operation; do not try to read JSON |
| **`205 Reset Content`** | Instructs client to reset UI/input state; server **must not generate content** | Handle per UI/API contract; do not parse body |
| **`304 Not Modified`** | Conditional response, **no resource content** | Reuse stored cache if available; do not treat as new JSON |
| **`1xx` messages** | Informational interim responses, no content | Usually handled by the HTTP stack; never treat as final business result |
| **`200 OK` with 0-byte body** | Can occur, though **business validity depends on the endpoint** | If API promises a JSON object, report contract error; if allowed, handle explicitly |
| **`201 Created` or `202 Accepted` without body** | Can be valid per contract; created/accepted semantics reside in status | Extract `Location` or published status path if available |
| **`206 Partial Content`** | Carries **partial** body per `Range` and related headers | Do not parse as a full JSON representation without contract support |

For example, a label-update endpoint returns:

```http
HTTP/1.1 204 No Content
ETag: "order-42-v8"
```

If the contract specifies `PATCH /orders/42` returns `204` on success, this is valid. `ETag` is useful metadata, and an empty body is expected. Invoking a JSON parser and turning "no body" into "broken JSON" reports a false failure.

Conversely, if the contract requires `GET /orders/42` to return `200` with an `OrderDto`, then:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 0
```

must be treated as a **missing-data response**, never converted silently into "order does not exist" or an empty object. If a resource does not exist, APIs use `404 Not Found` or another published rule; existence cannot be inferred from an empty body.

### Note on the Content-Length header

`Content-Length: 0` in a response indicates zero content length, yet **is not enough** to determine business meaning. With HEAD, `Content-Length` can describe the size a corresponding GET would return, even though HEAD sends no content. Certain statuses also impose specific HTTP rules around `Content-Length` and bodies. Clients must consult **method + status + contract** before drawing conclusions from header lengths.

When a response is truncated against its framing, the HTTP stack may throw an I/O exception while reading; that is a **transport failure** even though status and some headers arrived. Never turn this into a valid empty body.

## 3. Do not confuse an absent body, JSON null, and empty data

The following inputs differ sharply:

| Received bytes/content | Valid JSON? | Meaning to determine |
| --- | --- | --- |
| **0 bytes** | No JSON value | Either valid "no body" per contract, or missing-body error |
| `null` | **Yes** | JSON null value; accept only if permitted by contract |
| `{}` | **Yes** | Empty object; distinct from null and from absent body |
| `[]` | **Yes** | Empty array; may be a list with zero items |
| `""` | **Yes** | Empty JSON string; not an empty object |
| `0` or `false` | **Yes** | Valid scalar; likely fails schema if an object is expected |
| Whitespace only (spaces/tabs/newlines) | **No complete JSON value** | Do not treat as `{}` or null |
| `{"id":"42"}` | **Syntactically valid JSON** | Must still check required fields, types, and business rules |

When code uses `Optional<OrderDto>` or `Mono<OrderDto>`, distinguish policies carefully:

- `204` success without content: may map to `Mono<Void>` or return a dedicated result preserving status.
- `404` may map to "not found" **if the contract specifies so**; do not treat `404` and `204` as identical.
- `200` with empty body on an endpoint obligated to return an object: **target system contract error**.
- `200` returning JSON `null`: parsers may yield Java `null` or a JSON null node; requires explicit validation.
- `200` returning `[]` on a list endpoint: can be a valid 0-element result.

**Good rule:** Define exact allowed statuses and response types per operation; never apply a blanket "empty body = no data" rule to every endpoint.

## 4. Content-Type states the *declared* format, not proof of a valid body

The response `Content-Type` is metadata declaring the representation format. When an API promises JSON:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=UTF-8

{"id":"42","status":"PAID"}
```

For modern JSON APIs, common media types include:

| Content-Type | Example usage | How to handle |
| --- | --- | --- |
| `application/json` | Standard DTO | Decode and parse JSON, then validate schema |
| `application/vnd.partner.order+json` | Vendor-specific JSON | Accept if **permitted by API contract**; check against matching schema |
| `application/problem+json` | Problem Details error structure | Handle as a **problem document**, not as a success DTO |
| `text/plain` | Plain text, raw error codes | Read as text only if permitted by API |
| `text/html` | HTML page, proxy/gateway notice, or login page | Never parse as JSON, even on `200` |
| `application/octet-stream` | Binary data | Process bytes/stream per contract; never use JSON parser |
| **Missing `Content-Type`** | Server omits media-type declaration | If contract mandates JSON, report violation; fall back only if explicitly allowed |

When comparing, **parse the media type** rather than doing raw whole-string equality:

```text
application/json
application/json; charset=utf-8
Application/Json; Charset=UTF-8
```

All three share the same type/subtype under case-insensitive comparison. Parameters can follow the semicolon. If an API uses a `+json` media type, verify the exact **accepted media type**; never assume all `application/*+json` payloads share the same success DTO schema, as `application/problem+json` has its own schema.

### Accept and Content-Type serve different roles

`Accept: application/json` expresses the client's **preferred representation**, not a guarantee that the server or gateway will always return JSON. The server may return `406 Not Acceptable`, return errors in another format, or violate the contract.

`Content-Type: application/json` on a **request** describes the body the client sends; `Content-Type` on a **response** describes the body the server returns. Never infer from the request header that the response can be decoded as JSON, especially behind API gateways.

### Common failure examples

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8

<!doctype html><html><body>Sign in to continue</body></html>
```

This signals the integration received **HTML instead of the expected JSON**, potentially from a login page, reverse proxy, misrouted path, captive portal, or server misconfiguration. Do not jump to conclusions from the HTML alone. Record route, status, media type, and correlation ID; investigate authentication/redirects/proxies safely.

Another failure:

```http
HTTP/1.1 200 OK
Content-Type: application/json

<html>Upstream temporarily unavailable</html>
```

The header claims JSON while the body is HTML: **two conflicting facts**. A media type does not validate body contents. The parser will throw a syntax error; the system should classify this as an **invalid partner response**.

### Should you try parsing JSON even when Content-Type is wrong?

Allow a *controlled fallback* only when the partner contract or verified real-world behavior clearly documents it, with size caps and explicit adapter logging. For internal APIs or high-reliability integrations, default to **rejecting mismatched media types**, since permissive fallbacks can mask routing bugs, HTML login redirects, or unexpected gateway changes.

If a temporary workaround requires accepting JSON with a missing `Content-Type`, scope it as an **endpoint-specific** exception with metrics/alerts, recurring tests, and a removal plan once the server is fixed.

## 5. Distinguishing JSON syntax, schema, and encoding errors

After checking status and media type, clients must distinguish at least three groups:

### 5.1. Malformed JSON syntax

```json
{"id":"42","status":"PAID"
```

Missing closing `}`. Parsers throw `JsonParseException`, `JsonProcessingException`, or `DecodingException` depending on the library. A response truncated in transit can also leave incomplete JSON, yet when HTTP framing reports an error, record the **transport cause** instead of blaming the server for malformed syntax.

### 5.2. Valid JSON with invalid schema

```json
{"id":42,"status":"UNKNOWN","items":"invalid-type"}
```

This is syntactically valid JSON, yet violates the contract if `id` must be a string, `status` an enum, and `items` an array. The parser can build a `JsonNode` tree without errors, so validation must catch the schema/type violations.

Common pitfalls:

- Missing required fields; default mapper settings often allow nulls or defaults and **silently miss them**.
- Wrong field types (number instead of string, object instead of array), unknown enum values, or invalid date-times.
- `null` values, empty lists, or empty objects violating business rules.
- Newly added response fields; whether to ignore or reject unknown fields must follow the API version-compatibility policy.

### 5.3. Incompatible encoding, charset, or Content-Encoding

Modern system-to-system JSON uses **UTF-8**. The `Content-Type` header may carry a `charset` parameter, yet that parameter **does not override** standard JSON encoding interoperability expectations. Invalid UTF-8 byte sequences can fail parsing or produce replacement characters if decoded leniently.

`Content-Encoding` (e.g., `gzip`) is **compression content coding**, distinct from `Content-Type` and charset. HTTP clients/transports may auto-decompress or hand you compressed bytes; know your library's behavior and request/response headers before feeding bytes to a parser. If streaming and decompressing manually, cap **both compressed and decompressed sizes** to guard against abnormal payloads.

Never "repair" payloads by appending closing braces, trimming arbitrary characters, substituting invalid characters, or guessing charsets outside the contract. Auto-repair can turn corrupted responses into wrong business data while reporting false success.

## 6. Handling error responses when the body may also be empty or invalid

The HTTP status is the **primary signal** of what outcome the request received. Error bodies provide supplementary diagnostic detail; never assume every error carries schema-valid JSON.

| Scenario | What body might appear? | Policy |
| --- | --- | --- |
| `400 Bad Request` | Validation JSON, sometimes empty | Distinguish input errors; expose only normalized details |
| `401 Unauthorized` / `403 Forbidden` | JSON, plain text, or HTML | Check credentials/permissions; never log tokens |
| `404 Not Found` | JSON, plain text, or empty | Map to "not found" **when specified by contract** |
| `409 Conflict` / `412 Precondition Failed` | Error JSON or empty body | Resolve conflict/ETag; do not retry verbatim endlessly |
| `422 Unprocessable Content` | Business validation details | Normalize errors per contract |
| `429 Too Many Requests` | JSON, gateway HTML, or empty | Read `Retry-After`, respect quotas and retry budgets |
| `502`/`503`/`504` | Proxy error page, problem JSON, or empty body | Classify transient failure; retry per idempotency/deadline |
| No complete HTTP response | **No reliable error body** | Handle DNS/TLS/timeout/reset exceptions separately |

### Problem Details is an error format, not a success DTO

An API might return:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.partner.example/problems/order-state",
  "title": "Order cannot be cancelled",
  "status": 409,
  "detail": "Order 42 has already shipped",
  "instance": "/v1/orders/42"
}
```

With `application/problem+json` (Problem Details, RFC 9457), fields like `type`, `title`, `status`, `detail`, and `instance` describe the issue, and APIs may include extension fields. `status` in the body reflects the problem document's status, yet **the actual HTTP status on the response remains authoritative for transport outcome**. Handle conflicts between the two rather than trusting the JSON status alone.

`detail` contains server/partner-supplied content that may include sensitive data. Never log raw error bodies, never display raw upstream HTML/details to users, and never treat `detail` prose as a stable error code. Prefer `type` or contract-defined error codes.

### When the error body cannot be parsed

If `503` returns HTML or an empty body:

1. Preserve **status = 503** and useful headers like `Retry-After` and trace IDs.
2. Record `error_body_unparseable` or `unexpected_content_type` as **secondary diagnostic metadata**.
3. Apply the retry policy for `503` **based on method, idempotency, and time budget**, not on whether error JSON parsed cleanly.
4. Never replace the original error with a sole "JSON parsing error" that blinds the system to an overloaded downstream.

Conversely, a `200` containing broken JSON should be classified as an **invalid response from the target system**; there is no default reason to retry infinitely simply because the JSON parser threw.

## 7. Designing error classification in the adapter

A resilient adapter should separate branches clearly:

```text
PartnerCallResult
  ├── SuccessWithData(value, status, metadata)
  ├── SuccessWithoutData(status, metadata)
  ├── RemoteBusinessError(status, code, safeMessage)
  ├── RemoteHttpError(status, retryAfter?, metadata)
  ├── InvalidRemoteResponse(reason, status?, contentType?)
  └── TransportFailure(kind, status? = absent)
```

This is a **suggested model**, not a built-in JDK or Spring API. Applications can use sealed types, specialized exceptions, or `Result<T>`; what matters is separating enough error categories to make correct decisions.

Practical rules:

- **Success with data:** status is in the contract-accepted set, body is valid, and DTO passed validation.
- **Success without data:** only for statuses/cases defined by the contract (e.g., `204` after PATCH).
- **Business error over HTTP:** published status and error code (e.g., `409 ORDER_ALREADY_SHIPPED`); never let a JSON parse exception hide the status.
- **Invalid response error:** status requires a body yet is empty, unexpected media type, unparseable JSON, or schema-invalid DTO.
- **Transport error:** incomplete response due to timeout, DNS, TLS, or dropped connection; server processing state may be unknown.

Never use a `catch (Exception)` block to convert all failures into `null`. That erases network failures and contract violations, leading to corrupt data or uncontrolled retries.

## 8. JDK HttpClient example: validating status, bytes, and Content-Type

JDK `HttpClient` (Java 11+) can return **raw bytes** so the application decides whether to parse. The example below assumes an endpoint contract:

- `GET /v1/orders/42` returns **`200` + JSON object** with `id` and `status`, or `404` if missing.
- `200` with an empty body, JSON `null`, non-JSON media type, or malformed DTO structure is a **contract violation**.
- Other statuses are classified separately; no auto-retry happens inside this method.

The snippet uses Jackson Databind to parse JSON; Jackson is an **external** dependency beyond the JDK.

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Locale;
import java.util.NoSuchElementException;

public final class OrderHttpReader {
    private final HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();
    private final ObjectMapper mapper = new ObjectMapper();

    public JsonNode getOrder() throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.partner.example/v1/orders/42"))
            .timeout(Duration.ofSeconds(4))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<byte[]> response =
            client.send(request, HttpResponse.BodyHandlers.ofByteArray());

        int status = response.statusCode();
        byte[] bytes = response.body();
        if (bytes == null) {
            bytes = new byte[0];
        }

        if (status == 404) {
            throw new NoSuchElementException("Order not found");
        }
        if (status != 200) {
            // Do not parse an error body as a success DTO.
            throw new IOException("Unexpected partner HTTP status: " + status);
        }
        if (bytes.length == 0) {
            throw new IOException("Partner returned empty HTTP 200 body");
        }

        String contentType =
            response.headers().firstValue("Content-Type").orElse("");
        if (!isApplicationJson(contentType)) {
            throw new IOException("Unexpected response Content-Type");
        }

        final JsonNode root;
        try {
            root = mapper.readTree(bytes);
        } catch (JsonProcessingException ex) {
            throw new IOException("Invalid JSON from partner", ex);
        }

        if (root == null || !root.isObject()
                || !root.path("id").isTextual()
                || !root.path("status").isTextual()) {
            throw new IOException("Partner JSON violates order schema");
        }
        return root;
    }

    private static boolean isApplicationJson(String header) {
        // This example accepts only application/json for this specific endpoint.
        String mediaType = header.split(";", 2)[0]
            .trim().toLowerCase(Locale.ROOT);
        return "application/json".equals(mediaType);
    }
}
```

Key takeaways:

1. `BodyHandlers.ofByteArray()` exposes raw bytes without immediately forcing JSON parsing. However, it **buffers the whole body in memory**. Use this pattern only when partner payloads and transport limits are bounded; for potentially large bodies, read via streaming with byte caps and proper resource closing.
2. `isApplicationJson` **accepts only `application/json`** per the assumed contract. If an endpoint permits `application/vnd.partner.order+json`, add it explicitly to the allowlist; never allow arbitrary content types.
3. `readTree` can return a JSON `null` node or Java `null` when no JSON value exists; verify `isObject()`, required fields, and business invariants after parsing.
4. `HttpClient.send(...)` returns an `HttpResponse` for codes like `404` or `503` when a valid response arrives; it **does not turn every 4xx/5xx into an exception**. Connection/timeout errors throw `IOException`, and thread interruption throws `InterruptedException`.
5. If authentication is needed, attach tokens from your secret-management layer; never hardcode tokens or log raw responses. In production code, throw distinct domain exceptions instead of a single `IOException` as in this minimal sample.
6. On truncated responses or decompression failures, the HTTP stack may throw before returning a complete `HttpResponse<byte[]>`. Never treat that as `bytes.length == 0`.

For production readiness, cap body size before decoding, configure timeouts/deadlines, separate retryable error codes, and emit metrics per failure category. If `application/problem+json` must be parsed, use a dedicated error parser/schema on the error status branch.

## 9. Spring RestClient: reading responses and handling converter errors

In Spring `RestClient` (Spring Framework 6.1+), the convenient call is usually:

```java
OrderDto order = restClient.get()
    .uri("/v1/orders/{id}", "42")
    .retrieve()
    .body(OrderDto.class);
```

This works well when the response **conforms to contract**: success status, valid body, and matching message converter. However:

- For `204` or bodyless success responses, `body(...)` may return `null`. Never conflate that with a `200` missing its body.
- On `4xx/5xx` statuses, `retrieve()` throws status exceptions by default; the adapter should retain status, headers, and error body if available.
- When JSON is broken or cannot convert to the DTO, Spring raises body-reading/conversion exceptions; exact classes depend on version and request factory.
- Having a `Content-Type` header does not guarantee valid JSON; converters may reject the media type or fail mid-parse.

To **classify per contract before deserializing**, read raw bytes and status first:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

RestClient restClient = RestClient.builder()
    .baseUrl("https://api.partner.example")
    .build();

try {
    ResponseEntity<byte[]> response = restClient.get()
        .uri("/v1/orders/{id}", "42")
        .retrieve()
        .toEntity(byte[].class);

    int status = response.getStatusCode().value();
    byte[] body = response.getBody() != null
        ? response.getBody() : new byte[0];
    String type = response.getHeaders().getContentType() != null
        ? response.getHeaders().getContentType().toString() : "";

    // Check status -> empty body -> type -> JSON -> schema.
    // Under the assumed contract, 200 + empty body is an error.
} catch (RestClientResponseException ex) {
    int errorStatus = ex.getStatusCode().value();
    byte[] errorBody = ex.getResponseBodyAsByteArray();
    // Preserve HTTP status for classification; errorBody may be empty or HTML.
}
```

**Limitations of the example:** `toEntity(byte[].class)` may still buffer the body in RAM; configure appropriate limits and HTTP transports. When you need to check every status yourself without `retrieve()`'s defaults, Spring offers `exchange((request, response) -> ...)` for lower-level control; when using `exchange`, your code owns all status classification. Standardize one classification scheme across the adapter so no failure branch is missed.

For endpoints contracted to return `204`, use `toBodilessEntity()` or dedicated handling that keeps status/headers; never treat `null` from `body(OrderDto.class)` as a valid empty DTO for all operations.

## 10. Spring WebClient: bodyToMono can complete empty

`WebClient` follows the reactive model. With:

```java
Mono<OrderDto> result = webClient.get()
    .uri("/v1/orders/{id}", "42")
    .retrieve()
    .bodyToMono(OrderDto.class);
```

A successful response **without a body** causes `Mono<OrderDto>` to complete without emitting any item. Applying a blanket `defaultIfEmpty(new OrderDto(...))` **hides** a contract-violating empty `200`. Inspect status and body presence explicitly before creating business defaults.

You can capture status, headers, and bytes:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.builder()
    .baseUrl("https://api.partner.example")
    .codecs(config -> config.defaultCodecs()
        .maxInMemorySize(64 * 1024)) // Cap for buffered body size.
    .build();

Mono<ResponseEntity<byte[]>> rawResponse = webClient.get()
    .uri("/v1/orders/{id}", "42")
    .exchangeToMono(response -> response.toEntity(byte[].class));

Mono<String> outcome = rawResponse.map(entity -> {
    int status = entity.getStatusCode().value();
    byte[] body = entity.getBody() != null
        ? entity.getBody() : new byte[0];

    if (status == 204) {
        return "success-without-body"; // Only if permitted by contract.
    }
    if (status == 200 && body.length == 0) {
        return "invalid-empty-body";
    }
    if (status >= 400) {
        return "remote-http-error"; // Preserve status, headers.
    }
    return "inspect-content-type-and-schema";
});
```

This code illustrates **gathering facts before classifying**. In real applications, return typed result/exception types, validate `Content-Type` (via `entity.getHeaders()`), parse JSON, and validate schemas; the `outcome` strings are merely illustrative labels, not business results. `64 KiB` is an illustrative codec buffer cap—choose one fitting your API and expected DTO sizes rather than treating it as a universal rule.

`exchangeToMono(...)` lets the application handle distinct statuses within one flow. With `retrieve()`, `4xx/5xx` statuses error out by default; with `exchangeToMono`, you must **classify them yourself** or emit an error signal. Either way, ensure response bodies are consumed or released properly so the HTTP transport can manage connections.

When parsing with `bodyToMono(OrderDto.class)`, decode errors and DTO mismatches emit via a **reactive error signal**. If using `onErrorResume` or `retryWhen`, never catch all parse errors and auto-retry: separate partner data errors from transient network errors and re-evaluate request idempotency.

## 11. Handling combinations of faults properly

Suppose a client calls a shipping API and encounters these cases:

| Observation | Primary classification | Recommended action |
| --- | --- | --- |
| `GET 200`, schema-valid JSON object | Success | Return DTO |
| `GET 200`, 0 bytes | Contract-violating response (if object required) | Report partner error; do not turn into "not found" |
| `PATCH 204`, 0 bytes | Success without content | Return operation/metadata result |
| `GET 200`, body `null` | Valid JSON, invalid schema if object required | Report schema error |
| `GET 200`, `Content-Type: text/html` | Unexpected media type | Investigate proxy/login/routing; do not parse as JSON |
| `GET 200`, `Content-Type: application/json`, HTML body | Invalid JSON syntax | Report invalid remote response |
| `GET 200`, valid JSON missing `id` | Schema-invalid data | Do not silently return a partial DTO |
| `GET 503`, `Content-Type: text/html` | Transient HTTP error with unexpected error-body format | Preserve `503` and headers; retry per policy |
| `POST 504` when server may have processed | Business outcome **unknown** | Check idempotency/reconciliation before retrying |
| `GET` DNS/TLS/timeout error | Transport failure, possibly no HTTP status | Bounded retry if safe |
| `GET` receives partial body then connection reset | Transport failure / incomplete body | Do not parse incomplete bytes as a full response |

### Does retry depend on whether JSON parsed?

Yes, though not in the naive sense of "retry whenever parsing fails." Retry decisions must rest on **error nature + HTTP method + contract + time budget**:

- `503` with unparseable error JSON: keep status `503`, consider retrying if method/idempotency allow, and honor `Retry-After` if present.
- `200` with an empty or schema-invalid response: usually a **contract bug** warranting partner alerts; retry only if the API documents specific transient quirks and guarantees zero side effects.
- Connection reset or timeout without a complete response: uncertain whether server processed, especially on POST/PATCH; require idempotency keys or reconciliation.
- `400`, `401`, `403`, `409`, `412`: fix inputs, credentials, or resolve conflicts per contract; never retry verbatim infinitely.

Request timeouts and body-read memory limits are **two distinct controls**. Oversized bodies exhaust memory/buffer limits, while slow body downloads breach deadlines. Enforce both; never raise timeouts to "fix" wrong media types or invalid JSON.

## 12. Security and observability

### Never display untrusted raw error bodies

HTML from proxies, partner error JSON, and user inputs are all **untrusted data**. Never embed raw HTML/`detail` into web pages, never log them at INFO level, and never allow exceptions to print tokens, cookies, personal info, or payment payloads.

Structured logs/metrics can record:

```text
partner=shipping-api
method=GET
route=/v1/orders/{id}
http_status=200
expected_media_type=application/json
actual_media_type=text/html
body_bytes=317
error_kind=unexpected_content_type
elapsed_ms=231
trace_id=<trace-id>
```

For a valid `204`, metrics can record `error_kind=none`, `body_bytes=0`. For connection errors with no HTTP response, **never fabricate** `http_status=500` or `http_status=0` unless your telemetry schema explicitly defines sentinels; leave status empty and record `error_kind=transport_timeout`.

Avoid using raw URIs with sensitive query strings as metric labels; use route templates. If payload samples must be stored for debugging, enforce data-retention policies, redaction, size caps, and access controls. Where APIs use trace propagation, log correlation IDs to link client, gateway, and backend logs.

### Observing failure structure by stage

A useful metric layout separates outcomes:

```text
partner_call_total{outcome="success"}
partner_call_total{outcome="remote_http_error",status="503"}
partner_call_total{outcome="invalid_response",reason="empty_body"}
partner_call_total{outcome="invalid_response",reason="wrong_content_type"}
partner_call_total{outcome="invalid_response",reason="malformed_json"}
partner_call_total{outcome="invalid_response",reason="schema_mismatch"}
partner_call_total{outcome="transport_failure",reason="timeout"}
```

Metric names are illustrative; follow your system's observability conventions. Never put order IDs, raw queries, response bodies, or arbitrary error messages into labels to avoid data leaks and cardinality explosions.

## 13. Testing with HTTP stubs and abnormal networks

Use WireMock, MockWebServer, or a local HTTP server to control **status, headers, body bytes, latency, and connection behavior**. Test the adapter with a real HTTP client; mocking a Java method alone cannot catch media-type mismatches, decoding bugs, or truncated bodies.

| Stubbed response | Assertion to verify |
| --- | --- |
| `204` no body | Adapter reports success without data per contract; JSON parser never called |
| `205` or `HEAD 200` no body | Reads only status/headers; never attempts to parse body |
| `304` with ETag and existing cache | Uses cache appropriately; does not build DTO from 304 response |
| `GET 200` + empty body | Contract error if endpoint requires a JSON object |
| `GET 200` + `null` | Distinguishes JSON null from 0-byte body; validation behaves properly |
| `GET 200` + `{}` or `[]` | Distinguishes empty object/array from missing data |
| `GET 200` + JSON header + valid JSON | Deserializes and validates DTO cleanly |
| `GET 200` + missing `Content-Type` | Rejects or falls back per explicitly documented policy |
| `GET 200` + `text/html` login page | Classified as wrong content type; raw HTML not surfaced |
| `GET 200` + JSON header but HTML body | Reports malformed JSON while preserving status/metadata |
| `GET 200` + truncated JSON | Syntax error if framing completed; transport error if stream/transfer failed |
| `GET 200` + valid JSON with wrong fields | Reports schema mismatch |
| `GET 200` + huge payload | Size cap triggers without causing OOM |
| `GET 200` + bad gzip or invalid charset | Classified as decode/transport per configuration |
| `404` no body | Preserves status; maps not-found when contract specifies |
| `409` + `application/problem+json` | Parses error schema cleanly; preserves status and business error type |
| `503` + HTML or empty body | Preserves `503` and retry budget; does not lose HTTP error |
| `429` + `Retry-After` | No infinite retries; respects quota and business safety |
| Socket reset while reading body | Transport error; incomplete bytes not treated as valid response |
| Timeout before response arrives | No valid HTTP status; handled by transport exception path |

### Table-driven testing against a single endpoint

Suppose the API specifies `GET /v1/orders/42` must return `200` with a JSON object:

```text
Test 1:
  status=200; Content-Type=application/json
  body={"id":"42","status":"PAID"}
  => SuccessWithData

Test 2:
  status=200; Content-Type=application/json
  body=<0 bytes>
  => InvalidRemoteResponse(empty_body)

Test 3:
  status=200; Content-Type=text/html
  body=<html>Login</html>
  => InvalidRemoteResponse(wrong_content_type)

Test 4:
  status=200; Content-Type=application/json
  body={"id":
  => InvalidRemoteResponse(malformed_json)

Test 5:
  status=503; Content-Type=text/html
  body=<html>Upstream timeout</html>
  => RemoteHttpError(status=503, unexpected_error_body_type)

Test 6:
  socket closes mid-body, Content-Length promised more bytes than received
  => TransportFailure(incomplete_response)
```

Tests must assert **error classification, HTTP status if present, retry decision, and log/metric data**. Do not require identical low-level parser exception classes across all JDK or Spring versions; the adapter should expose a stable error model to the business layer.

## 14. Practice scenario and self-check questions

A shopping application calls three endpoints:

- `GET /v1/orders/42`: returns JSON `OrderDto` on success, `404` if not found.
- `PATCH /v1/orders/42`: returns `204` on successful update.
- `POST /v1/payments`: creates a payment; may return `201` with transaction JSON or `503` from a gateway.

**Question 1:** GET receives `200`, and the body contains only whitespace. Should we construct a default `new OrderDto()`?

**Answer:** No. Whitespace does not form a JSON value, and the contract requires an object. This is an invalid-response error, not a valid empty order.

**Question 2:** PATCH returns `204`, and `Content-Type` header is absent. Is that an error?

**Answer:** No, if the contract specifies success without a body. A missing body needs no media type; inspect status/metadata and do not attempt deserialization.

**Question 3:** Payment POST returns `503` with HTML from a gateway. Should we treat this purely as a JSON parse exception and retry?

**Answer:** No. Preserve `503` and the fact that the error body had an unexpected format, then decide retries based on idempotency key, whether the transaction might already have been processed, and the remaining time budget.

**Question 4:** GET returns `200` with `application/json` and body `[]`. JSON parsing succeeded; is that enough?

**Answer:** Not yet. If the contract expects an `OrderDto` object, an array violates the schema. On a list endpoint, `[]` can be completely valid.

**Question 5:** The HTTP client throws `HttpTimeoutException` before receiving a response. Should we record `http_status=504`?

**Answer:** No. `504 Gateway Timeout` is an HTTP status present only when a response with that code was received. A client-side timeout is a separate I/O failure; record the exception and the absence of a status.

## 15. Checklist for reliable response handling

- [ ] Document an explicit contract for **method, valid statuses, required/optional body, and media type** per endpoint.
- [ ] Handle **HEAD, 204, 205, and 304** bodyless cases properly.
- [ ] Never convert an empty `200` body into an empty DTO, not-found, or success if the contract mandates JSON.
- [ ] Distinguish **0 bytes, JSON `null`, `{}`, `[]`, whitespace**, and valid JSON objects.
- [ ] Compare `Content-Type` by media type; handle `; charset=...` and `+json` subtypes **explicitly permitted by contract**.
- [ ] Never parse HTML, plain text, or binary bytes as JSON solely because the request sent `Accept: application/json`.
- [ ] Separate **malformed JSON syntax, schema mismatch, invalid charset/content-encoding**, and **incomplete transfer**.
- [ ] On HTTP errors, preserve status/headers even when the error body is empty, unparseable, or has the wrong media type.
- [ ] Enforce size-bounded response body reading and protect sensitive data.
- [ ] Base retries on **status/error category, idempotency, and deadline**, never naively on parser exceptions.
- [ ] Test JDK `HttpClient`, Spring `RestClient`, and `WebClient` against empty bodies, wrong media types, malformed JSON, schema mismatches, and network resets.
- [ ] Metrics/logs/traces clearly separate **remote HTTP error**, **invalid remote response**, and **transport failure**.

**Key takeaway:** A reliable response handler follows the exact order **method/status → body presence → Content-Type → decode/parse → schema/business rules**. `204` without a body can be completely valid; `200` with an empty body, wrong media type, or broken JSON can violate the contract. When a response is an HTTP error, always retain the status and headers even if the error body is unreadable, so the application makes sound retry, observability, and business decisions.
