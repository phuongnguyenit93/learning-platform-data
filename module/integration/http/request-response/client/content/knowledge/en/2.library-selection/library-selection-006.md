# Mapping APIs Across Java 21, Spring Framework 6.1, and Spring Boot 3.3

When building an HTTP client for a service-integration application, the question "which API should we use?" only makes sense alongside **platform versions**, the application's processing model, and operational requirements. This lesson takes three concrete baselines: **Java 21**, **Spring Framework 6.1**, and **Spring Boot 3.3**. The goal is to know which APIs truly exist at each layer, write the same call in each style, and avoid confusing framework-provided capabilities with Spring Boot-configured support.

The running context is an ordering service querying an Inventory API: `GET https://inventory.example.com/v1/stock?sku=ABC-123`, receiving JSON `{"sku":"ABC-123","available":8}`. The exercise focuses on **library selection and API syntax mapping**; decisions on URIs, headers, authentication, timeouts, retries, connection management, observability, and testing are pointed out where they affect the choice.

## 1. Distinguishing Three Layers: JDK, Spring Framework, and Spring Boot

| Platform | APIs Available in Lesson Scope | Primary Role | What Not to Assume by Default |
|---|---|---|---|
| **Java 21** | `java.net.http.HttpClient`, `HttpRequest`, `HttpResponse` | Standard JDK HTTP client; synchronous calls via `send` or asynchronous via `sendAsync` | Does not automatically map JSON to Java objects per business contract; has no built-in business retry policy |
| **Spring Framework 6.1** | `RestClient` in `spring-web`, `WebClient` in `spring-webflux`, `RestTemplate` remains usable | Provides Spring-style client APIs, body conversion, URI encoding, and status handling | Does not mean every client uses the same transport, pool, timeout, or execution model |
| **Spring Boot 3.3** | Auto-configures `RestClient.Builder` and `WebClient.Builder` when corresponding libraries are present | Provides dependency management, pre-configured builders, and Boot ecosystem configuration/observability integration | Boot does not invent a new HTTP protocol; it does not automatically ensure business-appropriate retries, timeouts, or idempotency |

Key compatibility milestones to remember:

- Spring Framework 6.1 requires **Java 17 or newer**, so running on Java 21 is supported.
- Spring Boot 3.3 also has a minimum of **Java 17** and manages matching Spring Framework 6.1.x versions within the 3.3.x release line. Specific patch levels depend on the chosen Boot version.
- In a Spring Boot project, let **Boot's dependency management** select compatible Spring library versions; do not manually override a different Spring Framework version just to "match" an example.
- Java 21 makes **virtual threads** official. They can help many synchronous I/O-waiting tasks coexist efficiently, but they do not change the nature of `RestClient`/`HttpClient.send` APIs and do not make the target service faster.
- This lesson intentionally compares the stated versions and **does not claim they are the latest releases** of each product.

The dependency relationship can be visualized as follows:

```mermaid
flowchart TB
    A[Application on Java 21] --> B{Choose HTTP calling approach}
    B --> C[JDK java.net.http.HttpClient]
    B --> D[Spring Framework 6.1 RestClient]
    B --> E[Spring Framework 6.1 WebClient]
    F[Spring Boot 3.3] -. configures builders & integrations .-> D
    F -. configures builders & integrations .-> E
    D --> G[ClientHttpRequestFactory / HTTP transport]
    E --> H[ClientHttpConnector / HTTP transport]
    C --> I[JDK HTTP transport]
```

**Key point:** `RestClient` and `WebClient` are application-side API layers. The mechanism that actually opens connections, manages pools, runs TLS, and enforces timeouts may be handled by different underlying transports. Therefore, identical client syntax **does not guarantee identical connection behavior** if the classpath or configuration changes.

## 2. Comparing Each HTTP Operation

The table below places the same requirement side by side across three programming styles. Boot typically reuses Framework APIs rather than inventing separate calling syntax.

