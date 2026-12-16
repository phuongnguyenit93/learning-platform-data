# Separating Consumer Code, Provider Code, and Contract Assets

In a Java/Spring system with multiple services, a **consumer** is the party using an API or message, while a **provider** is the party supplying that API or emitting that message. Contract testing protects expectations at the communication boundary between the two sides. For contract testing to truly support independent deployment, three asset categories must be clearly separated:

1. **Consumer code:** business logic and HTTP/message clients calling the provider; tests describing what the consumer needs.
2. **Provider code:** controllers, services, persistence, message producers; tests verifying the provider satisfies published contracts.
3. **Contract assets:** descriptions of interactions, matchers, provider states, and artifacts for sharing/verification such as Pact JSON, Spring Cloud Contract DSL, or stub JARs.

Properly separating responsibilities prevents situations where the consumer must compile together with the provider, tests can only run when both services start simultaneously, or teams edit a contract file without clarity on who owns it. In the module practicing contract testing with **Pact, Pact Broker, and Spring Cloud Contract**, this separation is the foundation for isolating data, managing contract versions, catching integration-breaking changes, and wiring tests into CI/CD.

## 1. Separating Responsibilities: Who Owns What?

Suppose `checkout-service` calls `order-service` to read order status:

```http
GET /api/orders/ORD-42
Accept: application/json
```

The consumer only needs the response to have `orderId` as a string, a `status` it can handle, and `totalCents` as an integer. The provider may have dozens of other internal fields that the consumer does not need to know about. One way to divide responsibilities:

| Component | What It Owns | Local Testing | Should Not Depend On |
|---|---|---|---|
| `checkout-service` (consumer) | `OrderClient`, request construction, response parsing, and error handling | Consumer contract tests running real client code against Pact mock server or stubs | Provider's internal entity, repository, database, and controller classes |
| `order-service` (provider) | `/api/orders/{id}` API, response mapping, business rules, data store | Provider verification running real provider in a test environment with deterministic state | `OrderClient` implementation or consumer-specific test code |
| Pact JSON / Spring Cloud Contract DSL | Observable boundary expectations: requests, statuses, headers, payloads, matchers | Generated/read by both sides per chosen tool | Turning into a full copy of internal models or production data |
| Pact Broker / artifact repository | Versions, contract supply source, verification results, published stubs | Pipelines publish/retrieve exact versions | Data or fake state inside a shared test database |

**Separating code** does not force separating into three repositories. The three asset groups can live in a single monorepo or separate repositories. What matters is clearly defined ownership boundaries, dependencies, and test execution paths.

### Consumer and Provider Are Relative Roles

One service can simultaneously be a provider in one relationship and a consumer in another:

```mermaid
flowchart LR
    UI["checkout-service<br/>(consumer of order)"] -->|GET /orders| ORD["order-service<br/>(provider to checkout)"]
    ORD -->|POST /payments| PAY["payment-service<br/>(provider to order)"]
```

`order-service` may have both provider verification for `checkout-service` and consumer contract tests for `payment-service`. Therefore, directory structures should reflect **roles per integration**, rather than permanently labeling an entire service as solely a consumer or provider.

## 2. Correct Dependency Model Between Code and Contracts

Guiding mindset: **consumer tests create or consume an expression of requirements; provider tests verify the provider implements those requirements**. The two test suites do not need to run inside the same process.

```mermaid
flowchart TB
    A["Consumer source<br/>OrderClient"] --> B["Consumer contract test<br/>Pact mock server"]
    B --> C["Pact JSON per consumer version"]
    C --> D["Pact Broker"]
    D --> E["Provider verification test"]
    F["Provider source<br/>OrderController"] --> E
    E --> G["Verification result<br/>tagged with provider version"]
    G --> D
    D --> H["Compatibility check<br/>before deployment"]
```

In the Pact flow:

- Consumer tests generate pacts from actual interactions of **client code** with the mock server. Pacts describe what the consumer expects.
- Consumer CI publishes pacts to the Pact Broker with consumer version metadata.
- Provider CI fetches relevant pacts from the Broker, sets up **provider states**, executes interactions against the provider, and publishes results tagged with the provider version.
- Before deploying, the pipeline can use environment info and verification results in the Broker to evaluate compatibility, such as via `can-i-deploy`.

