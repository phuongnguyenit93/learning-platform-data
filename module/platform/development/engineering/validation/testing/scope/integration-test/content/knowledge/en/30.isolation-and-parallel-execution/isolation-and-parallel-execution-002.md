# Creating Dedicated Namespaces for Databases, Caches, Brokers, and Filesystems

## 1. The Problem: Why Do Integration Tests Pass Alone Yet Fail in Parallel?

Suppose two tests run concurrently in a learning platform. Test A calls the student enrollment API and verifies that PostgreSQL has an `enrollment` record, Kafka has an `EnrollmentCreated` event, Redis has a projection, and the filesystem has a certificate file. Test B verifies that enrolling in a closed course must be rejected without creating any record or event.

When run independently, both tests pass. When JUnit, Gradle, or CI runs them in parallel, failures start appearing: test B receives A's event because they share a Kafka topic/group; test A misses its cache entry because B called `FLUSHDB`; tables are wiped because one test ran `TRUNCATE`; two jobs both write `build/output/report.csv`; or a cached Spring context holds a `DataSource` pointing to a stopped Testcontainers instance.

These symptoms can mimic production race conditions, yet the cause often lies in **shared test fixtures and resources**. To verify real interactions across APIs, services, databases, messaging, and external dependencies while keeping CI stable, each test needs **its own namespace and clear ownership**.

This lesson belongs to the **Isolation and Parallel Execution** chapter of the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module. The module teaches how to design integration tests using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation. Here, a namespace is more than just picking different names: it is a way to design **the scope of reads, writes, observations, and cleanup** so one test never breaks another.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish a test namespace from a business tenant, business key, and correlation ID.
2. Choose row, schema, database, container, or CI-environment isolation for each kind of test.
3. Generate unique, valid resource names for PostgreSQL, Redis, Kafka, RabbitMQ, and the filesystem.
4. Provision namespaced fixtures and verify outcomes post-commit in a separate transaction.
5. Configure cache key prefixes, Kafka topics/groups, RabbitMQ queues/bindings, and output paths for the right test owner.
6. Avoid destructive actions on shared resources: `TRUNCATE`, `FLUSHDB`, queue purging, topic deletion, or deleting parent root directories.
7. Coordinate Spring TestContext, Testcontainers, JUnit parallel execution, and background workers without leaking state.
8. Actively verify that **cleanup of test A does not affect test B**.

## 2. A Namespace Is a State Ownership Contract

In a test, a *namespace* is a set of conventions identifying which data and resources belong to a single test owner. Example:

```text
CI run:      ci-298
Test token:  f0b23acb...

PostgreSQL:  schema it_f0b23acb...
Redis:       it:f0b23acb...:course:c-17
Kafka:       topic it.enrollments.f0b23acb...
             group it.observer.f0b23acb...
RabbitMQ:    queue it.notifications.f0b23acb...
Filesystem:  <test-temp-root>/f0b23acb.../
Object store:integration/ci-298/f0b23acb.../
```

Each resource shares the same *token* while following its own naming rules. Not every system accepts the same characters or lengths.

A useful namespace must answer:

- **Who creates?** Test method, test class, Spring context, CI worker, or suite?
- **Who may modify?** One test or a coordinated group of tests?
- **Who may observe?** Which exact resource should the observer inspect?
- **Who cleans up?** Only the owner, after all jobs/consumers have stopped using the resource.
- **How long does it live?** Until the end of the operation, method, class, context, CI job, or container?
- **What if it crashes?** Is there a TTL, ephemeral environment, or run-ID-based reaper?

**Note:** dedicated prefixes/schemas/topics are primarily *logical isolation for testing*, not a security boundary. PostgreSQL schemas require proper roles/ACLs to isolate permissions; Redis prefixes do not stop a client with full-database privileges from reading other keys; Kafka topics require ACLs if used for data protection. Namespaces do not replace production authentication, authorization, and tenant access control.

## 3. Namespaces Differ from Tenants and Business Operation IDs

Three identifier layers are frequently confused:

| Identifier | Role | Example |
| --- | --- | --- |
| **Test namespace** | Isolates state between tests | `it_8e9f...` |
| **Tenant ID** | Partitions business data and security boundaries | `tenant-school-42` |
| **Operation/event ID** | Identifies a single logical action across retries and messages | `enroll-op-123` |

One test can verify **two tenants A and B inside the same namespace** to catch cross-tenant data leaks. Another test can send **two requests with the same business key** inside one namespace to test idempotency or race conditions. Conversely, two separate tests must never accidentally share fixture/operation IDs.

Never trust a client-supplied `X-Test-Run` or namespace name to grant tenant access. Authorization must come from the real principal and authorization rules. Correlation IDs are strictly for observability.

## 4. Choosing Namespace Granularity by Mutation Scope

| Level | Ownership unit | Use when | Remaining risk |
| --- | --- | --- | --- |
| **Operation** | Single request, job, or event | Asserting retries/idempotency, querying by ID | App context and broker remain shared |
| **Test method** | Single `@Test` | Per-method fixtures/Redis keys/files | Spring singletons may still be shared |
| **Test class/context** | Group of methods | DataSource/schema/topic/cache manager configured at startup | Methods in the same class must not reset each other's data |
| **CI worker/JVM** | Single Gradle test worker | Separating resources across processes | Methods inside the JVM still need separate IDs |
| **CI job/run** | Single job/shard | Shared broker/DB in CI | Multiple classes still contend unless further separated |
| **Container** | Dedicated DB/broker/Redis instance | Testing instance-wide config changes, network chaos, restarts | Higher CPU, memory, and startup cost |

**Principle:** pick the cheapest granularity that still isolates the mutations the test will actually perform. Two CRUD tests generating distinct row IDs can share a PostgreSQLContainer. However, tests that restart a broker, flush all of Redis, or run destructive migrations must not affect another test's container.

