# Limits of Service Mocks Compared to Real Deployment Environments

## 1. Problem Statement: What Does a Green Test Actually Prove?

In the **Testing** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications use multiple NoSQL storage models: **MongoDB** for documents, **Redis** for key-value/cache/streams, **Cassandra** for wide-column, and **Neo4j** for graphs. During testing, teams often replace real datastores with mocked repositories, in-memory fakes, emulators, or single-node Docker services. These approaches cut cost, keep tests fast, and improve repeatability; yet each validates only **a subset** of the behaviors needed.

Suppose Java executes:

```java
repository.save(order);
assertEquals("CREATED", repository.findById(order.id()).status());
```

A test using an in-memory `Map<String, Order>` passes. Yet it has not checked whether:

- MongoDB writes the right **BSON types**, indexes, uniqueness, and write concern.
- Real connections authenticate with TLS/SCRAM or suffer timeouts and pool exhaustion.
- MongoDB transactions are supported on the deployed topology.
- Redis caches can expire, evict, or lose unpersisted data on failover.
- Cassandra replicas can return stale data depending on consistency level.
- A Neo4j cluster handles routing, causal consistency, and transaction retries properly.
- Under network partitions, post-commit timeouts are classified as **unknown outcomes** instead of failed writes.
- When a snapshot/CDC consumer disconnects past the retention window, data is rebuilt properly.

**Core thesis:** *"Green tests" hold value only within the scope of the model, configuration, and scenarios the tests actually execute.* Never infer from a mocked unit test that a production cluster shares identical transactional, consistency, failover, security, or performance behavior.

### 1.1. Running Scenario

An Order service:

```text
Java Order API
    ├─ MongoDB: authoritative Order source + Outbox
    ├─ Redis: Order summary cache and idempotency leases
    ├─ Cassandra: partitioned audit events
    └─ Neo4j: User-PLACED->Order graph projection
```

When receiving `POST /orders`, the service must create the Order once, emit an event, update read models, and handle retries. Unit tests can verify a command calls `save` once. Integration tests against a single-node MongoDB replica set can verify transaction commits. Yet those checks **are not enough** to prove the application recovers when a multi-node replica set switches primaries, Redis Cluster reshards, or a Cassandra replica times out.

### 1.2. Learning Objectives

After this lesson, learners can:

1. Distinguish **stubs, mocks, fakes, emulators, service virtualization, embedded servers, containerized real services, staging, chaos tests, and production verification**.
2. Identify the **behavioral contracts** each test tier can and **cannot** prove.
3. Design reproducible Java tests using **JUnit 5, Testcontainers, Spring Boot test slices, `StepVerifier`**, and suitable contract tests.
4. Build a gap matrix between test environments and production covering **versions, topologies, configurations, drivers, consistency, transactions, security, load, and data**.
5. Test specific semantics of MongoDB, Redis, Cassandra, and Neo4j rather than treating all four as identical "in-memory repositories."
6. Choose the right failure injections: timeouts, disconnects, failover, duplicate deliveries, partitions, disk pressure, stale reads, and lost commit ACKs.
7. Separate defects in the **application**, defects from **low-fidelity mocks**, **flaky test environments**, and issues surfacing only in **real deployments**.
8. Define **go/no-go** criteria for rollouts, verify operational observability, and protect live data during testing.

### 1.3. Version Scope

Examples use compatible versions of **Java 17+**, JUnit Jupiter, Testcontainers, MongoDB Java Driver, Lettuce/Spring Data Redis, Cassandra Java Driver, Neo4j Java Driver, and Reactor. Syntax/APIs, image tags, server features, and product licenses can vary by version. Always pin BOMs/images for your project and verify feature support against your deployed topology. Illustrative test snippets must be integrated with your project's dependencies and fixtures; they are never a substitute for executed test reports.

## 2. Terms Often Lumped Together as "Mocks"

### 2.1. Distinguishing Test Double Forms

| Form | Nature | Suited for testing | Insufficient to prove |
|---|---|---|---|
| **Stub** | Returns canned data/responses | Success/not-found/error branches | Serialization, networking, server semantics |
| **Mock** | Verifies interactions, arguments, call counts | Service orchestration, retry decisions | Whether real data actually committed |
| **Fake** | Simplified implementation (`Map`/in-memory) | Small domain contracts, state transitions | Real DB indexes, consistency, concurrency |
| **Emulator** | Simulates a service's API/protocol | Client request/response format, some errors | Full feature set, versions, performance, failover |
| **Service virtualization** | Simulates endpoint/broker responses | Deterministic fault scenarios, third-party contracts | Source topology and data semantics |
| **Embedded server** | Runs engine/lib in-process or internally | Limited integration if engine matches | Production hosts, networks, clustering, resource limits |
| **Containerized real datastore** | Runs real server binaries in Docker | CRUD, drivers, indexes, encoding, partial transactions | Multi-node/failover production if single-node |
| **Ephemeral multi-node env** | Multiple nodes/replicas/clusters matching topology | Replication, routing, failover, availability | Managed cloud control planes, real traffic/data |
| **Staging/pre-production** | Production-like app, secrets, and configs | Deployment/config, integrations, rollout rehearsals | Unsimulated traffic spikes, skew, live incidents |
| **Production verification** | Canaries, shadow traffic, controlled probes | Interactions under real conditions | Does not replace exploratory/destructive fault tests |

**A database "running in Docker" is not an emulator** if it runs the real MongoDB/Redis/Cassandra/Neo4j binary. Still, running the real binary **does not automatically make topology, configuration, data, or load match production**.

### 2.2. Layering Evidence

```mermaid
flowchart TB
    A[Domain/unit tests: fast & deterministic] --> B[Repository contract tests]
    B --> C[Real single-node datastore integration]
    C --> D[Multi-node, failure, consistency tests]
    D --> E[Staging end-to-end + migration]
    E --> F[Production canary + monitoring]
```

These layers **complement**, not replace, one another. Not every unit test needs four databases running; conversely, never replace integration/failover tests with fake `Map`s just for speed.

### 2.3. Test Doubles Can Make Bugs "Disappear"

Fake repository:

```java
final class FakeOrderRepository {
    private final Map<String, Order> data = new ConcurrentHashMap<>();

    void save(Order order) {
        data.put(order.id(), order);
    }

    Optional<Order> findById(String id) {
        return Optional.ofNullable(data.get(id));
    }
}
```

This fake **lacks** MongoDB BSON encoding, unique indexes, write concern, network faults, partial writes, transactions, and real contention. Even using `ConcurrentHashMap` does not make compound check-then-insert operations atomic.

If the project has a business rule "create Order only if `id` does not yet exist," a fake `if (!containsKey) put` can behave differently from MongoDB with a unique index or Redis `SET NX`. Run contract tests across both the fake and real adapter to uncover inconsistent test-double models.

### 2.4. Every Assertion Must State "True Within What Scope?"

Example:

```text
Test: createOrder_shouldPersistExactlyOnce
Environment: fake in-memory
Evidence: service does not invoke fake.save twice in one path
Not proven: distributed idempotency, timeout-after-commit,
            concurrent inserts, replica failover
```

During test reviews, document **contracts and limits** directly in test names or documentation. "Feeling well-tested" is not rollout evidence.

## 3. Five Fidelity Dimensions That Determine Outcomes

A simulation may match **APIs** yet diverge in **semantics**; match data shapes yet diverge in **scale**; match topologies yet miss **managed features**.

| Dimension | Mandatory questions |
|---|---|
| **API/protocol fidelity** | Do requests/responses, errors, BSON/CQL/Cypher/RESP, and codecs match? |
| **Semantic fidelity** | Are null/not-found, unique constraints, transactions, TTL, ordering, and consistency faithful? |
| **Topology fidelity** | Do single node, replica set, sharded cluster, multi-DC, routing, and failover match? |
| **Operational fidelity** | How do TLS/ACLs, pools, disk, CPU, memory, retention, backups, upgrades, and monitoring compare? |
| **Workload/data fidelity** | Are cardinality, index selectivity, hot partitions, skew, query plans, concurrency, and data volumes representative? |

### 3.1. API Fidelity Does Not Imply Semantic Fidelity

An emulator may accept "insert row" syntax while ignoring CQL consistency levels. A fake may return success for a MongoDB transaction even when the real app targets standalone MongoDB without multi-document transaction support. A virtualized service may return a Neo4j `MERGE` result without enforcing graph uniqueness constraints.

### 3.2. Version Parity Is Necessary, Not Sufficient

A staging cluster on the same major MongoDB version as production can still differ in:

- FCV/feature flags, storage engines, and indexes.
- Replica set vs. sharded cluster.
- Write concern and read preference.
- TLS, authentication roles, and driver options.
- Oplog size and retention.
- Resource sizing and load.

Never check one version number and record `"environment parity: PASS"`. Maintain a **critical configuration manifest** and watch for drift.

### 3.3. Small Test Data Can Hide Design Flaws

On 50 Orders, an unindexed MongoDB query runs fast; on 50 million Orders, p99 blows past SLAs. A 100-node Neo4j graph has no supernode fan-out. One tiny Cassandra partition never exposes multi-million-row hot partitions. A 1,000-key Redis instance never triggers eviction, resharding, or memory fragmentation.

Never run a 100-row performance test and conclude production handles 100,000 requests/s. Workloads need realistic distributions, skew, payload sizes, update/delete/TTL ratios, and concurrency.

### 3.4. Managed Services Differ from Default Containers

MongoDB Atlas, managed Redis, Cassandra-compatible cloud services, and Neo4j Aura add limits, auth flows, control planes, backups, autoscaling, or API restrictions differing from self-hosted binaries. A local Community Edition container may **lack features or enforce different limits** than production (such as edition-specific Neo4j CDC). For cloud services, verify the **exact product tier and deployment mode** rather than assuming equivalence by brand name.

### 3.5. Simulated Time Is Not a Real-Time System

Mocking `Clock.fixed` works well for business expiration rules; yet Redis server TTL, MongoDB oplog retention, Cassandra TTL/tombstones, and Neo4j transaction logs follow **server clocks and lifecycles** with their own latencies and races. Advancing a Java `Clock` never proves a Redis `expired` notification or Cassandra compaction occurred right on cue.

## 4. Choose Test Levels by Risk, Not Tool Preference

### 4.1. Risk-Driven Matrix

| Risk | Unit fake/mock | Real single node | Multi-node/staging |
|---|---|---|---|
| DTO ↔ domain mapping | Strong | Supplemental | Unnecessary for every case |
| BSON/CQL/Cypher serialization | Weak | **Required** | Required when versions/configs differ |
| Query syntax, indexes, uniqueness | Weak | **Required** | Required for topology/large data |
| Transaction commit/rollback | Fakes check logic | **Needs matching topology** | Required for failover/unknown commits |
| Replication/consistency | None | Very limited | **Mandatory** for distributed guarantees |
| Cache TTL/eviction | Fake clock for domain | Needs real Redis | Needs memory/cluster conditions |
| Failure retry logic | Strong if fake injects accurately | Needs driver integration | Needs network/failover faults |
| Security/TLS/ACLs | Mocks insufficient | Needs config tests | **Production-like staging** |
| CDC/change streams | Good for parsing mocks | Needs real source features | Needs retention/failover/lag |
| Performance/hot keys | None | Limited | **Production-like data/workload** |
| End-to-end eventual consistency | Fakes check state machines | Needs multiple services | Needs brokers + full topology |

### 4.2. Center Tests Around Failure Hypotheses

Instead of asking "should we use Testcontainers?", ask:

> Which behavior, if broken, would lose data, leak data, double-charge payments, or violate SLOs? Does our current simulation enforce that mechanism or merely return a hardcoded response?

To verify **MongoDB unique indexes under concurrent requests**, mocking `save()` is insufficient—you need real MongoDB. To verify **Redis connection failover**, one standalone Redis container is insufficient. To prove **Cassandra `LOCAL_QUORUM` when a replica dies**, mocking `CqlSession` is insufficient and a single-node test is insufficient too.

### 4.3. Test Portfolio Strategy

Across a development pipeline:

1. **Unit/domain tests:** frequent, millisecond/second runtime, deterministic.
2. **Repository contract/integration:** real databases, running in CI on PRs.
3. **Topology/security/failure suites:** scheduled, release gates, or triggered by infrastructure changes.
4. **Staging E2E/load/upgrade/migration:** before high-risk releases.
5. **Canary and production monitoring:** during rollout with guardrails and rollback.

Do not abandon multi-node tests simply because they cost more; conversely, never force thousands of unit tests to boot a four-store cluster per method.

## 5. MongoDB: Document API Mocks Do Not Prove Indexes, Transactions, or Failover

### 5.1. What a Fake Mongo Repository Lacks

A `Map<String, Order>` fake returns the saved Order, yet:

- Does not encode/decode `ObjectId`, `Decimal128`, binary UUIDs, dates, and custom converters like the MongoDB driver.
- Does not simulate unique/compound/partial/TTL indexes, collations, or the query planner.
- Has no read preference, write concern, server selection timeout, or retryable writes.
- Has no multi-document transactions/sessions or unknown commit results.
- Has no oplog, Change Streams, resume tokens, or history retention.
- Does not simulate sharding/resharding, primary elections, or transient errors.
- May blur `update`, `replace`, `upsert`, `matchedCount`, and `modifiedCount`.

**Trap example:** A fake might allow two records with the same normalized email because it lacks a unique index. `findByEmail` service tests pass, yet production inserts crash. Conversely, a naive "check then insert" fake passes single-threaded duplicate checks yet **is not atomic** when two writers race.

### 5.2. Using Real MongoDB Servers for Queries and Codecs

Cases needing **real MongoDB integration tests**:

| Case | Server assertion |
|---|---|
| Custom value converters | Accurate BSON representation and round-trip |
| Compound unique indexes | Concurrent duplicates blocked |
| Partial indexes | Exact subset of documents indexed |
| `Decimal128` vs. String/Double | Precision and types preserved |
| Queries/collation | Case sensitivity, sort/null semantics |
| `replaceOne` vs. `updateOne` | Fields kept or dropped as intended |
| Upsert + `$setOnInsert` | Concurrent inserts and idempotency |
| Transactions | Atomic commit/abort on supported topology |
| Change Streams | Events/`operationType`/tokens after committed writes |
| TTL indexes | Valid definition and eventual sweep deletion |

