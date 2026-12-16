# Configuring Pact JVM Provider with JUnit Jupiter

Provider-side contract testing answers a specific question: **does the current version of the API-providing service actually satisfy the interactions published by its consumers?** In the Java/Spring ecosystem, Pact JVM supports running this verification with JUnit Jupiter (JUnit 5). Provider verification reads the Pact contract, builds requests for each interaction, calls the real provider in a test environment, and compares responses against consumer expectations.

Suppose `order-service` makes HTTP calls to `catalog-service` to fetch product prices. Catalog's unit tests might be green, yet renaming the `priceMinor` field, changing an HTTP status code, or altering an endpoint path can still break orders. With a Pact from order-service, catalog-side tests should automatically catch these changes **before deployment**.

This lesson focuses on configuring a Pact JVM provider with **JUnit Jupiter** in Spring Boot: dependencies, annotations, Pact sources, HTTP target, provider state, data isolation, running verification, and publishing results to Pact Broker. The examples use HTTP request–response; message contracts require a different target and message-emission mechanism.

## 1. Where Does Provider Verification Fit in the Pact Flow?

A contract testing cycle typically has three stages:

1. **Consumer test:** `order-service` runs its HTTP client against the Pact mock server, verifying the requests its client sends and the responses it consumes. The test generates a Pact file.
2. **Provider verification:** `catalog-service` reads the corresponding Pact and **calls catalog's real API** in the test environment. Each interaction must satisfy the published matching rules.
3. **Release gate:** Pact Broker stores Pact versions, verification results, and deployment information; pipelines use them to check compatibility before releasing.

```mermaid
sequenceDiagram
    participant CT as order-service consumer test
    participant BR as Pact file / Pact Broker
    participant PT as catalog-service JUnit Jupiter
    participant API as catalog-service HTTP API
    CT->>BR: Publish Pact with consumer version
    PT->>BR: Fetch Pacts to verify
    PT->>PT: Prepare provider state
    PT->>API: Replay HTTP request from Pact
    API-->>PT: Real response
    PT->>PT: Match status / headers / body
    PT->>BR: Publish verification result with provider version
```

Provider verification is **not** the provider rewriting expectations with an independent set of mocks. Expectations must come from consumer-generated contracts or an agreed Pact source. If the provider modifies Pact content on its own to match a new implementation without updating consumer needs, the compatibility guarantee is undermined.

### Key Components

| Component | Role |
|---|---|
| `@Provider` | Declares the provider name matching the name in the Pact |
| `@PactFolder` | Loads Pact files from a local directory |
| `@PactBroker` | Loads Pacts from Pact Broker |
| `@ExtendWith(PactVerificationInvocationContextProvider.class)` | Lets JUnit Jupiter create invocations for Pact interactions |
| `@TestTemplate` | Defines the test method executed for each invocation |
| `PactVerificationContext` | Holds the interaction context and executes `verifyInteraction()` |
| `HttpTestTarget` | Points verification to the running HTTP server |
| `@State` | Prepares data/conditions required by each interaction |

In many projects, these annotations appear alongside `@SpringBootTest`. Spring starts the provider; JUnit Jupiter and Pact coordinate creating verification runs; provider state ensures stable input data.

## 2. Example Contract Between order-service and catalog-service

Suppose the consumer wants the interaction:

```http
GET /api/products/KB-42 HTTP/1.1
Accept: application/json
```

