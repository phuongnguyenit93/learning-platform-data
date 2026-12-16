# Configuring MockMvc and REST Assured in the Base Class

In **Spring Cloud Contract (SCC)**, writing an HTTP contract in Groovy or YAML only answers the question *what interactions must the provider satisfy?*. To verify that Java/Spring code actually fulfills the contract, SCC needs to generate provider tests, initialize a test target, and send requests per the contract. The bridge between **generated tests** and the **Spring application** is typically placed in a **base class** (*base test class*).

Two common choices are **MockMvc paired with REST Assured MockMvc** and **REST Assured over real HTTP**. They are not identical. MockMvc simulates Spring MVC request processing inside the application without opening a network port; REST Assured HTTP sends requests to a web server listening on a real port. Mismatching SCC's `testMode`, the base class, and the web stack causes generated tests to fail compilation, return 404/403, or hit a different target than the one you intend to verify.

This lesson belongs to the **Provider Test Generation** chapter in the practical Java/Spring contract testing track using **Pact, Pact Broker, and Spring Cloud Contract**, spanning interaction verification through stub generation and CI/CD integration. The focus is Spring Cloud Contract–generated provider tests; the end of the lesson also contrasts this mechanism with Pact provider verification to prevent mixing up the two API sets.

After this lesson, you will be able to pick the right test boundary, configure Maven/Gradle appropriately, write `BaseContractTest` for MockMvc and REST Assured, prepare fixtures, diagnose generated test failures, and ensure CI actually runs contract tests.

## 1. The base class is the bridge between contract and implementation

A sample contract:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Read an existing paid order'

    request {
        method GET()
        url '/v1/orders/ORD-42'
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
            orderId: 'ORD-42',
            status: 'PAID',
            totalCents: 125000
        )
    }
}
~~~

This contract does not yet know which controller is running, which port it listens on, which database must hold `ORD-42`, or which client sends the GET request. When the SCC plugin generates provider tests, they must extend the base class to receive the **test context and HTTP target configuration**.

~~~mermaid
flowchart TD
  C["Contract Groovy/YAML"] --> G["SCC Maven/Gradle plugin"]
  G --> T["Generated provider test"]
  B["BaseContractTest"] --> T
  B --> S["Spring test context + fixture"]
  T --> M{"testMode"}
  M -->|"MOCKMVC"| A["REST Assured MockMvc<br/>Spring MVC, no socket opened"]
  M -->|"EXPLICIT / HTTP"| H["REST Assured HTTP<br/>localhost + random port"]
  A --> I["Provider controller / service / serializer"]
  H --> I
  I --> R["Response status + headers + body"]
  R --> V["Assertions from contract"]
~~~

**The base class is provider test code**, not a class written by the consumer. The provider decides how to boot the application and seed data, but must not alter consumer expectations just to make generated tests pass.

### 1.1. Components that must not be confused

| Component | Role |
|---|---|
| Contract DSL | Defines requests/responses, status, headers, body, matchers |
| SCC Maven/Gradle plugin | Converts contracts and generates provider tests/stubs |
| Verifier test dependency | Supplies runtime support libraries for generated tests |
| `baseClassForTests` | Specifies the base class that generated tests extend |
| `testFramework` | Selects JUnit/TestNG as supported by the plugin version |
| `testMode` | Determines the client/target type used by generated tests |
| MockMvc | Executes Spring MVC requests inside test infrastructure |
| REST Assured MockMvc | REST Assured DSL wired to MockMvc instead of HTTP sockets |
| REST Assured HTTP | REST Assured DSL sending requests to a real web server |
| Stub Runner | Consumer-side runner consuming stub artifacts; not a provider test target |

## 2. Choose the test boundary before configuring

The first question is not "which annotation should I add?", but **which components must the test traverse?**

| Criterion | MockMvc + REST Assured MockMvc | REST Assured HTTP + Spring Boot server |
|---|---|---|
| Network socket | Typically opens no HTTP port | Yes, via localhost:port |
| DispatcherServlet / Spring MVC | Yes | Yes if the app uses Spring MVC |
| HTTP server/connector | Does not test real connector | Tests at the launched server level |
| Servlet filters / Spring Security | Can participate if test setup loads them fully | Participates per real app config |
| Serializer / HTTP message converter | Can be verified | Verified through the HTTP server flow |
| Startup time | Usually faster | Can be higher |
| Port collision | No port needed | Needs dynamic port or port management |
| Best suited for | Spring MVC HTTP providers, contracts at MVC boundary | When tests must traverse real HTTP transport |
| Not equivalent to | Does not prove sockets/TLS/proxies/network | Does not automatically prove production gateway/TLS |

A sensible default for a Spring MVC provider is **MockMvc**, when contracts focus on URLs, methods, headers, and JSON responses of the MVC stack. Choose real HTTP if behavior depends on the web server/connector, HTTP filter chain, encoding, or components that in-memory MVC tests cannot fully replicate.

**Spring WebFlux is not Spring MVC**: for reactive controllers, consider `WEBTESTCLIENT` as supported by your SCC version rather than forcing MockMvc into a pure WebFlux app.

