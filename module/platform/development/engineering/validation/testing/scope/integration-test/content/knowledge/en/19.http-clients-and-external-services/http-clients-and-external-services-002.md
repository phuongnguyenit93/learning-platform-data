# WireMock or Equivalent Tools for Controlled Requests and Responses

## 1. The Problem: Keeping the Real HTTP Client While Controlling the External Service

Suppose an online learning system enrolls a student in a course and then calls a **Partner Access API** to grant access to materials. The Spring Boot application uses `RestClient` to send `POST /v1/grants`. If a unit test only uses `when(partnerClient.grant(...)).thenReturn(...)`, the test can pass even if the actual HTTP adapter:

- Sends the wrong URL or HTTP method.
- Drops the `Authorization`, `Content-Type`, or `X-Idempotency-Key` header.
- Serializes `userId` into the `courseId` field, or swaps the two UUIDs.
- Fails to parse `201`, `400`, `409`, and `503` bodies properly.
- Uses unreasonable timeouts, unbounded retries, or changes the idempotency key on every attempt.
- Keeps a database transaction open while waiting on the external service and commits the wrong state when the partner fails.

Calling production directly from CI does not solve the problem: it depends on network, quota, and partner availability, and can cause **real side effects**. A sandbox is also typically hard to force into returning malformed JSON, `429`, connection resets, or timeouts on demand.

**WireMock** or an equivalent HTTP stub server provides the other end of the HTTP connection in the test environment. The application still uses its **real client adapter, JSON serializer, interceptors, error handlers, and retry policy**, while the test owns the server and dictates responses. WireMock records requests so tests can inspect method, path, query, headers, body, and call count.

This lesson belongs to the **HTTP Clients and External Services** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. The module focuses on integration testing between API, service, database, messaging, and external dependencies, practicing JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to keep test suites stable in CI.

> Principle: **mock on the partner service side, not the HTTP client itself that you are trying to verify.** WireMock results only prove the application adheres to the stubbed contract; they do not by themselves prove the production provider behaves that way.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish mocking a client from stubbing a server, choosing the test boundary suited to the defects you want to catch.
2. Run WireMock on a dynamic port and wire it into Spring Boot via `@DynamicPropertySource`.
3. Write request matchers by method, URL, query, header, and JSON; verify the request journal.
4. Deterministically produce `2xx`, `4xx`, `5xx`, malformed JSON, delays, and connection resets.
5. Verify retries, backoff, idempotency, and bounded network error handling.
6. Isolate mappings, scenarios, journals, test fixtures, and Spring context lifecycle.
7. Combine WireMock with PostgreSQL/Kafka Testcontainers when side effects need to be observed.
8. Design tests with sufficient depth without extrapolating beyond the exercised scope.

## 2. Choose the Test Boundary Before Choosing the Library

| Boundary | Real components | Replaced components | Valid evidence |
| --- | --- | --- | --- |
| **Service unit test** | Service business logic | Fake `PartnerAccessPort` | Business success/failure branching |
| **HTTP client adapter** | `RestClient`/`WebClient`, mapper, interceptors | Partner HTTP server via WireMock | URL, headers, JSON, status/error mapping, HTTP retries |
| **Spring REST client slice** | Spring message converters and client | Mock request factory/server | Serialization/client config in slice; no real HTTP socket |
| **Service + client** | Service bean, HTTP adapter | HTTP partner | Business error mapping and orchestration |
| **Service + database + partner** | Service/repository, PostgreSQL, HTTP adapter | HTTP partner | DB side effects and outbound contract |
| **API + database + partner** | MVC, security, service, DB, HTTP adapter | HTTP partner | Inbound requests and multi-layer side effects |
| **Kafka consumer + partner** | Kafka listener, client, broker | HTTP partner | Event → HTTP, retry/DLQ, idempotency |
| **Sandbox smoke** | Deployed app, network/provider sandbox | None or minimal | Contract drift, credentials, and topology in an authorized environment |

```mermaid
flowchart LR
    J["JUnit test"] --> C["Spring TestContext"]
    C --> App["Application service"]
    App --> Client["Real PartnerAccessClient"]
    Client -->|"HTTP to dynamic port"| Stub["WireMock HTTP server"]
    Stub --> Journal["Request journal"]
    App --> Repo["Real Repository if in scope"]
    Repo --> PG[("PostgreSQL Testcontainer")]
    J -. "Verify request" .-> Journal
    J -. "Read side effect" .-> PG
```

A `@WebMvcTest` with `@MockitoBean PartnerAccessClient` can be the right test for controller contracts, but it does not test outbound HTTP. A WireMock test calling only the client adapter does not need to start a database. **Do not treat `@SpringBootTest` as self-sufficient proof**: examine the code that actually runs and the oracles being asserted.

## 3. Illustrative HTTP Contract: Granting Course Access

Request sent by the application:

```http
POST /v1/grants HTTP/1.1
Content-Type: application/json
Accept: application/json
X-Idempotency-Key: 72bb8f5e-083a-48d0-8485-25c163d59ec7

{
  "userId": "11111111-1111-4111-8111-111111111111",
  "courseId": "22222222-2222-4222-8222-222222222222",
  "accessMode": "FULL"
}
```

Illustrative response:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{"grantId":"grant-123","status":"ACTIVE"}
```

| Status/situation | Assumed contract meaning | Client expectation |
| --- | --- | --- |
| `201` | Access newly granted | Parse `grantId`, `status`; validate required fields |
| `400` | Body violates schema | Do not auto-retry |
| `401/403` | Authentication/authorization failed | Do not treat as success; classify error properly |
| `404` | User/course does not exist at partner | Map error per contract |
| `409` | Conflict or duplicate operation | Do not assume success without reading error contract |
| `429` | Rate limit | Finite retry policy, inspect `Retry-After` |
| `500/503` | Partner error | Retry/fallback/pending per policy |
| Connection reset/timeout | No reliable response | Remote **may have processed**; preserve idempotency key |
| `201` with invalid JSON | Response violates contract | Report parse/validation error, no false success |

This is an instructional contract, not a real contract of a specific provider. HTTP statuses must be tied to the signed API documentation rather than assuming `409` is always idempotent or `404` is always permanent.

**Fixture:** use distinct `userId` and `courseId` to catch mappers swapping fields; use a distinct `requestId` per new operation. During retries of the **same operation**, preserve the exact same idempotency key.

## 4. WireMock and Equivalent Tools

| Tool | Mechanism | Best suited for | Limitations |
| --- | --- | --- | --- |
| **WireMock** | HTTP server stub, matchers, faults, scenarios, request journal | Real HTTP clients, multi-branch responses, and retries | Stub is not the production provider |
| **OkHttp MockWebServer** | Test HTTP server with response queue and recorded requests | HTTP client tests with simple request sequences | Matching/state machines are typically managed manually in test code |
| **Spring MockRestServiceServer** | Intercepts Spring client requests at the request factory level | `RestTemplate`/`RestClient` in test slices | Does not traverse a real HTTP socket |
| **MockServer** | HTTP expectations and verification | Complex matchers, endpoint simulation | Different API/lifecycle from WireMock |
| **Provider sandbox** | Endpoint operated by partner | Auth smoke, contract drift, TLS/network | Quota/network dependent, hard to inject rare faults |

**Pragmatic choice:** use WireMock when you need to verify the client actually sends HTTP matching the contract and handles controlled responses. Use `MockRestServiceServer` when only testing a Spring client at the request factory level; use a separate provider sandbox to periodically cross-check contracts, not as a dependency for every PR.

## 5. Components of WireMock

WireMock consists of:

- **Stub mapping:** request pattern → response definition.
- **Request matcher:** method, path, query, header, cookie, JSONPath, JSON structure, XML/XPath, etc. depending on protocol.
- **Response definition:** status, headers, JSON/body, delays, and network faults.
- **Request journal:** history of real requests the server received.
- **Scenario state:** first call returns `503`, next returns `201`, or polling sequences.
- **Priority:** choosing a stub when multiple patterns match.
- **Reset:** clearing mappings, scenarios, and requests before the next test uses the same server.

```mermaid
sequenceDiagram
    participant Test as JUnit
    participant App as Real HTTP client
    participant WM as WireMockServer
    participant RJ as Request journal
    Test->>WM: Register stub POST /v1/grants → 201
    Test->>App: grantAccess(command)
    App->>WM: HTTP POST JSON + headers
    WM->>RJ: Record request
    WM->>WM: Match stub
    WM-->>App: HTTP 201 JSON
    App-->>Test: Parsed DTO
    Test->>WM: verify(1, matching request)
    WM-->>Test: Request evidence
