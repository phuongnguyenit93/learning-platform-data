# Consumer-Driven Workflow with Contracts Hosted on the Producer Side

In many Spring Cloud Contract (SCC) projects, contract files are stored in the **producer/provider** repository. That easily leads readers to think the workflow is producer-designed APIs forcing consumers to comply. Yet file storage location and requirement origin are two different things: **consumer-driven contracts can still be managed and published from the producer's repository**, provided the contract content originates from the consumer's actual communication needs and is confirmed by the consumer.

For example, `checkout-service` needs to call `pricing-service` to create a quote. The consumer needs to send an SKU and quantity, and receive a quote ID, total amount, and currency. These requirements must be agreed upon first. Then, the contract can be placed in the `pricing-service` repository, where Spring Cloud Contract uses that same source to generate provider tests and stub artifacts. The consumer uses stubs to test its real HTTP client; the producer runs generated tests to prove the real application meets the contract.

This lesson belongs to the **Spring Cloud Contract** chapter of module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`. The goal is to execute a consumer-driven workflow when contract sources reside with the producer: from consumer needs, interaction agreement, storing contracts in the producer repository, generating tests/stubs, consumer verification, provider verification, publishing artifacts, and managing changes in CI/CD.

**Core point:** the producer owns and maintains the contract artifact in its repository; the consumer shapes and confirms the communication needs. The producer must not unilaterally change consumer expectations merely because contract files reside in the producer repo.

## 1. Consumer-driven is about requirement origin, not file location

A consumer-driven contract (CDC) describes **the portion of communication a consumer actually needs** from a provider. It does not necessarily describe the entire API or every capability the provider offers.

Suppose `checkout-service` only needs to:

- Send `POST /v1/quotes` with `sku` and `quantity`.
- Receive HTTP `201 Created`.
- Read `quoteId`, `amount`, and `currency`.
- Use `currency` to display the total amount.
- Handle errors when the SKU does not exist.

The consumer does not need to know whether the provider uses PostgreSQL or Redis, how many internal services exist, or what administrative endpoints the provider has. Contracts should only describe the boundary the consumer depends on.

### 1.1. Distinguishing three models

| Model | Who proposes initial content? | Where does the canonical contract live? | Goal |
|---|---|---|---|
| **Consumer-driven, stored at producer** | Consumer provides interactions and needs; both sides review | Producer repository | Protect consumer needs while the provider manages the official source |
| **Producer-driven/API-first** | Provider designs the API and publishes it | Producer repository or API registry | Provider defines the interface; consumers integrate against the published API |
| **Co-owned contracts** | Consumer and provider design together | Dedicated repo or an agreed-upon repo | Jointly govern one contract source and release process |

File location **does not by itself determine the model**. If a producer writes contracts unilaterally and forces consumers to accept them, it is not consumer-driven merely because consumers later use stubs. Conversely, a consumer can open a pull request to the producer repo to propose an interaction; the contract still lives in the producer repository while the workflow remains consumer-driven.

### 1.2. Producer-owned storage and consumer-driven governance

Responsibilities can be viewed in two parts:

- **Consumer owns the need:** the consumer defines which requests/responses are needed for business logic, which fields are actually used, and which errors must be handled.
- **Producer owns the canonical contract artifact:** the provider stores files, reviews implementation feasibility, generates tests/stubs, and publishes official artifacts.
- **Both own the agreement:** both sides approve changes, compatibility windows, and rollout plans.

Do not leave consumers merely reading contract files updated unilaterally by the producer without notification/review mechanisms. Nor should the producer have to guess which fields consumers need when consumers have not clearly stated dependencies.

## 2. Example architecture: checkout consuming pricing

Development flow:

```mermaid
flowchart TD
    C[Checkout team: states consumer needs] --> R[Review interaction with Pricing team]
    R --> F[Contract source in pricing repository]
    F --> G[Spring Cloud Contract plugin]
    G --> T[Generated provider tests]
    G --> S[Generated stubs]
    T --> P[Real Pricing provider application]
    S --> A[Consumer test using Stub Runner]
    A --> V[Checkout HTTP client and response handling]
    T --> Q[Provider build passes]
    A --> Q2[Consumer build passes]
    Q --> D[Publish stubs / deploy provider]
    Q2 --> D
