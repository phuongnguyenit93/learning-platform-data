# Mocking HTTP Call Ports at the Adapter Boundary

## 1. Where Should You Place a Mock When the Application Calls an External Service?

A Java application may call an external HTTP service to fetch shipping rates, verify payments, look up profiles, or send notifications. If the business layer directly creates an HTTP client and assembles URLs, headers, and JSON itself, tests become hard to isolate and easily end up depending on a real network.

A clean design is to place a **port** between business logic and infrastructure:

- **The business service** knows only an interface expressing the capability it needs, such as `ShippingQuotePort`.
- **The HTTP adapter** implements that interface using `RestClient`, `WebClient`, or another HTTP client.
- **Service unit tests** use Mockito to mock the port in order to control responses without sending requests.
- **Adapter tests** verify HTTP requests and responses through a local mock server, such as `MockRestServiceServer`.

This is the topic of the lesson **"Mocking HTTP Call Ports at the Adapter Boundary"** in the **External Dependencies** chapter. We will use a shipping fee quote API to clearly see the two types of tests with distinct responsibilities.

**Principle:** Unit tests use Mockito to mock the **port** to test service logic. Adapter tests verify the **HTTP contract** using a real client and a mock HTTP server. Both avoid calling a real external service, but only adapter tests execute the code that builds URIs, headers, serializes/deserializes JSON, and handles HTTP status codes.

## 2. Architecture: The Service Does Not Depend Directly on the HTTP Client

```mermaid
flowchart LR
    S["CheckoutTotalService"] --> P["ShippingQuotePort"]
    A["HTTP adapter"] -.->|implements| P
    A --> C["Spring RestClient"]
    C --> H["HTTP provider"]
    U["Unit test"] -->|Mockito mock| P
    T["Adapter test"] -->|MockRestServiceServer| C
```

In production, Spring wiring provides the HTTP adapter as the implementation of the port. In unit tests, we pass a Mockito mock into the service. In adapter tests, we instantiate the **real adapter** with a real `RestClient` bound to a mock HTTP server to verify requests and return controlled responses.

| Component | Responsibility | Appropriate Test Double |
| --- | --- | --- |
| `CheckoutTotalService` | Applies the free-shipping rule and adds the fee | Run real code |
| `ShippingQuotePort` | Business contract for retrieving a quote | Mockito mock in unit tests |
| `HttpShippingQuoteAdapter` | Translates port calls into HTTP requests and responses into domain objects | Run real code in adapter tests |
| `RestClient` | Sends HTTP requests, reads status and body | Real client, bound to `MockRestServiceServer` |
| External shipping service | Independent system outside the application | Do not call in unit tests; use a mock server |

Do not let the service depend on `RestClient`, `HttpHeaders`, JSON DTOs, or provider URLs. Those details belong to the adapter. That way, replacing `RestClient` with `WebClient` or switching providers does not force rewriting all business unit tests.

## 3. Business Contract and Port

Hypothetical example:

- If the order subtotal is **500,000 VND** or more, shipping is free and the port is not called.
- If below the threshold, call the port with the exact delivery region and number of kilograms.
- The returned fee must not be negative.
- If the provider is unavailable, the service lets the infrastructure failure represented by `ShippingProviderUnavailableException` propagate to the caller.

The threshold and monetary amounts in this lesson are for learning purposes only, not an actual shipping policy.

### 3.1. Domain Data Types

Place the files in package `com.example.checkout` under `src/main/java/com/example/checkout/`.

`ShippingQuote.java`:

```java
package com.example.checkout;

public record ShippingQuote(long feeVnd) {
    public ShippingQuote {
        if (feeVnd < 0) {
            throw new IllegalArgumentException("feeVnd cannot be negative");
        }
    }
}
```

`ShippingQuotePort.java`:

```java
package com.example.checkout;

public interface ShippingQuotePort {
    ShippingQuote quoteFor(String region, int kilograms);
}
```

The port expresses only **business meaning**: getting a quote by region and weight. It does not leak HTTP GET, paths, query parameters, or JSON fields.

### 3.2. Infrastructure Failure Expressed Through a Dedicated Type

`ShippingProviderUnavailableException.java`:

```java
package com.example.checkout;

public class ShippingProviderUnavailableException extends RuntimeException {
    public ShippingProviderUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

## 4. Business Service Unaware That HTTP Exists

`CheckoutTotalService.java`:

```java
package com.example.checkout;

