# Response Feedback: Matched, Modified, Acknowledged, or Durable

A Java application invokes a NoSQL update operation and receives a success response. **What does that "success" actually mean?** The server might have matched a document whose value was already unchanged, acknowledged the command without meeting the desired replication level, executed on one node not yet visible to other reads, or committed a transaction within the engine's guarantees. Equating all of these with "data is safely persisted" causes business bugs, duplicate records on retry, and misjudged recovery capabilities.

This lesson belongs to the **Read-Write Operations** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. We examine how Java applications interpret write outcomes in MongoDB (document), Redis (key-value), Apache Cassandra (wide-column), and Neo4j (graph), connecting them to indexes, consistency, transactions, scaling, and error handling.

After this lesson, you will be able to:

- Distinguish **matched target**, **modified data**, **acknowledged**, and **durable**.
- Interpret response values from the MongoDB Java Driver, Redis clients, Cassandra Java Driver, and Neo4j Java Driver accurately.
- Identify what **cannot be inferred** from a success reply, timeout, or single counter.
- Choose acknowledgment, replication, consistency, and transaction settings matched to business needs.
- Design retries, idempotency, reconciliation, and tests for indeterminate write outcomes.

## 1. Four Distinct Questions About the Same Write Operation

Suppose business logic wants to transition order **order-42** to **PAID**. Before returning HTTP 200, the service must understand four independent questions:

| Question | Meaning | Example outcome | What cannot be concluded |
| --- | --- | --- | --- |
| **Matched?** | Did the target condition select any data? | Found 1 document with **_id = order-42** | Does not prove data changed or was safely persisted |
| **Modified/changed?** | Did the operation alter reported data? | Status moved from **PENDING** to **PAID** | Does not prove replicas, disk, or subsequent reads see the value |
| **Acknowledged?** | Did the server or required number of nodes reply with a configured success criterion? | Primary accepted write; or required replicas confirmed | Not every ACK level equals durability or linearizability |
| **Durable?** | Does the write meet survival goals across configured failure modes? | Journal/commit log, AOF, sufficient replicas per policy | No absolute guarantee against every data loss, human error, or full-region outage |

The first two concepts concern **target selection and mutation effect**; the latter two concern **confirmation scope and data survival**. They are not four linear steps that every server sequentially reports. Some engines report matched/modified counts, some reply simply **OK**, and some cannot tell "how many modified" from ordinary write responses.

~~~mermaid
flowchart TB
    A["Java app sends write"] --> B["Engine checks conditions / locks"]
    B --> C["Mutates data or finds no matching target"]
    C --> D["Server responds per acknowledgment policy"]
    D --> E["Driver maps response to result / exception"]
    C -.-> F["Journal, commit log, AOF, or replicas depending on engine"]
    F -.-> G["Survival guarantee against defined failure modes"]
    E --> H["Service decides business response"]
    G -.-> H
~~~

The diagram highlights that driver responses and durability guarantees depend on **the database engine's specific policies**. A fast acknowledgment may be appropriate for a cache, whereas payments or accounting events typically require stronger confirmations and reconciliation.

## 2. Misleading Outcomes

A conditional update can land in multiple cases:

| Situation | Matched? | Changed? | Success response? | Business meaning |
| --- | --- | --- | --- | --- |
| Record exists, old value differs | Yes | Yes | Yes, if write acknowledged per policy | Can report update succeeded under chosen condition |
| Record exists, value already equals target | Yes | Possibly not | Yes | May be a valid **idempotent** no-op; does not mean "not found" |
| No matching record, upsert off | No | No | Yes | Request processed, zero records updated |
| No matching record, upsert on | No old record | May insert new record | Yes | Must distinguish upsert **insert** from **update** |
| No response due to timeout | Unknown | Unknown | App cannot confirm | Cannot assume server did not write |
| Engine succeeds under weak ACK level | Depends on op | Depends on op | Yes | Still must inspect persistence, replication, and failover policies |

**Command processed does not equal business goal achieved.** For example, a service wants to deduct stock from 3 to 2; "one record updated" does not prove stock remains non-negative if the update filter omitted **available >= 1** under concurrent requests.

