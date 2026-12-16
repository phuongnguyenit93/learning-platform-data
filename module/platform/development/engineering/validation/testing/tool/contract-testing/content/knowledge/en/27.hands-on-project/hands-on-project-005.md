# Simulating a Compatibility-Breaking Change and Reading the Results

## 1. Objectives of the Exercise

In this project, you set up a scenario close to real microservice development: a consumer depends on an HTTP response, the provider changes its JSON representation, and the team must read test evidence to determine whether the change breaks integration.

We use two Java/Spring applications:

- `checkout-service` is the consumer, calling the product API to decide whether an order can be placed.
- `product-provider` is the provider, exposing `GET /products/{id}`.

The consumer needs a boolean `available` field. Initially, the provider returns that exact field. Next, we intentionally rename the field to `isAvailable` and change its type to a string. Provider unit tests may still stay green, while consumer contract verification must detect the mismatch.

Exercise flow:

```text
Baseline API
   |
   v
Consumer test generates Pact
   |
   v
Publish Pact to Pact Broker
   |
   v
Provider verifies Pact -> PASS
   |
   v
Simulate provider breaking change
   |
   v
Provider verifies Pact -> FAIL
   |
   v
Read diff / verification / version matrix
   |
   v
Fix provider compatibly or plan migration
   |
   v
Re-verify -> PASS -> can-i-deploy
```

The exercise uses Pact and Pact Broker as the primary workflow. An extension uses Spring Cloud Contract (SCC) to generate provider tests/stubs from a DSL, letting you compare the two contract management approaches. The goal is understanding evidence and how to interpret results; the commands and code below are practice templates that must be adapted to your project's selected plugin and dependency versions. No commands were executed while authoring this lesson.

Upon completion, you will be able to:

1. Create a consumer contract from a real HTTP client interaction.
2. Publish a Pact with an immutable consumer version.
3. Run provider verification and read `PASS`/`FAIL` results.
4. Introduce a deliberate breaking change and identify the failing assertions.
5. Distinguish implementation errors, contract errors, setup errors, and missing verification.
6. Read the version/matrix in Pact Broker and run `can-i-deploy` for the right candidate.
7. Restore compatibility or execute changes following Expand–Migrate–Contract.
8. Understand how SCC DSL, generated provider tests, and stubs complement the exercise.

## 2. Scope and Assumptions

The example uses:

| Component | Role |
|---|---|
| Java 17+ | Runtime for both applications |
| Spring Boot | Web API and HTTP client |
| Pact JVM | Consumer tests, Pact files, and provider verification |
| Pact Broker | Stores Pacts, verification results, branches, and deployment metadata |
| Spring Cloud Contract | Extension for provider DSL, generated tests, and stubs |
| Git commit SHA | Immutable version of each application build |

Specific versions of Spring Boot, Pact JVM, SCC, Gradle, and plugins must be pinned according to your project's chosen compatibility matrix. Do not copy isolated versions from this example into a project using different Spring/Gradle versions without verifying compatibility.

Illustrative directory layout:

```text
contract-lab/
├── checkout-service/
│   ├── build.gradle
│   └── src/
│       ├── main/java/example/checkout/
│       │   ├── ProductClient.java
│       │   └── ProductDto.java
│       └── test/java/example/checkout/
│           └── ProductClientPactTest.java
└── product-provider/
    ├── build.gradle
    └── src/
        ├── main/java/example/product/
        │   ├── ProductApplication.java
        │   └── ProductController.java
        └── test/java/example/product/
            └── ProductProviderPactTest.java
```

The two applications have independent builds and versions. In a monorepo, do not share a single version variable across both participants if they can be built and released independently.

## 3. Locking Down the Baseline Contract Before Writing Tests

The consumer needs to call:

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

The consumer uses the response as follows:

- `id` to attach the product to the order.
- `name` for display.
- `available` to decide whether checkout can continue.

Baseline contract to protect:

| Element | Commitment |
|---|---|
| Consumer | `checkout-service` |
| Provider | `product-provider` |
| Method/path | `GET /products/sku-42` |
| Request header | `Accept: application/json` |
| Response status | `200` |
| Response content type | `application/json` |
| JSON fields | `id` string, `name` string, `available` boolean |