import java.util.Objects;

public final class CheckoutTotalService {
    private static final long FREE_SHIPPING_FROM_VND = 500_000L;

    private final ShippingQuotePort shippingQuotePort;

    public CheckoutTotalService(ShippingQuotePort shippingQuotePort) {
        this.shippingQuotePort =
                Objects.requireNonNull(shippingQuotePort, "shippingQuotePort");
    }

    public long totalToPay(long subtotalVnd, String region, int kilograms) {
        if (subtotalVnd <= 0 || region == null || region.isBlank()
                || kilograms <= 0) {
            throw new IllegalArgumentException("Invalid checkout input");
        }

        if (subtotalVnd >= FREE_SHIPPING_FROM_VND) {
            return subtotalVnd;
        }

        ShippingQuote quote = shippingQuotePort.quoteFor(region, kilograms);
        if (quote == null) {
            throw new IllegalStateException("Shipping quote is missing");
        }

        return Math.addExact(subtotalVnd, quote.feeVnd());
    }
}
```

The service executes business logic. It does not create an HTTP client itself, does not know the base URL, and does not decode JSON. Injecting `ShippingQuotePort` via the constructor makes replacing the dependency in tests easy and makes the boundary of change explicit.

## 5. Service Unit Tests: Mocking the Port with Mockito

These are fast tests that require neither a Spring context nor a network. Place `CheckoutTotalServiceTest.java` in `src/test/java/com/example/checkout/`:

```java
package com.example.checkout;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutTotalServiceTest {
    @Mock ShippingQuotePort shippingQuotePort;

    private CheckoutTotalService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutTotalService(shippingQuotePort);
    }

    @Test
    void addsFeeReturnedByPortWhenBelowFreeShippingThreshold() {
        when(shippingQuotePort.quoteFor("HCM", 2))
                .thenReturn(new ShippingQuote(18_000L));

        long actual = service.totalToPay(200_000L, "HCM", 2);

        assertEquals(218_000L, actual);
        verify(shippingQuotePort).quoteFor("HCM", 2);
    }

    @Test
    void skipsPortAtFreeShippingThreshold() {
        long actual = service.totalToPay(500_000L, "HCM", 2);

        assertEquals(500_000L, actual);
        verifyNoInteractions(shippingQuotePort);
    }

    @Test
    void propagatesProviderUnavailableFailure() {
        when(shippingQuotePort.quoteFor("HCM", 2))
                .thenThrow(new ShippingProviderUnavailableException(
                        "Provider unavailable", new RuntimeException("503")));

        assertThrows(ShippingProviderUnavailableException.class,
                () -> service.totalToPay(200_000L, "HCM", 2));
    }

    @Test
    void rejectsInvalidInputBeforeCallingPort() {
        assertThrows(IllegalArgumentException.class,
                () -> service.totalToPay(200_000L, " ", 2));

        verifyNoInteractions(shippingQuotePort);
    }
}
```

The first test proves that the service adds the **value returned by the port** correctly. `when(...).thenReturn(...)` only controls the indirect input; `verify(...)` verifies that the service queried the right region/weight. The test does not prove that the HTTP URL, headers, or JSON are correct.

The free-shipping threshold test does not stub the port because the service must not call it. `verifyNoInteractions(...)` is meaningful because the contract clearly states that no quote is needed on that branch. There is no need to verify every internal call in every test.

## 6. HTTP Adapter: Where the Port Is Translated into Real Requests

We use Spring `RestClient` (Spring Framework 6.1+) to implement the port. The adapter owns the HTTP details.

### 6.1. Provider Response DTO

File `ShippingQuoteResponse.java`:

```java
package com.example.checkout;

public record ShippingQuoteResponse(Long feeVnd) {}
```

`Long` allows detecting a missing/null `feeVnd` field in JSON; using primitive `long` could turn a missing value into `0` depending on deserialization settings, making a malformed response harder to detect.

### 6.2. Adapter Using `RestClient`

File `HttpShippingQuoteAdapter.java`:

```java
package com.example.checkout;

import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

public final class HttpShippingQuoteAdapter implements ShippingQuotePort {
    private final RestClient restClient;

    public HttpShippingQuoteAdapter(RestClient.Builder builder, String baseUrl) {
        this.restClient = builder
                .baseUrl(baseUrl)
                .build();
    }

