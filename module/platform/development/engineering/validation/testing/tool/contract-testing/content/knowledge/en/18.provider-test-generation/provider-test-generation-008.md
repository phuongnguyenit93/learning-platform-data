# Keeping Contract Logic from Being Replaced by Unlinked Handwritten Assertions

## 1. Green tests do not mean the contract is still protected

In a Java/Spring application, a team might have dozens of controller tests all passing green while a consumer still breaks after the provider renames JSON field `available` to `isAvailable`. Upon investigation, it turns out the handwritten test only asserted `HTTP 200` or called a Java method directly without checking the payload through HTTP/Jackson.

The natural reaction is adding new assertions to the manual test. However, if those assertions have no link to the agreed contract, **handwritten tests gradually become a competing source of truth**: whoever edits the code updates tests to match the new implementation, while the consumer still expects the old wire format. Spring Cloud Contract (SCC) prevents this drift by generating provider tests from versioned, reviewed HTTP contracts.

In the **Provider Test Generation** chapter of module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`, we use:

- `product-provider`: a Spring Boot service exposing the product API.
- `checkout-consumer`: a Spring Boot service calling the API when placing orders.
- Spring Cloud Contract: producer-managed contract DSL generating provider tests and stubs.
- Pact and Pact Broker: complementary model where consumers publish needs, providers verify against versions, and CI/CD checks compatibility before deploying.

This lesson tackles the core question: **how to maintain the link between consumer needs, the contract, generated assertions, and real provider execution results**, instead of replacing it with a handful of manual assertions easily bent to match code?

After this lesson, you will be able to distinguish generated tests from handwritten tests, write DSL driven by consumer needs, spot hollow green tests, run red→green experiments, isolate fixtures, trace contracts to builds/stubs, and build a pipeline that prevents skipping provider verification.

## 2. Defining commitments at the HTTP boundary

The consumer needs to send:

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

It also needs to handle nonexistent products:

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

| Consumer need | Contract constraint | Risk on change |
|---|---|---|
| Look up product | GET method and `/products/{id}` path | Changing method/path breaks old requests |
| Receive success result | HTTP 200, JSON content type | Switching to 204 drops the body |
| Read ID and name | `id`, `name` with matching types | Changing keys/types breaks DTO mapping |
| Check orderability | `available` as boolean | Changing to `isAvailable` or string breaks logic |
| Distinguish missing product | HTTP 404 and `PRODUCT_NOT_FOUND` | Returning 200 with an error body misleads consumer handling |

Contracts are not dumps of every field in internal entities. They should constrain exactly what the consumer uses while applying sensible matchers for dynamic data such as timestamps, random IDs, or mutable descriptions.

## 3. Trap: overly weak handwritten assertions

A MockMvc test:

```java
@SpringBootTest
@AutoConfigureMockMvc
class ProductControllerTest {
    @Autowired
    MockMvc mockMvc;

    @Test
    void getProductIsOk() throws Exception {
        mockMvc.perform(get("/products/sku-42"))
                .andExpect(status().isOk());
    }
}
```

The test passes when the provider returns the right JSON. It can **also** pass with:

```json
{
  "id": "sku-42",
  "name": "Mechanical Keyboard",
  "isAvailable": "true"
}
```

Because status is still 200, the assertion misses that `available` disappeared and the boolean turned into a string. When the consumer deserializes into the old DTO, requests can fail or data can be misread.

Tests calling services directly also fail to guard wire representation:

```java
ProductResponse p = productService.find("sku-42");
assertTrue(p.available());
```

This checks a Java object; it does not prove the controller emits the right field names, content type, and status through Spring converters. A `@JsonProperty` or different naming strategy can alter the JSON while the test stays green.

Writing more manual assertions strengthens checks:

```java
mockMvc.perform(get("/products/sku-42"))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
            MediaType.APPLICATION_JSON))
    .andExpect(jsonPath("$.id").value("sku-42"))
    .andExpect(jsonPath("$.available").isBoolean());
