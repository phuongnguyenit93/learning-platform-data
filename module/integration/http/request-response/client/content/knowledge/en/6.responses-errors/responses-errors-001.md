# Reading status, headers, and body instead of just extracting the returned data

## 1. Why is extracting only a DTO from an HTTP response not enough?

In a service-integration application, a call like `fetchOrder("OD-123")` is often expected to return an order object. However, an HTTP server does not only return data: it returns **a response message** containing a **status code**, **header fields**, and a **body**. Together, these three parts determine what happened and what the application must do next.

For example:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/OD-123
ETag: "order-v1"
X-Request-ID: req-7b12

{"id":"OD-123","status":"CREATED"}
```

If you only deserialize the JSON into a DTO and ignore everything else, the application does not know that this is a **resource creation** response (`201`), loses the location of the newly created resource (`Location`), loses the version validator for conditional updates (`ETag`), and lacks the correlation identifier for diagnosing the request (`X-Request-ID`).

In the **Responses and Errors** chapter of the **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`** module, this lesson focuses on reading and interpreting the **entire HTTP response**. The overall goal of the module is to design reliable HTTP clients: constructing URIs, methods, and headers according to the contract; controlling authentication, timeouts, retries, and connections; and observing and testing abnormal network scenarios as well. Reading responses properly is the bridge between the HTTP protocol and business decisions.

After this lesson, you will be able to:

- Identify the meaning of status, headers, and body for each type of API call.
- Distinguish **a server returning an error status** from **not receiving a complete response**.
- Handle responses with no body, resource creation, asynchronous processing, caching, partial content, and rate limiting.
- Practice retrieving complete response information with JDK `HttpClient`, Spring `RestClient`, and `WebClient`.
- Design a response-to-business-result mapping layer, instrument metrics, and test failures without losing critical information.

## 2. Three components of an HTTP response

```mermaid
flowchart TD
    A["HTTP response received from API"] --> B["Status: what outcome did the server report?"]
    A --> C["Headers: what processing rules and metadata?"]
    A --> D["Body: what data or error details?"]
    B --> E["Interpret according to API contract"]
    C --> E
    D --> E
    E --> F["DTO or business result"]
    E --> G["Categorized error with appropriate action"]
```

### 2.1. Status: the protocol-level outcome

An HTTP status code consists of three digits, grouped into 1xx, 2xx, 3xx, 4xx, and 5xx. The status indicates how the server or an HTTP intermediary responded to **this request**; it **does not by itself prove** that the entire high-level business action has completed.

### 2.2. Headers: instructions for understanding or processing the response

Headers can describe the media type (`Content-Type`), content coding (`Content-Encoding`), resource version (`ETag`), newly created target (`Location`), caching directives (`Cache-Control`), or a hint on when to retry (`Retry-After`).

Header names are **case-insensitive**; some fields can have multiple values. You must not assume that every multi-valued header can be joined or split with commas. For example, `Set-Cookie` lines must be kept separate according to cookie syntax.

### 2.3. Body: representation of data or error

The body can be JSON, plain text, an image, binary data, an event stream, or **absent**. Some successful responses have no body; some error responses carry a very useful body; and some responses have a success status while the body is truncated, has the wrong media type, or fails schema validation.

**Rule of thumb:** read the **status first**, inspect the **necessary headers**, and only then choose **how to read and interpret the body** according to the API contract. Do not assume every response is a JSON DTO.

## 3. Status classification and common actions

| Group | HTTP meaning | Examples | What the client needs to decide |
| --- | --- | --- | --- |
| **1xx** | Informational / interim status | `100 Continue`, `103 Early Hints` | Libraries usually handle these at the protocol layer; do not mistake them for the final business response |
| **2xx** | HTTP-level processing succeeded | `200`, `201`, `202`, `204`, `206` | Is there a body or not? Is the work finished? Is there important metadata? |
| **3xx** | Redirection or cache state usage | `301`, `302`, `303`, `304`, `307`, `308` | Is redirect allowed? Is there a valid cached representation for `304`? |
| **4xx** | Request cannot be fulfilled as sent, or was rejected | `400`, `401`, `403`, `404`, `409`, `412`, `422`, `429` | Is it an input error, permission issue, conflict, or rate limit? Can it be fixed or retried? |
| **5xx** | Server or intermediary encountered a problem | `500`, `502`, `503`, `504` | Could it be transient? Was the request already processed by the backend? Is retry safe? |

