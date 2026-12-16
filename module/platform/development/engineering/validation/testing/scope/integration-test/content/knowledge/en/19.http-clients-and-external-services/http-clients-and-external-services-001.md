# Testing HTTP Adapters with a Mock Server at the Network Boundary

## 1. The Problem: Does the HTTP Client Really Communicate Correctly?

Suppose an ordering service needs to check inventory at a partner system before creating an order. `OrderService` calls the business port `InventoryGateway.lookup(sku, warehouse, correlationId)`. The adapter implements this port using Spring `RestClient` or `WebClient`: building the URI, sending the HTTP request, attaching the API key and correlation ID, receiving JSON, handling the status code, and returning `StockLevel`.

If a test only uses Mockito to configure `when(inventoryGateway.lookup(...)).thenReturn(...)`, we verify **how the service reacts to a given result**, but fail to detect the following bugs:

- The adapter sends `GET /v1/stock` instead of `GET /v1/stocks/{sku}`.
- Missing `warehouse` query parameter, incorrect SKU encoding, or calling the wrong host.
- Failing to send `X-Api-Key`, `Accept`, or the correlation ID.
- The JSON response changed a data type that Jackson cannot parse.
- HTTP 404 is interpreted as 0 stock; 503 is turned into a non-retryable business error.
- The client lacks connect/read timeouts, or retrying a POST creates duplicate side effects.
- Spring configuration points to the production endpoint by mistake when running in CI.

Conversely, calling the production provider on every pull request creates dependencies on the public network, rate limits, secrets, non-deterministic data, and changing environments. The right solution is to **keep the real adapter and HTTP client, and replace the external service with a mock HTTP server actually listening on a TCP port**.

In the **HTTP Clients and External Services** chapter, module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` aims to verify real integration between API, service, database, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation for stable CI execution. A mock server at the network boundary lets us control the provider side while still testing the communication path of production code.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish between mocking a Java method, an HTTP mock server, and a real sandbox/provider.
2. Identify components within adapter testing scope: URI, headers, request body, client stack, HTTP status, JSON, and exception mapping.
3. Start WireMock or OkHttp MockWebServer on a dynamic port and inject the base URL into Spring TestContext.
4. Write JUnit tests with a real `RestClient` calling WireMock over TCP, verifying both the **sent request** and the **returned adapter result**.
5. Test the happy path, 404/429/503, contract-violating responses, timeouts, retries, and idempotency.
6. Apply the same idea to `WebClient`/Reactor and `StepVerifier`.
7. Integrate an HTTP mock server into an integration test spanning API → service → PostgreSQL Testcontainers.
8. Manage lifecycle, security, contract verification, and CI so tests do not produce "false greens".

## 2. Boundary Map: Replace the External Server, Not the Adapter

```mermaid
flowchart LR
    S["Real OrderService"] -->|"InventoryGateway port"| A["Real HttpInventoryAdapter"]
    A -->|"Real RestClient / WebClient"| H["HTTP over localhost TCP"]
    H --> W["Mock WireMock server"]
    W -->|"Status + headers + JSON"| H
    H --> A
    A -->|"StockLevel or domain error"| S
```

Here:

- **Real code:** adapter, client configuration, URI builder, JSON serializer/deserializer, response/error mapping, timeout policy, and HTTP transport.
- **Mocked partner:** server returning status/body/headers/delay/fault according to stubs defined in the test.
- **Other resources:** PostgreSQL or Kafka can be real via Testcontainers when a scenario requires them, though not mandatory in a test focused solely on the HTTP adapter.

| Test level | What is replaced | HTTP request over socket? | Valid conclusion |
|---|---|---:|---|
| Service unit test | Mock `InventoryGateway` | No | Service handles mocked results correctly |
| **HTTP adapter integration test** | External mock server | **Yes** | Adapter builds requests and interprets responses/errors according to the mocked contract |
| API + DB integration | Mock provider; real API/service/DB | Yes, across multiple boundaries | Workflow and persistence according to the executed assertions |
| Provider contract/sandbox | Real provider or provider verification | Yes | Provider satisfies a set of contracts in the tested environment/version |

**Important limitation:** a passing WireMock test **does not prove** the real provider is online or has implemented the contract correctly. A mock server reflects the exact assumptions configured by the team; provider verification and smoke/sandbox tests are needed if required.

## 3. Lock Down the HTTP Contract Before Building Stubs

Hypothetical contract for the inventory provider:

| Component | Condition |
|---|---|
| Method | `GET` |
| Path | `/v1/stocks/{sku}` |
| Query | `warehouse=WH-HCM` or the requested warehouse code |
| Request headers | `Accept: application/json`, `X-Api-Key`, `X-Correlation-ID` |
| HTTP 200 | JSON with `sku`, `warehouse`, non-negative `available` |
| HTTP 404 | Unrecognized SKU, distinct from SKU having `available=0` |
| HTTP 429 | Rate limit; may include `Retry-After` |
| HTTP 503 | Provider temporarily unavailable |
| Timeout | No reliable response before deadline |
| Invalid JSON | Does not match schema or wrong SKU/warehouse |
| Business behavior | GET data only; must not create shipment/payment side effects |

Example request:

```http
GET /v1/stocks/SKU-42?warehouse=WH-HCM HTTP/1.1
Host: localhost:<dynamic-port>
Accept: application/json
X-Api-Key: <synthetic-test-key>
X-Correlation-ID: it-corr-001
```

Sample response:

```json
{
  "sku": "SKU-42",
  "warehouse": "WH-HCM",
  "available": 7
}
```

In the domain, we can use:

```java
public record StockLevel(
    String sku, String warehouse, int available
) {}

