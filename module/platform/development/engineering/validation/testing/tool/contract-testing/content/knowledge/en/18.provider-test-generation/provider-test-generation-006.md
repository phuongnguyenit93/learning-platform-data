# Real HTTP Mode and Limitations of Simulation Mode

## Lesson Objectives

**Provider testing over real HTTP** and **provider testing via in-process HTTP call simulation** can both verify the same contract, yet they do not produce identical evidence. Simulation mode typically gives fast feedback and isolates the web layer easily; real HTTP mode sends requests through a server listening on a network port, thereby additionally exercising server startup, the HTTP client, data converters, and part of runtime behavior. Both can still miss bugs if business layers are mocked at the wrong scope or if unrepresentative test data is used.

This lesson belongs to the **Provider Test Generation** chapter in module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`: practicing automated contract testing in Java/Spring with Pact, Pact Broker, and Spring Cloud Contract—from consumer interactions to provider verification, stub generation, data isolation, and CI/CD integration.

After this lesson, you will be able to:

- Explain what **real HTTP** means in a provider contract test, and how it differs from MockMvc and a mock server.
- Distinguish **HTTP transport simulation** from **mocking services/repositories**: these are two independent decisions.
- Illustratively configure Spring Cloud Contract–generated tests for MockMvc and EXPLICIT HTTP approaches.
- Structure Spring Boot base test classes suitable for both modes.
- Choose `HttpTestTarget` or `MockMvcTestTarget` when using Pact JVM provider verification.
- Recognize which bug classes MockMvc misses and which bugs MockMvc still catches.
- Design provider state, test databases, timeouts, dynamic ports, and cleanup for stable tests.
- Build a strategy that runs fast on pull requests while preserving real HTTP evidence before release.
- Diagnose cases where contract tests PASS yet the client still breaks in deployment environments.

## 1. What is a provider contract test proving?

Suppose a system has two Java/Spring applications:

- **Checkout** is the consumer, calling **Pricing**'s API.
- **Pricing** is the Spring Boot provider, serving endpoint `GET /api/v1/prices/{sku}`.

An interaction Checkout requires:

~~~http
GET /api/v1/prices/sku-42 HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
~~~

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "VND",
  "available": true
}
~~~

The contract defines the shape and behavioral semantics at the integration boundary: path, method, status, headers, and fields the consumer depends on. **Provider verification** must execute an implementation of Pricing and check whether that implementation satisfies the contract.

Do not treat these two statements as equivalent:

1. A test returns sample JSON matching the contract.
2. The real provider, across the exact HTTP boundary under test, produces that response from real data and logic.

The first is evidence achievable by a stub. The second requires selecting the right application scope, HTTP invocation mechanism, and test data.

## 2. Three axes determining test scope

Before choosing "mock or real HTTP," separate three axes.

| Axis | Common options | Question |
| --- | --- | --- |
| **Transport** | MockMvc/in-process or real HTTP socket | Does the request pass through a listening HTTP server? |
| **Application scope** | Controller slice or full Spring context | Which beans, filters, converters, and services are actually loaded? |
| **Dependencies/data** | Mock/stub or test database/downstream instance | Does the logic behind the endpoint run on representative data? |

Every combination can occur:

- **MockMvc + full context + test database:** no real HTTP port opened, yet services/repositories can run for real.
- **MockMvc + `@WebMvcTest` + mocked service:** fast, verifies mostly the web slice and mock behavior.
- **Real HTTP + `@SpringBootTest(RANDOM_PORT)` + mocked service:** real server exists, yet business logic may still be mocked.
- **Real HTTP + full context + test database:** traverses the server and most internal provider processing, though external downstreams may still use stubs.

**Key point:** "real HTTP" does not automatically guarantee you are testing full business logic; "MockMvc" does not imply every bean is a mock.

### Diagram of the two modes

~~~mermaid
flowchart LR
  A["Contract expectation"] --> B{"Provider test mode"}
  B --> C["MockMvc / in-process"]
  B --> D["HTTP client / socket"]
  C --> E["Spring web layer"]
  D --> F["Embedded HTTP server"]
  F --> E
  E --> G["Controller/filter/serialization"]
  G --> H["Service"]
  H --> I["Repository / downstream"]
  J["Test scope and mock policy"] -. "Determines which beans are real" .-> H
~~~

The diagram shows that transport differs, yet both paths can continue into the same web layer and service; whether dependencies are real or fake depends on test configuration.

## 3. HTTP simulation mode with MockMvc

**Spring MockMvc** executes requests through Spring MVC testing infrastructure in the same process without opening a TCP port for an external HTTP client to connect to. It can invoke controllers, request mappings, argument resolvers, message converters, validation, exception handlers, and filter chains *if included in test setup*.

Example controller test:

~~~java
@WebMvcTest(PriceController.class)
@AutoConfigureMockMvc
class PriceControllerWebTest {

    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    PriceService priceService;

    @Test
    void returnsPrice() throws Exception {
        given(priceService.priceFor("sku-42"))
            .willReturn(
                new PriceResponse(
                    "sku-42", 199000L, "VND", true
                )
            );

        mockMvc.perform(
                get("/api/v1/prices/sku-42")
                    .accept(MediaType.APPLICATION_JSON)
            )
            .andExpect(status().isOk())
            .andExpect(
                jsonPath("$.priceMinor").value(199000)
            )
            .andExpect(
                jsonPath("$.currency").value("VND")
            );
    }
}
~~~

This example illustrates Spring MVC/JUnit and Mockito support; `@MockitoBean` belongs to modern Spring Framework versions, while older projects may use corresponding replacement APIs. Imports and domain classes must be provided in a real project.

Strengths:

- Does not boot a server socket; typically fast and port-independent.
- Focuses on verifying URL mappings, HTTP status, response fields, and validation.
- Integrates well with Spring Cloud Contract generated tests.
- Easy to simulate dependency outcomes when testing controller error branches.

Limitations to understand clearly:

- Does not execute TCP/HTTP communication with a listening server.
- Does not automatically test server connectors, network listeners, or real container configuration.
- `@WebMvcTest` usually does not load full services, repositories, caches, or security integration like production unless brought into the test.
- Mocked services can return the right DTO even if the real service calculates or maps data incorrectly.
- Filters/security/exception handlers are only verified within the scope actually registered; you cannot infer from the word MockMvc that they are automatically skipped or automatically loaded in full.

### 3.1. Is MockMvc a "mock server"?

Not quite. MockMvc simulates entering the Spring MVC layer. A **stub/mock server** like WireMock or Pact mock server is a fake HTTP endpoint intended for the consumer side or downstream dependencies.

Three distinct concepts:

| Tool | Action | Typical boundary |
| --- | --- | --- |
| MockMvc | Calls the Spring MVC web layer in-process | Provider/controller tests |
| Pact mock server | Acts as provider per Pact inside consumer tests | Consumer client tests |
| WireMock/MockWebServer | Acts as HTTP dependency with canned responses | Adapter tests or downstream isolation |
| Embedded HTTP server | Accepts HTTP socket requests into the real application | Provider integration/contract tests |

Provider verification has no value if you replace *the Pricing provider itself* with a mock server and merely verify the mock returns programmed responses. Mock servers are useful for replacing **dependencies behind Pricing**, not the boundary assigned for verification.

## 4. What is real HTTP mode?

Within this lesson, **real HTTP** means tests send HTTP requests to an application process/server listening on an open port (typically embedded Tomcat/Jetty/Undertow for Spring MVC or Reactor Netty for WebFlux). Requests traverse an HTTP client, host/port address, server connector, and only then reach the Spring application.

Example running Pricing on a dynamic port:

~~~java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class PriceHttpIT {

    @LocalServerPort
    int port;

    @Test
    void exposesPriceThroughRealHttp() {
        RestAssured
            .given()
            .port(port)
            .accept(ContentType.JSON)
            .when()
            .get("/api/v1/prices/sku-42")
            .then()
            .statusCode(200)
            .body("sku", equalTo("sku-42"))
            .body("priceMinor", equalTo(199000));
    }
}
~~~

This is an illustrative skeleton. Provider state/fixtures must create SKU `sku-42` before calling the API; RestAssured, JUnit, Spring Boot Test, and a test datasource must be properly declared.

Additional benefits over pure MockMvc:

- A real embedded server accepts connections.
- An HTTP client sends requests and receives responses serialized over the network stack.
- Often surfaces port, server startup, content negotiation, header, and runtime filter/connector configuration issues.
- Can test redirects, cookies, response headers, status codes, and behavior through a real client.
- Suits Pact `HttpTestTarget`, Spring Cloud Contract EXPLICIT HTTP, and integration tests.

However, **real HTTP to localhost is not production end-to-end**:

- Does not automatically pass through API gateways, ingress, load balancers, service meshes, or external TLS termination.
- Does not automatically verify DNS, network policies, proxy headers, or production WAFs.
- Does not automatically verify external identity providers if faked.
- Does not automatically prove production data or distributed transactions operate properly.
- May still run against test profiles, test datasources, mocks, and stubs.

A more accurate statement is: **real HTTP additionally verifies the server/transport boundary in the executed test configuration**, rather than proving the entire production system.

## 5. Comparing MockMvc and real HTTP by behavior

| Criterion | MockMvc/in-process | Real HTTP with embedded server |
| --- | --- | --- |
| TCP socket | No | Yes |
| Embedded server startup | Not required | Yes |
| Real HTTP client | Not a typical network client | Yes |
| Controller mappings | Yes, per loaded context | Yes |
| Jackson/message converters | Yes if configured and actually used | Yes on HTTP responses |
| Servlet filters | Yes if filter chain is configured | Yes per server runtime configuration |
| Spring Security | Possible; depends on setup | Yes per application context and filters |
| Server connector–specific behavior | No | Partially verifiable |
| Gateway/ingress outside app | No | No, unless requests actually traverse them |
| Real service/repository | Depends on loaded context | Depends on loaded context |
| Test data isolation | Must be designed | Must be designed; note different thread/transaction |
| Execution cost | Usually lower | Usually higher |
| Best suited for | Fast feedback, web contract slice | Higher-fidelity provider boundary verification |

Do not use this table to conclude "MockMvc never tests security." If tests load security filters and use matching requests, MockMvc can catch many authentication/authorization bugs at the web layer. Conversely, real HTTP with a security-bypassing profile does not prove production security.

## 6. Spring Cloud Contract: generating provider tests in two modes

**Spring Cloud Contract (SCC)** lets you describe contract sources and generate provider-side tests and stubs. The HTTP execution mode of generated tests is typically selected via plugin/test mode configuration, depending on the release train and version in use.

An illustrative Groovy contract for Pricing:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description("Pricing returns active VND price")

    request {
        method GET()
        urlPath("/api/v1/prices/sku-42")
        headers {
            accept(applicationJson())
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "sku-42",
            priceMinor: 199000,
            currency: "VND",
            available: true
        )
    }
}
~~~

This contract source describes behavior. **The same contract** can yield different generated provider test forms depending on test mode. What must be verified is whether generated tests actually use MockMvc or send HTTP to a server; do not infer from Groovy/YAML filenames.

### 6.1. MockMvc mode in SCC

In MockMvc mode, generated tests use MockMvc/RestAssuredMockMvc-supporting APIs (depending on release) to send requests into Spring MVC in-process. The base class can prepare the environment as follows:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
public abstract class BasePriceContractTest {

    @Autowired
    MockMvc mockMvc;

    @BeforeEach
    void configureMockMvc() {
        RestAssuredMockMvc.mockMvc(mockMvc);
    }
}
~~~

Generated tests must extend the base class or follow the configuration mechanism required by the generator. Exact base class setup, imports, and naming depend on SCC version/plugin configuration.

If the base class loads only the controller and a mock service, generated tests check the controller's response with a fake service. They do not prove `PriceService` logic or the repository.

If the base class loads the full context and uses a test database, MockMvc can still exercise real services/repositories without an HTTP socket.

### 6.2. EXPLICIT mode: sending HTTP to a server

In SCC versions supporting **EXPLICIT** mode, generated tests are structured to send real HTTP requests (commonly via REST Assured). A base class can set up the server and port:

~~~java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
public abstract class BasePriceHttpContractTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void configureHttpClient() {
        RestAssured.baseURI = "http://localhost";
        RestAssured.port = port;
    }
}
~~~

Generated tests must be configured to use this base class and boot the application before sending requests. If the suite runs in parallel, mutating static `RestAssured.port` can cause races between tests using different ports; consider test isolation or dedicated request specifications.

An **illustrative** Maven plugin configuration requesting EXPLICIT mode:

~~~xml
<plugin>
  <groupId>org.springframework.cloud</groupId>
  <artifactId>spring-cloud-contract-maven-plugin</artifactId>
  <version>PROJECT_SCC_VERSION</version>
  <extensions>true</extensions>
  <configuration>
    <testMode>EXPLICIT</testMode>
    <baseClassForTests>
      com.example.pricing.contract.BasePriceHttpContractTest
    </baseClassForTests>
  </configuration>
</plugin>
~~~

`PROJECT_SCC_VERSION` is only a placeholder, not an executable version. Option names and available modes must be confirmed against your project's SCC plugin version, along with dependency management/test framework. Do not merely swap in a plugin version and treat this as a complete production configuration.

### 6.3. Mode for reactive Spring WebFlux

With WebFlux, use an appropriate test client and test mode. `MockMvc` is Spring MVC/Servlet test infrastructure, not the default choice for verifying reactive routing.

**WebTestClient has two distinct usage patterns**:

- Bound to controller/application context: tests in-process, not necessarily over a real socket.
- Bound to a running server via URL/port: sends real HTTP.

Therefore, merely seeing `WebTestClient` in a test is insufficient to claim real HTTP was tested. Inspect where the test client binds and whether the Spring test environment opens a port.

### 6.4. Generated tests do not prove they executed

Having valid contract sources and the plugin generating Java tests is not enough. Confirm that:

1. The generator discovers the contract files.
2. Generated source is added to the test source set.
3. Maven Surefire/Failsafe/JUnit recognizes the test class.
4. Tests actually execute.
5. Tests fail when the provider returns wrong status/body.
6. CI fails if zero tests are generated in a job requiring contract verification.

Never check only that output files exist and consider the provider verified.

## 7. Pact JVM: changing the verification target without changing Pact

Pact focuses on the provider meeting consumer expectations recorded in a Pact. Pact JVM provider verification can use a target matching the provider test configuration.

### 7.1. Pact with a real HTTP target

JUnit 5 provider verification example for Pricing:

~~~java
@Provider("pricing-service")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class PricingProviderPactIT {

    @LocalServerPort
    int port;

    @Autowired
    PriceRepository repository;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("sku-42 has an active VND price")
    void seedPrice() {
        repository.deleteBySku("sku-42");
        repository.save(
            new PriceEntity("sku-42", 199000L, "VND", true)
        );
    }
}
~~~

This is an illustrative code skeleton, not a class with complete imports/constructors/migrations. Proper provider state cleanup and test datasource are needed. `@PactBroker` requires Broker configuration/credentials and your project's selector policy.

`HttpTestTarget` sends HTTP requests to the server on `localhost:port`. The Pact verifier compares the actual response received against the contract. Headers, status, and body are observed through that HTTP target.

### 7.2. Pact with a MockMvc target

For Spring MVC, Pact JVM also provides verification via MockMvc when using a supporting module/adapter:

~~~java
@Provider("pricing-service")
@SpringBootTest
@AutoConfigureMockMvc
class PricingProviderMockMvcPactTest {

    @Autowired
    MockMvc mockMvc;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new MockMvcTestTarget(mockMvc));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

This is an illustrative skeleton. Dependencies, constructors, and target registration must match the Pact JVM provider MockMvc integration of your active version. When using Pact Broker, add the necessary Pact source/selectors and provider states.

Verification results in both approaches still test the same consumer-described requirements. **What differs is the request execution path**, not an automatic expansion of contract scope.

### 7.3. Real HTTP via Pact does not automatically test real downstreams

If Pricing is configured with `@MockitoBean CarrierClient` or points downstream to WireMock, `HttpTestTarget` still sends real HTTP into Pricing while the Carrier dependency is faked. This can be appropriate: the contract aims to verify Pricing, not necessarily Carrier at the same time.

Conversely, mocking `PricingService` to always return the right DTO reduces provider verification to proving controller mapping/serialization while skipping critical Pricing logic. Acceptable level depends on the type of evidence required.

## 8. A classic false positive: simulation passes, production fails

Suppose the Pricing API must return `priceMinor` computed from a price stored in the database. The domain stores prices in major currency units as a decimal:

~~~java
BigDecimal priceMajor = new BigDecimal("1990.00");
~~~

Per the API, `priceMinor` represents the minor currency unit, with currency and scaling conventions clearly defined.

The controller calls the service:

~~~java
@GetMapping("/api/v1/prices/{sku}")
PriceResponse getPrice(@PathVariable String sku) {
    return priceService.getPrice(sku);
}
~~~

In a test slice:

~~~java
given(priceService.getPrice("sku-42"))
    .willReturn(
        new PriceResponse(
            "sku-42", 199000L, "VND", true
        )
    );
~~~

MockMvc returns the exact JSON and the test passes. Yet the real service may contain a bug:

~~~java
long wrongMinor = priceMajor.longValue();
~~~

In this example, the service might return 1990 instead of 199000. Because the mocked service bypasses unit-conversion logic, the test slice misses it.

Verification using the **real service + representative database fixture** catches the discrepancy. Real HTTP is not strictly required if MockMvc with full context executes the real service and mapper; what needed fixing was **application/data scope**. Still, when you also want to verify the web server boundary, combining full context + real HTTP provides broader evidence.

### 8.1. Transport-caused failure scenarios

Another class of bugs only surfaces with a real HTTP server, such as:

- Server port/configuration fails to start as expected.
- Embedded connector applies different header/body size limits than MockMvc.
- HTTP responses are altered by server/container configuration.
- Cookies, redirects, or request encoding behave differently over transport than in-process tests.
- Content length, transfer encoding, or compression fails in real integration.

Here real HTTP has an advantage over MockMvc, provided the test server is configured close enough to the target environment.

## 9. Behaviors MockMvc can verify well

Avoid over-dismissing MockMvc's capabilities. With complete test setup, MockMvc can verify:

- Request mappings by method/path/query.
- Input headers and content negotiation.
- JSON serialization/deserialization via configured message converters.
- Bean Validation and 400 handling.
- Exception handlers and error bodies.
- Servlet filter chains if registered in tests.
- Spring Security behavior when security config/filters are loaded.
- Response status, headers, cookies, and bodies at the Spring MVC abstraction level.
- Real controller logic and services/repositories when loaded in the test context.

Example of a negative case:

~~~java
mockMvc.perform(
        get("/api/v1/prices/invalid id")
            .accept(MediaType.APPLICATION_JSON)
    )
    .andExpect(status().isBadRequest())
    .andExpect(
        jsonPath("$.code").value("INVALID_SKU")
    );
~~~

If the request contains spaces in the path, the test may be affected by URI encoding before reaching the validation handler; choose a valid way to construct the request for the specific case. The main point is that web-layer validation/error-mapping branches can be verified without opening a socket.

## 10. What real HTTP still does not guarantee

Real HTTP via an embedded server closes certain gaps, yet is not whole-system certification:

| Item | Is HTTP to localhost sufficient? | What to add when critical? |
| --- | --- | --- |
| Controller + serializer | Usually yes if real context | Assert responses per contract |
| Server startup and port | Yes | Control profile and dynamic port |
| Container-specific limits | Partially, depending on config | Test config matching runtime |
| Database migrations | Only if migrations run on the right DB type | Integration tests with proper DB |
| API gateway/ingress | No if bypassing gateway | Test through gateway/deployed config |
| TLS termination | No if localhost HTTP | Test deployed TLS/edge boundary |
| Load balancer/DNS | No | Smoke/integration on appropriate environment |
| Service mesh authorization | No | Environment-level tests |
| Real downstream behavior | No if using stubs | Separate contracts + selected E2E |
| Production security config | No if test profile bypasses | Security tests/profile parity |
| Distributed consistency | No | Targeted E2E/chaos tests |
| SLA/throughput | Not via contract tests alone | Load/performance tests |

Do not expect a 200 OK provider verification to prove an entire user journey, especially across API gateways, authentication, message brokers, or distributed transactions.

## 11. Designing the provider test database and state

A contract scenario typically has a precondition:

~~~text
Provider state:
  "sku-42 has an active VND price"

Expected:
  GET /api/v1/prices/sku-42
  -> 200 + priceMinor/currency/available
~~~

Provider state should create enough data for the real implementation to produce the response. Example:

~~~java
@State("sku-42 has an active VND price")
void setUpPrice() {
    repository.deleteBySku("sku-42");
    repository.save(
        new PriceEntity(
            "sku-42", 199000L, "VND", true
        )
    );
}
~~~

This is illustrative; entity construction and repository API depend on your project. The state name must match the corresponding contract.

### 11.1. Isolating data across interactions

Provider interactions must not depend on execution order. Each state must:

1. Set up sufficient data for its own interaction.
2. Be rerunnable without accumulating records.
3. Never delete data outside fixture scope.
4. Clean up data after verification if required by framework/lifecycle.
5. Isolate across CI workers if running in parallel.
6. Reset caches and fake downstreams when they affect responses.

If state A seeds a SKU and state B expects that SKU not to exist, state B must explicitly ensure the "absent" precondition rather than relying on incidental cleanup from A.

### 11.2. Critical warning: transactions and HTTP server threads

With `@SpringBootTest(RANDOM_PORT)`, the test method and request handler on the embedded server typically run on **different threads and different transactions**. If you only put `@Transactional` on the test method expecting all database writes during the HTTP request to roll back automatically with the test transaction, that assumption can fail.

Consequences:

- Data seeded by provider state inside an uncommitted transaction may be invisible to server requests.
- Data written by the server in its own transaction may not roll back when the test ends.
- Previous tests leave records behind, causing subsequent tests to pass/fail erratically.

The solution is designing setup/cleanup with commits, explicit transaction boundaries, dedicated databases/isolated schemas, or targeted resets. With MockMvc running on the same thread, transaction behavior can differ, yet you still need to understand actual propagation and test lifecycle.

### 11.3. Use a production-like test database when needed

If the goal is solely checking JSON shape and controller responses, a service mock may suffice for fast tests. If the goal includes SQL mapping, type conversion, or migrations, use repository/database integration tests or provider tests with an appropriate database, such as Testcontainers PostgreSQL when production uses PostgreSQL.

Do not replace the entire database with a mock when the defects you need to catch lie in queries, mappings, constraints, or transactions.

## 12. HTTP behaviors requiring separate tests when changing configuration

Below are real-world cases easily missed if running only in-process or testing only happy paths.

### 12.1. Content negotiation and charset

The provider must align JSON bodies with the content type:

~~~http
Content-Type: application/json
~~~

Some clients strictly validate media types, encoding, or reject HTML error bodies. Verify that actual responses have the exact headers and JSON structure consumers need.

Do not compare raw response strings verbatim solely because JSON key ordering can change without affecting consumers.

### 12.2. Headers and cookies

If consumers rely on `Cache-Control`, `ETag`, `Location`, or `Set-Cookie`, include appropriate expectations in the contract. For cookies, watch attributes like `SameSite`, `HttpOnly`, `Secure`, and path/domain; some are set by the web framework, while others may be modified by a reverse proxy.

MockMvc can observe headers/cookies produced by Spring MVC, though it does not prove a production proxy preserves them unchanged.

### 12.3. Redirects and status codes

A 301/302/307/308 redirect can alter how clients handle methods or bodies. Provider contracts must specify the status consumers actually rely on. Real HTTP mode can check `Location` and HTTP client behavior; disable auto-follow redirects when tests need to assert the raw redirect response.

### 12.4. Authentication and filters

If tests use a profile that bypasses security, real HTTP can still pass even when production requires a token. Similarly, MockMvc with security filters stripped does not protect auth paths.

A useful test set includes:

- Missing credentials → status per policy (usually 401).
- Valid credentials → successful response.
- Unauthorized credentials → 403 when part of the contract.
- Spoofed identity headers from clients are not trusted.
- Error responses do not leak secrets or stack traces.

Never put production bearer tokens into Pact files or contract sources.

### 12.5. CORS, forwarded headers, and gateways

CORS is a browser policy tied to preflight/response headers. An HTTP test against localhost can verify headers emitted by the app if given the right `Origin` and preflight request, yet does not prove production ingress/gateways modify headers properly.

If the application sits behind a gateway in practice, maintain separate tests at the gateway boundary or deployed environment. Never conclude public API routing works solely from direct calls to a backend port.

## 13. Choose mode by risk rather than defaulting to "most real"

A strategy selection matrix:

| Primary goal | Recommended mode | Evidence |
| --- | --- | --- |
| Fast verification of controller mappings/validation | MockMvc web slice | Contract/web-layer behavior with simulated dependencies |
| Verify real service while avoiding sockets | MockMvc full Spring context | Spring MVC + real application logic per test config |
| Verify embedded server and HTTP serialization | Real HTTP + RANDOM_PORT | Network boundary into the provider |
| Verify provider against consumer Pacts | Pact verifier + target per need | Pact-compatible provider behavior |
| Verify Spring Cloud Contract generated tests | Appropriate SCC mode + base test | Provider executes contract source |
| Verify DB mappings/migrations | Integration tests with matching real DB | Persistence behavior |
| Verify gateway/TLS/load balancer | Deployed environment/API gateway tests | Infrastructure boundary |
| Verify business invariants | Unit/domain/integration tests | Calculations and business rules |

Trade-offs:

- MockMvc is usually fast, stable, and pinpoints controller bugs easily.
- Real HTTP costs startup time and test infrastructure, yet additionally observes the server boundary.
- Running full context + test DB can be costlier than switching transport from MockMvc to HTTP.
- Running E2E for every Pact interaction increases coupling and obscures root-cause diagnosis.

Therefore, a mature system can employ **both modes** at two defense layers instead of hunting for one mode to replace everything.

## 14. Choices in CI/CD: run fast while preserving release gates

An illustrative pipeline:

~~~mermaid
flowchart TD
  A["Provider pull request"] --> B["Unit tests + MockMvc quick checks"]
  B --> C["Generated contract tests"]
  C --> D["Real HTTP provider verification"]
  D --> E["Publish result with provider version"]
  E --> F["can-i-deploy for target environment"]
  F --> G{"Compatible?"}
  G -- "No" --> H["Block deployment and investigate"]
  G -- "Yes" --> I["Deploy exact artifact/version"]
  I --> J["Readiness / smoke checks"]
  J --> K["Record deployment after success"]
~~~

### 14.1. Surefire and Failsafe

A common Maven structure:

- Unit tests and some generated MockMvc tests run in `test` via Surefire.
- Provider integration tests needing an embedded server and database can live in `*IT` classes and run via Failsafe in `integration-test` and `verify`.
- `mvn test` does not run Failsafe tests bound to later phases.
- `mvn verify` runs through `integration-test` and `verify` per Maven configuration.

Generated SCC tests might be bound to Surefire in `test` even when using real HTTP. **Transport mode does not automatically dictate lifecycle phase**; plugin executions and class naming decide when tests execute.

A few illustrative commands:

~~~bash
# Fast check
mvn test

# Run through verify for integration tests if Failsafe is configured
mvn verify

# Select a single Failsafe test while debugging
mvn -Dit.test=PricingProviderPactIT verify
~~~

Commands in this article are only examples for learners to apply in projects. They do not need to be executed while authoring this documentation.

### 14.2. Tying results to Pact Broker with the right version

With Pact:

- Consumers publish Pacts with immutable consumer versions.
- Provider verification uses selector policies to verify relevant consumer versions, including deployed/released versions.
- Verification results must be published tagged with the exact provider version tested.
- `can-i-deploy` is queried for the target environment before rollout per policy.
- `record-deployment` is recorded only after application deployment succeeds.

A provider test running real HTTP yet verifying only the latest consumer branch's Pact can still miss older running consumer versions. **Pact selection scope is independent of test mode.**

### 14.3. When is real HTTP mandatory?

Example policy rules:

1. Every provider PR runs unit tests and generated/provider contract tests.
2. For changes to controllers, converters, filters, server configuration, or security, PRs must run real HTTP provider tests.
3. Before release, run real HTTP verification against the full required Pact selector set.
4. Deployed gateway/TLS tests run selectively in appropriate environments.
5. Never allow release solely because a MockMvc suite passed if policy requires real HTTP.

Specific rules should balance risk and actual runtime. There is no universal mandate forcing every project to use EXPLICIT mode for all interactions.

## 15. How to confirm tests are genuinely running over HTTP

Sometimes teams name a class `PriceHttpIT`, yet the test still uses MockMvc and opens no port. Verify using:

| Signal | Meaning |
| --- | --- |
| `RANDOM_PORT` / web server address | Application is instructed to open a server |
| `HttpTestTarget` | Pact verifier uses an HTTP client against host/port |
| REST Assured calling `localhost:port` | HTTP client sends requests to a socket |
| `MockMvcTestTarget` or `RestAssuredMockMvc` | Requests go through MockMvc, no socket needed |
| `WebTestClient.bindToServer` | WebTestClient calls the server over HTTP |
| `WebTestClient.bindToApplicationContext` | WebTestClient tests in-process |
| Generated test source | Direct proof of the request-invoking API |
| Actual test report | Proof tests executed, not merely generated |

Do not guess from mode names. Understand generated source and your toolchain's test runner. If verifying ports, the test runtime can log the local port and target base URL in technical reports/logs, ensuring no secrets are exposed.

## 16. Diagnosing false positives and flaky tests

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| MockMvc passes, real HTTP fails to boot | Embedded server config/port/profile error | Check server startup and RANDOM_PORT |
| MockMvc passes, HTTP returns different status | Different filters, content negotiation, or runtime config | Compare loaded contexts, filters, and headers |
| Both pass, yet production miscalculates prices | Business service is mocked | Run real service with representative test data |
| Generated tests created, yet never executed | Surefire/Failsafe does not recognize classes | Check plugin executions and reports |
| Verification passes with mock target, production fails | Test loads only MVC slice or stubs too high | Expand app/data scope, add real HTTP tests |
| Real HTTP passes, public gateway API fails | Tests bypass gateway/ingress | Test public gateway boundary |
| HTTP tests pass locally, fail in CI over ports | Hardcoded port or job collisions | RANDOM_PORT and dynamic base URL |
| Tests flake between PASS and FAIL on data | Non-idempotent state or uncleaned fixtures | Reset data/caches per test ownership |
| HTTP server cannot see fixtures | Setup uncommitted, different transaction/thread | Review transaction boundaries and datasources |
| Some interactions fail due to timing | Wall clock, timeout, or race | Fixed clock, deterministic fixtures |
| JSON response differs despite valid body object | Different converter/serialization config | Inspect actual HTTP body and media type |
| Pact verifier misses new Pact | Wrong selector/branch/provider name | Review Broker metadata |
| Real HTTP verification passes, Broker matrix lacks entry | Verification result not published with right version | Check publish flags/provider version |
| Security tests pass, production returns 401 | Test profile bypasses security or token policy differs | Security integration tests and config parity |
| Tests only check 200, ignore errors | Contract interactions lack error cases | Add 400/404/401/5xx per consumer behavior |

### 16.1. When a test fails, identify which axis broke

Ask three questions:

1. **Transport:** did the request traverse a real socket and server?
2. **Application scope:** which controllers/filters/services/repositories were loaded or mocked?
3. **Contract/data:** which interaction/matchers and provider state were used?

For example, a `404` can come from a wrong route, missing fixture, security masking a resource, or a Pact path differing from the real endpoint. Separating the three axes stops you from "fixing" things by loosening matchers without addressing the root cause.

## 17. Checklist for designing provider HTTP contract verification

### Scope and mode

- [ ] Clearly recorded the provider boundary under test.
- [ ] Distinguished MockMvc, Pact mock server, real HTTP target, and downstream stubs.
- [ ] Identified the actual transport mode of generated tests.
- [ ] If using WebFlux, did not confuse MockMvc with server-bound WebTestClient.
- [ ] If real HTTP is needed, the app opens RANDOM_PORT and the client calls the right port.
- [ ] If using MockMvc, required filters/converters/security are present in test setup.
- [ ] If business mapping is needed, core services/repositories are not unintentionally mocked.

### Data and stability

- [ ] Provider state prepares enough fixtures for the real implementation to return the response.
- [ ] Fixtures are idempotent, cleaned up, and independent of interaction order.
- [ ] Test database matches the bug classes you want to catch.
- [ ] Accounted for different transactions/threads between test setup and HTTP handler.
- [ ] No uncontrolled random IDs/timestamps inside exact expected values.
- [ ] No shared fixed ports or unisolated data across CI workers.

### Contract and CI

- [ ] Tests check status, content type, body, and headers consumers genuinely rely on.
- [ ] Critical negative/error interactions are included, not just 200.
- [ ] Generator/verifier versions and test mode are explicitly recorded.
- [ ] Generated tests actually run; CI fails if required tests are not discovered.
- [ ] Pact selectors protect relevant consumer versions.
- [ ] Verification results are published with an immutable provider version.
- [ ] Release gate targets the right environment and does not skip real HTTP tests when policy requires them.
- [ ] Never record deployment before rollout succeeds.

## 18. Practical exercise

You have a Pricing Spring Boot API and a Checkout consumer Pact for:

~~~text
GET /api/v1/prices/sku-42
-> 200
-> JSON {sku, priceMinor, currency, available}
~~~

### Part A — Separating transport and application scope

1. Write a controller MockMvc test using `@WebMvcTest` and a mocked service.
2. Write a MockMvc test on the full Spring context using the real service and a test database.
3. Write a real HTTP test using `@SpringBootTest(RANDOM_PORT)` and REST Assured.
4. Introduce a bug where the service miscalculates `priceMinor` from the decimal price; determine which tests catch it and why.
5. Break the route/HTTP server configuration; determine which tests can catch it.
6. Show how MockMvc can still test validation and security when appropriately configured.

### Part B — Generating provider tests

7. Write an SCC Groovy contract for GET price.
8. Configure generated tests to run over MockMvc and identify what the base class must load.
9. Switch to EXPLICIT HTTP mode per your active SCC version.
10. Configure the base test to use random port and the right HTTP client.
11. Inspect generated tests to confirm the request-invoking API changed.
12. Try changing the response to a wrong type or omitting `currency`; determine how generated tests must fail.

### Part C — Pact and CI/CD

13. Create a Pact provider verification using `MockMvcTestTarget` for the MVC boundary.
14. Create a version using `HttpTestTarget` and a RANDOM_PORT server.
15. Seed provider states and clean up; do not let tests depend on order.
16. Verify whether data written through the HTTP handler falls outside test transaction rollback.
17. Design a pipeline running fast tests on PRs and real HTTP tests before release.
18. Publish verification with the right provider version; run `can-i-deploy` for staging.
19. Add a test for a 404 error response and a test for 401/403 authentication.
20. Build a table comparing what was proven by MockMvc, real HTTP, provider verification, and deployed smoke tests.

**Passing criterion:** learners can explain the limits of transport simulation, configure a real HTTP execution path, avoid mistaking real HTTP for full-stack business coverage, and integrate verification results into scope-appropriate quality gates.

## Summary

**Running over real HTTP and simulating HTTP are not strict opposites; they guard different risks.** MockMvc can verify the Spring MVC web layer quickly and deeply—including converters, filters, and security when the test context loads properly. Real HTTP with an embedded server and real client additionally verifies server startup, HTTP transport, and part of runtime configuration, yet still does not cover gateways, TLS, real databases, downstreams, or production topology on its own. With Spring Cloud Contract, inspect whether generated tests use MockMvc or EXPLICIT mode; with Pact JVM, choose `MockMvcTestTarget` or `HttpTestTarget` as needed. Only by combining the right test mode, application scope, isolated data, and CI/Broker verification do you generate trustworthy evidence of provider compatibility.
