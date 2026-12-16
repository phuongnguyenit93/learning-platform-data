# Keeping Each Scenario Narrow Enough to Pinpoint Failure Causes

## 1. Why Does Scenario Narrowness Determine Diagnostic Value?

In the **Scenario Design** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, we design integration tests to verify real interactions across APIs, services, databases, messaging, and external dependencies. JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation help the test suite run stably in CI. Yet a test can use all those tools and still become hard to maintain if it packs too many distinct behaviors into a single scenario.

Consider a test named `completeOrderJourney()` doing these steps sequentially:

1. Create an account and log in.
2. Create a product and apply a promo code.
3. Call the order creation API and verify rows in PostgreSQL.
4. Stub payment partner success and confirm payment.
5. Wait for a Kafka message and verify the consumer updates inventory.
6. Simulate a network failure, resend the request, and verify the final outcome.

If the test fails because no event appears, the cause could be the API failing to create the order, payment failing, transaction not committing, outbox not written, publisher crashing, broker not receiving, consumer not running, wrong correlation ID assertion, or too short a timeout. The test exercised a broad flow yet **fails to narrow down the root cause quickly**.

A better design goal is:

> **Each test scenario must answer one specific behavioral question, with an entry point, initial conditions, integration boundary, and evidence clear enough that on failure readers know where to investigate first.**

“Narrow enough” does not mean calling a single method, writing a single assertion, or mocking every dependency. A scenario may need real HTTP, real service, and real PostgreSQL to prove **one business behavior**. What to avoid is chaining unrelated business decisions, multiple failure modes, and unconnected seams into one long sequence.

## 2. Distinguishing Integration Scope from Number of Behaviors in a Scenario

There are two separate axes:

- **Integration boundary:** which real components execute, e.g., HTTP → controller → service → PostgreSQL; or consumer → Kafka → database.
- **Scenario breadth:** how many independent behaviors the test asks to prove, e.g., “create valid order,” “reject duplicate order,” “roll back on error,” and “publish event.”

A test traversing multiple layers can still be narrow if those layers **all serve a single outcome under proof**. Conversely, a test calling a single adapter can still be too broad if it performs save, update, delete, retry, and timing checks in the same `@Test`.

```mermaid
flowchart TD
    R["A business requirement"] --> Q{"Which behavior needs proof?"}
    Q --> A["Create valid order"]
    Q --> B["Reject duplicate request"]
    Q --> C["Roll back on write failure"]
    Q --> D["Publish event on commit"]
    A --> A1["HTTP → Service → PostgreSQL"]
    B --> B1["HTTP → Service → Unique constraint/DB"]
    C --> C1["Service → Transaction → PostgreSQL"]
    D --> D1["Service/Outbox → Broker"]
```

The diagram shows **separate scenarios**, not four mandatory sequential steps in one test. What they share is choosing the real boundary suited to the targeted class of defects.

| Design | Exercised Boundary | Behaviors Questioned | Assessment |
| --- | --- | --- | --- |
| Send one valid request and check response + saved order | HTTP, service, PostgreSQL | One: valid order creation | Narrow, diagnosable. |
| Send duplicate request and check `409` + order count unchanged | HTTP, service, PostgreSQL | One: protecting request uniqueness | Narrow; needs pre-existing order fixture. |
| Create order, pay, send email, emit event, retry, then check all | Multiple systems/dependencies | Many | Very hard to isolate root cause on failure. |
| Call service with mocked repository and claim PostgreSQL committed | Service + mock | One, but lacks real dependency | Narrow in code yet **wrong evidence boundary**. |

Never use narrowness as an excuse to strip out integrations needed to catch the target bug. If the requirement is “order state commits after HTTP request,” running a real DB and querying after the request is core to the test.

## 3. Structure of an Easily Diagnosable Scenario

Before writing code, fill in these five elements:

| Element | Question to Answer | Example |
| --- | --- | --- |
| **Given — initial state** | Which data, permissions, config, and dependencies must exist beforehand? | No order with the new `requestId`; PostgreSQL has schema. |
| **When — single trigger** | Which action triggers the behavior under test? | `POST /api/orders` with `quantity = 2`. |
| **Then — observed outcome** | Which public evidence or durable state expresses the contract? | HTTP `201`, new order has `status = PENDING` and `quantity = 2`. |
| **Real boundary** | Which components must run for real for assertions to matter? | Controller, service, JPA adapter, and PostgreSQL. |
| **Faults localized** | If it fails, which area is inspected first? | Request mapping, order creation rules, persistence/commit. |

Example of a strong description:

> **Given** an unused `requestId` and a valid product, **When** sending `POST /api/orders` with quantity `2`, **Then** the API returns `201` and PostgreSQL contains exactly one `PENDING` order matching that `requestId`.

The precondition “valid product” should come from an explicitly created fixture or a stably managed reference product. A test must never fail unexpectedly because a product used in another test was deleted.

### Can One Test Have Multiple Assertions?

**Yes.** “One scenario, one behavior” does not mean “one `assertThat`.” To verify order creation, you may need to verify HTTP `201`, response containing an order ID, and an accurate database row written. Together they reinforce **one cohesive business outcome**.

Assertions make a test too broad when groups serve independent questions—such as simultaneously verifying stock deduction, email formatting, payment retry, and order cancellation. In that case, split tests by behavior.

A helpful rule of thumb is asking: **If this assertion fails, are the same business requirement and same component group under investigation?** If not, consider splitting into another scenario.

## 4. Splitting an Overloaded Test into Clearly Named Scenarios

Suppose requirements include creating orders, blocking duplicate requests, notifying via Kafka, and rolling back on errors. A poorly diagnosable test looks like:

```java
@Test
void createOrderEverythingWorks() {
    // Create account, create product, create order.
    // Resend requestId, check duplicate.
    // Trigger database error to check rollback.
    // Wait for Kafka event and verify consumer.
    // Test payment client timeout.
    // Then assert all results at the end.
}
```

A failure in step one stops subsequent steps from executing, masking independent bugs. Even with multiple assertions, readers struggle to separate broken preconditions from a broken feature under test.

Replace with a scenario matrix:

| Separate Scenario | Minimal Given | Single When | Core Then | Primary Boundary |
| --- | --- | --- | --- | --- |
| `createsValidOrder` | Valid product; fresh ID | Create order | `201` + `PENDING` order in DB | API → service → DB |
| `rejectsDuplicateRequestId` | An order with same ID already exists | Send duplicate request | `409` per contract + no second order | API → service → DB |
| `rejectsInvalidQuantity` | Fresh ID; quantity `0` | Create order | `400` + no new order | API → validation → DB |
| `rollsBackOnPersistenceFailure` | Way to inject error after intermediate write | Trigger failing transaction | Error response per contract + no partial data left | Service → transaction → DB |
| `publishesOrderCreatedEvent` | Eligible order; real broker | Trigger create/publish behavior | One event with matching key and payload appears | Application/outbox → broker |
| `consumesDuplicateEventIdempotently` | Event ID and target data prepared | Send same event twice | Only one business side effect created | Broker → consumer → DB |

Each test runs independently and gives a **distinct failure signal**. You can reuse fixture helpers and Testcontainers to lower startup cost, without turning helpers into hidden multi-step unrelated workflows.

Note that `409`, `400`, `201`, and event names are **example contracts**. Other projects may use idempotent success responses, different validation error types, or other status codes. Tests must follow the application's real contract.

## 5. JUnit + Spring TestContext + PostgreSQL Testcontainers Example

Suppose a Spring Boot app has:

- `POST /api/orders` accepting `requestId`, `productId`, and `quantity`;
- valid requests returning HTTP `201`, body with `status = PENDING`, and saving a row in `orders`;
- duplicate `requestId` returning `409 Conflict` and **creating no extra** record;
- table `orders(request_id, product_id, quantity, status)` created via migrations with unique `request_id`;
- no required outbound payment/messaging on this path, or those dependencies are explicitly configured outside these two scenarios' scope.

The two tests below share infrastructure yet verify **two independent behaviors**. The second test **inserts the existing order fixture directly into the DB**, avoiding any dependency on the first test succeeding first.

