# Distinguishing Adapter Tests from Calling a Provider Sandbox Environment

## 1. The Real-World Problem: Passing Tests Yet Partner Integration Still Fails

A Spring Boot application receives an order creation request, calculates shipping cost through a logistics partner's HTTP API, saves `orders` in PostgreSQL, and writes `outbox_events` to emit events to Kafka. In unit tests, developers use Mockito:

~~~java
when(shippingQuotes.quote(any(), any()))
    .thenReturn(new ShippingQuote(25000L, "VND"));
~~~

Business tests pass, yet **not a single HTTP request was ever sent**: URLs, HTTP methods, JSON serialization, authentication headers, timeouts, HTTP statuses, and real response parsing go untested. Conversely, if every test calls the **provider's sandbox** directly, the suite can turn red due to sandbox maintenance, API rate limits, shared test data, or asynchronous delays—even when application code never changed.

These two forms of testing answer **two different questions**:

- **Adapter test:** Does our HTTP adapter code construct requests and handle responses **according to the contract we defined**? It can run against a local HTTP stub with fully controlled requests/responses and deterministic fault injection.
- **Provider sandbox test:** Against a real sandbox endpoint operated by the provider, is the **contract currently served at test time** still compatible with our adapter? This is a live integration check dependent on external systems, credentials, quotas, and sandbox data.

The lesson **"Distinguishing Adapter Tests from Calling a Provider Sandbox Environment"** belongs to the **HTTP Clients and External Services** chapter of module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. The module focuses on designing integration tests that verify real interactions across API, service, database, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build a stable CI suite.

### After This Lesson, You Will Be Able To

1. Identify the boundary under test: business service, HTTP adapter, HTTP transport, or provider sandbox.
2. Distinguish Mockito, `MockRestServiceServer`, HTTP stubs like WireMock, and a real sandbox rather than calling them all "integration tests."
3. Design HTTP adapters with explicit contracts for endpoints, methods, bodies, headers, statuses, timeouts, retries, idempotency, and errors.
4. Write JUnit tests exercising the **real adapter through an HTTP stub**, covering real requests, response mapping, and negative cases.
5. Use provider sandboxes conditionally with isolated credentials, approved sandbox data, and owned cleanup.
6. Account for differences between sandbox and production contracts: versions, features, quotas, webhooks, and async states.
7. Combine Spring Boot + PostgreSQL Testcontainers + HTTP stubs to test application integration paths without depending on external networks.
8. Organize CI tiers and state accurate conclusions about **what tests prove and what they do not prove**.

## 2. Boundary Map and Confidence Levels

Picture a request traversing the flow:

~~~mermaid
flowchart LR
    U["App HTTP client"] --> A["OrderController"]
    A --> S["OrderApplicationService"]
    S --> D[("PostgreSQL orders + outbox")]
    S --> G["ShippingQuotes interface"]
    G --> AD["ShippingProviderAdapter"]
    AD --> WC["RestClient / WebClient"]
    WC --> E["Provider HTTP endpoint"]
    D --> K["Outbox publisher → Kafka"]
    E -. "sandbox or production" .-> P["Provider system"]
~~~

In practice, `ShippingQuotes` is a **port** owned by domain/application; `ShippingProviderAdapter` implements that port over HTTP. Testing boundaries are typically chosen as follows:

| Layer | Kept real | Replaced / controlled | What it proves |
| --- | --- | --- | --- |
| Service unit | Service business rules | Mock/fake `ShippingQuotes` | Service reacts properly to defined quotes or errors |
| Client request test | JSON converter, RestClient/adapter | `MockRestServiceServer` intercepting in-process HTTP | URL/method/headers/body and mapping at client request layer |
| HTTP adapter integration | Adapter + local HTTP transport | WireMock/MockWebServer replacing provider | HTTP socket, request/response, status/error mapping, configured timeouts |
| App integration | Controller, service, adapter, transactions, real PostgreSQL | HTTP stub at provider boundary | App HTTP → DB → HTTP adapter path and side effects |
| Provider sandbox smoke | Real adapter and real sandbox endpoint | Controlled test data, no faked provider responses | A subset of behaviors actually supported by sandbox at run time |
| Production canary/observability | Production path with controlled traffic | Not random JUnit calls to production | Real behavior per operational policy, outside standard CI |

**No layer completely replaces another.** WireMock adapter tests thoroughly verify our own code yet miss unexpected changes from the provider. Sandbox smoke tests catch contract drift yet typically cannot deterministically trigger `429`, socket resets, or malformed JSON to cover every branch.

### Distinguishing "Real HTTP" from "Real Provider"

WireMock listens on a real HTTP port; `RestClient` opens a real connection to loopback/container. Thus it is a **real HTTP integration test**, even though the remote end is a stub we control. Never label it live provider integration. Conversely, a real sandbox does not necessarily run the exact code/config/feature flags/validations of provider production; a passing sandbox test **is not proof production behaves identically**.

## 3. Choosing the Test Boundary by the Question Asked

A practical approach starts from the **claim** the test needs to support.

| Test question | Suitable approach | Core assertion |
| --- | --- | --- |
| If shipping is 25,000, is the order total right? | Mock `ShippingQuotes` in service test | Domain math and transactions |
| Does the adapter send POST `/v1/quotes`? | `MockRestServiceServer` or HTTP stub | Method, URI, headers, JSON |
| Does the adapter parse `amountMinor` as `long`? | Adapter + stub | DTO and currency unit |
| Is HTTP 429 classified as transient? | Stub returning 429 on demand | Domain error and retry policy |
| Is a 1–2 second timeout bounded? | HTTP stub with delay or fault proxy | Deadline, never hanging forever |
| Do order and outbox roll back if provider rejects? | App + PostgreSQL + stub | Zero unintended order/outbox rows |
| Does the provider still accept contracted payloads? | Authorized sandbox smoke | Real request to sandbox and valid response |
| Does sandbox emit webhooks on state change? | Dedicated sandbox E2E, real callback receiver | Correlation, signature, deadline, and event |
| Is production identical to sandbox? | No single sandbox test proves this | Contract docs, valid observability/canaries |

**Selection rule:** test the majority of functional, error, and concurrency scenarios **locally under full control**. Run sandbox tests only for high-value checks that local stubs cannot prove: real authentication, TLS/certificate compatibility, provider-side validation, contract versions, and select real flows.

## 4. Hypothetical Provider Contract Used Throughout This Lesson

To avoid depending on a real vendor, we use a hypothetical shipping quote service named **ParcelQuote**. All endpoints, responses, and statuses below are an **illustrative contract**, not built-in APIs of Spring Boot or a real partner.

HTTP request:

~~~http
POST /v1/quotes HTTP/1.1
Content-Type: application/json
Accept: application/json
Authorization: Bearer <sandbox-or-stub-token>
X-Request-ID: it-quote-001

{
  "destinationPostalCode": "700000",
  "weightGrams": 1500
}
~~~

Successful HTTP response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "amountMinor": 25000,
  "currency": "VND"
}
~~~

Statuses chosen as the **application adapter's** contract:

| Provider returns | Meaning under illustrative contract | What adapter should do |
| --- | --- | --- |
| `200` valid JSON | Quote returned | Return `ShippingQuote` with validated amount/currency |
| `200` missing body or negative amount | Invalid protocol/semantic contract | Throw `ProviderContractException`; never treat as price 0 |
| `400`/`422` | Request validly rejected by provider | `ProviderRejectedRequestException`, do not retry blindly |
| `401`/`403` | Bad credentials/permissions | Distinguish config/auth error, alert ops; never log token |
| `429` | Rate limit | Transient failure, consider `Retry-After` and retry policy |
| `5xx` | Provider error | External dependency failure, bounded retry if safe |
| Connect/read timeout | Unclear how far request was processed | Never auto-retry side-effecting ops without idempotency |
| Unusual JSON parse/field value | Contract drift or broken response | Fail loudly, log safe metadata, never create order with fake price |