```

An overly broad stub—for example, any `POST` returning `201`—can mask wrong path/headers/body bugs. A stub that is too rigid on auto-generated headers or JSON field order creates brittle tests. **Match the parts the contract actually requires, then use the request journal to confirm the effects occurred.**

## 6. Dependencies and Configuration Properties

For a Spring Boot 3.2+ application using `RestClient`, common dependencies include Spring Web, JUnit/Spring Boot Test, and WireMock 3.x. Example **Gradle Groovy DSL**:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'

    // Illustrates WireMock 3.x API family; pin version per
    // project version catalog/maintenance policy.
    testImplementation 'org.wiremock:wiremock:3.9.2'

    // Only needed if the test uses real PostgreSQL.
    testImplementation 'org.testcontainers:junit-jupiter'
    testImplementation 'org.testcontainers:postgresql'
    runtimeOnly 'org.postgresql:postgresql'
}
```

Version numbers are syntax examples, **not claims of the latest version**. Choose versions approved by the project, compatible with Java/JUnit, and patched for security when implementing. `@AutoConfigureWireMock` belongs to Spring Cloud Contract WireMock integration if that dependency is present, **not a default Spring Boot Test annotation**.

The partner URL is configuration, not hardcoded in the client:

```yaml
partner:
  access:
    base-url: https://sandbox.partner.example.invalid
```

The `.invalid` address illustrates a URL that cannot accidentally call production. In tests, the property is overridden with the dynamic-port WireMock URL. With multiple partners, use **separate base URLs per adapter** to avoid sending payloads/credentials to the wrong host.

## 7. A Real Spring RestClient Adapter to Test

### 7.1. DTOs and Command

```java
import java.util.UUID;

public record GrantAccessCommand(
    UUID userId,
    UUID courseId,
    UUID requestId
) {}

public record GrantAccessRequest(
    UUID userId,
    UUID courseId,
    String accessMode
) {}

public record GrantAccessResponse(
    String grantId,
    String status
) {}
```

Partner DTOs are protocol models and should not directly expose JPA entities. When a partner uses snake_case, use `@JsonProperty` or explicit mappers rather than assuming both systems share the same naming convention.

### 7.2. Client Bean

```java
import java.util.Objects;

import org.springframework.core.env.Environment;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public class PartnerAccessClient {
    private final RestClient http;

    public PartnerAccessClient(
            RestClient.Builder builder, Environment environment) {
        String baseUrl = environment.getRequiredProperty(
            "partner.access.base-url");
        this.http = builder.baseUrl(baseUrl).build();
    }

    public GrantAccessResponse grant(GrantAccessCommand command) {
        var body = new GrantAccessRequest(
            command.userId(), command.courseId(), "FULL");

        GrantAccessResponse result = http.post()
            .uri("/v1/grants")
            .contentType(MediaType.APPLICATION_JSON)
            .accept(MediaType.APPLICATION_JSON)
            .header("X-Idempotency-Key",
                    command.requestId().toString())
            .body(body)
            .retrieve()
            .body(GrantAccessResponse.class);

        return Objects.requireNonNull(
            result, "Partner returned empty response body");
    }
}
```

The example uses Spring Framework 6.1+/Spring Boot 3.2+ with `RestClient` and appropriate Jackson/message converters. `retrieve()` typically throws an exception on HTTP 4xx/5xx unless the application configures another status handler.

**Not included in the example:** timeouts, retries, deep response validation, authentication headers, and typed business errors. These must be configured and tested separately. Do not assume `RestClient` automatically retries failed POSTs.

### 7.3. Bugs WireMock Must Catch

| Adapter bug | Evidence |
| --- | --- |
| Wrong HTTP method | `postRequestedFor` |
| Path missing `/v1` | `urlEqualTo("/v1/grants")` |
| Idempotency header not sent | `withHeader` + `verify` |
| Swapped `userId`/`courseId` | Two distinct UUIDs + JSONPath matcher |
| Sent JSON missing `accessMode` | JSONPath or strict JSON matcher |
| Mis-parsed `grantId` | Assert `GrantAccessResponse` |
| Sent two requests when retry is disabled | `verify(1, ...)` |

## 8. Dynamic-Port Server and Startup Timing

### 8.1. WireMockServer

```java
import com.github.tomakehurst.wiremock.WireMockServer;
import static com.github.tomakehurst.wiremock.core
    .WireMockConfiguration.wireMockConfig;

// Inside test fixture setup, not Java top-level:
WireMockServer partner = new WireMockServer(
    wireMockConfig().dynamicPort());
partner.start();

String baseUrl = partner.baseUrl(); // HTTP localhost + dynamic port.

// After all tests using the server finish:
partner.stop();
```

Dynamic ports prevent collisions when CI runs multiple workers and avoid requiring fixed 8080/8089 ports.

### 8.2. JUnit Jupiter Extension

WireMock 3.x supports a JUnit extension:

```java
@RegisterExtension
static WireMockExtension partner = WireMockExtension.newInstance()
    .options(wireMockConfig().dynamicPort())
    .build();
```

The extension manages lifecycle conveniently. However, when using `@DynamicPropertySource`, ensure the server **has already started before Spring resolves the URL**. Since the Spring context can be initialized during extension lifecycle, do not assume an arbitrary `@BeforeAll` always runs in time. The next example uses a static `WireMockServer` started on class initialization so ordering is explicit.

