# Building URIs, Headers, bodyValue, and BodyInserter

Suppose an application calls a partner API to search orders by multiple statuses and then creates a shipping manifest with JSON metadata and a file attachment. Even a small mistake in how the request is constructed can cause subtle bugs: a `+` in a query string gets decoded into a space, two `status` values collapse into one, an `Authorization` header leaks to a different origin, or a `Flux` carrying the body is passed to `bodyValue(...)` as an ordinary object.

In **Spring WebClient**, what matters is not just calling `get()` or `post()`, but constructing **the exact request required by the contract**: properly encoded URIs, scoped headers, accurate media types, and a body source compatible with how WebClient emits data. This lesson belongs to the **Spring WebClient** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, supporting reliable HTTP client design from URIs, headers, methods, and responses through authentication, timeouts, retries, connection management, error handling, observability, and testing abnormal network scenarios.

The examples use **Java 17+, Spring Framework 6.x / Spring Boot 3.x, Reactor, and WebClient** as context. Core APIs such as `WebClient`, `BodyInserters`, and `Mono` also exist in corresponding Spring versions; when applying them in a project, verify the Spring, Reactor, HTTP connector, and codec versions in use.

## 1. Understanding the path of a WebClient request

`WebClient` belongs to `org.springframework.web.reactive.function.client` and is an HTTP client with a reactive API. Building a request and obtaining a `Mono`/`Flux` **does not mean the request has been sent yet**: I/O normally starts upon subscription (for example, when WebFlux subscribes to the result or the program calls `block()`).

```mermaid
flowchart TD
    A["Configured WebClient"] --> B["get/post/put/patch/delete"]
    B --> C["uri(...)"]
    C --> D["headers(...), accept(...), contentType(...)"]
    D --> E{"Has request body?"}
    E -->|No| F["retrieve / exchangeToMono"]
    E -->|Plain value| G["bodyValue(value)"]
    E -->|Publisher, form, multipart, resource| H["body(...) / BodyInserter"]
    G --> F
    H --> F
    F --> I["Result Mono/Flux"]
    I --> J["Subscribe: encode, network I/O, decode"]
```

| Component | Role | Question to answer |
| --- | --- | --- |
| `WebClient.Builder` | Configures base URL, default headers, filters, codecs, connector, observation | Which settings are shared vs. partner-specific? |
| `uri(...)` | Builds the request URI and expands templates | Are path/query parts properly encoded and all values preserved? |
| `header(...)` / `headers(...)` | Sets headers for **a single request** | Could it accidentally add duplicate headers or leak tokens? |
| `accept(...)` | Declares desired response media types | Does the API promise JSON, NDJSON, or binary? |
| `contentType(...)` | Declares the **request body** format | Is the body JSON, URL-encoded form, multipart, or binary? |
| `bodyValue(...)` | Converts a plain value into the request body | Is the input a DTO/String/`byte[]` rather than a Publisher? |
| `body(...)` / `BodyInserter` | Writes the body from a reactive source or specialized structure | Is the publisher cold/hot, re-subscribable, and what about memory and cleanup? |
| `retrieve()` / `exchangeToMono(...)` | Obtains the response and handles status codes | How should `4xx`/`5xx`, empty bodies, and error JSON be classified? |

**Remember from the start:** `bodyValue` and `BodyInserter` are ways to **supply a request body**, not to read a response body. Reading responses uses `bodyToMono`, `bodyToFlux`, `toEntity`, or equivalent APIs.

## 2. Initializing a reusable WebClient

Simple example:

```java
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;

WebClient client = WebClient.builder()
    .baseUrl("https://api.partner.example")
    .defaultHeader(HttpHeaders.ACCEPT, MediaType.APPLICATION_JSON_VALUE)
    .build();
```

`baseUrl` provides the origin and base path prefix for relative URI calls. `defaultHeader` applies only as a fallback when a request does not explicitly set that header name. Once built with `build()`, `WebClient` is designed to be **reused**; there is no need to create a new client for every GET or POST.

In Spring Boot, prefer receiving `WebClient.Builder` via dependency injection so it inherits the customizers, codecs, and observability configured by Boot rather than calling `WebClient.builder()` manually in every adapter:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration(proxyBeanMethods = false)
public class PartnerWebClientConfiguration {
    @Bean("partnerWebClient")
    WebClient partnerWebClient(WebClient.Builder builder) {
        return builder
            .baseUrl("https://api.partner.example")
            .build();
    }
}
```

In production, base URLs should be externalized via `@ConfigurationProperties` or deployment config with scheme/host validation. A mutable builder should only be configured at startup; if sharing a builder across partners, copy it with `clone()` or inject separate builders to avoid leaking base URLs and default headers.

Never place a partner-specific Bearer token into a shared builder or global filter serving **multiple origins**. If an API uses mTLS, proxies, or dedicated SSL trust stores, the corresponding transport/connector must also be configured and managed at the appropriate scope.

## 3. Building URIs with template strings and path variables

One of the clearest patterns is passing a path template and variables:

```java
Mono<OrderDto> result = client.get()
    .uri("/v1/orders/{id}", "order-42")
    .accept(MediaType.APPLICATION_JSON)
    .retrieve()
    .bodyToMono(OrderDto.class);
```

`OrderDto` is an application class/record reflecting the partner's JSON contract. `id` is data used to expand `{id}`; do not concatenate raw user input via `"/v1/orders/" + id`. Templates handle escaping special characters and separate fixed path structure from variable data.

### 3.1. Using a Map when there are multiple variables

```java
import java.util.Map;

