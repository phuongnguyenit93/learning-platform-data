# Choosing the Scope for Sharing Context, Containers, and Data

> **Chapter:** Isolation and Parallel Execution  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — learn to design integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies; practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to keep test suites stable in CI.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish the three sharing scopes—**Spring ApplicationContext**, **container infrastructure**, and **data/side effects**—and explain why one component can be shared while the other two must be isolated.
2. Choose the sharing level for each type of integration test based on **mutable state**, startup cost, parallelism, and the risk of cross-test data contamination.
3. Understand how Spring TestContext caches contexts and the conditions under which `@DirtiesContext`, bean overrides, profiles, properties, or dynamic configuration make context reuse unsafe.
4. Establish a Testcontainers lifecycle policy (per-test, per-class, per-Spring context, or per-CI worker) without confusing startup/lifecycle with clean data.
5. Isolate PostgreSQL, Redis, Kafka, HTTP stub fixtures, and asynchronous side effects using owner keys, schemas/namespaces/topics/groups where appropriate; verify **committed** data properly.
6. Intentionally configure JUnit Jupiter/Gradle parallel execution, use `@ResourceLock`/`@Isolated` for resources that cannot be separated, and detect shared-state races.
7. Design CI-repeatable test suites with ownership-based cleanup, bounded timeouts, correlation, and fault diagnostics, avoiding the "disable all parallelism" workaround before identifying the failure.

**Key takeaway:** **reusing contexts**, **reusing containers**, and **reusing data** are **three independent decisions**. You can share a context and a PostgreSQL container for speed while still allocating separate records, keys, and fixture schemas for each test. Conversely, creating a new context does not guarantee clean data if those contexts point to the same shared database or Kafka topic.

## 2. An Example Showing the Three Different Scopes

Suppose the system has a Spring Boot Order API, PostgreSQL, Kafka, and Redis:

~~~mermaid
flowchart TD
    A[JUnit test A] --> C[Spring TestContext / ApplicationContext]
    B[JUnit test B] --> C
    C --> P[PostgreSQL Testcontainer]
    C --> K[Kafka Testcontainer]
    C --> R[Redis Testcontainer]
    A --> DA[Fixture A - requestKey A, eventId A]
    B --> DB[Fixture B - requestKey B, eventId B]
    DA --> P
    DB --> P
~~~

If both tests use `request_key='it-order'`, test B may hit a unique constraint from test A; if a consumer reads test A's record while test B checks `count(*) > 0`, test B may falsely PASS. Both phenomena happen even when the Spring context is initialized only once and the containers are healthy.

There are three distinct questions:

- **Context:** can the tests use the same beans, properties, `DataSource`, listeners, clock, cache, and client configuration?
- **Container:** can the tests use the same PostgreSQL/Kafka/Redis server process to save startup time?
- **Data:** can two tests see, update, or delete the same row/key/topic/offset/state?

For many integration suites, **sharing an ApplicationContext with immutable configuration, sharing already-running containers, and isolating all writable data per scenario** is an effective baseline choice. This is not an absolute rule for tests that change transaction isolation, run migrations, inject faults into containers, or manipulate consumer-group offsets.

### 2.1. A Visual Decision Table

| Axis | Safe to share when | Must isolate or lock when | Typical cost |
|---|---|---|---|
| Spring `ApplicationContext` | Same bean graph, profiles, properties, clock mode; no shared singleton mutation | Tests change beans/config/profiles, mutate shared singletons, or use `@DirtiesContext` | Initializing Spring context, entity manager, connections, listeners |
| PostgreSQL/Kafka/Redis container | Same engine/version/config, each test has its own namespace, and server is not disrupted | Tests need different server configs, restarts, network chaos, broker kills, global resets | Docker startup, image pull, migration/health |
| Data/fixtures | Share only **immutable reference data** and nobody deletes/modifies it | Mutable rows, keys, events, offsets, queues, balances, clock state | Fixture creation/cleanup and key design |
| Process/JVM static state | Immutable, thread-safe | Mutable static flags, System properties, default TZ/Locale, static fake queues | Easily causes cross-contamination even across different contexts |
| Test execution scheduler | Thread-safe state and clear boundaries | Meaningful races, shared mocks, exclusive resources | Serializing a group of tests |

**Note:** "observing no race in a single run" does not prove thread safety. You must clarify **state ownership** and design oracles capable of detecting failures when tests run in parallel.

## 3. Scope Layers: Method, Class, Context, JVM, and CI Worker

A resource can exist at multiple levels:

~~~text
Pipeline / test job
  └─ CI worker / JVM process
       ├─ Spring ApplicationContext cache (may hold multiple contexts)
       │    ├─ singleton beans and bean-scoped caches
       │    ├─ connection pools, Kafka listeners, HTTP clients
       │    └─ Testcontainers beans if owned by the context
       ├─ Test class A
       │    ├─ test method A1
       │    └─ test method A2
       └─ Test class B
            ├─ test method B1
            └─ test method B2
~~~

The "test class" scope **does not necessarily equal** the Spring context scope: two classes can share a context from the cache. The "JVM" scope also does not necessarily equal a single Gradle invocation: `maxParallelForks` can run multiple test worker JVMs, where each process has its own static state and context cache, yet they may still point to the same out-of-process database or broker.

### 3.1. Ownership Questions for Each Mutable State

Ask:

1. Who **creates** the state?
2. Who **is allowed to modify** the state?
3. Who **has the right to delete/restart** it?
4. Does the state live until the end of the method, class, context, JVM, or CI job?
5. Can another test observe the state?
6. Is there a **unique key/namespace** or lock to prevent two tests from colliding?
7. If a test fails mid-way, who cleans up the remainder?

If you cannot answer these, do not enable parallelism for that test group yet.

### 3.2. Reference Data vs. Fixture Data

An immutable `countries` table at the same migration version can be shared for reading across many tests. However, `orders`, `stock`, `sessions`, `processed_events`, and `outbox_events` are scenario-specific mutable data; they must have an owner key or a separate database/schema. Do not use `delete from orders` without a `WHERE` clause for cleanup when multiple tests share the DB.

## 4. Decision Principle: Share Immutable Things, Isolate Mutable Ones

A practical way to think is to weigh **startup savings** against **the cost of detecting and fixing flakiness**.

| Case | Context | Container | Data | Rationale |
|---|---|---|---|---|
| Multiple HTTP+DB tests reading/writing separate rows | Can share | Can share | Per-method owner key | Fast startup, minimal cross-contamination |
| Repository tests with separate schema per class | May be separate due to datasource/profile | Shared or separate container | Per-class schema | Clear boundary for migrations/cleanup |
| Tests changing profiles/bean graphs | Separate context | Can share DB/broker if isolated | Per-test | Context cache keys are no longer equivalent |
| Tests restarting/killing PostgreSQL | Separate context and server ownership | Dedicated container for fault test | Dedicated DB | Avoids breaking other tests |
| Tests for Kafka consumer group rebalance | Per listener config | Broker can be shared | Separate topic/group, unique event IDs | Offsets/groups are mutable shared state |
| Tests for instance-wide Redis cache eviction | Context depends on goal | Dedicated Redis if global reset | Keyspace prefix is insufficient for global eviction | Eviction policy affects all keys |
| Production migration tests | Separate context per schema version | Separate DB/container or clean database | Dedicated database schema | Structural changes affect many tests |
| Tests using HTTP mock response queue | Context can be shared | Docker not required | Per-test or scoped stub server/queue | FIFO response queue is easily consumed by another test |

Do not apply a blanket rule of "always create a new container per test" across all suites: the cost will be high and it does not necessarily eliminate cross-contamination if external resources remain shared. Likewise, do not use "one shared database, cleanup at end of class" for all tests when parallel writes occur.

### 4.1. When Can a Container Not Be Shared?

Tests that require full authority to alter the server, for example:

- `docker stop/restart` on the database/broker.
- Disconnecting the container network or injecting latency/Toxiproxy on shared connections.
- Changing PostgreSQL global config or running compatibility-breaking schema migrations.
- Testing broker failover/rebalance or instance-wide Redis eviction/cold starts.
- Deleting/resetting all Kafka topics/groups or running Redis `FLUSHALL`.
- Running load tests that can affect deadlines of other correctness tests.

These tests require a **dedicated container or very explicit resource locking**, and should be grouped into a resilience suite running on dedicated CI workers.

## 5. Spring TestContext: Context Caching Brings Speed, Not Isolation

Spring TestContext caches `ApplicationContext` instances by configuration key. Test classes with the same effective context configuration can reuse the same bean instances, connection pools, and listener containers.