### Three Axes Must Align

1. **Data:** which owner do rows, keys, topics, queues, and file paths belong to?
2. **Configuration:** which namespace do the DataSource, CacheManager, listeners, and storage root use?
3. **Lifecycle:** how long do beans, containers, and background workers stay alive?

If you only change IDs in fixtures while a Spring bean still writes to the same file path or the same Kafka topic, the test is not yet fully isolated.

## 5. Building a Safe Namespace Generator in Java

You can standardize naming with a format-validated UUID. Java 17+ example:

```java
import java.util.UUID;

public record TestNamespace(String token) {

    public TestNamespace {
        if (token == null || !token.matches("[0-9a-f]{32}")) {
            throw new IllegalArgumentException("Invalid token");
        }
    }

    public static TestNamespace create() {
        return new TestNamespace(
            UUID.randomUUID().toString().replace("-", ""));
    }

    public String pgSchema() {
        return "it_" + token;
    }

    public String redisPrefix() {
        return "it:" + token + ":";
    }

    public String kafkaTopic(String purpose) {
        return "it." + validPurpose(purpose) + "." + token;
    }

    public String kafkaGroup(String purpose) {
        return "it.group." + validPurpose(purpose) + "." + token;
    }

    public String rabbitQueue(String purpose) {
        return "it." + validPurpose(purpose) + "." + token;
    }

    public String fileSegment() {
        return token;
    }

    private static String validPurpose(String purpose) {
        if (purpose == null ||
                !purpose.matches("[a-z0-9-]{1,24}")) {
            throw new IllegalArgumentException("Invalid purpose");
        }
        return purpose;
    }
}
```

A PostgreSQL schema name `it_` + 32 hex characters is 35 ASCII bytes long, well below the default 63-byte identifier limit. Topic/group and queue names use short, validated purposes. Generating a UUID per **owner** prevents collisions across multiple JVMs/CI shards in practice; do not hard-code a short string like `test1` for all runs.

### Token Rules

- A test class/context can keep a fixed token for its entire lifetime.
- Each test method uses its own operation ID within that context namespace.
- Retries of the **same operation** keep the same operation ID/idempotency key; never generate a new namespace on each attempt.
- If a resource name has length limits, use a token/hash with sufficient entropy and respect byte limits.
- CI run/shard IDs are great for diagnostics but are insufficient to prevent collisions if two retry jobs reuse an ID; add a UUID.
- Never embed names, emails, account numbers, or sensitive data in resource names or logs.

## 6. Namespace Map Across Boundaries

```mermaid
flowchart LR
    T["JUnit test namespace"] --> API["Enrollment API"]
    API --> DB[("PostgreSQL schema/rows")]
    API --> CACHE[("Redis key prefix")]
    API --> OUT["Outbox publisher"]
    OUT --> K["Kafka topic/group"]
    OUT --> R["RabbitMQ exchange/queue"]
    API --> FS["Export root / object prefix"]
    DB --> A["DB assertions by operation ID"]
    CACHE --> B["Cache oracle by key"]
    K --> C["Observer by topic/event ID"]
    R --> D["Observer by queue/event ID"]
    FS --> E["File oracle by path"]
```

Not every application uses both Kafka and RabbitMQ simultaneously; the diagram shows how to apply the same principle to each messaging system. If a test has multiple dependencies, each boundary needs its own resource name, configuration source, readiness condition, and cleanup procedure.

## 7. PostgreSQL: Three Isolation Models

### Model A — Row-Level Isolation

Each test creates fresh tenant/student/course/operation IDs, and every query/cleanup filters by them. Example:

```sql
SELECT COUNT(*)
FROM enrollments
WHERE tenant_id = :tenantId
  AND student_id = :studentId
  AND course_id = :courseId;

SELECT COUNT(*)
FROM outbox_events
WHERE operation_id = :operationId
  AND event_type = 'EnrollmentCreated';
```

**Pros:** very fast when a PostgreSQL container is shared; suits most API/service integration tests. **Limits:** schemas, migrations, sequences, locks, global seed rows, and connection pools remain shared.

### Model B — Schema-per-Class/Context

Tests share one PostgreSQL server, but each Spring context has its own `it_<token>` schema:

```text
PostgreSQLContainer
  database integration
    schema it_aaa... / enrollments, outbox_events
    schema it_bbb... / enrollments, outbox_events
```

**Pros:** stronger separation of tables/sequences/views. **Limits:** server config, roles, extensions, and CPU/connection pools remain shared. Flyway/Liquibase must run against the right schema, and JDBC clients must use the right `currentSchema`/`search_path`.

### Model C — Dedicated Database/Container

Use when tests need `DROP DATABASE`, PostgreSQL restarts, breaking migration experiments, role/permission changes, or DB-level network faults. Higher cost, narrowest blast radius.

| Test objective | Appropriate isolation level |
| --- | --- |
| Create/update enrollment via HTTP | Separate row IDs |
| Multi-table integration with custom seeds | Row-level or schema |
| Comparing migration/schema versions | Dedicated schema/container |
| Testing PostgreSQL outage/restart | Dedicated container |
| Testing cross-schema access control | Real roles/ACLs, usually dedicated schema/DB |
| Running tests across CI jobs sharing one server | Different namespace token per job/test |

## 8. PostgreSQL: Configuring the Schema Properly on Spring DataSource

For schema-per-context, you must **create the schema before migrations/beans start** and bind it to the right DataSource. JUnit/Spring TestContext + Testcontainers skeleton example:

```java
import java.sql.DriverManager;
import org.junit.jupiter.api.AfterAll;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;

@SpringBootTest
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class SchemaIsolatedIT {

    static final TestNamespace NS = TestNamespace.create();

    static final PostgreSQLContainer<?> PG =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("integration");

    static {
        PG.start();

        try (var conn = DriverManager.getConnection(
                    PG.getJdbcUrl(), PG.getUsername(), PG.getPassword());
             var stmt = conn.createStatement()) {

            // Name is internally generated and validated; takes no external input.
            stmt.execute("CREATE SCHEMA " + NS.pgSchema());

        } catch (Exception ex) {
            PG.stop();
            throw new ExceptionInInitializerError(ex);
        }
    }

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry r) {
        r.add("spring.datasource.url", () -> {
            String url = PG.getJdbcUrl();
            return url + (url.contains("?") ? "&" : "?")
                    + "currentSchema=" + NS.pgSchema();
        });
        r.add("spring.datasource.username", PG::getUsername);
        r.add("spring.datasource.password", PG::getPassword);

        // Only if the project uses Flyway.
        r.add("spring.flyway.schemas", NS::pgSchema);
        r.add("spring.flyway.default-schema", NS::pgSchema);
    }

    @AfterAll
    static void stopOwnedPg() {
        PG.stop();
    }
}
```

**Implementation notes:**

- This is an illustrative structure. The project must have real migrations/schemas, compatible dependencies, and suitable security/fixture setup.
- Each class in this example owns its own container. If sharing a container across a suite, create a suite-level owner and do not stop it from a single class.
- `@DirtiesContext` prevents the Spring context from being cached into another class with clients pointing at a stopped container. Still, background tasks must be stopped before stopping the container.
- `currentSchema` in the JDBC URL applies when connections are created. Never execute `SET search_path` on a pooled connection and return it to the pool without guaranteed reset.
- For SQL identifiers, never concatenate user input; here `pgSchema()` builds strictly from a validated hex token.
- Tests must verify that the DataSource actually uses the expected schema, not merely that the property was registered.

Verification query example:

```sql
SELECT current_schema();

SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_name = 'enrollments'
  AND table_schema = :expected_schema;
```

If application SQL hard-codes `public.enrollments`, a new test schema will not isolate data even when the URL specifies `currentSchema`.

## 9. Database Transactions, Committed Fixtures, and Teardown

A problem often mistaken for an isolation bug is an **uncommitted** fixture. With `@SpringBootTest(webEnvironment=RANDOM_PORT)`, the HTTP server handles requests on a different thread/transaction. `@Transactional` on the test method does not let the server see uncommitted data from the test thread; end-of-test rollback also does not undo records committed by the server or a consumer.

Integration test workflow with a real DB:

1. Allocate distinct tenant, student, course, and request IDs.
2. Create fixtures in a committed transaction.
3. Call the real API or publish a real event.
4. Await the terminal state of jobs/outbox/consumers if asynchronous.
5. Query the DB on an independent transaction/connection and filter by ID.
6. Stop related tasks, then clean up exact fixture IDs respecting foreign keys.
7. Only then close the owner's schema/container.

**Avoid** `TRUNCATE enrollments CASCADE` or `repository.deleteAll()` on a shared schema/DB. Another test may be actively processing its rows. If migrations, extensions, or DDL require database-wide structural changes, escalate isolation to a dedicated schema/container.

### Also Namespace Outbox/Projection Tables

Not only `enrollments`, but also `outbox_events`, deduplication tables, notification projections, and audit rows must carry business IDs/namespaces sufficient to distinguish owners. An outbox publisher may update or delete rows after publishing; negative assertions like "outbox count=0" require an audit/broker boundary if the schema does not retain history.

## 10. Redis: Namespaced Key Prefixes

Redis keys should carry both business dimensions and the test dimension. Example:

```text
it:<testToken>:tenant:<tenantId>:course:<courseId>
it:<testToken>:tenant:<tenantId>:student:<studentId>
it:<testToken>:job:<jobId>
it:<testToken>:lock:<operationId>
```

Example with Spring Data Redis:

```java
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;
import static org.junit.jupiter.api.Assertions.*;

void checkOwnedCache(
        StringRedisTemplate redis, TestNamespace namespace) {

    String key = namespace.redisPrefix() + "course:c-42";

    redis.opsForValue().set(key, "OPEN", Duration.ofMinutes(5));

    assertEquals("OPEN", redis.opsForValue().get(key));

    redis.delete(key);
    assertNull(redis.opsForValue().get(key));
}
```

This snippet illustrates key management. In a **service integration test**, call the real service and verify it actually uses this prefix rather than only testing `RedisTemplate` directly.

### Common Pitfalls

- The test adds a prefix when querying Redis manually, while the application's `@Cacheable` uses `CacheManager` to write `courseDetails::42`, so two tests still collide.
- Test B calls `FLUSHDB`/`FLUSHALL` during cleanup, wiping A's keys.
- Multiple tests share the same `RedisCacheManager` with `@CacheEvict(allEntries=true)`, clearing the whole cache region.
- Client pool uses the wrong DB index; Redis Cluster has restrictions on `SELECT` logical databases.
- TTL is too short, causing keys to expire naturally before assertions, mistaken for deletion by another test.

### Redis Cleanup

Prefer tracking the exact list of keys created by the test and calling `DEL` on only those keys. If using prefix + `SCAN`, ensure the prefix belongs to a single owner, stop writers before scanning, and remember `SCAN` is not a consistent snapshot under concurrent writes. TTL is a **fallback cleanup mechanism after a CI crash**, not a replacement for deterministic cleanup.

Redis Cluster uses hash slots: multi-key operations require keys to map to the same slot. If using `{...}` hash tags, pick tags per namespace/related data group; do not use a single global tag across the entire test suite.

## 11. Spring Cache Needs Namespacing in CacheManager Configuration

`@Cacheable`, `@CachePut`, and `@CacheEvict` can generate keys via a `CacheManager`/custom `KeyGenerator`. To isolate properly:

- Configure the cache name/prefix in `RedisCacheConfiguration` or the `KeyGenerator` actually used by the application.
- Keep the prefix stable for the lifetime of the Spring context.
- If the application holds a local Caffeine cache, that context/singleton cache also needs an appropriate lifecycle.
- If a test evicts an entire region, allocate a dedicated region or disallow parallel execution with tests using the same region.
- Verify that cache keys include tenant/user dimensions whenever data is permission-dependent.

A test namespace does not fix a business cache key bug that omits the tenant. You still need dedicated cross-tenant tests to ensure cached responses never leak between users.

## 12. Kafka: Separating Topics, Consumer Groups, and Event Identity

Kafka has multiple layers of state. Understand the distinctions carefully:

| Component | Nature | Used to isolate |
| --- | --- | --- |
| Topic | Append-only record log by partitions | Separating records per test/suite |
| Consumer group | Offsets and partition distribution across consumers | Separating observer/listener state |
| Event ID | Logical business event in payload/header | Distinguishing effects/retries |
| Transactional ID | Identity for transactional producers | Avoiding fencing across producer instances |
| Retry/DLT topic | Retry/failure stream | Needs the same namespace as the main topic |

**A separate group ID does not mean separate data.** Two different consumer groups reading the same topic both see each other's records. **A shared group ID** causes consumers to split partitions, so one test may miss the message it expects.

Strategies:

- **Topic-per-class:** easy to observe exact records; fits consumer tests, negative assertions, and rollback/publish checks.
- **Topic-per-CI-job:** reduces topic count, though methods still need unique event IDs.
- **Shared topic + event ID + independent observer:** cheap, but requires awareness of partitions/offsets and never resetting the topic between tests.
- **Dedicated container:** when tests change broker configs, stop the broker, or inject network chaos.

### Namespaced Topic Creation

```java
import java.util.List;
import java.util.Map;
import java.util.concurrent.TimeUnit;
import org.apache.kafka.clients.admin.Admin;
import org.apache.kafka.clients.admin.AdminClientConfig;
import org.apache.kafka.clients.admin.NewTopic;

void createTopic(String bootstrapServers, TestNamespace ns)
        throws Exception {

    String topicName = ns.kafkaTopic("enrollment");

    try (Admin admin = Admin.create(Map.of(
            AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG, bootstrapServers))) {

        admin.createTopics(List.of(
            new NewTopic(topicName, 1, (short) 1)))
            .all()
            .get(10, TimeUnit.SECONDS);
    }
}
```

After creating a topic, the application/observer must wait for metadata, leader election, and proper listener assignment. Spring `@KafkaListener` typically binds its topic from configuration at context startup; mutating a test variable after startup will not automatically re-subscribe the listener to a new topic.

When using Spring Kafka retry topics/DLTs, verify that all generated companion topics also reside within the namespace, preventing test A's error events from landing in a shared DLT watched by test B.

## 13. Kafka: Observer Readiness and Negative Assertions

A `consumer.poll(Duration.ofMillis(100))` returning empty does not prove nothing was published:

- The consumer may not have partition assignments yet.
- The consumer's start offset may be after the sent record.
- Another test's consumer in the same group may have consumed the record.
- The consumer may be reading the wrong topic.
- The producer/worker may publish after the poll timestamp.
- The record may be on a partition the observer is not watching.

Reliable flow:

```mermaid
sequenceDiagram
    participant T as JUnit
    participant K as Namespaced Kafka topic
    participant O as Test observer group
    participant APP as Application
    participant DB as PostgreSQL/outbox

    T->>K: Create topic
    T->>O: Subscribe and await assignment
    O-->>T: Ready at known offset
    T->>APP: Trigger operationId
    APP->>DB: Commit enrollment/outbox
    APP->>K: Publish eventId
    K-->>O: Record observed
    T->>O: Await expected event or boundary
    T->>DB: Check durable final state
    T->>K: Cleanup after publisher/consumers stop
```

When asserting "no event was published," you need a **completion boundary** for the request, outbox publisher/retry, and observer coverage. A marker on the same partition can confirm the observer read past records appended before the marker **on that partition**, but it does not guarantee anything about other partitions or a producer publishing later.

Kafka at-least-once semantics can redeliver messages; business idempotency tests must assert **one logical effect**, not assume a single physical delivery.

## 14. RabbitMQ: Vhosts, Exchanges, Queues, and Routing Keys

RabbitMQ differs from Kafka in routing and acknowledgement semantics. Each test owner can use:

```text
vhost     /it-ci-298         (if permitted to create vhosts)
exchange  it.enrollment.<token>
queue     it.enrollment.<token>
routing   it.enrollment.<token>
dlq       it.enrollment.<token>.dlq
```

Levels:

- **Vhost:** logical metadata/ACL partition; creating vhosts usually requires admin permissions.
- **Exchange:** where publishers send messages.
- **Binding/routing key:** path routing messages to queues.
- **Queue:** where consumers pull messages; two consumers on the same queue are competing consumers.
- **DLX/DLQ:** dead-letter path, which also needs namespacing when testing failures/retries.

If two tests bind **two distinct queues** to the same exchange with matching routing, each queue can receive a copy of the same message. If they share **the same queue**, each message is normally delivered to one of the competing consumers rather than broadcast to all.

### Verifying Real Routing

1. Declare namespaced exchange/queue/binding.
2. Configure application publisher/listener to use those exact names.
3. Wait until the consumer is genuinely ready.
4. Send a positive control carrying an event ID.
5. Observe the message and its side effects.
6. For negative cases, do not treat queue depth == 0 as sole proof, since the message may have been acked, expired, or misrouted.
7. Stop consumers before deleting test-owned queues/bindings/exchanges.

Never call `purgeQueue` or `deleteExchange` on shared resources in `@AfterEach`.

