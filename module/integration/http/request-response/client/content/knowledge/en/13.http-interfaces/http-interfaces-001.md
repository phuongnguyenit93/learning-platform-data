# Declaring Invocation Contracts with @HttpExchange and HTTP Method Annotations

> **Chapter:** HTTP Interface  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Designing reliable HTTP clients for service integration applications, from URIs, headers, methods, and responses to authentication, timeouts, retries, connection management, error handling, observability, and testing abnormal network scenarios.  
> **Scope:** Spring HTTP Interface (declarative HTTP client) with `@HttpExchange`, `@GetExchange`, `@PostExchange`, `@PutExchange`, `@PatchExchange`, `@DeleteExchange`, executed by a proxy via `RestClient` or `WebClient`. Examples primarily use Spring Framework 6.1+ and Java 17+.

## 1. Why declare an HTTP interface?

Suppose an ordering service calls the inventory API. A typical snippet using a fluent client:

```java
ResponseEntity<StockDto> response = restClient.get()
        .uri("/v1/stock/{sku}", sku)
        .header("X-Correlation-ID", correlationId)
        .retrieve()
        .toEntity(StockDto.class);
```

As the number of endpoints grows, repeating `get()`, `post()`, `uri()`, `contentType()`, `retrieve()`, and header rules across many places can make the integration contract difficult to read. Spring HTTP Interface allows you to describe the **HTTP method, path, headers, parameters, and return type** as a Java interface:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;

@HttpExchange(url = "/v1/stock", accept = "application/json")
public interface StockHttpApi {
    @GetExchange("/{sku}")
    ResponseEntity<StockDto> find(
            @PathVariable("sku") String sku,
            @RequestHeader("X-Correlation-ID") String correlationId);
}
```

After creating the proxy, the caller simply invokes:

```java
ResponseEntity<StockDto> response =
        stockApi.find("P-42", "request-729");
```

**That is still an HTTP request to an external service**, not a direct Java call to an object stored in memory. Spring creates a proxy to turn a Java method invocation into an HTTP exchange through an HTTP client adapter.

Key point: **annotations describe the request-sending contract; they do not guarantee reliable integration automatically**. Timeouts, connection pooling, proxy, TLS, authentication, retries, idempotency, logging, and error handling depend on how the underlying client is configured.

### Learning Outcomes

After this lesson, you can:

1. Distinguish a client-side HTTP Interface from server-side Spring MVC controller mapping.
2. Understand the role of `@HttpExchange` and HTTP-method-specific annotations.
3. Bind `@PathVariable`, `@RequestParam`, `@RequestHeader`, `@RequestBody`, and `@RequestPart` according to the API contract.
4. Create proxies using `HttpServiceProxyFactory` combined with `RestClientAdapter` or `WebClientAdapter`.
5. Choose the appropriate return type: DTO, `ResponseEntity<T>`, `Mono<T>`, `Flux<T>`.
6. Distinguish HTTP errors, transport errors, and unknown outcomes after a timeout.
7. Test requests on the wire and evaluate the trade-offs when migrating from manual code to declarative interfaces.

## 2. How HTTP Interface Works

HTTP Interface does not replace the actual HTTP client. It is a **contract and proxy layer** placed on top of an adapter.

```mermaid
flowchart LR
    A["OrderService"] --> B["InventoryHttpApi<br/>interface + annotations"]
    B --> C["HTTP service proxy<br/>HttpServiceProxyFactory"]
    C --> D["HttpExchangeAdapter"]
    D --> E["RestClientAdapter<br/>blocking"]
    D --> F["WebClientAdapter<br/>reactive"]
    E --> G["HTTP transport<br/>JDK / Apache / ..."]
    F --> H["Reactive connector<br/>Reactor Netty / ..."]
    G --> I["Inventory API / gateway"]
    H --> I
```

A Java method call such as `inventory.find("P-42", correlationId)` is translated into:

```http
GET /v1/stock/P-42 HTTP/1.1
Host: stock.example.test
Accept: application/json
X-Correlation-ID: request-729
```

Conceptual steps:

1. Java invokes a method on the **proxy** (no manual implementation per endpoint).
2. The proxy inspects `@HttpExchange` metadata and related annotations.
3. The adapter selects the method, resolves the URI template, builds headers/body, and passes them into the configured HTTP client.
4. The client executes the request over real transport: DNS, connection, TLS, proxy, timeout.
5. The response is decoded according to the return type, error handler, and message converters/codecs.
6. The caller receives the data, status/headers if the return type includes them, or an exception/error signal.

**Do not confuse `HttpServiceProxyFactory` with an HTTP server or reverse proxy.** This is a factory that creates a Java proxy object **on the side of the application calling the service**. It does not route requests over the network like Nginx or an API gateway.

## 3. Spring Versions and Related Libraries

Spring HTTP Interface and its annotations belong to the **Spring Framework 6.0 and above** ecosystem, while `RestClient` was introduced in **Spring Framework 6.1**.

| Platform | Support to Note | Practical Guidance |
| --- | --- | --- |
| Spring Framework 5.x / Boot 2.x | No Spring 6 style HTTP Interface | Do not simply import annotations and expect code to run; consider a platform upgrade plan |
| Spring Framework 6.0 | Has HTTP Interface; no RestClient yet | Can use `WebClient` and a version-compatible adapter |
| Spring Framework 6.1+ | Has `RestClient`, HTTP Interface, and corresponding adapter | Example: `RestClientAdapter` + `HttpServiceProxyFactory.builderFor(...)` |
| Newer Spring Framework lines | APIs continue to evolve; builders/adapters/utility methods may change | Check Javadoc and the exact version's dependency/BOM |

For Spring Boot projects, use the **dependency management/BOM** supported by Boot; do not arbitrarily mix `spring-web`, `spring-webflux`, and `spring-core` from different lines. Older Boot versions without Framework 6.x may also require upgrading the JDK and migrating `javax.*` APIs to `jakarta.*` when upgrading the platform.

**Components to know:**

| Component | Typical Package | Role |
| --- | --- | --- |
| `@HttpExchange` and `@GetExchange`... | `org.springframework.web.service.annotation` | Describe the HTTP contract |
| `HttpServiceProxyFactory` | `org.springframework.web.service.invoker` | Create the proxy implementation |
| `RestClient` | `org.springframework.web.client` | Synchronous HTTP client |
| `RestClientAdapter` | `org.springframework.web.client.support` | Adapter for RestClient |
| `WebClient` | `org.springframework.web.reactive.function.client` | HTTP client with reactive API |
| `WebClientAdapter` | `org.springframework.web.reactive.function.client.support` | Adapter for WebClient |
| `@PathVariable`, `@RequestParam`, `@RequestHeader`, `@RequestBody` | `org.springframework.web.bind.annotation` | Bind method arguments to the HTTP request |
| `ResponseEntity<T>` | `org.springframework.http` | Return status, headers, and body to the caller |

If a project only needs synchronous HTTP Interface with `RestClient`, `spring-web` / the corresponding starter is usually sufficient for this API. If using `WebClient` and `Mono`/`Flux`, the corresponding reactive dependencies (`spring-webflux`, Reactor, and a supported connector) are required. Do not add all of WebFlux to a synchronous application just because of the name "HTTP Interface"; choose based on actual needs.

## 4. @HttpExchange: Shared Contract for a Service

`@HttpExchange` is a general-purpose annotation that can be placed on an **interface** or a **method**, depending on usage. On an interface, it usually holds the common URI prefix, `Accept`, and other shared attributes.

```java
import org.springframework.http.MediaType;
import org.springframework.web.service.annotation.HttpExchange;

