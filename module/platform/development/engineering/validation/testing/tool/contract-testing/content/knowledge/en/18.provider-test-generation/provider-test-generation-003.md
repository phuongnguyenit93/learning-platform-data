# Setting Up the Base Class for Generated Tests

When using Spring Cloud Contract, an HTTP contract file can be transformed into a Java test that runs against the provider application. However, the generated code does not automatically know how to boot Spring Boot, which controller to send requests to, how to connect to a test database, or which data to prepare before calling an endpoint. Those responsibilities belong to the **base class for generated tests**.

When the base class is properly configured, all generated tests use a shared, stable environment that is close enough to the real implementation to catch integration bugs. When misconfigured, tests may fail to compile, fail to find the Spring context, call the wrong HTTP port, lack required data, or—more dangerously—verify mocks instead of the real provider.

This lesson belongs to the **Provider Test Generation** chapter in the **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING** module, focusing on practicing contract testing with Java/Spring, Pact, Pact Broker, and Spring Cloud Contract. The goal here is to understand and set up the **base class for Spring Cloud Contract–generated provider tests**, rather than manually rewriting every generated test. Pact-related concepts are contrasted to avoid conflating the two verification mechanisms.

## 1. Operating model: from contract to generated test

Spring Cloud Contract (SCC) typically follows this flow on the provider side:

1. The provider team stores HTTP contracts in Groovy DSL, YAML DSL, or a format supported by the SCC version.
2. The SCC plugin reads contracts from the configured location.
3. The plugin generates Java tests representing the requests and response expectations.
4. **Generated tests extend the base class** provided by the project.
5. The base class initializes the Spring context, HTTP test adapter, and precondition data.
6. Generated tests send requests to the provider implementation and compare the results against the contract.
7. If the tests pass, the pipeline can package/publish stubs for consumer use.

```mermaid
flowchart TD
    A[HTTP contract DSL] --> B[Spring Cloud Contract plugin]
    B --> C[Generated provider tests]
    C --> D[Extends test base class]
    D --> E[Spring context and test HTTP target]
    D --> F[Deterministic fixtures and dependencies]
    E --> G[Real provider endpoint]
    F --> G
    G --> H[Assert status, headers and body]
    B --> I[Generated stubs]
    H --> J[Provider build gate]
    J --> K[Publish versioned stubs]
```

The base class is neither a separate contract nor a replacement for generated tests. It is the **initializer and bridge** between SCC-generated test code and the provider application those tests must invoke.

## 2. Why can't you just write a contract and run tests?

Suppose a provider exposes endpoint:

```http
GET /api/orders/ord-100
Accept: application/json
```

And the expected response:

```json
{
  "id": "ord-100",
  "status": "PAID"
}
```

A contract describing the request and response alone cannot answer:

- Will the HTTP request go to MockMvc, WebTestClient, or a real server?
- Which Spring application gets started?
- From which test profile are the controller/service beans created?
- Why does order `ord-100` exist before the request is sent?
- If the endpoint requires authentication, does the test request carry valid credentials?
- Are external systems like a payment gateway isolated?
- Is the transaction that creates the fixture visible to the HTTP request?
- Do generated tests use JUnit 5 or JUnit 4?
- Can the plugin locate the Java base class by its configured package name?

Some questions belong to build configuration, some to the base class, and some to the test environment. Good design separates their responsibilities rather than stuffing everything into a single annotation or one long setup method.

## 3. Responsibility boundaries of the base class

The base class should handle repetitive, stable setup shared across multiple generated tests.

| Responsibility | Where should it live? | Why? |
|---|---|---|
| Choose JUnit 5 and test mode | SCC build plugin | Determines the kind of test code generated |
| Declare the base class name | SCC build plugin | Ensures generated tests extend the right class |
| Start the Spring Boot context | Base class | Shared environment configuration |
| Attach MockMvc or HTTP port | Base class | Generated tests know where to send requests |
| Prepare default fixtures | Base class or fixture helper | Reproducible test data |
| Set up fake external dependencies | Spring test configuration/extension | Avoids unrelated network dependencies |
| Describe method, path, body, response | Contract DSL | Exact communication commitment |
| Compare response against contract | Generated test | Avoids rewriting assertions manually |
| Build/publish stubs JAR | Build/CI pipeline | Distributes versioned artifacts |
| Enforce deployment gate | CI/CD | Outside the base class's responsibility |

**Principle:** the base class supports **executing** the contract; it must never alter contract **expectations**. If the provider returns a wrongly typed response, do not modify the base class to "force" the body into returning matching JSON while bypassing the real implementation.

## 4. Running example: the Order API provider

Suppose `order-provider` exposes endpoint:

```http
GET /api/orders/ord-100
Accept: application/json
```

