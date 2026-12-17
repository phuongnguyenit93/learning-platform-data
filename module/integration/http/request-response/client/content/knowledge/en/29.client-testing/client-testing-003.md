# WireMock or MockWebServer to Simulate Target Servers

## 1. Why Simulate the Target Server When Testing an HTTP Client?

In the **Client Testing** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, the goal is to design reliable HTTP clients for service-integrating applications: building URIs, headers, methods, and bodies; reading responses; authentication; managing timeouts, retries, connection pools, and handling abnormal network failures.

An HTTP client needs more than just testing "calling a method returns an object." It must send the right request to the right origin, using the right HTTP method, path/query/headers/body, read the right status and schema, and handle error responses, timeouts, redirects, connection resets, rate limits, and other abnormal situations.

Calling production APIs directly in unit tests is a poor choice:

- Tests depend on the Internet, DNS, VPN, credentials, quotas, and provider availability.
- External data changes can make tests pass or fail unpredictably.
- You cannot actively instruct an upstream to return 429, delay headers, send malformed JSON, or drop connections mid-body.
- Tests may trigger real side effects such as payments, order creation, or sending emails.
- CI should not require production API keys/certificates to run basic test suites.
- When a failure happens, it is hard to tell whether the bug is in the client or the external system.

**WireMock** and **MockWebServer** are two popular tools for running a fake HTTP server right inside tests. The real client under test sends requests to the local server, which returns test-defined responses and records received requests.

### 1.1. Learning Objectives

After this lesson, you can:

1. Choose between WireMock and MockWebServer based on testing needs.
2. Start the server on a dynamic port instead of hardcoding conflicting ports.
3. Stub responses by method, path, query, headers, and body.
4. Verify that the client sent the right request and call count.
5. Simulate 2xx/4xx/5xx responses, malformed JSON, header/body delays, connection resets, and redirects.
6. Test timeouts, retries, idempotency, authentication, and pagination.
7. Use the same local server to test JDK `HttpClient`, Spring `RestClient`, and `WebClient`.
8. Manage server lifecycle/resets, request journals, scenario states, and test isolation.
9. Distinguish unit tests, HTTP adapter tests, contract tests, and integration tests.
10. Design stable tests that run in CI without calling real upstreams.

### 1.2. Test Flow Diagram

~~~mermaid
sequenceDiagram
    participant T as JUnit test
    participant C as HTTP client under test
    participant M as WireMock / MockWebServer
    T->>M: Start server on dynamic port
    T->>C: Inject base URL from test server
    T->>C: Call real client method
    C->>M: HTTP request over local socket
    M-->>C: Stubbed status, headers and body
    C-->>T: Typed result or exception
    T->>M: Verify received request and count
    T->>M: Stop server / release resources
~~~

This is a test with **real HTTP transport** on the client side. The server is simulated; the client is not mocked at the method boundary. Therefore, the test can catch URI encoding bugs, header bugs, serialization/deserialization errors, and certain real network behaviors.

## 2. How Do WireMock and MockWebServer Differ?

Both simulate an HTTP server, though their organization and strengths differ somewhat.

| Criterion | WireMock | MockWebServer |
| --- | --- | --- |
| Model | Stub server with request matching/response rules DSL | Lightweight server with a queue of `MockResponse` objects |
| Starting point | Declare request conditions and response | Enqueue responses in request order |
| Matching | Method, URL, query, headers, body, JSONPath, XPath, regex, custom matchers | Usually enqueues responses; can pull `RecordedRequest` for assertions |
| Verification | DSL verify and request journal | Read `RecordedRequest` and inspect manually |
| Stateful flows | Scenarios, state transitions | Enqueue response sequences or manage state manually |
| Fault simulation | Fixed/random delay, faults, scenarios, proxy features depending on edition/version | Delays, socket policies, throttling, disconnect |
| Proxy/recording | Advanced proxy/recording/stubbing features | Focused on client testing and request capture |
| Best fit | APIs with many rules, diverse request shapes, contract-like stubs | Lean client tests, queued responses, and checking sent requests |
| Setup cost | Richer DSL, server configuration | Lightweight and simple |

### 2.1. When to Choose WireMock

WireMock fits well when:

- Many tests need stubs using complex request matching.
- You need to verify that query parameters or JSON fields hold specific values.
- You need to manage API states across multiple requests, such as 503 first then 200.
- You need a request journal, scenarios, fixed/random delays, or fault responses.
- Multiple teams want to share stub definitions or run a standalone server.

### 2.2. When to Choose MockWebServer

MockWebServer fits well when:

- You want a small server that starts inside a test and allocates a dynamic port automatically.
- Testing a client that sends requests and receives responses in enqueued order.
- You need to inspect raw request lines, headers, body, and sequences.
- You need to simulate delays, throttling, disconnects, or no-response.
- You want to test JDK/Spring/OkHttp/Apache clients without a large stub DSL.

### 2.3. No Need to Use Both in the Same Test

Both tools solve largely the same problem. Pick one according to project style. A single repository might use WireMock for API contract stubs and MockWebServer for streaming/connection behavior tests if there is a clear reason; do not add both just to write the same happy-path test twice.

## 3. Tests Must Use the Real Client and a Fake Server

A pure unit test might mock the port:

~~~java
when(catalogPort.getProduct(any()))
        .thenReturn(product);
~~~

This is useful for testing business orchestration, yet **does not check the HTTP protocol**. It cannot detect if the client sent the wrong path, omitted the `Authorization` header, serialized JSON incorrectly, or failed to close the body.

With WireMock/MockWebServer:

~~~text
Test
  -> real CatalogHttpAdapter
      -> real RestClient / WebClient / JDK HttpClient
          -> local HTTP server (fake upstream)
              -> deterministic stub response
~~~

### 3.1. Test Boundaries

| Test type | Where is the mock/fake? | What needs proving |
| --- | --- | --- |
| Domain unit | Fake application ports | Business rules |
| Application unit | Fake downstream ports | Orchestration order, fallback, idempotency |
| HTTP adapter test | Fake server, real HTTP client | Method/path/header/body/status/DTO mapping |
| Transport integration | Fake server/network fixture | Timeouts, redirects, pooling, TLS, resets, cancellation |
| Provider contract test | Provider/consumer contract artifacts | Schema/semantics compatibility |
| End-to-end test | Staging services or dedicated environment | Wiring and deployment behavior |

WireMock/MockWebServer **do not replace** domain tests and do not prove the real upstream is working properly. They verify client behavior against defined HTTP exchanges.

## 4. Dependencies: Choosing Versions Per Project

Gradle examples use Java 17+ and JUnit 5. Versions are illustrative; use versions managed by your project's version catalog/BOM.

### 4.1. WireMock 3.x

~~~kotlin
dependencies {
    testImplementation("org.wiremock:wiremock:3.13.2")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
}
~~~

WireMock artifacts and class packages changed across major versions. In WireMock 3.x, the JUnit 5 extension is in package `org.wiremock.junit5.WireMockExtension`; DSL classes still use package `com.github.tomakehurst.wiremock.client`. Check the docs for your exact minor version when choosing dependencies.

### 4.2. MockWebServer 4.x

~~~kotlin
dependencies {
    testImplementation("com.squareup.okhttp3:mockwebserver:4.12.0")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
}
~~~

