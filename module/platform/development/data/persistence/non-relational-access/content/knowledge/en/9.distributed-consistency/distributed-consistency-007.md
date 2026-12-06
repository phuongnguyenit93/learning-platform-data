# Consistency by Key, Session, or Transaction Scope

## 1. The Real Question Behind “Immediate Read-After-Write”

Suppose a Java application sends a command to change order `O-42` from `PENDING` to `PAID`. The database returns success. Immediately afterward, the UI reloads the order and still sees `PENDING`.

Several causes are possible:

- The write was acknowledged by **one node**, while the read was served by a **lagging replica**.
- The application reads from a Redis cache or a Cassandra/Neo4j read model updated **asynchronously**.
- The client opens a new request without carrying **information about the just-written version**.
- The write updates one document/key, whereas the screen combines data from **multiple objects or multiple systems**.
- The connection timed out: the client **is unsure** whether the command was applied.

Thus, saying “the system is consistent” is insufficient for design. You must ask specifically: **which value, on which key, for whom to read, at what time, and under which transaction boundary?**

In the **Distributed Consistency** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, this lesson focuses on three scopes:

1. **By key or record:** how is a change to a single key/document/aggregate observed?
2. **By session:** is a caller guaranteed to see its own read/write progress across multiple operations?
3. **By transaction scope:** when multiple records must change together, which states can be observed before and after commit?

We compare how Java applications work with **MongoDB (document), Redis (key–value), Cassandra (wide-column), and Neo4j (graph)**, considering drivers, read/write operations, transactions, indexes, synchronization, and error handling. Concrete guarantees always depend on **product version, topology, and actual configuration**.

## 2. Distinguishing Consistency Scope from Consistency Level

**Scope** answers “which dataset/operations does the guarantee cover?”. **Level** answers “how can parties observe the order and timing of updates?”. These two axes must not be conflated.

| Scope | Unit Involved | Example Question | What Is Not Automatically Guaranteed |
|---|---|---|---|
| **Key / document / row** | One key or one record as defined by the database | Is changing `O-42`'s version atomic? | Two keys changing together, or reads from another replica always being fresh |
| **Partition / aggregate** | Data sharing a partition key scope or business invariant | Do one customer's changes share the same boundary? | Every Cassandra partition or every aggregate automatically forming a transaction |
| **Session** | Causally linked sequence of operations for one client | After I write version 8, could I read version 7 again? | Other users or context-less requests automatically seeing version 8 |
| **Transaction** | Group of operations accepted by the database inside one transaction | Money transfer: do debiting A and crediting B appear together? | Writes across two independent databases committing atomically together |
| **Multiple services / read models** | Source MongoDB, Redis cache, Cassandra timeline, Neo4j graph | Once an order is PAID, have all screens updated? | ACID transactions across multiple systems just because they pass through one Java service |

In practice, **business boundaries and storage boundaries can differ**. An `Order` aggregate may live inside one MongoDB document or span multiple documents. A Redis key may hold the whole order JSON, yet syncing that key with an order table in another system remains a separate problem.

### 2.1. One Write, Three Observation Patterns

~~~mermaid
sequenceDiagram
    participant C as Java Client
    participant P as Primary / source
    participant R as Replica
    participant V as Read Model
    C->>P: Write O-42, version=8
    P-->>C: Write acknowledged
    Note over P,R: Replica may not have version 8 yet
    Note over P,V: Projection may still be processing event
    C->>R: Read O-42
    R-->>C: version=7 (if read level allows)
    C->>V: Read O-42
    V-->>C: version=7 (projection lag)
    C->>P: Read source per suitable guarantee
    P-->>C: version=8
~~~

The diagram illustrates **a deployment that permits replica/read-model lag**. It does not assert that every read mode or every system returns stale versions. Check the configured read preference, read concern, consistency level, or bookmark.

## 3. Common Consistency Models

### 3.1. Linearizability: Observed as an Instantaneous Point in Time

For data objects within the guaranteed scope, a **linearizable** history behaves as if operations occurred atomically in a single total order **respecting real-time order**: if A completes before B begins, B cannot be ordered before A in that history.

This is stronger than “each command updating a value is atomic”. An `INCR` command can be atomic on the server, yet if reads hit an asynchronous replica or acknowledged writes are lost after failover, end-to-end linearizability for the API cannot be inferred.

Linearizability is typically discussed **per object/key**; per-key linearizability does not by itself solve an invariant requiring **multiple keys to change together**.

### 3.2. Sequential Consistency: Shared Order, Not Necessarily Real-Time

Operations are observed in a common order compatible with **each client's program order**, without necessarily preserving full real-time order across clients. Do not confuse this model with serializable transactions: one describes operation behavior, while the other describes equivalence to a serial execution schedule of **transactions**.

### 3.3. Causal Consistency: Preserving Cause-and-Effect Relationships

If action B occurs **because action A was observed**, the system must preserve that dependency order. **Causally unrelated** actions may be observed in different orders. For example, a user posts a reply comment to an article: observers should not see the dependent reply before seeing the corresponding article under causal policy.

Causal metadata can be carried via **session tokens, logical timestamps, bookmarks, operation times, or versions**, depending on technology. Some drivers support it natively; others require application-managed context.

### 3.4. Eventual Consistency: Converges Once Updates Stop