```

Yet if a separate contract DSL also exists, the team is maintaining **two sets of promises**. When developers change code, they may update manual assertions to pass without changing the contract agreed with consumers. Hence, contract tests should be generated from DSL; handwritten tests should supplement business or technical depth, not arbitrarily replace them.

## 4. Designing the source of truth and traceability chain

Producer-driven workflow using SCC:

1. Consumers provide the requests/responses and error behaviors they actually need.
2. Provider and consumer review the contract DSL.
3. Contracts are stored versioned in the provider's repository.
4. The SCC plugin generates provider tests and stub mappings.
5. Generated tests run against the real Spring application across the proper HTTP boundary.
6. Consumers test their real HTTP clients against stubs generated from the same contract.
7. When requirements change, update the DSL through review; do not merely tweak manual assertions.

```mermaid
flowchart TD
    A[Consumer requirement] --> B[Reviewed HTTP Contract DSL]
    B --> C[SCC generates provider tests]
    B --> D[SCC generates stubs]
    C --> E[Spring MVC + real Jackson]
    E --> F{Response matches contract?}
    F -->|Yes| G[Provider verification PASS]
    F -->|No| H[Provider verification FAIL]
    D --> I[Consumer HTTP client tests]
    G --> J[Versioned build evidence]
    I --> J
```

| Link | Evidence | Owner |
|---|---|---|
| Consumer need | HTTP examples, acceptance criteria | Consumer and provider review together |
| Communication commitment | Groovy/YAML DSL | Provider owns SCC contract |
| Corresponding assertions | Generated test source | SCC plugin generates; never edit manually |
| Implementation | Controller, converter, error handler | Provider |
| Verification result | Test report tied to build | Provider CI |
| Consumer expectation | HTTP client tests with versioned stubs | Consumer CI |

Preserving traceability distinguishes "a test passed" from "the reviewed contract is satisfied by the provider."

## 5. Writing two Groovy contracts instead of copying assertions

Place the success interaction at:

```text
src/test/resources/contracts/product/get_existing_product.groovy
```

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    name "get_existing_product"
    description "Checkout reads product id, name and availability"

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

If `name` only needs to be a string, a type matcher can be used:

```groovy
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
    bodyMatchers {
        jsonPath('$.name', byType())
    }
}
```

Matchers should relax only values consumers do not need exact-matched. Never turn the entire body into "any JSON" just to clear errors.

Create a contract for the error branch:

```text
src/test/resources/contracts/product/get_missing_product.groovy
```

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    name "get_missing_product"
    description "Checkout handles missing product by stable error code"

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

Both contracts guard 200 and 404. If the handler changes status or `PRODUCT_NOT_FOUND`, generated provider tests have a chance to catch the mismatch. Never write only the 200 case if consumers branch on 404 logic.

## 6. Providers must be verified via HTTP representation

Sample controller:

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
    public record ProductResponse(
            String id, String name, boolean available) {}
    public record ErrorResponse(
            String code, String message) {}

    @GetMapping("/{id}")
    public ResponseEntity<?> get(@PathVariable String id) {
        if ("sku-42".equals(id)) {
            return ResponseEntity.ok(new ProductResponse(
                    "sku-42", "Mechanical Keyboard", true));
        }
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
                .body(new ErrorResponse(
                        "PRODUCT_NOT_FOUND", "Product not found"));
    }
}
```

In production projects, controllers typically call services/repositories; the example is hardcoded to isolate the lesson from databases. When running generated tests via MockMvc, requests go through Spring routing and HTTP message converters, catching JSON changes from Jackson.

Bugs that slip past status-only tests:

- Changing boolean `available` to string `isAvailable`.
- Changing `@JsonProperty` or naming strategies so field names differ.
- Returning 200 for a missing resource instead of 404.
- Returning an HTML error page instead of a JSON error body.
- Dropping fields via `@JsonInclude` or custom serialization.

Generated tests still catch only what contracts constrain and test targets exercise. Writing solid DSL and picking the right target are equally critical.

## 7. Base test classes set up the environment, never rewrite the contract