When the order exists and is paid, return:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ord-100",
  "status": "PAID"
}
```

If the order is not found, return 404. In this example, the goal is to verify the controller, HTTP mapping, JSON serialization, and real order-reading behavior. We will:

- Write a contract for an existing paid order.
- Configure SCC to generate JUnit 5 tests in MockMvc mode.
- Create class `ContractVerifierBase`.
- Prepare order `ord-100` in fixtures.
- Let the generated test send a request to Spring MVC and assert the result.

Package names, class names, and paths are illustrative. Projects must adjust them according to their actual Spring Boot/SCC versions and build structure.

## 5. Writing the first HTTP contract

A Groovy DSL file can be placed at:

```text
src/test/resources/contracts/orders/get_paid_order.groovy
```

Example:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "An existing paid order can be retrieved"

    request {
        method GET()
        url "/api/orders/ord-100"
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
            status: "PAID"
        )
    }
}
```

The contract specifies a concrete interaction. The plugin will generate a test sending GET to the corresponding path and checking status, content type, and JSON body per configuration/matching rules.

**Note:** the contract file does not create the order in the database. Before the generated test calls the URL, the provider environment must have order `ord-100`. That is why fixtures must be prepared.

### Do not confuse contract source with generated tests

- `get_paid_order.groovy`: reviewed and versioned source.
- Java generated test: tool output, which can vary by plugin version.
- `ContractVerifierBase.java`: project-authored code, usually placed in test sources.
- Stub mappings: artifacts generated from contracts so consumers can simulate the provider.

Do not edit generated Java to fix requests or assertions; edit the contract source. Do not edit generated Java to fix startup; edit the base class or plugin configuration.

## 6. Creating a base class with Spring Boot + MockMvc + JUnit 5

For REST APIs using Spring MVC, a common choice is configuring generated tests with **MOCKMVC**. Tests then do not need to start a real HTTP server on a TCP port. Requests flow through MockMvc into the Spring MVC stack inside the test context.

Example base class:

```java
package com.example.orders.contract;

import io.restassured.module.mockmvc.RestAssuredMockMvc;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest(
    classes = OrderProviderApplication.class
)
@AutoConfigureMockMvc
@ActiveProfiles("contract")
public abstract class ContractVerifierBase {

    @Autowired
    protected MockMvc mockMvc;

    @Autowired
    protected OrderContractFixtures fixtures;

    @BeforeEach
    void setUpContractEnvironment() {
        fixtures.reset();
        fixtures.paidOrder("ord-100");
        RestAssuredMockMvc.mockMvc(mockMvc);
    }
}
```

Meaning:

1. `@SpringBootTest` loads the provider's Spring application context.
2. `@AutoConfigureMockMvc` prepares MockMvc bound to the web application context.
3. `@ActiveProfiles("contract")` selects a preconfigured test profile; it does not create the profile file itself.
4. `@Autowired MockMvc` obtains the adapter to be used by generated tests.
5. The fixture helper resets and creates stable test order data.
6. `RestAssuredMockMvc.mockMvc(mockMvc)` binds the adapter commonly used by generated tests in MOCKMVC mode.
7. JUnit 5 `@BeforeEach` runs before each SCC-generated subclass test.

`OrderProviderApplication` and `OrderContractFixtures` are project-provided classes, not built-in SCC components. If the application is a Spring MVC controller slice rather than a full Spring Boot context, `@WebMvcTest` can be used with appropriate beans/mocks, understanding that evidence scope narrows.

## 7. What should a fixture helper do?

The base class should stay concise. Do not cram hundreds of SQL statements, mock setups, and state mutations into one `@BeforeEach` method. Extract them into a helper whose name expresses business meaning.

Example interface:

```java
public interface OrderContractFixtures {
    void reset();
    void paidOrder(String orderId);
    void unpaidOrder(String orderId);
    void cancelableOrder(String orderId);
}
```

A test implementation can write orders to the test database or fixture adapter. For HTTP requests sent on another thread, setup data must commit before the request executes.

In the base class:

```java
@BeforeEach
void setUpContractEnvironment() {
    fixtures.reset();
    fixtures.paidOrder("ord-100");
    RestAssuredMockMvc.mockMvc(mockMvc);
}
```

Calling `fixtures.reset()` before inserting reduces interference from prior interactions. However, if multiple contracts run in parallel, a global reset may delete another test's data. In that case, isolate via separate databases/schemas, tenant namespaces, or per-test resource IDs.

### When is a single shared fixture insufficient?

If multiple contracts have conflicting states—for example, one test requires order `ord-100` to exist while another requires it not to exist—seeding the same order before every test can break the 404 test.

You can:

- Create distinct fixture IDs per interaction.
- Split generated test groups with dedicated base classes.
- Use a controlled convention-invoked test state preparation endpoint/helper.
- Use test data capable of restoring a clean baseline before each interaction.

Avoid making generated tests depend on execution order. Never assume the GET 200 test runs before GET 404.

## 8. Configuring Maven so generated tests extend the base class

An illustrative Maven plugin configuration:

