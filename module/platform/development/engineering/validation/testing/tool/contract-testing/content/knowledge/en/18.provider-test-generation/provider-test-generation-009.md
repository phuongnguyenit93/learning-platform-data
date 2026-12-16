# Inspecting Generated Code Without Direct Editing

In Spring Cloud Contract, an HTTP contract file can be converted into Java test code running with JUnit, Spring Test, and an HTTP adapter. This test code is called a **generated provider test**: it is an artifact of code generation, not logic maintained directly by the development team. When a generated test fails, a common reflex is opening the generated Java file to change the URL, adjust a body matcher, add an annotation, or temporarily drop an assertion to make the build green. That approach is dangerous because the next code generation pass can overwrite every edit.

For Java/Spring applications, the reliable workflow is **reading generated code to understand what the tool actually checks; fixing the source that produced that code or fixing the provider implementation; then regenerating and verifying the outcome**. The source to fix may be the contract Groovy/YAML DSL, plugin configuration, provider test base class, test fixtures, dependency versions, or the provider's controller/service.

This lesson belongs to the **Provider Test Generation** chapter within contract testing automation using Spring Cloud Contract, Pact JVM, Pact Broker, and CI/CD. The focus is the technique of **inspecting generated code without editing it directly**: tracing the path from contract to test, pinpointing each error layer, using diffs, and preserving build reproducibility. Examples use `catalog-service` as provider and `order-service` as consumer.

> **Principle:** Generated tests are inspectable evidence, not a source of truth to edit by hand. Every change meant to survive the next build must live in the proper source.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish contract source, generated provider tests, provider test base classes, implementations, and stub artifacts.
2. Explain why editing generated tests directly creates false confidence.
3. Locate and read generated tests in Maven/Gradle without relying on one path hardcoded for every version.
4. Cross-check request method, URL, query, headers, body, and response expectations in DSL against generated code.
5. Check JUnit framework, HTTP test mode, inheritance, imports, and dependencies in generated code.
6. Diagnose errors from contract discovery, code generation, compilation, and test execution through assertion mismatches.
7. Know when to edit contract DSL, plugin configuration, base class, provider fixtures, or the real application.
8. Design a regenerate/readback/diff workflow without touching the generated directory by hand.
9. Use test reports and generated test counts to detect skipped or missing tests.
10. Set CI/CD guardrails so green builds genuinely carry provider verification evidence.

## 2. What is a generated provider test?

Suppose `order-service` needs `catalog-service` to satisfy:

```http
GET /api/products/KB-42
Accept: application/json
```

Expected response:

```json
{
  "id": "KB-42",
  "name": "Mechanical Keyboard",
  "available": true
}
```

The team describes the interaction in Spring Cloud Contract DSL:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Fetch an available product"

    request {
        method GET()
        url("/api/products/KB-42")
        headers {
            header("Accept", "application/json")
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            id: "KB-42",
            name: "Mechanical Keyboard",
            available: true
        )
    }
}
```

When the Spring Cloud Contract plugin processes this contract, it can generate a Java test that logically:

1. Prepares the test environment via the base class.
2. Sends HTTP GET to `/api/products/KB-42`.
3. Sends header `Accept: application/json`.
4. Receives the real provider's response inside the test context.
5. Verifies HTTP status 200.
6. Verifies Content-Type and JSON body against the contract.
7. Fails if the implementation does not comply.

A **pseudocode** snippet illustrating behavior, not byte-for-byte source guaranteed by the plugin:

```java
@Test
void shouldFetchAvailableProduct() {
    given()
        .header("Accept", "application/json")
    .when()
        .get("/api/products/KB-42")
    .then()
        .statusCode(200)
        .body("id", equalTo("KB-42"))
        .body("name", equalTo("Mechanical Keyboard"))
        .body("available", equalTo(true));
}
```

Actual class names, methods, annotations, imports, and assertion APIs vary by **Spring Cloud Contract version, test framework, test mode, and templates**. We read generated source to see how the plugin interpreted the DSL, not to compare against an imagined template.

### What generated tests can prove

When provider tests actually compile and execute against the right implementation, a PASS proves **the selected interactions** are satisfied within the configured test environment. It does not automatically prove:
- Every provider endpoint is tested.
- Unspecified consumer interactions are compatible.
- Production is deploying the exact artifact just verified.
- Business invariants, performance, security, and idempotency are all sound.
- Skipped/ignored/in-progress tests have been verified.

Therefore, reading generated code must go hand in hand with checking **test counts and execution reports**, not just seeing that a Java file exists.

## 3. Source vs. artifact: distinguishing ownership

```mermaid
flowchart TD
    C["Contract DSL: Groovy or YAML"]
    P["SCC Gradle/Maven plugin + configuration"]
    G["Generated Java provider tests"]
    B["Base class / provider state / test fixtures"]
    A["Spring provider implementation"]
    R["JUnit / Spring Test runtime"]
    O["Test report PASS/FAIL/SKIPPED"]
    S["Stub artifact for consumer"]

    C --> P
    P --> G
    P --> S
    G --> R
    B --> R
    A --> R
    R --> O