**Note:** A single-node MongoDB replica set launched by Testcontainers supports many transaction and change stream APIs, yet **is not** equivalent to a three-node replica set with elections and replication lag.

### 5.3. `MongoDBContainer` with JUnit 5

Example using the Testcontainers MongoDB module and JUnit Jupiter; pin image tags and BOM to match your project:

```java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.MongoDBContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Testcontainers
class MongoRepositoryIntegrationTest {
    @Container
    static final MongoDBContainer mongo = new MongoDBContainer(
        DockerImageName.parse("mongo:7.0"));

    @Test
    void readsBsonFromRealServer() {
        try (MongoClient client = MongoClients.create(
                mongo.getReplicaSetUrl())) {
            MongoCollection<Document> orders = client
                .getDatabase("test_commerce")
                .getCollection("orders");

            orders.insertOne(new Document("_id", "o-42")
                .append("tenantId", "t-7")
                .append("revision", 1L));

            Document saved = orders.find(
                new Document("_id", "o-42")).first();

            assertEquals("t-7", saved.getString("tenantId"));
            assertEquals(1L, saved.getLong("revision"));
        }
    }
}
```

Testcontainers API/image compatibility and container startup timeouts must match your versions. Here collection `orders` and a fixed ID are used by **one test**; if multiple tests share a container/schema, give each a separate namespace or controlled cleanup to avoid cross-test state leaks.

### 5.4. Transaction Tests Must Prove Rollback

Scenario:

```text
Begin MongoDB transaction.
Insert Order o-42.
Insert Outbox evt-42.
Force error before commit.
Abort transaction.
Read both collections outside session.
Assert neither Order nor Outbox became visible as committed.
```

Run on a transaction-capable deployment; if the test hits `"transactions not supported"` on standalone MongoDB, that is an **invalid test topology**, not proof the business code is wrong.

After rollback tests, add **successful commits**, **concurrent unique constraints**, **transient transaction retries**, **unknown commit results**, and **external side effects**. A single-node replica set covers basic commit/rollback yet **does not prove failover/rollback across replica elections**.

### 5.5. Never Use Mocks to Claim Read Concern / Write Concern

```text
Write concern acknowledged / majority
Read preference primary / secondary
Read concern local / majority / snapshot
```

All depend on replication history, visibility, and cluster topology. A fake usually holds one state copy and returns updates instantaneously. Testing read-your-writes, stale secondary reads, or failover continuity requires multi-node topologies, workloads, and matching options. Never claim "`readConcern majority` tested" solely because an in-memory fake returned the right object.

### 5.6. TTL Indexes and Change Streams Require Server-Time Behavior

A test setting a 1-second TTL, sleeping 1 second, and asserting deletion **will flake**, because TTL cleanup sweeps periodically on the server rather than acting as a hard real-time timer. Use bounded eventual assertions with documented margins rather than treating sweep delay as a bug within semantics. Likewise, `fullDocument=updateLookup` has races; faking `"event + snapshot at exact T"` fails to verify what the server actually returns under concurrent updates.

### 5.7. Sharding and Replica Elections

Testing:

- Shard key distribution and hot shards.
- Cross-shard transaction limits and performance.
- `mongos` routing and server selection.
- Primary elections, retryable writes, and unknown commits.
- Secondary lag and read preferences.

requires a **multi-node replica set or sharded topology**, or production-like staging. A single Testcontainers `MongoDBContainer` is insufficient even when connected via a replica-set URI.

### 5.8. When MongoDB Atlas Differs from Self-Hosted MongoDB

Managed deployments introduce private endpoints, credential rotation, feature controls, backup/restore, tier quotas, and autoscaling differing from local containers. For critical features, run configuration-parity checks and staging smoke tests against a production-like service while avoiding real production credentials or data locally.

## 6. Redis: Key-Value Fakes Do Not Test TTL, Eviction, Clustering, or Persistence

### 6.1. What a `Map` Fails to Model

```java
Map<String, String> fakeRedis = new ConcurrentHashMap<>();
fakeRedis.put("cache:order:o-42", "PAID");
```

Cannot simulate:

- TTL expiration, lazy/active expiry, and key eviction.
- Data structures: hashes, sorted sets, lists, streams, geospatial indexes.
- Atomic commands such as `SET NX EX`, Lua scripts, and conditional updates.
- Pub/Sub subscriber disconnects (no durable replay).
- Redis Streams consumer groups, pending entries, and `XACK`/`XAUTOCLAIM`.
- Replication, AOF/RDB persistence, restarts, and failover.
- Redis Cluster hash slots and `MOVED`/`ASK` redirects.
- ACLs/TLS, command/script restrictions.
- Client command queues, pooling, event-loop stalls, and OOM/eviction policies.

A fake without expiry makes caches look artificially stable. A fake with overly exact expiry makes tests assert **hard real-time guarantees** Redis does not promise for keyspace events.

### 6.2. Real Redis Containers for Contract Tests

Against a real Redis server (e.g., Testcontainers `GenericContainer`), verify:

| Case | Assert |
|---|---|
| `GET` missing key | Nil/empty maps to cache miss, never timeout |
| `SET` with expiration | Key gets TTL and eventually becomes unavailable once expired |
| `SET NX EX` | Only one contender holds the lease via atomic command |
| Lua compare-and-delete | Wrong owner cannot delete a new worker's lease |
| `HGET` nonexistent field | Distinguishes missing field from wrong type |
| `XADD` + `XREADGROUP` | Consumer group receives entries accurately |
| Crash before `XACK` | Pending entry recovers/reclaims per policy |
| ACLs | Unprivileged role attempting destructive commands is rejected |
| Serialization | Bytes/String/JSON/TTL/key namespace round-trips |

### 6.3. Testcontainers Redis `GenericContainer`

```java
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

import static org.junit.jupiter.api.Assertions.assertNull;

@Testcontainers
class RedisCacheIntegrationTest {
    @Container
    static final GenericContainer<?> redis =
        new GenericContainer<>(DockerImageName.parse("redis:7.2"))
            .withExposedPorts(6379);

    @Test
    void missingKeyIsNotConnectionFailure() {
        String url = "redis://" + redis.getHost() + ":"
            + redis.getMappedPort(6379);
        RedisClient client = RedisClient.create(url);
        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {
            assertNull(connection.sync().get("missing:key"));
        } finally {
            client.shutdown();
        }
    }
}
```

In production, also test Redis ACLs, TLS, username/password, timeouts, and cluster topologies separately. Shutting down the client inside this test differs from an app's singleton client lifecycle; scope `try-with-resources`/teardown to the test to prevent connection leaks.

### 6.4. TTL Is Not a Precision Timer Emitting Events to the Exact Second

Right test:

```text
SET key value EX 2
Eventually GET key -> nil (within bounded allowance)
```

Wrong test:

```text
Sleep exactly 2000ms
Assert subscriber got keyevent:expired at exactly 2000ms
```

Redis expired notifications depend on configuration and active/lazy sweeps, and Pub/Sub provides no replay if a subscriber is offline. Java `Clock.fixed` controls only the application clock, never the Redis server clock.

### 6.5. Redis Streams: You Must Test Pending Recovery

Flow:

```text
Producer XADD event E42
Consumer A XREADGROUP E42
Sink applies E42
Consumer A crashes before XACK
Consumer B claims pending E42
Sink must not apply effect twice
Consumer B XACK after confirmed idempotent result
```

Do not just assert `XADD`/`XREADGROUP` runs; crashing **between sink commit and `XACK`** is what triggers duplicates. A fake queue that deletes entries immediately upon dequeue hides pending/retry bugs.

### 6.6. Redis Cluster: One Redis Container Cannot Test Hash-Slot Routing

Production Redis Cluster distributes keys across hash slots, returns `MOVED`/`ASK` redirects, undergoes failover/resharding, and restricts multi-key commands/scripts per slot. Testing **cross-slot errors, cluster-aware topology refresh, routing, and primary transitions** requires a real multi-node Redis Cluster or equivalent staging.

A single-node Redis runs commands fine without proving `MULTI/EXEC`, multi-key Lua scripts, or pipelines work across slots in Cluster mode.

### 6.7. Persistence and Failover Differ from TTL

If the project uses Redis as a **critical data store**, test AOF/RDB modes, `fsync`, replication, and failover durability. Default local Redis differs sharply from managed production Redis. Post-restart/failover tests must measure **what the server acknowledged** and what data actually survived, not just `SET`/`GET` on one healthy node.

### 6.8. Never Turn a Cache-Hit Test into Source Consistency Proof

A fake Redis test can store `Order.status=PAID` and return it immediately, proving nothing about whether cache invalidation from MongoDB's outbox succeeded or whether stale overwrites occur on retry. Use an end-to-end integration pipeline to verify source commits, events, Redis invalidation, re-reads, and TTL policies; a lone Redis `GET` proves nothing about cross-store consistency.

## 7. Cassandra: Single-Node Does Not Represent Replication, Consistency, or CDC

### 7.1. What a Fake CQL Client Easily Misses

A fake can hold `Map<PrimaryKey, Row>`, yet real Cassandra features:

- **Partition keys, clustering keys**, CQL query restrictions, and query-driven data modeling.
- **Last-write-wins** and cell timestamp semantics where applicable, rather than simply "whichever Java thread arrived last wins."
- **Consistency levels** like `ONE`, `LOCAL_QUORUM`, and how they interact with live replica counts.
- **Lightweight Transactions (LWT)** / conditional writes and `[applied]` outcomes.
- Replica repair, hints, tombstones, TTL, and compaction lifecycles.
- Driver token-aware routing, local datacenter affinity, and paging/continuous querying.
- Node bootstrap/decommission, rolling upgrades, and network partitions.
- CDC commitlog/`cdc_raw`, connector lag, and disk backpressure.

A fake keeping all rows in one `Map` gives instant strong consistency; it cannot substitute for a multi-replica cluster with explicit consistency policies.

### 7.2. Testing CQL Schemas Against a Real Engine

Example:

```cql
CREATE TABLE orders_by_tenant (
    tenant_id text,
    order_id text,
    status text,
    revision bigint,
    PRIMARY KEY ((tenant_id), order_id)
);
```

Contract tests must verify:

1. CQL `PreparedStatement` binds the right types and marker order.
2. Queries supply full partition keys and valid clustering restrictions.
3. Data serializes/deserializes accurately (UUID, decimal, collections, timestamps).
4. CQL `INSERT`/`UPDATE` obeys expected upsert semantics.
5. TTL/tombstone behavior on subsequent reads.
6. LWT `IF NOT EXISTS`/`IF revision = ?` returns `applied=true/false` as conditioned.
7. Paging fetches subsequent pages rather than stopping at page one.
8. Secondary-access patterns/indexes are evaluated against representative data.

### 7.3. One Cassandra Container Helps, Yet Is Incomplete

Testcontainers offers a Cassandra module for supported versions. With one container, you can test:

- `CqlSession` connectivity with a local datacenter.
- Schema/keyspace creation and type validation.
- Prepared statements and basic LWTs.
- Selected error cases and paging.

Yet you cannot conclude:

- `LOCAL_QUORUM` works properly across three replicas.
- Read repair and replica divergence are handled.
- Node failures preserve availability.
- Coordinator routing and load balancing behave across multiple DCs.
- Rolling upgrades introduce zero semantic incompatibilities.

A **1-node, replication factor 1** cluster cannot simulate "one of three replicas goes down."

### 7.4. Java Testcontainers Cassandra Example

Example booting a real server:

```java
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.CassandraContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;
import com.datastax.oss.driver.api.core.CqlSession;
import java.net.InetSocketAddress;

import static org.junit.jupiter.api.Assertions.assertNotNull;

@Testcontainers
class CassandraCqlIntegrationTest {
    @Container
    static final CassandraContainer<?> cassandra =
        new CassandraContainer<>(
            DockerImageName.parse("cassandra:4.1"));

    @Test
    void realCqlDriverCanQuerySystemSchema() {
        try (CqlSession session = CqlSession.builder()
            .addContactPoint(new InetSocketAddress(
                cassandra.getHost(),
                cassandra.getMappedPort(9042)))
            .withLocalDatacenter(cassandra.getLocalDatacenter())
            .build()) {
            var row = session.execute(
                "SELECT release_version FROM system.local")
                .one();
            assertNotNull(row);
        }
    }
}
```

Testcontainers/Cassandra driver constructors and datacenter APIs must match your dependencies. Where container startup is slow, configure timeouts and resource limits properly; never slap `Thread.sleep(60000)` onto a test and declare the service healthy.

### 7.5. LWT Tests Must Distinguish `false` from Exceptions

```text
INSERT ... IF NOT EXISTS (first attempt)  -> applied=true
INSERT same PK ... IF NOT EXISTS (replay)  -> applied=false
Network error while INSERT may commit    -> outcome unknown
```

A fake implementation:

```java
boolean insertIfAbsent(Key key, Row value) {
    return map.putIfAbsent(key, value) == null;
}
```

checks basic duplicate/idempotency logic, yet never verifies driver responses, Paxos/LWT contention, timeouts, or consistency under load. Test with matching operation IDs and payload hashes to distinguish idempotent replays from genuine conflicts.

### 7.6. Multi-Node Consistency and Failure Tests

To verify distributed guarantees, build a cluster with **replication factor > 1** and matching node/DC counts:

| Scenario | Question |
|---|---|
| Stop one replica | Can `QUORUM`/`LOCAL_QUORUM` still succeed? |
| One vs. quorum reads | When can reads turn stale under real workloads? |
| Concurrent writes | What state do resolvers/timestamps/LWT produce? |
| Coordinator failover | Does the driver retry/fail over per policy? |
| Network partition | Do writes return timeout, unknown, or unavailable? |
| Hinted handoff/repair | Does data converge after recovery? |
| Tombstones/TTL | Do compaction and grace periods affect reads and disk? |
| Multi-DC | How do local DC routing and consistency semantics behave? |

Tests must pin consistency levels, replication configs, deterministic event IDs, and timeouts. **Never write a test predicting last-write-wins ordering from Java wall clocks when Cassandra uses independent timestamps/replicas.**

### 7.7. Cassandra CDC Needs Its Own Pipeline

Enabling `WITH cdc = true` on a table does not automatically create a Kafka topic or Java `Flux`. Full CDC testing requires:

```text
CQL write
 -> Cassandra commitlog/CDC raw (per node)
 -> CDC agent/connector
 -> durable broker
 -> Java consumer
 -> sink apply
 -> checkpoint/ack
```

