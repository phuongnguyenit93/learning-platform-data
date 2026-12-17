# exchange for Controlling Responses and Differences from retrieve

## 1. Context: an HTTP response is more than just a DTO

Suppose the Ordering service calls the Inventory API and needs to decide whether to continue processing an order. The API may return:

- `200 OK` with JSON stock quantity and an `ETag` header;
- `204 No Content` for an operation without a payload;
- `404 Not Found`, interpreted by the API contract as the product SKU not existing;
- `429 Too Many Requests` accompanied by `Retry-After` to suggest delaying;
- `503 Service Unavailable` with an error description body from a gateway;
- DNS, TLS, or timeout errors **without a complete HTTP response**.

If every call simply uses `.retrieve().body(Stock.class)`, the code is very concise, yet may not preserve enough **status**, **headers**, and **error body** to make decisions. Conversely, reading raw responses manually at every endpoint increases the burden of error handling, decoding, and resource management.

This lesson belongs to the **Spring RestClient** chapter of the **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`** module, serving the goal of designing reliable HTTP clients in integration applications: URIs, headers, methods, responses, authentication, timeouts, retries, connection management, observability, and abnormal network testing.

The direct topic is **`exchange` for controlling responses and differences from `retrieve`**. After this lesson, you will be able to:

1. Choose `retrieve()`, `retrieve().toEntity(...)`, `onStatus(...)`, or `exchange(...)` based on the endpoint's requirements.
2. Understand `retrieve`'s **default status handler** mechanism and why `exchange` **does not automatically apply** those handlers.
3. Inspect status, headers, and body and convert them into typed business outcomes, including HTTP error cases.
4. Bound bodies, maintain proper response lifecycles, and avoid losing transport or decoding errors.
5. Design tests for `200`, `201`, `202`, `204`, `304`, `404`, `429`, `503`, timeouts, and abnormal bodies.

> **Scope:** `RestClient` was introduced in **Spring Framework 6.1** and is a **synchronous** HTTP client API with a fluent style. Examples use Java 17+ and common Spring Framework 6.1+ APIs. When implementing, verify the project's Spring version and request factory; extension details may vary by version.

## 2. Two response-handling paths in RestClient

```mermaid
flowchart TD
    A["RestClient: GET/POST/PUT/..."] --> B{"Choose how to receive response"}
    B -->|retrieve| C["ResponseSpec"]
    C --> D["retrieve status handlers"]
    D --> E["Message converter: body / ResponseEntity"]
    E --> F["DTO or exception per policy"]
    B -->|exchange| G["ExchangeFunction: request + raw response"]
    G --> H["Application manually reads status, headers, body"]
    H --> I["Result or exception per custom contract"]
```

| Call style | Result received | Default 4xx/5xx | Application's responsibility |
| --- | --- | --- | --- |
| `retrieve().body(Stock.class)` | DTO or `null` depending on body | Spring raises error via default status handler | Define DTO/schema and handle exceptions |
| `retrieve().toEntity(Stock.class)` | `ResponseEntity<Stock>` containing status, headers, body | Still applies default status handler | Use metadata of successful response |
| `retrieve().toBodilessEntity()` | `ResponseEntity<Void>` | Still applies default status handler | Handle endpoints needing no body |
| `retrieve().onStatus(...).body(...)` | DTO with customized error rules | Follows custom handler and remaining handlers | Decide which error statuses require special mapping |
| `exchange((request, response) -> ...)` | Any type returned by callback | **Does not automatically apply `retrieve`'s status handlers** | Classify **every** status, read body, and manage resources properly inside callback |

**Pragmatic rule:** start with `retrieve` when a DTO is needed and standard error rules are acceptable. Switch to `exchange` when **business decisions depend directly on a combination of status + headers + body**, or when you want to receive and interpret HTTP error responses as well without letting status handlers convert them beforehand.

Do not choose `exchange` just because you want to read `ETag` on a `200` call; `retrieve().toEntity(...)` already provides status, headers, and body for that case.

## 3. What does `retrieve()` do?

A synchronous call typically follows this structure:

```java
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

RestClient client = RestClient.builder()
        .baseUrl("https://inventory.example.com")
        .build();

Stock stock = client.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .body(Stock.class);