```xml
<plugin>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-contract-maven-plugin</artifactId>
    <version>4.2.0</version>
    <extensions>true</extensions>
    <configuration>
        <baseClassForTests>
            com.example.orders.contract.ContractVerifierBase
        </baseClassForTests>
        <testFramework>JUNIT5</testFramework>
        <testMode>MOCKMVC</testMode>
    </configuration>
</plugin>
```

Version `4.2.0` is merely an example of an SCC release line; the project must use a version compatible with its actual Spring Boot and dependency management. Option names, configuration shapes, and generated test APIs must be verified against the exact pinned plugin version.

Key points to understand:

- `baseClassForTests`: fully qualified class name that serves as the parent of generated tests.
- `testFramework`: selects the appropriate test framework, here JUnit 5.
- `testMode`: determines whether generated tests use MockMvc, real HTTP, or another supported mode.
- `extensions` or plugin goals/bindings: determines how generation attaches to the Maven lifecycle.

Alongside the plugin, the test classpath must include required dependencies for Spring Boot tests, Spring Cloud Contract verifier, and the Rest Assured MockMvc adapter per your project's dependency graph.

An illustrative set of Maven dependencies:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>

<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-contract-verifier</artifactId>
    <scope>test</scope>
</dependency>
```

Configure consistent dependency versions/BOMs. Do not manually add conflicting versions of JUnit, Rest Assured, and SCC just to patch a temporary compilation error.

## 9. Configuring Gradle: same idea, different DSL

With Gradle, the Spring Cloud Contract plugin also provides configuration specifying the base class. Groovy DSL typically expresses it as:

```groovy
contracts {
    baseClassForTests = 'com.example.orders.contract.ContractVerifierBase'
    testFramework = 'JUNIT5'
    testMode = 'MOCKMVC'
}
```

This is a pattern to explain the concept. Assignment/property syntax and task names may vary across SCC Gradle plugin versions; Kotlin DSL may require different syntax. Consult the documentation for your project's exact plugin version when translating examples into build files.

Ensure that:

- The SCC plugin is applied to the right provider module.
- The contract source directory is correct.
- `ContractVerifierBase` resides in a compiled test source set.
- The generated test source directory is added to test compilation.
- The JUnit 5 test engine is enabled.
- The build executes generated tests rather than merely generating source.
- CI fails if any generated test fails.

**Common mistake:** the test generation task succeeds, yet the test task fails to actually run the generated tests. In that case, a green build is not evidence that the provider satisfies the contract.

## 10. How do generated tests actually extend the base class?

SCC-generated code depends on version and DSL, though conceptually it looks like:

```java
// STRUCTURAL ILLUSTRATION, NOT FIXED PLUGIN OUTPUT
public class GetPaidOrderTest extends ContractVerifierBase {

    @Test
    void validateGetPaidOrder() {
        // Generated request via the configured HTTP test mode.
        // Generated assertions: status, headers, JSON body.
    }
}
```

When the base class is configured properly:

- Spring/JUnit 5 annotations on the parent can be inherited according to framework rules.
- `@BeforeEach` on the parent runs for each test method per the JUnit 5 lifecycle.
- MockMvc is attached before the generated test sends requests.
- Fixtures are already present in the test database/adapter.
- Generated assertions remain intact from the contract source.

**Never manually add `extends ContractVerifierBase` to generated files.** Fix the plugin configuration so the generator gets it right from the start. Rebuilding generated source can overwrite any manual edits.

### What to inspect in generated source

When tests fail to run, verify whether the generated class `extends` the exact fully qualified base class, whether it imports `RestAssured` or `RestAssuredMockMvc`, has test annotations compatible with the JUnit engine, and is compiled in the test source set.

This is a diagnostic step during development; "generated file looks fine" must never substitute for an actual test run.

## 11. How MockMvc works and its limits

MockMvc dispatches requests through the Spring MVC framework inside the JVM, without using a real HTTP socket. This allows:

- Fast tests, with no random TCP port required.
- Testing `@RequestMapping`, `@GetMapping`, path variables, and query parameters.
- Testing validation, exception handlers, and JSON serialization.
- Testing controllers/services in the loaded Spring context.
- Isolating external dependencies with test configuration.

However, MockMvc does not on its own test:

- Production TLS termination or reverse proxies.
- Container networking/service discovery.
- Real runtime HTTP server socket behavior.
- Gateway ingress routing outside the Spring app.
- Load balancers and network policies.

If contracts traverse a gateway or depend on wire-level HTTP behavior, real HTTP mode or dedicated integration tests may be needed.

### Two ways to initialize MockMvc

Using `@AutoConfigureMockMvc`:

```java
@Autowired
MockMvc mockMvc;

@BeforeEach
void setUp() {
    RestAssuredMockMvc.mockMvc(mockMvc);
}
```

Using `WebApplicationContext`, depending on integration version:

```java
@Autowired
WebApplicationContext context;