## 3. MongoDB: `matchedCount`, `modifiedCount`, `upsertedId`, and `acknowledged`

The MongoDB Java Driver returns **UpdateResult** for **updateOne/updateMany** and **DeleteResult** for **deleteOne/deleteMany**. For acknowledged writes, `UpdateResult` provides:

| API | Meaning |
| --- | --- |
| **wasAcknowledged()** | Whether the write used write acknowledgment; not proof it reached all replicas |
| **getMatchedCount()** | Number of documents matching the update filter |
| **getModifiedCount()** | Number of documents the server reports as modified |
| **getUpsertedId()** | Identifier of newly inserted document via upsert, if any |
| **DeleteResult.getDeletedCount()** | Number of documents deleted according to command response |

With **WriteConcern.UNACKNOWLEDGED**, counts and result metadata may be unavailable; never call **getMatchedCount()** or **getModifiedCount()** expecting acknowledged semantics.

### 3.1. Java Driver Example: Updating Order by ID

Suppose collection **orders** holds a document with a BSON String **_id** and **status** field:

~~~json
{ "_id": "order-42", "status": "PENDING" }
~~~

Java code using the synchronous MongoDB Java Driver:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.set;

// orders is a MongoCollection<Document> obtained from a MongoClient
// scoped to the application lifecycle.
UpdateResult result = orders.updateOne(
    eq("_id", "order-42"),
    set("status", "PAID")
);

if (!result.wasAcknowledged()) {
    throw new IllegalStateException(
        "No acknowledgment from write concern");
}

if (result.getMatchedCount() == 0) {
    System.out.println("order-42 not found");
} else if (result.getModifiedCount() == 0) {
    System.out.println("Matched but no modification reported");
} else {
    System.out.println("Updated per server response");
}
~~~

If **status** was already **PAID**, the server can return **matchedCount = 1** and **modifiedCount = 0**. Writing the same value may be a valid success for "set status to PAID". However, if the intent is **transition strictly from PENDING to PAID**, put the prior-status condition into the filter to guard concurrency:

~~~java
import static com.mongodb.client.model.Filters.and;

UpdateResult transition = orders.updateOne(
    and(eq("_id", "order-42"), eq("status", "PENDING")),
    set("status", "PAID")
);

if (transition.wasAcknowledged()
        && transition.getMatchedCount() == 1) {
    System.out.println("State transition condition matched");
}
~~~

**matchedCount = 0** in the second snippet has two possible causes: the order does not exist, or it exists but its status is no longer **PENDING**. To distinguish **404 Not Found** from **409 Conflict**, the application can run an additional read; remember data can keep changing between operations, so design concurrency/transactions for strict invariants.

### 3.2. Upsert: `matched = 0` Does Not Mean Nothing Was Written

~~~java
import com.mongodb.client.model.UpdateOptions;
import com.mongodb.client.result.UpdateResult;

UpdateResult result = orders.updateOne(
    eq("_id", "order-100"),
    set("status", "PENDING"),
    new UpdateOptions().upsert(true)
);

if (result.wasAcknowledged()) {
    if (result.getUpsertedId() != null) {
        System.out.println("Inserted via upsert");
    } else {
        System.out.println(
            "Existing document: matched=" + result.getMatchedCount()
                + ", modified=" + result.getModifiedCount()
        );
    }
}
~~~

When upsert actually inserts a document, **getMatchedCount()** is typically 0 and **getUpsertedId()** holds the inserted ID. Do not rely solely on `modifiedCount` to separate insert from update. For **replaceOne** and bulk operations, inspect the corresponding result types rather than assuming uniform counters across all APIs.

### 3.3. Write Concern: At What Level Is It "Acknowledged"?

MongoDB offers **write concern** settings such as:

| Write concern | Basic interpretation | Notes |
| --- | --- | --- |
| **w: 0** | Does not request standard server write acknowledgment | App gets no reliable counts; write errors may not surface identically |
| **w: 1** | Waits for acknowledgment from primary per write concern | Does not prove replicas received it; un-majority-replicated writes can roll back on failover |
| **w: majority** | Waits for acknowledgment from a majority of data-bearing voting members per MongoDB rules | Strengthens guarantees across supported failovers; still requires verifying journaling, topology, and failure modes |
| **j: true** | Requests journal acknowledgment per configured semantics and write concern | Journaling does not replace backups, replication, or disaster recovery |

Example configuring higher guarantees on a collection:

~~~java
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

MongoCollection<Document> importantOrders =
    orders.withWriteConcern(
        WriteConcern.MAJORITY.withJournal(true)
    );
~~~

This is an illustrative choice for replica sets/clusters supporting the requested level; a deployment unable to satisfy the node count or journal requirement can error or time out. Inspect **writeConcernError**, driver exceptions, versions, and real configuration. **Write concern controls when the server reports a write succeeded**, and does not replace **read concern**, transaction boundaries, or backup recovery.

**Note:** MongoDB durability semantics depend in detail on version, topology, and journaling settings. Never oversimplify **w: majority** as "permanently flushed to every disk". Verify exact guarantees against journal/majority configuration and run failover tests aligned with your RPO.

## 4. Redis: OK, Affected Counts, Replication, and Persistence

Redis provides diverse commands, each returning its own result format. There is no universal **matchedCount/modifiedCount** across Redis operations.

| Command or Result | Feedback provided | Pitfalls |
| --- | --- | --- |
| **SET key value** | Success response, typically **OK** in default mode | Does not tell whether the new value differed from the old value |
| **SET ... NX** | Sets only if key absent; response distinguishes success vs. not applied | Not executing because key exists differs from connection failure |
| **DEL key** | Number of keys actually deleted | 0 could mean key never existed or TTL already expired |
| **EXISTS key** | Whether key exists at check time | Check-then-write is two commands; race condition unless atomic |
| **HSET key field value** | Count of **newly added** fields | 0 does not prove value was unchanged; may have updated an existing field |
| **INCR key** | Counter's new value after operation | Retrying after lost response can increment twice |

### 4.1. Java Lettuce: Success Reply Differs from Content Change

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

RedisClient client = RedisClient.create("redis://localhost:6379");
try (StatefulRedisConnection<String, String> conn =
         client.connect()) {
    RedisCommands<String, String> commands = conn.sync();

    String setReply = commands.set("order:42:status", "PAID");
    System.out.println(setReply); // Typically OK.

    Long deleted = commands.del("order:42:status");
    System.out.println(deleted); // 1 if key deleted, 0 otherwise.
} finally {
    client.shutdown();
}
~~~

This is a short standalone example; long-running services should reuse `RedisClient` and manage connections cleanly. **SET returning OK** means Redis accepted and executed the command under its active reply mechanism—it does not reveal whether the prior value differed, nor guarantee fsync or replica persistence.

If business logic requires **create only if absent**, use an atomic **NX** operation:

~~~java
Boolean inserted =
    commands.setnx("order:42:processing", "request-123");

if (Boolean.TRUE.equals(inserted)) {
    System.out.println("Created new key");
} else {
    System.out.println("Key already exists");
}
~~~

This assumes **commands** operates on an open connection. In real apps, attach a TTL for temporary locks and control deletion/updates under competing workers. **SETNX** alone does not create end-to-end exactly-once semantics across multiple systems.

### 4.2. Memory Writes, Replicas, and Disk Are Separate Layers

Redis typically processes commands in memory, while durability depends on **RDB snapshots**, **AOF**, replication, and failover setup. These mechanisms answer different questions:

- **RDB** writes snapshots on schedule/conditions; changes since the latest snapshot can be lost on crash.
- **AOF** appends operations per append/fsync policy; write-loss exposure depends on settings like `appendfsync` and infrastructure health.
- **Replication** streams state from primary to replicas; standard replication does not turn every command into a synchronous multi-node durable commit.
- **WAIT** waits for a number of replicas to acknowledge receiving prior write commands on the connection per command semantics; it returns **replica count acknowledged**, not proof replicas fsynced or that failovers never lose writes.
- **WAITAOF**, on supported Redis versions, waits for local and replica AOF/fsync conditions per parameters; verify version, AOF config, and return values. It still does not replace backups or survive every outage.

