# Mock Servers for Dependency Failures, Latency, and Abnormal Responses

A REST API can work flawlessly when external systems return `200 OK`, yet fail abruptly the moment a shipping-rate service returns `503 Service Unavailable`, responds slower than the deadline, sends JSON missing fields, or closes the connection mid-stream. If you test only the *happy path*, failures surface for the first time in production: hung requests, infinite retries, duplicate orders, context-free `500`s, or logs leaking partner tokens.

In the **INTEGRATION_API_REST** module, learners design REST APIs with clear resources, URIs, HTTP methods, status codes, and data contracts. The **Testing** chapter extends that contract to the **outbound direction where our API calls another API**: our client must handle successes, application errors, infrastructure failures, and malformed data properly. This lesson shows how to run a **mock HTTP server** with Java/WireMock to deterministically inject rare but critical faults, then verify Spring Boot timeouts, retries, error mapping, security, and business consistency.

## 1. Objectives and Scope

After this lesson, you will be able to:

1. Distinguish a mock server from method mocks, fake repositories, contract tests, and E2E environments.
2. Control statuses, headers, bodies, latency, and connection faults from an HTTP dependency without relying on the live third-party service.
3. Verify a Java/Spring HTTP client handles `200`, `429`, `500`, `503`, malformed JSON, empty bodies, unexpected media types, and request timeouts.
4. Build bounded retries with deadlines, backoff/jitter, and understand duplicate side-effect risks when dependencies use `POST`.
5. Assert outbound requests, invocation counts, API responses, persisted state, and zero leaked secrets.
6. Recognize risks a standalone mock server cannot prove and supplement with appropriate integration/contract/E2E tests.

A mock HTTP server lets tests control responses at the **HTTP boundary**. It does not mean simulating an entire partner system—only modeling the partner behaviors our contract and resilience design must handle.

## 2. Why Are Mock Servers Useful?

Suppose `POST /api/v1/orders/preview` fetches a shipping fee from a carrier before returning the order total. The app receives the client request and calls:

~~~http
GET /v1/quotes?postalCode=700000 HTTP/1.1
Host: shipping-provider.example.test
Accept: application/json
Authorization: Bearer <service-token>
~~~

Healthy dependency response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"fee":25000,"currency":"VND"}
~~~

However, the dependency may overload, have an expired service token, not serve that postal code, emit a gateway HTML error page, or stall connections indefinitely. We **cannot** wait for real services to break during CI runs to get test coverage. A mock server binds on loopback or a dedicated container, exposes an HTTP endpoint during the test, receives real requests from our HTTP client, and returns configured responses.

~~~mermaid
flowchart LR
    A["Test / MockMvc"] -->|"POST /orders/preview"| B["Real Spring API"]
    B -->|"RestClient: GET /v1/quotes"| C["WireMock HTTP server"]
    C -->|"200 / 429 / 503 / timeout / invalid JSON"| B
    B -->|"200 / 4xx / 5xx per contract"| A
    D["Test assertions"] -->|"Check HTTP output and call counts"| B
    D -->|"Verify request journal"| C
~~~

WireMock replaces the **external service at the network boundary**. Controllers, services, serializers, interceptors, timeouts, retry policies, and our HTTP client all execute for real. This verifies URL construction, headers, body parsing, and error mapping in ways mocking a Java method cannot.

### 2.1. How Mock Servers Differ From Other Test Doubles

| Tool / Approach | Boundary Replaced | Characteristics | Best Suited When |
| --- | --- | --- | --- |
| Mockito mock `ShippingClient` | Java interface/method | Very fast, no real HTTP | Unit testing pricing logic or fallback decisions |
| In-memory fake repository | Persistence port | Simplified behavior differing from real DBs | Testing algorithms and state-transition rules |
| WireMock / MockWebServer | Dependency's HTTP endpoint | Receives HTTP requests, returns status/headers/body, injects delays/faults | Testing RestClient/WebClient/HTTP integration and resilience |
| Contract test | Producer–consumer agreement | Verifies requests/responses follow agreed contracts | Preventing schema, URI, and status drift across teams |
| Staging / live E2E environment | Deployed path | Includes gateways, DNS, TLS, auth, network, real/equivalent services | Verifying real integration and deployment config |

A consumer-maintained mock server can **drift** from the real provider. Keep mappings synced with agreed OpenAPI/contracts, pair with provider verification, or run targeted tests against a sandbox when available. If a mock server always returns exactly what your client expects, you only prove **your client and your own mock agree with each other**.

## 3. Selecting Scenarios by Failure Mode

Before writing code, build a matrix of **trigger → dependency response → expected API behavior**. The example below assumes shipping fee is required to quote an accurate total; when unavailable, the app **never silently defaults fee to 0**.