MockWebServer 4.x uses package `okhttp3.mockwebserver`. MockWebServer 5.x has package/API changes (such as package `mockwebserver3` in the newer line); do not mix 4.x code with a 5.x dependency.

### 4.3. Spring Test Dependencies

~~~kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.wiremock:wiremock:3.13.2")
    // Or:
    testImplementation("com.squareup.okhttp3:mockwebserver:4.12.0")
}
~~~

You do not need `@SpringBootTest` for every adapter test. You can instantiate the adapter and `RestClient`/`WebClient` directly for fast tests, then add a few Spring context tests to verify wiring/configuration.

## 5. WireMock JUnit 5: Starting the Server on a Dynamic Port

Never hardcode `localhost:8089` in tests. Two test suites running in parallel can collide on the port; developer machines or CI might also already use that port.

### 5.1. Extension with Dynamic Port

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.RegisterExtension;
import org.wiremock.junit5.WireMockExtension;

import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.wireMockConfig;

class CatalogWireMockTest {

    @RegisterExtension
    static WireMockExtension wireMock =
            WireMockExtension.newInstance()
                    .options(wireMockConfig().dynamicPort())
                    .build();

    @Test
    void serverHasDynamicBaseUrl() {
        String baseUrl = "http://localhost:" + wireMock.port();

        // Provide this baseUrl to the HTTP client under test.
        // Do not hardcode the port.
        org.junit.jupiter.api.Assertions.assertTrue(
                baseUrl.startsWith("http://"));
    }
}
~~~

A static extension typically creates one server per class; method-level lifecycle depends on extension configuration. If tests need HTTPS, add dynamic HTTPS port configuration and trust fixtures. If multiple independent servers are needed, create separate extensions/fixtures and ensure they shut down after tests.

### 5.2. Resetting Mappings and Request Journal

The WireMock JUnit Jupiter extension resets stubs and the request journal before each test method by default. If you change reset behavior, configure it explicitly for your version. With a standalone server, you can call:

~~~java
wireMockServer.resetAll();
~~~

`resetAll()` clears stubs and the request journal; if you only want to clear recorded requests while keeping mappings, use the journal reset API for your version. Never let an earlier test leave scenario state or stubs affecting subsequent tests.

### 5.3. Passing the Base URL into Test Configuration

~~~java
RestClient client = RestClient.builder()
        .baseUrl("http://localhost:" + wireMock.port())
        .build();
~~~

In Spring Boot context tests, use a dynamic property source to inject the URL constructed from `http://localhost:` and `wireMock.port()` into the upstream property; never edit `application-prod.yml` or alter production config just for tests.

## 6. WireMock: Stubbing Requests with the DSL

WireMock declares rules: when a request matches method/path/header/body, return the configured response. Tests therefore verify both returned data and the **request the client actually sent**.

### 6.1. Stubbing GET JSON and Verifying the Request

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;

@Test
void returnsCatalogProduct() {
    wireMock.stubFor(get(urlPathEqualTo("/v1/products/SKU-17"))
            .withHeader("Accept", containing("application/json"))
            .willReturn(aResponse()
                    .withStatus(200)
                    .withHeader("Content-Type", "application/json")
                    .withBody("""
                            {"sku":"SKU-17",
                             "price_minor":125000,
                             "currency_code":"VND"}
                            """)));

    Product product = catalog.getProduct(new ProductId("SKU-17"));

    assertEquals("SKU-17", product.id().value());
    assertEquals(125000, product.unitPrice().minorUnits());
    wireMock.verify(1, getRequestedFor(
            urlPathEqualTo("/v1/products/SKU-17")));
}
~~~

`urlEqualTo(...)` matches both URL and query; `urlPathEqualTo(...)` matches the path, while queries can be checked with `withQueryParam(...)`. Choose matchers per the API contract so tests do not overlook wrong queries.

### 6.2. Query Parameters and JSON Body

~~~java
wireMock.stubFor(get(urlPathEqualTo("/v1/quotes"))
        .withQueryParam("sku", equalTo("SKU-17"))
        .withQueryParam("quantity", equalTo("2"))
        .willReturn(okJson("""
                {"amountMinor":20000,"currency":"VND"}
                """)));

wireMock.stubFor(post(urlPathEqualTo("/v1/payments"))
        .withHeader("Content-Type", containing("application/json"))
        .withRequestBody(matchingJsonPath(
                "$.orderId", equalTo("order-17")))
        .withRequestBody(matchingJsonPath(
                "$.amount.minorUnits", equalTo("145000")))
        .willReturn(created().withBody("""
                {"paymentId":"pay-17","status":"AUTHORIZED"}
                """)));
~~~

JSONPath matchers check structure without depending on whitespace or object key order. If using full JSON equality, decide clearly whether array order and extra fields belong to the contract. Test URI encoding with reserved characters, Unicode, and spaces.

### 6.3. Authentication Headers

~~~java
wireMock.stubFor(get(urlPathEqualTo("/v1/profile"))
        .withHeader("Authorization",
                equalTo("Bearer test-token"))
        .willReturn(okJson("""
                {"id":"user-17","active":true}
                """)));
~~~

Use only fake tokens in tests. Never put production credentials into fixtures, test reports, or CI logs. You can verify just the `Bearer` scheme if the test does not need to assert an exact token.

### 6.4. Verifying Request Count

~~~java
wireMock.verify(1, postRequestedFor(
        urlPathEqualTo("/v1/payments")));
wireMock.verify(0, postRequestedFor(
        urlPathEqualTo("/v1/payments"))
        .withRequestBody(matchingJsonPath(
                "$.orderId", equalTo("wrong-order"))));
~~~

WireMock requires the request journal for `verify`. If the journal is disabled or reset mid-test, `verify` loses its evidence. Always assert the typed result/exception alongside request counts.

## 7. MockWebServer: Enqueuing Responses and Inspecting Requests

MockWebServer uses a response queue: the first request gets the first response, the second request gets the next. You then pull `RecordedRequest` to verify method/path/headers/body.

### 7.1. JUnit 5 Fixture

~~~java
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;

class CatalogMockWebServerTest {
    private MockWebServer server;
    private CatalogHttpAdapter catalog;

    @BeforeEach
    void setUp() throws Exception {
        server = new MockWebServer();
        server.start();

        var client = RestClient.builder()
                .baseUrl(server.url("/").toString())
                .build();

        catalog = new CatalogHttpAdapter(
                client, new ObjectMapper());
    }

    @AfterEach
    void tearDown() throws Exception {
        server.shutdown();
    }
}
~~~

Use the dynamic port from `server.url("/")`. Do not share a single mutable server across parallel tests without isolation. Adapter/DTO in the snippet are illustrative application types.

## 8. Simulating Network Faults with WireMock

A good fake server must simulate transport/protocol errors, not just return successful JSON.

### 8.1. Fixed Delay and Random Delay

~~~java
wireMock.stubFor(get(urlPathEqualTo("/v1/slow"))
        .willReturn(aResponse()
                .withStatus(200)
                .withFixedDelay(700)
                .withBody("{\"ok\":true}")));

wireMock.stubFor(get(urlPathEqualTo("/v1/jitter"))
        .willReturn(aResponse()
                .withStatus(200)
                .withUniformRandomDelay(100, 900)
                .withBody("{\"ok\":true}")));
~~~

