# Executing Each Interaction with verifyInteraction

## 1. Why Must the Provider Verify Each Interaction?

A Pact consumer test generates a contract from requests the consumer code actually sends and sample responses it needs to handle. The consumer can pass against the Pact Mock Server, yet that result **does not prove the real provider returns compatible responses**. To close the contract testing loop, the provider must take each interaction in the pact and verify it against the implementation under test.

In Pact JVM with JUnit 5, the call:

~~~java
context.verifyInteraction();
~~~

is usually the central execution point of **provider verification**. Here `context` is a `PactVerificationContext` supplied by Pact for one run of a JUnit test template. When this method is called, the verifier executes the selected interaction against the provider target and compares the result against the contract.

Key point: **one Java method can verify multiple interactions**, because JUnit 5 `@TestTemplate` is expanded by Pact into separate invocations. You do not have to write one `@Test` per URL or manually loop over the pact JSON.

For example, `order-service` consumes the stock API of `inventory-service`:

- Interaction A: `GET /v1/inventory/SKU-42`, SKU in stock, expecting `200` and JSON with data.
- Interaction B: `GET /v1/inventory/UNKNOWN-SKU`, SKU does not exist, expecting `404` and error code `SKU_NOT_FOUND`.
- Interaction C: `GET /v1/inventory/SKU-EMPTY`, SKU exists but out of stock, expecting `200` and `available=false`.

If the pact has three selected interactions, JUnit/Pact typically creates **three test template runs**, each with its corresponding interaction, provider state, and matching result.

