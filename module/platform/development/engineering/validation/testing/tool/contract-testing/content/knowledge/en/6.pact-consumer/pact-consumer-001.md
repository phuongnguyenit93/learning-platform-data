# Consumer Testing Flow and Pact File Generation

## 1. Objective and Context

In a Java/Spring system, **checkout-service** needs to ask **inventory-service** whether a product is in stock before creating an order. If every checkout test had to call a real inventory environment, tests would easily be affected by the network, shared data, deployed versions, and system state. However, if checkout only calls an arbitrary hand-written mock, that mock could also differ from the API that inventory-service actually provides.

**Pact consumer testing** enables the consumer to describe the exact HTTP interactions it uses, run the real HTTP client against a **Pact mock server**, and then generate a **pact file**. The provider will use that same pact file to verify whether the real API satisfies the committed needs. A pact file is a **contract artifact**, not a recording of all traffic, and the mere existence of the file does not prove that the provider has been verified.

This lesson belongs to the **Pact consumer** chapter in the **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING** module. The module covers contract testing using Pact JVM, Pact Broker, and Spring Cloud Contract on Java/Spring, including provider verification, version management, stubs, data isolation, and CI/CD. This lesson focuses on the **consumer contract generation process** and how the artifact is handed over to the provider verification stage.

After this lesson, you will be able to:

- Explain each step from declaring an interaction, running the mock server, and asserting consumer behavior to writing the pact file.
- Distinguish between a Pact consumer test, Pact mock server, pact artifact, Pact Broker, and provider verification.
- Write a Pact JVM/JUnit 5 consumer test using a real Java/Spring HTTP client.
- Distinguish between example values and matching rules in the generated file.
- Investigate cases where a test fails, a file is not generated, or a stale artifact is accidentally published.
- Understand the role of versions/branches in CI/CD when delivering pacts to the provider.

## 2. Starting from the Behavior the Consumer Actually Uses

Checkout-service calls:

~~~http
GET /api/stocks/SKU-123 HTTP/1.1
Accept: application/json
~~~

When the SKU exists, inventory-service is expected to return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-123",
  "available": 7,
  "backorder": false,
  "updatedAt": "2026-12-10T09:00:00Z"
}
~~~

Checkout needs to know that the response corresponds to the requested SKU, needs `available` as an integer to decide if there is sufficient stock, `backorder` as a boolean, and `updatedAt` to be parseable. These are the **actual dependencies** of the consumer.

| Component | Commitment for this scenario | Meaning |
| --- | --- | --- |
| Request method/path | GET /api/stocks/SKU-123 | The client calls the right endpoint. |
| Request Accept | application/json | The client requests JSON if the API specifies so. |
| Provider state | “SKU-123 has inventory data” | Specifies the condition the provider must prepare when verifying. |
| Response status | 200 | The client enters the branch for reading stock successfully. |
| Content-Type | application/json | The client decodes the body as JSON. |
| sku | Equals SKU-123 | Matches the product queried in this interaction. |
| available | Integer type | Stock quantity changes over time. |
| backorder | Boolean type | The consumer branches on true/false. |
| updatedAt | String matching the agreed timestamp format | The consumer must be able to parse the timestamp. |

If the provider changes `available` to the string `"7"`, the consumer may fail deserialization. If the provider changes the integer value `7` to `9`, the consumer usually still works; we should not hardcode every stock quantity to `7`. If the provider adds a field that checkout does not use and the Jackson client can ignore it, the new field may not need to be in checkout's contract.

**Consumer-driven contracts** do not mean the consumer arbitrarily dictates every requirement at will. It is a way to express the integration needs agreed upon by both sides, and then verify compatibility through automated testing.

## 3. The Complete Consumer Pact Test Flow

~~~mermaid
flowchart TD
    A["Choose consumer behavior to protect"] --> B["Define interaction in @Pact method"]
    B --> C["Pact JUnit 5 starts mock server"]
    C --> D["Point real HTTP client to mock server"]
    D --> E["Send request and assert response processed by client"]
    E --> F{"Interaction called properly and test passed?"}
    F -->|No| G["Fix request, matcher, DTO, or test"]
    F -->|Yes| H["Pact JVM writes/merges contract file"]
    H --> I["CI stores and publishes artifact with consumer version"]
    I --> J["Provider verification runs pact against real provider"]
    J --> K["Publish result to Broker and evaluate can-i-deploy"]
