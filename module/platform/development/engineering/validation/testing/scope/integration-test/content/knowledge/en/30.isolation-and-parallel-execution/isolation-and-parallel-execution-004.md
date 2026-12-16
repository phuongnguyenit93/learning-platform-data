# Locking Resources That Cannot Be Safely Shared

## 1. The Problem: Tests Pass Alone, Fail Together

A team building a learning platform has three integration tests:

- `EnrollmentApiIT` creates an enrollment and checks the new row in PostgreSQL.
- `NotificationListenerIT` publishes `EnrollmentCreated` to Kafka and waits for the consumer to update the notifications table.
- `ReconciliationJobIT` cleans up test data, runs the reconciliation job, and verifies the final state.

When run individually, all three pass. After enabling parallel execution in JUnit and CI, results become unstable:

1. The reconciliation test deletes rows or resets a sequence right when the API test is reading.
2. Kafka tests share a consumer group and topic, so one test receives another test's message.
3. Two tests share a `WireMockServer`; test A resets stubs right while test B is calling it.
4. One test changes `TimeZone.setDefault(...)` or a system property, causing another test to parse timestamps differently from expected.
5. One test starts/stops a shared resource while another test is still using it.

The common root is not a wrong assertion: **tests are modifying the state or lifecycle of a resource they are not permitted to use concurrently**.

This lesson explains how to identify those resources, pick the right isolation level, and lock the exact scope using JUnit Jupiter, Spring TestContext, Testcontainers, and other mechanisms when needed. It belongs to the **Isolation and Parallel Execution** chapter in the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module, where we learn to design integration tests across APIs, services, databases, messaging, and external dependencies so the suite stays reliable in CI.

**Core principle:** prefer making tests *not need to share mutable state*. Lock only resources that genuinely cannot be isolated or safely shared, and only for the duration required.

### Learning Objectives

After this lesson, you will be able to:

1. Identify shared resources by identity, data, configuration, and lifecycle.
2. Distinguish test data isolation, lock-based serialization, production locking, and concurrency limits.
3. Use JUnit Jupiter's `@ResourceLock` with `READ`/`READ_WRITE` to coordinate tests within the same engine scope.
4. Explain when to use `@Isolated`, when to lock by key, and when to separate resources.
5. Apply the right approach to PostgreSQL, Kafka, RabbitMQ, Redis, WireMock, the filesystem, system properties, and static state.
6. Understand why JUnit locks **do not** protect across multiple JVMs, Maven/Gradle forks, or separate CI jobs.
7. Design fixtures and cleanup to avoid cross-contaminating database/broker state.
8. Verify lifecycles of Spring ApplicationContext, Testcontainers, and background tasks.
9. Use deadlines, latches, metrics, and state readbacks instead of `Thread.sleep` to reduce flakiness.
10. Choose the narrowest locking/isolation mechanism that still protects the invariant.

## 2. What Is a "Resource That Cannot Be Safely Shared"?

A resource cannot be safely shared when two tests can use it simultaneously, yet at least one test alters its state/lifecycle and that alteration makes the other test's outcome depend on execution timing.

A resource is not necessarily a Java object. It can be **a name**, **a record**, **a port**, **a topic**, or **a process-wide configuration**.

| Type | Real-world example | Contention |
| --- | --- | --- |
| Business data | Row with fixed email `learner@example.test` | Concurrent INSERT/DELETE or count assertions |
| Database structure | `TRUNCATE enrollments`, migration DDL | Another test reading/writing the table |
| Broker namespace | Kafka topic `enrollment-events-test` | Offset resets, consuming the wrong records |
| Messaging topology | Rabbit queue `grading.jobs.it` | Purging/deleting queue while another listener runs |
| Shared server | Single WireMock server and stub registry | `resetAll()` wipes another test's stubs |
| Cache | Redis key `course:123`, `FLUSHDB` | Deleting or overwriting shared state |
| Global JVM setting | `Locale.setDefault`, `TimeZone.setDefault` | Other tests execute with the wrong setting |
| Static/shared bean | Static counter, singleton mutable map | Assertions depend on interleaving |
| Filesystem | `target/integration/output.csv` | Overwriting, deleting, or reading partial files |
| Network | Fixed port, shared mock TCP server | Bind conflicts, stopping the server |
| External account | Shared sandbox tenant/token/quota | Results and rate limits affect each other |
| Resource lifecycle | Shared Testcontainer/context | Container stopped mid-test |

### Questions to Ask Before Adding a Lock

- **Identity:** Do two tests genuinely access the same resource?
- **Mutability:** Does one test write/delete/reset or alter configuration/lifecycle?
- **Isolation:** Can we allocate separate tenant IDs, schemas, topics, queues, keyspaces, ports, or file paths?
- **Scope:** Does the resource live inside one JVM, another process, a shared container, or the entire CI cluster?
- **Contract:** Does the test need to guard production concurrent behavior, or simply stop fixtures from stepping on each other?

Two tests sharing a PostgreSQL server **do not necessarily** contend if data and schemas are properly isolated. Conversely, two tests using separate Java beans yet hitting the same Redis database and key still contend.

## 3. Isolation, Locking, Concurrency Limits, and Ordering Are Not the Same

| Mechanism | Goal | When appropriate | What it does NOT solve |
| --- | --- | --- | --- |
| Resource **isolation** | Separate state/namespaces between tests | Each test gets unique IDs, schemas, topics | Production bugs when two requests update the same row |
| Test resource **locking** | Prevent conflicting tests from running together | Global JVM properties, shared admin operations | Cross-process runs if the lock lives only in JUnit |
| **Concurrency limits** | Bound active tasks hitting a dependency | Semaphores, bounded executors | Does not stop two tests from modifying the same key |
| **Test ordering** | Run A then B by schedule | An intentionally dependent scenario sequence | State isolation or in-app race handling |
| **Business DB locking** | Synchronize transactions/rows | `SELECT FOR UPDATE`, optimistic locking | Java test fixtures/HTTP stub registries |
| **Idempotency** | Prevent duplicate side effects on replay | Retries/event consumers | Does not keep the filesystem clean between tests |

A priority ladder:

```text
1. Can each test have its own namespace/fixture?
   Yes → No lock needed, run in parallel.
   No
    ↓
2. Can the resource be separated by class/worker/CI shard?
   Yes → Bound retention time and owner.
   No
    ↓
3. Are all contenders in the same JUnit Jupiter execution scope?
   Yes → @ResourceLock on the exact key.
   No
    ↓
4. Need a cross-process lock/coordinator or separate CI jobs.
    ↓
5. If safety cannot be proven: run the test group exclusively.
```

**Locking is a scheduling-isolation tool**, not a way to "fix" production data races. If an endpoint must handle two simultaneous enrollment requests, the integration test must still generate real concurrency and verify unique constraints/idempotency. Never lock those two requests just to make the test pass.

## 4. Boundary Map: Where Does the Lock Live?

```mermaid
flowchart LR
    CI["CI job / shard A"] --> JVM1["JVM test fork 1"]
    CI --> JVM2["JVM test fork 2"]
    JVM1 --> JUNIT1["JUnit Jupiter engine"]
    JVM2 --> JUNIT2["JUnit Jupiter engine"]
    JUNIT1 --> T1["EnrollmentIT"]
    JUNIT1 --> T2["ReconciliationIT"]
    JUNIT2 --> T3["OtherFixtureIT"]
    T1 --> DB[("Shared PostgreSQL")]
    T2 --> DB
    T3 --> DB
    T1 --> BROKER[("Shared Kafka / RabbitMQ")]
    T3 --> BROKER
    LOCK["JUnit @ResourceLock('db-admin')"] -. "Coordinates within its own engine" .-> JUNIT1
```

JUnit's `@ResourceLock` coordinates test nodes participating in **the same JUnit Jupiter scheduler/lock system for that execution session**. It does not issue a distributed lock into PostgreSQL, Redis, or Kafka.

Consequences:

1. Two methods in the same test engine sharing a resource key can be scheduled not to overlap.
2. Two JVM forks have two independent lock sets, even with identical literal keys.
3. Two CI jobs on different machines are completely unaware of each other's JUnit locks.
4. A Spring-managed background worker is not automatically paused just because a JUnit test holds `@ResourceLock`.
5. An external process such as a migration tool does not obey JUnit locks.

That is why **you must know the resource ownership scope before choosing a lock**.

## 5. JUnit Jupiter Parallel Execution

JUnit Jupiter can run tests in parallel when configured. When disabled, a suite may run sequentially and mask isolation defects.

### Reference Configuration

```properties
junit.jupiter.execution.parallel.enabled = true
junit.jupiter.execution.parallel.mode.default = concurrent
junit.jupiter.execution.parallel.mode.classes.default = concurrent
junit.jupiter.execution.parallel.config.strategy = fixed
junit.jupiter.execution.parallel.config.fixed.parallelism = 4
```

This illustrates the contents of `junit-platform.properties`, **not a requirement to create config files outside your assigned scope**. The engine/version and test runner must actually pick up these properties; inspect JUnit/Gradle/Maven reports to confirm the suite runs concurrently. Parallelism is the engine's target worker count, not a promise that all tests run at the exact same instant.

### Attaching Policy on Tests

```java
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;

@Execution(ExecutionMode.CONCURRENT)
class EnrollmentApiIT {
    // ...
}
```

The `@Execution(CONCURRENT)` annotation expresses intent to run concurrently when the engine/config allows; it does not override `@ResourceLock`. Cases like `@TestInstance(PER_CLASS)` or `@TestMethodOrder` can affect default method concurrency depending on JUnit version/configuration; declare policies explicitly and verify with latches when needed.

