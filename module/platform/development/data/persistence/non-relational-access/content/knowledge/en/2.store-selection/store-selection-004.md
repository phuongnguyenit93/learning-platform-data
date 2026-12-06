# Consistency, Durability, and Transaction Scope Requirements

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — accessing NoSQL data from Java applications. In the **Store Selection** chapter, this lesson establishes how to define requirements for consistency, durability, and transactions before choosing among a document store (MongoDB), key-value store (Redis), wide-column store (Cassandra), and graph database (Neo4j).

A system can read and write very fast and still choose the wrong data store if it does not know **when new data must become visible**, **under which failures an acknowledged write may be lost**, and **which changes must succeed or fail together**. Those three questions matter far more than the label "NoSQL".

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Turn business requirements into clear contracts for data freshness, post-write durability, and transaction scope.
2. Distinguish *replica consistency*, *business-invariant consistency*, *atomicity*, and *isolation*; avoid assuming a "quorum" option automatically solves everything.
3. Explain write acknowledgements, replicas, durable logs, backups, and RPO/RTO metrics.
4. Compare relevant mechanisms across MongoDB, Redis, Cassandra, and Neo4j; recognize when multi-record transactions or redesigned data boundaries are needed.
5. Design Java operations that are safe against concurrency races, timeouts, retries, and "unknown write outcome" states.

## 2. Start with a Data Contract

A single e-commerce application has multiple data types with different requirements:

| Business Operation | Invariants and Data Visibility | Durability After Ack | Update Boundary |
| --- | --- | --- | --- |
| Reserve stock for one SKU | Available quantity must not drop below 0; two concurrent requests must not claim the last unit | After reporting reservation success, losing an app process must not lose the reservation | Checking the condition and deducting stock must be **one atomic operation** |
| Create order and deduct stock | No confirmed order may exist without the corresponding stock update per business design | Order evidence must survive defined failures | Multiple records require **one transaction** or a distributed workflow with compensation |
| View counter | Metrics may display a few seconds late; can be recomputed | Losing a portion of recent counts is acceptable if a source exists to rebuild | Single key/counter; no multi-record transaction needed |
| Graph friendship relationship | Once connection is confirmed, nodes and edges must satisfy business constraints | Confirmed relationships must survive expected server failures | Multiple nodes/edges within the same graph database |
| Telemetry events | Readers accept delayed data; events must not be duplicated on resend | Must know maximum events lost on node/zone failure | Partition-keyed writes; duplicate handling via event ID |

Write contracts in verifiable terms rather than writing "needs high consistency":

- **Visibility:** After the API returns `201 Created`, the creator's session must be able to read back the order; analytics screens may lag up to 5 seconds.
- **Invariant:** `available >= 0` at every system-acknowledged state. Invariants must be enforced by real concurrency mechanisms, not merely an `if` check in Java.
- **Durability:** After a success response, the system must tolerate losing one data node per deployment configuration; separate requirements apply if surviving a full zone loss is required.
- **Atomic scope:** Order changes and stock record changes must commit together, or the system must represent intermediate states explicitly for compensation.
- **Failure contract:** If a client times out after sending a command, it can query by `requestId` to determine the outcome without applying the effect twice.
- **SLO:** Set limits for p95/p99 latency, load, error rate, availability, and expected network conditions.

Two metrics typically accompany durability requirements:

- **RPO (Recovery Point Objective):** Maximum acceptable data loss upon recovery, usually expressed as time or event count. RPO = 0 is a very strong requirement and must be tied to a specific failure class.
- **RTO (Recovery Time Objective):** Maximum acceptable time to restore service operation, distinct from the amount of data lost.

## 3. "Consistency" Has Multiple Meanings

### 3.1. Replica Consistency: When Does a Write Become Visible?

When data is replicated across multiple nodes, a read may hit a node that has not yet received an update. Models to distinguish:

