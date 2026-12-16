# Verifying Over Real HTTP in a Spring Boot Application

In contract testing with Pact, provider verification must prove that the **real provider implementation** can return HTTP responses matching the interactions published by consumers. With a Spring Boot application, an approach close to the runtime request path is to start the **embedded HTTP server** on a random port and have the Pact verifier send requests to that server over HTTP.

The key point is: **"real HTTP" refers to the communication boundary being tested**. The test passes through TCP/HTTP on loopback, Spring Boot's HTTP server, the servlet filter chain (if the application uses the Servlet stack), routing, controller, and serialization. It **does not automatically prove** that every production dependency such as PostgreSQL, Kafka, TLS termination, load balancers, or network policies works.

This lesson belongs to the **Pact with Spring** group and focuses on configuring provider verification in Java/Spring, handling data with provider states, checking real server responses, linking results with Pact Broker, and integrating verification into CI/CD.

## 1. What Does "Real HTTP" Mean?

Suppose `order-service` is a consumer calling `inventory-service` to check stock before creating an order:

```http
GET /api/stock/SKU-42 HTTP/1.1
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-42",
  "availableQuantity": 5
}
```

With provider verification over real HTTP:

1. JUnit 5 initializes the test context and Spring Boot starts `inventory-service` using the appropriate web environment.
2. The embedded server (typically Tomcat, Jetty, or Undertow depending on the app) listens on a **real TCP port**.
3. Pact loads the provider's interactions to verify from local files or Pact Broker.
4. Provider state puts the application into the condition corresponding to each interaction.
5. Pact sends a **real HTTP request** to `http://localhost:<port>`.
6. The server receives the request, runs the HTTP processing layers, and returns the actual response.
7. Pact compares the response status, headers, and body against the contract and matching rules.

```mermaid
sequenceDiagram
    participant J as JUnit 5
    participant X as Pact verifier
    participant S as Embedded Spring Boot server
    participant A as Controller / Service
    J->>S: Start RANDOM_PORT
    S-->>J: Local server port
    J->>X: setTarget(localhost, port)
    X->>J: Trigger provider state
    J->>A: Prepare fixture
    X->>S: HTTP request per Pact
    S->>A: Filter → routing → controller
    A-->>S: Application result
    S-->>X: Actual HTTP response
    X->>X: Match against Pact
```

This represents the **logical order of responsibilities**, not the exact internal callback order of every Pact JVM version.

### Why Is This Approach Valuable?

A test calling a controller method directly can bypass routing and serialization. A test using `MockMvc` can verify most of the MVC stack, yet by default does not require a listening HTTP socket. Provider verification over real HTTP tests an additional critical boundary: **the Pact verifier acts as an HTTP client connecting to the running port of the application**, just like another service calling that endpoint within the same test environment.

## 2. What Is Proven and the Limits of Evidence

| Scope | When Using `@SpringBootTest(RANDOM_PORT)` and `HttpTestTarget` |
|---|---|
| Port and HTTP server | A server listens on a real port; the verifier must be able to connect |
| Routing | URL and HTTP method pass through Spring's route mapping mechanism |
| Filter/interceptor/security | Filters and interceptors configured in the test context can participate |
| Request/response conversion | The application's real HTTP headers, Jackson serialization/deserialization, and exception handling are used |
| Controller/service | Real application code is invoked, except dependencies replaced by fakes/mocks in the test context |
| Contract compatibility | The actual response is compared against status/header/body and matchers in the Pact |
| Real database/broker | **Only proven if the test actually connects to those dependencies** |
| TLS, ingress, gateway, service mesh | **Not tested by default** when calling `localhost` directly |
| Full business logic, load, performance | **Not guaranteed** by provider verification alone |
| Consumer actually sending the right request | That is the responsibility of consumer contract tests, not provider verification alone |

Therefore, the name `HttpTestTarget` describes **how Pact reaches the provider**, not that every infrastructure component has been integrated.

## 3. Choosing the Right Web Environment Configuration in Spring Boot

Spring Boot supports different test startup modes; this choice determines whether a real port exists.

