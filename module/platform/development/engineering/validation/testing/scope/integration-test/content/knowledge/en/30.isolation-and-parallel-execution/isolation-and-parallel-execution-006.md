# Running Isolated, Full-Suite, and Reversed-Order Tests to Find Hidden Dependencies

## 1. Passing in Isolation Does Not Prove a Test Is Independent

In the **Isolation and Parallel Execution** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module, the goal is designing integration tests to verify real interactions across APIs, services, databases, messaging, and external dependencies. JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation keep the suite stable in CI.

Imagine a test verifying an invoice creation API:

```text
InvoiceApiIntegrationTest
  -> POST /invoices
  -> InvoiceService
  -> PostgreSQL
  -> outbox event
  -> HTTP response 201
```

When run alone, the test passes. When running the full suite, it intermittently fails because:

- An earlier test created an invoice with the same code `INV-001`.
- Another test changed `TimeZone.setDefault(...)` without restoring it.
- A Kafka consumer from a previous test is still running and consumes the current test's event.
- A static cache still holds an old `tenantId`.
- A `MockWebServer` still has a request left in its queue, causing the next test to read the wrong response.
- Test methods ran in parallel and concurrently called `TRUNCATE invoices`.
- Spring TestContext reused a context whose bean held the endpoint of a stopped container.
- A later test assumed the database sequence starts at 1.

These issues are **hidden test dependencies**—dependencies between tests that do not appear in test names or direct inputs.

This lesson's goal is uncovering and eliminating those dependencies using three deliberate execution modes:

1. **Running isolated:** checks whether a test establishes its own preconditions and cleans up after itself.
2. **Running the full suite:** uncovers shared state, resource collisions, lifecycle bugs, and ordering impacts.
3. **Reversing/randomizing order:** uncovers tests relying on an earlier test to run first or leave state behind.

After this lesson, learners can define fixture ownership, isolate databases/HTTP/Kafka/filesystems, manage Spring contexts and background threads, enable parallel execution safely, record seeds to reproduce failures, and separate product bugs from test-harness defects.

> **Principle:** every test must set up the data and conditions it needs, observe strictly the resources it owns, and terminate all work it spawns. Running isolated, running the suite, and reversing order are three complementary checks; none replaces the other two.

## 2. What Is a Hidden Dependency?

A test has a hidden dependency when its outcome depends on **state created by another test** or on an undeclared/uncontrolled environmental factor.

### 2.1. Data Dependencies

| Example | Why it is dangerous | Symptom |
| --- | --- | --- |
| Same `email = user@example.test` in DB | Unique constraint contention | Passes alone, fails in suite with duplicate key. |
| Test B expects row created by Test A | B does not prepare its own fixture | Reversing order makes B fail. |
| Sequence/identity assumed to start at 1 | Earlier tests consumed the sequence | Asserting fixed ID fails in full suite. |
| Query omits tenant/test ID filter | Reads stale rows | Count higher than expected, order-dependent test. |
| Shared dedupe/idempotency key | Fake provider or DB treats new request as duplicate | Subsequent test produces no effect. |

### 2.2. Process/JVM State Dependencies

- Static mutable fields, singleton caches, or global registries.
- `System.setProperty`, `System.setProperties`, `Locale.setDefault`, `TimeZone.setDefault`.
- Default `Clock`/timezone/charset or system environment.
- Mutated system properties left unrestored.
- Un-cleared thread-local/security contexts.
- Shared random seeds or generators.
- Shutdown hooks, singleton executors, metrics registries, or logging appenders registered multiple times.

### 2.3. External Resource Dependencies

- Shared database schemas/containers left uncleaned.
- Reused Kafka topics/consumer groups/offsets.
- Mock HTTP servers/request queues shared across tests.
- Fixed file paths, temp directories, or fixed ports.
- Shared cloud buckets/prefixes/keys.
- Background schedulers, listeners, or polling workers continuing after tests end.
- Spring context caches holding beans whose resource lifecycle is shorter than the context.

### 2.4. Order and Timing Dependencies

- Test B passes only after Test A because A seeded data.
- Tests written with `@Order` to lean on side effects.
- Tests comparing against `Instant.now()` multiple times.
- Tests sleeping 1 second assuming a consumer processed the event.
- Tests depending on the machine's timezone or current calendar date.
- Async tests finishing before their worker, which then mutates the next test's state.

**Key point:** test order dependencies do not occur only when `@TestMethodOrder` is present. JUnit's default deterministic order is not a business contract tests may rely upon. A suite passing in its current order does not prove tests are independent.

## 3. Three Execution Modes Answer Three Different Questions

| Execution mode | Question | Defects easily caught |
| --- | --- | --- |
| Single isolated test | Can the test set itself up and tear down cleanly? | Missing fixtures, suite-state reliance, missing cleanup, wrong context config. |
| Full class/suite | Do tests interfere with each other? | Colliding IDs, shared tables, static state, context cache, live workers. |
| Reversed/randomized order | Does any test need another test to run before it? | Data seeded elsewhere, sequence assumptions, leaked global configs. |
| Parallel execution | Do tests share resources unsafely? | Fixture/cleanup races, lock contention, shared mock queues, pool exhaustion. |
| Repeated runs | Are failures timing- or residue-dependent? | Flaky scheduling, late async writes, container reuse, random inputs. |

### 3.1. Isolated Runs Are a Diagnostic Step, Not Final Certification

If a test fails even when run alone, the defect likely lies in its own logic, configuration, or environment. If it passes alone yet fails in the suite, examine cross-test interactions and resource lifecycles. If it fails only in parallel, focus on shared state and races; if it fails when reordered, focus on state left behind by earlier tests.

### 3.2. A Useful Outcome Matrix

| Isolated | Sequential suite | Reversed order | Parallel | Investigation direction |
|---|---|---|---|---|
| Fail | Fail | Fail | Fail | Bug in test/application or environment precondition. |
| Pass | Fail | Fail | Fail | Shared state, cleanup, or suite lifecycle. |
| Pass | Pass | Fail | Fail | Dependency on a specific execution order. |
| Pass | Pass | Pass | Fail | Resource race or non-thread-safe component. |
| Pass | Pass | Pass | Pass | Stronger evidence, still needs repetition and oracle checks. |

This matrix guides investigation rather than acting as an absolute deduction rule. For instance, a test can fail in parallel due to an undersized database pool even if the app has no data race; verify root causes before altering production logic.

## 4. Lifecycle of an Integration Test

An independent test must manage four phases (plus resource allocation and teardown verification):

```mermaid
flowchart TD
    A["Allocate resources"] --> B["Arrange: create owned fixture"]
    B --> C["Act: invoke real integration boundary"]
    C --> D["Assert committed/business result"]
    D --> E["Stop async work and release resources"]
    E --> F["Cleanup only owned data"]
    F --> G["Verify no work/resource leaks"]
```

### 4.1. Arrange: Create Data Owned by the Test

Generate distinct IDs per test, insert fixtures through real migrations/schemas, and record the exact created IDs. Never assume default data from the database or another test.

### 4.2. Act: Call the Exact Boundary Under Test

Call service beans through Spring proxies, send HTTP via real clients, publish to real brokers, or run real SQL depending on the target. Never mock the very component being verified.

### 4.3. Assert: Read State from the Right Source

To verify a commit, query on an independent transaction/connection after the operation completes. To verify HTTP, inspect the request journal; to verify consumers, query committed projections—never just verify method calls.

### 4.4. Teardown: Stop Work Before Deleting Data

Await or cancel background tasks, shut down test-owned executors/listeners/servers, then delete child rows before parent rows. If workers remain alive, cleanup can delete fixtures mid-use and cause failures in the next test.

**Cleanup is not always rollback.** Once HTTP/Kafka/cloud side effects occur, test transaction rollback cannot undo them. Use fake resources, idempotency, or dedicated namespaces.

## 5. Fixtures Must Have Explicit Ownership

A solid fixture answers:

- Who creates this resource?
- Which test may read/modify/delete it?
- Which ID/key uniquely identifies the resource?
- If the test fails, who remains responsible for cleanup?
- Are any async workers still referencing it?

### 5.1. Use Unique IDs Instead of Suite-Wide Constants