```

Each component has a distinct owner:

| Component | Edit directly? | When to edit? |
|---|---|---|
| Contract `*.groovy` or `*.yml` | **Yes**, via review | Request/response expectations or matchers are wrong |
| Gradle/Maven plugin configuration | **Yes**, via review | Base class, package, test mode, generation task, contract location |
| Provider test base class | **Yes**, via review | Spring context, HTTP target, setup, and provider state |
| Test fixtures/test configuration | **Yes**, via review | Bad, flaky, or non-isolated data |
| Provider controller/service/serializer | **Yes**, via review | Implementation fails to meet a valid contract |
| Generated Java test | **No** | Only read/inspect/diff; never edit by hand |
| Generated stub mapping/artifact | **No** | Edit contract source or generation config and regenerate |
| Test report | **No** | Read to verify which tests ran and actual results |

Do not confuse `generated test` with `provider test base class`. The base class is **developer-owned source code**, typically in `src/test/java`. Generated tests **extend or call** that base class, while generated files themselves live in a plugin-managed build output directory.

## 4. Why not edit generated code directly?

There are at least seven risks.

### 4.1. Changes vanish on the next generation pass

A developer edits an assertion in `build/generated-test-sources/.../ProductTest.java`. On the next clean build, the plugin regenerates the file from the original contract and overwrites the edit. Local passes, CI fails; same commit yet non-reproducible results.

### 4.2. Source of truth splits in two

The contract specifies `GET` while the developer edits the generated test to `POST`. Now:
- Contract source still specifies GET.
- Local generated test specifies POST.
- Stubs may still specify GET.
- Consumer tests and provider verification no longer share the same spec.

A pipeline can pass while proving something different from the contract consumers rely on.

### 4.3. Build caches mask unmanaged edits

Generated outputs are treated as derived from inputs. Hand-editing outputs without changing inputs leaves Gradle/Maven with no reliable basis to reproduce and cache results. Builds on another machine do not carry those edits.

### 4.4. Reviews miss edits because files are uncommitted

Many projects ignore generated sources in Git. Edits under `build/` or `target/` may exist solely on one developer's machine and never appear in pull requests. Reviewers assume the contract is untouched.

### 4.5. Editing assertions can mask breaking changes

The provider returns HTTP 200 while the contract requires 201. A developer changes `statusCode(201)` in the generated test to `statusCode(200)` to pass. That merely proves **the test was weakened**, not that consumers handle the new status.

### 4.6. Editing generated tests leaves stubs unchanged

Provider verification gets "patched" in generated code, while Stub Runner keeps serving responses from the DSL. Consumer and provider can both have green tests checking two incompatible behaviors.

### 4.7. Does not scale across many contracts

A suite has 200 generated tests. Patching tests one by one creates maintenance debt, breaks whenever plugin versions shift, and makes generation non-deterministic. Fixing the DSL/matcher/base class applies consistently across the suite.

**Reading generated code is analysis; editing generated code is an unmaintainable mutation.**

## 5. Where to find generated tests

Paths depend on plugin, Gradle/Maven version, and configuration.

Common **reference** locations:

```text
Gradle:
  <project>/build/generated-test-sources/contracts/...

Maven:
  <project>/target/generated-test-sources/contracts/...
```

Folder names and packages must not be treated as immutable APIs. Rely on task/goal outputs and your project's actual configuration. Some plugin versions or custom build logic alter generated directories, test naming, and source sets.

### Discovery flow by build system

With Gradle:
1. Identify the provider subproject, e.g., `:catalog-service`.
2. Identify the generation task registered by the plugin, commonly named `generateContractTests`.
3. Inspect the project's contract source and generated source directory config.
4. Read the generated Java corresponding to the contract under investigation.
5. Confirm that file is actually wired into the right `test` source set/task.

With Maven:
1. Identify the provider module.
2. Inspect `spring-cloud-contract-maven-plugin` and the `generateTests` goal in the lifecycle.
3. Inspect build output for generation and test source registration.
4. Read the generated Java corresponding to the contract.
5. Confirm Maven compiler/Surefire or the test runner actually executes that test.

Common project commands to regenerate outputs are shown as **instructional examples**, not commands run while authoring this lesson:

```shell
# Gradle example, depending on project/plugin version:
./gradlew :catalog-service:generateContractTests
./gradlew :catalog-service:test

