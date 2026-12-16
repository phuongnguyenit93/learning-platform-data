# Reusability of Verification Results When Contract Content Is Unchanged

## 1. Real-world problem: applications change versions while communication requirements stay identical

In a Java/Spring project with multiple builds per day, not every commit alters how applications communicate over HTTP. Teams fix logging, tune queries, tweak UI, or refactor a service while consumer API calls remain identical. If every commit forced providers to re-verify every identical contract, pipelines would waste time without producing much new evidence.

**Pact Broker can reuse provider verification evidence for unchanged Pact content**, when existing evidence remains valid for the provider version under evaluation. This mechanism relates to **contract content** and **application versions**: two connected yet distinct concepts.

Let us use two Spring Boot applications:

- `checkout-consumer`: shopping cart application calling an HTTP API to fetch product details.
- `product-provider`: application serving the `GET /products/{id}` endpoint.

The consumer writes Pact tests and publishes the Pact with an application version to the Broker. The provider fetches relevant Pacts, runs verification against the real application, and sends results to the Broker. A step like `can-i-deploy` then evaluates compatibility between versions slated for deployment and those running in the target environment.

The goal of this lesson in the **Versions and Branches** chapter is to understand **when existing verification results can be reused, when fresh verification is required, and why reuse does not mean skipping tests**. This knowledge serves Pact and Pact Broker pipelines while clarifying differences from Spring Cloud Contract's contract/stub management.

## 2. Four objects to distinguish

| Object | Example | What it describes |
|---|---|---|
| **Consumer application version** | `checkout-consumer@c101` | Specific build that generated or published the contract |
| **Pact content** | Content A: `GET /products/sku-42`, response with `id` and `name` | Set of interactions, provider states, matchers, and wire expectations |
| **Provider application version** | `product-provider@p501` | Specific build used to verify the provider |
| **Verification result** | `p501` verified content A: PASS | Evidence that a provider version satisfies a specific Pact content |

An **application version** should be an immutable identifier, such as a Git commit SHA or a build ID tied accurately to an artifact. `main` and `release/1.x` are branch names that move across commits; they are not immutable build identifiers.

**Pact content** can be shared by multiple consumer versions. Pact Broker recognizes when publications point to identical contract content, stores the association between application versions and that content, and utilizes applicable stored verification results. In this lesson, identical content is labeled *A* and new content *B*; A/B are illustrative labels, **not** a separate version field you type into a Pact file.

Verification results bind to the **provider version and exact Pact content tested**. A PASS for another provider version or different Pact content cannot be treated as equivalent merely because the endpoint name matches.

## 3. A concrete Pact between two Java/Spring applications

The consumer uses a Spring client to read a product:

```java
public record ProductDto(String id, String name) {}

public final class ProductGateway {
    private final RestClient client;

    public ProductGateway(RestClient client) {
        this.client = client;
    }

    public ProductDto getById(String id) {
        return client.get()
                .uri("/products/{id}", id)
                .retrieve()
                .body(ProductDto.class);
    }
}
```

The corresponding contract requires the provider to be able to return:

```http
GET /products/sku-42
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "sku-42",
  "name": "Mechanical Keyboard"
}
```

Pact interaction declaration in Pact JVM:

```java
@Pact(consumer = "checkout-consumer")
RequestResponsePact existingProduct(PactDslWithProvider builder) {
    return builder
            .given("product sku-42 exists")
            .uponReceiving("get a product needed by checkout")
            .path("/products/sku-42")
            .method("GET")
            .willRespondWith()
            .status(200)
            .headers(Map.of("Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                    .stringValue("id", "sku-42")
                    .stringType("name", "Mechanical Keyboard"))
            .toPact();
}
```

This snippet defines the interaction; an actual test also needs the Pact mock server, a call through `ProductGateway`, and assertions. If the production client uses Jackson DTOs, tests should invoke the Spring-configured client/DTO. Running consumer contract tests generates a JSON file capturing requests and responses to protect. Each consumer version publishes the Pact under its own version.

In this example, **content A** includes interaction `GET /products/sku-42`, state `product sku-42 exists`, status `200`, and JSON expectations. Pact does not describe the provider's SQL schema, internal fields, or full cart business logic.

## 4. First run: one Pact content, one verification result

Suppose these steps occurred:

1. Consumer `c101` runs Pact tests and publishes content A to the Broker.
2. Provider `p501` fetches content A, prepares provider state, and runs verification against the real Spring Boot endpoint.
3. Verification PASSES and results are published with `provider version = p501`.

