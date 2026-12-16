# Naming States After Preparable Data and Scenarios

In contract testing with **Pact**, an HTTP interaction contains more than a request and an expected response. Many interactions also declare a **provider state**: the condition the provider must be put into **before** Pact sends the request so verification is meaningful and repeatable.

For example, consumer `checkout-service` wants to check that `order-service` returns status `PAID` for a paid order. Running against an empty database, the provider may return `404` even if the endpoint has no bugs. Running against a shared database, the order might be altered by another test. Provider state solves this by expressing the input condition, such as **"order ORD-42 is paid"**, and binding that condition to a data-setup method in the provider's tests.

The design challenge lies in the state name: it should describe **data and business scenarios that the provider can prepare**, rather than function names, SQL, database structures, HTTP results, or test execution steps. Proper naming lets consumer and provider share contract meaning while evolving independently, especially when using Java/Spring, Pact JVM, Pact Broker, and CI/CD.

After this lesson, you will be able to write clear provider state names, decide when to parameterize states, map states to Java handlers, organize isolated fixtures, and avoid names that make tests brittle or irreproducible.

## 1. Provider state is a precondition, not an expected result

Distinguish three parts of an interaction:

| Part | Question it answers | Example |
|---|---|---|
| **Provider state** | What must be true **before** the request is sent? | `order ORD-42 is paid` |
| **Request** | How does the consumer call the provider? | `GET /v1/orders/ORD-42` |
| **Expected response** | What must the provider return when receiving the request in that state? | HTTP 200, `status = PAID` |

A provider state is not an HTTP status, not an expected body, and not an API that the consumer calls in production. It is a **test-environment agreement**: the consumer names the condition; the provider is responsible for preparing that condition during verification.

One way to visualize it:

```mermaid
sequenceDiagram
    participant C as Consumer Pact test
    participant B as Pact Broker
    participant V as Pact provider verifier
    participant F as Provider state fixture
    participant P as Real HTTP Provider

    C->>B: Publish pact with state "order ORD-42 is paid"
    V->>B: Fetch pact matching consumer version
    V->>F: Set up state "order ORD-42 is paid"
    F-->>V: Data prepared
    V->>P: GET /v1/orders/ORD-42
    P-->>V: HTTP 200, status PAID
    V->>V: Match response against pact
    V->>B: Publish verification result for provider version
```

Without provider states, data-dependent tests turn into "accidental-data tests" instead of contract checks. When states are named and configured properly, an interaction with the same logical condition can run reliably on laptops, CI, and across provider versions.

## 2. Good state names describe **preparable** conditions

A useful state name typically satisfies five criteria:

1. **States a precondition:** describes what exists or does not exist before the request, not execution commands or post-request outcomes.
2. **Meaningful at the business boundary:** the consumer understands the condition without knowing which provider table stores it.
3. **Specific enough to select a fixture:** the provider can deterministically create the data or configure dependencies.
4. **Stable across implementation changes:** migrating from JPA to JDBC or changing schemas does not force renaming the state.
5. **Distinguishes scenarios producing different responses:** does not reuse one vague name for `200`, `404`, and `409` if they require different preconditions.

Example on the same endpoint `GET /v1/orders/{id}`:

| Poor name | Why it is problematic | Suggested name |
|---|---|---|
| `setupOrder` | Describes a test action, unclear what state the order is in | `order ORD-42 is paid` |
| `return200` | Repeats the expected response, says nothing about data | `order ORD-42 exists and is paid` |
| `insert_orders_table` | Leaks schema/implementation | `order ORD-42 exists` |
| `scenario1` | Meaningless to readers or maintainers | `order ORD-42 is pending` |
| `customer-clicks-pay` | Describes consumer action, not provider condition | `order ORD-42 has a completed payment` |
| `no_data` | Vague: no orders, no users, or empty DB? | `order ORD-404 does not exist` |
| `databaseBroken` | Depends on how failure is simulated, unclear behavior | `payment dependency is temporarily unavailable` if deterministically preparable |
| `shouldThrowException` | Tied to provider code structure, not state | `order ORD-42 has a conflicting version` if testing version conflict |

