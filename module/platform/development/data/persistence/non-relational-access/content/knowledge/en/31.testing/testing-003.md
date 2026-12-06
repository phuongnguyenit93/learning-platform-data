# Data Setup, Test Isolation, and Resource Cleanup

## 1. Lesson Objectives

When testing Java applications connected to MongoDB, Redis, Cassandra, and Neo4j, creating a few records and running assertions is usually straightforward. The harder part is ensuring that **each test sees the exact data state it expects**, does not depend on previously executed tests, is not modified by tests running in parallel, and does not leave behind data or processes that affect subsequent runs.

In the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module, we use Java drivers and read/write patterns suited to four NoSQL models: document, key-value, wide-column, and graph. Because each datastore has different storage, query, transaction, and resource management mechanisms, a data cleanup strategy that works for MongoDB is not necessarily right for Redis, Cassandra, or Neo4j.

This lesson helps you:

1. Create purposeful **test fixtures** that are small enough, reproducible, and express the business relationships under verification.
2. Choose an appropriate **isolation** level: by container, database/keyspace, collection, namespace, tenant/test ID, or transaction.
3. Manage the lifecycle of Testcontainers, Java clients, connections, sessions, and asynchronous resources.
4. Clean up resources **even when assertions fail**, without accidentally deleting data belonging to other tests or other environments.
5. Verify independence under randomized execution order, repeated runs, and parallel execution.
6. Distinguish between data, schema, cache state, and external resources; a single `DELETE` statement does not necessarily return the system to its initial state.

The desired outcome is a repeatable integration test suite with predictable execution time and resource scope that catches both NoSQL query bugs and data lifecycle management defects.

## 2. Three Concepts to Separate

| Concept | Question | Example |
| --- | --- | --- |
| **Data setup / seed** | What initial data does the test need? | Create tenant A, two orders belonging to tenant A, and one order belonging to tenant B. |
| **Isolation** | Can a test see or modify another test's data? | Each test uses its own MongoDB database or a separate `runId` filtered in every query. |
| **Resource teardown / cleanup** | What remains to be reclaimed after the test? | Delete documents, cache keys, graph nodes, test keyspaces; close sessions/clients; stop containers. |

Isolation and cleanup **complement each other**: cleanup handles what remains after a test; isolation prevents interference while two tests run concurrently or when cleanup is interrupted. If you rely solely on `@AfterEach` to wipe an entire shared collection, two tests running in parallel can still corrupt each other's data before the cleanup step even begins.

Key properties:

- **Order independence:** Test B does not need to run after Test A to have data.
- **Repeatability:** Running the 1st time or the 100th time yields the same result given the same inputs and conditions.
- **Failure isolation:** One test's failure does not cause cascading failures in subsequent tests.
- **Environment isolation:** Never delete or pollute development, staging, or production databases.
- **Diagnosability:** When a failure occurs, you can tell which fixture, operation, and data were involved.

## 3. Determine the Test Level Before Building Fixtures

Not every test needs to start all four NoSQL stores.

| Test type | Dependencies and data | What should be verified |
| --- | --- | --- |
| **Unit test** | Mocked/stubbed objects or ports, or an in-memory model controlled by the test; no database. | Business branching, pure mapping, validation, query selection rules. |
| **Repository/adapter integration test** | Real MongoDB/Redis/Cassandra/Neo4j at the target version; minimal fixture. | Queries, codecs, indexes/constraints, transactions, TTL, driver behavior, permissions, or consistency. |
| **Service integration test** | Several real datastores and related dependencies; data isolated per test. | Service → adapter → client flow; error handling and cache/database interaction. |
| **End-to-end test** | Application and realistic integrated environment; resources with distinct identifiers. | Behavior over HTTP/messages, retries, asynchronous synchronization, and cleanup across multiple systems. |

**Test doubles** are suitable for business algorithms, but they do not prove that an actual Cypher, CQL, or BSON query works properly. Conversely, spinning up a NoSQL cluster for every unit test makes the test suite slow, flaky, and hard to debug. Choose a level of fidelity matching the risk you want to test.

For integration tests, **Testcontainers** or isolated ephemeral environments are usually preferred so you have a real database and driver. Image/database versions must be pinned to match the deployment environment; do not assume a mock can simulate behaviors such as Redis TTL, MongoDB shard discovery, or Cassandra consistency.

## 4. Lifecycle of an Integration Test

```mermaid
flowchart TD
    A[Start container / verify test endpoint] --> B[Create schema, indexes, and test permissions]
    B --> C[Before each test: allocate namespace, IDs, and assumed time]
    C --> D[Seed minimal fixture for the scenario]
    D --> E[Execute action via service/adapter/driver]
    E --> F[Assert results and storage side effects]
    F --> G[AfterEach/finally: cancel tasks, delete test data]
    G --> H[AfterAll: close clients, sessions, and stop container]
```

A recommended operational order:

1. **Provision foundational resources** once per class/suite when appropriate: container, schema, indexes, keyspace, and client connection pool.
2. **Allocate an isolated scope** for each test before writing data: database, run ID, key prefix, partition key, or graph marker.
3. **Build the fixture** according to the test's own conditions, creating only the data needed to prove the behavior.
4. **Execute and assert** through the exact path production uses; do not call the driver directly in assertions if the goal is to verify the service.
5. **Clean up** data by exact namespace in `@AfterEach`/`finally`, even when the test fails. When setup can fail partway through, record allocated resources so they can be cleaned up.
6. **Close foundational resources** at the end of their ownership scope: cursors, sessions, clients, executors, subscriptions, and containers according to ownership rules.

Cleanup must be designed to be **idempotent**: calling it twice has the same desired effect—for example, deleting a nonexistent document should not raise a business error. However, infrastructure errors that prevent cleanup from executing must be recorded rather than silently ignored.

## 5. Choosing Isolation Boundaries

| Strategy | Advantages | Limitations and considerations |
| --- | --- | --- |
| **Separate container per test** | Strong data, process, and configuration isolation; easy to test fault configurations. | Slow startup and high RAM/CPU cost, especially with Cassandra. |
| **Shared container, separate database/keyspace** | Saves startup time; good schema and data isolation if supported by the engine. | Requires creating/dropping schemas; not all DBs support separate databases or dynamic creation permissions. |
| **Shared container, separate collection/table** | Isolates operations at the table/collection level; easy to test separate indexes. | Must avoid name collisions, migration conflicts, and missing secondary collections. |
| **Shared table with `testRunId`/`tenantId`** | Fast and supports parallel runs if every query is scoped. | A single unfiltered command can see other tests' data; harder cleanup; requires testing filters. |
| **Transaction rollback** | Convenient in DBs/operations with full support. | Does not apply uniformly to Redis, Cassandra, Neo4j, and MongoDB; transactions have specific scopes, configs, and conditions. |
| **Delete all data after each test** | Simple when the resource is exclusively dedicated to one test. | Dangerous in shared environments or parallel runs; may wipe schemas/indexes or another test's data. |

**Decision rule:** prefer the strongest isolation unit that still fits within your speed/CI budget. For tests verifying error handling, permissions, or migrations, a dedicated container may be required. For repository tests repeating hundreds of scenarios, a shared container with separate databases/namespaces is usually more efficient.

Do not rely on tests currently "not running in parallel" to justify `FLUSHALL` or `DROP DATABASE` on a shared endpoint. Ensure by configuration from the start that endpoints and delete permissions are confined to an isolated test environment.

## 6. Creating Small, Purposeful, Reproducible Fixtures

A good fixture makes clear *why* each record exists. Suppose you test an API that only returns orders for a given tenant:

| ID | Tenant | Owner | Status | Role in test |
| --- | --- | --- | --- | --- |
| `order-a1` | `tenant-a` | `user-a` | `NEW` | Expected result to be found. |
| `order-a2` | `tenant-a` | `user-b` | `PAID` | Verifies owner filtering if required by the use case. |
| `order-b1` | `tenant-b` | `user-c` | `NEW` | Canary to detect queries leaking another tenant's data. |

Fixtures can be created via builders/factories:

```java
record OrderSeed(String id, String tenantId, String ownerId,
                 String status, Instant createdAt) {}

final class OrderFixtures {
    static OrderSeed order(String id, String tenant, String owner,
                           String status, Instant at) {
        return new OrderSeed(id, tenant, owner, status, at);
    }
}
```

The test must make clear which objects are created, which values are significant, and what invariant is being verified. Factories reduce code duplication, but **should not silently generate dozens of hidden records** that make the test hard to understand. If random data is used, save a fixed seed or log the seed on failure so the run can be reproduced.

### 6.1. Time and IDs Must Be Controlled

Hard-to-reproduce failures often come from `Instant.now()`, default timezones, unlogged random IDs, or TTLs expiring while CI is slow. At the business layer, inject a `Clock`:

```java
Clock testClock = Clock.fixed(
    Instant.parse("2026-01-15T09:30:00Z"),
    ZoneOffset.UTC
);

// Production service receives Clock via constructor.
// Avoid scattering System.currentTimeMillis() across logic.
```

Timestamps remain stable and independent of the CI machine. For IDs, distinguish two needs: **readable, fixed IDs within a test** for clear assertions, and **unique namespaced IDs across tests/suites** to avoid collisions. For example, `runId + ":order-a1"` combines both.

For real Redis TTL testing, expiration time is determined by the **Redis server**; Java's `Clock.fixed` does not make Redis TTL run faster. Use a short TTL with sufficient margin, finite timeouts, and Awaitility/appropriate polling, or separate business time unit tests from expiration integration tests. Avoid `Thread.sleep(5000)` as the default for every test.

### 6.2. Seed Along the Appropriate Path for What Is Being Tested

