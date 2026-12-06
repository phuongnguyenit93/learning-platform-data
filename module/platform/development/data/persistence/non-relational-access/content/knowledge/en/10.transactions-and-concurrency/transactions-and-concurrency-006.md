# Isolation Scope, Repeatable Reads, and Limits of Each Transaction Type

When a Java application executes two consecutive read commands, do they observe **the exact same data state**? If another thread updates a record between the two reads, does the result change? If you update an order and inventory inside one transaction, when can other users observe the new state? Those questions cannot be answered by the word "NoSQL" or merely by checking whether a driver has a `transaction()` method.

This lesson belongs to the **Transactions and Concurrency** chapter of module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`, studying how Java applications access MongoDB (document), Redis (key–value), Cassandra (wide-column), and Neo4j (graph). The focus is **atomicity and isolation scope**, **consistent repeatable reading**, and **the limits of each transaction type**, along with consequences for read/write design, indexes, distributed consistency, scaling, and error handling.

## 1. Distinguishing Atomicity, Isolation, Durability, and Freshness

The word *transaction* causes confusion because each database engine provides a different set of guarantees. Before calling a driver, separate the requirements:

| Property | Business question | Example |
| --- | --- | --- |
| **Atomicity** | Are a group of changes applied completely or not at all? | Updating order status and deducting stock must go together |
| **Isolation** | What intermediate states can concurrent operations see? | If two people order the last item in stock, can both succeed? |
| **Consistency (validity)** | Do business invariants still hold after the transaction? | `stock >= 0`, no two users owning the same email in a tenant |
| **Durability** | Once acknowledged, how well is the write protected against node failures/failover? | Once "paid" is returned, that state must not silently vanish |
| **Read freshness** | Does a read see updates already committed on another node/session? | Viewing a progress page right after writing does not show stale data |

**Note:** *Consistency* in ACID refers to valid data invariants, whereas *consistency level* in Cassandra or *read concern* in MongoDB relates to acknowledgment and distributed read scope. They are related, not synonymous.

**Atomicity does not automatically imply strong isolation.** Redis can execute a single command atomically without guaranteeing two separate `GET` calls read the same version. Cassandra can apply an LWT condition to one key without providing a general multi-table/partition transaction. Neo4j supports ACID transactions, yet by default does not keep every read sequence at *repeatable read*. MongoDB offers multi-document transactions, yet snapshot reads inside a transaction still have limits regarding concurrently modified external data.

## 2. What Can Happen When Two Threads Access Data Concurrently?

Consider student `u42`'s points account with `100` points. Two requests run simultaneously: `T1` wants to deduct 80 points, `T2` wants to deduct 40 points.

### 2.1. Lost Update – Overwriting Each Other's Changes

```text
Time        T1                               T2
---------   -----------------------------    -----------------------------
t0          read balance = 100
t1                                           read balance = 100
t2          compute balance = 20
t3                                           compute balance = 60
t4          write balance = 20
t5                                           write balance = 60
Result:     T1's change was overwritten; does not reflect both operations properly.
```

A separate transaction per request **does not automatically prevent** lost updates if the application separates read/compute/write and isolation is insufficient or no appropriate condition is used. You can use atomic conditional writes at the datastore, version matching, locks, or transactions matching the invariant to preserve.

### 2.2. Non-Repeatable Read – Re-Reading Yields Different Results

```text
T1: BEGIN
T1: SELECT progress -> IN_PROGRESS
T2: UPDATE progress -> COMPLETED; COMMIT
T1: SELECT progress -> COMPLETED
T1: COMMIT
```

In an isolation level that allows observing new commits between statements, two reads of the same object can return two different values. This is a **non-repeatable read**. If the application performs multi-step calculations over **a stable snapshot**, it needs an appropriate transaction level/mode or must re-verify the condition right before writing.

### 2.3. Phantoms and Write Skew

- **Phantom:** T1 queries "how many students enrolled in the class," then T2 inserts a new student; when T1 re-runs the query, the row set changes even though existing rows did not change. Locking only a previously read row cannot prevent this.
- **Write skew:** Two transactions read the same condition set, then each updates **a different object**. Individual records do not overwrite one another, yet the aggregate invariant breaks. For example, at least one doctor must stay on call, yet two doctors both verify "another doctor is on call" and both take themselves off duty.

**Snapshot isolation is not necessarily serializable.** Snapshots can shield mid-transaction reads from external changes, yet invariants spanning multiple documents/nodes/partitions still require proper checking/conflict mechanisms: locks, conditional writes on a shared control unit, uniqueness constraints, or genuinely stronger transaction isolation.

### 2.4. Anomaly Identification Table

| Anomaly | Symptom | Common prevention |
| --- | --- | --- |
| Dirty read | Reading uncommitted changes from another thread | Isolation level forbidding uncommitted reads |
| Non-repeatable read | Reading the same object twice in one transaction yields a changed value | Snapshot/repeatable read within supported scope |
| Phantom | Repeating a query condition sees added/removed objects | Serializable/predicate protection or suitable locks/data design |
| Lost update | One update overwrites another | Atomic update, optimistic version check, locking |
| Write skew | Two writes to different objects violate a global invariant | Serialize against the invariant properly; do not check only row-by-row |
| Stale read | Reading from a replica/read model lagging behind commits | Read source policy, quorum/causal bookmarks, or controlled freshness |

*Dirty read*, *non-repeatable read*, and *phantom* describe isolation between transactions; *stale read* can also happen **outside transactions** due to lagging replicas or caches. Do not apply the same fix to every problem.

## 3. "Re-Reading" Has Three Meanings to Clarify

When hearing "re-reads must match," first ask **match within what scope**:

1. **Repeatable read within the same transaction:** Do two reads of the same data inside one transaction see the same version, even if another transaction committed?
2. **Read-your-writes within a sequence of operations:** After Java writes successfully, does the next read in the same request/session observe that change, especially when reading from replicas?
3. **Re-reading after an error/retry:** When a client times out and queries back, can it tell whether the previous transaction **committed**, or is it only seeing a stale replica?

The following example highlights two milestones:

```mermaid
sequenceDiagram
    participant J as Java service
    participant DB as Primary / transaction writer
    participant R as Replica / read model
    J->>DB: Write state=COMPLETED, version=8
    DB-->>J: Acknowledged per write policy
    Note over DB,R: Replica has not yet applied version 8
    J->>R: Read immediately after write
    R-->>J: IN_PROGRESS, version=7
    J->>DB: Read on a path with suitable guarantees
    DB-->>J: COMPLETED, version=8
