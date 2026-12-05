# Configuring Web Clients and Mock Servers

An `@ApplicationModuleTest` can prove that the `orders` module calls `PaymentGateway.authorize(...)` with the right arguments by using Mockito. Yet that check **never sends a single HTTP request**. If the real adapter uses the wrong URL, wrong JSON field, forgets the idempotency header, or mishandles HTTP 422/503, the interface-mocked test can still pass.

To properly verify the **outbound HTTP boundary**, you must keep the web client/adapter **real** and replace the **external server** with a mock server capable of accepting requests over a socket, returning scenario-specific responses, and recording requests. This lesson focuses on **configuring web clients and mock servers in tests**, not replacing entire business flows with Mockito or testing inbound MVC controllers.

This lesson belongs to the **Test configuration** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**: verifying architectural boundaries with `ApplicationModules`, practicing `@ApplicationModuleTest`, event/database/integration testing, and CI quality gates. The focus is on the **HTTP contract at outbound ports**, feeding dynamic endpoints into the Spring context, error/timeout handling, and identifying the exact assurance each test provides.

## 1. The Problem and Success Criteria

Suppose the `orders` module calls the public API `payments.PaymentGateway`, while the `payments` module owns the `HttpPaymentGateway` adapter using `RestClient` to send requests to a payment provider.

A valuable HTTP adapter test must prove **at minimum**:

| Contract to protect | Focused assertion |
| --- | --- |
| Right endpoint/method | `POST /v1/authorizations`, not `GET` or another path |
| Right request format | JSON contains `orderId` and `amountCents` with accurate types |
| Idempotency | `Idempotency-Key` header uses the same order ID across retries |
| Right response parsing | JSON `approved`/`providerReference` maps to the API result |
| 4xx/5xx errors | Does not return a false success when the provider returns 422/503 |
| Network/timeouts | Client handles connection failures or slow responses per policy |
| Test isolation | Never calls production endpoints; each test uses controlled server/data |
| Module architecture | `orders` uses only `payments`'s API; `verify()` runs independently |

**Outputs of this lesson:** an `@ApplicationModuleTest` using a real mock HTTP server on a dynamic localhost port, a lightweight slice test with `MockRestServiceServer`, a `WebClient` example, and a test flowing from `orders` through real `payments` to compare isolated adapter tests against cross-module integration.

## 2. Choosing the Right Tool: Mock at Which Layer?

| Option | Real HTTP request? | What stays real? | Suitable goal |
| --- | --- | --- | --- |
| `@MockitoBean PaymentGateway` | **No** | Service calling the gateway | Testing `orders` validation/flow |
| `MockRestServiceServer` | **Not over socket** | `RestClient`/`RestTemplate` + request-building code + message conversion | Lightweight adapter test, request/response expectations |
| OkHttp `MockWebServer` | **Yes, over loopback HTTP** | Adapter, HTTP transport, and active Jackson/config | Client contract, status, headers, body, timeouts/network |
| WireMock | **Yes, over HTTP** | Same as MockWebServer, plus rich mappings/scenarios/stubbing | Multiple endpoints or stateful contracts |
| `WebTestClient.bindToController(...)` | **No network server** | Controller/server-side handler | Testing **inbound HTTP**, not replacing upstream providers |
| `WebTestClient.bindToServer()` | **Yes** | HTTP client calling a running server | Testing inbound APIs on a random port |
| Real staging provider | **Yes, external network** | Real adapter and provider | Dedicated contract/integration, requires safety/credentials |

Spring Framework documentation recommends a mock web server for HTTP client tests **requiring real transport behavior**; `MockRestServiceServer` remains useful for fast tests because it intercepts requests via a mocked `ClientHttpRequestFactory`.

### An easily confused two-way boundary

```mermaid
flowchart LR
    A["External HTTP caller"] -->|"Inbound"| C["OrderController"]
    C --> S["orders service"]
    S --> P["PaymentGateway (payments API)"]
    P --> H["REAL RestClient HttpPaymentGateway"]
    H -->|"Outbound HTTP"| M["MockWebServer simulating provider"]
```

`MockMvc` and `WebTestClient` typically serve **inbound controllers**. In this lesson, the mock server sits **on the partner side that the web client calls**. Even though both are "HTTP tests," the two directions carry different contracts.

## 3. Minimal Module Structure Keeping Only What the Example Needs

```text
src/main/java/com/acme/shop/
├── ShopApplication.java
├── orders/
│   ├── OrderOperations.java
│   └── internal/DefaultOrderOperations.java
└── payments/
    ├── PaymentGateway.java               # public API for orders
    └── internal/HttpPaymentGateway.java  # real outbound adapter

src/main/resources/application.yml

src/test/java/com/acme/shop/
├── ArchitectureVerificationTest.java
├── payments/
│   ├── PaymentHttpModuleTest.java
│   └── internal/HttpPaymentGatewaySliceTest.java
└── orders/
    ├── OrdersWithMockPaymentTest.java
    └── OrdersPaymentIntegrationTest.java
```

`ShopApplication` class in the root package:

```java
// src/main/java/com/acme/shop/ShopApplication.java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
}
```

The `orders` module depends on the **interface in `payments`'s base package**, knowing nothing about `payments.internal.HttpPaymentGateway`. In the standard closed module model, the Java dependency `orders → payments` is verified independently of HTTP networking.

```mermaid
flowchart LR
    O["orders module"] -->|"PaymentGateway API"| P["payments module"]
    P -->|"Outbound HTTP"| S["External provider"]
```

The HTTP provider is **not an application module inside the JVM**. `ApplicationModules.verify()` checks the Java edge, while HTTP integration tests check the protocol with the provider.

## 4. Public Contract: Do Not Let orders Use RestClient Directly

```java
// src/main/java/com/acme/shop/payments/PaymentGateway.java
package com.acme.shop.payments;

import java.util.UUID;

public interface PaymentGateway {

    Authorization authorize(UUID orderId, int amountCents);

    record Authorization(boolean approved, String providerReference) {
    }
}
```

This contract speaks about **payment authorization** in the smallest currency unit (`amountCents`), without mentioning URLs, JSON DTOs, or HTTP status codes. Other modules import only `PaymentGateway`, allowing the adapter to swap providers without leaking infrastructure details.

**Do not confuse:** the interface enables mocking in `orders` tests, yet to verify JSON/HTTP you must separately test `payments`'s real adapter.

## 5. Real Adapter: Request, Response, HTTP Errors

The example uses **Spring Boot 3.4/3.5, Spring Framework 6.2+, Java 17+**, and `RestClient`. Projects on newer lines may need compatible import/dependency updates.