### Do Not Confuse the Two Types of Parallelism

- **JUnit parallelism:** multiple test nodes inside one engine.
- **Build parallelism:** Gradle workers, Maven forks, multiple modules, multiple CI shards.

Testing one engine with a lock does not prove safety when the build runs multiple JVM forks hitting one database/broker.

## 6. `@ResourceLock`: JUnit's Resource Locking Mechanism

JUnit Jupiter provides `@ResourceLock` and `ResourceAccessMode` to declare the resource key a test requires.

### Exclusive Write Lock

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;

@Execution(ExecutionMode.CONCURRENT)
class SharedCatalogIT {

    @Test
    @ResourceLock(
        value = "learning-platform:shared-catalog",
        mode = ResourceAccessMode.READ_WRITE
    )
    void rebuildsSharedCatalogIndex() {
        // Resets/rebuilds index shared across tests.
    }
}
```

Other tests accessing the same catalog must **declare the exact same key** with compatible modes; annotating a single test does not lock code that never registered the resource key.

### `READ` and `READ_WRITE`

| Mode | Meaning | Concurrent execution on same key |
| --- | --- | --- |
| `READ` | Test only reads state whose contract permits multiple readers | Can run alongside other `READ` locks |
| `READ_WRITE` | Test may modify/reset state or requires an exclusive view | Does not overlap with other `READ`/`READ_WRITE` locks |

Example:

```java
class CatalogIntegrationIT {

    @Test
    @ResourceLock(
        value = "learning-platform:shared-catalog",
        mode = ResourceAccessMode.READ
    )
    void queriesCatalogWithoutMutation() {
        // Read-only query; does not modify shared catalog.
    }

    @Test
    @ResourceLock(
        value = "learning-platform:shared-catalog",
        mode = ResourceAccessMode.READ_WRITE
    )
    void resetsCatalogData() {
        // Truncates/re-seeds shared data.
    }
}
```

**`READ` does not mean an HTTP GET is automatically safe.** A GET might update a cache, access count, last-seen timestamp, or touch another resource that another test resets. Choose the mode based on actual side effects, not just method names or HTTP verbs.

### A Consistent Key Naming Convention

```java
final class IntegrationResourceNames {
    static final String SHARED_CATALOG =
        "learning-platform:shared-catalog";
    static final String SYSTEM_DEFAULTS =
        "learning-platform:jvm-defaults";
    static final String FIXED_RABBIT_QUEUE =
        "learning-platform:rabbit:grading-it";

    private IntegrationResourceNames() {}
}
```

This is an illustrative constant holder. In a real repository, a single resource-names class prevents key typos. If test A declares `"rabbit-grading"` while B declares `"grading-rabbit"`, the scheduler treats them as **two unrelated resources** with no mutual exclusion.

## 7. Lock Scope: Method, Class, and Test Lifecycle

When `@ResourceLock` is placed on a test method, it applies to the execution of that method node under JUnit's schedule, including its associated lifecycle callbacks within that node's scope. Do not think of the lock as wrapping only individual lines of the test body.

### Method-Level: Narrow Locking

```java
@Execution(ExecutionMode.CONCURRENT)
class GradeReportIT {

    @Test
    void computesLocalStatistics() {
        // No lock needed.
    }

    @Test
    @ResourceLock(
        value = "shared-grade-report-file",
        mode = ResourceAccessMode.READ_WRITE
    )
    void rewritesFixedPathReport() {
        // Writes to a shared path another test may use.
    }
}
```

Placing the lock directly on the method avoids needlessly blocking other tests that do not touch that resource.

### Class-Level

```java
@ResourceLock(
    value = "shared-grade-report-file",
    mode = ResourceAccessMode.READ_WRITE
)
class GradeReportLegacyIT {
    // Multiple test methods share a fixed report path.
}
```

At the class level, the engine applies the declaration to eligible test nodes according to JUnit version semantics, avoiding repetitive annotations on every method. However, **never treat a class-level annotation as a distributed lock across build forks**, and do not assume state mutated in `@BeforeAll`/`@AfterAll` shares the exact same scope if the test engine/lifecycle is customized. When setup/teardown modifies global resources, check actual scheduling behavior or use appropriate class isolation.

### Background Work Can Outlive the Test

```text
JUnit starts test A (holds @ResourceLock)
    ↓
test A submits async job and returns immediately
    ↓
JUnit releases lock for test A
    ↓
test B acquires lock and truncates shared table
    ↓
async job from A still writes to the same table
```

JUnit locks **do not automatically wait for Futures, Kafka listeners, or scheduled tasks to finish**. Before the method returns, the test must await terminal state with a deadline, cancel/stop live workers, or ensure resource ownership does not outlive the lock. This is a common reason CI stays flaky even after adding `@ResourceLock`.

## 8. When to Use `@Isolated` Instead of `@ResourceLock`?

JUnit Jupiter's `@Isolated` indicates that a test class must execute **isolated from other test classes** as supported by the engine/scheduler. It is a heavier hammer than locking a specific resource key and typically reduces parallelism more broadly.

```java
import org.junit.jupiter.api.parallel.Isolated;

@Isolated("Changes global JVM locale and timezone")
class LegacyLocaleIT {
    // Tests in this class rely on multiple global settings.
}
```

### Choosing the Tool by Risk Level

| Situation | Option to consider | Why |
| --- | --- | --- |
| One method resets a fixed-name queue | `@ResourceLock("rabbit:queue-name")` | Blocks only tests touching the same queue |
| Multiple methods mutate one singleton | Class-level lock on the singleton key | Reduces repetitive declarations |
| One class mutates multiple global JVM defaults | `@Isolated` or split into a separate suite | Hard to enumerate every resource |
| Classes use independent PostgreSQL schemas | No DB-server lock needed | They do not mutate the same state |
| External API has a single sandbox account | Exclusive job/cross-process coordinator | JUnit locks do not block other CI jobs |
| Test checks a production race condition | **Do not** lock the two competing actions | Locking hides the product bug |

`@Isolated` does not replace state cleanup. A class running alone can still leave behind a modified global timezone, stale Redis keys, or a stopped container. The next class, even running sequentially, still suffers the fallout.

### Do Not Use `@Isolated` as a "Flakiness Cure-All"

If a test fails only alongside other tests, identify the contaminating resource. When data is missing, you can temporarily isolate the class to stabilize CI while investigating; record the reason, owner, and condition for removing the overly broad isolation. Never trade away the whole suite's throughput for a JSON file or queue that could simply be namespaced.

## 9. Building a Standardized Resource Inventory and Key Registry

A solid practice is deriving **lock keys from resource identity**, not test class names.

| Resource identity | Suggested lock if unisolatable | Rule |
| --- | --- | --- |
| JVM default `Locale`/`TimeZone` | `jvm:defaults` | Every test reading/writing global defaults uses the same key |
| PostgreSQL `enrollments` table truncated whole | `pg:shared-schema:enrollments` | Whole-table truncate/write is `READ_WRITE` |
| Fixed Kafka topic recreated | `kafka:topic:integration-shared` | Admin topology mutation is `READ_WRITE` |
| Fixed Rabbit queue purged | `rabbit:queue:grading-it` | Purging/rebinding/consuming the same queue requires coordination |
| Redis `FLUSHDB` on a shared DB | `redis:db:test-shared` | Lock the entire namespace, not just one key |
| Shared WireMock server, `resetAll` | `wiremock:server:shared` | Resetting affects every stub on the server |
| Fixed-path output file | `file:reports:daily-csv` | Lock both writers and readers of that path |
| Singleton test registry | `jvm:bean:shared-registry` | Lock by actual bean identity |

### Two Common Key-Selection Mistakes

**Locking too narrowly:** Test A runs `TRUNCATE enrollments` but locks only `"enrollments:user-123"`. Test B reading user 456 does not hold that key and loses its row. For broad operations, the key must represent **the entire blast radius**.

**Locking too broadly:** Every test hitting the same PostgreSQL Testcontainer uses `"postgres"` `READ_WRITE`. Even though each test has its own schema, the entire suite is needlessly serialized.

### Locking by Resource Root

A broad wipe like `FLUSHDB` affects every key in that Redis database. If other tests only lock `"redis:key:course:123"`, they will ignore `"redis:db:shared"` unless they also declare the parent lock. JUnit locks do not understand hierarchical key strings. To guard parent/child relationships, declare **the shared common key or multiple appropriate locks** on all involved tests.

### Convention When a Test Needs Multiple Resources

A method can use multiple `@ResourceLock` annotations (when repeatable annotations are supported in your JUnit version) or the corresponding container annotation/API for that version. Declare every key it mutates: `pg:catalog`, `redis:cache`, `wiremock:shared`. Never lock only the database if the test also resets out-of-DB stubs.

## 10. Databases: Sharing a Server Does Not Mean Sharing State

A single PostgreSQL container can safely serve many tests if:

- Each test uses distinct business IDs.
- Unique constraints are not triggered by fixed fixtures.
- No test runs `TRUNCATE`/`DELETE FROM` on whole tables while others run.
- Migrations/DDL run only at startup or inside separate schemas.
- Assertions filter by the test's own correlation ID, tenant ID, or course ID.
- Global database settings/roles/sequences/schemas expected by other tests are untouched.

### Two Independent Tests on the Same Table

```text
EnrollmentApiIT:
  tenant_id = T_A
  user_id   = U_A
  course_id = C_A

EnrollmentCancelIT:
  tenant_id = T_B
  user_id   = U_B
  course_id = C_B