When testing a repository read path, you can insert directly via the driver/collection to isolate the read logic. When testing a create flow, feed inputs through the service/API and verify the data in storage. **Do not seed through the exact method under test if seeding depends on that method's behavior**; a bug in the seeding path can mask a real defect.

After setup, you can verify fixture invariants (correct record count, correct tenant, and indexes/constraints) before executing the main action. When an assertion fails, the message should state the test case and expected value clearly, avoiding mysterious failures caused by an empty fixture.

## 7. Testcontainers: Integration Environments with Clear Lifecycles

**Testcontainers** lets JUnit start ephemeral Docker containers using version-pinned images. It exposes the actual host/port from the running container, making it convenient to run tests with real drivers.

Conceptual dependency template in Maven (adjust versions/BOM to the active project):

```xml
<!-- Test scope; versions managed by the project's BOM/test dependencies. -->
<dependency>
  <groupId>org.testcontainers</groupId>
  <artifactId>junit-jupiter</artifactId>
  <scope>test</scope>
</dependency>
<dependency>
  <groupId>org.testcontainers</groupId>
  <artifactId>mongodb</artifactId>
  <scope>test</scope>
</dependency>
```

Testcontainers versions may change artifact/module names or APIs; check the project's actual dependency set. Dependencies also require JUnit 5 and the MongoDB driver. For Redis you can use `GenericContainer`; Cassandra/Neo4j have dedicated modules if they support your target version.

### 7.1. Choosing Container Lifecycle

- `@Container static` with `@Testcontainers`: the container is typically started by the JUnit extension and shared across the class's methods, then stopped according to the extension lifecycle.
- `@Container` on an instance field: can create a container per test instance/method, with higher startup cost.
- Containers reused across multiple test classes/suites should only be used when lifecycle/cleanup management is explicit; do not mix with a cached Spring context without controlling the endpoint.
- Testcontainers reuse mode is a local development convenience, **not a default guarantee of CI isolation**. Use it only once leftover container state has been accepted and handled.

Never hardcode `localhost:27017` or `localhost:6379` in tests when containers have dynamically mapped ports. Retrieve URIs and mapped ports through the Testcontainers API; CI may run multiple builds concurrently.

## 8. Complete Example: MongoDB + JUnit 5 with a Separate Database per Test

This is a minimal integration test example using the MongoDB Java Driver and Testcontainers, suited to demonstrate fixture creation, isolation, and cleanup. Imports/dependencies should match the Testcontainers, MongoDB Java Driver, and JUnit 5 versions in use.

```java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import org.bson.Document;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.MongoDBContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import java.util.UUID;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Testcontainers
class OrdersMongoIT {
    @Container
    static final MongoDBContainer mongo = new MongoDBContainer(
        DockerImageName.parse("mongo:7.0")
    );

    private MongoClient client;
    private String databaseName;
    private MongoCollection<Document> orders;

    @BeforeEach
    void setUp() {
        // Unique name per test method, containing only letters/digits/_.
        databaseName = "it_" + UUID.randomUUID()
            .toString().replace("-", "");

        client = MongoClients.create(mongo.getReplicaSetUrl());
        orders = client.getDatabase(databaseName)
            .getCollection("orders");
    }

    @Test
    void readsOnlyOrdersForRequestedTenant() {
        orders.insertMany(java.util.List.of(
            new Document("_id", "a1")
                .append("tenantId", "tenant-a")
                .append("status", "NEW"),
            new Document("_id", "a2")
                .append("tenantId", "tenant-a")
                .append("status", "PAID"),
            new Document("_id", "b1")
                .append("tenantId", "tenant-b")
                .append("status", "NEW")
        ));

        long resultCount = orders.countDocuments(
            Filters.eq("tenantId", "tenant-a")
        );

        assertEquals(2L, resultCount);
    }

    @AfterEach
    void cleanUp() {
        try {
            if (client != null && databaseName != null) {
                client.getDatabase(databaseName).drop();
            }
        } finally {
            if (client != null) {
                client.close();
            }
        }
    }
}
```

Explanation of the example's boundaries:

1. The MongoDB container has class-level lifecycle, avoiding per-method startup. **The test database has a unique name per method**, isolating data when multiple tests run against one container.
2. The test method creates its input data explicitly; it does not depend on the outcome of another method.
3. `@AfterEach` drops only the database created by this test and still closes the client in `finally`. Cleanup proceeds even if an assertion in the test method fails.
4. This snippet checks a MongoDB predicate at the driver level; to test **the real service/repository**, replace `countDocuments` with the repository method and assert results by tenant/owner.
5. This is a **simple integration test**, without indexes, auth, transactions, or failover. If the real environment requires more complex replica sets/sharding, choose a topology matching the test objective.
6. If CI is killed abruptly, `@AfterEach` may not run; a suite-scoped dedicated container and Testcontainers' reaper mechanism help reduce leftovers. Shared environments still need their own orphan cleanup strategy.

**Important:** `drop()` is safe only because `databaseName` is generated by the test itself and the client points to a verified test container. Do not copy this database-dropping logic into an integration test that uses a URI taken from an unprotected environment.

