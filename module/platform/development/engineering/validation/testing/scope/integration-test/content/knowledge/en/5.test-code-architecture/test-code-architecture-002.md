# Separating Test Code, Fixtures, Support Clients, and Environment Configuration

> **Chapter:** Test Code Architecture  
> **Module scope:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — designing integration tests to verify real interactions across APIs, services, databases, messaging, and external dependencies. This lesson illustrates using Java, JUnit Jupiter, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to maintain a stable test suite in CI.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain why an integration test class containing all SQL, JSON, container configuration, and assertions is usually hard to understand, hard to modify, and prone to leaking state across tests.
2. Distinguish the responsibilities of the **test case**, **fixture**, **support client**, **observation/query layer**, and **test environment configuration**.
3. Design test code structure along business boundaries, avoiding building a test framework more complex than the feature under verification.
4. Organize Spring TestContext and Testcontainers so tests using real dependencies have clear lifecycles while keeping HTTP stubs and CI configuration separate from business logic.
5. Write an integration scenario with independent setup, execution through the API, assertions on persisted data, and controlled cleanup.

## 2. The Problem with a Do-Everything Test Class

Suppose an ordering system exposes `POST /orders`: the service checks inventory in PostgreSQL, saves the order, and writes an `OrderCreated` event to the outbox for a publisher to push to the broker. An initial test might put everything inside `OrderCreationIT`:

- Start PostgreSQL Testcontainers and configure connection properties.
- Insert products, customers, and stock via SQL.
- Build JSON requests and send them through `MockMvc`.
- Query order, stock, and outbox rows after the request.
- Clean up data in `finally` or `@AfterEach`.
- Inline WireMock, Kafka consumers, and timeouts as scenarios multiply.

A few small tests can work that way. But as scenarios grow, the following problems typically appear:

| Symptom | Cause | Consequence |
|---|---|---|
| Every test rewrites 20 lines of seed SQL | No reusable fixture | Data errors; schema changes require editing many places |
| Every test hand-assembles JSON and URLs | No support client | Wrong fields/endpoints; noisy responses |
| Setup, API calls, and expected values mixed together | Unclear responsibilities | Readers struggle to see what behavior is guaranteed |
| Containers, ports, and credentials live in every test | Test environment not centralized | Slow startup, inconsistent configuration |
| Truncating whole tables or relying on fixed IDs | Fixtures lack data ownership | Parallel tests cause intermittent failures |
| Assertions hidden inside helper `createValidOrder()` | Helper checks too many unrelated things | PASS/FAIL hard to explain, expectations hard to change |

**Goal of test code architecture:** a test class should let readers quickly see **Given → When → Then**. Repetitive technical plumbing can move into support components, while **business semantics and expectations** must remain clearly visible in the test.

## 3. Five Roles to Separate

| Role | Responsible For | Should Not Be Responsible For |
|---|---|---|
| **Test case** | Stating scenario, key inputs, action, PASS/FAIL assertions; selecting boundaries | Manually starting containers or repeating SQL/HTTP plumbing in every test |
| **Fixture / test data builder** | Setting up Given, supplying unique data, cleaning up data owned by the test | Verifying final outcomes itself or calling business rules to compute expected values |
| **Support client** | Sending requests like a real caller within test boundaries, returning readable results | Hiding all business assertions or silently swallowing HTTP errors by default |
| **Probe / assertion helper** | Reading state for tests to observe rows, messages, transactions, and side effects; supplying meaningful assertions if needed | Creating data that skews results or mutating the system while observing |
| **Environment config** | Providing DB/broker/stub, Spring profile, dynamic ports, migrations, and lifecycle | Mixing scenario-specific conditions into shared configuration |

Sensible dependency diagram:

```mermaid
flowchart TD
    T[Test case: Given / When / Then] --> F[Fixture: set up data]
    T --> C[Client: trigger API/message]
    T --> P[Probe: read real outcomes]
    E[Spring TestContext + test config] --> F
    E --> C
    E --> P
    F --> DB[(Real PostgreSQL)]
    C --> APP[Application under test]
    APP --> DB
    APP --> O[(Outbox / broker)]
    P --> DB
    P --> O
```

**You do not need all five classes for every test.** If there are only two small cases, keep a few private helpers inside the test. Extract into shared classes when behavior repeats, has its own lifecycle, or when sharing clearly improves test readability.

