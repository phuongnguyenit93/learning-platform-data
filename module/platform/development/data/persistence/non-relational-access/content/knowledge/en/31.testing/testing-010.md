# Testing Topologies Required for Transactions or Fault Tolerance

In a Java application using NoSQL, testing against a single database instance is often enough to verify basic CRUD operations, data mapping, or simple queries. However, certain application guarantees exist only when the database runs in an **appropriate topology**: MongoDB requires a replica set or sharded cluster to execute multi-document transactions; Redis Sentinel/Cluster exposes node role transitions and connection redirection; Cassandra needs multiple replicas to test consistency levels; Neo4j requires a cluster to test routing and writer role transitions.

This topic guides selecting and testing topologies for Java read/write paths to MongoDB, Redis, Cassandra, and Neo4j. The focus is proving data invariants and recovery behavior when a node or network link fails. It does not assume that merely launching multiple containers constitutes fault-tolerance testing.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish a topology sufficient to **execute a feature** from a topology sufficient to **prove fault tolerance**.
2. Choose node counts, node roles, replication factors, consistency levels, and Java driver configurations matching your test hypothesis.
3. Design scenarios for transaction commit, rollback, ambiguous commit results, failover, quorum loss, query routing, and read-after-write.
4. Build a MongoDB integration test with JUnit 5 and Testcontainers, and outline multi-node tests for Redis, Cassandra, and Neo4j.
5. Write time-bounded assertions, gather evidence, and separate application bugs from test-environment failures.

## 2. Topology Is Part of the Test Preconditions

**Topology** describes the set of nodes and their relationships: node count, primary/replica or leader/follower roles, election rules, deployment zones, replication factor, network routes, and mutual reachability. Alongside server topology lies **client-observed topology**: does the Java driver know the nodes, rediscover a new primary automatically, and route requests accurately?

For example, a test writing an order and an outbox event into two collections can pass on a single-node MongoDB replica set. That proves the transaction code path works, yet **does not** prove the application continues serving when a primary goes down. To test failover, you need enough voting members to hold an election and a client capable of rediscovering the new primary.

Every test should explicitly declare five elements:

| Element | Question to answer | Example |
|---|---|---|
| Invariant | What must hold true for the data? | If an order commits, its corresponding outbox event must exist |
| Topology | What minimum nodes, roles, and settings are required? | Three-member data-bearing MongoDB replica set |
| Action | Under what conditions are reads/writes performed? | Write with majority write concern, then read back |
| Fault | What condition is broken, and at what exact moment? | Shut down primary right after receiving commit acknowledgement |
| Oracle | What evidence determines pass/fail? | Unique data, election state, query results after convergence |

Never treat any of the following as standalone proof: an open TCP port, container reporting running, a `"started"` log line, no driver exception thrown, or an eventual retry returning success. The database may lack quorum, still be electing, still be recovering data, or the client may still hold stale node addresses.

## 3. Selecting Topology by What You Want to Prove

| Storage system | Minimum topology for the feature | Topology for fault-tolerance testing | Common false conclusions |
|---|---|---|---|
| **MongoDB** | **Single-node** replica set suffices for multi-document transactions; standalone does not | Typically **three data-bearing voting members** to test primary loss, elections, and majority writes | Transactions passing on one node do not prove failover |
| **Redis** | Single instance suffices for `MULTI/EXEC` or `WATCH` on one node | Sentinel: primary, replica, and quorum of Sentinels; Cluster: multiple primaries plus replicas for promotion tests | Redis Cluster does not make cross-slot operations into one transaction |
| **Apache Cassandra** | Single node suffices for driver/CQL and basic data model checks | At least three nodes with suitable replication factor (e.g., `RF=3`) to test `QUORUM` with one replica down; multiple DCs for per-DC `LOCAL_QUORUM` | One node cannot prove quorum behavior; batches are not general ACID transactions |
| **Neo4j** | Single server suffices for ACID transactions and Cypher | Cluster with multiple primaries (commonly three) to test writer switch, routing, and bookmarks | Single-server transactions do not prove the Java driver follows leader changes |

These numbers are **illustrative topologies for test goals**, not universal deployment prescriptions across every version, workload, and operational requirement. For real failover tests, ensure nodes have genuine roles and voting rights; merely duplicating containers does not guarantee that.

