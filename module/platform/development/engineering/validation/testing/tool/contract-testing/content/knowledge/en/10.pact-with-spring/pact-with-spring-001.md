# Choosing the Right Pact Integration with Spring Framework and Spring Boot

A Java/Spring project can use Pact on the **consumer side**, the **provider side**, or both. However, "using Pact with Spring" is not just adding a dependency to `pom.xml`: how Pact is wired into JUnit 5, Spring Test, the HTTP client, and the runtime environment determines **which contracts are checked**, **whether the real provider is actually called**, and **whether the evidence is sufficient to support CI/CD**.

For example, a service using Spring MVC and running with `@SpringBootTest(RANDOM_PORT)` can verify Pact over real HTTP. A controller test using `@WebMvcTest` does not open an HTTP port on its own; it may require `MockMvcTestTarget` in an appropriate Pact integration. For WebFlux applications, calling `WebTestClient` in ordinary tests does not mean the Pact verifier knows how to use `WebTestClient`. Choosing the wrong test target model can easily lead to "connection refused" errors, skipped security filters, or a passing test that only verifies mocks instead of the application to be deployed.

This lesson belongs to the **Pact with Spring** chapter, within the hands-on Java/Spring contract testing module using Pact, Pact Broker, and Spring Cloud Contract. We will move from identifying the application setup, choosing an integration by consumer/provider role, to Java examples, fixture management, contract versioning, CI/CD, and common integration pitfalls. The goal is a **decision grounded in architecture and testing objectives**, not a fixed configuration applied blindly to every Spring project.

## 1. First Distinguish the Three Integration Layers

Components are easily mistaken for a single tool:

| Layer | Actual Role | Examples |
|---|---|---|
| **Pact consumer** | Describes the interactions the consumer needs; runs the real client against a mock provider and generates Pact JSON | `PactConsumerTestExt`, `@Pact`, `@PactTestFor` |
| **Pact provider** | Runs the verifier with existing Pacts against the provider runtime/test target | `@Provider`, `@PactBroker`, `PactVerificationInvocationContextProvider` |
| **Spring Test** | Builds the application context, HTTP stack, MVC slice, WebFlux runtime, and test dependencies | `@SpringBootTest`, `@WebMvcTest`, `MockMvc`, `@WebFluxTest` |
| **Pact Broker** | Stores Pacts, versions, and verification results; supports deployment readiness checks | Publish Pact, publish provider verification, `can-i-deploy` |
| **Spring Cloud Contract** | A different approach to organizing contracts, typically via a DSL that generates provider tests and stubs | Contract DSL, Verifier, Stub Runner |

Pact is a **contract testing framework**; Spring Framework and Spring Boot provide the **application code and test infrastructure**. Spring Cloud Contract is a **separate tool**, not a required dependency for Pact to work.

In particular, the same application can be both a consumer of service A and a provider of service B. In that case, it needs **two test suites with two distinct responsibilities**, even when placed in the same repository.

## 2. Quick Decision Matrix

| Context | Integration Point to Consider First | Reason |
|---|---|---|
| Spring Boot is a **consumer** calling another HTTP API | Pact JVM consumer JUnit 5 + real client + Pact mock server | Ensures the request sent by the client and the response decoded by the client are both correct |
| Spring Boot MVC is a **provider**, needing full HTTP stack verification | Pact JVM provider JUnit 5 + `@SpringBootTest(RANDOM_PORT)` + `HttpTestTarget` | Calls the real HTTP endpoint, including MVC binding, filters, and serialization |
| Spring MVC is a provider, only wanting to check the controller slice | Pact JUnit 5 Spring integration with `MockMvcTestTarget`, if supported by the version | No port needs to be opened; checks the controller with Spring MVC test infrastructure |
| Spring WebFlux is a provider | `@SpringBootTest(RANDOM_PORT)` + Pact `HttpTestTarget` | Uses real HTTP, independent of whether the verifier has a WebTestClient adapter |
| Spring Boot consumer uses `RestTemplate`/`RestClient`/`WebClient` | Same Pact consumer JUnit 5; point the client base URL to the mock URL | Pact does not force the client to use a specific HTTP library |
| Legacy project only runs JUnit 4 | Corresponding Pact JUnit 4 integration or a plan to migrate to JUnit 5 | Do not mix JUnit 4 runner/rule mechanisms with JUnit Jupiter extensions |
| API only processes messages/events | Pact message interactions and provider message verification | Do not use `HttpTestTarget` for a non-HTTP contract |
| Multiple consumers deploy independently | Pact Broker + version selectors + verification publication | Preserves compatibility evidence per participant/version |
| Team wants a contract DSL generating stub JARs for Spring | Evaluate Spring Cloud Contract instead of pairing Pact by default | Artifact/test generation models differ |