record Stock(String sku, int available) {}
```

The example URL is illustrative only. Conceptual steps:

1. `RestClient` builds the request using URI, method, headers, and request factory.
2. The transport sends the request and reads the response from the server/gateway.
3. `retrieve()` provides a `ResponseSpec`; when a terminal method such as `body(...)` is called, Spring handles the status according to policy.
4. If the status is accepted, a matching **`HttpMessageConverter`** decodes the body into `Stock` based on the media type.
5. If the status is treated as an error, a status handler can throw an exception **before returning a `Stock`**.

**Important point:** `retrieve()` does not automatically turn every 2xx response into a valid DTO. For example, `204` can cause `body(...)` to return `null` because there is no content; `202` only indicates the work was accepted, not that the business task is complete. Schema/validation must still be handled.

### 3.1. Default HTTP error handling

Without custom status handlers, `retrieve` generally treats **4xx** and **5xx** as errors; Spring creates an exception in the `RestClientResponseException` family (such as `HttpClientErrorException` / `HttpServerErrorException` variants as applicable), which may contain:

- The actual HTTP status received;
- Response headers;
- Bytes or text of the error body as available;
- Additional exception details.

For **connection, DNS, TLS, or socket timeout** errors where no complete HTTP response was received, the exception belongs to another access/transport group; do not fabricate an HTTP status for them.

## 4. `toEntity`: receiving metadata while still using retrieve

If the Inventory API returns `200` with JSON and `ETag`, `toEntity` may suffice:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestClient;

RestClient client = RestClient.create(
        "https://inventory.example.com");

ResponseEntity<Stock> entity = client.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .retrieve()
        .toEntity(Stock.class);

int status = entity.getStatusCode().value();
String etag = entity.getHeaders().getETag();
Stock body = entity.getBody();  // May be null.
```

The snippet assumes `Stock` is already declared. Benefits:

- Provides status, headers, and body of a **successfully handled response**.
- Still leverages Spring's message converters.
- Avoids writing body parsers or directly managing response input streams.

However, **`toEntity(...)` does not disable default status handlers**. On `404` or `503`, you normally get an exception instead of `ResponseEntity<Stock>`. If the goal is to treat `404` as a normal business outcome branch, use `onStatus` or `exchange` per contract.

### 4.1. Bodiless endpoints

```java
ResponseEntity<Void> result = client.delete()
        .uri("/v1/reservations/{id}", "R-42")
        .retrieve()
        .toBodilessEntity();

if (result.getStatusCode().value() == 204) {
    // Deleted successfully, do not parse empty JSON.
}
```

With `204 No Content`, output design should not fabricate a dummy DTO. With `202 Accepted`, the request was accepted for processing but may not yet be complete; if the endpoint supports a job URL/ID, read it per the specific contract.

## 5. `onStatus`: changing how a status is handled while keeping retrieve

When most responses use a standard DTO, yet specific statuses require different mapping, `ResponseSpec.onStatus(...)` keeps the `retrieve` model:

```java
import java.util.NoSuchElementException;
import org.springframework.web.client.RestClient;

RestClient client = RestClient.create(
        "https://inventory.example.com");

Stock stock = client.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .retrieve()
        .onStatus(
                status -> status.value() == 404,
                (request, response) -> {
                    throw new NoSuchElementException(
                            "SKU missing per Inventory contract");
                })
        .body(Stock.class);
```

Here `404` is converted into the chosen business exception. Other 4xx/5xx codes still go through the remaining matching handlers, including defaults if not handled earlier.

**Three things to remember:**

1. `onStatus` specifies a **handler for a status condition**; it does not directly expose the entire raw response as a return value.
2. If the handler **returns normally without throwing an exception**, the `retrieve` chain may continue reading the body as `Stock.class`. If `404` returns an error body with a different schema, "ignoring the error" does not automatically produce a proper `Optional.empty()`.
3. Handlers registered on the builder and on the request follow precedence rules; when multiple handlers can match, verify the configured policy rather than registering arbitrary overlapping handlers.

For requirements like **404 → NotFound result, 429 → RateLimited(retry hint), 200 → Found DTO**, `exchange` generally expresses multi-branch flow more clearly than trying to use `onStatus` to ignore statuses and force every body into the same DTO.

## 6. What control does `exchange()` provide?

`exchange` accepts a callback receiving the **request** and **raw response**. The callback decides the final return type:

```java
import org.springframework.web.client.RestClient;

RestClient client = RestClient.create(
        "https://inventory.example.com");

int status = client.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .exchange((request, response) ->
                response.getStatusCode().value());
```

The return value is an `int`. Unlike `retrieve().body(Stock.class)`, Spring **does not automatically decode the response into `Stock`** inside this callback. If returning a DTO is desired, the application must invoke appropriate conversion or construct its return type from the read data.

### 6.1. Most important difference: status handlers do not run

In `exchange(...)`, **status handlers associated with `retrieve()`**, including default handlers and those registered via `defaultStatusHandler` for the retrieve mechanism, **are not automatically applied**.

