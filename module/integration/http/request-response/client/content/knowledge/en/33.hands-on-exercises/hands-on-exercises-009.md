# Simulating Slow, Failing, and Overloaded Services to Test Fault Tolerance

## 1. Capstone Problem and Objectives

This lesson belongs to the **Hands-on Exercises** chapter of module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** — designing reliable HTTP clients for service integrations: building URIs, headers, methods, reading responses, authentication, timeouts, retries, connections, observability, and handling abnormal network scenarios.

**Context:** the `Order API` service needs to call `Inventory Provider` to fetch stock counts. On normal days, the provider returns 200 JSON within tens of milliseconds; during incidents, it can return slow responses, 429, 503, mid-body timeouts, dropped connections, or overload errors. If all callers retry blindly, `Order API` itself triggers a *retry storm* and worsens the dependency outage.

The mission goes beyond checking HTTP status codes—it requires proving via repeatable tests that the client:

- Never waits indefinitely when the provider is slow or unresponsive.
- Distinguishes **HTTP errors with a response** from **transport errors with no response**.
- Never retries disallowed failures and never blindly retries POST mutations.
- Retries with bounded attempt counts, backoff, jitter/`Retry-After`, and an overall deadline.
- Bounds concurrency without accumulating excessive pending requests, threads, or connections.
- Isolates failing dependencies and fails fast when a circuit breaker opens.
- Handles cancellation properly and closes bodies and connections.
- Preserves enough observability to diagnose incidents without leaking secrets, PII, or large bodies.
- Uses a local fake HTTP server so production receives zero load.

### 1.1. Deliverables

1. Synchronous HTTP adapter using Spring `RestClient` with timeouts and typed outcomes.
2. Local `MockWebServer` returning 200, 429, 503, delayed headers/bodies, socket disconnects, and malformed 200 JSON.
3. JUnit test suite proving response mapping, timeouts, request counts, and retry behavior.
4. Bounded retry policy for GETs, never applied to unsafe mutations.
5. A concurrency guard (*bulkhead*) with fail-fast behavior under overload.
6. A circuit breaker or explicit state-transition simulation in tests.
7. Sanitized metrics/logs/traces and a runbook for slow/overloaded providers.
8. Experiment report: expected vs. observed, attempt counts, latency budgets, and recovery steps.

### 1.2. Criteria That Must Not Be Faked or Conflated

- A fake server returning 503 does not prove the client retried; verify the **received request count**.
- HTTP 200 does not prove a valid body; parse and validate the schema.
- A client timeout does not prove the server stopped processing; it may be an **unknown outcome**.
- A slow response is not the same as a TCP connect timeout or a pool acquire timeout.
- A circuit breaker is not a rate limiter; a bulkhead is not a retry policy.
- Never run a single `Thread.sleep` test and claim production load resilience.
- Never disable TLS verification, send real tokens to fake servers, or call real services.

## 2. Test Architecture and Fault-Tolerance Flow

~~~mermaid
flowchart LR
    R[Order API request] --> D[Overall deadline]
    D --> B[Bulkhead / concurrency guard]
    B --> C[Circuit breaker]
    C --> P[Retry policy GET-only]
    P --> H[Inventory RestClient]
    H --> F[Local MockWebServer]
    F --> S{Fault scenario}
    S --> OK[200 valid JSON]
    S --> Slow[Slow headers/body]
    S --> Err[429/500/503]
    S --> Net[Disconnect / no response]
    H --> O[Metrics and safe logs]
~~~

**Illustrative ordering:** deadlines and concurrency limits must apply across the entire logical operation. When composing decorators, nesting order determines whether retry attempts occupy a bulkhead slot and whether the circuit breaker counts logical calls or physical attempts. This exercise asks you to **pick a concrete ordering, justify why, and test the resulting behavior**—never assume this diagram is the only valid order for every system.

### 2.1. Three Control Layers

| Layer | Protects | Example |
| --- | --- | --- |
| HTTP transport | Connect/read timeouts, redirects, connection reuse, TLS | JDK `HttpClient` / `RestClient` request factory |
| Client operation | Retries, deadlines, circuit breaker, rate-limit handling | Inventory adapter / resilience policy |
| Application | Bulkhead, API timeout, fallback, business semantics | Order service |

Placing retries simultaneously in the proxy, HTTP client, and application multiplies attempts: e.g., `3 × 3 × 2 = 18` upstream calls for one logical request. Designate one primary retry owner and account for any gateway/SDK retries.

### 2.2. Practice Provider Contract

Assume:

~~~http
GET /v1/stock/SKU-17?warehouse=HCM HTTP/1.1
Host: inventory.example.test
Accept: application/json
X-Api-Key: inventory-test-key
~~~

200:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"sku":"SKU-17","warehouse":"HCM","availableUnits":12}
~~~

429:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 2
Content-Type: application/problem+json

{"status":429,"title":"Too Many Requests"}
~~~

503:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 1
Content-Type: application/problem+json

{"status":503,"title":"Unavailable"}
~~~

Synthetic exercise contract:

- `GET` reads stock status; eligible for bounded transient retries within budget.
- `POST /v1/reservations` reserves stock: **do not auto-retry** on uncertain outcomes unless the provider publishes an idempotency contract.
- 404 means the stock item does not exist; do not retry.
- 401/403 relate to credentials/permissions; never blindly retry HTTP.
- JSON missing `availableUnits` is a **contract error**, not stock 0.
- Cap response body size reasonably: expect only small JSON, never unbounded downloads.

## 3. Fault Matrix to Simulate

| ID | Fault | Fake server setup | Client expectation |
| --- | --- | --- | --- |
| F01 | Valid 200 | Schema-compliant JSON | Typed result, 1 request |
| F02 | 200 missing field | JSON missing `availableUnits` | Contract failure, never use 0 |
| F03 | 200 malformed JSON | `{bad` | Decode failure |
| F04 | 204 empty out of contract | Empty body | Contract failure |
| F05 | 404 | 404 response | No retry |
| F06 | 401/403 | Auth error response | No blind retry |
| F07 | 429 + `Retry-After` | Header `Retry-After: 2` | Retry only if deadline remains and policy allows |
| F08 | 503 then 200 | Queue 503, 200 | GET retries up to allowed cap |
| F09 | Repeated 503 | Queue multiple 503s | Stops at max attempts, no storm |
| F10 | Slow headers | `setHeadersDelay` | Timeout / typed error |
| F11 | Slow body | `setBodyDelay` | Never treat 200 headers as finished |
| F12 | Throttled body | `throttleBody` | Body timeout/size/lifecycle |
| F13 | Disconnect before response | `SocketPolicy` | Transport error |
| F14 | Disconnect mid-body | Version-appropriate `SocketPolicy` | Never return truncated JSON as success |
| F15 | No response | `NO_RESPONSE` | Client deadline finishes finitely |
| F16 | 429 burst | Dispatcher / response queue | Controlled calls, local reject/fail-fast |
| F17 | 302 cross-origin | Redirect `Location` | Never leak API key |
| F18 | 503 on POST | Reservation endpoint | No automatic replay |
| F19 | N concurrent callers | Barrier + slow response | Bulkhead caps in-flight calls |
| F20 | Sustained dependency failures | Circuit breaker | Opens / half-opens / closes accurately |
| F21 | Request cancellation | Cancellation / interrupt | Releases slot, stops retries |
| F22 | Outage recovery | 503 → healthy 200 | Error metrics drop, service recovers |

A strong exercise does not need every permutation of all faults. Focus on high-risk combinations: `429 + Retry-After + deadline`; `503 × retry + bulkhead`; `connection reset + POST unknown outcome`; `timeout + cancellation + resource cleanup`.

## 4. Tools and Versions

Use Java 21, Spring Boot 3.x with Spring Framework 6.1+ (providing `RestClient`), JUnit 5, Jackson, and MockWebServer 4.x. If your project pins versions via a BOM/catalog, prefer the project's config. Sample Gradle Kotlin DSL dependencies:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-validation")
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("com.squareup.okhttp3:mockwebserver:4.12.0")
}
~~~

**MockWebServer 4.x** uses `okhttp3.mockwebserver.*`. Version 5.x changes packages and several APIs—never mix across major versions. If choosing WireMock instead, use its matching rules, stateful scenarios, and fault injection matching your pinned version.

### 4.1. Why Use MockWebServer?

- Queues `MockResponse`s to verify exact GET attempt sequences.
- Inspects `RecordedRequest`: method, path, headers, and request count.
- Controls header delays, body delays, throttling, and socket policies.
- Binds dynamic local ports without touching external systems.
- Easy per-test fixtures and clean teardown.

WireMock shines when needing complex request matching, stateful scenarios, standalone mappings, or multi-consumer stubs. Both are fake HTTP servers; never simulate networking by mocking `RestClient.get()` directly in integration tests.

### 4.2. Suggested Code Layout

~~~text
src/main/java/com/example/inventory/
  InventoryClientProperties.java
  InventoryClientConfig.java
  StockResponse.java
  InventoryClient.java
  DependencyStatusException.java
  DependencyTransportException.java
  DependencyContractException.java
  InventoryService.java

src/test/java/com/example/inventory/
  InventoryClientHttpTest.java
  RetryPolicyTest.java
  BulkheadTest.java
  CircuitBreakerTest.java
  CancellationTest.java
~~~