| Dependency Scenario | Mock Configuration | Expected Client / API Behavior |
| --- | --- | --- |
| Success | `200` + valid JSON | Parse, validate fee/currency, return accurate quote |
| Address not serviced | `404` with agreed error code | Map to domain error like unsupported address; do not blindly retry |
| Bad input sent to provider | `400`/`422` | Fix request mapping; never auto-retry identical bad request |
| Invalid service token / missing permissions | `401`/`403` | Fail safely, log redacted error code, alert; never forward token to caller |
| Rate limit exceeded | `429` + `Retry-After` | Respect limits, deadline, and retry budget if permitted |
| Provider overloaded / maintenance | `503`, optionally `Retry-After` | Bounded retry or temporary-error response per contract |
| Server error | `500` | Explicit retry policy; never misreport as “invalid address” |
| Gateway failure | `502`/`504` | Classify as upstream/gateway failure; apply timeout/retry budget |
| Slow response | `200` delayed past read timeout | Client never hangs forever; releases resources |
| Dropped connection or corrupt framing | TCP reset/truncated response if supported | Classify network/protocol failure without leaking internals |
| Malformed JSON syntax | `200` + unparseable body | Upstream contract failure; never return bogus defaults |
| Valid JSON missing `fee` | `200` + incomplete body | Reject semantically invalid response |
| Unexpected media type | `200` + `text/html` | Never treat HTML as a shipping quote |
| Unexpected empty body | `204` or empty `200` | Never treat empty body as fee = 0 |
| Negative amount or wrong currency | `200` + `fee:-1` or `currency:"USD"` | Enforce domain invariants |
| Oversized response | `200` + huge body | Cap response size to prevent OOM |

Not **every** error should be retried. `400`/`401`/`403` rarely resolve by resending the same request; `404` may be a valid domain outcome. Conversely, `429`, `502`, `503`, `504`, and transient network errors may be retried **only if the operation is safe, budget remains, and partner policy allows**. A `500` never guarantees the provider did not already process the request.

### 3.1. Define the Error Contract Before Mocking

Suppose the provider returns `503` as Problem Details:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 2

{
  "type":"https://shipping-provider.example.test/problems/unavailable",
  "title":"Service Unavailable",
  "status":503
}
~~~

Our own API can return `503` or `502` per its public contract, choosing semantics appropriate to our service. Use an application error code such as `UPSTREAM_TEMPORARILY_UNAVAILABLE` in Problem Details, never copying raw provider bodies, internal endpoints, or bearer tokens into client responses. When the upstream fee is mandatory for totals, falling back to `fee=0` is a business bug unless an explicit product fallback rule allows it.

## 4. Setting Up WireMock for Java/Spring

WireMock stubs HTTP by method, URL, headers, and body, returning configured statuses, headers, JSON, delays, and simulated transport faults. Under JUnit Jupiter, `WireMockExtension` binds an ephemeral port to avoid port collisions in CI.

Typical test dependencies:

~~~text
org.wiremock:wiremock          (test)
org.junit.jupiter:junit-jupiter (test)
org.springframework.boot:spring-boot-starter-test (test)
~~~

Choose a WireMock version compatible with your Java and build setup; exact coordinates vary by runtime variant. Never hardcode port 8080 in tests since another process may hold it. Keep mock servers in test scope in Maven/Gradle so they are never packaged into production artifacts.

### 4.1. The HTTP Client Under Test

Example using **Spring Framework 6.1+ / Spring Boot 3.2+** with `RestClient`. Define the quote DTO and provider client wrapper:

~~~java
public record ShippingQuote(BigDecimal fee, String currency) {}

public final class UpstreamContractException extends RuntimeException {
    public UpstreamContractException(String message) {
        super(message);
    }
}

public final class ShippingQuoteClient {
    private final RestClient restClient;

    public ShippingQuoteClient(RestClient restClient) {
        this.restClient = restClient;
    }

    public ShippingQuote quote(String postalCode) {
        ResponseEntity<ShippingQuote> response = restClient.get()
            .uri(uri -> uri.path("/v1/quotes")
                .queryParam("postalCode", postalCode)
                .build())
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .toEntity(ShippingQuote.class);

        ShippingQuote quote = response.getBody();
        if (quote == null
                || quote.fee() == null
                || quote.fee().signum() < 0
                || !"VND".equals(quote.currency())) {
            throw new UpstreamContractException(
                "Invalid shipping quote response");
        }
        return quote;
    }
}
~~~

Java (`BigDecimal`) and Spring (`RestClient`, `ResponseEntity`, `MediaType`) imports are omitted. `RestClient.retrieve()` throws exceptions for 4xx/5xx by default; this illustrative code **does not yet** include retry/fallback policies or explicit `Content-Type` verification prior to parsing. To govern headers, streaming, or body size limits, add explicit response-handling logic rather than trusting DTO typing alone.

