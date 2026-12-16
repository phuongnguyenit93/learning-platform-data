# Overview of Pact JVM and Components of the Pact Ecosystem

## 1. What Problem Does Pact JVM Solve?

In a multi-service system, a consumer calls an API or receives messages provided by a provider. Both teams can deploy code independently. Problems arise when the provider changes an interface that the consumer is still using: changing a path, removing a field from JSON, changing a data type, changing an error code, or altering an event structure. Each service's unit tests may all pass, yet real integration still fails.

**Pact** is a tool ecosystem that supports *consumer-driven contract testing* (CDC): the consumer describes the interactions it actually needs, executes tests against consumer code with a mock provider, and then generates a **pact**—a contract document that can be verified by the provider. The provider runs an independent check against its own implementation to prove it satisfies the published interactions.

**Pact JVM** is the collection of Pact libraries and utilities for the JVM ecosystem, commonly used with Java, Kotlin, JUnit, and Spring applications. Pact JVM is not a new HTTP protocol, nor is it another name for the Pact Broker. It provides the components needed to write consumer tests, generate contracts, and run provider verification in the JVM environment.

In the `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING` module, the learning goal is to automate contract testing with Java/Spring: declaring interactions, generating pacts, verifying providers, isolating data, managing versioned contracts via the Pact Broker, and integrating with CI/CD. Spring Cloud Contract is another option in the same domain, but this lesson focuses on **Pact JVM and the role of each component in the Pact ecosystem**.

After this lesson, learners should be able to:

1. Explain the differences between Pact, Pact JVM, a Pact file, the mock server, the provider verifier, and the Pact Broker.
2. Describe the lifecycle from consumer tests to provider verification and deployment decisions.
3. Identify which parts need to be installed in a Java/Spring project and which parts are shared services or infrastructure.
4. Read an interaction and understand how provider states, matching rules, and versions participate in verification.
5. Avoid confusing a "green consumer test" result with "the real provider has been verified."

## 2. Map of the Pact Ecosystem

Pact is a multi-component ecosystem. Components serve different roles and are not necessarily installed together in the same application.

| Component | Primary Role | Where It Typically Runs | Key Inputs / Outputs |
|---|---|---|---|
| **Pact Specification** | Defines the structure and capabilities of a Pact document, interactions, and matching rules | Shared format standard across implementations | Specification version conventions and pact contents |
| **Pact JVM – Consumer DSL/Test Support** | Enables JVM consumers to describe interactions and test real client code | Consumer's test suite | Interactions, mock expectations, pact file |
| **Pact Mock Server** | Simulates the provider based on declared interactions | During consumer test execution | Requests from client; simulated responses; request matching |
| **Pact file** | Artifact describing the interactions a consumer requires from a provider | Test output, artifact store, or Broker | Consumer/provider names, requests, responses, matchers, provider states |
| **Pact JVM – Provider Verification** | Runs published interactions against the real provider in a test environment | Provider's test suite or pipeline | Pact file/Broker, provider target, verification results |
| **Provider State Handler** | Prepares data and preconditions for each interaction | Provider-side test code | Sets up state before sending requests |
| **Pact Broker** | Stores contracts, versions, branches, and verification results; supports deployment eligibility evaluation | Shared service or managed service | Pact versions, verification results, deployment/release metadata |
| **Pact Broker CLI / integration tools** | Automates publishing, compatibility checks, and release recording | Developer machine or CI/CD | Commands/workflows interacting with the Broker |
| **Pact Stub Server** | Serves responses based on an existing pact without rewriting consumer tests | Test environments, demos, or other applications' tests | Contracts as the source for mocks/stubs |
| **Pact Plugins** | Extends certain interaction types or protocols according to specification and implementation capabilities | Pact tools that support plugins | Plugin-defined matchers, transports, or content |

Package names, APIs, and support levels for a feature may differ across Pact JVM versions. When implementing, select a **compatible set of versions** across Pact JVM, the Pact specification, and the JUnit/Spring versions in use, rather than blindly copying an example from another version.

### Relationship Diagram