```java
import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.util.List;
import java.util.Map;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Testcontainers
class CreateOrderScenariosIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void usePostgres(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    // JUnit creates a separate instance per test method by default.
    private String requestId;

    @Test
    void givenNewId_whenCreate_thenReturn201AndPersistOnePendingOrder() {
        // Given: fresh ID, independent of other test data.
        requestId = UUID.randomUUID().toString();
        Map<String, Object> body = Map.of(
                "requestId", requestId,
                "productId", "SKU-42",
                "quantity", 2
        );

        // When: exactly one order creation request.
        ResponseEntity<JsonNode> response =
                http.postForEntity("/api/orders", body, JsonNode.class);

        // Then: response and DB state describe one cohesive outcome.
        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();
        assertThat(response.getBody().path("status").asText())
                .isEqualTo("PENDING");

        List<Map<String, Object>> rows = jdbc.queryForList(
                """
                select product_id, quantity, status
                from orders where request_id = ?
                """,
                requestId
        );
        assertThat(rows).hasSize(1);
        assertThat(rows.get(0).get("product_id")).isEqualTo("SKU-42");
        assertThat(((Number) rows.get(0).get("quantity")).intValue())
                .isEqualTo(2);
        assertThat(rows.get(0).get("status")).isEqualTo("PENDING");
    }

    @Test
    void givenExistingId_whenCreate_thenReturn409WithoutSecondOrder() {
        // Given: seed fixture directly, independent of create API.
        requestId = UUID.randomUUID().toString();
        jdbc.update(
                """
                insert into orders(request_id, product_id, quantity, status)
                values (?, ?, ?, ?)
                """,
                requestId, "SKU-42", 2, "PENDING"
        );

        // When: exercise the exact duplicate requestId scenario.
        ResponseEntity<JsonNode> response = http.postForEntity(
                "/api/orders",
                Map.of(
                        "requestId", requestId,
                        "productId", "SKU-42",
                        "quantity", 2
                ),
                JsonNode.class
        );

        // Then: contract response and no additional row.
        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CONFLICT);
        Integer count = jdbc.queryForObject(
                "select count(*) from orders where request_id = ?",
                Integer.class,
                requestId
        );
        assertThat(count).isEqualTo(1);
    }

    @AfterEach
    void removeFixture() {
        if (requestId != null) {
            jdbc.update("delete from orders where request_id = ?", requestId);
        }
    }
}
```

This is an **illustrative example under an assumed contract**; adapt models, schemas, migrations, endpoints, and config beans to your project. Required libraries typically include `spring-boot-starter-test`, `spring-boot-starter-jdbc` if the app lacks JDBC, PostgreSQL JDBC driver, and Testcontainers JUnit Jupiter/PostgreSQL modules. The example requires Java supporting text blocks (`"""`), Spring Boot with `TestRestTemplate`, and Docker capable of running containers.

### Why Are These Two Tests Easier to Diagnose?

If `givenNewId_whenCreate_thenReturn201AndPersistOnePendingOrder` fails on HTTP status, inspect API/controller/service; if HTTP succeeds yet the query returns empty, inspect persistence port calls, transaction commit, mapping, and datasource. If the row exists with wrong `quantity`, investigate field passing or JPA mapping.

If `givenExistingId_whenCreate_thenReturn409WithoutSecondOrder` fails, focus directly on duplicate handling or unique constraints. Because the fixture is inserted into the DB **before the request**, we do not depend on another create-order API call to prepare the state.

Both tests still contain multiple assertions, yet they guard two **behaviors with clear names and boundaries**. Identifying rows by unique UUID keeps them independent of execution order.

### Limitations to State Explicitly

- Querying JDBC after the HTTP response observes DB state at that moment. It does not prove Kafka events were sent, real payment partners ran, or all transaction cases are sound.
- `@SpringBootTest(RANDOM_PORT)` executes requests on a separate server thread. Putting `@Transactional` on the test **does not automatically roll back** commits made by the server; explicit cleanup/fixture isolation is required. The example deletes by `requestId` in `@AfterEach`.
- If tables have child tables, foreign keys, or other side effects, cleanup must respect those relations; in parallel CI runs, use properly isolated databases/schemas or data keys.
- The “duplicate ID” test only covers **sequential requests against pre-existing data**. It **does not yet** prove duplicates are prevented under race conditions when two requests arrive concurrently; a dedicated concurrency scenario is needed.
- The code above does not prove transaction isolation levels or rollback on error; those require targeted tests at transaction boundaries.

## 6. Using Fixtures to Keep Scenarios Independent

A common source of ambiguity is an **overly long Given**. A “reject duplicate request” test that creates a user, shops, pays, sends email, and completes an order through multiple prior APIs depends on every setup step. When a setup step breaks, the test stops answering the duplicate question.

Prefer:

1. **Minimal fixtures:** create only data strictly required for the initial state; omit unrelated fields if the schema allows.
2. **Appropriate seeding point:** call the API when data-creation rules themselves are under test; use repositories/JDBC/fixture factories when merely establishing pre-existing state.
3. **Unique identifiers:** random IDs/correlation IDs per test, querying strictly this run's data.
4. **Predictable cleanup:** delete only the test's own data or use dedicated containers/schemas; never delete data owned by other tests.
5. **Pinned configuration:** explicit migrations, timezones, fake clocks when needed, feature flags, and image versions.

Seeding fixtures via direct SQL bypasses validation and domain invariants. This is acceptable **when the fixture represents a valid state that genuinely occurs in production**. If SQL creates an impossible state, the test exercises an artificial scenario and yields misleading conclusions. When fixtures involve rich relationships and rules, use builders or factories enforcing invariants rather than repeating unrelated UI/API flows.