## 9. Spring Boot Integration Test: Real RestClient Calling WireMock

Goal: retrieve `PartnerAccessClient` from a real `ApplicationContext`, override **only** the partner base URL, call the client, and verify the HTTP request/response. Do not mock the client or `RestClient.Builder`.

### 9.1. JUnit Class Setup

```java
import java.util.UUID;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core
    .WireMockConfiguration.wireMockConfig;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Tag("integration")
@Tag("http-partner")
@SpringBootTest
@ActiveProfiles("test")
@DirtiesContext(classMode =
    DirtiesContext.ClassMode.AFTER_CLASS)
class PartnerAccessClientIT {

    private static final WireMockServer partner =
        new WireMockServer(wireMockConfig().dynamicPort());

    static {
        partner.start();
    }

    @DynamicPropertySource
    static void partnerEndpoint(DynamicPropertyRegistry registry) {
        registry.add("partner.access.base-url", partner::baseUrl);
    }

    @Autowired PartnerAccessClient client;

    @BeforeEach
    void resetWireMockState() {
        partner.resetAll();
    }

    @AfterAll
    static void closeWireMock() {
        partner.stop();
    }

    // Test methods appear in subsequent sections.
}
```

**Requirements:** WireMock 3.x, JUnit Jupiter, Spring Boot, and `PartnerAccessClient` from section 7 must be on the classpath. `@DirtiesContext(AFTER_CLASS)` prevents reusing a Spring context whose client points to a WireMock port that stopped after the class. In large systems, this can be replaced with a server sharing the context lifecycle or centralized management; do not place `@DirtiesContext` on every method just to reset the request journal.

### 9.2. Success: Stub Exact Request, Verify Parsed Response

```java
@Test
void postsExpectedPayloadAndParsesPartnerResponse() {
    UUID userId = UUID.fromString(
        "11111111-1111-4111-8111-111111111111");
    UUID courseId = UUID.fromString(
        "22222222-2222-4222-8222-222222222222");
    UUID requestId = UUID.randomUUID();

    partner.stubFor(post(urlEqualTo("/v1/grants"))
        .withHeader("X-Idempotency-Key",
            equalTo(requestId.toString()))
        .withHeader("Content-Type",
            containing("application/json"))
        .withRequestBody(matchingJsonPath(
            "$.userId", equalTo(userId.toString())))
        .withRequestBody(matchingJsonPath(
            "$.courseId", equalTo(courseId.toString())))
        .withRequestBody(matchingJsonPath(
            "$.accessMode", equalTo("FULL")))
        .willReturn(aResponse()
            .withStatus(201)
            .withHeader("Content-Type", "application/json")
            .withBody("""
                {"grantId":"grant-123","status":"ACTIVE"}
                """)));

    GrantAccessResponse result = client.grant(
        new GrantAccessCommand(userId, courseId, requestId));

    assertThat(result.grantId()).isEqualTo("grant-123");
    assertThat(result.status()).isEqualTo("ACTIVE");

    partner.verify(1,
        postRequestedFor(urlEqualTo("/v1/grants"))
            .withHeader("X-Idempotency-Key",
                equalTo(requestId.toString()))
            .withRequestBody(matchingJsonPath(
                "$.userId", equalTo(userId.toString())))
            .withRequestBody(matchingJsonPath(
                "$.courseId", equalTo(courseId.toString()))));
}
```

**Three layers of evidence:**

1. **Stub matcher** only returns `201` if the request matches the defined conditions.
2. **Result assertions** prove the HTTP client deserialized the `201` response into a DTO with exact values.
3. **Request journal verification** proves the server received an HTTP POST with the right URL/headers/body.

A single `assertThat(result).isNotNull()` would miss a mapper returning the wrong `grantId`. A stub returning `201` for any request would miss a wrong URL or header. Combine both request and response checks to avoid "false greens".

### 9.3. Verifying No Extra Requests Were Sent

```java
partner.verify(1,
    postRequestedFor(urlEqualTo("/v1/grants")));
partner.verify(0,
    deleteRequestedFor(urlMatching("/v1/grants/.*")));
```

In a scenario with retries disabled, `verify(1, ...)` catches clients issuing two POSTs. If the application has an active retry policy, do **not** assume one request is always right; assertion counts must match actual configuration.

## 10. Request Matchers: Catch the Contract Without Brittle Tests

### 10.1. Method and URL

`urlEqualTo("/v1/grants")` checks the relative URL with exact path and query string. If an endpoint has query params, use `urlPathEqualTo` and match params separately:

```java
partner.stubFor(get(urlPathEqualTo("/v1/eligibility"))
    .withQueryParam("userId",
        equalTo(userId.toString()))
    .withQueryParam("courseId",
        equalTo(courseId.toString()))
    .willReturn(okJson("""
        {"eligible":true}
        """)));
```

`urlPathEqualTo` matches only the path; `withQueryParam` checks query param names/values regardless of parameter order. When the application sends UTF-8, accented names, or characters needing URL encoding, add tests verifying actual encoding instead of using only ASCII strings.

### 10.2. JSON Structure, JSONPath, and Raw Body

Comparing JSON by structure is usually better than comparing raw strings:

```java
// These are matcher expressions used inside stubFor/verify.
withRequestBody(matchingJsonPath(
    "$.courseId", equalTo(courseId.toString())))

withRequestBody(equalToJson("""
    {
      "userId":"11111111-1111-4111-8111-111111111111",
      "courseId":"22222222-2222-4222-8222-222222222222",
      "accessMode":"FULL"
    }
    """))
```

- **JSONPath:** good when only certain fields belong to the contract and there are dynamic trace/request IDs.
- **JSON structural matcher:** good when the body is small and the schema is clear; compares structure rather than object key order or whitespace.
- **Raw text matcher:** only appropriate when exact byte/string representation is part of the contract (such as signatures or canonicalized XML).

When **no extra fields are allowed**, use a sufficiently strict matcher/JSON Schema policy. When fields outside the contract may vary, avoid asserting the whole JSON byte-for-byte, which makes tests flaky.

### 10.3. Headers and Content Negotiation

WireMock can check:

```java
withHeader("Content-Type", containing("application/json"))
withHeader("Accept", containing("application/json"))
withHeader("X-Idempotency-Key", equalTo(requestId.toString()))
```

These are matcher expressions inserted into rules. HTTP header names are case-insensitive per protocol; check semantic values, not order. Some clients add `User-Agent` or `Content-Length`: assert those headers only if they are actually part of the contract.

If a request requires `Authorization`, use a **test-only token** and mask it in logs. Never store production bearer tokens in stubs, Git, or CI reports. For HMAC, use a fake test secret and verify signatures against an independent golden payload.

### 10.4. Multipart, XML, and Form Data

