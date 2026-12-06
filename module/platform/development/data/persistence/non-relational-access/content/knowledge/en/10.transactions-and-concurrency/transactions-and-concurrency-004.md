# Preventing Lost Updates When Multiple Requests Modify Data Concurrently

## Learning Objectives

After this lesson, you will be able to:

- Recognize **lost updates** when two or more requests read the same old state and overwrite each other.
- Distinguish lost updates from **stale reads**, **dirty writes**, **write skew**, unique key conflicts, and duplicate writes caused by retries.
- Choose the right protection mechanism: **atomic update**, **optimistic concurrency control** (OCC), **compare-and-set** (CAS), **transaction/locking**, or a business orchestration mechanism.
- Design conditional updates in Java when using MongoDB, Redis, Cassandra, and Neo4j, while understanding each engine's real limits.
- Handle version conflicts, timeouts with unknown outcomes, retries, and idempotency without producing duplicate business effects.
- Test contention deliberately and measure conflict rates, latency, retry counts, and availability impact.

## 1. What Is a Lost Update?

In module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, Java applications read and write data via MongoDB, Redis, Cassandra, and Neo4j drivers and must evaluate consistency, transactions, scaling, and error handling. A very common bug under concurrent requests is that **two operations both read the initial state, and the later write inadvertently erases the effect of the earlier write**.

Suppose a loyalty points account has:

~~~json
{
  "accountId": "a-17",
  "tenantId": "shop-a",
  "points": 100,
  "version": 7
}
~~~

Two independent requests both want to add 10 points:

~~~text
Time          Request A                  Request B                 Database
---------     -----------------------    ------------------------  ------------
t0                                                                points = 100
t1            READ -> 100
t2                                       READ -> 100
t3            compute 100 + 10 = 110
t4                                       compute 100 + 10 = 110
t5            WRITE 110                                           points = 110
t6                                       WRITE 110                 points = 110

Expected: 120 points
Actual: 110 points  -> one addition was lost
~~~

This is a lost update caused by **read–modify–write** (*read → compute in memory → write back*) without concurrency control. Both writes may report success, yet the business state is wrong because one change vanished.

### 1.1. Two Cases to Distinguish

**Two requests modifying the same field:** A changes `status` to `PAID`, B changes `status` to `CANCELLED`, both starting from `status=NEW`. Without checking the expected state, the later write can win even if the transition is invalid.

**Two requests modifying two different fields:** A changes `note`, B changes `shippingAddress`. If both replace **the entire document** based on old snapshots, B can overwrite A's `note` even though B never intended to touch `note`.

~~~text
Initially:
  status=NEW, note="A", version=4

Request 1 reads v4: wants note="B"
Request 2 reads v4: wants status=PAID

Request 1 replace -> status=NEW,  note="B", version=5
Request 2 replace -> status=PAID, note="A", version=5
                                      ^ lost Request 1's change
~~~

A **partial update** modifying only `status` or `note` can avoid overwriting unrelated fields, yet **does not by itself prevent conflicts** if both requests touch the same field or an invariant spans multiple fields.

### 1.2. Lost Update Is Not Every Concurrency Anomaly

| Phenomenon | Example | Typical mitigation |
| --- | --- | --- |
| **Lost update** | Two requests add 10, total increases by only 10 | Atomic increment, CAS/version, locks |
| **Stale read** | Reading a replica still shows old state | Fresh read path, causal/session consistency |
| **Dirty write** | Overwriting changes from an uncommitted transaction | Transactions/locking with appropriate isolation |
| **Write skew** | Two transactions modify two different records and break a shared constraint | Strong enough transaction isolation or invariant protection |
| **Duplicate side effect** | Retry after timeout charges money twice | Idempotency key, outcome reconciliation |
| **Uniqueness conflict** | Two users register the same asset code | Unique constraint, conditional insert |

These issues can appear together. For example, using CAS to prevent lost updates on a single document may not protect the invariant "at least one doctor on call" spanning **two records**.

## 2. Why Strong ACKs and Replication Do Not Solve Lost Updates

A database can write successfully to multiple replicas and still persist **the wrong value**.

~~~text
Request A: reads points=100, writes 110, achieves quorum ACK
Request B: reads points=100, writes 110, achieves quorum ACK

All replicas may eventually store points=110.
The system replicated very consistently ... a wrong business result.
~~~

**Write concern / consistency level** answers *how many nodes or what conditions must acknowledge a write*. **Concurrency control** answers *whether the write request is still valid against current state at execution time*.

Therefore:

- MongoDB `w:"majority"` does not automatically compare `version`.
- Cassandra `QUORUM` on regular writes does not turn writes into CAS.
- Redis `WAIT` does not make a `GET` → compute in Java → `SET` sequence atomic.
- A Neo4j transaction committing successfully does not mean business conditions were checked at the right moment or over the right data scope.

To protect updates, you need an **appropriate conditional write or atomic operation mechanism**, not merely more replica acknowledgments.

## 3. Three Foundational Strategies

### 3.1. Server-Side Atomic Updates

If the requirement is "add 10," a good approach is usually letting the database execute an **increment** directly against the current value instead of pulling the old number into Java to compute:

~~~text
WRONG: GET current -> add 10 in Java -> SET
RIGHT for a standalone increment: atomic_increment(10) where the value lives
~~~

Corresponding mechanisms:

- MongoDB: `$inc: {points: 10}` in a single operation on the document.
- Redis: `INCRBY points:key 10` or `HINCRBY` on a hash.
- Cassandra: counter columns/tables have specific semantics; do not use them casually as financial counters.
- Neo4j: increment the property inside a transaction with appropriate write locking.

**Benefit:** multiple valid additions do not have to contend on "read v7 then demand v8." **Limitation:** an increment is not automatically idempotent if the client retries a request after a timeout; applying one addition twice is still wrong.