@BeforeEach
void setUp() {
    RestAssuredMockMvc.webAppContextSetup(context);
}
```

Do not apply both simultaneously. Pick one approach consistent with your Spring Boot version, SCC mode, and context scope.

## 12. Real HTTP mode: when is a different base class needed?

If generated tests are configured to run over real HTTP (commonly called **EXPLICIT** in SCC configuration), the application must listen on a port and the test client must point to the right host/port.

An illustrative base class for this approach:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@ActiveProfiles("contract")
public abstract class HttpContractVerifierBase {

    @LocalServerPort
    int port;

    @BeforeEach
    void configureHttpClient() {
        RestAssured.baseURI = "http://localhost";
        RestAssured.port = port;
    }
}
```

In this mode, SCC-generated code must use a compatible HTTP client, such as Rest Assured for real HTTP. If the generator emits `RestAssuredMockMvc` while the base class only sets `RestAssured.port`, requests may not reach the intended target.

### Choosing mode by goal

| Test mode / invocation | Target | Base setup |
|---|---|---|
| MockMvc | Spring MVC boundary in JVM | `@SpringBootTest` or MVC slice; attach MockMvc |
| Real HTTP | Send socket requests to server | `RANDOM_PORT`; configure host/port |
| WebTestClient | Reactive/WebFlux stack | Create/bind WebTestClient per compatible config |
| JAX-RS client | JAX-RS boundary | Configure JAX-RS application and client accordingly |

Exact test mode names and APIs depend on what your SCC version supports. Do not combine MockMvc setup, reactive mode, and HTTP port configuration in one base class hoping the generator picks the right one.

## 13. Dedicated Spring profile for contract tests

A test profile, such as `contract`, helps isolate the provider verification environment from development or production. It can select:

- A test database or Testcontainers.
- Fake outbound HTTP clients.
- Test topics/queues.
- Test security configuration.
- Disabling scheduled jobs outside contract scope.
- Fixed feature flags.
- Bounded timeouts and log correlation IDs.

The base class only declares:

```java
@ActiveProfiles("contract")
```

The profile must be prepared in project configuration. The annotation does not automatically create a test configuration with appropriate databases/fakes.

### Avoiding developer-environment dependencies

A generated test should not pass only when a developer happens to run PostgreSQL on a fixed port or holds local credentials. Dependencies must be provisioned and configured automatically within the test lifecycle.

With Testcontainers, a test database can start before the Spring context consumes the datasource. If an external service falls outside the boundary under verification, fake/stub it. Never hit production endpoints to obtain test data.

## 14. Setting up data: requests must see fixtures

A common failure: the base class seeds data in `@BeforeEach`, yet the generated HTTP test fails to see that data.

Causes:

1. Fixtures were created in an uncommitted transaction.
2. The provider runs in a different thread/process.
3. Fixtures write to a different database/schema than the application's datasource.
4. Caches hold stale state.
5. Another test just deleted or modified the same record.
6. Fixture ID does not match the literal path in the contract.

### MockMvc and transactions

With MockMvc, requests typically run within the same test process, and many components may share thread/transaction context depending on configuration. Still, never rely on an implicit assumption that every persistence call sees the fixture. Observe actual transaction boundaries and datasource state.

### Real HTTP and transactions

With `RANDOM_PORT`, the server handles requests on another thread. A transaction opened during test setup might not be committed yet, leaving the endpoint unable to see the data. If using `@Transactional` to roll back the whole test, verify whether the fixture and the request's side effects actually share the same transaction; often they do not.

Stable solutions:

- Seed via a helper with explicit transaction commits.
- Use a dedicated test database container/schema.
- Clean up after interactions or recreate data per test.
- Avoid reusing identical IDs during parallel runs.
- Write data matching the version/state described in the contract.

Do not alter a contract to expect an incorrect response just to mask broken fixture setup.

## 15. Multiple contracts with multiple states: avoid overly broad shared data

Suppose the provider has three contracts:

1. GET order `ord-100` returns 200.
2. GET order `ord-404` returns 404.
3. POST /api/orders creates a new order with a specific total.

If the base class seeds every order and payment state before every test, the 404 test might accidentally find unexpected data; the POST test might hit a unique constraint violation.

Three strategies exist:

**A. Independent fixtures by ID:** each contract uses its own ID and a helper cleans up the exact scope.

**B. Group-based base classes:** retrieval contracts and creation contracts have separate setups selected via plugin mapping.

**C. Full test database/namespace reset:** for small suites or isolated containers, accepting higher cost.

Do not let tests depend on execution order; SCC can generate classes/methods and JUnit may run them in a different order when configuration changes.

## 16. One base class or multiple base classes?

A single shared base class works well when all contracts use the same HTTP test mode, Spring context, and fixture strategy.

Multiple base classes make sense when:

- Public API contracts use a different security filter than internal APIs.
- One group uses MockMvc while another uses real HTTP.
- Payment workflow contracts require a specialized fake gateway.
- Provider modules in a multi-module build have distinct Spring contexts.
- A contract group needs specialized fixtures/databases that should not affect others.

