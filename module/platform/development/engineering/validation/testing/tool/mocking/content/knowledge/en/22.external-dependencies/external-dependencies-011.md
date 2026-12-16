# Adding Integration or Contract Tests at Boundaries Requiring Verification

Mockito isolates dependencies in Java unit tests very effectively: we stub results from an HTTP client, repository, or message publisher, then test the business logic of the real service. However, **mocks respond only according to the contract assumed by the test author**. They do not prove the adapter actually sends the right request, the serializer produces the right body, the database commits accurately, or the external system still accepts that data.

Therefore, when a boundary carries **real integration risk**, supplement with appropriate evidence:

- **Integration test:** runs multiple real components together, substituting test environments for external dependencies where needed, to verify they communicate properly.
- **Contract test:** verifies the exchange rules agreed upon by *consumer* and *provider*, such as URI, HTTP method, query/headers, status codes, data types, and field semantics.
- **End-to-end test (E2E):** tests a broad flow across real systems or a production-like environment; broader in scope, yet typically slower and harder to diagnose.

These test levels complement one another; they do **not** replace each other mechanically. The goal of this lesson in the **External Dependencies** chapter is to identify **which boundaries still lack evidence after mocking**, add integration or contract tests in the right spots, practice with Java 17 + JUnit Jupiter + Mockito, and avoid suites that are both slow and brittle to refactoring.

## 1. Why Can Mock-Based Unit Tests Still Miss Integration Bugs?

Suppose an application computes shipping fees:

~~~mermaid
flowchart LR
    T["JUnit business test"] --> S["ShippingQuoteService<br/>real SUT"]
    S --> P["RateClient<br/>Java interface"]
    P --> A["HttpRateClient<br/>HTTP adapter"]
    A --> H["HTTP client / network"]
    H --> R["Rate Provider API"]
~~~

A unit test might write:

~~~java
when(rateClient.rateMinorUnits("HCM", 750))
    .thenReturn(25_000L);

ShippingQuote result = service.quote("HCM", 750);

assertEquals(30_000L, result.totalMinorUnits());
~~~

If the packaging fee is `5_000` minor units, this test verifies the addition `25_000 + 5_000 = 30_000`. Yet it **never executes** `HttpRateClient`. All of these bugs can still slip through:

- The adapter sends `/v1/shipping` instead of `/v1/rates`.
- The client uses query `weight=750`, whereas the provider expects `grams=750`.
- The client omits an auth header or uses HTTP `POST` instead of `GET`.
- The provider returns `404`, `429`, or `503`, and the adapter maps the error wrong.
- The response body changes from an integer to JSON, or units switch from cents to whole currency.
- Consumer and provider implemented **two different understandings** of required fields.

Mockito is not "broken" in these cases. The mock test properly verified the **contract between the service and the Java interface**; what remained untested is the **adapter–provider boundary**.

**Principle:** When bugs can arise from how two components communicate, test that exact communication with the appropriate test type. Do not pile dozens of `verify(...)` calls into service tests to compensate for never running the adapter.

## 2. Three Boundaries and Three Test Questions

~~~mermaid
flowchart TD
    Q["What do you need to prove?"] --> A{"Business logic<br/>given dependency data?"}
    A -->|Yes| U["Unit test<br/>Mockito mocks Java port"]
    A -->|No| B{"Real adapter builds / handles<br/>request-response right?"}
    B -->|Yes| I["Adapter integration test<br/>Fake HTTP server, test DB, test broker"]
    B -->|No| C{"Both sides honor<br/>the exchange contract?"}
    C -->|Yes| P["Contract test<br/>consumer + provider verification"]
    C -->|No| E["Consider E2E / performance / security<br/>based on specific risk"]
~~~

Decision table:

| Question | Appropriate Test | Why |
| --- | --- | --- |
| Does the service compute total fee right from port price? | Service unit test + mock `RateClient`. | No HTTP/DB needed to verify arithmetic. |
| Does the adapter send `GET /v1/rates?zone=HCM&grams=750`? | Adapter integration test + test HTTP server. | Must run real request builder and HTTP client. |
| Does the adapter handle `404` and malformed bodies right? | Adapter integration test. | Must pass HTTP responses through real handling code. |
| Does the provider still return `200` with an integer body as expected? | Contract test with **provider verification** or integration test against provider. | A consumer-side mock server cannot prove the real provider by itself. |
| Does the repository map entities and run transactions right? | Test database integration test. | Mocking the repository never runs SQL/JPA/transactions. |
| Does a published event match the schema another consumer reads? | Producer–consumer schema/contract test, plus broker integration if needed. | `verify(publisher).send(event)` alone does not test serializer/broker. |
| Do TLS, proxies, authentication, and deployment infrastructure work? | Integration/E2E in an appropriate environment. | A simple HTTP mock server does not fully represent production. |