This is a consumer-driven contract: `checkout-service` describes only the interaction it actually needs. If the provider has dozens of internal fields unused by the consumer, do not turn all of them into expectations simply because they exist in the DTO.

## 4. Standing Up the Spring Boot Provider in Baseline State

Create the entry point:

```java
package example.product;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ProductApplication {
    public static void main(String[] args) {
        SpringApplication.run(ProductApplication.class, args);
    }
}
```

Baseline controller:

```java
package example.product;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/products")
public class ProductController {

    public record ProductResponse(
            String id,
            String name,
            boolean available) {}

    @GetMapping("/{id}")
    public ResponseEntity<ProductResponse> get(
            @PathVariable String id) {
        if (!"sku-42".equals(id)) {
            return ResponseEntity.notFound().build();
        }

        return ResponseEntity.ok(new ProductResponse(
                "sku-42",
                "Mechanical Keyboard",
                true));
    }
}
```

Static data keeps the focus on the wire contract. In a real project, the controller calls a service/repository and provider verification needs fixtures to establish deterministic product state. Never use a production database.

### Why Inspect JSON Over HTTP?

A unit test calling `get` or a service directly sees only Java objects. Pact provider verification sends an HTTP request to the provider test target and compares the response the consumer actually receives. Thus it catches discrepancies caused by Jackson, annotations, content types, controller mappings, and status codes.

## 5. Building the HTTP Client in the Consumer

DTO expected by the consumer:

```java
package example.checkout;

public record ProductDto(
        String id,
        String name,
        boolean available) {}
```

Client using Spring `RestClient`:

```java
package example.checkout;

import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public class ProductClient {
    private final RestClient restClient;

    public ProductClient(RestClient restClient) {
        this.restClient = restClient;
    }

    public ProductDto find(String id) {
        return restClient.get()
                .uri("/products/{id}", id)
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .body(ProductDto.class);
    }
}
```

In consumer tests, configure the base URL to point to the Pact mock server rather than the production provider. What matters is that the test calls `ProductClient` itself so request method/path/headers and JSON deserialization are exercised.

## 6. Writing the Consumer Pact Test

The example below uses the Pact JVM consumer DSL in JUnit 5 style. Specific builder APIs may vary by Pact JVM version; pin dependencies and use the exact DSL of that version.

```java
@PactConsumerTest
@ExtendWith(PactConsumerTestExt.class)
class ProductClientPactTest {

    @Pact(consumer = "checkout-service",
          provider = "product-provider")
    V4Pact productExists(PactDslWithProvider builder) {
        return builder
                .given("product sku-42 exists")
                .uponReceiving("checkout reads an available product")
                .path("/products/sku-42")
                .method("GET")
                .headers("Accept", "application/json")
                .willRespondWith()
                .status(200)
                .headers(Map.of(
                        "Content-Type", "application/json"))
                .body(new PactDslJsonBody()
                        .stringValue("id", "sku-42")
                        .stringType("name", "Mechanical Keyboard")
                        .booleanType("available", true))
                .toPact(V4Pact.class);
    }

    @Test
    @PactTestFor(pactMethod = "productExists")
    void clientReadsAvailableProduct(MockServer mockServer) {
        RestClient restClient = RestClient.builder()
                .baseUrl(mockServer.getUrl())
                .build();
        ProductClient client = new ProductClient(restClient);

        ProductDto product = client.find("sku-42");

        assertThat(product.id()).isEqualTo("sku-42");
        assertThat(product.name()).isEqualTo("Mechanical Keyboard");
        assertThat(product.available()).isTrue();
    }
}
```

This snippet illustrates the interaction pattern rather than promising identical imports or builder annotations across all Pact JVM releases. Things to preserve:

1. Consumer and provider have stable participant names.
2. The Pact describes the request the client sends.
3. Response expectations constrain the fields the consumer uses.
4. The test calls the real client through the mock server.
5. The test checks consumer logic/deserialization, not merely generating a Pact file.

### Fixed Values vs. Matchers

`id` can exact-match because it is a known fixture. `name` may only need string type if the consumer does not depend on the exact name. `available` needs boolean type and carries crucial semantics for checkout. Matchers must be strict enough to catch breaking changes without locking down unnecessary dynamic data.