```java
record InvoiceFixture(
        UUID tenantId,
        UUID invoiceId,
        String externalReference) {}

InvoiceFixture createInvoiceFixture(JdbcTemplate jdbc) {
    UUID tenantId = UUID.randomUUID();
    UUID invoiceId = UUID.randomUUID();
    String reference = "it-" + UUID.randomUUID();

    jdbc.update("""
            INSERT INTO invoices(
                id, tenant_id, external_reference, status)
            VALUES (?, ?, ?, 'OPEN')
            """, invoiceId, tenantId, reference);

    return new InvoiceFixture(
            tenantId, invoiceId, reference);
}
```

Tests use the returned values as expected values:

```java
@Test
void createsInvoiceForItsOwnTenant() {
    InvoiceFixture fixture = createInvoiceFixture(jdbc);

    invoiceService.issue(fixture.invoiceId());

    assertThat(readInvoiceTenant(fixture.invoiceId()))
            .isEqualTo(fixture.tenantId());
}
```

IDs can vary across runs while yielding the exact same conclusion. **Determinism does not require identical UUIDs on every run**; it requires the test to observe only the resources it created and their matching business results.

### 5.2. Dedupe Keys Are Business Identities, Not Random Test IDs

Do not confuse:

| Identity type | Purpose | Example |
| --- | --- | --- |
| `testRunId` | Namespace for a CI run | Pipeline UUID. |
| `invoiceId` | Identity of a fixture/business entity | Unique invoice UUID. |
| `eventId` | Identity of an event | UUID stored in outbox. |
| `idempotencyKey` | Identifies one business operation across retries | `invoice:<id>:issued-email`. |
| `consumerGroup` | Kafka processing group | Dedicated group per suite/test class. |

An idempotency key must stay stable **across retries of the same operation**, yet differ from other valid operations. Generating a fresh random key per retry breaks deduplication; reusing one constant key across all tests causes cross-test collisions.

### 5.3. Do Not Rely on Sequence Values

Avoid:

```java
assertThat(insertedId).isEqualTo(1L);
```

PostgreSQL sequences do not rewind when transactions roll back; earlier tests may have consumed sequence values. If a contract demands a specific ID, provide it explicitly; otherwise, assert the ID exists/links properly and use the returned ID.

### 5.4. Data Seeding Does Not Mean Fixed IDs

Random seeds help reproduce generated payloads/properties. Resource identities in shared infrastructure should still be namespaced per test or run. Log the seed on failure, yet avoid sharing a single invoice ID, Kafka key, or bucket object key across pipelines.

## 6. Isolating PostgreSQL: Containers, Schemas, Transactions, and Cleanup

### 6.1. Dedicated Container per Class or Shared per Suite?

| Strategy | Pros | Risks/cost |
| --- | --- | --- |
| Dedicated container per method | Strong isolation | Slow startup, heavy Docker usage. |
| Dedicated container per class | Balances lifecycle and speed | Methods still share database state. |
| Suite-wide shared container | Single startup, faster | Demands strict schema/ID isolation and cleanup. |
| Dedicated database/schema per test | Strong data isolation | More complex migration/`search_path`/datasource management. |

No single choice fits every module. For most integration suites, a PostgreSQL container per class or suite works well; **fixtures must still be per-method** and every test must clean up the state it owns.

### 6.2. Testcontainers Does Not Automatically Clean Databases Between Test Methods

Example:

```java
@Testcontainers
@SpringBootTest
class InvoiceRepositoryIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(
            DynamicPropertyRegistry registry) {
        registry.add(
                "spring.datasource.url", postgres::getJdbcUrl);
        registry.add(
                "spring.datasource.username", postgres::getUsername);
        registry.add(
                "spring.datasource.password", postgres::getPassword);
    }
}
```

A `static` container is typically shared across test methods in the class under the JUnit Testcontainers extension. Row/schema state persists across the container's lifetime. If multiple classes share a static/singleton container via custom config, state spans even wider; never infer from `@Container` that each test method receives a fresh database.

### 6.3. Isolating by Test ID and Cleaning Up by Ownership

```java
final class InvoiceFixtureOwner {
    private final JdbcTemplate jdbc;
    private final List<UUID> invoiceIds = new ArrayList<>();

    InvoiceFixtureOwner(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    UUID create(UUID tenantId) {
        UUID id = UUID.randomUUID();
        jdbc.update("""
                INSERT INTO invoices(id, tenant_id, status)
                VALUES (?, ?, 'OPEN')
                """, id, tenantId);
        invoiceIds.add(id);
        return id;
    }

    void cleanup() {
        for (UUID id : invoiceIds) {
            jdbc.update(
                    "DELETE FROM invoice_outbox WHERE invoice_id = ?",
                    id);
            jdbc.update(
                    "DELETE FROM invoices WHERE id = ?", id);
        }
        invoiceIds.clear();
    }
}
```

This is an illustrative helper; in JUnit it can be managed via an extension or `@BeforeEach`/`@AfterEach`. Clean up child rows before parents to respect foreign keys. When tests touch multiple tables, have a fixture object track all IDs and delete in dependency order.

**Never** run `DELETE FROM invoices` or `TRUNCATE ... CASCADE` on a shared database while other tests might be running. One test can wipe another's fixture even when both use distinct IDs.

### 6.4. Test Transactions and Worker Threads

`@Transactional` on a test method binds the transaction to the test thread and rolls back at the end. Uncommitted data may be invisible to worker threads or HTTP server threads using separate connections.

For cross-thread tests:

1. Create fixtures via auto-commit or a short committed transaction.
2. Invoke the service through a Spring bean so production transactions start/commit naturally.
3. Wait for workers to finish.
4. Query committed state using a new connection/transaction.
5. Clean up fixtures by owned IDs.

Never use an outer test rollback as proof that the service transaction was atomic; transaction topology can differ from production.

### 6.5. Resetting Sequences and DB State Deliberately

If a test truly requires a sequence to start at a specific value, perform the reset inside its own database/schema with no concurrent inserters. Usually it is better to drop sequence assumptions altogether, since sequence numbers are an implementation detail rather than a business contract.

## 7. Spring TestContext Cache and Shared Application Contexts

Spring TestContext can cache `ApplicationContext` across test classes sharing the same configuration. This speeds up runs, yet shares singleton beans and resource lifecycles.

### 7.1. What Is Commonly Shared?

- Singleton service/repository beans.
- Mutable in-memory caches/registries.
- `Clock`, schedulers, executors, or listener containers.
- HTTP clients holding base URLs/connection pools.
- Mock beans and Mockito reset states.
- Datasources/Hikari connection pools.
- Beans wrapping `MockWebServer` or resource containers.

### 7.2. Context Cache Is Not an Ownership-Aware Fixture Cache

A Spring singleton bean can hold `lastTenantId` from Test A, which Test B mistakenly reads if the bean has mutable state. Singleton services should be stateless or manage state per request/DB; never use application beans as test data holders.

Broken example:

```java
@Component
class CurrentInvoiceCache {
    private UUID lastInvoiceId;

    void remember(UUID id) {
        lastInvoiceId = id;
    }

    UUID current() {
        return lastInvoiceId;
    }
}
```

If Test A calls `remember(A)` and Test B assumes `current()` is empty, B depends on context state. Fix by removing mutable global state, injecting scoped/request contexts matching semantics, or explicitly resetting if caching is legitimate behavior under test.

### 7.3. Use `@DirtiesContext` When a Context Is Truly Corrupted

`@DirtiesContext` instructs Spring to evict the context from cache and close it after the test/class according to the chosen mode. It helps when a test intentionally alters singleton config that cannot be safely reset or leaves the context unusable.

Do not add `@DirtiesContext` to every test just to mask state leaks:

- Incurs Spring context startup cost.
- Does not delete rows in a shared database container.
- Does not recall side effects sent to Kafka/HTTP/cloud.
- Does not guarantee manually spawned threads stopped if beans mismanage lifecycles.

Prefer resource ownership/cleanup; reserve `@DirtiesContext` for explicit context lifecycle needs.

### 7.4. Dynamic Properties and Container Lifecycles

If a cached Spring context holds a datasource/client configured with a container's mapped port, the container must live at least as long as that context is reused. Never stop a container in `@AfterEach` and let another class reuse a context pointing at the stale URL.

Safe choices include:

- Static/shared container with a lifecycle aligned to the context/suite.
- Separate context for a separate resource lifecycle.
- Testcontainers JDBC URLs or Spring Boot service connections per version/stack, with explicit ownership.