| Requirement | JDK `HttpClient` (Java 21) | `RestClient` (Framework 6.1) | `WebClient` (Framework 6.1) |
|---|---|---|---|
| Create client | `HttpClient.newBuilder().build()` | `RestClient.builder().build()` | `WebClient.builder().build()` |
| Builder from Spring Boot 3.3 | No automatic JDK builder just from using Boot | Inject `RestClient.Builder` | Inject `WebClient.Builder` |
| Parameterized URI | Construct `URI` and encode parameters in context | `uri(...)` with URI template or `UriBuilder` | `uri(...)` with URI template or `UriBuilder` |
| HTTP method | `HttpRequest.newBuilder(uri).GET()` / `.POST(...)` | `get()`, `post()`, `put()`, `delete()`, `method(...)` | Corresponding methods: `get()`, `post()`, … |
| Headers | `HttpRequest.Builder.header(...)` | `header(...)`, `headers(...)`; default headers can be set on builder | `header(...)`, `headers(...)`; default headers can be set on builder |
| Send JSON | Serialize manually and use `BodyPublishers.ofString(...)` or suitable publisher | `body(object)` paired with message converters | `bodyValue(object)` paired with codecs |
| Receive body | `BodyHandlers.ofString()`, `ofByteArray()`, `ofInputStream()`… | `retrieve().body(MyType.class)` | `retrieve().bodyToMono(MyType.class)` |
| Synchronous call | `send(...)` | Normally a blocking call when reading the body | Can call `block()` at an appropriate boundary, though not the reactive default |
| Asynchronous call | `sendAsync(...)` returns `CompletableFuture` | No core reactive model like WebClient | `Mono<T>`, `Flux<T>`; executes upon subscription |
| Handle `4xx`/`5xx` | Inspect `statusCode()` manually | `retrieve()` throws exceptions by default; customize via `onStatus(...)` | `retrieve()` emits error signals by default; customize via `onStatus(...)` |
| Full response access | `HttpResponse<T>` | `exchange(...)` or appropriate status handlers | `exchangeToMono(...)` / `exchangeToFlux(...)` |
| Connect timeout | `HttpClient.Builder.connectTimeout(...)` | Configured via request factory/transport | Configured via connector/transport |
| Business retries | Implement manually or use a resilience library | Configured at application layer or resilience mechanism | Can use Reactor `retryWhen(...)` with suitable predicates and limits |

Two notes when reading the table:

1. **`sendAsync` is not strictly equivalent to `WebClient`.** `CompletableFuture` models the asynchronous result of one operation; `Mono`/`Flux` belong to Reactive Streams, featuring subscription, cancellation, and demand-driven flow control (backpressure) where supported.
2. **Having a JSON converter does not mean responses are always valid.** Spring can deserialize JSON into a record or DTO when dependencies and codecs align, yet the application must still validate required fields, business values, and missing bodies.

## 3. Same GET Request with JDK HttpClient on Java 21

The snippet below uses standard Java 21 APIs with no Spring dependency. It configures a connect timeout, a per-request timeout, constructs a URI from a fixed host, and encodes the query parameter before sending:

```java
import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public final class InventoryJdkClient {
    // Reuse a single HttpClient across requests.
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public String fetchStockJson(String sku)
            throws IOException, InterruptedException {

        String encoded = URLEncoder.encode(sku, StandardCharsets.UTF_8);
        URI uri = URI.create(
                "https://inventory.example.com/v1/stock?sku=" + encoded);

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(3))
                .header("Accept", "application/json")
                .GET()
                .build();

        try {
            HttpResponse<String> response = client.send(
                    request,
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

            return switch (response.statusCode()) {
                case 200 -> response.body();
                case 404 -> throw new IllegalArgumentException(
                        "SKU does not exist: " + sku);
                default -> throw new IOException(
                        "Inventory API returned HTTP " + response.statusCode());
            };
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw ex;
        }
    }
}
```

The example returns a JSON string to keep responsibility boundaries clear: the JDK handles HTTP; application code or an external JSON library turns `String` into domain types. In real usage, classify errors more distinctly instead of collapsing every non-`200`/`404` status into `IOException`, and validate `Content-Type` and body structure.

Java 21 also provides:

- `client.sendAsync(request, BodyHandlers.ofString())` returning `CompletableFuture<HttpResponse<String>>`, enabling composition of multiple async calls without blocking the calling thread.
- HTTP/1.1 and HTTP/2 depending on server capability, configuration, TLS, and negotiation; preferring HTTP/2 does not guarantee the negotiated connection uses HTTP/2.
- `HttpClient` lifecycle management with termination APIs like `close()`/`shutdown()` in Java 21. The client should be reused and closed only at the end of its appropriate lifecycle; never create and close a separate client per request.
- `HttpClient` can invoke `send` from virtual threads, though connection limits, downstream rate limits, and deadlines must still be controlled separately.

With plain JDK, response classification, JSON conversion, token injection, metrics, and retry policies must typically be built in application code or added components. In return, small projects avoid pulling in the entire Spring ecosystem just to call one endpoint.

