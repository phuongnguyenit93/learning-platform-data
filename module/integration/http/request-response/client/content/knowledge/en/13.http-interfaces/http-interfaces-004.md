# Creating Proxies with HttpServiceProxyFactory

In HTTP integration applications, code calling `RestClient` or `WebClient` often repeats the same boilerplate: picking the method, building the URI, adding queries/headers, sending the body, decoding the response, and classifying errors. Across many endpoints of the same partner, hand-writing those operations in every service easily leads to wrong URIs, omitted `Accept` headers, wrong `Content-Type`, or mixed authentication policies.

Spring's **HTTP Interface** lets you describe an HTTP call contract using an **annotated Java interface**. `HttpServiceProxyFactory` creates a proxy implementing that interface and translates method invocations into HTTP requests through an adapter backed by `RestClient`, `WebClient`, or `RestTemplate`.

This lesson belongs to the **HTTP Interface** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module, focusing on Spring Framework 6.1 and Spring Boot 3.3 on Java 21. The goal is not merely creating a proxy, but establishing clear boundaries for URIs, methods, headers, authentication, timeouts, retries, connection pools, error handling, observability, and testing in a reliable HTTP client.

## 1. What Is a Proxy and What Does It Actually Do?

Suppose `OrderService` needs to call the Inventory API:

```http
GET /v1/stock?sku=ABC-123 HTTP/1.1
Host: inventory.example.com
Accept: application/json
Authorization: Bearer <access-token>
```

When using HTTP Interface, business code can look like a Java call:

```java
StockResponse stock = inventoryApi.getStock(
        "ABC-123", "Bearer " + token);
```

This **does not mean** the Inventory API runs inside the same JVM. `inventoryApi` is a **client proxy**; invoking the method sends an HTTP request per the constructed configuration.

```mermaid
flowchart TD
    A["OrderService calls inventoryApi.getStock(...)"] --> B["Proxy implementing interface"]
    C["@HttpExchange / @GetExchange / @RequestParam"] --> B
    B --> D["HttpServiceProxyFactory"]
    D --> E["HttpExchangeAdapter"]
    E --> F{"Underlying HTTP client"}
    F --> G["Synchronous RestClient"]
    F --> H["Reactive WebClient"]
    F --> I["Synchronous RestTemplate"]
    G --> J["HTTP transport: URI, TLS, pool, timeout"]
    H --> J
    I --> J
    J --> K["Inventory API / Gateway"]
```

Separation of responsibilities:

| Component | Responsible For | Does Not Provide Automatically |
|---|---|---|
| Annotated Java interface | Contract for method/path/query/header/body and return type | HTTP server, service discovery, network reliability |
| `HttpServiceProxyFactory` | Creating a proxy object that invokes HTTP per the interface | TCP connection pool, mTLS, timeouts, retries |
| `HttpExchangeAdapter` | Bridging the proxy to the actual HTTP client | Business logic and idempotency |
| `RestClient` / `WebClient` | Sending requests, reading responses, handling statuses/codecs | Guaranteeing valid business schemas |
| Underlying HTTP transport | DNS, TCP/TLS, proxy, connections, and transport-specific timers | Controlling external payment transactions |
| Application gateway/adapter | Mapping errors to domain concepts, validation, deadlines, contract-based retries | Should not mask all errors as `null` |

**A proxy simplifies HTTP calls; it does not turn an unreliable network into a reliable local call.** Connection failures, timeouts after sending a `POST`, and schema-invalid responses still require handling.

## 2. Declaring Interfaces with @HttpExchange and HTTP Method Annotations

Spring Framework 6.1 supports `@HttpExchange` at the interface and method levels. Shorthand annotations include `@GetExchange`, `@PostExchange`, `@PutExchange`, `@PatchExchange`, and `@DeleteExchange`.

Example contract calling the Inventory API:

```java
package example.inventory;

import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import org.springframework.web.service.annotation.PostExchange;

@HttpExchange(url = "/v1", accept = MediaType.APPLICATION_JSON_VALUE)
public interface InventoryHttpApi {

    @GetExchange("/stock")
    StockResponse getStock(
            @RequestParam("sku") String rawSku,
            @RequestHeader("Authorization") String authorization);

    @PostExchange(
            url = "/reservations",
            contentType = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<ReservationResponse> reserve(
            @RequestBody ReservationRequest body,
            @RequestHeader("Authorization") String authorization,
            @RequestHeader("Idempotency-Key") String idempotencyKey);
}
```

DTOs on Java 21:

```java
package example.inventory;

public record StockResponse(String sku, Integer available) {}

public record ReservationRequest(String sku, int quantity) {}

public record ReservationResponse(
        String reservationId,
        String state) {}
```

Explanation:

1. `@HttpExchange(url = "/v1")` declares the shared path prefix for the interface without a host; the host comes from the underlying client.
2. `@GetExchange("/stock")` maps `getStock` to an HTTP GET.
3. `@RequestParam("sku")` places the value into the query; pass the **raw value** rather than pre-percent-encoding it yourself.
4. `@RequestHeader("Authorization")` adds the header to the **specific request**, helping avoid mixing tokens across callers.
5. `@PostExchange(contentType = "application/json")` specifies the request body is JSON per contract; `@RequestBody` supplies the body to the serializer.
6. `ResponseEntity<ReservationResponse>` retains the HTTP status and headers if the API needs to distinguish `201 Created` from other responses.