Never mix a method-scoped container with a singleton context cached across methods/classes without auditing lifecycles.

## 8. JVM Global State: System Properties, Timezone, Locale, and Static Fields

### 8.1. Restore System Properties in `finally`

```java
@Test
void readsCustomProviderEndpoint() {
    String key = "notification.provider.base-url";
    String previous = System.getProperty(key);
    try {
        System.setProperty(
                key, "http://localhost:18080");
        // Create dedicated context/client and verify config.
    } finally {
        if (previous == null) {
            System.clearProperty(key);
        } else {
            System.setProperty(key, previous);
        }
    }
}
```

This snippet illustrates property restoration; inside an already-initialized Spring context, changing a system property **does not necessarily** rebind `@Value`/configuration beans. You need a fresh context, `@DynamicPropertySource`, or test properties. Never assume changing a property after context caching updates an existing bean's endpoint.

### 8.2. Timezone/Locale Are Global State

If a test must alter the JVM timezone:

```java
TimeZone previous = TimeZone.getDefault();
try {
    TimeZone.setDefault(
            TimeZone.getTimeZone("UTC"));
    // Test code relying on JVM default timezone.
} finally {
    TimeZone.setDefault(previous);
}
```

Such tests must avoid running concurrently with tests reading the default timezone. Better yet, pass `ZoneId`/`Locale` explicitly into code. `TimeZone.setDefault` and `Locale.setDefault` affect the entire JVM, not just the test thread.

### 8.3. Static Mutable State and Caches

`static` variables typically survive across test methods/classes in the same JVM:

- Static tenant/authorization cache maps.
- Static counters in fake providers.
- Static mutable `Clock`.
- Static `ObjectMapper` augmented with extra test modules.
- Static registries holding handlers/metrics.

If tests touch static state, reset it inside a guaranteed lifecycle with concurrency protection—or better, instantiate separate objects. Never rely on a new classloader to reset state unless the harness genuinely creates fresh classloaders.

### 8.4. `ThreadLocal` and Security Context

`ThreadLocal`/`SecurityContextHolder` can retain a principal from an earlier request if an executor reuses threads and code omits cleanup. When testing async flows:

- Check whether the framework propagates context to worker threads.
- Use official wrappers/decorators if propagation is part of the contract.
- Clear context in `finally` after every task if your code owns it.
- Assert the current request's tenant/user, not just status 200.

Never pass `SecurityContext` via a static mutable variable; two concurrent requests will run under the wrong identity.

## 9. HTTP Fake Servers, Request Queues, and Ports Must Have Ownership

### 9.1. A Shared MockWebServer Can Cause Later Tests to Read Earlier Requests

```java
@BeforeAll
static void startServer() throws IOException {
    server = new MockWebServer();
    server.start();
}

@Test
void sendsCreateRequest() throws Exception {
    // enqueue response and assert request
}

@Test
void sendsUpdateRequest() throws Exception {
    // queue may still contain response/request state
}
```

Sharing a server across a class works if tests deliberately manage its queue and journal. Yet if one test enqueues responses without consuming requests, the next method can pop stale items. `getRequestCount()` is also a cumulative counter, not reset to 0 before each method.

### 9.2. Per-Method Server

When strong isolation is needed, start the server in `@BeforeEach` and shut it down in `@AfterEach`:

```java
class NotificationClientIT {
    MockWebServer server;
    NotificationHttpClient client;

    @BeforeEach
    void startServer() throws IOException {
        server = new MockWebServer();
        server.start();
        client = new NotificationHttpClient(
                RestClient.builder(),
                server.url("/").uri());
    }

    @AfterEach
    void stopServer() throws IOException {
        if (server != null) {
            server.shutdown();
        }
    }
}
```

This pattern fits tests without a cached Spring context holding the client bean across methods. If the client is injected from a singleton Spring bean, creating a new server after context startup will not update the client's base URL; align dynamic properties/context lifecycle or keep the server alive with the context.

### 9.3. Dynamic Ports, Never Hard-Coded Ports

Use `server.url("/")` or Testcontainers mapped ports. Never assume ports 8080/5432/9092 are free in CI, especially when multiple test classes/jobs run in parallel. Dynamic ports also prevent test processes from accidentally hitting another service listening on a fixed port locally.

### 9.4. HTTP Clients with Connection Pools Also Have Lifecycles

Spring `RestClient` often wraps an underlying request factory/transport. If the request factory owns connection pools/threads, close it according to its implementation lifecycle rather than leaking a new client per test. Conversely, a singleton client retaining connections to a shut-down server triggers connection refused in the next test.

### 9.5. Asserting Relative to a Baseline When Sharing a Server

If a server must live across multiple tests:

1. Record `requestCountBefore`.
2. Execute the test's exact operation.
3. Await/read the exact number of new requests.
4. Assert request IDs/keys belong to the test's fixture.
5. Drain the request queue in expected order.
6. Confirm zero in-flight tasks remain before the next method.

Baselines do not replace isolation when multiple tests hit the server concurrently. In that case, use separate servers, unique-key routing, or `@ResourceLock` for the shared resource.

## 10. Kafka, Consumer Groups, and Background Workers

### 10.1. A Shared Topic Does Not Mean Safe Shared Test Data

A Kafka topic can hold records from many tests; if a consumer group is shared, offsets are shared too. A test can:

- Read a record published by another test.
- Miss a record because the group offset moved past it.
- Receive duplicates from consumer restarts/redeliveries.
- Observe projections created by a prior test.
- Delete a topic or reset offsets while another test is using it.

**Isolate by identity:** use distinct event IDs/aggregate IDs/`testRunId`, filter projections by exact IDs, and use separate consumer groups when contracts/topologies allow. Never simply assert that a topic received one message.

### 10.2. Separate vs. Shared Topics/Groups

| Approach | When appropriate | Notes |
| --- | --- | --- |
| Topic per test | Needs maximum isolation, broker creates topics quickly | Topic cleanup, quotas, and creation latency. |
| Topic per class | Multiple tests verify one event contract | Still need distinct event IDs and offset handling. |
| Shared topic, separate group | Verifying multiple independent consumers receive events | Tests must filter by exact event IDs and avoid stale records. |
| Shared topic/group | Only when testing shared group/partition semantics | Never reset offsets or delete topics during parallel tests. |

Separate group IDs separate offsets, **not topic data**; a new consumer group can read old records if `auto.offset.reset=earliest`. Thus event IDs/test namespaces and clear readiness/offset policies are required.

### 10.3. Wait for Listeners to Finish Before Cleanup

Never clean up an invoice immediately after a publisher returns if a Kafka listener is still processing. Await the projection/processed-event marker by exact ID using bounded waiting; if the test must prove the listener stopped processing, stop the container/listener cleanly and await shutdown completion.

Do not merely call `listenerContainer.stop()` assuming the thread halted instantly; check your Spring Kafka version for callback/timeout APIs or wait for stopped state within a deadline.

### 10.4. Async Consumers Must Not Share Unsynchronized Mutable Fixture Lists

A test may add IDs to an `ArrayList` on the main thread while a listener callback reads/removes from it on a worker thread. `ArrayList` is not thread-safe. Instead:

- Avoid sharing collections; pass IDs via messages/DB.
- Use concurrent collections when genuinely required.
- Synchronize explicitly with latches/queues.
- Await worker completion before teardown.

Never use `ConcurrentHashMap` to mask a broken ownership model; you still must define who creates, who deletes, and when no workers remain on the resource.

### 10.5. Periodic Schedulers Can Wipe Fixtures Mid-Test

If a real `@Scheduled` job is active in the Spring context, it may claim/expire/clean up test-created rows. In worker-logic tests, disable schedulers via properties and invoke the worker directly; maintain a separate scheduler integration test if triggers must be verified. When testing a running scheduler in context, use separate namespaces/test data and controlled lifecycles rather than letting background schedules fire blindly.

## 11. Threads, Executors, and Async Tasks Must Be Terminated

### 11.1. Never Let Test-Spawned Threads Outlive the Test

```java
ExecutorService executor =
        Executors.newFixedThreadPool(2);
try {
    Future<?> task = executor.submit(
            () -> notificationWorker.runOne());
    task.get(10, TimeUnit.SECONDS);
} finally {
    executor.shutdownNow();
    if (!executor.awaitTermination(
            5, TimeUnit.SECONDS)) {
        throw new IllegalStateException(
                "Executor did not terminate");
    }
}
```