| Configuration or Tool | HTTP Server Listening on a Socket? | Appropriate Purpose |
|---|---|---|
| `@SpringBootTest(webEnvironment = RANDOM_PORT)` | Yes; port chosen by the OS | Provider verification over real HTTP, avoiding CI port conflicts |
| `@SpringBootTest(webEnvironment = DEFINED_PORT)` | Yes; port from configuration | Tests with a specific reason to keep a fixed port, though collisions are likely |
| `@SpringBootTest(webEnvironment = MOCK)` | Usually does not start a socket server | Testing a Spring web context with a mock servlet environment |
| `@WebMvcTest` + `MockMvc` | No | Fast MVC slice testing, where services can be mocked |
| Pact `MockMvcTestTarget` | Does not use a real HTTP port | Pact verification through MockMvc when verifying the web layer in-process |
| `@SpringBootTest(webEnvironment = NONE)` | No | Testing components that do not require a web server |

**The standard choice for real HTTP verification is `RANDOM_PORT`.** The actual port may be `51728` or any available number, so test code must obtain the port assigned by Spring Boot. Never assume the app listens on `8080`.

With Spring Boot 3, `@LocalServerPort` is typically imported from `org.springframework.boot.test.web.server.LocalServerPort`. In older Spring Boot versions, the package location can differ; use the import appropriate for your project's version.

## 4. Preparing a Provider Endpoint for Illustration

Suppose `inventory-service` exposes a REST endpoint returning available stock quantity:

```java
@RestController
@RequestMapping("/api/stock")
class StockController {

    private final StockService stockService;

    StockController(StockService stockService) {
        this.stockService = stockService;
    }

    @GetMapping("/{sku}")
    ResponseEntity<StockResponse> getStock(@PathVariable String sku) {
        return stockService.findAvailable(sku)
            .map(value -> ResponseEntity.ok(
                new StockResponse(sku, value)))
            .orElseGet(() -> ResponseEntity.notFound().build());
    }
}

record StockResponse(String sku, int availableQuantity) {}
```

`StockService.findAvailable(String)` is assumed here to return `Optional<Integer>`. Corresponding implementations and repositories must exist in the application. This snippet only illustrates an endpoint; the lesson focuses on **how to verify an endpoint with Pact**, not requiring this exact domain structure.

Two contract branches could be:

- SKU-42 exists, returning `200` and a body with numeric `availableQuantity`.
- SKU-99 does not exist, returning `404` per the service's API convention.

A consumer Pact test can produce both interactions, each carrying a different provider state name.

## 5. Provider Test Over a Random HTTP Port

The following test class illustrates the core parts of Pact JVM + JUnit 5 + Spring Boot. `InventoryContractFixtures` is a test helper **that the project must implement** to create/delete stock data and persist changes so the HTTP server can observe them.

