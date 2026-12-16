# Comparing the Pact Workflow with Spring Cloud Contract

When a Java/Spring development team wants to prevent API changes from breaking integrated systems, two common choices are **Pact** and **Spring Cloud Contract (SCC)**. Both turn expectations between consumer and provider into automated tests, yet they differ in how contracts are created, expectations are communicated, and compatibility evidence is stored. Choosing a tool merely because both can "mock an API" misses the most important questions: **who defines the contract, who executes verification, and what basis is used to decide whether deployment is allowed?**

This lesson belongs to the **Tools and Environments** chapter of the contract testing practice module. It compares a complete workflow for Java/Spring: consumer writing interactions, provider verifying contracts, generating and using stubs, isolating data, detecting breaking changes, managing versions, and integrating CI/CD. The focus is understanding the differences so workflows are structured properly, rather than treating Pact and SCC as interchangeable libraries.

## 1. The Shared Problem: A Consumer Needs Part of a Provider's Behavior

Suppose a system has two independent applications:

- `checkout-service`: consumer calling an HTTP API to obtain price details before finalizing an order.
- `catalog-api`: Spring Boot provider returning product data and selling prices.

The consumer calls:

```http
GET /products/sku-42 HTTP/1.1
Accept: application/json
```

Expected response:

```json
{
  "sku": "sku-42",
  "name": "Coffee Grinder",
  "price": {
    "amount": 89.90,
    "currency": "USD"
  },
  "available": true
}
```

Checkout code actually only uses `sku`, `price.amount`, and `price.currency`. If the provider changes `price` from an object to a string, the consumer may fail; if the provider only adds `imageUrl`, the consumer may keep working. To catch integration-breaking changes without spinning up the whole system on every build, two pieces of evidence are needed:

1. **Consumer-side test:** consumer code can construct the request and read the response matching the described expectations.
2. **Provider-side verification:** the real provider build can produce responses meeting those expectations under corresponding data conditions.

Pact and Spring Cloud Contract both contribute to producing these two kinds of evidence, yet differ in how contracts travel and how artifacts are distributed.

## 2. Overview Table: Similarities and Differences

| Aspect | Pact and Pact Broker | Spring Cloud Contract |
|---|---|---|
| Common focus | Consumer-driven contract: consumer expresses the API slice it actually uses | Contract-first or producer-/consumer-driven depending on organization; commonly a contract DSL drives provider verification and stub generation |
| Contract source | Consumer-side tests generate Pact files describing interactions | Groovy/YAML/supported DSL, typically residing in the provider repo or a dedicated contract repo |
| Consumer-side testing | Runs real client against Pact-created mock provider | Runs client against stubs generated/distributed from contracts, usually via Stub Runner |
| Provider verification | Provider verifier runs interactions from Pacts against real app and reports results | Verifier plugin generates tests from contracts; generated tests run against provider app |
| Artifact exchange | Pact files, typically published to Pact Broker | Contract definitions and stub JARs/WireMock mappings, typically published via Maven repository |
| Version evidence management | Pact Broker stores contract versions, verification results, branches, and environment info | Usually relies on repositories, artifact coordinates, Git/CI, and team conventions; no Pact Broker-like matrix by default |
| Deployment gate | `can-i-deploy` based on evidence known to the Broker | Usually custom CI/CD rules based on provider tests, stub compatibility, and artifact versions |
| Ecosystem reach | Implementations across many languages and protocols | Deeply integrated with Spring and JVM build tools |
| Provider fixture setup | Provider state handlers such as `@State` | Fixture setup in generated-test base classes, hooks, and SCC test infrastructure |
| Key concerns | Managing selectors, versions, publishing results, and deployment records | Managing contract ownership, test/stub generation, artifact versions, and consumer/provider sync |

**Do not conclude that Pact is only managed by consumers, or that SCC forces providers to own contracts.** Those are common styles; either tool can fit multiple organizational patterns. The practical distinction is that Pact builds its workflow around **consumer-expressed interactions and per-participant/version pair verification**, whereas SCC builds its workflow around **a DSL contract compiled into provider tests and stub artifacts**.

## 3. The Pact Workflow: Consumer Creates Expectations, Provider Verifies

### 3.1. Standard Flow