@HttpExchange(
        url = "/v1/orders",
        accept = MediaType.APPLICATION_JSON_VALUE)
public interface OrderHttpApi {
    // Methods are declared below.
}
```

When a method has:

```java
@GetExchange("/{id}")
OrderDto getById(@PathVariable("id") String id);
```

...and the HTTP client has base URL `https://orders.example.test`, the expected target request is:

```http
GET /v1/orders/order-42 HTTP/1.1
Host: orders.example.test
Accept: application/json
```

### 4.1. Attributes to Distinguish

| Attribute | Meaning | Example |
| --- | --- | --- |
| `url` | URI template, often combinable with the interface-level path | `"/v1/orders"`, `"/{id}"` |
| `method` | HTTP method name string when using general `@HttpExchange` | `"HEAD"`, `"OPTIONS"` |
| `contentType` | `Content-Type` value for the **request body** | `"application/json"` |
| `accept` | Desired media type for the **response** | `"application/json"` |

Not every method needs to specify `Content-Type`: a bodyless GET typically only needs `Accept`. Conversely, a POST with a JSON body should specify `Content-Type: application/json` if that is the API contract.

### 4.2. Method-level annotations override or supplement scope

Annotations such as `@GetExchange` and `@PostExchange` are HTTP-method-specific variants. They have a URL attribute and several exchange attributes corresponding to `@HttpExchange`. Method-level metadata is combined with interface-level metadata according to Spring's rules. **Do not guess slash-joining behavior or override precedence** when the contract depends on exact URIs; test real requests and avoid unnecessary duplicate configuration.

Example:

```java
@HttpExchange(url = "/v1/orders", accept = "application/json")
interface OrderApi {
    @GetExchange("/{id}")
    OrderDto get(@PathVariable("id") String id);

    @PostExchange(contentType = "application/json")
    ResponseEntity<OrderDto> create(@RequestBody NewOrder request);
}
```

In the case above, GET and POST share the common path `/v1/orders` but have different methods, bodies, and response semantics.

## 5. Annotations per HTTP Method

### 5.1. Mapping Table

| Annotation | HTTP Method | Typical Use Case | Notes on Retry/Idempotency |
| --- | --- | --- | --- |
| `@GetExchange` | GET | Reading resources, searching | Semantically safe; usually retryable according to policy |
| `@PostExchange` | POST | Creating resources, sending commands, starting jobs | May have side effects; needs idempotency or reconciliation before retrying |
| `@PutExchange` | PUT | Replacing a representation at a URI | Semantically idempotent when the server complies; still check preconditions and network errors |
| `@PatchExchange` | PATCH | Partially updating a resource | Not idempotent by default; depends on patch type and contract |
| `@DeleteExchange` | DELETE | Deleting a resource | Idempotent in intended effect, though responses after the first call may differ |
| `@HttpExchange(method = "HEAD", ...)` | HEAD | Reading metadata without downloading response body | Do not attempt to parse a DTO from a nonexistent response body |
| `@HttpExchange(method = "OPTIONS", ...)` | OPTIONS | Querying API capabilities | Check headers and contract; do not confuse with browser preflight |

The specialized annotation group helps readers recognize intent without looking at a `method` string. When a method without a specialized annotation is needed, `@HttpExchange(method = "...")` can be used per the adapter contract.

### 5.2. GET: fetching a resource by path variable

```java
@GetExchange("/{id}")
ResponseEntity<OrderDto> getById(
        @PathVariable("id") String orderId,
        @RequestHeader("X-Correlation-ID") String correlationId);
```

In this method:

- `@PathVariable("id")` binds `orderId` to `{id}` in the path template.
- `@RequestHeader("X-Correlation-ID")` adds a per-request header.
- `ResponseEntity<OrderDto>` preserves status, headers, and body so the caller can properly handle `200`, `304`, or statuses permitted by the contract.
- 4xx/5xx errors typically cause the underlying adapter to throw an exception according to the active status handler; the interface does not automatically decide `404 = Optional.empty()`.

### 5.3. POST: JSON body and idempotency key

```java
@PostExchange(contentType = "application/json")
ResponseEntity<OrderDto> create(
        @RequestBody NewOrder request,
        @RequestHeader("Idempotency-Key") String idempotencyKey);
```

Sample request:

```http
POST /v1/orders HTTP/1.1
Host: orders.example.test
Accept: application/json
Content-Type: application/json
Idempotency-Key: op-42

{"productId":"P-42","quantity":2}
```

**Adding `Idempotency-Key` does not automatically make POST idempotent.** It is only meaningful when the partner documents and implements duplicate-operation detection, key retention duration, handling of mismatched payloads with the same key, and retry results. For a POST whose response is lost, the client may not know whether the server created the order or not.

### 5.4. PUT: replacement and preconditions

```java
@PutExchange(url = "/{id}", contentType = "application/json")
ResponseEntity<OrderDto> replace(
        @PathVariable("id") String id,
        @RequestBody NewOrder representation,
        @RequestHeader("If-Match") String etag);
```

`If-Match` enables ETag-based preconditions under the HTTP contract. If the resource has changed, the server may return `412 Precondition Failed`; that is usually a conflict to resolve, **not a reason for the client to retry indefinitely with the same payload and same ETag**.

### 5.5. PATCH: partial updates

```java
@PatchExchange(
        url = "/{id}",
        contentType = "application/merge-patch+json")
ResponseEntity<OrderDto> updateFields(
        @PathVariable("id") String id,
        @RequestBody java.util.Map<String, Object> changes);
```

This example assumes the API supports JSON Merge Patch. Do not assume every PATCH server uses `application/merge-patch+json`, or that any arbitrary `Map` constitutes a standards-compliant partial update.

**Transport note:** Some request factories based on older APIs such as `HttpURLConnection` may not support PATCH like Apache HttpClient 5 or modern transports do. A correct annotation does not guarantee the method can be sent over every transport; test the actual request factory configuration.

### 5.6. DELETE: success does not necessarily include a body

```java
@DeleteExchange("/{id}")
ResponseEntity<Void> delete(
        @PathVariable("id") String id);
```