For example, if the upstream returns:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{"title":"Stock not found","status":404}
```

Then the `exchange` callback still gets the chance to read `response.getStatusCode().value() == 404` and `response.getBody()` to return `StockNotFound` per contract. It **is not automatically converted into a business error object**; if the callback merely reads the body without checking status, the application could mistake an error body for success data.

**Conclusion:** using `exchange` means **gaining more control while taking on more responsibility**. No automatic status handler rescues you from overlooking `401`, `403`, `429`, or `503`.

### 6.2. Request and response inside the callback

Inside the callback:

- `request.getURI()`, `request.getMethod()`, and `request.getHeaders()` allow inspecting the **constructed request**.
- `response.getStatusCode()` gives the actual HTTP status received.
- `response.getHeaders()` gives response metadata such as `Content-Type`, `ETag`, `Retry-After`, `Location`.
- `response.getBody()` gives an **`InputStream`** (in the blocking API) that may only be readable once.

Read necessary information and **complete body consumption inside the callback**. Do not return `ClientHttpResponse`/`InputStream` for arbitrary use outside, because response lifecycle is managed by the execution layer and may be closed once the callback finishes.

## 7. `exchange` example: returning full status, headers, and body

Here is a Java 17+ example with a **maximum 64 KiB error/body limit**. It uses `ResponseEntity<byte[]>` to preserve status/headers/body after the callback completes; suited for small adapter responses. In production, separate limits should be defined per data type according to the contract.

```java
import java.io.IOException;
import java.io.InputStream;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestClient;

public final class RawStockClient {
    private static final int MAX_BODY_BYTES = 64 * 1024;
    private final RestClient client;

    public RawStockClient(RestClient client) {
        this.client = client;
    }

    public ResponseEntity<byte[]> fetch(String sku) {
        return client.get()
                .uri("/v1/stocks/{sku}", sku)
                .accept(MediaType.APPLICATION_JSON)
                .exchange((request, response) -> {
                    int status = response.getStatusCode().value();

                    // Do not parse empty bodies as JSON.
                    byte[] bytes = status == 204 || status == 304
                            ? new byte[0]
                            : readLimited(
                                    response.getBody(), MAX_BODY_BYTES);

                    return ResponseEntity
                            .status(response.getStatusCode())
                            .headers(response.getHeaders())
                            .body(bytes);
                });
    }

    private static byte[] readLimited(InputStream body, int maxBytes)
            throws IOException {
        byte[] bytes = body.readNBytes(maxBytes + 1);
        if (bytes.length > maxBytes) {
            throw new IOException(
                    "Response exceeded limit of " + maxBytes + " bytes");
        }
        return bytes;
    }
}
```

How to construct and call it:

```java
RestClient restClient = RestClient.builder()
        .baseUrl("https://inventory.example.com")
        .build();

RawStockClient gateway = new RawStockClient(restClient);
ResponseEntity<byte[]> raw = gateway.fetch("SKU-42");

System.out.println("Status: " + raw.getStatusCode().value());
System.out.println("ETag: " + raw.getHeaders().getETag());
System.out.println("Body length: "
        + (raw.getBody() == null ? 0 : raw.getBody().length));
```

**Things to observe:**

1. If the upstream returns `404` or `503` and the transport receives the response, `exchange` can **return a `ResponseEntity<byte[]>` carrying that status** without `retrieve` throwing a status error automatically.
2. `ResponseEntity` stores **the status value, headers, and already-read bytes**, without keeping an `InputStream` open past the callback.
3. `readNBytes(maxBytes + 1)` only means "read at most up to the requested threshold to detect overflow"; **it does not prove the body is valid, JSON matches schema, or the server completed the business operation**.
4. For protocol-bodiless responses like `204`/`304`, do not attempt to parse empty JSON.
5. `MAX_BODY_BYTES` is a reasonable limit example for small responses; **do not apply it mechanically to large file downloads or unbounded streams**.
6. If reading the body throws an `IOException` or exceeds the limit, the call can fail **even after receiving status 200**. That is a failure during the response consumption phase and must not be recorded as success.

### 7.1. Why not just use `readAllBytes`?

`response.getBody().readAllBytes()` is concise, yet imposes no application-side size limit. A gateway error returning megabytes of HTML or a server sending abnormal data can make the client consume huge amounts of RAM, especially under high concurrency. Enforce limits/streaming as needed, inspect `Content-Type`, and do not blindly trust `Content-Length` since the header may be absent or wrong.

The snippet above illustrates **reading a small full body**. When streaming, design lifecycle, byte limits, cancellation, and download duration separately; do not pass `InputStream` out of `exchange` without a clear resource-ownership strategy.

## 8. Classifying responses into typed business results

A good adapter does not necessarily expose `ResponseEntity<byte[]>` to every service. It can translate the response into **stable result types** per contract:

| HTTP response | Adapter outcome (illustrative) | What to preserve |
| --- | --- | --- |
| `200` + valid stock JSON | `Found(stock, etag)` | DTO and ETag for conditional updates |
| `204` when API permits | `SuccessWithoutBody` | Do not attempt to parse DTO |
| `404` + error code `SKU_NOT_FOUND` | `NotFound` | Do not attribute to connection failure |
| `429` + `Retry-After` | `RateLimited(retryHint)` | Hint header and retry policy |
| `503` + error body | `UpstreamUnavailable` | Status, error code, trace ID if present |
| `200` but invalid schema body | `InvalidUpstreamPayload` | Separate from HTTP error and transport |
| DNS/TCP/TLS failure | `TransportFailure` | Do not fabricate an HTTP status |

These result names are **application-defined types**, not built-in Spring classes.

Example Java record for a compact result:

```java
public record StockReply(
        int status,
        String etag,
        String retryAfter,
        byte[] body) {}
