# Receiving MockServer and Configuring Dynamic URLs for the Real Client

When writing a **Pact consumer test** for a Java/Spring application, what matters is not just generating a Pact file. The test must execute the **consumer's real HTTP client code**, send requests to the **Pact MockServer**, and check how the consumer handles responses. If the client still calls a production URL or another server, the test may look “green” without verifying the right interaction. If the test replaces the client itself with a Mockito mock, it likewise does not prove HTTP method, path, query, or headers are constructed properly.

This lesson belongs to the **Pact consumer** chapter in the Java/Spring contract testing module using Pact, Pact Broker, and Spring Cloud Contract. The focus is on receiving the `MockServer` object in JUnit 5, obtaining the dynamic address via `getUrl()`, injecting that address into the **real client** through constructor or application configuration, and organizing tests without relying on a fixed port. At the end are common pitfalls, coordination with provider verification, and the CI/CD workflow.

## 1. Execution Model: Real Client, Mocked Provider

Suppose application `checkout-web` calls `order-service` to read an order's status:

```http
GET /orders/ORD-42 HTTP/1.1
Accept: application/json
```

Response the consumer needs to understand:

```json
{
  "id": "ORD-42",
  "status": "PAID",
  "totalAmount": 125000
}
```

In a **consumer contract test**, the execution diagram is:

```mermaid
sequenceDiagram
    participant J as JUnit 5 + Pact extension
    participant C as Real OrderClient
    participant M as Pact MockServer
    J->>M: Initialize from declared interaction
    M-->>J: MockServer and dynamic URL
    J->>C: Create client with mockServer.getUrl()
    C->>M: GET /orders/ORD-42
    M-->>C: 200 + sample JSON
    C-->>J: Decoded OrderView
    J->>J: Assert client behavior
    J->>M: End test, Pact verifies request
```

Key takeaways:

- `OrderClient` is **real production code** used to build requests and decode responses.
- `MockServer` is an HTTP server spun up by Pact for the test interaction; it is **not the real provider**.
- `MockServer.getUrl()` returns the actual listening base URL, including the scheme, host, and port chosen by Pact.
- Pact compares the client's request against the declared interaction; the test uses JUnit assertions to verify the value returned by the client.
- Next, **provider verification** is a separate step that uses the generated Pact to test the real `order-service` application.

A well-designed consumer test proves both sides: the client code sends the right request, and the client code handles the described sample response.

## 2. Why Must the URL Be Assigned Dynamically?

The Pact mock server port is usually chosen **randomly from available ports**, enabling parallel test execution and avoiding collisions with applications already using `8080`. Do not assume the mock server will always listen at `http://localhost:8080` or `http://localhost:1234`.

Comparison:

| Configuration approach | Outcome |
|---|---|
| `new OrderClient("http://localhost:8080")` | May call a local app by mistake or fail if port is unused |
| `new OrderClient(System.getenv("ORDER_SERVICE_URL"))` | Easily calls the real provider in CI if not overridden |
| `new OrderClient(mockServer.getUrl())` | Calls the exact Pact mock server for the interaction under test |
| `new OrderClient("http://localhost:" + mockServer.getPort())` | Can work in simple setups, but unnecessarily infers host/scheme |
| Setting a fixed mock port and starting manually | Collides easily under concurrent runs, hard to manage lifecycle |

**Prefer `mockServer.getUrl()` over manually concatenating host and port.** This method returns the URL the mock server actually uses; the test does not need to care which port was allocated.

An example URL is `http://localhost:51427`. The number `51427` is **illustrative only**, never to be copied as a constant. The next run may receive a different port.

## 3. Preparing Dependencies and the JUnit 5 Extension

Examples use Pact JVM for consumer testing with JUnit 5:

- Maven: artifact `au.com.dius.pact.consumer:junit5` in `test` scope.
- Gradle: same artifact under `testImplementation`.
- JUnit Jupiter and the test runner must execute on **JUnit Platform**.
- To use `RestClient`, the application needs a Spring Framework Web version supporting `RestClient` (Spring Framework 6.1 or later; commonly found in Spring Boot 3.2 or later).

Maven example (excerpt from `pom.xml`, using a project-managed version):

```xml
<dependency>
    <groupId>au.com.dius.pact.consumer</groupId>
    <artifactId>junit5</artifactId>
    <version>REPLACE_WITH_COMPATIBLE_PACT_VERSION</version>
    <scope>test</scope>
</dependency>
```