This table is an application policy **requiring confirmation with the real provider**. Some providers return business errors inside HTTP `200`, others use `201/202` or custom rate-limit JSON/headers. Build adapters to the specific provider's documentation/contract rather than applying an example table universally.

### Contracts Have Two Parts

- **HTTP structure:** endpoints, methods, JSON field names/types, headers, statuses, and media types.
- **Semantics:** `amountMinor` is minor currency units, `weightGrams` is grams, valid postal codes, rounding rules, and quote expiration.

Tests that only deserialize JSON yet confuse dollars with cents can still break business logic. Assert **units**, **bounds**, and **side effects**.

## 5. Designing Ports and DTOs Before Writing the Adapter

Do not couple business services directly to `RestClient.ResponseSpec` or provider JSON. Define a domain port:

~~~java
public record QuoteRequest(
    String destinationPostalCode,
    int weightGrams
) {}

public record ShippingQuote(
    long amountMinor,
    String currency
) {}

public interface ShippingQuotes {
    ShippingQuote quote(String requestId, QuoteRequest request);
}
~~~

DTO for the provider response:

~~~java
public record ParcelQuoteResponse(
    Long amountMinor,
    String currency
) {}
~~~

Why `Long` rather than `long` in the provider DTO? So missing/null fields are caught as a **contract violation**, instead of silently turning into `0`. The adapter constructs `ShippingQuote` only when `amount != null`, `amount >= 0`, and `currency` is supported. For money, real designs must specify currencies, decimal places, and overflow limits; if a provider returns decimal strings, parse with `BigDecimal` and apply explicit rounding.

### Stable Application-Side Exception Classification

~~~java
public class ProviderTemporarilyUnavailableException
        extends RuntimeException {
    public ProviderTemporarilyUnavailableException(String message) {
        super(message);
    }
}

public class ProviderRejectedRequestException
        extends RuntimeException {
    public ProviderRejectedRequestException(String message) {
        super(message);
    }
}

public class ProviderContractException
        extends RuntimeException {
    public ProviderContractException(String message) {
        super(message);
    }
}
~~~

Outside the adapter, services receive **domain-level outcomes** instead of knowing about `HttpClientErrorException`, provider HTML error pages, or Java network exceptions. Catching and translating transport errors needs clear policies rather than burying everything under generic `IllegalArgumentException`.

## 6. Writing a Spring RestClient Adapter with Clear Boundaries

Examples use **Spring Framework 6.1+ / Spring Boot 3.2+** with `org.springframework.web.client.RestClient`. Applications using `WebClient` can apply the same concepts, though HTTP APIs and error handling differ.

~~~java
import java.util.Set;

import org.springframework.http.HttpStatusCode;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public class ShippingProviderAdapter implements ShippingQuotes {

    private static final Set<String> CURRENCIES =
        Set.of("VND", "USD");

    private final RestClient client;

    public ShippingProviderAdapter(RestClient client) {
        this.client = client;
    }

    @Override
    public ShippingQuote quote(
            String requestId,
            QuoteRequest request) {

        if (requestId == null || requestId.isBlank()) {
            throw new IllegalArgumentException(
                "requestId is required"
            );
        }

        ParcelQuoteResponse body = client.post()
            .uri("/v1/quotes")
            .contentType(MediaType.APPLICATION_JSON)
            .accept(MediaType.APPLICATION_JSON)
            .header("X-Request-ID", requestId)
            .body(request)
            .retrieve()
            .onStatus(
                status -> status.value() == 429
                    || status.is5xxServerError(),
                (httpRequest, httpResponse) -> {
                    throw new ProviderTemporarilyUnavailableException(
                        "Shipping provider temporarily unavailable"
                    );
                }
            )
            .onStatus(
                HttpStatusCode::is4xxClientError,
                (httpRequest, httpResponse) -> {
                    throw new ProviderRejectedRequestException(
                        "Shipping quote request rejected"
                    );
                }
            )
            .body(ParcelQuoteResponse.class);

        if (body == null || body.amountMinor() == null
                || body.amountMinor() < 0
                || !CURRENCIES.contains(body.currency())) {
            throw new ProviderContractException(
                "Invalid shipping quote response"
            );
        }

        return new ShippingQuote(
            body.amountMinor(),
            body.currency()
        );
    }
}
~~~

**Important points about the example:**

- The real adapter invokes `RestClient`; it never returns hardcoded prices.
- It classifies `429`/`5xx` as temporary failures and other `4xx` as rejected requests. In a real app, `401/403` should have a separate ops branch and `Retry-After` should be evaluated when retrying.
- Never log raw authorization headers or full responses with sensitive data.
- `X-Request-ID` is passed for tracing. It is not an idempotency key; providers may require another header for idempotency.
- `RestClient` does not add custom retries on its own here. Tests asserting **exactly one request** are accurate.
- Socket/TLS/timeout errors normally bypass `onStatus` because they happen **before an HTTP response exists**. The adapter or a higher policy layer must wrap `ResourceAccessException`/client transport errors into appropriate business errors.
- If a provider uses `201`, `202`, or async bodies for success, update the adapter to match the real contract. Never assume `200` is universal.

### Why Should the Adapter Not Manage PostgreSQL Transactions?

An HTTP adapter has no authority to decide rollbacks for an application service. The domain service decides whether to call the provider before or after DB writes and how to handle outcomes. If an adapter secretly opens database transactions while calling providers, boundaries blur and side-effect risks grow opaque.

## 7. Configuring Endpoints and Credentials from the Environment

Provider URLs are **deployment configuration**, not class constants. Sandbox and production must use separate endpoints/keys from secret managers or authorized CI environments.

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpHeaders;
import org.springframework.web.client.RestClient;

@Configuration
class ShippingClientConfiguration {

    @Bean
    RestClient shippingRestClient(
            RestClient.Builder builder,
            @Value("${shipping.provider.base-url}") String baseUrl,
            @Value("${shipping.provider.api-key}") String token) {

        return builder
            .baseUrl(baseUrl)
            .defaultHeader(
                HttpHeaders.AUTHORIZATION,
                "Bearer " + token
            )
            .build();
    }

    @Bean
    ShippingQuotes shippingQuotes(RestClient shippingRestClient) {
        return new ShippingProviderAdapter(shippingRestClient);
    }
}
~~~

Example config:

~~~properties
shipping.provider.base-url=${SHIPPING_PROVIDER_BASE_URL}
shipping.provider.api-key=${SHIPPING_PROVIDER_API_KEY}
~~~

In integration tests using an HTTP stub, set `shipping.provider.base-url` to the **stub's dynamic port** and use a fake token meaningful only to the stub. In sandbox smoke tests, use dedicated sandbox URLs/tokens. In production, use ops-managed production endpoints/keys. **Never** commit real credentials into `application.yml`, fixtures, logs, or tests.

### Beware of SSRF and Routing

If endpoints are built from client request data, attackers can steer the adapter toward internal addresses. Base URLs must come from trusted configuration with proper allowlists/egress policies. When providers have regional endpoints, check allowed regions, TLS certificates, proxies, and DNS policies.

### Timeouts Are Part of the Contract

A production client needs connect timeouts, read/response timeouts, or overall deadlines depending on HTTP client implementation. Calling `RestClient.builder().build()` and assuming default timeouts suffice is wrong. Configure `ClientHttpRequestFactory`, for example:

~~~java
import org.springframework.http.client.SimpleClientHttpRequestFactory;

SimpleClientHttpRequestFactory factory =
    new SimpleClientHttpRequestFactory();