When no new writes arrive and required operational conditions recover, replicas/projections can eventually converge to consistent data. **Eventual** does not imply “at most 100 ms lag” or “immediate re-read will see it”. Obtaining specific time bounds requires **synchronization lag SLOs**, measurement mechanisms, and breach handling.

### 3.5. Session Guarantees: Promises for a Sequence of Operations

Commonly described guarantees include:

| Guarantee | Meaning for an Operation Session | Example |
|---|---|---|
| **Read-your-writes (RYW)** | After a successful write, subsequent reads within the guaranteed scope do not miss the session's own write | Just set `status=PAID`; reloading does not show `PENDING` |
| **Monotonic reads** | A session does not observe an older state after observing a newer one | Already saw version 8; next read does not revert to 7 |
| **Monotonic writes** | Writes from the same session are applied in the required causal/program order | Changing `PENDING→PAID` then `PAID→SHIPPED` is not reversed |
| **Writes-follow-reads** | A write after a read is ordered after the data the session observed | A decision made based on version 8 is not applied as if version 8 had never been seen |

These guarantees **do not emerge automatically simply because two HTTP requests share a login cookie**. You need appropriate read routing, tokens/bookmarks, sync policies, and support from the underlying storage/driver.

## 4. By Key: Atomicity, Ordering, and Versioning

### 4.1. A Key Is a Common Boundary, Though Not the Only One

For a counter stored as a Redis String, `INCR` on one key is atomic per server semantics. In MongoDB, updating a single document using `$inc`, `$set`, or conditional filters is atomic within that document. In Cassandra, operations exist at row/partition scope along with LWT for specific conditions. In Neo4j, the boundary is usually a **transaction over nodes/relationships**; do not force a “single key” concept onto every graph update.

Crucial limit: an **atomic write** is not equivalent to **read-your-writes across all replicas**, much less “every user immediately sees the exact same version”.

### 4.2. Lost Update Case: Why Versions Matter

Two clients read the same order status at version 7 and both edit it:

~~~text
T0: Order O-42 = {status: PENDING, version: 7}
T1: Client A reads version 7
T2: Client B reads version 7
T3: Client A updates PAID and increments version to 8
T4: Client B tries to write CANCELLED based on version 7
~~~

If B writes unconditionally, it can overwrite A's decision. Use **compare-and-set (CAS)** or a **conditional update**:

~~~text
update where id = O-42 AND version = 7
set status = CANCELLED, version = 8
~~~

B's command is rejected once A increments the version. This controls **write contention on the object**; it does not automatically ensure reads from another replica will see version 8.

### 4.3. One Object's Version Is Not a System-Wide Clock

`orderVersion = 8` is ordered only relative to other versions of **the same order**, provided every write path increments the version properly. You cannot directly compare `order O-42 version 8` with `order O-43 version 12` to tell which happened later in real time.

Similarly, application-assigned timestamps can suffer clock skew. To establish causal boundaries or general ordering, use well-defined mechanisms: log offsets, database operation times, transaction IDs, bookmarks, or corresponding synchronization protocols.

## 5. By Session: Preserving User Progress Across Nodes

A “session” in this lesson is a **related sequence of operations needing preserved observation progress**, not necessarily an HTTP session or TCP connection. MongoDB sessions, Neo4j sessions, and custom HTTP API tokens **are not automatically equivalent**.

### 5.1. Why Does the Same User Still Read a Stale Version?

~~~mermaid
flowchart LR
    A["POST /orders/O-42/pay"] --> W["Order Service: commit v8"]
    W --> C["Response: status=PAID, version=8"]
    C --> D["GET /orders/O-42 in new request"]
    D --> P["Read router"]
    P --> R[("Read replica v7")]
    R --> U["UI displays PENDING"]
~~~

If GET carries no information about the just-written version, the router may pick a read source that fails RYW. Possible designs include:

1. **Return the written state** in the POST response and update the UI immediately from it.
2. Read the **authoritative source** with a compatible read policy whenever the user needs the latest state.
3. Pass `minVersion=8` to the read API, returning from the read model only if that version **has been applied**; otherwise wait with a timeout or fall back.
4. When storage supports **causal sessions/bookmarks**, maintain and pass context using the driver's official mechanism.

These options are not identical. Returning the value from POST gives immediate UX yet **does not prove** subsequent GETs see v8. Falling back to the source improves accuracy at higher source load and latency.

### 5.2. `minVersion` Must Be Scoped Properly

An API can specify:

~~~http
POST /orders/O-42/pay

200 OK
{
  "orderId": "O-42",
  "status": "PAID",
  "version": 8
}

GET /orders/O-42?minVersion=8
~~~

The HTTP example is an **application-designed contract**, not a built-in feature of MongoDB or Redis.

If the projection returns `version=7`, the API can wait up to 150 ms, read the source per policy, or return a “syncing” status per published contract. **Never create unbounded polling loops** just to hit `minVersion`; the client may disconnect, the source may be failing, or the update event may have been lost.

When accepting versions/tokens from clients, the server must verify **proper object access permissions** and never treat a token as proof of authorization to view/modify data. Validate token format, bounds, and validity to prevent impossible values like `minVersion=999999999999` from tying up resources indefinitely.

### 5.3. Monotonic Reads Require Tracking Already-Seen Versions

Scenario:

~~~text
GET #1 -> replica A, orderVersion=11
GET #2 -> replica B, orderVersion=9
~~~

If the application promises **monotonic reads**, GET #2 must never silently return a version below 11. Approaches include:

- Tracking **watermarks/last-seen versions** per critical object and enforcing `minVersion`.
- Selecting read paths with driver-supported session/bookmark constraints.
- Pinning an eligible read route, though **sticky routing** alone is not a guarantee when nodes fail, fail over, or caches lag.

Each option carries state-storage cost, latency, and failure modes. For multi-object lists, define a separate contract: a single scalar `lastSeenVersion` is usually insufficient to guarantee ordering across all distinct objects.

## 6. By Transaction: How Are Multiple Changes Observed?

A transaction groups related operations to commit or roll back under storage mechanics. However, **atomicity and isolation are two different dimensions**:

- **Atomicity:** within the guaranteed scope, all changes in the transaction commit together or none do.
- **Isolation:** how concurrent transactions observe each other's effects and what intermediate states may become visible.
- **Durability:** whether committed data survives certain failure types, depending on policy and system.

### 6.1. Money Transfer Example

~~~text
Account A: balance = 100
Account B: balance = 50

Transaction T:
  A.balance -= 30
  B.balance += 30

Desired state after commit:
  A = 70, B = 80
~~~

If the two updates run on **two independent keys without a transaction**, another client can observe `A=70, B=50`, or one failure leaves the total wrong. With a multi-object transaction providing appropriate isolation, T's changes do not appear as two independent partial commits within the guaranteed scope.

However, even when transactions support **snapshot isolation**, certain cross-record invariants can suffer **write skew** under concurrent transactions unless protected by locks, conditional updates, or a stronger isolation level. Never equate “has transactions” with “always serializable”.

### 6.2. A Single-Database Transaction Does Not Cover External Copies

~~~mermaid
flowchart LR
    A["Java command handler"] --> B["MongoDB transaction"]
    B --> O[("orders")]
    B --> X[("outbox")]
    X --> E["Relay + message broker"]
    E --> R[("Redis read model")]
    E --> C[("Cassandra timeline")]
    E --> N[("Neo4j graph")]
~~~

Suppose order status and an outbox record commit together inside **one valid MongoDB transaction**. That commits them together inside MongoDB, yet **does not** atomically update Redis, Cassandra, and Neo4j alongside MongoDB. Projections typically lag; consumers need idempotency, retries, checkpoints, and reconciliation.

If business logic truly requires three independent services to decide as one unit, design coordination/sagas/compensation or adjust authoritative boundaries rather than simply adding `@Transactional` to a Java method.

## 7. MongoDB: Document Atomicity, Causal Sessions, and Transactions

MongoDB updates **a single document** atomically. Read/write guarantees also depend on **write concern, read concern, read preference, sessions, and transactions**. The fact that the driver can read from a secondary does not mean the secondary has caught up with all operations.

### 7.1. Single Document: Version-Based CAS

~~~javascript
db.orders.updateOne(
  { _id: "O-42", version: 7 },
  {
    $set: { status: "PAID" },
    $inc: { version: 1 }
  }
)
~~~

`matchedCount=1` indicates the predicate matched and the update applied under the active write policy; `matchedCount=0` may mean the document does not exist or its version changed. Every authoritative write path must obey the version rule, otherwise unconditional writes break CAS.

Single-document atomicity does not solve **reading from a lagging secondary**, nor extend automatically across multiple documents.

### 7.2. Causal Sessions and Majority Concern

MongoDB Java Sync Driver provides **client sessions**. To use causal consistency guarantees described in MongoDB documentation (covering read-your-writes, monotonic reads, monotonic writes, and writes-follow-reads), configure and apply proper preconditions—typically including **majority write concern** and **majority read concern** for coordinated session operations executed in appropriate sequence.

~~~java
import com.mongodb.ClientSessionOptions;
import com.mongodb.ReadConcern;
import com.mongodb.WriteConcern;
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

final class CausalOrderWorkflow {
    private final MongoClient client;
    private final MongoCollection<Document> orders;

    CausalOrderWorkflow(MongoClient client) {
        this.client = client;
        MongoDatabase database = client.getDatabase("app");
        this.orders = database.getCollection("orders")
            .withWriteConcern(WriteConcern.MAJORITY)
            .withReadConcern(ReadConcern.MAJORITY);
    }

    Document payAndRead(String id, long expectedVersion) {
        ClientSessionOptions options = ClientSessionOptions.builder()
            .causallyConsistent(true)
            .build();

        try (ClientSession session = client.startSession(options)) {
            UpdateResult result = orders.updateOne(
                session,
                and(eq("_id", id), eq("version", expectedVersion)),
                combine(set("status", "PAID"), inc("version", 1L))
            );
            if (result.getMatchedCount() != 1L) {
                throw new IllegalStateException(
                    "Order absent or version conflict"
                );
            }
            return orders.find(session, eq("_id", id)).first();
        }
    }
}
~~~

This example assumes MongoDB runs on a topology supporting these mechanisms, with configured credentials and timeouts, and that the order exists with a valid domain transition. **A client session itself is not a multi-document transaction**; the snippet updates one document and reads it back in the same session.

Never use the same `ClientSession` concurrently across threads; coordinate operations sequentially and manage its lifecycle properly. `MongoClient` is suitable for application-wide sharing, whereas sessions should bind to managed workflows.

**Distinction:** `ReadConcern.MAJORITY` is not synonymous with `ReadConcern.LINEARIZABLE`. MongoDB offers linearizable read concern with dedicated constraints for eligible reads on the primary; do not treat majority reads or causal sessions as linearizable across all queries, nodes, and transactions.