### How Do Transactions and Rollback Affect Narrowness?

A test annotated with `@Transactional` calling a repository and reading back inside the same transaction does not prove data committed. Tests may roll back at the end, whereas production relies on transaction boundaries in services or message handlers.

If the question is **“when the second write step fails, no partial first write remains,”** create a dedicated scenario:

```text
Given: a valid request and a mechanism injecting failure at the second write step
When:  trigger the use case inside a real transaction boundary
Then:  receive contract-defined error; from an observation after the transaction closes,
       no partial data from the first write step exists.
```

Do not mix that test with happy-path checks, Kafka publishing, payment retries, or complex cleanup. Specify exactly where the fault is injected; never rely on random environmental failures as test inputs.

## 7. With Messaging, One Scenario Needs One Primary Observation Point

Asynchronous tests easily bloat because they wait on many parts: publisher, broker, consumer, database, email. First decide which piece is under test:

| Question | When to Split into Its Own Test? | Primary Observation Point |
| --- | --- | --- |
| Does the producer emit the right event? | When risk lies in serialization, key, headers, topic | Message on real broker. |
| Does the consumer handle the event? | When risk lies in deserialization, mapping, DB writes | DB state or side effect produced by consumer. |
| Does redelivery cause duplicate side effects? | When consumer must be idempotent | After sending duplicate event ID, side effect exists once. |
| Is outbox committed with order? | When protecting DB atomicity | Order row and outbox row in the same transaction. |
| Does the system retry on transient broker failure? | When testing resilience and backoff | Observable retry frequency/conditions and post-recovery outcome. |

For example, a consumer test should create a dedicated `eventId`, publish a message to a real broker, and wait until the **business condition** holds:

```java
// Conceptual example: fixture and real broker are already configured.
kafkaTemplate.send("order-created", eventId, payload).get();

await().atMost(Duration.ofSeconds(10)).untilAsserted(() -> {
    Integer count = jdbc.queryForObject(
            "select count(*) from processed_events where event_id = ?",
            Integer.class,
            eventId
    );
    assertThat(count).isEqualTo(1);
});
```

This snippet assumes `KafkaTemplate`, Awaitility, table `processed_events`, and a real consumer. `get()` only waits for producer send completion per client contract, not consumer execution; assertions inside `untilAsserted` observe the consumer's side effect. Bounded timeouts are required; avoid `Thread.sleep(5000)` as fixed synchronization.

If the test times out, capture the event ID and broker/consumer status to separate “not published,” “consumer did not receive,” “consumer threw error,” and “wrong data assertion.” Avoid mixing email notifications or payment logic into the same consumer test.

## 8. Matrix for Isolating Failure Root Causes

A diagnosable test does not require every error to have **only one** possible cause. Multiple bugs can share a symptom. The goal is narrowing down the **likely fault group** with clear observational data to guide investigation.

| Symptom | Evidence to Inspect Next | Likely Root Cause Group |
| --- | --- | --- |
| HTTP `500` in valid order creation test | Response body/logs by correlation ID, exception cause | Wiring, unexpected validation, service, DB connection/constraint. |
| HTTP `201` yet DB has no order | Query right datasource and request ID, transaction logs, mappings | Write never called, async path, rollback/commit, querying wrong DB. |
| DB has order yet `quantity` is wrong | Request payload, DTO mapping, domain object, SQL/JPA mapping | Dropped field or wrong data conversion. |
| Duplicate request returns `201` and creates extra row | Unique constraint, idempotency logic, before/after row counts | Missing duplicate check, missing constraint, or unhandled race. |
| No Kafka event seen after timeout | Outbox row, publisher log, broker topic/key, consumer group | Event not created, wrong topic, producer error, wrong consumer/observer. |
| Test passes standalone, fails in suite | Fixture collisions, clock, transactions, shared container, parallel runs | State leak, execution order, resource contention. |

The narrower the scenario and the clearer the test name, the closer CI failure logs point to the line needing a fix.

## 9. Naming and Organizing Tests to Aid Investigation

Good test names express **key condition, action, and outcome**:

```java
// Usually hard to interpret when CI turns red
void testOrder();
void testHappyPathAndErrors();
void shouldWork();

// Expresses strictly one behavior
void givenValidOrder_whenCreate_thenPersistPendingOrder();
void givenDuplicateRequestId_whenCreate_thenRejectWithoutNewRow();
void givenInvalidQuantity_whenCreate_thenReturn400WithoutPersisting();
void givenDatabaseFailure_whenCreate_thenRollbackOrderWrite();
void givenDuplicateEvent_whenConsume_thenApplyBusinessEffectOnce();
```