| Model / Guarantee | Practical Meaning | Cases to Consider |
| --- | --- | --- |
| **Linearizability** | Every operation on an object appears to occur at a single point in time between start and completion; a read starting after a successful write must see that write's result | Coordination locks, resource ownership decisions |
| **Strong consistency** | Umbrella term; must ask specifically whether linearizable, serializable, or reading the latest replica under a specific policy is meant | Do not use the word "strong" as a test criterion |
| **Read-your-writes** | A session's reads observe the successful writes made by that same session | A buyer who just placed an order must see it |
| **Monotonic reads** | Within the same session, reads do not revert to an older version after already observing a newer one | Switching across read replicas |
| **Causal consistency** | Causally related operations are observed in order; unrelated operations need not share a single global order | Posting a comment after creating a post |
| **Eventual consistency** | If writes stop and the network heals, replicas eventually converge; stale values may be read in the meantime | Counters, recommendations, cached data |

**Linearizability** describes real-time ordering of single-object operations; **serializability** describes equivalence to some serial execution schedule of *transactions*. A system can provide snapshot isolation for transactions without achieving serializability in all scenarios.

### 3.2. Business-Invariant Consistency

This is the **C** in ACID: every committed transaction must leave data satisfying defined constraints. For instance, during a fund transfer, the sum across both accounts must not spontaneously increase or decrease; when placing an order, inventory must not go negative.

Reading from a quorum or routing to a primary node **does not automatically** protect multi-record constraints. If the application reads `stock = 1`, checks it in Java, and then sends a decrement command, two threads can both pass the check. You need a conditional update directly in storage, an appropriate transaction, or a different data model.

### 3.3. Replica Quorum Is Not a Transaction

Given replication factor `RF`, some systems use read level `R` and write level `W`. The condition `R + W > RF` creates node-set overlap *under specific assumptions*. However, it does not inherently provide linearizability, cross-key update ordering, isolation, or automatic handling of clocks and concurrent writes. Cassandra also relies on version reconciliation and provides a separate path for lightweight transactions.

Similarly, CAP addresses the trade-off between **consistency and serving certain requests during a network partition**. You cannot stamp a fixed "CP" or "AP" label onto every API of a product: outcomes depend on topology, chosen consistency levels, routing, and specific operations. Even during normal network conditions, the trade-off between latency and consistency still exists.

## 4. Durability: Success at Which Layer?

Separate the following milestones:

1. The command reached the server process.
2. The server applied the change to in-memory data structures.
3. The change was written to a durable log/storage according to the fsync policy.
4. A subset of replicas received and acknowledged the write.
5. The application received a success response.
6. The data has standby replicas, backups, and a verified recovery procedure.

These milestones are not synonymous. "Reached two replicas" may not mean "both replicas called fsync". "Fsynced on one machine" does not guarantee surviving full machine loss without replicas. "Having three replicas" also does not replace backups when accidental deletion or data corruption occurs.

| Mechanism | Primary Protection | Limitations to Clarify |
| --- | --- | --- |
| Journal / write-ahead log / commit log | Recover changes after a process or node restarts | Depends on flush/fsync policy and disk state |
| Multi-replica write acknowledgement | Reduces data loss risk when a single node fails | Replicas may share failure domains such as power, rack, or zone |
| AOF / snapshot | Restores state of an in-memory store | Data loss window depends on sync mode and snapshot timing |
| Restore-tested backups | Recovers from accidental deletion, data corruption, cluster loss | Backup frequency creates its own RPO; restore takes time |
| Idempotency and audit log | Controls request replay, resolves uncertain write outcomes | Does not replace durable persistence of primary data |

**Examples:** Enabling Redis AOF with `appendfsync everysec` generally trades a window of recent updates near a crash for throughput; it is not a hard promise of "losing at most exactly 1 second". MongoDB `writeConcern: "majority"` requires write acknowledgement from a majority of voting members per configuration, yet fault tolerance still depends on replica placement and journaling policy. Cassandra requires examining consistency level, replication factor, and commit-log synchronization. Neo4j provides ACID transactions within a single database, while surviving node/zone loss still depends on cluster deployment.

