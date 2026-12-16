# Roadmap from a Simple Connection to a Multi-Component Integration Flow

## 1. Goal and Context

A unit test can prove that `OrderService` calls `OrderRepository.save()` and `EventPublisher.publish()` with the right arguments. However, that test **does not prove** that Spring opened a transaction properly, the SQL statement executes on PostgreSQL, data commits before emitting an event, Kafka delivers the message to the consumer, or the HTTP client handles responses from external systems accurately. That is the gap **integration testing** must fill.

Within the scope of **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, we learn how to design and implement tests that verify real interactions across APIs, services, databases, messaging, and external dependencies. Practical tools include **JUnit 5**, **Spring TestContext**, **Testcontainers**, fixtures, transactions, and data isolation mechanisms to build a reliable test suite in CI.

After this lesson, you will be able to:

- Break a large business flow into independently testable integration boundaries.
- Progress from a service–database connection to APIs, messaging, and external HTTP in increasing order of complexity.
- Choose which components run for real, which are replaced by test doubles, and what evidence to check at each milestone.
- Write JUnit/Spring tests against a real database using Testcontainers and handle async flows with explicit wait conditions.
- Design fixtures, transactions, unique identifiers, and cleanup so tests never interfere with one another.
- Integrate tests into CI in tiers with strong failure diagnosability.

**Guiding principle:** increase the number of real components **only when** the immediately preceding test tier has proven its contract. One big integration scenario does not replace small boundary tests: when it fails, you still need to know where the bug occurred.

## 2. Running Example: Placing an Order and Reserving Inventory

Suppose an e-commerce system has the following components:

1. A client sends `POST /orders` with `externalOrderId`, `sku`, and `quantity`.
2. `OrderController` calls `OrderService`. Within **one PostgreSQL transaction**, the service creates an order in `PENDING_RESERVATION` status and inserts an `outbox_events` record carrying the `order.created` event.
3. A publisher process reads committed outbox rows, sends the event to Kafka, and updates the publish state.
4. `ReservationConsumer` receives the event and calls the inventory service over HTTP: `POST /reservations`, with an idempotency key.
5. When inventory reports reservation succeeded, the consumer updates the order to `CONFIRMED`. When out of stock, the order transitions to `REJECTED`. Transient failures must be retried per application policy.

Flow diagram:

```mermaid
flowchart LR
    A[Client] -->|POST /orders| B[OrderController]
    B --> C[OrderService]
    C -->|transaction| D[(PostgreSQL: orders)]
    C -->|same transaction| E[(PostgreSQL: outbox_events)]
    E --> F[OutboxPublisher]
    F -->|order.created| G[(Kafka)]
    G --> H[ReservationConsumer]
    H -->|POST /reservations| I[Inventory service]
    H -->|update status| D
```

This model has three kinds of consistency to distinguish:

- **Intra-database:** `orders` and `outbox_events` must commit together or roll back together.
- **Between database and Kafka:** the two systems do not automatically share a single transaction. Outbox prevents an order committing without any record of the event to emit; the publisher can still send duplicates during retries.
- **Between Kafka and external HTTP:** the consumer may process duplicates or hit timeouts. You need idempotency keys, error handling, and an observable final state.

This is an **illustrative system** for learning test design; entity names, endpoints, properties, and tables must be adapted to your real project. You do not need to build the entire architecture above on your very first test.

## 3. Mapping Boundaries Before Writing Tests

An integration boundary is where data or behavior crosses two components with their own contract: service → JDBC, HTTP → controller, producer → broker, consumer → HTTP client. For each boundary, write down **inputs, what can be observed, failure modes that may arise, and the suitable test type**.

