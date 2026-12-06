# Verifying Real Guarantees by Configuration, Topology, and Operation Type

A Java application can write data successfully, receive an `ACK` from the database, and immediately afterward read an older value or hit a timeout even though the operation actually executed. That does not necessarily prove the database is broken: observable guarantees also depend on **operation type**, **read/write configuration**, **topology and failover behavior**, **transaction scope**, and **client access paths**.

This lesson belongs to the **Distributed Consistency** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module. In Java applications accessing document (MongoDB), key–value (Redis), wide-column (Cassandra), and graph (Neo4j) NoSQL stores, we must never label a system “strong” or “eventual” solely from its product name. Guarantees must be expressed as a **verifiable contract** over specific workloads, driver/server settings, and failure scenarios.

After this lesson, learners can:

- Distinguish atomicity, isolation, durability, visibility, and operation ordering instead of collapsing everything under one “consistency” label.
- Document endpoint, read/write concern or consistency level, replica placement, read routing, transactions, and retry policies for every query.
- Design tests with **oracles** to verify read-after-write, concurrent updates, failovers, timeouts, and recovery.
- Apply these concepts to MongoDB, Redis, Cassandra, and Neo4j using Java examples or concrete queries.
- Recognize the limits of distributed testing: one PASS scenario does not prove all execution histories are safe, and identically named settings can behave differently when topology changes.

## 1. Turning Vague Statements into Measurable Contracts

Instead of writing “orders are stored consistently”, write the requirement like this:

> For order `O-17`, after a command transitioning status from `CREATED` to `PAID` returns success to client A, a status read from client B must observe `PAID` along the defined read path; two conditional transition requests targeting the same old version must not both succeed.

Even this statement still needs clarification: does client B read primary or secondary, does it share the same session, what maximum lag is permitted, and how are **timeouts** on the preceding request handled?

| Dimension to Distinguish | Verification Question | Commonly Misunderstood Example |
| --- | --- | --- |
| **Atomicity** | Can an operation apply partially? Scope of one document, key, partition, or multiple entities? | One document updates atomically while an external cache has not updated |
| **Isolation / concurrency** | What do concurrent transactions/edits see? Are lost updates or write skew possible? | Both clients read `version=5` and both write |
| **Visibility / read consistency** | Where, when, and by whom can an acknowledged write be read? | Read replica has not received the new record yet |
| **Durability / failover** | Does acknowledged data survive node/primary failures? | Record on old primary was not sufficiently replicated |
| **Ordering / causality** | If write B depends on write A, can readers observe B before A? | Feed updates before source status |
| **Cross-store consistency** | Within how long do projections/caches in other stores catch up to source? | MongoDB updated while Redis still returns old price |
| **Ambiguous outcome** | On timeout, can we tell whether the server executed the command? | Client retries `INCR` and increments twice |

### Four Common Requirement Forms

- **Read-your-writes:** a client reading again after its own successful write must see the change within the defined session/read-path scope.
- **Monotonic reads:** the same actor does not see data regress from a newer version to an older version when switching read nodes.
- **Causal consistency:** if action B occurred because A was observed, subsequent observations must respect that causal relationship.
- **Linearizability:** operations appear atomic at a single point between call and response, matching real-time order. This is stronger than read-your-writes and does not come automatically with every query type.

These levels cannot be inferred merely from words like “replicated”, “transaction”, or “quorum”. A mechanism guaranteeing atomicity of **a single command** may not guarantee observation order across clients or transactions spanning two datastores.

## 2. Configuration, Topology, and Operation Must All Appear in Conclusions

A meaningful conclusion should be recorded in this form:

```text
Verified guarantee:
  Workload: version-conditional order status write, then read by ID
  Engine/version: exact versions recorded in test log
  Topology: 3 replicas in 1 region; node/zone layout documented
  Write path: application -> driver -> write-accepting node -> replicas
  Read path: application -> driver -> primary or designated replica
  Setting: read/write concern or consistency level, timeouts, retry policy
  Failure: normal; replica disconnect; leader loss; network partition
  Oracle: no lost ACKed writes; never two CAS successes; reads meet SLO
  Outcome: pass/fail/inconclusive with timestamps/version logs
```

Why are all three axes necessary?