```text
checkout-consumer@c101
          |
          | publishes
          v
     Pact content A  <----- verifies PASS ----- product-provider@p501
          |
          v
  Pact Broker stores content,
  link to c101, and evidence p501/A
```

This is **evidence for content A against provider `p501`**. It does not prove every feature inside consumer `c101` works, nor guarantee other provider builds return the same response.

If verification passes without publishing to the Broker, deployment checks querying the Broker cannot see this evidence. Distinguish **tests passing in the terminal** from **the Broker receiving a verification result tied to the right version**.

## 5. Reuse: consumer `c102` arrives, yet Pact remains A

The team updates cart status rendering in `checkout-consumer`, producing build `c102`. The HTTP client still calls `GET /products/sku-42` and expects `id` and `name` as before. Consumer Pact tests rerun and produce content A.

```text
checkout-consumer@c101 -----\
                            +----> Pact content A
checkout-consumer@c102 -----/             ^
                                          |
                                  PASS by provider@p501
```

| Observation | `c101` | `c102` |
|---|---|---|
| Application version | `c101` | `c102` |
| Source/build | Build before refactor | Build after refactor |
| Generated Pact | A | A |
| HTTP interaction consumer needs | As in example | Unchanged |
| Provider considered | `p501` | `p501` |
| Existing verification result for `p501/A` | PASS | Same `p501/A` evidence can be used by Broker |

When the consumer publishes the Pact under version `c102`, the Broker records **`c102` uses content A**. Because `p501` already verified that exact content A successfully, the Broker can use stored result `p501/A` when evaluating compatibility of `c102` with `p501`. There is no need to generate a fresh provider verification result just to re-verify **identical Pact content** against the **same provider version**.

**Three key conditions for this reuse example:**

- The Pact content published by `c102` is recognized by the Broker as identical to the verified content A (not merely "looks close").
- Existing PASS evidence belongs to the **exact provider version `p501`** and the relevant participant/contract pair, not a different provider build.
- Evidence is recorded in the Broker, and deployment queries select the exact consumer/provider versions, branch, and target environment.

Having `c102` produce the same Pact as `c101` **does not guarantee `c102` is bug-free**: the consumer must still run unit tests, Pact consumer tests, and other needed checks against `c102`'s exact code. Reuse here applies to **evidence that the provider satisfies Pact content A**, not skipping consumer testing.

### Why still publish the Pact for `c102`?

Without publishing under version `c102`, the Broker cannot be sure **version `c102`** uses Pact A. A `c102` version absent from the Broker cannot be properly evaluated by `can-i-deploy`. Thus the typical workflow is:

```text
Build c102
   |
   v
Run consumer Pact tests
   |
   v
Publish Pact A + consumer version c102 + branch
   |
   v
Broker recognizes existing content A
   |
   v
Broker reuses matching verification result when evaluating c102 against p501
```

You **do not need to invent a name like "contract A version 2"** when only the application changes. The Broker manages links between contract contents and application versions.

## 6. Cases where reuse must NOT be inferred

### 6.1. Provider moves from `p501` to `p502`

Suppose `product-provider` upgrades Spring Boot, changes Jackson serializers, refactors controllers, or tunes database queries, creating build `p502`. The consumer still uses Pact A.

```text
Pact A ----- verified PASS by -----> provider@p501
   |
   +------- needs evidence for ----> provider@p502
```

`p501`'s PASS result **does not automatically prove** `p502` satisfies A. A DTO mapping change might accidentally rename `name` to `displayName` even while service logic stays right. Provider verification must run against artifact `p502` and publish results tied to that version. Never copy or alter `p501`'s result version to make it look as if `p502` PASSED.

Principle: unchanged Pact content avoids **redundant re-verification solely because a consumer version changed**; it never permits assuming compatibility for a **new provider version**.

### 6.2. Consumer `c103` creates Pact content B

Version `c103` adds a requirement for selling price:

```json
{
  "id": "sku-42",
  "name": "Mechanical Keyboard",
  "unitPrice": 49.90,
  "currency": "USD"
}
```

Consumer Pact tests add matchers for `unitPrice` and `currency`, producing **content B**. Result `p501/A` PASS does not prove `p501/B` PASSES.

This **does not mean `p501` definitely FAILS B**. Provider `p501` might already return both new fields in real responses even though Pact A did not ask for them. Run verification for content B; only real results reveal whether `p501` satisfies B.

### 6.3. Same path, different matchers or provider states

Suppose both Pact A and B target `GET /products/sku-42`, yet:

- A only requires field `name` to be any string; B requires a specific meaningful value.
- A covers HTTP status `200`; B adds a `404` error case.
- A uses state `product sku-42 exists`; B uses state `product sku-42 is out of stock`.
- A expects a JSON number; B expects a JSON string on the same field.

Those are distinct contract contents likely creating different verification requirements. Never judge reuse simply by comparing paths, DTO class names, or interaction descriptions.

### 6.4. Changes to JSON "irrelevant" to humans

Changing example values, interaction descriptions, matchers, or formatting can alter the Pact file. Depending on contents and Broker recognition, prior results may no longer apply as identical content. **Business-level equivalence does not automatically mean Broker-recognized content identity.**

To know whether a publication linked to existing Pact content and evidence, inspect Broker data and `can-i-deploy` outcomes rather than guessing from a casual diff of a few fields.

## 7. Matrix example: which results can be used?

Suppose the Broker holds this history:

| Consumer version | Pact content | Provider version | Available evidence | Conclusion for that pair |
|---|---|---|---|---|
| `c101` | A | `p501` | `p501/A = PASS` | Valid evidence exists |
| `c102` | A | `p501` | `p501/A = PASS` | Existing evidence can be reused |
| `c103` | B | `p501` | No `p501/B` yet | Insufficient evidence |
| `c103` | B | `p502` | `p502/B = PASS` | Valid evidence exists |
| `c102` | A | `p502` | No `p502/A` yet | Cannot infer from `p502/B` |
| `c104` | A | `p501` | `p501/A = PASS` | Reusable if `c104` published A |
| `c104` | A | `p503` | No `p503/A` yet | New provider needs corresponding evidence |

These PASS/"not yet" values are **hypothetical data for learning reasoning**. Real deploy decisions also depend on which versions run in the target environment and which Pacts are selected for evaluation.

### Same Pact content does not mean same deployability

Suppose production runs provider `p502`, yet only `p502/B` verification exists. Consumer `c102` still uses A; even if `p502` likely supports A, the Broker needs matching evidence for A or validly recorded compatibility links. **A PASS for B does not replace a PASS for A.**

If staging runs `p501` and production runs `p502`, the same consumer version `c102` can yield different deploy check results across the two environments. `can-i-deploy` is a query per **specific version and environment**, not a fixed PASS flag on Pact A.

## 8. Branch and environment: reusing evidence vs selecting contracts

A provider may serve multiple consumer versions concurrently. For instance:

- `checkout-consumer@c101` in production, Pact A.
- `checkout-consumer@c102` on `main`, also Pact A.
- `checkout-consumer@c103` on a feature branch, Pact B.

In the provider pipeline, contract selection can use deployed/released consumer versions in environments, latest Pacts on main branches, and WIP/pending policies. Pact selection decides **which contents need attention**; result reuse relies on **which contents already have matching verification evidence**.

| Component | Question it answers |
|---|---|
| Consumer version | Which checkout build is being evaluated? |
| Consumer branch | Which development branch published the Pact? |
| Provider version | Which `product-provider` build ran verification? |
| Pact content | Which exact requests/responses and matchers must be supported? |
| Environment | Which version is actually running or marked released at the target? |
| Verification result | For this content, did that provider version PASS/FAIL? |
| `can-i-deploy` | Is there sufficient compatibility evidence to deploy the queried version to the target environment? |

Never use `main`, `latest`, or an environment name in place of an **immutable application version**. Branches advance by commit; two branches can both publish content A, yet specific application versions and environments must still be identified.

### Pending and WIP are not PASS evidence

A new Pact on a feature branch may be selected for verification as a pending/WIP Pact depending on Broker and Pact JVM config. Pending controls how a new failure affects provider pipeline status. It **does not turn FAIL into PASS**, nor prove the new contract is deployable. When a result is marked pending, distinguish the real verification outcome from whether the job fails.

## 9. Consumer pipeline: still run tests and publish every version

A Spring Boot consumer pipeline can perform:

1. Check out the exact Git commit forming an immutable consumer version.
2. Build and run unit tests and consumer Pact tests using a real HTTP client or Pact mock server.
3. Read generated Pact files, e.g., `target/pacts` (Maven) or `build/pacts` (Gradle).
4. Publish the Pact to the Broker with the build's **consumer version** and accurate branch metadata.
5. Before deployment, call `can-i-deploy` for the version and target environment.
6. After successful deployment, record the deployment/release in the Broker per team workflow.

Illustrative Pact Broker CLI commands in a POSIX shell (CLI must be installed and Broker credentials provided securely via environment):

