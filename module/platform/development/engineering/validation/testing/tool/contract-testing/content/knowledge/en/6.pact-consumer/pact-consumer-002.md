# Configuring Pact JVM Consumer with JUnit Jupiter

In a Java/Spring microservice system, consumers often evolve faster or are deployed independently from providers. When Order Service calls Inventory Service, a small mistake such as renaming the `reservationId` field, returning the wrong HTTP status, or changing the error structure can break orders even though each service still passes its own unit tests.

**Pact JVM consumer tests** solve part of that problem: the consumer describes the request it needs to send and the response it actually depends on, then runs its own HTTP client code against a **Pact mock server**. If the client constructs a mismatched request or fails to handle the mocked response, the test fails. A contract file (Pact) is generated so the provider can verify it against the real application in the next step.

With **JUnit Jupiter (JUnit 5)**, Pact JVM provides the `PactConsumerTestExt` extension and the `@PactTestFor` annotation to manage the mock server and test lifecycle. This lesson walks through configuring dependencies, defining interactions, running the client, inspecting the generated Pact, and integrating Pact Broker and CI/CD in a Spring project. Code snippets are examples following the Pact JVM 4.x API line; choose library versions compatible with your project's Java, Spring, and plugins.

## 1. Scope of a Consumer Contract Test

A basic cycle:

```mermaid
sequenceDiagram
    participant J as JUnit Jupiter
    participant P as PactConsumerTestExt
    participant C as Real Order Service HTTP client
    participant M as Pact Mock Server
    participant B as Pact file
    J->>P: Start test method
    P->>M: Create mock server from interaction
    J->>C: Call real client method
    C->>M: HTTP request
    M-->>C: HTTP response from Pact
    C-->>J: Mapped result or error
    P->>P: Verify interaction matched
    P->>B: Write Pact if test passes
```

What a consumer test can prove:

- The consumer's HTTP client sends the exact method, path, headers, and body required by the interaction.
- The client can decode the agreed response and route data into the expected business branch.
- Errors handled by the consumer, such as `409/INSUFFICIENT_STOCK`, are processed as expected if a corresponding interaction exists.
- A Pact artifact describing expectations can be sent to the provider for verification.

What it **does not yet prove**:

- That the real provider currently returns this response.
- Whether the system updates the database, reserves stock, or handles transactions properly.
- That requests not described in the Pact are also compatible.
- Idempotency, ordering, concurrency, or business correctness across multiple calls.

Commitments not observable from a single interaction require provider verification, provider-state fixtures, and additional integration tests.

## 2. Preparing the Java/Spring Project and JUnit Jupiter

Suppose we have:

- **Consumer:** `OrderService`, a Spring Boot application making HTTP calls to another service.
- **Provider:** `InventoryService`, exposing `POST /api/reservations`.
- **Test framework:** JUnit Jupiter, using `@Test` and Jupiter extensions.
- **Protocol:** HTTP request/response with JSON.
- **Goal:** test the client **without starting the real InventoryService**.

Technology choices must be compatible with each other:

| Component | Purpose | Notes |
|---|---|---|
| JDK | Run Spring, JUnit, and Pact JVM | Choose a JDK meeting the pinned Pact JVM and Spring version requirements |
| JUnit Jupiter | Declare tests and extension lifecycle | Use `org.junit.jupiter.api.Test`, do not mix with JUnit 4 |
| Pact JVM consumer JUnit 5 | Mock server, Pact DSL, Pact file generation | Dependency `au.com.dius.pact.consumer:junit5` for Pact JVM 4.x |
| Spring HTTP client | Real consumer code under test | Example uses `RestClient` (Spring Framework 6.1+) |
| Jackson | Serialize requests and deserialize JSON responses | Usually included when using Spring Boot web starter |
| Build tool | Run tests and manage artifacts | Maven Surefire or Gradle with JUnit Platform |
| Pact Broker (optional in later steps) | Share Pacts and provider verification results | Not needed to run consumer tests locally |

