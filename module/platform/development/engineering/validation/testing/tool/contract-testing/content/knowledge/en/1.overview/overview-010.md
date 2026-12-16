# Prerequisites and Learning Journey with Two Java Applications

Contract testing verifies that two applications can continue communicating with each other under terms agreed upon by caller and provider. Instead of testing the entire system through a large integrated environment, we describe the HTTP interactions that the consuming application truly needs, then verify whether the supplying application fulfills those exact interactions.

In this module, you will practice on two independent Spring Boot applications: `checkout-consumer` calling the API of `product-provider`. The learning journey uses Pact and Pact Broker to build, store, and verify contracts in a consumer-driven manner; then it uses Spring Cloud Contract to understand how to describe contracts on the provider side, generate tests, and create stubs for the consumer. Both tools solve the same class of problems through different workflows. Upon completion, you can select the approach suited to your team's API ownership, architecture, and CI/CD workflow.

## Learning outcomes

After this lesson, you should be able to:

- Explain the roles of consumer, provider, interaction, contract, provider state, stub, and contract broker.
- Read an HTTP flow between two Java applications and identify the communication boundaries needing contract protection.
- Write consumer tests that generate a Pact contract from a real interaction.
- Run contract verification on the provider, prepare data per provider state, and report results back to Pact Broker.
- Describe how Spring Cloud Contract uses a single contract definition to generate provider tests and consumer stubs.
- Version contracts, recognize changes risking integration breakage, and bring test results into CI/CD pipelines.

## Prerequisites and tools to prepare

You do not need prior knowledge of Pact or Spring Cloud Contract. However, a foundation in Java and web application development is needed to understand the examples.

| Background | What to know beforehand | Why it is needed |
|---|---|---|
| Java | Classes, interfaces, constructors, exceptions, collections, and data types | Reading controllers, clients, and test code |
| Spring Boot | Dependency injection, REST controllers, application configuration, and test context | Understanding how the provider runs and how the consumer calls APIs |
| HTTP and REST | Methods, URLs/paths, status codes, headers, requests, and responses | This is the data described inside contracts |
| JSON | Objects, arrays, strings, numbers, booleans, and null | Reading API bodies and data matching conditions |
| Java testing | JUnit 5, assertions, and test fixtures | Writing consumer tests and running provider verification |
| Build and source control | Maven or Gradle, dependencies, Git, and source branches | Integrating plugins, creating versions, and running pipelines |

You should have basic familiarity with unit testing and integration testing. Mockito can be helpful when writing unit tests, yet does not replace contract tests: contract tests must check how clients build HTTP requests and how providers respond across real communication boundaries.

The practice environment includes a JDK compatible with the Spring Boot version of both applications, a Java IDE, Maven or Gradle Wrapper, and Git. Docker is a helpful utility if you want to run Pact Broker locally; in team environments, the Broker is typically provided as a shared service. Use plugin and library versions compatible with the Java, Spring Boot, and Spring Cloud versions chosen by your project; do not mix arbitrary versions merely because they are the latest.

## Two applications used throughout the lesson

We simulate a small business flow. When processing an order, `checkout-consumer` needs to retrieve product information from `product-provider`. The consumer is the application initiating the call; the provider is the application supplying the called API.

```text
+-----------------------+       HTTP GET /products/42       +-----------------------+
| checkout-consumer     | ---------------------------------> | product-provider     |
|                       | <--------------------------------- |                       |
| ProductGateway        |       200 + JSON product           | ProductController     |
+-----------------------+                                     +-----------------------+
          |                                                               |
          +---------------- contract tests -------------------------------+
```

The provider exposes the API:

```http
GET /products/42
Accept: application/json
```

Example response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "42",
  "name": "Keyboard",
  "available": true
}
```

At the application level, the provider's controller might look like this:

```java
@RestController
@RequestMapping("/products")
class ProductController {

    private final ProductService productService;

    ProductController(ProductService productService) {
        this.productService = productService;
    }

    @GetMapping("/{id}")
    ProductResponse findById(@PathVariable String id) {
        return productService.findById(id);
    }
}

record ProductResponse(String id, String name, boolean available) {}
```

The consumer should not depend directly on the provider's controller or repository. It calls the API through a dedicated client, such as `ProductGateway`:

```java
final class ProductGateway {
    private final RestClient client;

    ProductGateway(String baseUrl) {
        this.client = RestClient.builder()
                .baseUrl(baseUrl)
                .build();
    }

