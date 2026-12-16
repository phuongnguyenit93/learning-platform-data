# Contract Flow, Auto-Generated Tests, and Verified Stubs

**Spring Cloud Contract (SCC)** enables service teams to describe the agreement between a provider and a consumer using a contract DSL, then automatically generate **provider tests** and **stub mappings** from the same source. Provider tests verify that the real application complies with the agreement; stubs allow the consumer to develop and test its client without waiting for the provider to be deployed.

This flow solves a common problem in multi-service systems: because consumers and providers release independently, an API change can break integration even when each application passes its own isolated tests. When contracts, generated tests, and stub artifacts are versioned together, teams can detect incompatible changes early in CI/CD.

This lesson belongs to the **Spring Cloud Contract** chapter of the practical contract testing module in Java/Spring using Pact, Pact Broker, and Spring Cloud Contract. The focus is on the **contract → auto-generated tests → distributed and consumed stub** flow, how tests are structured in Spring Boot, how the provider is verified, and the control points ensuring that stubs accurately represent the agreement.

## 1. The big picture: one contract produces two kinds of evidence

Suppose `order-service` provides an API for reading orders to `checkout-app`. The provider team writes a contract describing the requests and responses that the consumer is allowed to rely on. From that contract, SCC produces:

1. **Provider verification test:** an automated test that calls the real `order-service` application endpoint and verifies whether the response satisfies the contract.
2. **Stub artifact:** a simulated response based on the contract so the consumer can test its client and integration flow without calling the real provider.

```mermaid
flowchart TD
    A[Team-managed Contract DSL]
    B[SCC plugin reads contract]
    C[Generated provider tests]
    D[Stub mappings / stub artifact]
    E[Run tests against real provider]
    F[Publish stub artifact]
    G[Consumer test uses Stub Runner]
    H[Release application]
    A --> B
    B --> C
    B --> D
    C --> E
    D --> F --> G
    E --> H
```

**The two outputs serve different purposes but originate from one contract.** The generated provider test answers *“does the provider implementation comply with the agreement?”*. The stub artifact answers *“what agreement can the consumer develop and test against?”*. A consumer test running against a stub does not replace provider verification; a passing provider test also does not prove that the consumer client handles the response correctly.

## 2. Roles of provider, consumer, and SCC tooling

| Component | Responsibility | Example |
|---|---|---|
| **Provider/producer** | Owns the endpoint or emitted message; manages the contract DSL and runs generated tests | `order-service` |
| **Consumer** | Calls the API or reads the message; uses stubs to test integration behavior | `checkout-app` |
| **Contract DSL** | Describes request/response or message expectations | `GET /orders/1001 → 200` |
| **SCC Maven/Gradle plugin** | Generates provider tests and stub mappings/artifacts | Build plugin in the provider repository |
| **Generated provider test** | Sends requests to the provider application and verifies responses | Test executed in Maven/Gradle |
| **Stub artifact** | Contains response mappings generated from the contract | JAR with classifier `stubs` |
| **Stub Runner** | Downloads/starts stubs for consumer tests to use | `@AutoConfigureStubRunner` |

In this lesson, **provider** is the service owning the API and **producer** is the side producing the response or message; for HTTP APIs, both terms usually refer to `order-service`. SCC typically uses **Groovy DSL** or **YAML DSL** to describe contracts, depending on configuration and version. Regardless of which syntax is chosen, the contract must be managed as a team asset, reviewed in code review, and changed through the same build process.

Do not edit generated stub mappings directly to fix a failing test; fix the source contract and regenerate instead. If generated output is modified, the next build can overwrite it and provider tests will no longer verify the same content as the stub used by the consumer.

## 3. Writing an HTTP contract with Groovy DSL

