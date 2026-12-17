# WebClient.Builder, ClientHttpConnector, and Spring Boot Configuration

In service-integration applications, calling `WebClient.builder().baseUrl(...).build()` looks simple. However, a production HTTP client also has to determine **which transport actually opens connections**, **who manages the connection pool**, **at which layer timeouts apply**, **how Spring Boot has configured codecs and tracing**, and **how to send per-request tokens, URIs, and bodies without leaking state across callers**.

This lesson belongs to the **Spring WebClient** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module. The goal is to design a reliable HTTP client on Java 21, Spring Framework 6.1, and Spring Boot 3.3—covering API selection, URIs, headers, responses, authentication, timeouts, retries, connection management, observability, and testing abnormal network conditions. The focus of this lesson is to distinguish the responsibilities of **`WebClient.Builder`**, **`ClientHttpConnector`**, and **Spring Boot auto-configuration**, and then apply them to an adapter calling an external service.

## 1. Three layers to understand before writing code

```mermaid
flowchart TB
    A["InventoryGateway / PaymentGateway"] --> B["Built WebClient"]
    C["WebClient.Builder"] -->|"build()"| B
    D["Spring Boot auto-configuration + customizers"] --> C
    B --> E["URI / headers / ExchangeFilterFunction"]
    E --> F["ExchangeFunction and codecs"]
    F --> G["ClientHttpConnector"]
    G --> H["Reactor Netty / JDK HttpClient / Apache async"]
    H --> I["DNS, TCP, TLS, connection pool, HTTP"]
    I --> J["Partner API / Gateway"]
```

| Component | Responsibility | Should not be confused with |
|---|---|---|
| `WebClient.Builder` | Configures base URL, URI factory, default headers, filters, codecs, observation, and connector before building | Connection pool or a specific HTTP request |
| `WebClient` | Configured reactive facade for creating requests via `get()`, `post()`, `retrieve()`, `exchangeToMono()` | A single TCP connection |
| Request spec | Per-call URI, headers, body, token, and policies | Global builder configuration |
| `ClientHttpConnector` | SPI connecting WebClient to the HTTP library executing I/O | JSON serializer or business logic |
| HTTP transport | Opens/reuses connections, proxy, TLS, network timeouts, pooling | API contract and business retry decisions |
| Spring Boot | Creates/customizes builder, codecs, transport/resources, and observation based on classpath/config | Automatically knowing all partner timeouts and contracts |

For example, one `WebClient` can send 100 concurrent requests through a Reactor Netty connector. The connector uses a connection provider with multiple connections; it does not open a dedicated single socket just because there is one WebClient instance. Conversely, two different WebClients can also share transport resources if configured to do so.

**Design principle:** create clearly configured clients at startup; reuse WebClient; create per-request URIs, headers, and bodies; manage transport resources according to lifecycle.

## 2. How does Spring Boot 3.3 provide WebClient.Builder?

When WebClient and the required dependencies are present on the classpath, Spring Boot 3.3 provides auto-configuration that supplies a `WebClient.Builder` with the appropriate `WebClientCustomizer` beans applied.

Gradle example in a Boot application with dependency management:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
}
```

The WebFlux starter provides WebClient and typically includes the Reactor Netty transport. If the same application has both `spring-boot-starter-web` and `spring-boot-starter-webflux`, Boot usually selects **Spring MVC for the server side**; adding WebFlux to use WebClient does not by default turn the entire application into a reactive server.

There are three important points:

1. Boot provides a **configured builder**, not a single WebClient shared across all partners.
2. The auto-configured builder is normally **prototype-scoped**: each injection point can customize its own builder independently.
3. Boot and the application can add codecs, connectors, observation, and customizers. Calling `WebClient.builder()` directly everywhere can bypass those integrations.

Example configuring a WebClient bean based on the Boot-injected builder:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration
public class InventoryClientConfig {

    @Bean
    WebClient inventoryWebClient(WebClient.Builder builder) {
        return builder
                .baseUrl("https://inventory.example.com")
                .defaultHeader("X-Client-Name", "order-service")
                .build();
    }
}
```

The `inventoryWebClient` bean is reused. If there is a Payment API with different authentication or timeouts, you can declare a separate bean from another builder rather than repeatedly mutating `builder.baseUrl(...)` while multiple requests are in flight.

### When to use WebClient.builder() directly?

`WebClient.builder()` is completely valid at the API level, for example in a plain Spring application without Boot. However, in a Boot application with standardized configuration and observability, prefer the injected builder to receive customizers and managed configuration.

