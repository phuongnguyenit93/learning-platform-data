# Organizing Integration Tests by Boundaries and Capabilities to Protect

## 1. Why Does Test Code Architecture Matter?

In a Spring application, a business request can pass through an HTTP API, an application service, a repository, a database, a message broker, and an HTTP client calling a partner system. Integration tests verify the real coordination among these components. However, as the number of tests grows, the problem is no longer just writing a test that passes, but **finding the right test, understanding what the test protects, updating tests when contracts change, and avoiding breaking other tests**.

For example, an ordering workflow includes:

~~~mermaid
flowchart LR
    A[HTTP POST /orders] --> B[Order application service]
    B --> C[(PostgreSQL: orders)]
    B --> D[(PostgreSQL: outbox)]
    D --> E[Outbox publisher]
    E --> F[(Kafka)]
    F --> G[Payment consumer]
    G --> C
    B --> H[Shipping HTTP client]
    H --> I[Shipping provider]
~~~

If all tests are placed inside `ApplicationIntegrationTest` with dozens of methods sharing a single configuration that boots Kafka, PostgreSQL, and mocks for every service, several issues emerge:

- A developer modifies the order creation transaction and does not know which test protects atomicity between the `orders` and `outbox` tables.
- A change in an HTTP provider forces many unrelated tests to reinitialize the context.
- Fixtures are shared and mutated across tests, making results depend on execution order.
- A test asserts a mock invocation while its name claims “published event to Kafka”.
- When CI fails, engineers must read lengthy setup code just to find out what part of the system is actually being tested.

This lesson belongs to the **Test Code Architecture** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module. The focus is on **organizing integration test code by integration boundaries and business capabilities to protect**, applied with JUnit, Spring TestContext, Testcontainers, fixtures, transactions, data isolation, and stable execution in CI.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish between a **business capability** and an **integration boundary**.
2. Name, structure directories, configure, and group tests so that each test has a clear purpose.
3. Design support classes consisting of **fixture**, **driver/client**, **probe/observer**, and **infrastructure config** with independent responsibilities.
4. Choose the right trigger point, real components to run, substituted dependencies, and observable outcomes.
5. Create a Spring Boot + PostgreSQL Testcontainers test example that is readable, maintainable, and extensible.
6. Avoid common pitfalls regarding shared state, transactions, Spring context caching, and asynchronous processing.

## 2. Two Axes of Organization: Capability and Boundary

### 2.1. What Is a Capability to Protect?

A **capability** is behavior that is meaningful to users or other systems, with rules and verifiable outcomes.

Examples in an ordering system:

- **Place order**: a valid request creates exactly one order.
- **Preserve order and outbox atomicity**: either both are written, or neither is written.
- **Record payment**: a valid event transitions an order to `PAID` once.
- **Create shipment**: the proper request is sent to the provider and the tracking code is persisted.
- **Prevent duplicate orders**: the same idempotency key does not create an additional order contrary to the contract.

A capability is described by the question **“What guarantee is provided to users or dependent systems?”** Test names should express this so maintainers do not need prior knowledge of the internal design.

### 2.2. What Is an Integration Boundary?

A **boundary** is where two components communicate across a specific contract: HTTP request/response, repository–database, transaction, broker message, cache, or external API.

| Boundary | Participating Components | Potential Failures | Appropriate Observation Point |
| --- | --- | --- | --- |
| HTTP → Spring MVC | JSON, filter, controller, validation | Wrong URL, deserialization, security, status | HTTP status/body/header |
| Service → PostgreSQL | Service, transaction manager, JDBC/JPA, schema | Wrong SQL, constraint, transaction | Committed data, constraint error |
| Service → Outbox | Transaction and two related tables | Partial write, missing outbox | State of both order and outbox |
| Publisher → Kafka | Serializer, topic, producer, broker | Wrong topic/key/payload, configuration | Record read from broker |
| Kafka → Consumer → DB | Deserializer, listener, retry, repository | Consumer not running, duplicate processing | Business state after consumer processing |
| HTTP client → Provider | Request mapping, URL, auth, error handling | Wrong header/path/body, wrong fallback | Captured request on stub and resulting state |
| Service → Redis | Cache key, serialization, TTL | Wrong caching, stale data | Key/value/TTL and behavior after invalidation |

Capability answers **what is being protected**, whereas boundary answers **what path must be traversed to catch defects**. A single capability may require multiple tests at different boundaries; a single boundary may serve multiple capabilities.

### 2.3. Combining Both Axes into Purpose-Specific Tests

Example for the order placement capability:

| Suggested Test Case Name | Capability | Primary Boundary | What Is Proven |
| --- | --- | --- | --- |
| `rejectsOrderWithoutSku` | Place valid order | HTTP → MVC | Invalid request returns `400` |
| `createsOrderWithOutboxEvent` | Create order and emit event | API → service → PostgreSQL | Order and outbox record are both persisted |
| `rollsBackOrderWhenOutboxInsertFails` | Atomicity | Service transaction → PostgreSQL | No partial commit |
| `publishesOrderCreatedWithCorrectKey` | Event publishing | Outbox publisher → Kafka | Broker receives the right event/key |
| `doesNotCreateDuplicateOrderForSameKey` | Idempotency | API → DB uniqueness | No duplicate order |

There is no need to bundle everything into one massive test. Each test has **one primary commitment**, and additional assertions should only clarify that commitment.