    Product findById(String id) {
        return client.get()
                .uri("/products/{id}", id)
                .retrieve()
                .body(Product.class);
    }
}

record Product(String id, String name, boolean available) {}
```

This example uses `RestClient` in modern Spring Framework. If your project uses `WebClient`, `RestTemplate`, or another HTTP client, the testing idea stays the same: the client must send the exact method, path, headers, and data required by the contract, then handle the response in the agreed format.

In this example, the consumer needs `id`, `name`, and `available`. The contract test focuses on this interaction. It does not need to describe every endpoint of the provider, every internal database table, or all business rules of both applications.

## Where does contract testing sit in a testing strategy?

Each type of test answers a different question:

| Test type | Primary question | Example across the two applications |
|---|---|---|
| Unit test | Does a unit of code process logic properly? | `ProductGateway` converts internal data as expected when given a sample response |
| Component/integration test | Does an application operate properly with its own components? | Provider calls repository and returns the right response |
| Contract test | Do two applications agree on the interaction at the communication boundary? | Consumer sends `GET /products/42`; provider returns the status and JSON the consumer needs |
| End-to-end test | Does a business flow across multiple systems work? | An order is created and displays product info in an integrated environment |

Contract tests fill the gap between single-application testing and whole-system testing. They typically run fast, can execute inside each application's pipeline, and help catch API discrepancies before joint deployment. Even so, they do not prove every cross-system business flow works, nor do they replace security, performance, or end-to-end testing.

A good contract describes what the consumer actually depends on. For instance, if the consumer only uses `id` and `name`, do not accidentally turn field ordering, an internal field, or an irrelevant sample value into a required constraint. The stricter a contract is where the consumer needs guarantees and the more flexible it is on unimportant details, the more useful it remains as APIs evolve.

## First journey: consumer-driven contracts with Pact

Pact fits well when you want consumers to specify explicitly the interactions they need from a provider. The consumer produces a contract file (typically JSON) by declaring expected requests and responses. The provider then verifies that the running application can fulfill those interactions.

### 1. Writing interactions in the consumer application

In `checkout-consumer`, we test `ProductGateway` against a mock HTTP server managed by Pact. The mock server lets us run the consumer's real client without starting `product-provider`.

The example below illustrates a Pact JVM test structure with JUnit 5. Consumer and provider names must stay consistent across both sides:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "ProductProvider")
class ProductGatewayPactTest {

    @Pact(consumer = "CheckoutConsumer")
    RequestResponsePact product42Exists(PactDslWithProvider builder) {
        return builder
                .given("product 42 exists")
                .uponReceiving("a request for product 42")
                .path("/products/42")
                .method("GET")
                .willRespondWith()
                .status(200)
                .headers(Map.of("Content-Type", "application/json"))
                .body(new PactDslJsonBody()
                        .stringValue("id", "42")
                        .stringType("name")
                        .booleanType("available"))
                .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "product42Exists")
    void getsProductFromProviderMock(MockServer mockServer) {
        ProductGateway gateway = new ProductGateway(mockServer.getUrl());

        Product product = gateway.findById("42");

        assertEquals("42", product.id());
        assertEquals("Keyboard", product.name());
        assertTrue(product.available());
    }
}
```

This is an illustrative skeleton; declare Pact JVM consumer dependencies and configure tests according to the library version used by your project. `stringValue` fixes the `id` value, while `stringType` and `booleanType` specify data types for the fields the consumer uses. Choose matchers based on what the consumer actually needs: if the consumer needs an exact value, check the value; if it only needs the right type or format, use the corresponding matcher.

When the test runs, Pact starts the mock server, executes the consumer client, and compares the actual request against the declared interaction. If the client sends the wrong path, method, or critical headers, or fails to parse the response, the test fails. When it passes, Pact writes the contract into the output directory configured in the project.

### 2. Publishing contracts to Pact Broker

Pact Broker is where published contracts and provider verification results are stored. It allows independent pipelines to exchange compatibility information without directly invoking one another's pipelines.

A consumer pipeline typically performs these steps:

1. Build and run unit tests and consumer contract tests.
2. Assign a stable consumer version to the build, typically using the Git commit SHA or an immutable build identifier.
3. Publish the Pact file to the Broker with consumer name, version, and appropriate branch or tag metadata.
4. Notify the provider pipeline or let the provider pipeline query contracts needing verification.

Do not use a continuously mutating version tag such as `latest` as the sole identifier of a published consumer build. The Broker must distinguish contracts per version to know which provider version verified which consumer version.

