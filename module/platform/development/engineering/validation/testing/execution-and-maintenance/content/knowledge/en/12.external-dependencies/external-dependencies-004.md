# HTTP Simulation with WireMock or Equivalent Tools

Applications frequently depend on external HTTP services such as payment gateways, shipping services, identity systems, partner APIs, or other microservices. During testing, calling these services directly can make results dependent on the network, sandbox state, third-party data, rate limits, and service availability windows. One run may succeed today yet fail tomorrow even though the application code has not changed.

HTTP simulation helps control dependency responses so you can verify how the application handles success outcomes, errors, timeouts, and abnormal data. WireMock is a popular choice in the Java ecosystem; other tools such as MockWebServer, MockServer, or Mock Service Worker may fit other languages and architectures. What matters is that the simulation model has a clear scope, accurately reflects the contract under test, and is isolated per test run.

## 1. Why simulate HTTP dependencies?

An integration test may need to verify that the application sends the right requests and handles responses according to the contract. If the test always calls the real service, results are also affected by factors outside the scope of the application under test:

- Partner services being unavailable or under maintenance.
- Network, DNS, proxy, TLS, or firewall issues.
- Sandboxes changing data or configuration between runs.
- Request quotas, rate limits, or usage caps being exhausted.
- External data that cannot be reliably reset to the desired state.
- Services returning slow errors, flapping, or lacking a way to trigger specific scenarios on demand.

A mock HTTP server allows tests to predefine which requests are recognized and which responses are returned. As a result, teams can repeatably verify multiple processing branches, including rare conditions like `429`, `503`, malformed responses, or timeouts.

Simulation does not replace all testing against real services. It verifies how the application interacts with a described contract. Supplemental tests against sandboxes, integration environments, or provider contracts are needed to confirm the simulated contract still matches the live service.

## 2. Distinguishing mocks, stubs, fakes, and sandboxes

Terms are often used interchangeably in conversation, though their goals differ:

| Approach | Purpose | Example |
|---|---|---|
| Stub | Returns predetermined responses for matching requests. | A `POST /payments` request receives a `201` response. |
| Mock | In addition to returning responses, allows verifying interactions that occurred. | Confirming the application sent the expected idempotency header and only sent one request. |
| Fake | A simplified implementation replacing the real service while still performing part of its behavior. | An in-memory repository or a simulated server maintaining simple state. |
| Sandbox | A real or near-real environment operated by the vendor using test data and credentials. | A payment provider sandbox accepting test transactions. |
| Service virtualization | Simulates one or more services and complex dependency behaviors. | Simulating multiple APIs, latencies, and network errors in an integration environment. |

WireMock is typically used as an HTTP stub/mock server. It can return conditional responses, record requests, and verify call counts. A sandbox remains a vendor-managed system; do not refer to a local mock as a sandbox.

## 3. Choosing the right simulation tool

Choose a tool based on protocol, language, how tests launch, state-control capabilities, and CI integration level.

| Tool | Suitable when | Considerations |
|---|---|---|
| WireMock | Java services or any HTTP client needing a standalone stub server. | Matching by method, URL, header, query, and body; response templates/delays/scenarios; request journal and verification. |
| OkHttp MockWebServer | Java/Kotlin projects using OkHttp or needing a lightweight in-test HTTP server. | Queues responses sequentially, inspects received requests; well-suited for client and HTTP protocol tests. |
| MockServer | Needing complex expectations, request verification, or running as a standalone server/container. | Provides expectation and verification APIs; requires keeping server/client configuration and versions in sync. |
| Mock Service Worker (MSW) | JavaScript/TypeScript web apps needing request interception in the browser or Node. | Simulates at the application network layer without modifying API-calling code; well-suited for frontend tests. |
| Mountebank | Needing to simulate multiple protocols or dependencies in a service virtualization setup. | Can simulate HTTP and other protocols; requires operating the server and managing imposters. |

Do not pick a tool based solely on feature count. Consider who owns mappings, how state is reset, how ports are allocated across workers, container compatibility, and how unmatched requests are debugged.

## 4. How WireMock works