```

There are two complementary verification paths:

1. **Provider side:** SCC generates tests from contract sources; generated tests call the real provider application. If the provider returns the wrong status, headers, or body, tests fail.
2. **Consumer side:** SCC generates stub mappings; Stub Runner starts a stub server so consumer tests call the production HTTP client. If the consumer sends a request differing from the contract or fails to parse the response, tests fail.

Both sides use the **same contract source**, helping reduce drift between provider tests and consumer stubs. However, a consumer test with stubs does not prove the deployed provider actually works; generated provider tests also do not prove production brokers/networks are configured properly.

## 3. Consumers start with an observable business need

Suppose checkout needs to create a quote. Instead of a vague request like “pricing has a quote API”, the consumer should describe a concrete interaction:

```text
Consumer: checkout-service
Provider: pricing-service
Use case: checkout creates a quote

Request:
  POST /v1/quotes
  Content-Type: application/json
  Accept: application/json

  {
    "sku": "SKU-42",
    "quantity": 2
  }

Successful response:
  HTTP 201
  Content-Type: application/json

  {
    "quoteId": "Q-100",
    "amount": 250000,
    "currency": "VND"
  }

Consumer uses:
  quoteId  -> reference for later checkout steps
  amount   -> display total
  currency -> format amount and show currency
```

This is the **input to the agreement**, not necessarily the final contract file. The consumer needs to clarify:

- Is `quantity` always a positive integer?
- Is `quoteId` dynamic or fixed-format?
- Is `amount` denominated in main units or minor units?
- Can `currency` vary across multiple codes or does checkout only support VND?
- Does the consumer need every field in the response?
- When an SKU does not exist, what status and error code does the consumer need?
- Are tenant/authentication headers required?

If the consumer does not clarify semantics, the provider may produce a structurally valid response that is unusable in business logic. For example, `amount=250000` without knowing whether it is VND or cents is an underspecified contract.

### 3.1. Request only what the consumer actually uses

A provider response might contain dozens of fields:

```json
{
  "quoteId": "Q-100",
  "amount": 250000,
  "currency": "VND",
  "taxAmount": 20000,
  "internalPricingRule": "RULE-2026-12",
  "calculatedBy": "pricing-engine-3",
  "traceId": "req-1001"
}
```

If checkout only uses `quoteId`, `amount`, and `currency`, the consumer contract does not need to lock down every internal field. This lets the provider add information without forcing every consumer to upgrade simultaneously.

However, unlisted fields are not automatically forbidden. If a sensitive field must never be returned, explicit security/provider tests must verify its absence. CDC contracts do not replace data-policy testing.

## 4. Proposing contracts when the canonical file lives in the producer repository

A practical workflow might proceed as follows:

1. The consumer opens an issue/design note describing the use case and needed HTTP interactions.
2. Both teams confirm method, path, query, headers, body, response, and error cases.
3. The consumer opens a pull request into the contracts directory of the producer repo, or the producer creates the file from the agreed content.
4. The producer reviews fulfillment feasibility, validation, auth, and semantics; the consumer reviews to confirm the contract reflects actual needs.
5. The PR is merged into the producer repository after both sides approve.
6. The SCC plugin generates provider tests and stub artifacts from the merged file.
7. The producer runs generated tests against the real application; the consumer runs tests against published stubs.
8. Both sides coordinate versions and rollouts when contracts change.

**Who opens the PR can be flexible.** What matters is that the consumer has the right to review and confirm, while the producer must not unilaterally alter agreed contracts without notification.

### 4.1. Ownership within the repository

An illustrative structure inside the producer project:

```text
pricing-service/
  src/
    main/
      java/
        com/example/pricing/
          QuoteController.java
          QuoteService.java
    test/
      java/
        com/example/pricing/
          BaseContractTest.java
      resources/
        contracts/
          checkout/
            create-quote.groovy
            missing-sku.groovy
  pom.xml
```

The `src/test/resources/contracts` directory is the common location where the Spring Cloud Contract Maven plugin looks for contract sources. Subdirectories can be organized by consumer or domain. Exact layout depends on plugin configuration and project conventions; avoid having two files describe the same interaction with conflicting content.

Contracts should live close to the provider build because generated tests need to call the provider application within that build. Consumers can still contribute contracts via pull requests and consume published stub artifacts.

## 5. Spring Cloud Contract DSL: describing requests and responses

Example Groovy contract in `pricing-service`:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Checkout creates a quote"

    request {
        method POST()
        urlPath("/v1/quotes")

        headers {
            contentType(applicationJson())
            accept(applicationJson())
        }

        body(
            sku: "SKU-42",
            quantity: 2
        )
    }

    response {
        status CREATED()

        headers {
            contentType(applicationJson())
        }

        body(
            quoteId: "Q-100",
            amount: 250000,
            currency: "VND"
        )
    }
}
```