```

A transaction having a consistent snapshot for statements inside it **does not** automatically guarantee every replica outside the transaction has seen the commit. Conversely, reading from the primary to avoid replica lag **does not** automatically give repeatable reads if each statement executes at a different point in time.

### 3.1. Scope Is the Deciding Factor

| Boundary | What can be guaranteed? | What must not be inferred automatically |
| --- | --- | --- |
| One write command on one object | No half-written state for that object | Multiple distinct commands being atomic together |
| One transaction on one database | Atomicity/isolation per that system's documentation and config | Two databases committing or rolling back together |
| One session with causal markers | Read-your-writes/causal ordering under supported conditions | Zero replica lag |
| Two HTTP requests to two services | Tracking operation ID/version/bookmark across calls | Later request automatically inheriting the prior request's session |
| One multi-datastore workflow | Business process with compensation, idempotency, reconciliation | Built-in distributed ACID across all data stores |

## 4. Comparing Transaction Types Across the Four Engines

| Technology / primitive | Primary scope | Isolation or atomicity to understand | Notable limits |
| --- | --- | --- | --- |
| **MongoDB** – single-document update | One BSON document | Single-document write is atomic, including multiple subfields | Does not automatically span multiple documents |
| **MongoDB** – multi-document transaction | Multiple documents/collections in supported deployments | Atomic commit; snapshot reads and write-conflict handling per transaction mechanics | Higher cost, lifetime/size/resource limits, snapshot reads can become stale, commit retries |
| **Redis** – single command | One server operation, per key/data structure | Command executes atomically on the relevant instance | No Java-level multi-command transaction if issued separately |
| **Redis** – `MULTI/EXEC`, `WATCH`, scripts | Command group on server; slot rules in Redis Cluster | `EXEC` runs queued commands consecutively; `WATCH` gives CAS; scripts atomic within supported scope | No full rollback if one command errors at runtime; replicas can still lag |
| **Cassandra** – regular CQL write | Keyed/partition mutation, not a general transaction | Writes follow consistency level; merged by timestamp rules | `INSERT/UPDATE` are typically upserts; no cross-partition serializability |
| **Cassandra** – LWT / `IF` condition | Condition on permitted data/partition | Consensus-backed CAS in applicable scope, returns `[applied]` | Extra coordination rounds; does not create arbitrary multi-table/partition ACID |
| **Cassandra** – `BATCH` | Group of supported CQL mutations | Dedicated batch atomicity mechanics; distinguish logged/unlogged, single vs. multi-partition | Not an isolated multi-partition transaction or default bulk-speed optimization |
| **Neo4j** – transaction | Graph changes within one database transaction | ACID; defaults to read committed; constraints and locks handle needed conflicts | Does not auto-upgrade to serializable; cross-session/node read-your-writes may need bookmarks |

This table highlights **differing semantics**; it does not imply all solutions share equal durability, speed, fault tolerance, or consensus scope. A solid integration architecture explicitly states **operation guarantees**, rather than slapping "transactional" on a generic repository without documenting scope.

## 5. MongoDB: Single-Document Atomicity vs. Multi-Document Transactions

### 5.1. Conditional Update on a Single Document

Suppose an inventory document looks like:

```javascript
{
  _id: "product-p10",
  stock: 5,
  version: 9
}
```

If a customer wants to buy 2 items, you can check stock directly inside the write condition:

```javascript
db.inventory.updateOne(
  { _id: "product-p10", stock: { $gte: 2 }, version: 9 },
  { $inc: { stock: -2, version: 1 } }
);
```

Filter and update on the same document are atomic. When two clients both try `version: 9`, one client can update while the other gets `matchedCount = 0`; the other client must re-read to determine whether stock was insufficient or the version changed. This is conditional concurrency control—no need for a multi-document transaction if the entire invariant fits in **one document**.

### 5.2. When Multi-Document Transactions Are Needed

Suppose an order must transition `PENDING -> CONFIRMED` **and** deduct stock in a separate collection. If both updates must commit or roll back together, a single-document operation is insufficient.

```mermaid
flowchart TD
    A[Start MongoDB transaction] --> B[Conditionally transition PENDING to CONFIRMED]
    B --> C[Deduct stock if stock sufficient]
    C --> D{Both operations matched?}
    D -->|Yes| E[Commit transaction]
    D -->|No| F[Abort / rollback]
    E --> G[App returns confirmed result]
    F --> H[Return conflict/out-of-stock per contract]