```java
// Valid, but does not automatically guarantee receiving Boot customizers:
WebClient standalone = WebClient.builder()
        .baseUrl("https://inventory.example.com")
        .build();
```

If you intentionally choose this approach, you must verify converters/codecs, connector, limits, observation, TLS, and resource lifecycle yourself.

## 3. Lifecycle: mutable Builder, reusable WebClient, isolated requests

`WebClient.Builder` is a **mutable** object used to construct a client. Do not share a single builder and mutate its base URL, connector, or filters from multiple request-serving threads.

After calling `build()`, the client holds the configuration for making HTTP calls. The built client can be shared across concurrent requests, provided that filters, authentication providers, codecs, and connectors are used safely.

```text
Startup:
  WebClient.Builder provided by Boot
           ↓ configured once
  WebClient inventory (singleton bean)
           ↓
Runtime:
  Thread / subscriber A → request A: URI A, headers A, token A
  Thread / subscriber B → request B: URI B, headers B, token B
           ↓
  same client, same transport policy
```

Several distinctions:

- **A prototype builder does not mean every request needs a new WebClient.**
- `WebClient.mutate()` creates a builder from the current WebClient's configuration to build a **variant client**.
- `WebClient.Builder.clone()` copies a builder for independent configuration.
- Creating a variant client does not automatically duplicate the connector or connection provider: two clients may still share resources.
- A `Mono` describing an HTTP call is typically a **cold publisher**. Subscribing multiple times can send multiple HTTP requests; exercise special caution with `POST` requests that have side effects.

Example creating a variant client with a stable header:

```java
WebClient base = builder
        .baseUrl("https://inventory.example.com")
        .build();

WebClient admin = base.mutate()
        .defaultHeader("X-Caller-Purpose", "administration")
        .build();
```

These are two client configurations, not a mechanism for swapping per-user tokens. Tokens and idempotency keys belong on the request spec.

## 4. Commonly used WebClient.Builder APIs

| API | Purpose | Usage notes |
|---|---|---|
| `baseUrl(String)` | Base URL for relative requests | Do not let raw user input freely choose the host |
| `defaultUriVariables(Map)` | Default values for URI templates | Do not use to store dynamic request context |
| `uriBuilderFactory(...)` | Controls URI building/encoding | Can change semantics of baseUrl/default variables |
| `defaultHeader(...)` | Shared fixed header | Avoid placing per-user bearer tokens here |
| `defaultHeaders(...)` | Customizes default headers on the builder | Do not mutate global headers at runtime |
| `defaultRequest(...)` | Customizes default request spec | Ensure callback does not retain state across callers |
| `filter(...)` | Adds an `ExchangeFilterFunction` | Runs concurrently; avoid blocking or logging secrets |
| `filters(...)` | Manages filter list during configuration | Filter order affects auth, retry, and tracing |
| `clientConnector(...)` | Selects HTTP I/O transport | Affects pool, TLS, proxy, and timeouts |
| `codecs(...)` | Customizes encoder/decoder | Must enforce memory limits and supported media types |
| `exchangeStrategies(...)` | Configures strategies directly | Can override Boot's codec configuration |
| `observationRegistry(...)` | Attaches observation | Must align with Boot/Micrometer setup |

General builder example:

```java
import java.util.List;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;

WebClient client = builder
        .baseUrl("https://inventory.example.com")
        .defaultHeader("X-Client-Name", "order-service")
        .defaultHeaders(h -> h.setAccept(
                List.of(MediaType.APPLICATION_JSON)))
        .filter(correlationIdFilter)
        .build();
```

`correlationIdFilter` in the example is a stateless `ExchangeFilterFunction` declared by the application (see the filters section). There is no need to configure every API on every client; each setting should have a clear purpose and a corresponding test.

## 5. ClientHttpConnector: transport adapter, not an HTTP facade

`org.springframework.http.client.reactive.ClientHttpConnector` is the interface Spring WebFlux uses to connect to the actual HTTP transport. The connector is set when building WebClient.

Options in Spring Framework 6.1:

| Connector | Underlying execution library | Characteristics |
|---|---|---|
| `ReactorClientHttpConnector` | Reactor Netty `HttpClient` | Controls Netty connection provider, TLS, response timeout, proxy |
| `JdkClientHttpConnector` | JDK `java.net.http.HttpClient` | Uses JDK 21 transport; configures connect timeout/SSL/proxy via JDK |
| `HttpComponentsClientHttpConnector` | Apache HttpComponents **async** | Uses Apache async client, not the classic blocking client |
| `JettyClientHttpConnector` | Jetty reactive HTTP client | Used when the system manages Jetty HTTP transport |