An illustrative contract for an order-reading API:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Fetch an existing order"

    request {
        method GET()
        urlPath("/orders/1001")
        headers {
            accept(applicationJson())
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body([
            orderId: 1001,
            status : "CREATED"
        ])
    }
}
```

This is a contract example written in SCC's Groovy DSL style; packages/imports and syntax must match the chosen Spring Cloud Contract version. The contract describes:

- **Request:** HTTP GET to `/orders/1001`, with the client accepting JSON.
- **Response:** HTTP 200, JSON content type, body containing `orderId` and `status`.
- **Business meaning:** the consumer can read the order ID and initial status.

A contract is a **two-party agreement**, not documentation describing every internal detail of the provider. There is no need to record database tables, repository names, or how the service looks up an order if the consumer does not depend on those details.

### Contract for the not-found case

Another scenario can be described as:

```groovy
Contract.make {
    description "Return an error when the order does not exist"

    request {
        method GET()
        urlPath("/orders/404")
    }

    response {
        status NOT_FOUND()
        headers {
            contentType(applicationJson())
        }
        body([
            code   : "ORDER_NOT_FOUND",
            message: "Order was not found"
        ])
    }
}
```

The provider needs appropriate test data so the request enters the not-found branch. In SCC, state preparation is typically done in the **generated provider test base class** or a fixture called by the base class. Do not let tests rely on a database that just happens to be empty.

## 4. Matching and dynamic data: examples must represent multiple valid requests

If a contract only hardcodes `/orders/1001`, it tests a single specific request. For an API accepting any ID, the contract can use regex/matchers to describe the set of accepted values. Exact syntax depends on the SCC DSL version; an illustrative example of the intent:

```groovy
Contract.make {
    request {
        method GET()
        urlPath(regex("/orders/[0-9]+"))
    }

    response {
        status OK()
        body([
            orderId: 1001,
            status : "CREATED"
        ])
        bodyMatchers {
            jsonPath('$.orderId', byRegex('[0-9]+'))
        }
    }
}
```

This is an **illustrative matcher example**; verify matcher syntax in the project's DSL version and avoid duplicate or conflicting declarations between example values and matchers. The goal is to distinguish:

- **Example value:** sample data used in stub responses or tests.
- **Matcher:** rule determining which values are valid when provider tests run.
- **Provider test fixture:** data prepared so the real endpoint returns a matching response.

For instance, `1001` is an example ID; the regex matcher allows other IDs matching the format. A matcher does not automatically create a record in the database and does not guarantee the provider returns the exact order requested. That is the responsibility of the implementation together with provider tests.

## 5. How does SCC generate provider tests?

When the plugin reads contracts, it generates test sources for each interaction. Generated tests may reside under the build/generated directory depending on the Maven/Gradle plugin and configuration. Teams typically provide a **base test class** to define how the application starts and how state is prepared.

For a Spring MVC application, a base class using MockMvc might look like:

```java
import io.restassured.module.mockmvc.RestAssuredMockMvc;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
public abstract class BaseOrderContractTest {

    @Autowired
    MockMvc mockMvc;

    @BeforeEach
    void configureMockMvc() {
        RestAssuredMockMvc.mockMvc(mockMvc);
    }
}
```

This is a **base class template for MockMvc mode**; it requires compatible Rest Assured MockMvc, Spring Boot Test dependencies, and test framework configuration. SCC-generated tests must be configured to extend the right base class and use the corresponding test mode. For reactive applications or when testing over a real HTTP port, choose the appropriate test mode/base class instead of using MockMvc.

### Base class and fixtures preparing provider state

Example where an endpoint needs an existing order:

```java
public abstract class BaseOrderContractTest {

    @Autowired
    MockMvc mockMvc;

    @Autowired
    OrderContractFixture fixture;

    @BeforeEach
    void configure() {
        RestAssuredMockMvc.mockMvc(mockMvc);
    }

    public void prepareExistingOrder() {
        fixture.resetOrders();
        fixture.insertOrder(1001L, "CREATED");
    }
}
```

`OrderContractFixture` is a project-built helper. **SCC does not automatically know to call arbitrarily named methods.** The team must link setup to each generated test using a mechanism supported by the SCC version: base class, test setup convention, label/input/trigger hook, or the equivalent mechanism. For HTTP contracts, do not assume a Pact-style `given` string will automatically invoke a method on the base class without configuring that integration.

With multiple states, the fixture should provide meaningful operations such as `prepareExistingOrder`, `prepareMissingOrder`, and `prepareOutOfStock`. Each generated test must run in a reproducible state without relying on another test running beforehand.

Fixtures must prepare data in a **test database**, not a production database. For HTTP tests running MockMvc, transaction setup may share the same test context; for a random-port server, pay attention to transaction commits so the server sees the data. Do not assume the test transaction will roll back all operations processed on an HTTP server in another thread.

## 6. Configuring the plugin to generate tests and stubs

An illustrative Maven configuration:

```xml
<plugin>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-contract-maven-plugin</artifactId>
    <version>SPRING_CLOUD_CONTRACT_VERSION</version>
    <extensions>true</extensions>
    <configuration>
        <baseClassForTests>
            com.acme.orders.BaseOrderContractTest
        </baseClassForTests>
        <testFramework>JUNIT5</testFramework>
        <testMode>MOCKMVC</testMode>
    </configuration>