# Maven provider module example:
mvn test
```

If a task/goal does not exist, do not invent placeholder names. Check the exact plugin/version applied and the actual task graph.

## 6. Rules for reading generated tests in order

When opening generated Java, inspect from the outside in:

1. **Package/class name and source location:** Does it belong to the provider module and contract in question?
2. **Annotations and test framework:** JUnit Jupiter or JUnit 4? Will the test engine discover the method?
3. **Inheritance:** Does the test extend the right provider base class?
4. **Lifecycle/setup:** Does the base class boot the Spring context and configure the HTTP adapter?
5. **Request:** Do method, URL/path, query, headers, and body match the DSL?
6. **Response assertions:** Do status, headers, JSON/XML fields, and matching rules match expectations?
7. **Provider state data:** Does the test have preconditions for the endpoint to return the required response?
8. **Execution:** Is there a test report for that exact test/class/build version?

A Java file sitting in the generated directory alone does not prove step 8 happened.

### Quick inspection checklist table

| Check item | Question | Where to fix if wrong |
|---|---|---|
| Test class/package | Is the generated class in the right namespace? | Plugin package/base class config |
| Parent class | Does it extend the right base class? | `baseClassForTests`/mappings |
| Test annotations | Does the JUnit engine discover it? | Test framework/plugin/test dependencies |
| HTTP target | Right Spring context or random port? | Base class, test mode |
| Request method | Are GET/POST/PATCH right? | Contract DSL |
| Request path/query | Are URL and parameters right? | Contract DSL/URL matching |
| Request headers/body | Are media types and JSON types right? | Contract DSL/matchers |
| Response assertions | Are status, header, body rules right? | Contract DSL |
| Provider state | Do entity fixtures exist and commit? | Base class, fixtures |
| Test execution | Did it run and PASS? | Task graph, runner, source set |
| Implementation | Does the provider differ from the agreed contract? | Controller/service/serializer |

## 7. Reading method and URL in generated requests

Contract source:

```groovy
Contract.make {
    request {
        method GET()
        url("/api/products/KB-42")
    }
    response {
        status OK()
    }
}
```

Generated Java may contain an equivalent call:

```java
// Illustrative pseudocode, not exact plugin output.
get("/api/products/KB-42");
```

If the generated test sends `/products/KB-42` instead, check:
- Did the DSL define the wrong `url` or `urlPath`?
- Is there a path prefix configured in the test target/base class?
- Does the application have a different servlet context path or proxy prefix?
- Did the plugin/template change after a version upgrade?

**Do not edit the path string in the generated file.** If the contract is wrong, fix the contract; if target/base path is wrong, fix configuration; if provider mappings diverge from a valid contract, fix the provider.

### When the HTTP method changes

The consumer expects GET, yet the provider implementation only supports POST. The generated GET test returns 405. This may be a real breaking change. Editing the generated test to POST so it passes hides the bug. To evolve properly:
1. Identify consumer versions still using GET.
2. Keep GET during the support window or version the endpoint.
3. Add a new contract for POST if needed.
4. Verify both during the overlap period per policy.
5. Retire GET only when older consumers no longer need it.

## 8. Reading query parameters

Contract:

```groovy
request {
    method GET()
    urlPath("/api/products") {
        queryParameters {
            parameter("category", "keyboards")
            parameter("page", "0")
            parameter("size", "2")
            parameter("sort", "price,asc")
        }
    }
}
```

The generated request must pass these parameters to the endpoint. A common failure is the provider controller renaming `page` to `pageIndex`, or a test adapter encoding `sort=price,asc` into a percent-encoded comma string.

When comparing:
- **Query parameter names** are dependencies: `page` differs from `pageIndex`.
- Initial wire values are text; Spring controllers can bind them to int/boolean.
- Repeated parameters can differ from comma-separated parameter values.
- Absent queries and empty queries can carry different semantics.
- Order among distinct parameter keys rarely matters; order of repeated sort keys can matter.
- URL encoding must align with real HTTP clients.

If generated tests look different in raw URL encoding while preserving the same logical query values, inspect matcher/adapter behavior rather than hand-editing the generated string.

### Default queries

If the DSL always sends `sort=price,asc`, it never tests behavior when the consumer **omits sort**. If default sorting is a consumer dependency, write a dedicated contract for requests without `sort` rather than editing generated requests to strip the parameter temporarily.

## 9. Reading headers and content negotiation

Contract:

```groovy
request {
    method POST()
    url("/api/reservations")
    headers {
        contentType(applicationJson())
        header("Accept", "application/json")
        header("X-Correlation-Id", "req-71a")
    }
    body(productId: "KB-42", quantity: 2)
}
```

Generated requests must attach headers matching semantics:
- `Content-Type` indicates the request body format.
- `Accept` indicates the response format the consumer expects.
- `X-Correlation-Id` is metadata if required by the provider contract.

If the provider returns 415:
- Check whether the generated request sends the right `Content-Type`.
- Check controller `consumes` and `HttpMessageConverter`.
- Check whether the contract describes the media type real clients send.
- Check whether the plugin/test adapter alters `Content-Type` due to the body serializer.

Do not patch by adding `Content-Type` directly in generated Java. If the contract mandates JSON yet DSL lacks the header, fix the DSL. If the contract already has the header yet the base test adapter lacks setup, fix the base/configuration. If the provider fails to support JSON as committed, fix the implementation.

### Case sensitivity of header names

Per HTTP semantics, header names are case-insensitive. Seeing `content-type` instead of `Content-Type` in generated code is generally not a breaking change. Header values follow their own rules; never blindly lowercase all header values.

### Dynamic headers

Correlation IDs, request IDs, or auth tokens can vary in practice. Use appropriate fixtures/matchers in contract source. Never hardcode real secrets into generated files, test fixtures, or CI logs.

## 10. Reading JSON bodies and matchers

Contract source:

```groovy
request {
    method POST()
    url("/api/reservations")
    headers {
        contentType(applicationJson())
    }
    body(
        productId: "KB-42",
        quantity: 2,
        dryRun: false,
        labels: ["checkout", "priority"]
    )
}
```

Generated tests may send equivalent JSON:

```json
{
  "productId": "KB-42",
  "quantity": 2,
  "dryRun": false,
  "labels": ["checkout", "priority"]
}
```

**JSON numbers, strings, booleans, and null are distinct types.** Generated source may contain multi-line escaped JSON string literals; when reading, inspect the serialized wire payload rather than just Java quote escaping.

| Field | Correct type | Common bug |
|---|---|---|
| `productId` | string | Renamed to unsupported `sku` |
| `quantity` | number | Serialized as string `"2"` |
| `dryRun` | boolean | Serialized as string `"false"` |
| `labels` | array | Turned into CSV string |
| `note` | nullable or absent per contract | Conflating null with missing field |
| `address` | nested object | Flattening breaks provider binding |

If generated tests check `quantity` with a type-only matcher, they may miss negative or zero quantities. That is not necessarily a plugin bug: matchers verify only what DSL specifies. Add appropriate contract cases/validation tests.

### Putting matchers in the right place

Spring Cloud Contract DSL supports `bodyMatchers` to describe how JSON fields match:

```groovy
response {
    status OK()
    body(
        id: "KB-42",
        available: true
    )
    bodyMatchers {
        jsonPath('$.id', byRegex('[A-Z]{2}-[0-9]+'))
        jsonPath('$.available', byType())
    }
}
```

This is an illustrative DSL example; matcher syntax and how it applies to generated tests/stubs must fit your active SCC release. When inspecting generated Java, ask:
- Did the regex translate into the expected assertion?
- Is any field matched too broadly or too strictly?
- Were critical assertions dropped due to ignore/traversal config?
- Does the contract express producer/consumer values in the right direction?

**Never edit regexes inside generated Java.** If a regex is wrong, fix the matcher in the contract. If a generated producer value is invalid for provider state, fix the example/fixture in the DSL or test setup.

## 11. Matching responses: status, headers, and body

Contract:

```groovy
response {
    status CREATED()
    headers {
        contentType(applicationJson())
    }
    body(
        reservationId: "R-900",
        status: "RESERVED"
    )
}
```

Generated tests must include corresponding assertions for:
1. HTTP status 201.
2. Response `Content-Type` `application/json` per configured matching.
3. JSON field `reservationId`.
4. JSON field `status`.

If the provider returns HTTP 200, the generated test can fail even with the right body. That is a valuable mismatch if consumers treat 201 differently from 200. Changing the generated assertion to 200 just makes "the test green" without making the contract compatible.

### Response bodies with dynamic values

When the provider generates a fresh UUID, do not lock `R-900` literally if the contract only requires UUID format. Update the matcher/producer example in the DSL. Generated tests may use regex or type matchers; exact rendering depends on the plugin. Do not force the provider to return a fixed UUID just to pass tests if business rules require dynamic IDs.

### Arrays and ordering

Responses containing arrays may depend on item order. Type-only matchers verify element shapes without proving business sort order. If consumers require sorted results, use fixtures that expose sorting bugs plus appropriate assertions/integration tests; never manually edit generated tests to inject sort assertions that exist only in output.

## 12. Generated test classes and the provider base class

A generated test class can extend a developer-written base class:

```java
// Illustrative structural form:
public class GetProductTest extends ContractVerifierBase {