## 15. Filesystem: Use `@TempDir` Instead of Fixed Output Paths

JUnit Jupiter `@TempDir` creates a dedicated directory scoped by how it is injected. Example:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ExportNamespaceTest {

    @Test
    void storesReportUnderOwnedRoot(@TempDir Path tempRoot)
            throws Exception {

        TestNamespace ns = TestNamespace.create();
        Path ownedRoot = Files.createDirectory(
            tempRoot.resolve(ns.fileSegment()));

        Path report = ownedRoot.resolve("report.csv");

        Files.writeString(report, "student,course\ns1,c1\n",
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE_NEW);

        assertTrue(Files.exists(report));
        assertEquals(2, Files.readAllLines(report).size());
        assertTrue(report.toAbsolutePath().normalize()
            .startsWith(ownedRoot.toAbsolutePath().normalize()));
    }
}
```

This tests a filesystem fixture, not an integration test of `ExportService`. To test the real service, configure the application's storage bean/adapter to use `ownedRoot` and then invoke the export API/job.

### Lifetime Notes

- If `ExportStorage` is a singleton reading `app.export.root` when the Spring context starts, allocate a root per-context/class rather than mutating a global property across methods.
- If an export worker runs asynchronously, await the Future/job status and close streams before JUnit cleans up `@TempDir`.
- On Windows, unclosed file handles can cause cleanup to fail.
- `Files.createTempDirectory`/`CREATE_NEW` is safer than checking `exists` and then creating a file, which has a race.
- With multiple JVMs sharing a workspace, a filename like `build/export.pdf` still collides. Use a separate temp root per worker/test token.

### Preventing Path Traversal

```java
Path resolveWithin(Path root, String suppliedName) {
    Path base = root.toAbsolutePath().normalize();
    Path path = base.resolve(suppliedName).normalize();
    if (!path.startsWith(base)) {
        throw new IllegalArgumentException("Path escapes test root");
    }
    return path;
}
```

`normalize()+startsWith()` structurally blocks `..` traversal, yet it is **insufficient** against symlinks or TOCTOU if another actor can create symlinks inside the root. Untrusted inputs require additional symlink/filesystem-permission checks or secure directory operations.

**Never delete parent directories** like `build/`, `temp/`, or CI-shared roots. Clean up only the root allocated to the test owner.

## 16. Object Storage: Prefix-per-Test or Bucket-per-Test

With MinIO/S3-compatible storage, you can choose:

```text
bucket: integration-test
prefix: ci/<run-id>/it/<token>/
    exports/<job-id>.csv
    certificates/<certificate-id>.pdf
```

- **Prefix-per-test:** lightweight and sufficient for key-scoped put/get/list/delete if the adapter respects the prefix.
- **Bucket-per-test:** appropriate for testing bucket ACLs/lifecycles/policies, though higher overhead and quota usage.
- **Container-per-test:** needed when testing outages or storage-wide destructive configs.

Verify the exact object key, MIME/metadata/checksum if required by the contract, and state after worker commit. For rejected uploads, assert **no object exists under the right prefix** after completion, rather than only asserting a 4xx API status.

Never call "empty bucket" on a shared bucket. Incomplete multipart uploads may need separate cleanup; lifecycle and eventual behavior vary by storage backend. Storage server clocks govern object TTLs/presigned expiry, not Spring's fake `Clock`.

## 17. HTTP Stubs Must Also Have a Namespace/Owner

Even when addressing databases, caches, brokers, and filesystems, tests can still become flaky due to HTTP mocks:

```java
@BeforeEach
void reset() {
    sharedWireMock.resetAll();
}
```

If test A is calling the stub while test B calls `resetAll`, A gets an unexplained 404. Options:

- WireMockServer-per-class with `dynamicPort()`, configuring clients via `@DynamicPropertySource`.
- If sharing a server, match URL/header/body by operation ID or namespace and **never call `resetAll`** while other tests are active.
- With Toxiproxy, create separate proxies/toxics per client or class; latency or network cuts on a shared proxy affect all traffic traversing it.
- Positive controls must flow through the application's real gateway, not just a test client calling WireMock directly.

Verifying 0 HTTP requests proves little if the application is pointing at a different endpoint. Namespaces must be verified along the **actual connection path**.

## 18. Spring TestContext Cache and Dynamic Configuration

Spring TestContext can cache `ApplicationContext` across test classes with similar configurations. A context typically retains:

- `DataSource`/Hikari pool and JDBC URL/schema.
- `RedisCacheManager`/RedisConnectionFactory and key prefix.
- Kafka factories/listeners, topics, and consumer groups.
- Rabbit listeners and exchange/queue bindings.
- Singleton storage root, executors, and background tasks.

`@DynamicPropertySource` registers values when creating the context; it is **not** a mechanism to change topic names, root paths, or connections of already-initialized beans after startup. If test class A initializes a context pointing to container A, and container A stops, class B reusing that context with clients pointing at stale endpoints will fail.

### Suitable Designs

1. **Namespace-per-context:** topic, Redis prefix, DB schema, and export root stay fixed for the context lifetime; methods use distinct business IDs.
2. **Container-per-context:** container lives with the context; when resources stop, do not reuse the context (`@DirtiesContext` when needed).
3. **Container-per-suite:** keep the container alive long enough for all contexts using it; each context/test uses its own namespace.
4. **Operation-level namespace:** viable only if the application is designed to derive IDs from each request/job in a thread-safe manner without mutating global DataSource or listener configurations.

Never overwrite a static `currentTestNamespace` field while parallel Spring tests share the same context.

## 19. Testcontainers: Share Containers, Isolate State

Testcontainers provides real PostgreSQL, Kafka, Redis, RabbitMQ, and many other services. Sharing containers saves startup time, but it never replaces namespacing.

| Infrastructure | Safe to share when | Dedicated container preferred when |
| --- | --- | --- |
| PostgreSQL | Schemas/rows separated, safe migrations, no restarts | Destructive DDL, DB outages |
| Redis | Distinct prefixes/TTLs, no FLUSHALL | Global eviction tests, restarts/configs |
| Kafka | Separate topics/groups/event IDs, no broker config changes | Broker downtime/destructive rebalances |
| RabbitMQ | Separate queues/vhosts/bindings, no shared resource purging | Broker outages/global policies |
| MinIO | Properly scoped buckets/prefixes/ACLs | Outages or breaking bucket policies |

When a static `@Container` is stopped by the extension after one class while the Spring context still caches producer/connection factories, the next class may hit `Connection refused`. Align container lifetime with the suite/context or use `@DirtiesContext` so contexts are not improperly reused.

Reusing containers across CI runs can preserve old data. Clean up by token, use TTLs, or use ephemeral environments; never assume a database/topic is empty just because a test started.

## 20. JUnit Parallel Execution and Limitations of ResourceLock

JUnit Jupiter can be configured as:

```properties
junit.jupiter.execution.parallel.enabled=true
junit.jupiter.execution.parallel.mode.default=concurrent
junit.jupiter.execution.parallel.mode.classes.default=concurrent
```

`@Execution(SAME_THREAD)`/`@Execution(CONCURRENT)` controls scheduling within JUnit. `@ResourceLock` coordinates tests sharing a resource inside the launcher:

```java
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;