### 7.3. When Multiple Documents Must Change Together

If updates to `orders` and `outbox` must commit together, use a MongoDB transaction on a supported topology. Verify:

- Every operation uses the **same session and transaction**.
- `readConcern` and `writeConcern`/commit concern match required levels and specific bounds.
- Handle *unknown transaction commit result* errors and retries per driver error labels.
- Never perform external side effects inside logic blocks that may be retried.
- Understand provided isolation (e.g., snapshot) and invariants needing separate conflict handling.

Never infer from “two `updateOne` calls inside one Java method” that they commit atomically together.

## 8. Redis: Atomic Primary Commands Do Not Mean Instant Replica Sync

Redis offers server-side atomic primitives such as `INCR`, `SET NX`, and `SADD`. A primary read/write path observes applied commands in primary execution order. However, Redis usually uses **asynchronous replication**, so replica reads or post-failover states require separate consideration.

### 8.1. Writing Then Reading on the Same Primary Path

~~~java
import io.lettuce.core.api.sync.RedisCommands;

final class RedisCounterReader {
    private final RedisCommands<String, String> redis;

    RedisCounterReader(RedisCommands<String, String> redis) {
        this.redis = redis;
    }

    long incrementThenRead(String counterKey) {
        long afterIncrement = redis.incr(counterKey);
        String observed = redis.get(counterKey);
        if (observed == null) {
            throw new IllegalStateException("Counter disappeared");
        }
        long current = Long.parseLong(observed);
        if (current < afterIncrement) {
            throw new IllegalStateException(
                "Observed value regressed on this read path"
            );
        }
        return current;
    }
}
~~~

This example assumes commands are sent sequentially to **the same primary**, the key stores a valid integer, and **no other actor performs valid decrements or deletes**. If another writer increments after the first command, `GET` can return **more than** `afterIncrement`; the two commands are not a snapshot transaction. The regression check merely illustrates the example's premise, not a general Redis consistency detector.

When using `RedisAsyncCommands`, command ordering and pipeline completion must be properly awaited/chained; never issue a `GET` expecting `INCR` ordering if the workflow does not enforce driver/client ordering.

### 8.2. Replicas, Failover, and Durability

If `SET key v8` is acknowledged by the primary, a replica that has not applied the change can return `v7` if the application explicitly reads replicas. When the primary fails, post-failover state depends on replication/persistence and operational policy; **a primary ACK does not by default guarantee zero data loss across all failures**.

Commands/mechanisms waiting for replica acknowledgments or persistence (where supported by version and topology) can reduce certain risks, yet verify **precisely what they guarantee**. Never use them as substitutes for distributed transactions or absolute zero-data-loss promises.

### 8.3. Redis Transactions/Scripts Differ from API Session Guarantees

`MULTI`/`EXEC`, `WATCH`, and scripts group operations under Redis semantics. In Redis Cluster, involved keys must obey hash-slot/cross-slot constraints. They still **do not merge** a MongoDB source and Redis cache into one transaction.

For Redis read caches, read-your-writes UX can be achieved by **returning the response from the source**, **timely invalidation**, or **waiting/falling back by version**. Raising TTLs or routing all cache reads to primary does not make projections catch up with the source.

## 9. Cassandra: Consistency Levels and Partition Boundaries

Cassandra provides **tunable consistency** via per-operation consistency levels (CL) with topology-based replication. Within **a given replica group**, a frequently cited principle is that if write-acknowledging replicas `W` and read-responding replicas `R` overlap (`R + W > RF`), the read path has a basis to observe acknowledged writes **when model and deployment conditions hold**.

This **is insufficient to assert every read is linearizable**, especially under concurrent writes, last-write-wins timestamps, failures, repairs, data versions, or multi-datacenter scopes. In multi-datacenter setups, clarify which datacenter `LOCAL_QUORUM` targets and its replication factor.

### 9.1. `LOCAL_QUORUM` Example

Suppose a keyspace has replication factor 3 in one datacenter. Operations using `LOCAL_QUORUM` when appropriate require responses from a **majority of replicas in that DC**. The goal is stronger guarantees and fault tolerance within the local DC, trading off latency and replica availability requirements.

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

final class CassandraPreferenceReader {
    private final CqlSession session;

    CassandraPreferenceReader(CqlSession session) {
        this.session = session;
    }

    void updateAndRead(String userId, String city) {
        SimpleStatement update = SimpleStatement.builder(
                "UPDATE user_preferences SET city=? WHERE user_id=?"
            )
            .addPositionalValues(city, userId)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .build();
        session.execute(update);

        SimpleStatement read = SimpleStatement.builder(
                "SELECT city FROM user_preferences WHERE user_id=?"
            )
            .addPositionalValue(userId)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .build();
        Row row = session.execute(read).one();
        if (row == null) {
            throw new IllegalStateException("Preference missing");
        }
        String observedCity = row.getString("city");
        // Compare per business contract; do not infer linearizability.
    }
}
~~~

This example uses **SimpleStatement and Cassandra Java Driver 4.x**. It assumes `user_preferences` has `user_id text PRIMARY KEY` and `city text`, `session` is configured with the right keyspace and local DC, and requests succeed. Choose CLs by **SLOs, replication, tolerable failures, and update model**, rather than defaulting every statement to `LOCAL_QUORUM`.