~~~mermaid
flowchart TD
    subgraph Consumer["Consumer: order-service"]
        C["Real HTTP client code"]
        CT["Pact JVM consumer test"]
        MS["Pact Mock Server"]
        C --> MS
        CT --> C
        CT --> MS
    end
    CT --> P["Pact file: interaction, matcher, provider state"]
    P --> B["Pact Broker: version, branch, verification"]
    subgraph Provider["Provider: inventory-service"]
        PV["Pact JVM provider verifier"]
        PS["Provider-state handlers"]
        API["Real Spring Boot API in test environment"]
        PS --> API
        PV --> PS
        PV --> API
    end
    B --> PV
    PV --> VR["Verification result"]
    VR --> B
    B --> D["CI/CD: deployment compatibility decision"]
~~~

The path from the Pact Broker to the verifier can be replaced by reading pact files directly during local experimentation. **The Broker is very useful for multiple versions and multiple teams**, though it is not a prerequisite for writing the first consumer contract test.

## 3. Foundational Concepts

### Consumer and Provider

- **Consumer** is the party that depends on an interface. For example, `order-service` calls `inventory-service` to look up stock levels.
- **Provider** is the party that provides that interface. A provider can serve multiple different consumers.
- Consumer/provider are **roles at a boundary**, not permanent labels for an entire application. `order-service` is a consumer of the inventory API, but it can also be a provider for a web application.

### Interaction and Pact

An **interaction** is an example exchange that the consumer needs, typically consisting of an expected request and its corresponding response. A **pact** is a collection of interactions between a consumer and a provider, along with metadata and necessary rules.

Suppose the consumer calls `GET /v1/inventory/SKU-42`. An interaction might require:

- Method `GET` and path `/v1/inventory/SKU-42`.
- Provider state: "SKU-42 exists and has 5 items in stock."
- Response status `200`.
- A body with `sku` as a string, `available` as a boolean matching the in-stock state, and `quantity` as an integer.

If the consumer also needs to handle a nonexistent SKU, create a separate interaction: `GET /v1/inventory/UNKNOWN` returning `404` with the agreed error code. There is no need to describe every path or every error that the consumer does not use.

### Matching Rules and Example Values

Pact lets you declare **example values** and **matching rules** (*matchers*). They are not the same thing.

| Field | Example Value | Potentially Suitable Rule | Reason |
|---|---|---|---|
| `sku` | `"SKU-42"` | String or regular expression matching the SKU format | Consumer needs a valid identifier string |
| `available` | `true` | Exact value if the interaction describes "in stock" | `false` would send the consumer down a different branch |
| `quantity` | `5` | Integer, possibly with specific business constraints | Do not accept string `"5"` if the contract requires a number |
| `requestId` | `"req-101"` | Type/format rather than a fixed value | Value may change on each request |
| `error.code` | `"SKU_NOT_FOUND"` | Exact value if the consumer branches on the code | Changing the error code can break the consumer |

Matchers that are too strict can turn tests red when the provider changes a field that does not affect the consumer. Matchers that are too loose can miss important changes. The goal is to constrain **what the consumer actually depends on**.

### Provider State

A provider state is the name of a condition that must be true before the verifier executes the interaction. For example, `"SKU-42 exists with five items"` is not an HTTP header or parameter; it is information for test setup on the provider side.

The provider needs to prepare a matching inventory record, typically in a test database or isolated fixture. If the same interaction is re-run, the state must be reproducible and must not rely on data that happens to exist randomly in a shared environment.

## 4. How Is a Pact File Generated?

Consumer tests run against the **Pact Mock Server**. The consumer's HTTP client code sends a real request to the mock server address. The tool checks whether the request matches the declared interaction and returns the sample response. Once tests succeed, the pact file is written out for the provider to use.

A simplified pact in JSON looks like this:

~~~json
{
  "consumer": { "name": "order-service" },
  "provider": { "name": "inventory-service" },
  "interactions": [
    {
      "description": "lookup an available SKU",
      "providerStates": [
        { "name": "SKU-42 exists with five items" }
      ],
      "request": {
        "method": "GET",
        "path": "/v1/inventory/SKU-42"
      },
      "response": {
        "status": 200,
        "headers": { "Content-Type": "application/json" },
        "body": {
          "sku": "SKU-42",
          "available": true,
          "quantity": 5
        }
      }
    }
  ],
  "metadata": {
    "pactSpecification": { "version": "3.0.0" }
  }
}
~~~

This is a **simplified structural example** for understanding the components, not an artifact generated from a specific project. Real pacts may contain matching rules, generators, and other metadata; exact structural details depend on the Pact specification version. Do not manually edit a pact file to make tests pass; fix the consumer test instead and let the tool generate the artifact matching the exact interactions performed by consumer code.

A pact file is not complete API documentation, does not prove every provider endpoint works, and does not replace OpenAPI. It focuses on **example interactions confirmed as necessary by the consumer**.

## 5. Consumer-Side Pact JVM: DSL, Mock Server, and JUnit

In a Java/Spring project, consumer-side tests typically use:

1. **A Pact JVM consumer dependency** compatible with the JUnit version in use.
2. **A DSL** to declare interactions, such as `PactDslWithProvider` and `PactDslJsonBody`.
3. **The Pact Mock Server**, managed within the test lifecycle.
4. **The application's real HTTP client**, such as a wrapper around `RestClient`, `WebClient`, or another client.
5. **Assertions** verifying not only that the request matches, but also that the client decodes and handles the response properly.

### Example Java Consumer Interaction

Suppose `InventoryClient` is the HTTP client that `order-service` uses in production. The code below illustrates the Pact DSL part with JUnit 5:

~~~java
@Pact(consumer = "order-service")
RequestResponsePact inventoryAvailable(PactDslWithProvider builder) {
    return builder
        .given("SKU-42 exists with five items")
        .uponReceiving("a request for inventory SKU-42")
        .path("/v1/inventory/SKU-42")
        .method("GET")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-42")
            .booleanValue("available", true)
            .integerType("quantity", 5))
        .toPact();
}
~~~

This is **the interaction declaration part**, not a full immediately runnable test file. `@Pact` and the specific DSL API require dependencies/imports matching the Pact JVM version. In JUnit 5 tests, the Pact consumer extension is typically used along with configuring the provider name; a test method must actually invoke the client using the mock server's URL:

~~~java
// Illustrates the test idea; InventoryClient is an application class.
@Test
@PactTestFor(pactMethod = "inventoryAvailable")
void readsAvailableInventory(MockServer mockServer) {
    InventoryClient client = new InventoryClient(mockServer.getUrl());

    InventoryResult result = client.lookup("SKU-42");

    assertTrue(result.available());
    assertEquals(5, result.quantity());
}
~~~

In a real JUnit 5 class, mock server initialization and pact method selection need to be configured with `@ExtendWith(PactConsumerTestExt.class)` and `@PactTestFor(providerName = "...")`, or the equivalent mechanism for the version in use. The snippet above intentionally omits the class declaration, imports, and project configuration to focus on component roles.

**Why must the real client be called?** If a test merely declares expected JSON without making an HTTP request from consumer code, it does not prove the client sends the right method/path/headers or decodes the response correctly. The Pact Mock Server must observe a request matching the interaction.

### What Do Consumer Tests Guarantee, and What Do They Not Guarantee?

Consumer tests can prove:

- The client sends requests according to the boundary agreement.
- Sample responses conforming to the contract can be read/interpreted by the client.
- Consumer handling branches are tested with meaningful data.
- The pact artifact is generated from interactions that passed testing.

Consumer tests **do not prove**:

- That the real provider currently supports the interaction.
- That the provider's real database has the right data.
- That gateway, network, authentication, and production deployment configurations are all correct.
- That the entire order–payment–shipping flow works end-to-end.

Proving that the provider fulfills the contract belongs to **provider verification**.

## 6. Provider-Side Pact JVM: Verifier and Provider State

