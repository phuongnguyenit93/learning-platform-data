# Testing Indexes, Unique Constraints, and Conditional Writes

## 1. Context and Learning Objectives

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications access NoSQL storage models including **document (MongoDB), key-value (Redis), wide-column (Cassandra)**, and **graph (Neo4j)**. A read/write operation may work correctly with a few test records yet fail when data volume grows or when multiple processes execute concurrently. For example:

- A query fetching orders by customer returns correct results, but on production data scans millions of documents because it lacks an appropriate index.
- Two users register the same email simultaneously; both application checks see "does not exist yet" and create two accounts.
- Two workers concurrently update an order's status from **NEW** to **PAID** and **CANCELLED**, causing a lost update or an invalid state.
- A client times out after the server already committed, then retries an inventory-deduction operation and applies the effect twice.

These issues require **integration testing against real datastores, load testing, concurrency testing, and fault testing**, beyond unit tests for Java code. This lesson in the **Testing** chapter focuses on three closely related groups of techniques that do not substitute for one another:

1. **Indexes:** verify that queries have an appropriate data access path and still meet performance requirements as data grows.
2. **Uniqueness constraints:** ensure two entities with the same business key cannot be created within the defined scope, even under concurrent execution.
3. **Conditional writes:** write only if the database state meets a condition, properly handling mismatches, conflicts, or unknown write outcomes.

After this lesson, learners can build a repeatable test suite with clear pass criteria for MongoDB, Redis, Cassandra, and Neo4j; understand the limits of each mechanism; and interpret test results without confusing **correct data** with **merely fast in a single run**.

## 2. Distinguishing the Three Guarantees

### 2.1. Indexes Solve Access Paths

Indexes help the database locate and sort data efficiently for matching queries. However, the existence of an index **does not mean** the query planner will always use it. On small datasets, a query may be optimized via a full scan; with low-selectivity filters, a scan may still be reasonable. An index also carries storage overhead and update cost on writes.

Index testing should simultaneously verify:

- **Correctness:** filtering, sorting, pagination, and result limits still return accurate data.
- **Index usability:** execution plans and stats match intent under sufficiently representative data and key distributions.
- **Resource bounds:** scanned documents/rows, processing time, write amplification, and memory do not grow abnormally.
- **Deployability:** creating the index on existing data does not encounter data conflicts or cause disruption exceeding budgets.

### 2.2. Uniqueness Constraints Are Data-Layer Invariants

Suppose an order reference identifier must be unique **within a tenant**. Checking "SELECT then INSERT" in Java is insufficient:

~~~text
Client A: check (tenant=T1, reference=R9) -> not found
Client B: check (tenant=T1, reference=R9) -> not found
Client A: INSERT -> succeeds
Client B: INSERT -> succeeds unless guarded at the datastore
~~~

Only a **unique constraint/unique index**, or a truly atomic conditional write on the contending key, resolves the race at the data layer. When defining keys, consider **tenant scope, case sensitivity, whitespace, null/missing values, Unicode normalization, and whether the key is mutable**.

### 2.3. Conditional Writes Control State Transitions

A conditional write means: "Modify the data only if the condition still holds at the moment the datastore processes it." For example:

~~~text
UPDATE order
WHERE id = O42 AND status = NEW AND version = 7
SET status = PAID, version = 8
~~~

If two processes both expect version 7, at most one process is allowed to advance the version when the condition is enforced atomically. The other process must receive a **not-applied/conflict** result and decide: re-read state, report a business conflict, or retry in a controlled manner.

**Conditional writes do not automatically guarantee idempotency.** If a request succeeds but its response is lost, re-executing a command without a `requestId` can cause an additional effect, even when the command executes atomically. Proper tests must cover this scenario.

## 3. Turning Requirements into Invariants and Test Cases

Suppose an order management service has four requirements:

| Requirement | Invariant to protect | Core test scenarios |
| --- | --- | --- |
| List orders by tenant, status, and time | Right tenant, right status, stable order, no excessive scanning | Large dataset, hot/cold keys, pagination, EXPLAIN/PROFILE |
| No two orders with the same external reference per tenant | Unique on **(tenantId, externalReference)** | Duplicate insert, cross-tenant insert, two concurrent writers inserting |
| Orders only transition per rules | Atomic status transition and version increment when version matches | Two writers with same `expectedVersion`, stale data, invalid status |
| Retries do not multiply effects | Same `requestId` produces at most one committed effect | Timeout after commit, resending `requestId` with same/different payload |

