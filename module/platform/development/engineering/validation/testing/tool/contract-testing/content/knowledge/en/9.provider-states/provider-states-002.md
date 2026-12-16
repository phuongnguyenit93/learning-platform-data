# Declaring `given` on the Consumer and Handling `@State` on the Provider

In **consumer-driven contract testing** with Pact, many interactions can only be verified when the provider is in a specific data state. For example, a consumer requests `GET /orders/ORD-42` and expects a paid order. If the provider's test database does not have order `ORD-42`, the real server will return `404`, even though the endpoint and `200` response handling code are completely correct. Conversely, if data is hardcoded in a shared database, tests may pass or fail intermittently because other tests mutate that data.

Pact uses **provider states** to solve this situation. **The consumer names the input condition using `given(...)`** when defining an interaction; **the provider implements that condition with a `@State` method** when running provider verification. This is coordination by *behavioral contract*, not the consumer commanding the provider to directly manipulate a specific database table.

This lesson belongs to the **Provider States** chapter, in the practical Java/Spring module using Pact, Pact Broker, and Spring Cloud Contract to write consumer interactions, verify providers, isolate data, manage versions, and integrate with CI/CD.

After this lesson, you will be able to:

- Distinguish a provider state name from the request, response, and sample values.
- Declare `given(...)` in the Pact JVM consumer DSL.
- Write `@State(...)` in a Spring Boot provider to prepare repeatable fixtures.
- Understand the principles of passing state parameters, multiple states, and dynamic values.
- Diagnose missing states, wrong states, dirty data, or tests targeting the wrong provider.
- Build a verification workflow that can run independently in CI.

## 1. The problem: same request, state-dependent response

Suppose `checkout-service` needs to display an order from `order-service`:

```http
GET /orders/ORD-42 HTTP/1.1
Accept: application/json
```

If the order is paid, the API returns:

```json
{
  "id": "ORD-42",
  "status": "PAID",
  "totalAmount": 125000,
  "currency": "VND"
}
```

But the same endpoint can return:

- `200 OK` if the order exists and the caller is authorized to view it.
- `404 Not Found` if the order does not exist.
- `403 Forbidden` if the caller lacks permission.
- `500 Internal Server Error` if an unexpected error occurs.

A consumer contract test for the success branch cannot assume the provider environment always has a `PAID` order. The interaction's precondition must be expressed:

```text
Given: order ORD-42 is paid
When:  GET /orders/ORD-42
Then: 200 + body has status PAID
```

In Pact, the `Given` clause becomes the **provider state name**, separate from the `When/Then` parts of the HTTP contract.

## 2. Four components of a Pact interaction

An HTTP Pact interaction should be read as follows:

| Component | Example | Role |
|---|---|---|
| **Provider state** | `order ORD-42 is paid` | Condition the provider must prepare before verification |
| **Request** | `GET /orders/ORD-42` | HTTP request the verifier sends to the provider |
| **Expected response** | `200`, `status = PAID` | Outcome the consumer needs the provider to satisfy |
| **Matching rules** | `totalAmount` is integer; `currency` exact `VND` | Criteria for accepting the actual response |

Provider state **does not replace the request**: `given("order exists")` does not automatically call the `GET` endpoint. Provider state also **does not prove the response is right**: a `@State` method can prepare data successfully while the API still returns bad JSON and provider verification fails.

Most importantly, **choose states that express business meaning**, without coupling the consumer to internal storage mechanisms:

- Do: `an order exists and has been paid`.
- Do: `customer CUS-7 has no saved addresses`.
- Avoid unless necessary: `insert row into orders_table using PostgreSQL sequence`.
- Avoid: `set mock repository to return the exact DTO expected by the assertion`, if the goal is testing a real HTTP provider and too much logic gets mocked out.

## 3. Consumer declares `given(...)` in Pact JVM

A Pact JVM interaction definition:

```java
@Pact(consumer = "checkout-service", provider = "order-service")
RequestResponsePact getPaidOrder(PactDslWithProvider builder) {
    PactDslJsonBody response = new PactDslJsonBody()
        .stringValue("id", "ORD-42")
        .stringValue("status", "PAID")
        .integerType("totalAmount", 125000L)
        .stringValue("currency", "VND");

    return builder
        .given("order ORD-42 is paid")
        .uponReceiving("checkout fetches a paid order")
        .path("/orders/ORD-42")
        .method("GET")
        .headers(Map.of("Accept", "application/json"))
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(response)
        .toPact();
}
```