**Do not classify tests solely by framework name.** A `@SpringBootTest` that replaces all dependencies with mocks may mostly test wiring without touching a real database or external HTTP. Conversely, a plain JUnit test running a real `HttpClient` against an HTTP test server is already an integration test at the HTTP boundary, even without booting Spring.

## 3. Precisely Distinguishing Integration Tests and Contract Tests

### Integration Test

An integration test verifies **behavior when real components collaborate**. For example, real `HttpRateClient` builds a request, real `HttpClient` sends it over loopback, and a test server receives the request and returns a response for the real adapter to parse.

What this test proves:

- Requests are built and sent as expected through the HTTP stack in use.
- Responses `200`, `404`, `503`, or invalid bodies are handled by the adapter per policy.
- Real networking, serialization, and lifecycle configuration execute.

**Limitation:** if the test server returns whatever the consumer **thinks** is right, the test does not confirm the production provider behaves the same way.

### Contract Test

A contract test checks a **shared or bilaterally verified set of exchange expectations**. In *consumer-driven contract testing* (e.g., Pact workflows), the consumer describes the requests it sends and responses it needs; consumer tests generate or validate a contract artifact; then **provider verification** runs against the real provider implementation to confirm it satisfies those interactions.

~~~mermaid
sequenceDiagram
    participant C as Consumer team
    participant M as Contract mock server
    participant A as Contract artifact
    participant P as Provider CI
    C->>M: Run consumer client with real requests
    M-->>C: Expected responses
    C->>A: Export verified contract
    A->>P: Share/publish contract
    P->>P: Start real provider in test
    P->>P: Verify interactions from contract
    Note over P: Provider verification results<br/>add two-sided compatibility evidence
~~~

**A consumer test running against a mock server is not enough to conclude the provider obeys the contract.** Without provider verification, it mainly proves the consumer can handle **responses simulated by the test itself**.

### Two Common Ways to Manage Contracts

| Style | Source of Expectations | What Must Be Checked |
| --- | --- | --- |
| Specification-based (OpenAPI, JSON Schema, AsyncAPI…) | Shared versioned spec. | Both consumer and provider match schema, statuses, required fields, examples, and semantics. |
| Consumer-driven (Pact or equivalent) | Interactions the consumer actually needs. | Consumer test generates/verifies contract; provider verification runs on real implementation; contract versions tracked. |

Neither guarantees 100% API quality alone: a contract may omit cases, payloads can match schema yet carry wrong business meaning, or both sides can share the same misconception. Combine with business, integration, security, performance, and environment-appropriate tests.

## 4. Running Model: Service and Pricing Port

We use Java 17, representing money as `long` in **the smallest unit of the active currency**, avoiding floating-point values to prevent rounding errors when summing fees.

~~~java
import java.util.Objects;

interface RateClient {
    long rateMinorUnits(String zone, int grams);
}

record ShippingQuote(
    String zone,
    int grams,
    long shippingMinorUnits,
    long packagingMinorUnits,
    long totalMinorUnits
) {}

final class ShippingQuoteService {
    private final RateClient rates;
    private final long packagingMinorUnits;

    ShippingQuoteService(RateClient rates, long packagingMinorUnits) {
        this.rates = Objects.requireNonNull(rates);
        if (packagingMinorUnits < 0) {
            throw new IllegalArgumentException("Packaging fee âm");
        }
        this.packagingMinorUnits = packagingMinorUnits;
    }

    ShippingQuote quote(String zone, int grams) {
        if (zone == null || !zone.matches("[A-Z]{2,5}")
                || grams <= 0) {
            throw new IllegalArgumentException("Zone/weight sai");
        }

        long shipping = rates.rateMinorUnits(zone, grams);
        if (shipping < 0) {
            throw new IllegalStateException("Phí ship âm");
        }

        return new ShippingQuote(
            zone, grams, shipping, packagingMinorUnits,
            Math.addExact(shipping, packagingMinorUnits)
        );
    }
}
~~~

**Business boundary:** `ShippingQuoteService` knows only `RateClient`, not URLs, headers, JSON, or retry mechanics. That keeps unit tests fast and lets stubs drive business cases.

**Integration boundary:** an `HttpRateClient` adapter implements `RateClient` and is responsible for sending requests, reading status/body, and translating transport/protocol errors into meaningful Java exceptions.

Never mock `ShippingQuoteService` when testing the formula; likewise, never mock `HttpRateClient` when testing the real HTTP path it builds.

## 5. Layer 1 — Unit Tests with Mockito for Business Logic