Provider verification loads interactions from a pact file or the Pact Broker, prepares the conditions for each interaction, and then sends requests to the **provider application running in a test environment**. The verifier compares the actual results against the defined responses and matchers.

With Spring Boot and JUnit 5, an illustrative structure:

~~~java
@Provider("inventory-service")
@PactBroker
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderVerificationTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void before(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("SKU-42 exists with five items")
    void prepareAvailableSku() {
        // Prepare SKU-42 with quantity = 5 in an isolated test database.
        // Do not depend on production data or other tests.
    }
}
~~~

This is a **conceptual skeleton**: you still need to configure the Broker URL/credentials, Pact JUnit 5 dependencies and imports, Spring environment, fixtures, and versions matching the project. `@PactBroker` indicates sourcing contracts from the configured Broker; a local pilot may choose to read pact files from a directory via the corresponding annotation/configuration instead of using a Broker.

Roles in the example:

| Component | Responsibility |
|---|---|
| `@Provider("inventory-service")` | Associates the provider name with the name in the pact |
| `@PactBroker` | Specifies sourcing contracts from the configured Broker |
| `@SpringBootTest` | Starts the Spring application for real HTTP testing |
| `HttpTestTarget` | Specifies the host/port where the verifier sends requests |
| `@TestTemplate` and invocation provider | Runs selected interactions via JUnit |
| `context.verifyInteraction()` | Executes the verification for the current interaction |
| `@State(...)` | Creates the data condition required by the interaction |

If the provider changes `available` from a JSON boolean to a string, or removes the `/v1/inventory/{sku}` path, verification of the corresponding interaction may fail. However, if the provider state has not been created, or the verifier points to the wrong environment, the test can also fail. When troubleshooting failures, examine the specific diff rather than immediately altering the contract.

### Independent and Re-runnable Data

Each interaction may require a different state:

| Provider State | Data to Create | Expected Result |
|---|---|---|
| `SKU-42 exists with five items` | Stock for SKU-42 with quantity 5 | `200` and in-stock body |
| `UNKNOWN-SKU does not exist` | No record for UNKNOWN-SKU | `404` and corresponding error code |
| `SKU-EMPTY has no available quantity` | SKU exists with quantity 0 | `200` with out-of-stock status |

For Java/Spring applications, repository fixtures, dedicated test databases, or Testcontainers can be used. Data must be created/reset per interaction, avoiding shared IDs across parallel runs. A provider state name is a business condition description, **not an automatic command that makes Pact create records**: the provider team must implement the actual handler.

## 7. From Pact Files to the Pact Broker

When there is only one consumer and one provider, pact files can be exchanged locally for initial testing. However, when multiple teams release independently, several questions must be answered:

- Which consumer version produced the contract?
- Which contracts are being verified by the provider?
- Which provider version verified which contract, and what was the result?
- Which consumer version is currently deployed in staging/production?
- Is the new provider compatible with the consumers currently running?

**The Pact Broker** is a repository and coordination hub for contract data to answer those questions. The Broker does not execute provider business logic and does not replace the test runner; the verifier still makes HTTP requests and sends verification results.

### Key Objects in the Broker

| Object | Meaning | Example |
|---|---|---|
| Pacticipant | A party participating in a contract (consumer or provider) | `order-service`, `inventory-service` |
| Consumer version | Build version of the consumer | Commit SHA or immutable build identifier |
| Provider version | Build version of the provider being verified | Provider commit SHA |
| Pact content/version | Contract content between two parties; may change when consumer expectations change | Set of interactions for inventory lookup |
| Branch | Development branch of a pacticipant, helping select relevant contracts | `main`, `feature/inventory` |
| Verification result | Whether a provider version satisfies a specific pact | Pass/fail with per-interaction details |
| Environment/deployment | Where a version is recorded as deployed | `test`, `staging`, `production` |
| Compatibility matrix | Compatibility relationships aggregated from verification results | Provider vB is compatible with consumer vA |

**Do not equate the pact version with the provider version.** The consumer generates a contract from its needs; the provider verifies against its own build. One pact can be verified by multiple provider versions, and one provider version may need to verify pacts from multiple consumers.