factory.setConnectTimeout(1000);
factory.setReadTimeout(1500);

RestClient client = RestClient.builder()
    .baseUrl(baseUrl)
    .requestFactory(factory)
    .build();
~~~

These numbers are in milliseconds for this API example; they are **not universal SLOs for every provider**. If a service has a 2-second end-to-end deadline, connect + read + retries must fit inside that budget; never configure three 3-second retries while promising a 2-second HTTP API response.

## 8. Testing with Mockito: Keeping Business Scope Clean

In a service test, mocking `ShippingQuotes` is useful when verifying order logic uses the quote result correctly:

~~~java
@Mock ShippingQuotes shippingQuotes;

@Test
void addsShippingFeeToOrderTotal() {
    when(shippingQuotes.quote(
        eq("req-test"), any(QuoteRequest.class)
    )).thenReturn(new ShippingQuote(25000L, "VND"));

    // Invoke real service (other dependencies set per scope),
    // assert order total and transaction side effects.
}
~~~

This test **does not test the HTTP adapter**:

- Does not serialize `QuoteRequest` to JSON.
- Does not send `Authorization`, `Content-Type`, or `X-Request-ID`.
- Does not parse responses, status codes, or transport errors.
- Knows nothing of sandbox or production URLs.
- Provides zero evidence of TLS, DNS, or valid credentials.

When a user story only concerns fee calculation, testing the service with a mock is fast, clear, and valuable. When a story involves real quote integration, include at least one test **keeping the real adapter** against an HTTP stub.

### Where to Mock?

When testing the domain service, mock **the `ShippingQuotes` port**. When testing the adapter, replace **the provider HTTP endpoint** with a stub—**never mock `ShippingProviderAdapter` itself**. When testing broader app integration, keep service, adapter, and DB real while stubbing only the network boundary. Avoid accidentally placing `@MockitoBean ShippingQuotes` on a test claiming to check outbound HTTP: it bypasses the entire adapter.

## 9. MockRestServiceServer: Testing Requests In-Process

Spring Test provides `MockRestServiceServer` to intercept/verify requests sent by `RestClient`/`RestTemplate` when wired properly. It does not open a real TCP port.

Illustrative example (add matching Spring Test static imports):

~~~java
RestClient.Builder builder = RestClient.builder()
    .baseUrl("https://placeholder.invalid");

MockRestServiceServer server =
    MockRestServiceServer.bindTo(builder).build();

RestClient client = builder.build();
ShippingQuotes adapter = new ShippingProviderAdapter(client);

server.expect(requestTo(
        "https://placeholder.invalid/v1/quotes"
    ))
    .andExpect(method(HttpMethod.POST))
    .andExpect(header("X-Request-ID", "req-42"))
    .andRespond(withSuccess(
        """
        {"amountMinor":25000,"currency":"VND"}
        """,
        MediaType.APPLICATION_JSON
    ));

ShippingQuote quote = adapter.quote(
    "req-42",
    new QuoteRequest("700000", 1500)
);

assertThat(quote.amountMinor()).isEqualTo(25000L);
server.verify();
~~~

**What this proves:** the adapter constructs the right method/URL/headers and parses the body through HTTP message converters. You can add `content().json(...)`/request-body matchers to verify outbound JSON per Spring Test version.

**What it does not prove:** TCP connections, DNS/TLS handshakes, proxy configs, connection pools, real socket timeouts, or real provider behavior. Never ascribe broader claims to `MockRestServiceServer` than it actually checks.

When the adapter mainly handles statuses/errors, a real-port HTTP stub adds valuable coverage. For WebClient, use an HTTP stub/MockWebServer or matching reactive test tool rather than forcing a RestClient tool across frameworks.

## 10. HTTP Stub (WireMock): Keeping the Real Adapter and Network Stack

WireMock runs an HTTP server on a dynamic port, accepts real requests from `RestClient`, and lets you assert the request journal. It is not the real provider, yet verifies network I/O, serialization, and error mapping with isolated, repeatable data.

### 10.1. JUnit Jupiter Adapter Test

Example using WireMock's `WireMockServer` API, JUnit Jupiter, and AssertJ; decoupled from Spring Boot context for speed. Requires a WireMock dependency compatible with your JUnit/Java version.

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

class ShippingProviderAdapterHttpTest {

    private WireMockServer provider;
    private ShippingProviderAdapter adapter;

    @BeforeEach
    void startStub() {
        provider = new WireMockServer(options().dynamicPort());
        provider.start();

        SimpleClientHttpRequestFactory factory =
            new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(1000);
        factory.setReadTimeout(1000);

        RestClient client = RestClient.builder()
            .baseUrl(provider.baseUrl())
            .requestFactory(factory)
            .defaultHeader(
                HttpHeaders.AUTHORIZATION,
                "Bearer stub-only-token"
            )
            .build();

        adapter = new ShippingProviderAdapter(client);
    }

    @AfterEach
    void stopStub() {
        provider.stop();
    }

    @Test
    void sendsRealHttpRequestAndParsesQuote() {
        provider.stubFor(post(urlEqualTo("/v1/quotes"))
            .willReturn(okJson("""
                {
                  "amountMinor": 25000,
                  "currency": "VND"
                }
                """)));

        ShippingQuote quote = adapter.quote(
            "it-request-123",
            new QuoteRequest("700000", 1500)
        );

        assertThat(quote.amountMinor()).isEqualTo(25000L);
        assertThat(quote.currency()).isEqualTo("VND");

        provider.verify(1, postRequestedFor(
                urlEqualTo("/v1/quotes"))
            .withHeader(
                "Authorization",
                equalTo("Bearer stub-only-token")
            )
            .withHeader(
                "X-Request-ID",
                equalTo("it-request-123")
            )
            .withHeader(
                "Content-Type",
                containing("application/json")
            )
            .withRequestBody(equalToJson("""
                {
                  "destinationPostalCode": "700000",
                  "weightGrams": 1500
                }
                """))
        );
    }

    @Test
    void mapsRateLimitToTemporaryFailureWithoutBlindRetry() {
        provider.stubFor(post(urlEqualTo("/v1/quotes"))
            .willReturn(aResponse()
                .withStatus(429)
                .withHeader("Retry-After", "3")
            ));

        assertThatThrownBy(() ->
            adapter.quote(
                "it-429",
                new QuoteRequest("700000", 1500)
            )
        ).isInstanceOf(
            ProviderTemporarilyUnavailableException.class
        );

        provider.verify(1, postRequestedFor(
            urlEqualTo("/v1/quotes")
        ));
    }

    @Test
    void rejectsInvalidSuccessfulBody() {
        provider.stubFor(post(urlEqualTo("/v1/quotes"))
            .willReturn(okJson("""
                {
                  "amountMinor": -10,
                  "currency": "VND"
                }
                """)));

        assertThatThrownBy(() ->
            adapter.quote(
                "it-invalid-body",
                new QuoteRequest("700000", 1500)
            )
        ).isInstanceOf(ProviderContractException.class);
    }
}
~~~

### 10.2. Reading the Test Evidence Accurately

- `provider.baseUrl()` points to a **dynamic port**, never a sandbox endpoint.
- Real `RestClient` sent POST over a socket to the test HTTP server.
- WireMock verified method, path, fake Authorization, correlation header, and request JSON.
- The real adapter parsed the response and validated values.
- `429` was triggered deterministically without waiting for a provider to happen to throttle.
- `verify(1, ...)` guards against unintended retries in the current setup.
- The test still **does not prove** the real provider returns the same JSON as the stub: that belongs to contract evidence/sandbox smoke tests.

No PostgreSQL/Kafka containers are needed just to test the adapter alone. This isolation speeds up triage: if the WireMock test fails, suspect the HTTP adapter; if the full app test fails, inspect transactions and side effects too.

