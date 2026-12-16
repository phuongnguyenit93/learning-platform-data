# Cleaning Up Resources After Passing, Failing, or Canceled Tests

## 1. Why Is Cleanup Part of the Integration Test Contract?

An integration test does more than call a Java method. It can start a Spring `ApplicationContext`, open connection pools, launch PostgreSQL containers, write data, publish Kafka messages, register consumer groups, spin up HTTP stubs, create temp files, and trigger background jobs. If these resources are not reclaimed or isolated properly, **a finished test can still corrupt the results of subsequent tests**.

For example, an order-creation test sends `POST /orders`, writing `orders` and `outbox_events`. The test fails on the final assertion after the data has already committed. If cleanup only runs when tests pass, the next run may hit unique constraint errors; if cleanup wipes shared tables, it can delete fixtures of a parallel test. If the pipeline is canceled mid-run, JVM teardown callbacks may never execute.

The topic **"Cleaning Up Resources After Passing, Failing, or Canceled Tests"** belongs to the **Environment and Dependencies** chapter of module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. The goal is designing integration tests across APIs, services, databases, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation so results stay stable in CI.

By the end of this lesson, you will be able to:

1. Classify resources by ownership scope: a single operation, a test method, a test class, a test suite, or a CI job.
2. Pick the right cleanup hooks for **passing**, **failing**, **aborted**, and **abruptly canceled** tests.
3. Use `try-with-resources`, JUnit lifecycle callbacks, Testcontainers, and out-of-band CI cleanup in their proper roles.
4. Clean up PostgreSQL data, Kafka, HTTP stubs, temp files, and background tasks without interfering with parallel tests.
5. Design idempotent, time-bounded cleanup that reports failures clearly.

## 2. Distinguishing Resources, State, and Ownership

Not every piece of state should be "wiped clean." Know **who creates**, **who uses**, and **who is responsible for reclaiming** each resource.

| Resource / State Type | Example | Proper Owner | Reclamation Timing |
| --- | --- | --- | --- |
| Single-operation resource | Manually opened `Connection`, stream, HTTP response | Code block opening the resource | End of scope via `try-with-resources` |
| Single-test fixture | SKU, order, idempotency key, input file | Test method or fixture object | `@AfterEach` / `close()` after assertions |
| Single-test dedicated stub | WireMock server, request journal | Test method/extension | After asynchronous processing finishes |
| Per-class container | Static PostgreSQL or Kafka `@Container` | JUnit/Testcontainers extension | After the class's tests complete |
| JVM-shared container | Shared test-suite PostgreSQL | Suite harness | When the test JVM finishes |
| CI job resource | Ephemeral namespace, temp cloud DB, dedicated bucket | CI job carrying owner labels/permissions | `finally`/cleanup job; TTL when job is killed |
| Intentionally shared data | Migrations, immutable lookup tables | Base fixture or test environment | Tied to environment lifecycle, never deleted per test |
| Background worker | Outbox publisher, Kafka consumer, scheduler | Spring context or test harness | Stopped or quiesced before cleaning dependencies |

**Ownership principle:** the creator must define reclamation, and consumers must never terminate a resource's lifecycle prematurely. If multiple tests share a PostgreSQL container, one test must not call `stop()` and sever the datasource for the rest.

### What Counts as "Clean"?

Successful cleanup does not necessarily mean every table is empty. What must be guaranteed is:

- No test-owned fixtures remain to affect future runs, or fixtures are isolated inside an environment discarded as a whole.
- No active tasks/consumers still touch resources about to be destroyed.
- No leftover request journals, offsets, or stub states contaminate other tests' assertions.
- Connections, streams, sockets, threads, and containers close within their proper lifecycles.
- Cleanup failures are reported with traces to locate leaked resources.

For shared environments and parallel execution, "clean" means **leaving no side effects beyond the test's own namespace**; `TRUNCATE` on whole tables violates this requirement.

## 3. Four Test Exit Paths and Cleanup Guarantees