To focus on Pact, the examples assume the application already has appropriate Spring Boot, Java, and JSON configuration. `@SpringBootTest` is not needed just to run a consumer Pact test: starting the entire Spring application context increases execution time and may trigger databases, Kafka, or unrelated beans. Only boot the context if the real client code needs Spring wiring that cannot be configured cleanly otherwise.

### 2.1. Gradle Groovy DSL

In a Gradle project already configured with Java/Spring Boot and dependency management, you can add:

```groovy
// build.gradle - relevant test configuration
def pactVersion = providers.gradleProperty("pactVersion").get()

dependencies {
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation "au.com.dius.pact.consumer:junit5:" + pactVersion
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
    systemProperty 'pact.rootDir',
        layout.buildDirectory.dir('pacts').get().asFile.absolutePath
}
```

`pactVersion` must be supplied via project version configuration or a Gradle property and **pinned to a compatibility-tested version**, such as a specific release of the Pact JVM 4.x line. Do not use a floating `"latest"` value in pipelines, as it may cause contracts to be generated with unreviewed behavior or format changes.

If the project already includes `spring-boot-starter-test`, you generally do not need to declare `junit-jupiter` separately. If not using that starter, add the appropriate JUnit Jupiter API/engine via `org.junit.jupiter:junit-jupiter` and configure its version accordingly.

`useJUnitPlatform()` is critical: failing to enable JUnit Platform can prevent Gradle from discovering Jupiter tests. `pact.rootDir` sets the Pact artifact path so CI knows where to collect it instead of relying on the default working directory.

### 2.2. Maven

For a Maven project using the Spring Boot parent/BOM and JUnit Jupiter, add the Pact dependency:

```xml
<dependency>
    <groupId>au.com.dius.pact.consumer</groupId>
    <artifactId>junit5</artifactId>
    <version>4.6.17</version>
    <scope>test</scope>
</dependency>
```

Version `4.6.17` is only an **illustrative milestone**, not a claim that it is the latest release. In practice, pin a version suited to your project's JDK and dependency management workflow. For multi-module projects, manage the Pact version centrally to avoid consumer tests generating artifacts under inconsistent mechanisms.

Ensure Maven Surefire supports JUnit Platform; with Surefire 3.x, the Pact path can be configured as follows:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.2.5</version>
    <configuration>
        <systemPropertyVariables>
            <pact.rootDir>target/pacts</pact.rootDir>
        </systemPropertyVariables>
    </configuration>
</plugin>
```

The Maven/plugin versions in the example should be checked against your team's build standards. If using JUnit Platform via the Spring Boot starter, inspect the dependency tree when tests are not discovered, as another engine or plugin configuration might be interfering.

### 2.3. Distinguishing JUnit 4 and JUnit Jupiter

| JUnit 4 / legacy approach | JUnit Jupiter / approach used in this lesson |
|---|---|
| `org.junit.Test` | `org.junit.jupiter.api.Test` |
| `@RunWith(...)` / `@Rule` | `@ExtendWith(PactConsumerTestExt.class)` |
| JUnit 4 lifecycle annotations | `@BeforeEach`, `@AfterEach`, Jupiter extensions |
| Pact JUnit 4 runner/rule | Pact JUnit 5 extension and `@PactTestFor` |

Do not replace Jupiter annotations with `org.junit.Test` due to accidental IDE auto-imports; doing so may prevent the Pact extension from being invoked. In source files, verify the imports and ensure the executing test engine is Jupiter.

## 3. Defining a Concrete Interaction Before Writing Code

For the Order Service reservation problem, the consumer needs to call:

```http
POST /api/reservations HTTP/1.1
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-501-reserve

{"sku":"SKU-501","quantity":2}
```

The provider is expected to return:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "reservationId": "res-501",
  "status": "RESERVED"
}
```

Elements to include in the contract:

| Interaction part | Expected value | Why the consumer cares |
|---|---|---|
| HTTP method | `POST` | Invokes the create-reservation operation |
| Path | `/api/reservations` | Matches the endpoint exposed by the provider |
| Request `Content-Type` | `application/json` | Provider interprets body as JSON |
| Request `Accept` | `application/json` | Consumer reads JSON response |
| `Idempotency-Key` | Present per API convention; fixed example in test | Prevents duplicate side effects per policy |
| Request body | Exact SKU and quantity in this scenario | Sends the right item and quantity |
| HTTP status | `201` | Success branch |
| Response `status` | `RESERVED` | Business state the consumer relies upon |
| Response `reservationId` | String ID, not necessarily equal to a fixed ID | Consumer needs to read and store the ID for subsequent calls |

There is no need to enforce `Date`, `Server`, `Content-Length`, or trace IDs if the client does not read those values. Freezing runtime headers makes tests brittle against infrastructure changes without any real breaking change.

## 4. Putting HTTP Client Code Behind a Clear Adapter

A contract test is only meaningful when it passes through the **real HTTP client** of the consumer, not a test-authored request string that differs from production.

Example adapter using Spring `RestClient` (Spring Framework 6.1+):

```java
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

record ReserveRequest(String sku, int quantity) {}

record ReservationResponse(String reservationId, String status) {}

final class InventoryClient {

    private final RestClient http;

    InventoryClient(String baseUrl) {
        this.http = RestClient.builder()
            .baseUrl(baseUrl)
            .build();
    }

    ReservationResponse reserve(
            String sku,
            int quantity,
            String idempotencyKey) {

        return http.post()
            .uri("/api/reservations")
            .contentType(MediaType.APPLICATION_JSON)
            .accept(MediaType.APPLICATION_JSON)
            .header("Idempotency-Key", idempotencyKey)
            .body(new ReserveRequest(sku, quantity))
            .retrieve()
            .body(ReservationResponse.class);
    }
}
```

This is a **minimal illustrative adapter**. In a real system, `InventoryClient` might accept a `RestClient.Builder` pre-configured with interceptors, observability, timeouts, HTTP connection pools, and authentication from Spring. Make sure the contract test uses the same serialization, header, and error handling logic as production code.

In the unit test, a constructor accepting `baseUrl` lets you point the client at the Pact mock server without altering the rest of the code paths. Do not hardcode `http://localhost:8080` inside the adapter, because the Pact mock server may run on a different port each test run.

If using `WebClient` or `Feign`, the principle remains the same: inject the mock server's base URL while preserving the real client's serializer and error mapping. The examples below use `RestClient` to minimize dependencies.

## 5. Configuring the JUnit Jupiter Extension and Pact DSL

A complete test class for the success interaction:

```java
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
class InventoryClientPactTest {

    @Pact(
        consumer = "OrderService",
        provider = "InventoryService"
    )
    RequestResponsePact reserveTwoUnits(PactDslWithProvider builder) {
        return builder
            .given("SKU-501 has at least two units available")
            .uponReceiving("a request to reserve two units")
            .path("/api/reservations")
            .method("POST")
            .headers(Map.of(
                "Content-Type", "application/json",
                "Accept", "application/json",
                "Idempotency-Key", "order-501-reserve"
            ))
            .body(new PactDslJsonBody()
                .stringValue("sku", "SKU-501")
                .integerValue("quantity", 2))
            .willRespondWith()
            .status(201)
            .headers(Map.of(
                "Content-Type", "application/json"
            ))
            .body(new PactDslJsonBody()
                .stringType("reservationId", "res-501")
                .stringValue("status", "RESERVED"))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "reserveTwoUnits")
    void reserveProductUsingRealClient(MockServer mockServer) {
        InventoryClient client =
            new InventoryClient(mockServer.getUrl());

        ReservationResponse response =
            client.reserve("SKU-501", 2, "order-501-reserve");

        assertNotNull(response);
        assertEquals("RESERVED", response.status());
        assertNotNull(response.reservationId());
        assertFalse(response.reservationId().isBlank());
    }
}
```

The names in the example serve distinct purposes:

- `@ExtendWith(PactConsumerTestExt.class)`: registers the Pact extension for the Jupiter lifecycle.
- `@Pact(consumer = ..., provider = ...)`: declares the identity of the communicating application pair. These names should remain stable across consumer tests, Pact Broker, and provider verification.
- `RequestResponsePact`: the HTTP request/response contract model in Pact JVM.
- `PactDslWithProvider`: builder describing the request and response of an interaction.
- `given(...)`: name of the **provider state** to be prepared by the provider when running verification; it does **not** make the Pact mock server create real inventory.
- `uponReceiving(...)`: description of the interaction so readers and the provider can identify its purpose.
- `@PactTestFor(pactMethod = "reserveTwoUnits")`: selects the Pact definition method corresponding to the test method.
- `MockServer mockServer`: provided to the test by the extension; `getUrl()` returns the listening URL.
- `toPact()`: terminates the builder and creates a `RequestResponsePact`.

**Key decision point:** the test calls `InventoryClient.reserve(...)`, the exact HTTP client code used by the consumer. If the test builds a request using another HTTP library, it could pass even when the production `InventoryClient` sends the wrong header or deserializes incorrectly.

### 5.1. Why use both Pact matchers and JUnit assertions?

The Pact test checks the **interaction at the HTTP boundary**. In the example:

- The mock server only accepts requests matching the expected method, path, headers, and body.
- The mocked response has `201`, JSON with `status=RESERVED`, and `reservationId` as a string.
- The extension verifies that the interaction was executed according to the contract.

JUnit assertions check **how the consumer code uses the result**: whether it deserializes into `ReservationResponse`, and whether it extracts the right status and ID. You should not merely call the mock server and ignore the returned result, because doing so would miss client data-mapping bugs.

### 5.2. Which values are exact and which are dynamic?

`stringValue("status", "RESERVED")` expresses a **specific value** with business meaning. `stringType("reservationId", "res-501")` provides an example value for the mock response while requiring the provider to return a string-typed field via the matcher, rather than pinning the ID to `res-501`.

This prevents two kinds of mistakes:

- Overly loose matching: using an “any string” matcher for `status` could accept `REJECTED` when the consumer needs `RESERVED`.
- Overly tight matching: forcing the provider to return `reservationId=res-501` on every verification run, even though IDs are dynamically generated by the database.

For fields with special syntax (UUID, ISO timestamp, SKU codes), an appropriate matcher can be used. However, regexes/data types do not prove semantic commitments like “expiration time is after creation time” or “ID is retrievable”; additional tests are required.

## 6. Lifecycle of PactConsumerTestExt in Jupiter

Understanding the lifecycle helps prevent many errors when running in CI:

1. Jupiter selects the test method and instantiates the test class according to JUnit configuration.
2. The Pact extension locates the Pact definition referenced by the test via `@PactTestFor`.
3. The extension starts the Pact mock server on a suitable address and port; the port is typically chosen dynamically.
4. The test receives `MockServer`, creates the client with `mockServer.getUrl()`, and makes the HTTP call.
5. The mock server compares the actual request against the interaction expectation; the response is returned from Pact.
6. After the test, the extension verifies that expected interactions were exercised, writes the Pact artifact upon successful completion, and cleans up resources.

Therefore:

- Do not manually start/stop the mock server in `@BeforeEach` and `@AfterEach` for standard extension usage.
- Do not access the mock server URL before the lifecycle has started it.
- Do not pick a fixed port unless there is a special requirement; dynamic ports reduce collisions across CI jobs.
- Each test method should clearly bind to the Pact definition it uses. With multiple interactions, organize each scenario and its invocation clearly.
- Do not rely on Jupiter test method execution order to establish state between interactions.

The Pact mock server is an HTTP stub **constrained by expectations**, not a fake database and not a real provider. It does not execute `given(...)`; provider state only takes effect during provider verification.

## 7. Pact Artifact Path and Reading the Result

When the consumer test succeeds, Pact JVM writes the contract JSON. The location depends on configuration; the Gradle snippet above specifies `build/pacts`, while the Maven snippet specifies `target/pacts`.

