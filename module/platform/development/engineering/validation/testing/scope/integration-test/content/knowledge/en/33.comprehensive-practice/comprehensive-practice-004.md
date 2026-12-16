# Testing an HTTP Adapter with Simulated Timeouts, Retries, and Error Responses

> **Chapter:** Comprehensive Practice  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Focus:** Learn to design integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies. Practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build CI-stable suites.

## Learning Objectives and Deliverables

After completing this practice, you will be able to:

1. Design an **HTTP outbound adapter** following ports-and-adapters: business code depends on an abstract port, while RestClient/WebClient depends on the HTTP provider.
2. Spin up a simulated HTTP server **actually listening on TCP** using MockWebServer or WireMock, rather than merely mocking Java methods to return fake DTOs.
3. Verify **HTTP method, path, query parameters, headers, JSON responses, and error bodies** against the contract; distinguish guaranteed contract details from implementation details.
4. Simulate **connect timeout, read/response timeout, disconnect, 429, 500/502/503/504, 400/401/403/404/422, malformed JSON** and observe exactly how the adapter classifies them.
5. Implement a retry policy with **max attempts, delay/backoff, Retry-After, total deadline, resource limits, and error classification**, never retrying every error blindly.
6. Distinguish **requests safe to retry** from mutations that committed before losing the response; protect POST commands with an **idempotency key** or reconciliation mechanism.
7. Combine **JUnit Jupiter, MockWebServer, Spring RestClient, Spring TestContext, and PostgreSQL Testcontainers** to verify HTTP responses, database transactions, side effects, and fixture isolation.
8. Collect useful CI diagnostics: requestId, attempt count, duration, mapped ports, root error, committed/inconclusive status, without logging credentials.
9. Recognize limitations: a mock HTTP server does not prove 100% compatibility with a live remote provider, MockMvc does not prove inbound TLS/TCP, and testing one retry sequence does not prove every distributed interleaving.

**Deliverable:** a deterministic test suite verifying an HTTP shipping-quote adapter—covering the happy path, error responses, retries, timeouts, and the branch that writes no reservation when downstream fails—paired with a CI deployment checklist.

## 1. Why Is an HTTP Adapter a Focal Point of Integration Testing?

A unit test like:

~~~java
when(shippingClient.quote("SKU-42", 2))
    .thenReturn(new ShippingQuote("q-1", 2500, "USD"));
~~~

only proves the service uses a mocked result as programmed. It does **not** prove that:

- The adapter actually sends an HTTP **GET** to the right URI, encodes query parameters properly, or attaches tenant/correlation headers.
- Real JSON deserializes into the DTO with the right types and currency units.
- HTTP 429/503 are classified and retried per policy.
- TLS/DNS/connect/read timeouts are mapped appropriately.
- A timeout after the provider performs a side effect avoids being retried into a duplicate operation.
- The controller returns the right API error and PostgreSQL **commits no partial data** when quoting fails.

An integration test must keep the **real adapter + real HTTP client + real codec + real TCP server**, replacing only the **external HTTP dependency with a scripted simulated server**.

### 1.1. Example System

~~~mermaid
flowchart LR
    C[API client] --> API[ReservationController]
    API --> S[ReservationService]
    S --> P[ShippingQuotePort]
    P --> A[ShippingQuoteHttpAdapter]
    A --> H[RestClient / HTTP stack]
    H -->|TCP GET| M[MockWebServer]
    S --> TX[Spring transaction]
    TX --> DB[(PostgreSQL Testcontainers)]
    M -->|200 / 429 / 503 / timeout| H
    API --> O[HTTP receipt or error]
~~~

In production, M is replaced by the external provider's shipping quote service. In integration tests, MockWebServer captures requests and plays scripted responses/faults at the same HTTP boundary. **Never** use production networks or credentials to simulate faults.

### 1.2. Minimum Provider Contract

Request:

~~~http
GET /v1/quotes?sku=SKU-42&quantity=2 HTTP/1.1
Accept: application/json
X-Tenant-Id: tenant-it-123
X-Correlation-Id: 8db297f2-57fa-4f53-a80e-b12c6163e651
~~~

Success response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "quoteId": "quote-001",
  "shippingMinorUnits": 2500,
  "currency": "USD"
}
~~~

In this example USD's minor unit is cents; **shippingMinorUnits** avoids double arithmetic for money and makes units explicit. Your application contract might use VND/whole units or another Money object, but tests must assert exact values and currency.

Rate-limit response:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 2
Content-Type: application/json

{"code":"RATE_LIMITED"}
~~~

Temporarily unavailable provider response:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 1
Content-Type: application/json

{"code":"UPSTREAM_UNAVAILABLE"}
~~~

Quote not found response:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/json

{"code":"QUOTE_NOT_FOUND"}
~~~

**Contract note:** error codes and `Retry-After` in these examples are hypothetical provider conventions. Real systems must consult provider documentation to determine exact semantics, auth, versioning, rate limits, and idempotency.

## 2. Defining the Practice Boundary Properly

| Component | Real or Simulated? | Evidence Obtained |
|---|---|---|
| ShippingQuoteHttpAdapter | **Real** | URI building, headers, timeouts, mapping, retries |
| Spring RestClient | **Real** | HTTP request/response, serialization/deserialization |
| MockWebServer | **Fake server, real TCP** | Method/path/query/header/response status/delay |
| ReservationService | **Real** in full integration suite | Service orchestration and transactions |
| PostgreSQLContainer | **Real PostgreSQL in Docker** | SQL, constraints, commit/rollback |
| Spring TestContext | **Real** | Bean wiring, injected HTTP base URL, datasource |
| Production shipping provider | **Not called** | Cannot conclude the live provider always behaves identically |
| Production DNS/CDN/TLS/load balancer | **Not tested by default** | Requires dedicated contract/sandbox/TLS environment |

**Distinguishing integration test from fake:** a fake server **replaces an external process**, rather than replacing RestClient/the adapter with Mockito. HTTP interactions still pass through sockets, status codes, headers, and codecs.

### 2.1. Three Complementary Test Levels

1. **Retry policy unit test:** pass synthetic faults and fake clock/sleeper to assert decisions/backoff without starting TCP.
2. **HTTP adapter integration:** start MockWebServer, use real RestClient, verify wire requests and responses after retries.
3. **Application integration:** Spring TestContext + PostgreSQL Testcontainers + HTTP stub, verify API errors and database state when downstream fails.

Add contract tests against the **provider sandbox** when you need to verify the live provider's response schemas/certs/semantics. Avoid cramming every scenario into one giant test where failures obscure which hop broke.

## 3. HTTP Fault Matrix and Expected Behavior

### 3.1. Decide by Error Category, Never Catch Broad Exception

| Adapter Observation | Example | Retry GET Quote? | Target Outcome |
|---|---|---|---|
| **200 + valid JSON** | Quote ID + amount + currency | No | Return ShippingQuote |
| **200 + invalid body** | Missing amount, wrong currency | Not by default | DependencyProtocolException |
| **204 No Content** | Missing DTO per contract | No | Protocol error |
| **400 Bad Request** | Invalid SKU/quantity | No | UpstreamRejectedRequest |
| **401 Unauthorized** | Invalid API credential | No | DependencyAuthenticationFailure |
| **403 Forbidden** | Access denied | No | DependencyAuthorizationFailure |
| **404 Not Found** | Quote missing | Not by default | ShippingQuoteNotFound |
| **409 Conflict** | Provider conflict | Per contract | Typed conflict; no default retry |
| **422 Unprocessable Entity** | Validation failed | No | UpstreamRejectedRequest |
| **429 Too Many Requests** | Rate limited | Yes, if bounded | Respect Retry-After/backoff, then typed unavailable |
| **500 Internal Server Error** | Provider bug | Per specific policy | No unbounded automatic retry |
| **502 Bad Gateway** | Transient proxy/gateway | Yes, if bounded | Retry, then success/unavailable |
| **503 Service Unavailable** | Overload/maintenance | Yes, if bounded | Retry, then success/unavailable |
| **504 Gateway Timeout** | Downstream gateway timeout | Yes, if GET is safe | Retry, then success/unavailable |
| **Connect timeout** | TCP handshake misses budget | Yes, if policy allows | Transport timeout |
| **Read/response timeout** | TCP open, server silent | Yes for safe GET | Unknown response, bounded retry |
| **TLS auth/certificate** | Invalid CA/hostname | **No** | Configuration/security failure |
| **Permanent invalid DNS** | Wrong domain | Usually no | Configuration/network failure |
| **Client timeout after POST commit** | Payment already charged | **Never blind retry** | Reconcile by key |

There is no universal rule that every 500 should retry. Some providers return 500 for permanent bugs; policy must reflect the contract and observed behavior. This practice retries only **429, 502, 503, 504, and selected transient transport I/O**, classifying 500 as a non-retryable provider failure.

### 3.2. "Timeout" Encompasses Multiple Stages

~~~mermaid
sequenceDiagram
    participant A as HTTP Adapter
    participant N as Network/Proxy
    participant P as Provider
    A->>N: DNS/TCP/TLS connect
    Note over A,N: Connect timeout occurs at this stage
    N->>P: Send request
    Note over A,P: Request may already reach provider
    P->>P: Calculate quote / side effect
    P-->>N: Response headers/body
    N-->>A: Response bytes
    Note over A,P: Read timeout if response arrives too late
~~~

- **Connection timeout:** TCP endpoint fails to connect within budget; with TLS, handshake timeouts also apply at the appropriate layer.
- **Read/response timeout:** connection succeeded and the request may already have been processed; never assume the provider did nothing.
- **Write/request-body timeout:** slow upload or connection reset; part of the body may have reached the provider.
- **Overall deadline:** total time limit across all attempts and backoff; never confuse this with per-attempt timeout.

An **HTTP 504** response is a message from a server/gateway, distinct from a client-side timeout **IOException**. Tests should distinguish them because logging, retries, and reconciliation can differ.

### 3.3. Response Status Differs from Transport Exception

RestClient typically converts 4xx/5xx from `retrieve()` into **RestClientResponseException** carrying status/headers/body. Network errors surface as **ResourceAccessException** or transport exceptions depending on the request factory. Valid HTTP status with invalid JSON schema is a **protocol/decoding error**, not automatically grouped with 503.

Keep these categories separate in the adapter so controllers or orchestrators never catch `Exception` and return **404 or 409** for database/provider connectivity failures.

## 4. Comprehensive Test Scenarios and Acceptance Criteria

| ID | Given (stub) | When | Then Adapter / Business |
|---|---|---|---|
| S01 | 200 valid quote | GET once | Valid DTO; one HTTP request |
| S02 | 503 then 200 | GET quote | Two provider responses; retried within budget |
| S03 | 429 Retry-After: 2 then 200 | GET quote | Respects delay cap, no real sleep in unit test |
| S04 | Consecutive 503s | GET quote | Typed error after maxAttempts; no infinite attempts |
| S05 | 404 | GET quote | Typed not-found; no retry |
| S06 | 401/403 | GET quote | Fail fast, never log Authorization |
| S07 | 400/422 | GET quote | Typed invalid request; no retry |
| S08 | 500 | GET quote | Per this policy: fail fast |
| S09 | 200 JSON missing/invalid field | GET quote | Protocol failure, no false success |
| S10 | Connection dropped | GET quote | Typed transport error; bounded retry if allowed |
| S11 | Server fails to respond in time | GET quote | Read timeout; suite does not hang |
| S12 | 429 Retry-After HTTP-date | GET quote | Delay computed via injected Clock |
| S13 | Query contains special characters | GET quote | Query value decodes intact, no manual URL concatenation |
| S14 | Adapter unavailable | POST reservation | No partial reservation/stock/outbox persisted |
| S15 | Retry with same idempotency key | POST mutation | No double charge/booking when response lost |
| S16 | N concurrent requests | Provider overload | Retry budget avoids retry storm/bulkhead leak |

**Passing criterion:** every scenario explicitly verifies the **outbound wire request**, returned result or typed exception, attempt count per policy, bounded total duration, and DB side effects when orchestration involves a transaction.

## 5. Project Setup: Dependencies, Versions, and Test Structure

### 5.1. Required Components

The examples use Java 17+ and Spring Boot 3.x with Spring Framework 6.1+ (providing `RestClient`). Library layout:

| Purpose | Component | Notes |
|---|---|---|
| Outbound HTTP client | spring-web / RestClient | Use real implementation |
| Spring dependency injection | spring-boot-starter | For app integration tests |
| JUnit/AssertJ/Mockito | spring-boot-starter-test | Use Mockito only in appropriate unit/layers |
| TCP fake HTTP server | okhttp3.mockwebserver.MockWebServer | Version aligned with OkHttp/Okio |
| DB Testcontainers | Testcontainers PostgreSQL + JUnit Jupiter | Requires accessible Docker daemon |
| SQL/transaction | spring-jdbc + PostgreSQL driver | Use real PostgreSQL |
| Inbound HTTP test | spring-boot-starter-web + spring-test | MockMvc or RANDOM_PORT |
| Async waiting | Awaitility when needed | Polling with deadline, no fixed sleep |
| Metrics | Micrometer if project uses it | Not mandatory in every adapter test |

Example Gradle Kotlin DSL configuration for a project already using Spring Boot dependency management:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("com.squareup.okhttp3:mockwebserver")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testImplementation("org.awaitility:awaitility")
}
~~~

**Important:** Gradle cannot infer versions if your project/BOM/version catalog does not manage those dependencies. MockWebServer, OkHttp, and Okio must share compatible versions; Testcontainers modules must align via a BOM or matching versions. Some Testcontainers major versions rename artifacts/packages; lock versions to your project rather than mixing examples across major versions.

### 5.2. Proposed Code and Test Layout

~~~text
src/main/java/example/shipping/
  ShippingQuotePort.java
  ShippingQuote.java
  QuoteFailure.java
  QuoteHttpAdapter.java
  QuoteHttpConfiguration.java
  ReservationService.java

src/test/java/example/shipping/
  QuoteHttpAdapterIT.java
  QuoteRetryPolicyTest.java
  QuoteHttpAdapterSpringIT.java
  ReservationWithQuoteIT.java

src/main/resources/db/migration/
  V1__reservation.sql

src/test/resources/
  application-test.yml
~~~

This is a blueprint for learners to implement; code snippets in this lesson form interconnected building blocks. Adapt packages, dependency versions, security configuration, and HTTP contracts to your actual application before running.

### 5.3. Which Tests Need Docker?

- **QuoteHttpAdapterIT** uses an in-JVM TCP MockWebServer and can run **without Docker**.
- **ReservationWithQuoteIT** needs `PostgreSQLContainer` and Spring TestContext and therefore **requires a Docker/Testcontainers runtime**.
- If the provider stub runs inside a `GenericContainer` rather than in-JVM, even the adapter-only suite needs Docker.

Separating the two groups clarifies whether a failure comes from the **HTTP adapter** or **database/container/Spring wiring**. A Docker image pull failure is not evidence of a broken adapter retry.

## 6. Ports-and-Adapters: Domain Data and Stable Error Hierarchy

### 6.1. Port Independent of HTTP Status Codes

~~~java
package example.shipping;

public interface ShippingQuotePort {
    ShippingQuote quote(
        String tenantId,
        String sku,
        int quantity,
        String correlationId
    );
}
~~~

Domain value:

~~~java
package example.shipping;

public record ShippingQuote(
    String quoteId,
    long shippingMinorUnits,
    String currency
) {}
~~~

Business callers need not know whether the implementation uses RestClient, WebClient, or gRPC. The adapter translates transport/provider errors into meaningful typed failures. **Never** leak raw response bodies containing secrets to controllers.

### 6.2. Typed Failure Hierarchy for Application Handling

~~~java
package example.shipping;

public final class QuoteFailure extends RuntimeException {

    public enum Kind {
        NOT_FOUND,
        INVALID_REQUEST,
        AUTHENTICATION,
        AUTHORIZATION,
        UPSTREAM_UNAVAILABLE,
        TRANSPORT,
        PROTOCOL,
        INTERRUPTED
    }

    private final Kind kind;
    private final Integer upstreamStatus;

    public QuoteFailure(
            Kind kind,
            Integer upstreamStatus,
            String message,
            Throwable cause) {
        super(message, cause);
        this.kind = kind;
        this.upstreamStatus = upstreamStatus;
    }

    public Kind kind() { return kind; }
    public Integer upstreamStatus() { return upstreamStatus; }
}
~~~

**Kind is an application-level classification**, not an HTTP client exception name. A 401 from the provider does not mean the API end-user must log in again; it usually means the **service's credentials for calling the provider are invalid**. The controller should return a response/alert per system security policy, never forwarding raw tokens or provider bodies.

### 6.3. Wire DTO and Validation

~~~java
package example.shipping;

public record QuoteWireResponse(
    String quoteId,
    Long shippingMinorUnits,
    String currency
) {}
~~~

Differences from the domain record:

- Uses nullable **Long** in the wire DTO to detect missing fields.
- Domain **long** is constructed only after verifying non-null and non-negative.
- `quoteId` must not be blank.
- `currency` must belong to the allowlist/match the contract; this example accepts only **USD**.
- Never default a missing amount to `0` and treat it as valid.

Validation logic:

~~~java
private ShippingQuote validate(QuoteWireResponse body) {
    if (body == null
            || body.quoteId() == null
            || body.quoteId().isBlank()
            || body.shippingMinorUnits() == null
            || body.shippingMinorUnits() < 0
            || !"USD".equals(body.currency())) {
        throw new QuoteFailure(
            QuoteFailure.Kind.PROTOCOL,
            null,
            "Quote response violates provider contract",
            null
        );
    }
    return new ShippingQuote(
        body.quoteId(),
        body.shippingMinorUnits(),
        body.currency()
    );
}
~~~

If the provider supports multiple currencies, replace the hardcoded check with the appropriate **business currency policy**. The key principle is testing **types, values, and relationships** with the request, not merely that JSON parsed.

## 7. Designing the Retry Policy Before Writing the Loop