For `multipart/form-data`, the boundary is dynamic so do not compare the entire body bytes as a fixed string. For XML, use XPath/structural matchers and pay attention to namespaces, BOM, and encoding. For form urlencoded, match form params instead of `equalTo` on raw body which is sensitive to ordering. **Choose the matcher based on the endpoint's protocol type**, rather than forcing everything into JSON.

## 11. Request Journal: Evidence of What the Client Sent

WireMock does more than return responses; it stores a request journal for verification:

```java
partner.verify(1,
    postRequestedFor(urlEqualTo("/v1/grants"))
        .withHeader("X-Idempotency-Key",
            equalTo(requestId.toString())));
```

### When the Partner Must Not Be Called

If application validation rejects a command before calling the adapter:

```java
// After invoking the service/controller with invalid input.
partner.verify(0,
    postRequestedFor(urlEqualTo("/v1/grants")));
```

For a synchronous request where validation stops before the HTTP client, verifying zero calls is meaningful. For a Kafka listener or async job, **verifying zero immediately after publish does not prove no request was made**, because the listener may not have run yet. Wait until processing completes (ack, terminal status, DLQ) before making the negative assertion.

### When a Request Fails to Match a Stub

Inspect the method, URL, query, headers, and raw body received in the journal; then check scenario state and priority. Do not add a wildcard stub returning 200 to make the test pass, as it hides the exact discrepancy you need to detect.

### Resetting State Between Tests

`partner.resetAll()` is a simple way to reset mappings, scenarios, and the request journal when the server belongs to one test class and no other tests share it. If multiple tests run in parallel against the same server, test A's reset can delete test B's mappings. Use separate servers, isolate test execution, or coordinate resource ownership intentionally.

## 12. Testing HTTP Error Responses and Adapter Error Mapping

`RestClient.retrieve()` normally throws an exception on 4xx/5xx statuses unless a custom status handler is configured. Example of an adapter test **with retries disabled**:

```java
import org.springframework.web.client.RestClientResponseException;

@Test
void partner503IsNotReportedAsSuccess() {
    partner.stubFor(post(urlEqualTo("/v1/grants"))
        .willReturn(aResponse()
            .withStatus(503)
            .withHeader("Content-Type", "application/json")
            .withBody("""
                {"code":"SERVICE_UNAVAILABLE"}
                """)));

    GrantAccessCommand command = new GrantAccessCommand(
        UUID.randomUUID(), UUID.randomUUID(), UUID.randomUUID());

    assertThatThrownBy(() -> client.grant(command))
        .isInstanceOf(RestClientResponseException.class);

    partner.verify(1,
        postRequestedFor(urlEqualTo("/v1/grants")));
}
```

If the application maps `503` to a custom `PartnerTemporarilyUnavailable` or has retries enabled, update the assertions to match production code instead of forcing the client to throw the default exception.

### Assigning Business Meaning at the Boundary

An adapter can translate HTTP errors into internal errors:

```java
public GrantAccessResponse grant(GrantAccessCommand command) {
    try {
        return invokePartner(command);
    } catch (RestClientResponseException ex) {
        if (ex.getStatusCode().value() == 409) {
            throw new PartnerConflictException(ex);
        }
        if (ex.getStatusCode().value() == 429
                || ex.getStatusCode().is5xxServerError()) {
            throw new PartnerTemporarilyUnavailable(ex);
        }
        throw new PartnerIntegrationException(ex);
    }
}
```

`invokePartner` and the exceptions here are **assumed parts to be implemented** by the application, not compilable standalone code. The rule is to **distinguish validation, auth, business conflict, and transient failure**; never turn all HTTP errors into `200` or an opaque "unknown" message that prevents controlled retries.

### Error Matrix to Test

| Partner error | HTTP status present? | Required oracle |
| --- | --- | --- |
| `400` invalid payload | Yes | Typed error, do not retry bad payload |
| `401/403` | Yes | Credential/policy error, do not report granted |
| `404` | Yes | Map according to partner resource semantics |
| `409` | Yes | Distinguish already-processed duplicate from other conflict |
| `429` | Yes | Retry budget and `Retry-After` per policy |
| `500/503` | Yes | Retry/pending/typed error, no false success |
| Timeout | Possibly not | Do not conclude partner has not executed side effect |
| Connection reset | Possibly not | Network error mapping and idempotency |
| `201` with invalid JSON | Yes | Response validation, do not treat null fields as success |

## 13. Controlled Timeouts and Network Faults

### 13.1. Timeouts Must Be Configured on the Real HTTP Client

Example factory configuration in Spring Framework 6.x:

```java
import org.springframework.http.client
    .SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

SimpleClientHttpRequestFactory factory =
    new SimpleClientHttpRequestFactory();
factory.setConnectTimeout(300); // milliseconds
factory.setReadTimeout(500);    // milliseconds

RestClient restClient = RestClient.builder()
    .requestFactory(factory)
    .baseUrl(partnerBaseUrl)
    .build();
```

This snippet illustrates factory configuration; `partnerBaseUrl` is the provided test URL, not a variable present in every class. With Apache HttpClient/JDK/Reactor Netty, connect/read/response timeout APIs differ. **A test verifying production timeouts must use the same client stack and configuration chosen by the application.**

### 13.2. Returning a Slow Response

```java
partner.stubFor(post(urlEqualTo("/v1/grants"))
    .willReturn(aResponse()
        .withFixedDelay(1500)
        .withStatus(201)
        .withHeader("Content-Type", "application/json")
        .withBody("""
            {"grantId":"late","status":"ACTIVE"}
            """)));
```

If the client has a 500 ms read timeout, the test can assert a timeout. However, timing easily flakes in CI; leave a wide margin, separate slow tests from fast tests, and assert the **error category/policy** rather than requiring an exact 500 ms on every run.

### 13.3. Connection-Level Faults Differ from HTTP 503

```java
import com.github.tomakehurst.wiremock.http.Fault;

partner.stubFor(post(urlEqualTo("/v1/grants"))
    .willReturn(aResponse()
        .withFault(Fault.CONNECTION_RESET_BY_PEER)));
```

With `503`, the client receives a status response; with connection reset, the client may not receive any valid status. Do not merge both errors under the assumption that "the partner definitely did not process the request." WireMock faults do not fully simulate DNS resolvers, TLS handshakes, corporate proxies, or network partitions; those scenarios may require a fault proxy or dedicated smoke tests.

### When to Use a Mock Exception Instead of WireMock?

If you only need to unit-test `AccessProvisioningService` handling `PartnerTimeoutException`, a fake adapter throwing that exception is fast and sufficient. If you want to test **client factory timeouts, HTTP status handling, and socket behavior**, a WireMock delay/fault test is the right boundary.

## 14. Retry and Idempotency: WireMock Scenarios, Not Sleep

WireMock controls responses; it **does not enable retries** for the application. Retries must exist in the production adapter or resilience layer (e.g., Spring Retry/Resilience4j) with a defined budget and backoff.