The example uses Spring Cloud Contract's Groovy DSL. Specific imports, dependencies, and syntax must match the SCC version managed by the project. The contract above focuses on a single successful interaction; it does not yet describe errors, authentication, or dynamic matching.

### 5.1. What is the contract saying?

- The consumer sends `POST` to `/v1/quotes`.
- The request declares JSON content type and accept headers.
- The body contains `sku` and `quantity`.
- The provider returns `201 Created`.
- The response is JSON containing `quoteId`, `amount`, and `currency`.

SCC uses the contract source to generate **provider-side tests** and **stub mappings** via the plugin. Generated tests execute the described request against the provider test application and assert the response. The stub artifact lets the consumer call an HTTP endpoint simulating the corresponding response.

### 5.2. Contracts do not describe implementation

Do not put details into the contract such as:

- Which bean the controller invokes.
- Which SQL table the provider queries.
- Which stored procedure calculates the price.
- How long the cache TTL is.
- Whether the service uses Kafka or RabbitMQ for internal tasks.

These details belong to the implementation and internal tests. The consumer only needs to see the agreed-upon wire behavior.

## 6. Contract source lives at the producer, yet content must still reflect the consumer

This is where teams easily slip into producer-driven habits.

Suppose the provider wants to return:

```json
{
  "quoteId": "Q-100",
  "amount": 250000,
  "currency": "VND",
  "internalPricingRule": "RULE-2026-12",
  "debugMessage": "matched campaign"
}
```

The provider might put the entire response into the contract simply because that is its current DTO. Yet if the consumer does not use `internalPricingRule` and `debugMessage`, forcing the consumer to depend on them is unnecessary.

Conversely, if checkout needs `expiresAt` to prevent displaying expired quotes and the contract omits this field, the consumer's real need goes unprotected.

**Consumer-driven means contracts are selected by consumer dependencies, not by every field of the provider model.**

### 6.1. The producer still retains the right to reject unreasonable requests

A consumer cannot demand arbitrary fields from the provider without considering:

- Does the data exist?
- Does it expose sensitive data?
- Does it impact performance or consistency?
- Can stable semantics be guaranteed?
- Is a new API version needed?

CDC is a process of **agreement**, not consumers unilaterally dictating implementation. The provider must explain risks, propose alternatives, and align on the contract.

## 7. Matchers and dynamic values in SCC

Some fields have values that change per request:

- `quoteId` generated by the provider.
- `createdAt` taken from the clock.
- `amount` computed from pricing tables.
- `correlationId` created per request.

If the contract forces the provider to always return `Q-100`, tests may fail even when the provider legitimately creates `Q-101`. Spring Cloud Contract DSL supports consumer/producer value mechanisms and matching rules to express dynamic data; exact syntax varies by SCC version.

Illustrative intent:

```text
quoteId:
  consumer expectation: value matches Q-<digits>
  producer test value:  Q-100

createdAt:
  consumer expectation: valid timestamp format
  producer test value:  fixed timestamp for deterministic test
```

In Groovy DSL, `$()` expressions combining `consumer(...)` and `producer(...)` can express both sides of a dynamic value. Before using them, consult documentation for the exact version to verify which value is used in stubs and in generated provider tests. Do not copy matchers from another version without checking the generated artifacts.

### 7.1. Do not loosen matchers too broadly

If the consumer only supports VND, do not use a matcher accepting any string for `currency` just to make tests pass easily. If `quoteId` only needs a valid format, a regex is better than an exact value. If `amount` must be a non-negative number, a numeric type matcher may not protect that invariant; add corresponding provider/business tests.

Contracts must be **flexible enough for dynamic data, yet strict enough for business dependencies**.

## 8. Generating provider tests from contracts

The Spring Cloud Contract plugin reads contract sources and generates test classes. Generated tests usually extend a **base class** configured by the provider project. The base class prepares the test target, Spring application, and necessary environment.