```mermaid
flowchart TD
    A["Checkout CI: write and run consumer Pact test"] --> B["Generate pact: checkout-service -> catalog-api"]
    B --> C["Publish Pact + consumer version/branch"]
    C --> D["Pact Broker stores contract"]
    D --> E["Catalog CI selects relevant pacts"]
    E --> F["Provider state + verification on real catalog-api"]
    F --> G["Publish result + provider version"]
    G --> H["can-i-deploy per environment"]
    H --> I["Deploy, then record deployment"]
```

Step by step:

1. The `checkout-service` team writes tests describing requests to `catalog-api` and the responses checkout code needs.
2. The Pact mock provider serves sample responses; tests use **checkout's real HTTP client** to call the mock and verify consumer behavior.
3. When tests pass, a Pact file is produced in the consumer build's artifacts.
4. CI publishes the Pact along with consumer identity, provider identity, an immutable build version, and branch to the Pact Broker.
5. Provider CI fetches relevant pacts (not just a single latest pact) and runs verification against the provider app being built.
6. The provider prepares data for each `given` (provider state) and checks its own app's actual responses.
7. CI publishes provider verification results tagged with the provider version.
8. Before deploying, the pipeline queries `can-i-deploy` for the participant version and target environment; after successful deployment, it records the deployment so the Broker has data for next time.

The result is a compatibility matrix between **consumer versions** and **provider versions** for each integration relationship. A provider with multiple consumers must satisfy the pacts of consumer versions still active in protected environments.

### 3.2. Defining Interactions on the Consumer with Pact JVM

Condensed Pact JVM/JUnit 5 example focusing on schemas and participant names:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "catalog-api")
class CheckoutCatalogPactTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact priceOfAvailableProduct(
            PactDslWithProvider builder) {
        return builder
            .given("product sku-42 is available with price")
            .uponReceiving("checkout requests a priced product")
                .method("GET")
                .path("/products/sku-42")
            .willRespondWith()
                .status(200)
                .headers(Map.of("Content-Type", "application/json"))
                .body(new PactDslJsonBody()
                    .stringType("sku", "sku-42")
                    .object("price")
                        .decimalType("amount", 89.90)
                        .stringValue("currency", "USD")
                    .closeObject())
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "priceOfAvailableProduct")
    void checkoutReadsPrice(MockServer mockServer) {
        CatalogClient client = new CatalogClient(mockServer.getUrl());

        ProductPrice price = client.findPrice("sku-42");

        assertEquals("USD", price.currency());
    }
}
```

Imports, Pact dependencies, `CatalogClient`, and `ProductPrice` belong to the real project integration. Meaning:

- `@Pact(consumer = "checkout-service")` identifies the application using the API.
- `@PactTestFor(providerName = "catalog-api")` identifies the provider.
- `uponReceiving(...)` describes behavior the consumer genuinely needs.
- `given(...)` describes the precondition on the provider; it does not seed databases during consumer tests.
- `stringType` and `decimalType` verify data types; `stringValue` locks a required business value.
- The body only describes fields checkout depends on: the provider can return extra fields like `name`, `available`, or `imageUrl` as long as they do not violate pact response matching.

Consumer tests fail if the client fails to send the right request to the mock server or cannot process the sample response; **they do not prove the real `catalog-api` build is correct**. That is the responsibility of provider verification.

### 3.3. Provider Verification with Spring Boot

Skeleton JUnit 5 example in the `catalog-api` repository:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Provider("catalog-api")
@PactBroker
class CatalogPactProviderTest {

    @LocalServerPort
    int port;

    @Autowired
    ProductRepository products;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("product sku-42 is available with price")
    void availableProduct() {
        // Runs solely against an isolated test database.
        products.deleteAll();
        products.save(productFixture("sku-42", "89.90", "USD"));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

This snippet is an illustrative skeleton: `productFixture` and entity/repository types must be defined in the project; Broker URL, authentication, selectors, and publishing verification results must be configured. Most importantly, provider states **must not depend on random data or interaction execution order**.

If the provider changes `price.amount` to a string, an interaction with a numeric matcher can detect the incompatibility. If the provider adds `imageUrl`, standard Pact response matching does not treat additional keys as errors. This testing style avoids locking down the entire API schema when a consumer only needs a subset of fields.

### 3.4. The Pact Broker Stores Evidence, Not Test Execution

The Pact Broker stores contracts, participant versions, verification results, and deployment/release info; **running tests** still happens in consumer/provider CI or test environments. For `can-i-deploy` to make useful decisions, you must:

- Publish pacts under an **immutable consumer version**, usually a Git SHA or unique build ID.
- Publish verifications under an **immutable provider version**, never using a `latest` tag that can point to a different build.
- Select pacts of consumer versions needing protection, including versions currently deployed in the target environment.
- Record successful deployments; without environment records, the Broker does not know which participant versions are actually running.

CLI example illustrating pipeline intent:

```bash
pact-broker publish build/pacts \
  --consumer-app-version "$CONSUMER_SHA" \
  --branch "$BRANCH" \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"

