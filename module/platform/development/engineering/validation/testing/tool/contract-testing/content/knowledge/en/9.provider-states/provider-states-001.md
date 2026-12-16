# What Precondition Is a Provider State?

In contract testing with Pact, an HTTP interaction is usually expressed in **Given – When – Then** form: *given a certain initial state of the provider, when the consumer sends a request, the provider must return a response that satisfies the contract*. The **Given** part is the **provider state**.

**A provider state is the name of a precondition in the provider environment that must be set up before verifying a Pact interaction.** For example: "order `O-700` exists", "customer `C-404` does not exist", or "product `SKU-01` is out of stock". It is **not** an HTTP request, a mocked response, or a command forcing the consumer to initialize data. The purpose of the state is to ensure the verifier can put the provider into the exact business scenario needed to test the API promise.

This lesson belongs to the **Provider States** chapter in the practical Java/Spring contract testing course using Pact, Pact Broker, and Spring Cloud Contract. We will clarify the concept, show when states are used, write `given(...)` on the consumer side and `@State` on the Spring provider side, organize isolated data, handle dynamic IDs, and integrate verification results into CI/CD.

## 1. What problem does a provider state solve?

Suppose `checkout-app` (consumer) calls `order-service` (provider) to read an order:

```http
GET /orders/O-700 HTTP/1.1
Accept: application/json
```

The consumer expects:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "orderId": "O-700",
  "status": "CREATED"
}
```

If **order `O-700` does not exist** in the test database, a correct `order-service` must still return `404 Not Found`. The verifier sees `404` and reports that the Pact does not match `200`. However, that is not necessarily a breaking integration change; it is very likely that **the precondition for the scenario has not been prepared**.

Provider state solves this problem:

```text
Given:  an order O-700 exists
When:   GET /orders/O-700
Then:   200 OK + JSON {orderId: "O-700", status: "CREATED"}
```

Before the verifier sends the GET request, the provider application must be in a state that allows the request to enter the **"order found" branch**. That is the responsibility of the provider state handler and fixture on the provider side.

If you want to test the not-found branch, you need a **different** precondition:

```text
Given:  order O-404 does not exist
When:   GET /orders/O-404
Then:   404 Not Found + error code ORDER_NOT_FOUND
```

Therefore, a provider state **does not define the entire contract**. It describes the background context required for the request in the Pact to be meaningful. The request, response, and matching rules remain separate parts of the interaction.

## 2. Distinguishing provider state from easily confused concepts

| Concept | Where does it live? | Which question does it answer? | Example |
|---|---|---|---|
| **Provider state** | Interaction metadata and provider-side setup | *What state must the system be in before the request?* | "`O-700` already exists" |
| **HTTP request** | Pact interaction, sent by the consumer | *How will the consumer call the API?* | `GET /orders/O-700` |
| **Expected response** | Pact interaction | *What does the consumer need the provider to return?* | `200` and order JSON |
| **Matching rules** | Pact interaction | *Which response values are acceptable?* | `orderId` is a string, `status` equals `CREATED` |
| **Fixture** | Provider setup code/database/test helper | *How is that state created?* | Insert order into the test database |
| **Consumer mock server** | Consumer contract test | *How do we test the client without running the provider?* | Pact mock server returns the sample response |

A provider state can be implemented in many ways: inserting data, setting up account permissions, creating a record in a business status, resetting a cache, or preparing responses from downstream services in the test environment. **The state name expresses business semantics**, not an SQL table name or helper name.

Using meaningful names ensures the consumer does not need to know whether the provider uses PostgreSQL, JPA, Redis, or another storage mechanism. The consumer states *the required condition*, and the provider decides *how to set up that condition*.

## 3. Lifecycle: when is a state used?

Pact has two phases to distinguish:

```mermaid
flowchart TD
    A[Consumer defines given + request + response]
    B[Consumer test calls real client against Pact mock server]
    C[Generated Pact file contains provider state name]
    D[Provider verifier reads local Pact or from Broker]
    E[Verifier invokes corresponding state handler]
    F[Fixture prepares provider data]
    G[Verifier sends HTTP to running Spring provider]
    H[Verifier compares status, headers, body against Pact]
    A --> B --> C --> D --> E --> F --> G --> H