JUnit Jupiter and `MockitoExtension` manage mocks per test, while the service is instantiated for real via its constructor:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ShippingQuoteServiceTest {
    @Mock RateClient rates;

    private ShippingQuoteService service;

    @BeforeEach
    void setUp() {
        service = new ShippingQuoteService(rates, 5_000L);
    }

    @Test
    void tinhTongPhiKhiClientTraGia() {
        when(rates.rateMinorUnits("HCM", 750))
            .thenReturn(25_000L);

        ShippingQuote actual = service.quote("HCM", 750);

        assertEquals(
            new ShippingQuote(
                "HCM", 750, 25_000L, 5_000L, 30_000L
            ),
            actual
        );
        verify(rates).rateMinorUnits("HCM", 750);
    }

    @Test
    void khoiLuongSaiThiKhongGoiClient() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.quote("HCM", 0)
        );

        verifyNoInteractions(rates);
    }

    @Test
    void clientTraGiaAmThiBiTuChoi() {
        when(rates.rateMinorUnits("HCM", 750))
            .thenReturn(-1L);

        assertThrows(
            IllegalStateException.class,
            () -> service.quote("HCM", 750)
        );
    }
}
~~~

These tests protect the **total-fee algorithm**, **validation**, and **required Java interactions**. They will not catch bugs like:

~~~java
// Inside the real HTTP adapter, suppose code accidentally wrote:
// URI.create(base + "/v1/rates?zone=" + zone + "&kg=" + grams);
~~~

Here the provider expects `grams`, not `kg`. Mockito sees only `RateClient.rateMinorUnits("HCM", 750)` and has no visibility into which query parameter the adapter uses. **That is the signal to add an integration test at the HTTP boundary.**

### Do Not Replace Contract Tests with Verification

`verify(rates).rateMinorUnits("HCM", 750)` verifies that the SUT used the right collaborator and data. A provider contract test checks **HTTP rules between the application and external server**. Their responsibilities do not overlap. Nor do you need to verify call counts, ordering, or internal calls unless they belong to the business contract.

## 6. Layer 2 — Real HTTP Adapter and Errors to Map

Suppose the rate API has a simple contract (defined for this example):

~~~text
GET /v1/rates?zone=HCM&grams=750
Accept: text/plain

200 OK
Content-Type: text/plain; charset=UTF-8

25000
~~~

Key responses:

| Situation | HTTP Response | Adapter Policy |
| --- | --- | --- |
| Rate found | `200`, body is a non-negative integer | Return `long`. |
| Route does not exist | `404` | Throw `RateNotFoundException`. |
| Provider temporarily unavailable | `503` | Throw `RateUnavailableException`. |
| `200` body contains text or negative price | `200` violating data contract | Throw `RateProtocolException`. |
| Transport failure or interrupted | No valid HTTP response received | Classify transport error; preserve interrupt flag if needed. |

The example **intentionally uses `text/plain`** to stay self-contained without a JSON library. Real production APIs may use JSON/XML/Protobuf. Integration tests must then run the adapter's **real serializer/deserializer**, never mocking them away when wire format itself is what needs proving.

Custom exceptions:

~~~java
final class RateNotFoundException extends RuntimeException {
    RateNotFoundException(String zone) {
        super("Không có rate cho zone " + zone);
    }
}

final class RateUnavailableException extends RuntimeException {
    RateUnavailableException(String message) {
        super(message);
    }

    RateUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}

final class RateProtocolException extends RuntimeException {
    RateProtocolException(String message) {
        super(message);
    }

    RateProtocolException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

Adapter using the real `java.net.http.HttpClient`:

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Objects;

final class HttpRateClient implements RateClient {
    private final HttpClient http;
    private final URI baseUri;

    HttpRateClient(HttpClient http, URI baseUri) {
        this.http = Objects.requireNonNull(http);
        this.baseUri = Objects.requireNonNull(baseUri);
    }

    @Override
    public long rateMinorUnits(String zone, int grams) {
        if (zone == null || !zone.matches("[A-Z]{2,5}")
                || grams <= 0) {
            throw new IllegalArgumentException("Zone/weight sai");
        }

        // Encode query parameter value properly.
        String query = "zone="
            + URLEncoder.encode(zone, StandardCharsets.UTF_8)
            + "&grams=" + grams;

        // baseUri is the server root URL, e.g., http://127.0.0.1:12345/
        URI target = baseUri.resolve("/v1/rates?" + query);

        HttpRequest request = HttpRequest.newBuilder(target)
            .timeout(Duration.ofSeconds(2))
            .header("Accept", "text/plain")
            .GET()
            .build();

        try {
            HttpResponse<String> response = http.send(
                request,
                HttpResponse.BodyHandlers.ofString(
                    StandardCharsets.UTF_8
                )
            );

            if (response.statusCode() == 404) {
                throw new RateNotFoundException(zone);
            }
            if (response.statusCode() != 200) {
                throw new RateUnavailableException(
                    "HTTP status " + response.statusCode()
                );
            }

            final long rate;
            try {
                rate = Long.parseLong(response.body().trim());
            } catch (NumberFormatException parseFailure) {
                throw new RateProtocolException(
                    "Rate body không phải số nguyên", parseFailure
                );
            }

            if (rate < 0) {
                throw new RateProtocolException("Rate không được âm");
            }
            return rate;
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new RateUnavailableException(
                "HTTP request bị interrupt", interrupted
            );
        } catch (IOException ioFailure) {
            throw new RateUnavailableException(
                "Lỗi kết nối Rate API", ioFailure
            );
        }
    }
}
~~~

Technical notes:

- `baseUri.resolve("/v1/rates?...")` resolves from the **host root**. If an environment mounts the API under a prefix like `/partner/api/`, design a URI builder matching the real contract instead of copying this verbatim.
- `URLEncoder` uses **query component** encoding rules; here `zone` is uppercase letters only, keeping it simple and safe. For path segments or broader character sets, use an appropriate URI builder.
- `HttpRequest.timeout(...)` bounds the request, not replacing **connect timeout**, retry policies, or workflow deadlines.
- `RateProtocolException` is thrown when `200` delivers invalid data; never collapse all errors into `404` or you will mask provider bugs.
- There is no automatic retry logic in the sample adapter. If production requires retrying `429`/`503`, design and test **idempotency**, attempt limits, and backoff separately.

## 7. Adapter Integration Tests with a Fake HTTP Server on Loopback

To verify the adapter, we keep `HttpRateClient` and `HttpClient` **real**, pointing them at an in-JVM HTTP test server on `127.0.0.1` with an **ephemeral port**. The example uses JDK's `com.sun.net.httpserver.HttpServer` instead of external libraries since only one endpoint and a few responses are needed.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class HttpRateClientIntegrationTest {
    private HttpServer server;
    private URI rootUri;