The provider **does not need to reference consumer source code** to verify pacts; the consumer **does not need to start the real provider** to generate pacts. If consumer tests invoke a copy of `OrderController` placed inside tests, or provider tests directly import `checkout-service`'s private DTOs, the boundary has been blurred.

Spring Cloud Contract stores and generates artifacts differently: contract DSLs typically live alongside the provider or in a dedicated contract repository; plugins generate provider-side tests and consumer-side stubs. Thus, distinguish **where contract sources are stored** from **where generated artifacts are stored**.

## 3. Directory Organization in Java/Spring

### 3.1. Two Services in Two Independent Repositories

An illustrative structure with Pact:

```text
checkout-service/                       # consumer repository
├── build.gradle                         # or pom.xml
├── src/main/java/com/acme/checkout/
│   ├── CheckoutService.java
│   └── integration/OrderClient.java     # real HTTP client code
├── src/test/java/com/acme/checkout/
│   └── contract/OrderClientPactTest.java
└── build/pacts/                         # pact artifacts generated by tests

order-service/                          # provider repository
├── build.gradle                         # or pom.xml
├── src/main/java/com/acme/orders/
│   ├── api/OrderController.java
│   ├── application/OrderService.java
│   └── persistence/OrderRepository.java
└── src/test/java/com/acme/orders/
    └── contract/
        ├── OrderProviderPactVerificationTest.java
        └── OrderProviderStates.java
```

Directory names are examples; Maven typically outputs under `target/`, while Gradle uses `build/`. Generated pacts should not be manually copied into the provider's source directory and edited by hand, because the copy can diverge from the pact version the consumer actually uses. When using a Broker, **the Broker is the sharing point for published pacts**, not an untracked copy inside the provider repository.

Fixture resources used to prepare provider state belong under the provider's test scope, such as `src/test/resources/fixtures/`. Fixtures are not contracts: they are data or setup logic for an interaction. The consumer only needs to know the state name by convention, not which database table the provider stores orders in.

### 3.2. Monorepos Still Separate Modules and Dependencies

If both services live in a monorepo, organize as:

```text
platform/
├── checkout-service/
│   ├── src/main/...
│   └── src/test/.../contract/
├── order-service/
│   ├── src/main/...
│   └── src/test/.../contract/
└── build-logic/                       # shared build config if needed
```

The crucial requirement is not directory names, but that:

- Consumer builds do not need to compile provider `OrderController`, JPA entities, or repository sources.
- Consumer contract tests do not directly use internal provider beans/services.
- Provider verification starts the provider belonging to the provider module itself.
- Pacts/stubs are exchanged via clearly versioned artifacts or build mechanisms.
- Running one module's tests never accidentally depends on leftover test data from another module.

Sharing a small Java utility library for independent concerns like tracing or HTTP primitives can be fine if truly needed. However, **sharing the provider's own DTOs** to avoid writing contracts easily defeats contract testing: consumers can be forced to recompile alongside the provider, hiding mismatches between independently deployed versions.

### 3.3. Contract Directories in Spring Cloud Contract

A provider-owned contracts layout:

```text
order-service/
├── src/main/java/com/acme/orders/...
├── src/test/java/com/acme/orders/
│   └── ContractTestBase.java
└── src/test/resources/contracts/
    └── orders/
        ├── shouldReturnPaidOrder.groovy
        ├── shouldReturnNotFound.groovy
        └── shouldRejectInvalidRequest.groovy
```

Here, `src/test/resources/contracts` is the **contract source** read by Spring Cloud Contract to generate provider tests and stubs per build configuration. `ContractTestBase` can provide MockMvc setup, data, or mocked dependencies needed by generated tests; base class configuration and test mode depend on plugin version.

Another option is isolating contract DSLs into a separate repository and having the provider pull contracts into its build by version. In that case, teams must agree who has permission to approve/edit contracts and how contracts map to provider versions. If both sides edit separate copies of the DSL, "two sources of truth" quickly emerge.

**Note on file types:** Pact JSON is generated by consumer tests, Spring Cloud Contract DSL is a source description that can be version-controlled, and a stub JAR is a build artifact generated from contracts. They are not synonymous and should not be managed as the same kind of file.

## 4. Pact Example: Consumer Owns Expectations, Provider Owns Verification

### 4.1. Consumer Tests Placed Beside Client Code

Suppose `checkout-service` has `OrderClient` calling `GET /api/orders/ORD-42` and receiving `orderId`, `status`, and `totalCents`. The consumer describes the interaction using Pact JVM, simplified example:

```java
@ExtendWith(PactConsumerTestExt.class)
class OrderClientPactTest {

    @Pact(consumer = "checkout-service", provider = "order-service")
    RequestResponsePact paidOrder(PactDslWithProvider builder) {
        PactDslJsonBody response = new PactDslJsonBody()
            .stringType("orderId", "ORD-42")
            .stringValue("status", "PAID")
            .integerType("totalCents", 125000L);

        return builder
            .given("order ORD-42 exists")
            .uponReceiving("checkout reads a paid order")
            .path("/api/orders/ORD-42")
            .method("GET")
            .willRespondWith()
            .status(200)
            .body(response)
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "paidOrder")
    void readsPaidOrder(MockServer server) {
        OrderClient client = new OrderClient(server.getUrl());

        OrderSummary order = client.getOrder("ORD-42");

        assertThat(order.status()).isEqualTo("PAID");
        assertThat(order.totalCents()).isEqualTo(125000L);
    }
}
```

This snippet illustrates layout and responsibilities in a Pact JVM/JUnit 5 test suite; imports, Pact API versions, and HTTP client construction must be adapted to your real project. Notable points:

1. Consumer tests **invoke the real `OrderClient`** against the Pact mock server. They do not just send an ad-hoc HTTP request matching sample JSON and call it a consumer test.
2. Response descriptions include the fields the consumer uses. Pact can combine type matchers and concrete values to avoid hardcoding all dynamic data.
3. Consumer tests do not touch `order-service`'s database, have no `OrderRepository`, and require no external running provider service.
4. Generated Pact JSON is a **test artifact** that must be tagged with the consumer version when published.

Even when consumer tests pass, you cannot conclude the provider satisfies the pact. That belongs to provider verification.

### 4.2. Provider Tests Placed Beside Provider Code

In `order-service`, a verification class serves a different role:

```java
@Provider("order-service")
@PactBroker
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderProviderPactVerificationTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("order ORD-42 exists")
    void orderExists() {
        orderTestData.createPaidOrder("ORD-42", 125000L);
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

This is an illustrative structural skeleton for Pact JVM on Spring Boot; configure Pact Broker URL/authentication, dependencies, and state setup compatible with your actual version. Do not hardcode access tokens in tests.

Here provider verification:

- Fetches published interactions from the Pact Broker per configured selectors.
- Starts the provider endpoint on a test port.
- Sets up state `order ORD-42 exists` using provider-side helpers.
- Calls the provider to compare actual responses against the pact.
- Returns verification results for the pipeline to publish under the provider version.

`orderTestData` in this example belongs to the provider's test environment: it can populate an isolated database or configure test dependencies. Consumers must never import this helper to "prepare data," because consumer tests must remain independent of how the provider stores data.

### 4.3. Provider States Are Not a Java Interface Between Services

The string `"order ORD-42 exists"` in a pact is the name of a test condition. Consumer and provider must agree on the **meaning** of that name; the provider decides how to construct it. If the consumer demands reading database schemas or executing SQL against the provider database, isolation has been broken.

In projects with many interactions, provider helpers can be organized as:

```text
src/test/java/.../contract/
├── OrderProviderPactVerificationTest.java
├── OrderProviderStates.java
└── OrderTestFixtures.java
```

Ensure states are reproducible and independent of execution order; clean up data or use isolated transactions/namespaces per test condition. Avoid reusing a single `ORD-42` record sitting in an environment shared across multiple teams and hoping it stays untouched.

## 5. Spring Cloud Contract Example: Contract Source and Stub Artifacts

In Spring Cloud Contract, common collaboration has the provider manage DSLs or a dedicated team manage a contract repository, after which tooling generates provider tests and stubs. Example contract placed at `order-service/src/test/resources/contracts/orders/shouldReturnPaidOrder.groovy`:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Return a paid order"

    request {
        method GET()
        urlPath("/api/orders/ORD-42")
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            orderId: "ORD-42",
            status: "PAID",
            totalCents: 125000
        )
    }
}
```

This is a simple DSL highlighting **contract assets**: it expresses request and response without containing `OrderController`, `OrderRepository`, or consumer UI rendering logic. In real projects, choose matchers for dynamic values and configure an appropriate base class and test mode.

Typical artifact flow:

```mermaid
flowchart LR
    SRC["Contract DSL<br/>version controlled"] --> PLUG["Spring Cloud Contract<br/>plugin"]
    PLUG --> PTEST["Generated provider tests"]
    PLUG --> STUB["Versioned stub artifact"]
    PTEST --> PROV["Provider source/runtime"]
    STUB --> CONS["Consumer tests<br/>Stub Runner"]
```

Items to keep clearly separate:

- **Contract DSL (source):** reviewed, version-controlled, defining agreed integration contents.
- **Generated provider tests (generated output):** run in the provider build to prove the real API meets contracts.
- **Stub artifact (generated output):** can be published to an artifact repository with a matching version for consumers to use via Stub Runner or a stub loader.
- **Consumer code:** still calls its real HTTP client against stubs in tests, without importing provider code as a dependency.

Passing stubs only prove the consumer can interact with stubs. They do not replace running generated provider tests. Furthermore, **artifact versions** and stub lookup strategies must align with actual service and contract versions; a consumer accidentally pulling a stale stub can get "false green" results.

### Pact and Spring Cloud Contract Differ on Ownership Handoff

| Aspect | Consumer-Driven Pact | Spring Cloud Contract |
|---|---|---|
| Where expectations are typically declared | Consumer tests generate pacts | Version-controlled DSL, typically alongside provider or in a separate contract repo |
| Shared artifact | Pact JSON published to Pact Broker | Contract source and/or stub artifacts per build workflow |
| Provider-side testing | Provider verification reads pacts and calls real provider | Generated tests run on provider per build config |
| Independent consumer testing | Pact mock server inside consumer tests | Stub Runner/stub artifacts inside consumer tests |
| Versioning & deployability management | Broker records pacts, verification results, environment info; supports `can-i-deploy` | Requires contract/stub versioning policies and aligned provider/consumer pipelines |
| Misconfiguration risks | Pact published yet provider has not verified; wrong selectors, missing versions | Wrong stub version used; DSL mismatches test mode or base class |

You can adopt either, or use different tools at different integration boundaries with clear justification. Do not assume Pact JSON can be fed directly into a Spring Cloud Contract pipeline as contract DSL or vice versa without a designed, verified conversion mechanism.

## 6. Organizing Dependencies So Builds Do Not Couple Together

To let consumer and provider change independently, classify dependencies by purpose:

| Dependency Type | Consumer | Provider |
|---|---|---|
| Runtime HTTP client, JSON parser | Yes, in application code if needed | Not needed merely because consumer uses them |
| Runtime Spring Web, persistence | Only parts the consumer uses itself | Yes, per API implementation |
| Pact consumer test library | Consumer test scope | Not necessary |
| Pact provider verifier | Not needed | Provider test scope |
| Spring Cloud Contract Stub Runner | Consumer test scope if using stubs | Not necessary |
| Spring Cloud Contract verifier/plugin | Not necessary | Provider build/test scope when using DSL |
| Testcontainers, DB fixtures | Only if consumer tests need them for themselves | For provider states/integration tests |

With Maven, test-only dependencies should use `<scope>test</scope>` where appropriate. With Gradle, use `testImplementation` and corresponding plugins/configurations rather than pulling test libraries into runtime. Exact dependency coordinates, plugin versions, and settings must align with the project's tooling; directory samples here do not mandate a specific build system.

Example of what not to do:

```text
checkout-service -> compile dependency order-service.jar
                  -> import OrderEntity, OrderRepository
                  -> consumer test calls OrderController directly
```

This causes provider implementation changes to force consumer recompilation even when the HTTP contract remains compatible. Meanwhile, tests easily miss serialization, URL, header, and status bugs because they no longer traverse the actual HTTP boundary.

A shared library for **public schemas** may be an intentional choice in some systems, yet when two services deploy independently you still must verify compatibility across **running versions**; importing the same JAR does not guarantee that.

## 7. Separating Contract Assets, Fixtures, and Environment Configuration

These three categories frequently get mixed together inside one `test/resources` folder, making maintenance difficult.

### 7.1. Contract Source / Published Pact

Contains information consumer and provider agreed is observable at the interface. Examples: HTTP GET to a specific path, status codes, body matchers, and provider state names. Pacts are usually generated JSON; Spring Cloud Contract DSLs are usually author-managed sources.

Never place passwords, real access tokens, real customer data, or internal provider config inside pacts. Pacts/contracts may be shared across multiple pipelines and retained long-term across versions.

