# Testing Clients Using RestClient, WebClient, or OpenFeign

## 1. Goal and Problem to Solve

In a Java/Spring microservice architecture, **checkout-service** calls **inventory-service** to read stock levels before confirming an order. A development team might build the HTTP client using **Spring RestClient**, **Spring WebClient**, or **Spring Cloud OpenFeign**. Despite targeting the same endpoint and JSON response, the three clients differ in URL configuration, HTTP execution, JSON conversion, header propagation, error handling, and JUnit assertions.

Merely mocking **InventoryClient.getStock(...)** with Mockito does not prove the client emits the right **GET**, URI, or headers, or parses real responses. Conversely, if every test calls an `inventory-service` instance deployed on a shared environment, tests become flaky due to network issues, shifting data, and deployment timing.

**Pact consumer testing** creates a practical test boundary: declare HTTP interactions with the Pact DSL, let the **real** HTTP client send requests to the **Pact mock server**, verify requests and sample responses, and generate a **pact file**. `inventory-service` uses that pact file for **provider verification** against its real implementation; Pact Broker tracks contracts and verification results by version.

This lesson belongs to the **Pact with Spring** chapter of module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**. The module covers automating contract testing in Java/Spring with Pact, Pact Broker, and Spring Cloud Contract—from writing consumer interactions to provider verification, stub generation, data isolation, versioning, and CI/CD integration. This lesson specifically focuses on **bringing RestClient, WebClient, and OpenFeign into the same Pact consumer testing workflow**.

After this lesson, you will be able to:

1. Explain why real HTTP adapters must be tested instead of mocking only business interfaces.
2. Use a single Pact interaction across all three client styles while knowing how each test executes.
3. Point `RestClient` and `WebClient` base URLs to `mockServer.getUrl()`.
4. Build a real Feign proxy for testing and distinguish test proxies from Spring-managed OpenFeign beans.
5. Write assertions for blocking responses, reactive `Mono`, and exception behavior.
6. Protect `404`/`503` branches, empty JSON/`204`, headers, queries, and DTO mapping.
7. Avoid false-green tests and trace the pact file's journey onward to provider verification and CI.

## 2. One HTTP Contract, Three Client Implementations

Running scenario:

~~~http
GET /api/stocks/SKU-123 HTTP/1.1
Accept: application/json
~~~

`inventory-service` promises it can return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-123",
  "available": 7,
  "backorder": false
}
~~~

DTO used by `checkout-service`:

~~~java
public record StockView(
    String sku,
    int available,
    boolean backorder
) {}
~~~

**What is shared:** Regardless of which library implements the client, the request must use the right method, path, and headers; JSON must deserialize into `StockView`; and the consumer must behave deterministically on error statuses or empty bodies.

**What differs:** How tests execute and inject the mock server URL into the adapter.

| Criterion | RestClient | WebClient | Spring Cloud OpenFeign |
| --- | --- | --- | --- |
| Call model | Synchronous, fluent API. | Reactive, typically returns `Mono`/`Flux`. | Declarative interface; typical proxies use blocking calls. |
| URL configuration | `RestClient.builder().baseUrl(...)`. | `WebClient.builder().baseUrl(...)`. | Bean/proxy needs URL via Spring Cloud config or Feign builder. |
| HTTP trigger | When calling `retrieve`/`execute`. | When a subscriber attaches to `Mono`/`Flux`. | When invoking a method on the Feign proxy. |
| Success result | `StockView` or `ResponseEntity`. | `Mono<StockView>`, `Mono<ResponseEntity<...>>`. | `StockView` or return type declared on interface. |
| Default 4xx/5xx error | `retrieve()` typically throws `RestClientResponseException`. | `retrieve()` emits `onError` with `WebClientResponseException`. | Feign typically throws `FeignException` on error statuses. |
| JUnit testing | Assert returned values/exceptions directly. | `StepVerifier` to subscribe and assert. | Invoke real proxy, assert values/exceptions. |
| Common pitfall | Test mocks `RestClient` instead of real HTTP. | Forgetting to subscribe prevents request from running. | Mocking the Feign interface or omitting `Contract`/`Encoder`/`Decoder`. |

Any of these tools can participate in contract testing. **Pact does not mandate a specific HTTP client**; it verifies real outgoing HTTP requests and serves sample responses to running consumer code.

## 3. Consumer Pact Test Flow in Spring

~~~mermaid
sequenceDiagram
    participant T as JUnit 5 + Pact
    participant C as Real Client (Rest/Web/Feign)
    participant M as Pact mock server
    participant F as Pact file
    T->>T: @Pact declares interaction
    T->>M: Start mock server
    T->>C: Pass mock URL and invoke business call
    C->>M: HTTP GET /api/stocks/SKU-123
    M->>M: Match request against pact
    M-->>C: 200 + sample JSON
    C-->>T: DTO / Mono / Feign result
    T->>T: Assert consumer behavior
    T->>F: Write pact artifact after valid test
~~~

Differences across HTTP clients appear during **invocation, request triggering, and assertions**. **Pact interactions do not need to be rewritten into three separate contracts** if all three adapters emit the exact same HTTP contract.

In a real system, `checkout-service` normally picks **one adapter** for a given integration point. Testing all three adapters below serves as **three illustrative options**. You do not need to maintain all three merely while studying them; test the adapter your application actually deploys. If a single project intentionally supports multiple adapters, the same interaction can verify each adapter, provided artifact generation/interaction merging is managed according to your build's Pact settings.

## 4. Library Configuration and Versions

Examples assume:

- Java 17 or higher, JUnit Jupiter 5.
- Pact JVM consumer JUnit 5 with packages illustrated in this lesson.
- Spring Framework 6.1+ for **RestClient**; commonly used with Spring Boot 3.2+.
- Spring WebFlux for **WebClient** and Reactor Test for **StepVerifier**.
- Spring Cloud OpenFeign compatible with your project's Spring Boot version.