Examples of interpreting responses:

| Response | What can be concluded | What cannot be assumed |
| --- | --- | --- |
| **SET → OK** | Command executed and returned success on connected server | Replicas received it, AOF fsynced, write cannot be lost |
| **WAIT 1 ... → 1** | 1 replica satisfied the command's replication wait | Write is fsynced on replica disk or guaranteed to survive every failover |
| **DEL → 0** | Command deleted zero keys at execution time | Write error occurred, or key never existed |
| **INCR → 7** | Server reported counter value after command | Retrying INCR after timeout will still yield 7 |

For rebuildable caches, weaker acknowledgment is often appropriate. For sessions, quotas, or critical business state, explicitly define acceptable data loss and whether Redis is an **authoritative source** or merely a projection/cache.

## 5. Cassandra: Normal Writes Do Not Return `matchedCount`

Cassandra organizes data by partition keys and clustering columns. For normal **INSERT** or **UPDATE** statements, a successful CQL write **does not return matched or modified row counts** like MongoDB. Most writes have **upsert semantics**: `UPDATE` by primary key can create data at an unused key.

### 5.1. Keyed Writes with Consistency Level

Example table:

~~~sql
CREATE TABLE shop.order_state (
    order_id uuid PRIMARY KEY,
    status text
);
~~~

Java application using the Apache Cassandra Java Driver:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import java.util.UUID;

// session is a shared CqlSession connected to the cluster.
UUID orderId = UUID.fromString(
    "6f9f2d4e-94d3-47bd-94a4-55853e534d35");

SimpleStatement statement = SimpleStatement.builder(
        "UPDATE shop.order_state SET status = ? "
            + "WHERE order_id = ?")
    .addPositionalValues("PAID", orderId)
    .setConsistencyLevel(DefaultConsistencyLevel.QUORUM)
    .build();

session.execute(statement);
// No MongoDB-style matchedCount or modifiedCount.
~~~

Succeeding at **QUORUM** means the write satisfied response thresholds across the required replicas for that consistency level. It **does not prove** the row existed prior to UPDATE, that the prior value differed from **PAID**, or that queries in every region immediately observe the same result.

Cassandra write outcomes also depend on replication factor, topology, node health, and table/commit-log durability settings. Cassandra writes to memtable and commit log per configuration; acknowledgment at **ONE**, **QUORUM**, **LOCAL_QUORUM**, or **ALL** cannot be interpreted independently of replication factor and commit-log flush/sync policies when evaluating data loss.

### 5.2. When Condition Checks Are Needed: Conditional Write / LWT

Cassandra provides **Lightweight Transactions (LWT)** for conditional writes, such as transitioning strictly from **PENDING** to **PAID**:

~~~java
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

PreparedStatement conditional = session.prepare(
    "UPDATE shop.order_state SET status = ? "
        + "WHERE order_id = ? IF status = ?"
);

ResultSet result = session.execute(
    conditional.bind("PAID", orderId, "PENDING")
);

if (result.wasApplied()) {
    System.out.println("Condition applied");
} else {
    System.out.println("Condition not applied");
}
~~~

**wasApplied()** reports the conditional check outcome—not "modified row count" or "durable on every node". When not applied, decide whether it was a version conflict, prior transition, or missing key; you can read current values returned in the LWT result or perform follow-up reads per API and needs.

LWT carries higher consensus cost than ordinary writes and requires appropriate serial consistency; never enable it on every write just to get a boolean flag. For **first-time insertion**, use **INSERT ... IF NOT EXISTS**; define the primary key and handle retries with the same stable ID.

### 5.3. Read-After-Write and Consistency Levels

Cassandra lets you configure consistency per operation. With replication factor **RF**, quorum reads and quorum writes can overlap replicas when the threshold condition (**R + W > RF**) holds in the applicable topology. However, that formula does not replace verifying topology, concurrent updates, repairs, and exact consistency semantics. Never assume writing at QUORUM and reading at ONE from any node always returns the latest data.

