# Integration Testing with Real Stores or Appropriate Testcontainers

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications access NoSQL stores across document (**MongoDB**), key-value (**Redis**), wide-column (**Cassandra**), and graph (**Neo4j**) models. Using Mockito to stub repositories helps unit tests, yet is **insufficient** to verify queries, BSON/CQL/Cypher types, consistency, timeouts, TTL, indexes, transactions, locks/constraints, driver error reporting, and behavior under concurrency. All of these depend on a real database server.

The theme of the **Testing** chapter is:

> **Integration testing with real stores or appropriate Testcontainers:** execute real Java access paths against a database version matching the operational environment, inspect write/read evidence, isolate data, inject faults, and distinguish what a single container *cannot* prove.

The goal is not running Docker for every test. The goal is picking the **smallest yet sufficiently trustworthy verification level** for the behavior under test. A test may pass on single-node MongoDB yet fail on a replica set due to transactions/sessions; pass on Redis without ACLs yet fail on deployment; or pass on constraint-free Neo4j yet produce duplicate relationships under concurrent workers.

**Learning outcomes**:

1. Choose the right test layer: unit, container integration, multi-node/topology, staging/contract, benchmark, and chaos.
2. Use JUnit 5/Testcontainers to run controlled versions of MongoDB, Redis, Cassandra, and Neo4j; configure Java drivers/Spring Data with dynamically mapped addresses.
3. Write tests verifying **real behavior**: mapping, CRUD, queries, indexes/constraints, TTL, LWT, transactions, graph traversals, error classification, and pagination.
4. Isolate namespaces/fixtures across tests, clean up by ownership, avoid execution-order dependencies, and prevent timing/load flakiness.
5. Verify races, retries, ambiguous commits, and eventual consistency with source evidence rather than assuming timeout equals rollback.
6. Operate smoothly in CI with Docker runtimes, resource budgets, image caching, security hygiene, failure diagnostics, and sensible test-suite ordering.

This lesson uses **Java 17+, JUnit Jupiter 5, Testcontainers 1.20.x, MongoDB Java Sync Driver, Lettuce, Cassandra Java Driver 4.x, and Neo4j Java Driver 5.x** for examples. APIs/packages may change across major library lines (especially Testcontainers 2.x); maintain a consistent BOM/lockfile and verify code against your project's actual versions. Pull images and dependencies from trusted registries, pinning verified patch tags or digests in CI. **Never run destructive tests against production.**

## 1. What Must an Integration Test Prove?

A good unit test answers: "When the repository returns `NotFound`, does the service handle it properly?" An integration test must answer different questions:

- Does the Java driver serialize `Instant`/`UUID`/`BigDecimal`/`Decimal128` accurately?
- Does the BSON/CQL/Cypher query actually locate the record using partition/business keys and tenant filters?
- Does the unique index or constraint block two writers from creating the same logical record?
- Do Redis `SET NX EX`/Lua/TTL behave with the exact semantics the application assumes?
- How does Cassandra `IF NOT EXISTS` return `[applied]`, and how do timeouts make outcomes ambiguous?
- Do Neo4j `MERGE`/transactions protect node identity and relationship cardinality properly?
- Are driver sessions, pools, cursors, prepared statements, and reactive Publishers managed with proper lifecycles?
- When a store is unavailable, does code surface an infrastructure error or silently turn it into `NotFound`?

### 1.1. Example Where Mocks Pass Yet Production Fails

~~~java
when(orderRepository.findById("O-101"))
    .thenReturn(Optional.of(order));

assertEquals("READY",
    service.findById("O-101").status());
~~~

That mock cannot catch a real repository forgetting `tenantId`, MongoDB mapping the wrong `_id` type, Cassandra querying without a partition key, or a Neo4j query multiplying rows when `MATCH`ing multiple edges. Keep unit tests for pure logic, and **add integration tests at every driver/database boundary**.

### 1.2. Risks Uncovered by Single-Node Integration Tests Alone

A single-node MongoDB replica-set container lets you test transactions, yet does not simulate multi-replica elections or replication lag. Single-node Redis cannot prove failover or replication; single-node Cassandra cannot verify quorum consistency when nodes lose connectivity; single-node Neo4j Community cannot verify Enterprise cluster routing or causal consistency. Always **document topology limits** for each suite.

## 2. Testing Matrix: From Fast to Production-Like

| Test type | Resources | Primary responsibility | Does not prove |
| --- | --- | --- | --- |
| Unit + mocks/fakes | In-JVM | Domain rules, pure mapping, validation, branching | Real CQL/Cypher/BSON/Redis, locks/TTL |
| Component integration | One DB container + Java adapter | Driver semantics, schemas, indexes, queries, per-store errors | Multi-node failover or multi-store workflows |
| Contract integration | App/module + one or more containers | Repository/service-to-DB contracts and cross-store composition | Production-like replication latency |
| Multi-node/topology test | Appropriate replica set / Redis Cluster / Cassandra cluster / Neo4j cluster | Failover, quorum, routing, lag, partition behavior | Full real load without benchmarking |
| Staging with managed services | Production-like environment, scoped accounts | IAM/TLS, quotas, managed features, version compatibility | Safe if using real production data |
| Load/performance test | Representative dataset and workload | Throughput, p95/p99, pool/CPU/IO, index costs | Correctness automatically without assertions |
| Fault/chaos test | Proxies, kill/restart, network impairment | Retries, timeouts, unknown commits, recovery | End-to-end exactly-once from a single test case |

**The unit of testing must match the question.** To verify `findById` maps a document accurately, a MongoDB container suffices. To verify a MongoDB transaction survives secondary step-down and commit ambiguity, you need a topology supporting those failure modes. To verify losing Redis cache data does not make business commands fail-open, test the application alongside its source of truth.

### 2.1. NoSQL Test Pyramid

~~~text
                   Few topology / chaos
                  /-------------------\
                 /  Staging & load     \
                /-----------------------\
               /  Real-store integration \
              /---------------------------\
             /       Unit/property tests  \
            /-------------------------------\
~~~

Maintain many fast unit tests alongside targeted integration tests; never make every getter/setter test spin up four databases. Conversely, never run mocks exclusively and trust that drivers "will just work."

### 2.2. Real Shared Store or Testcontainers?

- **Testcontainers:** ideal when you need real database images, ephemeral data, Docker-compatible CI runtimes, reproducibility, and automatic startup/cleanup.
- **Shared test stores:** suitable when needing topologies/capabilities exclusive to managed services; requires strict isolation, narrow permissions, TTL/cleanup, and blast-radius controls.
- **Local Docker Compose:** useful for developer workflows and manual exploration; automated harnesses still need readiness probes, lifecycle management, and zero hardcoded localhost assumptions in CI.
- **Embedded fakes / in-memory imitations:** never use as proof of storage semantics when implementations differ from real servers.

Every test suite should state **backend version, feature set, replication/cluster topology, authentication mode, and consistency/write concern**; saying "tested with Redis" without configuration details is insufficient.

## 3. Define Test Contracts Before Creating Containers

Suppose the authoritative Order store is MongoDB, Redis caches, Cassandra holds event history, and Neo4j holds graph relationships:

~~~text
                     Order API / Java service
                               |
                          MongoDB Order
                        (authoritative)
                               |
                        Durable outbox
                               |
          +--------------------+-------------------+
          |                    |                   |
       Redis cache       Cassandra history      Neo4j graph
       (projection)         (projection)        (projection)
~~~

Each path needs an observable contract:

| Store and feature | Input | Valuable assertions |
| --- | --- | --- |
| MongoDB lookup | `tenantId,orderId` | Returns one Order or NotFound; never leaks another tenant |
| MongoDB conditional update | Expected version and status | One writer wins; version increments exactly once |
| MongoDB transaction | Order change + outbox | Both commit or both roll back on pre-commit error |
| Redis cache | Scoped key, value, TTL | Accurate `GET`; nil differs from error; expired key vanishes over time |
| Redis idempotency | Operation ID + payload hash | Same ID/hash does not reapply effect |
| Cassandra event insert | Full partition key, event ID | Row matches primary key; conditional insert returns `[applied]` |
| Cassandra paging | N events > page size | All rows read accurately, no drops/duplicates from client logic |
| Neo4j node identity | Tenant + business ID | Unique constraint blocks duplicate nodes |
| Neo4j traversal | Order → Courier | Optional relationship differs from missing root; tenant scope holds |
| Cross-store projection | Source event and retry/redelivery | Source stays right despite projection failure; eventual convergence/idempotency |

### 3.1. Business Interfaces Must Not Equate Directly to Driver Results

For example:

~~~text
MongoDB: matchedCount=0
  Could be NotFound, version mismatch or status conflict.

Redis: GET returns nil
  Could be key missing/expired; not necessarily Order missing.

Cassandra: [applied]=false
  Could mean conditional row already exists, not infrastructure failure.

Neo4j: no relationship row
  Could mean optional Courier missing, not Order missing.
~~~

Integration tests must distinguish those possibilities by **reading source/receipts** and applying domain rules, rather than generically asserting "exception thrown."

### 3.2. Defining Test Fixtures

~~~json
{
  "tenantId": "tenant-test-A",
  "orderId": "O-101",
  "customerId": "C-17",
  "status": "NEW",
  "version": 0,
  "totalMinor": 1599000,
  "createdAt": "2026-11-01T10:00:00Z"
}
~~~

Also create Order `O-101` under Tenant B when business IDs are unique only per tenant, records with identical timestamps to verify sort tie-breaking, and a nonexistent Order to verify `NotFound`. Use **unique IDs per test** where possible, never depending on execution order. Fixtures must reflect invariants and expected read/write schemas—not merely "insert and read back with the same adapter," since both could share the same mapping bug.

## 4. Testcontainers: Lifecycle, Dependencies, and Common Setup

Testcontainers launches database images inside a container runtime from the test JVM; mapped ports **are not fixed**, so always retrieve host/port via container APIs. Never hardcode `localhost:27017`, `localhost:6379`, `localhost:9042`, or `localhost:7687` because CI ports can vary.

### 4.1. Illustrative Gradle Dependencies

~~~groovy
dependencies {
    testImplementation platform(
        "org.junit:junit-bom:5.11.4")
    testImplementation "org.junit.jupiter:junit-jupiter"

    // Versions pinned here illustrate Testcontainers 1.x;
    // real projects use one verified BOM / dependency lockfile.
    testImplementation platform(
        "org.testcontainers:testcontainers-bom:1.20.4")
    testImplementation "org.testcontainers:junit-jupiter"
    testImplementation "org.testcontainers:mongodb"
    testImplementation "org.testcontainers:cassandra"
    testImplementation "org.testcontainers:neo4j"

    testImplementation "org.awaitility:awaitility:4.2.2"
    // MongoDB Java Driver, Lettuce, Cassandra Java Driver,
    // Neo4j Java Driver declared per application stack.
}

test {
    useJUnitPlatform()
}
~~~

Examples use Testcontainers **1.20.x** so class/package names remain consistent throughout; Testcontainers **2.x changes module/package structures**, so if your project uses 2.x, check official docs and update all imports/dependencies consistently without mixing API lines. Never pick driver/server versions merely because a snippet compiles. Test code must align with the project and CI BOM.

### 4.2. JUnit Jupiter Integration

~~~java
import org.junit.jupiter.api.Test;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.utility.DockerImageName;
import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class RedisSmokeIT {

    @Container
    static final GenericContainer<?> REDIS =
        new GenericContainer<>(
            DockerImageName.parse("redis:7.4-alpine"))
            .withExposedPorts(6379);

    @Test
    void portIsDynamicallyMapped() {
        assertTrue(REDIS.isRunning());
        assertTrue(REDIS.getMappedPort(6379) > 0);
        assertNotNull(REDIS.getHost());
    }
}
~~~

`@Container static` shares one instance across the test class via the JUnit Testcontainers extension; the instance remains **ephemeral** and stops when the class finishes. If tests require total isolation, reset data between tests or use per-test instances at higher startup cost. Never pair a static shared DB with parallel test execution where tests run `FLUSHDB` or `DROP COLLECTION`.

### 4.3. Image Tags, Readiness, and Resources

Tags like `redis:7.4-alpine` illustrate a Redis release branch; **production-like CI should pin vetted patch tags or digests**, recording the image digest in test run artifacts. Configure appropriate readiness on Redis `GenericContainer` if images start slowly; MongoDB transactions need the replica set ready; Cassandra typically takes longer than Redis to bootstrap. Use **wait strategies / safe health probes** and per-service timeouts; avoid `Thread.sleep(20_000)` as "readiness."