Not every connector is available merely because Spring WebClient exists: classpath dependencies determine actual availability. How Spring Boot selects the default connector also depends on the libraries present and related configuration.

**Swapping connectors does not change the API contract**, but it can change operationally critical details: TCP/TLS behavior, connection reuse, pool limits, timeout phases, and exception causes. Therefore, re-test timeouts, proxy, mTLS, streaming, and resource lifecycle whenever changing transport.

### Apache classic differs from Apache async

`HttpComponentsClientHttpConnector` is for the async Apache HTTP client. It is not the same as `HttpComponentsClientHttpRequestFactory` commonly used with blocking `RestClient`/`RestTemplate`. Do not pass a classic `CloseableHttpClient` into the reactive connector expecting non-blocking behavior; you must create, start, and close the async client along with its corresponding resources.

## 6. Reactor Netty: customizing connector and connection provider

Spring Boot WebFlux typically includes Reactor Netty when using the default starter. A custom configuration can use `ConnectionProvider` to cap connections and pool wait time, along with Reactor Netty `HttpClient` to set connect and response timeouts.

```java
import io.netty.channel.ChannelOption;
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider provider =
        ConnectionProvider.builder("inventory-http")
                .maxConnections(40)
                .pendingAcquireTimeout(Duration.ofMillis(250))
                .build();

HttpClient transport = HttpClient.create(provider)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 600)
        .responseTimeout(Duration.ofSeconds(2));

WebClient inventory = builder
        .baseUrl("https://inventory.example.com")
        .clientConnector(new ReactorClientHttpConnector(transport))
        .build();
```

Meaning:

- `maxConnections(40)`: limits connections managed by the provider according to pool configuration.
- `pendingAcquireTimeout(250 ms)`: wait time to acquire a connection from the pool when resources are saturated.
- `CONNECT_TIMEOUT_MILLIS = 600`: limits **opening a new connection**; it does not protect requests on an existing connection from slow responses.
- `responseTimeout(2s)`: limits waiting for a response per Reactor Netty semantics; not synonymous with an overall business deadline.
- WebClient uses the chosen connector; requests do not need to manipulate Netty channels directly.

These numbers are illustrative only. Real values should be derived from upstream p95/p99 latency, pool occupancy, concurrency limits, and business SLAs.

### Pool configuration must have a lifecycle

The example above needs a place to close `ConnectionProvider` when the application shuts down. In Spring Boot, you can declare the resource as a bean:

```java
import io.netty.channel.ChannelOption;
import java.time.Duration;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

@Configuration
public class InventoryTransportConfig {
    @Bean(destroyMethod = "dispose")
    ConnectionProvider inventoryPool() {
        return ConnectionProvider.builder("inventory-http")
                .maxConnections(40)
                .pendingAcquireTimeout(Duration.ofMillis(250))
                .build();
    }

    @Bean
    WebClient inventoryClient(
            WebClient.Builder bootBuilder,
            @Qualifier("inventoryPool") ConnectionProvider pool) {

        HttpClient transport = HttpClient.create(pool)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 600)
                .responseTimeout(Duration.ofSeconds(2));

        return bootBuilder
                .baseUrl("https://inventory.example.com")
                .clientConnector(
                        new ReactorClientHttpConnector(transport))
                .build();
    }
}
```

The provider bean has `destroyMethod="dispose"`. The application needs controlled shutdown: stop accepting new requests, let in-flight requests finish or cancel cleanly, and only then release transport resources. Do not call `pool.dispose()` inside an inventory query method: other requests may be using the pool.

Reactor Netty also has event-loop resources. If you customize deeply and own all Netty resources, understand `ReactorResourceFactory`, global resources, and lifecycle. **You do not need to create a custom provider just to enable pooling**; the default transport already manages resources, and Boot can manage their lifecycle appropriately. Dedicated pools are only worthwhile when you need load isolation, quotas, TLS, or timeouts per upstream.

## 7. JDK ClientHttpConnector on Java 21

If you want to use the JDK transport instead of Reactor Netty, Spring provides `JdkClientHttpConnector`:

```java
import java.time.Duration;
import org.springframework.http.client.reactive.JdkClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

java.net.http.HttpClient jdk = java.net.http.HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(600))
        .followRedirects(java.net.http.HttpClient.Redirect.NEVER)
        .build();

WebClient jdkBacked = builder
        .baseUrl("https://inventory.example.com")
        .clientConnector(new JdkClientHttpConnector(jdk))
        .build();
```

Here, connect timeout is a JDK `HttpClient` setting. It only governs establishing a new connection; it does not replace a deadline across a sequence of requests and body decoding. Spring WebClient continues to provide the reactive DSL, while the transport and exception causes differ from Reactor Netty.

In Java 21, JDK `HttpClient` supports lifecycle APIs such as `close()` and `shutdown()`; if you instantiate the client in a Spring bean, decide what closes it when the application stops. Do not create a new JDK client per HTTP request, as that defeats connection reuse.

## 8. Per-request URI, headers, and token configuration

A WebClient bean is configured once, while each request carries its own data: URI parameters, Authorization, correlation ID, body, or idempotency key.

`InventoryGateway` example:

```java
import java.util.Map;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

@Service
public class InventoryGateway {
    private final WebClient client;

    public InventoryGateway(
            @Qualifier("inventoryClient") WebClient client) {
        this.client = client;
    }

    public Mono<Stock> getStock(String rawSku, String token) {
        return client.get()
                .uri(u -> u.path("/v1/stock")
                        .queryParam("sku", "{sku}")
                        .build(Map.of("sku", rawSku)))
                .headers(h -> h.setBearerAuth(token))
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .bodyToMono(Stock.class)
                .switchIfEmpty(Mono.error(
                        new IllegalStateException("Missing stock body")))
                .map(stock -> {
                    if (stock.sku() == null || stock.available() == null
                            || stock.available() < 0
                            || !rawSku.equals(stock.sku())) {
                        throw new IllegalStateException(
                                "Invalid stock contract");
                    }
                    return stock;
                });
    }

    public record Stock(String sku, Integer available) {}
}
```

The method takes `rawSku`, meaning the input is **not yet percent-encoded**. The URI template/builder encodes query parameters according to the configured encoding rules. For values containing `/`, `%`, spaces, or `+`, test the actual request target to avoid semantic changes or double-encoding.

`token` is also per-request data, so it is set via `headers(...)`. Do not share a `WebClient.Builder` and call `defaultHeader("Authorization", token)` before each call: tenant A's token could be sent for tenant B.

**GET has no request body**, so `Content-Type` is usually unnecessary; `Accept: application/json` describes the desired response representation.

### POST with body and idempotency key

```java
public Mono<PaymentResult> createPayment(
        WebClient paymentClient,
        PaymentRequest body,
        String idempotencyKey,
        String token) {

    return paymentClient.post()
            .uri("/v1/payments")
            .contentType(MediaType.APPLICATION_JSON)
            .accept(MediaType.APPLICATION_JSON)
            .headers(h -> {
                h.setBearerAuth(token);
                h.set("Idempotency-Key", idempotencyKey);
            })
            .bodyValue(body)
            .retrieve()
            .bodyToMono(PaymentResult.class);
}
```

Here `PaymentRequest` and `PaymentResult` are application-defined DTOs. `bodyValue(...)` sends the body through the appropriate codec. If a timeout occurs, do not automatically re-subscribe/retry a side-effecting `POST` unless the upstream provides an idempotency or reconciliation contract. **A cold publisher subscribed again can send the HTTP request a second time.**

## 9. A reactive pipeline does not mean the request starts immediately

A call like:

```java
Mono<Stock> stock = inventoryGateway.getStock("ABC-123", token);
```

usually only **describes** the steps to execute. HTTP I/O starts upon subscription (for example, from a Spring WebFlux controller, a subscriber, or a `StepVerifier` test). Do not call `.subscribe()` inside a service layer and return a different result, as this easily breaks lifecycle management, error propagation, and cancellation.

With Spring MVC, WebClient can be used and blocked at a controlled boundary if the architecture requires synchronous execution, but **never call `.block()` on a reactive event-loop thread**. If the workflow is completely synchronous, `RestClient` or JDK `HttpClient` may be simpler; WebClient is useful for asynchronous/reactive integrations coordinating multiple requests.

### Risk of subscribing multiple times

```text
Mono = description of an HTTP POST
  ├── subscriber A → POST attempt 1
  └── subscriber B → POST attempt 2
```