Fixed delays suit timeout checks with clear thresholds. Random delays are useful for resilience/soak tests but easily cause flakiness if placed in ordinary unit tests. Keep random/fault tests in a separate suite, set clear bounds, and assert by outcome rather than exact milliseconds.

### 8.2. Connection Faults

WireMock provides fault modes depending on version, such as empty response, malformed response chunk, connection reset, and random data then close. For example:

~~~java
import com.github.tomakehurst.wiremock.http.Fault;

wireMock.stubFor(get(urlPathEqualTo("/v1/reset"))
        .willReturn(aResponse()
                .withFault(Fault.CONNECTION_RESET_BY_PEER)));
~~~

Fault injection does not necessarily behave identically to a real router/firewall; tests must assert that the client classifies the transport failure and releases resources. WireMock notes that `CONNECTION_RESET_BY_PEER` can be inconsistent on Windows and sometimes causes connections to hang rather than reset. When CI runs on Windows, prefer `EMPTY_RESPONSE`/`MALFORMED_RESPONSE_CHUNK` or run reset tests in an appropriate environment. Check the enum/API for your WireMock version as fault support may vary.

### 8.3. Invalid Response Headers/Body

~~~java
wireMock.stubFor(get(urlPathEqualTo("/v1/html-error"))
        .willReturn(aResponse()
                .withStatus(502)
                .withHeader("Content-Type", "text/html")
                .withBody("<html>gateway error</html>")));

wireMock.stubFor(get(urlPathEqualTo("/v1/bad-json"))
        .willReturn(aResponse()
                .withStatus(200)
                .withHeader("Content-Type", "application/json")
                .withBody("{ invalid json")));

wireMock.stubFor(get(urlPathEqualTo("/v1/oversized"))
        .willReturn(aResponse()
                .withStatus(200)
                .withHeader("Content-Type", "application/json")
                .withBody("x".repeat(1024 * 1024))));
~~~

Tests ensure the client caps response bytes, does not deserialize invalid bodies into default DTOs, and keeps status/route/correlation metadata safe.

### 8.4. Redirects

~~~java
wireMock.stubFor(get(urlPathEqualTo("/v1/redirect"))
        .willReturn(temporaryRedirect(
                "https://other.example/private")));
~~~

For security tests, configure the client not to follow redirects or check an origin allowlist. Verify the target server does not receive unintended `Authorization`/`Cookie` headers. A WireMock local HTTP server alone cannot prove every TLS/redirect behavior of the production connector; use a local HTTPS fixture and the actual production transport for critical cases.

## 9. MockWebServer: Delays, Throttling, and Socket Policies

MockWebServer 4.x provides knobs to simulate network conditions:

~~~java
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.SocketPolicy;

server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeadersDelay(500, TimeUnit.MILLISECONDS)
        .setBody("{\"ok\":true}"));

server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setBodyDelay(500, TimeUnit.MILLISECONDS)
        .setBody("{\"ok\":true}"));

server.enqueue(new MockResponse()
        .setResponseCode(200)
        .throttleBody(128, 100, TimeUnit.MILLISECONDS)
        .setBody("a large response"));

server.enqueue(new MockResponse()
        .setSocketPolicy(SocketPolicy.DISCONNECT_AFTER_REQUEST));
~~~

API/`SocketPolicy` names change across MockWebServer major versions. Check the Javadoc for your exact version. Some policies may not be compatible with TLS, HTTP/2, or specific body framings.

### 9.1. Headers Delay vs. Body Delay

- `setHeadersDelay(...)` holds back response headers; the client may time out before knowing the status.
- `setBodyDelay(...)` sends headers first and delays the body; the client may know HTTP 200 yet the body is still slow.
- `throttleBody(...)` limits the rate at which the body is emitted.
- `SocketPolicy.DISCONNECT_AFTER_REQUEST` closes the socket after receiving the request; this can produce an error before any response.

### 9.2. Disconnect Mid-Body

Use the version-appropriate policy (e.g., disconnect during response body) or a response body streamed/closed in a controlled way. Verify the client does not treat a truncated body as valid JSON, closes the body stream, and does not hold pooled connections indefinitely.

### 9.3. No Response and Timeouts

A policy that sends no response can test read/response timeouts. Both the client and the test waiting for the request must have finite timeouts. Do not let the test suite hang if the client never finishes.

## 10. Testing JDK HttpClient with MockWebServer

Example checking that the JDK client sends the request and separates headers-ready from body consumption. This is an integration test for an HTTP adapter, not a DNS/TLS phase breakdown test.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.io.InputStream;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.TimeUnit;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

@Test
void jdkClientUsesServerUrlAndExpectedHeaders() throws Exception {
    try (MockWebServer server = new MockWebServer()) {
        server.start();
        server.enqueue(new MockResponse()
                .setResponseCode(200)
                .addHeader("Content-Type", "application/json")
                .setBody("{\"available\":true}"));

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder(
                        server.url("/v1/stock/SKU-17").uri())
                .timeout(Duration.ofSeconds(3))
                .header("Accept", "application/json")
                .GET()
                .build();

        long started = System.nanoTime();
        HttpResponse<InputStream> response = client.send(
                request, HttpResponse.BodyHandlers.ofInputStream());
        long headersReady = System.nanoTime();

        try (InputStream body = response.body()) {
            byte[] bytes = body.readNBytes(4097);
            long bodyConsumed = System.nanoTime();

            assertEquals(200, response.statusCode());
            assertTrue(bytes.length <= 4096);
            assertTrue(headersReady >= started);
            assertTrue(bodyConsumed >= headersReady);
        }

        RecordedRequest recorded =
                server.takeRequest(1, TimeUnit.SECONDS);

        assertNotNull(recorded);
        assertEquals("GET", recorded.getMethod());
        assertEquals("/v1/stock/SKU-17", recorded.getPath());
        assertEquals("application/json",
                recorded.getHeader("Accept"));
    }
}
~~~

Use the same `HttpClient` across multiple requests when checking keep-alive. Creating a new client per test still checks protocol correctness but cannot test connection reuse. Java 21 has a client close lifecycle API; Java 17 lacks that same API, so manage lifecycle according to your target JDK.

## 11. Testing Spring RestClient with MockWebServer

You can instantiate `RestClient` with the server's base URL and verify requests/responses without a full Spring context.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

@Test
void restClientSerializesRequestAndMapsResponse() throws Exception {
    try (MockWebServer server = new MockWebServer()) {
        server.start();
        server.enqueue(new MockResponse()
                .setResponseCode(201)
                .addHeader("Content-Type", "application/json")
                .setBody("""
                        {"paymentId":"pay-17",
                         "status":"AUTHORIZED"}
                        """));

        RestClient client = RestClient.builder()
                .baseUrl(server.url("/").toString())
                .build();

        PaymentResponse result = client.post()
                .uri("/v1/payments")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .body(new PaymentRequest("order-17", 145000))
                .retrieve()
                .body(PaymentResponse.class);

        assertNotNull(result);
        assertEquals("pay-17", result.paymentId());

        RecordedRequest request =
                server.takeRequest(1, TimeUnit.SECONDS);

        assertNotNull(request);
        assertEquals("POST", request.getMethod());
        assertEquals("/v1/payments", request.getPath());
        assertTrue(request.getHeader("Content-Type")
                .startsWith("application/json"));
        assertTrue(request.getBody().readUtf8()
                .contains("\"orderId\":\"order-17\""));
    }
}
~~~