```java
// src/main/java/com/acme/shop/payments/internal/HttpPaymentGateway.java
package com.acme.shop.payments.internal;

import com.acme.shop.payments.PaymentGateway;
import java.util.UUID;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
class HttpPaymentGateway implements PaymentGateway {

    private final RestClient client;

    HttpPaymentGateway(
            RestClient.Builder builder,
            @Value("${partners.payment.base-url}") String baseUrl
    ) {
        this.client = builder.baseUrl(baseUrl).build();
    }

    @Override
    public Authorization authorize(UUID orderId, int amountCents) {
        if (orderId == null || amountCents <= 0) {
            throw new IllegalArgumentException("Invalid payment request");
        }

        ProviderResponse response = client.post()
                .uri("/v1/authorizations")
                .contentType(MediaType.APPLICATION_JSON)
                .header("Idempotency-Key", orderId.toString())
                .body(new ProviderRequest(orderId, amountCents))
                .retrieve()
                .body(ProviderResponse.class);

        if (response == null) {
            throw new IllegalStateException(
                    "Provider returned empty response body");
        }

        return new Authorization(
                response.approved(), response.providerReference());
    }

    // Private DTO of the adapter, NOT a cross-module public API.
    public record ProviderRequest(UUID orderId, int amountCents) {
    }

    public record ProviderResponse(
            boolean approved, String providerReference) {
    }
}
```

**Intentional explanation:**

1. `RestClient.Builder` comes from Spring Boot auto-configuration when matching web starters/dependencies are present.
2. `partners.payment.base-url` is read **when the adapter bean is instantiated**; tests must supply the mock server URL **before that moment**.
3. The HTTP method and URI path are tested against a real server: `POST /v1/authorizations`.
4. The `Idempotency-Key` header uses `orderId`, remaining constant across valid retries.
5. `RestClient.retrieve()` throws matching exceptions for HTTP 4xx/5xx by default; it **does not automatically return `Authorization(false, ...)`** on HTTP 422.
6. The adapter's DTOs must not be imported directly by the `orders` module.

### A minimal production configuration

```yaml
# src/main/resources/application.yml
partners:
  payment:
    base-url: https://payments.example.invalid
```

`example.invalid` is an illustrative domain not used for real payments. In production, supply the URL via secure deployment configuration. In adapter tests, a dynamic property source overrides `partners.payment.base-url` to point at the mock HTTP server.

### Do not equate HTTP 2xx with business success

A provider can return 200 with `{"approved":false,...}` — that is a **business decline over a successful HTTP transport**. Conversely, HTTP 422 can signal an invalid request; HTTP 429/503 typically relate to retries/throttling. Test both **status** and **business payload** instead of collapsing them into a single boolean.

## 6. MockWebServer Is a Real Server, Not a Mock Bean

OkHttp `MockWebServer` provides an HTTP server listening on loopback with a dynamically assigned port:

- `enqueue(MockResponse)` queues the response for the next request.
- `takeRequest(timeout, unit)` retrieves the real request sent by the adapter.
- `RecordedRequest` lets you inspect method, path, headers, and body.
- `MockResponse` can simulate status codes, headers, bodies, delays, or transport-level connection faults.
- `start()/shutdown()` is a lifecycle that must be managed cleanly.

Typical test dependencies for an OkHttp 4.x baseline:

```groovy
// Gradle snippet; use BOM/version management appropriate for your project.
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
    testImplementation 'com.squareup.okhttp3:mockwebserver:4.12.0'
}
```

This is a **dependency fragment**, not a complete build. Artifact names/APIs changed in some OkHttp 5.x lines; the illustrations use `okhttp3.mockwebserver.MockWebServer`/`MockResponse` from OkHttp 4.12.0.

### Avoiding two bootstrap pitfalls

**Pitfall 1 – querying the port too early:** `server.url("/")` should not be resolved before the server starts.

**Pitfall 2 – starting in @BeforeAll while the context needs the URL earlier:** when Spring Test initializes the `ApplicationContext`, the adapter may read the property before JUnit's `@BeforeAll` callback runs, depending on lifecycle. A static `@DynamicPropertySource` only registers a supplier; it **does not start the HTTP server itself**.

With Spring Framework 6.2+, a clean solution is letting **Spring manage `MockWebServer` as a bean** and using a **`DynamicPropertyRegistrar` bean** to register the URL right before regular singleton pre-instantiation.

## 7. Test Configuration: MockWebServer Bean + DynamicPropertyRegistrar

A nested `@TestConfiguration` creates the server and registers the property:

```java
// Declarations placed inside the test class in section 8.
@TestConfiguration(proxyBeanMethods = false)
static class WebStubFixture {

    @Bean(initMethod = "start", destroyMethod = "shutdown")
    MockWebServer paymentStub() {
        return new MockWebServer();
    }

    @Bean
    DynamicPropertyRegistrar paymentBaseUrl(MockWebServer paymentStub) {
        return registry -> registry.add(
                "partners.payment.base-url",
                () -> paymentStub.url("/").toString());
    }
}
```

Required imports:

```java
import okhttp3.mockwebserver.MockWebServer;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.test.context.DynamicPropertyRegistrar;
```

**Why is this ordering safer?**

1. Spring TestContext detects the `DynamicPropertyRegistrar` bean and initializes it **early**.
2. To create the registrar, Spring resolves its `MockWebServer` dependency; the server bean is instantiated and `initMethod="start"` runs.
3. The registrar registers a supplier returning the URL of the **already-started** server.
4. When Spring creates `HttpPaymentGateway`, `@Value("${partners.payment.base-url}")` receives the test URL with the real port.
5. When Spring closes the context, `destroyMethod="shutdown"` stops the server.

**Notable detail:** because the server is a **bean tied to the Spring context lifecycle**, it is not shut down at the end of a JUnit test class while the context remains cached, unlike a server stopped manually in `@AfterAll`. This avoids certain stale-endpoint bugs when caches are reused; you must still manage request/response queues between tests.

`DynamicPropertyRegistrar` was added in **Spring Framework 6.2**. On older stacks, use a static server started early with `@DynamicPropertySource`, or a JUnit extension/mock server infrastructure with a compatible lifecycle. Do not copy the registrar class onto versions lacking that API.

## 8. Complete @ApplicationModuleTest: Real RestClient + HTTP Stub

Place the test in `com.acme.shop.payments` so Spring Modulith bootstraps the **`payments` module in `STANDALONE`**. That instantiates the real production `HttpPaymentGateway`; only the **partner HTTP server** is simulated.