Avoid stuffing technical details into names: “PostgreSQL 16.2,” “container started at 07:00,” or “entity manager cleared” belong in setup or diagnostic reports. Keep names aligned with the stable business contract while environment details appear in failure diagnostics.

A clean suite layout:

```text
integration/
  persistence/
    JpaOrderAdapterIT
  api/
    CreateOrderScenariosIT
    OrderValidationIT
  messaging/
    OrderEventProducerIT
    OrderEventConsumerIT
  transactions/
    OrderRollbackIT
```

This is just an example layout; do not restructure an existing project if its current layout is already clear and well-managed. Tests needing the same container can share provisioning mechanisms appropriately, provided business data is never shared accidentally.

### Avoiding Hard-to-Analyze Assertions

```java
// Cryptic: failure could live at any layer.
assertThat(response.toString() + rows + events)
        .contains("PENDING");

// Clearer: target each observable surface of the same behavior.
assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
assertThat(rows).hasSize(1);
assertThat(rows.get(0).get("status")).isEqualTo("PENDING");
```

Failures in the second and third assertions show DB data is wrong in distinct ways. If both response and database belong to one “create order successfully” behavior, they fit well in one test; if sending emails is a separate requirement, put it in its own test.

## 10. When Should You **Not** Split Further?

Splitting scenarios helps diagnosis and protects contracts. Splitting too far destroys proof of real collaboration:

- If a test only checks controller returning `201` with a mocked service, it does not protect the path to PostgreSQL. To verify “HTTP creates order and persists to DB,” traverse all necessary boundaries.
- If you only verify a repository saves a record, it does not prove the service passed the right quantity or placed the right transaction boundary.
- If a producer test verifies an event yet no test checks that the service **actually triggers** the producer after commit, wiring bugs between layers slip through.

Therefore, a balanced strategy keeps **a few end-to-end integration scenarios** for critical journeys alongside narrow adapter and component tests for fault localization. You neither need one mega-test doing everything nor solely tiny unit tests.

Follow this principle:

> **Keep enough real layers to verify what you must trust; keep few enough behaviors so failures remain traceable to their root cause.**

## 11. Checklist Before Pushing Scenarios to CI

- [ ] Test name clearly states **one behavior** and expected outcome.
- [ ] `Given` includes only preconditions strictly required to trigger that behavior.
- [ ] `When` performs one primary trigger, not a chain of unrelated business actions.
- [ ] Assertions verify one cohesive contract and produce readable failure messages.
- [ ] Real or stubbed boundaries for API/service/database/broker/client are explicitly declared.
- [ ] Fixtures use unique IDs, are order-independent, and rely on no leftover data from prior tests.
- [ ] Transactions and data reads prevent false passes on uncommitted state.
- [ ] Async tests use condition waiting, bounded timeouts, and traceable IDs.
- [ ] Cleanup never touches other tests' data; parallel execution strategy exists when needed.
- [ ] On failure, name and assertions point directly to **which area to investigate first**.

## 12. Scenario Decomposition Exercise

Given an initial test:

> “Log in, create order, pay, emit event, wait for consumer, check inventory, then retry payment to ensure no duplicate.”

Redesign into independent tests. One approach:

1. **Order creation:** valid request → `201` and one order in DB.
2. **Payment authorization:** eligible order → payment gateway called per contract; test real compatibility in a separate sandbox test when needed.
3. **Event publication:** order transitions state per contract → event with matching key and payload appears on broker.
4. **Consumer effect:** valid message → inventory state updates strictly once.
5. **Duplicate payment:** payment identifier already exists → system performs no second payment side effect.

For each test, write Given, When, Then, and real boundaries. If the “duplicate payment” test would otherwise walk through login–create order–pay, seed the “already paid” state directly using a valid fixture. Walk the full chain in setup only when linking those steps together is itself the behavior under test.

**Self-check question:** If `Consumer effect` fails while `Event publication` stays green, where has the search narrowed? You can prioritize the consumer, deserialization, inventory-write transaction, or test observation logic rather than starting at the order creation controller and service. That is the diagnostic payoff of splitting scenarios.

## Conclusion

A good integration test does not have to be short in line count or real components. It needs to be **behaviorally narrow enough** that every failure carries clear meaning: known initial state, intentional trigger, explicit real boundaries, and accurate observations. Separating happy paths, validation, duplicates, transactions, and messaging into dedicated scenarios makes CI failures actionable, eliminates order dependencies, and ensures reproducibility—while preserving the real integration layers needed to prove components collaborate rather than merely testing mocks.