### 5.1. Factors Affecting Reuse

In practice, the context cache key is built from many parts of the Spring test configuration, such as:

- `@ContextConfiguration` classes/locations.
- `@ActiveProfiles`.
- Property sources and inline test properties.
- Context initializers and parent hierarchy.
- Customizers, including bean overrides from mock utilities and `@DynamicPropertySource`.
- Web resource base path, depending on context type.

Two classes both annotated with `@SpringBootTest` do **not necessarily** share the same context: adding `@MockitoBean`/`@MockBean` (depending on version), a different profile, or different properties can produce a different cache key. Conversely, two classes with equivalent keys can share the same singletons even if they reside in different packages/classes.

### 5.2. Singleton State Does Not Auto-Reset Between Tests

Example:

~~~java
@Component
public class InMemoryThrottle {
    private final ConcurrentMap<String, Integer> counts =
        new ConcurrentHashMap<>();

    public void increment(String key) {
        counts.merge(key, 1, Integer::sum);
    }

    public int count(String key) {
        return counts.getOrDefault(key, 0);
    }
}
~~~

If test A uses `key="default"` and increments the counter, test B querying the same key will see A's state when sharing the context. Even though the map is thread-safe, **the tests still contaminate state**. Solutions: per-test keys, owner-scoped resets, or test-specific beans/contexts depending on the goal.

Do not assume that `@BeforeEach` creating a new test class instance is enough: singleton beans still live inside the cached context.

### 5.3. When Should `@DirtiesContext` Be Used?

`@DirtiesContext` tells Spring that the context is "dirty" and should not remain cached as-is. It is useful when a test **genuinely modifies global singleton/context-managed state** with no safe way to reset it. However:

- Cache eviction triggers re-initialization of the context and related resources.
- It does not automatically delete DB rows/Kafka topics/Redis keys residing in out-of-context servers.
- Another test class might be using the same context during parallel execution; closing the context while that test is active can cause failures.
- Do not treat it as a substitute for fixture cleanup.

If state can be namespaced by request ID or reset within the proper owner, prefer that approach. For tests that intentionally alter context config/beans, use a separate context or intentional `@DirtiesContext` lifecycle and avoid running concurrently with classes sharing the context.

### 5.4. The Spring Context Cache Does Not Cross JVM Forks

Gradle can spawn multiple JVM test workers. The context cache exists **per JVM**, not as a single cache across forks. Increasing `maxParallelForks` can cause multiple contexts/containers to start simultaneously; conversely, if an out-of-JVM container is a shared service, the forks will contend for the same data inside it. Choose parallelism by measuring throughput and contention, not merely CPU core count.

## 6. Testcontainers: Choose Lifecycle Based on Ownership

Testcontainers controls real server processes. A running PostgreSQL container **does not mean an empty DB**, and restarting a Spring context **does not necessarily restart the DB**.

### 6.1. Common Lifecycle Patterns

| Pattern | Example | Reuse | Caveats |
|---|---|---|---|
| Per-test method | Instance/non-static `@Container` in a JUnit test | Minimal | Slow; setup/migrations per method, though clean when a fresh process is started |
| Per-test class | `static @Container` with `@Testcontainers` | Within class | When the test class finishes the container stops, but the Spring context may still cache clients/URLs |
| Per-Spring context | Container is a bean in `@TestConfiguration`, Spring manages lifecycle | Per cached context | Plays well with context caching if configured properly, but data persists across tests |
| Per-CI worker/suite | Shared/static harness container or remote service | Across classes/processes depending on architecture | Must manage ownership, credentials, namespaces, and teardown |

### 6.2. Configuring a Container as a Spring Context Bean

An example illustrating Spring Boot support for `@ServiceConnection`:

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
class SharedPgITConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
~~~

~~~java
@SpringBootTest
@Import(SharedPgITConfig.class)
class OrderRepositoryIT {
    // Spring-managed container lives with the context.
}
~~~

When the configuration is identical, Spring can cache the context and container bean. If multiple classes run within the same cache, do not manually stop the container in class A's `@AfterAll`; class B may actively be using JDBC connections provided by that container.

**Version caveat:** `@ServiceConnection` and container-bean integration require compatible Spring Boot/Testcontainers versions, the `spring-boot-testcontainers` dependency, and proper connection details. If the project does not support it, use the corresponding `@DynamicPropertySource`/container lifecycle mechanism. This example is a learning skeleton and does not replace existing migrations/application beans in the project.

### 6.3. Be Careful with Static Containers + Cached Contexts

~~~java
@Testcontainers
@SpringBootTest
class ExampleIT {
    @Container
    static PostgreSQLContainer<?> db =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void register(DynamicPropertyRegistry r) {
        r.add("spring.datasource.url", db::getJdbcUrl);
        r.add("spring.datasource.username", db::getUsername);
        r.add("spring.datasource.password", db::getPassword);
    }
}
~~~

This pattern is usually fine for a single class. However, if Spring caches a context holding the `DataSource`/JDBC URL while the class container is stopped by the Testcontainers JUnit extension after `@AfterAll`, a subsequent class reusing that context may connect to a stopped container. **Do not assume** `@DynamicPropertySource` makes a cached context automatically restart containers; you must pick a compatible lifecycle or intentionally separate/dirty the context.

### 6.4. Reusable Containers Are Not Suitable by Default for CI

Testcontainers provides a reusable container mode for certain developer workflows if explicitly enabled. Reuse across test sessions can retain old database/topic/cache state; avoid it by default in CI correctness suites. If used, you must have a provable reset/namespace mechanism rather than assuming end-of-test cleanup suffices when a JVM is killed.

### 6.5. Do Not Hard-Code Host Ports

Use `getJdbcUrl()`, `getBootstrapServers()`, `getHost()`, and `getMappedPort(...)` depending on the container; hard-coding `localhost:5432` or `9092` easily collides with parallel jobs. When exposing endpoints to the application, Spring properties must receive the **exact mapped address** from the corresponding container.

## 7. Data: Place Ownership Where Mutable State Actually Lives

Data isolation often has multiple layers:

| Level | PostgreSQL example | Kafka example | Redis example | Trade-offs |
|---|---|---|---|---|
| Per-record/key | `request_key='it-<uuid>'` | Unique event ID/correlation | Key prefix `it:<run>:<test>:...` | Fast; queries must filter properly by owner |
| Per-schema/namespace | Schema `it_case_123` | Dedicated topic + consumer group | Suitable key prefix/DB instance | Stronger isolation; requires provisioning |
| Per-database/container | Dedicated DB/container | Dedicated broker/container | Dedicated Redis container | Strong fault/reset isolation; higher startup cost |
| Shared immutable fixture | Country/currency reference data | Contract schema artifact | Read-only constant lookup key | Reusable; must never be mutated |

There is no uniform "namespace" natively supported across all brokers/databases. In Kafka, topics and consumer group IDs are namespaces with distinct semantics; in Redis, a prefix is merely an application convention and **does not prevent** anyone else from calling `FLUSHALL`; in PostgreSQL, schemas do not automatically isolate session/global settings or misconfigured connection pools.

### 7.1. Separate Fixture Setup, Behavior, and Cleanup

~~~text
Prepare: create fixture with its own ownerKey, committed
Act:     send API/event through the real boundary
Observe: await terminal state/transaction commit, query by ownerKey
Assert:  verify status, data, side effects, idempotency
Cleanup: delete exact child/parent rows with ownerKey; always after assert
~~~

A fixture must be seeded **before** the consumer/API runs and committed when required. Do not let a test query uncommitted rows inside a separate transaction and infer that downstream processing has finished.

### 7.2. Do Not Rely on "Test Run Completed" as a Cleanup Guarantee

An exception before `@AfterEach`, a process kill, or a CI cancellation can leave behind rows/messages. Unique per-test namespaces prevent subsequent runs from being blocked by residue. Cleanup can run best-effort; when an absolutely clean environment is needed, use a job-scoped schema/database/container. Do not delete broad shared state to compensate for a lack of ownership management.

## 8. Isolating PostgreSQL: Owner Keys, Schemas, and Databases

PostgreSQL data can still cross-contaminate even when each test "cleans up after itself": another test can read or update the same row **before** cleanup runs. For many API/DB integration tests, a solid default is **row-level ownership** using unique keys plus unique constraints.

### 8.1. Each Test Has Its Own Request Key and Aggregate

~~~java
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;

class ScenarioKeys {
    String requestKey;
    UUID orderId;