Simply reusing the same `CqlSession` does not create a **causal session guarantee** equivalent to MongoDB sessions. Design CLs, operation ordering, conditional writes, and application-carried context if cross-request session guarantees are needed.

### 9.2. LWT for Conditional Checks Instead of Merely Raising CL

For `Order.version`, if multiple writers contend for **exactly one transition at `expectedVersion`**, raising regular CL does not create CAS. Use a lightweight transaction (LWT) with `IF`:

~~~sql
UPDATE orders
SET status = 'PAID', version = 8
WHERE order_id = 'O-42'
IF version = 7;
~~~

Java:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

static boolean changeOrderConditionally(
    CqlSession session, String orderId, long expectedVersion
) {
    SimpleStatement conditional = SimpleStatement.builder(
            "UPDATE orders SET status=?, version=? " +
            "WHERE order_id=? IF version=?"
        )
        .addPositionalValues(
            "PAID", expectedVersion + 1, orderId, expectedVersion
        )
        .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
        .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL)
        .build();

    Row row = session.execute(conditional).one();
    if (row == null) {
        throw new IllegalStateException("Missing LWT result");
    }
    return row.getBoolean("[applied]");
}
~~~

This snippet is a **sample method for a class** assuming a properly configured keyspace and table. `LOCAL_SERIAL` scopes serial coordination to the local DC and must align with topology/policy; do not pick it mechanically. LWT adds round-trip overhead and contention; use it only when business conditions truly require it.

**Never treat LWT as a general ACID transaction across multiple partitions** or a substitute for multi-service coordination. On an LWT timeout, the outcome is also **uncertain to the caller**; use safe lookup/reconciliation rather than blindly retrying side effects.

### 9.3. Versions in Cassandra

Cassandra reconciles updates using timestamps under column semantics; not every Java-side `version` increment prevents lost updates. Under regular updates from multiple writers, clocks and timestamps affect the outcome. Thus, a version column **does not become a CAS** without conditional operations or appropriate coordination protocols.

## 10. Neo4j: Transactions and Causal Consistency via Bookmarks

Neo4j executes reads and writes inside graph database transactions, offering ACID guarantees within transaction scope and system settings. For clusters/routing, **bookmarks** chain causal progress across transactions: a read can require observing a position satisfying the bookmark rather than being served by a lagging node.

### 10.1. Sequential Write and Read in One Driver Session

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.Values;

final class Neo4jOrderStatusWorkflow {
    private final Driver driver;

    Neo4jOrderStatusWorkflow(Driver driver) {
        this.driver = driver;
    }

    String changeThenRead(String orderId) {
        try (Session session = driver.session()) {
            session.executeWrite(tx -> {
                tx.run(
                    "MATCH (o:Order {id: $id}) " +
                    "SET o.status = $status " +
                    "RETURN o.status AS status",
                    Values.parameters("id", orderId, "status", "PAID")
                ).single();
                return null;
            });

            return session.executeRead(tx -> tx.run(
                "MATCH (o:Order {id: $id}) " +
                "RETURN o.status AS status",
                Values.parameters("id", orderId)
            ).single().get("status").asString());
        }
    }
}
~~~

This example uses `executeWrite`/`executeRead` from compatible driver versions. If `MATCH` finds no node, `single()` throws; production code should separate missing records from system errors. Sessions must not be used **concurrently across threads**. Credentials, routing URIs, TLS, retries/timeouts, and connection pools require dedicated configuration.

Managed transaction callbacks can be retried by the driver on eligible transient errors. Never **send emails, charge payments, or publish messages directly** inside callbacks without idempotency and transaction-boundary controls.

### 10.2. Bookmarks Across Requests, Sessions, and Services

If a user updates an order in HTTP request A and request B opens **a different Neo4j session**, maintaining causal order requires **passing bookmarks or using a driver-supported bookmark manager** properly. Using the same web login account does not automatically carry transaction progress into a new session.

Bookmarks carry progress coordination metadata, **not credentials or authorization proof**. Applications must still verify permissions before reading the graph. Nor do bookmarks bring Redis/MongoDB projections up to Neo4j's state.

### 10.3. Transactions Do Not Mask Graph Data-Modeling Flaws

A transaction can update multiple nodes/edges together in Neo4j, yet:

- Identity constraints are needed, such as on `Order.id` or `User.id`.
- Concurrent transactions touching the same node/relationship can experience lock waits or deadlocks.
- For complex invariants, test concurrent update/transaction schedules rather than assuming `MERGE` syntax handles everything.
- Multi-hop relationship reads can be expensive; correct transactions do not replace indexes and query plans.

## 11. Comparing Four-Store Guarantees by Scope

| Scope / Question | MongoDB | Redis | Cassandra | Neo4j |
|---|---|---|---|---|
| **Atomic single-record/key update?** | Single-document update is atomic | Single commands atomic per server; scripts/transactions within limits | Row/partition semantics; LWT for specific conditions | Graph transaction |
| **Read-after-write by same client?** | Causal session with proper concerns and conditions | Sequential primary path can see writes; replicas/failover are separate | CL/ordering and business strategy; no equivalent causal session built in | Session/bookmark for causal transaction chains |
| **Reading from another replica?** | Depends on read preference, concerns, causal context | Async replicas can lag | Depends on CL, replica sets, reconciliation, and contention | Routing + bookmark when waiting for causal progress |
| **Version-conditional write?** | Version filter in atomic update | Lua/WATCH and key-scoped conditions | LWT `IF` | Transactions, constraints, and check/lock strategy |
| **Multiple records in one transaction?** | Multi-document transaction where supported | Multi-command within Redis/cluster constraints; not a general RDBMS transaction | Scoped LWT/batch, not general ACID transactions | Multiple nodes/relationships in one database transaction |
| **Carry token to next request?** | Causal session context and driver APIs; app can use versions | Custom version/cache policy | Custom version/CL or conditional mechanisms | Bookmark / suitable bookmark manager |
| **Across MongoDB–Redis–Cassandra–Neo4j?** | Not built in | Not built in | Not built in | Not built in |