Notice money uses `BigDecimal`, never `double`. Client-side validation guards against **syntactically valid JSON that violates business contracts**; OpenAPI schemas should also document allowed values, required fields, and currency units.

### 4.2. Configuring Real Timeouts in Tests

Spring `RestClient` delegates to a `ClientHttpRequestFactory`. Example using the JDK HTTP client:

~~~java
static RestClient newClient(String baseUrl) {
    HttpClient jdk = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(300))
        .build();

    JdkClientHttpRequestFactory factory =
        new JdkClientHttpRequestFactory(jdk);
    factory.setReadTimeout(Duration.ofMillis(150));

    return RestClient.builder()
        .baseUrl(baseUrl)
        .requestFactory(factory)
        .build();
}
~~~

This is a test configuration; production timeouts must match SLAs and overall call deadlines. `connectTimeout` bounds TCP connection setup (per JDK client behavior), whereas `readTimeout` bounds response waiting per request factory. **Neither automatically establishes a total deadline across multiple retries**, and timeout semantics vary across client libraries. Verify how your request factory handles deadlines, cancellation, and streamed bodies.

Adding a delay on a localhost server where TCP **already connected** tests read timeouts—it does not verify connect timeouts, DNS timeouts, TLS handshake timeouts, or real proxies.

## 5. Basic Tests with WireMockExtension

In JUnit 5, start the mock server on a dynamic port and point `RestClient` to its URL. Use `@RegisterExtension`, stub path/query expectations, and verify outbound request counts.

~~~java
class ShippingQuoteClientIT {
    @RegisterExtension
    static WireMockExtension shipping = WireMockExtension.newInstance()
        .options(wireMockConfig().dynamicPort())
        .build();

    ShippingQuoteClient client;

    @BeforeEach
    void setup() {
        shipping.resetAll();
        client = new ShippingQuoteClient(newClient(shipping.baseUrl()));
    }

    @Test
    void validJsonIsParsedAndRequestIsCorrect() {
        shipping.stubFor(get(urlPathEqualTo("/v1/quotes"))
            .withQueryParam("postalCode", equalTo("700000"))
            .withHeader("Accept", containing("application/json"))
            .willReturn(aResponse()
                .withStatus(200)
                .withHeader("Content-Type", "application/json")
                .withBody("""
                    {"fee":25000,"currency":"VND"}
                    """)));

        ShippingQuote quote = client.quote("700000");

        assertThat(quote.fee())
            .isEqualByComparingTo(new BigDecimal("25000"));
        assertThat(quote.currency()).isEqualTo("VND");
        shipping.verify(1, getRequestedFor(
            urlPathEqualTo("/v1/quotes"))
            .withQueryParam("postalCode", equalTo("700000")));
    }
}
~~~

Static imports for WireMock DSL, JUnit, AssertJ, and `newClient` from Section 4.2 are assumed; in real suites, place `newClient` in a test fixture or Spring test config. This test verifies method, path, query encoding, `Accept` header, parsing, and validation. Mocking `ShippingQuoteClient.quote()` with Mockito would **miss** URL encoding bugs, missing headers, and JSON decoder issues.

For `POST`/`PUT` requests, also assert the outbound request body—for instance via `equalToJson(...)` checking required fields and exact values. For sensitive requests, verify `Authorization` or request ID formatting at an appropriate level without **printing real secrets** into logs on failure. Use synthetic test tokens when asserting header format.

## 6. 4xx/5xx Error Scenarios and Status Mapping

### 6.1. Provider Returns 503—Never Treat as Fee 0

~~~java
@Test
void upstream503MustNotBeInterpretedAsValidQuote() {
    shipping.stubFor(get(urlPathEqualTo("/v1/quotes"))
        .willReturn(aResponse()
            .withStatus(503)
            .withHeader("Retry-After", "2")
            .withHeader("Content-Type", "application/problem+json")
            .withBody("""
                {"title":"Service Unavailable","status":503}
                """)));

    assertThatThrownBy(() -> client.quote("700000"))
        .isInstanceOf(RestClientResponseException.class)
        .satisfies(error -> {
            RestClientResponseException http =
                (RestClientResponseException) error;
            assertThat(http.getStatusCode().value()).isEqualTo(503);
        });

    shipping.verify(1, getRequestedFor(
        urlPathEqualTo("/v1/quotes")));
}
~~~

At the **non-retrying** client level, asserting a single invocation is accurate. Once retries are added at the service layer, update expectations to match the bounded policy. Never hardcode “3 attempts” unless that is the agreed contract. If our outer API returns `503` to callers, test via controller/integration tests that exceptions map cleanly to redacted Problem Details.

Provider `401` and `403` errors must stay distinct from end-user `401`/`403` errors on our own API. If our **service token** fails, forwarding upstream `401` directly tells end users to log in again falsely. Choose an appropriate public status code, audit the configuration alert, and never leak tokens, issuers, or internal URLs.