When the product exists, the provider must return:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "KB-42",
  "name": "Mechanical keyboard",
  "priceMinor": 129000,
  "currency": "VND"
}
```

If the product does not exist, another interaction may require `404 Not Found`. A contract does not need to lock down every internal field; it typically constrains only the data `order-service` actually uses.

In Pact consumer tests, two interactions can have provider states:

- `product KB-42 exists`
- `product KB-99 does not exist`

A state name is a **string identifier for a test condition**, not data inside the HTTP request. The provider must supply setup logic for the corresponding state when the verifier invokes the interaction.

A condensed consumer contract DSL might look like:

```java
@Pact(consumer = "order-service", provider = "catalog-service")
public RequestResponsePact existingProduct(
        PactDslWithProvider builder) {

    return builder
        .given("product KB-42 exists")
        .uponReceiving("order-service requests KB-42")
        .path("/api/products/KB-42")
        .method("GET")
        .headers(Map.of("Accept", "application/json"))
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "KB-42")
            .stringType("name", "Mechanical keyboard")
            .integerType("priceMinor", 129000)
            .stringValue("currency", "VND"))
        .toPact();
}
```

This is an interaction definition showing the data source for provider verification, not a complete consumer test. An actual consumer test also needs the Pact JUnit extension, mock server, and a call using the consumer's real HTTP client. The provider name in `@Pact` must match the name in `@Provider` on the provider test.

## 3. Adding Pact JVM Dependencies for JUnit Jupiter

### Gradle with Spring Boot

An illustrative Gradle Groovy DSL configuration:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '<spring-boot-version>'
    id 'io.spring.dependency-management' version '<dependency-management-version>'
}

def pactJvmVersion = providers.gradleProperty('pactJvmVersion').get()

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation "au.com.dius.pact.provider:junit5:$pactJvmVersion"
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
```

`<spring-boot-version>`, `<dependency-management-version>`, and the Gradle property `pactJvmVersion` are placeholders for **versions actually compatible with the project**; they are not directly resolvable versions. If the project already has the Spring Boot plugin, just add the dependency and ensure the test task uses JUnit Platform.

Points to remember:

- Pact provider JUnit 5 uses the artifact `au.com.dius.pact.provider:junit5` across common Pact JVM 4.x releases. Pick a version compatible with your project's Java, Spring, and other dependencies.
- `spring-boot-starter-test` provides Spring testing components and JUnit Jupiter managed by Spring Boot's dependency management.
- `useJUnitPlatform()` tells Gradle to run JUnit Jupiter tests. Without it, tests using `@TestTemplate` may not be discovered or executed as expected.
- If using Maven, configure Maven Surefire/JUnit Platform appropriately instead of `useJUnitPlatform()`; the Pact verification principles stay the same.
- Do not add consumer Pact dependencies to the provider module solely to run provider verification.

You do not necessarily need the absolute latest Pact version regardless of the project. Verify version compatibility, especially when upgrading JDK, Spring Boot, or the Pact specification.

### Test and Pact File Layout

Example logical structure:

```text
catalog-service/
├── src/main/java/com/example/catalog/...
├── src/test/java/com/example/catalog/
│   └── CatalogProviderPactTest.java
├── src/test/resources/
│   └── pacts/
│       └── order-service-catalog-service.json
└── build.gradle
```

`order-service-catalog-service.json` must be a Pact generated by the consumer or produced by a controlled publish/download process. Do not edit Pacts inside the provider directory to dodge verification mismatches.

## 4. Configuring a JUnit Jupiter Provider Test Against Real HTTP

This is the foundational configuration for a Spring Boot provider capable of starting a server on a random port.

```java
package com.example.catalog;

import au.com.dius.pact.provider.junit5.HttpTestTarget;
import au.com.dius.pact.provider.junit5.PactVerificationContext;
import au.com.dius.pact.provider.junit5.PactVerificationInvocationContextProvider;
import au.com.dius.pact.provider.junitsupport.Provider;
import au.com.dius.pact.provider.junitsupport.State;
import au.com.dius.pact.provider.junitsupport.loader.PactFolder;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.TestTemplate;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@Provider("catalog-service")
@PactFolder("src/test/resources/pacts")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class CatalogProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    ProductStore productStore;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("product KB-42 exists")
    void productExists() {
        productStore.clear();
        productStore.save(
            new ProductDto("KB-42", "Mechanical keyboard", 129000L, "VND"));
    }

    @State("product KB-99 does not exist")
    void productMissing() {
        productStore.clear();
    }
}
```

The illustrative code assumes the application has `ProductStore` and `ProductDto` types with `clear()`/`save()` methods for fixtures. You can replace them with your system's repositories and test fixtures. The `LocalServerPort` import in the example corresponds to Spring Boot 3.x; other framework versions may use different packages or server-startup mechanisms.

### Purpose of Each Block

**`@Provider("catalog-service")`** binds the test's provider name to the provider name in the Pact file. If the Pact says `catalog-api` while the annotation says `catalog-service`, Pact selection and verification will not match. This name is a communication identifier, not a Spring class or repository name.