    @Override
    public ShippingQuote quoteFor(String region, int kilograms) {
        final ShippingQuoteResponse response;
        try {
            response = restClient.get()
                    .uri(uriBuilder -> uriBuilder
                            .path("/v1/quotes")
                            .queryParam("region", region)
                            .queryParam("kilograms", kilograms)
                            .build())
                    .accept(MediaType.APPLICATION_JSON)
                    .retrieve()
                    .body(ShippingQuoteResponse.class);
        } catch (RestClientException exception) {
            throw new ShippingProviderUnavailableException(
                    "Shipping provider request failed", exception);
        }

        if (response == null || response.feeVnd() == null
                || response.feeVnd() < 0) {
            throw new IllegalStateException("Invalid shipping quote response");
        }

        return new ShippingQuote(response.feeVnd());
    }
}
```

Decisions inside the adapter:

- Uses HTTP GET to `/v1/quotes`.
- Passes `region` and `kilograms` as query parameters.
- Requests JSON via the `Accept` header.
- Reads the body into `ShippingQuoteResponse`.
- Translates exceptions thrown by `RestClient` into the application's infrastructure exception.
- Rejects responses with a missing or negative fee before constructing `ShippingQuote`.

This example assumes the provider uses the contract above. With a real API, consult the provider's OpenAPI/spec or documentation to determine the method, path, auth, headers, request/response shapes, and error semantics.

### 6.3. Wiring the Adapter in Spring

Spring can register `HttpShippingQuoteAdapter` as a `ShippingQuotePort` bean and pass the base URL from environment configuration. Keep URLs, credentials, timeouts, TLS, and proxies in application configuration or a secret manager; do not hard-code production endpoints or tokens in unit tests. Because the example adapter accepts `RestClient.Builder` and `baseUrl` via its constructor, wiring can be tested independently.

## 7. Adapter Tests: Verifying the HTTP Contract Without Calling the Real Network

Mocking the port in Section 5 does not execute the adapter. To test the adapter, we use `MockRestServiceServer`, a Spring Test utility that binds to `RestClient.Builder` and intercepts requests at the client layer.

It lets you verify:

- The HTTP method and URL/query parameters.
- Required outgoing headers.
- The JSON body if the endpoint is POST/PUT.
- How the response body is deserialized.
- Which exception error status codes are mapped to.

Requests are processed by the real `RestClient` and message converters in the test; the mock server returns scripted responses. **No request leaves for the real shipping service.**

### 7.1. Required Dependencies

The example uses Spring Boot 3.5.x / Spring Framework 6.2 and JUnit Jupiter. The test classpath needs the corresponding artifacts:

```text
org.springframework.boot:spring-boot-starter-web
org.springframework.boot:spring-boot-starter-test
```

If the project does not use Spring Boot starters, you need compatible `spring-web`, `spring-test`, a Jackson JSON converter, and JUnit Jupiter. Manage versions via the Spring Boot BOM or your project's dependency management.

### 7.2. Success Test: Method, URL, Header, and Response Mapping

File `HttpShippingQuoteAdapterTest.java`:

```java
package com.example.checkout;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.header;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

class HttpShippingQuoteAdapterTest {
    private static final String BASE_URL =
            "https://shipping.example.test";

    @Test
    void sendsExpectedGetRequestAndMapsJsonResponse() {
        RestClient.Builder builder = RestClient.builder();
        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();

        HttpShippingQuoteAdapter adapter =
                new HttpShippingQuoteAdapter(builder, BASE_URL);

        server.expect(requestTo(
                        BASE_URL + "/v1/quotes?region=HCM&kilograms=2"))
                .andExpect(method(HttpMethod.GET))
                .andExpect(header("Accept", "application/json"))
                .andRespond(withSuccess(
                        "{\"feeVnd\":18000}",
                        MediaType.APPLICATION_JSON));

        ShippingQuote actual = adapter.quoteFor("HCM", 2);

        assertEquals(new ShippingQuote(18_000L), actual);
        server.verify();
    }
}
```

The order is critical:

1. Create `RestClient.Builder`.
2. Bind `MockRestServiceServer` to the builder.
3. Pass that exact builder to the adapter so the adapter builds the client.
4. Declare expectations.
5. Call the adapter method.
6. Assert the result and call `server.verify()`.

If another builder is created when instantiating the adapter, the server will not intercept that client. In that case, the test might attempt a real network call or fail because no matching expectation exists.

`server.verify()` ensures the declared expectations were met. It does not replace assertions on the returned object.

### 7.3. Testing That HTTP 503 Is Translated into an Application Exception

Add the following test to the same `HttpShippingQuoteAdapterTest`:

```java
import org.springframework.http.HttpStatus;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withStatus;