1. **Configuration:** MongoDB `w:1` differs from `w:"majority"`; Cassandra `ONE` differs from `LOCAL_QUORUM`; Redis `WAIT` is not plain `SET`; Neo4j bookmarks differ from reading arbitrary sessions on lagging followers.
2. **Topology:** a single node has no replica-lag cases; three nodes in one datacenter differ from two datacenters; Redis standalone, Sentinel, and Cluster have different failover paths. Network setup, placement, and replica counts determine behavior when nodes drop.
3. **Operation type:** key lookups, conditional updates, counter increments, multi-entity transactions, and count aggregations carry different guarantees. A committed transaction does not mean a read model in another store has updated.

Therefore, **changing topology or configuration must be treated as changing the operational contract** until critical access paths are re-verified.

### Initial Matrix for an Ordering Application

| Action | Invariant to Preserve | Scope | Minimum Verification Level |
| --- | --- | --- | --- |
| Create order with fixed `orderId` | Never create two orders from one idempotent request | Single source aggregate | Duplicate writes, lost responses, retries |
| Transition `CREATED → PAID` | Never charge payment or deduct stock twice | Business aggregate/transaction | Two concurrent writers, CAS, transactions |
| Read details after ACK | Read right version on promised read path | Order store | Primary/replica, failover, and sessions |
| Display list/cache | May lag within published latency bound | Read model / Redis | Lag, out-of-order events, retries |
| Aggregate revenue | Never lose, double-count, and define cutoff | Source data + reporting period | Dedup, snapshots, reconciliation |
| Co-purchase recommendations | Tolerates delayed updates | Graph projection | Bookmarks if causal needed; external sync lag |

Not every query must pay the cost of the strongest guarantee. The goal is to **match guarantees to business risk and prove them on the actually deployed read/write paths**.

## 3. MongoDB: Read Concern, Write Concern, Routing, and Transactions

A MongoDB replica set has multiple configurable combinations:

| Option | Practical Meaning | What Is Not Automatically Guaranteed |
| --- | --- | --- |
| `w:1` | Primary acknowledges write under this write concern | ACKed write can roll back after election in some scenarios |
| `w:"majority"` | Write acknowledged by a majority of replica set data-bearing members per config semantics | Does not mean all secondaries caught up or every secondary read sees it immediately |
| `readConcern: "local"` | Reads local data from the selected node | Observed data may not be majority-committed; not automatically a stable snapshot |
| `readConcern: "majority"` | Reads majority-acknowledged data per read concern | Does not guarantee the result is the latest value at every real-time instant |
| `readConcern: "snapshot"` | Reads from a consistent snapshot within supported usage scope | Does not create transactions across Redis/Cassandra/Neo4j |
| `readConcern: "linearizable"` | Can guarantee linearizable observation for single-document primary reads under supported conditions and constraints | Not a default for every query, nor magic for distributed aggregations |

Guarantees depend on server version, replica set state, and journaling/replication options. Do not summarize `w:"majority"` simply as “written to all disks” or “visible immediately to every client on every node”.

### Writing and Reading the Same Document

```javascript
// Illustrates a business command on a collection designed with versions.
db.orders.updateOne(
  { _id: "O-17", tenantId: "T-1", version: 4, status: "CREATED" },
  { $set: { status: "PAID" }, $inc: { version: 1 } }
);
```

In MongoDB, an update on **a single document** is atomic. With `version` and `status` both in the filter, two writers both expecting `version=4` cannot **both** successfully update that document under that condition. When `matchedCount=0`, the adapter must classify conflict vs. invalid state.

Java Driver example configuring an explicit policy on a collection:

```java
import com.mongodb.ReadConcern;
import com.mongodb.ReadPreference;
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

public final class MongoOrderStateRepository {
    private final MongoCollection<Document> orders;

    public MongoOrderStateRepository(MongoCollection<Document> source) {
        this.orders = source
            .withWriteConcern(WriteConcern.MAJORITY)
            .withReadConcern(ReadConcern.MAJORITY)
            .withReadPreference(ReadPreference.primary());
    }

    public boolean markPaid(String tenantId, String orderId, long version) {
        UpdateResult result = orders.updateOne(
            and(eq("_id", orderId),
                eq("tenantId", tenantId),
                eq("status", "CREATED"),
                eq("version", version)),
            combine(set("status", "PAID"), inc("version", 1))
        );
        return result.getModifiedCount() == 1;
    }
}
```

This snippet **does not** assert the whole application is linearizable: it simply picks collection policies and guards a single-document update with conditions. Queries in other repositories may use different read preferences/concerns; multi-document transactions have their own semantics. Verifying freshness still requires specifying read paths, deadlines, and failover phases.