### 8.1. Connecting Spring Boot to a Container

If tests use Spring Data MongoDB, `@DynamicPropertySource` can inject the URI into the ApplicationContext instead of hardcoding it:

```java
@SpringBootTest
@Testcontainers
class OrdersRepositorySpringIT {
    @Container
    static final MongoDBContainer mongo =
        new MongoDBContainer(DockerImageName.parse("mongo:7.0"));

    private static final String TEST_DB = "it_orders_"
        + UUID.randomUUID().toString().replace("-", "");

    @DynamicPropertySource
    static void configureMongo(DynamicPropertyRegistry registry) {
        registry.add("spring.data.mongodb.uri",
            () -> mongo.getReplicaSetUrl(TEST_DB));
    }

    // @Autowired repository and test cases...
    // Clean up documents or drop the class-dedicated database on completion.
}
```

This example assumes Spring Boot 3/Spring Test, Testcontainers, and a URI-based MongoDB configuration. Property details may vary by framework version. `TEST_DB` is **one dedicated database per class**; if multiple methods share it, per-method setup/cleanup is required, and test methods must not wipe all data during parallel execution. If context caching is used across classes while endpoints/containers change, consider `@DirtiesContext` at the appropriate scope or a container whose lifecycle is no shorter than the ApplicationContext's.

`@Transactional` is not a universal "reset button" for all NoSQL databases. MongoDB transactions require an appropriate topology/configuration and only roll back operations belonging to that transaction; Redis writes, Cassandra operations, and out-of-band events do not automatically roll back with a MongoDB transaction.

## 9. Redis: Isolate by Prefix and TTL, Avoid Wiping the Whole Server

Redis stores data in a keyspace; caching applications also involve TTL, eviction, Lua scripts, key patterns, and connection state. A cache test should create its own key namespace:

```text
it:<suiteId>:<testId>:orders:a1
it:<suiteId>:<testId>:orders:a2
it:<suiteId>:<testId>:cache:customer-5
```

Example of testing Redis with Lettuce and a `GenericContainer` (abbreviated snippet; add corresponding JUnit/Testcontainers/Lettuce imports):

```java
@Testcontainers
class RedisCacheIT {
    @Container
    static final GenericContainer<?> redis = new GenericContainer<>(
        DockerImageName.parse("redis:7.2-alpine"))
        .withExposedPorts(6379);

    private RedisClient client;
    private StatefulRedisConnection<String, String> connection;
    private String prefix;
    private final Set<String> createdKeys = new HashSet<>();

    @BeforeEach
    void setUp() {
        String uri = "redis://" + redis.getHost() + ":"
            + redis.getMappedPort(6379);

        client = RedisClient.create(uri);
        connection = client.connect();
        prefix = "it:" + UUID.randomUUID() + ":";
    }

    @Test
    void cacheEntryCanBeRead() {
        String key = prefix + "order:a1";
        createdKeys.add(key); // Register cleanup before the write operation.
        connection.sync().setex(key, 600, "{\"status\":\"NEW\"}");

        assertEquals("{\"status\":\"NEW\"}",
            connection.sync().get(key));
    }

    @AfterEach
    void cleanUp() {
        try {
            if (connection != null) {
                for (String key : createdKeys) {
                    connection.sync().del(key);
                }
            }
        } finally {
            createdKeys.clear();
            if (connection != null) connection.close();
            if (client != null) client.shutdown();
        }
    }
}
```

Each test has its own prefix; every created key must be tracked or found and cleaned up within that test's scope. In a real system, an adapter may create secondary keys such as indexes, locks, counters, or invalidation markers; include them in the cleanup contract. Set a finite TTL to reduce the risk of keys lingering forever if the test process is killed; **TTL does not replace proper cleanup**.

Avoid `FLUSHALL`/`FLUSHDB` if there is any chance Redis is shared or tests run in parallel. Even a dedicated Redis container for a test class requires care when methods run concurrently. With Redis Cluster, a prefix does not necessarily place keys in the same hash slot; use hash tags intentionally if multi-key APIs require them, while avoiding unnecessary hot slots.

**Testing TTL:** assert cache and expiration logic using a polling utility with a timeout; do not hardcode that Redis will delete a key at the exact millisecond. Distinguish a key being "logically expired" from when Redis internally reclaims memory.

## 10. Cassandra: Keyspaces, Partitions, and Schema Agreement

Cassandra has concepts of **keyspace**, **table**, **partition key**, replication, consistency level, TTL/tombstones, and schema synchronization. Therefore, bulk deletion is not the same as in MongoDB or Redis.

### 10.1. Dedicated Keyspace per Suite/Class

On an isolated Cassandra test container, you can create a dedicated keyspace per class or suite:

```sql
CREATE KEYSPACE it_abc123
WITH replication = {
  'class': 'SimpleStrategy',
  'replication_factor': 1
};

CREATE TABLE it_abc123.events_by_tenant (
    tenant_id text,
    test_run_id text,
    event_id uuid,
    state text,
    PRIMARY KEY ((tenant_id, test_run_id), event_id)
);
```

The keyspace `it_abc123` is generated by the test from a safe character set, **never concatenated directly from user input**. Keyspace/table names are CQL identifiers, not bound like values in a prepared statement. Generate them from an allowlisted rule and track the list of allocated resources.

For each test, use a separate `test_run_id` and query with the full partition key. On cleanup, you can delete the test's partition or drop the entire keyspace when the class finishes. Deleting many rows/partitions via CQL can create **tombstones**, affecting subsequent performance measurements. If the goal is benchmarking/tombstone behavior, use a dedicated data environment recreated in a controlled manner rather than running benchmarks on a keyspace that just underwent thousands of deletes.

### 10.2. Creating Schema and Waiting for System Readiness

After DDL statements, tests must ensure the cluster is ready to handle queries before seeding. On multi-node clusters, account for **schema agreement** and node status; simply opening a CQL socket does not prove every table/index exists on all nodes.

When using the Java Driver, a `CqlSession` is typically reused over an appropriate scope and closed when the suite/class finishes. Do not open/close a session per record; do not share a session and mutate its default keyspace arbitrarily across tests. Queries should specify the keyspace explicitly or use a session configured for the proper context.

### 10.3. Common Pitfalls in Cassandra Cleanup

- `TRUNCATE table` deletes data across the **entire table**, which is unsuitable when multiple tests share a table or keyspace.
- Key-based `DELETE` does not prove all test-related data was removed if the test also wrote to multiple tables/materialized views.
- TTL also creates tombstones; it is not an instant, zero-cost data reset mechanism.
- Changing consistency levels or topology can cause reads/writes immediately after cleanup to observe different states depending on conditions.
- If a test performs async batch writes, complete or cancel those writes before teardown so they do not write back into a just-cleaned partition.

If a keyspace is exclusively owned by one class, `DROP KEYSPACE` in `@AfterAll` can be simpler than deleting individual rows; however, DDL operations have overhead, so wait for clients to stop using it and ensure no other test still references it.

## 11. Neo4j: Creating Graphs and Deleting Only the Test Subgraph

Neo4j stores nodes, relationships, and properties. Fixtures often need **a small, structurally accurate graph** rather than a set of independent documents. For example:

```cypher
CREATE (u:TestUser {
  id: $userId, testRunId: $testRunId
})
CREATE (p:TestProject {
  id: $projectId, testRunId: $testRunId
})
CREATE (u)-[:TEST_MEMBER_OF]->(p)
```

When testing a project membership query, include both positive cases and negative cases such as another user without the relationship. Execute through the real `Driver`/`Session` with Cypher parameters; never take IDs from a previously run test's fixture.

Cleanup in a **test-dedicated** graph, when every node in the subgraph carries `testRunId`:

```cypher
MATCH (n)
WHERE n.testRunId = $testRunId
DETACH DELETE n
```

`DETACH DELETE` also deletes relationships attached to the selected nodes. Therefore, **use it only when the fixture graph is completely isolated**, without creating edges from test nodes to shared nodes or data that must be retained. If external relationships exist, cleanup must be explicitly designed around the set of IDs/nodes/relationships owned by the test; never run `MATCH (n) DETACH DELETE n` on a potentially shared graph.

Some Neo4j editions/deployments support multiple databases, but do not assume this feature is always available. When a dedicated database is unavailable, use explicit label and property namespaces, an isolated test container, or a completely dedicated graph.

**Resources to close:** `Result`/streams must be consumed or closed via the proper API, `Session` closed after each test operation, and `Driver` may live at class/suite scope and must be closed on completion. Do not run cleanup while another test transaction is still open. To test transaction rollback, use an explicit Neo4j transaction; do not rely on another store's rollback to delete the graph.

## 12. Testing Workflows Across Multiple Datastores

A use case may simultaneously write to MongoDB, update the Redis cache, emit events to Cassandra, and write relationships to Neo4j. **Cleaning up each store is not a distributed transaction.** If a test fails after only two of the four write steps succeed, teardown must still locate and reclaim the created resources.

```mermaid
sequenceDiagram
    participant T as JUnit test
    participant M as MongoDB
    participant R as Redis
    participant C as Cassandra
    participant N as Neo4j
    T->>T: Allocate unique testRunId
    T->>M: Seed order in test database
    T->>R: Write cache key with test prefix
    T->>C: Write event to test partition
    T->>N: Create test nodes + relationships
    T->>T: Execute workflow, assert
    Note over T: finally / AfterEach
    T->>N: Delete subgraph for testRunId
    T->>C: Delete test partition or keyspace
    T->>R: Delete created keys
    T->>M: Drop test database/collection
    T->>T: Close clients, sessions, executors
```

