# Mapping Path, Query, Header, Cookie, and Request Body

A Java HTTP client needs to call `GET /v1/orders/42?include=items&include=payment`, carrying `Authorization` and a partner session cookie. When creating a new order, the client sends `POST /v1/orders` with a JSON body and `Idempotency-Key`. In Spring, we can describe those requirements using an **HTTP Interface**: declaring annotated Java methods, then letting the framework generate a proxy object that executes HTTP via `RestClient` or `WebClient`.

However, concise declarations **do not guarantee the request is right**. Choosing the wrong annotation can turn a query into a body, drop repeated query values, send tokens to the wrong origin, or create POSTs whose resending cannot be controlled. The topic of this lesson is **precisely mapping each request component into a Java interface**, then verifying the actual request rather than just reading the method signature.

This lesson belongs to the **HTTP Interface** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. This knowledge supports designing reliable HTTP clients for service integration: URIs, headers, methods and responses, authentication, timeouts, retries, connection management, error handling, observability, and abnormal network testing. Examples use Java 17, Spring Framework 6.1+, and `RestClient`/`WebClient` adapters. **Support for specific annotations, parameter types, and factory methods must be verified against the Spring version in your project.**

## 1. HTTP Interface Is a Declarative Client Contract

Instead of writing directly:

```java
OrderDto order = restClient.get()
    .uri("/v1/orders/{id}", "42")
    .header("X-Request-Id", requestId)
    .retrieve()
    .body(OrderDto.class);
```

you can declare:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;

@HttpExchange(url = "/v1/orders")
public interface OrderHttpApi {

    @GetExchange("/{id}")
    ResponseEntity<OrderDto> getOrder(
        @PathVariable("id") String id,
        @RequestHeader("X-Request-Id") String requestId);
}
```

`OrderDto` is an application-defined DTO. When calling `api.getOrder("42", "trace-123")`, the HTTP service proxy maps parameters into a GET request. Creating the proxy, choosing the transport, TLS, and timeouts happen **outside the interface**.

Points to distinguish:

| Component | Role |
| --- | --- |
| `@HttpExchange` | Shared configuration for the interface or method: relative URL, HTTP method, media types if any |
| `@GetExchange` / `@PostExchange` / `@PutExchange` / `@PatchExchange` / `@DeleteExchange` | Declares the HTTP method for each operation |
| `@PathVariable` | Substitutes variables in the path template |
| `@RequestParam` | Passes request parameters, usually query parameters; representation may depend on method/media type |
| `@RequestHeader` | Passes HTTP request headers |
| `@CookieValue` | Passes a request cookie value when supported by the framework version/adapter |
| `@RequestBody` | Passes a request body, typically a DTO/JSON or adapter-compatible publisher |
| `@RequestPart` | Passes individual parts of a multipart request |
| `HttpServiceProxyFactory` | Generates a Java proxy of the interface backed by a specific HTTP adapter |

**HTTP Interface is client-side**, not a server-side controller receiving requests. `@GetExchange` in this lesson does not expose a public endpoint; it describes the request **sent out by the client**. Annotations `@PathVariable`, `@RequestParam`, `@RequestHeader`, `@CookieValue`, and `@RequestBody` use types from `org.springframework.web.bind.annotation`, but are processed in a client context.

```mermaid
flowchart TD
    I["Call OrderHttpApi.getOrder(...)"] --> P["HTTP service proxy"]
    P --> R["Build request values from annotations"]
    R --> U["URI: path + query"]
    R --> H["Headers + cookies"]
    R --> B["Request body / multipart"]
    U --> A["RestClientAdapter or WebClientAdapter"]
    H --> A
    B --> A
    A --> N["HTTP transport + TLS + timeout"]
    N --> S["Partner API"]
    S --> N
    N --> X["Response / exception to caller"]
```

## 2. A Complete Example Mapping Five Data Types

Suppose the partner contract specifies:

- `GET /v1/orders/{orderId}` supports query `expand` and requires `X-Request-Id`; a special route may use a session cookie.
- `GET /v1/orders` supports a `status` filter.
- `POST /v1/orders` accepts JSON with an idempotency key and returns `201 Created` with order details.
- `PUT /v1/orders/{orderId}` replaces the representation, optionally using `If-Match`.

```java
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.CookieValue;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import org.springframework.web.service.annotation.PostExchange;
import org.springframework.web.service.annotation.PutExchange;

@HttpExchange(
    url = "/v1/orders",
    accept = MediaType.APPLICATION_JSON_VALUE)
public interface PartnerOrderApi {

    @GetExchange("/{orderId}")
    ResponseEntity<OrderDto> getOrder(
        @PathVariable("orderId") String orderId,
        @RequestParam(name = "expand", required = false) String expand,
        @RequestHeader("X-Request-Id") String requestId);

    @GetExchange("/{orderId}/session-view")
    OrderDto getWithSession(
        @PathVariable("orderId") String orderId,
        @CookieValue("partner_session") String sessionValue);

    @GetExchange
    OrderDto[] findByStatus(
        @RequestParam("status") String status);

