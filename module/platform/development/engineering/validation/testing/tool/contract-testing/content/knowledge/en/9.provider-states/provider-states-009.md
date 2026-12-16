# Avoiding Order-Dependent Interaction Chains

In contract testing with Pact, a very easy mistake to make is writing interactions as a continuous story: **create an order → read the newly created order → delete that order**. This sequence feels natural because it mirrors how the system runs in real life. However, if the second test only passes when the first test has created data, or the third test only passes when both prior tests have run, the interactions have become **order-dependent interactions**.

Order dependency destabilizes provider verification: changing run order, rerunning a single interaction, executing in parallel, or altering data in the test environment can break tests even when the API has not changed. Worse, a sequence happening to pass once creates the false impression that **each endpoint's contract has been verified independently**.

For the Java/Spring ecosystem, the goal of a provider state strategy is ensuring every Pact interaction has **its own precondition, reproducible data, and an outcome independent of earlier interactions**. This lesson shows how to detect dependency chains, turn them into provider states, design isolated fixtures, configure Pact JVM/JUnit Jupiter, and distinguish contract tests from integration tests for both HTTP and asynchronous messaging.

## 1. Visualizing the bug with a POST → GET → DELETE chain

Suppose `order-service` exposes three endpoints:

| Operation | Request | Expected response |
|---|---|---|
| Create order | `POST /api/orders` | `201 Created` with order ID |
| Read order | `GET /api/orders/ORD-201` | `200 OK` with order data |
| Delete order | `DELETE /api/orders/ORD-201` | `204 No Content` |

An integration test might verify the full lifecycle:

```mermaid
sequenceDiagram
    participant T as Test
    participant API as order-service
    T->>API: POST /api/orders
    API-->>T: 201 + orderId=ORD-201
    T->>API: GET /api/orders/ORD-201
    API-->>T: 200 + order data
    T->>API: DELETE /api/orders/ORD-201
    API-->>T: 204
```

For an **order lifecycle integration test**, this sequence makes complete sense: one operation's output feeds the next operation's input. Yet if we split those three requests into three **Pact interactions** while leaving GET dependent on POST having run and DELETE dependent on GET/POST, contract verification becomes fragile.

A classic anti-pattern:

```text
Interaction A: POST /api/orders
    -> Accidentally inserts ORD-201 into database

Interaction B: GET /api/orders/ORD-201
    -> Passes only if A already succeeded

Interaction C: DELETE /api/orders/ORD-201
    -> Passes only if A ran and B left data intact
```

If C runs before B, GET may return `404`. If B runs before A, GET also returns `404`. If all three rerun without resetting the database, POST may return `409 Conflict` because the ID already exists. A test suite can stay "green" on a developer's machine while failing randomly in CI.

**Core principle:** Pact verifies interactions at the consumer–provider boundary. Never rely on a preceding interaction to create required data for the next interaction. Each interaction must be prepared by **its own provider state**.

## 2. How does a contract test differ from a workflow test?

Both questions below are valid, yet require different kinds of tests.

**Contract question:** "When the consumer sends `GET /api/orders/ORD-201` and the order exists, does the provider return `200` with the fields the consumer needs?"

**Workflow question:** "After a client creates an order, can it read, update, and delete that exact order?"

The first question can be verified by **one** Pact interaction with the precondition "order ORD-201 exists". The second requires checking side effects across multiple operations, better suited to integration tests or end-to-end tests.

| Aspect | Pact provider verification | Business-flow integration test |
|---|---|---|
| Unit tested | Single request/response or message interaction | Multi-step interconnected flow |
| Input data | Provider state prepared for the interaction | State can evolve across steps |
| Does GET require POST first? | No; GET has state "order exists" | Possibly, if testing lifecycle |
| Pass criterion | Provider satisfies Pact matching rules | System completes steps and persists right side effects |
| Interaction order | Never a requirement for a Pact interaction to pass | Part of the scenario under test |
| Primary bugs caught | Wrong method/path/status/headers/body/message | Broken transactions, workflows, cross-service coordination, persistence |