### 7.1. Mandatory Parameters

~~~text
maxAttempts = 3
connectTimeout = 300 ms
readTimeout = 700 ms
initialBackoff = 50 ms
maxBackoff = 500 ms
maxElapsedBudget = 5 s
retryable statuses = 429, 502, 503, 504
retryable transport = selected transient I/O for safe GET
non-retryable = 400, 401, 403, 404, 422, 500, protocol decoding
~~~

These numbers are **illustrative settings**, not optimal timeouts/SLOs for every system. Derive them from provider contracts, latency distributions, and API caller deadlines. **maxAttempts is the maximum total number of transmissions, including the first**, not the count of retries after the first attempt.

### 7.2. Retry Budget and Total Elapsed Time

If all three attempts take their full budget:

~~~text
Attempt 1: up to 700 ms response timeout (+ connect budget)
Wait 1: 50 ms
Attempt 2: up to 700 ms
Wait 2: 100 ms
Attempt 3: up to 700 ms
~~~

Total duration can exceed the sum of backoffs, plus DNS/TCP/TLS, queuing, and parsing. **Setting `maxAttempts` alone does not enforce a total deadline.** You need per-request/attempt timeouts, remaining-budget checks before retrying, and if a **hard end-to-end deadline** is required, a cancellation/timeout mechanism spanning the entire HTTP operation.

With synchronous RestClient, a true overall deadline may require an end-to-end request timeout from the underlying client or caller-level deadline; do not assume checking `System.nanoTime` before each retry can interrupt a hung read.

### 7.3. Exponential Backoff with Jitter

Base backoff:

\[
d_n = \min(d_{\max}, d_0 \times 2^{n-1})
\]

where \(n=1\) is the wait **after the first failed attempt**. With d0=50 ms and cap=500 ms: 50, 100, 200, 400, 500, ...

Jitter prevents thousands of clients from retrying in lockstep. For instance, **full jitter** picks randomly in `[0, d_n]`. In unit tests, inject a random seed/strategy for meaningful assertions; never assert exact millisecond wall-clock delays on CI.

### 7.4. `Retry-After` Takes Precedence When the Server Requests Longer

HTTP `Retry-After` can be:

~~~http
Retry-After: 2
~~~

or an RFC HTTP-date:

~~~http
Retry-After: Sat, 12 Dec 2026 08:00:00 GMT
~~~

**Never clamp `Retry-After: 120` down to 1 second just because `maxBackoff=1s`.** If the server asks to wait 120s while only 4s remain in the caller's deadline, return a typed error/skip the retry rather than hammering the provider and violating its rate-limit policy. `maxBackoff` caps **client-generated backoff**, not permission to ignore server-mandated waits.

### 7.5. Retrying Is Permitted Only When Operation Semantics Are Safe

`GET quote` is typically designed to be **safe/idempotent**, making retries reasonable. However:

- Some providers bill per quote request; check contracts, rate limits, and cost.
- `POST` charge/payment/cancel has side effects: a timeout after commit must never be retried with a new `requestId`.
- `PUT`/`PATCH`/`DELETE` are not automatically safe in every backend; HTTP method alone does not replace provider idempotency guarantees.
- Same idempotency key with a **different payload** must be treated as a conflict, never a valid replay.

Retry policy must be tied to **operation semantics and business deadlines**, never blanket-retrying every HTTP call.

### 7.6. Two Limits to Prevent Retry Storms

A client with `maxAttempts=3` is not enough when 10,000 requests arrive concurrently:

~~~text
10,000 initial requests
10,000 second attempts
10,000 third attempts
= up to 30,000 outbound attempts
~~~

Combine concurrency limits/bulkheads, circuit breakers, service-wide retry budgets, rate-limit handling, jitter, and timeouts. Place retries at the right layer; avoid stacking 3 retries in the HTTP adapter, 3 in the service caller, and 3 in the API gateway—producing **27 requests**.

## 8. Configuring RestClient with Intentional Timeouts

### 8.1. Sample Spring Configuration

~~~java
package example.shipping;

import java.net.http.HttpClient;
import java.time.Clock;
import java.time.Duration;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
public class QuoteHttpConfiguration {

    @Bean("shippingQuoteRestClient")
    RestClient shippingQuoteRestClient(Environment env) {
        String baseUrl = env.getRequiredProperty(
            "shipping.quote.base-url"
        );

        HttpClient jdkClient = HttpClient.newBuilder()
            .connectTimeout(Duration.ofMillis(300))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        JdkClientHttpRequestFactory factory =
            new JdkClientHttpRequestFactory(jdkClient);
        factory.setReadTimeout(Duration.ofMillis(700));

        return RestClient.builder()
            .baseUrl(baseUrl)
            .requestFactory(factory)
            .build();
    }

    @Bean
    ShippingQuotePort shippingQuotePort(
            @Qualifier("shippingQuoteRestClient")
                RestClient client) {

        QuoteRetrySettings policy = new QuoteRetrySettings(
            3,
            Duration.ofMillis(50),
            Duration.ofMillis(500),
            Duration.ofSeconds(5)
        );

        return new QuoteHttpAdapter(
            client, policy,
            delay -> Thread.sleep(delay.toMillis()),
            Clock.systemUTC(),
            System::nanoTime
        );
    }
}
~~~

This configuration targets **Spring Framework versions supporting `JdkClientHttpRequestFactory.setReadTimeout(Duration)`**. Across other Spring/HTTP client versions, APIs may differ; check your project's versions. Combining read timeout and connect timeout blocks many infinite waits, though it **does not automatically create a global end-to-end deadline for every operation in a workflow**.

Do not configure a single shared global RestClient with one timeout for all dependencies: different providers have different latency and security policies. Use named beans/typed configurations per adapter.

### 8.2. Why Not Use One Time Budget for Every Request?

A shipping quote may need to respond quickly so an API can reserve stock within seconds. A 100 MB file upload or batch export has a completely different budget. A configuration like:

~~~yaml
shipping:
  quote:
    base-url: "http://localhost:9999"
    connect-timeout: 300ms
    response-timeout: 700ms
    retry:
      max-attempts: 3
      base-delay: 50ms
      max-delay: 500ms
      budget: 5s
~~~

is purely an **example property structure**; the Java snippet above hardcodes settings for clarity and does not bind all fields yet. In real implementations, use validated `@ConfigurationProperties`, profile/test overrides, and safe defaults. Never leave the production base URL as default for integration tests: tests must **inject the MockWebServer URL**.

### 8.3. A Misconfiguration That Causes Mysterious Timeouts

The JVM runs inside a Docker job container, the HTTP stub runs in **another container**, yet the adapter is configured as:

~~~text
shipping.quote.base-url=http://localhost:8080
~~~

`localhost` inside the JVM container is not necessarily the stub container. With MockWebServer running in the same JVM, the URL returned by the server works for that JVM. When the Spring application runs in a separate container, use the appropriate **network alias/internal port** or host gateway.

## 9. Implementation: A Testable Retry Adapter

### 9.1. Small Abstractions for Wait Time

~~~java
package example.shipping;

import java.time.Duration;

public record QuoteRetrySettings(
    int maxAttempts,
    Duration initialBackoff,
    Duration maxBackoff,
    Duration maxElapsed
) {
    public QuoteRetrySettings {
        if (maxAttempts < 1
                || initialBackoff.isNegative()
                || initialBackoff.isZero()
                || maxBackoff.compareTo(initialBackoff) < 0
                || maxElapsed.isNegative()
                || maxElapsed.isZero()) {
            throw new IllegalArgumentException(
                "Invalid quote retry configuration"
            );
        }
    }
}
~~~

~~~java
package example.shipping;

import java.time.Duration;

@FunctionalInterface
public interface RetrySleeper {
    void pause(Duration duration) throws InterruptedException;
}

@FunctionalInterface
public interface MonotonicTicker {
    long nanoTime();
}
~~~

`RetrySleeper` can be `Thread.sleep` in production and a recording fake in unit tests. `MonotonicTicker` measures elapsed time—**never** use wall-clock `Clock` for durations; `Clock` parses HTTP-date `Retry-After` headers. Separating the two time sources avoids NTP clock adjustments skewing elapsed budgets.

### 9.2. Adapter Sending HTTP via Real RestClient

~~~java
package example.shipping;

import java.net.UnknownHostException;
import java.util.Map;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import javax.net.ssl.SSLException;

import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;

import example.shipping.QuoteFailure.Kind;

public final class QuoteHttpAdapter implements ShippingQuotePort {

    private final RestClient client;
    private final QuoteRetrySettings settings;
    private final RetrySleeper sleeper;
    private final Clock clock;
    private final MonotonicTicker ticker;

    public QuoteHttpAdapter(
            RestClient client,
            QuoteRetrySettings settings,
            RetrySleeper sleeper,
            Clock clock,
            MonotonicTicker ticker) {
        this.client = client;
        this.settings = settings;
        this.sleeper = sleeper;
        this.clock = clock;
        this.ticker = ticker;
    }

    @Override
    public ShippingQuote quote(
            String tenantId,
            String sku,
            int quantity,
            String correlationId) {

        requireValidInput(tenantId, sku, quantity, correlationId);
        long started = ticker.nanoTime();

        for (int attempt = 1;
             attempt <= settings.maxAttempts();
             attempt++) {
            try {
                ResponseEntity<QuoteWireResponse> entity =
                    client.get()
                        .uri(builder -> builder
                            .path("/v1/quotes")
                            .queryParam("sku", "{sku}")
                            .queryParam("quantity", "{quantity}")
                            .build(Map.of(
                                "sku", sku,
                                "quantity", quantity
                            )))
                        .accept(MediaType.APPLICATION_JSON)
                        .header("X-Tenant-Id", tenantId)
                        .header("X-Correlation-Id", correlationId)
                        .retrieve()
                        .toEntity(QuoteWireResponse.class);

                if (entity.getStatusCode().value() != 200) {
                    throw new QuoteFailure(
                        Kind.PROTOCOL,
                        entity.getStatusCode().value(),
                        "Unexpected successful quote status",
                        null
                    );
                }

                MediaType type = entity.getHeaders().getContentType();
                if (type == null
                        || !MediaType.APPLICATION_JSON
                            .isCompatibleWith(type)) {
                    throw new QuoteFailure(
                        Kind.PROTOCOL,
                        200,
                        "Unexpected quote content type",
                        null
                    );
                }

                return validate(entity.getBody());

            } catch (RestClientResponseException responseFailure) {
                int status = responseFailure.getStatusCode().value();
                if (!retryableStatus(status)) {
                    throw mapPermanentResponse(responseFailure);
                }
                Duration delay = retryDelay(
                    attempt,
                    responseFailure.getResponseHeaders()
                );
                QuoteFailure exhausted = new QuoteFailure(
                    Kind.UPSTREAM_UNAVAILABLE,
                    status,
                    "Quote provider unavailable after retry budget",
                    responseFailure
                );
                pauseOrFail(attempt, started, delay, exhausted);

            } catch (ResourceAccessException ioFailure) {
                if (hasCause(ioFailure, SSLException.class)
                        || hasCause(
                            ioFailure, UnknownHostException.class
                        )) {
                    throw new QuoteFailure(
                        Kind.TRANSPORT,
                        null,
                        "Quote transport configuration failure",
                        ioFailure
                    );
                }
                QuoteFailure exhausted = new QuoteFailure(
                    Kind.TRANSPORT,
                    null,
                    "Quote I/O failure after retry budget",
                    ioFailure
                );
                pauseOrFail(
                    attempt, started, exponentialDelay(attempt),
                    exhausted
                );

            } catch (RestClientException protocolFailure) {
                throw new QuoteFailure(
                    Kind.PROTOCOL,
                    null,
                    "Unable to decode quote response",
                    protocolFailure
                );
            }
        }

        throw new IllegalStateException(
            "Retry loop exited without outcome"
        );
    }

    private void requireValidInput(
            String tenantId, String sku,
            int quantity, String correlationId) {
        if (tenantId == null || tenantId.isBlank()
                || sku == null || sku.isBlank()
                || quantity <= 0
                || correlationId == null
                || correlationId.isBlank()) {
            throw new IllegalArgumentException(
                "Invalid quote request"
            );
        }
    }

    private ShippingQuote validate(QuoteWireResponse body) {
        if (body == null
                || body.quoteId() == null
                || body.quoteId().isBlank()
                || body.shippingMinorUnits() == null
                || body.shippingMinorUnits() < 0
                || !"USD".equals(body.currency())) {
            throw new QuoteFailure(
                Kind.PROTOCOL,
                200,
                "Quote response violates provider contract",
                null
            );
        }
        return new ShippingQuote(
            body.quoteId(),
            body.shippingMinorUnits(),
            body.currency()
        );
    }

    private boolean retryableStatus(int status) {
        return status == 429
            || status == 502
            || status == 503
            || status == 504;
    }

    private QuoteFailure mapPermanentResponse(
            RestClientResponseException failure) {
        int status = failure.getStatusCode().value();
        Kind kind = switch (status) {
            case 404 -> Kind.NOT_FOUND;
            case 400, 409, 422 -> Kind.INVALID_REQUEST;
            case 401 -> Kind.AUTHENTICATION;
            case 403 -> Kind.AUTHORIZATION;
            default -> Kind.UPSTREAM_UNAVAILABLE;
        };
        return new QuoteFailure(
            kind,
            status,
            "Quote provider returned non-retryable error",
            failure
        );
    }

    private Duration exponentialDelay(int attempt) {
        long base = settings.initialBackoff().toMillis();
        long cap = settings.maxBackoff().toMillis();
        long factor = 1L << Math.min(attempt - 1, 20);
        long value = base > Long.MAX_VALUE / factor
            ? cap : base * factor;
        return Duration.ofMillis(Math.min(cap, value));
    }

    private Duration retryDelay(
            int attempt, HttpHeaders headers) {
        Duration backoff = exponentialDelay(attempt);
        Duration serverDelay = parseRetryAfter(headers);
        return serverDelay.compareTo(backoff) > 0
            ? serverDelay : backoff;
    }

    private Duration parseRetryAfter(HttpHeaders headers) {
        if (headers == null) return Duration.ZERO;
        String raw = headers.getFirst(HttpHeaders.RETRY_AFTER);
        if (raw == null || raw.isBlank()) {
            return Duration.ZERO;
        }
        String text = raw.trim();
        try {
            long seconds = Long.parseLong(text);
            if (seconds < 0) return Duration.ZERO;
            return Duration.ofSeconds(seconds);
        } catch (NumberFormatException notSeconds) {
            try {
                Instant date = ZonedDateTime.parse(
                    text, DateTimeFormatter.RFC_1123_DATE_TIME
                ).toInstant();
                Duration remaining = Duration.between(
                    clock.instant(), date
                );
                return remaining.isNegative()
                    ? Duration.ZERO : remaining;
            } catch (java.time.format.DateTimeParseException badDate) {
                return Duration.ZERO;
            }
        }
    }

    private void pauseOrFail(
            int attempt,
            long started,
            Duration delay,
            QuoteFailure terminalFailure) {
        if (attempt >= settings.maxAttempts()) {
            throw terminalFailure;
        }
        long elapsed = Math.max(
            0L, ticker.nanoTime() - started
        );
        long budget = settings.maxElapsed().toNanos();
        if (elapsed >= budget
                || delay.toNanos() >= budget - elapsed) {
            throw terminalFailure;
        }
        try {
            sleeper.pause(delay);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new QuoteFailure(
                Kind.INTERRUPTED,
                null,
                "Quote retry interrupted",
                interrupted
            );
        }
    }

    private <T extends Throwable> boolean hasCause(
            Throwable failure, Class<T> type) {
        Throwable cursor = failure;
        while (cursor != null) {
            if (type.isInstance(cursor)) return true;
            cursor = cursor.getCause();
        }
        return false;
    }
}
~~~

### 9.3. Limitations of the Example

This adapter is a **practice sample**, not a complete production resilience library:

- `maxElapsed` checks time before **retry/wait**, but **does not interrupt an in-flight HTTP call**; a hard deadline requires a request-level timeout or lifecycle cancellation.
- The HTTP client may perform **transparent transport retries** at a lower layer; the number of requests reaching the server does not always match Java loop iterations if the transport retries on its own.
- No circuit breaker, per-host bulkhead, jitter, or metrics yet. Add these via Resilience4j or custom policies; avoid nested retries.
- No length cap on error bodies and JSON responses. Production adapters need response-size caps and redaction to avoid memory pressure or secret leaks.
- An invalid `Retry-After` header is treated as absent and falls back to backoff; if the provider contract requires strict parsing, fail accordingly.
- Within an application transaction, never hold PostgreSQL row locks across **long HTTP timeouts/retries**. See the orchestration section below.

### 9.4. Why Not Catch `QuoteFailure` and Keep Retrying?

Every `QuoteFailure` raised by `validate` or policy logic is an **already-classified outcome**. Because `QuoteFailure` does not extend `RestClientException`, it does not fall into the HTTP client's protocol catch block. Invalid JSON becomes **PROTOCOL** rather than retrying uselessly; 401 is **AUTHENTICATION**, which will not succeed by trying 3 times.

### 9.5. Preserve the Interrupt Flag

When a thread is shutting down or cancelled, an `InterruptedException` from the sleeper must **restore the interrupt flag** and fail with the right kind. Swallowing interrupts and continuing to retry can prevent full-suite workers from stopping, causing DB cleanup to run before background requests finish and contaminating the next test's fixtures.

## 10. MockWebServer: Creating TCP Fixtures with a Clear Lifecycle

### 10.1. Why Use a Real Server Instead of Mockito-Mocking RestClient?

In HTTP adapter tests, MockWebServer:

- Binds to a **dynamic OS-assigned port**.
- Receives requests over sockets and records method/URI/headers/body.
- Returns sequential responses from a queue or routes dynamically via a `Dispatcher`.
- Can delay headers/body, disconnect sockets, or withhold responses.
- Exercises real `RestClient` and real message converters.