    @BeforeEach
    void ownNewScenario() {
        requestKey = "it-" + UUID.randomUUID();
        orderId = UUID.randomUUID();
    }
}
~~~

Keys should be generated in `@BeforeEach` or inside the method/fixture, not stored in a static mutable variable shared across parallel test methods. They must flow through the request payload, service, outbox event, and SQL assertions. If two tests send request keys representing independent idempotency obligations, each test must use its own key; a duplicate/idempotency test will intentionally send **the same key within a single scenario**.

### 8.2. Query by Owner, Do Not Count the Whole Table

Wrong:

~~~sql
select count(*) from orders;
delete from orders;
~~~

If CI runs two tests, one test may be preparing an order while the other deletes the row; `count(*) = 1` also fails to identify whose order it is.

Better:

~~~sql
select id, request_key, status, total_minor_units
from orders
where request_key = :request_key;

select count(*) from event_outbox
where request_key = :request_key;
~~~

For multiple related rows, each row should store `request_key`, `source_event_id`, or an FK sufficient to trace back to the owner. If a table lacks an owner key, clean up by joining through a clearly scoped aggregate ID.

### 8.3. Spring Boot MockMvc → Service → PostgreSQL Example

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
@Import(SharedPgITConfig.class)
class OrderApiIsolationIT {
    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    private String requestKey;

    @BeforeEach
    void assignOwner() {
        requestKey = "it-order-" + UUID.randomUUID();
    }

    @Test
    void commitsOnlyRowsOfThisScenario() throws Exception {
        String json = """
            {"requestKey":"%s",
             "sku":"IT-SKU-73","quantity":2}
            """.formatted(requestKey);

        mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(json))
            .andExpect(status().isCreated());

        Long orders = jdbc.queryForObject(
            "select count(*) from orders where request_key = ?",
            Long.class, requestKey);
        Long events = jdbc.queryForObject(
            "select count(*) from event_outbox " +
            "where request_key = ?",
            Long.class, requestKey);

        assertThat(orders).isEqualTo(1L);
        assertThat(events).isEqualTo(1L);
    }

    @AfterEach
    void cleanupOwnedRows() {
        if (requestKey == null) return;
        // Assumes event_outbox references orders.
        jdbc.update(
            "delete from event_outbox where request_key = ?",
            requestKey);
        jdbc.update(
            "delete from orders where request_key = ?",
            requestKey);
    }
}
~~~

This example assumes an **existing application**: it requires the `/orders` controller, migrations creating `orders` and `event_outbox`, dependent beans, and SKU fixtures if required by the contract. It is **not a standalone runnable Java file**. Do not annotate the test class/method with `@Transactional` in this example: the goal is to verify that the API service **committed** the order/outbox in a real transaction, followed by a JDBC query across a separate boundary.

If the application uses an asynchronous publisher/consumer that continues processing data for the same key after the HTTP response, `@AfterEach` **must not delete immediately** before awaiting terminal state. Wait for the consumer to finish or use stronger topic/schema isolation; rolling back or cleaning up before side effects stop can produce ghost events or false positives.

### 8.4. Linked Fixtures and Cleanup Order

An order typically involves:

~~~text
tenant -> customer -> orders -> order_items
                         └── event_outbox
                         └── payments
~~~

If multiple tests share immutable tenant/customer records, do not delete those parents in a single scenario's teardown. Clean up children **belonging to that specific order/request** first, then delete the parent order. `ON DELETE CASCADE` FKs can simplify this, but they also broaden the deletion scope; know the contract before relying on cascades.

### 8.5. When Is Per-Row Insufficient?

Per-row ownership does not prevent:

- Test A running `UPDATE stock SET quantity=0 WHERE sku='shared-sku'` while test B uses the same stock row.
- Test A changing PostgreSQL `search_path`/session settings on a shared connection pool.
- Test A running an `ALTER TABLE` migration while test B queries that table.
- Test A running `TRUNCATE orders CASCADE`, affecting B's data as well.
- Test A holding an advisory/global lock that B also uses.
- Test A altering global sequence assumptions or shared reference data.

When operations exceed row scope, raise isolation to **per-schema, per-database/container**, or an appropriately scoped resource lock; do not merely swap request keys.

## 9. Transaction Rollback in JUnit Is Not a System-Wide Isolation Tool

Spring TestContext can manage test transactions:

~~~java
@SpringBootTest
@Transactional
class RepositorySliceIT {
    // Repository operations in the test transaction
    // can roll back after the method.
}
~~~

This is valuable for repository integration tests, but it has limitations:

1. A test-managed transaction belongs to the **test thread**. Real HTTP servers, asynchronous listeners, schedulers, and worker threads usually use separate transactions/connections; they do not automatically join the test's rollback.
2. With `MockMvc` running in-process, part of the request code may run on the same thread and join the test-managed transaction; therefore, verifying a "real commit" can diverge from deployment behavior.
3. `REQUIRES_NEW` can commit independently of the outer transaction; it will not roll back automatically with the test.
4. `@BeforeAll`/`@AfterAll` and operations before/after the transaction boundary may sit outside the test transaction; understand the extension lifecycle.
5. Redis, Kafka, SMTP, HTTP providers, and the filesystem do not roll back with a JDBC transaction.
6. After rollback, already-published messages may remain in the broker and consumers may have already applied side effects in another DB.

**Principle:** use rollback to keep fixtures clean when the test targets queries/repositories; use committed fixtures + explicit ownership/cleanup when the test targets **API/service/transactions + downstream side effects**.

### 9.1. Query Model from an Independent Transaction

~~~text
JUnit test thread
  setup fixture -> COMMIT
  call application API
       Spring service -> transaction -> COMMIT
  query committed rows by requestKey
  assert
  cleanup own rows -> COMMIT
~~~

Do not assert using an `EntityManager` holding an entity cache/first-level persistence context: it may reflect unflushed state or a stale snapshot. Use `JdbcTemplate` outside a test-managed transaction, `EntityManager.clear()` when appropriate, or an independent process/connection probe as required.

## 10. Schema-per-Class or Database-per-Worker

When multiple tests share logical keys like `customer_id=1` or require separate migrations, schema-per-class can be safer than per-row. However, **every connection** in the test must be configured to target the right schema.

### 10.1. PostgreSQL Schema Isolation Is More Than Just CREATE SCHEMA

Required steps:

1. Create a unique schema such as `it_order_api_5be2` in a database where the test has privileges.
2. Point the `DataSource`/JDBC URL or connection initialization to that schema; control `search_path`.
3. Run migrations for the right schema (Flyway/Liquibase schema config) before tests send requests.
4. Ensure background listeners, schedulers, and async tasks use the **same schema/tenant resolution**, not the default `public`.
5. Query and assert within your own schema, awaiting terminal side effects.
6. After the test, stop schema-owning tasks/consumers before dropping the schema if permitted.

Calling `SET search_path` on just **one** JDBC connection does not automatically update other connections in the pool. If the schema is selected via `currentSchema` in the JDBC URL, the context cache and DataSource configuration must be distinct per schema; do not mutate a global system property across parallel tests and expect every connection to read it at the right moment.

### 10.2. Per-Database and Per-Container

Per-database is typically stronger than per-schema if a test needs broad DDL privileges, different extensions/configs, or features that are not purely schema-scoped. Per-container fits server restart/crash/version/chaos tests. In both cases, however, **out-of-container dependencies** (Kafka brokers, Redis, or provider sandboxes) must still be isolated separately.

### 10.3. Cost and Throughput

Suppose a Spring context takes 4 seconds to start, and a PostgreSQL container plus migrations take 8 seconds. Creating a fresh context+container per test for 200 cases can dominate CI runtime; yet excessive sharing makes many cases flaky, and reruns cost even more.

Measure context cache hits/misses, container starts, migration time, fixture setup/teardown, lock-contention waits, pool saturation, flaky rate, rerun cost, and overall suite throughput with 1, 2, and 4 workers enabled.

## 11. Kafka: Topics, Consumer Groups, Partitions, and Event IDs Are Different State Levels

Kafka has multiple sources of mutable state:

| Component | How is it shared? | How to isolate |
|---|---|---|
| Topic records | Any subscribed group can read records | Per-class/job topic, or event ID filtering + separate offsets |
| Consumer group offsets | Consumers in the same group coordinate assignment/commits | Per-scenario/worker group ID when needed |
| Partition assignment | Consumer instances rebalance on join/leave | Avoid sharing groups across independent tests |
| Retried/re-delivered events | The same event ID can be delivered multiple times | Idempotent handler + dedup marker |
| DLT/DLQ topic | Poison messages from multiple tests | Per-scope DLT or correlation filtering |
| Schema registry subjects | Subject/version is mutable state | Separate subject namespace/registry or immutable setup |