SCC provides configuration mechanisms such as `baseClassForTests`, `baseClassMappings`, or `packageWithBaseClasses` in applicable versions to map contracts to base classes. Exact matcher/mapping syntax differs by build plugin and version.

**Design rule:** split base classes along real environment differences; do not create a separate base class for every interaction just to hide broken fixtures.

### Class name and package

If the plugin is configured with:

```text
com.example.orders.contract.ContractVerifierBase
```

then the class must have:

```java
package com.example.orders.contract;

public abstract class ContractVerifierBase {
    // ...
}
```

Package name, casing, and test source location must match. An uncompiled base class or one residing in another module absent from the test classpath will prevent generated tests from compiling.

## 17. Why should the base class be an abstract class?

A base class is usually declared:

```java
public abstract class ContractVerifierBase {
    // shared test configuration
}
```

Benefits:

- Not treated as a standalone test suite to be executed directly.
- Can hold `@BeforeEach` and protected helper methods.
- Generated classes can extend it without recreating all setup.
- Helps the team distinguish test infrastructure code from generator-produced tests.

However, `abstract` **does not automatically fix** how JUnit discovers tests. Whether tests execute also depends on annotations, test engine, generated sources, and build configuration. A non-abstract base class may still work in some cases, though `abstract` states intent more clearly.

Do not place general `@Test` methods inside the base class unless designed to run with every generated subclass; an unintended inherited test may run repeatedly.

## 18. JUnit 5 lifecycle and setup order

With JUnit 5 generated tests, `@BeforeEach` in the superclass runs before `@BeforeEach` in subclasses per the JUnit Jupiter lifecycle. This ensures shared initialization happens before SCC-generated methods.

Example:

```java
public abstract class ContractVerifierBase {

    @BeforeEach
    void commonSetUp() {
        initializeHttpAdapter();
        prepareFixtures();
    }
}
```

If a test subclass or custom nested class also defines setup, verify execution order and method overriding.

Key cautions:

- Do not override a superclass setup method with an identical signature and forget `super` if the framework/lifecycle does not invoke the parent method as intended.
- Do not use shared static mutable state across parallel generated tests.
- Do not store mutable orders/entities in a singleton test bean and mutate them across tests.
- Cleanup must remain safe when a test fails partway through.
- Do not depend on the ordering of generator-produced methods.

Test execution may run in parallel depending on JUnit/CI configuration. If the adapter uses Rest Assured static configuration, take extra care with isolation when multiple tests change port/base URI concurrently.

## 19. Controller slice or full application?

You can create a base class with `@WebMvcTest` instead of `@SpringBootTest`:

```java
@WebMvcTest(OrderController.class)
@AutoConfigureMockMvc
public abstract class OrderControllerContractBase {
    @Autowired MockMvc mockMvc;

    @BeforeEach
    void configureMockMvc() {
        RestAssuredMockMvc.mockMvc(mockMvc);
    }
}
```

With an MVC slice, many beans such as services/repositories are not loaded automatically. Appropriate mocks or test configurations must be supplied. If a mock service returns an exact canned object matching the Pact/contract, the generated test may pass even when the real business implementation fails to produce that data.

### Scope comparison

| Option | Verifies well | Does not automatically verify |
|---|---|---|
| `@WebMvcTest` + mock service | Routes, controller, JSON serialization, validation on the slice | Service logic, repository, outbound integration |
| `@SpringBootTest` + MockMvc | Controller, service, and real beans in the loaded context | HTTP sockets, production proxies/network |
| `@SpringBootTest(RANDOM_PORT)` | Real HTTP server and provider application | External gateway/infrastructure components unless included in tests |

Do not pick an MVC slice solely for speed without recording that it mocks away behavior the consumer relies on. The base class determines the strength of provider contract evidence.

## 20. Protecting security and authentication when running generated tests

If the API requires a Bearer token, session, or role, the base class must prepare the test environment so generated requests actually traverse the appropriate security behavior.

Options include:

- Valid test tokens containing no production secrets.
- Test identity providers/fake JWT decoders at the boundary.
- Intentional test user/authority configurations.
- Spring Security test support for MockMvc.
- Stubbing external OAuth/JWKS endpoints when verifying the security adapter.

**Do not disable all security filters by default** just to make generated tests pass, if consumer contracts include 401/403 behavior or authorization headers.

For example, a contract requiring:

```http
GET /api/orders/ord-100
Authorization: Bearer test-token
```

The base class must have a controlled way for the application to accept the token under the test profile. Merely adding a header to the contract does not guarantee Spring Security processes the token properly.

Also distinguish authentication requirements belonging to the HTTP contract from system-wide security policies. Dedicated integration/security tests are often better suited for verifying scopes, expiry, JWT signatures, or fine-grained permissions.

## 21. Isolating external systems without mocking the endpoint itself

