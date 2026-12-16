# Distinguishing Adapter-Focused Testing from Component-Flow Testing

## 1. Two Test Types Using Real Dependencies That Answer Different Questions

In the **Integration Strategy** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module, we learn how to verify real interactions across API, service, database, messaging, and external dependencies. JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation can all be used at both testing levels. The decisive difference lies in **the boundary exercised** and **the hypothesis the test must prove**.

Suppose an application handles order placement requests:

- An HTTP controller receives `POST /api/orders`.
- `CreateOrderService` validates the request, applies business rules, and calls `OrderPersistencePort`.
- `JpaOrderAdapter` implements the port to write orders into PostgreSQL via Spring Data JPA.
- The application may also have an `OrderEventPublisherAdapter` to send events through a broker.

In ports-and-adapters (hexagonal) architecture, a **port** is the contract that the core uses or provides; an **adapter** is the concrete class connecting that contract to a protocol, framework, or external system.

```mermaid
flowchart LR
    C["HTTP Client"] --> A["HTTP Controller<br/>Inbound adapter"]
    A --> S["CreateOrderService<br/>Use case / application"]
    S --> P["OrderPersistencePort"]
    P --> J["JpaOrderAdapter<br/>Outbound adapter"]
    J --> D[("PostgreSQL")]
    S --> E["OrderEventPort"]
    E --> K["KafkaPublisherAdapter"]
    K --> B[("Kafka broker")]
    classDef core fill:#edf4ff,stroke:#4d74a5,color:#18345a
    classDef edge fill:#f4f0e7,stroke:#947c51,color:#43351f
    class S,P,E core
    class A,J,K edge
```

Two key testing approaches:

1. **Adapter-focused integration test:** start `JpaOrderAdapter` and real PostgreSQL, call directly through `OrderPersistencePort`, then observe the data in the DB. Asks: *Does the adapter translate data, execute SQL/JPA operations, and honor the port’s contract?*
2. **Component-flow integration test:** send an HTTP request to the application, let controller → service → persistence adapter → PostgreSQL run together, then verify both the response and persisted state. Asks: *Do the component’s real layers collaborate properly to complete this business behavior?*

Here, a **component** can be an independently deployable application/service. “Component flow” means a path through the layers inside the component for a chosen scenario; it **is not automatically synonymous** with end-to-end testing across all microservices or full production infrastructure.

## 2. Adapter-Focused Testing: Concentrating on the Contract at One Boundary

An adapter translates between the application’s model or protocol and the technical interface of a dependency. Adapters are a frequent source of technical bugs: wrong column mapping, wrong enum handling, timezone issues, incompatible SQL, transaction configuration, HTTP headers, encoding, retries, or message serialization.

An adapter-focused test intentionally narrows the execution path:

```text
Test ──calls port──> Persistence Adapter ──JPA/SQL──> Real PostgreSQL
                     [object under test]             [real dependency]

Does not go through Controller or CreateOrderService.
```

### 2.1. Appropriate Structure and Assertions

Inputs should express the *port contract*—for example, an order with `requestId`, `productId`, `quantity`, `status`. Outcomes must be checked on the real dependency side or via the port interface; merely confirming a mock method was invoked is not enough for a DB integration test.

| Adapter Under Test | Dependencies That Should Be Present | Key Evidence |
| --- | --- | --- |
| Persistence adapter | PostgreSQL/MySQL matching target DB family, actual schema/migrations | Mapping, queries, constraints, insert/update/find, ordering, and filter conditions. |
| HTTP client adapter | Request-capturing HTTP stub like WireMock, or partner sandbox if needed | URL, method, headers, JSON, timeout/error mapping; stub does not prove real service compatibility. |
| Message producer adapter | Real broker running in Testcontainers when broker integration is the focus | Topic/queue, key, headers, payload serialization, publish/ack under test config. |
| Message consumer adapter | Real broker and relevant handler | Deserialization, mapping, valid/error message handling, ack/retry mechanisms in scope. |
| Cache adapter | Real Redis or equivalent target backend | Key encoding, TTL, serialization, read/write/invalidation for defined cases. |

Adapter-focused tests fit requirements that involve *data or protocol translation*: “persist `PENDING` as the right database value,” “HTTP client maps `404` to `NotFound`,” “Kafka message carries `orderId` in the key.” Because the test traverses few layers, failures point closely to the boundary.

### 2.2. Example: Verifying a JPA Adapter Against Real PostgreSQL