### 4.4. Environment Prerequisites

- Docker Engine, compatible Podman, or a supported Testcontainers Cloud/runtime; never assume CI always grants privileged Docker.
- Sufficient CI runner RAM/disk/CPU, especially when starting Cassandra + Neo4j + MongoDB together.
- Controlled registry access and image provenance; caching cuts image pull times.
- Testcontainers needs permission to create/stop containers and run reaper cleanup; never disable default cleanup just to read logs.
- Never enable `withReuse(true)` on shared CI without clear isolation/lifecycle policies; reusable containers are a local dev convenience.

## 5. Pre-Flight Verification and Observability

Every integration suite needs three verification layers:

1. **Container/driver ready:** successfully connected to the right instance/version, not merely "TCP port open."
2. **Schema/fixture ready:** indexes, tables, keys, constraints, and seed data exist; no race where tests run before migrations.
3. **Behavior under test:** business outcome and/or DB state assertions with meaningful failure messages.

A test checking `assertTrue(container.isRunning())` is only an infrastructure smoke check—**it does not prove CRUD queries work**. Conversely, a test failing because the Docker daemon is down must not be counted as an application logic regression. Provide clear CI environment diagnostics.

### 5.1. Minimum Test Logs

~~~text
testClass=MongoOrderRepositoryIT
engine=mongodb
serverVersion=7.x
driverVersion=recorded-at-runtime
containerImageDigest=recorded-in-CI
testCase=duplicate-order-id-denied
elapsedMillis=...
result=PASS/FAIL
reasonClass=ASSERTION/DB_ERROR/ENVIRONMENT
~~~

Never log passwords, tokens, raw documents containing PII, full connection strings with credentials, or arbitrary query parameters. On failure, capture exception class/error code, redacted SQL/CQL/Cypher, container logs per policy, and timestamps for reproduction.

## 6. MongoDBContainer: Real Server and Replica Set for Transactions

The MongoDB Java Driver interacts with the server using BSON/documents, codecs, write concerns, and sessions. Basic CRUD can run on a single MongoDB container; **multi-document transactions** require a transaction-capable topology (typically a replica set or sharded cluster). In Testcontainers 1.x, `MongoDBContainer` sets up a replica set and exposes `getReplicaSetUrl()` for test connections.

### 6.1. JUnit 5 with MongoDB Java Sync Driver

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.AfterAll;
import org.testcontainers.containers.MongoDBContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;
import static org.junit.jupiter.api.Assertions.*;
import static com.mongodb.client.model.Filters.*;

@Testcontainers
class MongoOrderRepositoryIT {
    @Container
    static final MongoDBContainer MONGO =
        new MongoDBContainer(
            DockerImageName.parse("mongo:7.0"));

    @Test
    void persistsAndFindsOnlyWithinTenant() {
        try (MongoClient client =
                 MongoClients.create(MONGO.getReplicaSetUrl())) {
            MongoCollection<Document> orders =
                client.getDatabase("commerce_test")
                      .getCollection("orders_tenant_lookup");

            orders.insertOne(new Document("tenantId", "t-A")
                .append("orderId", "O-101")
                .append("status", "NEW")
                .append("version", 0L));

            Document found = orders.find(and(
                eq("tenantId", "t-A"),
                eq("orderId", "O-101")
            )).first();
            assertNotNull(found);
            assertEquals("NEW", found.getString("status"));

            assertNull(orders.find(and(
                eq("tenantId", "t-B"),
                eq("orderId", "O-101")
            )).first());
        }
    }
}
~~~

This test illustrates only **wiring and a scoped query**. In real suites, inject the application's actual adapter/`MongoClient` rather than rewriting query logic directly in the test; if the test writes a correct query while the production adapter runs a broken one, the test still passes. Fixtures need isolated cleanup/collections and should seed schemas/unique indexes matching real migrations.

### 6.2. Spring Boot `@DynamicPropertySource` for MongoDB

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.MongoDBContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
@Testcontainers
class MongoSpringRepositoryIT {
    @Container
    static final MongoDBContainer MONGO =
        new MongoDBContainer("mongo:7.0");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.data.mongodb.uri",
            MONGO::getReplicaSetUrl);
    }

    @Test
    void applicationContextBootsWithRealMongo() {
        assertTrue(MONGO.isRunning());
        // Inject real repository/service and assert business invariants.
    }
}
~~~

This uses compatible Spring Boot 3.x / Spring Data MongoDB properties; if the application defines custom URI keys, substitute the actual property key. The Spring context must receive **the exact replica set URL** before creating `MongoClient`. If the app also depends on Redis/Cassandra/Neo4j, split test slices or provide appropriate dependencies so a Mongo test does not unexpectedly boot all four stores.

### 6.3. Conditional Use of `@ServiceConnection`

Recent Spring Boot 3.x releases support Spring Boot Testcontainers `@ServiceConnection` to synthesize `ConnectionDetails` from containers (with `spring-boot-testcontainers`). It is a convenience reducing property boilerplate—it **does not replace** Testcontainers lifecycles, database schemas, authentication, or testing rigor. When multiple connections of the same type exist (read vs. write clients), verify how names/connection details bind rather than assuming auto-configuration knows which client is the reader.

## 7. MongoDB Integration Tests: Unique Indexes, Filters, and Optimistic Locking

### 7.1. Create Indexes Before Tests and Assert Uniqueness

~~~java
import com.mongodb.MongoWriteException;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.IndexOptions;
import org.bson.Document;
import static org.junit.jupiter.api.Assertions.*;
import static com.mongodb.client.model.Indexes.*;

MongoCollection<Document> orders =
    client.getDatabase("commerce_test")
          .getCollection("orders_unique_it");

orders.createIndex(
    ascending("tenantId", "orderId"),
    new IndexOptions().unique(true)
);

orders.insertOne(new Document("tenantId", "t-A")
    .append("orderId", "O-101"));

MongoWriteException error = assertThrows(
    MongoWriteException.class,
    () -> orders.insertOne(new Document("tenantId", "t-A")
        .append("orderId", "O-101"))
);
assertEquals(11000, error.getCode());
~~~

MongoDB duplicate key code `11000` is an expected storage error. Tests should also verify **same `orderId` under another tenant is allowed** for composite indexes, and test business conflict mapping: the app must never leak raw exception text or connection metadata over HTTP. Use dedicated collections; if unique index creation runs over pre-existing duplicates, fixture setup must fail loudly.

**Note:** a unique index is a data integrity constraint, not access control. Testing "t-B cannot read t-A's O-101" must verify **application tenant queries/authorization**, not just composite uniqueness.

### 7.2. Conditional Updates Must Not Overwrite Newer Versions

~~~java
import com.mongodb.client.result.UpdateResult;
import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Updates.*;

UpdateResult first = orders.updateOne(
    and(
        eq("tenantId", "t-A"),
        eq("orderId", "O-101"),
        eq("version", 0L),
        eq("status", "NEW")
    ),
    combine(set("status", "RESERVED"), inc("version", 1L))
);

UpdateResult stale = orders.updateOne(
    and(
        eq("tenantId", "t-A"),
        eq("orderId", "O-101"),
        eq("version", 0L),
        eq("status", "NEW")
    ),
    combine(set("status", "RESERVED"), inc("version", 1L))
);

assertEquals(1L, first.getMatchedCount());
assertEquals(0L, stale.getMatchedCount());
~~~

This snippet expects an Order fixture with `version=0L` and `status=NEW` in the same collection. The goal is verifying **the real query enforces compare-and-set conditions**, rather than mocking a method returning true/false. In the real service, `matchedCount=0` must distinguish `NotFound`, `VersionConflict`, and `InvalidTransition`; another test should verify domain outcome mapping.

### 7.3. What to Test with POJO/BSON Mapping

- Java `Instant`/`Date` reads back with right timezone/precision; never confuse BSON Date milliseconds with nanoseconds.
- `BigDecimal` is stored as `Decimal128` or the designed representation, never silently cast to `double` and losing monetary accuracy.
- `UUID` uses consistent configured representation/codecs across reads and writes; test legacy records if migrating.
- Nested arrays/documents, `null` vs. missing fields, old vs. new `schemaVersion`.
- Partial updates `$set("customer.name", ...)` vs. replacing all of `customer`.
- Query collations, partial/multikey indexes, and `explain` on sufficiently large fixtures when needed.

A `writeJavaPOJO → readSamePOJO` round-trip can hide symmetric bugs where both sides use the same broken codec. To boost confidence, inspect raw `Document`s or seed **literal expected BSON** independently of the mapper when checking format contracts.

## 8. MongoDB Transaction Tests: Order + Outbox in the Same Boundary

A critical use case: when an Order transitions state, write an event to the outbox within the **same MongoDB transaction** (where topology/driver/write concern support it). Tests must inject a failure **after the first step but before commit**, then verify neither record exists or changed.

### 8.1. Java Transaction Integration

~~~java
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import java.util.UUID;
import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Updates.*;

MongoCollection<Document> orders =
    client.getDatabase("commerce_test")
          .getCollection("tx_orders_it");
MongoCollection<Document> outbox =
    client.getDatabase("commerce_test")
          .getCollection("tx_outbox_it");

String orderId = "O-tx-" + UUID.randomUUID();
orders.insertOne(new Document("orderId", orderId)
    .append("tenantId", "t-A")
    .append("status", "NEW")
    .append("version", 0L));

try (ClientSession session = client.startSession()) {
    session.startTransaction();
    try {
        orders.updateOne(session,
            and(eq("tenantId", "t-A"), eq("orderId", orderId)),
            combine(set("status", "PAID"),
                    inc("version", 1L)));

        outbox.insertOne(session,
            new Document("operationId", "op-" + orderId)
                .append("tenantId", "t-A")
                .append("orderId", orderId));

        // Rollback test: simulate failure before commit.
        throw new IllegalStateException("INJECT_ROLLBACK");
    } catch (IllegalStateException expected) {
        session.abortTransaction();
    }
}

Document persisted = orders.find(eq("orderId", orderId)).first();
assertNotNull(persisted);
assertEquals("NEW", persisted.getString("status"));
assertEquals(0L, persisted.getLong("version"));
assertEquals(0L, outbox.countDocuments(
    eq("operationId", "op-" + orderId)));
~~~

This is a **rollback test skeleton** illustrating driver usage; production suites must also test **successful commits** through the application's actual transaction manager/session and assert `matchedCount==1` before inserting into outbox. Every operation shares the same `ClientSession`. If the application invokes a repository without passing the session or reactive transaction context, a hand-written driver test still passes while production code remains **unverified**.

### 8.2. Post-Commit Failures Are a Separate Case

~~~text
T1: client sends transaction commit
T2: server commits
T3: network drops before ACK
T4: client sees timeout / unknown commit outcome
~~~

The rollback integration test above **does not prove** handling of T2–T4. Unknown commits require stable `operationId`/decision records, exact source reconciliation, idempotent retries, and a topology capable of injecting faults at the right moment. Never treat an arbitrary `MongoSocketException` as proof the transaction aborted.

### 8.3. Transaction Tests Need Matching Deployment Topologies

A single-node replica set exercises APIs/sessions/rollbacks. Testing elections, replication lag, and majority write concern requires multiple replicas and fault injection targeting primary/secondary nodes. Document whether deployment is managed MongoDB, replica set vs. sharded, retryable writes, driver options, and transaction timeouts; never extrapolate every case from a single-node container.

## 9. Spring Data MongoDB Integration: Real Repositories and Mapping

When using Spring Data, integration tests should invoke **the real repository implementation**:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.repository.MongoRepository;
import java.util.Optional;

@Document("orders")
record OrderEntity(
    @Id String id,
    String tenantId,
    String orderId,
    String status,
    long version
) {}

interface OrderMongoRepository
    extends MongoRepository<OrderEntity, String> {
    Optional<OrderEntity> findByTenantIdAndOrderId(
        String tenantId, String orderId);
}
~~~

In a Spring Boot test:

~~~java
import org.springframework.beans.factory.annotation.Autowired;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

@Autowired
OrderMongoRepository repository;

@Test
void persistsThroughSpringDataMapping() {
    OrderEntity saved = repository.save(
        new OrderEntity(null, "t-A", "O-101", "NEW", 0L));

    OrderEntity found = repository
        .findByTenantIdAndOrderId("t-A", "O-101")
        .orElseThrow();
    assertEquals(saved.id(), found.id());
    assertEquals("NEW", found.status());

    assertTrue(repository
        .findByTenantIdAndOrderId("t-B", "O-101")
        .isEmpty());
}
~~~

