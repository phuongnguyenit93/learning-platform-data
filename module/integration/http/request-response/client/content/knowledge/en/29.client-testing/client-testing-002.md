# MockRestServiceServer and @RestClientTest for Suitable Spring Clients

In the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, a reliable HTTP client must construct the correct URI, method, headers, body, authentication, timeouts, retries, and response handling. Testing an HTTP client is not just asking "can it call the API?", but proving that the application **sends the right request, interprets the response accurately, handles errors consistently, and does not unintentionally call out to the Internet**.

This lesson belongs to the **Client Testing** chapter, focusing on **MockRestServiceServer and @RestClientTest for suitable Spring clients**. We will use Spring Test to intercept **RestClient** or **RestTemplate** requests at the request factory layer, use the Spring Boot test slice **@RestClientTest** to test a client bean along with its JSON configuration, and distinguish these tools from real HTTP test servers like MockWebServer when testing TLS, connection pools, response streaming, or **WebClient/Reactor Netty**.

**Version scope:** The RestClient examples use **Spring Framework 6.1+ and Spring Boot 3.2+**; the `@RestClientTest` package import examples target Spring Boot **3.x**. RestTemplate/MockRestServiceServer have a longer history of support. Spring Boot 4.x may change the packages of test auto-configurations; check your actual dependency version and corresponding imports. This lesson does not assume APIs that exist only in a different version.

> **Principle:** MockRestServiceServer simulates **HTTP requests/responses at the client request-factory boundary**, without creating a real socket or HTTPS server. `@RestClientTest` loads only a **test slice** for the HTTP client, without starting the entire application. Choose the tool according to the question you need to prove: request contract/JSON/status mapping → mock server; TLS/proxy/connect/read timeouts/HTTP/2 and wire behavior → local HTTP test server or integration environment.

## 1. Learning Objectives

After this lesson, you can:

1. Explain which layer of the Spring HTTP stack MockRestServiceServer operates on.
2. Distinguish unit tests, client slice tests, HTTP-loopback tests, integration tests, and end-to-end tests.
3. Bind MockRestServiceServer to `RestClient.Builder` before building `RestClient`.
4. Bind the mock server to an existing `RestTemplate`.
5. Use `@RestClientTest` for a Spring Boot client whose constructor accepts `RestClient.Builder` or `RestTemplateBuilder`.
6. Write expectations for URL, method, query, Accept, Authorization, idempotency header, and JSON body.
7. Return 2xx, 4xx, 5xx responses, invalid JSON, and simulated I/O failures.
8. Verify request counts, expected ordering, and prevent unexpected calls.
9. Understand the boundary between `@RestClientTest` and `@WebMvcTest`/`@SpringBootTest`.
10. Handle common pitfalls: creating `RestClient` from the wrong builder, overriding `requestFactory`, missing beans in context, and unverified tests.
11. Test `@HttpExchange` proxies using `RestClientAdapter` when the technology fits.
12. Choose MockWebServer/WireMock or a custom `ExchangeFunction` for WebClient.
13. Design shared contract tests across multiple adapter implementations.
14. Distinguish simulated `IOException` from real timeouts/TLS/sockets and understand mock limitations.

## 2. Illustrative Problem: Orders API

Suppose the application calls the Partner Orders API to look up and create orders.

**GET:**

~~~http
GET /v1/orders/A-101 HTTP/1.1
Host: orders.partner.example
Accept: application/json
Authorization: Bearer ACCESS_TOKEN
~~~

Response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"A-101","status":"PAID"}
~~~

**POST:**

~~~http
POST /v1/orders HTTP/1.1
Host: orders.partner.example
Content-Type: application/json
Accept: application/json
Idempotency-Key: idem-abc-123

{"customerId":"C-7","amount":12000}
~~~

Response:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json

{"id":"A-102","status":"PENDING"}
~~~

Behaviors to test:

- GET builds the correct path, method, and `Accept` header.
- POST serializes JSON with the right fields and sends the idempotency key.
- The client decodes the JSON response into a DTO.
- The client does not treat 404, 401, 429, and 503 as 200.
- The client retries only when policy permits; tests must detect unintended **request counts**.
- The HTTP client does not connect to the real Partner during tests.
- Tests run fast, produce repeatable results, and have no network dependencies.

## 3. Map of Testing Layers

An architecture can be viewed in layers:

~~~mermaid
flowchart TD
    A["Application service / use case"] --> B["Outbound port or Spring client service"]
    B --> C["RestClient / RestTemplate / WebClient"]
    C --> D["HTTP engine / request factory / connector"]
    D --> E["TCP + TLS + HTTP wire protocol"]
    E --> F["Partner server"]
    M["MockRestServiceServer"] -. "replaces response at Spring request factory" .-> D
    S["@RestClientTest"] -. "loads client + JSON config + mock" .-> B
    W["MockWebServer / WireMock"] -. "real HTTP server on loopback" .-> F
~~~

| Testing level | Typical tool | Proves well | Does not prove |
| --- | --- | --- | --- |
| Use case unit test | Fake outbound port | Business logic, abstracted error mapping | HTTP headers, serializer |
| Client request-contract test | MockRestServiceServer | URL, method, headers, JSON, status/error mapping | TCP/TLS, real pool |
| Spring Boot client slice | `@RestClientTest` + MockRestServiceServer | Client bean + converter/config slice + request contract | Full app context, network |
| HTTP-loopback test | MockWebServer, WireMock | Requests through real engine, encoding, suitable socket behaviors | Internet/production topology |
| Integration test | Testcontainers/staging | Proxy, TLS, token service, coordinated resilience | All production conditions |
| End-to-end | Controlled environment | Business workflow across multiple services | Low root-cause isolation |

Do not pick a single tool for every objective. A passing MockRestServiceServer test does not replace a TLS hostname-verification test or a connection-pool saturation test.

## 4. What Is MockRestServiceServer?

`org.springframework.test.web.client.MockRestServiceServer` resides in **spring-test**. It binds to a Spring blocking HTTP client/request factory rather than opening a server listening socket. When code sends a request through the bound client:

1. The mock request factory receives the request.
2. Request matchers verify URL, method, headers, and body.
3. The response creator returns the simulated status, headers, and body.
4. The client performs status handling, JSON decoding, and mapping as usual at the Spring layer.
5. `server.verify()` confirms that expected interactions occurred.

~~~mermaid
sequenceDiagram
    participant T as JUnit test
    participant C as Orders client
    participant R as RestClient
    participant M as MockRestServiceServer
    T->>M: expect(requestTo, method, headers)
    T->>M: andRespond(withSuccess JSON)
    T->>C: getOrder("A-101")
    C->>R: GET /v1/orders/A-101
    R->>M: ClientHttpRequest (mock factory)
    M-->>R: HTTP 200 + JSON body
    R-->>C: OrderPayload
    C-->>T: OrderPayload
    T->>M: verify()
