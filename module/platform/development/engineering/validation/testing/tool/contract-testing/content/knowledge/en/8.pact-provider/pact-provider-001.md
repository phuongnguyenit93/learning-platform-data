# Provider Verification Flow from a Pact File

## 1. Lesson Objectives and Integration Problem

In a microservices system, **checkout-service** calls **inventory-service** to retrieve stock levels, create reservations, and handle error states. Checkout may already have written **Pact consumer tests**, run the real HTTP client against the Pact mock server, and generated a contract file. However, that file only reflects **the interactions checkout needs and tested against the mock**; it does not yet prove that the real inventory-service satisfies those interactions.

**Pact provider verification** is the step of verifying the contract against the provider's real implementation. The verifier tool reads interactions from the pact file, prepares conditions according to **provider state**, sends HTTP requests to the provider running in the test environment, and matches the actual response against the pact's status, headers, body, and **matching rules**. The verification result is tied to the provider version to support deployment decisions.

This lesson belongs to the **Pact provider** chapter of the **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING** module. The module's scope is contract testing with Java/Spring, Pact, Pact Broker, and Spring Cloud Contract, from consumer interactions to provider verification and stubs, covering data isolation, breaking-change detection, version management, and CI/CD. This lesson focuses on **the end-to-end provider verification flow from a pact file**, not just how to run an isolated HTTP assertion.

After this lesson, you will be able to:

1. Describe the path from a local pact file or Pact Broker to the provider verifier.
2. Configure a Pact JVM JUnit 5 example to call a real Spring Boot provider.
3. Explain the role of provider state and build reproducible test data.
4. Read matching results for status, headers, and JSON body, and identify failure causes.
5. Distinguish a passing verification from the safe deployability of specific versions.
6. Integrate verification into a CI/CD pipeline and avoid false-green testing practices.

## 2. Distinguishing Roles in the Process

| Component | What is it? | What does it do during provider verification? |
| --- | --- | --- |
| **Consumer** | The application consuming the API, e.g., checkout-service. | Defines interactions based on actual needs and generates the pact file from consumer tests. |
| **Pact file** | A JSON artifact containing consumer/provider names, requests, responses, provider state, and matching rules. | Serves as the source of verification expectations; the verifier must read the right file and version to verify. |
| **Provider** | The API consumed by the consumer, e.g., inventory-service. | Runs the real implementation in the test environment and returns HTTP responses to the verifier. |
| **Pact provider verifier** | The Pact JVM tool that executes interactions against the provider. | Prepares state, calls real endpoints, and compares responses against the pact. |
| **Provider state handler** | Code that prepares business preconditions. | Creates/resets fixtures so each interaction is reproducible. |
| **Pact Broker** | A service managing pacts, pacticipants, versions, and verification results. | Distributes relevant pacts and records which provider version verified which pact. |
| **CI/CD** | The pipeline that runs tests, publishes artifacts/results, and gates deployments when needed. | Ensures verification runs on the new version, with the exact version attached, and that results are used. |

**Key distinction:** The Pact mock server used in **consumer tests** is a simulated server. In **provider verification**, the target receiving requests must be the **real inventory-service**. If you only run the verifier against a WireMock stub simulating inventory-service, you are testing fake data you wrote yourself, not verifying the provider implementation.

## 3. Flow Diagram from Consumer Pact to Provider Verification

~~~mermaid
sequenceDiagram
    participant C as Checkout consumer CI
    participant B as Pact Broker
    participant V as Pact JVM provider verifier
    participant S as Provider state setup
    participant P as Inventory Spring Boot
    C->>C: Run consumer Pact tests against mock server
    C->>C: Generate pact file from interactions
    C->>B: Publish pact with consumer version/branch
    V->>B: Fetch pacts to verify
    B-->>V: Pact + matching rules + provider states
    loop For each interaction
        V->>S: Set up provider state
        S->>P: Prepare test data/dependencies
        V->>P: Send described HTTP request
        P-->>V: Actual status + headers + body
        V->>V: Match against pact
    end
    V->>B: Publish verification result + provider version
    C->>B: Query can-i-deploy before deployment
    B-->>C: Version-based compatibility evidence
~~~

This is the **Broker-based flow**. In a learning environment or early development stages, the verifier can also read a **local pact file** instead of fetching from the Broker. Both ways of obtaining the file share the same provider-testing goal, but only the flow that manages and publishes versioned results provides enough data for Pact Broker to evaluate version combinations.

### Two Layers of Evidence