For idempotent `GET` calls, multiple subscriptions may only cause unnecessary load; for `POST /payments`, they can create duplicate side effects. Sharing/caching a publisher requires considering lifecycle and sensitive data; do not casually apply `cache()` to responses carrying different tokens or tenants.

## 10. Timeouts: connector, Reactor operator, and business deadline

Three slow phases are often lumped together as "HTTP timeout", but they must be distinguished:

| Limit type | Example configuration | Explanation |
|---|---|---|
| Pool connection acquisition wait | `ConnectionProvider.pendingAcquireTimeout` | When all pooled connections are currently in use |
| New connection setup | `ChannelOption.CONNECT_TIMEOUT_MILLIS` or JDK `connectTimeout` | Does not apply to server processing on an already-open connection |
| Response wait | Reactor Netty `HttpClient.responseTimeout` | Follows transport semantics; not synonymous with overall deadline |
| Publisher limit | Reactor `Mono.timeout(Duration)` | Waits for pipeline signal at the operator's position |
| Business deadline | Managed at adapter/use-case level | Encompasses all calls, retries, backoff, parsing, DB, and internal work |

Example setting a reactive limit:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;

Mono<Stock> result = inventoryGateway.getStock("ABC-123", token)
        .timeout(Duration.ofSeconds(3));
```

`Mono.timeout` can cancel the subscription upon expiration, but it does not prove the server stopped processing. With a Payment API, the outcome may still be **UNKNOWN**, requiring reconciliation by transaction or idempotency key.

### Ordering of timeout and retry matters

```java
import java.time.Duration;
import reactor.util.retry.Retry;

// Policy example intended only for safe GET calls.
// retryPolicy is defined based on transient errors and the API contract.
Retry retryPolicy = Retry.backoff(2, Duration.ofMillis(100))
        .filter(InventoryRetryPolicy::isRetryable);

Mono<Stock> perAttemptTimeout =
        inventoryGateway.getStock("ABC-123", token)
                .timeout(Duration.ofMillis(800))
                .retryWhen(retryPolicy);

Mono<Stock> totalDeadline =
        inventoryGateway.getStock("ABC-123", token)
                .retryWhen(retryPolicy)
                .timeout(Duration.ofSeconds(2));
```

`InventoryRetryPolicy` is an application class defining `isRetryable(Throwable)` to retry only appropriate errors. The first case enforces a timeout per attempt; the second places an outer bound around the entire retry/backoff chain. In production, you may need both alongside an explicit business deadline.

Do not retry all `WebClientRequestException` instances merely because they are transport-related: certificate mismatches and certain DNS/config failures can be permanent errors. For HTTP `429`/`503`, consider `Retry-After` and quotas.

## 11. HTTP status, error body, and decoding failures

`retrieve()` provides a concise API for decoding the body. By default, `4xx/5xx` responses are turned into a `WebClientResponseException` error signal. Request/transport failures typically surface via `WebClientRequestException`, while codecs can report `DecodingException` or related errors.

### Mapping 404 according to a specific contract

```java
return client.get()
        .uri("/v1/stock?sku={sku}", rawSku)
        .retrieve()
        .onStatus(
                status -> status.value() == 404,
                response -> Mono.just(
                        new StockNotFoundException(rawSku)))
        .bodyToMono(Stock.class);
```

`StockNotFoundException` here is an application-defined exception. This `404` mapping rule is only valid if the endpoint confirms `404` means "SKU does not exist". A `404` from a Payment API could indicate a wrong route and require different diagnostics.

### When you need control over status and body

```java
public Mono<Stock> fetch(WebClient client, String rawSku) {
    return client.get()
            .uri("/v1/stock?sku={sku}", rawSku)
            .exchangeToMono(response -> {
                if (response.statusCode().value() == 404) {
                    return Mono.error(
                            new StockNotFoundException(rawSku));
                }
                if (response.statusCode().is2xxSuccessful()) {
                    return response.bodyToMono(Stock.class);
                }
                return response.createException()
                        .flatMap(ex -> Mono.error(ex));
            });
}
```

In this example `StockNotFoundException` extends `RuntimeException`, and `Stock` is a DTO from the adapter. `exchangeToMono(...)` allows handling responses explicitly by status. You must consume/release the body according to API rules and avoid retaining the response or `DataBuffer` indefinitely.

| Scenario | Correct classification | Action |
|---|---|---|
| Server returns `404` | HTTP response, specific status | Map according to contract |
| Gateway returns `504` | HTTP response from gateway | Preserve status; do not call it a client timeout |
| Client times out before response | Transport/pipeline timeout | Do not fabricate HTTP status 504 |
| Server returns `200 text/html` instead of JSON | Wrong media type/contract | Do not blindly deserialize into DTO |
| Server returns malformed JSON | Decode error | Report data error; do not label as network error |
| Server returns valid JSON missing required field | Schema/contract error | Validate DTO and reject invalid data |
| POST times out after server processes it | Outcome undetermined | Idempotency/reconciliation; do not retry freely |

If an error response carries `application/problem+json`, it can be parsed with a dedicated error schema. When an error body is malformed, **preserve the original HTTP status**; do not let an error-body deserialization failure mask a `429` or `503` root cause.

## 12. Codecs and memory limits

WebClient uses `ExchangeStrategies`/codecs to serialize and deserialize bodies. When a response is buffered into a DTO, string, or list, using a reactive API **does not eliminate memory cost**.

Example configuring a codec limit:

```java
WebClient limited = builder
        .baseUrl("https://reports.example.com")
        .codecs(cfg -> cfg.defaultCodecs()
                .maxInMemorySize(1024 * 1024))
        .build();