### 3.2. Optimistic Concurrency Control (OCC) Using Version

Each entity holds a `version`, e.g., `7`. The caller reads version 7 and sends:

~~~text
UPDATE entity
SET status=PAID, version=8
WHERE id=o-17 AND version=7
~~~

At **the moment the database processes the write**, the condition must be checked **atomically with the modification**:

1. If `version=7` still holds, apply the change and increment the version.
2. If it is already `version=8`, do not overwrite; return a controlled conflict result.
3. The losing request must re-read the data before deciding whether to retry, merge, or return an error.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant DB as Database
    participant B as Request B
    A->>DB: READ version=7
    B->>DB: READ version=7
    A->>DB: UPDATE if version=7 -> version=8
    DB-->>A: Applied, newVersion=8
    B->>DB: UPDATE if version=7 -> version=8
    DB-->>B: Not applied / conflict
    B->>DB: READ latest version=8
    DB-->>B: Current state
~~~

**Important:** writing `if (loaded.version == expected)` in Java and then calling an unconditional write command **is not enough**. Another request can change the version between the two steps; this is a **time-of-check to time-of-use (TOCTOU)** vulnerability.

### 3.3. Pessimistic Concurrency: Lock Before Modifying

For high-contention data or invariants that must read multiple records, a transaction can acquire an **exclusive/write lock** so other transactions wait, or use an appropriate isolation level. The trade-off is contention risk, timeouts, deadlocks, and lower throughput.

There is no universal `SELECT ... FOR UPDATE` API across all NoSQL stores. MongoDB, Redis, Cassandra, and Neo4j offer different primitives; choose based on the backend's **actual capabilities**, rather than using an abstraction named `lock()` to mask an operation lacking equivalent guarantees.

## 4. Designing Safe Update Contracts in Java

### 4.1. Domain Model and Commands

Java 17 example:

~~~java
import java.util.UUID;

record TenantId(String value) {
    TenantId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing tenantId");
        }
    }
}

record OrderId(UUID value) {
    OrderId {
        if (value == null) {
            throw new IllegalArgumentException("Missing orderId");
        }
    }
}

record ChangeOrderStatus(
        TenantId tenant,
        OrderId id,
        String expectedStatus,
        String nextStatus,
        long expectedVersion,
        String operationId) {}

sealed interface ChangeOutcome
        permits ChangeApplied, ChangeRejected, ChangeUncertain {}

record ChangeApplied(long newVersion) implements ChangeOutcome {}
record ChangeRejected(String reason) implements ChangeOutcome {}
record ChangeUncertain(String operationId) implements ChangeOutcome {}

interface OrderCommandPort {
    ChangeOutcome changeStatus(ChangeOrderStatus command);
}
~~~

`ChangeRejected` can carry `NOT_FOUND`, `STALE_VERSION`, or `INVALID_TRANSITION` per its own contract, rather than exposing raw driver error strings to the API. `ChangeUncertain` is for writes that timed out or lost connection **after potentially being sent**, not proof that the write failed.

A safe command should explicitly specify:

- **Scope:** tenant and resource authorized for modification.
- **Intent:** change status, add points, edit notes, or clear a field.
- **Condition:** expected version and/or valid prior state.
- **Outcome:** applied, conflict, not found, or indeterminate.
- **Retry identifier:** stable operation/idempotency key.

### 4.2. Version and ETag at the API Layer

HTTP example:

~~~http
GET /api/orders/550e8400-e29b-41d4-a716-446655440000

HTTP/1.1 200 OK
ETag: "order-v7"
Content-Type: application/json

{"status":"NEW","version":7}
~~~

~~~http
PATCH /api/orders/550e8400-e29b-41d4-a716-446655440000
If-Match: "order-v7"
Content-Type: application/json

{"status":"PAID"}
~~~

The server maps the `If-Match` condition into an atomic write condition. When the ETag mismatches, **HTTP 412 Precondition Failed** is generally appropriate; for business-state conflicts or other API policies, **409 Conflict** may be used. When a client omits a required precondition, an API can return **428 Precondition Required**.

An ETag must accurately represent the version of **the resource published by the API**, not just a `version` number attached arbitrarily when representation and caching semantics differ. In multi-tenant systems, ETags do not replace authorization; the tenant must come from the security context and be included in the update predicate.

### 4.3. Not Every Conflict Should Be Retried Automatically

If user A edits `shippingAddress` and user B edits `status`, merging unrelated fields after re-reading might be considered. But if both change `status`, automatically retrying the old command can break the state machine.

Example:

~~~text
NEW -> PAID -> SHIPPED
NEW -> CANCELLED

Request A: NEW -> PAID (succeeds)
Request B: NEW -> CANCELLED (loses version race)
~~~

You must not re-read `PAID` and automatically transition it to `CANCELLED` if business rules forbid canceling a paid order. You must **re-evaluate the invariant** against the new state and potentially ask the user to decide.

## 5. MongoDB: Conditional and Atomic Single-Document Updates

### 5.1. Classic Mistake: Reading Then Unconditionally Calling `replaceOne`

Incorrect example:

~~~java
// Anti-pattern: snapshot may be stale by the time replace runs.
Document old = orders.find(Filters.eq("_id", orderId)).first();
long points = old.getLong("points");
old.put("points", points + 10);
orders.replaceOne(Filters.eq("_id", orderId), old);
~~~

Two requests both reading `points=100` can both replace it with `110`. Calling `replaceOne` with the full snapshot can also overwrite other fields the request never meant to modify.

### 5.2. For Counters: `$inc` Instead of Read–Modify–Write

~~~javascript
db.accounts.updateOne(
  { _id: "a-17", tenantId: "shop-a" },
  { $inc: { points: 10 } }
);
~~~

For a single document, `$inc` is an atomic update operation; two independent commands adding 10 can bring points from 100 to 120 without losing an update from reading the old value.