An illustrative filename:

```text
build/
  pacts/
    OrderService-InventoryService.json
```

The exact name may be normalized by the library from the consumer/provider names; use the tool's actual output rather than manually constructing filenames for publishing. A typical Pact artifact contains:

- `consumer.name` and `provider.name`.
- A list of `interactions` with description, provider states, request, and response.
- Matching rules/matchers appropriate for dynamic fields.
- Metadata about the Pact specification and generating library.

Structurally abbreviated example (not a complete artifact with all metadata/matching rules):

```json
{
  "consumer": {"name": "OrderService"},
  "provider": {"name": "InventoryService"},
  "interactions": [
    {
      "description": "a request to reserve two units",
      "providerStates": [
        {"name": "SKU-501 has at least two units available"}
      ],
      "request": {
        "method": "POST",
        "path": "/api/reservations",
        "headers": {"Content-Type": "application/json"}
      },
      "response": {
        "status": 201,
        "headers": {"Content-Type": "application/json"}
      }
    }
  ]
}
```

A Pact file is not a “snapshot of all provider behavior”. It is a list of interactions that the consumer intentionally described and exercised. Before publishing, ensure no tokens, cookies, passwords, personal information, or payloads containing sensitive data are written into headers or bodies.

### Should Pact JSON files be committed to Git?

This depends on the team's workflow:

- If using Pact Broker, teams usually **publish CI-generated artifacts** tagged with the application version so the provider can retrieve them; build-generated files may not need to be committed.
- Some teams track artifacts via the repository or store them in build artifacts if no Broker is used. In that case, the versioning mechanism, reviewers, and source of truth must be clearly defined.
- Avoid committing an outdated Pact JSON and republishing it without running the corresponding client test: it no longer proves the behavior of the current commit.

## 8. Adding a Business Error Scenario for the Consumer

A Pact containing only `201` does not test how the consumer handles insufficient stock. If Order Service relies on `409/INSUFFICIENT_STOCK`, declare another interaction with an appropriate provider state:

```java
@Pact(consumer = "OrderService", provider = "InventoryService")
RequestResponsePact stockIsInsufficient(PactDslWithProvider builder) {
    return builder
        .given("SKU-501 has zero units available")
        .uponReceiving("a reservation request without available stock")
        .path("/api/reservations")
        .method("POST")
        .headers(Map.of(
            "Content-Type", "application/json",
            "Accept", "application/json",
            "Idempotency-Key", "order-501-no-stock"
        ))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-501")
            .integerValue("quantity", 2))
        .willRespondWith()
        .status(409)
        .headers(Map.of(
            "Content-Type", "application/problem+json"
        ))
        .body(new PactDslJsonBody()
            .stringValue("code", "INSUFFICIENT_STOCK")
            .stringValue(
                "type",
                "https://api.example.test/problems/insufficient-stock"))
        .toPact();
}
```

Place this method in the same test class or a separate test class corresponding to the error branch. The consumer test for that interaction must call the **real adapter** and verify the conversion of HTTP `409` and the error code into an internal result/exception that Order Service understands.

For an adapter that does not yet map business errors, the HTTP response can be checked via Spring `RestClient`'s default exception:

```java
@Test
@PactTestFor(pactMethod = "stockIsInsufficient")
void readsErrorCodeFromProvider(MockServer mockServer)
        throws Exception {

    InventoryClient client = new InventoryClient(mockServer.getUrl());

    var error = assertThrows(
        org.springframework.web.client.RestClientResponseException.class,
        () -> client.reserve("SKU-501", 2, "order-501-no-stock")
    );

    assertEquals(409, error.getStatusCode().value());

    var json = new com.fasterxml.jackson.databind.ObjectMapper()
        .readTree(error.getResponseBodyAsString());

    assertEquals("INSUFFICIENT_STOCK",
        json.path("code").asText());
}
```