When defining "must not lose data", always state the scenario: **single process crash, single node loss, availability zone loss, region loss, network partition, or accidental deletion**. Each scenario drives different designs.

## 5. Transaction Scope and Isolation Levels

Understand the four ACID properties accurately:

- **Atomicity:** Changes within a transaction boundary commit together or not at all.
- **Consistency:** Data constraints hold provided the transaction and application declare and enforce them properly.
- **Isolation:** How much concurrent transactions affect each other; snapshot isolation does not eliminate all write skew anomalies.
- **Durability:** Confirmed transactions survive according to storage policies and the failure model.

Before picking a store, draw the data boundary that must be atomic. This may be one document, one key, one partition, multiple documents within the same MongoDB deployment, or a set of nodes/edges in one Neo4j database. **Operations across MongoDB + Redis + Cassandra + Neo4j do not naturally combine into a single transaction.** When coordinating multiple systems, use outbox, saga, and tracked compensation steps.

### 5.1. Comparison by Practical Mechanisms

| Storage System | Read/Write Controls | Durability to Configure | Atomic/Transaction Boundary | Common Misconceptions |
| --- | --- | --- | --- | --- |
| **MongoDB** — document | `readConcern`, `readPreference`, `writeConcern`; `"linearizable"` available for qualifying single-document reads | `w: "majority"`, journaling per deployment policy, replica set/sharded cluster topology | Single-**document** operations are atomic; supports **multi-document/collection** transactions in supported deployments | `readConcern: "majority"` alone does not make all reads linearizable; snapshot transactions do not automatically prevent all write skew |
| **Redis** — key-value/in-memory | Single commands on an instance execute sequentially; replica reads may lag because replication is typically async | RDB, AOF, and `appendfsync`; `WAIT` can wait for replicas to acknowledge receiving writes | Single commands are atomic; `MULTI/EXEC` and Lua execute a group of commands atomically on the server; `WATCH` aids optimistic concurrency | `MULTI/EXEC` does not automatically roll back earlier commands if a later command errors; `WAIT` does not turn Redis into consensus commit or guarantee fsync |
| **Cassandra** — wide-column | `ONE`, `LOCAL_QUORUM`, `QUORUM`, `ALL` depending on topology; `SERIAL`/`LOCAL_SERIAL` for LWT | Replication factor, commit log, and flush policy; must account per datacenter | Updates at row/partition granularity; `IF ...` uses lightweight transactions for compare-and-set within supported scope | Logged batches do not provide SQL-style isolation and multi-partition rollback; regular quorums do not replace LWT |
| **Neo4j** — graph | Read/write transactions with driver routing; bookmarks preserve causal order across sessions | Logs, durable storage, clustering, and backups per configuration | ACID transactions across multiple nodes/edges within **one database** | Do not assume atomic transactions across multiple databases or external services; bookmarks are not distributed transactions |

The table describes **configurable mechanisms**, not guarantees of a specific deployment. In production, verify version, cluster type, storage resources, replica count, datacenter placement, and driver parameters.

### 5.2. Designing Around Data Boundaries

- **MongoDB:** If all data needing synchronization fits cleanly in a single document with reasonable size and query patterns, single-document operations are simpler than multi-document transactions. When an invariant genuinely spans multiple documents, use transactions and evaluate lock, retry, and latency costs.
- **Redis:** Put related checks and updates into **one command, script, or transaction with `WATCH`**. With Redis Cluster, keys in multi-key operations must satisfy hash-slot co-location rules. Using Redis for caches/locks/counters also requires analyzing lost writes after failover.
- **Cassandra:** Design schemas around queries and partition keys. LWT supports conditional compare-and-set, but incurs consensus overhead; do not rely on logged batches across partitions as an accounting-invariant mechanism.
- **Neo4j:** Use transactions to update related relationships/nodes within the same database; add constraints and concurrent-update handling rules to protect validity.