~~~

In this flow, there are two types of verification:

1. **Consumer test** proves that checkout-service can send the request and understand the mocked response for the defined interaction.
2. **Provider verification** proves that the real inventory-service returns a response matching the conditions in the pact under the corresponding provider state.

The pact file connects the two stages. A green consumer test does not by itself prove that the real provider is compatible. Publishing the pact, fetching the pact on the provider side, recording verification results, and checking `can-i-deploy` are all **separate** steps in the CI/CD pipeline.

## 4. Five Components to Understand Before Writing Tests

### 4.1. Consumer, provider, and pacticipant names

Pact uses identifying names for the two services, for example **checkout-service** and **inventory-service**. The names in the consumer test, provider verifier, and Pact Broker must be consistent. An arbitrary name change can cause the Broker to treat them as a different pair of services.

### 4.2. Interaction

A typical HTTP interaction describes **one request along with its expected response** and includes:

- A short, meaningful description, for example “GET returns stock when SKU-123 exists”.
- A provider state specifying the precondition.
- Request: relevant HTTP method, path, query, headers, and body.
- Response: status, headers, body, and matching rules.

A successful GET test does not automatically create a contract for a GET 404 branch or a POST reservation creation branch. The scenarios that the consumer uses must be defined separately.

### 4.3. Provider state

In the Pact DSL, **given("SKU-123 has inventory data")** names the precondition. In the consumer test, the mock server returns the sample response without needing to query the inventory-service DB. When provider verification runs, the provider side needs a handler or fixture for that state, for example creating SKU-123 in the test database.

**Provider state does not automatically initialize real data when the consumer test runs.** It is a contract about the pre-request condition so that provider verification is reproducible.

### 4.4. Matching rules and example data

Pact uses an **example value** so the mock server can emit a concrete response. Matching rules define the conditions the provider must satisfy:

| Pact DSL | Matcher meaning | Role of the example |
| --- | --- | --- |
| stringValue("sku", "SKU-123") | Value must strictly equal SKU-123 in this interaction. | Is the fixed value to match against. |
| integerType("available", 7) | Provider returns an integer. | 7 helps the mock server construct the response. |
| booleanType("backorder", false) | Provider returns a boolean. | false helps test a client branch. |
| stringMatcher("updatedAt", regex, example) | String must match the pattern. | Sample timestamp for the client to parse. |

Do not equate the **sample body** with **values the provider is forced to return every time**. For instance, `7` can be checked with equality in the consumer test assertion because the mock is returning `7`, while provider verification with an integer matcher can still accept `9`.

### 4.5. Pact mock server

In a Pact consumer test, the mock server is managed by Pact, receives HTTP requests from the client, and returns example responses. The Pact extension also checks whether the expected interactions were actually executed properly. If the client calls the wrong method/path/header or does not send a request, the test may fail.

The Pact mock server is **different** from a WireMock stub server. Both simulate HTTP, but Pact consumer testing generates a pact artifact containing interactions and matchers to serve the subsequent provider verification process.

## 5. Preparing the Java/Spring Environment

The example uses Java 17+, JUnit 5, Pact JVM consumer JUnit 5, and Spring Framework 6.1+ with **RestClient**. Choose library versions compatible with your project; annotation details and output files may vary between Pact JVM versions.

A Gradle Kotlin DSL dependency declaration may look like:

~~~kotlin
dependencies {
    // Use a Pact JVM version compatible with the project's dependency set.
    testImplementation("au.com.dius.pact.consumer:junit5:<pact-version>")
}
~~~

This is a configuration example to help learners understand the library coordinates, not a guide to running a build in this lesson. Besides Pact, the project needs JUnit Jupiter and the Spring/Jackson libraries appropriate for the application's HTTP client.

**Critical condition of a consumer test:** the client's base URL must be replaceable in the test. If the HTTP client hardcodes the production URL, it is very easy to accidentally call the real service or be unable to route the test through the Pact mock server.

## 6. Writing the Real HTTP Client Used by checkout-service