Illustrative Gradle Kotlin DSL **dependency coordinates** (versions not hardcoded):

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")

    // Add only when the application needs WebClient.
    implementation("org.springframework.boot:spring-boot-starter-webflux")

    // Add only when the application uses Spring Cloud OpenFeign.
    implementation("org.springframework.cloud:spring-cloud-starter-openfeign")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("au.com.dius.pact.consumer:junit5:<pact-version>")
    testImplementation("io.projectreactor:reactor-test")

    // Used for the Feign.builder + Jackson Decoder example.
    testImplementation("io.github.openfeign:feign-jackson")
}
~~~

With Spring Cloud, versions are typically managed via an **appropriate BOM** aligned with Spring Boot. Never pick a random Spring Cloud OpenFeign version just because a Java snippet compiles. Pact coordinates, APIs, and DSLs can also vary across generations; select one consistent library set for the project.

**Scope note:** If an application only uses `RestClient`, do not add WebFlux or OpenFeign just to write Pact tests. Install only the dependencies relevant to the library under test to reduce classpath conflicts and maintenance overhead.

## 5. Writing a Shared Pact Interaction

Define an interaction needed by the consumer:

**Given:** `SKU-123` exists in `inventory-service`.

**When:** `checkout-service` calls `GET /api/stocks/SKU-123` requesting JSON.

**Then:** the provider returns `200` JSON containing `sku`, `available`, and `backorder` with suitable matchers.

Example Pact JVM DSL:

~~~java
import au.com.dius.pact.consumer.Pact;
import au.com.dius.pact.consumer.dsl.PactDslJsonBody;
import au.com.dius.pact.consumer.dsl.PactDslWithProvider;
import au.com.dius.pact.core.model.RequestResponsePact;
import java.util.Map;

@Pact(consumer = "checkout-service", provider = "inventory-service")
RequestResponsePact stockAvailablePact(PactDslWithProvider builder) {
    return builder
        .given("SKU-123 tồn tại trong kho")
        .uponReceiving("GET tồn kho của SKU-123")
        .path("/api/stocks/SKU-123")
        .method("GET")
        .headers(Map.of("Accept", "application/json"))
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-123")
            .integerType("available", 7)
            .booleanType("backorder", false))
        .toPact();
}
~~~

**Distinguishing examples from matchers:**

| Field | Sample Value | DSL Commitment |
| --- | --- | --- |
| `sku` | `SKU-123` | Fixed value in this interaction. |
| `available` | `7` | Must be an integer, not necessarily 7 on the real provider. |
| `backorder` | `false` | Must be a boolean; provider verification can accept `true` if only type-matched. |
| `status` | `200` | HTTP 200 status in this provider state. |
| `Content-Type` | `application/json` | Response header per pact condition. |

On the mock server, the sample response has `available=7`, so consumer assertions can check 7. When provider verification runs against the real `inventory-service`, the integer matcher allows stock levels to vary legitimately.

**Provider state** does not create data during consumer tests. When the verifier runs on `inventory-service`, its handler must prepare data for `SKU-123`. Without a matching state handler or fixture, verification can fail even though client tests passed.

## 6. Testing `RestClient`: Synchronous Adapter

### 6.1. Production Client Accepting an External `baseUrl`

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class RestInventoryClient {
    private final RestClient http;

    public RestInventoryClient(String baseUrl) {
        this.http = RestClient.builder()
            .baseUrl(baseUrl)
            .build();
    }

    public StockView getStock(String sku) {
        return http.get()
            .uri("/api/stocks/{sku}", sku)
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .body(StockView.class);
    }
}
~~~

In the application, `baseUrl` can be injected from configuration, service discovery, or a `RestClient.Builder` bean. In Pact tests, pass **`mockServer.getUrl()`**. This keeps request construction and deserialization logic untouched; only the target endpoint changes.

### 6.2. JUnit 5 Consumer Pact Test

Assume `stockAvailablePact(...)` from section 5 sits in the same class:

~~~java
import au.com.dius.pact.consumer.MockServer;
import au.com.dius.pact.consumer.junit5.PactConsumerTestExt;
import au.com.dius.pact.consumer.junit5.PactTestFor;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;

import static org.junit.jupiter.api.Assertions.*;

@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "inventory-service")
class RestInventoryPactTest {

    // Place stockAvailablePact(...) from section 5 here.

    @Test
    @PactTestFor(pactMethod = "stockAvailablePact")
    void getStockDungHttpContract(MockServer mockServer) {
        RestInventoryClient client =
            new RestInventoryClient(mockServer.getUrl());

        StockView stock = client.getStock("SKU-123");

        assertNotNull(stock);
        assertEquals("SKU-123", stock.sku());
        assertEquals(7, stock.available());
        assertFalse(stock.backorder());
    }
}
~~~

**What the test verifies:**

1. Pact starts the mock HTTP server and loads the interaction.
2. `RestInventoryClient` sends GET with the URI and `Accept` header generated by real code.
3. The Pact mock server checks whether the request matches the interaction description.
4. The server returns the sample status/headers/body.
5. `RestClient` uses the project's JSON conversion to construct `StockView`.
6. Assertions verify the result received by `checkout-service`.

Never replace `RestInventoryClient` with a Mockito mock like **`when(client.getStock(...)).thenReturn(...)`**. That sends **no HTTP request** to the Pact mock server and ceases to test the integration boundary.

### 6.3. Strengths and Limitations

`RestClient` fits synchronous Spring MVC apps. Tests are straightforward because calls return `StockView` directly. Yet if production configures a custom `ObjectMapper`, message converters, interceptors, authentication, or retries on the `RestClient` bean, creating a fresh builder in the snippet above may **omit those settings**.

In real projects, inject the Boot-configured `RestClient.Builder` or build the adapter from the same factory as production, overriding only the base URL. When many Spring wiring properties must be checked, use a **Spring context test** to inject the real client bean into JUnit. Pact cannot verify settings that the test deliberately bypasses.

## 7. Testing `WebClient`: Never Forget to Subscribe

### 7.1. Adapter Returning `Mono` Instead of `StockView`

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class ReactiveInventoryClient {
    private final WebClient http;

    public ReactiveInventoryClient(String baseUrl) {
        this.http = WebClient.builder()
            .baseUrl(baseUrl)
            .build();
    }

    public Mono<StockView> getStock(String sku) {
        return http.get()
            .uri("/api/stocks/{sku}", sku)
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .bodyToMono(StockView.class);
    }
}
~~~

