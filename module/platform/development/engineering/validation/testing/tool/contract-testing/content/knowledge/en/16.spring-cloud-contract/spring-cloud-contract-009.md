# Running the Minimal Workflow from Contract to a Green Test Suite

## 1. Desired outcome: contract as input, green tests as evidence

Spring Cloud Contract (SCC) helps Java/Spring teams turn an HTTP commitment into automatically executable tests. Instead of merely writing documentation stating what JSON `GET /products/{id}` returns, we write a **contract DSL**, have the tool generate **provider verification tests**, run them against the Spring Boot application, and report green only when the real implementation satisfies the contract.

This lesson focuses on the minimal workflow—just enough to see the entire chain:

```text
Contract Groovy
    ↓
Generate contract tests
    ↓
Run tests against Spring controller
    ↓
GREEN if method / path / status / headers / JSON match
    ↓
Generate stub mappings / stub JAR
    ↓
Consumer can test its HTTP client independently
```

We build a producer (provider) named `product-provider` and a consumer named `checkout-consumer`. The provider returns product information; the consumer uses the response to verify whether a product can be ordered. This is a small example inside the module on **practical contract testing in Java/Spring with Pact, Pact Broker, and Spring Cloud Contract**. In the broader module, Pact leans toward consumer-published contracts with Pact Broker managing version evidence; in this lesson, SCC illustrates **producer-driven contract testing**: the provider owns contracts, generating tests and stubs from one source.

Goals upon completion:

1. See where contracts, provider implementation, and the base test class belong.
2. Understand how the Spring Cloud Contract Gradle plugin generates tests.
3. Know the commands to run **the right contract test task**, avoiding mistaking green tests when zero tests ran.
4. Prove the **red → fix implementation → green** cycle.
5. Understand how stubs are created from contracts and what consumers use them for.
6. Understand the boundaries of a green test suite and what extra steps are needed before deployment.

**Scope note:** commands, logs, and outputs in this lesson are instructional/illustrative expectations; not actual execution logs from a live repository. Gradle/Spring versions below are one example set, not necessarily the latest versions. When applying this, verify the compatibility matrix of the Spring Boot, Spring Cloud, and Spring Cloud Contract versions chosen by your project.

## 2. Finalizing the contract before writing code

Express the consumer need as a small, HTTP-observable interaction:

| Element | Minimal commitment |
|---|---|
| Consumer | `checkout-consumer` needs to look up product `sku-42` |
| Provider | `product-provider` exposes `GET /products/sku-42` |
| Request | HTTP GET and header `Accept: application/json` |
| Success response | 200, `Content-Type: application/json` |
| Body | `id` as string, `name` as string, `available` as boolean |
| Data state | Product `sku-42` exists and is orderable |
| Error case | Absent product returns 404 and a stable error code |

Successful communication example:

```http
GET /products/sku-42 HTTP/1.1
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "sku-42",
  "name": "Mechanical Keyboard",
  "available": true
}
```

Not-found error example:

```http
GET /products/missing HTTP/1.1
Accept: application/json

HTTP/1.1 404 Not Found
Content-Type: application/json

{
  "code": "PRODUCT_NOT_FOUND",
  "message": "Product not found"
}
```

From these two examples, provider and consumer teams must agree on field names, JSON types, statuses, and the meaning of `available`. **Tests cannot protect behavior that nobody described in the contract.**

## 3. Minimal Spring Boot project structure

Example storing contracts in the provider repository:

```text
product-provider/
├── settings.gradle
├── build.gradle
└── src/
    ├── main/
    │   └── java/com/example/product/
    │       ├── ProductApplication.java
    │       └── ProductController.java
    └── test/
        ├── java/com/example/product/
        │   └── ContractVerifierBase.java
        └── resources/contracts/
            └── product/
                ├── get_existing_product.groovy
                └── get_missing_product.groovy
```

The three file groups serve distinct roles:

- `src/main` holds the real provider application, not mocked responses faked just to pass tests.
- `src/test/resources/contracts` holds HTTP commitments independent of Java DTO class names.
- `ContractVerifierBase` is the base class telling generated tests how to start and send requests to the Spring application.

Auto-generated tests typically live in a build directory managed by the plugin. **Never edit generated test sources directly**: edits there may be overwritten on the next build and are not reflected in the contract.

## 4. Configuring Gradle for Spring Cloud Contract

The example below uses Gradle Groovy DSL, Java 17, and an illustrative set of Spring Boot 3.4 / Spring Cloud 2024.0 / Spring Cloud Contract 4.2.

```groovy
// settings.gradle
rootProject.name = 'product-provider'
```

```groovy
// build.gradle
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.4.2'
    id 'io.spring.dependency-management' version '1.1.7'
    id 'org.springframework.cloud.contract' version '4.2.0'
}

group = 'com.example'
version = '0.1.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}

dependencyManagement {
    imports {
        mavenBom 'org.springframework.cloud:spring-cloud-dependencies:2024.0.0'
    }
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.cloud:spring-cloud-starter-contract-verifier'
}

contracts {
    baseClassForTests = 'com.example.product.ContractVerifierBase'
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
```

Key declarations:

| Declaration | Role |
|---|---|
| `org.springframework.cloud.contract` | Gradle plugin generating contract tests and stub artifacts |
| Spring Cloud BOM | Manages dependency versions of Spring Cloud modules |
| `spring-cloud-starter-contract-verifier` | Supports DSL, generated provider tests, and verification tooling |
| `baseClassForTests` | Base class for generated tests; must match real package and class name |
| `useJUnitPlatform()` | Enables JUnit 5 tests to execute in corresponding test tasks |

When swapping version sets, verify Spring Boot/Spring Cloud/SCC compatibility beforehand. A build failing on plugin resolution or test APIs does not prove a contract is wrong; that is an environment/configuration issue to solve first.

By default, the example uses contract files under `src/test/resources/contracts`. If your project moves the folder, update the DSL directory setting per plugin version; avoid running the plugin against an empty folder and reporting success.

## 5. Writing a Spring Boot provider satisfying the contract

Create the entry point:

```java
package com.example.product;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ProductApplication {
    public static void main(String[] args) {
        SpringApplication.run(ProductApplication.class, args);
    }
}
```

Create a small controller so both success and failure yield deterministic results:

```java
package com.example.product;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/products")
public class ProductController {

    @GetMapping("/{id}")
    public ResponseEntity<?> getProduct(@PathVariable String id) {
        if (!"sku-42".equals(id)) {
            return ResponseEntity.status(HttpStatus.NOT_FOUND)
                    .body(new ApiError(
                            "PRODUCT_NOT_FOUND",
                            "Product not found"));
        }

        return ResponseEntity.ok(new ProductResponse(
                "sku-42",
                "Mechanical Keyboard",
                true));
    }

    public record ProductResponse(
            String id, String name, boolean available) {}

    public record ApiError(
            String code, String message) {}
}
```

In production applications, controllers usually invoke services/repositories. In the minimal exercise, fixed data eliminates databases and external services to focus on the **HTTP contract**. When scaling to real data, build dedicated fixtures and repeatable provider state/test setups.

Importantly: return objects via Spring HTTP message converters so real JSON is produced by the active Jackson configuration. If tests invoke `getProduct` directly and compare Java objects, serialization changes go unnoticed.

## 6. First contract DSL: fetching an existing product