Examples to remember:

- **`200 OK`:** the request succeeded and the response may contain a data representation; data validity still needs to be checked.
- **`201 Created`:** a resource was created; `Location` may point to the new resource. Do not ignore this header just because the body already includes an ID.
- **`202 Accepted`:** the server accepted the request for processing, but the work **may not be complete yet**. You must rely on the API contract to know how to check progress or retrieve the result.
- **`204 No Content`:** succeeded with **no response content**; do not attempt to parse an empty JSON body.
- **`206 Partial Content`:** returns only part of the content, usually accompanied by `Content-Range`; do not assume you have the entire file.
- **`304 Not Modified`:** response to a conditional request; **contains no resource body**. The client reuses the cached representation according to appropriate HTTP rules.
- **`401 Unauthorized`:** typically related to authentication; `WWW-Authenticate` may specify an authentication challenge. `403 Forbidden` indicates the server refuses access, whether credentials were provided or not.
- **`404 Not Found`:** the resource was not found as represented by the server; mapping it to "does not exist" versus an integration error depends on the contract.
- **`409 Conflict`, `412 Precondition Failed`:** related to resource state and execution preconditions; do not automatically retry to overwrite.
- **`422 Unprocessable Content`:** the server understands the content but cannot process it according to the specified semantics.
- **`429 Too Many Requests`:** the server is rate limiting; read `Retry-After` if present and respect the load-limiting policy.
- **`503 Service Unavailable`:** temporarily unavailable in some cases; may include `Retry-After`, but there is no guarantee every request is safe to resend.

**Do not treat every status other than `200` as a failure.** An API may define `201`, `202`, or `204` as valid outcomes; `304` carries normal semantics in a caching lifecycle. Conversely, **do not treat every 2xx as business completion**: `202` is the clearest example.

## 4. Reading headers to make the right decision

### 4.1. Headers that directly affect client behavior

| Header | Common context | Proper usage |
| --- | --- | --- |
| `Content-Type` | Responses with a body | Choose the appropriate decoder; verify media type and charset against the contract |
| `Content-Encoding` | Compressed / encoded representation content | Process via a compatible decoder/transport; do not treat compressed bytes as raw JSON |
| `Location` | `201` or 3xx redirects | Identify the created resource or redirect URL according to the contract and security policy |
| `ETag` | Reading/updating resources | Store the validator; use with `If-None-Match` or `If-Match` when supported by the API |
| `Last-Modified` | Caching / conditional reads | Can send `If-Modified-Since` in subsequent requests |
| `Cache-Control` | Caching | Decide whether to store, reuse, or revalidate a representation |
| `Retry-After` | Common with `429`/`503`, some 3xx | Determine when to retry if the operation is safe and the time budget allows |
| `WWW-Authenticate` | `401` | Understand the required authentication mechanism; avoid blind retries with an invalid token |
| `Allow` | `405 Method Not Allowed` | Identify the methods advertised by the server for the resource |
| `Content-Range` | `206` or `416` | Identify the byte range being served or an unsatisfiable range |
| `X-Request-ID` / `traceparent` | Observability, contract-dependent | Correlate logs and traces across services |

**Not every API uses all of these headers.** Many headers depend on server conventions. Some systems use custom headers to report quotas, and you should not assume a specific name is a mandatory standard.

### 4.2. `Retry-After` must be interpreted properly

A `Retry-After` value can be:

1. **A delay in seconds** (*delay-seconds*), for example `Retry-After: 10`.
2. **An HTTP-date**, for example `Retry-After: Wed, 21 Oct 2015 07:28:00 GMT`.

This header is not always present; its value may be invalid or a timestamp already in the past. Clients should use an appropriate parser, cap the wait duration, enforce an overall deadline, and avoid retrying unsafe operations. Do not call `Integer.parseInt(...)` on every value and assume the header is always a number.

### 4.3. Headers can repeat and have distinct parsing rules

Example response:

```http
HTTP/1.1 200 OK
Cache-Control: private
Cache-Control: max-age=60
Set-Cookie: session=abc; Path=/; Secure; HttpOnly
Set-Cookie: theme=dark; Path=/; SameSite=Lax

{"ok":true}
```