The example uses Pact JVM classes such as `PactDslWithProvider`, `PactDslJsonBody`, and `RequestResponsePact`; it requires the `au.com.dius.pact.consumer:junit5` dependency, appropriate imports, and JUnit 5 configuration.

Key points to read:

1. `given("order ORD-42 is paid")` declares the **state name** in the contract.
2. `uponReceiving(...)` is the interaction description, **not the state name**.
3. `path(...)` and `method(...)` define the actual request to be sent.
4. `willRespondWith().status(200)` along with `body(...)` represent expectations from the consumer's perspective.
5. `integerType(...)` attaches a matcher to the response; `stringValue(...)` keeps exact expectations on appropriate fields.

**The consumer does not write `@State` to create provider data.** The consumer only states which scenario it needs. The provider team is responsible for mapping that scenario to data/test fixtures in the provider environment.

### Why name states in business language?

A name like `order ORD-42 is paid` helps readers understand the response condition, even if the provider changes storage from a relational database to an event store or a different aggregate. If state names contain repository/table details, internal changes create unnecessary pressure to modify contracts.

In real projects, generic names with parameters can be used to avoid creating one state name per ID; this is covered in Section 9.

## 4. Consumer test: mock server uses sample response, does not create a database

The `@Pact` method above is executed by the consumer against the Pact mock server. For example:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "order-service")
class OrderConsumerPactTest {

    // Contains @Pact getPaidOrder(...) as shown in the previous section.

    @Test
    @PactTestFor(pactMethod = "getPaidOrder")
    void readsPaidOrder(MockServer mockServer) {
        OrderClient client = new OrderClient(mockServer.getUrl());

        OrderView result = client.findById("ORD-42");

        assertEquals("ORD-42", result.id());
        assertEquals("PAID", result.status());
        assertEquals(125000L, result.totalAmount());
    }
}
```

`OrderClient` and `OrderView` are illustrative production/DTO classes defined by the application, not built-in Pact classes. The test must run the **real HTTP client**, pointing its base URL to `mockServer.getUrl()`; do not mock away the HTTP adapter being tested.

When the consumer test executes:

- Pact mock server starts from the interaction and returns the **sample response**.
- The consumer client sends the request to the mock server.
- Pact checks whether the client's request matches the interaction.
- JUnit verifies that the client reads the response and handles it properly.
- The Pact file is generated from the interaction.

**There is no call to `@State` on the provider side during this phase.** The `given(...)` line is stored in the Pact file to be used **later**, when provider verification runs against the real provider application.

## 5. Full flow from `given` to `@State`

```mermaid
sequenceDiagram
    participant C as Consumer Pact test
    participant M as Pact MockServer
    participant B as Pact file/Broker
    participant V as Provider verifier
    participant S as @State handler
    participant P as Real HTTP Provider
    C->>M: Declare given + request + response
    M-->>C: Return sample response to client
    C->>B: Generate/publish Pact
    V->>B: Fetch relevant Pact
    B-->>V: Interaction + provider state
    V->>S: Setup state by name and parameters
    S->>P: Prepare fixture data
    S-->>V: Setup complete
    V->>P: Send HTTP request recorded in Pact
    P-->>V: Actual HTTP response
    V->>V: Compare response against Pact matching rules