### 6.2. Status Matrix to Test

| Upstream HTTP | What Tests Should Expect | What to Avoid |
| --- | --- | --- |
| `200` | Valid schema, types, and values | Blindly accepting arbitrary JSON |
| `204` | If contract mandates a quote body, raise contract violation | Defaulting fee to 0 |
| `400`/`422` | Surface request-mapping or domain error per contract | Retrying the exact invalid request |
| `401`/`403` | Integration auth/permission failure | Exposing credentials/internal details on public API |
| `404` | If contract means unserviced address, map to domain error | Treating every 404 as server outage |
| `409` | Provider state conflict per contract | Turning into generic `500` |
| `429` | Honor rate limit, `Retry-After`, and budget | Tight retries amplifying load |
| `500` | Provider internal error, potentially transient | Assuming write requests had zero side effects |
| `502`/`503`/`504` | Temporary gateway/service failure | Infinite loops / unbounded timeouts |
| `3xx` | Verify client redirect policy | Auto-following redirects to untrusted hosts and leaking tokens |

Depending on the contract, classify other statuses explicitly too. Some HTTP clients auto-follow redirects; never allow `Authorization` headers or sensitive data to follow redirects to untrusted domains. Test client redirect settings or allowlist destinations. `206 Partial Content` makes no sense for a full JSON quote unless range semantics are explicitly contracted.

## 7. Simulating Latency, Timeouts, and Transport Faults

### 7.1. Slow Responses Exceeding Read Timeout

~~~java
@Test
void slowProviderMustFailWithinClientTimeout() {
    shipping.stubFor(get(urlPathEqualTo("/v1/quotes"))
        .willReturn(aResponse()
            .withStatus(200)
            .withHeader("Content-Type", "application/json")
            .withFixedDelay(800)
            .withBody("""
                {"fee":25000,"currency":"VND"}
                """)));

    assertThatThrownBy(() -> client.quote("700000"))
        .isInstanceOf(ResourceAccessException.class);
}
~~~

Assuming `readTimeout=150 ms` from Section 4.2 and Spring wrapping I/O failures in `ResourceAccessException`. Exact exception classes vary across JDKs, request factories, and framework versions; real code should test **the exception boundary caught by policy** rather than coupling tightly to low-level names. Keep the 800 ms delay **well clear** of the 150 ms timeout to reduce CI flakiness, and avoid millisecond-tight timing assertions under CI jitter.

If measuring total elapsed bounds, use a generous margin above client timeouts; never wrap a hung client in `assertTimeoutPreemptively` to mask leaked threads/sockets. Prove the client **actually enforces HTTP-layer timeouts** and releases resources.

### 7.2. Connection Closes, Resets, and Corrupt Responses

WireMock provides fault modes for abnormal connections, such as:

~~~java
shipping.stubFor(get(urlPathEqualTo("/v1/quotes"))
    .willReturn(aResponse()
        .withFault(Fault.CONNECTION_RESET_BY_PEER)));
~~~

Invoke the client and confirm it throws a classified transport error, never produces a valid `ShippingQuote`, and never hangs. On real networks, connection resets can occur **before** the request reaches the provider, **during** processing, or **after** side effects committed. Client-side exceptions alone **never prove whether the provider executed the operation**.

Faults such as DNS NXDOMAIN, bad TLS certificates, routing/firewall drops, proxy stalls, packet loss, and half-open sockets may require extra test tooling (Toxiproxy, network namespaces, container proxies, or staging). Localhost WireMock primarily covers response-level faults and server-induced connection resets. When testing real TLS, **never disable certificate/hostname verification** to force tests green.

### 7.3. Timeouts Span Multiple Layers

| Timeout / Limit | Controlled By | What Happens If Missing |
| --- | --- | --- |
| DNS/connect timeout | HTTP client / OS / network | Threads stall when destinations fail to accept connections |
| TLS handshake timeout | HTTP client / TLS stack | Handshakes hang or consume excessive time |
| Read/response timeout | HTTP client | Waiting endlessly for response headers/bodies |
| Per-attempt timeout | Retry wrapper / client | One slow attempt burns the entire budget |
| Overall deadline | Application service / API gateway | Combined retries exceed request SLO |
| Queue / connection pool timeout | HTTP client pool | Threads block endlessly waiting for pooled connections |
| Gateway timeout | Ingress / reverse proxy | Client gets `504` while backend keeps working |

Design an **end-to-end deadline**: if the API must respond within 2 seconds, multiple 1.5-second provider calls plus backoff will breach the budget. Timeouts are operational controls—they never cancel side effects already sent to providers. For reactive clients, test cancellation and schedulers explicitly.

## 8. Valid JSON with Wrong Semantics Is Riskier Than Broken JSON

Do not test only unclosed `{` syntax errors. Subtler compatibility bugs occur when a provider returns 200 with valid JSON missing `fee`, changing currency, or returning negative amounts. With primitive `int`/`double` DTO fields, omitted fields silently default to zero, corrupting calculations.