**Practical default preference:** for a Spring Boot HTTP provider, when the goal is to protect the interface that consumers will call in production, **verifying over a real HTTP port** generally provides integration coverage closer to reality than a controller slice. Choose a slice only when the boundary to test and what is mocked are explicitly stated.

## 3. Role-Based Path Selection Diagram

```mermaid
flowchart TD
    A["What role does the Spring service play?"] --> B{"Consumer calling another service?"}
    B -->|Yes| C["Pact consumer JUnit 5 + real client + mock provider"]
    B -->|No| D{"Provider receiving HTTP requests?"}
    C --> E["Generate Pact JSON, publish with consumer version"]
    D -->|Yes| F{"Need to verify the full HTTP stack?"}
    F -->|Yes| G["SpringBootTest RANDOM_PORT + HttpTestTarget"]
    F -->|No, MVC slice is enough| H["WebMvcTest + MockMvcTestTarget if integration supports it"]
    D -->|No, message/event| I["Pact message contract + message test target"]
    G --> J["Provider verification + @State"]
    H --> J
    I --> J
    E --> K["Pact Broker"]
    J --> L["Publish verification + provider version"]
    L --> K
    K --> M["can-i-deploy per environment"]
```

If a service both receives HTTP requests from other consumers and calls downstream services, it goes through **both the consumer and provider branches**. Do not use a single test class to do both: the Pact mock server for a **consumer test** is different from the test target serving **provider verification**.

## 4. Choosing the Right Artifacts/Dependencies by JUnit and Integration Side

In a new Spring Boot project using JUnit Jupiter, Pact JVM artifacts are typically selected by **consumer** and **provider** side. Illustrative Gradle Groovy DSL dependency example:

```groovy
dependencies {
    testImplementation 'org.springframework.boot:spring-boot-starter-test'

    // Only when this module has consumer Pact tests:
    testImplementation 'au.com.dius.pact.consumer:junit5:<pact-version>'

    // Only when this module needs the provider Pact JUnit 5 verifier:
    testImplementation 'au.com.dius.pact.provider:junit5:<pact-version>'

    // When using Spring-specific Pact adapters, e.g. MockMvc:
    testImplementation 'au.com.dius.pact.provider:junit5spring:<pact-version>'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
```

`<pact-version>` is a placeholder: replace it with a **Pact JVM version confirmed compatible by the project**. Artifact names, packages, and APIs of certain integrations can change across Pact JVM lines; verify which modules are actually published for the target version before adding them to the build. A project does not need to add every artifact just because a table lists them.

Similarly, a Maven consumer dependency snippet:

```xml
<dependency>
    <groupId>au.com.dius.pact.consumer</groupId>
    <artifactId>junit5</artifactId>
    <version>YOUR_PACT_VERSION</version>
    <scope>test</scope>
</dependency>
```

Provider tests use the corresponding provider-side dependency; if using the Spring MockMvc adapter, add the specialized integration module from that version line. Keep Pact modules within the same compatible version set rather than mixing a consumer module from one major version with a provider integration from another major version.

### 4.1. Ecosystem Compatibility Checklist

- **JUnit 5/Jupiter or JUnit 4?** `@ExtendWith` and `@TestTemplate` belong to JUnit 5; `@RunWith` and `@Rule` belong to JUnit 4.
- **Spring Framework or Spring Boot?** Boot provides convenient auto-configuration and test starters; Pact can still be used in non-Boot Spring applications if the test target is constructed properly.
- **Spring MVC or WebFlux?** How the HTTP target and controller slice are run differs.
- **Java baseline, Spring Boot major version, `javax`/`jakarta` namespace?** These can cause dependency/bytecode conflicts when choosing Pact/Spring Test versions.
- **HTTP or messaging?** Pact HTTP interactions and message interactions have different APIs/test targets.
- **Pact specification version?** The consumer pact and provider verifier/Broker must understand the corresponding format.
- **Pact Broker/self-hosted platform?** Choose appropriate authentication mechanisms and version selectors.
- **Maven Surefire/Gradle Test?** The test runner must actually discover and execute JUnit Jupiter tests.

Do not add a Spring starter just to make Pact "run automatically." For HTTP consumer tests, Pact's consumer mock server operates independently of the provider's Spring application context.

## 5. Consumer-Side Integration: Spring HTTP Client Calling the Pact Mock Server

Suppose `checkout-service` uses Spring `RestClient` to call `catalog-api`:

```http
GET /products/sku-42 HTTP/1.1
Accept: application/json
```

The consumer needs the response:

```json
{
  "sku": "sku-42",
  "price": {
    "amount": 89.90,
    "currency": "VND"
  }
}
```

A minimal client:

```java
record PriceDto(BigDecimal amount, String currency) {}
record ProductDto(String sku, PriceDto price) {}

final class CatalogClient {
    private final RestClient http;

    CatalogClient(RestClient http) {
        this.http = http;
    }

    ProductDto getProduct(String sku) {
        return http.get()
            .uri("/products/{sku}", sku)
            .header("Accept", "application/json")
            .retrieve()
            .body(ProductDto.class);
    }
}
```

