# Distinguishing Executing Multiple Commands From a Guaranteed Transaction

A Java application needs to transfer 100,000 VND from wallet A to wallet B. A developer sequentially invokes two commands: **debit A**, then **credit B**. Both commands are valid, yet if the application is interrupted partway through, A has been debited while B has not received the funds. If two transfer requests run concurrently, they can also read the same old balance and break the invariant that **balances must never be negative**. Writing two statements next to each other in one method **does not automatically turn them into a transaction**.

This lesson belongs to the **Transactions and Concurrency** chapter of module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Its scope covers how Java applications access NoSQL stores across document, key-value, wide-column, and graph models through MongoDB, Redis, Apache Cassandra, and Neo4j. Each engine provides its own atomic write mechanisms, concurrency controls, and durability guarantees; the goal of this lesson is to distinguish **sending multiple commands** from **executing multiple changes under a well-defined transactional contract**.

After this lesson, you will be able to:

- Explain why a sequence of commands, a batch, a pipeline, or a Java method is not synonymous with a transaction.
- Analyze **atomicity**, **isolation**, **consistency**, and **durability** guarantees within the scope of a single datastore.
- Distinguish single-object updates, compare-and-set/conditional writes, and multi-operation transactions.
- Apply MongoDB multi-document transactions, Redis MULTI/EXEC/WATCH, Cassandra BATCH/LWT, and Neo4j transactions within their proper limits.
- Recognize lost updates, write skew, duplicate-creation races, commit timeouts, and twice-executed side effects.
- Choose an appropriate approach when an operation spans multiple NoSQL systems or message brokers.

## 1. Foundational Example: Two Valid Commands Can Still Produce an Invalid State

Suppose there are two records:

~~~text
wallet:A = 500000
wallet:B = 100000
Requirement: transfer 100000 from A to B
Invariant: A + B = 600000, A >= 0, B >= 0
~~~

Program flow without a transaction:

~~~java
void transfer(String from, String to, long amount) {
    walletStore.decrease(from, amount);  // Command 1
    walletStore.increase(to, amount);    // Command 2
}
~~~

Look at the points where failures can occur:

| Point in time | State that can appear | Problem |
| --- | --- | --- |
| Before command 1 | A=500000, B=100000 | Not yet transferred |
| After command 1, before command 2 | A=400000, B=100000 | Sum is only 500000; invariant is broken |
| Application crashes right after command 1 | A=400000, B=100000 may persist indefinitely | No automatic undo because the two commands belong to two separate units |
| Both commands finish | A=400000, B=200000 | May be correct, assuming no other concurrent updates |
| Command 2 finishes but response is lost | Java does not know the final outcome | A retry may credit B a second time |

**Without a transaction**, intermediate changes can become observable and a later operation can fail even though the earlier one was already persisted. **With a transaction supporting the right scope**, either all changes in the transaction commit per the contract, or uncommitted changes are not exposed as final results according to the engine's rollback/isolation rules.

~~~mermaid
sequenceDiagram
    participant J as Java Service
    participant DB as Database
    J->>DB: Command 1: debit wallet A
    DB-->>J: Success
    Note over J,DB: Invariant is temporarily wrong and may be observed
    J-xDB: Crash before command 2
    Note over J,DB: No transaction wrapping both commands: command 1 is not auto-rolled back
~~~

In this lesson, the wallet example is used to make errors easy to see. Real financial systems also require ledgers, transaction deduplication, auditing, reconciliation, security, and compensation workflows; money transfers should not be implemented with just two simple add/subtract operations.

## 2. Five Concepts That Are Often Mixed Up

| Concept | Problem solved | Automatically guarantees all-or-nothing? |
| --- | --- | --- |
| **Sending sequential commands** | Organizes logic sequentially in Java | No |
| **Pipeline** | Reduces round-trips by sending multiple commands consecutively without waiting for each reply | No; primarily a network optimization |
| **Batch / bulk** | Groups multiple mutations or requests; semantics depend on API and engine | Cannot conclude without reading the specific contract |
| **Single atomic operation** | One operation processed without being split beyond the engine's atomicity scope | Yes, but only within the **scope** of that operation |
| **Multi-operation transaction** | Groups operations into a unit of commit, rollback, and isolation per supported level | Potentially, if the engine supports it and the transaction covers all operations |

A Java method running in the same thread or using the same client can still issue multiple independent commands. Conversely, a single conditional update statement may suffice to satisfy a business requirement without needing a multi-statement transaction.

### ACID Must Be Understood by Scope