| Boundary | Contract to Verify | Why Pure Mocks Fall Short |
| --- | --- | --- |
| Service → PostgreSQL | Mappings, unique/FK constraints, SQL statements, commit/rollback | Mock repositories do not run real SQL, schemas, or transactions |
| HTTP → Spring Controller | Routes, JSON, validation, status codes, headers | Calling controller methods directly bypasses the HTTP stack |
| Outbox → Kafka | Serialization, topic, key, bootstrap, producer send | Mock publishers do not test the broker or client config |
| Kafka → Consumer | Deserialization, listener, retries, duplicate handling | Calling consumer methods directly skips the broker and offsets |
| Consumer → Inventory API | HTTP method/path/body/headers, timeouts, 4xx/5xx errors | Mocking a Java interface bypasses network, JSON, and HTTP protocol |
| Full flow | Correct final state after multiple async steps | Isolated tests do not prove the steps connect properly |

**Rules for choosing real vs. simulated:**

- Run **real PostgreSQL in Testcontainers** if the goal is verifying SQL, schemas, transactions, or PostgreSQL-specific features.
- Run **real Kafka in Testcontainers** if the goal is verifying message send/receive, serialization, or consumer groups.
- Use **WireMock/MockWebServer** for third-party HTTP to produce controlled responses, latency, and errors; real HTTP requests still traverse sockets to the stub server.
- Call a partner's real sandbox/service only in a separate test group when compatibility against the partner system genuinely needs verification; that group is typically slower and sensitive to network, data, quotas, or maintenance windows.

Therefore, "integration test" **does not mean** "every dependency runs on production infrastructure." Keep the integration **being verified** real while controlling parts outside the target.

## 4. Growth Ladder: Six Testing Milestones

| Milestone | Running Scope | Minimal Scenarios | Evidence to Advance |
| --- | --- | --- | --- |
| **1. Repository ↔ DB** | JPA/JDBC + PostgreSQL | Save, query back, unique violation | Reloaded record matches; real schema constraints trigger |
| **2. Service ↔ DB** | Spring service + transaction + PostgreSQL | Write `orders` and `outbox_events`; force failure | Both tables commit together or roll back together |
| **3. HTTP ↔ Service ↔ DB** | HTTP server + Spring context + PostgreSQL | `POST /orders`, valid/invalid JSON | Right status/body and right DB state |
| **4. Outbox ↔ Kafka ↔ Consumer** | Publisher, broker, listener, DB | Emit `order.created` and receive/decode | Event lands on right topic/key/schema; consumer exhibits expected effect |
| **5. Consumer ↔ External HTTP** | Consumer + real HTTP client + HTTP stub | Inventory returns 200, 409, 503, timeout | Right outbound request; right error classification, retry, and idempotency |
| **6. Full flow** | HTTP, PostgreSQL, outbox, Kafka, consumer, HTTP stub | One successful order and one failure flow | Final state and invariants hold across the entire chain |

Do not jump straight to Milestone 6. If a full-flow test fails due to a misspelled database column, having Milestone 1 tests already in place isolates the cause much faster.

### Milestone 1 — A Real Connection to the Database

**Goal:** prove entity/repository and real schema compatibility. This is often the smallest high-value step when an app relies on SQL, JPA, or PostgreSQL-specific features.

With JUnit 5, Spring Data JPA, Spring TestContext, and Testcontainers, the skeleton can be written as:

```java
@Testcontainers
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class OrderRepositoryIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry properties) {
        properties.add("spring.datasource.url", postgres::getJdbcUrl);
        properties.add("spring.datasource.username", postgres::getUsername);
        properties.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    OrderRepository orders;

    @Autowired
    EntityManager entityManager;

    @Test
    void saveAndReloadPreservesOrderState() {
        String key = "it-" + UUID.randomUUID();
        Order order = new Order(
            UUID.randomUUID(), key, "BOOK-1", 2,
            OrderStatus.PENDING_RESERVATION
        );

        orders.saveAndFlush(order);
        entityManager.clear(); // avoid reading only from persistence context

        Order reloaded = orders.findByExternalOrderId(key)
            .orElseThrow();

        assertThat(reloaded.getStatus())
            .isEqualTo(OrderStatus.PENDING_RESERVATION);
        assertThat(reloaded.getQuantity()).isEqualTo(2);
    }
}
```