## 3. Principles of Test Architecture Design

### 3.1. Moving from Behavior to Entry Point and Observation Point

Before writing code, complete this statement:

> When **[actor/input]** enters **[boundary under test]**, the system must produce **[observable outcome]** under **[fixtures and dependencies]**.

For example: “When a client sends a valid `POST /api/orders`, the system returns `201`, stores an order with status `CREATED`, and writes a corresponding outbox event in PostgreSQL.”

From this, determine:

1. **Entry point:** calling an API, calling an application service, publishing a message, or running a job.
2. **Real components to traverse:** MVC, service, transaction, database, broker, HTTP client.
3. **Substitutable dependencies:** use a stub for an external provider if the goal is solely the outbound client.
4. **Observation point:** HTTP response, database commit, broker record, outbound request, or final business state.
5. **Test identifiers:** order ID, event ID, correlation ID, or dedicated namespace.
6. **What is out of scope:** for instance, outbox existence does not prove Kafka has received the message.

### 3.2. A Test Should Fail for One Related Group of Reasons

If a test for “place order, pay, send email, create shipment” fails, the cause could lie across many seams. For complex integrations, some broad flow tests are still needed; however, core risks should have narrower tests whose failures are diagnosable.

Prefer tests with clear verification points:

- Order API + DB: catches validation, transaction, and persistence bugs.
- Outbox publisher + Kafka: catches producer config, topic, and serializer bugs.
- Kafka consumer + DB: catches deserializer, duplicate handling, and commit bugs.
- Shipping client + HTTP stub: catches request/response mapping and retry/fallback bugs.

### 3.3. Share Mechanisms, Keep Scenarios Close to the Test

What **can be reused** includes container configs, stable fixture factories, test HTTP clients, and state-reading probes. What **belongs directly in the test** includes key input data, expected behavior, rationale behind assertions, and business branches.

A helper named `assertEverythingIsCorrect()` does not tell readers what the test protects. A helper named `countOrderCreatedEvents(clientOrderId)` is more useful because its name expresses a concrete observation.

## 4. Organizing Directories by Capability and Boundary

A reference structure for a Java/Spring application:

~~~text
src/
└── test/
    ├── java/com/example/shop/
    │   ├── ordering/
    │   │   ├── placement/
    │   │   │   ├── PlaceOrderApiIntegrationTest.java
    │   │   │   ├── OrderOutboxAtomicityIntegrationTest.java
    │   │   │   └── PlaceOrderValidationMvcTest.java
    │   │   └── idempotency/
    │   │       └── DuplicateOrderIntegrationTest.java
    │   ├── payment/
    │   │   ├── CapturePaymentConsumerIntegrationTest.java
    │   │   └── DuplicatePaymentEventIntegrationTest.java
    │   ├── shipping/
    │   │   └── ShippingProviderHttpIntegrationTest.java
    │   └── support/
    │       ├── infrastructure/
    │       │   ├── PostgresIntegrationConfig.java
    │       │   └── KafkaPostgresIntegrationConfig.java
    │       ├── fixture/
    │       │   ├── OrderFixture.java
    │       │   └── PaymentEventFixture.java
    │       ├── driver/
    │       │   └── OrdersApiDriver.java
    │       └── probe/
    │           ├── OrderDbProbe.java
    │           └── OutboxDbProbe.java
    └── resources/
        ├── application-test.yml
        └── contracts/
            └── payment-captured-v1.json
~~~

This is a suggested model, not a mandatory structure. You can replace `ordering` with the actual bounded context/module name, or move test code to an `integrationTest` source set as the project grows. The intent of this structure is:

- **`ordering/placement`:** someone modifying order placement finds the tests protecting it right there.
- **`payment`:** consumer and idempotency tests sit next to the payment processing capability.
- **`shipping`:** the provider boundary sits next to the shipment creation capability.
- **`support/infrastructure`:** manages how test dependencies are initialized.
- **`support/fixture`:** builds precondition data.
- **`support/driver`:** triggers behavior through public interfaces.
- **`support/probe`:** reads evidence from the target component.

Test directories do not need to mechanically mirror `controller/service/repository` in production. A purely layered structure easily scatters tests for the “place order” capability across three directories, making it hard for reviewers to determine whether the contract is adequately protected.

### 4.1. When to Add Subdirectories by Boundary?

A capability with too many boundaries or test types can be split further:

~~~text
ordering/placement/
├── api/
│   └── PlaceOrderApiIntegrationTest.java
├── persistence/
│   └── OrderOutboxAtomicityIntegrationTest.java
└── messaging/
    └── OrderCreatedPublisherIntegrationTest.java
~~~

Only add another directory level when it solves test discovery and ownership issues. With three files, a flat directory is usually easier to read. Avoid creating dozens of single-file directories just to satisfy an abstract architectural pattern.

### 4.2. Class and Method Naming Conventions

Class names should include **capability + boundary/behavior type**; method names should express the **outcome**:

~~~java
class OrderOutboxAtomicityIntegrationTest {

    @Test
    void savesOrderAndOutboxEventInTheSameTransaction() { /* ... */ }

    @Test
    void rollsBackOrderWhenOutboxWriteFails() { /* ... */ }
}
~~~

Compare with hard-to-maintain names:

~~~java
class IntegrationTest2 {
    @Test
    void testService1() { /* ... */ }
}
~~~