Class and method names are instructional examples. Place each public class/record in its matching `.java` file. No actual files need to be created while reading this guide.

## 5. Configuring the HTTP Client With Explicit Budgets

~~~yaml
integration:
  inventory:
    base-url: "${INVENTORY_BASE_URL}"
    api-key: "${INVENTORY_API_KEY}"
    connect-timeout: 300ms
    read-timeout: 800ms
    max-attempts: 2
    concurrency-limit: 8
    overall-deadline: 2s
~~~

These numbers are **tuned for the lab**, not production SLOs. Keep secrets in secret managers or test environments. Never hardcode production URIs into tests or default values.

### 5.1. Distinguishing Timeouts

| Timeout/budget | Meaning |
| --- | --- |
| TCP connect timeout | Bounds opening a new connection per transport |
| Read timeout | Bounds response read operations per request factory; not inherently total time |
| Per-request timeout | One physical attempt (if supported by stack) |
| Pool acquire timeout | Waiting for a connection from the pool, not response delay |
| Overall deadline | Total logical operation including attempts, waits, mapping, and backoff |
| Test wait timeout | Prevents JUnit from blocking forever waiting for `RecordedRequest` |

Specifically: `read-timeout=800ms` **does not mean** the whole operation never exceeds 800 ms, because connect, request upload, retries/backoff, and application processing also take time. With JDK `HttpClient`, verify exact request-factory timeout semantics for your version via tests.

### 5.2. Security

Production configurations must enforce HTTPS, certificate/hostname verification, and origin allowlists. The lab allows HTTP **strictly for `127.0.0.1`/localhost fake servers**. Never follow redirects to untrusted hosts when requests carry `X-Api-Key` or `Authorization`.

### 5.3. Startup Configuration Must Fail Fast

Missing host/scheme in base URL, zero/negative timeouts, blank API keys, or out-of-range concurrency/max-attempts must fail before the first request. Never let tests "pass" by silently falling back to a staging or production URL.

## 6. Initializing a Reusable RestClient, Never Per Request

### 6.1. Lab Transport Setup

~~~java
package com.example.inventory;

import java.net.URI;
import java.net.http.HttpClient;
import java.time.Duration;

import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

public final class InventoryClientFactory {
    private InventoryClientFactory() {}

    public static RestClient create(
            URI baseUrl,
            String apiKey,
            Duration connectTimeout,
            Duration readTimeout) {

        if (baseUrl == null || baseUrl.getHost() == null
                || baseUrl.getScheme() == null
                || !(baseUrl.getScheme().equalsIgnoreCase("http")
                  || baseUrl.getScheme().equalsIgnoreCase("https"))
                || baseUrl.getRawUserInfo() != null
                || baseUrl.getRawQuery() != null
                || baseUrl.getRawFragment() != null) {
            throw new IllegalArgumentException("Invalid Inventory base URL");
        }

        if (apiKey == null || apiKey.isBlank()
                || connectTimeout == null
                || connectTimeout.isNegative()
                || connectTimeout.isZero()
                || readTimeout == null
                || readTimeout.isNegative()
                || readTimeout.isZero()) {
            throw new IllegalArgumentException("Invalid Inventory config");
        }

        HttpClient transport = HttpClient.newBuilder()
                .connectTimeout(connectTimeout)
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        var requestFactory =
                new JdkClientHttpRequestFactory(transport);
        requestFactory.setReadTimeout(readTimeout);

        return RestClient.builder()
                .baseUrl(baseUrl.toString())
                .requestFactory(requestFactory)
                .defaultHeader(
                        HttpHeaders.ACCEPT,
                        MediaType.APPLICATION_JSON_VALUE)
                .requestInterceptor((request, body, execution) -> {
                    request.getHeaders().set("X-Api-Key", apiKey);
                    return execution.execute(request, body);
                })
                .build();
    }
}
~~~

In a real Spring Boot context, inject the auto-configured `RestClient.Builder` (carrying customizers/observations) and call `builder.clone()` per provider. A standalone factory here lets unit/integration tests run without starting a Spring context. Calling `RestClient.builder()` directly may omit Boot customizers and observations.

**Note:** `readTimeout` semantics on Spring request factories depend on the HTTP transport. On Java 21, `HttpClient` exposes lifecycle APIs; if the application owns the transport, close it on shutdown per architecture. Never create a new transport inside each `getStock()` call.

### 6.2. Why Keep Retries Out of the API-Key Interceptor?

The interceptor's job is attaching the credential header. Retries belong at the operation layer to control method, body replayability, attempt count, and deadlines. Putting generic retries inside an interceptor risks replaying POSTs or multiplying retries with other SDKs.

## 7. DTO and Typed Errors: Preserving HTTP, Network, and Contract Distinctions

### 7.1. StockResponse.java

~~~java
package com.example.inventory;

public record StockResponse(
        String sku,
        String warehouse,
        Integer availableUnits) {}
~~~

Use `Integer` instead of `int` to detect omitted fields. If JSON omits `availableUnits`, Jackson binds `null` rather than masking it as 0. Under the sample contract, stock must be non-negative, and SKU and warehouse must match the request.

### 7.2. DependencyStatusException.java

~~~java
package com.example.inventory;

public final class DependencyStatusException
        extends RuntimeException {

    private final int status;
    private final String retryAfter;

    public DependencyStatusException(
            int status, String retryAfter) {
        super("Inventory provider returned HTTP " + status);
        this.status = status;
        this.retryAfter = retryAfter;
    }

    public int status() {
        return status;
    }

    public String retryAfter() {
        return retryAfter;
    }
}
~~~

`retryAfter` retains only the `Retry-After` header, which production should length-cap and validate rather than storing full headers or raw error bodies. The lesson keeps the raw string to demonstrate 429 testing; production should parse a typed value, cap length, and handle HTTP-date/clock skew.

### 7.3. The Other Two Exceptions

~~~java
// DependencyTransportException.java
package com.example.inventory;

public final class DependencyTransportException
        extends RuntimeException {
    public DependencyTransportException(Throwable cause) {
        super("Inventory transport failure", cause);
    }
}
~~~

~~~java
// DependencyContractException.java
package com.example.inventory;

public final class DependencyContractException
        extends RuntimeException {
    public DependencyContractException(String reason) {
        super("Inventory response contract error: " + reason);
    }

    public DependencyContractException(Throwable cause) {
        super("Inventory cannot decode response", cause);
    }
}
~~~

**Never** embed raw URLs with PII, API keys, `Authorization` headers, full JSON error bodies, or query tokens inside exception messages. When logging stack traces, remember cause chains can carry request details and configure redaction. A `DependencyTransportException` carries no HTTP status because no valid HTTP response was received.

## 8. Synchronous InventoryClient With Status Mapping and Validation

~~~java
package com.example.inventory;

import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.ResourceAccessException;

public final class InventoryClient {
    private final RestClient http;

    public InventoryClient(RestClient http) {
        this.http = http;
    }

    public StockResponse getStock(String sku, String warehouse) {
        if (sku == null
                || !sku.matches("[A-Za-z0-9_-]{1,64}")
                || warehouse == null
                || !warehouse.matches("[A-Z]{2,8}")) {
            throw new IllegalArgumentException(
                    "Invalid SKU or warehouse");
        }

        try {
            StockResponse value = http.get()
                    .uri(builder -> builder
                            .path("/v1/stock/{sku}")
                            .queryParam("warehouse", warehouse)
                            .build(sku))
                    .retrieve()
                    .onStatus(status -> status.value() >= 300,
                            (request, response) -> {
                                // Do not read unbounded error bodies.
                                String retryAfter = response.getHeaders()
                                        .getFirst("Retry-After");

                                throw new DependencyStatusException(
                                        response.getStatusCode().value(),
                                        retryAfter);
                            })
                    .body(StockResponse.class);

            if (value == null
                    || !sku.equals(value.sku())
                    || !warehouse.equals(value.warehouse())
                    || value.availableUnits() == null
                    || value.availableUnits() < 0) {
                throw new DependencyContractException(
                        "empty/missing/inconsistent stock fields");
            }

            return value;
        } catch (ResourceAccessException io) {
            throw new DependencyTransportException(io);
        } catch (RestClientException decoding) {
            throw new DependencyContractException(decoding);
        }
    }
}
~~~

### 8.1. Why Not Check Status Alone?

- HTTP 200 can contain `{"availableUnits":null}`, an empty body, or malformed JSON.
- HTTP 204 succeeds at the HTTP level yet **violates** a stock GET contract requiring JSON.
- HTTP 302 carries `Location` instead of stock JSON; with redirects disabled, the adapter must classify it rather than trying to parse it.
- HTTP 404 must not be retried to "wait for the item to appear" unless eventual consistency is part of the provider contract.
- HTTP 429/503 preserve status and `Retry-After` so the policy layer decides retries, rather than retrying inside the parser.

### 8.2. Limitations of the Sample Error Mapping

`RestClientException` is Spring's REST client exception family. `ResourceAccessException` typically wraps transport/I/O failures, though exact subtypes vary by request factory/version; verify with real tests. If a custom message converter throws an unchecked exception outside that family, map it deliberately without swallowing programming bugs.

### 8.3. URI Encoding and Security

Here path variable `sku` is allowlisted and `warehouse` is a short code. If a vendor allows Unicode or reserved characters, use URI-template encoding per contract instead of manual string concatenation. Never accept raw absolute URIs from users; a `RestClient` holding an API key must call only trusted configured origins.