| Execution Outcome | Example | Mechanisms That Normally Run | Limitations |
| --- | --- | --- | --- |
| **Pass** | All assertions pass | `finally`, `AutoCloseable.close()`, `@AfterEach`, `@AfterAll`, extension teardown | Cleanup itself can still fail and fail the test run |
| **Fail** | `AssertionError`, API/test exception | JUnit-managed teardown callbacks and `finally` blocks run during normal stack unwinding | Must not mask the original error; must not delete unrelated data |
| **Aborted** | JUnit `Assumptions.assumeTrue(...)` fails | JUnit still normally invokes `@AfterEach` callbacks for started tests | Guaranteed only while the test engine retains control |
| **Abruptly killed** | CI kills JVM, host shuts down, OOM, container runtime disconnects | Out-of-process cleanup, TTLs, resource leases, cleanup jobs | `@AfterEach`, `finally`, and JVM shutdown hooks **are not guaranteed to run** |

Distinguishing JUnit "aborted" from infrastructure "killed" is vital. `TestAbortedException` is handled by JUnit as a test outcome. Conversely, if a runner is forcefully terminated or the host dies, JUnit can no longer run Java callbacks.

Never claim `@AfterEach` runs "in every situation." It is the primary mechanism for normal termination paths, **not a substitute** for resource reclamation at the CI/infrastructure layer.

### Lifecycle Diagram

~~~mermaid
flowchart TD
    A["Create test environment"] --> B["Create fixtures and resources"]
    B --> C["Run SUT / assertions"]
    C --> D{"Does JUnit still have control?"}
    D -->|"Pass, fail, aborted"| E["finally / close / @AfterEach"]
    E --> F["@AfterAll / extension stops scoped containers"]
    F --> G["Reclamation complete or report teardown error"]
    D -->|"Runner/host killed"| H["Do not rely on Java callbacks"]
    H --> I["CI cleanup job / lease / TTL / janitor"]
    I --> G
~~~

## 4. Cleaning Up Resources in Dependency Order

Resources often depend on one another. Closing PostgreSQL before a consumer finishes writing status can trigger extra errors. Deleting outbox rows while a publisher is polling can make other tests observe wrong reads.

Recommended sequence for an integration test with Spring Boot + PostgreSQL + Kafka + Email HTTP stub:

1. **Prevent new background work** within test scope: stop test-owned triggers, publishers, schedulers, or producers.
2. **Wait for in-flight work to finish** or actively cancel and confirm workers stopped, with a bounded deadline.
3. **Inspect and capture needed evidence:** HTTP requests, Kafka records, DB state, DLQs; never delete data before final assertions.
4. **Reclaim fixtures in dependency order:** child rows before parent rows, subscriptions/consumers before topics, stub journals after requests stop.
5. **Close runtime clients and resources:** consumers/producers, HTTP clients, file streams, sockets.
6. **Stop containers per declared lifecycle**, typically letting Testcontainers/JUnit extensions handle this.
7. **Reclaim job environments** via out-of-JVM cleanup if the test process terminates abnormally.

In async systems, "prevent new work" may require test switches, queue draining, or isolated containers/topics/namespaces; not every app supports this directly. When background tasks cannot be stopped cleanly, use an isolated test environment and discard the whole environment once tasks conclude.

## 5. JUnit: Cleanup Across Pass, Fail, and Aborted Paths

### 5.1. Choosing Callbacks by Scope

| Tool | Scope and Behavior | When to Use |
| --- | --- | --- |
| `try-with-resources` | `AutoCloseable.close()` on normal or exceptional block exit | Self-opened connections, streams, local clients |
| `try/finally` | `finally` during normal stack unwinding | Reclaiming resources not implementing `AutoCloseable` |
| `@BeforeEach` | Set up fixtures before each test method | Initializing unique data/IDs |
| `@AfterEach` | Teardown after each method under JUnit control | Deleting rows, resetting stubs, releasing method resources |
| `@BeforeAll` / `@AfterAll` | Open/close class-shared resources | Stub servers / class-scoped resources |
| JUnit extensions `BeforeEachCallback` / `AfterEachCallback` | Reusable lifecycle encapsulation across classes | Complex harnesses needing a shared teardown policy |
| `@TempDir` | JUnit-managed temporary directories per supported scope | File fixtures instead of managing global paths |