This is an intermediate step to observe the raw error; in a real application, map error responses inside `InventoryClient` into a stable domain exception or result type. Once that mapping exists, the test should assert that domain result/exception rather than coupling all business layers to `RestClientResponseException`.

**Note on `Accept`:** the interaction describes a request with `Accept: application/json` while the error response uses `application/problem+json` per the example API convention. In a real project, align content negotiation policies: if the consumer/endpoint explicitly requires Problem Details, update the adapter to send the corresponding `Accept` header (e.g., adding `application/problem+json`) and update the Pact interaction in sync. Do not let a mock mask an actual media-type disagreement.

## 9. Provider State: Preconditions Not Executed on the Mock Server

The two states:

- `SKU-501 has at least two units available`;
- `SKU-501 has zero units available`;

are declared in the Pact using `given(...)`. During the consumer test stage, they are **precondition labels**; the mock server can return canned responses without reading a database.

When the provider runs Pact verification, the provider needs to implement state handlers to ensure input data matches the state name. Example in a Spring Boot provider project:

```java
@State("SKU-501 has zero units available")
void sku501HasNoStock() {
    inventoryTestFixture.replaceAvailable("SKU-501", 0);
}
```

`inventoryTestFixture` is a test utility built by the project, not a built-in Pact API. State setup must:

- Be repeatable with the same result.
- Not depend on the order of other tests.
- Use an isolated test database/tenant/schema, never touching production.
- Not create race conditions between jobs running in parallel.
- Properly clean up or reset data after verification.

Consumer tests should not directly connect to the provider's database just to prepare state. Doing so eliminates the isolation benefit between services and couples consumer CI to provider infrastructure.

## 10. Common Pitfalls When Configuring JUnit Jupiter

| Symptom | Common cause | Resolution |
|---|---|---|
| Tests are not discovered | Accidentally imported JUnit 4 `@Test` or JUnit Platform not enabled | Use `org.junit.jupiter.api.Test` and appropriate `useJUnitPlatform()`/Surefire config |
| `MockServer` is not injected | Missing `@ExtendWith(PactConsumerTestExt.class)` or annotation not attached to test method | Check extension, `@PactTestFor`, and imports |
| Pact method not found | `pactMethod` differs from the Java method name annotated with `@Pact` | Match the method name exactly |
| Mock server returns unmatched request error | Wrong method/path/query/header/body | Inspect diff between actual request and expectation; fix client code or Pact per source of truth |
| Client accidentally calls real provider | Hardcoded base URL or test config not overridden | Inject `mockServer.getUrl()` into the real HTTP adapter |
| JSON parsing fails | Body or `Content-Type` incompatible with client's converter | Check Jackson, DTO record, headers, and committed response |
| Pact file not found | Test did not actually run, test failed, or `pact.rootDir` differs from expected path | Check test report, directory config, and output file |
| Flaky tests in CI | Fixed port, shared state, dynamic timestamps/IDs matched strictly | Use dynamic ports, independent tests, and appropriate matchers |
| Provider verification fails to run state | `given(...)` name does not match handler or fixture is wrong | Align state names and provider data setup |
| Tests green but production still breaks | Only consumer mock test ran; provider has not verified | Publish Pact, run provider verification, wire deployment gate |

In particular, never fix a mismatch by changing every field to an “any string” or “any number” matcher. Doing so can drop the very commitments the consumer relies on, such as `status=RESERVED` or `code=INSUFFICIENT_STOCK`.

### 10.1. Headers and serialization that easily cause test drift

Some HTTP clients automatically add headers, normalize URIs, or change JSON encoding. When testing:

- HTTP header names are case-insensitive, but header values have their own rules.
- `Content-Type` may include parameters like `charset`; only match exactly what the API has committed to.
- JSON field order is usually not a commitment; structural DSL body matching is usually preferable to comparing raw JSON strings.
- Do not freeze runtime timestamps, UUIDs, or trace IDs into expectations if the consumer does not need specific values.
- Do not write real Bearer tokens into Pact files; use dummy tokens or safe header matching and test real auth at another layer.