```

**MongoDB Java Sync Driver** example. This snippet assumes `mongoClient` is configured against a replica set/sharded cluster supporting transactions, `orders` and `inventory` come from that compatible client/database, IDs are strings, and only one thread uses the session:

```java
import com.mongodb.TransactionOptions;
import com.mongodb.ReadConcern;
import com.mongodb.ReadPreference;
import com.mongodb.WriteConcern;
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import org.bson.Document;

MongoCollection<Document> orders = database.getCollection("orders");
MongoCollection<Document> inventory = database.getCollection("inventory");

TransactionOptions txOptions = TransactionOptions.builder()
    .readConcern(ReadConcern.SNAPSHOT)
    .writeConcern(WriteConcern.MAJORITY)
    .readPreference(ReadPreference.primary())
    .build();

try (ClientSession session = mongoClient.startSession()) {
    String result = session.withTransaction(() -> {
        long orderMatched = orders.updateOne(
            session,
            Filters.and(
                Filters.eq("_id", "o1001"),
                Filters.eq("status", "PENDING")
            ),
            Updates.set("status", "CONFIRMED")
        ).getMatchedCount();

        if (orderMatched != 1) {
            throw new IllegalStateException("Order is not PENDING");
        }

        long stockMatched = inventory.updateOne(
            session,
            Filters.and(
                Filters.eq("_id", "product-p10"),
                Filters.gte("stock", 2)
            ),
            Updates.inc("stock", -2)
        ).getMatchedCount();

        if (stockMatched != 1) {
            throw new IllegalStateException("Insufficient stock");
        }
        return "CONFIRMED";
    }, txOptions);
}
```

In this example, throwing an exception from the callback aborts the transaction if uncommitted; production applications must **separate business errors from system errors**. The driver can retry the callback or commit step on transient transaction errors per API and driver configuration. **Do not put email sending, payment calls, or message publishing outside MongoDB inside the callback**: the callback may run again.

**Key isolation detail:** reads inside a transaction can observe a stable snapshot, yet that does not automatically make all multi-document read invariants *serializable*. On concurrently modified data, write conflicts can occur or transactions must retry; the application must still express invariants via properly scoped write conditions/constraints. Furthermore, a transaction can observe a snapshot that is **stale** relative to external changes, especially if the transaction stays open long.

### 5.3. Do Not Treat Transactions as Whole-Database Locks

Risks to measure:

- **Transaction duration:** long-running transactions increase conflicts, retain old data versions, consume resources, and risk timeouts.
- **Document/shard count:** multi-document/multi-shard writes incur higher coordination cost than single atomic writes.
- **Indexes and predicates:** write conditions need proper index/key support; otherwise lookups and writes become expensive.
- **Write/read concern:** under what policy are commits acknowledged? Do in-transaction reads have the snapshot guarantees you need?
- **Unknown commit result:** a network error at commit time does not prove rollback; inspect state by `operationId` for critical flows.

Prefer placing fields **that genuinely update together** in one document when modeling makes sense; use multi-document transactions only when cross-object invariants cannot be satisfied by a single atomic change.

## 6. Redis: `MULTI/EXEC`, `WATCH`, and Command-Level Isolation Boundaries

Redis processes each server command atomically within the relevant instance. An `HSET` updating multiple fields acts as one operation; however, two `GET` and `SET` calls from Java do not become a transaction merely because they share a connection.

### 6.1. `MULTI/EXEC` Groups Commands Without SQL-Style Rollback

```redis
MULTI
HSET order:o1001 state CONFIRMED
INCR metric:confirmedOrders
EXEC
```

Commands are queued and executed in order at `EXEC` without client commands from others interleaving **between the executed commands in the batch** on that instance. Yet a Redis transaction **does not provide full rollback** if one command fails at runtime due to a data-type error: other commands in the batch may still have executed. Queue/syntax errors can cause `EXEC` to be rejected under different semantics; do not lump all errors into one outcome.

Thus, if business logic requires "both updates or neither," verify preconditions to avoid runtime errors, or use structures/scripts designed to validate everything before mutating. A Redis transaction does not replace MongoDB or Neo4j ACID transactions.

### 6.2. `WATCH` Provides Optimistic Concurrency on Keys

```redis
WATCH user:u42:points
GET user:u42:points
# Java checks value and computes new points
MULTI
SET user:u42:points 60
EXEC
```

If the watched key is modified by another client between `WATCH` and `EXEC`, `EXEC` will not apply the command group. Java must distinguish **transaction aborted due to conflict** from **timeout with unknown outcome**.

An illustration with the **Lettuce sync API** and `StatefulRedisConnection<String,String>`, using a connection not shared with other threads for transactions:

```java
import io.lettuce.core.TransactionResult;
import io.lettuce.core.api.sync.RedisCommands;