## 3. Maven foundation: dependencies and plugin

A provider POM typically requires the test starter, verifier test runtime, and Spring Cloud Contract plugin. Skeleton example:

~~~xml
<dependencies>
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
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-contract-maven-plugin</artifactId>
            <version>${spring-cloud-contract.version}</version>
            <extensions>true</extensions>
            <configuration>
                <contractsDirectory>
                    ${project.basedir}/src/test/resources/contracts
                </contractsDirectory>
                <baseClassForTests>
                    com.acme.orders.contract.BaseContractTest
                </baseClassForTests>
                <testFramework>JUNIT5</testFramework>
                <testMode>MOCKMVC</testMode>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

`spring-cloud-contract.version` is a **property declared by the project and pinned to the Spring Cloud release train compatible with Spring Boot**; it is not an arbitrary version you can pick at random. A BOM can manage dependencies, while the Maven plugin version should be explicitly specified or managed in `pluginManagement`.

### 3.1. Which REST Assured module is on the test classpath?

REST Assured has several modules:

| Module | Purpose |
|---|---|
| `io.rest-assured:rest-assured` | Sends HTTP requests to a server and asserts responses |
| `io.rest-assured:spring-mock-mvc` | Provides `RestAssuredMockMvc` to invoke Spring MockMvc |
| `spring-cloud-starter-contract-verifier` | Supports generated contract verification; transitive dependencies vary by release |

If generated tests import `io.restassured.module.mockmvc.RestAssuredMockMvc` yet compilation fails with "package does not exist," inspect the **dependency tree and SCC/REST Assured versions**. You may need to add `spring-mock-mvc` to test scope per your release's guide. Do not blindly add both modules or attempt to alter imports in generated source.

### 3.2. JUnit 5 must match the generated test framework

When the plugin generates JUnit 5 tests, the base class uses `org.junit.jupiter.api.BeforeEach` / `AfterEach`. Maven Surefire must support JUnit Platform. A base class still using JUnit 4's `org.junit.Before` might compile yet **never run setup** for JUnit Jupiter tests.

Do not simply change `<testFramework>JUNIT5</testFramework>` in the POM while leaving legacy runners/annotations untouched.

## 4. Source structure and generated tests

~~~text
order-service/
├── pom.xml
└── src/
    ├── main/java/com/acme/orders/
    │   ├── OrderServiceApplication.java
    │   ├── api/OrderController.java
    │   └── service/OrderService.java
    └── test/
        ├── java/com/acme/orders/contract/
        │   ├── BaseContractTest.java
        │   └── OrderFixture.java
        └── resources/
            └── contracts/
                └── orders/
                    ├── get-paid-order.groovy
                    └── get-missing-order.groovy
~~~

The plugin places generated test source in Maven/Gradle's output area, such as a **generated-test-sources** directory under `target`; exact location and filenames depend on version/configuration.

**Do not edit generated tests directly.** If target or matchers are wrong, fix the contract, base class, or test configuration, then regenerate. Generated code is a reproducible output.

The base class must:

1. Live in **test sources** so the test compiler can find it.
2. Have a package/full class name matching `baseClassForTests`.
3. Boot the right provider implementation.
4. Configure the right client/target for generated tests.
5. Prepare provider state/fixtures when contracts require data.
6. Never call production or uncontrolled staging environments.

## 5. Option A: MockMvc + REST Assured MockMvc

This is the standard pattern when the provider uses Spring MVC. A JUnit 5 base class:

~~~java
package com.acme.orders.contract;

import io.restassured.module.mockmvc.RestAssuredMockMvc;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureMockMvc
public abstract class BaseContractTest {

    @Autowired
    private MockMvc mockMvc;

    @BeforeEach
    void configureContractClient() {
        RestAssuredMockMvc.mockMvc(mockMvc);
    }

    @AfterEach
    void resetContractClient() {
        RestAssuredMockMvc.reset();
    }
}
~~~

This example uses REST Assured MockMvc APIs present in supported versions; verify signatures against your pinned dependencies. Notable points:

- `@SpringBootTest(webEnvironment = MOCK)` creates a Spring application context for MVC testing without an HTTP socket.
- `@AutoConfigureMockMvc` configures the `MockMvc` bean.
- `RestAssuredMockMvc.mockMvc(mockMvc)` provides the target so generated tests can use the REST Assured MockMvc DSL.
- `@BeforeEach` is invoked by JUnit Jupiter before each generated test extending the base class.
- `reset()` cleans up static configuration after the test; still exercise caution when suites run in parallel.

### 5.1. Why is this not REST Assured HTTP?

Generated tests in `MOCKMVC` mode may use `RestAssuredMockMvc` instead of standard `RestAssured`. The path is:

~~~text
Generated test
  -> REST Assured MockMvc DSL
  -> MockMvc
  -> DispatcherServlet / filters / controller
  -> service / mapper / response
  -> contract assertions
~~~

It **does not send TCP requests to localhost:8080**. If you set `RestAssured.port=8080` in this base class while generated tests use `RestAssuredMockMvc`, configuring the port does not make the target work.