### Recommended Test Scenarios

1. Spin up a three-node replica set; measure ACK behavior on `w:1` vs. `w:"majority"` writes.
2. Immediately after writing, read via primary and secondary; log versions, read preference, read concern, timestamps, and client/session.
3. Stop or isolate the primary mid-write; compare `ACK`, `timeout`, and true post-election state.
4. Have two Java clients concurrently update `version=4`; only one CAS succeeds.
5. For multi-document transactions, test commit success, exceptions/ambiguous commits, callback retries, and reads using the required read concern.

**Note:** majority write acknowledgments and majority reads are useful settings, yet concluding “all operations are linearizable” goes too far. To require linearizability for a single-document read, verify `linearizable` read concern, primary preconditions, and supporting write concerns per documentation for your running version, plus timeouts when the primary cannot prove its lease/position.

## 4. Redis: Primary Atomicity Does Not Prevent Write Loss After Failover

Standalone Redis executes many commands on an instance with per-command atomicity; Lua scripts also execute atomically across valid scoped keys. However, traditional Redis replication is **asynchronous**. Hence `SET`/`INCR` returning success from primary does not guarantee a newly elected replica received that value in all scenarios.

| Mechanism | What to Verify | Limit |
| --- | --- | --- |
| `SET key value` | Write succeeded on serving node | ACK does not mean durable across failover |
| `INCR counter` | Single execution increments atomically on node | Retrying after timeout can increment twice |
| `MULTI/EXEC` or Lua script | Groups commands per Redis semantics on a valid node/slot | Does not create distributed transactions durable across all replicas |
| `WAIT replicas timeout` | Waits for specified replicas to ACK replication offset within timeout | Does not elevate Redis to linearizable consensus; failover/durability still depend on topology |
| TTL/expiration | Key expires per policy | Does not stop read models in other stores from replaying stale values |

Redis CLI test example:

```text
SET order:O-17:status PAID
WAIT 1 1000
GET order:O-17:status
```

`WAIT 1 1000` waits up to roughly 1,000 ms for at least one replica to acknowledge the offset of prior writes on the connection. **Inspect the returned value**: if it returns `0` when `1` was needed, the application must not assume the replication condition was satisfied. Even when returning `1`, the write is still not guaranteed absolutely durable/consensus-backed across every failover; backups/AOF/multi-node faults are separate dimensions.

### Verifying `INCR` and Retries

```text
T0  Client A -> INCR orders:paid:2026-11-20
T1  Primary executes, counter goes from 40 to 41
T2  Connection drops before Client A sees reply
T3  Client A retries the same INCR command
T4  Primary executes a second time, counter becomes 42
```

This is a bug in the **business exactly-once contract**, not command atomicity. One mitigation uses an event ID and a Lua script that checks whether it was already processed before incrementing:

```lua
-- KEYS[1] = event marker, KEYS[2] = daily counter
-- ARGV[1] = marker TTL in seconds, must cover the replay window
if redis.call("SET", KEYS[1], "1", "NX", "EX", ARGV[1]) then
    return redis.call("INCR", KEYS[2])
end
return tonumber(redis.call("GET", KEYS[2]) or "0")
```

On Redis Cluster, keys in the script must share the same hash slot per cluster rules; e.g., marker and counter share a tenant/date hash tag. The script enforces single application **within data surviving on the primary/corresponding replicas**; it cannot resolve indeterminate outcomes if marker state is lost on failover or events replay after expiry. Financial counters need an authoritative source and reconciliation, not cache scripts alone.

### What to Test on Real Topologies

- Standalone: tests commands, Lua, and timeouts, yet **cannot** verify replica failover.
- Primary–replica/Sentinel: write while one replica lags, isolate primary before/after ACK, observe newly elected primary and state loss.
- Redis Cluster: test hash-slot mapping, topology redirects, `MOVED`/`ASK` handling, shard failovers, and multi-key behavior.
- Check persistence/AOF settings if data needs recovery; process liveness is not equivalent to durable storage.

Redis fits caches and short-lived values backed by an authoritative source elsewhere in many architectures. If using Redis as canonical source, design data-loss tolerances, replication/persistence, and matching tests rather than assuming cache semantics suffice.

## 5. Cassandra: Consistency Levels, Replication Factor, LWT, and Write Conflicts

Cassandra typically allows choosing a **consistency level per request**. For example, in a single datacenter with replication factor `RF=3`:

| Level | Standard Replica Response Requirement (General) | Assessment |
| --- | --- | --- |
| `ONE` / `LOCAL_ONE` | One eligible replica | Good availability/latency possible, yet easy to observe unsynced writes |
| `QUORUM` | Majority of eligible replicas within scope | Overlapping read/write sets under matching configs and valid assumptions |
| `LOCAL_QUORUM` | Majority of replicas in the **local datacenter** | Common when optimizing within one DC; says nothing about other DCs catching up |
| `ALL` | All replicas in the consistency scope | Sensitive to one unresponsive replica; does not create global transactions |

In the single-DC `RF=3` example, `QUORUM` reads and writes each require `2` responses. The intuitive formula `R + W > RF` shows two replica sets overlap when sharing membership, data, and proper reconciliation. Yet that formula **cannot conclude all operations are linearizable**: timestamps, competing writes, multi-DC topology, repairs, tombstones, timeouts, and LWT remain.

In many Cassandra workloads, concurrent writes reconcile by timestamp (**last-write-wins** at cell level). Inconsistent clocks or client timestamps can let older values beat newer ones. If “change only when version is still 4” is required, regular quorum consistency levels are **no substitute** for conditional updates.

### Java Driver with `LOCAL_QUORUM`

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;

public final class CassandraOrderQueries {
    private final CqlSession session;
    private final PreparedStatement byId;

    public CassandraOrderQueries(CqlSession session) {
        this.session = session;
        this.byId = session.prepare(
            "SELECT status, version FROM orders_by_id " +
            "WHERE tenant_id=? AND order_id=?"
        );
    }

    public String readStatus(String tenantId, String orderId) {
        var stmt = byId.bind(tenantId, orderId)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);
        Row row = session.execute(stmt).one();
        return row == null ? null : row.getString("status");
    }
}
```

Prepared statements must match actual schemas and partition keys. `LOCAL_QUORUM` works as intended only when `CqlSession`'s local datacenter and replication strategy are properly configured; picking the wrong local DC is a functional bug, not just a performance bug.

### Conditional Updates via Lightweight Transactions

CQL example:

```sql
UPDATE orders_by_id
SET status='PAID', version=5
WHERE tenant_id='T-1' AND order_id='O-17'
IF version=4;
```

The `IF` clause uses a lightweight transaction (LWT, Paxos-based). Requests configure both a **regular consistency level** for the data phase and a **serial consistency level** (`SERIAL` or `LOCAL_SERIAL`) for consensus. They are not interchangeable and must fit workload topology and fault tolerance.

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

SimpleStatement update = SimpleStatement.newInstance(
    "UPDATE orders_by_id SET status=?, version=? " +
    "WHERE tenant_id=? AND order_id=? IF version=?",
    "PAID", 5L, "T-1", "O-17", 4L
).setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
 .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);

Row result = session.execute(update).one();
boolean applied = result != null && result.getBoolean("[applied]");
```

This assumes a valid `CqlSession session`. If `applied=false`, never assume the write took effect. On timeouts or uncertain outcomes, verify state and consider retries/idempotency; never equate every failure with “not written”.

LWT guards contention within supported keys/operations. It **does not** create general multi-partition ACID transactions or synchronize read models outside Cassandra. Counter types, batches, and regular writes follow separate rules requiring dedicated tests.

### Essential Cassandra Tests

1. With `RF=3` and `LOCAL_QUORUM`, write then read the same partition normally; then throttle one replica and record latency/outcomes.
2. Write `LOCAL_ONE`, read `LOCAL_ONE` over paths picking different replicas; observe stale reads if they occur, without assuming every run reproduces them.
3. Two writers both targeting `IF version=4`: both must never get `applied=true` on the same record under that precondition.
4. Multi-DC: write/read local quorum in DC A, read from DC B while replication lags; document cross-DC semantics.
5. Test deletes/TTLs and replica repairs after outages; observe tombstones, read repair/repairs, and resurrection risks under unsafe operations.

## 6. Neo4j: In-Database ACID Transactions, Bookmarks, and Routing

Neo4j provides transactions over nodes and relationships within a database. In clusters, read sessions can route to read members; distinguish clearly:

- **A successful transaction:** in-database update rules commit per transaction and cluster semantics.
- **Causal read-after-write:** a read session following a write on another member must carry causal context (bookmarks) or use supported API mechanisms.
- **Consistency across two databases or products:** a Neo4j transaction never atomically commits MongoDB, Redis, or Cassandra.