WireMock runs as an HTTP server. The test or application under test sends requests to this server instead of the real service endpoint. Stub mappings describe request matching criteria and the corresponding responses.

```text
Test / application under test
          |
          | HTTP request
          v
     WireMock server
          |
          +--> Search mappings matching method, URL, header, query, body
          |
          +--> Matching mapping found?
                 |                 |
                Yes                No
                 |                 |
                 v                 v
        Return configured     Return default response
            response              (typically 404)
                 |
                 v
         Record request
       in request journal
                 |
                 v
      Test checks outcome
     and verifies interaction
```

When no mapping matches, WireMock typically returns `404` and records the unmatched request. This is a useful signal: the application may have called the wrong path, method, query, header, or body. Do not configure automatic fallback proxying unmatched requests to the real service, as that makes tests non-deterministic and can send test data externally.

### 4.1. Core components

- **Stub mapping:** criteria to recognize a request and the response to return.
- **Request matcher:** rules matching method, URL/path, query parameters, headers, cookies, body, or multipart content.
- **Response definition:** status code, headers, body, delay, and other response attributes.
- **Scenario:** state machine used to simulate a sequence of responses in order.
- **Request journal:** history of received requests used for debugging and verification.
- **Admin API:** management interface to add/remove mappings, reset state, and query the request journal.

The Admin API is also a control surface. In CI or shared environments, allow access only from the required runner/test process; do not expose the admin port to public networks.

## 5. Adding WireMock to a Java project

With WireMock 3, the commonly used dependency is `org.wiremock:wiremock`. Choose a specific 3.x version approved by the project and manage it in a BOM or version catalog. Java API packages may still use the `com.github.tomakehurst.wiremock` namespace.

### 5.1. Maven

```xml
<dependency>
    <groupId>org.wiremock</groupId>
    <artifactId>wiremock</artifactId>
    <version>3.x.y</version>
    <scope>test</scope>
</dependency>
```

`3.x.y` is a placeholder; replace it with a concrete version. The dependency is only needed in test scope so the mock server is not bundled into the application's runtime package.

### 5.2. Gradle Kotlin DSL

```kotlin
dependencies {
    testImplementation("org.wiremock:wiremock:3.x.y")
}
```

If the project manages versions via a version catalog or dependency platform, declare the version in the central location instead of repeating it in each module.

### 5.3. Starting the server with a dynamic port

In tests, ask the operating system to allocate a free port instead of hardcoding `8080` or `9090`. This reduces collisions when multiple tests or workers run in parallel.

```java
import com.github.tomakehurst.wiremock.WireMockServer;

import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;

WireMockServer wireMock = new WireMockServer(options().dynamicPort());
wireMock.start();

String baseUrl = wireMock.baseUrl();
```

The application under test must receive this `baseUrl` via test configuration, dependency injection, or constructor. Do not hardcode WireMock endpoints in production code.

## 6. Defining stubs by request

A good mapping matches only the requests the test intends to verify. If the matcher is too broad, an incorrect request still receives a success response and masks a defect.

Short snippets in this section assume static imports of the relevant matchers and response builders from `com.github.tomakehurst.wiremock.client.WireMock`.

### 6.1. Matching HTTP method and URL

Example of an order status lookup API:

```java
wireMock.stubFor(
    get(urlEqualTo("/v1/orders/order-1842"))
        .willReturn(
            aResponse()
                .withStatus(200)
                .withHeader("Content-Type", "application/json")
                .withBody("""
                    {"orderId":"order-1842","status":"PENDING"}
                    """)
        )
);
```

The body uses a Java text block, which requires Java 15 or newer. If the project uses an older Java version, replace it with a standard JSON string. `urlEqualTo` matches the exact URL, including the query string if present.

When query parameters may appear in any order, use `urlPathEqualTo` and individual matchers for each query parameter:

```java
wireMock.stubFor(
    get(urlPathEqualTo("/v1/orders"))
        .withQueryParam("status", equalTo("PENDING"))
        .withQueryParam("page", equalTo("1"))
        .willReturn(okJson("""
            {"items":[],"page":1}
            """))
);
```

### 6.2. Matching headers and content type