**Core point:** A `Mono` ordinarily only describes an asynchronous/reactive pipeline. Calling `client.getStock("SKU-123")` and storing the `Mono` does not emit an HTTP request yet. You must **subscribe** for the request to execute.

A very common testing bug:

~~~java
Mono<StockView> result = client.getStock("SKU-123");
assertNotNull(result); // Only confirms the Mono object exists!
~~~

This assertion does not prove any request reached the mock server, does not test JSON parsing, and does not verify `StockView` values.

### 7.2. Using Reactor `StepVerifier`

~~~java
import au.com.dius.pact.consumer.MockServer;
import au.com.dius.pact.consumer.junit5.PactConsumerTestExt;
import au.com.dius.pact.consumer.junit5.PactTestFor;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import reactor.test.StepVerifier;
import java.time.Duration;

import static org.junit.jupiter.api.Assertions.*;

@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "inventory-service")
class ReactiveInventoryPactTest {

    // Place stockAvailablePact(...) from section 5 here.

    @Test
    @PactTestFor(pactMethod = "stockAvailablePact")
    void webClientGuiGetVaDocJson(MockServer mockServer) {
        ReactiveInventoryClient client =
            new ReactiveInventoryClient(mockServer.getUrl());

        StepVerifier.create(client.getStock("SKU-123"))
            .assertNext(stock -> {
                assertEquals("SKU-123", stock.sku());
                assertEquals(7, stock.available());
                assertFalse(stock.backorder());
            })
            .expectComplete()
            .verify(Duration.ofSeconds(5));
    }
}
~~~

**`StepVerifier`** subscribes to the `Mono`, awaits the response, inspects emitted elements, and verifies clean completion. The timeout in the example prevents hanging indefinitely; it does not define an API latency SLA.

Never call `block()` arbitrarily inside an application's reactive event loop. In a synchronous unit/contract test, blocking with a timeout may work if design allows, yet **`StepVerifier`** expresses Reactor success, errors, and completion far more clearly.

### 7.3. Understanding Reactive Errors

With `retrieve()`, `WebClient` usually turns HTTP 4xx/5xx into an **`onError`** signal carrying `WebClientResponseException` unless a custom status handler is set. Tests must inspect **error signals** rather than trying to `try/catch` when calling the `Mono`-returning method.

~~~java
StepVerifier.create(client.getStock("SKU-MISSING"))
    .expectErrorMatches(error ->
        error instanceof
            org.springframework.web.reactive.function.client
                .WebClientResponseException.NotFound)
    .verify(Duration.ofSeconds(5));
~~~

This snippet is the **assertion for a dedicated 404 interaction**: the Pact mock server must be declared to return 404 for `SKU-MISSING`. If the production client translates 404 into `Mono.empty()` or a custom business exception, assert **the adapter's real behavior**, not library defaults copied blindly.

### 7.4. `Flux` and Multi-Element Streams

If an endpoint returns a JSON array and the adapter declares `Flux<StockView>`, test element count, types, and completion per consumer needs. If the adapter returns `Mono<List<StockView>>`, assert the list is deserialized as a single value. These two reactive shapes are not semantically interchangeable merely because both come from a JSON array.

In Pact contracts, distinguish:

- **`200` + `[]`:** success, empty JSON array.
- **`200` + JSON `null`:** body is JSON null.
- **`204 No Content`:** no response content.
- **`404`:** resource not found per contract.

`Mono.empty()` from a client can represent any of the above, yet the Pact interaction must express **the underlying HTTP status/body**, rather than working backward from `Mono` emitting nothing.

## 8. Testing Spring Cloud OpenFeign: Real Proxy Instead of Mock Interface

### 8.1. Declarative Feign Client with Annotations

Spring Cloud OpenFeign creates an HTTP proxy for an interface annotated with `@FeignClient`, using Spring MVC annotations to describe methods and URIs:

~~~java
import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestHeader;

@FeignClient(name = "inventory-service")
public interface InventoryFeignClient {

    @GetMapping("/api/stocks/{sku}")
    StockView getStock(
        @PathVariable("sku") String sku,
        @RequestHeader("Accept") String accept
    );
}
~~~

Consumer call:

~~~java
StockView stock =
    inventoryFeignClient.getStock("SKU-123", "application/json");
~~~

`inventory-service` is the client identifier in Spring Cloud. The actual URL can come from Spring Cloud OpenFeign config or service discovery depending on environment. Having `@FeignClient` on an interface creates no HTTP requests when tests merely invoke a Mockito mock of that interface.

### 8.2. Building a Feign Proxy Pointed Directly at the Pact Mock Server

A concise testing approach, avoiding fixed ports or booting an entire Spring context, uses **`Feign.builder()`** to build a **real proxy** for the interface:

~~~java
import feign.Feign;
import feign.jackson.JacksonDecoder;
import org.springframework.cloud.openfeign.support.SpringMvcContract;

static InventoryFeignClient feignClientFor(String baseUrl) {
    return Feign.builder()
        .contract(new SpringMvcContract())
        .decoder(new JacksonDecoder())
        .target(InventoryFeignClient.class, baseUrl);
}
~~~

Key components:

- **`Feign.builder()`:** creates an HTTP-executing proxy, not a Mockito mock.
- **`SpringMvcContract`:** interprets `@GetMapping`, `@PathVariable`, and `@RequestHeader` on the interface.
- **`JacksonDecoder`:** decodes JSON into `StockView`.
- **`target(..., baseUrl)`:** routes traffic to the Pact mock server URL supplied by the extension.

Declaring `feign-jackson` in dependencies above is solely for this illustrative decoder. In production, Spring Cloud OpenFeign may supply its own encoder/decoder/error decoder, HTTP transport, request interceptors, and custom settings. If the goal is to verify those exact settings, add a test using the **Spring-context-created Feign bean** with the test URL overridden at the right time.

### 8.3. JUnit 5 Pact Test for Feign