## 4. Same GET Request with Spring Framework 6.1 RestClient

**`RestClient` was introduced in Spring Framework 6.1.** It is a synchronous HTTP client API with fluent syntax leveraging familiar Spring Web components like URI builders, message converters, interceptors, and status handlers.

In a Spring Boot 3.3 app that includes `spring-boot-starter-web`, you can inject the Boot-configured `RestClient.Builder`. The code below uses `@Value` to externalize the host into configuration rather than hardcoding partner addresses in logic:

```java
import java.util.NoSuchElementException;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

@Service
public class InventoryRestGateway {
    private final RestClient api;

    public InventoryRestGateway(
            RestClient.Builder builder,
            @Value("${integration.inventory.base-url}") String baseUrl) {
        this.api = builder
                .baseUrl(baseUrl)
                .build();
    }

    public Stock getStock(String sku) {
        Stock stock = api.get()
                .uri(uri -> uri.path("/v1/stock")
                        .queryParam("sku", sku)
                        .build())
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .onStatus(
                        status -> status.value() == 404,
                        (request, response) -> {
                            throw new NoSuchElementException(
                                    "SKU does not exist: " + sku);
                        })
                .body(Stock.class);

        if (stock == null) {
            throw new IllegalStateException("Inventory API returned empty body");
        }
        return stock;
    }

    public record Stock(String sku, int available) {}
}
```

Example configuration:

```yaml
integration:
  inventory:
    base-url: https://inventory.example.com
```

Here `Stock` is a Java record. With an appropriate JSON converter in Spring Web, Spring maps the body directly to the record without calling `ObjectMapper.readValue` inside every client method. However, a record field of primitive type `int` may still receive a default value when data is missing depending on converter settings; if the contract requires distinguishing "missing" from "0," use nullable types/validation or an appropriate DTO to check.

With `retrieve()`, unhandled `4xx`/`5xx` responses are turned into exceptions by Spring's default behavior. When you need to inspect every response for nuanced decisions (e.g., an API using `409` as a business outcome), use `onStatus(...)` or `exchange(...)` to handle status and body explicitly. When switching to `exchange(...)`, handle statuses proactively because `retrieve()`'s default status-handler behavior does not apply the same way.

**`RestTemplate` still exists** in Spring Framework 6.1, and existing systems can keep using it. Do not assume `RestTemplate` has stopped working or must all be replaced immediately upon upgrading to Spring 6.1. For new synchronous code, `RestClient` is generally easier to read and extend via its fluent API.

## 5. Same GET Request with Spring Framework 6.1 WebClient

`WebClient` lives in Spring WebFlux and suits applications choosing a reactive model or needing to compose asynchronous data streams. Unlike `RestClient`, a method returning `Mono<Stock>` is a **task description**, not an already-sent request; execution is tied to subscription.

```java
import java.util.NoSuchElementException;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

@Service
public class InventoryReactiveGateway {
    private final WebClient api;

    public InventoryReactiveGateway(
            WebClient.Builder builder,
            @Value("${integration.inventory.base-url}") String baseUrl) {
        this.api = builder
                .baseUrl(baseUrl)
                .build();
    }

    public Mono<Stock> getStock(String sku) {
        return api.get()
                .uri(uri -> uri.path("/v1/stock")
                        .queryParam("sku", sku)
                        .build())
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .onStatus(
                        status -> status.value() == 404,
                        response -> Mono.error(
                                new NoSuchElementException(
                                        "SKU does not exist: " + sku)))
                .bodyToMono(Stock.class);
    }

    public record Stock(String sku, int available) {}
}
```

In a reactive flow, callers should compose `Mono` via `map`, `flatMap`, `zip`, or suitable operators. Never call `block()` inside an event-loop thread because it blocks threads meant to serve many connections. If an MVC application uses `WebClient` for an isolated operation and needs a synchronous result, `block()` may be acceptable at a **deliberately designed synchronous boundary**, after setting deadlines and sizing execution resources.

With `WebClient.retrieve()`, HTTP errors typically become `WebClientResponseException` by default; failures while sending the request are a separate category, such as `WebClientRequestException`. When full control over status and body is required, use `exchangeToMono(...)`/`exchangeToFlux(...)` and ensure the body is consumed or properly released. Reactor `retryWhen(...)` can resend failed requests; it does not inherently know whether a payment `POST` is safe to repeat.

## 6. What Does Spring Boot 3.3 Actually Add?