Names like `Order`, `OrderRepository`, constructors, and columns are illustrative for the hypothetical domain; imports are omitted. Corresponding dependencies for JUnit, Spring Data JPA, Spring Test, Testcontainers PostgreSQL, and the PostgreSQL driver are required. The application's migration config (Flyway/Liquibase) should be applied to the test database; a custom test-only schema differing from production can hide migration bugs.

`@DataJpaTest` loads a **slice** of the Spring context for persistence and by default runs each test in a transaction rolled back when the test finishes. This is helpful for repository tests, yet **does not prove a real commit occurred**. `saveAndFlush()` only pushes SQL to the database inside the active transaction; `flush` is not equivalent to `commit`. To verify post-commit behavior, write Milestone 2/3 tests where the application's transaction actually completes, then inspect from an independent query.

Beyond the happy path, test a key constraint: two orders with the same `externalOrderId` must be blocked by the unique constraint (or handled idempotently per contract). This test catches discrepancies between Java-side validation and real database constraints.

### Milestone 2 — Service and Transaction Boundaries

**Goal:** prove a business operation spanning multiple writes remains atomic. For example, `createOrder()` must insert a row into `orders` and a row into `outbox_events` in the same transaction.

Test at least two paths:

1. **Success:** after the service returns, a query from a new transaction observes exactly one order and one corresponding outbox event.
2. **Failure at the outbox write step:** force an exception matching Spring's rollback policy, then prove no "orphan" order remains. If it is a checked exception, check the `rollbackFor` configuration; Spring's default rollback primarily covers `RuntimeException` and `Error`.

Sketch of a transaction test structure:

```java
@Test
void outboxFailureRollsBackOrderCreation() {
    String key = "it-" + UUID.randomUUID();
    // Fixture: configure a controlled fault point at the outbox insert step.

    assertThatThrownBy(() -> orderService.createOrder(
        new CreateOrderCommand(key, "BOOK-1", 2)
    )).isInstanceOf(OutboxWriteException.class);

    assertThat(countOrdersByExternalId(key)).isZero();
    assertThat(countOutboxByExternalId(key)).isZero();
}
```

The `count...` helpers and fault-injection point must be implemented by the project. Prefer a meaningful failure at the persistence layer (such as a real constraint) when transactions are the target. If injecting a fault via a test double on a collaborator, note that the test proves service rollback when the collaborator throws an exception, without testing all of that collaborator's SQL.

**Important note:** do not slap `@Transactional` onto every `@SpringBootTest` by default. An outer test transaction can alter commit timing, hide after-commit bugs, and trick you into thinking the service rolled back properly when the test framework actually performed the rollback.

### Milestone 3 — Real HTTP to Real Database

**Goal:** verify the request path through the HTTP server, JSON binding, validation, controller, service, and database. Use `@SpringBootTest(webEnvironment = RANDOM_PORT)` to bind a server on a random port; invoke it via a real HTTP client. For tests focusing solely on API/database, test profile configuration should isolate out-of-scope listeners/publishers (if the application provides those configuration toggles).