~~~

**No actual connection is made to the fake host.** Therefore, you can use a hostname like `https://orders.test` to represent the expected URL, without needing DNS resolution for this hostname in the mock test.

### 4.1. Basic Components

Commonly used static helpers:

~~~java
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;
~~~

Matchers:

- `requestTo(String/URI)`: target URL.
- `method(HttpMethod.GET)`: HTTP method.
- `header(String, String...)`: header values.
- `headerDoesNotExist(String)`: verify a header is absent (depends on Spring Test version).
- `content().json(String)`: compare JSON request payload.
- `content().contentType(MediaType.APPLICATION_JSON)`: verify Content-Type.
- `jsonPath("$.field").value(...)`: inspect JSON body when needed.
- `queryParam("page","2")`: verify query parameter if supported by the Spring Test version.

Response creators:

- `withSuccess(body, MediaType.APPLICATION_JSON)`: typically HTTP 200.
- `withStatus(HttpStatus.CREATED)`: custom status 201.
- `withBadRequest()`: HTTP 400.
- `withUnauthorizedRequest()`: HTTP 401.
- `withServerError()`: HTTP 500.
- `withException(IOException)`: simulates an I/O failure per mock implementation.

### 4.2. Advantages

- Tests execute fast, require no ports, and have no DNS dependency.
- Can precisely assert method/path/header/body.
- Easy to craft JSON responses/errors per scenario.
- Fits well when code uses a suitable Spring request factory.
- Usable in unit-style tests or Boot slices.

### 4.3. Limitations

- Does not run TCP connect, TLS handshake, or hostname verification.
- Does not prove connection pooling, keep-alive, HTTP/2, or proxy CONNECT.
- Does not prove real network latency, socket reset timing, or read timeouts.
- Does not intercept WebClient's Reactor Netty by default.
- Does not prove actual partner authorization or OAuth server behavior.
- Does not replace `SSLContext`/truststore tests or abnormal network behaviors.

## 5. Choosing the Right Spring Client and Binding Approach

| Spring client | Common API | MockRestServiceServer binding | Notes |
| --- | --- | --- | --- |
| RestTemplate | `RestTemplate` | `bindTo(restTemplate)` | Long-standing support |
| RestClient | `RestClient.Builder` | `bindTo(builder)` **before** `build()` | Requires Spring Framework 6.1+ |
| Spring Boot RestClient bean | Boot-injected Builder | `@RestClientTest` auto-config mock | Boot 3.2+ |
| Spring Boot RestTemplate bean | Boot-injected RestTemplateBuilder | `@RestClientTest` auto-config mock | Suitable for Boot 3.x |
| WebClient/Reactor Netty | `WebClient` | **Do not use `bindTo(RestClient.Builder)`** | Use MockWebServer/WireMock or fake `ExchangeFunction` |
| HTTP Interface + RestClientAdapter | `@HttpExchange`/proxy | Bind to underlying `RestClient.Builder` | Requires compatible Framework version |
| Standalone Feign | `@FeignClient` | Not by default | Use HTTP-loopback/Feign contract testing |

### 5.1. RestTemplate, RestClient, and WebClient Do Not Share the Same Mock Mechanism

- **RestTemplate** and **RestClient** are Spring blocking HTTP clients built on request-factory abstractions.
- **WebClient** is a reactive client with `ClientHttpConnector` and `ExchangeFunction`; typically using Reactor Netty.
- You cannot expect `MockRestServiceServer.bindTo(restTemplate)` to intercept WebClient requests.
- If the application uses a custom HTTP engine outside Spring's request factory, tests must pick an appropriate hook.

## 6. Dependencies for Testing

For Spring Boot 3.x:

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
~~~

`spring-boot-starter-test` typically provides `spring-test`, JUnit Jupiter, AssertJ, and Jackson test tooling at Boot-managed versions. Depending on your JSON module/starter, verify that Jackson is on the classpath.

If not using Boot:

~~~groovy
dependencies {
    implementation("org.springframework:spring-web")
    testImplementation("org.springframework:spring-test")
    testImplementation("org.junit.jupiter:junit-jupiter")
}
~~~

Add Jackson and appropriate runtime dependencies. **Use a BOM/dependency management** to avoid mismatched versions like Spring Framework 6.0 with spring-test 6.1 or incompatible Boot auto-configurations.

Do not manually pin a `spring-test` version different from the Spring Framework runtime just to access a newer MockRestServiceServer API.

## 7. Simple Example Without a Spring Boot Context

This is the clearest starting point to observe the binding order.

### 7.1. Creating DTOs and Client

~~~java
public record OrderPayload(String id, String status) {}

public record CreateOrderCommand(String customerId, long amount) {}
~~~

Client:

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class PartnerOrdersClient {
    private final RestClient client;

    public PartnerOrdersClient(RestClient client) {
        this.client = client;
    }

    public OrderPayload getOrder(String id) {
        return client.get()
                .uri("/v1/orders/{id}", id)
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .body(OrderPayload.class);
    }

    public OrderPayload createOrder(
            CreateOrderCommand command, String idempotencyKey) {

        return client.post()
                .uri("/v1/orders")
                .accept(MediaType.APPLICATION_JSON)
                .contentType(MediaType.APPLICATION_JSON)
                .header("Idempotency-Key", idempotencyKey)
                .body(command)
                .retrieve()
                .body(OrderPayload.class);
    }
}
~~~

Production applications should separate partner DTOs from application/domain types if schemas differ; minimal DTOs are used here to focus on testing.

### 7.2. Binding Mock Before Building

~~~java
import org.springframework.web.client.RestClient;
import org.springframework.test.web.client.MockRestServiceServer;

RestClient.Builder builder = RestClient.builder()
        .baseUrl("https://orders.test");

MockRestServiceServer server =
        MockRestServiceServer.bindTo(builder).build();

// Client must be built from the EXACT bound builder.
RestClient restClient = builder.build();

PartnerOrdersClient orders = new PartnerOrdersClient(restClient);
~~~

**Order matters:**

1. Create the builder.
2. Bind the mock to the builder.
3. Build `RestClient`.
4. Create the client wrapper from that `RestClient`.
5. Register expectations, invoke the code, and verify.

Wrong:

~~~java
RestClient original = RestClient.builder()
        .baseUrl("https://orders.test")
        .build();

RestClient.Builder anotherBuilder = RestClient.builder();
MockRestServiceServer server =
        MockRestServiceServer.bindTo(anotherBuilder).build();