### 14.1. Returning 503 Once Then 201

```java
import static com.github.tomakehurst.wiremock.stubbing
    .Scenario.STARTED;

partner.stubFor(post(urlEqualTo("/v1/grants"))
    .inScenario("temporary-failure")
    .whenScenarioStateIs(STARTED)
    .willReturn(aResponse().withStatus(503))
    .willSetStateTo("recovered"));

partner.stubFor(post(urlEqualTo("/v1/grants"))
    .inScenario("temporary-failure")
    .whenScenarioStateIs("recovered")
    .willReturn(aResponse()
        .withStatus(201)
        .withHeader("Content-Type", "application/json")
        .withBody("""
            {"grantId":"grant-recovered","status":"ACTIVE"}
            """)));
```

In **a test using an adapter that actually has retry configured**:

```java
GrantAccessCommand command = new GrantAccessCommand(
    UUID.randomUUID(), UUID.randomUUID(), UUID.randomUUID());

GrantAccessResponse result = retryingClient.grant(command);
assertThat(result.status()).isEqualTo("ACTIVE");

partner.verify(2,
    postRequestedFor(urlEqualTo("/v1/grants"))
        .withHeader("X-Idempotency-Key",
            equalTo(command.requestId().toString())));
```

`retryingClient` is a placeholder name for a bean with a retry policy, not the minimal `client` from section 7. If the adapter does not retry, the scenario must terminate at `503`; a test expecting two requests in that case is a **wrong test**.

### 14.2. Invariants to Preserve

| Invariant | Reason |
| --- | --- |
| Maximum number of attempts | Avoids a retry storm during prolonged partner outages |
| Preserve `X-Idempotency-Key` | Allows partner to deduplicate a single operation |
| Preserve business payload | Must not retry toward a different course/user |
| Retry only appropriate statuses | Do not wastefully repeat schema-error `400` |
| Bounded backoff | Avoids exceeding quotas or holding threads indefinitely |
| Terminal error when budget exhausted | Prevents false success |
| Observe request journal | Counts attempts and headers per request accurately |

### 14.3. POST Retries After Timeout Can Create Double Side Effects

The partner may **have granted access and committed**, while the `201` response was lost on the network. The client times out and re-sends the POST. If each attempt uses a new request ID, two grants can be created. Therefore, retries must rely on idempotency/reconciliation per contract, not merely because an error "looks transient."

WireMock helps verify the key **does not change** across attempts; it does not prove the production provider actually deduplicates. That requires contract tests/sandbox checks at a different boundary.

### 14.4. Do Not Use Wall-Clock Sleep to Control Retry Ordering

Do not write `Thread.sleep(2000)` and then count requests. For synchronous retries, wait for the call to return; for async retries, use Awaitility or a terminal status with a timeout before verifying. If a test needs to measure backoff, test the policy/controllable clock scheduler in a dedicated test rather than asserting tight wall-clock timings.

## 15. Stateful Scenarios, Polling, and Stub Priority

Scenario state is useful for multi-step protocols:

```text
POST /v1/grants → 202 {"operationId":"op-42"}
GET /v1/operations/op-42 → 200 {"status":"PENDING"}
GET /v1/operations/op-42 → 200 {"status":"ACTIVE"}
```

Tests must assert polling count, timeout, operation ID URL, and final status. If multiple tests share WireMock, scenario names/states can bleed across tests; use separate servers or unique scenario IDs with controlled resets.

An endpoint that simply needs to return `404` does not need scenario state. The less state a stub has, the easier it is to understand and the fewer order dependencies it creates.

### Priority

When multiple stubs match the same request, WireMock uses a priority mechanism. Do not add a high-priority wildcard stub `any(urlMatching(".*"))` returning `200`: it can swallow requests with wrong paths. Use specific matchers and only configure a fallback when you explicitly want to assert responses for unmatched requests.

### Response Sequences and Idempotency

A `503 → 201` scenario simulates partner recovery, **not** partner deduplication of duplicate requests. To test **application** idempotency, assert keys/payloads and DB state; to prove idempotency at the provider, run contract tests verified by the provider.

## 16. Contract-Violating Response Bodies and Schema Drift

HTTP `201` can still carry an unexpected body:

```json
{
  "grant_id": "grant-123",
  "state": "ACTIVE"
}
```

When the DTO expects `grantId` and `status`, the JSON decoder may produce an object containing nulls or reject unknown fields depending on configuration. A test doing only `assertThat(result).isNotNull()` will miss this. Required fields must be checked after deserialization:

```java
partner.stubFor(post(urlEqualTo("/v1/grants"))
    .willReturn(aResponse()
        .withStatus(201)
        .withHeader("Content-Type", "application/json")
        .withBody("""
            {"grantId":null,"status":"ACTIVE"}
            """)));

// Adapter contract: a null grantId must not count as success.
// If current code only checks requireNonNull(response), the test will catch
// the gap via the assertion/exception required by the contract.
```

Define policies for status enums, null fields, content types, timezones, decimal precision, unknown fields, oversized bodies, and malformed JSON. An independent **golden JSON** separate from the DTO mapper is essential: serializing and deserializing with the same mapper can pass even when both use field names that violate the contract.

### Contract Drift

WireMock can return the exact JSON written by the test author while the production partner has already changed its schema. Combine OpenAPI/provider documentation, consumer-driven contracts (if supported by both sides), scheduled sandbox tests, and versioned golden fixtures. **Do not edit stubs just to match buggy code** without confirming the contract actually changed.

## 17. Service + WireMock: Tracking Application Side Effects

A business use case might:

1. Read an enrollment in `PENDING_ACCESS`.
2. Call the partner through the real `PartnerAccessClient`.
3. If the `201` response is valid, save `grantId` and status `ACTIVE`.
4. If `503`, keep `PENDING_ACCESS` or transition to `RETRYABLE` per policy; never report `ACTIVE`.

```text
Given:
  Enrollment E exists in the database; access_state=PENDING.
  WireMock is ready to return 201 or 503 depending on the test.

When:
  AccessProvisioningService runs via Spring bean,
  calling the real PartnerAccessClient.

Then:
  WireMock request journal shows correct user/course/key.
  PostgreSQL has the final state per business contract.
```

At this level there are **two independent oracles**:

- **WireMock:** what was sent to the partner; what response was returned.
- **PostgreSQL/JDBC:** after the service returns or fails, what state the application committed.

Asserting only the request journal does not prove business state. Asserting only DB `ACTIVE` leaves open the chance the service updated state without sending valid HTTP. Check both whenever the contract requires both.

### Be Careful with Transactions

Do not assume wrapping an HTTP call in `@Transactional` rolls back **access already granted at the partner**. If the partner returns 201 and the subsequent PostgreSQL UPDATE fails, the remote side effect may remain. A resilient architecture often persists a command/outbox in a PostgreSQL transaction, then has a worker call the partner with an idempotency key and reconciliation. Not every application needs an outbox, but **tests must reflect the real transaction path** instead of relying on test rollback to erase out-of-process side effects.