Every test must specify **inputs, initial state, operations, final invariant, and source of truth**. Do not assert only "API returned 200" or "driver threw no exception"; read data back from a source with an appropriate consistency level to verify postconditions.

When multiple databases are involved, identify the invariant's source of truth. For instance, Redis acting as a cache cannot independently prove that an order in MongoDB is durable unless the design has an explicit protocol and recovery policy.

## 4. Test Layers to Coordinate

| Test layer | Goal | Examples |
| --- | --- | --- |
| Unit test | Verify state mapping, key normalization, error handling, and Java retry policy | Duplicate key maps to a clear business error, never retried infinitely |
| Integration test | Verify real database and driver mechanisms | MongoDB unique index, Cassandra LWT, Redis `SET NX`, Neo4j constraint |
| Concurrency test | Trigger real contention across multiple threads or processes | 100 concurrent write requests targeting the same logical key |
| Query-plan/performance test | Verify index works on representative data and load | Examined/returned ratio, query latency, write amplification |
| Failure/recovery test | Verify timeouts, lost ACKs, failover, and retries | Server commits then client loses response |
| End-to-end test | Verify invariants across layers | REST API -> repository -> database -> events/projections |

**Test doubles or mocks cannot prove datastore atomicity and uniqueness.** Mocks typically execute in the exact order assumed by the test author, missing cross-instance contention, replication timing, or driver errors. Use an integration environment running **the same database type, version, and critical configuration** as production, managed via Testcontainers or isolated test infrastructure.

### Preparing Reliable Fixtures

- Use a dedicated database/schema/keyspace or namespace **per test run**, independent of execution order.
- Create indexes/constraints before running tests; verify readiness per the datastore's mechanism. For deployment changes, test building indexes on pre-existing data separately.
- Pin engine/driver versions in the test pipeline; record replication and consistency settings to interpret results accurately.
- Use synthetic data containing no real PII; seed tenant distribution, cardinality, skew, missing/null values, and hot keys.
- After each test, clean up data within the owned scope. Never wipe a shared namespace used by other tasks.
- Never equate "timeout test" with "write definitely failed"; verify final state in the datastore.

## 5. MongoDB: Testing Compound Indexes, Unique Indexes, and Conditional Writes

### 5.1. Testing a Compound Index on the Read Path

Suppose an order list screen filters by **tenantId** and **status**, newest first:

~~~javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1
});

db.orders
  .find({tenantId: "tenant-test", status: "PAID"})
  .sort({createdAt: -1})
  .limit(30)
  .explain("executionStats");
~~~

With a sufficiently large and varied test dataset, verify the query returns the right order, limit, and order count for the right tenant. Inspect statistics such as **totalDocsExamined**, **totalKeysExamined**, **nReturned**, and whether the plan uses the intended index. Execution plan shapes vary across MongoDB versions and query planners, so **avoid writing tests that simply grep for an `IXSCAN` string in the JSON and declare success**. For a well-fitted index scan, a significantly lower examined/returned ratio than baseline is a good sign, though valid queries may sometimes examine more keys than returned documents.

Additional tests: reverse sort, filter omitting status, multi-page pagination, a tenant with only a few records, a tenant with hundreds of thousands of orders, and skewed status distributions. For pagination, if records can share `createdAt`, add a stable secondary sort criterion such as **`_id`** and design the index accordingly to prevent skipped or duplicate records across pages.

**Do not hardcode thresholds like "EXPLAIN must run under 5 ms" in every CI run**, as CI speed, cache warmth, and datasets vary. Use regression alerts, scanned document counts, controlled benchmarks, and p95/p99 on a stable performance environment.

### 5.2. Unique Compound Index for Business Keys

~~~javascript
db.orders.createIndex(
  {tenantId: 1, externalReference: 1},
  {unique: true, name: "ux_tenant_external_ref"}
);
~~~

Scenarios to test:

1. Inserting **(T1, R1)** succeeds; inserting **(T1, R1)** again under another document must be rejected.
2. Inserting **(T2, R1)** is allowed if uniqueness is scoped per tenant.
3. Test missing/null `externalReference`, empty strings, case differences, and Unicode according to the chosen business rules.
4. Run two writers inserting the same key pair concurrently; expect **exactly one** write committed.
5. If legacy data already contains duplicates, test building the unique index and verify the migration detects the conflict rather than assuming index creation succeeds.