    private final AtomicReference<String> seenMethod =
        new AtomicReference<>();
    private final AtomicReference<String> seenPath =
        new AtomicReference<>();
    private final AtomicReference<String> seenQuery =
        new AtomicReference<>();
    private final AtomicReference<String> seenAccept =
        new AtomicReference<>();

    @BeforeEach
    void startServer() throws IOException {
        server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 0), 0
        );

        server.createContext("/v1/rates", exchange -> {
            try {
                seenMethod.set(exchange.getRequestMethod());
                seenPath.set(exchange.getRequestURI().getRawPath());
                seenQuery.set(exchange.getRequestURI().getRawQuery());
                seenAccept.set(
                    exchange.getRequestHeaders().getFirst("Accept")
                );

                String query = exchange.getRequestURI().getRawQuery();
                int status;
                String body;

                if (!"GET".equals(exchange.getRequestMethod())) {
                    status = 405;
                    body = "method not allowed";
                } else if ("zone=HCM&grams=750".equals(query)) {
                    status = 200;
                    body = "25000";
                } else if ("zone=NONE&grams=750".equals(query)) {
                    status = 404;
                    body = "rate not found";
                } else if ("zone=DOWN&grams=750".equals(query)) {
                    status = 503;
                    body = "rate service unavailable";
                } else if ("zone=BAD&grams=750".equals(query)) {
                    status = 200;
                    body = "invalid-number";
                } else {
                    status = 400;
                    body = "unexpected request";
                }

                byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
                exchange.getResponseHeaders()
                    .set("Content-Type", "text/plain; charset=UTF-8");
                exchange.sendResponseHeaders(status, bytes.length);

                try (OutputStream out = exchange.getResponseBody()) {
                    out.write(bytes);
                }
            } finally {
                exchange.close();
            }
        });

        server.start();
        rootUri = URI.create(
            "http://127.0.0.1:" + server.getAddress().getPort() + "/"
        );
    }

    @AfterEach
    void stopServer() {
        if (server != null) {
            server.stop(0);
        }
    }

    private HttpRateClient adapter() {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();
        return new HttpRateClient(client, rootUri);
    }

    @Test
    void guiDungRequestVaDocGiaThanhCong() {
        long rate = adapter().rateMinorUnits("HCM", 750);

        assertEquals(25_000L, rate);
        assertEquals("GET", seenMethod.get());
        assertEquals("/v1/rates", seenPath.get());
        assertEquals("zone=HCM&grams=750", seenQuery.get());
        assertEquals("text/plain", seenAccept.get());
    }

    @Test
    void response404DuocDoiThanhNotFound() {
        assertThrows(
            RateNotFoundException.class,
            () -> adapter().rateMinorUnits("NONE", 750)
        );
        assertEquals("zone=NONE&grams=750", seenQuery.get());
    }

    @Test
    void response503DuocDoiThanhUnavailable() {
        assertThrows(
            RateUnavailableException.class,
            () -> adapter().rateMinorUnits("DOWN", 750)
        );
    }

    @Test
    void response200SaiBodyDuocDoiThanhProtocolError() {
        assertThrows(
            RateProtocolException.class,
            () -> adapter().rateMinorUnits("BAD", 750)
        );
    }

    @Test
    void inputSaiKhongTaoHttpRequest() {
        assertThrows(
            IllegalArgumentException.class,
            () -> adapter().rateMinorUnits("HCM", 0)
        );
        assertNull(seenMethod.get());
    }
}
~~~