A successful DELETE may return `200`, `202`, or `204` depending on the contract. Use `ResponseEntity<Void>` when you need the status/headers but do not require a representation body. If `202 Accepted` is returned, the deletion request may not have completed at the time the response is received.

### 5.7. HEAD and OPTIONS with @HttpExchange

```java
@HttpExchange(method = "HEAD", url = "/{id}")
ResponseEntity<Void> head(
        @PathVariable("id") String id);

@HttpExchange(method = "OPTIONS", url = "")
ResponseEntity<Void> options();
```

HEAD contains no response message body; metadata such as `ETag` and `Last-Modified` can be read from headers. Do not create a DTO parser expecting a JSON body on HEAD. OPTIONS is only useful if the API/gateway defines a corresponding result; do not confuse every OPTIONS request with browser CORS preflight.

## 6. A Complete Interface for an Orders API

The example below includes search GET, get-by-ID GET, POST, PUT, PATCH, and DELETE. It is a **client-side contract**; the DTO records and factory are shown separately.

```java
import java.util.List;
import java.util.Map;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.service.annotation.DeleteExchange;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import org.springframework.web.service.annotation.PatchExchange;
import org.springframework.web.service.annotation.PostExchange;
import org.springframework.web.service.annotation.PutExchange;

@HttpExchange(
        url = "/v1/orders",
        accept = MediaType.APPLICATION_JSON_VALUE)
public interface OrderHttpApi {

    @GetExchange("/{id}")
    ResponseEntity<OrderDto> get(
            @PathVariable("id") String id,
            @RequestHeader("X-Correlation-ID") String correlationId);

    @GetExchange
    List<OrderDto> search(
            @RequestParam("state") String state,
            @RequestParam("limit") int limit);

    @PostExchange(contentType = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<OrderDto> create(
            @RequestBody NewOrder request,
            @RequestHeader("Idempotency-Key") String operationKey);

    @PutExchange(
            url = "/{id}",
            contentType = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<OrderDto> replace(
            @PathVariable("id") String id,
            @RequestBody NewOrder order,
            @RequestHeader("If-Match") String etag);

    @PatchExchange(
            url = "/{id}",
            contentType = "application/merge-patch+json")
    ResponseEntity<OrderDto> patch(
            @PathVariable("id") String id,
            @RequestBody Map<String, Object> changes);

    @DeleteExchange("/{id}")
    ResponseEntity<Void> delete(@PathVariable("id") String id);
}
```

Illustrative DTOs, placed in separate files or appropriate package scope:

```java
public record NewOrder(String productId, int quantity) {}

// Illustrative; if split into multiple top-level public records,
// each record must be placed in its corresponding Java file.
public record OrderDto(String id, String state, int quantity) {}
```

### 6.1. Reading the Contract from a Method

```java
List<OrderDto> orders = api.search("OPEN", 20);
```

Expected to produce a request similar to:

```http
GET /v1/orders?state=OPEN&limit=20 HTTP/1.1
Host: orders.example.test
Accept: application/json
```

However, **do not deduce a single raw query from a Java signature** when data contains spaces, `+` signs, Unicode, or repeated parameters. Encoding depends on the URI builder and adapter. Always test raw path/query if the API uses HMAC signing or has canonicalization rules.

### 6.2. Method Contract vs. Business Contract

The interface above describes how to **send an HTTP request**. It does not fully specify:

- Does `404` mean the order does not exist or a wrong route?
- What `Location`, `ETag`, and body must `201` return?
- What operation ID does `202` provide for tracking?
- What domain errors must `409` and `412` map to?
- Does `429` include `Retry-After`, and what is the backoff policy?
- Can a POST that times out after sending its body be replayed?
- How is validation data in Problem Details or vendor error JSON read?

These rules belong to the **adapter/contract and business policy**; they are not generated automatically from annotations.

## 7. Annotations for Binding Parameters, Headers, and Body

### 7.1. @PathVariable: path segment vs. query parameter

```java
@GetExchange("/{orderId}/lines/{lineId}")
OrderLineDto line(
        @PathVariable("orderId") String orderId,
        @PathVariable("lineId") String lineId);
```

`@PathVariable` is resolved from the URI template. If a value contains `/`, `?`, `#`, `%`, or Unicode, you must know how Spring encodes URI templates in your active configuration. **Do not concatenate input values into the URL via string concatenation** before calling the interface, as this can alter the path structure or produce an invalid URL.

If an identifier legitimately contains `/` under the contract, test the exact behavior of the URI builder/gateway, including encoded slash `%2F` and proxies that may decode/normalize before routing. Do not assume every server handles encoded slashes the same way.

### 7.2. @RequestParam: query and multiple values

```java
@GetExchange
List<OrderDto> search(
        @RequestParam("state") String state,
        @RequestParam("limit") int limit);
```

When used for a typical GET, parameters go into the query string according to the configured URI encoding. For example, `state=AWAITING%20PAYMENT` or another encoding per builder rules. If the backend requires repeated keys `tag=a&tag=b`, the value list and order must be tested against the contract.

Do not equate `@RequestParam` with `@RequestBody`. Query parameters reside in the URI, which commonly appears in access logs, proxies, and observability systems. **Do not pass passwords, access tokens, or refresh tokens in the query string** unless the API strictly requires it and special protections are in place.

### 7.3. @RequestHeader: static vs. dynamic

```java
@GetExchange("/{id}")
ResponseEntity<OrderDto> get(
        @PathVariable("id") String id,
        @RequestHeader("Authorization") String authorization,
        @RequestHeader("X-Correlation-ID") String correlationId);
```

Technically, headers can be passed as above, but in application design it is usually better to:

- Let a service obtain a **token provider** per security principal and pass the right Bearer token.
- Use an **interceptor/filter** for common headers that enforce security policy in one place.
- Avoid placing access tokens for multiple tenants into `defaultHeader` on a shared client.
- Never log raw `Authorization`, `Cookie`, `Proxy-Authorization`, client secrets, or custom secret headers.

If using `@RequestHeader("Authorization")`, the caller must pass the full string such as `"Bearer " + accessToken` per the contract. The annotation does not automatically refresh OAuth tokens and does not verify token audience.

### 7.4. @RequestBody: JSON, form, and streaming

```java
@PostExchange(
        url = "/v1/invoices",
        contentType = MediaType.APPLICATION_JSON_VALUE)
ResponseEntity<InvoiceDto> createInvoice(
        @RequestBody NewInvoice invoice);
```

`@RequestBody` indicates the body source comes from a Java parameter, while **actual encoding** is decided by the client's HTTP message converter/codec. For JSON to work, a converter/codec compatible with the DTO and media type is required. For streaming or very large bodies, do not assume every `@RequestBody` value is written unbuffered.

### 7.5. @RequestPart: multipart/form-data