**Never rely on test execution order for one test to clean up after another.** Every method must run standalone regardless of `@TestMethodOrder` or prior tests.

### 5.2. `try-with-resources` Pattern for Short-Lived Resources

~~~java
@Test
void readsFixtureWithoutLeakingStreams(@TempDir Path tempDir)
        throws IOException {
    Path fixture = tempDir.resolve("payload.json");
    Files.writeString(fixture, "{\"orderId\":\"O-1\"}");

    try (InputStream input = Files.newInputStream(fixture)) {
        String payload = new String(input.readAllBytes(), StandardCharsets.UTF_8);
        assertThat(payload).contains("O-1");
    }
    // InputStream closes even if assertions throw an exception.
    // JUnit manages @TempDir cleanup per lifecycle configuration.
}
~~~

With `AutoCloseable`, if both the block body and `close()` throw, Java preserves the primary exception and attaches the close error as a *suppressed exception*, preserving the original failure context. Never catch and swallow all cleanup exceptions silently without recording them.

### 5.3. Integration Example: Spring Boot, PostgreSQL Testcontainers, and `@AfterEach`

Suppose the app exposes `POST /orders` and migrations create:

- `products(sku, unit_price, available_qty)`;
- `orders(id, request_key, total_amount, ...)`;
- `outbox_events(id, order_id, request_key, event_type, ...)`.

The test below proves **fixtures are reclaimed even when assertions fail** while JUnit controls execution. Test data uses unique `sku` and `requestKey`. An illustrative property disables the outbox publisher so no background job reads rows being deleted; real projects must use the app's actual config mechanism.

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
class OrderCleanupIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired TestRestTemplate http;

    private String sku;
    private String requestKey;

    @BeforeEach
    void setUpFixture() {
        sku = "SKU-" + UUID.randomUUID();
        requestKey = "req-" + UUID.randomUUID();

        jdbc.update(
            "INSERT INTO products(sku, unit_price, available_qty) " +
            "VALUES (?, ?, ?)",
            sku, new BigDecimal("125000.00"), 7
        );
    }

    @Test
    void createsOrderAndOutbox() {
        var headers = new HttpHeaders();
        headers.set("Idempotency-Key", requestKey);

        var payload = Map.of(
            "customerId", "C-001",
            "items", List.of(Map.of("sku", sku, "quantity", 2))
        );

        var response = http.exchange(
            "/orders", HttpMethod.POST,
            new HttpEntity<>(payload, headers), String.class
        );

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);

        Long count = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE request_key = ?",
            Long.class, requestKey
        );
        assertThat(count).isEqualTo(1L);
    }

    @AfterEach
    void removeOwnedFixture() {
        // Delete only current test's data, in foreign-key order.
        // Keyed DELETE is safe even if the row was never created.
        if (requestKey != null) {
            jdbc.update(
                "DELETE FROM outbox_events WHERE request_key = ?",
                requestKey
            );
            jdbc.update(
                "DELETE FROM orders WHERE request_key = ?",
                requestKey
            );
        }
        if (sku != null) {
            jdbc.update("DELETE FROM products WHERE sku = ?", sku);
        }
    }
}
~~~

**Key takeaways from the example:**

- `@AfterEach` is invoked by JUnit on normal exit paths even if an assertion in `createsOrderAndOutbox` fails. Cleanup runs after the test method finishes.
- If `@BeforeEach` fails inserting fixtures after generating `sku` and `requestKey`, teardown can still clean partially created rows when JUnit manages the lifecycle; `DELETE` finding zero rows is harmless.
- Static `@Container` lets the Testcontainers extension manage PostgreSQL per class lifecycle. `@DirtiesContext(AFTER_CLASS)` prevents a cached Spring context from keeping a datasource pointing to a stopped container if other classes share compatible context configs; evaluate context/container strategy for real suites.
- `app.outbox.publisher.enabled=false` is an **illustrative assumption**, not a standard Spring Boot property. If absent, control background jobs using your app's real mechanism.
- Avoid `@Transactional` on test methods as a cleanup trick under `RANDOM_PORT`: HTTP requests run in separate server threads and commit independently.
- Table names, columns, and HTTP contracts are illustrative assumptions and must match actual migrations. The example focuses on lifecycle and DB cleanup, not broker/email verification.