pact-broker can-i-deploy \
  --pacticipant catalog-api \
  --version "$PROVIDER_SHA" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

Pact paths and environment variable names above are examples; the consumer build must generate pacts before publishing. Checking `can-i-deploy` does not replace provider verification or `record-deployment`; all must participate in the right sequence in the release process.

## 4. The Spring Cloud Contract Workflow: Contract DSL Generates Tests and Stubs

### 4.1. Standard Flow

```mermaid
flowchart TD
    A["Finalize Groovy/YAML contract DSL for catalog-api"] --> B["Place in provider repo or separate contract repo"]
    B --> C["SCC Verifier generates provider tests"]
    C --> D["Run generated tests on Spring Boot provider"]
    D --> E["Generate WireMock stub mappings / stubs JAR"]
    E --> F["Publish versioned stub artifact"]
    F --> G["Checkout uses Stub Runner to run consumer integration tests"]
    G --> H["CI checks results and coordinates release"]
```

In a common SCC deployment:

1. Both teams agree on a contract in DSL form. Contracts may be stored in the provider repository or a shared repository.
2. The provider build uses **Spring Cloud Contract Verifier** to generate tests from contracts.
3. Generated tests call the real provider endpoints through the configured test target; tests fail if the provider does not meet the contract.
4. The build generates **stub mappings**, typically using WireMock, and packages them into a stub artifact.
5. The provider publishes the versioned stub artifact to a Maven/Gradle artifact repository.
6. The consumer fetches the pinned stub artifact version and uses **Spring Cloud Contract Stub Runner** to run client/integration tests independently of the provider runtime.
7. CI/CD combines provider test results and consumer stub test results with release/versioning policies to make deployment decisions.

Depending on workflow, consumers may propose or author contracts in a separate repository first before handing them to the provider. Hence SCC **does not mean only providers are allowed to write contracts**. However, SCC's foundational verification path goes from a single DSL to generating tests on the provider and stubs for the consumer.

### 4.2. Describing the Same Interaction with the Groovy DSL

A contract can reside at `src/test/resources/contracts/checkout/get-product-price.groovy` in the provider repository:

```groovy
Contract.make {
    description "checkout requests a priced product"

    request {
        method GET()
        urlPath("/products/sku-42")
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "sku-42",
            price: [
                amount: 89.90,
                currency: "USD"
            ]
        )
        bodyMatchers {
            jsonPath('$.sku', byType())
            jsonPath('$.price.amount', byType())
        }
    }
}
```

The DSL specifies the HTTP method, path, status, body, and matchers. When SCC generates provider tests, those tests check responses against the contract and described matcher rules. When SCC generates stubs, consumers can call a mock endpoint matching the agreed request/response.

Note: this contract DSL is an **independent input** separate from consumer source code. If the client mistakenly calls `/products/sku-43` while the stub only describes `sku-42`, consumer integration tests using Stub Runner should catch it. If consumer tests do not actually invoke the stub or if mock mappings are too broad, green tests are insufficient to prove the integration path works.

### 4.3. Generating and Distributing Stubs

With suitable SCC configuration, the provider build produces a stub artifact usually having classifier `stubs`, for example:

```text
groupId:     com.example
artifactId:  catalog-api
version:     1.4.0
classifier:  stubs
type:        jar

Illustrative artifact:
com.example:catalog-api:1.4.0:stubs
```

The consumer can use Stub Runner and configure a matching stub ID, such as `com.example:catalog-api:1.4.0:stubs:8085`, where placement and reading of components depend on Stub Runner syntax and project configuration. The stub artifact can live in a local Maven repository or a remote repository accessible to CI.