Gradle Kotlin DSL example:

```kotlin
dependencies {
    testImplementation(
        "au.com.dius.pact.consumer:junit5:REPLACE_WITH_COMPATIBLE_PACT_VERSION"
    )
}

tasks.test {
    useJUnitPlatform()
}
```

The value `REPLACE_WITH_COMPATIBLE_PACT_VERSION` is a placeholder, **not a real downloadable version**. The specific version must be compatible with your project's Java, JUnit, and Spring versions. If the project already uses the Spring Boot test starter and BOM, avoid declaring JUnit versions conflicting with that dependency management mechanism.

## 4. Designing the Production HTTP Client to Swap Base URL

The most testable design makes the provider's URL a **configurable dependency**. The client does not decide on its own to use the production URL; the site instantiating the client decides the target address.

Java example using Spring's `RestClient`:

```java
package example.checkout;

import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class OrderClient {

    private final RestClient http;

    public OrderClient(RestClient.Builder builder, String baseUrl) {
        this.http = builder
            .baseUrl(baseUrl)
            .build();
    }

    public OrderView findOrder(String orderId) {
        return http.get()
            .uri("/orders/{id}", orderId)
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .body(OrderView.class);
    }

    public record OrderView(
        String id,
        String status,
        long totalAmount
    ) {}
}
```

This is the **client code under test**, not a fake HTTP client. It performs all meaningful operations:

1. Substitutes the `{id}` variable in the URI with the order ID.
2. Sends a `GET` request.
3. Sets the `Accept: application/json` header.
4. Receives the response and decodes JSON into `OrderView`.
5. Returns the object to the consumer's business layer.

With this example, the contract test uses the exact `OrderClient` class and swaps only **`baseUrl`**. Do not replace `OrderClient` with a Mockito mock, as doing so bypasses the very HTTP logic requiring verification.

### Separating production configuration from client logic

In a Spring Boot application, the bean can be created from a property:

```java
@Configuration
class OrderClientConfiguration {

    @Bean
    OrderClient orderClient(
        RestClient.Builder builder,
        Environment environment
    ) {
        String baseUrl = environment.getRequiredProperty(
            "clients.order.base-url"
        );

        return new OrderClient(builder, baseUrl);
    }
}
```

Application configuration may contain:

```yaml
clients:
  order:
    base-url: https://orders.internal.example
```

This address is for application environments; **the consumer Pact test must never silently use it**. In tests, we instantiate `OrderClient` with the URL returned by `MockServer`.

This design applies similarly to `WebClient`, Java `HttpClient`, Feign, or other HTTP clients: **separate “how to call the API” from “where to call it”**.

## 5. Declaring the Pact Interaction with JUnit 5

Now define the requirements the consumer depends on. The Pact DSL creates the mock response while specifying the requests the mock server accepts.

Full example of the Pact test using the same `OrderClient` above:

```java
package example.checkout;

import au.com.dius.pact.consumer.MockServer;
import au.com.dius.pact.consumer.dsl.PactDslJsonBody;
import au.com.dius.pact.consumer.dsl.PactDslWithProvider;
import au.com.dius.pact.consumer.junit5.PactConsumerTestExt;
import au.com.dius.pact.consumer.junit5.PactTestFor;
import au.com.dius.pact.core.model.RequestResponsePact;
import au.com.dius.pact.core.model.annotations.Pact;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.web.client.RestClient;

import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;

@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "order-service")
class OrderClientPactTest {

    @Pact(consumer = "checkout-web", provider = "order-service")
    RequestResponsePact paidOrder(PactDslWithProvider builder) {
        PactDslJsonBody responseBody = new PactDslJsonBody()
            .stringValue("id", "ORD-42")
            .stringValue("status", "PAID")
            .integerType("totalAmount", 125000L);

        return builder
            .given("order ORD-42 is paid")
            .uponReceiving("checkout fetches a paid order")
            .path("/orders/ORD-42")
            .method("GET")
            .headers(Map.of("Accept", "application/json"))
            .willRespondWith()
            .status(200)
            .headers(Map.of("Content-Type", "application/json"))
            .body(responseBody)
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "paidOrder")
    void callsProviderApiThroughRealClient(MockServer mockServer) {
        String dynamicBaseUrl = mockServer.getUrl();

        OrderClient client = new OrderClient(
            RestClient.builder(),
            dynamicBaseUrl
        );

        OrderClient.OrderView order = client.findOrder("ORD-42");

        assertEquals("ORD-42", order.id());
        assertEquals("PAID", order.status());
        assertEquals(125000L, order.totalAmount());
    }
}
```