**`@PactFolder(...)`** declares a local Pact source. The `verifyPact` method is not a standard HTTP test where you write requests manually; Pact generates invocations from the loaded interactions and dispatches requests itself to compare responses.

**`@SpringBootTest(RANDOM_PORT)`** starts the application's HTTP server in the test context. Because the port is chosen at runtime, `@LocalServerPort` provides the actual port to pass to the target. Do not assume the server always runs on 8080.

**`configureTarget(...)`** connects the Pact verifier to the started HTTP endpoint. If the target points to the wrong server or base path, verification will hit the wrong place and fail even if the implementation is correct.

**`@TestTemplate` + `@ExtendWith(...)`** lets JUnit Jupiter execute interactions as separate invocations. Inside the body, `context.verifyInteraction()` triggers verification for the current interaction. If you omit this call, the test method no longer performs verification as intended.

**`@State`** tells Pact how to set up data for the condition stated in the contract. These are not production endpoints and must not be called by consumers in business flows.

### Why Call Real HTTP?

If a test only invokes a Java service method directly, it can bypass:

- Spring MVC mappings and path/HTTP methods;
- JSON converters and Jackson annotations;
- HTTP statuses and response headers;
- validation, filters, and security configuration.

Provider verification is designed to test interactions at the interface the consumer sees. For REST providers, configuring the target to point to the Spring Boot server tests communication at the HTTP boundary. Additional integration/service tests remain necessary for business logic and infrastructure.

## 5. Ensuring Reliable Provider State

### Provider State Is a Precondition

For state `product KB-42 exists`, Pact needs the provider to have product `KB-42` **before** sending `GET /api/products/KB-42`. The provider state callback is where that condition is prepared, such as creating a test record.

For state `product KB-99 does not exist`, ensure product `KB-99` does not exist. If test data is shared, calling `deleteById("KB-99")` alone may not suffice when relations or caches remain; use a clear data-isolation strategy.

A production-like implementation may use a JPA repository instead of `ProductStore`:

```java
@State("product KB-42 exists")
void productExists() {
    productRepository.deleteAll();

    productRepository.save(
        new ProductEntity(
            "KB-42",
            "Mechanical keyboard",
            129000L,
            "VND"
        )
    );
}
```

This example assumes the entity and repository support those operations; in real projects, replace full-table deletes with a **dedicated test database/schema** or safely scoped fixtures. Never run these data-deletion operations against a production database or a shared environment with real data.

### What to Avoid During State Setup

- Depending on records left over from a previous test run.
- Using random IDs in setup while the Pact request hardcodes another ID.
- Assuming interactions always execute in a fixed order.
- Sharing a mutable in-memory store across parallel tests without locking or safe resetting.
- Running setup inside a test transaction and letting that transaction roll back before the real HTTP request is processed on another thread. The provider may fail to see the prepared data.
- Annotating `@State` with a name that differs from the Pact's `given(...)` string.
- Preparing state by mocking the entire HTTP controller and then claiming the real API was verified.

When testing Spring through a server running on a random port, requests usually run on an HTTP thread separate from the JUnit thread. Therefore, data setup and transaction boundaries must ensure the HTTP request can read the fixture. Using test data visible to the request's transaction and cleaning up after the interaction or via explicit resets is easier to control.

### Parameterized State

Some contracts have provider states with parameters, such as `product exists` with `sku=KB-42`. Pact JVM supports parameter representations and bindings depending on the version. When using them, check your library version's map/parameter conventions rather than hardcoding many nearly identical states.

For foundational learning, explicit states per branch make the link from consumer interaction to provider data clear.

## 6. Running Verification with Local Pact Files

Start from a Pact file generated by consumer tests, e.g., `order-service-catalog-service.json`. Place the file in the directory pointed to by `@PactFolder`.

Steps when running the JUnit test:

1. JUnit Jupiter discovers `CatalogProviderPactTest`.
2. The Pact extension reads interactions from the Pact folder.
3. For interactions with provider state, Pact calls the matching `@State` callback.
4. Pact sends the real request to `HttpTestTarget`.
5. Pact matches HTTP status, headers, and body against matching rules.
6. Each interaction is reported as passed or failed in test results.