    @Test
    void validate_getProduct() {
        // HTTP request and assertions generated by plugin.
    }
}
```

`ContractVerifierBase` is where developers centrally manage:
- Starting the application context.
- Configuring the request-sending adapter.
- Setting up provider states and test fixtures.
- Stubbing out-of-boundary dependencies.
- Configuring serialization, profiles, or test security contexts.
- Cleaning up data with clear ownership.

Example JUnit Jupiter base class for Spring Boot MockMvc mode:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
public abstract class ContractVerifierBase {

    @Autowired
    WebApplicationContext webApplicationContext;

    @BeforeEach
    void configureMockMvc() {
        RestAssuredMockMvc.webAppContextSetup(webApplicationContext);
    }
}
```

This code illustrates one specific framework/test mode combination, not a mandatory template. Generated Java must be read to confirm the exact adapter and lifecycle. If the plugin generates tests for HTTP random port mode, the MockMvc setup above is not the right target.

### Do not edit the base class when the bug belongs in the contract

If the DSL specifies `GET /api/products/KB-42` yet developers want `/v2/products/KB-42`, never add a URL rewrite inside the base class just to pass. Contract source and provider implementation must reflect API changes. The base class serves **test infrastructure**, not a layer to hide breaking changes.

## 13. JUnit Jupiter, JUnit 4, and test discovery

Generated Java may use:
- JUnit Jupiter annotations such as `@Test` and `@BeforeEach`.
- JUnit 4 annotations/lifecycles in older projects.
- Templates/imports matching RestAssured, Spring Test, or other adapters.

When generated source compiles yet JUnit reports show zero tests, check:
1. Is the plugin generating tests for the framework the project runs?
2. Is the test engine on the test runtime classpath?
3. Is Gradle `useJUnitPlatform()` enabled when required?
4. Is the generated source directory added to the test source set?
5. Does the test task filter out packages/classes?
6. Do naming conventions/test includes exclude generated tests?

Never add `@Test` inside a generated file as a "quick fix." Fix test generation or runner configuration so all builds discover tests reliably.

### Avoid JUnit version mismatches

A base class using `org.junit.jupiter.api.BeforeEach` while generated tests use JUnit 4 may not apply lifecycle methods as expected. Consequently, the HTTP target stays uninitialized and tests fail at runtime. Fix the generator/test framework setting or base class to a supported combination; never edit annotations in generated output.

## 14. HTTP test mode: MockMvc, WebTestClient, or real server?

Spring Cloud Contract supports multiple HTTP testing modes depending on version, such as MockMvc, WebTestClient, or explicit HTTP targets. Each mode traverses a different layer.

| Mode/adapter | Request path | What to verify |
|---|---|---|
| RestAssured MockMvc | Spring MVC mock web context | Controllers, converters, filters loaded by test mode |
| WebTestClient | Reactive/mock or HTTP per setup | WebFlux bindings and responses |
| Explicit HTTP target | Server with real port and hostname | Right target, server startup, network path |
| Custom adapter/template | Project-specific | Generated assertions and lifecycle remain valid |

A test running through MockMvc does not necessarily test every part of an embedded HTTP server or reverse proxy. A test running over a random port needs committed fixtures so server threads can see them.

If generated tests invoke an API while the base class configures the wrong adapter, fix `testMode`/base class. **Never swap calls inside generated methods** because they will be regenerated.

### Dynamic ports

For parallel execution, test servers commonly use random ports. With Pact provider verification or other HTTP targets, the target must fetch the test server's actual port. Never hardcode `localhost:8080` in generated code. With multi-fork builds, fixed ports risk hitting another test's server.

## 15. Check provider state and fixtures, never edit generated tests

A GET contract requires `KB-42` to exist. The generated test only sends GET and asserts the response; it does not create database rows unless base/test setup supplies them.

Example fixture:

```java
@BeforeEach
void prepareProduct() {
    fixtures.ensureProduct(
        "KB-42",
        "Mechanical Keyboard",
        true
    );
}
```

If the provider returns 404, possible causes include:
- Product fixture was not created.
- Fixture was created in an uncommitted transaction.
- Test target points to the wrong database/tenant.
- Provider state setup was not invoked.
- Another test's fixture deleted the record.
- Wrong controller mapping.
- Contract ID differs from fixture ID.

Never edit the generated test to assert 404. First verify whether the contract request and response reflect business requirements, then prepare the matching state.

### Avoid wiping the entire database during parallel runs

`repository.deleteAll()` in test setup can delete another test's data. Use namespaces/test-run IDs, dedicated schemas, or resource locks when sharing is unavoidable. Generated tests are not the place to manage cleanup; fix fixtures/base class.

### Transaction boundaries

With `@SpringBootTest(webEnvironment = RANDOM_PORT)`, HTTP requests usually run on a different thread and transaction than the test thread. A fixture living solely in an uncommitted transaction may be invisible to the application. Fix transaction setup/commit/cleanup rather than altering generated assertions.

## 16. Separating error layers: from discovery to verification

```mermaid
flowchart TD
    A["Contract DSL"]
    B{"Plugin finds contract?"}
    C{"Generation succeeds?"}
    D{"Generated Java compiles?"}
    E{"JUnit discovers test?"}
    F{"Spring context and target run?"}
    G{"HTTP response matches contract?"}
    H["Verified PASS"]
    X["Fix appropriate source"]

    A --> B
    B -->|"No"| X
    B -->|"Yes"| C
    C -->|"No"| X
    C -->|"Yes"| D
    D -->|"No"| X
    D -->|"Yes"| E
    E -->|"No"| X
    E -->|"Yes"| F
    F -->|"No"| X
    F -->|"Yes"| G
    G -->|"No"| X
    G -->|"Yes"| H
```

Each error needs fixing at a different layer. Never apply one blanket "fix" of editing generated Java.