```java
wireMock.stubFor(
    post(urlPathEqualTo("/v1/payments"))
        .withHeader("Content-Type", containing("application/json"))
        .withHeader("Idempotency-Key", matching("run-[a-z0-9-]+"))
        .willReturn(
            aResponse()
                .withStatus(201)
                .withHeader("Content-Type", "application/json")
                .withBody("{\"paymentId\":\"pay-1842\",\"status\":\"ACCEPTED\"}")
        )
);
```

Header matchers should check the conditions meaningful to the contract. Do not require matching every header, as clients may add technical headers like `User-Agent` or trace metadata.

### 6.3. Matching JSON bodies

Exact JSON matching can be used when field order or full body structure is part of the contract:

```java
wireMock.stubFor(
    post(urlPathEqualTo("/v1/payments"))
        .withRequestBody(equalToJson("""
            {
              "orderId": "order-1842",
              "amount": 125000,
              "currency": "VND"
            }
            """))
        .willReturn(okJson("""
            {"paymentId":"pay-1842","status":"ACCEPTED"}
            """))
);
```

If only a few key fields matter, use JSONPath matchers so tests depend less on unrelated fields:

```java
wireMock.stubFor(
    post(urlPathEqualTo("/v1/payments"))
        .withRequestBody(matchingJsonPath("$.currency", equalTo("VND")))
        .withRequestBody(matchingJsonPath("$.amount", equalTo("125000")))
        .willReturn(okJson("{\"status\":\"ACCEPTED\"}"))
);
```

Choose between exact JSON and JSONPath based on the test objective. Exact matching is useful when verifying serialization contracts; JSONPath is useful when field order or extra fields are out of scope. Do not make matchers so loose that invalid requests still match.

### 6.4. Matching multiple criteria simultaneously

A partner API mapping can combine method, path, query, headers, and body:

```java
wireMock.stubFor(
    post(urlPathEqualTo("/v2/refunds"))
        .withQueryParam("source", equalTo("checkout"))
        .withHeader("X-Partner-Version", equalTo("2026-01"))
        .withHeader("Content-Type", containing("application/json"))
        .withRequestBody(matchingJsonPath("$.orderId", equalTo("order-1842")))
        .willReturn(
            aResponse()
                .withStatus(202)
                .withHeader("Content-Type", "application/json")
                .withBody("{\"refundId\":\"refund-1842\",\"status\":\"PENDING\"}")
        )
);
```

When multiple stubs match the same request, mapping priority and specificity can affect the outcome. Make matchers clear enough, use explicit priority when genuinely necessary, and avoid overlapping mappings where a reader cannot tell which mapping will be selected.

## 7. Simulating different response types

Applications must be tested with both success and failure responses. WireMock lets you control status, headers, body, and response timing.

### 7.1. Success and empty data

```java
wireMock.stubFor(
    get(urlPathEqualTo("/v1/inventory/SKU-01"))
        .willReturn(okJson("""
            {"sku":"SKU-01","available":true,"quantity":8}
            """))
);

wireMock.stubFor(
    get(urlPathEqualTo("/v1/inventory/SKU-EMPTY"))
        .willReturn(okJson("""
            {"sku":"SKU-EMPTY","available":false,"quantity":0}
            """))
);
```

These two responses test in-stock and out-of-stock branches without altering inventory in the real service.

### 7.2. Business errors and server errors

```java
wireMock.stubFor(
    post(urlPathEqualTo("/v1/payments"))
        .withRequestBody(matchingJsonPath("$.orderId", equalTo("order-declined")))
        .willReturn(aResponse()
            .withStatus(422)
            .withHeader("Content-Type", "application/json")
            .withBody("{\"code\":\"PAYMENT_DECLINED\"}"))
);

wireMock.stubFor(
    post(urlPathEqualTo("/v1/payments"))
        .withRequestBody(matchingJsonPath("$.orderId", equalTo("order-retry")))
        .willReturn(aResponse()
            .withStatus(503)
            .withHeader("Retry-After", "2")
            .withBody("{\"code\":\"SERVICE_UNAVAILABLE\"}"))
);
```

`422` can represent a business error per the API contract; `503` simulates a temporarily unavailable service. Status codes and error bodies must follow the actual contract rather than picking arbitrary error codes solely for test convenience.