public record PartnerStockReply(
    String sku, String warehouse, int available
) {}
```

The two records currently have identical fields for ease of understanding. In a real application, **the partner DTO and the business model should be separated** so provider schema changes can be absorbed without propagating changes to the domain.

### Negative Cases to Clarify Before Testing

An adapter should not automatically turn all errors into "available 0". `404` means the SKU does not exist; `503` means data could not be retrieved yet; `200 available=0` is the only valid zero stock in the example. Rejection, fallback, or retry policies must be explicit business decisions, not inferred from a generic HTTP status code.

## 4. Use Port/Adapter to Test the Right Component

Business interface:

```java
public interface InventoryGateway {
    StockLevel lookup(
        String sku, String warehouse, String correlationId
    );
}
```

Test groups:

- For `OrderService`: mock `InventoryGateway` to verify ordering behavior when stock is sufficient, insufficient, or the gateway errors.
- For `HttpInventoryAdapter`: run the real adapter against an HTTP mock server; test method/path/header/JSON/error handling.
- For full workflow: keep real `OrderService`, real adapter, and real PostgreSQL; stub only the inventory provider.

**Mistake:** naming a test `HttpInventoryAdapterIT` while creating a `@Mock RestClient` and verifying `get()` was called. That is an object interaction test, with no evidence of a request over the network or real JSON message conversion.

## 5. What Roles Do WireMock and MockWebServer Play?

| Tool | Suitable use case | Key features |
|---|---|---|
| **WireMock** | Multiple request patterns, verifying URL/header/body, faults/delays, state across multiple requests | `stubFor`, request matching, `verify`, scenarios, faults |
| **OkHttp MockWebServer** | Lightweight server, queuing responses in order, reading each received request | `enqueue`, `takeRequest`, `RecordedRequest` |
| Mockito | Service unit tests not needing a network | Method call stubbing/verification |

WireMock runs inside the JUnit JVM but **opens a real HTTP listening socket**, unlike a mock bean. Docker is not needed just to run WireMock. Testcontainers is useful when you also need PostgreSQL, Kafka, or another service container.

When a test only needs a few clear endpoints, standalone WireMock with a dynamic port is enough; there is no need to spin up a full provider application or slow down tests by starting out-of-scope dependencies.

## 6. Configuring a Real `RestClient` in Spring

The example uses **Spring Framework 6.1+ / Spring Boot 3.2+**. An application configuration creates the client with a base URL, API key, and timeouts; the test only overrides property values, not how HTTP is sent.

```java
import java.time.Duration;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
public class InventoryHttpConfiguration {

    @Bean
    RestClient inventoryRestClient(
            @Value("${inventory.base-url}") String baseUrl,
            @Value("${inventory.api-key}") String apiKey) {

        SimpleClientHttpRequestFactory factory =
            new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(Duration.ofSeconds(1));
        factory.setReadTimeout(Duration.ofMillis(300));

        return RestClient.builder()
            .baseUrl(baseUrl)
            .requestFactory(factory)
            .defaultHeader("X-Api-Key", apiKey)
            .build();
    }

    @Bean
    HttpInventoryAdapter httpInventoryAdapter(
            RestClient inventoryRestClient) {
        return new HttpInventoryAdapter(inventoryRestClient);
    }
}
```

**Design points:**

- Environment configuration owns `inventory.base-url`; the adapter **does not hard-code** the production host.
- The API key is provided via secret manager/runtime config; JUnit uses only a synthetic `test-key`.
- `300 ms` is a short timeout **for demonstration and timeout testing**; production must set timeouts based on SLO, load, network, pool, and overall deadline. A 300 ms timeout is not a universal recommendation.
- In Spring Boot with an auto-configured `RestClient.Builder`, projects can inject Boot's builder to preserve observability/customizations. This example uses `RestClient.builder()` to keep the selective Spring context simple and make configuration explicit.
- Different client stacks may require configuring connect/read timeout, connection pool, TLS, and retry with their own APIs; do not blindly copy values.
- Do not assume retries are enabled just because a read timeout is set.

## 7. Production Adapter: From HTTP Response to Domain

```java
import org.springframework.http.MediaType;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;

public final class HttpInventoryAdapter implements InventoryGateway {
    private final RestClient restClient;

    public HttpInventoryAdapter(RestClient restClient) {
        this.restClient = restClient;
    }

    @Override
    public StockLevel lookup(
            String sku, String warehouse, String correlationId) {
        try {
            PartnerStockReply reply = restClient.get()
                .uri(builder -> builder
                    .path("/v1/stocks/{sku}")
                    .queryParam("warehouse", warehouse)
                    .build(sku))
                .header("X-Correlation-ID", correlationId)
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .body(PartnerStockReply.class);

            if (reply == null
                || !sku.equals(reply.sku())
                || !warehouse.equals(reply.warehouse())
                || reply.available() < 0) {
                throw new PartnerContractException(
                    "Inventory response violates contract"
                );
            }
            return new StockLevel(
                reply.sku(), reply.warehouse(), reply.available()
            );
        } catch (RestClientResponseException ex) {
            int status = ex.getStatusCode().value();
            if (status == 404) {
                throw new UnknownSkuException(
                    "Partner does not know SKU", ex
                );
            }
            if (status == 429 || status >= 500) {
                throw new UpstreamUnavailableException(
                    "Inventory partner HTTP " + status, ex
                );
            }
            throw new PartnerContractException(
                "Inventory partner HTTP " + status, ex
            );
        } catch (ResourceAccessException ex) {
            throw new UpstreamUnavailableException(
                "Inventory transport failure", ex
            );
        } catch (RestClientException ex) {
            throw new PartnerContractException(
                "Cannot parse inventory response", ex
            );
        }
    }
}
```

Illustrative domain exceptions (replace with the actual error hierarchy in the project):

```java
class UnknownSkuException extends RuntimeException {
    UnknownSkuException(String message, Throwable cause) {
        super(message, cause);
    }
}