SCC can generate JUnit provider tests extending a provider-defined base class. This class prepares the target and fixtures; it should not contain a duplicate copy of every HTTP assertion in the DSL.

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
    MockMvc mockMvc;

    @BeforeEach
    void setUpHttpTarget() {
        RestAssuredMockMvc.mockMvc(mockMvc);
        // Seed/reset fixtures if endpoints require test data.
    }
}
```

With the Gradle plugin, point generated tests to this base class:

```groovy
contracts {
    baseClassForTests = 'com.example.product.ContractVerifierBase'
}
```

This example uses Spring MVC, JUnit 5, and RestAssuredMockMvc; actual configuration must match your active Spring Cloud Contract version and test mode. If your project uses WebFlux or a real-port HTTP server, a different test target is needed.

### What may the base class do?

- Start the Spring context and inject MockMvc/HTTP target.
- Create product `sku-42` and ensure ID `missing` does not exist.
- Reset databases, clocks, caches, and external-service stubs between tests.
- Prepare matching test principals/tokens if controllers use Spring Security.
- Configure isolated dependencies without replacing the controller under verification.

### What should the base class not do?

- Mock the entire `ProductController` to always return sample JSON and call that verification.
- Manually write status/body assertions duplicating the contract as a second source of requirements.
- Override generated assertions or skip a failing interaction.
- Use production data or real accounts/tokens for testing.

If you mock responses right at the HTTP layer, generated tests only prove the mock returned what you told it to return. Keep routing, converters, and error handlers real within test scope; deeper dependencies can be isolated according to test goals.

## 8. Generating tests, running tests, and confirming exactly what ran

Example source structure:

```text
product-provider/
├── build.gradle
└── src/
    ├── main/java/com/example/product/
    │   └── ProductController.java
    └── test/
        ├── java/com/example/product/
        │   └── ContractVerifierBase.java
        └── resources/contracts/product/
            ├── get_existing_product.groovy
            └── get_missing_product.groovy
```

Once the Gradle plugin and test dependencies are configured, illustrative practice commands are:

```bash
./gradlew clean generateContractTests
./gradlew contractTest
```

On Windows PowerShell:

```powershell
.\gradlew.bat clean generateContractTests
.\gradlew.bat contractTest
```

These commands are solely for learners during hands-on practice; they **were not executed while authoring this lesson**. Task names and output directories can vary by SCC Gradle plugin version and build customization.

What must be verified in the build:

1. Both contract files are discovered and parsed by the plugin.
2. Generated Java test source actually appears in the build directory.
3. Generated tests properly extend `ContractVerifierBase`.
4. `contractTest` runs both the 200 interaction and the 404 interaction.
5. JUnit reports show executed tests, not `0 tests` or `SKIPPED`.
6. A wrong JSON/status change causes the test to fail.

Seeing `BUILD SUCCESSFUL` alone does not prove contracts ran. Tasks can succeed when no DSL files are found, generated classes aren't picked up, or tests are excluded. When debugging, read generated sources and test reports to see exactly which assertions executed.

**Never edit automatically generated Java tests.** These files can be overwritten on the next `generateContractTests` run. Edit the DSL to change the contract, edit the provider if the implementation is wrong, and edit the base class if fixtures or targets are wrong.

## 9. Red → green check: controlled compatibility breakage

A trustworthy test suite must turn red when a contract-protected discrepancy appears.

### Step 1 — green baseline

The provider returns the right payload:

```json
{
  "id": "sku-42",
  "name": "Mechanical Keyboard",
  "available": true
}
```

The generated test for `get_existing_product` is expected to PASS; the `get_missing_product` interaction also passes if 404 and the right error body are returned.

### Step 2 — intentionally break key and type

In the example, try changing the DTO:

```java
public record ProductResponse(
        String id, String name, String isAvailable) {}
```

And return:

```java
return ResponseEntity.ok(new ProductResponse(
        "sku-42", "Mechanical Keyboard", "true"));
```

Status is still 200. A status-only handwritten test can still PASS; generated tests per the contract must catch that `available` vanished and the response no longer meets constraints. Never change the DSL to `isAvailable` just to pass tests if older consumers still rely on `available`.

### Step 3 — intentionally change the error branch status

Provider changes from:

```java
return ResponseEntity.status(HttpStatus.NOT_FOUND)
        .body(new ErrorResponse(
                "PRODUCT_NOT_FOUND", "Product not found"));