### 3.1. MongoDB: Replica Sets, Transactions, and Primary Elections

MongoDB guarantees atomicity at the single-document level. When business logic must update multiple documents or collections transactionally, run on a **replica set or sharded cluster** using **`ClientSession`**. On standalone MongoDB, CRUD tests can pass while multi-document transaction code remains unverified.

Split testing into two levels:

- **Transaction path:** single-node replica set; insert two records in one transaction, verify commit persists both and abort leaves neither.
- **Failover path:** multi-node replica set, practically three data-bearing members; identify current primary, write with appropriate acknowledgement, trigger step-down or stop primary, wait boundedly for election, and verify data after reconnection.

At the transaction layer, test both error families: **`TransientTransactionError`** may require retrying the entire transaction, whereas **`UnknownTransactionCommitResult`** may require retrying commit or reconciling state via business keys. Never rerun the whole business workflow blindly unless external side effects are protected against duplication. The MongoDB Java driver's transaction callback API handles retries for eligible errors, yet the application must still keep non-database side effects safe.

Note: **`majority` write concern** on a single-node replica set does not simulate durability across primary loss. Multi-node tests must verify real write concern, replication state, and election conditions.

### 3.2. Redis: Do Not Conflate Transactions, Replication, and Clustering

Redis **`MULTI/EXEC`** groups commands for sequential execution without interleaving from other clients during `EXEC`. It **does not** provide general rollback if a command raises a runtime error during execution; `WATCH` provides optimistic conditional checks. These properties can be tested on a single instance.

Fault tolerance is a different story:

- **Redis Sentinel** monitors a primary and replicas, detects failures, and drives promotion. Tests need enough Sentinels for quorum, promotable replicas, and a Sentinel-aware Java client (such as Lettuce or Jedis) to update primary addresses.
- **Redis Cluster** partitions keys across hash slots. Multi-key operations across different slots must expect **`CROSSSLOT`** errors on single-slot commands; if business logic requires multiple keys in one operation, use matching hash tags such as **`order:{42}:state`** and **`order:{42}:lock`**. Client tests must verify `MOVED`/`ASK` redirections.
- When testing **Redis Cluster failover**, multiple primaries alone are insufficient: the tested shard must have a promotable replica and the cluster must remain able to serve.

Redis replication is asynchronous by default. A write acknowledged by the primary may not reach replicas before the primary fails. `WAIT` confirms that a count of replicas received the write at wait time, yet **does not turn Redis into a consensus-backed transactional store or provide absolute zero-loss durability**. Acceptance criteria must state the allowed data loss per design.

### 3.3. Cassandra: Replicas and Consistency Levels Determine Outcomes

Suppose one datacenter has three Cassandra nodes and a keyspace with **`RF=3`** under an appropriate replication strategy. With **`QUORUM`**, reads/writes require responses from two of three replicas. When one replica stops and two remain healthy, `QUORUM` requests can still succeed; losing a second replica breaks quorum. With multiple datacenters, **`LOCAL_QUORUM`** counts replicas in the local DC, so tests must build an actual multi-DC topology and configure local DC in the Java driver.

Tests to include:

1. Write at the required consistency level and verify read-back at the corresponding consistency level.
2. Stop one replica and measure availability of `QUORUM` requests; restore the node and track replica state.
3. Stop enough replicas to lose quorum; verify the driver throws a classifiable error, requests time out cleanly, and the application never reports false success.
4. When using **lightweight transactions (LWT)** with `IF` conditions, pit two writers against the same partition and verify only one wins. LWT uses consensus within its supported scope, distinct from multi-partition batches.

**`LOGGED BATCH` does not create a conventional multi-partition ACID transaction:** batches ensure atomic application/recovery of related mutations, not general isolation like MongoDB or Neo4j transactions. Never treat batch success as proof that all readers see all changes simultaneously.

### 3.4. Neo4j: ACID Transactions, Routing, and Causal Consistency

A single Neo4j server suffices to test commits, rollbacks, constraints, and Cypher. When the application relies on primary failover, a real **cluster** is needed to verify writer election, read/write routing, and reading your own writes afterward.