The crucial point is that **consumers use the exact stub for the contract version under test**, rather than automatically downloading an untraceable latest build. Contract file names/paths do not replace artifact versions. If the provider edits a contract but forgets to publish a new artifact, the consumer may continue testing against old stubs and fail to notice the change.

Stub Runner tests the interaction between the consumer client and published stubs; **it does not prove the real provider is correct** unless provider generated tests have already passed against that exact set of contracts.

## 5. Detailed Stage-by-Stage Execution Comparison

| Stage | Pact | Spring Cloud Contract | Questions Teams Must Answer |
|---|---|---|---|
| 1. State requirements | Consumer writes interactions and client tests | Teams create contract DSL; consumer/provider can co-review | Who defines what constitutes "the API slice the consumer uses"? |
| 2. Catch consumer-side errors | Test client against Pact mock server | Test client against stubs from artifact | Does the client send real requests and handle responses as expected? |
| 3. Publish expectations | Publish pacts by participant/version to Broker | Commit/publish DSL and version stub artifacts | Which contract belongs to which build? |
| 4. Verify provider | Pact verifier executes interactions against real provider | Generated verifier tests from DSL run against real provider | Are fixtures isolated and does the target match the right provider build? |
| 5. Store evidence | Publish verification results back to Broker | Store CI test results alongside artifacts/versions | Can we trace what has been verified? |
| 6. Assess breaking changes | Compatibility matrix; `can-i-deploy` when sufficient data exists | Provider tests + consumer stub tests + release policy | How are still-running older consumers protected? |
| 7. Release | Record deployment/release in Broker | Publish/deploy artifacts and track versions in CI/CD | How do we know which versions each environment is running? |

### 5.1. Where Do Contracts Originate?

**Pact:** If checkout adds a new call, the checkout team usually writes a consumer test first. The Pact is published so the catalog team knows which API needs support. Provider verification shows whether the API satisfies the new requirement. This model reduces the risk of providers designing overly broad schemas and inadvertently forcing every consumer to accept all fields.

**SCC:** Teams can co-review a DSL definition before the provider implements it. Afterwards, both provider tests and stubs are generated from that source. This suits teams wanting a contract repository as executable documentation managed alongside the provider. Consumers still need integration tests using stubs to catch wrong client calls.

Both can support a "contract-first" approach. What matters is **the order of changes and review responsibilities**, not just which tool created the file.

### 5.2. How Contracts React When the API Adds a Field

Suppose catalog adds `imageUrl` to the response:

```json
{
  "sku": "sku-42",
  "price": {
    "amount": 89.90,
    "currency": "USD"
  },
  "imageUrl": "https://cdn.example.invalid/products/sku-42.png"
}
```

With Pact, if checkout's contract only requires `sku` and `price`, provider verification usually keeps passing because Pact response matching permits additional keys. Still, checkout's serializer must tolerate unknown fields; verify separately if needed.

With SCC, whether adding a field fails generated provider tests depends on how DSL matchers and generated assertions are written. Do not assume SCC always accepts additional keys like Pact. If a team wants extensible responses, design matchers/tests toward that goal and avoid inadvertently locking down the entire JSON.

### 5.3. How Contracts React When the API Removes or Changes Field Types

The provider changes `price.amount` from number to string or removes `price.currency`. This is a potentially breaking change for checkout.

- **Pact:** The Pact holds relevant type/value expectations; the provider verifier can fail for checkout versions still using that field. The Broker stores results per version pair.
- **SCC:** Generated provider tests based on the DSL still describing the old type/path will fail. However, if the provider and contract are changed together to "match new code," consumers using older stubs/contracts must be checked independently to avoid missing breaking changes.

In both approaches, if a contract fails to describe behavior the consumer genuinely depends on, neither tool can reliably catch all changes on its own.

## 6. Versioning and Compatibility Evidence: Key Architectural Differences

### 6.1. Pact Broker by Participant/Version Pair

Suppose `catalog-api` has two consumers:

| Consumer Version | Provider Version | Verification |
|---|---|---|
| `checkout-service@c10` | `catalog-api@p20` | Pass |
| `inventory-dashboard@i12` | `catalog-api@p20` | Pass |
| `checkout-service@c10` | `catalog-api@p21` | Pass |
| `inventory-dashboard@i12` | `catalog-api@p21` | Fail |