## 11. Covering Hard-to-Trigger Errors with an HTTP Stub

These failures are critical yet normally **cannot be forced reliably** on a provider sandbox:

| Stub condition | What to check in adapter | What to avoid |
| --- | --- | --- |
| `200` JSON missing `amountMinor` | Report contract error, do not default to 0 | Creating orders with 0 shipping |
| `200` unsupported currency | Classify response error | Guessing currency conversions |
| `200` malformed JSON | Handle Jackson parse errors safely | Logging full sensitive payloads |
| `400`/`422` | Classify rejected request | Retrying an invalid payload endlessly |
| `401`/`403` | Recognize credential/permission error | Printing API keys in logs |
| `429` + `Retry-After` | Policy-compliant backoff, retry limit | Synchronized retry storms |
| `500`/`502`/`503` | Report temporary dependency outage | Turning into HTTP 400 blaming customer |
| TCP connect refused | Clear transport timeout/error | Waiting forever |
| Read timeout after provider received request | Do not assume provider skipped processing | Retrying non-idempotent operations |
| Returns `202` + job ID | Async state machine when contracted | Treating 202 as synchronous 200 quote |
| Wrong response media type | Handle per contract | Blindly parsing HTML error as JSON |
| Unusual redirect | Redirect policy/allowlist | Sending tokens to unintended hosts |
| Oversized body | Payload and resource caps | OOM or logging huge bodies |

### Example Timeout Verification

With `SimpleClientHttpRequestFactory.setReadTimeout(100)` in a dedicated test, the HTTP stub can return `200` delayed past the deadline. You can then assert a transport error (typically Spring `ResourceAccessException` or adapter-mapped exception) and the received request count. Keep a wide gap between timeout and delay, and avoid CI-sensitive `Thread.sleep(...)`.

Timeouts never reveal whether the provider already created side effects. An HTTP request may have been accepted and persisted by the server **before the client timed out waiting for the response**. Treat this as an *unknown outcome* and handle it with idempotency as covered next.

### Avoid Overly Idealized Stubs

If test stubs always return `200` using JSON serialized by your current DTO, the adapter can keep passing even after the provider renamed fields. Use **independently verified contract fixtures** (provider docs, approved sanitized sandbox captures) as stub data. Review fixture changes as carefully as interface changes.

## 12. Timeouts, Retries, Rate Limits, and Idempotency: Test Without Bothersome Load on Sandbox

Never hit a real sandbox with thousands of requests to "test rate limits," try to overload the provider, or wait around for rare `502`s. Those conditions belong in HTTP stub tests or controlled fault proxies. Sandboxes enforce quotas, lock accounts, or disrupt other teams sharing the environment.

### 12.1. Timeouts Do Not Prove a Transaction Failed

One especially dangerous case with HTTP `POST`:

~~~mermaid
sequenceDiagram
    participant App as Application
    participant Provider as Provider API
    participant DB as Provider storage
    App->>Provider: POST /payments, idempotency-key=K
    Provider->>DB: Create transaction
    DB-->>Provider: Committed
    Note over App,Provider: Response dropped or timed out
    App--xProvider: No HTTP response received
    Note over App: Unknown whether provider processed request
~~~

When a client times out, at least three possibilities exist:

1. The request never reached the provider.
2. The provider received it and rejected/rolled back.
3. The provider committed the side effect and the response was lost.

Therefore, **a timeout does not mean the transaction never happened**. For payments, labels, shipments, or SMS, automatic retries can create duplicate side effects unless the provider guarantees idempotency.

### 12.2. Retry Policies Must Be Verified Independently

| Operation/error type | Retryable? | Prerequisites |
| --- | --- | --- |
| Read-only quote GET hitting `503` | Often yes, bounded | Deadline, backoff, jitter, retry budget |
| Non-side-effecting quote POST | Depends on provider contract | Provider confirms idempotent or zero side effects |
| Shipment/charge creation POST | Never by default | Stable idempotency key, status lookup API, or reconciliation |
| `400`/`422` invalid payload | Never retry identical payload | Must fix input/contract |
| `401` expired token | Refresh token per policy | No infinite loops; no credential leaks |
| `429` | Only per quota/rate policy | Honor `Retry-After` if present, backoff/jitter |
| `500` | Outcome may be unclear | Check provider docs, idempotency/reconciliation |
| Read timeout after sending request | Unknown outcome | Retry with same key if provider guarantees; never mint a new key |

A retry loop must define:

- **Max attempts**, never infinite.
- Overall deadline and concurrent request limits.
- Exponential backoff + jitter where appropriate so CI workers do not spike together.
- `retryable`/`non-retryable` classification per provider contract.
- Safeguards blocking unsafe retries, especially for side-effecting operations.
- Stable correlation ID and idempotency key across retries of the same business operation.

### 12.3. Test via Stub, Assert Actual Request Counts

To test three attempts on `503` followed by success, configure WireMock sequentially by scenario; JUnit waits for policy completion, then asserts `provider.verify(3, postRequestedFor(...))` with the key unchanged across all three requests.

If the app has **no** retry policy, `verify(1, ...)` is the right assertion. Never add retries to a test just to make it pass.

For side-effecting requests, assert the same `Idempotency-Key` on every attempt. If a provider returns `202 Accepted` with an operation ID, the adapter/service must store or poll status rather than treating `202` as "fully committed" without evidence.

### 12.4. Idempotency Policies Need Their Own Evidence

One design pattern is:

~~~text
Application requestKey=ORDER-123
    -> Provider POST /shipments (Idempotency-Key=ORDER-123)
    -> Timeout after provider received request
    -> Application GET /shipments/by-key/ORDER-123
    -> If shipment exists: reuse existing ID
    -> If absent and provider permits retry: POST same key
~~~

The path `GET /shipments/by-key/...` is only an example, **not a standard endpoint** across providers. Some providers support idempotency headers, some support only client references, and others lack lookup endpoints entirely. Never guess that retrying is safe without verifying the real contract.

## 13. Provider Sandboxes: What They Verify and What They Do Not

A sandbox is a provider-operated environment, typically serving real or near-real APIs so partners can test integrations prior to production. Fidelity **varies widely by provider**.

| Aspect | Controlled HTTP stub | Provider sandbox | Provider production |
| --- | --- | --- | --- |
| Custom test JSON/status | Full control | Follows sandbox docs and behavior | Production system behavior |
| Provider authentication | Stub checks format/headers only | Often uses real sandbox auth server/keys | Production keys, quotas, and security |
| Real TLS/DNS/routing | Usually local HTTP | Real external TLS/DNS | Production TLS/DNS |
| Latency and uptime | Controllable | Depends on external system | Depends on production |
| Forced `429`/`502`/network reset | Triggered on demand | Usually forbidden to force | Never attempt to force in production |
| Data/money | Completely synthetic fixtures | Fake or simulated transactions | Real transactions and real consequences |
| Webhooks | Can emit fake callbacks | Depends on sandbox support | Production callbacks |
| Quota/rate limits | Configured by test | Dedicated sandbox quotas | Different production quotas |
| Versions/feature flags | Per fixture | May differ from production | True production policies |
| Cleanup/reset | Full control | Limited to provider-supported APIs/tools | Often irreversible |

### A Green Sandbox Is Scoped Evidence

When a sandbox test sends a valid request and gets `200`, it proves **at run time**, for that test account/data/region/scenario:

- The sandbox endpoint received the request.
- Auth/network/serialization along that path worked.
- Current payloads were accepted by the provider sandbox.
- The response satisfied the test's assertions.