Suppose the system has port `OrderPersistencePort#save(Order)`, domain object `Order`, and adapter `JpaOrderAdapter`. The SQL schema has an `orders` table with columns `request_id`, `product_id`, `quantity`, `status`. Below is an illustrative test skeleton for **Spring Boot 3 + JUnit 5 + Testcontainers**, requiring class/schema names adapted to the project:

```java
@DataJpaTest
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
@Import(JpaOrderAdapter.class)
@Testcontainers
class JpaOrderAdapterIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired OrderPersistencePort adapter;
    @Autowired EntityManager entityManager;
    @Autowired JdbcTemplate jdbc;

    @Test
    void savesDomainOrderWithCorrectDatabaseMapping() {
        String requestId = UUID.randomUUID().toString();
        Order order = new Order(
                requestId, "SKU-42", 2, OrderStatus.PENDING
        );

        adapter.save(order);
        entityManager.flush(); // Force JPA to send SQL to the DB.
        entityManager.clear(); // Avoid reading an entity still cached in the persistence context.

        List<Map<String, Object>> rows = jdbc.queryForList(
                """
                select product_id, quantity, status
                from orders
                where request_id = ?
                """,
                requestId
        );

        assertThat(rows).hasSize(1);
        assertThat(rows.get(0).get("product_id")).isEqualTo("SKU-42");
        assertThat(((Number) rows.get(0).get("quantity")).intValue())
                .isEqualTo(2);
        assertThat(rows.get(0).get("status")).isEqualTo("PENDING");
    }
}
```

Imports for JUnit, Spring Data JPA, Testcontainers, Jakarta Persistence, AssertJ, and Java are omitted to keep focus on the boundary; the example assumes migrations created the corresponding schema. In a real project, ensure migrations run under the test profile and the adapter is imported with any required dependencies. `@ServiceConnection` may be used instead of `@DynamicPropertySource` on supported Spring Boot versions.

**What the test proves when green:** calling the persistence port goes through the real adapter, JPA generates valid DB operations, and PostgreSQL sees the asserted columns/values within the test’s transaction. It catches mapping/schema defects that repository-mocking unit tests struggle to catch.

**What the test does not prove:** that the controller accepts the request properly, that the service applies validation properly, that the full Spring application wires the right port implementation, or that the order committed after an HTTP request. By default, `@DataJpaTest` opens a transaction and rolls it back when the test ends; `flush()` verifies SQL execution, which is **not** equivalent to commit and durability evidence. If the goal is to verify commit/rollback at the request boundary, design a dedicated test with appropriate transaction handling.

## 3. Component-Flow Testing: Verifying Collaboration of Real Layers

For a business behavior, risks may sit **between** adapters and the application core: misconfigured dependency injection, controller mapping the wrong field, service forgetting to call a port, misplaced transaction boundaries, or exceptions turning into wrong responses.

A component-flow test picks a public entry point and observes external outcomes:

```text
HTTP Test
   ↓
Real Controller → Real CreateOrderService → OrderPersistencePort
                                                 ↓
                                         Real JpaOrderAdapter
                                                 ↓
                                          Real PostgreSQL

Assert: HTTP response + persisted data after request completes.
```

Such a test checks request/response contracts, Spring wiring, processing rules through the service, persistence operations, and part of transaction behavior all at once. It provides stronger evidence for a **specific business scenario** because multiple real layers participate; in return, failures require tracing a longer execution path.

### 3.1. Example: Traversing HTTP, Service, and PostgreSQL