```

### Consumer test phase

The consumer declares a state using `given(...)` in the Pact Java DSL. For example, `given("an order O-700 exists")` **does not make the Pact mock server write data into `order-service`'s database**. The mock server simulates the described HTTP response, while the consumer test verifies whether **the consumer's real client** sends the expected request and handles the response properly.

### Provider verification phase

The provider verifier reads the Pact, looks up the interaction's provider state name, invokes the registered handler, and then sends the real request to the provider. If setup does not create the right data or the application cannot see that data, verification can fail even though the request/response definitions are reasonable.

### What role does Pact Broker play?

**Pact Broker stores contracts, consumer/provider versions, and verification results.** The Broker is not where `@State` runs, does not insert orders automatically, and does not replace the test database. Handlers run in the **provider verification** environment regardless of whether the Pact is loaded from the Broker or a local folder.

## 4. Which preconditions should become a provider state?

A provider state is appropriate when **the same request or the same endpoint can lead to different outcomes depending on data and permissions in the provider**.

| Interaction to verify | Provider state should describe | Request | Illustrative expected response |
|---|---|---|---|
| Read an existing order | `an order O-700 exists` | `GET /orders/O-700` | `200` + order details |
| Read a missing order | `order O-404 does not exist` | `GET /orders/O-404` | `404` + `ORDER_NOT_FOUND` |
| Create an order when in stock | `customer C-101 exists and SKU-01 has stock` | `POST /orders` | `201` + order ID |
| Create an order when out of stock | `SKU-01 has no stock` | `POST /orders` | `409` + `OUT_OF_STOCK` |
| Cancel a shipped order | `order O-701 has been shipped` | `POST /orders/O-701/cancel` | Error code per API convention |
| Fetch data requiring permissions | `user U-10 can view order O-700` | `GET /orders/O-700` with appropriate auth | `200` or agreed response |

The expected responses in the table are **illustrative conventions** only. An API may choose different status codes; the contract must describe the exact agreement reached with the consumer.

Not every interaction needs a provider state. For example, a `GET /health` endpoint that purely returns a status independent of data may not have a `given`. Do not create fake states just to increase annotation counts; the purpose of a state is to describe preconditions that **actually affect behavior**.

## 5. Writing `given(...)` on the consumer side with Pact Java DSL

The consumer defines the interaction: the request must match what `checkout-app` actually sends and the response must match what the client needs to read.

```java
import au.com.dius.pact.consumer.dsl.PactDslJsonBody;
import au.com.dius.pact.consumer.dsl.PactDslWithProvider;
import au.com.dius.pact.core.model.RequestResponsePact;
import au.com.dius.pact.core.model.annotations.Pact;