This example uses `RestClient`, available in suitable Spring Framework versions; for applications using `RestTemplate` or `WebClient`, change how the HTTP call is made without **changing the role of the Pact test**. Inject the base URL into the client instead of hardcoding the real address in code, so tests can point it to the mock server.

### 5.1. Pact Consumer JUnit 5 Test

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "catalog-api")
class CatalogConsumerPactTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact availableProduct(PactDslWithProvider pact) {
        return pact
            .given("product sku-42 has a price")
            .uponReceiving("checkout requests an available product")
                .method("GET")
                .path("/products/sku-42")
                .headers("Accept", "application/json")
            .willRespondWith()
                .status(200)
                .headers("Content-Type", "application/json")
                .body(new PactDslJsonBody()
                    .stringType("sku", "sku-42")
                    .object("price")
                        .decimalType("amount", 89.90)
                        .stringValue("currency", "VND")
                    .closeObject())
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "availableProduct")
    void clientReadsProductPrice(MockServer mockServer) {
        RestClient http = RestClient.builder()
            .baseUrl(mockServer.getUrl())
            .build();

        CatalogClient client = new CatalogClient(http);
        ProductDto product = client.getProduct("sku-42");

        assertEquals("sku-42", product.sku());
        assertEquals("VND", product.price().currency());
        assertTrue(product.price().amount().signum() > 0);
    }
}
```

Imports, dependencies, and helper DTOs outside the snippet are assumed to exist in the real project. Note the distinctions:

1. `PactConsumerTestExt` registers the JUnit 5 integration.
2. `@Pact` builds the interaction to be saved into Pact JSON.
3. `@PactTestFor` selects the provider and the corresponding pact-creation method for the test case.
4. `MockServer` supplies the mock URL for the client to actually call.
5. `@Test` proves the client constructs the right request and processes the response.
6. `given(...)` only describes the provider state for later verification; the consumer test does not seed the real provider database.

**There is no need to start the entire Spring Boot application for a consumer test** if the client can be constructed with simple dependencies. For clients with many interceptors/codecs/security configurations, a Spring test context can be used to build the client just as in production while still redirecting the base URL to the mock server. Avoid using a Mockito-built mock `CatalogClient` and claiming the HTTP contract has been tested: in that case, no real request ever reaches the Pact mock server.

### 5.2. When the Consumer Uses WebClient

With Spring WebFlux or applications using `WebClient`, the Pact consumer test still needs the client to send HTTP requests to `mockServer.getUrl()`. Principle example:

```java
WebClient webClient = WebClient.builder()
    .baseUrl(mockServer.getUrl())
    .build();

ProductDto product = webClient.get()
    .uri("/products/{sku}", "sku-42")
    .accept(MediaType.APPLICATION_JSON)
    .retrieve()
    .bodyToMono(ProductDto.class)
    .block();