### On Naming and Versioning

Both services must use consistent pacticipant names. If the consumer calls the provider `inventory-service` while the verifier declares `inventory-api`, the Broker may treat them as two distinct pacticipants. Results will not link properly even if endpoints and JSON are identical.

A version identifier should be tied to an immutable build, typically a commit SHA, rather than a `latest` tag overwritten for different contents. Branch, deployment, and release statuses must be published properly so deployment eligibility decisions have reliable data.

## 8. Pact Broker CLI, can-i-deploy, and Recording Deployments

The **Pact Broker CLI** and Broker APIs/integrations allow automation from pipelines without manual actions in the admin UI. Common tasks:

1. Publish the consumer's pact after consumer tests succeed.
2. Fetch relevant pacts for provider verification.
3. Publish verification results along with the provider version and branch.
4. Query the Broker on whether a version can be deployed to a target environment.
5. Record a deployment or release after actual deployment.

The `can-i-deploy` command is a **compatibility evaluation step based on pact/verification/deployment data**, not a production health check, and it does not run tests by itself. It is useful when consumer and provider deploy independently: for example, a new provider version needs to ensure it still satisfies consumers recorded as running in production.

A **conceptual** sequence of operations, not copy-paste CLI commands:

~~~text
Consumer CI:
  run unit tests
  run Pact consumer tests
  publish pact with consumer version and branch

Provider CI:
  select relevant pacts from Broker
  run verification against Spring provider
  publish verification with provider version and branch

Before deploy:
  evaluate can-i-deploy for target environment
  stop or continue based on compatibility result

After successful deploy:
  record deployed application version in environment
~~~

Flags, additional command names, and authentication methods depend on the CLI/Broker version. When applying this, consult the documentation for the deployed version. Do not invent syntax for a pipeline and assume it works across all Pact Broker versions.

### Branches, Selectors, Pending Pacts, and WIP Pacts

In systems with multiple branches, the provider should not unconditionally verify every historical pact. **Consumer version selectors** help select relevant contracts, such as contracts from the main branch or currently deployed versions. The exact selection set should follow the organization's release policy.

Some workflows support **pending pacts** and **work-in-progress (WIP) pacts** so provider teams can receive consumer changes early without necessarily blocking every build immediately. Understand that:

- Pending does not mean the contract is already compatible.
- A failed verification must still be recorded and investigated, even when pipeline policy lets the build continue.
- These features and selectors must be configured according to the capabilities of the Broker/verifier in use.
- Before releasing, compatibility requirements with relevant versions/environments must still be evaluated per agreed policy.

Do not use pending or WIP as a way to hide failures: they are tools to support change coordination flows across teams.

## 9. Webhooks, Notifications, and Contract Management Platforms

Beyond storing artifacts and verifications, the Pact Broker can integrate with CI via webhooks or equivalent triggers. For example:

- When a consumer publishes a new pact, the provider pipeline is notified to run verification.
- When a provider verification is published, pipelines or dashboards update compatibility status.
- Upon deployment, the pipeline records the version/environment so subsequent decisions have up-to-date data.

**Pactflow** is a managed service/platform associated with the Pact ecosystem. Depending on organizational needs and environment, teams may use a self-hosted Broker or a managed service; the deployment choice does not change the principles of consumer tests and provider verification.

Broker credentials are CI secrets and must not be embedded directly in test source or pact files. When using a Broker over a network, pay attention to publish permissions, verify permissions, contract read permissions, and secure pipeline access. Storing contracts does not require write access to the provider's business database.

## 10. Pact Stub Server and Differences from Pact Mock Server

Two easily confused concepts:

| Component | Purpose | Source of Interaction Description | Evidence It Produces |
|---|---|---|---|
| Mock server in consumer test | Receives requests from the real client and returns responses according to the expectation being built | Consumer Pact DSL/test | Client sends requests conforming to the pact under test |
| Stub server using an existing pact | Serves responses according to the pact as a fake dependency in other tests | Previously generated Pact file/artifact | Experimental application can work with the stub per described interactions |
| Provider verification | Sends requests to the real provider and checks against the contract | Pact file/Broker and provider state | Whether a specific provider version satisfies the pact |