`shutdownNow()` sends interrupts to workers; it does not guarantee tasks blocked in JDBC/network I/O stop if drivers ignore interrupts. Enforce JDBC/HTTP timeouts, proper cancellation, and live-thread diagnostics.

### 11.2. Never Use the Common `ForkJoinPool` for Tasks with Test-Scoped Lifecycles

`CompletableFuture.runAsync(...)` without an executor defaults to the common pool. Tests cannot easily own or stop those tasks; tasks may keep running after the test finishes. Pass a dedicated executor:

```java
ExecutorService executor = Executors.newFixedThreadPool(2);
try {
    CompletableFuture<Void> result =
            CompletableFuture.runAsync(
                    () -> worker.runOne(), executor);
    result.get(10, TimeUnit.SECONDS);
} finally {
    executor.shutdownNow();
    if (!executor.awaitTermination(
            5, TimeUnit.SECONDS)) {
        throw new IllegalStateException(
                "Executor did not terminate");
    }
}
```

Managing `shutdown`/`awaitTermination` via `try/finally` works on Java 17+. On Java 19+, you can use matching executor/resource APIs if the project pins that version.

### 11.3. Async Callbacks Writing to the DB After Assertions

A broken pattern:

```java
service.startAsyncProcessing(invoiceId);
assertThat(readStatus(invoiceId)).isEqualTo("PENDING");
// Test returns; worker keeps going and updates to DONE later.
```

The next test may observe `DONE` and fail. If testing pending state before processing, gate the worker deliberately; after asserting, release the gate and wait for the task to stop before cleanup. If testing completion, await `DONE` and wait for callbacks to finish before teardown.

### 11.4. Test Timeouts Do Not Automatically Roll Back External Work

When `Future.get(10s)` times out, the task may still be running. Do not clean up DB rows or shut down containers before handling the task. Cancel/interrupt it, await bounded termination, and log worker state; if it refuses to stop, fail teardown and preserve diagnostics.

## 12. JUnit 5: Default Ordering, Random Ordering, and Parallel Execution

### 12.1. Never Write Tests That Depend on Method Order

Wrong:

```java
@TestMethodOrder(MethodOrderer.OrderAnnotation.class)
class InvoiceWorkflowIT {
    @Test
    @Order(1)
    void createsInvoice() {
        // Inserts invoice INV-1
    }

    @Test
    @Order(2)
    void issuesPreviouslyCreatedInvoice() {
        // Assumes first test ran and left INV-1
    }
}
```

These two tests are actually **one workflow scenario** split into two methods. The second fails alone and fails in reversed order.

Solution: merge the workflow into one test if the steps belong to one scenario, or let each test create its own independent fixture:

```java
@Test
void issuesAnOpenInvoice() {
    UUID invoiceId = fixtures.openInvoice();
    invoiceService.issue(invoiceId);
    assertThat(readStatus(invoiceId)).isEqualTo("ISSUED");
}
```

### 12.2. Enable Random Order to Catch Order Dependencies

JUnit Jupiter provides random orderers for methods and classes, configurable in `junit-platform.properties`:

```properties
junit.jupiter.testmethod.order.default = org.junit.jupiter.api.MethodOrderer$Random
junit.jupiter.testclass.order.default = org.junit.jupiter.api.ClassOrderer$Random
junit.jupiter.execution.order.random.seed = 20261212
```

Exact property names/behavior depend on your project's JUnit Platform/Jupiter version; verify against docs for the pinned version. A fixed seed replays the ordering in the same environment/version, though it does not guarantee identical thread scheduling or external timing. To explore multiple orderings, run with **multiple seeds** in a dedicated pipeline and save failing seeds.

You do not have to enable random ordering suite-wide on day one if legacy tests carry heavy state dependencies and diagnostics are unready. Start with a package/class, fix dependencies, and expand.

### 12.3. Deliberate Parallel Execution

JUnit Jupiter does not necessarily run methods/classes in parallel by default. When enabled, configuration may look like:

```properties
junit.jupiter.execution.parallel.enabled = true
junit.jupiter.execution.parallel.mode.default = concurrent
junit.jupiter.execution.parallel.mode.classes.default = concurrent
junit.jupiter.execution.parallel.config.strategy = fixed
junit.jupiter.execution.parallel.config.fixed.parallelism = 4
junit.jupiter.execution.parallel.config.fixed.max-pool-size = 8
```

This is illustrative; tune parallelism to CPU, Docker capacity, DB pools, brokers, and real resources. If 4 test classes each boot heavy Kafka/PostgreSQL containers, raising parallelism can slow CI down via resource contention.

### 12.4. Enable Concurrency Only When Resource Ownership Is Clear

A test class with a static `MockWebServer`, mutable fixture list, or database `TRUNCATE` should not run concurrently blindly. Before enabling:

1. Each test owns distinct IDs/namespaces.
2. Global mutable state is absent or access is serialized.
3. Container/context/server lifecycles last long enough.
4. Executor/listener tasks are cleanly stopped.
5. DB pool has enough connections for concurrent transactions.
6. No shared table/schema-wide cleanup occurs.

`@Execution(CONCURRENT)` only permits JUnit to run tests concurrently; it does not make code thread-safe.

### 12.5. `@ResourceLock` for Unisolatable Global Resources

If a test must mutate JVM system properties or timezone, coordinate tests via a resource lock:

```java
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;

@ResourceLock(
        value = "JVM_DEFAULT_TIMEZONE",
        mode = ResourceAccessMode.READ_WRITE)
class DefaultTimezoneIntegrationIT {
    // Tests mutate TimeZone.getDefault() inside try/finally.
}
```

Other tests must declare the same `JVM_DEFAULT_TIMEZONE` key to participate in the lock. `@ResourceLock` protects only tests recognized by JUnit using the same lock name; it does not lock background production code outside JUnit or other processes. Prefer eliminating global mutations over relying on locks.

### 12.6. `@Isolated` for Classes Requiring Solo Execution in JUnit

JUnit Jupiter provides `@Isolated` to keep a class from running in parallel with other tests in the same test plan (depending on Jupiter version). Useful for legacy tests mutating hard-to-control globals. It is a quarantine tool—it does not replace cleanup or isolate databases/cloud resources from other processes/CI jobs.

### 12.7. Never Use `@TestMethodOrder` to "Fix" Hidden Dependencies

Adding `@Order(1..N)` may turn the suite green while leaving the dependency intact. Use ordering only when order is **part of the behavior under test inside a single scenario**; independent test methods must establish their own preconditions.

### 12.8. Repeat Failing Class/Suite Runs with Recorded Seeds

When random ordering fails, record:

```text
JUnit version: <pinned version>
Random order seed: 20261212
Test class/method: InvoiceWorkflowIT.issuesAnOpenInvoice
Previous executed test: <reported method>
Fixture IDs: <test-owned IDs>
Container versions: PostgreSQL/Kafka tags
Failure: <root cause, not only assertion line>
```

After replaying and fixing, add an independent regression test and keep randomization running in CI/nightly builds to catch new dependencies. Never discard the seed or alter ordering just to make the suite pass.

## 13. Resource Locks in JUnit: Locking the Exact Shared Resource

### 13.1. Use the Same Key Across All Tests Touching a Global Resource

Example of a test mutating the default timezone:

```java
@ResourceLock(
        value = "JVM_DEFAULT_TIMEZONE",
        mode = ResourceAccessMode.READ_WRITE)
@Test
void formatsTimestampInUtc() {
    TimeZone previous = TimeZone.getDefault();
    try {
        TimeZone.setDefault(TimeZone.getTimeZone("UTC"));
        // Assertions relying on JVM default timezone.
    } finally {
        TimeZone.setDefault(previous);
    }
}
```

Another test that **only reads** the timezone should also declare the same resource key with an appropriate mode (e.g., `READ`) if running under the same JUnit engine and needing protection from mid-execution `WRITE` mutations. Resource lock coordination works only when all participating tests use the exact same key; naming the same resource differently provides zero mutual exclusion.

### 13.2. Locking Shared Files or Servers

```java
@ResourceLock(
        value = "SHARED_LEGACY_EXPORT_DIRECTORY",
        mode = ResourceAccessMode.READ_WRITE)
class LegacyExportIntegrationIT {
    // Tests share a fixed legacy directory.
}
```