### 5.2. Inject the MockMvc bean or construct it manually?

Prefer injecting `MockMvc` from Spring Test when you need a consistently configured Spring context and filter chain. That lets requests pass through controllers, advice, conversion, and test-registered filters.

Do not assume all filters are automatically tested in every setup: check how `@AutoConfigureMockMvc`, `addFilters`, Security, and custom filters are configured. Never disable filters just to turn contract tests green if consumers rely on authentication/authorization behavior.

## 6. Option B: webAppContextSetup

Another REST Assured MockMvc option is binding directly to `WebApplicationContext`:

~~~java
package com.acme.orders.contract;

import io.restassured.module.mockmvc.RestAssuredMockMvc;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.web.context.WebApplicationContext;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
public abstract class BaseContractTest {

    @Autowired
    private WebApplicationContext webContext;

    @BeforeEach
    void setup() {
        RestAssuredMockMvc.webAppContextSetup(webContext);
    }
}
~~~

This option lets REST Assured MockMvc build/wire the binding from the web application context. When comparing with injecting a preconfigured `MockMvc`, check:

- Are all Spring MVC mappings and controller advice loaded?
- Is the required Spring Security filter chain loaded?
- Is the application context created with the right test profile?
- Are custom MockMvc configs/interceptors applied?
- Do generated tests traverse the same target as REST Assured MockMvc uses?

Both approaches **can serve the same purpose, yet not every configuration is equivalent**. Pick one, verify behavior, and stay consistent across the suite.

## 7. Option C: standaloneSetup for small controller tests

REST Assured MockMvc supports a standalone test target:

~~~java
public abstract class BaseContractTest {

    @BeforeEach
    void setup() {
        OrderController controller = new OrderController(
            new FakeOrderService()
        );

        RestAssuredMockMvc.standaloneSetup(controller);
    }
}
~~~

This example assumes the constructor and fake service are defined by your project. With standalone setup, booting the full Spring Boot context is unnecessary; tests can run faster.

**In return, the verification boundary is narrower.** A standalone controller setup missing real Spring context pieces can miss:

- `@ControllerAdvice` translating exceptions into error bodies.
- Spring Security and HTTP filters.
- Custom message converters/ObjectMapper settings.
- Interceptors, validation, and formatting.
- Bean configuration/feature flags.
- Controller dependencies wired by Spring.

Use standalone when the goal is a small HTTP controller contract and you **actively supply** the required components. If generated tests pass with a fake service while the real provider returns a different body due to a production mapper or advice, the test no longer guards the right boundary. For integration contract testing, many teams choose Spring context + MockMvc to narrow that gap.

## 8. Option D: REST Assured over a real HTTP server

When real HTTP transport is needed, you can use Spring Boot with a random port and REST Assured HTTP. Structural example:

~~~java
package com.acme.orders.contract;

import io.restassured.RestAssured;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
public abstract class BaseContractTest {

    @LocalServerPort
    private int port;

    @BeforeEach
    void configureHttpTarget() {
        RestAssured.baseURI = "http://localhost";
        RestAssured.port = port;
    }

    @AfterEach
    void resetHttpTarget() {
        RestAssured.reset();
    }
}
~~~

Note that `LocalServerPort` in this example uses the package for modern Spring Boot lines; older Boot versions may use a different package. If generated tests use REST Assured HTTP, the static settings above control default host/port; verify the **test mode/DSL actually used by generated code**.

With Spring Cloud Contract, the real HTTP model is typically tied to the `EXPLICIT` option in releases that support it. However, **never infer solely from the mode name**: after generating, inspect imports and how generated tests invoke requests, then check the documentation for your plugin version.

### 8.1. Do not mix both targets in the same base class

If a base class configures both `RestAssuredMockMvc.mockMvc(mockMvc)` and `RestAssured.port` while generated tests only use one API, the leftover part causes confusion. It is cleaner to create separate base classes:

~~~text
MvcContractBase        -> MOCKMVC
HttpContractBase       -> EXPLICIT / REST Assured HTTP
ReactiveContractBase   -> WEBTESTCLIENT
~~~

`baseClassForTests` or base-class mapping configuration must point to the class matching the contract/test mode. Never stuff multiple target types into one large base class merely because they all involve HTTP.

### 8.2. Dynamic ports and parallel CI

`RANDOM_PORT` prevents two jobs from colliding on 8080. When calling a real server, ensure URIs/ports in generated code are not hardcoded. If using a test API gateway or proxy, configure the target explicitly with a test hostname, never calling staging/production.

REST Assured uses some static configuration that can conflict when suites run in parallel inside the same JVM. Consider separate request specifications, runner isolation, or disabling parallelism for suites using static config, depending on generated code capabilities in your current release.

## 9. testMode and baseClassForTests must align

Example in the Maven plugin:

~~~xml
<configuration>
    <contractsDirectory>
        ${project.basedir}/src/test/resources/contracts
    </contractsDirectory>
    <baseClassForTests>
        com.acme.orders.contract.BaseContractTest
    </baseClassForTests>
    <testFramework>JUNIT5</testFramework>
    <testMode>MOCKMVC</testMode>