It **does not prove** every region, payment method, warehouse, feature, or production quota behaves like the sandbox. Some providers run simulators in sandbox, skip fraud checks, skip real webhooks, or return fixed pricing. Others respond randomly to mimic progress, or use "test cards," "test addresses," and "magic values" to steer scenarios. Rely only on capabilities **documented by the provider**.

### Do Not Equate Sandbox Availability with Production SLAs

Sandboxes rarely carry production uptime/SLAs and may reset data, change fixtures, or enter maintenance. Requiring green sandbox checks on every PR makes pipelines depend on external infrastructure your team cannot control. Set sensible cadences and gating, and distinguish **provider outages** from **contract regressions**.

## 14. Designing Safe, Opt-In Sandbox Smoke Tests

Sandbox smoke tests aim to verify a **small slice of the live contract**, without generating load or trying to "test every failure mode" on the provider. Use dedicated sandbox accounts/secrets, authorize egress only to sandbox hosts, and prevent accidental calls to production.

### 14.1. Mandatory Preflight

Before calling the provider:

1. Confirm the **sandbox base URL** matches an approved allowlist, uses HTTPS, and targets the right region.
2. Confirm keys are **sandbox credentials**, isolated from production variables.
3. Prepare test accounts and provider-documented test addresses/SKUs using authorized synthetic data.
4. Know whether requests create shipments, charges, emails, or webhooks; for side-effecting APIs, implement cleanup or idempotency.
5. Cap request counts, concurrency, frequency, and scheduling within provider quotas.
6. Block logging of request bodies/headers containing secrets, PII, or account identifiers.
7. Generate unique correlation IDs, avoiding reusing fixed IDs across days if the provider retains stateful keys.
8. Guarantee the pipeline **never calls a production host** even if someone misconfigures an environment variable.

### 14.2. Example Opt-In JUnit Sandbox Test

Use JUnit 5 `@Tag` and `@EnabledIfEnvironmentVariable`. The test runs only when `RUN_PROVIDER_SANDBOX_TESTS` equals `true`; once enabled, missing config must **fail loudly** rather than silently skipping.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.net.URI;
import java.util.UUID;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.http.HttpHeaders;
import org.springframework.web.client.RestClient;

@Tag("provider-sandbox")
@EnabledIfEnvironmentVariable(
    named = "RUN_PROVIDER_SANDBOX_TESTS",
    matches = "true"
)
class ParcelQuoteSandboxIT {

    private static String requiredEnv(String name) {
        String value = System.getenv(name);

        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                "Missing sandbox configuration: " + name
            );
        }

        return value;
    }

    @Test
    void sandboxStillAcceptsDocumentedQuoteRequest() {
        String baseUrl = requiredEnv(
            "PARCELQUOTE_SANDBOX_BASE_URL"
        );
        String token = requiredEnv(
            "PARCELQUOTE_SANDBOX_TOKEN"
        );
        String postalCode = requiredEnv(
            "PARCELQUOTE_SANDBOX_TEST_POSTAL_CODE"
        );

        URI endpoint = URI.create(baseUrl);

        // In production test harnesses:
        // validate host against an org-approved sandbox allowlist,
        // not merely the scheme.
        if (!"https".equalsIgnoreCase(endpoint.getScheme())) {
            throw new IllegalStateException(
                "Sandbox endpoint must use HTTPS"
            );
        }

        RestClient client = RestClient.builder()
            .baseUrl(baseUrl)
            .defaultHeader(
                HttpHeaders.AUTHORIZATION,
                "Bearer " + token
            )
            .build();

        ShippingQuotes adapter =
            new ShippingProviderAdapter(client);

        ShippingQuote quote = adapter.quote(
            "sandbox-it-" + UUID.randomUUID(),
            new QuoteRequest(postalCode, 1500)
        );

        assertThat(quote.amountMinor())
            .isGreaterThanOrEqualTo(0L);
        assertThat(quote.currency())
            .isIn("VND", "USD");
    }
}
~~~

**Note:** this illustrates a **hypothetical provider**. Postal codes from the environment must be valid sandbox values accepted by the real provider. This test also needs HTTP client timeouts/deadlines, real egress allowlists, quota controls, and side-effect-free requests. Checking `https` in code is a bare minimum **not sufficient** to block wrong production hosts: real deployments need **sandbox host allowlists and secret separation**.

### 14.3. Assertions to Avoid in Live Sandbox Smoke Tests

Never assert "fee must always equal exactly 25,000 VND" if the provider can vary tariffs, times, taxes, or dynamic quotes. Assert stable contracts: response parses, required fields exist, currency is supported, amount falls in valid bounds, and business statuses match documentation. A contract test **can** assert fixed amounts only when the provider guarantees dedicated deterministic fixtures.

Never run "test every postal code," "force a 429," or "create 10,000 shipments and delete them" against unauthorized sandboxes. Those belong in HTTP stubs and authorized performance labs.

### 14.4. When Sandbox Operations Create Resources

For APIs creating shipments, payments, users, or files:

- Use dedicated accounts/namespaces with unique per-CI-run external references/idempotency keys.
- Assert create responses and save resource IDs to clean up via supported sandbox APIs.
- Clean up even on failure via `finally`/teardown where possible, backed by TTL/sweeper jobs if CI runners die.
- When "cancel" does not undo side effects (such as emails or webhooks), still account for them as real sandbox effects.
- Do not run parallel tests mutating the same sandbox resource or webhook endpoint if the provider lacks isolation.

## 15. Full Application Integration with PostgreSQL and an HTTP Stub

Adapter tests in section 10 verify the outbound boundary, yet do not prove interactions across **OrderController → OrderApplicationService → PostgreSQL → ShippingProviderAdapter**. To test that full path, boot the Spring Boot app with PostgreSQL Testcontainers, **keep the real `ShippingProviderAdapter`**, and replace only the provider endpoint with WireMock.

~~~mermaid
flowchart LR
    T["JUnit HTTP client"] --> APP["Spring Boot RANDOM_PORT"]
    APP --> S["Real OrderApplicationService"]
    S --> DB[("PostgreSQL Testcontainers")]
    S --> AD["Real ShippingProviderAdapter"]
    AD --> WM["Dynamic-port WireMock HTTP server"]
    DB --> O["orders + outbox_events"]
    WM -. "Never touches Internet" .-> STOP["Provider sandbox"]
~~~

### 15.1. JUnit/Spring TestContext Setup Skeleton

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.assertj.core.api.Assertions.assertThat;

import com.github.tomakehurst.wiremock.WireMockServer;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = "app.outbox.publisher.enabled=false"
)
class OrderShippingProviderIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    private static final WireMockServer provider =
        new WireMockServer(options().dynamicPort());

    static {
        provider.start();
    }

    @DynamicPropertySource
    static void dependencies(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url", postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username", postgres::getUsername
        );
        registry.add(
            "spring.datasource.password", postgres::getPassword
        );
        registry.add(
            "shipping.provider.base-url", provider::baseUrl
        );
        registry.add(
            "shipping.provider.api-key", () -> "stub-only-token"
        );
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    @BeforeEach
    void resetProviderJournal() {
        provider.resetAll();
    }

    @Test
    void providerUnavailableDoesNotCommitOrderOrOutbox() {
        provider.stubFor(post(urlEqualTo("/v1/quotes"))
            .willReturn(aResponse().withStatus(503)));

        String requestKey = "IT-" + UUID.randomUUID();

        HttpHeaders headers = new HttpHeaders();
        headers.set("Idempotency-Key", requestKey);

        // This API request is an illustrative application DTO.
        var payload = Map.of(
            "customerId", "C-IT",
            "destinationPostalCode", "700000",
            "weightGrams", 1500
        );

        var response = http.exchange(
            "/orders",
            HttpMethod.POST,
            new HttpEntity<>(payload, headers),
            String.class
        );

        // Assumes @RestControllerAdvice maps transient provider
        // errors to 503 per application contract.
        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.SERVICE_UNAVAILABLE);

        Long orders = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE request_key = ?",
            Long.class, requestKey
        );
        Long outbox = jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_events WHERE request_key = ?",
            Long.class, requestKey
        );

        assertThat(orders).isZero();
        assertThat(outbox).isZero();

        provider.verify(1, postRequestedFor(
            urlEqualTo("/v1/quotes")
        ));
    }

    @AfterAll
    static void stopProviderStub() {
        provider.stop();
    }
}
~~~