This replaces the **remote HTTP process**, not the adapter with a Java stub. It gives high confidence for mapping at the HTTP boundary, though it still does not prove live production provider TLS/proxy/DNS/behavior.

### 10.2. Shared Fixture for Adapter Tests

~~~java
package example.shipping;

import java.net.http.HttpClient;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

import static org.junit.jupiter.api.Assertions.*;

class QuoteHttpAdapterIT {

    private static final String VALID_JSON =
        """
        {
          "quoteId":"quote-001",
          "shippingMinorUnits":2500,
          "currency":"USD"
        }
        """;

    MockWebServer server;
    QuoteHttpAdapter adapter;
    List<Duration> recordedDelays;
    AtomicLong fakeNanos;

    @BeforeEach
    void startServer() throws Exception {
        server = new MockWebServer();
        server.start();
        recordedDelays = new ArrayList<>();
        fakeNanos = new AtomicLong();

        adapter = newAdapter(3, Duration.ofSeconds(5));
    }

    @AfterEach
    void stopServer() throws Exception {
        server.shutdown();
    }

    private QuoteHttpAdapter newAdapter(
            int attempts, Duration maxElapsed) {
        HttpClient jdk = HttpClient.newBuilder()
            .connectTimeout(Duration.ofMillis(250))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        JdkClientHttpRequestFactory factory =
            new JdkClientHttpRequestFactory(jdk);
        factory.setReadTimeout(Duration.ofMillis(350));

        RestClient client = RestClient.builder()
            .baseUrl(server.url("/").toString())
            .requestFactory(factory)
            .build();

        QuoteRetrySettings settings = new QuoteRetrySettings(
            attempts,
            Duration.ofMillis(50),
            Duration.ofMillis(500),
            maxElapsed
        );

        RetrySleeper recordingSleeper = delay -> {
            recordedDelays.add(delay);
            fakeNanos.addAndGet(delay.toNanos());
        };

        return new QuoteHttpAdapter(
            client,
            settings,
            recordingSleeper,
            Clock.fixed(
                Instant.parse("2026-12-12T00:00:00Z"),
                ZoneOffset.UTC
            ),
            fakeNanos::get
        );
    }

    private MockResponse okJson() {
        return new MockResponse()
            .setResponseCode(200)
            .setHeader("Content-Type", "application/json")
            .setBody(VALID_JSON);
    }

    private ShippingQuote call() {
        return adapter.quote(
            "tenant-it-123",
            "SKU-42",
            2,
            "correlation-it-123"
        );
    }

    private RecordedRequest captured() throws Exception {
        RecordedRequest request = server.takeRequest(
            1, TimeUnit.SECONDS
        );
        assertNotNull(request, "Expected a real HTTP request");
        return request;
    }

    // Test methods will be added in the next sections.
}
~~~

Place the test methods from the following sections **inside `QuoteHttpAdapterIT`** rather than creating a second class with the same name. Dependencies, imports, and this fixture helper are shared across the upcoming snippets.

**Important note:** `fakeNanos` advances only when `recordingSleeper` receives a delay; it does not reflect actual TCP request duration. This is suitable for asserting **backoff decisions**, not for claiming the adapter enforces a hard wall-clock deadline. Dedicated deadline/timeout tests must use a real monotonic clock and per-request timeouts.

### 10.3. Why Dynamic Ports?

~~~java
server.start();
String baseUrl = server.url("/").toString();
~~~

Never start every test on fixed ports 8080, 9090, or 10000; parallel CI runs will suffer port collisions. The returned URL should only be used within a JVM/network namespace that can actually reach it.

### 10.4. Response Queue vs Dispatcher

Queue:

~~~java
server.enqueue(
    new MockResponse().setResponseCode(503)
);
server.enqueue(okJson());
~~~

Suited for **sequential workflows with known request ordering**. If two tests run concurrently against the same server, one test can steal a response enqueued for the other.

Dispatcher:

~~~java
server.setDispatcher(new okhttp3.mockwebserver.Dispatcher() {
    @Override
    public MockResponse dispatch(RecordedRequest request) {
        if ("/v1/quotes".equals(
                request.getRequestUrl().encodedPath())) {
            String sku = request.getRequestUrl()
                .queryParameter("sku");
            if ("SKU-FAIL".equals(sku)) {
                return new MockResponse()
                    .setResponseCode(503);
            }
        }
        return new MockResponse().setResponseCode(404);
    }
});
~~~

Suited for routing responses by **request identity/parameters**, though to simulate "first 503, second 200", scope state counters per `requestId`/tenant and reset between tests. Never let a Dispatcher's mutable global counter leak from class A to class B.

## 11. S01 — Success: Verifying Response and Outbound Network Request

Place this method inside the fixture class from section 10:

~~~java
@Test
void successReturnsQuoteAndSendsCorrectRequest()
        throws Exception {
    server.enqueue(okJson());

    ShippingQuote quote = call();

    assertEquals("quote-001", quote.quoteId());
    assertEquals(2500L, quote.shippingMinorUnits());
    assertEquals("USD", quote.currency());

    RecordedRequest request = captured();
    assertEquals("GET", request.getMethod());
    assertEquals(
        "/v1/quotes",
        request.getRequestUrl().encodedPath()
    );
    assertEquals(
        "SKU-42",
        request.getRequestUrl().queryParameter("sku")
    );
    assertEquals(
        "2",
        request.getRequestUrl().queryParameter("quantity")
    );
    assertEquals(
        "tenant-it-123",
        request.getHeader("X-Tenant-Id")
    );
    assertEquals(
        "correlation-it-123",
        request.getHeader("X-Correlation-Id")
    );
    assertTrue(request.getHeader("Accept")
        .contains("application/json"));
    assertEquals(1, server.getRequestCount());
    assertTrue(recordedDelays.isEmpty());
}
~~~

**Why not compare raw URL strings?** Query parameter ordering is rarely part of the contract. If a refactor swaps `sku` and `quantity` while still sending properly URL-encoded values, the test should not FAIL. Use `RecordedRequest.getRequestUrl().queryParameter` to compare **decoded values**.

### 11.1. S13 — SKU with Spaces, Slashes, and Ampersands

~~~java
@Test
void specialCharactersInSkuAreEncodedAsOneQueryValue()
        throws Exception {
    server.enqueue(okJson());
    String special = "SKU/blue & large";

    ShippingQuote quote = adapter.quote(
        "tenant-it-123",
        special,
        2,
        "correlation-it-123"
    );

    assertEquals("quote-001", quote.quoteId());
    RecordedRequest request = captured();
    assertEquals(
        special,
        request.getRequestUrl().queryParameter("sku")
    );
    assertEquals(
        "2",
        request.getRequestUrl().queryParameter("quantity")
    );
    assertEquals(1, server.getRequestCount());
}
~~~

Using URI template variables in the adapter ensures Spring encodes input as **one query value**, rather than concatenating strings in a way that turns `&` into a new parameter. If a provider requires **canonical URL bytes for HMAC signing**, keep a separate canonicalization suite; normal semantic query tests do not replace signature tests.

### 11.2. Guarding Against False Positives When Only Status Succeeds

A test that only asserts `quote != null` can PASS even if:

- The adapter returns a `quoteId` from another response.
- `shippingMinorUnits` was mis-mapped between minor and major units.
- The tenant header was omitted, causing the provider to fall back to a default tenant.
- Quantity was hardcoded to 1 when the request asked for 2.

Assert **domain response semantics** and the **outbound HTTP request contract** together. When PostgreSQL is involved, also cross-check the quote against reservation/checkout records if the quote feeds a transaction.

### 11.3. Sensitive Headers

If the provider uses `Authorization: Bearer <token>`:

- Supply the token from test-only configuration/secret store.
- In HTTP adapter tests, assert **header presence/expected prefix** when appropriate without printing the token in assertion failures.
- Against a mock server, use a sentinel token that is not a production secret.
- Never dump an entire `RecordedRequest` when it contains `Authorization`.
- Test separately that missing/expired tokens result in 401 and the adapter does not retry.

## 12. S02 and S04 — Retrying on 503 and Stopping at `maxAttempts`

### 12.1. 503 Then 200: Exactly One Adapter-Level Retry

~~~java
@Test
void serviceUnavailableThenSuccessRetriesOnce() {
    server.enqueue(new MockResponse()
        .setResponseCode(503)
        .setHeader("Content-Type", "application/json")
        .setBody("{\"code\":\"UPSTREAM_UNAVAILABLE\"}"));
    server.enqueue(okJson());

    ShippingQuote quote = call();

    assertEquals("quote-001", quote.quoteId());
    assertEquals(2, server.getRequestCount());
    assertEquals(
        List.of(Duration.ofMillis(50)),
        recordedDelays
    );
}
~~~

Policy for this lesson: 503 is retryable; `maxAttempts=3`. MockWebServer returns a **real HTTP status**, and the adapter must issue a second request. Because this tests the **adapter's retry behavior**, asserting request count is appropriate.

Putting "exactly 2" in an ordinary API business test that only cares about the receipt can be overly brittle: an architecture swap to a retry decorator or circuit breaker could keep the public contract intact. Choose assertions by layer.

### 12.2. Three Consecutive 503s: Typed Failure and No Fourth Attempt

~~~java
@Test
void repeated503StopsAfterThreeTotalAttempts() {
    for (int i = 0; i < 3; i++) {
        server.enqueue(new MockResponse()
            .setResponseCode(503)
            .setHeader("Content-Type", "application/json")
            .setBody("{\"code\":\"UPSTREAM_UNAVAILABLE\"}"));
    }

    QuoteFailure failure = assertThrows(
        QuoteFailure.class, this::call
    );

    assertEquals(
        QuoteFailure.Kind.UPSTREAM_UNAVAILABLE,
        failure.kind()
    );
    assertEquals(
        Integer.valueOf(503),
        failure.upstreamStatus()
    );
    assertEquals(3, server.getRequestCount());
    assertEquals(
        List.of(
            Duration.ofMillis(50),
            Duration.ofMillis(100)
        ),
        recordedDelays
    );
}
~~~

With three attempts there are only **two wait intervals**. A common bug is sleeping once more after the final attempt before failing, adding pointless latency. All retry loops must stop on budget even if the fake server keeps returning 503s.

### 12.3. 502 and 504 per Policy

~~~java
@Test
void gatewayTimeoutThenSuccessCanRecover() {
    server.enqueue(new MockResponse().setResponseCode(504));
    server.enqueue(okJson());

    assertEquals("quote-001", call().quoteId());
    assertEquals(2, server.getRequestCount());
}
~~~

Add a 502 variant in your exercises. If the provider always returns 504 because the route is wrong, retrying will not fix it; metrics should record **attempt reason/status**, and circuit breakers/rate limits must bound request storms.

## 13. S03 and S12 — `Retry-After` Seconds, HTTP-Date, and Budget

### 13.1. 429 Requesting a Two-Second Wait

~~~java
@Test
void rateLimitedRespectsRetryAfterSeconds() {
    server.enqueue(new MockResponse()
        .setResponseCode(429)
        .setHeader("Retry-After", "2")
        .setBody("{\"code\":\"RATE_LIMITED\"}"));
    server.enqueue(okJson());

    ShippingQuote result = call();

    assertEquals("quote-001", result.quoteId());
    assertEquals(2, server.getRequestCount());
    assertEquals(
        List.of(Duration.ofSeconds(2)),
        recordedDelays
    );
}
~~~

The recording sleeper **does not actually sleep two seconds**, keeping the test fast and deterministic. It proves the adapter **decided to wait two seconds**, not actual CI thread scheduling—which belongs in a separate real-clock integration test if SLAs mandate timing measurements.

### 13.2. HTTP-Date Relying on an Injected `Clock`

~~~java
@Test
void rateLimitedParsesRetryAfterHttpDate() {
    server.enqueue(new MockResponse()
        .setResponseCode(429)
        .setHeader(
            "Retry-After",
            "Sat, 12 Dec 2026 00:00:03 GMT"
        ));
    server.enqueue(okJson());

    assertEquals("quote-001", call().quoteId());
    assertEquals(
        List.of(Duration.ofSeconds(3)),
        recordedDelays
    );
    assertEquals(2, server.getRequestCount());
}
~~~

`Clock.fixed` in the fixture is pinned to **2026-12-12T00:00:00Z**, yielding an exact 3-second wait. Never rely on the runner's system wall clock; dates and times in tests are synthetic inputs to verify parsing.

### 13.3. Provider Requests Longer Than Total Budget

~~~java
@Test
void longRetryAfterStopsWithoutPrematureRetry() {
    server.enqueue(new MockResponse()
        .setResponseCode(429)
        .setHeader("Retry-After", "120"));

    QuoteFailure failure = assertThrows(
        QuoteFailure.class, this::call
    );

    assertEquals(
        QuoteFailure.Kind.UPSTREAM_UNAVAILABLE,
        failure.kind()
    );
    assertEquals(
        Integer.valueOf(429),
        failure.upstreamStatus()
    );
    assertEquals(1, server.getRequestCount());
    assertTrue(recordedDelays.isEmpty());
}
~~~

A retry policy **must never truncate `Retry-After: 120` down to 500 ms and retry anyway**. Here policy fails fast because the budget is insufficient; the API layer can return 503/429 per contract and pass **`Retry-After` to the caller** if policy allows, while distinguishing upstream throttling from end-user throttling.

### 13.4. Malformed Header

~~~java
@Test
void invalidRetryAfterFallsBackToClientBackoff() {
    server.enqueue(new MockResponse()
        .setResponseCode(503)
        .setHeader("Retry-After", "not-a-date"));
    server.enqueue(okJson());

    assertEquals("quote-001", call().quoteId());
    assertEquals(
        List.of(Duration.ofMillis(50)),
        recordedDelays
    );
}
~~~

This reflects the example's **lenient parsing** choice. Some providers/protocols mandate strict parsing; in that case write tests asserting `INVALID_HEADER`. Never treat a malformed string as `delay=0` and trigger a hot retry loop without fallback backoff.

## 14. S05–S08 — Non-Retryable Errors: 400, 401, 403, 404, 422, 500

### 14.1. Parameterized Test for HTTP Error Categories

Add imports to `QuoteHttpAdapterIT`:

~~~java
import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
~~~

Add methods to the same test class:

~~~java
static Stream<Arguments> nonRetryableStatuses() {
    return Stream.of(
        Arguments.of(400, QuoteFailure.Kind.INVALID_REQUEST),
        Arguments.of(401, QuoteFailure.Kind.AUTHENTICATION),
        Arguments.of(403, QuoteFailure.Kind.AUTHORIZATION),
        Arguments.of(404, QuoteFailure.Kind.NOT_FOUND),
        Arguments.of(409, QuoteFailure.Kind.INVALID_REQUEST),
        Arguments.of(422, QuoteFailure.Kind.INVALID_REQUEST),
        Arguments.of(500, QuoteFailure.Kind.UPSTREAM_UNAVAILABLE)
    );
}

@ParameterizedTest(name = "HTTP {0} must not retry")
@MethodSource("nonRetryableStatuses")
void nonRetryableErrorMapsToTypedFailure(
        int status, QuoteFailure.Kind expectedKind) {
    server.enqueue(new MockResponse()
        .setResponseCode(status)
        .setHeader("Content-Type", "application/json")
        .setBody("{\"code\":\"UPSTREAM_REJECTED\"}"));

    QuoteFailure failure = assertThrows(
        QuoteFailure.class, this::call
    );

    assertEquals(expectedKind, failure.kind());
    assertEquals(
        Integer.valueOf(status),
        failure.upstreamStatus()
    );
    assertEquals(1, server.getRequestCount());
    assertTrue(recordedDelays.isEmpty());
}
~~~

**Note:** 500 is excluded from this example's retryable set. If a provider documents 500 as transient and safe to retry, update policy deliberately and update the test. Never retry 500 just because the code starts with 5.

### 14.2. Provider 401 Is Not End-User 401

If a service-to-service API key expires, upstream returns 401. The adapter must classify it as a **dependency authentication failure**. Your application controller should return **503 or 502 per public error contract** and fire a rotation/config alert—not blindly return 401 and force the end-user to log out.

Never print raw `Authorization` headers in failure messages or JUnit XML. When testing auth failures, use a sentinel test credential and assert status/kind/count without printing secrets.

### 14.3. 404 Could Be Business Not-Found or Wrong Route Config

If GET quote/SKU legitimately returns 404, the adapter maps `NOT_FOUND`. Yet if **every SKU** returns 404 after an API version change, the base URL/path is likely wrong. Tests should:

- Verify the request path recorded by MockWebServer.
- Cross-check endpoint version against the provider contract.
- Distinguish a 404 business JSON response from a gateway-generated HTML 404 if the provider contract dictates.
- Never retry 404 indefinitely.

### 14.4. Asserting Error Body and Error Code

In the current adapter test, errors are mapped **by status** without parsing the provider error code. To distinguish subtypes of 409 or 422, a real application may need to parse a schema-validated JSON error envelope. Never collapse all 409s into one business exception if the provider returns distinct subcodes. Add tests for **Content-Type, missing code, oversized error body, malformed error JSON**, and safe fallbacks.

### 14.5. Why Not Assert Exact Exception Messages?

Messages can evolve with logging policy or wording while behavior stays intact. For application contracts, prefer:

~~~text
failure.kind = NOT_FOUND
failure.upstreamStatus = 404
requestId = same correlation ID
attempts = 1
~~~

Avoid asserting full stack traces or JDK/Spring exception message strings; they change across library versions.

## 15. S09 — Content Errors, Not Status Errors

### 15.1. 200 with JSON Missing Amount

~~~java
@Test
void missingAmountIsProtocolFailure() {
    server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setBody(
            "{\"quoteId\":\"q-1\",\"currency\":\"USD\"}"
        ));

    QuoteFailure failure = assertThrows(
        QuoteFailure.class, this::call
    );
    assertEquals(
        QuoteFailure.Kind.PROTOCOL,
        failure.kind()
    );
    assertEquals(1, server.getRequestCount());
    assertTrue(recordedDelays.isEmpty());
}
~~~