With Spring Boot 3.3, you do not need to call `RestClient.builder()` or `WebClient.builder()` ad hoc across application classes. Boot can provide pre-configured builders via dependency injection when the relevant classpath conditions are met.

Minimal orientation dependency comparison (Gradle Kotlin DSL; assuming the project already configures the Spring Boot 3.3 plugin/BOM):

```kotlin
dependencies {
    // Spring MVC application, using RestClient and Spring Web components.
    implementation("org.springframework.boot:spring-boot-starter-web")

    // Add only when WebClient / Spring WebFlux is needed.
    // implementation("org.springframework.boot:spring-boot-starter-webflux")

    // When Spring Boot observability/metrics integrations are needed.
    // implementation("org.springframework.boot:spring-boot-starter-actuator")
}
```

| Case | Relevant Dependency / API | Consequence |
|---|---|---|
| Java 21 app without Spring | JDK `java.net.http` | No starters needed; manage JSON and policies yourself |
| Spring MVC/Boot app needing synchronous HTTP calls | `spring-web` / `spring-boot-starter-web`, inject `RestClient.Builder` | Uses Spring Web converters and integrations |
| Reactive/Boot app needing asynchronous HTTP calls | `spring-webflux` / `spring-boot-starter-webflux`, inject `WebClient.Builder` | Uses Reactor `Mono`/`Flux` and an appropriate reactive transport |
| App only maintaining legacy calls | `RestTemplate` | Still compatible with Spring 6.1; weigh migration cost vs. benefit |

A Spring MVC application can still use `WebClient`; having `WebClient` present **does not automatically turn** synchronous controllers into reactive ones. When both Web and WebFlux starters are on the classpath, Spring Boot generally favors servlet web (MVC) auto-configuration unless configured otherwise. Pick dependencies according to server and client needs rather than pulling in both starters blindly.

Spring Boot can influence request-factory/connector selection based on which HTTP libraries exist on the classpath. Adding or removing an HTTP transport dependency can alter connection pooling, TLS, and timeout behavior even when `RestClient.get()` source code stays identical. Where those properties matter operationally, **choose the transport intentionally and test actual behavior**.

Using Boot-injected builders allows configured customizers and observability integrations on the builder to take effect; calling static builder APIs everywhere can bypass centralized settings. Exact behavior depends on dependencies, configuration, and bean wiring; **Actuator does not replace business error-handling and retry policies**.

## 7. Same Timeout Concept, Different Configurations

Timeout configuration is the clearest example of the boundary between the **client API** and the **transport**. The three snippets below are illustrative configuration options, not three components that must coexist in one application.

### 7.1. JDK: Connection Timeout and Request Timeout

```java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(3))
        .GET()
        .build();
```

`connectTimeout` on `HttpClient.Builder` mainly limits establishing a new connection; `timeout` on `HttpRequest.Builder` applies to the request exchange under JDK mechanics. If a business flow involves multiple attempts, the application still needs an **overall deadline** that is not breached when retry durations add up.

### 7.2. Spring RestClient: Depends on the Request Factory

You can specify Spring Framework 6.1's `JdkClientHttpRequestFactory` to run JDK `HttpClient` underneath:

```java
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpClient jdk = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

JdkClientHttpRequestFactory factory =
        new JdkClientHttpRequestFactory(jdk);
factory.setReadTimeout(Duration.ofSeconds(3));

RestClient api = RestClient.builder()
        .baseUrl("https://inventory.example.com")
        .requestFactory(factory)
        .build();
```

In Spring Boot, you can apply the factory onto the injected `RestClient.Builder` to preserve other customizations provided by the application or Boot. The `readTimeout` property name and execution behavior depend on the request factory; do not assume all transports measure time identically. In particular, **a read timeout does not automatically replace a business-level deadline**.

### 7.3. Spring WebClient: Depends on the Client Connector

With Reactor Netty (a popular transport choice for `WebClient`), you can configure it as follows:

```java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

reactor.netty.http.client.HttpClient netty =
        reactor.netty.http.client.HttpClient.create()
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2_000)
                .responseTimeout(Duration.ofSeconds(3));

WebClient api = WebClient.builder()
        .baseUrl("https://inventory.example.com")
        .clientConnector(new ReactorClientHttpConnector(netty))
        .build();
```

Reactor Netty's `responseTimeout` relates to network-layer read waiting and should not be mechanically treated as an end-to-end business deadline. In a reactive pipeline you can add an extra deadline such as `getStock(sku).timeout(Duration.ofMillis(800))`, yet cancelling a subscription after timeout **does not prove the upstream did not process the request**.