State names do not have to be "pretty" in one particular language; teams may use Vietnamese or English. However, **consumer Pact and provider state handler must use the exact same name**, consistent in casing, punctuation, whitespace, and content. Do not name states after test sequence numbers or method names, because refactoring tests easily erases business meaning.

### A pragmatic naming formula

An easy pattern to apply:

```text
<business entity> + <identifier if needed> + <current condition>

order ORD-42 is paid
order ORD-404 does not exist
customer CUS-7 has an active subscription
inventory for SKU-9 is insufficient
payment for order ORD-42 already exists
user U-14 has no permission to view order ORD-42
```

For scenarios involving multiple entities, the name can describe relationships:

```text
order ORD-42 belongs to tenant TENANT-A
order ORD-42 has two shippable items
customer CUS-7 has no saved delivery address
payment PAY-11 has already been captured
```

The name does not need to contain every fixture value. Choose the attributes that **drive the behavioral branch** tested by the interaction. For example, "the order is paid" usually matters more than the creation timestamp, unless the timestamp determines the response consumed.

## 3. Moving from consumer behavior to a provider state catalog

Suppose `checkout-service` uses `order-service` with four behaviors:

```http
GET /v1/orders/ORD-42
GET /v1/orders/ORD-404
POST /v1/orders/ORD-42/confirm
GET /v1/orders/ORD-43
```

An initial state catalog:

| Interaction | Provider state | Data to prepare | Contract outcome |
|---|---|---|---|
| Read paid order | `order ORD-42 is paid` | Order `ORD-42` exists, status `PAID` | `200`, `status: PAID` |
| Read missing order | `order ORD-404 does not exist` | Ensure no order `ORD-404` exists | `404`, error code `ORDER_NOT_FOUND` |
| Confirm already-confirmed order | `order ORD-42 is already confirmed` | Order in a state disallowing re-confirmation | `409`, appropriate error code per API |
| Read pending order | `order ORD-43 is pending` | Order `ORD-43` exists, status `PENDING` | `200`, `status: PENDING` |

From this table, each state handler has a verifiable goal: prepare data so that **the specific request** enters the right provider branch. You do not need to populate the entire system's business data if fields are unrelated; however, you must create enough relationships and constraints for the controller/service to return the valid response.

For example, if `GET /v1/orders/ORD-42` also filters by tenant, `order ORD-42 is paid` may be insufficient: you must clarify which tenant owns the order and what identity the request carries. When behavior depends on tenancy, `order ORD-42 belongs to tenant TENANT-A and is paid` is clearer; or use a state name parameterized with tenant and orderId.

## 4. Distinguishing state, test data, and fixture implementation

These three concepts are related but distinct:

| Element | Content | Owner |
|---|---|---|
| **State name in Pact** | Logical condition the consumer needs for verification | Consumer defines need, both sides agree on meaning |
| **State parameters (if used)** | Concrete values such as `orderId`, `tenantId`, `status` | Described in Pact per supported Pact version |
| **State handler/fixture** | How to put provider into the logical condition: seed DB, configure downstream mocks, warm cache | Implemented by the provider in its tests |

The name `order ORD-42 is paid` does not force the provider to run SQL `UPDATE orders SET status='PAID'`. The provider can use a repository, call a data-preparation service, create fixtures via an internal test API, or use test doubles for appropriate dependencies.

This protects **provider autonomy**: if the database structure or ORM changes, the consumer Pact need not change as long as the condition "order is paid" and HTTP behavior match the agreement.

Conversely, do not name a state `orders.status = 'P'` just because the database column currently uses code `'P'`. That binds the contract to an implementation detail the consumer has no reason to know.

## 5. Pact JVM example: declaring state in a consumer test