Example base class with a real HTTP server:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@ActiveProfiles("contract-test")
public abstract class BaseContractTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void configureHttpClient() {
        RestAssured.baseURI = "http://localhost";
        RestAssured.port = port;
    }
}
```

The example uses Spring Boot random port and RestAssured; imports and test lifecycle depend on the JUnit/SCC version. Some projects use MockMvc or configure a different base class. Ensure generated tests actually pass through the HTTP components that need verification.

The Maven plugin can configure the base class by package/class:

```xml
<plugin>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-contract-maven-plugin</artifactId>
    <version>SCC_VERSION</version>
    <extensions>true</extensions>
    <configuration>
        <baseClassForTests>
            com.example.pricing.BaseContractTest
        </baseClassForTests>
    </configuration>
</plugin>
```

`SCC_VERSION` is a placeholder to replace with the version managed in dependency management or properties. Plugin configuration and version must align with the application's Spring Cloud release train.

### 8.1. What do generated tests prove?

When a generated test runs:

1. It builds an HTTP request according to the contract.
2. The request goes through the test target to the provider application.
3. Controllers, validation, services, and serialization execute as configured.
4. The test asserts status, headers, and response body.
5. If the response differs from the contract, the provider build fails.

A generated test is not a test executed by the consumer client; it is a provider-side test proving the provider satisfies the agreed-upon interaction.

### 8.2. Provider state and fixtures

Contracts may describe the state required before a request, yet provider tests need a way to prepare data. In SCC, setup is typically provided through base classes, fixture services, test profiles, or framework-appropriate hooks. Do not assume SCC has a Pact-like `@State` provider state handler.

Example fixture:

```java
@Component
class PricingContractFixtures {

    private final ProductRepository products;

    PricingContractFixtures(ProductRepository products) {
        this.products = products;
    }

    @Transactional
    public void prepareQuotableSku(String sku) {
        products.deleteBySku(sku);
        products.save(new Product(
            sku,
            new BigDecimal("125000"),
            "VND",
            true
        ));
    }
}
```

This is an illustrative fixture; entities, repositories, transactions, and schemas must match the real application. Generated tests must invoke setup for the right contract scenario. If provider state is not prepared, a `404` response can fail tests even when contract logic is correct.

## 9. Generating stub artifacts from the same contract source

A major benefit of SCC is that from the same contract source, the plugin can generate **stub mappings** for consumers to use in testing. Stubs are typically packaged into an artifact with classifier `stubs` and published to a Maven repository according to the SCC workflow.

Illustration:

```text
pricing-service/
  contract source
      |
      +--> generated provider tests
      |
      +--> generated stub mappings
                |
                v
        pricing-service-<version>-stubs.jar
                |
                v
        Maven repository / local repository
                |
                v
        checkout-service Stub Runner
```

Thus the consumer does not need to write its own WireMock mappings that might drift from the contract. When the provider updates a contract, the stub artifact is regenerated from the official source with a clear version.

### 9.1. Stubs are not the real provider

Stubs only return the described responses. They do not run pricing service logic, query databases, calculate prices, or prove the production endpoint is deployed.

If consumer tests pass against stubs while provider generated tests fail, **the two sides have not reached agreement in the current build**. The consumer worked against the contract artifact; the provider has not yet proven its implementation satisfies it.

## 10. Consumer tests with Stub Runner

The consumer can download the provider's stub artifact and start a stub server in tests. A common annotation pattern in Spring Cloud Contract:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:pricing-service:+:stubs:8090",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class CheckoutPricingContractTest {

    @Test
    void checkoutCanCallPricing() {
        // Call Checkout service or production HTTP client
        // targeting the stub server started by Stub Runner.
    }
}
```

The syntax `groupId:artifactId:version:classifier:port` is a common illustrative form; verify the exact syntax against your SCC Stub Runner version and local/remote repository configuration. Use a pinned version in CI/releases instead of `+` when reproducibility is needed.

### 10.1. Consumer tests should call the production adapter

Example adapter:

```java
final class PricingClient {
    private final RestClient restClient;

    PricingClient(RestClient restClient) {
        this.restClient = restClient;
    }

    QuoteResponse createQuote(QuoteRequest request) {
        return restClient.post()
            .uri("/v1/quotes")
            .contentType(MediaType.APPLICATION_JSON)
            .body(request)
            .retrieve()
            .body(QuoteResponse.class);
    }
}
```

Tests should inject the base URL/port provided by Stub Runner into the real client. Doing so lets tests detect:

- Wrong HTTP method or path.
- Missing headers/content type.
- Wrong body serialization.
- Consumer inability to parse the response.
- Incorrect consumer mapping from response to domain model.