- **Atomicity:** Changes within the transaction scope can commit as one unit, rather than exposing partial results.
- **Consistency (by invariants):** A properly written transaction must transition data from one valid state to another valid state. Engines provide constraints and isolation; the application must still write the right conditions and business rules.
- **Isolation:** Defines how concurrent transactions observe or affect one another. Isolation levels and exceptions vary by engine.
- **Durability:** Defines which failure types a successful commit survives, according to write concern, replication, journal/commit log/persistence, and topology.

**ACID is not a uniform on/off switch across all NoSQL systems.** You must explicitly ask **how many documents/keys/partitions/nodes a transaction covers, where reads come from, when a commit is acknowledged, and what happens on disconnect**.

## 3. Atomicity Does Not Imply Isolation, Durability, or Idempotency

An atomic operation can guarantee no one sees that operation itself split in half, yet it may not protect against concurrent operations or survive every kind of failure.

| Scenario | Property to examine |
| --- | --- |
| Debit wallet A succeeds, credit wallet B fails | Atomicity of **both changes together** |
| Two workers both read balance 500 and write 400, losing one debit | Isolation / optimistic concurrency / atomic update |
| Server reports commit complete, then loses power | Durability per journaling/replication and failure type |
| Timeout immediately after commit, client re-sends transfer request | Idempotency and outcome verification |
| Reading from replica after primary write still sees old value | Read consistency / visibility |

Idempotency is the property that **repeating the same request does not cause unintended changes to the business outcome**. It does not come automatically from transactions: two successful transactions can still create two orders if each retry uses a new ID.

## 4. Write Contention: Lost Updates and Conditional Checks

Consider two requests concurrently decrementing inventory from 5 to 4:

~~~text
Worker 1: read stock=5
Worker 2: read stock=5
Worker 1: write stock=4
Worker 2: write stock=4
Result: stock=4 even though 2 items were sold; should be stock=3
~~~

The problem is a **read-modify-write** implementation without concurrency control. There are generally three approaches:

1. **Conditional atomic update:** A single write command combined with a condition check, e.g., deduct stock only when **stock >= quantity**.
2. **Optimistic locking:** Store a **version**; the update succeeds only if the version has not changed, and on conflict, re-evaluate from the new state.
3. **Transaction with appropriate isolation/locking:** Put related operations in the same commit unit; invariants and conflict/retry behavior still need checking.

MongoDB example atomically updating a single document without needing a multi-document transaction:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Filters.gte;
import static com.mongodb.client.model.Updates.inc;

// products is a shared MongoCollection<Document>.
long quantity = 2;
UpdateResult result = products.updateOne(
    and(eq("_id", "sku-42"), gte("stock", quantity)),
    inc("stock", -quantity)
);

if (!result.wasAcknowledged()) {
    throw new IllegalStateException("Write was not acknowledged");
}
if (result.getMatchedCount() == 0) {
    // Product does not exist or insufficient stock.
    throw new IllegalStateException("Cannot deduct stock");
}
~~~

Assume **stock** is stored in a sufficiently wide integer type and the data has valid values. The **gte** condition and **inc** are in **the same command**; updating a single document in MongoDB is atomic. If the entire business logic only needs to protect stock on one document, this is usually simpler and more appropriate than a multi-document transaction. If the logic must also create an order in another collection as a single unit, a transaction or corresponding workflow must be designed.

## 5. MongoDB: From Single-Document Updates to Multi-Document Transactions

MongoDB provides atomicity for write operations on **a single document**. When multiple documents or collections must commit together, MongoDB supports transactions in suitable deployment topologies such as replica sets and sharded clusters, subject to version, configuration, and load limits.

### 5.1. Two Independent Commands Over the Same Client Are Not a Transaction

~~~java
accounts.updateOne(
    eq("_id", "wallet-A"), inc("balance", -100_000L));
accounts.updateOne(
    eq("_id", "wallet-B"), inc("balance", 100_000L));
~~~

The two commands execute sequentially, but are not wrapped in a **ClientSession transaction**. If command 2 fails, command 1 does not auto-rollback. If balance verification and joint success of both mutations are required, explicit conditions and transaction boundaries must be implemented.

### 5.2. Java Driver Example: Two Updates in the Same Transaction

The example assumes the **accounts** collection has String **_id** documents and **balance** as an integer in the smallest currency unit, not a double. **MongoClient** is created once at the application level; in the snippet below, **accounts** comes from that client.

~~~java
import com.mongodb.ReadConcern;
import com.mongodb.ReadPreference;
import com.mongodb.WriteConcern;
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import com.mongodb.TransactionOptions;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Filters.gte;
import static com.mongodb.client.model.Updates.inc;