An integration test running a CQL insert and asserting the row exists **proves nothing** about whether CDC emitted an event, deduplicated replicas, or handled disk pressure. Test schema evolution, tombstones, connector restarts, broker outages, CDC raw quotas, and reprocessing.

### 7.8. Cassandra Performance Depends on Partition Skew

Load tests with uniform keys can show great latency while production has one massive tenant, hot partitions, or wide partitions spanning millions of rows. Representative workload tests must model **varying partition sizes, TTL/delete ratios, access patterns, and scan/paging behavior** instead of merely ramping request rates on a tiny table.

## 8. Neo4j: Graph Fakes Do Not Simulate the Cypher Planner, Constraints, or Routing

### 8.1. In-Memory Adjacency Maps Differ from Graph Databases

A graph fake can store:

```java
Map<String, Set<String>> userOrders = new HashMap<>();
```

and return the right neighbors, yet leaves untested:

- Cypher `MATCH`/`MERGE`/`CREATE`/`DELETE` semantics, null propagation, and result mapping.
- Labels, relationship types, patterns, and variable-length traversals.
- Indexes and supported uniqueness/relationship constraints per version.
- Transaction isolation, concurrent `MERGE`, and lock contention.
- Driver sessions, routing URIs, read/write modes, and bookmarks.
- Cluster leader changes, transaction retries, and causal consistency.
- Neo4j CDC/transaction log retention (if supported by edition/version).
- Supernodes/fan-outs, memory, query planner behavior, and GC/resource limits.

An "instant-search infinite graph" fake makes an application look fast and rock-solid even when production graph queries would stall.

### 8.2. Cypher Parameterization Needs a Real Server

Example:

```cypher
MATCH (u:User {tenantId:$tenantId, uid:$uid})
OPTIONAL MATCH (u)-[:PLACED]->(o:Order)
RETURN u.uid AS uid, collect(o.orderId) AS orderIds
```

Test:

1. `$tenantId`/`$uid` parameters bind properly without raw Cypher string concatenation.
2. `OPTIONAL MATCH` with zero relationships returns the expected shape and nulls.
3. `collect` behaves properly with nulls and duplicates.
4. Projections map cleanly to Java types.
5. Tenant ownership predicates guard every query path.
6. Indexes/constraints align with query plans and data distributions.

A mocked `Record` crafted by the test author can hide Java Driver/Neo4j mapping bugs across `null`, temporal, spatial, list, or node/relationship values.

### 8.3. Neo4j Testcontainers Real Server

Example using `Neo4jContainer` and the real Driver, with a Community image for features supported by that edition:

```java
import org.junit.jupiter.api.Test;
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.testcontainers.containers.Neo4jContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Testcontainers
class Neo4jCypherIntegrationTest {
    @Container
    static final Neo4jContainer<?> neo4j =
        new Neo4jContainer<>("neo4j:5.26")
            .withAdminPassword("test-only-password");

    @Test
    void cypherValueIsBoundToParameter() {
        try (Driver driver = GraphDatabase.driver(
                neo4j.getBoltUrl(),
                AuthTokens.basic("neo4j", "test-only-password"))) {
            try (var session = driver.session()) {
                long count = session.executeWrite(tx -> {
                    tx.run("""
                        CREATE (:User {
                          tenantId: $tenantId,
                          uid: $uid
                        })
                        """, org.neo4j.driver.Values.parameters(
                            "tenantId", "t-7", "uid", "u-42"))
                        .consume();
                    return tx.run("""
                        MATCH (u:User {
                          tenantId: $tenantId, uid: $uid
                        })
                        RETURN count(u) AS n
                        """, org.neo4j.driver.Values.parameters(
                            "tenantId", "t-7", "uid", "u-42"))
                        .single().get("n").asLong();
                });
                assertEquals(1L, count);
            }
        }
    }
}
```

Ensure fixture isolation (unique UIDs, dedicated test databases, or cleanup) when suites run repeatedly or concurrently. Example image/versions are references only and do not verify compatibility or licensing. For Neo4j Enterprise features, use a valid edition/image with matching licenses/EULAs and adhere to usage terms.

### 8.4. `MERGE` Needs Testing Under Concurrent Writers

```text
Worker A: MERGE (u)-[:PLACED]->(o)
Worker B: MERGE (u)-[:PLACED]->(o)
```

Fake adjacency sets deduplicate edges automatically inside one process, letting tests pass even when real databases experience constraint races or transaction retries. Real Neo4j integration tests must create appropriate indexes/constraints, run concurrent transactions, observe lock/constraint handling, and verify final graph invariants.

**Do not assert only how many times repository `MERGE` was called**; assert the right relationships exist without duplicates or omissions after commits and retries.

### 8.5. Sessions and Transaction Retries

Neo4j Driver's managed transaction APIs retry per contract. If a retried callback triggers Redis or HTTP side effects outside the graph, a fake driver invoking the callback once never catches duplicated side effects. Tests can inject transient exceptions to verify orchestration, yet need **driver/cluster tests** to verify real error classification and failover behavior.

### 8.6. Causal Consistency and Routing Topologies

A single-node `Neo4jContainer` does not prove:

- `neo4j://` routing across multiple servers.
- Read replica lag.
- Proper bookmark propagation across sessions.
- Zero data loss across leader/follower switches and transaction retries.
- Managed cloud routing/networking/configuration behavior.

If the application requires **read-your-writes across sessions/replicas**, test against a real cluster using bookmarks and post-write reads rather than assuming an always-consistent fake graph.

### 8.7. CDC/Triggers Vary by Version and Edition

Neo4j CDC procedures/transaction logs and APOC triggers are different mechanisms. A single-node Neo4j Community container may **lack features** used in production. Test suites must transparently mark `SKIPPED_UNSUPPORTED_FEATURE` or run against the matching edition/staging rather than mocking procedure outputs and claiming CDC retention/replay was verified.

### 8.8. Representative Graph Data

To evaluate traversal performance:

- Build graphs with realistic degree distributions, communities, and isolated nodes.
- Include supernodes carrying high edge counts.
- Include multiple labels, relationship types, tenants, and rich properties.
- Run concurrent mutations, deletes, and reparenting.
- Inspect `PROFILE`/`EXPLAIN` against representative test datasets.

A uniform random 1,000-node graph may fail to expose worst-case fan-outs in production recommendation queries.

## 9. Contract Testing: Verifying Adapter Behavior Instead of Mock Details

### 9.1. A Repository Interface Alone Leaves Semantics Underspecified

Example:

```java
interface OrderRepository {
    Optional<Order> find(String tenantId, String orderId);
    SaveResult saveIfAbsent(Order order);
    boolean replaceIfRevision(Order order, long expectedRevision);
}
```

From the signature alone, you cannot tell:

- When absent, does it return `Optional.empty` or throw?
- Is `saveIfAbsent` atomic under concurrent calls?
- Does `replaceIfRevision` return false on not-found, stale revision, or technical error?
- Is a post-write timeout classified as `UNKNOWN`?
- Does `tenantId+orderId` have a real unique constraint?
- Does the Java object round-trip cleanly through serialization?

A **repository contract** specifies input/output, isolation, consistency, retry/idempotency, and error taxonomy—not just Java method signatures.

### 9.2. Running the Same Contract Suite Against Fakes and Real Adapters

An abstract test suite:

```java
abstract class OrderRepositoryContract {
    protected abstract OrderRepository repository();

    @org.junit.jupiter.api.Test
    void missingOrderReturnsEmpty() {
        var missing = repository().find("t-7", uniqueOrderId());
        org.junit.jupiter.api.Assertions.assertTrue(missing.isEmpty());
    }

    @org.junit.jupiter.api.Test
    void sameBusinessKeyCannotBeInsertedTwice() {
        Order first = sampleOrder(uniqueOrderId());
        SaveResult one = repository().saveIfAbsent(first);
        SaveResult two = repository().saveIfAbsent(first);
        org.junit.jupiter.api.Assertions.assertEquals(
            SaveResult.CREATED, one);
        org.junit.jupiter.api.Assertions.assertEquals(
            SaveResult.ALREADY_EXISTS, two);
    }

    // uniqueOrderId, sampleOrder, Order, SaveResult:
    // fixtures/domain types supplied by the application.
}
```

Run the suite against:

1. In-memory fake (fast feedback).
2. Real MongoDB adapter.
3. Any other adapter sharing an equivalent contract (accounting for eventual consistency).

If the fake passes while the real adapter fails, **either the fake lacks fidelity or the adapter has a bug**; investigate both. Never force Cassandra/Redis/Neo4j to satisfy an ACID contract the engine does not provide; contracts must match each datastore's capabilities.

### 9.3. Invariants Beat Interaction Counts

Anti-pattern:

```java
verify(repository, times(1)).save(order);
```

This may suit a unit test for service orchestration, yet never proves the Order persisted once in the source. Stronger business invariant test:

```text
Given same operation ID submitted concurrently N times,
then exactly one logical Order exists,
all valid retries observe compatible receipts,
no conflicting payload silently overwrites source,
and no duplicate audit/outbox effect is applied.
```

These assertions require real datastores/unique constraints, concurrent clients, and fault tests at exact transaction boundaries.

### 9.4. Never Mix Responsibilities Across Test Types

| Test | What to observe |
|---|---|
| Unit service | Branching, authorization, validation, retry policies |
| Repository contract | Mapping semantics and precondition behavior |
| Real DB integration | Syntax, serialization, indexes, schemas, basic transactions |
| Distributed fault test | Availability, consistency, failover, recovery |
| End-to-end workflow | Outbox, consumers, multi-store eventual convergence |
| Staging performance | Query plans, partition skew, throughput, saturation |
| Production canary | Deployment compatibility and live data/traffic |

Never use `@MockBean` or fakes to claim driver compatibility, schema migrations, or server features work. Conversely, never demand multi-node clusters to test simple business validation rules.

### 9.5. Contracts Can Include Convergence Wait Windows

For eventual read models:

```text
After Order authoritative commit,
Neo4j projection eventually contains relationship
within declared SLO, barring explicitly recorded DLQ/continuity gap.
```

Do not assert the graph holds the relationship **within the same millisecond** after MongoDB commits. Equally, do not slap `Thread.sleep(30_000)` on tests and treat every failure as "didn't wait long enough"; use bounded polling, event progress observability, and explicit deadlines.

## 10. Testcontainers in Java: Using Them Right and Knowing Their Limits

### 10.1. Why Testcontainers Usually Beats Fake DBs

Testcontainers spins up ephemeral environments running **real server binaries**, letting Java drivers speak genuine protocols over mapped ports with clean teardown. It helps:

- Catch serializer/query incompatibilities.
- Verify schemas, indexes, and DB-specific errors.
- Isolate datasets across suites with well-designed namespaces.
- Pin server image tags matching supported versions.
- Run identically locally and in CI wherever a container runtime exists.

Yet Testcontainers **does not automatically create multi-node topologies** merely by naming a container class, simulate managed cloud IAM, test production load, or replace staging rollouts.

### 10.2. Pin Versions and Driver/Server Compatibility

Never write:

```java
new GenericContainer<>("redis:latest")
```

in tests needing reproducibility. Mutable tags like `latest` silently shift test behavior over time without code changes. Pin tags + digests in supply-chain workflows alongside driver BOMs:

```text
Testcontainers version: pinned by build BOM
MongoDB image: pinned major/minor or digest
Redis image: pinned major/minor or digest
Cassandra image: pinned major/minor or digest
Neo4j image: pinned version + edition/license
Java runtime: pinned distribution/version
```

Even specific tags can be republished depending on registries; digests and artifact provenance strengthen reproducibility in high-assurance pipelines.

### 10.3. Class-Scoped Container Initialization

With JUnit Jupiter:

```java
@Testcontainers
class ExampleIntegrationTest {
    @Container
    static final GenericContainer<?> redis =
        new GenericContainer<>(
            DockerImageName.parse("redis:7.2"))
            .withExposedPorts(6379);
}
```

A `static` container lives across the test class, reducing startup overhead compared to per-method containers. However, static containers mean **state can bleed across methods**: every test needs unique key prefixes or reliable cleanup/isolation. Never rely on `@Test` execution order when CI runs concurrently.

### 10.4. Wait for Readiness, Not Fixed Sleeps

Anti-pattern:

```java
container.start();
Thread.sleep(20_000);
client.connect();
```

Fast machines waste time; slow machines still fail. Use proper wait/readiness strategies:

- Health endpoints / driver pings.
- Reliable post-startup log markers where suitable.
- Open port **plus** service-ready probe; an open port does not always mean the DB accepts transactions yet.
- Bounded timeouts with startup logs captured on failure.

Never equate "container process alive" with "database ready / cluster healthy." Cassandra can listen on its port before topology and schema metadata settle; MongoDB replica sets must finish initiation and primary election; Neo4j must ready Bolt and schemas.

### 10.5. Dynamic Connection Properties in Spring Boot Tests

Because Testcontainers maps random host ports, never hardcode `localhost:27017` or `6379`. Use `@DynamicPropertySource`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.MongoDBContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@SpringBootTest
@Testcontainers
class MongoSpringIntegrationTest {
    @Container
    static final MongoDBContainer mongo = new MongoDBContainer(
        DockerImageName.parse("mongo:7.0"));