```java
// src/test/java/com/acme/shop/payments/PaymentHttpModuleTest.java
package com.acme.shop.payments;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.DynamicPropertyRegistrar;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.HttpServerErrorException;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@ApplicationModuleTest
@Import(PaymentHttpModuleTest.WebStubFixture.class)
class PaymentHttpModuleTest {

    @Autowired
    PaymentGateway payments;

    @Autowired
    MockWebServer paymentStub;

    @Autowired
    ObjectMapper objectMapper;

    @TestConfiguration(proxyBeanMethods = false)
    static class WebStubFixture {

        @Bean(initMethod = "start", destroyMethod = "shutdown")
        MockWebServer paymentStub() {
            return new MockWebServer();
        }

        @Bean
        DynamicPropertyRegistrar paymentBaseUrl(MockWebServer paymentStub) {
            return registry -> registry.add(
                    "partners.payment.base-url",
                    () -> paymentStub.url("/").toString());
        }
    }

    @Test
    void sendsCorrectRequestAndParsesSuccessfulResponse()
            throws Exception {

        UUID orderId = UUID.fromString(
                "00000000-0000-0000-0000-000000000042");

        paymentStub.enqueue(new MockResponse()
                .setResponseCode(200)
                .addHeader("Content-Type", "application/json")
                .setBody("""
                        {
                          "approved": true,
                          "providerReference": "PAY-42"
                        }
                        """));

        PaymentGateway.Authorization result =
                payments.authorize(orderId, 12_500);

        assertThat(result.approved()).isTrue();
        assertThat(result.providerReference()).isEqualTo("PAY-42");

        RecordedRequest request =
                paymentStub.takeRequest(2, TimeUnit.SECONDS);

        assertThat(request).isNotNull();
        assertThat(request.getMethod()).isEqualTo("POST");
        assertThat(request.getPath())
                .isEqualTo("/v1/authorizations");
        assertThat(request.getHeader("Idempotency-Key"))
                .isEqualTo(orderId.toString());
        assertThat(request.getHeader("Content-Type"))
                .contains("application/json");

        JsonNode body =
                objectMapper.readTree(request.getBody().readUtf8());
        assertThat(body.path("orderId").asText())
                .isEqualTo(orderId.toString());
        assertThat(body.path("amountCents").asInt())
                .isEqualTo(12_500);
    }

    @Test
    void keepsBusinessRejectionDifferentFromTransportFailure()
            throws Exception {

        UUID orderId = UUID.randomUUID();
        paymentStub.enqueue(new MockResponse()
                .setResponseCode(200)
                .addHeader("Content-Type", "application/json")
                .setBody("""
                        {
                          "approved": false,
                          "providerReference": "DECLINED"
                        }
                        """));

        PaymentGateway.Authorization result =
                payments.authorize(orderId, 1_000);

        assertThat(result.approved()).isFalse();
        assertThat(result.providerReference()).isEqualTo("DECLINED");
        assertThat(paymentStub.takeRequest(2, TimeUnit.SECONDS))
                .isNotNull();
    }

    @Test
    void propagatesHttp422InsteadOfPretendingSuccess()
            throws Exception {

        paymentStub.enqueue(new MockResponse()
                .setResponseCode(422)
                .addHeader("Content-Type", "application/json")
                .setBody("""
                        {"code": "INVALID_AMOUNT"}
                        """));

        assertThatThrownBy(() ->
                payments.authorize(UUID.randomUUID(), 200))
                .isInstanceOf(
                        HttpClientErrorException.UnprocessableEntity.class);

        assertThat(paymentStub.takeRequest(2, TimeUnit.SECONDS))
                .isNotNull();
    }

    @Test
    void propagatesHttp503InsteadOfPretendingSuccess()
            throws Exception {

        paymentStub.enqueue(new MockResponse()
                .setResponseCode(503)
                .addHeader("Content-Type", "application/json")
                .setBody("""
                        {"code": "TEMPORARILY_UNAVAILABLE"}
                        """));

        assertThatThrownBy(() ->
                payments.authorize(UUID.randomUUID(), 200))
                .isInstanceOf(
                        HttpServerErrorException.ServiceUnavailable.class);

        assertThat(paymentStub.takeRequest(2, TimeUnit.SECONDS))
                .isNotNull();
    }
}
```

### What does this test actually protect?

1. The **real adapter** is instantiated by Spring from `payments`'s `@Component`.
2. `MockWebServer` **listens for HTTP over a socket on a dynamic port**, unlike a Mockito bean.
3. `DynamicPropertyRegistrar` registers the URL **before** the adapter builds `RestClient`.
4. Jackson actually **serializes the request body** and **deserializes the response body**.
5. `RecordedRequest` verifies the exact method/path/headers/payload sent over HTTP.
6. HTTP 200 with `approved=false` stays distinct from HTTP 422/503; the test never conflates business rejection with transport errors.

Tests in this class share the response/request queues of the **same server bean**, so they must not run concurrently on the same context. Each method here enqueues **one response, sends one request, and drains one request from the queue**; in real projects, add resets/isolation if tests issue multiple requests, retry, or share contexts.

### What remains unproven

The example does not test the production server, verify real provider TLS/credentials, prove retries/timeouts, or test `orders` transactions. Nor does it **replace** `ApplicationModules.verify()` package/module verification.

## 9. Testing Errors by Category: 422, 429, 503, and Network

Most adapters should not let raw HTTP client exceptions leak into the public API between modules. Yet you **must define the policy first**, rather than turning every failure into "payment declined."

| Situation | Typical meaning | Recommended adapter handling | What tests should assert |
| --- | --- | --- | --- |
| 200 + `approved=false` | Provider reports a business decline | Return `Authorization(false, ...)` or domain result | Body maps properly; no HTTP exception thrown |
| 422 | Request invalid per contract | Domain validation/integration error; usually do not retry blindly | Status/error body mapped per policy |
| 401/403 | Wrong API key or permissions | Report config/security error; do not treat as business decline | No infinite retries |
| 429 | Rate limited | Transient error; honor `Retry-After` if contracted | Bounded retry/backoff |
| 503 | Provider unavailable | Transient error; controlled circuit breaker/backoff | Never return a false success |
| Connection refused | Cannot connect | Infrastructure failure; unknown whether provider processed | Observable error without silent crash |
| Read timeout | Slow response | Deadline exceeded; idempotency on retry | Timeout duration per config |
| 200 with missing/wrong JSON types | Contract/schema drift | Protocol/serialization error | Does not mis-map into a valid object |

In the `HttpPaymentGateway` example, `retrieve()` uses the default behavior of throwing 4xx/5xx exceptions. To keep `orders` unaware of specific HTTP exceptions, map them in the adapter:

```java
// Illustrative snippet inside the adapter's client.post().retrieve() chain.
.onStatus(status -> status.value() == 422,
        (request, response) -> {
            throw new PaymentRejectedRequestException(
                    "Provider rejected request");
        })
.onStatus(status -> status.value() == 429
                || status.is5xxServerError(),
        (request, response) -> {
            throw new PaymentTemporarilyUnavailableException(
                    "Provider temporarily unable to process");
        })
```

`PaymentRejectedRequestException` and `PaymentTemporarilyUnavailableException` above are **project-defined domain types**, not Spring APIs. Decide whether they belong to `payments`'s public contract or get translated into a return result. Do not paste this snippet into the main example while still asserting the original 422/503 exceptions: **test expectations must match the new policy**.

### Warning about retrying payment POSTs

A POST may have already been processed even though the response was lost. Retrying without a **stable idempotency key** can cause the provider to charge twice. The example attached the header from `orderId`; verify the same key is preserved across all retries, configure bounded backoff/attempt limits, and align with the provider's real contract. A stub server returning 503 then 200 only proves **the client retried**, not that the production provider deduplicates transactions.

## 10. Simulating Timeouts and Connection Faults Properly

`MockWebServer` can delay responses or close connections. Example test fragment:

```java
// Response body delayed by two seconds:
paymentStub.enqueue(new MockResponse()
        .setResponseCode(200)
        .setBodyDelay(2, TimeUnit.SECONDS)
        .addHeader("Content-Type", "application/json")
        .setBody("""
                {"approved": true, "providerReference": "SLOW-1"}
                """));

// Adapter must be configured with read/response timeout shorter than the delay.
// When calling authorize(...), assert the exception matching the HTTP client.
```

### Critical requirement skipped in many tutorials

If the web client **has no response/read timeout configured**, delaying two seconds may simply make the test slow and then succeed — proving nothing about timeout handling.

With `RestClient`, configure the HTTP request factory and timeouts in **production client configuration**, then have tests use **the exact same configuration mechanism**. Example using JDK `SimpleClientHttpRequestFactory`:

```java
// Configuration fragment, not an automatic replacement for the bean in section 5.
SimpleClientHttpRequestFactory factory =
        new SimpleClientHttpRequestFactory();
factory.setConnectTimeout(500);
factory.setReadTimeout(800);

RestClient client = RestClient.builder()
        .requestFactory(factory)
        .baseUrl("http://localhost:12345")
        .build();
```

Imports: `org.springframework.http.client.SimpleClientHttpRequestFactory`, `org.springframework.web.client.RestClient`. The snippet only illustrates **configuring timeouts on a specific request factory**; swapping in a different request factory in tests than production means the test may no longer reflect the real client your app uses.

**Better design:** inject timeout settings (`Duration`) or a dedicated `RestClient.Builder` for the adapter, and test it with a mock HTTP server simulating matching response delays/connection faults. Never use `Thread.sleep(...)` inside test code to fake client timeouts.

### Do not set timeouts too close to CI variance

If the timeout is 800 ms, the test delay should be clearly larger (e.g., 2 s), yet assertions should not expect the measured elapsed milliseconds to **equal 800 exactly**. Schedulers, CI load, and TCP stacks fluctuate. Assert the **error type** and a reasonable upper bound, while setting an outer test timeout to prevent infinite hangs.

### Fault injection must match the target level

| Fault | Mock server mechanism | Bug you want to catch |
| --- | --- | --- |
| 503 + body | `MockResponse.setResponseCode(503)` | HTTP error mapping |
| Slow body | `setBodyDelay(...)` | Read/response timeouts |
| Closed socket | `SocketPolicy` or controlled server shutdown | Transport error paths |
| Malformed JSON | `Content-Type: application/json` response with invalid body | Deserialization/contract drift |
| Two consecutive responses 503 → 200 | Enqueue in order | Retry count and unchanging idempotency key |

**Do not infer "server down" from a test returning HTTP 503**: that case still has a valid TCP connection and HTTP response. Connection refused/reset, DNS failures, and TLS errors are distinct scenarios.

## 11. Fast Slice Tests with MockRestServiceServer

When you only want to verify **how `RestClient` builds requests and parses responses** without needing a real TCP socket yet, Spring Boot `@RestClientTest` and Spring Framework `MockRestServiceServer` offer a lightweight choice.

Example inside the package containing the adapter:

```java
// src/test/java/com/acme/shop/payments/internal/HttpPaymentGatewaySliceTest.java
package com.acme.shop.payments.internal;

import com.acme.shop.payments.PaymentGateway;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.client.RestClientTest;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.web.client.MockRestServiceServer;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.header;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

@RestClientTest(HttpPaymentGateway.class)
@TestPropertySource(properties =
        "partners.payment.base-url=https://payments.example.invalid")
class HttpPaymentGatewaySliceTest {

    @Autowired
    PaymentGateway payments;

    @Autowired
    MockRestServiceServer server;

    @Test
    void sendsExpectedRestClientRequestWithoutSocket() {
        UUID id = UUID.fromString(
                "00000000-0000-0000-0000-000000000043");

        server.expect(requestTo(
                "https://payments.example.invalid/v1/authorizations"))
                .andExpect(method(HttpMethod.POST))
                .andExpect(header(
                        "Idempotency-Key", id.toString()))
                .andRespond(withSuccess(
                        """
                        {"approved":true,"providerReference":"PAY-43"}
                        """,
                        MediaType.APPLICATION_JSON));

        PaymentGateway.Authorization result =
                payments.authorize(id, 1_000);

        assertThat(result.providerReference()).isEqualTo("PAY-43");
        server.verify();
    }
}
```

### The decisive difference

`MockRestServiceServer` **does not listen on an HTTP port**. It attaches a mock request factory to `RestClient.Builder` (or `RestTemplate`) to verify requests in-process. It catches path/header/body and JSON mapping bugs, yet **does not simulate real socket-level TCP connection resets, SSL handshakes, or timeouts**.

With `@RestClientTest`, Spring Boot auto-configures `MockRestServiceServer` and `RestClient.Builder` for the test slice. This differs from `@ApplicationModuleTest`: the test slice loads only related client beans, **without guaranteeing the entire `payments` module bootstraps or verifying module boundaries**.

**Two pitfalls when using MockRestServiceServer:**

1. You must bind the mock server to **the exact builder/client used by the real adapter**. If code creates another `RestClient` via `RestClient.create()`, it will not necessarily be intercepted.
2. When **multiple `RestClient.Builder`/`RestClient` beans** exist, a single default `MockRestServiceServer` bean may not match all of them. Bind servers directly to their respective builders or use appropriate customizers/test configuration.

Spring Framework has supported `MockRestServiceServer.bindTo(RestClient.Builder)` since 6.1. Spring Boot's `@RestClientTest` package imports change across major versions (e.g., Boot 4.x), so the snippet above targets a **Boot 3.4/3.5** baseline.

## 12. Same Mock HTTP Server, Now with Reactive WebClient

If the adapter uses Spring WebFlux `WebClient` instead of `RestClient`, you can still use **`MockWebServer`**. The biggest difference is that network requests fire upon **subscription** to the `Mono`/`Flux`, not merely when calling the method returning the publisher.

Illustrative reactive adapter:

```java
// Reactive adapter fragment; use instead of the RestClient adapter, do not register
// two @Component beans implementing PaymentGateway simultaneously in one context.
package com.acme.shop.payments.internal;

import com.acme.shop.payments.PaymentGateway;
import java.util.UUID;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

@Component
class ReactivePaymentHttpClient {

    private final WebClient client;

    ReactivePaymentHttpClient(
            WebClient.Builder builder,
            @Value("${partners.payment.base-url}") String baseUrl
    ) {
        this.client = builder.baseUrl(baseUrl).build();
    }

    Mono<PaymentGateway.Authorization> authorize(
            UUID orderId, int amountCents
    ) {
        return client.post()
                .uri("/v1/authorizations")
                .contentType(MediaType.APPLICATION_JSON)
                .header("Idempotency-Key", orderId.toString())
                .bodyValue(new Request(orderId, amountCents))
                .retrieve()
                .bodyToMono(Response.class)
                .switchIfEmpty(Mono.error(
                        new IllegalStateException("Empty body")))
                .map(r -> new PaymentGateway.Authorization(
                        r.approved(), r.providerReference()));
    }

    public record Request(UUID orderId, int amountCents) {
    }

    public record Response(boolean approved, String providerReference) {
    }
}
```