```

The 1 MiB value is illustrative only; choose according to contract body sizes and load limits. When exceeded, the decoder can raise `DataBufferLimitException` or an appropriate codec error.

In Spring Boot 3.3, you can configure this globally:

```yaml
spring:
  codec:
    max-in-memory-size: 1MB
```

Exact effects should be verified on the Boot auto-configured builder. A WebClient constructed via `WebClient.builder()` or with a custom `exchangeStrategies(...)` might not pick up the expected codec setting.

### Streaming and DataBuffer lifecycle

`bodyToFlux(Dto.class)` can be useful when the upstream returns a stream format supported by the codec. By contrast, `toEntityList(Dto.class)` buffers the result into an in-memory list. If handling `DataBuffer` directly to write to a file, you must manage resource release on completion, error, or cancellation. Do not leave an unconsumed response holding a connection open indefinitely.

Filters or decoders that read the body for logging can also cause double stream consumption or buffer leaks if mishandled. Prefer logging status, route template, byte count, and safe request IDs.

## 13. ExchangeFilterFunction: stateless and protecting sensitive data

Filters are registered on the builder and can execute concurrently across requests. A filter must not store `currentToken`, `currentUser`, or `lastRequestId` in a shared field.

Example adding a correlation ID:

```java
import java.util.UUID;
import org.springframework.web.reactive.function.client.ClientRequest;
import org.springframework.web.reactive.function.client.ExchangeFilterFunction;

ExchangeFilterFunction correlationFilter = (request, next) -> {
    ClientRequest decorated = ClientRequest.from(request)
            .headers(headers -> {
                if (!headers.containsKey("X-Correlation-Id")) {
                    headers.set(
                            "X-Correlation-Id",
                            UUID.randomUUID().toString());
                }
            })
            .build();

    return next.exchange(decorated);
};
```

This filter does not store request context in a field. For user tokens, it is usually better to set them directly in request headers or use proper framework context propagation, testing across scheduler switches and asynchronous boundaries.

Pitfalls to avoid:

- Filters calling blocking JDBC or secret managers on the event loop.
- Filters reading the entire body just to log it, breaking the body stream or consuming excessive memory.
- Filters writing `Authorization`, cookies, payment details, or personal data to logs.
- Filters retrying every HTTP method without checking idempotency.
- Mutating the filter list or builder while requests are running.

## 14. WebClientCustomizer and externalized configuration

Boot allows registering a `WebClientCustomizer` to apply common settings to Boot-created builders:

```java
import org.springframework.boot.web.reactive.function.client.WebClientCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CommonWebClientConfig {

    @Bean
    WebClientCustomizer clientIdentity() {
        return builder -> builder
                .defaultHeader("X-Service-Name", "order-service");
    }
}
```

Customizers should be reserved for shared metadata and policies. If only the Payment API uses mTLS or the Inventory API needs a special response timeout, configure that on the specific client bean or connector rather than forcing all clients onto the same transport.

Customizers may be applied in order; if multiple customizers touch the same property such as connector, codecs, or filters, define clear ownership and ordering.

### Custom properties do not bind to connectors automatically

```yaml
integration:
  inventory:
    base-url: https://inventory.example.com
    connect-timeout: 600ms
    response-timeout: 2s
    max-connections: 40