DTO for receiving the result:

~~~java
import java.time.OffsetDateTime;

public record StockResponse(
    String sku,
    int available,
    boolean backorder,
    OffsetDateTime updatedAt
) {}
~~~

HTTP client using Spring RestClient:

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class InventoryClient {
    private final RestClient http;

    public InventoryClient(String baseUrl) {
        this.http = RestClient.builder()
            .baseUrl(baseUrl)
            .build();
    }

    public StockResponse getStock(String sku) {
        return http.get()
            .uri("/api/stocks/{sku}", sku)
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .body(StockResponse.class);
    }
}
~~~

In production, `baseUrl` is typically provided by Spring configuration, service discovery, or a gateway. In the consumer Pact test, pass the mock server's URL into the constructor. That way, the test still uses **the same request packaging and response handling** as the application, instead of writing a request with a different test library that bypasses `InventoryClient`.

To deserialize `OffsetDateTime`, Jackson in the application must support Java Time (typically via `JavaTimeModule` configured appropriately by Spring Boot). If the test fails on timestamp parsing, that could be a client mapping bug even though the mock server returned a Pact-compliant response.

## 7. Creating an Interaction and JUnit 5 Consumer Test

Complete test-class-level example illustrating the Pact JVM DSL:

~~~java
import au.com.dius.pact.consumer.MockServer;
import au.com.dius.pact.consumer.Pact;
import au.com.dius.pact.consumer.dsl.PactDslJsonBody;
import au.com.dius.pact.consumer.dsl.PactDslWithProvider;
import au.com.dius.pact.consumer.junit5.PactConsumerTestExt;
import au.com.dius.pact.consumer.junit5.PactTestFor;
import au.com.dius.pact.core.model.RequestResponsePact;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "inventory-service")
class InventoryConsumerPactTest {