`PaymentRequest` and `PaymentResponse` are illustrative application DTOs. In real tests, parse JSON with Jackson/JSONAssert instead of substring checks if structural/numeric precision comparison is needed. Test 4xx/5xx statuses with the adapter's error handler, not just the happy path.

### 11.1. Verifying `retrieve()` vs. `exchange()` Semantics

Spring `RestClient.retrieve()` uses status handlers for default/custom error statuses. `exchange()` passes the response to a callback and does not apply status handlers configured for `retrieve`; therefore, tests for adapters using `exchange` must verify handling of 404/429/503 and proper body consumption/closing lifecycle.

## 12. Testing Spring WebClient with MockWebServer

`WebClient` returns a publisher; you must subscribe/await in tests and never call `block` on an event-loop thread. In a synchronous JUnit test, `block(Duration)` may be called on the test thread with a finite deadline.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;

@Test
void webClientSendsRequestAndReadsJson() throws Exception {
    try (MockWebServer server = new MockWebServer()) {
        server.start();
        server.enqueue(new MockResponse()
                .setResponseCode(200)
                .addHeader("Content-Type", "application/json")
                .setBody("{\"available\":true}"));

        WebClient client = WebClient.builder()
                .baseUrl(server.url("/").toString())
                .build();

        StockResponse result = client.get()
                .uri("/v1/stock/{sku}", "SKU-17")
                .retrieve()
                .bodyToMono(StockResponse.class)
                .block(Duration.ofSeconds(2));

        assertNotNull(result);
        assertTrue(result.available());

        RecordedRequest request =
                server.takeRequest(1, TimeUnit.SECONDS);
        assertNotNull(request);
        assertEquals("GET", request.getMethod());
        assertEquals("/v1/stock/SKU-17", request.getPath());
    }
}
~~~

In reactive test suites, prefer `StepVerifier` to assert success/error/cancellation without blocking. Never use `block()` inside a production reactive pipeline; the test thread is a different context.

## 13. Deeper Request Matching: Headers, Cookies, Query, and Content Type

An overly broad stub can let a client test pass despite a broken request. Do not just stub every GET to a path and return 200; verify every contract-relevant part.

~~~java
wireMock.stubFor(get(urlPathEqualTo("/v1/items"))
        .withHeader("Accept", containing("application/json"))
        .withHeader("X-Api-Version", equalTo("2025-01"))
        .withHeader("X-Correlation-Id",
                matching("[A-Za-z0-9-]{8,64}"))
        .willReturn(okJson("{\"items\":[]}")));
~~~

If the API allows repeated query keys, check counts/values per contract. For cookies, use fake cookies and verify session scoping; do not share a `CookieStore` across users for convenience. For JSON money, distinguish numbers, decimal scale, and strings; do not use substring checks when checking type/numeric precision.

## 14. WireMock Mappings and Reusable Stubs

When multiple tests share response fixtures, you can store JSON mappings or helper builders.

~~~json
{
  "request": {
    "method": "GET",
    "urlPath": "/v1/products/SKU-17",
    "headers": {
      "Accept": {"contains": "application/json"}
    }
  },
  "response": {
    "status": 200,
    "headers": {"Content-Type": "application/json"},
    "jsonBody": {
      "sku": "SKU-17",
      "price_minor": 125000,
      "currency_code": "VND"
    }
  }
}
~~~

Mapping files are useful for large/reusable stubs or standalone WireMock. For small tests, the Java DSL can be easier to read. Avoid helpers like `stubEverythingTo200` that erase the request contract. If multiple stubs match, use explicit priority/rules and check unmatched requests per your version.

## 15. Unmatched Requests: Turning Wrong Requests into Clear Test Failures

If WireMock finds no matching stub, the server may return a default response. A test asserting only an exception might pass mistakenly when the client calls the wrong path. Verify the request journal:

~~~java
wireMock.verify(1, getRequestedFor(
        urlPathEqualTo("/v1/products/SKU-17")));
~~~

On failure, print sanitized unmatched request details; never print `Authorization`/`Cookie` or sensitive bodies. Verify what belongs to the contract: method, path, important query parameters, security headers, body fields, and call count. Avoid asserting auto-generated headers like `User-Agent` unless part of the contract.

With concurrent requests, do not rely on request queue ordering if order is not guaranteed; correlate by request ID or test fixture.

## 16. TLS, Proxy, and Redirects: Testing the Right Transport Stack

WireMock/MockWebServer support HTTPS depending on version, yet TLS tests must use **the same transport implementation** as production.

### 16.1. HTTPS Test Fixture

1. Create a dedicated test CA/certificate for the local hostname.
2. Configure the fake server to use that certificate.
3. Configure the test client to trust only that CA within test scope.
4. Assert valid requests succeed.
5. Test hostname mismatch or an untrusted CA and assert TLS failure.
6. For mTLS, test both a valid client certificate and a missing/wrong certificate.

Never use a trust-all `SSLContext` or disable hostname verification to make tests pass. Test certificates/keys must never be production material.

### 16.2. Proxies and Redirects

If the application uses a proxy, create a dedicated proxy fixture or a test environment capable of recording request/tunnel behavior. Check that the client connects to the right proxy, forwards the right origin, and does not leak credentials.

Test 301/302/307/308 per policy. 307/308 typically preserve method/body; 301/302 behave differently across clients. Do not assume all redirects handle POST identically. Bound hops and origin allowlists; do not forward `Authorization`/`Cookie` to untrusted origins.

### 16.3. TLS Identity Differs from Application Authentication

An mTLS certificate is transport identity; a Bearer/API token is application authentication. Test handshake/trust separately from `Authorization` audience. HTTP 401 after successful TLS is completely different from a TLS handshake failure.

## 17. Timeouts, Cancellation, and Resource Cleanup

A good timeout test checks both the outcome and the resources after the operation finishes.

| Timeout | Fake-server setup | What to assert |
| --- | --- | --- |
| Connect | Closed port or network fixture dropping packets | Connect failure/timeout |
| Headers/response | Delay headers/no response | Timeout before headers |
| Body/read | Fast headers, delayed/throttled body | Headers may arrive, body incomplete |
| Pool acquire | Small max pool, hold open response unclosed | Pending acquire failure |
| Overall deadline | Multiple attempts + backoff | Operation stops when budget expires |
| Test wait | `takeRequest` with timeout | Test fails fast if request never arrives |

### 17.1. WebClient Cancellation

~~~java
import org.springframework.core.io.buffer.DataBuffer;

StepVerifier.create(
        webClient.get()
                .uri("/v1/stream")
                .retrieve()
                .bodyToFlux(DataBuffer.class))
        .thenRequest(1)
        .thenCancel()
        .verify(Duration.ofSeconds(2));
~~~

Use Reactor `StepVerifier` to assert success/error/cancellation. If consuming `DataBuffer` manually, follow release semantics; never hold pooled buffers after cancellation. Never call `block` on a Reactor Netty event loop.

### 17.2. JDK InputStream and Apache Responses

With JDK `BodyHandlers.ofInputStream()`, use try-with-resources on the response body. With Apache responses/entities, close the response or use response handler APIs that guarantee connection release. With `RestClient.exchange()`, consume the body inside the callback and follow the framework's lifecycle.