**Note:** this is a separate reactive adapter not implementing the synchronous `PaymentGateway` interface from section 4, because its return type is `Mono`. A reactive application must define a **reactive port** (e.g., `Mono<Authorization> authorize(...)`) and align on how callers subscribe/chain. Never call `block()` on an event-loop request thread just to force a synchronous API.

Test fragment with `MockWebServer`:

```java
// Inside a Spring test with ReactivePaymentHttpClient and MockWebServer beans.
paymentStub.enqueue(new MockResponse()
        .setResponseCode(200)
        .addHeader("Content-Type", "application/json")
        .setBody("""
                {"approved":true,"providerReference":"ASYNC-1"}
                """));

StepVerifier.create(
        reactivePaymentHttpClient.authorize(orderId, 3_000))
        .assertNext(result -> {
            assertThat(result.approved()).isTrue();
            assertThat(result.providerReference()).isEqualTo("ASYNC-1");
        })
        .verifyComplete();

RecordedRequest request =
        paymentStub.takeRequest(2, TimeUnit.SECONDS);
assertThat(request).isNotNull();
assertThat(request.getPath()).isEqualTo("/v1/authorizations");
```

This snippet requires Reactor Test `StepVerifier` (`reactor-test`), the reactive adapter bean, a prepared `orderId`, and corresponding MockWebServer/JUnit/AssertJ imports. It is a **test fragment** for a test class with matching fixtures, not a standalone class.

### Why doesn't WebTestClient replace MockWebServer here?

`WebTestClient` is a **client for testing server-side endpoints**, even though internally it uses WebClient technology. `WebTestClient.bindToController(...)` or `bindToApplicationContext(...)` builds a server-side test harness; `bindToServer()` calls a real HTTP server.

Here, however, the subject under test is a **WebClient adapter calling an external provider**. To verify the adapter's outbound HTTP calls, you need a simulated upstream server (MockWebServer/WireMock) or a fake `ExchangeFunction` for narrow unit tests; instantiating `WebTestClient` does not intercept outbound requests.

## 13. From the orders Module to Real payments: Two Different Checks

**Same `PaymentGateway` port, two testing approaches serving two distinct risks.**

### 13.1. Minimal production code for orders

```java
// src/main/java/com/acme/shop/orders/OrderOperations.java
package com.acme.shop.orders;

import java.util.UUID;

public interface OrderOperations {
    UUID place(int amountCents);
}
```

```java
// src/main/java/com/acme/shop/orders/events/OrderPlaced.java
package com.acme.shop.orders.events;

import java.util.UUID;

public record OrderPlaced(UUID orderId, String paymentReference) {
}
```

```java
// src/main/java/com/acme/shop/orders/internal/DefaultOrderOperations.java
package com.acme.shop.orders.internal;

import com.acme.shop.orders.OrderOperations;
import com.acme.shop.orders.events.OrderPlaced;
import com.acme.shop.payments.PaymentGateway;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
class DefaultOrderOperations implements OrderOperations {

    private final PaymentGateway payments;
    private final ApplicationEventPublisher publisher;

    DefaultOrderOperations(
            PaymentGateway payments,
            ApplicationEventPublisher publisher
    ) {
        this.payments = payments;
        this.publisher = publisher;
    }

    @Override
    public UUID place(int amountCents) {
        if (amountCents <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }

        UUID orderId = UUID.randomUUID();
        PaymentGateway.Authorization authorization =
                payments.authorize(orderId, amountCents);

        if (!authorization.approved()) {
            throw new IllegalStateException("Payment declined");
        }

        publisher.publishEvent(new OrderPlaced(
                orderId, authorization.providerReference()));
        return orderId;
    }
}
```

In this example, `orders` **does not write to a database** or use transactions; therefore the tests only protect the gateway-calling flow and publication, not ACID guarantees, post-commit events, or outboxes.

### 13.2. STANDALONE test: mocking the PaymentGateway port

```java
// src/test/java/com/acme/shop/orders/OrdersWithMockPaymentTest.java
package com.acme.shop.orders;

import com.acme.shop.orders.events.OrderPlaced;
import com.acme.shop.payments.PaymentGateway;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.when;

@ApplicationModuleTest
class OrdersWithMockPaymentTest {

    @Autowired
    OrderOperations orders;

    @MockitoBean
    PaymentGateway payments;

    @Test
    void publishesOrderWithoutCallingHttp(PublishedEvents events) {
        when(payments.authorize(any(), eq(1_500)))
                .thenReturn(new PaymentGateway.Authorization(
                        true, "MOCK-REF"));

        var orderId = orders.place(1_500);

        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, orderId))
                .hasSize(1);
    }
}
```

`STANDALONE` loads only `orders`; a new `PaymentGateway` mock is **created** for the unbootstrapped `payments` module's interface. This test **makes no HTTP calls** and does not protect JSON serialization — an **intentional** boundary for fast `orders` logic testing.

### 13.3. DIRECT_DEPENDENCIES: flowing through the real adapter and mock server

To verify Spring wiring between `orders` and `payments`, load direct module dependencies:

```java
// src/test/java/com/acme/shop/orders/OrdersPaymentIntegrationTest.java
package com.acme.shop.orders;

import com.acme.shop.orders.events.OrderPlaced;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.DynamicPropertyRegistrar;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
@Import(OrdersPaymentIntegrationTest.WebStubFixture.class)
class OrdersPaymentIntegrationTest {

    @Autowired
    OrderOperations orders;

    @Autowired
    MockWebServer paymentStub;

    @TestConfiguration(proxyBeanMethods = false)
    static class WebStubFixture {

        @Bean(initMethod = "start", destroyMethod = "shutdown")
        MockWebServer paymentStub() {
            return new MockWebServer();
        }

        @Bean
        DynamicPropertyRegistrar paymentUrl(MockWebServer paymentStub) {
            return registry -> registry.add(
                    "partners.payment.base-url",
                    () -> paymentStub.url("/").toString());
        }
    }

    @Test
    void usesRealPaymentAdapterAndPublishesEvent(
            PublishedEvents events) throws Exception {

        paymentStub.enqueue(new MockResponse()
                .setResponseCode(200)
                .addHeader("Content-Type", "application/json")
                .setBody("""
                        {"approved":true,
                         "providerReference":"LIVE-ADAPTER-1"}
                        """));

        var id = orders.place(2_500);

        RecordedRequest request =
                paymentStub.takeRequest(2, TimeUnit.SECONDS);

        assertThat(request).isNotNull();
        assertThat(request.getPath()).isEqualTo("/v1/authorizations");
        assertThat(request.getHeader("Idempotency-Key"))
                .isEqualTo(id.toString());
        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, id)).hasSize(1);
    }
}
```

**Why is this test valuable?**

- `orders` and its **direct dependency `payments`** are bootstrapped together.
- `PaymentGateway` comes from production `HttpPaymentGateway`, **not a Mockito mock**.
- The adapter reads the dynamic URL, sends HTTP over loopback, parses JSON, and returns a domain result.
- `orders` uses the domain result and publishes `OrderPlaced` through the real publisher.
- The test verifies **wiring + HTTP + event producer** in a single flow.