Contract testing is not meant to replace all integration tests. It adds a different layer of evidence: **whether each consumer communication expectation is honored by the provider**.

## 3. How do provider states solve the ordering problem?

In Pact, an interaction can declare a **provider state** by name and, when needed, parameters. For example:

```java
.given("order ORD-201 exists")
.uponReceiving("read an existing order")
.path("/api/orders/ORD-201")
.method("GET")
.willRespondWith()
.status(200)
```

The name `order ORD-201 exists` states the premise the verifier must ensure before sending the request. On the provider side, a `@State`-annotated method prepares the right data.

Instead of:

```mermaid
flowchart LR
    A["Interaction A: POST"] --> B["Interaction B: GET"]
    B --> C["Interaction C: DELETE"]
    C --> D["Order-dependent outcome"]
```

design it as:

```mermaid
flowchart TD
    S1["State: order does not exist yet"] --> A["Interaction A: POST"]
    S2["State: ORD-201 exists"] --> B["Interaction B: GET"]
    S3["State: ORD-201 exists"] --> C["Interaction C: DELETE"]
    A --> R1["Verify 201 + response"]
    B --> R2["Verify 200 + response"]
    C --> R3["Verify 204"]
```

Both B's and C's states **independently prepare the existing order**. A does not need to run beforehand. DELETE can delete the data during its interaction, yet B will still recreate the data in B's state when its turn comes.

We can express the principle as a formula:

```text
prepare(state_i) -> execute(request_i) -> verify(response_i)

The outcome of interaction_i must depend ONLY on:
    - the provider implementation under verification;
    - the prepared state_i;
    - request_i and matching rules_i.

It must NEVER depend on:
    - leftover side effects from interaction_(i-1);
    - the execution order chosen by the verifier;
    - manually seeded data from an earlier test run.
```

This is a **test design requirement**, not a promise that Pact will automatically wipe databases or isolate every interaction on its own.

## 4. Turning three interactions into three independent contracts

### 4.1. POST: state ensures an order can be created

The consumer wants to create a new order:

```http
POST /api/orders HTTP/1.1
Content-Type: application/json

{
  "customerId": "C-08",
  "items": [
    { "sku": "KB-42", "quantity": 1 }
  ]
}
```

The contract can describe provider state `customer C-08 can place an order` or `order creation is allowed`, where test data ensures customer/product validity with no conflicting constraints.

