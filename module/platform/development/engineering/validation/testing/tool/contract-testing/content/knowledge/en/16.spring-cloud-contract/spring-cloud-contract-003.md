# Producer-Driven Workflow and Aligning Requirements with Consumers

## 1. What is producer-driven contract testing?

In Java/Spring systems, a single API provider (producer) is often consumed by multiple consumer applications. If each consumer describes the same endpoint differently, teams can end up with inconsistent stubs, outdated documentation, and hard-to-coordinate API changes. **Producer-driven contract testing** solves this by letting the team owning the API manage contract definitions on the provider side, then using those exact definitions to generate provider tests and stubs for consumers.

With Spring Cloud Contract (SCC), contracts typically reside in the repository of the application providing the API. From those contracts, the plugin can:

- Generate automated tests verifying whether the real provider satisfies the described requests/responses.
- Generate stubs for consumers to use in independent testing.
- Package and distribute stub artifacts via a Maven repository or suitable distribution mechanism.

However, **producer-driven does not mean the provider decides the API unilaterally without asking consumers**. The provider owns the contracts and release process, while consumers must participate in identifying real needs, giving feedback on required fields/operations, and confirming usage. A contract is only valuable when both sides understand and agree on communication behavior.

In this lesson belonging to the **Spring Cloud Contract** chapter, we use two Spring Boot applications:

- `product-provider`: provides an API to retrieve product information.
- `checkout-consumer`: calls the API to check products before creating orders.

We walk from consumer requirements, API alignment, storing contracts at the provider, generating tests/stubs, and verifying the provider to bringing changes into CI/CD. The objective is a workflow with clear ownership that still preserves collaboration between producer and consumer.

## 2. When should a producer-driven approach be used?

Producer-driven fits well when:

- One API is shared by many consumers and the provider team is responsible for designing, versioning, and operating the API.
- The organization wants contracts to be part of the provider's code review and Git history.
- Spring teams want one definition to generate both provider tests and consumer stubs.
- An internal Maven/Gradle repository or artifact distribution mechanism exists so consumers can download stubs by version.
- Teams want to govern API changes from the supplying side while maintaining a process to gather consumer requirements.

For example, `product-provider` serves web checkout, mobile checkout, and shipping service. The provider team can manage a shared contract suite in the provider repository, review each API change, run generated tests, and publish stubs. Consumer teams download the exact stub version to develop independently of the provider deployment schedule.

| Question | Primary responsibility |
|---|---|
| Which endpoints does the API provide? | Provider proposes and manages |
| Which fields, statuses, and errors do consumers need? | Consumers state requirements and usage examples |
| Which behavior do both sides agree on? | Provider and consumer jointly review/accept |
| Where do contracts live and who manages changes? | Provider owns the contract repository per team conventions |
| Does the provider actually satisfy the contract? | Generated provider tests verify the implementation |
| Do consumers use the contract properly? | Consumer tests use stubs generated from the contract |

Producer-driven is especially useful when an API is a shared product. If one consumer has a very specific need, teams still must determine whether it belongs in the shared API or should be a separate endpoint/operation. Never add fields solely to make a specific test pass without understanding the impact on other consumers.

## 3. Starting from consumer needs

Before writing DSL, the provider team needs to collect a meaningful communication example. Suppose checkout needs information for product `sku-42`:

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

Consumer `checkout-consumer` uses:

```java
public record ProductDto(
        String id,
        String name,
        boolean available
) {}

public final class ProductGateway {
    private final RestClient client;

    public ProductGateway(RestClient client) {
        this.client = client;
    }

    public ProductDto findById(String id) {
        return client.get()
                .uri("/products/{id}", id)
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .body(ProductDto.class);
    }
}
```

This is a simplified example. In a real application, the client also has a base URL, timeouts, authentication, tracing, and error handling. When aligning on the contract, both teams need to answer:

1. Exactly which HTTP method, path, query parameters, and headers does the consumer send?
2. On success, which fields and data types does the consumer actually need?
3. When a product is not found, does the consumer need status 404, an error body, or another response?
4. Are any fields optional, allowed to be absent or null?
5. Which values are illustrative examples, and which values must match exactly?
6. Does the provider need to maintain compatibility with older consumer versions during transition?

Consumers must supply real examples from client code and business flows. Providers should not infer needs solely from endpoint names or internal DTOs. A field existing in an entity does not mean every consumer needs it; a field a consumer uses must not be deleted simply because the provider refactors its database.