```java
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

@Provider("inventory-service")
@PactFolder("pacts")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryHttpPactVerificationTest {

    @LocalServerPort
    int port;

    @Autowired
    InventoryContractFixtures fixtures;

    @BeforeEach
    void configureHttpTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("SKU-42 has available stock")
    void stockIsAvailable() {
        fixtures.setStock("SKU-42", 5);
    }

    @State("SKU-99 does not exist")
    void skuDoesNotExist() {
        fixtures.removeStock("SKU-99");
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPactInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

The example uses `@PactFolder("pacts")` to illustrate a local Pact source. That directory must be placed where the Pact loader can find it in your test configuration. In pipelines sharing contracts across multiple teams, `@PactBroker` can replace the local source, with appropriate URL, access credentials, and version selectors.

### Meaning of Each Component

**`@Provider("inventory-service")`:** declares the provider participant name, which must match the provider name in the Pact file. It does not replace server configuration or artifact versions.

**`@SpringBootTest(RANDOM_PORT)`:** initializes the Spring application context and embedded HTTP server on a dynamically chosen port. If only `MOCK` is used, `HttpTestTarget` will have no real server to call.

**`@LocalServerPort`:** injects the exact port assigned to the embedded server. This avoids hardcoding ports and makes tests more stable during parallel CI runs.

**`@BeforeEach` and `context.setTarget(...)`:** configures the target for each verification run. `HttpTestTarget` tells Pact the host/port where HTTP requests should be sent. If the application uses a custom context path/base path, the target or contract path must be configured compatibly so requests reach the right endpoint.

**`@State`:** prepares data for an interaction. It is a fixture callback, not a matcher, and does not send HTTP requests for verification.

**`@TestTemplate` combined with `PactVerificationInvocationContextProvider`:** lets JUnit Jupiter generate verification invocations based on the loaded Pact interactions.

**`context.verifyInteraction()`:** the operation that actually instructs Pact to send the request to the target and compare the response with the current interaction. Declaring annotations without calling this method yields no HTTP response evidence.

Note: the example test requires the Pact JVM provider JUnit 5 dependency, JUnit Jupiter, Spring Boot Test, and a project-defined fixture helper. Packages/imports may vary across library versions; the example follows common Spring Boot 3 and Pact JVM JUnit 5 conventions.

## 6. Which Request Is Sent and Which Response Is Compared?

An illustrative Pact interaction fragment:

```json
{
  "description": "get stock for an existing SKU",
  "providerStates": [
    { "name": "SKU-42 has available stock" }
  ],
  "request": {
    "method": "GET",
    "path": "/api/stock/SKU-42",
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
      "sku": "SKU-42",
      "availableQuantity": 5
    },
    "matchingRules": {
      "body": {
        "$.availableQuantity": {
          "matchers": [{ "match": "integer" }]
        }
      }
    }
  }
}
```

This is an **illustrative fragment of one interaction**, not a complete Pact file. During provider verification:

1. Pact selects the interaction above.
2. Pact invokes the provider state callback named `"SKU-42 has available stock"` to prepare data.
3. Pact sends `GET /api/stock/SKU-42` to the configured HTTP server.
4. Pact receives the real response and checks status, headers, and body against contract rules.

With an `integer` matcher, `availableQuantity = 5` is only an example value; a response containing `6` still satisfies the integer type matcher. If the contract needs to prove a specific exact value, choose an appropriate exact match. **Pact verification does not automatically verify stock calculation rules** beyond the expectations explicitly expressed in the contract; business invariants require additional tests.

### Which Direction Does Provider Verification Check?

When a consumer test runs, the Pact mock server checks **the real request sent by the client** and returns an example response. When provider verification runs, the Pact verifier **builds requests from the contract**, sends them to the provider, and checks **the real response from the provider**. The two processes complement each other.

Therefore, passing provider verification does not automatically prove that every branch of `order-service` constructs requests properly; that belongs to consumer tests.

## 7. Reading the HTTP Path in Spring Boot

With a real server, requests travel through multiple application layers:

```mermaid
flowchart LR
    Pact[Pact HTTP verifier] --> Socket[Loopback TCP: RANDOM_PORT]
    Socket --> Server[Embedded web server]
    Server --> Filters[Servlet filters / Security]
    Filters --> Router[Spring MVC routing]
    Router --> Controller[REST controller]
    Controller --> Service[Business service]
    Service --> Repo[Repository / adapter]
    Repo --> Service
    Service --> Controller
    Controller --> Jackson[Message converters]
    Jackson --> Pact