~~~java
import au.com.dius.pact.consumer.MockServer;
import au.com.dius.pact.consumer.junit5.PactConsumerTestExt;
import au.com.dius.pact.consumer.junit5.PactTestFor;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;

import static org.junit.jupiter.api.Assertions.*;

@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "inventory-service")
class FeignInventoryPactTest {

    // Place stockAvailablePact(...) from section 5 here.
    // And feignClientFor(...) from section 8.2.

    @Test
    @PactTestFor(pactMethod = "stockAvailablePact")
    void feignGuiDungRequestVaParseResponse(MockServer mockServer) {
        InventoryFeignClient client =
            feignClientFor(mockServer.getUrl());

        StockView stock = client.getStock(
            "SKU-123", "application/json");

        assertEquals("SKU-123", stock.sku());
        assertEquals(7, stock.available());
        assertFalse(stock.backorder());
    }
}
~~~

The test checks that interface annotations are translated by `SpringMvcContract` into GET/path/header and JSON is decoded by `JacksonDecoder`. This fits contract testing at the **Feign HTTP proxy** level.

**Explicitly stated limitation:** Because the proxy in the example is created via `Feign.builder()`, it **does not test all Spring Cloud OpenFeign auto-configuration** that production may use, such as load balancers, property-based URL config, request interceptors, OAuth, retryers, custom decoders, or circuit breakers. Those require a separate application-configuration test layer.

### 8.4. When You Need to Test the Real OpenFeign Bean in Spring

For projects with multiple interceptors or HTTP policies, spin up a Spring test context and steer the **Feign bean's URL** to the Pact mock server using official Spring Cloud OpenFeign configuration. Use properties from the namespace matching your Spring Cloud version.

Example configuration structure:

~~~yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          inventory-service:
            url: http://inventory-service:8080
~~~

In production, the URL comes from environment config; in tests, it must be **overridden with the Pact mock server URL**. Since Spring builds Feign beans during context initialization whereas the Pact mock server may only know its port when tests begin, coordinate lifecycles carefully: use a stable way to supply the test URL, start the server before the context reads properties, or use suitable test-specific configuration. **Never assume mutating a property after the Feign bean was created will update the bean's URL automatically.**

If using a fixed mock port to simplify wiring, prevent port collisions during parallel CI execution. If using a dynamic port, guarantee the property/base URL is updated **before the HTTP proxy is created**.

## 9. Comparing the Three Testing Approaches Side by Side

Using the same interaction from section 5:

| Step | RestClient | WebClient | OpenFeign |
| --- | --- | --- | --- |
| Point client to mock | `new RestInventoryClient(mockServer.getUrl())` | `new ReactiveInventoryClient(mockServer.getUrl())` | `Feign.builder().target(..., mockServer.getUrl())` |
| Execute request | Call `getStock(...)` | Subscribe to `Mono` from `getStock(...)` | Call `getStock(...)` on proxy |
| Parse JSON | `.body(StockView.class)` | `.bodyToMono(StockView.class)` | `JacksonDecoder` or configured decoder |
| Check success | `assertEquals` on `StockView` | `StepVerifier.assertNext` and `expectComplete` | `assertEquals` on `StockView` |
| Check default 404 | Assert exception from `retrieve()` | `StepVerifier.expectError...` | Assert `FeignException` or `ErrorDecoder` output |
| False-green risk | Mockito mock of adapter | `Mono` created without subscribing | Mockito mock of interface or test proxy differing from prod config |

**Strategy selection rule:** choose the lowest tier that still executes the **production HTTP client needing protection**. If the goal is strictly the adapter's contract, passing the mock URL directly suffices. If behavior depends on Spring wiring, bean interceptors, and custom decoders, add context/configuration-level tests.

None of the three replaces **provider verification**. Even when `RestClient`, `WebClient`, and Feign all send valid requests to the Pact mock server, the real `inventory-service` must still be verified separately against the generated pact file.

## 10. Separating HTTP 404/409/503 Errors into Dedicated Pact Interactions

A `200` success only verifies one branch. Checkout may also require:

- **`404 Not Found`:** SKU does not exist; show an appropriate message.
- **`409 Conflict`:** Cannot reserve stock due to business rules, e.g. insufficient quantity.
- **`503 Service Unavailable`:** Provider temporarily unavailable; must not silently turn into "SKU not found."

Example `404` interaction:

~~~java
@Pact(consumer = "checkout-service", provider = "inventory-service")
RequestResponsePact stockMissingPact(PactDslWithProvider builder) {
    return builder
        .given("SKU-MISSING không tồn tại")
        .uponReceiving("GET trả 404 khi không có SKU")
        .path("/api/stocks/SKU-MISSING")
        .method("GET")
        .headers(Map.of("Accept", "application/json"))
        .willRespondWith()
        .status(404)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("code", "STOCK_NOT_FOUND")
            .stringType("message", "Không tìm thấy SKU"))
        .toPact();
}
~~~

This contract checks **status `404`** and code **`STOCK_NOT_FOUND`**. Message wording can vary if the consumer only displays it; a string type matcher avoids pinning prose the consumer does not rely on. During provider verification, `inventory-service` must set up the `"SKU-MISSING không tồn tại"` state and return the right error schema.

### 10.1. `RestClient` with 404 Errors

If `RestInventoryClient` uses `retrieve()` with no custom status handler:

~~~java
@Test
@PactTestFor(pactMethod = "stockMissingPact")
void restClientNang404ThanhException(MockServer mockServer) {
    RestInventoryClient client =
        new RestInventoryClient(mockServer.getUrl());

    var error = assertThrows(
        org.springframework.web.client.HttpClientErrorException.NotFound.class,
        () -> client.getStock("SKU-MISSING"));

    assertEquals(404, error.getStatusCode().value());
}
~~~

This test illustrates default `retrieve()` behavior. An app may use `onStatus(...)` or `exchange(...)` to map error bodies into business exceptions, `Optional.empty()`, or result types. In that case, adapt assertions to the **designed adapter behavior**.

### 10.2. `WebClient` with 404 Errors