@Test
void mapsServerErrorToProviderUnavailableException() {
    RestClient.Builder builder = RestClient.builder();
    MockRestServiceServer server =
            MockRestServiceServer.bindTo(builder).build();
    HttpShippingQuoteAdapter adapter =
            new HttpShippingQuoteAdapter(builder, BASE_URL);

    server.expect(requestTo(
                    BASE_URL + "/v1/quotes?region=HCM&kilograms=2"))
            .andRespond(withStatus(HttpStatus.SERVICE_UNAVAILABLE));

    assertThrows(ShippingProviderUnavailableException.class,
            () -> adapter.quoteFor("HCM", 2));

    server.verify();
}
```

This is an extension of the test class in Section 7.2; the additional imports go at the top of the file, and the method goes inside the class. `RestClient.retrieve()` throws `RestClientException` for error HTTP responses; the adapter translates it into the application's own exception.

You can add tests for JSON responses missing `feeVnd` or containing a negative value to confirm the adapter rejects invalid payloads. There is no need to mock `RestClient` with Mockito to do that; `MockRestServiceServer` is what enables testing HTTP/JSON processing in the adapter.

## 8. Two Types of "Mock HTTP" Often Confused by Name

| Technique | What Does It Replace? | Does It Run Adapter and HTTP Client Code? | Appropriate For |
| --- | --- | --- | --- |
| Mockito `mock(ShippingQuotePort.class)` | The business port the service depends on | **No** | Service unit tests |
| Mockito `mock(RestClient.class)` | The HTTP client object at the Java API level | Usually does not run real transport/message conversion; fluent chains are also complex | Only very narrow wrapper unit tests when justified |
| `MockRestServiceServer` | The server/transport at the `RestClient` boundary | **Yes**: adapter, URI, headers, converters, and status handling | Adapter tests |
| WireMock or MockWebServer | A local mock HTTP server over sockets | **Yes**, through the client's real HTTP stack | Contract/adapter tests needing to verify transport, timeouts, or wire behavior |
| Calling the real provider API | The external system | Yes | Controlled smoke/contract tests, not ordinary unit tests |

If you mock `RestClient` directly, tests often have to stub fluent API chains such as `get()`, `uri(...)`, `retrieve()`, and `body(...)`. Such a test can pass even if the real URL builder or JSON converter is misconfigured, because they were never executed.

**Mocking at the port lets you test the service independently of HTTP. Using a mock server lets you test the adapter independently of the real provider.** The two test layers complement each other.

## 9. What Adapter Tests Still Do Not Prove

Even when `MockRestServiceServer` tests are green, limitations remain:

- **Does not prove the real provider accepts the request:** the mock server only responds according to the expectations we wrote.
- **Does not prove credentials are valid:** if the test does not configure real auth, you cannot conclude that production tokens work.
- **Does not prove DNS, TLS, firewalls, or routing:** there is no connection to external systems.
- **Does not prove real-world timeouts/retries:** you must configure the client and test separately with an appropriate mock server.
- **Does not prove the provider API kept the same contract:** response fixtures may be stale; keep them updated against the provider spec/version.
- **Does not test all socket details:** `MockRestServiceServer` intercepts at the Spring client layer; when you need to verify actual transport behavior, use WireMock/MockWebServer or a contract test environment.

For HTTP clients with retries, be careful when retrying POST requests with side effects. You need an idempotency key or duplicate-handling mechanism in the provider contract; do not simply verify that the mock received two calls and conclude that retrying is safe.

## 10. Common Mistakes and How to Fix Them

| Symptom | Cause | How to Handle |
| --- | --- | --- |
| Service unit tests pass, but real API fails | Only the port was mocked; the adapter was never tested | Add adapter tests using a mock HTTP server |
| Adapter test does not match expectation | The adapter used a different builder than the one bound to the server | Bind and inject the exact same `RestClient.Builder` |
| Request URL has wrong query parameters | URI was built or encoded incorrectly | Assert URL/query in adapter tests |
| JSON response becomes `null` | Missing converter or incompatible DTO/field | Check Jackson dependency, content type, and DTO |
| HTTP 503 leaks a Spring exception type into the service | Adapter has not mapped errors to the application contract | Map `RestClientException` to the port's exception |
| Test accidentally calls the real provider | Client is not bound to mock server or test uses a real base URL | Use a test base URL and mock server; never fall back to production endpoints |
| Mockito test has to stub the entire HTTP fluent chain | Wrong layer mocked | Mock the port in unit tests; use a mock server for the adapter |
| `verify(port).quoteFor(...)` interpreted as HTTP having been sent | Verification only applies to the mock port | Use adapter tests to verify HTTP requests |
| Test only asserts response without `server.verify()` | Request expectations may not have been exercised as intended | Call `server.verify()` after Act |
| Response fixture no longer matches the API | Provider contract changed | Track OpenAPI/version and update adapter contract tests |

## 11. Workflow for Designing Tests for HTTP Dependencies

1. **Identify business behavior:** What data or side effect does the service need from the external system?
2. **Create a port in domain language:** Do not let the business interface expose `RestClient`, HTTP status codes, or provider DTOs.
3. **Unit test the service with Mockito:** Stub responses for each scenario, assert results, and verify important interactions.
4. **Test the adapter separately:** Instantiate the real client, bind `MockRestServiceServer`, and verify method, URI, headers, request body if any, status, and JSON mapping.
5. **Test failures intentionally:** 4xx/5xx, empty/malformed responses, timeouts, or network exceptions per the application contract.
6. **Check production configuration:** Base URL, auth, TLS, timeouts, proxies, and secrets are configured outside code.
7. **Choose outer-layer tests when needed:** WireMock/MockWebServer for transport; controlled contract/smoke tests when verification against the provider is required.
8. **Keep verification proportionate:** Do not lock service tests to how the adapter builds URLs; do not use unit tests mocking the port to claim the HTTP contract has been verified.

## 12. Practice Exercises

1. **Change the port response:** In the unit test, have `quoteFor("HN", 3)` return `ShippingQuote(34_000)` and check the total for an order below the threshold. Explain why no Spring context is needed.
2. **Free-shipping threshold:** Write a test with `subtotalVnd = 500_000`, do not stub the port, and use `verifyNoInteractions(...)`. Which clause in the contract makes this verification meaningful?
3. **Wrong URL:** In the adapter, intentionally change `/v1/quotes` to `/v2/quotes`. Which `MockRestServiceServer` test catches the bug? Why do the service's Mockito unit tests not catch it?
4. **Wrong JSON field:** Change `feeVnd` to `shippingFee` in the fixture without changing the DTO. Determine what the adapter does and write an assertion rejecting a response missing the fee.
5. **HTTP 503:** Keep the `SERVICE_UNAVAILABLE` response, verify that the adapter translates it into `ShippingProviderUnavailableException` and preserves the cause for diagnostics.
6. **Compare mocking the client vs. mocking the server:** Write a test stubbing `RestClient`'s fluent chain, then compare its scope of assurance against a test using `MockRestServiceServer`.
7. **Choose WireMock/MockWebServer:** If you need to verify timeouts or retries over sockets, explain why a transport-layer mock server is more suitable than `MockRestServiceServer`.
8. **Refactor to another provider:** Keep `ShippingQuotePort` unchanged and swap out the HTTP adapter implementation. Identify which unit tests need no changes and which adapter tests need updating.

### Self-Assessment Checklist

- [ ] The service depends on a business port, not directly on `RestClient`.
- [ ] Unit tests use Mockito to mock the port and do not claim to have tested HTTP.
- [ ] Adapter tests run the real adapter/client against a mock HTTP server.
- [ ] I verify method, URI/query, headers, and response mapping.
- [ ] I verify error statuses and how the adapter translates exceptions.
- [ ] `MockRestServiceServer` is bound to the exact builder used by the adapter.
- [ ] I understand that adapter tests do not prove the real provider, DNS, TLS, or production credentials.
- [ ] I do not use `verify(port)` as proof that an HTTP request was sent.
- [ ] I keep expected values independent and verify only interactions belonging to the contract.

**Remember:** Mock **HTTP call ports at the adapter boundary** by having the service depend on a business port. In unit tests, use Mockito to mock the port to isolate the service; in adapter tests, use `MockRestServiceServer` to execute the HTTP adapter and verify requests/responses without hitting the real network. Placing the right test double at the right layer tests both business rules and the HTTP contract without coupling tests excessively to implementation details.
