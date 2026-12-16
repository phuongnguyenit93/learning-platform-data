# Isolating Data and Cleaning Up After Each Interaction

## Lesson objective

In **Pact provider verification**, each interaction must be tested against a predictable data state. A test returning valid JSON on the first run yet failing on the next rarely indicates a contract bug: leftover data from a prior interaction may still sit in the database, cache, queue, or mocks.

After this lesson, you will be able to:

- Explain how `provider state` establishes **input conditions** and why every interaction must be independent of execution order.
- Structure the **seed data → send request → verify → clean up** cycle for Pact JVM and Spring Boot.
- Choose isolation strategies for databases, memory, mocks, message brokers, and downstream services within contract scope.
- Distinguish rolling back a test transaction from cleaning up data committed by an HTTP request running on a separate thread/transaction.
- Design fixtures with dedicated identifiers, repeatable teardown, and parallel CI execution without cross-interaction interference.

## 1. The problem: Pact goes green or red depending on which test runs first

Consider a system with **Checkout** as consumer and **Orders** as provider. Checkout needs two interactions:

**State A — order exists:**

~~~http
GET /api/v1/orders/ord-contract-42 HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ord-contract-42",
  "totalMinor": 125000,
  "deliveryStatus": "READY"
}
~~~

**State B — order does not exist:**

~~~http
GET /api/v1/orders/ord-contract-42 HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/json

{
  "code": "ORDER_NOT_FOUND"
}
~~~

Both requests are identical, yet outcomes differ due to **initial data conditions**. In Pact, the consumer describes the condition via provider state names; Orders is responsible for preparing the right condition before the verifier sends the request.

If State A inserts the record and never cleans up, State B can return `200` instead of `404`. If State B runs first, both interactions might PASS. The tests are then **order-dependent**, no longer trustworthy verification.

In this lesson:

- **Fixture** is data created for testing, such as order `ord-contract-42`.
- **Isolation** means the starting state and side effects of one interaction cannot alter the outcome of another interaction.
- **Cleanup/teardown** means restoring modified resources to a controlled state after an interaction, even when assertions fail.
- **Determinism** means the same contract, provider build, and test configuration yield equivalent outcomes on reruns.

## 2. Lifecycle of a Pact provider interaction

~~~mermaid
sequenceDiagram
    participant V as Pact verifier
    participant S as Provider state setup
    participant P as Orders HTTP API
    participant D as Test dependencies
    participant C as Cleanup
    V->>S: Request state "order exists"
    S->>D: Seed fixture and configure doubles
    S-->>V: Setup complete
    V->>P: Send HTTP request from Pact
    P->>D: Read/write data, call dependencies
    P-->>V: HTTP response
    V->>V: Match status, headers, body
    V->>C: State teardown / test teardown
    C->>D: Delete data, reset mocks, clear side effects
    C-->>V: Cleanup result
~~~

The diagram depicts the **logical flow**. How teardown callbacks are invoked and whether they run on errors depend on the Pact/JUnit version and runner configuration; design fallback cleanup or auto-scoped resources alongside callbacks.

Reliable verification requires three guarantees:

1. **Before the request:** the provider state establishes every condition described in the Pact. Stale data cannot alter the outcome.
2. **During the request:** Orders' real endpoint, routing, validation, serialization, and response-building logic execute. State callbacks never pre-build responses to bypass Orders.
3. **After the request:** resources are restored or removed and cleanup failures are surfaced; the next interaction never depends on whether the previous interaction passed.

**Interaction order is not part of the contract.** Never write a provider state assuming a "create order" interaction ran before a "read order" interaction. Each interaction must set up its own required data.

## 3. What to isolate? Not just database tables

