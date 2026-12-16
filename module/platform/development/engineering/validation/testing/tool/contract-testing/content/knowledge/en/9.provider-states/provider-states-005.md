# Preparing Existing, Missing, and Invalid Data Scenarios

A contract test can describe requests and responses accurately yet still yield erratic results if provider-side data is not prepared properly. Today `GET /v1/items/SKU-42` returns `200`, tomorrow it returns `404` because the record was deleted; a `POST /v1/reservations` scenario expecting business error `422` receives `500` because the test data store lacks the product being checked.

In Pact, a **provider state** is the name of the condition that must hold *before* the provider verification tool sends a request to the real provider. A state handler in the provider tests is responsible for establishing that condition. This lesson focuses on three common scenario categories:

1. **Existing and valid data:** creating the right records, relationships, and access rights so the request succeeds.
2. **Missing data:** actively ensuring the entity is absent from the query scope to verify `404` errors or agreed behavior.
3. **Invalid data:** creating an existing record that violates business rules, while distinguishing this from an **invalid request** sent by the consumer.

This topic belongs to the **Provider States** chapter in module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`. The practical goal is building repeatable provider verification in Java/Spring using Pact JVM, publishing results to Pact Broker, and applying similar data-isolation principles when using Spring Cloud Contract Verifier.

## 1. Provider state is not a response mock

An HTTP interaction in Pact might say:

```text
Given: "SKU-42 exists and is available in tenant-a"
When:  GET /v1/items/SKU-42
Then:  HTTP 200 with the item information
```

The **Given** part does not magically make the product appear in the database. The Pact provider verifier reads the Pact, locates the matching provider state handler, and runs it before the interaction. Then the tool sends the HTTP request to the provider under test and compares the actual response.

```mermaid
flowchart TD
    A[Consumer test generates Pact] --> B[Pact file / Pact Broker]
    B --> C[Provider verification]
    C --> D[Select interaction and provider state]
    D --> E[State handler prepares test data]
    E --> F[HTTP request to real Spring provider]
    F --> G[Controller -> service -> test data/gateway]
    G --> H[Actual HTTP response]
    H --> I[Compare against Pact and report]
```

Crucially, **the controller, request mapping, validation, serialization, and business logic under verification must still run for real**. The state handler only creates *test conditions*; it must not fabricate a fake response and bypass the controller just to keep contracts green.

### 1.1. Distinguishing three state categories

| Scenario type | What to prepare before the request | Illustrative HTTP expectation |
|---|---|---|
| Valid data exists | SKU-42 belongs to `tenant-a`, active, sufficient stock | `200` or `201` |
| Data missing | SKU-MISSING is definitely absent from `tenant-a` | `404` |
| Data exists but disallowed by business rules | SKU-BLOCKED exists with status `DISCONTINUED` | `422` per example contract |
| Invalid request | No "broken" data needed; request sends `quantity=0` | `400` per example contract |

**Status codes `400`, `404`, `409`, and `422` are API design choices**, not mandates imposed by Pact. This lesson uses `400` for request validation errors, `404` for non-existent SKUs, and `422` for discontinued items, but real systems must follow the conventions agreed between consumer and provider.

## 2. Running example: checkout and `inventory-service`

Suppose `checkout-service` (consumer) calls `inventory-service` (provider). The provider exposes two endpoints:

```http
GET /v1/items/{sku}
X-Tenant-Id: tenant-a
Accept: application/json
```

and:

```http
POST /v1/reservations
X-Tenant-Id: tenant-a
Content-Type: application/json
Accept: application/json