Mono<OrderDto> result = client.get()
    .uri("/v1/accounts/{accountId}/orders/{orderId}",
        Map.of("accountId", "a-7", "orderId", "order-42"))
    .retrieve()
    .bodyToMono(OrderDto.class);
```

These are two path variables, not query parameters. If a path needs distinct segments, using `pathSegment(...)` prevents a `/` inside an ID from being misinterpreted as an unintended separator.

### 3.2. When to use a complete `URI`?

```java
import java.net.URI;

URI approvedUri = URI.create(
    "https://api.partner.example/v1/orders/order-42");

Mono<OrderDto> result = client.get()
    .uri(approvedUri)
    .retrieve()
    .bodyToMono(OrderDto.class);
```

A complete `URI` object passes the URI through as-is instead of treating it as a template string to expand again. However, **an absolute URI can override the origin in `baseUrl`**. Therefore, never accept an arbitrary user-supplied URI and pass it to `client.get().uri(userSuppliedUri)` on a client carrying a Bearer token: that creates an **SSRF** vulnerability or leaks credentials to an untrusted host. Use only URIs constructed or validated against a strict allowlist of scheme, host, and port.

## 4. `uri(uriBuilder -> ...)` for building paths and query parameters

When a query has multiple or optional parameters, `UriBuilder` is cleaner and safer than string concatenation:

```java
Mono<OrderDto[]> orders = client.get()
    .uri(uriBuilder -> uriBuilder
        .path("/v1/orders")
        .queryParam("status", "PAID", "SHIPPED")
        .queryParam("limit", 50)
        .build())
    .retrieve()
    .bodyToMono(OrderDto[].class);
```

For contracts supporting **repeated query parameter names**, the intended URI is:

```text
/v1/orders?status=PAID&status=SHIPPED&limit=50
```

Do not convert it to `status=PAID,SHIPPED` unless the server explicitly supports comma-separated serialization. Element order, empty values, absent values, and multi-value query parameters are all part of the API contract.

### 4.1. Encoding special characters properly

```java
String queryFromUser = "C++ & Java";

Mono<OrderDto[]> result = client.get()
    .uri(builder -> builder
        .path("/v1/orders")
        .queryParam("q", "{searchText}")
        .build(Map.of("searchText", queryFromUser)))
    .retrieve()
    .bodyToMono(OrderDto[].class);
```

The URI variable `{searchText}` is processed by WebClient's `UriBuilderFactory`. With Spring's appropriate default encoding mode, reserved characters such as `+`, `&`, and spaces in **data values** are percent-encoded so they are not parsed as separators or spaces by form-style query parsers.

**Avoid three mistakes:**

1. Raw concatenation `"?q=" + userInput`: `&` in the input can inject a new parameter.
2. Pre-encoding with `URLEncoder` (which uses form-style rules) and then passing through a template: easily causes double-encoding such as `%252B` instead of `%2B`.
3. Passing an already-encoded URI into the `uri(String)` overload without knowing which encoding mode `UriBuilderFactory` will re-apply.

The encoding mode can be customized with `DefaultUriBuilderFactory`; if using a non-default configuration, test the **raw path/query** and what the server actually parses, not just a logged String.

### 4.2. Optional parameters: absent is not an empty string

```java
String status = null; // For example, the user did not select a filter.

Mono<OrderDto[]> result = client.get()
    .uri(builder -> {
        builder.path("/v1/orders");
        if (status != null && !status.isBlank()) {
            builder.queryParam("status", status);
        }
        return builder.build();
    })
    .retrieve()
    .bodyToMono(OrderDto[].class);
```

In this example, `null`/blank intentionally **omits** `status`. If the contract distinguishes `?status`, `?status=`, and omitting `status`, the code must express each case precisely; do not silently trim or drop empty values when the business contract assigns them meaning.

### 4.3. `pathSegment`, base paths, and slashes

```java
Mono<OrderDto> order = client.get()
    .uri(builder -> builder
        .pathSegment("v1", "orders", "{orderId}")
        .build(Map.of("orderId", "order-42")))
    .retrieve()
    .bodyToMono(OrderDto.class);
```

`pathSegment` explicitly specifies individual segments, whereas `path(...)` appends a path string that may contain `/`. Do not put IDs that must not contain `/` into path structures without checking encoding. If `baseUrl` already includes a `/api` prefix, test both relative and absolute paths with the project's builder configuration to avoid accidentally producing `/api/api/v1` or dropping the prefix.

## 5. Request headers: `header`, `headers`, `accept`, and `contentType`

The following calls do different things:

```java
Mono<OrderDto> result = client.get()
    .uri("/v1/orders/{id}", "order-42")
    .accept(MediaType.APPLICATION_JSON)
    .header("X-Client-Name", "integration-service")
    .headers(headers -> {
        headers.setBearerAuth(accessToken);
        headers.set("X-Correlation-Id", correlationId);
    })
    .retrieve()
    .bodyToMono(OrderDto.class);
```

`accessToken` and `correlationId` are application-supplied values, never hardcoded in real code. When setting headers:

| API | Primary behavior | When to use |
| --- | --- | --- |
| `header(name, values...)` | Appends values to a request header | Multi-valued headers or intentional additions |
| `headers(consumer)` | Manipulates `HttpHeaders`, including `set`, `add`, `setBearerAuth` | Need to **replace** values, prevent duplicates, or set multiple headers |
| `accept(mediaTypes...)` | Sets `Accept` for desired response | Server supports JSON, NDJSON, files, or custom media types |
| `contentType(mediaType)` | Sets `Content-Type` of the **request body** | POST/PUT/PATCH with body; does not dictate response type |
| `ifNoneMatch(...)` / `ifModifiedSince(...)` (when supported on request spec) | Conditional cache/ETag read headers | GET requests with conditional headers |
| `defaultHeader(...)` on builder | Client-wide default when request does not set the header | `Accept`, User-Agent, or shared non-sensitive metadata |

**`header` and `headers` are not the same way of "setting".** If `Authorization` is already present and `header("Authorization", "...")` is called again, the request may carry multiple values, causing errors or unexpected behavior. Use `headers(h -> h.setBearerAuth(token))` to set the value unambiguously.

### 5.1. `Accept` differs from `Content-Type`

```http
POST /v1/orders HTTP/1.1
Host: api.partner.example
Accept: application/json
Content-Type: application/json