Provider build `p21` does not satisfy both consumers yet. The Pact Broker lets you represent evidence per pair and combine target environment deployment state, rather than declaring "provider build passed" solely from one consumer's pact.

`can-i-deploy` asks whether a participant version is compatible with other relevant versions in the target environment. Accuracy depends on publishing complete pacts, verifications, and deployment records. When data is missing, never interpret "no errors seen" as safe.

### 6.2. SCC by Contract/Stub Artifact Version

SCC typically tracks a contract via Git commits and stub artifact coordinates. For example, checkout tests with `catalog-api:1.4.0:stubs`. If the provider prepares `1.5.0`, the team needs to know:

- Does `1.5.0` pass generated provider tests against the new contract?
- Which stub/contract version are current consumers using?
- Does any consumer still require the old contract that the provider is about to drop?
- Were stub artifacts properly published and version-pinned during tests?
- How does CI/CD verify compatibility between **all deployed consumers** and the new provider build?

SCC does not provide a Pact Broker-like matrix with `can-i-deploy` per participant/deployment by default. If that is needed, **design CI/CD policies and metadata management**, or add suitable tooling. Do not attribute such matrix capabilities to SCC simply because it generates stubs.

### 6.3. Universal Rules

Regardless of tooling, keep these distinct:

| Concept | Example | Do Not Confuse With |
|---|---|---|
| Consumer participant | `checkout-service` | Test class name or branch |
| Provider participant | `catalog-api` | URL or test port |
| Consumer version | `c10` | Mutable `latest` |
| Provider version | `p21` | Staging environment |
| Contract/stub version | Git SHA, Maven version | File creation timestamp |
| Deployment environment | `production` | A suffix appended to participant name |
| Verification result | Pass/Fail for contract on provider build | Passing consumer mock/stub tests |

A build can pass one contract test while still lacking evidence for other consumers. Versioning and selector strategies determine whether CI/CD "sees" live dependencies.

## 7. Data Isolation: Both Need the Real Provider During Verification

Whether using Pact or SCC, provider verification results are trustworthy only when data prepared before interactions is deterministic and reproducible.

### 7.1. With Pact: Provider State Handlers

Pact uses `given("product sku-42 is available with price")` on the consumer and a `@State("product sku-42 is available with price")` handler on the provider. The handler can create the product and price in a test database before the verifier calls the endpoint. If a state handler is missing or data is wrong, tests may fail due to fixtures rather than the API.

### 7.2. With SCC: Setup in Test Base Classes and Test Infrastructure

Generated SCC tests call the HTTP endpoints or test targets configured by the project. Teams must set up data in test base classes, fixture setups, or hooks compatible with the plugin and test framework. Since SCC does not rely on Pact's `@State`, never copy state names verbatim from Pact into SCC and assume generated tests will automatically seed data.

In both approaches:

- Use an isolated test database; never wipe production data or share real data.
- Create records with deterministic IDs, statuses, and timestamps; reset state before each required scenario.
- Avoid depending on test execution order or data created by another interaction.
- Use test doubles for external dependencies when the goal is verifying the interface of the provider under test.
- Keep provider client requests and responses close enough to production to catch serialization, status, and header differences.
- For message contracts, clearly identify message producer/consumer and how messages are generated from state.

**Stubs/mocks are models of the provider, not the real provider.** Provider verification is required to bind that model to the actual behavior of the provider build.

## 8. CI/CD: Two Sample Pipelines for the Same Change

### 8.1. Pact: Consumer Has a New Requirement

Suppose checkout starts needing `price.currency`:

```text
checkout-service PR
  -> write Pact test, assert client reads currency
  -> run consumer test and generate pact
  -> publish pact + consumer SHA + branch
  -> trigger provider verification

catalog-api CI
  -> select pacts for relevant branches and active consumer versions
  -> seed state and verify on provider build
  -> publish verification result + provider SHA
  -> report compatibility or mismatch

deploy pipeline
  -> can-i-deploy for participant SHA + target environment
  -> if valid per policy: deploy
  -> record deployment in Broker
```