This is a containment measure while migrating away from a fixed directory. Long-term, give each test its own path to eliminate serialization. `@ResourceLock` does not block another process or CI job writing to the same directory.

### 13.3. `@Isolated` Is Not a Database Isolation Tool

```java
@Isolated
class ChangesGlobalRuntimeConfigurationIT {
    // Test alters system properties, timezone, or a global registry.
}
```

`@Isolated` requests that the class not run concurrently with other tests in the same JUnit test plan per Jupiter version semantics. It **does not**:

- Create a separate database/container.
- Clear old test data.
- Stop another Kafka consumer process from writing to the DB.
- Terminate test-spawned threads.
- Isolate resources across JVM/CI workers.

### 13.4. Do Not Lock the Entire Suite When Only One Resource Needs Locking

If one test alters the JVM timezone, lock `JVM_DEFAULT_TIMEZONE`; do not set the whole suite to `SAME_THREAD` merely to avoid one global mutation. Only if numerous unisolatable globals exist should serialization serve as a temporary bridge while refactoring ownership.

## 14. Organizing Fixtures and Cleanup with JUnit Lifecycles/Extensions

### 14.1. `@BeforeEach`/`@AfterEach` for Per-Method Fixtures

```java
class InvoiceServiceIT {
    @Autowired JdbcTemplate jdbc;

    UUID tenantId;
    UUID invoiceId;

    @BeforeEach
    void arrange() {
        tenantId = UUID.randomUUID();
        invoiceId = UUID.randomUUID();
        jdbc.update("""
                INSERT INTO invoices(id, tenant_id, status)
                VALUES (?, ?, 'OPEN')
                """, invoiceId, tenantId);
    }

    @AfterEach
    void cleanup() {
        jdbc.update(
                "DELETE FROM invoice_outbox WHERE invoice_id = ?",
                invoiceId);
        jdbc.update(
                "DELETE FROM invoices WHERE id = ?",
                invoiceId);
    }

    @Test
    void issuesOnlyItsOwnInvoice() {
        // Act + assert using current method's invoiceId.
    }
}
```

Jupiter executes `@BeforeEach`/`@AfterEach` per test method, though under concurrent methods in the same class, instance/lifecycle and field sharing depend on `@TestInstance` configuration. JUnit Jupiter defaults to `PER_METHOD`; switching to `PER_CLASS` shares instance fields across methods and requires synchronization. Never switch to `PER_CLASS` just to save object allocations at the expense of thread safety.

### 14.2. Cleanup Must Run Even When Assertions Fail

`@AfterEach` executes after method failures in standard JUnit lifecycles, yet if setup fails mid-way, teardown must handle partially created fixtures. Record IDs immediately upon creation; make cleanup safe when an ID is null or a row was already deleted.

Example:

```java
UUID invoiceId;

@BeforeEach
void create() {
    invoiceId = UUID.randomUUID();
    jdbc.update("INSERT INTO invoices(id, status) VALUES (?, 'OPEN')",
            invoiceId);
}

@AfterEach
void remove() {
    if (invoiceId != null) {
        jdbc.update(
                "DELETE FROM invoices WHERE id = ?",
                invoiceId);
    }
}
```

In real schemas with foreign keys/outbox rows, cleanup must delete children in order or use a fixture owner aware of the dependency graph. Never `catch` and swallow cleanup errors; cleanup failures often signal resource leaks or broken ownership.

### 14.3. Use a JUnit Extension When Many Tests Share Lifecycle Rules

An extension can allocate a `testRunId`, temp directory, or resource owner per method and clean up in `AfterEachCallback`. Benefits:

- Avoids duplicated setup/teardown boilerplate.
- Centralizes ownership and failure handling.
- Simplifies attaching diagnostics when cleanup fails.

However, an extension **must not** wrap the whole test in a single database transaction if the test requires commit visibility in worker threads. It should manage resources strictly per the designed lifecycle.

### 14.4. Test Fixture Builders Must Not Hold State from Other Tests

A fixture builder should be stateless or per-test:

```java
final class InvoiceFixtureBuilder {
    private final JdbcTemplate jdbc;

    InvoiceFixtureBuilder(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    InvoiceFixture openInvoice(UUID tenantId) {
        UUID id = UUID.randomUUID();
        jdbc.update("""
                INSERT INTO invoices(id, tenant_id, status)
                VALUES (?, ?, 'OPEN')
                """, id, tenantId);
        return new InvoiceFixture(tenantId, id, "it-" + id);
    }
}
```

Never store a static `lastCreatedInvoice` inside the builder for later tests to retrieve. Return an explicit fixture object so the test caller owns the ID.

## 15. Database Isolation When Running Multiple Tests Concurrently

### 15.1. One Database with Separate IDs Is Necessary, Not Always Sufficient

Two tests with distinct IDs can still collide via:

- Queries missing tenant/filter IDs.
- Unique constraints on a fixed business field.
- Shared aggregates/sequences/advisory locks.
- Global table wipes or `TRUNCATE`.
- Triggers/functions updating shared summary tables.
- Background jobs scanning all pending rows.
- Database-level configs or shared schema migrations.

If a worker claims "all pending jobs," it can pick up another test's job even with distinct job IDs. Then you need separate schemas/databases/queue partitions or a contract-appropriate workload filter; never alter production queries solely to filter by test IDs unless that reflects product behavior.

### 15.2. Dedicated Schema per Test Class/Run

In PostgreSQL you can allocate a dedicated schema, run migrations into it, and configure connection `search_path`/datasources accordingly. This avoids table name collisions, provided you ensure:

- All connections in the pool use the same schema.
- Flyway/Liquibase creates its history table in that schema.
- Spring contexts do not reuse a datasource pointing at an old schema.
- Schema cleanup runs only after no workers/connections remain active.

A dedicated schema does not isolate Kafka topics, HTTP fakes, filesystems, or external cloud resources.

### 15.3. Never `TRUNCATE` Shared Tables in a Parallel Suite

One test running `TRUNCATE invoices CASCADE` can wipe rows another test is reading or updating. Clean up by owned IDs, or use dedicated schemas/databases. Wiping an entire table is safe only when the database belongs exclusively to that test with zero concurrent tests or async workers.

### 15.4. Transaction Rollback Does Not Replace Fixture Ownership

Test transaction rollback cleans up writes inside that transaction, yet:

- Does not roll back commits from worker threads/`REQUIRES_NEW`.
- Does not roll back HTTP/Kafka/cloud side effects.
- Does not undo sequence increments.
- Does not stop background workers from reading/claiming committed data.
- Does not remove data created by other tests.

To verify cross-thread commits, let the production service commit genuinely and clean up by IDs; never mask transaction boundaries with test rollback.

### 15.5. Database Advisory Locks Are Also Shared Resources

If the application uses PostgreSQL advisory locks to coordinate workers, tests can contend on the same lock key despite different fixture IDs. Transaction-scoped locks release when the transaction ends; session-scoped locks follow connection lifetimes. On test failure, verify transactions/connections closed without returning held session locks to the pool. Never blindly reset all advisory locks on a shared DB.

## 16. Parallel Execution and Connection Pools

### 16.1. Test Thread Count Must Fit the DB Pool

Suppose JUnit runs 4 tests concurrently, each needing two overlapping transactions for a concurrency check. With Hikari `maximumPoolSize=4`, workers queue for connections; barriers can time out before both transactions reach the checkpoint.

Budgeting:

```text
JUnit parallelism: 4 test methods
DB connections per method at peak: 2
Other context/admin usage: 1-2
Pool maximum: choose above expected peak with headroom
```

This illustrates capacity planning, not a prescription for a fixed pool size. Measure active/idle/pending connections and account for DB Testcontainer limits. Too many parallel tests can overload the database container with CPU/IO contention and lengthen the entire suite.

### 16.2. Tests Must Not Accidentally Serialize Themselves

A concurrency test spawns two threads against a Hikari pool size of 1. Worker A acquires the connection and waits at a latch; worker B cannot acquire a connection and never reaches the latch. The test times out due to the harness, not a DB lock.

Add a `pg_backend_pid()` sanity check or size the pool sufficiently to confirm transactions use distinct sessions when testing concurrency.

### 16.3. Restrict Parallelism on Shared Singleton State

If a test class holds:

- A shared `MockWebServer` queue.
- A mutable `ArrayList` tracking fixture IDs.
- An advanceable `Clock`.
- A singleton fake provider with counters/resets.
- `@TestInstance(PER_CLASS)` mutable fields.

then supply separate instances, concurrent structures with explicit ownership, or JUnit resource locks/serialization. `synchronized` on a test helper may serialize threads within a JVM yet offers zero protection across processes; pick the right lock scope.

### 16.4. Never Mistake Throughput for Independence

A suite running faster in parallel does not mean tests are more independent. Passing sequentially yet failing in parallel is a signal to investigate, not a reason to permanently turn off parallel mode to hide bugs. You may keep certain classes serialized due to irreplaceable globals, provided you document the reason and scope.

## 17. Filesystem, Temporary Directories, and Cloud Resources

### 17.1. Use a Dedicated Temp Directory per Test

Jupiter provides `@TempDir`:

```java
import org.junit.jupiter.api.io.TempDir;
import java.nio.file.Path;

class FileStorageIT {
    @TempDir
    Path temporaryDirectory;

    @Test
    void writesFileInsideItsOwnDirectory() throws Exception {
        Path file = temporaryDirectory.resolve("invoice.json");
        Files.writeString(file, "{\"status\":\"OPEN\"}");
        assertThat(Files.readString(file))
                .contains("\"OPEN\"");
    }
}
```

`@TempDir` creates a JUnit-managed directory cleaned per lifecycle; if tests leave open file handles or active async uploads, close/await them before cleanup. Never write to a fixed `target/test-output/invoice.json` across tests.

### 17.2. Fixed Filenames and Current Working Directory

A test writing `./export.csv` can overwrite files from other tests or files in the CI agent's working directory. Use `@TempDir`, absolute paths from fixtures, and assert files reside under the owned directory. Never assume the current working directory is always the module root.

### 17.3. Ports and Socket Resources

Never hard-code local ports. Bind servers to port 0 or use helper/container mapped ports; read the actual bound port after startup. Afterward, shut down servers/sockets and await worker termination before reuse.

### 17.4. Object Storage: Dedicated Buckets/Prefixes

For MinIO/S3-compatible tests:

- Dedicated bucket per suite or unique prefix per test.
- Object keys containing test-owned invoice/event IDs.
- Cleanup deletes only the test-created prefix.
- Await async multipart/upload completion before cleanup.
- Never delete an entire bucket while other tests are running.
- Never assume `ListObjects` returns a stable order unless guaranteed by the API; sort by key when order is not part of the contract.

Unique buckets/prefixes isolate data, yet endpoint/credential/client beans still need lifecycles aligned with the Spring context.

### 17.5. Cloud Sandboxes Must Not Share Fixed Resource Keys

For provider-specific contract tests, create test-run namespaces, scope IAM principals/quotas, and clean up. When cleanup fails, log masked resource identifiers and back them with TTL/garbage collection; never let a test delete another pipeline's bucket/prefix.

## 18. Test Context, Profiles, and Environment Configuration

### 18.1. Test Profiles Do Not Automatically Isolate Data

`application-test.yml` can select PostgreSQL Testcontainers, fake providers, and disable schedulers. Yet two tests sharing that profile can still share databases/contexts/queues. Profiles are **configuration**, not data isolation.

### 18.2. Dynamic Properties Must Align with Resource Lifecycles

`@DynamicPropertySource` reads container URLs/ports when the Spring context starts. If a container stops and restarts on a different port while the context stays cached, existing beans retain stale endpoints. Match container scope to context scope or create a fresh context when endpoints change.

### 18.3. Never Mutate the Environment After Context Binding

Changing `System.setProperty` after Spring context initialization does not necessarily update `@ConfigurationProperties`/`@Value` beans. Register dynamic properties prior to context startup, use test property sources, or create separate contexts. Restoring system properties remains mandatory because other contexts may read them later.

### 18.4. Test Context Caching and `@DirtiesContext`

Spring caches contexts by merged configuration. `@DirtiesContext` closes and recreates the context, yet never deletes data inside static/shared containers. If one class stops a container while the context stays cached, failures appear in later classes. Audit **both lifecycles**: the Spring context and Testcontainers resources.

### 18.5. Profiles/Config Must Be Explicit When Running Isolated Tests

A test may pass inside the suite because the build task or suite environment passes a profile/property, yet fail alone because that property is missing when launched directly. Declare essential properties in test configs/annotations or managed build tasks rather than relying on undeclared shell state.

## 19. Workflow for Isolated, Full-Suite, and Reversed-Order Execution

### 19.1. Start from a Single Test Method

When a test fails in CI:

1. Run that method alone under the same JDK, profile, and dependency versions.
2. Preserve input/fixture IDs and seeds if present.
3. Verify it creates every row/resource it requires.
4. Confirm teardown does not rely on an earlier test.
5. If it still fails, debug the method's logic, harness, or environment.

Never tweak fixtures or expected values between isolated and suite runs right away; changing multiple variables breaks comparison.

### 19.2. Run the Full Class, Then the Package/Suite

If the isolated method passes:

- Run the full class under normal config to catch shared fields/lifecycles.
- Run the package/module suite to catch Spring context caching, static state, and shared resources.
- Compare logs of the failing test with the preceding test, without blindly blaming only the immediate predecessor.
- Search for any test sharing business keys, table cleanups, topics/groups, system properties, file paths, ports, or singleton beans.

**An earlier test seeding state** can be the culprit; equally, a later test can surface residue left far earlier by a background worker.

### 19.3. Reversed/Randomized Order Runs

When order causes failures:

1. Record the failing seed/order.
2. Replay with that exact seed and JUnit version to reproduce.
3. Find which test creates/modifies the state read by the current test.
4. Replace the dependency with independent fixture setup or dedicated resource scope.
5. Re-run the method alone, the class, the suite, and randomized orders.
6. Keep an independent regression test and store the failing seed in CI artifacts.

Never "fix" by adding `@Order` to force the dependent test after the seeding test. That only entrenches the hidden dependency.

### 19.4. Run in Parallel Only After Sequential Independence Is Proven

Random order and parallel execution catch two distinct classes of bugs:

- Random order catches dependencies on **sequence**.
- Parallel execution catches races in **time overlap/shared resources**.

A suite passing random order can still fail in parallel due to a non-thread-safe static counter; a suite passing in parallel under fixed order can still rely on an earlier test's data. Run both when CI goals demand it.

### 19.5. Repeat Runs When Suspecting Flakiness

Repeating a test/class exposes late async writes, timing bugs, and state contamination. On failure:

- Preserve the first failure.
- Record seed, order, resource IDs, environment, and thread/worker state.
- Never ignore a failure simply because a subsequent run passed.
- Reproduce races using barriers/latches or fault injection where possible.
- Use repeated runs to verify stability only after applying a real fix.

Repeated runs do not substitute for a sound test oracle; mocking the wrong boundary 100 times still tests the wrong boundary.

## 20. JUnit Order Randomization: Seeds Are for Replay, Not Hiding Bugs

### 20.1. Configure Random Ordering per Pinned Version

Example in `junit-platform.properties`:

```properties
junit.jupiter.testmethod.order.default = org.junit.jupiter.api.MethodOrderer$Random
junit.jupiter.testclass.order.default = org.junit.jupiter.api.ClassOrderer$Random
junit.jupiter.execution.order.random.seed = 20261212
```

If the project configures orderers via custom annotations or another test engine, verify the settings actually take effect. A properties file on the wrong classpath can silently leave default ordering active.

### 20.2. Fixed Seeds Aid Replay; Multiple Seeds Aid Discovery

A fixed seed replays JUnit's chosen order in the matching environment. To explore permutations:

```text
CI PR:
  run suite with configured seed A
Nightly:
  run suite with seed B
  run suite with seed C
  run suite with seed D
On failure:
  store seed + ordered test identifiers + JUnit version
```

You do not need thousands of permutations on every PR. Choose seed counts by suite cost and risk. When replaying, match test discovery/classpath/JUnit version, since changing the test set or engine alters the sequence.

### 20.3. Random Input Seeds Differ from Random Order Seeds

Property-based tests have their own generator seeds; JUnit random ordering has an orderer seed. Record them separately:

```text
orderSeed = 20261212
dataSeed  = 0x5EED2026
testRunId = <unique CI run UUID>
```