RedisCommands<String, String> commands = connection.sync();
String key = "user:u42:points";

commands.watch(key);
try {
    String current = commands.get(key);
    int oldPoints = current == null ? 0 : Integer.parseInt(current);

    if (oldPoints < 40) {
        commands.unwatch();
        throw new IllegalStateException("Not enough points");
    }

    commands.multi();
    commands.set(key, Integer.toString(oldPoints - 40));
    TransactionResult tx = commands.exec();
    if (tx.wasDiscarded()) {
        // A concurrent change invalidated WATCH.
        // Re-read state and perform a bounded retry if business permits.
    }
} finally {
    // If real code exits before EXEC due to an exception,
    // call DISCARD if MULTI started and UNWATCH per connection state.
}
```

**Code limitation:** this snippet illustrates the sequence, not a production-complete transaction wrapper. Explicitly manage connection state if an exception occurs **after `MULTI` but before `EXEC`**, because the connection may still hold an open transaction queue; call `DISCARD` or close/reset the connection safely. Never share a connection in `WATCH/MULTI` with another concurrent request. Checks/writes on Redis keys only cover those keys—they never guarantee a MongoDB update completed.

### 6.3. Lua Scripts or Functions Combine Check and Update in One Execution

```lua
-- KEYS[1] is hash key progress:u42:l17
-- ARGV[1] is expected version; ARGV[2] is new state
local current = redis.call('HGET', KEYS[1], 'version')
if current ~= ARGV[1] then
    return 0
end

redis.call('HSET', KEYS[1],
           'version', tostring(tonumber(ARGV[1]) + 1),
           'state', ARGV[2])
return 1
```

Scripts execute atomically relative to other commands on the appropriate Redis instance, yet **have no default rollback for already-executed changes if the script errors mid-run**. In Redis Cluster, keys in a multi-key script/transaction must satisfy slot rules. Lua operating on Redis keys does not imply transactions on Cassandra or Neo4j.

Redis replication is typically asynchronous; even when commands/transactions run atomically on the primary, a client reading a replica can see stale state. **Command isolation** and **read freshness** remain two separate questions.

## 7. Cassandra: LWT Conditions vs. `BATCH` and Consistency Levels

Cassandra prioritizes distributing data across replicas; regular `INSERT` and `UPDATE` statements have **upsert semantics**. A single-partition `UPDATE` does not automatically act as a serializable read-modify-write transaction against concurrent queries.

### 7.1. LWT: Write Only When the Current Condition Holds

Example: a user enrolls in a class with business key `(tenantId, classId, userId)`:

```sql
CREATE TABLE enrollment_by_class_user (
    tenant_id text,
    class_id text,
    user_id text,
    registered_at timestamp,
    PRIMARY KEY ((tenant_id, class_id, user_id))
);

INSERT INTO enrollment_by_class_user
  (tenant_id, class_id, user_id, registered_at)
VALUES ('t1', 'class17', 'u42', toTimestamp(now()))
IF NOT EXISTS;
```

If the absence condition holds, Cassandra uses LWT to perform the conditional write; if a row exists, the response indicates `[applied] = false`. A retry can receive `[applied] = false` even though **the operation's prior attempt** succeeded and its response was lost. To return the right result, use a stable business key/`operationId` and re-check with an appropriate consistency level.

**Schema note:** in this example, the primary key has only partition key columns, so each tenant/class/user tuple maps to its own partition. This pattern suits **unique registration** only; if an API often lists students in a class, you need another table partitioned by class and clustered by student to serve that query.

### 7.2. Java Driver 4.x and `[applied]`

```java
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

PreparedStatement claim = cqlSession.prepare("""
    INSERT INTO enrollment_by_class_user
      (tenant_id, class_id, user_id, registered_at)
    VALUES (?, ?, ?, ?) IF NOT EXISTS
    """);

ResultSet result = cqlSession.execute(claim.bind(
    "t1", "class17", "u42", java.time.Instant.now()));