| Stage | Symptom | Area to investigate |
|---|---|---|
| Contract discovery | No generated tests | Source path, file pattern, included/excluded contracts |
| DSL parsing | Syntax error, unknown method | DSL syntax, plugin version |
| Generation | Wrong class/method created | Plugin config, templates, naming |
| Test compilation | Missing symbol/import | Verifier dependencies, test framework, classpath |
| Test discovery | Compiles PASS yet 0 tests | JUnit engine, task/source set, filters |
| Spring context | Failed to load ApplicationContext | Test profile, base class, beans/dependencies |
| HTTP target | Connection refused, wrong server | Port, host, adapter, base class |
| Provider state | 404/missing record | Fixtures, transactions, tenants |
| Request binding | 400/405/415 | Method, path, query, headers, body |
| Assertions | Response status/header/body mismatch | Contract vs implementation |
| CI publication | Tests PASS yet results/stubs missing | Publish task, version, credentials, artifact path |

## 17. Case study: 404 after regenerating

### Situation

Contract:

```groovy
Contract.make {
    request {
        method GET()
        url("/api/products/KB-42")
    }
    response {
        status OK()
        body(id: "KB-42")
    }
}
```

Generated test calls `GET /api/products/KB-42`. Provider returns 404.

### How to investigate without editing the generated file

1. Read generated source: request path matches DSL.
2. Inspect controller: real mapping is `/api/products/{id}`.
3. Inspect state fixtures: product `KB-42` does not exist yet.
4. Add the fixture in provider test setup.
5. Regenerate tests (if generation inputs changed) and run the verifier.
6. Verify 200 response and proper body.

### Anti-pattern

Editing the generated test to `statusCode(404)` turns the test green while breaking the contract. Changing the generated URL to a random existing ID fails to protect consumers needing `KB-42` in the published state.

### What if the contract itself is wrong?

If the endpoint was designed as `/v2/products/{id}` and consumers agreed to migrate, update the contract source and consumer client/tests per the migration plan. Never change paths solely inside generated tests.

## 18. Case study: 201 vs 200

`order-service` needs to create orders; the contract requires:

```http
POST /api/orders
Content-Type: application/json

{"customerId":"C-17"}
```

Expected response: `201 Created` with `Location` or body per API policy.

The provider implementation returns 200. Generated assertions fail.

Resolution path:
- Confirm whether consumers depend on 201.
- If 201 is the agreed contract, fix the controller with `ResponseEntity.status(HttpStatus.CREATED)` or equivalent.
- If the provider wants to switch to 200, assess breaking changes with deployed consumers before editing the DSL.
- Once decided, edit **contract source and/or implementation**, regenerate, and verify.

Never change `statusCode(201)` to `statusCode(200)` in generated code, because stubs may still serve 201 and a clean build restores the old assertion.

## 19. Case study: matchers too strict or too broad

A contract response produces dynamic IDs:

```json
{"orderId":"O-638129","status":"CREATED"}
```

The generated test matches exact `orderId = O-638129`. The real provider generates a new ID each time, so tests fail.

### How to fix

If consumers only need IDs of a specific format:
1. Edit the response matcher in the DSL to allow valid patterns.
2. Provide matching producer/consumer examples.
3. Ensure the matcher does not accidentally allow empty strings or null.
4. Regenerate tests.
5. Read regenerated assertions to confirm matching rules are right.
6. Run provider verification.

Conceptual pattern:

```groovy
response {
    status CREATED()
    body(orderId: "O-638129", status: "CREATED")
    bodyMatchers {
        jsonPath('$.orderId', byRegex('O-[0-9]+'))
    }
}
```

This is a condensed syntax example; verify against your active SCC release. Matcher `O-[0-9]+` checks format only; it does not prove IDs are persisted or unique.

### Overly broad matchers

If generated tests only check "orderId is a string," the provider can return `"unknown"` and pass. When consumers rely on prefixes/formats, contract matchers must stay tight enough. Tighten constraints in **DSL source**, rather than adding temporary assertions into generated Java.

## 20. Case study: generated tests fail to compile

A team upgrades Spring Boot or the Spring Cloud Contract plugin. Generation succeeds, yet the Java compiler reports:
- Cannot find symbol for a matcher/helper.
- RestAssured package does not exist.
- Wrong JUnit annotation imports.
- Base class not found.
- `NoSuchMethodError` appearing at runtime.

Investigation:

1. Read imports in the generated file to see which classes are required.
2. Read `extends` and method calls to identify the API the plugin generates.
3. Identify test dependencies compatible with the plugin version.
4. Check test scope/classpath and version alignment.
5. Fix Gradle/Maven dependencies or test framework configuration.
6. Regenerate and run test compilation.
7. Never alter imports or method names in generated output.

### Plugins and verifier libraries serve different roles

- The plugin is the build-time test generation tool.
- Verifier/test libraries are APIs needed by generated Java at compile/run time.
- JUnit runners and Spring Test provide the execution runtime.
- The base class connects runtime to the provider.

Having the plugin without verifier dependencies still causes compile errors. Adding test libraries into production `implementation` just to clear compile errors is rarely right; dependencies belong in appropriate test scopes.

## 21. Provider base class using the wrong package

Suppose plugin config points to:

```text
com.example.catalog.contract.ContractVerifierBase
```

yet the actual class sits in package:

```text
com.example.catalog.testing.ContractVerifierBase
```

The generated class extends a nonexistent name and fails compilation. **The source to fix is plugin config or the developer-owned base class package.** Never edit `extends` inside generated Java.

An illustrative Gradle Groovy DSL snippet:

```groovy
contracts {
    baseClassForTests =
        "com.example.catalog.contract.ContractVerifierBase"
}
```

Property syntax, test framework, and package mappings depend on SCC plugin version. If contract groups need different base classes, plugins usually support package/path mapping config; choose supported mechanisms rather than patching each generated class.

### When can a base class be shared?

Only share one base class across contracts when they truly share test setup. If contract endpoints require completely different security profiles or messaging setups, split base classes by scope. Never litter generated tests with `if` blocks.

## 22. Why can generated source and stub artifacts drift?

Provider tests and consumer stubs may both come from contracts, yet:
- Generation tasks belong to different lifecycles.
- Files are marked ignored or in-progress.
- One task uses stale cached output.
- Stub artifacts are published from a different build/version.
- Teams edit stub mappings directly instead of DSL.
- Matcher semantics for consumers/stubs and provider-generated tests can differ.