Cleanup order depends on business relationships and running asynchronous jobs. A realistic design often requires **quiescence** first: wait for the test's jobs/events to finish or cancel them, shut off sources generating new writes, and then clean up data. If you clean up before a consumer finishes processing, the consumer can recreate Redis keys or documents after teardown.

You can design a `FixtureScope implements AutoCloseable` holding a list of cleanup actions registered as soon as each resource is allocated. Execute cleanup actions in **reverse order of dependency creation**, continue remaining steps if one step fails, and aggregate cleanup errors into a report. Never swallow teardown exceptions, as that leaks garbage data into subsequent tests.

### 12.1. Example Cleanup Management Scope

```java
final class FixtureScope implements AutoCloseable {
    private final Deque<AutoCloseable> actions = new ArrayDeque<>();

    void onCleanup(AutoCloseable action) {
        actions.push(action);
    }

    @Override
    public void close() throws Exception {
        Exception first = null;

        while (!actions.isEmpty()) {
            try {
                actions.pop().close();
            } catch (Exception ex) {
                if (first == null) {
                    first = ex;
                } else {
                    first.addSuppressed(ex);
                }
            }
        }

        if (first != null) {
            throw first;
        }
    }
}
```

Conceptual usage:

```java
try (FixtureScope fixture = new FixtureScope()) {
    // Allocate namespace, clients, data...
    // fixture.onCleanup(() -> deleteOnlyThisTestsKeys());
    // fixture.onCleanup(() -> dropOnlyThisTestsDatabase());
    // Business assertions.
}
```

Using `push` means actions registered **later** run **first**. Register cleanup immediately upon successful resource creation so that half-failed setups can still reclaim whatever was created. Avoid registering a DB drop before finishing closing tasks/clients that still write to the DB; the order should reflect real dependencies.

Using `try-with-resources` also keeps the test exception as the primary error and attaches cleanup failures as suppressed exceptions when possible. In a standalone `@AfterEach`, the test framework also provides error aggregation mechanisms; do not swallow or replace errors just to make a test "green."

## 13. Testing Asynchronous Flows, Retries, and Eventual Consistency

NoSQL flows may involve read replicas, async cache invalidation, event consumers, CDC, materialized views, TTL, and retries. A test becomes flaky if it performs a write and immediately asserts that every component sees the final data.

**Distinguish three expectations:**

1. **Read-your-writes** on the same connection/transaction according to supported semantics.
2. **Eventual convergence** after consumers or replicas catch up.
3. **Invariants that must always hold**, such as never returning another tenant's order even if the cache is stale.

For asynchronous behavior, use an **eventually assertion with a finite timeout**. For example, with Awaitility:

```java
await()
    .atMost(Duration.ofSeconds(10))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() ->
        assertEquals("DELIVERED",
            orderReadModel.findStatus(trustedTenantId, orderId))
    );
```

Use this polling pattern only for truly **eventually consistent** properties. Do not turn every assertion into `await`, as that masks immediate logic bugs and delays failure detection. Timeouts should match SLAs, not be stretched to minutes simply because CI is occasionally slow; if an increase seems needed, measure queue/consumer lag, retries, and environmental latency first.

Before cleanup, ensure background work has completed or been canceled and no longer has permission to write test data. If a consumer retries after data is deleted, it may resurrect the fixture. With a container dedicated to a single test, stopping producers/consumers and then destroying the container can be more reliable than trying to delete data store by store.

## 14. Parallel Execution: Data and Resource Contention Risks

**Isolation by ID** is effective only if every read, write, delete, update, and cleanup operation obeys that scope. Common contention patterns:

- Two tests both use `order-001` or `tenant-a` as keys in a shared collection/table.
- One test calls `deleteAll()`, `TRUNCATE`, `FLUSHDB`, or `MATCH (n) DETACH DELETE n` while another test is reading.
- `@BeforeAll` in two classes both create an index/schema with the same name, and one class drops it before the other finishes.
- A cached Spring ApplicationContext uses a stopped container endpoint or properties from an earlier class.
- An executor/job belonging to Test A keeps writing after Test A's teardown, polluting Test B's scope.
- Hardcoded ports cause concurrent CI builds to fight over a service.

Control strategies:

1. Dedicated namespaces at the right granularity; use test- or suite-generated IDs with scoped query rules.
2. Separate databases/keyspaces/graphs where possible, or dedicated containers for scenarios with destructive operations.
3. When only one shared resource exists and cleanup is table-wide, configure tests to **run sequentially intentionally** and document why. Do not rely on implicit execution order.
4. If using `@TestInstance(PER_CLASS)` or shared mutable fields, verify thread safety; fixture `Set`/`List` instances used in teardown must belong to individual tests.
5. Limit the number of Cassandra/Neo4j containers starting simultaneously according to CI CPU/RAM budgets to avoid false timeouts.
6. Run repeatedly with different orderings and real parallel configuration, not just a single sequential run on a laptop.

**DB transaction isolation does not replace test isolation.** Transactions protect certain operations per database semantics, but tests can still contend over caches, queues, indexes, schemas, or background resources.