MongoDB defaults to comparison rules matching the index's **collation**; to treat case variants of an email as identical, use a normalization policy and/or appropriate collation. With compound unique indexes, null/missing handling has specifics that must be tested against your exact schema. Do not treat a unique index as a "every field is required" constraint. A **partial unique index** can restrict which documents are constrained; tests must cover documents both inside and outside the filter.

In replica sets or sharded collections, verify unique-index restrictions and shard key rules for your MongoDB version; local standalone tests do not prove all sharded behaviors.

### 5.3. Java/JUnit 5: Real Test with MongoDB

The following example assumes the runner provides **MONGO_TEST_URI** pointing to a test MongoDB instance and includes the MongoDB Java synchronous driver and JUnit Jupiter. Each test creates a dedicated temporary database; this test **does not target a production database**.

~~~java
import com.mongodb.MongoWriteException;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import com.mongodb.client.model.IndexOptions;
import com.mongodb.client.model.Indexes;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.util.Objects;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;

class MongoOrderConstraintIT {
    private static MongoClient client;
    private MongoDatabase db;
    private MongoCollection<Document> orders;

    @BeforeAll
    static void connect() {
        String uri = Objects.requireNonNull(
            System.getenv("MONGO_TEST_URI"),
            "Set MONGO_TEST_URI for the integration-test MongoDB"
        );
        client = MongoClients.create(uri);
    }

    @BeforeEach
    void createFixture() {
        String name = "it_orders_" + UUID.randomUUID().toString()
            .replace("-", "");
        db = client.getDatabase(name);
        orders = db.getCollection("orders");
        orders.createIndex(
            Indexes.compoundIndex(
                Indexes.ascending("tenantId"),
                Indexes.ascending("externalReference")),
            new IndexOptions().unique(true)
        );
    }

    @AfterEach
    void clearFixture() {
        db.drop();
    }

    @AfterAll
    static void close() {
        client.close();
    }

    @Test
    void uniqueWithinTenantButNotAcrossTenants() {
        orders.insertOne(new Document("_id", "order-a")
            .append("tenantId", "t1")
            .append("externalReference", "ref-9"));

        MongoWriteException duplicate = assertThrows(
            MongoWriteException.class,
            () -> orders.insertOne(new Document("_id", "order-b")
                .append("tenantId", "t1")
                .append("externalReference", "ref-9"))
        );
        assertEquals(11000, duplicate.getError().getCode());

        // Different tenant: still valid per the defined constraint.
        orders.insertOne(new Document("_id", "order-c")
            .append("tenantId", "t2")
            .append("externalReference", "ref-9"));
        assertEquals(2, orders.countDocuments());
    }

    @Test
    void versionMismatchMustNotOverwriteCommittedState() {
        orders.insertOne(new Document("_id", "order-x")
            .append("status", "NEW")
            .append("version", 0L));

        UpdateResult first = orders.updateOne(
            Filters.and(
                Filters.eq("_id", "order-x"),
                Filters.eq("status", "NEW"),
                Filters.eq("version", 0L)),
            Updates.combine(
                Updates.set("status", "PAID"),
                Updates.inc("version", 1L))
        );
        assertEquals(1, first.getModifiedCount());

        UpdateResult stale = orders.updateOne(
            Filters.and(
                Filters.eq("_id", "order-x"),
                Filters.eq("status", "NEW"),
                Filters.eq("version", 0L)),
            Updates.combine(
                Updates.set("status", "CANCELLED"),
                Updates.inc("version", 1L))
        );
        assertEquals(0, stale.getMatchedCount());

        Document persisted = orders.find(
            Filters.eq("_id", "order-x")).first();
        assertNotNull(persisted);
        assertEquals("PAID", persisted.getString("status"));
        assertEquals(1L, persisted.getLong("version"));
    }
}
~~~

In the uniqueness test, catch the exact exception type and error code **11000** when using the synchronous MongoDB Java Driver; do not treat connection errors or timeouts as proof the constraint works. For concurrency tests, spin up at least two concurrent clients/threads, then **read back from the database** to confirm at most one change. Sharing one `MongoClient` across threads is valid; the driver's connection pool handles concurrent access.

**Durability note:** this test verifies unique index and conditional update semantics; it does not prove an acknowledged write survives failover. That requirement needs **write concern** configuration, a replica set, and dedicated fault testing.

### 5.4. Contention Test for Two State Transitions