    @DynamicPropertySource
    static void mongoProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.data.mongodb.uri",
            mongo::getReplicaSetUrl);
    }

    @Test
    void applicationContextConnectsToMongo() {
        // Assert repository/transaction behavior using injected beans.
    }
}
```

Select property keys matching your Spring Boot version. **Never let a test application context accidentally read a production URI** if dynamic properties fail to apply or profiles misconfigure. Add fail-fast guards verifying test host/container namespaces in integration suites.

### 10.6. Spring Boot 3.1+ Service Connections

Modern Spring Boot/Testcontainers releases support `@ServiceConnection` to auto-configure connection details. When using it, still verify:

- Connections target the **real test container**, not fallback production configs.
- Credentials, TLS, and driver mappings match expectations.
- Multiple containers/connections are distinguished cleanly.
- Container lifecycles align with Spring application context caching.

Service connections cut boilerplate; **they do not turn mocked servers into production topologies**.

### 10.7. Parallel Tests and Resource Exhaustion

Launching four images (MongoDB, Cassandra, Neo4j, Redis) repeatedly on one CI runner can trigger:

- OOM/CPU starvation and spurious timeouts.
- Port/namespace conflicts if ports are hardcoded.
- Container startup races.
- State leaks across methods sharing a DB.
- Docker Desktop/daemon networking glitches.
- Flaky runs whenever runners sit under load.

Group suites, cap parallelism, size memory/CPU budgets, and isolate namespaces. Never stretch test timeouts indefinitely to hide capacity bottlenecks.

### 10.8. Container Reuse Locally and in CI

Testcontainers reuse speeds up local runs, yet destroys isolation if state is not wiped. Never turn reuse on carelessly in CI where pull requests could cross-contaminate data. Pick an explicit policy:

```text
Local fast feedback: optional reuse with explicit reset policy.
CI PR integration: isolated containers and deterministic cleanup.
Release staging: persistent environment with migration/reconciliation.
```

If a test fails to repeat cleanly twice with identical inputs, fix fixture/state isolation before blaming the DB.

### 10.9. Container Runtimes Are a CI Dependency

Testcontainers requires a compatible container runtime. On runners lacking Docker/Podman sockets or permissions, integration suites fail **before testing the application**. Classify that as a **test infrastructure failure**, not a MongoDB/Redis/Cassandra/Neo4j bug; CI must report it clearly and never silently skip release-gate suites.

### 10.10. Container Logs and Error Diagnostics

On startup failure, collect server logs, exit codes, image digests, hostnames, port mappings, and redacted driver exceptions. Never print passwords or URIs containing secrets. If the container failed readiness, fix readiness/infra; if schema migration failed, fix the application; never dismiss all exit codes as "flaky."

## 11. Spring Boot, Slices, and Integration Boundaries

### 11.1. Choose Test Slices by Purpose

Test slices and auto-configuration boot only what is needed:

- `@DataMongoTest` tests Spring Data MongoDB mapping/repositories/queries in matching Spring Boot versions.
- Redis does not necessarily provide a standardized slice identical to `@DataMongoTest` across all Spring Boot setups; verify actual annotations/auto-config in your dependencies and pick a tailored context or `@SpringBootTest`.
- For Cassandra/Neo4j, pick verified test slices or context configurations matching your Spring Boot version rather than guessing annotation names.
- Use `@SpringBootTest` for cross-service/persistence integration when needed.

Never assume a slice test automatically provisions a real database server. It wires beans/repositories that still need a **real test datastore connection** or version-dependent embedded support. If a test uses fake repositories, label it a slice/mock test, never database integration.

### 11.2. Repository Tests Do Not Replace Controller/Security Tests

A MongoDB repository test proving:

```java
Filters.eq("tenantId", "t-7")
```

encodes and runs cleanly does not prove the HTTP controller always extracts `tenantId` from the authenticated principal. Keep controller/security integration tests for authorization, tenant isolation, query validation, error mapping, and response redaction.

### 11.3. Spring Transaction Boundaries

`@Transactional` on a Spring service does not conjure a transaction spanning MongoDB, Redis, Cassandra, and Neo4j. Tests with fake repositories can roll back every `Map` via one helper, yet production runs **multiple independent stores**. Use explicit MongoDB/Neo4j transaction managers within their supported scopes, outbox or sagas across stores, and end-to-end partial-failure tests.

### 11.4. Reactive Tests Must Subscribe

In:

```java
Mono<Order> publisher = service.saveOrder(order);
// Not subscribed: for a cold Publisher, the write may not have run at all.
```

Proper tests use `StepVerifier`/await and assert source state:

```java
import reactor.test.StepVerifier;

StepVerifier.create(service.saveOrder(order))
    .assertNext(saved ->
        org.junit.jupiter.api.Assertions.assertEquals(
            order.id(), saved.id()))
    .verifyComplete();
```

Yet **`verifyComplete` does not automatically prove transaction commit** if a reactive pipeline emits items before commit or external effects remain unfinished. Depending on contract, read back via an independent client/session after terminal completion to verify durable state, or use bounded convergence checks for eventual projections.

### 11.5. Do Not Abuse `block()` in Production Code for Easier Testing

Calling `Mono.block()` on a test thread for synchronous assertions may be fine, yet never use that as an excuse to turn non-blocking WebFlux services blocking on event loops. Test `boundedElastic`, driver resource lifecycles, backpressure, and cancellation in dedicated tests.

### 11.6. Test Slices May Wire Different Beans Than Production

Test profiles might swap `MongoTemplate` converters, disable authentication, switch Redis serializers, inject in-memory fakes, or bypass transaction managers. Any difference making assertions **unrepresentative of production** belongs in the parity manifest; prefer reusing production config while overriding only endpoints, credentials, and datasets.

### 11.7. "Tests Passed" Does Not Equal "Migrations Succeeded"

An integration test initializing schemas from scratch can pass while production upgrades over legacy schemas break. Run **migration tests** from prior schema/data snapshots, testing mixed old/new data, rolling compatibility, index builds, and rollback/recovery. Never wipe production databases like test fixtures.

## 12. Failure Injection: How Fake Errors Differ from Real Network Faults

### 12.1. Mocked Exceptions Do Not Equal Failover

A unit test can do:

```java
when(repository.save(any()))
    .thenThrow(new TransientStorageException("temporary"));
```

and confirm the app retries three times. That proves **only the retry branch in logic**, not whether:

- The driver actually classifies failover errors as transient.
- The first request even reached the server.
- The server committed before the client got the exception.
- Driver pooling/retryable writes already retried beneath application code.
- Primary elections alter read/write visibility.
- Backoff holds up under 1,000 contending requests.

Proving these requires controlled environment tests at the network/topology/driver layers.

### 12.2. Breakpoints Along the Request Timeline

```text
T0: client builds request.
T1: client queue/pool.
T2: socket sends bytes.
T3: server receives request.
T4: server executes.
T5: server commits/acknowledges persistence.
T6: server sends response.
T7: client receives response.
T8: Java classifier/domain returns result.
```

**Interrupting at T0/T1** leaves writes definitively unreceived by the server. **Interrupting between T4 and T7** can lose responses after writes already committed. A mock throwing at Java method entry mimics something near T0—it never reproduces unknown commit outcomes at T5/T6.

### 12.3. Fault Matrix by Boundary

| Fault | What test doubles can model | What requires real experiments |
|---|---|---|
| Service returns timeout | Retry decision | Socket state, unknown commit, driver classification |
| Connection refused | Error handling | Pool behavior, DNS/TLS, reconnect timing |
| Packet loss/delay | Canned errors | RTT, deadlines, partial responses, backlog |
| Primary election | Mock retry flag | MongoDB/Neo4j topology, read/write routing |
| Redis failover/reshard | Mock `MOVED` event | Cluster slot refresh, pending commands |
| Cassandra replica down | Mock unavailable error | CL/replica availability, coordinator behavior |
| Disk full/quota | Mock write error | Source writes, CDC raw pressure, partial persistence |
| Process kill after sink commit | Simulated exception | Committed external effect, lost ACK, replay |
| Partitioned broker | Mock consumer error | Backlog, offset/PEL, retention catch-up |
| Slow database | Artificial delay | Real resource saturation, pool waits, query plans |

### 12.4. Network Fault Tooling Should Not Be the Sole Test

Tools like **Toxiproxy**, network emulation/traffic control, or orchestrator faults inject latency, resets, and packet drops between client and database. They are great for verifying drivers, timeouts, retries, and circuit breakers, yet have limits:

- Network proxies may not mirror kernel/TLS/managed routing fully.
- A network reset does not automatically trigger leader elections.
- Killing a server process differs from power loss or disk corruption.
- Mocked clocks do not generate real replication lag.
- Single-client tests do not reflect multi-instance retry storms.

**Tie every fault to an explicit hypothesis** and know which layer it hits.

### 12.5. A Genuine Unknown-Commit Experiment

MongoDB/Neo4j or any acknowledged network write scenario:

1. Client sends a command with a stable `operationId`.
2. Server applies/commits per contract.
3. Deliberately drop the response before the client receives it.
4. Java observes an exception/timeout.
5. Classify `UNKNOWN_OUTCOME`; **never assume unapplied**.
6. Read the authoritative receipt/unique business key.
7. If committed, confirm zero duplicates were created.
8. Log initial outcome, resolution outcome, and metrics.

Unit tests can model T5 state, yet **never claim network/driver behavior is proven** without testing the real topology. Keep fault injection isolated from production traffic.

### 12.6. Never Retry Unboundedly in Fault Tests

If a test cuts the network for 20 seconds and workers retry forever, the suite hangs. Enforce:

- Overall test deadlines.
- Per-attempt timeouts.
- Maximum attempt / retry budgets.
- Bounded backoff/jitter.
- Cleanup in `finally`/teardown.
- Logs/metrics captured on failure.

When a mock fails continuously, retry policies must terminate deterministically; tests need not run for hours to prove "it keeps retrying."

### 12.7. Idempotency Is Mandatory for Retried Writes

Commands like:

```text
Redis INCR orderCount
Cassandra counter += 1
Neo4j CREATE new relationship with random ID
MongoDB INSERT with new random _id on each retry
```

multiply effects when ACKs drop. Tests must enforce stable operation IDs, deterministic keys/unique receipts, conditional writes, or idempotent state replacements. **A mock asserting `calls=1` never proves end-to-end exactly-once.**

### 12.8. Shutdown and Cancellation

When a container/app stops mid-processing:

- Are subscriptions/cursors closed and checkpointed cleanly?
- Are applied-but-unacked events replayed?
- Do Kafka/Redis Streams pending entries recover?
- Do MongoDB `ClientSession`s / Neo4j `Session`s leak?
- How does reactive `usingWhen` clean up on cancel/error?

Mock Publishers work with `StepVerifier` to verify cancellation logic, yet real driver tests are still needed to confirm resource lifecycles and server-side cursor cleanup.

## 13. Testing Time, TTL, and Eventual Consistency Without Fixed Sleeps

### 13.1. Deterministic Domain Clocks

A business rule:

```java
boolean isExpired(Instant expiresAt, Clock clock) {
    return !clock.instant().isBefore(expiresAt);
}
```

is cleanly tested with `Clock.fixed` or `Clock.offset`, needing no Redis. That is **good design**: domain logic stays decoupled from databases and unit tests stay deterministic. Yet it never replaces real Redis/Cassandra/MongoDB TTL tests.

### 13.2. Server Clocks and Background Maintenance

| Mechanism | Simulation limitation |
|---|---|
| Redis TTL | Key expiration and lazy/active cleanup differ from fake `Clock`s |
| Redis keyspace notifications | Not durable and not guaranteed at exact deadlines |
| MongoDB TTL indexes | TTL monitor runs periodically; deletion is eventual |
| Cassandra TTL/tombstones | Expired cells, read semantics, and compaction differ from Java schedulers |
| Neo4j CDC log retention | Transaction log lifecycle, not a business timer |
| Broker retention | Offset/history expiry depends on broker config and load |

Tests running a mock scheduler "at exact T" never prove the DB server deleted keys/records **at T**.

### 13.3. Bounded Eventual Assertions

Instead of:

```java
Thread.sleep(5000);
assertTrue(redis.get(key) == null);
```

use polling utilities like Awaitility (configured as a test dependency):

```java
import static org.awaitility.Awaitility.await;
import java.time.Duration;

await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(100))
    .until(() -> redis.sync().get(key) == null);
```

Here `redis` is a fixture-managed connection. **The wait window is a test budget**, not a default Redis SLA. Eventual assertions must enforce timeouts, diagnostics, and side-effect-free predicates. Avoid polling too aggressively and overloading the DB or skewing timing.

### 13.4. "Eventually True" Can Also Be a Weak Assertion

Suppose a Neo4j projection briefly holds the right relationship before a stale event overwrites state. `until(() -> edgeExists())` can pass even though data later corrupts. Also:

- Wait for the required watermark/source revision.
- Assert final revision and tombstone/invariant state.
- Check stable state after events apply.
- Inject out-of-order/duplicate events to confirm zero resurrection.

Do not wait merely for "a record appeared" while ignoring "right version preserved across replays."

### 13.5. Never Infer Ordering from Wall Clocks

An integration test doing:

```text
T1 write A
T2 write B
Assert A always has smaller timestamp than B
```

can fail or pass spuriously under skewed client/server clocks, coarse timestamp precision, or concurrent writes. Rely on **business revisions/sequences** and source-supplied commit positions/offsets when ordering matters. Understand the exact scope and semantics of Cassandra timestamps, MongoDB change tokens, and Redis Stream IDs.

### 13.6. Using Virtual Time for Its Intended Purpose

Reactor's `StepVerifier.withVirtualTime` shines for delay/retry/backoff operators inside **Java scheduler-controlled logic**, verifying retry policies without sleeping in real time.

```java
StepVerifier.withVirtualTime(() ->
    Mono.error(new TransientFailure())
        .retryWhen(
            Retry.fixedDelay(2, Duration.ofSeconds(5))))
    .thenAwait(Duration.ofSeconds(10))
    .expectError(TransientFailure.class)
    .verify();
```

Imports/types must be declared in your test fixture; this assumes cold publishers and virtual-time-controllable schedulers. When real drivers rely on **server-side timeouts or network clocks**, Java virtual time cannot make MongoDB/Redis/Cassandra/Neo4j run 10 seconds faster via `thenAwait`.

### 13.7. Timeouts Span Multiple Layers

```text
HTTP request deadline
  -> service timeout
     -> driver server selection/pool/acquire timeout
        -> network socket timeout
           -> database query/transaction timeout