A consumer contract test uses the Pact DSL to describe the interaction. Abbreviated Java example:

```java
@Pact(consumer = "checkout-service", provider = "order-service")
RequestResponsePact paidOrder(PactDslWithProvider pact) {

    PactDslJsonBody response = new PactDslJsonBody()
        .stringType("orderId", "ORD-42")
        .stringValue("status", "PAID")
        .integerType("totalCents", 125000L);

    return pact
        .given("order ORD-42 is paid")
        .uponReceiving("checkout reads an already paid order")
        .path("/v1/orders/ORD-42")
        .method("GET")
        .willRespondWith()
        .status(200)
        .body(response)
        .toPact();
}
```

Explanation:

- `given("order ORD-42 is paid")` states the **precondition** for provider verification to prepare.
- `uponReceiving(...)` describes the interaction; it is not the state name.
- `path(...)` and `method(...)` describe the request sent by the consumer.
- `stringValue("status", "PAID")` is a **response expectation**, not an instruction for the fixture to force a fake response.
- `stringType("orderId", "ORD-42")` allows ID values other than the example unless the contract constrains it more tightly.

The consumer test must run the **consumer's real HTTP client** against the Pact mock server to generate the Pact and verify how the client deserializes the response. Declaring `given(...)` does not grant the consumer permission to call the provider's repository directly. The provider state handler runs during **provider verification**, not when the consumer application runs in production.

### Two closely positioned names with different responsibilities

```text
Provider state:
  "order ORD-42 is paid"
  -> Condition existing before the request.

Interaction description:
  "checkout reads an already paid order"
  -> Action at the boundary and consumer intent.

Expected response:
  200 + status PAID
  -> Outcome the provider must satisfy.
```

Do not use the same string `shouldReturn200` for both the state name and the interaction description. When properly separated, testers can tell whether a failure stems from **data preparation** or from a **contract-violating response**.

## 6. Mapping state names to Java/Spring provider handlers

On the provider side, JUnit 5 with Pact JVM can read the Pact and run verification against a real Spring Boot server. Illustrative structure:

```java
@Provider("order-service")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderProviderPactVerificationTest {

    @LocalServerPort
    int port;

    @Autowired
    OrderStateFixture fixture;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("order ORD-42 is paid")
    void paidOrderExists() {
        fixture.ensurePaidOrder("ORD-42", 125000L);
    }

    @State("order ORD-404 does not exist")
    void missingOrder() {
        fixture.ensureOrderAbsent("ORD-404");
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

This is an example showing how responsibilities wire together, **not a standalone compilable file**: the project needs Pact JVM imports/dependencies, Spring Boot Test, Broker configuration, and an `OrderStateFixture` bean in test scope. Pact/Spring versions may differ in packages/imports or loader configuration; use the API matching your application's dependencies.

Key points:

1. `@State("order ORD-42 is paid")` **matches the exact name** the consumer put in the Pact.
2. The Java method name `paidOrderExists` can be renamed during refactoring **without altering the agreement**.
3. The fixture is owned by the provider, ensuring `ORD-42` is visible to the HTTP request.
4. Pact uses `@TestTemplate` to verify selected interactions, not merely to check that the Spring context starts.
5. Fixture data is prepared before the Pact request enters the HTTP server.

Pact Broker is solely a source to fetch contracts and a destination for verification results. **It does not run fixtures**, knows nothing about the provider's database design, and does not guarantee a state handler exists. Names in the Pact must be mapped accurately at provider runtime.

## 7. Fixture design: making states genuinely preparable

A very clear state name whose handler cannot actually create the matching state still leaves the contract unreliable. Therefore, when choosing a name, ask:

- What data represents this condition in the provider?
- Does the provider have permission to create/delete or simulate that data in the test environment?
- Does the data need to commit before the HTTP request?
- Do any downstream dependencies affect the execution branch?
- Does running the handler multiple times yield the same logical condition?
- If tests run in parallel, will this state conflict with another?

Example fixture interface:

```java
// Provider test component, not part of Pact API.
interface OrderStateFixture {
    void ensurePaidOrder(String orderId, long totalCents);
    void ensurePendingOrder(String orderId);
    void ensureOrderAbsent(String orderId);
}
```

Fixture method names can be action-oriented (`ensurePaidOrder`, `ensureOrderAbsent`) because **this is data-setup code**. By contrast, **provider state names in Pact** should describe observable conditions (`order ORD-42 is paid`). The two names serve two different audiences.

### 7.1. Handlers must guarantee the state, not just hope data exists

It is not enough to write:

```java
@State("order ORD-42 is paid")
void paidOrderExists() {
    // Hope someone else already created ORD-42 in the test database.
}
```

Even if verification passes by chance in one environment, it will fail if the database is reset. Handlers should establish or verify preconditions deterministically. For "does not exist" states, **not creating data** is not necessarily enough: a leftover record from a prior test may remain. `ensureOrderAbsent` must make the absence condition genuinely true in the test environment.

### 7.2. Idempotent setup enables safe reruns

Good state setup should be **idempotent with respect to test data**: calling it again does not alter the scenario unexpectedly.

For example:

```text
ensurePaidOrder("ORD-42", 125000):
  If an old test record ORD-42 exists:
    update/restore to required state or safely clean up record.
  If it does not exist:
    create ORD-42 with status PAID, totalCents 125000.
  Ensure required relationships exist.
  Finish commit before verification sends HTTP.