### 15.2. Assumptions That Must Hold When Applying

This snippet is an **integration test skeleton**, not a standalone runnable module. It requires:

- `OrderController`, order-creation service, `orders`/`outbox_events` tables, and real migrations.
- `ShippingProviderAdapter` bean wired with dynamic `shipping.provider.base-url`, and `@RestControllerAdvice` mapping provider failures to `503`.
- A business endpoint accepting the request above, or DTOs/fixtures adapted to the real contract.
- The background publisher disabled **via an application-defined feature flag** so it does not drain the outbox before assertions (the property here is not a built-in Spring Boot flag). For end-to-end Kafka tests, keep the publisher active and assert the broker.
- Prerequisite fixtures (customer, SKU, account...) seeded/committed if required by business rules; never bake test fixtures into production migrations.
- If the service writes the order before the provider fails, the transaction must roll back cleanly; if the service intentionally commits before calling the provider, adjust expectations to the published state machine rather than **forcing an architecturally invalid assertion**.

What this proves once completed: real inbound HTTP, real service, real outbound HTTP adapter to stub, and PostgreSQL transactions not committing unintended rows when external dependencies fail.

What it **does not** prove: real sandbox TLS/credentials, real provider responses, live webhooks, or Kafka (when the publisher is disabled). Those goals need tests at their own boundaries.

### 15.3. Why Not Use `@Transactional` to Clean Up HTTP Tests?

With `RANDOM_PORT`, HTTP requests run on server threads and separate transactions. `@Transactional` on a JUnit method **does not roll back** server-committed changes. Use per-test `requestKey`/owners, FK-ordered cleanup, or disposable database containers. If external resources like Kafka messages or sandbox shipments were created, PostgreSQL rollbacks will not clean them up either.

## 16. WebClient/Reactive Adapters Also Need Proper Boundaries

In Spring WebFlux projects, adapters may return `Mono<ShippingQuote>` via `WebClient`. The same two patterns hold:

- **WebClient adapter + real HTTP stub:** verify requests, headers, JSON bodies, error mapping, timeouts, and cancellation on reactive publishers.
- **Sandbox smoke:** subscribe to the publisher to send a real request to the provider sandbox, with deadlines and test isolation.

Example **assertion pattern for a hypothetical reactive adapter**:

~~~java
Mono<ShippingQuote> result = reactiveShippingAdapter.quote(
    "req-123",
    new QuoteRequest("700000", 1500)
);

StepVerifier.create(result)
    .expectNextMatches(quote ->
        quote.amountMinor() >= 0
        && quote.currency().equals("VND")
    )
    .verifyComplete();

// After publisher completes, HTTP stub verifies the request.
~~~

`reactiveShippingAdapter` is an application-defined adapter, not a built-in Spring bean; the example needs WireMock/MockWebServer and the corresponding implementation. Never call fire-and-forget `subscribe()` in services to trigger outbound HTTP while returning another Mono: errors, cancellation, and context become detached from the request. In WebFlux, never call `block()` on event-loop threads. `StepVerifier` in tests properly subscribes and awaits signals.

### Context and Trace Headers

Reactor Context and trace contexts do not automatically cross HTTP networks. When adapters must forward `traceparent`, `X-Request-ID`, or correlation headers, inspect **real outbound requests at the HTTP stub**. A unit test populating Reactor Context without verifying wire headers does not prove the provider receives that metadata.

## 17. Webhooks and Async Workflows: Sandboxes Require Different Setup

Many providers do not finish business workflows on the first response:

~~~mermaid
sequenceDiagram
    participant APP as Application
    participant SAN as Sandbox provider
    participant WH as Webhook receiver
    APP->>SAN: POST /shipments
    SAN-->>APP: 202 Accepted + operationId
    Note over SAN: Provider processes asynchronously
    SAN->>WH: Webhook shipment.ready
    WH->>WH: Verify signature, deduplicate, persist
    WH-->>SAN: 2xx acknowledge
    APP->>APP: Read processed state
~~~

At least **two independent contracts** exist here:

1. **Outbound:** application sends create request and receives `202`/operation ID.
2. **Inbound:** provider sends webhooks with signatures, headers, payloads, retries, and event IDs.

An HTTP stub can simulate webhooks, sending duplicates, invalid signatures, out-of-order events, and callback timeouts. Only a sandbox test proves the real sandbox provider emits webhooks along the configured route.

### Do Not Expect a Sandbox to Call Localhost

Internet-hosted providers normally cannot reach `http://localhost:8080/webhook` on a developer laptop or CI container. You need an **authorized callback endpoint** with HTTPS and proper routing/egress, or an organization-approved temporary webhook receiver. Never open arbitrary public tunnels exposing internal secrets/endpoints to the Internet without approval.

### Meaningful Webhook Assertions

- Event carries expected type and ID, and payload parses cleanly.
- Signature verification runs with a dedicated **sandbox signing secret**—never disable signature checks for test convenience.
- Duplicate deliveries of the same event ID never create a second payment/shipment.
- Out-of-order events never overwrite state backward.
- Webhook handlers return proper acknowledgments and persist durable processing markers per policy.
- Tests await events using bounded polling with deadlines; never use hardcoded `Thread.sleep` to guess callback arrival.
- Clean up sandbox provider resources post-test if APIs permit so sandbox data does not accumulate indefinitely.

If a sandbox lacks real webhooks or has unbounded latency, test inbound handlers thoroughly with HTTP stubs; test in sandbox only what the provider documents, without claiming full workflow coverage.

## 18. Contract Fixtures and Detecting Provider Contract Drift

HTTP stubs are models we operate ourselves. **Without cross-checking against the provider**, stubs can become "an API the team imagined": tests always stay green while production breaks whenever the provider alters fields, statuses, or semantics.

Connect two practices:

- **Local adapter contract tests** running on fixed, independent, repeatable data.
- **Periodic sandbox contract verification** checking key assumptions with fresh evidence from the real sandbox endpoint.

### 18.1. What Makes a Good Golden Fixture?

*Illustrative* resource tree:

~~~text
src/test/resources/provider-contract/
  parcelquote/
    v1/
      quote-request-valid.json
      quote-response-200.json
      quote-rejection-422.json
      quote-rate-limit-429.json
      webhook-shipment-ready.json
      expected-headers.txt
~~~

Every fixture should record provenance: provider API version, verification date/doc, endpoint, scenario, redacted fields, and semantic limits. When captured from sandbox, strip tokens, cookies, real addresses/emails, and sensitive info. **Never commit raw HTTP cassettes containing bearer tokens** to repositories.

Adapter tests feed golden responses as input and assert domain outputs against reviewed oracles. Never generate fixtures by serializing your own current production DTO and treating it as an independent source: if the DTO has a wrong field name, both code and fixture share the bug.

### 18.2. Contract Drift Takes Many Forms