</plugin>
```

`SPRING_CLOUD_CONTRACT_VERSION` is a placeholder to be replaced with a build-managed version; do not use this string as a literal version. Ensure the SCC version is compatible with the project's Spring Boot, Java, and JUnit versions. Depending on the plugin version, some options may have different names or types; configuration must be checked against the corresponding official documentation.

The plugin integrates goals into the lifecycle to **convert contracts into test sources and stub mappings**. When explicit control in CI is needed, appropriate goals such as `generateTests` and `generateStubs` can be invoked as defined by the plugin version. Do not assume one universal Maven command across all versions; what matters is that the build:

1. Reads all source contracts.
2. Generates provider tests.
3. Generates stub mappings/artifacts.
4. Compiles and executes generated tests.
5. Packages/publishes the stub artifact under the provider's version.

### Gradle

SCC also provides a Gradle plugin. Plugin configuration and DSL vary by Spring Cloud Contract/Gradle version; pin the plugin version and apply the proper task graph. The pipeline idea remains the same: **generate tests, generate stubs, run generated tests, package/publish stub**. Avoid creating a custom task that merely copies JSON/YAML files into a JAR and claims the provider is verified; generated tests are essential evidence.

## 7. How do generated provider tests check the real implementation?

The contract DSL describes an agreement; generated tests turn the agreement into an executable request and expected response. When a test runs, the request passes through the provider's controller/router and service layers in the test context. The framework compares the response against the contract:

```text
Contract:
  GET /orders/1001
  expected status 200
  expected body: orderId=1001, status=CREATED

Generated provider test:
  prepare provider state
  send GET /orders/1001 to order-service
  assert status, headers and body/matchers

Result:
  PASS -> implementation satisfies this interaction
  FAIL -> actual response violates contract or test setup is wrong
```

A PASS covers the **interaction generated from the contract**. It does not prove every endpoint, every data case, or all performance characteristics of the provider are correct. The contract suite must cover the interactions that consumers depend on.

If a generated test FAILS, classify it:

- **Actual contract mismatch:** the provider changed status, path, headers, or body outside the agreement.
- **Incorrect state setup:** the fixture did not create the data or created the wrong state.
- **Wrong test target/config:** MockMvc/HTTP target does not point to the right application.
- **Test framework error:** incompatible dependencies, generated sources, or JUnit engine.

Do not edit a contract just to make tests green if the provider broke a commitment currently relied upon by consumers. Conversely, if the contract describes an expectation that disagrees with the agreed-upon contract, updating the contract should be reviewed with the consumer.

## 8. How is the stub artifact created and distributed?

From the same contract DSL, SCC generates **stub mappings** to simulate responses. The provider build can package the mappings into a JAR with classifier `stubs` and publish it to a Maven repository/artifact repository.

Example artifact coordinates:

```text
groupId    = com.acme
artifactId = order-service
version    = 2.4.0
classifier = stubs
type       = jar
```

The consumer does not need to start a real `order-service`; it can download the right stub artifact version and run client tests. This enables the consumer team to develop in parallel with the provider, reducing dependence on shared integration environments.

**A stub artifact is a product generated from the contract**, not a replica of the provider application. It does not contain full business logic, a real database, or all runtime behaviors of the provider. Stubs simulate the described requests/responses; requests outside the mapping scope may fail to match or return errors.

### Why not edit stub mappings by hand?

If the consumer needs a response different from the current stub, determine:

1. Is the consumer using the wrong contract/version?
2. Is the provider contract missing an interaction that is actually needed?
3. Is the consumer depending on details outside the contract?
4. Has the provider changed behavior without updating the contract?

Editing generated mapping files by hand creates **stubs that can no longer be traced back to the source contract**. The next build may overwrite them; provider tests and consumer stubs will no longer share a single source of truth.

## 9. Consumers use Stub Runner to run contract-derived stubs

In a Spring Boot consumer, `Spring Cloud Contract Stub Runner` can load stub artifacts from a local Maven repository or remote repository. Example:

```java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.cloud.contract.stubrunner.spring.AutoConfigureStubRunner;
import org.springframework.cloud.contract.stubrunner.spring.StubRunnerProperties;
import org.junit.jupiter.api.Test;