### 7.3. Timeouts and slow responses

```java
wireMock.stubFor(
    get(urlPathEqualTo("/v1/rates"))
        .willReturn(aResponse()
            .withFixedDelay(2500)
            .withStatus(200)
            .withBody("{\"rate\":25000}"))
);
```

If the HTTP client's timeout is shorter than the delay above, the test can verify the timeout branch. Set explicit timeouts in the client and bound test execution time so the suite does not hang. A slow response is not identical to a real network failure; to test DNS, TCP resets, TLS handshakes, or packet loss, use dedicated network simulation tools.

### 7.4. Malformed responses or missing fields

You can return JSON missing required fields, wrong data types, empty bodies, or mismatched content types to verify validation and error handling. Only craft abnormal responses relevant to client resilience.

Example:

```java
wireMock.stubFor(
    get(urlPathEqualTo("/v1/rates"))
        .willReturn(aResponse()
            .withStatus(200)
            .withHeader("Content-Type", "application/json")
            .withBody("{\"rate\":\"not-a-number\"}"))
);
```

### 7.5. Simulating multiple retries

To test retries, do not write tests that merely sleep for a period hoping a second request appears. Use scenarios or a mock server capable of controlling sequenced responses.

```java
import com.github.tomakehurst.wiremock.stubbing.Scenario;

wireMock.stubFor(
    get(urlPathEqualTo("/v1/health"))
        .inScenario("service-recovers")
        .whenScenarioStateIs(Scenario.STARTED)
        .willReturn(aResponse().withStatus(503))
        .willSetStateTo("available")
);

wireMock.stubFor(
    get(urlPathEqualTo("/v1/health"))
        .inScenario("service-recovers")
        .whenScenarioStateIs("available")
        .willReturn(aResponse().withStatus(200))
);
```

Scenarios model state transitioning from failure to success. When tests rerun, reset scenarios or use a dedicated server so state from an earlier test does not persist.

## 8. Verifying requests sent by the application

Checking only the returned response is insufficient to know whether the application called the dependency properly. A stub with an overly broad matcher can return a success response even when the request lacked a header or sent wrong data.

### 8.1. Checking call count

```java
wireMock.verify(
    1,
    postRequestedFor(urlPathEqualTo("/v1/payments"))
        .withHeader("Idempotency-Key", equalTo("run-1842-payment-01"))
);
```

This example verifies exactly one request was sent with the expected idempotency key. For retry tests, the call count must match the designed retry policy.

### 8.2. Checking body and query parameters

```java
wireMock.verify(
    postRequestedFor(urlPathEqualTo("/v1/payments"))
        .withQueryParam("source", equalTo("checkout"))
        .withRequestBody(matchingJsonPath("$.currency", equalTo("VND")))
);
```

Do not assert on incidental details like header order, multipart boundaries, or `User-Agent` unless they are part of the contract. Assertions should focus on conditions meaningful to application behavior.

### 8.3. Inspecting unmatched requests

When a test fails because WireMock returned `404`, inspect the request journal and unmatched requests to see where the actual request differed from the mapping. Compare method, URL, query, headers, and body. Do not loosen matchers just to make the test pass before determining what the contractually correct request is.

The request journal may store bodies and headers containing sensitive data. Use only synthetic data, restrict log read permissions, and avoid printing `Authorization`/`Cookie` headers into reports.

## 9. Complete JUnit 5 example

The example below starts a WireMock server on a dynamic port for each test, sends a request using the Java HTTP Client, and verifies both the response and the received request.