- **Green consumer test:** checkout can execute the interaction against the Pact mock server and understand the example response.
- **Green provider verification:** the version of inventory-service under test satisfies the interactions verified from the pact.

These two complement each other. They do not mean that every business behavior, all production data, or all currently deployed versions have been tested. Anything not included in the pact or matching rules is not automatically tested.

## 4. Reading the Pact File Before Configuring the Provider

Suppose checkout-service generated the file **checkout-service-inventory-service.json**. A simplified pact representation for illustration:

~~~json
{
  "consumer": {
    "name": "checkout-service"
  },
  "provider": {
    "name": "inventory-service"
  },
  "interactions": [
    {
      "description": "GET stock when SKU-123 exists",
      "providerStates": [
        {
          "name": "SKU-123 exists in test inventory"
        }
      ],
      "request": {
        "method": "GET",
        "path": "/api/stocks/SKU-123",
        "headers": {
          "Accept": "application/json"
        }
      },
      "response": {
        "status": 200,
        "headers": {
          "Content-Type": "application/json"
        },
        "body": {
          "sku": "SKU-123",
          "available": 7,
          "backorder": false
        },
        "matchingRules": {
          "body": {
            "$.available": {
              "matchers": [{"match": "integer"}]
            },
            "$.backorder": {
              "matchers": [{"match": "type"}]
            }
          }
        }
      }
    }
  ],
  "metadata": {
    "pactSpecification": {
      "version": "3.0.0"
    }
  }
}
~~~

This is an **explanatory example**, not verbatim output generated by a specific Pact JVM version. The Pact Specification and how matching rules are represented can vary by version; actual files may also contain additional metadata fields.

The provider verifier will use:

1. **provider.name:** only fetch/verify pacts belonging to inventory-service.
2. **description:** the interaction name displayed when reporting success or failure.
3. **providerStates:** preconditions that must be prepared before sending the request.
4. **request:** HTTP method, path, query, headers, and body to send to the provider.
5. **response.status:** the specific status value to compare against.
6. **response.headers/body/matchingRules:** response conditions that must be satisfied.

For example, **available = 7** in the sample response is not necessarily an equality check. If the matching rule for **$.available** is integer, the provider can return **9** and still be valid by type. If **sku** has no relaxed matcher and is described as a fixed value, a response with a different SKU may fail to match. Always read both **example values and matching rules**, not just the JSON body.

### Right Provider Name but Wrong Artifact Is Still a Risk

An outdated file from checkout-service may not contain a new interaction the consumer just added. When the provider verifies the old file and reports green, the result **does not prove** the provider satisfies the new contract. You must identify the artifact source, consumer version, branch, or revision when selecting pacts to verify.

## 5. Choosing the Pact Source

Provider verification typically has two pact sources.

### 5.1. Local Pact Files

In early learning stages, a team can take the pact file generated from consumer tests and store it under a controlled test directory, for example:

~~~text
src/test/pacts/
  checkout-service-inventory-service.json
~~~

The JUnit provider verifier reads these pacts and calls the Spring Boot application running in the test. Advantages: easy to reproduce, no dependency on network or Broker access while learning and debugging. Disadvantages: may verify **stale files**, does not show all consumers currently using the provider, and cannot automatically maintain a compatibility matrix across versions.

### 5.2. Pact Broker

In CI/CD, the common approach is to fetch relevant pacts from Pact Broker according to configured consumer version/branch/tag settings or consumer version selectors supported by the Pact system.

Things that must be agreed upon:

- **Provider name:** matches the name in the pact exactly.
- **Broker endpoint:** URL and authentication method from CI secrets, without hardcoding tokens in the repository.
- **Consumer versions/branches:** select the right scope of contracts relevant to the environment/development flow.
- **Provider version:** commit or build ID of the real inventory-service being tested.
- **Publish verification results:** enabled and carrying a valid version/branch if you want to use the compatibility matrix.

Do not blindly use a rule of "only verify the latest pact." Multiple consumer versions may be deployed or about to be deployed; they may require different interactions. The pact selection scope must align with the system's compatibility policy.

## 6. Steps the Verifier Executes for One Interaction

An interaction **GET /api/stocks/SKU-123** goes through the following steps:

| Step | Action | What needs to be verified |
| --- | --- | --- |
| 1 | Read the pact file and find interactions for inventory-service | No consumer/provider mix-up, no stale file used. |
| 2 | Find the handler for state "SKU-123 exists in test inventory" | The state is recognized and prepared successfully. |
| 3 | Create or reset inventory-service data fixtures | Inventory has SKU-123, business conditions are stable. |
| 4 | Verifier sends GET and headers/path/query per the pact | Calls the **real HTTP provider**, not the Pact mock server. |
| 5 | Inventory-service processes the request and returns a real response | Controller/service/serialization ran. |
| 6 | Verifier compares status, headers, and body against matching rules | Fails only when violating conditions the pact actually protects. |
| 7 | Produce interaction pass/fail result | Includes mismatch details for debugging. |
| 8 | Aggregate and publish results if using a Broker | Result is attached to the exact provider version tested. |

If a state handler is missing, the server fails to start, the database is unavailable, or the HTTP request connection is refused, the verification run **cannot confirm the contract is satisfied**. Distinguish **environment/setup errors** from **actual mismatches between the response and the pact**.

## 7. Real Spring Boot Provider Example

Suppose inventory-service exposes the API:

~~~http
GET /api/stocks/SKU-123 HTTP/1.1
Accept: application/json
~~~

The provider returns data from the database:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-123",
  "available": 9,
  "backorder": false
}
~~~

Here available is **9** instead of **7** in the sample pact. If the matching rule requires an integer, this quantity difference does not necessarily violate the contract.

Minimal controller:

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/stocks")
public class StockController {

    private final StockService service;

    public StockController(StockService service) {
        this.service = service;
    }

    @GetMapping("/{sku}")
    ResponseEntity<StockResponse> getStock(@PathVariable String sku) {
        return ResponseEntity.ok(service.getStock(sku));
    }
}
~~~

With DTO:

~~~java
public record StockResponse(
    String sku,
    int available,
    boolean backorder
) {}
~~~

**StockService** is the application class that reads data and handles cases where a SKU is not found; the example omits its implementation to focus on Pact. During provider verification, you must start the real application/HTTP layer and set up data so StockService can return SKU-123 as requested. Do not fake the entire StockController with WireMock when the goal is to verify this controller itself.

## 8. Pact JVM JUnit 5: Complete Provider Verification Example

The example below illustrates **Pact JVM provider JUnit 5** with **Spring Boot running on a random port**. Imports, annotations, and APIs should be checked against the **Pact JVM/Spring Boot versions chosen by the project**; class names may vary by version.

Example Gradle Kotlin DSL dependencies:

~~~kotlin
dependencies {
    // Choose a Pact JVM version compatible with the project.
    testImplementation("au.com.dius.pact.provider:junit5:<pact-version>")

    // Usually already declared by Spring Boot projects.
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
~~~

Verification class:

~~~java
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
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@ActiveProfiles("contract-test")
@Provider("inventory-service")
@PactFolder("src/test/pacts")
class InventoryProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    StockTestFixture stockFixture;

    @BeforeEach
    void setUp(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("SKU-123 exists in test inventory")
    void skuExists() {
        stockFixture.resetStockFor("SKU-123");
        stockFixture.insertStock("SKU-123", 9, false);
    }

    @State("SKU-MISSING does not exist")
    void skuMissing() {
        stockFixture.deleteStockIfExists("SKU-MISSING");
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

**StockTestFixture** is a test-application helper: it must be implemented using repositories/transactions or a test-data setup mechanism. It is not a built-in Pact class. In this example, the **contract-test** profile must be configured to use a database and dependencies **dedicated to testing**, never pointing to production.

### Reading the Test Class by Execution Flow

1. **@SpringBootTest(RANDOM_PORT):** Spring Boot starts the test application with a real HTTP server on an available port.
2. **@Provider("inventory-service"):** matches the provider name in the pact file.
3. **@PactFolder("src/test/pacts"):** the verifier reads local pacts for the consumer–provider pair; with a Broker, the corresponding loader configuration is used.
4. **@LocalServerPort:** captures the actual HTTP port the test application is listening on.
5. **@BeforeEach and HttpTestTarget:** points the Pact verifier at Spring Boot's **localhost:port**; do not point it at a stub simulating the provider.
6. **@State:** binds the provider state name in the pact to the fixture setup method.
7. **@TestTemplate + PactVerificationInvocationContextProvider:** creates invocations for the selected interactions.
8. **context.verifyInteraction():** executes the request and matches the real response against the pact.

Pact JVM may require additional configuration when using HTTPS, a base path, authentication, request filters, message pacts, or plugins. This example is a standard **HTTP request/response**. When the provider sits behind a gateway or requires a token, design the test target and authentication mechanism appropriately without placing secrets in the pact.

### Why Not Use a Mock Bean Instead of the Entire Service?

Sometimes it is acceptable to mock **an external dependency of the provider** to isolate test conditions, such as mocking an HTTP pricing-service with WireMock. However, if you mock StockService itself to return a hardcoded object, verification can miss repository or processing bugs in inventory-service. The isolation boundary must be chosen transparently: at minimum, execution must pass through **the HTTP endpoint and the code responsible for fulfilling the contract**.

## 9. Provider State: Precondition, Not Fake Result

An interaction in a pact states:

~~~text
given: SKU-123 exists in test inventory
request: GET /api/stocks/SKU-123
response: 200 + JSON with sku, available, backorder
~~~

The **provider state handler** must ensure the precondition holds before the verifier sends the request. It must not return a response directly on behalf of the provider, and you should not edit the pact file just to match data that happens to exist.

### Example State Matrix

| Interaction | State to set up | What to avoid |
| --- | --- | --- |
| GET existing SKU | Create SKU-123 with valid stock | Relying on a SKU already present in a shared environment. |
| GET non-existent SKU | Ensure SKU-MISSING is absent | Deleting production records or assuming an empty database. |
| POST create reservation | SKU has enough stock, no duplicate reservation | Depending on the result of a preceding POST interaction. |
| POST insufficient stock | SKU has stock below requested quantity | Relying on another test to accidentally consume stock. |
| DELETE success | Reservation is created and cancellable | Running DELETE twice on the same state without resetting. |
| Dependency error | Configure test dependency to fail deterministically | Causing a real system outage or relying on random failures. |

### Isolation and Idempotency of State Setup

A good state handler should be:

- **Reproducible:** calling it multiple times still creates the expected precondition.
- **Independent:** does not rely on interaction execution order.
- **Scoped:** only modifies test-environment data.
- **Cleaned up/reset:** does not leak state to other invocations.
- **Request-aligned:** if the pact includes provider state parameters, the handler must read and use those exact parameters.

A setup method running in the Spring test context can interact with repositories or transactions. However, do not assume JUnit test transaction rollback will automatically roll back real HTTP requests: **the HTTP server usually handles requests on a different thread/transaction**. You need a fixture/cleanup strategy consistent with the actual runtime environment.

### Dynamic Data and Matchers

If the provider generates an arbitrary reservationId, have the pact describe the **type/format** the consumer needs, rather than forcing every verification to return the exact sample ID. If the consumer requires a relationship between reservationId in the body and Location, two independent regex matchers are not enough to prove they are equal; additional checks may be needed.

## 10. Matching HTTP Status, Headers, and JSON Body

The verifier reads attributes from the pact and evaluates the provider's response. Commonly protected parts:

| Component | Expected example | Mismatch example | Meaning |
| --- | --- | --- | --- |
| Request method/path | GET /api/stocks/SKU-123 | Target points to wrong base path | Usually results in 404/405 from the server. |
| Response status | 200 | Provider returns 404 | State, routing, or behavior does not satisfy the pact. |
| Content-Type | application/json | Provider returns text/html | Consumer may fail to parse. |
| sku | SKU-123 | SKU-999 | Wrong resource or wrong data condition. |
| available | Integer | String "9" | JSON type does not match matcher. |
| backorder | Boolean | String "false" | Data type change can break the client. |
| updatedAt (if any) | String matching format | Unparseable string | Violates format rule required by consumer. |

Do not judge solely on whether the provider returns **any 2xx code**. 200, 201, 202, and 204 carry different semantics. If the consumer needs 201 Created with Location, a 202 Accepted response can mislead the consumer into thinking the resource was created.

### Example Values Are Not Always Equality Checks

In pact JSON, the example body:

~~~json
{
  "sku": "SKU-123",
  "available": 7,
  "backorder": false
}
~~~

may include matchers requiring **available to be an integer** and **backorder to be a boolean**. When the provider returns:

~~~json
{
  "sku": "SKU-123",
  "available": 9,
  "backorder": true
}
~~~

verification can still **PASS** under these matchers. But if the provider returns:

~~~json
{
  "sku": "SKU-123",
  "available": "9",
  "backorder": "true"
}
~~~

verification must report a mismatch when the contract requires integer and boolean. That is how Pact allows business data to vary legitimately while still catching type changes that break integration.

### Header Matching

HTTP headers can carry parameters such as charset or have case variations in header names. Matching strictness depends on how the pact defines headers and matching rules. If the consumer only needs JSON, agree on **supported media types**, rather than locking down every incidental server header.

For example, a consumer relying on **Location** when POST returns 201 will need a contract for that header. Conversely, if the consumer does not use Date/Server headers, adding them to the pact can cause unnecessary verification failures.

## 11. Verifying Error and Empty-Data Responses

Provider verification is not just for 200 OK. Consumers can have diverse interactions:

| Scenario | Request | Provider state | Expected response |
| --- | --- | --- | --- |
| SKU has data | GET /api/stocks/SKU-123 | SKU exists | 200 + StockResponse JSON. |
| SKU does not exist | GET /api/stocks/SKU-MISSING | SKU does not exist | 404 + error body per API. |
| Empty stock list | GET /api/stocks?warehouse=HCM-EMPTY | Warehouse has no SKUs | 200 + empty JSON array or empty items envelope. |
| Create reservation | POST /api/reservations | SKU has enough stock and valid request | 201 + ID/Location per contract. |
| Insufficient stock | POST /api/reservations | Insufficient stock | 409 or agreed business status. |
| Cancel succeeds | DELETE /api/reservations/RSV-701 | Reservation exists | 204, no response body. |

**404** is only valid if it matches the interaction described by the consumer. If the pact requires 404 with code STOCK_NOT_FOUND, but Spring Boot returns an HTML 404 page because there is no matching route, provider verification must catch that the response does not satisfy the contract's **body/header**, instead of treating the same 404 status number as a pass.

**200 with []** is different from **204 with no body**. A list API that commits to 200 with a JSON array will break the consumer if it switches to 204 just because the result is empty. For 204, do not declare a fake JSON body such as {} or null.

### Does the Provider Need to Verify Every Network Error?

Timeouts, DNS failures, and connection resets are not HTTP 503 responses. These failures can be tested using resilience/integration tests with tools like WireMock; standard HTTP response pact contracts focus on **described HTTP requests/responses**. Do not infer that a provider verification for 503 proves the consumer's retry, backoff, and timeout mechanisms work.

## 12. Arrays, Nullable Fields, and Structural Variants in Verification

The following cases carry different meanings:

~~~json
{"items":[]}
~~~

~~~json
{"items":null}
~~~

~~~json
{}
~~~

If the pact requires **items to be an empty array**, a provider returning null or omitting the field can be a mismatch. Conversely, an array matcher requiring elements with min = 1 is unsuitable for verifying the empty case. Set up independent **has-items** and **no-items** provider states.

**Array length and ordering** must also follow consumer needs:

- If the API does not guarantee ordering, strictly matching each SKU by index can be overly rigid.
- If the API guarantees sorting, a type matcher for every item does not automatically guarantee the result is sorted. You need appropriate rules or additional provider tests with data that distinguishes order.
- If items have multiple variants with a discriminator, such as PHYSICAL and VIRTUAL, an overly broad matcher that only checks sku as a string can miss fields specific to each variant.
- Type matchers do not automatically prove uniqueness, sum totals, or cross-field relationships.

Provider verification only protects conditions **actually present in the pact**. Complex business invariants may require additional integration/provider tests, even when Pact verification is green.

## 13. From Local Pact to Pact Broker in the Same Verification Flow

To fetch pacts from the Broker, the provider verification class can replace **@PactFolder** with a Broker loader. Conceptual example:

~~~java
import au.com.dius.pact.provider.junitsupport.Provider;
import au.com.dius.pact.provider.junitsupport.loader.PactBroker;

@Provider("inventory-service")
@PactBroker(url = "https://pact-broker.example.test")
class InventoryProviderBrokerPactTest {
    // Configure Spring Boot test target, provider states, and
    // @TestTemplate just like the verification class above.
}
~~~

The snippet above only **illustrates loading pacts from the Broker**. In real usage, choose the capabilities supported by the Pact JVM version used in the project to configure:

1. **Broker URL** and appropriate TLS.
2. **Credentials/token** via CI secrets or a credentials provider supported by Pact; do not hardcode tokens in code.
3. **Consumer version selectors** or branch/tag/environment policies to choose which pacts to verify.
4. **Provider version** identifying the current build/commit.
5. **Publish results flag** and branch metadata when recording to the compatibility matrix.

Changing the loader alone does not mean results are automatically published. Publishing results to the Broker must be **explicitly configured** and occur after running provider verification.

### Avoid Fetching Only One "Latest" Pact

For example:

- checkout-service **v1.8** is running in production, using GET /api/stocks and status 200.
- checkout-service **v1.9** is about to deploy, adding a POST /api/reservations interaction.
- Another consumer, **warehouse-dashboard**, still uses an older field.

A new provider version must account for **consumer versions that can coexist**. If the verifier only checks checkout's latest pact, there is still a risk of breaking the dashboard or the currently running checkout version. Use selectors aligned with your environment and deployment policy to fetch all relevant contracts.

## 14. Verification Results and Reading Mismatches

A provider verification report typically indicates which interactions passed/failed and where mismatches occurred. Example verification run:

~~~text
Provider: inventory-service
Consumer: checkout-service

Interaction: GET stock when SKU-123 exists
State: SKU-123 exists in test inventory
Request: GET /api/stocks/SKU-123

Expected: HTTP 200
Actual:   HTTP 200

Body mismatch:
  Path: $.available
  Expected matcher: integer
  Actual: "9" (string)

Result: FAILED
~~~

This is an **explanatory report sample**, not a mandatory Pact JVM output format. The result shows the status is right, but the body has a **different type**. Fix this by checking whether the provider accidentally serialized available as a string, or whether the contract inaccurately reflects the agreed interface. Do not relax the matcher to "string or number is fine" just to make the test green if checkout only handles integers.

Another mismatch:

~~~text
Expected: status 200
Actual:   status 404
Provider state: SKU-123 exists in test inventory
~~~

Analyze three possibilities:

- **Wrong fixture:** the handler failed to create the SKU or ran against a different database.
- **Wrong routing/config:** the verifier called the wrong base path, port, or profile, or the server was not ready.
- **Real breaking change:** the endpoint changed, and the provider no longer handles the request the consumer needs.

Only after confirming the test conditions are correct should you conclude the provider API is incompatible.

## 15. Troubleshooting Matrix for Provider Verification

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| No pacts found to verify | Wrong @Provider, pact source, selector, or Broker permissions | Check pacticipant name and fetched pact scope; do not treat "0 pacts" as fully verified. |
| Missing handler for provider state | State name mismatch or test config does not pick up handler | Compare state name in pact and @State; build clear fixtures. |
| Connection refused | HTTP target wrong port or Spring Boot has not started | Verify RANDOM_PORT/@LocalServerPort and HttpTestTarget. |
| 404 instead of 200 | Wrong fixture, wrong path, controller route changed | Distinguish setup error from API breaking change. |
| 200 but wrong Content-Type | Provider returns HTML/text or wrong content negotiation config | Check Accept, controller mapping, converters. |
| 200 but field missing/renamed | DTO/serialization or API changed | Check JSON paths consumer needs and provider mapping. |
| 200 but integer became string | DTO changed type or Jackson serialization | Fix representation per contract or negotiate migration. |
| Local verify green, CI red | Stale local pact, different provider version, different CI fixture/config | Record artifact source, commit, and test environment. |
| CI green but Broker has no result | Publish results not enabled or missing provider version/credentials | Check publish config and verifier output messages. |
| New pact published but no result yet | Provider pipeline has not verified that pact yet | Trigger/wait for provider pipeline per workflow; do not assume compatibility. |
| Flaky test | Shared database, non-idempotent state, external dependencies | Use isolated test data, reset per interaction, stabilize dependencies. |

**A report with zero interactions executed is not equivalent to "all pacts passed."** The pipeline must track how many pacts/interactions were actually verified and catch misconfigured selection scopes.

## 16. Breaking Changes and Version-Based Compatibility

Suppose checkout-service published a pact requiring:

~~~json
{
  "sku": "SKU-123",
  "available": 7,
  "backorder": false
}
~~~

with matching rules requiring a **specific sku**, integer available, and boolean backorder. Provider changes can be categorized:

| Change | Assessment for this pact | Reason |
| --- | --- | --- |
| available changes from 7 to 9 | Usually compatible | Matcher only requires integer. |
| available becomes "9" | Incompatible | JSON type changed. |
| Remove backorder | Incompatible if field is required | Consumer needs the field for branching. |
| Add warehouseName | Usually compatible | If matcher and consumer allow extra fields. |
| 200 to 204 | Incompatible | Consumer expects a JSON object. |
| 200 to 202 | Incompatible for interaction | 202 means accepted, not yet completed. |
| Change /api/stocks/{sku} to /v2/stocks/{sku} | Incompatible with old clients if old route is not kept | Verifier sends the path from the pact. |
| Add nullable field unused by old consumer | Potentially compatible | Depends on client config and matchers. |

A breaking change does not necessarily fail **every consumer**. For instance, dashboard uses available, whereas another consumer only needs sku. Pacts from each consumer reflect different dependency sets; verifying all relevant pacts reveals which consumer versions are affected.

### When the Provider Needs to Change the API

A safe process typically follows:

1. Inspect which pacts and consumer versions are currently in use.
2. If possible, **keep the old behavior while adding the new behavior** (e.g., adding endpoints/fields instead of deleting them immediately).
3. Let consumers migrate to the new contract and publish new pact versions.
4. Provider verifies pacts still relevant to running or upcoming versions.
5. Remove the old behavior only after dependent consumers have upgraded and compatibility data for the target environment permits it.

Pact brings evidence into the coordination process; it does not decide the backward-compatibility strategy on behalf of the team.

## 17. Publishing Verification Results and can-i-deploy

In a CI/CD flow, distinguish three actions:

**1. Publish pact (consumer):** checkout CI sends the generated contract, tagged with **consumer version** and relevant branch/metadata.

**2. Publish verification result (provider):** inventory CI runs the verifier against a **specific provider version**, then sends pass/fail or supported status per the Broker workflow.

**3. can-i-deploy (pre-deployment):** queries Pact Broker for the compatibility of the **version intended to deploy against relevant versions in the target environment**.

Example:

~~~text
checkout-service   version checkout-commit-A
inventory-service  version inventory-commit-B

Pact: A -> inventory-service
Verification: B verifies pact A = PASS
~~~

This establishes evidence that **B satisfied the pact defined by A** at the time of testing. It does not automatically apply to inventory-commit-C if C has not been tested. If checkout-commit-D changed the pact, verification from A does not prove compatibility with D either.

Pact Broker supports version, branch, and environment information to assist deployment evaluation. Some workflows also use **pending/WIP pacts** to shift rollout responsibility for new contracts without blocking every active provider build; however, this mechanism requires proper configuration, and **pending does not mean the provider is compatible**. When designing a deployment gate, never turn a failed verification into pass evidence just because a build was allowed to proceed under a pending policy.

### Do Not Skip Recording Deployments

When the Broker uses environment data to answer can-i-deploy, the pipeline must keep track of **which versions are deployed or released** per Broker mechanisms and team policy. If deployment data is stale, compatibility answers may not reflect the real environment.

## 18. Relationship with Spring Cloud Contract and WireMock

With the same goal of protecting integrations, **Pact** and **Spring Cloud Contract (SCC)** organize contract sources and tests differently.

| Criterion | Pact provider verification | Spring Cloud Contract |
| --- | --- | --- |
| Contract source | Pact files generated by consumer tests, optionally published to Broker. | Contract DSL typically managed by the provider or a shared repository. |
| Consumer testing | Pact mock server, generates pact artifact. | Consumers typically use stubs generated from the contract. |
| Provider testing | Verifier reads pact and calls the real provider. | SCC generates provider tests from the DSL. |
| Provider state | Handlers matching states described in the pact. | Fixture/test setup per provider environment and contract. |
| Artifact distribution | Pact Broker stores pacts and verification results. | Typically uses a repository/artifact manager for versioned contracts and stubs. |
| Stubbing/simulation | Pact mock server in consumer tests. | Stubs typically use WireMock/Stub Runner. |

In Pact provider verification, **WireMock can simulate a service that inventory-service calls outbound**, such as pricing-service. However, do not use WireMock to replace inventory-service when you need to verify the **inventory-service implementation**.

Example dependency flow:

~~~text
Pact verifier
     |
     v
REAL inventory-service
     |
     v
WireMock simulating pricing-service
~~~

This makes verification more stable when pricing-service is outside the scope of the contract under consideration. However, document clearly which dependencies are simulated, because the test does not prove the real pricing-service is compatible with inventory-service.

## 19. Practice: Verifying Three Interactions from a Pact

A checkout-service requires the following interactions:

**A. Read stock when SKU exists**

~~~http
GET /api/stocks/SKU-123 HTTP/1.1
Accept: application/json
~~~

Expect **200**, JSON with sku equal to SKU-123, integer available, and boolean backorder.

**B. Read stock when SKU does not exist**

~~~http
GET /api/stocks/SKU-MISSING HTTP/1.1
Accept: application/json
~~~

Expect **404** with error code **STOCK_NOT_FOUND** per the agreed error schema.

**C. Cancel reservation**

~~~http
DELETE /api/reservations/RSV-701 HTTP/1.1
~~~

Expect **204 No Content**, with no body.

### Step 1: Design Provider States

| Interaction | Proposed handler | Fixture |
| --- | --- | --- |
| A | @State("SKU-123 exists in test inventory") | Create SKU-123 in test DB. |
| B | @State("SKU-MISSING does not exist") | Ensure SKU-MISSING is absent in test DB. |
| C | @State("RSV-701 exists and can be cancelled") | Create the reservation before the request. |

For C, the real provider must execute DELETE and return 204. Do not use a mock controller to "return 204" while bypassing all meaningful endpoint logic.

### Step 2: Run the Verifier Against the Real Implementation

Create a JUnit 5 provider class like the example in Section 8, pointing **HttpTestTarget** to the Spring Boot test server. State handler names must match the given pact. Run the interactions in an isolated test environment; expected outcome:

~~~text
Interaction A: 200 + body matching matchers       PASS
Interaction B: 404 + code STOCK_NOT_FOUND         PASS
Interaction C: 204 with no body                   PASS
~~~

This is a **hypothetical target output**, not actual executed output in this lesson.

### Step 3: Test Contract-Breaking Changes

1. Provider returns **available: "9"** instead of an integer. Which matcher catches this?
2. Handler for B accidentally forgets to delete SKU-MISSING. Provider returns 200. What type of error is this before concluding the API changed?
3. Provider returns 404 as **HTML** instead of JSON code STOCK_NOT_FOUND. Is checking status alone enough?
4. Provider returns 204 but includes JSON **{}**. Does that conform to 204 semantics?
5. Provider changes path from /api/stocks/SKU-123 to /v2/stocks/SKU-123 without keeping the old route. What happens to the old checkout version's pact?
6. Verifier only uses a pact file from an old commit while the new checkout added a POST reservation interaction. What does a PASS report prove in this case?

**Answer guidance:** (1) integer matcher. (2) Check fixture/provider state error, since it is not necessarily a breaking change. (3) No, headers/body/agreed error schema are also needed. (4) No; 204 has no response content. (5) The old pact may fail because the client still calls the old path. (6) It only proves the interactions in the old pact were verified, not the new interaction.

### Step 4: Read Results by Version

Suppose checkout-commit-A has a pact containing A/B/C. inventory-commit-B verifies PASS. Then inventory-commit-C changes available to a string. Describe why B's verification result **cannot substitute** for a new verification of C. In the pipeline, only publish results tied to the provider version actually tested and check can-i-deploy against the target environment for the versions in use.

## 20. Provider Verification Review Checklist

- [ ] Provider name in @Provider matches the provider name in the pact.
- [ ] Pact source is correct: current local file or appropriate Broker selectors.
- [ ] Pact is not a stale artifact copied from another build.
- [ ] Real Spring Boot provider runs on HTTP target with correct host/port/base path.
- [ ] Mock server is not used to replace the entire provider being verified.
- [ ] Every provider state has a corresponding handler or setup mechanism.
- [ ] Fixtures are independent, reproducible, and do not use a production database.
- [ ] Interactions with data, without data, and error cases used by consumers are covered.
- [ ] Status and headers are evaluated per the pact, not just "any 2xx."
- [ ] JSON fields/types/formats/arrays are matched according to matching rules.
- [ ] Clear understanding of which parts are example values vs equality/type/regex.
- [ ] Type matchers are not treated as proof of all business invariants.
- [ ] Fixture/target mismatches are distinguished from real breaking changes.
- [ ] "Zero pacts verified" is not accepted as a complete compatibility result.
- [ ] Publish verification results is explicitly configured and tagged with provider version/branch.
- [ ] CI accounts for deployable/currently deployed consumer versions.
- [ ] can-i-deploy relies on properly maintained version and environment data.
- [ ] Spring Cloud Contract/WireMock, if used, are not confused with Pact provider verification.

## 21. Summary

**The provider verification flow from a pact file** can be summarized as:

~~~text
Consumer Pact test
    -> pact file
    -> local file or Pact Broker
    -> Pact JVM provider verifier
    -> set up provider state
    -> send HTTP request to real provider
    -> match status/headers/body against matching rules
    -> publish result with provider version
    -> use evidence for CI/CD and can-i-deploy
~~~

Three key principles:

1. **Only provider verification checks the real provider implementation against the pact**; green consumer mock tests do not replace this step.
2. **Provider state and fixtures determine verification reliability**. A status mismatch caused by bad test data should not be "fixed" by relaxing the contract, nor should real failures be ignored when the environment is properly prepared.
3. **Compatibility is a relationship between specific versions**. One provider version successfully verifying one pact version does not automatically prove other consumer–provider combinations are safe.

By maintaining these practices in Java/Spring with Pact JVM, Pact Broker, and CI/CD workflows, engineering teams can catch integration-breaking changes early, reduce reliance on shared environments, and deploy versions backed by clear compatibility evidence.