## 15. Preventing Accidental Cleanup Against the Wrong Environment

Even if repository tests are designed to use ephemeral endpoints only, CI configurations can change or environment variables can be overridden. Any `DROP DATABASE`, `FLUSHALL`, or `DROP KEYSPACE` command must be protected by design, for example:

- Tests start containers within the run itself and obtain URIs/mapped ports from those containers; do not take arbitrary URIs from shared profiles for destructive integration tests.
- Database/keyspace names start with a controlled prefix (`it_...`) and are generated during the test run, never accepted from HTTP requests.
- Test credentials are restricted to the test area; never use production secrets or production admin privileges.
- In shared test environments, cleanup deletes only the exact IDs/keyspaces allocated, never executing system-wide commands.
- If resource ownership metadata is unclear, **stop and report an error** instead of guessing a name to delete.
- In pipelines, attach the run's label/ID to external resources (topics, queues, buckets, indexes, databases) so orphans can be found and cleaned up after a killed job.

Fixture data must use **synthetic** accounts, orders, and identifiers. If production-like shapes/distributions are needed, generate synthetic data or properly sanitized data; never copy raw PII/tokens/credentials from production into test logs or seed files.

## 16. Resource Cleanup: Not Just Deleting Records

A properly concluding test must check these resource groups:

| Resource type | Examples | How should it be closed/cleaned up? |
| --- | --- | --- |
| Data | MongoDB documents, Redis keys, Cassandra partitions, Neo4j nodes/relationships | Delete within test scope or drop the test-owned database/keyspace/container. |
| Schema/index | Collections, tables, indexes, constraints, temporary keyspaces | Drop at the end of the ownership scope without removing schemas of running tests. |
| Client | `MongoClient`, Lettuce `RedisClient`, Cassandra `CqlSession`, Neo4j `Driver` | Close according to lifecycle; do not open a new client per row or leave internal thread pools alive. |
| Connection/session | Redis connection, Neo4j `Session`/`Transaction`, cursor/result | Close when done, especially on test exceptions or unconsumed streams. |
| Async | Executor, CompletableFuture, scheduled retry, subscriber, consumer | Await/cancel and shut down with timeout; prevent tasks from running after cleanup. |
| Container | MongoDB/Redis/Cassandra/Neo4j test instances | Let the Testcontainers extension/lifecycle manager stop them when the owner ends. |
| Observability/logs | Trace exporter, log sink, in-memory metric registry | Flush/close when needed; do not let shared state affect another test's assertions. |

Example with the Neo4j driver:

```java
try (Session session = driver.session()) {
    String userId = session.executeRead(tx ->
        tx.run("""
            MATCH (u:TestUser {id: $id, testRunId: $run})
            RETURN u.id AS id
            """, Map.of("id", userIdUnderTest, "run", testRunId))
          .single().get("id").asString()
    );

    assertEquals(userIdUnderTest, userId);
}

// Driver is closed at its ownership scope (class/suite).
```

`try-with-resources` closes the session even if the assertion throws an exception. For Cassandra and MongoDB connections/cursors, use the corresponding close API when returning lazy streams/results. Never close a singleton client that other tests are still using.

## 17. Structuring the Test Suite for Maintainability

A logical structure might look like this (illustrative, not prescribing a specific directory layout):

```text
test-support/
  ContainerEnvironment        # Starts and publishes test endpoints
  TestNamespace               # Generates isolated IDs/databases/keyspaces/prefixes
  MongoFixtures               # Seeds documents and test indexes
  RedisFixtures               # Seeds cache keys + tracks TTL/cleanup
  CassandraFixtures           # Keyspace/table and partition fixtures
  GraphFixtures               # Small node/relationship graphs
  FixtureScope                # Registers cleanup by ownership
tests/
  OrdersMongoIT               # Repository/query semantics
  OrdersCacheIT               # Redis cache behavior
  OrdersTimelineIT            # Cassandra partition/consistency
  RelationshipGraphIT         # Neo4j traversal/transaction
  OrderWorkflowIT             # Multi-store end-to-end flow
```

Separate **test infrastructure helpers** from **business fixtures**. Infrastructure helpers know how to start containers, create namespaces, and clean up; business fixtures know how to create a "pending order belonging to tenant A." Putting everything into one massive base test class causes tests to accidentally pull in all four databases, slowing down the suite and hiding dependencies.

Use annotations/tags to run resource-heavy test groups appropriately in CI, such as `integration`, `slow`, or `multi-store`. Align dependency versions with production drivers to avoid "tests running on a different driver."