```java
@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class CreateOrderApiIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry properties) {
        properties.add("spring.datasource.url", postgres::getJdbcUrl);
        properties.add("spring.datasource.username", postgres::getUsername);
        properties.add("spring.datasource.password", postgres::getPassword);
    }

    @LocalServerPort
    int port;

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void postOrderPersistsOrderAndOutboxEvent() {
        String externalId = "it-" + UUID.randomUUID();
        RestClient client = RestClient.create("http://localhost:" + port);

        ResponseEntity<CreateOrderResponse> response = client.post()
            .uri("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .body(Map.of(
                "externalOrderId", externalId,
                "sku", "BOOK-1",
                "quantity", 2
            ))
            .retrieve()
            .toEntity(CreateOrderResponse.class);

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.ACCEPTED);

        UUID orderId = Objects.requireNonNull(response.getBody()).orderId();

        Integer orderCount = jdbc.queryForObject(
            """
            SELECT count(*) FROM orders
            WHERE id = ? AND external_order_id = ?
              AND status = 'PENDING_RESERVATION'
            """,
            Integer.class, orderId, externalId
        );

        Integer eventCount = jdbc.queryForObject(
            """
            SELECT count(*) FROM outbox_events
            WHERE aggregate_id = ? AND event_type = 'order.created'
            """,
            Integer.class, orderId
        );

        assertThat(orderCount).isEqualTo(1);
        assertThat(eventCount).isEqualTo(1);
    }

    record CreateOrderResponse(UUID orderId) {}
}
```

This template assumes PostgreSQL uses UUID columns, the response contains `orderId`, the outbox table **retains records** after publishing, and the corresponding classes/domain exist. It is a reference example to adapt to your real schema, not a test file runnable across every project as-is.

Note: HTTP requests execute on a **separate thread/transaction** from the JUnit thread. Annotating the test method with `@Transactional` will **not automatically roll back** changes the server committed. Use unique identifiers, explicit cleanup, or an isolated database for the test group.

Also test `quantity = 0`, missing `sku`, malformed JSON, and duplicate `externalOrderId`. Each case should verify **both the HTTP contract** (e.g., 400/409 per spec) **and data side effects** (no unintended order/outbox created).

### Milestone 4 — Messaging: From Outbox to Kafka and Consumer

**Goal:** prove messages are actually serialized, sent through the broker, and processed by the listener. For Kafka, run a dedicated Testcontainers broker for the test group and register the bootstrap servers into the Spring context:

```java
// Place inside an integration test class annotated with @Testcontainers.
@Container
static final KafkaContainer kafka =
    new KafkaContainer(
        DockerImageName.parse("confluentinc/cp-kafka:7.8.0")
    );

@DynamicPropertySource
static void kafkaProperties(DynamicPropertyRegistry properties) {
    properties.add(
        "spring.kafka.bootstrap-servers",
        kafka::getBootstrapServers
    );
}
```

The Kafka container class/API depends on the Testcontainers version; newer versions may use `ConfluentKafkaContainer`. Align dependencies, package imports, and the Docker image with your project's libraries. Besides the broker, create topics via test config or the application's topic management mechanism instead of relying on pre-existing topics on a developer laptop.

Separate **producer tests** and **consumer tests** before wiring both together:

- **Producer test:** insert a committed outbox event, trigger the publisher, then use a test-dedicated consumer to read the target topic and verify `eventId`, `orderId`, schema/version, and Kafka key. If using a new consumer group, set a unique `group.id` and configure `auto.offset.reset` explicitly; subscribe/assign the consumer before publishing so observations are not missed.
- **Consumer test:** publish a valid event directly to the broker, wait for the consumer to update the expected business state; then test malformed payloads, duplicate events, and incompatible events. Do not merely check whether the listener method was invoked.

In asynchronous systems, never call `Thread.sleep(2000)` and hope the broker has finished. Wait on an **outcome condition**, e.g., with Awaitility:

```java
await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() ->
        assertThat(loadOrderStatus(orderId))
            .isEqualTo(OrderStatus.CONFIRMED)
    );
```

A timeout is a **wait bound**, not a guarantee that the system must take that long. Start with a threshold suited to CI, measure real latencies, and raise the threshold only with evidence. On expiration, log `orderId`, `eventId`, topic, offset (if available), outbox state, and order state for diagnosis.

**Do not confuse "published" with "business-processed."** A Kafka producer receiving an ACK does not prove the consumer updated the DB; a consumer receiving the message does not prove inventory was called successfully. Final evidence must match each test's objective.

### Milestone 5 — Calling External HTTP Dependencies

**Goal:** run the application's real HTTP client while controlling responses from the inventory service via an HTTP stub server such as WireMock. Tests must verify the actual request sent to the stub:

```java
// Illustrative example once WireMockServer is running on a random port.
inventoryStub.stubFor(post(urlEqualTo("/reservations"))
    .withHeader("Idempotency-Key", matching(".+"))
    .willReturn(okJson("""
        {"reservationId":"r-123","status":"RESERVED"}
        """)));

// Trigger order.created handling via the configured real path.
await()
    .atMost(Duration.ofSeconds(15))
    .untilAsserted(() -> {
        assertThat(loadOrderStatus(orderId))
            .isEqualTo(OrderStatus.CONFIRMED);

        assertThat(inventoryStub.findAll(
            postRequestedFor(urlEqualTo("/reservations"))
                .withHeader(
                    "Idempotency-Key",
                    equalTo(orderId.toString())
                )
        )).isNotEmpty();
    });
```

The HTTP client's base URL must point to `inventoryStub.baseUrl()` via a Spring test property rather than staging/production URLs. Stub only the **server side**; the application's client, JSON encoder, timeouts, and error handlers still execute for real.

Build an input–output response table before writing assertions:

| Inventory Response | Expected Behavior | What Needs Proving |
| --- | --- | --- |
| 200 + valid body | Transition to `CONFIRMED` | HTTP body parsed and state persisted |
| 409 out of stock (per contract) | Transition to `REJECTED` | Does not retry a deterministic business error endlessly |
| 503 transient | Retry/backoff per policy | Does not mark success prematurely; can finish once server recovers |
| Timeout or connection reset | Retry or enter recoverable state | Does not drop the event; attempts are observable |
| 200 + malformed schema JSON | Controlled parse error handling | Does not write success state without understanding response |
| Same event replayed | Does not reserve stock twice in business terms | Stable idempotency key and external side effects deduplicated |

Do not assume "HTTP called exactly once." Under **at-least-once** delivery, a consumer may retry after the external side succeeded but before committing internal state. Separate **outbound request count** from **business effect count**. To claim "stock reserved exactly once," you need a real idempotency contract from the inventory service or a stub simulating idempotency logic and inspecting effect records.

### Milestone 6 — Connecting the Full Flow with Integration-Scoped End-to-End Evidence

At this milestone, start from the HTTP request and observe results after traversing the outbox, Kafka, consumer, and HTTP stub. The runtime setup includes:

- Spring Boot with a random-port server and required production beans.
- PostgreSQL Testcontainers, real schema migrations, and controlled seed data.
- Kafka Testcontainers and test topics.
- WireMock/MockWebServer acting as the inventory service with deterministic responses.
- JUnit 5 + Awaitility to issue commands, await state, and verify invariants.

**Happy-path integration scenario structured as Arrange–Act–Assert:**

```text
Arrange
  - Generate a unique externalOrderId for this test run.
  - Stub POST /reservations to return RESERVED.
  - Ensure broker, topic, DB, and publisher/consumer are ready.

Act
  - POST /orders over HTTP; receive 202 and orderId.

Early Assert (synchronous)
  - Response matches contract.
  - orders and outbox_events hold matching records after commit.

Final Assert (asynchronous, via bounded polling)
  - Kafka event has been processed by consumer (reflected in state).
  - HTTP stub observed request with matching orderId and Idempotency-Key.
  - orders.status = CONFIRMED.
  - No duplicate reservation effect exists for the same idempotency key.
```

In this test, you do not necessarily have to inspect every Kafka message independently if state and HTTP traces already prove consumer handling. Checking topic, key, and payload details belongs in Milestone 4 producer/consumer tests; repeating every assertion in the full-flow test makes tests brittle to maintain.

**Representative failure scenario:** stub returns 503 on the first two attempts, then 200. Verify the order does not become `CONFIRMED` before receiving a valid response; after retry, status reaches `CONFIRMED`; outbox/events are not lost and no duplicate reservation occurs. Retry policy is part of the application's contract, so tests must align with real configuration, including attempt limits or dead-letter topic routing.