@ResourceLock(
    value = "legacy-global-redis-admin",
    mode = ResourceAccessMode.READ_WRITE)
class LegacyRedisAdminIT {
    // Cannot yet be namespaced; coordinated inside the JUnit process.
}
```

**Important:** `@ResourceLock` is not a distributed lock across two Gradle fork JVMs, two CI shards, or external service processes. If multiple JVMs access the same Redis/DB/file root, you must use distinct namespaces, real inter-process locking when needed, or separate jobs.

Disabling all parallelism helps diagnostics, but it should not replace fixing shared fixtures. Production still handles concurrent requests; your test suite needs to prove invariants under those conditions.

## 21. CI Workers, Shards, Processes, and Cross-Run Collisions

Suppose a pipeline has two Gradle workers running the same class:

```text
ci-run-298
  worker-A / JVM-A -> EnrollmentIT
  worker-B / JVM-B -> EnrollmentIT
```

If the token is merely the class name or a one-second timestamp, they can generate the exact same schema/topic/file path. Generating a UUID per owner prevents this in practice. You can still include `CI_RUN_ID`, shard, and JVM ID in logs, but do not treat them as the sole source of uniqueness.

Never use PID as a long-term unique ID; PIDs can be reused. Never derive resource names from account names or passwords. Keep database schemas <= 63 bytes and satisfy all provider naming limits.

## 22. Clean Up Resources Only After Related Work Finishes

An API request returning `202 Accepted` does not prove the worker finished processing. A Kafka producer ack does not prove the consumer committed to the DB; a deleted Redis key may be recreated by a retrying worker.

Proper lifecycle:

```mermaid
flowchart TD
    N["Allocate namespace token"] --> S["Provision schema/topic/queue/root"]
    S --> R["Await DB, listeners, and observers ready"]
    R --> F["Create fixture and COMMIT"]
    F --> A["Call API / publish event"]
    A --> W["Await terminal job / watermark"]
    W --> V["Assert DB + cache + broker + file"]
    V --> Q["Stop owned workers/consumers"]
    Q --> C["Clean up exact namespace"]
    C --> E["Record results and cleanup"]
```

For negative assertions ("no message created"), you need completion evidence from the producer/outbox and a ready observer—not an empty Kafka poll right after the request. When tests involve retries several seconds later, cleaning up before retries complete creates orphaned data.

### Owner-Based Cleanup

| Resource | Safe | Unsafe when shared |
| --- | --- | --- |
| PostgreSQL | DELETE rows by tenant/operation ID | `TRUNCATE CASCADE` on shared schema |
| Schema | DROP only owner's schema after clients stop | DROP `public` or another test's schema |
| Redis | DEL recorded keys, prefix scan after quiescence | `FLUSHDB`/`FLUSHALL` |
| Kafka | Stop owned consumers, then delete owned topic/group | Delete shared topic/group |
| RabbitMQ | Delete owned queue/binding/exchange | Purge/delete another test's queue |
| File | Delete owned `@TempDir` root after closing streams | Delete shared parent directory |
| Object store | Delete owned prefix/bucket | Empty shared bucket |
| WireMock | Stop owned server or remove owned stubs | Reset entire shared server |

A failed cleanup should be recorded without masking the original assertion failure. `finally`/`@AfterEach` will not execute if a CI process is hard-killed, so complement them with TTLs/ephemeral infrastructure or a janitor operating on owner-registered resources.

## 23. Actively Testing That Cleanup of A Does Not Break B

This is a stronger isolation check than merely counting data before cleanup:

1. Create two namespaces, A and B.
2. Provision PostgreSQL rows, Redis keys, broker routing/topics, and file roots in both A and B.
3. Run positive operations and verify observers behave properly.
4. Wait for A's tasks to finish.
5. Clean up **only A**.
6. Query/read B's resources; they must remain intact.
7. Send another valid request/event to B **after A's cleanup**; B must continue working.
8. Finally clean up B.

```mermaid
sequenceDiagram
    participant T as JUnit
    participant A as Namespace A
    participant B as Namespace B

    T->>A: Create fixtures
    T->>B: Create fixtures
    T->>A: Exercise + verify A
    T->>B: Exercise + verify B
    T->>A: Cleanup A
    T->>B: Verify B still intact
    T->>B: Send another operation
    B-->>T: Success
    T->>B: Cleanup B