With the Neo4j Java Driver, **`neo4j://`** URIs enable routing when configured and supported by the server; **`bolt://`** URIs typically target a single endpoint directly. Sessions and transaction functions such as **`executeWrite`**/**`executeRead`** support driver-managed retries. Applications must avoid placing non-idempotent external side effects inside callbacks that may rerun.

When writing on an old writer and then switching roles, verify **bookmarks/causal chaining** whenever a subsequent session or member is expected to read the committed record. Without passing bookmarks properly, reads hitting a lagging member can see stale data even after the write transaction finished.

## 4. Designing the Test Before Building the Cluster

Start from **user behavior**. For example, a Java service receives orders: MongoDB stores orders and outbox, Redis caches transient state, Cassandra stores queryable event logs, and Neo4j stores customer–product relationships. There is no atomic transaction spanning all four stores; each test must define concrete transaction boundaries.

A test specification can be written as:

> **Given** a MongoDB replica set with one primary and two secondaries, the Java driver has discovered the topology, and an `orderId` does not yet exist. **When** the application writes the order and outbox inside a transaction and the old primary disconnects right as commit is sent. **Then** once a new primary is elected, the application queries by `orderId` without creating duplicates; the transaction outcome is classified as committed, uncommitted, or unknown requiring reconciliation. Every wait is bounded.

Distinguish three assertion layers:

| Layer | What to verify | What must not substitute as proof |
|---|---|---|
| **Data** | Record count, unique keys, versions, final values, presence/absence of partial writes | Seeing HTTP 200 alone |
| **Topology** | Which node is writer/primary, replicas synced, quorum met or lost, cluster ready | Seeing container running alone |
| **Application** | Driver reroutes automatically, bounded timeouts, retries only eligible errors, idempotency preserved | Seeing library retry logs alone |

Choose **when the fault is injected**. Stopping the primary **before** sending the transaction mainly tests fail-fast/pre-commit retries; stopping **while commit is in flight** tests unknown commit outcome; stopping **after commit acknowledgement** tests durability of acknowledged data. These three cases mean different things and should not be collapsed into one assertion.

## 5. Java Practice: Transactions Need a Replica Set Even with One Node

The following example uses **JUnit 5**, the **Testcontainers MongoDB module**, and the **MongoDB Java Sync Driver**. In Testcontainers **1.20.x**, `MongoDBContainer` starts a single-node MongoDB replica set and exposes the connection string via `getReplicaSetUrl()`. If your project uses Testcontainers 2.x, use that version's exact package/module names.

~~~java
import static com.mongodb.client.model.Filters.eq;
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.UUID;

import com.mongodb.ReadConcern;
import com.mongodb.TransactionOptions;
import com.mongodb.WriteConcern;
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import org.bson.Document;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.MongoDBContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
class MongoTransactionTopologyIT {

    @Container
    static final MongoDBContainer mongo =
            new MongoDBContainer(DockerImageName.parse("mongo:7.0"));

    @Test
    void abortAndCommitRespectAtomicityAcrossCollections() {
        try (MongoClient client = MongoClients.create(mongo.getReplicaSetUrl());
             ClientSession session = client.startSession()) {

            MongoDatabase db = client.getDatabase("topology_it");
            MongoCollection<Document> orders = db.getCollection("orders");
            MongoCollection<Document> outbox = db.getCollection("outbox");

            TransactionOptions options = TransactionOptions.builder()
                    .readConcern(ReadConcern.SNAPSHOT)
                    .writeConcern(WriteConcern.MAJORITY)
                    .build();

            String abortedId = UUID.randomUUID().toString();
            session.startTransaction(options);
            orders.insertOne(session, new Document("_id", abortedId)
                    .append("state", "CREATED"));
            outbox.insertOne(session, new Document("_id", abortedId)
                    .append("event", "OrderCreated"));
            session.abortTransaction();

            assertEquals(0L, orders.countDocuments(eq("_id", abortedId)));
            assertEquals(0L, outbox.countDocuments(eq("_id", abortedId)));

            String committedId = UUID.randomUUID().toString();
            session.startTransaction(options);
            orders.insertOne(session, new Document("_id", committedId)
                    .append("state", "CREATED"));
            outbox.insertOne(session, new Document("_id", committedId)
                    .append("event", "OrderCreated"));
            session.commitTransaction();

            assertEquals(1L, orders.countDocuments(eq("_id", committedId)));
            assertEquals(1L, outbox.countDocuments(eq("_id", committedId)));
        }
    }
}
~~~

**Expected outcome:** the aborted branch leaves zero records; the committed branch persists both records. Random IDs isolate test data. This test runs locally or in CI with Docker, proving **only the transaction code path and atomicity in a single-node topology**.

To advance to fault-tolerance testing, add a multi-node replica set fixture with hostnames reachable by the MongoDB driver, controlled node step-down/kill operations, and post-election assertions. Do not relabel the single-node test above as a "failover test" merely by calling `docker stop`: a single-node replica set has no other member to promote to primary.

### 5.1. Avoid Testing Ambiguous Commit Results with Blind Retries

Suppose Java sends a commit command, but the connection drops before the client receives a reply. The transaction may or may not have committed. A safe design includes:

1. Assign a stable **`orderId` or idempotency key** for the entire business execution, backed by an appropriate unique constraint/index.
2. Classify driver errors: pre-commit errors differ from unknown commit results.
3. When uncertain on retry, query by the stable key and apply reconciliation rules; retry commit per driver guidance while the session remains valid.
4. Verify after convergence that **no duplicate orders or duplicate outbox events exist for the same business key**. Downstream event consumers must also handle duplicates per design.

A database transaction does not protect emails, HTTP calls, message publishes, or external actions executed inside a retried callback. Route those side effects through clear boundaries such as transactional outbox and idempotent consumers.

## 6. Multi-Node Tests: Scenarios and Oracles

Avoid cramming every scenario into one giant test. Each row below represents a distinct test case with its own fixture, action, and oracle.

| Code | Fixture | Action | Pass criteria |
|---|---|---|---|
| M1 | Three-member MongoDB replica set; driver reaches all hosts; `majority` write concern | Commit record, stop primary, wait for election, read via replica set URI | Majority-acknowledged data remains present; driver routes to new primary within deadline |
| M2 | Multi-node MongoDB replica set | Sever connection right at commit and retry per application policy | Each business key appears at most once; never infer failure from timeout alone |
| R1 | Redis Sentinel with primary, replica, and quorum Sentinels; Sentinel-aware Java client | Stop primary then continue key operations | New primary elected; client rediscovers; ops complete within deadline; data retention/loss matches declared policy |
| R2 | Redis Cluster with hash slots distributed across multiple primaries | Access keys in different slots, then move slot ownership or fail over | Client handles `MOVED`/`ASK`; same-slot multi-key succeeds; cross-slot single-slot command rejected properly |
| C1 | Cassandra `RF=3` on three nodes in one DC; local DC configured properly | Read/write `QUORUM` while one node stops | Remaining two replicas suffice; data read back accurately |
| C2 | Same Cassandra topology, two replicas stopped | Issue `QUORUM` request with explicit timeout | Request reports unavailable/quorum loss or times out cleanly; never reports false success or hangs indefinitely |
| N1 | Neo4j cluster with multiple primaries; `neo4j://` URI | Write transaction, switch writer, continue reads/writes | Java driver reroutes; transaction retries safely; data consistent via bookmarks/causal chain |

In M1, "majority-acknowledged data survives" must be evaluated under valid network/config conditions with a quorum-elected new primary. In R1, you cannot automatically expect every acknowledged write to survive asynchronous failover. In C2, the system must **return a clear error** when conditions fail; controlled failure is a valid test outcome.

### 6.1. MongoDB Failover Test Design Example

A test can follow this sequence:

~~~text
Initialize 3-node replica set
  -> wait for 1 healthy PRIMARY and 2 SECONDARIES
  -> create record by orderId with majority write
  -> record current PRIMARY node name
  -> stop/step-down old PRIMARY
  -> poll until new PRIMARY is elected (with deadline)
  -> query via replica set connection string
  -> assert orderId exists exactly once
  -> restore node and confirm topology heals
~~~

Crucially, **the driver must use a replica set connection string capable of member discovery**. In container setups, hostnames advertised by servers must resolve and be reachable from the test JVM. If the test runs on the host while the replica set advertises internal Docker hostnames, connection failures reflect a broken fixture rather than an application transaction bug.

### 6.2. Cassandra Quorum Test Design Example

With `RF=3` in one DC, `QUORUM` needs two replicas. Structure three distinct phases:

| Phase | Healthy replicas | Request `CL=QUORUM` | Assertion |
|---|---:|---|---|
| Normal | 3/3 | Write then read | Succeeds with exact value |
| One node lost | 2/3 | Write then read | Succeeds while two remaining replicas are available |
| Two nodes lost | 1/3 | Write or read | Insufficient replicas; bounded error returned |

The fixture must verify the **exact replicas responsible for the queried partition**, not merely total cluster node count. With token placement and multi-DC layouts, running node count across the cluster does not equal eligible replicas for every key. Before reading to evaluate consistency, verify schema agreement and stable node states.

### 6.3. Redis Cluster and Neo4j Routing Test Design Examples

**Redis Cluster:** create two keys without a shared hash tag to verify same-slot multi-key commands are rejected; create two keys sharing a hash tag to verify the valid path. Then migrate slot ownership or fail over a shard with a replica, observing the Java client refresh its slot map and handle redirections. Do not claim every operation retries safely: non-idempotent commands need separate handling.

**Neo4j:** initialize the cluster, connect via routing URI, run `executeWrite`, and capture the post-commit bookmark. When the writer switches, open a read session passing that bookmark and verify the reader observes the committed data. Confirm transactions create only one relationship/entity per business key if callbacks can rerun.

## 7. Organizing Fixtures and Failure Injection for CI

### 7.1. Provisioning and Readiness Verification

Testcontainers works well for single-node tests and simple networked containers; for multi-node topologies, Docker Compose/Testcontainers Compose or a dedicated CI environment often simplifies node addressing, cluster config, and lifecycle management. **Pin image and driver versions** in CI to reduce variance; ensure host resources match node counts.

| Technology | Readiness signals to check | Java client settings to align |
|---|---|---|
| MongoDB | `rs.status`/`hello` shows expected primary and secondaries; voting majority met | Replica set URI, server selection timeout, read/write concern |
| Redis Sentinel/Cluster | Sentinels agree on primary or `cluster_state:ok`; expected slots/nodes | Sentinel/Cluster mode, discovery, command timeout, retry policy |
| Cassandra | Nodes in `UN` state, keyspace RF created, schema agreement | Contact points, local datacenter, consistency level, request timeout |
| Neo4j | Cluster has writer and assigned server roles, routing active | `neo4j://` URI, authentication, session bookmarks, transaction timeout |

Administrative commands should run **within the fixture scope** using test-dedicated credentials. Never inject faults into databases shared with others. Every test case must own an isolated namespace or key range while knowing precisely which container/node is being disrupted.

### 7.2. Failure Injection Must Match the Hypothesis

Use controlled faults: stop a database process, step down a writer, sever a network link, inject latency, or drop packets. **Killing a node**, **network partitioning**, and **slowing requests** are not equivalent: a running partitioned node may keep serving locally while isolated, whereas a network timeout leaves the client unsure whether a commit finished.

Record fault start/end timestamps, affected node, election duration, client recovery time, and key exceptions. Never run concurrent network-breaking scenarios against the same cluster, as they corrupt each other's preconditions.

### 7.3. Waiting on States with Deadlines Instead of Fixed Sleeps

Elections, replication, schema agreement, and client topology refresh are asynchronous. The right way to wait is to **poll an observable condition** until a deadline and fail reporting the final observed state. Example using Awaitility in JUnit:

~~~java
await()
    .atMost(Duration.ofSeconds(45))
    .pollInterval(Duration.ofMillis(500))
    .untilAsserted(() -> {
        assertTrue(topologyProbe.hasNewWritablePrimary());
        assertEquals(1L, orderRepository.countByBusinessId(orderId));
    });
~~~

This snippet illustrates how to structure the oracle; `topologyProbe` and `orderRepository` are **test fixture** adapters, not built-in driver APIs. The 45-second cap is merely an example: pick deadlines matching availability requirements and CI characteristics, and document reasons if raised.

Distinguish two time windows:

- **Time the application is allowed to take answering a request:** governed by product timeouts/SLOs, usually shorter than cluster recovery time.
- **Time allowed for the fixture to recover and converge:** lets the test observe elections, replication, or routing without false negatives.

Never stretch application request timeouts indefinitely just because the cluster needs time to complete failover.

### 7.4. Cleanup and Data Isolation

Each test should generate distinct business keys and clean up inside `finally` or fixture lifecycle hooks. Restart stopped nodes, clear network blocks, and verify cluster health before the next test. If recovery fails, **mark the fixture broken and recreate it**; never let one broken case cause dozens of cascading false negatives.

Split CI runs by cost:

1. **Fast:** unit tests for retry/idempotency rules and single-node integration tests for queries, serialization, and CRUD.
2. **Feature-level integration:** single-node MongoDB replica set for transactions; single-node Redis for `MULTI/EXEC`; single-server Neo4j for ACID; minimal Cassandra topology for driver checks.
3. **Topology/fault suite:** multi-node, fault injection, quorum loss, elections, and client routing; run in dedicated jobs with suitable Docker/compute resources.

## 8. Common Test Design Mistakes

| Mistake | Why it misleads | Correction |
|---|---|---|
| Running standalone MongoDB and claiming multi-document transactions work | Does not run on a topology supporting the feature | Run a replica set even for single-node integration tests |
| Running a 1-node replica set and claiming "failover tested" | No other node exists to elect as primary | Use a topology with quorum and promotable members |
| Asserting only "request threw no error" | Misses lost data, duplicates, or partial writes | Assert data by stable ID, version/unique key, and business rules |
| Redis Cluster with multiple primaries and zero replicas | No standby exists when a shard primary stops | Add replicas to shards undergoing failover tests |
| Assuming `MULTI/EXEC` rolls back like relational SQL | Redis does not roll back earlier commands if one errors at runtime | Test mid-batch errors and design compensation/idempotency |
| Using one Cassandra node to infer `QUORUM`/`RF=3` behavior | No real replicas exist for fault scenarios | Configure RF and sufficient nodes; verify replica placement |
| Treating Cassandra logged batch as an isolated multi-partition transaction | Batch and transaction guarantees differ | Test LWT or design matching consistency boundaries |
| Configuring Neo4j `bolt://` pointing straight at old writer for failover | Driver may not discover the new writer per test intent | Use routing URI and verify bookmarks/transaction retries |
| `Thread.sleep` for a few seconds then asserting | CI and election times fluctuate under load | Poll on state until deadline; log state on failure |
| Retrying every error and every operation | Easily repeats external effects or creates duplicates | Classify errors, use idempotency keys, bound retries |

## 9. Self-Assessment Practice

**Exercise A — MongoDB transaction path:** convert a Java integration test from standalone MongoDB to a single-node `MongoDBContainer` replica set. Write two assertions: abort leaves no order/outbox; commit leaves exactly one record in each collection. Document why these results say nothing about failover.

**Exercise B — Cassandra quorum:** stand up three nodes with `RF=3`; prove `QUORUM` read/write behavior with all three nodes up, one node down, and two nodes down. Report partition token/replicas used, exceptions on lost quorum, and request deadlines.

**Exercise C — Recovery after writer switch:** pick a multi-node MongoDB replica set, Redis Sentinel, or a Neo4j cluster. Using a single Java client configured for topology discovery, perform writes, disrupt the writer, and write/read again. Report observed outage duration, data outcome, and retry counts. State clearly which behaviors are design guarantees versus mere observations from that run.

Minimum report template per scenario:

~~~text
test_id:
service_and_driver_versions:
topology: nodes, roles, DC, RF/slots/replica-set, connection URI mode
preconditions: healthy nodes, quorum, unique business key
operation_and_consistency: transaction / CL / read-write concern
fault: target, trigger point, duration
deadlines: request timeout, topology recovery timeout
observed: driver errors, retries, topology transitions, elapsed times
data_assertions: row count, value, uniqueness, read-after-write
result: PASS / FAIL / FIXTURE_ERROR
evidence: test log, database status, trace/metrics, CI run
~~~

## 10. Completion Criteria

A topology test suite is valuable when a reader can answer: **what business goal was tested, what topology was built, what fault occurred, what invariant was checked, and what evidence proved the outcome**. Each test must fail meaningfully when required preconditions break, while never confusing fixture failures with application correctness bugs.

For Java NoSQL access, the practical rule is: use the simplest topology capable of exercising **the exact feature needed**, then add dedicated multi-node fixtures for guarantees involving quorum, replication, elections, routing, and failover. Designed this way, the suite catches transaction, retry, and routing defects before they surface in operations.