## 18. WireMock + PostgreSQL Testcontainers: Testing Both HTTP and Data

When the question is **"does a partner 503 cause the application to wrongly mark access as granted?"**, we need to exercise both the real HTTP client and observe PostgreSQL.

### 18.1. Hypothetical Data Contract

The application has an `access_grants` table:

```sql
-- Illustrative schema. Real projects use Flyway/Liquibase migrations.
CREATE TABLE access_grants (
    id UUID PRIMARY KEY,
    enrollment_id UUID NOT NULL UNIQUE,
    request_id UUID NOT NULL UNIQUE,
    partner_grant_id TEXT,
    status TEXT NOT NULL
        CHECK (status IN ('PENDING', 'ACTIVE', 'FAILED'))
);
```

`AccessProvisioningService` reads a `PENDING` row, calls `PartnerAccessClient`, and transitions to `ACTIVE` if the response is validated; on transient partner failure, it keeps `PENDING` or marks retry per contract.

### 18.2. Spring Context Configuration with Two Test Resources

```java
@Tag("integration")
@Tag("database")
@Tag("http-partner")
@SpringBootTest
@ActiveProfiles("test")
@Testcontainers
@DirtiesContext(classMode =
    DirtiesContext.ClassMode.AFTER_CLASS)
class AccessProvisioningIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    private static final WireMockServer partner =
        new WireMockServer(wireMockConfig().dynamicPort());

    static {
        partner.start();
    }

    @DynamicPropertySource
    static void dependencies(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);
        registry.add("partner.access.base-url",
            partner::baseUrl);
    }

    @Autowired AccessProvisioningService provisioning;
    @Autowired JdbcTemplate jdbc;

    @BeforeEach
    void resetPartner() {
        partner.resetAll();
    }

    @AfterAll
    static void stopPartner() {
        partner.stop();
    }
}
```

This is a skeleton for a project with Spring Boot Test, PostgreSQL driver, Flyway/Liquibase, Testcontainers JUnit/PostgreSQL, and WireMock. Add the corresponding imports from earlier sections and a real `AccessProvisioningService`. `@Container static` typically scopes lifecycle to the test class; `@DirtiesContext(AFTER_CLASS)` prevents Spring from reusing a context pointing to stopped container/HTTP stubs.

**Do not use H2 instead of PostgreSQL and claim PostgreSQL constraints/transactions were tested.** For this test, the schema must be created by the application's migrations before seeding fixtures; if parent tables/foreign keys exist, fixtures must seed valid rows.

### 18.3. Partner Returns 503 Scenario

```java
@Test
void partner503DoesNotMarkGrantActive() {
    UUID enrollmentId = UUID.randomUUID();
    UUID requestId = UUID.randomUUID();

    // Fixture committed before service call.
    jdbc.update(
        """
        INSERT INTO access_grants(
            id, enrollment_id, request_id, status
        ) VALUES (?, ?, ?, 'PENDING')
        """,
        UUID.randomUUID(), enrollmentId, requestId
    );

    partner.stubFor(post(urlEqualTo("/v1/grants"))
        .willReturn(aResponse().withStatus(503)));

    // Assumed contract: transient error is thrown for scheduler
    // to retry elsewhere; no immediate retry inside the method.
    assertThatThrownBy(() ->
        provisioning.provision(enrollmentId)
    ).isInstanceOf(PartnerTemporarilyUnavailable.class);

    String state = jdbc.queryForObject(
        """
        SELECT status FROM access_grants
        WHERE enrollment_id = ?
        """,
        String.class, enrollmentId
    );
    assertThat(state).isEqualTo("PENDING");

    partner.verify(1,
        postRequestedFor(urlEqualTo("/v1/grants")));
}
```

This is an **oracle template**, not a runnable test without `AccessProvisioningService` and typed exceptions. If production retries inside the method, adjust the expected request count to match the budget. If the service chooses to record `FAILED` on `503`, assert according to the **real contract** rather than forcing `PENDING`.

### 18.4. Happy Path and Durable Data

A complementary test:

```text
Given: Access grant in status PENDING; WireMock returns 201
       {"grantId":"grant-123","status":"ACTIVE"}
When:  AccessProvisioningService calls the real client
Then: WireMock receives exact POST, JSON, request ID
And:  PostgreSQL has status=ACTIVE and partner_grant_id=grant-123
And:  No duplicate rows for the same enrollment_id/request_id
```

If a test uses `@Transactional` on the method and a `REQUIRED` service joins that test transaction, queries may see uncommitted data that gets rolled back at the end of the test. To verify **business commits**, avoid wrapping the outer test in a test-managed transaction; read data after the service returns via an independent JDBC/transaction lookup.

### 18.5. Remote Success Followed by Local Commit Failure

```text
Partner returned 201 and created the grant in the external system.
Subsequent PostgreSQL UPDATE access_grants fails.
→ PostgreSQL rollback does not delete the grant at the partner.
```

A WireMock test can prove the outbound request occurred and the DB did not update, though it does not automatically perform compensation/revocation at the provider. The application needs its own reconciliation, idempotent retry, or compensation policy; add tests for it if that is a critical invariant.

## 19. Kafka Consumer Calling HTTP Partner: Another Boundary

When a system uses a transactional outbox or Kafka:

```mermaid
flowchart LR
    API["Enrollment API"] --> PG[("PostgreSQL + outbox")]
    PG --> Pub["Outbox publisher"]
    Pub --> K[("Kafka Testcontainer")]
    K --> Listener["Access consumer"]
    Listener --> Client["Real PartnerAccessClient"]
    Client --> WM["WireMockServer"]
    Listener --> PG
    Test["JUnit"] -. "Event ID + state" .-> PG
    Test -. "Request journal" .-> WM
```

### Choosing the Right Evidence

| Test | Real running boundary | Oracle |
| --- | --- | --- |
| HTTP client adapter | `RestClient` → WireMock | Request/response |
| Service + HTTP stub | Service/client → WireMock | Error mapping, business state if real DB |
| Publisher → Kafka | Real producer → Testcontainers broker | Topic, record key, schema |
| Kafka listener → partner | Broker → listener → HTTP client → WireMock | Message processed and HTTP journal |
| API → outbox → consumer | MVC, DB, Kafka, adapter | Cross-boundary side effects by correlation ID |

For consumer integration, send the message through a **real Kafka broker** when the goal is testing deserializers/topics/consumer groups; calling `listener.handle(event)` directly is only a handler/component test.

Each scenario should use its own `eventId`/`requestId`. Wait for consumer completion via DB state, ack, DLQ, or terminal command status with a timeout (e.g., Awaitility). Do not use `Thread.sleep` and assume the listener has run. For **no outbound HTTP** assertions, confirm the event finished processing before calling `verify(0, ...)`.

### Retry / At-Least-Once