For test groups executed by Gradle/JUnit Platform, use clear suffix conventions such as `*IntegrationTest` or `*MvcTest`; combine with JUnit 5 `@Tag` if CI groups suites by infrastructure.

## 5. Four Types of Support Code: Infrastructure, Fixture, Driver, Probe

These four responsibilities should be separated because they change for different reasons.

~~~mermaid
flowchart TB
    T[Integration test: Given When Then] --> F[Fixture: create prior state]
    T --> D[Driver: trigger behavior]
    T --> P[Probe: observe outcome]
    F --> I[Infrastructure: DB broker HTTP stub]
    D --> S[System under test]
    S --> I
    P --> I
~~~

| Component | Responsibility | Good Example | Should Not Do |
| --- | --- | --- | --- |
| Infrastructure config | Spin up DB/broker, provide connection properties, manage lifecycle | `PostgresIntegrationConfig` | Create order fixtures and assert business rules |
| Fixture/factory | Create inputs and known initial state for a scenario | `OrderFixture.pendingOrder(id)` | Start containers, store global state |
| Driver/client | Trigger public interfaces following the proper protocol | `OrdersApiDriver.placeOrder(input)` | Directly edit tables to simulate API success |
| Probe/observer | Read state or evidence from the system under test | `OrderDbProbe.findStatus(id)` | Mutate state itself, force retries, or make tests pass |
| Test scenario | Clearly state Given/When/Then and main commitment | `rejectsDuplicateEventId` | Hide all expectations inside a custom framework |

### 5.1. Infrastructure Config: Declare Only Required Dependencies

For tests with real PostgreSQL, you can use Testcontainers and Spring Boot test support. Example for **Spring Boot 3.1+** with the `spring-boot-testcontainers` dependency and PostgreSQL Testcontainers:

~~~java
package com.example.shop.support.infrastructure;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
public class PostgresIntegrationConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgresContainer() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
~~~

`@ServiceConnection` lets Spring Boot supply connection details from the container to supported auto-configurations. For applications using other frameworks or without this utility, configure via `@DynamicPropertySource` and manage the container explicitly.

Create a separate infrastructure configuration when tests actually require Kafka as well:

~~~text
support/infrastructure/
├── PostgresIntegrationConfig.java
├── KafkaIntegrationConfig.java
└── KafkaPostgresIntegrationConfig.java
~~~

Do not force `PlaceOrderApiIntegrationTest` to boot Kafka just because a consumer test needs Kafka. Likewise, do not create multiple configuration classes for the exact same dependency set unless they carry distinct semantics.

### 5.2. Fixture: Minimal, Meaningful Data

Fixtures should make preconditions easy to see:

~~~java
package com.example.shop.support.fixture;

import java.util.UUID;

public final class OrderFixture {
    private OrderFixture() {}

    public static NewOrderRequest validOrder() {
        return new NewOrderRequest(
                UUID.randomUUID().toString(),
                "BOOK-001",
                2);
    }

    public record NewOrderRequest(
            String clientOrderId,
            String sku,
            int quantity) {}
}
~~~

**Distinguish two operations:**

- `OrderFixture.validOrder()` **creates input data** without affecting the system yet.
- `OrderStateSetup.persistPendingOrder(...)` **sets up database state**; use it only for scenarios where creating an order via the API is not part of the test goal, such as preparing initial state for a Kafka consumer.

Fixtures should surface the values that govern behavior in the test. When testing duplicate keys, clearly keep the same key across two requests. When testing invalid quantity, put `quantity = 0` directly in the test or in a factory named `orderWithInvalidQuantity()`, avoiding a hidden setter inside a helper.

### 5.3. Driver: Speak the Language of the Public Interface

The driver handles creating HTTP requests, publishing messages, or triggering jobs:

~~~java
public final class OrdersApiDriver {
    private final MockMvc mvc;
    private final ObjectMapper json;

    public OrdersApiDriver(MockMvc mvc, ObjectMapper json) {
        this.mvc = mvc;
        this.json = json;
    }

    public ResultActions placeOrder(Object input) throws Exception {
        return mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(json.writeValueAsString(input)));
    }
}
~~~

In this example, `post` comes from `MockMvcRequestBuilders.post`, `ResultActions` from Spring Test, and `ObjectMapper` from Jackson. The driver **should not decide which requests must be accepted**; the test calls `andExpect(status().isCreated())` or `andExpect(status().isBadRequest())` depending on the scenario. Keeping assertions in the test lets readers see the contract being protected.

Do not create a driver if there is only one test with a very short request. Support code is only worthwhile when it removes real duplication or encapsulates complex protocol mechanics.

### 5.4. Probe: Observe Evidence Independently of the Trigger Path

A probe can use JDBC, read repositories, HTTP GET, a test consumer, or a WireMock request journal to verify effects after the system finishes processing.

~~~java
package com.example.shop.support.probe;

import org.springframework.jdbc.core.JdbcTemplate;

public final class OrderDbProbe {
    private final JdbcTemplate jdbc;