An example Gradle command running only this test class:

```bash
./gradlew test --tests "com.example.catalog.CatalogProviderPactTest" -PpactJvmVersion=YOUR_COMPATIBLE_VERSION
```

`YOUR_COMPATIBLE_VERSION` must be replaced with a compatible Pact JVM version; this is an example command for a project using the Gradle wrapper, not a command executed within this lesson.

If the provider currently returns:

```json
{
  "sku": "KB-42",
  "name": "Mechanical keyboard",
  "price": 129000,
  "currency": "VND"
}
```

while the Pact requires `priceMinor`, the interaction may fail during body matching. This error typically reports a missing or mismatched field/property. The right resolution is to confirm consumer expectations and fix the API or coordinate a contract upgrade, rather than editing the Pact file yourself to drop the field.

### Avoiding "Green Tests with Zero Pacts Verified"

A pipeline can look green when tests are skipped, the class is not selected, the Pact folder is empty, or Broker selectors return no interactions to verify. Therefore, beyond the exit code, observe the actual number of interactions executed and confirm the Pact source is correct.

Operational checks:

- The JUnit report lists provider verification invocations.
- The Pact source contains the right provider and consumer versions to test.
- No interactions are silently skipped due to mismatched provider/state names.
- The pipeline has rules to detect missing required contracts, depending on release strategy.

**Having no verification failures does not mean you have verification evidence**, if zero interactions actually ran.

## 7. Moving from Local Pacts to Pact Broker

### Why Use a Broker?

Copying Pact files into the provider repository works for small examples or experimentation. When multiple consumers use a provider and deploy independently, a Broker prevents verifying against stale files:

- Consumers publish Pacts with their version/branch.
- The provider fetches the Pacts it currently needs to support.
- The provider publishes verification results with its build/commit version.
- The pipeline evaluates compatibility before deployment (e.g., `can-i-deploy`).
- After deployment, the pipeline records deployed versions so subsequent checks have accurate data.

### Swapping the Pact Source Annotation

In the test class, keep `@Provider("catalog-service")` and the JUnit/HTTP target parts, but swap the local file source:

```java
import au.com.dius.pact.provider.junitsupport.loader.PactBroker;

@Provider("catalog-service")
@PactBroker
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class CatalogProviderPactTest {
    // HttpTestTarget, @TestTemplate, and @State configured as in the previous example.
}
```

This snippet illustrates where to swap the annotation; it is **not a standalone runnable class** without the remaining parts. Each test class should use the Pact source matching its purpose: `@PactFolder` when working with local files, `@PactBroker` when reading from the Broker. Avoid using both sources unintentionally, as that can verify duplicate or wrong Pacts.

Connecting to the Broker typically uses URLs, authentication info, and verifier properties provided by the CI environment. Configuration names supported by Pact JVM can vary by version; common properties in Pact JVM 4.x releases include:

| Common configuration | Purpose |
|---|---|
| `pactbroker.url` | Broker address |
| `pactbroker.auth.token` | Broker access token |
| `pact.provider.version` | Provider version being verified |
| `pact.verifier.publishResults` | Enables publishing verification results |
| Consumer selectors | Selects Pacts from consumers/branches/versions to support |

These properties are passed to the **JVM running the tests**. Setting `-D...` on the Gradle launcher process may not forward straight to the `Test` task JVM unless the build forwards it. In Gradle, configure them explicitly via `systemProperty`:

```groovy
tasks.named('test', Test) {
    useJUnitPlatform()

    if (System.getenv('PACT_BROKER_URL')) {
        systemProperty 'pactbroker.url', System.getenv('PACT_BROKER_URL')
    }
    if (System.getenv('PACT_BROKER_TOKEN')) {
        systemProperty 'pactbroker.auth.token', System.getenv('PACT_BROKER_TOKEN')
    }
    if (System.getenv('GIT_COMMIT_SHA')) {
        systemProperty 'pact.provider.version', System.getenv('GIT_COMMIT_SHA')
    }

    systemProperty 'pact.verifier.publishResults',
        (System.getenv('CI') != null).toString()
}
```

This configuration illustrates a project using the common property names mentioned above. Check against your chosen Pact JVM version, how `@PactBroker` receives configuration, and CI security policies. Tokens should only be supplied via a secret manager/CI environment, never committed to the repository or logged.