Assertions:
  WHERE tenant_id = ownTenantId
  AND correlation_id = ownCorrelationId
```

If the application enforces proper tenant isolation, the two tests do not need to lock all of PostgreSQL. Even so, sequences, counts, or global quotas may still be shared state; verify actual business requirements before declaring it safe.

### When Locking or Separating the DB Is Needed

| Test operation | Risk | Preferred mitigation |
| --- | --- | --- |
| INSERT with test-owned UUID | Low | Unique fixture IDs |
| DELETE `WHERE request_id = ownId` | Low | Owner-scoped cleanup |
| `DELETE FROM enrollments` without WHERE | High | Switch to owner cleanup or lock entire table |
| `TRUNCATE ... RESTART IDENTITY CASCADE` | Very high | Dedicated schema/database or exclusive blast-radius lock |
| Drop/recreate schema | Very high | Dedicated DB/schema, lifecycle isolation |
| Reset global sequence | High | Avoid sequence ID dependencies, dedicated schema |
| Migration integration test | High | Dedicated container/schema or exclusive suite |
| Update global feature flag row | High | Dedicated flag namespace or row-level resource lock |

### SQL Transaction Locks Do Not Replace Test Locks

PostgreSQL `SELECT ... FOR UPDATE` locks rows inside a transaction to preserve business invariants. JUnit `@ResourceLock` coordinates *test nodes* before they execute. A single test may need both for two distinct purposes:

- Test isolation: stopping another test from truncating the table.
- Product concurrency: two transactions contending for one enrollment where only one validly commits.

If a test intentionally proves optimistic locking, let two transactions genuinely contend; never use `@ResourceLock` to serialize them and turn a race into a sequential chain.

## 11. Example: Locking a Legacy Whole-Table Destructive Test

Suppose a legacy integration test must reset the entire enrollment table to verify a batch migration. If a separate schema cannot yet be provisioned, every test touching the same table must coordinate on a shared resource key.

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBootTest
class EnrollmentMigrationIT {

    @Autowired JdbcTemplate jdbc;

    @Test
    @ResourceLock(
        value = "pg:shared-schema:enrollments",
        mode = ResourceAccessMode.READ_WRITE
    )
    void rebuildsEnrollmentProjectionFromScratch() {
        jdbc.update("TRUNCATE TABLE enrollment_projection");
        // Run real migration service, verify committed rows.
    }
}
```

**Condition for the lock to work:** tests reading `enrollment_projection` in the same engine must declare `READ` on *this exact* key; other tests writing to the projection must use `READ_WRITE`. Never annotate just one method and assume all repository queries are automatically locked.

This example intentionally shows a legacy operation; **`TRUNCATE` on a schema shared across multiple JVMs/CI shards is not recommended**. Across multiple forks, keys cannot coordinate them; a safer alternative is a dedicated schema/container for that test class.

### Read-Only Test

```java
@Test
@ResourceLock(
    value = "pg:shared-schema:enrollments",
    mode = ResourceAccessMode.READ
)
void listsProjectionItems() {
    List<EnrollmentProjection> rows =
        projectionRepository.findAll();
    assertThat(rows).isNotNull();
}
```

If this test expects a fixed fixture dataset, having the writer test finish earlier **does not guarantee** the dataset matches: locks prevent overlap, not impose A-before-B ordering. Prefer seeding expected rows in owner-scoped setup or running under a deterministic suite lifecycle rather than relying on an earlier test.

### Test-Managed Transactions Do Not Isolate Other Workers

A test method annotated with `@Transactional` typically rolls back the transaction on the test thread. Yet `@SpringBootTest(RANDOM_PORT)` handles HTTP on another thread and `@Async` workers run their own transactions. They do not roll back with the test-managed transaction. Moreover, if a legacy truncate test holds an open transaction, it can block other transactions via database locks. Understand commit/rollback boundaries and perform owner-scoped cleanup.

## 12. DDL, Migrations, and Global Schema Metadata

Migration tests typically alter table structures, indexes, constraints, or version metadata like `flyway_schema_history`. This is a different class of resource from a handful of business rows.

### Why Locking One Table Is Not Enough

A migration can:

- `ALTER TABLE enrollments`, affecting the schema used by every repository.
- `CREATE INDEX`, changing execution plans and lock behavior.
- Write to shared migration history.
- Add/drop columns while another Spring context maps an old JPA entity.
- Change database roles, search paths, or extensions.

JUnit locking can prevent **two test nodes** from overlapping inside the engine, but it cannot make another Spring bean/connection pool reload mappings after DDL. For migration integration, use a **dedicated database/schema/Testcontainer**, boot the context against the matching schema version, and never share it with running API tests.

### Testing DDL Faithfully

A schema upgrade test should stand up data at the old version, execute the real migration, and verify the new version—not rely on test method order to create the old version. Afterward, destroy the test-owned database/schema rather than attempting to roll back DDL across test threads.

### CI Isolation

If two CI pipelines share a remote PostgreSQL test database, `@ResourceLock("schema-migration")` helps **not at all**. Allocate a database/schema per build ID or enforce scheduler locking at the CI/external coordinator level. If isolation is impossible, run the migration test job exclusively.

## 13. Kafka: Topics, Partitions, Consumer Groups, and Offsets Are Distinct Resources

Two tests sharing a Kafka broker can remain independent if topics/groups/event IDs differ. However, certain operations affect an entire topic or group:

- Deleting/recreating a topic.
- Increasing partitions.
- Resetting consumer group offsets.
- Changing retention/configuration.
- Using a fixed group ID and subscribing to the same topic.
- Consuming through a shared test probe queue.

### Configuration Rules

```text
Test A:
  topic = it.enrollment.a.<testRunId>
  group = it.enrollment.probe.a.<testRunId>
  eventId = <testAEventUuid>

Test B:
  topic = it.enrollment.b.<testRunId>
  group = it.enrollment.probe.b.<testRunId>
  eventId = <testBEventUuid>
```

Names must follow Kafka topic naming rules, stay short enough, and avoid invalid characters. Not all production code supports overriding topics dynamically per method; you can allocate topics per class/context and distinct event IDs per method, or split contexts/containers when topologies differ.

### When Forced to Use a Fixed Topic

```java
@Test
@ResourceLock(
    value = "kafka:topic:enrollment-events-it",
    mode = ResourceAccessMode.READ_WRITE
)
void recreatesSharedTopicForPartitionTest() {
    // AdminClient deletes/creates topic, then awaits metadata readiness.
    // Publish and verify on the fixed topic.
}
```

Every other test in the engine touching this topic must declare the matching key. Even then, broker consumers in **other processes** continue reading/writing normally, and JUnit locks do not wait for metadata propagation or consumer assignment. Await topic readiness/partition assignment via events and deadlines, not fixed multi-second sleeps.

### Consumer Group IDs

A shared group ID causes consumers in that group to **split partitions** rather than broadcasting every record to each test. If two tests expect to observe the same event while sharing one group, one test may miss the message. Using distinct group IDs or independent listener probes matching the topology is the proper fix; locking only helps if forcing sequential runs, yet stale offsets remain a risk.

### Reconciling Side Effects

In Kafka → service → PostgreSQL tests, never assert solely on record counts in a test probe. Assert committed DB state by `eventId`/`aggregateId` and check consumer acks/offsets per contract. A record appended to the broker does not mean the worker has committed its projection.

## 14. RabbitMQ: Queue Purging, Bindings, and Competing Consumers

RabbitMQ has exchanges, queues, bindings, and consumers. Two tests sharing a queue can:

- Compete for deliveries instead of each test receiving a copy.
- Purge messages the other test has not yet received.
- Redeclare the same queue name with different arguments, triggering channel errors.
- Stop a listener/container while the other test still has in-flight unacked deliveries.

### Per-Test/Class Namespace

```text
exchange = integration.enrollment
queue    = it.enrollment.<runId>.<classId>
routing  = enrollment.created

Bind test-owned queue to test exchange.
After test: stop dedicated consumer, then delete owned queue.
```

A dedicated queue can receive a copy of events from the same exchange via matching routing/bindings, avoiding competing deliveries with other production/test listeners. If the goal is testing a fixed production queue, run that test class on a dedicated broker/virtual host or serialize the exact scope.

### Locking If the Queue Cannot Be Changed

```java
@Test
@ResourceLock(
    value = "rabbit:queue:grading-jobs-it",
    mode = ResourceAccessMode.READ_WRITE
)
void purgesThenTestsDeadLetterBehavior() {
    rabbitAdmin.purgeQueue("grading-jobs-it", true);
    // Publish and assert broker/DB state by eventId.
}
```

`purgeQueue` is dangerous on shared queues; this snippet illustrates a legacy case inside a controlled test JVM. Never use it when the broker/queue is shared with other CI jobs. Flags/signatures vary by Spring AMQP version; match your project dependencies. Never assume purging means all unacked deliveries are gone.

### Prefetch/Ack Also Affects Isolation

A consumer that has prefetched messages can hold unacked deliveries even when "ready" queue depth is 0. Another test purging the queue does not necessarily evict messages already dispatched to a consumer. During teardown, stop listeners/containers in order, handle in-flight messages, and verify idempotency.

## 15. Redis: Locking a Key Differs from Locking the Whole Database

Integration tests may use Redis for caching, idempotency stores, rate limits, sessions, or distributed locks. When multiple tests share a Redis logical database, one test can disrupt others via broad commands like `FLUSHDB`, `FLUSHALL`, or wildcard key deletion.

### Narrow Isolation via Namespaces