## 4. Aligning requirements before putting contracts in the repository

A sound producer-driven workflow includes an explicit alignment step before merging contracts. Both teams can use API reviews, pull requests, design notes, or short working sessions to finalize:

| Topic | Content to align on | Example |
|---|---|---|
| Operation | Method and path | `GET /products/{id}` |
| Request | Path variable, query, headers, body | `id` is product SKU; accepts `application/json` |
| Success response | Status, content type, fields and types | 200, `id`/`name` strings, `available` boolean |
| Error response | Status and error structure | 404 when product is absent |
| Optionality | Required, optional, nullable, or absent fields | `description` may not appear |
| Matching | Exact match vs type/format match | `id` fixed per interaction; `name` is string |
| State/data | Data conditions for testing | Product `sku-42` exists |
| Evolution | Adding/removing fields, supporting old consumers | Add optional fields first, remove old fields after migration completes |

### Example of a decision requiring consumer participation

The provider proposes a response with:

```json
{
  "id": "sku-42",
  "name": "Mechanical Keyboard",
  "available": true,
  "internalWarehouseCode": "WH-09"
}
```

Checkout only needs `id`, `name`, and `available`. `internalWarehouseCode` is an internal detail unused by the consumer. The team can decide to exclude this field from the contract. Thus the contract stays focused on what the consumer depends on, avoiding accidentally turning an internal field into a long-term API commitment.

Conversely, if checkout needs to display prices, the consumer must specify requirements for `unitPrice`, numeric type, currency unit, and rounding semantics. The provider evaluates whether the current API can fulfill it, whether multiple consumers need that field, and whether adding it affects old responses.

### Definition of Ready for a contract

Before merging a contract, both sides should confirm:

- At least one sample request/response represents a real flow.
- Consumers have indicated the fields and behaviors actually used.
- Success and critical error cases are described.
- Field names, JSON types, nullability, and matchers do not conflict.
- Provider state can be prepared in tests.
- Active consumer versions have been considered when changes could break the API.

This is an adaptable team convention, not a mandatory Spring Cloud Contract annotation.

## 5. Placing contracts in the provider repository

With Spring Cloud Contract, contracts are usually stored under `src/test/resources/contracts` (exact structure depends on plugin configuration). A condensed Groovy DSL contract for the success endpoint:

```groovy
Contract.make {
    description "Return an existing product"
    name "product_by_id"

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

This contract describes one interaction: a GET request for a sample product and a JSON response with three fields. The contract name `product_by_id` helps reviewers recognize its purpose. The example uses fixed values for clarity; when variable data is needed, SCC supports matchers and distinct consumer/provider values via the DSL.

A contract for the product-not-found case can be described separately:

```groovy
Contract.make {
    description "Return not found for an unknown product"
    name "product_not_found"

    request {
        method GET()
        urlPath("/products/missing")
    }

    response {
        status NOT_FOUND()
        headers {
            contentType(applicationJson())
        }
        body(
            code: "PRODUCT_NOT_FOUND",
            message: "Product does not exist"
        )
    }
}
```

Separating success and error contracts lets the provider test both behaviors. Consumers must confirm how they handle error statuses/bodies; if a consumer does not use the message text, avoid overly strict matchers on wording that may change.

### Why keep contracts in the provider repository?

When contracts are managed alongside the provider:

- API changes and contract changes can be reviewed in the same pull request.
- The provider team takes responsibility for updating generated tests and stub artifacts.
- Git history shows when a communication commitment was added, changed, or removed.
- The provider build can produce a stub artifact tied to the exact provider/contract version.

This also carries responsibility: the provider must not unilaterally edit contracts to legitimize a change that breaks consumers. Consumers need an opportunity to review contracts before changes are accepted, especially for fields or operations already in use.

## 6. Matchers: aligning on what must match and what may vary

An overly strict contract can cause provider builds to fail over unimportant changes. An overly loose contract lets bad responses slip through.

For example, the consumer needs to know `id` is a string, not necessarily always `sku-42` in every request. SCC can use matchers to specify type or format:

```groovy
Contract.make {
    request {
        method GET()
        urlPath(regex("/products/[a-zA-Z0-9-]+"))
    }
    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            id: $(consumer(regex('[a-zA-Z0-9-]+')),
                  producer('sku-42')),
            name: $(consumer(regex('.+')),
                    producer('Mechanical Keyboard')),
            available: true
        )
    }
}
```

The DSL snippet illustrates providing rules for the consumer side (example/regex) and values used by provider tests. Exact matcher syntax and helpers can vary by Spring Cloud Contract version; check documentation for your exact plugin version before use. Do not copy complex matchers into contracts without understanding which side they apply to.

| Constraint type | When to use | Risk if chosen poorly |
|---|---|---|
| Exact value | Consumer depends on a specific value in the interaction | Brittle contract if data naturally varies |
| Data type | Consumer only needs string/number/boolean | Misses semantic changes in data |
| Regex/format | IDs, emails, or timestamps must follow a format | Overly broad regex may accept bad data |
| Optional field | Consumer accepts missing fields | May overlook required fields if poorly defined |
| Array/object structure | Consumer depends on nested structures | Shallow matchers can miss structural defects |

Both teams should review matchers with the question: **If the provider changes this value while preserving type/meaning, is the consumer affected?** If not, consider flexible matchers. If yes, specify concrete conditions.

## 7. Generating provider tests from contracts

The Spring Cloud Contract plugin reads contracts and generates test classes. Generated tests build requests per the contract, send them to the provider test target, and compare actual responses against expectations.

The provider must provide a base test class so generated tests know how to start/drive the application. Illustrative example with Spring Boot and MockMvc:

```java
@SpringBootTest
@AutoConfigureMockMvc
public abstract class BaseContractTest {
    @Autowired
    protected MockMvc mockMvc;