Both snippets belong **inside appropriate test files/classes**; the second shows a field/method inside a test class annotated with `@SpringBootTest` and declaring the container. In real projects, `@DataMongoTest` suits repository slices, yet does not automatically bring in business services or security code; choose slice vs. full context per contract. Never allow Spring Data auto-index creation indiscriminately under production read/write principals: DDL belongs in dedicated migrations.

### 9.1. Reactive MongoDB Must Be Subscribed to Execute

~~~java
import reactor.test.StepVerifier;
import reactor.core.publisher.Mono;

Mono<OrderEntity> read =
    reactiveRepository.findByTenantIdAndOrderId("t-A", "O-101");

StepVerifier.create(read)
    .expectNextMatches(entity ->
        "O-101".equals(entity.orderId()))
    .verifyComplete();
~~~

Without an Order fixture, the test fails accurately for missing data. **Constructing a `Mono` does not execute a network request**, so assertions inspecting only the publisher object prove nothing about the database. For reactive transactions, use `ReactiveMongoTransactionManager`/`TransactionalOperator` in the right context; never call `.block()` on WebFlux event loops or call `.subscribe()` fire-and-forget inside services outside transaction boundaries.

## 10. Redis GenericContainer: `GET`/`SET`/`TTL` on a Real Server

Redis Testcontainers commonly use `GenericContainer` with a matching Redis image. Because Redis runs in standalone, Sentinel, or Cluster modes with varying ACLs and persistence, **a standalone container proves only standalone behavior**. Standalone usually suffices for `GET`, `SET NX`, `EXPIRE`, TTL, and simple Lua; failover and cluster slots need dedicated topologies.

### 10.1. Java Lettuce with Mapped Ports

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;
import static org.junit.jupiter.api.Assertions.*;
import java.util.UUID;

@Testcontainers
class RedisCacheIT {
    @Container
    static final GenericContainer<?> REDIS =
        new GenericContainer<>(
            DockerImageName.parse("redis:7.4-alpine"))
            .withExposedPorts(6379);

    @Test
    void keyIsReadableAndScopedToOneTenant() {
        RedisURI uri = RedisURI.Builder
            .redis(REDIS.getHost(), REDIS.getMappedPort(6379))
            .build();

        try (RedisClient client = RedisClient.create(uri);
             StatefulRedisConnection<String, String> conn =
                 client.connect()) {
            RedisCommands<String, String> redis = conn.sync();

            String suffix = UUID.randomUUID().toString();
            String keyA = "test:t-A:order:" + suffix;
            String keyB = "test:t-B:order:" + suffix;

            assertEquals("OK", redis.set(keyA, "READY"));
            assertEquals("READY", redis.get(keyA));
            assertNull(redis.get(keyB));
        }
    }
}
~~~

Here Lettuce `RedisClient` and connection close after the test; production typically keeps `RedisClient`/connections scoped to application lifecycle. Use unique keys per test to prevent overwriting other tests' data. `redis.get(keyB)==null` proves **key B is absent** in this Redis instance; it does not prove MongoDB lacks Order B, nor does it check whether the user principal is authorized for Tenant B.

### 10.2. Never Test Key Expiration with Fixed Sleeps

~~~java
import java.time.Duration;
import java.util.UUID;
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;

String key = "test:ttl:" + UUID.randomUUID();
assertEquals("OK", redis.setex(key, 2, "cached"));
assertEquals("cached", redis.get(key));
assertTrue(redis.ttl(key) >= 0);

await()
    .atMost(Duration.ofSeconds(6))
    .pollInterval(Duration.ofMillis(100))
    .until(() -> redis.get(key) == null);
~~~

This snippet lives inside a method with an open `redis` connection, illustrating TTL timing. `Awaitility` waits for the condition within a bound, avoiding `Thread.sleep(2500)` which is both slow and flaky. Redis TTL uses the server clock, and CI suffers scheduling/network jitter. Never assert a key disappears at the **exact** second on a laptop or CI; test the contract "after a sufficient bound, the key is gone."

### 10.3. `SET NX` and Retrying the Same Key

~~~java
import io.lettuce.core.SetArgs;
import static org.junit.jupiter.api.Assertions.*;

String key = "test:dedup:operation-123";
String first = redis.set(
    key, "sha256:AAA", SetArgs.Builder.nx().ex(60));
String second = redis.set(
    key, "sha256:AAA", SetArgs.Builder.nx().ex(60));

assertEquals("OK", first);
assertNull(second);  // NX does not overwrite an existing key.
assertEquals("sha256:AAA", redis.get(key));
~~~

**`SET NX` alone** does not guarantee the MongoDB Order source of truth committed: if the process crashes right after writing the Redis marker before MongoDB writes, retries think "already applied" even though source never updated. Proper **business idempotency** tests require markers/decision records and mutations inside an appropriate atomic boundary or recovery design, not Redis `SET NX` alone.

### 10.4. Redis Nil Differs from Errors

Separate tests for:

- `GET` missing key → returns null/nil per Lettuce API; may fall back to source per cache policy.
- `GET` when Redis is down / network timeout → driver exception or publisher error; **not a cache miss** unless policy specifies otherwise.
- `GET` without ACL permission → `NOPERM`; never automatically fall back to admin.
- `SET` with invalid data or type conflict → command error; never retry infinitely.

For pure caches, falling back to MongoDB on Redis timeout may make sense; yet when Redis stores critical authorization, rate limits, or quotas, build dedicated fail-open/fail-closed threat models and tests.

## 11. Redis Lua, Pipelines, Streams, and Concurrency Tests

### 11.1. Pipelines Do Not Guarantee All-or-Nothing

An integration test can send multiple commands through a Lettuce pipeline, collect each `RedisFuture`, and assert every reply. Yet if the connection drops after flushing, some commands may have executed on Redis even though futures never return. Never write:

~~~java
try {
    sendRedisPipeline(commands);
} catch (Exception timeout) {
    sendRedisPipeline(commands); // Unsafe for INCR.
}
~~~

If a pipeline runs only `SET` with deterministic keys/values, replay may preserve the final state; if it includes `INCR` or `XADD *`, replay duplicates side effects. Integration tests must verify **the exact count of counter increments or stream entries**, not merely completed futures.

### 11.2. Atomic Lua Deduplication + Effect in One Redis Instance

An illustrative script executing an atomic decision inside Redis:

~~~lua
-- KEYS[1]: marker hash, KEYS[2]: counter
-- ARGV[1]: operationId, ARGV[2]: payloadHash
-- ARGV[3]: integer delta within valid small range
local old = redis.call('HGET', KEYS[1], ARGV[1])
if old then
    if old == ARGV[2] then return 'ALREADY' end
    return 'CONFLICT'
end

local delta = tonumber(ARGV[3])
if not delta or delta ~= math.floor(delta) or
   delta < 1 or delta > 100 then
    return 'INVALID'
end

local current = tonumber(redis.call('GET', KEYS[2]) or '0')
if not current or current < 0 or current > 1000000000 then
    return 'INVALID_COUNTER'
end

redis.call('HSET', KEYS[1], ARGV[1], ARGV[2])
redis.call('INCRBY', KEYS[2], delta)
return 'APPLIED'
~~~

Tests should run the script twice with **the same operation ID/hash** asserting the counter increments once, and a third time with a different hash asserting `CONFLICT`. Run two Java workers concurrently with the same ID to verify atomicity under contention. This script enforces an invariant **within one Redis server/shard**, not an atomic commit with MongoDB. In Lua, errors after mutating **do not roll back** prior changes, so validate key types, delta bounds, and preconditions beforehand so subsequent mutations cannot fail. For example, verify the counter key is a string holding a valid integer (not a list), the marker key is a hash, plus overflow and durability/TTL/replication per design.

### 11.3. Reconciling State After Replay

~~~text
attempt #1: op-123, digest=AAA -> APPLIED, counter = 5
attempt #2: op-123, digest=AAA -> ALREADY, counter = 5
attempt #3: op-123, digest=BBB -> CONFLICT, counter = 5
~~~

These are **expected outcomes** when the counter starts at 0 and `delta=5`. Never treat `ALREADY` as success when `payloadHash` differs; same ID with new content is a conflict. Marker TTL must exceed the replay window, or the source must maintain another durable receipt.

### 11.4. Redis Streams: Redelivery Before ACK Arrives

In the test:

1. `XADD` an event carrying a stable `operationId`.
2. Worker reads from consumer group.
3. Worker writes MongoDB/order history keyed by `operationId`.
4. Test intentionally **withholds `XACK`** after the target write succeeds.
5. Another consumer claims/replays the pending entry via appropriate Streams mechanisms.
6. Assert the target has no second record or second business effect.
7. `XACK` only after confirmed evidence the target applied.

Avoid confusing **Redis stream entry ID** with **business operation ID**. Re-emitting `XADD *` generates a fresh stream entry ID; consumer idempotency needs a stable ID in the payload rather than relying solely on entry ID if producers re-publish logical events.

### 11.5. Redis Cluster and ACLs Cannot Be Assumed from Standalone

Add dedicated suites whenever production uses:

- Redis Cluster: multi-key Lua/transactions with hash slots, redirections, failover, hot keys.
- Redis Sentinel/replication: reconnects/replica lag, lost ACK/durability behavior.
- ACLs: reader `GET` permitted; `SET`/`FLUSHALL` and other namespaces return `NOPERM`.
- TLS/auth: client authenticates server, credential rotation does not fall back to default admin.

A generic `RedisContainer` does not enable these policies automatically. A test passing under a passwordless default user **proves nothing** about production read-only roles or TLS.

## 12. Spring Data Redis Integration: Codecs, TTL, and Key Namespaces

When using `RedisTemplate`/`ReactiveRedisTemplate`, integration tests should **invoke the real bean/configuration** (serializers for String/JSON/bytes, TTL, prefixes) rather than opening a separate Lettuce connection just to test one `GET`.

~~~java
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.redis.core.StringRedisTemplate;
import java.time.Duration;
import java.util.UUID;
import static org.junit.jupiter.api.Assertions.*;

@Autowired
StringRedisTemplate template;

@Test
void serializesOrderCacheKeyConsistently() {
    String key = "it:t-A:orders:" + UUID.randomUUID();
    template.opsForValue().set(
        key, "READY", Duration.ofMinutes(5));

    assertEquals("READY",
        template.opsForValue().get(key));
    assertTrue(Boolean.TRUE.equals(template.hasKey(key)));

    template.delete(key); // Clean up only this test's key.
}
~~~

In Spring Boot 3.x, Redis properties are typically `spring.data.redis.host` and `spring.data.redis.port`. With a static `GenericContainer`:

~~~java
@DynamicPropertySource
static void redisProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.data.redis.host", REDIS::getHost);
    registry.add("spring.data.redis.port",
        () -> REDIS.getMappedPort(6379));
}
~~~

Place these inside a test class with matching annotations/imports. If Redis uses ACLs/passwords, TLS, or Redis Cluster, configure matching properties so Testcontainers mirrors real settings rather than updating only host/port and claiming production config was tested.

### 12.1. Serializer Mismatches Often Surface Only in Integration

A `RedisTemplate<String, Object>` using JDK serialization generates different bytes/keys than a service using JSON/String serializers. Two services may reference `orders:t-A:O-101` yet fail to read each other's values. Run cross-adapter tests: writer uses production serializer, reader uses production adapter; inspect key types and payload `schemaVersion` when needed instead of round-tripping through a single template.

### 12.2. Cache Misses Must Not Bypass Authorization

If Redis caches `OrderSummary` for `tenantId` t-A yet the HTTP actor belongs to t-B, cache hits must never bypass authorization. Integration tests should include **same `orderId`, different tenant keys**, stale Redis hits after ACL changes, and failing MongoDB fallback; policies must fail closed without a trustworthy authorization source.

## 13. CassandraContainer: Real Keyspaces, Tables, and `CqlSession`

Apache Cassandra has relatively heavy startup and cluster initialization. For testing driver mappings and CQL in a single-node datacenter, `CassandraContainer` is practical; for testing quorum, node loss, multi-DC consistency, repair, or network partitions, **one container is insufficient**. Choose topologies matching exact requirements.