```text
Test EnrollmentCacheIT:
  prefix = it:<testRunId>:enrollment-cache:
  key    = it:<testRunId>:enrollment-cache:<enrollmentId>

Test CatalogCacheIT:
  prefix = it:<testRunId>:catalog-cache:
  key    = it:<testRunId>:catalog-cache:<courseId>
```

When prefixes are independent, two tests can share a Redis server safely. In teardown, delete only the owned prefix or tracked keys, noting that `KEYS pattern` can be expensive on large servers; with dedicated test Redis instances, you can use `SCAN` per owner or per-test DBs.

### When Using `FLUSHDB`

```java
@Test
@ResourceLock(
    value = "redis:db:integration-shared",
    mode = ResourceAccessMode.READ_WRITE
)
void verifiesCacheWarmupAfterDatabaseFlush() {
    redisConnection.flushDb();
    // Warm up and assert cache per contract.
}
```

This illustrates locking an unisolatable shared resource, not a recommendation for broad wipes in everyday tests. **All tests using the same logical DB inside the JUnit engine must coordinate on `redis:db:integration-shared`**, including read-only cache tests. If the Redis server also serves other JVMs/CI jobs, a JUnit lock is insufficient.

### Redis Testcontainers

Prefer a Redis instance/container per test class or separate logical databases/namespaces when configuration permits. Do not assume DB numbering behaves identically across setups; Redis Cluster has different constraints. If the app uses the same Redis for caches and distributed locks, a `FLUSHDB` test can also wipe lock keys held by another worker—far worse than a cache miss.

## 16. WireMock and HTTP Stubs: `resetAll()` Is a Shared Mutation

A shared WireMock server maintains a mapping registry, request journal, and scenario state. The following can break other tests:

- `resetAll()` or `resetToDefault()` wiping mappings/states.
- Registering two stubs with identical URL/predicate yet different responses.
- Asserting the request journal against the total request count across **all** tests.
- Mutating scenario state while another test is executing.
- Stopping/restarting the server or changing a shared base URL.

### Provision a Dedicated Server When Possible

```java
import com.github.tomakehurst.wiremock.WireMockServer;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration
    .wireMockConfig;

class PaymentClientIT {
    private WireMockServer paymentServer;

    @BeforeEach
    void startServer() {
        paymentServer = new WireMockServer(
            wireMockConfig().dynamicPort()
        );
        paymentServer.start();
    }

    @AfterEach
    void stopServer() {
        if (paymentServer != null) {
            paymentServer.stop();
        }
    }
}
```

This is a lifecycle skeleton. A real test must pass `paymentServer.baseUrl()` to the HTTP client under test **before** the client is created/bound. If the Spring ApplicationContext holds a singleton client configured at startup, changing the base URL in `@BeforeEach` may be too late; start the server at the class/context boundary or use `@DynamicPropertySource`.

### If the Server Cannot Be Separated

```java
@Test
@ResourceLock(
    value = "wiremock:payment-shared",
    mode = ResourceAccessMode.READ_WRITE
)
void resetsMappingsBeforeTestingRetry() {
    wireMockServer.resetAll();
    // Register stubs, call client, inspect request journal per test.
}
```

Do not lock only the resetting method: **other tests using the same server also need the same key**, even if they only make HTTP calls relying on the stub registry. On a shared server, calling `resetAll()` in `@AfterEach` must also stay inside the scheduler-coordinated lock lifetime.

### Isolating by Request Metadata

If a server is shared without resetting global state, stubs can match `X-Test-Run-Id` or a unique request correlation ID; each test verifies only requests bearing its ID. Ensure the application client propagates the ID and scenario states do not share fixed names. This approach usually allows much better parallelism than locking the whole server.

## 17. Filesystem, Fixed Ports, and OS Resources

### Use `@TempDir`

JUnit Jupiter provides `@TempDir` to create engine-managed test directories. Each test gets its own folder, avoiding file overwrites.

```java
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ExportReportIT {

    @Test
    void exportsReportIntoOwnDirectory(@TempDir Path workDir)
            throws Exception {
        Path output = workDir.resolve("enrollments.csv");
        exportService.exportTo(output);

        assertThat(Files.readString(output))
            .contains("enrollment_id");
    }
}
```

Never compare against a hard-coded absolute path if OSes/CI runners use different roots. A test should never wipe all of `/tmp` or `target` to "clean up."

### When Forced to Use a Fixed Path

A legacy CLI only writes to `build/export/latest.csv`. If the output path cannot be changed:

```java
@Test
@ResourceLock(
    value = "file:export:latest-csv",
    mode = ResourceAccessMode.READ_WRITE
)
void runsLegacyExporter() {
    // Write, read, verify, and clean up only latest.csv.
}
```

If the test launcher runs multiple JVMs on the same workspace, JUnit locks still do not block other processes. Use a per-CI-shard workspace, an OS/cross-process file lock *when truly necessary*, or modify the application to accept an output path.

### Fixed Ports

Two tests binding `localhost:8089` can hit `BindException: Address already in use`. Prefer `port=0`/dynamic ports and pass the bound address to clients. If a client strictly requires a fixed port, you need exclusivity **across the entire OS/CI host**, not just one JUnit class.

A JUnit lock on the same key reduces port collisions within one engine, yet it does not stop external processes or tests in other forks. Never start two HTTP servers concurrently on the same port hoping bind retries will fix the root cause.

## 18. System Properties, Locale, TimeZone, and Global JVM Defaults

JVM-wide settings like `System.setProperty`, `Locale.setDefault`, and `TimeZone.setDefault` affect many code paths outside the active test, including tests that only read them.

### Restore in `finally`

```java
import java.util.Locale;
import java.util.TimeZone;

@Test
@ResourceLock(
    value = "jvm:defaults",
    mode = ResourceAccessMode.READ_WRITE
)
void formatsInvoiceUnderVietnameseLocale() {
    Locale oldLocale = Locale.getDefault();
    TimeZone oldZone = TimeZone.getDefault();

    try {
        Locale.setDefault(Locale.forLanguageTag("vi-VN"));
        TimeZone.setDefault(TimeZone.getTimeZone("Asia/Ho_Chi_Minh"));
        // Verify formatter/serialization relying on global defaults.
    } finally {
        TimeZone.setDefault(oldZone);
        Locale.setDefault(oldLocale);
    }
}
```

Other tests in the engine reading the default locale/timezone should declare `READ` on `jvm:defaults`; all tests mutating defaults declare `READ_WRITE`. If only one test declares the lock, unannotated tests can still run concurrently. JUnit provides built-in resource constants for certain global JVM resources depending on version; pick one consistent convention instead of mixing constants with non-equivalent custom strings.

### When You Have a Choice, Inject Dependencies

Instead of mutating `TimeZone.setDefault` process-wide, inject `Clock`/`ZoneId`/`Locale` into services. Tests can supply distinct `Clock.fixed`, `ZoneId.of(...)`, and `Locale.forLanguageTag(...)` per bean/case. When dependencies are isolated, no global JVM lock is needed.

### System Properties

```java
String oldValue = System.getProperty("app.test.mode");
try {
    System.setProperty("app.test.mode", "strict");
    // Run real logic requiring this property.
} finally {
    if (oldValue == null) {
        System.clearProperty("app.test.mode");
    } else {
        System.setProperty("app.test.mode", oldValue);
    }
}
```

The block above must sit under an appropriate `@ResourceLock` if tests run concurrently. Restoring the property is necessary **even when the test fails**. Never treat mutating a JVM system property as equivalent to updating a Spring `Environment`/bean config bound at context startup; singletons may not re-read the property.

### Environment Variables

`System.getenv` reflects process environment variables, and standard Java has no reliable API to mutate arbitrary env vars after startup. Never use reflection hacks to mutate a shared environment in a suite. To test different environments, pass configuration via Spring test properties/bean overrides or fork a process with its own environment.

## 19. ThreadLocal, MDC, SecurityContext, and Static State

A test that leaves global system properties alone can still affect other tests via static caches, singleton beans, or thread-local contexts retained in a thread pool.

### Thread Reuse Can Leak State

```java
static final ThreadLocal<String> CURRENT_TENANT =
    new ThreadLocal<>();

void process(String tenantId) {
    CURRENT_TENANT.set(tenantId);
    try {
        handleRequest();
    } finally {
        CURRENT_TENANT.remove();
    }
}
```

This is **application cleanup**, not something to paper over with JUnit `@ResourceLock`. A test can configure an executor with `core=max=1`, run tenant A's task followed by tenant B's task on the same thread, and assert B does not see A's context. If production code misses `remove()`, the test must fail.

### Static Mutable State

If a static map is reset in `@BeforeEach` while another test uses it, give each test its own registry or lock the static resource properly. For Spring singleton beans with mutable fields, context caching can share one instance across classes. Automatic framework mock/spy resets are also a form of mutation to watch under concurrent execution.

### Shared Mocks

Two integration tests might share a `@MockBean`/`@MockitoBean` in a cached context or share a mock server. One test calling `Mockito.reset(mock)` while another verifies invocations makes results interleaving-dependent. Prefer independent context/bean mocks per test class or test-owned fakes; if a mock is genuinely shared, lock the participating tests.

Spring Boot and Spring Framework testing mock annotations evolve across versions, so adjust code examples to your project dependencies. The invariant holds: resetting a mock while another test actively uses it is a shared mutation.

### `@DirtiesContext` Is Not a Lock

`@DirtiesContext` asks Spring TestContext to mark a context dirty and close/recreate it according to mode. It does not create a JUnit mutual-exclusion lock across tests sharing that context, nor does it clean broker/Redis data outside the JVM. When a test mutates beans/contexts in a way that cannot be safely reset, coordinate scheduling or separate configurations/contexts so one class does not close the context right while another uses it.