If the mock rejects a request, treat the mismatch error as diagnostic data to determine whether **the client sent the wrong request** or **the contract was written too strictly**. Do not mechanically edit both at the same time just to make the test green.

## 11. Consumer Tests Do Not Need a Spring Boot Context in Every Case

A lean structure:

```text
src/
  main/java/.../InventoryClient.java
  test/java/.../InventoryClientPactTest.java
build/
  pacts/
```

Examples can run as Jupiter unit-style tests with the adapter instantiated using a base URL. This is faster than booting the entire Order Service application.

When consumer code depends on multi-layered Spring beans, you can use a Spring test context, provided you:

1. Override the base URL configuration to the Pact mock server **before** the client is created.
2. Prevent HTTP client beans from automatically calling real services.
3. Disable or mock unrelated dependencies such as databases, Kafka, and schedulers if the test does not need them.
4. Avoid Spring context caching carrying over an old mock server port between test classes.

A sustainable approach is to inject `RestClient.Builder`/base URL via configuration or constructor, so production uses the real URL and Pact tests use the mock URL while still passing through the same adapter.

## 12. Bringing Pact Consumer Tests into CI and Broker

Consumer Pact tests can run locally without a Pact Broker. When multiple teams develop independently, the Broker becomes the hub for exchanging expectations and verification results by version.

Recommended flow:

```mermaid
flowchart TD
    A[Consumer PR / commit] --> B[JUnit Jupiter + Pact mock tests]
    B --> C[Pact JSON artifact]
    C --> D[Publish Pact to Broker with version/branch]
    D --> E[Provider CI fetches Pact and verifies]
    E --> F[Publish provider verification result]
    F --> G[CI checks can-i-deploy for target environment]
    G --> H[Deploy if sufficient compatibility evidence]
```

An illustrative command when the Pact Broker CLI is installed and credentials are supplied from a secret store (this is a documentation example, not a command executed in this lesson):

```bash
pact-broker publish build/pacts \
  --consumer-app-version "<consumer-commit-sha>" \
  --branch "<consumer-branch>" \
  --broker-base-url "<broker-url>" \
  --broker-token "<secret-token>"
```

For Maven, replace `build/pacts` with the actual artifact directory, such as `target/pacts`. In real pipelines, the token should come from CI environment variables/secrets; do not commit it to source code or print the raw value in logs.

The **consumer version** should be traceable to an immutable commit or build. The **branch** helps the Broker know which branch published the contract; when using deployment environments, the pipeline must record deployed versions so `can-i-deploy` evaluates the relevant versions accurately. The provider must also publish verification results with its corresponding **provider version**.

A published Pact **does not mean** the provider complies. Only after provider verification runs and publishes its results does the Broker hold evidence for that version pair. CI should use compatibility results as a release gate per project policy, not look solely at consumer test status.

### 12.1. Do not replace provider verification with stub tests

Consumer tests verify the client against the Pact mock server. Provider verification calls the real provider application according to the interactions in the Pact, using provider states. Spring Cloud Contract, in a different workflow, can generate provider tests and stubs for the consumer to use. You should not use a passing stub run to claim a new provider is compatible without test results against the real provider.

### 12.2. What happens when a contract changes?

Suppose InventoryService changes its response from:

```json
{"reservationId":"res-501","status":"RESERVED"}
```

to:

```json
{"id":"res-501","status":"RESERVED"}
```

If the consumer still reads `reservationId`, this is a potentially breaking integration change. Pact stores the expectation for the old field, and provider verification against the new version should detect the mismatch. The provider team needs to retain the old field during a transition period or coordinate upgrading the consumer and verifying the new version pair before deploying.

Conversely, if the provider adds a response field that the consumer does not use, Pact interactions should not fail by default: matching rules and consumer strictness should reflect what the consumer actually depends on.

## 13. Known Limitations When Building Consumer Contracts

**A Pact is not a replica of the entire OpenAPI spec.** Pact describes interactions important to a consumer, often only a small subset of the provider's endpoints. OpenAPI/JSON Schema still plays a role in publishing interfaces and performing broad schema checks.