`Cache-Control` uses a list-based directive syntax, whereas `Set-Cookie` lines **must not be arbitrarily merged with commas**. APIs like `allValues(...)` or `HttpHeaders.get(...)` usually return a list of **field values**, without fully parsing the internal syntax of each field. For cookies, use a cookie handler if session state management is required.

### 4.4. Redirects can change the destination and authentication context

If the response is `301`, `302`, `303`, `307`, or `308`, the client must obey the library's redirect policy and the API contract. Differences in preserving versus changing the HTTP method during redirection can affect business logic; **`307` and `308` require preserving the method when automatically redirecting**. Do not attach service A's token to every host pointed to by `Location`. If the application needs to inspect intermediate redirects accurately, you may need to disable auto-follow and handle redirects manually within allowed boundaries.

## 5. Not every response has a body

A common mistake is **always invoking the JSON parser**, then treating an "unexpected end of input" error as a broken API. In practice, valid responses exist that have no body.

| Scenario | Should a body be expected? | How to handle |
| --- | --- | --- |
| `204 No Content` | No | Return a success outcome without a payload |
| `205 Reset Content` | Must not generate response content | Handle success and reset UI state if meaningful |
| `304 Not Modified` | No | Reuse cached representation when conditions are met |
| `HEAD` request | No response content, even though metadata describes the representation | Use status and headers; do not parse body |
| `202 Accepted` | May or may not have one | Read tracking info if defined by contract; do not assume the task is done |
| `200 OK` | Depends on contract/method | Do not assume JSON is always present; detect missing required data |
| `206 Partial Content` | Contains the corresponding partial content | Check the range; do not treat it as the complete content |

For a successful response with an empty body that violates the contract, record a **data or API contract error**. For statuses that disallow a body, do not force the decoder to run and report a misleading error.

### 5.1. Combining `201 Location` with the returned content

A resource-creation API might return:

```http
HTTP/1.1 201 Created
Location: /v1/orders/OD-123
ETag: "order-v1"
Content-Type: application/json

{"id":"OD-123","state":"CREATED"}
```

If the system needs to track the latest state, it can store `Location` or the ID specified by the contract. If conditional updates are needed, store `ETag`. **Do not merge data from two conflicting sources without checking:** if the body reports ID A while `Location` points to ID B, handle it as a contract discrepancy.

### 5.2. `202 Accepted` and background tasks

For example, a report-export API returns `202` with a tracking URL:

```http
HTTP/1.1 202 Accepted
Location: /v1/jobs/JOB-42
Content-Type: application/json

{"jobId":"JOB-42","state":"QUEUED"}
```

This only indicates that the request was accepted for processing. The API may provide a `GET /v1/jobs/JOB-42` endpoint or a webhook to obtain the result; you must read the **API contract** to know the right mechanism. Do not mark the report as completed merely because you received a 2xx.

## 6. Data bodies differ from error bodies

Many APIs return JSON for both success and error responses, but **the schemas usually differ**:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
X-Request-ID: req-7b12

{
  "type": "https://errors.example.com/invalid-quantity",
  "title": "Invalid quantity",
  "status": 422,
  "detail": "Quantity must be greater than zero",
  "instance": "/v1/orders/requests/req-7b12"
}
```

`application/problem+json` is the media type for **Problem Details** (defined in RFC 9457). Common fields include `type`, `title`, `status`, `detail`, and `instance`; an API may add documented extension fields. **Not every API uses Problem Details**: another server may use custom JSON, short plain text, proxy-generated HTML pages, or an empty body.

For the integration layer:

- Read the **HTTP status from the response** as the protocol outcome. The `status` field inside a Problem Details body is advisory metadata; if they conflict, record a contract error instead of blindly trusting the body.
- Check `Content-Type` before choosing a decoder; support the error formats published by the API.
- Do not let an error-body parsing failure **mask** the actual HTTP status. You can record details like "HTTP 422 + invalid error body" for diagnostics.
- Do not display the raw `detail` from an external service directly to users if it might contain sensitive data; map it to an appropriate message.
- Cap the size of error bodies before putting them into logs, metrics, or exceptions.

### 6.1. "HTTP success" can still be a business error

Example `200 OK` with payload:

```json
{
  "sku": "SKU-42",
  "available": -5
}
```

If the business contract requires `available` to be non-negative, this data cannot be used even though the response is `200` and JSON parsing succeeded. Errors can occur at the **data**, **schema**, or **business domain rule** layers. Validate these layers before returning a DTO to the application.

## 7. Distinguishing four outcome groups of an HTTP call

```mermaid
flowchart TD
    A["Send request"] --> B{"Received a complete HTTP response?"}
    B -->|No| N["Network / TLS / timeout / truncated body error"]
    B -->|Yes| C{"Are status and headers valid per contract?"}
    C -->|No| H["HTTP / protocol contract error"]
    C -->|Yes| D{"Is the expected body valid?"}
    D -->|No| P["Decode / schema error"]
    D -->|Yes| E{"Does data satisfy business rules?"}
    E -->|No| V["Business error"]
    E -->|Yes| S["Success outcome"]