**However:** if one command is applied by the server and the response is lost, an unprotected client retry of `$inc` can make **the same request** increment twice. If points affect money or entitlements, design an event ledger or idempotency table with dedicated constraints rather than relying on `$inc` alone.

### 5.3. For Status: Filter on `version` and Prior State

Assume document:

~~~javascript
{
  _id: "550e8400-e29b-41d4-a716-446655440000",
  tenantId: "shop-a",
  status: "NEW",
  version: NumberLong(7)
}
~~~

Atomic conditional update:

~~~javascript
db.orders.updateOne(
  {
    _id: "550e8400-e29b-41d4-a716-446655440000",
    tenantId: "shop-a",
    status: "NEW",
    version: NumberLong(7)
  },
  {
    $set: { status: "PAID" },
    $inc: { version: NumberLong(1) }
  }
);
~~~

`matchedCount == 1` indicates the statement's condition matched a document. `matchedCount == 0` can mean **non-existent ID, different tenant, changed status, or stale version**; the adapter must not blindly collapse all cases into 404.

Nor does `modifiedCount` automatically substitute for `matchedCount`: a `$set` to the existing value can match without changing a field; the example above also includes `$inc version`, so a matching operation increments the version. Use the right signal and pay attention to specific update pipeline/driver mechanics.

### 5.4. Java Sync Driver: Returning the New Snapshot With `findOneAndUpdate`

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.FindOneAndUpdateOptions;
import com.mongodb.client.model.ReturnDocument;
import com.mongodb.client.model.Updates;
import java.util.Optional;
import org.bson.Document;
import org.bson.conversions.Bson;

final class MongoOrderWriter {
    private final MongoCollection<Document> orders;