On this interface, `accept = application/json` specifies the response media type the client expects; it does not guarantee the server returns valid JSON for every status. Error responses may use `application/problem+json` and require handling at the client/adapter layer.

### Annotations have distinct responsibilities

| Annotation | Effect | Example |
|---|---|---|
| `@HttpExchange` | Shared contract or custom method | `@HttpExchange(url="/v1")` |
| `@GetExchange` | Calls GET | `@GetExchange("/stock")` |
| `@PostExchange` | Calls POST | `@PostExchange(contentType="application/json")` |
| `@PutExchange` | Calls PUT | Updates/replaces a resource per contract |
| `@PatchExchange` | Calls PATCH | Requires semantically accurate patch media type |
| `@DeleteExchange` | Calls DELETE | Deletes per contract |
| `@PathVariable` | Fills a path variable | `/items/{id}` |
| `@RequestParam` | Query param or form field depending on media type | `sku=ABC-123` |
| `@RequestHeader` | Request header | `Authorization`, `If-Match` |
| `@RequestBody` | Request body representation | JSON DTO |
| `@RequestPart` | Part of a multipart body | File + metadata |
| `@CookieValue` | Request cookie | When the API truly relies on cookies |

Choose annotations based on the API's HTTP semantics, not just the Java method name. For example, JSON Patch may require `Content-Type: application/json-patch+json` and cannot be replaced by `application/json` just because the body is valid JSON.

## 3. HttpServiceProxyFactory: Four Steps to Create a Proxy

Given a defined interface, creating a proxy consists of:

1. **Creating the HTTP client** configured with base URI and transport.
2. **Creating the appropriate adapter** for the HTTP client.
3. **Building the factory** via `HttpServiceProxyFactory.builderFor(adapter).build()`.
4. **Creating the proxy** via `factory.createClient(InventoryHttpApi.class)`.

Complete example with Spring Framework 6.1 `RestClient`:

```java
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

RestClient restClient = RestClient.builder()
        .baseUrl("https://inventory.example.com")
        .build();

RestClientAdapter adapter = RestClientAdapter.create(restClient);

HttpServiceProxyFactory proxyFactory =
        HttpServiceProxyFactory.builderFor(adapter).build();

InventoryHttpApi inventoryApi =
        proxyFactory.createClient(InventoryHttpApi.class);
```

Then:

```java
StockResponse response = inventoryApi.getStock(
        "ABC-123", "Bearer " + token);

if (response == null
        || response.available() == null
        || response.available() < 0) {
    throw new IllegalStateException(
            "Invalid Inventory API response");
}
```

**This is an HTTP client proxy, not a Spring bean automatically generated solely from having `@HttpExchange`.** Standard Spring Boot 3.3 requires explicit bean configuration code to create the proxy, or custom infrastructure added by your organization. Putting annotations on an interface does not make Boot automatically discover base URLs, tokens, timeouts, or service discovery.

### builderFor vs. legacy APIs

For Spring Framework **6.1**, use:

```java
HttpServiceProxyFactory.builderFor(adapter).build();
```

The older `HttpServiceProxyFactory.builder(HttpClientAdapter)` API was deprecated in 6.1 in favor of the `HttpExchangeAdapter` model. `RestClientAdapter` was introduced in Spring 6.1. Therefore, examples from Spring 6.0 articles may use different builder names; when working on a Java 21 / Spring Framework 6.1 project, verify the exact API version managed by Spring Boot 3.3.

A single proxy can be reused across many calls; **do not recreate the factory and proxy on every HTTP request**. The sensible choice is usually creating them once in the Spring application context.

## 4. Registering the Proxy as a Spring Bean in Spring Boot 3.3

Spring Boot typically provides a preconfigured `RestClient.Builder` when the right dependencies are present. Injecting that builder lets you inherit the application's default configurations/customizers instead of creating every client standalone.

```java
package example.inventory;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

@Configuration
public class InventoryHttpClientConfiguration {

    @Bean
    InventoryHttpApi inventoryHttpApi(
            RestClient.Builder bootBuilder,
            @Value("${integration.inventory.base-url}") String baseUrl) {

        RestClient restClient = bootBuilder
                .baseUrl(baseUrl)
                .build();

        HttpServiceProxyFactory factory = HttpServiceProxyFactory
                .builderFor(RestClientAdapter.create(restClient))
                .build();

        return factory.createClient(InventoryHttpApi.class);
    }
}
```

Example configuration:

```yaml
integration:
  inventory:
    base-url: https://inventory.example.com
```

The property `integration.inventory.base-url` is **application-defined**, not a default property that Boot 3.3 knows automatically for every interface. With multiple endpoints, prefer validated `@ConfigurationProperties` instead of repeating long `@Value` expressions.

The business layer only depends on the interface:

```java
import org.springframework.stereotype.Service;

@Service
public class StockService {
    private final InventoryHttpApi inventory;

    public StockService(InventoryHttpApi inventory) {
        this.inventory = inventory;
    }

    public int available(String sku, String token) {
        StockResponse stock = inventory.getStock(
                sku, "Bearer " + token);

        if (stock == null || stock.available() == null
                || stock.available() < 0 || !sku.equals(stock.sku())) {
            throw new IllegalStateException(
                    "Inventory response violates contract");
        }
        return stock.available();
    }
}
```