Example response:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "orderId": "ORD-201",
  "status": "CREATED"
}
```

If the system generates random order IDs, do not force every response to equal `ORD-201` just because of a fixture; use a UUID/format matcher or appropriate type matcher. What matters is that **POST has sufficient test conditions on its own to be processed**, without needing an earlier GET/DELETE.

### 4.2. GET: state pre-creates the order without calling the POST interaction

```http
GET /api/orders/ORD-201 HTTP/1.1
Accept: application/json
```

Provider state: `order ORD-201 exists`.

When preparing the state, the test fixture **writes test data directly** into controlled persistence or sets it up via a stable internal test mechanism. Never replay the *POST Pact interaction* to create the order. Even if real HTTP POST is the only practical way to construct complex entities, setup via an API must remain a controlled, repeatable preparation step—**never turning GET into a dependency on another interaction's outcome**.

GET must pass on its own:

```json
{
  "orderId": "ORD-201",
  "status": "CREATED",
  "customerId": "C-08",
  "totalMinor": 129000,
  "currency": "VND"
}
```

### 4.3. DELETE: state pre-creates the order again

```http
DELETE /api/orders/ORD-201 HTTP/1.1
```

Provider state: `order ORD-201 exists`, carrying the same premise as GET.

The contract verifies the HTTP response, e.g., `204 No Content`. If "after deletion, GET returns 404" is a business rule, maintain an integration test for the DELETE → GET sequence, or a dedicated provider test verifying the side effect. Never rely on the verifier happening to run GET after DELETE to test that consequence.

### Minimum state matrix

| Interaction | Provider state needed before request | Must another interaction run first? |
|---|---|---|
| POST create order | Valid customer and product; no conflict | **No** |
| GET existing order | `ORD-201` pre-created by fixture | **No** |
| GET missing order | `ORD-404` guaranteed absent | **No** |
| DELETE existing order | `ORD-201` pre-created by fixture | **No** |
| DELETE missing order | `ORD-404` guaranteed absent | **No** |

Every state must be a condition **already true before the request**, not a narrative of what "the previous step did".

## 5. Consumer-side Pact definitions

A consumer using Pact JVM can publish independent interactions. Abbreviated request/response DSL example:

```java
@Pact(consumer = "checkout-service", provider = "order-service")
public RequestResponsePact readExistingOrder(
        PactDslWithProvider builder) {

    return builder
        .given("order ORD-201 exists")
        .uponReceiving("checkout reads ORD-201")
        .path("/api/orders/ORD-201")
        .method("GET")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("orderId", "ORD-201")
            .stringValue("status", "CREATED")
            .integerType("totalMinor", 129000))
        .toPact();
}
```

Another interaction uses its own state:

```java
@Pact(consumer = "checkout-service", provider = "order-service")
public RequestResponsePact deleteExistingOrder(
        PactDslWithProvider builder) {

    return builder
        .given("order ORD-201 exists")
        .uponReceiving("checkout deletes ORD-201")
        .path("/api/orders/ORD-201")
        .method("DELETE")
        .willRespondWith()
        .status(204)
        .toPact();
}
```

These two methods are **interaction declarations**; a complete consumer test also needs the Pact mock server and calls to the consumer's real HTTP client. They neither call each other nor share static fields like `lastCreatedOrderId`.

The same state `order ORD-201 exists` can be reused because **every callback invocation must restore the environment to the desired premise**. "Reusing a state name" does not mean "reusing leftover data from the previous interaction".

### Avoid states expressing sequential steps

State names like:

- `after create order interaction`;
- `after previous request succeeded`;
- `second call in the workflow`;

are all red flags. They describe **test history**, not provider input conditions. Replace them with:

- `order ORD-201 exists`;
- `order ORD-404 does not exist`;
- `customer C-08 is authorized`;
- `order ORD-201 has status PAID`.

Business-meaningful state names let tests run in isolation, ease inspection, and decouple contracts from how Pact executes interactions.

## 6. Implementing provider states in Spring Boot with JUnit Jupiter

On the provider side, `@State` is the hook setting up conditions before the Pact verifier sends requests to the real API. The example below uses a dedicated test fixture.

```java
package com.example.order.contract;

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

@Provider("order-service")
@PactFolder("src/test/resources/pacts")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    OrderContractFixture fixture;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("order ORD-201 exists")
    void orderExists() {
        fixture.resetContractData();
        fixture.insertOrder(
            "ORD-201", "C-08", "CREATED", 129000L, "VND");
    }

    @State("order ORD-404 does not exist")
    void orderMissing() {
        fixture.resetContractData();
        fixture.ensureOrderAbsent("ORD-404");
    }

    @State("customer C-08 can place an order")
    void orderCreationAllowed() {
        fixture.resetContractData();
        fixture.insertCustomer("C-08");
        fixture.insertAvailableProduct("KB-42", 129000L, "VND");
    }
}
```

This illustrates Spring Boot 3.x and Pact JVM provider JUnit 5; `OrderContractFixture`, repositories, entities, and fixture methods are project components you implement. Projects using different framework/Pact versions may need adjusted package imports or configuration.

**Do not interpret `resetContractData()` as an arbitrary wipe of all data.** It must operate only within an isolated test database/schema/namespace. In shared databases or parallel runs, scope resets to owned records or use separate test environments.

### Component breakdown

- `@Provider("order-service")` must match the provider name in the Pact file.
- `@PactFolder` specifies a local Pact source; Pact Broker setups can use `@PactBroker` with matching config.
- `@SpringBootTest(RANDOM_PORT)` starts the real HTTP server in the test environment.
- `@BeforeEach` points `HttpTestTarget` at the Spring-assigned port.
- `@TestTemplate` and `PactVerificationInvocationContextProvider` drive verification per interaction.
- `context.verifyInteraction()` performs request/response matching.
- `@State` establishes pre-request data. This is what **eliminates order dependency**.

If you swap the execution order of GET and DELETE, each interaction is still prepared by its state callback. If one test fails, no other interaction relies on its leftover side effects to pass.

## 7. What properties make a good fixture?

A good provider state is more than "insert a row". It must satisfy several properties.

### 7.1. Repeatable

Calling setup multiple times must yield a predictable state. For `order ORD-201 exists`, the test must not break just because `ORD-201` was created in an earlier run.

Two common approaches:

1. Delete test data within an **isolated scope**, then recreate the record.
2. Perform a deterministic upsert on fixture-owned records while resetting related dependents like order lines, payments, or caches.

Both require defining **test ownership**. Upserting one parent row while ignoring child rows, caches, queue state, or stale data may fail to produce identical starting conditions.

### 7.2. Isolated

A `GET` interaction might be selected to run alone while debugging. It must get all required inputs from its own state.

Error-prone design:

```java
static String createdOrderId;