Because the wire DTO uses nullable `Long`, a missing `shippingMinorUnits` **does not** default to 0. Using primitive `long` in a wire DTO allows some deserializers to fill in 0, turning a truncated response into a fake free quote.

### 15.2. 200 with Negative Amount or Disallowed Currency

~~~java
@Test
void negativeAmountMustNeverBecomeSuccess() {
    server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setBody(
            """
            {
              "quoteId":"q-bad",
              "shippingMinorUnits":-5,
              "currency":"USD"
            }
            """
        ));

    QuoteFailure failure = assertThrows(
        QuoteFailure.class, this::call
    );
    assertEquals(
        QuoteFailure.Kind.PROTOCOL,
        failure.kind()
    );
}
~~~

Add a `currency=EUR` test when the contract only accepts USD. Never stop at "DTO parsed": syntactically valid data can be **semantically illegal**, dangerous if an adapter turns negative shipping into an unauthorized discount.

### 15.3. Malformed JSON

~~~java
@Test
void malformedJsonIsProtocolFailureWithoutRetry() {
    server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setBody("{broken-json"));

    QuoteFailure failure = assertThrows(
        QuoteFailure.class, this::call
    );

    assertEquals(
        QuoteFailure.Kind.PROTOCOL,
        failure.kind()
    );
    assertEquals(1, server.getRequestCount());
}
~~~

JSON parse failures should normally not auto-retry: if a provider deploys a broken contract where every response is malformed, retrying just amplifies load. If a provider proves decode failures stem transiently from truncated streams, classify stream truncation as transport separately rather than blanket-retrying every Jackson exception.

### 15.4. 204 and Unexpected 3xx

~~~java
@Test
void noContentDoesNotSilentlyReturnZeroQuote() {
    server.enqueue(
        new MockResponse().setResponseCode(204)
    );

    QuoteFailure failure = assertThrows(
        QuoteFailure.class, this::call
    );
    assertEquals(
        QuoteFailure.Kind.PROTOCOL,
        failure.kind()
    );
}
~~~

Per the example contract, success must be **200 with a complete JSON quote**, not just any 2xx. HTTP 302 redirects to another host must also be controlled: the sample client disables automatic redirects, and the adapter treats non-200 statuses as protocol mismatches. This prevents accidentally leaking `Authorization` headers to unapproved hosts.

### 15.5. Wrong Content-Type and Oversized Responses

If the server returns 200 with **text/html** and an error page body, the adapter must never parse it as a valid quote. In practice, misconfigured proxies/CDNs frequently return 200 HTML error pages.

Test:

~~~java
@Test
void html200IsNotAValidQuote() {
    server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "text/html")
        .setBody("<html>maintenance</html>"));

    QuoteFailure failure = assertThrows(
        QuoteFailure.class, this::call
    );
    assertEquals(
        QuoteFailure.Kind.PROTOCOL,
        failure.kind()
    );
}
~~~

HTTP clients may throw a decoder exception **before** reaching the Content-Type check, yet the typed outcome must still be `PROTOCOL`. For huge payloads, enforce `max-response-size` at the HTTP codec/filter layer to avoid buffering hundreds of MB into RAM just to read an error code.

## 16. S10–S11 — Simulating Timeouts and Disconnects Without Hanging Tests

### 16.1. Defining the Faults Being Reproduced

Distinguish:

~~~text
Connect timeout:
  No TCP connection completed within configured budget.

Read timeout:
  TCP connection is established, request is sent,
  but response headers/body do not arrive by deadline.

Disconnect before response:
  TCP connection closes; may be ECONNRESET/EOF.

HTTP 504:
  A gateway returned a valid HTTP response status 504.
  It is NOT the same event as client read timeout.
~~~

MockWebServer listening on `localhost` **is not a reliable way to simulate connect timeout** because loopback connections usually succeed immediately. Use a **fault proxy/controlled dialer** or dedicated test seam for connect timeouts; never induce timeouts by dialing arbitrary unowned Internet IPs.

### 16.2. Simulating Read Timeout with a Delayed Response

Add MockWebServer and JUnit imports:

~~~java
import org.junit.jupiter.api.Timeout;
import java.util.concurrent.TimeUnit;
~~~

Place the test in `QuoteHttpAdapterIT`:

~~~java
@Test
@Timeout(value = 6, unit = TimeUnit.SECONDS)
void responseHeadersDelayExceedsReadTimeout() {
    adapter = newAdapter(
        1,
        Duration.ofSeconds(5)
    );

    server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setHeadersDelay(1500, TimeUnit.MILLISECONDS)
        .setBody(VALID_JSON));

    QuoteFailure failure = assertThrows(
        QuoteFailure.class, this::call
    );

    assertEquals(
        QuoteFailure.Kind.TRANSPORT,
        failure.kind()
    );
    assertTrue(
        recordedDelays.isEmpty(),
        "Only one adapter attempt was configured"
    );
}
~~~

The fixture configures a 350 ms response timeout; the server delays headers by 1500 ms, so the client is **expected** to time out before the response arrives. Never assert an exact 350 ms wall time: CI scheduling, JVM warmup, and transport implementations vary. **JUnit `@Timeout(6)`** acts as a safety cap so the test cannot hang.

**Limitation:** the exact `IOException` subtype (`HttpTimeoutException`, `SocketTimeoutException`, or wrapped `ResourceAccessException`) depends on the HTTP request factory and JDK. Assert adapter `Kind.TRANSPORT`, never pin exact stack traces or exception message strings.

### 16.3. Unresponsive Server and Disconnects

MockWebServer provides `SocketPolicy` options such as:

~~~java
import okhttp3.mockwebserver.SocketPolicy;

MockResponse neverReplies = new MockResponse()
    .setSocketPolicy(SocketPolicy.NO_RESPONSE);

MockResponse cutsConnection = new MockResponse()
    .setSocketPolicy(SocketPolicy.DISCONNECT_AT_START);
~~~

Enqueue each policy in its **own test** and assert the adapter terminates within budget with a typed transport failure. Avoid mixing multiple policies into one queue without controlling retries: HTTP clients can retry connection drops transparently at the transport layer.

Example with `NO_RESPONSE` and one attempt:

~~~java
@Test
@Timeout(6)
void noResponseFailsWithinConfiguredClientTimeout() {
    adapter = newAdapter(1, Duration.ofSeconds(5));
    server.enqueue(new MockResponse()
        .setSocketPolicy(SocketPolicy.NO_RESPONSE));

    QuoteFailure failure = assertThrows(
        QuoteFailure.class, this::call
    );
    assertEquals(
        QuoteFailure.Kind.TRANSPORT,
        failure.kind()
    );
}
~~~

If a particular MockWebServer/HTTP client version handles a policy unexpectedly, use **header delay with an explicit timeout** (section 16.2) or a controlled fault proxy; never let tests wait indefinitely.

### 16.4. Be Careful Asserting Attempt Counts on Transport Failures

Some HTTP clients transparently reconnect/retry GET requests **inside their own implementation** after a connection reset; one adapter loop iteration can produce more than one physical TCP request. Therefore:

- For **HTTP 503 responses**, asserting exact adapter retry counts on MockWebServer is stable and appropriate.
- For **connection reset/no response**, assert typed outcomes and bounded behavior first.
- To count attempts made by the **adapter**, add an interceptor/attempt observer or use a unit-test seam controlling client exchanges.
- To prove a request went out at most once at the **transport layer**, explicitly control client retry configuration rather than assuming from `maxAttempts=1`.

### 16.5. Never Equate Timeout with "Operation Did Not Execute"

With a safe `GET quote`, the adapter can retry per policy. But when a remote side effect could have occurred (e.g., `POST` charging a card), a **read timeout after sending** does not mean the provider rolled back. The idempotency mechanisms in later sections become mandatory when moving from GET to mutations.

## 17. Unit Testing Timing Policies: When Is Simulation Right and When Is It Not?

### 17.1. Testing Timing with a Virtual Clock

A recording sleeper verifies backoff progression without making CI sleep for seconds. When checking **maxElapsed** alongside delays, the fake ticker must advance alongside sleep durations:

~~~java
AtomicLong virtualNanos = new AtomicLong(0L);
List<Duration> waits = new ArrayList<>();

RetrySleeper fake = duration -> {
    waits.add(duration);
    virtualNanos.addAndGet(duration.toNanos());
};

MonotonicTicker ticker = virtualNanos::get;
~~~

The sample test in section 10 already uses this technique. After 503 then 503, waits are 50 ms then 100 ms without real `Thread.sleep(50)`. When `Retry-After` exceeds remaining time, the algorithm must **send no further requests**.

### 17.2. Limitations of a Virtual Ticker

A virtual ticker advances only when the fake sleeper is called. It **does not measure actual HTTP request time**. Therefore:

- Use it to verify **policy branching, backoff, and header parsing**.
- Use a **real monotonic ticker** in integration tests verifying latency/deadlines.
- If a hard deadline is needed, implement HTTP call timeout/cancellation; **never** claim a hard budget just because the loop checks elapsed time between attempts.

### 17.3. Testing Budget Exhaustion at the Retry Gate

~~~java
@Test
void retryBudgetCanPreventSecondRequest() {
    adapter = newAdapter(
        3,
        Duration.ofMillis(40)
    );
    server.enqueue(new MockResponse()
        .setResponseCode(503));

    QuoteFailure failure = assertThrows(
        QuoteFailure.class, this::call
    );

    assertEquals(
        QuoteFailure.Kind.UPSTREAM_UNAVAILABLE,
        failure.kind()
    );
    assertEquals(1, server.getRequestCount());
    assertTrue(recordedDelays.isEmpty());
}
~~~

The first retry requires 50 ms, yet the budget is only 40 ms. This tests the **decision not to retry**; it is not a hard timeout on the first request, since the check guards starting the next attempt.

### 17.4. Interrupted Sleepers Must Never Be Swallowed

When a caller cancels a request or CI shuts down, the sleeper may be interrupted. The illustrative adapter executes:

~~~java
try {
    sleeper.pause(delay);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new QuoteFailure(
        QuoteFailure.Kind.INTERRUPTED,
        null,
        "Quote retry interrupted", e
    );
}
~~~

To test this branch, run on a **dedicated executor thread** and assert after the worker returns that the worker's interrupt flag was restored; never interrupt the main JUnit runner thread and leak that flag into subsequent tests.

### 17.5. Retry Decisions Are Not Total Outbound Attempts

JDK `HttpClient` may transparently retry a GET on connection drops (depending on version, HTTP protocol, and policy). If a test needs to confirm **the adapter called RestClient three times**, count at the adapter/interceptor layer. If a test needs to confirm **how many TCP requests the provider received**, measure at MockWebServer while controlling transport retry settings. Those two metrics can differ; do not tweak `maxAttempts` until you understand the difference.

## 18. Spring TestContext: Verifying Real Wiring and Base URL Configuration

### 18.1. Difference Between Direct Adapter Construction and Spring Integration

In section 10, the test constructs RestClient/`QuoteHttpAdapter` directly via constructor—thoroughly testing outbound HTTP, yet **not testing Spring wiring**.

A `@SpringBootTest` additionally verifies that:

- The real `ShippingQuotePort` bean is injected into `ReservationService`.
- `shipping.quote.base-url` actually resolves from test properties and never points to production.
- Active Spring profiles, HTTP request factories, and timeout/retry settings are applied.
- Credentials/test headers are attached from the right configuration.
- Adapter failures map to the proper public API response and transactions do not partially commit.

### 18.2. Starting MockWebServer Before the Spring Context Reads Properties

~~~java
@SpringBootTest
@DirtiesContext(
    classMode = DirtiesContext.ClassMode.AFTER_CLASS
)
class QuoteHttpAdapterSpringIT {

    static final MockWebServer provider = new MockWebServer();