    MongoOrderWriter(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    Optional<Document> changeStatus(
            TenantId tenant, OrderId id,
            long expectedVersion,
            String expectedStatus, String nextStatus) {
        Bson condition = Filters.and(
                Filters.eq("_id", id.value().toString()),
                Filters.eq("tenantId", tenant.value()),
                Filters.eq("version", expectedVersion),
                Filters.eq("status", expectedStatus));

        Document after = orders.findOneAndUpdate(
                condition,
                Updates.combine(
                        Updates.set("status", nextStatus),
                        Updates.inc("version", 1L)),
                new FindOneAndUpdateOptions()
                        .returnDocument(ReturnDocument.AFTER));

        return Optional.ofNullable(after);
    }
}
~~~

This uses Java 17 with the MongoDB Sync Driver. The example expects `_id` stored as a **UUID string** and `version` in a suitable integer type; configure the appropriate codec if using BSON UUIDs. Validate state transitions and actor permissions before invoking the adapter. `Optional.empty()` here means **no document satisfied the full update predicate**, not that the order definitely does not exist.

`findOneAndUpdate` operates on a single document and can return the **post-operation** state simultaneously; this avoids a separate `read` that could observe a newer version from a subsequent request.

### 5.5. Preventing Lost Updates With Full Replacement

When you genuinely need to replace an entire document, use `replaceOne` with a version predicate and build a **complete replacement document**:

~~~javascript
db.orders.replaceOne(
  { _id: "o-17", tenantId: "shop-a", version: 7 },
  {
    _id: "o-17",
    tenantId: "shop-a",
    status: "PAID",
    note: "Morning delivery",
    tags: ["priority"],
    version: 8
  }
);
~~~

Do not pass raw request JSON containing arbitrary fields straight into a replacement. Preserve `_id`, tenant, timestamps, and server-owned fields; any field omitted from the replacement will be lost. `upsert` should typically be disabled for "edit existing entity" operations; if enabled improperly, a version mismatch can cause the system to attempt inserting an unintended document.

### 5.6. Multiple Documents: Understand Transaction Limits

MongoDB guarantees atomicity at **one document** for eligible write operations. If the business logic needs to transfer points between two accounts:

~~~text
Account A: -50 points
Account B: +50 points
~~~

Two separate `$inc` commands do not form a transaction, even though each command is atomic. A MongoDB multi-document transaction can be used when system requirements, topology, and version allow, managing conflicts/commits and retries per the driver contract.

When the driver retries a transaction callback due to transient errors, **do not send emails, call payment gateways, or write to Redis directly inside the callback if those effects are not idempotent**. Record the intent/event in the same source transaction via an outbox, then process external systems after commit.

## 6. Redis: WATCH/MULTI, Lua, and Atomic Increments

### 6.1. Redis Strings: GET Then SET Risks Lost Updates

~~~redis
GET points:shop-a:a-17
# "100"
SET points:shop-a:a-17 110
~~~

Two clients both reading `100` can both SET `110`. Although **each Redis command executes atomically**, a **multi-command sequence** of `GET` → compute in Java → `SET` is not automatically atomic.

### 6.2. For Increments: Use `INCRBY`

~~~redis
INCRBY points:shop-a:a-17 10
~~~

For integer counters in Redis, `INCRBY` updates based on the current value in **a single command**, avoiding read/compute/write lost updates. For hashes:

~~~redis
HINCRBY account:shop-a:a-17 points 10
~~~

Verify integer domain bounds, whether existing values are valid numeric strings, and TTL handling when keys are created/updated. If the command can be re-executed after a timeout, the same operation will add twice without idempotency.

### 6.3. WATCH + MULTI/EXEC: Optimistic Transactions

A pattern for updating an entire JSON string:

~~~text
WATCH account:shop-a:a-17
GET account:shop-a:a-17

Java parses JSON, checks version=7,
builds new payload with version=8.

MULTI
SET account:shop-a:a-17 <new-json> KEEPTTL
EXEC
~~~

**Meaning:** if the key was modified while WATCH was active before `EXEC`, the transaction is aborted due to conflict. The application must detect that `EXEC` did not execute and decide whether to re-read or return a conflict.

Notes:

- `WATCH` must run on the exact **connection** executing the transaction; do not use a connection pool in a way that loses context.
- `KEEPTTL` is an option on supported Redis versions; without it, a normal `SET` can **clear any existing TTL**.
- Redis transactions preserve ordering and atomic execution of queued commands per Redis semantics, yet **have no full relational-DB-style rollback** if a command inside `EXEC` hits a runtime error.
- In Redis Cluster, multi-key commands must follow hash-slot rules; concurrency control across shards is not automatic.

### 6.4. Lua CAS on a Hash

A script can **compare the version and update status** within the same Redis-side operation:

~~~lua
-- KEYS[1]  = account/order hash key
-- ARGV[1]  = expectedVersion, as string
-- ARGV[2]  = newStatus

local key = KEYS[1]
if redis.call('EXISTS', key) == 0 then
    return -1  -- Key does not exist
end

local current = redis.call('HGET', key, 'version')
if current ~= ARGV[1] or tonumber(current) == nil then
    return 0   -- Version conflict or missing/invalid version
end

local newVersion = redis.call('HINCRBY', key, 'version', 1)
redis.call('HSET', key, 'status', ARGV[2])
return newVersion
~~~

Invoke the script (after loading or via EVAL):

~~~redis
EVAL "<lua-source>" 1 order:shop-a:o-17 7 PAID
~~~

Results:

- `-1`: key does not exist.
- `0`: version mismatch or invalid version data.
- Positive integer: new version if the operation succeeded.

This example operates on **a single hash key** only. Validate key, status, version type, and TTL policy in the application layer. If the hash is a cache while MongoDB is the authoritative source, CAS in Redis **does not resolve** conflicts on the source data.

### 6.5. Why Redis Locks Are Not a Universal Solution

The pattern `SET lock:resource <random-token> NX PX <ttl>` is often used to limit concurrent workers, yet has limitations:

1. A lock-holding client can pause longer than the TTL; the lock expires and another client proceeds.
2. The old client can wake up and write after losing lock ownership.
3. Unconditionally deleting the lock with `DEL` lets an old client delete another client's new lock.
4. Asynchronous failover/replication has scenarios where a lock cannot be assumed to act as an absolute distributed mutex.

If using locks, require a unique ownership token and delete with **atomic token comparison**; when writing to external systems, you may need a **monotonically increasing fencing token** actively checked by the write target. Redis locks should not be the sole protection layer for money, inventory, or unique identifiers.

## 7. Cassandra: LWT Instead of Ordinary Read–Modify–Write

### 7.1. Ordinary Writes and Timestamps Are Not CAS

Cassandra distributes data by partition, resolves concurrent values, and can use cell-level timestamps. If two clients read an old version and issue regular `UPDATE` statements, setting consistency level `QUORUM` **does not stop** one write from overwriting the other.

~~~sql
CREATE TABLE orders_by_id (
    tenant_id text,
    order_id uuid,
    status text,
    version bigint,
    PRIMARY KEY ((tenant_id, order_id))
);
~~~

Two regular statements, even when quorum-ACKed:

~~~sql
UPDATE orders_by_id
SET status = 'PAID', version = 8
WHERE tenant_id = 'shop-a'
  AND order_id = 550e8400-e29b-41d4-a716-446655440000;

UPDATE orders_by_id
SET status = 'CANCELLED', version = 8
WHERE tenant_id = 'shop-a'
  AND order_id = 550e8400-e29b-41d4-a716-446655440000;
~~~

Both statements omit the condition **current version must be 7**. Final resolution follows timestamp/replica rules, not the application's state rules. Even `version=8` on both writes tells you nothing about which transition occurred.

### 7.2. LWT: Write Only When the Condition Still Holds

CQL provides **lightweight transactions** (LWT) via conditional operations:

~~~sql
UPDATE orders_by_id
SET status = 'PAID', version = 8
WHERE tenant_id = 'shop-a'
  AND order_id = 550e8400-e29b-41d4-a716-446655440000
IF version = 7;
~~~

The result includes the `[applied]` flag:

| `[applied]` | Meaning |
| --- | --- |
| `true` | Condition was met and the update was applied per LWT semantics |
| `false` | Condition failed; e.g., version changed or state did not match |
| No result due to timeout/network error | Outcome is **indeterminate**, must not be assumed `[applied]=false` |

LWT uses a stronger coordination protocol than regular writes and incurs latency/throughput costs. Use it for invariants that genuinely need compare-and-set, rather than overusing it for every IoT measurement or append-only record.

### 7.3. Java Driver 4: Checking `[applied]`

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.UUID;

final class CassandraOrderWriter {
    private final CqlSession session;
    private final PreparedStatement update;

    CassandraOrderWriter(CqlSession session) {
        this.session = session;
        this.update = session.prepare("""
            UPDATE orders_by_id
            SET status = ?, version = ?
            WHERE tenant_id = ? AND order_id = ?
            IF version = ?
            """);
    }

    boolean tryChange(
            String tenant, UUID orderId,
            long expectedVersion, String newStatus) {

        BoundStatement statement = update.bind(
                newStatus,
                expectedVersion + 1,
                tenant, orderId, expectedVersion)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);

        Row row = session.execute(statement).one();
        if (row == null) {
            throw new IllegalStateException("No LWT result returned");
        }
        return row.getBoolean("[applied]");
    }
}
~~~

This example targets Apache Cassandra Java Driver 4, assuming a single datacenter with RF and availability suitable for `LOCAL_QUORUM`/`LOCAL_SERIAL`. `LOCAL_SERIAL` governs the consensus phase of LWT; it is **distinct from** the regular consistency level of ordinary reads/writes.

An LWT can time out after the proposal was already accepted, so `tryChange` should be wrapped with error classification and **operation ID reconciliation** if the application intends to retry. `false` alone does not distinguish a missing entity from a stale version; query appropriately per security policy.