Thus, a passing provider test does not automatically guarantee consumers run the right stub artifact. You must:
1. Confirm which contract source version was used.
2. Confirm tests and stubs come from the same commit/inputs per policy.
3. Inspect output artifacts and publication provenance.
4. Pin stub versions for consumer tests or use explicit selectors.
5. Avoid non-reproducible mutable `latest`.

### Notes on in-progress and ignored contracts

An `inProgress()` contract in Spring Cloud Contract can generate a stub without generating a corresponding provider test. An `ignored()` contract reduces/skips verification per plugin rules; exact behavior of generated/skipped tests and stubs must be checked per version. **Presence of a stub is not evidence that the provider is verified.**

Do not treat generated Java file count as the sole denominator when ignored/in-progress/excluded contracts exist.

## 23. Reading diffs of generated code for the right purpose

When editing DSL or upgrading plugin versions, comparing generated code before and after is helpful:

```text
Before:
  GET /api/products/KB-42
  response.status = 200
  assertion: $.available is boolean

After:
  GET /api/products/KB-42
  response.status = 200
  assertion: $.available matches true
```

Questions to ask:
- Did the diff come from DSL source changes or plugin version/template changes?
- Are new assertions stronger or weaker relative to consumer needs?
- Did `Content-Type` or required field checks disappear?
- Did JUnit imports, test mode, or base class change?
- Did test method counts rise or drop unexpectedly?
- Were any contracts dropped after changing selectors/filters?

A diff is valuable solely **to review input impact**. Never commit manual edits into generated directories pretending that diff is a contract source update.

### Git and generated files

Many projects put `build/` and `target/` in ignore rules. That fits well when artifacts regenerate reliably. In systems forced to commit generated code for special reasons, still ensure:
- Only the official generator updates outputs.
- Reviewers verify outputs match inputs.
- CI checks that regeneration produces no unexpected diffs.
- No edits to generated files are allowed without matching source edits.

The rule "do not edit directly" holds even when generated files are version-controlled.

## 24. Never edit generated files even to add assertions

Suppose generated tests assert only JSON field `status`, yet the team wants to verify sort order or array length.

Do not write extra assertions inside generated methods. Proper paths:
1. Edit the response matcher DSL if it can express the dependency.
2. Add a dedicated contract interaction for that behavior.
3. Use provider fixtures with sufficiently distinguishing data.
4. Write a **developer-owned integration test** under `src/test/java` for multi-request invariants.
5. If framework behavior must change, use plugin-supported templates/extensions managed as source.
6. Have CI run both generated provider tests and supplementary integration tests.

Supplementary manual tests can be completely reasonable; what is unreasonable is editing generated output that lacks a maintainable source.

### Example of a multi-request invariant

If consumers need stable pagination:
- Contracts for page 0 and page 1 verify response structure.
- A separate integration test fetches both pages and compares IDs to prevent duplicates/skips.
- Provider fixtures include duplicate sort keys to expose tie-breaker bugs.

Generated contract tests should not become dumping grounds for all non-contract test logic.

## 25. Auditing generated code with a "traceability matrix"

A matrix helps confirm every requirement has evidence.

| Consumer need | DSL source | Generated check | Runtime evidence | Action if missing |
|---|---|---|---|---|
| GET exact path | method/url | Request invocation | Test executed | Fix DSL/target mapping |
| Send Accept header | request.headers | Request header | HTTP call/interaction | Fix DSL/client |
| Receive JSON 200 | response.status/headers | Status/media matcher | Test PASS | Fix contract/provider |
| String product ID | response.body/matcher | JSON assertion | Test PASS | Fix matcher |
| Product exists | Provider state/fixture | Base class setup | Request 200 | Fix fixture |
| No secret fields leaked | Response matcher/security tests | Assertion or extra test | Report PASS | Add test |
| Consumer client serializes properly | Consumer Pact/Stub Runner test | Not in provider generated source | Consumer test report | Fix consumer test |
| Deployed version compatible | Broker/stub workflow | Not in test method | Release gate result | Fix CI/selectors |

The goal is not having a generated assertion for every criterion. The goal is **every critical dependency has an inspection point and an appropriate kind of evidence**.

## 26. Role of Pact JVM in comparison

Pact JVM does not use the same mechanism of "generating Java provider tests from SCC Groovy DSL." In Pact:
- Consumer tests use a Pact mock server to produce Pact artifacts.
- The provider verifier reads Pacts and checks the implementation against interactions.
- Provider state handlers prepare data.
- Pact Broker manages Pacts/verification results by version.

Still, the **never edit derived output** principle applies:
- Do not edit Pact JSON generated by consumer tests to mask request mismatches.
- Fix consumer contract tests if consumer expectations are wrong.
- Fix provider state/implementation if verification fails.
- Do not edit verification reports to flip FAIL to PASS.
- Publish accurate version and branch metadata.

### Two parallel flows

| Spring Cloud Contract | Pact |
|---|---|
| Groovy/YAML DSL is contract source | Consumer tests generate Pacts |
| Plugin generates Java provider tests | Pact verifier executes Pact interactions |
| Plugin can generate stubs | Consumer mock server records Pacts during tests |
| Base class/fixtures set up provider | Provider state handlers set up provider |
| Generated test report | Provider verification result |
| Stub artifact/version | Pact Broker/verification matrix |

If an organization uses both tools, never cite an SCC verification PASS to claim all Pact contracts ran, or vice versa. Each piece of evidence binds to its own interaction set and build.

## 27. CI/CD: safeguards against drift between source and generated output

A provider pipeline can be structured as:

```mermaid
flowchart TD
    A["Checkout contract + provider source"]
    B["Resolve plugin/test dependencies"]
    C["Generate provider tests"]
    D["Compile generated sources"]
    E["Execute with provider state"]
    F["Collect test reports"]
    G{"Expected tests executed and PASS?"}
    H["Publish stub/evidence per policy"]
    X["Fail pipeline + investigation"]
    A --> B --> C --> D --> E --> F --> G
    G -->|"Yes"| H
    G -->|"No"| X
```

Critical guardrails:

**1. Generate from exact inputs.** Tasks/goals must run on contract files from the commit being built. Never reuse artifacts from another commit.