~~~java
@Test
@PactTestFor(pactMethod = "stockMissingPact")
void webClientPhatErrorKhi404(MockServer mockServer) {
    ReactiveInventoryClient client =
        new ReactiveInventoryClient(mockServer.getUrl());

    StepVerifier.create(client.getStock("SKU-MISSING"))
        .expectError(
            org.springframework.web.reactive.function.client
                .WebClientResponseException.NotFound.class)
        .verify(Duration.ofSeconds(5));
}
~~~

If the client deliberately uses `onStatus(...)`, `onErrorResume(...)`, or maps to a domain exception, tests must assert the designed error signal or fallback. Never turn all 5xx errors into `Mono.empty()`, as that masks outages as empty lists.

### 10.3. Feign with 404 Errors

~~~java
@Test
@PactTestFor(pactMethod = "stockMissingPact")
void feignBao404(MockServer mockServer) {
    InventoryFeignClient client =
        feignClientFor(mockServer.getUrl());

    var error = assertThrows(
        feign.FeignException.NotFound.class,
        () -> client.getStock(
            "SKU-MISSING", "application/json"));

    assertEquals(404, error.status());
}
~~~

This assertion fits the **default** Feign proxy in the example. Production Spring Cloud OpenFeign may register a custom `ErrorDecoder` or another mechanism, changing the exception type. To test how the app maps `code STOCK_NOT_FOUND` from the body into a domain exception, run that exact `ErrorDecoder` and assert the outcome; testing `FeignException.NotFound` alone does not prove business mapping works.

## 11. Defining Contracts Without Over-Constraining Them

An HTTP client may automatically add headers like `User-Agent`, `Content-Length`, connection metadata, or trace IDs. Only put headers, paths, queries, and body fields into Pacts that consumer and provider actually treat as part of the contract.

| Element | Matching Direction | Notes |
| --- | --- | --- |
| Method, URI path | Describe the exact endpoint the consumer calls | Changing GET to POST or renaming paths can be a breaking change. |
| Query string | Match parameters the provider must receive | Do not arbitrarily lock query parameter ordering if order has no meaning. |
| `Accept` | `application/json` when required by the API | Depends on whether the client sends it automatically or explicitly. |
| Request `Content-Type` | Meaningful only for requests with a body | GET requests usually do not need `Content-Type` without a body. |
| `Authorization` | Verify mechanism/header when part of contract | Never write production tokens into pact artifacts. |
| `Correlation-ID` | Type/format if sent by consumer | Do not pin random IDs to a fixed example. |
| `StockView.sku` | Exact value for `SKU-123` | In this interaction, consumer asks for that exact SKU. |
| `available` | Integer matcher | Do not pin stock count to 7 unnecessarily. |
| `backorder` | Boolean matcher | Do not assume `false` holds for every provider state. |

A subtle difference across `RestClient`, `WebClient`, and Feign can arise from **`Accept` header defaults**. When Pact reports a request header mismatch, inspect the actual request and determine which header is the valid commitment; never edit the pact just to hide an adapter sending the wrong format.

## 12. Request Bodies, Serialization, and POST Interactions

GET without a request body is the basic case. With **`POST /api/reservations`**, the contract must also verify client-side JSON serialization.

Example request:

~~~http
POST /api/reservations HTTP/1.1
Content-Type: application/json
Accept: application/json

{
  "sku": "SKU-123",
  "quantity": 2
}
~~~

Response:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "reservationId": "RSV-a814",
  "status": "CREATED"
}
~~~

In the Pact DSL, describe the request body using appropriate matchers; if the consumer must send `SKU-123` and quantity `2` in this interaction, those values can be fixed for the corresponding state. For dynamically generated `reservationId` in the response, use a type/regex matcher instead of forcing the provider to always return `RSV-a814`.

The three clients serialize request bodies differently:

~~~java
// RestClient
rest.post()
    .uri("/api/reservations")
    .contentType(MediaType.APPLICATION_JSON)
    .accept(MediaType.APPLICATION_JSON)
    .body(new CreateReservationRequest("SKU-123", 2))
    .retrieve()
    .body(ReservationView.class);
~~~

~~~java
// WebClient
web.post()
    .uri("/api/reservations")
    .contentType(MediaType.APPLICATION_JSON)
    .accept(MediaType.APPLICATION_JSON)
    .bodyValue(new CreateReservationRequest("SKU-123", 2))
    .retrieve()
    .bodyToMono(ReservationView.class);
~~~

~~~java
// Spring Cloud OpenFeign interface
@PostMapping("/api/reservations")
ReservationView create(
    @RequestBody CreateReservationRequest request);
~~~