### 13.1. `CqlSession` Connecting Through Mapped Contact Points

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.CassandraContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;
import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class CassandraHistoryIT {
    @Container
    static final CassandraContainer<?> CASSANDRA =
        new CassandraContainer<>(
            DockerImageName.parse("cassandra:4.1"));

    @Test
    void createsSchemaAndExecutesCql() {
        try (CqlSession session = CqlSession.builder()
            .addContactPoint(CASSANDRA.getContactPoint())
            .withLocalDatacenter(
                CASSANDRA.getLocalDatacenter())
            .build()) {

            session.execute("""
                CREATE KEYSPACE IF NOT EXISTS commerce_it
                WITH replication = {
                  'class': 'SimpleStrategy',
                  'replication_factor': 1
                }
                """);

            session.execute("""
                CREATE TABLE IF NOT EXISTS
                    commerce_it.order_events (
                  tenant_id text,
                  order_id text,
                  event_id text,
                  payload_hash text,
                  created_at timestamp,
                  PRIMARY KEY (
                    (tenant_id, order_id),
                    event_id
                  )
                )
                """);

            // Metadata may refresh asynchronously
            // after CQL DDL; explicitly wait for keyspace presence.
            org.awaitility.Awaitility.await()
                .atMost(java.time.Duration.ofSeconds(10))
                .until(() -> session.getMetadata()
                    .getKeyspace("commerce_it")
                    .isPresent());
        }
    }
}
~~~

`SimpleStrategy/replication_factor=1` is strictly for **single-node tests**, never a multi-DC production recommendation. After CQL DDL setup, **metadata may not update instantaneously** across every node/driver cache; robust tests `await` metadata or execute a confirming probe after schema agreement. Never treat a default image's disabled auth/authorization as proof that production Cassandra RBAC works.

### 13.2. Schemas Designed for the Exact Queries

Fixture:

~~~sql
CREATE TABLE IF NOT EXISTS commerce_it.order_events (
    tenant_id text,
    order_id text,
    event_id text,
    payload_hash text,
    created_at timestamp,
    PRIMARY KEY ((tenant_id, order_id), event_id)
);
~~~

Example query using full partition key:

~~~sql
SELECT event_id, payload_hash, created_at
FROM commerce_it.order_events
WHERE tenant_id = ?
  AND order_id = ?;
~~~

CQL `WHERE event_id=?` without `tenant_id/order_id` is not served by this table by default; adding `ALLOW FILTERING` just to make tests "pass" masks a broken data model. Add a **negative test** for unsupported queries alongside positive tests with full partition keys. Querying with Tenant B must never return Tenant A's data even with the same `orderId`.

### 13.3. Prepared Statements and Real Binding

~~~java
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.time.Instant;

PreparedStatement insert = session.prepare("""
    INSERT INTO commerce_it.order_events (
      tenant_id, order_id, event_id, payload_hash,
      created_at
    ) VALUES (?, ?, ?, ?, ?)
    """);

BoundStatement write = insert.bind(
    "t-A", "O-101", "event-001", "sha256:AAA",
    Instant.parse("2026-11-01T10:00:00Z"));
session.execute(write);

PreparedStatement select = session.prepare("""
    SELECT event_id, payload_hash
    FROM commerce_it.order_events
    WHERE tenant_id=? AND order_id=?
    """);

Row row = session.execute(
    select.bind("t-A", "O-101")).one();
assertNotNull(row);
assertEquals("event-001", row.getString("event_id"));
assertEquals("sha256:AAA", row.getString("payload_hash"));
~~~

This snippet lives inside a test method with an active `session` and prepared schema. Also test `null`/missing fields, codec compatibility, Java `Instant` precision, and collection/map/UDT serialization if used. In Cassandra, upserting the same primary key overwrites column values—it is **not automatically a unique insert-if-absent**, so use LWT whenever overwrites must be blocked.

## 14. Cassandra LWT: Testing `IF NOT EXISTS` and Failure Cases

With conditional inserts, CQL returns a row containing `[applied]`. Test two attempts on the same full key:

~~~java
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import static org.junit.jupiter.api.Assertions.*;

PreparedStatement conditional = session.prepare("""
    INSERT INTO commerce_it.order_events (
      tenant_id, order_id, event_id,
      payload_hash, created_at
    ) VALUES (?, ?, ?, ?, ?)
    IF NOT EXISTS
    """);

var stableTime =
    Instant.parse("2026-11-01T10:00:00Z");

Row first = session.execute(conditional.bind(
    "t-A", "O-101", "event-lwt-001",
    "sha256:AAA", stableTime)).one();
assertNotNull(first);
assertTrue(first.getBoolean("[applied]"));

Row second = session.execute(conditional.bind(
    "t-A", "O-101", "event-lwt-001",
    "sha256:AAA", stableTime)).one();
assertNotNull(second);
assertFalse(second.getBoolean("[applied]"));
~~~

On the second attempt, `[applied]=false` may represent an **idempotent replay** if the existing row carries the matching payload hash. Read back by full primary key (at protocol-appropriate consistency) and compare hashes. If the same `eventId` arrives with a differing payload hash, return `ID_REUSE_CONFLICT` rather than success. Never test only "second returns false" while ignoring payload mismatches.

### 14.1. LWT and Concurrency

~~~text
Worker A                 Worker B
  INSERT IF NOT EXISTS     INSERT IF NOT EXISTS
           \              /
             same full PK
                  |
       one applies, other sees existing
~~~

In a stable cluster, two contending LWT operations on the same primary key coordinate under conditional write semantics. Tests should use barriers/latches across two workers and assert a single current value with reconcilable outcomes. An attempt may time out or throw a transient error under contention; **never assume that means rollback**—read the source at suitable consistency.

### 14.2. Multi-Node Consistency Cannot Be Inferred from One Node

With one node and `replication_factor=1`, `ONE`, `QUORUM`, and `LOCAL_QUORUM` reveal no meaningful difference under replica failures. Testing quorum semantics requires a multi-node/multi-replica cluster with injected faults. Understand both LWT `serial consistency` and regular read consistency; `QUORUM` is not a security feature.

### 14.3. Cassandra Counters Must Not Be Retried Blindly

~~~sql
UPDATE commerce.order_counters
SET event_count = event_count + 1
WHERE tenant_id='t-A' AND order_id='O-101';
~~~

Counter mutations are not idempotent by default. A post-commit timeout can double-increment upon retry. Integration tests should intentionally replay and expose the risk; if exact event counts are required, store immutable rows keyed by event ID with aggregation or an explicit decision protocol rather than enabling driver retries on counters.

### 14.4. Cassandra Timestamps, TTL, and Tombstones

Test:

- CQL `USING TTL` and post-expiry reads with bounded waits.
- Updates on the same PK with different timestamps: Cassandra's field overwrite semantics differ from MongoDB `$setOnInsert`.
- Deletes generating tombstones; queries can slow down despite returning few rows.
- Mixed schema versions with new optional fields reading cleanly.
- Exact row partition keys when millions of events hit one tenant or hot order.

A single "INSERT then SELECT works" test never proves a Cassandra data model holds up under TTL, tombstones, and write skew.

## 15. Cassandra Paging and Asynchronous Execution

The Cassandra driver fetches results in pages; applications must never assume a single query returns all rows in the first page. Tests must insert more rows than the page size and verify **complete, duplicate-free, bounded traversal**.

### 15.1. Synchronous Multi-Page Reads

~~~java
import java.util.HashSet;
import java.util.Set;
import com.datastax.oss.driver.api.core.cql.Row;

var statement = select.bind("t-A", "O-many-events")
    .setPageSize(2);

Set<String> eventIds = new HashSet<>();
for (Row row : session.execute(statement)) {
    assertTrue(eventIds.add(row.getString("event_id")),
        "Duplicate event in iterator");
}
assertEquals(8, eventIds.size()); // fixture seeded 8 events.
~~~

The sync `ResultSet` iterator fetches subsequent pages as needed; tests calling only `result.currentPage()` on async results or `one()` on multi-row queries never prove pagination works. Seed exact test data (8 unique events) **before** asserting, without concurrent mutations across pages.

### 15.2. `AsyncResultSet`: The First Page Is Not the Entire Result

~~~java
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletionStage;

CompletionStage<AsyncResultSet> stage =
    session.executeAsync(statement);

// Example inside a test method declaring "throws Exception":
List<String> received = stage
    .thenCompose(firstPage ->
        collectPages(firstPage, new ArrayList<>()))
    .toCompletableFuture()
    .get(10, java.util.concurrent.TimeUnit.SECONDS);

assertEquals(8, received.size());
assertEquals(8, new java.util.HashSet<>(received).size());

static CompletionStage<List<String>> collectPages(
        AsyncResultSet page, List<String> acc) {

    for (Row row : page.currentPage()) {
        acc.add(row.getString("event_id"));
    }
    if (!page.hasMorePages()) {
        return java.util.concurrent.CompletableFuture
            .completedFuture(acc);
    }
    return page.fetchNextPage()
        .thenCompose(next -> collectPages(next, acc));
}
~~~

This illustrates **Cassandra Java Driver 4.x async API usage**; real tests await `CompletionStage` with an **explicit deadline** before asserting sizes/uniqueness rather than discarding the stage. For millions of rows, never accumulate into an unbounded `ArrayList`: stream/sink each page boundedly. Never invoke blocking `get()`/`join()` on WebFlux event loops.

### 15.3. Paging Order and Mutating Data

When data mutates across pages, results vary with consistency, query shape, and paging state. Contract tests should seed stable data or design snapshots/event versions. Never reuse Cassandra paging state across different query parameters; paging state can carry metadata needing protection and has driver/version constraints.

### 15.4. Scale and Tracing Tests

A single-node Cassandra container exposes basic query correctness and paging, yet hides network fan-out, repair, compaction, disk saturation, and multi-DC tombstones at production scale. Use load/staging topologies to prove partition width/index/selectivity and document single-node limits.

## 16. Neo4jContainer: Real Driver, Cypher, and Constraints on a Real Graph

Neo4j graph tests must verify traversals, cardinality, uniqueness, transaction rollbacks, and object/relationship mapping. An in-memory graph fake poorly models the Cypher planner, node uniqueness, relationship behavior, and transaction retries. Testcontainers provides `Neo4jContainer` for real-server testing.

### 16.1. Connecting the Neo4j Java Driver

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.BeforeEach;
import org.testcontainers.containers.Neo4jContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import java.util.Map;
import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class Neo4jGraphIT {
    @Container
    static final Neo4jContainer<?> NEO4J =
        new Neo4jContainer<>(
            DockerImageName.parse("neo4j:5.26"))
            .withAdminPassword("test-only-strong-password");

    @Test
    void matchesAnOrderByTenantAndId() {
        try (Driver driver = GraphDatabase.driver(
                 NEO4J.getBoltUrl(),
                 AuthTokens.basic(
                     "neo4j", NEO4J.getAdminPassword()));
             Session session = driver.session(
                 SessionConfig.forDatabase("neo4j"))) {

            session.executeWrite(tx -> {
                tx.run("""
                    MERGE (o:Order {
                      tenantId: $tenantId, orderId: $orderId
                    })
                    ON CREATE SET o.status = 'NEW'
                    """,
                    Map.of("tenantId", "t-A",
                           "orderId", "O-101")).consume();
                return null;
            });

            String status = session.executeRead(tx ->
                tx.run("""
                    MATCH (o:Order {
                      tenantId: $tenantId, orderId: $orderId
                    })
                    RETURN o.status AS status
                    """,
                    Map.of("tenantId", "t-A",
                           "orderId", "O-101"))
                .single().get("status").asString());

            assertEquals("NEW", status);
        }
    }
}
~~~

The password here is an **ephemeral lab credential**, never for production code or shared clusters. Match Neo4j image and driver versions; Neo4j 5.x syntax/editions differ from 4.x/6.x. If reusable containers carry stale data, `MERGE` can mask setup bugs; use ephemeral instances or unique fixture IDs.

### 16.2. Configuring Spring Boot Neo4j

~~~java
@DynamicPropertySource
static void neo4jProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.neo4j.uri", NEO4J::getBoltUrl);
    registry.add("spring.neo4j.authentication.username",
        () -> "neo4j");
    registry.add("spring.neo4j.authentication.password",
        NEO4J::getAdminPassword);
}
~~~

Place this method inside a Spring Boot `@SpringBootTest` class using `Neo4jContainer`, with matching Spring `DynamicPropertyRegistry`/`DynamicPropertySource` imports. Never print test DB passwords into build output/traces; an ephemeral admin principal suits **schema bootstrap**, yet add a suite running under **restricted reader/writer roles** if production relies on RBAC.

## 17. Neo4j: Unique Node Identity, `MERGE`, and Concurrency

### 17.1. Constraints Must Exist Before Testing Uniqueness

~~~cypher
CREATE CONSTRAINT order_unique IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.orderId) IS UNIQUE;
~~~