### 8.1. Crafting Abnormal Responses

~~~java
@ParameterizedTest
@ValueSource(strings = {
    "{}",
    "{\"fee\":-1,\"currency\":\"VND\"}",
    "{\"fee\":25000,\"currency\":\"USD\"}",
    "{\"fee\":null,\"currency\":\"VND\"}"
})
void semanticallyInvalidJsonIsRejected(String body) {
    shipping.stubFor(get(urlPathEqualTo("/v1/quotes"))
        .willReturn(aResponse()
            .withStatus(200)
            .withHeader("Content-Type", "application/json")
            .withBody(body)));

    assertThatThrownBy(() -> client.quote("700000"))
        .isInstanceOf(UpstreamContractException.class);
}
~~~

`ShippingQuoteClient` explicitly enforces `fee != null`, non-negative amounts, and accepted currencies. Separate parser tests should send malformed JSON or wrong types like `{"fee":"abc","currency":"VND"}` and assert conversion failure—never catching all exceptions and returning fee 0.

### 8.2. Content-Type and Body Size

An upstream gateway might return:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8

<html><body>Service maintenance</body></html>
~~~

When the contract requires `application/json`, classify this as a **protocol/contract violation** rather than parsing it as quote data. Check media types in a response handler/interceptor before deserializing. Watch out for HTTP client defaults: some message converters reject mismatched media types while others still attempt parsing; test your client's **actual runtime behavior**.

For oversized payloads, do not allocate massive JSON strings inside every unit test just to burn RAM. Build a fixture slightly past the configured cap and verify bounded reading or streaming limits. **The mock server merely emits the large body; the client/gateway must enforce limits** (max in-memory size, streaming parser, content-length guard). Never trust `Content-Length` blindly because chunked transfer or forged headers can bypass it.

### 8.3. New Fields, Unknown Enums, and Forward Evolution

Providers may add unused fields or new enum values. Distinguish **valid extensions** from **breaking changes**:

- New JSON fields unrelated to business logic can usually be ignored if the contract permits extension.
- Dropped required fields, changed types, or changed meanings must be caught.
- New enum values need an explicit policy: fail closed, handle `UNKNOWN`, or versioned mapping—never default blindly to `SUCCESS`.
- If responses carry signatures or checksums, verify integrity beyond JSON syntax.

Contract tests align provider and consumer expectations, while mock servers force clients down every handling branch.

## 9. Retries, Backoff, Rate Limits, and Circuit Breakers

**Retries** help survive transient glitches, yet can overload dependencies and inflate latency. To test retries properly, the mock server must control **response sequences across attempts**, not just one static stub.

### 9.1. Staging a 503-Then-200 Sequence

WireMock supports **scenario state**:

~~~java
shipping.stubFor(get(urlPathEqualTo("/v1/quotes"))
    .inScenario("quote-temporary-failure")
    .whenScenarioStateIs(Scenario.STARTED)
    .willReturn(aResponse().withStatus(503))
    .willSetStateTo("recovered"));

shipping.stubFor(get(urlPathEqualTo("/v1/quotes"))
    .inScenario("quote-temporary-failure")
    .whenScenarioStateIs("recovered")
    .willReturn(aResponse()
        .withStatus(200)
        .withHeader("Content-Type", "application/json")
        .withBody("""
            {"fee":25000,"currency":"VND"}
            """)));
~~~

Then invoke the **real retry-enabled component**, assert the final valid quote, and verify WireMock received **exactly two requests**. Since `ShippingQuoteClient` in Section 4.1 has no retry yet, calling it directly stops on the first `503`. Once a retry policy wraps it:

~~~java
ShippingQuote quote = retryingQuoteService.quote("700000");

assertThat(quote.fee())
    .isEqualByComparingTo("25000");
shipping.verify(2, getRequestedFor(
    urlPathEqualTo("/v1/quotes")));
~~~

`retryingQuoteService` represents the wrapper built with Spring Retry, Resilience4j, or application logic—it is not a pre-existing bean in the snippet. Tests must verify **max attempts** and retry conditions rather than accidentally asserting “all errors retry”.

### 9.2. Designing the Retry Policy Before Testing

| Policy Element | Question to Answer | Mock Scenario |
| --- | --- | --- |
| Retryable errors | Only `429`/`502`/`503`/`504` and transient I/O, or `500` too? | Return each status in turn; verify call count |
| Max attempts | 2 or 3 total calls including initial attempt? | Upstream always `503`; assert calls stop |
| Backoff | Fixed, exponential, capped, jitter? | Record timestamps/clock to verify intervals; avoid brittle sleeps |
| Retry-After | Supports seconds, HTTP-date, and max cap? | `429`/`503` with each header form |
| Overall deadline | Total request time budget? | Consecutive slow responses; assert budget respected |
| Idempotency | Safe method? Idempotency key on `POST`? | Verify key stays identical across retries |
| Circuit breaker | When does it open, half-open, recover? | Consecutive failures, then healthy upstream |
| Bulkhead / rate limit | Concurrency/retry-storm caps? | Parallel requests; count upstream calls |