**Limitation:** it does not yet prove transactions, databases, or cross-module event consumers executed. Since `notifications` **depends back on** `orders` via events, `DIRECT_DEPENDENCIES` on a test in `orders` **does not automatically load `notifications`**.

### Do not simply raise the bootstrap mode to fix every error

`DIRECT_DEPENDENCIES` is great when testing wiring between real modules, yet can pull in extra databases, HTTP clients, brokers, or out-of-scope configurations. When a test only needs service logic, `STANDALONE` + port mocks is faster; when the target is the HTTP adapter, testing inside the `payments` module itself is clearer.

## 14. When to Choose WireMock Over MockWebServer?

`MockWebServer` excels when each test wants to **enqueue a few responses** and inspect `RecordedRequest`. However, integration APIs often involve multiple endpoints, request patterns, stateful scenarios, or input-dependent error responses. WireMock offers a DSL to match responses by **method, URL, headers, JSON body, and state**.

A similar Spring-managed fixture:

```java
// @TestConfiguration fragment for Spring Framework 6.2+.
@TestConfiguration(proxyBeanMethods = false)
static class WireMockFixture {

    @Bean(initMethod = "start", destroyMethod = "stop")
    WireMockServer paymentServer() {
        return new WireMockServer(
                WireMockConfiguration.wireMockConfig().dynamicPort());
    }

    @Bean
    DynamicPropertyRegistrar paymentUrl(WireMockServer server) {
        return registry -> registry.add(
                "partners.payment.base-url",
                server::baseUrl);
    }
}
```

This fragment uses WireMock 3.x and requires test dependencies plus `WireMockServer`, `WireMockConfiguration`, `DynamicPropertyRegistrar`, `@Bean`, and `@TestConfiguration` imports. The server must start before `baseUrl()` is resolved; declaring the bean/registrar this way satisfies that constraint.

A conditional stub:

```java
paymentServer.stubFor(
    WireMock.post(
        WireMock.urlEqualTo("/v1/authorizations"))
        .withHeader("Idempotency-Key",
                WireMock.matching("[0-9a-fA-F-]{36}"))
        .willReturn(
                WireMock.aResponse()
                    .withStatus(200)
                    .withHeader(
                            "Content-Type", "application/json")
                    .withBody("""
                            {"approved":true,
                             "providerReference":"WM-1"}
                            """)
        )
);
```

**This is a test fragment**: the test class needs an injected `WireMockServer paymentServer` bean and `com.github.tomakehurst.wiremock.client.WireMock` imported. A `WireMockServer` is a real HTTP server on a dynamic port, not a Mockito mock of `PaymentGateway`.

### Decision points when choosing WireMock

| Need | MockWebServer | WireMock |
| --- | --- | --- |
| One POST, one response, inspecting raw requests | **Very concise** | Possible, though DSL is longer |
| Multiple endpoints, matching on JSON/headers | Needs a custom dispatcher/logic | **Well suited** |
| Provider changes state after the first request | Must write a custom dispatcher | **Scenario/stateful stubs** |
| Fault injection (delay/reset/malformed) | Has `MockResponse`/socket policies | Has fault/delay extensions |
| Sharing mapping files across contract teams | Needs custom helpers | **Built-in JSON mappings** |
| Request journal inspection and verification | `takeRequest` | DSL verify/find requests |

There is no universally "best" option. The goal is letting tests exercise the **real HTTP path** without turning tests into a complex reimplementation of the partner's system.

## 15. Configuration Decisions That Produce False-Green Tests

### 15.1. Mocking the adapter bean by mistake

```java
@ApplicationModuleTest
class PaymentTest {
    @MockitoBean
    PaymentGateway gateway;
}
```

If `HttpPaymentGateway` is replaced by a Mockito mock, calling `gateway.authorize(...)` never goes over HTTP. Even with a mock server running next to it, the test **does not prove the server was used**.

**How to catch it:** assert that `RecordedRequest`/request journal actually received the request, rather than asserting only return values.

### 15.2. Base URL and path concatenated wrongly

Distinguish:

```text
Base URL = http://127.0.0.1:49152/
Request URI = /v1/authorizations
Expected path = /v1/authorizations
```

For clients using a base URL with a path prefix, paths starting with `/` may overwrite the prefix depending on `UriBuilderFactory`. Do not guess by "eyeballing"; **assert `request.getPath()`** in the test. Especially when a provider uses a `/api/v2` base path, verify whether the adapter passes absolute or relative paths.

### 15.3. Stub server accepts every request

If the mock server always returns 200 for every method/path, the test can miss a bug sending `GET` instead of `POST`. In the main example, we **take the request and assert method/path**. With WireMock, match exact verb, URL, headers, and body; an overly permissive catch-all stub weakens regression detection.

### 15.4. Checking only HTTP status without payload

A 200 response does not prove `approved=true` or `providerReference` mapped properly. Assert the response DTO, JSON request, numeric fields, and idempotency header.

### 15.5. Not awaiting requests or async completion

`MockWebServer.takeRequest(timeout)` waits for a request with a finite timeout. `WebClient` only fires requests when the publisher is subscribed. A reactive test that merely creates a `Mono` and asserts no exception **never triggers HTTP**. Use `StepVerifier` or a matching subscriber to run the pipeline.

### 15.6. Test reads the wrong environment without knowing what the client uses

`@DynamicPropertySource` or `DynamicPropertyRegistrar` gives properties higher precedence than `@TestPropertySource` for the same key. Yet an adapter might:

- Read a **different key**.
- Build `RestClient` too early and retain an old base URL.
- Instantiate `new RestClient`/`WebClient.create(...)` with a hard-coded URL.
- Use a different named client/qualifier than the bean under test.

Therefore **do not assert only `Environment.getProperty(...)`**. Assert that **the mock server actually received the request**.

### 15.7. Multiple tests sharing one request queue

`MockWebServer` operates as a queue. A test that enqueues two responses while sending only one request leaves a leftover response for the next test; the suite may pass when running single classes and fail when running together.

Solutions:

- Have each test enqueue the exact number of responses for its scenario and consume every request.
- Never run multiple methods in parallel against **the same server bean** if sharing a queue.
- For concurrent cases, use WireMock request matching or a custom dispatcher instead of relying on queue order.
- When separate contexts/servers are needed, split test classes or manage lifecycles appropriately.

### 15.8. Spring TestContext cache holds a stale endpoint

When `MockWebServer` is Spring-managed as in section 7, it lives alongside the **Spring context**. If instead you use a static JUnit server shut down in `@AfterAll`, a cached context may retain a `RestClient` pointing to the stopped server's port.

`@DirtiesContext` can recreate the context, at the cost of slower tests; prefer tying server lifecycles **to the context lifecycle**. When inheriting `@DynamicPropertySource` from a superclass while each subclass creates a fresh server, remember cache keys do not automatically change simply because a supplier returns a different port.

### 15.9. Mock server bypassed or misrouted due to proxies