## 6. Neo4j: Query Summary Reflects Operations, Commit Reflects Transaction

The Neo4j Java Driver exposes **ResultSummary** and **SummaryCounters** for Cypher execution. Counters cover created/deleted nodes and relationships, properties set, labels added, and an update indicator.

| Field | Interpretation | What must not be assumed |
| --- | --- | --- |
| **nodesCreated()** | Nodes created by the query | Total nodes matched by MATCH |
| **relationshipsCreated()** | Relationships created | Total relationships queried or other mutations |
| **propertiesSet()** | Number of property-set operations reported | Every property actually changed from its prior value |
| **containsUpdates()** | Whether the query performed tracked updates | Data is durable on every replica or readable elsewhere |
| **Transaction committed** | Transaction committed by Neo4j per deployment semantics | No need to consider backups, replication, replica reads, or wide outages |

### 6.1. Java Driver: Reading Counters After Transaction

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.Values;
import org.neo4j.driver.summary.SummaryCounters;

// neo4jDriver is created and managed at the application level.
try (Session session = neo4jDriver.session()) {
    SummaryCounters counters = session.executeWrite(tx ->
        tx.run(
            "MERGE (o:Order {id: $id}) "
                + "SET o.status = $status",
            Values.parameters(
                "id", "order-42",
                "status", "PAID"
            )
        ).consume().counters()
    );

    System.out.println(
        "nodesCreated = " + counters.nodesCreated());
    System.out.println(
        "propertiesSet = " + counters.propertiesSet());
}
~~~

In **executeWrite**, the callback runs inside a managed transaction; `executeWrite` returns only after the API executes/commits the transaction. If commit fails, you may get an exception or driver retry; counters inspected inside the callback **are not final** until commit completes.

**MERGE** can match an existing node or create a new one; **nodesCreated = 0** does not mean no matching node existed. **propertiesSet** counts property assignments executed by the query, not domain-level diffs proving values changed. If business logic must distinguish "already existed" from "newly created", design the Cypher `RETURN` clause explicitly and enforce uniqueness constraints on **Order.id**.

### 6.2. Counting Matched Nodes Must Be Queried Explicitly

~~~cypher
MATCH (o:Order {id: $id})
SET o.status = $status
RETURN count(o) AS matched;
~~~

This query returns **matched** counting nodes matched by `MATCH` within the query scope. With a uniqueness constraint on **Order.id**, expected values are `0` or `1`. This is business data requested via **RETURN**, distinct from **SummaryCounters.propertiesSet()**.

Neo4j supports graph transactions, yet applications still must evaluate data placement, cluster configuration, routing, and read policies for post-commit visibility. If a transaction callback performs external side effects like sending email or publishing messages, driver retries can execute them multiple times; move external effects post-commit or use outbox/idempotency patterns.

## 7. Comparing All Four Stores: Ask Only What Each API Truly Reports

| Store | Typical write result | Reports matched/modified? | Durability-related mechanisms | What to control in Java |
| --- | --- | --- | --- | --- |
| **MongoDB** | UpdateResult/DeleteResult, exceptions, write concern | Matched/modified counts for acknowledged updates | Write concern, majority, journal, replication/backups | Check `wasAcknowledged`, counts, `upsertedId`, and writeConcernErrors; select read/write concern |
| **Redis** | OK, key/field counts, command-specific values | No unified standard; each command has own semantics | RDB/AOF, replication, WAIT/WAITAOF where supported | Distinguish OK from mutation, use NX/XX as needed, handle retries on non-idempotent commands |
| **Cassandra** | Success per consistency level or exception | Normal writes no; LWT provides `wasApplied` | Replication, consistency, commit log/flush, repair/backups | Choose CL, understand upsert and LWT, never treat `execute` as `modifiedCount` |
| **Neo4j** | Transaction success, ResultSummary/SummaryCounters | Counters for ops; `MATCH` needs `RETURN` to count | Transaction log, commit/cluster/backups per config | Complete transaction and consume result; separate counters from matched nodes and commit state |