Row first = result.one();
boolean created = first != null && first.getBoolean("[applied]");
```

`cqlSession` is a reusable driver session; `Instant` maps to timestamp columns via driver 4.x codecs. `created = false` is meaningful only when a **valid result** was received. A `WriteTimeout` or connection loss must not be silently converted to `false`: whether it applied may be indeterminate. LWT incurs extra coordination cost and requires setting `serial consistency` alongside regular consistency; do not use it indiscriminately on every write.

### 7.3. `BATCH` Is Not a General Multi-Partition Transaction

Example updating two query tables:

```sql
BEGIN LOGGED BATCH
  INSERT INTO enrollment_by_class_user
    (tenant_id, class_id, user_id, registered_at)
  VALUES ('t1', 'class17', 'u42', toTimestamp(now()));

  INSERT INTO enrollment_by_user
    (tenant_id, user_id, class_id)
  VALUES ('t1', 'u42', 'class17');
APPLY BATCH;
```

This example assumes `enrollment_by_user` is defined accordingly. Logged batches have mechanisms supporting **atomicity of mutations in the batch** once execution completes, yet **do not provide general isolation across multiple partitions**: readers can temporarily observe a subset of mutations while the batch is being applied. Batches do not bring SQL-style business-logic rollback across arbitrary tables, and must not be used as a trick to "bundle multiple partitions for speed." Single-partition mutations have different isolation characteristics and must be verified per version and topology.

When requiring conditional unique creation alongside updating denormalized tables, separate: **which key LWT guards**, how secondary tables are updated, and how the application repairs drift if a step fails.

### 7.4. `QUORUM`/`LOCAL_QUORUM` Does Not Replace Isolated Transactions

Suppose RF = 3 in one datacenter: a `LOCAL_QUORUM` write waits for 2/3 replicas and a `LOCAL_QUORUM` read reads from enough replicas per policy. Responding replica sets overlap accordingly, improving visibility of acknowledged writes. However, that **does not make two clients' read-modify-write sequences serializable**, especially under concurrent writes, timestamp resolution, and multiple partitions. If you want *compare-and-set*, use an appropriate LWT rather than inferring it from CL.

Cassandra involves repairs, tombstones, and sync rules; even a read with a sound CL can error/timeout when replicas are down. Transactional correctness must also account for **availability** in distributed setups.

## 8. Neo4j: ACID Transactions Still Have Isolation Levels and Limits

Neo4j supports transactions spanning updates to nodes, relationships, and properties within one database, with commit/rollback within that transaction's scope. This helps when creating nodes and relationships consistently. However, **the default isolation level is read committed**, which does not automatically guarantee repeatable read or serializable behavior for all flows.

### 8.1. Re-Reading the Same Node Inside One Transaction

Consider this scenario:

```text
Transaction T1:
  MATCH (u:User {id: 'u42'}) RETURN u.displayName  -> "Lan"

Transaction T2:
  MATCH (u:User {id: 'u42'}) SET u.displayName = "Linh"
  COMMIT

Transaction T1:
  MATCH (u:User {id: 'u42'}) RETURN u.displayName  -> may observe "Linh"
```

This is an example of **non-repeatable read** in an isolation level that permits new commits to become visible between reads. If a use case genuinely requires a stable snapshot or invariant protection across multiple statements, simply putting all statements inside `executeRead` does not guarantee two reads return the same data. Revisit query design or locking/protection mechanisms.

### 8.2. Locks, Uniqueness, and Read-Modify-Write

Example transferring ownership of a graph object:

```cypher
CREATE CONSTRAINT user_id_unique IF NOT EXISTS
FOR (u:User) REQUIRE u.id IS UNIQUE;

MATCH (u:User {id: $userId})
SET u.lastSeenAt = datetime()
RETURN u.id, u.lastSeenAt;
```

The constraint on `User.id` ensures uniqueness and fast lookup; it is **not** a serializability mechanism for invariants spanning multiple nodes/relationships. If two threads both read the condition "another admin exists" and each deletes a different relationship, the system can suffer write skew without a mechanism guarding the global condition.

For counters, use a property update expression **inside the same Cypher statement** instead of reading the number in Java and writing back a value computed from a stale snapshot, while verifying lock semantics in your Neo4j version:

```cypher
MATCH (u:User {id: $userId})
SET u.loginCount = coalesce(u.loginCount, 0) + 1
RETURN u.loginCount AS newCount;
```

This statement expresses incrementing a counter on one node; if you must ensure **each operation increments only once**, you still need `operationId`/idempotency because callbacks or HTTP requests may re-run after network faults. Incrementing on the server prevents lost updates from Java pre-computation, yet does not make the whole workflow serializable.

### 8.3. Managed Transactions and Retry Points

**Neo4j Java Driver** example:

```java
import org.neo4j.driver.Session;
import java.util.Map;