```

A mocked `Mono.delay` tests HTTP fallback timeouts, not driver pool waits or server failover. When testing timeouts, record **where delay was injected**, which deadline fired first, final exception class, and write-outcome certainty.

## 14. Test Data: Schemas, Distributions, and Privacy

### 14.1. Fixtures Should Not Be Too Clean

Production NoSQL stores hold:

- Optional/missing fields; null vs. absent.
- Multiple schema versions from rolling deployments.
- Unicode, emojis, quotes, special characters.
- Large payloads, nested documents/maps/lists.
- Rows with TTL/tombstones and historical events.
- High-cardinality tenant IDs, hot accounts, and skew.
- Dangling graph relationships / late events in eventual projections.
- Inconsistent/stale caches after failover.

Tests seeding only uniform, fully populated JSON documents fail to verify consumers handle multi-version data.

### 14.2. "Small Yet Sharp" Datasets

Quality fixtures include sharp edge cases:

| Store | Edge cases |
|---|---|
| MongoDB | Absent vs. null fields, BSON `Decimal128`, `ObjectId`/String IDs, array/nested queries, duplicate unique keys |
| Redis | Nil, expired, wrong type, high-cardinality keys, same tenant/id encoded differently |
| Cassandra | Wide partitions, TTL, tombstones, LWT conflicts, differing clustering order, empty pages |
| Neo4j | Orphan nodes, zero relationships, duplicate business key attempts, supernodes, cycles |

For performance testing, sharp fixtures still need **statistically representative distributions** rather than a handful of unit records.

### 14.3. Anonymization Is More Than Swapping Usernames

When pulling production snapshots for staging/performance:

- Obtain privacy/data-governance approvals.
- Strip/pseudonymize PII, secrets, tokens, addresses, and payment data.
- Preserve critical **distributional properties**: cardinality, skew, sizes, null ratios.
- Prevent reversible hashes or join keys from enabling re-identification.
- Govern retention, access controls, and backups of test data.

Data "anonymized" by replacing names with `User1` while keeping real emails, phones, or addresses remains **unsafe**.

### 14.4. Seeded and Schema-Versioned Test Data Generation

```text
dataset_id: orders-skewed-v3
random_seed: 424242
schema_versions: v1,v2,v3
tenants: 1,000
hot_tenant_percent: 2
null_status_ratio: configurable
deleted_events_ratio: configurable
payload_size_distribution: documented
```

This is an illustrative manifest. Fixed seeds aid reproduction, though in distributed tests **network scheduling and leader elections remain non-deterministic**; also log run IDs, image/config versions, and fault timings.

### 14.5. Migrations Against Legacy Data

Never test only "fresh installs":

1. Initialize the prior schema version.
2. Load legacy datasets containing optional/missing fields.
3. Run migrations, index builds, and backfills.
4. Run both old and new app versions during rollout (if deploying via rolling upgrades).
5. Execute live writes during migration.
6. Verify compatibility, readback, and rollback behavior.
7. Measure migration locks, CPU, disk, and latency.

Mock repositories never catch errors from index builds, collection validators, Cassandra schema agreement, Neo4j constraints, or Redis serializer key migrations.

### 14.6. Cleanup Must Be Safe

Inside ephemeral test containers, wiping test schemas/databases is fine. In shared staging or cloud environments, never run `FLUSHALL`, `DROP KEYSPACE`, or `DROP DATABASE` without strict identity/scope verification. Use dedicated namespaces/test-run IDs, least-privilege credentials, and target checks before cleanup; keep cleanup idempotent and audited when deleting data.

### 14.7. Do Not Equate Dataset Consistency with Cluster Consistency

A snapshot captured in a consistent state does not prove reads stay consistent under lagging replicas or concurrent writes. Dataset properties and runtime consistency are two orthogonal dimensions; test both where required.

## 15. Security Parity: Local Tests Must Not Drop Auth and Authorization Checks

### 15.1. An Unauthenticated Local Container Is a Different Environment

Many tests connect to:

```text
mongodb://localhost:27017
redis://localhost:6379
cassandra without authentication
bolt://localhost:7687 with test password
```

whereas production enforces:

- TLS/mTLS, CAs, and hostname verification.
- MongoDB users/roles, SCRAM/x.509, or managed identities.
- Redis ACL/key-pattern restrictions, user/password, TLS, and managed policies.
- Cassandra auth/role permissions and encryption.
- Neo4j database/graph privileges and managed cloud network routing.
- Secret rotation, network policies, firewalls, and private endpoints.

A unit fake or wide-open container **never proves** the app uses proper permissions or can connect in production.

### 15.2. Separate Behavioral Tests from Security Configuration Tests

| Test | Environment required |
|---|---|
| Service refuses cross-tenant Order reads | Unit + repository/HTTP integration |
| Read-only MongoDB user blocked from updates | Real MongoDB with matching role |
| Redis ACL blocks `FLUSH`/`CONFIG` | Real Redis with ACL config |
| Cassandra role lacks DDL rights | Real Cassandra with auth enabled |
| Neo4j blocks admin procedures | Neo4j with right edition/roles |
| Service connects over CA-validated TLS | Environment with real certs/hostnames |
| Secret rotation while app runs | Staging / controlled environment |
| Network policy / private endpoints | Deployment-like infrastructure |

A mocked authorization service checks a `403` branch, yet proves nothing about least-privilege DB credentials.

### 15.3. Never Put Production Secrets into Unit Tests

Use short-lived test credentials in isolated environments. Never hardcode production URIs or passwords into:

- Repository source code.
- Java test annotations.
- CI logs.
- Docker image layers.
- Snapshot fixtures or generated reports.

Example credentials like `test-only-password` belong strictly in isolated test setups. Production credential rotation needs dedicated runbooks and observability rather than testing with real passwords in CI.

### 15.4. Negative Permission Tests Are Essential

Do not assert only that app credentials **can read**. Also assert:

```text
Reader cannot DROP collections/keyspaces.
Reader cannot write unauthorized tables/graphs.
Redis app role cannot FLUSHALL or CONFIG.
CDC reader cannot modify unrelated business data.
Tenant scoped API cannot fetch other tenant data.
```

Security contracts execute across both application and datastore layers. In multi-tenant shared collections, DB roles may not isolate individual tenants; enforce query-level tenant guards, cross-tenant tests, and output redaction.

### 15.5. A DB-Context Test Can Bypass the Security Layer

If a Spring integration test calls the repository directly without passing through HTTP auth filters, it cannot verify the controller derives `tenantId` from the authenticated principal rather than the request body. Combine:

1. Repository tests for typed queries and serialization.
2. HTTP/controller security tests for claims and permissions.
3. End-to-end tests using configured test service accounts.
4. Authorization regression checks when read models/caches are stale.

Never advertise tests that mock auth as always-true as proof of tenant isolation.

### 15.6. Audits and Test Artifacts Can Leak Data Too

On incidents, tests and logs might dump:

```text
MongoDB fullDocument with personal data
Redis key containing user email
Cassandra row with token
Neo4j property map with address
Connection URI with password
```

Audit log redaction, CI artifact retention, access permissions, and trace sampling. Whenever staging holds production-like data, enforce full sensitive-data governance rather than treating "just testing" as an exception.

## 16. Performance Testing: Small Environments Answer the Wrong Questions

### 16.1. Low Latency on One Container Is Not a Production SLO

Locally:

```text
Java application -> 127.0.0.1 -> Redis/MongoDB container
Very low RTT from co-location
CPU, disk, network shared on one host
```

Production looks like:

```text
Java pods -> service mesh / NAT / TLS
          -> AZ/VPC hop
          -> sharded/replicated managed datastore
          -> storage/network queues
```

Latency, retry pressure, GC, pool waits, and timeout risks all differ. Never turn local `GET p99=2ms` into a production p99 commitment.

### 16.2. Benchmarks Must Measure the Right Units

| Metric | Unit | Pitfall |
|---|---|---|
| Throughput | logical ops/s vs. driver attempts/s | Retries inflate attempts above requests |
| Latency | p50/p95/p99 per operation type | Never blend point reads with graph traversals |
| Error rates | terminal technical failures vs. attempt failures | Never mix with business rejections |
| Queue/pool | active, pending, connection acquisition time | DB may sit idle while client pool starves |
| Resources | CPU, RSS/heap, disk IO, network | Container host CPU contention |
| Data | cardinality, partition size, graph degree | Tiny datasets hide scans/hotspots |
| Consistency | chosen read/write CL/concern | Lowering consistency makes benchmarks greener by changing semantics |

### 16.3. Workload Shape Matters More Than Raw Request Count

Two workloads at 10,000 requests/s can behave totally differently:

```text
Workload A:
  95% Redis GET hot keys
   5% MongoDB indexed findOne

Workload B:
  40% MongoDB aggregation
  30% Cassandra wide partition range
  20% Neo4j multi-hop traversal
  10% Redis Stream consumer work
```

There is no reason to expect matching throughput or latency. Test data distributions, read/write mixes, transaction durations, payload sizes, cache warmth, TTL/eviction, and concurrency must match real workloads.

### 16.4. Redis Hit Ratios Can Mask Source Load

A fake cache hitting 100% keeps traffic off MongoDB. In production, when Redis fails over or caches start cold, most reads hit MongoDB. Benchmark:

- Warm caches and cold caches.
- 50% and 10% hit-rate scenarios.
- Redis unavailability and fallback.
- Thundering herds and cache stampedes.
- Source admission control and rate limiting.

Never load test only a hot cache and claim the entire system sustains that QPS.

### 16.5. Cassandra Hot Partitions and Coordinator Distribution

Uniform keys spread load evenly across coordinators, whereas production often sends heavy reads/writes to one partition. Model:

- Long-tail partition size distributions.
- Small vs. wide partitions.
- TTL/delete/tombstone ratios.
- LWT contention.
- Per-operation consistency levels.
- Multi-DC latency and degraded replicas.

Never build a fake "3 replicas" `Map` and claim query p99 represents real Paxos/LWT behavior.

### 16.6. MongoDB Query Planner and Index Selectivity

An unindexed query runs fast on 1,000 documents. Tests should:

- Include indexes and representative data skew.
- Inspect `explain`, keys/docs examined, and real latency.
- Measure compound indexes, collations, and sorts.
- Exercise deletes/updates creating fragmentation.
- Measure long-running cursor/aggregation memory.
- Evaluate latency cost of read/write concerns.

Never substitute `assertEquals(10, result.size())` for query performance evidence.

### 16.7. Neo4j Graph Supernodes and Path Explosions

Uniform random graphs hide hot users with millions of edges. Performance tests need:

- Representative degree distributions.
- Traversal depths and relationship type filters.
- Result count caps and timeouts.
- Query plans and `PROFILE`.
- Transaction contention updating shared nodes.
- Cluster routing and read replica behavior where used.

Never claim "graph queries always take 15ms" from a toy graph.

### 16.8. Sizing and Throttling

An 8 GB RAM CI runner running Testcontainers makes Cassandra start slowly, yet poorly models a 64 GB managed Cassandra tier. Conversely, a fast local dev NVMe SSD hides disk IO throttling. Benchmarks must record:

```text
CPU limit, memory limit, storage type/IOPS,
network latency/bandwidth, node count,
replication factor, index count, dataset size,
JVM heap/GC, connection pool, test generator location.
```

Benchmark results **lacking an environment manifest** are irreproducible and untrustworthy.

### 16.9. Load Tests Must Never Harm Production

Never run destructive load/failover tests in production without formal approvals, isolation, rollback, and blast-radius controls. Use staging or controlled canaries. Shadow traffic must strip writes or isolate side effects—never charge real payments, place real orders, or send real emails during benchmarks.

## 17. Cross-Store Eventual Consistency: Synchronous Fakes Create Illusions

### 17.1. Single-Threaded Tests Hide Dual-Write Failures

Anti-pattern:

```java
orderRepository.save(order);
cache.put(order.id(), order.summary());
graph.addRelationship(order.customerId(), order.id());
assertEquals("CREATED", cache.get(order.id()).status());
```

This checks only a **happy-path sequential flow**, proving nothing when the process crashes between MongoDB commit and Redis/Neo4j writes, or when the broker goes down.

### 17.2. Outbox Integration Flow

```mermaid
flowchart LR
    A[MongoDB transaction] --> B[(Order + Outbox)]
    B --> C[Outbox relay / Change Stream]
    C --> D[Broker / Redis Stream]
    D --> E[Java consumers]
    E --> F[(Redis cache)]
    E --> G[(Neo4j graph)]
    E --> H[(Cassandra audit)]
    E --> I[Checkpoint / receipts]
```

Tests must verify:

1. Order + Outbox commit together in the source transaction and roll back together.
2. Relay can stop/restart before or after broker ACK.
3. Consumers handle duplicate and out-of-order events.
4. Sinks apply idempotently by `eventId`/revision.
5. Checkpoints advance only after apply or durable alternate recovery.
6. When history expires past retention, the system does not silently watch from now.
7. Source-to-sink lag and repair are measured.

An in-memory pub/sub fake typically delivers events synchronously with no disconnects or retention limits, **easily making an entire pipeline look falsely atomic**.

### 17.3. Failure Matrix

| Failure point | Expected outcome |
|---|---|
| Before source commit | Zero committed Orders or events |
| After source commit, before relay | Outbox remains for post-restart relay |
| After broker ACK, before outbox marked sent | Duplicate publish possible; sink deduplicates |
| After sink commit, before `XACK`/offset | Valid redelivery; effect not doubled |
| CDC token expired / stream trimmed | Continuity gap detected and rebuilt/reconciled |
| Snapshot vs. late Delete | Tombstone/revision blocks resurrection |
| Neo4j projection unavailable | Source success stands; lag/DLQ metrics rise |
| Redis cache unavailable | Fallback/degraded path per contract |
| Cassandra audit temporarily down | Retries/queues drop zero events |
| Shutdown mid-batch | Applied vs. pending items cleanly distinguished |

### 17.4. Successful Read Does Not Mean Up-to-Date Projection

Suppose MongoDB's authoritative Order is at revision 21 while Neo4j sits at revision 19. Querying Neo4j still returns `SUCCESS` at the driver layer, yet business-wise it is a **stale projection**. Assert **revisions or watermarks**—not HTTP 200 alone—separating technical availability from data correctness.

### 17.5. Snapshot + Catch-Up Tests

When building a new search or graph projection:

```text
T0 start CDC capture
T1 start snapshot scan
T2 source update/delete
T3 apply CDC changes
T4 snapshot writer finishes a stale row
T5 catch up and verify target source revision/tombstone
```

Tests should actively trigger the T3/T4 race, verifying version guards and tombstones. A fake snapshot reading an entire `Map` at one instant never models multi-hour production scans.

### 17.6. Do Not Use "Eventually" to Hide Missing Events

If a projection fails to reach the target revision by timeout, fail reporting:

- Source revision and timestamp.
- Last applied revision/checkpoint.
- Pending/DLQ counts.
- Sink error classes.
- Retention horizon.
- Active injected fault conditions.

Never write `await().forever()` or keep stretching waits to minutes after every flake without investigating.

### 17.7. Sagas/External Services Differ from Local Outbox Transactions

When workflows call payment providers or external APIs, a fake HTTP server can return canned success/decline/timeout outcomes to test the state machine. Still, run contract tests against provider sandboxes and fault tests for idempotency/unknown charge outcomes; never assume mocking `charge() returns 200` proves customers are never double-charged on retries.

## 18. Environment Parity: Identify Differences Before Interpreting Results

### 18.1. Build a Manifest Instead of Saying "Staging Is Like Production"

Minimal manifest across all stores:

```yaml
environment: preprod
application:
  java: "17"
  driver_bom: "version pinned in build"
  deployment_mode: "kubernetes"