@Pact(consumer = "checkout-app", provider = "order-service")
RequestResponsePact getExistingOrder(PactDslWithProvider pact) {
    return pact
        .given("an order O-700 exists")
        .uponReceiving("get an existing order")
            .method("GET")
            .path("/orders/O-700")
            .headers("Accept", "application/json")
        .willRespondWith()
            .status(200)
            .headers("Content-Type", "application/json")
            .body(new PactDslJsonBody()
                .stringValue("orderId", "O-700")
                .stringValue("status", "CREATED"))
        .toPact();
}
```

This is a **Pact declaration method** in Pact JVM style, not a complete runnable test class. A JUnit 5 consumer test also needs the Pact extension, the Pact mock server, and a call to the **real HTTP client** of checkout. For example:

```java
@Test
@PactTestFor(pactMethod = "getExistingOrder")
void canReadAnExistingOrder(MockServer mockServer) {
    OrderClient client = new OrderClient(
        RestClient.builder()
            .baseUrl(mockServer.getUrl())
            .build());

    OrderResponse response = client.findById("O-700");

    assertEquals("O-700", response.orderId());
    assertEquals("CREATED", response.status());
}
```

The example assumes `OrderClient.findById` is a production method that sends `GET /orders/{id}` and deserializes JSON, not a custom HTTP snippet written just for testing. You must complete the test class with `PactConsumerTestExt`, imports, dependencies, and appropriate JSON/HTTP client configuration; `RestClient` requires a Spring version that supports this API. If the project uses WebClient/Feign/RestTemplate, you should test the **adapter used in production**.

The two lines serve separate functions:

- `given("an order O-700 exists")` **names the background condition** for the provider side.
- `uponReceiving("get an existing order")` **describes the request behavior** so readers of the report understand which interaction is being verified.

`given` does not trigger a callback on the mock server itself. It is saved in the Pact as information for the provider verifier to use later.

## 6. Implementing `@State` in a Spring Boot provider

On the provider side, you must register a handler whose name matches the state from the Pact. Example Pact JVM JUnit 5 test running against a Spring Boot HTTP server:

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

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Provider("order-service")
@PactFolder("src/test/resources/pacts")
class OrderProviderContractTest {

    @LocalServerPort
    int port;

    @Autowired
    OrderContractFixture fixture;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("an order O-700 exists")
    void existingOrder() {
        fixture.resetOrders();
        fixture.insertOrder("O-700", "CREATED");
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Explanation:

1. `@Provider("order-service")` must match the provider name in the Pact.
2. `@PactFolder(...)` loads Pacts from a local source. If using Pact Broker, configure the corresponding Broker source; **the provider state logic does not change**.
3. `RANDOM_PORT` and `HttpTestTarget` ensure the verifier sends requests to the **real Spring application** started by the test.
4. `@State("an order O-700 exists")` matches the `given` name and runs setup before the corresponding interaction is verified.
5. `fixture.resetOrders()` and `fixture.insertOrder(...)` are project example code, **not Pact APIs**. They prepare the precondition.
6. `@TestTemplate` with `PactVerificationInvocationContextProvider` lets JUnit/Pact generate verification runs per interaction, while `context.verifyInteraction()` executes the HTTP check.

The example only illustrates the structure; to use it in a real repository, you must install Pact provider JUnit 5, Spring Boot Test, and your own fixture/database, and adjust build config, imports, and startup according to your versions. Never use a production server address or real database in provider verification.

### State handlers must guarantee the outcome, not just execute statements

If `fixture.insertOrder("O-700", "CREATED")` returns successfully but the HTTP server connects to a **different database**, the verifier still receives `404`. If the transaction has not committed, a request on another server thread/transaction may also fail to see the data. Therefore, what must be verified is that **the provider state is ready at the moment the request arrives**, not merely that the setup method was called.

## 7. Defining states for non-existence or business error cases

A state for "no data" is also an **active precondition**: you must guarantee the record genuinely does not exist. Do not simply skip inserting and hope the test database is empty.

Example provider with two independent states:

```java
@State("an order O-700 exists")
void existingOrder() {
    fixture.resetOrders();
    fixture.insertOrder("O-700", "CREATED");
}