```

The `integration.inventory.*` properties above are **application-defined**, not settings Spring Boot automatically translates into a Netty connection pool. You must bind them via `@ConfigurationProperties` or `@Value` and pass them into the builder/connector.

Base URL example:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration
public class InventoryEndpointConfig {

    @Bean
    WebClient inventoryEndpoint(
            WebClient.Builder builder,
            @Value("${integration.inventory.base-url}") String baseUrl) {
        return builder.baseUrl(baseUrl).build();
    }
}
```

In larger applications, `@ConfigurationProperties` with validation helps enforce valid URIs, positive durations, and reasonable pool sizes. Even for configured hosts, still validate schemes/hosts, redirects, and authentication mechanisms to reduce SSRF and credential-leakage risks.

## 15. Observability, concurrency limits, and lifecycle management

Spring Boot can integrate observation/Micrometer/tracing for WebClient instances built from the customized builder. However, this depends on actual dependencies, configuration, and versions. Replacing the builder or connector manually can cause observation data to differ from expectations; verify actual traces.

Useful attributes:

| Attribute/metric | Example | Purpose |
|---|---|---|
| Downstream service | `inventory` | Distinguish dependent systems |
| URI template | `/v1/stock?sku={sku}` | Avoid high cardinality |
| HTTP status | `503` or absent | Record status only when a response was received |
| Failure kind | `HTTP`, `CONNECT`, `TIMEOUT`, `DECODE` | Investigate failures at the right layer |
| Request duration | p95/p99 | Identify latency tail |
| Connection pool leased/pending | Per transport | Detect pool saturation |
| Retry attempts | `1`, `2` | See whether retries amplify load |
| Trace/correlation ID | Non-sensitive ID | Correlate across gateway and API |

Non-blocking WebClient does not mean immune to overload. Large responses, high concurrency, or a blocking filter can exhaust CPU, memory, event loops, or pools. Cap concurrency, body size, retries, and overall deadlines according to both application and upstream capacity.

When owning a connection provider, Netty event loop, or JDK `HttpClient`, close them according to application lifecycle. Do not close them inside a single call, and do not recreate them per request. When rotating TLS, proxy, or endpoint settings, prepare the new client configuration and roll out gracefully so in-flight requests do not rely on prematurely disposed resources.

## 16. Testing WebClient from logic to wire behavior

A unit test with a fake exchange function can verify parsing, status mapping, and filter logic; however, it **does not prove** pooling, DNS, TCP connect timeout, TLS, or streaming work in practice. For those properties, use an HTTP mock server such as WireMock/MockWebServer and a production-like connector.

| Scenario | What to verify |
|---|---|
| Boot-injected builder | Expected customizers, headers, and observation are applied |
| Two WebClient beans | Base URL and transport policies match each partner |
| URI containing `/`, `%`, `+`, `&` | Raw query/path encoded properly, no double-encoding |
| Two tenants sending concurrently | Authorization headers do not leak across tenants |
| `200 application/json` | Decoder and schema validation succeed |
| `404`, `429`, `503` | Status preserved and mapped per contract |
| `502 text/html` from gateway | Does not attempt to parse HTML as a valid JSON DTO |
| `200` with malformed JSON | Reports decode error |
| Oversized body | Codec memory limit rejects invalid payload |
| Pool exhaustion | Distinguish pool acquisition timeout from connect timeout |
| TCP connect stall | Actual transport connect timeout fires |
| Server accepts then holds headers | Response timeout or pipeline timeout triggers |
| Truncated response body stream | Partial body rejected; resources released |
| Cancelled subscription | Connections/buffers not held indefinitely |
| Subscribing twice to POST | Test detects two requests; idempotency applied |
| Timeout after Payment processing | No duplicate transaction or misclassified outcome |
| Trace/log | Valid correlation ID, no leaked tokens or sensitive data |

### StepVerifier example with mock HTTP server

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import reactor.test.StepVerifier;

StepVerifier.create(
        inventoryGateway.getStock("ABC-123", "test-token"))
        .assertNext(stock -> {
            assertEquals("ABC-123", stock.sku());
            assertTrue(stock.available() >= 0);
        })
        .verifyComplete();