Using the same order creation scenario, assume the API contract: `POST /api/orders` accepts `requestId`, `productId`, `quantity`; creation returns HTTP `201` with body containing `status = PENDING`; and the database stores exactly one matching record. The skeleton below exercises only the order-persistence flow; if the application must publish events, add a real broker or a deliberate test double and explicitly state it in the boundary.

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Testcontainers
class CreateOrderFlowIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    private String requestId;

    @Test
    void createsOrderThroughEntireComponentFlow() {
        requestId = UUID.randomUUID().toString();

        ResponseEntity<JsonNode> response = http.postForEntity(
                "/api/orders",
                Map.of(
                        "requestId", requestId,
                        "productId", "SKU-42",
                        "quantity", 2
                ),
                JsonNode.class
        );

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();
        assertThat(response.getBody().path("status").asText())
                .isEqualTo("PENDING");

        List<Map<String, Object>> rows = jdbc.queryForList(
                """
                select product_id, quantity, status
                from orders
                where request_id = ?
                """,
                requestId
        );
        assertThat(rows).hasSize(1);
        assertThat(rows.get(0).get("product_id")).isEqualTo("SKU-42");
        assertThat(((Number) rows.get(0).get("quantity")).intValue())
                .isEqualTo(2);
        assertThat(rows.get(0).get("status")).isEqualTo("PENDING");
    }

    @AfterEach
    void deleteFixture() {
        if (requestId != null) {
            jdbc.update(
                    "delete from orders where request_id = ?",
                    requestId
            );
        }
    }
}
```

Here too, imports and application build configuration are omitted. The test requires the appropriate dependencies (Spring Boot test, JDBC, PostgreSQL driver, Testcontainers JUnit/PostgreSQL), running Docker, and migrated schema. If related tables exist, cleanup must respect foreign-key order; in parallel suites, use an explicit database/schema/fixture isolation strategy rather than arbitrarily deleting shared data.

**What the test proves when green:** the HTTP request enters the application through a real port, layers are wired properly to produce the contracted response, and PostgreSQL holds the record carrying the unique ID created in that request. Since the request runs on a separate server thread and the verification query executes after the response returns, this shows database state is readable from the test side post-request, assuming the service completes writing before responding.

**What the test does not prove:** that every field, every error case, concurrent retries, idempotency, Kafka events, or real payment partners work properly. `@SpringBootTest` only loads the application under the active profile; if `OrderPersistencePort` is replaced by a mock or the datasource switches to H2, the scope of evidence changes accordingly. Always verify the actual beans and real connection sources.

### 3.2. Why Not Just Use `@DataJpaTest` for Everything?

`@DataJpaTest` focuses on a JPA-related slice and may exclude controllers, use cases, or other application beans. A test at this level answers “are the adapter’s mappings and queries right?” very well, yet does not protect the wiring of the full flow.

Conversely, `@SpringBootTest` initializes a broader scope, though **the annotation alone does not make a test a complete integration test**: the test must actually exercise the target layers and assert their observable effects. `@WebMvcTest` with a mocked service is a useful HTTP-layer test, not a controller → service → database flow test.

## 4. Comparison Table to Pinpoint the Right Scope

| Criterion | Adapter-Focused Test | Component-Flow Test |
| --- | --- | --- |
| **Primary question** | Does the adapter fulfill its contract at one boundary? | Do layers inside the component collaborate properly for a use case? |
| Test entry point | Port, adapter method, client, or handler | HTTP/API, application entry point, or chosen business entry |
| Real components | Target adapter and target dependency | Controller/handler, service, port, adapter, and in-path dependencies |
| Test doubles | Unrelated core can be replaced; partner HTTP can use a stub server | Only out-of-scope dependencies substituted, and substitutions disclosed |
| Prominent defects caught | SQL, mapping, serialization, headers, codecs, protocols, error mapping | Wiring, use-case orchestration, validation, transactions, error propagation, business outcomes |
| Defects easily missed | Controller/service not calling correctly, other flows needing the adapter | Unexercised branches/scenarios; rare adapter edge cases |
| Execution cost | Usually smaller with fewer beans/resources; real containers still have cost | Usually more beans and dependencies, higher startup and isolation cost |
| When red | Narrow root-cause localization | Evidence of end-to-end component behavior impact, broader diagnosis |
| CI stability | Good when fixtures, versions, and dependencies are controlled | Requires stricter control over data, ordering, synchronization, transactions, and resources |

Do not classify solely by whether Testcontainers is used. **The same PostgreSQL container** can back both an adapter test calling a port directly and a full component-flow test sending HTTP; the objective, entry point, and assertions define the scope.

## 5. How the Two Test Levels Catch the Same Bug Differently

Suppose the system suffers the following defects:

| Faulty Change | Adapter-Focused Test | Component-Flow Test | Reason |
| --- | --- | --- | --- |
| `OrderStatus.PENDING` mapped wrongly as `NEW` in JPA entity | **Can catch**, if asserting actual column value | **Can catch**, if asserting persisted status | Both traverse the real adapter with suitable assertions. |
| `CreateOrderService` forgets to call `save()` | **Cannot catch** with a test calling adapter directly | **Can catch** by asserting DB data after HTTP | Defect sits in use-case orchestration. |
| Controller maps `quantity` from request wrongly | Cannot catch | Can catch | Adapter entry point bypasses HTTP mapping. |
| App DI config injects wrong adapter | Might miss if using explicit `@Import` | Can catch if running app-like context | Adapter test forces implementation selection to focus on its contract. |
| PostgreSQL rejects column type due to bad schema migration | Can catch with real DB/migration | Can catch with real DB/migration | Observes the same database boundary. |
| Service commits before/after wrong write relative to contract | Often insufficient evidence if only testing adapter in rollback tx | Can catch by triggering failure case and checking DB post-request | Requires observing transactions at the use-case boundary. |
| Kafka publish fails | Not caught by persistence adapter test | Caught only if broker/publisher is on the tested flow and observed | “Full flow” must clearly define which flow is exercised. |
| Same request running concurrently creates duplicate rows | Not caught with a single call | Not caught with a single request | Needs dedicated concurrency/idempotency test. |

**Important:** “can catch” depends on **specific assertions**, test data, and real component participation. No test level automatically catches every bug in its category.

## 6. Designing an Effective Combined Strategy

The two test levels complement each other. A commonly effective approach is testing **technical contracts at adapters** thoroughly with boundary and error cases, then selecting **representative, high-risk business flows** to traverse real components.

### 6.1. Allocation Example for the Order Placement Flow

| Evidence Layer | Scenarios to Include | Why Test at This Level? |
| --- | --- | --- |
| Use-case unit tests | Negative quantities rejected, pricing rules, business branching | Fast feedback, many logic variants, can use fake ports. |
| Persistence adapter integration | Save/find/update, status mapping, unique constraint on `request_id`, filtered queries | Needs real schema and database; no HTTP/controller needed. |
| HTTP client adapter integration | Request/response JSON, auth header, timeout, error mapping with mock server | Focuses on client protocol compatibility without external service dependency. |
| Messaging adapter integration | Key, headers, JSON serializer, and publish/consume with Testcontainers broker | Needs real broker to verify messaging integration. |
| Component-flow integration | Valid order → `201` + DB saved, validation error → `400` + not saved, DB save error → proper response and rollback | Needs multi-layer path and verification of business side effects. |
| Contract/E2E/operational check | Downstream consumer understands event, partner sandbox, multi-service flow, load and network faults | Adds evidence beyond a single component’s boundary. |

Not every unit test branch needs an identical component-flow duplicate. Pick representative flows by risk: multiple connection points, critical transactions, frequently changing dependencies, or high-impact failures.

### 6.2. Five Questions to Pick the Test Level

1. **Where is the defect likely to live?** If in SQL/JSON mapping, prioritize adapter. If in controller–service–port coordination, prioritize component flow.
2. **What is required to produce evidence?** “Port saves the right enum” needs a real DB; “valid request creates an order” needs a real entry point and service.
3. **Which dependencies must be real?** Use PostgreSQL/Testcontainers to test PostgreSQL; use WireMock when controlling external HTTP faults; to prove real partner compatibility, add real partner/sandbox tests.
4. **Which assertions confirm observable consequences?** Check HTTP status **and** DB/events when required by the contract; avoid asserting only mock interactions.
5. **Is CI cost proportional to risk?** Leverage isolated fixtures and test slices where suitable; keep a strong enough full-flow set to catch wiring and transaction bugs.

Rule of thumb: when a simple assertion can be written at the boundary closest to a defect, catch it there; add flow tests to protect **wiring and business outcomes** that adapter tests cannot see.

## 7. Pitfalls Where Test Names Misrepresent Actual Scope

### 7.1. Calling It “Full Flow” While Mocking a Key Port

```java
@SpringBootTest
class CreateOrderFlowTest {
    @MockitoBean // Or @MockBean in older Spring Boot versions.
    OrderPersistencePort orderPersistence;
}
```

If verification stops at a mock, the test proves the controller/service **attempted to call the port**, not that data was persisted. That can be a valid choice when isolating DB risk, provided the test name, description, and conclusions accurately reflect the boundary. `@SpringBootTest` does not automatically make outbound integrations real.

### 7.2. Calling It “Adapter Integration” While Mocking All Dependencies

```java
@Mock Repository repository;
JpaOrderAdapter adapter = new JpaOrderAdapter(repository);