`orderSeed` replays test ordering; `dataSeed` replays generated inputs; `testRunId` separates resources. Never merge them into one number and lose track of what needs replaying.

### 20.4. Random Ordering Does Not Reorder Steps Inside One Workflow Test

If a test method executes three API calls sequentially, JUnit random ordering does not shuffle those three steps. To test event/action permutations within a workflow, write dedicated tests/property cases or drive the sequence explicitly inside an intentional scenario.

## 21. Diagnosing Hidden Dependencies from Real Symptoms

| Symptom | Likely shared source | How to verify |
| --- | --- | --- |
| Duplicate key only in suite | Fixed fixture ID/business key | Find all inserts using that key; allocate unique IDs. |
| Query returns more rows than expected | Query omits tenant/test ID or incomplete cleanup | Query by fixture ID and audit data ownership. |
| Passes alone, fails when reordered | Earlier test seeds/caches/sets properties | Replay order seed; inspect prior test and state diff. |
| Passes sequentially, fails in parallel | Mutable singleton, shared queue, `TRUNCATE`, connection pool | Thread dumps, resource keys, DB sessions, request journal. |
| Test gets another test's HTTP response | Shared `MockWebServer` response queue | Server per method or baseline/unique request IDs. |
| Kafka consumer reads old events | Shared group/offset/topic | Event IDs, group offsets, `auto.offset.reset`. |
| Later test hits shut-down endpoint | Spring context cache + container lifecycle mismatch | Context cache key, mapped port, container state. |
| Timezone test fails after another test | Global `TimeZone`/`Locale`/system property | Log previous value, restore, `ResourceLock`, or eliminate mutation. |
| Test fails after method already passed | Live async worker/late write | Thread dump, task future, consumer/listener lifecycle. |
| Fails only in CI | Different port/TZ/locale/CPU/Docker resources | Environment metadata, explicit config, readiness checks. |
| Green suite yet tests skipped | Build/test discovery/filters | JUnit XML, test counts, task/tag config. |
| Cleanup wipes another test's data | Global `DELETE`/`TRUNCATE` | SQL logs, schema/tenant scope, cleanup owner. |
| Re-running same seed fails to reproduce | Unrecorded external state/version/timing | Dependency versions, external IDs, request/event traces, test order. |

### 21.1. Capturing Useful Diagnostic Snapshots on Failure

```text
Test: InvoiceWorkflowIT.issuesAnOpenInvoice
Execution mode: sequential / concurrent
JUnit order seed: <seed>
Previous test: <class.method>
Test run ID: <uuid>
Tenant/invoice IDs: <owned identifiers>
Spring context: <configuration/profile identity>
PostgreSQL: <image/version/schema>
Kafka topic/group/offset: <test-owned metadata>
HTTP server: <mapped port/request baseline>
Async tasks: <running/completed/cancelled>
Failure: <root exception + assertion>
Cleanup: <resources deleted or remaining>
```

This is a diagnostic template, not output from a specific run. Mask IDs if data is not synthetic; never log credentials, access tokens, or PII.

### 21.2. Taking Thread Dumps When Tests Hang

When a suite stalls, thread dumps reveal:

- Test threads blocked in `Future.get`.
- Worker threads waiting for Hikari connections.
- Kafka listeners blocked inside callbacks.
- Threads waiting on static-resource monitors/locks.
- HTTP clients waiting indefinitely for responses without timeouts.

Thread dumps distinguish JVM deadlocks, pool starvation, and external waits; they do not by themselves prove a database deadlock. Combine them with PostgreSQL `pg_stat_activity`/`pg_locks`, Hikari metrics, and broker consumer lag when needed.

## 22. Anti-Patterns Producing False-Green Suites

1. **Test B reads a row created by Test A.** Isolated or reversed runs expose the dependency.
2. **Suite-wide fixed IDs/business keys.** Unique constraint and dedupe collisions.
3. **Queries omitting tenant/fixture ID filters.** Read state left by other tests.
4. **Cleaning up with `TRUNCATE` on a shared database.** Deletes fixtures in active use by other tests.
5. **Wrapping every integration test in `@Transactional`.** Hides commit visibility and worker-thread behavior.
6. **Using `@Order` to make the suite green.** Preserves order dependencies.
7. **Disabling random order because one test failed.** Removes hidden-state detection.
8. **Permanently disabling parallelism on races.** Leaves shared resources/bugs uninvestigated.
9. **Putting `@DirtiesContext` on every test.** Inflates runtime without clearing DB/Kafka/cloud state.
10. **Stopping a Testcontainer per method while Spring keeps the bean cached.** Bean points to stale endpoints.
11. **Using a static mutable fixture builder.** Leaks state across methods.
12. **Mutating `TimeZone`/system properties without restoration.** Global JVM state breaks later tests.
13. **Sharing a `MockWebServer` queue without consuming requests.** Later tests read wrong responses.
14. **Sharing a consumer group and resetting offsets between tests.** Tests steal or miss each other's events.
15. **Failing to stop executors/listeners/background jobs.** Late writes corrupt subsequent tests.
16. **Using the common pool without task lifecycle management.** Tasks outlive tests.
17. **Cleaning fixtures before workers finish.** Triggers FK errors and late updates.
18. **Hard-coding ports/paths/filenames.** CI collisions.
19. **Assuming sequences start at 1.** Fails after prior inserts.
20. **Fixed random seed paired with fixed resource IDs.** Replays inputs without isolating state.
21. **Running tests only in isolation and declaring the suite sound.** Misses cross-test dependencies.
22. **Running the suite only sequentially.** Misses overlap races.
23. **Running parallel only in a fixed order.** Misses sequence dependencies.
24. **Asserting global counts instead of exact IDs.** Old rows yield false passes.
25. **Swallowing cleanup exceptions.** Resources leak silently.
26. **Using JUnit retries to turn red runs green.** Masks flakiness.
27. **Using `@ResourceLock` with mismatched keys across tests.** Zero real coordination.
28. **Using `@Isolated` assuming external processes are locked.** Scope is strictly the JUnit test plan.
29. **Using mutable singleton `Clock`/caches in parallel tests.** Tests overwrite each other's state.
30. **Green build with zero integration tests executed.** Zero proof the suite ran.

## 23. Practice Scenarios and Guided Solutions

### Scenario A — Test B Passes Only After Test A

Test A creates invoice `INV-100`; Test B issues that invoice without creating its own fixture.

**Solution guide:** merge into one workflow if it is a single scenario, or let Test B create its own invoice. Run B alone and in reversed order to confirm the dependency is gone.

### Scenario B — Full Suite Fails with Duplicate Email

Multiple tests insert `user@example.test`; each passes alone.

**Solution guide:** generate a distinct email/test identity per test or namespace by `testRunId`. Assert using IDs returned by the fixture instead of suite-wide constants.

### Scenario C — Fails Only in Parallel

Two methods share a static `MockWebServer` and enqueue different responses; one test receives the other's response.

**Solution guide:** dedicated server per method or serialize the resource with matching `@ResourceLock`. Better yet, use request routing with correlation IDs and clear lifecycles; inspect request journals and confirm zero in-flight tasks.

### Scenario D — Later Test Finds Its Data Deleted by Cleanup

Test A runs `TRUNCATE invoices`; Test B is waiting to read the invoice B itself created.

**Solution guide:** clean up strictly by owned IDs or use dedicated databases/schemas. Never globally truncate shared resources.

### Scenario E — Spring Bean Still Calls Old Port

A test class stops `MockWebServer` in `@AfterEach`; the cached Spring context holds a singleton client pointing to that port.

**Solution guide:** align server lifetime with context lifetime, or create separate contexts/clients per lifecycle. Never try to update a bound bean's endpoint via system properties post-startup.

### Scenario F — Random Order Fails While Fixed Order Passes

Test B relies on a static cache populated by Test A.

**Solution guide:** eliminate the shared mutable cache or reset by ownership; B must establish its own preconditions. Save the failing seed as regression evidence.

### Scenario G — Kafka Test Reads Stale Events

A consumer group is reused from prior tests with offsets reset to earliest.

**Solution guide:** appropriate group/topic namespaces, distinct event IDs, projection filters by exact ID, and awaiting listener completion before cleanup.

### Scenario H — Async Worker Updates DB After Test Ends

A test submits `runAsync` on the common pool, asserts pending, and returns. The worker finishes later and updates the DB.