Note two distinct types sharing the simple name `HttpClient`:

- `java.net.http.HttpClient`: the JDK API.
- `reactor.netty.http.client.HttpClient`: the Reactor Netty transport.

Use fully qualified names when configuring both in the same file to avoid importing the wrong class.

## 8. How Do Error and Retry Mechanics Differ?

Suppose the Inventory API returns `503`, drops the connection, or returns `200` with a schema-invalid body. Each API surfaces these failure classes differently:

| Symptom | JDK `HttpClient` | `RestClient` | `WebClient` |
|---|---|---|---|
| HTTP `503` response received | `send` can still return `HttpResponse`; must inspect `statusCode()` | `retrieve()` raises a status error by default | `retrieve()` emits an error signal in `Mono`/`Flux` |
| Connection error | Typically via `IOException` and subtypes | May raise `ResourceAccessException` with inner cause | Typically emits `WebClientRequestException` with inner cause |
| Request timeout | Typically via `HttpTimeoutException` or matching subtype | Depends on transport/request factory; classify root cause | Depends on connector or timeout operator; distinguish failure type |
| Malformed or undecodable JSON | Handled by manual parsing or external JSON library | Body conversion error from message converter | Decode/serialization error in reactive pipeline |
| Retrying | Bounded loop or resilience library | Policy at caller layer / resilience library | Can use `retryWhen` while filtering error types and capping attempts |

Do not write a generic "retry three times on any error" helper for every endpoint. A `GET` request can be retried on transient failures while budget remains; a `400` from invalid input cannot. For a payment-creating `POST`, **a lost response does not mean the operation failed**: an idempotency key or partner status reconciliation is required before repeating. Whether using JDK, `RestClient`, or `WebClient`, this is a business rule, not an automatic feature of a Java or Spring version.

With Spring `WebClient`, `retryWhen` causes the subscriber to re-subscribe to the publisher. For an HTTP call, that can trigger **a brand-new network request**. Bound attempt counts, backoff/jitter, allowed error types, and remaining deadline budget; prevent multiple layers from retrying simultaneously and multiplying traffic.

## 9. Authentication, Connections, Observability, and Testing: Mapping Responsibilities

When designing a reliable HTTP client, API selection must also weigh operations:

| Requirement | Java 21 JDK | Framework 6.1 | Spring Boot 3.3 |
|---|---|---|---|
| Bearer token | Add appropriate header per request or via adapter | `defaultHeader`/interceptor for RestClient; filter for WebClient | Can centralize via beans/builders and Spring Security integration when added |
| TLS and redirects | Configure JDK client, `SSLContext`/`SSLParameters`, and redirect policy as needed | Handled via transport / request factory / connector | May assist with configuration, but verify the transport actually in use |
| Connection reuse | Reuse `HttpClient` | Reuse `RestClient` or `WebClient` and transport | Manage beans, builders, and shared resources via configuration |
| Connection/concurrency limits | Control via architecture, executors, and transport capabilities | Depends on transport and blocking/reactive model | Boot does not pick "correct" per-partner limits automatically |
| Metrics/tracing | Instrument manually or use external components | Framework observability integration hooks | Integrates Micrometer Observation/Actuator with proper dependencies and config |
| Testing status/body | Mock HTTP server or fake endpoint | Spring Test, mock server, and adapter tests | Combine Spring tests with real-network integration tests |
| Testing timeouts/TLS/pool | Test server with delays/connection drops | Must route through real request factory/connector | Must test actual Boot configuration and deployment classpath |

With `RestClient`, Spring Test offers `MockRestServiceServer` to verify method, URI, headers, and responses at the application level. With `WebClient` or JDK client, a real HTTP mock server like WireMock or MockWebServer reproduces slowness, truncated responses, and connection errors. An in-memory mock replacing the transport usually **cannot verify** connect timeouts, TLS handshakes, or connection-pool behavior: those require integration tests over real networking/transports.

Client layers must also protect data. Never log access tokens, cookies, payment details, or sensitive full bodies; restrict target hosts to prevent SSRF; never disable TLS certificate verification to bypass connection errors. Observability should separate HTTP errors, network errors, deserialization errors, and retries that eventually succeed.

## 10. Choosing an API for Specific Scenarios