```

| Scenario type | What is observed? | Examples | Handling approach |
| --- | --- | --- | --- |
| **HTTP result per contract** | Valid status, headers, and body if required | `200` with DTO, `204` no body, `304` with cache | Return an outcome matching the status semantics |
| **HTTP error returned** | Received 4xx/5xx status, possibly with an error body | `404`, `429`, `503` | Map error category, read supporting headers and retry policy |
| **Transport failure** | No usable complete HTTP response | DNS failure, TLS handshake failure, connection reset, timeout, truncated body | Report transport error; do not fabricate a server-sent `500` status |
| **Decode/contract/business error** | Response may be 2xx but the body is wrong | `200` returning HTML instead of JSON, missing required field | Report decode/contract error; do not mark the business action successful |

The boundary between "received a response" and "finished reading the body" is critical. A streaming client may receive **status `200` and headers first**, then fail while reading the body. In that case, a status exists, yet **the business outcome is incomplete**. Do not treat a response as successful solely because a 2xx status was observed.

### 7.1. A timeout does not prove the server did not process the request

Suppose the client sends `POST /payments` and hits a read timeout. The server may have already created the payment, while the response was lost. If the client automatically retries as a brand-new request, it could charge twice.

**Retry decisions must consider idempotency and the API contract**: for instance, whether the server supports `Idempotency-Key` for the same transaction or provides a status-query endpoint. Receiving `503` or experiencing a timeout is merely **technical evidence**; it is not enough on its own to decide to resend an operation with side effects.

## 8. Hands-on JDK `HttpClient`: reading all three parts

JDK `java.net.http.HttpClient` (Java 11+) lets you obtain an `HttpResponse<T>` containing `statusCode()`, `headers()`, `body()`, and `version()`. One important characteristic: **4xx/5xx statuses generally do not cause `send()` to throw an exception automatically**. The client still returns an `HttpResponse` so the application can classify it explicitly.

The example below illustrates a request checking an order's version; the URI is a placeholder address, not a real endpoint:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Optional;

public final class ReadFullResponse {
    private static final HttpClient CLIENT = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public static void main(String[] args)
            throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(
                        "https://api.example.com/v1/orders/OD-123"))
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response = CLIENT.send(
                request, HttpResponse.BodyHandlers.ofString());

        int status = response.statusCode();
        Optional<String> contentType =
                response.headers().firstValue("Content-Type");
        Optional<String> etag =
                response.headers().firstValue("ETag");
        Optional<String> requestId =
                response.headers().firstValue("X-Request-ID");

        System.out.println("HTTP status = " + status);
        System.out.println("HTTP version = " + response.version());
        System.out.println("Content-Type = " + contentType.orElse("(none)"));
        System.out.println("ETag = " + etag.orElse("(none)"));
        System.out.println("Request ID = " + requestId.orElse("(none)"));

        if (status == 200) {
            // Illustrative only: production must validate media type,
            // parse JSON into a DTO, and validate schema.
            String rawJson = response.body();
            System.out.println("Received characters = " + rawJson.length());
        } else if (status == 204) {
            System.out.println("Success, no body");
        } else if (status == 404) {
            System.out.println("Order does not exist per API contract");
        } else if (status == 429 || status == 503) {
            String retryAfter = response.headers()
                    .firstValue("Retry-After").orElse("(none)");
            System.out.println("Server hint Retry-After = " + retryAfter);
            // Do not auto-retry yet: evaluate idempotency and deadline.
        } else {
            System.out.println("HTTP status to classify = " + status);
        }
    }
}
```

Practical points:

- `statusCode()` is the status code of the actual response received.
- `headers().firstValue(name)` returns `Optional<String>`; header names are case-insensitive. Use `allValues(name)` when you need to preserve multiple values of the same field.
- `body()` returns the type `T` chosen via `BodyHandler<T>`. Here `ofString()` reads the body as a string; it **does not automatically validate JSON or business rules**.
- `version()` reflects the actual HTTP version used for the response; it does not replace reading the status.
- `IOException` can represent network/read errors; `InterruptedException` signals thread interruption. If caught instead of propagated, `InterruptedException` requires restoring the interrupt flag.

**Limitations of the example:** `BodyHandlers.ofString()` buffers the entire body into memory. For large or untrusted bodies, use an appropriate streaming/body handler, bound byte counts, and manage resources properly. This example also prints only the **string length**, avoiding logging raw bodies or tokens directly.

### 8.1. Reading the body as bytes when content is non-text

For files or binary content, you can choose:

```java
HttpResponse<byte[]> response = CLIENT.send(
        request, HttpResponse.BodyHandlers.ofByteArray());

int status = response.statusCode();
byte[] data = response.body();
```

`ofByteArray()` still holds the entire body in memory. For large files, use an appropriate stream/file body handler, write the file only after validating status and headers, and handle failed downloads and partial file cleanup. Do not use `new String(data)` to read images/PDFs or ignore `Content-Encoding`, `Content-Range`, and size limits.

## 9. Spring `RestClient`: choosing DTO, `ResponseEntity`, or `exchange`?

Spring `RestClient` (Spring Framework 6.1+) is a synchronous client. It offers multiple levels of access to the result, each suited to a different purpose.

| Reading method | What do you get? | Notes |
| --- | --- | --- |
| `retrieve().body(Order.class)` | Converted DTO | Does not directly expose status/headers; handles 4xx/5xx via default error handling |
| `retrieve().toEntity(Order.class)` | `ResponseEntity<Order>` containing status, headers, and body | Convenient for successful responses needing metadata; 4xx/5xx still default to errors |
| `retrieve().onStatus(...)` | Error status classification policy | Used when mapping error responses to custom exceptions or error types |
| `exchange((request, response) -> ...)` | Access to the raw response and full control over handling | Does not automatically apply `retrieve()` status handlers; must check status and read body explicitly |

### 9.1. Reading a successful response together with headers

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestClient;

RestClient restClient = RestClient.create("https://api.example.com");

ResponseEntity<Order> response = restClient.get()
        .uri("/v1/orders/{id}", "OD-123")
        .retrieve()
        .toEntity(Order.class);

int status = response.getStatusCode().value();
String etag = response.getHeaders().getETag();
Order order = response.getBody();

// record Order(String id, String state) {} // Java 16+
```

`Order` in the example is an application-defined DTO; `toEntity(Order.class)` reads the body using Spring's message converters. `getBody()` **can return `null`**, especially for responses without content. For `204`, design the return type so it does not require a placeholder `Order`.

### 9.2. Handling error-status responses manually as well

When you need to preserve **status, headers, and body** for 4xx/5xx responses to map them per the API contract, `exchange` is an option:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestClient;

RestClient restClient = RestClient.create("https://api.example.com");

ResponseEntity<byte[]> raw = restClient.get()
        .uri("/v1/orders/{id}", "OD-123")
        .exchange((request, response) -> ResponseEntity
                .status(response.getStatusCode())
                .headers(response.getHeaders())
                .body(response.getBody().readAllBytes()));

int status = raw.getStatusCode().value();
String contentType = String.valueOf(raw.getHeaders().getContentType());
byte[] payload = raw.getBody();
```

Unlike `retrieve().toEntity(...)`, **`exchange` does not use the default status handlers of `retrieve`**; the caller is responsible for handling every status. `readAllBytes()` is only reasonable for small, bounded, trusted bodies. In production, limit the amount of data read, verify the content type, and avoid buffering or logging oversized error bodies.

For structured HTTP errors, you can also use `retrieve().onStatus(...)` to read and convert the error body according to an explicit policy. Whichever approach you choose, **do not lose the status and important response metadata** when mapping to a business exception.

## 10. Spring `WebClient`: reading full responses in reactive streams

In WebFlux, `WebClient` typically returns `Mono<T>` or `Flux<T>`. Like `RestClient`, `retrieve().bodyToMono(...)` is convenient when only the success body is needed; it **emits errors by default for 4xx/5xx responses** according to WebClient's mechanism.

If you want status and headers for successful responses:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.create("https://api.example.com");