**Clear separation:** the interface defines the remote contract, bean configuration constructs the client, and the service/gateway validates schemas and maps business errors. Do not stuff retry/reconciliation logic into an annotation that has no such capability.

### Multiple upstreams: separate beans, no shared mutable configuration

If the application integrates Inventory and Payment, each partner may need its own base URL, TLS, pool, token provider, and timeouts. Create proxies with separate **interfaces and policies**; avoid mutating default URL/headers on a single in-flight HTTP client to switch between Inventory and Payment hosts.

## 5. WebClientAdapter: Creating Reactive Proxies with Mono and Flux

When an application has reactive pipelines or needs to coordinate multiple asynchronous HTTP requests, `HttpServiceProxyFactory` can also use `WebClientAdapter`.

Equivalent reactive interface:

```java
package example.inventory;

import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import reactor.core.publisher.Mono;

@HttpExchange(url = "/v1", accept = MediaType.APPLICATION_JSON_VALUE)
public interface ReactiveInventoryHttpApi {

    @GetExchange("/stock")
    Mono<StockResponse> getStock(
            @RequestParam("sku") String sku,
            @RequestHeader("Authorization") String authorization);
}
```

Creating the proxy via a Spring Boot-configured WebClient:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.support.WebClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

@Configuration
class ReactiveInventoryConfiguration {

    @Bean
    ReactiveInventoryHttpApi reactiveInventoryApi(
            WebClient.Builder bootBuilder) {

        WebClient webClient = bootBuilder
                .baseUrl("https://inventory.example.com")
                .build();

        return HttpServiceProxyFactory
                .builderFor(WebClientAdapter.create(webClient))
                .build()
                .createClient(ReactiveInventoryHttpApi.class);
    }
}
```

Invocation:

```java
Mono<StockResponse> stockMono = reactiveInventoryApi
        .getStock("ABC-123", "Bearer " + token);
```

With `Mono`, the HTTP request is typically executed upon **subscription**. Do not assume simply creating `stockMono` has called the server. Likewise, a cold publisher can issue **a new HTTP request per subscription**; be especially careful with transaction-creating `POST`s.

`WebClientAdapter` can handle reactive return types like `Mono<T>` and `Flux<T>`. If `WebClientAdapter` is used with a blocking return-type method, the adapter may have to block to obtain the result; do not inadvertently invoke blocking methods on a Reactor Netty event loop. For purely synchronous use cases, `RestClientAdapter` usually makes intent clearer.

### Do not confuse the factory with the WebClient connector

`HttpServiceProxyFactory` creates proxies and delegates through `WebClientAdapter`. It **is not** `ClientHttpConnector`. In `WebClient`, connectors such as `ReactorClientHttpConnector` or `JdkClientHttpConnector` manage HTTP I/O; that is where TCP/TLS/proxy/connection pool and several timeout settings are configured.

## 6. What If You Are Still Using RestTemplate?

Spring Framework 6.1 includes `RestTemplateAdapter`, enabling HTTP Interface on top of an existing `RestTemplate`:

```java
import org.springframework.web.client.RestTemplate;
import org.springframework.web.client.support.RestTemplateAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

RestTemplate template = new RestTemplate();
// Configure request factory, converters, and error handler before sharing.

InventoryHttpApi api = HttpServiceProxyFactory
        .builderFor(RestTemplateAdapter.create(template))
        .build()
        .createClient(InventoryHttpApi.class);
```

This helps when maintaining a system with extensive existing `RestTemplate`/Apache HttpClient 5 configuration. However, it does not automatically fix misconfigured connection pools, timeouts, thread-safety issues, or error handlers. Never mutate `setInterceptors`, `setMessageConverters`, or `setRequestFactory` on a shared `RestTemplate` while requests are running.

| Adapter | Underlying HTTP Client | Common Usage |
|---|---|---|
| `RestClientAdapter` | Spring `RestClient` (Framework 6.1+) | Synchronous, interfaces returning DTO/`ResponseEntity` |
| `WebClientAdapter` | Spring `WebClient` | Reactive `Mono`/`Flux`; can also bridge to blocking as supported by the adapter |
| `RestTemplateAdapter` | Spring `RestTemplate` | Existing synchronous systems |

HTTP results and proxy behavior depend on the underlying client. Switching adapters can change how statuses/exceptions, timeouts, resources, or response buffering behave; re-testing is required.

## 7. HTTP Interface Parameter Types to Remember

Java methods can receive inputs from many sources. Spring uses corresponding argument resolvers to construct the HTTP request.

```java
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.service.annotation.GetExchange;

@GetExchange("/items/{id}")
ItemResponse getItem(
        @PathVariable("id") String id,
        @RequestParam("expand") boolean expand,
        @RequestHeader("X-Correlation-Id") String correlationId);
