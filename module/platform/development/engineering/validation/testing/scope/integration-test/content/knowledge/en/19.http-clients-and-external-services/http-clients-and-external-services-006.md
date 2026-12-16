# Connection Timeouts, Response Timeouts, and Incomplete Responses

> **Chapter:** HTTP Clients and External Services  
> **Module scope:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — designing integration tests to verify real interactions across APIs, services, databases, messaging, and external dependencies; practicing JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation for stable CI suites.

## 1. Learning Objectives

Upon completing this lesson, learners can:

1. Distinguish **DNS resolution**, connection pool waiting, **TCP connection timeout**, **TLS handshake timeout**, **response timeout**, read-idle timeout, and **overall deadline** of an HTTP exchange.
2. Distinguish **HTTP error responses** (e.g., 429, 503, 504) from **transport failures** (connection refused, connection timeout, broken connection, timeout while reading body).
3. Identify an **incomplete response**: status/headers arrived, yet the body is missing bytes, a chunked response lacks its terminator, JSON is truncated, or the stream terminates abnormally.
4. Write integration tests using JUnit Jupiter, Spring WebClient/Reactor Netty, and an HTTP stub running on a **real socket**, verifying both requests and error signals rather than merely mocking Java methods.
5. Design timeout budgets, retries, idempotency, fallbacks, and circuit breakers so side effects are never duplicated when remote operation outcomes are uncertain.
6. Test flows spanning API → HTTP dependency → service → PostgreSQL Testcontainers, verifying transactions/fixtures and **committed** outcomes after failures.
7. Diagnose network failures in CI using request IDs, phase timestamps, root causes, connection pool metrics, and bounded timeouts.

## 2. Running Scenario: Placing an Order Requiring an External Price Quote

The application receives `POST /orders`. Before saving the order, the service must call the Pricing Provider:

~~~http
GET /prices/BOOK-73?currency=USD
Accept: application/json
X-Correlation-Id: it-...
~~~

Expected valid response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"sku":"BOOK-73","priceMinorUnits":1995,"currency":"USD","version":12}
~~~

*Note:* this illustrative response omits framing headers. When running real tests, let the HTTP server compute `Content-Length`, use protocol-compliant chunked framing, or close the connection legitimately per HTTP version. Truncated-response tests later intentionally break framing vs. received bytes.

After receiving the quote, the application validates the contract and inserts into `orders` + `outbox_events` in one PostgreSQL transaction. Three easily confused failure modes are:

- Pricing Provider cannot complete the TCP handshake before the **connect** deadline expires.
- Connection succeeds, yet the server delays status/headers or body; the client hits its **response/read** deadline.
- Server sends `HTTP 200` and part of the JSON, then closes the socket mid-stream; the response is **incomplete** despite the success status.

Each scenario has distinct implications for logs, exception types, retries, and whether the remote system may have executed a side effect.

~~~mermaid
flowchart LR
    User[HTTP client] --> API[Order API]
    API --> O[Order coordinator]
    O --> H[HTTP Pricing Client]
    H -->|TCP/TLS/HTTP| P[Pricing Provider or stub]
    O --> W[Transactional order writer]
    W --> DB[(PostgreSQL)]
    W --> OB[(Outbox)]
    OB --> K[Publisher / Kafka]
~~~

**Lesson boundary:** The HTTP stub replaces Pricing Provider using a real server socket and real HTTP protocol. PostgreSQL Testcontainers stays real when verifying data effects. This test **does not automatically prove** a Kafka consumer processed the event unless the broker/consumer is included in a separate test with corresponding oracles.

## 3. Realistic Timeline of an HTTP Request

A single request passes through multiple wait stages:

~~~mermaid
flowchart LR
    A[Request starts] --> B[Pool acquire]
    B --> C[DNS lookup]
    C --> D[TCP connect]
    D --> E[TLS handshake if HTTPS]
    E --> F[Write request]
    F --> G[Wait status + headers]
    G --> H[Read body chunks]
    H --> I[Decode + validate]
    I --> J[Complete publisher]
~~~

Internal ordering can vary by client, connection reuse, and proxies. For example, a keep-alive connection reused from the pool **needs no new TCP connect**, so the connect timeout may not apply to that request. With HTTP/2, multiple streams can share one TCP/TLS connection. Never interpret a single timeout property as a stopwatch covering every phase unless the client documentation explicitly states so.

| Phase | What is awaited? | Common timeout or error | What cannot be inferred |
|---|---|---|---|
| Pool acquire | Acquiring an idle connection from the pool | Pending acquire timeout / pool limit exceeded | Not a TCP connect timeout |
| DNS | Resolving hostname to IP | DNS lookup timeout, `UnknownHostException`, DNS failure | Not certain TCP SYN was ever sent |
| TCP connect | Completing TCP handshake to host/port | Connect timeout, refused, unreachable | Does not mean TLS/HTTP works |
| TLS handshake | Negotiating TLS, checking certificates | TLS handshake timeout / certificate error | Not an HTTP 4xx/5xx response |
| Request write | Sending headers/body | Write timeout, broken pipe, reset | Unknown how many bytes server processed |
| First response | Receiving status and headers | Response/first-byte timeout depending on client | Not certain server did not process request |
| Response body | Reading payload across chunks | Read-idle timeout, premature close, decode failure | `200` does not guarantee complete JSON |
| Overall request | Entire exchange within budget | Overall deadline / `Mono.timeout` | Does not automatically cancel remote side effects |

### 3.1. Timeout Definitions Must Match Library and Version

In Spring WebClient using Reactor Netty:

- `ChannelOption.CONNECT_TIMEOUT_MILLIS` configures the timeout for **TCP connection establishment** in Netty; it does not automatically cover DNS, pool acquisition, TLS handshake, or body reads.
- `HttpClient.responseTimeout(Duration)` sets a limit on **reading the response**, applied by Reactor Netty as a read timeout on response I/O. It should not be described as an **absolute deadline** for requests with very long bodies or trickled chunks.
- `ConnectionProvider` manages connection limits and pending acquire timeouts separately.
- An added overall timeout like Reactor `Mono.timeout(Duration)` spans from subscription until the publisher emits a signal at that operator's position, yet **does not replace** socket timeouts or guarantee server-side cancellation.

With `RestClient`, `RestTemplate`, JDK `HttpClient`, Apache HttpClient, or OkHttp, names and semantics for connect, read, response, call, request, and pool timeouts differ. When configuring production code, check **which HTTP client implementation Spring is using** and the exact version API. Never copy a WebClient config into RestClient and assume wait limits behave the same.

### 3.2. Timeout Is Not an HTTP Status

~~~text
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json
...
~~~

This is a **complete HTTP response** returned by a gateway; WebClient `retrieve()` normally maps 4xx/5xx to `WebClientResponseException` (unless customized via `onStatus`). It differs from a client **never receiving a status line** due to TCP connect or response timeout.

A test doing `server.enqueue(HTTP 504)` checks **HTTP 504** handling; it proves nothing about `connectTimeout`, `responseTimeout`, or socket cancellation. Separate cases are required.

## 4. Three Types of Incomplete Responses

A success status does not guarantee a complete payload.

### 4.1. Declared `Content-Length` Exceeds Received Bytes

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 120

{"sku":"BOOK-73","priceMinorUnits":1995}
[server closes socket before sending all 120 bytes]
~~~

The client knows more bytes are expected, yet the connection closed. A framing-compliant HTTP client reports a premature close or read error. **Never** turn this into a successful `QuoteResponse` simply because the leading JSON snippet looks valid.

### 4.2. Chunked Response Missing the Final Chunk

~~~text
HTTP/1.1 200 OK
Transfer-Encoding: chunked

... some valid chunks ...
[connection drops before terminating 0 chunk]
~~~

In HTTP/1.1 chunked encoding, the terminating marker is part of framing. If the server closes before completing the stream, the client can raise a transport/protocol error. Exact exception types and timing depend on the decoder and how the consumer reads the stream.

### 4.3. Framing-Complete Body with Invalid JSON

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"sku":"BOOK-73","priceMinorUnits":
~~~

Here the response may **complete validly at the framing layer** while the body fails to parse. This is a **decode/schema failure**, not necessarily an abnormal socket close. Tests must distinguish them:

| Failure form | Detection layer | Appropriate oracle |
|---|---|---|
| Socket closed early, missing bytes | HTTP transport/framing | Request must fail; error carries network/close cause |
| Chunked stream missing terminator | HTTP parser/transport | Pipeline errors, does not return completed object |
| Truncated JSON with complete framing | JSON decoder | Does not deserialize into valid domain object |
| Syntactically valid JSON missing `currency` | Contract validation | Rejects payload missing required field |
| Syntactically valid JSON with `priceMinorUnits = -1` | Domain validation | Rejects semantically invalid data |
| Endless response stream | Read-idle or overall deadline | Does not hang indefinitely |

### 4.4. `204 No Content` Is a Different Contract

A `204` with an empty body **is not truncated JSON** if the endpoint permits `204`. Conversely, if the Pricing API mandates `200 + QuoteResponse`, returning `200` with an empty body must be flagged per contract, never defaulted to price 0. Tests should explicitly declare expected status/body per endpoint.

**Crucial distinction:** when neither `Content-Length` nor chunked framing is present, some legacy HTTP/1.1 responses use connection close to delimit a valid body. Never assume "server closed socket" is always an error; examine framing and protocol rules.