Mono<ResponseEntity<Order>> result = webClient.get()
        .uri("/v1/orders/{id}", "OD-123")
        .retrieve()
        .toEntity(Order.class);

// Order DTO defined by the application.
```

If you need to **handle 4xx/5xx statuses yourself**, use `exchangeToMono(...)` to access `ClientResponse`:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.create("https://api.example.com");

Mono<ResponseEntity<String>> rawResponse = webClient.get()
        .uri("/v1/orders/{id}", "OD-123")
        .exchangeToMono(response -> response.toEntity(String.class));

Mono<String> classified = rawResponse.map(entity -> {
    int status = entity.getStatusCode().value();
    String requestId = entity.getHeaders().getFirst("X-Request-ID");
    String body = entity.getBody(); // May be null for empty responses.

    if (status == 204) {
        return "SUCCESS_WITHOUT_BODY";
    }
    if (status >= 200 && status < 300) {
        return "SUCCESS_HTTP_" + status;
    }
    return "ERROR_HTTP_" + status + "_REQUEST_" + requestId;
});
```

The example uses string results to illustrate **response classification**; a production adapter should return structured result/exception types while validating the body and contract. Do not log bodies or request IDs indiscriminately; `requestId` in the example may be absent.

**Body management in reactive pipelines is critical.** `exchangeToMono`/`exchangeToFlux` provides better resource management than obtaining a `ClientResponse` and forgetting the body. In the example, `response.toEntity(String.class)` consumes the body. If you write a branch that only reads the status and discards the body, ensure you release/consume the response using the library API so connections and buffers are not leaked. Do not call `block()` arbitrarily on the WebFlux event loop; return a `Mono` so the framework or caller manages subscription, cancellation, and errors.

### 10.1. Classifying errors without masking network failures

With `retrieve()`, an HTTP 4xx/5xx can be represented by `WebClientResponseException`, which holds status, headers, and response data when collected by the library. Connection/timeout failures usually belong to a different category (such as `WebClientRequestException` or its underlying cause). **Do not coerce everything into "server returned 500"** when the server never sent a status.

With `exchangeToMono(...)`, you define the status classification rules, yet network errors while receiving headers/body can still fail the `Mono`. Handle transport error signals and decode error signals separately according to the application's needs.

## 11. From raw response to a typed business result

A well-designed client layer does not necessarily expose `HttpResponse` directly to every service. However, it **must read enough information to map accurately**.

For example, an inventory lookup contract might specify:

| Response | Adapter interpretation | Output to business layer |
| --- | --- | --- |
| `200` + schema-valid JSON | Inventory found | `StockFound(quantity)` |
| `404` + error code `SKU_NOT_FOUND` | SKU does not exist | `StockNotFound` |
| `429` + `Retry-After` | Rate limited | `RateLimited(retryHint)` |
| `503` | API unavailable | `UpstreamUnavailable` |
| `200` + schema-invalid JSON | Response contract mismatch | `InvalidUpstreamPayload` |
| Timeout or TLS error | No complete HTTP response | `TransportFailure` |

These are **illustrative type names**, not built-in JDK/Spring classes. An application may choose a `Result` type, sealed interface, exception hierarchy, or error DTO depending on its style. What matters is not conflating "not found" with "API unresponsive," and not conflating "status 200" with "usable data."

### 11.1. What information should an error retain?

An error at the integration boundary should normally retain sufficient **permitted** diagnostic details:

- Target system name and operation called (excluding tokens and sensitive data).
- **HTTP status if present**, or **transport/decode failure category** if absent.
- Business error code from the API if supported by the contract; do not treat free-form messages as stable error codes.
- Correlation/trace ID from the request or response for cross-service log lookup.
- Whether retrying is permitted according to **defined rules**, rather than inferring solely from 5xx.

Do not retain the entire error body in exceptions or logs if it could contain PII, tokens, or large payloads. Truncate or redact sensitive data in accordance with observability policies.

## 12. Body decoding must rely on media type, limits, and lifecycle

### 12.1. `Content-Type` and decoders

An API promises JSON but returns:

```http
HTTP/1.1 200 OK
Content-Type: text/html

<html><body>Proxy login required</body></html>
```

If you only grab the body and try to parse it as `Order`, the application gets a confusing JSON error. Reading both status **and `Content-Type`** helps identify a non-conforming response (potentially from a gateway/proxy). You must also inspect media types such as `application/problem+json` or `+json` subtypes per the contract, rather than assuming only `application/json` exists.