```

This is pseudocode describing required behavior; it prescribes no specific choice among SQL, JPA, JDBC, or REST setup endpoints. For data with foreign-key dependencies or business calculations, setup must create enough relationships for the endpoint to function normally.

### 7.3. Be careful with transactions when the server runs on a random port

When provider verification uses `@SpringBootTest(webEnvironment = RANDOM_PORT)`, the state handler and HTTP request usually run on **different threads**. A transaction on the test method may be uncommitted and invisible to the HTTP request.

```text
Test thread:
  @State -> repository.save(order) in uncommitted transaction
  Pact -> HTTP GET /v1/orders/ORD-42

Server thread:
  Controller -> repository.findById("ORD-42")
  -> record not visible -> 404
```

Therefore, prepare data in an appropriate transaction that is **committed before the handler returns**. A fixture implementation can use `TransactionTemplate`, a transactional service invoked properly through a Spring proxy, or another setup approach to ensure visibility.

Do not simply slap `@Transactional` onto the entire test class and assume HTTP requests will see uncommitted state. Likewise, a dynamic HTTP port does not isolate databases, Redis, caches, or brokers. Those resources must be set up and cleaned separately.

## 8. When should states be parameterized?

A team has dozens of Pacts for orders `ORD-42`, `ORD-43`, and `ORD-84`. Creating dozens of nearly identical names can make the catalog hard to manage:

```text
order ORD-42 is paid
order ORD-43 is paid
order ORD-84 is paid
```

If conditions differ only by ID or data values, consider using **parameterized states**, when supported by your Pact JVM, specification, and provider integration versions.

The name can then stay semantically stable:

```text
State name: "an order exists with status"
Parameters:
  orderId: "ORD-42"
  status:  "PAID"
  totalCents: 125000