</configuration>
~~~

Verify configuration across a continuous chain:

| Setting | Question |
|---|---|
| `contractsDirectory` | Is the plugin reading the right contract source? |
| `baseClassForTests` | Are full class name, package, and test source right? |
| `testFramework` | Do generated tests use JUnit Jupiter or another engine? |
| `testMode` | Does generated code invoke RestAssuredMockMvc, RestAssured, or WebTestClient? |
| Test dependencies | Are modules imported by generated code on the test classpath? |
| Spring profile | Does the app use the right test security, serializer, DB, feature flags? |
| Test target | Are controller/application real and the right provider implementation? |

### 9.1. Inspect generated source to confirm

Generated code may look **similar to**:

~~~java
public class GetPaidOrderTest extends BaseContractTest {

    @Test
    void validate_get_paid_order() {
        RestAssuredMockMvc
            .given()
                .header("Accept", "application/json")
            .when()
                .get("/v1/orders/ORD-42")
            .then()
                .statusCode(200);
    }
}
~~~

This is only an illustrative conceptual example, **not exact output across all SCC versions**. Real generated code may include different body/header assertions, imports, and DSLs. When diagnosing, **read the files generated by your own project's plugin** rather than trying to impose a snippet from older documentation.

If the code imports `RestAssuredMockMvc`, it needs a MockMvc target; if it imports `RestAssured`, it needs an HTTP server/port. If the test uses WebTestClient, neither configuration above is the right target.

## 10. The base class must prepare business data

MockMvc or real HTTP only solves **how requests are sent**. A contract may require `GET /v1/orders/ORD-42` to return `PAID`; the base class/test fixture must ensure the application holds the corresponding data.

Example fixture:

~~~java
@Component
class OrderContractFixture {

    private final OrderRepository repository;

    OrderContractFixture(OrderRepository repository) {
        this.repository = repository;
    }

    void ensurePaidOrder() {
        repository.deleteById("ORD-42");

        repository.save(
            new OrderEntity(
                "ORD-42", "PAID", 125000L
            )
        );
    }
}
~~~

The example focuses on the concept; entity/constructor belong to your project's code. **Only use delete/replace by ID in an isolated test database**, never in staging or production.

In the base class:

~~~java
@Autowired
OrderContractFixture fixture;

@BeforeEach
void setupContractData() {
    fixture.ensurePaidOrder();
}
~~~

When using `@BeforeEach` both to set up the target and to set up fixtures, ensure both finish before the request. You can combine them into one method for explicit ordering. If fixtures insert data inside an uncommitted transaction while the HTTP request runs on another thread, the request may **fail to see** the data.

### 10.1. Fixtures must be reproducible

- Never pull real customer data.
- Never rely on orders pre-existing in a shared database.
- Never depend on a previous test having run.
- Reset/seed data per interaction or suite.
- For parallel CI, use separate databases/schemas/containers or namespaces.
- If the database uses migrations, apply the matching schema version.
- For message brokers, avoid publishing real events to production Kafka.

## 11. Handling multiple provider states in SCC

Spring Cloud Contract HTTP DSL allows describing preconditions before calling the provider, yet **you should not assume Pact's provider-state annotations work directly for SCC**.

Example of two situations:

~~~text
GET /v1/orders/ORD-42 -> 200 PAID
GET /v1/orders/ORD-404 -> 404 ORDER_NOT_FOUND
~~~

Fixtures can be structured as:

~~~java
void setupPaidOrder() {
    repository.save(paidOrder("ORD-42"));
}

void setupMissingOrder() {
    repository.deleteById("ORD-404");
}
~~~

In SCC, how generated tests call setup methods depends on the contract DSL (such as `given`/`triggeredBy`/executed method mechanisms, depending on contract type) and plugin version. Read generated source to confirm invoked method names rather than guessing Pact's `@State("...")` will be automatically discovered by SCC.

Another approach for simple HTTP tests is seeding a stable baseline fixture in `@BeforeEach`, including existing orders while ensuring missing orders do not exist. When test cases have side effects, isolate setup per interaction to prevent state leaks.

## 12. What does REST Assured MockMvc actually verify?

REST Assured MockMvc is a **request/assertion DSL** layered over Spring MockMvc. It can verify:

- HTTP method and path.
- Query parameters and request headers.
- Sent JSON/XML bodies.
- Controller routing, validation, and exception mapping.
- Response status, headers, and body.
- Spring MVC serialization using configured converters.

Depending on setup, it **does not necessarily** verify:

- TCP connections, TLS handshakes, or load balancers.
- Embedded Tomcat/Jetty/Undertow connectors.
- Socket-level HTTP client timeouts.
- Gateway/proxy routing outside the app.
- Certain filters/interceptors if standalone setup omits them.
- Production-only conditions like secret stores and service meshes.

Do not call MockMvc verification a "production end-to-end test." It is **contract verification at the MVC boundary**, valuable because it is fast and automates cleanly in CI, though it does not replace integration/smoke tests for anything outside that boundary.

## 13. Spring Security: why do generated tests return 401/403?

Suppose the contract request is:

~~~http
POST /v1/orders
Content-Type: application/json
Authorization: Bearer test-token

{"customerId":"CUS-TEST-91"}
~~~

The provider uses Spring Security. Generated tests receive 401/403 even though the endpoint works when called manually. Possible causes:

1. The test token is not accepted by the test security setup.
2. The filter chain is loaded, yet fake authentication is unconfigured.
3. CSRF protection blocks POST/PUT/PATCH/DELETE.
4. The request omits a header sent by the real consumer.
5. `standaloneSetup` bypasses filters, so local runs pass while CI's Spring context fails.
6. Filter/authorization config differs between test and production profiles.

### 13.1. Keep the security boundary accurate

If the consumer **genuinely must send a bearer token**, the contract should describe its presence/format appropriately without embedding production tokens. In the base class, use a fake test issuer/token validator or safe test security config closely reflecting the behavior under protection.

If security falls outside the interaction's scope, you may deliberately isolate the authentication layer; however, document that boundary rather than silently disabling all filters and claiming the authentication contract is verified.

Do not slap `@WithMockUser` on and assume every HTTP request is authenticated across all setups. How the security context affects MockMvc must align with Spring Security test integration and the actual client path.

### 13.2. 403 is not necessarily a contract bug

Before changing expected status from 201 to 403, check whether **security setup is missing** or the real provider changed behavior. Contracts should never be altered merely to mirror a misconfigured test environment.

## 14. ControllerAdvice and error responses

Contracts do not check only 200/201. An endpoint can return 404, 409, 422, or Problem Details:

~~~groovy
Contract.make {
    request {
        method GET()
        url '/v1/orders/ORD-404'
    }

    response {
        status NOT_FOUND()
        headers {
            contentType('application/problem+json')
        }
        body(
            status: 404,
            code: 'ORDER_NOT_FOUND'
        )
    }
}
~~~

If the app uses `@RestControllerAdvice` or Spring Framework `ProblemDetail`, MockMvc integration tests should pass through the proper **exception handling and serializer**. A standalone setup without configured controller advice may return a different response than production.

Questions to check:

- Is the controller advice loaded by the Spring test context?
- Does the JSON `ObjectMapper` share custom modules/naming strategies?
- Is `Content-Type` `application/problem+json` as contracted?
- Is the error field `code` at the exact JSON path?
- Is the missing order fixture genuinely absent?

A valid error contract can fail due to a wrong test fixture rather than wrong API behavior. Read mismatches in order: **status → header → body path → expected/actual type**.

## 15. @WebMvcTest or @SpringBootTest?

These two test slices serve different goals.

### 15.1. @WebMvcTest

`@WebMvcTest(OrderController.class)` creates a slice focused on Spring MVC. It boots faster than the full application context, though service/repository dependencies usually need mocks/test beans.

Suitable when:

- The controller contract is straightforward.
- You want to verify routing/validation/serialization near the MVC layer.
- Business dependencies are controlled test doubles.
- Proving persistence or service implementation in the same test is unnecessary.

Limitations:

- May not execute full services, JPA, or configuration.
- Security, message converters, and advice may need extra setup.
- If mocks return sample DTOs regardless of input, generated tests may fail to guard real provider behavior.

### 15.2. @SpringBootTest

`@SpringBootTest(webEnvironment=MOCK)` with `@AutoConfigureMockMvc` creates a broader context. It can run real repositories/test databases and real business logic, at the cost of slower startup and needing dependency isolation.

Suitable when the goal is proving **the provider implementation satisfies the contract** across the application's core components.

**No option is universally right.** Decide whether the contract must guard controller/serialization alone or application services/persistence as well. Neither let the suite crawl by booting everything unnecessarily, nor let it pass by mocking away the exact behavior under verification.

## 16. REST Assured: request body, Content-Type, and JSON matchers

A generated test may need to send a JSON request from the contract:

~~~groovy
Contract.make {
    request {
        method POST()
        url '/v1/orders'
        headers {
            contentType(applicationJson())
        }
        body(
            customerId: 'CUS-TEST-91',
            quantity: 2
        )
    }
    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        body(
            orderId: 'ORD-42',
            status: 'CREATED'
        )
    }
}
~~~

If the provider returns:

~~~json
{"orderId": "ORD-42", "status": "CREATED"}
~~~

the test verifies status/headers/body via generated assertions. If the provider returns `{"quantity":"2"}` instead of a JSON number in some response, matchers can catch the type mismatch; yet if the contract uses an overly loose string matcher, the test can let it slip through.

### 16.1. Type matchers and exact values

For dynamic data, consider matchers:

- IDs via string/regex.
- Timestamps via format if the consumer relies on formatting.
- Numbers/ints with exact numeric type if the client performs arithmetic.
- Exact error codes if the consumer branches on them.
- Arrays/objects with proper shape, not turned into JSON-encoded strings.

**The base class does not define matching rules.** It supplies the target and fixtures. Matching expectations belong in the contract DSL; do not modify the base class to force the provider to return a fake static value when business logic requires dynamic values.

## 17. @BeforeEach, @BeforeAll, and JUnit lifecycle