Required assertions:

1. Schema migration creates the constraint cleanly on an empty test graph.
2. `MERGE` on the same tuple twice does not create a second node.
3. `CREATE` on a second node with the same tuple raises a uniqueness error.
4. Same `orderId` under another tenant remains allowed if composite uniqueness is the business invariant.
5. Two concurrent writers never create two nodes for the same identity.

### 17.2. Verifying Outcomes via the Java Driver

~~~java
import org.neo4j.driver.exceptions.ClientException;
import static org.junit.jupiter.api.Assertions.*;

session.executeWrite(tx -> {
    tx.run("""
        CREATE CONSTRAINT order_unique IF NOT EXISTS
        FOR (o:Order)
        REQUIRE (o.tenantId, o.orderId) IS UNIQUE
        """).consume();
    return null;
});

session.executeWrite(tx -> {
    tx.run("""
        CREATE (:Order {
          tenantId: 't-A', orderId: 'O-unique'
        })
        """).consume();
    return null;
});

assertThrows(ClientException.class, () ->
    session.executeWrite(tx -> {
        tx.run("""
            CREATE (:Order {
              tenantId: 't-A', orderId: 'O-unique'
            })
            """).consume();
        return null;
    })
);
~~~

Place this snippet **inside an integration method with an initialized `session`** and isolated fixture IDs. `ClientException` covers many error kinds; robust tests verify the specific **Neo4j constraint-violation code/category** for your driver/server rather than asserting any `ClientException` passes. Transaction callbacks must avoid external side effects because `executeWrite` can retry callbacks on transient errors.

### 17.3. Unique Nodes Do Not Automatically Prevent Duplicate Relationships

~~~cypher
MATCH (o:Order {tenantId: 't-A', orderId: 'O-101'})
MATCH (c:Courier {tenantId: 't-A', courierId: 'C-3'})
CREATE (o)-[:ASSIGNED_TO]->(c);
~~~

Running `CREATE` twice creates two relationships with identical types/endpoints unless guarded. Verify graph counts, constraints/domain rules, and use `MERGE` with proper patterns when reuse is intended; for invariants like "each Order has only one current Courier," also test **switching Couriers and concurrent assignments**, not just `MERGE`ing one pair of nodes.

### 17.4. `MERGE` Does Not Fix Cross-Tenant Data Bugs

Seed a Tenant B Courier and a Tenant A Order, then call the Tenant A assignment service. The service must reject cross-tenant links. A query filtering tenant only on `Order` and matching `Courier` by ID alone can leak or link across tenants. Neo4j read/write roles govern labels/graphs, yet **do not understand business tenants** inside a shared graph.

## 18. Neo4j: Optional Relationships Differ from Missing Roots

A real bug: using `MATCH (Order)-[:ASSIGNED_TO]->(Courier)` drops Orders that have no Courier yet.

Proper query when Courier is optional:

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
OPTIONAL MATCH (o)-[:ASSIGNED_TO]->(c:Courier {
  tenantId: $tenantId
})
RETURN o.orderId AS orderId,
       o.status AS status,
       c.courierId AS courierId;
~~~

### 18.1. Three Cases to Distinguish

| Fixture | Expected result |
| --- | --- |
| Order absent | Zero rows / domain `NotFound` |
| Order present, no Courier yet | Order present with nullable Courier |
| Order present, one valid Courier | Order and Courier ID |
| Order present, two invalid Courier edges | Test catches cardinality/invariant violation |
| Order t-A linked to Courier t-B | Never return Courier t-B; log integrity error |

### 18.2. Do Not Use `list().get(0)` to Mask Duplicate Paths

If an Order has two `ASSIGNED_TO` relationships, Cypher returns **two rows**. The driver's `Result.single()` raises an error when more than one row exists, surfacing the invariant violation. Never replace `single()` with `list().get(0)` in production to hide cardinality bugs; fix graph state, constraints, or queries. Where an optional list of Couriers is domain-valid, map to a collection and test distinct/order semantics explicitly.

### 18.3. Graph Traversals Must Run Against Real Graphs

Example:

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})-[:HAS_ITEM]->(i:Item)
RETURN i.sku
ORDER BY i.sku
LIMIT 20;
~~~

Integration tests should seed 0, 1, N edges, duplicate edges, missing nodes, and tenant mismatches, then assert row counts, ordering, and mapping. For deep traversals or supernodes, add a performance suite checking `EXPLAIN`/`PROFILE`/DB Hits; a tiny few-node graph test never proves traversal scaling.

## 19. Neo4j Transactions, Retried Callbacks, and Error Classification

### 19.1. Transaction Commit/Rollback

~~~java
import static org.junit.jupiter.api.Assertions.*;

assertThrows(IllegalStateException.class, () ->
    session.executeWrite(tx -> {
        tx.run("""
            CREATE (:ImportedEvent {
              tenantId: 't-A', eventId: 'evt-rollback'
            })
            """).consume();
        throw new IllegalStateException("INJECT_ROLLBACK");
    })
);

long count = session.executeRead(tx ->
    tx.run("""
        MATCH (e:ImportedEvent {
          tenantId: 't-A', eventId: 'evt-rollback'
        })
        RETURN count(e) AS n
        """).single().get("n").asLong());
assertEquals(0L, count);
~~~

Use a **fixture ID absent before the test**, then invoke the application's actual repository/service transaction manager to avoid "testing a raw driver call that differs from production code." Managed Neo4j transactions whose callback throws before commit must roll back their changes; if an error hits **after commit yet before ACK**, outcome can be unknown and needs reconciliation.

### 19.2. `executeWrite` Callbacks Can Be Retried

Because the driver may retry callbacks on transient errors, callbacks must never send emails, call payment APIs, increment Redis counters, or create external records with fresh IDs lacking idempotency. Place side effects in outbox/transaction protocols or idempotent sinks with ledgers. Integration tests can inject transient network/proxy faults; never assume the driver retries every error.

### 19.3. Production Cluster Requirements

A single Neo4j Community container suffices for basic CRUD, Cypher, constraints, and transactions. It **does not prove** cluster routing, causal chaining/bookmarks, read replica lag, Enterprise fine-grained RBAC, or multi-database behavior where edition/image lacks support. Use matching topology tests or restricted managed staging for those requirements, verifying exact version/edition.

### 19.4. `PROFILE` Does Not Belong in Every Integration Test

`PROFILE` executes the query; on mutations it modifies data. Use `EXPLAIN` for non-executing plans, and `PROFILE` selectively for read-only queries on controlled fixtures. Never extrapolate 3-node test results to a 30-million-relationship graph; test scale in a dedicated performance/load suite.

## 20. Cross-Store Integration Tests: Authority, Outbox, and Projections

When a business operation spans multiple stores, integration tests must separate **single-store local transactions** from **distributed workflows lacking a shared transaction**.

~~~text
POST /orders/O-101/confirm
     |
     v
 MongoDB authoritative Order + outbox commit
     |
     +-- Redis OrderSummary cache
     +-- Cassandra OrderEvents history
     +-- Neo4j Order graph projection
     |
     v
 per-target durable receipts / checkpoints
~~~

Success in MongoDB does not mean all three projections have finished. Tests need explicit intermediate states such as `DECISION_APPLIED` and `PROJECTIONS_PENDING`, then assert eventual convergence where contracted.

### 20.1. Two-Phase Test Structure

**Phase 1 — decision:**

1. Send Order command with fixed `tenantId,orderId,operationId`.
2. Assert source Order transitioned state at exact version.
3. Assert outbox event with matching `operationId` was written in the transaction.
4. Do not require Redis/Cassandra/Neo4j to reflect new data before consumers run.

**Phase 2 — projection:**

1. Run consumers via real outbox/event streams or a test-driven dispatcher calling the real adapters.
2. Assert Redis cache matches source version.
3. Assert Cassandra event history has exactly one row per primary key.
4. Assert Neo4j event/Order graph has no duplicate nodes or relationships.
5. Redeliver the exact same event and assert **business effects do not execute a second time**.

### 20.2. Using Awaitility for Bounded Eventual Consistency

~~~java
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.util.UUID;

String operationId = "it-" + UUID.randomUUID();

// commandService / projections / dispatcher are injected
// from the application and use real-store clients.
commandService.confirm(
    "t-A", "O-101", operationId, 0L);

assertEquals("CONFIRMED",
    mongoAuthority.getStatus("t-A", "O-101"));
assertTrue(mongoOutbox.exists(operationId));

dispatcher.startOrTriggerPendingEvents();

await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        assertEquals("CONFIRMED",
            redisProjection.getStatus("t-A", "O-101"));
        assertEquals(1L,
            cassandraHistory.countEvent(operationId));
        assertEquals(1L,
            neo4jGraph.countImportedEvent(operationId));
    });
~~~

This is an **application test harness skeleton**: `commandService`, `mongoAuthority`, `dispatcher`, `redisProjection`, `cassandraHistory`, and `neo4jGraph` are real adapters wired by the harness, not Testcontainers APIs. `countEvent` on Cassandra should query by exact partition key and event ID, **not scan the whole cluster**. `dispatcher` must expose lifecycle stop/thread cleanup so tests never leak background workers into subsequent tests.

If the test times out at 20 seconds, Awaitility fails; never conclude "source write rolled back." Inspect logs/receipts, source version, and target errors to distinguish pending lag, dead letters, or mismatched projections.

### 20.3. You Must Test When One Target Fails

Stop the Redis test instance alone or inject a Redis adapter fault while keeping MongoDB healthy:

~~~text
MongoDB decision/outbox: APPLIED
Redis projection:          RETRYABLE_FAILED
Cassandra history:         APPLIED
Neo4j graph:               APPLIED
~~~

Once Redis recovers, the projector must reprocess the same `operationId`/source version without creating a new Order or duplicating Cassandra/Neo4j entries. **Never hardcode "rerun the command API" to heal a cache miss.**

### 20.4. At-Least-Once Does Not Mean Duplicated Business Effects

Right after the target write succeeds, simulate a worker crash **before ACK/checkpoint**. When the event replays:

- MongoDB `operation_receipts` recognizes the same operation ID.
- Redis updates idempotently by key/version or atomic deduplication.
- Cassandra history writes by stable event key and reconciles when LWT `[applied]=false`.
- Neo4j `MERGE` + constraints reuse the node; relationship invariants are still checked.

Measure **requests sent** separately from **business effects applied**. A test recording 3 attempts and 1 effect is healthy when policy permits at-least-once delivery with working idempotency.

## 21. Concurrency Integration: More Than Mocking Two Threads

Race conditions rarely show up in single-request tests. Tests must drive concurrent execution **against real databases** with key/version contention and assert postconditions after all futures finish.

### 21.1. Two Writers on the Same Order Version

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

CountDownLatch start = new CountDownLatch(1);
ExecutorService pool = Executors.newFixedThreadPool(2);

try {
    Future<Boolean> a = pool.submit(() -> {
        start.await();
        return orderWriter.transition(
            "t-A", "O-101", 0L, "RESERVED");
    });
    Future<Boolean> b = pool.submit(() -> {
        start.await();
        return orderWriter.transition(
            "t-A", "O-101", 0L, "RESERVED");
    });

    start.countDown();
    boolean firstWon = a.get(15, TimeUnit.SECONDS);
    boolean secondWon = b.get(15, TimeUnit.SECONDS);

    assertEquals(1,
        (firstWon ? 1 : 0) + (secondWon ? 1 : 0));
    assertEquals(1L,
        mongoAuthority.getVersion("t-A", "O-101"));
} finally {
    pool.shutdownNow();
}
~~~

**Preconditions:** the initial Order fixture has `version=0` and `status=NEW`; `orderWriter.transition` is the real adapter using an atomic filter `tenantId + orderId + expectedVersion + expectedStatus`, incrementing version only when matched. `CountDownLatch` starts threads close together without **guaranteeing simultaneous server commits**; run multiple iterations with distinct fixture IDs and fault hooks to expose races.

If one future throws a connection/timeout exception, never blindly assert `winners == 0` and claim CAS failed cleanly. Classify transient failures, inspect the source, and investigate. Never turn infrastructure errors into `false`/`NotFound` to hide races.

### 21.2. Other Races Worth Testing