@State("order created earlier")
void orderCreatedEarlier() {
    // Assumes a prior POST interaction assigned createdOrderId.
    if (createdOrderId == null) {
        throw new IllegalStateException("POST must run first");
    }
}
```

Why it fails: the input condition relies on a variable populated by another interaction. Running `GET` alone or in parallel offers no guarantee that variable is set.

Alternative design:

```java
@State("order ORD-201 exists")
void orderExists() {
    fixture.replaceOrderWithKnownValues("ORD-201");
}
```

Here each state invocation prepares a deterministic record without borrowing an ID from an earlier interaction.

### 7.3. Visible to HTTP requests

In Spring Boot, the Pact JUnit test and HTTP handler can run on different threads/transactions. If the state callback saves an entity in an uncommitted transaction, the HTTP request may not see the record.

Counterproductive example:

```java
@Transactional
@State("order ORD-201 exists")
void orderExists() {
    repository.save(new OrderEntity("ORD-201"));
    // If the transaction has not committed before the HTTP request,
    // another request's handler may not see the entity.
}
```

Check **actual transaction boundaries**, not merely the presence of an annotation. Fixtures must commit and finish setup before the verifier sends the request. Using a repository with properly managed transactions, `TransactionTemplate`, or a committed setup mechanism works; never assume JUnit rollback spans HTTP requests hitting the server on another thread.

### 7.4. Non-interfering

If two interactions share a database/schema and one state wipes all rows while another is verifying, tests can still fail randomly even though each setup works in isolation.

Strategies:

- Use a dedicated database/container per verification job.
- Create separate schemas or namespaces per test worker.
- Partition fixtures by tenant or test-run ID.
- When isolation is infeasible, disable parallelism at the appropriate scope and enforce sequential resets.
- Never use production databases or shared test environments holding real user data.

**Disabling parallelism may hide flakiness temporarily, but does not fix an interaction depending on an earlier interaction.** Long-term, independent states remain the goal.

### 7.5. Sufficient to trigger the target business branch

If `DELETE` requires an order to be in `DRAFT` status to be deletable, a state named `order exists` may be too weak. It needs a concrete status, such as `order ORD-201 is DRAFT and deletable`.

Similarly, for authorization-controlled `GET`, configure the right user/tenant/role and authorization context. Test data violating business preconditions can yield `401`, `403`, or `409` responses unrelated to the HTTP contract shape under test.

## 8. Dynamic data: IDs, timestamps, and state parameters

One reason teams write order-dependent chains is wanting to pass an ID returned by `POST` into `GET`. In provider contract testing, resolve this by **pre-determining the ID in provider state** or using matchers for dynamic responses.

Example consumer declaring a parameterized state (illustrative Pact JVM syntax):

```java
.given("order exists", Map.of(
    "orderId", "ORD-201",
    "status", "CREATED"))