// original is NOT a client created from anotherBuilder.
original.get().uri("/v1/orders/A-101").retrieve().body(String.class);
~~~

If code uses `RestClient.create()` or creates a new builder inside a method, a mock server bound to a different builder will not intercept the request. The test then risks attempting a real network call.

### 7.3. Testing GET 200 and Verifying the Request

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

class PartnerOrdersClientManualTest {

    @Test
    void getOrderSendsCorrectRequestAndDecodesJson() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://orders.test");

        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();

        PartnerOrdersClient client =
                new PartnerOrdersClient(builder.build());

        server.expect(requestTo(
                        "https://orders.test/v1/orders/A-101"))
                .andExpect(method(HttpMethod.GET))
                .andExpect(header(
                        HttpHeaders.ACCEPT, MediaType.APPLICATION_JSON_VALUE))
                .andRespond(withSuccess(
                        """
                        {"id":"A-101","status":"PAID"}
                        """,
                        MediaType.APPLICATION_JSON));

        OrderPayload order = client.getOrder("A-101");

        assertNotNull(order);
        assertEquals("A-101", order.id());
        assertEquals("PAID", order.status());
        server.verify();
    }
}
~~~

The test simultaneously confirms:

- The client uses the right URL.
- The method is GET.
- `Accept` is `application/json`.
- The JSON response is decoded into the record by the Jackson converter.
- The expectation was actually invoked.

If status, header, or URL is wrong, the test fails. No Spring Boot `ApplicationContext` or HTTP server startup is needed.

## 8. Testing POST: Method, Content-Type, JSON, and Idempotency

When an application sends a command with side effects, the request contract must include business headers such as an idempotency key.

~~~java
@Test
void createOrderSendsJsonBodyAndIdempotencyKey() {
    RestClient.Builder builder = RestClient.builder()
            .baseUrl("https://orders.test");

    MockRestServiceServer server =
            MockRestServiceServer.bindTo(builder).build();

    PartnerOrdersClient client =
            new PartnerOrdersClient(builder.build());

    server.expect(requestTo("https://orders.test/v1/orders"))
            .andExpect(method(HttpMethod.POST))
            .andExpect(content().contentType(MediaType.APPLICATION_JSON))
            .andExpect(header("Idempotency-Key", "idem-abc-123"))
            .andExpect(content().json(
                    """
                    {"customerId":"C-7","amount":12000}
                    """))
            .andRespond(withStatus(org.springframework.http.HttpStatus.CREATED)
                    .contentType(MediaType.APPLICATION_JSON)
                    .body("""
                          {"id":"A-102","status":"PENDING"}
                          """));

    OrderPayload created = client.createOrder(
            new CreateOrderCommand("C-7", 12000),
            "idem-abc-123");

    assertEquals("A-102", created.id());
    assertEquals("PENDING", created.status());
    server.verify();
}
~~~

`content().json(...)` is more useful than comparing raw Strings when field order or whitespace does not matter. If the API requires byte-exact body/signature canonicalization, add separate tests for raw bytes/encoding/signature.

**Testing the idempotency key only proves the header is sent**, not that the partner actually deduplicates requests. Proving server-side semantics requires provider contract/integration tests.

## 9. Status Mapping and Error Bodies

Spring `RestClient` uses `retrieve()` and throws exceptions by default for 4xx/5xx responses. If the application has an adapter translating statuses into its own error taxonomy, tests must assert the error type **after mapping**, rather than stopping at the HTTP library exception.

### 9.1. Testing 404 with Default Behavior

~~~java
import org.springframework.web.client.HttpClientErrorException;

@Test
void getOrderThrowsNotFoundFor404ByDefault() {
    RestClient.Builder builder = RestClient.builder()
            .baseUrl("https://orders.test");

    MockRestServiceServer server =
            MockRestServiceServer.bindTo(builder).build();

    PartnerOrdersClient client =
            new PartnerOrdersClient(builder.build());

    server.expect(requestTo(
                    "https://orders.test/v1/orders/MISSING"))
            .andRespond(withStatus(
                    org.springframework.http.HttpStatus.NOT_FOUND));

    assertThrows(HttpClientErrorException.NotFound.class,
            () -> client.getOrder("MISSING"));

    server.verify();
}
~~~

If the port contract specifies "not found → `Optional.empty()`", implement that mapping in the adapter and test `Optional.empty()`. Do not leave the application service catching `HttpClientErrorException`.

### 9.2. Statuses 401/403, 429/503

~~~java
server.expect(requestTo("https://orders.test/v1/orders/A-101"))
        .andRespond(withStatus(
                org.springframework.http.HttpStatus.TOO_MANY_REQUESTS)
                .header("Retry-After", "2")
                .contentType(MediaType.APPLICATION_JSON)
                .body("""
                      {"code":"RATE_LIMITED","message":"slow down"}
                      """));
~~~

With a simple client using `retrieve()`, the test receives `RestClientResponseException` (a subclass depending on status). With a business adapter, 429 should be mapped to `PartnerThrottledException` or an equivalent error code, preserving `Retry-After` as properly parsed metadata.

503 Response:

~~~java
server.expect(requestTo("https://orders.test/v1/orders/A-101"))
        .andRespond(withStatus(
                org.springframework.http.HttpStatus.SERVICE_UNAVAILABLE));
~~~

Write separate tests for 401, 403, 409, 422, 429, 500, 503, and malformed JSON according to the API contract. Do not test only the happy path.

### 9.3. Error Bodies May Contain Sensitive Data

If the partner returns an HTML stack trace, raw token, or PII in an error body, the adapter must not attach the raw body to exceptions sent up to controllers/logs. Mock tests should verify that the error message **does not contain** a synthetic secret string placed in the response.

### 9.4. Common Confusion Around `onStatus`

With `RestClient`:

- `retrieve().onStatus(...)` handles response statuses for the retrieve flow.
- `exchange((request,response) -> ...)` delegates status/body handling to the callback.
- When using an `exchange` callback, **do not assume `retrieve` status handlers run automatically**.

With `RestTemplate`:

- `ResponseErrorHandler` is a different error-handling mechanism.
- Do not use the same test assertion across both clients unless error mapping has been defined uniformly.

## 10. Simulating I/O Failures and Understanding Its Limits

Spring Test has a response creator that simulates `IOException`:

~~~java
import java.io.IOException;

server.expect(requestTo(
                "https://orders.test/v1/orders/A-101"))
        .andRespond(withException(
                new IOException("simulated transport failure")));
~~~

Then invoke the client and assert the error is mapped appropriately. With `RestClient`, `IOException` may be wrapped in `ResourceAccessException` or a Spring exception depending on where it occurs.

Crucially: **`withException` does not create a real socket**. It does not prove:

- TLS handshake timeout.
- OS-level DNS resolution failure.
- TCP half-close/reset timing.
- Proxy CONNECT behavior.
- HTTP/2 stream cancellation.
- Connection pool starvation.
- Real read timeout while the server holds the socket open.

To test those scenarios, use a loopback HTTP server such as MockWebServer with socket policies, HTTPS setup, or an environment with an appropriate proxy.

### 10.1. Do Not Test Timeouts Using `Thread.sleep` Inside a Mock Factory

If the goal is client read timeout, sleeping on the test thread or inside fake code is not equivalent to a socket read timeout. It makes tests slow/flaky and bypasses the HTTP engine. For request contract tests, simply simulate a transport error. For network timeouts, run the real engine against a local server with controlled delay/suspend policies.

## 11. ExpectedCount and Controlling Request Count

Some integrations involve retries or call multiple endpoints. MockRestServiceServer lets you specify expected counts via `ExpectedCount`.

~~~java
import org.springframework.test.web.client.ExpectedCount;

server.expect(ExpectedCount.times(2),
                requestTo("https://orders.test/v1/orders/A-101"))
        .andExpect(method(HttpMethod.GET))
        .andRespond(withSuccess(
                """
                {"id":"A-101","status":"PAID"}
                """,
                MediaType.APPLICATION_JSON));
~~~

Each expectation describes a request matcher, a response creator, and the allowed/required count. If the client makes fewer or more calls than the contract expects, `server.verify()` catches unmet expectations; unexpected requests typically fail immediately when sent.

### 11.1. Retry Sequence with Different Responses

If the first attempt returns 503 and the second returns 200, you can register two expectations in sequence:

~~~java
server.expect(requestTo(
                "https://orders.test/v1/orders/A-101"))
        .andRespond(withStatus(
                org.springframework.http.HttpStatus.SERVICE_UNAVAILABLE));

server.expect(requestTo(
                "https://orders.test/v1/orders/A-101"))
        .andRespond(withSuccess(
                """
                {"id":"A-101","status":"PAID"}
                """,
                MediaType.APPLICATION_JSON));
~~~

This is only a **mock scenario**. For the client to PASS, it must actually implement a retry policy for GET. `RestClient` does not automatically retry on every status by default. If the client does not retry, the test will fail at `verify()`; that is a useful result for validating the contract.

### 11.2. Do Not Over-Specify Implementation Details

Tests should verify important behavior, but should not be overly coupled to unrelated header ordering, JSON whitespace, or internal method chains. For example:

- Assert `Accept`/`Content-Type`/`Idempotency-Key` when required by the contract.
- Do not assert the full list of headers including auto-generated `User-Agent` if unnecessary.
- Do not assert how many times an internal helper is called merely because of how the code happens to be implemented.
- Only assert request ordering if a dependency chain or business contract requires it.

### 11.3. Request Expectation Order

MockRestServiceServer uses an expectation manager suitable for ordered expectations by default. If multiple independent requests may complete or be sent out of order, the builder provides an option to ignore expected order constraints:

~~~java
MockRestServiceServer server = MockRestServiceServer
        .bindTo(builder)
        .ignoreExpectOrder(true)
        .build();
~~~

This **does not turn concurrent requests into a real thread-safe integration test**. For concurrency/rate/pool behavior, a local server and proper instrumentation are more reliable. `ignoreExpectOrder(true)` only affects how the mock matches expectations.

## 12. What Is `@RestClientTest`?

`@RestClientTest` is a test slice for Spring HTTP clients in **Spring Boot**, not a standalone Spring Framework annotation. It initializes a small application context containing beans/configs related to the client/JSON and mock server, instead of the entire Spring Boot application.

In Spring Boot 3.x, the typical import is:

~~~java
import org.springframework.boot.test.autoconfigure.web.client.RestClientTest;
~~~

With Spring Boot 3.2+, `RestClient` is supported alongside `RestTemplate` for the client slice. To verify the exact package/auto-configuration in Boot 4.x, check the documentation/Javadocs for the version in your dependency tree.

### 12.1. `@RestClientTest` Is Appropriate When

- There is a `@Component`/`@Service` HTTP client or outbound adapter using `RestClient`/`RestTemplate`.
- The client depends on a JSON mapper/converter.
- You want Spring to inject `RestClient.Builder` or `RestTemplateBuilder` with Boot configuration.
- You want to test bean wiring within the slice without running the full app.
- You want to inject a Boot auto-configured `MockRestServiceServer`.
- The test does not need TCP/TLS/proxy/a real HTTP listener.

### 12.2. `@RestClientTest` Is Not Appropriate When

- Testing an HTTP controller → use `@WebMvcTest` or `@SpringBootTest` depending on the goal.
- Testing `WebClient` + Reactor Netty wire behavior → MockWebServer/WireMock is more suitable.
- Needing the full security chain, database, messaging, and background jobs → the slice lacks those beans.
- Needing to verify DNS/TLS/connection pool/HTTP/2 → mocks do not perform networking.
- The client calls `RestClient.create()` directly inside a method without using the builder bound by Boot customizers.
- Wanting to prove OAuth token refresh/actual token endpoint → use a fake token provider or a separate integration test.

### 12.3. What the Slice Typically Provides

Depending on the Boot version, the slice typically auto-configures components needed for JSON serialization (when Jackson is present), `RestClient.Builder`/`RestTemplateBuilder`, and `MockRestServiceServer`. It does not load all `@Service`, `@Repository`, scheduled jobs, or full application configuration.

If the client has custom dependencies you defined, supply them via `@Import`, `@TestConfiguration`, or `@MockBean` (Boot 3.x) / the mock bean mechanism for your version. Do not assume a test slice discovers all beans like `@SpringBootTest`.

## 13. Complete Example: `@RestClientTest` with `RestClient.Builder`

For Boot to bind the mock server, the client bean must receive the builder via DI instead of creating an unrelated new client.

### 13.1. Spring-Managed Client

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public class OrdersRemoteClient {
    private final RestClient client;

    public OrdersRemoteClient(
            RestClient.Builder builder,
            @Value("${partner.orders.base-url}") String baseUrl) {

        this.client = builder
                .baseUrl(baseUrl)
                .build();
    }

    public OrderPayload getOrder(String id) {
        return client.get()
                .uri("/v1/orders/{id}", id)
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .body(OrderPayload.class);
    }

    public OrderPayload create(
            CreateOrderCommand command, String idempotencyKey) {

        return client.post()
                .uri("/v1/orders")
                .accept(MediaType.APPLICATION_JSON)
                .contentType(MediaType.APPLICATION_JSON)
                .header("Idempotency-Key", idempotencyKey)
                .body(command)
                .retrieve()
                .body(OrderPayload.class);
    }
}
~~~