try (Session session = neo4jDriver.session()) {
    long updated = session.executeWrite(tx -> {
        var record = tx.run("""
            MATCH (u:User {id: $userId})
            SET u.loginCount = coalesce(u.loginCount, 0) + 1
            RETURN u.loginCount AS count
            """, Map.of("userId", "u42")).single();

        return record.get("count").asLong();
    });
}
```

`executeWrite` uses a managed transaction and can **retry the callback** when the driver sees eligible transient errors. Therefore:

- Do not send emails, make HTTP calls to other services, or update external caches inside the callback.
- Parameterize Cypher queries; never concatenate user input into query strings.
- Keep `Driver` long-lived, scope `Session` per unit of work, and close it cleanly.
- When needing to observe writes across different sessions or cluster instances, use **bookmarks/causal chaining** per driver API; bookmarks help causal ordering, **they do not turn read committed into repeatable read within a transaction**.

For critical logic depending on multiple nodes, verify contention conditions, transaction isolation, and appropriate locks/constraints with integration tests; a transaction can commit cleanly yet still violate a business invariant if the invariant was not strongly enforced.

## 9. Isolation Limits When Data Lives Across Multiple Datastores

An application may store orders in MongoDB, sessions/caches in Redis, activity feeds in Cassandra, and learner relationships in Neo4j. **There is no default shared ACID transaction** simply because all four drivers have transaction or conditional-write APIs.

Example when a user completes a lesson:

1. MongoDB updates `progress(u42,l17) = COMPLETED`.
2. Redis increments `completedCount`.
3. Cassandra writes history.
4. Neo4j creates relationship `(:User)-[:COMPLETED]->(:Lesson)`.

If Java crashes after step 1 and before step 2, data drifts. If the entire workflow is retried, Redis may increment twice even though MongoDB already completed the lesson earlier.

```mermaid
sequenceDiagram
    participant API as Java API
    participant M as Authoritative MongoDB
    participant O as Outbox/worker
    participant R as Redis cache
    participant C as Cassandra feed
    participant N as Neo4j graph
    API->>M: Conditional progress update + durable event
    M-->>API: Acknowledged per write policy
    O->>M: Fetch unprocessed events
    O->>R: Apply if event version is newer
    O->>C: Insert event with stable eventId
    O->>N: MERGE relationship by identifier
    O->>M: Mark/checkpoint delivered
```

The **transactional outbox** pattern writes authoritative state and the event to emit **within the same guaranteed commit boundary** (e.g., inside a MongoDB multi-document transaction using an outbox collection, or storing a marker in the same document). A worker then delivers the event to other stores with **at-least-once delivery**, deduplicating by ID/version. If content and outbox cannot be written atomically together, an event-loss window remains that requires supplementary design.

**Saga/compensation** fits multi-step workflows lacking a shared transaction where steps are compensatable; compensation is not instant ACID rollback. For instance, "refund" is a new business action with logs and audits—it cannot erase every external consequence of the prior payment. APIs must define **intermediate states**, retry conditions, and reconciliation steps.

### 9.1. Re-Reading While Part of the System Is Out of Sync

Suppose MongoDB has `progress.version = 8`, yet Redis cache is still at `7`. Read behavior depends on the flow:

- A completion confirmation page must **read the authoritative source or a path guaranteeing read-your-writes**; do not assume Redis has fresh data just because Redis is healthy.
- Dashboards can use Redis if the contract tolerates lag, though carrying `version` or `updatedAt` helps indicate freshness and prevents stale events from overwriting newer caches.
- An authorization API should not decide from a lagging projection if grant/revocation must take effect immediately.
- If the MongoDB transaction committed yet the worker has not emitted the event, provide a **replay** path from checkpoints and monitor lag rather than making the user re-click the business action.

Consistent re-reading **within one transaction** and consistent re-reading **after data propagates across multiple systems** are two distinct design layers.

## 10. How Should Java APIs Express Isolation Requirements?

A generic repository with `save(entity)` or `findById(id)` says too little:

- When two clients contend, does one receive a conflict?
- Which snapshot must reads return?
- Does a write use optimistic concurrency or a multi-object transaction?
- When a commit response is lost, what does the API return and how is it reconciled?

Example contract separation:

```java
enum ConfirmStatus {
    CONFIRMED, ALREADY_CONFIRMED, CONFLICT
}

record ProgressSnapshot(String userId, String lessonId,
                        String state, long version) {}

interface ProgressCommandPort {
    // An operationId tied to business intent, stable across retries.
    ConfirmStatus confirmIfVersion(
        String userId, String lessonId,
        long expectedVersion, String operationId);
}

interface ProgressQueryPort {
    // Post-write read must satisfy promised freshness.
    ProgressSnapshot readAuthoritative(
        String userId, String lessonId);

