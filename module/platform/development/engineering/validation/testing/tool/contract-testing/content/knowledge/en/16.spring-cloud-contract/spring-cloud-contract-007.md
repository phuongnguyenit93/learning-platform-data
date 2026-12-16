# Role of Contract Verifier and Test Dependencies

In Spring Cloud Contract, a contract file describes how an application communicates externally. Yet **a contract file does not execute itself and does not by itself prove that the provider fulfills its commitment**. The component that turns contracts into executable tests is **Contract Verifier**. It reads contracts, generates provider tests, and integrates those tests into the build lifecycle to verify the real application.

For results to be meaningful, the project must declare the right **test dependencies**: test-generation plugin, verifier library, test framework, Spring context, HTTP test client or message test support, and a base test class providing the execution environment. Missing a dependency, using the wrong scope, or pairing incompatible versions can prevent tests from generating, compiling, booting the application, or running through an adapter matching production.

This lesson explains the role of Contract Verifier, distinguishes the plugin from the test runtime library, maps out the dependency graph in Java/Spring, illustrates Maven and Gradle configurations, and shows how to diagnose failures from generation through execution. Content focuses on provider-side contract testing in **Spring Cloud Contract** and its relationship with Pact, Pact Broker, and Stub Runner in contract testing workflows.

## 1. What problem does Contract Verifier solve?

Suppose `order-service` exposes an API to create orders. The contract requires:

- Request is `POST /api/orders`.
- Body contains `customerId` and a list of `items`.
- When valid, the provider returns `201 Created`.
- Response contains `orderId` and status `CREATED`.

A contract file can describe this requirement in DSL. Yet merely storing that file in Git makes it **a specification**, not evidence that the application's Spring MVC controller, serialization, validation, and routing satisfy the specification.

Contract Verifier bridges that gap:

1. Reads contracts managed by the project.
2. Converts each contract into a provider test case.
3. Attaches tests to the project's base class/test configuration.
4. Sends requests or triggers messages per the contract.
5. Receives results from the application running in the test context.
6. Matches status, headers, body, or message against expectations.
7. Fails the build when the provider violates the contract, per test configuration.

```mermaid
flowchart TD
    A["Contract DSL in repository"]
    B["Spring Cloud Contract plugin"]
    C["Contract Verifier generates provider tests"]
    D["Generated test sources"]
    E["JUnit/Spring test runtime"]
    F["Provider application in test context"]
    G["Actual HTTP/message"]
    H{"Matches contract?"}
    I["Build PASS"]
    J["Build FAIL"]
    A --> B --> C --> D --> E --> F --> G --> H
    H -->|Yes| I
    H -->|No| J
```

Key point: **Contract Verifier is not a mock provider replacing the real application**. It generates tests that send requests to the provider's implementation. If tests only call a mock constructed by the test itself, results do not prove the real controller or message producer obeys the contract.

## 2. Contract Verifier, plugin, and test framework are three distinct roles

Spring Cloud Contract artifact names can cause confusion because they all appear in the build configuration. Separate them:

| Component | Role | When used |
|---|---|---|
| Spring Cloud Contract Maven/Gradle plugin | Finds contracts, generates test sources, builds stub artifacts per config | Build/generate phase |
| Contract Verifier test library | Provides APIs and assertions used by generated tests | Test compile/runtime |
| JUnit Platform/Jupiter or matching test runner | Discovers and executes test methods | Test execution |
| Spring Boot Test / Spring Test | Boots application context, web environment, dependency injection | Test execution |
| RestAssured MockMvc or HTTP test client | Sends requests and checks HTTP responses via chosen adapter | Test execution |
| Provider base class | Supplies shared setup for generated tests | Test execution |
| Message test support | Triggers and inspects message contracts if project uses messaging | Test execution |

The plugin and verifier library do not replace each other:

- The plugin knows **how to generate test code** from contracts.
- The verifier library supplies **the classes/methods needed by the generated test code**.
- JUnit and Spring test runtime provide **the environment to run that code**.
- The base class connects generated tests to **the real provider application and adapter**.

A setup that adds only the plugin without the test dependency can generate sources yet fail compilation. Conversely, adding only the verifier library without configuring the plugin/generation does not automatically create provider tests from contract files.

## 3. Test generation and execution lifecycle

A provider build typically has these stages:

```mermaid
flowchart LR
    A["src/test/resources/contracts"]
    B["Generate contract tests"]
    C["generated test sources"]
    D["testCompile"]
    E["test runtime"]
    F["JUnit report"]
    G["Build result"]
    A --> B --> C --> D --> E --> F --> G
```

### Stage 1 — Contract source

Teams maintain contracts in the plugin-configured directory, typically under test resources. Contracts can be written in Groovy DSL or YAML depending on version/configuration.

Illustrative layout:

```text
src/
  main/
    java/
      com/example/orders/
  test/
    java/
      com/example/orders/contract/
        ContractVerifierBase.java
    resources/
      contracts/
        create-order.groovy
        find-order.groovy
```

This is a provider-side Spring Cloud Contract source directory. Do not confuse this contracts directory with Pact JSON directories managed by Pact Broker.

### Stage 2 — Generate

The plugin reads contracts and generates test methods. Exact class names, packages, source directories, and generated code structures depend on plugin version and configuration.

Generated files are **generated sources**; never edit them manually because the next build can regenerate them. Edit the contracts or base class/templates/configuration that serve as test sources.

### Stage 3 — Compile and execute

The compiler needs access to verifier APIs, JUnit, and dependencies referenced by generated tests. The test runner then boots the provider context, configures the request target, prepares data, and runs assertions.

If generated tests are not added to the test source set, or if the plugin runs after compilation, the test task may miss them. That is a build lifecycle error, not a contract mismatch.

### Stage 4 — Results

- **PASS:** tests were generated and executed, and the provider satisfied the selected contracts.
- **FAIL:** tests failed to compile, context failed to start, request failed, or response/message mismatched.
- **No tests:** contracts were not found, plugin did not run, test sources were unregistered, or runner failed to discover tests.

A green build where **zero tests executed** must never be treated as evidence of provider compatibility.

## 4. Contract DSL and generated provider tests

A simple Groovy DSL contract:

```groovy
Contract.make {
    description "Create a valid order"

    request {
        method POST()
        url "/api/orders"
        headers {
            contentType(applicationJson())
        }
        body(
            customerId: "C-08",
            items: [
                [sku: "KB-42", quantity: 1]
            ]
        )
    }

    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        body(
            orderId: $(consumer(regex(uuid())),
                       producer("f8f0f3a2-4b62-4c31-9b55-6a5c9f5c8e11")),
            status: "CREATED"
        )
    }
}
```

This is an illustrative DSL example. Matcher syntax, imports, and dynamic value expressions must match your Spring Cloud Contract version. In practice, verify that producer-side values fit the application's data types and consumer-side matchers accommodate dynamically generated IDs.

Contract Verifier can generate a provider test expressing equivalent logic:

```java
// Pseudocode illustrating the intent of the generated test.
@Test
void createValidOrder_shouldReturnCreatedOrder() {
    given()
        .contentType("application/json")
        .body("""
            {
              "customerId": "C-08",
              "items": [
                {"sku": "KB-42", "quantity": 1}
              ]
            }
            """)
    .when()
        .post("/api/orders")
    .then()
        .statusCode(201)
        .body("status", equalTo("CREATED"))
        .body("orderId", matchesPattern(UUID_PATTERN));
}
```

This is **not the exact code every plugin version generates**; it merely represents the intended behavior. Actual generated test sources may use RestAssured MockMvc, WebTestClient, MockMvc, or HTTP targets per configuration.

The key takeaway is that Contract Verifier generates tests from contracts; developers do not have to rewrite the same assertions manually for every contract. Still, teams must supply the **test base and provider environment**.

## 5. Role of the provider base class

The provider base class connects generated tests to the Spring application. It typically sets up:

- Application context or web environment.
- Request-sending adapter: MockMvc, RestAssured MockMvc, WebTestClient, or HTTP client.
- Required provider states/fixtures.
- Mock beans or test dependencies if needed.
- Message trigger setup when using asynchronous contracts.
- Data cleanup so each contract test runs independently.

MockMvc-style base class example:

```java
package com.example.orders.contract;

import io.restassured.module.mockmvc.RestAssuredMockMvc;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.web.context.WebApplicationContext;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
public abstract class ContractVerifierBase {

    @Autowired
    WebApplicationContext context;

    @BeforeEach
    void configureMockMvc() {
        RestAssuredMockMvc.webAppContextSetup(context);
    }
}
```