```

| Input Kind | How Declared | Effect on HTTP |
|---|---|---|
| Path variable | `@PathVariable("id")` | Substitutes into `/items/{id}`, requires proper component encoding |
| Query parameter | `@RequestParam("expand")` | Appends query by name and value |
| Request header | `@RequestHeader("Authorization")` | Adds header to request |
| Cookie | `@CookieValue("session")` | Adds cookie if required by contract |
| Request body | `@RequestBody Dto` | Converts object to body via converter/codec |
| Multipart part | `@RequestPart("file") Resource` | Adds a part under multipart media type |
| Dynamic URI | Framework-supported `URI` parameter | Overrides declared URL in intentional scenarios |
| Dynamic method | Supported `HttpMethod` parameter | Customizes HTTP method per resolver |

**Never blindly pass arbitrary external URLs into a dynamic `URI`**. If an adapter receives a user-supplied full URL, enforce a scheme/host/IP allowlist and block risky redirects to prevent SSRF. For fixed-host APIs, URLs should come from controlled configuration; methods should only accept raw path/query values.

### Query parameters and Content-Type

`@RequestParam` can map to **query parameters** or form data, depending on `Content-Type` and request conventions. Do not assume this annotation always becomes a query parameter in every scenario; with `application/x-www-form-urlencoded`, it can represent form fields.

For values containing spaces, `+`, `%`, `/`, or `&`, test the actual request target to avoid double encoding or altered meaning. Proxy methods do not absolve you from understanding raw values versus encoded URIs.

### Do not use one DTO for every header

A `@RequestHeader("Authorization") String authorization` parameter shows the credential belongs to a specific request. If an application uses a service-to-service token provider, you can configure a **thread-safe** interceptor/defaultRequest/filter to fetch fresh tokens per request, rather than storing `currentBearerToken` in a mutable field updated across threads.

## 8. Return Types Determine How Responses Are Received

`HttpServiceProxyFactory` can create proxies with any return types supported by the underlying adapter. Choose return types based on the **HTTP contract and application needs**.

| Return Type | When to Use | Notes |
|---|---|---|
| `StockResponse` | Need body DTO in synchronous client | Body may be missing or decode invalidly; needs validation |
| `ResponseEntity<StockResponse>` | Need status, headers, and body | Useful for `201`, `202`, ETag, Location |
| `ResponseEntity<Void>` | Need status/headers when response has no business body | Do not force JSON parsing on `204` |
| `void` | Only need to execute the request | Does not automatically guarantee business success on special server statuses |
| `HttpHeaders` | Only need response headers per adapter | Contains no business body |
| `Mono<StockResponse>` | Reactive single-value with `WebClientAdapter` | Can be empty or error; subscription executes I/O |
| `Flux<StockResponse>` | Reactive multi-item/stream with `WebClientAdapter` | Depends on media type, codec, lifecycle, and backpressure |

Example reading status alongside `Location` after creating a reservation:

```java
ResponseEntity<ReservationResponse> result = inventoryApi.reserve(
        new ReservationRequest("ABC-123", 2),
        "Bearer " + token,
        idempotencyKey);

if (result.getStatusCode().value() != 201) {
    // Contract might permit 202; check explicitly instead of assuming.
}
String location = result.getHeaders()
        .getFirst("Location");
ReservationResponse body = result.getBody();
```

Do not infer that receiving `201` means the JSON schema is valid. With a `204 No Content` response, the body may be `null` per contract; do not treat that as a decode error if the endpoint defines `204`.

**Do not assume `Flux<T>` means "unbounded-memory streaming" automatically.** It depends on media type, JSON decoder, element sizes, and how subscribers consume it. Calling `collectList()` can still accumulate all elements in memory.

## 9. Interfaces Only Describe Contracts; Transport Decides Timeouts and Pooling

A common mistake is expecting `HttpServiceProxyFactory` to enforce timeouts for the whole call. In reality, the factory does not supply a connection pool or choose an optimal retry policy.

### 9.1. RestClientAdapter with JDK HttpClient

Example creating a `RestClient` with JDK transport and timeouts:

```java
import java.time.Duration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

java.net.http.HttpClient jdk = java.net.http.HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(600))
        .build();

JdkClientHttpRequestFactory requestFactory =
        new JdkClientHttpRequestFactory(jdk);
requestFactory.setReadTimeout(Duration.ofSeconds(2));

RestClient restClient = RestClient.builder()
        .baseUrl("https://inventory.example.com")
        .requestFactory(requestFactory)
        .build();

InventoryHttpApi api = HttpServiceProxyFactory
        .builderFor(RestClientAdapter.create(restClient))
        .build()
        .createClient(InventoryHttpApi.class);
```

JDK's `connectTimeout` applies to **opening a new connection**; read/response waiting time in the request factory must be understood per the corresponding Spring/JDK adapter. It does not replace a business deadline spanning multiple calls and retries.

In Spring Boot applications, prefer injecting `RestClient.Builder` rather than creating a standalone builder to preserve Boot's customizers and observability. The code above highlights the **transport** layer to teach timeouts.

### 9.2. WebClientAdapter with Reactor Netty

```java
import io.netty.channel.ChannelOption;
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.support.WebClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;
import reactor.netty.http.client.HttpClient;

HttpClient netty = HttpClient.create()
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 600)
        .responseTimeout(Duration.ofSeconds(2));

WebClient client = WebClient.builder()
        .baseUrl("https://inventory.example.com")
        .clientConnector(new ReactorClientHttpConnector(netty))
        .build();