{"customerId":"c-7"}
```

- `Content-Type`: format of the data **the client is sending**.
- `Accept`: response formats **the client wants to receive**.

Sending `Accept: application/json` does not guarantee every response is JSON; a `502/503` from a proxy or a login error may return HTML. The adapter must still verify status, media type, and body per contract.

### 5.2. Conditional headers on updates

```java
Mono<Void> update = client.put()
    .uri("/v1/orders/{id}", "order-42")
    .contentType(MediaType.APPLICATION_JSON)
    .headers(h -> {
        h.setIfMatch("\"order-v3\"");
        h.setBearerAuth(accessToken);
    })
    .bodyValue(updatedOrder)
    .retrieve()
    .bodyToMono(Void.class);
```

`If-Match` prevents overwriting newer data when the server enforces ETag preconditions. If `412 Precondition Failed` is returned, do not strip `If-Match` and retry blindly: re-read and resolve the conflict.

### 5.3. Protecting sensitive headers

Do not write raw `Authorization`, cookies, API keys, or sensitive idempotency keys to access logs. Do not set one partner's token in `defaultHeader` on a multi-origin WebClient. With redirects, proxies, OAuth, or mTLS, verify trust boundaries: tokens must never be forwarded to a different origin unless explicitly permitted by contract.

The `Idempotency-Key` header must be generated **per business intent**, remaining stable across retries of that same intent and differing for new operations. Never configure a single client-wide default value for every POST.

## 6. `bodyValue(value)`: body from an already-available value

`bodyValue` is the concise choice when the data is already in hand as an ordinary Java value: DTO, Map, String, or byte array. Spring selects the writer based on media type and available message writers/codecs.

### 6.1. JSON POST from a record/DTO

```java
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import reactor.core.publisher.Mono;

record CreateOrderRequest(String customerId, int quantity) {}
record CreatedOrder(String id, String status) {}

CreateOrderRequest payload =
    new CreateOrderRequest("c-7", 2);

Mono<ResponseEntity<CreatedOrder>> created = client.post()
    .uri("/v1/orders")
    .accept(MediaType.APPLICATION_JSON)
    .contentType(MediaType.APPLICATION_JSON)
    .header("Idempotency-Key", businessIntentKey)
    .bodyValue(payload)
    .retrieve()
    .toEntity(CreatedOrder.class);
```

With the Jackson encoder, the payload is typically serialized as:

```json
{"customerId":"c-7","quantity":2}
```

This is an **illustration of the JSON content**, not a guarantee of byte or property ordering across every codec. `toEntity(...)` allows reading status and `Location`/ETag if returned by the server; the `Mono` performs I/O only when subscribed to.

**`bodyValue` does not make a POST safe to retry.** If the server created the order but the response was lost, resending the exact same body can create a duplicate order unless the server enforces deduplication. Know the idempotency contract, processing states, and payload reproducibility.

### 6.2. String or byte-array bodies

```java
Mono<Void> uploadJsonString = client.post()
    .uri("/v1/events/raw")
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue("{\"type\":\"ORDER_CREATED\",\"id\":\"42\"}")
    .retrieve()
    .bodyToMono(Void.class);

byte[] binaryPayload = loadSmallBinarySnapshot();

Mono<Void> uploadBytes = client.put()
    .uri("/v1/files/{id}", "file-42")
    .contentType(MediaType.APPLICATION_OCTET_STREAM)
    .bodyValue(binaryPayload)
    .retrieve()
    .bodyToMono(Void.class);
```

`loadSmallBinarySnapshot()` is a hypothetical application helper. Never concatenate JSON from untrusted input: use a serializer to guarantee proper escaping. Byte arrays must remain immutable across retries; for large files, **do not load the entire file into the heap** just to pass `bodyValue(byte[])`.

### 6.3. Do not pass a Publisher to `bodyValue`

This is a common point of confusion:

```java
Mono<CreateOrderRequest> bodyMono = Mono.just(payload);

// WRONG usage: bodyValue is not intended for a Publisher.
// client.post().uri("/v1/orders").bodyValue(bodyMono);

// RIGHT: provide the publisher and element class to encode.
Mono<CreatedOrder> response = client.post()
    .uri("/v1/orders")
    .contentType(MediaType.APPLICATION_JSON)
    .body(bodyMono, CreateOrderRequest.class)
    .retrieve()
    .bodyToMono(CreatedOrder.class);