After running the consumer Pact test, the Pact file is written to the output directory per plugin configuration. Never edit Pact JSON manually; change the interaction in the consumer test and regenerate the Pact.

## 7. Inspecting the Pact File Before Publishing

The Pact file is the exchange artifact between consumer and provider. Before publishing, verify:

- Consumer name is `checkout-service`.
- Provider name is `product-provider`.
- Interaction has method `GET` and the right path.
- Request `Accept` header is accurate.
- Response status is `200`.
- Response content type is JSON.
- Response has `id`, `name`, and `available` with the defined matchers/types.

A green consumer test whose Pact lacks the expected interaction can happen if the test did not run, Pact annotations were not recognized, or an output file came from an old build. Tie the Pact artifact to the exact test build.

### Consumer Versions Must Be Immutable

Example:

```text
Consumer participant: checkout-service
Consumer version:    c-2a6e190
Git commit:          2a6e190...
Branch:              main
```

The version must identify the exact build that generated the Pact. Never reuse the same version for different Pact content; when consumer code or interactions change, create a new version per project policy.

## 8. Publishing the Pact to Pact Broker

After consumer tests succeed, publish the Pact with appropriate participant version and branch metadata. CLI example:

```bash
pact-broker publish ./checkout-service/build/pacts \
  --consumer-app-version c-2a6e190 \
  --branch main \
  --broker-base-url https://broker.example.test
```

This is an illustrative command; URLs and credentials must come from secure environment configuration. Never put tokens in source code or logs.

After publishing, open Pact Broker and confirm:

1. Consumer participant `checkout-service` appears.
2. Version `c-2a6e190` exists.
3. The Pact links to provider `product-provider`.
4. The baseline interaction is stored accurately.
5. Branch metadata is attached to the right version.

If the Broker lacks the Pact, do not move on to provider verification expecting results to appear. Check the publish task, URL, authentication, file path, and exit code.

## 9. Configuring Provider Verification

Provider verification downloads the published Pact, sends requests to the provider test target, and compares actual responses against expectations in the Pact. In a Spring Boot project, the provider must start in test mode with appropriate state setup.

Because the baseline controller uses static data, this example does not require a database. If using a real repository, state handlers must create product `sku-42` before the interaction.

Illustrative Pact JVM JUnit 5 provider verification configuration:

```java
@Provider("product-provider")
@PactBroker(url = "https://broker.example.test")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class ProductProviderPactTest {

    @LocalServerPort
    int port;

    @BeforeAll
    void configureTarget() {
        System.setProperty("pact.provider.url",
                "http://localhost:" + port);
    }

    @State("product sku-42 exists")
    void productExists() {
        // Create sku-42 fixture if provider uses a database.
    }
}
```

This is an illustrative skeleton; annotations, target configuration, broker selectors, and verification publishing depend on the Pact JVM version/plugin. In real projects, use the official provider test configuration of your pinned version and avoid relying on global system properties when tests run in parallel.

### Which Pacts Should Be Verified?

You can configure provider verification to fetch Pacts:

- By specific consumer version in a lab.
- By active development branch.
- By consumer versions currently deployed/released.
- By release policy selectors.

In the initial exercise, verify consumer Pact version `c-2a6e190` so results are easy to read. When moving to a release gate, ensure selectors cover all consumer versions still active in the target environment.

### Provider Versions Must Also Be Immutable

Example:

```text
Provider participant: product-provider
Provider version:    p-91a77d0
Git commit:          91a77d0...
Image tag:           p-91a77d0
```

Provider verification must run against the code/build identified by this version. Published results must use the same version. Never verify code in the current workspace while publishing results under another image's tag.

## 10. Running Baseline Provider Verification

Before intentionally breaking the code, run provider verification with the baseline controller. Expected outcome:

```text
Interaction: checkout reads an available product
Request:     GET /products/sku-42
Expected:    HTTP 200, application/json
Body:        id, name, available
Actual:      HTTP 200, application/json
Result:      PASS
```

Read the report and confirm:

1. Provider participant is `product-provider`.
2. Pact consumer is `checkout-service`.
3. Pact version is `c-2a6e190`.
4. Provider version is the current candidate build, e.g., `p-91a77d0`.
5. The interaction was executed, not pending/ignored.
6. Response status, headers, and body were compared.
7. The verification result was published to the right Pact Broker.