A stub can help the consumer develop even before the provider is running, but **a stub does not replace provider verification**. If the provider changes its real response and no verification exists for the corresponding pact, the stub can still return stale data and keep consumer tests green. Both sides must be verified and version-matched artifacts must be used.

## 11. Pact Specification, Versions, and Plugins

The Pact Specification defines how interactions, matching rules, and corresponding capabilities are represented. The Pact ecosystem has implementations across multiple languages such as JVM, JavaScript, and others. Sharing a format allows consumer and provider to use different Pact libraries as long as they support the specification features used.

Several concepts need to be distinguished:

- **Pact JVM library version:** the dependency version in Gradle/Maven.
- **Pact Specification version:** the feature/format level used by the pact file.
- **Consumer/provider application version:** the software build being tested and deployed.
- **Contract content version:** the pact state between consumer/provider stored in the Broker.

These four version types are related but **are not a single number**. Upgrading the Pact JVM dependency does not automatically create a new consumer app version, nor does it guarantee an older provider verifier understands all new specification features.

Pact supports HTTP interactions and certain forms of message interactions; newer specification/implementation versions may support plugins to extend protocols or matching rules. However, **specific capabilities must be confirmed against the library and plugin versions in use**. Do not assume an HTTP Pact JVM example works as-is for Kafka, gRPC, or any arbitrary protocol.

### Message Contracts Are Not the Same as HTTP Contracts

For HTTP, the verifier sends a request and compares the response. For a message pact, the focus is usually on **the message produced by the provider** and **whether the consumer can handle that content/metadata**. Depending on the tool and interaction type, verification may invoke a message-producing function or use a dedicated mechanism rather than necessarily starting a real message broker.

A green message pact proves the selected interaction content matches the contract; it does not prove topic configuration, offsets, ACLs, retries, message ordering, or delivery reliability in production. Those still require separate integration and operational testing.

## 12. Pact JVM and Spring Cloud Contract: Same Goal, Different Organization

This module also uses **Spring Cloud Contract (SCC)** to generate tests and stubs in the Spring ecosystem. The two tools have similarities and differences:

| Criterion | Pact JVM / Pact Broker | Spring Cloud Contract |
|---|---|---|
| Common starting point | Consumer describes the interactions it needs | Contract DSL is typically managed with the provider or via a shared repository |
| Consumer-side tests | Real client code runs against the Pact mock server | Consumer uses stubs generated from published contracts |
| Provider-side verification | Verifier reads pacts and executes interactions against the provider | Tests generated from the contract DSL run against the provider |
| Multi-party version relationship management | Pact Broker stores pacts, verifications, branches, deployments | Typically relies on repositories and contract/stub artifact versions |
| Generated assets | Pact files, verification results | Generated provider tests and stubs |
| Primary focus | Independent consumer/provider evolution and compatibility with real consumers | Contract DSL workflow, Spring-integrated build/test/stub generation |

These are common adoption models, not absolute rules restricting a tool to a single usage pattern. The same organization may have teams using both. For any specific boundary, designate **one authoritative source of contracts** and define how teams update it to avoid two conflicting sets of expectations.

## 13. Minimal CI/CD Workflow for a Java/Spring Application

Choose the `order-service` → `inventory-service` boundary for a pilot. A complete workflow:

~~~mermaid
flowchart TD
    A["Consumer changes HTTP client"] --> B["JUnit + Pact consumer test"]
    B --> C{Tests pass?}
    C -->|No| X["Fix interaction/client"]
    C -->|Yes| D["Publish pact, version, branch"]
    D --> E["Provider fetches relevant pacts"]
    E --> F["Spring provider runs in test environment"]
    F --> G["Setup provider state"]
    G --> H["Provider verification"]
    H --> I{Verification passes?}
    I -->|No| Y["Investigate diff and coordinate changes"]
    I -->|Yes| J["Publish verification result"]
    J --> K["Check version compatibility before deploy"]
    K --> L{Allowed to deploy?}
    L -->|No| Y
    L -->|Yes| M["Deploy and record deployed version"]