`Retry-After` may carry **delta-seconds** or an HTTP-date; clients must parse both and cap by deadline. Jitter prevents synchronized retry storms when providers recover. For deterministic backoff tests, inject schedulers/clocks; run a small number of real-time integration tests to verify wiring.

### 9.3. Retries Are Not Automatically Safe for POST

Suppose charging payment:

~~~http
POST /v1/charges HTTP/1.1
Authorization: Bearer <service-token>
Idempotency-Key: "order-123-charge"
Content-Type: application/json

{"orderId":"order-123","amount":250000,"currency":"VND"}
~~~

Suppose the provider settled the charge, then the connection reset **before the client received `201`**. Retrying with a **new Idempotency-Key** risks charging twice. Side-effecting APIs require provider idempotency/reconciliation contracts, reusing the exact same key for the same business intent or querying status via a stable reference. A `500` never proves the provider rolled back side effects either.

A mock server can verify the key stays unchanged across attempts. However, **mocks cannot prove the real provider deduplicates keys properly**; verify that via contract/provider tests or official sandboxes. When testing post-commit lost responses, model **provider-side state** and verify no duplicate transaction occurs.

### 9.4. Circuit Breakers and Bulkheads

Circuit breakers differ from retries. After a failure threshold, the circuit opens and rejects upstream calls temporarily; during recovery, only controlled probe requests pass. Tests must verify requests while open **never hit the mock server**, and half-open transitions follow policy. Use controllable clocks/schedulers where supported for stability.

Bulkheads and connection pools bound concurrency so one slow provider cannot exhaust all API threads/connections. Mock servers can inject delays to build pressure, yet true load testing requires controlled resources and monitoring—never cite a single-threaded test as proof against saturation.

## 10. Integrating the Mock Server into Spring Boot Integration Tests

To test **real controller → real service → real RestClient → mock upstream**, externalize the dependency URL in config and override it with WireMock in tests without adding “test-mode” branches in production code.

Application config example:

~~~yaml
shipping:
  base-url: https://shipping-provider.example.test
  read-timeout: 500ms
~~~