mongo:
  server_version: "pinned"
  topology: "replica-set-or-sharded-as-tested"
  read_write_concern: "explicit policy"
redis:
  server_version: "pinned"
  mode: "standalone-or-cluster"
  persistence: "AOF/RDB configuration"
cassandra:
  server_version: "pinned"
  nodes_and_datacenters: "as tested"
  replication_and_cl: "explicit per operation"
neo4j:
  server_version_and_edition: "pinned"
  mode: "single-or-cluster"
  routing_and_features: "explicit"
security:
  tls_and_roles: "explicitly reviewed"
workload:
  dataset_id: "orders-skewed-v3"
  concurrency_and_rate: "documented"
```

This is a **manifest template**, not a declarative production config. Replace placeholders with real values when recording test evidence; never write `"as tested"` to report `PASS` without recording exact topology, versions, and settings.

### 18.2. Comparing Parity on High-Risk Features

| Feature | Local/CI | Staging | Production | Requirement |
|---|---|---|---|---|
| MongoDB multi-document transactions | One-node RS test | Matching concern/topology | Replica/sharded | Verify rollback + unknown commit |
| MongoDB Change Streams | Basic change events | Resume/failover/retention | Production oplog | Test continuity |
| Redis `SET NX`/TTL | Single node | Cluster/ACL | Cluster | Test atomicity/expiry and slots |
| Redis Stream consumer groups | Group + PEL | Multi-worker failover | Multiple consumers | Test replay/ack |
| Cassandra LWT | Basic one-node semantics | Multi-replica RF/CL | Multi-DC | Test contention/availability |
| Cassandra CDC | May be disabled | Connector + broker | Full pipeline | Test disk/lag/resume |
| Neo4j `MERGE` | Single instance | Constraints+routing | Graph cluster | Test concurrency/read-your-writes |
| Neo4j CDC | Possibly unavailable | Correct edition | Feature-enabled | Test API/retention |
| TLS/ACLs | May be off | Production-like | Required | Negative permission tests |
| Data scale | Small fixture | Skewed representative | Real | Load/plan extrapolation with caveats |

If a production feature is unrepresented in staging, never mark it "tested." Record the **coverage gap**, owner, risk acceptance, and planned mitigation.

### 18.3. Configuration Drift Causes Silent Failures

Common drift examples:

- Index exists in test yet was never migrated to production.
- Local Java driver connection pools are larger than production limits.
- Staging Redis disables eviction while production enables `allkeys-lru`.
- Cassandra keyspace `RF=1` in test, `RF=3` in production.
- Local Neo4j uses single-node `bolt://`, production uses routed `neo4j://`.
- Differing MongoDB read preferences.
- Staging CDC log retention lasts longer than production because write rates are lower.
- Dev credentials run as admin while production app roles lack needed permissions.

Automate drift checks across safely collectable settings alongside manual reviews of managed-service limitations.

### 18.4. Identical Environments Still Drift Over Time

Tests passing on a healthy database do not prove behavior during:

- Rolling cluster upgrades.
- Replica compaction or repair.
- Cold cache restarts.
- Incomplete index builds or migrations.
- Network jitter and application autoscaling.
- Active secret/credential rotation.
- CDC backlogs nearing retention limits.

Include **lifecycle scenarios** in release tests rather than just "service started and `SELECT 1`."

### 18.5. Managed API Version Parity

Managed or API-compatible database services may not implement every feature of the open-source engine. For example, a Cassandra-compatible API may support a CQL subset, a Redis-compatible service may restrict commands/scripts, or a managed graph edition may toggle different feature flags. **A compatible protocol name never guarantees identical semantic or operational guarantees.**

Test supported commands, auth, routing, consistency, and throttling on the exact provider and tier used rather than mechanically extrapolating self-hosted Testcontainers results.

## 19. CI/CD and Release Gates: Turning Test Scope into Transparent Evidence

### 19.1. Suitable Pipeline Structure

```mermaid
flowchart TD
    A[Commit / Pull request] --> B[Unit + contract fake tests]
    B --> C[Real DB Testcontainers integration]
    C --> D[Security/schema/migration tests]
    D --> E[Scheduled topology + fault suite]
    E --> F[Staging load and E2E]
    F --> G[Go/no-go risk review]
    G --> H[Canary rollout]
    H --> I[Production SLO/data correctness monitoring]
    I --> J[Promote / rollback]
```

Not every PR needs a multi-region cluster run, yet changes touching transactions, retries, persistence, schemas, drivers, or topologies should trigger matching suites. Release gates must clarify which suites are mandatory vs. scheduled and the consequences of skipping them.

### 19.2. Tiering Test Execution Time

| Tier | Trigger | Contents |
|---|---|---|
| Fast checks | Every commit/PR | Domain invariants, mapping logic, validators |
| DB integration | PRs touching persistence modules | Real server CRUD/query/schema/transactions |
| Contract compatibility | Version/driver/schema changes | Old/new schemas, codec/driver matrix |
| Failure suites | Nightly / on change | Network faults, retries, restarts, pending recovery |
| Topology suites | Pre-release / infra change | Multi-node, replica loss, routing, CL |
| Performance suite | Release / staging | Data skew, load, p95/p99, resources |
| Canary verification | Production rollout | Dependency health, SLOs, correctness |

Adjust by risk: strict-correctness systems (payments/audits/security) may require fault/transaction suites as PR gates, while smaller systems calibrate coverage via transparent risk acceptance.

### 19.3. Never Silently Skip Critical Integration Suites

A CI runner lacking a container runtime might mark Testcontainers tests `"skipped"` under custom assumptions, leaving the pipeline green. For release gates:

```text
Required suite unavailable -> BLOCKED/INFRA_FAILURE,
not PASS with zero tests executed.
```

Record test counts, skip reasons, server image versions, and report artifacts. A suite running zero tests is never evidence of readiness.

### 19.4. Test Reliability Is Not Retrying Until Green

If a test fails intermittently, rerunning three times and keeping only the passing run hides real races. Instead:

1. Track failure rates and patterns by seed and run ID.
2. Collect logs, traces, topology states, and fault timings.
3. Separate environmental flakiness from non-deterministic product bugs.
4. Quarantine only with an owner, deadline, and compensating coverage.
5. Forbid infinite retries or deleting critical assertions.

A race between MongoDB save and Redis invalidation might appear 1 in 100 runs; **flaky tests signal investigations**, not merely "unstable CI."

### 19.5. Version Compatibility Matrix

Applications may need compatibility across:

```text
MongoDB server V_current / V_previous
Redis server supported versions
Cassandra driver + server supported combinations
Neo4j server + Java driver/edition matrix
Spring Boot and Spring Data BOM
Java runtime version
```

Do not blindly cross-multiply every permutation; select a **risk-based supported matrix** and pin it. On driver upgrades, run migration/schema contract tests upfront rather than assuming minor bumps leave codecs/errors intact.

### 19.6. Schema Migrations Are a Dedicated Release Gate

Changes to:

- MongoDB unique/TTL/partial indexes or validators.
- Redis serialization or key namespaces.
- Cassandra keyspaces/tables/indexes/UDTs.
- Neo4j uniqueness constraints, labels, or relationship schemas.

can pass all unit tests yet break against legacy production data. Test:

1. Old version holding live data.
2. Migration applied to representative snapshots/test data.
3. Old + new services coexisting during rolling deployment.
4. Backfill/reindex and error recovery.
5. Rollback vs. forward-only migration strategies.

Never treat `drop-and-recreate` schema tests as proof of zero-downtime upgrades.

### 19.7. Canaries Do Not Replace Rollback Planning

Canaries take a slice of traffic and monitor:

- Terminal technical failures vs. driver attempt failures.
- Retry/timeout/pool saturation.
- Business conflicts and duplicate receipts.
- Projection lag, DLQ, and outbox backlog.
- Version conflicts, stale reads, and data drift.
- p95/p99 latency and resource saturation.

When signals breach guardrails, roll back / shift traffic **and assess already-written data**. Rolling back code never automatically undoes committed MongoDB/Cassandra/Neo4j writes or Redis cache mutations.

### 19.8. Production Smoke Tests Must Be Safe

Canary/production probes may:

- Read a designated test tenant/resource.
- Write inside an isolated namespace with controlled TTL/cleanup where authorized.
- Verify permissions and driver connectivity.
- Inspect outbox lag and read-model watermarks.

Never invoke destructive commands (`FLUSHALL`, `DROP KEYSPACE`, `DROP DATABASE`) or trigger real payments/emails. Enforce tenant/scope boundaries and review blast radius before enabling probes.

## 20. Interpreting Test Failures: Classify Instead of Blaming the Database

### 20.1. Four Primary Failure Classes

| Category | Example | Action |
|---|---|---|
| **Product bug** | Broken BSON mapping, missing tenant guard, non-idempotent | Fix code/contract |
| **Fake/model gap** | Mock returns success where real DB rejects duplicate | Fix fake or raise test tier |
| **Test infrastructure fault** | Docker daemon down, runner disk full, port closed | Fix CI env/readiness |
| **Deployment/env mismatch** | Prod Redis Cluster vs. CI standalone; TLS/roles differ | Shrink drift / expand topology coverage |

Real failures often compound: an overloaded CI runner triggers a genuine timeout that exposes a missing deadline in the app's retry policy; a test infra issue can surface a product bug. Never classify failures solely because the message contains `"timeout"`.

### 20.2. When Fakes Pass Yet Real DBs Fail

Checklist:

1. Which query/command semantics did the fake omit?
2. Do codecs/serialization match exact types?
3. Does the server version/edition support the feature?
4. Do schemas, indexes, and constraints match?
5. Do transaction scopes or consistency levels differ?
6. Were validation, auth, or tenant contexts mocked away?
7. Did network, deadlines, or pooling enter the picture?
8. Is the failure deterministic or concurrency-driven?

Never assume "the real DB is too picky, let's skip the test." Real-engine failures carry high signal once test setup matches the contract.

### 20.3. When Single-Node Passes Yet Staging Fails

Investigate:

- Replica set/cluster topology and routing.
- Authentication, TLS, ACLs, and roles.
- Load, data skew, and connection pools.
- Version, FCV, and feature flags.
- CDC/log retention and connectors.
- Read/write consistency options.
- Deployment env vars, secrets, and network policies.
- Migration and index build states.

Merely raising timeouts hides root causes; collect config parity manifests and server-side evidence.

### 20.4. When Staging Passes Yet Production Fails

Common gaps:

- Unsimulated traffic peaks and tenant skew.
- Multi-year datasets altering index selectivity.
- Real network latency and cross-AZ faults.
- Managed service quotas and rate limits.
- Secret rotation and rolling upgrades.
- Hot partitions and supernodes.
- Shrinking oplog/CDC retention under high write rates.

Update staging parity, add regression tests, and ensure rollbacks include data reconciliation.

### 20.5. Never Lower Expectations to Match Broken Behavior

If a test fails because Redis Pub/Sub drops events while a subscriber is offline, never rewrite the assertion to "any message may be dropped" if the business requires **never losing `OrderPaid`**. The defect lies in mechanism choice: switch to an outbox, durable stream, or broker. Tests do not merely rubber-stamp existing code; they defend **the approved business contract**.

### 20.6. Error Taxonomy Speeds Triage

A useful report:

```json
{
  "suite": "redis-stream-recovery",
  "environment": "staging-cluster",
  "testCase": "reclaim-after-consumer-crash",
  "expected": "one idempotent sink effect",
  "observed": "duplicate sink effect",
  "failureCategory": "PRODUCT_BUG",
  "serverVersion": "from manifest",
  "traceReference": "redacted",
  "reproductionSeed": 424242
}
```

Never log raw keys, payment IDs, or secrets. Failure reports must record the test oracle and evidence rather than just a driver stack trace.

## 21. Assumptions and Anti-Patterns Breeding "False Confidence"

### 21.1. Misconceptions About Test Doubles

| False assumption | Why it is wrong | Right approach |
|---|---|---|
| "Mocks passed so MongoDB writes will work" | Mocks do not encode BSON or execute schemas | Real DB integration tests |
| "Fake `Map` is concurrent so transactions work" | `ConcurrentHashMap` lacks multi-document atomicity | Real-engine transaction/constraint tests |
| "One local Redis container equals Redis Cluster" | Lacks hash-slot routing and failover | Multi-node cluster tests |
| "Single-node Cassandra tests `QUORUM`" | `RF=1` has zero replica divergence | Multi-node RF/CL tests |
| "Neo4j Community covers all Enterprise features" | Editions and versions differ | Test matching edition/staging |
| "Embedded servers match production accurately" | Builds, configs, and topologies differ | Verify engine, version, and features |
| "All fake errors match real driver errors" | Typed exceptions and error labels/metadata differ | Adapter integration/fault tests |
| "Testcontainers automatically tests security/TLS" | Default images often run without auth | Explicitly configured security tests |
| "Using `:latest` keeps tests up to date" | Uncontrolled behavioral drift | Pin images and BOMs |
| "Localhost tests prove production p99 latency" | Networks, topologies, and data differ | Representative load/staging |
| "One document tests query performance" | Zero selectivity, size, or planner pressure | Representative datasets |
| "Docker containers replace managed cloud APIs" | Quotas, control planes, and feature flags differ | Staging/cloud compatibility |

### 21.2. Misconceptions About Data Correctness