A provider application may depend on databases, Kafka, payment gateways, email services, or fraud scoring. In provider contract verification, keep the components inside the boundary being proven and replace unrelated dependencies with controlled fakes/stubs.

For example:

- Keep the real `OrderController` and `OrderService`.
- Use a test database or Testcontainers for repositories if persistence needs verification.
- Fake outbound payment gateways unrelated to a GET order interaction.
- Disable scheduled background jobs that pollute data.
- Use a fake clock if responses depend on time and contracts need deterministic timestamps.

Diagram:

```mermaid
flowchart LR
    T[Generated contract test] --> M[MockMvc / HTTP target]
    M --> C[Real OrderController]
    C --> S[Real OrderService]
    S --> D[(Isolated test database)]
    S --> O[Outbound port]
    O --> F[Controlled fake dependency]
```

Do not mock the controller to return JSON matching the contract. That only proves the mock works, not that the provider implementation satisfies consumer expectations.

## 22. Common error: base class not found

Compilation errors may resemble:

```text
cannot find symbol: class ContractVerifierBase
```

Common causes:

- Wrong fully qualified name in `baseClassForTests`.
- Mismatched Java package declaration.
- Class placed in `src/main/java` or an inappropriate source set.
- Multi-module build missing a dependency containing the base class.
- Generated tests compiled before the base class is on the test classpath.
- Plugin pulling configuration from a different module.

Investigation steps:

1. Confirm the base class file is in a valid test source root.
2. Compare the fully qualified name against plugin configuration.
3. Inspect generated source to verify `extends` points to the right class.
4. Check the compile classpath of generated tests.
5. In multi-module builds, confirm contract source, provider implementation, and base class belong to the right modules.
6. Re-run generation/build through the pipeline after fixing configuration.

Do not copy the base class into the generated source directory as a "quick fix." Subsequent builds can delete or overwrite that file.

## 23. Common error: generated test runs but HTTP adapter is uninitialized

Symptoms:

- Generated test has no MockMvc instance.
- Null pointer during RestAssuredMockMvc setup.
- Requests never reach the controller.
- HTTP test client points to the wrong default port.
- `Connection refused` when using real HTTP.
- Test mode configuration mismatches the client in generated source.

Diagnose in sequence:

1. Identify which test mode the plugin is using.
2. Open the generated test and inspect the request-invoking API.
3. If using MockMvc, confirm `@AutoConfigureMockMvc` and adapter init ran.
4. If using real HTTP, confirm random port injection and client target configuration.
5. Confirm the Spring application context started successfully.
6. Check controller logs to see if requests reached the endpoint.
7. If request and response occur with a mismatch, investigate contract/implementation.

Do not misfix by configuring both MockMvc and an arbitrary port. Pick the right mode and align the plugin with the base class.

## 24. Common error: passes locally, fails in CI

Some causes are not contract mismatches:

| Symptom | Possible cause | Resolution |
|---|---|---|
| CI cannot find database | Test uses a hardcoded local hostname | Use a provisioned container/test database |
| Random duplicate-key failures | Fixtures not reset or shared IDs | Isolate data, clean up before tests |
| Compiles on one machine, fails on another | Differing JUnit/SCC/dependency versions | Pin versions and manage BOM |
| Local passes, CI gets 401 | Different security config or test token | Configure deterministic test auth |
| Local passes, CI gets 404 | Different context path or route profile | Lock test profile and mappings |
| CI has tests yet zero assertions executed | Generated tests not discovered by test engine | Check task/test inclusion |
| MockMvc misses converters | MVC slice lacks configuration | Use appropriate context, load converters |
| Response date/time differs | Unfixed clock/timezone | Fake clock, timezone policy |
| Provider sees null fixtures | Uncommitted transaction or wrong datasource | Check transactions and datasource |
| Test hangs on external API | Unstubbed dependency, unbounded timeout | Use fakes/stubs, configure timeouts |
| Contract JSON mismatch | Provider actually changed schema | Fix implementation or contract in a controlled way |

CI must report build/test infrastructure errors separately from generated assertion mismatches. Do not equate a missing database error with an API-breaking change.

## 25. Checking dynamic responses and matching rules

Generated tests should not require UUIDs or timestamps to share identical literal values on every run if consumers only rely on type/format.

Example response:

```json
{
  "id": "ord-100",
  "status": "PAID",
  "receiptId": "rcp-48239"
}
```

If `receiptId` changes across runs, the contract DSL can use a regex- or type-based matcher to verify format instead of a fixed value.

Conceptual example in Groovy DSL:

```groovy
response {
    status OK()
    body(
        id: "ord-100",
        status: "PAID",
        receiptId: "rcp-48239"
    )
    bodyMatchers {
        jsonPath('$.receiptId', byRegex('rcp-[0-9]+'))
    }
}
```

The generated verifier checks format according to configured matchers; stubs still get example data to return to consumers. Supported matchers and syntax vary by SCC version, so use your project's exact DSL.