void transfer(
        MongoClient client,
        MongoCollection<Document> accounts,
        String from,
        String to,
        long amount) {

    if (amount <= 0 || from.equals(to)) {
        throw new IllegalArgumentException("Invalid transfer request");
    }

    TransactionOptions options = TransactionOptions.builder()
        .readPreference(ReadPreference.primary())
        .readConcern(ReadConcern.SNAPSHOT)
        .writeConcern(WriteConcern.MAJORITY)
        .build();

    try (ClientSession session = client.startSession()) {
        session.withTransaction(() -> {
            UpdateResult debit = accounts.updateOne(
                session,
                and(eq("_id", from), gte("balance", amount)),
                inc("balance", -amount)
            );
            if (debit.getMatchedCount() != 1) {
                throw new IllegalStateException(
                    "Source wallet does not exist or has insufficient funds");
            }

            UpdateResult credit = accounts.updateOne(
                session,
                eq("_id", to),
                inc("balance", amount)
            );
            if (credit.getMatchedCount() != 1) {
                throw new IllegalStateException(
                    "Destination wallet does not exist");
            }
            return null;
        }, options);
    }
}
~~~

**Important points in this example:**

- Both **updateOne** calls receive the same **ClientSession**, and the lambda runs inside **withTransaction(...)**.
- If the source wallet has insufficient funds or the destination wallet does not exist, the code throws an exception so the transaction does not commit the changes as a successful transaction.
- Upon successful commit, MongoDB exposes the changes according to transaction semantics rather than as two independent writes. Durability still depends on **write concern**, journaling, and topology.
- **withTransaction** may retry the callback/commit on certain transient errors per driver mechanics. Do not send emails, call payment gateways, or publish messages as non-idempotent side effects directly inside the callback.
- The code assumes balances do not overflow integer limits and other invariants are established; real production systems need **operationId/idempotency**, auditing, and stricter validation.
- A session belongs to one unit of work and must not be shared arbitrarily across multiple threads; the client is the long-lived resource.

A transaction cannot stay open indefinitely: transaction lifetime limits, data retained in snapshots, write conflicts, and environment constraints can cause it to abort. Keep transactions **short, free of external interactions, and scoped only to what must commit together**.

### 5.3. Contention and Transaction Retries

If two transactions concurrently update the same document, one can hit a **write conflict** and abort/retry depending on the error. Having transactions does not mean both requests will always succeed on the first attempt.

When a commit times out or receives no response, **you cannot assume the transaction did not commit**. The MongoDB driver has handling for errors like **UnknownTransactionCommitResult**; applications must respect the driver's retry rules and design business operations that can be inspected/deduplicated.

Do not open a new transaction and re-execute the transfer with a **new operationId** just because an HTTP client timed out. That could become a second transfer, not the completion of the first one.

## 6. Redis: MULTI/EXEC Groups Commands Atomically in Execution Order, Not SQL-Style Rollback

Redis supports **MULTI** to queue commands and **EXEC** to execute them. During EXEC execution, commands from other clients do not interleave inside the transaction per Redis semantics. However, **Redis MULTI/EXEC does not provide rollback for already-executed commands if one command hits a runtime error**. This is the core difference from thinking "just wrap multiple commands and an error will undo everything."

### 6.1. MULTI/EXEC Differs From Pipeline

| Approach | Meaning | Risks to remember |
| --- | --- | --- |
| **Two separate GET/SET commands** | Each command runs independently | Another client can modify the key between commands |
| **Pipeline** | Batches commands to reduce round-trips | Does not create a transaction; does not guarantee non-interleaving by pipeline contract |
| **MULTI ... EXEC** | Queues commands then runs them as a group without interleaving during EXEC | Does not roll back succeeded commands if another errors at execution time |
| **WATCH + MULTI/EXEC** | Optimistic concurrency: cancels execution if a watched key changes before EXEC | Must watch the exact keys, on the same connection, and handle conflict/retry |
| **Lua script / Redis Functions** | Multi-step logic running atomically in server execution context per Redis semantics | Script errors are not SQL transactional rollbacks; must bound complexity and check persistence |

Example of a Redis sequence:

~~~text
MULTI
DECRBY wallet:A 100000
INCRBY wallet:B 100000
EXEC
~~~

If **wallet:A** holds a non-integer value and DECRBY errors while **wallet:B** is valid, the operation on B may still execute. Redis returns the respective result/error for each command in EXEC; **it does not automatically undo** the succeeded command. Thus, this example is **not sufficient** for implementing a money transfer with all-or-nothing/non-negative guarantees.

### 6.2. WATCH to Avoid Overwriting Based on Stale Reads

A Java example with Jedis (pool initialized by the application) demonstrating an **optimistic check** on a single key before modifying it:

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;
import redis.clients.jedis.Transaction;
import java.util.List;