A **driver response** provides input for service decisions, not a complete business contract by itself. For instance:

- HTTP **201 Created** should correspond to confirmed new creation; an **upsert** hitting an existing record is not automatically "created".
- HTTP **200 OK/204 No Content** can suit idempotent state-setting operations if the API contract accepts "already in desired state".
- HTTP **202 Accepted** means the request was accepted for further processing, not that async work finished or became durable. When queuing, verify queue persistence guarantees.
- HTTP **409 Conflict** fits when CAS or conditional writes fail preconditions; identify the cause and competing data.
- HTTP **5xx/timeout** indicates the request did not finish cleanly from the client's perspective; database writes may already have occurred.

## 8. Acknowledgment, Durability, and Visibility Are Three Different Lenses

Suppose a Java request receives an ACK from the database. Another service immediately reads by ID and gets the old value. This can happen if it reads from a lagging replica, hits a stale cache, or uses read/write consistency levels that do not guarantee read-after-write in that path.

| Property | Question to ask |
| --- | --- |
| **Acknowledgment** | How many nodes/criteria confirmed the command? |
| **Durability** | Across which crash types, node losses, or region outages will data survive? Were journal/fsync/backups configured as required? |
| **Visibility** | Which reads, in which regions/nodes, and after how long will see the result? |
| **Atomicity** | If multiple changes belong to one business unit, can partial state become visible? |
| **Idempotency** | Does resending the same request create extra side effects? |

**Reading back right after writing** is not a complete durability test. Observing the new value proves one read path saw it at check time; it does not prove data survives power loss or cluster failure. Conversely, a durable write confirmation does not guarantee cached read paths reflect it immediately.

### Transactions and Multiple Datastores

An engine's transaction applies within its specific boundary. Using MongoDB, Redis, Cassandra, and Neo4j in one Java service **does not automatically create an atomic transaction across all four stores**.

For example, the service writes an order to MongoDB and then updates a Redis cache. MongoDB returns ACK, Redis times out. If MongoDB is authoritative and Redis is only a cache, policy may allow completing the business action and scheduling cache invalidation/rebuild. For payment data, stricter idempotency and reconciliation are required. Never treat Spring's **@Transactional** as a promise of cross-engine commit without an appropriate distributed transaction mechanism.

## 9. Write Timeouts: The Effect May Have Happened Without Client Knowledge

Simple sequence:

~~~mermaid
sequenceDiagram
    participant A as Java Service
    participant D as DB Driver
    participant S as DB Server
    A->>D: Write order-42
    D->>S: Send command
    S->>S: Execute write
    S--xD: Response lost / timeout
    D-->>A: Exception / indeterminate result
    Note over A,S: Server may have written even without Java receiving ACK
~~~

If the operation is **INCR**, inserting an event with a fresh ID each time, or sending a notification, blind retries can apply the effect twice. For **setting status by fixed ID**, safe retries are easier to design, though concurrency conditions and engine semantics still matter.

### 9.1. Classifying Operations by Retry Safety

| Write type | Example | Timeout handling approach |
| --- | --- | --- |
| **Key-and-value idempotent** | Set **status = PAID** for same `orderId` with proper conditions | Bounded retry or read/reconcile, avoiding overwriting newer state |
| **Create-if-absent** | Redis **SET NX**, Cassandra **IF NOT EXISTS**, MongoDB insert with unique ID | Resend with same ID/operation key; treat matching conflict as signal to check prior result |
| **Non-idempotent** | Redis **INCR**, appending events with newly generated IDs, unkeyed balance deductions | Never retry blindly; use `operationId`, deduplication, transaction/outbox if needed |
| **Multi-operation transaction** | Mutating multiple documents/relationships | Follow driver/engine retry and commit rules; guard external effects |

Drivers may automatically retry certain operations depending on error type and settings. Do not layer Spring/application retries on top without understanding driver retries; stacked retries multiply execution attempts and inflate latency. Enforce an **overall deadline**, backoff, bounded attempts, and observable attempt counts.