In the example, the classes, records, and exceptions from earlier sections can live in the same package as the test file. There is no need for `Mockito.mock(HttpClient.class)`: the adapter must use the **real HTTP client** for the test to have integration value at the request/response layer.

### What Does This Test Prove?

- The adapter builds the **exact method, path, query, and Accept header** of the illustrative API.
- JDK `HttpClient` actually sends the request over a **loopback socket**; the handler receives the request and returns an HTTP response.
- The adapter translates `200` into a valid fee, `404` into `RateNotFoundException`, `503` into `RateUnavailableException`, and `200`/invalid body into `RateProtocolException`.
- Each test gets its own server via `@BeforeEach`/`@AfterEach`; port `0` prevents fixed-port collisions.

### What Does This Test Not Yet Prove?

- That the production provider actually returns the body or error codes simulated by the test server.
- That DNS, TLS certificates, proxies, production auth, and real networking work properly.
- How the business service handles every adapter exception (that belongs in service-layer tests).
- That retries/timeouts/backoff meet SLAs without dedicated tests for them.

**Therefore, an integration test with a fake server verifies the adapter, and is not a substitute for provider contract verification.**

## 8. Layer 3 — Adding Contract Tests When Two Sides Can Drift

Suppose the provider just changed its response body from:

~~~text
25000
~~~

to:

~~~json
{"currency":"VND","amountMinorUnits":25000}
~~~

The adapter in Section 6 expects an integer string. Mockito unit tests stay green; integration tests with the fake server **also stay green** because the stub server still returns `"25000"`. Yet requests to the **real provider** receive JSON and the adapter throws `RateProtocolException`.

At this point we must ensure **both sides verify the contract**.

### Specification-Based Contract Example

An illustrative OpenAPI snippet (abbreviated to focus on response shape):

~~~yaml
openapi: 3.1.0
info:
  title: Shipping Rate API
  version: 1.0.0
paths:
  /v1/rates:
    get:
      parameters:
        - name: zone
          in: query
          required: true
          schema:
            type: string
            pattern: '^[A-Z]{2,5}$'
        - name: grams
          in: query
          required: true
          schema:
            type: integer
            minimum: 1
      responses:
        '200':
          description: Shipping rate in minor currency units
          content:
            text/plain:
              schema:
                type: string
                pattern: '^[0-9]+$'
        '404':
          description: Rate not found
        '503':
          description: Rate service unavailable
~~~

This is an **illustrative contract excerpt defined for the lesson**, not any real provider's spec. In a real system, you also need auth rules, headers, numeric range bounds, error payloads, versioning, ownership, and data examples.

A valuable workflow:

1. Consumer tests check that the adapter builds requests and parses responses matching the spec.
2. Provider tests run the **real provider implementation** (controllers, handlers/serializers) and verify responses conform to the spec across key scenarios.
3. CI fails when schemas, required fields, data types, or status codes change incompatibly.
4. Both sides manage **spec versions** and compatibility rules for independent deployments.

**Merely committing an OpenAPI file does not test the system.** You must run tests or validators enforcing the spec against both consumer and provider behavior.

### Consumer-Driven Contract Example

A consumer-driven contract can state:

~~~text
Given: A rate exists for zone HCM and weight 750 g
When: GET /v1/rates?zone=HCM&grams=750
And:  Accept = text/plain
Then: status = 200
And:  response body = "25000"
~~~

In a Pact or equivalent workflow:

- Consumer tests run the real Java adapter against a mock server created by the contract framework, then output an artifact of expectations.
- The contract artifact is shared (via a broker or repository per project workflow).
- Provider verification boots the real provider server/application in a test environment and replays the interactions from the artifact.
- Verification results are linked to **consumer/provider versions** to gate compatible deployments.

Never treat a hand-written `.json` file created by a test author as proof that the provider has been verified. A contract has value only when both sides have **real verification steps**.

## 9. Integration Tests and Contract Tests Overlap Yet Are Not Identical

| Test | Real Components | Proves Provider Meets Consumer Expectations? |
| --- | --- | --- |
| Mockito unit test `ShippingQuoteService` | Service | No. |
| `HttpRateClient` + fake JDK `HttpServer` | Adapter + HTTP client | No; the fake server returns test-defined data. |
| Consumer Pact test running adapter against Pact mock server | Consumer adapter | No, without provider verification. |
| Pact provider verification against running provider | Provider implementation | Yes, **for the described and verified interactions**. |
| OpenAPI response validation in provider tests | Provider implementation | Yes, **for routes/cases tested against the spec**. |
| Consumer calling provider's real sandbox | Consumer + provider sandbox + network | Provides integration evidence for that environment, test data, and state; does not guarantee all production cases. |
| E2E in staging | Multiple deployed components | Broad evidence for selected flows; typically slow and hard to diagnose. |