This table is a **model-selection guide**, not a consistency certificate for every release. To promise a guarantee in an API, document **the exact configuration conditions and corresponding tests**, rather than merely naming a database.

## 12. Source Transactions and Projections: Deciding Who Has Authority to Answer

In multi-store architectures, “is this read correct?” is first a question of **who is the authoritative source**:

| Data / Decision | Suggested Authoritative Source | Copy | Appropriate Read Mode |
|---|---|---|---|
| Order cancel/payment commands | Order Service + order store | Redis order summary | Write and check invariants at the source |
| Sellable inventory | Inventory Service + inventory store | Display cache | Call authoritative source before reserving/confirming |
| Order view timeline | Managed event/status source | Cassandra timeline | Can be eventual; disclose lag |
| Recommendation relationships | Relationship business owner | Neo4j read model if projection | Can be eventual if feature tolerates it |
| Revoked access permissions | Identity/Authorization service | Permission cache | Must revoke per security policy, not rely solely on TTL |

Success of a **source transaction** does not instantly synchronize projections. Read paths can return **temporary statuses or fall back** when projections have not reached the required version. Never use a lagging Redis cache to decide strong invariants such as inventory deduction, authorization checks, or funds transfers.

### 12.1. Version Guarantees for Read Models

An order projection can store:

~~~json
{
  "orderId": "O-42",
  "status": "PAID",
  "sourceVersion": 8,
  "projectedAt": "2026-11-29T09:10:00Z"
}
~~~

Consumers update “current state” read models by **accepting only newer versions**, performing the comparison and write **atomically at the target store**. If a `version=7` event arrives after `version=8`, it must not overwrite `PAID`.

For **timelines needing complete event history**, never discard old events merely because a newer version was seen; use event IDs, ordering, gap detection, and idempotent appends per history semantics. Do not apply identical rules to every projection.

## 13. Designing Java APIs to Express Consistency Requirements

Instead of letting controllers arbitrarily select replicas/databases, application ports should state **freshness intent** and caller observability explicitly.

~~~java
import java.time.Duration;
import java.util.Optional;

record VersionedOrder(
    String orderId,
    String status,
    long sourceVersion
) {}

sealed interface ReadRequirement {
    record Eventual() implements ReadRequirement {}
    record AtLeastVersion(long version) implements ReadRequirement {
        public AtLeastVersion {
            if (version < 0) {
                throw new IllegalArgumentException("version must be >= 0");
            }
        }
    }
    record Authoritative() implements ReadRequirement {}
}

interface OrderReader {
    Optional<VersionedOrder> find(
        String orderId,
        ReadRequirement requirement,
        Duration budget
    );
}
~~~

This is an **illustrative contract in modern Java** (using sealed types and records), not a built-in library API. Names like `Authoritative` must not be interpreted as “linearizable across every topology”; adapters must define concrete read paths and concern/CL levels.

Options:

- `Eventual`: uses Redis/Cassandra/Neo4j projections when appropriate, returning lagged data with suitable status info.
- `AtLeastVersion(v)`: returns from projection only if version `v` or newer has been applied **for that same order**; otherwise waits within budget or falls back.
- `Authoritative`: uses the authoritative data source and suitable read configuration for business decisions.

**API presentation and guarantee enforcement must align.** If the application cannot satisfy `AtLeastVersion(8)`, never silently return version 7 as an ordinary success; return an explicit timeout/stale response or allowed fallback.

### 13.1. A Read Policy with a Bounded Timeout

~~~mermaid
flowchart TD
    A["GET order with minVersion=8"] --> B["Read projection"]
    B --> C{"sourceVersion >= 8?"}
    C -- "Yes" --> D["Return projection data"]
    C -- "Not yet" --> E{"Within time budget?"}
    E -- "Yes" --> F["Bounded short wait / progress check"]
    F --> B
    E -- "No" --> G{"Allowed to read source?"}
    G -- "Yes" --> H["Read source with required read policy"]
    G -- "No" --> I["Return stale/pending/timeout per contract"]
~~~

This is **application logic**, not a promise that drivers automatically “wait for version 8”. Bounded polling, circuit breakers, and deadlines are needed so stuck consumers do not overload caches, sources, or queues. If a read model does not store versions, add appropriate watermarks/checkpoints or do not advertise versioned reads.

### 13.2. Write Interfaces Must Surface Uncertain Outcomes

Write commands can yield these outcomes:

- **APPLIED:** database confirmed per write policy.
- **REJECTED_CONFLICT:** version/state precondition failed.
- **NOT_FOUND:** entity does not exist, when clearly determined.
- **UNKNOWN_OUTCOME:** client timed out / disconnected and does not know whether the server committed.

Never collapse `UNKNOWN_OUTCOME` into `REJECTED_CONFLICT` or `NOT_FOUND`; doing so can make the application resend **non-idempotent** commands like funds transfers, counter increments, or payment creation.