### Reading the annotations accurately

| Component | Meaning |
|---|---|
| `@ExtendWith(PactConsumerTestExt.class)` | Activates Pact's extension for JUnit 5 |
| `@Pact(consumer = ..., provider = ...)` | Defines an interaction between two pacticipants |
| `@PactTestFor(providerName = ...)` | Specifies the provider applicable to the tests |
| `@PactTestFor(pactMethod = "paidOrder")` | Selects the interaction factory method for the `@Test` method |
| Parameter `MockServer mockServer` | Provided to the test method by the Pact extension |
| `mockServer.getUrl()` | Returns the active base URL of the Pact mock server |
| `new OrderClient(..., dynamicBaseUrl)` | Keeps the real client, changing only the provider address |

The `pactMethod` name must match the `@Pact` method name. Provider names in `@Pact` and `@PactTestFor` must be consistent. The `given(...)` section describes the provider state used for provider verification; when consumer tests run against the mock provider, Pact **does not call the provider's real database** to set up state.

### Critical ordering during execution

When JUnit executes the test:

1. The Pact extension finds and builds the `paidOrder` interaction.
2. The extension starts the mock HTTP server and injects `MockServer` into the test method.
3. The test calls `getUrl()` **after** the mock server has been created.
4. The test instantiates the real `OrderClient` using that URL.
5. `findOrder` sends `GET /orders/ORD-42` to the mock server.
6. The mock server returns the sample JSON when the request matches.
7. The consumer test asserts values decoded by the client; the extension verifies the interaction per Pact's mechanism.

If the URL is not injected before the HTTP client is constructed, the client may retain an old address. Many HTTP clients capture the base URL when the builder constructs the instance, so **changing a property after the client is already created does not automatically update that instance**.

## 6. Why Must We Keep the Real Client Code in Tests?

Consider an improper test:

```java
@Test
void notAConsumerContractTest() {
    OrderClient fakeClient = Mockito.mock(OrderClient.class);

    Mockito.when(fakeClient.findOrder("ORD-42"))
        .thenReturn(new OrderClient.OrderView(
            "ORD-42", "PAID", 125000L
        ));

    assertEquals("PAID", fakeClient.findOrder("ORD-42").status());
}
```

This test only proves Mockito returns the stubbed value; **no HTTP request is ever sent**. It cannot know whether the client calls the wrong method, omits headers, or builds the wrong URL.

In a proper consumer contract test, what must execute is the production code responsible for building the HTTP request and handling the HTTP response. You may mock dependencies **outside the scope** of the interaction under test (such as a clock or token source) as long as doing so does not hide the HTTP behavior being checked, but **never mock the HTTP adapter itself** that needs verification.

### Two complementary layers of assertion

**Pact mock server** checks whether the HTTP interaction sent by the client conforms to the contract. For example, if the client switches to `POST` or calls `/order/ORD-42`, the mock server can report a request mismatch.

**JUnit assertions** check how the client processes the sample response. If the DTO mistakenly maps `totalAmount` to another field and the result is 0, the `125000L` assertion catches it.

Both layers are necessary. Checking only status while skipping data-mapping assertions can let consumer bugs slip through; asserting a manually constructed DTO without actually calling the mock server skips the HTTP interface.

## 7. Using the MockServer URL Correctly

`mockServer.getUrl()` typically returns a root address such as:

```text
http://localhost:51427
```

A client initialized with this base URL that calls `/orders/ORD-42` will send requests to the mock server. Do not pass the full endpoint URL into the constructor if the client appends the path itself:

```java
// Correct: root URL supplied by MockServer.
new OrderClient(RestClient.builder(), mockServer.getUrl());

// Error-prone: client then appends "/orders/{id}".
new OrderClient(
    RestClient.builder(),
    mockServer.getUrl() + "/orders/ORD-42"
);
```

Points to watch out for:

- **Scheme:** `getUrl()` already includes `http://` or the scheme supported by the mock server; do not prepend another prefix.
- **Host and port:** do not assume a port; unless there is a special reason, do not reconstruct the URL from `getPort()`.
- **Base path:** if the application calls `/api/orders/{id}`, the contract must describe that exact path. Tests should not arbitrarily add or strip prefixes.
- **Trailing slash:** how base URLs and relative URIs are joined varies across clients. Use the library's URI template API to avoid `//` or dropped path segments.
- **Query:** `?page=0`, `?sort=createdAt,desc`, and URL encoding are parts of the request to observe, not just the body.
- **Headers:** `Accept`, `Content-Type`, and authentication headers when relevant to the API also belong to the contract.

If the contract contains `GET /orders/ORD-42` while client code calls `GET /orders/ORD-42/`, those are two distinct paths that servers/routers may handle differently. Pact must reflect what the consumer and provider actually agreed upon.

## 8. When the Client Is a Spring Bean, How Should the Dynamic URL Be Configured?

In production applications, `OrderClient` is often created by the Spring container and receives its base URL from a configuration property. In consumer tests, there are two main strategies:

**Strategy A — Instantiate the real client directly with the dynamic URL (preferred for focused contract tests):**

```java
@Test
@PactTestFor(pactMethod = "paidOrder")
void pactWithRealHttpAdapter(MockServer mockServer) {
    OrderClient client = new OrderClient(
        RestClient.builder(),
        mockServer.getUrl()
    );

    OrderClient.OrderView result = client.findOrder("ORD-42");
    assertEquals("PAID", result.status());
}
```

This strategy isolates the consumer/provider interaction without booting the entire Spring application context. It still uses the **real production class** and real HTTP client, making the contract test valuable. If the client relies on interceptors, serialization configuration, or authentication filters added by Spring Boot, make sure the test setup does not inadvertently strip away components that actually shape the request.

**Strategy B — Use a Spring test context, but construct the HTTP adapter with the MockServer URL inside the test:**

```java
@SpringBootTest
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "order-service")
class OrderClientSpringPactTest {

    @Autowired
    RestClient.Builder restClientBuilder;

    @Test
    @PactTestFor(pactMethod = "paidOrder")
    void readsPaidOrder(MockServer mockServer) {
        OrderClient client = new OrderClient(
            restClientBuilder,
            mockServer.getUrl()
        );

        OrderClient.OrderView result = client.findOrder("ORD-42");
        assertEquals("PAID", result.status());
    }
}
```

Snippet B only illustrates **how to obtain a Spring-configured builder**. To run standalone, this class still needs the `@Pact` interaction named `paidOrder` (or another properly resolved declaration method), dependencies, and an appropriate application context. Do not treat it as a complete test without those pieces.

If `RestClient.Builder` is shared or pre-configured, check whether changing `baseUrl` affects other tests. Depending on the application, create a separate builder or clone the required configuration before changing the base URL.

### Pitfall: `@DynamicPropertySource` does not automatically see an injected MockServer

`@DynamicPropertySource` is great for registering properties from a server started **before the Spring context creates beans** (such as a class-lifecycle test container). However, `MockServer` is injected by the Pact JUnit 5 extension into the **test method parameter** at a later stage. Therefore, the following **does not magically solve the problem**:

```java
// Wrong lifecycle if expecting to receive MockServer via test method:
@DynamicPropertySource
static void register(DynamicPropertyRegistry registry) {
    // There is no test-method MockServer parameter here yet.
    // There is no getUrl() available to pass into the property.
}
```

Nor will a Spring bean already instantiated with the production URL automatically switch its URL when a test method starts. If you strictly need to **use the Spring-managed bean itself**, choose a clearly designed lifecycle strategy: construct the client via a factory receiving the URL at test time, use a mutable supplier/configuration object isolated per test, or organize the test context so the server starts before beans are created. Avoid static mutable URLs shared across parallel tests.

**For introductory Pact consumer lessons, passing `mockServer.getUrl()` directly into the real adapter's constructor is the lowest-risk approach.**

## 9. Configuring WebClient with a Dynamic URL

If the Spring application uses `WebClient` (Spring WebFlux), the principle does not change. The real client must accept the base URL from outside.

