# What Integration Testing Is and the Interaction Bugs It Looks For

## Learning Objectives

After this lesson, you will be able to:

- Explain what integration testing verifies and how it differs from unit tests and end-to-end tests.
- Identify the integration boundaries to test across APIs, services, databases, message brokers, and external systems.
- Recognize bugs that only surface when components that work individually interact with each other.
- Design test cases based on observable behavior and state actually persisted or transmitted.
- Choose appropriate Spring TestContext, JUnit, Testcontainers, fixture, and data-isolation setups so tests run reliably on CI.

## 1. What Is Integration Testing?

**Integration testing** is the practice of testing one or more **interaction paths between real components** of a system to confirm that they collaborate according to an agreed contract. A service can pass every unit test and still fail when wired to a database, JSON converter, transaction mechanism, message broker, or another HTTP API.

For example, for an order creation operation, we have the following flow:

~~~mermaid
flowchart LR
    Client["HTTP client"] --> API["REST controller"]
    API --> Service["OrderService"]
    Service --> Repo["OrderRepository"]
    Repo --> DB[("PostgreSQL")]
    Service --> Outbox["Outbox / publisher"]
    Outbox --> Broker[("Message broker")]
    Service --> Payment["Payment HTTP client"]
    Payment --> Ext["Payment provider"]
~~~

One integration test might send a request into the controller, let the real service and repository execute, and verify that the data row has been written in PostgreSQL. Another might run the producer together with the broker and consumer to verify that the event is routed, deserialized, and processed correctly. **It is not mandatory to turn on the entire diagram in every test**; you must choose the interaction path that matches the risk being verified.

Three elements make an integration test meaningful:

1. **Clear boundaries:** which adapters, layers, or processes the test traverses; which components run for real and which are replaced with test doubles.
2. **Controlled input scenario:** data, configuration, dependency responses, and starting timing are prepared consistently.
3. **Verifiable outcomes:** beyond the HTTP status or return value, the test observes real effects such as committed data, received events, rolled-back transactions, or properly sent HTTP calls.

Therefore, starting a Spring ApplicationContext without testing a specific interaction behavior is only an application startup check, not enough to protect a business flow.

## 2. Distinguishing Test Levels

| Level | Typical Scope | Example Assertion | Prominent Bug Types |
| --- | --- | --- | --- |
| Unit test | A single function/class, dependencies usually replaced | Calculates total price correctly when a discount applies | Rules, logic branches, calculations |
| Integration test | Two or more components connected across a real boundary | POST create order flows through controller, service, JDBC, and PostgreSQL; order is committed | Configuration, mapping, SQL, transactions, protocols |
| Contract test | Exchange interface between provider and consumer | JSON response has the fields and types expected by the consumer | Incompatible contract changes on either side |
| End-to-end test | Journey from system entry point across multiple deployed systems | Customer creates an order and sees the delivery status | System-wide coordination, infrastructure, deployment bugs |

These levels **can overlap**. A contract test can use a real HTTP server; an integration test can be a slice of the system wide enough to resemble end-to-end. Labels matter less than stating accurately what the test actually covers.

For example: using Mockito to mock **OrderRepository.save(...)** in an OrderService test can verify that the service calls the repository with the right arguments, but cannot prove that the INSERT statement is valid, foreign keys exist, or commit occurred. Replacing the mocked repository with PostgreSQL in Testcontainers additionally tests those assumptions.

## 3. Interaction Bugs That Integration Tests Look For