## 9. Setting Up a Per-Test Reusable MockWebServer Fixture

### 9.1. JUnit 5 Lifecycle

~~~java
package com.example.inventory;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.concurrent.TimeUnit;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class InventoryClientHttpTest {
    private MockWebServer server;
    private InventoryClient inventory;

    @BeforeEach
    void setUp() throws Exception {
        server = new MockWebServer();
        server.start();

        inventory = new InventoryClient(
                InventoryClientFactory.create(
                        server.url("/").uri(),
                        "inventory-test-key",
                        Duration.ofMillis(300),
                        Duration.ofMillis(800)));
    }

    @AfterEach
    void tearDown() throws Exception {
        if (server != null) {
            server.shutdown();
        }
    }

    private void enqueueStock() {
        server.enqueue(new MockResponse()
                .setResponseCode(200)
                .addHeader("Content-Type", "application/json")
                .setBody("""
                        {"sku":"SKU-17",
                         "warehouse":"HCM",
                         "availableUnits":12}
                        """));
    }

    @Test
    void happyPathIsOneGetWithExpectedHeaders() throws Exception {
        enqueueStock();

        StockResponse stock =
                inventory.getStock("SKU-17", "HCM");

        assertEquals(12, stock.availableUnits());

        RecordedRequest request =
                server.takeRequest(1, TimeUnit.SECONDS);

        assertNotNull(request);
        assertEquals("GET", request.getMethod());
        assertEquals(
                "/v1/stock/SKU-17?warehouse=HCM",
                request.getPath());
        assertEquals("inventory-test-key",
                request.getHeader("X-Api-Key"));
        assertEquals(1, server.getRequestCount());
    }
}
~~~

Place subsequent test methods in this same class to share the fixture; many snippets below are test methods to insert here. With `MockWebServer` 4.x, `MockResponse` APIs such as `setHeadersDelay`, `setBodyDelay`, and `throttleBody` are present in 4.x. For other major versions, check the Javadoc matching your pinned dependency.

### 9.2. Never Hardcode Ports

`server.url("/")` supplies a URI with the dynamic port. Parallel tests will not collide on port 8080 or 8089. Never point tests at a hardcoded `localhost` port assuming a running service; inject the fake base URL into the HTTP client.

### 9.3. Never Wait Forever on takeRequest

Use `takeRequest(1, TimeUnit.SECONDS)` or a generous bounded deadline so tests fail promptly if the client sends nothing. For async requests, use bounded latches/awaits; never rely on `Thread.sleep` as a default synchronization tool.

## 10. Simulating HTTP Errors: 404, 429, 500, and 503

### 10.1. 404 and 400 Do Not Retry

~~~java
@Test
void notFoundStaysHttpStatusError() {
    server.enqueue(new MockResponse().setResponseCode(404));

    DependencyStatusException error = assertThrows(
            DependencyStatusException.class,
            () -> inventory.getStock("SKU-17", "HCM"));

    assertEquals(404, error.status());
    assertEquals(1, server.getRequestCount());
}
~~~

HTTP 404 is a meaningful response. The client must not coerce it to `null` or stock 0 unless business contracts explicitly require that mapping.

### 10.2. 429 Preserves Retry-After

~~~java
@Test
void rateLimitKeepsHeaderForPolicyLayer() {
    server.enqueue(new MockResponse()
            .setResponseCode(429)
            .addHeader("Retry-After", "2"));

    DependencyStatusException error = assertThrows(
            DependencyStatusException.class,
            () -> inventory.getStock("SKU-17", "HCM"));

    assertEquals(429, error.status());
    assertEquals("2", error.retryAfter());
    assertEquals(1, server.getRequestCount());
}
~~~

**Significance:** the baseline adapter returns a typed status error rather than sleeping 2 seconds and resending. The higher-level retry policy decides whether enough deadline remains to wait; if not, fail fast as rate-limited. `Retry-After` can be delta-seconds or an HTTP-date—parse both when implementing policy.

### 10.3. 503 and 500

~~~java
@Test
void serviceUnavailableIsNotTransportFailure() {
    server.enqueue(new MockResponse()
            .setResponseCode(503)
            .addHeader("Retry-After", "1"));

    DependencyStatusException error = assertThrows(
            DependencyStatusException.class,
            () -> inventory.getStock("SKU-17", "HCM"));

    assertEquals(503, error.status());
    assertEquals("1", error.retryAfter());
    assertEquals(1, server.getRequestCount());
}
~~~

Never turn HTTP 503 into a fake `IOException`; losing the HTTP status prevents the policy layer from distinguishing HTTP retries from transport failures.

### 10.4. 401/403 and Authentication

If the fake provider returns 401/403, verify `X-Api-Key` is present with the **test-only** value. Never call a token-refresh endpoint automatically (an API key is not an OAuth refresh token). Repeatedly sending 401 with the same bad API key adds load and masks credential defects.

## 11. Malformed JSON, Empty Responses, and Truncation

### 11.1. Missing Required Field

~~~java
@Test
void missingStockCountFailsContract() {
    server.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("""
                    {"sku":"SKU-17",
                     "warehouse":"HCM"}
                    """));

    assertThrows(DependencyContractException.class,
            () -> inventory.getStock("SKU-17", "HCM"));
}
~~~

Boxed `Integer` in the DTO separates a missing field from 0. Primitive `int` can silently default to 0 depending on the deserializer, hiding provider bugs.

### 11.2. Invalid JSON

~~~java
@Test
void malformedJsonFailsDecode() {
    server.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("{ malformed json"));

    assertThrows(DependencyContractException.class,
            () -> inventory.getStock("SKU-17", "HCM"));
}
~~~

### 11.3. No Content

~~~java
@Test
void noContentViolatesStockContract() {
    server.enqueue(new MockResponse()
            .setResponseCode(204));

    assertThrows(DependencyContractException.class,
            () -> inventory.getStock("SKU-17", "HCM"));
}
~~~

### 11.4. Wrong Content-Type and Oversized Bodies

Add cases for `Content-Type: text/html`, JSON parser errors, a 1 MB body when the contract expects tiny JSON, zip bombs, or abnormally large payloads. Adapters need byte/buffer caps for untrusted inputs. Use `retrieve().body(StockResponse.class)` only for small bounded payloads; large responses need streaming with byte caps and lifecycle-managed stream closing.

### 11.5. Dropping the Connection Mid-Body

MockWebServer socket policies (depending on version) can send a partial body and disconnect. Tests must verify no `StockResponse` is returned on incomplete JSON, typed failures are raised, and resources are released. Never assume JSON is valid just because HTTP 200 headers arrived.

## 12. Delayed Response Headers: Observing Timeouts

### 12.1. Setting Delay Greater Than Timeout

~~~java
@Test
void slowHeadersDoNotBlockForever() {
    server.enqueue(new MockResponse()
            .setResponseCode(200)
            .setHeadersDelay(
                    1600, TimeUnit.MILLISECONDS)
            .addHeader("Content-Type", "application/json")
            .setBody("""
                    {"sku":"SKU-17",
                     "warehouse":"HCM",
                     "availableUnits":12}
                    """));

    assertThrows(
            DependencyTransportException.class,
            () -> inventory.getStock("SKU-17", "HCM"));

    assertEquals(1, server.getRequestCount());
}
~~~

In the fixture, read timeout is 800 ms while header delay is 1600 ms. The test verifies the **outcome** without asserting exact wall-clock 800 ms due to OS scheduling, GC, and CI load jitter. If the chosen JDK/Spring transport does not trigger read timeout in the expected phase, this test reveals the mismatch so you can adjust request factory or timeout settings.

### 12.2. Header Delay Differs From Connect Delay

The fake server already accepted the TCP connection, read the request, and then delayed the response. That exercises a **response/header timeout**, not DNS lookup or TCP connect timeout. To test connect timeouts, use a network fixture that drops SYN packets or a deterministic transport abstraction—never call `Thread.sleep` inside a server handler a "connect timeout".

### 12.3. Body Delay

~~~java
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .addHeader("Content-Type", "application/json")
        .setBodyDelay(1600, TimeUnit.MILLISECONDS)
        .setBody("""
                {"sku":"SKU-17",
                 "warehouse":"HCM",
                 "availableUnits":12}
                """));
~~~

Headers arrive before the body; `retrieve().body(StockResponse.class)` waits for the full body before returning the DTO. With JDK `BodyHandlers.ofInputStream()`, `send` may return once headers are ready while the body streams afterward; distinguish *headers-ready* from *body-complete*.

### 12.4. Throttled Body

~~~java
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .addHeader("Content-Type", "application/json")
        .throttleBody(32, 500, TimeUnit.MILLISECONDS)
        .setBody("""
                {"sku":"SKU-17",
                 "warehouse":"HCM",
                 "availableUnits":12}
                """));
~~~

Throttling can stretch total read time across many read intervals. A single read timeout may not bound total transfer duration if bytes trickle steadily; enforce an **overall deadline** and byte cap.

## 13. Socket Disconnects: Distinct From HTTP 503

A server can close the TCP connection before sending a response, after reading the request, or mid-body. The client then has no HTTP status. Never map every socket error to HTTP 503 and feed it into HTTP retry rules.

### 13.1. Disconnect After Request