## 14. Timeouts, Failovers, and Retries Can Break Consistency Promises

### 14.1. A Timeout Does Not Mean the Operation Never Ran

~~~mermaid
sequenceDiagram
    participant API as Java Service
    participant DB as Database Primary
    API->>DB: Update O-42 to PAID (commandId=cmd-77)
    DB->>DB: Commit per write policy
    DB--xAPI: ACK lost due to network timeout
    Note over API: Client outcome is UNKNOWN
    API->>DB: Query commandId/source status
    DB-->>API: Confirms already applied or returns state
~~~

Without a command ID / idempotency protocol, **unconditional retries** easily duplicate side effects. Even with version-based CAS, a retry can return a conflict because **the first attempt already succeeded**; the application must reconcile via command ID/state rather than assuming another user always won.

### 14.2. Failovers Shift Read Routes

In MongoDB/Redis/Neo4j/Cassandra, failover or picking another coordinator/node can change the observed source. A session token/bookmark or proper CL expresses constraints, yet:

- An un-caught-up node may cause commands to **wait or error** rather than returning stale data, depending on configuration.
- When too few replicas respond, requests may be rejected to preserve guarantees.
- A system prioritizing **availability** during a network partition may have to accept stale data or published business errors.
- Do not assert a committed transaction cannot be lost under any scenario unless write concern/durability is explicitly specified.

### 14.3. Do Not Mix Retries and Invariants Carelessly

| Operation Type | Risk on Retry | Control |
|---|---|---|
| Key-based read | May read another node with stale data | Carry session/version context and enforce read policy |
| `INCR` or Cassandra counter | Applied twice | Event ID/idempotency or duplicate-tolerant statistical methods |
| Version-based CAS | Retry may report conflict after prior attempt succeeded | Command ID and verify source state |
| Multi-document transaction write | Uncertain commit outcome, repeated external side effects | Retry per driver semantics and avoid external side effects in transaction |
| Projection-updating consumer | Events may arrive duplicated or out of order | Versions, idempotent apply, replay, checkpoints |
| Retryable graph transaction callback | Callback may execute repeatedly | Never call non-idempotent external services inside callback |

## 15. Measuring and Testing Promised Guarantees

Testing “write then read on a local single node” **does not verify** session consistency in a cluster. Evaluation requires multi-client execution histories with failovers, replica lag, network faults, and realistic load.

### 15.1. Minimum Scenario Matrix

| Test | Correct Behavior to Verify |
|---|---|
| Write v8, immediate read on same source path | Sees v8 per published read/write policy? |
| Write v8, read lagging replica | Returns v7, waits, falls back, or errors per contract? |
| Session reads v8 then switches node | Ever returns v7 when monotonic reads are promised? |
| Two writers with `expectedVersion=7` | Only one CAS command applied? |
| Two transactions checking a multi-record invariant | Write skew or invariant violation occurs? |
| Timeout after commit followed by client retry | Duplicate side effects prevented? |
| Projection receives v8 then v7 | “Latest state” read model prevented from rolling back? |
| Consumer stopped 10 minutes then restarted | Lag and backlog converge without losing or duplicating events? |
| Failover while session/bookmark needs fresh progress | How does driver/API wait, reroute, or report errors? |
| User permissions revoked while cache lags | Honors revocation policy instead of trusting stale cache? |

### 15.2. Quantitative Observability

- **Stale-read rate:** share of GETs returning a version lower than `minVersion` or lower than known version per explicit definition.
- **Session regression count:** times a session observes a version lower than its prior read.
- **Projection lag and oldest event age:** how far behind the source read models lag; monitor percentiles, not averages alone.
- **Read fallback rate:** share of projection requests routed back to source due to lag.
- **Transaction conflict / abort / retry:** CAS conflicts, LWT not-applied, deadlocks, or callback retries.
- **Latency p50/p95/p99:** broken down by eventual, token-checked, authoritative, and transactional paths; track tail latency.
- **Timeout/unknown outcome count:** share of commands whose outcome is unknown to the client.
- **Pool/replica/coordinator health:** waiting connections, topology changes, replica availability, and CL errors.

Metric tags should use bounded sets such as `database`, `operation`, `readPolicy`, and `outcome`. Avoid tagging `orderId` or `userId` due to high cardinality and potential data exposure.

### 15.3. Testing Execution Histories Rather Than Final State Alone

To claim an API is **linearizable for one key**, record **invocation/completion timestamps, outcomes, and real-time order** across multiple clients, and verify whether the history can be arranged into a linearizable order. Seeing the right final value alone proves nothing about intermediate guarantees.

To claim multi-record transactions protect an invariant, test **concurrent competing transactions**, not sequential runs. Execute critical fault scenarios in authorized test environments to avoid disrupting production.

## 16. Common Mistakes