    @Pact(consumer = "checkout-service", provider = "inventory-service")
    RequestResponsePact stockAvailablePact(PactDslWithProvider builder) {
        return builder
            .given("SKU-123 has inventory data")
            .uponReceiving("GET returns stock when SKU-123 exists")
            .path("/api/stocks/SKU-123")
            .method("GET")
            .headers(Map.of("Accept", "application/json"))
            .willRespondWith()
            .status(200)
            .headers(Map.of("Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                .stringValue("sku", "SKU-123")
                .integerType("available", 7)
                .booleanType("backorder", false)
                .stringMatcher(
                    "updatedAt",
                    "[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z",
                    "2026-12-10T09:00:00Z"))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "stockAvailablePact")
    void checkoutCanReadStock(MockServer mockServer) {
        InventoryClient client = new InventoryClient(mockServer.getUrl());

        StockResponse stock = client.getStock("SKU-123");

        assertNotNull(stock);
        assertEquals("SKU-123", stock.sku());
        assertEquals(7, stock.available());
        assertFalse(stock.backorder());
        assertNotNull(stock.updatedAt());
    }
}
~~~

**The imports and annotations are illustrated following common Pact JVM JUnit 5 usage; your project version may require adjusting the corresponding imports or APIs.** The example assumes the `InventoryClient` and `StockResponse` classes have already been declared as shown earlier.

### Reading in execution order

1. **@ExtendWith(PactConsumerTestExt.class):** registers the extension so Pact prepares the mock server and verifies the interaction during the test lifecycle.
2. **@Pact:** method that builds an interaction, declaring the consumer and provider names along with the request/response checkout-service expects to use.
3. **given(...):** describes the provider state needed when verifying later.
4. **uponReceiving(...):** describes the scenario; method/path/headers before `willRespondWith()` belong to the request, and the attributes after it belong to the response.
5. **@PactTestFor(pactMethod = ...):** points to the `@Pact` method that the JUnit test uses.
6. **MockServer:** the extension provides the mock server address, which can use a test port managed by Pact.
7. **Real InventoryClient:** the test passes `mockServer.getUrl()` to the client, calls `getStock`, and executes HTTP.
8. **Assertions:** prove that the consumer receives and decodes the specific response of the interaction.
9. **Pact verifies the interaction:** the request must be executed under the declared conditions; the test outcome is determined by both the call and the assertions.

If the client sends the wrong path or method, the Pact mock server cannot verify the interaction as expected. If the client calls properly but the DTO parses incorrectly, assertions or the HTTP client may fail the test. Both types of failures are meaningful for consumer quality.

### Why does available equal 7 in the assertion?

At the consumer test step, the mock server emits the **example value** `available = 7`, so asserting equality with `7` verifies how the client deserializes the sample response. However, the interaction declares **integerType("available", 7)**. When provider verification runs with `available = 9`, it can still match the integer type matcher. Setting a matcher too tightly is a design error distinct from using stable sample data in a test.

### Timestamp regex has limitations

The timestamp regex above only illustrates the **UTC to the second** format; it does not verify that the calendar date actually exists. If the API supports a timezone offset like `+07:00` or fractional seconds, a matcher suitable for the agreed format is needed. If the consumer relies on stricter timestamp parsing, consider checking with the parser in the consumer test and the formatting rule in the pact.

## 8. What Happens Before and After the Pact File Is Generated?

| Stage | What Pact/JUnit does | Observable result |
| --- | --- | --- |
| Writing test source code | Define interaction with `@Pact` | Does not yet prove the request is sent; no new file yet. |
| Launching JUnit | Extension creates mock server and loads selected interaction | Test receives mock server URL to configure client. |
| Calling InventoryClient | Request goes to mock server, sample response is returned | Client runs HTTP logic and deserialization. |
| Ending test | Pact verifies interaction was executed; JUnit checks assertions | Test passes or fails with a specific cause. |
| Exporting artifact | Pact JVM writes/merges pact file per output config | Contract JSON for the consumer–provider pair. |
| CI publish | Publish job takes artifact from valid test run | Pact appears on Broker with consumer version. |

In many Java projects, the file may reside in **target/pacts**, **build/pacts**, or a path specified by a configuration such as **pact.rootDir**, depending on the build tool and Pact JVM version. Check the **configuration of the running project** to find the right artifact; do not assume there is only one default path for all projects.

The filename is usually tied to the pacticipant pair, for example:

~~~text
checkout-service-inventory-service.json
~~~

That is an **example filename**, typically managed by tooling from the consumer/provider names; it is not necessarily a file to be created manually beforehand. Multiple interactions for the same pair are usually written/merged into the corresponding pact artifact. Merge/overwrite behavior and parallel-run considerations may depend on the Pact JVM version and test configuration.

**Do not use the mere existence of the JSON file as the sole criterion to judge the current test.** The file might be left over from an old build or not belong to the commit under test. Only publish the artifact when the consumer test runs successfully and the output is clearly identified as belonging to the current run.

## 9. What Information Does a Pact File Contain?

A pact file is JSON containing the consumer name, provider name, list of interactions, request/response, matching rules, and format metadata. The example below is **abbreviated to illustrate concepts**, not a guarantee of the exact structure generated by every Pact Specification or Pact JVM version:

~~~json
{
  "consumer": {
    "name": "checkout-service"
  },
  "provider": {
    "name": "inventory-service"
  },
  "interactions": [
    {
      "description": "GET returns stock when SKU-123 exists",
      "providerStates": [
        {"name": "SKU-123 has inventory data"}
      ],
      "request": {
        "method": "GET",
        "path": "/api/stocks/SKU-123",
        "headers": {"Accept": "application/json"}
      },
      "response": {
        "status": 200,
        "headers": {"Content-Type": "application/json"},
        "body": {
          "sku": "SKU-123",
          "available": 7,
          "backorder": false,
          "updatedAt": "2026-12-10T09:00:00Z"
        },
        "matchingRules": {
          "body": {
            "$.available": {
              "matchers": [{"match": "integer"}]
            },
            "$.backorder": {
              "matchers": [{"match": "type"}]
            },
            "$.updatedAt": {
              "matchers": [{
                "match": "regex",
                "regex": "[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z"
              }]
            }
          }
        }
      }
    }
  ],
  "metadata": {
    "pactSpecification": {"version": "3.0.0"}
  }
}
~~~

This example does not include every element/metadata of an actual generated file. In particular, Pact Specification has different versions that may represent matchers and provider states differently. Learn to **read the meaning** of the JSON rather than relying on the specific layout of one example.

| JSON section | Meaning in the contract |
| --- | --- |
| consumer.name / provider.name | The pair of services making and receiving the commitment. |
| interactions | Scenarios where the consumer uses the API. |
| description | Interaction name for reporting results. |
| providerStates | Conditions the provider needs to set up when running verification. |
| request | The HTTP request tested by the consumer. |
| response.status / headers / body | Sample response and structure needed by the consumer. |
| matchingRules | Value/type/format conditions applied during verification. |
| metadata | Pact format and metadata provided by tooling. |

**The body example does not determine all matching conditions.** Some fields use fixed values, while others use type or regex matchers. For fields without explicit matchers, you must understand the default matching behavior of the Pact specification and tool version; do not assume all fields can vary arbitrarily.

Do not hand-edit pact files to create lasting contract changes. Edit the **@Pact** method and consumer test and regenerate the file; this keeps the artifact rooted in tested consumer behavior.

## 10. Multiple Interactions in the Same Consumer–Provider Pair

A single checkout-service can use multiple scenarios:

| Scenario | Provider state | Request | Response |
| --- | --- | --- | --- |
| Read in-stock product | SKU-123 has stock | GET /api/stocks/SKU-123 | 200 + stock JSON. |
| Read non-existent SKU | SKU-MISSING does not exist | GET /api/stocks/SKU-MISSING | 404 + error JSON. |
| Create reservation successfully | SKU-123 has at least 2 units | POST /api/reservations | 201 + ID and Location if committed by API. |
| Cannot reserve stock | SKU-123 lacks stock | POST /api/reservations | 409 or error code agreed by API. |

Each interaction needs a consumer test that actually goes through the client and verifies the corresponding handling behavior. Avoid creating interactions with indistinguishable requests but completely different responses without specifying request or state conditions.

Example of a 404 error interaction:

~~~java
@Pact(consumer = "checkout-service", provider = "inventory-service")
RequestResponsePact stockMissingPact(PactDslWithProvider builder) {
    return builder
        .given("SKU-MISSING does not exist")
        .uponReceiving("GET returns 404 when SKU does not exist")
        .path("/api/stocks/SKU-MISSING")
        .method("GET")
        .headers(Map.of("Accept", "application/json"))
        .willRespondWith()
        .status(404)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("code", "STOCK_NOT_FOUND")
            .stringType("message", "Product not found"))
        .toPact();
}
~~~