~~~java
import okhttp3.mockwebserver.SocketPolicy;

@Test
void disconnectAfterRequestProducesTransportFailure() {
    server.enqueue(new MockResponse()
            .setSocketPolicy(
                    SocketPolicy.DISCONNECT_AFTER_REQUEST));

    assertThrows(DependencyTransportException.class,
            () -> inventory.getStock("SKU-17", "HCM"));
}
~~~

**Important:** HTTP transports can automatically retry GETs on connection reset depending on JDK/library version and keep-alive state. To assert exact physical request counts, check both the request journal and transport auto-retry settings. Catching an `IOException` does not automatically prove `server.getRequestCount()==1`; verify behavior on your stack.

### 13.2. Disconnect Immediately on Connection Open

~~~java
server.enqueue(new MockResponse()
        .setSocketPolicy(SocketPolicy.DISCONNECT_AT_START));
~~~

If the server closes the socket before reading the HTTP request line, the request journal may be empty. Assert a typed transport outcome and finite timeout, not always a recorded request.

### 13.3. NO_RESPONSE

~~~java
server.enqueue(new MockResponse()
        .setSocketPolicy(SocketPolicy.NO_RESPONSE));
~~~

Never use `NO_RESPONSE` on a client without timeouts: the test will hang. Teardown must shut down the server, release streams, and abort pending operations.

### 13.4. Truncated Body

Use a disconnect-during-body socket policy (where supported by your version) or a custom response stream closing mid-body. Verify no `StockResponse` is returned from partial JSON and connections/body resources are released. HTTP 200 headers never guarantee a complete body.

### 13.5. Unknown Remote Outcome

For stock GETs, replay may be valid per contract. For reservation POSTs, a socket disconnect **after the server already processed the request** leaves the client ignorant of whether the business operation committed. Require idempotency, deduplication, or reconciliation on the server before safely retrying.

## 14. Bounded Retries and Avoiding Load Amplification

A sound retry policy combines:

- An allowlist of retryable status/transport errors.
- A cap on physical attempts including the initial send.
- Backoff, jitter, and a max delay cap.
- Honoring `Retry-After` on 429/503 per provider contract.
- A deadline spanning the whole logical operation, not just read timeout.
- Cancellation stopping remaining attempts.
- Operation/method/body replay safety.
- Separate metrics for logical calls vs. physical attempts.
- A single primary retry owner across proxy, SDK, HTTP adapter, and application.

### 14.1. Never Retry Every Error

| Outcome | GET stock | Reason |
| --- | --- | --- |
| 200 valid | Stop | Success |
| 400 | No | Invalid request |
| 401/403 | No blind HTTP retry | Credential/permission issue |
| 404 | No | Item absent |
| 409/412 | Not by default | Conflict/precondition |
| 429 | Conditional | Honor `Retry-After` and deadline |
| 500 | Per contract | May be persistent failure |
| 502/503/504 | Possibly | Transient dependency fault |
| Invalid TLS certificate | No | Security/config error |
| DNS failure | Conditional | May be config or transient |
| Socket reset | Possible for GET | Transport may auto-retry |
| JSON contract error | No | Retrying masks schema regression |

### 14.2. Retry Amplification

100 inbound requests with max 3 attempts each generate up to 300 outbound attempts during an outage; if a gateway also retries twice, attempts reach 600. Backoff spreads load over time yet **does not cap peak concurrency** if traffic rises. Pair with rate limits, bulkheads, or circuit breakers per architecture.

## 15. Bounded GET Retry With a Delay Abstraction

The example below retries **HTTP 503 only for stock GETs**, without auto-retrying 429 or arbitrary transport failures. Keeping it focused makes exact max-attempt verification clear. This is not yet production-ready: it lacks overall deadlines, jitter, and a `Retry-After` parser.

### 15.1. RetryDelay.java

~~~java
package com.example.inventory;

import java.time.Duration;

@FunctionalInterface
public interface RetryDelay {
    void pause(Duration duration) throws InterruptedException;
}
~~~

### 15.2. RetryingInventoryGet.java

~~~java
package com.example.inventory;

import java.time.Duration;
import java.util.concurrent.CancellationException;

public final class RetryingInventoryGet {
    private final InventoryClient delegate;
    private final RetryDelay delay;
    private final int maxAttempts;
    private final Duration baseBackoff;

    public RetryingInventoryGet(
            InventoryClient delegate,
            RetryDelay delay,
            int maxAttempts,
            Duration baseBackoff) {
        if (delegate == null || delay == null
                || maxAttempts < 1 || maxAttempts > 5
                || baseBackoff == null
                || baseBackoff.isNegative()) {
            throw new IllegalArgumentException("Invalid retry config");
        }
        this.delegate = delegate;
        this.delay = delay;
        this.maxAttempts = maxAttempts;
        this.baseBackoff = baseBackoff;
    }

    public StockResponse getStock(String sku, String warehouse) {
        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            if (Thread.currentThread().isInterrupted()) {
                throw new CancellationException("Cancelled");
            }

            try {
                return delegate.getStock(sku, warehouse);
            } catch (DependencyStatusException failure) {
                if (failure.status() != 503
                        || attempt == maxAttempts) {
                    throw failure;
                }

                Duration pause =
                        baseBackoff.multipliedBy(attempt);

                try {
                    delay.pause(pause);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw new CancellationException(
                            "Retry interrupted");
                }
            }
        }
        throw new IllegalStateException("Unreachable");
    }
}
~~~

`baseBackoff.multipliedBy(attempt)` is **linear** backoff, not exponential. Production should add a max cap, jitter, remaining-deadline checks, cancellation, and rate limiting; guard against `Duration` overflow and never run blocking sleeps on an event loop.

### 15.3. Test 503 Then 200: No Real Sleeping

~~~java
@Test
void retries503ExactlyOnce() {
    server.enqueue(new MockResponse().setResponseCode(503));
    enqueueStock();

    java.util.List<Duration> waits =
            new java.util.ArrayList<>();

    RetryingInventoryGet retrying =
            new RetryingInventoryGet(
                    inventory,
                    duration -> { waits.add(duration); },
                    2, Duration.ofMillis(50));

    StockResponse result =
            retrying.getStock("SKU-17", "HCM");

    assertEquals(12, result.availableUnits());
    assertEquals(2, server.getRequestCount());
    assertEquals(
            java.util.List.of(Duration.ofMillis(50)), waits);
}
~~~

### 15.4. Test Max Attempts and Non-Retryable 404

~~~java
@Test
void stopsAfterTwo503Responses() {
    server.enqueue(new MockResponse().setResponseCode(503));
    server.enqueue(new MockResponse().setResponseCode(503));
    server.enqueue(new MockResponse().setResponseCode(200));

    RetryingInventoryGet retrying =
            new RetryingInventoryGet(
                    inventory, ignored -> {},
                    2, Duration.ofMillis(20));

    DependencyStatusException failure = assertThrows(
            DependencyStatusException.class,
            () -> retrying.getStock("SKU-17", "HCM"));

    assertEquals(503, failure.status());
    assertEquals(2, server.getRequestCount());
}

@Test
void neverRetries404() {
    server.enqueue(new MockResponse().setResponseCode(404));
    server.enqueue(new MockResponse().setResponseCode(200));

    RetryingInventoryGet retrying =
            new RetryingInventoryGet(
                    inventory, ignored -> {},
                    3, Duration.ofMillis(20));

    DependencyStatusException failure = assertThrows(
            DependencyStatusException.class,
            () -> retrying.getStock("SKU-17", "HCM"));

    assertEquals(404, failure.status());
    assertEquals(1, server.getRequestCount());
}
~~~

The 200 in the third/second slot acts as a "trap": if the policy issues extra attempts, request count rises and the test fails. Also check transport auto-retries on socket errors, since wrapper attempt counts can differ from physical HTTP requests.

## 16. Retry-After on HTTP 429 and Overall Deadlines

HTTP `Retry-After` can carry delta-seconds or an HTTP-date. On `429` + `Retry-After: 2`, retrying after 50 ms just because default exponential backoff says 50 ms violates server guidance. Wait at least ~2 seconds—but only if the overall deadline allows.

### 16.1. Parsing Both Standard Retry-After Formats

~~~java
package com.example.inventory;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.util.Optional;

public final class RetryAfterParser {
    private RetryAfterParser() {}

    public static Optional<Duration> parse(
            String value, Clock clock) {
        if (value == null || value.isBlank()
                || value.length() > 128) {
            return Optional.empty();
        }
        String text = value.trim();

        try {
            long seconds = Long.parseLong(text);
            if (seconds < 0) return Optional.empty();
            return Optional.of(Duration.ofSeconds(seconds));
        } catch (NumberFormatException notSeconds) {
            try {
                Instant instant = ZonedDateTime.parse(
                        text, DateTimeFormatter.RFC_1123_DATE_TIME)
                        .toInstant();
                Duration wait = Duration.between(
                        clock.instant(), instant);
                return Optional.of(
                        wait.isNegative() ? Duration.ZERO : wait);
            } catch (RuntimeException notHttpDate) {
                return Optional.empty();
            }
        }
    }
}
~~~

In production, cap max acceptable delays, reject oversized headers and invalid values, sync clocks, and enforce retry counts and deadlines. Never block a thread indefinitely because a server sent a date years in the future.