| Race | Expected invariant |
| --- | --- |
| Two Mongo upserts with same `(tenantId,eventId)` | One immutable event; duplicate-key race reconciled |
| Two Redis Lua scripts with same op ID | Counter increments once; marker/hash consistent |
| Two Cassandra LWT `IF NOT EXISTS` with same key | One logical row; `payloadHash` never overwritten |
| Two Neo4j `MERGE`s on same node identity | One node under unique constraint |
| Two workers claiming same outbox item | Lease/fencing + target idempotency stop double effects |
| Two writers assigning different Couriers | Domain cardinality/version conflict blocks two current assignments |
| Stale event retried after newer event | Source/projection version never regresses |
| Reading Tenant A concurrently with Tenant B | No shared mutable tenant state causes cross-tenant leakage |

### 21.3. Idempotency Tests Must Cover Payload Mismatch

~~~text
Attempt 1: operationId=op-123, payloadHash=AAA -> APPLIED
Attempt 2: operationId=op-123, payloadHash=AAA -> ALREADY_APPLIED
Attempt 3: operationId=op-123, payloadHash=BBB -> CONFLICT
~~~

If code checks only whether `operationId` exists and treats the new payload as success, the test must fail. This is **semantic idempotency**, which cannot be proved with a mocked `repository.exists=true` without verifying hashes/decision records at the source.

## 22. Fault Injection: Breaking at the Exact Moment

"Stop the database and expect an exception" tests only **a database that never received the write**. Harder cases arise when the write **committed** yet the client **lost the ACK**. Integration test designs should map the timeline:

~~~text
T0 build request and operationId
T1 send request
T2 server receives request
T3 source applies/commits change
T4 server sends response
T5 client receives ACK
T6 app persists progress receipt/checkpoint
T7 broker ACK
~~~

### 22.1. Verification Table by Failure Point

| Failure point | What to verify | Common mistake |
| --- | --- | --- |
| Before T1 | Request never sent; safe to retry initially | Calling this commit ambiguity |
| T1–T3 | Outcome may be unknown on transport drop | Claiming the entire batch never wrote |
| T3–T5 | **Commit may succeed while ACK drops** | Blindly retrying non-idempotent commands |
| T5–T6 | Source ACKed, checkpoint not yet saved | Replay must not create a second effect |
| T6–T7 | Job DONE, broker not yet ACKed | Consumer redelivery stays safe |
| Inside transaction pre-commit | Rollback if transaction manager aborts cleanly | Confusing with post-commit failure |
| Replica/leader failover | Stale reads/unknown commits need reconciliation | Reading missing on one replica = write failed |
| One projection unavailable | Source stays authoritative, target pending | Re-invoking the primary business command |

### 22.2. Toxiproxy and Network Faults

Testcontainers integrates with **Toxiproxy** to throttle, sever, and restore TCP links. Test topology:

~~~text
Java application/test
       |
       v
   Toxiproxy
       |
       v
   Testcontainer database
~~~

When configuring, distinguish **the host-JVM address to the proxy**, **container names on a shared Docker network**, and **the database address from the proxy**; never use `localhost` inside one container to address another container. Toxiproxy alone does not guarantee dropping the ACK *strictly after commit*: add a server-side failpoint or application-boundary test hook for determinism, then verify via source reads/operation receipts.

### 22.3. Test Hooks Create Deterministic Lost Checkpoints

Inside an integration-only test adapter:

~~~text
1. Call real MongoDB transaction:
   update Order + insert outbox.
2. Wait for transaction commit ACK.
3. Inject exception before progress ledger ACK.
4. Restart worker (new instance, same DB state).
5. Replay same operationId.
6. Assert exactly one Order decision and one outbox event.
~~~

This test **does not simulate a lost MongoDB commit ACK**, yet faithfully simulates crashing **between source commit and app checkpoint**, a major failure mode. Keep the two tests separate: (a) post-commit checkpoint crash, (b) network/failover unknown commit where topology permits.

### 22.4. Timeout Does Not Prove Rollback

~~~java
assertThrows(TimeoutException.class,
    () -> runWriteWithVeryShortDeadline());

// Never follow with:
// assertNull(readOrder()); // overly strong assumption
~~~

After a write times out, query the source by stable `operationId` under the consistency policy; the outcome may be applied, not applied, or lacking sufficient evidence. Tests should confirm the application returns `INDETERMINATE`/reconciles rather than auto-deleting progress or retrying `INCR` a second time.

### 22.5. Testing Client Cancellation in Reactive Flows

When a WebFlux client cancels a `Mono`/`Flux` mid-MongoDB query, Redis command, or Neo4j transaction:

- Assert the `Publisher` handles cancellation/cleanup per contract.
- Verify server cursors/connections/sessions are closed or reused cleanly.
- Never claim cancellation undoes an already-committed write.
- Verify re-subscribing **does not** trigger a second business effect when idempotency is required.
- For Cassandra paging/streaming, confirm the app does not fetch/unboundedly buffer all rows after downstream stops requesting.

Testing `StepVerifier.create(Mono.just(...))` proves nothing about non-blocking driver I/O or database cleanup; test **real source Publishers** at the integration tier.

## 23. Isolation and Fixture Cleanup: Avoiding Shared-Data Flakes

Containers give short-lived instances/namespaces, yet running tests in parallel against **the same static container** still risks data and timing collisions. Strategies:

| Strategy | Advantage | Risk / consideration |
| --- | --- | --- |
| Container per test | Strongest isolation | High startup cost, especially Cassandra |
| Container per class + unique keys | Fast and enough for many tests | Shared schema/state within class, cleanup |
| Shared container per suite | Lowest startup overhead | Must isolate namespaces and manage Spring context cache |
| Separate database/keyspace per suite | Easy wipe and inspection | Schema migrations, permissions/resource cost |
| Unique tenant/UUID per test | Low collision risk | Leaks data if cleanup fails |
| Snapshot/seed fixture | Reproducible data | Migration drift, can hide state leakage |

### 23.1. Unique IDs per Test

~~~java
String runId = UUID.randomUUID().toString();
String tenantId = "it-" + runId;
String orderId = "O-" + runId;
String redisKey = "it:orders:" + runId;
~~~

Log these IDs in test reports/traces per policy for debugging, never real customer IDs. When testing identical business IDs across tenants, share `orderId` across distinct tenant prefixes and verify isolation.

### 23.2. Cleanup by Ownership

- MongoDB: delete only fixture documents/collections; never `dropDatabase` when other suites share it.
- Redis: `DEL` only test-created keys; avoid `FLUSHALL`/`FLUSHDB` on shared Redis.
- Cassandra: `TRUNCATE` dedicated tables owned exclusively by a suite; on shared keyspaces, use unique partition keys and tombstone-aware cleanup.
- Neo4j: `MATCH (n:TestLabel {runId:$id}) DETACH DELETE n` strictly on fixture graphs; never `MATCH(n) DETACH DELETE n` in shared databases.

For reliable cleanup, use `try/finally`/JUnit `@AfterEach`; report cleanup failures rather than swallowing exceptions and poisoning later tests. Even when a container dies after the class, avoid order-dependent tests inside the class.

### 23.3. Watch Out for Spring Context Caching

A `@SpringBootTest` context can be cached across test classes. If a cached context holds a `MongoClient` pointing to a **stopped** container's mapped port, the next test class fails trying the stale port. Align container lifecycle with context lifecycle: use a shared container for long-lived contexts, split contexts by config/test slice, and use `@DirtiesContext` only when genuinely necessary since it slows suites.

### 23.4. Deterministic Migrations and Setup

One test must never depend on an earlier test having run `CREATE INDEX` or seeded a Customer node. Use explicit setup:

~~~text
start container
    -> verify ready
    -> apply schema/index/constraint migration
    -> insert fixture
    -> execute system-under-test
    -> assert state
    -> cleanup fixture
~~~

If migrations run once per shared schema, document the suite owner; never let JUnit execution order decide whether schemas exist. Test migration idempotency separately: applying twice yields an acceptable outcome without illegally mutating data.

## 24. CI Pipelines: Tiering Time, Resources, and Fail-Fast

Booting MongoDB + Redis + Cassandra + Neo4j together consumes CPU, RAM, IO, and time. Never pack every topology/chaos test into every unit run, and never drop integration tests for slow startups. Tier pipelines by risk and cost:

~~~text
Commit/PR:
  -> unit/property tests (fast)
  -> targeted integration tests (affected adapters)
  -> smoke contract tests for all 4 backends
  -> static/security checks

Merge/main:
  -> full integration suites with schema migrations
  -> concurrency & idempotency tests
  -> compatibility/version matrix as needed

Release/nightly:
  -> multi-node/topology tests
  -> failure injection & recovery
  -> representative load/performance baseline
  -> managed-service staging validations
~~~

### 24.1. Tag Tests Clearly

~~~java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("integration")
class MongoOrderRepositoryIT {
    @Test
    void readsFromRealMongoDB() {
        // Calls adapter against real container.
    }
}

@Tag("topology")
class CassandraMultiNodeIT {
    @Test
    void handlesReplicaLoss() {
        // Runs only on provisioned cluster tests.
    }
}
~~~

`@Tag` lets build tools filter test categories. Large projects often benefit from a dedicated `integrationTest` source set/task. Never configure Gradle to "include all" and then treat tests skipped for missing Docker as `PASS`. Whenever CI requires a container runtime, missing Docker must be an **environment failure** visible to operators.

### 24.2. Pipeline Prerequisites

Before the suite:

1. Verify a Testcontainers-supported Docker-compatible runtime is available.
2. Check image registries, network policies, CPU/RAM/disk, and container creation permissions.
3. Record versions/digests of database images and Java drivers.
4. Confirm credentials are **test secrets**, never production passwords.
5. Initialize schemas via migrations matching application code versions.
6. Seed deterministic fixtures rather than loading raw production snapshots containing PII.

After the suite:

1. Export JUnit XML/test reports and redacted logs.
2. Stop background projectors, threads, and connection pools; let Testcontainers clean up containers.
3. Capture latency/pool/resource metrics for performance-targeted suites.
4. Retain seeds/versions/operation IDs to reproduce failures without saving raw sensitive records.
5. Fail the pipeline on contract failures; separate host resource-starvation timeouts from logic assertion failures.

### 24.3. Do Not Run Four Heavy Databases Unboundedly in Parallel

Cassandra and Neo4j can be memory-hungry. If every JUnit class spins up all four containers and CI forks dozens of parallel runners, CI nodes starve CPU and time out unpredictably. Balance by:

- Splitting suites per backend.
- Capping fork/concurrency limits for integration tasks.
- Reusing containers within **one suite** with isolated fixture namespaces.
- Caching image downloads without sharing data/credentials across unrelated jobs.
- Setting realistic database runtime resource requests/limits; never throttle them artificially and then benchmark slow servers.

**Never "add more sleep" to cure CI starvation.** Investigate health checks, pools, CPU, disk, and fixture isolation first.

### 24.4. Version and Compatibility Matrices

Passing against MongoDB 7.x / Redis 7.x / Cassandra 4.x / Neo4j 5.x does not automatically verify other versions. If the application supports multiple versions, maintain a policy-driven compatibility matrix:

| Case | Matrix required |
| --- | --- |
| Driver patch upgrade | Current server + new driver, rollback driver |
| MongoDB server upgrade | Current & target versions, indexes/transactions/change streams |
| Redis 7 → Redis 8 | ACLs/commands/serialization/Query Engine behavior per deployment |
| Cassandra 4.x → 5.x | CQL schemas, driver consistency/idempotency, optional SAI |
| Neo4j 5.x → 6.x | Cypher syntax, constraints, RBAC, protocol/driver compatibility |
| Spring Boot upgrades | Property binding, `ServiceConnection`, Data modules/autoconfig |

Version labels here are illustrative **branches to consider**, not claims about any specific deployment's support matrix. Test per official vendor support and your project's build capacity without unbounded expansion.

## 25. Testing Permissions, TLS, Network Policies, and Tenant Data

Default Testcontainers setups prioritize developer convenience. Production runs database ACLs/RBAC, TLS, scoped user roles, network firewalls, and secret rotation. A read-only Java service connecting to a Redis/Mongo container as admin **proves nothing about production security configuration**.

### 25.1. Positive and Negative Permission Tests

| Principal | Positive test | Negative test |
| --- | --- | --- |
| MongoDB reader | `find` on authorized collection | `insert/update/drop/createUser` rejected `Unauthorized` |
| MongoDB writer | Necessary `find/insert/update` | DDL and unrelated collections denied |
| Redis reader | `GET` on permitted namespace | `SET/FLUSHALL` or foreign key namespaces return `NOPERM` |
| Cassandra history writer | `SELECT/MODIFY` on target table | `ALTER/DROP` or other tables rejected `Unauthorized` |
| Neo4j graph reader | `MATCH` within allowed label/edge/property scope | `SET/CREATE/DELETE` and admin commands blocked |
| Migration account | Job-scoped DDL/backfill | Out-of-scope DDL; credentials revoked post-job |