boolean withdraw(
        JedisPool pool, String walletKey, long amount) {
    if (amount <= 0) {
        throw new IllegalArgumentException("Amount must be positive");
    }

    try (Jedis jedis = pool.getResource()) {
        jedis.watch(walletKey);

        String current = jedis.get(walletKey);
        if (current == null) {
            jedis.unwatch();
            return false;
        }
        long balance = Long.parseLong(current);
        if (balance < amount) {
            jedis.unwatch();
            return false;
        }

        Transaction tx = jedis.multi();
        tx.decrBy(walletKey, amount);
        List<Object> replies = tx.exec();

        // Some APIs/versions represent a WATCH conflict with
        // null/empty or an exception; check the library contract.
        return replies != null && !replies.isEmpty();
    }
}
~~~

The **balance >= amount** condition above is checked before MULTI. **WATCH** causes EXEC not to apply the command group if **walletKey** was modified by another client during the watch window. A conflict outcome is not a permanent system failure: it can be returned to the caller for bounded retry or reported as a conflict.

This example operates on **a single integer key**, not a transfer between two wallets. Wrong value types, integer overflow, server restarts, replication, and write outcomes on timeout must be handled separately. If you only need a conditional single-key update, a **Lua script/Redis Function** or suitable representation can check and modify atomically without multiple GET/WATCH round-trips.

**Same connection:** WATCH, GET, MULTI, and EXEC must take place on the exact same connection per Redis semantics. Do not let an adapter borrow one connection for WATCH and accidentally issue EXEC on another. With Redis Cluster, multi-key operations can be restricted by **hash slots**; do not assume MULTI over two arbitrary keys in different slots will work.

### 6.3. Redis Persistence Differs From Transaction Execution

EXEC returning success does not prove data has been durably written to replicas or fsynced to disk. Redis provides **RDB**, **AOF**, **replication** settings, and acknowledgment-waiting commands like **WAIT/WAITAOF** on supported versions. Those mechanisms address **durability**, do not replace business invariant checks, and do not turn runtime errors inside MULTI into rollbacks.

## 7. Cassandra: BATCH Is Not a Multi-Row Transaction With SQL-Style Isolation

Cassandra is designed around partitioning and replication. In CQL, **BATCH** groups multiple mutations; a **logged batch** provides atomicity guarantees for the mutations per Cassandra semantics via eventual recovery on failure. However, BATCH **does not provide full isolation across multiple partitions like a SQL transaction**, nor does it check balance conditions or prevent concurrent updates.

### 7.1. Do Not Use BATCH as a Shortcut for Transfers

Syntax example:

~~~sql
BEGIN LOGGED BATCH
  UPDATE wallet.account_by_id
  SET balance = 400000
  WHERE wallet_id = 11111111-1111-4111-8111-111111111111;

  UPDATE wallet.account_by_id
  SET balance = 200000
  WHERE wallet_id = 22222222-2222-4222-8222-222222222222;
APPLY BATCH;
~~~

This statement **neither reads the current balance nor verifies** that the transfer amount is available. The two balance values are also computed from an assumed state; if another concurrent request updates wallet A or B, a lost update can occur. Wrapping them in a **logged batch** does not create automatic compare-and-set or strong isolation across both partitions.

Moreover, logged batches spanning multiple partitions incur coordinator/batchlog overhead and are not a default throughput optimization tool. Choose batches based on actual semantics and limits; prefer partition/access-pattern-driven design, and consider another data model when transactional requirements do not fit.

### 7.2. LWT for Conditional Updates Within Supported Scope

Cassandra supports **Lightweight Transactions (LWT)** / conditional statements with **IF**, using consensus to verify conditions during updates.

Suppose the table is:

~~~sql
CREATE TABLE wallet.account_by_id (
    wallet_id uuid PRIMARY KEY,
    balance bigint
);
~~~

A Java compare-and-set update:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import java.util.UUID;

// session is a shared CqlSession.
UUID walletId = UUID.fromString(
    "11111111-1111-4111-8111-111111111111");
long expectedBalance = 500000L;
long nextBalance = 400000L;

PreparedStatement cas = session.prepare(
    "UPDATE wallet.account_by_id SET balance = ? "
        + "WHERE wallet_id = ? IF balance = ?"
);

ResultSet result = session.execute(
    cas.bind(nextBalance, walletId, expectedBalance)
);

if (result.wasApplied()) {
    System.out.println("Condition applied");
} else {
    System.out.println("Record changed or condition did not match");
}
~~~

**wasApplied()** indicates whether the conditional statement was applied; this is not an atomic transaction spanning two wallets in two different partitions. The example also assumes **expectedBalance** was obtained from a read path with appropriate semantics; logic must re-read and decide on conflict. LWT incurs higher overhead than regular writes and requires reviewing consistency/serial consistency per version and deployment.