The conditional update above is **optimistic concurrency control (OCC)**: place the expected version in the filter and increment the version alongside the status change in one atomic document update. Concurrent tests should use a starting barrier:

~~~java
// JUnit pseudocode: repo.transition(id, expectedVersion, nextStatus)
// returns true when modifiedCount == 1, false on mismatch.
ExecutorService executor = Executors.newFixedThreadPool(2);
CountDownLatch ready = new CountDownLatch(2);
CountDownLatch fire = new CountDownLatch(1);

Callable<Boolean> pay = () -> {
    ready.countDown();
    fire.await();
    return repo.transition("order-x", 0L, "PAID");
};
Callable<Boolean> cancel = () -> {
    ready.countDown();
    fire.await();
    return repo.transition("order-x", 0L, "CANCELLED");
};

try {
    Future<Boolean> f1 = executor.submit(pay);
    Future<Boolean> f2 = executor.submit(cancel);
    assertTrue(ready.await(5, TimeUnit.SECONDS));
    fire.countDown();
    int successes = (f1.get(5, TimeUnit.SECONDS) ? 1 : 0)
                  + (f2.get(5, TimeUnit.SECONDS) ? 1 : 0);
    assertEquals(1, successes);
    assertEquals(1L, repo.readVersion("order-x"));
} finally {
    fire.countDown();
    executor.shutdownNow();
}
~~~

The pseudocode omits fixture declarations/imports and repository implementation. A barrier increases the probability of real collision, but **does not guarantee the two calls arrive at the server at the exact same instant**. Run multiple rounds with varied schedules/delays and, when needed, multiple application processes to catch races across instances. The key assertion is the postcondition in the datastore, not log ordering.

## 6. Redis: Testing Key Uniqueness and Atomic Writes

Redis has no general relational-style unique constraint across arbitrary attributes. However, **`SET` with `NX`** allows writing a key only if it does not yet exist, atomically within the Redis instance/cluster handling that key.

~~~text
SET idempotency:request-123 accepted NX EX 86400
~~~

Success means the command actually created the key; failure to create means the key already existed at execution time. **`EX 86400`** is merely an illustrative TTL (in seconds) and must be chosen based on the retry window. Once the key expires or is evicted, this mechanism no longer prevents duplicates: if the business effect must be permanently unique, a Redis TTL cannot replace a durable constraint in the source of truth.

### 6.1. Required Tests for SET NX

- Two clients running `SET NX` on the same key concurrently: under normal operation, at most one command applies.
- `SET` on an existing key must not overwrite it; retry with the same payload and a different payload to verify the idempotency policy.
- After TTL expiration, the key can be created again: tests must evaluate whether this behavior fits business requirements.
- Test eviction, restarts, persistence, and failover matching your Redis setup; **success from `SET NX` does not guarantee durability across all failures**.
- With Redis Cluster, verify key mapping/slots, especially if an operation must touch multiple keys.

### 6.2. Multi-Key Conditional Writes via Lua

If a Redis application must check inventory and record a request marker in one atomic unit, it can run a server-side Lua script:

~~~lua
-- KEYS[1]: stock:{sku-1}
-- KEYS[2]: request:{sku-1}:req-7
-- ARGV[1]: positive integer quantity
local qty = tonumber(ARGV[1])
if not qty or qty <= 0 or qty % 1 ~= 0 then
  return redis.error_reply("INVALID_QUANTITY")
end

if redis.call("EXISTS", KEYS[2]) == 1 then
  return 2 -- Request already processed previously
end

local available = tonumber(redis.call("GET", KEYS[1]) or "0")
if available < qty then
  return 0 -- Insufficient stock
end

redis.call("DECRBY", KEYS[1], qty)
redis.call("SET", KEYS[2], "RESERVED")
return 1 -- Reservation succeeded
~~~

The keys in this example share the **hash tag `{sku-1}`** so they land in the same hash slot on Redis Cluster. Validate stock data integrity (integer, not modified by external clients outside design), key-naming rules, and request payload limits. A Redis script is atomic with respect to interleaving from other commands on the same Redis server, but **must not be mistaken for a durable transaction with another database**; Redis scripts also do not provide general rollback if code errors after mutating data. Validate thoroughly before execution and govern all other write paths.

Tests must cover multiple clients sending the **same `requestId`** and **different `requestId`s**, zero stock, negative/invalid quantities, integer bounds, timeouts, failovers, and eventual replays. If Redis is only a cache, move the durable inventory deduction invariant to the authoritative business datastore with appropriate guarantees.