```

to:

```java
return ResponseEntity.ok(new ErrorResponse(
        "PRODUCT_NOT_FOUND", "Product not found"));
```

The JSON body may stay unchanged, yet status shifts from 404 to 200. The generated test for `get_missing_product` must FAIL. If it does not, verify whether the contract file failed to generate or the task failed to run.

### Step 4 — restore implementation

Fix the provider to return the right key/type/status per the contract, rerun, and expect PASS. Archive artifacts/test reports tied to the exact build version.

| Experiment | Handwritten status-200-only test | Corresponding generated test |
|---|---|---|
| Correct `available` boolean response | PASS | PASS |
| Rename key to `isAvailable` | Might PASS | FAIL if DSL constrains key |
| Change boolean to string | Might PASS | FAIL if DSL constrains type |
| GET missing returns 200 | Might be missed | FAIL on 404 contract |
| Plugin fails to run generated tests | Handwritten test can still PASS | No evidence; CI must block |

Results in the table are expected outcomes when running tests properly, not outcomes executed while authoring this content.

## 10. Anti-pattern: handwritten assertions replacing the contract chain

A common broken loop:

```text
Developer refactors provider response
  -> a handwritten test fails
  -> developer edits assertion to the new response
  -> test becomes green
  -> old consumer still expects the previous response
  -> production integration breaks
```

The right loop:

```text
Consumer proposes changed interaction
  -> provider/consumer review contract
  -> DSL is updated with compatibility plan
  -> SCC generates tests from DSL
  -> provider implementation is adapted
  -> verification and consumer HTTP tests pass
  -> versions are recorded for release
```

### Ways of hiding failures to avoid

- Deleting DSL files so the task stops generating failing interactions.
- Excluding generated classes/methods in Gradle to keep CI green.
- Adding `allowFailure`, `ignoreFailures`, or equivalents to the contract task.
- Editing generated Java test source directly.
- Relaxing matchers across the whole body solely to avoid fixing the provider.
- Mocking the controller or HTTP response target and treating passing tests as production proof.
- Running only general `test` while skipping `contractTest` if they are separate tasks.

If a contract is genuinely obsolete, obtain evidence that consumers migrated or retired it per policy; never delete it to dodge build failures.

## 11. Handwritten tests remain necessary, each with its own purpose

Generated provider verification focuses on the described HTTP interactions. It does not replace all business, database, or security tests.

| Case | Contract-generated tests | Appropriate handwritten tests |
|---|---|---|
| Method/path/status/JSON headers | Tests generated from DSL | Extra regression tests when justified |
| Fields and types consumers need | Constrained in DSL and matchers | Special mapping checks when needed |
| Inventory and sales rules | Observes response in representative states | Unit tests with wide boundary cases |
| DB transactions and rollbacks | Does not describe internal mechanics | Persistence/integration tests |
| Concurrency/race conditions | Not automatically covered | Concurrent/component tests |
| JWT issuer/audience/scope | Can describe HTTP 401/403 | Security integration tests |
| Consumer retry/backoff/timeout | Contracts reflect relevant responses | Client resilience tests |
| Performance/SLO | Not a default goal | Load/performance tests |

Example inventory rule unit test:

```java
@Test
void notAvailableWhenNoSellableUnitsRemain() {
    Product product = new Product("sku-42", 0);
    assertFalse(availabilityService.isAvailable(product));
}
```

This test guards domain logic, whereas the provider contract test guards publishing `"available": false` over HTTP in the right state. Both tests complement each other without replacing each other.

## 12. Isolating fixtures so generated tests retain real value

If GET 200, DELETE, and POST share record `sku-42` in the test database, outcomes can depend on ordering. If GET 404 runs after a test creating ID `missing`, the suite can flake.

Fixture guideline:

```text
Before "get_existing_product":
  ensure product sku-42 exists, available=true