If transfers between two accounts in two partitions are needed, consider a ledger model and transfer states **PENDING → COMMITTED/FAILED**, applying a workflow with idempotency/reconciliation. Do not promise that "two CQL UPDATEs inside a BATCH form an RDBMS-like ACID transaction."

## 8. Neo4j: Transactions for Operations Within the Same Graph Database

The Neo4j Java Driver provides session and transaction APIs. An individual Cypher statement executes in its own auto-commit transaction; sending two consecutive auto-commit statements **does not mean they roll back together** if the second statement fails. To commit as a unit, use managed or explicit transactions appropriately.

### 8.1. Example: Two Operations in the Same Managed Transaction

Assume the graph has a uniqueness constraint on **Person.id**:

~~~cypher
CREATE CONSTRAINT person_id_unique IF NOT EXISTS
FOR (p:Person) REQUIRE p.id IS UNIQUE;
~~~

Java:

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.Values;

void createConnection(Driver driver, String fromId, String toId) {
    try (Session session = driver.session()) {
        session.executeWrite(tx -> {
            tx.run(
                "MERGE (a:Person {id: $from})",
                Values.parameters("from", fromId)
            ).consume();

            tx.run(
                "MERGE (b:Person {id: $to}) "
                    + "WITH b MATCH (a:Person {id: $from}) "
                    + "MERGE (a)-[:KNOWS]->(b)",
                Values.parameters(
                    "from", fromId,
                    "to", toId
                )
            ).consume();
            return null;
        });
    }
}
~~~

Both **tx.run(...)** statements run inside the same transaction managed by **executeWrite(...)**. If the transaction commits successfully, both changes commit per Neo4j semantics; if the transaction aborts before commit, uncommitted changes roll back. Using **MERGE** with proper constraints can reduce duplicate nodes/relationships, but uniqueness constraints, edge direction, concurrency, and Cypher correctness must still be verified.

**Important note:** Managed transaction callbacks can be retried by the driver on certain transient errors. Do not call payment APIs, send emails, or publish non-idempotent messages directly inside the callback. This transaction belongs to **a single graph database** within Neo4j's limits; it does not cover MongoDB or Redis.

### 8.2. Transaction Guarantees Do Not Automatically Solve Every Conflict

Transactions provide commit boundaries and Neo4j's isolation mechanisms, yet applications must still choose business keys, indexes/constraints, locking/update strategies, and concurrent-writer handling. For instance, two requests creating nodes with the same ID should have a uniqueness constraint; simply checking via MATCH before CREATE is unsafe under concurrency.

If a Cypher query performs large traversals or a transaction holds locks for too long, throughput and latency can degrade. Keep units of work small, use indexed starting points, and measure **EXPLAIN/PROFILE** alongside transaction hold times.

## 9. Comparison Table: Where Do the Guarantees Actually Live?

| System / mechanism | Atomic or conditional unit | Isolation and concurrency | What is **not** automatically guaranteed |
| --- | --- | --- | --- |
| **MongoDB updateOne** | Atomic single-document write | Filter condition applied with update; can use version/CAS | Two different documents/collections committing together |
| **MongoDB transaction** | Multiple documents/operations via the same ClientSession | Transaction isolation per MongoDB mechanics, write conflict handling | Transactions across Redis/Neo4j/Cassandra, exactly-once HTTP retries |
| **Redis single command** | Per command per Redis semantics | Atomic command execution on server within corresponding scope | Multiple GET → SET commands automatically forming a transaction |
| **Redis MULTI/EXEC** | Group of commands without interleaving during EXEC | WATCH provides optimistic check prior to EXEC | Rollback of succeeded commands if a later command errors at runtime; default durability |
| **Redis Lua/Function** | Logic executes atomically per Redis execution model | Can inspect and modify suitable multiple keys in a script | SQL-style rollback, cross-store transactions, zero data loss in all cases |
| **Cassandra regular UPDATE** | Keyed mutation, upsert semantics | Consistency level governs read/write conditions; concurrent updates need handling | MatchedCount, CAS, or SQL-like multi-row isolation |
| **Cassandra logged BATCH** | Group of mutations with atomicity per Cassandra batch semantics | Not full isolation across multiple partitions | Multi-partition transactions preserving all business invariants |
| **Cassandra LWT/IF** | Conditional write within supported scope | Consensus-based compare-and-set; has overhead and serial consistency | General SQL transactions across multiple partitions |
| **Neo4j transaction** | Multiple Cypher operations within one transaction | Neo4j transaction/locking/constraints; conflicts can occur | Cross-engine transactions, non-repeating callbacks with side effects |

Do not treat this table as a specification replacing version-specific documentation. During implementation, verify driver/engine APIs and features of the managed tier in use. **Atomicity, isolation, and durability must be evaluated separately** alongside real scale and failure modes.