```java
import static com.github.tomakehurst.wiremock.client.WireMock.aResponse;
import static com.github.tomakehurst.wiremock.client.WireMock.containing;
import static com.github.tomakehurst.wiremock.client.WireMock.equalTo;
import static com.github.tomakehurst.wiremock.client.WireMock.matchingJsonPath;
import static com.github.tomakehurst.wiremock.client.WireMock.post;
import static com.github.tomakehurst.wiremock.client.WireMock.postRequestedFor;
import static com.github.tomakehurst.wiremock.client.WireMock.urlPathEqualTo;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import com.github.tomakehurst.wiremock.WireMockServer;

import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;

class PaymentGatewayClientTest {
    private WireMockServer wireMock;
    private HttpClient httpClient;

    @BeforeEach
    void startServer() {
        wireMock = new WireMockServer(options().dynamicPort());
        wireMock.start();
        httpClient = HttpClient.newHttpClient();
    }

    @AfterEach
    void stopServer() {
        if (wireMock != null && wireMock.isRunning()) {
            wireMock.stop();
        }
    }

    @Test
    void sendsPaymentAndReadsAcceptedResponse() throws Exception {
        wireMock.stubFor(
            post(urlPathEqualTo("/v1/payments"))
                .withHeader("Content-Type", containing("application/json"))
                .withRequestBody(matchingJsonPath("$.amount", equalTo("125000")))
                .willReturn(aResponse()
                    .withStatus(201)
                    .withHeader("Content-Type", "application/json")
                    .withBody("{\"paymentId\":\"pay-1842\",\"status\":\"ACCEPTED\"}"))
        );

        HttpRequest request = HttpRequest.newBuilder(
                URI.create(wireMock.baseUrl() + "/v1/payments"))
            .header("Content-Type", "application/json")
            .header("Idempotency-Key", "run-1842-payment-01")
            .POST(HttpRequest.BodyPublishers.ofString(
                "{\"orderId\":\"order-1842\",\"amount\":125000}"))
            .build();

        HttpResponse<String> response = httpClient.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );

        assertEquals(201, response.statusCode());
        assertTrue(response.body().contains("pay-1842"));

        wireMock.verify(
            1,
            postRequestedFor(urlPathEqualTo("/v1/payments"))
                .withHeader("Idempotency-Key", equalTo("run-1842-payment-01"))
        );
    }
}
```

String assertions can be replaced with a JSON parser and field-level assertions for more structured response validation. This test illustrates a manual lifecycle; projects can use a JUnit 5 extension if they manage the extension dependency and lifecycle according to their own standards.

Each test has its own server, so request journals and mappings cannot mix between tests. For large suites, a class-level server can be used if mappings are immutable, provided journal resets, scenarios, and concurrency are controlled. Do not share a mutable server across parallel tests without an isolation mechanism.

## 10. Managing mappings via files

For many endpoints or complex responses, storing stub mappings as files aids review and reuse. WireMock typically looks for mappings in `mappings` and body files in `__files` when using file-based configuration.

Example structure:

```text
src/test/resources/wiremock/
  mappings/
    payment-accepted.json
    payment-declined.json
    inventory-available.json
  __files/
    payment-accepted.json
    payment-declined.json
    inventory-available.json
```

Illustrative `payment-accepted.json` mapping:

```json
{
  "request": {
    "method": "POST",
    "urlPath": "/v1/payments",
    "headers": {
      "Content-Type": {
        "contains": "application/json"
      }
    },
    "bodyPatterns": [
      {
        "matchesJsonPath": "$.orderId"
      }
    ]
  },
  "response": {
    "status": 201,
    "headers": {
      "Content-Type": "application/json"
    },
    "jsonBody": {
      "paymentId": "pay-example",
      "status": "ACCEPTED"
    }
  }
}
```

Mapping files should be reviewed like code: matchers are sufficiently strict, responses follow the schema, no credentials or production data are included, and filenames describe the scenario. Avoid a catch-all mapping returning `200` for every path because it can let tests pass even when the application calls the wrong endpoint.

## 11. Managing state and resetting between tests

WireMock can retain mappings, scenario state, and the request journal for the duration the server runs. If a server is reused, data from a prior test can affect a later test.

### 11.1. Choosing server lifecycle

Common options:

- **Per-test-method server:** high isolation; more frequent starts/stops.
- **Per-test-class server:** reduces startup cost; requires resetting the request journal and scenarios between methods.
- **Per-worker server:** suitable when a worker runs multiple tests sequentially and has a clear namespace/reset mechanism.
- **Suite-wide shared server:** suitable only when mappings are immutable and each test has an isolated request scope; hard to control under parallel execution.