| Provider change | Can parser still succeed? | Business risk |
| --- | --- | --- |
| Adds optional field | Yes, if reader tolerant | Usually low, though may change defaults |
| Drops `amountMinor` | May deserialize null | Adapter must reject, not treat as 0 |
| Changes `amountMinor` from integer to decimal string | Not guaranteed | Wrong units and rounding |
| Keeps field, changes currency unit | Yes | **Semantic breaking change** |
| Adds `PENDING_REVIEW` enum | Parser or switch may fail | State machine mismatch |
| Changes rate limit from 429 to 200 + body | HTTP client may misread as success | Wrong retries/alerting |
| Changes URL or requires API version header | May hit 404/406 | Cannot reach provider |
| Feature enabled in sandbox only, not production | Sandbox green | Production unsupported |
| Changes webhook signing algorithm | Outbound still green | Inbound rejects or weakens security |
| Changes quota/`Retry-After` semantics | Parser still green | Request storms or degraded reliability |

**Structural compatibility does not replace semantic compatibility.** Test units/currency, idempotency, state transitions, event timing, and side effects—not merely JSON field presence.

### 18.3. Avoid Naive Full-Body Snapshot Diffs

Sandbox responses often include random IDs, live timestamps, fluctuating tariffs, ephemeral links, signatures/nonces, dynamic lists, or account/region-specific fields. Assert **JSON Schema, types, required fields, enums, and semantic invariants**; compare exact bodies only when the provider guarantees deterministic fixtures.

Exact snapshots fit **contracted stub responses**. On live sandboxes, exact JSON diffs create flaky tests unrelated to real breaking changes.

### 18.4. Two-Way Contract Verification Loop

~~~mermaid
flowchart TD
    D["Verified provider docs/contract"] --> F["Versioned golden fixtures"]
    F --> L["Local adapter tests + HTTP stub"]
    S["Scheduled/opt-in sandbox smoke"] --> E["Current schema evidence"]
    E --> R{"Matches contract?"}
    R -->|"Yes"| K["Keep fixture and verified date"]
    R -->|"No"| I["Triage: sandbox drift vs. adapter bug"]
    I --> U["Review and update fixture and adapter"]
    U --> L
    U --> D
~~~

When sandbox reveals a mismatch, **never blindly overwrite golden fixtures** with the new response just to turn the suite green. Review provider documentation, release notes, environment/feature flags, and active consumers/versions to determine whether it is a contract bug or an intentional sandbox variation.

## 19. Layering CI for Both Stability and Live Evidence

A sound CI pipeline does not turn every pull request into an uptime check of the provider sandbox, nor rely forever on HTTP stubs without live evidence.

| CI tier | Suggested timing | Dependencies | Role |
| --- | --- | --- | --- |
| Service unit | Every PR | Mockito/fake port | Fast, stable business rules |
| Adapter request test | Every PR | Appropriate `MockRestServiceServer` | URL, method, body, headers, converters |
| Adapter HTTP integration | Every PR | WireMock/MockWebServer | HTTP transport, error mapping, timeouts |
| Application integration | Every PR or selective | PostgreSQL/Kafka Testcontainers + HTTP stub | Transactions, DB/outbox, and real adapter |
| Provider sandbox smoke | Scheduled, pre-release, or opt-in | Real sandbox endpoint/key | Live contract at run time |
| Sandbox async workflow | Scheduled/authorized manual run | Sandbox + webhook receiver | Provider callbacks and cleanup |
| Production canary | Separate ops process | Production | Policy-governed observation, not ad-hoc PR JUnit |

These cadences are **CI design suggestions**, adjustable by business risk, sandbox quota, and ops policy. Avoid nightly runs if the provider forbids them or costs are high.

### 19.1. Separating Tags and Configuration

- Local tests run by default without needing sandbox tokens.
- `@Tag("provider-sandbox")` tests run only in authorized workflows with `RUN_PROVIDER_SANDBOX_TESTS=true`.
- CI can exclude that tag for forked PRs or environments lacking trusted secrets.
- Sandbox workflows cap requests/concurrency and enforce approved sandbox hosts.
- Secrets are injected at runtime and masked; never print environment dumps or `Authorization`.
- If a workflow **requiring sandbox** runs without a token, fail loudly as a config error rather than silently skipping via assumptions.
- When the provider sandbox fails unexpectedly, triage as a **dependency blocker**; never weaken assertions arbitrarily to force green.

### 19.2. Failure Categories to Distinguish

| Symptom | High likelihood | Verification step |
| --- | --- | --- |
| Both unit and WireMock fail | App code/contract regression | Compare JUnit assertion against code and fixtures |
| Local green, sandbox 401 | Bad credential/scope/expiry | Check sandbox key and permissions without logging key |
| Local green, sandbox 404 | Wrong endpoint/version/region | Compare URL allowlist and provider docs |
| Sandbox 429 | Test account quota/burst | Check rate policy, run frequency |
| Sandbox 5xx/timeouts across clients | Provider sandbox outage/network | Cross-check provider status if available, don't guess |
| Sandbox 200 yet parse fails | Contract drift/data shape | Save redacted evidence, compare schemas |
| Sandbox missing webhook | Callback routing/signature/timing or unsupported | Test inbound with stub, inspect provider settings |
| Full app test fails, WireMock adapter passes | Transaction, fixture, wiring, service policy | Inspect inbound HTTP, DB, and outbox |
| Passes solo, fails in parallel | Shared stub journal, quota, or fixture | Isolate resources/accounts/keys |
| Flaky retry test | Sleep/network timing dependency | Deterministic scenario stubs, clear deadlines |

### 19.3. Should Sandbox Be a Release Gate?

For low-risk APIs, a sandbox outage might not need to block every PR if unit/adapter/full-app integration tests pass and the contract did not change. For payment integrations or critical transactions, a pre-release sandbox smoke check can be a mandatory gate. Define policies **before incidents happen**—including owners, cadence, fail-vs-blocked criteria, and fallbacks. Never label every provider anomaly "flaky" and ignore the evidence.

## 20. Common Mistakes and Diagnostic Practices

| Mistake | Why wrong | Fix |
| --- | --- | --- |
| Mocking `ShippingProviderAdapter` and calling it an HTTP adapter test | Skips entire HTTP path | Keep adapter, replace endpoint with stub |
| Verifying only mocked `RestClient.post()` calls | Unknown real URL/body/headers | `MockRestServiceServer` or HTTP stub |
| Testing only `200` | Misses 4xx/5xx, timeouts, parser errors | Deterministic error matrix |
| Calling sandbox in every unit test | Slow, flaky, quota/side effects | Separate opt-in live suite |
| Hardcoding sandbox token in source | Secret leak, hard rotation | Secret manager / CI environment |
| Sandbox test calling production URL by mistake | Risks real-world side effects | Host allowlists, credential/egress separation |
| Asserting fixed live amounts/timestamps | Provider data can vary | Assert invariants/committed fixtures |
| Trying to trigger 429 with traffic floods | Risks account bans or policy violations | Stub returning 429 |
| Retrying POST after timeout without idempotency | Creates duplicate transactions | Stable keys, lookup/reconciliation |
| Mapping all provider errors to 400 | Blames client wrongly | Contract-aligned domain mapping |
| Defaulting missing amount to 0 | Corrupts pricing | Nullable DTOs + validation |
| Printing `Authorization` in CI logs | Secret leak | Masking and safe metadata |
| Generating stub responses from app DTOs | Circular contract test | Independent golden fixtures |
| Treating green sandbox as "production certified" | Sandbox differs from production | Scope claims, release policy |
| Shared WireMock `resetAll` in parallel | Deletes another test's mappings | Isolated stubs/namespaces/concurrency control |
| Relying on JUnit rollback for HTTP tests | Server committed independently | Owner-based cleanup / disposable DBs |
| Waiting for async webhooks with sleep | Flaky | Bounded polling by exact event ID |
| Using provider APIs to seed haphazardly | Sandbox holds real side effects | Documented fixtures/cleanup |
| Ignoring sandbox teardown errors | Resources pile up across runs | Owner cleanup and fallback sweepers |