Kafka may redeliver records depending on configuration. Consumers must handle idempotency when business logic requires it; WireMock key verification must check a durable operation key rather than a fresh UUID on every listener retry. If a handler calls the partner successfully but loses the ack, it may invoke again; tests should verify deduplication/reconciliation.

## 20. Isolation: Ports, Mappings, Scenarios, Journal, and Spring Context Cache

An unstable WireMock suite usually suffers from lifecycle issues rather than HTTP protocol bugs.

### 20.1. Isolating State per Test

- Use fresh `requestId` and business IDs for each scenario.
- Register stubs **before** triggering the action.
- Reset mappings, request journal, and scenario state at the start of each method if the server is owned solely by that class.
- Never share one global `WireMockServer` across parallel tests that call `resetAll()`.
- Wait for/stop async workers before resetting the server.
- Use dynamic ports; never hardcode port numbers or use production base URLs.

### 20.2. Spring TestContext Cache Can Retain a Stopped Server's URL

Spring caches `ApplicationContext` instances across classes with equivalent configuration. `PartnerAccessClient` may hold a `RestClient` built with WireMock A's URL. If A stops after its class finishes and class B reuses that context, B can hit `connection refused`.

Three options:

1. **Separate context matching server lifecycle:** use `@DirtiesContext(AFTER_CLASS)` when the context's client cannot be reused.
2. **Stub server lives alongside the context/suite:** manage ownership so it is not stopped while beans still use it.
3. **Separate cache keys or dependency configs:** when each test class requires a distinct server.

`@DirtiesContext` incurs expensive Spring context rebuilds; do not use it in place of `partner.resetAll()` if you only want to clear the request journal.

### 20.3. Async Requests Arriving After Teardown

If test A registers a stub, sends an event, and finishes before the consumer makes its HTTP call, A's `@AfterEach` may delete mappings the consumer needs. A's request can arrive during test B and pollute B's journal.

**Solution:** define a terminal processing state, await it with a timeout, and then clean up resources properly. Or give each test its own server/namespace, especially when multiple jobs run concurrently.

### 20.4. JUnit Resource Locks Do Not Lock Across JVMs

`@ResourceLock` coordinates tests within JUnit Jupiter's scheduler but does not protect across multiple Gradle/Maven forks or CI runners on different machines. For shared partner stubs/Redis/Kafka/PostgreSQL, prefer dedicated resources or namespacing over relying on in-JVM locks.

## 21. "False Green" Patterns When Mocking HTTP

| Anti-pattern | Why unreliable? | Fix |
| --- | --- | --- |
| Mock `PartnerAccessClient` and `verify(grant)` | No real HTTP request | Use the real adapter with WireMock at the other end |
| Wildcard stub returning 200 for any URL | Wrong path/body still accepted | Specific matchers + journal |
| Assert only the parsed response | Unknown what the client actually sent | Verify method, path, header, JSON |
| Generate request JSON with the same mapper under test for round-trip | Both sides may share wrong schema | Independent golden JSON/contract |
| Use the same UUID for user and course | Fails to catch swapped-field mappings | Fixtures with distinct IDs |
| Test 503 without asserting business state | Service might wrongly mark ACTIVE | Independent PostgreSQL query by ID |
| Claim network timeout is tested because a mock throws an exception | Real HTTP client timeout config never ran | Dedicated WireMock delay/fault test |
| Unbounded retries | Test hangs or hammers partner | Retry budget + request count |
| Retry with a new idempotency key | Risk of duplicate side effects | Keep command key stable across attempts |
| Treat 201 with null fields as success | Missing response validation | Assert contract fields and typed errors |
| `@BeforeEach resetAll()` on shared server in parallel | Deletes another test's stubs | Dedicated servers or controlled concurrency |
| Stop server while Spring context is cached | Client points to non-existent URL | Align server/context lifecycles |
| Verify zero calls right after Kafka produce | Consumer may not have run yet | Wait for terminal processing |
| Call real sandbox on every pull request | Flaky, quota, unintended effects | WireMock in PRs, separate sandbox job |
| Treat a 201 stub as proof the production provider works | Contract may have drifted | Consumer-driven contract/sandbox smoke |

## 22. Boundary-Based Troubleshooting Workflow

```mermaid
flowchart TD
    A["HTTP client test fails"] --> B{"Did WireMock receive the request?"}
    B -->|No| C["Check base URL/port, startup,<br/>Spring context cache, proxy/network"]
    B -->|Yes| D{"Did the request match a stub?"}
    D -->|No| E["Check method/path/query,<br/>headers, JSON, priority/scenario"]
    D -->|Yes| F{"Did the client parse/map the response properly?"}
    F -->|No| G["Check Content-Type, DTO,<br/>JSON serializer, error handler"]
    F -->|Yes| H{"Are business side effects correct?"}
    H -->|No| I["Check transaction, fixture,<br/>retry, idempotency, async"]
    H -->|Yes| J["Check oracle and assertion timing"]
    C --> K["Fix the right boundary and rerun suite"]
    E --> K
    G --> K
    I --> K
    J --> K
```

| Symptom | Causes to check | Priority evidence |
| --- | --- | --- |
| `Connection refused` | WireMock not started, stale URL/port | Resolved URL, server lifecycle |
| WireMock returns unexpected 404 | Stub did not match | Unmatched requests, matcher priority |
| Missing `X-Idempotency-Key` header | Broken interceptor/client builder | Request journal |
| `201` with `grantId=null` | Schema/DTO mapping drift | Raw response and response validation |
| Retry count exceeds budget | Misconfigured retry policy | Journal count/trace |
| Flaky timeout in CI | Delay and client timeout thresholds too close | Timeout configuration, runner load |
| `503` but DB still ACTIVE | Faulty service error handling | DB query by request ID |
| Class B fails after class A | Context reuse after server A stopped | Context lifecycle, dynamic properties |
| Kafka listener does not call partner | Message unconsumed or wrong topic/group | Broker offset/ack, consumer status |
| Stub passes, sandbox fails | Real auth/TLS/contract differs | Contract review and smoke logs |

Read errors by layer. If WireMock never received a request, editing a JSON matcher is the wrong fix; if WireMock matched but database state is wrong, inspect transaction/orchestration rather than loosening the stub.

## 23. Organizing Test Groups in CI

To preserve speed and reliability, do not put every dependency into one mega-test.

| Group | Components | Suggested trigger |
| --- | --- | --- |
| Unit/component | Service + mock port, JSON logic | Every pull request |
| HTTP client slice | Spring client + mock request factory | Every PR or when adapter changes |
| WireMock integration | Real HTTP client + WireMockServer | Mandatory integration group |
| Service/DB/HTTP integration | Spring service + PostgreSQL Testcontainers + WireMock | Business-critical CI integration |
| Messaging integration | Kafka Testcontainers + listener + WireMock | When messaging/handlers change |
| Provider sandbox smoke | Real authorized environment/credentials/network | Dedicated job controlling quota and secrets |

Example tags:

```java
@Tag("integration")
@Tag("http-partner")
class PartnerAccessClientIT {
    // ...
}
```

Gradle can split source sets and JUnit Platform tags; Maven can use Failsafe/Surefire by naming/tags. **Tags alone do not guarantee tests are discovered and executed**: inspect pipeline reports for executed test counts, failures, and skipped tests rather than just `BUILD SUCCESSFUL`.

### Protecting Secrets and Data

Use only fake API keys/tokens in WireMock tests; never commit production bearer tokens or PII payloads into stubs/CI logs. For HMAC, use a dedicated test secret and golden payload, verifying hashes/signatures without printing secrets. When real credentials must be verified, do so in a sandbox job with proper permissions and secret management.

When tests fail, record method/path/status, request IDs, matcher mismatches, retry counts, timeout config, Spring startup logs, and scoped PostgreSQL/Kafka logs. Mask `Authorization`, cookies, webhook signatures, and sensitive request/response contents.

## 24. Hands-On Exercise: Provisioning Access with Success and Transient Failures

A team has `PartnerAccessClient` implementing:

```text
POST /v1/grants
Content-Type: application/json
X-Idempotency-Key: UUID

Body: userId UUID, courseId UUID, accessMode FULL
201: {"grantId":"...","status":"ACTIVE"}
400: invalid payload, no retry
409: conflict must map meaningfully
503: retry up to two attempts if policy is enabled
Connection reset: network error with unknown remote processing outcome
```

### Requirements

1. Create a dynamic-port `WireMockServer` and inject its URL into Spring Boot.
2. Use specific matchers for method/path, idempotency header, and all three JSON fields.
3. Stub `201`, assert `GrantAccessResponse` and one request in the journal.
4. Stub `400`, assert typed error and no retry.
5. Build a `503 → 201` scenario, verifying two requests with the same key if retry is configured.
6. Simulate a connection reset using a WireMock fault, verifying the network error type.
7. Add PostgreSQL Testcontainers: when the partner returns `503`, `ACTIVE` must not be persisted.
8. Rerun tests in a different order, maintaining distinct UUIDs and resetting scenario state.

### Oracle Hints

| Scenario | WireMock setup | Oracle |
| --- | --- | --- |
| Happy path | `POST` matching JSON/header → 201 | Result fields, verify exactly one request |
| Wrong path | Stub only `/v1/grants` | Test fails if client calls another URL |
| Swapped UUIDs | JSONPath with distinct user/course IDs | Field-by-field request verification |
| Invalid payload | Stub 400 | No retry and typed error |
| Transient partner fault | Scenario 503 → 201 | Attempts and idempotency key |
| Network reset | Fault on connection | No false success, safe retry handling |
| Partner 503 + DB | WireMock + real PostgreSQL | PENDING/FAILED state per contract |
| Kafka consumer | Kafka broker + WireMock | Await consumer processing, verify journal |

### Testing the Suite's Fault-Detection Power

Intentionally inject each mutation **on a throwaway test branch**:

- Change `/v1/grants` to `/grants`.
- Swap `userId` and `courseId`.
- Remove the `X-Idempotency-Key` header.
- Allow unbounded retries.
- Swallow 503 and return a fake `ACTIVE` response.
- Stop `WireMockServer` while still reusing a cached Spring context.

Each mutation should cause at least one test to **fail because an invariant was violated**, not merely due to an accidental setup artifact. Restore application code afterward; do not keep destructive mutations on the branch.

### Self-Assessment Questions

1. What is the difference between mocking `PartnerAccessClient` and stubbing an HTTP server?
2. Why are dynamic ports useful for WireMock in CI?
3. What information does `@DynamicPropertySource` provide to the client bean?
4. Does a stub returning 201 automatically prove the request body/headers are right?
5. How do `urlEqualTo` and `urlPathEqualTo` differ when query params are present?
6. When should you use JSONPath instead of comparing a raw JSON string?
7. How does the request journal help detect unintended retries?
8. Does a WireMock scenario `503 → 201` cause `RestClient` to retry automatically?
9. Why can retrying a POST after a timeout create duplicate side effects?
10. What state must be reset between tests using WireMock scenarios?
11. Why can the Spring context cache point to a stopped `WireMockServer`?
12. Which oracles are needed to prove a partner 503 did not leave the DB `ACTIVE`?
13. Does an outbox event prove the Kafka consumer has called the partner?
14. Does WireMock prove the production provider always adheres to the contract?
15. What condition must an async "no outbound call" test wait for?

## 25. Review Checklist Before Putting WireMock Integration Tests into CI

- [ ] The test states clearly which HTTP adapter/service/DB/Kafka components are real and which are stubbed.
- [ ] The HTTP client adapter itself is not mocked when testing outbound protocol.
- [ ] The partner URL comes from properties; tests point only to dynamic-port WireMock.
- [ ] WireMock starts before Spring resolves the base URL.
- [ ] Stubs match method, path/query, headers, and essential JSON.
- [ ] The request journal is verified, not just the response.
- [ ] Distinct user/course/request IDs are used to catch field swaps and order dependencies.
- [ ] Stubs are not overly broad so contract-violating requests receive 200/201.
- [ ] `2xx` responses are checked for required fields and Content-Type.
- [ ] Tests cover `4xx`/`5xx`/network errors with policy-compliant mapping.
- [ ] Retries have a finite budget and preserve the idempotency key for the same operation.
- [ ] Timeouts are configured on the real client and asserted with reasonable thresholds.
- [ ] Negative assertions ("partner not called") run only after processing completes.
- [ ] Stateful scenarios and request journals are reset cleanly.
- [ ] Parallel tests do not share a server and reset each other's mappings.
- [ ] Spring context cache and `WireMockServer` lifecycle are compatible.
- [ ] When DB side effects matter, real PostgreSQL Testcontainers/migrations are used.
- [ ] When message delivery matters, traffic goes through a real Kafka broker/listener.
- [ ] Out-of-process HTTP calls are not assumed to roll back with PostgreSQL transactions.
- [ ] Tests do not call production or use real credentials/user data.
- [ ] CI discovers/runs the right test group, reports test counts, and masks secrets in logs.

## 26. Summary

**WireMock or an equivalent HTTP stub server enables controlled testing of external service communication without replacing the application's own HTTP client with a mock.** Keeping real `RestClient`/`WebClient`, mappers, interceptors, and retry policies lets you catch wrong methods/paths/headers/bodies, response parsing errors, status classification bugs, timeouts, retries, and idempotency issues through real HTTP requests to a test server.

Do not stop at a stub returning 201: verify the request journal and deserialization output; when business side effects live in PostgreSQL or Kafka, expand the boundary and use appropriate independent oracles. Manage dynamic ports, fixture IDs, scenario state, async completion, Spring TestContext caching, and transactions so tests remain order-independent. With JUnit, Spring TestContext, WireMock, and Testcontainers applied purposefully, your integration test suite will both catch partner communication defects and remain stable and safe in CI.