### What Does PASS Prove?

`PASS` proves that the provider version recorded in the verification satisfied the verified Pact content under the test target/state conditions of that run. `PASS` does not prove:

- All endpoints of the provider are compatible.
- All consumer versions have been verified.
- The artifact deployed later is guaranteed to match the verified build.
- Broker deployment records accurately reflect production.
- Production infrastructure has no network, auth, timeout, or data issues.

Results must always be read alongside participant, Pact content, provider version, and test environment.

## 11. Simulating a Deliberate Breaking Change

Now modify the provider DTO:

```java
public record ProductResponse(
        String id,
        String name,
        String isAvailable) {}
```

Update the controller to return:

```java
return ResponseEntity.ok(new ProductResponse(
        "sku-42",
        "Mechanical Keyboard",
        "true"));
```

New response JSON:

```json
{
  "id": "sku-42",
  "name": "Mechanical Keyboard",
  "isAvailable": "true"
}
```

This introduces two changes at once:

1. Field `available` is removed and replaced with `isAvailable`.
2. Boolean type is changed to string.

The consumer DTO still expects boolean `available`. The consumer may deserialize it as default `false` or produce corrupt state depending on Jackson configuration; in this case, the client assertion `product.available() == true` must catch wrong behavior. Provider Pact verification must report a mismatch because the response does not satisfy the contract.

### Re-running Provider Verification

Run against the same consumer Pact version and publish verification under a new provider version, e.g., `p-91a77d0` if that build contains the breaking change. Never reuse the baseline provider version once artifact contents have changed.

Expected result:

```text
Interaction: checkout reads an available product
Expected body field: available (boolean)
Actual body field:   isAvailable (string)
Result:              FAIL
```

Depending on Pact matchers and JSON diff versions, the report may display the mismatch as a missing field, unexpected field, or type mismatch. Read the expected/actual details rather than only the summary line.

### Why Might Provider Unit Tests Still Stay Green?

A unit test such as:

```java
assertThat(productService.find("sku-42")).isNotNull();
```

only proves the service returns an object. It knows nothing about the `available` key or boolean JSON type agreed with consumers. Contract verification checks the boundary that consumers actually observe.

## 12. Reading Verification Failures Systematically

When provider verification FAILS, classify the mismatch:

| Mismatch group | Example | Investigation questions |
|---|---|---|
| Request mismatch | Method/path/header differs from Pact | Does consumer Pact have the right interaction? Did provider route/security change? |
| Status mismatch | Expected `200`, got `404`/`500` | Was fixture created? Are controller/error handler right? |
| Header mismatch | Expected JSON, got HTML or missing header | Did message converter/gateway change? |
| Missing field | Expected `available`, absent in response | Did DTO/Jackson rename or omit null fields? |
| Type mismatch | Expected boolean, got string | Did provider model/schema change type? |
| Value mismatch | Expected `true`, got `false` | Are state fixture/business rules correct? |
| Provider state failure | Failed to create product fixture | Is there an error in state handler/test setup? |
| Connection failure | Cannot reach provider test target | Did server start, and are port/URL right? |

### Investigation Sequence

1. Open the interaction and verify the request Pact sends.
2. Read the expected response in the Pact.
3. Read the actual response in the provider verification report.
4. Compare status and headers first, then body.
5. Determine whether the mismatch stems from contract, implementation, or fixture.
6. Verify the right provider version and Pact content.
7. Fix at the proper source and re-run verification.

Do not automatically edit the Pact to match the actual response. The Pact reflects published consumer needs; change the contract only when the consumer genuinely accepts the new behavior and migration is agreed upon.

### Test Setup Errors vs. Contract Errors

If the provider fails to start or state setup fails, do not conclude the response contract is incompatible. Still, the pipeline must fail: there is no evidence of successful verification. Classify the root cause to fix the right layer, then re-run.

## 13. Restoring Compatibility

For the breaking change in this lab, the direct fix is restoring the wire representation:

```java
public record ProductResponse(
        String id,
        String name,
        boolean available) {}
```

Controller returns:

```java
return ResponseEntity.ok(new ProductResponse(
        "sku-42",
        "Mechanical Keyboard",
        true));
```

Re-run provider verification with a new provider version after fixing. Expected result: `PASS`.

Do not reuse the provider version already published for the artifact containing the breaking change. Create a new build/version, e.g., `p-b72d4f1`, so evidence accurately reflects the new source and artifact.

### When the Change Is a Real Business Requirement

Restoring the old field is not always the right answer. If consumers need a new `availabilityStatus` field, use Expand–Migrate–Contract:

**Expand:** Provider returns both fields:

```json
{
  "id": "sku-42",
  "name": "Mechanical Keyboard",
  "available": true,
  "availabilityStatus": "IN_STOCK"
}
```

**Migrate:** New consumers switch to the new field; old consumers keep using `available`. Publish a new Pact for the new consumer version and verify the provider against both old and new Pacts still supported.

**Contract:** Drop `available` only when no deployed/released consumer still needs it per policy. Removing the old field immediately in a single release can break old consumers even when new consumers are green.

## 14. Reading the Pact Broker Matrix and can-i-deploy

After provider verification is published, open the Broker and verify:

- Consumer participant `checkout-service`.
- Consumer version `c-2a6e190`.
- Provider participant `product-provider`.
- Provider version matching the build under check.
- Verified Pact content/version.
- Verification result `PASS` or `FAIL`.
- Branch metadata and deployment records if the release gate uses them.

Illustrative matrix:

| Consumer version | Provider version | Verification |
|---|---|---|
| `c-2a6e190` | `p-8f31c2a` | PASS |
| `c-2a6e190` | `p-91a77d0` | FAIL |
| `c-2a6e190` | `p-b72d4f1` | PASS |

Interpretation:

- Baseline provider `p-8f31c2a` satisfies the Pact.
- Provider `p-91a77d0` contains the breaking change and fails the Pact.
- Provider `p-b72d4f1` was fixed and verification succeeded.

The matrix does not claim every provider version is compatible with every consumer. It shows only the evidence for Pacts/versions stored in the Broker and selected by the applied selectors.

### Running can-i-deploy for the Right Candidate

Example checking the new provider version:

```bash
pact-broker can-i-deploy \
  --pacticipant product-provider \
  --version p-b72d4f1 \
  --to-environment production
```

This command asks whether exact version `p-b72d4f1` is compatible with relevant consumer versions in `production` per Broker records. If verification is missing, the result may be `Unknown`/insufficient data. Never interpret `Unknown` as `PASS`.

### Interpreting can-i-deploy Results

| Result | Interpretation | Action |
|---|---|---|
| `YES` | Broker has sufficient evidence and finds no incompatibility per selectors | May proceed to other release gates |
| `NO` | A verification failure or incompatibility is identified | Do not deploy; investigate mismatch |
| `Unknown`/insufficient data | Missing Pact, verification, version, or deployment metadata | Supply missing evidence; do not treat as compatible |
| CLI/Broker error | Connection, auth, or configuration error | Fix infrastructure; do not infer compatibility |

Displayed status labels and output details depend on Pact Broker/CLI version. Always read the explanation in the output rather than relying solely on green/red color.

## 15. Deployment Records and Running Versions

`can-i-deploy` needs to know which participant versions are recorded in an environment. After a successful deployment, the pipeline records the deployment:

```bash
pact-broker record-deployment \
  --pacticipant product-provider \
  --version p-b72d4f1 \
  --environment production
```

Run this only after rollout succeeds. Never record a candidate before deployment; if deployment fails or rolls back, the Broker must reflect the version actually left running.

If consumer `checkout-service` version `c-2a6e190` is also running in production, record the consumer deployment per the corresponding workflow. Do not record only the provider and assume the Broker knows the full system state.

### Why Do Deployment Records Matter?

Suppose production is still running provider `p-8f31c2a` and consumer `c-2a6e190`. Candidate `p-91a77d0` has a `FAIL` verification against that consumer Pact. If the consumer's deployment record is missing, selectors might fail to evaluate the active consumer. The `can-i-deploy` result would then fail to reflect production reality.

Checklist:

1. Consistent environment names, e.g., `production`.
2. Identical participant names across publish, verify, `can-i-deploy`, and record.
3. Recorded version matches the actually running artifact.
4. Record only after successful rollout.
5. Rollbacks update records to the restored version.
6. Never use branch names as application versions.

## 16. Extension: Describing the Same Interaction with Spring Cloud Contract

Pact in this lab captures needs from the consumer. Spring Cloud Contract can be used in a producer-driven workflow where the provider manages a DSL and generates provider verification tests and stub mappings. Both tools can complement each other, though they do not automatically share the same verification evidence format.

Example SCC contract for the baseline response:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    name "get_available_product"
    description "Checkout receives an available product"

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

The provider can configure a base class and Gradle plugin to generate tests:

```groovy
contracts {
    baseClassForTests = 'example.product.ContractVerifierBase'
}
```

Common Gradle SCC tasks:

```bash
./gradlew generateContractTests
./gradlew contractTest
./gradlew verifierStubsJar
```

Task names and packaging depend on plugin version and configuration. Confirm that generated tests actually execute and stubs are built from the right contract. Never manually edit generated sources.

### Testing a Breaking Change with SCC

1. Keep the DSL specifying boolean field `available`.
2. Change the provider DTO to string `isAvailable`.
3. Generate and run provider contract tests.
4. Observe the response body assertion failure.
5. Restore the implementation or update the contract after consumer migration agreement.
6. Regenerate tests and stubs from the reviewed DSL.

An SCC generated provider test proves the provider satisfies the DSL for the tested build. It does not automatically create a Pact Broker verification result. If release policy relies on Pact Broker, you must still publish Pacts and provider verification per the Pact workflow.

## 17. Integrating the Exercise into CI/CD

A consumer pipeline:

```text
checkout commit
  -> run ProductClient Pact test
  -> generate Pact file
  -> publish Pact with consumer version and branch
```

A provider pipeline:

```text
checkout provider commit
  -> build immutable artifact
  -> run provider verification against selected Pact versions
  -> publish verification with provider version
  -> package/publish provider artifact
```

Release pipeline:

```text
resolve exact candidate version and artifact digest
  -> pact-broker can-i-deploy
  -> deploy exact tested artifact
  -> record-deployment after successful rollout
```

Example release gate logic:

```bash
set -euo pipefail

pact-broker can-i-deploy \
  --pacticipant product-provider \
  --version p-b72d4f1 \
  --to-environment production

# Deploy only the artifact built and verified under the version above.
# Record deployment after successful rollout.
```

This illustrates the flow rather than a runnable script. In real CI, the version must be resolved from build metadata rather than hard-coded. The pipeline must halt if verification fails, the Broker lacks data, or `can-i-deploy` cannot determine compatibility per policy.

### Evidence to Retain

| Evidence | Identifier |
|---|---|
| Consumer Pact | `checkout-service` + consumer version |
| Provider verification | `product-provider` + provider version |
| Git source | Commit SHA of each application |
| Artifact | Image tag and digest |
| Environment | `staging`/`production` |
| Release decision | `can-i-deploy` output and execution timestamp |
| Deployment | Participant/version/environment after rollout |

Do not share one `APP_VERSION` variable across two independently built applications. Never use mutable tags or `latest` as sole proof of a tested artifact.

## 18. Troubleshooting: Read Results Before Editing Code

| Symptom | Possible cause | Action |
|---|---|---|
| Consumer test PASSES but no new Pact file | Test did not run or wrong output path | Check test discovery and Pact output |
| Pact Broker does not show consumer version | Publish failed, wrong URL or credentials | Check publish logs and Broker endpoint |
| Provider verification finds no Pact | Consumer has not published or wrong selector | Check Pact content/version and selector |
| Provider test cannot connect | Server did not start or wrong target URL/port | Check provider test target |
| Verification FAILS due to missing field | DTO/Jackson changed wire key | Compare expected/actual JSON |
| Verification FAILS due to status | Controller/error handler changed status | Check routes and state fixtures |
| Verification exists but `can-i-deploy` says missing | Wrong provider version or different Pact content | Match participant/version/content |
| `can-i-deploy` queries wrong artifact | Pipeline passes old version | Synchronize version from build to deploy |
| `can-i-deploy` `Unknown` | Missing verification/deployment metadata | Supply evidence; never treat `Unknown` as `PASS` |
| `can-i-deploy` `NO` | Identified incompatibility | Hold release, read mismatch and plan migration |
| Broker auth/network error | Wrong credentials/URL | Fix connectivity; do not infer compatibility |
| Broker matrix missing old consumer | Missing deployment record/selector | Synchronize environment records and policy |
| SCC `contractTest` green but zero tests ran | Wrong DSL discovery or task wiring | Check generated sources and reports |