### 3. Verifying contracts in the provider application

In `product-provider`, provider verification fetches contracts from the Broker or a configured contract source, then replays each interaction against the real provider application in a test environment. Results show whether actual responses match consumer expectations.

A provider state prepares data so interactions run repeatably:

```java
@State("product 42 exists")
void product42Exists() {
    productRepository.deleteById("42");
    productRepository.save(
            new ProductEntity("42", "Keyboard", true));
}
```

This illustrates the concept of a state handler; how handlers connect to Pact verification depends on the project's JUnit or Maven/Gradle plugin configuration. The state name must match `given("product 42 exists")` on the consumer side exactly. Each state should create the minimal state needed to test the interaction.

During verification, the provider must run with test configuration and receive requests on a clearly configured port or test target. Do not point verification at the production environment. Once finished, the provider pipeline publishes verification results to the Broker alongside the provider version under test.

### 4. Reading compatibility results

Suppose `CheckoutConsumer` version `c1` created a contract. `ProductProvider` version `p1` successfully verified that contract. The Broker stores the relationship between the two versions. If the provider changes to `p2`, the pipeline can rerun verification to determine whether `p2` remains compatible with `c1`.

Before deploying, use Pact Broker's compatibility check command (usually `can-i-deploy`) to query whether the consumer or provider version slated for deployment has sufficient verification results against related versions in the target environment. Only allow deployment when the query returns a safe status under your team's release policy. Having a Pact file on the Broker does not by itself mean the provider has verified that contract.

## Second journey: contracts and stubs with Spring Cloud Contract

Spring Cloud Contract (SCC) offers another approach. Contracts are typically stored and managed alongside provider source code. From contract definitions, a plugin can generate tests to verify the provider and generate stubs for consumers to use in their tests.

### 1. Defining contracts on the provider

In `product-provider`, place contracts inside the contracts directory following the structure configured by the project's SCC plugin. Abbreviated Groovy DSL example:

```groovy
Contract.make {
    description "Return product 42"
    request {
        method GET()
        urlPath "/products/42"
    }
    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body([
            id: "42",
            name: "Keyboard",
            available: true
        ])
    }
}
```

The contract states the request a client can send and the response the provider must return. For variable data, SCC's DSL supports matchers such as regular expressions and distinct values for consumer/provider sides. Add matchers only when genuinely needed; an overly broad expression can let wrong responses slip through, while an unnecessary hardcoded value can make contracts brittle when data changes.

### 2. Generating and running provider tests

The Spring Cloud Contract plugin reads contracts, generates test classes, and runs them with the provider's test suite. Projects typically declare a base test class to supply application startup or MockMvc/WebTestClient configuration for generated tests. When tests execute, requests are constructed from contracts and the provider's responses are compared against the described response section.

If the provider changes a path, status code, or response structure in a way that breaks the contract, generated tests fail inside the provider's pipeline. Thus, API changes are checked right where changes are made.

### 3. Generating and distributing stubs

From the same contract definition, SCC can package stubs into an artifact for consumers to use. Artifacts are typically published to an internal Maven repository alongside the provider's version or a team-agreed contract version.

In `checkout-consumer`, Spring Cloud Contract Stub Runner can fetch stubs by Maven coordinates and start an HTTP stub server for tests. Illustrative configuration:

```java
@SpringBootTest
@AutoConfigureStubRunner(
        ids = "com.example:product-provider:+:stubs:8081",
        stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class ProductGatewayStubTest {
    // Configure ProductGateway to point to the stub port supplied by Stub Runner.
    // Verify the consumer sends requests and handles responses as expected.
}
```

In the example, `com.example:product-provider` represents illustrative artifact coordinates; replace them with the provider's actual group and artifact. `LOCAL` uses stubs already in the local repository. When pipelines need to download artifacts from a shared repository, configure remote mode and corresponding repository details. Do not rely on a fixed port if tests run in parallel; obtain the actual port assigned by Stub Runner and pass it into client configuration.

Stubs let consumers test independently of provider deployment schedules. However, tests running against stubs only prove the consumer interacts properly with the defined example. The provider must still run generated contract tests to prove its real implementation satisfies the contract.

## Choosing Pact or Spring Cloud Contract?

Both tools can coexist within an organization, yet you should pick a tool based on contract ownership models and existing infrastructure.