A major risk is **selecting the wrong set of Pacts**. If the verifier only fetches Pacts from the latest branch, an older consumer running in production may go unverified. Conversely, fetching all Pacts from every experimental branch can cause irrelevant failures. Choose consumer version selectors according to your deployment strategy, such as versions running in target environments plus releasable branches, using syntax matching your Pact version.

### Publishing Results vs. can-i-deploy

`@PactBroker` only identifies the Pact source; provider tests must actually execute interactions and **publish** verification results with an appropriate provider version. The `can-i-deploy` command then uses that stored information to decide whether a version combination is compatible. These are two separate stages:

```mermaid
flowchart LR
    C["Consumer pact published"]
    P["Provider verification"]
    R["Verification result by version"]
    G{"can-i-deploy?"}
    D["Deploy"]
    X["Fix compatibility issue"]
    C --> P --> R --> G
    G -->|"Compatible"| D
    G -->|"Incompatible or unknown"| X
```

If a consumer publishes a new Pact and the provider has not verified it yet, the Broker may lack evidence to allow deployment. If verification fails, the provider must fix its behavior or coordinate a controlled contract change.

## 8. Testing Response Branches, Not Just the Happy Path

An HTTP provider must verify each interaction consumers actually use. For example:

| Provider state | Request | Response contract | Meaning |
|---|---|---|---|
| `product KB-42 exists` | `GET /api/products/KB-42` | `200` with `sku`, `name`, `priceMinor`, `currency` | Consumer reads product successfully |
| `product KB-99 does not exist` | `GET /api/products/KB-99` | `404` with agreed error structure | Consumer handles not found |
| `product KB-42 is unavailable` | `GET /api/products/KB-42` | `200` with `available=false` if contract includes this field | Consumer prevents ordering |
| `request is unauthorized` | `GET /api/products/KB-42` without token | `401` if consumer depends on this branch | Consumer handles authentication |

Corresponding interactions must be published by consumers. Provider tests cannot fabricate evidence for scenarios absent from the Pacts they receive. Thus, contract coverage reflects **consumer demand**, and does not automatically equal coverage of every provider feature.

### Matching Rules Are Not a Full DTO Snapshot

An interaction requiring numeric `priceMinor` can accept changing values if the Pact declares a type matcher. An additional response field that the consumer does not use is also generally allowed by Pact, enabling APIs to evolve without breaking consumers.

However, watch out for two things:

- A numeric type matcher does not prove the amount is non-negative or in the right currency unit; business rules must have appropriate tests.
- Omitting a field from the expected Pact response generally does not require the provider **to omit that field**. If "the field must not appear" is a security/API rule, add a provider-side test inspecting the actual JSON.

## 9. Handling Authentication, Headers, and Base Paths

Real providers rarely have only public endpoints. Pact requests may contain auth tokens, tenant IDs, or business headers. Provider verification must send requests matching the contract and set up verifiable test conditions.

Common options:

1. Use valid test tokens and security configuration representative of the real runtime environment.
2. Set up the user/tenant via provider state or a safe test fixture.
3. When needed, configure Pact's target request filter/hook to inject test-environment credentials without hardcoding secrets in the Pact file.

The goal is to verify provider behavior at the HTTP boundary; if you completely disable security filters to make tests green, recognize that production authentication/authorization constraints are not tested by that verification.

For APIs with a `context-path` or gateway base path, `HttpTestTarget` must point to the exact address described by requests in the Pact. If the Pact path is already `/api/products/KB-42`, do not arbitrarily prepend `/api` a second time; avoid `404` errors caused by duplicating prefixes or targeting the wrong service.

If production has a gateway that rewrites headers or paths, determine **which boundary** the contract applies to: direct service-to-service or consumer through the gateway. The test target must reflect the boundary being protected.

## 10. Common Configuration Errors and How to Read Signals