### The base class should not "fix" dynamic responses

Do not hardcode a response object in the base class matching the expected contract verbatim just to turn tests green. If data can validly vary, update matching rules in the contract. If deterministic data is required, seed fixtures or use a fake clock/ID generator. The goal is testing the real provider, not replacing it with fake generated-test fixtures.

## 26. An end-to-end example at the source and test level

Suppose the project uses this structure:

```text
order-provider/
  pom.xml
  src/
    main/
      java/com/example/orders/
        OrderProviderApplication.java
        OrderController.java
        OrderService.java
    test/
      java/com/example/orders/contract/
        ContractVerifierBase.java
        OrderContractFixtures.java
      resources/
        contracts/orders/
          get_paid_order.groovy
```

Execution flow:

1. Developer updates `get_paid_order.groovy` when the API contract needs to change.
2. Build plugin generates `GetPaidOrderTest` or an equivalent class.
3. The generated class extends `ContractVerifierBase`.
4. JUnit 5 starts the test and runs the base class setup.
5. The Spring Boot context holds the real controller/service.
6. MockMvc is bound to RestAssuredMockMvc.
7. Fixtures create order `ord-100`.
8. The generated test executes GET and matches the response.
9. The build reports PASS or specific mismatch details.
10. After provider verification passes, the pipeline can generate/publish the stubs JAR per policy.

```mermaid
sequenceDiagram
    participant CI as Build runner
    participant SCC as SCC generator
    participant JT as JUnit generated test
    participant Base as ContractVerifierBase
    participant App as Spring MVC provider
    CI->>SCC: Read contract DSL
    SCC-->>CI: Generate Java test
    CI->>JT: Run JUnit 5
    JT->>Base: Inherited @BeforeEach
    Base->>Base: Seed fixture and attach MockMvc
    JT->>App: GET /api/orders/ord-100
    App-->>JT: 200 JSON response
    JT-->>CI: Generated assertions PASS/FAIL
```

In practice, the framework manages the lifecycle rather than the generated test calling setup methods directly; the diagram above illustrates logical ordering.

## 27. Combining stub generation with the base class

Spring Cloud Contract can produce both:

- **Provider verification tests**: executed in the provider repository, using the base class to start the app and fixtures.
- **Stub mappings/JAR**: used by consumer repositories through Stub Runner or an equivalent mock HTTP server.

Common point of confusion: **stubs do not need the provider's base class to run**. Consumers download the stubs JAR and Stub Runner starts a mock server from mappings. The base class is a bridge for provider generated tests, not something packaged into stubs for consumer use.

If provider generated tests pass while consumer tests against stubs fail, inspect:

- Is the consumer calling the right stub URL/port?
- Does the stub artifact have the right version/classifier?
- Did the contract source change without republishing stubs?
- Does the consumer's request match the stub mapping?
- Does the stub provide example data matching consumer expectations?

Do not automatically conclude the base class is wrong when stub tests fail; these are two distinct stages.

## 28. Distinguishing SCC generated provider tests from Pact provider verification

Both tools relate to contract testing, yet follow different workflows.

| Aspect | Spring Cloud Contract | Pact |
|---|---|---|
| Common contract source | Contract DSL managed provider-side or at configured source | Consumer generates Pact from consumer tests |
| Creating provider tests | Plugin generates Java tests from DSL | Pact verifier loads Pacts and executes interactions |
| Base class | Generated tests extend configured base class | Provider verification test configures verifier, target, and state handlers |
| State setup | JUnit/Spring fixtures, helpers, or custom methods | Provider states usually use Pact `@State` |
| Distribution | Stubs JAR/artifact repository | Pact Broker, Pact content, verification results |
| Deployment evidence | Generated test results/CI and artifact versioning | Broker Matrix and `can-i-deploy` |

Do not use `@PactBroker` or `PactVerificationContext` as a replacement for SCC's base class mechanism. Conversely, SCC `baseClassForTests` does not automatically configure selectors or verification results for Pact Broker.

A project may use both for clear reasons, but should avoid guarding the same boundary with two conflicting contract sources without a policy.

## 29. When should you avoid putting too much logic in the base class?

A base class thousands of lines long becomes a development bottleneck. Every tweak to shared fixtures can break dozens of generated tests unexpectedly.

Signs it needs splitting:

- `@BeforeEach` calls multiple external HTTP APIs.
- Setup depends on a staging environment.
- Fixtures insert hundreds of records even when each contract uses only a few.
- The base class contains detailed assertions for individual interactions.
- Many shared mutable static variables.
- Catch-all exception handling turns setup errors into fake responses.
- Setup disables security, validation, or serialization to avoid errors.
- All generated tests must run sequentially due to data collisions.

Solution: keep the base class as the **composition root of the test environment**, splitting domain fixture helpers and external stubs into separate configurations. If contract groups genuinely need different environments, use base class mappings rather than adding `if/else` branches keyed by test name.

## 30. Diagnostic guide when generated tests fail