```

If B's Redis data vanishes, look for `FLUSHDB`/all-entries eviction. If B's Kafka message goes missing, check for a shared group/topic. If B loses DB rows, check whether A's SQL cleanup lacked a filter. If B's files are deleted, inspect parent paths in teardown.

## 24. Distinguishing Namespace Isolation from Intentional Race Tests

There is one case where **two requests must contend for the same data** to test the product:

```text
Test owner N:
    request A: enroll(tenant T, student S, course C)
    request B: enroll(tenant T, student S, course C)
    Both started concurrently
    Expected: exactly one committed enrollment
```

This is not a fixture collision between two tests. The business key is **intentionally shared inside a single method**, while namespace N isolates that method from all other tests.

For race tests, use a `CountDownLatch`/barrier to start requests close together, unique constraints, and post-commit DB/outbox oracles. Never conclude the product has a race simply because two different test methods accidentally reused the same ID. Likewise, do not separate business keys between two concurrent requests inside the same test so much that contention disappears—that defeats the test's purpose.

## 25. Multi-Boundary Integration Test Example

### Goal

`EnrollmentService` receives a POST, writes to the DB and outbox, a publisher emits `EnrollmentCreated` to Kafka, a consumer updates a Redis projection, and an export worker writes a CSV. Tests must ensure A and B run in parallel without interfering with each other.

### Creating a Namespace Once per Context

```java
final class EnrollmentNamespaceFixture {
    final TestNamespace ns = TestNamespace.create();

    String studentId() {
        return "student-" + ns.token();
    }

    String courseId() {
        return "course-" + ns.token();
    }

    String operationId() {
        return "enroll-" + ns.token();
    }

    String cacheKey() {
        return ns.redisPrefix() + "enrollment:" + operationId();
    }