Create `src/test/resources/contracts/product/get_existing_product.groovy`:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    name "get_existing_product"
    description "Get an existing product for checkout"

    request {
        method GET()
        urlPath("/products/sku-42")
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
            id: "sku-42",
            name: "Mechanical Keyboard",
            available: true
        )
    }
}
```

Read the interaction top to bottom:

1. **request.method**: accepts GET only.
2. **request.urlPath**: path must be `/products/sku-42`.
3. **request.headers**: consumer accepts JSON.
4. **response.status**: server must return HTTP 200.
5. **response.headers**: content type is JSON.
6. **response.body**: keys and sample types/values of the response are verified per DSL.

Fixed `sku-42` and product name let us observe changes clearly in the minimal exercise. For dynamic data, use DSL matchers for types/regex/formats to avoid over-constraining values meaningless to the consumer.

**Do not treat Java DTOs as contracts:** even if `ProductResponse` renames `available` in Java without compiler errors, generated tests must verify the JSON sent over HTTP against the active agreement.

## 7. Second contract DSL: handling a missing product

Create `src/test/resources/contracts/product/get_missing_product.groovy`:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    name "get_missing_product"
    description "Return a documented error when product is absent"

    request {
        method GET()
        urlPath("/products/missing")
        headers {
            accept(applicationJson())
        }
    }

    response {
        status NOT_FOUND()
        headers {
            contentType(applicationJson())
        }
        body(
            code: "PRODUCT_NOT_FOUND",
            message: "Product not found"
        )
    }
}
```

Error contracts protect behaviors consumers may rely on: 404 must not turn into 200 with an error body, and `code` must not vanish during an exception-handler refactor.

A common mistake is writing only the 200 contract, leaving the test suite green even as the consumer's 404 flow breaks. This minimal exercise uses **two interactions** to illustrate both success and error. In real APIs, add 400/401/403/409 or timeout/retry cases matching scenarios consumers actually handle.

## 8. Base class connecting generated tests with Spring

SCC generates Java tests, yet tests need to know how to send requests into the provider. The following base class starts the Spring context, injects the real MockMvc, and sets RestAssuredMockMvc as the target:

```java
package com.example.product;

import io.restassured.module.mockmvc.RestAssuredMockMvc;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
public abstract class ContractVerifierBase {

    @Autowired
    private MockMvc mockMvc;

    @BeforeEach
    public void setUpContractTarget() {
        RestAssuredMockMvc.mockMvc(mockMvc);
    }
}
```

The base class must:

- Live in the exact `com.example.product` package declared in `build.gradle`.
- Be extendable by generated tests.
- Configure an HTTP test target matching the plugin's test mode.
- Use the provider's real Spring context and converters, never constructing fake JSON responses manually.

If the plugin uses another test mode (e.g., a real HTTP port), the base class must switch to the corresponding target setup. Never mix RestAssured HTTP client and RestAssuredMockMvc across mismatched modes. The example above uses **MockMvc** and JUnit 5; across plugin versions, keep test framework/test mode consistent with generated sources.

In the minimal exercise, the controller returns deterministic data so no database fixtures are needed yet. If a provider uses PostgreSQL or JPA, the base class can initialize a test database and reset data before interactions. Never let generated tests depend on a production database.

## 9. From contracts to generated tests: running the right Gradle task

With the Gradle Wrapper present in the project, an illustrative run is:

```bash
./gradlew clean generateContractTests
./gradlew contractTest
```

On Windows PowerShell, use the matching wrapper:

```powershell
.\gradlew.bat clean generateContractTests
.\gradlew.bat contractTest
```

Meaning:

- `generateContractTests` reads the DSL and generates Java test sources.
- `contractTest` compiles and runs generated provider contract tests; this task must actually discover tests.
- `clean` wipes old outputs to avoid mixing generated tests from prior builds.

In some setups, `contractTest` depends automatically on the generation task; writing two separate steps here helps observe each phase's output clearly. Exact task names and output directories can differ with plugin versions or build customizations.

**Do not look solely at `BUILD SUCCESSFUL`.** Verify:

1. Both contract files were read by the plugin.
2. Generated test sources actually appeared in the build directory.
3. The `contractTest` task was **not** `SKIPPED` due to zero tests.
4. Test reports show both the success interaction and the 404 interaction ran.
5. No assertions were disabled or ignored in CI configuration.

If running `./gradlew test` succeeds, do not assume generated SCC tests ran too. Many setups have a dedicated `contractTest` task; inspect the project's actual task graph and test reports.