### 7.4. Counters Are Unsuitable for Simulating Financial Transactions

Cassandra has a counter type with its own semantics and constraints. Counter updates do not behave like regular columns and **should not be treated as idempotent** when retrying after a timeout. In metering workloads where approximate counts or source-side deduplication are acceptable, they can work; for exact financial/inventory tracking, use an appropriate business model instead.

### 7.5. One CAS Does Not Protect the Whole System

An LWT on `orders_by_id` only protects the condition within the supported scope of that operation. If the same use case also writes `orders_by_customer_day` or another projection, you cannot infer that all steps commit atomically as a shared ACID transaction. Design must separate:

- The **source record protecting invariants**.
- Query-driven replicated read tables.
- Change events and retryable/idempotent consumers.
- Reconciliation/rebuild tools when projections drift.

## 8. Neo4j: Transactions and Write Locks on Nodes

### 8.1. Graphs Can Lose Updates on Read-Then-Write

Suppose a node is:

~~~cypher
CREATE (o:Order {
  tenantId: 'shop-a',
  uid: 'o-17',
  status: 'NEW',
  version: 7
});
~~~

If two sessions read `version=7` and execute two `SET o.status = ...` statements without proper concurrency predicates, one status can overwrite the other.

Neo4j provides transactions, write locks on objects, and deadlock detection/retry mechanisms. However, **simply wrapping read–write statements inside a transaction is not enough to guarantee a multi-record business condition always holds** if isolation and lock acquisition timing are inadequate. You must actively place invariant checks at the right point.

### 8.2. Incrementing Version Under a Lock, Then Checking the Condition

For a node with an integer `version`, you can use a `version` update depending on **the current value of the property being written** to ask the engine to lock the node while modifying it. Cypher example:

~~~cypher
MATCH (o:Order {tenantId: $tenantId, uid: $orderId})
SET o.version = o.version + 1
WITH o
WHERE o.version = $expectedVersion + 1
SET o.status = $newStatus
RETURN o.version AS newVersion;
~~~

**Mandatory requirement:** run this statement **inside a transaction**, check whether a record is returned, and **roll back the entire transaction if no record is returned**. Allowing auto-commit when `WHERE` fails could increment the version without changing status — a bug.

The expression `SET o.version = o.version + 1` is chosen deliberately so reading and updating the property on the same node fall under Cypher's write-lock acquisition behavior. Locking/transaction details must be verified on your specific Neo4j version. Do not casually rewrite the query as `MATCH ... WHERE o.version = expected SET ...` and assume the condition is re-checked after lock acquisition in every scenario.

### 8.3. Java Neo4j Driver: Rolling Back on Conflict

Illustrative example using the Java Driver's managed transaction `executeWrite`:

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.Values;
import java.util.List;

final class Neo4jOrderWriter {
    private final Driver driver;

    Neo4jOrderWriter(Driver driver) {
        this.driver = driver;
    }

    long changeStatus(
            String tenantId, String orderId,
            long expectedVersion, String nextStatus) {

        try (Session session = driver.session()) {
            return session.executeWrite(tx -> {
                var records = tx.run("""
                    MATCH (o:Order {tenantId: $tenantId, uid: $orderId})
                    SET o.version = o.version + 1
                    WITH o
                    WHERE o.version = $expectedVersion + 1
                    SET o.status = $nextStatus
                    RETURN o.version AS newVersion
                    """,
                    Values.parameters(
                        "tenantId", tenantId,
                        "orderId", orderId,
                        "expectedVersion", expectedVersion,
                        "nextStatus", nextStatus))
                    .list();

                if (records.isEmpty()) {
                    throw new ConcurrentUpdateException(
                            "Order not found or version changed");
                }
                return records.get(0).get("newVersion").asLong();
            });
        }
    }
}

final class ConcurrentUpdateException extends RuntimeException {
    ConcurrentUpdateException(String message) {
        super(message);
    }
}
~~~

When the callback throws an exception because no records were returned, **the transaction must roll back** the `version` increment. On success, the transaction commits both the version and status updates together. In production, route write sessions to the proper database, set transaction timeouts, check tenant permissions and constraints, and handle missing-entity cases separately if needed.

Managed transactions may **re-run the callback** on transient errors per driver policy. Do not send emails, invoke external HTTP services, or write to other systems directly inside the callback if those side effects are not idempotent. Nor can you replace a single locked transaction with two statements executed on separate sessions and expect atomicity.

### 8.4. Multiple Nodes/Relationships: Protecting Invariants at the Right Scope

For example, an employee may handle at most 10 active orders. Querying `COUNT` of `ASSIGNED_TO` relationships and then creating a new relationship in two concurrent transactions can both see `9`, both add an order, and end up with `11`.

This is an invariant over **a set of relationships**, which cannot be solved solely by CAS on the Order node if the aggregate limit belongs to the employee. Possible approaches:

- Store a counter/version on the Employee node and update it under lock inside the same transaction that creates the relationship.
- Use a transaction that locks a node representing the shared resource before checking and updating.
- Design the cap in a source with suitable CAS capabilities; monitor/reconcile if building a projection.

Similarly, "one order cannot have two assignees" requires structural/transactional design and handling relationship-creation contention. **`MERGE` alone does not replace every kind of lock or uniqueness constraint** for complex graph invariants.

## 9. Choosing a Strategy by Business Characteristics