## 10. Is Spring @Transactional Enough to Turn Any Commands Into One Transaction?

In Spring, the **@Transactional** annotation declares a transaction boundary for a configured **transaction manager**. Its effectiveness depends on the datastore, client/session, and how calls pass through Spring proxies or the corresponding transaction mechanism.

Common mistake example:

~~~java
@org.springframework.transaction.annotation.Transactional
public void checkout(Order order) {
    mongoOrderRepository.save(order);
    redisTemplate.opsForValue().set(
        "order:" + order.id(), "CREATED");
}
~~~

**You cannot conclude** that the two operations above commit/roll back atomically merely because the method has @Transactional. A MongoDB transaction manager, if configured, manages MongoDB transactions; the Redis operation does not automatically join the same atomic commit. In Spring systems with multiple transaction managers, you must specify the manager and understand the limits of each resource.

Similarly, Spring Data Cassandra repositories, RedisTemplate, and Neo4j repositories **do not inherently share a global transaction**. Differences lie in the engines, wiring, and transaction enlistment mechanisms, not just annotation syntax.

For a single engine with transaction support, @Transactional can help propagate transaction context across repositories/templates, but you must verify the **transaction manager**, propagation, exception/rollback rules, same-bean self-invocation, reactive context if using reactive stacks, and that the data-access libraries enlist the resource properly.

## 11. When Two Databases Are Involved: There Is No Default Shared Rollback

Suppose a Java service saves an order in MongoDB, then deletes a Redis cache entry:

~~~text
Step 1: MongoDB commits new order       -> success
Step 2: Redis DEL cache key             -> timeout
~~~

There is no default multi-engine transaction to roll back MongoDB when Redis does not respond. If the cache is reconstructible data, a sensible strategy is **MongoDB as the primary data source**, scheduling invalidation/retry after commit; the read path must tolerate an un-updated cache or re-read the source when necessary.

If the second step is not a cache but a non-reconstructible business action, you must design a **multi-state workflow**, **outbox**, or **saga** with compensation steps and idempotency. Compensation does not mean absolute reversal of externally exposed effects (e.g., sent emails or third-party transactions).

### 11.1. Transactional Outbox: Binding Changes and Events in One Data Source

A common design:

1. Within a **MongoDB transaction**, write the order and an **outbox event** record in the same database.
2. After commit, a worker reads unsent outbox records and publishes them to a message broker.
3. Once the broker acknowledges, mark the event as sent or the process will retry.
4. Consumers process events by **eventId/idempotencyKey** to prevent double application.

~~~mermaid
flowchart LR
    API["Java API"] --> TX["Single-database transaction"]
    TX --> ORD["Order document"]
    TX --> OUT["Outbox event"]
    OUT --> W["Publisher worker"]
    W --> MQ["Message broker"]
    MQ --> C["Idempotent consumer"]
    C --> TARGET["Other data store / projection"]
~~~

Outbox closes the gap where **writing data succeeds but publishing the event is missed** by storing the event in the same source transaction. However, the publisher can still resend an event if it published before marking it sent; therefore consumers **must be idempotent**. This is not a distributed ACID transaction across the broker and target database.

### 11.2. Sagas and Compensation States

For processes spanning multiple services, state can be modeled as:

~~~text
REQUESTED -> RESERVED -> CONFIRMED
               |
               +-> FAILED -> COMPENSATING -> COMPENSATED
~~~

Each step has a local commit, storing an **operationId** and result; when a later step fails, compensation steps attempt to restore an acceptable business invariant. This process is not an unobservable rollback: intermediate states may already have been seen, and compensation operations themselves can fail and require retry/reconciliation.

## 12. Timeout at Commit Time: Indeterminate Outcome

A typical scenario:

~~~mermaid
sequenceDiagram
    participant A as Java Service
    participant D as Driver
    participant S as Database
    A->>D: Request commit
    D->>S: COMMIT
    S->>S: Commit succeeds
    S--xD: Response lost
    D-->>A: Timeout / unknown outcome
    Note over A,S: Cannot infer uncommitted merely because client missed ACK
~~~

If the service opens **a new transaction with a new ID** to redo the whole operation, it may execute the business action a second time. Better approaches:

- Use a stable **operationId** per request and apply appropriate uniqueness/deduplication at the primary data source.
- Follow the driver's official retry rules when a commit has an unknown outcome; do not layer uncontrolled retries across multiple tiers.
- Support **looking up business state by operationId** after a timeout to decide whether to return the result or proceed.
- Design **deadlines, backoff, max retries**, and separate transient errors from configuration errors and business conflicts.
- Record logs/tracing and metrics to track unknown commit outcomes, conflict counts, transaction aborts, lock hold times, and retried requests.