## 20. Testcontainers Lifecycle: Shared Containers and Test Ownership

Testcontainers provisions real Docker resources, with several lifecycle strategies:

| Lifecycle | Pros | Risks to control |
| --- | --- | --- |
| Per-test/method container | Clean state, strong separation | Startup cost, Docker pressure |
| Static `@Container` per class | Fewer startups, class-local resource | Cached Spring context may hit a stopped endpoint |
| Suite-scoped singleton container | High reuse | Shared state and cross-class teardown |
| External shared test infrastructure | Close to staging | Hard to isolate jobs/forks and ownership |

### Class-Scoped Container

```java
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class EnrollmentRepositoryIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    // @DynamicPropertySource binds the datasource to this container.
}
```

When the test class finishes, the extension can stop the container. If the Spring TestContext cache retains an `ApplicationContext` whose datasource URL points to the stopped container, the next class may fail with `Connection refused`. JUnit locks do not extend container lifetimes. Pick a container lifetime compatible with context lifetime, use `@DirtiesContext` intentionally, or manage a singleton container at suite scope.

### Do Not Stop a Resource the Test Does Not Own

A test sharing a singleton Testcontainer must never call `container.stop()` in `@AfterEach`. A test sharing a singleton broker must never delete topics/queues used by other classes. Resource ownership should be explicit in fixture APIs: who creates, who may reset, who stops, and when.

### `@DynamicPropertySource` and Context Cache

`@DynamicPropertySource` registers dynamic values when creating a context. If multiple test classes have cacheable context configs yet point to distinct container endpoints, inspect cache keys and lifecycles; do not assume separate static fields automatically split `ApplicationContext` cache entries as intended. When needed, use distinct context configurations/`@DirtiesContext` or a shared container with matching lifetime.

### A Shared Container Does Not Automatically Require a JUnit Lock

One PostgreSQL container can serve multiple tests simultaneously when each test has its own tenant/schema/IDs. Never lock the entire Testcontainer merely because tests share a JDBC URL. Locks belong on **shared mutable state** like DDL migrations, whole-table truncates, ports/lifecycles, or admin resets.

## 21. Spring TestContext Cache and Bean Ownership

Spring TestContext reuses `ApplicationContext` for test configurations with matching cache keys. This reduces startup time, yet may share:

- Singleton caches and counters.
- Scheduled jobs or background listeners.
- Connection pools.
- Test-specific mutable beans.
- Mock beans and reset lifecycles.
- External service clients pointing to one stub server.

### Distinguishing Questions

**Is sharing a context dangerous?** Not necessarily. If services are stateless and database fixtures are independent, parallel execution can be safe.

**Is using separate contexts enough for safety?** No. Two contexts can still point to the same database schema/topic/Redis keys and contend outside the JVM.

### A Pattern to Avoid Contamination

Create test configurations/beans scoped to a single context, allocate fixture namespaces per class, disable out-of-scope listeners/schedulers, and never call `Mockito.reset` or `cache.clear` on shared singletons during concurrent tests.

### Spring Boot `RANDOM_PORT` Tests

Two `@SpringBootTest(webEnvironment = RANDOM_PORT)` contexts use different HTTP ports, yet may still point to the same PostgreSQL Testcontainer. Random ports isolate only the **network listener**, not database state. Verify both service wiring and external resource identities.

## 22. Multiple JVMs, Maven/Gradle Forks, and CI Shards

This is the single most critical boundary when learning `@ResourceLock`: **locks do not cross independent test execution engines**.

### An Example

```text
CI pipeline
  ├── Gradle Test worker JVM #1
  │     └── JUnit lock "redis:shared"
  │
  ├── Gradle Test worker JVM #2
  │     └── JUnit lock "redis:shared" (separate lock set)
  │
  └── Another CI integration-test job
        └── Unaware of both locks above

             ↓ same Redis server
        FLUSHDB can still happen concurrently.
```

### Gradle

```kotlin
tasks.withType<Test>().configureEach {
    useJUnitPlatform()

    // Example: can run two independent JVM test workers.
    maxParallelForks = 2
}
```

This is illustrative only. Each fork/worker runs its own JUnit engine and lock registry, so identical resource keys **do not** synchronize across two forks. `maxParallelForks = 1` limits concurrency within one `Test` task, yet does not synchronize with other Gradle tasks, modules, or CI jobs.

### Maven Surefire/Failsafe

Options like `forkCount`, `reuseForks`, and parallel execution settings govern JVM/fork counts and scheduling. Do not treat Surefire and Failsafe as sharing a scheduler/lock when they run in separate phases or JVMs. Check your project's actual plugin config and CI runner.

### CI Sharding

A suite split across four shards typically runs four independent test processes, often on four machines. If all share one PostgreSQL database:

- Allocate schemas/databases per shard ID.
- Allocate tenant/correlation IDs by build + shard + test.
- Allocate Kafka topic/group and RabbitMQ queue namespaces per shard.
- Allocate separate Redis key prefixes/DBs per shard.
- Use separate workspaces/file paths per job.

Only when isolation is impossible should you introduce a CI-level coordinator or exclusive schedule.

### A Principle on Parallel Configuration

**JUnit parallelism and build parallelism are configured independently.** Disabling engine concurrency does not stop other JVM forks/jobs from touching shared infrastructure. "Passing after adding `@Isolated`" proves no safety if CI still runs multiple jobs against the same database.

## 23. When Cross-Process Locking Is Genuinely Needed

Out-of-JVM resources that cannot be namespaced may require shared mutual exclusion:

- Exclusive CI stage/job constraints.
- Distributed locks/leases with explicit ownership.
- PostgreSQL advisory locks when all actors share PostgreSQL.
- OS file locks if all processes share the **same filesystem with compatible lock semantics**.
- A "test environment allocator" granting exclusive sandbox accounts or databases.

### PostgreSQL Transaction Advisory Lock

```sql
BEGIN;

SELECT pg_advisory_xact_lock(246813579);

-- Mutate the protected resource within the transaction.
-- Other actors must also acquire the same advisory lock.

COMMIT;
```

This is PostgreSQL-specific, not a universal solution for all resource types. `pg_advisory_xact_lock` releases when the transaction ends; if an admin operation outlives the transaction (e.g., stopping/starting an external server), the lock expires prematurely. Advisory locks protect only actors **cooperating on the same lock key**; they do not block ordinary SQL or processes that never call the advisory lock.

### Session-Level vs. Transaction-Level

PostgreSQL offers session advisory locks and transaction advisory locks with distinct lifecycles. With connection pools, failing to release a session-level lock before returning a connection can cause the next test to inherit the lock/session state. Transaction-scoped locks within a DB transaction are usually easier to manage, provided the protected work fits inside that transaction.

### Leases Are Not Permanent Locks

Redis/DB-based distributed leases can expire if a worker pauses; a new actor takes the lock while the old one wakes up. For dangerous shared state, consider fencing tokens/versions and check ownership before committing side effects. Never issue a bare `SETNX` and assume resources are protected forever.

### When Should You Avoid Building a Distributed Lock?

If you can provision a dedicated database/schema/topic/queue/tenant sandbox per CI job, that is usually simpler and less error-prone than lease protocols. Cross-process locks also slow suites down and turn tests into waiting bottlenecks.

## 24. `READ`/`READ_WRITE` Can Make Tests Faster Than Locking Everything

Suppose you have:

- 30 read-only repository tests.
- 2 tests running migrations/resetting the catalog.
- 10 tests with completely isolated fixtures.

If you lock all 42 tests on `"database"` with `READ_WRITE`, nearly the entire suite runs serially.

Better design:

```text
30 readers on the same shared catalog:
  @ResourceLock("catalog:shared", READ)

2 tests rebuilding the shared catalog:
  @ResourceLock("catalog:shared", READ_WRITE)

10 tests on their own schemas/IDs:
  No lock required
```

`READ` locks can execute together when no writer is active; writers require exclusivity against both readers and other writers on the same key. This works *if readers genuinely do not mutate state*.

### Hidden Write Side Effects

A query can indirectly cause:

- Cache population/eviction.
- Updates to `last_accessed` tables or persisted metrics.
- Updates to denormalized views.
- Triggers or stored procedures with side effects.

If those effects touch shared resources reset by other tests, either switch to `READ_WRITE` or separate data/add locks for those extra resources. "A method named `read`" is not enough to declare `READ`.

### Locks Do Not Guarantee Fairness or Test Order

`@ResourceLock` provides mutual exclusion, not A-before-B ordering, and must never be used to make test B rely on data created by A. For an A → B → C flow, wrap it inside **one test scenario** or set up explicit preconditions for each case with step-by-step assertions.

## 25. Treat Locks as a Suite-Wide Contract

Locks are reliable only when **every test touching the shared resource declares them**.

### A Commonly Missed Change

Initially:

```text
CatalogResetIT:       @ResourceLock("catalog", READ_WRITE)
CatalogQueryIT:       @ResourceLock("catalog", READ)
```

Six months later, a new class is added:

```java
class CatalogSearchIT {
    @Test
    void searchesCatalog() {
        // Reads shared catalog but forgot @ResourceLock.
    }
}
```

JUnit has no idea the new class touches the catalog; it can run right while a reset is in progress. Therefore, resource locking must be enforced in test architecture conventions, code reviews, and fixture APIs.

### Improving Discoverability

- Store resource keys in shared constants.
- Use base classes/composed annotations where appropriate after verifying inheritance semantics.
- Place short docs near fixture APIs: "every caller must hold lock X."
- Separate state-reset helpers from read-only helpers.
- Prefer fixture APIs that allocate dedicated namespaces so test authors do not have to remember manual locks.