```java
@PostExchange(
        url = "/v1/documents",
        contentType = MediaType.MULTIPART_FORM_DATA_VALUE)
ResponseEntity<UploadReceipt> upload(
        @RequestPart("metadata") DocumentMetadata metadata,
        @RequestPart("file") org.springframework.core.io.Resource file);
```

This is an illustrative multipart model. To run, the message converter/codec and `Resource` must match; you must verify **filename, part Content-Type, Content-Disposition, boundary, and size limit** against the partner API and specific transport. Do not arbitrarily set `Content-Type: multipart/form-data` with a hand-crafted boundary on the request; let the multipart encoder generate the proper boundary.

When file uploads have side effects, retrying after a timeout is not automatically safe. Idempotency or a mechanism to verify an existing upload is required.

### 7.6. Metadata Insufficient for Validation

An interface declaring:

```java
@PostExchange(contentType = "application/json")
OrderDto create(@RequestBody NewOrder request);
```

**Do not assume `quantity > 0` is validated automatically before the HTTP call**, nor assume the server will return Problem Details. Input validation (Jakarta Validation or business code), error mapping, schema checking, and contract testing still need to be designed separately.

## 8. Creating a Synchronous Proxy with RestClientAdapter

With Spring Framework 6.1+, `RestClient` is an appropriate choice for synchronous Java applications. The proxy uses `RestClientAdapter` to convert interface methods into requests.

```java
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

RestClient restClient = RestClient.builder()
        .baseUrl("https://orders.example.test")
        .defaultHeader("User-Agent", "order-integrator/1.0")
        .build();

HttpServiceProxyFactory factory = HttpServiceProxyFactory
        .builderFor(RestClientAdapter.create(restClient))
        .build();

OrderHttpApi api = factory.createClient(OrderHttpApi.class);

ResponseEntity<OrderDto> response =
        api.get("order-42", "request-729");
```

Here `api` is a Java proxy. Calling `api.get(...)` **executes a synchronous request** and waits until the call completes or fails according to timeout/transport. There is no need to call `subscribe()`.

**Remember:** `RestClientAdapter` does not automatically:

- Select the right enterprise proxy for your infrastructure.
- Configure pooling, TLS, or mTLS.
- Issue or refresh Bearer tokens.
- Set up retries, circuit breakers, or time budgets.
- Convert every 4xx/5xx into a meaningful domain exception.

These belong to `RestClient`, the request factory, interceptors/status handlers, and the application adapter layer.

### 8.1. Illustrative Spring Boot Bean

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

@Configuration
public class OrderHttpClientConfiguration {

    @Bean
    OrderHttpApi orderHttpApi(RestClient.Builder builder) {
        RestClient restClient = builder
                .baseUrl("https://orders.example.test")
                .build();

        return HttpServiceProxyFactory
                .builderFor(RestClientAdapter.create(restClient))
                .build()
                .createClient(OrderHttpApi.class);
    }
}
```

This example assumes the project has a compatible Spring Boot `RestClient.Builder` auto-configuration. Non-Boot applications can declare a builder themselves. When multiple downstreams share the same builder type, do not let the base URL/headers/credentials of one provider **leak to another provider**; manage customization and bean lifecycle clearly.

### 8.2. Preserving Apache HttpClient 5 Transport

An application that previously configured Apache HttpClient 5 with a connection pool for `RestTemplate` or `RestClient` can continue using the appropriate transport underneath `RestClientAdapter`:

```text
OrderHttpApi
  -> HttpServiceProxyFactory
  -> RestClientAdapter
  -> RestClient
  -> HttpComponentsClientHttpRequestFactory
  -> Apache HttpClient 5 + PoolingHttpClientConnectionManager
```

The benefit is changing **how the Java contract is declared** without forcing changes to TLS/proxy/pooling. However, which Spring bean owns the `CloseableHttpClient` and connection manager must be clearly specified to avoid creating one pool per method or forgetting to close resources at shutdown.

## 9. Creating a Reactive Proxy with WebClientAdapter

If the service already uses Spring WebFlux/Reactor and needs asynchronous processing, `WebClientAdapter` can be used. The interface typically declares `Mono<T>` or `Flux<T>` as the result.

```java
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@HttpExchange(url = "/v1/orders", accept = "application/json")
public interface ReactiveOrderHttpApi {

    @GetExchange("/{id}")
    Mono<OrderDto> get(@PathVariable("id") String id);

    @GetExchange
    Flux<OrderDto> list();
}
```

Creating the proxy:

```java
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.support.WebClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

WebClient webClient = WebClient.builder()
        .baseUrl("https://orders.example.test")
        .build();

ReactiveOrderHttpApi api = HttpServiceProxyFactory
        .builderFor(WebClientAdapter.create(webClient))
        .build()
        .createClient(ReactiveOrderHttpApi.class);

Mono<OrderDto> pending = api.get("order-42");
// With a typical WebClient, the request is executed when
// pending is subscribed to (WebFlux controller, StepVerifier, etc.).
```

### 9.1. Do not use RestClientAdapter and assume you get an asynchronous Mono

`RestClient` is inherently a synchronous API. If `Mono<OrderDto>` or `Flux<OrderDto>` return types per Reactive Streams are required, use **`WebClientAdapter` and an appropriate reactive transport**; do not expect changing the return type on the interface to automatically turn blocking I/O into non-blocking I/O.

### 9.2. Subscriptions and Side Effects

Calling `api.get("order-42")` with `WebClientAdapter` typically returns a cold publisher. Be careful:

```java
Mono<OrderDto> once = api.get("order-42");

// Each block() creates a new subscription:
OrderDto first = once.block();
OrderDto second = once.block();
// May result in TWO HTTP GETs.
```

For an order-creating POST returning `Mono<OrderDto>`, subscribing twice can cause two POSTs. `retry` and `repeat` can also resubscribe and replay the HTTP request. **HTTP Interface does not automatically make reactive calls exactly-once.**

### 9.3. Composing reactively instead of subscribing manually in a service

```java
public Mono<OrderDto> findOrder(String id) {
    return api.get(id)
            .doOnNext(order -> metrics.recordRead(order.state()));
}
```

`metrics` in the example is an application-defined component. In a Spring WebFlux controller, return the `Mono` so the framework subscribes; do not call `api.get(id).subscribe()` and then also return the same publisher. If tokens/correlation IDs are needed per subscription, retrieve them using a proper context/deferred composition model rather than reading a stale `ThreadLocal` at assembly time.

## 10. Choosing Return Types to Preserve Status and Headers

HTTP Interface can return the body data or a structure containing HTTP metadata, depending on the adapter.

| Typical Return Type | Information Preserved for Caller | Appropriate When |
| --- | --- | --- |
| `OrderDto` | Decoded DTO | Endpoint definitely has a body, caller does not need status/headers |
| `List<OrderDto>` | Decoded collection | Endpoint returns a moderately sized JSON collection |
| `ResponseEntity<OrderDto>` | Status, headers, and body | Need `Location`, `ETag`, status 200/201/202 |
| `ResponseEntity<Void>` | Status and headers, no body required | HEAD, DELETE 204, certain commands |
| `Mono<OrderDto>` | Publisher of 0–1 value | WebClientAdapter/reactive |
| `Flux<OrderDto>` | Publisher of 0–N values | Reactive streams or multiple elements via compatible codec |
| `Mono<ResponseEntity<OrderDto>>` | Asynchronous response metadata | Reactive use case needing status/headers |

**Do not assume 2xx always has a body.** For example:

- `200 OK` usually has a representation body, but check the endpoint contract.
- `201 Created` may include `Location` and the newly created representation.
- `202 Accepted` only means the request has been accepted; the job may not have completed yet.
- `204 No Content` has no message body, so a DTO return may be null/empty or inappropriate.

If the interface only returns `OrderDto`, the caller usually **cannot directly observe** status/`Location`/`ETag` in the result. For resource-creation or asynchronous-processing APIs, `ResponseEntity<T>` or a domain wrapper may be more appropriate.

### 10.1. Example of ResponseEntity and 202

```java
ResponseEntity<OrderDto> response =
        api.create(new NewOrder("P-42", 2), "op-42");