    public OrderDbProbe(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public int countOrders(String clientOrderId) {
        Integer count = jdbc.queryForObject(
                """
                SELECT COUNT(*)
                FROM orders
                WHERE client_order_id = ?
                """,
                Integer.class, clientOrderId);
        return count;
    }

    public int countOutboxEvents(String clientOrderId) {
        Integer count = jdbc.queryForObject(
                """
                SELECT COUNT(*)
                FROM outbox_events
                WHERE aggregate_key = ? AND event_type = 'OrderCreated'
                """,
                Integer.class, clientOrderId);
        return count;
    }
}
~~~

The probe returns data. The test is where “must equal one”, “must be empty”, or “must transition to PAID” is decided. That avoids mixing querying, verification logic, and cleanup together.

If the goal is testing an API-only contract, the probe can simply be the HTTP response; a database probe is not always required. Conversely, if the goal is DB persistence, checking a mocked repository alone is insufficient.

## 6. Complete Example: Protecting Order Creation and Outbox

### 6.1. Assumed Contract

The application exposes `POST /api/orders` accepting `clientOrderId`, `sku`, and `quantity`, returning `201 Created` and JSON containing `clientOrderId` and `status`. The service must write both the order and the outbox record in the same PostgreSQL transaction.

Test scope:

- **When:** send a request through Spring MVC.
- **Real components:** controller, service, transaction manager, persistence, and PostgreSQL.
- **Then:** HTTP returns `201`, the database has exactly one order in status `CREATED`, and exactly one `OrderCreated` outbox record tied to the submitted ID.
- **Not concluded:** that Kafka received the event or that real HTTP sockets/TLS work. `MockMvc` runs through Spring MVC test infrastructure.

### 6.2. Test Using Fixture and Probe

~~~java
package com.example.shop.ordering.placement;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.example.shop.support.fixture.OrderFixture;
import com.example.shop.support.infrastructure.PostgresIntegrationConfig;
import com.example.shop.support.probe.OrderDbProbe;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.http.MediaType;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

@Tag("infra")
@SpringBootTest
@AutoConfigureMockMvc
@Import(PostgresIntegrationConfig.class)
class PlaceOrderApiIntegrationTest {

    @Autowired MockMvc mvc;
    @Autowired ObjectMapper json;
    @Autowired JdbcTemplate jdbc;

    @Test
    void createsOrderAndCorrespondingOutboxEvent() throws Exception {
        // Given: scenario-specific data, independent of other tests.
        var input = OrderFixture.validOrder();
        var db = new OrderDbProbe(jdbc);

        // When: actually go through Spring MVC and service.
        ResultActions result = mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(json.writeValueAsString(input)));

        // Then: verify HTTP contract.
        result.andExpect(status().isCreated())
                .andExpect(jsonPath("$.clientOrderId")
                        .value(input.clientOrderId()))
                .andExpect(jsonPath("$.status").value("CREATED"));

        // Then: verify persistence and outbox on real PostgreSQL.
        assertThat(db.countOrders(input.clientOrderId()))
                .isEqualTo(1);
        assertThat(db.countOutboxEvents(input.clientOrderId()))
                .isEqualTo(1);
    }
}
~~~

The example assumes the controller name, schema, migrations, and contract exist as described. It requires test dependencies corresponding to JUnit 5, Spring Boot Test, Spring JDBC, AssertJ, Jackson, Testcontainers, and PostgreSQL. If the application uses Spring Security, authentication/CSRF test setup must be added for the endpoint according to the real configuration.

**Why is this structure maintainable?**

- The test lives in `ordering/placement`, and its name states the protected capability.
- The fixture creates data close to the initial state the test needs.
- The trigger point is the public API interface.
- The probe only encapsulates SQL used for observation; business assertions remain visible in the test.
- PostgreSQL configuration sits in a single infrastructure responsibility.
- Kafka is not needed because the test only protects the existence of the outbox record.

**Important limitation:** the happy-path test above does not fully prove the requirement “both tables roll back together on failure.” You must add a failure test that causes outbox insertion to fail in a controlled way, then verify neither table contains a record after the transaction finishes. Place that test alongside the success test in `OrderOutboxAtomicityIntegrationTest`.

### 6.3. Rollback Case Belonging to the Same Capability as a Separate Scenario

~~~text
Given:
  Order creation input with clientOrderId = X
  System has a controlled fault condition when writing outbox
When:
  Send order creation request via API or invoke application service
Then:
  Receive error per system contract
  No order X is committed
  No OrderCreated outbox record for X
~~~

If using *failure injection*, ensure the real transaction/persistence is actually under test. Mocking the entire repository may only test exception handling in the service without proving PostgreSQL rollback.

## 7. Organizing Messaging Tests by Consumer and Producer Capabilities

Messaging requires distinguishing boundaries by direction:

~~~mermaid
flowchart LR
    O[(Outbox DB)] --> P[Publisher]
    P --> K[(Kafka)]
    K --> C[Payment listener]
    C --> D[(Orders DB)]
    T1[Producer test] -. observe record .-> K
    T2[Consumer test] -. observe state .-> D
~~~

### 7.1. Producer Test

- **Capability:** publish `OrderCreated`.
- **Entry point:** trigger the publisher to process outbox fixtures.
- **Real dependencies:** publisher/serializer and Kafka; PostgreSQL is also needed if the publisher reads from outbox.
- **Observation point:** a test consumer reads the expected topic, key, version, and payload from Kafka.
- **Not concluded:** that downstream consumers processed it successfully.

### 7.2. Consumer Test