A consumer contract test can act like a **consumer adapter integration test**. Yet naming does not remove the fundamental requirement: to validate **two-sided compatibility**, there must be verification on the **provider side** or against a shared contract tested by both sides.

## 10. Choosing Where to Add Tests by Dependency Type

Not all external dependencies are HTTP. The same selection method applies:

| External Dependency | What Mock Unit Tests Help With | What Integration/Contract Tests Should Supplement |
| --- | --- | --- |
| HTTP/REST client | Return data/exceptions to test business handling. | Request method/path/query/headers/body, status mapping, schema, auth contract. |
| Database repository | Isolate service from SQL. | JPA mappings, queries, constraints, transactions, rollbacks, indexes/collation when important. |
| Message broker | Verify SUT requests event publication. | Real serializer, topic/routing key, headers, consumer schema, ack/retry, and broker semantics. |
| Object storage | Stub file save/read by key. | Key naming, metadata, checksums, content type, permissions, and SDK/endpoint behavior. |
| Email/SMS provider | Verify send requests with right info. | Templates/rendering, provider API contract, delivery callbacks per policy. |
| Clock/scheduler | Fake time to test logic branches. | When real concurrency/timing applies: workers, cron, deadlines/retries, and synchronization need appropriate tests. |

Example of **database rollback**: `verify(repository, never()).save(...)` only proves the service did not ask the mock to save. It does not prove a real transaction rolled back after an exception. To prove rollback, run an integration test with a real transaction manager and test database, then inspect **database state afterward**.

Example of **message contracts**: `verify(publisher).publish(event)` proves only that a Java object was handed to a mock. If a JSON serializer renames `customerId` to `customer_id`, downstream consumers break. Test serializers/contracts on **actually serialized messages**, and test event producers/consumers against versioned schemas.

### Pick an Environment Faithful Enough Yet Stable

For databases, H2 can be fast yet differ from PostgreSQL/MySQL in SQL, transactions, indexes, and data types. When those differences pose real risk, use the same database engine as production via Testcontainers or equivalent test infrastructure. You do not need containers for pure calculation tests.

For brokers or object storage, emulators/mock servers simulate many details without guaranteeing 100% parity with cloud services. Add tests in a real integration environment for risks emulators cannot represent.

## 11. What Should Contract Tests Check to Avoid "Valid Schema, Wrong Meaning"?

A response can be valid JSON Schema yet **semantically wrong**: fees in USD instead of VND, timestamps in seconds instead of milliseconds, or an inverted `available` boolean.

Checklist of questions before writing a contract:

- **Identity:** are endpoints, routes, event names, topics, and versions accurate and published?
- **Request:** which methods, headers, media types, query/path parameters, bodies, and fields are required?
- **Data types:** string/number/integer, enums, nullability, bounds, date-time formats.
- **Units and semantics:** `grams` vs. `kilograms`, minor currency units vs. major units, UTC vs. local time?
- **Response:** success statuses, error statuses, error payloads, retryable vs. non-retryable?
- **Compatibility:** can the provider add optional fields, keep required fields, and avoid breaking type/meaning changes?
- **Idempotency:** can a request be safely retried after a timeout without knowing whether the server processed it?
- **Security:** required auth headers, keeping real secrets out of contract artifacts and logs.
- **Counts and ordering:** verify only when guaranteed by the protocol; never lock internal methods or JSON key order without a requirement.

A good contract typically describes **what the consumer actually needs** and the guarantees the provider publishes. Overly broad contracts block deployments on harmless changes; overly narrow contracts miss serious bugs.

## 12. Designing Failure Scenarios: Status, Body, and Transport

At minimum, pick cases by **API risk**, not "test every HTTP status code":

| Scenario | Evidence on Adapter | Evidence on Provider |
| --- | --- | --- |
| `200` with valid body | Parses right data and right units. | Provider emits body matching schema/contract. |
| `404` | Classifies `NotFound`; avoids infinite retries. | Provider returns `404` accurately when absent. |
| `400`/`422` | Not treated as success; surfaces appropriate input error. | Consistent validation/error contract. |
| `401`/`403` | Distinguishes missing auth/permissions when needed. | Auth and policies are actually enforced. |
| `429` | Handles rate limits/retries per policy. | Meaningful retry headers or documented policy. |
| `503` | Classifies unavailable, retries if permitted. | Consistent status and error envelope. |
| `200` with wrong data type | Fails explicitly instead of silently using wrong defaults. | Provider does not emit uncontracted shapes. |
| Timeout / connection reset | Classifies transport error and handles interruption. | Test client/transport in appropriate environment; schema contracts alone do not suffice. |

**Never use tightly bounded `Thread.sleep(...)`** to "prove" timeouts. On HTTP adapters, a mock server can stall responses to trigger timeouts, yet real-time tests are sensitive to OS schedulers/CI load. For retry/backoff logic, prefer injecting a scheduler/clock for deterministic tests; use controlled HTTP tests for real transport behavior fake clocks cannot cover.