switch (response.getStatusCode().value()) {
    case 201 -> {
        java.net.URI created = response.getHeaders().getLocation();
        // Verify URI belongs to a trusted origin before using.
    }
    case 202 -> {
        // Track the operation per contract; do not report the job as completed.
    }
    case 200 -> {
        // Validate body and endpoint semantics.
    }
    case 204 -> {
        // Do not parse body; handle no-content result.
    }
    default -> throw new IllegalStateException(
            "Unexpected success status: " + response.getStatusCode());
}
```

The `switch` block is only to illustrate success statuses; in real code, specify the **exact statuses permitted by the contract** rather than treating all 2xx statuses as equivalent outcomes.

## 11. URI Encoding and Special Parameter Cases

In an HTTP Interface, `@PathVariable` and `@RequestParam` make code readable, but they do not automatically solve every canonical URI problem.

Suppose the caller passes:

```text
query = "c++ & java"
orderId = "team/a"
customerName = "Nguyễn Văn A"
```

Characters such as `+`, `&`, `/`, spaces, and Unicode have different meanings in **path**, **query**, and **form encoding**.

| Location | Risk | How to Test |
| --- | --- | --- |
| Path variable containing `/` | May be decoded as a separator or normalized by a gateway | Compare raw path at the server and actual route |
| Query containing `+` | Some frameworks/form-style decoders may interpret it as a space | Compare raw query and decoded value per contract |
| Query containing `&`/`=` | Data gets split into multiple params if string-concatenated | Use template/binder and verify |
| Vietnamese Unicode | UTF-8 percent-encoding differs from display representation | Inspect bytes/percent sequences |
| Already percent-encoded value | Double encoding `%` into `%25` | Do not encode twice; test raw URI |
| Repeated query | Order and occurrence count change | Verify `tag=a&tag=b` per contract |
| HMAC-signed URI | A single-byte mismatch in canonical path/query breaks the signature | Test canonicalization before/after migration |

**Do not freely place client-supplied URLs into the host/base URL** and expect `@PathVariable` to protect against SSRF. Host, scheme, port, and proxy routes must be controlled by the adapter/configuration. For redirects to another host, enforce rules so Bearer tokens and custom secret headers do not leak.

## 12. Different Annotations Do Not Replace Status/Error Policy

With `RestClientAdapter`, if the origin returns:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://orders.example.test/problems/invalid-order",
  "title": "Đơn hàng không hợp lệ",
  "status": 422,
  "detail": "quantity phải lớn hơn 0",
  "instance": "/requests/req-729"
}
```

...the interface method `create(...)` does not automatically turn this response into a domain-appropriate `InvalidOrderException`. Mapping HTTP status, media type, and body belongs to the HTTP client/status handler or adapter.

### 12.1. HTTP errors, transport errors, and unknown outcomes

| Scenario | What Does the Client Know? | Typical Action |
| --- | --- | --- |
| HTTP `400`/`422` with Problem Details | Received an HTTP error response | Read stable type/code, fix request; usually do not retry as-is |
| HTTP `401` | Auth challenge error | Refresh/fetch token per policy, do not loop infinitely |
| HTTP `403` | Insufficient permissions | Check scope/tenant, do not retry blindly |
| HTTP `409`/`412` | Conflict or precondition failed | Handle conflict/ETag according to business logic |
| HTTP `429` + `Retry-After` | Rate limit | Shed load / bounded backoff, consider idempotency |
| HTTP `503` | Has HTTP response | Conditional retry if safe and within deadline |
| Connect timeout/TLS/DNS | No HTTP response received from origin | Investigate transport/proxy/TLS, do not fabricate 500 |
| Reset after POST has sent body | Unknown whether side effect occurred | **Outcome unknown**; idempotency/reconciliation |

### 12.2. Configuring RestClient status handler on the adapter

Simple example converting HTTP `404` into an application exception:

```java
import org.springframework.web.client.RestClient;

RestClient client = RestClient.builder()
        .baseUrl("https://orders.example.test")
        .defaultStatusHandler(
                status -> status.value() == 404,
                (request, response) -> {
                    throw new OrderNotFoundException();
                })
        .build();
```

`OrderNotFoundException` is an application-defined exception. `defaultStatusHandler` is only one of the error mapping points; do not attempt to parse very large or unknown-media-type error bodies directly inside a handler without bounds.

**Security caution:** Problem Details `detail` or vendor `message` is untrusted input; it may contain PII, tokens, or stack traces. Map based on HTTP status + stable problem `type` / vendor error code; do not branch by matching natural-language message strings.

### 12.3. WebClientAdapter emits errors as signals

For a method returning `Mono<OrderDto>`, HTTP 4xx/5xx from WebClient by default typically becomes an **error signal** when a subscriber subscribes:

```java
Mono<OrderDto> fetched = reactiveApi.get("order-42")
        .onErrorResume(
                org.springframework.web.reactive.function.client
                        .WebClientResponseException.NotFound.class,
                ex -> Mono.empty());
```

Only use 404 → empty logic when the contract truly defines "order does not exist." Do not turn all errors into empty: doing so hides auth failures, rate limiting, upstream outages, and timeouts.

## 13. Where Do Auth, Proxy, Timeout, and Retry Live?

Annotations describe method/path/headers/body, whereas transport and resilience are typically configured on the **client/adapter**:

```text
HTTP Interface
  |
  +-- Declarative part: method, path, params, headers, body, return type
  |
  +-- Underlying HTTP client:
        - Base URL, TLS trust/mTLS, proxy, DNS
        - Connect/read/response timeouts and request/workflow deadline
        - Connection pool, keep-alive, resource lifecycle
        - Bearer token, client credentials, refresh/challenge
        - Redirect policy, header redaction, tracing
        - Retry/backoff/bulkhead/circuit breaker (if designed)
        - Error handler, JSON codec, and streaming
```