- **Capability:** record payment upon receiving `PaymentCaptured`.
- **Entry point:** publish a message to the test broker.
- **Real dependencies:** Kafka, listener/deserializer, service, and DB.
- **Observation point:** the order transitions `PENDING → PAID` and binds the right payment ID.
- **Not concluded:** that the production producer generated the message properly, if the producer is not part of the test.

A scenario snippet for a consumer with JUnit/Awaitility (assuming helpers already configure Kafka + DB and the fixture is committed):

~~~java
@Test
void capturedPaymentMovesOrderToPaid() throws Exception {
    String orderId = orderStateSetup.persistPendingOrder();
    String eventId = UUID.randomUUID().toString();

    kafkaTemplate.send(
            "payments.captured",
            orderId,
            new PaymentCaptured(eventId, orderId))
        .get(5, TimeUnit.SECONDS);

    await()
        .atMost(Duration.ofSeconds(15))
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() ->
            assertThat(orderDbProbe.statusOf(orderId)).isEqualTo("PAID"));
}
~~~

This is a **scenario pattern**, not a standalone Java class: `orderStateSetup`, `kafkaTemplate`, `PaymentCaptured`, and `orderDbProbe` must be implemented to fit the project. An ack from `send().get(...)` only proves the producer finished per configuration, not that the consumer has processed it. The wait condition must be the final business state, not a fixed `Thread.sleep(...)`.

### 7.3. Avoiding Hidden Shared State in Messaging Tests

If multiple tests share a topic, define how `eventId`, message key, consumer group, and offsets are separated. Do not let test A read test B's messages. Common strategies include dedicated test topics or consumer groups, unique correlation keys, controlled offset resets, and limiting parallelism for tests that cannot be isolated.

Only share containers and fixtures if lifecycles are clear; business state must remain independent across scenarios.

## 8. Organizing Tests with External HTTP Dependencies

Another capability is creating a shipment via an HTTP client. Suppose an application service sends a request to a shipping provider and then persists the tracking code. In internal integration tests, you can keep the **real HTTP client** and replace the provider with an **HTTP stub such as WireMock**.

~~~mermaid
flowchart LR
    T[Test: create shipment] --> S[Shipping service]
    S --> C[Real HTTP client]
    C --> W[WireMock: controlled response]
    S --> D[(Shipment DB)]
    T -. verify request .-> W
    T -. verify tracking .-> D
~~~

Organization layout:

~~~text
shipping/
├── ShippingProviderHttpIntegrationTest.java
└── fixtures/
    ├── provider-success.json
    └── provider-rate-limit.json
~~~

A typical test:

1. **Given:** the stub returns `201` and tracking code `TRK-123` upon receiving the expected request.
2. **When:** trigger the shipment creation service/API, keeping the real HTTP client.
3. **Then:** WireMock receives the right path, method, headers, and JSON; the shipment in the DB stores tracking code `TRK-123`.
4. **Negative path:** the stub returns `429` or times out; the test verifies retry/fallback and resulting state per contract.

Probes here include the **stub's request journal** and **database readback**. They show that the request constructed by the client crossed the HTTP protocol and how the service handled the response. They **do not prove** that the real shipping provider outside the test environment responds accurately; that requires contract verification or dedicated provider checks.

Do not place WireMock configuration into a `BaseIntegrationTest` applied to all other features, because order placement tests that do not call the provider would needlessly drag along the stub and its properties.

## 9. How Much Test Kit Should Be Shared?

Some projects prematurely build a “test framework” filled with builders, base classes, custom annotations, and DSLs. Premature abstraction forces readers to jump across many files just to tell what a test is doing.

### 9.1. Extract Only Once Repeating Mechanisms Stabilize

**Should extract**:

- Testcontainer configurations for repeatedly used dependency sets.
- Helpers issuing unique IDs/correlation IDs.
- Fixture factories creating standard initial state used across many tests.
- Probes reading orders or outbox records by identifier.
- Clients/drivers for complex API, Kafka, or HTTP protocols.

**Keep in the scenario**:

- Specific data triggering the behavior.
- Success and failure conditions.
- Business-meaningful ordering of actions.
- Assertions on status, event type, quantity, and committed state.
- Boundaries of what the test can conclude.

### 9.2. Prefer Composition over Inheritance

It is easy to end up with a parent class like:

~~~java
abstract class BaseIntegrationTest {
    // PostgreSQL + Kafka + Redis + WireMock + authentication
    // Global fixtures and @BeforeEach clearing all tables
}
~~~

This design creates hidden coupling: every test starts multiple services, subclasses struggle to swap infrastructure, and cleanup causes unintended side effects.

It is better to select dependencies per class as needed:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
@Import(PostgresIntegrationConfig.class)
class PlaceOrderApiIntegrationTest {
    // Only needs PostgreSQL.
}
~~~

For messaging tests needing Kafka + PostgreSQL, use `@Import(KafkaPostgresIntegrationConfig.class)` or a composed annotation with a clear responsibility. Do not create numerous custom annotations just to hide three standard annotations.

### 9.3. Every Abstraction Has a “Usage Cost”

Before adding a helper, ask:

- Can a test author still clearly see Given/When/Then?
- Does the helper name describe an operation or obscure assertions?
- Does the helper introduce shared mutable state?
- Does the helper depend on private production implementations?
- If the API contract changes, will test code need updates in reasonable places?