In module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`, this lesson focuses on Java/Spring and Pact JVM provider verification; knowledge of Pact Broker, contract version management, isolated test data, and CI/CD is used to explain how to operate that verification reliably. This is a lesson in the **Pact provider** chapter, not an article about every integration testing method.

## 2. Role of Each Component in the Verification Flow

Before writing code, understand the participating objects:

| Component | Role in provider verification | Example |
|---|---|---|
| **Pact file** | Set of interactions described by consumers | Requests/responses of `order-service` with `inventory-service` |
| **Pact source** | Where the verifier obtains contracts | Test folder or Pact Broker |
| **`@Provider`** | Provider-side pacticipant identifier | `inventory-service` |
| **`@TestTemplate`** | Point allowing JUnit to create multiple runs from a single test method | `verifyPactInteraction(...)` |
| **`PactVerificationInvocationContextProvider`** | JUnit extension supplying invocations corresponding to interactions | Interactions A, B, C |
| **`PactVerificationContext`** | Context of the interaction being verified; holds target and needed state | `context` of each run |
| **`HttpTestTarget`** | Specifies the provider HTTP target the verifier must call | `localhost` and Spring Boot test port |
| **`@State`** | Prepares data conditions for an interaction | SKU-42 exists with quantity 5 |
| **`verifyInteraction()`** | Executes verification for the selected interaction | Sends request, compares response |
| **Matching rules** | Rules used to compare actual response against contract | Field `quantity` is an integer |
| **Verification result** | Evidence of whether the interaction is accepted | Pass or mismatch details |

Responsibility diagram:

~~~mermaid
flowchart TD
    A["Pact file or Pact Broker"] --> B["Pact JVM JUnit 5 provider extension"]
    B --> C["Select interaction for an invocation"]
    C --> D["JUnit @BeforeEach: configure HttpTestTarget"]
    D --> E["Provider state: create preconditions"]
    E --> F["context.verifyInteraction()"]
    F --> G["Send HTTP request to Spring Boot provider"]
    G --> H["Receive actual HTTP response"]
    H --> I["Compare against pact matching rules"]
    I --> J{"Compatible?"}
    J -->|Yes| K["Invocation PASS"]
    J -->|No| L["Invocation FAIL + mismatch"]
~~~

The diagram shows the **logical** sequence: target and state must be ready before the request is verified. Specific callbacks and lifecycle hooks may be orchestrated by Pact/JUnit at different moments depending on version. Do not assume test code should manually call each `@State` handler before `verifyInteraction()`.

## 3. Distinguishing Consumer Pact Tests from Provider Pact Tests

Consumer tests typically use the Pact Mock Server:

~~~text
order-service HTTP client
          |
          v
   Pact Mock Server
          |
          +-- Matches request consumer sends
          +-- Returns sample response
          +-- Generates pact file
~~~

Provider verification runs in the opposite direction:

~~~text
Pact file / Pact Broker
          |
          v
  Pact JVM verifier
          |
          +-- Select interaction
          +-- Prepare provider state
          +-- Send HTTP request per example
          v
  real inventory-service
          |
          v
  Actual response matched against pact
~~~

| Criterion | Consumer test | Provider verification |
|---|---|---|
| Real target executed | Consumer client code | Provider application |
| Main simulated part | Provider via Pact Mock Server | Does not mock provider responses |
| Interaction description source | Consumer-authored Pact DSL | Generated and shared Pact |
| Goal | Client sends requests/reads responses properly | Provider satisfies interactions consumers need |
| Role of `verifyInteraction()` | Not used in typical consumer tests | Executes provider-side interaction verification |
| Evidence produced | Passing consumer test and pact artifact | Provider verification result for each interaction |

A common methodological mistake is seeing green consumer tests and claiming the provider is "verified." Only by running verification against **a specific provider version** does the team gain evidence that real responses satisfy the pact.

## 4. Visualizing a Pact with Multiple Interactions

A pact between `order-service` and `inventory-service` can contain distinct interactions:

~~~json
{
  "consumer": {"name": "order-service"},
  "provider": {"name": "inventory-service"},
  "interactions": [
    {
      "description": "inventory is available",
      "providerStates": [
        {"name": "SKU-42 exists with five units"}
      ],
      "request": {
        "method": "GET",
        "path": "/v1/inventory/SKU-42"
      },
      "response": {
        "status": 200,
        "body": {
          "sku": "SKU-42",
          "available": true,
          "quantity": 5
        }
      }
    },
    {
      "description": "inventory SKU is not found",
      "providerStates": [
        {"name": "UNKNOWN-SKU does not exist"}
      ],
      "request": {
        "method": "GET",
        "path": "/v1/inventory/UNKNOWN-SKU"
      },
      "response": {
        "status": 404,
        "body": {
          "code": "SKU_NOT_FOUND"
        }
      }
    }
  ],
  "metadata": {
    "pactSpecification": {"version": "3.0.0"}
  }
}
~~~

This is a **simplified JSON example** for reading structure, not a contract generated from a real project. Actual Pact artifacts may contain headers, matching rules, generators, and other metadata depending on specification version. Do not hand-edit Pact JSON to "adjust" verification outcomes; consumer tests are where expectations consumers rely on are defined.

With the two interactions above, the verifier must:

1. Prepare `SKU-42` with the right quantity and execute "inventory is available."
2. Ensure `UNKNOWN-SKU` does not exist and execute "inventory SKU is not found."
3. Report results separately for each interaction.

If the first interaction succeeds while the second returns `200` instead of `404`, the overall provider verification run still fails, even though one interaction passed.

## 5. JUnit 5 Skeleton: Calling `verifyInteraction()` in the Right Place

Spring Boot example with Pact JVM/JUnit 5 using a local pact folder to illustrate structure:

~~~java
@Provider("inventory-service")
@PactFolder("pacts")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderContractTest {

    @LocalServerPort
    int port;

    @Autowired
    InventoryTestFixture fixture;

    @BeforeEach
    void beforeEach(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("SKU-42 exists with five units")
    void availableSku() {
        fixture.resetInventory();
        fixture.putSku("SKU-42", 5);
    }

    @State("UNKNOWN-SKU does not exist")
    void missingSku() {
        fixture.resetInventory();
        fixture.deleteSku("UNKNOWN-SKU");
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPactInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

The snippet above is an **illustrative skeleton**. When implementing, add imports and dependencies compatible with your Pact JVM, JUnit 5, and Spring Boot versions. `InventoryTestFixture` and its methods must be implemented by the project itself; it is not a Pact-supplied class. If the test uses `@PactFolder("pacts")`, place pact files in the test-resource directory matching your library's configuration.

**Block-by-block explanation:**

- `@Provider("inventory-service")`: provider name must match the name in the pact; not the Spring controller class name.
- `@PactFolder("pacts")`: local Pact source for the example; if using a Broker, configure the Pact Broker source instead and avoid conflicting configs.
- `@SpringBootTest(...RANDOM_PORT)`: starts a real Spring Boot HTTP server during tests, avoiding fixed port reliance.
- `@LocalServerPort`: receives the actual port chosen by Spring Boot.
- `@BeforeEach`: configures the HTTP target on the invocation context.
- `@State(...)`: prepares fixtures matching provider state names published by consumers.
- `@TestTemplate` and `PactVerificationInvocationContextProvider`: lets Pact/JUnit supply invocations for selected interactions.
- `context.verifyInteraction()`: instructs the verifier to execute the interaction bound to the context.

The crux is not the length of the test class, but **the proper coordination of test template, context, provider target, and provider state**.

### Why Is `@TestTemplate` Not the Same as `@Test`?

A standard JUnit `@Test` represents a single test execution defined by the method. In contrast, `@TestTemplate` allows an extension to register multiple *invocation contexts*. Pact JVM uses this mechanism to create calls for interactions in the selected Pact source.

For example, the same Java method:

~~~java
@TestTemplate
@ExtendWith(PactVerificationInvocationContextProvider.class)
void verifyPactInteraction(PactVerificationContext context) {
    context.verifyInteraction();
}
~~~

can appear in the test report multiple times, each attached to a different interaction description. **You do not need to duplicate test methods** into `verifyAvailableInventory()`, `verifyMissingSku()`, etc., just because more provider states are added.

If `@TestTemplate` is accidentally replaced with `@Test`, Pact loses the mechanism to supply per-interaction invocations as designed above, which can lead to missing contexts or failing to run the contract suite properly.

## 6. What Does `PactVerificationContext` Hold and Do?

`PactVerificationContext` is Pact's object supporting the execution of a specific interaction in JUnit 5. Think of it as linking:

- The current interaction selected by the extension from the Pact source.
- The provider target that will receive the request.
- Information and callbacks needed for verification, including provider state.
- The call that triggers response matching: `verifyInteraction()`.

Test authors generally **do not instantiate `new PactVerificationContext` themselves**. The context is passed into the method by the corresponding extension/parameter-resolution mechanism.

### Why Configure the Target in `@BeforeEach`?

Provider tests use a random HTTP port. On each JUnit run, convert that port into a target:

~~~java
@BeforeEach
void beforeEach(PactVerificationContext context) {
    context.setTarget(new HttpTestTarget("localhost", port));
}
~~~

Without configuring the right HTTP target, the verifier may connect to the wrong host/port, hit an old running service, or fail to find a destination. A response comparison is meaningful only when it comes from **the exact provider build** under test.

In test suites containing other JUnit methods that do not use the Pact template, review lifecycle hooks and context injection so you do not assume every test has a `PactVerificationContext`. Some setups guard against a null context or isolate Pact verification into its own class. Follow the guidance of your Pact JVM version rather than overapplying `@BeforeEach` across unrelated suites.

### Does `verifyInteraction()` Need `assertEquals` Around It?

Usually **no**. The verifier checks the interaction against pact rules and throws an error on mismatch. The test method should let that error propagate to JUnit:

~~~java
@TestTemplate
@ExtendWith(PactVerificationInvocationContextProvider.class)
void verifyPactInteraction(PactVerificationContext context) {
    context.verifyInteraction();
}
~~~

Never do:

~~~java
// Anti-pattern: swallows verification errors; do not do this.
try {
    context.verifyInteraction();
} catch (Exception ignored) {
    // Nothing here: JUnit may falsely report PASS.
}
~~~

If catching an exception to add logs, you must **rethrow the error** after adding context. Do not arbitrarily alter results or downgrade a mismatch into a warning when the goal is compatibility checking.

## 7. How Does One Invocation of `verifyInteraction()` Proceed?

Consider interaction "inventory is available." Functionally, one invocation must ensure:

| Step | Action | Evidence to observe |
|---|---|---|
| 1. Select interaction | Extension links the JUnit invocation to the current interaction | Consumer/provider/interaction name in report |
| 2. Locate provider | `HttpTestTarget` holds host and port of Spring Boot under test | Actual URL request is sent to |
| 3. Prepare state | Pact calls the `@State` handler with matching name | Fixture has SKU-42 with quantity 5 |
| 4. Build request | Verifier uses example request and contract metadata | `GET /v1/inventory/SKU-42` |
| 5. Send request | HTTP request enters real controller/filters/provider | Request is processed by the application |
| 6. Receive response | Provider returns status, headers, and body | `200`, inventory JSON |
| 7. Match | Verifier applies expectations and matching rules | Agreed status, structure/types/values |
| 8. Report result | JUnit receives pass/fail; Broker publishing can upload result | Interaction PASS or specific mismatch |

The steps above describe the logical process; internal callback orchestration may vary by implementation. What test authors must ensure is **the right pact source, right target, ready state, and `verifyInteraction()` actually being called**.

### When a New Interaction Is Added

Suppose `order-service` generates a new pact with an out-of-stock case. The provider does not need another `@TestTemplate` method. Instead:

1. Consumer tests publish the new interaction reflecting consumer behavior.
2. The provider fetches the new pact from the configured source.
3. If the interaction requires a new provider state, the provider team adds the matching `@State` handler.
4. The exact same `verifyPactInteraction()` method expands to include an invocation for that interaction.
5. JUnit/Pact reports results at the per-run level.

Verifier Java code does not need a hardcoded list of all interaction names; doing so decouples pact updates from verification.

## 8. Provider State: Real Data Must Match the Example Request

An interaction may require:

~~~json
{
  "providerStates": [
    { "name": "SKU-42 exists with five units" }
  ],
  "request": {
    "method": "GET",
    "path": "/v1/inventory/SKU-42"
  }
}
~~~

At runtime, Pact looks up the corresponding handler on the provider side:

~~~java
@State("SKU-42 exists with five units")
void availableSku() {
    fixture.resetInventory();
    fixture.putSku("SKU-42", 5);
}
~~~

`@State` is not an HTTP endpoint, is not part of the consumer request, and **does not automatically create data**. It simply marks state-preparation code implemented by the provider team.

### Separating Easily Confused States

| State | Minimal fixture | Response per illustrative interaction |
|---|---|---|
| `SKU-42 exists with five units` | SKU-42 exists; quantity 5 | `200`, `available=true` |
| `SKU-EMPTY exists with zero units` | SKU-EMPTY exists; quantity 0 | `200`, `available=false` |
| `UNKNOWN-SKU does not exist` | No UNKNOWN-SKU record | `404`, `code=SKU_NOT_FOUND` |

"SKU does not exist" is different from "SKU exists but is out of stock." If fixtures blur this distinction, provider tests may fail even when the controller matches business logic.

### Do Not Rely on Shared Data

Provider verification may run:

- As a single isolated interaction when a developer investigates.
- Across many interactions from one or more consumers.
- Repeatedly in CI across different builds.
- In parallel depending on runner configuration.

Therefore, fixtures must be **reproducible and isolated**. You can use a dedicated test database, proper transaction setups, repository fixtures, or Testcontainers. Each provider state should create the exact data it needs without relying on a previous test having inserted SKU-42.

A pitfall with `@SpringBootTest(webEnvironment = RANDOM_PORT)` is that HTTP requests to the server may execute on a **different thread/transaction** than the test setup code. If a fixture writes data inside an uncommitted transaction, the real endpoint may not see it. Structure seed/commit/reset so HTTP requests can access the state to verify; do not assume `@Transactional` on the test class handles every case.

### State Names Must Match

If the pact requires `SKU-42 exists with five units` while the provider only declares:

~~~java
@State("SKU exists")
void genericSkuState() {
    // ...
}
~~~

the verifier may fail to find a handler for the required state. The state name is a contract **between the pact and the provider's test configuration**. Use meaningful, stable names and check mismatch logs when a handler is not triggered.

## 9. Pact Source: Local Files and Pact Broker

`verifyInteraction()` does not know how pact files were shared across teams; the source is configured on the test class or runner.

### Option A: Reading Local Pact Files

~~~java
@Provider("inventory-service")
@PactFolder("pacts")
class InventoryProviderContractTest {
    // @TestTemplate + @ExtendWith + verifyInteraction(...)
}
~~~

This is convenient for pilots: the consumer generates a pact file, and the provider places the artifact in the agreed test location to try verification. However, be careful not to reuse stale files when the consumer changes.

### Option B: Fetching Pacts from Pact Broker

~~~java
@Provider("inventory-service")
@PactBroker
class InventoryProviderContractTest {
    // Configure Broker URL, credentials, consumer selectors, and version
    // per the API/annotations of your Pact JVM version.
    // @TestTemplate + verifyInteraction(...) follows the same principles.
}
~~~

`@PactBroker` expresses the Pact Broker source in corresponding Pact JVM/JUnit setups; exact properties, consumer version selection, and authentication mechanisms depend on version. Do not attach both sources to one class assuming the verifier will magically pick the "latest" contract matching deployment needs.

In multi-consumer systems, Pact selection from the Broker is a meaningful decision. The provider should verify contracts **relevant to consumer versions currently in use or about to be deployed**, rather than an arbitrary contract. Pact Broker stores contracts and verification results by version/branch, yet must be configured properly and fed reliable deployment data to support compatibility gates.

### Does Changing the Pact Source Require Changing `verifyInteraction()`?

Usually **no**: the same JUnit template method calls `context.verifyInteraction()`. What changes is the pact source configuration and interaction selection; the goal remains verifying responses of the real provider.

## 10. Response Matching: What Does `verifyInteraction()` Check?

The verifier compares responses against **contract contents**, without deciding on its own that all business logic is correct. Example:

~~~http
GET /v1/inventory/SKU-42 HTTP/1.1
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-42",
  "available": true,
  "quantity": 5
}
~~~

Possible expectation types:

| Component | What the verifier can check | Failure example |
|---|---|---|
| Status | Status must match the pact | Provider returns `404` instead of `200` |
| Header | Headers required by the contract | Missing `Content-Type` or mismatched value |
| JSON field | Described fields/values/matchers | Missing `available` |
| JSON type | Right data type | `quantity: "5"` instead of `quantity: 5` |
| Exact value | Fixed value when required by contract | `error.code` changed from `SKU_NOT_FOUND` to `NOT_FOUND` |
| Regex/format | String matches agreed format | SKU fails pattern |
| Array/object structure | Structure and counts per matching rules | Data in wrong shape, fewer items than rule requires |

**Important example:** Pact DSL `integerType("quantity", 5)` typically generates a matcher checking that `quantity` is an integer with example `5`. If the provider returns `quantity=4`, verification can still PASS when the contract only requires type, not exact value. A consumer test `assertEquals(5, result.quantity())` only proves the client parses **the mock's sample response**; it does not automatically replace provider matchers.

If the consumer needs a guarantee that under this provider state `quantity` is literally 5, express that requirement with an appropriate matching rule/expectation, or add provider/component tests for the business invariant. The goal is protecting what consumers depend on, not turning every dynamic field into a rigid literal.

### Can the Provider Return Extra Fields?

Normally, a change that only **adds JSON fields unused by the consumer** is compatible, and pacts should not lock down the entire response byte-for-byte. However, acceptance depends on matching rules, structure, and the specific Pact/specification version. Do not generalize that every body type automatically allows extra properties or every array ignores element counts.

## 11. Results of Each Interaction in the JUnit Report

With three interactions, a report might look illustratively like:

~~~text
InventoryProviderContractTest
  PASS  inventory is available
  PASS  inventory SKU is not found
  FAIL  inventory is out of stock

Mismatch for "inventory is out of stock":
  Expected response body at $.available: false
  Actual response body at $.available: true
~~~

This is an **illustrative report format**, not guaranteed verbatim output from Pact JVM. Test names, diff formatting, and error details vary by Pact/JUnit version and reporter.

The verification run reports FAIL even though two runs passed. Focus on **the specific interaction, state, request, response, and failing rule** to investigate.

### Different Failure Classes

| Symptom | Possible source | First question |
|---|---|---|
| Zero invocations | Wrong pact source/selector; JUnit extension not applied | Does the Pact file/Broker supply valid interactions? |
| `PactVerificationContext` lacks target | `@BeforeEach` failed to set target properly | Are host/port and lifecycle hook right? |
| Connection refused | Spring Boot not ready or wrong port | Where is the verifier sending requests? |
| Provider state not found | `@State` name does not match pact | What state name does the pact require? |
| `404` response for in-stock case | Wrong route or fixture lacks SKU | Is target right? Was state committed? |
| `500` response | Application, DB, or setup error | What do server logs say? |
| Wrong status/body | Provider no longer satisfies contract or wrong fixture | What difference is observed in the response? |
| Header mismatch | Missing header or changed format | Does the consumer actually depend on that header? |
| Results not recorded by Broker | Publishing/version/credentials not configured | Are passing local-style tests actually being published? |

Do not hastily edit pacts when tests turn red. If the provider returns the wrong response compared to valid consumer expectations, fix provider code or execute a migration plan. If fixture data is wrong, fix test setup. If the pact genuinely no longer reflects consumer needs, update consumer tests and regenerate the pact via versioned workflows—**do not hand-edit pacts to turn CI green**.

## 12. Multiple Consumers, Multiple Pacts, and Deployability

One provider may be used by both `order-service` and `mobile-api`. Each consumer can publish different interactions.

| Consumer | Needs | Provider change risk |
|---|---|---|
| `order-service` | `GET /v1/inventory/{sku}`, needs `available` and `quantity` | Provider removes `available` |
| `mobile-api` | `GET /v1/inventory/{sku}`, needs `displayLabel` | Provider changes `displayLabel` type |

The verifier executes selected interactions across relevant contracts. **The same Java method `verifyInteraction()` can still serve every interaction**. However, it only runs over **the set of pacts actually returned by source config and selectors**.

This leads to two principles:

1. **Passing verification does not mean every consumer was verified.** Inspect the list of selected pacts/interactions.
2. **Provider version must be tied to real results.** The Broker needs to know which provider build tested which pact; otherwise compatibility gates lack data.

### Link to `can-i-deploy`

In a Pact Broker workflow, teams can:

1. Consumer publishes pact with version/branch.
2. Provider runs verification and publishes results with provider version/branch.
3. Before deployment, the pipeline queries the Broker for compatibility against versions relevant to the target environment.
4. After deployment, record the actual version so future decisions have accurate data.

`can-i-deploy` does not execute `verifyInteraction()` itself, does not run the provider, and does not create fixtures. It answers a query based on recorded contracts, verification results, and deployment data. A local test passing without publishing does not ensure the Broker has data to answer.

## 13. Why Not Write Your Own Loop Over Interactions?

A misguided approach:

~~~java
@Test
void manuallyVerifyAllInteractions() {
    for (var interaction : loadPactInteractions()) {
        // Manually build HTTP requests and assert responses.
    }
}
~~~

This snippet illustrates an anti-pattern; `loadPactInteractions()` is a hypothetical name. Manual looping discards much of the value Pact JVM provides:

- JUnit test templates create separate invocations and report failures per interaction.
- The verifier understands matching rules/generators in the Pact specification.
- Provider state handlers bind by name and parameters.
- Pact/consumer/version sets can be selected and driven from the Broker.
- Verification results can be published under the right version.

If the goal is testing HTTP logic outside pacts, a hand-written integration test is still valuable. Yet for **Pact provider verification**, keep `@TestTemplate` + extension + `context.verifyInteraction()` instead of rebuilding a custom verifier incompatible with the Pact specification.

### Do Not Call `verifyInteraction()` Multiple Times in One Invocation

Normally one invocation already represents **one interaction**. Never do:

~~~java
@TestTemplate
@ExtendWith(PactVerificationInvocationContextProvider.class)
void verifyPactInteraction(PactVerificationContext context) {
    context.verifyInteraction();
    context.verifyInteraction(); // Do not call a second time.
}
~~~

Calling it twice does not increase contract coverage; it can send duplicate requests and break tests on endpoints with side effects. When testing retries/idempotency or multi-request sequences, use tests suited to those properties rather than duplicating verifier calls arbitrarily.

## 14. HTTP Requirements Arising When the Verifier Calls the Real Provider

Provider verification does not merely compare JSON on paper. An HTTP request must traverse the real stack: routes, filters, authentication, serialization, and relevant dependencies.

### Authentication

If an endpoint requires a bearer token, example requests in the pact must include headers per agreement. For the provider test environment, use a test-token mechanism or appropriate authentication configuration. Do not hardcode production tokens in Pact files. If verification fails with `401`, check which header the pact describes and whether the verifier sends it properly before concluding the controller is broken.

### Base Path, Port, and Gateway

Suppose external clients call `/api/v1/inventory/...` via a gateway, while the internal Spring app serves `/v1/inventory/...`. If the verifier calls the app directly while the pact describes the external gateway path, clarify which boundary is being protected. Do not arbitrarily strip prefixes in the pact when real consumers send them. You can either route the provider target through the gateway or add separate tests for rewrite rules depending on system ownership.

### Side Effects and Test Data

With `GET`, verification usually does not alter business data. With `POST`, `PUT`, or `DELETE`, an interaction may create/modify/delete records. Use proper fixtures and cleanup, independent IDs, and avoid hitting production endpoints. Results must stay stable if tests re-run or run in a different order.

### Timeouts and Environment

Timeouts or connection-refused errors prove no HTTP response arrived for comparison within the window; do not immediately classify them as schema breaking changes. Separate app/DB readiness issues from contract results. Set reasonable timeouts/retries for test environments, yet do not use retries to mask inconsistent provider state.

## 15. Complete CI/CD Flow with `verifyInteraction()`

~~~mermaid
flowchart TD
    A["Consumer runs Pact test with mock"] --> B["Publish pact with consumer version"]
    B --> C["Provider CI fetches relevant pacts"]
    C --> D["Start Spring provider + test dependencies"]
    D --> E["JUnit 5 creates invocations per interaction"]
    E --> F["Configure HttpTestTarget and provider state"]
    F --> G["context.verifyInteraction()"]
    G --> H{"Interaction matches?"}
    H -->|No| I["JUnit/CI FAIL; investigate mismatch"]
    H -->|Yes| J["Record interaction result"]
    J --> K["Publish verification with provider version"]
    K --> L["Check deployability against Broker data"]
~~~

Depending on setup, pipelines may run different interactions across parallel jobs; what matters is **the verified interaction set is complete and results are tied to the right provider version**.

Preconditions before trusting a provider build:

- The real provider app runs in the test environment using the exact pipeline build.
- Pacts are fetched from a trusted source covering relevant consumers/branches/versions.
- Provider states are ready and do not rely on shared environments.
- `@TestTemplate` actually generates invocations for interactions requiring verification.
- `verifyInteraction()` is called and any real mismatch fails tests.
- Results are published with the right version when using Pact Broker.
- Pipelines do not skip compatibility evaluation against deployed consumers.

If CI only runs Maven/Gradle unit tests whose filters exclude the Pact provider verification class, or zero pacts are selected, a green build is not evidence of provider compatibility. Monitor verified interaction counts rather than solely process exit codes.

## 16. Common Mistakes When Using `verifyInteraction()`

**1. Forgetting `@TestTemplate` or the extension.** The Java method is not executed by Pact per interaction; invocations or contexts may be missing.

**2. Failing to configure `HttpTestTarget`.** The verifier does not know where to send HTTP requests or hits another service.

**3. Provider name mismatch with pact.** Fails to select the right contract; pacticipant names must align.

**4. Leaving `@State` empty when responses rely on DB.** Provider tests flake or return wrong values because data is unprepared.

**5. Uncommitted state data.** HTTP requests running in another transaction fail to see freshly written fixtures.

**6. Catching and swallowing `verifyInteraction()` errors.** JUnit reports green despite mismatches, destroying contract testing value.

**7. Calling the verifier multiple times manually.** Can cause duplicate requests or unwanted side effects.

**8. Mistaking example values for exact matchers.** Tests may accept different values if the contract only requires type/regex.

**9. Verifying only one consumer's latest pact.** Can miss currently deployed consumers/versions if selectors are wrong.

**10. Seeing green provider verification and assuming all integrations are safe.** Pact does not prove all database/network/authorization/performance aspects or scenarios omitted by consumers.

## 17. Exercise: Three Interactions, One Verifier Method

The system has `checkout-service` (consumer) and `promotion-service` (provider). Provider API:

~~~http
GET /v1/promotions/{code} HTTP/1.1
Accept: application/json
~~~

Consumer needs three scenarios:

| Interaction | Provider state | Response to protect |
|---|---|---|
| Active code | `SAVE10 is active` | `200`, `code="SAVE10"`, `discountPercent=10` |
| Non-existent code | `UNKNOWN does not exist` | `404`, `error.code="PROMOTION_NOT_FOUND"` |
| Expired code | `OLD10 has expired` | `200`, `active=false` (if this is the agreed contract) |

Practice requirements:

1. Write Pact consumer interactions for the three branches checkout actually uses.
2. Write a Spring provider verification class with `@Provider("promotion-service")`, a Pact source, `@SpringBootTest(RANDOM_PORT)`, `@LocalServerPort`, and `HttpTestTarget`.
3. Declare three corresponding `@State` handlers, preparing isolated fixtures without production data.
4. Write **one single** JUnit `@TestTemplate` method with the Pact extension and `context.verifyInteraction()`.
5. Explain why that method creates multiple verification runs and reports errors per interaction.
6. Intentionally change the provider to return `404` for state `SAVE10 is active`; describe what difference the verifier reports.
7. Examine `discountPercent`: if the pact only has an integer type matcher with example 10, will the provider returning 15 fail? If 10 is a mandatory requirement, what constraint must be added?
8. Describe how to switch the contract source from local files to Pact Broker and record versions/verifications to evaluate deployments.

Verifier method hint:

~~~java
@TestTemplate
@ExtendWith(PactVerificationInvocationContextProvider.class)
void verifyPactInteraction(PactVerificationContext context) {
    context.verifyInteraction();
}
~~~

Completion criteria are **being able to read per-interaction results**, knowing how to debug at the right layer (Pact source, target, fixture, HTTP response, or matcher), and proving the real provider satisfies requirements consumers rely on.

## 18. Closing Checklist

- [ ] Provider name in `@Provider` matches the provider name in the pact.
- [ ] Pact source is explicitly specified: local folder or Pact Broker, with appropriate selectors.
- [ ] Spring provider runs for real in tests with the right HTTP target.
- [ ] `@LocalServerPort` is passed to `HttpTestTarget` when using random ports.
- [ ] `@TestTemplate` and `PactVerificationInvocationContextProvider` are present.
- [ ] `PactVerificationContext` parameter is supplied properly by Pact/JUnit.
- [ ] `context.verifyInteraction()` is called once per invocation.
- [ ] Required provider states have handlers and fixtures creating reproducible data.
- [ ] Verification errors are never swallowed or turned into PASS.
- [ ] Reports are read by interaction, request/response, and matching rule.
- [ ] Green consumer mock tests are not confused with green provider verification.
- [ ] When using Broker, verification results carry the right provider version.
- [ ] CI actually executes this test class and does not skip interactions due to bad selectors.

**Remember:** `verifyInteraction()` is the execution call matching **one Pact interaction supplied by the JUnit extension**. `@TestTemplate` lets a single Java method be called across many interactions; `PactVerificationContext` holds data for the current run; `HttpTestTarget` identifies the real provider to call; `@State` aligns data with example requests. When these components coordinate properly, test results tell you precisely whether the provider satisfies—or breaks—each contract consumers depend on, and feed into Pact Broker/CI/CD to support independent releases.
