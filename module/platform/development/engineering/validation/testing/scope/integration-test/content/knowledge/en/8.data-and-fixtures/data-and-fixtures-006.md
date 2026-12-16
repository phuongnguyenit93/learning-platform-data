# Resetting State via Cleanup, Transactions, or Fresh Resources

## 1. Why Do Integration Tests Need a State-Reset Strategy?

An integration test can traverse an HTTP API, service, PostgreSQL, Kafka, HTTP clients, and background processes. Each component can leave state behind: order records, altered inventory, unpublished outbox rows, consumer group offsets, HTTP stub request journals, or pending retry jobs.

If the first test creates an order and the second assumes the `orders` table is empty, the second test may fail even when the business logic is right. When a test passes in isolation yet fails in the full suite, the root cause is usually **state from an earlier test not being isolated or reset at the proper scope**.

Within the **Data and Fixtures** chapter of the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module, this lesson focuses on designing integration tests across APIs, services, databases, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, and transactions to build stable CI suites.

There are three main strategies:

1. **Cleanup:** keep the environment and explicitly delete or revert only the data owned by the test.
2. **Transaction rollback:** run operations inside a test-controlled transaction and roll back changes afterward.
3. **Fresh resources:** provision a dedicated database, schema, container, topic, stub, or namespace per test, class, or CI job, then discard it when done.

No single option is best for every situation. What matters is knowing **which transaction owns the changes**, **which side effects sit outside transactions**, and **which resources are shared**.

### Learning outcomes

After this lesson, you will be able to:

- Choose a state-reset approach based on business boundaries and test lifecycle.
- Distinguish repository-test rollbacks from cleanup for HTTP integration tests running against a real server.
- Write identifiable fixtures and safe cleanup, even when assertions fail.
- Use PostgreSQL Testcontainers and Spring TestContext without leaving cached contexts pointing at stopped containers.
- Isolate Kafka topics/consumer groups, HTTP stub journals, and background workers.
- Establish conventions for independent, sequential, and parallel test execution in CI.

## 2. Map of State That Needs Resetting

Before picking a technique, identify components with **mutable state**.

| Component | Post-test state | How to observe | Appropriate reset approach |
| --- | --- | --- | --- |
| PostgreSQL | `orders`, `order_items`, `outbox_events`, changed stock | SQL via `JdbcTemplate` or repository | Rollback, key-based cleanup, fresh schema/container |
| Database sequences | Auto-increment counters advanced | Generating new IDs | Never assume IDs start at 1; use fresh resources if real reset is required |
| Kafka broker | Records remaining in log, test topics | Kafka consumer by topic/offset | Fresh topic/container, correlation ID, environment retention |
| Kafka consumer group | Committed offsets, assignments | Consumer group state | Dedicated group ID or fresh environment |
| HTTP stub | Recorded requests, scenario state, stub mappings | WireMock request journal/verification | Controlled reset or fresh stub instance |
| Spring context | Singleton state, caches, schedulers, client pools | Bean state/context lifecycle | Reset bean state or recreate context purposefully |
| External API | Sent emails, recorded sandbox payments | Provider test API/sandbox | Stub; if forced to use sandbox, require provider IDs and cleanup |
| Files/caches/jobs | Temp files, cache entries, pending jobs | Filesystem, queues, job stores | Temp directories, delete by key, fresh environment |

**Rolling back PostgreSQL does not undo messages published to Kafka**, HTTP requests sent to external systems, or files written to disk. They sit across different boundaries. Do not call every state-reset strategy a "rollback" when it actually deletes committed rows or destroys containers.

### Responsibility diagram

~~~mermaid
flowchart TD
    A["Start integration test"] --> B["Create fixture, configure dependencies"]
    B --> C["Run API / service / consumer"]
    C --> D["Assert output and side effects"]
    D --> E{"State inside test transaction?"}
    E -->|"Yes"| F["Roll back test transaction"]
    E -->|"No, has ownership ID"| G["Clean up by ID / correlation"]
    E -->|"Cannot reset safely"| H["Destroy dedicated schema/container/topic/stub"]
    F --> I["Next test has independent state"]
    G --> I
    H --> I