```

In Spring WebClient, `bodyValue(...)` is designed for plain values and may reject `Publisher`/reactive producer instances with an exception. When data **is produced asynchronously**, use `body(Publisher, Class)` or an appropriate `BodyInserter`.

## 7. `body(...)` and `BodyInserter`: flexible body provisioning

`BodyInserter` is the abstraction describing how to write data into a `ReactiveHttpOutputMessage`. Factory helpers live in `org.springframework.web.reactive.function.BodyInserters`.

| Request body source | Appropriate method | Points to control |
| --- | --- | --- |
| Existing DTO/Map/String/`byte[]` | `bodyValue(value)` or `BodyInserters.fromValue(value)` | Media type, codec, size, data immutability |
| `Mono<T>` or `Flux<T>` | `body(publisher, T.class)` or `fromPublisher(...)` | Cold/hot publisher, retries, and serialization |
| URL-encoded form | `BodyInserters.fromFormData(...)` | `application/x-www-form-urlencoded`, special characters |
| Multipart form/files | `MultipartBodyBuilder` + `fromMultipartData(...)` | Boundary, per-part metadata, streams, and files |
| File/resource | `BodyInserters.fromResource(resource)` | Size, re-readability, file lifecycle |
| `Flux<DataBuffer>` | `BodyInserters.fromDataBuffers(...)` | Buffer release, cancellation, backpressure, one-shot content |
| No body | Omit `body`, or `BodyInserters.empty()` if genuinely needed | Method/status/contentless contract |

### 7.1. `fromValue` corresponds to `bodyValue`

These two expressions represent the same body from an available DTO:

```java
client.post()
    .uri("/v1/orders")
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue(payload)
    .retrieve()
    .bodyToMono(CreatedOrder.class);

client.post()
    .uri("/v1/orders")
    .contentType(MediaType.APPLICATION_JSON)
    .body(BodyInserters.fromValue(payload))
    .retrieve()
    .bodyToMono(CreatedOrder.class);
```

`BodyInserters.fromValue(...)` is handy when a helper returns a `BodyInserter` for multiple request builders. When simply passing a plain DTO, `bodyValue(...)` is usually easier to read.

### 7.2. `fromPublisher` for reactive data

```java
import org.springframework.web.reactive.function.BodyInserters;
import reactor.core.publisher.Mono;

Mono<CreateOrderRequest> requestPublisher =
    Mono.defer(() -> Mono.just(payload));

Mono<CreatedOrder> result = client.post()
    .uri("/v1/orders")
    .contentType(MediaType.APPLICATION_JSON)
    .body(BodyInserters.fromPublisher(
        requestPublisher, CreateOrderRequest.class))
    .retrieve()
    .bodyToMono(CreatedOrder.class);
```

`Mono.defer` creates a publisher on subscription. It **does not guarantee** identical data across subscriptions if the supplier depends on time or mutable state. For resource-creating POSTs, a re-subscribable body still does not imply safe retries.

With `Flux<T>`, choose a compatible media type and framing. For example, if the partner supports **NDJSON (one JSON document per line)**:

```java
record OrderEvent(String id, String type) {}

Flux<OrderEvent> events = Flux.just(
    new OrderEvent("42", "CREATED"),
    new OrderEvent("42", "CONFIRMED"));

Mono<Void> sent = client.post()
    .uri("/v1/events/stream")
    .contentType(MediaType.APPLICATION_NDJSON)
    .body(BodyInserters.fromPublisher(events, OrderEvent.class))
    .retrieve()
    .bodyToMono(Void.class);
```

Use `application/x-ndjson` only when the server **explicitly supports it** and the codec can encode in streaming fashion. A `Flux<T>` with `application/json` may be encoded differently (such as a JSON array) depending on the writer; do not assume it produces NDJSON.

## 8. `BodyInserters.fromFormData` for URL-encoded forms

URL-encoded forms differ from JSON; servers typically expect `Content-Type: application/x-www-form-urlencoded` and encoded key/value pairs.

```http
POST /oauth/token HTTP/1.1
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=read%3Aorders
```

Example:

```java
Mono<TokenResponse> token = tokenClient.post()
    .uri("/oauth/token")
    .accept(MediaType.APPLICATION_JSON)
    .contentType(MediaType.APPLICATION_FORM_URLENCODED)
    .body(BodyInserters.fromFormData(
        "grant_type", "client_credentials")
        .with("scope", "read:orders"))
    .retrieve()
    .bodyToMono(TokenResponse.class);
```

`tokenClient` is a dedicated WebClient for the token endpoint; `TokenResponse` is a custom DTO. In real OAuth client credentials flows, the endpoint may also require **client authentication** via Basic auth or another mechanism; do not assume form data alone suffices.

**Never** concatenate query/form pairs manually when values contain `+`, `&`, `=`, or Unicode characters. `BodyInserters.fromFormData` lets the encoder perform proper escaping. Calling `bodyValue(Map.of("grant_type", ...))` with `Content-Type: application/json` sends **JSON**, not the form expected by the token endpoint.

### FormData with multiple values for the same key

If the form contract allows repeated keys, use `MultiValueMap<String, String>` to preserve the list:

```java
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;

MultiValueMap<String, String> form = new LinkedMultiValueMap<>();
form.add("scope", "read");
form.add("scope", "write");

Mono<Void> submitted = client.post()
    .uri("/v1/form")
    .contentType(MediaType.APPLICATION_FORM_URLENCODED)
    .body(BodyInserters.fromFormData(form))
    .retrieve()
    .bodyToMono(Void.class);
```

Some contracts expect `scope=read+write` in **a single field** rather than two repeated `scope` fields. Do not confuse serialization formats; inspect the raw form body actually sent.

## 9. Multipart: metadata and files in a single request

When uploading files alongside form fields, `multipart/form-data` contains multiple parts, each with its own headers. Use `MultipartBodyBuilder` instead of crafting boundary strings manually:

```java
import java.nio.file.Path;
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.MediaType;
import org.springframework.http.client.MultipartBodyBuilder;
import org.springframework.web.reactive.function.BodyInserters;

Path path = Path.of("/data/uploads/invoice.pdf");
MultipartBodyBuilder parts = new MultipartBodyBuilder();
parts.part("orderId", "order-42");
parts.part("description", "Invoice for order 42");
parts.part("file", new FileSystemResource(path))
    .contentType(MediaType.APPLICATION_PDF);