If tests send requests using a different client than production, they can miss interceptor or Jackson configuration bugs.

### 10.2. Stub versions must be pinned

Using `+` or `latest` may download a different stub on subsequent runs. Consumer tests then depend on a mutable artifact and become flaky. In CI, pin the stub version or use an immutable version-selection rule, recording which artifact was tested.

To test a new contract in a pull request, you can use the stub artifact from the corresponding producer build after publishing to a test repository. Do not accidentally use an old production stub and conclude the consumer is compatible with the new contract.

## 11. Step-by-step coordination workflow

A consumer-driven workflow with contract sources in the producer repository can be carried out as follows.

### Step 1: Consumer describes needs

The checkout team documents requests/responses, required fields, statuses, and error cases. They provide a test or example adapter call proving the interaction arises from real needs.

### Step 2: Both sides align on semantics

The pricing team confirms the endpoint can fulfill the request, along with fields/units/error codes and security requirements. The consumer confirms the response suffices for the use case. If not yet agreed, do not merge the contract.

### Step 3: Create or update the contract in the producer repository

The Groovy/YAML file is placed in the SCC contracts directory in the pricing repository. Pull requests require a consumer reviewer or approval per agreed governance.

### Step 4: Generate provider tests and stubs

The SCC plugin creates generated test classes and stub mappings. Do not hand-edit generated files; edit the contract source and regenerate.

### Step 5: Provider runs generated tests

The pricing build boots the application with test fixtures and runs generated tests. If the implementation does not yet satisfy the contract, fix the provider or renegotiate requirements.

### Step 6: Publish the stub artifact

After the provider build/tests succeed, publish the stub artifact tagged with an explicit version. The artifact must be traceable back to the commit and contract source.

### Step 7: Consumer runs tests with the stub

Checkout fetches the stub artifact, starts Stub Runner, and invokes its real client. The consumer confirms it sends the right request and handles the response properly.

### Step 8: Coordinate releases

Both sides agree on versions, environments, rollout order, and when to retire old behavior. Do not deploy a consumer requiring a new contract before the production provider supports it.

```mermaid
sequenceDiagram
    participant C as Consumer team
    participant P as Producer team
    participant R as Producer repository
    participant CI as SCC build
    participant M as Maven repository
    C->>P: Propose interaction and needs
    P->>C: Review semantics and fulfillment feasibility
    C->>R: PR with agreed contract
    P->>R: Review and merge contract source
    R->>CI: Build producer
    CI->>CI: Generate provider tests and stubs
    CI->>CI: Run generated provider tests
    CI->>M: Publish stub artifact
    M->>C: Consumer downloads exact stub version
    C->>C: Test real client with Stub Runner
    C->>P: Confirm consumer build
    P->>C: Align on rollout/versions
```

## 12. Contract change: new consumer requests must go through review

Suppose checkout needs to add `expiresAt` because the UI must prevent using expired quotes.

New response:

```json
{
  "quoteId": "Q-100",
  "amount": 250000,
  "currency": "VND",
  "expiresAt": "2026-12-12T03:15:00Z"
}
```

This is a **new communication requirement**. The consumer must explain why this field is needed, what format/timezone it uses, and how expiration is handled. The producer confirms the data can be supplied and semantics are stable.

The contract source is updated in the producer repo. Provider generated tests will fail if the application does not yet return `expiresAt`. The new stub artifact contains responses with this field. Consumer tests use the new stub and verify the client/domain model reads it.

### 12.1. Adding fields generally differs from removing fields

Adding response fields can be compatible with old consumers if consumers tolerate extra fields and the provider keeps old fields. However, do not assume every consumer can deserialize unknown fields.

Removing `currency` or changing `amount` from a JSON number to a string can break old consumers. In such cases:

- Keep old fields while adding new fields during a transition period.
- Use a new endpoint version if major changes are needed.
- Coordinate deploying the provider first and consumers later, or follow a backward-compatible strategy.
- Remove old fields only when it is known no consumer versions still require them.

### 12.2. Do not let the producer unilaterally "update contracts to match a new DTO"

Internal DTOs may be refactored or gain fields for provider purposes. Not every new field belongs in consumer contracts. Contract sources should represent **agreed public interactions**, not copy the entire internal object model.

## 13. Error handling and multiple consumers

One provider may serve multiple consumers:

- Checkout needs to create quotes.
- Invoicing needs to read tax rates.
- Analytics receives events or queries reports.
- Admin portal uses administrative endpoints.