## 5. Pricing Client Contract and Business Error Decisions

Suppose the service requires a validated quote:

~~~json
{
  "sku": "BOOK-73",
  "priceMinorUnits": 1995,
  "currency": "USD",
  "version": 12
}
~~~

Minimum invariants:

- Response SKU must match the requested SKU; never apply another product's quote.
- `priceMinorUnits` is a non-negative integer; currency is a supported code and preserves meaning.
- `version` obeys pricing contract; a missing required field must not default to version 0.
- `200` counts as success **only after full body read, deserialization, and validation succeed**.
- Without a trustworthy quote, order creation must never default to price 0 or use a DTO parsed from a partial body.
- If the service supports falling back to an approved quote cache, age/version bounds and fallback usage must be explicit rather than silent.

### 5.1. Outcome Classification Pattern

| Outcome | Example | Possible application action |
|---|---|---|
| **Success** | `200` + valid quote | Create order with validated quote/version |
| **Business not found** | `404` for non-existent SKU | Map business error per API contract |
| **Remote rate limit** | `429` + valid `Retry-After` | Budgeted retry or report temporarily unavailable |
| **Remote unavailable** | `503`/`502`/`504` | Retry if safe, circuit breaker/fallback |
| **Transport error** | Connect/read timeout/reset | Remote outcome may be unknown; do not assume unexecuted |
| **Invalid contract** | `200` with bad JSON/missing fields | Reject/quarantine, alert on provider mismatch |
| **Partial response** | `200` headers, truncated body | No successful quote; observe transport failure |

To test properly, each row requires a concrete test/fault injection. Never collapse all failures into `catch (Exception) { return defaultPrice; }`, which makes the API report success with arbitrary prices.

## 6. Orchestration Pattern Keeping PostgreSQL Transactions Short

Holding a database transaction open while waiting seconds on an HTTP dependency locks rows, ties up connections, and reduces throughput. For quoting, one design pattern is:

~~~mermaid
sequenceDiagram
    participant C as Checkout API
    participant G as Pricing Gateway
    participant S as OrderWriter @Transactional
    participant DB as PostgreSQL
    C->>G: Fetch + validate Quote
    G-->>C: Complete validated quote
    C->>S: Persist quote + order + outbox
    S->>DB: BEGIN
    S->>DB: INSERT order + outbox
    S->>DB: COMMIT
    S-->>C: Committed order
~~~

If Pricing Gateway times out or receives a truncated body before the writer runs, **no order-creation transaction ever begins**. Once the writer runs, order + outbox must share **one physical DB transaction**; an insert error rolls back both.

**Limitation:** not every workflow can isolate HTTP calls before the transaction; sometimes inventory and pricing checks interact with other state. Regardless, a PostgreSQL transaction **never automatically rolls back** effects already committed in Pricing Provider, Payment Gateway, or Kafka.

### 6.1. Idempotency Key Is Not Correlation ID

`X-Correlation-Id` traces a chain of requests. `Idempotency-Key` lets a remote endpoint recognize the **same write intent** across caller retries. The two values may relate, yet must never be conflated:

- Pure quote GETs generally produce no significant side effects and may retry per HTTP/provider policy.
- Charge/payment POSTs may commit remotely even when the caller hits a response timeout.
- When retrying a POST, require provider idempotency-key support or a status-lookup/reconciliation step before risking duplicate side effects.

**No response ≠ no side effect.** This principle must be verified whenever designing retries after response timeouts or connection resets.

## 7. Configuring WebClient with Per-Layer Timeouts

Examples below use Spring WebClient with **Reactor Netty**. They fit Spring Boot applications with `spring-boot-starter-webflux` (or equivalent WebClient + Reactor Netty dependencies), even if the exposed API is imperative Spring MVC.

### 7.1. Initializing the Client with Clear Connect and Response Budgets

~~~java
import java.time.Duration;

import io.netty.channel.ChannelOption;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

public final class PricingHttpClientFactory {

    private PricingHttpClientFactory() {}

    public static WebClient create(String baseUrl) {
        HttpClient netty = HttpClient.create()
            .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 500)
            .responseTimeout(Duration.ofMillis(900));

        return WebClient.builder()
            .baseUrl(baseUrl)
            .clientConnector(new ReactorClientHttpConnector(netty))
            .build();
    }
}
~~~

Values **500 ms** and **900 ms** illustrate separate clocks, **not default SLAs**. Production must size timeouts from latency distributions, SLOs, network hops, deployment environment, and total request budgets.

When bounding the connection pool:

~~~java
import java.time.Duration;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider provider = ConnectionProvider.builder("pricing-http")
    .maxConnections(40)
    .pendingAcquireTimeout(Duration.ofMillis(250))
    .build();

HttpClient netty = HttpClient.create(provider)
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 500)
    .responseTimeout(Duration.ofMillis(900));
~~~

`pendingAcquireTimeout` caps time spent waiting in the pool, **not** connect timeout. When creating a custom `ConnectionProvider` in an application, manage lifecycle/`dispose()` on context shutdown to avoid leaking event loops/connections. Pool limits and retries should be scoped **per dependency**, rather than sharing one tiny pool across providers with different SLAs.

### 7.2. TLS and DNS Need Separate Budgets

With HTTPS, the TLS handshake occurs **after** TCP connect. A successful TCP connection does not prove TLS certificates, truststores, SNI, or the handshake succeeded. Reactor Netty provides separate SSL provider configuration for handshake timeouts if needed; `SslProvider`/`secure(...)` setup depends on API version.

DNS lookup is also not guaranteed to obey `CONNECT_TIMEOUT_MILLIS`. When hostname resolution stalls, use proper resolver settings/overall deadlines and observability. A test targeting `127.0.0.1` bypasses DNS and **must not** be used to claim DNS timeout policies are verified.

### 7.3. Overall Deadline to Guard Against "Trickle" Responses

~~~java
Mono<PriceQuote> quote = pricingGateway.fetchQuote(sku, correlationId)
    .timeout(Duration.ofSeconds(3));
~~~

`Mono.timeout` here ensures the publisher emits a signal before the deadline at this operator's position. For a `Mono<PriceQuote>` built from the **entire JSON response body**, the success signal arrives only after the body is decoded. However, if a pipeline emits an item early and then waits for completion, do not assume `Mono.timeout` governs work happening **after the first item**; verify publisher structure and cancellation.

**Total budget** is a ceiling across the entire operation, not simply the sum of every timeout. If a user-facing request has a 2-second budget, setting a 5-second response timeout and 3 unbounded retries will not meet the SLA.

## 8. PricingGateway: Return Quotes Only When Bodies Are Complete and Valid

### 8.1. DTO and Contract Validation

~~~java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

@JsonIgnoreProperties(ignoreUnknown = true)
public record PriceQuote(
    String sku,
    Long priceMinorUnits,
    String currency,
    Integer version
) {}

public final class InvalidPricingResponseException
        extends RuntimeException {
    public InvalidPricingResponseException(String message) {
        super(message);
    }
}
~~~

Fields use boxed `Long`/`Integer` so a payload **missing a field** does not silently become `0`. Allowing unknown fields demonstrates forward-compatible schemas; tolerating unknown fields must match the real contract and is not always safe. If a provider alters the unit meaning of `priceMinorUnits` while keeping it a JSON number, the parser still succeeds; validation and version/contract tests must catch that.

### 8.2. Gateway Using Real HTTP Protocol

~~~java
import java.time.Duration;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class PricingGateway {
    private final WebClient client;

    public PricingGateway(WebClient client) {
        this.client = client;
    }

    public Mono<PriceQuote> fetchQuote(
            String sku, String correlationId) {
        return client.get()
            .uri(uri -> uri
                .path("/prices/{sku}")
                .queryParam("currency", "USD")
                .build(sku))
            .accept(MediaType.APPLICATION_JSON)
            .header("X-Correlation-Id", correlationId)
            .retrieve()
            .bodyToMono(PriceQuote.class)
            .switchIfEmpty(Mono.error(
                new InvalidPricingResponseException(
                    "Pricing response body is empty")))
            .map(body -> validate(body, sku))
            // Overall timeout per gateway contract.
            .timeout(Duration.ofSeconds(3));
    }

    private static PriceQuote validate(PriceQuote quote, String sku) {
        if (quote == null ||
            !sku.equals(quote.sku()) ||
            quote.priceMinorUnits() == null ||
            quote.priceMinorUnits() < 0 ||
            !"USD".equals(quote.currency()) ||
            quote.version() == null ||
            quote.version() <= 0) {
            throw new InvalidPricingResponseException(
                "Invalid pricing contract for requested SKU");
        }
        return quote;
    }
}
~~~

**Why not write `onErrorResume(error -> Mono.just(defaultQuote))`?** A socket timeout or JSON decode failure gives zero evidence that the product price is 0 or an old quote remains valid. Any fallback requires explicit source, data age, currency, version, and policy; arbitrary defaults can create mispriced orders.

**Why not call `subscribe()` inside the gateway?** The gateway must return a publisher so callers/tests can observe `onNext`, `onComplete`, or `onError`. Detached subscriptions sever lifetime/exceptions from the request and break transaction boundaries.

### 8.3. Distinguishing Common Exceptions