A special risk is **timing out after the provider processed the request**. The consumer cannot tell whether it succeeded; blindly retrying a non-idempotent POST can create duplicate records or charges. Write contract tests for idempotency keys, plus integration tests for retry flows if that is part of the business contract.

## 13. Structuring Fixtures So Integration Tests Do Not Become Flaky

The HTTP test in Section 7 illustrates key principles:

1. **Loopback-only:** bind `127.0.0.1`; do not open `0.0.0.0` unless external access is required.
2. **Ephemeral port:** use `0` so the OS assigns a free port, avoiding `8080`/`9090` collisions in CI.
3. **Configure via constructor:** pass `baseUri` into the adapter; never hardcode production URLs.
4. **Cleanup:** stop the server in `@AfterEach` or an equivalent hook. With Testcontainers, close containers via supported lifecycle hooks.
5. **No accidental shared history:** request journals, fake repositories, and queues must be per-test or explicitly reset.
6. **No test-order dependency:** the `404` test must not depend on the `200` test having run first.
7. **Controlled parallelism:** multiple tests sharing one mock server and response queue can race; use isolated fixtures or identifiable request routing.
8. **No real secrets:** use fake tokens, auth headers, and PII; mask logs/request artifacts.
9. **Assert per contract:** check meaningful request/response parts without locking tests to default JDK/client headers the provider ignores.
10. **Separate environment failures:** CI blocking loopback binds, missing Docker, or broken sandbox DNS are test-infrastructure issues, not necessarily business bugs.

With Spring Boot, `@SpringBootTest` caches contexts: one context may be reused along with singleton/test bean state. For database/broker integration tests, verify transactions, cleanup, and shared resources; never assume resetting Mockito mocks cleans database rows.

## 14. Bringing Contract Verification into CI and Release Pipelines

A contract test delivers long-term value only when **results from both sides are tied to versions** with a process for handling changes.

Example pipeline:

~~~mermaid
flowchart TD
    A["Consumer changes client"] --> B["Unit tests: service + mock port"]
    B --> C["Adapter integration tests<br/>HTTP mock server"]
    C --> D["Consumer contract test<br/>exports contract artifact"]
    D --> E["Publish versioned contract"]
    E --> F["Provider CI verifies against real implementation"]
    F --> G{"Provider satisfies contract?"}
    G -->|No| H["Fix / coordinate version<br/>do not deploy breaking change"]
    G -->|Yes| I["Check compatibility matrix<br/>for versions to deploy"]
    I --> J["Deploy + integration smoke tests<br/>in target environment"]
~~~

Things to manage:

- **Ownership:** who owns the contract, reviews breaking changes, and maintains provider verification?
- **Versioning:** is the contract tied to commit/build versions and deployment environments?
- **Existing consumers:** is the change compatible with currently running consumers, not just the latest branch?
- **Provider states:** provider verification sets up intentional test data—e.g., "rate exists for HCM," "rate missing"—without relying on a production database.
- **Clear CI diagnostics:** did it fail because the provider broke the contract, or because the test runner failed to boot?
- **Independent deployment:** use compatibility checks (such as `can-i-deploy` in the Pact ecosystem if adopted), instead of assuming both `main` branches always match deployed production versions.
- **Operations:** keep monitoring real production failures after deploy; tests prove only the scenarios checked.

**Do not build a complex contract broker for a small internal API with no independent consumers.** If consumer and provider share one repository, start with real integration tests and schema validation in the same CI. Size contract-testing infrastructure to **version-coordination risk and consumer count**.

## 15. Anti-Patterns: Adding Tests at the Wrong Layer or Duplicating Checks

| Anti-Pattern | Why Insufficient or Harmful | How to Improve |
| --- | --- | --- |
| Mocking only the Java client and claiming HTTP integration is tested | Adapter/network/serializer never executed. | Add adapter tests with a fake HTTP server or appropriate provider tests. |
| Consumer stubs server from current code and calls it provider verification | Server returns self-written data; real provider untested. | Verify the contract against the real provider implementation. |
| Using `@SpringBootTest` for every simple calculation | Increases startup time, context caching, and fixture fragility. | Pure unit tests for simple rules; Spring tests when wiring/config matters. |
| Mocking the serializer when testing HTTP JSON contracts | Loses evidence of actual wire format. | Keep real serializer/deserializer when testing the adapter. |
| Verifying every internal header and request order | Locks tests to details not guaranteed by the API. | Guard only contractually meaningful method/URL/headers/body. |
| Running huge E2E suites to catch small math bugs | Slow, hard to diagnose, environment-dependent. | Keep math bugs in unit tests close to logic; reserve E2E for cross-system flows. |
| Using unversioned server stubs when provider API evolves | Tests stay green against stale assumptions. | Manage contracts and provider verification/compatibility. |
| Sharing the same DB/broker data across all tests | State leaks, order dependencies, parallel races. | Isolated fixtures and explicit cleanup/transactions. |
| Testing retries with long sleeps | Slow suite, wall-clock flakiness. | Controllable scheduler/clock; separate integration tests for transport. |
| Deleting unit tests after adding contract tests | Contracts do not cover every business branch. | Maintain unit + integration + contract layers based on risk and goals. |