~~~

Steps may appear in separate pipelines and do not have to run simultaneously. Early on, the Broker can be replaced by exchanging pact files to prove consumer/provider verification; however, with independent deployments, **version tracking and a compatibility gate** help prevent deploying a version that breaks older consumers.

### Suggested Separation of Responsibilities

| Actor | Minimum Responsibility |
|---|---|
| Consumer team | Write interactions based on real client behavior; update pacts when needs change; publish the right version |
| Provider team | Create provider states; keep provider verification stable; investigate mismatches and publish results |
| CI/CD maintainer | Configure Broker access, branches/versions, run tests, block deploys per policy, and record deployments |
| API designer | Agree on compatible changes, meaningful errors, and migration plans |

These practices do not happen automatically just by installing the Pact JVM dependency. A system with Pact tests that neither publishes versions nor verifies the provider will not capture the full benefits of contract testing for independent releases.

## 14. Running a Pilot: From Developer Machine to CI

A pilot can proceed in this sequence:

1. **Pick a small enough boundary.** For example, `GET /v1/inventory/{sku}` with one in-stock SKU and one nonexistent SKU.
2. **Choose Pact JVM and JUnit 5 dependencies.** Use versions compatible with your current Java/Spring and build tool. For Maven/Gradle, declare test dependencies using the official artifacts for that version.
3. **Write consumer tests.** Use the mock server, call the real client, assert the required handling branches, and generate the pact file.
4. **Use the local pact file to verify the provider.** Prepare provider state, run Spring Boot in the test environment, and check the actual response.
5. **Integrate the Pact Broker.** Publish the pact and verification results with identified versions/branches.
6. **Add to CI.** Run tests automatically, select relevant pacts, and add pre-deployment compatibility checks once environment data is ready.
7. **Try a breaking change on a test branch.** For example, rename `available` to `inStock` and observe verification failure; then revert or apply an agreed migration plan.
8. **Evaluate the pilot.** Measure feedback time, stability, traceability of failing interactions, and maintenance effort.

### Minimum Configuration Concerns

| Part | Example Required Configuration | Notes |
|---|---|---|
| Consumer test runtime | JUnit 5 and Pact consumer test support | Runs on JVM; mock server has test lifecycle |
| Provider runtime | Spring Boot test and Pact provider verifier | Target must point to the exact application version under test |
| Pact storage | Local pact directory or Broker | Artifacts must use consistent consumer/provider names |
| Broker credentials | Authorized secret/CI variable | Never commit tokens into source |
| Version | Immutable commit SHA or build ID | Must tie to the exact consumer/provider build |
| Provider state | Handlers, fixtures, or test database | Each interaction must be re-runnable |
| Release data | Branch and deployment environment | Key inputs for the compatibility gate |

You do not need to build full production infrastructure to write the first pact. However, to use `can-i-deploy` for real releases, contract data, verification results, and environment versions must be reliable.

## 15. Diagnosing Common Pact Failures

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Consumer test reports request mismatch | Client sends wrong method/path/header/body; interaction description is inaccurate | Inspect actual request sent by client; compare with pact DSL; do not just tweak the mock to pass |
| Pact file generated but consumer makes no HTTP call | Test only declares expectations without exercising the real client | Call the actual client in the test with the mock server URL |
| Provider cannot find pact | Wrong provider name, pact source, selector, or credentials | Align pacticipant names and check contract retrieval config |
| Provider verification returns `404` | Wrong route, context path, gateway prefix, or missing data | Verify request/target URL and provider state |
| Provider response body mismatch | Renamed field, changed type, overly strict matcher, or wrong state data | Read the diff and determine whether it is an interface change or a fixture bug |
| Flaky verification | Shared database, non-isolated state setup, race condition | Use isolated fixtures, reset state, avoid shared IDs |
| Consumer green but provider unproven | Only ran mock/stub tests | Add provider verification and publish results |
| Broker lacks data for deploy decision | Missing version/verification/deployment records or wrong selectors | Complete publishing and record environment/version |
| Build green due to pending despite failed verification | Pending/WIP policy does not block build | Re-evaluate release conditions and log failures to fix |
| Pact DSL incompatible with example | Different Pact JVM, JUnit, or specification version | Check dependencies and APIs matching the project's version |