**False green:** stubs return broken JSON we crafted ourselves, or tests use Mockito at a boundary needing real HTTP.

**False red:** sandbox downtime, quotas, shared test accounts, or slow async callbacks fail CI despite unchanged code.

The cure is **test tiering**: keep local adapter tests deterministic, complemented by small, conditional sandbox verifications managed as external dependency checks.

## 21. Hands-On Exercise: Integrating a New Shipping Provider

You are building a Java/Spring Boot application with two endpoints:

~~~text
POST /orders
GET  /orders/{id}
~~~

To place orders, the system uses a hypothetical provider API:

~~~text
POST /v1/quotes
POST /v1/shipments
GET  /v1/shipments/{providerShipmentId}
~~~

The app stores `orders`/`outbox_events` in PostgreSQL and emits `OrderCreated` to Kafka. The provider sandbox supports creating fake shipments and emitting status webhooks after variable delays. Occasionally the shared sandbox account returns `429` due to team-wide quota.

### Design Requirements

1. Separate `ShippingQuotes` and `ShipmentCreator` ports alongside HTTP adapters. Decide where HTTP statuses and transport exceptions map to domain-level errors.
2. For the quote API, select test cases for Mockito, `MockRestServiceServer`, WireMock, and sandbox.
3. Identify which fixtures belong in application PostgreSQL and which belong in the sandbox test account.
4. Write WireMock stubs for valid `200`, invalid `422`, temporary `503`, and responses missing `amount`.
5. Assert real requests contain `Authorization`, `X-Request-ID`, JSON body, and exact send counts.
6. If `POST /shipments` times out **after the provider created the shipment**, describe steps needed before retrying.
7. Write a full application integration test keeping real controller/service/PostgreSQL/adapter while stubbing only the provider, then assert orders/outbox/stock.
8. Design an opt-in sandbox smoke test creating one fake shipment with documented test input, checking the ID, and cleaning up.
9. Design an inbound webhook test with an authorized HTTPS callback, signatures, idempotency, retries, and deadlines.
10. Choose a CI matrix for PRs, scheduled runs, and pre-release, separating dependency outages from regressions.

### Suggested Answers

| Topic | Approach |
| --- | --- |
| Ports/adapters | Stable domain ports; adapters translate JSON/status/transport to domain outcomes |
| Service tests | Mockito on ports for business logic, never claiming HTTP was tested |
| Adapter contracts | Dynamic-port HTTP stub, assert real endpoints/headers/bodies/responses |
| HTTP errors | Stub deterministically returns 422, 429, 5xx, malformed bodies, timeouts |
| PostgreSQL fixtures | Per-test request key, SKU, and order ID; commit before HTTP requests |
| Sandbox fixtures | Dedicated account, documented test data, idempotency keys/cleanup |
| Shipment timeout | Unknown outcome; stable key and lookup/reconciliation per provider docs |
| App integration | PostgreSQL Testcontainers + real adapter + WireMock; assert DB/outbox |
| Live sandbox | Opt-in, sandbox secrets, HTTPS host allowlist, minimal requests |
| Webhooks | Signature verification, event ID, duplicate handling, polling deadlines |
| CI | Local deterministic PRs; scheduled/opt-in sandbox; risk-based pre-release gates |

### End-to-End Test Case Review Example

**Given:** customer `C-IT` and product `SKU-IT-X` exist in test PostgreSQL with sufficient stock; request key `it-order-123` does not exist yet.

**When:** calling `POST /orders`, WireMock quotes `25000 VND` but returns `503` when the adapter creates the shipment.

**Then:** under the business assumption "do not commit an order without creating a shipment," the application returns an appropriate dependency error, PostgreSQL has no committed order/outbox for `it-order-123`, stock is untouched, and WireMock sees only the calls matching retry policy. If the architecture instead uses a saga accepting the order first and creating shipments asynchronously, **expected states differ**: an order in `PENDING_SHIPMENT`, proper outbox/events, and compensation/retry handling. Never force one transaction style onto every domain.

### Two Reasoning Questions

**A.** WireMock received one `POST /v1/shipments` and the adapter returned an ID matching the fixture—is that enough to guarantee the provider sandbox can create shipments?

**Not yet.** That proves the adapter sends/receives accurately against an HTTP stub. Proving the provider sandbox currently supports that flow requires an authorized live smoke test.

**B.** If sandbox smoke creates a shipment successfully, can we delete all WireMock negative tests?

**No.** Sandboxes cannot reliably trigger every fault condition—especially socket resets, corrupt bodies, rate limits, timeouts, and idempotency races. Local stubs provide those scenarios safely and repeatably.

## 22. Pre-CI Review Checklist

- [ ] Test goal clearly identifies domain service, HTTP adapter, app integration, or provider sandbox.
- [ ] Adapter tests keep the real HTTP adapter without mocking the component under test.
- [ ] HTTP stubs run on dynamic ports; no hardcoded endpoints or shared mutable stubs under parallel runs.
- [ ] Request assertions verify method, URL, query, body, `Content-Type`, auth header, and correlation ID.
- [ ] Response assertions verify required fields, types, units/currency, and domain invariants.
- [ ] Negative tests cover 4xx, 429, 5xx, malformed JSON, missing bodies, and transport timeouts.
- [ ] HTTP status failures are separated from transport/socket/DNS/TLS failures.
- [ ] Retries have max attempts, backoff/deadlines, and never blindly retry side-effecting POSTs.
- [ ] Idempotency keys stay stable across attempts; unknown outcomes have reconciliation policies.
- [ ] Golden fixtures record provenance/versions and are reviewed independently of adapter serializers.
- [ ] Sandbox smoke tests are authorized, opt-in, and stay within reasonable request/quota limits.
- [ ] Sandbox URLs/hosts enforce HTTPS and allowlists, preventing accidental production calls.
- [ ] Sandbox keys differ from production, come from secrets, and stay out of logs/fixtures.
- [ ] Test data is provider-approved, owned, and cleaned up when creating side effects.
- [ ] Tests never assert fixed live prices/timestamps/random IDs unless guaranteed by the provider.
- [ ] `401/403/429/5xx` errors map properly without leaking secrets to callers.
- [ ] Sandbox tests never flood traffic to force 429s.
- [ ] Webhooks (if any) verify signatures, event IDs, duplicates, async deadlines, and callback scope.
- [ ] Full app tests keep real Spring Boot controller/service, adapter, and PostgreSQL.
- [ ] PostgreSQL Testcontainers runs real migrations and commits fixtures prior to HTTP requests.
- [ ] Transaction commits/rollbacks and order/outbox/stock are asserted by request key.
- [ ] Kafka/outbox is tested against real dependencies when delivery is in scope.
- [ ] JUnit `@Transactional` on HTTP tests is not mistaken for server-thread rollback.
- [ ] Tests never reset shared WireMock journals or delete another test's fixtures.
- [ ] Sandbox outages, quotas, and credential misconfigurations are triaged separately from code regressions.
- [ ] CI PRs run the deterministic local suite; opt-in/scheduled sandboxes have clear release policies.
- [ ] Async tests enforce deadlines rather than relying on hardcoded `Thread.sleep`.
- [ ] No tokens, customer data, or raw sensitive provider payloads are written to CI logs/fixtures.

**Core principle:** **adapter testing** and **calling a provider sandbox** provide two distinct layers of evidence. For adapters, use HTTP stubs to deterministically test real requests/responses, errors, timeouts, and idempotency. For sandboxes, selectively verify the provider still serves its documented contract within authorized credentials, quotas, and data lifecycles. Combining JUnit, Spring TestContext, and PostgreSQL/Kafka Testcontainers verifies the full path from API through transactions and outbound HTTP **without tying every pull request to external system uptime**.