### 12.2. Size limits and body types

Not every body belongs in RAM:

- **Small JSON:** can be read as string/DTO, while enforcing size limits and schema validation.
- **Large files:** use streaming or controlled file writes, verifying length/range/signatures if required by the contract.
- **Server-Sent Events / event streams:** read as a stream and maintain proper cancellation and timeouts; do not wait for "the entire body" of a long-lived stream.
- **Error bodies from external systems:** may be very long HTML or untrusted content; keep only what is needed for classification and monitoring.

`Content-Length` is not always present, and the byte count on the wire does not necessarily equal the decoded string length or uncompressed byte count. `Content-Encoding`, chunked transfer (in HTTP/1.1), streaming, and HTTP/2 framing all affect how data arrives. Do not rely solely on `Content-Length` to conclude that a body was decoded properly.

### 12.3. Consuming/releasing the body for connection reuse

A response with a body that the adapter **does not read or release properly** can hold onto resources and hurt connection pooling. With the JDK client, choose the appropriate `BodyHandler` and close the stream if receiving an `InputStream`. With Spring `RestClient`, read the response within the `exchange` lifecycle properly; with `WebClient`, use APIs that handle consumption/release or follow `ClientResponse` rules. The goal is **no connection/buffer leaks** on error statuses or branches that do not need the payload.

## 13. Caching, ETag, and `304` responses

Consider two consecutive requests:

```http
GET /v1/products/SKU-42 HTTP/1.1
Host: catalog.example.com
Accept: application/json
```

The server returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "sku42-v3"
Cache-Control: private, max-age=60