```

`block()` here is only for making a synchronous illustrative test easy to read; in production reactive code, respect the asynchronous model and avoid blocking on the event loop. `StepVerifier` can be used to assert reactive streams. What Pact cares about is **the real HTTP request from WebClient to the mock server**, not whether the test uses blocking.

### 5.3. Typical Consumer Integration Pitfalls

| Symptom | Common Cause | Resolution |
|---|---|---|
| Pact mock reports no interaction received | Client calls real/hardcoded URL instead of mock URL | Inject base URL from `MockServer` |
| Pact mock rejects request | Path/method/query/header differs from contract | Compare HTTP request logs with the Pact |
| Test passes but no Pact file is generated | Missing Pact extension/factory method or different output path | Check test discovery, `pactMethod`, and output path |
| WebClient fails to decode response | Wrong `Content-Type`/codec or DTO | Check client config and media type |
| Test fails due to network proxy/service discovery | Client auto-wired to real endpoint | Isolate client configuration in tests |
| Client fails upon receiving an additional JSON field | JSON decoder configured strictly | Decide client unknown-fields policy according to the API |

When the consumer test passes, the Pact JSON is published from consumer CI under the **consumer application version**. There is not yet any evidence that the real provider satisfies it; that part belongs to provider verification.

## 6. Spring Boot Provider over Real HTTP: The Baseline Choice

If `catalog-api` is a provider using Spring Boot and needs to verify Pacts published by consumers, the straightforward approach is to start Spring Boot on a test port and let Pact send HTTP requests to the application.

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@Provider("catalog-api")
@PactBroker
class CatalogPactProviderVerificationTest {

    @LocalServerPort
    int port;

    @Autowired
    ProductRepository products;

    @BeforeEach
    void setupTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("product sku-42 has a price")
    void pricedProduct() {
        // Operate only on an isolated test database.
        products.deleteAll();
        products.save(productFixture("sku-42", "89.90", "VND"));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

This is a skeleton that needs imports, repository/entity types, `productFixture`, Pact Broker credentials, selectors, and publication settings according to the Pact JVM version in use. `@LocalServerPort` belongs to Spring Boot test infrastructure; the import path may vary across Boot lines.

Role of each annotation/configuration:

| Component | Responsibility |
|---|---|
| `@SpringBootTest(RANDOM_PORT)` | Starts the Spring Boot test server on a real port |
| `@Provider("catalog-api")` | Declares provider identity matching the consumer Pact |
| `@PactBroker` | Fetches Pacts from the Broker per config; does not automatically publish results |
| `@State(...)` | Sets up data conditions corresponding to `given` in the Pact |
| `HttpTestTarget("localhost", port)` | Routes the HTTP verifier to the test server |
| `@TestTemplate` | JUnit runs invocations for interactions |
| `PactVerificationInvocationContextProvider` | Supplies invocations based on the Pact |
| `context.verifyInteraction()` | Executes verification of the real provider response |

### 6.1. Why Is RANDOM_PORT Usually Better Suited Than MOCK?

`@SpringBootTest(webEnvironment = MOCK)` typically loads the Spring web application context without **opening an HTTP server on a real port**. If paired with `HttpTestTarget("localhost", 8080)`, the verifier may receive `connection refused` or accidentally hit another running process.

When testing HTTP over the network stack, use `RANDOM_PORT` and the port provided by Spring Boot. Do not pin port 8080/9090 without a specific requirement, because parallel CI runs easily collide on ports.

Pointing the Pact verifier HTTP target directly at `@SpringBootTest` covers more production-like parts than a slice:

- Routing/handler mapping;
- The running Spring MVC or WebFlux HTTP stack;
- Filters, interceptors, and the security chain (if test configuration does not disable them);
- Serialization, headers, content negotiation;
- Global exception handling;
- Bean wiring and service/business behavior present in the test context.

However, this is still a **test environment** and does not prove that all production configuration, gateways, TLS, or network middleware behave properly. Additional integration/E2E tests may be needed.

### 6.2. Spring Framework Without Boot

If the provider uses plain Spring Framework without `@SpringBootTest` or `@LocalServerPort`, Pact can still verify using `HttpTestTarget` as long as the project starts an HTTP test server appropriately. What must hold is that **the target endpoint is actually listening** and running the implementation under verification.

Do not choose an integration by framework name alone: a Spring app running on an embedded servlet container, an app running on external Tomcat, and a WebFlux app running on Reactor Netty need different test startup mechanisms, even though the Pact HTTP verifier sends requests by the same principle.

## 7. Spring MVC Provider Controller Slice: MockMvcTestTarget

There are cases where a team wants to verify an MVC controller with `@WebMvcTest` without starting a full application server and database. Spring MVC supports `MockMvc` to invoke controllers in-process without opening an HTTP port.

```java
@WebMvcTest(ProductController.class)
@Provider("catalog-api")
@PactFolder("pacts")
class CatalogControllerPactSliceTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    ProductService productService;

    @BeforeEach
    void setup(PactVerificationContext context) {
        context.setTarget(new MockMvcTestTarget(mockMvc));
    }

    @State("product sku-42 has a price")
    void productAvailable() {
        when(productService.getProduct("sku-42"))
            .thenReturn(productDto("sku-42", "89.90", "VND"));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

This snippet is an **illustrative skeleton**, not a self-compiling class: `productDto` must be defined; the mock bean API can differ across Spring Boot versions (for example `@MockitoBean` in newer lines instead of `@MockBean` in some setups); and `MockMvcTestTarget` requires a compatible Pact Spring dependency/adapter of the same version. `@PactFolder("pacts")` only illustrates verification from local Pacts and does not by itself produce Broker evidence.

**Key points to understand:**

- `MockMvcTestTarget` does not open an HTTP server; it uses MockMvc to dispatch requests into the Spring MVC test context.
- `@WebMvcTest` only loads a slice and typically mocks the service/repository layers; therefore it can miss wiring errors, transactions, and full-application dependencies.
- A consumer Pact will compare requests/responses against the configured controller, but mocked behaviors are not tested.
- A provider Pact source from the Broker can be configured via an appropriate integration setup; do not confuse a folder-local PASS with Broker verification results.

### 7.1. When Is a Slice a Justified Choice?

Choose a MockMvc slice when the primary goal is **HTTP mapping, validation, JSON serialization, and exception handling of a controller**, especially if starting a full application context is very heavy. The condition is that the team **accepts the narrow verification scope** and has other tests protecting service/database behavior.

Do not choose a slice merely because it runs fast if past bugs occurred in security filters, persistence, or the service layer that the slice mocks away. For contracts involving access control/authorization, ensure the security chain is actually tested or use an HTTP integration target.

### 7.2. Differences Between HTTP Target and MockMvc Target

| Aspect | `HttpTestTarget` on RANDOM_PORT | `MockMvcTestTarget` on `@WebMvcTest` |
|---|---|---|
| HTTP listening server | Yes | No |
| Network/servlet-reactive adapter coverage | Close to test runtime | Simulated inside Spring MVC test framework |
| Requires full Spring Boot startup | Usually yes | No; slice |
| Service/repository | Uses real beans except test overrides | Usually mocked |
| Filters/security | Per integration test config | Depends on slice/filter config |
| Speed | Can be slower | Usually lighter |
| Risk | Complex fixtures, slow startup | False confidence from over-mocking |
| Contract proven | Provider instance at the HTTP boundary | Controller behavior inside the mock MVC boundary |

## 8. WebFlux Provider: Avoid Equating WebTestClient with a Pact Target

Spring WebFlux provides `WebTestClient`, a powerful tool for testing reactive endpoints. However, having a unit/integration test that uses `WebTestClient` **does not automatically create a bridge between WebTestClient and the Pact provider verifier**.

If the project does not have a Pact adapter for `WebTestClient` supported by its library version, the reliable, straightforward path is:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@Provider("reactive-catalog-api")
@PactBroker
class ReactiveCatalogPactVerificationTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void target(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Provider state handlers/fixtures and broker configuration must be added similarly to MVC. The Pact verifier sends HTTP requests to the running WebFlux application; WebFlux processes requests with routers/controllers, codecs, and reactive services.

With `@WebFluxTest`, a test can bind WebTestClient directly to the application context without opening a port. **You cannot point an `HttpTestTarget` at an imaginary port.** If server-less verification is required, use only an adapter documented for that tool version with a test proving it executes Pact interactions properly; otherwise, use an HTTP test server or a different test scope.

### 8.1. Watch Out for Timing and Reactive Scheduling Bugs

- If handlers use timeouts or retries, Pact provider verification still compares the response of a real HTTP request; tests need reasonable timeouts.
- Avoid fixtures that depend on unfinished events when the verifier sends a request.
- Do not use `block()` in production event-loop code just to appease a test.
- If the response is Server-Sent Events or long-lived streaming, standard Pact HTTP request/response contracts may not express the real-time protocol fully; additional testing strategies are required.

## 9. Provider State: Integration Choice Determines Data Isolation

`@State` bridges the description in the consumer Pact and the conditions required during provider verification. For example, the consumer records:

```text
Given "product sku-42 has a price"
When  GET /products/sku-42
Then  200 and price.amount is number
```

With a full `@SpringBootTest`, the state handler can create records in a test database. With `@WebMvcTest`, the state handler can configure Mockito stub behavior for `ProductService`. The two approaches mean different things:

| Test Target | How State Is Prepared | What Can Be Proven | What Is Not Proven |
|---|---|---|---|
| Full HTTP Spring Boot | Seed test database, stub defined external dependencies | Controller + service + persistence within test scope | Complete production environment |
| MockMvc controller slice | Configure mocked service returning DTOs | Mapping + serialization + controller logic | Database access and mocked business logic |
| WebFlux full HTTP | Seed reactive repository or mock external dependencies in a controlled way | Reactive HTTP pipeline and application beans | Gateway/message stream behavior outside tests |
| Message verification | Set up producer/message factory | Message payload matches contract | Delivery across the full broker/bus if untested |

In all cases, do not use a production database, do not depend on interaction execution order, and do not put real customer data into Pact files. Fixtures should use fixed IDs, timestamps, and enums or appropriate matchers.

### 9.1. Transactions and RANDOM_PORT

A common trap: test setup saves an entity in a transaction bound to the test thread, while the verifier calls the HTTP server on a different thread/transaction. Uncommitted data may not be visible, causing the provider to return 404 even when `@State` looks correct.

Manage seeding/cleanup so data is visible to the application—for example, committed fixtures on a test DB or explicit cleanup per state. Do not rely accidentally on test-method rollback if requests execute outside that transaction. When tests run in parallel, use separate schemas/containers/databases or an isolation strategy so states do not collide.

## 10. Choosing the Pact Source and Publishing Evidence

Provider tests can load Pacts from workspace files or from a Pact Broker. These are not completely equivalent in **version traceability**:

- `@PactFolder`: suitable when debugging/reproducing with local Pact JSON or using a custom artifact workflow.
- `@PactBroker`: suitable when provider CI needs to select Pacts by consumer version/branch/deployment from the Broker.

Configuring a provider verification test with the Broker **does not automatically publish results**. There are two separate actions:

1. **Fetching Pacts** that consumers have published.
2. **Recording verification results** associated with the exact provider application version.

Pact JVM projects often configure publication via JVM properties such as:

```text
pact.verifier.publishResults=true
pact.provider.version=<immutable-provider-version>
pact.provider.branch=<provider-branch>
```

Check property names and support scope against your actual Pact JVM version. Enable publishing only in CI with a trustworthy build identity and proper credentials; avoid publishing PASS results from a laptop under the version name of another build.

A model pipeline:

```mermaid
sequenceDiagram
    participant C as Consumer CI
    participant B as Pact Broker
    participant P as Provider CI
    participant D as Deploy CI
    C->>C: Pact JUnit 5 consumer test
    C->>B: Publish Pact + consumer SHA
    P->>B: Select Pacts of relevant versions
    P->>P: Spring test target + @State + verifier
    P->>B: Publish verification + provider SHA
    D->>B: can-i-deploy per environment
    B-->>D: Compatibility result
    D->>D: Deploy exact artifact if valid
```

### 10.1. Local PASS Is Not Broker Evidence

A `@SpringBootTest` provider test running 12 passing interactions with publication disabled does not yet provide evidence for `can-i-deploy`. Likewise, a published PASS for `catalog-api@p41` cannot prove compatibility for `catalog-api@p42` if it is a different binary. You must track:

- Provider participant name matching Pact metadata;
- Consumer Pact versions selected and actually executed;
- Immutable provider build version;
- Successful result publication;
- Environment/deployment records updated after deployment.

When using Pact Broker, a typical release gate command:

```bash
pact-broker can-i-deploy \
  --pacticipant catalog-api \
  --version "$PROVIDER_SHA" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

This is an illustrative CI command, not executed in this lesson. Do not store tokens in source code, Pact JSON, or logs, and do not treat a `can-i-deploy` PASS as proof that the application **has been deployed**; record the deployment after a successful rollout.

## 11. Spring Boot Auto-Configuration and Common Sources of Noise

Spring Boot speeds up configuration, but it can make contract tests hard to diagnose when the test environment differs from production.

### 11.1. Profiles and Runtime Configuration

If tests use `@ActiveProfiles("test")`, controllers, filters, exception handlers, or JSON mappers may be configured differently. Differences must be **actively bounded**:

- Allow swapping databases, secrets, external dependency hostnames, rate limits, or tracing for test stability.
- Do not silently disable validation, serialization, or security when the contract depends on them.
- When mocking downstream services, recognize test scope boundaries; do not infer that the provider verified the entire distributed system.

### 11.2. JSON Serialization and Jakarta Versions

Upgrading a Spring Boot provider major version can change Jackson configuration, validation annotations, Spring Security behavior, or the `javax`/`jakarta` namespace. The Pact verifier will detect bad responses if interactions describe them properly. However, dependency conflicts can prevent tests from even starting **before any verification runs**.

Classification:

| Error | Nature | Approach |
|---|---|---|
| `NoClassDefFoundError` for `javax.servlet` or `jakarta.servlet` classes | Dependency/API incompatibility | Check Spring/Pact integration versions |
| `NoSuchMethodError` in Spring Test or Pact | Dependency version conflict | Align libraries/Dependency Management |
| `No tests found` | JUnit discovery/run config | Check Jupiter/`@TestTemplate` and test task |
| `Connection refused` | Target not listening on HTTP | Check `RANDOM_PORT` and `HttpTestTarget` |
| `401/403` response | Security config or missing auth contract/fixture | Evaluate published interface and security test setup |
| `404` response for a state with data | Route, seed/transaction, base path | Check target, fixture, mapping |
| Different JSON field naming | Jackson naming policy, DTO, module | Compare expected/actual against Pact matchers |
| Different `Content-Type` | Content negotiation/converter | Check API media type |
| Very fast test but provider not called | Mock/stub or wrong slice scope | Confirm target and invocation count |

### 11.3. Test Context Caching and Parallel Execution

Spring Test can cache application contexts across tests. Provider states can mutate database rows or mock behaviors inside a reused context. If a test suite runs in parallel and shares mutable state, one interaction can affect another. Solutions include fixture isolation, resetting mocks, clear database scoping, and separating test tasks or contexts when necessary. Do not rely on test ordering to make Pact verification succeed.

## 12. Choosing a Test Environment by Confidence Level

There are three levels, from fast to application-realistic:

### Level A — Consumer Client with Pact Mock Server

Use when **the service consumes another API**. No Boot context is needed unless client wiring requires it. Tests whether requests sent by the client match interactions and whether DTOs handle responses. Does not prove the real provider.

### Level B — Provider Controller Slice with MockMvc

Use when you want to verify the interface of an individual MVC controller. Checks bindings, validation, and response mapping within the slice. Does not prove mocked repositories/services.

### Level C — Provider Full HTTP with SpringBootTest

Use when you need evidence that the provider genuinely satisfies the contract across the HTTP boundary, involving more beans and infrastructure. More resource-intensive, yet closer to integrated behavior.

```text
Verified interaction scope:

Consumer:
  Real client -> Pact mock server
  (no real provider)

Provider MVC slice:
  Pact verifier -> MockMvc -> controller/test slice
  (no HTTP listener and services usually mocked)

Provider full HTTP:
  Pact verifier -> HTTP port -> Spring application
  (HTTP stack + test context beans)
```

This is not an absolute quality ranking. Level A and Level C answer **two different questions**, so both are usually needed across the two repositories. Level B can speed up controller feedback, but should not replace Level C if the release gate requires end-to-end provider HTTP compatibility.

## 13. Comparing Pact and Spring Cloud Contract When Choosing an Integration

Within the same Spring ecosystem, Spring Cloud Contract (SCC) is another option. Confusion is easy because both can spin up stubs, run JUnit tests, and catch schema errors.

| Criterion | Pact JVM + Pact Broker | Spring Cloud Contract |
|---|---|---|
| Common contract source | Interactions generated from consumer tests | Groovy/YAML Contract DSL or configured contract source |
| Consumer test | Client uses Pact mock server and generates Pact JSON | Client uses generated stubs, typically via Stub Runner |
| Provider verification | Verifier runs published Pacts against a provider test target | Verifier generates provider tests from the Contract DSL |
| Spring integration | JUnit 5 consumer/provider, appropriate HTTP/MockMvc adapters | SCC plugin, test base class, Stub Runner |
| Artifacts | Pact JSON per consumer/provider | Generated tests, stub mappings, and stub JARs |
| Version-pair evidence | Broker stores Pacts and provider verification results | No Pact Broker matrix by default just because stub tests PASS |
| Release gate | `can-i-deploy` from Broker data | CI/artifact/release policy must be designed accordingly |

If a team needs **consumer-driven contracts with independent consumer versions and a pre-deploy compatibility matrix**, Pact + Broker is usually the natural fit. If a team wants **a DSL generating provider tests and stub JARs** deeply integrated into Spring builds, SCC may fit well. You do not need both for the same endpoint; running both in parallel without a single source of truth can produce conflicting contracts.

## 14. Scenarios of Choosing the Wrong Integration and Their Consequences

### 14.1. Testing Only WebMvcTest While Production Fails in the Service Layer

`catalog-api` has a controller returning a DTO from `ProductService`. The slice test mocks `ProductService` to return `price.currency = "VND"` and Pact passes. Yet the production service changed its mapping and always returns `currency = null`. The slice misses the bug because it mocked the exact component containing the bug.

**Fix:** use HTTP provider verification with the real service and fixtures in a test DB, or add integration tests for the mapping. Do not delete the provider Pact matcher for `currency` just to make the test pass.

### 14.2. Consumer Test Calling Staging Provider Instead of Pact Mock

`CheckoutCatalogPactTest` has `@Pact`, but the client reads `catalog.base-url` from staging configuration instead of using `MockServer.getUrl()`. The test might fail due to network issues or accidentally pass because staging returns valid data, while the Pact mock never receives the expected interaction.

**Fix:** ensure the test client uses the mock URL supplied by Pact; HTTP interceptors remain configured as intended. The test must execute a real interaction against the mock.

### 14.3. Provider Test Has @PactBroker Without Publishing Results

The verifier downloads Pacts and reports PASS, yet CI does not enable result publication or uses the wrong provider SHA. The Broker lacks sufficient evidence to run `can-i-deploy` for the candidate provider version.

**Fix:** separate the test gate from the evidence gate, enable controlled publication, verify the right version, and only then query compatibility. Do not alter business contracts to fix metadata errors.

### 14.4. Boot MVC App Configured with the Wrong Reactive Target

The project uses Spring MVC, but test setup uses a WebFlux slice or assumes `WebTestClient` is the default Pact target. As a result, a valid target may fail to start or MVC-specific filters/serialization are bypassed.

**Fix:** choose the HTTP target path matching the actual runtime; for MVC, use `MockMvc` only when a slice is truly needed and a supported adapter exists, and use a full HTTP target on `RANDOM_PORT` when verifying the entire request boundary.

### 14.5. Mixing JUnit 4 and JUnit 5 APIs

One tutorial uses `@RunWith(PactRunner.class)` or a JUnit 4 rule, whereas the current build uses Jupiter `@TestTemplate` and `PactConsumerTestExt`. Trying to copy both can cause tests not to run or the runner not to trigger.

**Fix:** pick the JUnit platform explicitly; use the exact artifacts/annotations of the same tested integration and version. Do not assume `@PactConsumerTest` is an annotation available in every Pact JUnit 5 version: the standard setup is `@ExtendWith(PactConsumerTestExt.class)`.

## 15. Scenario-Based Selection Exercises

### Scenario A — Spring Boot Service Consuming a Bank API

`payment-service` only calls HTTPS `GET /accounts/{id}` via `WebClient` and uses three fields in the response. The team does not control the provider code. You should:

1. Write a consumer Pact test using the **real WebClient** pointed at the Pact mock URL.
2. Include in the Pact only the request/response fields that payment depends on.
3. Publish the Pact with the consumer version if the provider and organization agree to participate in Pact verification/Broker.
4. Do not try to write a Spring `@WebMvcTest` for a provider outside your ownership.
5. If the provider does not participate in verification, clearly state that this is consumer-side evidence only; additional integration/agreement mechanisms are needed to ensure compatibility.

### Scenario B — Spring MVC Provider with Repository and Security Filters

`orders-api` exposes `GET /orders/{id}`, where data must be filtered by tenant and permissions. The risks lie in security filters and JPA queries. You should:

1. Use `@SpringBootTest(RANDOM_PORT)` with `HttpTestTarget`.
2. Seed data for provider states, verifying tenant/authorization according to the contract.
3. Do not completely mock the relevant service/repository if the goal is to protect the security boundary.
4. Publish verification results under the exact provider version; use the Broker release gate.
5. Keep additional security/integration tests for behaviors that contracts do not fully describe.

### Scenario C — Thin Spring MVC Controller Just Serializing DTOs

`catalog-api` has a read-only controller whose logic is mainly DTO mapping, while the service layer is already tested independently. CI must give fast feedback on PRs. You can:

1. Use `@WebMvcTest` with `MockMvcTestTarget` if the Pact Spring integration version supports it.
2. Intentionally mock the service, creating states that reflect expected DTOs.
3. Explicitly note that the test verifies the controller slice, not the entire provider.
4. Maintain at least one HTTP/integration verification path if releases require confidence in full behavior.
5. Do not publish results as full-provider evidence when organizational policy requires full-stack coverage that the test does not achieve.

### Scenario D — WebFlux Provider Publishing Kafka Messages

A WebFlux service both exposes HTTP endpoints and publishes Kafka events. You should separate:

1. Pact HTTP interactions for WebFlux endpoints, verified over a real HTTP port.
2. Message contracts for event payloads and appropriate message provider verification.
3. Separate Kafka/integration tests for delivery semantics, consumer groups, and retries.
4. Avoid using `HttpTestTarget` to check event contents as if they were an HTTP response.

## 16. Pre-Selection and CI Integration Checklist

- [ ] Identified whether the service is a consumer, a provider, or both.
- [ ] Identified whether communication is HTTP API, message/event, or both.
- [ ] Selected JUnit Jupiter or JUnit 4 consistently with the Pact integration.
- [ ] Pact JVM artifacts and Spring Boot/Spring Framework/Test versions are compatible.
- [ ] Did not accidentally pull in conflicting `javax`/`jakarta` or library versions.
- [ ] On the consumer side, tests use the real HTTP client and `MockServer.getUrl()`, without mocking the client with Mockito.
- [ ] On the consumer side, Pact DSL only protects fields/behaviors the consumer actually needs.
- [ ] On the provider HTTP side, decided between full HTTP server and MVC slice based on verification goals.
- [ ] `HttpTestTarget` points only to a real listening server; `MockMvcTestTarget` is used only with a supported adapter.
- [ ] Do not treat `@WebFluxTest`/`WebTestClient` automatically as a Pact provider target.
- [ ] Provider state handlers exist matching `given` names, with isolated, repeatable fixtures.
- [ ] Tests prove correct serialization, status codes, media types, errors, and required filters.
- [ ] If the full provider context is too heavy, external dependencies are stubbed in a controlled manner and mock scope is documented.
- [ ] The JUnit suite actually runs expected interactions; 0 tests/0 interactions is never treated as success.
- [ ] Consumer Pacts are generated, checked, and published under the exact consumer version.
- [ ] Provider verifier selects the right Pacts to protect and publishes results under the exact provider version.
- [ ] Broker auth/tokens and version metadata are supplied securely in CI.
- [ ] Before deployment, `can-i-deploy` evaluates the target environment with active version data.
- [ ] After successful deployment, deployment records are updated so the Broker does not rely on stale data.
- [ ] If using Spring Cloud Contract, generated tests/stub artifacts are distinguished from Pact JSON/verification records.

## Conclusion

**Choosing the right Pact integration with Spring Framework and Spring Boot** begins with roles and test boundaries, not dependency names. On the **consumer** side, use Pact JUnit 5 with a **real HTTP client calling the mock provider** to describe the interactions the consumer needs. On the **provider** side, choose an **HTTP target on a real Spring Boot runtime** when protecting an interface close to production, or a **MockMvc slice** when the desired scope is only the MVC controller and a compatible adapter is available. For WebFlux, an HTTP server test is usually the clearest option for the Pact verifier to check endpoints.

Spring Test is responsible for setting up the environment; Pact is responsible for verifying interactions; Pact Broker ties evidence to participants/versions and supports deployment decisions. Choosing these layers correctly, isolating fixtures, and never confusing a passing test with a Broker-recorded result will help a Java/Spring team catch breaking changes early without sacrificing contract accuracy.