### 11.1. A Separate Topic Does Not Automatically Isolate Consumer Groups, and Vice Versa

- Same topic, **different group IDs**: groups receive independent streams, yet both see records from other tests; consumer handlers must filter/correlate and avoid producing wrong effects.
- Same group, **different topics**: offsets are separated per topic-partition, but group membership/rebalancing can still interfere if listeners are configured to share a group.
- Separate topic + separate group: generally good for suites verifying consumer behavior, retries, DLT, and offsets.
- A shared broker container can serve many independent topics/groups, but tests that restart the broker, alter global configs, or exhaust resources need a dedicated container.

### 11.2. Awaiting Side Effects by Exact Event ID

~~~java
UUID eventId = UUID.randomUUID();
String requestKey = "it-msg-" + UUID.randomUUID();

producer.send(topic, aggregateKey, event)
    .get(5, TimeUnit.SECONDS); // Broker acknowledgement.

await()
    .atMost(Duration.ofSeconds(15))
    .untilAsserted(() -> {
        EventOutcome outcome = outcomeProbe.find(eventId)
            .orElseThrow();
        assertThat(outcome.status()).isEqualTo("APPLIED");
        assertThat(outcome.requestKey()).isEqualTo(requestKey);
    });
~~~

Broker acknowledgement **does not mean** the consumer has committed. The test must poll the terminal downstream effect for that exact `eventId`/`requestKey`. Do not count `select count(*) from projection` across the whole table; another test's record could cause a false PASS.

### 11.3. Shared Consumer Groups Can Make Tests "Miss Messages"

If two test classes share the same group ID and topic, each partition is owned by only one consumer group member at a time. A record meant for test A may be picked up by test B's handler if listeners use different logic or lack a correlation gate. You cannot fix this by raising `Awaitility.atMost`. Separate groups/topics by ownership, or use a single consumer app that handles all events while tests only observe output by key.

### 11.4. DLT and Retries Need Clear Ownership

If an error handler sends poison events to a shared `orders.DLT`, test A should only consume DLT records matching A's event ID. A test that purges the entire DLT topic or resets group offsets while B is running will break B. For retries, record the attempt, original topic-partition-offset, event ID, and terminal status; do not confuse "no projection yet" with a business rejection.

### 11.5. Kafka Transactions Do Not Include PostgreSQL by Default

Kafka producer transactions/EOS can coordinate Kafka records and consumed offsets within Kafka's scope, but they do not automatically form a joint ACID transaction with a JDBC database. Dedup markers and DB side effects must be atomic within **a single DB transaction**, while offset commits remain a separate boundary. If a consumer commits to the DB and crashes before committing the offset, duplicate delivery can occur; test isolation should verify idempotency rather than expecting exactly-once delivery.

## 12. Redis: Key Namespacing Is Not Server Isolation

Redis state includes keys/values/TTLs, application caches, distributed locks, rate-limit counters, streams, consumer groups, server-wide memory/eviction policies, and server-wide reset commands.

### 12.1. Per-Scenario Key Prefix

~~~java
String runId = System.getProperty("it.runId", "local");
String scenario = UUID.randomUUID().toString();

String cacheKey =
    "it:" + runId + ":" + scenario + ":inventory:BOOK-73";
String lockKey =
    "it:" + runId + ":" + scenario + ":lock:order";
~~~

Apply the namespace to **every key-generation path in the application**, not just test queries. If the application cache key remains `inventory:BOOK-73`, giving the test its own `it:...` prefix yields no real isolation.

### 12.2. Do Not Use `FLUSHALL` on Shared Redis

Wrong:

~~~java
@BeforeEach
void clearRedis() {
    redisTemplate.getConnectionFactory()
        .getConnection().serverCommands().flushAll();
}
~~~

If two tests run in parallel, A can wipe B's caches/sessions/locks. Better: delete **only** the scenario's keys, use a dedicated keyspace/Redis database number when appropriate, or use a dedicated Redis container for tests that require resetting the entire server.

**Warning:** Redis logical database indexes do not guarantee isolation of all server-wide behaviors, and Redis Cluster has specific limitations regarding logical databases. If a test alters Redis eviction policies, restarts the server, or tests memory pressure, key prefixes are also insufficient.

### 12.3. TTL Tests Must Distinguish Application Time from Redis Server Time

Freezing a Java `Clock` does not freeze the Redis server's TTL expiration clock. When a test waits for a key to expire, use a bounded condition/poll based on actual TTL rather than `Thread.sleep(TTL + 1)`; record the key/TTL, Redis image/version, clock mode, and expected deadline. If the goal is solely business expiry logic, unit-testing a fake `Clock` on the isolated service is usually cleaner.

## 13. HTTP Stubs, MockWebServer, and Response Queues

An HTTP integration test can use MockWebServer or WireMock to stand in for a **provider at the real HTTP boundary**. Stubs also carry mutable state: response queues, recorded requests, WireMock scenarios, fault injection, request counts, port/server lifecycles, and mapping resets.

### 13.1. A Shared Response Queue Is a Race Even When the API Is Correct

~~~text
Test A enqueues HTTP 200 approved
Test B enqueues HTTP 503 outage

Thread B sends its request before Thread A
=> B receives HTTP 200, A receives HTTP 503
~~~

The test suite fails because **the FIFO stub response queue is not bound to request ownership**, not necessarily because the HTTP client is broken. When running in parallel:

1. Give each test its own MockWebServer on a dynamic port.
2. Use WireMock mappings that match a unique request header/path/requestKey.
3. Use a per-scenario queue/router with correlation and thread-safe state.
4. If they cannot be separated, apply a resource lock for the shared stub/server.

Never call `resetAll` on a shared WireMock instance in `@BeforeEach` while other tests are still running.

### 13.2. Per-Method Scoped HTTP Stub Test

~~~java
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import java.util.concurrent.TimeUnit;

@Test
void usesThisScenarioStub() throws Exception {
    try (MockWebServer stub = new MockWebServer()) {
        stub.start();
        stub.enqueue(new MockResponse()
            .setResponseCode(503)
            .setBody("temporary outage"));

        // Test client is created with the stub's base URL.
        GatewayClient gateway =
            new GatewayClient(stub.url("/").toString());

        assertThatThrownBy(gateway::fetch)
            .isInstanceOf(ProviderUnavailableException.class);

        RecordedRequest actual =
            stub.takeRequest(2, TimeUnit.SECONDS);
        assertThat(actual).isNotNull();
    }
}
~~~

This example uses MockWebServer 4.x-style APIs and an application-specific `GatewayClient`/exception; compatible configuration and versions are required. It is a scope-illustration skeleton. Each method has its own stub socket/queue; the Spring context can still be shared if the gateway client receives its base URL per test without mutating a global singleton. If the production gateway is a singleton in the Spring context with a fixed base URL, switching to a per-method stub requires providing an appropriate injection boundary/bean scope; do not mutate a global system property across parallel tests.

### 13.3. HTTP Connection Pools Also Have State

HTTP keep-alive connections, DNS caches, and TLS sessions can persist across multiple requests. When a test needs to prove a connect timeout, force a new connection or separate the client/pool; sending a second request over keep-alive might skip TCP connect altogether. Using a separate stub while reusing a singleton client pointing at an old URL also fails to guarantee isolation.

## 14. Clocks, Caches, Feature Flags, and "Hidden" State Inside the Context

A suite with isolated PostgreSQL data can still be flaky because of state living inside **singletons or the JVM**:

- A mutable `Clock` bean advanced by test A while test B reads the same object.
- `@Cacheable` cache entries lacking a test namespace or tenant key.
- Retry counters/circuit breaker states retained between tests.
- Feature flags/beans holding mutable settings.
- Static sequence generators, static mocks, thread-local contexts.
- `Locale.setDefault(...)`, `TimeZone.setDefault(...)`, `System.setProperty(...)`.
- Scheduled tasks/background executors still running after teardown.

### 14.1. Share an Immutable Clock, Do Not Use a Mutable Global Clock

~~~java
@Bean
Clock businessClock() {
    return Clock.fixed(
        Instant.parse("2026-12-12T00:00:00Z"),
        ZoneOffset.UTC);
}
~~~

An immutable `Clock.fixed` can be shared when tests use the same business instant. If A needs `00:00Z` and B needs `01:00Z`, do not advance a shared mutable singleton. Use separate contexts/configs, a method-scoped clock dependency, or domain service constructor injection with distinct `Clock` instances.