### 6.3. Indexes in Redis Are Usually Self-Maintained Data Models

Core Redis relies on key lookups; secondary indexes such as email -> userId mappings or sets of items by status are typically maintained by the application using keys/sets/sorted sets, or via search modules if supported. Testing such an "index" must verify that source and index updates stay synchronized per the design, with no orphan keys, no lost elements under two concurrent writers, and proper handling of TTL/eviction effects.

If two keys are modified by two separate commands and the application crashes in between, tests must expose the index-drift risk. Consider `MULTI`/`EXEC`, `WATCH`, or Lua within Redis's supported scope; in Redis Cluster, related keys must satisfy same-slot requirements for multi-key operations. Do not assume Redis has unique secondary indexes like MongoDB or Neo4j.

## 7. Cassandra: Testing Partition Keys, Indexes, and LWT

### 7.1. Do Not Confuse Indexes with Unique Constraints

In Cassandra, efficient queries are modeled around **partition keys**, clustering columns, and specific read/write workloads. Secondary indexes (such as **Storage-Attached Indexes — SAI** in supported versions/environments) serve attribute queries; they **do not make that attribute globally unique** across the table.

A query using the partition key routes directly to the right replica group without a secondary index. Testing must verify that CQL aligns with the primary key and partition distribution, avoiding **`ALLOW FILTERING`** as a band-aid for a broken data model. Measure participating partitions, partition size, tombstones, per-node latency, compaction, and read/write timeouts under representative load.

### 7.2. INSERT IF NOT EXISTS with Lightweight Transactions

Example table keyed by `requestId`, where each `requestId` is the partition key:

~~~sql
CREATE TABLE requests_by_id (
  request_id text PRIMARY KEY,
  payload_fingerprint text,
  result_status text
);

INSERT INTO requests_by_id (
  request_id, payload_fingerprint, result_status
) VALUES ('req-7', 'fingerprint-test', 'ACCEPTED')
IF NOT EXISTS;
~~~

When two writers concurrently write the same **`request_id`**, only one operation can be applied under LWT guarantees for that key scope; the other receives **`[applied] = false`** or equivalent information from the driver. Rejected operations must be handled as conflicts/idempotency, not simply network errors.

In Java Driver 4.x, you can inspect the outcome via **`ResultSet.wasApplied()`** on conditional statements:

~~~java
PreparedStatement insertOnce = session.prepare(
    "INSERT INTO requests_by_id " +
    "(request_id, payload_fingerprint, result_status) " +
    "VALUES (?, ?, ?) IF NOT EXISTS"
);

BoundStatement statement = insertOnce.bind(
    "req-7", "fingerprint-test", "ACCEPTED"
);
ResultSet result = session.execute(statement);
boolean applied = result.wasApplied();
// applied == false: inspect the existing record to decide whether
// to return an idempotent result or reject a reused requestId with a mismatched payload.
~~~

For **optimistic locking**, use a version/status column and LWT:

~~~sql
UPDATE inventory_by_sku
SET available = 9, version = 8
WHERE sku = 'sku-1'
IF version = 7;
~~~

This is only a single-write example. The application must **read the current value**, compute the new non-negative quantity, and pass the expected version; if the condition does not match, re-read and decide on a bounded retry or conflict error. Never treat a plain `SELECT` followed by an unconditional `UPDATE` as CAS.

LWT incurs cross-replica coordination overhead and is scoped per partition; **do not use LWT as a general multi-table/multi-partition transaction**, and do not expect uniqueness on a non-partition-key attribute when conflicting records spread across uncoordinated partitions. For system-wide uniqueness, you can design a separate claim table keyed by the value that must be unique, carefully handling claim-to-business-data synchronization, rollback/compensation, and mid-step failures.

### 7.3. Essential Cassandra Test Suite

| Test case | Outcome to verify |
| --- | --- |
| Two `INSERT IF NOT EXISTS` on same partition key | Exactly one write applied; final record consistent |
| Two conditional `UPDATE`s with same expected version | At most one write applied; no lost update |
| Retry when LWT outcome times out | Re-read committed decision; never assume timeout = not applied |
| Different partitions but duplicate business attribute | Do not assume uniqueness outside the designed key |
| Data concentrated into an oversized partition | Queries, compaction, and latency stay within defined thresholds |
| Slow replica or topology fault | Results match configured consistency/serial consistency |