| False assumption | Risk | Required evidence |
|---|---|---|
| "`save()` returned true so it committed" | Outer transaction uncommitted or ACK lost | Readback + transaction boundary |
| "Timeout means the write never applied" | Duplicate writes/payments on retry | Unknown outcome / receipt tests |
| "CQL `INSERT` equals SQL unique insert" | Misunderstands Cassandra upsert semantics | Real CQL/LWT tests |
| "LWT `false` means Cassandra failed" | Business conflicts paged as outages | `wasApplied()` tests |
| "Redis `GET` nil means cache server failed" | False alerts and broken fallbacks | Real Redis nil vs. timeout |
| "Redis expired event fires at exact TTL" | Flaky tests, broken business timers | Eventual expiry semantics |
| "Neo4j `MERGE` always creates a new edge" | Replays/no-ops treated as failures | Graph invariant tests |
| "MongoDB `modified=0` means error" | Valid no-ops get retried | Match/modified contract tests |
| "`XACK` means effect processed once" | Crash after sink commit causes duplicates | Pending/reclaim + idempotency |
| "Sequential source/cache/graph writes are atomic" | Dual-write failures | End-to-end outbox/sagas |
| "Snapshot finished means projection is current" | Dropped changes during backfill | Capture→snapshot→catch-up |
| "Change Streams hold history forever" | Token expiry and rebuilds | Retention/continuity tests |
| "No exception means clean data" | Stale overwrites, missing edges | Reconciliation/revision tests |

### 21.3. Misconceptions About Test Frameworks and CI

| False assumption | Why it is dangerous | Best practice |
|---|---|---|
| "Container port open means DB ready" | Startup races / flaky suites | Health/readiness strategies |
| "Sleep 30s fixes every flake" | Never solves races or state | Bounded polling and diagnostics |
| "Skipped tests still pass release gates" | Zero evidence | Fail-closed CI gates |
| "Retry tests until green" | Masks non-deterministic product bugs | Root-cause / flake tracking |
| "Container reuse does not hurt isolation" | Cross-test data leaks | Per-test namespaces/cleanup |
| "`@SpringBootTest` always wires production beans" | Profiles/mocks/auto-config can diverge | Verify context and connections |
| "Creating a reactive Publisher runs the write" | Cold Publishers await subscription | `StepVerifier`/proper subscription |
| "`doOnNext` means committed" | Transactions can fail after emission | Observe terminal commit |
| "Passing on dev laptop suffices for release" | CI topologies/resources differ | Tiered pipelines |
| "Fresh-DB migrations passing cover legacy DBs" | Legacy schemas/versions ignored | Upgrade/mixed-schema tests |
| "Fake test data needs no privacy policy" | Snapshots/CI logs can still leak PII | Sanitization/ACLs/retention |
| "Canary code rollback undoes bad writes" | Committed writes persist | Reconciliation/compensation |

### 21.4. Code-Review Signals of Low-Fidelity Tests

When reviewing persistence PRs, watch for:

```text
Tests:
  when(repo.save(...)).thenReturn(...), with zero real DB tests.
  Thread.sleep(...) waiting for TTL or CDC.
  @MockBean replacing repositories in an "integration" suite.
  Mockito verify(times(1)) used to claim exactly-once.
  Testcontainers image :latest.
  Hardcoded localhost ports for Redis/Mongo/Cassandra/Neo4j.
  Static container reuse without state resets.
  All-success fixtures lacking duplicates, missing fields, or old schemas.
  Fault tests throwing errors pre-write while claiming unknown commit coverage.
  Retry/timeout tests lacking deadlines.
  Zero negative ACL/TLS tests.
  Zero multi-node tests when production relies on QUORUM/cluster routing.
```

These are **review heuristics**, not proof that every mock or sleep is wrong. Mocks placed at the right boundary are good engineering; defects happen when **conclusions exceed what the mock actually verified**.

### 21.5. Anti-Pattern: Over-Privileged Test Fixtures

Tests using MongoDB/Neo4j admin credentials to read/write anything can pass even when production service accounts lack required permissions or violate security policies. Run contract/security suites using app-role test credentials and assert permission denials accurately; reserve admin strictly for isolated fixture setup/teardown.

### 21.6. Anti-Pattern: Altering Production Code to Suit Fakes

Sometimes code is weakened to accommodate fake limitations—such as avoiding MongoDB transactions because an in-memory fake lacks them, or skipping CQL LWT because mocked sessions are awkward. **Change your test strategy** instead of sacrificing business consistency just to turn suites green.

### 21.7. Anti-Pattern: Calling a Database Container Test "End-to-End"

Java + `MongoDBContainer` tests repository integration; it excludes Redis, Cassandra, Neo4j, relays, HTTP, and auth. Never report `"Full E2E PASS"`. Label test scopes honestly so release engineers see remaining risk gaps.

## 22. Practice Exercises Across Fidelity Levels

### Exercise 1 — Classify Test Doubles

Given four setups:

```text
A: Mockito repository returning fake Orders.
B: Map-based FakeRedisCache simulating TTL internally.
C: Redis 7.2 running via Testcontainers.
D: 6-node Redis Cluster in staging.
```

1. Classify mock, fake, real single-node, and cluster.
2. List what each tier can prove.
3. Identify which assumptions break when moving from B to D.
4. Propose additional tests for `SET NX`, TTL, Cluster, and ACLs.
5. State when A/B remain good choices for fast feedback.
6. Design a test-evidence scope table for release reviews.

### Exercise 2 — Repository Contract Across Fake and Real MongoDB

Interface:

```java
interface OrderRepository {
    Optional<Order> find(String tenant, String id);
    SaveResult insertIfAbsent(Order order);
    boolean updateIfRevision(Order order, long expected);
}
```

1. Write a fake `Map` adapter with `putIfAbsent` and compare-and-update atomic within fake scope.
2. Write a MongoDB adapter using unique indexes and conditional updates.
3. Run the shared contract suite: not-found, insert-if-absent, version conflict, idempotent replay.
4. Spawn two concurrent writers with the same business key; assert one logical record.
5. Simulate a post-write MongoDB network timeout; what does the fake fail to cover?
6. Enforce tenant isolation in both adapters.
7. State explicitly which contracts single-node MongoDB cannot prove for sharded failover.

### Exercise 3 — MongoDB Transactions and Change Streams

1. Start a transaction-capable MongoDB replica set via container.
2. Write Order + Outbox in one session/transaction.
3. Inject an exception pre-commit; assert both roll back.
4. Commit successfully; verify both persisted.
5. Watch the outbox Change Stream and treat resume tokens as opaque metadata.
6. Restart the subscriber from a historical token.
7. Simulate oplog/history expiry; design a rebuild.
8. Explain why single-node replica-set tests do not prove primary-election failover.

### Exercise 4 — MongoDB Indexes and BSON

1. Define a `Money` value object backed by `Decimal128` or minor units.
2. Write a Spring Data/MongoDB codec/converter.
3. Test raw BSON representation and exact round-trips.
4. Create a compound unique index by tenant + business ID.
5. Issue two concurrent inserts with identical IDs; assert uniqueness.
6. Test null vs. absent, plus partial indexes/collations if needed.
7. Run `explain` on a sizable dataset to evaluate indexes.
8. Compare against a fake `Map` and document fidelity gaps.

### Exercise 5 — Redis TTL and Pub/Sub

1. Build a fake Redis cache accepting a domain `Clock`.
2. Test domain expiration with a fixed `Clock`.
3. Start a Redis container, run `SET EX`/`PX`, and boundedly `await` `GET` returning nil.
4. Enable keyspace expired notifications on a suitable test instance.
5. Disconnect the subscriber as keys expire; observe zero replay.
6. Explain why notifications are not a reliable business timer.
7. Test eviction under a configured policy/quota; distinguish from TTL.
8. List behaviors the fake still failed to simulate.

### Exercise 6 — Redis Streams and Crash Recovery

1. Create a Redis Stream and `XADD` event E42 with a stable `eventId`.
2. Create a consumer group from 0 and `XREADGROUP` E42.
3. Apply the sink effect, then stop the consumer before `XACK`.
4. Have another consumer claim pending and process E42.
5. Verify sink idempotency: effect occurs once.
6. `XACK` after confirmed apply and inspect pending state.
7. Trim the stream then attempt pending replay; define handling.
8. Explain why fake queues auto-deleting on dequeue hide this bug.

### Exercise 7 — Redis Cluster and Permission Tests

1. Provision a multi-node, multi-slot Redis environment.
2. Test multi-key commands/scripts with same-slot vs. cross-slot keys.
3. Verify client handling of `MOVED`/`ASK` per driver version.
4. Stop a primary in the test cluster and observe failover.
5. Configure Redis ACLs allowing only cache namespace/commands.
6. Verify the app role is denied `FLUSHALL`/`CONFIG`.
7. Test TLS/credential rotation if used in production.
8. List what could not be verified on a single-node `GenericContainer`.

### Exercise 8 — Cassandra LWT and Consistency

1. Run a single-node Cassandra container with `CqlSession`.
2. Create a partition-keyed table and prepared `SELECT`/`INSERT`.
3. Test LWT `IF NOT EXISTS`: applied first, false on replay.
4. Compare payloads on `false` to separate duplicates from conflicts.
5. Provision a multi-node `RF=3` cluster in staging.
6. Test `LOCAL_QUORUM` with one replica down.
7. Inject a network partition / write timeout and handle unknown outcomes.
8. Measure driver retries/pools/lag rather than treating every LWT `false` as a server failure.

### Exercise 9 — Cassandra CDC and Wide Partitions

1. Enable CDC on a table with an appropriate schema.
2. Run a real CDC connector/agent to a broker.
3. Write mutations, read emitted events, and verify mapping.
4. Stop and restart the agent while monitoring backlog/`cdc_raw`.
5. Test tombstones, TTL, and schema evolution.
6. Build a dataset with one huge hot partition alongside small partitions.
7. Compare latency/query plans across uniform vs. skewed datasets.
8. Document a runbook for source availability when `cdc_raw` nears capacity.

### Exercise 10 — Neo4j Cypher and Constraints

1. Start Neo4j Testcontainers with the real Driver.
2. Create a uniqueness constraint on `(tenantId,uid)`.
3. Run parameterized `MATCH`/`OPTIONAL MATCH`/`MERGE`.
4. Test missing nodes/relationships and result mapping.
5. Run concurrent `MERGE`s on the same relationship and verify invariants.
6. Create a high-edge supernode and benchmark a traversal.
7. Compare against a fake adjacency map, noting semantic and performance gaps.
8. If production uses Neo4j CDC, document which edition/version tests support it.

### Exercise 11 — Lost-ACK Fault Injection

A `POST /orders` request issues a write:

1. Map T0–T8 from client enqueue to receiving response.
2. In a unit test, simulate `timeout before send`.
3. In an integration fault setup, simulate ACK loss after server commit.
4. Record `UNKNOWN_OUTCOME` and enqueue a durable resolution task.
5. Read the source receipt using the stable operation ID.
6. Retry safely without duplicating Order or outbox entries.
7. Measure logical vs. attempt errors and unknown resolutions.
8. State precisely which test doubles cannot prove network semantics.

### Exercise 12 — Spring Boot Testcontainers and Context Isolation

1. Write a `@DataMongoTest` or `@SpringBootTest` connecting to a MongoDB container.
2. Pass the URI via `@DynamicPropertySource`.
3. Assert the container host/port is active rather than a production URI.
4. Seed test data keyed uniquely by run ID.
5. Run tests in parallel to expose state leakage.
6. Run twice on the same CI runner to verify reproducibility.
7. Measure context/container startup counts and optimize without sacrificing isolation.
8. When the Docker daemon is unavailable, ensure CI fails rather than reporting `PASS` with zero tests.

### Exercise 13 — Reactive Timing and Cancellation

1. Express business expiration via injected `Clock` and test with fixed `Clock`.
2. Use `StepVerifier.withVirtualTime` for retry backoffs.
3. Run real Redis/MongoDB tests showing server-side timeouts are unaffected by virtual time.
4. Test `Mono.defer` ensuring writes trigger only upon subscription.
5. Test cancellation after sending a request; determine outcome certainty.
6. Test `usingWhen` cleanup on cancel/error across driver lifecycles.
7. Compare `verifyComplete` against actual committed state read from an independent session.
8. Avoid `Thread.sleep` to mask races.

### Exercise 14 — Migrations and Multi-Version Data

1. Seed a MongoDB collection with v1 and v2 documents.
2. Seed Redis keys in two serialization formats.
3. Seed Cassandra rows missing optional fields alongside tombstones.
4. Seed a Neo4j graph with legacy labels/types.
5. Execute migrations/backfills while the service continues writing.
6. Test rolling deployment with old and new readers.
7. Confirm uniqueness/index/schema changes lose zero data.
8. Define rollback or forward-fix/reconciliation plans.

### Exercise 15 — Load Testing with Data Skew

1. Generate 100,000 Orders skewed toward several hot tenants.
2. Measure p95/p99 of MongoDB indexed queries vs. scans.
3. Use Cassandra wide partitions/tombstones to evaluate hot partitions.
4. Use Neo4j supernodes and 1–3 hop traversals.
5. Test Redis warm/cold caches and forced-outage fallbacks.
6. Bound QPS, concurrency, and retry budgets.
7. Capture CPU, memory, pools, latency, and errors alongside the environment manifest.
8. Explain why this still cannot guarantee exact production SLOs if topologies, networks, or data differ.

### Exercise 16 — Test Evidence and Release Gates

A release updates the MongoDB driver, Redis serializer, and Neo4j constraints:

1. Select unit, real-DB, migration, and topology tests to trigger.
2. Build a manifest of server/driver/image/BOM versions.
3. Mark which tests are mandatory vs. scheduled.
4. Choose the pipeline status when critical tests skip due to missing Docker.
5. Design canary metrics: technical errors, conflicts, projection lag, correctness.
6. Define rollback/forward-fix steps if production data mutated.
7. List security checks: ACLs, TLS, tenant isolation.
8. Draft a sign-off documenting untested risks and owners.

### Exercise 17 — Cross-Store Outbox/CDC

With authoritative MongoDB, Redis cache, Cassandra audit, and Neo4j graph:

1. Write Order + Outbox in one MongoDB transaction.
2. Relay events to a broker/Stream; consumers apply independently.
3. Crash after broker publish before relay checkpoint.
4. Crash after Neo4j sink commit before ACK.
5. Reprocess duplicate events; verify zero duplicated business effects.
6. Outage the Cassandra audit store and observe retries/DLQ.
7. During backfill, delete an Order before the snapshot writer finishes; verify tombstone/revision guards.
8. Measure source-to-sink lag and reconcile mismatches.
9. Contrast against a fake synchronous pipeline and list bugs the fake hides.

### Exercise 18 — Evaluating a "100% Pass" Test Suite

Current suite:

```text
500 unit tests use mocked repositories.
100 Spring tests use mocked data source.
10 Redis tests use an in-memory Map.
No Testcontainers, no staging, no failure injection.
No security roles in test environment.
Production: MongoDB sharded, Redis Cluster,
            Cassandra 3 nodes, Neo4j routed cluster.
```