### 14.2. Cache Keys Must Capture All Data Dimensions

Suppose a response depends on tenant, locale, feature flag, and `sku`; keying only by SKU causes test A (tenant X) to leak cached data to test B (tenant Y). Cache integration tests must assert the key strategy. Within the same context, namespace by tenant/test owner where appropriate; if a test aims to verify cross-tenant isolation, do not simply clear the cache before the test and mark it PASS.

### 14.3. Static/System State Is Not Cleared by `@DirtiesContext`

Creating a new Spring context does not reset static mutable maps or Java system properties. For global resources that must be mutated, use JUnit-level `@ResourceLock`/`@Isolated` and restore the previous value in `finally`. Resource locks inside one JVM **do not coordinate with other Gradle test workers**; if multiple processes modify external state, you need process-level isolation or an external locking mechanism.

### 14.4. Mutable Mocks and Bean Overrides

Sharing a Spring context with a singleton mock and changing `when(...).thenReturn(...)` in two tests running in parallel can cause A's invocation to receive behavior just updated by B. Mocking frameworks may support concurrent calls, but **modifying stubbing/resetting the same mock** while another test is running is a state race. Choose per-test mock instances/contexts, or disable parallelism for groups sharing mutable stubbing.

## 15. JUnit Jupiter: Enable Parallelism Intentionally

JUnit Jupiter supports running tests concurrently via configuration and annotations; **do not assume every JUnit 5 test runs in parallel automatically**.

Example `junit-platform.properties` in test resources:

~~~properties
junit.jupiter.execution.parallel.enabled=true
junit.jupiter.execution.parallel.mode.default=concurrent
junit.jupiter.execution.parallel.mode.classes.default=concurrent
junit.jupiter.execution.parallel.config.strategy=fixed
junit.jupiter.execution.parallel.config.fixed.parallelism=4
~~~

This is an **example configuration**, not a mandatory requirement. Before enabling it, identify what shared mutable state exists in each suite/class. The default/classes modes govern how JUnit schedules methods and classes according to JUnit Jupiter rules; method lifecycles, test ordering, extensions, and `@TestInstance` can also alter semantics.

### 15.1. Marking Classes/Methods Allowed to Run Concurrently

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;

@Execution(ExecutionMode.CONCURRENT)
class PerKeyOrderIT {

    @Test
    void orderA() {
        // Dedicated fixture and keys.
    }

    @Test
    void orderB() {
        // Dedicated fixture and keys.
    }
}
~~~

**Conditions:** methods do not share mutable fields, do not reset the same stub queue, and do not wipe broad tables/topics. JUnit creates a test class instance per method by default; if switched to `@TestInstance(PER_CLASS)`, multiple methods can modify instance fields simultaneously. JUnit imposes special parallel constraints with this lifecycle unless `@Execution(CONCURRENT)` is explicitly specified; read the actual version's policy and verify with an appropriate test.

### 15.2. `@ResourceLock` for Resources That Cannot Be Namespaced

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.ResourceLock;
import org.junit.jupiter.api.parallel.ResourceAccessMode;

class LegacyProviderIT {

    @Test
    @ResourceLock(
        value = "global-provider-stub",
        mode = ResourceAccessMode.READ_WRITE)
    void configuresSharedProviderForFailure() {
        // Only one test holds the exclusive lock at a time.
    }

    @Test
    @ResourceLock(
        value = "global-provider-stub",
        mode = ResourceAccessMode.READ_WRITE)
    void configuresSharedProviderForSuccess() {
        // Does not overlap with the method above in the same engine.
    }
}
~~~

Tests requiring the lock **must use the exact same resource name**; adding a lock on A but not on B allows B to access the state A is modifying. `READ` allows multiple readers and `READ_WRITE` enforces exclusive writer access in the scheduler when access modes are declared properly.

Locking is a mitigation for reducing contention when state cannot yet be separated by design, not an optimal long-term solution. It does not lock tests running in **other JVMs** or applications outside JUnit.

### 15.3. `@Isolated` for Test Classes That Must Run Exclusively on the JUnit Engine

~~~java
import org.junit.jupiter.api.parallel.Isolated;

@Isolated
class MutatesProcessGlobalTimeZoneIT {
    // Mutates JVM-wide default timezone for test scope.
}
~~~

`@Isolated` (in supported JUnit Jupiter versions) requests that this test class not run in parallel with other classes in the same JUnit engine; it does not guarantee that an external server is not used by another job. For process-global state, still restore inside `try/finally` and consider a dedicated fork.

### 15.4. Test Ordering Does Not Create Isolation

`@TestMethodOrder` or `@Order` only affects the execution order supported by JUnit; they do **not** make tests independent. If B needs A to run first for data, seed B's own fixture or combine the steps into a single multi-step scenario within one test. Enabling parallelism will expose coupling previously masked by ordering.

## 16. Gradle Forks, CPU Quotas, and Out-of-JVM Resources

In Gradle, `maxParallelForks` controls the number of test worker JVM processes for a `Test` task; this is a different layer from JUnit parallel execution threads inside **a single JVM**.

~~~groovy
tasks.withType(Test).configureEach {
    useJUnitPlatform()

    // Example: two worker JVMs. Measure CI runner capacity first.
    maxParallelForks = 2

    // forkEvery can be used when process state isolation is needed,
    // though it increases startup cost.
    // forkEvery = 1
}
~~~

If each fork runs four methods concurrently, total pressure on the PostgreSQL connection pool/Kafka consumers can exceed expectations even though the fork count is only two. A job may also run multiple Gradle tasks or CI shards concurrently on the same host.

### 16.1. Capacity Planning for Connection Pools

Suppose each test opens two concurrent transactions, each worker JVM has a Hikari pool with `maximumPoolSize=4`, and CI enables 4 JUnit threads + 3 Gradle forks. The system can generate more DB connections/lock waits than the database container can handle. The result is timeouts due to **resource saturation**, not a business bug.

When tuning:

- Measure active/waiting connections and PostgreSQL `max_connections`.
- Limit concurrency by I/O/CPU resources, not core count alone.
- Avoid worker threads holding a DB transaction open while waiting on an HTTP provider timeout.
- Log latency/pool metrics on failure.
- Prefer fixture/key isolation to reduce lock contention; do not rely on unbounded timeout increases.

### 16.2. JVM Locks Do Not Cross Fork Boundaries

Two tests in two Gradle forks can write to the same Redis server, Kafka topic, or PostgreSQL schema simultaneously, even if each JVM declares `@ResourceLock("global-redis")`. If you must share an external service:

- Allocate namespaces per fork/CI shard/test.
- Provision separate databases/schemas/containers per worker.
- Or use an external coordination resource lock scoped to the entire job/cluster.

Do not assume JUnit annotations protect the entire CI pipeline.

### 16.3. Context/Container Startup Amplification

Enabling parallelism can cause many Spring contexts/Testcontainers to start concurrently. Docker image pulls, migrations, CPU, memory, and network congestion can make the entire suite **slower**. Measure elapsed test task time and flaky rate before and after; optimizing context reuse can yield greater gains than adding threads.

## 17. Async Side Effects: Cleanup Must Wait for Terminal State

In an HTTP → DB → Kafka → consumer flow, many side effects occur **after** the API response. Even when each test has a unique request key, background workers may still access the DB/topic when `@AfterEach` runs.

### 17.1. Timeline Example Producing a False Positive or Leak

~~~mermaid
sequenceDiagram
    participant T as Test A
    participant API as Order API
    participant K as Kafka
    participant C as Consumer
    participant DB as DB
    T->>API: POST requestKey=A
    API->>DB: COMMIT order/outbox A
    API-->>T: HTTP 201
    T->>DB: DELETE fixture A
    API->>K: publish OrderCreated A
    K->>C: deliver A
    C->>DB: insert projection for A
    Note over T,DB: Side effect appears after cleanup
~~~

If test B uses the same aggregate ID or queries a global count, A's late-arriving record can cause B to fail or falsely PASS. Use a unique event ID and **await terminal state** before cleanup, or provision a separate database/topic when no terminal API exists.

### 17.2. Awaitility Waiting for the Right Owner and Committed Outcome

~~~java
String requestKey = "it-order-" + UUID.randomUUID();
UUID eventId = UUID.randomUUID();

startWorkflow(requestKey, eventId);