{"sku":"SKU-42","quantity":2}
```

Typical test record:

```text
tenantId       = tenant-a
sku            = SKU-42
status         = ACTIVE
availableUnits = 10
unitPrice      = 125000
currency       = VND
```

Create separate interactions instead of making one interaction "sometimes `200`, sometimes `404`":

| Interaction | Given | When | Then |
|---|---|---|---|
| Fetch existing SKU | SKU-42 exists, ACTIVE in tenant-a | `GET /v1/items/SKU-42` | `200`, item JSON |
| Fetch missing SKU | SKU-MISSING absent in tenant-a | `GET /v1/items/SKU-MISSING` | `404`, error JSON |
| Reserve successfully | SKU-42 exists, ACTIVE, enough stock | `POST` quantity 2 | `201`, reservation JSON |
| Reserve discontinued SKU | SKU-BLOCKED exists, DISCONTINUED | `POST` quantity 1 | `422`, error code `ITEM_DISCONTINUED` |
| Send invalid quantity | SKU-42 exists, ACTIVE | `POST` quantity 0 | `400`, error code `INVALID_QUANTITY` |

A Pact interaction does not test every possible provider error handler. Include in the Pact only the flows **the consumer actually calls or must handle properly**; testing every boundary validation outside consumer usage belongs in dedicated provider tests.

## 3. Designing states around business conditions, not responses

A good state name describes **the input condition**:

- `SKU-42 exists and is active in tenant-a`.
- `SKU-MISSING is absent from tenant-a`.
- `SKU-BLOCKED is discontinued in tenant-a`.
- `SKU-42 is available with at least two units in tenant-a`.

Poor names:

- `Return HTTP 200`.
- `Mock GET item response`.
- `Make Pact green`.
- `Throw validation exception`.

Poor names describe **the desired output** instead of the precondition. They encourage state handlers to tamper with responses or bypass real provider logic.

### 3.1. States are not steps in a sequential script

Avoid designing:

```text
Interaction A: create item SKU-42
Interaction B: retrieve item SKU-42 created by A
Interaction C: delete item SKU-42 after B
```

Pact provider verification does not guarantee interactions always run in a fixed order, and tests may run in parallel. Instead, **each interaction declares its own state and receives enough data to run independently**.

For `GET` on an existing item, the state handler actively upserts the item; for `404`, the handler actively deletes or ensures absence of the item. Never trust leftover data from another test.

### 3.2. States carry meaning the consumer understands

The consumer does not need to know whether the provider's table is named `inventory_items_v2` or `item_snapshot`. It needs to know business conditions like "product is active and in stock". The state handler is where **that condition is translated into concrete fixtures** within the provider's architecture.

When the provider changes how it stores data, the Pact can keep the same state name. The provider team updates fixture setup without forcing the consumer to understand internal database details.

## 4. Preparing existing and valid data

For an interaction that successfully retrieves SKU-42, the fixture must create enough data for the entire tested path.

For example, the test database has a record:

```sql
INSERT INTO inventory_item (
    tenant_id, sku, status, available_units, unit_price, currency
) VALUES (
    'tenant-a', 'SKU-42', 'ACTIVE', 10, 125000, 'VND'
);
```

This is only an SQL example; schemas, primary keys, constraints, and seeding methods must match the real provider. **Never run SQL examples directly against shared or production databases.**

In Java/Spring, a fixture service can expose a clean business-oriented API:

```java
@Component
class InventoryContractFixtures {
    private final InventoryTestRepository repository;