@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.acme:order-service:2.4.0:stubs:0",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class CheckoutOrderClientTest {

    @Test
    void readsOrderUsingContractStub() {
        // Call checkout-app's production OrderClient.
        // Client must point to the port/service ID provided by Stub Runner.
    }
}
```

This is an **illustrative skeleton**. The `ids` syntax follows group/artifact/version/classifier/port per Stub Runner conventions in supported versions; verify against your dependency and API version. `2.4.0` must be a published/installed stub artifact version, not an uncontrolled latest version. `LOCAL` requires the artifact to exist in the local repository; if fetching from a remote Maven repository, choose the appropriate mode and configure credentials.

In practice, the consumer must configure its client to call the **port or service ID provided by Stub Runner**, for example via service discovery/load-balanced client or the API exposing the stub port. Adding the annotation alone without wiring `OrderClient` to the stub endpoint means the test is not yet using the stub.

### What does a consumer test prove?

When the consumer invokes its real client against the stub:

- Checks that the client builds the right HTTP method/path/headers/body.
- Checks that the client deserializes the response and processes the required fields.
- Detects when the consumer depends on fields/formats absent from the contract-derived stub.

However, a consumer test **does not prove that the running provider actually returns the right response**. That belongs to generated provider tests. The two sides complement each other:

| Test | Input | What is proved |
|---|---|---|
| Generated provider test | Contract → provider implementation | Provider satisfies the contract |
| Consumer test with Stub Runner | Contract-derived stub → consumer client | Consumer uses the contract correctly |
| End-to-end/integration test | Real provider + broker/network + real consumer | Certain runtime integration flows work in a test environment |

## 10. A complete CI/CD flow

A provider pipeline can be organized as follows:

```mermaid
flowchart TD
    A[Commit contract DSL + provider code]
    B[Generate provider tests and stubs]
    C[Compile generated tests]
    D[Run generated provider tests]
    E{All contracts pass?}
    F[Package stubs artifact]
    G[Publish provider artifact + stubs]
    H[Consumer CI downloads pinned stub version]
    I[Run consumer client tests]
    J[Deploy provider artifact]
    A --> B --> C --> D --> E
    E -->|No| X[Fail build; inspect mismatch]
    E -->|Yes| F --> G
    G --> H --> I
    G --> J