**One HTTP interaction does not prove side effects.** A `201` response with `status=RESERVED` does not automatically prove the database deducted 2 units of stock. The provider must have its own integration tests for that invariant.

**Do not try to test complex temporal controls with a single sample response.** Expiration guarantees, retries, idempotency, or concurrency often span multiple calls and states. Pact can verify individual interactions independently, while scenario/stateful tests prove relationships across steps.

**One Pact cannot cover all consumers.** When InventoryService serves OrderService, ShippingService, and BillingService, each consumer can have its own Pact for the data it needs. Provider verification must evaluate all supported contracts, not just one team's contract.

**The Pact mock does not simulate all infrastructure HTTP behavior.** Proxies, TLS, rate limits, connection pools, tracing, or real OAuth may need testing at other layers. Only add expectations when that behavior is part of the commitment between the two services.

## 14. Suggested Practice Exercise

Starting from the `POST /api/reservations` example, you can extend the test yourself with these steps:

1. Create an `InventoryClient` accepting a base URL via constructor or configuration.
2. Enable the Pact JVM JUnit 5 dependency and JUnit Platform.
3. Write `@Pact` for the scenario of reserving 2 units when stock is available, returning `201/RESERVED`.
4. Write a Jupiter test accepting `MockServer`, invoke the adapter itself, and assert the result.
5. Inspect the Pact JSON generated in the configured artifact directory.
6. Add an out-of-stock interaction `409/INSUFFICIENT_STOCK` and test the adapter's error-handling branch.
7. Intentionally change the client path to `/api/reservation` (missing `s`) to observe a request mismatch.
8. Intentionally change the response field in the Pact from `reservationId` to `id` to test the client's ability to detect incompatible data.
9. Restore the valid contract, rerun the tests, and prepare to publish a versioned Pact in CI.
10. When the provider is ready, implement the corresponding state handlers, run verification, and record the results.

The steps above describe an exercise; they do not require the consumer test to connect to a real InventoryService. The exercise is complete when the mock test proves the client sends and reads correctly per the Pact, the Pact artifact is generated, and there is a plan to verify against the provider.

## 15. Checklist for Configuring Pact JVM Consumer with Jupiter

- [ ] Project uses JUnit Jupiter and the build tool enables JUnit Platform.
- [ ] Added `au.com.dius.pact.consumer:junit5` at a version compatible with JDK/Spring.
- [ ] Tests import `org.junit.jupiter.api.Test` and register `PactConsumerTestExt`.
- [ ] Consumer/provider names are consistent across `@Pact`, artifacts, Broker, and provider.
- [ ] `@PactTestFor` references the exact method declaring the interaction.
- [ ] Tests receive `MockServer` via the extension and use the dynamic URL from `getUrl()`.
- [ ] The consumer's real HTTP adapter is called, not a fake request differing from production.
- [ ] Method, path, headers, body, status, and critical response fields are described.
- [ ] Matchers are used only for dynamic values; critical business statuses and error codes are matched strictly enough.
- [ ] Interactions exist for error paths that the consumer actually has to handle.
- [ ] `given(...)` describes provider states clearly so the provider team can prepare fixtures.
- [ ] Tests do not need to run a real provider, real database, or access external services.
- [ ] The Pact artifact is written to a known directory and contains no secrets/PII.
- [ ] CI publishes Pacts with accurate consumer version/branch if using Broker.
- [ ] The provider runs separate verification on the real application and publishes results by version.
- [ ] Pre-deploy policy relies on compatibility evidence, not solely on consumer-side mock tests.

**In summary:** configuring Pact JVM with JUnit Jupiter is more than adding a dependency and `@ExtendWith`. The core is using the Pact DSL to accurately describe consumer expectations, running **the real HTTP adapter itself** through the Pact mock server, and storing a contract traceable to the application version. When connected to provider verification, Pact Broker, and CI/CD gates, teams detect integration-breaking changes early without forcing consumers and providers to deploy simultaneously.