```

In a Spring MVC application, an error anywhere in the chain can cause verification to fail:

- **Wrong route:** the endpoint only exists at `/api/v2/stock/{sku}` while the contract requests `/api/stock/{sku}`, resulting in `404`.
- **HTTP method mismatch:** the controller only accepts POST while Pact sends GET, likely resulting in `405`.
- **Filter/security:** the request lacks a valid token, returning `401`/`403` contrary to the contract scenario.
- **JSON serialization:** Jackson renames a field from `availableQuantity` to `available_qty` due to a naming strategy, making it unreadable to the consumer.
- **Exception handling:** code throws an exception and returns `500` or an error structure differing from the contract.
- **Data access:** provider state data was not saved/committed before the HTTP request ran, causing the provider to return `404` instead of `200`.

These bugs may never surface when tests only call controller methods directly.

However, **local loopback is not equivalent to the production network**. The test does not pass through cluster ingress, load balancers, TLS termination, mTLS service meshes, or network policies. Smoke/integration tests in an appropriate environment are needed if those paths present deployment risks.

## 8. Provider State and Transaction Traps Over Real HTTP

An easily overlooked detail is that **provider state prepares data on the test thread**, whereas the controller handles the request on a **different server thread**. In standard JDBC/JPA models, the two threads can use separate transactions and connections.

Unreliable example:

```java
@Transactional
@State("SKU-42 has available stock")
void stockIsAvailable() {
    fixtures.setStock("SKU-42", 5);
}
```

Never assume an uncommitted transaction in the test is immediately readable by an HTTP request on the server thread. Similarly, `@Transactional` on a test class does not automatically roll back changes made by the server over HTTP; the server's transaction typically executes outside the test thread's transaction.

### How to Prepare State Reliably

- Use a fixture helper that writes data in a **completed/committed** transaction before the verifier sends the request.
- Each provider state should clearly establish preconditions: SKU exists, does not exist, is out of stock, or is locked.
- Isolate data keys across parallel invocations; avoid reusing the same `SKU-42` if tests can overwrite each other's state.
- Clean up test data in a controlled manner after invocations, or use separate databases/schemas/containers when appropriate.
- If the application processes asynchronously, wait on a **state condition with a timeout**, avoiding fixed `Thread.sleep`.
- Never use a production database or private customer data to create fixtures.
- If using stubs/fakes for repositories in provider tests, state the evidence level clearly: the real HTTP path is checked, while database adapter correctness still requires separate integration tests.

An illustrative data-preparation helper with independent transactions might look like this:

```java
@Service
class InventoryContractFixtures {

    private final InventoryRepository repository;