ReactiveInventoryHttpApi api = HttpServiceProxyFactory
        .builderFor(WebClientAdapter.create(client))
        .build()
        .createClient(ReactiveInventoryHttpApi.class);
```

This is an **illustrative** transport setup; it does not yet cap pending acquire/concurrency or overall business deadlines. Reactor Netty can use a connection provider to manage pooling; if you create a custom provider/resource, attach it to an appropriate Spring lifecycle. Never create a Netty client/connector/pool per method call.

### 9.3. Three timeout types to distinguish

| Phase | Configuration Example | Key Note |
|---|---|---|
| Waiting for a connection lease | Apache pool lease timeout, Reactor Netty pending acquire timeout | Pool exhausted before opening a new connection |
| Opening a new connection | JDK/Netty connect timeout | Reused connections skip re-opening |
| Waiting for response | Request factory read timeout, Netty response timeout | Not the deadline for the entire workflow |

In addition, there are serialization, JSON decoding, backoff, multiple retry attempts, and DB operations. **Business deadlines** must be coordinated by the adapter/use case; never sum individual timers arbitrarily and assume the proxy protects SLAs on its own.

## 10. Proxies Also Do Not Provide Retries and Idempotency Automatically

For `GET /v1/stock`, an adapter can retry certain transient errors (e.g., `503`) within a deadline if the API guarantees safety/idempotency. For `POST /v1/reservations`, a timeout can occur **after the upstream already created the reservation**; the proxy does not know whether the prior request succeeded.

Design approach:

1. Identify the **operation** and idempotency guarantees per contract.
2. Configure retries at a layer with clear ownership (Resilience4j, adapter policy, or Reactor `retryWhen` when appropriate).
3. Retry only allowed statuses/exceptions, with bounded attempts and backoff jitter.
4. Keep the idempotency key **unchanged** across attempts of the same transaction intent.
5. When the outcome is unknown, reconcile or query status instead of resending unconditionally.
6. Account for retry/backoff durations inside the overall deadline.

Example business adapter that does not conflate network errors with "out of stock":

```java
public int loadAvailable(String sku, String token) {
    StockResponse response = inventoryApi.getStock(
            sku, "Bearer " + token);

    if (response == null || response.available() == null
            || response.available() < 0) {
        throw new InventoryContractException(
                "Invalid availability response");
    }

    return response.available();
}
```

`InventoryContractException` is an application-defined internal exception. If HTTP `503` happens, the underlying `RestClient` normally throws an HTTP status exception before reaching validation; map HTTP errors, transport errors, and decode errors separately.

### Synchronous and reactive proxies differ on where retries run

With `RestClientAdapter`, a synchronous interface call starts the HTTP exchange immediately. Resilience decorators can wrap the proxy call or the adapter/service per policy.

With `WebClientAdapter` returning `Mono`, HTTP calls typically execute upon subscription; `retryWhen` can **resubscribe** to the publisher, issuing another request. That is normal for idempotent GETs, but dangerous for side-effecting POSTs lacking an idempotency contract.

## 11. Handling HTTP Errors and Decoding Errors at the Right Layer

HTTP Interface does not alter how the underlying client handles responses.

| Scenario | `RestClientAdapter` | `WebClientAdapter` | Business Handling |
|---|---|---|---|
| `404` response | HTTP status error per handler/contract | Error signal per WebClient status policy | May mean "SKU absent" if defined by endpoint |
| `429` response | HTTP status with `Retry-After` if present | `WebClientResponseException`/corresponding policy | Throttle, check deadline before retrying |
| `503` response | Server/gateway HTTP error | HTTP error signal | Bounded retry for eligible GETs |
| DNS/TCP/TLS error | Request/transport error, usually with underlying cause | Request/transport error signal | Do not assign a fake status |
| Local timeout | Exception from request factory/transport | Connector/pipeline timeout | Do not conclude side effect failed |
| `200 text/html` instead of JSON | Converter/media type or contract error | Codec/media type or contract error | Report invalid format, do not parse blindly |
| Valid JSON violating schema | May deserialize into DTO containing invalid values | Same | Validate in adapter |

**HTTP `504 Gateway Timeout` is a response carrying status 504**, distinct from a local client timeout exception. When recording errors, preserve HTTP status if available, downstream name, endpoint template, request ID, and cause; never log raw Authorization or sensitive bodies.

### Customizing a status handler on RestClient

If statuses must be mapped per contract, configure the underlying client **before** creating the proxy:

```java
RestClient restClient = bootBuilder
        .baseUrl(baseUrl)
        .defaultStatusHandler(
                status -> status.value() == 404,
                (request, response) -> {
                    throw new StockNotFoundException();
                })
        .build();

InventoryHttpApi api = HttpServiceProxyFactory
        .builderFor(RestClientAdapter.create(restClient))
        .build()
        .createClient(InventoryHttpApi.class);