A subtle bug is placing setup in a lifecycle hook that does not execute as expected.

| Hook | Used for | Risk |
|---|---|---|
| `@BeforeAll` | Expensive suite-wide shared resource setup | Does not reset mutable data between interactions |
| `@BeforeEach` | Target setup and fixtures for each generated test | Must be idempotent, matching chosen JUnit engine |
| `@AfterEach` | Resetting REST Assured state and cleaning scoped resources | Must not delete data from concurrent runs |
| `@AfterAll` | Closing test resources/suite cleanup | Might not run if the runner is killed |
| Testcontainers lifecycle | Per-class/suite DB/broker containers | Requires state reset when sharing containers |

In JUnit 5, `@BeforeEach` on a superclass normally executes for generated subclasses. However, if a subclass overrides the method or another test engine is used, behavior can differ. Inspect test reports and generated source to verify.

### 17.1. Static REST Assured configuration and parallel tests

APIs such as `RestAssured.port` and some `RestAssuredMockMvc` settings hold static state. When test class A sets port X and class B sets port Y concurrently in the same JVM, they overwrite each other's settings.

Prefer per-test JVM/process isolation, dedicated config instances, or disabling parallel execution for suites relying on global config. `reset()` helps cleanup, not race conditions when two threads execute simultaneously.

## 18. Databases, Testcontainers, and random ports

Provider tests require controlled data, especially when exercising real services/repositories. Testcontainers skeleton example:

~~~java
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureMockMvc
abstract class BaseContractTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            postgres::getUsername
        );
        registry.add(
            "spring.datasource.password",
            postgres::getPassword
        );
    }
}
~~~

This is an illustrative structure and must be integrated into the actual JUnit/Testcontainers lifecycle; `@DynamicPropertySource` and container startup must match your project's dependencies/versions. Keep fixtures inside test database containers, never using production credentials.

### 18.1. Transaction rollback does not always behave identically

With MockMvc, requests can run inside the MVC test infrastructure without opening real ports, yet transaction boundaries still depend on how tests/contexts/services are implemented. With real HTTP on `RANDOM_PORT`, requests typically run on another server thread; transactions opened by the test thread are **not guaranteed** to apply to the request. Uncommitted fixtures may be invisible, and side effects in the server thread may not roll back.

Commit fixtures explicitly, use dedicated test databases/schemas, and clean up per namespace. Do not treat `@Transactional` on the test class as a universal isolation mechanism across both MockMvc and HTTP.

## 19. MockMvc and REST Assured in Gradle

With Gradle, the idea mirrors Maven: align SCC plugin configuration, dependencies, and base class/test mode. Illustrative dependency snippet:

~~~kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation(
        "org.springframework.cloud:spring-cloud-starter-contract-verifier"
    )
}

tasks.test {
    useJUnitPlatform()
}
~~~

Dependencies must be version-managed alongside the Spring Boot/Spring Cloud release train and SCC Gradle plugin. How `contracts { ... }`, `testMode`, and `baseClassForTests` are declared varies across Groovy/Kotlin DSL plugin versions; consult your release's documentation before copying blocks.

**Pick one primary build workflow**, avoiding having Maven and Gradle generate differing tests from two contract directories without governance. The goal is one consistent contract source.

## 20. Common failures in the base class

| Symptom | Possible cause | What to check |
|---|---|---|
| Generated tests fail to compile | Wrong base class package or dependency mismatch | `baseClassForTests`, imports, test classpath |
| `RestAssuredMockMvc` uninitialized | Missing `@BeforeEach` or wrong JUnit version setup | Lifecycle and base class |
| `MockMvc` bean not found | Missing `@AutoConfigureMockMvc` or wrong context type | MVC test configuration |
| Tests hit `localhost:8080` | Generated code uses REST Assured HTTP instead of MockMvc | `testMode` and generated imports |
| HTTP connection refused | Server not started or wrong port config | `RANDOM_PORT`, `@LocalServerPort` |
| Expected 200, actual 404 | Wrong route, app context path, or fixture | MVC mappings, request path, test state |
| Expected 201, actual 401 | Missing authentication | Spring Security test configuration |
| Expected 201, actual 403 | CSRF or authorization | Security filters, token/test auth |
| JSON mismatch | ObjectMapper/DTO/fixture differs from contract | Body path, type, converter |
| Content-Type mismatch | Produces/converter/advice returns different media type | Response headers |
| Single test passes, full suite fails | Shared data or static REST Assured state | Fixture lifecycle, parallelism |
| Test passes yet real controller fails | `standaloneSetup` uses too many fakes | Boundary under test, Spring context |
| CI runs 0 contract tests | Plugin goal not run or runner skips tests | Build logs, test count, generated source |
| Stub works yet provider test fails | Stub is only a sample; real provider non-compliant | Generated assertions and provider logs |
| Passes locally, fails in CI | Different version, profile, database, or JDK | Toolchain, config snapshot, reports |

### 20.1. Reading errors by layer

Do not immediately change the contract upon seeing "test failed." Classify by layer:

1. **Generation** — contract not discovered or converter error.
2. **Compilation** — wrong imports/annotations/base class.
3. **Spring startup** — beans, profiles, migrations, security, or dependencies.
4. **Target** — MockMvc unset, wrong port, or server not ready.
5. **State/fixture** — required data missing.
6. **HTTP behavior** — routing, auth, request validation.
7. **Matching** — status, headers, body, JSON types/paths.
8. **Publication** — stub/test reports or artifacts not published with the right version.

Classifying the error layer avoids "fixing" matchers to mask a configuration bug.

## 21. Walkthrough: handling an unexpected 404

Given a contract expecting:

~~~http
GET /v1/orders/ORD-42
Accept: application/json
~~~

Expected response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
~~~

Yet the generated test receives 404.

How to investigate:

1. Open the generated test to confirm the exact method and path sent.
2. Determine whether generated code uses `RestAssuredMockMvc` or `RestAssured`.
3. If MockMvc, check controller mappings and configured `MockMvc`.
4. If HTTP, check random port, base URI, and context path.
5. Check whether the request passed through Security/filters.
6. Verify fixture `ORD-42` was created and is visible to the request thread.
7. Read the response body to distinguish a route 404 from a business "order not found."
8. Verify whether the contract describes the exact API the consumer needs.
9. Re-run the generated test after fixing target or fixture.
10. Archive reports/logs and verify not just the single test but the full suite passes.

**A 404 from a missing fixture and a 404 from a nonexistent route are two different errors.** Status alone cannot distinguish them. Provider state logs, mappings, and response bodies pinpoint the cause.

## 22. Combining SCC generated tests with Pact

Spring Cloud Contract and Pact both protect interactions yet use **different test engines**.

| Item | Spring Cloud Contract | Pact JVM |
|---|---|---|
| Contract source | Groovy/YAML DSL or contract artifact | Pact consumer test generates Pact JSON |
| Provider test | Plugin generates tests extending a base class | Pact verifier reads Pact artifact |
| Target setup | `testMode` + MockMvc/REST Assured base class | `PactVerificationContext` + `HttpTestTarget` or other target |
| Test fixtures | Base class or applicable contract DSL hook | `@State` provider state handlers |
| Stubs | SCC plugin generates mappings, Stub Runner loads them | Pact mock server in consumer tests |
| Contract registry | Maven repository/contract repo per workflow | Pact Broker |
| Deployment gate | Custom CI policy | Pact Broker Matrix and `can-i-deploy` |

A typical Pact provider test uses:

~~~java
@BeforeEach
void setupPactTarget(PactVerificationContext context) {
    context.setTarget(new HttpTestTarget("localhost", port));
}
~~~

This snippet only illustrates Pact's API; **do not drop it into an SCC-generated-test base class expecting SCC to use `PactVerificationContext`**. Conversely, `RestAssuredMockMvc.mockMvc(mockMvc)` does not configure the Pact verifier's target.

If an organization runs both types of contract tests, separate test classes and evidence artifacts, avoiding conflating `ProviderPactTest` with SCC's `BaseContractTest`.

## 23. CI/CD: confirming tests are actually generated and run

A minimal provider pipeline follows this logic:

~~~mermaid
flowchart TD
  A["Checkout immutable commit"] --> B["Resolve JDK + Spring/SCC versions"]
  B --> C["Convert contract"]
  C --> D["Generate provider tests"]
  D --> E["Compile test sources"]
  E --> F["Start Spring test context"]
  F --> G["Setup MockMvc/REST Assured target"]
  G --> H["Prepare fixtures"]
  H --> I["Run generated tests"]
  I --> J{"Tests pass?"}
  J -->|"No"| K["Fail build + archive reports/logs"]
  J -->|"Yes"| L["Package provider/stubs"]
  L --> M["Publish exact artifact version"]
~~~

Example run command in documentation (not executed while authoring this lesson):

~~~bash
./mvnw -B clean verify
~~~

Do not rely solely on exit code. CI must confirm:

- The plugin found the expected contracts.
- Generated test sources were emitted and compiled.
- Surefire/Failsafe actually executed tests (not `Tests run: 0`).
- Tests were not skipped via `-DskipTests` or another profile.
- Logs show the active Spring profile/test mode.
- Reports are uploaded even when tests fail.
- Stub artifacts and provider builds both trace back to the contract revision and commit.
- Test data, secrets, and databases/brokers are isolated.

### 23.1. Useful evidence when failing

~~~text
service: order-service
provider-commit: <full-sha>
scc-plugin-version: <pinned-version>
test-mode: MOCKMVC
test-framework: JUNIT5
base-class: com.acme.orders.contract.BaseContractTest
generated-test: GetPaidOrderTest
contract: orders/get-paid-order.groovy
spring-profile: contract-test
failed-interaction: GET /v1/orders/ORD-42
expected-status: 200
actual-status: 404
~~~

Only store synthetic data, never production tokens/PII. Keep generated tests, Surefire reports, and logs tied to the exact build version for reproducibility.

## 24. Practical exercises

### Exercise A — Configuring MockMvc

Suppose the provider is a Spring MVC application; the team has contracts for GET paid order and POST create order.

Requirements:

1. Configure the SCC Maven plugin with `testFramework=JUNIT5`, `testMode=MOCKMVC`.
2. Set `baseClassForTests` to the right package.
3. Write a base class with `@SpringBootTest(webEnvironment=MOCK)` and `@AutoConfigureMockMvc`.
4. Inject `MockMvc` and call `RestAssuredMockMvc.mockMvc(mockMvc)` inside `@BeforeEach`.
5. Prepare the paid-order fixture in an isolated test database.
6. Add a 404 error interaction and verify `@RestControllerAdvice`.
7. Inspect generated sources to confirm imports/target.
8. Confirm test reports show the right count of generated tests.

Question: if setup uses JUnit 4's `@Before` while generated tests use JUnit 5, what can happen? **Target setup may not run**, leaving REST Assured MockMvc unconfigured.

### Exercise B — Switching to real HTTP

The provider needs to test a real web server instead of in-memory MVC. Do the following:

1. Pick the HTTP SCC test mode supported by your release (typically `EXPLICIT`).
2. Start `SpringBootTest.WebEnvironment.RANDOM_PORT`.
3. Inject `@LocalServerPort` and configure REST Assured baseURI/port.
4. Confirm generated code uses the right REST Assured HTTP API.
5. Verify fixtures are committed and readable by server request threads.
6. Ensure parallel suites do not overwrite static REST Assured settings.
7. Compare runtime and test scope against MockMvc.

### Exercise C — 403 from Spring Security

A generated POST test returns 403 while the contract expects 201.

Diagnose in order:

- Does the app use Spring Security?
- Does `@AutoConfigureMockMvc` load filters?
- Does the test request carry a valid auth header/token?
- Does CSRF require a token for POST?
- If using standalone setup, did tests accidentally bypass security?
- Can a safe test security fixture be created instead of disabling security?

Never change the expected status to 403 before confirming whether the contract is right or wrong.

## 25. Checklist before merging the base class

- [ ] Test boundary identified: in-memory MVC, real HTTP, or WebFlux.
- [ ] `testMode` matches the target API used by generated code.
- [ ] Plugin/verifier/REST Assured dependencies are compatible with Spring Boot/JDK.
- [ ] `baseClassForTests` points to the exact class in test sources.
- [ ] JUnit 5 `@BeforeEach`/`@AfterEach` align with the generated framework.
- [ ] With MOCKMVC, `MockMvc` is configured and registered into `RestAssuredMockMvc`.
- [ ] If using `webAppContextSetup`, MVC filters/advice/security have been checked.
- [ ] If using `standaloneSetup`, limits of fake dependencies are documented.
- [ ] With real HTTP, server runs on a random port and REST Assured calls the right port.
- [ ] Do not mix HTTP port config with MockMvc without explicit intent.
- [ ] Spring profile and message converters match the test environment.
- [ ] Security/CSRF test setup does not mask contract behavior under protection.
- [ ] Provider fixtures are seeded independently and repeatably.
- [ ] Never use staging/production DBs, tokens, or message brokers.
- [ ] Transaction/test thread and server thread are handled properly.
- [ ] Static REST Assured state causes no races during parallel execution.
- [ ] Generated tests compile and actually run, without `Tests run: 0`.
- [ ] Happy paths, error statuses, headers, and bodies are all tested.
- [ ] Never manually edit generated tests.
- [ ] Stub artifacts are generated from the exact contract revision.
- [ ] CI archives reports/logs and provenance even when builds fail.

## 26. Version-specific references

- [Spring Cloud Contract — Producer side](https://docs.spring.io/spring-cloud-contract/reference/producer.html)
- [Spring Cloud Contract — Maven plugin](https://docs.spring.io/spring-cloud-contract/reference/project-features-maven.html)
- [Spring Cloud Contract — Contract DSL](https://docs.spring.io/spring-cloud-contract/reference/project-features-contract.html)
- [Spring Boot — Testing](https://docs.spring.io/spring-boot/reference/testing/)
- [Spring Framework — Spring MVC Test Framework](https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-framework.html)
- [REST Assured — Documentation](https://rest-assured.io/)
- [Pact JVM — Provider JUnit 5](https://docs.pact.io/implementation_guides/jvm/provider/junit5)

`testMode` names, source generation style, matcher types, and package locations can change across Spring Cloud Contract releases. When applying examples, cross-check your project's exact **Spring Boot, Spring Cloud Contract, JUnit, and REST Assured versions** rather than mixing snippets from different tutorials.

---

**Conclusion:** The base class is the bridge between **generated provider tests** and the Spring implementation. With Spring MVC, `RestAssuredMockMvc.mockMvc(mockMvc)` or `webAppContextSetup` lets generated tests verify controllers, converters, status, headers, and bodies without opening an HTTP socket; with REST Assured HTTP, you need a real server, dynamic port, and matching test mode. Reliable configuration aligns `testMode`, `testFramework`, `baseClassForTests`, and dependencies, while preparing isolated fixtures, guarding security boundaries, and reading generated tests to verify the actual target. Only when generated tests run and pass against real provider code does CI gain useful contract verification evidence to release Java/Spring services safely.