With `retrieve()`, a **complete HTTP 503** usually becomes `WebClientResponseException`, exposing status and error body. Errors prior to a complete response are often wrapped in `WebClientRequestException`, hiding `ConnectTimeoutException`, `ReadTimeoutException`, `PrematureCloseException`, SSL, or I/O errors depending on version and phase.

`Mono.timeout` emits a Reactor/Java `TimeoutException` when the deadline expires, which differs from a Netty read timeout. JSON decoding emits `DecodingException` or codec wrappers.

**Never write tests asserting exception message substrings** or insisting on an exact Netty exception class of a specific version when business requirements only need `PRICING_UNAVAILABLE`. Only dedicated infrastructure tests should assert root causes in the cause chain matching the exact phase.

## 9. HTTP Stub Running on a Real Socket with MockWebServer

OkHttp's MockWebServer is a straightforward choice for **consumer integration tests**: it accepts real TCP connections, reads real HTTP requests, and controls statuses, header delays, body delays, or abnormal socket closures.

Illustrative Gradle dependencies:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'io.projectreactor:reactor-test'
    testImplementation 'com.squareup.okhttp3:mockwebserver'
}
~~~

MockWebServer, Kotlin/OkHttp versions, and `MockResponse`/`SocketPolicy` APIs must be aligned via dependency management. Examples below use the **MockWebServer 4.x API in package `okhttp3.mockwebserver`**; newer versions may change packages or APIs. The focus is fault-injection design, not byte-for-byte source compatibility across major versions.

### 9.1. Setting Up the Gateway in the JUnit Test Thread

~~~java
import java.io.IOException;
import java.util.concurrent.TimeUnit;

import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;

class PricingGatewayHttpIT {
    private MockWebServer provider;
    private PricingGateway gateway;

    @BeforeEach
    void startProvider() throws IOException {
        provider = new MockWebServer();
        provider.start();
        gateway = new PricingGateway(
            PricingHttpClientFactory.create(
                provider.url("/").toString()));
    }

    @AfterEach
    void stopProvider() throws IOException {
        provider.shutdown();
    }

    // @Test methods are shown in the following sections.
}
~~~

Instantiating the gateway directly in this small example **does not test Spring DI/proxies**, though it exercises **real WebClient, TCP sockets, HTTP response/framing, and Jackson decoding**. To test the same gateway under Spring injection and application transactions, use `@SpringBootTest` as shown later. Never label this test full application integration when controllers/services/repositories are not initialized.

### 9.2. Successful HTTP: Oracles for Request and Payload

~~~java
@Test
void completeResponseIsDecodedAndValidated() throws Exception {
    provider.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setBody("""
            {"sku":"BOOK-73","priceMinorUnits":1995,
             "currency":"USD","version":12}
            """));

    StepVerifier.create(
            gateway.fetchQuote("BOOK-73", "it-corr-1"))
        .assertNext(quote -> {
            assertThat(quote.sku()).isEqualTo("BOOK-73");
            assertThat(quote.priceMinorUnits()).isEqualTo(1995L);
            assertThat(quote.currency()).isEqualTo("USD");
            assertThat(quote.version()).isEqualTo(12);
        })
        .verifyComplete();

    RecordedRequest request =
        provider.takeRequest(2, TimeUnit.SECONDS);
    assertThat(request).isNotNull();
    assertThat(request.getMethod()).isEqualTo("GET");
    assertThat(request.getPath())
        .isEqualTo("/prices/BOOK-73?currency=USD");
    assertThat(request.getHeader("X-Correlation-Id"))
        .isEqualTo("it-corr-1");
}
~~~

To place this `@Test` inside `PricingGatewayHttpIT`, import `MockResponse`, `StepVerifier`, `assertThat`, and the JUnit/HTTP classes noted earlier. If adding custom error mapping, also check required provider headers, body size limits, and status contracts.

### 9.3. Result Assertions Must Wait for Publisher Completion

With WebClient/reactive, creating `Mono<PriceQuote>` **does not send the request**. `StepVerifier.verifyComplete()` subscribes and observes completion. Never do only:

~~~java
Mono<PriceQuote> pending =
    gateway.fetchQuote("BOOK-73", "it-corr");
assertThat(pending).isNotNull(); // Does NOT prove HTTP ran.
~~~

With imperative REST clients (`RestClient`/`RestTemplate`), calls normally execute at invocation time, yet you still must read the full response body and verify status/contract. Timeout behavior cannot be inferred from API method names alone; verify against the implementation.

## 10. JUnit: Connected, Yet Server Delays Sending the Response

Inside `PricingGatewayHttpIT`, simulate a server accepting the request and then delaying status/headers beyond Reactor Netty's response timeout:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.test.StepVerifier;

@Test
void headersArriveTooLateSoGatewayFails() throws Exception {
    provider.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeadersDelay(2, TimeUnit.SECONDS)
        .setHeader("Content-Type", "application/json")
        .setBody("""
            {"sku":"BOOK-73","priceMinorUnits":1995,
             "currency":"USD","version":12}
            """));

    StepVerifier.create(
            gateway.fetchQuote("BOOK-73", "it-delay-headers"))
        .expectErrorSatisfies(error -> {
            // No valid HTTP status arrived before timeout.
            assertThat(error).isNotNull();
            assertThat(error)
                .isNotInstanceOf(WebClientResponseException.class);
        })
        .verify(Duration.ofSeconds(5));

    var req = provider.takeRequest(2, TimeUnit.SECONDS);
    assertThat(req).isNotNull();
    assertThat(req.getPath())
        .isEqualTo("/prices/BOOK-73?currency=USD");
}
~~~

What this proves:

1. MockWebServer received the HTTP request over a **real TCP socket**.
2. The connection succeeded; the delay occurred on **response headers**, not connect.
3. The publisher emitted an error instead of turning into a successful `PriceQuote`.
4. The test has a finite deadline without manual `Thread.sleep`.

**Reliability note:** the example sets a 2-second header delay, 900 ms response timeout, and 3-second overall timeout. Under heavy CI load, scheduling noise might trigger a different timeout layer before the server sends headers; for phase-specific tests, inspect the Netty cause chain/instrumentation. This is a **response delay** test, not proof of `CONNECT_TIMEOUT_MILLIS`.

### 10.1. Body Arriving Late After Headers

~~~java
@Test
void bodyStartsTooLateAfterSuccessfulHeaders() {
    provider.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setBodyDelay(2, TimeUnit.SECONDS)
        .setBody("""
            {"sku":"BOOK-73","priceMinorUnits":1995,
             "currency":"USD","version":12}
            """));

    StepVerifier.create(
            gateway.fetchQuote("BOOK-73", "it-delay-body"))
        .expectErrorSatisfies(error -> {
            assertThat(error).isNotNull();
            // Avoid pitfall: receiving HTTP 200 headers
            // does not guarantee the body completed.
        })
        .verify(Duration.ofSeconds(5));
}
~~~

Here the server began the response with `200` but delayed the body. Because the gateway uses `bodyToMono(PriceQuote.class)`, it cannot emit a valid quote while the body stalls. The test avoids depending on Netty's exact exception wrapper, though proving **specifically read-idle timeout** rather than overall timeout requires widening configuration margins and inspecting root causes/Netty metrics.

### 10.2. One Byte Every Few Dozen Milliseconds: Overall Deadline Is Still Needed

A server can trickle tiny amounts of data regularly to avoid looking **idle**:

~~~java
String largeJson =
    "{\"sku\":\"BOOK-73\",\"priceMinorUnits\":1995," +
    "\"currency\":\"USD\",\"version\":12," +
    "\"padding\":\"" + "x".repeat(800) + "\"}";

provider.enqueue(new MockResponse()
    .setResponseCode(200)
    .setHeader("Content-Type", "application/json")
    .setBody(largeJson)
    .throttleBody(1, 80, TimeUnit.MILLISECONDS));
~~~

Here the body is long and drips at 1 byte per 80 ms. If the client timeout only monitors **silence between reads**, steady bytes bypass read-idle timeout even though the full body takes far too long. Because the gateway enforces an overall `timeout(Duration.ofSeconds(3))`, it cancels before the body finishes. A complete test needs `StepVerifier` with a verify timeout, socket cleanup, and confirmation **no successful PriceQuote was emitted**.

**Never treat byte-level throttling as a deterministic clock:** how MockWebServer splits frames, TCP buffering, and event-loop scheduling vary across OSes. When testing deadlines, make the payload large enough that theoretical total time far exceeds the deadline and observe signal type (deadline vs. socket error) rather than comparing exact milliseconds.

## 11. JUnit: HTTP 200 Cut Off Mid-Body

For a complete response, Jackson needs enough data to parse the object. When a body is cut off mid-stream, never rely solely on `200` to proceed with payment.

### 11.1. Fault Injection with SocketPolicy

~~~java
import okhttp3.mockwebserver.SocketPolicy;

@Test
void prematureCloseDuringBodyMustNotProduceAValidQuote() {
    // Put critical fields first, add long padding after
    // to simulate a seemingly valid response before cut-off.
    String body =
        "{\"sku\":\"BOOK-73\",\"priceMinorUnits\":1995," +
        "\"currency\":\"USD\",\"version\":12," +
        "\"padding\":\"" + "x".repeat(1000) + "\"}";

    provider.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setBody(body)
        .setSocketPolicy(
            SocketPolicy.DISCONNECT_DURING_RESPONSE_BODY));

    StepVerifier.create(
            gateway.fetchQuote("BOOK-73", "it-truncated"))
        .expectErrorSatisfies(error -> {
            assertThat(error).isNotNull();
            // May be transport premature close or decode error
            // depending on framing/driver and exact disconnect point.
        })
        .verify(Duration.ofSeconds(5));
}
~~~