```

When `exchange` returns `StockReply`, the application can use `switch`/`if` to classify it. Crucially, **all status branches must be evaluated**: never write `return new StockReply(200, ... )` regardless of what the upstream returned. To minimize sensitive data exposure, do not automatically embed the entire error body in exceptions or logs.

### 8.1. Callback pattern mapping several statuses

```java
StockReply reply = client.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .exchange((request, response) -> {
            int status = response.getStatusCode().value();
            String etag = response.getHeaders().getETag();
            String retryAfter =
                    response.getHeaders().getFirst("Retry-After");
            byte[] bytes = status == 204 || status == 304
                    ? new byte[0]
                    : readLimited(response.getBody(), 64 * 1024);
            return new StockReply(status, etag, retryAfter, bytes);
        });
```

`readLimited(...)` is the helper from the `RawStockClient` example; if placed in another class, provide a corresponding helper. The result is still **typed raw data**, not yet a validated JSON DTO. Limits and parsers matching `Content-Type` must be applied before trusting the content.

## 9. Properly handling bodiless or incomplete-operation statuses

A common bug when switching to `exchange` is **always running the JSON parser** on every status. That is wrong for many valid responses.

| Status/method | Relevant semantics | What the callback must do |
| --- | --- | --- |
| `200 OK` | HTTP success; body per contract | Check media type and schema if body is required |
| `201 Created` | Resource created | Read `Location` and key headers; body may or may not exist |
| `202 Accepted` | Accepted for processing, **not guaranteed finished** | Return Accepted state, read job ID/URL if contract supports it |
| `204 No Content` | No content | Do not parse JSON; return bodiless outcome |
| `205 Reset Content` | Must not include response content | Do not expect a body |
| `206 Partial Content` | Partial response only | Check `Content-Range` before treating file as complete |
| `304 Not Modified` | Unchanged per conditional request | Use valid cached representation; response carries no content |
| `HEAD` request | Response has no content even though headers describe representation | Read only status/headers |
| `404 Not Found` | Depending on contract, may be business NotFound | Do not force error body into success DTO |

**Note on `304`:** you cannot simply return `NotModified` as if the client already possesses the resource. If the system **has no valid cache**, a `304` response is insufficient to build a DTO; a policy to reload or report a cache error per context is required.

## 10. Reading headers that affect decisions

An advantage of `exchange` is inspecting metadata **before deciding to read and interpret the body**:

| Header | Commonly seen on | What does the application do? |
| --- | --- | --- |
| `Content-Type` | Responses with content | Pick proper decoder; inspect JSON, Problem Details, XML, binary |
| `Content-Length` | When server knows payload size | Detect oversized payloads early if trustworthy, still bound while reading |
| `Content-Encoding` | Compressed/encoded representation | Ensure transport/decoder handles it; do not treat compressed bytes as JSON |
| `Location` | `201` or 3xx redirects | Extract resource/job/redirect target URL per contract |
| `ETag` | Caching, conditional updates | Store validator, send with `If-None-Match`/`If-Match` |
| `Cache-Control` | Caching and stale-data control | Respect appropriate cache policy |
| `Retry-After` | `429`, `503`, sometimes 3xx | Read hint and weigh backoff against deadline/idempotency |
| `WWW-Authenticate` | `401` | Interpret auth challenge; do not endlessly retry stale token |
| `Content-Range` | `206`/`416` | Verify byte range during downloads |
| `X-Request-ID` or `traceparent` | Observability per contract | Correlate logs/traces without putting random IDs in metric labels |

### 10.1. Do not treat every header as a single string

Header names are **case-insensitive**; a single name can have multiple field values. `getFirst(name)` returns the first string stored by the library, not a semantic parser of a list.

Example:

```http
Set-Cookie: sid=abc; Path=/; Secure; HttpOnly
Set-Cookie: preference=dark; Path=/; SameSite=Lax
```

Two `Set-Cookie` fields must not be arbitrarily joined into a comma-separated string. When using cookies, prefer a cookie handler/cookie jar and strictly uphold scope, `Secure`, and `SameSite` rules; do not blindly forward all cookies to subsequent requests.

### 10.2. `Retry-After` is not always a number of seconds

Servers may send:

```http
Retry-After: 10
```

or:

```http
Retry-After: Wed, 21 Oct 2015 07:28:00 GMT
```

One value is **delay-seconds**, the other is an **HTTP-date**. Parsers must support both if required by the contract, handle malformed/past values, cap wait durations, and never automatically retry side-effecting requests merely because the header is present.

## 11. Error bodies and Problem Details

An API may return error details as `application/problem+json` per **RFC 9457**:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
X-Request-ID: req-8a21

{
  "type": "https://errors.example.com/invalid-stock",
  "title": "Invalid stock request",
  "status": 422,
  "detail": "Quantity must be greater than zero",
  "instance": "/v1/stocks/requests/req-8a21"
}
```