Mono<Void> upload = client.post()
    .uri("/v1/orders/{id}/attachments", "order-42")
    .contentType(MediaType.MULTIPART_FORM_DATA)
    .body(BodyInserters.fromMultipartData(parts.build()))
    .retrieve()
    .bodyToMono(Void.class);
```

`FileSystemResource` allows the writer to open the file rather than forcing everything into a `byte[]` before building the request. Still, verify how the connector and codec handle buffering, size, and replay; passing a resource **does not automatically make an upload safe to retry at the business level**.

**Items to control with multipart:**

1. Part names, `filename`, per-part media types, and field names must match the API contract.
2. Never hardcode a fixed `boundary` that does not match the bytes produced by the encoder; let the multipart writer manage boundaries.
3. If uploading a file being written by another process, take an immutable snapshot before retrying; never send a mutated payload with the same idempotency key.
4. Cap file sizes, accepted MIME types, readable paths, and upload durations; never trust an unvalidated filename for unsafe file operations.
5. Follow requests to another origin only after validating the URL and credential forwarding policy; externally supplied URLs are not trustworthy by default.

### Multipart vs. bodyValue of a JSON DTO

`bodyValue(new AttachmentDto(...))` with `application/json` sends a JSON representation; it **does not** construct a multipart file part. By contrast, `MultipartBodyBuilder` builds distinct parts with per-part metadata. Choose based on the endpoint contract, not simply whether a Java DTO happens to have a field named `file`.

## 10. Streaming bodies and replayability

A key advantage of WebClient is accepting request bodies from reactive sources. Not all sources, however, are **replayable**:

| Source | Does resubscribing yield identical bytes? | Implication for retries |
| --- | --- | --- |
| `Mono.just(payload)` with immutable object | Usually yes, if serialization is deterministic | Body can be replayed; still does not make POST safe |
| `Flux.just(event1, event2)` | Usually yes | Ensure event count, order, and payloads stay constant |
| `Flux.defer(() -> readFile(...))` | Possibly, if reopened from start and file is unchanged | Reproduces bytes reliably; avoid mutating file |
| Hot message-stream publisher | Not guaranteed | Previously emitted items may be missed on later subscribe |
| Socket/camera stream | Usually no | Never auto-retry when body cannot be regenerated |
| Already consumed/released `DataBuffer` | No | Never reuse old buffers for subsequent emissions |

Example streaming a large file via a resource:

```java
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.BodyInserters;

FileSystemResource file =
    new FileSystemResource("/data/uploads/archive.bin");

Mono<Void> result = client.put()
    .uri("/v1/files/{id}", "file-42")
    .contentType(MediaType.APPLICATION_OCTET_STREAM)
    .body(BodyInserters.fromResource(file))
    .retrieve()
    .bodyToMono(Void.class);
```

This avoids allocating a huge `byte[]`. Streaming behavior and resource cleanup still depend on the connector and codec; benchmark large files and concurrent uploads.

With custom `Flux<DataBuffer>` streams, developers must manage ownership, pooling, cancellation, and `DataBufferUtils.release(...)` when retaining or dropping buffers outside the normal write pipeline. Never keep a `DataBuffer` from a previous subscription to reuse on retry. **Backpressure** coordinates pace between publisher and downstream, but does not guarantee server processing or body replayability.

### 10.1. Do not call `subscribe()` in an adapter just to "send early"

```java
// Avoid in adapters where the caller must control the outcome:
// client.post().uri("/v1/orders").bodyValue(payload)
//     .retrieve().bodyToMono(Void.class).subscribe();

// Return the Mono so the caller can compose, timeout, and observe:
Mono<Void> operation = client.post()
    .uri("/v1/orders")
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue(payload)
    .retrieve()
    .bodyToMono(Void.class);
```

Calling `subscribe()` inside a service method without tracking the subscription forfeits error handling, cancellation, and deadline control; the method returns before any real result is known. In a WebFlux application, controllers and services return `Mono` so the framework subscribes. In imperative code, call `block()` only at a designed synchronous boundary—**never block on an event-loop thread**.

## 11. Request body, media type, and response are three distinct concerns

Example JSON POST request:

```http
POST /v1/orders HTTP/1.1
Host: api.partner.example
Accept: application/json
Content-Type: application/json
Idempotency-Key: create-order-42

{"customerId":"c-7","quantity":2}
```

The server may respond:

```http
HTTP/1.1 201 Created
Location: /v1/orders/42
Content-Type: application/json

{"id":"42","status":"NEW"}
```

Here, request `Content-Type` determines how the request body is serialized; `Accept` expresses the desired response representation; `response.statusCode` and the actual response `Content-Type` must still be verified. If POST returns `202 Accepted` with no body by contract, `bodyToMono(CreatedOrder.class)` can complete empty; do not automatically interpret that as a `201` created order.

### `bodyValue` is not `bodyToMono`

```text
Sending request:
    .bodyValue(CreateOrderRequest)
    .body(Mono<CreateOrderRequest>, CreateOrderRequest.class)
    .body(BodyInserter)

Reading response:
    .retrieve().bodyToMono(CreatedOrder.class)
    .retrieve().bodyToFlux(OrderEvent.class)
    .retrieve().toEntity(CreatedOrder.class)
    .retrieve().toBodilessEntity()