### An Anti-Pattern: Locking Inside a Helper Without Clear Scope

A helper calling `synchronized` on a Java object locks only the helper's internal block, failing to prevent test B from reading intermediate state after A exits the helper while A's scenario continues. To protect **the whole scenario from setup → call → verify → cleanup**, the lock must wrap that entire span, not just a single reset call.

## 26. Multi-Resource Tests: Avoid Wrong Granularity and Deadlocks

An integration scenario may touch multiple shared resources:

```text
Test A: shared DB catalog + shared WireMock payment server
Test B: shared WireMock payment server + shared Redis cache
Test C: shared DB catalog + shared Redis cache
```

Declaring only one lock per test leaves contention on the second resource. List every resource key in the declaration. When combining different locking mechanisms (JUnit locks, SQL row/advisory locks, Java `ReentrantLock`, distributed leases), guard against circular waits.

### Dangerous Circular Wait

```text
Thread A:
  holds Java lock X
  waits for PostgreSQL row Y

Thread B:
  holds PostgreSQL row Y
  waits for Java lock X

→ deadlock or prolonged timeout.
```

The JUnit scheduler manages its own resource locks, yet **cannot detect or resolve all deadlocks across application code and external systems**. Enforce consistent lock ordering, bounded timeouts, and decisive teardown.

### Do Not Hold a JUnit Lock Indefinitely

If a test holds `@ResourceLock` while waiting on a Kafka consumer that never becomes ready, every other test sharing that key stalls. Use readiness/progress observation, `Awaitility`, or bounded `Future.get`/`CountDownLatch.await`, with diagnostics showing exactly which step timed out.

### SQL Deadlocks Are a Different Business Test

If the goal is proving retries on PostgreSQL deadlocks or lock timeouts, **you must run two real transactions** against the contended region. Never wrap both tests/scenarios in a JUnit lock to avoid deadlocks—doing so removes the very failure mode under test.

## 27. Never Use `Thread.sleep` as a Synchronizer

`Thread.sleep(1000)` does not prove a consumer subscribed, a transaction committed, or a queue drained. Slower or faster CI runners produce different outcomes.

### Waiting on a Measurable Condition

```java
import static org.awaitility.Awaitility.await;

await()
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() -> {
        Integer count = jdbcTemplate.queryForObject(
            """
            SELECT count(*)
            FROM enrollment_notifications
            WHERE event_id = ?
            """,
            Integer.class,
            eventId
        );
        assertThat(count).isEqualTo(1);
    });
```

This code requires Awaitility and matching fixture tables/schemas. It serves as an oracle for the consumer's committed DB state, not broker arrival order.

### Holding a Worker in Position Deliberately

```java
CountDownLatch workerStarted = new CountDownLatch(1);
CountDownLatch releaseWorker = new CountDownLatch(1);

executor.execute(() -> {
    workerStarted.countDown();
    try {
        if (!releaseWorker.await(10, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                "Test worker was never released");
        }
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
    }
});

try {
    assertThat(workerStarted.await(
        5, TimeUnit.SECONDS)).isTrue();
    // Inspect state while the worker is guaranteed to be held in place.
} finally {
    releaseWorker.countDown();
}
```

In real tests, await the `Future`/terminal state after releasing the latch and shut down the executor if test-owned. `CountDownLatch` controls when an operation proceeds; it does not replace resource locks across test methods sharing mutable state.

### Choosing Sensible Deadlines

Too-short timeouts flake in CI; too-long timeouts hang suites and obscure diagnostics. Pick deadlines suited to the environment, printing resource keys, current state, pool metrics, group assignments, or transaction IDs on timeout. Never inflate all timeouts to infinity to hide races.

## 28. Teardown Workflow: Locks Only Help If Work Has Stopped

A common failure mode: the JUnit method exits, the lock releases, yet the test's worker/thread/consumer keeps running.

### Ordered Teardown

```text
1. Stop accepting new test work (stop producer / scheduler).
2. Release latches held by the test.
3. Await/cancel running jobs per contract and deadline.
4. Await terminal effects or settle remaining redeliveries.
5. Stop test-owned consumers/listeners.
6. Query final committed state as the oracle.
7. Clean up only test-owned data and topology.
8. Stop/close only resources created by the test.
9. Method exits; only now does the JUnit lock release.
```

Exact ordering varies: some systems must stop listeners before cancelling producers. Yet the invariant holds: **no test actor may keep touching a shared resource after the test releases exclusive access**.

### `finally` Is Mandatory

If an assertion throws mid-test, teardown at the end of the test body will not execute. Use `try/finally`, `@AfterEach`, or extension lifecycles; when holding a lock, cleanup must run while the resource is still protected.

### Never Delete Another Test's Data

Even while holding a JUnit lock, `TRUNCATE` on a shared database can wipe data belonging to **a test in another JVM**. Resource locks reduce intra-engine contention; they do not confer ownership over external data. Clean up strictly by allocated namespace/ID, or use a genuinely exclusive environment.

## 29. End-to-End Example: HTTP API Test Using One External Sandbox Account

Suppose a payment provider sandbox grants only one test account and permits one active session at a time. Each integration test calls the application API, which calls the payment provider and updates `payment_attempt` in PostgreSQL. If two tests run concurrently with the same sandbox credentials, the provider may reject one request or mutate the other's session state.

### Isolation Decisions

1. If multiple sandbox accounts can be created, allocate one per class/test or CI shard.
2. If the provider supports idempotency keys and separate session namespaces, use test-specific keys per contract.
3. If there is **truly only one account**, lock across **every actor** able to touch that account. `@ResourceLock` suffices only when all contenders sit inside the same JUnit Jupiter execution scope.
4. If CI runs parallel forks/jobs, use an exclusive pipeline stage or cross-process coordinator.

### A Resource-Locked Test Skeleton

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;
import org.springframework.boot.test.context.SpringBootTest;