LWT tests must run with the **replication factor, consistency level, and serial consistency** reflecting the real environment. If using TTL or batches, add tests for tombstones and partition sizes; a query returning 10 rows accurately in a tiny dataset does not prove efficiency at millions of rows.

## 8. Neo4j: Testing Uniqueness Constraints and Graph Transactions

### 8.1. Unique Constraints on Node Properties

Example of an Order business key unique by **tenantId** and **externalReference**:

~~~cypher
CREATE CONSTRAINT order_external_ref_unique IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.externalReference) IS UNIQUE;
~~~

An appropriate uniqueness constraint prevents two nodes with the same label from carrying the same combination of values **when the relevant properties are present**. If properties must be mandatory, verify property existence/node key constraints and your running edition/version; uniqueness alone does not require every node to possess all properties.

Tests:

- Creating an Order with **(T1, R1)** succeeds; creating a second node with the exact same pair fails with a driver constraint error.
- Creating **(T2, R1)** must be allowed per tenant scoping.
- Test nodes missing a property, null/missing values, and case variations per business normalization rules.
- Two concurrent sessions/transactions `CREATE` the same key pair; only one transaction commits.
- When deploying on an existing graph, verify constraint creation fails to catch existing duplicates; run migration cleanup before applying.

**`MERGE` alone does not replace a unique constraint.** Under concurrent transactions, `MERGE` needs appropriate constraints to prevent duplicates; avoid treating "`MERGE` worked in a sequential test" as proof against race conditions. Pay attention to `MERGE` match properties: putting mutable attributes inside the `MERGE` pattern can yield unintended results.

### 8.2. Conditional Updates in Graphs

Cypher expressing optimistic locking intent:

~~~cypher
MATCH (o:Order {id: $id})
WHERE o.status = 'NEW' AND o.version = $expectedVersion
SET o.status = $nextStatus,
    o.version = o.version + 1
RETURN o.id AS id, o.version AS version;
~~~

If no row is returned, either the node does not exist, the status is wrong, or the version changed. **Do not claim that every `MATCH/WHERE/SET` shape is linearizable CAS under all races**, as lock acquisition and predicate evaluation timing must be verified against execution plans, Neo4j versions, and isolation levels. For strict invariants under high contention, design an operation/locking model proven by multi-transaction concurrent tests or explicit atomic guarantees.

Neo4j supports transactions; with the Java Driver, the `Driver` is typically shared while `Session`/transactions are short-lived. Managed transactions can retry callbacks on transient errors; never place non-idempotent side effects like sending emails or charging cards inside callbacks while assuming they execute only once.

### 8.3. Testing Graph Query Efficiency

A query looking up an Order by an indexed key can align with indexes/constraints, whereas traversing thousands of relationships can explode intermediate rows. Use **`EXPLAIN`/`PROFILE`** with test data to inspect start points, index lookups, row counts after each operator, expansions/traversals, and touched relationships.

Do not enforce a rigid rule like "every `PROFILE` must contain `NodeIndexSeek`" for all queries. Evaluate query shape, data size, high-degree nodes, pagination, and result accuracy. Across versions, operator names can change; tests should focus on required properties and performance evidence rather than verbatim execution plan snapshots.

## 9. Concurrency, Fault, and Repeatability Testing Patterns

### 9.1. Concurrency Tests Must Verify Postconditions

Suppose inventory has **1** item left and **100 reservation requests** arrive from different instances. Invariants:

~~~text
initialAvailable = 1
successfulReservations <= 1
finalAvailable >= 0
initialAvailable = finalAvailable + committedReservations
~~~

Running concurrently behind a barrier widens the race window. Afterward, inspect **committed data directly**: only one `requestId` has success status, inventory is non-negative, and every failed request carries an appropriate code/meaning. Do not merely count HTTP 200 responses, as timeouts after database commit or duplicate processing can still happen.

When testing retries, the same `requestId` must return the same business result, or a clear "in progress" status per contract; a `requestId` paired with a different payload should be rejected if treated as a conflict. You may need to store an idempotency record **in the same transaction as the business effect** in an appropriately guaranteed store.

### 9.2. Testing Lost Responses After Writes

~~~text
Java client       Datastore
    |                |
    |---- write ---->|
    |                | commit succeeded
    |      X <-------| response lost
    | timeout        |
    |---- retry ---->|
    |                |
~~~

When a client times out, **you cannot infer from the timeout alone that the record was not written**. A valuable test must actively reproduce a lost response after commit (or equivalent), re-read committed state, and then retry. The test succeeds when the retry **creates no second effect** and the application returns a decision consistent with the idempotency contract.