```

Here `bootBuilder` and `baseUrl` come from Spring configuration, and `StockNotFoundException` is an application-specific exception. This is only an example: if the same `RestClient` serves multiple endpoints, a global `404` handler may be **wrong** for another endpoint. You can let status exceptions be thrown and classify them inside `InventoryGateway` per method/operation.

Never modify default status handlers or message converters of a shared client while concurrent calls are in flight; finish configuration before exposing the bean.

## 12. What Can HttpServiceProxyFactory.Builder Customize?

In Spring Framework 6.1, `HttpServiceProxyFactory.Builder` provides extension points beyond the adapter:

| Builder API | Effect | When Needed |
|---|---|---|
| `builderFor(HttpExchangeAdapter)` | Initializes factory with an underlying client | Most cases |
| `exchangeAdapter(...)` | Supplies adapter to an empty builder | Specialized setups |
| `conversionService(...)` | Converts method argument values to strings | Formatting parameters per convention |
| `customArgumentResolver(...)` | Adds a resolver for special arguments, ahead of defaults | Internal frameworks with new conventions |
| `embeddedValueResolver(...)` | Resolves placeholders/expressions in URL annotations | When URL annotations intentionally use placeholders |

Example with a custom conversion service:

```java
import org.springframework.format.support.DefaultFormattingConversionService;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

DefaultFormattingConversionService conversion =
        new DefaultFormattingConversionService();

// Register custom formatters/converters if required by the contract.

HttpServiceProxyFactory factory = HttpServiceProxyFactory
        .builderFor(RestClientAdapter.create(restClient))
        .conversionService(conversion)
        .build();
```

Here `restClient` is an already-configured client, and registering custom converters is only necessary when a parameter type is not formatted as desired. By default, Spring already supports converting many common types.

Older builder APIs such as `blockTimeout(...)` and `reactiveAdapterRegistry(...)` were shifted down to the reactive exchange adapter in Spring 6.1. With `WebClientAdapter`, configuring block timeout (if blocking return types are unavoidable) depends on the adapter version and thread model. **Never use block timeout to replace network response timeouts or business deadlines.**

### Do not confuse placeholders in URLs with baseUrl

For instance, `@HttpExchange(url = "/v1")` uses a static path that combines with `RestClient.baseUrl("https://inventory.example.com")`. If an annotation contains placeholders `${integration.inventory.path}`, an appropriate `embeddedValueResolver` is needed—do not assume a plain Java factory has full Spring Environment access like a bean container.

In most cases, keeping static paths on the interface and hosts in `RestClient`/`WebClient` configuration is simpler, easier to test, and avoids SSRF.

## 13. Creating a Proxy Does Not Create a Server Service Implementation

HTTP Interface is a **declarative client contract**. Some annotations can be used server-side in suitable frameworks, but in this lesson:

```java
InventoryHttpApi inventoryApi =
        factory.createClient(InventoryHttpApi.class);
```

returns an **HTTP client proxy object**; it does not create an Inventory server or database repository. Calls depend on the network, incur latency, and can fail at any moment.

Do not confuse `HttpServiceProxyFactory` with:

- Spring Cloud OpenFeign's `@FeignClient`: a separate mechanism with its own dependencies and configuration.
- Server controller's `@RequestMapping`: receives inbound requests rather than sending outbound requests.
- Manually implemented Java interfaces: the proxy is built by Spring at runtime from annotations and an adapter.
- Service discovery or load balancing: only available if the underlying client layer is configured with matching integrations.
- Circuit breakers/fallbacks: require separate resilience configuration; they do not appear merely because a proxy was created.

The essence of `HttpServiceProxyFactory.createClient(...)` is reducing boilerplate when calling HTTP, not erasing distributed system boundaries.

## 14. Common Anti-Patterns

| Anti-Pattern | Why Dangerous | Right Approach |
|---|---|---|
| Creating RestClient/WebClient/factory/proxy on every call | Unnecessary overhead, loses pooling/observability, leaks resources | Create shared beans per partner |
| Assuming `@HttpExchange` auto-registers a bean in Boot 3.3 | Application has no proxy or wrong configuration | Declare `@Bean` and `createClient(...)` explicitly |
| Using `builder(adapter)` from older posts in Spring 6.1 | Deprecated API, breaks on version upgrades | Use `builderFor(adapter)` |
| Putting user bearer tokens in a mutable default header | Leaks tokens across tenants/threads | Pass request header or thread-safe provider |
| Concatenating raw queries into URLs | Wrong encoding for `&`, `+`, `%` | Use `@RequestParam` or URI builder |
| Passing user-supplied hosts as dynamic `URI` | SSRF and credential leaks via redirects | Allowlist host/scheme/IP, control redirects |
| Using `WebClientAdapter` returning blocking DTOs on event loops | Risk of blocking reactive I/O threads | Prefer `Mono`/`Flux` or `RestClientAdapter` |
| Assuming `200` guarantees a valid DTO | JSON may miss fields or differ in schema version | Validate in adapter |
| Retrying all exceptions for `POST` | Can create duplicate transactions upon timeout | Idempotency keys, status lookup, deadlines |
| Testing proxy invocations solely by mocking the interface | Does not prove URI/headers/codec are built properly | Test with HTTP mock server or Spring HTTP mocks |
| Configuring timeouts only on the proxy factory | Factory does not own network timers | Configure request factory/connector + deadlines |
| Using `Flux` and calling `collectList()` on unbounded responses | Can still exhaust heap memory | Bound bodies, stream per contract and backpressure |

## 15. Testing Proxies via MockRestServiceServer (Spring Framework 6.1)

A unit test that only mocks `InventoryHttpApi` proves the service uses the interface, yet **does not prove the proxy produces the right HTTP method, URL, headers, and body**. With `RestClientAdapter`, Spring Test can bind `MockRestServiceServer` to `RestClient.Builder`.

Minimal JUnit 5 example; static imports used in the test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.header;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

class InventoryHttpInterfaceTest {

    @Test
    void proxyTranslatesMethodToGetWithQueryAndHeader() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://inventory.example.test");

        // Bind mock before building RestClient.
        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();

        InventoryHttpApi api = HttpServiceProxyFactory
                .builderFor(RestClientAdapter.create(builder.build()))
                .build()
                .createClient(InventoryHttpApi.class);

        server.expect(requestTo(
                    "https://inventory.example.test/v1/stock?sku=ABC-123"))
                .andExpect(method(HttpMethod.GET))
                .andExpect(header(
                        "Authorization", "Bearer test-token"))
                .andRespond(withSuccess(
                        "{\"sku\":\"ABC-123\",\"available\":8}",
                        MediaType.APPLICATION_JSON));

        StockResponse stock =
                api.getStock("ABC-123", "Bearer test-token");

        assertEquals("ABC-123", stock.sku());
        assertEquals(8, stock.available());
        server.verify();
    }
}
```