Assert **authorization-specific errors**, not query syntax errors, connection refusals, or missing objects. Classify MongoDB code `13 Unauthorized` and Redis `NOPERM` per driver/version; negative tests must never issue commands capable of wiping real data if a policy is misconfigured.

### 25.2. Never Run Destructive Tests Against Shared Production

A test calling `DROP DATABASE` as a reader expecting denial can wipe a real database if the role is wrong. Run destructive permission tests strictly on isolated containers/databases with synthetic data and environment guards. Execute under the actual test principal even when a stronger setup/admin principal handles fixture/migration provisioning.

### 25.3. TLS and Identity Must Be Tested Against Matching Topologies

If production MongoDB/Redis/Cassandra/Neo4j requires TLS, create a suite testing TLS and proper certificate verification. **Never disable hostname verification** just to get tests green. A plaintext Testcontainers client proves nothing about production handshakes, especially with mTLS, CA rotation, or managed cloud endpoints.

### 25.4. Cross-Tenant Negative Tests

~~~text
Seed:
  tenant A -> orderId O-101 -> total=100
  tenant B -> orderId O-101 -> total=900

Request:
  principal authorized for tenant A
  query orderId=O-101

Expect:
  returns tenant A value only
  never reveals tenant B amount or graph edges
~~~

Build matching fixtures for Redis keys, Cassandra composite partition keys, and Neo4j nodes/edges. Collection/table-level database roles **do not automatically enforce row-level tenant isolation**; test both service authorization and query scoping.

### 25.5. Credential Revocation and Rotation

On test containers or provisioned staging:

1. Create a restricted principal.
2. Connect and read/write within permitted bounds.
3. Rotate/revoke credentials.
4. Open a **new connection** using the old secret: must fail per contract.
5. Open a new connection using the new secret: run positive/negative tests.
6. Check whether old sessions/pools must be closed/invalidated per backend.

Updating a secret in a secret manager does not automatically revoke existing open TCP connections; tests must examine real connection lifecycles.

## 26. Measurements Worth Capturing When Integration Tests Fail

Real-database integration failures are hard to diagnose from `"expected true but was false"` alone. Capture rich evidence:

| Category | Evidence |
| --- | --- |
| Environment | DB image/version, driver version, CI job, resource limits, topology |
| Container | Startup logs, readiness failures, mapped host/port (without secrets) |
| Query | Operation/shape name, selected CQL/Cypher type, execution plan where relevant |
| Driver | Error class/code, retry count, pool wait, timeout/cancellation |
| Domain | Stable operation ID, expected version, tenant scope, state transition |
| Consistency | Write/read concerns, LWT `[applied]`, source version, projection lag |
| Concurrency | Seed, worker count, winning/losing outcomes, timestamps |
| Outcome | Exact source postconditions, not just HTTP response |

### 26.1. A Good Failure Report

~~~text
Test: OrderConcurrencyIT.sameVersionOnlyOneWins
Database: MongoDB 7.x (single replica-set Testcontainer)
Driver: Java Sync Driver (version pinned by build)
Seed: tenant=t-A, order=it-abc, version=0
Concurrency: 2 writers, barrier release
Observed: both reported APPLIED
Source read: version=2
Expected: exactly one APPLIED, version=1
Suspected area: update filter omitted expectedVersion
Next action: inspect query + run isolated reproduction
~~~

This is a **hypothetical failure report**. It states backend state and probable cause—unlike a bare `"AssertionError"` stack trace devoid of context.

### 26.2. Avoid False Reports from Clocks and Scheduling

A TTL/CDC/eventual consistency test can fail due to overloaded CI or tight timeout budgets. Never stretch timeouts indefinitely or skip tests; record p95 startup, queue wait, resource utilization, and failure classification. For eventual consistency contracts, use bounded polling and defined SLAs; if timeouts exceed real budgets, the failure remains meaningful.

### 26.3. Performance Suite Metrics Differ from Correctness Suites

Integration tests prioritize **correctness, race conditions, and error semantics**. They usually run on small datasets and single-node containers, so timings from them **are not production throughput/p99 benchmarks**. When evaluating indexes, hot partitions, tombstones, graph expansions, or GC, use larger datasets/topologies, warm-up phases, and controlled resources.

## 27. When Should One Test Start All Four Containers?

A focused `MongoOrderRepositoryIT` does not need Redis, Cassandra, or Neo4j; however, a workflow test covering **Order source → outbox → three projections** may need all four databases. Provision full topologies **only for multi-store boundary tests**, rather than turning every unit test into a full-stack boot.

### 27.1. Combined Provisioning with JUnit 5

~~~java
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.MongoDBContainer;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.CassandraContainer;
import org.testcontainers.containers.Neo4jContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;
import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class OrderProjectionTopologyIT {
    @Container
    static final MongoDBContainer MONGO =
        new MongoDBContainer("mongo:7.0");

    @Container
    static final GenericContainer<?> REDIS =
        new GenericContainer<>(
            DockerImageName.parse("redis:7.4-alpine"))
            .withExposedPorts(6379);

    @Container
    static final CassandraContainer<?> CASSANDRA =
        new CassandraContainer<>(
            DockerImageName.parse("cassandra:4.1"));

    @Container
    static final Neo4jContainer<?> NEO4J =
        new Neo4jContainer<>(
            DockerImageName.parse("neo4j:5.26"))
            .withAdminPassword("test-only-strong-password");

    @Test
    void storageTopologyIsStarted() {
        assertTrue(MONGO.isRunning());
        assertTrue(REDIS.isRunning());
        assertTrue(CASSANDRA.isRunning());
        assertTrue(NEO4J.isRunning());
    }
}
~~~

This is merely a **topology bootstrap check**, not a complete application integration test. Next steps: wire mapped endpoints into Spring/Java clients, run schema migrations, seed Order + outbox, trigger real consumers, assert target states, and clean up. Starting all four containers solely to call `isRunning()` is expensive and verifies almost no business behavior.

### 27.2. Spring Boot 3.x Wiring Four Backends

~~~java
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

@DynamicPropertySource
static void realStoreProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.data.mongodb.uri",
        MONGO::getReplicaSetUrl);

    registry.add("spring.data.redis.host", REDIS::getHost);
    registry.add("spring.data.redis.port",
        () -> REDIS.getMappedPort(6379));

    registry.add("spring.cassandra.contact-points",
        () -> CASSANDRA.getHost() + ":"
              + CASSANDRA.getMappedPort(9042));
    registry.add("spring.cassandra.local-datacenter",
        CASSANDRA::getLocalDatacenter);

    registry.add("spring.neo4j.uri", NEO4J::getBoltUrl);
    registry.add("spring.neo4j.authentication.username",
        () -> "neo4j");
    registry.add("spring.neo4j.authentication.password",
        NEO4J::getAdminPassword);
}
~~~

Place this method inside a `@SpringBootTest` class holding the four static `@Container` fields. These property names follow Spring Boot 3.x conventions and may differ for custom configs or standalone adapters; drivers still require **bootstrapped keyspaces/DBs**, TLS/credential policies, and matching bean mappings. Spring's Cassandra session may require the keyspace to exist **before** `ApplicationContext` startup, so structure schema provisioning/container init or separate migration phases carefully instead of assuming `@BeforeEach` runs before context initialization.

### 27.3. Shared Networks Do Not Replace Mapped Endpoints

When Java tests run on the Docker host, `container.getHost()/getMappedPort()` works cleanly. When a **worker container** (such as a containerized event dispatcher) talks to another database container, use a shared Docker network and network aliases; it cannot arbitrarily reach host-mapped ports or `localhost` the way the host JVM does. Design both connection paths explicitly rather than passing Docker-internal hostnames to host-bound processes lacking matching DNS.

### 27.4. Brokers Like Kafka Require Their Own Container Too

Real workflows may include Kafka, RabbitMQ, or Redis Streams. When testing outbox publishers to prove **delivery/ACK/redelivery semantics**, use a real message broker or a concrete contracted test adapter; never swap the broker for a `List<Event>` and claim consumer groups or partition ordering were tested. Conversely, mapper unit tests can use fake brokers for speed. State clearly which layer is under test.

### 27.5. Do Not Claim "Production Simulation" Merely Because Product Names Match

Differences can be vast:

~~~text
Local:
  MongoDB replica set 1 node
  Redis standalone no ACL
  Cassandra RF=1
  Neo4j Community single node

Production:
  MongoDB sharded/replica set 3+
  Redis Cluster/Sentinel with ACL/TLS
  Cassandra multi-DC with quorum policies
  Neo4j cluster with RBAC, routing
~~~

Local integration is completely valid for verifying **repository contracts and data mappings**. Yet claims about consistency, failover, encryption, network policies, or cloud-managed features require tests on **matching topologies**.

## 28. Anti-Patterns That Make Integration Tests Look Green While Delivering Little Value

### 28.1. "Mock Repository Passed So We Don't Need a Database"

Mocks verify interactions and logic, never query syntax, indexes, or transactions. A query using the wrong partition key still passes when a mock returns a row. **Fix:** at least one test per access pattern using the real driver/server.

### 28.2. "Container Started Means the Adapter Works"

`assertTrue(container.isRunning())` verifies only infrastructure startup. **Fix:** invoke the real application repository/DAO, assert returned values and actual database state, plus negative/edge cases.

### 28.3. "Fake Redis Works, So Real Redis TTL Must Match"

In-memory maps diverge from real TTL eviction, Lua, Streams, ACLs, and Redis types. **Fix:** Redis integration tests on the target image, reserving fakes for domain unit tests.

### 28.4. "Two Cassandra `INSERT`s Left One Row, So Exactly-Once Works"

Cassandra `INSERT` on the same PK performs an upsert/overwrite rather than preventing duplicate event identity via LWT. **Fix:** test `[applied]`, immutable hashes, timeout ambiguity, and source reconciliation.

### 28.5. "Neo4j `MERGE` Prevents All Duplicate Graph Edges"

`MERGE` on a specific pattern does not automatically prevent multiple current assignments to two different Couriers. **Fix:** test graph cardinality, state machines, concurrency, constraints, and version/locking protocols.

### 28.6. "Timeout Definitely Means Write Failed"

The server may have committed before the ACK dropped. **Fix:** retain operation IDs, read source/decision ledgers, classify `INDETERMINATE`, and avoid blind retries of non-idempotent effects.

### 28.7. "Just `Thread.sleep` Long Enough and Eventual Tests Stabilize"

Sleeps are flaky and slow, lack bounded SLAs, and hide failure causes. **Fix:** Awaitility/condition polling with explicit timeouts, metrics, and non-convergence tests.

### 28.8. "Wiping the Entire Database Between Tests Is Simple"

In shared containers/test DBs, `FLUSHALL`/`DROP DATABASE`/`MATCH(n) DETACH DELETE n` can wipe another test's fixtures—or production if misconfigured. **Fix:** unique namespaces/ownership, per-suite schemas, and scoped cleanup.

### 28.9. "Tests Passed Under Admin Principal, So Production Will Run"

Production runs under restricted roles. **Fix:** positive/negative permission integration tests using production-like principals, TLS, and ACL topologies.

### 28.10. "One Node Proves Quorum or Replica Lag"

Without multiple replicas, you cannot simulate network partitions, elections, or multi-node read consistency. **Fix:** topology-specific tests or matching managed staging.

### 28.11. "Every Class Starts All Four Databases"

Causes steep startup/resource costs and CI timeouts, especially in parallel. **Fix:** per-store component suites, reserving full-stack tests for cross-store workflows within worker/resource budgets.

### 28.12. "Assert Only the API Response Without Checking the Source"

An HTTP 200 can be returned before commit finishes or from a stale cache. **Fix:** assert authoritative source state/receipts, projection states per freshness contracts, and business effects.

### 28.13. "Tests Passed on MongoDB 7, So MongoDB 8 Must Work"

Server, driver, planner, and feature behaviors can change. **Fix:** version compatibility matrices, migration tests, and release gates.

### 28.14. "Infinite Retries When Docker Starts Slowly"

Infinite retries hang CI and mask infrastructure defects. **Fix:** health/readiness probes with timeouts, adequate resources, error classification, and reproducible logs.

### 28.15. "Running `PROFILE`/Chaos Against Production for Fast Testing"

`PROFILE` can execute mutations; chaos/drop/ACL tests can corrupt live data. **Fix:** isolated test topologies, approvals, backups, scoped permissions, and rollback plans.