**Warning on cleanup failures:** if the database disconnects before `@AfterEach` runs, DELETE statements can fail. That is a teardown failure that must be reported; never let it turn into a "test passed" signal. When fixtures create multiple independent resources, try cleaning each and aggregate exceptions so the first failure does not skip the rest.

## 6. Is PostgreSQL Data Cleanup Safe Across a Full Suite?

### 6.1. Avoid Whole-Table Resets in Shared Environments

An easy-to-write yet dangerous approach under parallelism:

~~~sql
-- Unsuitable if two tests share a database/schema.
TRUNCATE TABLE outbox_events, orders, products RESTART IDENTITY CASCADE;
~~~

This can wipe rows just created by another test, reset sequences, and produce erratic failures. It is only appropriate when a test **exclusively owns the entire database/schema** with no other consumers or tests running.

Instead, pick one of these strategies:

| Strategy | Benefit | Prerequisites |
| --- | --- | --- |
| Unique request key/SKU + keyed DELETE | Lightweight, easy to adopt widely | All rows must carry ownership keys; respect FK order |
| Dedicated schema per test/class | Clear data separation under parallelism | Migrations and datasources must support custom schemas |
| Dedicated PostgreSQL container | Strong isolation; discards entire state cleanly | Higher startup/memory cost |
| Test transaction rollback | Fast for repository/service tests in same transaction | Cannot roll back HTTP requests running on separate threads |
| Ephemeral database per CI job | Isolates entire suite from other jobs | Requires teardown and cleanup on job cancellation |

### 6.2. Ensure Cleanup Never Masks Business Failures

Cleanup is a step that can fail; reports should show both the **original test error** and **teardown errors**. Never write:

~~~java
@AfterEach
void cleanup() {
    try {
        jdbc.update("DELETE FROM orders");
    } catch (Exception ignored) {
        // Wrong: swallows exceptions and wipes the whole table.
    }
}
~~~

Beyond wiping out-of-scope data, ignoring exceptions leaves the suite looking "green" while state leaks. Log with correlation IDs, list which resources failed cleanup, and let JUnit flag teardown failure. In CI, job-scoped environments can still be reclaimed externally even if internal cleanup failed.

### 6.3. Ensure Data Committed Before Cleaning Up

When calling HTTP via `RANDOM_PORT`, requests run in independent server threads/transactions. Read DB state after receiving the response and clean up only after assertions; if consumers or schedulers access those rows, quiesce/stop them first.

Some transactions have triggers, outbox publishers, or after-commit hooks spawning work after the response returns. Thus waiting only for the HTTP response may not make fixture deletion safe if async processing continues. Pick a completion milestone matching the real flow.

## 7. Cleaning Up Kafka, Consumer Groups, and Asynchronous Messages

Kafka makes cleanup harder than SQL tables because records persist per retention even after tests end.

| Kafka Resource | What to Do | Common Mistake |
| --- | --- | --- |
| Test `KafkaConsumer` | `close()` in scope/teardown; ensure polling stopped | Leaving poll threads running after topics/DB are wiped |
| Test `KafkaProducer` | `flush()` when verifying send results, then `close()` | Closing before checking ACKs or ignoring callbacks |
| Test topic | Use dedicated topics; delete if owned and broker allows | Deleting shared topics or assuming deletion is instant |
| Consumer group | Unique group ID per test or scenario | Reusing committed-offset groups and missing records |
| Kafka records | Filter by `eventId`/`correlationId`; isolate via retention/topics | Trying to "delete individual records" from logs to reset tests |
| Outbox publisher | Stop polling or await completion before DB cleanup | Publisher reads rows after test deleted them |
| DLQ | Assert and clean/isolate per test namespace | Old test messages interfering with retry tests |

**Kafka is not a SQL table:** never assume individual records can be deleted after a test. In practice, isolate by topic/group/correlation ID, close clients, and let topic/container lifecycles end; topic deletion (if enabled) may be asynchronous and depends on broker config.

Conceptual example:

~~~java
String eventId = UUID.randomUUID().toString();
String consumerGroup = "it-" + UUID.randomUUID();