This is a template for a specific RestAssured MockMvc/JUnit Jupiter setup. Depending on plugin version, generated test framework, and base class conventions, different annotations/imports or lifecycles may be required. A JUnit 4 project cannot copy this JUnit Jupiter template verbatim without adjustment.

The plugin is configured so generated tests extend the corresponding base class, e.g. `com.example.orders.contract.ContractVerifierBase`. **The class name must match the plugin configuration and actual package**; otherwise generated tests may fail to compile or fail to locate the base class.

### Why not put everything inside each generated test?

Generated tests are contract outputs. If you had to edit each generated file to boot the Spring context, every regeneration would wipe out your edits. The base class centralizes shared setup so contract tests remain regenerable from source.

### Base classes must not mask provider bugs

If a base class mocks the entire controller and returns contract responses directly, tests only prove the test mock works. Provider contract verification must exercise the application layers the team wants to protect. Mocking external out-of-boundary systems can make sense, yet never replace the provider endpoint being verified.

## 6. Build plugin dependencies: why separate declarations are needed

In Maven or Gradle, a plugin is a tool invoked by the build system. It generally does not automatically become a classpath dependency importable by generated tests.

A project typically needs:

1. The right Spring Cloud Contract plugin version to generate tests/stubs.
2. The verifier dependency in test scope.
3. JUnit/test engine and Spring test support.
4. Assertion adapters matching the chosen test mode.
5. Application dependencies required to boot the provider.

If plugin and verifier library versions diverge, generated code can call APIs absent from the test classpath.

### Dependency graph

```mermaid
flowchart TD
    PL["Contract plugin"]
    DSL["Contract files"]
    GEN["Generated tests"]
    VER["Contract Verifier library"]
    J["JUnit engine"]
    ST["Spring Boot Test / Spring Test"]
    AD["HTTP adapter / assertion library"]
    APP["Provider application classes"]
    RUN["Executable provider tests"]
    DSL --> PL --> GEN
    GEN --> VER
    GEN --> J
    GEN --> ST
    GEN --> AD
    ST --> APP
    VER --> RUN
    J --> RUN
    AD --> RUN
    APP --> RUN
```

The diagram shows logical relationships. Actual dependencies may be pulled transitively from starters or a BOM; inspect your build's dependency tree rather than adding every artifact blindly.

## 7. Illustrative Maven configuration

A typical Maven configuration needs the test-generating plugin and the verifier dependency in test scope. Condensed example:

```xml
<properties>
    <spring-cloud-contract.version>
        YOUR_COMPATIBLE_SCC_VERSION
    </spring-cloud-contract.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-contract-verifier</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-contract-maven-plugin</artifactId>
            <version>YOUR_COMPATIBLE_SCC_VERSION</version>
            <extensions>true</extensions>
            <configuration>
                <baseClassForTests>
                    com.example.orders.contract.ContractVerifierBase
                </baseClassForTests>
            </configuration>
        </plugin>
    </plugins>
</build>
```

This is an **illustrative skeleton**, to be completed per your project's Spring Cloud/Boot release train, JDK, and plugin version. `YOUR_COMPATIBLE_SCC_VERSION` is a placeholder; never leave it literal in a real build. BOM imports and execution/goal configurations can vary across plugin generations and Maven setups. Follow documentation for your selected version.

### Why is the verifier dependency in test scope?

Contract Verifier supports provider testing during builds, not request handling in production. Putting it in test scope prevents test libraries from leaking into runtime artifacts.

`spring-boot-starter-test` normally provides Spring Test, JUnit Jupiter, and common test utilities, yet not every adapter needed by generated tests is automatically included. When configuring RestAssured MockMvc or another mode, ensure the required adapter is present at a compatible version.

### Maven plugin and test phase

The plugin must run its generation step before Maven compiles/tests generated sources. If executions/extensions are inactive or source directories are unregistered, `mvn test` may run hand-written tests while skipping provider contract tests.

When debugging, check build logs to confirm whether the plugin:
- Found contract files.
- Generated test sources.
- Added the generated directory to test compile.
- Used the right base class.

Running a build is unnecessary within this lesson's scope; these are checkpoints to observe when your project runs the workflow.

## 8. Illustrative Gradle configuration

Gradle also needs both the plugin and separate test dependencies. Groovy DSL example:

```groovy
plugins {
    id 'java'
    id 'org.springframework.cloud.contract' version 'YOUR_COMPATIBLE_SCC_VERSION'
}

dependencies {
    testImplementation 'org.springframework.cloud:spring-cloud-starter-contract-verifier'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}

contracts {
    testFramework = 'JUNIT5'
    baseClassForTests = 'com.example.orders.contract.ContractVerifierBase'
}
```

This is a conceptual configuration skeleton; **plugin ID, DSL properties, test framework options, and versions must match your exact Gradle plugin release**. Some projects supply plugin versions via `pluginManagement`, version catalogs, or the Spring Cloud BOM. Do not copy placeholders into real builds.

### Distinguishing plugin DSL from test runtime

The `plugins` block applies the build tool. The `dependencies` block provides the classpath for application/test code. The `contracts` block (if supported by your plugin version) defines test generation, base class, and framework.

If the plugin runs yet `testCompileJava` cannot find `ContractVerifierBase` or RestAssured classes, the bug is in test source/dependency configuration. If compilation succeeds yet JUnit misses tests, check test engine and generated test naming/source sets.

### Kotlin DSL

With `build.gradle.kts`, plugin syntax and extension configuration access can differ. Never paste a Groovy snippet verbatim into Kotlin DSL assuming it will compile. Look up the DSL exposed by your plugin version and keep one consistent version source.

## 9. Aligning consistently on JUnit 4 or JUnit Jupiter

A Spring Boot project may use JUnit Jupiter. Contract Verifier must also generate tests for the framework executed by the build's test task.

Components to align:

| Component | What must match |
|---|---|
| Contract plugin | Supports generating tests for the chosen framework? |
| Generated test annotations | JUnit 4 or JUnit Jupiter? |
| Test engine | Corresponding engine present in test runtime? |
| Base class | Uses matching annotations/lifecycle APIs for the framework |
| Spring test support | Version compatible with Spring Boot |
| Gradle/Maven test task | Activates the right runner/engine? |

For example, a JUnit Jupiter base class uses `@BeforeEach`; a JUnit 4 base class uses lifecycle APIs like `@Before`. If generated tests use JUnit 4 while the build only has the JUnit Jupiter engine, tests may go undiscovered or require configuring the Vintage engine per supported architecture.

Do not throw JUnit 4, Vintage, and Jupiter together just to "make errors go away". Pick one target framework, confirm plugin support, and configure the right engine.

## 10. HTTP adapters: MockMvc, WebTestClient, or real HTTP server?

Contract Verifier must send requests to the provider. How requests are sent affects which layers are tested:

| Adapter/test mode | Execution path | When suitable |
|---|---|---|
| RestAssured MockMvc | Through Spring MVC mock web context | Want to verify routing/controllers/converters/filters within MockMvc |
| Direct MockMvc | Through Spring MVC test infrastructure | Project already uses MockMvc test setup |
| WebTestClient | Through matching reactive or mock/server mode | Reactive WebFlux provider or supported adapter |
| HTTP test target on random port | Through a really started HTTP server | Want to check embedded server and broader HTTP stack |

Not all adapters are equivalent. MockMvc may bypass network/embedded server components exercised by external requests. Random port tests more of the real HTTP stack, yet requires managing ports, startup time, and committed data state.

With Spring Boot random port, base tests can set the target as supported by the framework/verifier version. Never mix `RestAssuredMockMvc` setup with tests generated for HTTP RestAssured without verifying which adapter the plugin selects.

### Checking the right boundary

When the goal is the HTTP contract between consumer and provider, ensure requests reach the real controller/API mapping and response serialization. Do not mock the controller itself or return canned responses from the base class. Out-of-boundary dependencies like external payment APIs can be deliberately stubbed to keep provider tests stable.

## 11. Provider states and test data

Contracts often describe prerequisite states:

```groovy
Contract.make {
    description "Find an existing product"

    request {
        method GET()
        url "/api/products/KB-42"
    }

    response {
        status OK()
        body(
            sku: "KB-42",
            available: true
        )
    }
}
```

In Spring Cloud Contract, provider state can be expressed via `given`/state setup in the DSL and wired to the base class or matching test setup. Exact mechanisms vary by version and contract type.

One way to structure fixtures in the base test:

```java
@SpringBootTest
public abstract class ContractVerifierBase {

    @Autowired
    ProductFixture fixture;

    @BeforeEach
    void resetFixture() {
        fixture.resetContractData();
    }

    public void productExists(String sku) {
        fixture.insertProduct(sku, true);
    }
}
```

`ProductFixture` types and methods are project-authored fixtures; they do not automatically hook into provider states unless contracts/plugins are configured to invoke the right methods.

Principles:

- Each contract test must have sufficient data to run independently.
- Setup must be repeatable.
- Never rely on an earlier test having created records.
- Data must be committed before HTTP requests if requests execute on another thread.
- Cleanup affects only test scope.
- Never use production data.

Contract Verifier generates assertions; it does not guarantee fixtures are business-valid or free of cross-test side effects.

## 12. Where can test dependencies be missing?

### 12.1. Missing plugin

Symptom: contract files exist yet zero generated tests appear.

Possible causes:
- Plugin was not applied.
- Plugin version incompatible with build tool.
- Generate goal/task not bound to lifecycle.
- Wrong contracts directory or files do not match plugin patterns.

### 12.2. Missing verifier test dependency

Symptom: generated sources exist yet compilation reports missing Contract Verifier packages/classes.

Possible causes:
- Declared plugin only, forgot test runtime dependency.
- Dependency placed in wrong scope or Gradle configuration.
- Plugin and verifier library versions drifted.

### 12.3. Missing JUnit engine

Symptom: test sources compile yet test reports omit generated tests.

Possible causes:
- Framework annotations do not match engine.
- Test task runs JUnit Platform only while generated tests target another runner.
- Test naming/source set unrecognized.

### 12.4. Missing Spring Test

Symptom: tests compile yet fail to boot context, inject beans, or locate application configuration.

Possible causes:
- Missing Spring Boot Test/Spring Test.
- Base class outside test sources.
- Wrong package scan or context configuration.
- Test profile missing required properties/datasource.

### 12.5. Missing HTTP adapter

Symptom: generated tests call APIs such as RestAssured yet classes/methods are missing, or test target is uninitialized.

Possible causes:
- Chose MockMvc without RestAssured MockMvc adapter.
- Chose WebTestClient without corresponding dependency.
- Adapter version incompatible with Spring/Boot.
- Base class setup uses a different API than generated tests.

### 12.6. Missing application dependency or runtime config

Symptom: context startup fails, beans fail to instantiate, datasource or serializer malfunctions.

Possible causes:
- Test profile lacks datasource.
- Missing driver/test database.
- Missing configuration properties.
- External client lacks test stub.
- Production secret required in test environment.

Do not fix this by throwing every dependency into `implementation` or runtime scope. Identify **which layer actually needs the classpath entry**.

## 13. Distinguishing compile, test, and plugin dependencies

A simple table:

| Category | Examples | Should it be in production artifact? |
|---|---|---|
| Application dependency | Spring MVC, Jackson, business libraries | Yes, if needed at runtime |
| Test dependency | Spring Boot Test, JUnit, verifier, RestAssured | Typically no |
| Build plugin | Spring Cloud Contract Maven/Gradle plugin | Not a runtime library |
| Generated source | Provider test sources created by plugin | No |
| Stub artifact | Stubs published for consumer tests | Test artifact, not provider runtime code |

Putting Contract Verifier in `implementation` just to silence compile errors leaks test libraries into application runtime. Conversely, placing libraries needed by generated tests in compile-only or scopes excluded from test runtime causes `ClassNotFoundException` at test time.

**Rule:** plugins serve builds; verifier/framework/adapter serve the test classpath; application dependencies serve the implementation booted by tests.

## 14. Controlling versions and BOMs

Spring Boot, Spring Cloud release train, Spring Cloud Contract, JUnit, and RestAssured have compatibility relationships. Picking arbitrary versions per artifact invites binary/API errors.

Management rules:

1. Choose Spring Boot version per application platform.
2. Choose the Spring Cloud release train compatible with that Boot version.
3. Use the Spring Cloud Contract version from that release train or an explicitly managed project version.
4. Keep plugin and verifier dependencies on the same compatible line/version.
5. Verify supported JDK and build tool versions.
6. Override transitive dependencies only when you know why and have checked compatibility.

A BOM manages dependency versions in the dependency graph. Yet **plugin versions are not always BOM-managed**; Maven and Gradle plugins have separate declarations. Check plugin versions independently.

Conceptual diagram:

```text
Spring Boot baseline
       |
       +-- compatible Spring Cloud release train
                    |
                    +-- Spring Cloud Contract plugin version
                    +-- Spring Cloud Contract verifier dependency

JUnit + Spring Test + HTTP adapter
       |
       +-- must be compatible with selected test framework
```

Do not copy versions from old blog posts without checking your current Boot/JDK. A `NoSuchMethodError` is often a sign that libraries sharing a package yet differing in binary API/version landed on the classpath.

## 15. Consumer-side tests and Stub Runner have different dependencies than provider verifier

Provider-side Contract Verifier generates and executes tests for the provider. Consumer-side tests normally use **stubs** to test consumer clients without depending on a running provider.

Spring Cloud Contract provides Stub Runner to download/run stub artifacts. Illustrative consumer test setup:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:catalog-service:+:stubs",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class OrderCatalogClientTest {
    // Call order-service's real HTTP client against the stub server.
}
```

This is a conceptual example; artifact coordinates, mode, port, and annotation configuration depend on how the project publishes/downloads stubs. Consumer tests require the appropriate Stub Runner dependency; **not merely adding the provider Contract Verifier library**.

Comparison:

| Provider build | Consumer build |
|---|---|
| Reads contract DSL | Reads stub artifact |
| Generates provider tests | Starts stub server |
| Verifies provider implementation | Verifies consumer client |
| Needs verifier/test framework/base class | Needs Stub Runner/test framework/client |
| Can package/publish stubs | Uses stubs to verify consumer |

These are two complementary testing paths. A passing provider test does not prove the consumer HTTP client handles every error properly; a consumer test with stubs does not prove the real provider implementation satisfies contracts.

## 16. Message contracts also need verifier and matching test dependencies

Spring Cloud Contract supports messaging contracts. When a provider emits messages, generated tests need a mechanism to trigger the producer and observe emitted messages. Test bases/trigger methods can hook into Spring messaging abstractions or broker test infrastructure depending on architecture.

Illustrative contract example:

```groovy
Contract.make {
    description "Publish OrderPlaced event"
    label "orderPlaced"

    input {
        triggeredBy("publishOrderPlaced()")
    }

    outputMessage {
        sentTo("orders.events")
        body(
            eventType: "OrderPlaced",
            orderId: "ORD-201",
            schemaVersion: 1
        )
    }
}
```

For generated tests to run, the project needs:
- Provider contract plugin/verifier.
- Corresponding message test support.
- Trigger method callable inside the test context.
- Mechanism to observe output messages.
- Appropriate serializer/metadata setup.
- If a real broker is needed, test containers or a dedicated broker test environment.

The DSL snippet does not start Kafka or prove delivery/retries. Testing only a message factory or in-process output channel scopes results accordingly; routing, partition keys, consumer groups, retries, DLQs, and idempotency require additional integration tests.

## 17. Mistakes causing generated tests to run in the wrong environment

### Wrong contracts directory

Plugin runs yet finds no contracts. Check source directory configuration, file extensions, and how your plugin version discovers Groovy/YAML contracts.

### Base class not linked

Generated tests extend a class in the wrong package, or a class that is non-public or outside the test classpath. Check base class configuration and source sets.

### Incomplete Spring profile

Test context demands production settings like database URLs, OAuth secrets, or external services. Create a dedicated test profile and stub out-of-boundary dependencies; never embed production secrets.

### Request target misses the provider under test

Wrong MockMvc context or HTTP port can send requests to another adapter/mock. Confirm generated tests actually traverse the application boundary needing protection.

### Order-dependent fixtures

Contract A creates a record reused by contract B. When run individually or in parallel, B fails. Each contract state must prepare independent, reproducible data.

### Different serializer between test and production

Provider tests construct objects bypassing the real serializer/configuration while production uses custom naming strategies or modules. Tests should pass through the same serialization boundary or verify matching wire representations.

## 18. Diagnosing by build stage

Instead of adding random dependencies, pinpoint where failure occurs:

| Stage | Symptom | First question |
|---|---|---|
| Plugin application | No Contract Verifier task/goal | Is plugin applied and version-compatible? |
| Contract discovery | Zero generated tests | Are contracts directory/pattern/format valid? |
| Test generation | DSL or state parse error | Are contract syntax/matchers valid? |
| Test source registration | Generated files exist yet compiler skips them | Did plugin register generated source set? |
| Test compile | Class/method not found | Are verifier/JUnit/adapter dependencies in right scope/version? |
| Context startup | Bean/config/database failure | Are Spring Test, profile, application config sufficient? |
| Request/message execution | 404/500/timeout or no output | Are target, provider state, trigger, fixtures right? |
| Matching | Status/header/body/message differs | Does implementation satisfy contract? |
| Test discovery | Compiled cleanly yet report lists no tests | Do runner/engine/naming/lifecycle match? |
| CI publication | Tests PASS yet expected stubs/results missing | Are publish task, credentials, artifact coordinates right? |

### When is an error dependency vs behavior?

- `ClassNotFoundException`, `NoClassDefFoundError`: points toward classpath/scope.
- `NoSuchMethodError`: usually binary version mismatch or dependency conflict.
- `UnsupportedClassVersionError`: incompatible compile/runtime JDK.
- `Failed to load ApplicationContext`: Spring/test profile/bean dependency config.
- HTTP 404/500: could be routing, provider state, application behavior, or test target.
- Assertion mismatch: contract and provider behavior diverge.
- Test count equals 0: plugin, source registration, runner, or contract discovery.

These are diagnostic pointers, not absolute conclusions. Read stack traces from the first meaningful error and inspect the dependency graph within the build scope.

## 19. CI/CD must treat generated tests as mandatory checks

A sound provider pipeline:

```mermaid
flowchart TD
    A["Checkout provider source + contracts"]
    B["Resolve plugin and test dependencies"]
    C["Generate Contract Verifier tests"]
    D["Compile generated test sources"]
    E["Start Spring test context"]
    F["Execute provider tests"]
    G{"All expected contracts pass?"}
    H["Package application / stubs"]
    I["Fail build and report mismatch"]
    A --> B --> C --> D --> E --> F --> G
    G -->|Yes| H
    G -->|No| I