**2. Never skip provider verification.** Never pass `-DskipTests` or Gradle task exclusions in jobs advertised as provider contract verification.

**3. Verify test counts.** If 8 contracts need verification yet only 2 generated/executed, a green build is insufficient. Distinguish ignored, in-progress, excluded, or discovery failures.

**4. Never swallow errors.** Avoid `continue-on-error` on release gates unless an exception policy is published with compensating guardrails.

**5. Report per contract.** Record interaction/class names, executed/skipped/failed counts, build/version, plugin version, and contract scope.

**6. Manage artifact provenance.** Stubs and provider results must tie to the exact source/commit. Never overwrite immutable versions.

**7. Select the right consumer versions.** When using Pact Broker, select deployed/released/current branch interactions per policy; run `can-i-deploy` before deploying.

**8. Isolate data.** Provider states/fixtures must never depend on test ordering or delete another parallel test's resources.

### A green build is insufficient evidence when tests are skipped

A report like this is a risk:

```text
Contracts discovered:             15
Contracts marked ignored:         3
Contracts marked in-progress:     2
Generated provider tests run:    10
Tests passed:                    10
Tests failed:                     0
```

Never announce "15 contracts verified." Only 10 tests ran. Determine whether unverified contracts impact the release.

## 28. Distinguishing "did not run" from "ran and failed"

When generated code has issues, four states exist:

1. **No generated tests**: plugin did not find/generate them, or contracts are in-progress/excluded.
2. **Generated tests exist yet did not run**: wrong source set/test engine/filter/task config, or ignored/skipped.
3. **Ran and FAILED**: implementation, fixtures, test adapter, or contract expectations fell short.
4. **Ran and PASSED**: interaction was verified in that build's test environment.

A report showing `0 failures` with `0 executed` cannot be treated as `PASS`. Likewise, `SKIPPED` is not `PASS`. Editing generated Java does not solve the root cause of states one or two.

### Example report

```text
Contract ID: get-product
Generated source: yes
Compiled: yes
Detected by JUnit: yes
Executed: yes
Result: PASS
Provider build: catalog-3.4.2+sha123

Contract ID: reserve-product
Generated source: no
Reason: in-progress
Provider verification: NOT AVAILABLE
```

This is a custom report template, not Spring Cloud Contract's default format.

## 29. Misdirected troubleshooting reactions

| Symptom | Wrong reflex | Better action |
|---|---|---|
| 404 on GET contract | Change status assertion to 404 | Check mappings, fixtures, contract |
| 415 on POST JSON | Add header in generated method | Fix request DSL/adapter/provider |
| Dynamic ID differs from sample | Swap actual ID into generated file | Fix DSL matcher/producer example |
| Missing import at compile | Fix import in generated source | Align plugin/dependency versions |
| No tests found | Add `@Test` to generated class | Fix test framework/source set/engine |
| Base class does not exist | Edit generated `extends` | Fix plugin config/base class package |
| Random port mismatch | Hardcode localhost port | Fix test target/base class |
| Unexpected test count | Manually delete extra output files | Check includes/excludes/generation task |
| Build green only after output edits | Commit generated Java | Revert output, fix source of truth |
| Stubs differ from tests | Hand-edit stub mappings | Regenerate from the same contract/source |
| Provider returns wrong JSON type | Loosen matcher to any | Fix implementation/contract per consumer need |
| Passes locally, fails in CI | Edit generated assertions to "compromise" | Inspect profiles, fixtures, dependency/port isolation |

## 30. Managing plugin version upgrades

When upgrading Spring Cloud Contract or Spring Boot:
1. Select a compatible combination of plugin/verifier/test framework/JDK.
2. Regenerate tests with the new toolchain.
3. Check class/method counts and test naming.
4. Compare imports, annotations, base class, and HTTP adapter.
5. Compare critical request/response assertions.
6. Update base classes and configuration if APIs changed.
7. Run test compilation and provider verification.
8. Compare test reports before and after the upgrade.
9. Document intentional changes in review.
10. Never "freeze" generated output from an old version via manual edits.

Do not judge solely by generated-source checksums: two plugin versions can emit different code testing equivalent behavior. Equally, two similar-looking outputs can carry subtle matcher semantic differences. Focus on **interaction requirements and execution evidence**.

## 31. Watch out for contract sources containing ignored/in-progress

Before investigating why generated Java "disappeared," check contract validity and source flags in your real project.

In Spring Cloud Contract:
- `inProgress()` enables stub-only development without generating corresponding provider tests.
- `ignored()` skips contracts per plugin version mechanics; can affect generated/skipped tests.
- Included/excluded pattern configs can filter the contract set.
- `failOnInProgress` blocks in-progress contracts per release policy.

Missing generated files for `inProgress` **is not necessarily a generator bug**; it may be requested behavior. The risk lies in teams treating stub-only PASS as provider-verified evidence.

When a contract is re-activated:
- Remove the flag in source.
- Set up provider state.
- Regenerate tests.
- Confirm test count increased and tests ran.
- Confirm provider PASS.
- Tie evidence to build/version.

## 32. Workflow for reviewing generated tests without editing

A pull request changing the provider or contracts can follow this sequence:

**Step 1 — Identify the source.** Which contract produced the generated class under review? Do method/path and description match?

**Step 2 — Check scope.** Is the contract active or ignored/in-progress/excluded? Is it in release scope?

**Step 3 — Read the output.** Inspect the generated class, inheritance, annotations, HTTP invocation, and assertions. Do not edit.

**Step 4 — Build traceability.** Does each critical request/response requirement have an assertion or supplementary test protecting it?

**Step 5 — Pinpoint the error.** Discovery/generation/compilation/JUnit/Spring setup/fixture/mismatch?

**Step 6 — Fix the right source.** DSL, plugin configuration, test base, fixtures, provider implementation, or consumer expectation.

**Step 7 — Regenerate.** Keep zero local patches in generated output.

**Step 8 — Readback and diff.** Does generated source after regeneration reflect the intended change? Did any other assertions vanish?

**Step 9 — Execute.** Do test reports confirm the interaction actually executed and PASSED?

**Step 10 — Review artifacts and CI.** Is stub/verification evidence attached to the right commit/version? Did the release gate select all consumer versions needing support?