A sign of well-designed tests is: **each test level catches a distinct class of bugs that lower levels struggle to see**. If tests across multiple layers merely repeat `assertEquals(30_000L, result)` without covering another boundary, revisit the goal before expanding the suite.

## 16. Case Study Exercise: Deciding Where to Add Tests

A `PaymentService` calls `PaymentClient.authorize(...)`. In production, `HttpPaymentClient` sends:

~~~text
POST /v2/payments/authorizations
Content-Type: application/json
Idempotency-Key: ORD-17

{"orderId":"ORD-17","amountMinorUnits":100000,"currency":"VND"}
~~~

The provider publishes this response:

~~~json
{
  "authorizationId": "AUTH-77",
  "status": "APPROVED"
}
~~~

The team currently has only a Mockito unit test: `when(paymentClient.authorize(...)).thenReturn(APPROVED)`. A provider upgrade silently renames `amountMinorUnits` to `amount`, breaking real payments.

**Practice tasks:**

1. Explain **why the unit test still passes**: it substitutes `PaymentClient`, so neither JSON serialization nor HTTP requests execute.
2. Propose an **adapter integration test** using WireMock/MockWebServer/JDK server: run real `HttpPaymentClient`, verify POST path, content type, idempotency key, and **JSON body structure**. Return `200`/`201` per the real contract and assert parsing of `authorizationId`/`status`.
3. Propose a **consumer contract** specifying required field `amountMinorUnits`, integer type, and currency, plus the response/error statuses the consumer actually relies on.
4. Describe how **provider verification** detects that the provider no longer accepts `amountMinorUnits` after switching to `amount` without backward compatibility.
5. Classify retry-after-timeout tests: must check idempotency to avoid double-authorizing; identify what belongs in policy unit tests, integration tests, and the provider contract.
6. Select a test environment to verify TLS, secret rotation, and payment provider transactions—is a loopback mock server sufficient?
7. State how to avoid storing real tokens or sensitive payment data in contract files or test journals.

**Suggested breakdown:**

| Evidence | Test | Expectation |
| --- | --- | --- |
| Business decision | Mockito + real `PaymentService` | APPROVED/DECLINED → right order status; invalid input never calls client. |
| HTTP adapter | Real `HttpPaymentClient` + HTTP mock server | Right method/path/headers/JSON, HTTP status mapping. |
| Consumer–provider compatibility | Consumer contract + provider verification | Real provider accepts `amountMinorUnits` and returns expected schema. |
| Network/infrastructure | Appropriate integration/E2E | Real auth/TLS/transaction/retry config in target environment. |

**Key point:** simply adding a test with WireMock does not automatically give you consumer–provider contract testing. The contract must be managed and **verified on the provider side** to reliably guard against breaking changes between both parties.

## 17. Checklist for Deciding to Add Integration or Contract Tests

- **Real risk:** could bugs slip past unit tests because the client/adapter was mocked?
- **Right boundary:** must the test run the real Java adapter, serializer, database/broker, or provider?
- **Proper classification:** is the target integration, provider contract, or E2E/performance/security?
- **Real SUT:** are you testing the component needing protection rather than stubs you wrote yourself?
- **Independent expectations:** do expected method/path/headers/schema come from the contract rather than blindly copied from the implementation?
- **Negative paths:** are invalid input, not-found, provider unavailable, malformed responses, and transport errors covered where relevant?
- **Data units:** are minor/major currency units, timestamps, and enums verified with accurate semantics?
- **Two-sided contract:** if called consumer-driven contract testing, has the artifact been provider-verified on the real implementation?
- **Versioning:** are contract verification results linked to the exact consumer/provider versions being deployed?
- **Clean fixtures:** ephemeral mock-server ports, cleanup, independent state, and zero order dependency?
- **Security:** zero real tokens/PII/secrets in source, request journals, or CI artifacts?
- **Test performance:** have you avoided turning all unit tests into slow Spring/container/E2E tests?
- **Scope of conclusions:** fake-server tests are never presented as proof the production provider works.
- **No over-verification:** verify only contracted Java interactions or protocol details, avoiding locking internal implementations.
- **CI strategy:** is there clear contract ownership, breaking-change handling, and visibility of results on both sides?

**Remember:** Mockito protects **application logic well when dependencies return assumed values**. When the risk lies in **how components communicate**, add **integration tests running the real adapter or appropriate infrastructure**. When the risk lies in **compatibility between two independently developed/deployed systems**, add **contract tests with provider verification**, not just a consumer-side fake server. Choosing the right boundaries and managing versions/fixtures gives Java testing depth while keeping suites fast, trustworthy, and resilient to refactoring.