**Atomicity does not equal exactly-once.** A transaction guaranteeing atomicity inside an engine does not automatically ensure the HTTP client sends only once, a message is delivered only once, or a callback is never retried.

## 13. Picking the Minimal Tool That Satisfies the Invariant

| Need | Typically appropriate starting point | Why |
| --- | --- | --- |
| Deduct stock on one MongoDB document if sufficient | **updateOne with condition stock >= amount** | Single atomic command, lower overhead than a multi-document transaction |
| Write order and outbox record in the same MongoDB | **Multi-document transaction** | Both documents must commit or abort together |
| Set a Redis key only if absent | **SET with NX** | Single conditional command; no need for GET then SET |
| Update a Redis key if value unchanged | **WATCH + MULTI/EXEC** or appropriate atomic logic | Detects optimistic concurrency conflicts |
| Multiple Redis commands with possible runtime errors | **Redesign logic**, validate types, and consider Lua/Functions | MULTI/EXEC does not roll back succeeded commands |
| Cassandra single-row update when version matches | **LWT IF version = ?** | CAS in supported scope, accepting overhead |
| Cassandra multi-partition writes expecting ACID | **Revisit data model or workflow** | BATCH does not provide general SQL isolation |
| Neo4j creating nodes and relationships in one commit | **Managed transaction** | Multiple Cypher statements belong to one graph transaction |
| MongoDB + Redis or broker | **Outbox, idempotency, reconciliation** | No default cross-engine commit/rollback |

Do not assume bigger transactions are safer. Long transactions hold resources/locks longer, increase conflicts, reduce throughput, and complicate failovers. Identify the **invariants to protect**, group the minimal set of data that must commit together, and use the smallest mechanism meeting those exact guarantees.

## 14. Testing Transactions: Inject Faults at the Right Moments

| Case | Verification goal |
| --- | --- |
| Error before first command | No unintended changes |
| Error after command 1 before command 2 in non-transactional code | Prove partial state can exist |
| Error inside transaction before commit | Uncommitted changes do not become a successful transaction result |
| Two requests deducting stock concurrently | No oversell or lost update when condition/version is present |
| Two workers creating records with the same business ID | Constraints/conditional writes prevent duplicates |
| MongoDB write conflict / transaction retry | Callback does not emit non-idempotent side effects; deadline/retry limit enforced |
| Redis MULTI with one command hitting a runtime error | Confirm other commands may have executed; do not assume rollback |
| Redis WATCH conflict | EXEC does not apply queued commands; code handles conflict |
| Cassandra LWT condition not met | **wasApplied=false** handled properly, not treated as a timeout |
| Cassandra multi-partition BATCH | Do not assume multi-row transactional isolation |
| Neo4j failure on one statement in a transaction | When transaction aborts, no partial state appears as with independent auto-commits |
| Lost response after commit | Reconcile by operationId, do not execute the business logic a second time |
| MongoDB commit succeeds, event publish fails | Outbox worker can resend, consumer is idempotent |
| Failover or node crash | Persistence/replication guarantees measured against defined RPO/RTO |

Unit tests with mock repositories can verify call flows, but **do not prove** real atomicity, locking, write concern, or transaction isolation. Integration tests against real engines are needed, actively injecting faults and running concurrent tasks to verify invariants.

### A Simple Concurrency Test

Suppose 100 requests concurrently decrement a product with **stock = 10** by 1 unit each:

1. Initialize stock to 10.
2. Have 100 workers invoke the atomic conditional update simultaneously.
3. At most 10 operations are confirmed successful; final stock must never be negative.
4. For operations receiving timeouts, do not immediately count them as definite failures; reconcile by operationId or persisted writes.
5. Repeat under failover and high load; measure conflicts, retries, and p95/p99 latency.

This test helps verify that single-document write conditions are properly implemented. It **does not replace** tests for multi-record transfers or multi-system workflows.

## 15. Misconceptions to Avoid

**"Two statements are inside the same Java method, so they share a transaction."** False. Transactions must be opened/committed per engine and commands must participate in the right transaction context.

**"Pipelines make commands atomic."** False. Pipelines primarily optimize network round-trips, without creating rollback or isolation.

**"If one command in Redis MULTI/EXEC errors, the remaining commands undo."** False. Runtime errors do not roll back other successful commands in EXEC.

**"Cassandra BATCH acts like an RDBMS multi-row ACID transaction."** False. BATCH has its own atomicity semantics but does not provide multi-partition isolation equivalent to a general SQL transaction.

**"MongoDB has transactions, so unique constraints or balance checks aren't needed."** False. Transactions do not replace business invariants; update conditions, schemas/indexes, and conflict handling are still required.