1. Assess the real scope of "100% pass."
2. Build a missing-guarantees matrix per store.
3. Propose the top five highest-priority integration tests.
4. Propose three topology/failover tests.
5. Design CI execution phases keeping PR feedback fast.
6. List security/configuration parity gaps.
7. Assign risk acceptance/owners for uncovered areas.
8. Write a brief review explaining why "high pass rate" never replaces evidence.

## 23. Self-Check Questions

1. Why does a fake repository returning the saved Order fail to prove MongoDB transactions commit accurately?
2. How do stubs, mocks, fakes, emulators, and containerized real services fundamentally differ?
3. When is using a mock better than running Testcontainers for every unit test?
4. Does Testcontainers emulate a database or run the real server binary?
5. Why does running the real MongoDB binary in a single-node container still fail to prove replica elections?
6. How do API fidelity, semantic fidelity, topology fidelity, operational fidelity, and workload fidelity differ?
7. If test and production share the same major version yet differ in read concern or topology, is parity achieved?
8. Does an API-compatible emulator automatically support every server-specific feature?
9. Why can small test datasets mask missing MongoDB indexes?
10. Why do fake Redis Maps miss TTL, eviction, Streams, and persistence?
11. Why does Java `Clock.fixed` not advance the Redis server TTL clock?
12. Why are keyspace expired notifications not precision timers?
13. Does an offline Redis Pub/Sub subscriber receive missed messages upon reconnecting?
14. Does Redis Stream `XACK` guarantee a business effect applied only once?
15. When a consumer crashes after sink commit yet before `XACK`, what must tests verify?
16. How does Redis Cluster differ from standalone on hash slots, scripts, and routing?
17. Does a `RedisContainer` without ACLs prove production app credentials have the right permissions?
18. Can Redis AOF/RDB/restart tests be replaced by ordinary `SET`/`GET`?
19. Why do MongoDB fakes typically miss BSON types, `Decimal128`, and `ObjectId` conversions?
20. What concurrency tests do MongoDB unique indexes require?
21. How do MongoDB `matchedCount=0` and `modifiedCount=0` differ in meaning?
22. Which topology do MongoDB transactions need, and what must rollback tests assert?
23. Why can retried transaction callbacks duplicate external non-DB side effects?
24. How can MongoDB `fullDocument=updateLookup` differ from the exact snapshot at event `T`?
25. Can Change Stream resume tokens be reused indefinitely?
26. When a MongoDB TTL index deletes documents slower than the TTL, how should tests be written?
27. What topology is needed to test MongoDB shard-key routing and resharding?
28. Why can a single-node `CassandraContainer` not prove `LOCAL_QUORUM` with `RF=3`?
29. How does Cassandra CQL `INSERT`/upsert differ from SQL unique `INSERT`?
30. Is Cassandra LWT `[applied]=false` a technical error or a conditional outcome?
31. Can a Cassandra `WriteTimeout` leave an outcome unknown?
32. Which test tier is needed for Cassandra repair, hinted handoff, and replica divergence?
33. Why does Cassandra CDC not work automatically merely by setting `WITH cdc=true`?
34. Can a fake `CqlSession` simulate real Paxos/LWT contention?
35. Does a Neo4j adjacency `Map` prove Cypher `OPTIONAL MATCH`/null semantics?
36. Does Cypher `MERGE` always create a new relationship on repeated calls?
37. How should Neo4j uniqueness constraints and concurrent `MERGE` be tested?
38. In what environments does Neo4j `neo4j://` routing differ from single-endpoint `bolt://`?
39. Why do Neo4j bookmarks/causal consistency require multi-session/replica tests?
40. Can a Neo4j Community container prove Enterprise CDC behavior?
41. How do graph supernodes alter p99 traversal latency compared to toy graphs?
42. What signs show a test suite over-mocks and lacks real-DB tests?
43. What assertions act as stronger business invariants than `verify(save, times(1))`?
44. Why should contract tests run against both fakes and real adapters?
45. If a fake and a real adapter disagree, what categories of root causes must be investigated?
46. Why does using Testcontainers `:latest` make results irreproducible?
47. Does an open container port mean the DB/cluster is ready?
48. Why is `Thread.sleep(5000)` in an integration test flaky?
49. What deadlines and diagnostics do bounded eventual assertions need?
50. Is asserting "record eventually exists" enough to guard deletion tombstones from resurrection?
51. Why does Reactor virtual time fail to control server-side timeouts?
52. If a cold `Mono` has not been subscribed to, has the write definitely run?
53. Does `StepVerifier.verifyComplete` prove a transaction committed at the source?
54. When an HTTP timeout hits **after server commit**, what must differ from a pre-send timeout?
55. Why does a mock throwing `TimeoutException` at method entry fail to prove lost commit ACKs?
56. Which failure modes can Toxiproxy/network delays model, and which can they not?
57. Why can retrying a Redis `INCR` after an unknown outcome double a business effect?
58. Does Cassandra hot-partition data differ from uniform test keys?
59. Do multi-node chaos tests need explicit hypotheses and pass criteria?
60. How do you distinguish flakiness from an overloaded CI runner versus an application race condition?
61. Why must an integration suite executing 0 tests never pass a release gate?
62. When CI enables container reuse, how do you prevent state leaks?
63. Why does "production-like" staging require a manifest of versions, topologies, auth, and workloads?
64. What risk arises when an index exists in CI MongoDB yet is missing in production?
65. Do fresh-DB schema migration tests prove legacy dataset upgrades?
66. Why do production data snapshots copied to staging require anonymization and access controls?
67. How can uniform random datasets hide Cassandra hot partitions and Neo4j supernodes?
68. When production differs from local in TLS/ACLs, what negative permission tests are needed?
69. Can an app-level security mock prove least-privilege database roles?
70. Why can a query returning exact record counts still fail performance SLOs?
71. Why does a 100% hit ratio in a fake cache fail to model Redis outage fallbacks?
72. Why does a local 2ms p99 benchmark not translate into a production SLO?
73. How should performance tests record CPU/memory/disk/network/connection-pool configs?
74. Does a MongoDB source commit succeeding while a Neo4j projection fails roll back the Order?
75. At which points must outbox tests inject faults?
76. When CDC history expires, how must the system recover instead of watching from now?
77. In snapshot + CDC, how do you test that stale snapshots never resurrect deleted entities?
78. How do source revision lag and event-time lag differ?
79. Does production canary verification replace destructive failover tests in staging?
80. When rolling back code after a data migration, does committed data automatically roll back?
81. How do you distinguish product bugs, fake-model gaps, test infra failures, and environment mismatches?
82. Should a test passing after three retries still log its flaky failure rate?
83. Why must test evidence record server versions, topologies, and feature flags?
84. If a managed protocol-compatible service restricts features, does an open-source container suffice?
85. Can a CI gate accept a coverage gap, and if so, what accountability must be documented?
86. Which observations/metrics must be checked before declaring a rollout successful?
87. When should you test with real DB drivers paired with a mocked external payment provider?
88. Why does mocking payment success fail to prove the provider never double-charges?
89. Is a test failing from missing driver auth a product bug or an environment mismatch?
90. Give an honest way to report test outcomes when only single-node CRUD has been verified.

## 24. Implementation Checklists and Conclusion

### 24.1. Flow from Requirements to Test Evidence

```mermaid
flowchart TD
    A[Business invariants and reliability goals] --> B[Identify risky datastore semantics]
    B --> C[Choose test layer and oracle]
    C --> D[Build deterministic unit/contract tests]
    D --> E[Real server integration and schema tests]
    E --> F[Topology/chaos/security tests]
    F --> G[Staging data and workload validation]
    G --> H[Record evidence + known gaps]
    H --> I[CI release gates]
    I --> J[Canary + production SLO/correctness checks]
    J --> K[Rollback / reconciliation if needed]
```

### 24.2. Fake/Emulator Scope Review Checklist

| Question | Expected evidence |
|---|---|
| Which test double type: stub/mock/fake/emulator? | Clear name and implementation/reference |
| Does it model typed errors accurately? | Contract/error mapping tests |
| Does it use real serialization/codecs? | Real-server round-trip tests |
| Does it enforce unique/conditional writes properly? | Concurrent real-DB tests |
| Does it model transaction commit/rollback? | Real transaction tests |
| Does it model replication/failover semantics? | Multi-node environment |
| Does it model TTL/server clocks/eviction? | Real Redis/Mongo/Cassandra tests |
| Does it test auth/TLS/ACLs? | Security-configured environment |
| Does it test CDC/log retention? | Source + connector/stream pipeline tests |
| Does it use large, skewed data? | Representative dataset/load report |
| Which tiers remain untested? | Coverage gaps, owners, risk mitigation |

### 24.3. Per-Datastore Checklist

| Store | Must not infer from fakes / single nodes | Should verify additionally |
|---|---|---|
| **MongoDB** | BSON/indexes/uniqueness/transactions/replica elections/Change Streams | Real replica sets, multi-node failover, schema/index/retention |
| **Redis** | TTL/eviction/atomic scripts/PEL/Cluster/AOF/ACLs | Real Redis, consumer recovery, Cluster/permissions/persistence |
| **Cassandra** | Partitions/LWT/QUORUM/replica failures/CDC | Real CQL, RF>1/CL tests, CDC agents/disk pressure |
| **Neo4j** | Cypher nulls/constraints/transaction retries/routing/CDC | Real graph queries, concurrency, routing, matching edition |
| **Cross-store** | Atomic multi-store writes, no duplicate deliveries, immediate consistency | Outbox/sagas, fault injection, reconciliation |

### 24.4. Spring Boot / Testcontainers / CI Checklist

1. Image versions and Java dependencies are pinned; no arbitrary `:latest`.
2. Testcontainers connect to mapped test endpoints/namespaces, never production URIs.
3. Readiness verifies real server readiness, not open ports alone.
4. Fixtures are isolated across tests with safe cleanup.
5. CI runners have Docker/container runtimes and sufficient memory/CPU.
6. Required suites are never silently skipped.
7. Repository contract tests run across fakes and real engines where meaningful.
8. Unit tests are never used to claim clustering/failover was verified.
9. Error/fault tests enforce timeouts, cleanup, and diagnostics.
10. Spring test profiles do not accidentally swap production beans/serializers/security.
11. Legacy schema migrations are tested, not only fresh DBs.
12. Staging configs/topologies/workloads are captured in manifests.

### 24.5. Reliability and Failure Checklist

| Failure mode | Outcome to prove |
|---|---|
| Connection timeout before send | Application does not assume the write was sent |
| Lost ACK after commit | `UNKNOWN` outcome and idempotent resolution |
| Primary/leader failover | Driver reconnects/retries properly without dropping/doubling effects |
| Cassandra replica unavailable | CL response adheres to contract |
| Redis Cluster move/reshard | Client routing and script slot assumptions hold |
| Crash after sink apply before ACK | Redelivery does not duplicate effects |
| CDC resume history expired | Continuity gap detected and rebuilt |
| Stale snapshot races delete | Tombstone/revision guard holds |
| Auth/ACL denial | Fails closed; never auto-escalates to admin |
| DB disk pressure | Appropriate alerts, backpressure, and recovery |
| High skew / hot partitions | p95/p99/SLOs not hidden by small datasets |
| Migration rollback | Schema/data compatibility and reconciliation |

### 24.6. Sample Test Evidence Report

```yaml
feature: "Order transactional outbox"
claim: "Order + Outbox commit or rollback together"
test_level: "real MongoDB replica-set integration"
server_driver_versions: "pinned in build/environment manifest"
topology: "one-node replica set"
dataset: "isolated test dataset"
faults_exercised:
  - "abort before commit"
  - "successful commit"
observed:
  - "both absent after abort"
  - "both present after commit"
not_proven:
  - "multi-node primary election"
  - "sharded transaction failover"
  - "lost commit acknowledgement on real network"
next_evidence:
  - "staging multi-node chaos test"
```

This template deliberately states **what was not proven**. It is far more useful than a `"100% pass"` banner hiding where the tests ran. Replace placeholder values with concrete versions, images, tags, and commits in real reports.

### 24.7. Principles to Remember

1. **Test doubles check logic; they do not verify database mechanics.** Mocks/fakes help, yet cannot replace BSON/CQL/Cypher/RESP behavior, transactions, or replication.
2. **A real server in a container is an intermediate tier, not production.** Topologies, authentication, data, workloads, retention, and managed services can differ sharply.
3. **Test by risk rather than test count.** Invariants protecting against money/data loss, tenant leaks, duplicate effects, and corruption need stronger evidence than method-call counts.
4. **Network faults strike at different moments.** Pre-send timeouts differ from post-commit lost ACKs; unit mocks cannot prove unknown outcomes.
5. **Never measure timing with fixed sleeps.** Use fake clocks for domain logic, bounded eventual assertions for server behavior, and virtual time for reactive scheduler logic.
6. **Real data has skew and history.** Legacy schemas, TTL/tombstones, hot partitions, graph supernodes, and cold/failover caches belong in your test portfolio.
7. **Security is part of parity.** ACLs, TLS, roles, and tenant isolation need testing, not just authless localhost CRUD.
8. **CI must report coverage honestly.** Skipped tests, failed container boots, or unsupported features must never count as verified.
9. **Cross-store correctness is not a free distributed transaction.** Use outbox/sagas, dedup/replay/reconciliation, and clear authoritative sources.
10. **Production rollouts still need canaries, observability, and rollback plans.** Green tests never replace live deployment evidence; once writes commit, rolling back code may still require data repair.

**Conclusion:** In Java applications accessing MongoDB, Redis, Cassandra, and Neo4j, service mocks are essential tools for testing logic quickly, repeatably, and in isolation, yet **never a complete replica of real deployment environments**. Mocks, fakes, and emulators routinely omit details of serialization, transactions, networking, replication, consistency, TLS/ACLs, resource limits, and failure recovery. A valuable test program coordinates **unit/contract tests, real containerized database servers, multi-node/fault tests, representative staging data and configurations, and monitored production canaries**. Every test outcome must state precisely *what it proved, on which topology, with which versions/data/workload, and what limits remain*. That keeps teams from mistaking "green tests" for "all production scenarios are safe," while maintaining fast feedback and focusing testing effort on risks that directly protect data accuracy, consistency, and safety.