However, **not every API/gateway uses Problem Details**. Errors may be custom JSON schemas, plain text, proxy-generated HTML pages, or empty bodies.

Inside `exchange`:

1. Read the **HTTP status from the response**, rather than treating the JSON `status` field as the sole source of truth.
2. Check `Content-Type` to pick a parser for Problem Details or a custom error schema.
3. Bound bytes read; **do not retain unbounded error bodies** attached to exceptions.
4. If parsing the error body fails, still preserve **HTTP 422 + invalid error-body** instead of losing the status.
5. Normalize stable business error codes if defined by the contract; do not rely on full `detail` strings that may change.
6. Never pass raw upstream error bodies directly out to external clients if they may contain sensitive details.

In particular, a `200` response with schema-invalid JSON is still a **contract/decoder or data error**, and cannot be treated as business success solely due to its status.

## 12. Differences in exception handling

| Symptom | With `retrieve` | With `exchange` |
| --- | --- | --- |
| `200` + valid JSON | Message converter returns DTO | Callback manually reads/parses or returns raw result |
| `404` + error JSON | Default status handler usually throws exception | Callback receives `404` and decides directly |
| `429` + `Retry-After` | Usually an exception with status/headers | Callback reads `429` and header, returns RateLimited or throws per contract |
| `503` + HTML body | Usually Spring-wrapped HTTP error | Callback inspects status/content type, decides diagnostic retention |
| DNS/TLS failure | Transport exception | **Still a transport exception**; callback has no valid response to classify |
| Body truncated mid-read | Possible decode/IO error from converter | Possible `IOException` directly inside callback |
| `204` bodiless | Body may be `null` | Callback should produce a no-content outcome |

**Important:** `exchange` does **not** mean it "swallows all exceptions". URI creation errors, request serialization failures, network/TLS/timeout failures, stream read errors, and exceptions thrown by the callback itself can still fail the call.

Choose `exchange` to **classify HTTP responses yourself**, not to hide network errors. Never fabricate `status=500` when the client received no real HTTP status.

### 12.1. Never swallow errors with a "default success" result

Anti-pattern example:

```java
// WRONG: 404, 401, 429, 503 all turn into false success.
String result = client.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .exchange((request, response) ->
                "SUCCESS");
```

If business logic subsequently assumes stock was reserved successfully, invalid orders can result. `exchange` is only appropriate when the callback enforces **explicit classification rules**.

## 13. Buffering, streaming, and ClientHttpResponse lifecycle

`RestClient.exchange(...)` passes the raw response to the callback. In most cases:

- Read status, headers, and body **inside the callback**.
- Return a **DTO**, `ResponseEntity<byte[]>`, or a stream-independent result type.
- Do not retain `ClientHttpResponse` or `InputStream` for use after the callback finishes.
- Do not prematurely close the response before reading needed data, and do not keep streams open beyond the framework-managed lifecycle.

**The normal path lets Spring manage closing the response** after the callback finishes; if using a transport directly outside `RestClient`, you must close responses per that transport's API. Do not treat returning a raw stream as a default pattern for downloading large files.

### 13.1. Do not read the body twice

`response.getBody()` is a stream. Calling:

```java
byte[] first = response.getBody().readAllBytes();
byte[] second = response.getBody().readAllBytes();
```

means the second read **does not inherently yield the content again**. With a single-use body, it may be empty or fail. If you need to parse and log the same small payload, **read at most once into a bounded buffer**, then use the saved copy for both operations; still redact before logging.

When the response is a large file or long-lived stream, design dedicated streaming handling within the callback/transport scope with proper bounds. Never use `readAllBytes()` on untrusted data.

### 13.2. Empty bodies and truncated bodies

Cases to keep distinct:

- `204` with empty body: valid, do not parse JSON.
- `200` with empty body when the contract requires JSON: **contract error**.
- `200` with valid headers but connection drops mid-body: **incomplete result**, despite seeing a success status.
- `200` with syntactically valid JSON violating business rules: **cannot return success**.

## 14. RestClient is synchronous; exchange is not like WebClient.exchangeToMono

`RestClient` is a **synchronous** client. Calling `exchange` does not make I/O non-blocking; the calling thread still executes the HTTP flow until the callback completes or fails.

| Aspect | `RestClient.exchange` | `WebClient.exchangeToMono` |
| --- | --- | --- |
| Client type | Spring synchronous HTTP client | Spring reactive HTTP client |
| Return type | Value `T` returned by callback | `Mono<T>` |
| Reading body | Via `ClientHttpResponse`/`InputStream` from request factory | Via `ClientResponse` and reactive body extractors |
| Status handling | Decided manually in callback, ignoring `retrieve` status handlers | Decided manually in reactive lambda |
| Lifecycle | Tied to synchronous callback/response lifecycle | Tied to body consumption and reactive signals/cancellation |