```java
public final class ReactiveOrderClient {
    private final WebClient webClient;

    public ReactiveOrderClient(WebClient.Builder builder, String baseUrl) {
        this.webClient = builder
            .baseUrl(baseUrl)
            .build();
    }

    public Mono<OrderView> findOrder(String id) {
        return webClient.get()
            .uri("/orders/{id}", id)
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .bodyToMono(OrderView.class);
    }

    public record OrderView(
        String id, String status, long totalAmount
    ) {}
}
```

In a consumer test using MockServer:

```java
@Test
@PactTestFor(pactMethod = "paidOrder")
void reactiveClientCallsMockServer(MockServer mockServer) {
    ReactiveOrderClient client = new ReactiveOrderClient(
        WebClient.builder(),
        mockServer.getUrl()
    );

    ReactiveOrderClient.OrderView result = client
        .findOrder("ORD-42")
        .block(Duration.ofSeconds(3));

    assertNotNull(result);
    assertEquals("PAID", result.status());
}
```

This is an additional illustration of supplying the URL; running the test requires a matching Pact interaction, imports, and Spring WebFlux dependencies. `block(...)` should only be used at the test layer or where blocking a thread is allowed; in reactive application flows, prefer continuing with `Mono`/`Flux`.

Another option in reactive tests is using `StepVerifier` to assert values and stream completion. Whichever you choose, **the defining point of the contract test remains that WebClient sends HTTP to `mockServer.getUrl()`**.

## 10. With Plain Java HttpClient, the Rule Is Unchanged

Spring is not required to follow this principle. A client using `java.net.http.HttpClient` can also accept a base URI in its constructor:

```java
public final class PlainOrderHttpClient {
    private final HttpClient httpClient;
    private final URI baseUri;

    public PlainOrderHttpClient(String baseUrl) {
        this.httpClient = HttpClient.newHttpClient();
        this.baseUri = URI.create(baseUrl);
    }

    public HttpResponse<String> getOrder(String id)
            throws IOException, InterruptedException {
        URI target = baseUri.resolve("/orders/" + id);

        HttpRequest request = HttpRequest.newBuilder(target)
            .header("Accept", "application/json")
            .GET()
            .build();

        return httpClient.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );
    }
}
```

In the test, construct the client from `mockServer.getUrl()` and execute `getOrder("ORD-42")`. This snippet is suitable only for controlled sample IDs; for IDs or queries coming from real users, **encode URIs properly** instead of concatenating strings arbitrarily. The client must also parse JSON if production behavior requires it, rather than returning a raw response as illustrated.

What Pact checks does not depend on the client library: if the library produces the right HTTP request, the mock server will handle it according to the contract.

## 11. Two Kinds of URLs: Base URL vs. Per-Request URI

A subtle bug appears when a client has a shared base path, such as `/api/v1`. Consider:

```text
MockServer URL: http://localhost:51427
Client base path: /api/v1
Endpoint: /orders/ORD-42
Pact path to match: /api/v1/orders/ORD-42
```

If the constructor receives a `baseUrl` containing `/api/v1` while the code uses `.uri("/orders/{id}", ...)`, check how the library actually resolves a leading slash. There is no single manual string-concatenation rule that holds across all HTTP clients.

An easy-to-follow approach is letting the production client own the entire path to send, for example:

```java
return http.get()
    .uri("/api/v1/orders/{id}", id)
    .retrieve()
    .body(OrderView.class);
```

Then the test only passes the MockServer root URL, the Pact declares the exact path, and there is no double prefix.

If the API has query parameters, use the library's URI builder:

```java
return http.get()
    .uri(uriBuilder -> uriBuilder
        .path("/api/v1/orders")
        .queryParam("status", "PAID")
        .queryParam("page", 0)
        .build())
    .retrieve()
    .body(OrderPage.class);
```

`OrderPage` is an illustrative DTO. If the consumer depends on query values or encoding, the Pact interaction must describe them. A test checking only the path while ignoring the query can miss changes that cause the provider to return different data.

## 12. Adding Error Scenarios While Still Receiving MockServer the Same Way

Consumers do not only need to test `200` responses. If the client must handle a non-existent order, create a separate interaction:

```java
@Pact(consumer = "checkout-web", provider = "order-service")
RequestResponsePact missingOrder(PactDslWithProvider builder) {
    return builder
        .given("order ORD-404 does not exist")
        .uponReceiving("checkout requests an unknown order")
        .path("/orders/ORD-404")
        .method("GET")
        .headers(Map.of("Accept", "application/json"))
        .willRespondWith()
        .status(404)
        .toPact();
}
```