| Criterion | Pact and Pact Broker | Spring Cloud Contract |
|---|---|---|
| Where contracts start | Consumers describe the interactions they need | Usually providers describe exposed APIs and behaviors |
| How provider is verified | Provider replays Pact interactions | Plugin generates tests from contracts and runs them with the provider |
| Stubs for consumers | Pact mock server in consumer tests; contracts can be distributed via Broker | Plugin generates stub artifacts; Stub Runner downloads and runs stubs |
| Compatibility management | Broker stores contracts and verification results; supports deployability checks | Usually based on contract/stub artifact versions and team release rules |
| Best suited when | Multiple independent consumers need compatibility verified against the same provider | Spring teams want to manage contracts, generated tests, and stubs inside Maven/Gradle builds |

Neither choice automatically guarantees every API is compatible. Consider who holds authority over API changes, whether consumers are permitted to define interaction needs, whether the team already has a Broker or Maven repository, and how pipelines must check versions prior to deployment. Avoid maintaining two parallel contract sources for the same interaction unless your team has clear rules for keeping them synchronized.

## Data isolation and test repeatability

Provider verification needs predictable data. If an interaction requires product `42` to exist, the test must create or prepare that product itself. Do not let results depend on data left behind by an earlier run, edited manually by someone, or changed by an external service.

Key principles:

- **Explicit state setup:** each provider state creates the exact data needed for the interaction. Avoid using one oversized shared state for many unrelated cases.
- **Safe repeatability:** running the same state multiple times yields the same result. You can delete identifiable records before reinserting or use a dedicated test database/schema.
- **Isolation between tests:** prevent parallel tests from overwriting the same record. Use unique IDs, transactions, isolated test databases, or proper reset mechanisms.
- **Controlled cleanup:** remove temporary data after tests when necessary; ensure cleanup does not interfere with other tests.
- **No production dependencies:** use test profiles, mock data, or Testcontainers where appropriate. Do not connect provider verification to production databases or services.
- **Control time and randomness:** avoid depending on the real clock, test order, or unpinned random values.

With Pact, provider state directly bridges the `given` clause in the contract and provider fixtures. With Spring Cloud Contract, generated tests also need a base class or fixture setup ensuring the provider has matching data. Regardless of tool, if data is not isolated, tests can pass intermittently and erode confidence in CI results.

## Contract versioning and compatibility-breaking changes

Contract testing is effective only when you can identify precisely which consumer/provider version a contract belongs to. Every build needs an immutable identifier, such as a Git SHA. Branches and tags provide context so the system knows which development line or release a contract belongs to.

Several changes commonly risk breaking integration:

| Provider change | Risk to consumer |
|---|---|
| Removing the `name` field | Consumer reading `name` may fail or display missing data |
| Changing `available` from boolean to string | Consumer may fail to deserialize the response |
| Changing `GET /products/{id}` to a different path | Old requests receive 404 or miss the right handler |
| Changing status to 204 when consumer needs a body | Consumer no longer receives product data |
| Making a query parameter required | Consumers not yet sending that parameter may receive errors |
| Changing field semantics while keeping the same type | Type tests may still pass even though business behavior changed |

Adding an optional field usually carries less risk than removing a field or changing a type, though it still depends on the consumer's deserialization settings and unknown-field policy. Contract tests only catch what has been described in the contract. If the contract does not check the business meaning of `available`, semantic changes may go undetected. Therefore, write interactions representing real needs and supplement business tests where appropriate.

With Pact Broker, store each contract version and verification result, then run compatibility queries before deployment. With Spring Cloud Contract, release explicitly versioned stub artifacts, keep contracts in Git history, and define how consumers select stub versions. Never overwrite an old artifact with new content while keeping the same version.

## Bringing contract tests into CI/CD

A practical workflow usually involves two independent application pipelines.

```mermaid
flowchart TD
    A[checkout-consumer change] --> B[Build and unit tests]
    B --> C[Consumer contract tests]
    C --> D[Publish Pact with consumer version]
    D --> E[Broker stores contract]
    F[product-provider change] --> G[Build and provider tests]
    E --> H[Provider verification]
    G --> H
    H --> I[Publish verification result]
    I --> J[Check can-i-deploy]
    J --> K{Compatible?}
    K -->|Yes| L[Allow deploy per release policy]
    K -->|No| M[Block deploy and fix contract]
```

With Pact, the consumer pipeline runs tests and publishes the Pact; the provider pipeline fetches contracts needing verification, starts the application in a test environment, runs provider verification, and publishes results. Before deploying each version, the release pipeline checks compatibility against versions currently or soon to run in the target environment.