Prefer per-test servers when tests mutate mappings or scenarios. If optimizing runtime with a shared server, measure the gain and verify there is no cross-test state leakage.

### 11.2. Resetting mappings and the request journal

WireMock supports resetting mappings and the request journal. Distinguish between:

- Removing/resetting mappings to clear stubs from an earlier test.
- Clearing the request journal so verification only sees requests within the current test's scope.
- Resetting scenario state so response sequences restart from their initial state.

A full reset operation can wipe both default mappings and preloaded mappings. Use the exact API for your version and only reset the server owned by the test. Do not call a global reset on a server shared with other tests.

### 11.3. Cleanup on test failure

Register stopping the server in `@AfterEach`, a JUnit extension, or a resource manager right after the server starts. If setup creates additional containers/networks/volumes, register cleanup for each resource right after allocation succeeds. Teardown must run even when assertions fail; run-level cleanup or TTL provides a safety net if the process is killed.

## 12. Running WireMock safely in CI/CD

CI should start the mock server as a dependency of the test job, pass the actual endpoint to the application, and tear down the server once tests finish.

### 12.1. Dynamic port allocation and avoiding conflicts

Do not use the same hardcoded port across all workers. Use dynamic ports or the container runtime's port allocation mechanism. Pass the base URL to tests via run configuration; never put mock endpoints into production config files.

### 12.2. Isolating mappings and request journals

Each worker needs its own server or mapping namespace. Even if sharing immutable mapping files, separate request journals and scenario states are still required. Never let one worker reset the server while another worker is sending requests.

### 12.3. Preventing accidental calls to real services

When tests are intended to call WireMock, configure the mock endpoint via dependency injection or a test profile and verify the effective URL before execution. For high-risk tests, restrict runner egress so requests cannot reach production hosts or unintended external partners.

Do not fall back from mock to live endpoints when WireMock is unavailable. If the mock server fails to start, the test must fail setup or report blocked explicitly.

### 12.4. Collecting logs and request journals

When a test fails, save server logs and unmatched request details for investigation. Before uploading, redact authorization headers, cookies, tokens, and personal data. Tag logs with run ID, worker ID, and test case ID; set retention per policy.

### 12.5. Checking readiness

Do not start tests immediately after issuing the server start command if startup is asynchronous. Wait for the server to report ready or poll a health/admin endpoint with a bounded timeout. If it does not become ready, abort the test and report a startup failure; do not use a long fixed sleep to mask startup issues.

## 13. Keeping stubs close to the real service contract

A mock can let tests pass while real integration fails if mappings no longer reflect the actual API. This is one of the largest risks of dependency simulation.

### 13.1. Using API contracts as the source of truth

Stubs should be grounded in OpenAPI, schemas, API documentation, or agreed consumer/provider contracts. Check:

- HTTP methods and paths.
- Required query parameters and headers.
- Data types, required fields, and enums in requests/responses.
- Status codes and error schemas.
- Idempotency, retry, and rate-limit rules.
- Timeouts, pagination, and asynchronous behavior if applicable.

Do not invent simplified response bodies that omit fields the real application must handle.

### 13.2. Combining with consumer-driven contract testing

Consumer contracts capture how the application expects to use the provider. Provider verification confirms the real service satisfies that contract. WireMock can support consumer tests with stubs, yet passing stubs alone does not prove the real provider honors the contract.

For critical dependencies, maintain a contract verification pipeline or periodic sandbox integration tests. When a provider changes schemas or status codes, update stubs and tests alongside the reviewed contract change.

### 13.3. Avoiding over-mocking

Do not simulate the very layer being tested. If the goal is to verify HTTP client serialization, a mock server fits. If the goal is to verify routing, TLS, authentication, or real provider behavior, test at the appropriate integration layer.

Mocking every dependency can reduce tests to validating only the test author's own assumptions. Choose clear simulation boundaries: verify application logic with controlled responses, then add selected tests with real systems or sandboxes to verify connectivity and compatibility.

## 14. Simulating authentication, TLS, and sensitive data

If tests must verify `Authorization` headers, cookies, or tokens, use synthetic credentials and verify only that the client sends the expected header type or test-generated token. Never use production tokens in mappings or request journals.