**What this test confirms:** annotations construct a GET request, combine base URL/path/query accurately, pass the `Authorization` header, and decode the JSON DTO using `RestClient`.

**What this test does not confirm:** TLS, DNS, TCP, connection pooling, connect timeouts, or response timeouts of real HTTP transport. Those require integration tests against an HTTP mock server using production-equivalent connectors/request factories.

### Reactive tests with WebClientAdapter

Use `StepVerifier` when the interface returns `Mono<StockResponse>`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import reactor.test.StepVerifier;

StepVerifier.create(
        reactiveInventoryApi.getStock(
                "ABC-123", "Bearer test-token"))
        .assertNext(stock -> {
            assertEquals("ABC-123", stock.sku());
            assertEquals(8, stock.available());
        })
        .verifyComplete();
```

The snippet assumes `reactor-test` is a test dependency and `reactiveInventoryApi` points to an HTTP mock server with a prepared response. It does not start a mock server itself. Also verify actual request counts, since subscribing multiple times can trigger multiple HTTP calls.

## 16. Functional, Contract, and Abnormal Network Test Matrix

| Scenario | HTTP Mock / Condition | Expected Result |
|---|---|---|
| GET with simple query value | `sku=ABC-123` | Exact method/path/query |
| Query with `&`, space, `+`, `%` | Pass raw value as method argument | Does not split into extra query params, no double encoding |
| GET with bearer token | Per-request header | Tokens do not mix between two callers |
| POST JSON | `Content-Type: application/json`, DTO body | JSON matches contract, idempotency key accurate |
| 201 Created | Has `Location` and JSON body | `ResponseEntity` retains status/header/body |
| 204 No Content | Valid empty body | Does not force DTO decode outside contract |
| 404 per contract | JSON or empty body | Maps to not-found if endpoint defines it |
| 429 + `Retry-After` | Quota exceeded | No infinite retries, preserves deadline |
| 503 | Temporary server error | Retry GET only when conditions are met |
| 502 text/html from gateway | Non-JSON HTTP error | Does not mask HTTP status with a decode error |
| 200 with malformed JSON | Syntactically invalid body | Clear decode error |
| 200 JSON missing field | DTO has null field | Contract validation error |
| TCP refused/DNS | No HTTP response | Network error, do not fabricate status 500 |
| Untrusted TLS certificate | Handshake failure | Preserves TLS error, do not disable verification |
| Connect stall | Network fault injection | Connect timeout per transport |
| Server accepts request then holds response | Delay exceeds response timeout | Timeout in the right phase |
| POST processed then response lost | Timeout after side effect | Does not create duplicate reservations |
| Large response/stream | Body exceeds limits | Bounds resources and frees buffers |
| Two subscriptions to POST Mono | Two independent subscriptions | Catches duplicate-send risk |
| Repeated proxy initialization | Bean factory created in request scope | Verifies startup lifecycle and reuse |
| RestClient vs. WebClient differences | Two adapters for the same contract | Keeps method/header/body semantics, handles errors per transport |

**Important:** an in-memory mock returning canned responses does not prove the proxy works over real TLS/proxies. When connection verification is needed, use WireMock, MockWebServer, or an HTTP test server on the corresponding transport, combined with network fault injection for connect stalls. A server handler sleeping **after accepting TCP** tests response timeout, not connect timeout.

## 17. Real-World Scenario: OrderService with Inventory and Payment Interfaces

Suppose a Spring Boot 3.3 application needs two partners:

- **Inventory API:** `GET /stock` and `POST /reservations`. JSON bodies; GET can retry certain errors; reservations may require idempotency.
- **Payment API:** `POST /payments`. Dedicated mTLS/service token, asynchronous result processing, and mandatory reconciliation on timeouts.

Appropriate design:

```mermaid
flowchart TB
    A["OrderService"] --> B["InventoryGateway"]
    A --> C["PaymentGateway"]
    B --> D["InventoryHttpApi proxy"]
    C --> E["PaymentHttpApi proxy"]
    D --> F["HttpServiceProxyFactory + RestClientAdapter"]
    E --> G["HttpServiceProxyFactory + WebClientAdapter"]
    F --> H["Inventory RestClient / Transport"]
    G --> I["Payment WebClient / Transport"]
    H --> J["Inventory API"]
    I --> K["Payment API"]