| Mistake | Why It Is Wrong | Fix |
|---|---|---|
| “Single-document update is atomic, so every replica reads it immediately” | Write atomicity differs from replication/read visibility | Define read concern/preference and session policies |
| “Same HTTP cookie equals one causal session” | Cookies do not carry operation times/bookmarks by default | Propagate contexts/tokens or enforce version contracts |
| “Cassandra QUORUM means always linearizable” | CL, timestamps, concurrent writers, and LWT are separate | Define the model, use LWT for CAS, and test |
| “Redis INCR is atomic, so retries cannot double-count” | Each INCR is atomic, yet effects repeat on retry | Command ID/idempotency or accept approximate counts |
| “Having a MongoDB transaction means Redis is immediately right too” | Transactions cover only the configured store | Handle outbox/projection lag and fallbacks |
| “Having a Neo4j bookmark means every database caught up” | Bookmarks track relevant Neo4j progress | Each system has its own checkpoints/versions |
| “Snapshot isolation always protects every invariant” | Write skew can occur depending on model/isolation | Concurrency tests, locks/CAS, or stronger isolation |
| “Timeout means not committed” | Response may be lost after commit | Use unknown outcomes and idempotency protocols |
| “Reading primary suffices for every fresh state” | Depends on failover/durability, source path, transactions, and caches | Explicitly define read paths and guarantee conditions |
| “Increasing timeouts improves consistency” | Waiting longer does not fix lagged data or lost events | Measure lag, control backlogs, retries, and fallbacks |

## 17. Comprehensive Exercise

**Context:** a Java order-management service. Order Service uses MongoDB as the authoritative source; Redis caches status; Cassandra stores timelines; Neo4j receives customer–product relationship events. The application handles 3,000 requests/second at peak with multiple read replicas. A user clicks “Pay”; the API returns `status=PAID, version=21`, yet a subsequent GET occasionally returns `PENDING, version=20`.

**Tasks:**

1. Map the **document/key**, **user session**, and **source transaction** scopes in the update flow.
2. Identify paths that can cause stale reads, distinguishing MongoDB secondary reads, Redis cache, and Cassandra/Neo4j projections.
3. Propose a `GET /orders/{id}?minVersion=21` contract with a 200 ms time budget. Describe what happens if the projection is still at version 20 after 200 ms.
4. Two concurrent requests update status with `expectedVersion=20`: write the MongoDB CAS condition and describe each request's response.
5. Design how Order Service writes order status and outbox together without **claiming** Redis/Cassandra/Neo4j committed simultaneously.
6. Compare using MongoDB causal sessions vs. Neo4j bookmarks when two HTTP requests hit **two different Java instances**.
7. If an inventory flag in Cassandra needs conditional updates, explain why raising `LOCAL_QUORUM` differs from using LWT `IF version`.
8. Describe possible outcomes if the Redis primary acknowledges a write yet fails over before replicas receive it.
9. Build a test plan covering **failover, post-commit timeouts, concurrent writes, and projection lag**; name three metrics to monitor SLOs.

### Solution Hints

- `Order.version` belongs to one aggregate; use `updateOne({_id:id, version:20}, {$set:{status:"PAID"}, $inc:{version:1}})` and inspect `matchedCount`. At most one writer targeting version 20 succeeds when all write paths obey CAS.
- Session RYW does not come free with user login. Return `version=21` from POST, then let GET check the read model's `sourceVersion`; when behind, **read the source per appropriate read policy** or return a clear waiting/error status.
- A MongoDB transaction writes **order + outbox** together when topology supports it. Events relay post-commit, projections handle duplicates/out-of-order delivery carefully; **there is no four-database transaction**.
- Cassandra `LOCAL_QUORUM` governs how many replicas participate in reads/writes; LWT `IF version` adds conditional contention control via serial consensus. Never treat the two features as interchangeable.
- Neo4j bookmarks/bookmark managers support causal chains **within Neo4j**; MongoDB causal sessions/operation contexts follow MongoDB mechanisms. Propagate contexts across requests when architecture requires, without mixing tokens across stores.
- Asynchronous Redis replicas may miss a write when primary fails; account for replication/persistence mechanisms and stale/lost-data risks per deployment.
- Track **stale read rate**, **projection lag p95/p99**, and **read fallback or timeout rate**. Test post-commit client timeouts to ensure commands never execute twice.

## 18. Decision Checklist

Before publishing a consistency level for an API, answer:

1. **What unit needs protection?** One key/document, multiple records, one partition, or an entire workflow?
2. **Which service and datastore hold authoritative truth?**
3. **Which read paths** pass through primary, secondaries, Redis cache, Cassandra projections, or Neo4j graph?
4. **What durability/replication level** does the write acknowledgment provide?
5. **What do readers need:** eventual, read-your-writes, monotonic reads, causal, or per-object linearizable?
6. **Across which requests/nodes** is session context retained and propagated?
7. **Which exact operations** does the transaction scope cover, and which invariants does isolation protect?
8. **When consistency cannot be met**, does the API wait, fall back, return labeled stale data, or error?
9. **Do timeouts/failovers/retries** risk unknown outcomes or duplicate side effects?
10. **Which tests and metrics** prove the published guarantees under real load and faults?

## 19. Key Takeaways

**Key-level consistency** answers how a single object is updated and observed; **session-level consistency** answers whether a user preserves their own read/write progress across operations; **transaction-level consistency** answers whether multiple changes commit and become visible within a shared boundary. They are related questions, **not interchangeable substitutes**.

In Java applications accessing MongoDB, Redis, Cassandra, and Neo4j, define **authoritative sources, data scopes, read/write policies, sessions/bookmarks/versions, and transactions** before selecting drivers or adding caches. Test concurrent writes, read replica lag, timeouts, failovers, and retries; measure freshness, conflicts, and p99. A reliable distributed system does not make vague promises to be “always consistent”; it **promises verifiable guarantees and behaves explicitly when those guarantees cannot be met**.