```

A controlled sequence:

1. Developers modify the contract and implementation in the same change or in a clearly reviewed change.
2. The SCC plugin generates provider tests and stub mappings from the contract.
3. The provider build runs generated tests against the application test context and isolated fixtures.
4. Only when tests pass does the build package/publish the stub artifact under an immutable version.
5. Consumer CI selects the exact stub artifact version and runs client tests.
6. The provider artifact is deployed through the release pipeline; consumer and provider can release independently as long as contracts remain compatible.

Consumer CI does not necessarily always wait for a new provider release: stub artifacts can be published early during contract review. However, stubs **not yet verified by provider tests** must be clearly labeled and communicated so the consumer does not treat them as proof that the provider has implemented support.

### Versioning stubs alongside the provider contract

If `order-service` version `2.4.0` releases stub artifact `2.4.0:stubs`, consumers must pin that version for reproducible tests. Avoid always using `+`/`latest` in release-critical CI if you want to know the exact contract a build is testing. Pinned versions aid investigation when contracts change or when the artifact repository holds multiple versions.

The stub artifact and provider application artifact should have a traceable relationship: source commit, contract revision, build ID, and test results. Never reuse the same version for different stub contents.

## 11. Contract changes and detecting breaking changes

Suppose the old contract returned:

```json
{
  "orderId": 1001,
  "status": "CREATED"
}
```

The provider changes the response to:

```json
{
  "id": 1001,
  "status": "CREATED"
}
```

If the consumer still reads `orderId`, the generated provider test from the old contract will fail. This is a sign of a breaking change. Do not immediately delete fields from the old contract when the implementation changes if consumers using that contract version still need the field.

Common changes:

| Change | Risk | How to evaluate |
|---|---|---|
| Removing a response field used by a consumer | Breaking | Generated provider tests and consumer tests must reflect actual needs |
| Changing HTTP status `200` to `204` | Potentially breaking if the consumer needs a body | Contract tests for status/body |
| Changing path `/orders/{id}` | Breaking if the consumer has not updated endpoints | Request contract and migration/versioning |
| Adding an optional response field | Often compatible | Check matchers/consumer parsing and schema policy |
| Narrowing a regex/matcher | May exclude previously valid values | Check real provider data sets |
| Changing an error code | Breaking if the consumer branches on the code | Separate contracts for error responses |
| Internal database changes | Do not necessarily affect the contract | Generated tests protect external behavior |

**A contract test does not automatically decide whether a change is breaking in product semantics.** It tells you whether the response satisfies the written expectation. Teams must manage contract/stub versions and coordinate upgrade timing between consumer and provider.

## 12. Provider state and test data in SCC

Generated provider tests must have appropriate data for each contract. Example:

| Scenario | Required precondition | Expected response |
|---|---|---|
| Read existing order | Order `1001` exists, status `CREATED` | `200` |
| Read non-existent order | Order `404` does not exist | `404` |
| Create order with sufficient stock | Valid customer, inventory has sufficient stock | `201` |
| Create order out of stock | Inventory equals 0 | `409` |

SCC does not automatically know what to insert into the database. The base class or fixture must establish state via repository/service test helpers. H2, Testcontainers, or a dedicated test database can be used; choose based on the fidelity required relative to production.

For MockMvc HTTP tests, fixtures can seed before the request goes through MockMvc. For a random-port server, ensure transactions commit so the server sees the data. Avoid:

- Sharing a real database or staging database containing user data.
- Relying on an earlier test to create an order.
- Calling `deleteAll()` on shared tables during parallel execution.
- Pointing inventory/payment endpoints to production.
- Generating random data disallowed by contract matchers.

**Each generated test needs reproducible preconditions.** When state setup is wrong, response mismatches may not reflect implementation bugs.

## 13. Message/event contracts in Spring Cloud Contract

SCC also supports testing message-based contracts in appropriate configurations. Instead of HTTP request/response, the contract describes a produced or handled message, and generated tests can hook into the message verification mechanism configured by the project.

An example event:

```json
{
  "eventId": "evt-1001",
  "eventType": "OrderCreated",
  "orderId": "1001",
  "status": "CREATED"
}
```

Contracts can verify event bodies/metadata according to DSL capabilities and configured integration. However, a structurally valid stub message **does not automatically guarantee** event ordering, retries, acknowledgements, redelivery, or exactly-once delivery. Those runtime properties require separate broker integration tests, failure injection, and idempotency tests.

For HTTP, Stub Runner typically starts a stub server simulating an endpoint. For message contracts, how stubbing/triggering/verifying works depends on the broker adapter and SCC version; do not assume all HTTP Stub Runner features apply identically to Kafka/RabbitMQ.

## 14. Common errors in the test and stub generation flow

| Symptom | Possible cause | Resolution |
|---|---|---|
| Generated tests are not created | Wrong contract path, plugin did not run, or DSL error | Check source contract configuration and plugin version |
| Generated tests fail to compile | Incompatible base class/imports/test framework | Check `baseClassForTests`, JUnit version, and test mode |
| Test unexpectedly returns `404` | Fixture did not create state or request path differs | Check the contract and database setup |
| Test only PASSES when running full suite | State depends on data from a previous test | Prepare data independently per test |
| Stub artifact does not appear | `generateStubs`/package goal or classifier not configured | Check lifecycle, artifact output, and build logs |
| Consumer cannot find stub | Wrong GAV/version/classifier or repository mode | Check artifact coordinates and local/remote repository |
| Consumer calls wrong port | Stub Runner starts on another port while client hardcodes URL | Use the service ID/port provided by Stub Runner |
| Consumer test PASSES but real provider fails | Stub has not been verified against provider implementation | Run generated provider tests and publish stub after verification |
| Edits to mapping disappear on next build | Edited generated artifact instead of source contract | Edit the DSL and regenerate |
| Old stub version used by mistake | Used wildcard/latest or repository cache | Pin version and inspect artifact metadata |
| Build is green yet no contracts ran | Generated test discovery or build task is misconfigured | Check the count of executed tests/interactions |

When debugging, follow this order: **is the contract read → are generated tests created → do tests run → are provider target/state correct → is the stub artifact packaged with the right version → does the consumer download the right artifact**. Do not jump straight to changing the API when the error lies in the build lifecycle or artifact resolution.

## 15. Distinguishing generated tests, stub tests, and unit tests

| Test type | Subject | Depends on contract DSL? | Evidence |
|---|---|---|---|
| **Unit test** | A single isolated class/service | Not required | Local logic covered by the test |
| **Generated provider contract test** | Provider HTTP/message behavior per contract | Yes | Provider implementation satisfies the contract |
| **Consumer test with stub** | Consumer client/adapter and response handling | Uses stubs generated from the contract | Consumer uses the agreement correctly |
| **Integration test with real provider** | Components running together in a test environment | Can use contract as reference | A specific runtime flow works |
| **End-to-end test** | Multiple services and infrastructure | Not necessarily | Selected full-path flows |

Do not call every generated test a unit test. Provider contract tests usually pass through controllers, routing, serialization, and part of the service/repository test context. The level of “realism” depends on the test mode (MockMvc, WebTestClient, random port, message integration) and fixtures; describe the scope accurately instead of broadly saying “full-system tests”.

## 16. How Spring Cloud Contract and Pact differ in evidence generation

| Aspect | Spring Cloud Contract | Pact |
|---|---|---|
| Common contract source | Team-managed DSL contracts | Consumer tests generate Pact files |
| Provider-side validation | Generates provider tests from contract DSL | Provider verifier executes Pact interactions |
| Stubs | Plugin generates stub artifacts from contracts | Mock server/contract tooling varies by flow; Pact is not identical to an SCC stub JAR |
| Consumer testing | Stub Runner loads stub artifacts | Pact consumer test runs against Pact mock server |
| Version compatibility management | Build artifacts/repositories and project processes | Pact Broker stores Pacts, verification results, deployment/release metadata |
| Shared goal | Detect mismatches between services | Detect mismatches between services |

Both tools can support consumer/provider contract testing, yet **they do not share every DSL, metadata model, or plugin**. Do not take an SCC stub JAR and publish it as a Pact; nor expect Pact Broker to automatically generate SCC stub artifacts.

An organization may use both across different systems. Clearly establish which service owns each contract, which artifact is the source of truth, and which compatibility gates are used before deployment.

## 17. Checklist for a traceable SCC contract flow

- [ ] Contract DSL lives in the repository and the source directory is clearly configured in the plugin.
- [ ] Contracts accurately describe requests/responses or messages actually used by consumers.
- [ ] Example values and matchers reflect valid value sets; neither overly broad nor overly strict.
- [ ] The provider has a base test class/fixture preparing data independently for each contract.
- [ ] The SCC plugin generates provider tests from the exact contract revision.
- [ ] Generated tests execute against the real provider implementation with an appropriate test mode.
- [ ] CI checks the count of executed generated tests; does not treat 0 tests as PASS.
- [ ] Test FAILs are classified among real mismatches, wrong fixtures, and build/toolchain errors.
- [ ] Stub mappings/artifacts are generated from the same reviewed contract revision.
- [ ] Stub artifacts are immutably versioned and published after successful provider verification per policy.
- [ ] Consumer CI pins the exact stub artifact version and wires the production client to the stub endpoint.
- [ ] Consumer tests verify request/response mapping of the real client.
- [ ] Never edit generated stub files directly; all changes go back to the source contract.
- [ ] When contracts change, evaluate still-supported consumer/provider versions and rollout plans.
- [ ] For message contracts, ordering/retry/ack/delivery are tested separately via broker integration/failure tests.
- [ ] Deployed artifacts are traceable to commits, contract revisions, and verified builds.

**Remember:** Spring Cloud Contract creates a traceable flow: **contract DSL → generated provider tests + stub mappings → provider verification → stub artifact → consumer tests**. Generated provider tests protect the provider's implementation; stub artifacts help consumers develop against the same agreement. When contracts are reviewed, fixtures are isolated, tests execute fully, and stubs are published under proper versions, both teams can develop in parallel while reducing the risk of breaking changes in Java/Spring systems.