With Spring Cloud Contract, the provider pipeline runs generated tests and packages stubs, then publishes stub artifacts to the repository. The consumer pipeline downloads the right stub version and runs client tests. Teams must define clearly when stub versions update, how older artifacts are retained, and how to coordinate when contracts change.

To keep pipelines reliable, ensure:

1. Contract tests run automatically on relevant consumer or provider changes.
2. Verification failures fail the pipeline with specific interaction details.
3. Every result is tied to an immutable build version.
4. Secrets, Broker tokens, and repository credentials are managed via CI's secret store, never committed to source code.
5. Compatibility checks execute before the deployment step, not solely after deploying.
6. A defined workflow exists for intentional contract changes: update consumer/provider, rerun verification, and release in a safe sequence.

## Recommended hands-on roadmap

Work through each stage on the same pair of applications to see clearly how contracts protect the boundary between two codebases.

| Stage | Action to perform | Expected observation |
|---|---|---|
| 1. Start both applications | Run `product-provider`, call the API with curl or an HTTP client; run `checkout-consumer` with a configured base URL | Understand requests/responses and the call path |
| 2. Read client and provider | Inspect `ProductGateway`, controller, DTOs, and URL configuration | Identify which fields and statuses the consumer truly depends on |
| 3. Write Pact in consumer | Create the `GET /products/42` interaction and run tests against the mock server | Consumer test passes and generates a Pact file |
| 4. Connect to Broker | Publish the Pact with consumer version and branch | Contract appears in the Broker with the right identity |
| 5. Verify on provider | Implement provider state and run verification against the running provider | Observe pass/fail results per interaction recorded in the Broker |
| 6. Try breaking the API | Change path, delete a field, or alter a data type in the contract and rerun verification | Identify compatibility-breaking changes through specific errors |
| 7. Practice Spring Cloud Contract | Write a contract in the provider, generate provider tests and stubs | Provider tests verify the implementation; stubs are built from the same contract |
| 8. Integrate pipelines | Run consumer/provider pipelines and add a pre-deploy compatibility gate | An incompatible change is caught before release |

At each stage, read test logs and inspect actual requests/responses. When tests fail, determine whether the discrepancy lies in method, path, headers, status, body, or state data. Do not edit the contract just to turn tests green without confirming that the change reflects consumer needs and the new API agreement.

## Common beginner mistakes

- **Inconsistent consumer/provider names:** Pact fails to match participants or provider verification cannot find the desired contract. Standardize names and check publish/fetch settings.
- **Mismatched provider state:** The `given` name in the contract differs from the state handler name, or the handler prepares insufficient data. Cross-check exact names and log state setup.
- **Tests depending on stale data:** Tests pass in isolation yet fail when the full suite runs. Make fixtures repeatable and isolate data between runs.
- **Client pointing to the wrong address:** Consumer tests accidentally call a running provider or a stub server on the wrong port. Use dedicated configurable base URLs and verify endpoints injected in tests.
- **Matchers too strict or too loose:** Overly strict matchers break tests over trivial details; overly loose matchers let wrong responses pass. Tie each matcher to how the consumer uses the data.
- **Forgetting to publish results:** Local tests pass yet the Broker has no corresponding verification. Check the publish step and the version uploaded.
- **Using the wrong stub version:** Consumer tests still run but pull an old artifact. Print downloaded stub coordinates and versions in CI logs.
- **Testing only stubs and skipping provider verification:** The consumer may work with stubs while the provider implementation is wrong. Always keep provider verification or generated provider tests.

## Completion criteria for the hands-on exercise

You have mastered this learning journey when you can explain and perform the following:

- Point out which is the consumer and which is the provider in the `checkout-consumer` and `product-provider` pair.
- Describe an HTTP interaction using method, path, status, headers, and body.
- Run consumer Pact tests and locate the generated contract file.
- Explain how provider states prepare data, then run provider verification successfully.
- State how Pact Broker stores contracts and verification results to support pre-deployment compatibility checks.
- Write a simple Spring Cloud Contract, run generated provider tests, and use stubs from consumer tests.
- Give an example of a compatibility-breaking change and indicate which pipeline will catch it.

Once these steps are complete, you have the foundation to dive deeper into Pact JVM configuration, branch/environment contract selection strategies, Spring Cloud Contract DSLs and plugins, and designing pipelines aligned with the release lifecycle of Java/Spring systems.