## 6. Implementation Examples from a Java Application

The snippets below illustrate key parts of the data contract; they assume drivers are already configured and variables like `client`, `session`, collections, and business keys exist. Check exact APIs for your driver version before adopting in a project.

### 6.1. MongoDB: Enforcing Inventory Invariants and Creating an Order in One Transaction

If only deducting stock on a single document, a conditional `updateOne` checking `available >= qty` suffices to prevent two requests from taking the last unit. When you must **create an order and deduct stock atomically**, use a multi-document transaction:

```java
TransactionOptions options = TransactionOptions.builder()
    .readConcern(ReadConcern.SNAPSHOT)
    .writeConcern(WriteConcern.MAJORITY)
    .build();

try (ClientSession session = mongoClient.startSession()) {
    session.withTransaction(() -> {
        UpdateResult stock = inventory.updateOne(
            session,
            Filters.and(
                Filters.eq("_id", sku),
                Filters.gte("available", quantity)
            ),
            Updates.inc("available", -quantity)
        );

        if (stock.getModifiedCount() != 1) {
            throw new IllegalStateException("Insufficient stock");
        }

        orders.insertOne(
            session,
            new Document("_id", orderId)
                .append("sku", sku)
                .append("quantity", quantity)
                .append("status", "CONFIRMED")
        );
        return null;
    }, options);
}
```

The invariant is enforced **inside MongoDB**, not via a read followed by Java-side calculation. The `orderId` must be unique (with a unique index) and requests need idempotency handling. The `withTransaction` callback can be re-invoked when the driver retries transient errors; do not send emails, charge external services, or emit notifications directly inside the callback. When an "order created" event must be published, write an outbox record in the same transaction and publish after commit.

### 6.2. Redis: Checking and Deducting Stock in One Atomic Script

Do not issue two separate commands such as `GET stock`, check in Java, and then `DECRBY`; another request can modify the count between the two commands. A Lua script runs atomically on the Redis server with respect to the commands it executes:

```java
String reserveScript = """
    local current = tonumber(redis.call('GET', KEYS[1]) or '0')
    local requested = tonumber(ARGV[1])
    if current < requested then
        return 0
    end
    redis.call('DECRBY', KEYS[1], requested)
    return 1
    """;

Long reserved = redisCommands.eval(
    reserveScript,
    ScriptOutputType.INTEGER,
    new String[] {"stock:" + sku},
    String.valueOf(quantity)
);

if (reserved != 1L) {
    throw new IllegalStateException("Insufficient stock");
}
```

Checking and deducting will not be interleaved by other commands on the executing instance. However, **in-memory atomicity does not equal durability across failovers**. If this outcome backs legally or financially binding orders, design a durable backing store and reconciliation when Redis promotes a new primary. Scripts also do not provide general rollback if the script performs partial writes and then errors; keep scripts short, validate inputs, and guard errors before mutating.

### 6.3. Cassandra: Compare-and-Set via Lightweight Transactions

A valid use case is a conditional update on the **same partition key**. The expected value is read beforehand; the CAS command succeeds only if the state still matches.

```java
PreparedStatement prepared = cassandraSession.prepare(
    "UPDATE stock_by_sku " +
    "SET available = ? " +
    "WHERE sku = ? " +
    "IF available = ?"
);

BoundStatement statement = prepared.bind(newAvailable, sku, expectedAvailable)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);

Row result = cassandraSession.execute(statement).one();
boolean applied = result != null && result.getBoolean("[applied]");

if (!applied) {
    // Re-read state and decide whether to retry according to business rules.
}
```

LWT incurs higher latency than standard writes because it executes a consensus protocol. `LOCAL_QUORUM` and `LOCAL_SERIAL` are only appropriate when the corresponding topology, datacenter, and consistency assumptions hold. If conditions span multiple partitions, redesign the aggregate or apply a workflow rather than treating separate LWTs as one transaction.

### 6.4. Neo4j: Modifying Relationships in One Transaction