### 17.3. Asserting Pool Recovery

After a timeout or cancel, verify that subsequent requests still succeed, active/pending counts do not grow unbounded, and leak detectors report no errors. A pool may keep idle keep-alive connections; a non-zero idle count is normal. Do not just assert `idle=0`.

## 18. Test Isolation, Parallel Execution, and Avoiding Flaky Tests

- Use dynamic ports and per-class/per-test server lifecycles.
- If sharing a static server, reset stubs, request journal, and scenario state between tests.
- Never share a mutable response queue across tests running in parallel.
- MockWebServer delivers responses in request arrival order, not task creation order; concurrent tests need correlation IDs or an appropriate dispatcher.
- Use latches/barriers or bounded awaits instead of `Thread.sleep` for synchronization.
- Each test defines its own stubs, expected calls, scenario states, and fake clocks.
- Always stop servers, dispose clients/providers, and clean up temp files.
- Never depend on test execution order; never carry tokens/sessions over from previous tests.

### 18.1. Request Journal and Scenario Reset

When a WireMock instance is shared, `verify` on the journal may see requests from other tests. Prefer per-test servers or serialize tests needing shared mutable state. Reset using the right API for your version; `resetAll` typically clears both stubs and the journal.

### 18.2. Timeouts with Sufficient Margin

Set server delays noticeably larger than client timeouts (e.g., 700 ms vs. 150 ms), avoiding margins of just a few milliseconds. Never assert exact elapsed times because OS scheduling, GC, and CI load vary.

## 19. Test Matrix for an HTTP Client

Organize the suite by independent behaviors:

- Happy path: 200 + valid JSON.
- Status mapping: 400/401/403/404/409/412/422/429/5xx.
- Body: empty, malformed, oversized, truncated, wrong content type.
- Request: URI encoding, query, Accept, Content-Type, Authorization, idempotency.
- Pagination: `nextCursor`, end-of-list, repeated cursor, invalid page size.
- Retry: retryable/non-retryable, `Retry-After`, max attempts, deadline.
- Concurrency: batch size, bounded calls, ordering, duplicate IDs.
- Transport: header/body delays, reset, TLS, redirects, proxy, pool saturation.
- Lifecycle: cancellation, body close, server shutdown, connection reuse.

You do not need the full Cartesian product of combinations. Select representative cases for each boundary and high-risk combinations, such as 429 + `Retry-After` + overall deadline, or POST timeout + idempotency.

## 20. Spring Boot Context Tests: Injecting Dynamic Base URLs

When you need to test configuration binding, qualifiers, and bean wiring, start the fake server in test scope and feed its URL into Spring's `Environment`. Never modify production URLs for testing.

~~~java
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.AfterAll;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

@SpringBootTest
class CatalogClientContextTest {
    private static final MockWebServer SERVER = startServer();

    private static MockWebServer startServer() {
        MockWebServer server = new MockWebServer();
        try {
            server.start();
            return server;
        } catch (java.io.IOException error) {
            throw new ExceptionInInitializerError(error);
        }
    }

    @AfterAll
    static void stopServer() throws Exception {
        SERVER.shutdown();
    }

    @DynamicPropertySource
    static void integrationProperties(
            DynamicPropertyRegistry registry) {
        registry.add(
                "integration.catalog.base-url",
                () -> SERVER.url("/").toString());
    }
}
~~~

The static server starts before Spring creates the context needing the property. If setup might fail partway through, use an extension/fixture managing lifecycle to avoid server leaks. Property names must match the application's binding class.

### 20.1. Never Use a Fixed Port in CI

Dynamic ports allow tests to run in parallel and avoid collisions. Supply the base URL via constructor/property source of that test scope; never write the port into a shared file for other tests to read.

### 20.2. Separating Context Tests from Adapter Contract Tests

A full Spring context test is usually slower. Maintain unit tests that instantiate the adapter directly, a small context test verifying properties/qualifiers/request factories, and just enough integration tests to verify bean lifecycles.

## 21. Testing Timeouts and Latency Without Making the Suite Flaky

Timeout tests usually require responses slower than the client timeout. Use a local server with a sufficiently wide margin, and do not assert exact durations.

### 21.1. MockWebServer Header Delays

~~~java
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeadersDelay(700, TimeUnit.MILLISECONDS)
        .setBody("{\"ok\":true}"));

HttpRequest request = HttpRequest.newBuilder(
                server.url("/slow-headers").uri())
        .timeout(Duration.ofMillis(150))
        .GET()
        .build();

assertThrows(HttpTimeoutException.class, () ->
        httpClient.send(
                request, HttpResponse.BodyHandlers.ofString()));
~~~

The 150 ms client timeout is shorter than the 700 ms header delay; CI scheduling may affect observed elapsed time, yet the outcome must be a timeout per contract. Clean up the server/queue when the client aborts.

### 21.2. Body Delay Differs from Headers Delay

~~~java
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setBodyDelay(700, TimeUnit.MILLISECONDS)
        .setBody("{\"ok\":true}"));
~~~

Use `BodyHandlers.ofInputStream()` or streaming `WebClient` to verify that headers can be ready before body EOF. With `ofString()` or `bodyToMono(String.class)`, completion typically waits for the body, so timing differs.

### 21.3. Timeouts Are Not Sleep Assertions

Do not write tests that call a method and assert duration under 200 ms with tight thresholds. Verify the timeout exception/outcome, bounded retries, and cancellation. Only use wide duration bounds when needed, never to benchmark inside a unit suite.

### 21.4. Pool Acquire Timeout

To test pool waits, configure a small max pool size, hold a response body unconsumed, and send a second request. Assert the pending acquire timeout and pool metrics if enabled. Sleeping inside an HTTP handler creates a response delay, not a pool wait.

## 22. Retries and Idempotency: Checking Attempt Counts and Stable Keys

A retry test must prove: which errors are eligible for retry, attempts stay within budget, and mutation replays use a stable idempotency key per logical operation.

### 22.1. GET: 503 Then 200

~~~java
server.enqueue(new MockResponse().setResponseCode(503));
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .addHeader("Content-Type", "application/json")
        .setBody("{\"available\":true}"));

StockResponse result = retryingStockClient.get("SKU-17");
assertTrue(result.available());

RecordedRequest first = server.takeRequest(1, TimeUnit.SECONDS);
RecordedRequest second = server.takeRequest(1, TimeUnit.SECONDS);

assertNotNull(first);
assertNotNull(second);
assertEquals("GET", first.getMethod());
assertEquals("GET", second.getMethod());
~~~

Do not unconditionally retry 400/401/403 or every exception. If the server returns 429 with `Retry-After`, test delay/budget via a fake clock when possible.

### 22.2. POST: Same Idempotency Key Across Retries

~~~java
server.enqueue(new MockResponse().setResponseCode(503));
server.enqueue(new MockResponse()
        .setResponseCode(201)
        .addHeader("Content-Type", "application/json")
        .setBody("""
                {"paymentId":"pay-17","status":"AUTHORIZED"}
                """));

PaymentResult result = paymentClient.authorize(
        command, "payment-operation-17");

RecordedRequest first = server.takeRequest(1, TimeUnit.SECONDS);
RecordedRequest second = server.takeRequest(1, TimeUnit.SECONDS);