`@Value` reads the base URL configuration. In production, use validated configuration properties properly scoped to the logical downstream.

### 13.2. Happy Path Slice Test

~~~java
import static org.assertj.core.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.client.RestClientTest;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.web.client.MockRestServiceServer;

@RestClientTest(OrdersRemoteClient.class)
@TestPropertySource(properties = {
        "partner.orders.base-url=https://orders.test"
})
class OrdersRemoteClientTest {

    @Autowired
    OrdersRemoteClient orders;

    @Autowired
    MockRestServiceServer server;

    @Test
    void getOrderReturnsDecodedDto() {
        server.expect(requestTo(
                        "https://orders.test/v1/orders/A-101"))
                .andExpect(method(HttpMethod.GET))
                .andExpect(header(
                        HttpHeaders.ACCEPT,
                        MediaType.APPLICATION_JSON_VALUE))
                .andRespond(withSuccess(
                        """
                        {"id":"A-101","status":"PAID"}
                        """,
                        MediaType.APPLICATION_JSON));

        OrderPayload result = orders.getOrder("A-101");

        assertThat(result).isNotNull();
        assertThat(result.id()).isEqualTo("A-101");
        assertThat(result.status()).isEqualTo("PAID");
        server.verify();
    }
}
~~~

This is a **client slice test**: Spring instantiates `OrdersRemoteClient`, providing `RestClient.Builder` integrated with the mock server and JSON converters. The test does not need to open a local port or resolve `orders.test`.

### 13.3. POST JSON Slice Test

~~~java
@Test
void createSendsJsonAndIdempotencyKey() {
    server.expect(requestTo("https://orders.test/v1/orders"))
            .andExpect(method(HttpMethod.POST))
            .andExpect(content().contentType(MediaType.APPLICATION_JSON))
            .andExpect(header("Idempotency-Key", "idem-123"))
            .andExpect(content().json(
                    """
                    {"customerId":"C-7","amount":12000}
                    """))
            .andRespond(withStatus(
                    org.springframework.http.HttpStatus.CREATED)
                    .contentType(MediaType.APPLICATION_JSON)
                    .body("""
                          {"id":"A-102","status":"PENDING"}
                          """));

    OrderPayload created = orders.create(
            new CreateOrderCommand("C-7", 12000), "idem-123");

    assertThat(created.id()).isEqualTo("A-102");
    server.verify();
}
~~~

Place this method in the same test class from section 13.2 to reuse existing imports and injected fields. The test verifies the request contract without a real HTTP engine/socket.

### 13.4. Each Test Must Be Independent

The mock server is managed by the test slice, yet you should never rely on state from a previous test. Spring Boot test support typically manages/resets mock expectations per lifecycle; still, write each method with its own expectations and call `verify()` within that method.

If creating a `MockRestServiceServer` manually to share across test methods, recreate it in `@BeforeEach` or call `reset()` appropriately. Never use a static mock server with mutable expectations in a parallel test suite.

## 14. `@RestClientTest` with `RestTemplateBuilder`

A legacy application using `RestTemplate` can continue using the same slice model.

### 14.1. RestTemplate Client

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.web.client.RestTemplateBuilder;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestTemplate;

@Component
public final class LegacyOrdersClient {
    private final RestTemplate restTemplate;

    public LegacyOrdersClient(
            RestTemplateBuilder builder,
            @Value("${partner.orders.base-url}") String baseUrl) {

        this.restTemplate = builder
                .rootUri(baseUrl)
                .build();
    }

    public OrderPayload getOrder(String id) {
        return restTemplate.getForObject(
                "/v1/orders/{id}", OrderPayload.class, id);
    }
}
~~~

### 14.2. RestTemplate Slice Test

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.client.RestClientTest;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.web.client.MockRestServiceServer;

@RestClientTest(LegacyOrdersClient.class)
@TestPropertySource(properties = {
        "partner.orders.base-url=https://orders.test"
})
class LegacyOrdersClientTest {

    @Autowired LegacyOrdersClient orders;
    @Autowired MockRestServiceServer server;

    @Test
    void getOrderUsesRestTemplateBuilderBoundToMock() {
        server.expect(requestTo(
                        "https://orders.test/v1/orders/A-101"))
                .andExpect(method(HttpMethod.GET))
                .andRespond(withSuccess(
                        """
                        {"id":"A-101","status":"PAID"}
                        """,
                        MediaType.APPLICATION_JSON));

        OrderPayload result = orders.getOrder("A-101");

        assertEquals("PAID", result.status());
        server.verify();
    }
}
~~~

For a **pre-constructed `RestTemplate`** in plain tests (without `@RestClientTest`), use:

~~~java
RestTemplate template = new RestTemplate();
MockRestServiceServer server =
        MockRestServiceServer.bindTo(template).build();
~~~

Do not confuse `bindTo(RestTemplate)` with `bindTo(RestClient.Builder)`. In particular, after binding, do not replace the request factory with another one if you want the mock to keep intercepting.

## 15. Why Might `@RestClientTest` Fail to Intercept Requests?

When a test attempts to connect to the real Internet or reports "No further requests expected", inspect the builder path.

### 15.1. Client Creates Its Own Builder

Wrong in client bean:

~~~java
@Component
public class BadOrdersClient {
    private final RestClient client =
            RestClient.create("https://orders.partner.example");
}
~~~

The Boot slice cannot bind the mock server by default to a `RestClient` created manually without passing through the customizer-configured builder.

Fix:

~~~java
@Component
public class GoodOrdersClient {
    private final RestClient client;

    GoodOrdersClient(RestClient.Builder builder) {
        this.client = builder
                .baseUrl("https://orders.partner.example")
                .build();
    }
}
~~~

Tests must use a fake host or property override to avoid accidentally calling the real service if mock wiring breaks.

### 15.2. Request Factory Is Overridden

If after the mock binder/customizer attaches the request factory, code continues to call:

~~~java
builder.requestFactory(customRealHttpRequestFactory);
~~~

the mock factory may be replaced by the real request factory. Configuration order is critical. Inside a Boot slice, minimize unnecessary custom configuration and verify the client receives the right builder.

### 15.3. Client Is Built Too Early

If `RestClient` already finished `build()` before another builder was bound, the mock server is not attached to the existing client. Bind before building or let the Boot slice manage the injected builder.

### 15.4. Slice Does Not Load Beans

If `@RestClientTest` selects only one client, collaborators such as a custom token provider or mapper might not be scanned. Solutions:

- Use `@Import(MyMapper.class)` for small, pure real beans.
- Use `@TestConfiguration` to supply fake collaborators.
- Use the mock bean annotation appropriate for your Boot version.
- Do not load the entire `@SpringBootApplication` config just to test one client.