    @BeforeEach
    void configureContractTest() {
        RestAssuredMockMvc.mockMvc(mockMvc);
    }
}
```

The plugin can be configured so generated tests extend the appropriate base class. When tests run, the provider must prepare data per contract; preparation can use fixtures, test repositories, SQL scripts, or whichever test setup mechanism the team selects. Never let contract tests hit production data.

Overall flow:

```mermaid
flowchart TD
    A[Provider contract DSL] --> B[Spring Cloud Contract plugin]
    B --> C[Generated provider tests]
    C --> D[Run against Spring controller]
    D --> E[Jackson and HTTP response]
    E --> F{Matches contract?}
    F -->|Yes| G[Provider build passes]
    F -->|No| H[Provider build fails]
```

Generated tests provide evidence that the provider implementation satisfies the contract. If a controller changes status, JSON fields, or headers outside expectations, tests fail. Provider unit tests remaining green cannot replace generated contract tests because unit tests may only verify internal services.

## 8. Generating stubs for independent consumer development

From the same contracts, Spring Cloud Contract can generate stub mappings for consumer tests. Stubs simulate responses according to the contract, allowing `checkout-consumer` to run tests without starting a real `product-provider`.

Example consumer configuration with Stub Runner:

```java
@SpringBootTest
@AutoConfigureStubRunner(
        ids = "com.example:product-provider:+:stubs:8081",
        stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class ProductGatewayStubTest {
    // Configure ProductGateway to point to the stub server.
    // Call real client and verify consumer DTO/logic.
}
```

The coordinates `com.example:product-provider` are an example; replace with real groupId/artifactId. `LOCAL` uses stub artifacts already in the Maven local repository. In CI, remote mode and an internal repository are usually needed to download the right artifact. Do not rely on `+` or a dynamic version in release pipelines; pin stub versions so tests are repeatable and traceable.

A fixed port can be given to the stub server in examples, yet if tests run in parallel or the environment already uses that port, configure a random port and retrieve the URL/port supplied by Stub Runner. Consumer tests must call through the real HTTP client to verify request mapping, DTOs, and response handling.

### What do stub tests prove?

Stub tests prove the consumer interacts properly with the responses described by the contract. They **do not by themselves prove** the real provider implementation returns those responses. Thus both steps must run in parallel:

- Provider generated tests verify the producer's implementation.
- Consumer stub tests verify the consumer's client against the shared contract.

If provider tests are skipped, stubs can be green while the real controller has already changed JSON. If consumer tests are skipped, the provider may satisfy the contract while the consumer deserializes the DTO incorrectly or calls the wrong endpoint.

## 9. Producer-driven workflow and consumer alignment points

A complete workflow can be divided into stages:

```mermaid
sequenceDiagram
    participant C as Consumer team
    participant P as Provider team
    participant G as Git repository
    participant R as Maven repository
    C->>P: Send needs, sample request/response and required fields
    P->>C: Propose API contract
    C->>P: Review and confirm usage
    P->>G: Commit contract alongside provider code
    P->>P: Generate and run provider contract tests
    P->>R: Publish versioned stub artifact
    C->>R: Download exact stub version
    C->>C: Run consumer tests with real HTTP client
    C-->>P: Feedback on discrepancies/new needs
```

Specific steps:

1. **Consumer proposes needs:** send sample requests/responses, DTOs, and business behaviors to protect.
2. **Provider designs contract:** define endpoint, statuses, headers, bodies, optionality, and matchers.
3. **Both sides review:** verify the API satisfies the consumer and does not affect other consumers.
4. **Provider commits contract:** contracts live in the provider repository and are reviewed like code.
5. **Provider build:** generate tests, run tests against real implementation; build fails if implementation does not comply.
6. **Publish stub artifact:** attach an immutable version and push to the repository for consumers.
7. **Consumer test:** download exact stub version, call real HTTP client, and verify DTO/logic.
8. **Feedback and updates:** if the consumer needs additional behavior, both sides align on a new contract and coordinate versions/releases.

This is a collaborative loop, not a one-way process where the provider writes something and forces consumers to accept it. Consumers can reject a contract if fields are missing, statuses are wrong, or required error behaviors are absent.

## 10. Managing contract and stub versions

Because contracts are stored with the provider, stub artifact versions typically follow build/provider releases per team convention. Consumers need to know the exact stub version their tests used.

Example:

| Provider build | Contract artifact | Consumer uses | Meaning |
|---|---|---|---|
| `provider-1.4.0` | `product-provider:1.4.0:stubs` | checkout uses 1.4.0 | Stub version of contract released with provider build |
| `provider-1.4.1` | `product-provider:1.4.1:stubs` | checkout stays pinned to 1.4.0 | Consumer has not changed stub dependency yet |
| `provider-1.5.0` | `product-provider:1.5.0:stubs` | checkout upgrades to 1.5.0 after review | Consumer proactively adopts new contract |

This is an illustrative convention; organizations can version stubs independently if clear rules link contracts to providers. Crucially, never overwrite an old artifact with new content while keeping the same version, because old consumer builds will no longer be reproducible.

### Compatible and incompatible changes

| Provider-proposed change | Potential impact | How to coordinate |
|---|---|---|
| Add optional field not affecting old consumers | Usually compatible if serializer/deserializer allows | Review optionality and test consumers |
| Remove field consumers read | Breaking change | Keep field during migration or release new API version |
| Change number type to string | Can break deserialization | Align on new contract and rollout order |
| Change HTTP status 200 to 204 when consumer needs body | Consumer loses data | Align on new behavior, update consumer/provider synchronously |
| Add required query parameter | Old consumers may be rejected | Roll out in phases, initially keep optional/default |
| Change 404 error structure | Consumer error handling may break | Maintain separate error contracts and verify all affected consumers |

Producer-driven does not mean the provider can bump a major version unilaterally and delete fields still in use. Identify active consumer versions, prepare migrations, and preserve compatibility during transitions.

## 11. Integrating producer-driven contracts into CI/CD

Provider pipelines typically:

1. Check out commit and build application.
2. Generate provider tests from contract DSL.
3. Prepare fixtures/provider state per contract.
4. Run generated tests with real controllers and HTTP message converters.
5. Package the stub artifact.
6. Publish the stub to an internal Maven repository with an immutable version.

Consumer pipelines typically:

1. Select a stub version published by the provider and reviewed by the team.
2. Download the stub artifact from the repository.
3. Run consumer tests with the real HTTP client and stub server.
4. Verify requests, response mapping, and consumer logic.
5. Upgrade the stub dependency when adopting a new contract, then coordinate deployment schedules.

Overall pipeline:

```mermaid
flowchart TD
    A[Consumer requests change] --> B[Provider and consumer review]
    B --> C[Commit contract at provider]
    C --> D[Generate provider tests]
    D --> E[Provider implementation verification]
    E --> F{Pass?}
    F -->|No| G[Block build, fix implementation/contract after alignment]
    F -->|Yes| H[Package and publish stubs]
    H --> I[Consumer downloads stub version]
    I --> J[Consumer tests with real HTTP client]
    J --> K{Consumer accepts?}
    K -->|No| L[Give feedback and realign]
    K -->|Yes| M[Coordinate versions and release]
```

In multi-consumer environments, the provider must know which versions are deployed/released and check compatibility before deploying. Stub artifacts do not replace release gates: a green consumer test against a new stub does not prove the provider running in production has been updated.

If an organization combines Pact Broker with Spring Cloud Contract, it must clearly designate the source of truth for each contract and how results link together. Avoid maintaining two independently editable contracts for the same interaction without a synchronization process, as they easily produce two different API definitions.

## 12. Common pitfalls in producer-driven workflows

### Provider writes contracts without asking consumers

**Symptom:** generated provider tests are green, yet consumers cannot use the provided fields/statuses.

**Cause:** contracts reflect provider internal design rather than real consumer needs.

**Fix:** ask consumers for sample requests/responses and review fields, statuses, and error cases before merging.

### Overly strict contracts

**Symptom:** provider builds fail whenever a data value changes even though the consumer does not care about the exact value.

**Cause:** using exact values instead of type/regex matchers.

**Fix:** determine whether the consumer needs a specific value or only type/format; pick matchers accordingly.

### Overly loose contracts

**Symptom:** generated tests PASS even when the provider returns data types or structures the consumer cannot handle.

**Cause:** matchers allow too many variants without constraining required fields.

**Fix:** add proper constraints to fields and interactions the consumer actually depends on.

### Provider tests are green yet consumers still download old stubs

**Symptom:** the provider released a new contract, yet the consumer pipeline keeps getting old responses.

**Cause:** the consumer pinned an old stub version or the repository has not published the new artifact.

**Fix:** inspect resolved coordinates/versions in logs, publish artifacts with new versions, and bump dependencies after review.

### Consumer tests use stubs without calling the real client

**Symptom:** stub mappings match, yet the production client sends the wrong path/headers or fails to deserialize DTOs.

**Cause:** tests call stubs directly or use separate test DTOs/clients.

**Fix:** call the actual production gateway/HTTP client, configure base URL to Stub Runner, and assert against real DTOs.

### Publishing stubs without running generated provider tests

**Symptom:** consumer tests are green, yet the real API differs from stubs.

**Cause:** treating stubs as proof the provider satisfies the contract.

**Fix:** keep generated provider tests as a mandatory prerequisite before publishing stub artifacts.

### Deleting fields before old consumers upgrade

**Symptom:** some consumer versions break after rollout even though new consumers use the new contract.

**Cause:** the provider only checked the newest consumer or failed to maintain compatibility.

**Fix:** identify active consumer versions, preserve old fields/APIs during migration, and verify all relevant contracts.

## 13. Comprehensive hands-on exercise

Practice with `product-provider` and `checkout-consumer`:

1. Together with the consumer, define `GET /products/{id}`, the success response, and 404 error.
2. Write two Groovy DSL contracts in the provider repository: product exists and product not found.
3. Configure the Spring Cloud Contract plugin to generate tests and point to the appropriate base test class.
4. Prepare provider fixtures for each state; run generated tests through the Spring controller.
5. Package and publish the stub artifact to Maven local or a test repository.
6. Configure Stub Runner on the consumer, pin the exact stub version, and point the production HTTP client to the stub server.
7. Run consumer tests, verifying DTOs and error handling.
8. Propose adding `unitPrice`; discuss data type, currency unit, and impact on old consumers with the provider.
9. Update contracts, run provider generated tests, release a new stub version, and upgrade the consumer dependency after review.
10. Try removing `name` while the consumer still uses it; observe generated provider or consumer tests catching the issue, then design a safe migration order.

### Self-assessment questions

- Why does producer-driven not mean the provider designs the API unilaterally without consumers?
- Where are contracts stored and why does the provider manage them alongside source code?
- What two different things do generated provider tests and consumer stub tests prove?
- When should type/regex matchers be used instead of fixed values?
- Why must consumers pin stub versions rather than always downloading the latest?
- Before deleting a field, which consumer versions must the provider identify?
- If consumer tests with stubs are green while the production provider is not yet updated, what can happen?

You complete this lesson when you can describe a workflow where **the consumer states needs, the provider proposes and owns contracts, both align on content, the provider verifies its implementation, versioned stubs are published, and the consumer tests with its real client**. This workflow gives shared APIs clear ownership while ensuring changes are evaluated against the needs of applications that truly depend on them.