try (KafkaConsumer<String, String> consumer = new KafkaConsumer<>(props)) {
    consumer.subscribe(List.of("orders-test-topic"));
    // Wait for partition assignment with timeout, publish eventId,
    // poll with deadline, assert matching record and payload.
}
// Consumer closes even if assertions throw an exception.
~~~

If a Spring Kafka listener is running automatically, closing a test-created `KafkaConsumer` **does not stop the application's listener**. Manage listener containers/schedulers via application context lifecycles or test configuration. When one test disables listeners to test producers, another test must enable listeners to verify consumer behavior.

## 8. Cleaning Up HTTP Stubs, Request Journals, and External Dependencies

WireMock or similar HTTP stubs hold two kinds of state: **server/socket** and **request journal/scenario state**.

- If a stub is created per method, stop it after requests and assertions finish.
- If shared per class, reset request journals and scenario state when no requests from prior tests remain; never reset globally while parallel tests run.
- For parallel runs, use dedicated stub instances/ports or filter requests by `eventId`/`Idempotency-Key` to avoid counting other tests' calls.
- Stubs must replace the exact URL actually used by the HTTP client; cleaning a stub cleanly does not prove the app didn't accidentally call a real production API.

Example when a stub is **not used in parallel**:

~~~java
@BeforeEach
void resetStub() {
    wireMock.resetAll();
}

@AfterEach
void cleanupStubState() {
    // After consumers have finished or stopped cleanly.
    wireMock.resetAll();
}
~~~

`resetAll()` clears both stub mappings and request journals; if class-shared static mappings are used, re-register them in `@BeforeEach` or reset only the targeted state. Choose the reset API matching your WireMock version; never wipe mappings needed concurrently by another test.

For real external systems (such as an Email API sandbox), cleanup is only possible if the provider supports deletion or TTLs; never send real requests just for routine daily integration checks. For PR tests, use HTTP stubs to avoid unwanted side effects.

## 9. Canceled Tests: Out-of-JVM Reclamation Strategies

### 9.1. Why `@AfterEach` Is Not Enough

When CI cancels a job, it may send a soft termination signal before killing the process; grace periods, child process handling, and signal delivery vary by runner. When a JVM is forcefully killed, a machine loses power, or the container runtime drops, **there is no guarantee** Java callbacks or JVM shutdown hooks will run.

With Testcontainers, container lifecycle management helps release test-created containers in many scenarios. However, never rely solely on in-process test teardown to reclaim everything when Docker hosts, runners, or cleanup mechanisms fail. Furthermore, Testcontainers does not manage databases/schemas or cloud resources outside Docker.

### 9.2. Two-Layer Cleanup Design

~~~mermaid
flowchart TB
    A["CI job starts"] --> B["Generate unique runId / namespace"]
    B --> C["Provision PostgreSQL / Kafka / HTTP stub"]
    C --> D["JUnit test"]
    D --> E{"Does process still have control?"}
    E -->|"Yes"| F["JUnit teardown + try/finally"]
    E -->|"No"| G["Out-of-process cleanup"]
    F --> H["CI post-job cleanup"]
    G --> I["TTL / lease / janitor"]
    H --> I
    I --> J["Clean leftover resources with same runId"]
~~~

A resilient CI design typically includes:

1. **Unique Run ID** per job, embedded in database/schema/topic/namespace names or resource metadata/labels.
2. **In-place teardown:** JUnit/JVM closes objects and containers on normal exit paths.
3. **Post-job cleanup step** in CI configured to run even when tests fail; if the runner is alive, it deletes resources tagged with the run ID.
4. **Independent TTL/lease/janitor** reclaiming expired test environments even when runners vanish, with permissions restricted strictly to test resources.
5. **Tracking cleanup failures** via logs/metrics or orphan-resource reports for investigation.

Never assume a `finally` step in a CI config file always runs if the runner/host dies. TTLs/leases or independent sweepers close that gap. For local Testcontainers, understand Docker/runner cleanup mechanisms and ephemeral runner policies; for cloud resources, implement provider-specific reclamation.

### 9.3. Do Not Confuse Cleanup with Ignoring Failures