**Permanent error:** stub returns 409 out of stock. Verify the order becomes `REJECTED` without endless retries. If the system uses compensating events instead of direct status updates, verify the corresponding compensating events. Never impose a state machine different from the real design.

## 5. Organizing Test Code to Avoid Duplicate Configuration

A maintainable layout can look like:

```text
src/test/java/.../
  repository/OrderRepositoryIT.java
  service/OrderServiceTransactionIT.java
  api/CreateOrderApiIT.java
  messaging/OutboxPublisherIT.java
  messaging/ReservationConsumerIT.java
  flow/CreateOrderFlowIT.java
  support/
    IntegrationInfrastructure.java
    OrderFixtures.java
    DatabaseAssertions.java
```

`IntegrationInfrastructure` starts or exposes addresses for the database, broker, and stubs using the project's chosen mechanism (such as `@DynamicPropertySource`, or `@ServiceConnection` when supported by the Spring Boot version). `OrderFixtures` creates contract-compliant data without hiding excessive business behavior inside helpers. `DatabaseAssertions` queries post-commit state.

**Not every test needs the same Spring context.** Repository tests use slices like `@DataJpaTest`; API/full-flow tests use `@SpringBootTest`. Spring TestContext caches contexts across classes with equivalent configuration, so avoid varying properties or annotations arbitrarily in ways that defeat reuse. Use `@DirtiesContext` only when a test genuinely leaves unrecoverable state in the Spring context, since dirtying forces context restarts and inflates CI times.

With `@ServiceConnection` and Testcontainers, Spring Boot can auto-wire connection details for supported containers. When using `@DynamicPropertySource`, register **all** required properties; do not mix both approaches ambiguously. Pick one consistent convention across the codebase.

## 6. Fixtures, Transactions, and Data Isolation: Conditions for Stable Tests

### Designing Fixtures Around Contracts

Good fixtures are short, intentional, and readable. For example:

```java
String externalId = "it-order-" + UUID.randomUUID();
String eventId = UUID.randomUUID().toString();
CreateOrderRequest request =
    new CreateOrderRequest(externalId, "BOOK-1", 2);
```

- Use unique IDs so test A never collides with test B's data; include IDs in logs when failures happen.
- Create just enough data for the test case: if testing retries, do not seed unrelated orders.
- Pin `Clock` via dependency injection when testing expiration/backoff or timestamps; avoid assertions sensitive to millisecond wall-clock drift.
- Seed reference data via migrations or clearly named builders/fixtures; never rely on leftover data from a previous test.
- When using UUIDs or random values, log seeds/IDs needed for reproduction; never let randomness dictate business branches.

### Choosing Cleanup Aligned with Each Test Layer

| Test Type | Typically Suitable Isolation | Points to Watch |
| --- | --- | --- |
| Repository slice | Default transaction rollback | Applies only to work inside the test transaction |
| Service transaction | Service-owned transaction; controlled rollback/cleanup | Do not wrap with an outer test transaction hiding commit |
| HTTP over real port | Unique IDs + cleanup or dedicated DB per suite | Request runs on another thread/transaction |
| Kafka consumer | Dedicated topic/group and unique event IDs; assert by unique ID | Never assume empty offsets/topics on a shared broker |
| Full flow | Dedicated DB/broker per suite or job; isolation by business key | Drain/handle unfinished background tasks before cleanup |

Never `TRUNCATE` shared tables casually while tests run in parallel. `TRUNCATE ... CASCADE` is especially dangerous if it wipes another test's fixtures. Safer options include separate databases/schemas per suite, disabling parallelism for state-sharing groups, key-scoped cleanup, or throwaway environments.

**Frequently misunderstood transaction boundaries:**