In particular, a red verification result can come from a **real compatibility mismatch** or a **test environment issue**. Reports should preserve consumer, provider, interaction, version, actual request, and actual response to classify root causes accurately.

## 16. Limitations to Understand for Using Pact Appropriately

Pact does not replace your entire testing strategy.

- **Unit tests** continue to protect local logic, such as calculating remaining stock or rounding currency.
- **Integration tests** protect repositories, databases, message brokers, infrastructure configuration, and selected real connections.
- **Contract tests** protect interactions described at the consumer/provider boundary.
- **End-to-end tests** protect selected business journeys requiring multi-service coordination.
- **Security/performance/resilience tests** verify properties that pacts do not prove on their own, such as authorization, high load, timeouts, or recovery from network failures.

Pact can only detect breakages that the contract **actually protects**. If the consumer needs the `available` field but the pact never checks it, the provider deleting that field may go undetected. If no consumer has described an endpoint yet, Pact does not automatically generate coverage for that endpoint.

**Not every provider change should fail a pact.** If the provider adds a field the consumer does not depend on, the change is usually compatible. Contracts should avoid depending on unnecessary details so the provider retains the ability to evolve independently.

## 17. Pact JVM Pipeline Design Exercise

Suppose a company has:

- `order-service`: Java/Spring, deployed several times a week.
- `inventory-service`: Java/Spring, managed by another team, exposing `GET /v1/inventory/{sku}`.
- `mobile-api`: another consumer of the same provider.
- A shared Pact Broker and CI pipelines for each service.

Complete the exercise:

1. Identify which pacticipant is consumer/provider at each boundary.
2. Write two interactions for `order-service`: an in-stock SKU and a nonexistent SKU. State the required provider states.
3. Choose matchers for `sku`, `quantity`, `available`, and the error code based on real consumer behavior.
4. Describe where consumer Pact tests run and where provider verification runs; explain why stubs alone are insufficient.
5. Design a naming and versioning policy so the Broker can distinguish builds of `order-service`, `inventory-service`, and `mobile-api`.
6. Describe how to verify that a new `inventory-service` version remains compatible with both deployed consumers.
7. Intentionally change JSON field `available` → `inStock` on a test branch and predict the outcomes of consumer tests, provider verification, and the compatibility gate.

A good solution should clearly state **which side produces which artifact**, **which checks run against mocks**, and **which checks run against the real provider**. Additionally, state when deployments should be recorded so the Broker evaluates environments accurately.

## 18. Summary and Core Glossary

| Term | Short Takeaway |
|---|---|
| Pact JVM | Pact libraries/tools for writing and verifying contracts in the JVM ecosystem |
| Consumer contract test | Test calling real client code against a mock provider and generating a contract |
| Pact Mock Server | Simulates the provider according to interactions during consumer tests |
| Pact file | Artifact describing agreed interactions, not every provider endpoint |
| Provider state | Data condition prepared by the provider so verification is reproducible |
| Provider verification | Verifies that a real provider version satisfies the pact |
| Pact Broker | Repository storing contracts, versions, verifications, and release data |
| Pact Broker CLI | Tool automating Broker operations from CI |
| Can-I-Deploy | Compatibility query based on the contract/verification/deployment matrix |
| Pact Specification | Contract format and capabilities shared across implementations |
| Pact Plugins | Extensibility for interaction types or protocols supported by the implementation |

**Overarching mindset:** Pact JVM helps JVM teams create and verify agreements that consumers rely on; the Pact Broker helps track those agreements across versions and environments; CI/CD turns verification results into pre-deployment signals. Only by combining **consumer tests on real clients**, **provider verification with isolated data**, and **proper version management** can teams obtain reliable evidence that interface changes will not silently break integration.