### 7.2. Provider Fixtures and State Handlers

Contains synthetic data, setup scripts, or helpers used **inside provider tests** to create conditions for interactions. For example, state `"order ORD-42 exists"` can create a record in a test database. That is test implementation detail, kept private inside the provider repository.

Provide cleanup so interactions remain independent; if one state creates data and a subsequent state happens to reuse it accidentally, results become order-dependent and prone to flakiness.

### 7.3. Environment Configuration, Credentials, and Versions

Pact Broker URL, access tokens, artifact repository URLs, test targets, and branches/versions should be supplied via environment configuration or CI secrets when appropriate. Never write them into pact bodies or stub fixtures.

An illustrative model:

```text
Pact Broker URL                -> CI variable/config
Pact Broker authentication     -> CI secret
Consumer version               -> commit/build identifier
Provider version               -> commit/build identifier
Deployment environment         -> deployment record
Provider state setup           -> provider test code
Pact JSON / contract DSL       -> versioned artifact/source
```

When each piece sits in its right place, changing a Broker URL or test database does not alter contract contents, whereas an HTTP change breaking a consumer generates a new pact/verification version to evaluate.

## 8. CI/CD: Two Independent Pipelines Meeting Through Artifacts

### 8.1. Consumer Pipeline with Pact

```text
checkout-service CI
  1. Compile + unit tests
  2. Run OrderClientPactTest against Pact mock server
  3. Generate pact in test output
  4. Publish pact + consumer version/branch to Pact Broker
  5. Build consumer artifact
  6. Before deploy: evaluate version compatibility for target
  7. After deploy: record deployment info when pipeline supports it
```

The publish step must use the pact generated from **the exact consumer code just tested**. If a job uses a stale Pact file cached in the workspace, the pipeline can publish expectations that do not reflect the build under test.

### 8.2. Provider Pipeline with Pact

```text
order-service CI
  1. Compile + unit tests
  2. Initialize test environment and provider states
  3. Fetch relevant pacts from Broker
  4. Run provider verification against current provider build
  5. Publish result tagged with provider version and verified pacts
  6. Build provider artifact
  7. Before deploy: check compatibility with recorded consumers
  8. After deploy: update deployment record when appropriate
```

Verification results must be tied to **the exact version** of the provider tested. Using a generic `latest` tag across all builds makes it hard to tell which artifact is safe to deploy. Selecting pacts by branch/environment must be designed to include relevant running or soon-to-run consumers, avoiding verifying only a development branch pact and assuming production is safe.

### 8.3. Spring Cloud Contract Pipeline

```text
Contract DSL in version-controlled source
       |
       v
Provider build -> generate tests -> run tests on provider
       |
       v
Generate stubs -> publish stub artifact with version
       |
       v
Consumer tests -> download exact stub version -> call real HTTP client
```

When placing DSLs in a separate repository, establish a mechanism to pull the matching contract version into the provider build and standardize paths, dependencies, and review rules. The goal remains independent provider tests and consumer tests meeting through clearly versioned descriptions and artifacts.

### 8.4. Handling Contract-Breaking Changes

Suppose the provider changes `totalCents` from `number` to `string`. `checkout-service`'s Pact requiring `integerType` will cause provider verification to fail. The team now has evidence that the new provider version is not yet compatible with the consumer for that interaction.

A sensible workflow keeps the old API during a transition window, or coordinates releasing consumer/provider versions while checking compatibility per environment. Do not merely edit the pact on the provider side to make tests pass, because the pact represents the consumer's requirements. With Spring Cloud Contract, DSL changes also require clear review workflows and matching provider/consumer tests to avoid updating a contract before older clients catch up.

## 9. Common Architectural Mistakes When Separating Tests and Contracts

### 9.1. Sharing Source DTOs or Entities as "The Contract"

```java
// Consumer imports internal entity from provider module:
import com.acme.orders.persistence.OrderEntity;
```

If a consumer depends on persistence entities, database changes can ripple into the consumer. The real HTTP relationship only needs a JSON contract covering the fields the consumer uses. Separate the provider's public HTTP DTOs from internal entities, and let the consumer keep its own model (or a clearly governed public schema). Contract tests must still verify serialization at the HTTP boundary.

### 9.2. Consumer Tests Directly Calling the Real Provider