await()
    .alias("consumer effect committed for " + eventId)
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        ProjectionRow projection = probe.findByEventId(eventId)
            .orElseThrow();
        assertThat(projection.requestKey())
            .isEqualTo(requestKey);
        assertThat(projection.status())
            .isEqualTo("APPLIED");
    });
~~~

`startWorkflow` and `probe` here are application-specific helpers; they must be defined for the real domain. Queries must read **committed** state outside any test-managed transaction. Do not treat `producer.send().get()` as consumer completion. If the business outcome is rejection, wait for `REJECTED` with its code and then verify no unauthorized side effects occurred.

### 17.3. Managing Cleanup on Test Timeout

If Awaitility expires while the consumer is still running, deleting a row can trigger FK errors or affect another test. On timeout:

1. Capture available diagnostics (eventId, topic, group, last outcome, errors).
2. If possible, stop/cancel the scenario's worker and confirm it has stopped.
3. Clean up only owner-scoped data using a bounded best-effort procedure.
4. If worker shutdown cannot be guaranteed, keep data inside an isolated schema/container and destroy that entire environment after the test/job.
5. Never `TRUNCATE` shared tables or delete shared topics for a "quick cleanup."

### 17.4. Subscriber/Listener Lifecycle

When a cached Spring context keeps a `@KafkaListener` or background scheduler alive across test classes, the listener keeps reading the topic even after test method A finishes. If another test uses the same group/topic with a different configuration, two contexts may compete for assignment. Separate topics/groups per context, or manage listener containers (start/stop) with clear ownership and locks. Do not stop a context-wide listener while another test still needs it.

## 18. Choosing the Isolation Level with a Decision Flow

~~~mermaid
flowchart TD
    A[Where does the test have side effects?] --> B{Mutable state?}
    B -->|No - read-only| C[Share context/container/reference data]
    B -->|Yes| D{Owner key/namespace sufficient?}
    D -->|Yes| E[Share context/container; isolate data]
    D -->|No| F{Can separate schema/topic/group?}
    F -->|Yes| G[Share server; isolate namespace/context config]
    F -->|No| H{Modifies global server/process state?}
    H -->|Yes| I[Dedicated container/CI worker]
    H -->|No| J[Exclusive resource lock; plan refactor]
    E --> K[Bounded wait + committed assertions + cleanup owner]
    G --> K
    I --> K
    J --> K
~~~

### 18.1. Seven Decision Questions Before Enabling Parallelism

1. **Context:** do the tests share the same effective bean graph, profiles, datasource, listeners, clock, and feature flags?
2. **Server:** is the container restarted, reconfigured, or globally flushed by any test?
3. **Keys:** does every test have a unique request/event/aggregate/key prefix?
4. **Transactions:** on which connection are seed data and side effects committed, and does `@Transactional` on the test distort that boundary?
5. **Async:** can consumers/schedulers still run after the method ends; is there a terminal outcome to await?
6. **Cleanup:** does cleanup delete only the owner's data; will residue left by a process crash fail future tests?
7. **Parallel scope:** do JUnit threads, Gradle forks, and CI shards share external state; do locks actually apply across those scopes?

If any answer is unclear, prioritize instrumenting/separating scopes before increasing concurrency. Not every test has to run in parallel; what matters is **knowing why a test can or cannot run in parallel**.

## 19. Test Matrix to Verify Real Isolation

| ID | Goal | Valid sharing scope | Fault/interference to test | Oracle |
|---|---|---|---|---|
| ISO-01 | Two API tests sharing context and DB container | Context + container | Different request keys | Each test sees only its own order/outbox |
| ISO-02 | Two tests sharing immutable reference data | Context + container + reference rows | Concurrent reads of catalog table | Reference data contents remain unchanged |
| ISO-03 | Per-key cleanup | Shared container | A cleans up while B has rows | B's rows remain intact |
| ISO-04 | Test-managed transaction | Shared container | Async worker uses separate transaction | Only conclude committed state via probe |
| ISO-05 | Spring context cache | Same effective config | Remaining singleton state | No state bleed or proper owner-scoped reset |
| ISO-06 | Different context configs | Container may be shared | Different profiles/feature flags | Bean graph/behavior matches each config |
| ISO-07 | Container lifecycle | Consistent context + container | Class A ends while B still uses pool | Container is not stopped prematurely |
| ISO-08 | Kafka consumer group | Shared broker | Two listeners in same group/topic | No record stealing or intentional isolation |
| ISO-09 | Kafka DLT | Broker may be shared | Two poison events | Each DLT record maps to its exact event ID |
| ISO-10 | Redis namespace | Shared Redis instance | A deletes A's keys | B's cache/lock remains intact |
| ISO-11 | Redis global reset | Dedicated container | Calling `FLUSHALL` | Other tests are unaffected |
| ISO-12 | HTTP stub queue | Per-test stub | A gets 200, B gets 503 concurrently | A and B receive responses matching their requests |
| ISO-13 | Mutable Clock | Separate context or per-test clock | A advances clock, B asserts expiry | No cross-interference |
| ISO-14 | `@ResourceLock` within one JVM | Test-dependent context | Shared global port/stub | No overlap inside the engine |
| ISO-15 | Multiple Gradle forks | Per-worker namespace | Two processes sharing DB | No cross-fork state bleed |
| ISO-16 | Async cleanup | Context/container may be shared | Consumer runs after HTTP response | Test awaits terminal outcome before cleanup |
| ISO-17 | Schema-per-class | Shared database server | A runs its own migration | Schema B is unchanged |
| ISO-18 | Container crash/restart | Dedicated container | Kill broker/PostgreSQL | Other correctness tests do not lose service |

This is an **idea-verification matrix**, not a mandatory test checklist for every repo. Select cases based on the application's actual mutable state and separate infrastructure fault-injection tests from the fast integration suite.

### 19.1. Adversarial A/B Testing to Detect Cross-Contamination

A simple check:

1. Run A and B together on the designed shared context/container.
2. A creates `requestKey=A`, B creates `requestKey=B`, with disjoint fixtures.
3. A cleans up strictly A while B still holds data.
4. B continues to query/order/update B's state and asserts it is unchanged.
5. Run in reversed A/B order and concurrently across multiple controlled seeds/timings.

If A's cleanup breaks B, isolation is broken. If B PASSES solely because A's row exists and B uses a global count, B's oracle is broken. Record correlation IDs, expected rows, and actual rows to tell the two apart.

### 19.2. Anti-Regression Check for Cleanup

A useful SQL probe:

~~~java
long beforeB = countOrders("it-B");

cleanupOwned("it-A");

long afterB = countOrders("it-B");
assertThat(afterB).isEqualTo(beforeB);
~~~

`cleanupOwned` and `countOrders` are illustrative helpers; real tests must construct synthetic data with owners A/B, committed before asserting. If tables have FKs/cascades, check child rows as well, not just the parent count.

## 20. Antipatterns That Commonly Cause Parallel Flakiness

### 20.1. New Context per Test, Same Database and Same Fixture Key

~~~text
Test A: @DirtiesContext -> recreate Spring context
Test B: @DirtiesContext -> recreate Spring context
Both: JDBC URL points to the same PostgreSQL database
Both: INSERT orders(request_key='it-default')
~~~

Two separate contexts do not prevent unique constraint collisions. You need distinct owner keys/schemas/databases, not just `@DirtiesContext`.

### 20.2. Shared Container Stopped by Class A in AfterAll

~~~java
@AfterAll
static void stopSharedDb() {
    sharedPostgres.stop();
}
~~~

If class B (or a cached Spring context) still uses a DataSource configured for this container, it hits connection refused. Stop authority must belong to the **lifecycle owner**: the Spring context, a dedicated suite harness, or the CI worker—not an arbitrary class using the server.

### 20.3. Per-Method Test Rollback While Consumer Still Writes to DB

~~~text
Test thread: BEGIN → insert fixture → invoke service → ROLLBACK
Consumer thread: consume Kafka → BEGIN → insert projection → COMMIT
~~~

Test-managed rollback does not roll back the consumer's transaction. Never treat `@Transactional` on a test as complete fixture isolation for asynchronous workflows.

### 20.4. Mutating System Properties Between Two Parallel Tests

~~~java
System.setProperty("service.mode", "fast");
runTestA();

// Concurrently in B:
System.setProperty("service.mode", "safe");
runTestB();
~~~

System properties are JVM-global state. Moreover, Spring may read properties at startup and cache them in beans, so runtime changes do not necessarily update bean configurations. Use test-specific properties and context variants; if you truly must mutate a JVM global, lock/restore and avoid concurrent parallel/fork execution.