```bash
# Version is the immutable commit or build ID of checkout-consumer.
pact-broker publish ./target/pacts \
  --consumer-app-version "c102" \
  --branch "main"

pact-broker can-i-deploy \
  --pacticipant "checkout-consumer" \
  --version "c102" \
  --to-environment "production"
```

Syntax and auth mechanisms depend on the installed tool version. On Windows PowerShell, line continuation differs from POSIX shells. The commands above illustrate workflow, not executed commands. If `target/pacts` does not exist, check your project's test output config.

**Never skip publishing just because the Pact file matches before.** The Broker still needs to know `c102` exists and which content belongs to it. Conversely, never edit the Pact filename to force a new "contract version" if interactions did not change.

### Should you write a custom hash check to skip publishing?

Usually **no**. Hand-rolled file hash comparisons in CI can misfire due to serialization, property ordering, metadata, or output paths. Rely on the Broker's built-in contract content and verification evidence management instead of maintaining duplicate comparison logic in the pipeline. More importantly, skipping publish because a file looks identical breaks the link between the new consumer version and Pact content in the Broker.

## 10. Provider pipeline: verify the provider build being released

Provider verification in Spring Boot can target an HTTP server on a random port to exercise real serializers, controllers, and request mappings:

```java
@Provider("product-provider")
@PactBroker
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class ProductProviderContractTest {
    @LocalServerPort
    int port;

    @BeforeEach
    void before(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("product sku-42 exists")
    void existingProductState() {
        // Prepare isolated test database data, repeatable across runs.
    }
}
```

This is a skeleton example; add dependencies/imports, Broker URL and credentials, consumer selectors, verification result publishing config, and provider version matching your Pact JVM version. Those pieces **do not appear automatically** just from adding `@PactBroker`.

When a new provider build `p502` arrives, the pipeline fetches relevant Pacts, verifies against artifact `p502`, publishes results with exact version/branch, and uses results to gate deployment. Even when all consumers still publish Pact A, proving `p501/A` PASSED never substitutes for verifying `p502/A`.

Provider state `product sku-42 exists` must create stable fixtures without depending on production data or earlier tests. If tests are non-repeatable, verification results can drift and undermine the reuse workflow.

## 11. How do Pact Broker and Spring Cloud Contract differ?

Pact is consumer-driven: consumers generate contract content from interactions they actually use; providers verify and publish results to the Broker. **Reusing evidence for identical Pact content and the same provider version** is behavior driven by Broker-managed data.

Spring Cloud Contract typically stores contracts alongside the provider, generating provider tests and stubs (e.g., as Maven artifacts) for consumers to download. An older stub artifact can be used by multiple consumer builds if the contract stays compatible, yet reusing a stub artifact **does not automatically create a verification result in Pact Broker**. Teams using Spring Cloud Contract without Pact Broker need versioning, generated test, and release-gate policies tailored to that workflow.

Never confuse "consumer reusing a stub" with "Pact Broker reusing provider verification results." One reuses HTTP simulation fixtures for tests; the other reuses **evidence that a specific provider version satisfied specific contract content**.

## 12. Limits to keep in mind

**Limit 1 — Does not replace testing the new consumer.** `c102` may share Pact A while introducing bugs in new service logic. Run unit/integration tests and consumer Pact tests on build `c102` before publishing.

**Limit 2 — Does not replace verifying the new provider.** `p502` can differ from `p501` in routes, status codes, Jackson DTOs, security filters, or request handling even when contract A is unchanged.

**Limit 3 — Do not infer identical content from method/path alone.** Provider states, request/response headers, bodies, matchers, and other interactions all matter.

**Limit 4 — Do not infer safe deployment from a single PASS.** You need the exact versions, exact Pact content, exact provider, and target environment data. A PASS from another branch does not automatically authorize every release.

**Limit 5 — Negative results are never "reused as success."** If `p501/A` FAILED, `c102` publishing the same A does not turn it into PASS. Without valid compatibility evidence, never ignore failures just because the Broker recognizes the Pact content as pre-existing.

**Limit 6 — Verification results must be published properly.** Pact Broker cannot automatically observe tests run on a laptop. If a job prints PASS in a terminal without sending verification results, `can-i-deploy` cannot rely on it.

**Limit 7 — Never reuse across wrong participants.** A verification result for `checkout-consumer / product-provider` is not a certificate for another consumer or provider merely sharing similar JSON structures.

## 13. Diagnosing common situations