Example transaction updating order status and related nodes via Java Driver:

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import static org.neo4j.driver.Values.parameters;

public final class Neo4jOrderWriter {
    private final Driver driver;
    private final String database;

    public Neo4jOrderWriter(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    public void markPaid(String tenantId, String orderId) {
        try (Session session =
                 driver.session(SessionConfig.forDatabase(database))) {
            session.executeWrite(tx -> {
                tx.run(
                    "MATCH (o:Order {tenantId:$tenantId, id:$orderId}) " +
                    "SET o.status='PAID'",
                    parameters("tenantId", tenantId, "orderId", orderId)
                ).consume();
                return null;
            });
        }
    }
}
```

This contract illustrates only transactions and parameters; it lacks status/version preconditions, authorization, or missing-node checks. For contested state transitions, verify locking and use sufficiently strong transaction/conditional semantics to prevent lost updates; never treat every `SET` as a CAS.

### Bookmarks and Verifying Causal Chains

When a Java client writes in session A and opens session B for a read path that may reach a follower, pass bookmarks from the write session to the read session via `Bookmark`/`SessionConfig` or a compatible bookmark manager for your driver version. Concept:

```text
Session A:
  executeWrite(tx updating Order)
  -> commit succeeds -> obtain bookmark B

Session B:
  created with bookmark B
  -> executeRead(query Order)
  -> guaranteed to run after observing required progress
```

Bookmarks constrain causal ordering among related transactions; they **do not** synchronize Redis or Cassandra events. If a session receives no bookmark and routes to a lagging replica, it may read un-updated state depending on topology and policy. Distinguish direct `bolt://` from routed `neo4j://`, selected database, and deployment guarantees.

### Crucial Tests

- Provision a cluster matching supported topology; verify successful transactions with healthy leader and followers.
- Write in one session and read from another with and without bookmarks; verify read-your-writes / causal chains.
- Run two transactions concurrently updating the same node/relationship using needed version/lock rules and inspect execution history.
- Stop the leader or disrupt routes mid-commit; observe driver retries and actual outcomes.
- Verify transaction functions never send emails, charge payments, or publish non-idempotent side effects on each retry.

Session APIs, bookmarks, and routing evolve across driver versions and cluster types. When writing integration tests, record exact versions, database names, and session endpoints to avoid misinterpreting outcomes.

## 7. Multi-Source Reads: There Is No Shared “Quorum” Across All Four Stores

Consider a Java application:

```text
MongoDB Order (status source)
     |
     | update PAID + emit event from outbox
     v
Message broker / CDC
     |------------------|----------------------|
     v                  v                      v
Redis order summary   Cassandra event feed    Neo4j graph projection
     |                  |                      |
     +------------------+----------------------+
                        |
                        v
                 API / dashboard
```

MongoDB may have confirmed the source transaction while Redis, Cassandra, and Neo4j remain un-updated. Even if each store uses its own “quorum” or “majority”, **no configuration sum turns them into an atomic cross-product transaction**.

You can define two read paths:

- `GET /orders/{id}/status`: serves from the canonical source when newly written / sufficiently fresh status is required.
- `GET /customers/{id}/recent-orders`: serves from a read model, disclosing update lag and providing a fallback when business precision requires it.

### Outbox, Idempotency, and Versions

A coordination pipeline typically includes:

1. Write aggregate and outbox entry in the same source transaction when storage and architecture permit.
2. Worker relays outbox entries into messages, potentially resending after timeouts.
3. Consumer inspects `eventId`, `aggregateId`, and `version`; ignores already-applied messages or older versions.
4. Track read-model progress/watermarks; monitor lag and provide replay/reconcile tooling.
5. For caches, never let a `version=8` event “resurrect” a value deleted at `version=9`; versioned tombstones, conditional cache writes, or source checks may be needed.

This yields **controlled eventual convergence**, not instantaneous linearizability across a multi-store read API. If business rules genuinely require invariants across two objects, prefer keeping them inside one properly guaranteed aggregate/transaction boundary before going distributed.

### Uncertain Outcomes Must Be a Designed State

When Java receives a timeout from MongoDB, Cassandra LWT, a Redis script, or a Neo4j commit, **the server may already have executed the operation**. At least three situations exist:

- The request never reached the server.
- The server is executing or finished executing, and the reply was lost.
- The server rejected the request before executing.

Therefore, automatic retries are safe only if the operation is idempotent or guarded by lookup/dedup. For payments, use `operationId` and unique business keys; for state transitions, use versions/CAS; for counters, persist markers or recompute from source; for transaction callbacks, avoid external side effects.

## 8. Designing Consistency Tests: Histories with Oracles

Distributed tests add value when they capture **sufficient observable history** and define pass/fail rules independently of what we wish the engine did.

An operation log entry can record:

```json
{
  "operationId": "op-104",
  "clientId": "client-A",
  "type": "CAS_UPDATE",
  "key": "T-1:O-17",
  "expectedVersion": 4,
  "requestedStatus": "PAID",
  "invokeTimeNanos": 1020400,
  "completeTimeNanos": 1021800,
  "result": "ACK",
  "observedVersion": 5,
  "readPath": "primary",
  "consistencyConfig": "majority",
  "topologyEpoch": "term-8"
}
```

Timestamps here come from **a single measuring process's monotonic clock**; when aggregating logs across machines, never assert real-time ordering solely from unsynchronized local clocks. Use a single coordinator clock, operation correlation, or history-checking tools with explicit clock models.

### Essential Oracles

1. **No duplicate success for same CAS version:** when two clients try updating `version=4` to different statuses, both must never be confirmed successful on the same aggregate under the CAS contract.
2. **Read-after-write:** if a write received ACK and the read-path contract promises read-your-writes, reads starting afterward must observe at least the written version.
3. **No lost acknowledged write:** once failover completes and the cluster stabilizes, writes protected by the chosen durability level must not vanish contrary to commitment.
4. **Causal order:** if B was emitted after observing A, a reader following the defined causal chain must not observe B without its premise A.
5. **Convergence:** once writes cease and infrastructure stabilizes, replicas/read models must eventually sync; convergence time is measured against application SLOs, not guaranteed automatically by the word “eventual”.
6. **Idempotency:** replaying the same `operationId` repeatedly produces no duplicate business side effects.

These oracles require **precondition bindings**: an ordinary read from an eventually consistent replica does not violate a contract that never promised immediate read-your-writes; likewise, a read model with a 30-second lag SLO should not fail merely for being stale after 100 ms.

### Testing with Versioned Values

Use simple state:

```text
record = { id: "O-17", state: "CREATED", version: 0 }

Writer A: CAS expectedVersion=0 -> state="PAID", version=1
Writer B: CAS expectedVersion=0 -> state="CANCELLED", version=1
Reader C: reads via designated routing path

Expectation:
  At most one CAS succeeds
  Stable state matches valid winner
  Causally constrained reader observes matching version
  Retry after timeout creates no additional independent transition
```

Do not merely count `200` responses. Re-read final state, inspect event logs/outboxes, and classify `ACK`, `rejected`, and `timeout/unknown` outcomes.

## 9. Fault-Injection Matrix by Configuration and Topology

| Test | Condition / Action | What to Observe | Valid Conclusion |
| --- | --- | --- | --- |
| Normal | Write then read on default path | Version, latency, read node | Baseline; does not prove failover |
| Slow secondary/follower | Throttle replica network/CPU | Replica lag, stale reads, latency | Read behavior under slow replicas |
| Lose primary/leader pre-ACK | Kill/isolate leader with write in flight | Return status, new leader's state | Failure path and ambiguous outcomes |
| Lose primary/leader post-ACK | Write ACKs, then trigger failover | Does ACKed write survive, recovery time | Durability under tested policy |
| Multi-group network split | One group keeps quorum, other lacks it | Availability, errors/timeouts, where writes land | Availability/consistency trade-off |
| Two concurrent CAS | Start simultaneously at barrier | Applied counts, final state | Lost-update prevention under concrete semantics |
| Retry after timeout | Drop response while keeping request | Duplicated data or events? | Write-path idempotency |
| Client switches read nodes | Different primary/replica/DC or route | Version never drops if guaranteed | Read-your-writes / monotonic reads |
| Replica recovers | Stop writes, bring replica back | Convergence time, repairs | Eventual consistency and SLO bounds |
| Late read model | Pause consumer or reorder events | Does cache/read model regress version? | Replay, tombstones, outbox correctness |

**Inject faults only in authorized test environments**, never against shared or production clusters without formal plans and risk controls. Network-proxy testing lets you precisely drop “response after request reached server”, which is hard to reproduce merely by killing database processes.

A test needs at least three observation points: **before fault**, **during fault**, and **after topology stabilizes**. Reading only once mid-failover does not show whether data recovers or converges.

### `INCONCLUSIVE` Is a Valid Result

A timeout occurring before sufficient logging may leave it unknown whether the command committed. Without operation IDs, source logs, or event audits, the outcome must be **inconclusive**, never forced into PASS/FAIL. Good observability design is an essential part of consistency testing.

## 10. Java: Building a Verification Harness Instead of Happy-Path-Only Tests

Use real drivers, separate clients, bounded attempts, and persist facts for reconciliation. Example application-level CAS verification:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class ConcurrentCasScenario {
    public interface VersionedStore {
        boolean change(String id, long expectedVersion, String newState);
        State read(String id);
    }

    public record State(String state, long version) {}

    public static void run(VersionedStore store, String id) throws Exception {
        CountDownLatch gate = new CountDownLatch(1);
        ExecutorService workers = Executors.newFixedThreadPool(2);
        try {
            Future<Boolean> a = workers.submit(() -> {
                gate.await();
                return store.change(id, 0, "PAID");
            });
            Future<Boolean> b = workers.submit(() -> {
                gate.await();
                return store.change(id, 0, "CANCELLED");
            });

            gate.countDown();
            boolean resultA = a.get();
            boolean resultB = b.get();
            if (resultA && resultB) {
                throw new AssertionError("Both CAS updates succeeded");
            }

            State after = store.read(id);
            System.out.printf(
                "A=%s B=%s final=%s version=%d%n",
                resultA, resultB, after.state(), after.version()
            );
        } finally {
            workers.shutdownNow();
        }
    }
}
```

**Precondition:** before each run, the store holds `{id, version=0, state=CREATED}` and all writers in the test follow the CAS contract. This pattern only catches “both CAS calls returned success”; cases where both fail or reads return wrong data need additional oracles/reporting. Tests with timeouts must use `Future.get(timeout, unit)`, driver deadlines, and cleanup so the harness never hangs forever.

### Designing Loggers Without Distorting Measurements

For each operation, record:

- Operation ID, client ID, key/tenant, expected/observed version, and status.
- Invocation/completion timestamps on a measurable clock, wait duration, and outcome category (ACK, conflict, timeout, auth error).
- Consistency options, read preference, execution profile, and transaction/session/bookmark where present.
- Accessed node/DC/shard/replica if exposed by the driver; topology epoch/election changes.
- Correlation ID linking Java logs, databases, message brokers, and read-model consumers.

Never log passwords, tokens, secret-bearing URIs, or full payloads containing personal data. Across multiple processes, ensure time-sync/ordering strategies; otherwise absolute timestamps alone cannot reliably prove linearizability.

### Run Targeted Tests Only

Mock repository unit tests can verify code **sets** `LOCAL_QUORUM` or `WriteConcern.MAJORITY`, yet they do not prove engine behavior during network partitions. Integration tests against real replica sets/clusters are the minimum for driver/topology behavior; chaos tests are required to verify failovers and delayed delivery. Never substitute hundreds of happy-path runs for targeted fault tests.

## 11. Reporting Results and Scope Limits of Conclusions

A verification report should follow a clear structure:

| Report Field | Content |
| --- | --- |
| `Test ID` | `RWY-01` |
| `Business invariant` | “Never commit two payment requests for the same version” |
| `Database/version` | Specific product, driver version, and server version |
| `Topology` | Node count, RF, DC/zone, replica placement, routing |
| `Configuration` | Read/write concern, CL/serial CL, retry policy, timeouts, pool |
| `Operation` | CAS update for `orderId`, expected version |
| `Fault` | Primary kill post-ACK, replica delay, response drop, etc. |
| `Oracle` | At most one applied; state durable after failover |
| `Evidence` | Traces, logs, operation IDs, timestamps, server metrics |
| `Outcome` | PASS / FAIL / INCONCLUSIVE |
| `Scope` | Valid only for the tested config/topology/workload; never generalize unconditionally |

**Never conclude from one passing test that an engine is “always linearizable”.** Testing samples only part of possible execution histories. For strict requirements, combine versioned documentation contracts, design analysis, systematic fault injection, concurrency/linearizability history checks, and production telemetry.

Long-term operational metrics to watch: version-measured stale-read rate, replica lag, failover duration, unknown-write outcomes, CAS conflicts, LWT latency, duplicate event rate, read-model lag, convergence time, and reconciliation mismatches. These indicate whether designed guarantees hold as load, schemas, topology, and driver versions evolve.

### Misconceptions to Avoid

| Wrong or Under-Qualified Claim | Corrected Statement |
| --- | --- |
| “MongoDB uses majority so all reads are latest” | Must specify read concern, read preference, sessions, and read operation |
| “Redis `WAIT` makes every write durable consensus” | `WAIT` only waits for replica acknowledgment per Redis semantics; does not eliminate all write-loss risks |
| “Cassandra `QUORUM` = ACID transaction” | Quorum configures replica responses; conditional writes need LWT, and multi-partition transactions have limits |
| “Once Neo4j commits, Redis cache must be updated” | Neo4j transactions do not synchronize caches in other products |
| “Timeout means not committed” | Outcome may be indeterminate; needs idempotency/reconciliation |
| “A secondary is always stale” | It may have caught up; test induced lag and measure versions |
| “100 passing test runs prove no race conditions remain” | Need oracles, rich histories, fault injection, and guarantee-scope analysis |
| “Having transactions removes the need to define invariants” | Transactions have defined scopes and isolation; invariants must be stated and tested |

## 12. Case Study Exercise: One Order, Four Storage Systems

A Java e-commerce platform includes:

- **MongoDB** storing canonical `Order`; each order has `orderId`, `status`, and `version`. Three-member replica set.
- **Redis** caching order summaries and daily paid-order counters. Has replication and failover.
- **Cassandra** storing order event history partitioned by `tenantId + orderId + dayBucket`; single datacenter with `RF=3`.
- **Neo4j** storing `Customer-[:PLACED]->Order` relationships for graph queries; clustered with routing.

Business requirements:

1. When two clients concurrently transition `CREATED → PAID`, **at most one** request is accepted; external payment gateways must not be charged twice.
2. After the API reports payment success, `GET /orders/{id}` must return the fresh source status along the designed read path.
3. Daily order-count dashboards may lag **up to 30 seconds** under stated operating conditions, yet must never double-count events on retries.
4. Neo4j recommendation features tolerate delayed sync, yet users must never see graph order state presented as authoritative accounting truth.
5. The system must define what happens if MongoDB ACKs successfully while Redis/Cassandra/Neo4j sync fails.

**Practical tasks:**

- Build a table listing `operation`, `configuration`, `topology`, `guarantee`, `failure`, and `oracle` for each feature.
- Propose the MongoDB conditional update by `version`, write concern, and verifiable read path; test failover pre/post-ACK.
- Explain why Redis `INCR`/`WAIT` alone does not guarantee exact business counters; design event IDs, deduplication, or reconciliation.
- Compare Cassandra `LOCAL_ONE`, `LOCAL_QUORUM`, and LWT for different operations; explain why storing events and counting events are separate problems.
- Explain how Neo4j bookmarks help causal reads **within the graph** and why they do not fix sync from MongoDB.
- Write at least five test scenarios: two concurrent writers, lost responses, primary failover, lagging read replicas, and duplicate/out-of-order consumer events. Explain how to distinguish FAIL from INCONCLUSIVE.

**Answer guidance:**

1. Keep conditional state transitions on one MongoDB document or suitable source transaction and bind an operation ID to external payment steps; a successful CAS alone does not stop double gateway charges if both requests call the gateway **before** CAS.
2. Critical status read paths use the source with explicit read/write concerns; verify read-after-write on primary reads, during failovers, and within deadlines. Never assume reads on all secondaries update instantaneously.
3. Persist events/outbox in the same source transaction when feasible; consumers handle by `eventId`/`version`, update caches and history, monitor lag, replay, and reconcile. `WAIT` can assist checking replication acknowledgments, not replace the source of truth.
4. With Cassandra RF=3, `LOCAL_QUORUM` requires two local replicas to respond in single-DC setups; LWT targets conditional updates when needed rather than every event insert. Use dedicated event keys to prevent source duplicates.
5. In Neo4j, pass bookmarks across session chains when causal reads are required; graph projections may still lack new orders because they rely on external consumers.
6. On timeouts or logs lacking commit proof, report `UNKNOWN/INCONCLUSIVE` and look up operation IDs or source state. Report PASS strictly within the tested topology/config; continue monitoring across upgrades and topology shifts.

**Key takeaway:** distributed guarantees do not live inside labels like “strong” or “eventual”; they live in **the combination of configuration + topology + operation + failure history**. To trust any Java query or write, define invariants, choose the right engine mechanisms, collect history with oracles, and test both normal paths and transitions across leaders, replicas, and connections.