assertNotNull(first);
assertNotNull(second);
assertEquals("payment-operation-17",
        first.getHeader("Idempotency-Key"));
assertEquals("payment-operation-17",
        second.getHeader("Idempotency-Key"));
~~~

This is valid only if the Billing API guarantees idempotency by key and permits replay. If the first request might have committed while the response was lost, the fake server must simulate the right semantics; a pre-processing 503 alone is insufficient to prove unknown-outcome handling.

### 22.3. Do Not Retry Unsafe Mutations

For a POST without an idempotency guarantee, stub 503 or connection reset and assert only one attempt occurs and the client returns an outcome/error per policy. This serves as a regression guard against generic retry interceptors accidentally repeating mutations.

### 22.4. `Retry-After` and Fake Clocks

Do not make the suite wait 30 real seconds to test backoff. Decouple retry policy from transport by injecting a `Clock`/`Sleeper`/scheduler abstraction; test delay/deadline math deterministically. A small integration test verifies that the `Retry-After` header is parsed properly.

## 23. Pagination, Conditional Requests, and Batch APIs

### 23.1. Cursor Pagination

~~~java
wireMock.stubFor(get(urlPathEqualTo("/v1/orders"))
        .withQueryParam("limit", equalTo("2"))
        .withQueryParam("cursor", absent())
        .willReturn(okJson("""
                {"items":[{"id":"o-1"},{"id":"o-2"}],
                 "nextCursor":"cursor-page-2"}
                """)));

wireMock.stubFor(get(urlPathEqualTo("/v1/orders"))
        .withQueryParam("cursor", equalTo("cursor-page-2"))
        .willReturn(okJson("""
                {"items":[{"id":"o-3"}],
                 "nextCursor":null}
                """)));
~~~

Assert that the client uses the right `nextCursor`, stops on null, detects repeated cursors, and preserves filters/sorts/page size per contract. Do not synthesize cursors from page indices if the upstream uses opaque tokens.

### 23.2. Conditional GET

~~~java
wireMock.stubFor(get(urlPathEqualTo("/v1/catalog/SKU-17"))
        .withHeader("If-None-Match", equalTo("\"v7\""))
        .willReturn(aResponse()
                .withStatus(304)
                .withHeader("ETag", "\"v7\"")
                .withHeader("Cache-Control", "max-age=60")));
~~~

The test must start with a cached representation beforehand; 304 carries no new body to deserialize. Assert the client reuses the stored body and updates metadata per cache policy instead of returning an empty object.

### 23.3. Partial Batch Responses

~~~java
wireMock.stubFor(post(urlPathEqualTo("/v1/status:batchGet"))
        .willReturn(okJson("""
                {"results":[
                  {"id":"o-1","outcome":"OK","state":"READY"},
                  {"id":"o-2","outcome":"TEMPORARY_ERROR","state":null}
                ]}
                """)));
~~~

Assert that item-level errors are preserved individually, missing/duplicate/unrequested IDs are detected, and output order of parent rows is preserved. HTTP 200 does not automatically mean every item succeeded.

## 24. Authentication, Redirects, and TLS Tests

### 24.1. Authorization Scoped to the Right Upstream

~~~java
wireMock.stubFor(get(urlPathEqualTo("/v1/private"))
        .withHeader("Authorization",
                equalTo("Bearer catalog-test-token"))
        .willReturn(okJson("{\"visible\":true}")));
~~~

Assert that the Catalog adapter uses a test token for the Catalog audience, while the Billing adapter uses a separate test credential. Never configure a single global default `Authorization` header across all base URLs.

### 24.2. Redirects Must Not Leak Credentials

Stub a redirect to a second test-owned server. Send a request with `Authorization` to the first server; check that the second server does not receive the token/cookie if redirect policy forbids cross-origin forwarding. If the client does not follow redirects, assert only the first server receives a request and the caller sees a redirect response or typed error per policy.

### 24.3. TLS Tests with Test Certificates

1. Create a dedicated test CA/certificate for the local test hostname.
2. Configure the local HTTPS server with that certificate.
3. Configure the test client to trust only that CA in test scope.
4. Assert valid requests succeed.
5. Run hostname mismatch or untrusted CA cases and assert TLS failure.
6. For mTLS, run valid client cert and missing/wrong cert cases.

Never use a trust-all `SSLContext` or disable hostname verification to pass tests. WireMock and MockWebServer have HTTPS/TLS support depending on version; cert-creation APIs differ, so follow the docs for your chosen dependency.

### 24.4. TLS Identity Differs from Application Authentication

A TLS client certificate is transport identity; a Bearer/API token is typically application authentication. Test TLS handshake/trust separately from `Authorization` headers/token audience. HTTP 401 after successful TLS is completely different from a TLS handshake failure.

## 25. Request Verification and N+1/Fan-Out Tests

A client aggregating a list might return the right JSON while accidentally falling back to per-ID GET calls. Assert call counts.

~~~java
wireMock.verify(1, getRequestedFor(
        urlPathEqualTo("/v1/orders")));

wireMock.verify(3, postRequestedFor(
        urlPathEqualTo("/v1/shipping/status:batchGet")));
~~~

Example page of 50 orders, max batch of 20 IDs:

| Distinct IDs | Batch size | Expected batch calls |
| ---: | ---: | ---: |
| 0 | 20 | 0 |
| 1 | 20 | 1 |
| 20 | 20 | 1 |
| 21 | 20 | 2 |
| 40 | 20 | 2 |
| 41 | 20 | 3 |
| 50 | 20 | 3 |

The call counts in the table are before retries; if retries are enabled, assert logical batch counts and physical attempts separately. Deduplicate duplicate IDs within the same auth scope, while preserving parent rows/ordering when returning the view per contract.

### 25.1. Verifying the Batch Body

Assert that the body contains only the page's IDs, no out-of-scope IDs, does not exceed max batch size, and does not mix tenants. If the response returns unknown or duplicate IDs, the aggregator must reject per policy.

### 25.2. Do Not Confuse Multiple Valid Batches with N+1

A page requiring three batches because max batch size is 20 is not N+1; that is a bounded number of calls. Tests should compare against `ceil(distinctIds / batchSize)`, not assert a single request for all sizes.

## 26. WebClient Cancellation Tests

Create a throttled/slow body stream, subscribe, and cancel after receiving headers or the first chunk; verify upstream connection/body resources are released. With Reactor Netty, enable leak detection in appropriate tests and inspect metrics/connection pool state after cancellation.

## 27. MockWebServer: Checking Requests and Bodies

~~~java
@Test
void sendsGetAndMapsResponse() throws Exception {
    server.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("""
                    {"sku":"SKU-17",
                     "price_minor":125000,
                     "currency_code":"VND"}
                    """));

    Product result = catalog.getProduct(new ProductId("SKU-17"));
    assertEquals("SKU-17", result.id().value());

    RecordedRequest request =
            server.takeRequest(1, TimeUnit.SECONDS);

    assertNotNull(request);
    assertEquals("GET", request.getMethod());
    assertEquals("/v1/products/SKU-17", request.getPath());
    assertEquals("application/json",
            request.getHeader("Accept"));
}
~~~