For example, `ordersApi.placeOrder(request)` is a stable driver if many tests use the HTTP endpoint. However, `testEverythingForOrder(request)`—which sends HTTP, reads DB, asserts events, and cleans up—bundles too many responsibilities.

## 10. Transactions and Data Isolation Are Part of Architecture

### 10.1. Do Not Use Rollback to Mask Real State

In Spring TestContext, placing `@Transactional` on a test can open a test transaction and roll it back. This is useful for some repository tests, but easily leads to false conclusions when the goal is verifying commits:

- With `MockMvc` running on the same thread, the handler can join the test transaction, allowing the test to read uncommitted data.
- With an HTTP server or consumer on another thread, the test transaction does not automatically wrap server-side transactions.
- A test proving atomic rollback must observe state **after the transaction ends**, not merely assert that `save` was called.

Therefore, for API/service integration tests verifying commits, do not add `@Transactional` out of habit. Explicit cleanup or an isolated schema is cleaner.

### 10.2. Each Test Owns Its Data

Use unique keys for generated data:

~~~java
String clientOrderId = UUID.randomUUID().toString();
String eventId = UUID.randomUUID().toString();
~~~

Queries must bind to the scenario's key:

~~~sql
SELECT status
FROM orders
WHERE client_order_id = ?;
~~~

Avoid asserting “the `orders` table has data” via `COUNT(*) > 0`; that result could be leftovers from another test.

### 10.3. Cleanup Strategies

| Situation | Suitable Approach | Risk to Control |
| --- | --- | --- |
| Repository test with valid transaction rollback | Use test-managed rollback | Do not use to verify real commits |
| Real API/server and DB | Delete records by ID, separate schema, or separate container | Do not delete another test's records |
| Kafka → DB consumer | Commit fixture before publishing, clean up after consumer finishes | Race while consumer is still running |
| Tests using Redis | Dedicated key prefix, clean up by prefix | `FLUSHALL` affects parallel tests |
| Tests sharing a Kafka topic | Dedicated key/eventId, appropriate consumer group | Offsets or messages read by another test |
| Shared HTTP stub | Reset mappings/request journal at proper lifecycle points | Test A captures Test B's requests |

If tests run in parallel, do not run `TRUNCATE orders` while other tests share the schema. Consider isolation via separate containers/schemas, keys/namespaces, or reducing parallelism for groups that cannot be isolated.

### 10.4. Fixture via API or Directly into the Database?

The answer depends on the boundary being protected:

- When testing the **order creation API**, send requests through the API to create orders; do not merely insert directly and conclude the API works.
- When testing the **payment processing consumer**, you can create a `PENDING` order using a repository/JDBC setup if the target is listener + DB and the order creation API already has its own tests.
- When testing **JPA mapping/schema**, you can use a repository or JDBC to set up data, provided assertions protect the real interaction under test.

Setting up fixtures via the shortest valid path generally makes tests faster and more focused. However, if raw SQL is used to construct a state impossible in production, document the reason clearly.

## 11. Spring TestContext and Container Lifecycle

### 11.1. Avoid Creating Unnecessary Contexts per Test Class

Spring TestContext caches application contexts across classes with compatible configurations. Factors that alter the cache key include context configuration, active profiles, properties, test overrides, and customizers. If every `@SpringBootTest` class defines arbitrary properties or mocks, the application may restart multiple times.

Prefer to:

- Keep configurations compatible when tests truly share the same dependency set.
- Use `@DirtiesContext` when a test genuinely dirties the Spring context, not as a default data cleanup mechanism.
- Avoid arbitrarily mutating Spring beans across tests via global mutable state.
- Split database test contexts and messaging test contexts when they have distinct dependency sets.

### 11.2. Synchronize Container Lifecycle with Context

Two common styles exist:

1. **Spring-managed container** via `@Bean` + `@ServiceConnection` when using supported Spring Boot versions. Its lifecycle aligns with the context.
2. **JUnit/Testcontainers-managed container** via `@Testcontainers`, `@Container`, and dynamic properties.

Both can work properly. Understand the risk when a static container is tied to **one test class** lifecycle while the Spring context holding the URL/port is cached and reused by another class after the old container stops. Subsequent tests may use connection settings pointing to a stopped container.

Do not fix this by putting mutable static containers in ad-hoc helpers. Choose a consistent lifecycle model; if reusing contexts, ensure containers stay alive long enough and cleanup remains independent.

### 11.3. Do Not Treat “Start Everything” as a Quality Metric

A `@WebMvcTest` can protect JSON validation better than a verbose `@SpringBootTest` that only asserts HTTP `200`. A service + PostgreSQL test catches real constraints that mocked repositories miss. Good design means **enough real components to test the critical boundary**, not maximizing container count.

## 12. Designing Assertions to Protect Contracts Without Locking Implementation

A resilient test proves **observable outputs**:

~~~text
Given: order X is PENDING
When: PaymentCaptured(eventId=E, orderId=X) is received
Then: order X transitions to PAID with the right paymentId attached
And: redelivering E does not increment payment recordings
~~~

By contrast, assertions like:

~~~java
verify(orderRepository, times(1)).save(any());
verify(eventHandler).handle(any());
~~~

only prove mock interactions if those components are mocked. They have value in unit/component tests, but do not substitute for real database or broker evidence in integration tests.

### 12.1. When Should Internal Details Be Checked?