| State source | Cross-contamination example | Common isolation approach |
| --- | --- | --- |
| Database | `ord-contract-42` record remains after `200` test | Dedicated DB/schema, key-scoped fixtures, keyed cleanup |
| Transactions | HTTP request commits record in separate transaction | Delete/restore via real operations; do not rely solely on `@Rollback` |
| Cache | `GET 200` cached response, then `404` state reads stale cache | Dedicated key prefixes, targeted eviction, test-appropriate cache config |
| Mockito mocks | `when(...).thenReturn(...)` stub from prior state persists | Reset or reconfigure before interaction; avoid mocks shared across parallel threads |
| Clocks / ID generators | Time or random IDs alter fixtures | Inject controllable `Clock`/ID generator in tests |
| Queues / events | Message from prior interaction consumed by another listener | Dedicated test broker/namespace, correlation IDs, clean subscriptions/messages |
| Search index | Row deleted in DB yet remains in Elasticsearch | Clean test index, bounded refresh wait, or stub search adapter |
| Object storage / files | File from earlier run still exists | Test-specific prefix/bucket/path and targeted deletion |
| Remote service stubs | WireMock retains old request journal or scenario state | Reset mappings, requests, and scenario state before interaction |
| Static/singleton state | In-memory flag or Spring bean counter persists across tests | Avoid mutable global state; explicit reset or isolated context |

A provider state that is "right" in the database can still be "wrong" if a cache serves an earlier version. Inventory **every source capable of influencing the response Pact checks**.

You do not have to run every real infrastructure tool in every provider verification. External gateways can be replaced with mocks or HTTP stubs, provided requests pass through appropriate provider logic and replaced parts have dedicated tests at the right layer.

## 4. Choosing a data isolation strategy

### 4.1. Dedicated database or schema per suite

With Spring Boot, an isolated test database (commonly started via Testcontainers) runs migrations, repositories, and JPA against a production-like engine. When the suite finishes, destroying the container wipes all state.

**Pros:** immune to shared-environment drift; exposes schema, constraint, SQL, and transaction bugs.

**Cons:** one container shared across a suite can still cross-contaminate interactions. Suite-level containers isolate suites from each other, **not interactions from each other** without per-interaction cleanup.

### 4.2. Keyed fixtures and scoped cleanup

A Pact-dedicated key such as `ord-contract-42` identifies resources to create and delete. For parallel runs, add a run ID or namespace to keys if the interface and provider states permit; requests and Pacts must agree on the value or use proper parameterization.

**Pros:** narrow cleanup that leaves unrelated tests untouched.

**Cons:** requires managing foreign keys, child records, cache keys, and other side effects. Hardcoding the same ID when multiple suites run concurrently against one DB causes collisions even if each suite cleans up afterward.

### 4.3. Transaction rollback

Rollback works great for unit/repository tests sharing the test transaction. With `@SpringBootTest(webEnvironment = RANDOM_PORT)`, however, the JUnit test and HTTP request normally run on **different threads and transactions**.

For example:

~~~text
JUnit test thread:
  BEGIN test transaction
  seed data via repository
  verify request via localhost:randomPort
  ROLLBACK test transaction

HTTP server thread:
  receive request
  BEGIN application transaction
  read/write data
  COMMIT application transaction
  return response
~~~

Rolling back the test thread **does not undo commits made by the HTTP server thread**. Worse, uncommitted data seeded on the test thread may be invisible to the HTTP request. Therefore, when verifying over real HTTP, seed data in committed transactions and clean up with committed operations, or reset dedicated databases/containers between interactions.

With `MockMvc` inside the same test context, transaction propagation may differ; verify actual transaction boundaries rather than assuming every request rolls back.

### 4.4. Truncating/resetting all data

Wiping every table can be simple in a **database exclusively owned by one non-parallel test process**. Yet `deleteAll()` or `TRUNCATE` is hazardous on shared databases: it can wipe fixtures of other interactions, another suite's data, or break foreign keys.

In systems with many relations, clean child tables before parent tables or reset a dedicated test database via controlled migration/fixture managers. Never run broad resets unless certain the database belongs solely to that test run.

## 5. Writing provider states in Pact JVM and Spring Boot

Suppose Orders has:

~~~text
GET /api/v1/orders/{id}
    -> OrderController
    -> OrderService
        -> OrderRepository
        -> CarrierGateway (downstream, mockable)
    -> JSON response
~~~

Consumer Checkout creates a Pact with two explicit states:

~~~java
// Consumer Pact success interaction (illustrative):
given("order ord-contract-42 exists")
    .uponReceiving("checkout reads an existing order")
    .path("/api/v1/orders/ord-contract-42")
    .method("GET")
    .willRespondWith()
    .status(200);