Some CI environments configure JVM-level or client-level HTTP proxies. When connecting to `localhost`, verify the client does not route through an unintended proxy; do not assume "setting base URL" guarantees direct loopback sockets. In tests with strict security/network policies, confirm transport and no-proxy settings accordingly.

## 16. Protecting Module Boundaries Separately from HTTP Transport

An HTTP integration test can pass even if `orders` imports `payments.internal.HttpPaymentGateway` directly, provided Java access modifiers permit it. In closed modules, that still constitutes importing an **internal implementation** of another module.

Declare appropriate constraints:

```java
// src/main/java/com/acme/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "payments"
)
package com.acme.shop.orders;
```

Verify modules independently of the mock server:

```java
// src/test/java/com/acme/shop/ArchitectureVerificationTest.java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

import static org.junit.jupiter.api.Assertions.assertTrue;

class ArchitectureVerificationTest {

    @Test
    void discoversExpectedModules() {
        var modules = ApplicationModules.of(ShopApplication.class);
        assertTrue(modules.getModuleByName("orders").isPresent());
        assertTrue(modules.getModuleByName("payments").isPresent());
    }

    @Test
    void verifiesArchitecture() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks dependency direction, public API validity, dependency cycles, and declared `allowedDependencies`. **It does not check HTTP statuses, serializers, timeouts, or provider contracts.** Conversely, `MockWebServer` cannot grant permission to use `payments.internal` types.

### Events and databases still need their own tests

In the `orders` example from section 13, `PublishedEvents` proves the producer emitted `OrderPlaced` after receiving authorization. If the real application persists orders inside `@Transactional` and consumers use `@TransactionalEventListener(AFTER_COMMIT)`, write a database/transaction test that **actually commits**; HTTP adapter tests do not automatically verify post-commit listeners.

Even an end-to-end test from `orders` through the HTTP provider with event publication has boundaries:

| Verified | Not yet verified |
| --- | --- |
| Spring injects `HttpPaymentGateway` properly when dependencies load | Production provider is always available |
| HTTP JSON/headers/path sent to mock server | Production TLS/credentials/ACLs |
| `OrderPlaced` published by producer | Event consumer successfully processed/acked |
| Exceptions asserted on 422/503 | Retries/circuit breakers under every failure mode |
| `verify()` checks module dependencies when run separately | `orders` transactions, JPA repositories, schemas |

## 17. CI Quality Gate Focused on Client Contracts

Organize checks by regression type, from fastest to most resource-intensive:

```mermaid
flowchart TD
    PR["Pull request"] --> ARCH["ApplicationModules.verify()"]
    ARCH --> A{"No invalid dependencies?"}
    A -->|"No"| FAIL["Block merge"]
    A -->|"Yes"| UNIT["orders STANDALONE<br/>PaymentGateway mock"]
    UNIT --> B{"Logic/errors/events valid?"}
    B -->|"No"| FAIL
    B -->|"Yes"| SLICE["@RestClientTest<br/>MockRestServiceServer"]
    SLICE --> C{"Request mapping valid?"}
    C -->|"No"| FAIL
    C -->|"Yes"| HTTP["payments @ApplicationModuleTest<br/>MockWebServer/WireMock"]
    HTTP --> D{"HTTP/status/JSON/timeouts valid?"}
    D -->|"No"| FAIL
    D -->|"Yes"| INTEGRATION["real orders + payments<br/>DIRECT_DEPENDENCIES"]
    INTEGRATION --> E{"Wiring + events stable?"}
    E -->|"No"| FAIL
    E -->|"Yes"| PASS["Allow merge per workflow"]
```

Not every pull request needs both `@RestClientTest` and `MockWebServer`; if choosing one adapter tier, prioritize whichever catches **high-value regressions for your project**. For critical payment integrations, real loopback HTTP tests are usually worth the cost over mocking only the request factory.

### Example CI commands

```bash
# When the project has configured Maven/Gradle and integration suites:
./mvnw verify

# Or:
./gradlew check
```

These commands **do not automatically guarantee** integration tests are bound to Maven Failsafe or Gradle test suites/tasks. CI must inspect reports and fail the build if a mandatory group is skipped. **Never use production payment endpoints, API keys, or data** when running mock server tests.

### Choosing quality gates based on changes

| Code changed | Tests to prioritize |
| --- | --- |
| `orders` changes payment call conditions | `STANDALONE` module test + `PublishedEvents` |
| `HttpPaymentGateway` changes DTOs/headers/paths | `MockWebServer` or WireMock + error cases |
| Upgrading Spring HTTP client/transport versions | Real socket-based HTTP mock server, not just mock request factory |
| Changing status/error mapping | 422/429/503/malformed JSON cases and domain error contracts |
| Changing retries/timeouts | Fault injection, idempotency-key stability, bounded timeouts |
| Moving packages/changing public APIs | `ApplicationModules.verify()` and expected module set |
| Adding DB/post-commit events | Separate database/transaction/consumer integration tests |

## 18. Practice Exercise: Finding Gaps in Web Client Tests

Suppose a ticketing app has modules `booking` and `payments`. `booking` imports only `payments.PaymentGateway`. The `payments.internal.HttpPaymentGateway` adapter uses `RestClient` to send:

```http
POST /v1/authorizations HTTP/1.1
Content-Type: application/json
Idempotency-Key: 00000000-0000-0000-0000-000000000055

{
  "orderId": "00000000-0000-0000-0000-000000000055",
  "amountCents": 2500
}
```

Successful response per contract:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"approved":true,"providerReference":"PAY-55"}
```

### Diagnostic scenarios

1. A test only mocks `PaymentGateway` and asserts `booking.book(...)` returns an ID. Does it prove `/v1/authorizations` is the right path?
2. The real adapter is instantiated and `MockWebServer` is running, yet no `RecordedRequest` arrives. What causes could explain this?
3. In `PaymentHttpModuleTest`, if you omit `paymentStub.enqueue(...)` before calling `authorize(...)`, what can happen to the test?
4. In a `MockRestServiceServer` test, a developer builds a different `RestClient.Builder` than the one bound to the mock. Why might `server.verify()` fail?
5. HTTP 200 returns `approved=false`. If the service still publishes `OrderPlaced`, which layer has the bug?
6. The server returns HTTP 503 yet the test only asserts a generic exception. What assertions should be added?
7. To test a read timeout using `setBodyDelay(2, SECONDS)`, what else must be configured?
8. A test retries POST on timeout: how do you prove every retry keeps the same `Idempotency-Key`?
9. A `WebClient` test calls a method returning `Mono` without subscribing. Is any HTTP request guaranteed to be sent?
10. Does an `@ApplicationModuleTest` of `booking` in `STANDALONE` automatically load `payments`'s `HttpPaymentGateway`?
11. If switching to `DIRECT_DEPENDENCIES`, what extra setup is needed to test the real adapter?
12. If `payments.internal.HttpPaymentGateway` is imported directly by `booking`, does a passing `MockWebServer` test guarantee valid module boundaries?
13. How does `DynamicPropertyRegistrar` differ from `@DynamicPropertySource` when the server is a Spring bean?
14. Why can an HTTP mock server shut down in `@AfterAll` cause errors when the Spring context cache is reused?
15. To test inbound HTTP on a controller, should you pick `WebTestClient`/`MockMvc` or an upstream `MockWebServer`?
16. Does an HTTP test returning valid JSON prove the booking persistence transaction committed and the event consumer processed it?