@Tag("integration")
@Tag("external-sandbox")
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class PaymentSandboxIT {

    @Test
    @ResourceLock(
        value = "external:payment:sandbox-single-account",
        mode = ResourceAccessMode.READ_WRITE
    )
    void authorizesPaymentUsingSharedSandboxAccount() {
        UUID requestId = UUID.randomUUID();

        // 1. Send HTTP request to real Spring Boot server.
        // 2. Use provisioned external sandbox account.
        // 3. Assert response per API contract.
        // 4. Query payment_attempt by requestId.
        // 5. Await terminal state, clean up only requestId's data.
    }
}
```

This snippet is a skeleton, not a runnable test without HTTP client/provider configuration/fixtures. Never commit credentials in source or Markdown. Ensure no background scheduler/retry keeps calling the account after the JUnit method returns—otherwise the lock releases too early.

### Independent Oracles

| Layer | Oracle |
| --- | --- |
| HTTP | Status/body/correlation ID |
| External provider | Request ID/transaction reference per sandbox API |
| PostgreSQL | Exactly one committed payment attempt for `requestId` |
| Background worker | Retries/compensation finished before teardown |
| Resource | Account session released or reset per provider contract |

Locking prevents test cross-contamination; it **does not** prove the payment flow is safe under two concurrent user transactions in production. Those are two separate verification requirements.

## 30. Test Matrix: What to Lock vs. What to Isolate

| Resource and action | Preferred solution | When unisolatable | Scope to verify |
| --- | --- | --- | --- |
| PostgreSQL rows by request ID | Unique IDs + owner cleanup | Shared fixed row key | DB transactions + matching JUnit key |
| Truncate/recreate whole table | Dedicated schema/database | Table `@ResourceLock` | No other fork/CI job uses the schema |
| Flyway/Liquibase migration test | Dedicated container/database | Exclusive CI stage | Schema version/lifecycle |
| Redis cache per course | Test key prefix | Same key/DB reset | Redis namespace |
| Redis `FLUSHDB` | Dedicated Redis instance/DB | Lock entire DB | No cross-process writes occurring |
| Kafka event publishing | Unique event IDs/topic/group | Fixed topic/group | Consumer assignments/offsets |
| Kafka delete/recreate topic | Dedicated topic/container | Topic admin lock | Broker metadata and external actors |
| RabbitMQ single-queue consume | Dedicated test queue | Fixed queue lock | Ack/prefetch/in-flight consumers |
| RabbitMQ purge queue | Dedicated queue/virtual host | Exclusive resource lock | No out-of-scope unacked work |
| WireMock mappings | Dedicated server/namespace | Shared server reset lock | Stubs/journal/scenario state |
| Fixed network port | Dynamic port | Host-level coordination | Process/CI host, not just JVM |
| CSV/file path | `@TempDir` | File path lock | OS filesystem/workspace |
| Static singleton map | Dedicated bean/test instance | JVM resource key | Cached contexts/background tasks |
| `Locale.setDefault`/`TimeZone.setDefault` | Inject `Locale`/`Clock`/`ZoneId` | Global JVM lock + restore | Readers must participate too |
| System property | Spring test properties/bean config | JVM property lock + restore | Singleton init behavior |
| Shared container stop/reset | Dedicated container or shared lifecycle | Owner-only teardown | Spring context cache |
| External sandbox account | Account/tenant per shard | Exclusive CI job/distributed lease | Whole system, not just JUnit |
| Production concurrent update | Database invariant/optimistic lock | Never serialize requests | Two independent transactions |

### Decisions to Document in the Test Plan

For every shared resource, record:

1. Resource name and identity.
2. Which tests read, mutate, or stop/delete it.
3. How namespaces/isolation are provisioned.
4. If locked: resource key, access mode, execution scope.
5. Cross-process strategy for build forks and CI shards.
6. Lifecycle owner and teardown sequence.
7. Oracle proving the resource is no longer held after the test.

Simply writing "uses shared Testcontainer" provides insufficient information to approve safe parallel execution.

## 31. Common Mistakes When Fixing Contention

| Anti-pattern | Why is it unsafe? | Replace with |
| --- | --- | --- |
| Adding `@ResourceLock` to only one test | Unannotated tests touching the key still run in parallel | Suite-wide convention |
| Using two different key strings for the same queue | JUnit sees two unrelated resources | Standardized key constants/namespaces |
| Using `"postgres"` key for every test | Serializes even tests with independent schemas | Key scoped to actual mutation |
| Locking only the cleanup line, not the whole scenario | Readers can run while fixtures are mid-flight | Lock setup → verify → cleanup |
| Using `READ` on a test that writes cache | Writers can overlap with readers | `READ_WRITE` or separate state |
| Putting `@Isolated` on every class | Slows CI; masks weak fixture design | Namespaced/test-owned resources |
| Trusting JUnit locks across JVM forks | Each engine has its own lock manager | Per-shard isolation or CI coordinator |
| Assuming locks pause Spring background workers | Workers do not obey JUnit's scheduler | Await terminal state/stop jobs |
| `Thread.sleep` to "wait out contention" | Does not verify real state | Latches/Awaitility/deadlines |
| `TRUNCATE` shared schema for fast cleanup | Wipes other tests' rows | ID-scoped cleanup or dedicated schema |
| Shared `FLUSHDB` in every `@BeforeEach` | Wipes other tests' cache/lock keys | Prefixes or dedicated Redis |
| Global WireMock reset in `@AfterEach` | Breaks active callers in other tests | Dedicated server/shared lock |
| Purging shared production/test Rabbit queue | Drops ready messages for other consumers | Queue per test |
| Recreating Kafka topic with active consumers | Churns metadata/offsets/assignments | Topic per class |
| Reusing fixed Kafka group for test probes | Consumers split partitions; probe misses records | Group ID per test/class |
| Treating `@DirtiesContext` as transaction cleanup | Leaves external broker/DB data intact | Owner-scoped cleanup |
| Stopping shared Testcontainer inside a test method | Other tests still hold connections | Owner-managed lifecycle |
| Mutating global JVM settings without restore | Subsequent tests inherit dirty state | `try/finally` or dependency injection |
| Using a Java mutex to guard a remote sandbox | Other JVMs do not see that mutex | Coordinator / account allocator |
| Locking competing actions in a business race test | Removes the very race under test | Keep real concurrent operations |
| Verifying only HTTP status | Shared side effects/duplicates may remain | DB/broker/external oracles |
| Running parallel tests with fixed IDs | Data collisions | Unique UUIDs/correlation IDs/namespaces |

## 32. Diagnosing Tests That Fail Only in Parallel Mode

### Step 1: Identify Which Tests Contend on the Same Resource

Record:

- Running test class/method.
- Resource key if present.
- PostgreSQL DB/schema/table/tenant/request IDs.
- Kafka topic/partition/group/offset.
- Rabbit queue/consumer tag/delivery state.
- Redis key prefix or logical DB.
- WireMock server port and scenario state.
- **Properly masked** external sandbox account ID.

Never log secrets/tokens or full payloads containing real learner data.

### Step 2: Separate Test Contention from Production Bugs

If tests A and B collide only because both use fixture ID `"fixed-user-1"`, changing fixture IDs resolves it without locking. If two requests for the same user inside **one test** are testing a unique constraint, preserve that concurrency and assert database invariants.

### Step 3: Minimal Isolation Experiments to Pinpoint Scope

| Experiment | If failure disappears | Interpretation |
| --- | --- | --- |
| Run class alone | Yes | Likely shared state with another class |
| Disable JUnit parallel in one fork | Yes | Likely intra-engine race |
| Keep JUnit parallel, disable multi-fork | Yes | Likely cross-fork resource collision |
| Give shards separate databases/schemas | Yes | Likely cross-job fixture collision |
| Unique IDs/topics/queues | Yes | Namespace collision is likely root cause |
| External lock/exclusive CI job | Yes | Unseparable shared external resource |

These are **diagnostic hints**, not absolute causal proof. Timing bugs can disappear when slowed down even when the root cause sits in production code. Use logs, metrics, and fixtures to prove which resource was contended.

### Step 4: Verify After Fixing

Repeat runs with CI-matching JUnit parallelism + build forks, recording counts and diagnostics. Never declare "no longer flaky" after two runs. Tests need explicit invariants, proper teardown, and explainable isolation—not bigger sleeps.

## 33. Refactoring Workflow from Shared State to Test-Owned Resources

### Before

```java
@BeforeEach
void reset() {
    jdbcTemplate.update("DELETE FROM enrollments");
    redisConnection.flushDb();
    wireMockServer.resetAll();
}
```

These three operations wipe state for every test sharing those resources. Locking the whole suite reduces errors but does not scale across CI forks.

### After: With Ownership

```java
record TestScope(
    UUID tenantId,
    UUID courseId,
    String correlationId,
    String redisPrefix
) {
    static TestScope newScope() {
        String runId = UUID.randomUUID().toString();
        return new TestScope(
            UUID.randomUUID(),
            UUID.randomUUID(),
            runId,
            "it:" + runId + ":"
        );
    }
}
```

Fixture helpers accept `TestScope`, seed rows with distinct tenant/course IDs, caches use distinct prefixes, and HTTP clients attach distinct correlation IDs. Teardown:

```java
void cleanup(TestScope scope) {
    jdbcTemplate.update(
        "DELETE FROM enrollments WHERE tenant_id = ?",
        scope.tenantId()
    );

    // Delete only Redis keys under scope.redisPrefix().
    // Stop only this scope's listeners/probes before cleanup.
}
```

This is an illustrative pattern: if schemas have foreign keys/outbox rows, clean up in proper constraint order and avoid deleting data still in use by background workers. Never apply `DELETE WHERE tenant_id` blindly if `tenantId` is shared with other tests or real data.

### When a Test Needs a Completely "Clean" Server

A migration or cache-eviction policy test may genuinely need an empty database/Redis. Provision a **dedicated Testcontainer/schema/DB for that test** instead of halting all other tests. Shared infrastructure works only when tests can scope their state.

## 34. Practice Lab: Making Three Integration Tests Parallel-Safe

### Context

A student enrollment service has:

```text
HTTP POST /api/enrollments
    ↓
EnrollmentService
    ↓
PostgreSQL enrollments + outbox
    ↓
Kafka enrollment-events
    ↓
EnrollmentProjectionListener
    ↓
PostgreSQL enrollment_projection
    ↓