Do not merge all needs into one giant contract forcing every consumer to depend on all fields. With SCC, contracts can be organized by consumer/use case inside the producer repo:

```text
contracts/
  checkout/
    create-quote.groovy
    missing-sku.groovy
  invoicing/
    read-tax-rate.groovy
  admin-portal/
    update-price.groovy
```

This structure aids ownership review and consumer traceability. Directory names are conventions; plugin configuration and generated artifact naming must be configured to avoid missing contracts or collisions.

### 13.1. Error cases must originate from consumer behavior

If checkout needs to show a message when an SKU does not exist, the contract can describe `404` and the error code. If checkout never calls the endpoint with a malformed SKU because it validates locally, it is not necessary to put every invalid input into consumer-driven contracts. Comprehensive validation rules still require provider unit/integration tests.

### 13.2. Do not let one consumer weaken another consumer's contract

Suppose checkout only needs `amount`, while invoicing needs an exact `taxAmount`. Checkout's contract should not require the tax field just because the provider has it; invoicing's contract must protect its own dependency. The provider implementation must satisfy the entire set of supported contracts.

## 14. Contract versions, stub artifacts, and application versions

SCC artifact versions typically flow through Maven coordinates:

```text
groupId:    com.example
artifactId: pricing-service
version:    2.4.0
classifier: stubs
```

This is the **stub artifact version**, which should tie to the producer build/contract source that generated it. Do not confuse:

| Concept | Example | Role |
|---|---|---|
| Contract source revision | Git commit containing Groovy contracts | Change history of requirements |
| Producer application version | `pricing-service 2.4.0` or build identity | Binary/provider release |
| Stub artifact version | `pricing-service:2.4.0:stubs` | Artifact downloaded by consumers |
| Consumer application version | `checkout-service c201` | Tested consumer build |
| Build ID | `CI-1002` | Pipeline execution traceability |

In a simple process, the stub artifact version can follow the producer version. Still, teams must clearly specify which **contract source/build** it reflects and ensure two different stub contents are never published under the same immutable release version.

### 14.1. Do not use floating SNAPSHOTs in release testing

If `pricing-service:2.5.0-SNAPSHOT:stubs` is republished multiple times, consumer builds can download different contents across runs. For CI/releases, pin appropriate versions or digests; keep metadata so you know exactly which stub was used.

### 14.2. Contract sources may change before provider release

A pull request may contain a new contract while the provider implementation does not yet support it. Failing generated tests are a useful signal: both sides know what is missing before merging/releasing. If teams allow merging contracts before implementation, there must be a clear policy so preview stub artifacts are not mistaken for production-supported release artifacts.

## 15. CI/CD for the producer repository

A producer pipeline can:

1. Check out producer source and contract source.
2. Resolve the right SCC plugin/dependency versions.
3. Generate tests and stubs from contract sources.
4. Compile and run generated provider tests.
5. Run other unit/integration tests.
6. Package the stub artifact.
7. Publish the stub artifact after gates pass.
8. Publish/deploy the provider application under its corresponding version.

Pseudocode:

```text
checkout pricing-service commit
resolve pinned Spring Cloud Contract plugin
generate provider tests + stubs
compile application and generated tests
run generated provider tests
run provider unit/integration tests
if all required gates pass:
    publish stubs artifact with immutable version
    publish/deploy provider artifact
else:
    stop and retain verification logs
```

Do not publish official release stubs before provider generated tests pass, unless it is a **preview artifact** with an explicit version/channel where consumers know provider releases do not support it yet.

### 15.1. Consumer pipeline

```text
checkout checkout-service commit
resolve pinned pricing-service stubs version
start Stub Runner
run consumer tests with production HTTP adapter
run unit/application tests
if all gates pass:
    package consumer artifact
    record which stub version was used
```

Recording the stub version aids debugging: which `pricing-service:2.4.0` stub was consumer build c201 tested against? When production issues arise, teams can cross-reference the provider build and contract source.

### 15.2. Promotion and deployment

Stub artifacts and the provider application can be released from the same producer build, yet deployment still requires compatibility with running consumer versions. SCC generated provider tests prove the provider satisfies contract sources in the build; they do not by themselves manage a full deployment matrix like Pact Broker.

If automated decisions across multiple application versions and environments are needed, the organization must have a version/deployment registry or equivalent tooling. Do not claim that merely publishing a stub JAR proves all deployed consumers are compatible.