This is a repeatable maintenance loop; it avoids "tweaking generated tests until green" without resolving the real contract.

## 33. Hands-on exercises

### Exercise A — Changing the path in a generated test

Contract requires `GET /api/products/KB-42`. Generated test sends that path, yet the provider controller moved to `/v2/products/KB-42`. A developer edits the generated file to `/v2/products/KB-42` and tests pass.

**Question:** Does that action guarantee compatibility?

**Hint:** No. Older consumers may still call the old path. You need an API evolution policy, new contract source or endpoint alias, and proper provider verification. Generated files are not the place to edit.

### Exercise B — Replacing a matcher in generated code

The response has an `orderId` that changes each run. Generated exact-ID assertion fails; a developer replaces it with a regex directly in output.

**Hint:** Fix the response matcher in DSL, choose accurate example/producer values, regenerate, and inspect the regenerated assertion.

### Exercise C — Base class not found

Generated class extends `com.example.ContractBase`, while the developer-written class sits in `com.example.catalog.ContractBase`.

**Hint:** Fix `baseClassForTests` or the base class's package/mapping; never edit `extends` in the generated file.

### Exercise D — JSON quantity becomes a string

Provider returns `{"quantity":"2"}` while contract expects `{"quantity":2}`. Generated test fails type assertion.

**Hint:** Confirm consumers expect a JSON number; if so, fix the serializer/DTO implementation. Never loosen the matcher to accept any string just to pass.

### Exercise E — Tests not discovered by JUnit

Generated Java exists and compiles, yet reports show zero tests.

**Hint:** Check plugin test framework, JUnit engine, test task includes/source sets, and naming conventions. Never add annotations directly to generated output.

### Exercise F — Generated files vanish after clean

A developer edits 20 generated tests without editing DSL. After a clean build, every patch disappears.

**Hint:** This is expected generation behavior. Move needed changes to contract source, base class, or generator-supported custom templates.

### Exercise G — Stub Runner passes while provider endpoint returns 404

Consumer tests pass against stub artifacts generated from an in-progress contract. The provider hasn't implemented the endpoint yet.

**Hint:** Stub-only is not provider evidence. Block release per policy, finish provider implementation, remove `inProgress`, and run generated provider tests.

### Exercise H — CI pipeline green with 0 generated tests

Contract files sit in the wrong directory or the plugin task isn't wired into the test phase. Unit tests pass.

**Hint:** Report contract discovery and generated/executed test counts, failing release when expected contracts go unverified; never treat a green exit code as proof.

### Exercise I — Wrong random port

Generated test uses the right HTTP adapter, yet the base class points to `localhost:8080` while the Spring server runs on a random port.

**Hint:** Fix the base test target to fetch the real port from the test context. Never hardcode ports in generated methods.

### Exercise J — Plugin upgrade alters assertion semantics

After upgrading SCC version, generated code stops checking a header consumers rely on.

**Hint:** Cross-check DSL and plugin behavior/matcher config, adding contracts or tests with clear ownership; never edit generated Java files. Review diffs and provider test reports before release.

## 34. Checklist before accepting results

- [ ] Identified the contract source that produced the generated test.
- [ ] Confirmed plugin version, test framework, and HTTP adapter.
- [ ] Generated source lives in managed build output.
- [ ] Zero manual edits exist in generated files.
- [ ] Test class/package and base class mapping are accurate.
- [ ] Request method, URL, query, headers, and body match the contract.
- [ ] Response status, headers, JSON structure, and needed matchers are verified.
- [ ] Matchers are neither overly strict on dynamic values nor overly broad on business constraints.
- [ ] Provider state/fixtures are independent, repeatable, and transaction-boundary safe.
- [ ] Tests execute against the real provider application rather than mocking the controller itself.
- [ ] Generated tests compile with test dependencies at the right scopes/versions.
- [ ] JUnit/test runner actually discovers and runs the tests.
- [ ] Skipped/in-progress/un-generated tests are never mistaken for PASS.
- [ ] Contract inventory matches expected generated/executed test counts.
- [ ] Stub artifacts and verification results tie to the exact source/version.
- [ ] Supplementary tests for invariants reside in developer-owned sources.
- [ ] Fixes are placed in DSL, plugin config, base class, fixtures, or implementation.
- [ ] Regenerated after source edits and reviewed diffs.
- [ ] CI does not skip contract tasks or swallow mismatches.
- [ ] Release gates use the right consumer/provider versions and target environment.

## 35. "Where to fix?" decision table

| What you observe | Preferred source to fix | What not to do |
|---|---|---|
| Generated request hits wrong path due to bad DSL | Contract DSL | Edit path string in generated Java |
| Real endpoint violates valid contract | Provider controller/service | Change assertion to legitimize the bug |
| Dynamic provider ID differs from exact expected | Contract response matcher | Hardcode ID or edit generated Java |
| Missing Content-Type header in contract | Request DSL | Manually add header in generated test |
| Spring context fails to load bean | Base class/test profile | Wrap generated method in try/catch |
| Provider state missing record | Fixture/state handler | Change expected status to 404 |
| Generated code fails to compile | Plugin/verifier/JUnit dependencies | Edit imports in generated file |
| Generated tests do not run | Test task/source set/engine | Conclude PASS from zero tests |
| In-progress contract lacks provider test | Remove flag once implementation is ready | Treat stub as evidence |
| Output differs after clean | Inputs/plugin version/config | Keep manual patches in build output |
| Need multi-request workflow checks | Developer-owned integration test | Stuff manual code into generated file |

## 36. Conclusion

**Spring Cloud Contract's generated provider tests are outputs to inspect and execute, not sources to maintain by manual editing.** When failures occur, read generated Java to verify actual requests, assertions, inheritance, and adapters; then trace back to contract DSL, plugin configuration, base class, provider state, test dependencies, or implementation.

A dependable workflow always completes **source of generation → regenerate → inspect output → execute tests → check test reports**. Avoid editing generated source, avoid treating stub-only or zero executed tests as PASS, and attach evidence to the exact provider version/consumer contract in CI/CD. Doing so lets contract testing catch real breaking changes while keeping builds reproducible across developer machines and deployment pipelines.