Internal details can be asserted when they themselves are **integration contracts**: Kafka topic, event schema version, idempotency key, unique constraint, HTTP authentication header, or outbox atomicity. Avoid asserting which private methods are called or call orders that do not affect behavior.

### 12.2. Avoid Verifying Through the Same Path That Could Be Broken

If both producer and test use the same buggy serializer to create and read an event, the test may self-validate broken data. For message/contract compatibility, use independent sample payloads or consumers decoding against confirmed schema contracts. For databases, consider observing via independent JDBC/SQL when verifying persistence mapping, rather than verifying solely through the same repository method under test.

### 12.3. Observe Asynchronous Events via Final Conditions

For consumers, jobs, or outbox publishers, do not assert immediately after sending:

~~~java
kafkaTemplate.send(topic, key, event).get(5, TimeUnit.SECONDS);
// Only proves the broker responded per producer settings.
~~~

Use Awaitility or bounded polling to wait for business state:

~~~java
await()
    .atMost(Duration.ofSeconds(15))
    .untilAsserted(() -> assertThat(orderProbe.statusOf(orderId))
            .isEqualTo("PAID"));
~~~

Do not attach overly long timeouts that mask bugs. Appropriate timeouts should be measured and tuned for CI.

## 13. Traceability from Requirements to Tests

Organizing by capability enables direct linkage between requirements and tests:

| Capability | Condition / Contract | Protecting Test | Required Infrastructure |
| --- | --- | --- | --- |
| Place order | Request missing `sku` is rejected | `PlaceOrderValidationMvcTest` | Spring MVC slice |
| Place order | Order + outbox both exist | `PlaceOrderApiIntegrationTest` | PostgreSQL |
| Atomicity | Outbox write failure rolls back order | `OrderOutboxAtomicityIntegrationTest` | PostgreSQL |
| Event publishing | `OrderCreated` has right key/payload | `OrderCreatedPublisherIntegrationTest` | Kafka, optionally DB |
| Record payment | Event transitions order to `PAID` | `CapturePaymentConsumerIntegrationTest` | Kafka + PostgreSQL |
| Idempotency | Duplicate event causes no duplicate effect | `DuplicatePaymentEventIntegrationTest` | Kafka + PostgreSQL |
| Shipping | Provider request matches contract | `ShippingProviderHttpIntegrationTest` | HTTP stub, DB if result persisted |

The table above is a behavior-level **test coverage map**, helpful when reviewing changes. It does not replace line-level coverage and does not claim that a single test proves the entire system.

### 13.1. Add Tags Without Letting Tags Dictate Directory Architecture

JUnit 5 provides `@Tag`:

~~~java
@Tag("infra")
@SpringBootTest
class PlaceOrderApiIntegrationTest { /* ... */ }

@Tag("fast")
@WebMvcTest(OrderController.class)
class PlaceOrderValidationMvcTest { /* ... */ }
~~~

Directory/package structure shows **which capability is protected**. Tags indicate **execution policy** (fast, requires infra, risk group). These are two separate concerns that work together.

If CI uses Gradle, you can create a test task filtering `includeTags("infra")` and another excluding it. However, verify tests are actually discovered and run; do not infer tests ran just because the build succeeded. A test should never accidentally drop out of every lane due to missing tags.

### 13.2. When to Split into a Separate Module/Source Set?

Starting with `src/test/java` suffices for many projects. As the suite grows, consider `src/integrationTest/java` or a separate test module when:

- Test dependencies diverge significantly (Testcontainers, Kafka, WireMock).
- CI execution policies differ and require separate infrastructure.
- Many test kits are shared across modules.
- You want to restrict API tests from depending on another module's internal implementation.

If splitting source sets, configure Gradle/Maven test discovery, classpaths, reports, and fixtures accordingly. Do not split just because of the name “integration test”; weigh build maintenance costs against finding code by capability.

## 14. Common Architectural Anti-Patterns

| Anti-Pattern | Why It Is Problematic | Fix |
| --- | --- | --- |
| One `AllIntegrationTests` holding every scenario | No clear ownership, hard to diagnose | Split classes by capability and seam |
| Test packages solely mirroring `controller/service/repository` | Business behavior is scattered | Group tests by bounded context/capability, split by seam as needed |
| Base class starting DB + Kafka + Redis for all tests | Wastes infrastructure and introduces hidden coupling | Minimal infrastructure config per group |
| `runScenarioAndAssertAll` helper | Hides preconditions and critical outcomes | Separate fixture, driver, probe; keep Then in test |
| Shared mutable static fixtures | Order-dependent tests and parallel failures | Create fresh fixtures per test with unique IDs |
| Only `verify(mock).save(...)` for persistence tests | Does not verify SQL/transactions | Use real PostgreSQL and DB probe |
| Calling listener directly to claim Kafka integration | Does not test broker, routing, deserialization | Publish message to test broker and wait on state |
| Using `@Transactional` on every API test | Easily validates uncommitted data | Design explicit commit boundaries and cleanup |
| Using `Thread.sleep` to wait for consumers | Slow and flaky | Poll final state with deadline |
| Stubbing all dependencies, including the seam under test | Tests miss real misconfigurations | Keep critical components real |
| Asserting entire records or unnecessary internal calls | Tests break on harmless refactors | Assert contracts and business state |
| Full-table cleanup during parallel runs | Tests wipe each other's state | Isolate schema/IDs/containers or tune parallelism |