### 15.5. Creating Multiple Clients from Multiple Builders

If a bean builds `RestClient` instances for both Orders and Payments, `@RestClientTest` may need to manage multiple mock servers depending on Boot auto-configuration/customizers. Do not assume a single `MockRestServiceServer` always tracks every client builder. With multiple clients, organize tests per adapter, or configure separate mock customizers/servers per client and verify actual behavior for your Boot version.

## 16. `@RestClientTest` Is Not `@WebMvcTest` or `@SpringBootTest`

| Annotation | Target | Has MVC controller server? | Mocks outbound HTTP client? |
| --- | --- | --- | --- |
| `@RestClientTest` | Outbound Spring blocking clients | No | Yes, per auto-config slice |
| `@WebMvcTest` | Inbound Spring MVC/controllers | MockMvc, typically no real server | Does not auto-bind `RestClient` |
| `@WebFluxTest` | Inbound WebFlux handlers/controllers | WebFlux test slice | Does not mock outbound `WebClient` by default |
| `@SpringBootTest` | Full Spring context | Possibly depending on `webEnvironment` | Only when manually configured with mock/HTTP server |

**Distinguish request direction:**

- `MockMvc` simulates a client calling **into** a Spring MVC controller.
- `MockRestServiceServer` intercepts a Spring client calling **out** to an upstream.
- `MockWebServer`/WireMock acts as a real upstream on loopback.

If an inbound Controller endpoint calls an `OrdersGateway` port, test the controller with `MockMvc` + a fake port; test the outbound adapter separately with `MockRestServiceServer`. Avoid merging all layers into one large test unless it is an important integration contract.

## 17. Testing HTTP Interfaces Backed by `RestClientAdapter`

Spring HTTP Interface allows declaring contracts as interfaces:

~~~java
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;

@HttpExchange("/v1/orders")
public interface OrdersHttpApi {
    @GetExchange("/{id}")
    OrderPayload findById(@PathVariable String id);
}
~~~

In Spring Framework 6.1+, you can create a proxy backed by `RestClient`:

~~~java
import org.springframework.web.client.RestClient;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

RestClient.Builder builder = RestClient.builder()
        .baseUrl("https://orders.test");

MockRestServiceServer server =
        MockRestServiceServer.bindTo(builder).build();

RestClient restClient = builder.build();

OrdersHttpApi api = HttpServiceProxyFactory
        .builderFor(RestClientAdapter.create(restClient))
        .build()
        .createClient(OrdersHttpApi.class);
~~~

Then test it like any `RestClient`:

~~~java
server.expect(requestTo(
                "https://orders.test/v1/orders/A-101"))
        .andExpect(method(HttpMethod.GET))
        .andRespond(withSuccess(
                """
                {"id":"A-101","status":"PAID"}
                """,
                MediaType.APPLICATION_JSON));

OrderPayload result = api.findById("A-101");

assertEquals("A-101", result.id());
server.verify();
~~~

**Key point:** The mock server binds to the underlying `RestClient.Builder`; the HTTP Interface proxy is only an API layer built atop `RestClient`. Do not bind the mock server directly to the interface proxy.

With `WebClientAdapter`/reactive HTTP Interfaces, choose a `WebClient` connector mock or HTTP-loopback test, rather than `bindTo(RestClient.Builder)` for a standalone `WebClient`.

## 18. WebClient: Why Not Use the Same Recipe?

`WebClient` relies on reactive `ExchangeFunction`/`ClientHttpConnector` rather than the blocking `ClientHttpRequestFactory` of `RestClient`/`RestTemplate`.

Consequently:

- `MockRestServiceServer` is not the default tool for Reactor Netty `WebClient`.
- `@RestClientTest` is usually not the appropriate test slice for a WebClient-only component.
- To test request mapping at the reactive layer, you can inject a fake `ExchangeFunction` (unit test).
- To test real HTTP client behavior, use `MockWebServer`/WireMock and a loopback URL.

### 18.1. WebClient Test Example with MockWebServer

~~~java
import static org.junit.jupiter.api.Assertions.*;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.test.StepVerifier;

class ReactiveOrdersClientTest {