    static {
        try {
            provider.start();
        } catch (java.io.IOException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    @DynamicPropertySource
    static void providerUrl(DynamicPropertyRegistry props) {
        props.add(
            "shipping.quote.base-url",
            () -> provider.url("/").toString()
        );
    }

    @Autowired ShippingQuotePort quotePort;

    @Test
    void springWiresTheRealHttpAdapter() {
        provider.enqueue(new MockResponse()
            .setResponseCode(200)
            .setHeader("Content-Type", "application/json")
            .setBody(
                """
                {"quoteId":"from-spring",
                 "shippingMinorUnits":120,
                 "currency":"USD"}
                """
            ));

        ShippingQuote result = quotePort.quote(
            "tenant-it",
            "SKU-42",
            1,
            "correlation-1"
        );

        assertEquals("from-spring", result.quoteId());
        assertEquals(1, provider.getRequestCount());
    }

    @AfterAll
    static void stopProvider() throws Exception {
        provider.shutdown();
    }
}
~~~

In a real Spring Boot test setup, add the corresponding JUnit/Spring/MockWebServer imports. Because the server is a static process on a **dynamic port**, `@DirtiesContext(AFTER_CLASS)` prevents a cached Spring context from this class from being reused after the server stops. **`@DirtiesContext` does not clean PostgreSQL/Redis/Kafka**, and overusing it slows down suite startup.

### 18.3. Why `@BeforeAll` Is Sometimes Insufficient

Spring TestContext and some JUnit extensions can resolve properties before the test class's `@BeforeAll` method runs, depending on lifecycle hooks. If a dynamic property supplier reads the URL before the server starts, it fails or captures the wrong URL.

Choose a guaranteed lifecycle:

- Start the server in a static initializer / test `ApplicationContextInitializer` and stop it once no context uses it, **or**
- Use a test resource lifecycle extension integrated directly with the Spring context.

Never share the same cached `ApplicationContext` across test classes that each start/stop their own `MockWebServer` while sharing the **same property key/cache key**; that causes "passes alone, fails with connection refused in full suite".

### 18.4. Tests Must Never Call the Production Provider

In CI:

~~~text
shipping.quote.base-url = MockWebServer URL
spring.profiles.active = integration-test
credentials = test-only
external network egress = restricted where possible
~~~

Add a fail-fast base-URL check in the test profile if organizational policy supports it—for example, allowing only localhost/test-container networks/sandbox allowlists. Never fall back to a production URL when a test property is missing.

### 18.5. Multiple Test Classes Needing Corresponding Endpoints

If two `@SpringBootTest` classes share a Spring context cache yet each expects its own provider URL/port, you must:

1. Separate test contexts with distinct configurations via cache keys, or
2. Share one HTTP server lifecycle with the context and use a dispatcher routing by `requestId`, or
3. Create a safely resettable test infrastructure bean between tests.

Do not expect `@DynamicPropertySource` to "hot-update a live DataSource/RestClient" when contexts are reused; properties are normally read once at bean creation time.

## 19. Combining PostgreSQL Testcontainers: HTTP Failures Must Not Commit Partial DB State

### 19.1. Extended Business Scenario

Client calls:

~~~http
POST /v1/reservations
Idempotency-Key: 11111111-1111-4111-8111-111111111111
Content-Type: application/json

{"sku":"SKU-42","quantity":2}
~~~

`ReservationService` must fetch a quote from `ShippingQuotePort` **before** committing a new reservation. When the provider returns 503 after exhausting retries, the assumed API contract is:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{"code":"SHIPPING_QUOTE_UNAVAILABLE"}
~~~

Database:

~~~text
stock initial = 5
stock after = 5
reservation row for requestId = 0
outbox event for requestId = 0 (if outbox exists)
~~~

Asserting HTTP 503 alone is insufficient: buggy code could have decremented stock or INSERTed a reservation before hitting the exception. Read **authoritative PostgreSQL state** after the response.

### 19.2. Avoid Making HTTP Calls Inside a Transaction Holding Stock Locks

**Avoid:**

~~~java
@Transactional
public ReservationReceipt reserve(...) {
    // SELECT FOR UPDATE inventory row
    // GET ShippingQuote through HTTP with retries/timeouts
    // INSERT reservation
}
~~~

HTTP calls can take seconds, holding PostgreSQL locks far too long and timing out competing requests—especially when CI runs suites in parallel.

**Proper separation for this example:**

~~~java
@Service
class ReservationService {
    private final ShippingQuotePort quotes;
    private final ReservationCommitter committer;

    public ReservationReceipt reserve(ReserveCommand command) {
        ShippingQuote quote = quotes.quote(
            command.tenantId(),
            command.sku(),
            command.quantity(),
            command.requestId().toString()
        );
        return committer.commit(command, quote);
    }
}

@Service
class ReservationCommitter {
    @Transactional
    public ReservationReceipt commit(
            ReserveCommand command,
            ShippingQuote quote) {
        // Atomic stock guard + idempotent insert + outbox.
        // All DB writes commit together, or roll back together.
        throw new UnsupportedOperationException(
            "Implement DB transaction in project"
        );
    }
}
~~~

The snippet above is **architectural/Java pseudocode**: the commit body is intentionally unimplemented and requires real transaction/idempotency logic in the project. Splitting the service into two Spring beans ensures `committer.commit` goes through the Spring proxy, preventing self-invocation from bypassing `@Transactional`.

**Tradeoff:** a quote fetched before commit may expire or change price before stock is reserved. If the contract requires quote validity deadlines, store `quoteId`/`expiresAt`, verify inside the DB transaction, or use a reservation saga/revalidation per business design. Do not assume moving HTTP outside the transaction solves all consistency problems by itself.

### 19.3. Schema to Observe Side Effects

~~~sql
CREATE TABLE inventory_stock (
    tenant_id VARCHAR(80) NOT NULL,
    sku VARCHAR(100) NOT NULL,
    available INTEGER NOT NULL CHECK (available >= 0),
    PRIMARY KEY(tenant_id, sku)
);

CREATE TABLE reservations (
    reservation_id UUID PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    request_id UUID NOT NULL,
    sku VARCHAR(100) NOT NULL,
    quantity INTEGER NOT NULL CHECK(quantity > 0),
    quote_id VARCHAR(100) NOT NULL,
    UNIQUE(tenant_id, request_id),
    FOREIGN KEY(tenant_id, sku)
        REFERENCES inventory_stock(tenant_id, sku)
);

CREATE TABLE reservation_outbox (
    event_id UUID PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    request_id UUID NOT NULL,
    event_type VARCHAR(80) NOT NULL,
    UNIQUE(tenant_id, request_id, event_type)
);
~~~

This is an instructional schema. In real projects, use Flyway/Liquibase migrations and evaluate FKs/migration compatibility/transaction semantics thoroughly. Tests must never create separate ad-hoc tables just to bypass failing migrations.

### 19.4. A Concrete Database Transaction Implementation to Understand Assertions

Records used by the command layer:

~~~java
package example.shipping;

import java.util.UUID;

public record ReserveCommand(
    String tenantId,
    UUID requestId,
    String sku,
    int quantity
) {}

public record ReservationReceipt(
    UUID reservationId,
    String quoteId,
    String sku,
    int quantity
) {}
~~~

Business exceptions:

~~~java
package example.shipping;

public class StockUnavailableException
        extends RuntimeException {
    public StockUnavailableException() {
        super("Not enough stock");
    }
}

public class IdempotencyConflictException
        extends RuntimeException {
    public IdempotencyConflictException() {
        super("RequestId was used with different payload");
    }
}
~~~

Two public classes in a snippet must reside in **two separate Java files**. Replace the stub committer in section 19.2 with the following (real apps must add validation/security):

~~~java
package example.shipping;

import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ReservationCommitter {
    private final JdbcTemplate jdbc;

    public ReservationCommitter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public ReservationReceipt commit(
            ReserveCommand command,
            ShippingQuote quote) {

        UUID newId = UUID.randomUUID();

        int inserted = jdbc.update(
            """
            INSERT INTO reservations(
                reservation_id, tenant_id,
                request_id, sku, quantity, quote_id
            ) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT (tenant_id, request_id) DO NOTHING
            """,
            newId,
            command.tenantId(),
            command.requestId(),
            command.sku(),
            command.quantity(),
            quote.quoteId()
        );

        if (inserted == 0) {
            ReservationReceipt existing =
                jdbc.queryForObject(
                    """
                    SELECT reservation_id, quote_id,
                           sku, quantity
                    FROM reservations
                    WHERE tenant_id = ? AND request_id = ?
                    """,
                    (rs, row) -> new ReservationReceipt(
                        rs.getObject(
                            "reservation_id", UUID.class
                        ),
                        rs.getString("quote_id"),
                        rs.getString("sku"),
                        rs.getInt("quantity")
                    ),
                    command.tenantId(),
                    command.requestId()
                );
            if (!existing.sku().equals(command.sku())
                    || existing.quantity() != command.quantity()) {
                throw new IdempotencyConflictException();
            }
            return existing;
        }

        int changed = jdbc.update(
            """
            UPDATE inventory_stock
            SET available = available - ?
            WHERE tenant_id = ?
              AND sku = ?
              AND available >= ?
            """,
            command.quantity(),
            command.tenantId(),
            command.sku(),
            command.quantity()
        );

        if (changed != 1) {
            throw new StockUnavailableException();
        }

        jdbc.update(
            """
            INSERT INTO reservation_outbox(
                event_id, tenant_id, request_id, event_type
            ) VALUES (?, ?, ?, ?)
            """,
            UUID.randomUUID(),
            command.tenantId(),
            command.requestId(),
            "ReservationCreated"
        );

        return new ReservationReceipt(
            newId,
            quote.quoteId(),
            command.sku(),
            command.quantity()
        );
    }
}
~~~

**Why is INSERT followed by guarded UPDATE safe inside this transaction?** If available stock is insufficient, the runtime exception causes the Spring transaction to roll back **including the reservation INSERT**. If the same tenant/requestId arrives concurrently, the PostgreSQL UNIQUE constraint guarantees at most one new row; the losing transaction waits for the first to finish and then reads the committed receipt. For differing payloads, it raises an idempotency conflict instead of executing a new operation.

**Architectural limitation:** the example only compares SKU and quantity for payload equality; real requests may include price, shipping address, currency, coupons, or revisions. Persist a **canonical payload fingerprint** or full immutable business fields to protect idempotency properly; never treat matching SKU/quantity alone as identical commands.

**Retry limitation:** the quote HTTP call runs before checking for an existing receipt. When a client replays an already-committed reservation, the service calls the quote provider again; if the provider is down, the replay fails to return the receipt even though the operation already committed. Production applications should optimize with a **status lookup by idempotency key before outbound calls**, while keeping the database unique key to handle races. The replay/unknown-outcome tests in section 21 cover this concern.

### 19.5. Why Are Testcontainers and Real PostgreSQL Necessary?

Checks such as:

~~~text
ON CONFLICT (tenant_id, request_id) DO NOTHING
atomic guarded UPDATE available >= quantity
database UNIQUE (tenant_id,request_id)
transaction rollback on StockUnavailableException
commit outbox with reservation
~~~

rely on specific PostgreSQL/transaction-isolation semantics. H2 or Mockito cannot substitute for this evidence when the module teaches real integration testing.

### 19.6. Do Not Hold a DB Transaction Across HTTP Retries

Verify with a controlled trace:

~~~text
T0  REST API received
T1  ShippingQuotePort.quote starts HTTP attempt 1
T2  503 response, backoff
T3  HTTP attempt 2 succeeds
T4  ReservationCommitter.commit transaction BEGIN
T5  Atomic UPDATE + INSERT + outbox
T6  COMMIT
T7  API returns receipt
~~~

In this design, the DB transaction **starts only after quoting succeeds**. If quoting fails at T2/T3, the writes at T5 never occur. You can also test this with connection/transaction instrumentation, though the primary acceptance test still asserts **authoritative DB state**.

## 20. Full Integration Test: Spring MVC + MockWebServer + PostgreSQLContainer

### 20.1. Class-Level Integration Fixture, Method-Level Data Isolation

Assume the application implements the API/controller with example mappings:

- `POST /v1/reservations` accepts `Idempotency-Key` and JSON body.
- Tenant is extracted from the **authenticated identity** in production; the example test profile uses a test principal/tenant.
- `QuoteFailure.UPSTREAM_UNAVAILABLE` is mapped by the API advice to **HTTP 503 + `SHIPPING_QUOTE_UNAVAILABLE`**.
- PostgreSQL migrations create the three tables from section 19.3.
- The `ShippingQuotePort` Spring bean is the real `QuoteHttpAdapter`.

Test:

~~~java
package example.shipping;

import java.util.UUID;
import java.util.concurrent.TimeUnit;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.http.MediaType;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
@DirtiesContext(
    classMode = DirtiesContext.ClassMode.AFTER_CLASS
)
class ReservationWithQuoteIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("integration_db")
            .withUsername("integration_user")
            .withPassword("test-only");

    static final MockWebServer quoteServer = new MockWebServer();

    static {
        try {
            quoteServer.start();
        } catch (java.io.IOException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            postgres::getUsername
        );
        registry.add(
            "spring.datasource.password",
            postgres::getPassword
        );
        registry.add(
            "shipping.quote.base-url",
            () -> quoteServer.url("/").toString()
        );
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    String tenant;
    String sku;

    @BeforeEach
    void seedOwnStock() {
        tenant = "tenant-it-" + UUID.randomUUID();
        sku = "SKU-" + UUID.randomUUID();

        jdbc.update(
            """
            INSERT INTO inventory_stock(
                tenant_id, sku, available
            ) VALUES (?, ?, 5)
            """,
            tenant, sku
        );
    }

    @AfterEach
    void cleanupOwnRows() {
        if (tenant == null) return;
        jdbc.update(
            "DELETE FROM reservation_outbox WHERE tenant_id = ?",
            tenant
        );
        jdbc.update(
            "DELETE FROM reservations WHERE tenant_id = ?",
            tenant
        );
        jdbc.update(
            "DELETE FROM inventory_stock WHERE tenant_id = ?",
            tenant
        );
    }

    @AfterAll
    static void closeQuoteServer() throws Exception {
        quoteServer.shutdown();
    }

    private MvcResult reserve(
            UUID requestId, int quantity) throws Exception {
        return mvc.perform(
            post("/v1/reservations")
                .header(
                    "Idempotency-Key",
                    requestId.toString()
                )
                .header("X-Test-Tenant", tenant)
                .contentType(MediaType.APPLICATION_JSON)
                .content(
                    "{\"sku\":\"" + sku
                        + "\",\"quantity\":" + quantity + "}"
                )
        ).andReturn();
    }

    int stock() {
        return jdbc.queryForObject(
            """
            SELECT available FROM inventory_stock
            WHERE tenant_id = ? AND sku = ?
            """,
            Integer.class, tenant, sku
        );
    }

    int reservationsFor(UUID requestId) {
        return jdbc.queryForObject(
            """
            SELECT count(*) FROM reservations
            WHERE tenant_id = ? AND request_id = ?
            """,
            Integer.class, tenant, requestId
        );
    }

    int outboxFor(UUID requestId) {
        return jdbc.queryForObject(
            """
            SELECT count(*) FROM reservation_outbox
            WHERE tenant_id = ? AND request_id = ?
            """,
            Integer.class, tenant, requestId
        );
    }

    @Test
    void quote503DoesNotCommitReservationOrOutbox()
            throws Exception {
        for (int i = 0; i < 3; i++) {
            quoteServer.enqueue(new MockResponse()
                .setResponseCode(503));
        }

        UUID requestId = UUID.randomUUID();
        MvcResult response = reserve(requestId, 2);

        assertEquals(
            503, response.getResponse().getStatus()
        );
        assertTrue(
            response.getResponse().getContentAsString()
                .contains("SHIPPING_QUOTE_UNAVAILABLE")
        );
        assertAll(
            "No partial writes after quote failure",
            () -> assertEquals(5, stock()),
            () -> assertEquals(0, reservationsFor(requestId)),
            () -> assertEquals(0, outboxFor(requestId))
        );
    }
}
~~~

**Running with Spring Boot Security enabled:** a secured endpoint requires a properly configured test principal/authentication rather than merely `X-Test-Tenant`. The `X-Test-Tenant` header here is a **test-only fixture mechanism**; production **must never trust** an arbitrary client-supplied tenant header unless bound to an authenticated principal. If CSRF/security filters are enabled, tests must supply valid tokens or security test principals—never disable all security just to test an HTTP adapter.

**Relation to other source code:** this sample runs only once the API mapper, `ReservationService`, `ReservationCommitter`, and migrations are properly implemented. It illustrates wiring Testcontainers with MockWebServer rather than a complete buildable project; no actual Gradle/test execution was performed while authoring this document.

### 20.2. Fixture Cleanup Must Never Delete Another Test's Data

Here each test creates its own tenant/SKU. `DELETE` statements filter strictly by the test's tenant and run after synchronous requests finish. If the architecture has a Kafka consumer or async worker **that could still be writing**, wait for a **terminal checkpoint** before teardown; never assume a MockMvc response means all background workers have stopped.

Avoid:

~~~sql
TRUNCATE reservations CASCADE;
~~~

on a shared database/container when test classes can run in parallel.

### 20.3. Extension: 503 Then 200 Commits Exactly Once

~~~java
@Test
void transient503ThenQuoteSuccessCommitsOneReservation()
        throws Exception {
    quoteServer.enqueue(new MockResponse()
        .setResponseCode(503));
    quoteServer.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setBody(
            """
            {
              "quoteId":"q-after-retry",
              "shippingMinorUnits":2500,
              "currency":"USD"
            }
            """
        ));

    UUID requestId = UUID.randomUUID();
    MvcResult response = reserve(requestId, 2);

    assertEquals(201, response.getResponse().getStatus());
    assertEquals(1, reservationsFor(requestId));
    assertEquals(1, outboxFor(requestId));
    assertEquals(3, stock());

    String quoteId = jdbc.queryForObject(
        """
        SELECT quote_id FROM reservations
        WHERE tenant_id = ? AND request_id = ?
        """,
        String.class, tenant, requestId
    );
    assertEquals("q-after-retry", quoteId);
}
~~~

Add this test **to the same class** rather than creating a new class with matching `@DynamicPropertySource` config and a different server without managing context caching. If tests in this class run under JUnit parallel mode, queued responses can interleave across methods; use a **per-test server** or a dispatcher routing by `requestId` when parallelizing.

### 20.4. Why Not Put `@Transactional` on the Test Method?

Holding an open test-managed transaction on the JUnit thread can hide fixtures from real HTTP server threads. Even with MockMvc sharing the JVM/test thread, some steps inadvertently join the test transaction, making commit/rollback conclusions unrepresentative of production.

Integration tests here **omit `@Transactional` on the method**; JDBC seeding commits before the request, and readback runs after the service transaction completes. When moving to `RANDOM_PORT` or adding messaging, this becomes even more critical.

### 20.5. Public API Error Mapping Must Not Leak Provider Details

Example mapper:

~~~java
@RestControllerAdvice
class QuoteErrorAdvice {
    record PublicError(String code) {}

