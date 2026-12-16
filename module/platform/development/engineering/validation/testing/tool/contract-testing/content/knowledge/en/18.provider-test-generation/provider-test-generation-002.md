# Choosing the Right Test Framework and Test Mode

In Spring Cloud Contract (SCC), declaring an HTTP contract is only the starting point. To verify the producer (provider), the tool must **generate tests using a framework the project can execute** and **send requests through a mechanism compatible with the application's web stack**. A wrong choice can lead to generated tests not being discovered, imports failing to compile, missing MockMvc/WebTestClient objects, requests hitting the wrong port, or tests returning 404 even though the controller works normally.

There are two distinct decisions that must be kept separate: the **test framework** determines the generated class style, annotations, and test runner; the **test mode** determines how the generated test sends HTTP requests to the application. JUnit 5 does not mean MockMvc; Spock does not mean a real HTTP server either. A Spring MVC provider can run JUnit 5 with MockMvc or with a real HTTP server, depending on the verification scope the team needs to protect.

This lesson belongs to the **Provider Test Generation** chapter of the practical Java/Spring contract testing module using Pact, Pact Broker, and Spring Cloud Contract. The lesson focuses on choosing the framework/mode for generated provider verification tests, defining the base test class, identifying dependencies, explaining the difference between web-layer mocking and real HTTP sockets, and building reproducible decisions in Gradle/CI. Version-dependent examples are explicitly marked as illustrative: cross-check the documentation for the exact Spring Cloud Contract, Spring Boot, JDK, and Gradle lines pinned by your project.

## 1. Where does the choice arise in the SCC workflow?

Suppose `orders-api` has the contract:

```http
GET /api/orders/ord-100
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{"id":"ord-100","status":"CONFIRMED"}
```

An SCC DSL file can describe this interaction. The Gradle/Maven plugin reads the contract, generates test source, compiles, and runs the tests against the provider application. The verification mechanism must answer two questions:

1. **Who organizes and runs the tests?** JUnit Jupiter, JUnit 4, Spock, or a framework actually supported by your SCC version.
2. **How are requests routed to the controller/provider?** MockMvc, WebTestClient, HTTP over sockets, or the corresponding JAX-RS mechanism.

```mermaid
flowchart TD
    C["SCC HTTP contract DSL"] --> G["Contract test generator"]
    F["Test framework: JUnit 5 / JUnit 4 / Spock"] --> G
    M["Test mode: MOCKMVC / WEBTESTCLIENT / EXPLICIT / JAXRSCLIENT"] --> G
    G --> T["Generated test source"]
    T --> B["Base test class + provider state"]
    B --> R["Selected request execution target"]
    R --> A["Real provider implementation / Spring context"]
    A --> V["Compare actual response with contract"]
    V --> E["CI report PASS / FAIL"]
```

If the framework is wrong, tests may **not run**. If the mode or target is wrong, tests may **run without verifying the right application**. Both errors invalidate contract verification.

### 1.1. Generated tests are not Pact consumer tests

SCC generates provider tests from DSL. Conversely, in the Pact workflow, consumer tests produce Pact interactions, and the Pact verifier replays them on the provider. Pact JVM also integrates with JUnit 5, but `contracts { testFramework ... testMode ... }` in this lesson is for the **Spring Cloud Contract plugin**, not Pact JVM configuration.

Values like `JUNIT5` or `MOCKMVC` do not replace publishing Pacts/verification results to Pact Broker. These are two tools with different artifact lifecycles.

## 2. Separating the two dimensions: test framework and test mode

| Aspect | Test framework | Test mode |
|---|---|---|
| Core question | Which engine runs the generated tests? | How do generated tests call the provider? |
| Examples | JUnit 5, JUnit 4, Spock if supported | MOCKMVC, WEBTESTCLIENT, EXPLICIT, JAXRSCLIENT |
| Affects | Annotations, lifecycle methods, assertions, runner, reports | Request execution client, network layer, server lifecycle, Spring context |
| Misconfiguration | Tests fail to compile / are not discovered | Requests return 404 / connection refused / missing target |
| Related config | Gradle Test, JUnit Platform, dependency versions | Base class, Spring test context, port, MockMvc/WebTestClient |
| First check | Does JUnit XML contain the generated tests? | Do requests actually reach the right endpoint/stack? |

Common sensible combinations:

- **JUnit 5 + MOCKMVC:** Spring MVC provider, verifying routing and JSON with a Spring test context, without needing an HTTP socket.
- **JUnit 5 + WEBTESTCLIENT:** Spring WebFlux/reactive provider, using a test client tailored to the reactive stack.
- **JUnit 5 + EXPLICIT:** application needs to be started with a real server on a port and verified over HTTP.
- **JUnit 4 + MOCKMVC:** legacy project with a JUnit 4 runner and a compatible SCC version.
- **Spock + supported mode:** Groovy/Spock project with clear conventions.
- **JUnit + JAXRSCLIENT:** JAX-RS provider instead of Spring MVC, if plugin/test libraries support this mode.

Do not pick a combination simply because both names appear in online examples. The SCC version and the provider's actual architecture determine whether the generated tests will be compatible.

## 3. Choosing a framework: JUnit 5 for modern Java/Spring projects

For new Spring Boot applications using Java and Gradle, **JUnit 5 (Jupiter)** is usually the first choice: clear lifecycle annotations, JUnit Platform support in modern build tools, an extension model, and standard CI reporting.

Illustrative configuration in `build.gradle`:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '<spring-boot-version>'
    id 'io.spring.dependency-management' version '<dependency-management-version>'
    id 'org.springframework.cloud.contract' version '<scc-version>'
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.cloud:spring-cloud-starter-contract-verifier'
}