@State("order O-404 does not exist")
void missingOrder() {
    fixture.resetOrders();
    fixture.ensureOrderAbsent("O-404");
}
```

The consumer defines the error interaction independently:

```java
@Pact(consumer = "checkout-app", provider = "order-service")
RequestResponsePact getMissingOrder(PactDslWithProvider pact) {
    return pact
        .given("order O-404 does not exist")
        .uponReceiving("get a missing order")
            .method("GET")
            .path("/orders/O-404")
        .willRespondWith()
            .status(404)
            .headers("Content-Type", "application/json")
            .body(new PactDslJsonBody()
                .stringValue("code", "ORDER_NOT_FOUND"))
        .toPact();
}
```

The two states above do not share an assumption that one interaction must run before the other. For inventory, access control, or order cancellation status cases, apply the same principle: each state must put the provider into a **reproducible business scenario**, with the right resources and permissions involved.

If you want to verify side effects such as sending a notification after deletion, that may belong in supplementary business/integration tests. Pact HTTP interactions primarily verify request/response at the boundary; provider states do not automatically make all side effects part of the verified contract.

## 8. How does a provider state differ from regular "test setup"?

In unit tests, we often call `@BeforeEach` or create fixtures for every test. Provider states also prepare data, but they have a **direct relationship with each interaction described by the consumer**.

| Mechanism | When/under what condition it runs | Appropriate purpose |
|---|---|---|
| JUnit `@BeforeEach` | Before each test/template invocation | Configure HTTP target, common setup |
| Pact `@State("...")` | When verifier processes an interaction with matching state name | Put provider into a specific business precondition |
| Helper/fixture | When called by a test or handler | Create/delete data, configure permissions or dependencies |
| Container/application setup | Before the suite or per environment lifecycle | Start DB, message broker, Spring app |

You should not put all state logic inside `@BeforeEach` and force every interaction to look at one giant dataset. That makes tests order-dependent, obscures which fixture relates to which interaction, and makes parallel execution difficult. `@BeforeEach` makes sense for common configuration; **`@State` expresses scenario-specific setup**.

However, each state is not required to have a separate database. Helpers/fixtures can be reused across multiple handlers, provided **the resulting state of each interaction is independent** and does not rely on leaked data from other interactions.

## 9. Parameterized states and dynamically generated values

When there are many similar cases, putting fixed IDs into state names like `an order O-700 exists` can be hard to scale. The Pact specification and Pact JVM in appropriate versions can support **provider state parameters** or **Provider State generators**, which are two distinct concepts.

### Provider state parameters

A state can be described semantically with parameters, for example:

```json
{
  "name": "an order with status exists",
  "params": {
    "orderId": "O-700",
    "status": "CREATED"
  }
}
```

This is a **conceptual representation** of a state in a Pact, not a complete file structure. When the verifier supports passing parameters, the handler can receive them for setup:

```java
@State("an order with status exists")
void orderWithStatus(Map<String, Object> params) {
    String orderId = (String) params.get("orderId");
    String status = (String) params.get("status");

    fixture.resetOrders();
    fixture.insertOrder(orderId, status);
}
```

Declaring parameters in the consumer Java DSL and callback signature support depend on the Pact JVM version; verify against the documentation of the version your project uses. The consumer **only describes the condition**, while the provider prepares it itself.

### Provider State generator

Another case is when **the provider does not know the ID ahead of time** because the database generates it automatically. When the handler creates the order and receives the actual ID, it can return a Map for the generator to use:

```java
@State("an existing order is available")
Map<String, Object> createOrderAndReturnId() {
    fixture.resetOrders();
    Order order = fixture.insertOrderWithGeneratedId("CREATED");
    return Map.of("orderId", order.getId());
}
```

With a Pact DSL/specification that supports generators, the request path can reference the expression `${orderId}`. The consumer test uses an **example** like `O-EXAMPLE` to call the mock server, while the provider verifier replaces the expression with the real ID returned from the state. This avoids hard-coding database IDs or relying on a prior interaction to create the order.

**Distinguish three things:**

- *State parameters* provide inputs so the handler knows which scenario to create.
- *Provider State generator* uses results returned by the handler to substitute values into supported positions of the interaction.
- *Matching rules* determine which response values are valid; a generator does not inherently validate ID type/format or business relationships if the contract has not described them.

Do not put the literal string `${orderId}` into a normal request assuming it will be substituted automatically: you need **generator metadata** produced by a supported DSL and understood by the verifier.

## 10. How to organize states for isolation and repeatability

Reliable provider verification does not require permanently fixed data; it requires **reproducible preconditions** every time an interaction runs.

1. **Each interaction is self-sufficient in data.** The state for `GET /orders/O-700` does not depend on a POST test creating the order having run beforehand.
2. **Reset or isolate data intentionally.** Use dedicated schemas, test databases, Testcontainers, or per-verification fixtures; avoid accidentally deleting data belonging to parallel tests.
3. **Manage transactions and commits.** HTTP requests may execute in a different transaction/thread than `@State` code; ensure data is visible.
4. **Watch out for external provider dependencies.** If the service calls inventory/payment, use controlled test doubles to reproduce the corresponding state without depending on unstable real systems.
5. **Keep setup short, meaningful, and idempotent when feasible.** Calling a state handler again with the same precondition should not destabilize the environment.
6. **Do not use real wall-clock time or uncontrolled randomness to decide outcomes** when they are not what the consumer needs to verify; use a test clock/seed or appropriate matchers.
7. **Clean up within the right scope.** Depending on the Pact JVM version, there may be a state teardown mechanism after the interaction. Whether using a teardown callback or fixture cleanup, avoid destroying data for concurrent verifications.

For example, in a system using a shared database: `fixture.resetOrders()` clearing the whole table may work in an isolated test database, but is **not appropriate** if multiple workers share that table. When running in parallel, prefer isolating schemas/containers or creating separate data namespaces, then cleaning up precisely what the interaction created.

### Should setup use HTTP or direct database access?

Both can be reasonable depending on test architecture:

- **Directly via repository/fixture** creates data quickly and controls state accurately; it must stay consistent with business constraints and transactions.
- **Via internal test-only APIs/commands** can reuse data creation rules, but must avoid turning setup into a long, brittle integration test.

State handlers are not required to send HTTP requests. And **never use another Pact interaction to prepare state**, as that breaks independence between interactions.

## 11. Common errors related to provider states

| Symptom | Possible cause | Resolution |
|---|---|---|
| Pact expects `200` but provider returns `404` | State did not create record, created wrong ID, or data not committed | Check state name, fixture, and actual DB used by HTTP server |
| Verifier cannot find state handler | `given` and `@State` names differ, or handler not registered | Compare exact names and Pact provider JUnit configuration |
| Test only passes when running the whole suite | Data leaked from a previous interaction | Set up all preconditions independently per interaction |
| Test passes sometimes and fails other times | State uses shared data, parallel runs, or time dependency | Isolate data, control clock, and clean up |
| "Does not exist" state occasionally returns `200` | Stale record not deleted or shared data namespace | Actively ensure the resource does not exist |
| Consumer mock test passes but provider verification fails | Mock does not run state handler; real provider lacks setup or API changed | Check provider-side state then compare actual response |
| Verifier sends sample ID instead of DB-generated ID | Generator not declared/unsupported, or wrong Map key | Check generator metadata, state callback, and Pact JVM version |
| State handler succeeds yet provider returns wrong result | Calling wrong server, wrong port/base path, or unstable external dependency | Check `HttpTestTarget` and provider environment |
| Zero interactions verified | Wrong Pact source/selector/provider name, or JUnit test not running | Check Pact discovery and actual verification run count |

When a failure occurs, classify it in order: **(1)** was the right Pact loaded, **(2)** was the handler invoked, **(3)** was the precondition visible to the real provider, **(4)** did the request/response break the contract. This avoids modifying provider business logic to mask a test setup bug.

## 12. Provider state, Spring Cloud Contract, and version management

**Pact** uses the `given` name in the contract to connect to `@State` callbacks during provider verification. **Spring Cloud Contract** typically has a team-managed contract DSL and generates provider tests or stubs; precondition data can be set up via base tests, fixtures, test framework setup, or corresponding configuration mechanisms. Both approaches require independent data, but **that does not mean Spring Cloud Contract uses Pact's `@State` annotation**.

In CI/CD using Pact Broker:

```text
Consumer CI:
  Real client + Pact mock server
  -> generate Pact with given / request / expected response
  -> publish Pact with consumer version