Do not copy `block()` onto a WebFlux request thread or mix `WebClient`'s `ClientResponse` API with `RestClient`'s `ClientHttpResponse`. Even though the two APIs have similar names, **threading, backpressure, decoding, and cancellation** differ.

When the existing system is synchronous, `RestClient.exchange` is often a clear choice for special status handling. If the application already uses reactive pipelines, consider `WebClient`/`exchangeToMono` architecturally, not merely because of the name `exchange`.

## 15. Request factory, timeouts, and choosing exchange do not change transport

`exchange` and `retrieve` are **two ways to process responses**, not two transport types. They share the built `RestClient` configuration, including:

- Base URL, URI builder, request headers, and interceptors;
- `ClientHttpRequestFactory` and underlying HTTP stack;
- TCP connections, proxy, TLS, redirects, connection pooling;
- Connect timeout, read/response timeout, and corresponding transport bounds;
- Spring message converters in the `retrieve` flow or when the application explicitly invokes appropriate conversion mechanisms.

Example configuring `RestClient` with JDK HttpClient via a request factory:

```java
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpClient jdkClient = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

JdkClientHttpRequestFactory factory =
        new JdkClientHttpRequestFactory(jdkClient);

RestClient client = RestClient.builder()
        .baseUrl("https://inventory.example.com")
        .requestFactory(factory)
        .build();
```

JDK `connectTimeout` is not the overall deadline for every request. Timeouts for response and body depend on the request factory/transport, Spring version, and corresponding configuration. Apache HttpClient 5 with `HttpComponentsClientHttpRequestFactory` can be used if pool/route limits are required; **do not configure an Apache pool and expect it to take effect while `RestClient` is using the JDK request factory**.

With `exchange`, a slow body-reading callback or a non-terminating server stream can still tie up threads and resources. Enforce an **overall business budget**, not just a single connect timeout tweak.

## 16. Interceptors, status handlers, and order of responsibilities

Some applications use interceptors to attach:

- `Authorization` or request signatures;
- `X-Request-ID` and `traceparent`;
- `Accept` headers and caller info;
- Metrics, logging, and tracing.

**An interceptor is not a status handler.** An interceptor wrapping `execution.execute(...)` can inspect the response status before `retrieve` applies error handlers, and still runs for requests using `exchange`. However, `exchange` does not automatically invoke `retrieve`'s status handlers.

```text
Client configuration + request
           |
           v
    Interceptor chain
           |
           v
      HTTP transport
           |
           v
    Response from upstream
           |
           +--> retrieve: status handlers + converter
           |
           +--> exchange: callback handles manually
```

Do not place retry rules in multiple layers at once. If an interceptor resends `POST` and a gateway/service mesh also retries, a single logical operation can trigger multiple side effects. Status handlers should only **classify HTTP responses**, while retries require an idempotency contract, attempt limits, backoff, and a deadline.

### 16.1. Order of default and request status handlers

When using `retrieve`, response-specific status handlers can take precedence over default handlers per Spring's ordering. If two handlers match the same status, registration order may determine which runs. Maintain **clear error policies and avoid registering overlapping handlers** without tests verifying behavior.

With `exchange`, do not expect a `defaultStatusHandler` configured on the builder to catch errors for you. That is an easy difference to miss when refactoring an endpoint from `retrieve` to `exchange`.

## 17. Real-world scenario: 429 and contract-based retries

Suppose the Inventory API returns:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 5
X-Request-ID: req-2c01

{"title":"Rate limit reached","status":429}
```

With `retrieve().body(Stock.class)`, Spring usually throws an HTTP exception carrying status and possibly headers/body. The application must catch and classify the exception to know this is a **rate limit**, not "out of stock".

With `exchange`:

```java
StockReply reply = client.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .exchange((request, response) -> {
            int status = response.getStatusCode().value();
            String retryAfter =
                    response.getHeaders().getFirst("Retry-After");

            byte[] bytes = readLimited(
                    response.getBody(), 64 * 1024);
            return new StockReply(
                    status, response.getHeaders().getETag(),
                    retryAfter, bytes);
        });

if (reply.status() == 429) {
    // Classify as RateLimited and pass retry hint to the policy layer.
    // Do not retry infinitely inside the exchange callback.
}
```

`StockReply` and `readLimited` were illustrated above; this snippet is not a standalone program. **`Retry-After`** is a hint, not automatic permission to resend a side-effecting operation. For `GET`, bounded retries may be considered; for payment or order-creating `POST`s, idempotency/status lookup is required.

## 18. Real-world scenario: timeouts differ from HTTP 504

Two symptoms can both occur when an upstream is slow:

**Case A:** the client receives a response:

```http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json