In MockWebServer 4.x, `setBody(body)` configures framing/length; `DISCONNECT_DURING_RESPONSE_BODY` forces closure mid-body. Exception types vary across HTTP codecs and Reactor Netty versions. What matters is that the gateway **never emits a successful QuoteResponse** from partial content.

**Test quality note:** to prove exact protocol-framing errors, use a test HTTP server that can send raw bytes or mismatched `Content-Length`, record actual bytes sent by the server, and inspect root causes. `SocketPolicy` is useful fault injection, yet does not cover every HTTP/1.1, HTTP/2, or TLS truncation failure mode.

### 11.2. Complete Framing with Malformed JSON

~~~java
@Test
void completeHttpResponseWithMalformedJsonFailsDecode() {
    provider.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setBody(
            "{\"sku\":\"BOOK-73\",\"priceMinorUnits\":"));

    StepVerifier.create(
            gateway.fetchQuote("BOOK-73", "it-malformed-json"))
        .expectErrorSatisfies(error -> {
            assertThat(error).isNotNull();
            // HTTP framing completed; JSON decode failed.
        })
        .verify(Duration.ofSeconds(5));
}
~~~

Do not classify this case as a **response timeout**. It is an **invalid payload** at the codec layer. When the app maps this to API `502 Bad Gateway` or `PRICING_BAD_RESPONSE`, tests at the HTTP boundary must assert the exact mapping and verify no order is saved.

### 11.3. Parseable JSON Missing a Contract Field

~~~java
@Test
void structurallyValidJsonMissingCurrencyIsRejected() {
    provider.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setBody("""
            {"sku":"BOOK-73","priceMinorUnits":1995,"version":12}
            """));

    StepVerifier.create(
            gateway.fetchQuote("BOOK-73", "it-missing-currency"))
        .expectError(InvalidPricingResponseException.class)
        .verify(Duration.ofSeconds(5));
}
~~~

This differs from malformed JSON and socket closure: Jackson constructs `PriceQuote(currency = null)`, which `validate` rejects. This illustrates where integration tests must verify **data semantics**, not merely that the parser "did not throw."

### 11.4. HTTP `200` Is Not Sufficient Proof of Completion

With streaming HTTP clients (`Flux<DataBuffer>` or streaming responses), if code eagerly calls `take(1)` or cancels after the first chunk, it sees initial bytes without **proving the response completed**. When business logic requires the whole JSON object, use a decoder that consumes the entire payload, verifies `onComplete`, and validates the DTO; never build an order from a fragment.

## 12. JUnit: HTTP Status `503` Differs from Transport Errors

~~~java
import org.springframework.web.reactive.function.client
    .WebClientResponseException;

@Test
void http503IsARealResponseNotATcpTimeout() {
    provider.enqueue(new MockResponse()
        .setResponseCode(503)
        .setHeader("Content-Type", "application/problem+json")
        .setBody("""
            {"type":"about:blank",
             "title":"Pricing unavailable",
             "status":503}
            """));

    StepVerifier.create(
            gateway.fetchQuote("BOOK-73", "it-503"))
        .expectErrorSatisfies(error -> {
            assertThat(error)
                .isInstanceOf(WebClientResponseException.class);
            var responseError =
                (WebClientResponseException) error;
            assertThat(responseError.getStatusCode().value())
                .isEqualTo(503);
        })
        .verify(Duration.ofSeconds(5));
}
~~~

An `HTTP 504 Gateway Timeout` is stubbed similarly via `setResponseCode(504)`. Given a complete HTTP response, the app can inspect `Retry-After`, response body, or status to classify the failure. On a **TCP connection timeout**, there is no HTTP status to inspect; fabricating a fake `WebClientResponseException(504)` to test timeouts is wrong.

### 12.1. When HTTP Status Is `200` Yet Downstream Fails

If our API receives `200` from Pricing Provider and then fails to insert the order due to a unique/FK violation, the fault lies in the application's **database transaction**, not the HTTP client. Conversely, a `503` received **after** sending a remote payment POST can come from an operation that already committed remotely; never conclude from `503` that the side effect definitely did not occur.

### 12.2. `Retry-After` and 429 Require Their Own Contract

`429 Too Many Requests` may carry `Retry-After` as delay-seconds or an HTTP-date; if retries are enabled, the client must enforce parsing and budgets per policy. An excessively large delay does not mean callers may wait indefinitely. Tests must check:

- Maximum retry count?
- Does total request timeout include backoff?
- Are connections/threads/DB transactions held while waiting?
- Are rate-limit errors distinguished from invalid payloads and unauthorized failures?
- Is an idempotency key sent when the request has side effects?

## 13. Connection Timeout: Testing the Right Phase Without Swapping Scenarios

### 13.1. Connection Refused Is Not Connect Timeout

When sending a TCP SYN to a **closed localhost port**, the OS normally returns an immediate RST: that is **connection refused**. There is no wait up to `CONNECT_TIMEOUT_MILLIS`, so tests that "grab an unused port, connect, and expect a timeout" are usually invalid.

If a hostname fails DNS resolution, the client may get `UnknownHostException` before reaching TCP connect. If a TLS certificate is invalid, TCP connect succeeded and SSL handshake failed. Accurate classification prevents tests from passing for the wrong failure mode.

| Fault setup | Likely outcome | Verifies TCP connect timeout? |
|---|---|---|
| Localhost port with no listener | `Connection refused` | **No**, typically fails immediately |
| Unresolvable hostname | DNS failure | **No** |
| Server accepts TCP but sends no HTTP status | Response/read timeout | **No** |
| Server delays body after headers | Response read-idle/overall timeout | **No** |
| Server sends `HTTP 504` | `WebClientResponseException` with status | **No** |
| Firewall/controlled network silently drops SYN | TCP connect may time out | **Possibly**, if new connection and controlled setup |

### 13.2. How to Create a Controlled Connect Timeout

An integration test for **TCP connect timeout** requires a network environment capable of creating a **blackhole** during new connection setup: e.g., a network fault proxy/namespace/container networking rule that drops TCP SYN packets without sending RST. Conditions:

1. The client opens a **new connection**, not reusing an existing keep-alive connection.
2. DNS resolves stably beforehand (or uses an intentionally selected address) so DNS is not measured instead of TCP.
3. Drop packets in the **SYN/connect phase**, not merely blocking the response after socket accept.
4. The timeout duration matches the connect policy; verify root cause or metrics enough to prove it.
5. Fault injection cleans up properly without breaking Docker networking for the rest of the suite.

Avoid using a "guaranteed-unresponsive" public Internet IP as a standard test across laptops/CI. Routing, firewalls, VPNs, transparent proxies, and NAT may immediately return `Network unreachable`/RST or change behavior unpredictably. For a learning module lacking dedicated network-fault infrastructure, separate **unit/config tests of the connect timeout option** from **transport integration tests for refused/response timeout**, and document that TCP connect timeout was not proven end-to-end.

### 13.3. Distinguishing Connection Pool Acquire Timeout

When a pool's connections are all leased, a new request can fail **before even attempting TCP connect**. To test this:

- Use a dedicated client/pool with a small fixed `maxConnections`.
- Hold one request open long enough to occupy the connection using a controlled stub.
- Have another request wait for the pool with a short `pendingAcquireTimeout`.
- Assert the root cause/counter belongs to **pool acquire**, never mislabeled as connect timeout.
- Use barriers and deadlines instead of sleeps; clean up all subscriptions/sockets.

If Spring WebClient reports a connection timeout while the pool acquire queue is actually saturated, raising `CONNECT_TIMEOUT_MILLIS` will not fix it.

### 13.4. TLS Handshake Needs Its Own Test

An HTTPS test can spin up a server with a self-signed certificate or stalled handshake, yet certificate validation errors are not handshake timeouts. Configure a valid test truststore, then intentionally stall or reject the handshake at the exact phase if that is the goal. **Never disable certificate validation in production to make tests easier to run.** For plain `http://127.0.0.1` stub tests, explicitly note no TLS evidence is provided.

## 14. Integration Test: API → HTTP Dependency → Real PostgreSQL

Tests in sections 9–13 verify the HTTP gateway. To verify business impact, place the gateway inside a **Spring-managed application flow** and inspect actual PostgreSQL rows after the request finishes.

### 14.1. Contract of an Illustrative Synchronous Flow

Suppose a **Spring MVC** application has:

1. `POST /orders` receiving `requestKey` and `sku`.
2. `CheckoutCoordinator` calling `PricingGateway` over the HTTP stub before opening a database transaction.
3. On a complete/valid quote, coordinator calling `TransactionalOrderWriter` — a **separate `@Transactional` bean** — to write order/outbox in one transaction.
4. On pricing timeout/truncated/malformed response, coordinator returns an error per API contract; writer is never called, leaving zero order/outbox rows.
5. If DB insert of order/outbox fails, writer's transaction rolls back both rows; the HTTP provider GET had no side effects needing rollback.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant MVC as Spring MVC
    participant P as PricingGateway
    participant M as HTTP MockWebServer
    participant W as TransactionalOrderWriter
    participant DB as PostgreSQL
    C->>MVC: POST /orders
    MVC->>P: fetchQuote(sku)
    P->>M: GET /prices/SKU
    alt Complete and valid response
        M-->>P: 200 + PriceQuote
        P-->>MVC: Validated quote
        MVC->>W: persist order+outbox
        W->>DB: BEGIN + INSERTs + COMMIT
        W-->>MVC: orderId
        MVC-->>C: HTTP 201
    else Timeout, partial, or invalid payload
        M--xP: Transport/decoder failure
        P--xMVC: Pricing failure
        MVC-->>C: HTTP error per contract
        Note over DB: No INSERT order/outbox
    end