```

On the provider side, Pact JVM versions supporting state parameters pass them to handlers accordingly, for example:

```java
@State("order exists")
void orderExists(Map<String, Object> parameters) {
    String orderId = (String) parameters.get("orderId");
    String status = (String) parameters.get("status");

    fixture.resetContractData();
    fixture.insertOrder(orderId, "C-08", status, 129000L, "VND");
}
```

This illustrates parameterized provider state direction; exact binding and parameter types must be checked against your Pact JVM version.

Parameters avoid creating dozens of states with identical logic differing only by ID, yet **do not turn provider states into workflow steps**. Every invocation must still receive all parameters and set up data independently.

### When generated IDs cannot be controlled

If `POST` generates random UUIDs, the Pact response can verify ID type or format rather than locking a fixed ID. To test `GET` by ID, use a state that pre-creates a record with a known ID. Never make `GET` rely on a UUID produced by an earlier `POST` interaction.

### When a state spans multiple related records

Suppose `GET` order returns both customer details and line items. The fixture should provide a high-level setup helper:

```java
@State("order ORD-201 has two items")
void orderWithTwoItems() {
    fixture.resetContractData();
    fixture.insertCustomer("C-08");
    fixture.insertAvailableProduct("KB-42", 129000L, "VND");
    fixture.insertAvailableProduct("MS-10", 69000L, "VND");
    fixture.insertOrderWithItems(
        "ORD-201", "C-08",
        Map.of("KB-42", 1, "MS-10", 2)
    );
}
```

All preconditions live inside **one state setup**, rather than waiting for an earlier interaction to create customers or products.

## 9. What about an interaction with multiple provider states?

Pact lets a single interaction declare multiple states, depending on version and interaction type. For example, the contract might need both "customer C-08 exists" and "order ORD-201 exists".

However, if every state handler calls `resetContractData()`, a later handler may wipe data created by an earlier handler. When attaching multiple states to one interaction, design for **composability** of state setups.

Two design choices:

**One clear composite state**:

```text
"customer C-08 has order ORD-201"
    -> reset test scope
    -> create customer
    -> create order
```

**Multiple composable states**:

```text
"customer C-08 exists" -> upsert customer C-08
"order ORD-201 exists"  -> upsert order ORD-201

Neither handler destroys data created by the other.
```

If provider state setup requires a special execution order across multiple handlers, that signals a design flaw. For tightly coupled business conditions, a composite state is usually clearer. When combining multiple states, they must be **idempotent, composable**, and non-destructive to each other's preconditions.

## 10. Distinguishing setup, verify, and cleanup

An independent interaction needs both **pre-run preconditions** and **post-run side-effect management**.

```mermaid
flowchart TD
    A["Select a Pact interaction"]
    B["Prepare provider state"]
    C["Send real HTTP request"]
    D["Match response against Pact"]
    E["Clean data/restore test scope"]
    F["Ready to run any other interaction"]
    A --> B --> C --> D --> E --> F