### Answers and Reasons

1. **No.** A Mockito mock on the interface never runs the web client. You need the real adapter + HTTP stub, or `MockRestServiceServer`, to verify paths/requests.
2. The adapter might have been overridden by `@MockitoBean`; the client uses a hard-coded URL or wrong property key; the service never called the adapter; the request failed before sending; or the test never subscribed to a reactive publisher. Inspect bean injection, actual endpoint, and execution path.
3. `MockWebServer` can hold the connection waiting for a response until timeout or serve responses via a custom dispatcher; the test loses response control, hanging or flaking. Enqueue the exact scenario.
4. The mock server only intercepts clients built from **the exact bound builder/request factory**. Another builder may hit the real network or bypass expectations.
5. If the contract says to publish only when payment is approved, the bug is in **`booking` logic**; a `STANDALONE` module test with mocked `PaymentGateway` returning `approved=false` catches it.
6. Check the exact exception type or **domain error policy**, verify the provider received the proper request, and ensure 503 is never mapped to "authorization approved." When retrying, assert call count and bounded backoff.
7. Configure a **real response/read timeout** on the exact production web client/request factory; delaying the server alone is insufficient. Add an outer test timeout for CI.
8. Record **every `RecordedRequest`** or WireMock request journal, and assert `Idempotency-Key` stays identical and equals the original order ID — not just the call count.
9. **No.** With WebClient/Reactor, `Mono` is typically lazy; network requests happen upon subscription. Use `StepVerifier` or a matching subscriber.
10. **No.** `STANDALONE` bootstraps only the `booking` module. Use `@MockitoBean PaymentGateway` when testing business logic alone.
11. Load the real `payments` module; supply dynamic `partners.payment.base-url` from the started mock HTTP server; ensure adapter/Jackson/HTTP client beans exist in context; assert requests and business outcomes.
12. **No.** `payments.internal` remains an internal package; fix the import to use public APIs and run `ApplicationModules.verify()`.
13. `@DynamicPropertySource` is a **static test method** registering a supplier; `DynamicPropertyRegistrar` is a **Spring bean** that can depend on a `MockWebServer` bean and register properties after the server bean is created/started (Spring Framework 6.2+).
14. The cached context may still hold a `RestClient` pointing at the stopped server's base URL and port. Manage the server **with the Spring context lifecycle** or separate contexts appropriately.
15. `WebTestClient`/`MockMvc` tests **server-side inbound HTTP**; MockWebServer/WireMock acts as a **simulated upstream** for outbound clients.
16. **Not yet.** HTTP contract tests do not run real database transactions/consumers. Write separate database/after-commit/event integration tests.

### Value-Ordered Extension Practice

**Exercise A – mapping error:** intentionally modify the adapter to send field `amount` instead of `amountCents`. Run the test in section 8 and observe which JSON body assertion fails.

**Exercise B – URL error:** change `.uri("/v1/authorizations")` to `.uri("/v2/authorizations")`. Verify `RecordedRequest.getPath()` catches the regression even when the stub still returns 200.

**Exercise C – timeout error:** add a read timeout to the real client configuration, delay the server longer than the timeout, and assert the timeout exception with bounded duration; never use `Thread.sleep` for synchronization.

**Exercise D – architecture error:** change `orders`'s import from `payments.PaymentGateway` to `payments.internal.HttpPaymentGateway`. Explain why `verify()` catches the violation while an HTTP test can still pass.

**Exercise E – cross-module flow:** load `orders` and `payments` with `DIRECT_DEPENDENCIES`; have the server return 200 with `approved=false`, verify `orders` does not publish `OrderPlaced`, and verify the HTTP request actually reached the mock server.

## 19. Checklist for Reviewing Web Client / Mock Server Configurations

- [ ] Clearly identified whether the test target is an **outbound client** or an **inbound controller**.
- [ ] Kept `HttpPaymentGateway`/`WebClient` adapters **real** when the goal is the HTTP contract.
- [ ] Did not mock `PaymentGateway` alone and assume JSON/HTTP was tested.
- [ ] Used a dynamic port for MockWebServer/WireMock; never hard-coded `localhost:8080`.
- [ ] Supplied the base URL **before the adapter is instantiated**, using a compatible dynamic property mechanism.
- [ ] Mock server lifecycle aligns with Spring context caching and test parallelism.
- [ ] Tests verify HTTP method, path, headers, JSON fields, and data types.
- [ ] Both 200 `approved=true` and 200 `approved=false` cases are covered.
- [ ] HTTP 422/429/503 cases are covered per real provider policy.
- [ ] Timeout/fault tests configure **real HTTP client timeouts**, not just delayed responses.
- [ ] POST retries use a stable idempotency key and bounded attempts.
- [ ] `MockRestServiceServer` is not used to claim TCP/TLS/connection resets were verified.
- [ ] Inbound `WebTestClient` is not mistaken for a tool intercepting outbound WebClient calls.
- [ ] Each test resets request/response queues or isolates stub routing cleanly.
- [ ] When using `@ApplicationModuleTest`, `STANDALONE` vs. `DIRECT_DEPENDENCIES` is chosen by goal.
- [ ] Real Spring event publisher is retained if tests rely on `PublishedEvents`.
- [ ] Separate transaction/database/consumer tests exist when use cases require commits and post-commit events.
- [ ] `ApplicationModules.verify()` and module-set checks run independently of HTTP servers.
- [ ] CI genuinely runs required HTTP contract/integration groups without silently skipping them.
- [ ] Tests never use production API keys, data, or endpoints.

**Conclusion:** good mock server configuration does not mean "turn the payment bean into a mock," it means **replacing the other end of the HTTP connection**, keeping the adapter real, and asserting that requests/responses travel over the intended protocol. In Spring Modulith, tests in `payments` protect the HTTP contract; `orders` tests with mocked ports protect business logic; `DIRECT_DEPENDENCIES` tests verify wiring between the two modules; and `ApplicationModules.verify()` protects static architecture. Each check answers one clear question and contributes to the CI quality gate.

## References

- [Spring Framework — Testing Client Applications: MockRestServiceServer and mock web servers](https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-client.html)
- [Spring Framework — WebClient Testing](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-testing.html)
- [Spring Framework — DynamicPropertyRegistrar and dynamic properties](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/dynamic-property-sources.html)
- [Spring Framework — WebTestClient (server-side tests)](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html)
- [Spring Boot 3.5 — Testing Spring Boot Applications and @RestClientTest](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html)
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Verifying Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [OkHttp — MockWebServer README](https://github.com/square/okhttp/tree/parent-4.12.0/mockwebserver)
- [WireMock — Stubbing](https://wiremock.org/docs/stubbing/)