| Symptom | Likely causes to inspect | Appropriate action |
|---|---|---|
| Build `c102` publishes same Pact as `c101` yet `can-i-deploy` blocks | Missing provider verification for target environment version, missing deployment data, or `c102` published with wrong version | Check Broker data for `c102` and environment, not just Pact file diff |
| Provider `p502` has HTTP API identical to `p501` yet remains unverified | Verification not run or not published for `p502` | Verify exact build `p502` against relevant Pacts |
| Pact A and Pact B share path yet results do not reuse | Differences in matchers, body, provider state, or Broker-recognized content | Compare full interactions and run required verification |
| New consumer has Pact A, `p501/A` PASSED, yet business bug occurs | Contract tests only guard expressed HTTP terms | Check unit/integration/business tests on new consumer |
| Broker shows Pact yet shows no verification result | Provider job failed to publish or used wrong provider version | Check publish config, participant, version, and auth |
| Provider test with pending Pact FAILS while pipeline stays green | Pending rules separate failure reporting from build policy | Never treat failure as PASS; inspect `can-i-deploy` before deploying |
| Results differ between staging and production | Environments hold different deployed version sets | Query `can-i-deploy` per specific target environment and version |

## 14. Practice exercise: simulating Broker history

You do not need two running apps to answer Part A; Part B can be practiced against a local Broker with Pact JVM, Maven, or Gradle.

### Part A: reasoning from hypothetical data

Suppose publications and verifications happen in sequence:

```text
1) c101 publishes A
2) p501 verifies A -> PASS (published)
3) c102 publishes A
4) c103 publishes B
5) p501 verifies B -> FAIL (published)
6) p502 verifies A -> PASS (published)
7) p502 verifies B -> PASS (published)
8) c104 publishes A
```

Answer:

1. At step (3), why can `c102` leverage `p501/A` evidence without re-verifying simply because the consumer version changed?
2. At step (4), why can we not yet assert `p501` satisfies B?
3. At step (6), why must a result be produced for `p502/A` even though `p501/A` PASSED?
4. At step (8), which results can `c104` use when considering Pact A alone?
5. If production runs `p501` at step (5), does `c103` have sufficient evidence to deploy? If production moves to `p502` at step (7), what changes?

**Hint:** `c104` uses A and can benefit from `p501/A` or `p502/A` evidence depending on the queried provider version. `c103` requires B and cannot substitute a PASS for A. Real `can-i-deploy` output also depends on accurate Broker deployment/release records for the environment.

### Part B: observing with real tools

1. In `checkout-consumer`, create a Pact for `GET /products/sku-42` and publish with commit SHA `c101`.
2. Run verification using `product-provider` version `p501` with isolated test data and publish PASS.
3. Modify consumer code unrelated to HTTP interactions; create version `c102`, rerun consumer Pact tests, and publish.
4. Observe in Broker: new version `c102` exists, yet Pact content used by `c101/c102` stays equivalent under Broker content recognition.
5. Run `can-i-deploy` checking `c102` against an environment holding `p501` and inspect the returned evidence.
6. Add `currency` requirement in consumer, generating content B under version `c103`; observe verification status against `p501`.
7. Create provider build `p502`, run verification against relevant Pact A/B, publish results, and re-check deployability.

Record in a table:

| Consumer version | Pact content | Provider version | Verification | Target environment | `can-i-deploy` outcome |
|---|---|---|---|---|---|
| `c101` | A | `p501` | PASS | `staging` | Record on run |
| `c102` | A | `p501` | Reuses `p501/A` evidence | `staging` | Record on run |
| `c103` | B | `p501` | Actual PASS/FAIL | `staging` | Record on run |
| `c103` | B | `p502` | Actual PASS/FAIL | `production` | Record on run |

When practicing with a real Broker, never manually mark an untested pair as PASS. If `can-i-deploy` reports missing evidence, pinpoint whether it is a missing Pact publication, provider result, or environment record.

## 15. Self-assessment

You have mastered this topic when you can explain:

- A **new consumer version** can produce the **same Pact content**; the Broker knows which content each new version uses when published properly.
- A provider verification result published for **identical Pact content and the same provider version** can be reused by the Broker when evaluating compatibility for another consumer version using that same content.
- Whenever **Pact content changes** or **provider version changes**, compatibility must not be inferred from obsolete results.
- Evidence reuse never replaces running **consumer Pact tests**, testing the new app, managing provider state data, and checking `can-i-deploy` per specific version/environment.
- Branches and environments select the right Pacts/versions to evaluate; they never replace immutable application versions.

In Java/Spring systems with many independent builds, accurately understanding this reuse capability reduces redundant verification while keeping evidence trustworthy and catching integration-breaking changes prior to deployment.