If tests fail, CI must keep the failing exit status/report; cleanup runs afterward. Never turn a pipeline "green" just because cleanup succeeded. Conversely, if tests pass yet cleanup fails, that remains an infrastructure/test-harness issue to report or alert on by severity.

Cost-bearing or out-of-process resources must be labeled accurately for reclamation, yet deletion commands may only target the namespace **owned by that job**. Never let a cleanup job scan/delete production or shared environments outside the job's ownership.

## 10. Cleanup Must Be Idempotent and Tolerate Partial Failures

Good cleanup can safely run a second time, since internal teardown and an external janitor may encounter the same resource.

For example, `DELETE FROM ... WHERE request_key = ?` returning 0 rows when data is already gone is normally valid. For containers/topics/namespaces, treat "already absent" as complete rather than failing—while strictly scoping operations to explicit IDs/owners.

Keep in mind:

- **Idempotency:** rerunning never touches others' resources; absent resources count as done.
- **Dependency order:** close consumers and stop background workers before deleting DBs or topics they use.
- **Deadlines:** never wait forever when a broker/DB is broken; bound cleanup duration.
- **Attempt all independent resources:** if DB cleanup fails, still close HTTP stubs or file handles; aggregate cleanup errors.
- **Preserve original failures:** reports must keep both test and cleanup errors; avoid teardown exceptions hiding why the test failed.
- **Never touch out-of-scope data:** never `DROP DATABASE` on a shared DB, even when tests fail.

### Ownership Management Layout

~~~text
CI runId = ci-4821
  |-- Spring test JVM
      |-- Test method requestKey = order-a7f...
      |    |-- product SKU = SKU-a7f...
      |    |-- order/outbox WHERE request_key = ...
      |    |-- HTTP stub requests WHERE X-Correlation-ID = ...
      |-- Test class
      |    |-- PostgreSQL container / Kafka container
      |-- Test suite
           |-- Spring ApplicationContext(s)
  |-- CI-owned namespace = test-ci-4821
  |-- cleanup job or TTL janitor owns fallback deletion
~~~

This diagram is a **responsibility model**, not a mandate that every project instantiate every layer. What matters is that every resource has an owner, scope, and matching reclamation mechanism.

## 11. Race Conditions and Async Work: Wait for the Right Milestone Before Cleanup

A common source of flaky tests is **teardown racing background tasks**.

Faulty sequence:

~~~mermaid
sequenceDiagram
    participant T as JUnit Test
    participant S as OrderService
    participant P as OutboxPublisher
    participant DB as PostgreSQL
    T->>S: POST /orders
    S->>DB: Commit order + outbox
    S-->>T: 201
    T->>DB: DELETE fixture
    P->>DB: SELECT pending outbox
    DB-->>P: Missing data / FK error
    Note over T,P: Cleanup starts before async finishes
~~~

To avoid this bug, choose one of:

- In tests verifying only DB transactions, **disable the publisher** via test profile if supported and verify the committed outbox before deleting.
- In publisher/consumer tests, **await the completion state** (`PUBLISHED`, `PROCESSED`, DLQ, or HTTP stub request) via bounded polling before tearing down.
- Use a **dedicated container/database/topic** for the test and shut down the entire app/consumer before destroying the environment.
- For un-cancellable tasks, define clear ownership boundaries and let the ephemeral environment be discarded as one unit after background flows conclude.

Never use `Thread.sleep(2000)` as a completion condition. CI speeds vary by orders of magnitude. "No message in 2 seconds" does not prove an event won't arrive later.