    String topic() {
        return ns.kafkaTopic("enrollment");
    }
}
```

This is a helper, not a complete test. If instantiated per method, it allocates per-method IDs. If broker topics and Spring listener configs are created per context, use a **context-scoped namespace for the topic**, while each method generates its own operation ID. Do not use a per-method helper to swap the topic on an already-initialized Kafka bean.

### Assertion Matrix

| Boundary | Test A | Test B | Conclusion |
| --- | --- | --- | --- |
| DB | Row with business ID A | Row with business ID B | Row B is invisible in A's scope and vice versa |
| Redis | Key prefix A | Key prefix B | Evicting/cleaning A does not delete B |
| Kafka | Topic/group/event A | Topic/group/event B | Each observer receives its own owner's events |
| RabbitMQ (if used) | Queue/binding A | Queue/binding B | No unintended competing consumption |
| Filesystem | Root A/report.csv | Root B/report.csv | Same basename, no overwrite |
| Cleanup | Delete A | B continues operating | Ownership is proven |

In real runs, the Spring Boot test must wire via `@DynamicPropertySource` or `@ServiceConnection` matching the module/version, fixtures must commit before HTTP calls, and workers must finish before assertions/cleanup.

## 26. Common Failure Matrix

| Symptom | Suspect | Evidence to inspect |
| --- | --- | --- |
| Duplicate key only when suite runs in parallel | Colliding fixture IDs or real race | Business keys, test IDs, SQL constraints |
| A's data disappears when B finishes | `deleteAll`/`TRUNCATE` from B | SQL teardown logs |
| Redis key A vanishes | `FLUSHDB`/same-region cache eviction | Actual keys and Redis commands |
| Kafka observer misses event | Wrong topic/group/offset/assignment | Topic name, partitions, group IDs |
| Kafka producer fenced | Shared transactional ID | Producer config/transactional IDs |
| RabbitMQ consumer steals another's message | Same queue/overly broad binding | Queue/exchange/routing topology |
| Unexplained WireMock 404 | `resetAll` or wrong dynamic URL | Request journal and stub mappings |
| File overwritten | Fixed output root/name | Absolute path + run token |
| Another test's S3 object deleted | Deleted entire bucket/parent prefix | Exact object keys and cleanup |
| JDBC queries hit `public` | Misconfigured `currentSchema`/migration | `current_schema()` and SQL |
| Spring context hits old DB container | Cached context/short-lived container | Context ID, container address |
| Fails only across multiple CI workers | Cross-JVM collision or resource pressure | Worker IDs, pool sizes, container CPU |
| Test hangs after API 202 | Job not terminal, observer not ready | Job state, listener readiness, lag |

### Triage Process

1. Record JUnit test name, namespace token, run/shard ID, Spring context, and resource endpoints.
2. Identify whether the wrong behavior is in the DB, cache, broker, file, or proxy.
3. Verify which schema/topic/prefix the **client is actually using**.
4. Cross-check test owner and operation IDs.
5. Check whether teardown/reset/delete ran while another test was active.
6. Isolate tests: run alone, then parallel in one JVM, then across multiple JVMs/CI shards.
7. If namespaces are separate and failures persist, measure connection pools, CPU/memory, and thread/consumer readiness.
8. After fixing, run "cleanup A does not affect B" to prevent regressions.

## 27. Comprehensive Practice Lab

### Scenario

A suite covering enrollment, notifications, and report export currently uses: `studentId=student-1`, PostgreSQL `public`, Redis key `course:42`, Kafka topic `enrollments-test`, group `test-group`, RabbitMQ queue `notifications`, and file `build/result.csv`. After each test, teardown runs `deleteAll`, `FLUSHDB`, and purges the queue. CI has parallel execution enabled.

### Tasks

1. Write `TestNamespace` generating a safe UUID token per owner.
2. Choose DB row isolation vs. schema-per-class and explain when a dedicated container is required.
3. Create committed fixtures with non-colliding tenant/student/course/operation IDs.
4. Configure the real CacheManager/Redis adapter to apply key prefixes.
5. Configure Kafka topic/group/event ID and retry/DLT topics in the same namespace.
6. Configure dedicated RabbitMQ exchange, queue, binding, routing key, and DLQ.
7. Provision `@TempDir` or a storage root per context, avoiding fixed output paths.
8. Wire Spring TestContext and Testcontainers to the right endpoints and await readiness.
9. Assert DB rows, Redis keys, events, and files by exact owner ID post-commit.
10. Write a second test with namespace B running concurrently with A in JUnit parallel mode.
11. Have A clean up, then verify B retains its data and processes a new request.
12. Create an intentional concurrency test inside one namespace to verify the unique enrollment business key.
13. Run under two Gradle forks/CI shards to verify cross-process uniqueness.
14. Simulate a cleanup bug by temporarily switching to `FLUSHDB` in an isolated test environment and verify the control test catches it; then revert.
15. Document the namespace → resource mapping and teardown/crash-recovery policy.

### Given–When–Then

| Given | When | Then |
| --- | --- | --- |
| Separate DB schemas/IDs A and B | Two concurrent POSTs | No mixing of enrollments/outbox |
| Separate Redis prefixes A/B | Evict cache A | Key B still exists |
| Kafka topics/groups A/B | Publish A/B | Each observer sees only its scoped events |
| Rabbit queues A/B | Interleaved publishes | No misdelivered messages |
| Two file roots A/B | Export same filename | Both files have correct contents |
| Background job A still running | Teardown A prepares | Awaits terminal state before deletion |
| A cleaned up | B calls API again | B still succeeds |
| A's context stopped its container | Class B runs | Does not reuse stale client |
| Two JVMs run the same test class | Allocate token | Namespaces A/B differ |
| Two requests in one test contend on a business key | Concurrent POST | Exactly one committed business effect |

### Self-Assessment Questions

1. Why does a tenant ID not replace a test namespace?
2. When is row-level isolation sufficient, and when do you need a dedicated schema/container?
3. Why does `@Transactional` on a test method not roll back the HTTP server thread?
4. Why should you avoid arbitrarily changing `SET search_path` on a pooled connection?
5. What bug occurs if you prefix manual Redis queries while `CacheManager` still uses a shared key?
6. Why is `FLUSHDB` dangerous when multiple tests share a Redis server?
7. Can two distinct Kafka groups on the same topic see the same events?
8. Do two consumers in the same Kafka group each receive every event?
9. From what point must an observer be ready in a negative Kafka test?
10. How does RabbitMQ queue-per-test differ from exchange-per-test?
11. Why does `@TempDir` not automatically guarantee async writers have stopped?
12. How can a filename containing `..` or a symlink escape a namespace?
13. What lifecycle problem does `@DirtiesContext` solve, and which external resources does it fail to clean up?
14. Does `@ResourceLock` lock across two JVMs?
15. Why test tearing down A and then issuing another request to B?
16. When is sharing a business key an intentional race test rather than a fixture collision?
17. If CI remains flaky despite distinct IDs, how should you inspect pools, CPU, and listener readiness?
18. Why does cleanup after a CI hard kill require a solution beyond `@AfterEach`?

## 28. Pre-CI Checklist

- [ ] Unique test namespace ID per class/method/context according to ownership.
- [ ] Valid names for PostgreSQL, Redis, Kafka, RabbitMQ, and the filesystem.
- [ ] Namespaces differ across CI forks/shards/processes.
- [ ] Tenant security and business operation IDs are kept separate from test namespaces.
- [ ] DB rows/schemas are isolated; migrations and connections use the right schema.
- [ ] Fixtures are committed before HTTP/worker threads access them.
- [ ] No `TRUNCATE`, shared DB `deleteAll`, or shared sequence resets.
- [ ] Redis key prefixes apply to the real application CacheManager.
- [ ] No `FLUSHDB` or `FLUSHALL` in tests sharing a server.
- [ ] Kafka topics, groups, transactional IDs, and retry/DLT topics have clear ownership.
- [ ] Kafka observers are ready before triggering and filter by exact event ID.
- [ ] RabbitMQ queues/bindings/exchanges/DLQs are provisioned separately or shared under coordination.
- [ ] Filesystem `@TempDir`/storage roots belong strictly to the test owner.
- [ ] Path traversal/symlinks are handled appropriately for the threat model.
- [ ] Object storage uses dedicated prefixes/buckets; shared buckets are never emptied.
- [ ] Spring TestContext lifetime aligns with container lifetime.
- [ ] Another test's WireMock/proxies are never reset while active.
- [ ] JUnit `@ResourceLock` is not mistaken for a cross-JVM distributed lock.
- [ ] Jobs/consumers/retries are awaited to completion before negative assertions and teardown.
- [ ] Cleanup deletes only the owner's state, with a strategy for hard kills/CI crashes.
- [ ] Positive controls prove the application actually uses the provisioned endpoint/namespace.
- [ ] A "clean up A, then B still works" test exists.
- [ ] Failure logs include namespace token, operation ID, and resource mappings without leaking secrets.

## 29. Summary

**Dedicated namespaces for databases, caches, brokers, and filesystems are the foundation for running integration tests in parallel without state contamination.** PostgreSQL can be separated by business IDs, schemas, or containers; Redis needs key/cache prefixes and owner-scoped cleanup; Kafka needs topics, consumer groups, offsets, and event identities; RabbitMQ needs exchanges, queues, bindings, and dead-letter paths; filesystems and object storage need dedicated roots/prefixes.

Do not declare tests isolated merely because names differ. You must prove Spring beans and dependency clients actually use those names, that workers and consumers finish before cleanup, and that test A's teardown does not wipe B's state. Combining JUnit, Spring TestContext, Testcontainers, committed fixtures, positive controls, business-ID assertions, and lifecycle ownership keeps CI stable while preserving the ability to catch real production race conditions.