{"title":"Upstream timed out","status":504}
```

This is an **HTTP 504 status potentially generated by a gateway/proxy**, not automatically a client socket timeout exception. With `exchange`, the callback sees `response.getStatusCode().value() == 504` and the error body. With `retrieve`, the default status handler turns it into an exception.

**Case B:** DNS fails, TLS handshake fails, or the connection is reset **before receiving an HTTP response**. There is **no HTTP 504 status to read**; whether using `retrieve` or `exchange`, the transport layer raises an error. Do not use a generic `catch` block to fabricate a `500` or `504` status.

For diagnostics, log the **upstream name, HTTP method, error type, elapsed wait time, and correlation ID**, avoiding logging credentials or sensitive full URIs.

## 19. Testing retrieve and exchange with MockRestServiceServer

Spring Test provides `MockRestServiceServer` to simulate requests/responses at the `RestClient` level. In compatible Spring versions, it binds directly to `RestClient.Builder`.

JUnit 5 example verifying `exchange` preserves status `404`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

class ExchangeStatusTest {

    @Test
    void exchangeCanRead404WithoutDefaultStatusException() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://inventory.example.com");

        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();
        RestClient client = builder.build();

        server.expect(requestTo(
                        "https://inventory.example.com/v1/stocks/MISSING"))
                .andExpect(method(HttpMethod.GET))
                .andRespond(withStatus(HttpStatus.NOT_FOUND)
                        .contentType(MediaType.APPLICATION_JSON)
                        .body("{\"code\":\"SKU_NOT_FOUND\"}"));

        int status = client.get()
                .uri("/v1/stocks/{sku}", "MISSING")
                .exchange((request, response) ->
                        response.getStatusCode().value());

        assertEquals(404, status);
        server.verify();
    }
}
```

The test above proves `exchange` **allows the callback to read 404** without being intercepted by `retrieve`'s default status handler. It does not yet test body parsing, validation, or transport timeouts: additional tests are needed.

### 19.1. Control test with retrieve

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.springframework.web.client.HttpClientErrorException;

// With the mock server configured to return 404:
assertThrows(HttpClientErrorException.NotFound.class,
        () -> client.get()
                .uri("/v1/stocks/{sku}", "MISSING")
                .retrieve()
                .body(String.class));