| Boundary | Bugs That Can Slip Past Unit Tests | What the Test Should Observe |
| --- | --- | --- |
| HTTP ↔ controller ↔ service | Wrong path, Content-Type, validation constraints, JSON type conversion, error code mapping | Real request receives the expected 201/400/404/409 and response body |
| Spring DI / configuration ↔ components | Missing bean, wrong profile, misconfigured datasource or interceptor | ApplicationContext initializes and the flow uses the right dependencies |
| ORM/JDBC ↔ database | Wrong column name, SQL type, schema migration, foreign key, null value, dialect mismatch | Data is written/read accurately in the target database engine |
| Service ↔ transaction ↔ database | Partial write when a later step fails; event published before commit; transaction bypassed due to internal self-invocation | Related records commit/roll back together according to rules |
| Concurrency ↔ database | Two requests deducting inventory simultaneously, duplicate order codes generated, lost update, deadlock | Quantity invariants, uniqueness, and retry mechanism under contention |
| Producer ↔ broker ↔ consumer | Wrong topic/routing key, mismatched serializer version, wrong offset/ack/retry, duplicate delivery | Event reaches consumer and post-processing state is correct; duplicate events do not cause duplicate side effects |
| Service ↔ external HTTP API | Wrong URL, token, header, response schema, timeout, 429/5xx mapping | Client sends the right request and applies fallback/retry per policy |
| Security filter ↔ controller | Lost principal, missing scope/role, unintended unprotected endpoint | Authorized/unauthorized callers receive corresponding results and side effects |
| Cache ↔ data source | Reading stale data after update, wrong key, or expiration TTL | Read-after-write observes the right data version per policy |
| Time / numbers / encoding ↔ storage | UTC and timezone drift, decimal precision loss, unreadable new enum values | Values round-trip from request through database and back without distortion |

Distinguish between **component bugs** and **junction bugs**. For example, a miscalculating total price function is a logic bug catchable by unit tests; a price computed accurately in Java but rounded off when saved to a DECIMAL column with the wrong precision is a persistence integration bug.

### Real-World Symptoms

- The API returns **201 Created**, yet the transaction has not committed or a related record is missing.
- Every test using H2 passes, yet deploying to PostgreSQL fails on SQL statements or migrations.
- The producer sends a valid JSON string, yet the consumer expects a different field name and routes the message to a dead-letter queue.
- The service retries after a timeout, creating **two** payments due to a missing idempotency key.
- A provider-side error is turned into HTTP 200 or a generic 500, causing the client to misinterpret the business state.
- Two workers process the same event simultaneously, resulting in inventory being deducted twice.
- An API route works when calling the controller directly, yet is blocked by a security filter when passing through the HTTP stack.

Each of the examples above can happen even when every layer passes its own unit tests.

## 4. Choosing Scenarios from Business Invariants

Consider an ordering system consisting of a REST API, OrderService, PostgreSQL, a payment client, and an **OrderCreated** event. Do not start by asking "how many tests do we need?"; start by asking what **must always hold true** after a scenario:

| Scenario | Invariant to Protect | Boundaries That Must Be Traversed |
| --- | --- | --- |
| Valid order creation | API returns success status, and exactly one order exists with confirmed data | HTTP/controller → service → repository → PostgreSQL |
| Missing or invalid payload | API returns 400; no unintended order is created | JSON binding/validation → controller → persistence |
| Product out of stock | No negative inventory; no "confirmed" record is produced | Service → transaction → database |
| Payment fails | Not marked PAID; state or compensating action saved per specification | Service ↔ payment client ↔ database |
| Order saved while broker temporarily fails | Event to be sent is still retained for retry if the app uses transactional outbox | DB transaction → outbox → publisher |
| Consumer receives the same event again | Does not trigger two shipments or two debits | Broker → consumer → unique key / idempotency store |
| Another user accesses the order | Returns 403 or 404 per policy; does not leak data | Authentication/authorization → API → repository |

The "Invariant" column keeps tests from merely asserting that a method was called. For asynchronous processing, you need to define an **observation point**: for example, that the event has eventually been processed within a reasonable deadline, instead of expecting everything to happen instantaneously after the HTTP response.

## 5. JUnit + Spring TestContext + Real PostgreSQL Example

Suppose the application uses **Spring Boot 3.1+**, **JUnit Jupiter**, **Spring Boot Testcontainers**, **Testcontainers PostgreSQL**, and a POST /api/orders API. In this example, a fixture has already created a customer with id 101 and product BK-01 in stock; the orders table schema is initialized by the application's own migration.

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class OrderApiIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper json;

    @Test
    void createOrder_returns201_andPersistsDataToPostgres() throws Exception {
        // Independent fixture already created customer 101 and stock for BK-01.
        String request = """
                {"customerId":101,"sku":"BK-01","quantity":2}
                """;

        String response = mvc.perform(post("/api/orders")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(request))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.id").isNumber())
                .andReturn().getResponse().getContentAsString();

        long orderId = json.readTree(response).get("id").asLong();

        Integer count = jdbc.queryForObject(
                "SELECT COUNT(*) FROM orders WHERE id = ? AND status = 'CREATED'",
                Integer.class,
                orderId
        );
        assertThat(count).isEqualTo(1);
    }
}
~~~