The definition above must be accompanied by **another JUnit test** calling `InventoryClient` through the Pact mock server, then asserting how the application handles 404. With `RestClient`, 4xx errors are typically represented as exceptions under default configuration; the test needs to check the exception or designed handling branch. Merely declaring an interaction in code without testing client behavior does not prove the consumer handles the error branch.

## 11. When Tests Fail: Reading the Right Layer Causing the Error

### Client calls wrong method or path

Pact expects `GET /api/stocks/SKU-123`, but the client calls `GET /api/stock/SKU-123` (missing `s`). The mock server does not match the interaction; the test may receive an error response and Pact reports an incorrect request. **Fix the client or realign the contract** if the API actually changed.

### Wrong header or query

Pact expects `Accept: application/json`, but the client omits the header or sends a different media type. If that is part of request matching, the test must catch it. Do not hardcode every header generated by the HTTP library if the provider does not depend on them, as the contract will become overly strict.

### Client does not invoke the interaction

The test only asserts a self-constructed object or mocks the `InventoryClient` method with Mockito, so no HTTP request reaches the Pact mock server. The Pact extension can report that the interaction was not executed. **The real HTTP client must be called** to verify the integration path.

### Mock returns correctly but consumer decodes incorrectly

The JSON body conforms to Pact, but `StockResponse` or Jackson configuration is wrong, missing `OffsetDateTime` support or having mismatched field names. The test may fail on deserialization or assertion. This is a useful consumer error; do not loosen matchers just to let it pass if the contract is correct.

### Pact file not found or file is not the latest version

This may happen because the test was not run, output is configured to another directory, the pacticipant name differs from expected, or the file remains from a previous build. Check **test results**, the **exact output directory**, and **output from the current job**. Never publish a stale artifact under a new consumer version.