The test uses the same production `OrderClient`:

```java
@Test
@PactTestFor(pactMethod = "missingOrder")
void reportsNotFound(MockServer mockServer) {
    OrderClient client = new OrderClient(
        RestClient.builder(),
        mockServer.getUrl()
    );

    assertThrows(
        HttpClientErrorException.NotFound.class,
        () -> client.findOrder("ORD-404")
    );
}
```

`RestClient.retrieve()` handles HTTP 4xx/5xx errors by default; the example above shows how that behavior can be tested under default configuration. If the production client converts `404` into `Optional.empty()` or `OrderNotFoundException`, **assert the real production behavior** instead of forcing the client to throw Spring's default exception.

Each `@Test` method receives a `MockServer` tailored to its own interaction, with no need to share ports or store the server in a static field. When multiple tests run in parallel, isolating state and client instances prevents cross-test interference.

## 13. Why Can a Test Using MockServer Fail?

A Pact consumer test has two common failure groups:

**Group A: Request does not match the interaction.**

For example, the contract requires `GET /orders/ORD-42` while the client calls `/order/ORD-42`. The mock server cannot find a matching interaction; the test may receive an error response or fail Pact verification. If the client never calls the mock server at all, the expected interaction is likewise not fulfilled.

**Group B: Client receives the response but processes it incorrectly.**

For example, the mock server returns valid JSON containing `totalAmount` as an integer, while the consumer DTO expects `amount`. The request may match, while the assertion `order.totalAmount() == 125000` fails or the deserializer errors out.

Therefore, when a test fails, inspect both the request recorded by the mock server and the exception/assertion from the client. Never simply edit the Pact body to match whatever the client happened to receive if doing so drops a valid consumer expectation.

### Quick diagnostic table

| Symptom | Possible cause | Resolution |
|---|---|---|
| `Connection refused` to `localhost:8080` | Client still uses fixed URL | Pass `mockServer.getUrl()` when creating client |
| MockServer has a different port each run | Normal behavior | Do not assert port or hardcode URL |
| Pact reports request mismatch | Wrong method/path/query/headers/body | Compare actual request with interaction |
| MockServer receives no request | Client calls real provider or another stub | Check URL passed and actual connection |
| Test green without making HTTP calls | Test mocks `OrderClient` itself | Use real production client, verify interaction exercised |
| Unexpected `404` | Duplicate path, missing prefix, slash difference, or interaction not selected | Check `pactMethod` and final URL |
| JSON parse error | Incompatible DTO/serializer or sample headers/response | Check JSON, `Content-Type`, and DTO |
| `@PactTestFor` method not found | Wrong `pactMethod` name or annotation | Match `@Pact` method name |
| Works locally, fails in CI | Machine-dependent URL config, proxy, or parallel execution | Use URL from MockServer, isolate client and environment |
| Spring bean still calls production | Bean initialized before dynamic URL applied | Create bean/client at right lifecycle or use factory |
| Random failures when running in parallel | Shared URL/static state across tests | Do not share URLs/MockServers between test methods |

## 14. Do Not Treat a Dynamic Port as a Long-Lived Identifier

`MockServer` lives for the lifecycle managed by the Pact extension. After the test finishes, the server can stop and the OS may reuse the port. Therefore:

- Do not write `mockServer.getUrl()` into a configuration file used by other tests.
- Do not cache the mock server URL in an application static singleton.
- Do not create an HTTP client once in `@BeforeAll` with a non-existent URL and reuse it across multiple tests.
- Do not assume interactions run in the same mock server, on the same port, or at the same time, unless you have configured and understand the lifecycle guaranteed by Pact/JUnit.
- If there are asynchronous tasks, wait for requests to complete **within the scope of the test** before the extension shuts down. Never fire-and-forget a request and let MockServer close before the client receives the response.

A good test can rerun independently, in a different order, or in parallel while still pointing to its own server.

## 15. Being Careful with Interceptors, Authentication, and Timeouts

A production client may be configured through Spring Boot with:

- HTTP timeouts and retry policies.
- Interceptors adding `Authorization`, correlation IDs, or user agents.
- JSON serializer/deserializer settings.
- Shared base paths.
- TLS, proxies, and connection pools.