| Context | Starting Choice | Rationale | What Must Be Confirmed Before Finalizing |
|---|---|---|---|
| Small Java 21 CLI/worker calling a few REST endpoints without Spring | **JDK `HttpClient`** | Built into JDK; supports sync/async | Who owns JSON mapping, timeouts, authentication, retries, and metrics |
| Spring Boot 3.3 MVC with synchronous request/response handling | **`RestClient`** | Integrates Spring Web, JSON converters, and Boot builder | Request factory, concurrency limits, timeouts, and status handling |
| Spring WebFlux with asynchronous I/O flows | **`WebClient`** | Fits naturally with `Mono`/`Flux` and reactive pipelines | No blocking on event loop; control cancellation, retries, and memory |
| Spring MVC stably calling `RestTemplate` | **Keep or gradually migrate to `RestClient`** | Avoid pointless migration cost if no issues exist | Regression-test status mapping, interceptors, converters, and timeouts when migrating |
| Java 21 blocking app with high request concurrency | **`RestClient`/JDK client, consider virtual threads** | Keeps synchronous programming style while lowering I/O-wait thread cost | Virtual threads do not fix upstream limits, connection pools, or deadlines |
| System mixing MVC and WebClient | **Choose per call path** | Integrates each client at the right boundary | Avoid calling `block()` on reactive event loops; inspect dependencies/transport |

For example, a Spring MVC app writing `InventoryRestGateway` as in Section 4 is a sound choice if the service simply needs the result right away to process an order. If the same app must combine dozens of asynchronous streams from multiple APIs and stream data progressively to callers, `WebClient` can fit better. Still, switching to reactive **will not speed up an endpoint** if the bottleneck lies in the Inventory API or allowed connection counts.

In Spring Boot 3.3 on Java 21, depending on architecture, virtual-thread support can be enabled for Boot-managed execution mechanisms:

```properties
spring.threads.virtual.enabled=true
```

This setting neither makes every HTTP request non-blocking nor resolves connection limits on its own. Observe the actual thread model, transport, and latency under load. Adopting virtual threads should be validated by measurement rather than treated as the sole reason to drop WebClient or vice versa.

## 11. Self-Verification Process When Upgrading or Replacing a Client

Suppose a system moves from Java 17 / older Spring Boot to **Java 21 + Boot 3.3**, and wants to replace `RestTemplate` with `RestClient`. Follow these steps in order:

1. **Lock version milestones:** confirm Java runtime/compile target is 21, Boot 3.3.x, and Boot-managed Framework 6.1.x; use only APIs available in those milestones.
2. **Inventory call contracts:** methods, URI templates, headers, authentication, body types, per-status handling rules, and idempotency requirements.
3. **Map equivalent APIs:** how requests are built and responses decoded; specifically address differences between `RestTemplate` exception handlers and `RestClient.retrieve()`/`exchange()`.
4. **Pick the transport explicitly:** know which factory/connector is active, plus connection reuse, TLS, proxies, timeouts, and concurrency limits.
5. **Centralize configuration in builders/beans:** hosts, default headers, observability, timeouts, and policies should be managed per partner instead of copy-pasted.
6. **Test the full scenario suite:** valid `2xx`, `4xx`, `429`, `5xx`, malformed bodies, connect/read timeouts, dropped connections, retries, and duplicate side effects.
7. **Compare before vs. after replacement:** p95/p99 latency, connection counts, timeouts, retries, business outcomes, and logs/traces. Declare equivalence only after critical behaviors are verified.

### Self-Check Questions

1. Is `RestClient` provided by Java 21, Spring Framework 6.1, or Spring Boot 3.3? What does Spring Boot add?
2. What are the differences in **return type and execution timing** between `sendAsync()`, `RestClient.retrieve().body()`, and `WebClient.retrieve().bodyToMono()`?
3. Why is an overall business deadline still required even when `HttpClient.Builder.connectTimeout()` is configured?
4. Why can changing a transport dependency alter connections and timeouts while `RestClient` code remains unchanged?
5. In a Spring MVC app, when does `RestClient` fit better, and when does `WebClient` bring significant benefits?
6. If `POST /payments` times out, which of the three APIs automatically prevents duplicate payment? What must the business contract handle?
7. Why can a mock that only returns successful JSON not prove a client operates reliably on Java 21 and Boot 3.3?

**Lesson takeaway:** Java 21 provides the standard JDK HTTP client; Spring Framework 6.1 adds synchronous `RestClient` and reactive `WebClient`; Spring Boot 3.3 helps configure and integrate their builders. The right choice must rest on **processing model, API contract, actual transport, and behavioral testing**, while keeping authentication, timeout, retry, and connection policies in places you control.