~~~

The diagram is a decision framework, not an exclusive choice: you might combine rollback for repository tests, HTTP stub journal resets, and destroying a Kafka container at class end.

## 3. Comparing the Three Strategies

| Criterion | Cleanup | Transaction rollback | Fresh resources |
| --- | --- | --- | --- |
| Principle | Purposefully delete or revert after test | Never commit changes in the test-owned transaction | Isolate environment, then discard the whole environment |
| Execution cost | Usually low, shares dependencies | Usually low, fast within one transaction | Higher due to resource startup/provisioning |
| Prerequisites | Exact knowledge of affected rows/keys and background tasks | Every change to undo resides in the same transaction | Ability to provision/reclaim and configure distinct endpoints |
| HTTP via server on another thread | Suitable if cleanup waits for request and workers to finish | **Cannot roll back the server's transaction** | Suitable, especially for flows with broad side effects |
| Kafka / external HTTP | Needs dedicated cleanup per topic/journal or correlation | Cannot roll back directly | Fresh topic/container/stub provides clear isolation |
| Parallel execution | Safe when cleaning strictly owned data | Safe if transactions and resources do not contend on rows | Easiest to isolate, though resource-intensive |
| Risks | Deleting wrong data, FK order bugs, background races | "False green" tests from uncommitted reads or skipped after-commit | Context/container lifecycle mismatch, slow startup, CI overload |
| When preferred | API tests with identifiable fixtures | Repository/service tests inside one transaction | Multi-component integration tests with hard-to-reset state |

**Quick selection rule:** if a test must prove real commits, real rollbacks, post-commit constraints, or `afterCommit` behavior, do not rely on rolling back the test method itself to verify those properties. Let the SUT run real transactions and observe state; use cleanup or fresh resources to reset the environment.

## 4. First Step: Classify Data and Ownership

In the illustrative order flow:

- **Reference data:** status codes, catalog config, or shared pricing rules prepared by migrations/seeds. Order-creation tests usually **do not own** this data.
- **Test fixture:** synthetic customer, dedicated SKU, initial price and stock, request key. The test actively creates these to trigger behavior.
- **Actual output:** `orders`, `order_items`, post-order stock, `outbox_events`, Kafka events, HTTP requests to the Email API. These are produced by the SUT after `Act`.

For cleanup, both the test's fixtures and related outputs may need deletion; shared reference data must remain intact.

| Type | Example | Owner | Clean up after test? |
| --- | --- | --- | --- |
| Reference | `tax_profiles['ZONE-A']` created by migration | Environment or migration | Do not delete in individual methods |
| Fixture | `products.sku = 'SKU-it-...'` | Test method | Yes, when sharing a DB |
| Fixture | `Idempotency-Key = 'req-it-...'` | Test method | Not a separate resource; used to identify outputs |
| Output | `orders` and `outbox_events` by request key | Created by SUT, observed scope owned by test | Yes, after assertions finish |
| Output | `OrderCreated` carrying `eventId` | Created by SUT in Kafka | Use dedicated topic/group or discard test broker |
| Output | Stub receiving `POST /emails` | Called by SUT, inspected via journal by test | Reset journal or discard stub instance |

When tests run concurrently, an unconditional `DELETE FROM orders` can wipe another test's data. Use `requestKey` or dedicated resources to define ownership clearly.

## 5. Strategy A: Purposeful Cleanup

### 5.1. Clean up by ownership keys instead of wiping whole tables

Suppose each test generates its own `requestKey` and SKU:

~~~java
String requestKey = "it-order-" + UUID.randomUUID();
String sku = "SKU-" + UUID.randomUUID();
~~~

After sending `POST /orders` and checking results, delete in foreign-key order:

~~~sql
DELETE FROM outbox_events
WHERE order_id IN (
    SELECT id FROM orders WHERE request_key = :requestKey
);