| Use case | Contention pattern | Strategy to consider | Limits to handle |
| --- | --- | --- | --- |
| Increment view counts | Many requests incrementing concurrently | Atomic increment | Not automatically idempotent on retry |
| Change order status | Two actors modifying the same field | Version + transition check | Conflicts require a business decision |
| Edit multi-field profile | Two UIs holding stale snapshots | Explicit field PATCH + version/ETag | PATCHing different fields can still collide on invariants |
| Reserve business code | Two requests creating the same code | Unique constraint / insert-if-absent | Uniqueness does not equal idempotency |
| Deduct inventory | Multiple buyers for the same SKU | Atomic conditional decrement / CAS | Guard against negative stock, retries, and authoritative source |
| Transfer balance between two accounts | Multi-entity writes that must go together | Appropriate transaction or reconcilable workflow | No default cross-store transactions |
| Allocate slots/seats | Two requests picking the same resource | Conditional claim, lock/version, uniqueness constraint | Post-claim timeouts can be indeterminate |
| Record IoT readings | Many append-only sources | Stable event ID, insert/dedup as required | No need to lock the whole device |
| Add graph relationships | Two requests modifying the same subgraph | Transaction + invariant-scoped locking | Fan-out, deadlocks, constraints |

### 9.1. CAS Does Not Always Have to Use a Numeric Version

A condition can rely on the previous state:

~~~text
Only allow:
  WHERE status = NEW
  SET status = PAID
~~~

If all updates to an entity affect the same invariant, a whole-entity `version` is easy to manage. For independent fields, **field-level versions** or controlled merging can reduce unnecessary conflicts, at the cost of extra complexity. Do not split versions solely to reduce conflict rates if a shared invariant spans those fields.

### 9.2. Optimistic or Pessimistic?

**Optimistic:** fits when conflicts are relatively rare, operations are short, and returning 409/412 or asking the user to reload is acceptable. Main cost is retry/rework upon conflict.

**Pessimistic:** fits when contention is high, side effects are hard to reverse, or an invariant requires holding modification rights briefly. Costs include wait times, deadlocks, reduced parallelism, and handling lock/timeout errors.

Do not replace pessimistic locking with "read then sleep 100 ms" or an in-process Java lock: when running multiple application instances, local locks cannot coordinate across instances.

## 10. Timeouts, Retries, ABA, and Idempotency

### 10.1. Timeouts Do Not Confirm Write Failure

~~~mermaid
sequenceDiagram
    participant Client as Java service
    participant DB as Database
    Client->>DB: CAS version=7 -> 8
    DB->>DB: Update succeeds
    DB--xClient: Response lost
    Note over Client: Timeout, outcome unknown
    Client->>DB: Retry with same expectedVersion=7
    DB-->>Client: Conflict, current version=8
~~~

On retry, a conflict result **does not prove the first operation never succeeded**. The first request itself may have bumped the version to 8. Depending on the use case, the client must look up by `operationId`/idempotency key or check source state to tell whether its own request was applied or another request modified the data.

Seeing an expected final state is not always enough to prove an effect happened exactly once. For example, a transfer could have been reversed by another operation. For sensitive operations, you need **operation-level evidence**, not just final-value comparison.

### 10.2. The ABA Problem

Suppose you rely on `status = NEW`:

~~~text
Initial read: NEW
Someone else: NEW -> PAID -> NEW
Old client:   sees NEW, assumes data never changed
~~~

This is the **ABA** problem: the same value reappears even though intermediate transitions happened. A monotonically increasing `version` (or suitable generation token) detects the modification history even if the field value returns to what it was.

Never decrement or reset `version` back to an earlier value during cache rebuilds or migrations. If using an integer, pick a wide enough type and have an overflow-avoidance policy; never silently wrap around to 0. When deleting and recreating a record with the same ID, consider a **generation ID** so an old entity's version is never confused with the new entity's.

### 10.3. Idempotency Must Be Checked Where the Invariant Is Protected

For a payment request:

~~~http
POST /orders/o-17/pay
Idempotency-Key: pay-shop-a-o-17-20261129
~~~

A design can store an operation record containing tenant, operation ID, payload fingerprint, status, and result. When a duplicate request arrives:

- If **already completed** with the same fingerprint, return the previous result.
- If **in progress**, return the corresponding status or wait within the deadline.
- If **same key with different payload**, reject to avoid ambiguity.
- If **outcome unknown**, reconcile against the source system or payment partner.

Idempotency keys must be properly scoped, persisted durably commensurate with risk, and cannot reside solely in a single Java instance's memory. A short-TTL Redis key can assist coordination, but is insufficient on its own to prove a financial action occurred only once.

### 10.4. Retries Require Budgets and Error Classification

| Reason | Retry immediately? | Handling |
| --- | --- | --- |
| Version conflict | Usually not blindly | Re-read and re-evaluate the invariant |
| Duplicate business key | Not automatically | Reconcile entity creation intent |
| Transient transaction error | Possible | Bounded driver retry, callback free of external side effects |
| Timeout after sending write | Unknown | Look up operation; idempotent retry if proven safe |
| Data mapping/schema mismatch | No | Fix data or migration |
| Redis cache unavailable | Depends if critical or auxiliary | Bounded fallback, circuit breaker |

Cap overall deadlines, backoff with jitter, attempt counts, and concurrency. When a backend slows down, uncontrolled retries can trigger a **retry storm**, making contention and lost updates harder to diagnose.

## 11. Invariants Spanning Multiple Records and Multiple Stores

### 11.1. Write Skew: More Than Just Lost Updates

For example, **at least one doctor must remain on call**. Two records exist: `doctorA.onCall=true`, `doctorB.onCall=true`:

~~~text
Transaction A reads: A=true, B=true
Transaction B reads: A=true, B=true

A updates A=false
B updates B=false

Result: both leave call duty, breaking the invariant.
~~~

The two transactions modify **two different records**, never overwriting the same field. Separate CAS/version checks on A and B could both succeed. This is **write skew** under certain isolation models; you must guard the invariant at a shared coordination point, or use sufficiently strong isolation/constraints.

### 11.2. One Local Transaction Does Not Span Four Stores

Suppose:

~~~mermaid
flowchart LR
    API[Order service] --> Source[(MongoDB source)]
    Source --> Outbox[(Outbox in same source tx)]
    Outbox --> Worker[Event dispatcher]
    Worker --> Cache[(Redis cache)]
    Worker --> Timeline[(Cassandra projection)]
    Worker --> Graph[(Neo4j graph)]
~~~

MongoDB can commit order state together with an outbox record inside an appropriate transaction; a worker then updates Redis, Cassandra, and Neo4j. **Those downstream steps are not in the same transaction** as MongoDB.

To avoid losing updates or inverting order in projections:

1. Each event needs a stable ID, `entityId`, `tenantId`, **version**, and change type.
2. Consumers must ignore already-processed events or events with a version **older** than the materialized state.
3. If events go missing, support source lookup/rebuilding and reconciliation.
4. Do not treat successfully publishing a message as proof that every consumer has processed it.
5. Deletes, tenant moves, or key changes require dedicated handling rather than simple field updates from late events.

### 11.3. Controlling Scope via Aggregate Boundaries

A domain-design tip is placing data that must change atomically within **the same aggregate** when sensible. For example, stock count and the "non-negative inventory" condition can live on one source record, enabling an atomic conditional decrement.

However, do not cram an entire e-commerce system into one document or one Redis key solely for atomicity. Oversized documents, hot partitions, or high-fan-out graph nodes become bottlenecks. Balance invariant scope, load partitioning, scalability, and transaction mechanisms.

## 12. Deliberate Contention Testing

Sequential read/write tests rarely uncover lost updates. A test must force two actors to **observe the same stale version**, then attempt to write nearly simultaneously.

### 12.1. Barrier Test Design

~~~text
Worker A                        Worker B
--------                        --------
READ version = 7                READ version = 7
      |                               |
      +--------- BARRIER -------------+
      |                               |
UPDATE if version=7             UPDATE if version=7
      |                               |
      +---------- JOIN ---------------+

ASSERT:
  Exactly one update satisfies the condition.
  Final version = 8.
  No losing change overwrites the winning change.
~~~

For atomic additions of **two different operations**, expect both to succeed and the final value to increase by 20. For **the same operation being retried**, expect an increase of only 10 if the contract mandates idempotency.

### 12.2. Contract-Level JUnit Test Example

This is a test outline using a real repository implementation; you cannot use a mock of the repository itself to prove atomicity:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

abstract class ConcurrentChangeContractTest {
    protected abstract ConditionalOrderRepository repository();

    @Test
    void onlyOneWriterMayWinSameVersion() throws Exception {
        ConditionalOrderRepository repo = repository();
        assertNotNull(repo, "Supply real test repository in fixture");
        repo.create("o-17", "NEW", 7L);

        var ready = new CountDownLatch(2);
        var go = new CountDownLatch(1);
        var wins = new AtomicInteger();
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            Callable<Void> a = () -> {
                ready.countDown();
                go.await();
                if (repo.changeIfVersion("o-17", 7L, "PAID")) {
                    wins.incrementAndGet();
                }
                return null;
            };
            Callable<Void> b = () -> {
                ready.countDown();
                go.await();
                if (repo.changeIfVersion("o-17", 7L, "CANCELLED")) {
                    wins.incrementAndGet();
                }
                return null;
            };
            Future<Void> fa = pool.submit(a);
            Future<Void> fb = pool.submit(b);
            assertTrue(ready.await(5, TimeUnit.SECONDS));
            go.countDown();
            fa.get(10, TimeUnit.SECONDS);
            fb.get(10, TimeUnit.SECONDS);
            assertEquals(1, wins.get());
            assertEquals(8L, repo.loadVersion("o-17"));
        } finally {
            go.countDown();
            pool.shutdownNow();
        }
    }
}

interface ConditionalOrderRepository {
    void create(String id, String status, long version);
    boolean changeIfVersion(String id, long expected, String status);
    long loadVersion(String id);
}
~~~

**Note:** this is an **abstract contract test**; you must subclass it and supply a real implementation via `repository()` before running. Each test must use isolated namespaces/IDs or clean up before and after. Tests should have short deadlines, assert final state and driver errors, and not rely solely on `Thread.sleep()` to induce contention.

If testing **read–modify–write**, place the barrier **after both workers read the same snapshot** and before the write command. A barrier right before the CAS call tests competing updates, though it does not necessarily prove both reads happened concurrently.

### 12.3. Recommended Test Matrix

| Scenario | Expectation |
| --- | --- |
| Two CAS calls with `expectedVersion=7` | Only one applied; losing request sees conflict |
| Two `$inc` calls for distinct operations | Result reflects the full sum of both |
| Retry same operation after timeout | Side effect not applied twice if contract promises idempotency |
| Write across tenant boundary | Cannot modify another tenant's resource |
| CAS on non-existent entity | Accurately classified as not found/condition failure |
| MongoDB `replaceOne` with stale snapshot | No overwrite if filter includes version |
| Redis WATCH key modified by another client | `EXEC` does not execute prepared changes |
| Cassandra LWT on same partition | One condition succeeds; other outcome does not overwrite |
| Neo4j transaction hitting version conflict | Losing transaction rolls back even version changes |
| Two transactions updating two records with shared invariant | Detects and prevents write skew per design |
| Consumer receives older event after newer event | Does not revert projection state to older version |
| Write reaches server but response is lost | Reconciliation path exists; does not blindly declare failure |

Mocks verify validation and error mapping, yet **do not replace tests against real databases/drivers** for atomicity, locking, LWT, transaction retries, and failover. Under stress tests, monitor successes, conflicts, timeouts, deadlocks, and p95/p99 latency under high contention.

## 13. Practical Scenario: Preventing Overselling Inventory

A store has 3 units left of product `sku-7`. Items are sold through multiple Java API instances. Source data:

~~~json
{
  "tenantId": "shop-a",
  "sku": "sku-7",
  "available": 3,
  "version": 12
}
~~~