## 4. Suggested Directory Structure

One way to organize by feature and test infrastructure:

```text
src/
└── test/
    ├── java/com/example/orders/
    │   ├── integration/
    │   │   ├── OrderCreationIT.java
    │   │   └── OrderIdempotencyIT.java
    │   └── support/
    │       ├── environment/
    │       │   └── IntegrationEnvironment.java
    │       ├── fixture/
    │       │   └── OrderFixture.java
    │       ├── client/
    │       │   └── OrderApiClient.java
    │       └── probe/
    │           └── OrderStateProbe.java
    └── resources/
        └── application-it.yml
```

This is an **example** layout, not mandatory package names. With multiple bounded contexts, you can place fixture/client/probe under `support/order/` and keep shared infrastructure under `support/environment/`.

Classes under `src/test` serve testing only; production code should not know about `OrderFixture` or Testcontainers configuration. With many Java modules, you can extract a test-fixtures module or use Gradle's `java-test-fixtures`, but only when sharing is genuinely necessary and does not create circular dependencies.

## 5. Running Example and Assumed Contract

To see the layering clearly, this article uses a Spring Boot application with an illustrative contract:

1. `POST /orders` accepts JSON `{ "requestKey": "...", "sku": "...", "quantity": 2 }`.
2. When `sku` has sufficient stock, the API returns HTTP `201` with JSON `{ "orderId": "<UUID>", "status": "PENDING_PAYMENT" }`.
3. `OrderService` decrements inventory, inserts a row into `orders`, and inserts `OrderCreated` into `outbox_events` in **the same transaction**.
4. When stock is insufficient, the API returns `409` and creates no order/outbox row; inventory remains unchanged.
5. An asynchronous publisher forwards events from the outbox to Kafka on a separate thread. The API–database test below intentionally **disables the publisher** to observe stable outbox state. Kafka testing is organized in a separate test with a real broker.

Assumed migrated tables:

```sql
-- Schema sketch for the example (actual migrations belong to the application).
create table inventory (
    sku varchar(100) primary key,
    available integer not null check (available >= 0)
);

create table orders (
    id uuid primary key,
    request_key varchar(100) not null unique,
    sku varchar(100) not null references inventory(sku),
    quantity integer not null check (quantity > 0),
    status varchar(40) not null
);

create table outbox_events (
    id uuid primary key,
    aggregate_id uuid not null references orders(id),
    event_type varchar(80) not null,
    payload jsonb not null
);
```

The code below is an **architectural template for an application with matching controllers/services/entities**, and cannot run standalone without the corresponding project, migrations, security, and dependencies. It is meant to clearly illustrate each file's responsibility.

## 6. Environment Configuration: Containers and Spring Profiles

### 6.1. Centralizing Test Infrastructure in One Configuration

In a Spring Boot 3.1+ example with `spring-boot-testcontainers`, a test configuration manages PostgreSQL via `@ServiceConnection`:

```java
// src/test/java/com/example/orders/support/environment/IntegrationEnvironment.java
package com.example.orders.support.environment;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
public class IntegrationEnvironment {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16.4-alpine");
    }
}
```

Spring Boot manages the container bean lifecycle along with the application context and automatically derives JDBC connection details from `@ServiceConnection`. This helps avoid a subtle bug: **a per-class `static @Container` stops while Spring TestContext remains cached and attempts to reuse a DataSource pointing to the stopped container**. With a context-owned container bean, connection and context lifecycles stay aligned. When choosing another management strategy, actively control lifecycle and caching.

To apply the configuration, import it into the test:

```java
@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("it")
@Import(IntegrationEnvironment.class)
class OrderCreationIT {
    // Test methods are shown in a later section.
}
```

Illustrative profile:

```yaml
# src/test/resources/application-it.yml
spring:
  flyway:
    enabled: true
  jpa:
    hibernate:
      ddl-auto: validate

orders:
  outbox:
    publisher:
      enabled: false
```

`orders.outbox.publisher.enabled` is an **assumed** property: the application must actually support that property (e.g., via conditional configuration). If there is no mechanism to disable the publisher, adjust the test to observe durable outbox state or run integration against a real broker. Never add a property the application ignores and assume the dependency has been isolated.

**Separating configuration types:**