- `@Transactional` on a repository test rolls back data created inside that test transaction.
- `@Transactional` on a service ensures repository calls join the right transaction when invoked via Spring proxies without unexpected propagation overrides.
- Real HTTP requests or Kafka listeners run on separate threads and do not inherit the JUnit test method's transaction.
- When verifying commits, query from an independent connection/transaction after the primary operation finishes. `flush` is not enough.

### Verifying Repeatability and Parallel Execution

A test passing once is not enough. Rerunning repeatedly inside the same JVM and on clean runners catches order, timestamp, and offset dependencies. For async tests, watch for races among fixture creation, consumer startup, and cleanup; ensure clear readiness signals. Enable parallelism only once shared state is genuinely isolated.

## 7. Designing Layered Assertions Instead of Relying on Lucky Timing

Distinguish three assertion groups:

1. **Synchronous:** immediately after an HTTP response or service call, verify status, body, validation errors, and committed data.
2. **Asynchronous:** poll until a business outcome (`CONFIRMED`, `REJECTED`) or HTTP/event trace proves processing completed.
3. **Invariants:** never two orders with the same `externalOrderId`, never an order without an outbox on creation success, never two business-level reservations for one idempotency key.

Avoid weak assertions:

```java
// Weak: does not verify integration outcomes
verify(orderRepository).save(any());

// Weak: fixed 5-second wait proves neither condition nor timing
Thread.sleep(5000);

// Stronger: assert final state against real DB
await().atMost(Duration.ofSeconds(15))
    .untilAsserted(() ->
        assertThat(findStatusByOrderId(orderId))
            .isEqualTo(OrderStatus.CONFIRMED));
```

Testing "an event did not occur" requires extra care: if the requirement is "do not retry after 409," establish an **observation window** derived from the retry policy, or verify terminal state with no pending retry schedule. Not seeing a request over a few milliseconds does not prove one will not arrive afterward.

For duplicate/replay cases, inspect both DB state and an effect ledger or idempotency-aware API stub. For event ordering, avoid claiming Kafka guarantees global ordering; ordering usually holds only **within the same partition**, depending on keys and producer/consumer settings.

## 8. Matrix of Test Cases to Cover

| Category | Input / Trigger | Core Expectation |
| --- | --- | --- |
| Happy path | Valid order, sufficient stock | HTTP 202, outbox present, eventually `CONFIRMED` |
| Validation | `quantity <= 0`, missing `sku` | Contract HTTP error; no unintended rows written |
| API uniqueness/idempotency | Resend same `externalOrderId` | Outcome per spec; does not create two business orders |
| Atomic transaction | Outbox write fails | Both order and outbox roll back |
| Schema/serialization | Wrong field/event version | Reject/quarantine/DLQ per contract; no corrupt data written |
| Kafka redelivery | Replay same `eventId` | No duplicate reservation effect |
| Business HTTP error | Inventory returns 409 | Transitions to `REJECTED`, no endless retries |
| Transient HTTP error | 503 then 200 | Bounded retries, eventually `CONFIRMED` |
| Mid-flight crash | HTTP called, state not yet saved | Safe replay via idempotency |
| Concurrency | Two requests with same business key | Unique constraint/locking/idempotency preserves invariant |
| Slow startup | Broker or stub not yet ready | Test awaits readiness without random failures |

Do not cram every case into one `CreateOrderFlowIT` class. HTTP-adapter-specific error cases belong better in Milestone 5; schema/topic cases belong in Milestone 4; keep only a few business-significant journeys in Milestone 6.

## 9. Integrating Into CI: Fast, Reproducible, and Diagnosable

A suitable pipeline typically has these stages:

```mermaid
flowchart TD
    A[Build and unit tests] --> B[Repository and transaction IT]
    B --> C[API + DB / messaging + broker IT]
    C --> D[Multi-component integration flows]
    D --> E[Package / release when all gates PASS]
```

**Environment prerequisites:** runners must grant Testcontainers access to a Docker-compatible container runtime; be able to pull version-pinned images; have sufficient CPU/RAM/disk; and avoid fixed ports that collide. Developers should not be required to install standalone PostgreSQL/Kafka locally. When feasible, keep an image cache to shorten startup times.