### 13.1. Do not put multiple users' tokens in defaultHeader

```java
// RISK when sharing a client across multiple users/tenants:
RestClient client = RestClient.builder()
        .baseUrl("https://orders.example.test")
        .defaultHeader("Authorization", "Bearer token-of-user-A")
        .build();
```

If the proxy has multiple callers, A's token may be wrongly used for B. Instead, supply the Bearer token **per principal/request** through a security interceptor/filter or a controlled method argument.

### 13.2. Connection pooling and proxy lifecycle

An HTTP service proxy typically has a long bean-like lifecycle. Do not create `RestClient`, `WebClient`, a connection manager, or a proxy **on every method invocation** unless there is a specific isolation need. Controlled reuse allows leveraging the connection pool and shared configurations.

With Apache HttpClient 5 under RestClient, response entities/streams must be properly released and the connection manager closed by its owner at shutdown. With Reactor Netty under WebClient, connection pool/event-loop resources and cancellation must be managed per the connector. **Proxy interfaces do not guarantee every resource is closed if custom code reads streams improperly.**

### 13.3. Retry is not a built-in feature of annotations

A method:

```java
@PostExchange(contentType = "application/json")
OrderDto create(@RequestBody NewOrder request);
```

...must not be replayed infinitely merely because it is declared in an HTTP Interface. When encountering a timeout after the POST has been sent, the server may already have created the order. Only design retries if:

1. The endpoint supports idempotency or has a reconciliation mechanism.
2. There is a bounded attempt count and an overall deadline.
3. There is appropriate backoff/jitter, honoring `Retry-After` when needed.
4. The request body is replayable and credentials do not leak across redirects.
5. Total attempts are tracked across the HTTP client, gateway, and service mesh.

### 13.4. Idempotent PUT and DELETE do not imply identical responses

Two DELETEs to the same target may return `204` the first time and `404` the next depending on the API; the intended effect "resource is gone" may have been achieved, yet the caller must still handle the specific contract. PUT with the same representation has idempotent semantics, yet `If-Match` may become unsatisfied after the first call; retries must account for preconditions.

## 14. Choosing HTTP Interface or Writing a Manual Client?

HTTP Interface fits well when **endpoint contracts are clear, methods are numerous, request mappings repeat**, and the team wants centralized contract testing. However, not every use case needs an annotation proxy.

| Criterion | HTTP Interface | Direct RestClient/WebClient |
| --- | --- | --- |
| Endpoint definitions | Centralized in the interface, easy to look up | Scattered in adapter code or wrapped by a gateway |
| Clarity of method/path | High when annotations are well-named | High when fluent calls sit close to business code |
| Runtime dependencies | Proxy factory and adapter | HTTP client and transport |
| Highly dynamic URI/headers | Can be awkward to express solely via annotations | Easy to customize request spec at the call site |
| Streaming/download resource control | Requires specialized return types and adapter design | Can be easier to handle responses manually |
| Retry/idempotency/timeout | Still needs underlying policies | Still needs policies |
| Domain error mapping | Still needs an adapter/wrapper | Still needs an adapter/wrapper |
| Mock/testing | Mocking the Java interface is convenient but insufficient; must test wire contract | Can mock adapter or test real HTTP |
| Contract with external provider | Does not auto-sync with OpenAPI or API versions | Does not auto-sync with OpenAPI or API versions |
| Multi-downstream/multi-tenant | Requires properly scoped proxy/client configuration | Requires properly scoped client configuration |

### 14.1. Do not equate HTTP Interface with a domain gateway

For example, `OrderHttpApi` containing `ResponseEntity<OrderDto>` and `@RequestHeader` is a **technical contract to the upstream**. Business services usually need a different abstraction:

```java
public interface OrderGateway {
    OrderStatus findStatus(String orderId);
    OrderReceipt placeOrder(CreateOrderCommand command);
}
```

An adapter implementing `OrderGateway` can use `OrderHttpApi`, translate statuses/errors into domain types, and keep auth, retries, and idempotency within the proper boundary. There is no need to propagate `ResponseEntity` or `WebClientResponseException` throughout the entire business layer.

### 14.2. Declarative interfaces are not generated automatically from OpenAPI

Spring HTTP Interface and OpenAPI serve different purposes:

- HTTP Interface: declares **how the Java client performs HTTP exchanges**.
- OpenAPI: describes the **API contract in machine-readable form**, including schemas, responses, security, and many other details.

Writing `@GetExchange("/{id}")` does not create a guarantee that the provider actually returns `200` with JSON containing all fields. If the provider supplies an OpenAPI spec, use it as the reference contract source and write **contract tests** verifying the interface matches it.

## 15. Testing: Verifying Annotations Produce the Right HTTP Request

A Java-level test:

```java
OrderHttpApi api = mock(OrderHttpApi.class);
when(api.get("order-42", "request-729")).thenReturn(response);
```

...only checks that business code invokes the interface; **it does not prove the proxy builds a GET with the right URI/headers**. You need a test that executes the proxy through an adapter and verifies the request.

### 15.1. Testing RestClientAdapter with MockRestServiceServer

JUnit Jupiter + `spring-test` example with Spring Framework 6.1+:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

class OrderHttpInterfaceContractTest {

    @Test
    void getExchangeBindsPathAndCorrelationHeader() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://orders.example.test");
        MockRestServiceServer mock =
                MockRestServiceServer.bindTo(builder).build();
        RestClient rest = builder.build();

        OrderHttpApi api = HttpServiceProxyFactory
                .builderFor(RestClientAdapter.create(rest))
                .build()
                .createClient(OrderHttpApi.class);

        mock.expect(requestTo(
                    "https://orders.example.test/v1/orders/order-42"))
                .andExpect(method(HttpMethod.GET))
                .andExpect(header("X-Correlation-ID", "request-729"))
                .andRespond(withSuccess(
                    "{\"id\":\"order-42\",\"state\":\"OPEN\","
                            + "\"quantity\":2}",
                    MediaType.APPLICATION_JSON));

        ResponseEntity<OrderDto> result =
                api.get("order-42", "request-729");

        assertEquals(200, result.getStatusCode().value());
        assertNotNull(result.getBody());
        assertEquals("order-42", result.getBody().id());
        assertEquals("OPEN", result.getBody().state());
        mock.verify();
    }
}
```

**What this test verifies:** GET method, bound path, correlation header, and DTO decoded via the converter. **What this test does not verify:** DNS, TLS/mTLS, forward proxy, connection pooling, real redirects, or TCP reset errors. Those require integration tests with a server/proxy or a test environment matching production.

### 15.2. Testing POST with Body and Idempotency-Key

Example of another contract test configuration:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: op-42

{"productId":"P-42","quantity":2}
```