- **Static:** feature flags for the `it` profile, Flyway, log levels, timeouts, and shared defaults.
- **Dynamic:** JDBC URL and port from Testcontainers, HTTP stub URL injected via properties when the test server starts.
- **Scenario-specific:** request keys, SKUs, mock HTTP responses, and messages to send; these belong to fixtures/tests, **never in `application-it.yml`**.

Do not hard-code `localhost:5432`, shared passwords, or fixed Kafka ports. For CI, pin image versions and ensure runners allow launching containers; for strict reproducibility, pin images by digest.

### 6.2. Booting the Application at the Right Verification Level

| Configuration | What It Verifies | Choose When |
|---|---|---|
| `@DataJpaTest` + real PostgreSQL | Repository/JPA, mappings, queries, constraints | Primary goal is the data layer |
| `@SpringBootTest` + `@AutoConfigureMockMvc` | Spring MVC routing, service, persistence; no HTTP socket opened | Goal is API → service → database |
| `@SpringBootTest(webEnvironment = RANDOM_PORT)` + HTTP client | HTTP over real server port, filters, and network responses | Need to verify socket/network boundaries |
| `@SpringBootTest` + Kafka Testcontainers | Publish/consume and serialization through broker | Goal is message delivery/consumer |

An annotation name alone does not prove a good integration test: a test that mocks repositories cannot verify PostgreSQL commits even if it uses `@SpringBootTest`.

## 7. Fixture: Setting Up Given, Owning Data, and Scoped Cleanup

Fixtures should let readers express initial conditions in business language: `givenInventory(sku, 5)` is clearer than repeating `jdbc.update(...)` in every test. They **should not** contain logic under test, such as computing post-order inventory using the production function itself.

```java
// src/test/java/com/example/orders/support/fixture/OrderFixture.java
package com.example.orders.support.fixture;

import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;

public final class OrderFixture {
    private final JdbcTemplate jdbc;

    public OrderFixture(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public String uniqueSku() {
        return "sku-it-" + UUID.randomUUID();
    }

    public String uniqueRequestKey() {
        return "req-it-" + UUID.randomUUID();
    }

    public void givenInventory(String sku, int available) {
        jdbc.update("insert into inventory(sku, available) values (?, ?)",
                sku, available);
    }

    // Example for the illustrative schema: delete in foreign-key order.
    // Call only when no publisher/consumer is concurrently processing this data.
    public void cleanup(String sku, String requestKey) {
        jdbc.update("delete from outbox_events where aggregate_id in " +
                "(select id from orders where request_key = ?)", requestKey);
        jdbc.update("delete from orders where request_key = ?", requestKey);
        jdbc.update("delete from inventory where sku = ?", sku);
    }
}
```

**Why do fixtures use unique keys?** If two tests both create `BOOK-123` or share an idempotency key, they contend or accidentally read each other's data. Random test keys ensure queries and cleanup target the right owner, reducing flakiness across reruns and parallel execution. For data with complex relationships, create `CustomerFixture`, `InventoryFixture`, builders with clear defaults, or per-test `@Sql` seeds.

**Distinguishing setup from production paths:** If a test aims to verify order creation through the API, seed initial inventory with an independent fixture instead of creating orders via the endpoint under test before starting. Conversely, an E2E test verifying a full user onboarding flow may intentionally use standard APIs/UIs to build preconditions. The choice must match the boundary and goal.

### 7.1. Cleanup and Transactions

The fixture above uses SQL to delete exact test-owned rows. For applications with many tables/foreign keys, delete in proper order or isolate via dedicated schemas/containers. If a test needs to observe a **commit**, do not annotate the whole test with `@Transactional` expecting automatic rollback; rollback from a test-managed transaction also will not undo requests running on another thread or messages already sent to a broker.

For concurrently running suites, avoid shared `delete from orders` or `TRUNCATE ... CASCADE`. Sharing a container for speed **does not mean** sharing business state. Tests that intentionally trigger transaction failures need cleanup strategies for failures, retries, and interrupted processes; isolated schemas or short-lived containers can be safer than manual SQL cleanup.

## 8. Support Client: Triggering Behavior Across Real Boundaries

The support client centralizes request construction and serialization; it **does not assume requests succeed**, because some scenarios intentionally expect `400`, `409`, or `503`.