| Symptom | Possible cause | What to check |
|---|---|---|
| Tests do not run | Missing JUnit Platform, class not discovered, missing `@TestTemplate`/extension | Gradle `useJUnitPlatform()`, annotations, test report |
| Zero interactions | Empty Pact folder, provider name mismatch, Broker selector returns no Pacts | Pact source, `@Provider`, version selectors |
| `Connection refused` | HTTP target wrong host/port or Spring server not started | `@SpringBootTest`, `@LocalServerPort`, `HttpTestTarget` |
| `404` on all interactions | Wrong path, context path, route, or target hits wrong app | Spring mappings and actual base path |
| "No state change handler" or state error | `given` string does not match `@State`, callback not found | State name, method location, package/annotations |
| Wrong response body | Jackson serialization, field name/type/status does not match Pact | Actual HTTP JSON and matching rules |
| Unexpected `401/403` | Auth/headers not set up per contract or blocked by security | Test credentials, filters, policies |
| Intermittent pass/fail | Unisolated test data, race condition, transaction, or cache | Provider state, fixture cleanup, parallelism |
| Broker publish failed | Missing token/permissions, wrong URL, missing provider version | CI config and Broker connectivity |
| Pipeline green but no Broker results | Publishing disabled, missing build/version metadata, or zero interactions ran | Test report and Broker verification results |

### Example of Analyzing a Failure

Consumer Pact requires:

```json
{
  "sku": "KB-42",
  "priceMinor": 129000,
  "currency": "VND"
}
```

Provider changes its serializer and returns:

```json
{
  "sku": "KB-42",
  "price": {
    "amount": 129000,
    "currency": "VND"
  }
}
```

If Pact verification reports `priceMinor` missing, this can be a **breaking change** for order-service even if provider unit tests remain green. The proper fix is usually to preserve a compatible response for current consumers during a transition period or upgrade consumers under a verified versioning plan. Do not edit the Pact just to match the new response if the consumer cannot handle it yet.

### When Testing Provider State with a Real Database

Suppose `productExists()` writes data into a test H2/PostgreSQL database, while the HTTP handler runs in a different transaction. If the newly created data is uncommitted, the request can return `404`. In that case, the bug is in fixture design, not necessarily the API contract. Ensure state setup finishes and becomes visible before the verification request arrives.

If tests run in parallel against the same DB/schema, each state needs isolated data scope and proper cleanup. Using the same fixed SKU across parallel tests can cause race conditions. Depending on strategy, you can run sequentially, use committed transactions, namespace test data, or use isolated container databases.

## 11. Scaling to Multiple Consumers and Multiple Versions

One `catalog-service` provider may serve:

- `order-service` needing price and currency;
- `recommendation-service` needing category and product status;
- `search-service` needing SKU and title.

Each consumer should describe only the API parts it actually uses. Provider verification fetches the relevant Pacts and verifies those requirements, avoiding locking the entire response into one rigid shared snapshot.

Risks when releasing independently:

- Provider removes an old field while an older consumer is still running.
- Provider verification only selects Pacts from the main branch, missing consumer versions deployed in other environments.
- A consumer has not published its pact or is missing from selectors, leaving no compatibility evidence.
- Pact Broker has a green result for a previous provider version, while the build about to deploy is a new unverified version.

A reliable release model requires:

1. Consumer contract tests generate/publish Pacts with consumer versions.
2. Provider verification runs against the matching build code and publishes results with the provider version.
3. The pipeline selects appropriate Pacts by consumer version/environment.
4. Before deployment, run a compatibility gate for the version combination to deploy.
5. After deployment, record deployed versions so future decisions are accurate.

JUnit Jupiter provider tests are the **behavior verification stage** in this workflow; Pact Broker acts as the **source of versioned evidence**, while CI/CD policies decide **when deployment is allowed**.

## 12. Distinguishing Pact Provider Tests from Spring Cloud Contract

Both Pact and Spring Cloud Contract can be used in the Java/Spring ecosystem, but they organize contract sources differently.

| Aspect | Pact provider + JUnit Jupiter | Spring Cloud Contract |
|---|---|---|
| Expectation source | Consumer-generated Pacts, stored locally or in Broker | Contracts typically stored and maintained in the provider repository |
| Provider check | JUnit Jupiter Pact verifier replays interactions from Pact | Build plugin typically generates provider tests from contract DSL |
| Consumer support environment | Pact mock server in consumer tests | Stub artifacts generated from contracts, usable with Stub Runner |
| Compatibility tracking | Pact Broker with verification results and version records | Depends on contract/stub versioning and project CI policy |
| How it scales | Add Pacts from multiple consumers and corresponding states | Add contracts and generated tests/stubs from provider-managed sources |