Then verify:

1. The `@PostExchange` annotation sent the right method/path.
2. `@RequestBody` was serialized into the expected JSON.
3. The `Idempotency-Key` header holds the exact per-operation value.
4. `201 Created` has the right `Location` in `ResponseEntity`.
5. `422 application/problem+json` is mapped to a contract error rather than turning into an empty `OrderDto`.
6. A POST reset after the upstream receives the body **is not automatically retried** without idempotency support.

### 15.3. Testing WebClientAdapter with a Local HTTP Server

To demonstrate that **only a subscription creates a request**, use JDK `HttpServer` and `StepVerifier`. This example uses the default Reactor Netty/connector configured compatibly in the project:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.support.WebClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactiveHttpInterfaceContractTest {
    record ItemDto(String id) {}

    @org.springframework.web.service.annotation.HttpExchange(
            url = "/v1/items")
    interface ItemApi {
        @org.springframework.web.service.annotation.GetExchange("/{id}")
        Mono<ItemDto> get(
                @org.springframework.web.bind.annotation.PathVariable("id")
                String id);
    }

    @Test
    void requestIsSentOnSubscription() throws Exception {
        AtomicInteger calls = new AtomicInteger();
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/v1/items/42", exchange -> {
            calls.incrementAndGet();
            byte[] bytes = "{\"id\":\"42\"}"
                    .getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set(
                    "Content-Type", "application/json");
            exchange.sendResponseHeaders(200, bytes.length);
            try (var output = exchange.getResponseBody()) {
                output.write(bytes);
            }
        });

        server.start();
        try {
            String baseUrl = "http://127.0.0.1:"
                    + server.getAddress().getPort();
            WebClient web = WebClient.builder()
                    .baseUrl(baseUrl)
                    .build();

            ItemApi api = HttpServiceProxyFactory
                    .builderFor(WebClientAdapter.create(web))
                    .build()
                    .createClient(ItemApi.class);

            Mono<ItemDto> publisher = api.get("42");
            assertEquals(0, calls.get()); // Assembly, not subscribed yet.

            StepVerifier.create(publisher)
                    .assertNext(item -> assertEquals("42", item.id()))
                    .verifyComplete();
            assertEquals(1, calls.get());

            StepVerifier.create(publisher)
                    .assertNext(item -> assertEquals("42", item.id()))
                    .verifyComplete();
            assertEquals(2, calls.get()); // Cold publisher.
        } finally {
            server.stop(0);
        }
    }
}
```

The test uses plaintext HTTP **on loopback only**. Do not infer from it that production TLS, proxy, or authentication has been verified. When testing large requests, non-2xx responses, or streams, add protective test timeouts to avoid hanging CI.

### 15.4. Testing JSON with Unknown Fields, Empty Bodies, and Type Mismatches

An interface declaring `OrderDto` can encounter:

- JSON with new fields: does the converter ignore them or fail?
- JSON missing `id` or `state`: do the record constructor/validation allow that?
- HTTP `204` with no body: does the caller receive null/empty or an error due to expecting a DTO?
- A JSON array when the method returns a single DTO: how does the decode error behave?
- `Content-Type: text/html` from a gateway on HTTP 502: what fallback applies?
- Problem Details with `status` differing from the actual HTTP status: which status is preserved?

These scenarios must be placed in the test matrix, because annotations do not sufficiently verify schemas at runtime.

## 16. Practical Test Matrix for HTTP Interface

| Topic | Input Fixture | Expectation |
| --- | --- | --- |
| GET path | `/orders/{id}`, normal ID | Correct GET and URI |
| Query encoding | `q=c++ & java`, Unicode | Raw query matches contract; no double encoding |
| Repeated query | `tag=a&tag=b` | Preserves all values |
| Per-request headers | correlation ID and Bearer | No lost headers, no cross-tenant mix-up |
| Shared headers | `Accept`, `User-Agent` | No incorrect `Content-Type` on GET |
| POST JSON | Body DTO | Correct Content-Type, schema, and charset |
| Multipart | Metadata + file | Correct boundary/part headers/filename and size limit |
| PUT + ETag | `If-Match` | Handles 200/204 and 412 |
| PATCH | HTTP PATCH over real transport | Does not fail due to unsupported request factory |
| DELETE | `204 No Content` | Does not parse JSON body |
| HEAD | Has `ETag` but no body | Reads metadata properly |
| POST 201 | Has `Location` | Preserves URI/status and validates |
| POST 202 | Operation ID/status endpoint | Does not mark job as completed |
| Validation | `422` + Problem Details | Maps stable error code, does not string-match detail |
| Auth | 401 then refresh | No infinite loop, correct audience/token |
| Authorization | 403 | No blind retries or pointless token re-issuance |
| Conflict | 409/412 | Appropriate domain conflict |
| Rate limit | 429 + `Retry-After` | Backoff/deadline, no infinite retries |
| Gateway outage | 502/503/504 | Classifies status and handles fallback body |
| Transport error | DNS/TLS/connect timeout | Distinguished from HTTP 500 response |
| Reset after POST | Server processes then cuts response | Outcome unknown/idempotency |
| Cross-origin redirect | 302/307 to another host | Does not leak credentials or resend body improperly |
| Reactive no subscribe | Creates `Mono`, no terminal operation | No request sent yet |
| Reactive subscribe twice | One cold `Mono`, two subscribers | May produce two HTTP requests |
| Streaming | SSE/NDJSON or large file | No OOM, handles cancellation/resources |
| Pool saturation | Many concurrent requests | Bounded connection wait timeout, no leaks |
| Logs/tracing | Fake token/cookie/PII | Full redaction, accurate correlation |

## 17. Common Design Mistakes

### 17.1. Using @GetExchange, but the API call never fires

**Likely cause:** the interface uses `WebClientAdapter` and the method returns `Mono`, yet there is no subscriber. The fix is to **return/compose the publisher** up to the controller or an execution boundary with clear ownership; do not scatter `subscribe()` calls just to "force sending."

### 17.2. Interface call succeeds, but status 202 is lost

**Cause:** the method returns a DTO, losing the headers/status needed to know the response was only `202 Accepted`. Fix the contract to return `ResponseEntity<T>` or a domain model `Accepted(operationId)`. Do not treat `Mono` completion or a method return as proof that the job finished.

### 17.3. Upstream 404 turns into a 500 error in our own service

**Cause:** the exception from RestClient/WebClient propagates through the internal API layer unmapped. Define domain mapping: what "not found" means, identifying it strictly by status/stable body fields. Do not catch generic `Exception` and return null.

### 17.4. Proxy does not know the partner's base URL

**Cause:** `RestClient`/`WebClient` configuration is missing or has the wrong `baseUrl`, or proxy scopes are mixed up. Bind the base URL explicitly in bean configuration per downstream. Never allow callers to arbitrarily override the hostname from untrusted data.

### 17.5. Assuming @PostExchange makes retries safe

**Cause:** confusing declarative mapping with idempotency. You need a server contract, idempotency key or reconciliation, and per-operation retry limits. A network error with no response after a POST can leave an **unknown outcome**.

### 17.6. Replacing direct RestClient with an interface and losing the pool

**Cause:** creating a new client with a different default request factory in the proxy configuration. Explicitly retain or reconfigure the transport; measure leased/available/pending connections and p95/p99 latency. HTTP Interface does not improve performance on its own.

### 17.7. Losing Authorization when switching to @RequestHeader

**Cause:** old code had an interceptor attaching the token per principal; new code forgot to pass the token or placed one user's default token on a shared client. Reuse the properly scoped auth policy and test cross-tenant/cross-origin scenarios.

### 17.8. PATCH works on dev machine but fails in other environments

**Cause:** different request factory/transport, proxy disallowing PATCH, or gateway routing issue. The annotation expresses the method, not a guarantee that every hop supports it. Test from an environment with a network path equivalent to production.

## 18. Design Exercise: Migrating the Inventory API to HTTP Interface

### Problem Statement

The `InventorySync` system calls:

- `GET /v1/items/{sku}?warehouse=HCM` returning `200 JSON` or `404 Problem Details`.
- `POST /v1/reservations` accepting JSON, with `Idempotency-Key`, returning `201 Created` or `202 Accepted`.
- `PUT /v1/items/{sku}` requiring `If-Match`, possibly returning `412 Precondition Failed`.
- `DELETE /v1/reservations/{id}` possibly returning `204 No Content`.

The production network requires an outbound HTTP proxy and mTLS, a 60-connection limit, with cases where the gateway returns `503` and socket resets after POST.

**Practice requirements:**

1. Declare an interface with `@HttpExchange`, `@GetExchange`, `@PostExchange`, `@PutExchange`, `@DeleteExchange`, and appropriate argument annotations.
2. Decide which return types need `ResponseEntity<T>` and which can return a DTO directly. Explain why a 201/202 POST should not return only a DTO.
3. Create a synchronous `RestClientAdapter` proxy. Point out where to configure proxy, TLS/mTLS, timeouts, and pool.
4. Write a domain contract classifying 404, 412, 429, 503, and no-response timeouts.
5. Propose 8–10 HTTP contract tests, including query encoding, empty 204, 202 Accepted, 412, and reset after POST.

### Solution Guide

Suggested declaration:

```java
@HttpExchange(url = "/v1", accept = "application/json")
interface InventoryHttpApi {