### 16.2. Fake Clock for Deterministic Tests

~~~java
Clock fixed = Clock.fixed(
        java.time.Instant.parse("2026-01-01T00:00:00Z"),
        java.time.ZoneOffset.UTC);

assertEquals(
        Duration.ofSeconds(2),
        RetryAfterParser.parse("2", fixed).orElseThrow());

assertEquals(
        Duration.ofSeconds(3),
        RetryAfterParser.parse(
                "Thu, 01 Jan 2026 00:00:03 GMT",
                fixed).orElseThrow());

assertTrue(RetryAfterParser
        .parse("invalid", fixed).isEmpty());
~~~

### 16.3. Deadline-Driven Decisions

If remaining budget is 1 second while the provider asks for `Retry-After: 2`, **do not retry**. If the budget is 10 seconds, policy may wait as requested, still respecting max attempts and concurrency limits. Inject a monotonic `Ticker` and `RetryDelay` so deadline tests run instantaneously without real sleeps.

Measure overall deadlines using monotonic time (e.g., `System.nanoTime`) for elapsed durations. Use `Clock` for HTTP-date/UTC timestamps—never wall-clock time for elapsed durations when system clocks can jump.

## 17. POST Mutations and Unknown Outcomes

Inventory also exposes a reservation endpoint:

~~~http
POST /v1/reservations HTTP/1.1
X-Api-Key: inventory-test-key
Idempotency-Key: reservation-op-17
Content-Type: application/json

{"sku":"SKU-17","quantity":2,"orderId":"order-17"}
~~~

**Never infer** from HTTP method POST or an endpoint name that an operation is idempotent. Only when the provider documents an idempotency-key scope, TTL, and deduplication contract should you replay with the **same key and body**. Otherwise send once and reconcile.

### 17.1. Timeout After Server Commit

~~~text
Client POST reservation
  -> server receives and commits
  -> response lost / TCP reset
  -> client sees IOException
  -> remote outcome UNKNOWN
~~~

If the client retries POST without server deduplication, it can create two reservations. Never register a generic retry interceptor across all HTTP methods.

### 17.2. Testing That POST Does Not Replay

~~~java
server.enqueue(new MockResponse()
        .setSocketPolicy(SocketPolicy.DISCONNECT_AFTER_REQUEST));

assertThrows(
        DependencyTransportException.class,
        () -> reservationClient.reserve(command));
~~~

This is a **test sketch** for an extended reservation adapter; `reservationClient` and `command` are not part of the GET baseline. Asserting exact `requestCount == 1` requires checking transport auto-retry settings, because some HTTP libraries automatically retry on connection reset. If automatic retries cannot be disabled on a transport, configure an explicit transport or mock layer and inspect the request journal.

### 17.3. Stream Replayability

One-shot `InputStream` or `Publisher` bodies can be consumed on the first attempt. Even when the server supports idempotency, retry only if the body can replay **identical bytes**, credentials/signatures remain valid per contract, and deadline remains.

## 18. Simulating an Overloaded Service: 429, 503, and Request Bursts

Simulating overload differs from delaying a single response. An overloaded provider can **shed load early** with 429/503 or slow down gradually as queues grow. Each pattern demands its own response policy.

### 18.1. MockWebServer Dispatcher by Request Ordinal

Response queues fit sequential attempts. For concurrent requests or method/path rules, use a `Dispatcher`:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import okhttp3.mockwebserver.Dispatcher;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.RecordedRequest;

AtomicInteger calls = new AtomicInteger();

server.setDispatcher(new Dispatcher() {
    @Override
    public MockResponse dispatch(RecordedRequest request) {
        if (!"GET".equals(request.getMethod())
                || request.getPath() == null
                || !request.getPath().startsWith("/v1/stock/")) {
            return new MockResponse().setResponseCode(404);
        }

        int ordinal = calls.incrementAndGet();

        if (ordinal <= 3) {
            return new MockResponse()
                    .setResponseCode(503)
                    .addHeader("Retry-After", "1");
        }
        if (ordinal <= 6) {
            return new MockResponse()
                    .setResponseCode(429)
                    .addHeader("Retry-After", "2");
        }
        return new MockResponse()
                .setResponseCode(200)
                .addHeader("Content-Type", "application/json")
                .setBody("""
                        {"sku":"SKU-17",
                         "warehouse":"HCM",
                         "availableUnits":12}
                        """);
    }
});
~~~

Note: ordinals reflect concurrent request **arrival order at the server**, not client task submission order. Never write tests assuming request A gets ordinal 1 simply because A was scheduled before B. To route responses by request identity, match correlation IDs or paths rather than ordinal index.

### 18.2. Simulating Long Queues

~~~java
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeadersDelay(1200, TimeUnit.MILLISECONDS)
        .addHeader("Content-Type", "application/json")
        .setBody("""
                {"sku":"SKU-17",
                 "warehouse":"HCM",
                 "availableUnits":12}
                """));
~~~

If 50 client threads block waiting 1.2 s simultaneously, `Order API`'s thread pool can exhaust before Inventory recovers. Timeouts do not cap concurrency; enforce bulkheads, rate limiters, and backpressure at application boundaries.

### 18.3. Computing Retry Impact Under 429

Suppose a provider quota allows only 10 requests/s, while the app receives 100 requests/s and allows 3 attempts each: peak load can hit 300 requests/s under uncontrolled retries. A 429 signals **back off** or shed load, never burst even more immediate requests.

### 18.4. Measuring 429 and 503 Separately

- 429: quota/rate limit; check `Retry-After`, shared rate limiters, and caller budgets.
- 503: dependency unavailable/overloaded; check circuit breakers, bounded retries, and recovery.
- 500: general server error; do not automatically assume overload.
- Timeout: consumed wall time and client slot; track timeout/queue metrics.
- Pool acquisition timeout: local resource exhaustion that can happen even when the provider is healthy.

## 19. Bulkhead: Bounding Concurrent Calls

A bulkhead works like a ship's watertight compartment: when Inventory slows down, prevent all application threads/connections from piling into Inventory. Wrap operations with a small-capacity semaphore; when slots are full, fail fast with a typed local-overload outcome or wait very briefly within deadline.

### 19.1. BoundedStockLookup.java

~~~java
package com.example.inventory;

import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.function.BiFunction;

public final class BoundedStockLookup {
    private final BiFunction<String, String, StockResponse> delegate;
    private final Semaphore permits;

    public BoundedStockLookup(
            BiFunction<String, String, StockResponse> delegate,
            int maxConcurrent) {
        if (delegate == null || maxConcurrent < 1) {
            throw new IllegalArgumentException("Invalid bulkhead");
        }
        this.delegate = delegate;
        this.permits = new Semaphore(maxConcurrent);
    }

    public StockResponse getStock(String sku, String warehouse) {
        if (!permits.tryAcquire()) {
            throw new RejectedExecutionException(
                    "Inventory bulkhead is full");
        }
        try {
            return delegate.apply(sku, warehouse);
        } finally {
            permits.release();
        }
    }
}
~~~

Attach to the adapter via method reference:

~~~java
BoundedStockLookup bounded = new BoundedStockLookup(
        inventory::getStock, 8);

StockResponse stock = bounded.getStock("SKU-17", "HCM");
~~~

When the bulkhead is full, **do not** call the provider; avoid parking huge numbers of threads waiting for slots. If business rules require short queueing, bound both queue length and wait deadline—never allow unbounded queues.

### 19.2. Testing Concurrency Without Sleep

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.RejectedExecutionException;

@Test
void bulkheadRejectsSecondConcurrentOperation()
        throws Exception {
    CountDownLatch entered = new CountDownLatch(1);
    CountDownLatch release = new CountDownLatch(1);

    BoundedStockLookup bounded = new BoundedStockLookup(
            (sku, warehouse) -> {
                entered.countDown();
                try {
                    if (!release.await(2, TimeUnit.SECONDS)) {
                        throw new IllegalStateException(
                                "Test latch deadline");
                    }
                } catch (InterruptedException error) {
                    Thread.currentThread().interrupt();
                    throw new java.util.concurrent.CancellationException();
                }
                return new StockResponse(sku, warehouse, 12);
            }, 1);

    var executor = Executors.newSingleThreadExecutor();
    try {
        var first = executor.submit(
                () -> bounded.getStock("SKU-17", "HCM"));

        assertTrue(entered.await(1, TimeUnit.SECONDS));

        assertThrows(RejectedExecutionException.class,
                () -> bounded.getStock("SKU-18", "HCM"));

        release.countDown();

        assertEquals(12,
                first.get(1, TimeUnit.SECONDS).availableUnits());

        assertEquals(12,
                bounded.getStock("SKU-19", "HCM").availableUnits());
    } finally {
        release.countDown();
        executor.shutdownNow();
    }
}
~~~

This tests **in-process** coordination, not real network throughput. It proves permits are released after success; add tests for exceptions and cancellations to verify `finally` always releases. Even with virtual threads, waiting on network I/O still consumes connections, memory, and dependency capacity, so bulkheads remain necessary.

### 19.3. Bulkhead Scope

Size capacities per provider or dependency group, never one global semaphore shared across unrelated services. An Inventory outage must not starve Billing or Auth slots. Consider per-tenant fairness in multi-tenant systems while keeping raw tenant IDs out of metric labels.

### 19.4. How Should Bulkheads Wrap Retries?