```

An illustrative consumer declaration:

```java
.given(
    "an order exists with status",
    Map.of(
        "orderId", "ORD-42",
        "status", "PAID",
        "totalCents", 125000
    )
)
```

On the provider side, the handler can receive those parameters using the API of the Pact JVM version in use:

```java
@State("an order exists with status")
void orderWithStatus(Map<String, Object> params) {
    String id = (String) params.get("orderId");
    String status = (String) params.get("status");

    Number cents = (Number) params.get("totalCents");
    fixture.ensureOrderWithStatus(
        id, status, cents.longValue());
}
```

The example only illustrates **the parameterization concept and handler responsibility**; DSL syntax, map/parameter support, and value parsing must be verified against the actual Pact JVM version. Never assume every library version supports the exact same method signature.

### 8.1. When does parameterization help?

Parameterization fits when:

- The same type of precondition is reused across many `orderId` or `tenantId` values.
- Fixtures share similar setup logic, differing primarily in data.
- Values must match consistently between the interaction's request and prepared data.
- Tooling and version conventions already support state parameters.

It avoids duplicating handlers with identical logic, reduces coupling to fixed IDs in names, and yields more stable names when sample data changes.

### 8.2. When should separate state names be used?

Not every difference should be hidden inside parameters. For example:

```text
an order exists with status = PAID
an order does not exist
a user cannot access the order
inventory is insufficient for checkout
```

These are **different kinds of preconditions**, involving different setup logic and behavior. Using a single `scenario` state with dozens of flags like `exists=false`, `forbidden=true`, `simulateFailure=true` makes fixtures incomprehensible and unmaintainable.

A pragmatic rule: **parameterize differences in data; use separate names for differences in scenario meaning**.

## 9. State names must align with request and response without repeating them

An error-prone situation:

```text
State: "request returns 200"
Request: GET /v1/orders/ORD-42
Response: 200
```

This name does not help prepare data. The provider knows it should return 200, but not which order must exist or in what status. If the handler simply mocks a 200 response, tests may pass while controller/service fail to handle real data properly.

Better design:

```text
State: "order ORD-42 is paid"
Request: GET /v1/orders/ORD-42
Response: 200 + status PAID
```

The state states the fact **before the request**; the request states the observable action; the response states the API commitment. All three link together without duplicating each other's job.

Another note: `stringType("orderId", "ORD-42")` in the response only checks the string type during provider verification—it does not automatically guarantee the response ID equals the request ID. If the consumer relies on ID consistency, encode appropriate constraints or relational tests in your design. State names do not replace matchers.

## 10. Negative states must also be preparable

Provider states are not solely for happy paths. Error scenarios usually have data or conditions prior to the request:

| Scenario | Suggested state name | What the fixture must do |
|---|---|---|
| Resource does not exist | `order ORD-404 does not exist` | Remove/ensure no resource exists with that ID |
| Insufficient inventory | `inventory for SKU-9 is insufficient` | Set stock level below requested quantity |
| Payment already exists | `payment for order ORD-42 already exists` | Create an appropriately linked payment |
| Access denied | `order ORD-42 belongs to another tenant` | Prepare tenant ownership and consistent request identity |
| Order locked for editing | `order ORD-42 is locked for modification` | Set the business lock state used by the API |
| Stale version | `order ORD-42 has version 5` | Prepare record at version 5 for request sending an older version |

For data-driven errors, **do not simply mock the entire controller to return 404 or 409** if the goal is verifying real provider HTTP mapping and logic. Dependencies can be faked at appropriate layers when needed, but fixtures must preserve the processing path the Pact intends to test.

For hard-to-reproduce infrastructure failures, such as a temporarily down dependency, test doubles or fault injection can be used, but the state name should express the observable condition (`payment dependency is temporarily unavailable`), and you must recognize that such verification does not prove real production outages are handled in every case.

### Access permissions and tenancy

If the contract distinguishes `403` from `404` to avoid leaking resource existence, the provider state must be clear about both **data ownership** and **request identity**. Simply creating an order "not owned by user" without controlling the security context can yield inconsistent outcomes. When needed, define a dedicated state for "order belongs to another tenant" and configure the Pact request identity accordingly. Never put real tokens or sensitive user info into Pact fixtures.

## 11. Isolating state for parallel CI runs and order independence

A good state name does not guarantee stable tests if fixtures mutate shared data. Common risks:

- Two interactions both use `ORD-42`, one setting `PAID` and the other `PENDING`.
- Two CI jobs on the same database concurrently insert/delete the same primary key.
- A prior test leaves a cache entry causing the provider to read stale data.
- Fixture prepares DB A while the application server connects to DB B.
- The HTTP request runs before the setup transaction commits.
- A state handler runs again and inserts a duplicate violating a unique constraint.
- `@State` mutates a singleton or shared mock that subsequent tests do not reset.

Techniques that can be combined:

1. **Isolated test environment:** databases/schemas or Testcontainers separated per test suite/worker as needed.
2. **Deterministic data:** clear ID/tenant conventions, avoiding dependence on pre-existing data.
3. **Repeatable setup:** `ensure` or controlled upsert rather than blindly appending records.
4. **Appropriate cleanup:** clean state after an interaction or before new setup—especially for caches, message queues, and external resources.
5. **Commit before HTTP request:** ensure prepared state is visible from server threads.
6. **Order independence:** running any single interaction alone still gets the exact precondition.

If using Pact JVM teardown callbacks, check annotation mechanisms, lifecycles, and library version support; do not assume teardown always runs after every type of failure. When test data can be orphaned by killed processes, isolated/self-resetting environments become even more critical.

Dynamic HTTP ports prevent socket collisions, **but do not resolve database/Redis/message broker collisions**. That is why state names should map cleanly to explicit fixtures, and test environments need resource partitioning policies.

## 12. A provider state can be reused by multiple consumers

In a multi-service system, both `checkout-service` and `support-dashboard` may need the "paid order" state. There are two design options:

- **Shared business state name:** `an order exists with status`, with parameters, if both consumers genuinely share the same semantics.
- **Context-specific state name:** `order ORD-42 is paid and visible to tenant TENANT-A`, if one consumer requires distinct access rules or data.

Avoid creating states like `forCheckoutPact` or `supportTestCase3` merely to distinguish consumer origin. As consumers are added, the catalog accumulates states with identical data under test-coupled names, causing duplicated fixtures and confusion.

Still, do not force every consumer into one overly broad state. If two consumers verify different preconditions, distinct names can be more accurate, avoiding a handler that fabricates unrelated side conditions just to satisfy everyone.

### Managing state name changes

State names are recorded **inside published Pacts**, so renaming one is a test-interface change. If a provider removes an old handler before all relevant Pacts are updated, verification of older consumers may fail even though the HTTP API has not changed.

When renaming is necessary:

1. Identify Pacts using the old name within the version scope that must remain supported.
2. Add the new handler/alias on the provider if a transition period is needed.
3. Update consumer Pact tests and publish the new Pact under the consumer version.
4. Verify all Pacts required for deployed consumers.
5. Remove the old name only when no Pact needing verification references it anymore.

Pact Broker helps manage Pact versions and verification results; it **does not automatically translate state names** between consumer and provider. Managing the catalog and rename rollout remains the development team's responsibility.

## 13. Provider states and contract versioning in CI/CD

Example workflow:

```text
checkout-service CI:
  - Run consumer tests using real HTTP client and Pact mock server
  - Generate Pact containing state names/parameters
  - Publish Pact under consumer version to Pact Broker