class UpstreamUnavailableException extends RuntimeException {
    UpstreamUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}

class PartnerContractException extends RuntimeException {
    PartnerContractException(String message) {
        super(message);
    }
    PartnerContractException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

### Why Classify Exceptions?

| Situation | Example adapter outcome | What not to do |
|---|---|---|
| 200 available=0 | `StockLevel(...,0)` | Equate with a provider outage |
| 200 JSON wrong SKU or negative stock | `PartnerContractException` | Trust invalid response, place erroneous order |
| 404 unknown SKU | `UnknownSkuException` | Retry indefinitely or turn into 0 without a policy |
| 429/503 | `UpstreamUnavailableException` | Hide HTTP status, mark SKU as out of stock |
| Connection/read timeout | `UpstreamUnavailableException` | Assume the provider has not processed anything |
| 401/403/400 | `PartnerContractException` per example | Retry with the same invalid credentials |
| 200 invalid JSON | `PartnerContractException` | Swallow converter error and return an empty object |

These mappings are an **illustrative contract**, not a universal HTTP rule for every provider. A project may use a typed `Result` instead of exceptions, or classify 401 as a dedicated configuration error. What is mandatory is that the mapping is explicit, testable, and does not lose cause information.

**Security:** do not include API keys, authorization headers, or response payloads containing PII in exception messages. Logs should include dependency name, HTTP status or network error category, correlation ID, and sanitized path.

## 8. JUnit + Spring TestContext + WireMock Server on a Dynamic Port

This is the main hands-on test example. It uses the exact `InventoryHttpConfiguration` and `HttpInventoryAdapter` from sections 6–7, without Mockito for the HTTP client. Spring creates only a **selective context** for the adapter; WireMock listens on real TCP on a port dynamically assigned by the OS.

Assumes test dependencies include JUnit Jupiter, Spring Test, Jackson JSON converter, AssertJ, and a compatible WireMock version.

```java
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

import com.github.tomakehurst.wiremock.WireMockServer;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.wireMockConfig;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Execution(ExecutionMode.SAME_THREAD)
@SpringJUnitConfig(InventoryHttpConfiguration.class)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class HttpInventoryAdapterIT {

    private static final WireMockServer partner =
        new WireMockServer(wireMockConfig().dynamicPort());

    static {
        // Server is started before Spring reads properties.
        partner.start();
    }

    @DynamicPropertySource
    static void partnerProperties(DynamicPropertyRegistry registry) {
        registry.add("inventory.base-url", partner::baseUrl);
        registry.add("inventory.api-key", () -> "test-key");
    }

    @Autowired HttpInventoryAdapter adapter;

    @BeforeEach
    void reset() {
        partner.resetAll();
    }

    @AfterAll
    static void shutdown() {
        partner.stop();
    }

    @Test
    void success_mapsResponseAndVerifiesHttpRequest() {
        partner.stubFor(get(urlPathEqualTo("/v1/stocks/SKU-42"))
            .withQueryParam("warehouse", equalTo("WH-HCM"))
            .willReturn(okJson("""
                {
                  "sku": "SKU-42",
                  "warehouse": "WH-HCM",
                  "available": 7
                }
                """)));

        StockLevel actual = adapter.lookup(
            "SKU-42", "WH-HCM", "it-corr-001"
        );

        assertThat(actual).isEqualTo(
            new StockLevel("SKU-42", "WH-HCM", 7)
        );

        partner.verify(1, getRequestedFor(
                urlPathEqualTo("/v1/stocks/SKU-42"))
            .withQueryParam("warehouse", equalTo("WH-HCM"))
            .withHeader("X-Api-Key", equalTo("test-key"))
            .withHeader(
                "X-Correlation-ID", equalTo("it-corr-001")
            )
            .withHeader(
                "Accept", containing("application/json")
            ));
    }

    @Test
    void unknownSku_maps404AndDoesNotPretendZeroStock() {
        partner.stubFor(get(urlPathEqualTo(
                "/v1/stocks/UNKNOWN"))
            .willReturn(aResponse()
                .withStatus(404)
                .withHeader("Content-Type", "application/json")
                .withBody("""
                    {"code":"SKU_NOT_FOUND"}
                    """)));

        assertThatThrownBy(() ->
            adapter.lookup("UNKNOWN", "WH-HCM", "it-corr-002")
        ).isInstanceOf(UnknownSkuException.class);

        partner.verify(1, getRequestedFor(
            urlPathEqualTo("/v1/stocks/UNKNOWN")
        ));
    }

    @Test
    void unavailable503_mapsTypedTransientFailure() {
        partner.stubFor(get(urlPathEqualTo(
                "/v1/stocks/SKU-503"))
            .willReturn(aResponse()
                .withStatus(503)
                .withHeader("Retry-After", "3")));

        assertThatThrownBy(() ->
            adapter.lookup("SKU-503", "WH-HCM", "it-corr-003")
        ).isInstanceOf(UpstreamUnavailableException.class)
         .hasMessageContaining("503");

        partner.verify(1, getRequestedFor(
            urlPathEqualTo("/v1/stocks/SKU-503")
        ));
    }

    @Test
    void wrongBusinessFields_areContractViolation() {
        partner.stubFor(get(urlPathEqualTo(
                "/v1/stocks/SKU-42"))
            .willReturn(okJson("""
                {
                  "sku": "OTHER-SKU",
                  "warehouse": "WH-HCM",
                  "available": -5
                }
                """)));

        assertThatThrownBy(() ->
            adapter.lookup("SKU-42", "WH-HCM", "it-corr-004")
        ).isInstanceOf(PartnerContractException.class);
    }

    @Test
    void delayedResponse_hitsConfiguredReadTimeout() {
        partner.stubFor(get(urlPathEqualTo(
                "/v1/stocks/SKU-SLOW"))
            .willReturn(okJson("""
                {
                  "sku": "SKU-SLOW",
                  "warehouse": "WH-HCM",
                  "available": 1
                }
                """).withFixedDelay(1500)));

        // Client read timeout in example: 300 ms.
        // Do not assert exact elapsed milliseconds.
        assertThatThrownBy(() ->
            adapter.lookup("SKU-SLOW", "WH-HCM", "it-corr-005")
        ).isInstanceOf(UpstreamUnavailableException.class);
    }
}
```

### 8.1. Why Is This an Integration Test at the Network Boundary?

- WireMock opens a real HTTP socket on `localhost:<dynamic-port>`.
- Spring `@DynamicPropertySource` injects the mock server URL into client configuration.
- The real `RestClient` serializes the request, builds URI/headers, sends the network request, and deserializes JSON.
- The real adapter maps 200/404/503/timeout/contract mismatch to domain result/error.
- WireMock `verify(...)` inspects the actual request received by the server.

**When applying to a project:** adjust packages/imports, DTOs, library versions, and test runtime configuration accordingly; the example illustrates real adapter behavior through WireMock and does not replace compiling and running tests in the application's source code.

### 8.2. Mock Server Lifecycle Must Be Consistent with the Spring Context

- `partner.start()` runs before Spring needs the base URL; dynamic port avoids collisions.
- `@BeforeEach partner.resetAll()` cleans up stubs and request journal before each method.
- `@Execution(SAME_THREAD)` prevents two methods from resetting server state concurrently.
- `@AfterAll` stops the server.
- `@DirtiesContext(AFTER_CLASS)` prevents the Spring TestContext cache from keeping a `RestClient` with the URL of a stopped server.

Another option is a WireMock JUnit extension managing start/stop. Either way, you must consider **mock server lifecycle** and **Spring ApplicationContext lifecycle** together. A context reused across classes while a per-class server has already stopped is a common cause of connection refused errors that only happen when running the whole suite.

## 9. MockWebServer: When You Want to Read Each Received Request

OkHttp MockWebServer provides a response queue and request journal:

```java
MockWebServer server = new MockWebServer();
server.start();

try {
    server.enqueue(new MockResponse()
        .setResponseCode(200)
        .addHeader("Content-Type", "application/json")
        .setBody("""
            {"sku":"SKU-42","warehouse":"WH-HCM","available":7}
            """));

    String baseUrl = server.url("/").toString();

    // Wire production RestClient with test baseUrl,
    // then call HttpInventoryAdapter.lookup(...).

    RecordedRequest request =
        server.takeRequest(2, TimeUnit.SECONDS);

    assertThat(request).isNotNull();
    assertThat(request.getMethod()).isEqualTo("GET");
    assertThat(request.getPath())
        .isEqualTo("/v1/stocks/SKU-42?warehouse=WH-HCM");
} finally {
    server.shutdown();
}
```

This is a **condensed snippet**, not a standalone runnable class: it requires imports, the real adapter/configuration, and a matching OkHttp MockWebServer version. APIs/packages vary by library version.

- `enqueue` is convenient for simulating 503 on the first call and 200 on the second.
- `takeRequest(timeout)` lets you inspect the actual sent request without waiting indefinitely.
- If you only enqueue without **reading/verifying RecordedRequest**, the adapter could call the wrong URI and still receive a 200 body with a passing test.
- WireMock is more convenient when there are multiple endpoints, query/header/body matchers, and stateful scenarios; you do not have to use both tools together.

## 10. Verify the Request, Not Just the Response

An overly loose stub can make every request return 200. An adapter that picks the wrong method/path still passes if the test only compares `StockLevel.available`.

### Request Checklist at the Boundary

| Attribute | What to verify | Deviation that can be caught |
|---|---|---|
| Method | Correct GET/POST/PUT | Refactor picking the wrong HTTP method |
| Path | Version, resource path, path parameter | Uncontrolled `/v1` → `/v2` change |
| Query | warehouse, pagination, filters | Query dropped or mis-encoded |
| Headers | API key, Accept, Content-Type, correlation ID | Missing auth/tracing/format |
| Request body | JSON fields, data types, and values | Enum/date/decimal changed |
| Request count | Exactly 1 for non-retried success/4xx | Duplicate calls, unintended retries |
| Error body | Code/status mapping per contract | Misinterpreting provider error |
| Unmatched requests | No out-of-contract calls | Adapter calling unexpected endpoints |

**Do not check harmless details:** header order, JSON property order, or query parameter order are usually not required by API contracts. If the system uses request signatures/HMAC and byte-for-byte canonicalization, that is an exception needing dedicated testing.

### URL Encoding

When a SKU contains spaces, Unicode characters, or domain slashes, test how the URI is constructed. Never concatenate strings without encoding:

```java
// Error-prone with special characters:
String url = baseUrl + "/v1/stocks/" + sku;

// Use URI builder/templates and inspect the actual request:
restClient.get()
    .uri(builder -> builder
        .path("/v1/stocks/{sku}")
        .queryParam("warehouse", warehouse)
        .build(sku));
```

Slash encoding behavior depends on the URI template/client version. If a SKU must not contain slashes, validation can reject the input upfront. Never assume every URI builder automatically enforces the right semantics for an arbitrary identifier.

## 11. Critical HTTP Error Test Matrix

| Provider behavior | Illustrative adapter behavior | Retry needed? |
|---|---|---|
| 200, available=7 | `StockLevel(7)` | No |
| 200, available=0 | `StockLevel(0)` | No |
| 200, JSON missing/wrong SKU | Contract violation | Do not auto-retry indefinitely |
| 200, malformed JSON | Decode/protocol error | Per policy |
| 204 No Content | Empty or contract error depending on contract | Not by default |
| 400 | Request/client contract error | Usually no |
| 401/403 | Auth/configuration issue | Do not retry with same wrong credentials |
| 404 | Unknown SKU/domain rule | Not by default |
| 409 | Conflict needing interpretation per provider | Per policy |
| 429 | Throttling, possibly with Retry-After | Bounded retry possible |
| 500/502/503/504 | Transient upstream failure | Bounded retry possible |
| Connection refused | Transport failure | Possible per policy |
| Read timeout | No reliable response | Possible per policy/idempotency |
| Redirect to another host | Security/protocol risk | Do not auto-send secrets to unknown host |

### Do Not Equate Errors with Business Data

```java
// Anti-pattern: every partner error becomes "out of stock".
try {
    return adapter.lookup(sku, warehouse, correlationId);
} catch (Exception ignored) {
    return new StockLevel(sku, warehouse, 0);
}
```

On a 503 or timeout, `available=0` is not data confirmed by the provider. If business has a "fail closed" policy for safety, represent an explicit **availability unknown** state rather than faking an inventory=0 result and losing diagnostics.

### Invalid JSON Is Not Just a JSON Parser Failure

A syntactically valid body can still be semantically wrong: `sku` differs from the request, `warehouse` differs from the requested warehouse, or `available=-5`. Integration tests should include **semantic validation** as in the section 7 adapter. That is why mock server tests provide value beyond pure parser unit tests.

## 12. Timeouts and Network Faults: Do Not Rely on Absolute Wall Clocks

There are distinct deadlines:

- **Connect timeout:** failed to establish a connection to the server in time.
- **Read/response timeout:** connection established, but response/body did not arrive before deadline.
- **Overall deadline:** total duration including connect, retry attempts, backoff, and request processing.
- **Test verification timeout:** JUnit/StepVerifier waiting for an outcome within a limit.

In section 8, WireMock delays 1500 ms and the RestClient read timeout is 300 ms. The test should assert `UpstreamUnavailableException`, not require an exact 300 ms elapsed time: schedulers, TLS/transport, and loaded CI runners introduce variance.

### 503 Differs from Timeout

HTTP 503 is a **response with a status**, potentially carrying `Retry-After`. A timeout means **no reliable response was received**. Both can be grouped as unavailable in the domain, but logs/telemetry should preserve details so you know whether the service reported maintenance or the network stalled.

### Connection-Refused Tests

If you want to test connection refused, use a separate port/resource that is intentionally closed rather than stopping the shared WireMock server mid-suite. When a mock server is shared, stopping it inside one test can cause other classes to fail for the wrong reason. When simulating resets/malformed HTTP, use the fault modes supported by your WireMock version and assert the actual exception of your client stack.

## 13. Retry, Backoff, and Idempotency: Verify the Whole Chain

An adapter may use Resilience4j, Spring Retry, or Reactor `retryWhen`. Retry tests must ensure:

1. Classification of retryable errors (429/503/transport) vs. non-retryable errors (400/401/404 per contract).
2. Total HTTP attempts **including the initial call**.
3. Finite max attempts and overall deadline.
4. Backoff/jitter avoiding provider overload.
5. Stable headers, request ID, and idempotency key across attempts.
6. No extra calls after a successful response.

### WireMock Scenario: 503 Then 200

```java
partner.stubFor(get(urlPathEqualTo("/v1/stocks/SKU-42"))
    .inScenario("temporarily-down")
    .whenScenarioStateIs(STARTED)
    .willReturn(aResponse().withStatus(503))
    .willSetStateTo("healthy"));

partner.stubFor(get(urlPathEqualTo("/v1/stocks/SKU-42"))
    .inScenario("temporarily-down")
    .whenScenarioStateIs("healthy")
    .willReturn(okJson("""
        {"sku":"SKU-42","warehouse":"WH-HCM","available":7}
        """)));
```

**Note:** the illustrative adapter in section 7 **does not retry on its own**. Only use the scenario above to verify two calls if the project already has a real retry decorator; otherwise, a correct test should expect `UpstreamUnavailableException` on the first attempt. Do not write JUnit tests expecting behavior that production code does not perform.

### POST Is Not Automatically Safe to Retry

For payment/reservation APIs, a read timeout can happen **after the provider has committed** but before the client receives the response. Retrying with a new key can create duplicate side effects. If the contract supports `Idempotency-Key`, tests must verify the same key is reused across all attempts and the provider returns results per duplicate rules.

A mocked 503 response does not prove the provider implements real idempotency; provider verification or sandbox tests are needed for those semantics.

## 14. Applying This to `WebClient` and Reactor

In reactive applications, `WebClient` can serve as the HTTP client. The principle is unchanged: keep the real client and adapter, with WireMock as the downstream HTTP server.

```java
import reactor.core.publisher.Mono;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;

final class ReactiveInventoryAdapter {
    private final WebClient webClient;

    ReactiveInventoryAdapter(WebClient webClient) {
        this.webClient = webClient;
    }

    Mono<StockLevel> lookup(
            String sku, String warehouse, String correlationId) {
        return webClient.get()
            .uri(builder -> builder
                .path("/v1/stocks/{sku}")
                .queryParam("warehouse", warehouse)
                .build(sku))
            .header("X-Correlation-ID", correlationId)
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .bodyToMono(PartnerStockReply.class)
            .switchIfEmpty(Mono.error(
                new PartnerContractException("Empty response")
            ))
            .map(reply -> {
                if (!sku.equals(reply.sku())
                    || !warehouse.equals(reply.warehouse())
                    || reply.available() < 0) {
                    throw new PartnerContractException(
                        "Invalid response"
                    );
                }
                return new StockLevel(
                    reply.sku(), reply.warehouse(), reply.available()
                );
            });
    }
}
```

This snippet intentionally illustrates only the **happy path and response validation**. A production adapter also needs mapping for `WebClientResponseException`, `WebClientRequestException`, retry/timeout policy, and observability per contract.

Testing with Reactor Test:

```java
partner.stubFor(get(urlPathEqualTo("/v1/stocks/SKU-42"))
    .withQueryParam("warehouse", equalTo("WH-HCM"))
    .willReturn(okJson("""
        {"sku":"SKU-42","warehouse":"WH-HCM","available":7}
        """)));

StepVerifier.create(
        reactiveAdapter.lookup(
            "SKU-42", "WH-HCM", "it-reactive-001"
        ))
    .expectNext(new StockLevel("SKU-42", "WH-HCM", 7))
    .verifyComplete();

partner.verify(1, getRequestedFor(
    urlPathEqualTo("/v1/stocks/SKU-42")
));
```

**Important point:** `Mono` is typically lazy. If a test only calls `lookup(...)` without subscribing, the HTTP request may not be sent at all. `StepVerifier` triggers the subscription and asserts `onNext`/`onComplete`/`onError`, though it does not replace the mock server. Do not call `block()` inside a WebFlux event loop; `withVirtualTime` also does not make TCP/WireMock run faster on virtual time.

## 15. Extending: Real API + Real Service + PostgreSQL Testcontainers + WireMock

If you want to verify a broader flow:

```mermaid
sequenceDiagram
    participant J as JUnit client
    participant A as Spring Boot API
    participant S as OrderService
    participant I as Inventory HTTP adapter
    participant W as WireMock provider
    participant P as PostgreSQL Testcontainers
    J->>A: POST /api/orders
    A->>S: placeOrder(...)
    S->>I: lookup(SKU-42, WH-HCM)
    I->>W: GET /v1/stocks/SKU-42?warehouse=WH-HCM
    W-->>I: 200 JSON available=7
    I-->>S: StockLevel(7)
    S->>P: INSERT order + outbox (transaction)
    P-->>S: COMMIT
    S-->>A: order receipt
    A-->>J: HTTP 201
    J->>P: SELECT order by requestId
    P-->>J: committed row
```

A **configuration skeleton** for a larger integration test:

```java
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrderWithStubbedInventoryIT {

    // static PostgreSQLContainer<?> postgres: real DB.
    // static WireMockServer partner: HTTP fake server.
    // Both must be started before the context reads properties.

    @DynamicPropertySource
    static void integrationProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);

        registry.add("inventory.base-url", partner::baseUrl);
        registry.add("inventory.api-key", () -> "test-key");
    }

    // @Autowired TestRestTemplate http;
    // @Autowired JdbcTemplate jdbc;
    //
    // Given: WireMock stock=7, DB fixture committed.
    // When: POST to embedded HTTP server on RANDOM_PORT.
    // Then: 201 response, WireMock received exact GET,
    //       DB has exactly one committed order/outbox row.
}
```

This is a **configuration skeleton rather than a standalone compilable Java class**; you need to define container/mock server lifecycles, imports, fixtures, endpoints, and actual assertions. When implemented:

- **Real:** API, controller, service, adapter, RestClient, PostgreSQL Testcontainers.
- **Fake:** external inventory service, via WireMock's HTTP socket.
- **Cannot be concluded:** that the production provider has stock 7 or that a Kafka consumer processed the event without a real broker and corresponding assertion.

### Transactions and Cleanup

With `@SpringBootTest(RANDOM_PORT)`, HTTP requests are handled on a different server thread/transaction than JUnit. `@Transactional` on the test method does not roll back rows committed by the server. You must seed committed fixtures, query the DB after the request, clean up by requestId/FK, and manage outbox/async writers.

When WireMock returns 503, the test should verify **no partial commit** or a pending state matching product policy. Never assume a remote HTTP call is rolled back along with a database transaction.

## 16. Provider Contract Verification and Mock Server Limitations

A mock server only knows the responses **we programmed ourselves**. If both the consumer and stub misunderstand a field, the test still passes. Therefore, combine three layers:

1. **Consumer adapter tests:** WireMock + real adapter, deterministic in CI.
2. **Provider contract verification:** provider build verifies published API/schema/interactions, such as consumer-driven contracts or OpenAPI conformance per team workflow.
3. **Provider sandbox/smoke:** a few safe requests to the real provider when needed to prove DNS, TLS, credentials, gateway, quota, and real-environment behavior.

A hand-written WireMock file **is not automatically** a provider-verified Pact contract. When a provider adds an optional field, tests should not fail just because JSON field order changes. When a provider changes a required field or type, tests should fail appropriately.

### Choosing the Right Strictness Level

- **Too loose:** every request returns 200; an adapter sending the wrong path still passes.
- **Too strict:** comparing header order or JSON property order not guaranteed by the provider.
- **Just right:** verify contractually meaningful URL/method/header/body, response mapping, error policy, and attempt count.

## 17. Security: Tests Must Not Leak Secrets or Bypass Real TLS

### API Keys and Logs

Use a synthetic value like `test-key` in JUnit. In production, fetch tokens from a secret manager, never hard-code them in source, and never put them in query strings. RecordedRequest/WireMock journals can contain sensitive headers; only upload sanitized artifacts.

### Base URL and Redirects

If host/URL can be controlled by untrusted input, the adapter faces SSRF risk. Tests should ensure base URLs come from controlled configuration and redirect policies do not send credentials to unknown hosts. Localhost HTTP tests **do not prove** production TLS/certificate/proxy/ingress work; if that is a target boundary, use an HTTPS mock server with test certificates or an appropriate sandbox.

### Payloads

Do not put real customer data into WireMock JSON fixtures. Keep minimal fields per contract, use synthetic correlation IDs, and avoid logging full bodies if they contain PII or tokens.

## 18. Running Reliably in CI

### Isolating Mock-Server State

- Use dynamic ports instead of a fixed `localhost:8080`.
- Reset WireMock request journal/stubs before each method, **not between attempts of the same retry scenario**.
- Run methods sharing server state sequentially, or give each test its own server/namespace.
- Synchronize lifecycle between WireMock and Spring context; avoid caching a `RestClient` bound to a stopped port.
- Set finite deadlines for HTTP calls, polling, and test processes.
- Do not depend on external DNS: adapters must point to the localhost mock server via test properties.

### Controlling Real Dependencies

When a test only needs the HTTP adapter, **do not start PostgreSQL/Kafka unnecessarily**. When a test needs a DB and broker, use Testcontainers and verify real readiness/migrations/fixtures. A ready WireMock stub does not mean Kafka listeners or PostgreSQL migrations are ready.

### Preventing False Greens in CI

- JUnit Jupiter engine and Gradle/Maven test tasks must discover `HttpInventoryAdapterIT`.
- Archive JUnit XML and verify required tests are not skipped.
- Inspect executed test counts, not just `BUILD SUCCESSFUL`.
- If a test is `@Disabled` due to environment errors, do not treat it as evidence that the adapter was tested.
- Classify failures into setup (WireMock failed to bind/context failure), transport (connection timeout), and behavior (wrong mapping).

### Minimum Diagnostic Bundle

```text
TEST: HttpInventoryAdapterIT.success_mapsResponseAndVerifiesHttpRequest
RUN_ID: it-<unique>
PROVIDER: inventory (WireMock localhost dynamic port)
REQUEST: GET /v1/stocks/SKU-42?warehouse=WH-HCM
HEADERS: X-Correlation-ID=..., X-Api-Key=[REDACTED]
STUB RESPONSE: 200 application/json
EXPECTED RESULT: StockLevel(SKU-42,WH-HCM,7)
ACTUAL RESULT/ERROR: <from execution>
MOCK REQUEST COUNT: <observed>
SPRING CONTEXT / CLIENT CONFIG: <version, sanitized>
```

Never fabricate `ACTUAL` when a test has not run, never send real API keys, and never write sensitive data into reports.

## 19. Exercise: HTTP Adapter Calling a Shipping Service

Suppose `ShippingGateway` must send:

```http
POST /v2/shipments HTTP/1.1
Content-Type: application/json
Idempotency-Key: order-it-001
X-Correlation-ID: trace-it-001

{
  "orderId": "order-it-001",
  "destination": "HCM",
  "weightKg": "1.25"
}
```

Hypothetical contract: 201 returns shipment ID/status `accepted`; 400 rejects without retry; 409 follows idempotency semantics; 429/503 allow bounded retries; timeout after POST is an uncertain outcome.

### Task A — Happy Path

Use WireMock/MockWebServer on a dynamic port, keeping the real adapter and JSON serializer. Stub 201 and assert:

- POST hits the right path, Content-Type, and headers.
- Body has `orderId`, `destination`, and `weightKg` **as a string** if required by the contract.
- Adapter returns `ShipmentReceipt` with correct id/status.
- Mock server records **exactly one** request.

### Task B — Headers and Invalid Response

Intentionally omit `Idempotency-Key` or change `Content-Type` in the adapter; the test must fail due to request verification. Stub HTTP 200 missing the shipment ID; the adapter must report a contract violation and not accept a meaningless receipt.

### Task C — 503, Timeout, and Retry

Build a scenario returning 503 on call 1 and 201 on call 2. If production has retry, assert two requests, identical idempotency key, successful outcome, and deadline not exceeded. On timeout after POST, do not claim the provider did not create the shipment; reconciliation/idempotency policy is required.

### Task D — API/DB/Outbox

Keep `OrderService`, PostgreSQL Testcontainers, and the real adapter, stubbing only the shipping provider. When the provider returns 503, assert the API error/pending state per contract and matching DB order/outbox state. If a Kafka event is sent, verify outbox/compensation; a DB rollback **does not** revoke an HTTP request already received by the provider.

### Evidence Table

| Boundary | Expected | What to observe |
|---|---|---|
| Adapter → fake server | Method/path/headers/JSON | WireMock journal or RecordedRequest |
| Fake server → adapter | Status/body/delay | Stub response + exception mapping |
| Adapter → domain | Receipt/typed error | JUnit assertions |
| API → service | Status/error JSON | TestRestTemplate/MockMvc/WebTestClient |
| Service → PostgreSQL | Commit/rollback/pending | JDBC/JPA readback after transaction |
| Outbox/Kafka | Event or pending state | Row/topic/projection per goal |
| CI | Required tests ran, no port conflicts | JUnit XML, sanitized logs |

**Completion criteria:** at least one test executes an HTTP request **over a socket to a fake server**, checking request, response, and errors; never mock the HTTP adapter under test, and explicitly state limitations regarding the real provider.

## 20. Pre-Merge Checklist

- [ ] Are the adapter/port and endpoint contract clearly described?
- [ ] Does the test keep the real production RestClient/WebClient/HTTP adapter?
- [ ] Does the fake server listen on TCP on a dynamic port rather than just being a mock bean?
- [ ] Is the base URL injected, not hard-coded to the production provider?
- [ ] Are connect/read/overall deadlines bounded and appropriately tested?
- [ ] Are method/path/query/headers/body/response mapping verified?
- [ ] Are request count and unmatched calls checked rather than ignored?
- [ ] Is 200 with an invalid body flagged as a contract error?
- [ ] Is 404 distinguished from available=0?
- [ ] Are 400/401/403 classified differently from 429/503/timeout?
- [ ] Does retry enforce max attempts, backoff, and deadline per policy?
- [ ] For POST retries, does the idempotency key remain unchanged?
- [ ] For WebClient, is the publisher subscribed and are signals verified with StepVerifier?
- [ ] Are API keys, tokens, PII, and sensitive payloads kept out of logs?
- [ ] Are redirects/TLS/proxies tested separately if in scope?
- [ ] Do mock server reset/lifecycle match Spring context caching and parallel execution mode?
- [ ] Do DB/Kafka use real resources when needed by the goal rather than accidental mocks?
- [ ] Do HTTP API integration tests assert DB state after commit and clean up properly?
- [ ] Are provider contract verification/sandbox smoke tests in place when real-provider checks are needed?
- [ ] Do JUnit/Gradle/Maven actually discover and execute the tests without skipping?

## 21. Self-Check Questions

**1. Do mocking `InventoryGateway` and using WireMock mean the same thing?** No. Mocking the gateway skips the adapter; WireMock replaces only the external HTTP server, keeping the real adapter and transport.

**2. Why use a dynamic port?** To avoid collisions with other processes/jobs and ensure each test context receives the real URL of its mock server.

**3. Does 200 with available=0 mean the same as a timeout?** No. One is a valid response; the other provides no reliable data.

**4. Will asserting only `StockLevel.available == 7` catch a wrong URL/header?** Not reliably. You must verify the request received by the mock server.

**5. Does RestClient return null by default when a provider returns 404?** Not under typical configuration; `retrieve()` treats 4xx/5xx as errors, and the adapter must map them explicitly.

**6. Must a timeout test measure an exact 300 ms?** No. Assert error type and a finite deadline instead of absolute elapsed time, which is prone to flakiness.

**7. Does a 503→200 retry scenario mean the sample adapter retries automatically?** No. The sample code has no retry; a real decorator/policy is needed before expecting two attempts.

**8. Is retrying a POST after timeout always safe?** No. The provider may have already committed the side effect; an idempotency/reconciliation contract is required.

**9. Why must `WebClient` be subscribed?** Reactive publishers are typically lazy; `StepVerifier` or the WebFlux runtime must subscribe for the request to execute.

**10. Does a passing WireMock test prove the production provider is correct?** No. It verifies the consumer against assumed contract stubs; provider verification or sandbox checks are needed where appropriate.

**11. What does `@DirtiesContext(AFTER_CLASS)` prevent?** It prevents a cached Spring context from retaining the base URL of a per-class mock server that has stopped.

**12. Why not mock OrderService in an API → DB → adapter test?** Because that is the code under test; mocking it breaks the real integration chain.

**13. Does a local DB rollback undo a remote HTTP payment/shipping call?** No. Remote side effects that already occurred must be handled via idempotency, saga/compensation, or appropriate contracts.

**14. Should real API keys be used when running local WireMock?** No. Use synthetic test values and verify production secret injection through a separate process.

**15. When should you choose MockWebServer over WireMock?** When you want simple queued responses and per-`RecordedRequest` inspection; WireMock is more convenient for complex matchers and stateful scenarios.

**Conclusion:** Testing an HTTP adapter at the network boundary means **keeping the real adapter and HTTP client code while replacing the external provider with a server listening on a real socket**. JUnit must observe both the request and the response—from path/query/header/body to JSON mapping, status/error handling, timeouts, and retries. Use Spring TestContext to inject dynamic base URLs, manage WireMock/MockWebServer lifecycles, and integrate PostgreSQL/Kafka Testcontainers when the workflow demands it. Finally, clearly distinguish evidence from a mock server from a verified provider contract so CI stays reliable without drawing conclusions beyond test scope.