**What does this test confirm?**

- **@SpringBootTest** opens the Spring ApplicationContext to run the application's real controller, service, repository, mappings, and transactions.
- **@AutoConfigureMockMvc** simulates requests through Spring MVC without opening a real TCP port. It tests routing, binding, filters applied within MockMvc, and the application layer; it **does not prove** deployed network or web server behavior.
- **@Container** starts a dedicated PostgreSQL instance for the test class; **@ServiceConnection** supplies connection details from the container to Spring Boot. This approach requires compatible dependencies and Spring Boot version.
- **JdbcTemplate** reads the real database after the API finishes processing. The assertion verifies the **persisted effect**, rather than trusting only the response or a mock call.

This is an **illustrative pattern**: endpoint names, tables/columns, fixture data, the CREATED status, and dependencies must match the real application. If business rules allow creating an order in PENDING status, the assertion must reflect that status rather than assuming CREATED.

To test **sockets, the HTTP server, and port configuration**, use **@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)** with a real HTTP client (such as properly configured TestRestTemplate or WebTestClient). To test PostgreSQL-specific SQL, keep real PostgreSQL; substituting H2 can miss dialect, index, and constraint differences.

### Trying Failure Paths Too

From the "order created successfully" case, build targeted variants:

1. Send a negative quantity: expect 400 and no increase in DB order count.
2. Send a nonexistent sku: verify the error code per contract and no partial data left behind.
3. Force the second write step to fail: verify the transaction rolls back all changes that require atomicity.
4. Send two requests with the same idempotency key: the system must not create two orders or two payment charges.
5. Send the same request when the caller lacks permissions: verify the status and that no side effect is created.

Do not enforce the example's status values, rollback, or retry if the application has different business policies. Use your system's acceptance criteria to define the right outcome.

## 6. Messaging Integration and External Dependencies

### Message Broker

For the **OrderCreated → broker → ShippingConsumer** flow, there should be at least one test using the same broker technology as production (for example Kafka or RabbitMQ running via Testcontainers) to verify topic/queue, routing, serialization, and consumer behavior. A test that only calls **onMessage(...)** directly bypasses most of that boundary.

Scenarios to prioritize: compatible message schema, messages potentially redelivered multiple times, consumer failing mid-processing before acknowledgment, properly configured retry/dead-letter handling, and message ordering if required by business rules. **"Exactly once" at the business layer** usually requires idempotency keys or uniqueness constraints; do not infer it just because the broker delivered one message in a single test run.

To verify reliable DB writes and event emission, **transactional outbox** can be used: create the order and outbox record in the same transaction; a publisher reads the outbox and sends the message. Tests should verify that the order and outbox commit or roll back together, and that publish failures preserve sufficient state for retry. This is an architectural choice, not a requirement for every application.

### External HTTP APIs

For third-party payment providers, integration tests typically run a stub server at the **network boundary** (such as WireMock or MockWebServer) instead of calling production. The application's real HTTP client still runs, while the provider side returns controlled responses.

A useful scenario set includes: 200/201 success, 400 for invalid request, 401 for wrong token, 429 rate limiting, 503 transient failure, response body differing from schema, and timeout. Verify **URL, method, headers, body**, error translation, retry/backoff, and whether retried requests carry the idempotency key when required.

Testing against a mock HTTP server only verifies **that the application adheres to the simulated contract**. It cannot prove that the real provider still honors the contract today; when needed, supplement with contract tests or controlled checks against the provider's sandbox.

## 7. Fixtures, Transactions, and Data Isolation

A reliable test must be able to run standalone, rerun, and execute in any order while yielding the same result for the same code, configuration, and input data.

| Practice | Why It Is Needed | Notes |
| --- | --- | --- |
| Ephemeral database container per test suite/class | Isolates from developer machines and other CI jobs | Run real migrations; avoid relying on a stale hand-crafted schema |
| Small, meaningfully named fixtures | Readers immediately see initial state | Create only the customer, product, and inventory needed for the scenario; avoid seeding all of production |
| Intentional cleanup or rollback | Tests do not pollute each other's data | Cleanup must respect foreign keys; parallel setups require data partitioning |
| Unique identifiers | Prevents collisions between concurrent tests | Can use UUIDs or a dedicated namespace per test |
| Controllable clock | Tests payment deadlines, TTL, expiration dates | Inject `Clock` when possible; do not depend on wall-clock time or CI machine timezone |
| Condition-based waiting for async | Consumers and publishers have latency | Poll until the invariant holds or timeout expires; avoid fixed `Thread.sleep` |
| Logs and failure evidence | Simplifies tracing flaky failures | Capture request/correlation id, container errors, and relevant DB/message state |