### Quick Classification Rules

- **Mismatch:** expected and actual responses differ. Investigate contract, implementation, and fixtures.
- **Missing evidence:** no matching Pact/verification/version exists. Supply data or re-run verification.
- **Wrong identity:** participant/version does not point to the build to deploy. Fix pipeline mapping.
- **Infrastructure error:** Broker/provider target unreachable. Fix environment; no compatibility decision yet.
- **Compatibility decision `NO`:** incompatibility evidence exists. Hold release and address the change.

## 19. Hands-on Exercise and Results Matrix

Execute in order:

1. Run the consumer Pact test against the baseline provider and generate the Pact.
2. Publish the Pact under an immutable consumer version.
3. Run provider verification against the baseline controller and publish the result.
4. Confirm the Broker shows `PASS` for the exact consumer/provider versions.
5. Intentionally change boolean `available` to string `isAvailable`.
6. Build a new provider version and re-run verification.
7. Read the expected/actual mismatch and identify this as a breaking change.
8. Restore the old field or add a new field following Expand–Migrate–Contract.
9. Build a new provider version distinct from the breaking-change version.
10. Re-verify and confirm `PASS`.
11. Run `can-i-deploy` for the right provider version and environment.
12. Only after passing the release gate, deploy the artifact; record the deployment after successful rollout.

### Results Matrix to Record

| Run | Consumer version | Provider version | Change | Verification | Release decision |
|---|---|---|---|---|---|
| Baseline | `c-2a6e190` | `p-8f31c2a` | `available` boolean | PASS | Eligible per policy |
| Breaking | `c-2a6e190` | `p-91a77d0` | `isAvailable` string | FAIL | Do not deploy |
| Fixed | `c-2a6e190` | `p-b72d4f1` | Restore `available` boolean | PASS | Run `can-i-deploy` |
| Expanded (if tried) | `c-2a6e190` and new consumer | `p-c83f102` | Both old and new fields present | Verify each supported Pact | Migrate before removing old field |

These are expected outcomes for comparison. During practice, record your actual versions and actual outputs; never mark `PASS` if tests did not run or verification was not published.

### Questions for Reading the Report

1. Which Pact was verified? Which consumer version published it?
2. Which provider version did provider verification run against?
3. What keys and types does the expected response require?
4. What keys and types does the actual response contain?
5. Is the mismatch in status, header, body, provider state, or connection?
6. Was the verification result published to the Broker?
7. Is `can-i-deploy` querying the right candidate artifact and environment?
8. Does the environment matrix include all deployed consumer/provider versions?

## 20. Completion Checklist

- [ ] Consumer test calls the real HTTP client via the Pact mock server.
- [ ] Pact file contains accurate consumer/provider and interaction.
- [ ] Pact is published with an immutable consumer version.
- [ ] Provider verification runs against a well-identified provider build.
- [ ] Verification result is published under the exact provider version.
- [ ] Baseline verification PASSES.
- [ ] Breaking change produces a clear mismatch.
- [ ] Expected/actual diff is read and root cause classified.
- [ ] Pact is not edited to match the implementation without consumer agreement.
- [ ] New provider version after fixing is re-verified.
- [ ] Broker matrix shows accurate participant/version/result.
- [ ] `can-i-deploy` uses the exact version and environment.
- [ ] Deployment record is updated only after successful rollout.
- [ ] Role of SCC generated tests/stubs alongside Pact is understood.

**Key takeaway:** A compatibility-breaking change must produce readable evidence: which interaction the consumer published, which provider version was verified, where expected and actual diverge, and which version the Broker evaluates for which environment. By preserving exact participant, version, and artifact identities from test through deployment, the team detects breaking changes before release instead of letting consumers discover them in production.