```java
// src/test/java/com/example/orders/support/client/OrderApiClient.java
package com.example.orders.support.client;

import java.util.Map;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

public final class OrderApiClient {
    private final MockMvc mvc;
    private final ObjectMapper json;

    public OrderApiClient(MockMvc mvc, ObjectMapper json) {
        this.mvc = mvc;
        this.json = json;
    }

    public MvcResult createOrder(String requestKey, String sku, int quantity)
            throws Exception {
        byte[] body = json.writeValueAsBytes(Map.of(
                "requestKey", requestKey,
                "sku", sku,
                "quantity", quantity));

        return mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(body))
                .andReturn();
    }
}
```

`OrderApiClient` does not call `OrderService.create()` directly: it goes through Spring MVC to verify mapping and the service–database flow. `MockMvc` does not open a real HTTP port; when the goal includes the HTTP network, switch the client to `TestRestTemplate`, `WebTestClient`, or an equivalent HTTP client and run the app on a random port.

Keep the client **thin**: request encoding, URLs, and common headers belong here, whereas expected status codes, row counts, order statuses, and error codes should be asserted in the test. You can introduce response DTOs to reduce parsing boilerplate when used by many tests, but never hide useful error details or silently retry requests that carry side effects.

## 9. Probe: Reading Real State Without Interfering with Outcomes

The probe acts as a **read-only** adapter bringing real outcomes from the database or broker back to the test. Example:

```java
// src/test/java/com/example/orders/support/probe/OrderStateProbe.java
package com.example.orders.support.probe;

import org.springframework.jdbc.core.JdbcTemplate;

public final class OrderStateProbe {
    private final JdbcTemplate jdbc;

    public OrderStateProbe(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public long countOrdersByRequestKey(String requestKey) {
        Long count = jdbc.queryForObject(
                "select count(*) from orders where request_key = ?",
                Long.class, requestKey);
        return count.longValue();
    }

    public OrderRow findOrder(String requestKey) {
        return jdbc.queryForObject(
                "select id, sku, quantity, status from orders " +
                "where request_key = ?",
                (rs, rowNum) -> new OrderRow(
                        rs.getString("id"),
                        rs.getString("sku"),
                        rs.getInt("quantity"),
                        rs.getString("status")),
                requestKey);
    }

    public int availableStock(String sku) {
        Integer quantity = jdbc.queryForObject(
                "select available from inventory where sku = ?",
                Integer.class, sku);
        return quantity.intValue();
    }

    public long countOrderCreatedEvents(String orderId) {
        Long count = jdbc.queryForObject(
                "select count(*) from outbox_events " +
                "where aggregate_id = cast(? as uuid) " +
                "and event_type = 'OrderCreated'",
                Long.class, orderId);
        return count.longValue();
    }

    public record OrderRow(
            String orderId, String sku, int quantity, String status) {}
}
```

The probe does not call `repository.save()` and never mutates data. Reading via `JdbcTemplate` SQL also keeps the oracle relatively independent of the exact repository production code uses for writes; however, tests still require maintenance when schemas change. If JPA mappings themselves need verification, add dedicated repository-level tests.

If a query unexpectedly returns multiple rows, `queryForObject` will throw: this can serve as a useful signal for uniqueness violations. When verifying **no row exists**, call `count...` and assert `0` instead of calling `findOrder` and relying on exceptions.

## 10. Test Case: Keeping Given–When–Then and Assertions in One Place

Combining the separated components:

```java
// src/test/java/com/example/orders/integration/OrderCreationIT.java
package com.example.orders.integration;

import com.example.orders.support.client.OrderApiClient;
import com.example.orders.support.environment.IntegrationEnvironment;
import com.example.orders.support.fixture.OrderFixture;
import com.example.orders.support.probe.OrderStateProbe;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("it")
@Import(IntegrationEnvironment.class)
class OrderCreationIT {
    @Autowired JdbcTemplate jdbc;
    @Autowired MockMvc mvc;
    @Autowired ObjectMapper json;

    private OrderFixture fixture;
    private OrderApiClient client;
    private OrderStateProbe probe;
    private String sku;
    private String requestKey;

    @BeforeEach
    void prepare() {
        fixture = new OrderFixture(jdbc);
        client = new OrderApiClient(mvc, json);
        probe = new OrderStateProbe(jdbc);
        sku = fixture.uniqueSku();
        requestKey = fixture.uniqueRequestKey();
    }

    @AfterEach
    void cleanup() {
        fixture.cleanup(sku, requestKey);
    }

    @Test
    void validOrderPersistsOrderInventoryAndOutbox() throws Exception {
        // Given: product created by this test, stock is 5.
        fixture.givenInventory(sku, 5);

        // When: send request via Spring MVC; do not call service directly.
        var result = client.createOrder(requestKey, sku, 2);

        // Then: verify response and committed states.
        assertThat(result.getResponse().getStatus()).isEqualTo(201);
        var body = json.readTree(result.getResponse().getContentAsByteArray());
        String orderId = body.path("orderId").asText();
        assertThat(orderId).isNotBlank();
        assertThat(body.path("status").asText())
                .isEqualTo("PENDING_PAYMENT");

        assertThat(probe.countOrdersByRequestKey(requestKey)).isEqualTo(1);
        var saved = probe.findOrder(requestKey);
        assertThat(saved.orderId()).isEqualTo(orderId);
        assertThat(saved.sku()).isEqualTo(sku);
        assertThat(saved.quantity()).isEqualTo(2);
        assertThat(saved.status()).isEqualTo("PENDING_PAYMENT");
        assertThat(probe.availableStock(sku)).isEqualTo(3);
        assertThat(probe.countOrderCreatedEvents(orderId)).isEqualTo(1);
    }

    @Test
    void insufficientStockLeavesNoOrderAndNoInventoryChange()
            throws Exception {
        // Given
        fixture.givenInventory(sku, 1);

        // When
        var result = client.createOrder(requestKey, sku, 2);

        // Then: both error status and absence of erroneous side effects.
        assertThat(result.getResponse().getStatus()).isEqualTo(409);
        assertThat(probe.countOrdersByRequestKey(requestKey)).isZero();
        assertThat(probe.availableStock(sku)).isEqualTo(1);
        // If outbox stores requestKey, can add asserting 0 events by key.
    }
}
```

**Reading the test top-to-bottom:** setup only creates support objects and unique identifiers; each test clearly states initial data, the submitted request, and what state must or must not exist. SQL stays in fixture/probe, HTTP plumbing stays in the client, and PostgreSQL stays in environment config.

Two points requiring caution when applying this:

1. `@AfterEach` uses SQL cleanup tailored to the example schema. If the application has active consumers, schedulers, or publishers operating on these rows, disable them in the corresponding profile or use isolated data regions/containers; do not delete data while it is still being processed.
2. Do not annotate the entire class with `@Transactional` if you need to prove data was **committed** after the request. `MockMvc` runs in-process and may participate in a test-managed transaction depending on implementation; use proper transaction boundaries and query from an independent connection when strict commit/after-commit verification is required.

## 11. When Tests Need Kafka and HTTP Dependencies

### 11.1. Clients for Messaging

A producer–broker–consumer test should have three similar support components:

- **`EventFixture`:** creates events with `eventId`, `orderId`, and valid/invalid payloads; knows how to send input events in consumer tests.
- **`KafkaTestClient`:** publishes/subscribes using dedicated topics, serializers, and consumer groups; never assumes the first message belongs to the test.
- **`EventProbe`:** reads/awaits messages by correlation ID with a finite timeout; when testing consumer side effects, queries the downstream database to confirm state changed.

Example of an asynchronous assertion in a **test case**:

```java
// Pseudocode: eventProbe is a project-implemented helper.
await().atMost(Duration.ofSeconds(10)).untilAsserted(() -> {
    var event = eventProbe.findByOrderId(orderId);
    assertThat(event).isNotNull();
    assertThat(event.type()).isEqualTo("OrderCreated");
    assertThat(event.orderId()).isEqualTo(orderId);
});
```

`eventProbe.findByOrderId` is not a built-in Kafka/Awaitility API. The helper must handle polling/offsets properly and retain already-read messages so subsequent waits do not lose evidence. The `10`-second threshold is only an example; the real choice depends on processing SLAs and CI resources. Never use `Thread.sleep` to guess when a broker has finished.

For at-least-once delivery, an `eventId` can be delivered multiple times. Verify **one final business effect** on the consumer (for example, only one payment row) instead of assuming the broker delivers physically once.

### 11.2. HTTP Stubs and Test Scope