During development, there may be a window where checkout publishes a new Pact that the provider does not yet satisfy. This state helps both teams coordinate before deploying; it does not necessarily require blocking every commit. Blocking gates belong on the organization's protected branches and release stages.

### 8.2. SCC: Provider and Consumer Agree on a New Contract

```text
contract change / provider PR
  -> review Groovy/YAML DSL
  -> generate verifier tests
  -> provider tests run against real catalog-api
  -> produce versioned stubs artifact
  -> publish artifact to repository

checkout-service CI
  -> fetch stubs JAR of selected version
  -> start Stub Runner
  -> run client integration tests
  -> fail if client request/response mismatches stub

release pipeline
  -> rely on provider tests, consumer tests,
     artifact versions, and compatibility policy
  -> conditional deploy
```

With SCC, **when stubs are published** must be clearly defined: only from builds that passed provider tests; if stubs are published even when the real provider violates the contract, consumers can test green against behavior the provider cannot perform.

In a multi-team microservices architecture, set release gates so the provider cannot remove fields still used by deployed consumers, even if the current contract in the provider repo has already been updated. That requires knowing which contract/stub versions remain active.

## 9. Choosing Pact or Spring Cloud Contract?

There is no single right choice for every system. Consider these contexts:

| Context | Reasoned Preference | Why |
|---|---|---|
| Multiple independently deployed consumers, polyglot | Pact with Pact Broker is often advantageous | Tracks expectations and verification per pair/version |
| Many Spring Boot providers/consumers, built with Maven/Gradle | SCC is often advantageous | DSL, generated verifier tests, and stub artifacts integrate with JVM |
| Need `can-i-deploy` gate based on real deployments | Pact Broker is a more direct choice | Built-in model for verification result matrix and environment records |
| Team wants contracts reviewed centrally alongside provider code | SCC is a clear option | Contract DSL and generated provider tests live in the same workflow |
| Consumer wants to express its used API slice right inside client tests | Pact is convenient | Interactions originate from consumer tests and mock server |
| Need consumer tests before provider is finished | Either can work | Pact mock uses interactions; SCC stubs use agreed contracts |
| Main risk is breaking already-deployed older consumers | Need version management and compatibility evidence, not just stub generation | Pact Broker supports this directly; SCC needs added verification policies |
| System spans HTTP, messaging, and multiple protocols | Check tool capabilities per version/protocol | Do not assume every mode works identically to HTTP |

A practical rule of thumb: if an organization has many consumers managing their own release cadences and needs to know **whether provider version X is compatible with consumer version Y**, Pact Broker has an advantage in its evidence model. If an organization is heavily Spring-centered and wants **a contract DSL generating provider tests and stub JARs** integrated into builds, SCC has an advantage in artifact generation workflows.

### 9.1. You Do Not Have to Pick One Tool for the Entire Organization

You can use Pact at certain cross-team boundaries and SCC at certain internal Spring boundaries. However, when using both, **never maintain two independent contract sources for the same interaction without a synchronization process**: two sets of expectations can drift, causing CI to report contradictory results.

If experimenting with a hybrid approach, pick a small system, designate a clear "source of truth" per boundary, define which tests serve as release gates, and document how discrepancies between two contracts are resolved.

## 10. Misconceptions That Undermine Contract Testing

**"Consumer mock tests passed, so the provider is safe."** False: Pact mocks and SCC stubs only reflect described contracts. The real provider still must be verified on a concrete build.

**"Generated provider tests passed, so all consumers are compatible."** True only within the scope of covered contracts. If the contract repo dropped requirements of a consumer still running in production, tests can pass while real integration fails.

**"Pact and SCC differ only in syntax."** False: they also differ in contract flow, artifacts, versioning, and pre-deployment evidence support.

**"Downloading the latest stub is always safe."** No: the latest version may include undeployed behavior or be incompatible with the current consumer. Pin versions and control publication.

**"Pact Broker runs tests itself."** No: the Broker stores pacts and results; tests run in CI or development teams' verifier environments.

**"SCC has `can-i-deploy` like Pact Broker out of the box."** Not by default; release controls must be engineered from CI, contract tests, artifacts, and appropriate metadata.

**"A consumer using an API must copy the whole schema into a pact."** No: consumer-driven contracts should describe the exact requests/responses the consumer depends on. Locking irrelevant data creates false positives when providers extend APIs.