If TLS is part of the requirement, configure WireMock HTTPS with managed test certificates. Clients need the corresponding truststore; never disable certificate validation in production code just to make tests pass. For mTLS, simulate both client certificates and server trust according to the test objective; if the mock tool cannot reproduce it faithfully, use a dedicated test environment.

Do not place secrets into JSON mappings, `__files`, command lines, or logs. For URLs with query tokens, log only redacted endpoints. The WireMock Admin API must remain within the test network perimeter and never be broadly exposed.

## 15. Troubleshooting HTTP simulation issues

| Symptom | Possible causes | How to check |
|---|---|---|
| WireMock returns `404` | No matching mapping, or URL/method differs from expectations. | Inspect unmatched requests, query params, headers, and body. |
| Test receives another stub's response | Overlapping mappings or unclear priority. | Check matcher specificity and mapping order/priority. |
| Test passes standalone but fails in suite | Shared server, scenario, or request journal. | Check server lifecycle and resets between tests. |
| CI reports port already in use | Fixed port or previous server not stopped. | Use dynamic ports, check cleanup and runner ownership. |
| Client times out despite stub returning response | Delay exceeds timeout, wrong endpoint, or server not ready. | Compare client timeout, stub delay, base URL, and health status. |
| Requests hit the real service | Test profile did not override endpoint or fallback is enabled. | Log effective base URL and restrict egress. |
| Retry test is flaky | Scenario state not reset or assertions rely on sleep. | Reset scenarios, use condition-based waits, and verify request counts. |
| Stub passes but sandbox fails | Mapping drifted from contract or provider changed. | Compare schemas/contracts and run provider verification. |
| Mock logs contain sensitive data | Request journal logs raw headers/bodies. | Use synthetic data, redact, and restrict artifact access. |

During investigation, preserve the actual request and mapping in use for reproduction. Do not tweak matchers immediately to force a test green before determining whether the request or the stub is wrong.

## 16. Review checklist for tests using HTTP mocks

### Mock design

- [ ] The simulation boundary and replaced service are clearly identified.
- [ ] Mappings are based on confirmed API contracts or requirements.
- [ ] Matchers check all necessary method, path, query, header, and body conditions.
- [ ] Responses have status, headers, and bodies matching the test scenario.
- [ ] Success, business error, and relevant infrastructure error cases are included.
- [ ] Timeouts/retries are simulated only when tests verify that behavior.
- [ ] Overlapping mappings and priorities are controlled.

### Isolation and lifecycle

- [ ] The server uses dynamic ports or safe port allocation.
- [ ] Mappings, scenarios, and request journals do not leak across tests/workers.
- [ ] The server is cleaned up when assertions or setup fail.
- [ ] Resets affect only the server owned by the current test run.
- [ ] CI waits for readiness and never falls back to live endpoints.
- [ ] The Admin API is not exposed outside the test network.

### Verification and security

- [ ] Tests verify critical requests were sent the expected number of times.
- [ ] Unmatched requests are investigated rather than loosening matchers arbitrarily.
- [ ] Request journals and logs strip credentials and sensitive data.
- [ ] No secrets or production data exist in mappings or fixtures.
- [ ] Appropriate contract or sandbox tests exist to detect stub drift.
- [ ] Results and logs are tagged with run ID, worker ID, and test case ID.

## 17. Maintaining mock servers in CI/CD

When a provider API changes, update stubs, schemas, and tests together in a reviewed change. Periodically compare response mappings against the latest API documentation or contracts. Remove unused mappings and track stubs not called by any test, as they may have become obsolete.

Monitor unmatched request rates, retry counts, mock server startup times, and cleanup errors. If unmatched requests spike after a change, determine whether it is an intentional client change, a defect, or an outdated stub. If the suite becomes flaky, inspect shared servers, scenario state, ports, and request journals before increasing retries.

HTTP simulation is effective when it makes dependency behavior controllable and results repeatable while staying aligned with the real contract. WireMock or equivalent tools provide a clear boundary to test requests, responses, and errors; proper management of mappings, lifecycle, isolation, and contracts enables teams to catch defects early without relying on the unpredictable state of external services.