### Parallel execution conflicts

Multiple test jobs might write to the same pair's pact file simultaneously. Depending on configuration and version, write/merge operations may collide or drop interactions. Separate outputs per job and merge via a toolchain-supported mechanism, or organize the pact export step in a controlled manner before publishing.

## 12. Role of Provider State and Data Isolation

Consumer tests with the mock server do not need the real inventory-service. However, provider verification must call the **real provider**, typically in an isolated test environment, and must set up the corresponding state:

~~~text
Consumer test:
checkout-service --> Pact mock server --> sample response
                          |
                          v
                  generate pact file

Provider verification:
Pact verifier --> real inventory-service
        |              ^
        |              |
        +---- provider state setup
              (test database fixture)
~~~

When the provider verifier sees the state “SKU-123 has inventory data”, it needs a mechanism to prepare test data so inventory-service can return an appropriate response. A dedicated test database, transaction, fixture, or database container can be used. Avoid depending on shared environment data and avoid letting one interaction dirty the data of another interaction.

**Do not confuse state with an always-fixed response.** State prepares the business precondition, while matching rules determine which responses remain compatible. If `available` is `integerType`, the verifier can accept multiple valid quantities within the same state depending on the business meaning of that state.

## 13. Bringing the Pact File into CI/CD and Pact Broker

After the consumer test generates the artifact, the pipeline continues:

~~~mermaid
sequenceDiagram
    participant C as Checkout CI
    participant B as Pact Broker
    participant P as Inventory CI
    participant S as Inventory service test
    C->>C: Run consumer Pact test
    C->>C: Generate consumer-provider pact file
    C->>B: Publish pact + consumer version and branch
    P->>B: Fetch pacts to verify
    B-->>P: Interactions, matchers, provider states
    P->>S: Set up state and send HTTP request
    S-->>P: Response from real provider
    P->>P: Match against pact
    P->>B: Publish verification + provider version
    C->>B: can-i-deploy for version and environment
    B-->>C: Result from verification matrix
~~~

**Consumer CI** should run tests, verify results, and publish the **new pact** with a version traceable to the checkout-service build/commit. Branch metadata can be attached per the Broker workflow. Publishing only submits the contract to the management hub; it **does not confirm the provider complies**.

**Provider CI** fetches pacts, prepares provider states, verifies against the real inventory-service, and publishes results tagged with the provider version. A result for provider version B does not automatically apply to version C. When a new consumer requires an additional field, provider versions that do not yet satisfy the new matcher may be incompatible.

**Deployment gate** uses **can-i-deploy** to ask the Broker whether the combination of versions scheduled for deployment has sufficient compatibility evidence for the target environment. The result depends on properly updated pact publishing, verification, and deployment/release records. The Broker does not automatically run all tests on behalf of the pipeline.

### Regarding version management

- Do not tag every published pact with the same generic version such as `latest`.
- Tag pacts with a specific consumer commit or build ID.
- Ensure provider verification records the exact provider version tested.
- When the consumer changes required requests/responses, regenerate the pact via the corresponding test.
- Check the versions actually deployed, not just “tests are green on the main branch”.

## 14. How Do Pact Consumer Tests, WireMock, and Spring Cloud Contract Differ?

| Aspect | Pact consumer test | Hand-written WireMock | Spring Cloud Contract |
| --- | --- | --- | --- |
| Description | Interactions from consumer needs using Pact DSL. | HTTP request/response mappings configured by test author. | Contract DSL usually managed by provider or a shared repository. |
| Stub/mock | Pact mock server. | WireMock server. | Stubs generated from SCC, usually served via WireMock/Stub Runner. |
| Artifact | Pact file with interactions and matching rules. | Mapping or stub file if saved; does not auto-create a pact. | Contracts, generated provider tests, and versioned stub artifacts. |
| Provider verification | Pact provider verification calls the real provider. | Not automatically included from mappings alone. | Generated tests call the real provider. |
| Version management | Pact Broker tracks pacticipants, pacts, and verification results. | Custom process or artifact management. | Versioning of contracts/stubs and build/test workflows. |