~~~java
@Test
void postsExpectedJson() throws Exception {
    server.enqueue(new MockResponse()
            .setResponseCode(201)
            .addHeader("Content-Type", "application/json")
            .setBody("""
                    {"paymentId":"pay-test","status":"AUTHORIZED"}
                    """));

    paymentClient.authorize(
            new PaymentCommand("order-17", 145000),
            "idempotency-test-17");

    RecordedRequest request =
            server.takeRequest(1, TimeUnit.SECONDS);

    assertNotNull(request);
    assertEquals("POST", request.getMethod());
    assertEquals("/v1/payments", request.getPath());
    assertEquals("application/json",
            request.getHeader("Content-Type"));
    assertEquals("Bearer test-token",
            request.getHeader("Authorization"));
    assertEquals("idempotency-test-17",
            request.getHeader("Idempotency-Key"));
    assertTrue(request.getBody().readUtf8()
            .contains("\"orderId\":\"order-17\""));
}
~~~

In real tests, parse JSON with Jackson/JSONAssert instead of `contains(...)` when verifying structure or numeric precision. `RecordedRequest.getBody()` is a captured buffer; never log real bodies if they contain sensitive data.

### 27.1. Response Queue for Retries

~~~java
server.enqueue(new MockResponse().setResponseCode(503));
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .addHeader("Content-Type", "application/json")
        .setBody("""
                {"sku":"SKU-17",
                 "price_minor":125000,
                 "currency_code":"VND"}
                """));

Product product = retryingCatalog.getProduct(
        new ProductId("SKU-17"));

RecordedRequest first = server.takeRequest(1, TimeUnit.SECONDS);
RecordedRequest second = server.takeRequest(1, TimeUnit.SECONDS);

assertNotNull(first);
assertNotNull(second);
assertEquals("/v1/products/SKU-17", first.getPath());
assertEquals("/v1/products/SKU-17", second.getPath());
~~~

Retry only GET or confirmed retry-safe operations. With POST mutations, do not automatically retry just because the server returns 503; you need an idempotency contract and a stable key. Assert both attempt count and key header.

## 28. Stateful APIs: WireMock Scenarios and Response Queues

Some APIs are stateful: a payment starts PENDING and later becomes AUTHORIZED; or the first GET returns 503 and the next returns 200.

### 28.1. WireMock Scenarios

~~~java
import com.github.tomakehurst.wiremock.stubbing.Scenario;

wireMock.stubFor(get(urlPathEqualTo("/v1/payments/pay-17"))
        .inScenario("payment-lifecycle")
        .whenScenarioStateIs(Scenario.STARTED)
        .willReturn(okJson("""
                {"status":"PENDING"}
                """))
        .willSetStateTo("AUTHORIZED"));

wireMock.stubFor(get(urlPathEqualTo("/v1/payments/pay-17"))
        .inScenario("payment-lifecycle")
        .whenScenarioStateIs("AUTHORIZED")
        .willReturn(okJson("""
                {"status":"AUTHORIZED"}
                """)));
~~~

`Scenario.STARTED` is the initial state of a WireMock scenario. State belongs to the server instance; reset it between tests to avoid execution-order dependency.

### 28.2. MockWebServer Queues

With MockWebServer, enqueue responses matching the exact number of requests. Check ordering with `takeRequest()`; do not run parallel operations sharing a queue because a response can be delivered to another request.

### 28.3. Do Not Simulate State Using Sleep

Wrong:

~~~java
Thread.sleep(1000);
assertEquals("AUTHORIZED", client.getStatus());
~~~

Sleeping does not transition upstream state deterministically. Use WireMock scenarios, response queues, or stateful fakes with clear synchronization. If testing a retry/backoff scheduler, use a fake clock/scheduler instead of waiting on wall-clock time.

## 29. Response Matrix: Success, Client Error, and Server Error

| Status | Typical meaning | What to assert |
| --- | --- | --- |
| 200 OK | Has representation | Deserialize and validate body |
| 201 Created | Resource created | ID/location/body per contract |
| 202 Accepted | Accepted for async processing | Pending operation/status URL |
| 204 No Content | Success with no body | Do not force JSON parsing |
| 304 Not Modified | Cache revalidation | Use stored representation/metadata |
| 400 Bad Request | Invalid request | Do not retry blindly |
| 401 Unauthorized | Missing/wrong/expired credential | Auth mapping, bounded refresh |
| 403 Forbidden | No permission | Do not arbitrarily switch tenant/token |
| 404 Not Found | Resource does not exist | Domain mapping per upstream |
| 409 Conflict | State/idempotency conflict | Handle conflict per contract |
| 412 Precondition Failed | Conditional request unmet | ETag/version handling |
| 422 Unprocessable Content | Validation rejected | Safely map error details |
| 429 Too Many Requests | Rate limited | `Retry-After` and deadline |
| 500 Internal Server Error | Server error | Retry only when operation is safe |
| 502/503/504 | Gateway/unavailable/timeout | Dependency failure, bounded retry |

### 29.1. WireMock Status Error Stubs

~~~java
wireMock.stubFor(get(urlPathEqualTo("/v1/items/missing"))
        .willReturn(aResponse().withStatus(404)));

wireMock.stubFor(get(urlPathEqualTo("/v1/items/rate-limited"))
        .willReturn(aResponse()
                .withStatus(429)
                .withHeader("Retry-After", "2")
                .withHeader("Content-Type",
                        "application/problem+json")
                .withBody("""
                        {"title":"Too Many Requests","status":429}
                        """)));

wireMock.stubFor(get(urlPathEqualTo("/v1/items/unavailable"))
        .willReturn(aResponse().withStatus(503)
                .withHeader("Retry-After", "1")));
~~~

### 29.2. Error Bodies Must Also Be Tested

Not every error body is JSON. Test HTML proxy pages, empty bodies, invalid JSON, oversized bodies, and JSON missing fields. The client must preserve HTTP status/correlation metadata and return a typed dependency failure without letting a parse exception mask the cause.

### 29.3. HTTP Success Does Not Equal Business Success

A 200 response can contain `{"status":"DECLINED"}`; 202 may mean only that a job was accepted; 204 has no JSON. Tests must assert domain semantics after mapping, not just the status code.

## 30. Anti-Patterns to Avoid

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Calling production upstream in unit tests | Flaky, side effects, secrets | Local fake server |
| Mocking `RestClient` methods in adapter tests | Does not verify real HTTP requests | Real client + fake server |
| Stubbing every request to return 200 | Masks wrong method/path/headers | Explicit request matching |
| Asserting only exceptions without verifying requests | Tests pass while calling the wrong URL | Assert journal/`RecordedRequest` |
| Hardcoding ports | Port conflicts, parallel failures | Dynamic ports |
| Reusing a response queue across concurrent tests | Responses delivered to wrong requests | Separate servers/dispatchers/correlation |
| Using `Thread.sleep` for synchronization | Flaky and slow | Latches/barriers/awaits with deadlines |
| Retrying every POST | Duplicate side effects | Idempotency contract |
| Asserting latency to exact milliseconds | CI flakiness | Assert outcomes and wide bounds |
| Not closing bodies/servers | Pool/socket/thread leaks | try-with-resources/teardown |
| Resetting WireMock before `verify` | Loses request journal | Reset after assertions |
| Testing only the happy path | Misses 4xx/5xx/corrupt bodies | Response/fault matrix |
| Trust-all TLS in tests | Masks security bugs | Dedicated test CA/truststore |
| Logging raw requests | Leaks PII/tokens | Redaction and synthetic data |
| Old fixtures for all API versions | Contract drift goes undetected | Versioned fixtures |
| Treating fake server as provider verification | Does not prove real provider conforms | Provider contract tests |
| Checking only HTTP 200 | Business response might be DECLINED | Assert typed domain outcome |
| Not asserting request counts | N+1/retry regressions | Verify logical and physical calls |