## 16. What tests are still needed beyond generated provider tests and Stub Runner?

The two SCC test layers cover the contract boundary, yet do not replace all test types.

| Test layer | Goal | Why still needed |
|---|---|---|
| Provider generated tests | Provider satisfies contract source | Does not check all business logic or infrastructure |
| Consumer Stub Runner tests | Consumer uses request/response contract properly | Does not call the real provider |
| Provider unit tests | Business rules and edge cases | Contracts only contain interactions consumers need |
| Repository/integration tests | SQL, transactions, persistence | Stub/MockMvc may not hit a real DB |
| Security tests | Authentication, authorization, tenant isolation | Relevant contracts alone do not cover every policy |
| Broker/network tests | TLS, DNS, gateway, service discovery | Stub Runner does not simulate production networks |
| End-to-end smoke | Selected cross-system flows | Verifies environment wiring and configuration |
| Migration tests | Schema/data rollout | HTTP contracts do not prove migrations are safe |

Do not inflate the number of contract interactions merely to replace unit tests. CDC focuses on the **consumer/provider boundary**, not every internal logic branch.

## 17. Comparing SCC producer-side contracts with Pact Broker

Both SCC and Pact support contract testing, yet their workflows and artifact models differ.

| Aspect | Spring Cloud Contract | Pact + Pact Broker |
|---|---|---|
| Contract source | Typically in producer repo in SCC workflows | Typically generated and published by consumer tests |
| How consumer-driven is expressed | Consumer participates in defining/reviewing interactions even when canonical source lives with producer | Consumer tests directly create pacts from needs |
| Provider verification | Generated tests from SCC contracts | Pact provider verifier fetches pacts and verifies |
| Consumer tests | Use generated stubs/Stub Runner | Use Pact mock server |
| Shared artifact | Stub JAR/repository | Pact file/Broker |
| Compatibility matrix | Requires system-organized version/deployment workflow | Pact Broker supports associations and compatibility checks |
| Spring integration level | Very natural within Spring ecosystem | Has Pact JVM modules/extensions |
| Source of truth | Contract source in producer repository | Pact content in Broker, published from consumer |

### 17.1. SCC producer-side contracts are not consumer-driven by default

If a producer designs contracts solely from internal DTOs and publishes stubs for consumers to download and use, that workflow resembles **producer-driven/API-first**. It can be useful, yet lacks a full consumer-driven feedback loop.

To keep an SCC workflow truly consumer-driven:

- Consumers have the right to state needed interactions.
- Contract PRs are reviewed by both consumer and provider.
- Only fields/behaviors consumers depend on go into contracts.
- Consumers run tests against stubs from agreed contracts.
- Breaking changes require coordination and rollout plans.

This is a difference in governance, not a difference in Groovy syntax.

## 18. Common workflow mistakes

**Producer writes contracts from DTOs without asking consumers.** Contracts include internal fields and miss fields consumers actually need. Fix with consumer examples and two-sided reviews.

**Consumers write their own WireMock mappings.** Consumer stubs can diverge from producer contracts. Use Stub Runner with artifacts generated from the canonical source.

**Generated tests do not run the real application.** Base classes mocking controllers/services or misconfigured targets yield false-green tests. Ensure requests reach the provider layers that need protection.

**Consumer tests do not use the production HTTP client.** Tests using bespoke clients can miss auth/interceptors/serialization. Inject real client configuration and base URLs from Stub Runner.

**Publishing stubs before provider tests pass.** Consumers download stubs not yet supported by the provider. Distinguish previews from releases and gate publication.

**Using SNAPSHOT or latest in release pipelines.** Consumers cannot tell which stub was downloaded. Pin versions and store provenance.

**Editing generated tests instead of contract sources.** The next generation overwrites edits. Edit only canonical contracts/base tests/fixtures; never modify auto-generated outputs.

**One contract covering every consumer.** A change for one consumer accidentally makes others depend on extra fields. Split interactions by use case and review impact.

**Treating Stub Runner pass as production provider pass.** Stubs only return mock responses. Run generated provider tests and required integration tests.

**No version rollout plan.** New consumers use new stubs while production runs an old provider. Define deployment order and maintain backward compatibility.

## 19. Practical exercise: consumer proposes, producer stores the contract

Application `booking-service` provides an endpoint to create bookings. Consumer `trip-ui` needs to:

- Send `POST /v1/bookings`.
- Body contains `guestName`, `roomType`, and `checkInDate`.
- Receive `201` with `bookingId` and `status`.
- If check-in date is invalid, receive `400` with `code=INVALID_CHECK_IN`.

The producer currently has a response DTO:

```json
{
  "bookingId": "B-100",
  "status": "CONFIRMED",
  "internalRiskScore": 12,
  "createdByNode": "booking-node-3"
}
```

### 19.1. Exercise questions

1. What evidence should the consumer provide to propose the contract?
2. Which fields should go into the response contract and why?
3. Should `internalRiskScore` and `createdByNode` force consumer dependencies?
4. Contract sources are stored in the producer repository; who reviews the content?
5. Which controllers/services should generated provider tests exercise?
6. What fixtures prepare a successful booking and an invalid date?
7. Which artifact version should Stub Runner supply to consumer CI?
8. If provider generated tests pass while consumer Stub Runner tests fail because the client sends a wrong header, which team needs to fix it?
9. If consumer tests pass with stubs while provider tests fail, can the stub be released as a provider-supported version?
10. If the response adds `expiresAt`, must every consumer upgrade?
11. If `bookingId` is removed, how should rollout proceed so old consumers do not break?
12. Besides SCC tests, what integration/security/migration tests are still needed?

### 19.2. Suggested answers

| Question | Answer guidance |
|---|---|
| Requirement origin | Trip UI describes requests/responses and actually used fields |
| Response contract | `bookingId` and `status` because the consumer needs them; add other fields only when depended on |
| Internal fields | Exclude from contracts unless they are public consumer dependencies |
| Review | Both trip-ui and booking-service; producer owns the canonical file |
| Provider tests | Call the real endpoint through controller, validation, service, and required serialization |
| Fixtures | Valid booking data and deterministic state/time for check-in error |
| Stub version | Pin an immutable stub artifact version from the producer build |
| Wrong header | Consumer adapter/config needs fixing if the contract requires that header |
| Provider fails | Cannot declare provider release supports the contract; fix implementation or renegotiate |
| Adding expiresAt | Old consumers may not need changes if they tolerate unknown fields; verify deserializers |
| Removing bookingId | Breaking for consumers still using it; keep old field or version/migrate |
| Additional tests | Database, authorization, date/time, transactions, network, and migrations based on risk |

## 20. Checklist for a consumer-driven workflow with contracts at the producer

- [ ] Consumers described real use cases and interactions before creating contracts.
- [ ] Identified which fields consumers actually send/read/depend on.
- [ ] Contracts do not copy entire DTOs/provider internal models.
- [ ] Consumer and provider agreed on statuses, headers, payloads, semantics, and error cases.
- [ ] Canonical contract sources are stored in the proper producer repository.
- [ ] Consumers have rights to review/approve contract changes per governance.
- [ ] Contract sources are not changed unilaterally without notifying consumers.
- [ ] SCC plugin version and dependency versions are pinned.
- [ ] Generated provider tests are generated from contract sources and run against the real provider within the required scope.
- [ ] Provider states/fixtures create deterministic, isolated data.
- [ ] Stub mappings are generated from the same contract sources.
- [ ] Stub artifacts are published after appropriate gates pass, with immutable versions.
- [ ] Consumers use Stub Runner instead of hand-written mappings that drift from the source.
- [ ] Consumer tests call the production HTTP client adapter.
- [ ] Consumer CI pins stub versions and records provenance.
- [ ] Provider test passes are not confused with consumer test passes, or vice versa.
- [ ] Integration/security/database tests cover areas outside contracts.
- [ ] Contract changes are evaluated as breaking/non-breaking with rollout plans.
- [ ] Running consumer versions remain supported by providers during transitions.
- [ ] Do not use floating SNAPSHOT/latest in release pipelines.
- [ ] Generated files are not hand-edited; changes go through sources/fixtures/configs.
- [ ] Traceability exists from contract commits to provider builds, stub artifacts, and consumer builds.
- [ ] If using Pact Broker in parallel, do not confuse Pact content/version models with SCC stub artifact coordinates.

**Consumer-driven contracts do not depend on which repository stores the files.** When consumers define needs, both sides review content, and the producer maintains canonical contract sources to generate provider tests and stubs, SCC can support a clear consumer-driven workflow while keeping artifacts close to where the provider executes. What decides the workflow is **the consumer's right to shape expectations, verification on both sides, and transparent version/rollout management** — not the Groovy file path.