    @Test
    void readsOrderViaRealLocalHttpSocket() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();

        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody("""
                            {"id":"A-101","status":"PAID"}
                            """));

            WebClient client = WebClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();

            StepVerifier.create(
                    client.get()
                            .uri("/v1/orders/A-101")
                            .retrieve()
                            .bodyToMono(OrderPayload.class))
                    .assertNext(order ->
                            assertEquals("PAID", order.status()))
                    .verifyComplete();

            assertEquals(1, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
~~~

Requires the corresponding `spring-webflux`, `reactor-test`, and `mockwebserver` dependencies. With Reactor Netty `WebClient`, this test goes over real TCP/HTTP loopback, though it does not test TLS if the server is plain HTTP. To test HTTPS, configure test certificates and a matching truststore.

### 18.2. Fake `ExchangeFunction` When Testing Mapping Only

You can create:

~~~java
import org.springframework.web.reactive.function.client.ClientResponse;
import org.springframework.web.reactive.function.client.ExchangeFunction;
import reactor.core.publisher.Mono;

ExchangeFunction fakeExchange = request -> {
    // Inspect request.method(), request.url(), request.headers().
    return Mono.just(
            ClientResponse.create(
                    org.springframework.http.HttpStatus.OK)
                    .header("Content-Type", "application/json")
                    .body("""
                          {"id":"A-101","status":"PAID"}
                          """)
                    .build());
};

WebClient client = WebClient.builder()
        .exchangeFunction(fakeExchange)
        .build();
~~~

This is a unit-style fake that creates no sockets; it can verify request mapping and response decoding at the `WebClient` level. When network/TLS/pool/streaming behavior is needed, use a loopback test.

## 19. Testing OAuth, Authorization, and Credential Forwarding

A reliable HTTP client must verify that it does not leak credentials.

### 19.1. Testing the Authorization Header in the Right Place

Using a fake token provider:

~~~java
String fakeToken = "test-token-not-real";

server.expect(requestTo(
                "https://orders.test/v1/orders/A-101"))
        .andExpect(header(
                org.springframework.http.HttpHeaders.AUTHORIZATION,
                "Bearer " + fakeToken))
        .andRespond(withSuccess(
                """
                {"id":"A-101","status":"PAID"}
                """,
                MediaType.APPLICATION_JSON));
~~~

The client code must configure auth to send the header before this test can PASS. Never use real tokens in source code or CI logs.

### 19.2. Testing That Tokens Are Not Forwarded to External Hosts

A redirect response or an absolute next-link can point to a different host. `MockRestServiceServer` can assert that the client **does not send** requests outside expected URLs, but it does not exercise the real DNS/redirect mechanics of the underlying engine.

For redirect forwarding/security behavior, use `MockWebServer` with two loopback upstream servers and configure controlled redirect following. Verify `Authorization` is not transferred to the wrong destination.

### 19.3. Testing Client Credentials Token Flow Separately

If the client calls a token endpoint before calling the Orders API, tests must separate the two dependencies:

- OAuth token provider/client.
- Orders business API.

Prefer faking the token provider for Orders adapter tests; test token refresh/caching separately. Do not share one mock server and accidentally treat a token response as an Orders response.

## 20. Mock Server Expectations for Pagination and Retries

Clients making multi-page requests must verify ordering/limits per contract.

### 20.1. Cursor Chain

~~~java
server.expect(requestTo(
                "https://orders.test/v1/orders?limit=2"))
        .andRespond(withSuccess(
                """
                {"items":[{"id":"A-1"}],"nextCursor":"cursor-X"}
                """,
                MediaType.APPLICATION_JSON));

server.expect(requestTo(
                "https://orders.test/v1/orders?limit=2&cursor=cursor-X"))
        .andRespond(withSuccess(
                """
                {"items":[{"id":"A-2"}],"nextCursor":null}
                """,
                MediaType.APPLICATION_JSON));
~~~

Tests must assert that the client uses `nextCursor` from the previous response, stops when null, and does not send a third request. Do not assume page counts when the API cursor is opaque.

### 20.2. Concurrency and Ordering

`MockRestServiceServer` can compare request counts, but it is not a reliable tool for measuring peak active TCP requests or connection pooling. Use a `MockWebServer` custom `Dispatcher`/latches or an instrumented local HTTP server to test:

- concurrency <= configured maximum;
- not scheduling infinite pages;
- responses completing out of order;
- real cancellation/timeouts;
- pool pending waits and connection reuse.

## 21. Mock vs. Fake vs. Stub vs. Contract Test

These terms are often conflated:

| Name | Meaning in this lesson | Example |
| --- | --- | --- |
| Fake | Simple working implementation replacing an external system | In-memory `OrdersGateway` |
| Stub | Returns canned data | `MockRestServiceServer` `withSuccess` JSON |
| Mock/expectation | Verifies interactions are right | `requestTo`, `method`, `header`, `verify` |
| Contract test | Proves both request and response interpretation per contract | Adapter tests for 2xx/4xx/5xx |
| Integration test | Checks multiple real components working together | `RestClient` + real HTTP socket + TLS |
| End-to-end test | Complete workflow in a controlled environment | User action → service → partner sandbox |

A `MockRestServiceServer` test can both stub responses and assert requests. That **does not prove** the production upstream adheres to the contract; provider API contracts/Pact or staging verification are needed when required by the partnership.

## 22. Recommended Test Suite Structure

In a large project, separate tests by purpose:

~~~text
src/test/java/com/example/orders/
├── application/
│   └── ApproveOrderServiceTest.java
│       # Fake OrdersGateway, no Spring HTTP
├── adapter/out/partner/
│   ├── OrdersRemoteClientTest.java
│   │   # @RestClientTest + MockRestServiceServer
│   ├── RestClientOrdersAdapterTest.java
│   │   # Manually bind mock to RestClient.Builder
│   ├── JdkOrdersAdapterTest.java
│   │   # MockWebServer: JDK client does not use Spring request factory
│   └── WebClientOrdersAdapterTest.java
│       # MockWebServer + StepVerifier
└── integration/
    ├── PartnerTlsIntegrationTest.java
    │   # HTTPS loopback: CA, SAN, hostname verification
    └── PartnerResilienceIntegrationTest.java
        # Timeout, retry, pool, proxy/cancellation
~~~

Choose the tool based on the **actual transport in use**. If the adapter is JDK `HttpClient`, `MockRestServiceServer` will not intercept JDK client requests. If the adapter is `RestClient` with an Apache HC5 request factory, binding `MockRestServiceServer` replaces the request factory in tests and does not exercise Apache's real pool.

## 23. Lifecycle Management Rules in Tests

- Register expectations before calling the client.
- Call `verify()` after the action completes.
- Create fresh mock servers/clients per test method for isolated unit-style tests.
- Do not share mutable expectations across parallel tests.
- If the client has async/reactive execution, await publisher/future completion before calling `verify`.
- With `MockWebServer`, call `shutdown()` in `finally`/`@AfterEach`.
- Do not use the real network or public domains to test request mapping.
- Keep fake credentials explicit and never log sensitive payloads.
- For error mapping, assert exception types and safe metadata rather than depending on stack trace formatting.
- For retries, assert attempt count and respect deadline/backoff policies.
- If using custom response creators, do not reuse mutable response state that introduces test-order dependencies.

### 23.1. Caution with Parallel Test Execution

`MockRestServiceServer` manages expectations/state. When multiple test methods run in parallel sharing the same mock instance, a request from test A can match test B's expectation or cause "No further requests expected". Use isolated clients/contexts or disable parallelism for that group.

### 23.2. Checking `@RestClientTest` Context Caching

Spring Test can cache `ApplicationContext` across test classes with similar configurations. Never store mutable static state/expectations in singleton beans without resetting. The simplest approach is to declare expectations per method, use the `@RestClientTest` slice, and let test support manage the server. Use `@DirtiesContext` only when you truly mutate context state that is hard to reset; overusing it slows down tests significantly.

## 24. Common Testing Errors and How to Fix Them

| Symptom | Common cause | Fix |
| --- | --- | --- |
| Test attempts to connect to real `orders.partner.example` | Client did not use the bound builder | Inject `RestClient.Builder`, bind before build |
| `No further requests expected` | Code sent more requests than expectations | Check retries, redirects, token calls, pagination |
| Expected URL differs from actual URL | `baseUrl`/path/query encoding differs | Assert raw path/query per contract |
| Header mismatch | Wrong `Accept`/`Authorization`/`Idempotency-Key` | Inspect interceptors, header scope |
| JSON body mismatch | Different field name/encoding/converter | Test DTO serializer and `content().json` |
| `404` mapped to `500` | Error mapping does not distinguish statuses | Test port outcome explicitly |
| `@RestClientTest` reports missing bean | Slice loads only selected beans | `@Import`/`@TestConfiguration`/mock collaborator |
| `MockRestServiceServer` does not intercept `WebClient` | Different transport abstraction | Use fake `ExchangeFunction`/`MockWebServer` |
| `MockRestServiceServer` does not intercept JDK `HttpClient` | Not a Spring `ClientHttpRequestFactory` | Use `MockWebServer` |
| Timeout test PASSES yet production fails | `withException` is not a real timeout | Test socket behavior via local server |
| Runtime `SSLContext` behavior untested | Mock does not run TLS | HTTPS loopback + test CA |
| CI flaky under parallel runs | Shared mock expectations/context | Isolate mock per test |
| Tests too slow | Loading full application context unnecessarily | Use `@RestClientTest` or plain tests |
| Test response fails to parse | Missing JSON converter/classpath dependency | Check Jackson/dependencies |
| Non-deterministic retry tests | Uncontrolled backoff/scheduler | Inject retry policy/clock, assert attempts |

## 25. Production-Ready Testing Checklist

- [ ] Identify the real HTTP client: `RestTemplate`, `RestClient`, `WebClient`, JDK, Feign, or Apache.
- [ ] Use `MockRestServiceServer` only when requests go through a matching Spring request factory.
- [ ] For `RestClient`, bind mock to the exact builder **before** building.
- [ ] For `RestTemplate`, bind to the exact `RestTemplate` instance.
- [ ] `@RestClientTest` selects the right client bean and uses the auto-configured builder.
- [ ] No stray `RestClient.create`/new builders inside code under slice test.
- [ ] Tests verify GET URL, method, `Accept`, and response decoding.
- [ ] Tests verify POST JSON body, `Content-Type`, and `Idempotency-Key`.
- [ ] Tests cover statuses 200/201/204/404/401/403/409/422/429/503 per contract.
- [ ] Tests cover invalid JSON/schema and missing required fields.
- [ ] Tests cover transport `IOException` mapping and unknown outcomes for side-effect calls.
- [ ] Tests cover retry counts, bounded attempts, and no-retry cases.
- [ ] Tests verify properly scoped authentication headers without logging tokens.
- [ ] Tests cover path/query encoding, cursor pagination, and appropriate redirect policies.
- [ ] `server.verify()` is called after the action completes.
- [ ] Mutable mock expectations are not reused across tests.
- [ ] Understand that `MockRestServiceServer` does not exercise TCP/TLS/proxy/HTTP/2/pool.
- [ ] `MockWebServer`/WireMock tests exist for network, TLS, timeouts, streaming/cancellation where needed.
- [ ] Unit tests use fake outbound ports so business logic stays independent of HTTP.
- [ ] Shared adapter contract tests exist if migrating between `RestClient`, JDK, or `WebClient`.
- [ ] CI environment does not require calling public partner endpoints for request-contract tests.
- [ ] Test results are independent of wall-clock time, randomness, or public networks.

## 26. Comprehensive Practice Exercise

Build an Orders integration client for the fake upstream `https://orders.test`. The client supports GET by ID and POST to create an order; it requires stable application errors and an idempotency key.

1. Create a `RestClient.Builder`, bind `MockRestServiceServer`, and build the client.
2. Write a GET 200 test verifying URL, method, `Accept`, and DTO decoding.
3. Write a POST 201 test verifying `Content-Type`, JSON body, and idempotency key.
4. Write a 404 test and decide whether to return `Optional.empty()` or a domain not-found exception per port contract.
5. Write 401/403 tests ensuring they do not turn into retryable unavailable errors.
6. Write a 429 test with `Retry-After` in seconds; check mapping/metadata.
7. Write a 503-then-200 test for GET with bounded retry; assert request count.
8. Verify POST timeout/unknown outcome does not auto-retry if the partner does not support idempotency.
9. Simulate malformed 200 JSON; assert protocol/decoding error.
10. Convert the client into a `@Component` receiving `RestClient.Builder` and base URL from properties.
11. Write a `@RestClientTest` slice injecting the client and `MockRestServiceServer`.
12. Try switching to `RestClient.create()` inside the bean; observe why mock binding fails and fix it back.
13. Create a legacy `RestTemplate` client using `RestTemplateBuilder`; write its `@RestClientTest`.
14. Create an HTTP Interface proxy via `RestClientAdapter`; bind the mock to the underlying builder and test `@GetExchange`.
15. Create a `WebClient` client and `MockWebServer` test, calling `verifyComplete` with `StepVerifier`.
16. Simulate socket delay/disconnect with `MockWebServer`, comparing against `withException`.
17. Create an HTTPS `MockWebServer` with a test CA/SAN and verify hostname verification remains enabled.
18. Write a fake `OrdersGateway` for application service tests; use no Spring HTTP in business tests.
19. Write shared contract tests for both `RestClient` and JDK `HttpClient` adapters; compare error mapping.
20. Write a test coverage table describing which questions need mocks and which need socket/TLS integration tests.

### Self-Check Questions

**1.** Does `MockRestServiceServer` open a real HTTP socket?  
**Answer:** No. It provides a mock request factory/response at the Spring client boundary.

**2.** For `RestClient`, where should `MockRestServiceServer` be bound?  
**Answer:** To the `RestClient.Builder` used to build the `RestClient` under test, bound before `build()`.

**3.** For `RestTemplate`, what do you bind to?  
**Answer:** To the `RestTemplate` instance itself that goes through Spring's `ClientHttpRequestFactory`.

**4.** How does `@RestClientTest` differ from `@SpringBootTest`?  
**Answer:** `@RestClientTest` loads only the client/JSON/mock HTTP slice rather than the full application context.

**5.** Does `@RestClientTest` automatically mock every `WebClient`?  
**Answer:** No. `WebClient` uses a reactive connector; use a fake `ExchangeFunction` or `MockWebServer`.

**6.** Why must you call `server.verify()`?  
**Answer:** To verify that expectations were satisfied, especially expected call counts.

**7.** Does `withException(IOException)` prove a real TLS timeout?  
**Answer:** No. It is a simulated I/O failure with no real socket or TLS handshake.

**8.** Should you compare raw JSON strings when field order does not matter?  
**Answer:** Not needed. `content().json(...)` lets you compare JSON structurally.

**9.** If a client uses `RestClient.create()` instead of the Boot-injected builder, how can `@RestClientTest` fail?  
**Answer:** The mock server fails to intercept requests and the client may attempt a real network call.

**10.** When should you use `MockWebServer` instead of `MockRestServiceServer`?  
**Answer:** When you need a real HTTP engine/socket, `WebClient`, TLS, proxy, connection pool, streaming, cancellation, or network timing.

> **Takeaway:** `MockRestServiceServer` tests the **request/response contract** of Spring `RestClient`/`RestTemplate`; `@RestClientTest` provides the Boot slice for client and JSON configuration. Bind the right builder/instance, verify method/URL/headers/JSON/status, and always call `verify()`. To test **WebClient, TLS, proxy, timeouts, pooling, or HTTP streaming**, use a local HTTP server with real transport and add tests at the integration layer.