DELETE FROM order_items
WHERE order_id IN (
    SELECT id FROM orders WHERE request_key = :requestKey
);

DELETE FROM orders WHERE request_key = :requestKey;
DELETE FROM products WHERE sku = :sku;
~~~

The SQL above illustrates operations on hypothetical tables; `:requestKey` and `:sku` denote **named parameters**, requiring `NamedParameterJdbcTemplate` or `?` placeholders with `JdbcTemplate`. In a real schema, handle additional child tables, foreign keys, and audit rules. Never delete shared reference rows.

### 5.2. Placing cleanup in JUnit's lifecycle

A JUnit 5 integration test can build fixtures in `@BeforeEach` and clean up in `@AfterEach`. Whenever JUnit retains lifecycle control, cleanup callbacks still execute after failed assertions or JUnit-aborted tests.

However, `@AfterEach` is **not guaranteed to run** if the JVM is forcefully killed, the CI machine loses power, or the runner aborts abruptly. For resources outliving the process, implement external reclamation by job ID or TTL.

### 5.3. HTTP + PostgreSQL test pattern with cleanup

Suppose a Spring Boot application has `POST /orders` and tables `products(sku, unit_price, stock)`, `orders(id, request_key, total_amount)`, and `outbox_events(id, order_id, event_type)`. The API takes `customerId`, `items`, and `Idempotency-Key` header, returning `201` after committing the order and outbox transaction. This is a **hypothetical contract to illustrate the technique**; adapt to your real schema/API.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = "app.outbox.publisher.enabled=false"
)
class OrderCleanupIntegrationIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired TestRestTemplate http;

    private String sku;
    private String requestKey;

    @BeforeEach
    void arrangeFixture() {
        sku = "SKU-" + UUID.randomUUID();
        requestKey = "req-" + UUID.randomUUID();

        jdbc.update(
            "INSERT INTO products(sku, unit_price, stock) VALUES (?, ?, ?)",
            sku, new BigDecimal("125000.00"), 7
        );
    }

    @Test
    void createOrder_createsCommittedOutput() {
        var headers = new HttpHeaders();
        headers.set("Idempotency-Key", requestKey);

        var request = Map.of(
            "customerId", "C-001",
            "items", List.of(Map.of("sku", sku, "quantity", 2))
        );

        var response = http.exchange(
            "/orders",
            HttpMethod.POST,
            new HttpEntity<>(request, headers),
            String.class
        );

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);

        Long orders = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE request_key = ?",
            Long.class, requestKey
        );
        Long events = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM outbox_events e
            JOIN orders o ON o.id = e.order_id
            WHERE o.request_key = ? AND e.event_type = 'OrderCreated'
            """,
            Long.class, requestKey
        );
        Integer stock = jdbc.queryForObject(
            "SELECT stock FROM products WHERE sku = ?",
            Integer.class, sku
        );

        assertThat(orders).isEqualTo(1L);
        assertThat(events).isEqualTo(1L);
        assertThat(stock).isEqualTo(5);
    }

    @AfterEach
    void cleanupOwnedData() {
        if (requestKey != null) {
            jdbc.update(
                """
                DELETE FROM outbox_events
                WHERE order_id IN (
                    SELECT id FROM orders WHERE request_key = ?
                )
                """, requestKey
            );
            jdbc.update(
                """
                DELETE FROM order_items
                WHERE order_id IN (
                    SELECT id FROM orders WHERE request_key = ?
                )
                """, requestKey
            );
            jdbc.update("DELETE FROM orders WHERE request_key = ?", requestKey);
        }
        if (sku != null) {
            jdbc.update("DELETE FROM products WHERE sku = ?", sku);
        }
    }
}
~~~

**How to read the example:** each test creates a unique SKU/request key, calls the real API over HTTP, and reads the database post-commit. `@AfterEach` deletes data tied to the test's key even if assertions fail under normal JUnit lifecycle. Shared reference data stays untouched.

**Limitations of the example:**

- `app.outbox.publisher.enabled=false` is a **hypothetical application property**, not a built-in Spring Boot flag. It disables background publishing during order/outbox write tests so the publisher does not race with cleanup. If your project lacks it, control the publisher or isolate environments another way.
- `@DirtiesContext(AFTER_CLASS)` keeps Spring TestContext caching from retaining a datasource bound to a stopped class-scoped container in similarly configured suites. It is not a universal fix for all cross-test pollution.
- Table names, relationships, and protocols are illustrative only. The example cannot run standalone without the corresponding application, migrations, dependencies, and APIs.
- Cleanup can fail due to DB disconnect or extra foreign keys; surface errors rather than swallowing exceptions.
- When concurrent tests share a database, key-based deletion is safe only when every related row carries clear ownership IDs and background workers are no longer reading them.

### 5.4. Cleanup timing prone to races

If an API returns HTTP `201` while a background publisher continues reading `outbox_events`, an immediate `@AfterEach` deletion can race with the publisher or make Kafka tests flaky.

Sensible sequence:

1. Stop triggering additional work from the test, if any.
2. Wait for the tasks under verification to complete via timeout-bounded conditions.
3. Assert outputs and side effects.
4. Close test-owned consumers/stub clients or quiesce workers.
5. Clean up DB rows, HTTP journals, and remaining state.
6. Stop containers according to their designed lifecycle.

Avoid guessing when a worker finished with `Thread.sleep(2000)`: fixed delays flake across fast and slow CI runners.

## 6. Strategy B: Transaction Rollback

### 6.1. Rollback fits when all changes can undo inside the test transaction

Spring TestContext can open a transaction before a test method and roll it back when the method finishes—such as repository tests using `@DataJpaTest` or properly scoped `@Transactional` integration tests.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.test.context.ActiveProfiles;

@DataJpaTest
@ActiveProfiles("test")
class ProductRepositoryIT {

    @Autowired ProductRepository products;

    @Test
    void canPersistAndQueryProductWithinTestTransaction() {
        var product = new Product("SKU-IT-1", "Pen", 12);

        products.saveAndFlush(product);

        var found = products.findBySku("SKU-IT-1");
        assertThat(found).isPresent();
        assertThat(found.get().getStock()).isEqualTo(12);

        // @DataJpaTest uses a test transaction and rolls back after the method by default.
    }
}
~~~

This snippet assumes a `Product` entity and `ProductRepository`. `@DataJpaTest` often replaces the datasource with an embedded database if available; to verify PostgreSQL dialect behavior, configure **real PostgreSQL Testcontainers** instead of an embedded DB per your Spring Boot version. Do not claim you tested PostgreSQL solely because this annotation is present.

This test suits verifying entity mappings, SQL/repository behavior, and in-transaction queries. It does not prove durable commits, after-commit events, or HTTP paths through the server.

### 6.2. Why @Transactional cannot clean up every HTTP request

Suppose you write:

~~~java
@Transactional
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderApiIT {
    @Test
    void createsOrder() {
        // Call POST /orders over HTTP.
    }
}
~~~

With `RANDOM_PORT`, the JUnit method and the HTTP server handle the request in **two different threads/transactions**:

~~~mermaid
sequenceDiagram
    participant J as JUnit test transaction
    participant H as HTTP server transaction
    participant DB as PostgreSQL
    J->>DB: INSERT uncommitted fixture
    J->>H: POST /orders
    H->>DB: SELECT fixture
    Note over H,DB: Uncommitted row may not be visible
    H->>DB: INSERT orders and COMMIT
    H-->>J: HTTP 201
    J->>DB: ROLLBACK test transaction
    Note over H,DB: Orders committed by server are not rolled back
~~~

Because the server request runs in its own transaction, rolling back the JUnit method **does not undo** changes committed by the server. Even uncommitted fixture rows created in the test transaction may be invisible to the HTTP request depending on database isolation levels.

**Technical takeaway:** when testing the full HTTP → service → PostgreSQL path with `RANDOM_PORT`, use committed fixtures and **ownership-based cleanup** or a fresh database/schema/container. Test-method rollback fits best when verifying operations running **inside that same transaction**.

### 6.3. Rollback can also hide the very bugs you are looking for

If a test rolls back after `saveAndFlush()`, logic triggered only on commit may never run. For example, `@TransactionalEventListener(phase = AFTER_COMMIT)` callbacks, deferred database constraints, or post-commit publishers will not follow the production path.

Choose real-commit tests when verifying:

- Atomicity of order + outbox after commit.
- Rollback when an outbox write fails mid-transaction.
- Constraints evaluated only at commit.
- `afterCommit` callbacks and post-commit background publishers.
- Readability from another transaction after writing.

Never slap `@Commit` on arbitrarily just to "make it pass" and forget cleanup. Any test performing a real commit needs clear data scoping and teardown, or a dedicated resource.

### 6.4. Rollback does not revert resources outside PostgreSQL

| Side effect | Does JDBC/JPA test rollback undo it? |
| --- | --- |
| INSERT/UPDATE inside the **same transaction** | Yes, if the transaction is properly managed and rolled back |
| HTTP server transaction committed on another thread | No |
| Kafka record accepted by broker | No |
| HTTP request delivered to Email API | No |
| File written or external cache updated | Not automatically |
| PostgreSQL sequence value allocated | Not necessarily; sequences do not "rewind" on rollback |
| Async task that already picked up a job | Not automatically |

When your test crosses multiple boundaries, DB rollback is only one piece of the state-reset strategy.

## 7. Strategy C: Provisioning Fresh Resources

When state is complex, hard to clean accurately, or touched by background workers, dedicated resources are often much easier to reason about.

### 7.1. Levels of fresh resources

| Isolation level | Example | Benefit | Cost |
| --- | --- | --- | --- |
| Per method | Fresh DB/schema, fresh WireMock instance, unique Kafka group ID | Minimal cross-dependency | High startup and resource management cost |
| Per class | One PostgreSQL container and Kafka broker for the test class | Class-level independence, moderate startup cost | Methods within the class still need isolation |
| Per suite/JVM | Shared container managed by test harness | Speeds up the full suite | Data and lifecycle must be tightly managed |
| Per CI job | Ephemeral namespace/database keyed by `runId` | Zero interference across jobs | Requires cleanup if a job is canceled |
| Per pipeline stage | Isolated staging/test environment | Verifies multi-service coordination | Slower and costlier, limited concurrency |

**Fresh resources do not mean every test method must spawn a new container.** Sharing one PostgreSQL container across a class while giving each method its own schema/keys and cleanup is a reasonable hybrid strategy.

### 7.2. Example of a class-scoped PostgreSQL container

~~~java
@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderWorkflowIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void configureDb(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    // Each test must still create its own fixtures.
    // Never assume methods execute in a fixed order.
}
~~~

This snippet illustrates lifecycle management rather than a complete test class. The static container is managed per class by the Testcontainers extension. Multiple methods in the class share one DB, so methods still need unique fixtures, must avoid table-wide `SELECT COUNT(*)`, and must manage cleanup properly.

Pay special attention to **Spring TestContext caching**: if a context outlives a class-scoped container, the next class may reuse a datasource pointing at a closed port. With class-scoped containers, refresh contexts at the right boundary or prevent classes from reusing a stale context bound to a different container. `@DirtiesContext(AFTER_CLASS)` is one purposeful tool, though it increases context creation overhead; do not apply it mechanically across an entire suite.

### 7.3. If using a JVM-shared container

To optimize speed, a single harness can start one PostgreSQL container shared across the test JVM without stopping after each class. In that case, you must:

- Define a clear **lifecycle owner** so individual classes do not stop the container.
- Keep datasource configuration consistent so Spring context caching works validly.
- Use distinct request keys/schemas or ownership cleanup to isolate test data.
- Never enable container reuse across CI runs without explicit reset/ownership rules.
- Ensure separate processes/forks do not accidentally share the same external environment.

Shared resources reduce runtime while shifting data-isolation responsibility onto each test.

## 8. Kafka, HTTP Stubs, and Side Effects Outside Transactions

### 8.1. Kafka has no "DELETE one row and roll back"

Kafka's log operates via retention/compaction, unlike SQL tables where a test can delete a row and treat the environment as clean. Useful strategies:

1. Use a **dedicated topic** per class or CI run when strong isolation is required.
2. Use a **unique consumer group ID** per test or scenario so it does not inherit committed offsets.
3. Generate a new `eventId` or `correlationId` for each event and assert only on the test's own records.
4. Manage consumer partition assignment and offsets before publishing, especially with `auto.offset.reset=latest`.
5. Close producers/consumers and wait for listeners to stop before destroying topics/containers.
6. Tear down the Kafka container when its scope ends if it is dedicated to the test.

Illustrative identifier setup:

~~~java
String eventId = UUID.randomUUID().toString();
String groupId = "it-consumer-" + UUID.randomUUID();

// Subscribe consumer with dedicated groupId.
// Wait for partition assignment within deadline.
// Publish event with eventId.
// Poll with timeout and assert only records matching eventId.
// Close consumer/producer per owned lifecycle.
~~~

This is pseudocode showing setup order, not a complete Kafka client. When verifying serialization, topics/keys, producers/consumers, and duplicate handling, use real Kafka in Testcontainers; when checking only outbound HTTP data, you may stub external dependencies per scope.

### 8.2. HTTP stubs: reset the journal or spin up a fresh stub?

WireMock maintains its own request journal and scenario state. Suppose multiple tests share a `WireMockServer`:

- When the suite runs sequentially and only one test uses the stub at a time, you can reset the journal/scenario state between methods.
- When the suite runs in parallel, **do not call `resetAll()` on a shared stub**: one test can wipe another test's requests or mappings.
- If coordination is undesirable, start a **separate stub instance/port** per test and point the SUT's HTTP client to that port.
- If sharing a stub in parallel runs, assert strictly by unique `Idempotency-Key`/`X-Correlation-ID` headers; depending on scenario state, separate instances may still be needed.

~~~java
void verifyOneEmail(WireMockServer stub, String eventId) {
    stub.verify(
        1,
        postRequestedFor(urlEqualTo("/emails"))
            .withHeader("Idempotency-Key", equalTo(eventId))
    );
}
~~~

This illustrates a WireMock verification check; real tests must start the server, include appropriate imports/APIs, and point the application's client to the stub. An HTTP stub will not stop requests from hitting real environments if the app's URL is misconfigured; lock down test config and verify target endpoints.

### 8.3. Never clean up before background tasks finish

An HTTP test can receive a response while the publisher is still sending to Kafka or a consumer is retrying an email call. If cleanup deletes outbox rows, Kafka topics, or stubs right upon HTTP 201, tests can fail randomly.

Establish completion checkpoints per the contract:

~~~mermaid
sequenceDiagram
    actor J as JUnit test
    participant API as Order API
    participant DB as PostgreSQL
    participant P as Publisher
    participant K as Kafka
    J->>API: POST /orders
    API->>DB: COMMIT order + outbox
    API-->>J: HTTP 201
    P->>K: Publish OrderCreated
    K-->>J: Test consumer sees eventId
    J->>J: Assert payload + DB state
    J->>P: Quiesce / stop test publisher
    J->>DB: Clean up by requestKey
    J->>K: Close owned consumer/topic
~~~

In Java, await conditions with a finite deadline (e.g., Awaitility) instead of fixed `Thread.sleep`. To prove **no** message was emitted for invalid input, verify both that no outbox source row was created and that the processing branch finished; observing "no message in 100 ms" is weak evidence.

## 9. Choosing a Strategy by Test Goal

| Test | Goal | Recommended state reset | Why |
| --- | --- | --- | --- |
| Repository mapping | Queries/constraints within one transaction | Transaction rollback | Fast; fits persistence scope |
| Service in test-controlled transaction | Test handling of uncommitted data | Rollback + explicit fixture | No need to keep data after method |
| HTTP API + PostgreSQL via `RANDOM_PORT` | Verify response and committed DB | Key cleanup or dedicated DB | Server transaction is independent of test |
| Order + outbox atomicity | Commit together / roll back together | Real DB + controlled fault + cleanup/fresh resource | Must observe real commit/rollback |
| Outbox publisher → Kafka | Event has right topic/key/schema | Dedicated Kafka topic/group/ID, committed outbox fixture | Broker log does not roll back with JDBC |
| Kafka consumer → Email API | Sends right HTTP call, retry/idempotency | Isolated Kafka + dedicated/reset HTTP stub | Both states live outside DB transactions |
| Concurrent stock update | No overselling under concurrent requests | Dedicated DB/schema or isolated fixtures | Shared cleanup can interfere with race |
| Full system in CI | Multi-dependency interaction | Per-job container/namespace + fallback cleanup | Broad state, hard to clean piecemeal |

Do not optimize runtime by forcing rollback onto every test if doing so **blinds the suite to post-commit transaction bugs**. Conversely, do not spin up a fresh PostgreSQL container for every tiny assertion when rollback cleanly serves the goal.

## 10. Designing for Parallel and Repeatable Suites

### 10.1. Controlling data ownership

For every resource, answer:

- Who creates it: test method, class, suite, or CI job?
- Who may modify it: one test or many tests?
- When is it certain no worker still uses the resource?
- When a test fails, which cleanup callbacks can run?
- When the JVM is killed, what reclaims out-of-process resources?

A practical naming convention uses identifiers such as:

~~~text
CI runId:          ci-20261212-001
Test class:        OrderWorkflowIT
Test case:         createsOrder
Request key:       order-ci-20261212-001-<uuid>
Kafka eventId:     <uuid>
Kafka groupId:     it-order-<uuid>
Temp schema/topic: test_ci_20261212_001
~~~

The goal of IDs is not "randomness for its own sake," but traceability and protecting test-owned resources. Business values should remain fixed—such as unit price `125000` and quantity `2`—so expected values stay straightforward to verify.

### 10.2. Idempotent cleanup and meaningful failures

Cleanup should be safe if executed twice: `DELETE ... WHERE request_key = ?` affects 0 rows when already cleaned. Never swallow all SQL errors and pretend the environment is clean; foreign-key errors or DB disconnects leave state indeterminate.

When multiple independent resources exist, attempt cleanup on each resource and aggregate errors. Never let an exception closing an HTTP stub skip cleaning up temp files or consumers, and never mask the test's primary assertion failure.

### 10.3. Canceling a CI job is not the same as JUnit aborted

- On assertion failures or JUnit `TestAbortedException` within engine-managed lifecycles, `@AfterEach`/`@AfterAll` usually run.
- When a runner/JVM is forcefully killed, there is no guarantee those callbacks execute.
- Testcontainers-managed containers have cleanup mechanisms under normal conditions, though you should understand Docker/runner behavior when the host crashes.
- For cloud resources, namespaces, or external sandboxes outside the JVM, set **TTLs/leases/janitors** or an independent cleanup job keyed by `runId` instead of relying solely on `finally`.

If the pipeline fails at the test stage, cleanup should still run without turning a failing test into a pass. If cleanup itself fails, emit a clear report or warning about leftover resources.

## 11. Common Traps and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Putting `@Transactional` on HTTP tests expecting orders to roll back | DB commits on server thread, data leaks | Clean up by key or use dedicated DB |
| Using transaction rollback to test after-commit | Callbacks never run, test misses scope | Let business transaction commit genuinely |
| `TRUNCATE` whole table in `@BeforeEach` under parallelism | Test A deletes Test B's fixture | Separate schemas/containers or ownership cleanup |
| Cleanup deletes order before publisher reads it | Flaky Kafka test or missing event | Stop/await publisher before deleting |
| Class-scoped container outlived by cached context | `Connection refused` errors in next class | Align context and container lifecycles |
| Reusing Kafka consumer group | Records skipped due to old offsets | Dedicated group, control assignment/offsets |
| Resetting shared WireMock during parallel runs | Wipes other tests' mappings/journals | Dedicated stub or scope by correlation ID |
| Using fixed `SKU-01` across all tests | Unique constraint errors, order dependency | Dedicated IDs and independent fixtures |
| Using UUIDs without cleanup or environment teardown | DB bloats, old jobs keep running | Clean up by ID or destroy container/namespace |
| Cleaning up before final assertions | Loses failure diagnostic evidence | Assert first, then reclaim |
| Swallowing cleanup exceptions | Suite passes falsely while resources leak | Report teardown failures while preserving original error |
| External test environments without TTL | Orphaned resources when CI cancels | Ownership by `runId` and out-of-band cleanup |

## 12. Exercise: Choosing Cleanup, Rollback, or Fresh Resources

A Spring Boot service handles `POST /payments`. It writes `payments` and `outbox_events` in PostgreSQL, a publisher sends `PaymentCaptured` to Kafka, and a consumer calls the Ledger API over HTTP. The test suite uses JUnit, Spring TestContext, and Testcontainers.

Choose a state-reset approach for each scenario:

1. A `PaymentRepository` test checking `findById` after `saveAndFlush`, without needing committed data after the method.
2. A `POST /payments` test over real HTTP verifying the response and committed rows.
3. A publisher test resending events when Kafka loses connectivity.
4. A consumer test receiving the same `eventId` twice and ensuring no duplicate Ledger entry is created.
5. A full workflow test spanning PostgreSQL, Kafka, and HTTP stubs that must run in parallel with other test classes.

### Suggested answers

| Case | Primary approach | Additional measures |
| --- | --- | --- |
| 1. Repository | Transaction rollback | Use real DB dialect if checking PostgreSQL SQL/constraints |
| 2. HTTP API | Cleanup by payment/request key or dedicated DB | Committed fixtures, assert after response |
| 3. Kafka publisher | Dedicated topic/consumer group, committed outbox fixture | Verify retries/outbox, close producer/consumer |
| 4. Consumer replay | Dedicated Kafka `eventId` + dedicated HTTP Ledger stub | Verify idempotency, reset journal upon completion |
| 5. Full workflow | Per-class or per-job resources/namespaces | Isolate Spring context lifecycle, fallback cleanup, and timeouts |

A critical self-check question: **If `@AfterEach` does not run because the JVM is killed, which resources remain and who cleans them up?** If the answer is "unclear," the test design is not yet safe for long-term CI execution.

## 13. Checklist Before Accepting a Test Suite

- [ ] Every mutable state is identified across database, broker, stub, cache, files, or background tasks.
- [ ] Reference data is never accidentally deleted alongside test fixtures.
- [ ] Each test has its own IDs and fixtures; assertions never depend on previously executed tests.
- [ ] With rollback, all changes genuinely reside inside the test-owned transaction.
- [ ] Real-HTTP tests do not assume JUnit method rollbacks undo server request transactions.
- [ ] Tests verifying commit/after-commit behavior perform real commits and then observe outcomes.
- [ ] Key-based cleanup respects foreign keys and never wipes shared data during parallel runs.
- [ ] Containers and Spring ApplicationContexts have compatible lifecycles.
- [ ] Kafka topics/groups/offsets and WireMock state are isolated by ownership.
- [ ] Async workers have finished or stopped before deleting related resources.
- [ ] Teardown executes after assertion failures whenever JUnit manages the lifecycle.
- [ ] Out-of-band reclamation exists when the CI runner/JVM is killed.
- [ ] Cleanup has timeouts, is idempotent, and never hides the original test failure.
- [ ] Verified running a single method, a single class, the full suite, and parallel mode if used in CI.

**Core principle:** resetting state is not merely "deleting data after a test." **Cleanup** fits when data has clear owners; **transaction rollback** fits when changes stay inside a test-managed transaction; **fresh resources** fit when state is complex or unsafe to revert. Choosing the right boundary and lifecycle for each makes integration tests runnable independently, across suites, and reliably in CI.