## 18. Common Issues and Fixes

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Test passes alone but fails when running the full suite | Duplicate IDs, order-dependent fixtures, overly broad cleanup, cached context mixing data. | Separate namespaces, run in random order, check cleanup and context lifecycle. |
| First test passes, next test gets extra records | Old data not deleted, async task writing after teardown, Redis TTL not yet expired. | Clean the exact namespace; quiesce producers/jobs before cleanup; assert initial state. |
| Redis test fails only in parallel CI | `FLUSHDB` wipes another class's data or key prefixes collide. | Separate prefixes and track keys; dedicated Redis container for destructive tests. |
| Cassandra test times out after table creation | Schema not ready, cluster overloaded, or wrong session/consistency. | Wait for readiness/schema agreement with timeout; limit concurrent container startups. |
| Neo4j test loses another test's nodes | `DETACH DELETE` cleanup selects nodes outside the fixture. | Delete only the test subgraph; do not create edges to shared nodes. |
| Spring test gets connection refused in the second class | Cached context holds the URI of a stopped container. | Align container-context lifecycle; use `@DirtiesContext` when appropriate. |
| TTL test passes intermittently | Fixed sleep, timeout too close to TTL, server clock dependency. | Poll with timeout, adjust TTL, separate business time from real expiration. |
| Fixtures too large, tests very slow | Unnecessary random data seeding, starting a container per method. | Minimal fixtures; split unit/integration layers; reuse containers within safe boundaries. |
| Cleanup error hides assertion failure | Teardown throws a new exception, logs lack initial failure info. | Use scope/finally, aggregate suppressed failures, and preserve root cause. |
| Test accidentally deletes a database outside CI | Misconfigured URI, drop without ownership check. | Endpoints only from test containers, test prefix/credentials, fail-closed guards. |

## 19. Process for Verifying Test Suite Quality

Once fixtures and cleanup are in place, verify the **test infrastructure** itself:

1. Run each test individually against completely fresh data.
2. Run the entire class multiple times to uncover order dependencies.
3. Run classes in reverse order and test parallel execution at realistic CI concurrency.
4. Deliberately fail an assertion; verify `@AfterEach` still cleans up resources and the original error is displayed.
5. Deliberately inject a failure midway through setup; verify already-created resources are tracked and reclaimed.
6. Simulate a slow async write; verify the task is stopped/canceled before cleanup and does not recreate data.
7. Check that no namespaces, keys, documents, nodes, or keyspaces belonging to the run remain after the suite finishes successfully.
8. Compare startup time, CPU/RAM, and container count against CI budgets; if optimizing, preserve essential isolation levels.

**A passing test does not prove it is clean.** Measure leftover data and unclosed resources, and run a fresh suite against the just-used environment to detect side effects.

### 19.1. Test Review Checklist

| Review question | Expected condition |
| --- | --- |
| Is the test fixture sufficient and readable? | Only relevant records, created within the test itself or via clear factories. |
| Are IDs/time/randomness reproducible? | Clocks are controlled; random seeds/namespaces are managed. |
| Does the test depend on another test's outcome? | No; passes in any execution order. |
| Are all cleanup operations properly scoped? | No system-wide delete commands on shared resources. |
| Are any async operations still running at teardown? | No; quiesced/canceled per policy. |
| Are clients/sessions/containers properly closed? | Resources have clear owners/lifecycles. |
| If setup/cleanup fails, is it reported? | Diagnostic errors are raised rather than silently leaving dirty state. |
| Does the suite actually verify the needed drivers/DBs? | Integration tests use real databases; unit tests use fakes only where appropriate. |

## 20. Hands-on Exercise

**Context:** A Java system uses MongoDB to store orders, Redis to cache status, Cassandra to store events, and Neo4j to maintain team membership relationships. Several integration tests currently share the same database and call `deleteAll()` at the end of each method. When CI runs in parallel, tests occasionally cannot find orders they just created.

Redesign the test suite according to these requirements:

1. Choose the test level for `OrderRepository`, `OrderCache`, `EventTimelineRepository`, and `TeamMembershipGraph`. Explain which tests use real drivers and which can use fakes only.
2. Use Testcontainers to provision at least MongoDB and Redis; retrieve dynamic URIs/ports; do not configure production endpoints.
3. Write fixtures with `tenant-a`, `tenant-b`, and orders with different owners. Use separate namespaces/databases so parallel tests do not interfere with one another.
4. For Redis, create cache keys with a test prefix and TTL; test hit/miss and ensure only test-owned keys are deleted.
5. For Cassandra, design a separate keyspace or partition, verify queries by partition key, and clean up without impacting other tests. Explain tombstone/TTL impact.
6. For Neo4j, create a small user–project graph and test relationship queries; delete only the subgraph matching `testRunId` without removing external nodes.
7. Build a multi-store workflow scenario, add an intentional failing assertion and a slow async write; prove cleanup still reclaims data and no job writes back after teardown.
8. Run the test suite repeatedly, reverse order, and run in parallel; record execution time, leftover namespaces, and unclosed resources.

**Completion criteria:** Each test creates the data it needs, isolated from other tests and real environments; NoSQL data, schemas, sessions, and containers are managed with clear ownership lifecycles; cleanup runs safely even when tests fail; repeated, reordered, and parallel runs produce consistent results without manual cleanup between runs.