Holding a slot across the entire logical call including backoff keeps a permit occupied while sleeping between attempts. Acquiring a permit per attempt frees slots during backoff, yet can re-create burst pressure. Neither decorator order is universally best; pick based on latency/load goals and verify with tests.

## 20. Circuit Breaker: Stopping Calls to a Failing Dependency

A circuit breaker tracks failure ratios over a sliding window, trips open to fail calls immediately when a dependency fails persistently, and later admits limited half-open probes to test recovery. It **does not replace** timeouts, retries, or bulkheads.

### 20.1. State Machine

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Failure threshold reached
    OPEN --> HALF_OPEN: Cooldown elapsed
    HALF_OPEN --> CLOSED: Probe calls successful
    HALF_OPEN --> OPEN: Probe failed
~~~

- `CLOSED`: requests proceed, failures are recorded.
- `OPEN`: fails fast without hitting the provider.
- `HALF_OPEN`: permits a few probe calls; sufficient successes close the circuit, while a failure re-opens it.

### 20.2. Using Resilience4j in the Extension Exercise

This part is **optional**: add a compatible `resilience4j-circuitbreaker` dependency to your project—it is not included in the Gradle snippet in section 4.

~~~java
import java.time.Duration;
import java.util.function.Supplier;

import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import io.github.resilience4j.circuitbreaker.CallNotPermittedException;

CircuitBreakerConfig config = CircuitBreakerConfig.custom()
        .slidingWindowSize(4)
        .minimumNumberOfCalls(4)
        .failureRateThreshold(50.0f)
        .waitDurationInOpenState(Duration.ofSeconds(2))
        .permittedNumberOfCallsInHalfOpenState(1)
        .recordException(error ->
                error instanceof DependencyTransportException
                || (error instanceof DependencyStatusException status
                    && status.status() >= 500))
        .build();

CircuitBreaker breaker =
        CircuitBreaker.of("inventory", config);

Supplier<StockResponse> guarded =
        CircuitBreaker.decorateSupplier(
                breaker,
                () -> inventory.getStock("SKU-17", "HCM"));

try {
    StockResponse stock = guarded.get();
} catch (CallNotPermittedException open) {
    // Local load-shed / dependency temporarily unavailable.
}
~~~

For 401/403/404/429/contract errors, decide explicitly which count as failures vs. ignored/treated as non-outage outcomes. Default exception-recording rules vary across versions; verify your Resilience4j version and test breaker metrics.

### 20.3. Breakers Require Minimum Calls

Never trip a breaker on a single error during low traffic. Tune sliding window, `minimumNumberOfCalls`, `failureRateThreshold`, and `slowCallRateThreshold` to traffic profiles and SLOs. An HTTP 404 can be valid client input, not an indication of a provider outage.

### 20.4. Retry and Breaker Ordering

- `breaker(retry(http))`: the breaker observes the logical operation outcome rather than every individual attempt.
- `retry(breaker(http))`: the breaker sees every attempt and trips faster; retrying while the breaker is open causes needless extra rejections.

Pick an order and write tests verifying request counts and breaker state transitions. Never wrap a breaker both outside and inside simultaneously without understanding metric semantics.

### 20.5. Testing Breaker Recovery

For deterministic tests, use fake clocks or programmatic state-transition controls if supported, or unit-test policy with a mock state machine. Assert zero requests reach the fake provider in `OPEN`, only permitted probes run in `HALF_OPEN`, and success closes the breaker. Avoid relying on `Thread.sleep(2000)` in core tests, which causes flakiness.

## 21. Overload Testing: How Many Requests Are Actually Rejected?

A proper acceptance test verifies both **requests received by the provider** and **local rejections**.

Example: bulkhead limit 8, 20 logical calls arrive simultaneously, and the first 8 calls are held for 2 seconds by the fake provider. Expected:

- At most 8 operations execute inside the bulkhead.
- Remaining operations reject immediately or wait in a bounded queue per policy; never forward all 20 to the provider.
- Rejection counter increments with outcome `bulkhead_rejected`.
- No new attempts start after caller cancellation or deadline expiry.
- Once active calls finish, new requests reuse capacity cleanly.
- Under sustained failures, thread, connection, and queue counts stay bounded.

Use `CountDownLatch` or a controlled dispatcher holding 8 calls before releasing for deterministic tests. Never run an uncontrolled load test and assert an exact p95 as proof of production capacity.

### 21.1. Local Limits Differ From Provider Rate Limiters

Bulkheads cap concurrent operations; rate limiters cap requests per second/window. When requests are fast, a bulkhead of 8 can still fire thousands of requests/second. To stop 429s, add a client-side rate limiter matching provider quotas or coalesce/cache per contract rather than simply tuning semaphore permits.

### 21.2. Never Use Unbounded Queues

A queue of 10,000 requests waiting for a slow provider consumes memory, threads, and SLA latency. Enforce queue length bounds, bounded waits, or ingress rejection. Never enqueue expired-deadline requests only to run them too late.

## 22. Cancellation and Overall Deadlines: Stopping on Time

A client with per-attempt timeouts can still blow past its deadline by retrying multiple times or sleeping through backoffs. Once the caller cancels, no further attempts may start and no bulkhead slots may stay held.

### 22.1. Real Deadlines Must Propagate Across Layers

A logical operation has deadline `t0 + budget`. Before each attempt, verify enough time remains for connect/read/processing; before sleeping for backoff, compare planned delay against remaining budget. Never grant a fresh 800 ms timeout on a retry when only 100 ms remain on the overall deadline.

| Stage | Example latency | Remaining budget (started at 2,000 ms) |
| --- | ---: | ---: |
| Caller starts | 0 ms | 2,000 ms |
| Attempt 1 fails 503 | 500 ms | 1,500 ms |
| Backoff | 300 ms | 1,200 ms |
| Attempt 2 | 800 ms | 400 ms |
| Attempt 3 backoff needs 600 ms | Not run | **Insufficient budget, stop** |

This table illustrates logical budgeting; real timings also depend on parsing, scheduling, and monotonic clocks. Transport read timeouts alone never guarantee hard end-to-end deadlines.

### 22.2. JDK HttpClient: Distinguishing Headers-Ready From Body-Complete

~~~java
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(300))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder(
                URI.create("http://127.0.0.1:12345/v1/stock/SKU-17"))
        .timeout(Duration.ofSeconds(2))
        .GET()
        .build();

HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream stream = response.body()) {
    byte[] limited = stream.readNBytes(4097);

    if (limited.length > 4096) {
        throw new IllegalStateException("Response body too large");
    }
    // Decode and validate read bytes per JSON contract.
}
~~~

URL/port `12345` is merely a snippet placeholder: in integration tests, use `server.url(...)` rather than hardcoding ports. With `BodyHandlers.ofInputStream()`, `send()` can return when headers arrive while the body is still streaming; **close the `InputStream`** on completion or error so connections are released. For an absolute deadline spanning body streaming, enforce cancellation/timeouts on the body consumer—bounding bytes alone does not bound elapsed time.

### 22.3. WebClient Reactive Alternative

If the integration layer uses Spring `WebClient`/Reactor, cancellation must propagate through the subscription:

~~~java
import java.time.Duration;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import reactor.test.StepVerifier;

StepVerifier.create(
        webClient.get()
                .uri("/v1/stream")
                .retrieve()
                .bodyToFlux(DataBuffer.class)
                .doOnNext(DataBufferUtils::release), 0)
        .thenRequest(1)
        .thenCancel()
        .verify(Duration.ofSeconds(2));
~~~

This is a reactive test sketch requiring `reactor-test` and `WebClient` dependencies, with `webClient` backed by a test fixture. `DataBuffer` owns pooled memory in some transports; when consuming directly, obey release semantics. Never call `block()` on a Reactor Netty event loop. In production pipelines, cancellation must abort the request/body and free resources; inspect connection pools and metrics after cancellation.

### 22.4. Interrupts Are Not Magic

With blocking clients, `Thread.interrupt()` does not guarantee every transport operation aborts instantaneously. Combine finite transport timeouts, realistic worker cancellation semantics, and bounded isolation. Never cancel a shared token-refresh future when one caller cancels if other callers are awaiting that refresh.

## 23. Connection Reuse, Pooling, and Local Overload

### 23.1. Never Instantiate Clients per Request

Creating a new HTTP client per request wastes DNS/TCP/TLS setup, kills connection reuse, and leaks sockets/file descriptors. Use a singleton bean or reusable factory per provider. With JDK `HttpClient`, pooling is internal and lacks a universal `maxPoolSize` setting matching every third-party library. If bounding concurrent requests, a bulkhead is a separate policy layer—**never call a semaphore a pool acquire timeout**.

### 23.2. Pool Acquire Differs From Response Timeout

To test a connection pool acquire timeout accurately, use a pooled transport exposing max connections and pending-acquire timeouts (e.g., Apache HttpClient/HttpComponents or Reactor Netty), hold one connection open with an unread response body, and let a second request wait for a slot and time out acquiring. Calling `setHeadersDelay` on a fake server causes a response delay, not pool saturation.

### 23.3. Connection Leak Detection

After errors, cancellations, or large response bodies:

- Send another valid request to prove the client still works.
- Verify active/pending connections do not grow unboundedly.
- Monitor sockets, file descriptors, or pool metrics if exposed by the transport.
- Properly close `InputStream`/`CloseableHttpResponse` or release `DataBuffer`s.
- Do not assert idle keep-alive connections equal 0—idle pooled connections are normal.