Provider CI:
  Fetch matching Pact from local or Broker
  -> start Spring provider and test database
  -> invoke state handler for each interaction
  -> verify HTTP response against real provider
  -> publish result with provider version

Before deploy:
  Evaluate compatibility of versions that will run together
```

Using Pact Broker and checks like `can-i-deploy` (when properly configured) helps detect breaking integration changes, but **only within the scope of Pacts and verified versions**. A state handler running successfully does not guarantee the entire API has no breaking changes; the request/response must be verified against the provider. Conversely, a provider returning an error due to an empty test database is not sufficient evidence that the production API broke the contract.

Version management also matters when editing states: renaming `given("an order O-700 exists")` before the provider has a matching handler will cause verification to fail. When a rename is needed, update the consumer Pact and provider handler in coordination, rerun consumer/provider tests, and publish the new contract and results under the proper versions.

## 13. Checklist: is a provider state truly a good precondition?

- [ ] State name describes a **business condition**, not a technical command or vague test name.
- [ ] State is necessary for the interaction to enter the **right behavior branch**.
- [ ] Consumer `given(...)` and provider `@State(...)` names match.
- [ ] Consumer test calls the real client through Pact mock server; does not expect mock server to populate the provider database.
- [ ] State handler creates sufficient data/permissions/dependency configuration for the request to execute.
- [ ] Data is committed/visible to the provider HTTP server before the verifier sends the request.
- [ ] Each interaction prepares its own preconditions without relying on interaction order.
- [ ] "Does not exist" states actively ensure the resource is absent, rather than skipping setup.
- [ ] Fixture and cleanup are safe for reruns and parallel execution without touching real databases.
- [ ] For dynamic IDs, Map keys/generators are properly declared and supported by Pact JVM.
- [ ] Matching rules, HTTP status, and body are still verified; states do not replace expectations.
- [ ] Provider tests actually execute and results are tagged with the proper version in Pact Broker if the pipeline gates deployment.

**Conclusion:** a provider state is a **named precondition for a Pact interaction**, answering *what state must the provider be ready in before receiving this request?* It bridges the business context described by the consumer with the data setup owned by the provider. When states are clear, independent, and reproducible, provider verification accurately reflects the contract compliance of the Java/Spring service instead of being governed by accidental test data.