**Solution guide:** test-owned executor, bounded `Future`, a gate if testing intermediate pending state, releasing and awaiting the worker before teardown. Never let background tasks outlive the test.

### Scenario I — `@Transactional` Test Row Invisible to Worker

A fixture is inserted in an uncommitted test transaction; the worker uses a separate connection.

**Solution guide:** commit fixtures before starting the worker, avoid wrapping cross-thread tests in an outer transaction, and query committed state after futures complete.

### Scenario J — Fixed Random-Order Seed Still Exhibits Flakiness

A test fixes JUnit's order seed, yet thread scheduling, Kafka delivery, and UUID/resource states still vary.

**Solution guide:** record order seed, data seed, and `testRunId` separately; use latches/await, unique IDs, resource isolation, and fault injection. Order seeds replay test order, not every source of nondeterminism.

### Scenario K — `@DirtiesContext` Fails to Fix Duplicate DB Rows

A fresh Spring context starts, yet the static PostgreSQL container still holds rows from the prior test.

**Solution guide:** clean up DB fixtures by IDs or use separate schemas/databases; `@DirtiesContext` manages only the Spring context cache.

### Scenario L — Timezone Mutation Breaks Another Test

A test sets the default timezone to UTC and fails an assertion before restoring it.

**Solution guide:** restore inside `finally`, pass explicit timezones where possible, and share one `@ResourceLock` key across tests accessing the global timezone. Never let uncoordinated global mutations run in parallel.

### Scenario M — Suite Passes Sequentially Yet Fails in Parallel on Pool Exhaustion

Each test needs two DB connections; high parallelism exhausts the Hikari pool.

**Solution guide:** measure active/pending pool connections, compute peak connections, lower parallelism or tune the pool on evidence. Distinguish pool timeouts from PostgreSQL deadlocks; never merely inflate test timeouts.

### Scenario N — Passes Alone, Fails in Suite Due to Sequence

An assertion checks `id=1`, yet earlier tests consumed sequence numbers.

**Solution guide:** drop sequence assumptions and use returned IDs; if a contract demands a specific ID, supply it explicitly in schema/tests.

### Scenario O — Export Tests Overwrite Each Other's Files

All tests write `./export.csv` in a shared working directory.

**Solution guide:** use `@TempDir` or test-namespaced paths; close file handles and await async exports before cleanup.

### Scenario P — Passes in Suite Yet Fails Alone Due to Missing Profile

The suite launcher sets profile `integration`, whereas running alone in the IDE skips it so clients target defaults.

**Solution guide:** declare test profiles/properties explicitly in test config or managed runners; document required configuration instead of hiding dependencies in shell state.

### Scenario Q — Test Ordering "Fixed" with `@Order`

The team forces a seeding test to run before a consumer test so the suite stays green.

**Solution guide:** if it is one workflow, merge into one test; if two independent tests, make the consumer test create its own event/fixture. Re-run with random order to verify.

### Scenario R — Async Test Awaits Consumer While Cleanup Deletes Event

The test deletes the outbox row right after the publisher emits the message, before the consumer commits its projection.

**Solution guide:** await the processed marker/projection by event ID, or stop the consumer cleanly by lifecycle before cleanup. Never delete shared outbox rows/topics during parallel tests.

### Comprehensive Practice: Finding and Removing Hidden Dependencies

1. Pick an integration test that currently passes when run alone.
2. Inventory every resource it touches: DB tables, IDs, context beans, HTTP servers, Kafka topics/groups, files, system properties, and async tasks.
3. Run the method alone, the whole class, and the package/suite; record outcomes and environment.
4. Enable random method/class order with a replayable seed; log test order on failure.
5. Enable small-scale parallelism once fixture/resource ownership is clear.
6. On failure, classify as data collision, global state, context lifecycle, background work, pool contention, or external resource.
7. Allocate unique fixture IDs, enforce owner-based cleanup, and stop workers.
8. Add a regression assertion proving the test needs no state from other tests.
9. Re-run the method alone, normal suite, random order across multiple seeds, and parallel mode.
10. Save diagnostics; confirm zero skipped tests and zero cleanup/resource leaks.

For each step, record **Given – When – Then**, owned resources, test execution mode, expected committed state, seed/order, deadlines, and failure evidence. The goal is not forcing every test to run simultaneously at all costs; it is making tests genuinely independent and managing shared resources transparently.

## 24. Checklist Before Concluding a Suite Has No Hidden Dependencies

- [ ] Test methods can run alone without relying on other tests to seed data.
- [ ] Each test creates its own fixtures and tracks the generated IDs/business keys.
- [ ] No suite-wide fixed emails, invoice IDs, event IDs, or idempotency keys.
- [ ] Random input seeds are tracked separately from `testRunId`/resource namespaces.
- [ ] Assertions filter by exact IDs/tenant/version rather than global counts.
- [ ] Cleanup deletes only test-owned rows/resources; never truncates shared tables.
- [ ] Fixtures commit before worker threads/HTTP servers/Kafka consumers read them.
- [ ] Test transaction topology matches the boundary under test; outer rollbacks do not hide commits.
- [ ] Testcontainers container scopes align with Spring context lifecycles.
- [ ] Database/schema/sequence state is never assumed clean between test methods.
- [ ] Spring singleton beans hold no mutable per-test state.
- [ ] `@DirtiesContext` is used only when the context lifecycle truly requires a reset; never to mask DB/Kafka state.
- [ ] Dynamic properties/endpoints register before context startup and containers outlive reuse.
- [ ] System properties, `TimeZone`, `Locale`, static registries, and `ThreadLocal` are restored/cleared.
- [ ] Unisolatable global resources share an exact `@ResourceLock` key or `@Isolated` with appropriate scope.
- [ ] `@TestInstance(PER_CLASS)` never shares mutable fields across concurrent methods without synchronization.
- [ ] MockWebServer/WireMock request queues, counters, and response queues have clear ownership/baselines.
- [ ] Kafka topics/groups/offsets/event IDs are isolated; consumers never read stale events from other tests.
- [ ] Schedulers/background workers/listeners/executors stop or complete before cleanup.
- [ ] Common pool is never used for tasks needing lifecycle ownership without proper management.
- [ ] Futures/latches/HTTP/DB waits use bounded timeouts and teardown handles still-running tasks.
- [ ] Files use `@TempDir` or separate namespaces; ports bind dynamically; cloud buckets/prefixes are distinct.
- [ ] Parallelism fits DB pools, Docker capacity, brokers, and HTTP fake resources.
- [ ] Suite runs normally, in reversed/random order, and failing seeds replay cleanly.
- [ ] Random order seeds and random data seeds are logged separately; seeds are not confused with deterministic scheduling.
- [ ] Parallel execution is validated after resource ownership is clear, never used to mask shared state.
- [ ] Repeated runs preserve first failures; JUnit retries are never used to turn flaky tests green.
- [ ] Diagnostics capture previous test/order seed, fixture IDs, context/resource lifecycles, thread states, and root causes.
- [ ] Tests execute genuinely in CI; reports confirm actual integration test counts > 0.
- [ ] Conclusions explicitly state scope limits: tests inside one JUnit JVM do not isolate other processes/CI jobs.

## Conclusion

Passing an integration test in isolation proves only that it works in **one specific state**. Running the full suite catches shared data, contexts, global state, and live workers; reversing/randomizing order catches tests depending on state left by earlier tests; parallel execution exposes races on shared resources. Combine these three execution modes with repeated runs and diagnostics instead of relying on a fixed order to keep the suite green.

To eliminate hidden dependencies, every test needs **explicit fixture ownership**, unique IDs/namespaces, proper transaction boundaries, owner-only cleanup, and complete lifecycle control across Spring contexts, Testcontainers, HTTP servers, Kafka consumers, executors, filesystems, and cloud resources. JUnit random ordering/seeds help replay sequences; `@ResourceLock`/`@Isolated` quarantine global resources yet do not replace isolation across processes or CI jobs. Parallel execution is trustworthy only once DB pools and shared state are accounted for.

**Final criterion:** whether run alone, in the suite, in reversed order, or in parallel, a test establishes its own preconditions, observes only resources it owns, terminates all spawned work before cleanup, and fails accurately when contracts break. Whenever a test stays green only because another test ran first, an old container lingered, a global cache persisted, or a worker remained alive, that suite is not stable—it hides a dependency waiting to be found and removed.