    @GetExchange("/items/{sku}")
    ResponseEntity<ItemDto> getItem(
            @PathVariable("sku") String sku,
            @RequestParam("warehouse") String warehouse);

    @PostExchange(
            url = "/reservations",
            contentType = "application/json")
    ResponseEntity<ReservationDto> reserve(
            @RequestBody ReserveRequest input,
            @RequestHeader("Idempotency-Key") String key);

    @PutExchange(
            url = "/items/{sku}",
            contentType = "application/json")
    ResponseEntity<ItemDto> replaceItem(
            @PathVariable("sku") String sku,
            @RequestBody ItemDto item,
            @RequestHeader("If-Match") String etag);

    @DeleteExchange("/reservations/{id}")
    ResponseEntity<Void> cancel(
            @PathVariable("id") String reservationId);
}
```

The types `ItemDto`, `ReservationDto`, and `ReserveRequest` are DTOs that must be defined per the real contract. `RestClientAdapter` only needs to know about the configured HTTP client; proxy/mTLS/pool settings live on the **request factory/connector** and configuration beans—do not cram network parameters into per-endpoint annotations.

When `reserve(...)` experiences a reset after the server has received the body, **it cannot be determined whether the inventory reservation was created**. Keep the same idempotency key to reconcile or retry per the server contract; do not generate a new key on every attempt.

## 19. Production Readiness Checklist for HTTP Interface

- [ ] Verify Spring Framework/Boot, JDK, BOM, and compatible `HttpServiceProxyFactory` and adapter versions.
- [ ] Use `@HttpExchange` for shared URL/Accept, and method annotations to express HTTP method/path clearly.
- [ ] Use `@PathVariable`, `@RequestParam`, `@RequestHeader`, `@RequestBody`, and `@RequestPart` accurately per contract.
- [ ] Test raw URI, path slashes, Unicode, `+`, `&`, repeated queries, and avoid double encoding.
- [ ] Distinguish safe GET, PUT/DELETE idempotent in intended effect, and PATCH/POST with side-effect risks.
- [ ] Do not assume every POST with `Idempotency-Key` is safe when the server does not support it.
- [ ] Preserve status/headers in return types when needing `Location`, `ETag`, `Retry-After`, or distinguishing 201/202/204.
- [ ] Have a policy mapping HTTP 4xx/5xx/Problem Details/vendor errors to domain errors.
- [ ] Distinguish HTTP error statuses from no-response transport errors and unknown outcomes after POST.
- [ ] Use `RestClientAdapter` for synchronous calls; `WebClientAdapter` for reactive and subscription-aware return types.
- [ ] With `Mono`/`Flux`, understand each subscription/retry can issue a new request; do not subscribe twice to side-effecting POSTs.
- [ ] Do not call `block()` on a Reactor event loop or return a publisher and subscribe again uncontrollably.
- [ ] Configure base URL, TLS/mTLS, proxy, connection pooling, timeouts, and deadlines in the proper client/transport.
- [ ] Attach Bearer tokens per security principal/request; do not share a single default token across multiple tenants.
- [ ] Do not forward credentials across redirects to non-allowlisted hosts; enforce SSRF and dynamic URI controls.
- [ ] Do not log Authorization, Cookie, refresh tokens, PII, or uncontrolled response error bodies.
- [ ] Do not create a new proxy/client/pool per HTTP request; define lifecycle and close resources at shutdown.
- [ ] Maintain wire-level contract tests for GET/POST/PUT/PATCH/DELETE, 204, 202, errors, redirects, and network failures.
- [ ] Observe p95/p99 latency, status/error rates, pool pending/leased, retries, trace/correlation IDs, and business outcomes.
- [ ] Interfaces do not replace OpenAPI/schema validation, auth policies, resilience, or upstream version-upgrade processes.

**Conclusion:** Spring HTTP Interface lets you describe **"which endpoint to call, with which HTTP method, with what path/query/header/body, and what result type to receive"** via `@HttpExchange` and method-level annotations. `HttpServiceProxyFactory` turns that contract into a Java proxy, while `RestClient` or `WebClient` performs the actual HTTP exchange over real transport. Reliability does not come from writing less fluent code; it comes from **verifying the contract on the wire, choosing the right return types, configuring auth/timeouts/pools safely, handling errors, and bounding retries/idempotency** across all network conditions.