### 20.5. Redis `FLUSHALL`, Kafka Topic Deletion, and SQL `TRUNCATE`

Global reset operations easily lead to "passes alone, fails in suite." If a test **genuinely needs** to reset an instance/DB/topic, give it a dedicated resource. If it only needs to remove its fixture, use per-owner cleanup and verify B's data remains untouched.

### 20.6. Disabling Parallelism Everywhere to Hide a Race

Disabling parallelism is a **valid temporary measure** when stabilizing CI, provided you file a ticket with the root cause, locked scope, and isolation plan. If the production service has a real race (lost update, duplicate payment, cache leak), running tests sequentially so they pass does not prove the production code is safe.

### 20.7. Waiting 500 ms and Deleting Data

~~~java
producer.send(event).get();
Thread.sleep(500);
deleteFixture(eventId);
~~~

If the consumer is slower, side effects can still appear after cleanup. Await a terminal business outcome with a timeout and correlation; if no terminal state exists, consider designing observability/fault boundaries first.

### 20.8. Cross-Test Mock Resets

A singleton `@MockBean`/`@MockitoBean` (depending on Spring Boot/Spring Framework version) reset or re-stubbed by concurrent methods can corrupt each other's verification counts. Consider per-test mock state, separate-context bean injection, or an appropriately scoped resource lock.

## 21. CI Rollout: Scaling Parallelism Safely

You do not need to enable full concurrency all at once. A trial rollout process:

1. **Baseline:** run the suite sequentially, recording runtime, context loads, container starts, flaky cases, and peak resources.
2. **Classify:** tag tests as pure/read-only, per-owner mutable, or shared-global/migration/fault.
3. **Isolate:** add owner IDs, key-scoped queries, scoped cleanup, schema/topic/group namespaces, and terminal probes.
4. **Group:** safe fast integration tests can run concurrently; infrastructure chaos tests get dedicated containers/workers; inseparable tests use resource locks.
5. **Enable:** increase JUnit parallel threads or Gradle forks **one axis at a time**.
6. **Stress:** run repeatedly with randomized class order/shards and A/B interference scenarios; do not infer correctness from a single passing run.
7. **Observe:** compare runtime, CPU/memory, connection pools, Kafka lag, context cache misses, timeouts, and flakiness.
8. **Codify:** document the isolation policy and test tags so new test authors know whether resources may be shared.

### 21.1. Stress Runs and Reproducibility

A bug may appear only when specific tests collide under a particular interleaving. When CI fails, record:

~~~text
runId=ci-46831
shard=2-of-5
test=OrderApiIsolationIT.commitsOnlyRowsOfThisScenario
attempt=1
requestKey=it-order-6a2...
eventId=1e8...
junitParallelism=4
gradleMaxParallelForks=2
springContextId=application-2
postgresImage=postgres:16-alpine
kafkaTopic=it-orders-ci-46831-2
consumerGroup=it-orders-consumer-ci-46831-2
lastObservedState=OUTBOX_COMMITTED
failure=AwaitilityTimeout
~~~

This is a **sample manifest**, not actual test output. Names/versions must come from runtime; never fabricate "consumer committed" without an actual confirming DB probe. Preserve the first-attempt failure even when a CI rerun succeeds.

### 21.2. Reruns Do Not Solve State Ownership

If a test fails in the full suite but PASSES in isolation:

- Compare context cache keys/profiles and container lifetimes.
- Run the class in multiple orders, first in one JVM and then across multiple forks.
- Inspect fixture keys, Kafka groups/topics, and Redis prefixes.
- Check whether another test runs `TRUNCATE`, `FLUSHALL`, mapping resets, or `@DirtiesContext`.
- Check for background schedulers/listeners finishing after cleanup.
- Read committed DB state/offsets by correlation.
- If it fails only under CPU saturation, check deadlines/pools and avoid confusing saturation with business logic.

If reproducibility is low, build a **controlled interference test** with barriers/latches and resource ownership rather than increasing `Thread.sleep`.

### 21.3. Failure Evidence Needs Redaction

Log test/run IDs, synthetic request/event IDs, bean/context identity, container image/version, topic/group, SQLSTATE, statuses, timing, thread ID, and last outcome. **Do not dump** the full Spring Environment, credentials, Docker env, raw requests containing PII, auth tokens, or customer data to investigate flaky tests. Manage artifacts according to established retention and access policies.

## 22. Two Sample Suite Architectures

### 22.1. Frequently Run API–DB Integration Suite

**Goal:** verify HTTP controller → service → PostgreSQL transaction/outbox with low CI runtime.

- Reuse a single immutable `@SpringBootTest` configuration.
- PostgreSQL Testcontainer is a context-managed bean or suite-managed server with a compatible lifecycle.
- Migrations run once per database/schema when the context starts.
- Each method has its own `requestKey`/`orderId`, with committed fixtures.
- Shared reference data is read-only and immutable; mutable rows are accessed by owner.
- Do not use test-managed `@Transactional` when proving service commits.
- Use MockMvc/real API for behavior, and independent SQL queries for committed state.
- Clean up only the scenario's rows after assertions and after related async effects reach terminal state.
- Make JUnit methods concurrent only when app/test helpers are thread-safe; never mutate singleton clocks/mock state.

**Permitted conclusion:** transaction and business behavior are verified within a data-isolated context/container. You cannot conclude Kafka consumers processed events unless the test used a real broker/consumer.

### 22.2. Kafka Consumer + DB Integration Suite

**Goal:** verify event deserialization, handler committed side effects, retries/DLT, and idempotency.

- Real Kafka and PostgreSQL containers, shareable at suite/context level.
- Separate topics/groups per test class/job when testing group/offset behavior.
- Unique event ID/aggregate ID per scenario; reuse the same event ID only in duplicate tests.
- Consumer listeners have the same effective config as production within the tested scope.
- Awaitility waits for terminal outcome/committed projection by event ID.
- Retry/DLT assertions verify exact topic, event ID, and attempt metadata.
- Never delete topics/offsets globally while other classes share the broker.
- Fault-injection tests that restart brokers or corrupt configs use **dedicated containers**.
- DB data is cleaned up after consumer terminal state; never assume broker ack means completion.

**Permitted conclusion:** the consumer processes messages through a real broker and writes the right side effects by event ID. You cannot automatically conclude that an external payment workflow completed unless you observed that provider/ledger as well.

## 23. Hands-On Exercises and Interview Scenarios

### Exercise A — Choosing Context/Container/Data Scope

There are 60 integration tests verifying the Order API. They share the same Spring profile, PostgreSQL version, and application configuration. Each test creates an order using a distinct `requestKey`; no test alters database configuration or global beans.

**Prompt:** choose the sharing scope for context, container, and data; explain how to assert and clean up to enable JUnit parallelism.

**Solution guide:** you can **share the ApplicationContext and PostgreSQL container**, while giving each test its own owner `requestKey/orderId`; fixtures are seeded committed; assertions query by owner; cleanup is scoped after terminal effects. Per-method containers are unnecessary unless there are special restart/flush/migration tests.

### Exercise B — Is `@DirtiesContext` Enough?

Two Spring Boot test classes both use `@DirtiesContext` yet point their JDBC URL to the same `integration_test` database; both use `sku='ABC'` and update that stock row.

**Question:** why do they still race? Give two ways to fix it.

**Solution guide:** context cache eviction does not isolate database rows. Fix 1: per-scenario SKU/stock rows with FK relations. Fix 2: separate schema/database/container if stock cannot be separated. `@ResourceLock` can be used temporarily within one JVM, but does not protect across forks.

### Exercise C — JUnit Threads and Gradle Forks

CI runs 3 Gradle forks, each with JUnit parallelism 4. Each test updates Redis lock `lock:stock` and declares `@ResourceLock("stock-lock")`.

**Question:** does the lock prevent all 12 tests from contending on the Redis lock?

**Answer:** no. `@ResourceLock` coordinates within a single JUnit engine/JVM; forks do not share lock registries. You need key namespaces, a dedicated Redis instance per worker, or external coordination if truly using a shared lock.

### Exercise D — Kafka Consumer Group and Topic

Tests A and B have distinct event IDs but share topic `it-orders` and group ID `it-consumer`. The topic has one partition, and two consumer instances are active. Test A publishes an event and waits for A's own listener to receive the record; it occasionally times out.

**Prompt:** explain this using group assignment and redesign the isolation.

**Solution guide:** within one group, each partition is assigned to a single member; events are not guaranteed to reach listener A. To test separate listener logic, use separate topics/groups, or use a single real listener while tests observe side effects by event ID. Do not fix with sleep or longer timeouts.