```

Thus, both sides use **the same state name**, but perform two different jobs:

- The consumer **defines a circumstance to verify**.
- The provider **creates that circumstance** on the real system in the test environment.

When Pact Broker is used, contracts and provider verification results must be linked to the corresponding consumer/provider versions. The Broker does not invoke `@State` itself; the provider verifier performs this task.

## 6. Provider handles the state name with `@State`

With Pact JVM JUnit 5 and Spring Boot, a provider verification test typically has this structure:

```java
@Provider("order-service")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    OrderFixture fixture;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(
            new HttpTestTarget("localhost", port, "/")
        );
    }

    @State("order ORD-42 is paid")
    void orderIsPaid() {
        fixture.ensurePaidOrder("ORD-42", 125000L, "VND");
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Classes `OrderFixture` and `ensurePaidOrder(...)` are written by the provider team. The provider test requires the Pact JVM `provider:junit5spring` dependency, imports, and compatible JUnit 5/Spring Boot versions. `@LocalServerPort` in this example is from the Spring Boot 3 package; older versions may use a different package name.

Important sequence:

1. Spring Boot runs the real application in the test context using a random port.
2. `@Provider("order-service")` matches the provider name in the consumer Pact.
3. `@PactBroker` points to where Pacts are read from, with URL and credentials configured separately.
4. `PactVerificationContext` uses `HttpTestTarget` pointing to the running provider instance.
5. Before an interaction, Pact finds the `@State` handler matching the `given` name.
6. The handler prepares the fixture; the verifier sends the HTTP request and checks the response.
7. The test fails if state setup fails or the response does not satisfy the contract.

Exact callback ordering and `@State` method scanning scope depend on the Pact/JUnit/Spring integration in use; place state handlers where the framework actually discovers them and avoid assuming behavior solely from the presence of an annotation.

## 7. Names must match: `given` and `@State`

In the example:

```java
// Consumer:
.given("order ORD-42 is paid")

// Provider:
@State("order ORD-42 is paid")
void orderIsPaid() { ... }
```

The two strings serve corresponding purposes. If the consumer changes it to `"order ORD-42 has been paid"` while the provider keeps the old string, the handler may not be found. A similar error occurs if the consumer writes `"an order exists"` while the provider only registers `"order exists"`.

| Consumer `given` | Provider `@State` | Outcome |
|---|---|---|
| `order ORD-42 is paid` | `order ORD-42 is paid` | Names match |
| `order ORD-42 is paid` | `order ORD-42 exists` | Mismatch |
| `an order exists` | `an order exists` | Names match; still must prepare right data |
| No `given` | Provider has extra handler | Handler is not required to run for that interaction |
| Two different states | Provider only has one handler | Risk of missing the second handler |

Do not fix a "state not found" error by deleting `given` just to let verification proceed. If the response requires paid data, removing the precondition creates an unstable test that accidentally relies on pre-existing data.

### Distinguish provider state name from provider name

`@Provider("order-service")` identifies **the API provider**. `@State("order ORD-42 is paid")` identifies **a provider scenario**. The two values have different roles and do not need to be similar.

## 8. What does a fixture prepare, and how much?

A good state handler prepares the **minimum data** so that the interaction's HTTP request puts the provider into the described scenario.

For example:

```java
@Component
class OrderFixture {
    private final OrderRepository repository;

    OrderFixture(OrderRepository repository) {
        this.repository = repository;
    }

    void ensurePaidOrder(String id, long total, String currency) {
        repository.deleteById(id);

        OrderEntity order = new OrderEntity();
        order.setId(id);
        order.setStatus(OrderStatus.PAID);
        order.setTotalAmount(total);
        order.setCurrency(currency);

        repository.saveAndFlush(order);
    }
}
```

This is **illustrative code**, dependent on the application's entities/repositories; it is not a built-in Pact helper. In a real project, `deleteById` could trigger foreign-key errors or be unsuitable for multi-table data; choose a consistent reset strategy.

Fixture design principles:

- **Idempotent:** calling setup multiple times does not produce duplicates or corrupt state.
- **Explicit:** creates `PAID` directly rather than depending on a record from another test.
- **Minimal:** does not set up an entire complex system if the interaction only needs one order.
- **Isolated:** uses a test database/schema, dedicated IDs, or an isolated data region.
- **Traceable:** when setup fails, logs indicate which state and which fixture failed.
- **Safe:** never operates on production databases or unauthorized external services.
- **Realistic:** does not mock out the whole controller if the goal is HTTP provider verification.

A `@State` method returning normally only proves the setup method finished; it does not prove the HTTP API will return `200`. Pact still has to send the request and verify the response.

## 9. Passing parameters to a provider state

When multiple interactions all say "an order exists" with different IDs, creating dozens of hardcoded `@State` names makes both consumer and provider hard to maintain.

Pact supports **provider state parameters**: the consumer defines a state name and parameters; the provider receives those parameters to prepare data. Exact syntax depends on the Pact JVM DSL/spec version in use.

Contract concept:

```json
{
  "providerStates": [
    {
      "name": "an order exists with status",
      "params": {
        "orderId": "ORD-42",
        "status": "PAID",
        "totalAmount": 125000
      }
    }
  ]
}
```

This is an **illustrative excerpt** of the provider states section in a Pact file; not a complete Pact JSON.

With a Pact JVM DSL that supports passing a Map to `given`, the consumer side can declare:

```java
.given(
    "an order exists with status",
    Map.of(
        "orderId", "ORD-42",
        "status", "PAID",
        "totalAmount", 125000
    )
)
```

The provider side receives parameters in the handler according to the Pact JVM version's API:

```java
@State("an order exists with status")
void prepareOrder(Map<String, Object> params) {
    String orderId = (String) params.get("orderId");
    String status = (String) params.get("status");
    Number amount = (Number) params.get("totalAmount");

    fixture.ensureOrder(
        orderId,
        OrderStatus.valueOf(status),
        amount.longValue()
    );
}
```

Points to remember:

1. The state name remains `an order exists with status`; the parameter map is not part of the name.
2. Keys `orderId`, `status`, and `totalAmount` form the **provider state setup interface**, not necessarily response fields.
3. The provider must validate required parameters, types, and valid values; avoid unchecked casts in production-grade code.
4. Deserialized JSON numbers may be represented by different `Number` subclasses; accepting `Number` and converting explicitly is safer than casting to `Integer`.
5. If your project's Pact JVM/DSL API represents state parameters differently, use the right overload and inspect the generated JSON.

**Parameters help reuse states, not automatically make dynamic matchers.** If the response expectation locks an exact `id = ORD-42`, the provider must still return that exact ID even if the state handler receives parameters.

## 10. Provider state is not a mechanism to pass entire sample payloads

An anti-pattern is stuffing the whole response body into provider state parameters:

```text
given("response body is exactly: { ... hundreds of fields ... }")
```

This turns provider state into remote stub injection, risking verification that merely checks whether the provider can echo back the exact data just injected. The consumer should not know the provider's tables, internal DTOs, or serializer.

Better:

```text
given: "an order exists with status"
params: { orderId: "ORD-42", status: "PAID", totalAmount: 125000 }

request: GET /orders/ORD-42
response: 200, id ORD-42, status PAID, totalAmount integer
```

The provider chooses how to construct valid state: repository, fixture builder, internal API, or a fake dependency for another integration port. What gets verified remains the **HTTP behavior** produced by the real provider application.

If test data contains dozens of attributes solely to pass deserialization, build a fixture factory with sensible defaults and override only the relevant few fields.

## 11. Multiple states and combined conditions

An interaction may require more than one condition, such as:

- Buyer `CUS-7` exists and is allowed to view the order.
- Order `ORD-42` exists and is paid.

Some Pact versions allow declaring **multiple provider states** in a single interaction. Idea:

```text
given: "customer CUS-7 exists"
given: "order ORD-42 is paid"

request: GET /customers/CUS-7/orders/ORD-42
response: 200
```

Each state can be prepared by a separate handler on the provider. However:

- Setup must be designed so states **do not destroy each other's data**.
- Do not assume handler execution order is a contract you can rely on unless your tool version guarantees and explicitly configures it.
- If one state depends on another, use a **composite state** like `customer has a paid order` to ensure fixture consistency.
- Check the Pact spec/version for supported state counts and how they compose in an interaction.

Example of a composite state:

```java
@State("customer CUS-7 has paid order ORD-42")
void customerHasPaidOrder() {
    fixture.prepareCustomer("CUS-7");
    fixture.preparePaidOrderForCustomer(
        "ORD-42", "CUS-7", 125000L
    );
}
```

Composite states can reduce reusability but increase clarity when related data must stay consistent. Choose based on business needs and fixture characteristics.

## 12. 404 scenario: state can mean "does not exist"

Not every state creates data. A consumer needs to verify the missing-order branch:

```java
@Pact(consumer = "checkout-service", provider = "order-service")
RequestResponsePact missingOrder(PactDslWithProvider builder) {
    return builder
        .given("order ORD-404 does not exist")
        .uponReceiving("checkout requests a missing order")
        .path("/orders/ORD-404")
        .method("GET")
        .willRespondWith()
        .status(404)
        .toPact();
}
```

Corresponding provider handler:

```java
@State("order ORD-404 does not exist")
void orderDoesNotExist() {
    fixture.ensureOrderAbsent("ORD-404");
}
```

Here `ensureOrderAbsent` may delete a pre-existing test record, reset the fixture, or use an ID guaranteed not to exist in an isolated data region.

**Do not write an empty `@State`** just because `ORD-404` is usually absent in development. If another test or seed script creates a colliding ID, provider verification for 404 may fail intermittently.

### Other state scenarios

| Consumer `given` | Corresponding provider setup | Example HTTP expectation |
|---|---|---|
| `order ORD-42 is paid` | Order exists, `status = PAID` | `200` and paid body |
| `order ORD-43 is pending` | Order exists, `status = PENDING` | `200` and pending body |
| `order ORD-404 does not exist` | Ensure that order does not exist | `404` |
| `customer CUS-9 has no orders` | Customer exists with no orders | `200` with empty list |
| `customer CUS-7 is forbidden to access ORD-42` | Data + access permissions configured properly | `403` if API publishes it that way |

The table only illustrates setting states for **actual committed API behavior**. Especially with `403`/`404` in security, status codes and resource-disclosure policies must follow the specific API, with no universal rule across all services.

## 13. Setup, teardown, and data cleanup

For provider states, setup normally happens **before sending the request**. Some Pact versions/integrations support **teardown state actions** after verification. Annotation APIs or hooks may vary; use them only after confirming compatibility with the Pact version you run.

Whether using Pact teardown or your test suite's own mechanism, handle:

- Database records created by the state.
- Files or object storage entries that might be generated.
- Caches/search indexes holding related state.
- Kafka messages or queues that the API might emit.
- Locks, reservations, or leases in dependent systems.
- Data left behind when a test fails mid-execution.

A solid strategy typically combines **idempotent re-preparation before each interaction** and **controlled cleanup after tests**. Never rely solely on cleanup: if a previous run aborted abruptly, the next run must still create valid state.

### Why `@Transactional` on the test does not always solve it

When a provider test uses `@SpringBootTest(webEnvironment = RANDOM_PORT)`, the HTTP request goes through the embedded server and may run on a different thread/transaction than the JUnit test thread. A transaction opened and rolled back in the test method **does not automatically wrap the HTTP request's transaction**.

This can cause two errors:

1. Fixtures created inside the test's uncommitted transaction are **invisible to the server thread**.
2. Data newly created and committed by the request handler **is not removed by rolling back the test thread**.

Thus, choose explicit transaction boundaries: fixture setup commits data so the server sees it, and after the test, reset the database or use isolated storage. For repository-based state handlers, ensure proper flush/commit timing.

## 14. Do not use uncontrolled shared data environments

Bad example:

```java
@State("order ORD-42 is paid")
void badSetup() {
    // Hope the staging database still has ORD-42 from yesterday.
}
```

This makes provider verification depend on data created by someone else. The next day, `ORD-42` may be deleted, have its status changed, or be reassigned to another customer.

Instead:

- Run the provider with a dedicated test database/schema.
- Use isolated IDs/namespaces if multiple jobs run concurrently.
- Create fixtures before the interaction and reset related links.
- Never update real production data just to prepare a Pact state.
- If the provider depends on external APIs, use controlled test doubles or test data at boundaries **outside the contract being verified**, avoiding mocking the provider endpoint itself.

### Parallelization and subtle issues

If two provider verifications both use `ORD-42`:

```text
Test A: setup ORD-42 = PAID
Test B: setup ORD-42 = PENDING
Test A: GET ORD-42 -> PENDING (fail)
```

This is a **fixture race condition**, not a real breaking change.

How to handle it:

- Do not run interactions that contend for the same ID/schema concurrently.
- Use provider state parameters to supply distinct IDs if the contract/fixture allows.
- Separate tenants/schemas/databases per worker.
- Build setup/cleanup helpers with dedicated keys and appropriate isolation policies.
- Avoid global caches that are not reset between interactions.

## 15. When should data be fixed vs. dynamic values?

In the `GET /orders/ORD-42` example, we know the ID, so a fixed fixture is easy to understand. However, a system might require database-generated IDs.

Pact has the concept of **provider state parameters** and, in supporting specs/versions, **provider state generators** to use values generated during setup in related requests or expectations.

Idea:

```text
given: "a paid order has been created"

provider setup:
  - create a new order
  - capture generated id
  - provide that id to verifier via supported mechanism

request:
  GET /orders/{generatedId}
```

Distinguish clearly:

- **State parameters:** consumer passes data into setup so the provider knows which scenario to create.
- **State handler return values:** provider can return dynamic values for generators, per the Pact version's supported API.
- **Matcher:** specifies acceptable response values; does not generate IDs itself.
- **Example:** sample value giving the consumer test a concrete request/response.

Do not assume that merely returning a `Map` from `@State` makes Pact substitute every string in the URL. Proper generator/mapping according to the Pact spec and runtime is required; when unnecessary, using fixed fixture IDs and deterministic state setup is simpler and more reliable.

## 16. Provider state does not couple the contract to internal implementation

The consumer understands the business fact "the order is paid", while the provider might implement it via:

- A database row with `status = PAID`.
- An event store containing a `PaymentCaptured` event.
- A cache combined with an external payment gateway.
- An aggregate reconstructed from multiple tables.

If the Pact state is simply named `order is paid`, the provider can change its storage layout without requiring the consumer to edit the contract. This is the advantage of **business-meaningful states**.

However, the provider state handler must prepare data through a path representative enough of production behavior. Using `@MockBean` to fake the entire `OrderService` and verify the controller returns hardcoded data protects only a very narrow slice of the provider. That may fit a unit-level check, but cannot substitute for full-endpoint verification as when running the real application.

Document in the project's technical docs how much of the system is started and which dependencies are replaced by test doubles.

## 17. Missing-state errors differ from response errors

When verification fails, distinguish carefully:

| Failure category | Symptom | Typical cause |
|---|---|---|
| `@State` not found | Verifier reports no matching state handler | `given` string differs from annotation, method not discovered |
| Setup throws exception | State setup fails before request | Repository, fixture, parameter, or external dependency error |
| Setup runs but request returns `404` | Data is invisible to HTTP server | Uncommitted transaction, wrong ID, wrong schema/DB, or stale cache |
| `200` response with wrong body | Provider does not satisfy contract | DTO, serializer, business logic, or matching rules |
| Flaky pass/fail test | Fixture depends on race/time/shared data | Missing isolation/cleanup |
| Verifier connection failure | Cannot send request to provider | Wrong `HttpTestTarget`, port, protocol, or service not ready |
| Zero interactions verified | Wrong Pact source/provider name/selector | Pipeline looks green because no real tests ran |
| State setup passes but targets mock provider | Target points at stub | Real provider application not tested |

Some versions have options to ignore missing state handlers or configure state changes separately. **Do not enable ignore-missing-states casually** just to turn tests green: it can turn a scenario requiring a fixture into a request relying on accidental data.

### Suggested investigation workflow

1. Identify the interaction and `given` string in the Pact file.
2. Verify the `@State` method matches the name, is registered, and actually runs.
3. Inspect parameters and setup results.
4. Confirm the provider HTTP instance receives/sees the created fixture.
5. Only then compare the actual request/response against Pact matching rules.
6. If failure is due to a contract change, identify affected consumers instead of tweaking fixtures to mask the failure.

## 18. `given` strings proliferate and need governance

A team can gradually accumulate:

```text
order exists
an order exists
there is an order
a paid order exists
paid order available
the order is paid
```

These names overlap in meaning yet differ as strings, forcing the provider to maintain a heap of methods with identical logic. State names are a **cross-team coordination interface** and need conventions.

Suggestions:

- Use business language: `a paid order exists`.
- Favor stability: do not change wording just for stylistic preference.
- Parameterize varying data: `an order exists with status`.
- Avoid embedding full sample requests/responses into names.
- If multiple consumers share a state, reuse the name and agree on the same semantics.
- If changing a state's meaning, review the impact on Pact versions being verified.

Internal helpers can let multiple state handlers call the same fixture service, but **do not merge semantically different state names** just because they touch the same `orders` table.

## 19. Is changing a state name or meaning a breaking change?

Suppose the current consumer Pact has:

```java
.given("order ORD-42 is paid")
```

And the provider only has:

```java
@State("order ORD-42 is paid")
```

The consumer changes it to `given("paid order exists")` and publishes a new version before the provider updates its handler. Provider verification may fail because the state cannot be found. This is a **break in the test coordination protocol between consumer and provider**, not necessarily a broken production API.

How to handle it:

1. Coordinate the new state name/parameters with the provider team.
2. During transition, the provider can support both names calling the same fixture helper if semantics are equivalent.
3. Run provider verification against the relevant Pact versions.
4. Remove the old handler only when no deployed/verified contract version needs it.

Also note: **renaming a state to make the test pass does not prove response compatibility**. Once the state is properly set up, Pact still has to verify HTTP behavior.

## 20. Provider states and security states

Some interactions require authorization:

```text
Given: customer CUS-7 owns order ORD-42
When:  GET /orders/ORD-42 with valid customer credentials
Then: 200
```

or:

```text
Given: customer CUS-9 does not own order ORD-42
When:  GET /orders/ORD-42 with CUS-9 credentials
Then: 403 (per API contract)
```

The provider must prepare **ownership data** and an appropriate test authentication strategy. State setup must not quietly grant overly broad permissions and turn every request into `200`.

- Tokens in Pact files should be test tokens or suitable placeholders, never real credentials.
- If using mock authentication at the security boundary, document which protection layers are actually verified.
- `@State` establishes data context; headers, bearer tokens, and HTTP responses still belong to request/response verification.
- Comprehensive access-control testing may require dedicated security/component tests beyond Pact.

A provider state defining "user has permission" does not prove authorization logic works if tests disable the entire security filter chain.

## 21. Relationship to message-based Pact

Pact also supports **asynchronous message contracts**. With message Pact, the consumer can similarly describe conditions using `given(...)`. During provider verification, the provider prepares the state and produces the **message payload and metadata** for the verifier to match.

Key differences:

| Aspect | HTTP Pact | Message Pact |
|---|---|---|
| After `@State` | Verifier sends request to HTTP provider | Verifier asks provider to generate the corresponding message |
| Output compared | HTTP status, headers, body | Message contents and metadata per contract |
| Target | HTTP/HTTPS target or equivalent test mechanism | Message test target/provider method/plugin depending on tool |
| Proves real broker delivery? | Not applicable | **No**, requires additional broker/adapter integration tests when needed |

Do not assume a message state handler substitutes for an HTTP handler if the two verification paths use different targets and lifecycles. The core meaning of `given` remains **preparing the circumstances under which the provider can produce the expected interaction**.

## 22. Pact Broker and CI/CD integration

Sample workflow:

```mermaid
flowchart TD
    A["Consumer writes given + interaction"] --> B["Consumer Pact test with MockServer"]
    B --> C["Generate Pact file"]
    C --> D["Publish consumer version to Broker"]
    D --> E["Pact Broker"]
    F["Build provider version"] --> G["Start provider + test database"]
    E --> H["Provider verifier downloads Pact"]
    G --> H
    H --> I["@State creates data per interaction"]
    I --> J["Verifier sends HTTP request to real provider"]
    J --> K["Compare response against matching rules"]
    K --> L["Publish verification tagged with provider version"]
    L --> E
    E --> M["Check compatibility before deploy"]
```

**Consumer pipeline** should:

- Run real HTTP client code against the Pact mock server.
- Generate and publish the Pact with an explicit consumer version.
- Avoid putting sensitive data into example values or state parameters.

**Provider pipeline** should:

- Fetch relevant Pacts, not just an arbitrary snapshot file.
- Start the exact provider build and test database.
- Configure the appropriate HTTP/HTTPS target.
- Execute state handlers against isolated fixtures.
- Run verification and publish results with an explicit provider version.
- Never treat `BUILD SUCCESS` with zero interactions executed as compatibility evidence.

**Pact Broker** stores Pacts, verification statuses, and version relationships to support deployment decisions. It does not set up the provider database itself. Mechanisms like `can-i-deploy` are only useful when version/verification data is published completely and accurately for the target environment.

## 23. Relationship to Spring Cloud Contract

Spring Cloud Contract (SCC) also lets you describe provider preconditions and generate tests/stubs from a contract DSL, but **the syntax and setup mechanism are not identical to Pact's `given(...)`/`@State`**.

- In Pact, the consumer typically declares provider states with `given(...)`, and the provider implements `@State` handlers during verification.
- In SCC, teams organize fixtures, base test classes, test modes, and generated provider tests according to SCC's design.
- Both require repeatable test data and real responses conforming to the contract.
- A stub consumed by the consumer is not proof that the real provider passed verification.
- Never copy Pact's `@State` annotation into an SCC project expecting generated tests to invoke it automatically.

The commonality lies in **separating test examples, preconditions, and provider behavior**, not necessarily sharing the exact API.

## 24. Case study exercise: two interactions, two states

`checkout-service` needs to verify two behaviors of `order-service`:

**Scenario A:** Order `ORD-21` exists and is paid; GET returns `200` and `status=PAID`.

**Scenario B:** Order `ORD-99` does not exist; GET returns `404`.

### Designing `given`

```java
// Interaction A:
.given("order ORD-21 is paid")
.path("/orders/ORD-21")
.method("GET")
.willRespondWith()
.status(200)

// Interaction B:
.given("order ORD-99 does not exist")
.path("/orders/ORD-99")
.method("GET")
.willRespondWith()
.status(404)
```

These are **abbreviated DSL snippets** showing state/request/response; place them inside a complete builder and add bodies/headers/matchers according to the API.

### Designing provider handlers

```java
@State("order ORD-21 is paid")
void preparePaid() {
    fixture.ensurePaidOrder("ORD-21", 300000L, "VND");
}

@State("order ORD-99 does not exist")
void prepareMissing() {
    fixture.ensureOrderAbsent("ORD-99");
}
```

### Checking each question

**Question 1.** If `@State("order ORD-21 is paid")` fails to run due to a name mismatch, does a `404` response prove the endpoint is broken?  
**No.** Fix the state setup before concluding there is a breaking change.

**Question 2.** Why does Scenario B still need a handler even though it creates no record?  
Because it must guarantee `ORD-99` **does not exist**, rather than depending on accidental data.

**Question 3.** Should the consumer directly know that the provider uses an `orders` table for setup?  
**No.** The consumer describes the business circumstance, and the provider chooses how to create the data.

**Question 4.** `@State` prepares the order properly, but the response returns `"amount"` instead of `"totalAmount"`. Should the test pass?  
**No**, if the Pact requires `totalAmount`. Setup and response comparison are two independent steps.

**Question 5.** Can A and B run in parallel against the same database?  
Yes, if fixtures and IDs are isolated; however, reset/cache operations must be checked so they do not interfere with one another.

**Question 6.** What must be checked when publishing results?  
The verified provider version, relevant Pact/consumer versions, the number of interactions actually executed, and the result status.

## 25. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Declaring `given` with no matching `@State` | Verifier lacks setup or fails | Add correctly named handler and ensure discovery |
| Relying on stale seed data without resetting | Flaky tests | Idempotent and isolated fixtures |
| Treating `@State` as an assertion | Misses HTTP response errors | Always run `verifyInteraction()` |
| Mocking the controller under verification | Real endpoint unprotected | Run real application; limit mocks to out-of-scope dependencies |
| Putting SQL table names in `given` | Consumer coupled to provider internals | Use business-meaningful state names |
| Not committing setup data for server thread | Provider GET cannot see fixture | Ensure transaction boundaries and visibility |
| Forgetting teardown/cleanup | Data leaks to other interactions | Controlled fixture reset and cleanup |
| Handler generates dynamic ID while Pact request uses fixed ID | Request returns `404` | Use deterministic IDs or valid generators |
| Using one shared ID across all CI jobs | Race conditions | Separate databases/schemas/IDs or serialize execution |
| Deleting `given` to avoid state-not-found | Test depends on unintended state | Fix name/handler/state parameters |
| Renaming provider state without coordination | Provider verification fails on new Pact | Manage state names as cross-team test interfaces |
| Verifying only one consumer | Misses other consumers' needs | Run relevant Pacts across real versions |
| Pointing provider verification at Pact MockServer | False pass against stub | Configure HTTP target to real provider |
| Passing build with zero interactions | Missing compatibility evidence | Monitor test count and Pact sources |
| Marking deploy safe before publishing results | Broker lacks verification for that version | Publish and inspect exact versions |

## 26. Checklist before bringing provider states to CI

- [ ] `given` names in consumer Pacts are business-meaningful, clear, and stable.
- [ ] Provider has matching `@State` handlers that the framework discovers and executes.
- [ ] If using state parameters, keys/types/values are agreed upon and the handler validates inputs.
- [ ] Each state prepares the exact required data, including **absent-record** states.
- [ ] Setup is idempotent, independent of prior data, and safe to rerun.
- [ ] A cleanup/reset strategy exists for databases, caches, and external resources.
- [ ] Transactions/flushes/commits guarantee the HTTP provider sees setup data.
- [ ] Parallel tests do not contend over fixtures/IDs/schemas.
- [ ] Security is not disabled and controllers are not mocked away unintentionally.
- [ ] `PactVerificationContext` targets the real provider application at the right version.
- [ ] `@TestTemplate` and `verifyInteraction()` genuinely execute against relevant Pacts.
- [ ] On failure, distinguish missing state, data setup, target, and matching-rule errors.
- [ ] Consumer Pacts and provider verifications are published with explicit versions to the Broker if using a Broker.
- [ ] CI relies on compatibility evidence for the exact version combination, not just build status.
- [ ] Business constraints beyond Pact matching rules have dedicated component/integration tests when needed.

**Remember:** `given(...)` is **the consumer's description of a precondition**, whereas `@State(...)` is **how the provider turns that description into real data in the test environment**. Both sides coordinate via state names and parameters, not internal database structures. When states are set up repeatably, the Pact verifier can send requests to the real provider and determine whether HTTP behavior remains compatible with the consumer. Data isolation, contract versioning, and Pact Broker/CI/CD integration make that verdict reliable enough for deployment.