{"sku":"SKU-42","name":"Insulated flask"}
```

When revalidating the representation, the client can send:

```http
GET /v1/products/SKU-42 HTTP/1.1
Host: catalog.example.com
If-None-Match: "sku42-v3"
```

If unchanged, the server may return:

```http
HTTP/1.1 304 Not Modified
ETag: "sku42-v3"
Cache-Control: private, max-age=60
```

Here, `304` **does not contain the product's JSON**. The client must have a valid stored representation to reuse according to HTTP caching rules. Without a cached copy, `304` does not provide enough data to construct `Product`. If using an automatic HTTP caching library, understand which layer manages the cache so you do not attempt to decode an empty response again.

## 14. Observability and authentication in response handling

### 14.1. Metrics worth measuring

HTTP call observability should distinguish:

- **Total** call duration and **per-attempt** duration when retries occur.
- Request counts by target system, normalized route, method, and **actual status received**.
- Counts of DNS/TLS/connection/timeout/body-read errors **without a status**, separated from HTTP 4xx/5xx errors.
- Counts of parse/schema errors, oversized bodies, and responses failing business rules.
- Retry rates and `429`/`503` responses; use `Retry-After` to analyze load throttling.

Do not use full URLs, user IDs, tokens, or request IDs as high-cardinality metric labels. You may record request IDs in logs/traces under appropriate policies; never log entire error bodies automatically.

### 14.2. Responses may require authentication actions

A `401` with `WWW-Authenticate` may indicate missing or expired credentials. Token refresh mechanisms must live in the auth layer according to policy, avoiding infinite loops when refresh fails. A `403` may indicate a genuine lack of permissions that cannot be fixed merely by resending. When redirecting to another target, never pass tokens indiscriminately along `Location`.

## 15. Testing matrix for status, headers, and body

Use an HTTP test server capable of returning scripted responses, introducing delays, or dropping connections. Test **the outcome returned by the adapter**, not merely whether a function can parse JSON.

| Scenario | Response / fault | Expected behavior from the HTTP integration client |
| --- | --- | --- |
| Successful read | `200` + valid JSON | Parse DTO, validate schema, return expected result |
| Schema-invalid data | `200` + JSON missing required field | Report contract error; do not return an invalid partial DTO |
| Wrong media type | `200` + `text/html` instead of JSON | Detect contract mismatch; do not mask error by returning null |
| Resource creation | `201` + `Location` and ETag | Return/store required metadata along with the result |
| Incomplete task | `202` + job ID | Return accepted status; do not mark done |
| No content | `204` | Success without body; do not parse JSON |
| Partial content | `206` + `Content-Range` | Recognize range; do not treat as complete file |
| Valid cache | `304` after `If-None-Match` | Reuse appropriate cached representation; do not parse empty body |
| Resource not found | `404` + error code | Map to NotFound per contract |
| Invalid credentials | `401` + `WWW-Authenticate` | Propagate appropriate auth error; no infinite retry |
| ETag conflict | `412` | Preserve conflict state; do not overwrite unconditionally |
| Rate limited | `429` + `Retry-After: 10` | Parse hint; decide bounded retry |
| Temporary backend error | `503` + error body | Preserve status and error code; retry only when safe |
| Truncated body | `200` received then connection drops mid-body | Report data reception error; do not treat as complete |
| Connection lost before headers | TCP reset / DNS failure / TLS error | Classify as transport; do not fabricate a status |
| Very large response | Body exceeds application threshold | Stop/bound processing and release resources |
| Multi-value header | Two `Set-Cookie` lines | Preserve each value; do not merge into one invalid cookie |
| Cross-host redirect | `302` + `Location` to another host | Follow redirect policy; do not leak tokens |

In addition to a test server, you can test **error-mapping rules** at the unit level using simulated responses. End-to-end tests against a real API help verify the contract, gateway, and SSL/proxy configuration, but usually cannot reliably reproduce all network faults, so they do not replace controlled tests.

## 16. Implementation checklist for each endpoint

Before shipping an HTTP client to production, answer:

1. **Which success statuses are accepted?** Only `200`, or also `201`, `202`, `204`, and `206` per the contract?
2. **Are there special statuses with no body?** Such as `204`, `304`, `HEAD`, `205`.
3. **Which headers must be read?** `Location`, `ETag`, `Retry-After`, `Content-Type`, `WWW-Authenticate`, or custom metadata?
4. **What schema does the error body follow?** Problem Details, custom format, plain text, HTML, or empty? Is there a size limit?
5. **Who decodes and validates the body?** Are JSON parse errors, missing fields, and business-rule violations distinguished?
6. **What if there is no response or the body is truncated?** What error type is returned upstream; is the business state certain?
7. **Is retry truly safe?** Are there an idempotency key, backoff, deadline, and attempt limit?
8. **Have body consumption and resource release been tested?** Especially with streaming, error statuses, and cancellation?
9. **Is observability sufficient?** Are HTTP statuses separated from transport errors; do logs/traces suffice for troubleshooting without exposing sensitive data?

## 17. Common misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "Getting a DTO means the entire response has been handled." | You must inspect status, headers, validate the body, and check business rules. |
| "Every 2xx has a JSON body." | `204`/`205` have no body; `202` may not be finished; `206` is only partial. |
| "Any status other than 200 is an error." | `201`/`202`/`204`/`206`/`304` have valid contextual meanings. |
| "Every HTTP error causes JDK `send()` to throw an exception." | `404`/`503` responses can still be returned; you must check `statusCode()`. |
| "Spring `retrieve()` always lets you read 4xx/5xx like a normal body." | By default `RestClient`/`WebClient` handle error statuses as errors; use status handlers or `exchange` APIs as appropriate. |
| "`Retry-After` is always a number of seconds." | It can be delay-seconds or an HTTP-date, and it may be absent. |
| "Receiving 200 headers means the download succeeded." | Reading the body can still fail or be truncated mid-stream. |
| "A timeout means the server did not execute the POST." | The server may have processed it; verify state or use idempotency. |
| "An error body is always valid JSON." | It can be Problem Details, a custom format, HTML, plain text, or empty. |
| "Logging the entire response for debugging is always safe." | Bodies and headers can contain sensitive data; bound and redact data. |

## 18. Summary

An HTTP response is **a trio of status, headers, and body**. The status tells how the server handled the request at the HTTP level; headers specify how to interpret the data and what to do next; the body may contain data, error details, or nothing at all. Extracting only a DTO easily loses `Location`, `ETag`, `Retry-After`, error codes, and distinctions between statuses that share the same body type.

**JDK `HttpClient`** provides `HttpResponse` to read all three parts directly; **Spring `RestClient`** offers `ResponseEntity`, status handlers, and `exchange`; **Spring `WebClient`** provides `ResponseEntity` inside a `Mono` and `exchangeToMono` for custom response policies. Regardless of the tool, distinguish HTTP errors, network errors, decoding errors, and business errors; manage bodies and connection lifecycles; retry only when safe; and test complete responses rather than merely checking that JSON parsed cleanly.