When business logic depends on relationships, Neo4j transactions let you group multiple graph changes into a single commit unit:

```java
try (org.neo4j.driver.Session session =
         neo4jDriver.session(SessionConfig.forDatabase("neo4j"))) {

    String followedId = session.executeWrite(tx -> {
        var result = tx.run(
            "MATCH (a:User {id: $source}), (b:User {id: $target}) " +
            "MERGE (a)-[:FOLLOWS]->(b) " +
            "SET a.updatedAt = datetime() " +
            "RETURN b.id AS id",
            Map.of("source", sourceId, "target", targetId)
        );
        return result.single().get("id").asString();
    });
}
```

`executeWrite` includes retry handling for certain transient errors; callbacks must avoid side effects outside the graph. Place an appropriate uniqueness constraint on `:User(id)`, handle cases where either node does not exist, and use bookmarks/sessions appropriately if subsequent reads must observe recent writes across a cluster.

## 7. Requirements-Based Decision Table

| Scenario | Minimum Contract | Design Direction Worth Exploring | When to Reconsider |
| --- | --- | --- | --- |
| User profile as one document | Atomic update of one profile, read back latest version | MongoDB document + conditional update; read/write concern per SLO | Multiple profiles must jointly satisfy an invariant |
| Login session cache with TTL | Single-key atomic update, tolerate cache loss and rebuild | Redis `SET ... NX EX` or equivalent key operation | Cache is actually the sole unrecoverable store of access grants |
| Counters / leaderboards | Fast updates, tolerate recovery from event source | Redis with suitable AOF/replicas, or aggregation pipeline | Zero unit loss required across every failure class |
| High-volume distributed events | Partition scaling; clear RPO, read/write levels, and deduplication | Cassandra with verified partition key, replication factor, and consistency level | Cross-partition transactions with strong isolation |
| Relationships needing multi-edge updates | Preserve graph constraints and commit together | Neo4j transaction within one database | Must commit atomically with payment or another store |
| Orders and inventory | No confirmed order without completing corresponding stock update | MongoDB transaction if co-located in same deployment; or state workflow + outbox/saga | Transactions span multiple store types, services, or exceed transaction throughput limits |

**Do not choose from this table alone.** Test with realistic key distribution, query shapes, replica counts, failures, and latency; the same technology may or may not fit depending on each operation's contract.

## 8. Timeouts, Retries, and Uncertain Write Outcomes

This scenario frequently causes duplicate orders or double charges:

```mermaid
sequenceDiagram
    participant J as Java Application
    participant D as Data Store
    J->>D: Write with requestId = R123
    D->>D: Write/commit succeeds
    D--xJ: Response lost on the network
    Note over J: Timeout does not prove write failed
    J->>D: Query or retry with R123
    D->>D: Check idempotency, reconcile result
    D-->>J: Return existing status
```

Handling principles:

1. **Assign a durable idempotency key** per business action (`orderId`, `paymentRequestId`, `eventId`); enforce a unique constraint or suitable compare-and-set mechanism. A Redis TTL key only prevents duplicates within the TTL window and up to Redis's survivability.
2. **Separate "confirmed failure" from "unknown outcome".** Timeouts can happen after commit. Before retrying a non-idempotent task, read back state by business key.
3. **Bound retries** using exponential backoff + jitter; retry only transient errors per driver documentation. Validation errors, unique violations, and out-of-stock errors are not fixed by infinite retries.
4. **Do not trigger external side effects inside auto-retried transaction callbacks.** Use an outbox or queue with idempotent consumers for emails, payments, and integration events.
5. **Distinguish read/write consistency from failover semantics.** After primary promotion, verify whether data matches the expected version, token, or ordering.
6. **Make storage decisions observable:** log `requestId`, attempt, consistency level, read/write concern, commit status, error code, latency, and retry count. Avoid logging secrets and raw personal data.

## 9. Verification Through Experiments and Acceptance Criteria