If every run of `OrderClientPactTest` must wait for a provider in a shared environment, tests are no longer isolated. Network errors, data resets, or an ongoing provider deployment can break consumer CI for reasons unrelated to consumer changes. Have consumer contract tests call contract-based mocks/stubs; test live connectivity in separate integration/E2E tests.

### 9.3. Provider Fabricating the Consumer's Contract

If the provider writes a pact assuming the consumer only uses `status` and never uses `totalCents`, the provider may accidentally break the real consumer. With Pact, consumer tests must reflect consumer behavior. With Spring Cloud Contract, contracts managed by the provider or a separate repo need consumer review channels and stub testing to catch missing expectations.

### 9.4. Copying Generated Artifacts Between Repositories

Copying `build/pacts/order-service.json` into `order-service/src/test/resources/` and failing to update it per version creates inconsistent copies. Use a Broker or artifact repository with clear versions and selectors. Only use static pact files when it is a deliberate decision with controlled provenance and versioning.

### 9.5. Using Real Data or Shared State Handlers

Consumers should not know provider database credentials; provider verification should not depend on a production order or a shared test DB written concurrently by multiple pipelines. Use reproducible synthetic data, state handlers, and isolated environments. This also allows parallel CI runs without accidentally altering each other's outcomes.

### 9.6. Generating Stubs Alone and Concluding the Provider Is Correct

A matching stub can turn consumer tests green while the real provider returns the wrong field or status. The provider must run generated tests/verification against the code being built, with results tied to versions. Stubs are only half of the integration story.

### 9.7. Equating a Published Pact with Deployment Compatibility

A published Pact does not prove the provider verified it; an old verification does not prove a new artifact is compatible. The Pact Broker combines pacts, verifications, versions, and environment info, yet pipelines must record all of this accurately. Avoid saying "the Broker is green" without knowing **which version** was checked against **which version**.

## 10. Choosing a Structure by Scale and Ownership

| Context | Suitable Separation | Risks to Control |
|---|---|---|
| Two independent teams using Pact | Each service owns its code/tests; Pact Broker shares contracts | Consumer must publish pacts; provider must verify right selectors/versions |
| Single monorepo with multiple services | Separate source/test modules; share only contract artifacts when needed | Build dependencies must not pull provider sources into consumers |
| Provider leads API, using Spring Cloud Contract | DSL beside provider, generating versioned provider tests and stubs | Consumers must review/test stubs to avoid missing needs |
| Multiple teams co-maintaining public interfaces | Dedicated contract repo with owners/reviewers; producer/consumer fetch by version | Avoid two contract sources and uncoordinated changes |
| Multi-environment deployment system | Broker/registry, artifact versions, deployment records per environment | Version and deployment info must stay consistent, avoiding vague tags |

There is no single mandatory folder layout for every project. **The meaningful boundary** is: the consumer can test its own expectations, the provider can verify those expectations against its own build, and contracts are shared through artifacts with traceable provenance and versions.

## 11. Checklist When Setting Up a New Integration

Before adding contract testing for a Java/Spring service pair, confirm:

1. **Consistent consumer/provider names:** pact names, verification provider names, and contract paths align so tooling matches interactions accurately.
2. **Independent application code:** consumer uses its own HTTP client, provider uses its own controllers/services; test scopes do not pull the other side's implementation.
3. **Single clear contract source:** Pacts generated by consumer tests and published to Broker, or Spring Cloud Contract DSL version-controlled under an agreed workflow.
4. **Traceable versioned artifacts:** pacts/stubs and verifications link to the corresponding commit/build rather than manually copied files.
5. **Isolated provider states:** fixtures and helpers live on the provider side, run independently across interactions, and use no production data.
6. **Tests run on the right side:** consumer tests verify requests produced by client code; provider verification checks real provider responses; integration/E2E tests verify infrastructure config and live flows when needed.
7. **CI connects both sides:** consumer publishes expectations, provider publishes verifications; deploy gates rely solely on evidence matching the relevant versions and environments.
8. **Sensitive resources stay outside contracts:** broker tokens, database credentials, and environment configs come from proper config/secret management.

Good contract testing does not require consumer and provider to run simultaneously in one test. It requires **each side to test what it owns** with a clear, versioned contract exchange path. When consumer code, provider code, and contract assets are separated this way, teams can change and deploy independently while Pact/Pact Broker or Spring Cloud Contract still provides concrete evidence to catch integration-breaking changes.