## 29. Practice Lab: Building a Java Test Suite Against Four Real Stores

### 29.1. Comprehensive Specification

Build a Java/Spring Boot module implementing:

~~~text
POST  /orders
PATCH /orders/{id}/reserve
GET   /orders/{id}
GET   /orders/{id}/history
GET   /orders/{id}/courier

MongoDB: authoritative Order + outbox + receipt
Redis: OrderSummary cache with TTL
Cassandra: append-only OrderEvent history
Neo4j: Order -[:ASSIGNED_TO]-> Courier graph
~~~

Example event/command payload:

~~~json
{
  "tenantId": "t-A",
  "operationId": "op-123",
  "orderId": "O-101",
  "expectedVersion": 0,
  "action": "RESERVE",
  "payloadHash": "sha256:canonical-value"
}
~~~

This is an illustrative fixture; real hashes must be computed from canonical payloads/semantics per contract. **Never hardcode a dummy `payloadHash` as if it were a real data digest** in production. Learners must design Java mappings, transaction boundaries, per-store identities, and corresponding tests.

### 29.2. Task A — Testcontainers Setup

1. Configure JUnit 5 + consistent Testcontainers BOM/versions.
2. Run `MongoDBContainer`, Redis `GenericContainer`, `CassandraContainer`, and `Neo4jContainer` in appropriate suites.
3. Read host/port via APIs; never hardcode fixed localhost ports.
4. Pin approved image versions/digests in CI and log the test environment.
5. Apply schemas via migrations: MongoDB unique indexes, Cassandra primary-key tables, Neo4j uniqueness constraints.
6. Isolate keys/fixtures by namespace; never use production data.
7. Verify readiness via meaningful queries rather than `isRunning()` alone.

**Pass criteria:** test classes run independently regardless of JUnit execution order.

### 29.3. Task B — MongoDB

1. Test saving/loading Orders via the real repository with nested fields/`Instant`/`Decimal128`.
2. Test `tenantId + orderId` lookups and cross-tenant negative controls.
3. Test unique index rejecting duplicate tuples within the same tenant.
4. Test optimistic locking: two updates with the same `expectedVersion`, only one wins.
5. Test Order + outbox transaction commit; inject an exception pre-commit and assert both roll back.
6. Test retrying with the same operation ID/payload hash returns already applied.
7. Test reusing the same ID with an altered payload triggers conflict.
8. Test unknown commit/lost checkpoint handling via source decision records.

**Pass criteria:** zero duplicate authoritative Orders or events, version never increments twice, and timeouts never silently become `NotFound`.

### 29.4. Task C — Redis

1. Test `GET`/`SET` under properly scoped key namespaces.
2. Test cache miss separately from Redis-unavailable errors.
3. Test TTL using Awaitility rather than fixed sleeps.
4. Test `SET NX` with matching ID/hash and mismatched ID/hash.
5. Test an atomic Lua operation updating marker + counter exactly once.
6. Test pipeline writes with partial failures without blindly replaying `INCR`.
7. Test Streams redelivery after target write but before `XACK`.
8. If production uses ACLs, add restricted reader/writer user tests and `NOPERM` checks.

**Pass criteria:** Redis outages never cause extra writes to the Order source; stale caches heal/invalidate per policy.

### 29.5. Task D — Cassandra

1. Create keyspace/table with partition keys aligned to supported queries.
2. Test prepared CQL inserts/queries and type mappings.
3. Test `INSERT ... IF NOT EXISTS`: first `[applied]=true`, repeat `false`.
4. Test mismatched payload under the same full primary key is detected.
5. Test bad-partition-key queries are rejected rather than patched with `ALLOW FILTERING`.
6. Seed 8 events with page size 2; collect all 8 unique IDs across Sync/Async APIs.
7. Test TTL, schema evolution, and partition sizing with suitable fixtures.
8. Design separate multi-node tests where quorum/replica failures matter.

**Pass criteria:** zero dropped rows from reading only page one; never retry counters as idempotent event inserts.

### 29.6. Task E — Neo4j

1. Seed tenant-scoped Order/Courier nodes.
2. Create uniqueness constraints and verify duplicate nodes are blocked.
3. Test `MERGE` on matching IDs with payload hash checks.
4. Test Orders with and without Couriers, distinct from missing roots.
5. Test duplicate relationships and the two-Courier assignment invariant.
6. Test pre-commit transaction rollback.
7. Test retried callbacks produce zero external non-graph side effects.
8. Use `EXPLAIN`/`PROFILE` selectively on read traversals over sizable fixtures.

**Pass criteria:** zero duplicate logical nodes and zero cross-tenant edge leaks.

### 29.7. Task F — Cross-Store Workflows

Implement at least eight failure cases:

~~~text
F1 MongoDB Order committed; outbox event not yet dispatched.
F2 Redis projector down after source commit.
F3 Cassandra LWT applied; driver loses ACK.
F4 Neo4j graph transaction committed; worker loses ACK.
F5 Worker crashed after target write before ACK/checkpoint.
F6 Two workers claimed same event after lease timeout.
F7 Same operation ID replayed with different payload hash.
F8 Old event arrives after newer source version.
~~~

For each case, submit this table:

| Item | Required evidence |
| --- | --- |
| Source decision | Order version/status/outbox receipt |
| Store-specific outcome | Target data, error class/code, or `INDETERMINATE` |
| Retry behavior | Stable ID, attempts, bounded backoff |
| Duplication | Logical row/node/effect counts |
| Recovery | Checkpoint/consumer replay and eventual convergence |
| Security | Tenant scope and service permissions respected |

**Never** assert only "wait 2 seconds and Redis has the key." Show when the source committed, how targets can lag, and how retries preserve uniqueness and versions.

### 29.8. Task G — CI and Reproducibility

1. Separate `unit`, `integration`, `topology`, and `performance` tests.
2. Run targeted integration on PRs; full suites on merge; chaos/topology on release/nightly schedules.
3. Pin images/drivers; log versions/seeds/test cases.
4. Set justified timeouts; manage parallel forks and RAM/CPU.
5. Never reuse databases carrying leftover state from other CI jobs.
6. Archive JUnit XML, redacted logs, failure evidence, and cleanup reports.
7. Simulate Docker daemon unavailability to confirm environment failures separate from logic regressions.

### 29.9. Grading Rubric

| Criterion | Meets bar when |
| --- | --- |
| Real backends | Every adapter has real-database tests, not just mocks |
| Reproducibility | Image/driver versions, schema migrations, and fixtures are deterministic |
| Correctness | CRUD/mapping/queries/tenants/constraints asserted |
| Retries/transactions | Timeout never assumed = rollback; source reconciliation exists |
| MongoDB | Replica-set transactions, unique indexes, CAS |
| Redis | TTL, `NX`, Lua/Streams, nil vs. errors |
| Cassandra | Full partition keys, LWT, paging, row mapping |
| Neo4j | Constraints, `MERGE`, optional edges, transactions |
| Cross-store | Authoritative source vs. projections, idempotent redelivery |
| Isolation | Unique IDs/cleanup, zero order dependencies |
| CI safety | Zero production credentials/data, bounded resources |
| Observability | Error codes, `operationId`, source state, diagnostics |
| Limits acknowledged | Recognizes single-node tests do not prove multi-node SLOs |

## 30. Checklist Before Marking an Integration Suite Complete

- [ ] Tests launch **real database servers** matching target versions and features.
- [ ] Container health/readiness verified via database functionality, not open TCP ports alone.
- [ ] App/driver reads dynamically mapped host/port from container APIs rather than hardcoding localhost.
- [ ] Schemas/indexes/constraints provisioned independently of JUnit class order.
- [ ] Tests **invoke real repositories/DAOs**, not completely separate test queries differing from production adapters.
- [ ] Contracts cover found, not found, permission denied, timeout, version conflict, and indeterminate.
- [ ] Tests use distinct business IDs/tenant keys with zero cross-case state leakage.
- [ ] MongoDB BSON/POJO mapping, unique indexes, CAS, and transaction rollbacks tested.
- [ ] MongoDB transaction suite uses a supported replica-set topology and separates pre- vs. post-commit failures.
- [ ] Redis nil/cache miss separated from timeout/`NOPERM`; TTL tested via bounded polling.
- [ ] Redis Lua/pipeline/Streams tests replay with exact `operationId` and zero double effects.
- [ ] Cassandra schemas derived from access patterns; LWT `[applied]` and multi-page paging verified.
- [ ] Cassandra counters/TTL/consistency include single-node scope caveats.
- [ ] Neo4j constraints, `MERGE`, optional relationships, tenant scopes, and rollbacks verified.
- [ ] At least one concurrency test runs two workers against the **same real target**.
- [ ] Tested "commit then lost checkpoint" and designed for unknown commits.
- [ ] Cross-store outbox/projections enforce source versions and idempotent redelivery.
- [ ] Eventual consistency uses bounded Awaitility and logs/receipts on timeout.
- [ ] Environment/test-infra failures distinguished cleanly from business assertion failures.
- [ ] Zero destructive negative tests executed against production/shared DBs.
- [ ] Credentials, TLS, and ACLs/RBAC tested whenever part of the production contract.
- [ ] Clients/sessions/cursors/background workers closed per proper lifecycles.
- [ ] Test logs redact raw secrets, tokens, and PII.
- [ ] CI pins image versions, allocates sufficient resources, and maintains cleanup/reproducibility.
- [ ] Multi-node/failover/performance claims backed by matching topology/load tests.

## 31. Summary and References

**Integration tests earn their keep by verifying the truths mocks cannot know.** For Java and NoSQL stores:

1. **MongoDB:** test driver/BSON, compound business keys, unique indexes, optimistic locking, replica-set transactions, and outbox semantics.
2. **Redis:** test `GET`/`SET`/TTL, nil vs. timeouts, atomic Lua, Streams redelivery, ACLs, and cluster behavior *where supported*.
3. **Cassandra:** test CQL schemas, full partition keys, LWT `[applied]`, paging, and consistency/TTL; multi-node tests form a separate tier.
4. **Neo4j:** test Cypher, unique constraints, `MERGE`, optional relationships, graph cardinality, and managed transaction rollbacks.
5. **Cross-store:** test authoritative sources, projection lag, idempotent replays, per-target receipts, and recovery without assuming one distributed transaction.
6. **Process:** Testcontainers provides reproducibility and lifecycle management, yet never replaces test contracts, fixture isolation, security, topology testing, or operational evidence.

### Official Documentation for Version Verification

- [Testcontainers for Java](https://java.testcontainers.org/): container lifecycles, JUnit 5, modules, networking, and CI.
- [Testcontainers — MongoDB Module](https://java.testcontainers.org/modules/databases/mongodb/): `MongoDBContainer` and replica set URLs.
- [Testcontainers — Cassandra Module](https://java.testcontainers.org/modules/databases/cassandra/): `CassandraContainer` and Java Driver connections.
- [Testcontainers — Neo4j Module](https://java.testcontainers.org/modules/databases/neo4j/): `Neo4jContainer` and driver connections.
- [Testcontainers — Toxiproxy Module](https://java.testcontainers.org/modules/toxiproxy/): fault injection via network proxies.
- [JUnit 5 User Guide](https://docs.junit.org/current/user-guide/): Jupiter annotations, extensions, tags, and assertions.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): `@ServiceConnection` and dynamic connections.
- [Spring Framework — DynamicPropertySource](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/dynamic-property-sources.html): injecting dynamic properties into test `ApplicationContext`s.
- [MongoDB Java Sync Driver](https://www.mongodb.com/docs/drivers/java/sync/current/): CRUD, transactions, indexes, and error semantics.
- [Spring Data MongoDB Reference](https://docs.spring.io/spring-data/mongodb/reference/): repositories, mapping, and reactive support.
- [Redis Lettuce Reference](https://redis.github.io/lettuce/): Redis Java client APIs and lifecycles.
- [Redis Documentation](https://redis.io/docs/latest/): TTL, ACLs, Lua, Streams, Cluster.
- [Apache Cassandra Java Driver](https://apache.github.io/cassandra-java-driver/4.19.0/): prepared queries, idempotence, LWT, and paging.
- [Neo4j Java Driver Manual](https://neo4j.com/docs/java-manual/current/): sessions, transactions, and query results.
- [Awaitility](https://github.com/awaitility/awaitility): bounded polling for asynchronous assertions.

**Final takeaway:** *A good integration test does more than prove a database can boot; it proves the application reads and writes accurately through real drivers, handles transaction and error boundaries cleanly, prevents cross-tenant data leaks, and recovers safely when an operation's outcome is uncertain.*