order-service CI:
  - Build provider version P
  - Start provider tests with isolated state fixtures
  - Fetch Pacts via appropriate selectors from Broker
  - Map each state to provider handlers
  - Prepare state -> send HTTP -> match response
  - Publish verification result tagged with provider version P

Before deploy:
  - Cross-check consumer/provider versions and environments
  - Use can-i-deploy once compatibility data is complete
```

If a Pact declares `order ORD-42 is paid` but the provider has no matching handler, the failure is **missing state setup**. If the handler exists but creates wrong data, the failure is **fixture or isolation**. Only when state is right and the provider returns JSON violating matchers is there clear evidence of a **contract mismatch**. Classify accurately so nobody loosens matchers merely to make the pipeline green.

Do not treat a green provider verification as a guarantee that all business states have been tested. It applies only to **the interactions and states** present in the selected Pacts for the specific verified versions.

## 14. Relationship to Spring Cloud Contract

**Spring Cloud Contract** also allows defining requests/responses in a DSL and generating provider tests and consumer stubs. However, it **does not natively use Pact's `@State` naming mechanism**. Preparing data for generated provider tests usually lives in a base test class, setup methods, test configuration, or project-organized fixtures.

Shared mindset:

- Every test needs a **clear precondition**.
- The provider needs a way to **prepare that precondition**.
- Data must be independent of other tests and compatible with the tested request path.
- Stubs only simulate contract responses; **provider tests/verification** test the real provider.
- Results must be tied to the proper artifacts/builds in CI.

Key difference: in Pact, the consumer typically names states in the Pact and the provider maps them via state handlers; in Spring Cloud Contract, setup data links to generated tests and the DSL via SCC conventions. Never copy Pact's `@State` annotation into an SCC project expecting generated tests to invoke it.

## 15. Analysis exercise: naming from a vague requirement

Consumer requirement:

> "When confirming an order, I need to know that if the order is already cancelled, the API returns a conflict; while a pending order confirms successfully."

Start with two distinct interactions.

**Case A — cancelled order:**

```text
Provider state: order ORD-51 is cancelled
Request: POST /v1/orders/ORD-51/confirm
Expected response: 409 + error.code = ORDER_ALREADY_CANCELLED
```

**Case B — pending order:**

```text
Provider state: order ORD-52 is pending
Request: POST /v1/orders/ORD-52/confirm
Expected response: 200 + status = CONFIRMED
```

Key takeaways:

- State `order ORD-51 is cancelled` requires creating a **cancelled order before the request**, not calling the confirm API to trigger an error.
- State `order ORD-52 is pending` requires a **pending order**, not "response 200".
- Both requests hit the same operation, yet differing preconditions yield different behaviors.
- Fixtures must commit data and prevent the two tests from affecting each other.
- If using state parameters, the name can be standardized while preserving the distinction between `CANCELLED` and `PENDING`.
- If the API enforces confirmation rules per tenant, request identity and tenant fixture must be coordinated.

A useful mental check: **If you remove the entire expected response section and read only the state name, would the fixture author know what data to prepare?** If the answer is "no", the state name may still be too vague.

## 16. Provider state design checklist

Before publishing a Pact or wiring provider verification into CI:

- [ ] State name describes a **pre-request condition**, not an HTTP status code or test method name.
- [ ] Condition is written in **business language** understood by both consumer and provider.
- [ ] Name is specific enough for the provider to build the fixture and trigger the right branch.
- [ ] Internal database, ORM, table, transaction, or implementation details do not leak into the name if the consumer does not need to know them.
- [ ] Fixture data is consistent with paths, queries, headers, tenants, and IDs in the Pact request.
- [ ] State handler maps the **exact name** declared in the Pact.
- [ ] Fixture can rerun without relying on leftover data from previous test runs.
- [ ] "Does not exist" conditions are prepared actively, not just by skipping seeding.
- [ ] Transactions complete and data is visible to the HTTP server prior to verification.
- [ ] Isolation and cleanup plans exist for parallel execution.
- [ ] Parameterization is used only when it reduces duplication and library support is confirmed.
- [ ] Distinct business scenarios are not hidden under one vague state name.
- [ ] When renaming, legacy Pacts still requiring support keep compatible handlers during transition.
- [ ] Pacts and verification results are published with accurate versions, and CI verifies relevant interactions.

**Conclusion:** A provider state name is a testing agreement between **consumer needs** and **provider data-preparation capabilities**. Good names state specific, reproducible conditions decoupled from implementation details. Combining clear state names with isolated fixtures, Pact JVM provider verification, and Pact Broker version management gives teams much stronger evidence to detect breaking integration changes in Java/Spring while preserving independent development and deployment.