```

Do not write setup callbacks while ignoring the effects of `DELETE` or `POST`. If one test deletes an order, other tests must be protected from losing data due to prior side effects. Approaches:

- State setup always resets the entire **test data scope** to the expected baseline before the request.
- After each interaction, run a safe cleanup hook supported and configured for your framework/verifier version.
- Destroy the test database/container after the suite, combined with independent state setup during runs.
- Use independent namespaces so one interaction's side effects never touch another's data.

Pact JVM supports provider state setup and, in appropriate versions, state teardown behavior. Yet never assume teardown runs automatically just because `@State` is declared; verify exact version semantics and test lifecycles.

**Cleanup does not replace setup.** If Test B passes only when Test A ran setup, even with cleanup afterward, order dependency remains.

## 11. Java/Spring-specific pitfalls

### 11.1. `@BeforeAll` seeding data once for the entire suite

If `@BeforeAll` creates `ORD-201` and a `DELETE` Pact interaction deletes it, a subsequent `GET` interaction fails. Using `@BeforeAll` to start stable resources like servers/containers makes sense; never use it to maintain mutable business data modified by interactions.

### 11.2. `@BeforeEach` does not automatically know provider state semantics

JUnit `@BeforeEach` sets the HTTP target or common baseline, **but does not replace** `@State` callbacks tied to specific business conditions in the Pact. If resetting databases in `@BeforeEach`, be careful with multiple states and other hooks, ensuring lifecycle ordering matches framework behavior.

### 11.3. Test `@Transactional` does not wrap HTTP requests as expected

When Spring Boot runs `RANDOM_PORT`, HTTP handlers execute on separate threads. Uncommitted setup data may remain invisible to the request transaction; test-thread rollbacks may not roll back HTTP-request side effects. Prefer explicit isolation + cleanup rather than trusting annotations to handle everything magically.

### 11.4. Repository or second-level caches holding stale data

Deleting a row in the DB does not always invalidate application caches. If the HTTP provider reads through a cache, fixtures must keep cache state synchronized with the DB or use predictable test cache configuration.

### 11.5. Asynchronous message consumers/producers

The provider might emit events when an HTTP request completes. If state setup or cleanup runs before async event handling finishes, tests become noisy. HTTP contract tests should bind requests/responses; message tests should check payloads/metadata emitted by deterministic triggers. Broker delivery, retries, idempotency, and eventual consistency require dedicated integration tests.

### 11.6. Reused Spring contexts

Spring Test caches application contexts across test classes. `@DirtiesContext` can force context recreation when genuinely needed, yet is expensive and **does not automatically reset external state outside the context**, such as PostgreSQL, Redis, or Kafka. Use it only when Spring context state itself is tainted.

## 12. For asynchronous messages, do not chain events by test order

Suppose `order-service` emits two message types:

- `OrderPlaced` when an order is created;
- `OrderCancelled` when an order is cancelled.

Risky design:

```text
Interaction 1: verify OrderPlaced
    -> store order ID or fake state in memory

Interaction 2: verify OrderCancelled
    -> can only emit event if Interaction 1 ran
```

A message contract typically asks: **can the provider produce a message with the payload/metadata the consumer expects in a defined scenario?** For `OrderCancelled`, set up the precondition "order ORD-201 exists in a cancellable state" directly before the message trigger, rather than waiting for an earlier `OrderPlaced` interaction.

Example provider state logic:

```java
@State("order ORD-201 can be cancelled")
void cancellableOrder() {
    fixture.resetContractData();
    fixture.insertOrder("ORD-201", "C-08", "PLACED", 129000L, "VND");
}
```

Then message provider verification invokes the mechanism generating `OrderCancelled` per contract. **Real message ordering**, duplicate delivery, retries, partition keys, and saga consistency must be tested using real brokers and system-flow tests. Never turn Pact message interactions into an assumed workflow.

## 13. Provider states and Pact Broker in CI/CD

Pact Broker manages contracts by consumer/provider versions alongside verification results. Provider states do not change versioning fundamentals: each provider build must verify relevant Pacts, tag results with the right version, and publish them if the pipeline is configured to do so.

```mermaid
flowchart TD
    A["Consumer test publishes Pact"]
    B["Provider CI fetches Pact"]
    C["For each interaction: prepare dedicated state"]
    D["Verify provider implementation"]
    E["Publish result under provider version"]
    F{"can-i-deploy for target environment?"}
    G["Deploy and record version"]
    H["Block or fix"]
    A --> B --> C --> D --> E --> F
    F -->|Compatible| G
    F -->|Mismatch or missing evidence| H