```

**This is a conceptual contrast, not a snippet appended directly after the previous test:** the mock server must register a **separate expectation** for the new request. If only one 404 expectation is registered and both `exchange` and `retrieve` are called, the test will fail because there are two requests for one expectation.

### 19.2. Recommended test matrix

| Scenario | `retrieve` | `exchange` |
| --- | --- | --- |
| `200` valid JSON | Valid DTO | Callback reads 200 and body, parses/validates |
| `201` + `Location` | `toEntity` preserves metadata | Callback returns Created with Location |
| `202` + job ID | Body or entity per contract | Does not report task as completed |
| `204` empty | Do not force mandatory DTO | Returns SuccessWithoutBody |
| `304` | Needs appropriate cache policy | Does not parse body, uses cache if available |
| `404` | Default HTTP exception | Returns NotFound or custom exception |
| `429` + `Retry-After` | Catch HTTP exception, read header | Returns RateLimited with retry hint |
| `503` + Problem Details | Catch exception and bounded-parse error body | Classifies status, content type, and body |
| `200` truncated body | Reader/decoder error | Stream read error inside callback |
| Oversized body | Requires converter/transport limit | Callback reads with limit, never unbounded `readAllBytes` |
| DNS/TLS/timeout | Transport error | Transport error, callback may not even run |
| Custom `defaultStatusHandler` | Applied per `retrieve` | Not automatically applied in `exchange` |

## 20. Real-world testing of transport and resources

`MockRestServiceServer` primarily tests **request/response logic**, not real TCP timeouts, TLS, proxies, connection pools, or truncated bodies. For those conditions, a **real socket-backed HTTP test server** or a controlled test proxy/gateway is required.

Key scenarios:

1. Server accepts the request but delays response headers, to observe the request factory's **read/response timeout**.
2. Gateway returns `504` sooner than the client timeout, to verify **HTTP response** classification rather than `IOException`.
3. Server sends `200` + headers then closes the connection mid-body, to verify **not reporting success** on incomplete data.
4. Server returns an error body exceeding the limit, to verify truncation/abortion and resource release.
5. High concurrency causes **pool lease wait** in Apache HttpClient 5, to identify non-backend bottlenecks.
6. `POST` is processed yet the response is lost, to confirm the adapter **does not retry and create duplicates** without idempotency.
7. Interceptor adds tokens/request IDs, to verify both `retrieve` and `exchange` receive the proper contextual headers.

During tests, measure how many requests the backend actually receives and attempt counts. Do not rely solely on measuring elapsed time around `Thread.sleep` and calling it a connect/read timeout; reproduce **specific network phases** and inspect the actual error types.

## 21. Security and observability when using exchange

Because `exchange` has access to the entire raw body, adapter authors are often tempted to store **the entire response** for diagnostics. This is risky when APIs return personal data, session cookies, or payment details.

Observability policy should include:

- Record **HTTP status**, upstream name, method, normalized route, execution duration, and request/trace ID;
- Separate **HTTP 4xx/5xx** from DNS/TLS/connect/read timeouts and decode errors;
- Record only contract-stable error codes; do not use raw `detail` or untrusted bodies as metric labels;
- Cap retained bytes and **redact `Authorization`, `Cookie`, `Set-Cookie`, API keys, and PII**;
- Separate metrics for parse/schema errors, since a `200` response can still carry invalid data;
- Track retry counts across client/gateway/service mesh if the system spans multiple hops.

**Be careful with redirects:** if a request carries API A's Bearer token, do not blindly forward that credential to arbitrary hosts pointed to by `Location`. Configure redirects and auth in the request factory/interceptor per trust boundary; `exchange` does not replace transport security policies.

## 22. Common misconceptions

| Misconception | Fact to remember |
| --- | --- |
| "`retrieve().body(...)` and `exchange(...)` differ only in syntax." | `retrieve` uses status handlers and converters; `exchange` delegates raw response handling. |
| "To read `ETag`, you must use `exchange`." | `retrieve().toEntity(...)` already provides status, headers, and body. |
| "`exchange` throws exceptions automatically for all 4xx/5xx." | `retrieve`'s status handlers do not apply; the callback decides. |
| "`exchange` ignores all errors." | Transport, TLS, decode, and callback-thrown errors still occur. |
| "Setting `defaultStatusHandler` also applies automatically to `exchange`." | Status handlers belong to `retrieve`; `exchange` does not apply them automatically. |
| "`onStatus` can automatically turn `404` into `Optional.empty()`." | The handler processes the status; if it returns normally, body reading continues. For multi-branch outcomes, design explicit result types. |
| "Empty `204`/`304` bodies mean a server bug." | Those statuses semantically have no content. |
| "HTTP `200` means data is definitely valid." | Validate `Content-Type`, schema, and business rules. |
| "Response status `504` means a client timeout." | `504` is an HTTP response; local timeouts are usually I/O errors without a status. |
| "You can return `InputStream` from the callback and read it later." | The response lifecycle may end after the callback; consume or design resources safely. |
| "`readAllBytes` is always safe for error bodies." | Upstream bodies can be huge; bound and redact them. |
| "`RestClient.exchange` is non-blocking like `WebClient`." | `RestClient` is a synchronous client; `WebClient` uses reactive pipelines. |
| "Using `exchange` lets you retry `POST` whenever `503` occurs." | Retries must weigh idempotency, deadlines, attempt caps, and contracts. |

## 23. Checklist for choosing retrieve vs exchange

Before choosing an API for an endpoint, answer:

1. **Do you just need a standard success DTO and default 4xx/5xx error behavior?** If yes, prefer `retrieve().body(...)`.
2. **Do you need status/headers of a successful response?** Consider `retrieve().toEntity(...)` before reaching for `exchange`.
3. **Do you need to map specific error statuses to custom exceptions?** `retrieve().onStatus(...)` may suffice.
4. **Do you need to simultaneously classify `200`, `204`, `404`, `429`, `503` into typed outcomes?** `exchange` is usually clearer.
5. **Are you relying on `defaultStatusHandler`?** If switching to `exchange`, rewrite and test **the entire status policy**.
6. **Have you bounded body size and ensured safe stream reading?** If not, do not use `readAllBytes` unconditionally.
7. **Are HTTP errors separated from transport/decode/business errors?** Never fabricate a status when the server did not respond.
8. **Where do timeouts, proxies, TLS, pooling, and retries live?** Check the request factory, interceptors, and operation architecture; do not treat `exchange` as transport configuration.
9. **Is there an idempotency mechanism for POST if the response is lost?** Cancellation/timeouts do not guarantee the server did not commit.
10. **Have status handlers, body lifecycle, and network faults been tested?** Combine mock-level tests with real test servers.

## 24. Summary

**`retrieve()`** is the concise path for obtaining DTOs using Spring's status handlers and message converters. When preserving metadata from a successful response is needed, **`retrieve().toEntity(...)`** is usually the simplest solution. **`onStatus(...)`** lets you customize handling for specific statuses while staying within the retrieve model.

**`exchange(...)`** fits when you need **full control over interpreting the response**: inspecting status, headers, and body; turning `404` into NotFound, `429` into RateLimited, `202` into Accepted, or retaining bounded error bodies for classification. In exchange, `retrieve` status handlers do not run automatically; the callback must handle statuses, body reading, decode errors, and lifecycle completely.

In the **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`** module, choosing properly between `retrieve` and `exchange` must go hand in hand with URI/header/body design, transport timeouts and connection pools, secure authentication, idempotent retries, observability, and abnormal network testing. **The goal is not always just fetching a DTO, but preserving enough information for the application to make the right decision on every kind of response.**