`CreateReservationRequest` and `ReservationView` DTOs are omitted here to highlight differences in sending requests. In OpenFeign projects, the test proxy must configure a proper **`Encoder`** (such as `JacksonEncoder` or Spring Cloud's `SpringEncoder`) to serialize the body. Otherwise, errors may occur before requests even reach the mock server.

**Lesson from POST:** Pact tests can catch renamed JSON fields, `quantity` turning into a string, missing `Content-Type` headers, or decoders failing on `201` responses. None of these bugs appear if you only mock a Java interface returning DTOs.

## 13. Empty Responses: `200` with `[]` Differs from `204 No Content`

Within the same system:

~~~http
GET /api/stocks?warehouse=HCM-EMPTY
~~~

can return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

[]
~~~

Whereas:

~~~http
DELETE /api/reservations/RSV-123
~~~

can return:

~~~http
HTTP/1.1 204 No Content
~~~

The two cases have distinct semantics:

- **`200` + `[]`** is a valid JSON response representing an empty list.
- **`204`** is success **with no response content**.
- **`200` + `null`** is a JSON `null` literal.
- **`200` with no body** is also not equivalent to an empty JSON array.

Adapters should represent this distinction clearly. For instance, `RestClient` can use `toBodilessEntity()` for `204` endpoints. `WebClient` can use `toBodilessEntity()` returning `Mono<ResponseEntity<Void>>`. Feign can declare a `void` or `Response` method depending on consumer needs and status rules.

When writing a `204` Pact interaction, describe only the status and meaningful headers; **do not add `{}` or `null` as a body**. When writing a `200` + `[]` interaction, describe an **empty array** at the root or field per the schema rather than substituting `204` out of convenience.

## 14. Injecting the Pact Mock URL into the Application Properly

### 14.1. Constructor/Factory Injection

The most testable design is an adapter accepting `baseUrl` or an HTTP client builder:

~~~java
public RestInventoryClient(String baseUrl) { ... }
public ReactiveInventoryClient(String baseUrl) { ... }
~~~

With Feign, create a test proxy via `Feign.builder()` and `target(interface, mockServer.getUrl())`. These examples avoid hardcoding ports.

### 14.2. Spring Boot Bean Configuration

If production creates `RestClient`/`WebClient` beans via Spring configuration, externalize the URL as an application property:

~~~yaml
clients:
  inventory:
    base-url: http://inventory-service:8080
~~~

In Pact tests, the adapter must be built with the mock `baseUrl`. For tests that do not need a full Spring context, pass the URL directly as shown. With `@SpringBootTest` or test slices where the adapter is a bean, override the property or factory in a way compatible with **server and context lifecycles**.

Never write:

~~~java
new RestInventoryClient("https://inventory.prod.example.test");
~~~

inside a consumer Pact test. That address lies outside test scope, risks hitting production, and makes tests depend on real networks and secrets.

### 14.3. Avoiding Port Collisions

Pact mock servers can use random ports, which is usually best when tests run in parallel. If a fixed port is required to wire a Feign bean in a Spring context, guard against port collisions and avoid reusing cached contexts holding URLs from another test.

**Never change the URL after requests have already started**, and never assume mutating a runtime property always updates previously initialized client beans.

## 15. Testing Authentication, Interceptors, and Headers

In real systems, adapters may attach bearer tokens, correlation IDs, tenant IDs, or headers injected automatically by interceptors.

| Client | Common Configuration Mechanism | What to Protect in the Contract |
| --- | --- | --- |
| RestClient | `RestClient.Builder` with request interceptors/default headers | Requests must carry headers required by the provider. |
| WebClient | `WebClient.Builder` with filters/default headers | Headers must actually apply when `Mono` is subscribed. |
| OpenFeign | `RequestInterceptor`, `Encoder`/`Decoder`, `ErrorDecoder` | Real proxy must carry headers and handle status/body properly. |

If a test builds a brand-new `RestClient`/`WebClient`/Feign skipping production interceptors, it **does not prove interceptors work**. When headers are vital to integration, test bean configuration or extract a factory shared between production and tests.

In pact artifacts, use only dummy tokens like `Bearer test-token` or appropriate matchers for dynamic tokens. **Never publish real tokens, API keys, or real customer data** to Pact Broker. If provider verification requires authentication, supply test credentials via CI config or dedicated test token mechanisms, keeping them separate from contract example data.

## 16. Retries, Timeouts, and Single-Interaction Expectations

An adapter might automatically retry on `503` or timeouts. This introduces a boundary to understand:

- An HTTP Pact interaction describes one expected request/response pair.
- **Retries** can make the client emit **multiple requests** to the mock server.
- If the mock server expects only one interaction, tests may report extra, missing, or mismatched interactions depending on library behavior and matching modes.
- A passing Pact consumer test does not prove production retry/backoff/circuit-breaker policies work.

For tests focused on the contract of a single call, configure retries deliberately so they do not skew request counts. For resilience tests, use tools that express failure/success sequences, delays, connection resets, or timeouts. **WireMock** is often well-suited for simulating timing and transport faults; those tests complement rather than replace Pact provider verification.

Never confuse:

~~~text
HTTP 503 returned by provider
~~~

with:

~~~text
Connection refused, DNS failure, timeout with no HTTP response
~~~

The two error classes produce different exceptions in `RestClient`, `WebClient`, and Feign. Tests must classify them according to adapter behavior and business policies.

## 17. Testing Codecs and JSON Configuration

`StockView` uses `int` and `boolean`. JSON:

~~~json
{"sku":"SKU-123","available":7,"backorder":false}
~~~

differs from JSON:

~~~json
{"sku":"SKU-123","available":"7","backorder":"false"}
~~~

If a Jackson `ObjectMapper` in tests accidentally coerces strings to numbers, the client may parse non-conforming responses without failing. **Pact matching rules** on the provider must protect integer/boolean types, while consumer tests should use the app's real codecs to confirm how DTOs decode sample responses.

Watch out for:

- JSON field naming rules (`camelCase`, `snake_case`).
- Enums with new or unsupported values.
- `OffsetDateTime` and Jackson's Java Time module.
- Unknown-properties ignore settings.
- Nullable/`Optional` fields and omitted response fields.
- A Feign `Decoder` differing from the `ObjectMapper` used by other REST adapters in the app.

A Pact with valid types does not guarantee the production decoder matches test configuration. For adapters with custom codecs, pull that configuration into tests rather than swapping in a default `JacksonDecoder` and assuming everything is protected.

## 18. How Are Pact Artifacts Generated and Used?

When consumer tests pass, Pact JVM writes or merges interactions per consumer–provider pair into a pact file, such as:

~~~text
checkout-service-inventory-service.json
~~~

Output directories may be `target/pacts`, `build/pacts`, or a path set via `pact.rootDir`, depending on build tool and Pact JVM version. Never treat the presence of a stale JSON file as proof that the current commit's tests ran.

A pact file contains information like:

~~~json
{
  "consumer": {"name": "checkout-service"},
  "provider": {"name": "inventory-service"},
  "interactions": [
    {
      "description": "GET tồn kho của SKU-123",
      "providerStates": [
        {"name": "SKU-123 tồn tại trong kho"}
      ],
      "request": {
        "method": "GET",
        "path": "/api/stocks/SKU-123"
      },
      "response": {
        "status": 200,
        "body": {
          "sku": "SKU-123",
          "available": 7,
          "backorder": false
        }
      }
    }
  ]
}
~~~

This JSON is **simplified to illustrate structure**, not a complete or spec-exact pact artifact for every Pact Specification. Real files also contain headers, matching rules, and metadata; read rules to see which values are pinned and which are examples.

**Pact files do not state "generated by RestClient" or "generated by Feign" as a contract requirement.** They describe HTTP interactions between a consumer/provider pair. If a consumer migrates from `RestClient` to `WebClient` while preserving compatible HTTP behavior, the pact remains semantically unchanged. Still, client adapter tests must run to prove the new implementation emits requests and reads responses properly.

## 19. From Consumer Tests to Pact Broker and Provider Verification

~~~mermaid
flowchart TD
    A["RestClient / WebClient / OpenFeign Pact test"] --> B["Generate pact file with interactions + matchers"]
    B --> C["CI publishes pact + checkout version/branch"]
    C --> D["Pact Broker"]
    D --> E["Inventory CI selects relevant pacts"]
    E --> F["Set up provider states in Spring Boot test"]
    F --> G["Pact verifier calls real inventory-service"]
    G --> H["Match response and publish verification result"]
    H --> I["can-i-deploy per version/environment combination"]
~~~

Steps to distinguish:

1. **Consumer CI:** runs Pact tests with real adapters, confirms all tests pass, and publishes files under a **consumer version** traceable to commit/build.
2. **Provider CI:** pulls relevant pacts from the Broker, sets up **provider states**, calls the **real `inventory-service`**, and matches status, headers, and bodies against matching rules.
3. **Publish verification:** results are attached to the exact **provider version** tested.
4. **`can-i-deploy`:** checks compatibility data between versions slated for deployment and related versions in the target environment.

**Passing consumer tests alone do not prove provider compatibility.** The Pact mock server only returns consumer-defined responses; the real provider must be verified. Conversely, green provider verification against an older pact does not prove a new consumer commit or untested adapter is compatible.

## 20. How Do Spring Cloud Contract and WireMock Relate?

This module covers both Pact and Spring Cloud Contract (SCC). They are not identical:

| Item | Pact | Spring Cloud Contract and WireMock |
| --- | --- | --- |
| Contract definition | Consumer defines interactions via Pact DSL and runs HTTP client. | Contract DSL usually managed in provider or shared repository. |
| Mock for consumer | Pact mock server. | Stubs generated from SCC, often served by WireMock/Stub Runner. |
| Artifact | Pact file with interactions, provider states, and matching rules. | Contract/test/stub artifacts per build. |
| Provider testing | Pact provider verifier reads pact and calls real service. | Generated provider tests from SCC. |
| Versioning/result publishing | Pact Broker manages pacts/versions/verifications. | Versioned stub/contract artifacts and team pipelines. |

A `RestClient`/`WebClient`/Feign adapter can also be tested with **WireMock** to simulate an HTTP server. However, handwritten WireMock mappings **do not generate pact files**. If a team chooses Pact, ensure client tests connect properly to the **Pact mock server** and provider verification executes downstream.

Do not pair the Pact mock server with WireMock merely to run the same simple interaction. Use WireMock separately to simulate external dependencies, network faults, or timing behavior outside Pact's scope.

## 21. Pitfalls Leading to False-Green Tests

| Symptom | Cause | Resolution |
| --- | --- | --- |
| JUnit `RestClient` test passes yet Pact mock receives no request | Client mocked with Mockito or test asserts synthetic DTO | Call real adapter via `mockServer.getUrl()`. |
| `WebClient` test only asserts `Mono` non-null | Not subscribed; HTTP never ran | Use `StepVerifier` and verify completion/error. |
| Feign test only invokes Mockito mock of interface | HTTP proxy and MVC annotations never tested | Build a real Feign proxy or use Spring-configured bean. |
| Feign sends wrong headers | `SpringMvcContract`/`RequestInterceptor` misconfigured or skipped | Compare headers in pact against client config. |
| `404` in Pact yet test expects `StockView` | Error status handling missing | Assert exception/result type per adapter design. |
| `204` triggers JSON parse error | Client tries to deserialize nonexistent body | Check status; use bodiless response type. |
| Pact mock receives request at wrong URL | Base URL still points to production or gateway | Pass `mockServer.getUrl()` into the actual adapter called. |
| Passes alone, fails in parallel suite | Fixed mock port or shared URL used | Use dynamic ports and independent state/config. |
| Test passes yet error interactions missing | Wrote pacts only for `200` | Add interactions for errors the consumer actually handles. |
| Pact file missing | Written to a different output dir or build skipped tests | Check test results and artifact config for your Pact JVM version. |
| File published yet provider still fails | Current provider version not verified | Run provider CI, publish verification result, check `can-i-deploy`. |
| Feign adapter test passes yet production differs | Test uses different decoders/interceptors from production | Add Spring-context integration test of the actual Feign bean. |

When Pact reports a request mismatch, inspect **method, URL path, query, headers, and body** actually sent by the client first. Never change a pact into a wildcard matcher just to pass a test if the consumer still depends on a specific HTTP requirement.

## 22. Testing Strategy for Projects with Multiple HTTP Adapters

A system might migrate gradually from `RestClient` to `WebClient`, or from Feign to `RestClient`. To minimize test duplication:

1. **Define clear API expectations** from consumer needs: method, path, headers, JSON schema, status/errors.
2. **Extract an adapter interface** at the application layer, e.g. `StockGateway`, so checkout logic does not depend on HTTP client library choice.
3. **Contract-test the active adapter** against the Pact mock server.
4. **Test checkout logic** with a fake/in-memory gateway when unit-testing business decisions; avoid running Pact in every unit test.
5. **Add configuration/wiring tests** if the adapter relies on interceptors, credentials, retries, or Spring-specific decoders.
6. **Publish pacts only from valid test runs**; avoid merging stale artifacts during adapter swaps.

For a project with both `RestClient` and Feign calling `inventory-service`, you may run one test per deployed adapter. If both define identical interactions and write to the same consumer/provider file, control **interaction merging/deduplication** per Pact JVM version, especially under parallel CI execution. Do not invent distinct pacticipant names merely because an HTTP library changed while the consumer business service remains the same application.

### Protecting Adapter Migrations

When migrating from `RestClient` to `WebClient`, keep the HTTP Pact interaction unchanged and swap how the test invokes the adapter:

~~~text
Before:
  assertEquals(..., restClient.getStock(...))

After:
  StepVerifier.create(webClient.getStock(...))
      .assertNext(...)
      .verifyComplete()
~~~

If the pact still passes and provider verification remains green, you have evidence the observable HTTP contract is intact. Non-functional/integration tests remain necessary for reactive scheduling, thread safety, retries, and timeouts.

## 23. Case-Study Exercise: One API, Three Clients

`checkout-service` needs to create a reservation:

~~~http
POST /api/reservations HTTP/1.1
Content-Type: application/json
Accept: application/json

{
  "sku": "SKU-123",
  "quantity": 2
}
~~~

Provider returns:

~~~http
HTTP/1.1 201 Created
Location: /api/reservations/RSV-701
Content-Type: application/json

{
  "reservationId": "RSV-701",
  "sku": "SKU-123",
  "status": "CREATED"
}
~~~

An error case:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/json

{
  "code": "OUT_OF_STOCK",
  "message": "Không đủ tồn kho"
}
~~~

### Requirement A — Define the Pact

Build two interactions:

- **`201`:** state `"SKU-123 đủ hàng để giữ 2 đơn vị"`, POST request with valid `sku`/`quantity` body; `201` response with `status` `CREATED` and `reservationId` matching an appropriate format.
- **`409`:** state `"SKU-123 không đủ hàng"`, same request under appropriate conditions; `409` response with code `OUT_OF_STOCK`.

Decide explicitly which matchers use exact equality vs. type/regex. Since `reservationId` is generated dynamically on POST, do not pin it to `RSV-701` if the consumer only needs a valid ID.

### Requirement B — Test `RestClient`

Write a `RestClient` adapter accepting base URL, sending POST with `Content-Type: application/json`, and parsing `201` into `ReservationView`. For `409`, assertions must prove the client maps the error into the expected application behavior (e.g., a domain exception).

### Requirement C — Test `WebClient`

Write an adapter returning `Mono<ReservationView>`. In JUnit, use `StepVerifier`:

~~~java
StepVerifier.create(client.createReservation("SKU-123", 2))
    .assertNext(reservation ->
        assertEquals("CREATED", reservation.status()))
    .verifyComplete();
~~~

Without subscribing, no POST may be sent. For `409`, assert the **designed error signal or fallback**, not merely the `Mono` object.

### Requirement D — Test OpenFeign

Write an `@FeignClient` interface with `@PostMapping` and `@RequestBody`, using a real proxy and JSON encoder. Assert the Pact mock server receives the request and the decoder maps `201` into `ReservationView`. For `409`, verify `ErrorDecoder` or `FeignException` per application config.

### Requirement E — Evaluate Evidence Scope

| Observation | What It Proves |
| --- | --- |
| `RestClient` Pact test green | `RestClient` adapter sends request/reads sample response per interaction. |
| `WebClient` Pact test green via `StepVerifier` | Reactive adapter emitted HTTP on subscribe and handled sample response. |
| Feign Pact test green with `Feign.builder()` | HTTP interface/proxy and test decoder satisfied; not all prod Spring auto-config verified yet. |
| Pact file generated | Consumer contract artifact exists for tested interactions. |
| Provider verification green | Tested provider version satisfies verified interactions/matchers. |
| `can-i-deploy` shows enough evidence for target versions | Broker data supports compatibility of the planned version combination. |

## 24. Checklist for Completing Consumer Contract Tests for Spring HTTP Clients

- [ ] Selected the exact adapter `checkout-service` actually uses.
- [ ] Pact interactions specify method, path, headers, body, and responses clearly.
- [ ] Real client receives the Pact mock server base URL, never calling external environments.
- [ ] `RestClient` is not mocked when the goal is verifying HTTP requests/responses.
- [ ] `WebClient` `Mono`/`Flux` publishers are subscribed to with completion/error assertions.
- [ ] Feign tests invoke a real proxy using the right `Contract` and encoder/decoder to protect.
- [ ] Supplementary Spring context tests exist if Spring auto-config/interceptors must be verified.
- [ ] DTOs, Jackson codecs, JSON types, and enum mappings match production.
- [ ] Interactions exist for error paths the consumer actually handles, not just `200`.
- [ ] `404`, `409`, and `503` are classified properly without masking system failures as "no data."
- [ ] `200` with `[]` and `204 No Content` are not treated as equivalent.
- [ ] Auth/trace headers are verified when part of the contract; no real secrets are included.
- [ ] Retries/timeouts are tested at an appropriate layer, avoiding unexpected requests in Pact tests.
- [ ] Tests use deterministic sample data, never hit production, and are order-independent.
- [ ] Pact artifacts come from current test runs and are not overwritten by parallel jobs.
- [ ] Pact Broker receives artifacts tagged with consumer version, and provider verification records results under provider version.
- [ ] Deployment decisions rely on relevant versions and environments, not just a single passing mock test.

## 25. Summary

**Pact tests the HTTP contract, not the reputation of an HTTP client library.** The same API can be called via `RestClient`, `WebClient`, or `OpenFeign`; the contract comprises method, path, headers, body, status, and matchers. Tests must invoke the **real client**, never a Mockito mock.

Three principles to remember:

1. **`RestClient`** returns results synchronously: inject mock base URL, call real methods, and assert DTOs/exceptions.
2. **`WebClient`** uses reactive publishers: you must subscribe (typically via `StepVerifier`) so HTTP actually runs and check `onNext`/`onError`/`onComplete`.
3. **`OpenFeign`** requires a real proxy: `Feign.builder()` tests protect interface/HTTP contracts, yet do not automatically prove all production Spring Cloud OpenFeign config if custom interceptors/decoders were omitted.

Finally, passing Pact consumer tests only confirms **consumer behavior against the Pact mock server**. To catch integration-breaking changes prior to deployment, push the pact file through Pact Broker, run provider verification against the real `inventory-service`, tag results with exact versions, and enforce compatibility checks in CI/CD.