    @ExceptionHandler(QuoteFailure.class)
    ResponseEntity<PublicError> quoteFailure(QuoteFailure e) {
        return switch (e.kind()) {
            case NOT_FOUND -> ResponseEntity
                .status(422)
                .body(new PublicError("QUOTE_NOT_AVAILABLE"));
            case INVALID_REQUEST -> ResponseEntity
                .badRequest()
                .body(new PublicError("INVALID_QUOTE_REQUEST"));
            default -> ResponseEntity
                .status(503)
                .body(new PublicError(
                    "SHIPPING_QUOTE_UNAVAILABLE"
                ));
        };
    }
}
~~~

This is an **illustrative public API error contract**; exact 422/400/503 mappings must follow project policy. The key rule: never forward raw provider error bodies, `Authorization` headers, or full upstream stack traces to clients. A 401 caused by **provider credentials** should not automatically become a 401 logging the end-user out.

### 20.6. Security Tests Must Not Be Disabled Just Because of Stubs

A real API web layer may require JWTs, tenant claims, and authorization. A complete test can send a test principal via Spring Security Test with appropriate `tenantId` claims and scopes, while verifying another tenant is blocked. MockWebServer only **replaces the outbound HTTP provider**; it never removes the need to test API access control and database isolation.

## 21. S15 — Timeout After POST Commit: Idempotency and Unknown Outcomes

### 21.1. A Fundamentally Different Problem from GET Quote

A POST charging money:

~~~mermaid
sequenceDiagram
    participant C as Payment Adapter
    participant N as Proxy/Network
    participant P as Payment Provider
    C->>N: POST /charges key=K amount=2500
    N->>P: Forward request
    P->>P: COMMIT charge K
    P--xN: Response dropped
    N--xC: Read timeout / connection reset
    Note over C: Client sees error, provider may have charged
    C->>P: GET /charges/by-idempotency-key/K
    P-->>C: Existing charge receipt
~~~

Client timeout does not prove server rollback. If the adapter generates a **new key K2** and retries the POST, it can cause a **double charge**, even if the retry loop caps attempts.

### 21.2. Minimum Contract for Retryable Mutations

~~~text
request identity:
  tenantId
  idempotencyKey K
  canonical payload fingerprint

first POST:
  K + amount=2500 + currency=USD
  provider may commit, response may be lost

retry / status lookup:
  K must not change
  payload must not change
  provider returns same charge ID if K already committed

same K + different payload:
  conflict, never silently execute as new charge
~~~

Automatically retry a POST only when the provider **guarantees key-based idempotency** or the system has a robust reconciliation protocol. Retrying a POST up to three times does not automatically equal one charge.

### 21.3. Simulating a Provider Journal Rather Than Just Counting HTTP Requests

MockWebServer with a `Dispatcher` can maintain a **test-owned in-memory journal** keyed by idempotency key:

~~~java
Map<String, String> chargedByKey =
    new ConcurrentHashMap<>();
AtomicInteger uniqueCharges = new AtomicInteger();
AtomicBoolean dropFirstResponse = new AtomicBoolean(true);

server.setDispatcher(new Dispatcher() {
    @Override
    public MockResponse dispatch(RecordedRequest request) {
        String key = request.getHeader("Idempotency-Key");
        if (key == null || key.isBlank()) {
            return new MockResponse().setResponseCode(400);
        }
        String chargeId = chargedByKey.computeIfAbsent(
            key,
            ignored -> {
                uniqueCharges.incrementAndGet();
                return "charge-" + key;
            }
        );
        if (dropFirstResponse.compareAndSet(true, false)) {
            return new MockResponse().setSocketPolicy(
                SocketPolicy.DISCONNECT_AFTER_REQUEST
            );
        }
        return new MockResponse()
            .setResponseCode(200)
            .setHeader("Content-Type", "application/json")
            .setBody(
                "{\"chargeId\":\"" + chargeId + "\"}"
            );
    }
});
~~~

Requires imports for `ConcurrentHashMap`, `AtomicBoolean`, `AtomicInteger`, and MockWebServer `Dispatcher`/`SocketPolicy`. This is a **fault-provider fixture**; `PaymentAdapter` is not included in the snippet—learners implement `PaymentPort` and test against the contract. An advanced version should also store a **canonical payload fingerprint** per key and return a conflict if a key is reused with a different payload. Never share static journals across parallel tests.

### 21.4. Proper Assertions After Timeout

~~~text
Given:
  provider journal empty
  same idempotencyKey K across all attempts

When:
  first response is dropped after provider commits
  client reconciles or retries with same key K

Then:
  uniqueCharges == 1
  returned chargeId matches journal[K]
  amount and currency match original request
  no second charge for same key
  no unknown outcome remains after reconciliation
~~~

Testing only **`uniqueCharges == 1`** could still PASS if the second request carried the wrong amount. Assert payload equality and owner/tenant identity as well. Conversely, asserting **`exact provider request count == 1`** can legitimately FAIL when a network timeout forces the client to resend the same key; unique business effect is the true invariant.

### 21.5. When the Provider Lacks Idempotency/Status Lookup

In that case, a Java retry loop cannot guarantee a retried POST after timeout will not double-execute. Options:

- Stop automatic retries and return **INCONCLUSIVE/UNKNOWN** with a correlation ID.
- Enqueue the operation into a reconciliation queue using a provider transaction reference if available.
- Use outbox/sagas to coordinate and block the application from creating a fresh operation until the previous outcome is resolved.
- Run a confirmation/cancellation protocol if business rules permit.

**Never** report payment failed purely because the client timed out; the payment may already have succeeded at the provider.

### 21.6. Why Must Timeout-After-Commit Have Its Own Test?

GET quote retries live inside the HTTP adapter. POST payment/reservation mutations must also verify distributed semantics: idempotency, duplicate requests, status reconciliation, and compensation. This is a direct lesson in **cross-process integration testing**, well beyond unit tests mocking method return values.

## 22. Reactive HTTP Adapters: WebClient, Reactor, and Timeouts/Retries

### 22.1. When a Project Uses WebFlux

A WebClient skeleton:

~~~java
Mono<ShippingQuote> quoteReactive(
        String sku, int quantity) {
    return webClient.get()
        .uri(builder -> builder
            .path("/v1/quotes")
            .queryParam("sku", "{sku}")
            .queryParam("quantity", "{quantity}")
            .build(Map.of(
                "sku", sku,
                "quantity", quantity
            )))
        .retrieve()
        .onStatus(
            status -> status.value() == 404,
            response -> Mono.error(
                new QuoteFailure(
                    QuoteFailure.Kind.NOT_FOUND,
                    404,
                    "Quote not found", null
                )
            )
        )
        .bodyToMono(QuoteWireResponse.class)
        .map(this::validate)
        .timeout(Duration.ofMillis(700))
        .retryWhen(
            reactor.util.retry.Retry
                .backoff(2, Duration.ofMillis(50))
                .maxBackoff(Duration.ofMillis(500))
                .filter(this::isRetryableFailure)
        );
}
~~~

**The snippet above is only a design skeleton**, not a complete reactive adapter: you must add `onStatus` mappings for 429/502/503/504, timeout exception classification, `Retry-After`, version-compatible `isRetryableFailure`, content-type/status validation, and retry exhaustion mapping. Do not use it verbatim without those pieces.

**Count attempts accurately:** Reactor `Retry.backoff(2, ...)` means **up to two retries after the initial call**, differing from `maxAttempts=3` in the imperative example. Know the exact API semantics of your framework.

### 22.2. Placement of Timeout Relative to Retry Matters

~~~text
request.timeout(700 ms).retryWhen(...)
    → each attempt gets its own timeout

request.retryWhen(...).timeout(5 s)
    → timeout spans the entire sequence per cancellation semantics
~~~

Many services need both a **per-attempt timeout** and an **overall deadline**. Placing timeout before retry allows the overall sequence to exceed 700 ms; placing timeout only after retry allows a single stalled request to consume nearly the entire deadline.

Never call **`.block()`** or **`Thread.sleep`** on a WebFlux event loop to invoke a blocking HTTP client; blocking I/O causes starvation that manifests as failures only under high CI load. When integrating blocking clients, offload onto a bounded scheduler or switch to a genuinely reactive adapter.

### 22.3. Deterministic Testing of Reactive Retry/Backoff

Combine:

- **MockWebServer** to inspect TCP requests/headers/statuses.
- **StepVerifier** to assert `Mono` success/error/completion.
- **`VirtualTimeScheduler`/`StepVerifier.withVirtualTime`** to verify Reactor-scheduled backoff/delays, provided publishers/schedulers are created in the proper lifecycle.
- **`@Timeout`** or bounded `StepVerifier.verify` so CI never hangs.

Never treat `StepVerifier` virtual time as proof of real socket read timeouts; TCP/JDK/Netty timeouts still depend on real I/O and schedulers. Separate **policy time** from **network faults** just as in the RestClient example.

### 22.4. Misplaced Retry Can Repeat an Entire Transaction

Semantically broken:

~~~text
Mono:
  chargeProvider()
    .then(insertReservation())
    .retryWhen(...)
~~~

If you retry the whole pipeline after `insertReservation()` committed or after `chargeProvider()` succeeded with a lost response, effects duplicate. Place retries at the **safe operation boundary** or pair with idempotency/reconciliation to handle unknown outcomes; never assume an entire reactive flow is idempotent.

### 22.5. WebTestClient and MockWebServer Test Opposite Directions

| Tool | Which Direction? |
|---|---|
| WebTestClient | Inbound WebFlux API/controller |
| MockMvc | Inbound Spring MVC |
| MockWebServer/WireMock | Outbound HTTP adapter |
| PostgreSQL Testcontainers | Transaction/SQL persistence |
| StepVerifier | Reactive Publisher behavior |

A `WebTestClient` test that mocks `ShippingQuotePort` **has not tested outbound HTTP**, while a `MockWebServer` test invoking `QuoteHttpAdapter` directly **has not tested inbound security/HTTP routing**. Combine them deliberately according to risk.

## 23. WireMock: An Alternative for HTTP Stubs and Fault Injection

### 23.1. When to Choose WireMock?

MockWebServer excels at **response sequences**, inspecting `RecordedRequest`, and simple network faults. WireMock shines when you need:

- Multiple endpoints/routes and scenario state transitions.
- Matching queries/headers/bodies by predicates rather than raw request ordering.
- Serve event logging and verification by request patterns.
- Delays, statuses, faults, and provider contracts expressed in a richer DSL.

There is no need to use both libraries in the same test when one server suffices. Each server still needs dynamic port management and isolated cleanup.

### 23.2. WireMock Server on a Dynamic Port

~~~java
WireMockServer provider = new WireMockServer(
    wireMockConfig().dynamicPort()
);
provider.start();

try {
    provider.stubFor(
        get(urlPathEqualTo("/v1/quotes"))
            .withQueryParam(
                "sku", equalTo("SKU-42")
            )
            .withQueryParam(
                "quantity", equalTo("2")
            )
            .willReturn(
                aResponse()
                    .withStatus(503)
                    .withHeader(
                        "Retry-After", "1"
                    )
            )
    );

    String providerBaseUrl = provider.baseUrl();
    // Build the real HTTP client with this test URL.
    // Call the adapter and verify typed failure/retry policy.
} finally {
    provider.stop();
}
~~~

This DSL requires matching WireMock imports/versions (e.g., `WireMockServer`, WireMock static matchers, `WireMockConfiguration.wireMockConfig`); versions 2 and 3 differ in APIs and dependencies. A stub always returning 503 tests **retry exhaustion** only; to return 200 afterward, use WireMock scenarios or stateful matching.

### 23.3. Controlled Fault Injection via Stubs

WireMock can simulate:

~~~text
HTTP status faults: 429, 500, 502, 503, 504
Fixed delay / random delay
Bad response framing / reset
Malformed JSON body
Response header mismatch
~~~

When testing network behavior, know how the fault manifests on the client: **an HTTP response with a status** vs **a transport failure without a status**. Never use the same exception assertion for both while ignoring boundary semantics.

### 23.4. Reset Mappings and Request Journals at the Right Time

Test A registers a 503 stub; test B registers 200. If they share a server without resetting stubs/serve events, B may hit A's stale rule. Solutions:

- Per-test server, or
- Reset **only the test-owned server** in `@BeforeEach`/`@AfterEach` when no other test runs concurrently against it, or
- Route by test-specific correlation/tenant/request path for isolation.

A test passing alone yet failing in the full suite due to unreset stub state is **fixture contamination**, not a RestClient bug.

## 24. Concurrency, Rate Limits, and Retry Storms

### 24.1. When Many Requests Hit 429 Simultaneously

~~~text
N=100 API requests
Provider returns 429 Retry-After: 2
All clients wait exactly 2s
All clients retry at T+2s
Provider overloaded again
~~~

Honoring `Retry-After` alone can still create a **thundering herd**. Policy may add positive jitter **after the earliest time the provider permits**, never negative jitter that retries early. When the remaining deadline cannot fit delay + jitter, fail fast with a typed error.

### 24.2. Distinguishing `maxAttempts` from Retry Concurrency Budgets

An adapter with `maxAttempts=3` and 100 concurrent requests can emit 300 provider requests. Bulkheads/circuit breakers cap concurrent I/O, and policy must specify:

- When the bulkhead is full, what **client-side rejection** type is returned?
- Should that rejection be retried? (Usually no, to avoid self-inflicted storms.)
- Does an open circuit breaker call the provider? (No.)
- How many probes does half-open permit?
- Is the retry count tracked per `operationId` or per TCP connection?

Separate policy unit tests and 429/503 stub tests from 100-thread stress tests on small CI runners.

### 24.3. Controlled Concurrency Tests Never Assert Which Thread Wins

Example with 20 concurrent quote callers:

~~~text
20 distinct request IDs / correlation IDs
MockWebServer Dispatcher returns:
  10 immediate HTTP 200
  10 HTTP 429 with Retry-After

Expected:
  Every result belongs to matching correlation ID
  No missing Future outcome
  No unbounded retries
  All workers terminate within global deadline
  Provider request count respects declared budget bounds
~~~

Never assert only total request count while ignoring timed-out tasks. Use an `ExecutorService`, `CountDownLatch` start barrier, `Future.get` with deadlines, exception classification, and `shutdown`/`awaitTermination` before cleanup. If a `Future` is cancelled, **never** infer the remote HTTP operation definitely did not execute.

### 24.4. Internal HTTP Client Connection Pooling Considerations

Learners often see serial tests PASS while parallel CI fails due to:

- Connection pool/bulkhead exhaustion.
- Stale DNS or inappropriate TTLs.
- Low per-host maximum connections.
- JVM thread starvation.
- Stub response queues getting mixed across tests.
- Timeouts too tight under CPU throttling.

Do not fix by loosening every timeout; measure active connections, pending requests, latencies, server request IDs, and client retries. To test resource saturation explicitly, use a dedicated suite with defined quotas/thresholds.

## 25. Logs, Metrics, and Tracing: Observing Retries Without Leaking Secrets

### 25.1. Operation Event Timeline

Example quote request:

~~~text
09:00:00.000  quote.request.start
  provider=shipping  correlationId=C  sku=test-S

09:00:00.105  quote.attempt.failed
  attempt=1  category=HTTP_STATUS  code=503

09:00:00.156  quote.retry.scheduled
  attempt_next=2  delay=50ms  reason=HTTP_503

09:00:00.290  quote.attempt.succeeded
  attempt=2  upstream_status=200

09:00:00.291  quote.request.complete
  outcome=SUCCESS  attempts=2  elapsed_ms=291
~~~

This is an **illustrative** timeline, not a latency expectation to assert on every CI run. Logs should answer: did a retry actually occur? was the fault HTTP status or transport? how much budget remained? did the DB transaction commit?

### 25.2. Fields Worth Logging

| Field | Why It Helps | Notes |
|---|---|---|
| provider/operation | Identifies dependency | Low-cardinality |
| correlationId | Links inbound HTTP, outbound HTTP, DB, outbox | Use in logs/traces, never as high-cardinality metric tags |
| attempt number | Shows current attempt | Include maxAttempts |
| HTTP status or error kind | Distinguishes 429/503/timeout | Never log arbitrary raw bodies |
| latency/delay/retry budget | Diagnoses SLAs and timeouts | Use monotonic durations |
| circuit/bulkhead state | Explains blocked requests | Confirms policy enforcement |
| image/runtime/test run | CI reproducibility | Never print credentials |
| transaction outcome | Committed or rolled back? | Log only after authoritative outcome |

### 25.3. Fields Never to Log

- `Authorization` headers, API keys, cookies, session tokens.
- Docker registry tokens, mTLS private keys.
- Full request/response bodies containing PII or payment data.
- Connection URLs with embedded username/password.
- Unsanitized raw provider error bodies.
- Full Java environment variables or `docker inspect` dumps.

In JUnit failure output, print **test-safe request IDs and expected/actual business values**, never raw `RecordedRequest` header dumps.

### 25.4. Metrics with Sensible Cardinality

Suggested metrics:

~~~text
http_adapter_attempts_total{provider, outcome, status_class}
http_adapter_retries_total{provider, reason}
http_adapter_request_duration_seconds{provider, outcome}
http_adapter_retry_delay_seconds{provider}
http_adapter_timeouts_total{provider, phase}
http_adapter_bulkhead_rejections_total{provider}
~~~

Never put `requestId`, `SKU`, or full URL queries into metric labels: high cardinality overloads monitoring systems and can leak data. Keep `correlationId` in logs/traces with appropriate retention and access controls.

### 25.5. Using OpenTelemetry Traces to Distinguish Attempts

A server request can produce:

~~~text
Trace: API POST /reservations
  Span: ShippingQuotePort.quote (logical operation)
    Span: HTTP GET /v1/quotes attempt=1, status=503
    Span: retry.backoff delay=50ms
    Span: HTTP GET /v1/quotes attempt=2, status=200
  Span: PostgreSQL transaction commit
~~~

Avoid creating spans for every tiny local method if it clutters traces. What matters is correlating the **logical operation** with **each network attempt**, without capturing `Authorization` or sensitive payloads in span attributes.

### 25.6. Distinguishing Successful Retries from a Degrading Provider

If 95% of quote requests eventually SUCCEED yet every request retries 2–3 times, latency and provider load have spiked. A dashboard tracking only final success hides the degradation. Track:

- Initial attempt success rate.
- Retried request ratio.
- Attempt count distribution.
- Provider 429/5xx status ratio.
- End-to-end P95/P99 latency.
- Rejections due to retry budget/deadline.

Integration tests are not performance benchmarks, but a dedicated test can assert **metrics counters increment in the right category** once instrumentation is wired.

## 26. CI: Running Real Tests, Classifying Failures, and Saving Evidence

### 26.1. Splitting Suites by Infrastructure

~~~text
Unit/domain:
  QuoteRetryPolicyTest
  No network, fake sleeper/clock

HTTP adapter integration:
  QuoteHttpAdapterIT
  Real TCP + MockWebServer; usually no Docker needed

Spring wiring integration:
  QuoteHttpAdapterSpringIT
  Spring TestContext + MockWebServer

Application/database integration:
  ReservationWithQuoteIT
  Spring TestContext + PostgreSQLContainer + MockWebServer

Resilience/failure-injection:
  Controlled timeouts, disconnects, retry budget
  Explicit resource and time limits
~~~

If a CI runner lacks Docker, `QuoteHttpAdapterIT` can still run, but **ReservationWithQuoteIT** must never be reported as PASS when that task was skipped.

### 26.2. Illustrative GitHub Actions Workflow

Assumes the project already configures a Gradle **`integrationTest`** task executing the appropriate tests:

~~~yaml
name: shipping-http-adapter-integration

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  integration:
    runs-on: ubuntu-24.04
    timeout-minutes: 30
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Docker preflight for Testcontainers
        run: |
          set -eu
          java -version
          docker version
          docker info --format 'Server={{.ServerVersion}} Arch={{.Architecture}}'

      - name: Run JUnit and integration tests
        run: |
          set -eu
          chmod +x ./gradlew
          ./gradlew --no-daemon --console=plain test integrationTest

      - name: Verify integration report exists
        if: always()
        run: |
          set -eu
          test -d build/test-results/integrationTest
          find build/test-results/integrationTest \
            -name 'TEST-*.xml' -print | grep -q .