```

Response-reading choices depend on the **contract**: `204` no content, `200` expecting JSON yet empty, or `206` partial content must be handled distinctly. An empty-completing `Mono` alone is insufficient to conclude a resource does not exist.

## 12. `retrieve()`, error statuses, and `exchangeToMono(...)`

### 12.1. `retrieve()` and exceptions

`retrieve()` normally maps `4xx`/`5xx` statuses to `WebClientResponseException` when no custom handler overrides them. DNS, TLS, and connect/reset failures typically wrap into `WebClientRequestException`; JSON decoding failures and oversized payloads raise codec-layer exceptions.

```java
Mono<CreatedOrder> created = client.post()
    .uri("/v1/orders")
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue(payload)
    .retrieve()
    .bodyToMono(CreatedOrder.class)
    .doOnError(error -> {
        // Record error kind / safe trace ID; do not log tokens or raw bodies.
        recordPartnerError(error);
    });
```

`recordPartnerError` is an application observability function. Never catch all exceptions and convert them to `Mono.empty()`, as doing so disguises HTTP `503` or malformed JSON responses as "no data".

### 12.2. `onStatus` for a specific HTTP status

```java
Mono<OrderDto> order = client.get()
    .uri("/v1/orders/{id}", "order-42")
    .retrieve()
    .onStatus(status -> status.value() == 404, response ->
        response.bodyToMono(String.class)
            .defaultIfEmpty("")
            .map(ignored ->
                new OrderNotFoundException("Order not found")))
    .bodyToMono(OrderDto.class);
```

`OrderNotFoundException` is an application-defined exception. Reading the error body here serves only to **consume/release** it; do not log the raw text. In practice, you can use `response.createException()` to preserve status/headers and read a bounded error body, then translate it into a standardized domain exception.

Do not globally map every `404` to "no data": some endpoints return `404` for wrong routes or to hide authorization denials; mapping must follow the endpoint contract.

### 12.3. `exchangeToMono` to inspect status before reading the body

```java
Mono<OrderDto> result = client.get()
    .uri("/v1/orders/{id}", "order-42")
    .exchangeToMono(response -> {
        int status = response.statusCode().value();
        if (status == 200) {
            return response.bodyToMono(OrderDto.class)
                .switchIfEmpty(Mono.error(
                    new IllegalStateException(
                        "HTTP 200 missing required JSON body")));
        }
        if (status == 404) {
            return response.releaseBody()
                .then(Mono.error(
                    new OrderNotFoundException("Order not found")));
        }
        return response.createException()
            .flatMap(Mono::error);
    });
```

`exchangeToMono(...)` does not automatically apply `retrieve()` status handlers; callback code **must classify the response**. At the same time, it must consume or release the body per WebClient rules when unused. The example calls `releaseBody()` for the 404 branch without decoding an error document.

## 13. Timeouts, retries, and body replayability

WebClient is reactive, yet it is not immune to timeouts or downstream errors by default. Depending on the connector (typically Reactor Netty in Spring Boot WebFlux), configure:

- **Connect timeout:** establishing a new connection takes too long.
- **Response/read timeout:** downstream is slow to emit or stalls mid-response.
- **Overall deadline:** total business operation, including multiple attempts, waiting, and processing.
- **Connection pool and concurrency:** limits on connections and requests to the partner.
- **Codec memory limit:** protection against abnormally large buffered request/response bodies.

Example configuring a codec memory limit on the client:

```java
WebClient boundedClient = WebClient.builder()
    .baseUrl("https://api.partner.example")
    .codecs(configurer -> configurer.defaultCodecs()
        .maxInMemorySize(256 * 1024))
    .build();