Investigate by layer rather than blindly editing the contract:

1. **Generation:** did the plugin read the contract source? Did it generate tests?
2. **Compilation:** does the generated test `extends` the right base class? Are dependencies sufficient?
3. **Test discovery:** does the JUnit engine run generated methods?
4. **Context startup:** does Spring Boot boot? Are profiles/dependencies right?
5. **HTTP target:** are MockMvc/WebTestClient/RestAssured configured for the right mode?
6. **State setup:** are fixtures present, committed, and hitting the right datasource?
7. **Request routing:** does the endpoint accept the right method/path/headers?
8. **Response comparison:** do status, headers, body, and matchers satisfy the contract?
9. **Result publication:** does CI archive reports and publish stubs when appropriate?

| Symptom | What to check |
|---|---|
| No generated source | Plugin binding, contract path, extension |
| Java compilation error | Base FQCN, dependencies, JUnit version |
| Zero tests executed | Test engine, generated source set, include patterns |
| Null MockMvc | Spring annotations and `@BeforeEach` |
| Connection refused | EXPLICIT port/server lifecycle, not MockMvc |
| HTTP 404 | Route, context path, fixture/ID |
| HTTP 401 | Auth test setup, filters/tokens |
| HTTP 500 | Provider exception, database, or external dependency |
| HTTP 200 but JSON mismatch | DTO/serializer/business behavior or contract matcher |
| Stale stubs | Publish pipeline, artifact coordinates/cache |
| Local PASS, CI FAIL | Profile, time, resource readiness, test isolation |

Only conclude a contract break once tests have valid execution conditions and the mismatch reflects an implementation failing to satisfy agreed expectations.

## 31. Integrating generated tests into CI/CD

A provider CI workflow should follow this order:

1. Check out an immutable source commit.
2. Resolve pinned dependency/plugin versions.
3. Generate contract tests from source DSL.
4. Compile generated test sources alongside the base class.
5. Initialize an isolated test environment.
6. Run generated tests and record reports.
7. Fail the build if generation/compilation/execution fails.
8. Package provider and stubs artifacts with defined versions.
9. Publish stubs only after policy verification passes.
10. Retain source commit, build URL, contract revision, and artifact digest for traceability.

With Maven, the test command is typically:

```bash
./mvnw test
```

With Gradle, you can use:

```bash
./gradlew test
```

These are example commands to help learners understand the pipeline, **not actions executed in this article**. In practice, ensure generation goals/tasks are wired into your tool's lifecycle; otherwise `test` may run without generated contract tests.

CI must report total generated contract tests and executed tests. A green build with zero generated tests does not prove provider compatibility.

## 32. Checklist before finalizing the base class

| Question | Passing criterion |
|---|---|
| Is `menuLevel2` implemented with the right focus? | Base class serves provider generated tests |
| Are contract sources placed in the right location? | SCC plugin loads the right path |
| Is the test framework consistent? | JUnit 5 plugin and engine match |
| Is the test mode consistent? | MOCKMVC/EXPLICIT/WebFlux mode matches adapter |
| Does the base class have the right fully qualified name? | Generated classes extend it and compile |
| Does the Spring context target the right app? | Not running the wrong module/provider |
| Is the test profile independent? | Does not depend on production URLs/credentials |
| Do requests hit the real provider implementation? | Controller/serializer/business path under test remains active |
| Is MockMvc/HTTP client attached? | Setup runs before generated methods |
| Are fixtures reproducible? | Proper reset/namespace/commits in place |
| Do contracts have conflicting states? | Fixture strategy or base mappings present |
| Is security appropriately verified? | Filters not accidentally disabled |
| Is generated source actually executed? | Non-zero test count and reports |
| Are mismatches properly classified? | Test setup distinguished from contract |
| Is stub publication gated? | Artifacts published only per policy |
| Is evidence traceable? | Build run, commit, and contract version clear |

## 33. Summary

**The base class is the bridge between generated provider tests and the provider's test runtime.** In Spring Cloud Contract, the plugin reads the contract DSL and generates tests; build configuration selects the framework/mode and base class name; the base class boots the Spring context, binds MockMvc or an appropriate HTTP client, and prepares fixtures before generated assertions run.

For Java/Spring MVC, a pragmatic pattern is **JUnit 5 + Spring Boot test + `@AutoConfigureMockMvc` + `RestAssuredMockMvc.mockMvc(mockMvc)`**. When real HTTP sockets must be tested, use an EXPLICIT configuration with a server port and matching HTTP client. Data must be isolated, requests must reach the implementation under test, and generated tests must be compiled and executed in CI.

Do not edit generated code by hand, do not mock the endpoint itself to force green tests, do not conflate Pact's provider-state model with SCC's base-class model, and do not treat a stubs JAR as provider verification evidence. Only when the base class, contract source, and build pipeline are properly wired do automatically generated tests yield reliable signals of API compatibility before distributing stubs and deploying providers.