**"Once you have contract tests, you don't need integration/E2E tests."** Contract tests only check interfaces between two components under described conditions. Cross-service data consistency, end-to-end business journeys, security, performance, and real-time interactions may still need other tests.

## 11. Practice Exercise: Simulating a Breaking Change Under Both Workflows

Suppose a new version of `catalog-api` returns:

```json
{
  "sku": "sku-42",
  "price": "89.90 USD"
}
```

Instead of an object with `price.amount` and `price.currency`, price becomes a string. `checkout-service` still uses the old object.

### With Pact

1. Consumer keeps a Pact with matchers for numeric `price.amount` and `price.currency` equal to `USD`.
2. Provider verification runs against the new `catalog-api` build, which returns a string for `price`.
3. The interaction fails because the structure no longer matches.
4. Verification result is published under the new provider version to the Broker.
5. Before deployment, `can-i-deploy` evaluates compatibility evidence against the active checkout version.
6. The provider must keep the old format during a transition period or coordinate upgrading consumers to the new contract before deploying the breaking change.

### With Spring Cloud Contract

1. If the old DSL still describes the `price` object, generated provider tests will catch that the new build no longer fulfills the contract.
2. If a developer updates the DSL to a string `price` at the same time as changing the provider, generated provider tests may pass yet fail to prove the old checkout is compatible.
3. The consumer must run integration tests with the new stub version; meanwhile, the pipeline must identify consumer versions still using old contracts/stubs to avoid deploying an incompatible provider.
4. A safe approach may be supporting both old and new formats via endpoint versioning or a staged compatible format while waiting for consumers to migrate.

The lesson is not about which tool "passes faster," but **which evidence will fail when a consumer still relies on old behavior**. A contract that is not retained, not verified, or not linked to active consumers will not protect integration, no matter how accurate the DSL is.

## 12. Checklist for Setting Up Workflows in a Java/Spring Project

### Before Implementation

- [ ] List consumer-provider pairs and identify which applications deploy independently.
- [ ] Choose contract source: consumer interaction tests (Pact), contract DSL (SCC), or a clearly assigned process.
- [ ] Use stable participant names without embedding branches, ports, or environments.
- [ ] Define requests, responses, errors, data states, and matchers per real consumer behavior.
- [ ] Prepare isolated provider databases/fixtures; tests run independently and reproducibly.
- [ ] Do not treat mock/stub tests as a substitute for provider verification.

### With Pact

- [ ] Consumer tests run with real clients and the mock server.
- [ ] Publish Pacts with immutable consumer versions and accurate branches.
- [ ] Provider CI selects the right pacts, including consumer versions deployed in protected environments.
- [ ] Provider verification runs against real builds and publishes results with immutable provider versions.
- [ ] `can-i-deploy` is invoked with participant/version/target environment once Broker data is complete.
- [ ] Pipelines record deployments/releases so the matrix does not go stale.

### With Spring Cloud Contract

- [ ] Contract DSLs are clearly reviewed and versioned.
- [ ] Verifier plugin generates tests and generated tests pass against the provider.
- [ ] Stub mappings/artifacts are generated from the exact verified contracts.
- [ ] Stub artifacts are published with clear versions to a trusted repository.
- [ ] Consumers integrate with Stub Runner and pin suitable stub versions.
- [ ] CI/CD processes know which consumers still depend on older contracts before deleting behavior.
- [ ] Multiple scenarios sharing a path are distinguished with sensible matchers and fixtures to avoid false-green stubs.

## Conclusion

**Pact** and **Spring Cloud Contract** solve the same core problem: turning communication expectations into automated evidence between consumers and providers. With Pact, expectations typically start from consumer tests, providers verify Pacts, and the Pact Broker organizes results per participant/version pair to support deployment decisions. With Spring Cloud Contract, DSL definitions are compiled into provider tests and stub artifacts, fitting build/test workflows in the Spring ecosystem.

The right choice must rest on **where contracts originate, how artifacts are distributed, verification responsibilities, consumer independence, and deployment version management needs**. Regardless of the tool chosen, reliable foundations remain isolated fixtures, contracts describing what consumers genuinely need, verifying providers against real applications, and CI/CD deploying only when appropriate compatibility evidence exists.