**Be careful with @Transactional on test methods:** Spring TestContext typically rolls back a test-managed transaction after each test, which is convenient for many repository tests. However, when requests go through an HTTP server on another thread, the server-side transaction is not inside the test's transaction; test-side rollback **cannot be relied upon for cleanup**. The same applies to messaging/async. Even when using MockMvc on the same thread, test rollback can mask real commit bugs. To verify committed data, let business code manage its own transaction and inspect state after the request finishes, using a dedicated cleanup mechanism.

Data isolation is not just deleting table rows. Do not let tests share topics, consumer groups, cache keys, server ports, or global mutable objects in ways that make outcomes order-dependent.

## 8. Process for Designing a Reliable Integration Test Case

1. **Pick a risk:** for example, an order returns 201 without being persisted, a consumer processes duplicates, or a client misinterprets a 503 response.
2. **Trace the path:** list the entry point, components running for real, simulated boundaries, and states to observe.
3. **Define the invariant:** express the outcome in terms of business rules, data, and final state; prefer observable assertions.
4. **Create minimal fixtures:** initialize just enough customer, product, permission, configuration, and dependency state.
5. **Trigger via the real entry point:** HTTP, repository adapter, event publish, or consumer; avoid shortcutting a method if that junction is the test target.
6. **Observe both output and effects:** status, response, data rows, events, outbound HTTP requests to dependencies, and rollback/retry state.
7. **Check negative scenarios:** invalid input, database errors, timeouts, duplicate deliveries, missing permissions, or concurrency contention according to risk.
8. **Rerun in an isolated environment:** with sensible timeouts, explicit cleanup, and sufficient diagnostics when CI fails.

A single test does not necessarily need many assertions; its assertions should jointly prove **one invariant**. If a test requires huge fixtures or too many systems, consider splitting by boundary so failures remain easy to isolate.

## 9. Misconceptions to Avoid

- **"Having @SpringBootTest means we already have good integration tests."** Initializing the context catches wiring bugs, yet does not verify interaction paths and business state unless you exercise them.
- **"Mocking the repository and calling the service still tests the database."** Mocks only check how the service calls the repository, not the real driver, migrations, constraints, and transactions.
- **"Every integration test must call real external services."** A controlled HTTP stub server is usually better suited for testing your own client; compatibility with the real provider needs a complementary verification channel.
- **"Using an in-memory database is always enough."** Only true if the risk does not depend on the target engine/dialect and supporting evidence exists.
- **"Passing the test means events are processed exactly once."** Running once does not prove idempotency under duplicate delivery or retries.
- **"Test rollback solves all isolation issues."** Background workers, requests on separate threads, and external services have independent transaction lifecycles.

## 10. Self-Check Practice Exercise

Design three integration test cases for a **POST /api/reservations** API: the service checks remaining capacity, writes the reservation to PostgreSQL, and publishes **ReservationCreated** via a broker.

- **Case A — happy path:** valid request returns status per API contract; DB has the reservation and remaining capacity decreases accurately; event carries the same reservation ID.
- **Case B — no capacity left:** no reservation exceeding capacity is created; no success event is emitted; error response matches contract.
- **Case C — duplicate event delivery:** consumer receives the same event twice yet creates only a single business effect in the target system.

For each case, specify: **entry point**, **real components**, **test doubles if any**, **fixture**, **invariant**, **how to observe DB/broker**, **cleanup approach**, and **coverage limits**. If you cannot point out what mechanism would let the test catch the bug you worry about, adjust the boundary or assertion before writing more code.

## Key Takeaway

Integration testing answers the question: **"When these components actually interact, do they uphold the contract and business invariants?"** Its value lies in catching bugs at the junctions: HTTP mapping, Spring configuration, database schemas and transactions, message serialization/retry/idempotency, and client behavior toward external dependencies. Use JUnit, Spring TestContext, Testcontainers, fixtures, and data isolation to turn those risks into repeatable evidence on CI.