Both tools aim to reduce integration bugs, yet a JUnit Jupiter Pact provider test **does not automatically generate Spring Cloud Contract stubs**, and generating Spring Cloud Contract stubs **does not automatically publish Pact verification results**. Choose a workflow matching API ownership, release cadence, and your team's stack; avoid maintaining two out-of-sync contract sources for the same interaction.

## 13. Pre-CI/CD Integration Configuration Checklist

- [ ] Provider module has `au.com.dius.pact.provider:junit5` compatible with Java, Spring Boot, and JUnit Jupiter.
- [ ] Gradle `test` task enables `useJUnitPlatform()`, or Maven uses the appropriate JUnit Platform configuration.
- [ ] Test class has `@Provider` matching the name in the Pact.
- [ ] Either `@PactFolder` or `@PactBroker` is chosen properly, and the source actually supplies the Pacts used.
- [ ] `@TestTemplate`, `@ExtendWith(PactVerificationInvocationContextProvider.class)`, and `context.verifyInteraction()` are present.
- [ ] `PactVerificationContext` points to `HttpTestTarget` with the right host, port, and base path.
- [ ] Every provider state in the Pact has a `@State` handler or corresponding state mechanism configured.
- [ ] Fixtures have deterministic data, are isolated, and are visible to real HTTP requests.
- [ ] Key responses (`200`, `404`, auth/error...) have interactions if consumers depend on them.
- [ ] Test reports confirm Pact interactions actually ran, not just a green exit code.
- [ ] When using Broker: token/URL are supplied securely, selectors pick the right consumer versions, and verification results carry the right provider version.
- [ ] CI/CD checks compatibility before deployment and records deployed versions afterward.

## 14. Reasoning Exercises

**Scenario A.** The consumer Pact has state `product KB-42 exists`. The provider test configured `HttpTestTarget` with the right port, yet reports "provider state handler not found."

**Analysis:** The port does not satisfy state requirements. Declare `@State("product KB-42 exists")` with the exact name and ensure the verifier discovers the handler. If setup logic lives in a separate helper class, register the appropriate state-handler mechanism for your Pact JVM version.

**Scenario B.** Local tests pass with a week-old Pact file; the consumer changed the contract in the Broker and the provider has not verified the new Pact.

**Analysis:** Local results only prove compatibility with the old Pact. The provider pipeline must fetch the new Pact relevant to target consumer versions, run verification, and publish results tied to the build about to deploy.

**Scenario C.** Provider state creates a record via a repository, yet the HTTP test intermittently returns `404`, failing only on CI.

**Analysis:** Check transactions/commits, setup order, caches, shared DBs, and parallelism. Provider state must prepare data visible to the HTTP server; do not use an uncommitted/rolled-back test transaction and expect another HTTP thread to read the record.

**Scenario D.** JUnit displays 0 interactions, yet the pipeline reports success.

**Analysis:** This is a gap in the testing workflow. Review `@PactFolder`/Broker selectors, provider name, Pact source, JUnit test discovery, and require the pipeline to verify that expected interactions actually executed.

**Scenario E.** The provider adds a `promotionCode` field to the response. The Pact does not require this field; verification stays green.

**Analysis:** This generally aligns with Pact's principle of checking only what consumers rely on. Extra response fields are typically tolerated, though if the new field affects strict consumer deserialization or introduces unusual business semantics, add appropriate supplemental tests.

## Conclusion

Configuring Pact JVM provider with JUnit Jupiter revolves around a clear chain: **load consumer Pacts → prepare provider state → point the HTTP target to the Spring Boot provider → call `verifyInteraction()` → record versioned results**. The `@Provider`, `@PactFolder` or `@PactBroker`, `@TestTemplate`, `@ExtendWith`, and `@State` annotations each handle a distinct link in that chain.

Provider verification is valuable when it genuinely runs against the implementation at the HTTP boundary, with isolated data and the right Pacts for supported consumers. Integrated with Pact Broker and CI/CD, those results become evidence to catch breaking changes before incompatible service versions are deployed together.