Three users click buy almost simultaneously. One order buys quantity `2`, and the other two orders each buy `1`.

### 13.1. Initial Mistake

Each request:

1. Reads `available`.
2. If `available >= qty`, computes `available - qty` in Java.
3. Writes the new value to the database.

If the requests all read `available=3`, the outcome can fail: the system confirms total orders exceeding actual stock, or overwrites leave remaining stock looking valid even though too many items were allocated.

### 13.2. One Atomic Conditional Operation at the Source

If MongoDB is the stock-protecting source, you can use:

~~~javascript
db.stock.updateOne(
  {
    tenantId: "shop-a",
    sku: "sku-7",
    available: { $gte: 2 }
  },
  {
    $inc: { available: -2, version: 1 }
  }
);
~~~

**Meaning:** deduct 2 only if at write time `available >= 2`. Checking and deducting live in a single atomic single-document update. With two requests both attempting to deduct 2 from 3, one can succeed while the other no longer meets the condition; `available=-1` is never written.

If an order contains **multiple SKUs** and requires "reserve all or none," a single-document update is insufficient. You need a source-level transaction or a reservation model with proper reconciliation, timeouts, and compensation.

**Remaining gap:** if the client retries the exact command after the first attempt already deducted stock without returning an ACK, and enough stock remains for a second deduction, inventory can be deducted **twice**. To place an order strictly once, bind a **stable reservation/order ID** to the deduction outcome using a sufficiently durable idempotency mechanism.

### 13.3. If Using Other Stores

| Source storage | Mechanism to consider | What to watch out for |
| --- | --- | --- |
| MongoDB | `$inc` with filter `available >= qty` on one document; transaction for multiple documents | Idempotency and contention on hot SKUs |
| Redis | Lua/script or transaction combining check and decrement on one key/slot | Do not treat cache as durable inventory source if another source of truth exists |
| Cassandra | LWT/CAS on invariant-holding row or suitable reservation design | Regular QUORUM is not CAS; multi-partition is not atomic by default |
| Neo4j | Transaction with locking and stock property check on source node | Do not split check and write across independent sessions |

### 13.4. Practice Questions

1. If two requests both read `version=12`, which version succeeds under CAS? What should the losing request do?
2. Why are `available: {$gte: qty}` and `$inc` in the same MongoDB update safer than `find()` then `save()`?
3. When a request holds a Redis lock yet processes slower than the TTL, what can happen? What is needed when locking external systems?
4. Why is raising Cassandra CL from `ONE` to `QUORUM` insufficient to protect the "non-negative inventory" condition?
5. Does a committed Neo4j transaction prove the Redis cache has been updated?
6. A stock deduction request times out after the server applies the operation; how do you avoid deducting a second time?
7. If an order contains three products, what invariant demands a transaction or a multi-step reservation workflow?

### 13.5. Solution Outline

- **Q1:** CAS lets an operation based on version 12 win once; the next version becomes 13. The losing request re-reads version/stock and re-checks business rules before retrying.
- **Q2:** The filter checks the condition inside the same atomic operation as `$inc`, eliminating the TOCTOU window.
- **Q3:** The lock expires and another client can acquire a new lock while the old client still writes; you need token/lease checks and potentially fencing at the write target.
- **Q4:** Quorum only controls replica acknowledgments; LWT or an appropriate conditional mechanism is what protects concurrent row state.
- **Q5:** No. External caches/projections sit outside the source transaction and can lag, requiring outbox/CDC or retryable invalidation.
- **Q6:** Use an order/reservation ID + idempotency record, reconciling whether the operation already applied before retrying.
- **Q7:** You must define atomicity across the whole multi-SKU reservation; if a shared transaction isn't possible, design a stateful workflow with compensation/reconciliation to prevent partial misallocation.

## 14. Checklist for Designing Lost-Update Prevention

1. **Identify invariants:** what must never go wrong (negative stock, duplicate codes, invalid state reversal, exceeded slots)?
2. **Pick the authoritative source:** which store protects the invariant, and which are merely caches/projections?
3. **Define the atomicity scope:** one field, one key, one document, one partition, one node, or multiple entities?
4. **Choose the right operation:** atomic increment, conditional update, OCC/CAS, LWT, or a clearly scoped transaction/lock.
5. **Embed conditions into the write:** never merely check old state in Java and issue an unconditional write.
6. **Preserve presence in PATCH:** absent fields differ from `null`; avoid full replacement using stale snapshots.
7. **Enforce scope:** tenant/owner/authorization must be mandatory predicates on update.
8. **Classify outcomes:** applied, conflict, not found, timeout/unknown; do not collapse everything into a single boolean if business logic needs distinction.
9. **Design retries and idempotency:** consistent operation ID, durable outcomes, deadlines, backoff, and reconciliation when responses are lost.
10. **Test real contention:** two requests on the same version, heavy load on hot keys/SKUs, leader changes, network faults, and replica lag.
11. **Observe and recover:** conflict/retry/unknown-outcome metrics, logs with correlation IDs, projection rebuilds, and drift remediation.
12. **Do not confuse durability with concurrency:** multi-replica ACKs cannot replace atomic business conditions.

## Conclusion

**Lost updates** happen when multiple requests rely on the same stale state and overwrite each other. Preventing them effectively is not a matter of increasing replication or wrapping code in a method named `transaction`, but of **moving data-protection conditions directly into an atomic operation at the authoritative store**. In Java, MongoDB supports `$inc` and version filters on a single document; Redis provides atomic commands, WATCH/MULTI, and Lua; Cassandra offers LWT for compare-and-set; Neo4j provides transactions and locking mechanisms that must be scoped correctly. Across multiple records or multiple stores, clearly define invariants, transaction boundaries, idempotency, and sync/reconciliation workflows. Only by combining correct write statements with timeout handling, bounded retries, and contention testing will a system avoid lost updates under real load.