~~~

A WebFlux service should never copy `block()` calls from the MVC example onto a Netty event loop. With WebFlux, **compose `Mono`/`Flux` through to the controller**, use R2DBC, or offload blocking work to an appropriate scheduler. The analysis of timeouts/partial payloads and post-commit oracles still holds, though transaction contexts differ from JDBC thread-bound ones.

### 14.2. Illustrative PostgreSQL Migration

~~~sql
create table checkout_orders (
    id uuid primary key,
    request_key varchar(120) not null unique,
    sku varchar(120) not null,
    price_minor_units bigint not null
        check (price_minor_units >= 0),
    currency varchar(3) not null,
    pricing_version integer not null
);

create table checkout_outbox (
    id uuid primary key,
    order_id uuid not null references checkout_orders(id),
    event_type varchar(100) not null,
    correlation_id varchar(120) not null
);
~~~

This schema serves the lesson rather than reflecting a specific repository. In a real app, migrations and domain models must align accordingly; if inventory/customer foreign keys exist, seed parent rows in fixtures and clean up in proper FK order.

### 14.3. Writer Bean Isolating the Transaction

~~~java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TransactionalOrderWriter {
    private final JdbcTemplate jdbc;

    public TransactionalOrderWriter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public UUID persist(String requestKey, PriceQuote quote) {
        UUID orderId = UUID.randomUUID();

        jdbc.update(
            "insert into checkout_orders(" +
            "id, request_key, sku, price_minor_units, " +
            "currency, pricing_version) values (?, ?, ?, ?, ?, ?)",
            orderId,
            requestKey,
            quote.sku(),
            quote.priceMinorUnits(),
            quote.currency(),
            quote.version());

        jdbc.update(
            "insert into checkout_outbox(" +
            "id, order_id, event_type, correlation_id) " +
            "values (?, ?, ?, ?)",
            UUID.randomUUID(),
            orderId,
            "OrderCreated",
            requestKey);

        return orderId;
    }
}
~~~

`TransactionalOrderWriter` is injected into the coordinator as a **Spring bean**, not instantiated with `new`. Constructing it manually bypasses proxy-mode `@Transactional`; a first insert could commit while a second fails without atomic rollback. A separate test should trigger a SQL failure after inserting the order and assert neither order nor outbox row remains to prove atomicity.

### 14.4. Orchestrating HTTP Before the Transaction

~~~java
import java.time.Duration;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class CheckoutCoordinator {
    private final PricingGateway pricing;
    private final TransactionalOrderWriter writer;

    public CheckoutCoordinator(
            PricingGateway pricing,
            TransactionalOrderWriter writer) {
        this.pricing = pricing;
        this.writer = writer;
    }

    public UUID place(String requestKey, String sku) {
        final PriceQuote quote;
        try {
            // Appropriate only on Spring MVC/blocking request threads;
            // never block a Netty event loop.
            quote = pricing.fetchQuote(sku, requestKey)
                .block(Duration.ofSeconds(4));
        } catch (RuntimeException ex) {
            throw new PricingDependencyException(
                "Pricing quote unavailable or invalid", ex);
        }

        if (quote == null) {
            throw new PricingDependencyException(
                "No pricing quote", null);
        }
        return writer.persist(requestKey, quote);
    }
}

class PricingDependencyException extends RuntimeException {
    PricingDependencyException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

This is an **illustrative MVC application skeleton**. It maps multiple pricing errors into one domain exception to keep the API–DB lesson focused; in production, classify HTTP `404`, `429`, `503`, connect/response timeouts, incomplete bodies, and contract violations per distinct policies. Preserve `cause` for internal diagnostics without leaking socket details into HTTP responses.

The `block(Duration.ofSeconds(4))` budget at the MVC boundary is a defensive outer cap; the gateway already sets `Mono.timeout(3s)`. Do not configure conflicting timeouts that expire callers prematurely or tie up servlet threads too long. High-throughput apps may prefer end-to-end WebFlux or properly bounded MVC clients with concurrency limits.

### 14.5. Illustrative Controller and Error Mapping

~~~java
import java.util.Map;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

record CheckoutRequest(String requestKey, String sku) {}
record CheckoutResponse(UUID orderId) {}

@RestController
@RequestMapping("/orders")
class CheckoutController {
    private final CheckoutCoordinator checkout;

    CheckoutController(CheckoutCoordinator checkout) {
        this.checkout = checkout;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    CheckoutResponse create(@RequestBody CheckoutRequest request) {
        return new CheckoutResponse(
            checkout.place(request.requestKey(), request.sku()));
    }
}

@RestControllerAdvice
class CheckoutErrors {
    @ExceptionHandler(PricingDependencyException.class)
    @ResponseStatus(HttpStatus.SERVICE_UNAVAILABLE)
    Map<String, String> pricingFailure(
            PricingDependencyException error) {
        return Map.of("code", "PRICING_UNAVAILABLE");
    }
}
~~~

Mapping all pricing failures to `503` is a **simplified contract for practice**. When implementing for real, give invalid JSON/schema errors `BAD_UPSTREAM_RESPONSE`/`502` if contracted, map provider `404` to missing SKU, and apply rate-limit policy for `429`. Avoid one-size-fits-all mappers when they hide business risks.

### 14.6. Starting PostgreSQL Testcontainers via Service Connection

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
class PgCheckoutITConfig {
    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
~~~

This example assumes Spring Boot **3.1+** with `spring-boot-testcontainers`, the PostgreSQL JDBC driver, and executed migrations. Older versions lack `@ServiceConnection`; use `@DynamicPropertySource` with properly managed Testcontainers lifecycle.

### 14.7. Spring-Managed HTTP Stub Sharing ApplicationContext Lifecycle

~~~java
import okhttp3.mockwebserver.MockWebServer;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

@TestConfiguration(proxyBeanMethods = false)
class PricingStubITConfig {

    @Bean(initMethod = "start", destroyMethod = "shutdown")
    MockWebServer pricingStub() {
        return new MockWebServer();
    }

    @Bean(name = "pricingGatewayForIntegrationTests")
    @Primary
    PricingGateway pricingGatewayForIt(MockWebServer pricingStub) {
        return new PricingGateway(
            PricingHttpClientFactory.create(
                pricingStub.url("/").toString()));
    }
}
~~~

Here `@Primary` injects a **real `PricingGateway` using real WebClient and HTTP sockets** into the coordinator, replacing only the **external Pricing Provider** with a stub. If the application already defines a production `PricingGateway` bean, give the test bean a distinct name to avoid unintentional name overriding, and ensure qualifiers/injection allow selecting the test bean. Another approach keeps the production gateway bean and overrides **only the base URL** via `@DynamicPropertySource`, explicitly coordinating server startup and Spring TestContext cache lifecycle.

Managing `MockWebServer` as a Spring bean with context-aligned init/destroy reduces "static server stopped while datasource/context stayed cached" errors across test classes. Never treat this as license to share **queued HTTP responses** casually across test methods: each scenario must manage its own request/response, verify request counts, and clean up stub state.

### 14.8. JUnit Verifying Timeout and Zero Committed Data

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import java.util.UUID;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.SocketPolicy;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
@Import({PgCheckoutITConfig.class, PricingStubITConfig.class})
class CheckoutPricingFailureIT {

    @Autowired MockMvc mvc;
    @Autowired MockWebServer pricingStub;
    @Autowired JdbcTemplate jdbc;

    private long ordersFor(String requestKey) {
        return jdbc.queryForObject(
            "select count(*) from checkout_orders " +
            "where request_key = ?",
            Long.class, requestKey);
    }

    private long outboxFor(String requestKey) {
        return jdbc.queryForObject(
            "select count(*) from checkout_outbox " +
            "where correlation_id = ?",
            Long.class, requestKey);
    }

    private void submit(String key, String sku) throws Exception {
        String request = """
            {"requestKey":"%s","sku":"%s"}
            """.formatted(key, sku);

        mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(request))
            .andExpect(status().isServiceUnavailable())
            .andExpect(jsonPath("$.code")
                .value("PRICING_UNAVAILABLE"));
    }

    @Test
    void responseTimeoutDoesNotCommitOrderOrOutbox()
            throws Exception {
        String key = "it-timeout-" + UUID.randomUUID();
        pricingStub.enqueue(new MockResponse()
            .setResponseCode(200)
            .setHeadersDelay(2, TimeUnit.SECONDS)
            .setBody(
                "{\"sku\":\"BOOK-73\"," +
                "\"priceMinorUnits\":1995," +
                "\"currency\":\"USD\",\"version\":12}"));

        assertThat(ordersFor(key)).isZero();
        assertThat(outboxFor(key)).isZero();

        // When provider times out, coordinator MUST NOT call DB writer.
        submit(key, "BOOK-73");

        assertThat(ordersFor(key)).isZero();
        assertThat(outboxFor(key)).isZero();
        assertThat(pricingStub.takeRequest(2, TimeUnit.SECONDS))
            .isNotNull();
    }