If a test constructs a fresh `RestClient.builder()` instead of using the application-configured builder, some behaviors may go untested. That does not automatically render the contract test meaningless, but you must decide the **scope of assurance**:

1. If the goal is merely verifying method/path/response DTO of a small adapter, direct instantiation may suffice.
2. If the consumer relies on an interceptor adding specific headers, the test must configure that interceptor or use the production factory.
3. If a real OAuth token is not needed for contract tests, provide a **validly formatted dummy token** without calling an external auth service.
4. If client retries cause multiple requests, design the test appropriately for the expected request/interaction count. Pact does not automatically cover every retry/backoff scenario.
5. When running behind a proxy, ensure local mock addresses are not routed to an external proxy due to improper HTTP client configuration.

The goal is not to boot the entire real dependency stack, but to run **the consumer code critical for the contract interaction** under controlled conditions.

## 16. Matching Rules and Sample Data Do Not Replace URL Configuration

In a Pact consumer test, an interaction has two related but distinct parts:

**Request expectation** — for example:

```text
method: GET
path: /orders/ORD-42
Accept: application/json
```

**Response example + matching rules** — for example:

```text
status: 200
id = "ORD-42"           (exact)
status = "PAID"         (exact)
totalAmount = integer  (sample: 125000)
```

When the client calls Pact MockServer, `mockServer.getUrl()` determines **where the request is sent**. Matching rules determine **what data the interaction accepts**. A contract with perfect matchers where the client points to the wrong server still has no value. Likewise, a client pointing to the right server with overly broad matchers may miss provider breaking changes.

If the consumer merely displays `totalAmount` as a number, a type matcher can make sense; if an exact value is required for a specific order, examine the relationship across request, provider state, and response. Using a dynamic URL does not change these contract design decisions.

## 17. Which Side Does Provider State Belong To?

In Pact DSL:

```java
.given("order ORD-42 is paid")
```

This clause describes the **pre-interaction condition** so that when provider verification runs, the provider side can prepare the required data. The consumer test does not need to insert record `ORD-42` into `order-service`'s database. The Pact mock server returns the described response upon receiving a matching request.

When provider verification runs in a separate step:

1. The provider reads the published Pact file containing interactions and provider states.
2. The provider handles the state `order ORD-42 is paid` (e.g., via a `@State` handler in Pact JVM).
3. The provider verifier calls the real `order-service` application.
4. The real response is checked against the matching rules in the Pact.
5. Verification results are tagged with the specific provider version when published to Pact Broker.

**Distinguish the two URLs:** consumer tests point the client to `MockServer.getUrl()`; provider verification points the tool to **the URL of the running provider application**. If provider verification also points to a mock server instead of the real app, the result does not prove the provider satisfies the contract.

## 18. From Consumer Test to Pact Broker and CI/CD

Typical flow:

```mermaid
flowchart TD
    A["Run consumer Pact tests"] --> B["Real client calls Pact MockServer"]
    B --> C["Generate Pact file from interactions"]
    C --> D["Publish with consumer version"]
    D --> E["Pact Broker"]
    F["Build new provider version"] --> G["Provider verification"]
    E --> G
    G --> H["Publish verification and provider version"]
    H --> E
    E --> I["Evaluate deployability by version"]
```

In the consumer pipeline, ensure:

- Consumer contract tests actually run; not just that the build compiles.
- Tests require no real provider or fixed port; `mockServer.getUrl()` is used properly.
- The Pact file corresponding to the current source/build is generated and published with a traceable **consumer version**.
- Broker info, credentials, and tokens are never committed into test source code.
- Tests can run independently in CI or on a developer's machine.

In the provider pipeline:

- Fetch relevant Pacts and prepare provider states.
- Run verification against the real application, never the consumer's mock server.
- Publish results with the **provider version**.
- Use Pact Broker to support checking deployability of version combinations in target environments; missing verification does not imply compatibility.

Do not use `Spring Cloud Contract Stub Runner` to replace Pact `MockServer` in this exact example: SCC uses a different stub generation and provider testing workflow. Both can test consumers against a mock server, but contract declaration, version management, and provider verification mechanisms differ.

## 19. Exercise: Fixing a Consumer Test Calling the Wrong URL

Original test code:

```java
@Test
@PactTestFor(pactMethod = "paidOrder")
void testOrder(MockServer mockServer) {
    OrderClient client = new OrderClient(
        RestClient.builder(),
        "http://localhost:8080"
    );

    OrderClient.OrderView actual = client.findOrder("ORD-42");

    assertEquals("PAID", actual.status());
}
```

Suppose the Pact mock server is listening at `http://localhost:51673`.

**Question 1.** Which server is the test calling?  
The code attempts to call `localhost:8080`. It is **not** using the mock server created by Pact.

**Question 2.** What is the minimal fix?

```java
OrderClient client = new OrderClient(
    RestClient.builder(),
    mockServer.getUrl()
);
```

**Question 3.** Why not replace it with `"http://localhost:51673"`?  
Because `51673` is only the port from one run. The next run's port may differ, and tests could collide when running in parallel.

**Question 4.** If you fix the URL but the test still fails due to `GET /order/ORD-42` instead of `GET /orders/ORD-42`?  
That is a request contract error. Fix the URI construction logic in the client or realign the API agreement if the contract was wrong; do not drop the path requirement.

**Question 5.** If the test passes, is the real provider guaranteed to return `totalAmount` as an integer?  
**Not yet.** The consumer test verifies client code against the mock server. Provider verification is the step that must run against the real application.

## 20. Self-Check Questions

1. **Why can a `MockServer` parameter appear in `@Test`?**  
   The Pact JUnit 5 extension manages the mock server lifecycle and supplies the object to the test per `@PactTestFor` configuration.

2. **Should we use `mockServer.getPort()` or `mockServer.getUrl()`?**  
   Typically `getUrl()`, because it already contains the full scheme, host, and port.

3. **Is a real client differing only in URL still the production client?**  
   Yes, provided the test executes the exact HTTP and response-decoding logic of production code. The URL is an environment dependency swapped to route requests.

4. **Can `@DynamicPropertySource` read `MockServer` from a test method parameter before Spring creates beans?**  
   Not directly in that way; the two mechanisms have different lifecycles, so an appropriate initialization strategy must be designed.

5. **What happens if a client is created with the production URL and then another property is set afterward?**  
   Many clients capture base URL configuration at instantiation time, so the existing instance does not automatically redirect.

6. **Does the Pact mock server verify the business logic of the real provider?**  
   No. It verifies consumer interactions against the mock server; provider verification and provider business tests have separate roles.

7. **Should tests hardcode a MockServer URL seen in logs?**  
   No. That URL is only valid for the mock server lifecycle of that specific test run.

8. **If the consumer sends the right request but reads the response incorrectly, can a Pact test fail?**  
   Yes, via client assertions/exceptions; both request sending and response handling must be tested.

## 21. Checklist Before Completing a Pact Consumer Test

- [ ] Pact JVM consumer JUnit 5 dependency and JUnit Platform runner are configured.
- [ ] `@ExtendWith(PactConsumerTestExt.class)` is present and `@PactTestFor` selects the right interaction.
- [ ] Test receives `MockServer` from a JUnit/Pact-supported parameter.
- [ ] Real production client is instantiated using `mockServer.getUrl()`; no hardcoded host/port.
- [ ] Base URL is just configuration; client owns method, path, query, header, and deserialization logic.
- [ ] Request in Pact matches the real request the client must construct.
- [ ] Sample response and matching rules accurately express consumer dependencies.
- [ ] JUnit asserts client behavior reading the response, not manually constructed mock DTOs.
- [ ] Tests do not depend on real provider data/apps or production resources.
- [ ] Static URL/MockServer is not used in a way that breaks parallel or reordered tests.
- [ ] If using a Spring context, bean initialization order relative to Pact injecting MockServer is understood.
- [ ] Critical error scenarios (404, 400, 500...) are handled with separate interactions when needed.
- [ ] Pact file is published with consumer version, provider verification runs against the real provider, and results feed into the CI/CD pipeline.

**Takeaway:** In a consumer contract test, **`MockServer` is the mock server, while the HTTP client must be the real code**. The Pact JUnit 5 extension injects `MockServer` into the test, and `mockServer.getUrl()` provides its dynamic address. When the URL is passed via constructor/factory rather than hardcoded or static variables, tests remain environment-independent while verifying both requests and responses at the HTTP boundary. Consumer test results serve as input for provider verification and Pact Broker to verify compatibility across deployed versions.