Before "get_missing_product":
  ensure product missing does not exist

After each interaction:
  reset database/transaction/test schema as appropriate
```

Principles:

1. Never use production databases or tokens.
2. Establish deterministic state before each interaction.
3. Never depend on test ordering.
4. When running in parallel, avoid contending on the same records.
5. Use clock/UUID/token fixtures instead of waiting on dynamic wall-clock values.
6. Keep routing and converters real, isolating only external dependencies as needed.

In Pact, provider-state callbacks typically express test preconditions. In SCC, fixtures can be prepared in the base test class or plugin-compatible setup. Never treat Pact's `@State` annotation as syntax identically supported out of the box by SCC.

## 13. Traceability: knowing which assertion came from which contract

When multiple developers edit a provider, recording only "contract tests passed" is insufficient to investigate breaking changes. You must trace from consumer needs to the contract and the tested build.

| Clue | Illustrative value |
|---|---|
| Checkout need | `id`, `name`, `available`, and HTTP 404 with error code |
| Success contract | `get_existing_product.groovy` |
| Error contract | `get_missing_product.groovy` |
| Generated test | Class/method generated by SCC plugin from contract name |
| Provider version | `product-provider@p-4b10d2` |
| Verification evidence | JUnit report of build `p-4b10d2` |
| Stub artifact | `com.example:product-provider:1.5.0:stubs` |
| Consumer version | `checkout-consumer@c-7f21a9` |

These identifiers are illustrative only. In real CI, application versions must be immutable and tied to deployed commits/artifacts, never using `main` or `latest` as versions.

### Conventions that aid traceability

- Name contracts after behaviors: `get_existing_product`, `get_missing_product`.
- Write descriptions naming which consumer uses the interaction and why.
- Store contracts with provider Git history or a versioned dedicated repository.
- Retain test reports with commit/build IDs and the list of executed interactions.
- Regenerate generated tests every build rather than committing manual edits to generated code.
- Package stubs with the exact version tied to the contract/provider build.
- In pull requests, list modified contracts and potentially affected consumer versions.

**Traceability does not require a separate spreadsheet.** It can emerge naturally through filenames, Git commits, build metadata, artifact versions, and test reports. What matters is that reviewers can inspect where any assertion came from.

### Reading generated source for the right purpose

When a provider test turns red, read generated source to understand:

1. Which request method/path/headers are sent.
2. Which status/headers/body are asserted.
3. Which matcher caught the mismatched value.
4. Which contract DSL corresponds to the generated method.

Then fix the contract, provider code, or test setup at the appropriate **source**. Never patch generated test source directly, as the next generation pass wipes it out and skips consumer review.

## 14. Validly updating contracts without freezing the API

Contracts can evolve. A new consumer needs `stockState` instead of only `available`; however, older consumer versions still rely on the old field.

A response during the **Expand** phase:

```json
{
  "id": "sku-42",
  "name": "Mechanical Keyboard",
  "available": true,
  "stockState": "IN_STOCK"
}
```

Keep the old contract protecting `available` and add a new contract for `stockState`. The provider implementation must satisfy all commitments still required.

During **Migrate**, consumer versions update step by step; SCC stub versions/Pact contracts support testing clients against new needs. During **Contract**, remove the old field and old contract only once no supported consumer still depends on it.

This illustrates why handwritten tests cannot decide compatibility alone: editing an assertion from `available` to `stockState` does not prove all deployed applications have migrated.

### When should you edit the DSL?

Edit the DSL when communication needs are accepted by both sides with a compatibility/versioning plan. Never edit the DSL simply because:

- The provider hasn't finished implementation so generated tests are red.
- Test setup is missing data.
- Jackson config emits wrong fields.
- A generated assertion caught an unreviewed breaking change.

If a value is inherently dynamic while exact matching makes tests flaky, evaluate matchers per consumer needs. Relaxing matchers must be justified without dropping key constraints.

## 15. CI/CD: prevent green empty tasks from masking reality

A provider pipeline should follow this chain:

```text
Commit / pull request
  → Build and unit/component tests
  → Discover contract DSL
  → Generate provider test sources
  → Compile and execute generated tests
  → Confirm expected interactions executed
  → Package versioned stub artifact
  → Publish test evidence and artifact
  → Perform release compatibility checks