## 12. Common Cleanup Failures and Diagnostics

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| Passes alone, suite fails on duplicate data | Fixtures uncleaned or hardcoded IDs | Generate unique IDs; keyed cleanup; avoid whole-table counts |
| `Connection refused` in next class | Class-scoped container stopped while cached Spring context kept old datasource | Align context/container lifecycles; separate contexts or use shared harness |
| Fails inside `@AfterEach` | Foreign keys, background workers, or stopped DB | Delete in FK order; quiesce workers; check teardown order |
| WireMock sees extra requests | Shared request journal unreset | Reset at safe times or filter by eventId / use dedicated stubs |
| Kafka consumer reads old records | Reused topic/group/offsets | Dedicated groups and correlation IDs; explicit offset management |
| CI leaves orphaned containers/resources | Runner killed, skipped teardown, or cleanup error | Cleanup job + leases/TTLs + orphan resource detection |
| Cleanup wipes another test's data | Shared `TRUNCATE`/`resetAll` under parallel execution | Partition resources or serialize tests needing global resets |
| Test fails yet original error missing in logs | Cleanup exception masked primary failure | Report both primary and teardown errors; preserve suppressed failures |
| Timed-out test still writes to DB afterward | Background task kept running after test method exited | Manage lifecycle/interruption/await stop before cleanup |
| Test data piles up, suite slows over time | Relying on UUIDs without reclaiming containers/datasets | TTLs, owner-based cleanup, and environment lifecycle audits |

## 13. Practice Exercise

A payment system exposes `POST /payments`, PostgreSQL `payments` + `outbox_events`, Kafka topic `payment-captured`, and a consumer calling an HTTP Ledger API. The suite uses a suite-wide PostgreSQL container, per-class Kafka container, and a shared HTTP stub.

**Scenario A:** a test fails after `payments` committed.  
**Scenario B:** a test is aborted by JUnit via `assumeTrue(false)` after creating fixtures.  
**Scenario C:** a CI job is canceled while the consumer is polling Kafka.  
**Scenario D:** two tests running in parallel both want to reset the HTTP stub.

For each scenario, write down:

1. Who owns each resource and fixture?
2. Which teardown mechanisms will run, and which are not guaranteed?
3. What is the order to stop workers, verify side effects, delete fixtures, and close resources?
4. Which correlation IDs, namespaces, or TTLs prevent colliding with other tests?

**Design Hints:**

| Scenario | Suitable Approach |
| --- | --- |
| A — assertion fail | `@AfterEach` deletes rows by request key and closes local resources; JUnit reports test failure even if cleanup succeeds |
| B — JUnit aborted | `@AfterEach` still cleans fixtures while engine controls lifecycle; use idempotent cleanup since fixtures may be partial |
| C — CI cancel/kill | Stop/close workers if possible; job-run-ID-tagged resources and out-of-JVM cleanup/TTL reclaim leftovers |
| D — parallel stub | Dedicated stub per test or filter requests by correlation ID; never call `resetAll` on a stub active in another test |

Extension: design a fault-injection test causing `@AfterEach` to fail when the database loses connection. Describe the expected report and the container/job-level DB reclamation afterward.

## 14. Checklist Before Bringing Integration Tests to CI

- [ ] Every resource has an explicit owner, scope, cleanup mechanism, and end-of-life point.
- [ ] Test fixtures are cleaned up even on assertion failures or JUnit-aborted paths.
- [ ] `try-with-resources` or `finally` closes short-lived resources; `@AfterEach`/`@AfterAll` handles JUnit scopes.
- [ ] Code does not assume Java callbacks run when the JVM/runner is forcefully killed.
- [ ] Out-of-process fallback cleanup (runner cleanup, ephemeral environments, TTLs/leases) exists for long-lived or costly resources.
- [ ] Cleanup targets only owned request keys/schemas/topics/namespaces, never wiping shared data.
- [ ] Background workers are stopped or awaited before deleting DBs, Kafka topics, and HTTP stubs they use.
- [ ] Kafka consumers/producers, HTTP clients, and file streams close within their proper scopes.
- [ ] Parallel tests never concurrently reset global stubs or truncate shared databases.
- [ ] Cleanup is idempotent, time-bounded, and reports errors if it fails.
- [ ] Original test failures are never masked when teardown also errors.
- [ ] Tested running a single method, a single class, and the full suite; verified zero cross-contaminating side effects afterward.

**Core principle:** cleanup is part of integration test architecture, not just a few `DELETE` lines at the end of a test. Along normal JUnit execution paths, use lifecycle callbacks and scoped resource management. When CI or JVMs may terminate abruptly, design explicit ownership and independent reclamation. Only then can a suite run repeatedly, run as a full suite, and stay reliable against real environment faults.