Integration tests inject the dynamic port:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class OrderPreviewHttpIT {
    @RegisterExtension
    static WireMockExtension shipping = WireMockExtension.newInstance()
        .options(wireMockConfig().dynamicPort())
        .build();

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("shipping.base-url", shipping::baseUrl);
    }

    @Autowired MockMvc mvc;

    @Test
    void providerUnavailableMapsToStableApiError() throws Exception {
        shipping.stubFor(get(urlPathEqualTo("/v1/quotes"))
            .willReturn(aResponse().withStatus(503)));

        mvc.perform(post("/api/v1/orders/preview")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.preview")))
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"skuId":"11111111-1111-4111-8111-111111111111",
                     "quantity":1,"postalCode":"700000"}
                    """))
            .andExpect(status().isServiceUnavailable())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.valueOf("application/problem+json")));
    }
}
~~~

This is a **test skeleton**: it assumes `/api/v1/orders/preview`, Spring Security Test, mapping `503` to Problem Details, and `ShippingQuoteClient` bound to `shipping.base-url`. Spring Test, MockMvc, WireMock DSL, and JUnit imports are omitted. With retrying clients, reset the mock server between tests and assert call counts per policy. Note that extension lifecycles can interact with `@DynamicPropertySource`; if properties resolve before server start, use deterministic lifecycle setup (e.g., static start/stop or project-standard Spring WireMock integration).

Spring Security Test's `with(jwt())` **simulates authentication** without verifying real JWT signatures, issuers, audiences, or TLS. For cookie/CSRF APIs, supply matching auth and CSRF post-processors. Mock only the **upstream dependency** while letting controllers, services, and error handlers run for real when testing the external API contract.

### 10.1. If the Application Uses WebClient

WireMock works identically since it is an HTTP server; swap the app's HTTP client for `WebClient`. Test `onStatus` mappings, `responseTimeout`/`timeout`, cancellation, pool timeouts, and body consumption to prevent memory leaks. Reactive clients must never call `block()` on WebFlux event loops. Use `StepVerifier`/WebTestClient as needed while still injecting HTTP faults at the mock server and verifying outbound requests.

### 10.2. Do Not Confuse Controller Slice Tests with Integration Tests

`@WebMvcTest` with a mocked `ShippingService` proves HTTP mappings, validation, and error handlers. Only `@SpringBootTest` wiring a real HTTP client to WireMock tests how the client handles `Retry-After`, malformed JSON, and timeouts. Mockito mocks in unit tests stay valuable for domain logic—just never claim HTTP resilience is tested without real HTTP calls.

## 11. Assertions Must Verify Behavior, Not Just Status Codes

When upstream returns `503` and our API returns `503`, checking status alone misses critical bugs: creating an order before calling quote, retrying 100 times, or logging tokens. Tests should observe multiple layers:

1. **Outbound requests:** method, path, query, `Accept`/`Content-Type`, auth headers, idempotency keys, correlation/request IDs, proper query encoding.
2. **Invocation count:** matches retry policy; zero retries on non-retryable errors; open circuit skips upstream.
3. **API response:** accurate HTTP status and Problem Details; never leaks upstream hosts, tokens, or stack traces.
4. **Side effects:** zero orders, charges, inventory reservations, or outbox events created when quote fails before the business decision—or explicit `PENDING` state if permitted by workflow.
5. **Resources:** bounded timeouts; threads and connections never held indefinitely.
6. **Observability:** request IDs and upstream status recorded in redacted metrics/logs without secrets, unneeded PII, or sensitive bodies.

When tests send `Authorization` headers, use synthetic test credentials with log masking in the harness; never configure tests to dump full request journals to CI artifacts. A failing assertion can accidentally print headers/tokens; log minimal redacted diagnostics per policy.

### 11.1. Asserting Failures After Partial Side Effects

If an API creates an order first and then calls a provider that times out, the order transaction may have committed. Tests must distinguish:

- If quote is **mandatory before order creation**, quote failures leave zero orders/side effects.
- In an **async workflow**, the API may commit `PENDING_QUOTE` + outbox event and return `202 Accepted`; workers handle provider retries separately.
- Once a side-effecting provider was called, local DB transactions cannot roll back external effects; idempotency and reconciliation are required.

Mock servers do not enforce business consistency automatically. Assertions on the database/job queue and commit boundaries verify system behavior under dependency failure.

## 12. Stub Management and Preventing Flaky Tests

Mock servers are far more deterministic than real networks, yet can still flake if unmanaged:

- Bind **dynamic ports** and pass base URLs via configuration instead of hardcoding `localhost:8080`.
- **Reset stubs, scenario states, and request journals** between tests so mappings never bleed across tests.
- Never let parallel tests share scenario state when call order matters; allocate per-test mock servers or namespace requests/mappings.
- Avoid overly broad stubs like `anyRequestedFor(anyUrl())` or catch-all `200`s that mask URL, method, and header bugs.
- Detect **unmatched requests** instead of letting WireMock return default `404`s that clients mistake for missing provider data.
- Pick delays well clear of timeouts to survive CPU/GC scheduling jitter; use fake clocks for backoff logic.
- Avoid fixed `Thread.sleep` in async assertions; poll conditions with bounded deadlines.
- Never share IDs, idempotency keys, DB rows, or test users across parallel tests mutating state.
- Never run destructive fault tests against partner sandboxes or production; use dedicated mock/test servers by agreement.

### 12.1. Contracts from OpenAPI and Fixtures

Store representative success and error responses derived from provider schemas. Error payloads like `application/problem+json` often differ from success schemas—never assume one DTO deserializes every response. Consumer tests should assert required fields, enums, headers, statuses, and compatibility rules; provider verification remains stronger evidence than consumer-authored stubs.

Name fixtures clearly by behavior (e.g., `quote-503-retry-after`, `quote-200-missing-fee`, `quote-slow-800ms`), keeping only meaningful variants. Avoid maintaining hundreds of near-identical bodies just for illusion of coverage; prioritize an error-class matrix where each case pinpoints a clear failure cause.

### 12.2. Using Record/Replay Carefully

WireMock can record and replay live traffic to bootstrap fixtures. However, real responses can contain access tokens, cookies, addresses, customer data, or sensitive IDs. If recording, use authorized test environments/data and **scrub/redact sensitive values before committing fixtures**. Recorded fixtures can also grow stale against newer provider versions; record/replay never replaces contract reviews.

## 13. Combining Tests Across Layers

A sensible distribution for the shipping-quote feature:

| Risk | Unit Test | Mock HTTP Integration | Provider Sandbox / E2E |
| --- | --- | --- | --- |
| Order totals & fee rules | Pure Java domain tests | Verify provider DTO accuracy | Few real order flows |
| URL, query, encoding, auth headers | Insufficient if mocking Java interface | Verify WireMock request journal | Verify real deployment config |
| `429`/`503` and Retry-After | Test retry policy with fake clock | Test 503→200 sequence and call counts | Observe real rate limits |
| Read timeouts / connection resets | Test classification logic | WireMock delay/fault injection | Selective network/proxy tests |
| Malformed / semantically invalid JSON | Test validators/mappers | Return real HTTP body/status | Contract tests with provider |
| SSL / DNS / certificates / hostnames | Cannot prove | Local TLS mocks have limits | E2E/infra tests at real ingress/provider |
| Duplicate side effects on POST retry | Unit test key policy | Verify key preserved across retries | Contract/sandbox verifying provider idempotency |
| Transaction rollbacks or outbox | Unit test domain decisions | Real DB + WireMock combined | E2E workflow checking final state |
| Public API CORS / auth | Controller/security slices | Mock upstream + Spring filter chain | Real browser/ingress as needed |

On PRs, run fast, deterministic unit and mock HTTP integration tests; run sandbox/live-provider tests on a schedule or pre-release according to SLAs and permissions. In both cases, keep tests independent—never rely on real provider outages or trigger unintended live charges.

## 14. Practice Exercises

**Exercise 1 — Build a Contracted Mock Server.** For `GET /v1/quotes?postalCode=700000`, configure WireMock to return `200` JSON with fee 25,000 VND. Implement `ShippingQuoteClient` using `RestClient`, verifying method, query, `Accept`, `BigDecimal` parsing, and rejection of unsupported currencies. Next, add a `200` payload with an extra benign field to verify forward compatibility.

**Exercise 2 — HTTP Errors and Retry Classification.** Mock `400`, `401`, `404`, `429`, and `503` sequentially. Define which domain/transport errors retry, what public API status returns, and what must never leak. Write tests proving 400/401 never retry and 429/503 retry only within budget.

**Exercise 3 — Delays, Timeouts, and JSON Errors.** Configure `withFixedDelay(800)` with a 150 ms read timeout. Verify bounded failure without hanging in “processing” state. Add malformed JSON, missing `fee`, `fee=-1`, `currency="USD"`, `text/html`, and empty `204` responses. Each case needs explicit assertions—never return default fee 0.

**Exercise 4 — Stateful Retries.** Use a WireMock scenario returning `503` first and `200` second. Build a GET retry policy with max two attempts, bounded backoff, and a deadline; verify two requests. Switch the mock to “always 503” and prove calls stop within the deadline without infinite retries; also test `Retry-After` exceeding the deadline.

**Exercise 5 — Payment Transaction with Lost Response.** Mock `POST /v1/charges` accepting `Idempotency-Key`. Simulate the provider recording a charge before resetting the connection prior to returning the result. Design how the app determines final state using the same key or a status-lookup API to avoid double-charging. Write tests confirming retries preserve the key without creating two business transactions app-side.

**Exercise 6 — Complete API Integration Test.** Build `POST /api/v1/orders/preview` with real controller/service and WireMock replacing the fee provider. On provider `503`, the API returns Problem Details with the right status and creates no order; on `200`, it returns the total including shipping fee. Use MockMvc and DB assertions to prove zero side effects on failure; contrast this with a service-mocked `@WebMvcTest`.

### Evaluation Criteria

A solution meets requirements when (1) the mock server receives **real HTTP requests** from the client; (2) tests classify errors across HTTP status, transport, and contract; (3) delays/timeouts and corrupt responses are tested; (4) retries are bounded by max attempts/deadlines and honor idempotency; (5) assertions cover the request journal, API outcome, and side effects; (6) fixtures/tests are isolated and secret-free; and (7) behaviors requiring real providers/infrastructure are explicitly noted.

## 15. Dependency-Testing Review Checklist

- [ ] Every dependency has a clear HTTP contract and status/exception/timeout mapping table; errors are never collapsed into “no data”.
- [ ] Mock servers bind ephemeral ports, base URLs come from test config, and stubs/request journals reset per test.
- [ ] Tests cover happy paths, key 4xx/5xx codes, `429 Retry-After`, delays, connection resets, malformed JSON, semantically invalid JSON, and unexpected media types.
- [ ] Tests verify method, path, query, body, headers, and **invocation counts**; broad stubs never hide contract bugs.
- [ ] HTTP client timeouts and overall deadlines are tested without infinite waits or fixed sleeps.
- [ ] Retries enforce max attempts, backoff/jitter/deadlines, and run only for safe or explicitly idempotent operations.
- [ ] Lost responses are never assumed to mean provider rollback; side-effecting POSTs use keys/status lookups/reconciliation.
- [ ] Upstream errors map to stable HTTP/Problem Details; responses/logs never leak tokens, cookies, private URLs, or sensitive data.
- [ ] Error tests assert DB/outbox/job state to prove zero unintended side effects.
- [ ] Contract/provider verification and E2E tests cover what mocks cannot prove: TLS, DNS, real networks, and provider-side idempotency execution.

**Key takeaway:** mock HTTP servers produce **reproducible adverse dependency responses** to verify API error handling, timeouts, and retry policies. Their value lies in asserting outbound requests, API responses, and post-failure business invariants; mock servers simulate the HTTP boundary while real providers and infrastructure still require verification at their proper layers.