    @Test
    void truncatedBodyDoesNotCommitOrderOrOutbox()
            throws Exception {
        String key = "it-truncated-" + UUID.randomUUID();
        String body =
            "{\"sku\":\"BOOK-73\"," +
            "\"priceMinorUnits\":1995," +
            "\"currency\":\"USD\",\"version\":12," +
            "\"padding\":\"" + "x".repeat(800) + "\"}";

        pricingStub.enqueue(new MockResponse()
            .setResponseCode(200)
            .setHeader("Content-Type", "application/json")
            .setBody(body)
            .setSocketPolicy(
                SocketPolicy.DISCONNECT_DURING_RESPONSE_BODY));

        submit(key, "BOOK-73");

        // Oracle queries committed DB BEFORE any cleanup.
        assertThat(ordersFor(key)).isZero();
        assertThat(outboxFor(key)).isZero();
        assertThat(pricingStub.takeRequest(2, TimeUnit.SECONDS))
            .isNotNull();
    }
}
~~~

**Example limitations:** this is a complete illustration of the **designed path**, not a standalone project. It needs Spring Boot component scanning for the beans, table migrations, dependencies, and drivers. If a background Kafka publisher runs, disable or prevent it from consuming/deleting outbox rows during cases that inspect the outbox directly, unless the test scope includes the publisher with its own oracles.

### 14.9. Why Also Test Failures After the DB Transaction Has Started?

The two cases above fail **before** the writer is called, proving the flow does not write order/outbox without a reliable quote. They **do not yet prove** transaction rollback after partial SQL writes.

An additional case should force a failure **after inserting the order but before commit**, such as an intentional constraint violation on outbox insert or fault injection before the writer returns. After the caller receives the error, query `checkout_orders` and `checkout_outbox` by `requestKey`; both must have zero rows. Never use cleanup to manufacture expected post-test state.

If a POST API sends an HTTP call **after** a SQL insert, a timeout does not automatically roll back the transaction unless the exception propagates and triggers rollback rules. Catching the error and returning success can leave the transaction **committed unintentionally**.

### 14.10. HTTP Stub Tests Do Not Guarantee Real Provider Compatibility

MockWebServer controls HTTP protocol/transport and bodies, yet sample responses are test-authored assumptions. To verify the real provider understands paths/headers, TLS, authentication, schemas, and idempotency, run contract tests or appropriate sandbox/provider integrations. Client → stub tests **do not prove** production upstream always behaves like the stub.

## 15. Retrying After Timeouts: Safety Boundaries and Risk of Double Operations

### 15.1. GET and POST Retries Cannot Share One Blanket Policy

| Request | Retryable on transport error? | Mandatory condition |
|---|---|---|
| Pure quote GET | Often worth considering | Truly read-only endpoint, bounded retries, total deadline |
| GET with hidden side effects | Must not retry by default | Provider contract must guarantee idempotency |
| Payment/charge POST | Very high risk on blind retry | Provider supports idempotency keys/reconciliation |
| PUT setting resource at fixed ID | HTTP semantics may be idempotent if server implements properly | Verify conditional/version updates and side effects |
| DELETE by resource ID | Can be idempotent on final state | Distinguish 404/204 outcomes and event/audit side effects |
| POST with `Idempotency-Key` | Retryable per provider contract | Same key + equivalent semantic request; verify real dedup |

Never infer safety solely from HTTP method while ignoring real contracts: some APIs trigger actions via GET, and some POSTs explicitly design idempotency. Retry policies must rest on **actual side effects and contracts**, not status codes alone.

### 15.2. Remote Processed the Request, Yet Response Timed Out

~~~mermaid
sequenceDiagram
    participant O as Order Service
    participant P as Payment Provider
    participant DB as Payment DB
    O->>P: POST /charges, Idempotency-Key=K
    P->>DB: COMMIT charge K
    P-->>O: Response body delayed/lost
    Note over O: Response timeout, outcome unknown
    O->>P: Retry POST with same K
    P->>DB: Lookup existing result by K
    P-->>O: Same charge outcome
~~~

If the provider **does not** support deduplication, the second request can create a second charge. For Payment Services, after a timeout choose one of these contracted strategies:

- Retry with the **same idempotency key** and equivalent payload.
- Query status by key/operation ID before retrying creation.
- Move to `UNKNOWN/PENDING_RECONCILIATION` and synchronize via callback/webhook.
- Use compensation only when designed and verified to undo the side effect.

**Never** interpret a response timeout as "payment did not happen" and fire a fresh request with a new key. Likewise, rolling back Order Service's PostgreSQL transaction **never cancels** a committed remote payment.

### 15.3. Idempotency Suites Must Check Provider-Side State

An HTTP stub simply returning two identical queued responses **does not prove the provider deduplicates**. To test real idempotency, use a stateful fake provider or sandbox/provider integration:

~~~gherkin
Scenario: Charge committed at provider but client lost the response
  Given Payment Provider has no charge for key K
  When Order Service sends POST /charges with key K
    And provider commits exactly one charge
    And response is cut off before client finishes reading
    And Order Service retries with the same K
  Then provider has exactly one logical charge for K
    And retry requests carry semantically identical payloads
    And order/payment outcome creates no duplicate side effects
~~~

The final observation point must be **counting committed charges at the provider** or a stateful fake enforcing the contract. Asserting only that POST was sent twice does not prove idempotency works.

### 15.4. Retries Need Backoff and a Total Budget

Reactor example:

~~~java
import java.time.Duration;
import reactor.util.retry.Retry;

Mono<PriceQuote> retried =
    gateway.fetchQuote("BOOK-73", "it-retry")
        .retryWhen(
            Retry.backoff(2, Duration.ofMillis(150))
                .jitter(0.5)
                .filter(this::isRetryablePricingError)
        )
        .timeout(Duration.ofSeconds(3));
~~~

`isRetryablePricingError` is an **application-defined policy**; it must separate `429`, `502/503/504`, and selected transport errors from **non-retryable** errors like invalid JSON, wrong currency, invalid credentials, or data validation. This snippet is a skeleton requiring that method. `Retry.backoff(2, ...)` allows at most two retries after the first attempt; backoff delays also consume the total deadline budget.

**Note on operator placement:** `PricingGateway.fetchQuote` in section 8 already sets `timeout(3s)` **per subscription**. A timeout placed **outside the entire retry** in the snippet above bounds the overall operation; never confuse per-attempt timeout with total deadline. When callers impose another HTTP request timeout, the real deadline also depends on outer boundaries and cancellation.

### 15.5. Do Not Retry Data Errors Like Network Errors

Malformed JSON, missing required fields, or `priceMinorUnits < 0` are **provider contract violations**. Immediate retries of the exact same request may only add load; if the provider is mid-rolling deployment with mixed versions, retrying can be a deliberate policy choice, yet it must fail loudly rather than hiding a broken contract.

For `429`, honor `Retry-After` if published and within budget. For `404` non-existent SKU, most products should surface a business error rather than retrying repeatedly. For `401/403`, investigate auth/permissions rather than turning them into fake timeouts.

## 16. Timeout Budget for a Multi-Dependency API Flow

Suppose an API has a 2-second response SLO at a target percentile. An illustrative budget:

~~~text
Total request deadline                    2000 ms
  Connection pool acquire for Pricing      150 ms
  TCP connect for Pricing                  300 ms
  TLS handshake (if HTTPS)                 400 ms
  Response read idle                       500 ms
  Database write + commit                  350 ms
  Margin for application/scheduling        remainder
~~~

These lines are not simple addition: some steps use pooled connections, some timeouts overlap or apply per attempt, and retries add cycles. Real budgets must be measured and **allocated from remaining deadline** at each step.

### 16.1. Two Deadline Traps

**Trap 1 — local timeout exceeds overall deadline.** If the gateway has `responseTimeout=5s` while the reverse proxy aborts at `1s`, the caller never gets the app's intended status, and the app can keep consuming resources if cancellation does not propagate cleanly.

**Trap 2 — total retry time exceeds SLA.** Three attempts with 1-second timeouts and hundreds of milliseconds of backoff exceed a 2-second request budget unless bounded by a total deadline. Avoid stacked retries across layers (*retry amplification*): API gateway, service, and HTTP client all retrying multiplies request counts.

### 16.2. Read Timeout Does Not Limit Body Size

A provider can stream hundreds of megabytes faster than the read-idle timeout. Clients still require **body size limits**, item/stream limits, and decompression policies to prevent OOM. With WebClient/Jackson, configure codec `maxInMemorySize` per contract; responses exceeding the limit must be rejected rather than treated as partial success.

### 16.3. When a Request Is Cancelled

When a caller cancels a WebClient publisher, the client may close the connection/stream and free resources per implementation. That **does not prove the provider stopped processing** or rolled back remote databases. With HTTP/2, cancelling a stream differs from closing the TCP connection; with server buffering, the request body may have arrived completely before cancellation.

If tests must verify cancellation, define clear checkpoints:

- Which publisher received/propagated the cancellation?
- Had the server started processing or committed side effects?
- Is there an event/webhook confirming final state?
- Did the connection/pool return to a usable state for subsequent requests?

## 17. Errors That Must Be Classified Accurately

| Signal | Accurate classification | Test oracle |
|---|---|---|
| `UnknownHostException` before TCP | DNS error | No HTTP response; not recorded as connect timeout |
| TCP connection refused | Immediate connect failure | No status; never claimed to have waited full timeout |
| TCP SYN dropped until deadline | Connection timeout | Proves connect phase/Netty cause in controlled setup |
| TCP succeeded, TLS handshake failed | TLS error | Trust/certificate/handshake phase diagnostics |
| Socket connected, no headers yet | Response timeout | Stub received request, client has no HTTP status |
| `200` headers, silent body | Response body read timeout | No successful `QuoteResponse` |
| `200` headers, truncated body | Partial/protocol failure | No committed order/quote |
| Complete HTTP `504` | HTTP response from gateway | Client observes status 504, no connect timeout exception |
| Complete HTTP `429` | Rate-limit response | `Retry-After` + budget handled properly |
| HTTP `200`, corrupt JSON | Decode/contract failure | Never falls back to default price |
| HTTP `200`, `currency=null` | Semantic contract failure | DTO validated, returns error per contract |
| Pool out of connections | Pool acquire timeout | Counts pending acquisitions; not confused with TCP |
| Remote committed, response lost | Ambiguous outcome | Idempotency/reconciliation, no blind retries |

When classifying, **preserve the cause chain** and markers like "received response headers?", "how many request bytes sent?", and "did request carry an idempotency key?" Never grep for `"timeout"` in exception messages and lump every timeout together.

## 18. Minimum Integration Test Matrix

| Case | Fault injection/input | Real boundary | Then to verify |
|---|---|---|---|
| HTTP-01 | `200` valid JSON | WebClient → HTTP stub | Accurate DTO, exact path/headers |
| HTTP-02 | Server delays headers past read timeout | WebClient → real socket | Request sent, publisher errors; no `QuoteResponse` |
| HTTP-03 | Server delays body after `200` | WebClient → real socket | Rejects incomplete quote |
| HTTP-04 | Trickle body longer than total deadline | WebClient → real socket | Hits deadline, never hangs indefinitely |
| HTTP-05 | Disconnect mid-body with Content-Length | HTTP framing + decoder | Errors; never uses partial object |
| HTTP-06 | `200` malformed JSON | JSON codec | Decode failure, no default quote |
| HTTP-07 | `200` valid JSON missing currency | Contract validation | `InvalidPricingResponseException` |
| HTTP-08 | Complete `503`/`504` | HTTP status handling | Classifies HTTP status, not fake connect timeout |
| HTTP-09 | DNS/connection refused | Transport | Accurate classification, not connect timeout |
| HTTP-10 | Controlled SYN blackhole, fresh connection | TCP connect | Root cause is connect timeout per policy |
| HTTP-11 | Exhausted pool | ConnectionProvider | Bounded pending acquire timeout |
| HTTP-12 | Pricing timeout during order creation | API → stub → PostgreSQL | HTTP error; zero committed order/outbox |
| HTTP-13 | Truncated pricing body during order creation | API → stub → PostgreSQL | HTTP error; zero committed order/outbox |
| HTTP-14 | SQL failure after order insert | Spring transaction → PostgreSQL | Atomic rollback of order + outbox |
| HTTP-15 | Payment POST committed, response lost | Stateful provider/sandbox | Retry with same idempotency key, single side effect |
| HTTP-16 | 429 + `Retry-After` | Retry policy + stub | Bounded retry, accurate header and deadline |
| HTTP-17 | Stream exceeding body size limit | HTTP codec | Controlled failure, no OOM |
| HTTP-18 | Concurrent requests/tests | Pool + stub + DB fixture | No cross-test responses or mixed request IDs |

Split cases by goal instead of booting PostgreSQL/Kafka for every test. MockWebServer HTTP client integration tests usually **do not need Docker**; API–DB integration tests need PostgreSQL Testcontainers. DNS/TCP SYN blackhole cases must run in controlled network-fault infrastructure rather than becoming flaky mandatory tests on every laptop.

## 19. Diagnosing an HTTP Failure in CI

### 19.1. Information to Collect

A useful log/trace for an outbound call includes:

~~~text
correlationId=it-...
dependency=pricing
method=GET
uriTemplate=/prices/{sku}
requestKey=...
attempt=1
connectionReused=true/false
phase=waiting_response_headers
elapsedMs=...
configuredConnectTimeoutMs=...
configuredResponseTimeoutMs=...
totalDeadlineMs=...
httpStatus=(none)
exceptionClass=...
rootCauseClass=...
outcome=PRICING_UNAVAILABLE
~~~

This is a **desired diagnostic template**, not default WebClient output. If exact `phase` cannot be instrumented, never log a guessed value as if confirmed by the driver. Start with request IDs, connection pool metrics, and cause chains, extending instrumentation according to library capabilities.

**Data safety:** never log access tokens, `Authorization`, full payment request bodies, or PII merely to debug timeouts. URI logs should use templates or strip secret query params. Never allow arbitrary user-supplied URLs as external HTTP destinations without SSRF guards; provider base URLs must come from controlled config and allowlists.

### 19.2. Ordered Triage Playbook

~~~mermaid
flowchart TD
    A[HTTP integration test fails] --> B{Did MockWebServer receive request?}
    B -->|No| C[Check URI, DNS, pool acquire, TCP connect, unsubscribed client]
    B -->|Yes| D{Were HTTP status/headers received?}
    D -->|No| E[Check header delay, response timeout, server handler]
    D -->|Yes| F{Did body complete per framing?}
    F -->|No| G[Premature close, chunked, read timeout, total deadline]
    F -->|Yes| H{Did body parse and validate?}
    H -->|No| I[Codec/schema/currency/version/missing field]
    H -->|Yes| J{Did order and outbox commit right?}
    J -->|No| K[Transaction manager, DB constraints, rollback rules]
    J -->|Yes| L[Check retry/idempotency and consumer if in scope]
~~~

Do not conclude "HTTP client timeout" when JUnit simply reports `Future.get`/test-level timeout: the test may have hung on a PostgreSQL lock, exhausted thread pool, or unready Docker container. Match the **exact point** where time was spent.

### 19.3. Symptoms and Investigation Directions

| Symptom | Likely cause | Check next |
|---|---|---|
| No request in stub | Client did not subscribe, wrong base URL, DNS/connect/pool fail | Client configuration, connection metrics, trace |
| Stub received request, no response seen | Header delay / server stall | Response timeout phase, stub enqueued properly |
| HTTP `200` seen, `bodyToMono` still fails | Truncated body, malformed JSON, codec/data buffer limit | Socket policy, framing, decode exception |
| Timeouts under load, fine normally | Pool exhaustion, thread starvation, GC pause | Pending acquire, event loop, server latency |
| Fails after second retry | Retry budget/backoff mismatched with contract | Attempts, `Retry-After`, total deadline |
| HTTP `503` yet DB has row | Commit occurred at different boundary or client only lost response | Query by `requestKey`, idempotency/reconcile |
| Passes standalone, fails in CI | Tight time budgets, Docker resource starvation, stopped static server | Isolation, context lifecycle, stable fault injection |
| Repeated `Connection refused` | Stub not started or wrong endpoint | Init order, mapped port, server lifecycle |
| TLS fails while localhost HTTP passes | Test lacks HTTPS/PKI boundary | Sandbox HTTPS/certificate integration |
| Stub JSON test passes, real provider fails | Stub does not reflect real contract | Consumer-driven contract, sandbox/provider tests |

### 19.4. Connection Reuse Changes the Failure Layer

In an HTTP keep-alive pool, a new request can reuse a socket closed by the peer while idle. The caller encounters "premature close BEFORE response" or connection reset despite connect timeouts being set. When testing behavior on a **new connection**, configure the client/pool or network fixture to disallow reuse; when testing stale pooled connections, intentionally reuse and close the connection per plan. Never conflate the two scenarios.

## 20. Keeping Checks Stable in Parallel Execution and CI

### 20.1. Rules for HTTP Stubs

- Each scenario owns its own request ID/correlation ID, its own response queue, or a properly reset mock server.
- Use OS-assigned ports (`MockWebServer.start()`), never hardcoded `localhost:8081` causing port fights.
- With Spring TestContext caching, align server lifetime with context lifetime; avoid stopping a static stub after a class while the application context stays cached.
- When testing retries, enqueue **enough responses for the expected attempts** and assert request count; if the queue runs dry, MockWebServer can hang waiting for the next response.
- Never use `Thread.sleep` to guess when the server received a request; use `takeRequest(timeout)`, latches, events, or condition-based polling.
- For fault-injection delays, keep timeout margins wide enough against scheduling noise without setting infinite test timeouts.
- Always close sockets/servers and release connection resources on completion; preserve diagnostics on failure.

### 20.2. Rules for PostgreSQL Testcontainers

- API–DB tests require a real DB and migrations, never mocking `JdbcTemplate` and claiming rollback was tested.
- Seed committed fixtures before the API request when server threads need to read them.
- Query/clean up by scenario `requestKey`/`orderId`, deleting child outbox rows before parent orders.
- Omit `@Transactional` on JUnit tests when observing service commits and post-commit listeners.
- Never `TRUNCATE` shared tables in parallel JUnit runs; with shared containers, clean up by owner.
- Configure Docker runners explicitly, checking image/network/driver setup and `*IT` test discovery.
- When tables have FKs/business constraints, seed complete fixtures; never drop constraints just to make timeout tests "easier."

### 20.3. Avoid Brittle Verification Indicators

| Weak assertion | Problem | Better oracle |
|---|---|---|
| "Response under 300 ms" | CI scheduler/GC/network jitter | Timeout signal classification and controlled checkpoints |
| "Threw an exception" | Unclear if HTTP 503 or socket error | Check status/cause by phase |
| "Got `HTTP 200` headers" | Body may be truncated | Decode full body and validate contract |
| "Request reached stub" | Unclear if server returned expected response | Verify body/headers and client signals |
| "Repository method not called" (mock) | Does not prove DB state | Real SQL probe after transaction |
| "Order count = 0 after cleanup" | Test may have deleted bugs before asserting | Query DB before teardown |
| "Retried exactly twice" | Provider may have created two charges | Assert idempotent side effect at provider |
| "Total timeout = connect timeout" | Pool/DNS/TLS/read all consume time | Per-phase metrics + total deadline |

### 20.4. Splitting Test Groups by Infrastructure Tier

| Suite | What runs? | Where to place? |
|---|---|---|
| DTO/timeout policy unit | Validation, classifiers, backoff math | Every commit, no Docker |
| HTTP socket integration | WebClient/RestClient + MockWebServer | Standard CI |
| API–DB integration | Spring MVC/WebFlux + stub + PostgreSQL Testcontainers | Docker-enabled CI |
| Network fault integration | Controlled SYN drop, packet loss, TLS interruption | Isolated fault-capable runner/namespace |
| Provider contract/sandbox | Real provider or supported sandbox | Pipeline gated by risk/credentials |
| End-to-end messaging | API, DB, outbox, broker/consumer | Dedicated job with correlation probes |

If an environment lacks Docker, never let mandatory integration suites silently skip and mark the system verified. Separate jobs cleanly and ensure required jobs have suitable infrastructure.

## 21. Hands-On Exercises

### Exercise A — Classify 8 Cases Accurately

Classify each event under **DNS / pool / TCP connect / TLS / HTTP response / read body / contract / total deadline**:

| Symptom | Primary category | Valid HTTP status present? |
|---|---|---|
| Domain fails to resolve | DNS | No |
| Pool at max connections, pending acquire expires | Pool | Not from a new request |
| Closed localhost port immediately returns RST | TCP connect failure (refused) | No |
| SYN to host dropped until connect deadline | TCP connect timeout | No |
| Expired certificate | TLS validation | Not an HTTP status |
| Gateway returns complete `504` | HTTP response | Yes, `504` |
| HTTP `200` then socket drops mid-JSON | Partial response / transport | `200` headers arrived, body incomplete |
| HTTP `200` valid JSON missing currency | Contract validation | Yes, `200` |

**Open question:** can a server sending 1 byte every 100 ms indefinitely bypass a read-idle timeout? **Yes**, if the timeout only caps idle silence between reads; an overall operation deadline is required.

### Exercise B — Fix a Test Misrepresenting Connect Timeout

Given a test:

~~~java
provider.enqueue(new MockResponse()
    .setResponseCode(504)
    .setBody("Gateway Timeout"));

assertThatThrownBy(() -> client.call())
    .hasMessageContaining("timeout");
~~~

Why does this test fail to prove `CONNECT_TIMEOUT_MILLIS`?

**Solution guide:** the stub sent an **HTTP 504 status**, meaning TCP connect and the HTTP exchange worked completely normally. Testing connect timeout requires opening a new connection with a fault preventing the TCP connect phase from finishing; an HTTP stub returning a status cannot substitute. A `504` test should assert status 504 and proper error mapping.

### Exercise C — Preserving Atomicity After a Response Timeout

Given:

~~~text
POST /orders
  → INSERT checkout_orders
  → HTTP POST /payments
  → HTTP response timeout
  → catch exception, return HTTP 503
~~~

Answer:

1. If Order Service's transaction rolls back, is the remote payment guaranteed to roll back?
2. Could an order row remain in the DB if the exception was caught inside the transaction and returned normally?
3. If `POST /payments` is retried, what contract must the provider offer to avoid charging twice?
4. Which PostgreSQL and Payment Provider states must tests observe?
5. If the remote outcome is unknown, what status/reconciliation flow should be used instead of claiming definite failure?

**Hint:** a PostgreSQL transaction does not manage remote payments. A response timeout can occur **after the provider committed**. Use idempotency keys, reconciliation, and a recoverable workflow; check both committed DB state and remote side effects.

### Exercise D — Testing Truncated Responses Without Sleep

Write a JUnit integration test with an HTTP stub:

1. Server returns `200` and `Content-Type: application/json`.
2. Server begins a body containing `sku`, `priceMinorUnits`, `currency`, and `version`.
3. Server drops the connection before framing finishes the body.
4. Client uses `bodyToMono(PriceQuote.class)` with bounded response timeout and overall deadline.
5. Test asserts **no successful `onNext PriceQuote`**.
6. In a separate API–DB test, verify zero order/outbox commits after the failed request.

**Advanced:** compare with a case where HTTP framing completes yet the JSON body is syntactically broken. Both must avoid creating an order, though their causes differ between **transport** and **codec**.

### Exercise E — Designing a Timeout Budget with an Overall Deadline

Suppose an API has an 1,800 ms budget to call Pricing Provider and commit an order. Propose:

- Pool acquire timeout.
- TCP connect timeout.
- TLS handshake timeout.
- Response read timeout and total deadline.
- Retry/backoff counts for quote GET on transient errors.
- Budget reserved for database commit and safety margin.
- Non-retry conditions for invalid payloads, `404`, or business validation failures.

No single set of numbers fits every system. Justify using **p95/p99 latency, failure modes, connection reuse likelihood, and total budget**. Tests must allow margin for CI scheduling and avoid fragile millisecond gaps.

### Exercise F — Designing a CI Test Matrix

Assign the following cases to appropriate suites: invalid JSON, HTTP `503`, response delay, partial chunked body, TCP SYN blackhole, PostgreSQL rollback, payment idempotency, Kafka consumer side effects.

**Solution direction:**

- Invalid JSON/HTTP delay/partial body: HTTP socket integration with fault-injecting stubs.
- PostgreSQL rollback: Spring integration + PostgreSQL Testcontainers.
- TCP SYN blackhole: isolated network-fault runner; never unreliable public IPs.
- Payment idempotency: stateful provider mock enforcing real contract or sandbox/provider integration.
- Kafka consumer: dedicated broker + consumer + downstream DB.

## 22. Checklist Before Accepting Integration Tests

- [ ] Test states clearly whether it targets pool, DNS, TCP connect, TLS, response headers, body read, contract decode, or overall deadline.
- [ ] Publisher/request has a deadline, and all latches/stub probes use finite timeouts.
- [ ] HTTP 503/504 are not conflated with TCP connect timeouts.
- [ ] Connection-refused localhost ports are not treated as proof of SYN timeouts.
- [ ] Team knows whether the client uses Reactor Netty, JDK HttpClient, Apache, OkHttp, or another stack, and understands that version's timeout semantics.
- [ ] Under connection reuse, tests know whether requests used a new socket or a pooled connection.
- [ ] For HTTP `200`, success is recognized only after full body read, decode, and contract validation.
- [ ] Tests cover malformed JSON, missing fields, and truncated bodies—not just status codes.
- [ ] Tests cover slow/trickle responses and total deadlines, separating per-read-idle from end-to-end.
- [ ] Retries apply only to permitted cases with attempt budgets, backoff, and total timeouts.
- [ ] Side-effecting POSTs use idempotency keys/reconciliation and verify actual side effects.
- [ ] Remote errors never fall back silently to default prices or fake valid objects.
- [ ] When DB is in scope, PostgreSQL Testcontainers is used and rows are queried past commit/rollback boundaries.
- [ ] `@Transactional` test wrappers do not mask committed state or after-commit behavior.
- [ ] Fixtures use isolated `requestKey`/correlation IDs without bleed from other tests.
- [ ] HTTP stubs use dynamic ports, match Spring context lifecycle, and leave no stale responses in queues.
- [ ] Fault injection does not break shared servers/containers or the suite's Docker environment.
- [ ] Test logs capture root cause/phase/correlation without exposing tokens, PII, or payment secrets.
- [ ] CI actually executes `*IT` and provides Docker/network runners suited to infrastructure cases.
- [ ] Absolute wall-clock durations in CI are not treated as sole proof of timeout semantics.

## 23. Summary

**Connection timeouts**, **response timeouts**, and **incomplete responses** occur at distinct boundaries. TCP connect timeouts protect establishing new connections; response/read timeouts protect waiting for data on an established connection; overall deadlines bound an entire operation across steps and retries. A complete `HTTP 504` is an **HTTP status**, not a TCP failure. And an `HTTP 200` with a truncated body, invalid JSON, or missing required fields **is not a successful business outcome**.

Reliable integration testing requires phase-accurate fault injection on real HTTP servers/sockets, observing WebClient signals and root causes, and inspecting **committed PostgreSQL state** when operations mutate data. When remote endpoints produce side effects, timeouts never guarantee the remote system rolled back; apply idempotency, retry budgets, and contracted reconciliation. Combining JUnit, Spring TestContext, PostgreSQL Testcontainers, owned fixtures, and clear timeouts/diagnostics builds tests that catch HTTP integration bugs while staying stable in CI.