## 31. Exercise: Testing Catalog Client and Payment Client

An application has two upstreams:

- Catalog: GET item by SKU, returns price/currency, with 404, 429, and 503.
- Billing: POST payment with `Authorization` and `Idempotency-Key`, with 201, 409, 429, 503, and timeout.
- Client is implemented with Spring `RestClient`; one data-reading endpoint uses `WebClient`.
- A job reads pages of 50 items and batch-enriches statuses up to 20 IDs at a time.
- CI runs tests in parallel with no production credentials.

### 31.1. Tasks

1. Choose WireMock or MockWebServer and explain why.
2. Configure a dynamic port and inject the base URL via test properties.
3. Stub Catalog 200 and verify method/path/`Accept`.
4. Stub Catalog 404/429/503 and verify typed error mapping.
5. Test wrong `Content-Type`, malformed JSON, and body exceeding byte cap.
6. Verify Billing POST includes body, `Content-Type`, test `Authorization` token, and `Idempotency-Key`.
7. Test Billing 409 per contract, rather than mapping every conflict to success.
8. Test POST timeout/unknown outcome without generating a new idempotency key.
9. Test `Retry-After` with a fake clock or policy abstraction.
10. Test `WebClient` header/body delays and cancellation.
11. Test cross-origin redirects without leaking credentials.
12. Test TLS trust succeeding and hostname/CA mismatch failing.
13. Test pages of 0/1/20/21/50 items and assert exact batch call counts.
14. Test duplicate/missing/unrequested IDs in batch responses.
15. Run tests in parallel and prove server/state does not leak across classes.
16. Create a CI suite requiring no Internet or production secrets.

### 31.2. Acceptance Criteria

- Real clients send requests to a fake server on a dynamic port.
- Tests verify request method/path/query/headers/body and response mapping.
- Error cases are classified by HTTP/transport/business semantics.
- Retries enforce max attempts/deadline/idempotency without repeating side effects beyond contract.
- No hardcoded ports, sleep synchronization, or shared mutable queues.
- Body streams, servers, clients, and connection providers are properly closed.
- N+1/fan-out is verified by outbound request counts.
- TLS/redirect tests do not disable security verification.
- CI runs deterministically, offline, and without production credentials.

## 32. Pre-Merge Checklist for HTTP Client Tests

1. Does the test use a real HTTP client and a local fake server?
2. Does the fake server use a dynamic port and an explicit lifecycle?
3. Do WireMock/MockWebServer dependencies/versions match the packages/APIs in code?
4. Do stubs match contract-relevant method/path/query/header/body?
5. Does the test verify that requests actually reached the server and with the exact count?
6. Are error statuses and malformed/empty/oversized bodies tested?
7. Are redirects/auth headers controlled cross-origin?
8. Do retry tests verify attempt count, `Retry-After`, and idempotency key?
9. Do timeout tests distinguish headers delay, body delay, and pool acquire?
10. Do cancellation/stream tests verify resource cleanup?
11. Do TLS tests use a test CA/valid hostname and negative cases?
12. Are pagination/cursor/batch boundaries tested?
13. Do concurrent tests have server isolation/correlation?
14. Are scenario states/request journals reset properly in lifecycle hooks?
15. Are `Thread.sleep` and overly tight timing assertions avoided?
16. Do fixtures use synthetic IDs/tokens with no production secrets?
17. Does CI avoid calling real vendors or relying on fixed ports?
18. Is there provider contract verification when upstream compatibility must be proven?
19. Do test names clearly state behavior and failure modes?
20. Are failure diagnostics sufficient to spot request mismatches while redacting secrets?

## 33. Official References

- [WireMock — Stubbing](https://wiremock.org/docs/stubbing/): request matching, response definitions, and JSONPath.
- [WireMock — JUnit Jupiter](https://wiremock.org/docs/junit-jupiter/): JUnit 5 extension and dynamic ports.
- [WireMock — Verification](https://wiremock.org/docs/verifying/): request journal and verifying call counts.
- [WireMock — Stateful Behaviour](https://wiremock.org/docs/stateful-behaviour/): scenarios and state transitions.
- [WireMock — Simulating Faults](https://wiremock.org/docs/simulating-faults/): delays and connection faults.
- [WireMock — HTTPS](https://wiremock.org/docs/https/): HTTPS server configuration.
- [OkHttp MockWebServer](https://github.com/square/okhttp/tree/master/mockwebserver): response queue, `RecordedRequest`, and lifecycle.
- [OkHttp MockWebServer Javadoc](https://square.github.io/okhttp/5.x/mockwebserver/): MockWebServer 5.x API; check 4.x if on an older dependency.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): `RestClient`, `retrieve`/`exchange`, and request factories.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): reactive request/response and body lifecycle.
- [Project Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html): `StepVerifier`, virtual time, and publisher testing.
- [Java SE — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): JDK HTTP client.
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/): extensions, lifecycle, and parallel execution.
- [Pact — Consumer Contract Testing](https://docs.pact.io/): consumer/provider contract verification.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP methods, status codes, and semantics.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): redaction and log protection.

Versions of WireMock, MockWebServer, Spring, JDK, and Reactor can change packages/APIs or fault behavior. Consult the docs matching the dependencies pinned in your project; the examples here are educational templates, not build/test outputs executed on a specific repository.

## 34. Takeaways

1. **WireMock** excels at request matching, scenarios, verification, and complex stub rules.
2. **MockWebServer** is lean for response queues, `RecordedRequest`, and sequential network scenarios.
3. **Fake server + real HTTP client** verifies the protocol; mocking the port only tests business orchestration.
4. **Dynamic ports and server lifecycles** allow parallel tests independent of developer machines.
5. **Stubs must match the request contract**, not blindly return 200 for every request.
6. **Verify request count and body/headers** to catch URI, auth, serialization, retry, and N+1 bugs.
7. **Header delay differs from body delay**; reset/TLS/pool failures must be tested at the right transport layer.
8. **POST retries require an idempotency contract**, never replay mutations carelessly.
9. **Request journals/response queues are mutable state**; reset and isolate them between tests.
10. **Never use sleep, hardcoded ports, or production secrets** in CI suites.
11. **TLS tests must keep certificate/hostname verification active**, using a test CA rather than trust-all.
12. **Bodies, connections, servers, and publishers require cleanup** on success, error, and cancellation.
13. **A fake server does not prove the real provider obeys the contract**; supplement with provider verification when needed.
14. **Test response semantics all the way to the domain outcome**, rather than stopping at HTTP status 200.
15. **A strong test suite reproduces failures and reveals what the client actually sent**, without external system dependencies.

WireMock or MockWebServer turns the HTTP client into a deterministically testable component: tests control responses, observe actual requests, and proactively simulate abnormal network conditions. Combined properly with unit tests for business logic, contract tests, and targeted transport integration tests, development teams can catch communication bugs before integrating with real upstreams while keeping CI fast, safe, and stable.