## 15. Workflow for Adding an Integration Test to a Project

When a new requirement arrives, follow this sequence:

1. **Name the capability:** e.g., “Record payment once”.
2. **Write the commitment:** receiving two copies of `PaymentCaptured(E)` still produces only one business effect.
3. **Identify risks:** Kafka listener, duplicate processing, DB uniqueness/transaction.
4. **Choose entry point:** publish a message to test Kafka.
5. **Choose observation point:** payment ledger or order state after consumer completion.
6. **Choose infrastructure:** real Kafka + PostgreSQL; out-of-scope services can be stubbed if needed.
7. **Place test file:** `payment/DuplicatePaymentEventIntegrationTest.java`.
8. **Create fixture:** committed `PENDING` order, unique `eventId` for the scenario.
9. **Write clear Given/When/Then:** send the same ID twice; await final state; verify no duplicate effect.
10. **Extract necessary support:** ID-based state setup and probe; do not extract business assertions.
11. **Ensure isolation:** message key/group, cleanup, and timeouts suitable for parallel CI.
12. **Assign to the right execution group:** JUnit tag and CI job; verify the test actually executes.

A good review should be able to tell what capability is protected just from the class name and Given/When/Then, then read drivers/probes when inspecting technical boundaries.

## 16. Practice Exercises

### Exercise 1 — Reorganize Test Structure

A project currently has:

~~~text
src/test/java/com/example/shop/
├── ControllerTest.java
├── ServiceIntegrationTest.java
├── DatabaseIT.java
└── CommonBaseIntegrationTest.java
~~~

`ControllerTest` checks order placement validation and shipment creation; `ServiceIntegrationTest` checks duplicate payments and outbox; `DatabaseIT` checks unique constraints. Propose new class/directory names by capability and boundary, keeping infrastructure config in `support/infrastructure`.

**Suggested answer:** group under `ordering/placement` (validation and outbox), `ordering/idempotency` (anti-duplicate order constraint if required), `payment` (duplicate events), and `shipping` (shipment creation). Only extract support for genuinely shared helpers; do not force every test onto a shared base class.

### Exercise 2 — Spot an Out-of-Scope Assertion

A test named `publishesOrderCreatedToKafka` only calls `orderService.createOrder(...)` and checks `outboxRepository.save(...)` using a mock. Identify what remains unproven.

**Suggested answer:** there is no broker, serializer, producer/topic, or real record; the test only sees a mock invocation. To protect Kafka publishing, trigger the publisher via an appropriate interface and read records from real Kafka using a test consumer. If the goal is solely outbox persistence, rename it and use real PostgreSQL.

### Exercise 3 — Organize Fixture and Probe

A consumer test runs `SELECT COUNT(*) FROM payments` and asserts greater than 0 after publishing an event. CI occasionally passes even when the consumer has stopped running. Fix the setup and assertion.

**Suggested answer:** generate unique order ID and event ID, commit a `PENDING` order fixture, publish the message with those IDs, poll state by order ID/event ID; assert the payment ledger has **exactly one** corresponding effect. Do not rely on total record count across the whole suite.

### Exercise 4 — Optimize Infrastructure While Preserving Boundaries

A base test class boots PostgreSQL, Kafka, and Redis; even HTTP validation tests inherit it. Propose composition configs per capability and explain when a single test needs multiple containers simultaneously.

**Suggested answer:** HTTP validation uses an MVC slice; API + persistence uses PostgreSQL; Kafka consumer + persistence uses Kafka and PostgreSQL; only use Redis when behavior involves caching. Optimize sharing contexts/containers without sharing business state across tests.

## 17. Test Architecture Review Checklist

- [ ] Each test class name states the protected **capability and boundary**.
- [ ] Tests sit next to the capability developers modify when requirements change.
- [ ] The entry point covers the exact interface carrying risk.
- [ ] Real vs. substituted dependencies are chosen explicitly.
- [ ] Main assertions verify contracts or business state, not just mock calls.
- [ ] Fixture, driver, probe, and infrastructure config do not mix responsibilities.
- [ ] Scenarios keep Given/When/Then readable, unhidden by helpers.
- [ ] Fixtures use unique IDs with no unexpected shared mutable state.
- [ ] Committed state can be observed when transactions are the target.
- [ ] Asynchronous messaging/jobs have wait conditions and finite timeouts.
- [ ] Context/container lifecycles align with Spring TestContext reuse.
- [ ] Cleanup and parallelism do not cause tests to delete or misread other data.
- [ ] JUnit/CI discovers and runs the tests per configured tags/source sets.
- [ ] When a test fails, logs/correlation IDs and boundaries help pinpoint the root cause.
- [ ] It is clear what out-of-scope components the test **does not prove**.

## 18. Conclusion

Sustainable integration test organization requires **two consistent axes**:

- **The business capability to protect** determines which group a test belongs to and what commitment the scenario name expresses.
- **The integration boundary** determines which interface the test enters, which real dependencies are needed, and where evidence is observed.

Within each capability, keep support code focused on specific roles: infrastructure for running the environment, fixtures for building data, drivers for triggering behavior, and probes for observing outcomes. Combined with JUnit, Spring TestContext, Testcontainers, transactions, and data isolation mechanisms, this produces a test suite that is readable, trustworthy, and maintainable in CI.