// Consumer Pact missing interaction:
given("order ord-contract-42 does not exist")
    .uponReceiving("checkout reads a missing order")
    .path("/api/v1/orders/ord-contract-42")
    .method("GET")
    .willRespondWith()
    .status(404);
~~~

Both states differ only in initial condition; the provider still exercises the same endpoint.

### 5.1. Provider test skeleton

~~~java
@Provider("orders")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrdersPactVerificationTest {

    static final String ORDER_ID = "ord-contract-42";

    @LocalServerPort
    int port;

    @Autowired
    OrderRepository orders;

    @Autowired
    OrderAuditRepository audits;

    // Spring Framework 6.2+; older Spring Boot projects may use @MockBean.
    @MockitoBean
    CarrierGateway carrierGateway;

    @BeforeEach
    void target(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("order ord-contract-42 exists")
    void existingOrder() {
        cleanupFixture();
        orders.save(new OrderEntity(
            ORDER_ID, 125000, "trk-contract-42"
        ));
        when(carrierGateway.statusFor("trk-contract-42"))
            .thenReturn("READY");
    }

    @State("order ord-contract-42 does not exist")
    void missingOrder() {
        cleanupFixture();
    }

    @AfterEach
    void cleanAfterInteraction() {
        try {
            cleanupFixture();
        } finally {
            Mockito.reset(carrierGateway);
        }
    }

    private void cleanupFixture() {
        // Delete dependent records before parent record.
        audits.deleteByOrderId(ORDER_ID);
        orders.findById(ORDER_ID).ifPresent(orders::delete);
    }
}
~~~

This is an **illustrative skeleton** showing setup/cleanup responsibilities: `OrderEntity`, `OrderRepository`, `OrderAuditRepository`, and `CarrierGateway` are application types; add imports, Pact/JUnit/Mockito dependencies, Pact Broker connection configuration, test datasource, and security setup if required by the API. Both Pact interactions must also include response matchers/bodies; the consumer snippet above only illustrates provider states.

Key takeaways:

- `@State` establishes **preconditions** for the request; it never invokes controllers or returns JSON in place of the app.
- `cleanupFixture()` runs both before seeding and after the interaction. Deleting by test key stops prior runs from polluting new ones.
- `@AfterEach` runs cleanup when an invocation finishes, even if verification assertions fail in normal JUnit flow. Also establish resource auto-cleanup in case the process aborts unexpectedly.
- `finally` ensures mock resets are attempted even if database deletion fails. Cleanup errors must surface in test results or CI logs, never swallowed in an empty catch block.
- Only `CarrierGateway` is mocked at the outbound boundary; controller, service mapping, response status, and serialization must run for real.
- If repository deletes fire triggers or asynchronous events, cleanup must cover those consequences or swap in test doubles so they do not leak into subsequent interactions.

**Transaction note:** `cleanupFixture()` must execute writes and commit according to real repository configuration. Do not assume `@Transactional` on the test spans HTTP threads when using `RANDOM_PORT`.

### 5.2. Pact state teardown

Some Pact JVM versions support teardown callbacks tied to provider states. Use them when a state allocates dedicated resources to release after the interaction:

~~~java
@State(
    value = "order ord-contract-42 exists",
    action = StateChangeAction.TEARDOWN
)
void teardownExistingOrder() {
    cleanupFixture();
}
~~~

Verify your Pact JVM/JUnit version for exact annotations/imports and callback invocation rules. State-level teardown keeps cleanup close to fixture creation; `@AfterEach` or database/container lifecycles remain essential safeguards if setup/verification crashes before normal callbacks run.

**Avoid stacking conflicting cleanups:** if using both state teardown and `@AfterEach`, cleanup functions must be **idempotent**—calling them twice must neither fail nor delete unintended data.

### 5.3. Why must cleanup be idempotent?

Suppose a test aborts halfway between creating `Order` and creating `Audit`. Cleanup written naively like this breaks easily:

~~~java
void cleanupFixture() {
    audits.deleteRequiredAuditFor(ORDER_ID); // Might not exist.
    orders.deleteRequiredOrder(ORDER_ID);     // Might not have been created.
}
~~~

The right approach uses "delete if exists" operations keyed to the test ID, safely respecting foreign-key order. Goal:

~~~text
cleanup(empty state)      -> PASS, stays empty
cleanup(seed state)       -> PASS, returns to empty
cleanup(already cleaned)  -> PASS, stays empty
cleanup(partially seeded) -> PASS, removes remaining parts
~~~

Idempotency matters when state setup fails mid-way, when both JUnit and Pact invoke teardown, or when CI retries tests.

## 6. Handling parallelism: each interaction needs its own space

A Pact test suite may run repeatedly on CI across branches or provider versions. If two workers share a database and key `ord-contract-42`:

~~~text
Worker A                         Worker B
--------                         --------
seed ord-contract-42
                                 delete ord-contract-42
GET ord-contract-42 -> 404
                                 seed ord-contract-42
cleanup: delete ord-contract-42
                                 GET ord-contract-42 -> 404
~~~

Both workers can FAIL from a **race condition**, even though Orders' implementation is sound.

Ways to address this:

1. **Process/suite-level isolation:** each worker uses a dedicated database or schema, usually paired with dedicated ports, cache namespaces, and broker topics/test servers.
2. **Interaction-level isolation:** if multiple invocations inside one suite run concurrently, use distinct keys or locks around shared resources. When paths are fixed in Pact, isolating the test environment or serializing states sharing a key is the safe choice.
3. **Intentional sequential verification:** use only when shared resources cannot be isolated easily; document throughput limits and avoid treating sequential execution alone as sufficient cleanup across runs.
4. **CI-run namespaces:** add a run ID to Redis keys, object storage prefixes, queue subscriptions, and search indexes; clean that namespace after the suite.

**Do not alter IDs inside Pact** with a run ID if matching rules or consumer URLs fix a concrete ID; parameterization must align between fixtures and interactions. Fixed URLs are a strong reason to separate databases/namespaces per runner.

## 7. Non-database dependencies

### 7.1. Provider caches

Suppose Orders puts `@Cacheable` on `findOrder`. The `200` state seeds data and the first request populates the cache. The `404` state deletes the order without evicting the cache; Orders still returns `200`.

Solutions depend on test scope:

- If Pact must verify caching behavior in the API, use an isolated test cache and evict matching keys before/after interactions.
- If caching lies outside contract scope, swap in a test cache manager or isolate namespaces.
- Never disable caching and claim production invalidation logic is verified; write dedicated cache integration tests.

~~~java
@AfterEach
void cleanupCache() {
    Cache cache = cacheManager.getCache("ordersById");
    if (cache != null) {
        cache.evict("ord-contract-42");
    }
}
~~~

This illustrative method assumes exact cache names and keys are known. If the system uses composite keys or multi-tier caches, evict precisely. Avoid calling "clear all" on a cache shared across multiple runners.

### 7.2. Downstream service mocks

A mock such as Mockito can retain stubbing and call history from a previous state:

~~~java
@State("carrier reports READY")
void carrierReady() {
    when(carrierGateway.statusFor("trk-contract-42"))
        .thenReturn("READY");
}
~~~

A subsequent state expecting a Carrier timeout will be affected unless mocks are reset or fully overwritten. Reset per invocation lifecycle or use isolated doubles. To test real HTTP adapters, use WireMock/MockWebServer and reset the **request journal, scenario state**, and mappings before each interaction.

Never share a single mock instance across concurrent interactions and reset it while another invocation is executing.

### 7.3. Message brokers, events, and async jobs

On a `POST` creating an order, Orders may publish `OrderCreated`. Even though Pact only checks HTTP `201`, that side effect can alter subsequent runs (a worker consumes the message, inserts rows, sends emails, or updates caches).

Options include: dedicated test brokers/queues, mocking publishers when events fall outside HTTP Pacts, correlation IDs, disabling unnecessary background consumers in test profiles, or cleaning test topics and processed records.

If another consumer genuinely depends on the message, add a **message Pact** or matching event contract test. HTTP Pacts do not verify event schemas.

For async jobs, never insert a fixed `Thread.sleep` hoping cleanup finished. Synchronize on bounded state signals, or isolate resources so unfinished background work cannot touch other interactions.

### 7.4. Clocks, randomness, and ordering

If orders carry `createdAt`, values from `Instant.now()` vary across runs. Inject `Clock.fixed(...)` into services when business rules allow, or use Pact matching rules for timestamp formats while letting the provider compute real times. Preserve business semantics rather than hardcoding every field just to make tests pass.

For lists of orders, if ordering is not guaranteed by the contract, avoid asserting arbitrary database row order; if ordering is an API commitment, enforce `ORDER BY` or equivalent in real code.

## 8. Cleaning up even when tests fail

### 8.1. Failure points

~~~mermaid
flowchart TD
    A["Start interaction"] --> B["Clean stale fixture"]
    B --> C["Seed provider state"]
    C --> D["Send HTTP to provider"]
    D --> E["Pact matches response"]
    E --> F["State teardown / afterEach"]
    B -. "Error" .-> X["Log error and clean available resources"]
    C -. "Error" .-> X
    D -. "Error" .-> X
    E -. "Error" .-> X
    F --> G{"Cleanup succeeded?"}
    X --> G
    G -- "Yes" --> H["Record verification result"]
    G -- "No" --> I["Report cleanup failure; distrust subsequent runs"]
~~~

When assertions fail, cleanup must still run. When provider state setup fails, fixtures may be partially written. When runners or machines crash abruptly, in-process callbacks may not execute. Design **layered defenses**:

- Idempotent interaction-level cleanup.
- Isolated test resources with suite-level lifecycles, such as Testcontainers.
- CI-run namespaces paired with crash-recovery sweeping of orphaned resources.
- Loud alerts on cleanup failures instead of silently ignoring exceptions.

A PASS verdict is trustworthy only when provider verification completes and isolation guarantees hold. If failed cleanup risks corrupting later interactions, fail loudly and halt or refresh the test environment per CI policy.

### 8.2. Never swallow cleanup errors

Anti-pattern:

~~~java
@AfterEach
void cleanup() {
    try {
        orders.deleteById(ORDER_ID);
    } catch (Exception ignored) {
        // Wrong: deletion failure is hidden.
    }
}
~~~

If deletion fails due to foreign keys, DB connectivity, or permissions, the next interaction gets polluted with nothing in logs to explain why. Instead, log errors with test identifiers and let the framework report failure; if cleaning multiple resources, attempt all of them and aggregate failures into a clear report.

### 8.3. Never delete other tests' data

Specifically avoid:

~~~java
@BeforeEach
void resetSharedDatabase() {
    orderRepository.deleteAll();
}
~~~

On a shared test database, this destroys another worker's fixtures. Use dedicated schemas/containers or delete by test ID. Never point broad resets at staging/production environments just to stabilize Pact verification.

## 9. Responsibilities between consumer and provider

Pact separates two roles:

| Role | Data responsibility |
| --- | --- |
| Consumer test | Defines request/response and needed state; runs mock server to test client |
| Pact artifact | Holds interaction descriptions, provider state names, and matchers; not a DB dump |
| Provider state handler | Creates matching fixtures and configures dependencies so interaction runs on real provider |
| Provider verification | Sends requests to selected provider build, verifies responses, records results |
| Test infrastructure | Provides isolatable, resettable databases/caches/brokers/mocks |
| CI/CD | Runs verification with isolated resources, publishes results tagged with provider/Pact versions, blocks on insufficient evidence |

**The consumer does not need to know which tables Orders uses.** The consumer describes "order exists" in business terms; the provider chooses setup via repositories, test fixtures, or gateway mocks. This keeps contracts stable when Orders refactors internal schemas.

Avoid state names like `insert row into orders table with pk=42` when those are internal provider details. Names should express observable conditions required by the interaction, such as `order ord-contract-42 exists`.

## 10. CI/CD and Pact Broker: ensuring reproducible results

A sound pipeline can operate along this flow:

~~~mermaid
flowchart TD
    A["Checkout CI publishes Pact + consumer version"] --> B["Pact Broker"]
    B --> C["Orders CI fetches Pacts for provider version"]
    C --> D["Provision isolated test DB/cache/stubs"]
    D --> E["Setup state → verify → cleanup per interaction"]
    E --> F{"All interactions and cleanup passed?"}
    F -- "No" --> G["Fail build, retain logs with correlation ID"]
    F -- "Yes" --> H["Publish verification result + provider version"]
    H --> I["Evaluate can-i-deploy and target environment"]
    G --> J["Reclaim test resources"]
    I --> J
~~~

Log in CI:

- **Consumer Pact version** and **provider build version** under verification.
- **Provider state name**, test data IDs, schema/container name, or namespace for failure triage.
- Setup, HTTP verification, assertion, and cleanup failures **per interaction**, not collapsed into a single "Pact failed" line.
- Separate adapter/repository tests covering pieces mocked during Pact verification.

When using Pact Broker, verification results must attach to the exact provider version, branch, and Pacts; deployment checks like `can-i-deploy` depend on accurate records of versions deployed in target environments. **Never conclude a new build is safe** from a green verification of an older build or incomplete version data.

Data isolation reduces flakiness, but **does not by itself prove compatibility**. Compatibility evidence comes from Pact verification on the real implementation with matchers aligned to consumer needs.

## 11. Common errors and remedies

| Symptom | Likely cause | Investigation and fix |
| --- | --- | --- |
| Passes alone, fails in suite | Interaction depends on leftover data | Run in reverse order, reset fixture before state and clean up after each run |
| `404` state returns `200` | Order/cache from `200` state persists | Check both database and cache; evict exact keys |
| `200` state returns `404` despite seeding | Test data uncommitted and invisible to HTTP thread | Check transaction boundaries; commit fixture before request |
| Random failures in parallel runs | Runners share keys/database/mocks | Separate databases/schemas/namespaces or disable incompatible parallelism |
| Empty database yet tests still fail | Stale cache, search index, events, or stub scenarios | List every data source affecting the response |
| Intermittent cleanup constraint errors | Deleting parent before child or background job writing | Clean relations in right order, isolate jobs, control async work |
| Pact green even when production returns bad JSON | Mocked `OrderService`/controller itself | Keep real routing, mappers, serializers, and response logic |
| Tests loop needing data from prior interaction | State does not create its own fixture | Make each provider state self-contained |
| Red tests after retry | Retry inherits dirty data | Idempotent pre/post cleanup and run-isolated resources |
| CI green yet unclear which code was verified | Missing version metadata or floating artifacts | Pin Pact/provider versions and record provenance |

## 12. Hands-on exercise

Build a Spring Boot Orders API with `GET /api/v1/orders/{id}`, `OrderRepository`, `CarrierGateway`, and two Pact interactions: existing order returns 200, missing order returns 404.

**Part A — Reproduce cross-contamination**

1. Create State A inserting `ord-contract-42` with no cleanup; create State B expecting the order to be absent.
2. Run States A and B individually, then run the full suite in both orders. Observe how leftover data makes results order-dependent.
3. Add caching to the endpoint to verify that cleaning the database alone may not suffice.

**Part B — Design isolation**

4. Use a suite-dedicated Testcontainers database/schema, seed deterministic IDs, and write cleanup deleting dependents before parent records.
5. Ensure both States A and B **establish their own state**; add `@AfterEach` and, if supported by your Pact version, a state teardown callback.
6. Simulate mid-fixture failure and invoke cleanup twice to prove cleanup idempotency.
7. Add a `CarrierGateway` mock returning `READY` and verify resets between interactions; then try swapping in an HTTP stub to see what extra boundary gets covered.

**Part C — Parallel CI execution**

8. Run two verification instances simultaneously against a shared DB and key to observe race potential; switch to separate schemas/containers and compare.
9. Record Pact version, provider build, provider state, fixture origin, and cleanup status per interaction.
10. Test an endpoint where the HTTP request writes data; explain why rolling back the test thread's transaction is insufficient and demonstrate that cleanup deletes committed changes.

**Completion criteria:** every interaction runs independently and repeatably, `404` tests are unaffected by `200` states, cleanup executes even on assertion failures, parallel runs do not collide, and the Pact verifier tests the real Orders API rather than a test-fabricated response.

## Summary

**Isolating data and cleaning up after each interaction** is essential for Pact provider verification to yield trustworthy evidence. Provider states must prepare sufficient test data, requests must pass through real provider implementations, and teardown must restore resources that could affect later runs. In Java/Spring, pay close attention to transaction boundaries with `RANDOM_PORT` HTTP calls, lingering mocks/caches/events, and race conditions in parallel CI. Combining scoped fixtures, idempotent cleanup, isolated test databases, and Pact Broker version metadata exposes breaking integration changes without environment bugs masking them.