**Grouping tests:** name classes `*IT` or apply JUnit tag `integration` per build conventions. With Maven, Failsafe can run in the `integration-test`/`verify` phases; with Gradle, define an `integrationTest` task/source set. Only document commands like `./mvnw verify` or `./gradlew integrationTest` in project docs once the corresponding plugin/task is configured; JUnit itself does not create those tasks.

**Failure observability:** retain test reports, application logs, container/broker logs, outbox state, WireMock HTTP request journals, and correlation IDs. Avoid logging sensitive data. When a test times out, the failure message should report at least: test case, business key, current state, awaited condition, and elapsed wait time.

**Eliminating flaky tests by root cause, not luck:**

| Symptom | Common Cause | Fix |
| --- | --- | --- |
| Passes alone, fails together | Shared data, shared consumer group/offsets | Dedicated IDs/topics/groups or suite isolation |
| Fails under heavy CI load | Hardcoded ports, startup races, unrealistic timeouts | Random ports, readiness checks, Awaitility |
| Occasionally misses messages | Consumer subscribed after event sent; unsuitable offset reset | Configure assignment/subscription and offset explicitly |
| Passes despite uncommitted DB | Test reading inside the same transaction/persistence context | Query from an independent post-commit transaction |
| Unusually slow tests | Spring context recreated repeatedly; container started per method | Scope context/container lifecycles sensibly |
| Fails after retry | Missing idempotency; test counts requests instead of effects | Use business keys, effect ledgers, and contract-based assertions |

If forced to retry a **test** due to transient infrastructure glitches, track the first-run failure rate and fix the root cause. Retrying the entire test suite is no substitute for isolation and synchronization.

## 10. Session-by-Session Practice Plan

A learning roadmap can be rolled out in six sessions, each expanding only one boundary:

| Session | Main Practice Exercise | Deliverable |
| --- | --- | --- |
| 1 | Run PostgreSQL Testcontainers; test repository and unique constraint | Green, repeatable `OrderRepositoryIT` |
| 2 | Create order + outbox in same transaction; test rollback | `OrderServiceTransactionIT` proving atomicity |
| 3 | Expose `RANDOM_PORT` HTTP server; check request/response and DB | `CreateOrderApiIT` with happy/invalid cases |
| 4 | Add Kafka; test producer, event schema, and consumer | Two Milestone 4 tests with real broker |
| 5 | Add HTTP stub; handle 200/409/503/timeout and idempotency | `ReservationConsumerIT` with failure cases |
| 6 | Run full flow; add CI reporting and diagnostic logs | `CreateOrderFlowIT` stable on a clean runner |

At each session, ask: "**If this test passes, what do we know for certain has been verified?**" If the answer is only "no exception thrown," the assertions are still too weak. If a failure fails to pinpoint the broken boundary, the test may be taking on too many components at once.

### Self-Check Exercises

1. Why is `saveAndFlush()` in `@DataJpaTest` insufficient to prove a transaction committed?
2. If an HTTP test returns 202 and an order exists in the DB, why is a separate Kafka test still needed?
3. When a consumer calls the inventory API successfully yet crashes before saving state, what conditions enable safe replay?
4. Why does `Thread.sleep()` make a suite more flaky than waiting for `orders.status = CONFIRMED`?
5. What is the difference between "WireMock was called exactly twice" and "stock reserved exactly once"?
6. If tests pass on a laptop yet fail when run in parallel in CI, list three sources of shared state to inspect first.

**Completion criteria:** learners build a test progression from service–database to HTTP–database–messaging–HTTP, each milestone asserting outcomes suited to its boundary; know when to use Testcontainers, Spring TestContext, and HTTP stubs; verify transactions/commits, retries, and idempotency; and can explain how fixtures, isolation, polling, and logging keep the test suite reliable in CI.