```

This example assumes `reactor-test` is a test dependency and `inventoryGateway` points to a running HTTP mock server returning valid JSON. `StepVerifier` alone does not start a server or validate connector configuration.

### Distinguishing response timeout and connect timeout tests

- **Response timeout:** mock server accepts the connection and request, then intentionally delays sending headers. This does not test connect timeout.
- **Connect timeout:** requires a proxy or fault injection creating a new connection that does not complete; a handler sleeping after accepting does not test that phase.
- **Pool timeout:** set a small pool limit, hold requests/connections in a controlled manner, and issue an additional request; observe pending acquire timeout.
- **TLS error:** test certificate mismatch or custom trust store; never disable certificate verification as a "fix".
- **HTTP 504:** mock returns status 504 in time; the client must record an HTTP error, not misclassify it as a local timeout.

## 17. Integrated scenario: Inventory and Payment

A Spring Boot 3.3 application uses WebClient for two dependencies:

- **Inventory API:** `GET /v1/stock`, reads JSON data, may perform bounded retries on transient errors.
- **Payment API:** `POST /v1/payments`, has side effects, requires an idempotency key and dedicated TLS/timeout policies.

```mermaid
flowchart TB
    A["WebClient.Builder from Boot + shared customizers"] --> B["Inventory WebClient"]
    A --> C["Payment WebClient"]
    B --> D["Inventory Connector / Pool"]
    C --> E["Payment Connector / Pool"]
    D --> F["Inventory API"]
    E --> G["Payment API"]
    H["InventoryGateway: GET, raw SKU"] --> B
    I["PaymentGateway: POST, idempotency key"] --> C
```

Sound design:

1. Inject Boot's builder to preserve shared codecs, observation, and customizers.
2. Build a WebClient bean per partner at startup; configure URI, connector, TLS, and pool per contract.
3. Put tokens, raw URI variables, correlation IDs, payloads, and idempotency keys on **individual requests**.
4. For Inventory, retry GET based on appropriate statuses/causes with backoff and deadline; do not retry indefinitely when upstream is overloaded.
5. For Payment, on timeout after sending a request, treat the outcome as undetermined; reconcile or retry per contract with the same idempotency key.
6. Monitor pool metrics, p95/p99 latency, timeout phases, retry counts, and decode errors.
7. Test against a mock HTTP server with a production-like connector, not just publisher unit tests.
8. On shutdown, dispose custom resources by lifecycle; when changing transport settings, shift traffic cleanly.

Not every service needs a custom pool or connector. If Boot's default transport meets requirements, keeping configuration minimal and focusing on deadlines, auth, error handling, and clear tests is often easier to operate.

## 18. Self-check questions

1. How do `WebClient.Builder`, `WebClient`, and `ClientHttpConnector` differ in responsibility?
2. Why is the Spring Boot auto-configured builder preferable to creating standalone clients in every adapter?
3. Does prototype scope of the builder mean creating a new WebClient per HTTP request?
4. When should you use `webClient.mutate()` versus setting headers directly on a request?
5. Which connectors are commonly available on Spring Framework 6.1 and how do they differ at the transport level?
6. Which stages do `pendingAcquireTimeout`, `CONNECT_TIMEOUT_MILLIS`, and `responseTimeout` protect?
7. Why must an application-created `ConnectionProvider` be disposed?
8. Is `Reactor Netty.responseTimeout` equivalent to `Mono.timeout`?
9. When placing `timeout` before versus after `retryWhen`, how does the total wait time change?
10. Why must a per-tenant bearer token be placed in the request header instead of mutating a shared builder?
11. Why can two subscriptions to a POST publisher create two transactions?
12. How do `retrieve().onStatus(...)` and `exchangeToMono(...)` differ in response-handling control?
13. When receiving `200 text/html` instead of JSON, how should the error be classified?
14. Why does a reactive WebClient still need memory limits and concurrency limits?
15. Which shared settings suit `WebClientCustomizer`, and which belong per partner?
16. Why does using `StepVerifier` alone not prove connect timeouts or pooling?
17. When receiving HTTP status 504, should it be recorded as a client timeout exception?
18. When changing connector or TLS configuration, how must the lifecycle of in-flight requests be protected?

**Key takeaway:** `WebClient.Builder` defines facade configuration; a built `WebClient` can be reused across requests; `ClientHttpConnector` bridges the facade to the transport executing DNS, TLS, connection pooling, and timeouts. Spring Boot 3.3 supplies customized builders and manages the corresponding integrations, but **does not automatically infer contracts, retry safety, or business deadlines**. Reliable organization means injecting Boot's builder, configuring per-partner clients at startup, passing per-request data cleanly, managing transport resource lifecycles, and testing both reactive pipelines and real network behavior.