### 9.2. Persisting `operationId` and Business Outcomes

For payment-creation endpoints, a design may require clients to send a stable **idempotencyKey**. The server stores the operation outcome under that key using the primary datastore's atomicity/uniqueness mechanisms. On repeated requests, the server returns the stored result or indicates processing is in progress.

An idempotency key **does not solve concurrent writes by itself** if two requests both see "key absent" and proceed to execute. Engine-level unique constraints or conditional writes, plus error handling and recovery logic for lost responses, are required.

## 10. Application Response State Model

Instead of returning an uninformative **boolean success**, services can expose explicit outcomes:

~~~java
public enum WriteOutcome {
    CREATED,
    UPDATED,
    ALREADY_IN_TARGET_STATE,
    NOT_FOUND,
    PRECONDITION_FAILED,
    UNKNOWN_AFTER_TIMEOUT
}
~~~

This enum illustrates **business semantics**, rather than mapping 1-to-1 to counters across all NoSQL engines. The adapter or application service combines engine feedback, initial preconditions, transactions, and readback/reconciliation to produce reliable outcomes.

For example, MongoDB **matched = 1, modified = 0** can map to **ALREADY_IN_TARGET_STATE** when setting a single field to its target value; however, if the command has multiple updates, identical values, or complex concurrent conditions, you cannot always infer that without verifying state.

With ordinary Cassandra UPDATEs, a successful ACK cannot distinguish **UPDATED** from **CREATED** due to upsert semantics. If the API needs that distinction, design schema and conditional writes accordingly. In Neo4j, a **MERGE** may reuse an existing node or create one; reporting **CREATED** requires checking query outputs and constraints inside the transaction.

## 11. Choosing Acknowledgment Levels by Data Criticality

| Data category | Typical goal | Design considerations |
| --- | --- | --- |
| **Rebuildable cache** | Low latency, tolerates occasional key loss | Redis SET/TTL, eviction, warm-up, cache-miss behavior |
| **Sessions or revocable tokens** | Must not be reused after revocation; consistent access | TTL/expiration, read-path consistency, replication, permission checks on cache error |
| **Core business data** | Zero confirmed-write loss beyond acceptable RPO | Write concern/consistency, transactions, backups, failover drills |
| **Business once-only events** | No dropped/duplicated effects despite duplicate delivery | Immutable IDs, idempotency, deduplication, outbox, replay/reconciliation |
| **Financial or audit-regulated data** | High state provability and recovery | Strongest engine ack, immutable audit/events, reconciliation, RPO/RTO, chaos testing |

Never pick guarantees solely from the label "NoSQL" or driver defaults. In MongoDB examine **write concern**; in Redis examine **persistence and replication**; in Cassandra examine **consistency level alongside replication/commit log**; in Neo4j examine **transaction commit, topology, and replication**. Define tolerated failure classes, benchmark latency/throughput, and verify with recovery drills.

## 12. Testing Write Feedback and Failures

Test suites must exercise both Java logic and real engines:

| Case | What to prove |
| --- | --- |
| Write new value to existing record | Response classified accurately; stored data matches |
| Rewrite identical prior value | `modified=0` is not misread as error or not-found |
| Unmatched filter | Never reports business success when intended effect did not occur |
| Upsert | Separates newly inserted records from updated existing records |
| Failed Cassandra conditional write | **wasApplied=false** handled as unmet precondition, not timeout |
| Redis SET NX when key exists | Does not report "created" when key was not set |
| Neo4j MERGE on existing node | Does not treat `nodesCreated=0` as object missing |
| Timeout after server wrote | Retries produce zero duplicate business effects; reconciliation works |
| Failover and replica loss | Data survives/is visible as required; RPO/RTO measured |
| Concurrent writes | No lost updates or violated business invariants |

### MongoDB Scenario Walkthrough

With collection **orders** and a fixed **_id**:

1. Insert document with status **PENDING**.
2. **updateOne** to **PAID**; expect `matched = 1`, `modified = 1` on clean data.
3. Repeat the same update; expect `matched = 1`, `modified = 0` since value already matches.
4. Change ID to non-existent with upsert disabled; expect `matched = 0`.
5. Enable upsert for a new ID; verify **upsertedId** and created document.
6. Inject network failure between write and response in a test environment; never assume the command failed to execute solely because the driver timed out.

These checks verify result semantics, not durability. Testing durability requires simulating in-scope crashes, inspecting replicas, journals/commit logs/AOF, and verifying recovery.

## 13. Scenario Exercises

**Question 1 — MongoDB.** An update returns **matchedCount = 1**, **modifiedCount = 0**, **wasAcknowledged = true**. The API returns 404 "not found". Where is this reasoning wrong?

**Question 2 — Upsert.** A MongoDB `updateOne` with **upsert = true** returns **matchedCount = 0** and a non-null **upsertedId**. Did it "write nothing"?

**Question 3 — Redis.** Java calls `SET` to change a key to **PAID** and receives **OK**. Can you state for sure that data fsynced on two replicas and will survive a full-region outage?

**Question 4 — HSET.** Redis `HSET` updates an existing field to a different value, yet returns **0** newly added fields. Did the server skip modifying the field?

**Question 5 — Cassandra.** A normal CQL UPDATE succeeds at `QUORUM`. The application wants to know whether the row previously existed. Can it read that from `matchedCount`? When should LWT be considered?

**Question 6 — Neo4j.** `MERGE` on a node returns **nodesCreated = 0** and the transaction commits. Can you conclude the node does not exist?

**Question 7 — Timeout.** A client invokes Redis `INCR`; the server increments, yet the response is lost. What can retrying `INCR` once cause?

**Question 8 — Read-after-write.** A MongoDB write received majority acknowledgment, yet another API reads stale data from a Redis cache. Is the bug in MongoDB durability or in visibility/caching?

**Question 9 — HTTP.** An endpoint receives a request, pushes it onto a queue for later processing, and immediately returns **202**. Can you claim the order has already been written to MongoDB?

**Question 10 — SLO.** A team promises "zero loss of any write returning 200" while testing only HTTP responses. Which configurations and tests must be added?

### Suggested Answers

1. **matched = 1** already proves a matching document existed during that update. `modified = 0` commonly happens when setting an identical value; 404 misrepresents the outcome. Define API semantics per business rules.
2. No. **upsertedId** shows a new document was inserted; `matchedCount` counts existing documents matching the filter, not inserts.
3. No. `OK` does not by itself guarantee replication/fsync. Verify AOF/RDB settings, `WAIT`/`WAITAOF` if used, deployment topology, and failure drills.
4. No. `HSET` returns the count of newly added fields, so updating an existing field still returns 0.
5. Normal CQL UPDATEs have no standard `matchedCount`; use LWT **IF EXISTS** or a status condition only when atomic verification is truly needed and overhead is acceptable.
6. No. The node may have already existed and `MERGE` matched it; **nodesCreated** counts only newly created nodes.
7. The counter can increment twice. Use `operationId`/idempotency or an appropriate tracking and reconciliation mechanism.
8. That is a read-path, cache invalidation, and visibility issue; you cannot conclude MongoDB lacks durability from stale cache reads.
9. No. `202` normally means only that the request was accepted for asynchronous handling; inspect queue persistence and worker/database state.
10. Define covered failure modes, configure appropriate write concern/consistency and persistence, and test failovers, backup restores, post-commit timeouts, retry/idempotency, and outcome reconciliation.

## Key Takeaways

**Matched**, **modified**, **acknowledged**, and **durable** answer distinct questions. MongoDB exposes `matchedCount`/`modifiedCount` and write concern; Redis exposes command-specific responses alongside AOF/RDB/replication; Cassandra confirms normal writes by consistency level and uses LWT for conditions; Neo4j exposes operation counters and transaction commits. Whenever Java receives a timeout or a success response, interpret the engine's exact semantics, transaction boundaries, read-path visibility, and tolerated failure modes before reporting business outcomes.