    // Dashboard read, tolerating lag per contract.
    ProgressSnapshot readForDashboard(
        String userId, String lessonId);
}
```

**These are illustrative ports**, not built-in APIs of every driver. A MongoDB adapter can use single-document conditional updates; Cassandra can use partition-scoped LWT; Neo4j can use transactions with proper conditions and locks; Redis can act as cache/read model rather than authoritative source. If an adapter cannot satisfy the promised semantics, **never** fake it with two separate `findById` and `save` calls.

Classifying technical and business outcomes:

| Outcome | Meaning | Typical handling |
| --- | --- | --- |
| `APPLIED` / `COMMITTED` | Acknowledged successfully per chosen policy | Return outcome, update appropriate read marker |
| `CONFLICT` / `NOT_APPLIED` | Server evaluated condition and refused to apply | Re-read, return `409 Conflict` or ask for valid retry |
| `NOT_FOUND` | Valid read/lookup found no such object | Return `404` per API, do not mix with timeout |
| `UNAVAILABLE` | Unable to meet serving criteria within deadline | Return recoverable error; never downgrade consistency blindly |
| `UNKNOWN_OUTCOME` | Response lost at a point where commit may have occurred | Reconcile by operation ID; do not blindly redo side effects |

`CONFLICT` is a known outcome when a valid response arrives; `UNKNOWN_OUTCOME` is **missing information**. Re-reading a potentially stale replica is insufficient to conclude the prior transaction rolled back.

## 11. Retries and Transactions Can Break Idempotency If You Are Careless

Some actions look safe to retry yet are not:

| Action | What repeating can cause | How to control |
| --- | --- | --- |
| MongoDB `$set: {state: "COMPLETED"}` | Status may stay the same, yet accompanying events/versions/timestamps can change | Version/state predicates; persist `operationId` in same boundary |
| MongoDB transaction callback | Driver may re-invoke callback before commit | No non-DB side effects in callback; handle unknown commit outcomes |
| Redis `INCR` | Increments twice | Idempotency store or conditional event-version application |
| Redis `MULTI/EXEC` lost response | Command group may have executed before disconnect | Look up state/operation ID; do not assume rollback |
| Cassandra `IF NOT EXISTS` | Retry may return `[applied]=false` after initial creation succeeded | Compare key/owner/operation ID after a sufficiently fresh read |
| Neo4j `executeWrite` | Managed transaction retry may re-run callback | Only replay-safe driver operations inside callback |
| Worker updating multiple datastores | Some projections updated, others did not | Outbox, checkpoints, idempotent consumers, reconciliation |

**Idempotency** has two levels: (1) final datastore state does not change further when repeating the same operation; (2) all business effects (responses, points, notifications, money) are also not unintentionally repeated. A conditional update may satisfy level (1) without automatically solving level (2).

In critical APIs, use a stable `operationId` generated by client/server for an intent, backed by **uniqueness** and payload binding. A repeated request with the same ID but a different payload must be rejected. If keys have a TTL, ensure the deduplication window is long enough and understand what happens when a key expires.

## 12. Performance, Indexes, Partitions, and Long Transactions

Stronger isolation typically incurs **cost** due to coordination, conflict checking, or version retention. Optimize around business invariants rather than choosing global transactions just because they sound "safer."

| Design | Benefit | Cost or risk |
| --- | --- | --- |
| Combine invariant into one MongoDB document | Single atomic update, no multi-document transaction needed | Large documents, hot documents, must align lifecycles |
| Short multi-document transaction | Multiple documents commit or abort together | Write conflicts, snapshot overhead, retries, cross-shard cost |
| Redis atomic command / script | Fast check-and-write within right key/slot scope | Hot keys, long scripts block other commands, no external rollback |
| Redis `WATCH/MULTI/EXEC` | Optimistic concurrency across operations | High conflict retry loops, connection state management |
| Cassandra LWT | Enforces write conditions in supported scope | Extra consensus round-trips, hot partitions, lower throughput under contention |
| Cassandra denormalized tables/batches | Supports multiple access patterns | Multiple update targets, no default cross-partition isolation |
| Neo4j ACID transaction | Consistent graph updates across multiple nodes/relationships | Lock contention, deadlocks/retries, fan-out and query cost |
| Eventual read models / sagas | Avoids holding long cross-datastore transactions | Lagging data, intermediate states, requires checkpoints/reconciliation |

A MongoDB or Neo4j transaction containing tens of thousands of operations or external network/CPU work will easily hit timeouts and conflicts. Keep external HTTP calls out of transactions; prepare data beforehand, keep commit windows short, and use outbox for external side effects.

Indexes speed up finding objects to lock/write, yet **indexes alone do not provide isolation**. In Cassandra, design partition keys around LWT conditions; in Neo4j, use unique constraints on IDs and limit traversals; in Redis, avoid stuffing millions of users' activities into one key; in MongoDB, choose shard keys to minimize cross-shard coordination.

## 13. Concurrency and Repeatable-Read Testing Scenarios

Mock-repository unit tests rarely reproduce race conditions. You need integration tests against real databases with control over two clients' interleaving, plus disconnect testing at commit time.

| Case | Verification method |
| --- | --- |
| Two clients decrementing inventory with 1 item left | Successful orders never exceed stock; no negative stock |
| Two threads registering with the same key | Only one create-if-absent succeeds; valid owner retries are not misclassified |
| MongoDB snapshot reads in transaction | In-transaction reads follow expected semantics; external reads are not assumed part of the same snapshot |
| MongoDB commit loses response | Stock is not deducted twice; state can be queried by operation ID |
| Redis `WATCH` hit by concurrent write | `EXEC` aborts per condition; adapter distinguishes abort from disconnect |
| Redis `EXEC` hits runtime error on one command | Other commands executed are inspected; rollback is not assumed |
| Cassandra LWT with two clients running `IF NOT EXISTS` | `[applied]` reflects exact outcome; timeouts undergo reconciliation |
| Cassandra multi-partition logged batch | Do not assume readers always see the whole group simultaneously |
| Neo4j two transactions modifying same node/relationship | Uniqueness/invariants preserved; conflicts/deadlocks handled |
| Neo4j two reads under read committed | Do not blindly assert repeatable read without protection design |
| Worker crashes after writing one read model before ACK | Replay does not double-count; systems eventually converge by version |

Observe **conflict rates, transaction retries, lock hold times, timeouts, unknown commit outcomes, p95/p99, replica lag, and consumer backlogs**. Logs may retain `operationId`/request correlation, but must not record secrets, passwords, or PII payloads.

### 13.1. Do Not Mistake a Green Test for "All Races Eliminated"

Running two threads a few times may miss a race due to lucky scheduling. Use synchronization barriers (barriers/latches) to force operations to interleave, vary network delays, retries, and client counts, and assert final invariants via a **sufficiently fresh read path**. Test missing records, version changes prior to commit, and primary failover right while the client awaits a reply.

## 14. Applied Exercise: Class Enrollment for the Last Seat

A Java learning platform has class `class17` with **1 seat** left. Users `u42` and `u43` enroll concurrently. When one enrollment succeeds, the system must:

1. Record the enrollment with unique key `(classId, userId)`.
2. Decrement `remainingSeats`, never below 0.
3. Emit an `EnrollmentConfirmed` event to update Redis cache, Cassandra activity feed, and Neo4j student–class relationships.
4. When the API times out after a write, the client can resend with the same `operationId`.
5. The post-enrollment confirmation page must show the confirmed state immediately; analytics dashboards may lag.

**Design prompts:**

- On MongoDB, compare **embedding in a single conditional document** vs. **multi-document transaction**. How does each enforce `remainingSeats >= 0`? Under heavy concurrent enrollment, which path creates a hot document?
- If using Cassandra as the enrollment source, is LWT `IF NOT EXISTS` on `(classId,userId)` enough to stop **two different users** from claiming the last seat? If not, what quota/seat coordination mechanism is needed?
- If using Redis `WATCH/MULTI/EXEC` for temporary seat holds, how should keys and TTLs be designed? Why does a Redis transaction alone not guarantee the enrollment committed in MongoDB?
- In Neo4j, does creating `(:User)-[:ENROLLED]->(:Class)` inside a transaction protect `remainingSeats` living in MongoDB? What event sync mechanism is required?
- If Java loses the response after commit, what can the API return? How do you look up by `operationId` to avoid decrementing seats twice?
- When the analytics dashboard reads a lagging Redis version, what should the confirmation API return right after registration? When should the authoritative source be read?

**Solution hints:** Establish an **authoritative source** for remaining seat quota; use a strong conditional update on **the same quota object**, or a multi-document transaction protecting both quota and enrollment in the same database, alongside a unique idempotency key to distinguish retries. Two independent LWTs for two different users **do not automatically enforce** the total seat invariant when quota sits on another key. Persist events/outbox durably inside the guaranteed commit boundary and have workers update Redis/Cassandra/Neo4j idempotently. The confirmation page uses a read path satisfying read-your-writes; dashboards use lagging projections only where the contract permits.

## 15. Pre-Transaction Selection Checklist

1. **Invariants:** What must never break — balance, uniqueness, status, permissions, or just display counters?
2. **Data unit:** Does the invariant sit within one document/key/partition/node or span multiple objects?
3. **Isolation:** Can concurrent transactions cause lost updates, phantoms, or write skew? Are snapshots, locks, CAS, or stronger guarantees needed?
4. **Re-reading:** Is the requirement repeatable read **inside a transaction**, read-your-writes **after commit**, or outcome reconciliation **after timeout**?
5. **Engine scope:** What do MongoDB/Redis/Cassandra/Neo4j primitives actually guarantee and **not guarantee**?
6. **Failures:** What does the client do on conflicts, timeouts, unknown commit outcomes, failovers, or lagging replicas/read models?
7. **Operations:** How long do transactions last, how many nodes/shards/partitions participate, and how do write loads and indexes interact?
8. **Beyond DB boundaries:** Which outbox, saga, idempotency, and checkpoints are needed for side effects in other systems?

## 16. Conclusion

**There is no single NoSQL transaction model across all engines.** MongoDB offers atomic single-document updates and snapshot-based multi-document transactions; Redis provides atomic commands, `MULTI/EXEC`, `WATCH`, and scripts within its own scope; Cassandra uses partition-level writes, conditional LWT, and batches with isolation limits; Neo4j supports ACID graph transactions but defaults to read committed.

When coding in Java, **state isolation and repeatable-read requirements explicitly before choosing commands**. Distinguish repeatable reads within a transaction, reading your own writes after commit, and reading to reconcile an indeterminate operation. Scope invariants properly, bound conflicts and retries, measure costs, and design recovery for updates that cross a single datastore's boundary.