```

Important guardrails:

- Do not allow pipelines to skip generation when the contracts directory contains required contracts.
- Check generated test count or test reports to catch zero tests.
- Never pass `-DskipTests` in a job treated as provider verification.
- Never swallow test failures with `continue-on-error` when releases depend on results.
- Tie artifacts and test reports to commit/build versions.
- If the build produces stub artifacts, publish only after generated tests and required checks succeed per policy.
- Separate unit tests, provider contract tests, and integration tests to know which type of evidence is green.

A job named `contract-test` that only runs unit tests does not produce provider contract evidence. Stage names do not replace test execution reports.

## 20. Where do Contract Verifier and Pact provider verification differ?

Both verify that a provider satisfies consumer expectations, yet their contract-source workflows and tooling differ.

| Aspect | Spring Cloud Contract Verifier | Pact provider verification |
|---|---|---|
| Contract source | Contract DSL usually managed by provider | Pacts generated and published by consumer tests |
| Test generation | Plugin generates provider tests from DSL | Pact verifier reads Pacts and creates invocations per interaction |
| Provider test runtime | JUnit/test framework, Spring base class | Pact JVM provider JUnit integration and target/state |
| Consumer tests | Stub Runner/generated stubs | Pact mock server/message consumer tests |
| Contract management | Repository and artifact/stub publishing per project process | Pact Broker manages Pacts, versions, verification results |
| Deployment evidence | CI/stub versions and project release policy | Can use Broker `can-i-deploy` and deployment records |

Do not treat `spring-cloud-starter-contract-verifier` as a replacement dependency for Pact JVM provider tests. Similarly, Pact Broker does not generate Spring Cloud Contract tests from Groovy DSL.

If an organization uses both, designate which tool governs each boundary and avoid maintaining two conflicting contract sources.

## 21. Test dependency checklist

Before enabling provider Contract Verifier in CI, verify:

- [ ] Spring Cloud Contract plugin is applied to the right build system.
- [ ] Plugin version is compatible with Spring Boot, Spring Cloud, JDK, and Maven/Gradle.
- [ ] Contracts directory and file formats are recognized by the plugin.
- [ ] Generated tests are created before test compilation.
- [ ] Generated source directory is added to the test source set.
- [ ] Verifier library is on the test compile/runtime classpath.
- [ ] JUnit framework and engine match generated test annotations.
- [ ] Spring Boot Test/Spring Test suffices to boot the provider.
- [ ] HTTP adapter matches test mode (MockMvc, WebTestClient, random port, etc.).
- [ ] Provider base class has the right package, name, and lifecycle.
- [ ] Provider states/fixtures are prepared independently and repeatably.
- [ ] Test profile supplies needed datasources/configs without production secrets.
- [ ] Tests truly traverse the provider boundary needing protection.
- [ ] Serializers/headers/message metadata are verified at the right layer.
- [ ] CI reports confirm expected generated tests executed.
- [ ] Builds fail on provider mismatches; never mask errors with skip/continue-on-error.
- [ ] Stub artifacts publish per policy only after tests pass.
- [ ] Consumer Stub Runner dependencies are kept separate from provider verifier dependencies.
- [ ] Versions of plugin, verifier, and test adapters are managed consistently.

## 22. Scenario exercises

### Scenario A — Plugin generates tests yet compilation fails

Maven logs report generated sources cannot find Contract Verifier classes.

**Question:** Should you edit the contract DSL or add the dependency to `implementation`?

**Analysis:** Inspect the test classpath first. Plugin and verifier runtime are separate components; adding the verifier dependency in test scope at a compatible version is usually the direction to check. Never push test libraries into production runtime just to silence the compiler.

### Scenario B — Test sources exist yet JUnit reports list no tests

The contract plugin created generated Java files and `testCompile` passed, yet test reports omit them.

**Analysis:** Check JUnit annotations, test engine, naming conventions, generated test source registration, and test task configuration. If generated tests target a different framework than the one executed, they may go undiscovered.

### Scenario C — Base class returns hardcoded responses

Generated tests call `/api/orders`, yet the base class uses a mocked controller returning 201 without touching `OrderController`.

**Analysis:** Tests do not verify the real provider implementation. Configure MockMvc/WebTestClient/HTTP targets to traverse the Spring application boundary under test. Mock only out-of-boundary dependencies when environmental control is required.

### Scenario D — Contract tests pass locally yet fail in CI

Local has an old database containing customer `C-08`. CI runs against an empty database so requests return 404.

**Analysis:** Provider state/fixtures failed to prepare data. Contract tests must establish all preconditions for each interaction rather than relying on leftover local data. Fixtures must be isolated and committed before HTTP requests.

### Scenario E — NoSuchMethodError after upgrading Spring Boot

The team upgraded Spring Boot yet kept Contract Verifier and RestAssured adapters from an older line. Generated tests compile yet throw `NoSuchMethodError` at runtime.

**Analysis:** Suspect binary incompatibility/version conflict. Check Spring Cloud release train, Contract plugin/verifier, and adapter versions; inspect the dependency graph. Never patch around it by adding duplicate versions of the same library.

### Scenario F — Consumer tests green yet provider contract tests do not run

`order-service` uses Stub Runner and passes. The provider build has no generated Contract Verifier tests.

**Analysis:** Consumer stub tests prove the client handles stubs properly. They do not by themselves prove the provider implementation satisfies contracts. Configure the provider-side plugin/verifier and run generated tests in the provider build.

### Scenario G — Contract Verifier PASSES yet Kafka messages never reach consumers

Provider generated tests confirm the message body is built properly, yet production publishes to the wrong topic.

**Analysis:** Current test scope verifies message content/triggers, not real routing/delivery. Add integration tests with a broker test environment to check topics, keys, headers, delivery, retries, and consumer subscriptions.

### Scenario H — Green build yet zero contracts selected

A config change caused the plugin to stop finding the contracts directory; the test task still ran unit tests and succeeded.

**Analysis:** Guardrails must verify expected contract/generated test counts. Never conclude a provider is compatible when contract generation skipped every input.

## Conclusion

**Contract Verifier is the component that transforms Spring Cloud Contract definitions into executable provider tests.** Plugins generate tests; verifier libraries supply verification APIs; JUnit and Spring Test supply the execution environment; HTTP/message adapters and provider base classes link tests to the real implementation.

For trustworthy evidence, manage dependencies in the right scopes and versions, ensure generated tests compile and execute, prepare independent provider states, verify the right boundary, and detect zero-test builds. Consumer Stub Runner, provider Contract Verifier, and Pact provider verification play distinct roles; results from one side never imply the other side was checked. Only when the dependency graph and build lifecycle are properly configured can contract tests catch breaking changes before Java/Spring versions release independently.