### Inspecting generated sources to understand the mechanism

Generated tests conceptually perform:

```text
GET /products/sku-42, Accept application/json
  → expect status 200
  → expect Content-Type application/json
  → expect JSON id/name/available per contract

GET /products/missing, Accept application/json
  → expect status 404
  → expect JSON code/message per contract
```

Exact generated class/method names and locations vary by contract name, plugin configuration, and version. Read generated sources to understand how DSL converts into assertions, yet edit the DSL or provider code to change behavior; never edit generated tests.

## 10. Proving red → green yourself instead of accepting a pre-green suite

This step catches cases where the test suite did not run or matchers are too loose.

**Step A — expected green state:** the provider returns `available: true` and the exact response body. Both corresponding contracts verify successfully.

**Step B — intentionally break the implementation:** in the controller, return a different field name or change the success status, for instance:

```java
// Example intentionally breaking the response to see generated tests FAIL.
return ResponseEntity.ok(
        Map.of(
            "id", "sku-42",
            "name", "Mechanical Keyboard",
            "isAvailable", true));
```

The contract demands key `available`, whereas the implementation emits `isAvailable`. Re-run `contractTest` and observe the JSON assertion mismatch. If the build stays green, check whether tests were truly generated, executed, and constrained on that field.

**Step C — fix the implementation:** restore the proper key/type `available: true`, then re-run generated provider tests. Once tests turn green, you have evidence the test suite detects the exact change intentionally introduced.

| Scenario | Expectation |
|---|---|
| Provider returns 200 and matching JSON | PASS |
| Provider returns 200 yet omits `available` | FAIL if contract constrains the field |
| Provider returns `"available": "true"` (string) instead of boolean | FAIL if contract checks boolean type |
| Provider returns 200 for ID `missing` | FAIL against the 404 contract |
| Plugin cannot find contract files | May generate zero tests; must catch as misconfiguration |

**GREEN is meaningful when tests actually executed and are capable of failing on discrepancies the contract must guard against.** A green empty task is not compatibility evidence.

## 11. Generating stubs from the same contract: two sides testing one commitment

Spring Cloud Contract generates more than provider tests. From the contract DSL, the plugin can also generate **stub mappings** that return sample responses to consumers.

Common tasks in Gradle SCC workflows:

```bash
./gradlew generateClientStubs
./gradlew verifierStubsJar
```

Once packaging and publication are configured, stub mappings are packaged into an artifact with classifier `stubs`, e.g. `product-provider-0.1.0-stubs.jar`. Exact output paths and publishing depend on the Gradle plugin/build configuration; producing a stub JAR in a build does not automatically publish the artifact to a Maven repository.

Flow:

```mermaid
flowchart TD
    A[Groovy Contract DSL] --> B[Spring Cloud Contract Gradle plugin]
    B --> C[Generated provider verification tests]
    B --> D[Generated stub mappings]
    C --> E[Real Spring MVC controller and Jackson]
    E --> F{Response matches contract?}
    F -->|Yes| G[Provider contract tests green]
    F -->|No| H[FAIL: fix provider or renegotiate contract]
    D --> I[Versioned stub JAR]
    I --> J[Consumer test with Stub Runner]
    J --> K[Consumer HTTP client and DTO verified]
```

Distinctions:

- **Provider generated tests green**: the provider build was verified to return responses per the DSL.
- **Consumer stub tests green**: the consumer's HTTP client interacts properly with DSL-derived stubs.
- **Both green**: provides evidence both sides honor the selected contract, yet does not prove all production conditions are right.

At this step, the consumer should use its real `RestClient`, `WebClient`, or HTTP gateway, swapping only the base URL to the stub server. Never mock the service returning Java DTOs directly, as that skips request method, path, headers, and JSON deserialization.

## 12. Consumers using stubs without running the real provider

Suppose `checkout-consumer` is a separate Spring Boot project. It has a client:

```java
public record ProductDto(
        String id, String name, boolean available) {}

public final class ProductGateway {
    private final RestClient client;

    public ProductGateway(RestClient client) {
        this.client = client;
    }

    public ProductDto find(String id) {
        return client.get()
                .uri("/products/{id}", id)
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .body(ProductDto.class);
    }
}
```

The consumer can use Spring Cloud Contract Stub Runner with the stub artifact published to Maven local or a test repository. Illustrative annotation:

```java
@SpringBootTest
@AutoConfigureStubRunner(
        ids = "com.example:product-provider:0.1.0:stubs",
        stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class ProductGatewayStubTest {
    // Configure ProductGateway pointing to the port assigned by Stub Runner.
    // Call find("sku-42") and assert id/name/available on the real DTO.
}
```

This is a directional skeleton, not a complete test: the consumer project needs the corresponding Stub Runner starter, the `stubs` artifact must be published to Maven local, and tests must retrieve the port allocated by Stub Runner. Hardcoding port 8080/8081 purely for illustration can cause port collisions during parallel CI runs.

In CI, pin an immutable stub version; avoid defaulting to the latest version. Consumer versions and provider/stub versions can evolve independently. What must be protected is **wire behavior**, not sharing the `ProductDto` class across two projects.

## 13. Test data and minimal isolation

The controller example uses fixed data, avoiding databases and authentication. When expanding to a real API, generated tests typically require:

- Product `sku-42` existing with agreed name and status.
- ID `missing` absent from the test database.
- Tenant, authorization, or availability rules established via fixtures.
- Data resettable between runs or isolated across parallel tests.

With Spring Cloud Contract, fixture preparation usually lives in the base test class, `@BeforeEach`, test services, or test setup hooks invoked from DSL/test hooks depending on tool version.

Never rely on a shared database already holding `sku-42` from a prior test run. Never call a real production database or identity provider to make tests pass. If fixtures vary by date/time, UUID, token, or test ordering, generated tests become flaky.

Cases such as short-lived tokens, dynamic timestamps, or market-driven prices should use suitable matchers and reproducible test data; never hardcode a production token or expired timestamp in a contract.

## 14. Bringing the minimal workflow into CI/CD

A small provider pipeline can be structured as:

```text
checkout commit
  -> resolve Gradle dependencies
  -> compile / run unit tests
  -> generateContractTests
  -> contractTest
  -> generateClientStubs / verifierStubsJar
  -> publish versioned stub artifact
  -> package immutable provider artifact
  -> deploy once other release conditions also pass
```

In multi-service projects, the consumer stage adds:

```text
resolve pinned stub version
  -> start Stub Runner
  -> call actual consumer HTTP client
  -> verify DTO / error handling
  -> publish consumer application artifact
```

If using Pact alongside SCC:

- Pact consumer tests generate Pact files from interactions the consumer actually needs.
- Pact provider verification and Pact Broker manage compatibility evidence across versions.
- `can-i-deploy` runs before deployment if the team uses the Pact Broker workflow.
- **Spring Cloud Contract generated tests/stub artifacts do not automatically become Pact verification results in the Broker.** To use Pact Broker for release decisions, design a corresponding Pact workflow rather than treating passing stub tests as published verification results.

A practical release policy: provider build/tests green, versioned stubs, and verified consumers—followed by smoke tests, migration checks, security checks, and compatibility checks against active deployed versions. Never promote a producer build to production solely because tests against the latest consumer passed if older consumers remain live.

## 15. Identifying the right layer on failure