### 9.3. Do Not Confuse Uniqueness with Durability

MongoDB unique indexes, Redis `SET NX`, Cassandra LWT, and Neo4j uniqueness constraints enforce **specific invariants at the moment of application**. An accepted write does not automatically guarantee data survives every node restart or failover. To assert durability, test against actual persistence, replication, write concern/consistency settings, and recovery policies.

### 9.4. Cross-Datastore Comparison Matrix

| Problem | MongoDB | Redis | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| Fast conditional reads | Indexes/compound indexes and `explain` | Key lookup, self-maintained secondary index or module | Primary key/partition and indexes where appropriate | Indexes/constraints and `PROFILE` |
| Blocking duplicate business keys | Unique indexes, including compound/partial | `SET NX` on the key itself; TTL/durability limits | LWT on designed partition key | Unique constraints on node properties |
| Optimistic concurrency | Atomic update with version filter | `WATCH`/`MULTI` or Lua over supported key scope | LWT `IF` condition | Transaction + proper conditions/locks, must test contention |
| Conflict signals | Duplicate key code 11000, `matchedCount = 0` | `NX` not applied or script returns failure code | `wasApplied() = false` | Constraint error or zero updated rows |
| Additional faults to test | Retryable writes, failover, sharded unique constraints | TTL, eviction, persistence, Redis Cluster | Replica timeout, serial consistency, hot partitions | Transaction retries, lock contention, clustering |

## 10. Performance Testing and Index Regression

### 10.1. Test Data Must Reflect Workload

Inserting **a few dozen records** and seeing a fast query does not prove an index is good. You need enough data for the planner to have meaningful choices, tenants of varying sizes, clustered timestamps, rare/common statuses, hot keys, and concurrent updates. Record row counts, key distributions, and engine configurations as evidence in reports.

**MongoDB:** observe **keys examined**, **docs examined**, `nReturned`, latency, and `explain`. **Neo4j:** observe operators, db hits, rows, expansions, and index usage. **Cassandra:** inspect partition counts, tombstones, read/write latency, and controlled tracing. **Redis:** measure operation latency on real keys, element counts in sets/sorted sets, memory usage, and update cost of self-maintained secondary indexes.

### 10.2. Do Not Optimize Reads Alone

Adding an index speeds up reads at the cost of updating the index on writes, consuming memory/disk, and lengthening migrations. Therefore, test **both read and write workloads**, especially bulk imports, frequent status transitions, hot data, or high-concurrency document/node creation.

If a unique constraint/index is added to an existing dataset, test pre-existing duplicates and how migrations respond. Avoid resolving errors by deleting duplicate data outside an approved business plan.

### 10.3. Evaluable Performance Criteria

For example, set a target p95 for the order-listing endpoint **under 250 ms at 200 RPS** in a fixed test environment, while keeping error rates below target and pagination accurate. Combine:

- Plan/index tests with sensible results and regression alerts on scanned data volume.
- Benchmarks after warm-up, measured repeatedly with identical dataset, load, and pool size.
- Comparison of p50/p95/p99, throughput, CPU/memory, data read volume, contention, and timeouts.
- Workload analysis after adding indexes, not just one favorable query.

Numbers like **250 ms / 200 RPS** only illustrate how to write acceptance criteria and must be tuned to real SLOs and systems. When the planner skips an index on a tiny dataset, tests should not fail solely for lacking a specific operator string.

## 11. Comprehensive Practice Plan

Build a Java service with two operations: **create an order** keyed by **(tenantId, externalReference)** and **transition order status** from `NEW` to `PAID`/`CANCELLED` by `expectedVersion`.

**Step 1 — Fixtures and constraints:** create an isolated dataset. For MongoDB/Neo4j, configure unique constraints on the exact key; for Cassandra, define the partition key and conditional insert; for Redis, document clearly what key uniqueness `SET NX` enforces and over what retention window. Seed duplicate keys, cross-tenant keys, and null/missing values per schema.

**Step 2 — Sequential tests:** create an order, attempt to recreate with the same key, create under another tenant, and verify final state. Test conditional updates with the right version and a stale version; assert exactly one write succeeds.

**Step 3 — Concurrency tests:** send at least 50 contending requests on the same business key starting together. Use multiple threads and, if possible, multiple instances. Read back from the source and verify zero duplicates or lost updates.