There is no need to use both Pact mock server and WireMock simultaneously for the same consumer contract test. WireMock is suitable when simulating APIs for other tests, testing timeouts, or injecting faults. Pact is suitable for **creating consumer-defined interactions and reusing them for provider verification**. SCC is a different contract management approach that can generate stubs for client tests.

## 15. Scenario Exercise: Creating a Reservation

Checkout-service calls:

~~~http
POST /api/reservations HTTP/1.1
Content-Type: application/json
Accept: application/json

{"sku":"SKU-123","quantity":2}
~~~

The provider can return:

~~~http
HTTP/1.1 201 Created
Location: /api/reservations/RSV-701
Content-Type: application/json

{
  "reservationId": "RSV-701",
  "sku": "SKU-123",
  "quantity": 2,
  "status": "CONFIRMED"
}
~~~

### Task 1: Design the interaction

Identify the consumer, provider, provider state, method/path, request body, status/headers, and response body. If the API generates a new `reservationId` for each creation, choose a suitable matcher so the ID can vary. If checkout uses `Location`, the contract needs to express that header and check its format/accessibility per real needs.

Hint:

| Component | Description guidance |
| --- | --- |
| Provider state | “SKU-123 has at least 2 units available to create reservation”. |
| Request | POST /api/reservations, body with `sku` and `quantity` of right types/values for the scenario. |
| Status | 201 when the resource is created. |
| Location | Path to the created reservation if used by the consumer. |
| reservationId | Code with agreed format, not necessarily always RSV-701. |
| status | CONFIRMED in this scenario if that is the required business state. |

Two independent regexes for `Location` and `reservationId` **do not automatically prove both values reference the same resource**. If the consumer relies on that consistency, test that relationship at the appropriate layer.

### Task 2: Evaluate the milestones

1. Someone adds a `@Pact` method without a JUnit test calling the client. Is consumer compatibility proven?
2. The consumer test passes and generates a JSON file. Can we conclude the real inventory-service returns 201 properly?
3. The pact is published to the Broker, but the provider has not verified it yet. Should we rely on the new file to deploy immediately?
4. Consumer CI publishes an old file under a new commit version. Where is the risk?
5. Provider verification is green on version B, while production runs version A. Does B's result prove A is compatible?

Guided answers: (1) No, because the HTTP client has not been verified; (2) No, only the consumer has been tested against a mock; (3) Verification evidence and version checks are needed; (4) The artifact does not reflect the code being deployed; (5) No, verification results are tied to the version tested.

## 16. Checklist for a Complete Consumer Pact Test

- [ ] Consumer/provider names match the identities in CI and the Broker.
- [ ] The interaction describes the request that the client actually sends.
- [ ] Provider state properly specifies the condition for the provider to set up fixtures.
- [ ] Response status, headers, body, and matchers accurately reflect consumer needs.
- [ ] The JUnit test calls the real HTTP client pointed at `mockServer.getUrl()`.
- [ ] The consumer test verifies data and error handling behavior if applicable.
- [ ] The interaction is verified by the Pact extension as having been executed.
- [ ] The test ran successfully and the pact file belongs to the current run.
- [ ] The pact file contains no real production data or secrets.
- [ ] The artifact is not manually edited instead of changing the Pact DSL.
- [ ] CI publishes the artifact with the consumer's version/branch.
- [ ] Provider verification runs against the real provider and records results per version.
- [ ] `can-i-deploy` is used in the deployment process if the team uses Pact Broker.

## 17. Key Takeaways

The Pact consumer testing flow is: **identify needed consumer behavior → declare interaction with @Pact → run real Java/Spring client through Pact mock server → assert behavior and verify request → generate pact file → publish artifact → provider verification → check deployability**.

Three core principles:

1. **A pact file is generated from declared and tested interactions**, rather than automatically covering every endpoint or branch of the consumer.
2. **Example values serve the mock server**, while matching rules express the conditions the provider must meet. Do not confuse fixture data with a fixed-value contract.
3. **A green consumer test only verifies the consumer side**. To detect breaking integration changes before deployment, you must verify the real provider, manage contract versions, and use those results in CI/CD.

When both sides follow this flow, checkout-service can evolve more independently while still having concrete evidence of whether a change in inventory-service breaks what the consumer uses.