| Symptom | Layer to inspect first | Resolution |
|---|---|---|
| Gradle cannot find SCC plugin | Plugin resolution / repositories / version | Verify plugin DSL and supported version set |
| SCC/JUnit dependencies fail to resolve | BOM/dependency management | Choose compatible Spring Boot/Cloud/SCC set |
| `generateContractTests` generates no tests | Contracts directory and DSL discovery | Verify `.groovy` files are in the right path with valid DSL |
| Generated tests fail to compile | Base class or test framework API | Match `baseClassForTests`, JUnit 5, and MockMvc target |
| Cannot inject MockMvc | Spring test context | Add `@SpringBootTest`, `@AutoConfigureMockMvc`, and test dependencies |
| 200 contract FAILS returning 404 | Data fixture or route | Seed the right ID and check `@GetMapping` |
| JSON field name differs | Jackson naming/annotations | Inspect raw JSON over HTTP; fix wire format or align contract |
| 404 test fails even when endpoint errors | Error handling/status/body | Check exception handler and real HTTP status |
| `contractTest` reports UP-TO-DATE yet unclear which tests ran | Task cache/reports | Inspect test reports and generated files; run clean when re-verifying |
| Stub JAR exists yet consumer cannot download | Unpublished or wrong GAV/classifier | Configure publication and pin exact artifact coordinates |
| Consumer stub test green, production broken | Stubs do not replace provider/runtime verification | Run real provider tests and appropriate environment/network tests |

Failures must be classified: Gradle/compilation errors are not contract mismatches; JSON/status mismatches are not Maven repository errors; missing tests are not successes. Accurate classification stops teams from loosening contracts just to erase red builds.

## 16. Self-check: what evidence lets us declare green?

Fill in the table below with results when **you** run the exercise in a sample project:

| Step | Evidence to observe | Recorded result |
|---|---|---|
| Place two contract DSLs | Two valid `.groovy` files in contracts directory | PASS/FAIL |
| Generate | Real generated test sources for the interactions | PASS/FAIL |
| Compile | Generated tests successfully extend base class | PASS/FAIL |
| Provider run | Both 200 success and 404 not-found execute | PASS/FAIL |
| Red check | Intentionally change key/status to make one test fail | PASS/FAIL |
| Green check | Restore implementation so contract tests pass | PASS/FAIL |
| Generate stubs | Mappings/stub JAR generated with explicit version | PASS/FAIL |
| Consumer stub test | Real HTTP client parses stub response | PASS/FAIL |
| CI trace | Know the exact commit/build that executed tests | PASS/FAIL |

If `contractTest` executes zero tests, do not mark provider run as PASS. If consumer stub tests only mock `ProductGateway`, they have not proven the client sends HTTP requests. If provider and consumer have different Jackson settings, verify the serialization/deserialization boundary rather than comparing Java objects.

### Small extension exercise

1. Add field `unitPrice` (JSON number) newly needed by `checkout-consumer`; both teams align on optionality and sample values.
2. Add a new contract for the consumer needing prices while keeping the old contract for un-upgraded clients.
3. Run generated tests to verify the provider still satisfies both.
4. Try changing `unitPrice` to a string to see which test turns red.
5. Remove the old field/behavior only once active consumer versions no longer use it.

## 17. Pre-completion checklist

- [ ] A Spring Boot provider and real HTTP endpoint exist.
- [ ] Contract DSLs live in the directory watched by the plugin.
- [ ] Requests, response statuses, headers, and JSON bodies are clearly specified.
- [ ] A base class exists for generated tests with an appropriate HTTP test target.
- [ ] Inspected generated sources without hand-editing them.
- [ ] The `contractTest` task executes real tests, not an empty green task.
- [ ] Intentionally introduced at least one defect to prove assertions catch mismatches.
- [ ] Fixed the defect and achieved a green provider contract test suite.
- [ ] Understand how stubs are generated and the conditions for consumers to download versioned artifacts.
- [ ] Do not confuse green SCC stub tests with Pact Broker `can-i-deploy` or production verification.

**Core takeaway:** a trustworthy minimal workflow is not "write a Groovy file and get a green build". It is **agreed contract → generated tests appear → real Spring provider tested → discrepancy fails tests → proper fix passes tests → stubs generated from the same commitment for consumers to test**. Understanding this chain of evidence lets you scale to isolated data, versioning, multiple consumers, and CI/CD without mistaking a passing build task for a verified integration.