Redis cache course-enrollment-count
```

Three initial test groups:

1. `EnrollmentApiIT`: real HTTP calls, creates enrollment, verifies DB/outbox.
2. `EnrollmentProjectionIT`: publishes Kafka event, awaits projection and cache.
3. `EnrollmentMigrationIT`: truncates projection, runs migration, verifies outcome.

Currently all three share one PostgreSQL schema, one Kafka topic, and one Redis DB, sometimes wiping all resources in `@BeforeEach`. When CI enables parallel execution, tests fail randomly.

### Goals

Refactor so that:

- The first two tests can run in parallel **without locks** thanks to independent fixture data.
- The migration test uses a dedicated schema/container or proven exclusive schedule.
- No consumer receives out-of-scope events.
- No `FLUSHDB` wipes another test's cache.
- Every resource is cleaned up by ownership.
- Newly added tests do not need to guess hidden lock keys.

### Task 1 — Resource Inventory

Build a table with columns: resource ID, shared?, mutable?, owner, isolation strategy, lock key if mandatory, lifecycle/cleanup. Specify both **JUnit engine scope** and **build/CI scope**.

### Task 2 — Fixture Isolation

Allocate unique `tenantId`, `enrollmentId`, and `correlationId`. Filter query assertions by test IDs. Replace `DELETE FROM enrollments` with scoped `WHERE` cleanup or run inside a dedicated schema.

### Task 3 — Kafka and Redis

Include event IDs in payloads/headers and use a dedicated group ID for probes. If topics cannot be changed dynamically, ensure no test resets topics/offsets while others run; separate topics per class where feasible. Redis uses key prefixes from the test scope, avoiding shared `FLUSHDB`.

### Task 4 — Where a Lock Is Genuinely Needed

Suppose the migration test must still truncate a fixed-schema table and cannot yet receive its own schema. Place:

```java
@ResourceLock(
    value = "pg:shared-schema:enrollment-projection",
    mode = ResourceAccessMode.READ_WRITE
)
```

on the migration test; place `READ`/`READ_WRITE` on the exact same key on every other test reading/writing that table within the same engine. If multiple forks/CI shards share the schema, replace this with build-level exclusivity or a dedicated schema. This is a **temporary measure** until the shared schema is eliminated.

### Task 5 — Teardown Testing

Use a latch to hold the consumer mid-processing. In `finally`:

1. Stop new test publishes.
2. Release the latch.
3. Await projection commit or failure within a deadline.
4. Stop test-owned listeners/probes.
5. Delete the scope's rows/Redis keys.

Re-run all three tests in parallel multiple times under CI-matching settings. On timeout, print correlation IDs, topics/groups, and consumer/DB states to diagnose instead of increasing sleeps.

### Task 6 — Cross-Fork

Enable two Gradle test forks or split the suite across two CI shards sharing test infrastructure. Observe that literal `@ResourceLock` does not protect cross-fork. Namespace schemas/topics/queues/Redis prefixes by shard, and verify the suite stops stepping on itself. Never run this experiment against staging or production data.

## 35. Given–When–Then: Lock and Isolation Test Matrix

| Test | Given | When | Then |
| --- | --- | --- | --- |
| `writersDoNotOverlapInOneEngine` | Two tests share key `READ_WRITE` | JUnit runs concurrently | Critical test scenarios do not overlap |
| `readersCanRunTogether` | Two read-only tests on immutable catalog, `READ` | Run together | No unnecessary blocking |
| `writerWaitsForReaders` | `READ` reader is mid-scenario | `READ_WRITE` writer starts | Shared state not mutated while reader holds lock |
| `usesDistinctTenantFixtures` | Two tests share PostgreSQL | Concurrent INSERTs | No ID/data collisions |
| `migrationDoesNotTruncateOtherData` | Migration test has dedicated schema | Runs alongside API test | API data is not wiped |
| `kafkaProbeHasIndependentGroup` | Two tests publish events | Subscribe to same topic | Each probe gets events matching its group/filter |
| `rabbitQueueIsNotPurgedByPeer` | Two separate queue namespaces | One test tears down | Peer's messages remain |
| `wireMockResetIsNotGlobal` | Two server/stub namespaces | One test resets | Peer still receives expected responses |
| `redisKeysAreScoped` | Two prefixes | One test cleans up | Remaining prefix is untouched |
| `restoresJvmDefaultsOnFailure` | Test alters Locale/TimeZone then fails | `finally` executes | Defaults return to baseline |
| `backgroundWorkStopsBeforeRelease` | Test worker still processing | Test tears down | No post-test writes to shared state |
| `sharedContainerOutlivesConsumers` | Spring context uses Testcontainer | Another class starts | Never points at stopped container |
| `crossForkIsolationWorks` | Two JVMs share infrastructure | Run concurrently | Schemas/topics/IDs stay separated |
| `realBusinessRaceStillDetected` | Two HTTP calls share enrollment key | Sent concurrently | Unique/idempotency invariant holds |

### Note on Verifying "Writer Waits for Readers"

Never use `Thread.sleep` and assert exact timings. To verify JUnit scheduling, use latches and metrics logging when readers enter/exit the critical region and when the writer enters, ensuring the test avoids circular dependencies that starve the engine of slots. That is a **mechanism/architecture test**, not business logic to run on every commit.

When checking locks in a real suite, you cannot guarantee JUnit starts two methods simultaneously to observe overlap. Prefer independent fixtures, test-specific correlation IDs, and verifying zero cross-contamination.

## 36. Self-Assessment Questions

1. When can two tests sharing the same database server still run safely in parallel?
2. Why is `TRUNCATE` more dangerous than `DELETE WHERE id = ownId` in parallel CI?
3. What does `@ResourceLock` coordinate, and within what scope?
4. Why is declaring `@ResourceLock` on only one test insufficient?
5. How does `ResourceAccessMode.READ` differ from `READ_WRITE`?
6. If an HTTP GET writes an access count, should that test be considered read-only?
7. How does `@Isolated` differ from a resource key lock?
8. Why does `@Isolated` not automatically clean up singleton/Redis state?
9. Why does test method ordering not substitute for fixture isolation?
10. Why does locking too broadly slow suites without improving correctness?
11. When one method mutates both Redis and WireMock, how should it declare locks?
12. Why does JUnit treat two differently spelled resource keys as unrelated resources?
13. Why is locking by a single row insufficient when another test runs `TRUNCATE` on the whole table?
14. Does `@ResourceLock` prevent another Gradle fork or CI shard from hitting the same database?
15. When should you pick a build-ID-scoped schema/database instead of a distributed lock?
16. Do PostgreSQL advisory locks block transactions that never request the advisory lock?
17. Why are session advisory locks dangerous if a JDBC connection returns to the pool unreleased?
18. Does a JUnit lock automatically wait for `@Async` workers to finish?
19. Why can sharing a Kafka group ID cause two tests to compete for partitions?
20. How do unique event IDs and separate topics/groups support isolation?
21. Does RabbitMQ `purgeQueue` remove messages currently unacked in a consumer?
22. Why can WireMock `resetAll` cause false failures under parallelism?
23. How does `@TempDir` eliminate the need for filesystem locking?
24. Why are dynamic HTTP ports usually better than locking a fixed port?
25. What are the benefits of injecting `Locale`/`Clock` instead of mutating `Locale.setDefault`?
26. Is `@DirtiesContext` a JUnit lock? Does it clean Kafka topics?
27. Why must Testcontainers lifecycles align with the Spring context cache?
28. How does test resource locking differ from business `SELECT FOR UPDATE`/optimistic locking?
29. Why must you avoid using resource locks to eliminate concurrency in race-condition tests?
30. In what order should you diagnose a test that passes alone yet fails in parallel?
31. Why are timeouts and `finally` cleanup critical while a test holds a resource key?
32. In what cases must exclusivity be enforced at the CI level rather than in JUnit?

## 37. Review Checklist Before Enabling Parallel Integration Tests

- [ ] Identity/owner defined for every shared mutable resource.
- [ ] Shared server distinguished from shared data; never locked solely over a shared JDBC URL.
- [ ] Prefer dedicated IDs, tenants, schemas, topics, queues, prefixes, and file paths.
- [ ] Avoid resetting whole DBs/Redis/brokers/stub servers in shared `@BeforeEach`.
- [ ] Cleanup deletes only test-owned data and topology.
- [ ] Shared auto-generated IDs/sequences are never used as the sole fixture oracle.
- [ ] JUnit parallel execution is enabled and verified in build/test reports.
- [ ] JUnit mode, class/method annotations, and lifecycles reviewed.
- [ ] `@ResourceLock` keys reflect real resources, not test class names.
- [ ] Every test reading/writing the same resource inside the engine uses the exact same key.
- [ ] `READ` is used strictly for operations that never mutate related state.
- [ ] `READ_WRITE` is used for resets/mutations requiring exclusivity.
- [ ] Locks cover the minimal region, avoiding needless serialization of the entire suite.
- [ ] Any `@Isolated` usage documents its resource reason and a scope-reduction plan where feasible.
- [ ] JUnit locks are never used to hide production race conditions that need testing.
- [ ] Tests never depend on method execution order to seed fixtures.
- [ ] Accounted for Maven/Gradle forks and CI shards not sharing JUnit locks.
- [ ] Shared external accounts have an allocator/coordinator/exclusive job when needed.
- [ ] PostgreSQL migration/DDL tests have dedicated databases/schemas or exclusive schedules.
- [ ] Never call `TRUNCATE` on a schema used by multiple test processes.
- [ ] Kafka test probes use separate topics, group IDs, and event IDs.
- [ ] Never reset Kafka offsets/topics while another consumer is running.
- [ ] RabbitMQ queues/consumers/delivery states are isolated by topology.
- [ ] Never purge a RabbitMQ queue shared with other tests or processes.
- [ ] Redis key prefix/DB strategy is explicit; avoid uncontrolled `FLUSHDB`.
- [ ] WireMock stubs/scenarios/journals are never reset mid-call by other tests.
- [ ] Filesystem uses `@TempDir` or dedicated workspaces wherever possible.
- [ ] Network listeners use dynamic ports; fixed ports have matching host-level coordination.
- [ ] Global JVM defaults/system properties are restored in `finally`.
- [ ] `ThreadLocal`/MDC/`SecurityContext` are cleared after every task; leaks are never hidden behind locks.
- [ ] Mock bean/reset lifecycles do not break tests sharing a cached `ApplicationContext`.
- [ ] Spring context cache and Testcontainers lifetimes are managed consistently.
- [ ] Never stop a container/broker/client still owned or used by another test.
- [ ] Async jobs/listeners have a terminal-state oracle before the test method returns.
- [ ] Teardown releases latches, cancels/awaits workers, and cleans up within bounded deadlines.
- [ ] Never use `Thread.sleep` instead of readiness/commit/ack signals.
- [ ] Test assertions filter by specific `requestId`/`eventId`/`tenantId`.
- [ ] Assertions verify committed DB/broker side effects, not just HTTP success.
- [ ] Business race tests still create genuine contention via independent threads/transactions.
- [ ] Cross-fork/parallel CI runs use namespace-separated infrastructure.
- [ ] CI collects useful logs/metrics while masking secrets and sensitive info.
- [ ] Legacy locks document owner, scope, rationale, and refactor conditions.

## 38. Summary

**Locking resources that cannot be safely shared** is a test-scope management measure, not a replacement for fixture isolation or fixing product concurrency bugs. Before applying `@ResourceLock`, identify the contended resource, which actors can mutate it, the scope of those actors, and whether state can be separated by ID/schema/topic/queue/port/path instead.

In JUnit Jupiter, `READ` allows compatible readers to run together, whereas `READ_WRITE` demands exclusivity against test nodes declaring the same key. `@Isolated` helps when an entire class touches hard-to-split global state. Yet JUnit locks do not cross JVM forks, CI shards, external processes, or background tasks still alive after a method returns. For truly shared cross-process resources, provision distinct namespaces or enforce exclusive coordination at the appropriate infrastructure/CI layer.

A reliable integration test suite combines **owner-scoped fixtures, properly scoped locks, real transaction and broker semantics, deadline-bounded teardown, and independent API/DB/messaging oracles**. With the right boundaries, tests stop stepping on each other, retain strong parallel performance, and never mask the race conditions the system needs to catch.