contracts {
    testFramework = 'JUNIT5'
    testMode = 'MOCKMVC'
    baseClassForTests = 'com.example.orders.contract.BaseContractTest'
    contractsDslDir = file('src/test/resources/contracts')
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
```

Version placeholders are used to avoid suggesting an untested Spring Boot/SCC/Gradle combination. `spring-cloud-starter-contract-verifier` must be managed via an appropriate dependency BOM/release train; the plugin version and dependency versions must remain consistent.

### 3.1. What JUnit 5 means

A generated test configured for JUnit 5 typically relies on JUnit Jupiter annotations and runs via JUnit Platform. Key concepts:

| Component | Purpose |
|---|---|
| `@Test` | Marks a standard test method |
| `@BeforeEach` | Initializes before each test/interaction |
| `@ExtendWith` | Integrates extensions |
| JUnit Platform | Launcher/test discovery engine |
| Gradle `useJUnitPlatform()` | Instructs Gradle to run via the platform |
| JUnit XML reports | Evidence that tests actually ran in CI |

Do not select JUnit 5 and keep a base class using only JUnit 4's `@Before`, unless a proven compatibility mechanism is in place. Generated tests might execute without running the fixture/setup as intended.

### 3.2. Why a "green build" might not be enough

If Gradle only compiles main source, or the test task does not use JUnit Platform, a build can pass green even when no generated provider tests run. CI needs to verify:

- Test source is actually generated.
- Generated tests are compiled.
- Contract test cases appear in JUnit reports.
- Test count matches the expected contract selection.
- Each interaction's result is recorded.

**0 generated tests + exit code 0 is not evidence of provider compatibility.**

## 4. When is JUnit 4 still needed?

A legacy Spring/Java repository might use the JUnit 4 runner, `@Before`, and `@RunWith(SpringRunner.class)`. If the pinned Spring Cloud Contract version still supports JUnit 4, choosing this framework can help preserve the status quo during an upgrade.

Illustrative example:

```groovy
contracts {
    testFramework = 'JUNIT'
    testMode = 'MOCKMVC'
    baseClassForTests = 'com.example.legacy.LegacyContractBase'
}
```

The identifier value for JUnit 4 and option names must be checked against your exact SCC version; some DSL lines/docs use different names or vary in support level. Do not treat `JUNIT` as a guaranteed valid value for all versions.

A JUnit 4 base class might use:

```java
@RunWith(SpringRunner.class)
@SpringBootTest
public abstract class LegacyContractBase {

    @Before
    public void setUp() {
        // Prepare request target and fixtures.
    }
}
```

Key points to remember:

- Do not mix `@RunWith` (JUnit 4) with `@ExtendWith` (Jupiter) without a plan.
- The JUnit Vintage engine can run some JUnit 4 tests under JUnit Platform, but it does not automatically solve all generated-source or plugin compatibility issues.
- If the project is upgrading Spring Boot/SCC, verify whether JUnit 4 is still supported by the plugin version before keeping the old choice.
- The test base class must match the framework actually selected by the generator.

**Recommended migration:** migrate test support and the JUnit engine intentionally first, then switch the generator configuration, rather than merely changing the string `JUNIT` to `JUNIT5`.

## 5. When to choose Spock?

Spock fits when a project primarily uses Groovy tests, prefers `given/when/then` structure and data-driven specifications, and has a stable Spock test infrastructure. Choose Spock for generated SCC provider tests only when **the active SCC and Spock/JUnit Platform versions support that combination**.

Directional configuration DSL example:

```groovy
contracts {
    testFramework = 'SPOCK'
    testMode = 'MOCKMVC'
    baseClassForTests = 'com.example.contract.BaseContractSpec'
}
```

Verify that the plugin version supports Spock in the selected mode and corresponding output source directory. Usually Groovy/Spock dependencies and the appropriate test engine are also required. With Spock 2, JUnit Platform acts as the launcher, though that does not mean generated JUnit 5 code and Spock specifications are the same thing.

A conceptual base specification:

```groovy
@SpringBootTest
abstract class BaseContractSpec extends Specification {

    def setup() {
        // Prepare state and request target before each test.
    }
}
```

Do not adopt Spock just because readers like `given/when/then` syntax if the entire provider repository is Java/JUnit 5, lacks a Groovy build pipeline, and CI does not know how to run the Spock engine. Integration overhead can outweigh the benefits.

### 5.1. Comparing frameworks by project criteria

| Criterion | JUnit 5 | JUnit 4 (legacy) | Spock |
|---|---|---|---|
| Modern Java/Spring ecosystem | Suitable | Only under historical constraints | Suitable if the team knows Groovy |
| Test discovery | JUnit Platform | Runner/Vintage depending on setup | Spock engine depending on version |
| Lifecycle | `@BeforeEach` | `@Before` | `setup()` |
| Source language | Java/Kotlin depending on generator | Java | Groovy |
| Build dependencies | Jupiter/Boot test | JUnit 4 + Spring test | Groovy + Spock |
| Upgrade risk | Relatively low if versions are compatible | Depends on legacy support | Must align Groovy, Spock, SCC |
| Choose when | New project or migrating to Jupiter | Cannot migrate immediately | Team/monorepo standardized on Spock |

No framework inherently makes provider verification "closer to production." Request execution scope lies in the **test mode** and Spring test context.

## 6. MOCKMVC test mode: Spring MVC without an HTTP socket

`MOCKMVC` usually fits Spring MVC/Servlet providers when the goal is to verify HTTP mapping, argument binding, validation, serialization, and controller behavior within a Spring context without starting a real HTTP server to accept socket requests.

Conceptual path:

```text
Generated provider test
  -> REST Assured MockMvc integration / MockMvc
  -> Spring MVC DispatcherServlet test infrastructure
  -> Controller + service + configured dependencies
  -> Response checked against contract
```

It can be configured as:

```groovy
contracts {
    testFramework = 'JUNIT5'
    testMode = 'MOCKMVC'
    baseClassForTests = 'com.example.orders.contract.BaseContractTest'
}
```

An illustrative base class for Spring MVC:

```java
package com.example.orders.contract;

import io.restassured.module.mockmvc.RestAssuredMockMvc;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
public abstract class BaseContractTest {

    @Autowired
    private MockMvc mockMvc;

    @BeforeEach
    void configureTarget() {
        RestAssuredMockMvc.mockMvc(mockMvc);
    }
}
```

This example assumes the chosen SCC version's generator uses REST Assured MockMvc integration and the corresponding dependencies are available. Some versions/DSLs may generate code with a different initialization mechanism; inspect the generated source to align the setup. This base class must also set up required provider state/fixtures; injecting MockMvc alone does not guarantee the endpoint returns the right data.

### 6.1. What can MOCKMVC verify?

Typically it helps verify:

- Spring MVC controller mappings.
- Path variable/query parameter/header binding.
- Request bodies and JSON serialization.
- HTTP status and response content type.
- Validation or controller advice if loaded.
- Spring Security filter chain if test config enables the necessary filters.
- Service/business logic and database if the context actually uses them.

Depth depends on context configuration: `@SpringBootTest`, `@WebMvcTest`, mocks, and profiles yield different scopes.

### 6.2. What does MOCKMVC not automatically prove?

It does not automatically prove:

- Real-world HTTP containers handle connections/TLS/proxies properly.
- Reverse proxies or gateways rewrite paths correctly.
- Network timeouts, keep-alive, HTTP/2, or load balancers.
- Exact production deployment configuration.
- External services running for real and remaining compatible.

When these factors are the primary risk, use integration/system tests over real HTTP; consider `EXPLICIT` for provider contract tests if appropriate.

### 6.3. Common MOCKMVC failures

- Missing MockMvc target because the base class did not configure it.
- Generated test calls static REST Assured MockMvc, but setup did not run.
- Base class was not extended by the generator due to wrong `baseClassForTests`.
- `@WebMvcTest` is used, but beans needed by the controller are neither mocked nor imported.
- Security filter produces 401/403 while the contract request lacks auth.
- Provider state did not seed the database, causing 404 instead of 200.

Do not disable filters or relax the contract just to cure wiring errors. Identify which behavior the test is meant to protect.

## 7. WEBTESTCLIENT test mode: suited for reactive WebFlux

Spring WebFlux uses a reactive stack. When a provider is built on WebFlux, `WEBTESTCLIENT` test mode is generally a better fit than MockMvc, provided your SCC version supports it. WebTestClient can bind to an application context or call a running server; how generated tests configure the target depends on the version and base class.

```mermaid
flowchart LR
    T["Generated test"] --> W["WebTestClient-compatible target"]
    W --> C["WebFlux handler / router"]
    C --> S["Reactive service"]
    S --> D["Reactive repository / test dependencies"]
    D --> R["HTTP representation"]
    R --> A["Contract assertions"]
```

Example mode selection:

```groovy
contracts {
    testFramework = 'JUNIT5'
    testMode = 'WEBTESTCLIENT'
    baseClassForTests = 'com.example.catalog.contract.ReactiveBaseContractTest'
}
```

Spring Boot base class skeleton:

```java
package com.example.catalog.contract;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
@AutoConfigureWebTestClient
public abstract class ReactiveBaseContractTest {

    @Autowired
    protected WebTestClient webTestClient;

    // Add initialization required by your SCC version's generated tests.
    // Seed fixtures and set up the WebFlux test target before each interaction.
}
```

**Note:** Injecting `WebTestClient` illustrates the Spring test context; it does not guarantee generated SCC tests automatically use this exact field. Many SCC lines generate tests via a dedicated adapter/test client; inspect imports and target initialization in the generated source to write a matching base class. Do not guess the initialization API from the testMode name.

### 7.1. When is WEBTESTCLIENT a good choice?

- The application uses `spring-boot-starter-webflux` and reactive controllers/functional routes.
- Tests need to go through WebFlux's codec/filter/handler chain.
- The team wants fast HTTP contract verification without external HTTP sockets for every interaction.
- Reactive repositories and provider states have isolated test setup capable of awaiting async operations with clear timeouts.

### 7.2. Characteristic risks

- Choosing MockMvc when the application only has a reactive context.
- Using blocking repositories/mocking incompatible with reactive flows.
- Asynchronous fixture setup not completing before the verifier sends the request.
- Failing to bind WebTestClient properly to the application context or server.
- Test merely creates a client without wiring it to the generator API required by generated source.
- Arbitrarily calling `block()` in production provider code just to simplify tests.

WebFlux does not change the HTTP contract: method, path, query, header, body, and response must still match. It changes how the provider executes and how the test target is constructed.

## 8. EXPLICIT test mode: running HTTP against a real server

`EXPLICIT` fits when generated tests need to call the provider over an HTTP socket or an explicit target mechanism rather than via context-bound MockMvc/WebTestClient. This is often chosen when the team wants verification closer to the deployment environment, needs to observe servlet filters/server configuration, or the provider does not use Spring MVC test infrastructure.

Flow:

```text
Generated JUnit contract test
  -> REST Assured / HTTP client
  -> localhost:<test-port>
  -> Embedded server
  -> Spring filter chain / controller
  -> Business code
  -> HTTP response checked by generated test
```

Illustrative configuration:

```groovy
contracts {
    testFramework = 'JUNIT5'
    testMode = 'EXPLICIT'
    baseClassForTests = 'com.example.orders.contract.RealHttpContractBase'
}
```

With a Spring Boot random-port server, the base class can configure REST Assured:

```java
package com.example.orders.contract;

import io.restassured.RestAssured;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.web.server.LocalServerPort;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
public abstract class RealHttpContractBase {

    @LocalServerPort
    int port;

    @BeforeEach
    void configureHttpTarget() {
        RestAssured.baseURI = "http://localhost";
        RestAssured.port = port;
    }
}
```

**Important regarding versions:** the `LocalServerPort` import in the example above reflects older Spring Boot lines; in newer Spring Boot versions, the annotation package changed, such as `org.springframework.boot.test.web.server.LocalServerPort`. Choose the import matching your Spring Boot version. How the generator uses REST Assured, static defaults, and request specifications also depends on the SCC version; inspect generated tests before finalizing the base class.

### 8.1. What extra protection does EXPLICIT provide?

Compared to in-process MockMvc, a real HTTP server can include:

- TCP socket/listening port and part of web server behavior.
- Request/response serialization through the HTTP client/server.
- Started servlet container or reactive server.
- Actual filter chain and error handling of the test configuration.
- Certain redirect/encoding behaviors that differ from test mocks.

However, if the server is an embedded Boot test context, **EXPLICIT still does not prove production gateways, TLS ingress, load balancers, and real networking**. Do not call this a full end-to-end test merely because requests use a port.

### 8.2. Risks of EXPLICIT

- Server fails to start, leading to connection refused.
- Test target points to the wrong port or wrong base path.
- HTTP server thread has a different transaction boundary from the test thread; `@Transactional` on the test does not automatically roll back request transactions.
- Global `RestAssured.port` gets overwritten by parallel tests.
- Slow server startup, CI flakiness.
- External dependencies are not ready.
- Test context does not resemble production configuration as intended.

For parallel tests, avoid sharing global mutable request configuration across multiple test classes/server ports. Use dedicated request specifications or target-wiring mechanisms supported by the framework to isolate state.

## 9. JAXRSCLIENT: when the provider is not Spring MVC

Some Java services use JAX-RS instead of Spring MVC, such as resource classes following the JAX-RS API. In SCC lines that offer `JAXRSCLIENT` mode, the generator uses an interaction approach suited to the JAX-RS ecosystem.

Do not select `JAXRSCLIENT` simply because the application exposes a REST API. Most Spring MVC providers still fit `MOCKMVC` or `EXPLICIT`; WebFlux should consider `WEBTESTCLIENT`. REST is an interface architecture, whereas JAX-RS/Spring MVC are implementation frameworks.

Verify before choosing this mode:

- The SCC version supports `JAXRSCLIENT` with the desired framework/test runner.
- The provider actually relies on a JAX-RS stack.
- Test dependencies and base class provide the right client/server target.
- Generated source contains imports/invocations the build understands.
- Resource registration and injection match the provider's runtime.

There is no single JAX-RS base class template that works for every JAX-RS runtime. Tailor specifically to Jersey, RESTEasy, or your project's actual stack if supported by the tooling.

## 10. Mode selection matrix by provider stack

| Provider stack / goal | Suggested framework | Suggested mode | Conditions |
|---|---|---|---|
| Modern Spring MVC Boot, fast HTTP mapping verification | JUnit 5 | MOCKMVC | Compatible MockMvc base/test context available |
| Spring MVC, needs requests over embedded HTTP server | JUnit 5 | EXPLICIT | RANDOM_PORT and correct HTTP target |
| Spring WebFlux reactive | JUnit 5 | WEBTESTCLIENT | SCC version supports it + proper base class wiring |
| Spring WebFlux, wants HTTP networking | JUnit 5 | EXPLICIT | Real reactive server, pinned target |
| Legacy Spring MVC/JUnit 4 | JUnit 4 if still supported | MOCKMVC | Compatible plugin/test engine |
| Standardized Groovy + Spock | Spock if still supported | Mode matching stack | Compatible Groovy/Spock engine and generated source |
| JAX-RS service | Framework supported by SCC version | JAXRSCLIENT if available | Proper JAX-RS runtime and base setup |
| Provider deployed as external process/container | JUnit 5 or supported runner | EXPLICIT | Clear URL/port, managed lifecycle |
| No full Spring context needed, simple controller | JUnit 5 | MOCKMVC | Controller slice/standalone target covers needed behavior |

This table is a **starting point**, not a compatibility matrix for every version. Some combinations are conceptually sensible yet unsupported by a given SCC plugin version or require different setup. Builds must be verified using your own project's generated source and test reports.

## 11. Short decision tree

```mermaid
flowchart TD
    A["Which web stack does the provider use?"] --> B{"Spring MVC?"}
    B -->|Yes| C{"Need testing over HTTP socket?"}
    C -->|No| D["MOCKMVC"]
    C -->|Yes| E["EXPLICIT"]
    B -->|No| F{"Spring WebFlux?"}
    F -->|Yes| G{"Need HTTP socket?"}
    G -->|No| H["WEBTESTCLIENT if version supports"]
    G -->|Yes| E
    F -->|No| I{"JAX-RS?"}
    I -->|Yes| J["JAXRSCLIENT if version supports"]
    I -->|No| K["Check custom target / integration approach"]
    D --> L["Choose framework per project: usually JUnit 5"]
    E --> L
    H --> L
    J --> L
    K --> L
```

After picking the mode, choose the framework:

1. Modern Java/Spring project running tests on JUnit Platform: prefer JUnit 5.
2. Legacy repository unable to upgrade yet: keep JUnit 4 if supported by the plugin version.
3. Groovy/Spock repository: use Spock if the combination is supported by SCC and standardized in CI.
4. Change frameworks only with a clear goal; changing frameworks does not fix target mode errors.

## 12. The base test class is the most critical link

Generated provider tests do not create all preconditions automatically. The base class serves to connect generated code to the real application:

- Initializes the Spring application context or target.
- Supplies MockMvc/WebTestClient/HTTP base URL according to the mode.
- Creates data for provider states.
- Configures test security/headers if needed.
- Isolates databases/caches.
- Controls clocks and external dependencies.
- Cleans up fixtures so interactions stay independent.
- Enables generated classes to inherit the proper setup.

A skeleton mismatched with the mode is a common failure cause:

```text
contracts.testMode = EXPLICIT
base class only initializes MockMvc
generated test uses HTTP client on localhost:8080
server was never started
=> connection refused
```

Conversely:

```text
contracts.testMode = MOCKMVC
base class starts RANDOM_PORT server
but does not configure MockMvc target
=> generated test cannot execute expected request
```

**Mode selection and base class design must be the same decision**, not two independent configurations.

### 12.1. One base class or multiple base classes?

A provider may have several contract groups:
- HTTP MVC.
- Reactive HTTP.
- Messaging events.
- Security-specific endpoints.
- Different database fixtures/tenants.

If they genuinely differ, you can use base class mappings or split modules/test suites, depending on SCC version. Do not force all generated tests to extend one base class that simultaneously configures MockMvc, WebTestClient, and starts a real server unnecessarily.

### 12.2. Generated source must confirm which base class is used

Check whether the generated class has:
- Correct `extends BaseContractTest`;
- Correct test annotations/engine;
- Target invocation matching the mode;
- Lifecycle methods in the base class actually running;
- Any tests being skipped or not discovered.

Do not blindly trust variable names in `build.gradle`; the proof lies in generated source and test execution.

## 13. Simple shared contract example across modes

An HTTP contract DSL for an order:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "returns a confirmed order"

    request {
        method GET()
        urlPath("/api/orders/ord-100")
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
            id: "ord-100",
            status: "CONFIRMED",
            amountMinor: 12500
        )
    }
}
```

The contract does not need to change merely because the team migrates from JUnit 4 to JUnit 5 or from MOCKMVC to EXPLICIT, **if the HTTP boundary the consumer depends on has not changed**. What must change is the generated test configuration, target setup, and possibly dependency/test fixture wiring.

### 13.1. Trying the same contract with MOCKMVC

- Generator produces JUnit 5 framework tests.
- Base class sets up MockMvc.
- Provider state seeds order `ord-100`.
- Generated test sends GET via MockMvc.
- Response is matched against the contract.

### 13.2. Trying the same contract with EXPLICIT

- Generator produces JUnit 5 tests sending HTTP requests over sockets.
- Base class starts the server on a random port.
- Database fixtures must be committed/visible to the server thread.
- Generated test calls `http://localhost:<port>/api/orders/ord-100`.
- Real response is matched against the contract.

With the same data, both modes should protect the same HTTP expectation. If mode A passes while mode B fails, investigate differences in application context, transactions, filters, path, port, or external dependencies—**do not rush to edit the contract**.

## 14. Test scope: mock slice, application context, and real HTTP

Choosing the test mode is not enough; Spring test annotations also determine scope.

| Setup | What is usually loaded | Advantage | Risk |
|---|---|---|---|
| MockMvc standalone | Controller and manually registered dependencies | Very fast, focused | May miss filters/advice/configuration |
| `@WebMvcTest` | MVC slice with selected beans | Fast, checks binding | Must mock many services; not full context |
| `@SpringBootTest` + MockMvc | Broader Spring application context | Covers more real wiring | Slower, fixture-dependent |
| `@SpringBootTest` + random port | Embedded server and HTTP requests | Also covers network/server behavior | Requires port and transaction isolation |
| WebFlux test context | Reactive routing/codecs/filter setup | Suits reactive | Needs async setup and proper binding |
| External process/container | Separate runtime | Closer to deployment | Hard to start/cleanup, slow and prone to flakiness |

**There is no automatic equivalence between "MOCKMVC" and "unit test."** MockMvc with `@SpringBootTest` can call real services/repositories. Conversely, EXPLICIT with all downstream services mocked does not automatically become a complete end-to-end test.

### 14.1. Choose by risk instead of maximizing heaviness

If the contract verifies JSON fields, status, validation, and controller routes, MockMvc generally delivers good feedback at low cost. If bugs frequently come from filters, HTTP encoding, server redirects, or deployment wiring, a real HTTP target can be more valuable.

Teams can use two layers:
- Fast contract verification in PRs.
- Integration tests via a real server or pre-release smoke tests for network/container risks.

No need to turn every interaction into a heavy full-stack test without corresponding benefit.

## 15. Spring MVC: a complete selection example

Suppose `catalog-api` uses Spring MVC and JUnit 5, with an isolated test database. The team wants to run many contract tests on every pull request without needing proxy/TLS checks.

Selection:

- Framework: **JUnit 5**.
- Mode: **MOCKMVC**.
- Base class: Spring Boot test context + MockMvc target + fixtures.
- CI: Generated tests and JUnit reports.

Guidance-level `build.gradle` example:

```groovy
contracts {
    testFramework = 'JUNIT5'
    testMode = 'MOCKMVC'
    baseClassForTests = 'com.example.catalog.contract.CatalogBaseContractTest'
    contractsDslDir = file('src/test/resources/contracts')
}
```

Base class:

```java
@SpringBootTest
@AutoConfigureMockMvc
public abstract class CatalogBaseContractTest {

    @Autowired
    private MockMvc mvc;

    @Autowired
    private ProductTestFixture fixture;

    @BeforeEach
    void setUp() {
        fixture.resetAndSeed();
        RestAssuredMockMvc.mockMvc(mvc);
    }
}
```

This skeleton assumes `ProductTestFixture` is defined by the project, corresponding imports are declared, and the plugin uses the REST Assured MockMvc adapter. With `@SpringBootTest` and test transactions, ensure state is set up at the right moment before the request.

### 15.1. When should you switch to EXPLICIT?

Suppose production receives requests via an embedded server with a custom filter whose behavior depends on server-populated request attributes. The MockMvc suite passes, yet smoke tests frequently fail on encoding/redirects. You can add an EXPLICIT suite to verify behavior at the HTTP boundary.

No need to drop MOCKMVC immediately; both suites can complement each other. However, avoid running every interaction in both modes without knowing if the extra coverage justifies the CI cost.

## 16. WebFlux: reactive scenario with asynchronous backend

Suppose `notifications-api` uses WebFlux, reactive repositories, and emits JSON via functional routing.

Usually sensible choices:
- JUnit 5.
- WEBTESTCLIENT if supported by the SCC version.
- Reactive base test class with target setup matching generated source.
- Fixture preparation capable of awaiting completion before verification.

If contract tests must guarantee real HTTP socket handling (e.g., response streaming/transport integration), use EXPLICIT with an embedded reactive server. When choosing WebTestClient bound to the context, remember it does not check all networking behavior; with real HTTP, reliable timeouts and server lifecycles are needed.

### 16.1. Do not "convert WebFlux to MockMvc" to appease the test generator

If an application uses only WebFlux, lacking MVC infrastructure is a sign of choosing the wrong mode. Check SCC WebTestClient version compatibility or choose explicit HTTP tests; do not add Spring MVC just to obtain a MockMvc bean if that alters production architecture.

### 16.2. Streaming and async responses

Certain streaming, SSE, or async response flows do not fit default synchronous generated HTTP contract tests. A contract test might only verify status, headers, and a sample representation; transport/backpressure/timing require separate integration tests. Select the test mode based on behavior actually supported by your SCC version, rather than assuming every WebFlux stream can be verified like a static JSON response.

## 17. Provider state and test data across modes

The framework and mode do not create business state automatically. For contract `GET /api/orders/ord-100`, the base class must ensure the row exists in the `CONFIRMED` state.

Some issues appear differently depending on mode:

| Mode/context | Common state issue | Handling approach |
|---|---|---|
| MOCKMVC, same test context | Fixture not seeded or stale cache | Reset/seed before each interaction |
| MOCKMVC with `@WebMvcTest` | Repository/service not loaded | Mock/import dependencies per desired scope |
| WEBTESTCLIENT | Async seed not finished | Ensure completion before request |
| EXPLICIT RANDOM_PORT | Test transaction uncommitted so server thread cannot see row | Commit setup or use clear database isolation |
| JAX-RS client/server target | Resource/test container not initialized | Manage lifecycle suited to runtime |
| Parallel contract suites | Global fixture IDs or static target overwritten | Dedicated namespace/container/port |

### 17.1. Be careful with `@Transactional` when using an HTTP server

Spring Test rollbacks typically bind to the test thread's transaction. Requests through `RANDOM_PORT` are handled on a different server thread/transaction. If fixtures are inserted in an uncommitted transaction, the server may not see them. If a request writes data, rolling back the test thread will not necessarily delete it.

With EXPLICIT, prefer a dedicated database, explicitly committed reset/seeding, or test fixtures partitioned per run. Do not assume a rollback annotation solves all interactions.

### 17.2. Running in parallel requires isolation outside the framework

JUnit 5 can run in parallel; Spock or other test runners also have concurrency options. However, test framework support for parallelism **does not mean databases, static REST Assured targets, MockMvc global state, or external server ports are safe for parallel execution**.

Before enabling parallel contract verification, isolate:
- Test database/schema or tenant namespace.
- Mock servers and external service stubs.
- Port/target configuration.
- Caches, Redis, message brokers.
- Fixture IDs and cleanup.
- Generated test lifecycle if using shared mutable state.

## 18. Managing Gradle test discovery and generated source

A proper configuration turns contract sources into test sources that Gradle actually runs.

```text
src/test/resources/contracts/
    orders/getOrder.groovy
          |
          v
generateContractTests
          |
          v
build/generated-.../...
          |
          v
compile generated tests
          |
          v
Gradle Test task -> JUnit Platform / legacy runner / Spock engine
          |
          v
JUnit XML reports
```

Output directory names and the task dependency graph depend on the SCC version and Gradle integration. Do not guess output paths; inspect task details and generated source in the actual build.

Reference commands for learners working on projects:

```bash
./gradlew generateContractTests
./gradlew test
```

These are illustrative commands in the lesson, not commands executed while authoring documentation. If a project separates `contractTest` from `test`, ensure generated source is attached to the right source set and reports are collected by CI.

### 18.1. When tests are not discovered

Check sequentially:

1. Is the plugin resolved and applied to the right module?
2. Does `contractsDslDir` point to valid contract files?
3. Does the generation task run/produce source?
4. Does the output source compile with current dependencies?
5. Does `testFramework` match the annotations in generated source?
6. Does Gradle Test have the appropriate engine?
7. Are generated classes excluded by filters/package patterns?
8. Is the base class abstract/wrongly packaged or unloadable?
9. Do test reports show any interactions actually executed?

Do not treat a "no tests found" error as a provider verification PASS. That is a test discovery/evidence failure.

## 19. Same framework, different mode: reading failures by symptom

Suppose JUnit 5 tests are discovered and run, yet the whole suite fails. Do not switch to Spock right away; symptoms tell you to check mode/target.

| Symptom | Common cause | First step |
|---|---|---|
| `No tests found` | Wrong JUnit engine/source set/config | Check generated source and test task |
| `NoClassDefFoundError` related to MockMvc adapter | Missing dependency or version mismatch | Check classpath/testMode |
| `MockMvc is not initialized` | Base class did not set up target | Check `@BeforeEach` and generated extends |
| `WebTestClient bean not found` | Reactive test context unconfigured | Check WebFlux setup and target wiring |
| `Connection refused` | EXPLICIT but server not running/wrong port | Check RANDOM_PORT, baseURI/port |
| HTTP 404 | Context path, route, fixture, wrong target | Compare request path and provider state |
| HTTP 405 | Method does not match route | Check contract and controller mapping |
| HTTP 401/403 | Security filter/tenant/auth setup | Check request headers and test profile |
| Passes alone, fails in parallel | Shared static target or fixture | Disable parallelism then isolate resources |
| Passes MOCKMVC, fails EXPLICIT | Different thread/transaction/network setup | Check fixture visibility, port, and filters |
| Passes EXPLICIT, fails MOCKMVC | MockMvc slice missing config/filter/bean | Check Spring test context |
| CI passes with no contract test results | Tests skipped or excluded | Gate on generated test count |

### 19.1. Distinguishing framework errors from API mismatches

Framework error: test fails to compile, fails discovery, fails to initialize target, or fails to send request.

API mismatch: test sends the right request, yet the provider returns a response not meeting expectations. Only after confirming the request target/fixture are right should you investigate business implementation and the contract.

Do not edit a JSON contract to fix a missing WebTestClient bean error. Do not change the JUnit runner to fix an endpoint returning status 500 due to service logic.

## 20. CI policy: when to run which mode?

A provider CI can be organized into layers:

| Pipeline stage | Framework/mode | Goal |
|---|---|---|
| Fast pull request | JUnit 5 + MOCKMVC (MVC) or WEBTESTCLIENT (WebFlux) | Catch mismatches early, fast feedback |
| Provider build candidate | Same primary mode, all selected contracts | Produce verification evidence for candidate |
| Integration smoke | JUnit 5 + EXPLICIT / HTTP | Verify server configuration/filters/network boundary |
| Pre-release | Risk-based test mix + dependency checks | Determine whether candidate artifact collaborates with consumers |
| Production release gate | Pact Broker `can-i-deploy` if workflow uses Pact | Evaluate relevant versions by environment |

This is an organizational example, not a requirement to run every mode. For SCC, stub artifacts should be created/published per policy after generated provider tests pass; with Pact, verification records and the Broker are a separate evidence path.

### 20.1. Avoiding unnecessary duplication of generated tests

If a contract is already thoroughly tested via MOCKMVC and EXPLICIT only adds a sliver of network confidence, you can keep the main contract suite on MOCKMVC alongside a separate HTTP smoke group. This cuts build time without ignoring known risks.

If a contract genuinely depends on HTTP transfer semantics (such as server-level headers/content negotiation), EXPLICIT can be the primary mode. Decide based on what needs testing, rather than running both just for a higher test count.

### 20.2. Do not publish artifacts without evidence

If generated tests did not run, do not publish stub artifacts as though the provider proved compatibility. CI needs to verify generation, test discovery, execution, result publication, and artifact identity separately.

## 21. Safe process for switching frameworks or test modes

Changing from JUnit 4 to JUnit 5 or MOCKMVC to EXPLICIT is a **test infrastructure change**; you should not simultaneously modify contract expectations merely because you changed mode.

A plan:

1. Pin/verify versions of Spring Boot, SCC plugin, dependency BOM, Java, and Gradle.
2. Record the current generated test count and running interactions.
3. Choose the new framework/mode based on goals.
4. Update dependencies/test engine.
5. Update base class/lifecycle annotations.
6. Update target initialization to match generated source.
7. Configure provider state for the new transaction model.
8. Regenerate tests from the same contract DSL.
9. Verify generated tests are discovered and executed.
10. Classify failures: framework wiring or genuine incompatibility?
11. Check the task graph/test reports and CI gating.
12. Only after evidence stabilizes, remove the old configuration.

### 21.1. Switching modes can expose real bugs

Moving from MOCKMVC to EXPLICIT can surface previously hidden issues:
- Server/servlet filters are fully enabled.
- Redirects/encoding behave differently.
- Transactions between test thread and server thread are not shared.
- Port, context path, or security context differs.
- Side effects outside the test transaction do not roll back.

Do not assume these are false negatives. Investigate each factor and decide whether provider code or test setup needs fixing.

### 21.2. Framework migration is not API migration

Switching JUnit 4 to JUnit 5 does not mean the consumer API contract changed. If request/response expectations must change at the same time, separate the commits and explain why; mixing two goals makes regressions hard to trace.

## 22. Case study: same endpoint, two reasonable choices

Provider `payment-api` in Spring Boot has endpoint:

```http
POST /api/payments/pay-42/confirm
Content-Type: application/json

{"confirmationCode":"ABC123"}

HTTP/1.1 200 OK
Content-Type: application/json

{"paymentId":"pay-42","status":"CONFIRMED"}
```

### 22.1. Option A — JUnit 5 + MOCKMVC

Use when:
- Fast PR feedback is needed.
- Business logic is tested on a Spring context with an isolated test database.
- Starting a server over the network is unnecessary.
- Security filters can be properly configured with MockMvc.

Notes:
- Provider state must create `pay-42`.
- Test security must supply principal/headers if required by the API.
- Do not mock all critical logic just to return a static response matching the contract.

### 22.2. Option B — JUnit 5 + EXPLICIT

Use when:
- Real requests must traverse the servlet container filter chain/network.
- Tests must observe HTTP header/redirect behavior of the embedded server.
- The team already has `RANDOM_PORT` infrastructure and independent fixtures.

Notes:
- Server runs on a random port.
- Test target must use the right port.
- State setup must be committed/visible to the server thread.
- Resource cleanup must avoid races under parallel runs.

### 22.3. Practical decision

If the team primarily fears controller/service changes breaking responses, Option A is usually effective. If you have hit deployment bugs from filters/context paths, Option B or a supplementary HTTP integration suite is valuable. The framework remains JUnit 5 in both; only the **mode and scope** differ.

## 23. Decision-making exercises

### Scenario A — Spring MVC Boot 3, Gradle, Java tests

The team uses Jupiter and needs to run contract tests on every pull request.

**Suggested choice:** JUnit 5 + MOCKMVC. Base class initializes the MockMvc target and fixtures. Use EXPLICIT separately if there are network/server risks to guard.

### Scenario B — Pure reactive WebFlux

No MVC DispatcherServlet; Spring context has functional routes.

**Suggested choice:** JUnit 5 + WEBTESTCLIENT if supported by your SCC version. Do not add Spring MVC just to make the test generator work; if no suitable integration exists, consider EXPLICIT.

### Scenario C — Provider still on legacy JUnit 4

Upgrading the framework would break hundreds of tests; the current sprint only needs contract verification.

**Suggested choice:** keep JUnit 4 if supported by the active plugin version, while planning a migration. Do not use JUnit 5 generated tests if Gradle lacks Jupiter discovery.

### Scenario D — MockMvc passes, real HTTP returns 401

Tests in MockMvc disabled the Spring Security filter chain; the embedded server enables auth.

**Conclusion:** the test scopes are not equivalent, not a wrong JUnit framework choice. Inspect security policy and request contracts; keep proper filters instead of altering expectations to pass.

### Scenario E — RANDOM_PORT verifier cannot see newly seeded order

The base class uses `@Transactional` and inserts data, yet the server thread cannot see the uncommitted transaction.

**Conclusion:** transaction/test isolation issue in EXPLICIT. Commit setup, use a separate database, or adopt an appropriate fixture lifecycle. Do not switch to JUnit 4.

### Scenario F — Gradle green, 0 generated tests

Wrong `contractsDslDir` or generated source is omitted from the executed test task.

**Conclusion:** no evidence exists. Fix generation/discovery and set a gate requiring tests to actually run; do not treat a green build as verification PASS.

### Scenario G — JAX-RS project with resource classes

The provider uses neither Spring MVC nor WebFlux, though the API is HTTP REST.

**Choice:** verify `JAXRSCLIENT` support in your SCC version and runtime configuration. Do not pick MOCKMVC merely because endpoints use JSON.

## 24. Framework and mode selection checklist

- [ ] Clearly identify whether the target is Spring MVC, WebFlux, JAX-RS, or an external HTTP process.
- [ ] Understand the contract scope: HTTP mapping, business behavior, or transport.
- [ ] Choose a framework genuinely supported by your SCC plugin version.
- [ ] Cross-check Spring Boot/SCC/Java/Gradle compatibility.
- [ ] For JUnit 5, ensure the test task uses JUnit Platform and the proper Jupiter engine.
- [ ] For legacy JUnit 4, ensure runner/base class compatibility and keep an upgrade plan.
- [ ] For Spock, ensure Groovy/Spock engine and generated source are supported.
- [ ] Choose MOCKMVC only when the provider has compatible MVC infrastructure.
- [ ] Choose WEBTESTCLIENT when the reactive provider and SCC/test wiring support it.
- [ ] Choose EXPLICIT when a real HTTP server is needed and target/port are fully configured.
- [ ] Choose JAXRSCLIENT only for JAX-RS providers with plugin support.
- [ ] `baseClassForTests` points to a real, extensible class.
- [ ] Lifecycle setup `@BeforeEach`/`@Before`/`setup()` matches the framework.
- [ ] Generated test target initialization matches the mode.
- [ ] Provider state is properly seeded/reset before each interaction.
- [ ] Understand transaction boundaries when using HTTP server threads.
- [ ] Never share global mutable target state across parallel workers.
- [ ] Generated tests are emitted in build output and compile successfully.
- [ ] Gradle actually discovers/runs generated tests; never accept 0 tests as PASS.
- [ ] JUnit reports are archived in CI and reflect the exact interactions.
- [ ] Never edit generated tests manually instead of fixing the DSL/base class.
- [ ] Never relax contracts to paper over MockMvc/WebTestClient/port wiring bugs.
- [ ] Stub publication follows policy only after verification succeeds.
- [ ] Keep SCC generated tests separate from Pact Broker verification evidence.
- [ ] When changing mode/framework, document the impact on test scope and repeatability.

## Conclusion

In Spring Cloud Contract, the **test framework** determines how generated tests are structured and executed; the **test mode** determines how requests enter the provider. For modern Java/Spring, JUnit 5 is usually the convenient choice. Spring MVC generally pairs well with MOCKMVC for fast verification through a Spring test context; WebFlux considers WEBTESTCLIENT; EXPLICIT suits cases requiring a real HTTP server; and JAXRSCLIENT targets JAX-RS providers where supported. JUnit 4 and Spock still have a place in repositories with legacy constraints and compatible versions.

No choice is correct by inspecting a single line in `build.gradle`. You must cross-check generated source, base class, test engine, target setup, provider state, transaction isolation, and JUnit reports. When framework and mode decisions are grounded in the actual stack and risks, provider verification produces reliable evidence for keeping HTTP contracts stable, generating consistent stubs, and supporting CI/CD without increasing flakiness or creating an illusion of coverage.