When `OrderService` calls an external inventory API, replace the inventory database fixture with an **HTTP stub** (such as WireMock). Centralize lifecycle and base URL in the environment; each test specifies its response:

```java
// Snippet assuming wireMock is managed in test configuration.
wireMock.stubFor(get(urlEqualTo("/stock/BOOK-123"))
    .willReturn(aResponse()
        .withStatus(200)
        .withHeader("Content-Type", "application/json")
        .withBody("{\"available\":5}")));

// After client calls /orders, test verifies the request to the stub:
wireMock.verify(1, getRequestedFor(urlEqualTo("/stock/BOOK-123")));
```

Note that `wireMock` must be started/stopped with a proper lifecycle, its dynamic port must be injected into the HTTP client via test properties, and stub state must be reset between tests. The snippet above is an **excerpt**; imports and lifecycle depend on the WireMock version. This test verifies how the application's HTTP client behaves against a simulated server. It **does not** guarantee the external inventory provider remains compatible; use contract verification or dedicated provider tests for that guarantee.

### 11.3. Which Boundaries Should Run Real?

| Risk to Detect | Components That Should Run Real | Components That Can Be Controlled/Simulated |
|---|---|---|
| API mapping and persistence transaction | Spring MVC/service + PostgreSQL | Publisher, payment service |
| Kafka read/write and serialization | Producer + Kafka broker + test consumer | Payment UI, inventory provider |
| HTTP client retry/timeout | Real HTTP client + stub HTTP server | Real provider on the Internet |
| Duplicate consumer processing | Consumer + broker + downstream database | User interface |
| End-to-end purchase journey | Frontend, API, service, and related dependencies in an integration environment | Out-of-scope systems per environment policy |

Separating support layers allows swapping dependency configurations according to the **test objective**, without accidentally turning every test into a slow, hard-to-diagnose E2E test.

## 12. Optimizing Spring TestContext and Testcontainers Under Control

### 12.1. Context Cache Is Not Shared Test Data

Spring TestContext caches contexts across tests with equivalent configurations. Starting fewer contexts makes the suite faster, yet **database state must still remain isolated**. Changing application properties per test class, overusing `@DirtiesContext`, or creating unnecessary distinct Spring configurations can cause cache misses and substantially increase runtime.

A pragmatic strategy:

1. Use one standard infrastructure configuration for API–database tests sharing the same boundary.
2. Use unique-ID fixtures and safe cleanup instead of booting a new context for every method.
3. Only use `@DirtiesContext` when a test genuinely mutates beans/configurations that must be recreated, not to clear business data.
4. When concurrency bugs are targeted, scope test data uniquely while keeping real databases/locks; do not disable concurrency via outer transaction rollbacks.
5. If a test must intentionally stop/restart the broker or corrupt the database, run it in an isolated context/container so other tests are unaffected.

### 12.2. Avoid Relying on Global State

Do not keep `static` mutable fixtures or a `Map` of expected values shared across tests. Avoid tests relying on auto-increment IDs starting at `1`, method execution order, default timezones, the real clock, or leftover messages in topics from prior runs. With parallel tests, scenario mutable variables should live inside each JUnit test instance or method. Shared beans must be thread-safe or protected from runtime reconfiguration by other tests.

## 13. Suite Architecture and CI

Regarding execution goals and feedback time, suites can be organized as:

| Group | Boundary Scope | When to Run | Infrastructure Requirements |
|---|---|---|---|
| Unit (`*Test`) | Single logic/service unit | Every commit/PR | No database/broker needed |
| Repository integration (`*RepositoryIT`) | Repository + PostgreSQL | PRs and query/schema changes | PostgreSQL Testcontainers |
| API integration (`*ApiIT`, `*CreationIT`) | Spring MVC + service + DB | PRs or mandatory pipelines | PostgreSQL + migrations |
| Messaging integration (`*KafkaIT`) | Producer/consumer + broker | Relevant PRs and main branch per policy | Kafka Testcontainers, DB if needed |
| E2E | Cross-system journey | Pre/post deployment per risk | Deployed environment and test data |

File names are **reference conventions** and must match Maven Surefire/Failsafe or Gradle test task configurations; build tools do not automatically detect `*IT` in the same phase as `*Test`. Configure pipelines so integration tests actually execute and fail in the right place rather than merely compiling and being skipped.

Checklist before onboarding a suite to CI:

- [ ] Tests express **Given–When–Then** and expected values where easy to read.
- [ ] Fixtures seed minimal data with ownership keys and clear cleanup.
- [ ] Support clients transmit exact protocol payloads; do not hide failure statuses or unconditionally retry side effects.
- [ ] Probes query real state at the right moment; never mutate state to make tests pass.
- [ ] PostgreSQL/brokers use pinned image versions; real migrations run; CI runners can start containers.
- [ ] Test Spring profiles use no production credentials; dynamic URLs come from containers/stubs.
- [ ] Out-of-boundary events/HTTP calls are explicitly controlled, avoiding the Internet and unstable shared dependencies.
- [ ] Tests remain independent when run singly, rerun, run as a suite, and run in parallel (when enabled).
- [ ] Asynchronous operations have finite timeouts, correlation IDs, and sufficient diagnostic logs.

## 14. Signs of Over-Separation and How to Fix Them

Separating responsibilities does not mean creating many layers of abstraction. Signs of going too far:

| Sign | Drawback | How to Improve |
|---|---|---|
| `TestBase extends AbstractBase extends ContainerBase` | Hard to tell where fixtures/context come from | Prefer composition and one explicit imported config |
| `ScenarioBuilder` calls API, queries DB, and asserts all | Test becomes one line, hiding behavior | Return data or results for the test to assert itself |
| `OrderFixture.createSuccessOrder()` invokes production logic | Given depends on the exact feature under test | Seed minimal data directly, separate client trigger |
| Every feature adds an identical Testcontainers config | Wastes contexts and hard to bump versions | Share configurations appropriately by boundary |
| One helper has `if` branches for 50 scenarios | Helper becomes as complex as production code | Build small operation-specific helpers; keep case data in tests |
| Mocking the database because setup feels slow | Misses migrations/SQL/transactions | Optimize context/container reuse; keep real dependencies where needed |

A design check rule: **can a reader see the inputs, action, and outcome within a few dozen lines?** If someone has to open five files just to understand the expected value, the support layer has obscured the test goal.

## 15. Applied Exercise

**Context:** A `PaymentService` calls an HTTP `Order API` to validate an order, persists a `Payment` in PostgreSQL, and writes a `PaymentRequested` outbox record, after which a publisher forwards the message to Kafka. Currently, each test starts WireMock itself, inserts payments with SQL, constructs JSON, and asserts using long queries all inside the same class.

**Practice tasks:**

1. Design directories `integration/`, `support/fixture`, `support/client`, `support/probe`, and `support/environment`.
2. Write two scenarios: (a) Order API returns `200`, payment is persisted and outbox exists; (b) Order API returns `404`, no payment is created and no outbox event exists.
3. Identify which helper generates `paymentKey`, which stubs the Order API, which client sends requests, and which probe queries payment state.
4. Identify which parts use real dependencies, which use stubs, and why a test returning `HTTP 201` alone is insufficient to prove the outbox committed.

### Suggested Solution Structure

```text
PaymentCreationIT
  Given: paymentFixture.newKey() + orderApiStub.givenOrderExists(...)
  When:  paymentApiClient.createPayment(...)
  Then:  assert HTTP status, paymentStateProbe.findByKey(...),
         paymentStateProbe.countOutbox(...)

PaymentCreationIT (order not found)
  Given: paymentFixture.newKey() + orderApiStub.givenOrderNotFound(...)
  When:  paymentApiClient.createPayment(...)
  Then:  assert error per contract,
         paymentStateProbe.countByKey(key) == 0,
         paymentStateProbe.countOutboxByKey(key) == 0
```

**Self-assessment:** Is the fixture used to predict the outcome of the production code itself? Does the client let the test inspect error responses? Does the probe only read committed state? Is environment configuration independent of per-test data? If you can answer yes to these questions, the test architecture is easier to verify and maintain.

## 16. Summary

A good integration test suite must both verify **real interactions** and clearly expose **the guaranteed behavior**. Separating test cases, fixtures, support clients, probes, and environment configuration helps readers follow Given–When–Then, update schemas or protocols in one place, and control the lifecycle of PostgreSQL, Kafka, or HTTP stubs. Structure only has value when two principles hold: **tests own their data** and **assertions anchor on observable outcomes across the appropriate boundary**. From there, the suite catches mapping, transaction, messaging, and external integration defects while remaining stable in CI.