**"Having @Transactional means MongoDB and Redis roll back together."** False. You must understand transaction managers and resources; there is no default shared commit mechanism.

**"Once committed successfully, a retried request is guaranteed not to cause duplicates."** False. You need operationId/deduplication and unknown-outcome checks.

**"Transactions should wrap as many services as possible."** No. A transaction typically covers only one supported engine or resource; holding transactions open across HTTP or message brokers degrades performance and does not create distributed ACID.

## 16. Practice Exercises

**Scenario 1 — MongoDB.** A service calls updateOne to debit account A, then updateOne to credit account B using the same MongoClient. The second command times out. Can you say both commands automatically roll back? If using withTransaction, what changes in how the session is passed and how retries are handled?

**Scenario 2 — Inventory.** Two workers both read stock=1, then both write stock=0. Both report a successful sale. Propose a single MongoDB operation to protect the non-negative stock invariant.

**Scenario 3 — Redis.** A MULTI/EXEC transaction contains DECRBY wallet:A and INCRBY wallet:B. wallet:A is a string that cannot be parsed as an integer, while wallet:B is valid. What can happen, and why is this not called an all-or-nothing rollback?

**Scenario 4 — WATCH.** Worker 1 WATCHes a key, reads the old version, and prepares an update. Worker 2 modifies the key before EXEC. How should Worker 1 handle the result?

**Scenario 5 — Cassandra.** A team wraps two UPDATEs on two different partitions in BEGIN LOGGED BATCH and claims the two accounts can never be observed in an intermediate state. Which part of that claim is not guaranteed by BATCH?

**Scenario 6 — LWT.** CQL UPDATE ... IF version=7 returns **wasApplied=false**. Is this a dropped-connection error? Can you increment the version to 8 and keep writing without re-reading?

**Scenario 7 — Neo4j.** A Java service executes two independent session.run calls: creating a Person, then creating a relationship. The second fails. How do you bind both operations in one transaction? Why is a unique constraint needed for Person.id?

**Scenario 8 — Spring.** A @Transactional method calls MongoRepository.save and StringRedisTemplate.opsForValue().set. Redis fails after MongoDB commits. Can you expect MongoDB to roll back automatically?

**Scenario 9 — Outbox.** A worker publishes an event successfully but crashes before marking the outbox record SENT. After restarting, the worker sends it again. What must the consumer guarantee?

**Scenario 10 — Commit timeout.** An order-creation transaction commits on the server, yet Java receives a timeout. The client resends the request with a new ID. What business errors can occur?

### Suggested Answers

1. Two independent commands do not roll back automatically. With a MongoDB transaction, you must pass one ClientSession to all operations in the transaction, handle commit/abort per API, handle write conflicts and unknown commit outcomes, and avoid placing external non-DB side effects inside callbacks that may retry.
2. Use **updateOne** with a filter matching both the product and **stock >= 1**, plus **inc("stock", -1)**; report success only if the write is acknowledged and matchedCount matches.
3. DECRBY may error due to wrong type, while INCRBY can still succeed in EXEC; Redis does not roll back executed commands because another command hit a runtime error.
4. A WATCH conflict causes EXEC not to apply the queued commands per semantics; the worker must re-read state and perform a bounded retry or return conflict, rather than treating it as updated.
5. BATCH does not provide SQL-style multi-partition isolation, automatic balance checks, or lost-update protection; a logged batch is not a general transfer transaction.
6. That is a condition mismatch, usually because state/version changed. Re-read and apply business decisions before retrying with fresh data.
7. Use the same Neo4j session with executeWrite/explicit transaction so all statements run on that transaction. Constraints prevent creating multiple nodes with the same business ID under concurrency.
8. No. @Transactional does not create an atomic commit across MongoDB and Redis by default. You need a primary data source, invalidation/retry, or an appropriate workflow.
9. The consumer must deduplicate/be idempotent by eventId or operationId, because an outbox publisher delivers at-least-once and can send duplicates.
10. Two orders or two side effects may be created. You need a fixed idempotencyKey, uniqueness, and outcome lookup before re-executing.

## Takeaway

**Running multiple commands together does not equal a guaranteed transaction.** First identify the invariants to preserve, the scope of resources that must commit together, and the types of conflicts to prevent. MongoDB supports multi-document transactions with sessions; Redis distinguishes pipelines, MULTI/EXEC, WATCH, and durability; Cassandra distinguishes BATCH from LWT; Neo4j has transactions for multiple graph operations. When behavior spans multiple data stores, use outbox/sagas, idempotency, and reconciliation instead of assuming a shared rollback. Transactions are truly reliable only when scoped at the right boundary, backed by a proper understanding of isolation/durability, and tested under contention, network faults, and commit timeouts.