### 23.4. Test HTTP/2 and Proxies If Production Uses Them

MockWebServer/transports may default to HTTP/1.1; never assume tests cover HTTP/2 multiplexing automatically. If production uses HTTP/2, TLS, mTLS, or proxies, write dedicated fixtures verifying origins, certificates, and redirects. Never disable hostname verification or use trust-all TLS just to make fault tests pass.

## 24. Fallbacks, Degradation, and Business Semantics

Fallbacks must never turn dependency outages into false business facts.

### 24.1. Stock 0 Is Not a Safe Generic Fallback

Wrong: Inventory times out and the app returns `availableUnits=0`, displaying "out of stock." That misleads users and hides outages. Without trustworthy data, return an explicit temporary-unavailable state or a degraded response carrying a clear staleness/fallback marker.

### 24.2. Stale Caches Only Per Contract

A read-only catalog page may tolerate a cached stock snapshot within a TTL if the business approves and the UI flags stale data. Yet **reserve/sell** operations normally require live inventory checks or synchronous transactions; never place reservations based on stale numbers without an explicit contract.

### 24.3. Circuit Breaker OPEN

When the breaker is open, the application may:

- Return a typed dependency-temporarily-unavailable error.
- Serve stale cache with explicit provenance and TTL if approved.
- Fail over to an approved secondary source meeting security/contract guarantees.
- Enqueue work with bounded capacity, deadlines, and idempotency if business semantics allow.

**Never** fail open on authorization, payments, or inventory reservations when doing so risks unsafe side effects.

### 24.4. Never Inject Faults Blindly

Run chaos/fault injection only in local, test, or approved staging environments with controlled blast radii—never intentionally overload production vendors. Feature flags and kill switches need clear owners, audits, and rollback paths.

## 25. Metrics, Logs, and Traces for Evaluation

### 25.1. Minimum Instrumentation Set

| Signal | Purpose |
| --- | --- |
| `outbound_http_attempts_total` | Physical attempts per dependency/outcome |
| `outbound_logical_calls_total` | Logical operation count |
| `outbound_http_duration_seconds` | Latency per HTTP exchange |
| `logical_operation_duration_seconds` | Latency including retries/backoff |
| `outbound_timeout_total` | Timeouts per provider/phase if classifiable |
| `outbound_retry_total` | Permitted retry attempts |
| `outbound_retry_exhausted_total` | Retries stopped by cap or deadline |
| `outbound_rate_limited_total` | 429 and `Retry-After` handling |
| `outbound_bulkhead_rejected_total` | Locally rejected calls |
| `outbound_circuit_breaker_state` | `CLOSED`/`OPEN`/`HALF_OPEN` |
| `outbound_contract_error_total` | Malformed / missing-field responses |
| `outbound_inflight_requests` | Active concurrent operations |
| `outbound_response_bytes` | Bounded response size histogram |

These names are **instrumentation suggestions**, not all automatically emitted by Spring. `http.client.requests` can be emitted automatically by Spring/Micrometer when using instrumented builders/registries; creating `RestClient.builder()` manually in tests does not automatically wire Observations.

### 25.2. Low-Cardinality Labels

Use bounded sets like `dependency=inventory`, `route=/v1/stock/{sku}`, `method=GET`, `outcome=http_503/timeout/contract_error`, and `retry_reason`. Never use raw SKUs, tenant IDs, user IDs, token values, full URLs, or exception messages as metric labels.

### 25.3. Safe Event Log

~~~json
{
  "event": "outbound_dependency_attempt",
  "dependency": "inventory",
  "route": "/v1/stock/{sku}",
  "method": "GET",
  "attempt": 2,
  "status": 503,
  "timeout_phase": null,
  "elapsed_ms": 820,
  "retry_decision": "stop_deadline",
  "circuit_state": "CLOSED",
  "bulkhead_rejected": false,
  "outcome": "dependency_unavailable"
}
~~~

Never log `X-Api-Key`, `Authorization`, `Cookie`, raw headers, raw request/response bodies, or full stack traces containing secrets. Use a random/opaque correlation ID across attempts; never embed `orderId` or customer identifiers in default trace attributes.

### 25.4. Investigation Timeline

~~~text
logical request Q-001, deadline=2000ms
  attempt=1 GET /v1/stock/{sku} -> 503, 320ms
  retry pause=200ms
  attempt=2 GET /v1/stock/{sku} -> headers delayed, timeout 800ms
  remaining budget=680ms
  policy: stop / fail with dependency unavailable
  total logical latency=1320ms plus local processing
~~~

Numbers are illustrative only; real traces must use monotonic clocks and accurate timestamps. HTTP 503 is not a transport timeout; distinguish both outcomes even within the same operation.

## 26. Phased Workflow From Simple to Controlled

### Phase A — Baseline

1. Create a Java 21 Spring Boot project; add dependencies with aligned versions.
2. Write `InventoryClientFactory` with dynamic base URL, fake credential, connect/read timeouts, and `Redirect.NEVER`.
3. Write `StockResponse`, typed exceptions, and `InventoryClient`.
4. Set up a per-test `MockWebServer` fixture on a dynamic port.
5. Run F01–F06: happy path, missing fields, invalid JSON, 204, 404, auth error.
6. Assert method, path, query, `X-Api-Key`, and physical request count.

### Phase B — Slow Network and Transport Faults

7. Implement F10–F15: header delay, body delay, throttling, disconnect, no response.
8. Verify timeout outcomes and non-hanging teardown; verify resource lifecycle.
9. Document differences among connect timeout, response/header timeout, and body timeout.
10. Keep redirects disabled; verify F17 never sends `X-Api-Key` to cross-origin `Location`.
11. Verify JDK `HttpClient` streaming body close and cancellation if used.

### Phase C — Resilience Policy

12. Implement bounded GET retries (F08–F09) and verify attempt counts without real sleeps.
13. Parse `Retry-After` and test 429 + deadlines; never retry if budget is insufficient.
14. Add monotonic overall deadlines and cancellation propagation.
15. Add bulkhead concurrency bounds; verify rejection and slot release.
16. Add circuit breaker; verify `OPEN`/`HALF_OPEN`/`CLOSED` using fake state/time.
17. Simulate overload bursts with a `Dispatcher` and compare provider requests vs. local rejections.

### Phase D — Business Correctness and Observability

18. Sketch the POST reservation adapter; prove zero retries on unknown remote outcomes.
19. Configure safe metrics/traces and a per-provider error dashboard.
20. Practice the runbook: rising 429s, sustained 503s, timeouts, and local bulkhead saturation.
21. Restore the fake server to 200; verify breaker recovery and zero leaked resources.
22. Write an experiment report comparing expected vs. observed and stating lab limitations.

### 26.1. Running the Tests

In a Gradle project with the wrapper:

~~~bash
./gradlew test
~~~

On Windows PowerShell:

~~~powershell
.\gradlew.bat test
~~~

These commands are for learners in their practice project; this guide **does not claim builds/tests have been run**. If using Maven, run the equivalent Maven command. Never run chaos load tests against real providers.

## 27. Runbook When a Provider Is Slow, Failing, or Overloaded

### 27.1. Gather Facts

- When did errors start—after a deploy/config change or on the vendor side?
- Are 429, 503, 5xx, timeouts, or connection resets rising?
- Is one region/pod/tenant affected or the entire fleet?
- Is outbound request rate climbing due to retry amplification?
- What are max in-flight counts, bulkhead rejections, thread pools, and pool pending counts?
- Is the breaker `CLOSED`/`OPEN`/`HALF_OPEN`, and are probes succeeding?
- Are caller deadlines expiring before retries finish?
- Are 401/403 spiking in isolation (credential/permission issue)?

### 27.2. Separating HTTP Statuses From Local Resource Pressure

| Signal | Likely cause | First check |
| --- | --- | --- |
| 429 + `Retry-After` | Vendor quota / rate limit | Slow down, honor quota, stop retry storms |
| 503 + low provider latency | Vendor actively shedding load | Bounded retry / circuit breaker |
| Slow headers + timeouts | Upstream queue / network | Check deadlines, connection pools, threads |
| Rising pool pending | Local pool capacity / leak | Check body closes, max connections |
| Rising bulkhead rejects | Local concurrency limit hit | Check in-flight count, load shedding |
| Open breaker | Failure ratio breached threshold | Inspect recovery window/probes and failure classification |
| 401/403 | Authentication / authorization | Check secrets/issuer/scopes; no blind retry |
| 200 with bad JSON | Schema drift / corruption | Contract tests, stop retrying body errors |

### 27.3. Mitigations

- Stop unbounded retry loops; lower `maxAttempts` or temporarily disable retries if amplifying load.
- Keep timeouts/deadlines finite; reject rather than queueing unboundedly.
- Tune circuit breakers / bulkheads per SLO and caller impact.
- Serve cache/fallbacks **only when the business accepts stale data**.
- Never blindly expand connection pools or thread counts to mask a slow vendor; that pushes even more load upstream.
- Use dashboards to distinguish local saturation from vendor outages.
- For credential errors, rotate secrets / fix permissions rather than increasing retries.
- During recovery, monitor half-open probes and avoid slamming traffic back all at once.