    InventoryContractFixtures(InventoryRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void setStock(String sku, int quantity) {
        repository.saveAndFlush(
            repository.findBySku(sku)
                .map(item -> item.withAvailableQuantity(quantity))
                .orElseGet(() -> InventoryItem.of(sku, quantity))
        );
    }

    @Transactional
    public void removeStock(String sku) {
        repository.deleteBySku(sku);
    }
}
```

This is **domain-dependent illustrative code**, assuming the repository supports `findBySku`, `saveAndFlush`, `deleteBySku` and the entity supports `withAvailableQuantity`, `of`. In a real project, you must implement these types, ensure the transaction **has completed before the request**, and account for cleanup before the next invocation. `saveAndFlush` alone only flushes SQL; the critical visibility condition is that the transaction has committed.

### Why Is Testcontainers Useful Though Optional?

If you want provider verification to go through a real PostgreSQL instance, Testcontainers spins up an isolated database for the test environment. That adds evidence for JPA mappings, migrations, and persistence **within test scope**. If you only need fast response contract verification, a team may replace unrelated dependencies with controlled fakes; this choice must remain consistent with the desired level of evidence.

A provider test should not be forced to connect to every real microservice. Using a real HTTP server to test the provider boundary is **different** from running a full-system end-to-end suite.

## 9. Handling Security, Context Path, and Test Configuration

### Security Filters

If `inventory-service` uses Spring Security, the verifier may receive `401 Unauthorized` even when the business endpoint returns the right body. Consider what belongs to the contract:

- If consumers send authentication headers, Pact interactions should represent valid requests (avoiding embedded production tokens or real secrets).
- If the goal is to test API authorization, provider tests need a test token/principal mechanism suitable for the test environment.
- If an external identity layer must be bypassed, use a narrowly scoped test profile configuration and test security in a dedicated layer.

**Never silently disable all security** and then claim the test proved the API operates correctly in a real secured environment.

### Context Path or Base Path

Suppose the application sets `server.servlet.context-path=/inventory`. The actual endpoint may then reside at:

```text
http://localhost:<port>/inventory/api/stock/SKU-42
```

Depending on how contracts and targets are structured, configure the appropriate base path or align paths between the Pact and the application. Do not blindly edit paths in the Pact just to mask a mismatch: first determine **the actual public path used by consumers**.

### Dynamic Port

Do not write:

```java
context.setTarget(new HttpTestTarget("localhost", 8080));
```

when Spring Boot runs with `RANDOM_PORT`. Connection failures or, worse, requests accidentally hitting **another application running on port 8080** can falsify results. Obtain the port from `@LocalServerPort`.

### Profiles and External Dependencies

A test profile like `contract-test` can swap database connections, queues, secrets, or external endpoints. The profile should preserve the real API behavior under verification and intentionally isolate out-of-scope infrastructure. If the profile alters serialization, mapping, or routing logic away from production, verification results may no longer represent the intended API.

## 10. Comparing Real HTTP with MockMvc and Other Testing Approaches

| Criterion | Pact `HttpTestTarget` + `RANDOM_PORT` | Pact `MockMvcTestTarget` | Consumer Test with Pact Mock Server |
|---|---|---|---|
| Subject under test | Provider implementation | Provider web layer via MockMvc | Consumer's HTTP client |
| Real HTTP socket | Yes | No | Consumer calls mock provider socket; real provider does not run |
| HTTP request originates from | Pact verifier | Pact/MockMvc in-process | Real consumer client |
| Response checked | Response from running Spring Boot server | Response from MVC test infrastructure | Sample response from Pact mock for consumer handling |
| Layers traversed | Embedded server, configured filters, routes, controllers, services, and wired dependencies | Spring MVC stack configured for MockMvc | Consumer adapter, HTTP serialization/deserialization, and response handling |
| Typical cost | Higher than slice tests; requires server startup | Usually lighter; depends on Spring context type | Usually focused and fast |
| When to use | Verifying contracts at an HTTP boundary close to the live app | Fast web-layer verification without a server socket | Proving the consumer actually emits the contracted requests |

`MockMvc` is not worthless: it can catch many mapping, validation, and JSON conversion bugs. The **difference** is the execution boundary: `HttpTestTarget` sends HTTP requests to a server listening on a port, whereas `MockMvcTestTarget` dispatches through the Spring MVC test API in-process.

If the goal is to verify routes, filters, and serialization as observed by an HTTP client, `RANDOM_PORT` is usually the right fit. If the goal is only to test an isolated controller slice with mocked dependencies, MockMvc can be more efficient.

## 11. Failure Scenarios and Finding the Root Cause

| Provider Verification Symptom | Possible Cause | What to Check |
|---|---|---|
| `Connection refused` | Server not running, wrong host or port | `@SpringBootTest(RANDOM_PORT)`, `@LocalServerPort`, `setTarget`, startup logs |
| Timeout | Server not ready, dependency blocking thread, network/test timeout | Thread dump/server logs, DB/queue, configured timeouts |
| Returns `404` instead of `200` | Wrong route/context path or fixture missing SKU | Actual request, Spring mappings, provider state, data commit |
| Returns `401`/`403` | Filter/authentication/CSRF not prepared appropriately | Token headers, test security profile, Spring Security filter chain |
| Returns `415` | Request `Content-Type` not accepted by controller | `consumes`, message converters, headers in Pact |
| Returns `406` | Response does not satisfy `Accept` header | `produces`, converters, and request headers |
| Returns `500` | Controller/service/DB failure | Server logs, exceptions, fixtures, and dependencies in test context |
| Status matches but missing field | DTO/Jackson naming changed or mapping missing | Actual JSON and fields required by consumer |
| Type error on `availableQuantity` | Provider returns string instead of integer | DTO, serializer, matching rules in Pact |
| Order-dependent flakiness | Unisolated state, uncommitted data, parallel tests | Fixtures, transactions, cleanup, and data namespacing |
| JUnit reports no interactions | Wrong provider name, Pact source, or selectors | `@Provider`, `@PactFolder`/`@PactBroker`, invocation count report |
| Green build but Broker has no result | Publish disabled or wrong provider version/token | Local test output and Broker publication config |

### Example Investigation of a `404` Error

The provider state `"SKU-42 has available stock"` ran, yet the verifier still received `404`. Determine:

1. Does `@State` match the exact name in the Pact interaction?
2. Did the fixture actually insert `SKU-42` into the datasource used by the server?
3. Did the transaction creating the fixture commit before the HTTP request was sent?
4. Is the target pointing to the port of the running application?
5. Does the real endpoint map `GET /api/stock/SKU-42`, or is it using a different context path?
6. Is a filter rewriting the path, redirecting, or returning `404` to hide security details?

Only after pinpointing the root cause should you fix the provider state, route, or implementation. Do not change the expected status in the contract from `200` to `404` just to pass the test when real consumers require a successful response.

## 12. Selecting Pacts from the Broker Instead of Local Files Only

Using `@PactFolder("pacts")` is convenient during development and diagnostics. When multiple teams develop independently, **Pact Broker** keeps contract sources and verification results tracked by version.

You can switch the Pact source to:

```java
@Provider("inventory-service")
@PactBroker
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderVerificationTest {
    // @BeforeEach, @State, and @TestTemplate keep the same HttpTestTarget mechanism.
}
```

You must configure URLs, credentials, and **consumer version selectors** suitable for the Pact JVM version in use. `@PactBroker` does not automatically pick the deployed consumer versions without a version selection policy. The real HTTP port is still provided by `@SpringBootTest(RANDOM_PORT)` and `HttpTestTarget`; the local vs. Broker contract source is a separate concern.

### Distinguishing a Passing Test from Deployment Evidence

- **Local provider verification PASS:** loaded Pact interactions matched the application under test.
- **Verification result published successfully:** Pact Broker recorded the verified Pact content and provider version.
- **`can-i-deploy` PASS per environment:** the Broker holds sufficient compatibility evidence for the relevant participant versions in the target environment.

Never jump from the first step to the last without published results and environment data. When a provider changes a response in a way that breaks older consumers, verifying the Pacts of active consumers and publishing under the exact version can stop breaking changes from rolling out.

In Pact JVM, a common CI configuration style is:

```properties
pact.verifier.publishResults=true
pact.provider.version=<immutable-provider-build-version>
pact.provider.branch=main
```

These are illustrative properties; pass them via the test runner per the library version in use and supply valid Broker credentials. `<immutable-provider-build-version>` is a placeholder to be replaced by an immutable version/commit matching the verified artifact, not committed verbatim as a shared value.

## 13. Integrating HTTP Provider Verification into CI/CD

A pipeline can be structured as:

```mermaid
flowchart TD
    A[Commit inventory-service] --> B[Unit + business tests]
    B --> C[Start Spring Boot RANDOM_PORT]
    C --> D[Load Pacts from Broker per selectors]
    D --> E[Provider states create fixtures]
    E --> F[HttpTestTarget verifies interactions]
    F --> G{HTTP response matches Pact?}
    G -->|No| H[Report mismatch + fix implementation/state]
    G -->|Yes| I[Publish verification result with provider version]
    I --> J[can-i-deploy for target environment]
    J --> K{Sufficient compatibility evidence?}
    K -->|Yes| L[Deploy + record deployment]
    K -->|No| M[Add verification / handle breaking change]
```

For the pipeline to be meaningful, ensure:

1. **Right Pacts loaded:** select contracts of consumer versions that must be supported; inspect how many Pacts and interactions actually ran.
2. **Right implementation tested:** run the HTTP server from the exact commit/artifact headed for release.
3. **Isolated fixtures:** provider states prepare independent data; no production databases or real tokens needed.
4. **Clear failure attribution:** distinguish HTTP connection errors, state setup errors, and response mismatches.
5. **Accurate version publication:** publish verification results if the workflow uses a Broker; do not use vague tags like `latest` in place of immutable versions.
6. **Block deployment when evidence is missing:** `can-i-deploy` checks the matrix by version/environment; never treat a green CI job alone as complete evidence.
7. **Out-of-contract tests:** run integration/smoke/E2E suites when needed to evaluate databases, Kafka, gateways, security, and business workflows.

### When Should Other Tests Run?

Provider verification over real HTTP proves **the contract at the HTTP boundary**. If reserving an item fails to deduct stock or a transaction fails after returning the response, add **business/integration tests**. If the response is right but production gateway routing is broken, add **smoke/E2E** in the deployment environment. If a Kafka event schema changes, use **message contract tests** and integration tests for asynchronous flows.

When teams use **Spring Cloud Contract** alongside Pact, Spring Cloud Contract can generate provider-side tests and stubs for consumers to test independently. Both approaches require defining the right HTTP boundary and managing contract versions; their specific annotations and APIs differ, so do not mix both tools' DSLs into the same test without deliberate design.

## 14. Step-by-Step Hands-On Exercise

Suppose you are tasked with verifying `inventory-service` without running a live `order-service`.

**Step 1 — Define the interactions the consumer needs.** Write or obtain a Pact for `GET /api/stock/SKU-42` returning `200` with a numeric `availableQuantity` field, plus a `404` branch for a non-existent SKU.

**Step 2 — Start Spring Boot over real HTTP.** Use `@SpringBootTest(webEnvironment = RANDOM_PORT)`. Do not hardcode a port and do not call controller methods directly as evidence for the HTTP boundary.

**Step 3 — Configure the Pact verifier.** Add `@Provider("inventory-service")`, declare the Pact source, inject `@LocalServerPort`, and call `context.setTarget(new HttpTestTarget("localhost", port))` in `@BeforeEach`.

**Step 4 — Prepare provider state.** Implement `@State` for available stock and non-existent SKU; fixtures must write data observable by HTTP requests.

**Step 5 — Run interactions.** Use `@TestTemplate`, `PactVerificationInvocationContextProvider`, and `context.verifyInteraction()`. Verify the expected number of interactions were selected, states ran, and response mismatches surface.

**Step 6 — Introduce a breaking change.** Rename DTO field `availableQuantity` to `stock` in a test branch of the provider. Verification for consumers still depending on the old field must detect the incompatibility per the contract.

**Step 7 — Restore and publish evidence.** Restore a compatible API or coordinate a consumer version upgrade, re-verify, and publish results to the Broker under the exact provider version if the pipeline uses a Broker. Check deployment readiness per environment with `can-i-deploy`.

**Step 8 — Complete the test layers.** Add integration tests for repositories and transactions, smoke tests for gateway routes, or message tests if Kafka is present. Never equate those pieces of evidence with Pact verification.

## 15. Mistakes to Avoid

**"Using `@SpringBootTest` guarantees real HTTP."** Not quite: you need a web environment with a server socket, such as `RANDOM_PORT` or `DEFINED_PORT`. The default does not guarantee the startup mode `HttpTestTarget` needs.

**"Just adding `@LocalServerPort` lets Pact find the server."** No: you must still pass that port into `PactVerificationContext.setTarget(...)`.

**"`@TestTemplate` verifies every interaction automatically."** No: the extension generates invocations and the method must call `context.verifyInteraction()`. You must also check that selectors/sources load the right interactions.

**"Provider state saved the data, so the HTTP request will surely see it."** No: account for transactions, commits, server-thread datasources, caches, and parallel execution.

**"Real HTTP means production database/Kafka was tested."** No: a real HTTP boundary can run with mock repositories or test containers; the scope of evidence depends on which components are actually wired.

**"Response matches schema means business logic is correct."** No: a numeric type matcher does not prove stock counts are accurate or order decisions are valid.

**"Green local test means evidence is on Pact Broker."** No: you must publish verification results under the exact version and check relevant consumer versions when deploying.

## 16. Pre-Acceptance Checklist for HTTP Provider Verification

| Question | What to Confirm |
|---|---|
| Is there a real HTTP server? | `@SpringBootTest(RANDOM_PORT)` starts cleanly and assigns a port |
| Does Pact hit the right app? | `HttpTestTarget("localhost", port)` uses the actual `@LocalServerPort` |
| Right provider participant? | `@Provider` matches the provider name in the Pact |
| Right contract source? | `@PactFolder` or `@PactBroker` and valid selectors |
| Are interactions actually verified? | `@TestTemplate` + extension + `verifyInteraction()`, expected invocation count |
| Are preconditions established? | `@State` names match and fixtures commit/isolate data |
| Are security/context paths accurate? | Requests pass through the expected filters and routes of the test profile |
| Is the response consumer-compatible? | Status, headers, body, matchers compared per Pact |
| Which dependencies does the test prove? | Explicitly state whether DB/broker are real or faked to understand limits |
| Is evidence usable in CI/CD? | Immutable provider version, published result, and proper compatibility gate |

**Takeaway:** Verifying over real HTTP in Spring Boot means having the Pact verifier **send contracted requests over a listening HTTP port** of the provider, and then comparing **actual responses** against consumer expectations. Combining `@SpringBootTest(RANDOM_PORT)`, `@LocalServerPort`, `HttpTestTarget`, `@State`, and `PactVerificationContext.verifyInteraction()` covers a meaningful HTTP boundary. These results become a reliable change-control mechanism across services when tied to version management, Pact Broker verification records, and appropriate CI/CD gates.