### Exercise E — HTTP Stub Race

Test A enqueues HTTP 200 and test B enqueues HTTP 503 into the same MockWebServer, running in parallel. Occasionally A receives 503.

**Prompt:** choose a solution—per-test stub, request-aware mapping, or `@ResourceLock`—and state startup/complexity trade-offs.

**Solution guide:** a per-test MockWebServer is the simplest option if the gateway client is per-test or an injection boundary exists. Request-aware mappings work for a shared HTTP server using correlation. Locking works only if both A and B declare the same lock, and it does not protect across multi-JVM runs.

### Exercise F — Analyzing Rollback in API + Kafka

A test annotated with `@Transactional` creates a fixture, calls the API, and publishes an event. Afterward, the PostgreSQL order fixture rolls back, yet the Kafka consumer already committed a payment projection.

**Question:** is this a Spring transaction manager bug? How should the test be fixed?

**Solution guide:** not necessarily. The Kafka consumer and HTTP server thread run independent transactions outside the test-managed rollback. Seed/commit fixtures separately, run the API/consumer, wait for terminal outcome, assert committed DB side effects, and clean up by owner. If atomic order+event behavior is required, design and test the outbox boundary properly.

### Exercise G — Adversarial Redis Cleanup

Tests A and B run in parallel on the same Redis instance. Both create keys with separate prefixes. Test A calls `FLUSHALL` in `@AfterEach`.

**Prompt:** write an assertion proving B is affected and propose a fix.

**Solution guide:** create key B, run A's cleanup, assert key B still exists. `FLUSHALL` deletes B's key; change cleanup to delete only A's exact keys, or provision a dedicated Redis container if the test must reset the server.

### Exercise H — Cache and Clock

Test A advances a mutable singleton Clock from 10:00 to 11:00. Test B checks expiration at 10:30; both share a cached Spring context.

**Prompt:** identify the hidden shared state and choose two new designs.

**Solution guide:** use an immutable Clock/context-separated config, or pass a per-scenario Clock into the domain service; avoid mutable global clocks in concurrent tests. Also consider time-dependent cache entries: use scoped resets or appropriate key/clock identity.

### Exercise I — When Must a Dedicated Container Be Provisioned?

A resilience test needs to kill PostgreSQL mid-transaction; 40 other API integration tests use that same PostgreSQL container.

**Solution guide:** provision a dedicated container and client context for the resilience test. Do not put `@ResourceLock` only on the resilience class and assume all other tests will pause, especially across forks/shards. Dedicated infrastructure or explicit CI suite scheduling is required.

### Exercise J — Designing a "Do Not Delete Others' Data" Test

Given the tables:

~~~sql
create table orders(
    id uuid primary key,
    request_key text not null unique
);

create table outbox_events(
    id uuid primary key,
    order_id uuid not null references orders(id),
    event_id uuid not null unique
);
~~~

Write a setup creating A and B, cleaning up only A, and asserting B still has its order/outbox. Account for FK ordering, duplicate IDs, and mid-test failures. **Solution guide:** distinct owner IDs; delete A's outbox by order ID first, then order A; query B by requestKey/eventId. Never use global `TRUNCATE`.

### Exercise K — Gherkin for Parallel Isolation

~~~gherkin
Feature: Concurrent order integration tests do not leak state

  Scenario: Two independent requests share infrastructure safely
    Given one Spring application context and one PostgreSQL test server
    And scenario A owns requestKey A and orderId A
    And scenario B owns requestKey B and orderId B
    When A and B submit orders concurrently
    Then A observes only its committed order and outbox
    And B observes only its committed order and outbox
    When A cleans up its own fixture
    Then B's committed order and outbox remain unchanged
    And neither scenario deletes shared reference data
~~~

To turn this into a JUnit integration test, verify concurrent execution checkpoints (barrier/latch if a race matters), independent transaction commits, owner-scoped SQL assertions, and bounded timeouts—not just comparing HTTP 201 on both.

## 24. Isolation Design Checklist for Integration Tests

### 24.1. Context and Bean Lifecycle

- [ ] I know which test classes can share the same effective Spring context cache key.
- [ ] Shared singleton beans are immutable/thread-safe or have clearly namespaced state.
- [ ] Profiles, properties, bean overrides, feature flags, and Clock mode are intentional.
- [ ] `@DirtiesContext` is not used as a substitute for database/broker cleanup.
- [ ] When a context cache is reused, containers owned by the context are not stopped prematurely by another class.
- [ ] Static maps, system properties, Locale, TimeZone, and thread-local state are isolated/restored.

### 24.2. Containers and External Services

- [ ] Container start/stop has a concrete owner: method, class, Spring context, or suite/CI worker.
- [ ] Testcontainers images/versions/connection details align with the module under test.
- [ ] Host ports are never hard-coded when using Testcontainers mapped ports.
- [ ] Fault injection, restart, flush, and global DDL tests use dedicated resources or sufficiently scoped coordination.
- [ ] Reusable containers are not enabled by default in CI correctness suites without reliable resets/namespaces.
- [ ] Shared containers have sufficient capacity for connections, consumers, CPU, and memory.

### 24.3. Data and Transactions

- [ ] Every test has unique owner keys and event/aggregate IDs for mutable data.
- [ ] Shared reference data is read-only and never deleted by cleanup.
- [ ] SQL assertions filter by requestKey/eventId/tenant; global counts are never used as oracles.
- [ ] Cleanup deletes children before parents and only removes rows belonging to the scenario.
- [ ] No `TRUNCATE`/`DELETE` without owner scope exists on a shared database.
- [ ] Fixtures needed by downstream readers are committed before Act.
- [ ] Test-managed `@Transactional` does not distort the commit semantics being verified.
- [ ] Tests query committed state through an appropriate connection/context, not an unflushed cache.
- [ ] If using per-schema isolation, migrations, connection pools, and async workers all target the right schema.
- [ ] Mid-test failures do not cause leftover data to collide with the next run thanks to unique keys/namespaces.

### 24.4. Messaging, Redis, and HTTP Stubs

- [ ] Kafka topics/groups/DLTs/consumer offsets are isolated per test requirements.
- [ ] Every event has an event ID stable across retries/redeliveries.
- [ ] Consumer side effects are awaited by terminal outcome rather than treating broker ack as completion.
- [ ] Redis key namespaces are actually used by the application; `FLUSHALL` is never called on shared servers.
- [ ] MockWebServer response queues or WireMock scenarios are never consumed/reset by other tests.
- [ ] HTTP clients/base URLs/connection pools match the stub's lifecycle.

### 24.5. Parallel Execution and CI

- [ ] JUnit parallel modes, class lifecycles, and Gradle `maxParallelForks` are configured intentionally.
- [ ] `@ResourceLock`/`@Isolated` are treated strictly as JVM-scoped and do not protect external workers/shards.
- [ ] Async tests have bounded waits, last-known-state diagnostics, and post-terminal cleanup.
- [ ] I ran A/B interference checks to detect cleanup bugs or state bleed.
- [ ] I know which test groups must run separately due to restarts/migrations/global config.
- [ ] CI records run/shard/test ID, correlation, context/container version, failure type, and owner keys.
- [ ] No credentials, tokens, PII, or full environment dumps are logged in diagnostics.
- [ ] Share/isolate decisions are based on measured throughput and flakiness, not just a hunch that tests are fast.
- [ ] Test conclusions are bounded strictly to **the boundaries and side effects actually observed**.

## 25. Summary

**Choosing the sharing scope for context, containers, and data is a problem of state ownership, not merely startup speed.** Spring TestContext caching reuses bean graphs and connection pools; Testcontainers reuses server processes; yet neither prevents mutable rows, Kafka offsets, Redis keys, HTTP stub queues, or singleton clocks from cross-contaminating scenarios.

A consistently effective baseline for continuous CI integration tests is: **share contexts with equivalent immutable configuration; share containers unless global resets or fault injection are involved; isolate data by request/event/aggregate ID or by schema/topic/group as needed**. Escalate isolation to a dedicated database/container/CI worker when a test must alter server-wide state. Use JUnit resource locks for rare unseparable resources while understanding their single-JVM boundary; never treat them as coordination across Gradle forks.

When crossing APIs, databases, messaging, and external dependencies, always await and assert **committed side effects by owner ID** before cleanup, and log context/correlation metadata to investigate CI races. A suite can run fast and in parallel **only when tests have no authority to corrupt each other's state**; the ultimate goal is accurate, reproducible, and easily diagnosable testing—not maximizing thread counts.