```

Flaky provider verification caused by leftover data makes CI/CD fail intermittently. Teams get tempted to skip tests or re-tag Pacts. The real fix is **stabilizing provider states**, removing inter-interaction dependencies, and rerunning verification on the exact build.

Deployed consumer versions and new Pacts needing support must be selected per your Pact Broker strategy. Even with right Pact selection, if state handlers cannot build independent data, results stay unreliable.

## 14. Diagnosing failures when reordering breaks tests

The table below distinguishes root causes:

| Symptom | Possible cause | Fix |
|---|---|---|
| GET passes after POST, fails alone | GET relies on data left by POST | Add `@State` pre-creating order for GET |
| Running DELETE first breaks GET | GET and DELETE share an unrestored record | Give each interaction setup and reset data scope |
| Second POST returns `409` | Unique key/ID remains from prior run | Clean fixtures or use distinct IDs and idempotent setup |
| Random CI failures in parallel runs | Two states edit the same DB/namespace | Isolate databases/schemas or control parallelism |
| HTTP returns `404` right after setup saved entity | Setup transaction uncommitted, request on another thread | Commit fixture before request and verify target DB |
| Passes locally, fails on CI | Fixture depends on pre-existing local data | Self-prepare test data without relying on environment state |
| Pact reports missing provider state handler | `given(...)` name differs from `@State` | Align state names and parameters |
| Stale response even after DB reset | Cache/queue retains state | Reset corresponding cache/queue scope |
| Multiple `@State`s in one interaction wipe each other | Non-composable handlers | Use a composite state or idempotent non-destructive handlers |
| Green test yet interactions skipped | Wrong Pact source or never executed | Check actual count of verified interactions |

### Quick debugging workflow

1. Identify the failing interaction and the provider state declared in the Pact.
2. Run that single interaction alone in the test environment; check whether all premises are present.
3. Inspect the actual HTTP response, provider state setup, and post-setup data.
4. Check whether side effects from an earlier interaction bled into the current fixture.
5. Check transactions, caches, isolation, and parallelism.
6. Ensure every interaction can re-prepare its state independently before reassessing contract mismatches.

When execution order affects tests, prioritize **fixing fixtures and separating test responsibilities** over bumping timeouts or adding retries. Retries merely obscure data dependencies and erode CI trust.

## 15. Where are create–read–delete chain tests still needed?

Not every chain is wrong. Chains are **what must be tested** when the goal truly is verifying a workflow.

Example integration test:

```java
@Test
void createReadDeleteOrderLifecycle() {
    String orderId = api.createOrder("C-08", "KB-42", 1);

    OrderResponse created = api.getOrder(orderId);
    assertEquals("CREATED", created.status());

    api.deleteOrder(orderId);

    assertEquals(404, api.getOrderStatusCode(orderId));
}
```

The example assumes a test client `api` and helpers. This test deliberately uses POST's output to call GET/DELETE because it verifies **side effects across multiple requests**. That differs from Pact provider verification where every interaction must stand alone.

Decision table:

| Question | Appropriate test type |
|---|---|
| Does GET on an existing order return fields the consumer uses? | Pact provider verification with "order exists" state |
| Does POST creating an order return contract status/headers/body? | Pact provider verification with "can place order" state |
| After POST, does GET see the newly created data? | POST → GET chain integration test |
| Does DELETE actually remove data and update cache? | Integration/component test |
| Does the cancel saga emit events and roll back stock properly? | Integration/E2E test with broker and persistence |
| Are there bugs on retried requests or duplicate messages? | Resilience/integration and idempotency tests |

In short, **do not abandon workflow testing**; place it in the right layer and keep Pact interactions independent so contract testing delivers its value.

## 16. Testing independence via order permutations

A useful mental test: "If I run the GET interaction before DELETE, or run GET completely alone, does the outcome change?"

With complete state setup, interactions should in principle verify cleanly in any order. This is a **design criterion**, not a demand to randomize execution automatically in every lesson or an assumption that Pact always uses random ordering.

Self-assessment matrix:

| Scenario | Expectation when state is right |
|---|---|
| GET alone | PASS |
| DELETE alone | PASS |
| GET → DELETE | Both PASS |
| DELETE → GET | Both PASS |
| POST → GET → DELETE | All three PASS |
| Rerun full suite | Consistent outcome |
| Run on fresh test database | Equivalent outcome |

If any row fails, check whether fixtures are genuinely isolated. Other causes are possible (API bugs, missing Pacts, environment config), yet data dependency is a strong suspect.

**Note:** Running in parallel against a shared DB, wiping the entire DB before each interaction can break concurrent interactions. Passing order permutations sequentially does not prove safety under parallel execution. Real parallelism requires real isolation.

## 17. Checklist for order-independent provider states

Before bringing Pact provider verification into CI/CD, verify:

- [ ] Every interaction has required premises expressed via provider states or a clear baseline.
- [ ] No interaction relies on IDs, static variables, database rows, or responses produced by another interaction.
- [ ] State callbacks establish deterministic, repeatable data.
- [ ] Any single interaction can run standalone without requiring prior interactions to execute.
- [ ] `given(...)` names match `@State` and reflect business conditions, not test sequence.
- [ ] Fixtures modify only test-owned data scope.
- [ ] HTTP requests can read committed data synchronized with caches.
- [ ] POST/DELETE side effects do not break preconditions of subsequent interactions.
- [ ] Multiple provider states in one interaction do not wipe each other's data.
- [ ] Parallel tests use isolated databases/schemas/namespaces or explicit sequential rules.
- [ ] Multi-step workflow behaviors are covered by separate integration/E2E tests.
- [ ] Actual count of executed Pact interactions is monitored in CI.
- [ ] Verification results publish under the exact provider version when using Pact Broker.
- [ ] Retries, timeouts, or fixed execution order are never used to mask unstable fixtures.

## 18. Case study exercises

### A. GET passes only after POST

A Pact has a POST interaction creating `ORD-201`, followed by a GET interaction reading `ORD-201`. When the verifier runs GET alone, the response is `404`.

**Question:** Should you enforce POST before GET or fix the provider state?

**Analysis:** GET must have an `order ORD-201 exists` state that creates `ORD-201` itself. Keep a POST → GET test in your integration suite if persistence of creation needs verification, but never use a POST Pact interaction as setup for a GET Pact interaction.

### B. DELETE breaks another test

A DELETE interaction deletes `ORD-201`. A GET interaction uses the same `ORD-201` with no state setup. GET passes only when run before DELETE.

**Analysis:** Add independent state setup for both GET and DELETE. Each interaction starts from `ORD-201` existing; test data is reset/recreated within a safe scope.

### C. State relies on a static variable

A consumer test assumes `createdOrderId` is captured from an earlier test and used for a GET path in another Pact.

**Analysis:** This is global-memory coupling. Use a deterministic ID in GET's state, or a state parameter passing the ID. Never make a later interaction depend on a variable populated by an earlier invocation.

### D. Interactions run in parallel on CI and fail randomly

Every `@State` begins with `deleteAll()` on the same schema. When two verifier workers run simultaneously, one wipes the other's records.

**Analysis:** `deleteAll()` is not isolation when data is shared. Use separate DBs/schemas or appropriate namespaces/transactions; if isolation is not yet possible, prevent parallel runs on that shared scope. Simple resets are safe only when the environment itself is isolated.

### E. State runs setup yet the API returns 404

`@State` calls `repository.save` with entity `ORD-201`. The JUnit test carries `@Transactional`; the HTTP server runs on a random port.

**Analysis:** Uncommitted data may be invisible inside the HTTP request's transaction. Fix transaction boundaries and fixtures so setup commits before the verifier calls the endpoint. Confirm matching datasource and cache.

### F. One interaction has two state handlers

An interaction requires "customer C-08 exists" and "order ORD-201 exists". Both handlers reset all test data before inserting their own record.

**Analysis:** Even though each handler is idempotent, the two handlers wipe each other's data. Use a composite state or make handlers composable without conflicting resets. Never rely on handler call order to salvage the design.

## Conclusion

**Avoiding order-dependent interaction chains** means making every Pact interaction a check with independent premises: prepare provider state → send real request → match response. Never take another interaction's side effect as an input condition, never rely on static fields or stale data from prior runs, and never assume verifier invocation order.

With Pact JVM and Spring Boot, `@State` describes test data per interaction; fixtures must be repeatable, isolated, and visible to HTTP handlers. Create–read–delete chains or multi-step message workflows still need testing, but in a dedicated integration/E2E layer. That way, provider verification runs reliably in CI/CD and provides trustworthy compatibility evidence for Pact versions managed in Pact Broker.