    @PostExchange(contentType = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<OrderDto> create(
        @RequestHeader("Idempotency-Key") String businessKey,
        @RequestBody CreateOrderRequest request);

    @PutExchange(
        url = "/{orderId}",
        contentType = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<Void> replace(
        @PathVariable("orderId") String orderId,
        @RequestHeader("If-Match") String etag,
        @RequestBody UpdateOrderRequest request);
}
```

`OrderDto`, `CreateOrderRequest`, and `UpdateOrderRequest` are application data types. Return types express **the ability to read data**; they do not guarantee the real partner always returns a body. Status and content must be checked against the contract after the proxy returns.

### How to Read a Call into HTTP

```java
ResponseEntity<OrderDto> response = api.getOrder(
    "order-42", "items", "trace-123");
```

Contractually, the equivalent request is:

```http
GET /v1/orders/order-42?expand=items HTTP/1.1
Host: api.partner.example
Accept: application/json
X-Request-Id: trace-123
```

The call:

```java
ResponseEntity<OrderDto> created = api.create(
    "intent-order-42", new CreateOrderRequest("c-7", 2));
```

is equivalent to a POST with `Content-Type: application/json`, header `Idempotency-Key`, and a body produced by the serializer. **The Idempotency-Key header does not inherently make POST idempotent**; the partner must support that mechanism.

## 3. Creating Proxies from RestClient or WebClient

An interface is a contract, **not yet an HTTP client capable of network calls**. A proxy must be created using `HttpServiceProxyFactory` and an adapter.

### 3.1. Synchronous proxy with RestClient

```java
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

RestClient restClient = RestClient.builder()
    .baseUrl("https://api.partner.example")
    .build();

HttpServiceProxyFactory proxyFactory =
    HttpServiceProxyFactory.builderFor(
        RestClientAdapter.create(restClient))
        .build();

PartnerOrderApi api =
    proxyFactory.createClient(PartnerOrderApi.class);
```

This is a Spring Framework 6.1+ example. With Spring Boot, prefer injecting the Boot-managed `RestClient.Builder` via dependency injection to inherit appropriate configurations (converters, observation/customizers when enabled), then add the base URL, transport, and partner configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

@Configuration(proxyBeanMethods = false)
public class PartnerClientConfiguration {
    @Bean
    PartnerOrderApi partnerOrderApi(RestClient.Builder builder) {
        RestClient rest = builder
            .baseUrl("https://api.partner.example")
            .build();

        HttpServiceProxyFactory factory =
            HttpServiceProxyFactory.builderFor(
                RestClientAdapter.create(rest))
                .build();
        return factory.createClient(PartnerOrderApi.class);
    }
}
```

In production, the base URL must come from validated configuration and must not contain credentials in the URL. `RestClient` is **blocking**: when calling `api.getOrder(...)` on a synchronous proxy, the caller thread waits for the result according to the transport mechanism.

### 3.2. Reactive proxy with WebClient

```java
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.support.WebClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.builder()
    .baseUrl("https://api.partner.example")
    .build();

HttpServiceProxyFactory factory =
    HttpServiceProxyFactory.builderFor(
        WebClientAdapter.create(webClient))
        .build();

ReactiveOrderApi reactiveApi =
    factory.createClient(ReactiveOrderApi.class);
```

The interface reflects reactive semantics:

```java
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import reactor.core.publisher.Mono;

@HttpExchange("/v1/orders")
public interface ReactiveOrderApi {
    @GetExchange("/{id}")
    Mono<OrderDto> getOrder(@PathVariable("id") String id);
}
```

`Mono<OrderDto>` is a publisher: I/O typically begins upon subscription. Never call `block()` on an event-loop thread. **Do not take an interface returning `Mono` and use it with a synchronous adapter without verifying return-type support**; signature contracts and adapters must align.

### 3.3. Distinguishing What Annotations Decide vs. What the Client Decides

| Configuration | Where It Lives |
| --- | --- |
| HTTP method, path, query/header/body names | Interface and annotations |
| Base URL, proxy, TLS/mTLS, truststore | RestClient/WebClient and transport |
| Connection pool, connect/read timeouts | Request factory or HTTP connector |
| JSON codec, serializer, observability | Client/Boot configuration |
| Retry, idempotency, business deadline | Adapter/business layer with full context |
| How to map `404`, `409`, `412`, invalid bodies | Client/status handler or result mapping layer |

Do not expect adding `@GetExchange` to automatically configure timeouts or retry mechanisms. Those two configurations are not part of the annotation's semantics.

## 4. `@PathVariable`: Data in the URI Path

A path variable replaces a placeholder, such as `{orderId}`:

```java
@GetExchange("/{orderId}/items/{itemId}")
ItemDto getItem(
    @PathVariable("orderId") String orderId,
    @PathVariable("itemId") String itemId);
```

Calling `getItem("order-42", "item-7")` corresponds to `/v1/orders/order-42/items/item-7` when the interface has prefix `/v1/orders`.

### 4.1. Annotation name must match placeholder name

```java
// Explicit name: easier to verify.
@GetExchange("/{id}")
OrderDto get(@PathVariable("id") String orderId);
```

Here the Java parameter is named `orderId`, while the placeholder is named `id`, and it still works because the annotation specifies the name explicitly. If the name is omitted from the annotation, inferring parameter names from bytecode/compiler settings can cause discrepancies across build environments. In public contracts/SDKs, **explicitly specify the name**.

### 4.2. Encoding and IDs with special characters

| Real ID | Risk of Raw URL Concatenation | Principle |
| --- | --- | --- |
| `order 42` | Spaces are invalid in raw URIs | Use templates/URI builder and verify percent-encoding |
| `C++` | Reserved/plus characters may be misinterpreted across layers | Verify bytes on the real request |
| `a/b` | A slash can turn one ID into two path segments | The contract must define encoding/routing for IDs |
| `a?b` | `?` can start a query string | Do not concatenate raw values into the path |
| `../admin` | Path normalization can change routing | Restrict values by contract and prevent path traversal |

**Do not** manually concatenate `"/orders/" + userId`, do not pre-encode and then let Spring encode a second time, and do not assume a slash inside a variable will retain its meaning across every proxy/gateway. For IDs allowing slashes, establish the partner's URI rules and test through the real transport and gateway.

### 4.3. Absolute URIs require origin control

Some HTTP interfaces allow a special `URI` parameter to choose a URI dynamically, depending on the adapter version:

```java
// Only use when the address has been validated by the application:
@GetExchange
OrderDto fetchAt(java.net.URI approvedUri);
```

This is an advanced feature: an absolute URI can direct requests outside the initial `baseUrl`. Never accept an arbitrary address from a user/server and send it along with `Authorization` or session cookies: there is a risk of **SSRF** and credential leakage. Enforce a scheme/host/port allowlist and control redirects.

## 5. `@RequestParam`: Query, Repeated Values, and Absent Values

A GET filter is a familiar example:

```java
@GetExchange
OrderDto[] find(
    @RequestParam("status") String status,
    @RequestParam(name = "limit", required = false) Integer limit);
```

With `find("PAID", 50)`, the expected request is:

```http
GET /v1/orders?status=PAID&limit=50 HTTP/1.1
Host: api.partner.example
```

When an optional parameter is `null`, **verify** whether the adapter omits the parameter or serializes it differently depending on the version and declaration. Some APIs distinguish `?status`, `?status=`, and omitting `status`; do not automatically assume one "identical" rule for all three.

### 5.1. Repeated values are not synonymous with CSV

These two requests may be interpreted differently by an API:

```text
/v1/orders?status=PAID&status=SHIPPED
/v1/orders?status=PAID,SHIPPED
```

Some HTTP interface methods can accept `List<String>`, an array, or `MultiValueMap` as parameters:

```java
@GetExchange
OrderDto[] findMany(
    @RequestParam("status") java.util.List<String> statuses);
```

**This is not enough to assert the wire format.** Check the `RequestParamArgumentResolver` version, conversion service, and HTTP adapter: collection types can affect how values are serialized. If the API requires repeated query params, test the actual URL received by the server to ensure **two `status` keys actually appear** and preserve order if required.

For complex dynamic queries, you can use `MultiValueMap<String,String>` or construct a properly encoded `URI` per contract, provided origin control and argument resolver compatibility are preserved.

### 5.2. Encoding special characters

The search value `C++ & Java` must not be passed via string concatenation:

```text
WRONG: ?q=C++ & Java
CORRECT in meaning: query q has the exact value "C++ & Java"
```

Depending on the URI builder and encoding mode, bytes on the wire usually require proper percent-encoding such as `C%2B%2B%20%26%20Java`. If a raw `+` is sent, a form-style query parser may interpret it as a space. Do not arbitrarily call `URLEncoder` and pass the result into a template mechanism that encodes again, as this easily produces `%252B` instead of `%2B`.

### 5.3. `@RequestParam` and form bodies are not always the same

`@RequestParam` represents "request parameters." In many GET cases, they are **query parameters**. For certain methods and media types, the framework/adapter may apply rules to produce a **form URL-encoded body**. Therefore:

- If the contract requires `POST /search?sort=desc` along with a JSON body, **test** to confirm the parameter is placed in the query as intended.
- If the contract requires `application/x-www-form-urlencoded`, pick a form model supported by the HTTP adapter rather than assuming `@RequestBody Map` automatically becomes a form.
- If the version/adapter rules are unclear, use the `RestClient`/`WebClient` API directly or explicit configuration to control the exact request.

Within a single contract, distinguish **query** from **JSON body** and **form body**, even though all three can hold name/value pairs.

## 6. `@RequestHeader`: Explicit Headers, Dynamic Headers, and Security

`@RequestHeader` places a method parameter into an HTTP header:

```java
@GetExchange("/{id}")
ResponseEntity<OrderDto> load(
    @PathVariable("id") String id,
    @RequestHeader("X-Request-Id") String requestId,
    @RequestHeader("Authorization") String authorization);
```

Example:

```java
api.load("order-42", "trace-123", "Bearer " + accessToken);
```

sends the corresponding headers. `accessToken` comes from the application's authentication manager; **never** hardcode it in source configuration files, metrics, or logs.

### 6.1. Headers needed per request

| Header | Purpose | Notes |
| --- | --- | --- |
| `Accept` | Desired response format | Can be placed on `@HttpExchange(accept=...)`; does not guarantee the server always complies |
| `Content-Type` | **Request body** format | Can be placed on `@PostExchange(contentType=...)`; does not replace serializer |
| `Authorization` | Application-level token/credential | Sensitive data, send only to the right origin |
| `X-Request-Id` or `traceparent` | Correlation/tracing | Value must be safe and contain no customer data |
| `Idempotency-Key` | Identifies one operation intent when supported by the server | Keep identical across retries of the same intent, distinct across different intents |
| `If-Match` | Conditional update via ETag | ETag quoting and strong-vs-weak per contract |
| `If-None-Match` | Conditional read or conditional creation rules | `304` or `412` have distinct meanings |

For an API needing many or dynamic headers, `HttpHeaders`/map can be passed according to signatures supported by the HTTP interface argument resolver. Avoid creating a generic `Map` that lets users directly overwrite `Host`, `Content-Length`, or `Authorization`.

### 6.2. Default headers, interceptors, and annotations differ

| Header Source | Scope |
| --- | --- |
| `@RequestHeader` on method | Value for the **current call** |
| `@HttpExchange(accept=..., contentType=...)` | Representation defaults per interface/method contract |
| `RestClient.Builder.defaultHeader(...)` or `WebClient.Builder.defaultHeader(...)` | Defaults for **one client** |
| Request interceptor/filter | Dynamically attached or centrally processed values |

Do not put partner A's `Authorization` header on a builder shared by A and B. Likewise, do not set a default `Idempotency-Key` for all POSTs. If an interceptor fetches valid tokens, avoid infinite token refresh loops on `401` and do not send tokens to another host after disallowed redirects.

### 6.3. ETag must preserve wire syntax

```java
@PutExchange(
    url = "/{id}",
    contentType = MediaType.APPLICATION_JSON_VALUE)
ResponseEntity<Void> replace(
    @PathVariable("id") String id,
    @RequestHeader("If-Match") String etag,
    @RequestBody UpdateOrderRequest replacement);
```

Invoke with `etag = "\"order-v3\""` if the server returns an ETag with matching quotes. If the first PUT succeeded but the response was lost, retrying with the old `If-Match` may receive `412 Precondition Failed`; do not conclude the first attempt failed and do not strip the precondition to overwrite.

## 7. `@CookieValue`: Request Cookies vs. the Set-Cookie Header

Some APIs use a session cookie to read resources or continue a communication session:

```java
@GetExchange("/{id}/session-view")
OrderDto getWithSession(
    @PathVariable("id") String id,
    @CookieValue("partner_session") String sessionValue);
```

The call:

```java
OrderDto result = api.getWithSession(
    "order-42", sessionFromApprovedStore);
```

represents a request carrying:

```http
GET /v1/orders/order-42/session-view HTTP/1.1
Host: api.partner.example
Cookie: partner_session=opaque-session-value
```

`sessionFromApprovedStore` is a session value **obtained by the application from a protected store**, not a hardcoded secret. Verify that your Spring HTTP Interface version supports `@CookieValue` and check how the adapter serializes special characters; otherwise, configure the `Cookie` header on the client/adapter accordingly and **test the wire request**. Do not arbitrarily concatenate cookie strings when values contain special characters.

### 7.1. `Cookie` and `Set-Cookie` are opposite directions

| Header | Sender | Meaning |
| --- | --- | --- |
| `Cookie: partner_session=...` | Client → server | Client sends an existing session cookie |
| `Set-Cookie: partner_session=...; Secure; HttpOnly` | Server → client | Server instructs setting/updating a cookie with attributes |

`Set-Cookie` **must not** be sent as a request header instead of `Cookie`. `Secure` and `HttpOnly` are attributes attached to cookies issued by the server, not a way for the client to "enable encryption" by adding them to a `Cookie` request header.

Do not assume every `RestClient`/`WebClient` automatically stores `Set-Cookie` and sends it back on subsequent calls. If a workflow needs a cookie jar/session management, explicitly configure cookie handling on the HTTP transport and verify domain, path, expiry, SameSite, Secure, and session-refresh policies.

### 7.2. Cookie security principles in adapters

- Send session cookies only to the **exact host/origin** permitted by the contract; control dynamic URIs and redirects.
- Never log or place raw cookies into trace/span attributes; use correlation IDs without secrets.
- Do not share a common cookie across multiple users/tenants in a singleton client when session data differs.
- Never use user input as a raw `Cookie` header without validation/encoding.
- Do not confuse authentication cookies with `Authorization: Bearer ...`: the server may require one or both mechanisms per the contract.
- When the API uses CSRF protection, cookies may need to be paired with a CSRF token/header per server design; sending the cookie alone does not prove a valid request.

## 8. `@RequestBody`: JSON, Text, Binary, and Replayability

`@RequestBody` tells the proxy that an argument is the **HTTP request payload**. Order creation example:

```java
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.service.annotation.PostExchange;

@PostExchange(
    url = "/v1/orders",
    contentType = MediaType.APPLICATION_JSON_VALUE,
    accept = MediaType.APPLICATION_JSON_VALUE)
ResponseEntity<OrderDto> createOrder(
    @RequestHeader("Idempotency-Key") String key,
    @RequestBody CreateOrderRequest body);
```

Suppose:

```java
public record CreateOrderRequest(String customerId, int quantity) {}
public record OrderDto(String id, String status) {}
```

and you call:

```java
ResponseEntity<OrderDto> result = api.createOrder(
    "order-create-intent-42",
    new CreateOrderRequest("c-7", 2));
```

then the expected request carries:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-create-intent-42

{"customerId":"c-7","quantity":2}
```

JSON field ordering may vary by serializer; what must be verified are **values and schema**. `@RequestBody` does not automatically validate the input DTO or guarantee Jackson is configured. Without a compatible converter, sending the request can fail before an HTTP response is received.

### 8.1. Body must match the right method and media type

| Method | Common Body | What to Watch Out For |
| --- | --- | --- |
| GET/HEAD | Usually no request body | Avoid bodies because many servers/proxies have inconsistent handling |
| POST | JSON, form, multipart, or binary per contract | Not idempotent by default; prevent duplicate creation |
| PUT | Full replacement representation of resource | Idempotent under HTTP for intended effect, but needs preconditions to avoid lost updates |
| PATCH | JSON Patch/Merge Patch or another format | Not idempotent by default; use specific `Content-Type` |
| DELETE | Usually no body | If the API requires a body, ensure a clear contract and test transport support |

Do not use `@RequestParam` to replace a JSON body just because both share fields `customerId` and `quantity`. Query, form, and JSON are distinct representation types.

### 8.2. Empty body is not synonymous with JSON null

A `204` response with no content after PUT/PATCH is valid if defined by the contract; in that case the interface can return `ResponseEntity<Void>`. Conversely, a `GET 200` expecting `OrderDto` that returns an empty body is an **invalid remote response**—do not silently return a default `new OrderDto()`.

The same holds for request bodies:

- Sending no body (0 bytes) differs from a body containing the JSON literal `null`.
- JSON `{}` differs from an object with all fields present but empty values.
- Sending a body with `Content-Type: application/json` does not prove the bytes are valid JSON.

### 8.3. Publishers and streaming belong to reactive adapters

With `WebClientAdapter` and an interface returning `Mono`, the body can be declared as `Mono<CreateOrderRequest>` where supported by the version:

```java
@PostExchange(
    url = "/v1/orders",
    contentType = MediaType.APPLICATION_JSON_VALUE)
Mono<OrderDto> createReactive(
    @RequestHeader("Idempotency-Key") String key,
    @RequestBody Mono<CreateOrderRequest> body);
```

`Mono`/`Flux` only have proper semantics when the adapter and codec handle reactive publishers. **Do not** assume blocking `RestClientAdapter` can pass any publisher without conversion. For one-shot streaming sources (partially read sockets/files), retries can fail or send a different body; design a replayable source if business logic permits retries.

### 8.4. Replayable body and idempotency are two different things

A JSON body as a record can be re-serialized, yet `POST /payments` can still **create two transactions** when the first response is lost. If the API supports `Idempotency-Key`:

1. Use the **same key** for all attempts of a single payment intent.
2. Keep the payload compatible with that key per provider terms.
3. Never reuse the key for a new transaction.
4. Respect TTL, deduplication scope, rate limits, and how the server returns repeated results.
5. When no guarantee exists, call a lookup/reconciliation API before resending.

**The proxy's ability to build a new request from a method call does not determine whether the operation is safe to retry.**

## 9. `@RequestPart` and Multipart When a Body Has Multiple Parts

`@RequestBody` represents **a single body**; when an API requires uploading a file alongside metadata using `multipart/form-data`, use `@RequestPart` for each part:

```java
import org.springframework.core.io.Resource;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.service.annotation.PostExchange;

@PostExchange(
    url = "/v1/orders/{id}/attachments",
    contentType = MediaType.MULTIPART_FORM_DATA_VALUE)
ResponseEntity<Void> uploadAttachment(
    @PathVariable("id") String id,
    @RequestPart("description") String description,
    @RequestPart("file") Resource file);
```

Application side:

```java
import org.springframework.core.io.FileSystemResource;

ResponseEntity<Void> uploaded = api.uploadAttachment(
    "order-42",
    "Hóa đơn",
    new FileSystemResource("/data/uploads/invoice.pdf"));
```

Typically the multipart writer generates the boundary and part metadata. **Do not set a fixed boundary manually** that does not match the actual body. Verify:

- Part names match the contract (`description`, `file`).
- `filename` and file media type are appropriate.
- The file exists, does not change between retries, and is read only from approved paths.
- File size, timeout, quota, and stream lifecycle are controlled.
- Actual codec/transport supports multipart for that `Resource` or publisher type.

For dedicated JSON metadata inside multipart, part types carrying `Content-Type: application/json` can be used if supported by the adapter/version, or `RestClient`/`WebClient` can be used directly with `MultipartBodyBuilder` when fine-grained control is needed.

Do not confuse multipart with URL-encoded forms or JSON:

| Body Type | Content-Type | How to Model |
| --- | --- | --- |
| JSON object | `application/json` | `@RequestBody CreateOrderRequest` |
| JSON Merge Patch | `application/merge-patch+json` | `@RequestBody` with DTO/JSON and exact media type |
| URL-encoded form | `application/x-www-form-urlencoded` | Request parameters/form writer per adapter; test wire format |
| Multipart file + metadata | `multipart/form-data` | `@RequestPart` or multipart builder |
| Binary file stream | `application/octet-stream` | Resource/streaming body per contract |

## 10. Response Mapping Does Not Depend on Request Annotations Being Correct

If the method:

```java
@GetExchange("/{id}")
OrderDto get(@PathVariable("id") String id);
```

returns `OrderDto`, the proxy can deserialize the response into an object. Yet operational questions remain:

- How are `GET 200` responses with invalid-schema or empty JSON bodies handled?
- Is `GET 404` mapped to not-found, or is it a route/authorization error?
- If `GET 503` returns gateway HTML, is the status preserved?
- Does `POST 201` need to read `Location` or only the body?
- Is `PUT 204` with no body considered success?

If status and headers are needed, use `ResponseEntity<T>`; with `RestClientAdapter`, error HTTP statuses by default typically result in exceptions. With `WebClientAdapter` and reactive return types, errors can be emitted as reactive error signals. That difference **does not change the meaning of parameter annotations**.

Example preserving ETag:

```java
@GetExchange("/{id}")
ResponseEntity<OrderDto> getWithMetadata(
    @PathVariable("id") String id);
```

```java
ResponseEntity<OrderDto> response = api.getWithMetadata("order-42");
String etag = response.getHeaders().getETag();
OrderDto order = response.getBody();
```

If the contract mandates a JSON object on `200`, check `order != null` and validate the DTO. `ResponseEntity` does not turn invalid JSON into valid data.

## 11. Handling HTTP Errors and Timeouts When Using HTTP Interface

HTTP Interface reduces request-building code, yet **does not hide failures**:

| Failure | Semantics | Suggested Policy |
| --- | --- | --- |
| HTTP `401`/`403` | Server returned a credential/permission status | Check token/permissions, do not retry infinitely |
| HTTP `404` | Endpoint/resource not found per response | Map to not-found only if the contract states so |
| HTTP `409`/`412` | Business conflict or precondition failure | Re-read/resolve, do not strip ETag to overwrite |
| HTTP `429` | Quota/rate limit | Honor `Retry-After` and budget/deadline as appropriate |
| HTTP `502`/`503`/`504` | Gateway/upstream error | Preserve status, consider retry per method/idempotency |
| DNS/TLS/connect/read timeout | I/O error, possibly no HTTP response received | Do not fabricate status `500`/`503` |
| Malformed JSON or wrong Content-Type | Response violates contract | Report invalid remote response, do not retry infinitely by default |
| POST timeout after sending body | Unknown whether server committed | Look up outcome/idempotency before retrying |

A client using `RestClient` can catch:

```java
import org.springframework.web.client.HttpStatusCodeException;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClientException;

try {
    ResponseEntity<OrderDto> order =
        api.getOrder("order-42", "items", "trace-123");
} catch (HttpStatusCodeException ex) {
    int status = ex.getStatusCode().value();
    // Classify HTTP error; do not log raw error body.
} catch (ResourceAccessException ex) {
    // Connection / TLS / timeout error; do not fabricate HTTP status.
} catch (RestClientException ex) {
    // Converter, configuration, or other HTTP client error.
}
```

With `WebClient`, returning `Mono<T>` or `Flux<T>`, use `onErrorResume`/`onErrorMap` selectively; do not turn every error into `Mono.empty()` because doing so masks outages as "no data."

**Timeouts, pools, and TLS are not configured via `@GetExchange` or `@RequestBody`.** They live in the HTTP transport used by the proxy. Each partner may need distinct connect/read timeouts, overall deadlines, and concurrency limits.

## 12. Testing Annotations with Real Requests, Not Just Mocking the Interface

If you only Mockito `PartnerOrderApi` to return a desired `OrderDto`, you **have not tested** path variables, encoding, headers, cookies, or body on the wire. To catch mapping errors, build a real proxy with an HTTP test client/stub.

### 12.1. Testing with RestClient.Builder and MockRestServiceServer

JUnit 5 + Spring Test example. The test uses a minimal interface and verifies GET passes the right path, header, and query; the code uses real `HttpServiceProxyFactory` and `RestClientAdapter`.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.header;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

class OrderHttpInterfaceTest {
    record OrderDto(String id, String status) {}

    @HttpExchange("/v1/orders")
    interface TestApi {
        @GetExchange("/{id}")
        ResponseEntity<OrderDto> get(
            @PathVariable("id") String id,
            @RequestParam("expand") String expand,
            @RequestHeader("X-Request-Id") String requestId);
    }

    @Test
    void mapsPathQueryAndHeader() {
        RestClient.Builder builder = RestClient.builder();
        MockRestServiceServer server =
            MockRestServiceServer.bindTo(builder).build();

        RestClient restClient = builder
            .baseUrl("https://api.partner.example")
            .build();
        TestApi api = HttpServiceProxyFactory
            .builderFor(RestClientAdapter.create(restClient))
            .build()
            .createClient(TestApi.class);

        server.expect(requestTo(
                "https://api.partner.example/v1/orders/order-42?expand=items"))
            .andExpect(method(HttpMethod.GET))
            .andExpect(header("X-Request-Id", "trace-123"))
            .andRespond(withSuccess(
                "{\"id\":\"order-42\",\"status\":\"PAID\"}",
                MediaType.APPLICATION_JSON));

        ResponseEntity<OrderDto> result =
            api.get("order-42", "items", "trace-123");

        assertEquals(200, result.getStatusCode().value());
        assertNotNull(result.getBody());
        assertEquals("order-42", result.getBody().id());
        server.verify();
    }
}
```

The example requires `spring-web`, `spring-test`, a JSON converter (typically Jackson), and JUnit 5. `MockRestServiceServer` tests annotations and converters **without real networking**; it does not prove how the transport handles TLS, proxies, DNS, or connection resets.

### 12.2. Testing cookies, JSON request body, and idempotency header

The second test ensures **cookies go in the `Cookie` request header**, not `Set-Cookie`; meanwhile the JSON body is serialized and the idempotency key applies to the order-creation request. The example uses the same dependency set as the previous test:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.bind.annotation.CookieValue;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.annotation.HttpExchange;
import org.springframework.web.service.annotation.PostExchange;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

class OrderHttpCookieBodyTest {
    record CreateOrderRequest(String customerId, int quantity) {}
    record OrderDto(String id, String status) {}

    @HttpExchange("/v1/orders")
    interface CreateApi {
        @PostExchange(contentType = MediaType.APPLICATION_JSON_VALUE)
        ResponseEntity<OrderDto> create(
            @CookieValue("partner_session") String session,
            @RequestHeader("Idempotency-Key") String key,
            @RequestBody CreateOrderRequest request);
    }

    @Test
    void sendsCookieHeadersAndJsonBody() {
        RestClient.Builder builder = RestClient.builder();
        MockRestServiceServer server =
            MockRestServiceServer.bindTo(builder).build();
        RestClient client = builder
            .baseUrl("https://api.partner.example")
            .build();

        CreateApi api = HttpServiceProxyFactory
            .builderFor(RestClientAdapter.create(client))
            .build()
            .createClient(CreateApi.class);

        server.expect(requestTo(
                "https://api.partner.example/v1/orders"))
            .andExpect(method(HttpMethod.POST))
            .andExpect(header(HttpHeaders.COOKIE,
                "partner_session=test-session"))
            .andExpect(header("Idempotency-Key", "intent-42"))
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON))
            .andExpect(jsonPath("$.customerId").value("c-7"))
            .andExpect(jsonPath("$.quantity").value(2))
            .andRespond(withStatus(HttpStatus.CREATED)
                .contentType(MediaType.APPLICATION_JSON)
                .header(HttpHeaders.LOCATION, "/v1/orders/order-42")
                .body("{\"id\":\"order-42\",\"status\":\"NEW\"}"));

        ResponseEntity<OrderDto> response = api.create(
            "test-session", "intent-42",
            new CreateOrderRequest("c-7", 2));

        assertEquals(201, response.getStatusCode().value());
        assertNotNull(response.getHeaders().getLocation());
        assertEquals("order-42", response.getBody().id());
        server.verify();
    }
}
```

The `test-session` value is just a dummy fixture. If your project's Spring HTTP Interface version does not support `@CookieValue` as above, replace it with controlled `Cookie` request header creation (e.g., `@RequestHeader(HttpHeaders.COOKIE)`) and re-verify all fixtures against the version; do not skip cookie test cases.

With `MockRestServiceServer`, `jsonPath(...)` and `content().contentTypeCompatibleWith(...)` check data against the wire contract without depending on JSON property order. If using a real HTTP stub like MockWebServer/WireMock, raw bytes, paths, and responses over transport can also be verified.

### 12.3. Mandatory Test Matrix

| Input / Response | Result to Assert |
| --- | --- |
| Path variable `order-42` | Path contains exact `/v1/orders/order-42` |
| Path variable with `?`, space, Unicode | Does not turn data into a new query/path |
| Path variable with `/` | Contract and percent-encoding handled accurately |
| Query `status=PAID` | Contains exactly one parameter |
| Query `status` repeated two values | Preserves both values, does not auto-convert to CSV |
| Query `q=C++ & Java` | Server parses `C++ & Java`, no double-encoding |
| Optional query `null` | Absent or represented per API rules |
| `@RequestHeader("X-Request-Id")` | Header sent accurately on every call |
| Authorization and cross-origin redirect | Credential not sent to an unknown origin |
| `@CookieValue("partner_session")` | `Cookie` has right name/value; not confused with `Set-Cookie` |
| Cookie containing special characters | Value handled per supported cookie rules, no header injection |
| POST `@RequestBody` JSON | Body fields/schema and Content-Type are accurate |
| POST missing body / JSON null | Mapping reflects the contract properly |
| POST with Idempotency-Key | Key stays identical across retries of the same intent, server deduplicates |
| PATCH JSON Merge Patch + If-Match | Correct media type and header, `412` properly classified |
| Multipart `@RequestPart` | Correct part name, filename, content type, and bytes |
| `GET 200` empty body | Adapter reports contract error if DTO is required |
| `PUT 204` no body | Treated as success if contract permits |
| HTTP `404`/`409`/`429`/`503` | Status preserved, error not parsed as success DTO |
| TLS, timeout, mid-response-body reset | Transport errors kept distinct from HTTP status |
| Concurrent load, body streaming | Timeout/pool/buffer/cleanup remain stable |

**Do not trust the wire format solely because annotations look right.** Having a proxy factory does not guarantee query, cookie, or multipart encoding behaves identically across every Spring version and transport. Tests must assert the request actually received by an HTTP endpoint.

## 13. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `@PathVariable` when placeholder name differs | URI fails to expand as expected | Specify `@PathVariable("id")` explicitly |
| Concatenating raw ID/query into URL template | Query injection, wrong path, or double-encoding | Use variables and test raw URI |
| Assuming `List<String>` always becomes repeated query | API receives CSV or misses a value | Test wire serialization/adapter |
| Confusing `@RequestParam` with JSON body | Places fields in the wrong location | Use `@RequestBody` and correct Content-Type |
| Using `@RequestHeader` with unvalidated token input | Secret leak / header injection | Protected token source, verify origin |
| Sending `Set-Cookie` as a request header | Server does not receive session cookie | Use `Cookie`/`@CookieValue` properly |
| Sharing a singleton cookie across multiple users | Session data leaks between users | Per-user/per-call cookie, not global |
| Sending multipart via JSON `@RequestBody` | Server lacks file part | `@RequestPart` or multipart writer |
| Using the same idempotency key for every POST | Server rejects or erroneously merges operations | Separate key per intent |
| Retrying after POST timeout just because body is replayable | Duplicate orders/payments created | Deduplication and reconciliation |
| Creating interface proxy without configuring timeouts | Callers can hang indefinitely | Configure request factory/connector |
| Returning `OrderDto` when ETag is needed | Status/metadata lost | `ResponseEntity<OrderDto>` |
| Replacing all errors with `null`/`Mono.empty()` | Masks outages and violates contract | Classify HTTP, transport, decode, business errors |
| Only mocking the interface in tests | Fails to catch wrong annotations or encoding | MockRestServiceServer/HTTP stub with real proxy |

## 14. Self-Check Exercises

**Question 1.** The contract URI is `GET /v1/accounts/a-7/orders/order-42?expand=items`. Which annotations represent the path and query?

**Hint:** Use `@GetExchange("/{accountId}/orders/{orderId}")` on an interface with prefix `/v1/accounts`; `@PathVariable("accountId")`, `@PathVariable("orderId")`, and `@RequestParam("expand")`.

**Question 2.** For `?status=READY&status=SHIPPED`, can you pass `"READY,SHIPPED"` to a single `@RequestParam("status") String` and assume it is equivalent?

**Answer:** No. The two query forms can have different meanings. You must choose the serializer style required by the contract and test the number of occurrences of the key.

**Question 3.** An invoice-creation API requires a JSON body and `Idempotency-Key`. Where should they be placed?

**Answer:** `@RequestBody InvoiceRequest` for JSON; `@RequestHeader("Idempotency-Key") String key` for the key, and `@PostExchange(contentType="application/json")`. Server-side deduplication support is needed before retrying.

**Question 4.** A session cookie obtained from a response is `Set-Cookie: session=abc; Secure; HttpOnly`. Does the next request need to send the full `Set-Cookie` line?

**Answer:** No. The client sends `Cookie: session=abc` per cookie scoping rules. `Secure` and `HttpOnly` are attributes set by the server and managed by the cookie store mechanism.

**Question 5.** Why should you avoid `@RequestBody byte[]` holding an entire 4 GB file in an application handling many concurrent requests?

**Answer:** There is a risk of excessive heap usage. Consider streaming/resource sources, appropriate transport and buffering, with timeouts/concurrency limits and cancellation/resource-closing tests.

**Question 6.** A `RestClient` proxy calls POST and receives a timeout. Can the method immediately be called a second time to retry?

**Answer:** Not by default. A new proxy call can resend the JSON, yet the server may have already committed the transaction. An idempotency contract or lookup/reconciliation is required.

**Question 7.** Is mocking `PartnerOrderApi` to return a DTO sufficient to verify annotation mappings?

**Answer:** No. Mocking the interface bypasses the proxy and request serialization. You need to test the proxy with a Spring test server and, when needed, over real HTTP transport.

## 15. Production Checklist for HTTP Interface

- [ ] Each method declares the HTTP method and path matching the API contract; `@HttpExchange` keeps a clear prefix.
- [ ] `@PathVariable` has explicit names, encodes path variables properly, and never concatenates input into URLs.
- [ ] `@RequestParam` properly handles repeated queries, empty/absent values, `+`, `&`, and percent-encoding.
- [ ] Distinguish request query, form body, and JSON body; test actual parameter placement.
- [ ] `@RequestHeader` puts metadata/credentials only into the intended request and intended origin.
- [ ] `@CookieValue`/`Cookie` uses the right request direction; session cookies never mix across users/tenants.
- [ ] `@RequestBody` has the right `Content-Type`; serializer/DTO validation fits the contract.
- [ ] `@RequestPart` is used for multipart; verify part names, media types, sizes, and file sources.
- [ ] Choose `ResponseEntity<T>` when needing status/ETag/Location; distinguish bodyless 204 from 200 missing a body.
- [ ] Proxy uses `RestClientAdapter` or `WebClientAdapter` matching sync/reactive return types.
- [ ] Transport has TLS/hostname validation, timeouts, pooling, concurrency limits, and operational deadlines.
- [ ] Retries follow idempotency and body replayability; do not retry side-effecting POSTs merely due to timeouts.
- [ ] HTTP, transport, and JSON/schema errors are classified separately; do not fabricate HTTP statuses for I/O errors.
- [ ] Traces/logs/metrics do not contain tokens, cookies, sensitive raw queries, or transaction bodies.
- [ ] Real proxy tests cover path/query/header/cookie/body, error statuses, TLS, resets, and high-load scenarios.

**Takeaway:** **`@PathVariable`** places data into the *URI path*; **`@RequestParam`** represents *request parameters* (usually query, though form/media type must be verified); **`@RequestHeader`** and **`@CookieValue`** place *metadata and cookies*; **`@RequestBody`** or **`@RequestPart`** supplies the *payload*. HTTP Interface keeps Java contract definitions concise, yet reliability comes from how proxies are constructed, verifying wire formats, protecting credentials, handling errors/statuses, and making retry decisions aligned with business semantics.