```

**Implementation workflow:**

1. Declare two Java interfaces with `@HttpExchange` and method annotations containing only HTTP contracts.
2. Create separate HTTP clients per partner at startup: base URL, TLS, proxy, pool, timeouts, codecs, observation.
3. Use `HttpServiceProxyFactory.builderFor(adapter).build().createClient(...)` to create proxy beans.
4. Gateways receive proxies via constructor injection; add validation, status mapping, and retry/deadline management.
5. Supply Bearer tokens, correlation IDs, raw SKUs, request DTOs, and idempotency keys per call.
6. On `POST` timeouts, retain the transaction intent and deduplication key, and query the outcome before deciding on retries.
7. Record metrics by downstream service/operation/status or error kind; never log raw tokens or customer data.
8. Use `MockRestServiceServer` to verify annotation/request mapping and an HTTP mock server to test transport, TLS, timeouts, and concurrency.

Separating the interface (contract), proxy (sending mechanism), gateway (integration logic), and transport (network resources) keeps the design adaptable. If Inventory later moves from `RestClient` to `WebClient`, you can swap the adapter and return types on the corresponding interface and re-verify semantics, without rewriting every URI by hand.

### When should you avoid HTTP Interface?

HTTP Interface works well when a remote API has stable, well-described endpoints and methods. Use `RestClient`/`WebClient` directly when:

- Request method/host/path is decided highly dynamically from validated data.
- A specialized flow needs raw streaming, custom multipart encoding, or deep transport access.
- Per-request error handling is so complex that interface annotations become an obstacle.
- You need a single simple call and adding a proxy brings no clear maintenance benefit.

The goal is **clear contracts and operational safety**, not forcing proxies onto every HTTP request at all costs.

## 18. Self-Check Questions

1. What role do `@HttpExchange` and `@GetExchange`/`@PostExchange` play when creating a proxy?
2. Why does simply annotating an interface not auto-create a proxy bean in Spring Boot 3.3?
3. What are the four steps for using `RestClientAdapter` to create a proxy?
4. Why use `HttpServiceProxyFactory.builderFor(adapter)` instead of the older builder call in Spring 6.1?
5. How does `RestClientAdapter` differ from `WebClientAdapter` in execution model and return types?
6. Is `@RequestParam` always a query parameter, or are there exceptions by media type?
7. Why should you pass a raw SKU and let the URI builder encode it instead of passing a double-encoded string?
8. When should you return `ResponseEntity<T>` instead of just `T`?
9. Why can `HttpServiceProxyFactory` not replace connect timeout, response timeout, or a connection pool?
10. How does an HTTP `504` differ from a local HTTP client timeout exception?
11. Why can a `POST` timeout still result in a successfully created reservation or payment on the server?
12. In `WebClientAdapter`, why can subscribing twice to one `Mono` send two HTTP requests?
13. Why is `@RequestHeader("Authorization")` useful with multiple tenants/callers?
14. When is a custom `conversionService` or `customArgumentResolver` needed?
15. Why should you never modify the default status handler of a shared `RestClient` while requests are running?
16. What does `MockRestServiceServer` test, and what can it not test regarding TCP/TLS?
17. When a DTO deserializes successfully yet lacks a required field, which layer owns the error?
18. Does an HTTP Interface proxy automatically provide service discovery, circuit breakers, or fallbacks?
19. When might direct `RestClient` be easier to control than a proxy?
20. How do you organize beans so Inventory and Payment have separate TLS, deadlines, retries, and pools?

## 19. Version-Specific Reference Documentation

- Spring Framework 6.1 Javadoc: [HttpServiceProxyFactory](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/service/invoker/HttpServiceProxyFactory.html) and [HttpServiceProxyFactory.Builder](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/service/invoker/HttpServiceProxyFactory.Builder.html).
- Spring Framework 6.1 Javadoc: [HttpExchange](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/service/annotation/HttpExchange.html), [RestClientAdapter](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/client/support/RestClientAdapter.html), and [WebClientAdapter](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/reactive/function/client/support/WebClientAdapter.html).
- Spring Framework 6.1 Javadoc: [MockRestServiceServer](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/test/web/client/MockRestServiceServer.html), including the `bindTo(RestClient.Builder)` overload.
- Spring Boot 3.3 Reference: guide to configuring REST clients and builder customizers. Always check the actual Spring/Boot versions resolved by your project's dependency management before copying examples.

**Key Takeaway:** `HttpServiceProxyFactory` creates an **HTTP client proxy** from an `@HttpExchange`-annotated interface using an `HttpExchangeAdapter`. On Spring Framework 6.1, the typical pattern is `HttpServiceProxyFactory.builderFor(RestClientAdapter.create(restClient)).build().createClient(MyApi.class)`, or `WebClientAdapter.create(webClient)` for reactive flows. Base URL, TLS, timeouts, pooling, codecs, and observability configuration live in the HTTP client/transport; validation, idempotency, deadlines, and retries live in the adapter/business design. Create shared proxies at startup, supply per-request inputs cleanly, and test both HTTP mapping and abnormal network scenarios.