      - name: Save test artifacts
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: shipping-adapter-test-reports
          path: |
            build/test-results/
            build/reports/tests/
          if-no-files-found: warn
          retention-days: 7
~~~

This is an **illustrative YAML example, not executed in practice**. Action tags and runner images change over time; security-sensitive environments should pin approved action commit SHAs. If a project has not defined an `integrationTest` task yet, configure Gradle JVM Test Suite/source sets or run through an existing task; **never treat an unexecuted task as PASS**.

### 26.3. Reports Must Distinguish These Statuses

| Status | Example | Conclusion |
|---|---|---|
| PASS | JUnit test executed, assertions passed | Verified behavior passes |
| FAIL_TEST | Expected two attempts, observed one; DB partial write | Adapter/application regression |
| FAIL_INFRA | Docker daemon unavailable; image unauthorized | Insufficient environment to evaluate business logic |
| FAIL_SETUP | Spring context/migration failed to start | Setup failure, not business result |
| NOT_RUN | Task/test not discovered or entire suite skipped | Zero integration evidence |
| INCONCLUSIVE | POST timeout after remote commit, not yet reconciled | Final success or failure unknown |

Merely having JUnit XML present is insufficient: verify **`executed tests > 0`**, that mandatory suites/cases exist, and none were skipped outside policy. A non-zero exit from the test step must keep the pipeline red even if `upload-artifact` succeeds.

### 26.4. Dynamic Ports and Lifecycles in CI

MockWebServer:

~~~java
server = new MockWebServer();
server.start();                  // OS-assigned port
String url = server.url("/").toString();
~~~

PostgreSQLContainer:

~~~java
String jdbcUrl = postgres.getJdbcUrl();
~~~

Never hardcode `localhost:8080` or `5432` when multiple jobs/test classes run concurrently. When the JVM runs inside a DinD job container and PostgreSQL runs in another container managed by the Docker daemon, mapped host/port routing must match; **Docker API reachable does not automatically mean the database port is reachable**.

### 26.5. Never Use Tight Timeouts to Turn CI Into a Performance Test

The 350 ms fixture timeout specifically tests a **1500 ms delayed response**, providing a wide margin. Never assert that normal responses always complete in 40 ms on shared runners, where CPU quotas, class loading/JIT/GC, and socket scheduling cause false failures.

When validating real SLAs, run a dedicated performance suite in a controlled environment with agreed percentiles/thresholds. HTTP adapter correctness tests focus on **outcomes and error classification**, not pinning nanosecond timings.

### 26.6. Docker/Testcontainers Cleanup

Testcontainers cleans up containers/networks by lifecycle and may use a resource reaper. Never disable default cleanup/reapers just to speed up CI startup, as leaked DB containers/volumes fill disks and contaminate jobs. On shared runners, never prune all Docker resources globally in place of ownership-scoped cleanup.

MockWebServer must also shut down in `@AfterEach`/`@AfterAll`. A leftover server holding ports or queued responses can make tests pass alone yet fail in the full suite.

### 26.7. Never Grant Production Credentials for Fault Simulation

Mock servers run in local/test namespaces. Simulating 429/503/timeouts **does not require registry admin, production payment tokens, or cloud admin roles**. Untrusted fork PRs must never receive privileged Docker host socket access or sensitive secrets; run them on isolated runners with fake data.

## 27. Runbook: When Only CI or the Full Suite Fails

### 27.1. Symptom, Root Cause, and Evidence Matrix

| Symptom | Initial Suspect | Evidence to Collect | Appropriate Fix |
|---|---|---|---|
| MockWebServer fails to start | Fixed port/conflict, resource leak | Server port, lifecycle, stack cause | Use dynamic port, proper shutdown |
| Adapter calls real provider by mistake | Missing test base URL property | Actual endpoint host (no tokens) | Fail-fast/allowlist test hosts |
| 503 then 200 yet only one request | Retry policy did not execute | RecordedRequest count, typed exception | Check status classifier |
| Three 503s yet fails to stop | Infinite retry/loop bug | Attempts, elapsed, thread stack | Max attempts + budget |
| 429 with Retry-After retried too early | Bad client cap | Recorded decision delay | Respect server minimum or fail fast |
| 404 retried | Overly broad classifier | HTTP status and count | Fail fast |
| 401 turns into end-user 401 | Provider auth mis-mapped | Upstream vs public error code | Separate service auth from user auth |
| 200 malformed body becomes quote 0 | Primitive DTO/default | Recorded JSON and DTO | Nullable wire DTO, semantic validation |
| Timeout test hangs | Missing HTTP request deadline | Client timeout, server socket policy | Read timeout + JUnit safety timeout |
| Connection reset sends extra request | Underlying client retry | TCP recorded count vs adapter attempts | Observe both layers |
| CI fails only on DNS/port | JVM in different network namespace | Host/port, Docker vs stub location | Dynamic endpoint/network alias |
| Full suite gets wrong stub response | Shared response queue | Request ID, enqueued sequence | Per-test server/dispatcher |
| Test B uses stopped server A's URL | Spring ContextCache reuse | Context identity, stop/start times | Align context/server lifecycles |
| Test reports 503 yet DB stock dropped | Wrong transaction/ordering | SQL readback by requestId | Quote before commit, atomic transaction |
| DB cleanup wipes another test's fixture | TRUNCATE/shared tenant | SQL/tenant IDs, parallel run | Owned cleanup/isolated namespace |
| Kafka projection has not arrived | Async consumer not checkpointed | Event ID, offset, projection | Bounded await per contract |
| Empty JUnit report yet green job | Test task did not run | Executed count, tags/filters | Fail NOT_RUN gate |
| JDK/WireMock/OkHttp errors only in CI | Version/dependency drift | Locked versions, runtime arch | Pin/align dependencies |
| 100 concurrent requests cause 429 storm | Retries lack bulkhead/jitter | Attempt ratios, P95/429 rate | Budget/limit/circuit |

This is an **investigative ordering**, not single-log-line guesswork. Confirm root cause with a minimal reproduction and corresponding evidence.

### 27.2. Runbook A — Adapter Sends No Request

~~~text
Test:
  server.enqueue(okJson())
  adapter.quote(...)
  server.getRequestCount() == 0

Possible causes:
  wrong base URL
  proxy configuration
  request rejected during local validation
  Spring injected mocked ShippingQuotePort
  circuit breaker open
  DNS/TLS failure before request reaches server
~~~

Inspect base URI, injected bean type, request interceptors, and `QuoteFailure` kind. **If local validation failed before the network**, `getRequestCount=0` is correct behavior, not a server bug. Do not enable retries when no request was ever sent.

### 27.3. Runbook B — `Retry-After` Is Ignored

A 429 header:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 120
~~~

With 5 seconds of budget left, the test must verify **no premature retry**. If observed request count is 2 after 500 ms, the adapter is violating the minimum delay. Check:

- Seconds vs HTTP-date parser.
- Clock/timezone and header timestamp.
- Was `maxBackoff` mistakenly applied to `Retry-After`?
- Nested retries in another gateway/HTTP client.
- Were `RecordingSleeper`/ticker bound to the right bean in the test?

### 27.4. Runbook C — 504 Error Differs from `IOException` Timeout

~~~text
Case 1:
  HTTP response status=504
  RestClientResponseException with status 504
  Retry policy may retry based on status

Case 2:
  No valid HTTP status
  ResourceAccessException wrapping I/O timeout
  Retry policy may retry based on transport category
~~~

If both map to `Kind.UPSTREAM_UNAVAILABLE` and operations need to distinguish them, extend the typed failure with **`origin=HTTP_STATUS/TRANSPORT`**. Keep the public API behavior appropriate without stripping root cause from logs/metrics.

### 27.5. Runbook D — Timeout Test Fails Only in CI

Check step by step:

1. Identify whether the timeout hit **DNS/connect/TLS/read/body decoding/sleeper/overall request**.
2. Record elapsed time per attempt, not just total.
3. Verify the worker/server thread actually started and the socket bound the right port.
4. Check CPU/RAM/GC/throttling and HTTP connection pools.
5. Verify fixture response queues were not consumed by another test.
6. In controlled timeout tests, leave a **wide gap between delay and read timeout** plus a safety `@Timeout` headroom.
7. Never raise all timeouts without finding the root cause.

A 1500 ms header delay vs a 350 ms read timeout gives clear separation. If CI kills the whole job at 30 seconds, that is an **infrastructure/job timeout**, not proof the adapter mishandles timeouts.

### 27.6. Runbook E — JUnit Is Green, Yet PostgreSQL Still Has a Row

Do not stop at:

~~~java
assertEquals(503, result.getResponse().getStatus());
~~~

Query:

~~~sql
SELECT count(*)
FROM reservations
WHERE tenant_id = :tenant
  AND request_id = :requestId;

SELECT available
FROM inventory_stock
WHERE tenant_id = :tenant
  AND sku = :sku;

SELECT count(*)
FROM reservation_outbox
WHERE tenant_id = :tenant
  AND request_id = :requestId;
~~~

If the response is 503 while a reservation row committed, the workflow wrote before quoting or an exception failed to roll back due to self-invocation/transaction misconfiguration. Fix the **transaction boundary** and keep the regression test; never change expected `rowCount` to 1 just to pass.

### 27.7. Runbook F — Passes Alone, Fails in Full Suite

Common causes:

- Shared MockWebServer instance/Dispatcher queue across test classes.
- Static server stopped while cached Spring context holds an HTTP client bean with the old URL.
- Test A mutated system properties/proxy/auth settings without restoring them.
- Shared tenant/`testRunId` in Redis/DB fixtures.
- Parallel JUnit methods consuming queued responses non-deterministically.
- Background executor still running after test A.

Shrink to a **minimal A→B reproduction**, inspect server/context state and test IDs. Never add `@Order` to mask ordering bugs or sprinkle `@DirtiesContext` everywhere without proving state leakage.

### 27.8. Runbook G — Three 503s Yet HTTP Client Sends Four TCP Requests

Distinguish:

~~~text
Adapter attempts: 3 (three RestClient calls)
TCP requests observed: 4 (one connection-level retry)
~~~

When the fault is a network reset, the client may retry internally. Tests must:

- Record both adapter attempt count and MockWebServer request count.
- Inspect HTTP client configuration and retry semantics.
- Never claim adapter `maxAttempts` caps physical TCP attempts if the underlying client retries independently.
- For POST mutations, pay special attention to idempotency and status reconciliation.

### 27.9. Runbook H — Token Exposed in Test Report

If an assertion prints a raw `RecordedRequest` or debug application log containing `Authorization`:

1. Restrict artifact access and handle secret exposure per policy.
2. Revoke/rotate the credential if it was a real secret.
3. Replace with a sentinel token in tests.
4. Redact headers/bodies at the logging/exception layer.
5. Add a test verifying error responses never leak raw authorization headers.

Never rely on CI log masking alone, as base64/escaped/partial secrets can slip through.

## 28. Anti-Patterns to Avoid

### 28.1. Using Mockito Instead of HTTP Integration

~~~java
when(restClient.get()).thenReturn(...);
~~~

Mocking `RestClient` end-to-end leaves URI encoding/status/headers/codecs untested. Keep unit tests for pure logic, while **HTTP adapter integration requires a fake TCP server**.

### 28.2. Retrying Every Exception

~~~java
catch (Exception e) {
    Thread.sleep(1000);
    retry();
}
~~~

This retries 401, 404, invalid JSON, `InterruptedException`, logic bugs, and unknown outcomes—causing infinite retries or double charges. Use a classifier, `maxAttempts`, budget, and typed responses.

### 28.3. Ambiguous `maxAttempts`

One library defines `retries=3` as **4 total requests**, while the team assumes 3 total attempts. Tests must spell out:

~~~text
maxAttempts = 3
first attempt = 1
retries possible = 2
~~~

Never name a variable `attempts=3` without a contract.

### 28.4. Ignoring `Retry-After` Because Exponential Backoff Exists

If the provider sends `Retry-After: 60` and the client waits 100 ms before retrying, rate limiting worsens. Proper policy respects the server minimum delay **or stops** when deadline budget is insufficient; never clamp down to `maxBackoff`.

### 28.5. `Thread.sleep` to Wait for Responses or Background Transactions

~~~java
Thread.sleep(500);
assertEquals(1, projectionRowCount());
~~~

Sleeping does not prove a consumer finished; use Awaitility/wait on an `eventId` checkpoint for eventual contracts. For timeout tests, use **server-controlled delays** and **configured client timeouts**, never arbitrary sleeps on the test thread.

### 28.6. Hardcoding `localhost` or Fixed Ports in CI

`localhost` inside a job container is not a separate Docker service container. MockWebServer has dynamic ports; PostgreSQL Testcontainers has dynamic mapped ports. Fetch endpoints from the resources themselves—never assume ports 8080/5432 are free.

### 28.7. Skipping Body Validation on HTTP 200

Providers can return 200 with HTML error pages, JSON missing amounts, negative amounts, or wrong currencies. Parsing into a Java object does not guarantee contract compliance. Validate response semantics and never turn missing fields into zero quotes.

### 28.8. Calling HTTP Under a DB Lock and Raising Hikari Pool Size

If a transaction runs `SELECT FOR UPDATE` on stock and waits on a 5-second HTTP timeout, locks stay held far too long. Enlarging the Hikari pool does not solve the contention root cause; fetch quotes before a short DB transaction or use a saga/reservation protocol per business requirements.

### 28.9. Treating Client Timeout as Remote Rollback

Especially dangerous for POST payments. Timeouts **never** prove the provider did not commit; preserve a stable idempotency key, perform status lookup or reconciliation, and never generate a fresh key when retrying the same operation.

### 28.10. Sharing a MockWebServer Queue Across Parallel Tests

Outcomes become scheduler-dependent; one test receives another test's 503. Use per-test servers or a dispatcher keyed by `requestId`/tenant with properly scoped lifecycle and resets.

### 28.11. Updating Snapshots or Relaxing Assertions to Force Green

If a real quote amount bugs out from 2500 → 0, changing `assertEquals(2500)` to `assertNotNull` hides the bug. Fix the mapper/fixture/contract and keep strong semantic assertions.

### 28.12. Treating Unexecuted Tests as PASS

If CI only compiles while Gradle `integrationTest` is unconfigured or skipped for missing Docker, there is zero HTTP/DB integration evidence. Report **`NOT_RUN`/`FAIL_SETUP`**, never a green release gate.

### 28.13. Unbounded Buffering of Response Headers/Bodies

A provider returning tens of MB of JSON or huge HTML errors can OOM a CI runner if buffered unconditionally. Enforce response-body size limits and streaming/codec policies, and never log full error bodies. A dedicated test can verify oversized bodies are rejected per limit.

### 28.14. Trusting Retry Count as Business Exactly-Once

`HTTP attempts=1` does not prove provider commit; `attempts=2` does not automatically create two business effects. For mutations, assert **unique remote operation/ledger entry + payload equality + idempotency key**, not just method or socket counts.

### 28.15. Hardcoding Status Mappings Without Provider Contracts

Provider A returns 404 meaning no quote; provider B returns 404 because an endpoint moved; provider C returns 409 with `errorCode=RATE_LIMIT`. Status-only mapping without an error-envelope contract can fail. Document assumptions and test provider-specific rules rather than copying classifiers blindly across adapters.

### 28.16. Raising Timeouts After a Single CI Failure Without Measuring

A CI read timeout can stem from CPU throttling, DNS, connection pool saturation, a corrupted stub queue, or app deadlocks. Bumping everything to 30s masks symptoms and bloats pipelines. Capture timelines, requestIds, attempts, and pool metrics, then fix the actual boundary.

## 29. End-to-End Practice Roadmap: Step-by-Step Implementation

### 29.1. Step 1 — Lock Down the HTTP Contract

~~~text
Operation: GET /v1/quotes
Query: sku, quantity
Headers: X-Tenant-Id, X-Correlation-Id, Accept
Success: 200 + quoteId + shippingMinorUnits + currency
Non-retryable: 400/401/403/404/409/422/500
Retryable: 429/502/503/504, selected transient I/O
Max total attempts: 3
Backoff: 50ms, 100ms, cap=500ms
Retry-After: do not retry earlier than requested
Budget before retries: 5s
No production calls in tests
~~~

**Deliverable:** a table clear enough to write positive/negative assertions without guessing semantics.

### 29.2. Step 2 — Write Domain Port and Typed Errors

Create `ShippingQuotePort`, `ShippingQuote`, `QuoteFailure`, and `QuoteWireResponse` per section 6. Unit tests must verify:

- Missing tenant/sku/correlationId or `quantity <= 0` fails before hitting the network.
- Missing amount/currency never turns into `quote=0`.
- Provider 401 classifies as dependency authentication failure.
- Domain port has zero dependency on the HTTP library.

### 29.3. Step 3 — Spin Up Per-Test MockWebServer

Start on a dynamic port, inject `server.url` into RestClient, and use a recording sleeper/ticker. Test S01 verifies GET, path, encoded query values, headers, and DTO. Shut down the server properly per lifecycle and never share mutable response queues across parallel tests.

### 29.4. Step 4 — Add Retry and Error Response Tests

~~~text
503 → 200         : success after one retry
503 → 503 → 503   : fail after three total attempts
429 Retry-After 2 → 200
429 Retry-After 120 : fail without early retry
502 → 200
504 → 200
400/401/403/404/409/422/500 : fail without retry
200 malformed/missing/negative amount : protocol failure
204 or 200 text/html : protocol failure
~~~

Assert attempt counts in adapter policy tests, do not sleep after the final attempt, and never relax business assertions just to turn green.

### 29.5. Step 5 — Simulate I/O Faults

Write separate tests for response-header delay exceeding read timeout, `NO_RESPONSE`, client-compatible disconnect, and interruption. Set per-request timeouts and JUnit safety timeouts. Connect timeouts require a controlled dialer/fault proxy rather than inferring from loopback MockWebServer.

### 29.6. Step 6 — Verify Spring Wiring

Use `@SpringBootTest` and `@DynamicPropertySource`: real `ShippingQuoteHttpAdapter` bean, dynamic MockWebServer URL, profile-accurate timeout/retry configuration, and compatible context lifecycle. Ensure tests cannot accidentally call production providers.

### 29.7. Step 7 — Verify PostgreSQL Transactions

Using Testcontainers and fresh tenant/SKU fixtures:

- Provider 503 three times → appropriate API 503 code, stock unchanged, reservation/outbox = 0.
- Provider 503 then 200 → one reservation, exact `quoteId`, stock decremented properly, one outbox event.
- Replay same `requestId`/payload → no double decrement.
- Same key/different payload → conflict instead of creating a new operation.

Read authoritative database state after service commit rather than merely verifying repository method calls.

### 29.8. Step 8 — Fault After Remote Commit

Fake provider maintains a journal keyed by idempotency key, drops the response due to network loss after recording the effect, and the client retries/looks up with the **same key and payload**. Assert one unique remote effect and identical receipt ID. If the provider lacks status lookup/idempotency, report `UNKNOWN` and reconcile rather than blindly auto-retrying POST.

### 29.9. Step 9 — CI Evidence

~~~text
Unit policy tests executed > 0
Adapter HTTP tests executed > 0
Spring context tests executed > 0
PostgreSQL Testcontainers tests executed > 0
Required assertions passed
No unexpected retries/timeouts
JUnit XML belongs to current run
MockWebServer and Docker resources cleaned
No secrets in logs or artifacts
~~~

If Docker is absent, the PostgreSQL suite is **BLOCKED/NOT_RUN**, not PASS. If a business invariant fails, the result is **FAIL_TEST** and failure evidence must be preserved.

### 29.10. Completion Criteria

Learners must be able to explain:

1. Why MockWebServer is real TCP integration even though the provider is simulated.
2. Why connect timeout differs from read timeout and HTTP 504.
3. Why `maxAttempts=3` permits only two retries.
4. Why a `Retry-After` longer than the budget must not trigger an early retry.
5. Why a POST timeout after commit does not imply rollback.
6. Why an API 503 still requires verifying PostgreSQL has no partial writes.
7. Why a CI report with 0 executed tests is `NOT_RUN`.

## 30. Extended Exercises and Guided Solutions

### Exercise A — HTTP Request Contract Independent of Query Parameter Order

Provider receives:

~~~http
GET /v1/quotes?quantity=2&sku=SKU-42
X-Tenant-Id: tenant-it
Accept: application/json
~~~

Requirements:

1. Write JUnit + MockWebServer asserting method GET, path, and each decoded query value.
2. Swap the order of the two query params; the test must still PASS if the provider does not require canonical URL ordering.
3. Test an SKU containing slash, space, and ampersand; verify the value is not split into extra parameters.
4. Omit `X-Tenant-Id`; verify the test FAILS.
5. Propose a separate test for when canonical URL bytes feed an HMAC signature.

**Pass:** assert semantic request compliance per contract rather than matching the entire raw URI merely because the current implementation orders params one way.

### Exercise B — 503 Then 200

MockWebServer enqueues 503, then 200 JSON. Write a test verifying:

- Domain quote amount=2500, currency=USD, exact `quoteId`.
- Server received exactly two HTTP requests.
- Adapter chose exactly one 50 ms backoff.
- No third retry after success.
- Raw provider error bodies containing tokens are never printed.

**Pass:** both outbound TCP evidence and exact policy verification.

### Exercise C — Exhausting Retry Budget

Provider returns 503 three times:

~~~text
maxAttempts=3
baseDelay=50ms
maxBackoff=500ms

Expected:
  attempts=3
  backoff decisions=[50ms,100ms]
  terminal Kind.UPSTREAM_UNAVAILABLE
~~~

Write a test verifying no fourth attempt and no extra sleep after the final attempt. Try changing `maxAttempts=1` and interpret the outcome.

**Pass:** never confuse retry count with total attempts.

### Exercise D — `Retry-After` Exceeds Caller Budget

Provider:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 120
~~~

Caller has only 5 seconds remaining. Design policy:

- Do not retry after 500 ms merely because `maxBackoff=500ms`.
- Do not hang the thread for 120 seconds and time out CI.
- Return typed failure/budget-exhausted to caller per public error contract.
- Log attempts, remaining budget, and server delay without logging credentials.

**Pass:** server minimum delay and local budget do not conflict; stop instead of retrying early.

### Exercise E — Provider 401 vs End-User 401

Shipping API key expires; upstream returns 401. The user is validly logged into the reservation API.

Steps:

1. Assert adapter `Kind.AUTHENTICATION`, `upstreamStatus=401`.
2. Assert adapter does not retry.
3. Design the API public response as a dependency failure per contract, never forcing user logout.
4. Verify logs contain no `Authorization` bearer token.
5. State operational actions: trigger credential rotation alert and verify sandbox token scope.

**Pass:** decouple end-user principal from the service's provider identity.

### Exercise F — 200 with Bad Payload

Test sequentially:

~~~json
{"quoteId":"q-1","currency":"USD"}
~~~

~~~json
{"quoteId":"q-1","shippingMinorUnits":-1,"currency":"USD"}
~~~

~~~json
{"quoteId":"","shippingMinorUnits":2500,"currency":"USD"}
~~~

~~~html
<html>maintenance</html>
~~~

Require the adapter to return `Kind.PROTOCOL` and never auto-retry parse/validation errors. Explain why primitive `long` for wire amounts can mask missing fields.

**Pass:** HTTP 200 is never conflated with a valid business quote.

### Exercise G — Read Timeout and Connect Timeout

Requirements:

1. MockWebServer delays headers 1500 ms while HTTP read timeout is 350 ms.
2. Use `@Timeout(6)` as a safety cap, assert `Kind.TRANSPORT`.
3. Never assert exact 350 ms wall clock on CI.
4. Write a connect timeout test using a controlled fault proxy/dialer rather than an arbitrary Internet IP.
5. Distinguish HTTP 504 status from a client timeout `IOException`.

**Pass:** fault injection hits the right layer without hanging tests.

### Exercise H — Spring `ApplicationContext` Cache and Stale Server Port

Two test classes create two dynamic-port MockWebServers while sharing Spring TestContext caching. Class A finishes and shuts down its server; class B reuses A's cached RestClient URL.

Requirements:

- Capture context identity, server start/stop timestamps, and configured base URL.
- Align HTTP server lifecycle with the context or use `@DirtiesContext` deliberately.
- Never replace with hardcoded `localhost:8080`.
- Never let parallel tests share a FIFO response queue.
- Rerun the minimal A→B reproduction.

**Pass:** fix lifecycle coupling rather than bumping connect timeouts.

### Exercise I — 503 Must Never Partially Write the Database

Given `stock=5`, `POST` reservation `qty=2`, provider 503 three times:

~~~text
Expected public status=503
Expected business code=SHIPPING_QUOTE_UNAVAILABLE
reservation rows for requestId=0
outbox rows for requestId=0
stock after=5
~~~

Use MockMvc/Spring TestContext/PostgreSQLContainer and queries scoped by tenant/`requestId` to verify. Explain why asserting HTTP 503 alone is insufficient and why `@Transactional` on the test method must not fake worker-thread commit/rollback.

**Pass:** authoritative post-response state evidence.

### Exercise J — 503 Then 200 Commits Exactly Once

Provider returns 503 then a valid USD 2500 quote. Test:

- HTTP reservation returns 201.
- DB has exactly one row with the provider's `quoteId`.
- Stock drops from 5 to 3.
- Outbox has exactly one event intent per `requestId`.
- Replaying the same key causes no double decrement.
- Same key with different payload produces conflict.

**Pass:** HTTP retry behavior connects cleanly to accurate business data.

### Exercise K — POST Charge Committed, Response Lost

Mock provider journal records charge K after the first request, then cuts the socket. Adapter attempts recovery:

1. Prove timeout does not equal rollback.
2. Retry with the **same idempotency key and canonical payload** or look up operation status.
3. Assert `uniqueCharges=1` and stable receipt ID.
4. If the provider lacks idempotency support, report `UNKNOWN` and reconcile.
5. Verify provider request bodies carry identical amount/currency/owner across attempts.

**Pass:** zero double charges when the first response drops.

### Exercise L — Distinguishing Infrastructure Failures from Adapter Bugs

CI produces these outcomes:

~~~text
Run 1: No valid Docker environment
Run 2: PostgreSQLContainer started, Spring migration failed
Run 3: MockWebServer 429, adapter ignored Retry-After
Run 4: JUnit XML exists but executed tests=0
Run 5: HTTP 503 + stock decreased despite no receipt
~~~

Requirements:

- Classify into `FAIL_INFRA`, `FAIL_SETUP`, `FAIL_TEST`, `NOT_RUN`.
- For each run record the **first failed boundary** and evidence to collect.
- Never fix Run 3 by disabling the `Retry-After` assertion.
- Never call Run 4 PASS because Gradle printed `BUILD SUCCESSFUL`.
- Never declare full business integration PASS merely after fixing Runs 1–2.

**Pass:** investigation runbook, regression tests, and auditable report.

### Exercise M — Backpressure and Retry Storms

Suppose 500 clients hit 429 simultaneously and the provider returns `Retry-After=2`:

~~~text
500 initial attempts
up to 1000 retries if maxAttempts=3
potential synchronized burst after 2 seconds
~~~

Design bulkheads/rate limiters/post-minimum-delay jitter and overall request budgets. Write a concurrency integration test using a `Dispatcher` keyed by correlation ID, collect all `Future` results, await executor termination, and never assert which specific thread succeeds.

**Pass:** no dropped exceptions or silent cancellations among concurrent callers, and no unbounded retry storm.

### Exercise N — Verifying Adapter Refactor from RestClient to WebClient

The team swaps the implementation while keeping the public `ShippingQuotePort` contract unchanged:

- Business quote value/status/kind/error tests remain reusable.
- Wire contract tests for method/path/query/headers still pass.
- Tests tied to implementation-specific blocking thread counts may need separation.
- WebClient reactive `retry` uses retry count rather than `maxAttempts` semantics; update policy tests accordingly.
- Prove `.block()` is never called on the Reactor event loop.

**Pass:** contract stays independent of HTTP client library while resilience semantics remain thoroughly verified.

## 31. Pre-Merge Practice Checklist

### 31.1. Outbound HTTP Contract

- [ ] HTTP method/path match the provider contract.
- [ ] Query parameter values are safely encoded; no uncontrolled string concatenation for URLs.
- [ ] Tests do not pin query parameter order unless promised by the provider.
- [ ] `X-Tenant-Id`/`X-Correlation-Id` are sent in the proper scope and not leaked in logs.
- [ ] `Accept`/`Content-Type` are verified per schema contract.
- [ ] 200 responses validate `quoteId`, amount, and currency, not just `notNull`.
- [ ] Missing/null/negative/invalid payloads raise protocol failures.
- [ ] Unexpected 204, 3xx, HTML, or malformed JSON never become false successes.
- [ ] If the provider uses an error envelope, `errorCode` is parsed/validated explicitly.
- [ ] Response size/body limits and safe redaction are addressed.
- [ ] Client does not auto-follow redirects to another host bypassing security policy.

### 31.2. Timeouts and Retries

- [ ] Connect timeout, read/response timeout, disconnect, and HTTP 504 are distinguished.
- [ ] Per-connection/request timeouts exist; no unbounded blocking I/O.
- [ ] When a hard overall deadline is required, real deadline/cancellation covers the HTTP call.
- [ ] `maxAttempts` is explicitly defined as total requests/attempts at the adapter layer.
- [ ] Both `503→200` and 503 exhaustion are tested.
- [ ] 429 is tested with both `Retry-After` seconds and HTTP-date.
- [ ] Never retry before `Retry-After` minimum; stop if remaining budget is insufficient.
- [ ] Invalid `Retry-After` is handled per clear policy without hot loops.
- [ ] 400/401/403/404/409/422/500 are classified per policy; no blanket retries.
- [ ] Protocol/decoding failures never auto-retry as transient transport errors.
- [ ] `UnknownHost`/TLS certificate errors are not treated as normal transient errors.
- [ ] `InterruptedException` restores the interrupt flag rather than being swallowed.
- [ ] Backoff/jitter are tested via injected clock/sleeper or virtual time.
- [ ] No exact wall-clock delay assertions on shared CI runners without controlled SLA benchmarking.
- [ ] No sleep after the final attempt and no retry after a successful response.
- [ ] Retry layers (HTTP client, adapter, service, gateway) do not multiply attempts unexpectedly.
- [ ] Retry storms are bounded via concurrency/bulkhead/circuit/rate policies when needed.

### 31.3. MockWebServer/WireMock Fixtures

- [ ] Fake server actually listens on TCP and the real HTTP client adapter is used.
- [ ] Server uses a dynamic port and tests retrieve the right base URL.
- [ ] `@BeforeEach`/`@AfterEach` or Spring-context-aligned server lifecycle is properly managed.
- [ ] Response queues are not cross-consumed by parallel tests.
- [ ] Dispatchers isolate state by `testRunId`/correlation ID when sharing a server.
- [ ] Fault-injection tests leave no leaked servers/sockets.
- [ ] When simulating disconnects, account for transparent client retries.
- [ ] Tests verify request method/path/query/header and response semantics.
- [ ] Raw `RecordedRequest` containing `Authorization` or PII is never printed.
- [ ] Static MockWebServer stops at the right time without breaking cached contexts.
- [ ] `localhost` inside a JVM container is not confused with another stub container's `localhost`.

### 31.4. Spring TestContext and Application

- [ ] `ShippingQuotePort` is injected with the real implementation in app integration tests.
- [ ] Dynamic test properties replace the production base URL with the fake server URL.
- [ ] No test accidentally calls production APIs.
- [ ] RestClient/request factory beans apply profile-appropriate timeouts.
- [ ] Test-managed `@Transactional` never masks commits from server/worker threads.
- [ ] HTTP calls do not hold PostgreSQL row locks across long retries.
- [ ] `@Transactional` is invoked via the Spring proxy without unintended self-invocation.
- [ ] Context caching never retains a RestClient pointing to a stopped server.
- [ ] `@DirtiesContext` is applied only when resource/context lifecycle genuinely requires it.
- [ ] Public API responses never leak raw provider errors/tokens/internal traces.
- [ ] Application security/tenant isolation is not disabled merely because stubs are used.
- [ ] Resource ownership/test fixture namespaces remain separate under parallel runs.

### 31.5. PostgreSQL/Testcontainers/Side Effects

- [ ] `PostgreSQLContainer` uses an approved image version and Docker daemon is reachable.
- [ ] Dynamic JDBC URL, username, and password are obtained from the container.
- [ ] Real migrations run before tests; H2 never replaces PostgreSQL when SQL semantics matter.
- [ ] Tenant/SKU/`testRunId`/stock seeds are committed before the operation runs.
- [ ] Provider failures return API errors matching the contract.
- [ ] Stock stays unchanged when quoting fails; reservation/outbox rows equal 0.
- [ ] `503→200` quote success results in one reservation, exact stock decrement, and matching `quoteId` in DB.
- [ ] Unique `(tenant, requestId)` and guarded stock updates execute atomically in a transaction.
- [ ] Same-key/same-payload replays do not double-decrement.
- [ ] Same-key/different-payload raises conflict.
- [ ] Zero partial Kafka/outbox side effects when transactions roll back.
- [ ] Queries assert by tenant/`requestId`, never `COUNT(*)` across a shared schema.
- [ ] Cleanup deletes test-owned child-then-parent rows without `TRUNCATE` on shared DBs.
- [ ] Async workers/consumers reach checkpoints or stop before cleanup.

### 31.6. Idempotency and Unknown Outcomes

- [ ] GET quote retries run only when provider semantics permit.
- [ ] POST mutations never blind-retry on client timeouts.
- [ ] Idempotency key and canonical payload remain invariant across retries.
- [ ] Remote journal/ledger effects are asserted unique, not merely HTTP request counts.
- [ ] Duplicate key/payload mismatches trigger conflicts.
- [ ] If the provider supports status lookup, reconciliation is tested.
- [ ] If remote outcome remains undetermined, `UNKNOWN`/`INCONCLUSIVE` is reported per policy.
- [ ] Dropped response after remote commit has a dedicated regression test.
- [ ] Callers never treat `IOException` automatically as server rollback.

### 31.7. CI, Security, and Evidence

- [ ] Adapter-only tests and DB integration suites run via tasks that actually exist.
- [ ] Required suites/cases executed > 0; skipped/`NOT_RUN` is never marked PASS.
- [ ] Image/OS/JDK/Testcontainers/OkHttp/WireMock versions are compatible and recorded.
- [ ] Network topology is valid for JVM→MockWebServer and JVM→PostgreSQL mapped ports.
- [ ] JUnit XML/HTML artifacts belong to the current run and include assertion failures/root causes.
- [ ] Test failures are never masked by artifact upload success or `continue-on-error`.
- [ ] Logs include `correlationId`, attempt/status/kind/duration without leaking secrets.
- [ ] Metric tags exclude `requestId`, `SKU`, and high-cardinality sensitive data.
- [ ] HTTP/network timeouts have safety bounds so CI cannot hang.
- [ ] Test failures are classified as `FAIL_TEST`/`FAIL_INFRA`/`FAIL_SETUP`/`NOT_RUN`/`INCONCLUSIVE`.
- [ ] Zero production credentials; private registry secrets are scoped/rotated as needed.
- [ ] Untrusted PRs never run on privileged Docker hosts holding production secrets.
- [ ] MockWebServer, Testcontainers, executors, and test resources are cleaned up by ownership.
- [ ] Only genuinely tested boundaries are claimed; stub tests are never labeled live provider certification.

### 31.8. Pre-Code-Review Self-Check Questions

1. If 503 turns into 404, will the test detect that the adapter retried incorrectly?
2. If the provider returns 200 with a negative amount, will the test turn red?
3. If `Retry-After` rises to 120s with 5s left in budget, will an early retry occur?
4. If the HTTP response drops after a remote commit, is there a guard against double business effects?
5. If HTTP status is 503 yet PostgreSQL stock decrements, will the test catch it?
6. If two parallel tests share MockWebServer, can response queues interleave?
7. If CI skips `integrationTest` due to missing Docker, does the pipeline surface `NOT_RUN`?
8. If swapping RestClient to WebClient while preserving the contract, which assertions should remain valid?

If any question cannot be answered, add **observable evidence** at the corresponding boundary before considering the practice complete.

## 32. Summary: What Does HTTP Adapter Integration Testing Verify?

~~~mermaid
flowchart TD
    A[Provider HTTP contract] --> B[Real HTTP adapter + client]
    B --> C[MockWebServer/WireMock over TCP]
    C --> D{Response scenario}
    D -->|200 valid| E[Validate semantic quote]
    D -->|400/401/403/404| F[Typed non-retryable]
    D -->|429/502/503/504| G[Bounded retry / Retry-After]
    D -->|Read/connect failure| H[Transport categorization]
    D -->|Invalid JSON/body| I[Protocol failure]
    E --> J[Spring service boundary]
    F --> J
    G --> J
    H --> J
    I --> J
    J --> K[(PostgreSQL transaction readback)]
    K --> L[JUnit XML + sanitized CI evidence]
~~~

**In summary**, a strong HTTP adapter integration test suite goes far beyond calling a method and asserting a returned DTO. It must **traverse a real HTTP client and a controlled simulated TCP server**, verify the request/response contract, distinguish **HTTP statuses from transport exceptions**, simulate **bounded timeouts and retries**, and never conflate a **200 response with an invalid body** with business success.

From a resilience standpoint, define **`max total attempts`**, connect/read timeouts, backoff, `Retry-After`, deadlines/cancellation, and non-retryable codes explicitly. Never send a request earlier than requested on 429; when the budget falls short, stop with a typed failure. For mutations like payment POSTs, **client timeout never proves provider rollback**: preserve the same idempotency key/payload or reconcile, then assert a **unique business effect**.

From a whole-application integration standpoint, quoting failures must be cross-checked against **PostgreSQL stock, reservation rows, and committed/rolled-back outbox state** via Spring TestContext and Testcontainers. Returning HTTP 503 while decrementing stock is a severe regression. MockWebServer/WireMock are valid test doubles, provided you distinguish tested boundaries from live production providers/TLS/networks.

**Key takeaway:** every fault simulation needs a clear hypothesis, clear request identity, finite timeouts, contract-aligned assertions, independent evidence, and safe cleanup. Never turn tests green via unbounded retries, swallowed exceptions, arbitrary sleeps, or ignoring database state. That is how you build an **HTTP adapter test suite that is trustworthy, CI-stable, and maintainable across implementation changes**.