Consistency theory is only useful when tested in the target deployment. For each constraint, specify inputs, injected faults, and allowed outcomes:

| Test | How to Execute | Observation Criteria |
| --- | --- | --- |
| Contended stock reservation | 100 concurrent requests reserving 1 SKU with quantity 1 remaining | Exactly 1 succeeds; stock never goes negative |
| Read-your-writes | Write succeeds, immediately read through production routing path | Reads the newly written version if required by contract |
| Post-commit timeout | Drop/block response after server commit; resend same `requestId` | No duplicate order/charge; status lookup path works |
| Single-node loss | After ACK, stop one data node and route traffic to remaining nodes | Data loss does not exceed committed RPO; RTO meets target |
| Multi-zone simultaneous failure | Sever connectivity between datacenters per operational scenario | Operations reject or accept strictly per policy |
| Backup restore | Restore into an isolated environment and validate integrity | RPO/RTO and business referential integrity verified |
| Consistency level latency | Benchmark `ONE` vs. `LOCAL_QUORUM`, single-document vs. transaction, etc. | Measure p95/p99, timeouts, throughput, and retries under target load |

In Cassandra tests, replica counts and datacenters must match the semantics of the chosen consistency levels; MongoDB requires an actual replica set/sharded cluster to properly test transactions and write concerns; Redis must be tested with the exact AOF/replica/failover configuration; Neo4j requires testing session routing, bookmarks, and an actual cluster.

## 10. Design Exercise

**Context:** A Java service manages inventory, creates orders, displays view counts, and recommends friend connections. The system is considering MongoDB, Redis, Cassandra, and Neo4j.

Build a table for each data type with these fields:

```text
operation
business_invariant
max_acceptable_staleness
atomic_scope
failure_model
rpo / rto
write_ack_policy
retry_and_idempotency_rule
test_that_proves_the_contract
```

Evaluate three requirement scenarios:

1. **Display-only view counts:** Losing recent counts during a reboot can be recomputed from logs. Do you need multi-key transactions? What must AOF/snapshot, backup, and retry policies satisfy?
2. **Reserving the last item:** Two users order the same SKU concurrently. Prove the check-and-decrement has no race condition. If an order must also be written to another collection, how does the transaction boundary change?
3. **Friend suggestion flow:** A `FOLLOWS` connection committed, yet a read replica lags. The app must guarantee "if I just followed someone, I see it immediately"; how should sessions, bookmarks, and read routing be used? What happens when the user switches devices?

**Self-check hints:** One candidate design might use Redis to accelerate counters with a rebuild source; MongoDB conditional updates/transactions for orders and stock when placed in the same database; Neo4j transactions and causal bookmarks for relationships; Cassandra for high-volume event streams if partition-based schemas and consistency contracts are acceptable. Every choice must be proven by failure tests, not just product names.

## 11. Design Pitfalls to Catch Early

- Reading a value, checking it in Java, and issuing a separate update while assuming concurrent invariants are protected.
- Treating `w: "majority"`, `LOCAL_QUORUM`, or `WAIT` as interchangeable synonyms for "ACID".
- Assuming all transactions with snapshot isolation are serializable.
- Using multi-key or multi-partition batches as distributed rollback transactions when the technology offers no such guarantee.
- Treating a driver ACK as survival across all failures without defining failure models, disk flushes, replication, and RPO.
- Retrying every timeout by blindly re-invoking `INCR`, stock deduction, order creation, or payment without idempotency.
- Testing only when all nodes are healthy; ignoring lagging read replicas, failovers, network partitions, backup restores, and config changes.
- Putting all data into the lowest-latency store without separating sources of truth, caches, derived views, and transactional data.

**Definition of done:** For every critical operation, the designer must specify (1) invariants to protect, (2) who sees writes and when, (3) survivability across failures, (4) commit boundaries, (5) how uncertain write outcomes are handled, and (6) tests proving those commitments. Once these six points are clear, selecting a Java driver and NoSQL store stands on solid engineering ground.