    InventoryContractFixtures(InventoryTestRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void upsertActiveItem(
            String tenantId,
            String sku,
            int availableUnits) {

        repository.deleteByTenantAndSku(tenantId, sku);

        repository.save(new InventoryItem(
            tenantId,
            sku,
            ItemStatus.ACTIVE,
            availableUnits,
            new BigDecimal("125000"),
            "VND"
        ));
    }

    @Transactional
    public void removeItem(String tenantId, String sku) {
        repository.deleteByTenantAndSku(tenantId, sku);
    }

    @Transactional
    public void upsertDiscontinuedItem(
            String tenantId,
            String sku) {

        repository.deleteByTenantAndSku(tenantId, sku);

        repository.save(new InventoryItem(
            tenantId,
            sku,
            ItemStatus.DISCONTINUED,
            5,
            new BigDecimal("125000"),
            "VND"
        ));
    }
}
```

`InventoryTestRepository`, `InventoryItem`, and `ItemStatus` are illustrative application types, **not Pact APIs**. When implementing with Spring Data/JPA, supply entity definitions, repositories, transactions, and key/cascade handling matching the real schema.

Crucially, each method must:

1. **Set deterministic values**, independent of pre-existing data.
2. Use the exact tenant and SKU of the interaction.
3. Be safely repeatable without creating duplicates/violating unique keys.
4. Commit early enough for the verifier's HTTP request to see it.
5. Never alter data belonging to other environments or tests.

### 4.1. "Data exists" does not equal "meets all conditions"

A SKU can exist in a table yet:

- belong to another tenant;
- be `DISCONTINUED`;
- have `availableUnits=0`;
- lack price/currency configuration;
- sit in a locked or unsynchronized warehouse.

If the Pact expects `201` when reserving stock, the fixture must satisfy **every condition needed for that outcome**, not just insert a bare row. If the state says "available with at least two units", the post-setup state must genuinely have at least two units in the exact data source the service reads.

## 5. Preparing missing data: absence must be a fact

The `GET /v1/items/SKU-MISSING` returning `404` scenario is often implemented lazily: "pick a weird SKU name that probably isn't there". Picking a strange name **does not guarantee** it won't appear in a test DB, cache, or seed data from another run.

The state handler must actively make the absence condition true:

```java
@State("SKU-MISSING is absent from tenant-a")
void missingItem() {
    fixtures.removeItem("tenant-a", "SKU-MISSING");
}
```

**Note:** The method above only handles the repository/table known to the fixture. If the provider uses a read-through cache or search index, ensure those layers no longer hold the record either. Never overlook an important data source that would cause the endpoint to return `200`.

### 5.1. Different variants of "does not exist"

| Situation | Meaning | Must they share the same HTTP status? |
|---|---|---|
| SKU absent from every tenant | Globally non-existent | Depends on API, usually `404` |
| SKU exists only in tenant-b | Non-existent **for tenant-a** | Can be `404` to avoid data leakage |
| SKU soft-deleted | Row remains yet hidden from caller | Policy-dependent, often `404` |
| SKU out of stock | SKU exists with `availableUnits=0` | Should not be called "missing" |
| SKU exists but caller unauthorized | Access permission issue | `403` or `404` per anti-enumeration policy |
| Malformed SKU path | Invalid request | Can be `400`; do not conflate with `404` |

A state named `SKU-MISSING is absent from tenant-a` **only asserts absence within the query scope**. Do not infer the endpoint must use `404` for both "unauthorized" and "soft-deleted" if those two cases were not agreed upon between consumer and provider.

### 5.2. Never mock "find" methods to always return empty

Replacing `InventoryService.findItem(...)` with a mock returning `Optional.empty()` may produce a `404` response while skipping:

- tenant filtering;
- soft-delete criteria;
- entity → domain mapping;
- access/authorization checks;
- real database queries.

If the contract's goal is verifying full inbound HTTP and provider data-selection rules, use a real test DB/fixture. Mocking repositories/services makes sense only when the team **intentionally narrows the verification boundary**, with separate tests covering what was replaced.

## 6. Invalid data: distinguishing business state from malformed requests

The phrase "invalid data" often mixes three distinct categories:

1. **Invalid request:** input on the wire violates schema, types, or input constraints.
2. **Valid entity whose business state disallows the operation:** discontinued, out-of-stock, or locked SKU.
3. **Corrupt/inconsistent internal data:** missing foreign keys, invalid enum values, broken timestamps, negative prices prohibited by schema.

These should not be lumped into the same provider state.

### 6.1. Invalid request: Pact describes the input; state prepares background if needed

Interaction `POST /v1/reservations` with body:

```json
{
  "sku": "SKU-42",
  "quantity": 0
}
```

Suppose the API requires `quantity >= 1` and returns `400` with:

```json
{
  "code": "INVALID_QUANTITY",
  "message": "Quantity must be positive"
}
```

The error is in **the request body** described by the consumer test, not a "corrupted" product to seed. The provider state can still be `SKU-42 exists and is active in tenant-a` so an unrelated `404` does not mask the validation step.

If validation runs before DB access, the scenario might need no provider state at all. Depending on provider architecture, express that decision via appropriate Pact interactions and test setup, without inventing redundant states just for show.

### 6.2. Entity exists but fails business preconditions

With a valid body:

```json
{
  "sku": "SKU-BLOCKED",
  "quantity": 1
}
```

State:

```text
SKU-BLOCKED is discontinued in tenant-a
```

Data:

```text
tenantId       = tenant-a
sku            = SKU-BLOCKED
status         = DISCONTINUED
availableUnits = 5
```

Per the example contract, the provider returns `422`:

```json
{
  "code": "ITEM_DISCONTINUED",
  "message": "This item is no longer available"
}
```

State handler:

```java
@State("SKU-BLOCKED is discontinued in tenant-a")
void discontinuedItem() {
    fixtures.upsertDiscontinuedItem(
        "tenant-a",
        "SKU-BLOCKED"
    );
}
```

Here **the SKU must actually exist**; if the handler deletes the SKU, the endpoint may return `404`, failing to verify the `ITEM_DISCONTINUED` error branch.

### 6.3. Truly corrupt internal data

Suppose the database enforces `available_units >= 0`, yet you want to test whether the system survives a `-1` record. You should not **disable production constraints in the test DB just so a fixture can insert anomalous rows**, because that turns the verification environment into a different provider.

Instead, identify where the invalid state originates:

- If it comes from an **upstream system response** the provider must tolerate, fake the upstream adapter to return malformed data.
- If it is an internal impossibility prevented by schema, prefer unit/integration tests for defensive checks rather than forcing a provider state.
- If legacy data can genuinely hold inconsistencies, prepare fixtures via legitimate paths or a test environment matching real schema/reproduction capability, then verify the agreed behavior.

Never declare "providers always return `422` for all invalid data"; responses depend on **error source, detection layer, API policy, and business state**.

## 7. Defining Pacts for the three main branches

Pact JVM consumer tests describe the interactions `checkout-service` actually needs. The snippets below illustrate common DSL APIs; check them against your **pinned Pact JVM version**, especially matcher/`@Pact` overloads and Pact Specification format.

### 7.1. Item exists: HTTP 200

```java
@Pact(consumer = "checkout-service")
RequestResponsePact itemExists(PactDslWithProvider p) {
    return p
        .given("SKU-42 exists and is active in tenant-a")
        .uponReceiving("checkout reads an available item")
        .path("/v1/items/SKU-42")
        .method("GET")
        .headers(Map.of(
            "X-Tenant-Id", "tenant-a",
            "Accept", "application/json"
        ))
        .willRespondWith()
        .status(200)
        .headers(Map.of(
            "Content-Type", "application/json"
        ))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-42")
            .integerType("availableUnits", 10)
            .stringValue("currency", "VND"))
        .toPact();
}
```

`integerType("availableUnits", 10)` primarily protects integer typing, **not necessarily requiring the exact value 10**. If the consumer relies on minimum stock or exact numbers, apply appropriate matchers/rules or dedicated business tests.

### 7.2. Item does not exist: HTTP 404

```java
@Pact(consumer = "checkout-service")
RequestResponsePact itemMissing(PactDslWithProvider p) {
    return p
        .given("SKU-MISSING is absent from tenant-a")
        .uponReceiving("checkout reads a missing item")
        .path("/v1/items/SKU-MISSING")
        .method("GET")
        .headers(Map.of(
            "X-Tenant-Id", "tenant-a",
            "Accept", "application/json"
        ))
        .willRespondWith()
        .status(404)
        .headers(Map.of(
            "Content-Type", "application/json"
        ))
        .body("""
            {
              "code": "ITEM_NOT_FOUND"
            }
            """)
        .toPact();
}
```

There is no need to lock a variable `message`, stack trace, or timestamp if the consumer only reads `code`. Even if the API response contains more information, the contract can focus on the fields the consumer actually uses.

### 7.3. Item exists but discontinued: HTTP 422

```java
@Pact(consumer = "checkout-service")
RequestResponsePact itemDiscontinued(PactDslWithProvider p) {
    return p
        .given("SKU-BLOCKED is discontinued in tenant-a")
        .uponReceiving("checkout tries to reserve discontinued item")
        .path("/v1/reservations")
        .method("POST")
        .headers(Map.of(
            "Content-Type", "application/json",
            "X-Tenant-Id", "tenant-a"
        ))
        .body("""
            {
              "sku": "SKU-BLOCKED",
              "quantity": 1
            }
            """)
        .willRespondWith()
        .status(422)
        .headers(Map.of(
            "Content-Type", "application/json"
        ))
        .body("""
            {
              "code": "ITEM_DISCONTINUED"
            }
            """)
        .toPact();
}
```

If the API convention uses `409 Conflict` instead of `422`, both the Pact definition and provider must use `409` per the agreement. Do not change `422` to `409` simply to dodge a mismatch without confirming what the consumer expects to handle.

### 7.4. Invalid request quantity: HTTP 400

```java
@Pact(consumer = "checkout-service")
RequestResponsePact invalidQuantity(PactDslWithProvider p) {
    return p
        .given("SKU-42 exists and is active in tenant-a")
        .uponReceiving("checkout sends invalid quantity")
        .path("/v1/reservations")
        .method("POST")
        .headers(Map.of(
            "Content-Type", "application/json",
            "X-Tenant-Id", "tenant-a"
        ))
        .body("""
            {
              "sku": "SKU-42",
              "quantity": 0
            }
            """)
        .willRespondWith()
        .status(400)
        .headers(Map.of(
            "Content-Type", "application/json"
        ))
        .body("""
            {
              "code": "INVALID_QUANTITY"
            }
            """)
        .toPact();
}
```

This Pact interaction is only appropriate if the consumer genuinely needs to protect the `quantity=0` error branch—for example, if the consumer might forward unvalidated input and handle `400`. If the consumer always blocks this upfront, a provider validation test may be more suitable; avoid generating dozens of Pacts for inputs the consumer will never send.

## 8. Provider verification with JUnit 5 and Spring Boot

A Pact JVM/JUnit 5 provider verification suite can boot the real Spring application on a random port and send HTTP requests generated by the Pact verifier.

Example **integration skeleton**:

```java
@Provider("inventory-service")
@PactFolder("pacts")
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class InventoryPactVerificationTest {

    @LocalServerPort
    int port;

    @Autowired
    InventoryContractFixtures fixtures;

    @BeforeEach
    void beforeEach(PactVerificationContext context) {
        context.setTarget(
            new HttpTestTarget("localhost", port)
        );
    }

    @State("SKU-42 exists and is active in tenant-a")
    void activeItem() {
        fixtures.upsertActiveItem(
            "tenant-a", "SKU-42", 10
        );
    }

    @State("SKU-MISSING is absent from tenant-a")
    void missingItem() {
        fixtures.removeItem(
            "tenant-a", "SKU-MISSING"
        );
    }

    @State("SKU-BLOCKED is discontinued in tenant-a")
    void discontinuedItem() {
        fixtures.upsertDiscontinuedItem(
            "tenant-a", "SKU-BLOCKED"
        );
    }

    @TestTemplate
    @ExtendWith(
        PactVerificationInvocationContextProvider.class
    )
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Imports, Maven/Gradle dependencies, data source configuration, fixtures, and Pact files are omitted. `@PactFolder("pacts")` uses local Pacts for illustration; real pipelines can use `@PactBroker` and appropriate selectors. **Do not mix multiple Pact sources ambiguously.** Verify extension, annotation, and target versions/packages against your Pact JVM line.

### 8.1. Why use a real HTTP target?

`HttpTestTarget` makes the verifier send HTTP requests to the running Spring application. As a result, verification covers:

- URL routing and HTTP methods;
- request header/body parsing;
- bean validation and exception handling;
- controller/service logic;
- response serialization.

Outbound dependencies behind the provider can be replaced in a controlled manner, but **never mock the controller response under verification itself**.

### 8.2. Handlers are called before each interaction, not once before the whole suite

Do not combine all states into one `@BeforeAll` and rely on interaction order. `@State` must re-establish the exact condition of each scenario. An interaction with multiple provider states (if supported by tool/spec) must be designed to avoid conflicts and follow clear setup rules.

In the example, `activeItem()` can serve both the `200` case and the `400` case because both need a valid SKU, while **different requests** determine the response branch. This cleanly illustrates the boundary between state and input.

## 9. Coupling provider states with names, parameters, and dynamic data

A team with many SKUs or tenants should not write 200 nearly identical handlers differing only by ID. Depending on Pact JVM and the specification, states can carry **parameters**; the provider state handler reads the parameter map to build the corresponding fixture.

Conceptual example:

```text
Given: "an active item exists"
Parameters:
  tenantId: "tenant-a"
  sku: "SKU-42"
  stock: 10
```

Conceptual provider handler:

```java
@State("an active item exists")
void activeItemWithParameters(Map<String, Object> params) {
    String tenantId = (String) params.get("tenantId");
    String sku = (String) params.get("sku");
    int stock = ((Number) params.get("stock")).intValue();

    fixtures.upsertActiveItem(
        tenantId,
        sku,
        stock
    );
}
```

This is a directional pattern; handler signatures, parameter passing, and type coercion depend on the Pact JVM/test framework version. Verify how annotations accept parameters in your pinned version. Perform null/type checks in real code to surface clear fixture errors instead of masking them as provider `500`s.

### 9.1. When IDs are generated dynamically

For APIs with auto-generated IDs, some Pact workflows support **provider state generators** or dynamic value injection via state setup. If used, know the Pact specification version, consumer/provider matcher/generator support, and which field paths get substituted.

Do not substitute a runtime ID by hardcoding production IDs into Pacts. In this lesson, examples use deterministic `SKU-42`/`SKU-MISSING` to avoid depending on ID generators.

## 10. Data isolation: state must be reliable in CI

Test data is a common source of flaky tests. For provider verification, **isolation** must cover the database, caches, brokers, and relevant upstream state.

### 10.1. Dedicated environments or independent fixtures per test

Reference strategies:

| Isolation approach | Advantages | Watch-outs |
|---|---|---|
| Dedicated test DB/Testcontainers | Close to production, tests real persistence | Slower; migration management |
| H2/in-memory DB with compatible schema | Fast, simple | Differs from production dialect/constraints |
| Fixtures with separate tenant/SKU namespaces | Reduces collisions in parallel runs | Requires unique keys and cleanup |
| Truncate/reset relevant tables | Deterministic state | Unsafe if parallel tests share a DB |
| Transaction rollback | Cleans up in same transaction | HTTP requests on other threads may not see uncommitted data |
| Test-only fake repository adapter | Fast tests, easy condition control | Reduces persistence/query coverage |
| Seeding via internal test API | Exercises some creation rules | Slower; depends on setup endpoint |

Choose a strategy based on **the path the provider contract needs to verify**. If the API contains critical tenant-query logic, a fake repository returning a static object can turn tests green while letting repository bugs slip through.

### 10.2. Transactions and real ports: a very common trap

Suppose `@State` executes inside an uncommitted transaction, and the Pact verifier sends an HTTP request to Spring Boot on a different thread/server:

```text
State handler transaction (uncommitted)
           |
           +---- HTTP request in different transaction
                     |
                     +---- cannot see uncommitted row
```

The result is expecting `200` yet getting `404` even though the handler just called `save(...)`.

A safe design usually runs the fixture service in a dedicated transaction that **commits before the verifier makes the request**. Do not rely on annotating the entire verification class with `@Transactional` expecting server threads to see uncommitted state. In JPA, understand that flush **does not equal commit**; the same holds for Testcontainers/real DBs.

### 10.3. Idempotent setup and targeted cleanup

`upsertActiveItem` should yield the same outcome across repeated calls. `removeItem` should not fail if the row is already absent.

Avoid wiping entire tables inside a state handler if multiple test jobs share the test DB. Prefer dedicated namespaces, container isolation, or targeted operations keyed by tenant/SKU. Cleanup can be configured post-interaction or at the test environment lifecycle level, but avoid deleting records while another invocation is running.

## 11. Interaction between test data, caches, and downstream dependencies

A provider rarely reads only one DB table. For example:

```text
GET /v1/items/{sku}
  -> InventoryController
  -> InventoryService
  -> Redis cache
  -> PostgreSQL
  -> PriceCatalogClient (HTTP)
```

If the state handler updates the DB while Redis holds stale cache data, the response may not reflect the fixture. If `PriceCatalogClient` calls an unstable sandbox, the test may fail on network glitches rather than testing the inventory contract.

You can apply:

- **Real test DB** for core data and queries/transactions/tenancy.
- **Cache resets/dedicated namespaces** so state reflects the current run.
- **WireMock/fake outbound gateways** for upstreams outside the inbound HTTP contract scope.
- **Fixed clock** if expiration/sale windows determine outcomes.
- **Pinned test feature flags** so tests do not depend on shared environment settings.

### 11.1. Never mock what the contract itself is testing

If the interaction says `SKU-BLOCKED is discontinued` and the controller calls `InventoryService.reserve(...)`, mocking `InventoryService.reserve` to always throw `ITEM_DISCONTINUED` skips the discontinuation-detection logic the real provider must run.

A better boundary: run the real controller and service, use a test repository/DB, and fake the **outbound** price gateway if the price gateway lies outside the inbound contract under verification. If business needs require checking real downstream HTTP calls, add separate integration tests.

### 11.2. Fixture failures differ from contract failures

When provider verification returns `500`, check:

1. Did state setup complete?
2. Does the record have the right tenant, status, and relationships?
3. Was the cache invalidated?
4. Was there an unexpected upstream call?
5. Is the actual response body a business error or an infrastructure stack trace?

Never change a Pact expectation from `201` to `500` when the root cause is a test DB connection failure.

## 12. Tracing errors by path: analyzing incorrect outcomes across the three states

### 12.1. State exists yet provider returns 404

Expected: `GET /v1/items/SKU-42` returns `200`. Actual: `404`.

Causes to check:

- Fixture created `SKU-42` in `tenant-b`, request sent `tenant-a`.
- Setup transaction was not committed.
- Service query filters additionally by status/soft delete.
- Cache was not refreshed.
- Provider instance does not point to the right test DB.
- Contract path does not match controller mapping.

Only consider editing the Pact once you confirm **API behavior was intentionally changed** and the consumer can adapt. If the fixture is wrong, fix the fixture.

### 12.2. State missing yet provider returns 200

Expected: `SKU-MISSING` returns `404`. Actual: `200`.

Possible causes:

- Seeded DB still contains `SKU-MISSING`.
- Cache holds an old snapshot.
- Tenant filter was bypassed or global fallback returned a SKU from another tenant.
- Test is hitting the wrong provider port.
- `removeItem` deleted the wrong key/tenant.

**Be especially alert** to returning data from another tenant: never "fix" a Pact by accepting `200` if the API specifies tenant data isolation.

### 12.3. State discontinued yet provider returns 404

Expected `422 ITEM_DISCONTINUED`. Actual `404`.

If the handler deleted the item or wrote it into a repository the controller does not read, the discontinued branch cannot trigger. Prove the row **exists** and has status `DISCONTINUED` when the HTTP request begins.

### 12.4. Request invalid yet provider returns 422

Expected `400 INVALID_QUANTITY` for `quantity=0`. Actual `422 ITEM_DISCONTINUED`.

Investigate validation ordering: the test state may have seeded `SKU-42` as `DISCONTINUED`. Fix by setting the background state back to active and checking which error priority the contract committed to. Do not hastily alter status codes to match whatever came back.

### 12.5. Wrong response body despite matching status

Status `404` matches, yet the JSON response returns:

```json
{
  "code": "PRODUCT_NOT_FOUND",
  "details": {
    "sku": "SKU-MISSING"
  }
}
```

Meanwhile, the consumer handles `code="ITEM_NOT_FOUND"`. This can be a **breaking change in the error contract** even though the HTTP status is unchanged. Provider state only governs preconditions; it does not resolve error code changes. Check consumer needs and API conventions, then fix the provider or coordinate versioning.

## 13. Designing fixtures to avoid distorting error semantics

A common error is "seeding the wrong data" so the test checks the wrong branch:

| What to test | Right fixture | Common wrong fixture |
|---|---|---|
| Successful item | Active, right tenant, sufficient stock | Row exists yet out of stock |
| Missing item | Delete exact SKU/tenant/cache | Pick random ID hoping it's absent |
| Discontinued item | Row exists, status discontinued | Delete row causing 404 |
| Out-of-stock item | Active, `availableUnits=0` | Status discontinued |
| Invalid quantity | Request `quantity=0`; valid background item if needed | Corrupt the item instead of the request |
| Unauthorized tenant | Data exists in tenant-b, request tenant-a | Delete data globally so tenant isolation goes untested |
| Conflict on existing reservation | Create reservation with matching idempotency key | Create unrelated bad SKU |

Each fixture must satisfy **the exact condition of the requested branch**, while eliminating competing error conditions that could send the provider down a different branch.

### 13.1. Real data does not mean duplicating the entire production schema

In contract verification, supply the minimum data enabling **the real endpoint** to reach the right response. You do not need to seed thousands of rows or every table. Equally, do not omit essential relationships that make ORM/lazy loading or constraints behave differently from production.

### 13.2. Dynamic fields and time

If responses include `createdAt` or `expiresAt`, use a test clock/fixture with explicit timezone timestamps or appropriate matchers. Do not assert against a fixed `now()` value that naturally shifts across runs. If the scenario is "expired item", the state must actively set `expiresAt` earlier than the **test clock**; never hardcode yesterday's date expecting the test to pass forever.

## 14. Provider state setup/teardown and parallel execution

Some Pact versions/configurations support state teardown or cleanup callbacks. Do not assume every test runner invokes cleanup identically; consult version-accurate docs. Regardless, **re-establishing state before each interaction** remains an essential requirement.

### 14.1. Avoiding shared mutable fixtures

When two verifications run in parallel:

```text
Test A: ensure SKU-42 ACTIVE
Test B: ensure SKU-42 DISCONTINUED
Test A: GET SKU-42 -> unexpectedly discontinued
```

Both A and B have valid state handlers, yet **collide on the same ID/DB**. Solutions:

- Give each worker/test suite its own database or schema.
- Use distinct namespaces and IDs per case.
- Restrict parallelism when isolation is not feasible.
- Avoid a singleton fake repository holding shared mutable data across invocations.
- If using provider state parameters, generate independent keys and point the Pact at matching data.

Adding `sleep 500 ms` does not solve race conditions; it only makes tests slower and remains flaky.

### 14.2. Should you reset the DB before every interaction?

Resetting the entire DB can work if a dedicated container serves **a single** test invocation, but is too costly or hazardous in a shared DB. With multiple interactions, prefer explicit idempotent fixtures or per-class/process database isolation.

### 14.3. Failures not originating from data

If a provider state handler throws an exception before the HTTP request, provider verification usually fails at the setup step rather than with a status/body mismatch. Inspect the handler's stack trace, DB logs, and lifecycle hooks before blaming the provider endpoint.

## 15. Connecting with Pact Broker and version management

The consumer publishes Pacts tagged with application versions (typically build IDs or commit SHAs). The provider fetches matching Pacts, runs verification for the exact provider version, and can publish results back to Pact Broker.

```mermaid
flowchart LR
    A[Consumer build] -->|Publish Pact + version| B[Pact Broker]
    B --> C[Provider verification]
    C --> D[State handlers in test environment]
    D --> E[Real provider HTTP]
    E -->|Verification result + provider version| B
    B --> F[Compatibility gate / can-i-deploy]
```

**Provider states only prepare verification conditions.** They do not replace consumer/provider version info, prove APIs outside the Pact, or directly decide `can-i-deploy`. For a trustworthy compatibility matrix, ensure:

- Pacts are published with accurate consumer versions;
- provider verification uses proper Pact selectors and build versions;
- state setup is reproducible without depending on shared dev environments;
- verification results are published tagged with the provider version;
- deployment/environment metadata on the Broker is kept updated if the pipeline uses those features.

If Pact provider verification fails because a fixture missed a SKU, **never publish a fake passing verification** or loosen matchers. Fix the fixture and rerun that exact interaction.

### 15.1. When older consumers are still running

A newer provider might rename an error code from `ITEM_NOT_FOUND` to `PRODUCT_NOT_FOUND`. If older consumers still rely on the old code, testing against older Pacts must remain part of your workflow. Never verify solely the latest development branch Pact and assume every deployed version stays compatible.

## 16. Relationship to Spring Cloud Contract Verifier and Stub Runner

Pact has an explicit `@State` concept during provider verification. Spring Cloud Contract Verifier typically generates provider tests from Groovy/YAML contracts and uses **test base classes, fixtures, test profiles, or setup hooks** to prepare data.

Example Spring Cloud Contract DSL for an existing item:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Existing item can be read"

    request {
        method GET()
        url "/v1/items/SKU-42"
        headers {
            header 'X-Tenant-Id': 'tenant-a'
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "SKU-42",
            currency: "VND"
        )
    }
}
```

A provider test base class can prepare `SKU-42` before each generated test, depending on how the SCC plugin and test framework are configured. For `404` cases, the fixture must ensure `SKU-MISSING` is absent; for discontinued cases, it must create an entity with the corresponding status. **Do not assume SCC has identical built-in provider-state handlers like Pact.**

Stub Runner lets consumers call WireMock mappings generated from contracts; it does not verify the provider's real database. To prove the provider returns `404` or `422` based on stateful data, you must run the generated provider tests with appropriate fixtures, not merely test consumers against stubs.

## 17. Practice exercise: three states, four outcomes

A provider `delivery-service` exposes:

```text
GET /v1/deliveries/DEL-42
POST /v1/deliveries/{id}/confirm
```

Agreed API:

- Delivery `DEL-42` exists with status `READY`: `GET` returns `200`.
- Delivery `DEL-MISSING` is absent: `GET` returns `404`.
- Delivery `DEL-CANCELLED` exists yet is `CANCELLED`: `POST confirm` returns `409`.
- Confirm request with body `proofCode=""` is invalid: returns `400` when delivery exists and is `READY`.

Determine:

1. Which provider state name does each interaction require?
2. For `DEL-MISSING`, where must deletion occur if the service uses caching?
3. For the cancelled case, why must you not delete the delivery to "simulate an error"?
4. For body `proofCode=""`, what belongs in **the request Pact** and what belongs in **the provider state**?
5. If `@State` runs in an uncommitted transaction and the HTTP request runs on another thread, what error can happen?
6. If tests run in parallel sharing ID `DEL-42`, how should they be isolated?
7. If the `404` case unexpectedly receives `403`, what evidence distinguishes auth failure from missing data?
8. If the provider returns the right `409` status yet error code `ALREADY_CANCELLED` instead of `CANNOT_CONFIRM`, what should be checked?
9. Provider tests pass with fake fixtures yet production breaks on real SQL queries: what additional test layer can you add?
10. After verifying, which versions must the result be tagged with on Pact Broker?

**Hints:** Define states by preconditions (READY, absent, CANCELLED); invalid quantity/`proofCode` is described in the **HTTP request**, not a state creating broken data. Use idempotent fixtures and deterministic data; run real controllers/services; replace only outbound dependencies outside the contract boundary when necessary. Avoid uncommitted transactions, dirty caches, and shared environments.

## 18. Checklist for reliable provider states

- [ ] Every interaction has a clear business description of pre-request data.
- [ ] Provider state names describe conditions, not mocked responses.
- [ ] Fixtures guarantee **existing data** with the right tenant, status, relationships, and quantities.
- [ ] Fixtures guarantee **missing data** across the exact query scope and caches.
- [ ] Entities in invalid business states are distinguished from requests with invalid payloads.
- [ ] Impossible internal data is not seeded solely to force provider errors.
- [ ] Handlers do not replace controllers or business logic under verification.
- [ ] Test data is isolated from production, shared dev, and other test jobs.
- [ ] Fixtures are idempotent and committed before HTTP requests begin.
- [ ] No reliance on interaction ordering or leftover data from prior tests.
- [ ] Relevant caches, clocks, outbound dependencies, and feature flags are handled.
- [ ] Parallel execution, data namespaces, and cleanup policies are established.
- [ ] `400`/`404`/`409`/`422` mismatches are traced back to their true root causes.
- [ ] Pact provider verification runs through the real HTTP layer with appropriate matchers.
- [ ] Pact/published results carry accurate consumer and provider application versions.
- [ ] With Spring Cloud Contract, base classes/fixtures properly support generated test branches.
- [ ] Supplementary integration/E2E tests exist for layers replaced during provider verification.

**Existing, missing, and invalid data are three distinct meaningful conditions—not three ways to fake a response.** Provider states prepare the world the HTTP request encounters, while the provider itself must decide status codes and bodies according to the contract. Only when fixtures are deterministic, isolated, and properly version-tagged are provider verification results trustworthy in Pact Broker and CI/CD workflows.