**Step 4 — Retry/failure tests:** inject a timeout after commit and resend `requestId`; verify the effect occurs only once. If the datastore requires high durability, repeat with appropriate replica and failover configurations.

**Step 5 — Index/plan checks:** build a large dataset with skewed tenant distributions; measure filtering/sorting/pagination results, query plans, examined/returned ratios, p95, and write overhead before and after adding indexes.

**Step 6 — Document results:** save test code, version configurations, dataset details, load conditions, invariant evidence, and untested boundaries. Clearly separate what is an integration test, a benchmark, and a fault test.

### Acceptance Criteria for Practice

| Group | Mandatory check | Pass condition |
| --- | --- | --- |
| Uniqueness | Sequential and concurrent duplicate key writes | At most one record truly committed within key scope |
| Uniqueness scope | Same reference under another tenant | Allowed if contract scopes uniqueness per tenant |
| Conditional write | Two writers with same `expectedVersion` | At most one transition succeeds; valid state/version |
| Idempotency | Lost ACK and retry with same `requestId` | No duplicated business effect |
| Index | Query on representative dataset | Correct results; reasonable plan/resources without regression past threshold |
| Fault handling | Timeout, node failover per test config | Ambiguous outcome handled and read back per contract |
| Test scope | Engine/driver/topology documented | Others can rerun and interpret results |

## 12. Common Mistakes

**Writing only unit tests with mocks:** mocks prove code calls the repository as expected; they do not prove unique indexes, LWT, or database locking mechanisms work.

**Checking "does it exist?" then INSERT:** opens a race window between the two steps. Constraints and conditional operations must be enforced at the datastore.

**Using the wrong uniqueness scope:** e.g., globally unique email when business requires per-tenant uniqueness, or vice versa. Tests must reflect the exact key scope.

**Assuming null, missing, case, and collation behave identically:** each datastore has its own rules; normalization and required-field checks must be tested.

**Seeing an exception and concluding the test passed:** timeouts, network errors, or permission errors creating an index do not prove a unique constraint works. Assert exception type, error code, and final data.

**Infinite retries after a timeout:** the server may have committed. Check `requestId`, stored outcomes, and retry limits.

**Evaluating an index from a single run on 10 records:** low latency or a full table scan on a tiny fixture proves nothing good or bad about production workloads.

**Using Redis TTL as a long-term unique constraint:** once the key expires or is evicted, behavior is no longer guarded.

**Treating a Cassandra secondary index as a unique constraint:** LWT on an appropriate key and conflict handling are required; indexes serve queries rather than enforcing uniqueness.

**Assuming Neo4j `MERGE` guarantees no duplicates under every race:** uniqueness constraints, transactions, and proper concurrency tests are required.

## 13. Self-Check Questions

1. Why is a query returning accurate results on 20 records insufficient to prove an index works on a 20-million-record table?
2. If two Java instances both observe no account exists for the same email, what mechanism must protect uniqueness in MongoDB or Neo4j?
3. Why must uniqueness be tested on **(tenantId, externalReference)** rather than `externalReference` alone?
4. When a MongoDB conditional update returns **`matchedCount = 0`**, what causes must be distinguished before retrying?
5. With Redis `SET NX` and a TTL, what happens once the TTL expires or when data is evicted? Does Redis replication replace a durability contract?
6. Why does **Cassandra LWT `IF NOT EXISTS`** on a partition key not enforce uniqueness on an arbitrary column spanning multiple partitions?
7. When Neo4j throws a unique constraint error, why must tests still read back state and account for transaction retries?
8. In a fault test, why does a write timeout not prove the transaction rolled back?
9. Besides read p95, what must you measure when adding a new index to a write-heavy workload?
10. How do tests distinguish an invariant violation error from an infrastructure error leaving an outcome temporarily indeterminate?

## 14. Practical Conclusion

Testing **indexes** verifies access-path performance under representative data; testing **uniqueness constraints** verifies business keys cannot be duplicated within their defined scope; testing **conditional writes** verifies state transitions occur only while conditions hold. All three must be combined with **concurrency, retry, fault injection, and postcondition checks** for trustworthy evidence.

In Java applications using MongoDB, Redis, Cassandra, and Neo4j, no single statement or mechanism covers every requirement. Define invariants clearly, choose datastore-appropriate primitives, run tests against real engines, and measure impacts on latency, throughput, consistency, and durability. The ultimate goal is **a system that retrieves data efficiently while never creating duplicates or invalid writes when multiple users or failures collide**.