```

| Gate | What must be proven |
|---|---|
| Contract discovery | DSL files exist and are detected by the plugin |
| Generation | Test source is generated for agreed interactions |
| Compilation | Generated tests extend base class and use right framework |
| Execution | `contractTest` is not skipped and test count is meaningful |
| Assertions | DSL constrains keys/types/status/headers consumers need |
| Isolation | Fixtures are repeatable and order-independent |
| No bypass | No excluding generated tests or ignoring exit codes |
| Stub integrity | Stubs are generated from contracts in the same build |
| Version identity | Evidence ties to immutable provider commit/artifact |
| Consumer check | Consumer HTTP client tested against matching stub/Pact |

Illustrative CI command flow:

```bash
set -euo pipefail

./gradlew clean generateContractTests
./gradlew contractTest
./gradlew verifierStubsJar

# Publish stub only after contract verification succeeds.
```

No commands were run while authoring this lesson. The snippet illustrates stopping on exit codes; pipelines still need mechanisms suited to your Gradle/JUnit version to catch **zero tests executed**. Never treat `0 tests` as evidence the provider meets the contract.

### Using Pact Broker alongside SCC requires separating evidence

If the organization also uses Pact:

- Consumer Pact tests generate Pacts from interactions the consumer actually invokes.
- Provider Pact verification checks selected Pacts, including deployed/released consumer versions per policy.
- Results are published to Pact Broker with the provider version.
- `can-i-deploy` checks the matrix by version and environment prior to deployment.

**An SCC `contractTest` PASS does not automatically become a Pact Broker verification result.** Both workflows can complement each other, yet SCC results must never be labeled Pact evidence without running and publishing the corresponding verification.

## 16. Code review: spotting tests detached from the contract

When reviewing a pull request modifying endpoints or DTOs, ask:

1. Did method, path, status, content type, or JSON fields change?
2. Which contract DSL protects this interaction?
3. Which consumers and versions rely on the modified fields/behaviors?
4. From which DSL were generated tests built; do those sources actually run?
5. Were handwritten tests edited to match the new response while contracts stayed unchanged?
6. Were any generated tests disabled/excluded or matchers loosened unjustifiably?
7. Does the test target preserve real controllers/converters/error handlers?
8. Are fixtures repeatable across reruns, parallel execution, and reordered tests?
9. Do stub artifacts and test reports share the same provider build/version?
10. If breaking, is there an Expand–Migrate–Contract plan and release gate?

### Choosing the right place to fix

| Issue | Where to fix | Edit generated source? |
|---|---|---|
| Controller returns wrong status | Provider controller/error handler | No |
| Contract misstates consumer need | DSL after review | No |
| Tests fail to seed right data | Base class/fixtures | No |
| Test target uses wrong mode | Build config/base class | No |
| Exact-match on dynamic data too strict | Matcher in DSL, with justification | No |
| Internal business rule is wrong | Service/domain and unit tests | No |
| Old consumers still use field being removed | Compatibility/migration plan | No |

Reviewers must be alert when a PR changes JSON responses without any contract assessment. Not every refactor requires updating DSL, yet you should never assume a green build proves safety for all active consumers.

## 17. Symptoms, causes, and diagnosis

| Symptom | Possible cause | Resolution |
|---|---|---|
| Green build with zero generated tests | Wrong DSL folder, plugin didn't run, or tests excluded | Check discovery, generated source, reports, and test count |
| Handwritten tests green yet consumer fails JSON | Asserted only status or Java objects | Compare raw HTTP payload against DSL and consumer DTO |
| Generated tests fail to compile | Wrong base class, JUnit/test mode mismatch | Inspect generated source and Gradle config |
| Tests fail because timestamp/UUID changes | Unnecessary exact match on dynamic data | Review semantics and matchers |
| Verification passes yet real API differs | Mocked too high or deployed different artifact | Check target, HTTP converters, and artifact digest |
| 404 contract goes untested | Broken DSL file or skipped test | Check contract discovery and reports |
| Tests fail intermittently | Shared fixtures or unreset database | Reset state and isolate each test |
| Consumer stub tests pass yet provider is wrong | Missing generated provider verification | Run real provider contract tests |
| CI hides contract failures | Ignored failures or exit-code override | Enforce fail-closed policy |
| New provider breaks old mobile app | Considered only latest consumer build | Check deployed/released consumer versions |

When tests fail, never "fix to green" by deleting expectations. First pinpoint whether the discrepancy stems from a wrong contract, wrong implementation, overly strict matcher, wrong test target, or unstable fixture.

## 18. Hands-on exercise: turning weak tests into an evidence chain

Carry out with `product-provider` and `checkout-consumer`:

1. Create GET `/products/sku-42` returning `id/name/available` and GET `/products/missing` returning 404 with an error code.
2. Write a MockMvc test checking only `status().isOk()`.
3. Rename JSON key `available` to `isAvailable`; explain why this test can still pass.
4. Write two Groovy contracts: `get_existing_product` and `get_missing_product`.
5. Configure the SCC plugin and `ContractVerifierBase`; confirm generated tests appear.
6. Run generated tests against the Spring provider; observe the mismatch turning tests red.
7. Restore the contract-compliant implementation and observe green tests.
8. Add a matcher for `name` if the consumer only needs a string; keep the error `code` constraint.
9. Generate versioned stubs from the same DSL and run consumer tests via the real HTTP client.
10. Add a new requirement `stockState` from the consumer; review and update the DSL rather than editing generated source.
11. Verify the pipeline catches when `contractTest` runs zero tests.
12. Record versions of the contract, provider, stub artifact, and consumer.

### Practical result matrix

| Change | Status-only test | Generated provider test | Evidence |
|---|---|---|---|
| Correct response | Expected PASS | Expected PASS | Baseline |
| Rename `available` → `isAvailable` | Might PASS | Expected FAIL | Catches wrong wire key |
| Change boolean → string | Might PASS | FAIL if type constrained | Catches wrong type |
| Change 404 → 200 | Might go untested | FAIL on 404 contract | Catches wrong status |
| Skip running generated task | Might PASS | No verification | Pipeline must block |
| Fix implementation properly | Expected PASS | Expected PASS | Compatibility restored |

Results in the table are expected outcomes. Fill in actual results only after learners run the exercise; never declare a test PASS when generated source exists yet never executed.

## 19. Completion criteria and self-assessment questions

You complete the lesson when you can:

- Show that contract DSL accurately describes interactions consumers need.
- Prove generated test source comes from DSL rather than handwritten assertions posing as generated tests.
- Explain why the base class must prepare targets/fixtures instead of mocking responses at the HTTP boundary.
- Confirm test interactions actually executed rather than merely observing a successful task.
- Introduce breaking changes to key/type/status so generated tests turn red, then fix the implementation to turn green.
- Identify which business/DB/security checks handwritten tests still supplement outside contracts.
- Trace contracts to provider builds, stub versions, and consumer versions.
- Explain why contracts must not be deleted or matchers loosened solely to fit a refactor unaccepted by consumers.

Self-check questions:

1. Why does a test asserting only `status().isOk()` fail to protect a JSON contract?
2. When a generated test fails, when should you fix the provider and when should you fix the DSL?
3. Why is editing SCC-generated test source unsustainable?
4. Should the base test class hold fixtures or a duplicate copy of HTTP assertions?
5. How do you detect when `contractTest` passes green without executing tests?
6. Which handwritten tests remain valuable even when contract verification passes?
7. Why must contract, provider, consumer, and stub versions be tied to verification evidence?

**Core takeaway:** keep contracts as the executable source of communication constraints rather than replacing them with handwritten assertions convenient for current code. The chain **consumer need → reviewed DSL → generated provider tests → real Spring HTTP implementation → verification → stubs and versioned release** helps Java/Spring teams detect breaking changes before deployment and keeps green pipelines meaningful for true compatibility.