### 27.4. Post-Incident Actions

Record the timeline, attempts per logical call, volume amplification, timeouts, rejections, fallback outcomes, recovery duration, and gaps in test fixtures. Add regression tests for the exact failure mode encountered; never simply bump timeouts without diagnosing root cause.

## 28. Experiment Results Table and Acceptance Criteria

Record actual observed outcomes after running the suite on your project's JDK/Spring/MockWebServer versions.

| Scenario | Expected | Evidence to submit | Observed |
| --- | --- | --- | --- |
| F01 200 JSON | `StockResponse` 12 units | Method/path/header/count | Record after run |
| F02 missing units | Contract error | DTO validation exception | Record after run |
| F03 malformed JSON | Decode error | Error class, no body leak | Record after run |
| F05 404 | Single call, no retry | Count=1 | Record after run |
| F07 429 | `Retry-After` preserved, no blind retry | Status/header/deadline | Record after run |
| F08 503→200 | GET succeeds on 2nd attempt | Count=2, fake wait | Record after run |
| F09 503×2 | Stops at `maxAttempts=2` | Count=2, typed error | Record after run |
| F10 slow headers | Finite timeout | Error, non-hanging test | Record after run |
| F11 slow body | 200 headers not treated as success | Body timeout/result | Record after run |
| F13 disconnect | Transport error | Exception class / received requests | Record after run |
| F16 overload | Local reject/cap | Max in-flight & reject count | Record after run |
| F18 POST unknown outcome | No unsafe replay | Count under configured transport | Record after run |
| F20 breaker OPEN | Fail fast | Zero new provider calls | Record after run |
| F21 cancellation | Aborts attempts, releases slot | In-flight & cleanup | Record after run |
| F22 recovery | Calls succeed after probes | Breaker state & success rate | Record after run |

**Observed** columns are for learners to fill in, not pre-measured results. A test suite alone does not prove production SLOs: run separate load tests and evaluate CPU/memory/pool behavior under realistic load.

### 28.1. Suggested Grading Weights

| Group | Weight |
| --- | ---: |
| HTTP client, typed status/transport/contract errors | 20% |
| Fault injection and timeout/disconnect/bad-body tests | 20% |
| Bounded GET retries, `Retry-After`, max attempts/deadlines | 20% |
| Bulkhead and circuit breaker / overload tests | 15% |
| No unsafe POST replay and credential protection | 10% |
| Cancellation/connection cleanup and test isolation | 10% |
| Metrics/runbook/report reproducibility | 5% |

**Passing prerequisites:** zero calls to production, dynamic local test servers, finite timeouts, zero infinite retries, zero unauthorized POST mutation retries, zero secret logging, and zero leaked test threads or pending responses after tests finish.

### 28.2. Evidence Matters More Than Test Count

A 503→200 test asserting only the final result still passes if the client sent three attempts. Always assert request counts. A circuit-breaker test asserting only "some exception was thrown" can pass from ordinary HTTP errors; verify `OPEN` state and zero extra HTTP requests. A bulkhead test asserting only rejection at capacity=0 fails to prove slot release; test recovery after permit release.

## 29. Anti-Patterns to Avoid

| Anti-pattern | Why it is dangerous | Fix |
| --- | --- | --- |
| Setting infinite timeouts on slow providers | Pins threads/connections and blows SLAs | Finite phase timeouts + overall deadline |
| Retrying all 4xx/5xx | Amplifies load and repeats unfixable errors | Status allowlist / retry policy |
| Retrying at every layer | Multiplicative attempts | Single retry owner, measure physical counts |
| Retrying POST after socket reset | Duplicate business side effects | Idempotency / reconciliation |
| Treating socket timeouts as HTTP 500 | Loses failure-phase visibility | Typed transport outcomes |
| Treating HTTP 200 as valid body | Masks schema drift / malformed JSON | Deserialize + validate contract |
| Testing only header delays | Misses body stalls | Body delay / throttle / truncation tests |
| Using `Thread.sleep` for test sync | Flaky and slow | Latches / dispatcher / fake ticker |
| Hardcoding fake server ports | Port conflicts in CI | Ephemeral dynamic local ports |
| Unbounded queues on dependency faults | Memory/thread exhaustion | Bounded queues / bulkheads |
| Using a semaphore as a rate limiter | Fast calls still exceed req/s quotas | Dedicated rate limiter |
| Breaker counting 404 as outages | Trips breaker on bad client inputs | Failure classification |
| Using stale stock 0 as fallback | Corrupts business decisions | Explicit unavailable / stale with TTL |
| Reading unbounded bodies | OOM / DoS | Byte caps / streaming |
| Failing to close streams/responses | Leaks connections | `try-with-resources` / cancellation |
| Creating `RestClient` per request | Destroys connection reuse | Singleton / reusable client |
| Logging raw `Authorization`/headers/bodies | Token/PII leakage | Redacted metadata |
| Disabling TLS verification | MITM / security regression | Proper truststore / test CA |
| Mocking ports to validate HTTP client | Never tests wire/URI/headers | Real client + fake HTTP server |
| Claiming p95 from a single test run | Statistically meaningless | Separate performance suite |
| Injecting chaos faults into vendor production | Uncontrolled blast radius | Authorized local/staging with bounds |

## 30. Pre-Submission Checklist

1. Have you verified the Inventory GET/POST contract, HTTP methods, and idempotency semantics?
2. Are base URLs, credentials, and timeouts configurable per environment?
3. Do fake test servers use dynamic ports with explicit startup/teardown?
4. Are API keys sent only to trusted origins with redirects restricted?
5. Is the HTTP client reused rather than created per request?
6. Do DTOs use boxed types to catch omitted required fields?
7. Do status exceptions preserve HTTP codes while transport failures never fabricate statuses?
8. Are 400, 401, 403, 404, 429, 500, and 503 covered by classification tests?
9. Do slow headers and slow bodies have distinct tests?
10. Do connection resets, no-response, and truncated bodies finish within finite timeouts?
11. Do GET retries enforce max attempts, backoff, deadlines, and cancellation?
12. Does `Retry-After` support delta-seconds and HTTP-dates within remaining budgets?
13. Are actual physical request counts asserted?
14. Do POST mutations avoid unsafe replay when remote outcomes are unknown?
15. Does the bulkhead cap in-flight calls and release permits in `finally`?
16. Does an `OPEN` breaker fail fast without calling the provider?
17. Does half-open recovery enforce bounded probes?
18. Do metrics separate logical operations from physical attempts?
19. Are provider 429s kept distinct from local bulkhead rejections?
20. Are response bodies size-capped and properly closed/released?
21. Are errors/cancellations mapped per contract without swallowing interrupts?
22. Are cache fallbacks restricted to approved stale TTLs?
23. Do parallel tests avoid sharing mutable response queues?
24. Do tests assert deterministic outcomes rather than exact millisecond timings?
25. Are tokens and PII redacted from logs, traces, and reports?
26. Have you included a runbook and expected-vs-observed evidence table?
27. Are all scripts and fault-injection runs strictly isolated from vendor production?

## 31. References

- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): `RestClient`, request factories, status handling, and message conversion.
- [Spring Boot — Calling REST Services](https://docs.spring.io/spring-boot/reference/io/rest-client.html): Boot `RestClient` customization.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): config binding and environments.
- [Java SE 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): timeouts, redirects, lifecycle.
- [Java SE 21 — HttpRequest](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.html): request timeouts and body publishers.
- [OkHttp MockWebServer](https://github.com/square/okhttp/tree/master/mockwebserver): fake servers, response queues, `RecordedRequest`, socket policies.
- [WireMock — Simulating Faults](https://wiremock.org/docs/simulating-faults/): fixed/random delays and network faults.
- [WireMock — Request Matching](https://wiremock.org/docs/request-matching/): request stubs and verification.
- [Resilience4j Documentation](https://resilience4j.readme.io/docs): retry, circuit breaker, bulkhead, rate limiter.
- [Project Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html): `StepVerifier` and deterministic reactive tests.
- [Spring Framework — Observability](https://docs.spring.io/spring-framework/reference/integration/observability.html): client observations.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP status, method, and idempotency semantics.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): 429 Too Many Requests.
- [OWASP SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): controlling outbound origins.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): safe logging.

**Scope:** APIs, `SocketPolicy` values, and timeout semantics may differ across major versions of MockWebServer, JDK, Spring, and Resilience4j. Always match the dependency versions pinned in your project. Illustrative examples do not replace compiling and running tests in a practice environment. A fake server verifies client behavior against controlled inputs; it does not prove a real provider obeys its contract.

## 32. Summary

A **fault-tolerant** HTTP client is not one that blindly retries until it succeeds. It is one that knows **when to wait, when to retry, when to reject immediately, when to cancel, when to surface an explicit error, and when to recover**. By simulating slow headers/bodies, 429/503, disconnects, non-responses, and overload against a local fake server, we expose weaknesses before they cause production incidents.

The most valuable outcome of this exercise is a chain of verifiable evidence: real requests matching the contract; bounded retries without infinite amplification; bulkheads and breakers limiting blast radius; leak-free cancellation and connection lifecycles; and metrics/runbooks that separate provider failures from local saturation. These principles apply equally across JDK `HttpClient`, Spring `RestClient`, Spring `WebClient`, or any comparable HTTP client library, with specific mechanics confirmed through transport-level tests.