adapter.save(order);
verify(repository).save(any());
```

This is an interaction test of the adapter against a fake repository; it does not pass through SQL, schema, or DB engine. To test persistence integration, keep the real repository/JPA and database inside the test boundary.

### 7.3. Testing Transactions Inside the Same Transaction and Assuming Commit

`@DataJpaTest` typically starts a transaction for the test and rolls it back afterward; the JPA persistence context can return data from its cache. Call `flush()` and perform an appropriate read to check SQL execution. If requirements involve commit, rollback at the HTTP boundary, or post-failure durability, design tests that observe **outside the transaction boundary being tested**; do not treat re-reading an entity in the same persistence context as sufficient proof.

With `RANDOM_PORT`, requests run on a separate server thread, so the test method’s transaction does not automatically roll back server-side operations. Use unique fixture IDs, reliable cleanup, and if post-response commit verification is needed, read state from the database on the test side.

### 7.4. Testing Async Flows with Fixed Sleeps

For event consumers or outbox publishers, `Thread.sleep(...)` makes tests slow and flaky. Wait for a **business condition** with a bounded timeout:

```java
await().atMost(Duration.ofSeconds(10)).untilAsserted(() -> {
    assertThat(jdbc.queryForObject(
            "select count(*) from processed_events where event_id = ?",
            Integer.class,
            eventId
    )).isEqualTo(1);
});
```

Waiting with Awaitility only checks the scenario within the observation window. To prove idempotency under redelivery, you must **intentionally send a duplicate event** and assert the corresponding side effects; seeing one event processed once does not support that conclusion.

### 7.5. Unisolated Fixtures Causing False “PASS”

If multiple tests share `requestId = "ORDER-1"`, querying and finding a pre-existing record can make the test pass even when the current run wrote nothing. Generate unique IDs, control inputs, clean up in proper order, and avoid unisolated shared databases during parallel CI runs. Also specify who creates the schema, which migrations run, and which container version is used.

## 8. Stating Conclusions Proportionate to Evidence

| Observed Result | Grounded Statement | Overstated Claim |
| --- | --- | --- |
| `JpaOrderAdapterIT` passes on PostgreSQL 16 | “The adapter writes `PENDING`, `quantity = 2`, and `productId` to the expected columns in the tested scenario.” | “The application’s order creation flow works.” |
| `CreateOrderFlowIT` passes when sending HTTP to the app | “Valid HTTP order creation returns `201` and the matching record is present in the configured PostgreSQL.” | “All orders, retries, and distributed failures are handled properly.” |
| HTTP client adapter passes with WireMock | “The client builds the expected request and handles stubbed responses for the asserted cases.” | “The production partner will definitely accept our requests.” |
| Kafka producer adapter publishes a message | “A message with the asserted key/payload appeared on the broker in the test.” | “All downstream consumers process it accurately and exactly once.” |

When reviewing a test, you can fill in this template:

> **Entry point:** [port/HTTP/message]. **Real execution path:** [layers and dependencies]. **Substitutions:** [which mocks/stubs]. **Observations:** [response, DB, event]. **Conclusion:** [what the test verified]. **Limits:** [what was not tested].

This template helps readers grasp what a test means without guessing from class names or annotations.

## 9. Practice Selecting Test Boundaries

**Scenario A.** The create-order API returns `201` yet the `quantity` column becomes `0` in PostgreSQL. Which test should you write first?

Hint: add an **adapter-focused test** with input `quantity = 2` and a query reading the `quantity` column directly to isolate mapping. Afterward, if you want to guard data flow from HTTP through service to DB, add a **component-flow test** from request to record.

**Scenario B.** `JpaOrderAdapterIT` passes, yet the production endpoint returns `500` because Spring fails to inject `OrderPersistencePort`. Which test is likely to catch this?

Hint: a **component-flow test** running a Spring context configured close to the deployed application verifies bean wiring. An adapter test using `@Import(JpaOrderAdapter.class)` can pass even when production wiring is broken.

**Scenario C.** The Kafka adapter test passes, yet an order creation request succeeds without emitting an event. Which test needs to be added?

Hint: a **component-flow test** traversing the service and event-emission path, with a real broker or observed outbox. An adapter test only proves publishing works when **called**, not that the use case actually calls publish at the right time.

**Scenario D.** Component flow passes with WireMock, yet the real partner rejects the signature header.

Hint: keep the adapter-focused test to catch signature-generation regressions using grounded test vectors; add **contract tests or sandbox integration** with the real partner for compatibility evidence at the partner boundary. Success against one stub cannot be generalized to every external environment.

## Conclusion

**Adapter-focused testing** answers whether a technical connection point implements its contract properly with the dependency under test. **Component-flow testing** answers whether real layers collaborate to complete a chosen business behavior. Both levels can share JUnit, Spring, and Testcontainers, differing in entry point, execution scope, assertions, and inference limits. An effective integration strategy keeps adapter tests deep enough to guard individual boundaries while maintaining representative flow tests to guard wiring, transactions, and use-case side effects in CI.