```

`256 KiB` is illustrative only. Choose a reasonable limit based on expected body sizes, media types, and operational policy; it is not a cap on total request size or an entire streaming file. If `DataBufferLimitException` occurs, inspect reading/buffering strategies and contract limits instead of raising the cap indefinitely to mask bad responses.

### 13.1. Retrying a Publisher does not merely resend signals

In Reactor, `retryWhen(...)` can resubscribe upstream, causing a **new HTTP request** to be sent. Safety conditions include:

1. The method and contract allow repeating the operation (GET/HEAD are typically safe; PUT/DELETE are HTTP-idempotent yet still subject to preconditions).
2. Any request body can actually be **reproduced accurately** upon resubscription.
3. The server enforces deduplication on side-effecting POST/PATCH calls, or a lookup/reconciliation flow exists.
4. The error is recoverable (e.g., certain resets/`503`), within retry budget and overall deadline.
5. No stacked retries across WebClient, SDKs, gateways, and business layers multiply requests uncontrollably.

For example, a POST sending `Mono.just(payload)` can be resubscribed, **but must not be retried automatically** if the payment may already have completed before the connection dropped. Similarly, a `Flux` from a socket or live stream cannot be assumed to replay identical bytes.

### 13.2. Cancellation and body sources

If the caller cancels the subscription mid-upload, WebClient/connector can abort the I/O. However, **cancellation does not undo server-side effects** already applied. Custom publishers must clean up files/streams and avoid retaining buffers after cancellation. For multipart and streaming uploads, test resource closure and source snapshots under load.

## 14. URI, header, and body security

Key risks:

| Risk | Consequence | Mitigation |
| --- | --- | --- |
| Using unvalidated absolute URLs from users/partners | SSRF, internal network access, or token leakage | Allowlist scheme/host/port, restrict redirects, isolate WebClients |
| Raw query concatenation or double-encoding | `&`/`+` alters parameters, signature mismatches | URI templates and raw request tests |
| Appending duplicate `Authorization` headers | Request failures or inconsistent credentials | `headers(h -> h.setBearerAuth(...))` |
| Default header containing an idempotency key | All operations share the same key | Generate key per business intent |
| Logging raw bodies/uploads or tokens | Exposure of PII, financial data, API keys | Redaction; log only status/route/trace and required metadata |
| Multipart using unvalidated user-supplied filename | Unsafe file path access or internal file disclosure | Control file source, part names, and whitelists |
| JSON from untrusted sources | Schema-invalid input or oversized payloads | Validate before sending; cap size and media type |
| Manually setting invalid `Host` or `Content-Length` headers | Framing mismatch, proxy/server errors | Let connector/codecs manage transport headers whenever possible |

A WebClient with a fixed `baseUrl` **is not a sandbox** if the application still permits arbitrary absolute `uri(URI)` calls or redirects to unapproved origins. Protecting credentials and preventing SSRF requires enforcing URI controls and transport policies together.

## 15. Testing real requests with an HTTP stub

To verify URI encoding, repeated query params, headers, and JSON bodies, testing DTO objects or mocking the `WebClient` API is insufficient. Use an HTTP stub server such as **OkHttp MockWebServer** or WireMock, send real WebClient requests, and assert the raw bytes and headers received by the server.

### 15.1. JUnit 5 + MockWebServer: path, query, headers, and bodyValue

Example illustrating Java 17+, Spring WebFlux/WebClient, Jackson, Reactor Netty (or a configured connector), and a MockWebServer version using package `okhttp3.mockwebserver`:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.concurrent.TimeUnit;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;

class PartnerWebClientRequestTest {
    record CreateOrder(String customerId, int quantity) {}
    record CreatedOrder(String id, String status) {}

    @Test
    void sendsEncodedQueryHeadersAndJsonBody() throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
            .setResponseCode(201)
            .addHeader("Content-Type", "application/json")
            .setBody("{\"id\":\"42\",\"status\":\"NEW\"}"));
        server.start();

        try {
            WebClient client = WebClient.builder()
                .baseUrl(server.url("/").toString())
                .build();

            CreatedOrder created = client.post()
                .uri(builder -> builder
                    .path("/v1/orders")
                    .queryParam("status", "PAID", "SHIPPED")
                    .queryParam("q", "{query}")
                    .build(Map.of("query", "C++ & Java")))
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .headers(h -> h.setBearerAuth("test-token"))
                .bodyValue(new CreateOrder("c-7", 2))
                .retrieve()
                .bodyToMono(CreatedOrder.class)
                .block(Duration.ofSeconds(3));

            assertNotNull(created);
            assertEquals("42", created.id());

            RecordedRequest sent = server.takeRequest(
                3, TimeUnit.SECONDS);
            assertNotNull(sent);
            assertEquals("POST", sent.getMethod());
            assertEquals("/v1/orders", sent.getRequestUrl()
                .encodedPath());
            assertEquals(
                List.of("PAID", "SHIPPED"),
                sent.getRequestUrl().queryParameterValues("status"));
            assertEquals(
                "C++ & Java",
                sent.getRequestUrl().queryParameter("q"));
            assertEquals(
                "Bearer test-token",
                sent.getHeader("Authorization"));
            assertTrue(sent.getHeader("Content-Type")
                .startsWith("application/json"));

            JsonNode payload = new ObjectMapper()
                .readTree(sent.getBody().readUtf8());
            assertEquals("c-7", payload.get("customerId").asText());
            assertEquals(2, payload.get("quantity").asInt());
            assertEquals(1, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

`block(Duration.ofSeconds(3))` appears only at the **imperative test boundary**; never call `block()` on an event-loop thread in production WebFlux. `test-token` is a dummy test value, not a real credential.

If a different connector or URI encoding mode causes a test failure, investigate the actual wire request rather than blindly double-encoding query strings manually. Tests should run with **the WebClient and connector configuration actually used by the project** to verify compatibility.

### 15.2. Essential test matrix

| Scenario | What to assert |
| --- | --- |
| Path variable with spaces, Unicode, `/`, `?` | URI builder handles properly; no injection or double-encoding |
| Repeated query `status=PAID&status=SHIPPED` | Server receives both values in order if contract requires |
| Query `q=C++ & Java` | Server parses `+`, `&`, and spaces accurately |
| `null`/blank/optional parameter | Sent or omitted per contract; `null` not turned into string `"null"` |
| `header` appending to existing header | Duplicate present/absent according to intended API |
| `headers(h -> h.setBearerAuth(...))` | Single Authorization header for intended origin |
| POST `bodyValue(DTO)` + JSON | Correct Content-Type, JSON body, and fields |
| `body(Mono<T>, T.class)` | Publisher subscribed; encoder produces valid payload |
| `bodyValue(Mono<T>)` | Rejected or disallowed by design |
| `fromFormData` with special characters | Properly URL-encoded form body, not JSON |
| Multipart file + metadata | Correct part count, field names, Content-Type, and filename |
| Large file upload | Stable memory; does not load entire file unnecessarily |
| Streaming source cancelled mid-transfer | Resources and buffers released |
| `POST 201` + `Location` | Status, body, and header handled per contract |
| `204 No Content` | Does not attempt JSON parsing; valid bodyless result |
| `200` + empty body violating contract | Adapter reports invalid response |
| `404`/`409`/`412`/`429`/`503` | Status preserved and classified properly; errors not swallowed |
| Gateway returns HTML instead of JSON | Reports media type/response mismatch instead of parsing as valid DTO |
| Timeout, TLS error, or connection reset | Classified as I/O error; no fabricated HTTP status |
| Timeout after server processed POST | Not resent without idempotency/reconciliation |
| Absolute URI targeting disallowed host | Client/adapter rejects before sending credentials |
| Retry on single-use body source | Does not silently send empty or altered body on retry |

**MockWebServer** verifies real HTTP stack requests, but does not by itself validate every production mTLS, proxy, and timeout configuration. For TLS, connection pooling, or subtle network faults, add HTTPS stubs and tests against the real connector.

## 16. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Concatenating query strings from input instead of templates | Query injection or mis-encoding | `uri(builder -> ...)` and URI variables |
| Using `queryParam` yet converting every list to CSV | Loses repeated-query semantics | Choose serialization per contract |
| Calling `header` repeatedly without checking duplicates | Duplicate Authorization/Content-Type | `headers(h -> h.set(...))` |
| Attaching token to a multi-origin WebClient | Credential leak on absolute URI or redirect | Per-partner WebClient and origin allowlist |
| Mistaking `Accept` for request body format | Server receives body with wrong media type | Use `accept` and `contentType` for their respective directions |
| Passing `Mono/Flux` to `bodyValue` | Publisher not processed as intended | `body(Publisher, Class)` |
| Using `bodyValue(Map)` for a token form | Server expects URL-encoded form but receives JSON | `BodyInserters.fromFormData` |
| Hand-crafting multipart boundaries | Malformed request or broken parts | `MultipartBodyBuilder` + `fromMultipartData` |
| Using `byte[]` for multi-GB files | Heap spike / OOM | Bounded resource/streaming |
| Assuming cold publisher makes POST retries safe | Can create duplicate payments | Idempotency contract / reconciliation |
| Calling `subscribe()` and discarding the Disposable | Loses error handling, cancellation, and lifecycle | Return `Mono`/`Flux` to caller |
| `retrieve().bodyToMono` ignoring 204/404 | Fails to distinguish missing data from errors | Explicit status and body contract |
| Using `exchangeToMono` and forgetting HTTP status checks | Misleading success when downstream fails | Classify status inside callback |
| Logging query/tokens/bodies for debugging | Exposes sensitive data | Route templates, redaction, trace metadata |

## 17. Self-check exercises

**Exercise 1.** A search API requires `?status=READY&status=SENT&q=C%2B%2B%20%26%20Java`. What should you do?

**Suggested answer:** Use `uri(builder -> builder.path(...).queryParam("status", "READY", "SENT").queryParam("q", "{term}").build(Map.of("term", "C++ & Java")))`, then verify the raw URI and server-parsed values. Never manually concatenate `&` and `+`.

**Exercise 2.** A method receives `Mono<CreateOrderRequest>`; should it use `bodyValue(mono)` or `body(mono, CreateOrderRequest.class)`?

**Suggested answer:** Use `body(mono, CreateOrderRequest.class)` or `BodyInserters.fromPublisher(...)`. `bodyValue` is for plain values, not reactive publishers.

**Exercise 3.** A POST OAuth token endpoint requires `application/x-www-form-urlencoded`. Can you send `bodyValue(Map.of(...))` as JSON?

**Suggested answer:** No, if the contract requires a form. Use `BodyInserters.fromFormData` and the matching `Content-Type`, while also performing client authentication per contract.

**Exercise 4.** Uploading a file via multipart—should you manually specify `Content-Type: multipart/form-data; boundary=XYZ`?

**Suggested answer:** No. Let the multipart writer generate consistent boundaries and metadata; test part count, part names, filename, and per-part `Content-Type`.

**Exercise 5.** `Mono.just(payload)` can be resubscribed and the POST timed out. Should you immediately add `retryWhen`?

**Suggested answer:** Not sufficient. A replayable body does not mean the server has not already processed the POST. You need a server-supported idempotency key or lookup/reconciliation mechanism, bounded attempts, and a deadline.

**Exercise 6.** An application uses a WebClient with an internal base URL and a default Bearer token; a partner-supplied URL is passed directly to `uri(URI)`. What is the risk?

**Suggested answer:** An absolute URI can route the request to an unauthorized origin, causing SSRF and potentially leaking the token. Validate scheme/host/port, redirect boundaries, and credential scope before sending.

## 18. Production checklist for WebClient requests

- [ ] WebClient/Builder configured and reused per partner; base URL/host validated.
- [ ] URI templates or `uriBuilder` used; percent-encoding, `+`, repeated queries, and optional values tested.
- [ ] Distinguish `header` (append) from `headers(h -> h.set(...))` (replace).
- [ ] `Accept` describes expected response; `Content-Type` describes actual request body.
- [ ] Bearer tokens, API keys, and client certificates never leak across origins or redirects.
- [ ] DTO/String/`byte[]` uses `bodyValue`; Publishers use `body(publisher, Type.class)` or `BodyInserter`.
- [ ] URL-encoded forms use `fromFormData`; multipart uses `MultipartBodyBuilder`/`fromMultipartData`.
- [ ] File uploads and streaming enforce size limits, timeouts, cleanup, and verified replayability.
- [ ] No indiscriminate `subscribe()` or `block()`; errors, cancellation, and deadlines flow to the caller.
- [ ] Distinguish `retrieve` from `exchangeToMono`; handle HTTP statuses and empty bodies per contract.
- [ ] Retries apply only to appropriate operations/idempotency, replayable bodies, and transient errors within retry budget.
- [ ] HTTP stub tests inspect **real requests**: URI, headers, body, status, media type, and abnormal network faults.
- [ ] Logs, metrics, and traces exclude raw credentials, sensitive query values, and transaction bodies.

**Key takeaway:** `uri(...)` determines **the right resource and parameters**, `headers(...)` determines **scoped metadata and authentication**, `bodyValue(...)` fits **already-available request body values**, and `body(...)` / `BodyInserter` fit **Publishers, forms, multipart payloads, resources, or specialized streams**. A reliable WebClient request does more than send bytes: it preserves the HTTP contract, bounds resources, prevents credential leakage, classifies errors/statuses accurately, and retries only when business semantics permit.
